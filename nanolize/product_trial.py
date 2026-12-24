# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A trial of a product before its job: the quick render of the original, twice.

A product job's contract is the file a render command writes (product_contract). Whether a block
can be a contract at all is learned late in a job: that a command does not run where the job's
checks run, that it writes its film somewhere else than the block says, that two renders of the
same commit are not the same film, that the node has no decoder. ``prepare`` (the tool
``prepare_product``) learns it before a review exists, as the trial of a job's checks does for
checks (check_trial), and makes the manifest the review is started with.

It renders EVERY declared command of the block once, under a trace, each in a fresh export of the
checkout's commit of its own: the need set and the units are what all of them read, as a job's
freeze finds them (a block of three films whose trial traced one would get the units of that
film alone, and no author for the others). Then the one command a job compares while it works
(product_contract.probe: the ``probe`` command, else the first ``full`` one) is rendered a
second time, told which intermediate files its first render found: whether the original
renders the same film twice is asked of that command. The renders run where the job's checks
would run: on a compute node through the review's ``check_executor`` setting (each command of
each render a batch of its own, as a job's are), or here (check_executor.detect decides, as for
a job; without a ``state_root`` nothing goes to a node). As the two renders of a job's reference are
(job_tools.product). Whether the two renders are the same film is decided by the rule the freeze
decides it by (product_runs.held, alike), so what the trial says of a block's command is what
the freeze finds of it. The batch is
the one a job sends (product_runs.product), started from a job worker's environment and kept
from what a job keeps its checks from (check_trial._as_job). Nothing is written into the
checkout.

The answer (the trial's record, ``<state>/jobs/product-trials/<id>/trial.json``):

- ``status``: ``ready`` (every command rendered, and the compared one both times) or ``failed`` (``reason``:
  ``not_rendered``, ``product_tool_missing``, ``sandbox_missing`` (where the renders would run
  there is no usable sandbox program, and a product's commands are run confined or not at all:
  a job would render nothing either), ``node_unavailable`` (no node was reached; also where,
  of the several batches on a scheduler, a later one ran on another kind of node or was
  fingerprinted by another decoder than the first: ``where.unavailable.cause`` then says
  ``other_node_kind`` or ``decoder_changed``, and the renders say nothing of the block)); while its worker runs,
  ``running`` (with ``stage``), and ``interrupted`` where the worker is gone without a record;
- ``command`` (the compared one), and ``renders``: one row for each of its two renders,
  {"status" (product_runs.STATUSES), "seconds", "where": "node" | "local"} and, of one that is
  not rendered, what a host corrects the block by: ``shown`` (the last lines of the build or of
  the run, the project's own words: data), ``missing`` (each declared output that was not made,
  and why), ``written_media`` (the files the run wrote whose names say video, sound or
  picture, from the trace: where the film went) and ``refused`` (what the tracer refused a
  command that ended by itself without its film, ["io_uring"], where it was not rendered once
  more without the refusal: such a program may need what it was refused). ``commands``: such a row for the traced render
  of EVERY declared command, with its ``id`` and ``tier``;
- ``reproducible``: whether the two renders are the same film (the outputs' fingerprints, and
  those of the segments both renders have); None where one did not render. ``difference`` says
  of a film that is not the same which streams differ and from which frame, in counts, and
  whether the two differ in more than content (``structural``: another number of frames,
  another timing, another fact of a stream), which no tolerance covers;
- ``acceptance`` ({"asked", "mode", "why", "because"}, and {"from", "said"} where one output of one
  command gave the reason: which output of which command in which render, and what the renders'
  records said of it, as a job's contract keeps them; ``render`` is "first", the traced render of
  that command, or "2" where the second film of the compared command differs from the first in
  more than its pictures, a film by its place as the freeze's rule names one; ``said`` may hold
  what a render printed and the words of an error of the system, a path of this machine among
  them, which the caller reads as data): what a job of the block would be compared
  by. ``asked`` is the block's ``accept`` (product_contract.asked: "visual" unless it says
  "exact"). Where that is "visual" and the block has no space, the traced render of every command
  is asked for the pictures its encoder reads, as the first render of a job's freeze is
  (job_tools.product._asking), and ``mode`` is "visual" where every output of every command is
  encoded from picture files by a step that writes the same film again, and the two renders of
  the compared command differ, if at all, in the frames of the first video stream alone. Else
  ``mode`` is "exact" (the job compares the films themselves), ``why`` is the reason a job's
  contract would seal (product_contract.WHYS) and ``because`` says it in words. The freeze's own
  rule decides it (job_tools.product._acceptance), of one render where the freeze has two of
  every command: a forecast, and the freeze decides;
- ``trace``: ``strace`` where every command's render was traced, else ``none`` with
  ``trace_reason`` (the first command whose trace log could not be read, with why, where a
  render's record says so; else why this machine traces nothing; else that a command left no graph);
- ``need`` ({"files", "tokens", "listed"}): the tracked files the traced renders of all the
  commands read, started or looked for, with the commands' own scripts (product_trace.need of
  their graphs taken together, the narrow set: what a job's first candidate is made of); ``wide_files`` beside them where the wide set, which holds also
  the tracked entries of the directories the render listed, is larger (a job falls back to it
  where the narrow set does not render the same); every tracked file where there was no trace.
  ``left_out`` ({"files", "by_directory", "listed"}): the tracked files that are not among them:
  what NO declared command read;
- ``units`` and ``segments``: the units a job's authors would work on, cut from all the commands'
  graphs together (product_manifest.survey: each with its ``files`` and ``tokens``, and with
  ``wide`` and ``wide_tokens``, how many of them only the wide need set holds) and how many
  segments of the compared command's film were found and placed (product_segments.table);
- ``manifest_path``: the generated manifest (product_manifest.manifest), written to ``output``
  (a new ``.json`` file outside the repository) or, without one, into the trial's folder;
- ``comparison_seconds``: {"probe": what one comparison of a candidate takes at the compared
  command (the export's build, the run and the reading of what it wrote: the slower of its two
  renders), "full": what one takes at the tier ``full``: the same of every ``full`` command's
  render, together; where the owner's executor lets several render batches be outstanding
  together and the renders ran on nodes (``render_batches``, which the record then names), what
  they take with that many at once and no wait in the queue (product_batches.estimate)};
- ``tools`` ({"ffmpeg": version, "build": what it was built of}), ``where`` (node or local, and
  the node's kind), ``notes``.

On a scheduler the batches are sent one after another, each when the one before it has answered.
An owner whose executor says ``render_batches`` above 1 lets that many be outstanding together
(product_batches): one batch is sent alone, since the others are held to its kind of node (the
one whose command has the shortest time limit, product_runs._leader, and no longer always the
first), and the second render of the compared command waits for that command's first render,
whose intermediate files it is told; the answers are read in the order of the batches, by the
code that reads them one after another. A batch that was sent alone and got no node, or rendered
nothing, ends the trial with no other batch sent. Each batch waits for its node as long as the
owner's ``queue_timeout`` says (QUEUE_SECONDS without one).

A render takes as long as the project's command takes, and a batch waits for its node: longer
than a client waits for one tool call. So ``prepare`` does not render: a detached worker does
(``_work``, started and watched as the worker of a check trial is), and the call waits
WAIT_SECONDS for it and then answers that the trial runs, with its id. The same call with that
id (``trial_id``) reads on, starts nothing and needs no authorization. A call for the same
request while its trial runs starts no second one. ``run`` is the trial itself, for a caller
that waits for all of it.
"""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path, PurePosixPath

OPERATION = "product_trial"
DIRECTORY, RECORD, MANIFEST = "product-trials", "trial.json", "manifest.json"
RENDERS = ("first", "second")  # the two renders of a trial, by the names their batch knows them by
WAIT_SECONDS = 100  # what a call waits for its trial before it answers that the trial still runs
QUEUE_SECONDS = 600  # the most the trial's batch waits for a compute node
MAX_LISTED = 200  # paths a record lists of the files that are needed, and of those that are not
MAX_WRITTEN = 20  # files a row names of those a run wrote whose names say media
STATUSES = ("ready", "failed", "running", "interrupted")
REASONS = ("not_rendered", "product_tool_missing", "sandbox_missing", "node_unavailable")
# Why the batches of one trial are not one answer (product_runs.REASONS): the nodes' doing, never the block's.
APART = {"other_node_kind": "another kind of node than the first", "decoder_changed": "another decoder than the first"}
# By its name alone: what a host is shown of a run that did not make its declared output (written_media).
MEDIA_SUFFIXES = frozenset({".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpg", ".mpeg", ".ts", ".gif", ".apng",
                            ".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".png", ".jpg", ".jpeg", ".exr",
                            ".tif", ".tiff", ".bmp", ".ppm", ".y4m", ".yuv"})
READ_ON = ("The trial runs in a worker of its own, which no call ends. Call prepare_product again with the same "
           "arguments and this id as trial_id: that call reads on and starts nothing, and it returns the trial's "
           "record once the trial has ended.")
ALREADY = ("A trial of this request (the same commit, the same block, the same executor setting and output) already "
           "runs in this state, and this call started nothing: no second batch goes out beside it. ")
INTERRUPTED = ("The worker that ran this trial ended before it wrote a record (reason: stopped, it was asked to end; "
               "worker_gone, it was no longer there): nothing of it counts. Call again without trial_id to make a new "
               "trial.")
NOT_SAME = ("The two renders of the same commit are not the same film: a job of this block freezes in tolerance mode "
            "(it renders the original a third time and holds a candidate to what the original's own renders differ "
            "by).")
NOT_SAME_PICTURES = ("The two renders of the same commit are not the same film: a job of this block renders the original "
                     "a third time and compares its candidates by the pictures the encoder reads, each bound widened to "
                     "one and a half times what the original's own pictures differ by where that is more.")
STRUCTURAL = ("The two renders of the same commit differ in more than the content of their frames (another number of "
              "frames, another timing or another fact of a stream): no tolerance covers that, and a job of this block "
              "stops at its freeze. Make the command render the same film twice before a job is started.")
NOT_PICTURES = ("A job of this block would not compare its candidates by the pictures the encoder reads, as the block "
                "asks, but by the films themselves: %s.")
UNTRACED = ("The renders could not be traced here, so nothing says which files they read: every tracked file is "
            "needed, no file is left out, and the units follow the directories.")
NOWHERE = ("No manifest was written: the call named no output and no state_root, and a trial that keeps nothing has "
           "no folder to keep one in.")
UNTRACEABLE = "a render that is started as the job starts it cannot be traced where the trial ran"
UNCOMMITTED = ("The checkout holds changes that are not committed: the trial rendered the commit, and a job renders "
               "the commit.")


def _home(state):
    """The folder that holds a product trial's folder: the review's (``state``: its ``jobs``
    directory), or the account's own for trials that keep nothing (check_trial._home)."""
    from . import check_trial
    return state / DIRECTORY if state is not None else check_trial._home(None)


def _checked(root, state, output, block):
    """What a trial is asked for, checked before anything runs or is made: the commit of the
    checkout and where the manifest goes (None without ``output``). ValueError for a checkout
    without a commit, a state inside the repository, an ``output`` that is no new ``.json``
    file outside the repository, and a block that the review of its manifest would refuse
    whatever the units are (execution_readiness.product_block_issues: a declared output that is
    a file of the original or lies below one, a program that is no file of the original where no
    build step could make it), with the review's own words: no film is rendered twice for a
    block that no job can be started with."""
    from . import execution_readiness, workflow
    head = workflow._git_head(root)
    if not head:
        raise ValueError("The product is rendered in exports of a commit, and " + str(root) + " is no Git checkout "
                         "with one")
    issues = execution_readiness.product_block_issues(root, block, head=head)  # by the files of the commit that is rendered
    if issues:
        raise ValueError("The review of this product block would refuse it, so nothing was rendered. "
                         + " ".join(issue["detail"] for issue in issues[:3]))
    if state is not None and state.parent.is_relative_to(root):
        raise ValueError("Execution state must be outside the original repository")
    if output is None:
        return head, None
    path = Path(output).expanduser()
    if path.is_symlink():
        raise ValueError("output cannot be a symbolic link")
    path = path.resolve()
    if path.suffix.lower() != ".json":
        raise ValueError("output must have a .json extension")
    if path.exists():
        raise ValueError("output already exists; a trial replaces nothing: name a new file for each trial")
    if path.is_relative_to(root):
        raise ValueError("output must lie outside the repository: a file written there is a file of the original")
    return head, path


GIT_SECONDS = 300          # what one call of Git on the checkout may take
GROUP_BYTES = 64 * 1024 * 1024  # of files read from the commit in one call (one larger file is a call of its own)


def _git(root, *arguments, data=None):
    """Git on the checkout ``root``, started by the one helper that decides which repository a
    command of Git's reads (repository.run_git: no hooks, no maintenance, bounded in time, none of
    the variables that point Git elsewhere): the finished process, its output in bytes. Git is
    started nowhere else in this module."""
    from . import repository
    return repository.run_git(Path(root), *arguments, timeout=GIT_SECONDS, input=data)


def _tracked(root, head):
    """The files of the commit ``head`` below ``root``, relative to it."""
    try:
        done = _git(root, "ls-tree", "-r", "-z", "--name-only", head)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        raise ValueError("The files of the commit could not be listed: " + " ".join(str(error).split())[:300]) from None
    if done.returncode:
        raise ValueError("The files of the commit could not be listed: " + done.stderr.decode("utf-8", "replace").strip()[:300])
    return sorted(os.fsdecode(name) for name in done.stdout.split(b"\0") if name)


def _uncommitted(root):
    try:
        done = _git(root, "status", "--porcelain", "--untracked-files=no")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and bool(done.stdout.strip())


def _tokens(root, head, names):
    """{name: tokens} of the files ``names`` of the commit ``head`` that are text, counted as the
    code-size measurement counts a file (code_size: one pinned tokenizer, each file by itself).
    A file that is no text has no entry."""
    from . import code_size
    if not names:
        return {}
    encoder, found = code_size._tokenizer(), {}
    # What Git is asked for, a line each: a name with a line break in it cannot be asked for and has no entry.
    asked = [(name, (head + ":./" + name + "\n").encode("utf-8", "surrogateescape")) for name in names if "\n" not in name]
    try:
        sized = _git(root, "cat-file", "--batch-check", data=b"".join(line for _, line in asked))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return found
    # The files, in groups that are read in one call each: what one call returns is held in memory once.
    groups, held = [[]], 0
    for (name, line), said in zip(asked, sized.stdout.split(b"\n") if sized.returncode == 0 else ()):
        header = said.split()
        if len(header) != 3 or header[1] != b"blob":
            continue  # no file of the commit: a tree, a submodule's entry, a name the commit does not hold
        size = int(header[2])
        if groups[-1] and held + size > GROUP_BYTES:
            groups.append([])
            held = 0
        groups[-1].append((name, line, size))
        held += size
    for group in groups:
        try:
            read = _git(root, "cat-file", "--batch", data=b"".join(line for _, line, _ in group)) if group else None
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            continue
        at = 0
        for name, _, size in group if read is not None and read.returncode == 0 else ():
            start = read.stdout.find(b"\n", at) + 1  # past the object's own line: its name, kind and size
            if start == 0 or start + size > len(read.stdout):
                break  # Git said less than it was asked: nothing more is read from this answer
            data, at = read.stdout[start:start + size], start + size + 1
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if "\0" not in text:
                found[name] = len(encoder.encode_ordinary(text))
    return found


def _by_directory(names):
    """How many of ``names`` lie below each top directory ("." for a file at the top)."""
    found = {}
    for name in names:
        top = PurePosixPath(name).parts[0] if "/" in name else "."
        found[top] = found.get(top, 0) + 1
    return dict(sorted(found.items()))


def _row(found, command, where):
    """The render of ``command`` in one render of the batch's answer, as a row of the trial's
    ``renders`` and ``commands`` (see the module). ``seconds``: what that command's export took
    in all (its build, its run, the reading of what it wrote)."""
    from . import check_trial
    if "commands" not in found:  # its export could not be made, or its batch never ran
        return {"status": "failed", "reason": found.get("reason") or "not_rendered", "seconds": 0.0, "where": where,
                **({"shown": check_trial._tail(found["export_error"])} if found.get("export_error") else {})}
    if command["id"] not in found["commands"]:  # the batches of the render ended before this command's
        return {"status": "failed", "reason": "not_rendered", "seconds": 0.0, "where": where}
    record, build = found["commands"][command["id"]], found.get("build") or {}
    row = {"status": record["status"], "seconds": record.get("render_seconds", found.get("seconds", 0.0)), "where": where,
           **({"reason": record["reason"]} if record.get("reason") else {})}
    if record["status"] == "rendered":
        return row
    tail = build.get("output_tail") if record["status"] == "build_failed" else record.get("output_tail")
    shown = check_trial._tail(*((tail or {}).get(stream, "") for stream in ("stdout", "stderr")))
    if shown:
        row["shown"] = shown  # the project's own words: data
    if record.get("refused"):
        row["refused"] = list(record["refused"])  # what its tracer refused it, where it was not rendered once more without
    if record.get("missing"):
        row["missing"] = [{"path": entry["path"], "why": entry["why"]} for entry in record["missing"]]
        written = sorted(name for name in (record.get("graph") or {}).get("written") or ()
                         if PurePosixPath(name).suffix.lower() in MEDIA_SUFFIXES)
        if written:
            row["written_media"] = written[:MAX_WRITTEN]
    if record["status"] == "build_failed" and build.get("where"):
        row["places"] = [{"file": place.get("file"), "line": place.get("line")} for place in build["where"]]
    return row


def _same(first, second):
    """Whether two renders of one command are the same film, and where they are not: (True, None)
    or (False, {"outputs": [{"path", "equal", "streams": [{"type", "units", "equal", "first"}]}],
    "segments": {"compared", "differ"}, "structural"}). It is decided as a job's freeze decides
    it (product_runs.held, alike): the files are the first render's outputs and its segments (its
    intermediate video and sound files; a picture is no segment), each by its fingerprint; a file
    the second render lacks, or one whose structure or times differ, makes the two differ in more
    than content (``structural``: such a block gives no reference). Counts and frame numbers only."""
    from . import product_runs, product_video
    ours, theirs = product_runs.held(first), product_runs.held(second)
    states = {name: product_runs.alike(ours[name], theirs.get(name)) for name in ours}
    outputs = []
    for name in sorted(first["outputs"]):
        if states[name] == "equal":
            outputs.append({"path": name, "equal": True})
            continue
        try:
            streams = product_video.compare(ours[name], theirs[name])["streams"] if name in theirs else []
        except product_video.Incomparable:
            streams = []
        outputs.append({"path": name, "equal": False, "structural": states[name] == "apart",
                        "streams": [{key: stream[key] for key in ("type", "units", "equal", "first")} for stream in streams]})
    segments = sorted(name for name in ours if name not in first["outputs"])
    differ = [name for name in segments if states[name] != "equal"]
    if all(state == "equal" for state in states.values()):
        return True, None
    return False, {"outputs": outputs, "segments": {"compared": len(segments), "differ": differ[:MAX_LISTED]},
                   "structural": any(state == "apart" for state in states.values())}


def _forecast(block, command, value, difference):
    """What a job of ``block`` would be compared by, as the trial's ``acceptance`` (see the module),
    from the batch's answer ``value`` and what ``_same`` said of the two renders of the compared
    command ``command`` (``difference``). It is what a job's freeze seals, decided by the freeze's
    own rule (job_tools.product._acceptance), which is given what the trial has of what a freeze
    has: of every command the one render that was asked for its pictures, the first; of the
    compared command's files the second render's beside the first's; and as what the films said
    of each other what those two say (the same film; a difference in content alone, which a
    freeze measures a tolerance of; a difference in more, which gives a job no reference)."""
    from .job_tools import product as job
    first = RENDERS[:1]
    files = {entry["id"]: job._files(value, RENDERS if entry["id"] == command["id"] else first, entry["id"])
             for entry in block["commands"]}
    match = "exact" if difference is None else None if difference["structural"] else "tolerance"
    problems = () if match else [{"status": "product_not_reproducible"}]
    sealed = job._acceptance(block, value["renders"], first, files, match, problems)
    forecast = {"asked": sealed["asked"], "mode": sealed["mode"], "why": sealed["why"],
                "because": job.NOT_VISUAL.get(sealed["why"], sealed["why"]) if sealed["why"] else None}
    if sealed["why"]:
        # As the freeze seals it: where one output of one command gave the reason, which (``from``), and what
        # the renders' records said of it (``said``: what a job's contract keeps as ``acceptance_said``).
        _, said, cause = job._not_visual(block, value["renders"], first, files, match, problems)
        if cause:
            forecast["from"], forecast["said"] = cause, said
    return forecast


def _read(root, head, block, command, traced, record, destination, folder):
    """What the traced renders of every declared command (``traced``: {id: its record}) say of the
    repository, into ``record``: the need set, what is left out, the units and the manifest, of all
    the commands' graphs taken together (product_trace.combine: what any command read is needed,
    and a program any command built and started is a unit's), and the segments of the compared
    command ``command``, which are that command's own."""
    from . import product_trace
    tracked = _tracked(root, head)
    first = traced[command["id"]]
    graphs = [traced[entry["id"]].get("graph") for entry in block["commands"]] if record["trace"] == "strace" else []
    graph = None if not graphs else graphs[0] if len(graphs) == 1 else product_trace.combine(graphs)
    notes = record["notes"]
    wide = None
    if graph is not None:
        # The narrow set and the wide one, as a job seals them (job_tools.product._need).
        needed, wide = sorted(product_trace.need(graph, tracked, listings=False)), sorted(product_trace.need(graph, tracked))
    else:
        needed = list(tracked)
        notes.append(UNTRACED)
    tokens = _tokens(root, head, needed)
    left = sorted(set(tracked) - set(needed))
    record["need"] = {"files": len(needed), "tokens": sum(tokens.values()), "listed": needed[:MAX_LISTED],
                      **({"wide_files": len(wide)} if wide is not None and len(wide) > len(needed) else {})}
    record["left_out"] = {"files": len(left), "by_directory": _by_directory(left), "listed": left[:MAX_LISTED]}
    from . import product_manifest as manifests, product_segments as segments
    record["units"] = record["segments"] = record["manifest_path"] = None
    # What the manifest is made of (the need set's text cut into units, each with its tokens): the units of the
    # answer are the ones the manifest declares, counted as the manifest's generator counts them.
    # A unit over what one author's scope holds is split into parts (product_manifest: by directories, then by
    # files), in the manifest and so in the answer's units.
    from . import scopes
    surveyed = manifests.survey(root, graph, limit=scopes.MAX_TOKENS)
    # A unit's size by the one ruler a product job's size is said by (product_result.counted: every text file,
    # whatever its kind), asked once for the files of all units: what the trial says of a unit is what a job's
    # units and its result say of the same files. None where a file of the unit was not counted.
    from . import product_result
    counted = product_result.counted(root, sorted({name for unit in surveyed["units"] for name in unit.get("files") or ()}))

    def size(files):
        return None if any(counted.get(name) is None for name in files) else sum(counted[name] for name in files)

    record["units"] = [{"id": unit["id"], "label": unit.get("label"), "files": len(unit.get("files") or ()),
                        "tokens": size(unit.get("files") or ()),
                        # Of these, what only the wide need set holds: a first candidate of the narrow set has
                        # ``files`` - ``wide`` files and ``tokens`` - ``wide_tokens`` tokens of the unit.
                        "wide": len(unit.get("wide") or ()), "wide_tokens": size(unit.get("wide") or ()),
                        "depends_on": list(unit.get("depends_on") or ())}
                       for unit in surveyed["units"]]
    if graph is not None:
        # The table is asked as a job's freeze asks it (job_tools.product._segments), of the compared command's
        # own graph: the declared outputs by their paths, and a file's fingerprint, an output's too, or None
        # for one that is no video and no sound.
        table = segments.table(first["graph"], sorted(first["outputs"]), lambda name: first["outputs"].get(name) or (
            first["intermediates"].get(name) or {}).get("fingerprint"))
        record["segments"] = sum(1 for row in table if row.get("frames") is not None)
    target = destination if destination is not None else folder / MANIFEST if folder is not None else None
    if target is None:
        notes.append(NOWHERE)
        return
    from . import records
    target.parent.mkdir(parents=True, exist_ok=True)
    records.write_json(target, manifests.manifest(root, block, graph=graph, found=surveyed, limit=scopes.MAX_TOKENS))
    record["manifest_path"] = str(target)


def run(path, product, state_root, *, executor=None, allow_execution=False, output=None, identifier=None, tell=None,
        folder=None):
    """The trial itself (see the module): render the probe command of the block ``product`` twice
    on the commit of the checkout ``path`` where a job's checks would run, and return the record.
    This waits for all of it; the tool a host calls does not (``prepare``): its worker runs this
    with the ``identifier`` and the ``folder`` the call claimed and with ``tell``, which is told
    how far the trial is (``tell(stage, **facts)``: "rendering" with where the batch runs and
    what became of it, then "reading").

    Refused before anything runs or is made (ValueError): a block the manifest would be refused
    for, a block the review would refuse for what the original holds (``_checked``), an executor
    setting a review would be refused for, a checkout without a commit, a state inside the
    repository, an ``output`` that is no new ``.json`` file outside it. PermissionError
    without ``allow_execution``: the trial runs the project's own commands."""
    from . import (check_executor, check_trial, product_batches, product_contract, product_runs, records, runtime_guard,
                   verification)
    block = product_contract.normalize(product)
    settings = check_executor.normalize(executor)
    root = Path(path).expanduser().resolve(strict=True)
    state = Path(state_root).expanduser().resolve() / "jobs" if state_root else None
    head, destination = _checked(root, state, output, block)
    verification._require_execution(allow_execution)
    began, identifier = time.monotonic(), identifier or uuid.uuid4().hex
    kept = state is not None
    if folder is None and kept:
        folder = _home(state) / identifier
    if folder is not None:
        Path(folder).mkdir(mode=0o700, parents=True, exist_ok=True)
    command = product_contract.probe(block)
    record = {"schema_version": 1, "operation": OPERATION, "trial_id": identifier, "status": "failed",
              "created_at": check_trial._now(), "repository": str(root), "git_head": head,
              "command": command["id"], "tier": command["tier"], "renders": [], "reproducible": None,
              "trace": "none", "notes": []}
    if folder is not None and kept:
        record["record_path"] = str(Path(folder) / RECORD)

    telling = threading.Lock()  # batches that are outstanding together say what becomes of them from their threads

    def say(stage, **facts):
        if tell is not None:
            try:
                with telling:
                    tell(stage, **facts)
            except (OSError, ValueError):
                pass  # a state that cannot be written changes nothing of the trial
    # Every declared command once, under a trace, each in an export of its own (the batch gives every command
    # one): the need set and the units are of all of them. Then the compared command a second time, told which
    # intermediate files its first render found, as the second render of a job's reference is. The first is
    # asked for the pictures its encoder reads where the first render of a job's freeze is (``_asking``); the
    # second is not: what the trial says of them is a forecast (``_forecast``).
    from .job_tools import product as job
    declared = {entry["id"]: entry for entry in block["commands"]}
    asked = [{"name": RENDERS[0], "commit": head, "commands": list(declared), "trace": True, **job._asking(block, None)},
             {"name": RENDERS[1], "commit": head, "commands": [command["id"]], "look": RENDERS[0]}]

    def batch(renders, kind=None):
        """What one batch of ``renders`` is asked with (product_runs.product's arguments but its budget), and
        the seconds it may take: its renders', and what a render that is asked for its pictures is given
        beside (product_runs._longer), as a job's batch is."""
        named = [declared[name] for entry in renders for name in entry["commands"]]
        return ({"block": block, "renders": renders, "kind": kind, "limits": None,
                 "cpus": max((entry.get("cpus") or 0 for entry in named), default=0) or None,
                 "checks": [product_runs.check(block, entry) for entry in named]},
                sum(product_runs.budget(block, entry["commands"]) + product_runs._longer(block, entry) for entry in renders))
    # From here on as a job's worker: what the renders inherit, what the batch's request carries to its node and
    # what the scheduler's commands get are a job's, not this server's (check_trial._as_job).
    with runtime_guard.inheriting_environment(check_trial._as_job(state, identifier, root, settings)):
        try:
            place = check_executor.detect(settings, [*([folder] if folder is not None else []), root],
                                          command=check_trial._client()) if kept else {"kind": "local", "reason": "no state_root"}
        except check_executor.CheckExecutorUnavailable as error:
            place = {"kind": "unavailable", "reason": check_trial._said(error)}
        where = {"kind": "node" if place["kind"] == "slurm" else place["kind"], "reason": place.get("reason")}
        say("rendering", where=dict(where))
        value = None
        if place["kind"] == "slurm":
            def heard(how, **facts):
                say("rendering", where=dict(where), batch={"state": how, **{key: facts[key] for key in ("job", "partition", "waited")
                                                                            if facts.get(key) is not None}})
            # On a scheduler each command of each render is a batch of its own, as a job's are (product_runs.send):
            # one export, one build and one run a request. The answers are one answer; a batch after the first is
            # held to the first one's kind of node, and the renders end with the first batch that rendered nothing.
            parts = [{**entry, "commands": [name]} for entry in asked for name in entry["commands"]]
            queue = settings.get("queue_timeout", QUEUE_SECONDS)  # what each batch may wait for its node

            def on_node(number, arguments, seconds):
                """Batch ``number`` (``batch``'s arguments and seconds) on a node: check_trial._on_node's answer."""
                directory = Path(folder) / ("batch" if number == 1 else "batch-%d" % number)
                directory.mkdir(mode=0o700, exist_ok=True)
                heard("sent")  # then what the executor says of its wait: queued, started, with the scheduler's job
                return check_trial._on_node(settings, place, directory, root, arguments["checks"], queue,
                                            seconds, heard=heard, product={**arguments, "root": str(root)})

            def told(number):
                """The batch (its number, in a list, or none) whose intermediate files batch ``number`` is told:
                the earlier render it looks at, of its own command."""
                part = parts[number - 1]
                return [at + 1 for at in range(number - 1) if parts[at]["name"] == part.get("look")
                        and parts[at]["commands"] == part["commands"]][-1:]

            def plan(number):
                """Batch ``number`` where the batches are outstanding together (product_batches.Ahead): what it
                waits for (by their places in the order they are sent in, ``turn``), and how it is sent with
                those answers (each ``on_node``'s). The batch that is sent alone (``lead``) says the kind of
                node of all, and a ``look`` is the first render of the batch's own command."""
                part, before = parts[number - 1], told(number)

                def start(answers):
                    earlier = (answers[turn[before[0]]][0].get("renders") or {}) if before else {}
                    arguments, seconds = batch([{**part, "look": product_runs._found(part.get("look"), earlier)}],
                                               answers[0][0].get("node") if number != lead else None)
                    return on_node(number, arguments, seconds)
                return sorted({*(turn[one] for one in before), *([0] if number != lead else [])}), start
            # The batch that is sent alone where the batches are outstanding together: the one that costs the least
            # to wait for (product_runs._leader), which is the first one where they go one after another.
            ahead, together, lead = None, product_batches.most(settings), 1
            if together > 1 and len(parts) > 1:
                try:
                    _left_behind(Path(folder), settings)  # nothing an earlier trial left is outstanding beside these
                except check_executor.CheckExecutorUnavailable as error:
                    where["unavailable"] = {key: found for key, found in (("cause", error.cause), ("message", check_trial._said(error)))
                                            if found is not None}
                    parts = []
                else:
                    record["render_batches"] = together
                    lead = 1 + product_runs._leader(block, parts, [number - 1 for number in range(1, len(parts) + 1)
                                                                   if not told(number)])
                    order = [lead, *(number for number in range(1, len(parts) + 1) if number != lead)]  # as they are sent
                    turn = {number: place for place, number in enumerate(order)}
                    ahead = product_batches.Ahead(together, [plan(number) for number in order],
                                                  ends=lambda sent: sent[0] is None or bool(sent[0].get("reason")))
            todo = list(enumerate(parts, 1))
            with ahead or contextlib.nullcontext():
                if ahead is not None and lead > 1:
                    # The batch that was sent alone is not the first: what became of it is read before the first
                    # one's answer, for no other batch is sent where it got no node or rendered nothing.
                    answer, said = ahead.answer(0)
                    if answer is None and said.get("cause") is None and "message" in said:
                        where = {"kind": "local", "reason": said["message"]}  # this process keeps every check here: all of them
                    elif answer is None or answer.get("reason"):
                        todo = todo[lead - 1:lead]  # it ended the trial: it is read alone, as the first batch is where it does
                for number, part in todo:
                    part = {**part, "look": product_runs._found(part.get("look"), (value or {}).get("renders") or {})}
                    arguments, seconds = batch([part], None if value is None else value.get("node"))
                    answer = None
                    if where["kind"] == "node":
                        # One after another, each when the one before it has answered; or, of batches that are
                        # outstanding together, the answer of this one, in its turn.
                        answer, said = on_node(number, arguments, seconds) if ahead is None else ahead.answer(turn[number])
                        if answer is None and said.get("cause") is None and "message" in said:
                            where = {"kind": "local", "reason": said["message"]}  # this process keeps every check here
                        elif answer is None:
                            where["unavailable"] = {key: said[key] for key in ("cause", "message", "answer", "asked", "partition")
                                                    if said.get(key) is not None}
                            value = None
                            break
                        else:
                            where.setdefault("node", said.get("node"))
                    if answer is None:  # here: this batch and every later one
                        answer = product_runs.product(root, budget=seconds, **arguments)
                    value = answer if value is None else product_runs._joined(value, answer)
                    if (number > 1 or lead > 1) and value.get("reason") in APART:
                        # The batches of one trial are held to one kind of node and to one decoder, as a job's are. A
                        # later one that was not says nothing of the block: the nodes did not serve this trial, and
                        # what the earlier batches rendered is not read. (Nor does the first one, where another
                        # batch was sent alone and the first was held to that one's kind of node.)
                        where["unavailable"] = {"cause": value["reason"], "message": value.get("detail") or APART[value["reason"]]}
                        value = None
                        break
                    if value.get("reason"):
                        break
            if where["kind"] != "node":
                record.pop("render_batches", None)  # rendered here after all, one after another
        if place["kind"] == "unavailable":
            where["unavailable"] = {"message": place["reason"]}
        if place["kind"] != "slurm" and "unavailable" not in where:
            arguments, seconds = batch(asked)
            value = product_runs.product(root, budget=seconds, **arguments)
        record["where"] = where
        if value is None:
            record["reason"] = "node_unavailable"
        elif value.get("reason") is not None:
            record["reason"] = value["reason"]
            if value.get("detail"):
                record["detail"] = value["detail"]
        else:
            say("reading", where=dict(where))
            # The decoder by its release and by what it was built of, as a job's contract holds it.
            record["tools"] = {"ffmpeg": (value.get("tools") or {}).get("version"),
                               **({"build": value["tools"]["build"]} if (value.get("tools") or {}).get("build") else {})}
            if "node" not in where and value.get("node"):
                where["node"] = value["node"]
            renders = [value["renders"].get(name) or {"reason": "not_rendered"} for name in RENDERS]
            here = "node" if where["kind"] == "node" else "local"
            # The compared command's two renders, and the traced render of every declared command.
            record["renders"] = [_row(found, command, here) for found in renders]
            record["commands"] = [{"id": entry["id"], "tier": entry["tier"], **_row(renders[0], entry, here)}
                                  for entry in block["commands"]]
            if all(row["status"] == "rendered" for row in (*record["renders"], *record["commands"])):
                traced = renders[0]["commands"]
                records_of = [found["commands"][command["id"]] for found in renders]
                # Traced is a render whose trace left a graph: every command's first render is asked for one, and
                # the need set is of all of them, so one that left none leaves the trial without a trace.
                record["trace"] = "strace" if all(traced[name].get("graph") for name in declared) else "none"
                if record["trace"] == "none":
                    from . import product_trace
                    # Why: a command's log could not be read, in the reader's own words (the first such command,
                    # by its id: said where the render ran, which may be a node); else that no trace can be made
                    # on this machine; else nothing is known beyond that a command left no graph.
                    unread = next(("command %s: %s" % (name, traced[name]["trace_error"]) for name in declared
                                   if not traced[name].get("graph") and traced[name].get("trace_error")), None)
                    record["trace_reason"] = unread or product_trace.usable()[1] or UNTRACEABLE
                record["reproducible"], difference = _same(*records_of)
                forecast = _forecast(block, command, value, difference)
                if difference is not None:
                    record["difference"] = difference
                    # What two renders that differ in content alone mean for the job: by what it would be compared.
                    record["notes"].append(STRUCTURAL if difference["structural"]
                                           else NOT_SAME_PICTURES if forecast["mode"] == "visual" else NOT_SAME)
                record["acceptance"] = forecast
                if record["acceptance"]["why"]:
                    record["notes"].append(NOT_PICTURES % record["acceptance"]["because"])
                record["comparison_seconds"] = {
                    "probe": max(row["seconds"] for row in record["renders"]),
                    "full": round(sum(row["seconds"] for row in record["commands"] if row["tier"] == "full"), 3)}
                if record.get("render_batches") and where["kind"] == "node":
                    # With that many of a comparison's batches outstanding together, and none waiting for another.
                    record["comparison_seconds"]["full"] = round(product_batches.estimate(
                        [row["seconds"] for row in record["commands"] if row["tier"] == "full"], record["render_batches"]), 3)
                if _uncommitted(root):
                    record["notes"].append(UNCOMMITTED)
                _read(root, head, block, command, traced, record, destination,
                      Path(folder) if folder is not None and kept else None)
                record["status"] = "ready"
            else:
                record["reason"] = "not_rendered"
    record["elapsed_seconds"] = round(time.monotonic() - began, 1)
    if folder is not None:
        records.write_json(Path(folder) / RECORD, record)
    return record


def _left_behind(folder, settings):
    """Before the trial in ``folder`` sends batches that are outstanding together: nothing of the
    batches of the trials beside it that have ended is outstanding beside them. A trial that was
    stopped cancelled its batches and waited for none of them, and one whose worker was killed
    left them with the scheduler: they are cancelled where they still wait or run, and waited
    for until the scheduler shows them no more (check_executor.SlurmExecutor.finish_renders,
    which raises where it does not). A trial that still runs is left alone, whatever machine its
    worker is on."""
    from . import check_executor, check_trial
    for other in sorted(folder.parent.iterdir()):
        if other == folder or not any(other.glob("batch*/" + check_executor.BATCHES + "/*/job.json")):
            continue
        status = check_trial._status(other)
        if status is None or status.get("status") == "running":
            continue
        for directory in sorted(other.glob("batch*")):
            if (directory / check_executor.BATCHES).is_dir():
                check_trial._executor({"job_dir": str(directory), "check_executor": {
                    **{key: value for key, value in settings.items() if key != "time_minutes"},
                    "kind": "slurm", "keep_alive": 0}}).finish_renders()


def _answer(directory, status, kept):
    """What a call returns of the trial in ``directory``: its record once it has ended, how far it
    is while it runs or where its worker was lost, and its own refusal as one. A trial that keeps
    nothing (``kept`` false) leaves its folder with the answer that ends it."""
    import shutil
    from .records import read_json
    how, record = status.get("status"), None
    if how == "finished":
        record = read_json(directory / RECORD)
    if how != "running" and not kept:
        shutil.rmtree(directory, ignore_errors=True)
    if how == "finished":
        return record
    if how == "failed" and status.get("refusal"):
        raise ValueError(status["refusal"])
    if how == "failed":
        from . import check_trial
        raise RuntimeError("The trial's worker ended with " + str(status.get("error") or "an error")
                           + (" (what it printed: " + str(directory / check_trial.LOG) + ")" if kept else ""))
    return {"schema_version": 1, "operation": OPERATION, "trial_id": status.get("id"), "status": how,
            "created_at": status.get("claimed_at"), "repository": status.get("repository"),
            "git_head": status.get("git_head"), "command": status.get("command"), "stage": status.get("stage"),
            **{key: status[key] for key in ("where", "batch") if status.get(key) is not None},
            "elapsed_seconds": round(max(0.0, time.time() - status.get("claimed_epoch", time.time())), 1),
            **({"record_path": str(directory / RECORD)} if kept and how == "running" else {}),
            **({key: status[key] for key in ("reason", "finished_at") if status.get(key) is not None}
               if how != "running" else {}),
            "next_step": READ_ON if how == "running" else INTERRUPTED}


def _await(directory, wait, kept):
    """Wait for the trial in ``directory`` at most ``wait`` seconds (0: until it has ended), then answer."""
    from . import check_trial
    deadline = time.monotonic() + wait if wait else None
    while True:
        status = check_trial._status(directory)
        if status is None:
            raise ValueError("The trial's folder is gone: " + str(directory))
        if status.get("status") != "running" or (deadline is not None and time.monotonic() >= deadline):
            check_trial._reap()
            return _answer(directory, status, kept)
        time.sleep(check_trial.POLL_SECONDS)


def prepare(path, product, state_root, executor=None, allow_execution=False, trial_id=None, output=None):
    """What the tool ``prepare_product`` answers (see the module): the trial's record where the
    trial ended within WAIT_SECONDS of the call, and else that it runs, with its ``trial_id``.

    ``path``: the checkout of the original. ``product``: the manifest's ``product`` block.
    ``state_root``: the review's state (the trial's folder and record are kept there, and only
    with one does anything go to a node); None for a trial that keeps nothing. ``executor``: the
    review's ``check_executor`` setting. ``output``: where the generated manifest is written, a
    new ``.json`` file outside the repository (the trial's folder without one).

    With ``trial_id`` the call reads on: it starts nothing, needs no ``allow_execution``, and
    answers the same way for the trial of that id in the same state. Without it a new trial is
    claimed, under the lock of the state's trials, unless one of the same request runs there
    already (the same commit, block, executor setting and output): the answer is then that
    trial's, with ``sent`` false. What ``run`` refuses is refused here, before a worker starts."""
    from . import check_executor, check_trial, product_contract, records, verification
    from .execution_backends import file_lock, machine
    root = Path(path).expanduser().resolve(strict=True)
    state = Path(state_root).expanduser().resolve() / "jobs" if state_root else None
    kept = state is not None
    if trial_id is not None:
        if not isinstance(trial_id, str) or not check_trial._ID.match(trial_id):
            raise ValueError("trial_id must be the id an earlier call of the trial answered (trial_id)")
        directory = _home(state) / trial_id
        status = check_trial._status(directory)
        if status is None or status.get("operation") != OPERATION or status.get("repository") != str(root):
            raise ValueError("No product trial " + trial_id + " of this repository is "
                             + ("in this state" if kept else "known without a state_root (a trial that keeps nothing "
                                "is gone once its record was read)") + ": call without trial_id to make one")
        return _await(directory, WAIT_SECONDS, kept)
    block = product_contract.normalize(product)
    settings = check_executor.normalize(executor)
    head, destination = _checked(root, state, output, block)
    verification._require_execution(allow_execution)
    request = records.digest({"repository": str(root), "git_head": head, "product": block, "executor": settings,
                              "output": None if destination is None else str(destination)})
    home = _home(state)
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    with file_lock(home / check_trial.CLAIM, timeout=check_trial.LOCK_SECONDS):
        running = check_trial._running(home, request)
        if running is None:
            identifier = uuid.uuid4().hex
            directory = home / identifier
            directory.mkdir(mode=0o700)
            command = product_contract.probe(block)
            check_trial._save(directory / check_trial.REQUEST, {
                "path": str(root), "product": block, "state_root": str(state.parent) if kept else None,
                "executor": executor, "output": None if destination is None else str(destination)})
            status = {"schema_version": 1, "operation": OPERATION, "id": identifier, "status": "running",
                      "stage": "starting", "claimed_at": check_trial._now(), "claimed_epoch": time.time(),
                      "machine": machine(), "repository": str(root), "git_head": head, "command": command["id"],
                      "request_sha256": request, "kept": kept,
                      # What a reader on another machine waits before it calls the worker lost (check_trial._lost).
                      # Each batch may wait what the owner's executor says a batch waits (``run``).
                      "limits": {"queue_seconds": settings.get("queue_timeout", QUEUE_SECONDS)
                                 * (len(block["commands"]) + 1),  # a batch a command
                                 "run_seconds": _seconds(block, command)}}
            check_trial._save(directory / check_trial.STATE, status)
    if running is not None:
        return {**_answer(running[0], running[1], kept), "sent": False, "next_step": ALREADY + READ_ON}
    try:
        check_trial._launch(directory, module=__name__)
    except BaseException:
        with file_lock(home / check_trial.CLAIM, timeout=check_trial.LOCK_SECONDS):
            check_trial._closed(directory, status, "failed", error="the trial's worker could not be started")
        raise
    return _await(directory, WAIT_SECONDS, kept)


def _seconds(block, command):
    """What the trial's renders may take together: every declared command once, with what its
    pictures take where that render is asked for them (``run``), and the compared one a second
    time."""
    from . import product_runs
    from .job_tools import product as job
    every = [entry["id"] for entry in block["commands"]]
    return (product_runs.budget(block, every) + product_runs._longer(block, {"commands": every, **job._asking(block, None)})
            + product_runs.budget(block, [command["id"]]))


def _work(directory):
    """The trial of the folder ``directory``, as its detached worker runs it: it puts its name on
    the state, runs the trial with the id that was claimed (``run``) and tells the state how far
    it is, and ends the state when the record is written. A trial that was closed before this
    worker came up, or that another worker has, is left alone. What was asked goes once it is
    read: the folder keeps the record, not the request."""
    from . import check_trial
    from .execution_backends import file_lock, process_identity
    directory = Path(directory)
    with file_lock(directory.parent / check_trial.CLAIM, timeout=check_trial.LOCK_SECONDS):
        status, request = check_trial._read(directory / check_trial.STATE), check_trial._read(directory / check_trial.REQUEST)
        if status is None or request is None or status.get("status") != "running" or status.get("worker"):
            return
        status["worker"] = process_identity(os.getpid())
        check_trial._save(directory / check_trial.STATE, status)
    (directory / check_trial.REQUEST).unlink(missing_ok=True)

    def tell(stage, **facts):
        status.update(stage=stage, **facts)
        check_trial._save(directory / check_trial.STATE, status)
    try:
        run(request["path"], request["product"], request.get("state_root"), executor=request.get("executor"),
            allow_execution=True, output=request.get("output"), identifier=status["id"], tell=tell, folder=directory)
    except ValueError as error:
        check_trial._closed(directory, status, "failed", refusal=str(error))  # what run refuses, as the call that reads on says it
    except SystemExit:
        check_trial._closed(directory, status, "interrupted", reason=check_trial.STOPPED)
        raise
    except BaseException as error:
        check_trial._closed(directory, status, "failed", error=type(error).__name__ + ": " + check_trial._said(error))
        raise
    else:
        check_trial._closed(directory, status, "finished")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        from .check_trial import _stopped
        signal.signal(signal.SIGTERM, _stopped)  # nanolize stop finds the worker by its command line (stop.WORKERS)
        _work(sys.argv[2])
    else:
        raise SystemExit("usage: python -m nanolize.product_trial --worker <the trial's folder>")
