# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The segments of a rendered film, and a check of a change by its segments (product mode).

A render that writes media files which a later step joins into the film has segments: each
is one file with a place in the film. ``table`` finds them in the graph of a traced render
(``product_trace.graph``) and places each in its output by the hashes of its decoded frames
alone. ``affected`` says, for a set of changed files, which segments can differ and which
recorded steps make them again. ``replay`` runs those steps again in a tree that still holds
the last build. ``bisect`` finds, among the changed files, the ones to take back.

A check by segments is quick and provisional: it runs in a kept tree, it replays what the
trace recorded, and what a shell itself wrote is not in a trace. ``affected`` therefore also
says when the segments cannot answer (``whole``): the launcher's own script changed, a change
reaches the film past every segment, a step cannot be run again on its own. A whole render in
a fresh tree decides in every case.

``workspace`` is the replay as an author of a product job runs it (``nanolize product-replay``):
the steps its feedback lists, in its own workspace, of which no file is removed, with one line a
step that says how it ended (``said``) and a status that is not 0 where one did not run.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from . import product_trace

PROCESSES = 4096  # the limit of processes a replayed command runs under
SHOWN = 2000      # how much of a failed command's output is kept
BACK = 10 * 10 ** 9  # ns: how far back the time of a kept tree's file is set while the step that is to write it runs
TESTS = 64        # how many trials one bisect may ask for
# Why the segments cannot answer for a change (``affected``'s reasons), each a word.
LAUNCHER, LISTED, DIRECT, UNREPLAYABLE = "launcher", "listed", "direct", "unreplayable"


def _closure(made, start):
    """Every file a written file comes from, through every written file between."""
    seen, queue = set(), list(start)
    while queue:
        name = queue.pop()
        if name not in seen:
            seen.add(name)
            queue.extend(made.get(name, {}).get("inputs", ()))
    return seen


def _sequence(fingerprint, kind):
    """(stream index, the hashes of its units) of the first stream of ``kind`` that has units."""
    for stream in fingerprint.get("streams", ()):
        units = fingerprint.get("units", {}).get(str(stream.get("index")))
        if stream.get("type") == kind and units:
            return stream["index"], [unit[2] for unit in units]
    return None, []


def table(graph, outputs, fingerprint_of):
    """The segments of a render: the media files a step wrote and another step read, each placed
    in the output it feeds by the hashes of its frames.

    ``outputs`` are the declared outputs; ``fingerprint_of(path)`` answers a file's fingerprint
    (``product_video.fingerprint``'s form) and None, a KeyError or a ValueError for a file that is
    no media. A row::

        {"id": "seg-0", "path": "out/a.mp4", "media": "video" | "audio", "units": 24,
         "step": 4,                    # the step that wrote it
         "steps": [2, 4],              # the steps that make it from the tree's own files, in order
         "output": "out/film.mp4" | None, "stream": 0 | None, "frames": [0, 23] | None,
         "digest": "...", "sources": [the tree's own files it comes from]}

    A segment whose frames are not found in an output it feeds (the join encoded them again) has
    ``frames: None``: it is still a file with a digest that a change either keeps or does not.
    A place is said only where it is the only one possible: a segment whose frames stand at one
    place of a stream is placed there; what it takes no other segment can take, which may leave
    another segment one place; and so on. Segments whose only places share a frame, and a segment
    that still has several places (the same frames twice in the film, a still scene, two segments
    with the same frames), have ``frames: None``: no place is a guess, and no two segments of a
    stream share a frame. The rows are in the order of the outputs, the placed ones first, by
    stream and first frame.
    """
    made, outputs = graph.get("made", {}), list(outputs)
    readers = {}
    for step in graph.get("steps", ()):
        for name in step.get("reads", ()):
            readers.setdefault(name, set()).add(step["id"])
    behind = {output: _closure(made, [output]) for output in outputs}
    prints, index_of = {}, {}

    def of(path):
        if path not in prints:
            try:
                prints[path] = fingerprint_of(path)
            except (KeyError, ValueError, OSError):
                prints[path] = None
        return prints[path]

    def positions(output, stream):
        """hash -> where it stands in a stream of an output."""
        key = (output, stream["index"])
        if key not in index_of:
            where = {}
            for at, unit in enumerate(of(output)["units"].get(str(stream["index"]), ())):
                where.setdefault(unit[2], []).append(at)
            index_of[key] = where
        return index_of[key]
    rows, hashes_of, feeds_of = [], {}, {}
    for path in sorted(graph.get("written", ())):
        entry = made.get(path)
        if entry is None or entry["step"] is None or path in outputs or not readers.get(path, set()) - {entry["step"]}:
            continue
        mine = of(path)
        if not mine:
            continue
        kind = "video" if _sequence(mine, "video")[1] else "audio"
        _, hashes = _sequence(mine, kind)
        if not hashes:
            continue
        feeds = [output for output in outputs if path in behind[output]]
        hashes_of[path], feeds_of[path] = hashes, feeds
        rows.append({"path": path, "media": kind, "units": len(hashes), "step": entry["step"],
                     "steps": _makers(made, path), "output": feeds[0] if feeds else None, "stream": None, "frames": None,
                     "digest": mine.get("digest"), "sources": product_trace.sources(graph, path)})

    def shared(one, two):
        return one[0] <= two[1] and two[0] <= one[1]
    for output in outputs:
        theirs = of(output)
        for stream in (theirs or {}).get("streams", ()):
            units, where = theirs["units"].get(str(stream["index"]), ()), positions(output, stream)
            places = {}  # a segment that is not placed yet -> the places its frames stand at in this stream
            for row in rows:
                if row["frames"] is None and row["media"] == stream.get("type") and output in feeds_of[row["path"]]:
                    hashes = hashes_of[row["path"]]
                    found = [(start, start + len(hashes) - 1) for start in where.get(hashes[0], ())
                             if start + len(hashes) <= len(units)
                             and all(units[start + at][2] == one for at, one in enumerate(hashes))]
                    if found:
                        places[row["path"]] = found
            by_path = {row["path"]: row for row in rows}
            while True:
                only = {name: found[0] for name, found in places.items() if len(found) == 1}
                sure = [name for name, place in only.items()
                        if not any(other != name and shared(place, theirs_) for other, theirs_ in only.items())]
                if not sure:
                    break
                for name in sure:
                    by_path[name].update(output=output, stream=stream["index"], frames=list(only[name]))
                    del places[name]
                taken = [only[name] for name in sure]
                places = {name: [place for place in found if not any(shared(place, other) for other in taken)]
                          for name, found in places.items()}
                places = {name: found for name, found in places.items() if found}
    rows.sort(key=lambda row: (outputs.index(row["output"]) if row["output"] in outputs else len(outputs),
                               row["frames"] is None, row["stream"] or 0, row["frames"] or [0], row["path"]))
    return [dict({"id": "seg-%d" % number}, **row) for number, row in enumerate(rows)]


def _makers(made, path, only=None):
    """The steps that make ``path`` from the tree's own files, in order (``only``: of these files)."""
    steps = set()
    for name in _closure(made, [path]):
        entry = made.get(name)
        if entry is not None and entry["step"] is not None and (only is None or name in only):
            steps.add(entry["step"])
    return sorted(steps)


def affected(graph, segments, changed, outputs=None):
    """What a change of the files ``changed`` (paths of the tree; new and removed ones too) can
    reach (``outputs``: the declared outputs, else the outputs the segments name)::

        {"segments": [ids],            # the segments that can differ
         "steps": [ids],               # the recorded steps that make them again, each after those it reads from
         "changed": {id: [files]},     # per such segment, the changed files it comes from
         "whole": True | False,        # the segments cannot answer for this change
         "reasons": [...]}             # why: "launcher" (the launcher itself read a changed file),
                                       # "listed" (a new file in a directory a step lists), "direct" (a
                                       # change reaches an output past every segment, or a step on that
                                       # way checked for a changed file), "unreplayable" (a step that
                                       # would be run again cannot be, on its own)

    A file a step only checked for counts as read by it. A changed file nothing read reaches
    nothing.

    This answer is not conservative yet, so no check may rest on it alone: a change is followed
    from a file to what the process that read it wrote. A file read by the process that starts a
    writer (a scene's script, a compiler's wrapper, a header of a compile that failed and ran
    again), a path that two steps write, and a program the launcher itself put in place can be
    reached by a change without ``whole`` or the segment being said. It is for iterating; the
    comparison of the whole film is what holds a change.
    """
    made, steps, changed = graph.get("made", {}), graph.get("steps", ()), set(changed)
    launcher = graph.get("launcher", {})
    known = set(graph.get("read", ())) | set(graph.get("probed", ())) | set(made)
    for entry in made.values():
        known |= set(entry["inputs"])
    reasons = []
    if changed & (set(launcher.get("reads", ())) | set(launcher.get("started", ())) | set(launcher.get("probed", ()))):
        reasons.append(LAUNCHER)
    listed = set(graph.get("lists", ()))
    if any((os.path.dirname(name) or ".") in listed for name in changed - known):
        reasons.append(LISTED)
    probing = {step["id"]: changed & set(step.get("probed", ())) for step in steps}
    # The written files a change reaches: forward from the changed files, until nothing is added
    # (a file that comes from itself through another does not confuse this).
    dirty, grew = set(), True
    while grew:
        grew = False
        for name, entry in made.items():
            if name not in dirty and (name in changed or probing.get(entry["step"])
                                      or any(one in changed or one in dirty for one in entry["inputs"])):
                dirty.add(name)
                grew = True

    def reached(path):
        """The changed files a path comes from (itself, where it changed)."""
        names = _closure(made, [path])
        found = names & changed
        for name in names:
            if name in made:
                found |= probing.get(made[name]["step"], set())
        return found
    paths = {row["path"] for row in segments}
    hit = [row for row in segments if row["path"] in dirty or row["path"] in changed]
    again = set()
    for row in hit:
        again |= set(_makers(made, row["path"], dirty))
    by_id = {step["id"]: step for step in steps}
    if any(not by_id[step].get("replayable", True) for step in again if step in by_id):
        reasons.append(UNREPLAYABLE)
    # A change that reaches an output without passing a segment: no segment shows it.
    seen, queue = set(), sorted({row["output"] for row in segments if row.get("output")} if outputs is None
                                else outputs)
    direct = False
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        entry = made.get(name)
        direct = direct or name in changed or bool(entry is not None and probing.get(entry["step"]))
        if entry is not None:
            queue.extend(one for one in entry["inputs"] if one not in paths)
    if direct:
        reasons.append(DIRECT)
    return {"segments": [row["id"] for row in hit], "steps": _ordered(again, by_id),
            "changed": {row["id"]: sorted(reached(row["path"])) for row in hit},
            "whole": bool(reasons), "reasons": reasons}


def _ordered(again, by_id):
    """Steps in an order a replay can take: each after the steps that wrote what it read (a step can come
    after one that was started later, where both ran at once), else by their numbers."""
    left, found = set(again), []
    while left:
        ready = sorted(step for step in left if not (set(by_id.get(step, {}).get("after", ())) & left))
        found.append(ready[0] if ready else min(left))  # a ring (its steps cannot be replayed anyway): by number
        left.discard(found[-1])
    return found


def _inside(tree, relative):
    """The path of a file of the tree, or None where the name leads out of it."""
    path = os.path.realpath(os.path.join(tree, relative))
    return path if path == tree or path.startswith(tree + os.sep) else None


def _placed(tree, text):
    return text.replace(product_trace.ROOT, tree)


def _stale(tree, step):
    """Why a recorded step cannot be run in this tree any more: a word, or None."""
    if not step.get("replayable", True):
        return UNREPLAYABLE
    recorded = set(step.get("reads", ())) | set(step.get("started", ()))
    for run in step["runs"]:
        where = _inside(tree, run["cwd"]) if run.get("cwd") is not None else None
        if where is None or not os.path.isdir(where):
            return "directory"
        program = run.get("program") or ""
        if program.startswith(product_trace.ROOT) and not os.path.isfile(_placed(tree, program)):
            return "program"
        if not program.startswith(product_trace.ROOT) and not os.path.isfile(program) \
                and not shutil.which(run["argv"][0] if run["argv"] else ""):
            return "program"
        for word in run["argv"][1:]:
            path = os.path.normpath(os.path.join(where, _placed(tree, word)))
            if path.startswith(tree + os.sep) and path[len(tree) + 1:] in recorded and not os.path.exists(path):
                return "file"
    return None


def _opened(tree, channel):
    """The descriptor of a step's channel that is a file."""
    if channel["kind"] != "file":
        return os.open(os.devnull, os.O_RDWR)
    path = _inside(tree, channel["path"])
    if path is None:
        raise OSError("a recorded file leads out of the tree")
    flags = {"read": os.O_RDONLY, "truncate": os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
             "append": os.O_WRONLY | os.O_CREAT | os.O_APPEND}.get(channel.get("mode"), os.O_WRONLY | os.O_CREAT)
    return os.open(path, flags, 0o666)


def _run(tree, step, env, deadline):
    """Run one step's commands with their pipes and files: (status, extra)."""
    channels, ends, started, logs = step.get("channels", ()), {}, [], []
    uses = {index: {"r": set(), "w": set()} for index in range(len(channels))}
    for number, run in enumerate(step["runs"]):
        if run["stdin"] is not None:
            uses[run["stdin"]]["r"].add(number)
        for name in ("stdout", "stderr"):
            if run[name] is not None:
                uses[run[name]]["w"].add(number)
    shell = shutil.which("bash")

    def close(index, side):
        fd = ends.get(index, {}).pop(side, None)
        if fd is not None and fd not in ends.get(index, {}).values():
            os.close(fd)

    def wait(numbers):
        for number in numbers:
            left = deadline - time.monotonic()
            if left <= 0:
                raise subprocess.TimeoutExpired("replay", 0)
            started[number].wait(timeout=left)
    try:
        for index, channel in enumerate(channels):
            if channel["kind"] == "pipe":
                read, write = os.pipe()
                ends[index] = {"r": read, "w": write}
            else:
                fd = _opened(tree, channel)
                ends[index] = {"r": fd, "w": fd}
        for number, run in enumerate(step["runs"]):
            wait(run.get("after", ()))
            argv = [_placed(tree, word) for word in run["argv"]]
            program = _placed(tree, run.get("program") or "")
            if not os.path.isfile(program):
                program = shutil.which(argv[0]) or argv[0]
            variables = dict(os.environ if env is None else env)
            for name in run.get("env", {}).get("unset", ()):
                variables.pop(name, None)
            variables.update({name: _placed(tree, value) for name, value in run.get("env", {}).get("set", {}).items()})
            words = [program, *argv[1:]]
            if shell:  # the limit of processes, and the name the command was started under
                words = [shell, "-c", 'ulimit -u "$1" 2>/dev/null; name=$2; shift 2; exec -a "$name" "$@"',
                         "replay", str(PROCESSES), argv[0], program, *argv[1:]]
            log = tempfile.TemporaryFile()
            logs.append(log)
            streams = {name: (ends[run[name]]["r" if name == "stdin" else "w"] if run[name] is not None else
                              subprocess.DEVNULL if name == "stdin" else log) for name in ("stdin", "stdout", "stderr")}
            started.append(subprocess.Popen(words, cwd=_inside(tree, run["cwd"]), env=variables, close_fds=True,
                                            start_new_session=True, **streams))
            for index, use in uses.items():  # an end no later command needs is closed, so that a reader ends
                for side in ("r", "w"):
                    if use[side] and max(use[side]) <= number:
                        close(index, side)
        wait(range(len(started)))
    except subprocess.TimeoutExpired:
        return "timed_out", {}
    except OSError as error:
        return "failed", {"shown": str(error)[:SHOWN]}
    finally:
        for process in started:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except OSError:
                    pass
                process.wait()
        for index in list(ends):
            for side in ("r", "w"):
                close(index, side)
    codes = [process.returncode for process in started]
    # As each ended in the trace: with that status, and a command that a signal ended then (no status is
    # recorded of it) by a signal again. One that ends by itself now, with 0 too, did not run as it did.
    if all(code < 0 if run.get("exit") is None else code == run["exit"] for code, run in zip(codes, step["runs"])):
        for log in logs:
            log.close()
        return "ran", {"exit": codes}
    shown = b""
    for log in logs:
        log.seek(0)
        shown += log.read()
        log.close()
    return "failed", {"exit": codes, "shown": shown[-SHOWN:].decode("utf-8", "replace")}


def _stood(tree, name):
    """What tells the file at ``name`` of the tree from another that stands there later (its inode, its
    size and the times of its last change), or None where no regular file of the tree is there."""
    path = _inside(tree, name)
    if not path or os.path.islink(path) or not os.path.isfile(path):
        return None
    status = os.stat(path)
    return status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns


def _set_back(tree, name, back=BACK):
    """Set the time of the file at ``name`` of the tree, a file that stands where a step is to write,
    BACK from what it is (``back``: the other way, to put it where it was): a write of the step's
    then shows in the file's time however coarsely the file system keeps times. (Lustre and NFS
    keep whole seconds: a file that is written again in the second it was written in, with as many
    bytes, has the times it had.) A file whose time cannot be set (another user's) keeps it, and
    is told from a written one as finely as its file system keeps times."""
    path = _inside(tree, name)
    try:
        status = os.stat(path)
        os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns - back))
    except (OSError, OverflowError, TypeError, ValueError):
        pass


def replay(tree, graph, steps, env=None, timeout=600.0, keep=False):
    """Run recorded steps again in ``tree``, a tree that holds a build of the same commands: each
    step's commands with their arguments, directories, pipes, the files on their standard streams
    and the variables they were given beyond the launcher's (``env``: the launcher's environment,
    this process's where None; where the graph is of several logs, a list with the environment of
    each log's launcher, in the logs' order, or one for all). One row a step, in the order given::

        {"step": 4, "status": "ran" | "failed" | "timed_out" | "stale" | "not_run", "seconds": 1.2}

    ``ran`` (with ``exit``, how each command ended: its status, or a signal's number below 0):
    every command ended as it ended in the trace, with that status, or by a signal where a signal
    ended it then (which signal a trace's graph does not say); and every file is there that the
    graph names this step the last writer of and that the step did not itself read. ``failed``
    (with ``exit``, ``shown``, ``missing``, ``unwritten``): it did not. ``stale`` (with ``why``):
    the recorded step no longer fits the tree (its program or a file its arguments name is gone,
    its directory is gone, it cannot be run on its own); the caller renders the whole instead. After a step that did not run, the others are ``not_run``.
    The files a step made, and did not read, are removed before it runs, so that an old file is
    never taken for a new one. ``timeout`` is each step's, in seconds.

    ``keep``: the tree is not this replay's to clear (an author's workspace, whose every file is
    handed in or is the author's own): no file of it is removed. A file that stands where a step
    is to write stays, and has to be another file when the step has ended (_stood): where it is
    still the one that stood there, the step did not write it (``unwritten``), and the step is
    ``failed`` as with a file that is missing. While the step runs, the file's time is set back
    (_set_back), so that a write shows whatever times the file system keeps; a file the step left
    as it stood has its own time again afterwards. (A step that writes only what is not there
    yet, as a build tool may, is so failed over its own earlier output: whoever keeps the tree
    removes that file and runs the step again.)
    """
    tree = os.path.realpath(str(tree))
    by_id = {step["id"]: step for step in graph.get("steps", ())}
    made, rows, stopped = graph.get("made", {}), [], False
    for number in steps:
        step = by_id.get(number)
        if stopped or step is None:
            rows.append({"step": number, "status": "not_run" if stopped else "stale", "seconds": 0.0,
                         **({} if stopped else {"why": "unknown"})})
            stopped = True
            continue
        why = _stale(tree, step)
        if why:
            rows.append({"step": number, "status": "stale", "seconds": 0.0, "why": why})
            stopped = True
            continue
        mine = [name for name in step.get("writes", ()) if made.get(name, {}).get("step") == number
                and name not in step.get("reads", ())]
        stood = {}  # keep: what stands where the step writes, each with its time set back while the step runs
        began = time.monotonic()
        given = env[step.get("log", 0)] if isinstance(env, (list, tuple)) else env  # a launcher's, log by log
        try:
            for name in mine:
                path = _inside(tree, name)
                if not path or not os.path.isfile(path) or os.path.islink(path):
                    continue
                if keep:
                    _set_back(tree, name)
                    stood[name] = _stood(tree, name)
                else:
                    os.unlink(path)
            status, extra = _run(tree, step, given, began + float(timeout))
        finally:  # a file the step left as it stood has its own time again, however the step ended
            unwritten = [name for name in stood if _stood(tree, name) == stood[name]]
            for name in unwritten:
                _set_back(tree, name, -BACK)
        if status == "ran":
            missing = [name for name in mine if not os.path.isfile(os.path.join(tree, name))]
            if missing or unwritten:
                status, extra = "failed", {**extra, **({"missing": missing} if missing else {}),
                                           **({"unwritten": unwritten} if unwritten else {})}
        rows.append({"step": number, "status": status, "seconds": round(time.monotonic() - began, 3), **extra})
        stopped = status != "ran"
    return rows


def _json(path):
    try:
        with open(path, encoding="utf-8") as source:
            found = json.load(source)
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def workspace(directory=".", numbers=(), timeout=None):
    """``nanolize product-replay [STEP ...]``, the command of an author of a product job: the
    recorded steps that the feedback of the authoring workspace at ``directory`` lists
    (feedback.product.replay: job_tools.product_steps.told and recorded), run again there by
    ``replay`` with ``keep``; all of them, or those of ``numbers``, in the list's order. An author
    that runs the list's commands in a loop or a pipe of its own reads the status of the last one;
    this says of every step how it ended::

        {"schema_version": 1, "operation": "product_replay", "workspace": ..., "timeout": seconds,
         "steps": [replay's rows], "ran": how many of them ran, "more": the recorded steps the list leaves out}

    A row also says how the original's commands ended where the step's ended otherwise
    (``recorded_exit``: a status each, None for a signal), how many of the files it writes were not
    looked for (``unchecked``: the list names some of them) and the variables it was not given
    (``untold``, ``untold_more``). A step the list holds no recording of (the recording cannot run
    it on its own) is ``stale``.

    Nothing of the original's render reaches the steps but what the list holds, and the list holds
    no value of a variable (recorded). The launcher's environment is this process's with the
    environment the workspace's contract declares over it: the block's, then that of the build
    step or the command a step ran under. A variable the launcher itself gave a step is given
    only where its value was a path of the tree; the row names the others, and the step has
    them only as this process's environment does. ``timeout`` is each step's, in seconds: the
    longest a declared command or build step may take where none is given (a step is a part of
    one), 600 where the contract names none. The command builds nothing: a step starts its
    program as it stands in the workspace. Asked to end (SIGTERM, SIGHUP, an interrupt), it ends
    the processes of the step that is running and puts back the time of a file it had set back
    (replay), and leaves; a process that is killed outright can do neither.
    ValueError where the workspace's feedback lists no steps, or not one of ``numbers``.
    """
    from .rewrite import CONTROL
    top = os.path.realpath(str(directory))
    listed = (_json(os.path.join(top, CONTROL, "feedback.json")).get("product") or {})
    rows = [row for row in listed.get("replay") or () if isinstance(row, dict) and type(row.get("step")) is int] \
        if isinstance(listed, dict) else []
    if not rows:
        raise ValueError("The feedback of this workspace lists no recorded steps (feedback.product.replay in %s): run "
                         "the declared commands of the contract." % os.path.join(CONTROL, "feedback.json"))
    unknown = sorted(set(numbers) - {row["step"] for row in rows})
    if unknown:
        raise ValueError("The feedback lists no recorded step %s: its steps are %s." % (
            ", ".join(map(str, unknown)), ", ".join(str(row["step"]) for row in rows)))
    rows = [row for row in rows if not numbers or row["step"] in numbers]
    declared = _json(os.path.join(top, CONTROL, "contract.json")).get("product")
    declared = declared if isinstance(declared, dict) else {}

    def entries(key):
        return [entry for entry in declared.get(key) or () if isinstance(entry, dict)]

    def environment(under):
        """The launcher's, here: this process's, the block's over it, then the entry's a step ran under."""
        kind, name = under if isinstance(under, list) and len(under) == 2 else (None, None)
        if kind == "build":  # the build step of that place in the block's list
            entry = dict(enumerate(entries("build"))).get(name, {})
        else:
            entry = next((one for one in entries("commands") if kind == "command" and one.get("id") == name), {})
        return {**os.environ, **{str(key): str(value) for part in (declared, entry)
                                 for key, value in (part.get("env") or {}).items()}}
    environments, steps, told = [], [], {}
    try:
        for row in rows:
            record = row.get("recorded") if isinstance(row.get("recorded"), dict) else {}
            runs, commands = record.get("runs") or [], row.get("commands") or []
            told[row["step"]] = record
            if not runs or len(runs) != len(commands):  # the recording cannot run it on its own (why_not)
                steps.append({"id": row["step"], "runs": [], "replayable": False})
                continue
            given = environment(record.get("under"))
            if given not in environments:
                environments.append(given)
            steps.append({"id": row["step"], "log": environments.index(given), "reads": [],
                          "writes": list(record.get("writes") or ()), "channels": list(record.get("channels") or ()),
                          "runs": [{**run, "argv": [str(word) for word in words]} for run, words in zip(runs, commands)]})
        made = {name: {"step": step["id"]} for step in steps for name in step.get("writes", ())}
        limits = [entry.get("timeout") for entry in (*entries("commands"), *entries("build"))]
        seconds = float(timeout or max((limit for limit in limits if type(limit) in (int, float) and limit > 0), default=600))

        def leave(number, frame):  # asked to end: what replay does on its way out is done, as for an interrupt
            raise SystemExit(128 + number)
        before = {}
        for number in (signal.SIGTERM, signal.SIGHUP):
            try:
                before[number] = signal.signal(number, leave)
            except ValueError:  # not the main thread of its process: the caller's own handlers stand
                pass
        try:
            found = replay(top, {"steps": steps, "made": made}, [step["id"] for step in steps], env=environments,
                           timeout=seconds, keep=True)
        finally:
            for number, handler in before.items():
                signal.signal(number, signal.SIG_DFL if handler is None else handler)
    except (TypeError, KeyError, AttributeError, IndexError) as error:
        raise ValueError("The feedback's list of recorded steps is not as a job writes it (%s: %s): run the declared "
                         "commands of the contract." % (type(error).__name__, error)) from None
    for row in found:
        record = told.get(row["step"]) or {}
        runs = [run for run in record.get("runs") or () if isinstance(run, dict)]
        if row["status"] == "failed" and "exit" in row and not ("missing" in row or "unwritten" in row):
            row["recorded_exit"] = [run.get("exit") for run in runs]
        if row["status"] in ("ran", "failed", "timed_out"):
            names = sorted({name for run in runs for name in (run.get("env") or {}).get("untold") or ()})
            more = sum((run.get("env") or {}).get("untold_more") or 0 for run in runs)
            row.update({**({"untold": names} if names else {}), **({"untold_more": more} if more else {})})
        if row["status"] == "ran" and record.get("writes_more"):
            row["unchecked"] = record["writes_more"]
    return {"schema_version": 1, "operation": "product_replay", "workspace": top, "timeout": seconds, "steps": found,
            "ran": sum(row["status"] == "ran" for row in found),
            **({"more": listed["replay_more"]} if type(listed.get("replay_more")) is int and not numbers else {})}


def said(result):
    """What ``nanolize product-replay`` prints of ``workspace``'s answer: one line a step, which
    begins with its number and ``ran``, ``failed`` or ``not run`` and says how it ended; below a
    step that failed, what its commands printed last, set in; and a last line that counts."""
    def ended(codes):
        return ", ".join("signal %d" % -code if code < 0 else "exit %d" % code for code in codes)

    def without(row):
        names = ", ".join(row.get("untold") or ())
        if row.get("untold_more"):
            names += (" and " if names else "") + "%d more" % row["untold_more"]
        return ("; the project's launcher gave the original's %s, which this step had only as your environment has them"
                % names if names else "")
    lines = []
    for row in result["steps"]:
        status, took = row["status"], "%.1f s" % row["seconds"]
        if status == "ran":
            unchecked = "; %d more of the files it writes were not looked for" % row["unchecked"] if row.get("unchecked") else ""
            line = "ran (%s; %s%s)%s" % (ended(row["exit"]), took, unchecked, without(row))
        elif status == "failed" and (row.get("missing") or row.get("unwritten")):
            parts = [words for words in (
                "did not write " + ", ".join(row.get("missing") or ()) if row.get("missing") else "",
                "left %s as it stood before the step: remove it and run the step again"
                % ", ".join(row.get("unwritten") or ()) if row.get("unwritten") else "") if words]
            line = "failed (it ended as the original's did, %s, and %s; %s)%s" % (
                ended(row["exit"]), " and ".join(parts), took, without(row))
        elif status == "failed" and "exit" in row:
            recorded = ", ".join("a signal" if code is None else "exit %d" % code for code in row.get("recorded_exit") or ())
            line = "failed (%s, where the original's ended with %s; %s)%s" % (ended(row["exit"]), recorded or "another", took,
                                                                           without(row))
        elif status == "failed":
            line = "failed (it could not be started: %s)" % " ".join(str(row.get("shown") or "").split())
        elif status == "timed_out":
            line = "failed (it had not ended after %d s, the time a step has here, and was stopped: --timeout gives a " \
                   "step more)%s" % (result["timeout"], without(row))
        elif status == "stale":
            line = "not run (%s)" % {
                UNREPLAYABLE: "the recording cannot run this step on its own: the declared command runs it",
                "directory": "the directory it ran in is not in this workspace",
                "program": "its program is not here: build it first, by the contract's build steps or as the project's launcher does",
                "file": "a file its arguments name is not here",
            }.get(row.get("why"), "the feedback lists no such step")
        else:
            line = "not run (a step before it did not run as the original's did)"
        lines.append("step %d: %s" % (row["step"], line))
        if status == "failed" and "exit" in row and row.get("shown"):
            lines.extend("    " + text for text in row["shown"].splitlines() if text.strip())
    lines.append("%d of %d steps ran as the original's did%s" % (
        result["ran"], len(result["steps"]),
        "; %d more recorded steps are not in the feedback's list, and the declared commands run them" % result["more"]
        if result.get("more") else ""))
    return "\n".join(lines)


def bisect(items, test, limit=TESTS):
    """Among changed files, the ones to keep and the ones to take back: ``(kept, dropped)``, each in
    the order of ``items``.

    ``test(subset)`` answers True where the film's segments are the same with these changes alone,
    False where they differ, None where the question has no answer (the subset does not build). The
    dropped files are a smallest set found whose removal gives True: no single one of them can be
    kept as well. Only a True counts, so the kept changes were tested together and passed; without
    a True (also after ``limit`` trials) everything is dropped. Nothing is asked twice.
    """
    items = list(items)
    asked, trials = {}, [0]

    def passes(dropped):
        kept = tuple(item for item in items if item not in dropped)
        if kept not in asked:
            if trials[0] >= limit:
                return False
            trials[0] += 1
            asked[kept] = test(list(kept)) is True
        return asked[kept]
    if not items or passes(frozenset()):
        return items, []
    if not passes(frozenset(items)):  # not even the unchanged files pass: nothing here can be judged
        return [], items
    dropped, parts = list(items), 2
    while len(dropped) >= 2:
        size = max(1, (len(dropped) + parts - 1) // parts)
        chunks = [dropped[at:at + size] for at in range(0, len(dropped), size)]
        smaller = next((chunk for chunk in chunks if passes(frozenset(chunk))), None)
        if smaller is None:
            smaller = next(([item for item in dropped if item not in chunk] for chunk in chunks
                            if len(chunks) > 2 and passes(frozenset(dropped) - set(chunk))), None)
            if smaller is not None:
                parts = max(parts - 1, 2)
        else:
            parts = 2
        if smaller is not None:
            dropped = smaller
        elif parts < len(dropped):
            parts = min(len(dropped), parts * 2)
        else:
            break
        if trials[0] >= limit:
            break
    return [item for item in items if item not in dropped], [item for item in items if item in dropped]


def main(argv=None):
    """``python -m nanolize.product_segments replay --tree T --graph graph.json --steps 2,4``: the
    replay as one command, for a caller that runs it in a sandbox; prints the rows as JSON.
    ``--env FILE``: the launchers' environments as JSON, one mapping a log in the logs' order (or
    one mapping for all); without it the steps run in this process's environment, which a graph
    of several logs is refused for (a build step's launcher and the command's had their own)."""
    parser = argparse.ArgumentParser(prog="python -m nanolize.product_segments")
    parser.add_argument("action", choices=["replay"])
    parser.add_argument("--tree", required=True)
    parser.add_argument("--graph", required=True)
    parser.add_argument("--steps", required=True)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--output")
    parser.add_argument("--env")
    options = parser.parse_args(argv)
    with open(options.graph, encoding="utf-8") as source:
        graph = json.load(source)
    env = None
    if options.env:
        with open(options.env, encoding="utf-8") as source:
            env = json.load(source)
    elif len({step.get("log", 0) for step in graph.get("steps", ())}) > 1:
        parser.error("--env is needed for a graph of several logs: one environment a log")
    rows = replay(options.tree, graph, [int(word) for word in options.steps.split(",") if word.strip()],
                  env=env, timeout=options.timeout)
    text = json.dumps(rows, indent=1, sort_keys=True)
    if options.output:
        with open(options.output, "w", encoding="utf-8") as target:
            target.write(text + "\n")
    else:
        print(text)
    return 0 if all(row["status"] == "ran" for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
