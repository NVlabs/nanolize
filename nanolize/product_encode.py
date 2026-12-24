# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The step of a render that encodes the film from picture files, and that step run again (product mode).

A product job that accepts a candidate by its pictures (visual mode) measures the pictures the
encoder reads, and has to hold the film to them: a candidate could else leave the right pictures
on disk and encode others, or encode the right ones worse. So the verifier runs the ORIGINAL's
recorded encoder step again on the candidate's pictures, and the film the candidate's own render
wrote has to be that film (the fingerprint's digest, product_video).

``plan`` finds the step in the graph of the original's traced render (product_trace.graph): the
one step that wrote the film, one command whose arguments, directory and variables the trace
recorded, with the picture files it read that the render had written before (what is measured)
and every other file of the tree it read or started (what the step is: a list, a table, the
sound, a script). A render that has no such step says why (WHYS), and the job is then held
exactly. So is one whose step read, beside the pictures, a file that the render made FROM them
(the statistics of a first pass): a candidate's pictures would be encoded with the original's
copy of it, and its own film, which is made with its own, would be refused for that alone.
``digests`` reads the bytes of such other files in a tree. ``keep`` copies the original's into
its render's kept directory (``kept`` names where), and ``again`` runs the planned step on the
pictures of a tree that holds a finished render, with those copies, and fingerprints the film it
wrote.

A render may encode the film under another name and then move, copy or wrap it into its
declared place (``ffmpeg ... work/film.mp4 && mv work/film.mp4 out/film.mp4``; a driver that
renames the file itself). The step that wrote the declared file then read no picture, so
``plan`` follows the film back: from a file whose writer read no picture to the ONE file the
render wrote that it was made from (the graph's ``made``: what a step read, and of a renamed
file its old name, also where the graph's ``renamed`` alone still says it), at most CARRIED
times, to the step that read the pictures. That step alone is the encoder step and is run
again; what carried the film after it never is (each command between the pictures and the film
could make more of a difference than the bounds cover). The plan names the file the step
itself wrote (``film``), and ``again`` reads the step's film there. Nothing is recognised by a
program's name: that the carrying left the film as it was is PROVED where the step is run
again, at the freeze on the original and at every comparison on a candidate, by the one rule of
visual mode: the film at the declared place has the fingerprint (product_video) of the film
the step writes. A move, a copy and a wrapping into the same container without encoding keep
it; a second encoding, a filter, another container or another time base do not, and such a job
is held exactly (product_runs._pictures: ``film_changed``).

Where a file of a plan is read after a render is not decided here. A render may take its
pictures away again when it ends, under a directory it names anew each time; what it wrote is
then kept while it runs, and one place says where each file of a plan is (product_runs._Had).
``digests``, ``keep`` and ``again`` are told (``at``: {a plan's path: the file}) and take a file
from there; a path they are told nothing of is the tree's regular file behind no link, as it
was before a render's files were kept. A plan that was read from kept files says so (``kept``:
true, product_runs._packed); nothing here reads the word.

The step that is run again is the ORIGINAL's whatever the candidate did to those other files. A
candidate may have rewritten the script the step starts, and its render may write the list or the
sound with other bytes: the film it wrote is held to the film the original's step writes of its
pictures, so a change of such a file that changes the film is refused by the film, and one that
does not is no difference. (A step that were run with the candidate's own files would be the
candidate's step, and a job that kept one changed script with the same film could measure no
later candidate.) A reference that was frozen before the copies were kept has none: its step is
run with the candidate's files, and only where they are the original's bytes.

A plan is data: it is sealed with the contract and sent to the node that renders, so it holds
the recorded words alone, with ``product_trace.ROOT`` where the tree's top stood in one.

``again`` does not run the step in the tree. A step that is run where a candidate's render ended
finds whatever that render left: a module beside the script it starts, more files under a pattern
it lists, a picture before the first number it looks for, a link where its directory was. None of
these is a file the original's step read, so none is held to the original's bytes, and each makes
another film of pictures that measure as the original's. The step is therefore run in a STAGE, a
directory the verifier makes for this one run, which holds the plan's pictures, taken from the
tree where they are regular files of it behind no link (or from where the caller says the
render has them, ``at``), and its other files, each at its own
path, with the directories on their way, the step's directory and the one the film is written
in: nothing else of the tree, and no directory the verifier did not make. The tree itself is
hidden from the step, and nothing is added to it, moved in it or taken from it: the render's own
film stays where it is, the step's film is read from the stage, and the stage is gone when
``again`` returns. (A picture of the stage is the tree's file under a second name where the file
system gives one. A step that writes INTO a picture it read, in place, so writes into the tree's
file: no render reads the tree after the step. An other file of the stage is a COPY of the kept
one, with its mode, wherever the reference kept one: such a step cannot reach the kept file, which
every later run is given.) The freeze runs the
original's own step the same way, so a step that needs more than the files it read (one that
only looks whether a file is there, or lists a directory) does not write the original's film
there, and the job is then held exactly.

The step is started as the render's own command is started (product_runs._rendered): the
same check, in the sandbox, without the network, on the processors the command declares, under
its limits, with the block's environment. An encoder follows the processors it is started on
(x264 takes its number of threads from them, and another number of threads is another film), so
the step is held to the same ones the render had. Over the block's environment stand the
variables the trace recorded of the step beyond the launcher's, and it runs in the step's
directory. It is given nothing a command is not given: no directory outside the stage to write,
and what the context it is called from keeps private (confinement.keeping) stays hidden.
"""
from __future__ import annotations

import os
import shutil
import stat
import sys
import time
from pathlib import Path

from . import performance_commands as commands
from . import product_runs, product_trace, product_visual

# Why a render has no encoder step that a film can be held by (``plan``).
WHYS = ("no_trace", "no_encoder_command", "no_pictures", "pictures_removed", "pictures_outside", "film_joined",
        "input_from_pictures")
CARRIED = 4  # the files a film is followed back through, from its declared place to the one its encoder step wrote
STATUSES = ("encoded", "failed", "timed_out", "output_missing")  # how the step ended when it was run again
PICTURE, FILM = "image", "video"  # what ``kind`` says of a still picture and of a film (product_video.is_media)
OTHER = "other"                   # ... and of a file that is there and is no media (None: there is no file)
TAIL = commands.TAIL  # characters of each stream a record keeps of a step that did not pass (product_runs.TAIL)
# A check's process starts in its tree, with the variables the check names. The step is therefore started
# through a line of this interpreter that goes to the step's directory, takes out of the environment the
# variables the step did not have and then IS the step's program, under the name it was started with. Its
# words: the directory, how many variables, their names, that name, the program, its arguments. (No shell: a
# shell changes variables of its own on the way, and only some can start a program under another name. The
# signals an interpreter ignores are the system's again for the program, as for any process it starts.)
_START = """import os, signal, sys
directory, count = sys.argv[1], int(sys.argv[2])
names, words = sys.argv[3:3 + count], sys.argv[3 + count:]
for name in names:
    os.environ.pop(name, None)
for name in ("SIGPIPE", "SIGXFZ", "SIGXFSZ"):
    if hasattr(signal, name):
        signal.signal(getattr(signal, name), signal.SIG_DFL)
try:
    os.chdir(directory)
    os.execvp(words[1], [words[0], *words[2:]])
except OSError as error:
    sys.stderr.write("the encoder step could not be started: %s\\n" % error)
    sys.exit(127)
"""


def _from(graph, film):
    """The files the render wrote that the file ``film`` was made from, by the ``graph``: what its
    writer read of them (``made``), and of a file that was renamed its old name (``renamed``: the
    entry of a file that was renamed on does not name it)."""
    made = graph.get("made") or {}
    before = {*((made.get(film) or {}).get("inputs") or ()), (graph.get("renamed") or {}).get(film)}
    return sorted(name for name in before if name and name != film and name in made)


def _behind(made, paths):
    """Every file that the files ``paths`` were made from, through every file the render wrote
    (``made``: the graph's)."""
    found, queue = set(), list(paths)
    while queue:
        for name in (made.get(queue.pop()) or {}).get("inputs") or ():
            if name not in found:
                found.add(name)
                queue.append(name)
    return found


def _unpictured(graph, step, theirs, kind):
    """Why the step the film was followed back to (``step``) is no encoder step, where it read no
    picture: one of WHYS. ``theirs``: the files it read that the render wrote before it."""
    made = graph.get("made") or {}
    if any(path in made and kind(path) == PICTURE for path in _behind(made, theirs)):
        return "film_joined"
    if any(kind(path) is None for path in theirs & set(graph.get("removed") or ())):
        return "pictures_removed"
    return "pictures_outside" if step.get("why") == product_trace.OUTSIDE else "no_pictures"


def plan(graph, output, kind):
    """How the film at ``output`` (a declared output's path) of a traced render was written, from
    the render's ``graph`` (product_trace.graph's):

        {"step": the id of the step that wrote it, "cwd": the directory it ran in, below the tree's top,
         "runs": [its one command: {"argv", "program", "cwd", "env": {"set", "unset"}, "stdin", "stdout",
                  "stderr", "exit"}], "channels": the step's own,
         "pictures": [the picture files it read that the render had written before, in natural order
                      (product_visual.ordered: a graph keeps what a step read as a set)],
         "inputs": [every other file of the tree it read or started: the tree's own and other steps'],
         "film": the file the step itself wrote, where the film was carried from there to ``output``
                 (see the module); a plan of a film its step wrote in its declared place has no such key}

    or {"why": one of WHYS}. ``kind``: a function of a path of the tree that answers "image",
    "video" or "audio" (product_video.is_media of the file after the render), OTHER for a file
    that is no media, and None where the render has no file there; it is asked of the files a
    step on the film's way read that the render itself wrote, once each.

    The step is the one that wrote the film at ``output`` where that step read pictures. Where it
    read none (it moved, copied or wrapped the film; or the launcher itself renamed it there, and
    no step wrote the file), the film is followed back while the file it has come to was made
    from exactly ONE file the render wrote (``_from``) and that file is a film when the render
    has ended, or is gone (the sound, a list and a picture that stand are no film that was
    carried; nor is a file that is gone and that the render's keeper kept as something else),
    to the first step that read pictures: at most CARRIED files, and through no step twice.

    ``no_trace``: there is no graph (the render was not traced), or the render did what a trace
    does not follow (the step's reads may then be short, and a picture that is not named here
    would be measured by nobody): the answer then says which kinds, {"why": "no_trace",
    "unseen": the graph's own ``unseen``, sorted (product_trace: "io_uring", "mount", "chroot",
    "orphans")}. ``no_encoder_command``: several steps wrote the film
    at ``output``, or a file it is followed back through, or that file was renamed away more
    than once (a name the render used more than once: the graph names its last writer alone, and
    nothing says which of them wrote this film); the
    film is followed back to a file that the launcher itself wrote, or that
    nothing is known to have written, or further than it is followed (CARRIED; files that are
    made of each other); or the step that read the pictures is not ONE command that
    can be started again as it was recorded: it cannot be run again on its own (``replayable``), it is
    several commands, a standard stream of it is a file or a pipe of the tree, it did not end with
    the status 0, it reads the film it writes, the graph does not say which variables it was given,
    or an argument of it holds a placeholder of a declared command (``{cpus}``), which a command
    that is started here is given a value for.

    Where the step the film is followed back to read no picture that the render has when it has
    ended, the first of these that holds (``_unpictured``). ``film_joined``: a picture the render
    wrote lies behind what it read (``_behind``): it made the film of what steps before it had
    made of the pictures (sound that is joined by a second command, clips that are joined).
    ``pictures_removed``: it read files the render wrote that are gone at the render's end
    (``removed``) and were not kept: what they were is not known any more. ``pictures_outside``: it
    read a file outside the tree that an earlier command wrote (product_trace.OUTSIDE; the trace
    does not say which, so not that they were pictures). ``no_pictures``: none of these (frames
    that are piped to the encoder, a film the renderer writes itself).

    ``input_from_pictures``: the encoder step read, beside its pictures, a file of another step
    that was made, directly or through other files, from one of those pictures (see the module).
    """
    if not isinstance(graph, dict) or not isinstance(graph.get("steps"), list):
        return {"why": "no_trace"}
    if graph.get("unseen"):  # (which kinds goes with the reason: who says why reads it)
        return {"why": "no_trace", "unseen": sorted(graph["unseen"])}
    made, steps, kinds = graph.get("made") or {}, {step["id"]: step for step in graph["steps"]}, {}

    def known(path):
        if path not in kinds:
            kinds[path] = kind(path)
        return kinds[path]

    def writers(path):
        return [step for step in graph["steps"] if path in (step.get("writes") or ())]
    wrote = writers(output)
    if len(wrote) > 1:
        return {"why": "no_encoder_command"}
    # Back from the declared place: ``film`` is the file the film has been followed to, ``step`` the step that
    # wrote it (None: the launcher itself, or nothing that is known), ``passed`` the steps it was carried by, one
    # for each file it was followed through (the launcher may have carried it more than once).
    film, step, passed, gone = output, wrote[0] if wrote else None, [], set(graph.get("removed") or ())
    while True:
        reads = set(step.get("reads") or ()) if step else set()
        theirs = {path for path in reads if path in made and made[path].get("step") != step["id"]}
        # A picture: a file the render wrote (this step did not) that is still a picture when the render has ended.
        pictures = {path for path in theirs if known(path) == PICTURE}
        # Where it read none, the film before it was carried here: the ONE file of the render that this one was made
        # from, where that is a film still, or is gone and nothing says what it was (it was moved on: what it was,
        # the step's own film then shows).
        before = [] if pictures else _from(graph, film)
        carried = len(before) == 1 and (known(before[0]) == FILM or before[0] in gone and known(before[0]) is None)
        if not carried or len(passed) == CARRIED or step and step["id"] in passed:
            break
        passed.append(step["id"] if step else None)
        film = before[0]
        # A name the render used more than once (several steps wrote it, or it was renamed away more than once):
        # which step wrote THIS film is not known.
        if len(writers(film)) > 1 or list((graph.get("renamed") or {}).values()).count(film) > 1:
            return {"why": "no_encoder_command"}
        step = steps.get(made[film].get("step"))
    if not step or carried:  # (... or a film that was carried further than it is followed)
        return {"why": "no_encoder_command"}
    if not pictures:
        return {"why": _unpictured(graph, step, theirs, known)}
    runs, channels = step.get("runs") or [], step.get("channels") or []
    if not step.get("replayable") or len(runs) != 1 or not graph.get("environment") or film in reads:
        return {"why": "no_encoder_command"}
    run = runs[0]
    streams = [channels[run[name]].get("kind") for name in ("stdin", "stdout", "stderr") if run.get(name) is not None]
    if run.get("exit") != 0 or run.get("cwd") is None or any(stream in ("file", "pipe") for stream in streams) \
            or not run.get("argv") or any(commands._PLACEHOLDER.search(word) for word in run["argv"]):
        return {"why": "no_encoder_command"}
    inputs = (reads | set(step.get("started") or ())) - pictures
    if _behind(made, [path for path in inputs if path in made and made[path].get("step") != step["id"]]) & pictures:
        return {"why": "input_from_pictures"}
    return {"step": step["id"], "cwd": run["cwd"],
            "runs": [{key: run.get(key) for key in ("argv", "program", "cwd", "env", "stdin", "stdout", "stderr", "exit")}],
            "channels": [dict(channel) for channel in channels],
            "pictures": product_visual.ordered(pictures),
            "inputs": sorted(inputs),
            **({"film": film} if film != output else {})}


def digests(tree, paths, at=None):
    """{path: the SHA-256 of the file at that path of ``tree``, or None where it is no regular file
    of the tree (missing, a link, behind a link, a path that leads out of the tree, in a directory
    that is closed to this process: what a render closed is the render's doing)}. ``at``: {path:
    the file a finished render has for it} (product_runs._Had.find's): a path it names is read
    there."""
    found = {}
    for name in paths:
        if at and at.get(name) is not None:
            found[name] = commands._digest(str(at[name]))
            continue
        try:
            target = Path(tree) / product_runs._inside(name)
        except ValueError:
            found[name] = None
            continue
        try:
            plain = not product_runs._behind_a_link(tree, name) and not target.is_symlink() and target.is_file()
        except PermissionError:
            plain = False
        found[name] = commands._digest(str(target)) if plain else None
    return found


def kept(output):
    """The name of the directory that holds a render's copies of the other files the encoder step
    of the film at ``output`` (a declared output's path) read or started: beside the pack of that
    output's pictures (product_visual.kept_name), under the one name that no output's path
    begins with (product_contract.PICTURES). In it the copy of the plan's ``inputs[n]`` is the
    file ``<n>``."""
    return product_visual.kept_name(output).rpartition(".")[0] + ".inputs"


def copies(directory, plan):
    """{path: where its copy is} of the plan's other files in the directory ``directory`` (``kept``'s)."""
    return {name: os.path.join(str(directory), str(place)) for place, name in enumerate(plan["inputs"])}


def keep(tree, plan, recorded, directory, at=None):
    """Copy every other file of ``plan`` (its ``inputs``) from ``tree``, which holds the finished
    render of the original (or from where ``at`` says the render has it: ``digests``'), into the
    new directory ``directory``, bytes and mode, and answer the
    mode of each copy, {path: its permission bits}: what the record of the reference keeps
    beside the digests, and what says that the copies were kept (``copies`` says where).
    ``recorded``: {path: sha256}, ``digests``' of the same files. ValueError where a copy is not
    the recorded bytes (the file is no regular file of the tree any more, or it was written
    between the two readings): nothing is to be kept of a render whose step cannot be given what
    it read, and what was copied by then is the caller's to take away (product_runs._dropped)."""
    os.makedirs(directory)
    found = copies(directory, plan)
    for name, target in found.items():
        source = (at or {}).get(name) or product_runs._stands(tree, name)
        if source is not None:
            shutil.copyfile(source, target)
            shutil.copymode(source, target)
        if source is None or commands._digest(target) != recorded.get(name):
            raise ValueError("a file the encoder step read is not the bytes that were recorded of it: no copy of it is kept")
    return {name: stat.S_IMODE(os.lstat(target).st_mode) for name, target in found.items()}


def held(copies, recorded, modes):
    """Hold the kept copies of a reference's other files (``copies``') to what the reference
    recorded of them: ``recorded`` {path: sha256} and ``modes`` {path: permission bits} (``keep``'s).
    ValueError where the copies are not those of the recorded paths, each of them and no other,
    or one is not a regular file behind no link, of those bytes and with that mode. A copy is
    given to a step only where it is what the original's step was given: other bytes are another
    list or another script, and a script without its mode is one that cannot be started."""
    def same(name):
        try:
            found = os.lstat(copies[name])
        except OSError:
            return False
        return stat.S_ISREG(found.st_mode) and stat.S_IMODE(found.st_mode) == modes[name] \
            and commands._digest(str(copies[name])) == recorded[name]

    if not isinstance(modes, dict) or not set(copies) == set(recorded) == set(modes) or not all(same(name) for name in copies):
        raise ValueError("the kept files of the encoder step are not what the reference recorded of them "
                         "(their bytes and their modes): the step is not run with them")


def _words(stage, run):
    """The words the planned command ``run`` is started with in the stage ``stage`` (see _START), or
    None where its directory is no directory of the stage."""
    top = os.path.realpath(str(stage))
    directory = os.path.realpath(os.path.join(top, run["cwd"]))
    if not (directory == top or directory.startswith(top + os.sep)) or not os.path.isdir(directory):
        return None
    argv = [word.replace(product_trace.ROOT, top) for word in run["argv"]]
    program = (run.get("program") or "").replace(product_trace.ROOT, top) or argv[0]
    unset = list((run.get("env") or {}).get("unset") or ())
    return [sys.executable, "-I", "-S", "-c", _START, directory, str(len(unset)), *unset, argv[0], program, *argv[1:]]


def _removed(stage):
    """Take the stage ``stage`` away with what the step wrote into it (a second name of a file takes
    nothing from the tree). A step may leave a directory it closed, to others or to itself, and a
    stage that stays would stand where the next run's is made: where the first removal leaves
    something, each directory of the stage is opened to its owner and it is removed again. Only
    directories are opened: a file of the stage may be a second name of a file of the tree, whose
    mode is the tree's."""
    shutil.rmtree(stage, ignore_errors=True)
    if not os.path.isdir(stage) or os.path.islink(stage):
        return
    waiting = [str(stage)]
    while waiting:
        directory = waiting.pop()
        try:
            os.chmod(directory, 0o700)
            with os.scandir(directory) as entries:
                waiting += [entry.path for entry in entries if entry.is_dir(follow_symlinks=False)]
        except OSError:
            continue
    shutil.rmtree(stage, ignore_errors=True)


def _placed(source, target, second_name):
    """Put the file ``source`` at the path ``target`` of a stage, with the directories on its way:
    under a second name where ``second_name`` and the file system gives one, else as a copy with
    its mode."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if second_name:
        try:
            os.link(source, target)
            return
        except OSError:
            pass
    shutil.copyfile(source, target)
    shutil.copymode(source, target)


def _staged(tree, stage, plan, output, inputs=None, at=None):
    """Fill the new directory ``stage`` with what the planned step is run on (see the module): the
    step's directory and the one ``output`` is written in (the file the step itself writes its
    film at: ``again``), and each picture and other file of the plan at its own path. A picture
    is the regular file of ``tree`` behind no link, or the file ``at`` names for its path ({path:
    the file the render has for it}: the files that were packed and measured, wherever the render
    has them): the same file
    under a second name, or a copy with its mode where the file system gives no second name. An
    other file is a copy, with its mode, of the kept one that ``inputs`` names for its path
    (``copies``'), and never a second name of it, and all such copies of a stage have ONE time,
    that of the staging: equal among themselves, and after every picture that is the tree's file
    under a second name (one that had to be copied is newer), at the freeze's proof and at every
    comparison alike (a step that compares the times of its files does the same work each time).
    Where ``inputs`` is None (a reference that kept none) it is taken from the tree as a
    picture is. A file of the tree that is no such file is not there (the callers look at each
    before; the step then fails or writes another film); a kept file that is not there is an
    error (``again`` looks at each just before).
    False where a path of the plan leads out of the tree, or one stands in another's way: no plan
    of a render, and nothing is started."""
    moment = time.time_ns()
    try:
        for name in (plan["runs"][0]["cwd"], os.path.dirname(product_runs._inside(output))):  # (ValueError, as below)
            if name not in ("", "."):  # (the top itself is there)
                os.makedirs(os.path.join(stage, product_runs._inside(name)), exist_ok=True)
        for name in (*plan["pictures"], *plan["inputs"]):
            target = os.path.join(stage, product_runs._inside(name))  # (ValueError: a path that leads out of the tree)
            if inputs is None or name not in plan["inputs"]:
                source = (at or {}).get(name) or product_runs._stands(tree, name)
                if source is not None:
                    _placed(source, target, True)
            else:  # (``again`` looked at each kept file just before: OSError where one went since)
                _placed(inputs[name], target, False)
                os.utime(target, ns=(moment, moment))
    except (ValueError, FileExistsError, NotADirectoryError, IsADirectoryError):
        return False
    return True


def again(tree, product, command, plan, output, *, stage, limits=None, deadline, tools, name="original", hide=(),
          inputs=None, at=None):
    """Run the planned encoder step again on the pictures of ``tree`` (which holds a finished render
    of ``command``, a command of the normalized block ``product``), in a stage of its own:

        {"status": one of STATUSES, "seconds", "cpus", "exit_code",
         "fingerprint": the new file's (product_video.fingerprint; where encoded),
         "sha256", "bytes": of the new file (where encoded),
         "output_tail": {"stdout", "stderr"}, "why", "limit", "reason" (where it did not pass)}

    ``stage``: a path at which nothing stands (FileExistsError: nothing is made or run), beside
    the tree and not inside it, where no command of a render can have written. A directory is made
    there that holds the plan's pictures as ``tree`` has them (or as ``at`` names them: {path: the
    file the render has for it}, product_runs._Had's), its other files as copies of the
    kept ones (``inputs``: ``copies``' of the original's render, which the caller holds to their
    recorded digests; ValueError where one of them is no regular file by now: the step is not
    run without it, and nothing is made; None for a reference that kept none: they are then
    ``tree``'s too) and
    nothing else (``_staged``), the step runs in it as in a tree, the film it wrote is read from
    it, and it is taken away before this returns, however the step ended. Nothing is added to
    ``tree``, moved in it or taken from it: the render's own film stays at ``output`` (a step
    that writes in place into a file it read: see the module). Where the plan names the file the
    step itself wrote (``film``: the render carried the film from there to ``output``), that is
    the file the step's film is read at, and its directory the one the stage is given; nothing of
    what carried the film is run, and a plan without the key (every plan sealed before a film was
    followed back) is read as before.

    The step is started as the command's own run is (see the module): the command's check with the
    step's recorded words, in the sandbox (product_runs.SandboxMissing where there is none: nothing
    is made or run), without the network, on the processors the command declares, under the limits
    (``limits``: {"processes", "memory_mb"}, for a command that names none), with the block's
    environment and the step's recorded variables over it, in the step's directory. ``deadline``
    (monotonic) ends it where its own time limit, the command's, does not; ``reason`` is then
    "budget_exhausted". ``tools``: product_video.tools()'s. ``name``: whose tree it is, "original"
    or "candidate". ``hide``: paths the step may not read, beside ``tree`` itself and what the
    context this is called from keeps private (a render hides its kept media and its own files so,
    product_runs.render).

    ``failed``: the step did not end with the status 0, passed a limit (``limit``), could not be
    started (``reason``: "verifier_failed", as where the sandbox program itself ended every start:
    nothing is then said of the tree), or a path of the plan leads out of the tree (``why``:
    "directory"; nothing was started). ``output_missing``: it ended well and what stands at
    ``output`` (the plan's ``film``, where it names one) in the stage is no regular file of it that
    decodes (``why``: one of product_runs.NOT_MADE).
    """
    from . import check_executor, confinement
    product_runs.sandbox()  # SandboxMissing: no command of a product is run as the account
    began = time.monotonic()
    record = {"status": "failed", "seconds": 0.0}
    left = deadline - began
    if left <= 0:
        return {**record, "status": "timed_out", "reason": "budget_exhausted"}
    run, film = plan["runs"][0], plan.get("film") or output  # where the step itself wrote the film
    if inputs is not None and not all(inputs.get(name) is not None and os.path.isfile(inputs[name])
                                      and not os.path.islink(inputs[name]) for name in plan["inputs"]):
        # (The caller held them to their digests a while ago: a step that fails for a kept file that went since
        # would be told as the tree's failure.)
        raise ValueError("a kept file of the encoder step is not there: the step is not run without it")
    os.mkdir(stage)  # FileExistsError: what stands there is not the verifier's, and nothing is run over it
    try:
        words = _words(stage, run) if _staged(tree, stage, plan, film, inputs, at) else None
        if words is None:
            return {**record, "why": "directory"}
        top = os.path.realpath(str(stage))
        made = {**product_runs.check(product, command), check_executor.TREE: "candidate" if name == "candidate" else "original"}
        made["name"] = "product-encoder-" + command["id"]
        made["argv"] = words
        # The step's own variables stand over the block's: what it was given beyond the launcher's.
        given = {key: value.replace(product_trace.ROOT, top) for key, value in ((run.get("env") or {}).get("set") or {}).items()}
        if given or made.get("env"):
            made["env"] = {**(made.get("env") or {}), **given}
        bounds = {**(limits or {}), **(command.get("limits") or {})}  # each limit the command does not name is the render's
        # The tree is no place of the step's: hidden, where the stage does not lie in it (nor it in the stage).
        apart = os.path.commonpath([top, os.path.realpath(str(tree))]) not in (top, os.path.realpath(str(tree)))
        with confinement.keeping([*map(str, hide), *([str(tree)] if apart else ())]):
            for _ in range(product_runs.SANDBOX_TRIES):
                left = deadline - time.monotonic()
                result, held = commands.started(stage, {**command, **({"limits": bounds} if bounds else {})}, made, left,
                                                gate="product")
                # A run the sandbox program itself ended is no run of the step: it is started again (product_runs._unmade).
                unmade = result["status"] != "passed" and product_runs._unmade(result.get("exit_code"), result.get("stdout"),
                                                                               result.get("stderr"))
                if not unmade or deadline - time.monotonic() <= 0:
                    break
        took = result.get("duration_seconds")
        record.update(seconds=round(took, 3) if isinstance(took, (int, float)) else 0.0,
                      cpus=len(held) if held else commands.cores(), exit_code=result.get("exit_code"))
        tail = {"stdout": result.get("stdout", "")[-TAIL:], "stderr": result.get("stderr", "")[-TAIL:]}
        if result["status"] != "passed":
            ended = result["status"] == "timed_out" and left < command["timeout"]
            return {**record, "status": "timed_out" if result["status"] == "timed_out" else "failed",
                    **({"reason": "budget_exhausted"} if ended else
                       {"reason": "verifier_failed"} if unmade or result["status"] == "execution_failed" else {}),
                    **commands._ended(result), "output_tail": tail,
                    **({"error": str(result["error"])[:500]} if result.get("error") else {})}
        # What the step wrote is read as an output of the command is (product_runs._outputs): a regular file of
        # the stage, behind no link, that decodes, read in the time a command's outputs have and never past the end.
        allowed = time.monotonic() + product_runs.FINGERPRINT_SECONDS
        prints, files, missing = product_runs._outputs(stage, {"outputs": [film]}, tools, None, min(allowed, deadline))
        if missing and missing[0]["why"] == "not_read_in_time" and deadline < allowed:
            return {**record, "status": "timed_out", "reason": "budget_exhausted"}  # the batch's end cut the reading
        if missing:
            return {**record, "status": "output_missing", "why": missing[0]["why"], "output_tail": tail,
                    **({"error": missing[0]["error"]} if missing[0].get("error") else {})}
        return {**record, "status": "encoded", "fingerprint": prints[film], **files[film]}
    finally:
        _removed(stage)
