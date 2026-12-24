# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Which lines and functions of a render's code did not run: a hint for the authors of a product job.

An author who reduces a unit wants to know what the film does not use. One more render of the
original by a command that is delivered, with a few things put in its way, tells it per function
and per line: ``environment`` writes compiler wrappers (``cc``, ``gcc``, ``g++``, ``c++``, ``clang``,
``clang++``: the real compiler, GNU's or clang, with its counting on and with every function
kept, also one nothing calls) and a start-up file for Python that notes what is called, and
answers the variables that render is given. ``collect`` then reads what the render left: the
compilers' counts of each function and each line (through gcov, and through llvm-cov for clang)
and the Python notes, and says, for the files it is asked about, the functions that never ran,
the lines whose code never ran and those whose code ran. Several renders are one answer
(``union``): what ran in one of them ran.

A build that names its compiler by a full path never meets a wrapper on PATH. The compilers a
recorded render started that way (``compilers``) get a wrapper each (``absolute``) that the
render's sandbox shows in the compiler's own place, with the compiler's directory a second time
beside it; outside a sandbox, and where that second view would show something hidden, such a
compiler runs as it is and nothing is said of what it built.

What an author is told of the lines is made here too. ``ranges`` joins the lines that never ran
into ranges; ``told`` gives each range the text of its lines, because a number is a place in the
original's file and every change moves it; ``placed`` finds the lines again by that text in a
file that has changed since, or that was made of passages of other files. ``measure`` (``python -m
nanolize.product_coverage``) only measures, without a job: how much of each unit never runs.

It is a hint and nothing more. What did not run in these renders may run at a size nobody
counted; a job compares every delivered command before it delivers, so taking a function or a
line out is a change like any other. It says something for C and C++ built by GNU's compiler
or by clang, for Python, and for scripts that Node runs (product_coverage_node: Node records
what ran by itself, where a variable names a place for it); for every other language and for a
file that render neither compiled nor loaded it says nothing, and ``collect`` names those files. The render's own film is
of no use (the code was built another way) and nothing else of a job depends on this render.

Where it cannot know, it is silent: it never names a function or a line that ran. A compiled
program writes its counts when it ends in the ordinary way; one that a signal or a closed pipe
ended, or that left by ``_exit``, writes none, and so does one the render never started. Nothing
tells these apart, so of the sources of an object that left no counts nothing is said (a
header such an object includes among them), and of no C file where a count file could not be
read. A Python process notes a function the first time it is called, so a worker that ends
without its exit handlers has left its notes. Functions are not put into their callers before
they are counted (GNU's ``-fno-early-inlining``; clang counts before it does), so a call the
compiler works out by itself is still a call that ran. Clang's counts do not say what a relative
file name is relative to, and its reader lists a file's lines only from the directory its
compiler was started in: each wrapper notes where it was started and where it wrote, the counts
are read there, and a name that two files answer to is laid on neither (``_answers``). The counts of the two kinds of compiler are read by
different programs, and a count file does not say who wrote it: a render that used both says
nothing of compiled code. A line is one that holds code the compiler counts; what stands
between two such lines (a brace, a comment, a declaration) is told with them only over a few
lines (GAP), never across a line that ran.

What stays, and can name something that is needed: a program that ran several times and wrote
its counts some of those times only; what the compiler works out by itself and never runs (a
constant expression is counted as never run, and the film needs it); outside a job, where no
recorded render says which compilers a build starts, an object of a compiler that no wrapper
stands for (a name PATH resolves that is none of COMPILERS), whose header's functions are then
named though that object ran them, and in a job the same of a compiler whose name is no
compiler's here (icx, tcc, zig: ``compilers`` knows cc, gcc, g++, c++, clang and clang++); a
Python process that never loaded the start-up file (started with -I, -E or -S, or with an
environment of the program's own making), whose calls and lines in a file that a noted
process loaded too are told as never run; a process of Node that another process ended
(product_coverage_node); a note of a Python process that could not be written.

A Python process on an interpreter that can tell the lines it runs (3.12 and later) notes them
as well: of each piece of code that starts, its lines, and each line the first time it runs. So
a line that never ran in a function that ran can be named, and a function that never ran by its
statements. An older interpreter notes functions as before and no lines: of a file that such a
process ran code of no line is named (the line may have run there), and of no file where the
line notes could not be read whole. Of the interpreter's own code, its library and the packages
installed into it, the newer one notes nothing.
"""
from __future__ import annotations

import ast
import bisect
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time

COMPILERS = ("cc", "gcc", "g++", "c++", "clang", "clang++")
FLAGS = ("--coverage", "-fkeep-inline-functions", "-fkeep-static-functions", "-fno-early-inlining")
# What a wrapper adds, by what the compiler says it is. Clang counts in the form GNU's reader knows (its counts
# lie beside the objects as GNU's do) and is told to emit every function a file defines, also one nothing calls:
# a function that is not emitted has no count, and nothing could be said of it.
OPTIONS = {"gnu": FLAGS, "clang": ("--coverage", "-femit-all-decls")}
READERS = {"gnu": "gcov", "clang": "llvm-cov"}  # the program that reads the counts of each
RAN = "ran-"  # in the directory of the counts, before a kind: the working directories its wrappers were started in
OVER = "over-"  # there, before the number of a wrapper that stands in a compiler's own place: that it ran
C_FAMILY = (".h", ".hh", ".hpp", ".hxx", ".inc", ".ipp", ".tpp", ".c", ".cc", ".cpp", ".cxx")
NODE = (".js", ".mjs", ".cjs")  # what Node runs and records of itself (product_coverage_node.EXTENSIONS)
COUNTED = (*C_FAMILY, ".py", *NODE)  # the files something can be said of: a render is worth making for these alone
VARIABLE = "NANOLIZE_COVERAGE"
GCOV_SECONDS = 120
MAX_DATA_FILES = 20000  # the count files of one render that are read
_STARTUP = '''\
import os, sys, threading
_HOME, _CWD, _SEEN = os.environ.get("%s"), os.getcwd(), set()


def _called(frame, event, arg):
    if event == "call":
        code = frame.f_code
        key = (code.co_filename, code.co_name, code.co_firstlineno)
        if key not in _SEEN:
            _SEEN.add(key)
            _note("python", "%%s\\t%%s\\t%%d\\n" %% (os.path.join(_CWD, key[0]), key[1], key[2]))


def _note(kind, text):
    # At the first call, not when the process ends: a worker that ends without its exit handlers has left
    # its notes. Each process writes files of its own (a forked worker is another process), opened and
    # closed for each note: no descriptor is kept that the program could close and then be given again
    # for a file of its own, into which a note would be written.
    try:
        notes = os.open(os.path.join(_HOME, "data", "%%s-%%d.txt" %% (kind, os.getpid())),
                        os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(notes, text.encode("utf-8", "surrogateescape"))
        finally:
            os.close(notes)
    except (OSError, ValueError):  # (a name that cannot be written: the program is not to hear of it)
        pass


def _watch(monitoring):
    # An interpreter that can tell the lines it runs (sys.monitoring, Python 3.12): each function and each
    # line is told once and then switched off at its place, so a loop costs what it costs without this. A
    # function is noted as the profile function notes it, and beside it the lines of its own code (C: those
    # of a function defined in it are that function's); a line is noted (L) the first time it runs. Lines
    # are told only of code that was noted, so the interpreter's own files cost one call a function.
    # (The numbers no tool is given by name come first: a program that starts a coverage tool or a profiler
    # of its own after this still finds that tool's number free.)
    for tool in (3, 4, monitoring.COVERAGE_ID, monitoring.PROFILER_ID, monitoring.DEBUGGER_ID, monitoring.OPTIMIZER_ID):
        try:
            monitoring.use_tool_id(tool, "nanolize")
            break
        except ValueError:  # another tool of the program has this number
            continue
    else:
        return False
    # Nothing is noted of the interpreter's own code: its library and the packages installed into it, its
    # frozen modules, text that is no file.
    own = {os.path.dirname(os.__file__)}
    try:
        import site, sysconfig
        own.update(sysconfig.get_path(name) for name in ("stdlib", "platstdlib"))
        own.update(site.getsitepackages() + [site.getusersitepackages()])
    except Exception:
        pass
    own = ("<",) + tuple(sorted(os.path.join(path, "") for path in own | set(map(os.path.realpath, own)) if path))

    def started(code, offset):
        name = code.co_filename
        if name.startswith(own):
            return monitoring.DISABLE
        # The lines of what follows the instruction a function starts at: the line of its def alone is the
        # def's, which the code around it runs.
        lines = ",".join(map(str, sorted({line for _, end, line in code.co_lines() if line and end > offset + 2})))
        key = (name, code.co_name, code.co_firstlineno, lines)
        if key not in _SEEN:
            _SEEN.add(key)
            path = os.path.join(_CWD, name)
            _note("python", "%%s\\t%%s\\t%%d\\n" %% (path, key[1], key[2]))
            _note("pylines", "C\\t%%s\\t%%s\\n" %% (path, lines))
        monitoring.set_local_events(tool, code, monitoring.events.LINE)
        return monitoring.DISABLE

    def ran(code, line):
        key = (code.co_filename, line)
        if key not in _SEEN:
            _SEEN.add(key)
            _note("pylines", "L\\t%%s\\t%%d\\n" %% (os.path.join(_CWD, key[0]), line))
        return monitoring.DISABLE

    # The places switched off are the interpreter's, of all its threads, and a forked worker has them as its
    # parent left them: what the parent noted is in the parent's file, and the worker notes what is new to it.
    monitoring.register_callback(tool, monitoring.events.PY_START, started)
    monitoring.register_callback(tool, monitoring.events.LINE, ran)
    monitoring.set_events(tool, monitoring.events.PY_START)
    return True


if _HOME and not (hasattr(sys, "monitoring") and _watch(sys.monitoring)):
    sys.setprofile(_called)
    threading.setprofile(_called)
''' % VARIABLE


def _kind(program):
    """What a compiler says it is: "gnu", "clang" (a key of OPTIONS: its wrapper's options and the
    reader of its counts are that kind's), or None for a program that is neither."""
    try:
        said = subprocess.run([program, "--version"], capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return kind_said(said)


def kind_said(said):
    """The kind of the compiler that printed ``said`` when asked for its version, or None."""
    if "clang" in said.lower():
        return "clang"
    return "gnu" if "Free Software Foundation" in said else None


def _quoted(word):
    """``word`` as one word of a shell's line, whatever it holds."""
    return "'" + str(word).replace("'", "'\\''") + "'"


HEAD = "#!/bin/sh\nout=\nlast=\nsource=\n"  # how every wrapper begins: what a sandbox knows one by (check_sandbox._over)


def _script(real, kind, directory, names=None, mark=None):
    """The wrapper of the compiler ``real`` of the kind ``kind``: it notes the directory it was
    started in, what it was asked to write and whether it was given something to compile (one
    line in ``directory``/data/ran-<kind>, tabs between: which kinds of compiler a render used;
    for the counts that lie beside an object, where the compiler that wrote it was started,
    which is what a count's relative file names are relative to; and whether an object was
    written where no count is looked for) and becomes the real compiler with that kind's options
    behind the caller's. A note that cannot be written is no failure of a compile. ``names``: {the name it may be started under: the program to become for that name},
    for a wrapper that stands in the place of a file several names lead to (``absolute``); under
    any other name it becomes ``real``. ``mark``: a file of the notes that it makes, which says to
    whoever reads what a render left that this wrapper ran (nothing is decided by it: the render
    writes there)."""
    notes = _quoted(Path(directory) / "data" / (RAN + kind))
    options = " ".join(OPTIONS[kind])
    named = "".join("  %s) exec %s \"$@\" %s ;;\n" % (_quoted(name), _quoted(program), options)
                    for name, program in sorted((names or {}).items()))
    return (HEAD + "for word in \"$@\"; do\n  case \"$word\" in\n    -o?*) out=${word#-o} ;;\n"
            "    *.c|*.cc|*.cpp|*.cxx|*.c++|*.C|*.m|*.mm|*.i|*.ii|-c|-S) source=compiled ;;\n  esac\n"
            "  [ \"$last\" = -o ] && out=$word\n  last=$word\ndone\n"
            "printf '%%s\\t%%s\\t%%s\\n' \"$PWD\" \"$out\" \"$source\" 2>/dev/null >> %s\n%s%sexec %s \"$@\" %s\n") % (
        notes, "printf '' 2>/dev/null >> %s\n" % _quoted(Path(directory) / "data" / mark) if mark else "",
        "case \"${0##*/}\" in\n" + named + "esac\n" if named else "", _quoted(real), options)


MAX_ABSOLUTE = 16  # the compilers of one render that are wrapped where they stand
MAX_ASKED = 64  # the programs of one record that are asked what they are
REFUSED = ".refused"  # behind a wrapper's path: the sandbox of a step did not put it in its compiler's place
_COMPILER = re.compile(r"(?:[A-Za-z0-9_.]+-)*(?:cc|gcc|g\+\+|c\+\+|clang|clang\+\+)(?:-?[0-9][0-9.]*)?\Z")


def compilers(graph):
    """The compilers a recorded render started: the programs of its steps (``graph``:
    product_trace.graph's, as a job keeps it) whose file name is a compiler's (cc, gcc, g++, c++,
    clang, clang++, also behind a target's name and before a release's number), sorted, each
    once. The record holds what was executed, so a compiler that a build found through PATH is
    there by its full path as one it named so. A full path outside the tree is what ``absolute``
    wraps where it stands: a wrapper on PATH is never met by a build that names its compiler by
    a full path. A compiler of the tree itself, or one the record names without a full path, is
    answered as the record names it: none can be wrapped, and it is answered so that the render
    knows that a compiler ran which compiles without counts (product_runs._counting). A record
    of any shape gives what it holds of this form, and nothing where it holds nothing. A
    compiler of another name (icx, tcc, zig) is not known as one: see the module's text."""
    found = set()
    for step in graph.get("steps") or () if isinstance(graph, dict) else ():
        for run in step.get("runs") or () if isinstance(step, dict) else ():
            program = run.get("program") if isinstance(run, dict) else None
            if isinstance(program, str) and _COMPILER.match(os.path.basename(program)):
                found.add(os.path.normpath(program) if os.path.isabs(program) else program)
    return sorted(found)


def _linked(name, real):
    """Whether the name ``name`` in the directory of the file ``real`` leads to it by links that stay
    in that directory: such a name is the same in a second view of the directory."""
    path = os.path.join(os.path.dirname(real), name)
    for _ in range(16):
        if path == real:
            return True
        try:
            target = os.readlink(path)
        except OSError:
            return False
        if os.path.isabs(target) or os.sep in target:
            return False
        path = os.path.join(os.path.dirname(real), target)
    return False


def absolute(directory, programs, home=None, kind=None):
    """Prepare the wrappers of compilers that the build names by a full path (``programs``:
    ``compilers``'s answer; ``directory``: that of the render's counts, where a wrapper writes its
    notes), and answer what the sandbox of that render needs to put each in its compiler's place::

        [{"real": "/usr/bin/aarch64-linux-gnu-gcc-13",     # the compiler's own file, whatever names lead to it
          "wrapper": "<home>/over/1",                      # the script that is to stand at that path
          "mirror": "<home>/real/1",                       # where the directory two above the file is seen again
          "kind": "gnu"}]

    ``home``: where the wrappers and the second views lie, a directory of the verifier's own that
    NO STEP OF THE RENDER CAN WRITE (beside the directory of the counts where None). The sandbox
    binds what stands there over a file of the machine and shows a directory of the machine
    there; a render that could write it would put a link in the wrapper's place before its next
    step and read, at its compiler's path, whatever the link names outside the sandbox.

    A wrapper on PATH helps where a build looks its compiler up; one that names it by a full path
    is given the wrapper AT that path, inside the render's sandbox alone: the sandbox shows the
    wrapper where the compiler's file stands, and the directory two levels above that file (``/usr``
    for ``/usr/bin/gcc``) a second time at ``mirror``, where the wrapper finds the real compiler.
    It is the directory two above and not the file alone, because a compiler looks for its own
    parts from the path it was started by (clang its headers, GNU's its passes): there they stand
    beside it as before. Every name that leads to the file then reaches the wrapper; a compiler
    behaves by the name it is called by (clang++ and clang are one file), so the wrapper becomes
    the real compiler under the name it was itself started by, where that name stands in the
    compiler's own directory and leads to it by links within that directory (``_linked``).

    Only a full path to a regular file that can be run and that says it is GNU's compiler or clang
    is wrapped, each file once, MAX_ABSOLUTE at most, and of a record's programs only the first
    MAX_ASKED are asked. ``kind``: who asks a program what it is (its path ->
    "gnu", "clang" or None). The paths are a record of what the project's own render started, so
    the project chose them: a caller that has them from such a record gives a ``kind`` that asks
    INSIDE THE RENDER'S SANDBOX (product_runs._kinds) and never starts one of them as the account;
    ``_kind``, which starts the program where this process runs, is for paths the caller chose. Everything is written here, before a step of
    the render runs, for the reason ``product_runs._counting`` states. Whether the sandbox then
    does it is the sandbox's to decide (check_sandbox._over: never where a second view of that
    directory would show the render something that is hidden from it); a compiler it leaves as
    it is compiles without counts, and nothing is said of what it built."""
    directory = Path(directory).resolve()
    home = Path(str(directory) + "-wrapped") if home is None else Path(home).resolve()
    found, seen = [], set()
    for program in [program for program in programs if os.path.isabs(program)][:MAX_ASKED]:
        real = os.path.realpath(program)
        if real in seen or len(found) >= MAX_ABSOLUTE:
            continue
        seen.add(real)
        if not os.path.isfile(real) or not os.access(real, os.X_OK) or os.path.dirname(os.path.dirname(real)) == os.path.dirname(real):
            continue
        said = (kind or _kind)(real)
        if said not in OPTIONS:
            continue
        number = str(len(found) + 1)
        mirror, wrapper = home / "real" / number, home / "over" / number
        mirror.mkdir(parents=True, exist_ok=True)
        wrapper.parent.mkdir(parents=True, exist_ok=True)
        beside = mirror / os.path.basename(os.path.dirname(real))
        try:
            names = sorted(name for name in os.listdir(os.path.dirname(real))
                           if _COMPILER.match(name) and name != os.path.basename(real) and _linked(name, real))
        except OSError:
            names = []
        (directory / "data").mkdir(parents=True, exist_ok=True)
        wrapper.write_text(_script(str(beside / os.path.basename(real)), said, directory,
                                   {name: str(beside / name) for name in names}, OVER + number), encoding="utf-8")
        wrapper.chmod(0o755)
        found.append({"real": real, "wrapper": str(wrapper), "mirror": str(mirror), "kind": said})
    return found


def environment(directory, env=None, wrappers="bin"):
    """Prepare ``directory`` (a new or empty one outside the tree) for one render with coverage and
    answer what that render is given::

        {"env": {"PATH": "<directory>/bin:<PATH>", "PYTHONPATH": "<directory>/python[:<PYTHONPATH>]",
                 "NANOLIZE_COVERAGE": "<directory>", "NODE_V8_COVERAGE": "<directory>/data/node"},
         "compilers": ["cc", "gcc"],     # the names that are wrapped: GNU compilers and clang found on PATH
         "python": True}

    ``env``: the environment the render would get without it (this process's where None); the
    variables answered are whole values to set in its place. Where the steps of one render do not
    all run with the same PATH (a block or a step that sets its own), each such environment gets
    wrappers of its own: ``wrappers`` names their directory below ``directory`` ("bin" unless
    named), and the counts of all of them lie in the one ``directory``.
    """
    from . import product_coverage_node
    env = os.environ if env is None else env
    directory = Path(directory).resolve()
    for name in (wrappers, "python", "data"):
        (directory / name).mkdir(parents=True, exist_ok=True)
    wrapped = []
    for name in COMPILERS:
        real = shutil.which(name, path=env.get("PATH"))
        kind = _kind(real) if real else None
        if kind:
            script = directory / wrappers / name
            script.write_text(_script(real, kind, directory), encoding="utf-8")
            script.chmod(0o755)
            wrapped.append(name)
    (directory / "python" / "sitecustomize.py").write_text(_STARTUP, encoding="utf-8")
    return {"env": {"PATH": os.pathsep.join(filter(None, [str(directory / wrappers), env.get("PATH")])),
                    "PYTHONPATH": os.pathsep.join(filter(None, [str(directory / "python"), env.get("PYTHONPATH")])),
                    VARIABLE: str(directory), **product_coverage_node.environment(directory)},
            "compilers": wrapped, "python": True}


def _read(asked, where, deadline):
    """What a reader of counts prints (``asked``: its command, run in ``where``), or None where it
    could not be run, did not end well or did not end in its time.

    The files were written by the render: by code of the project, into its own tree. The reader reads
    them outside the render's sandbox, so each run of it is held as the verifier's decoder is
    (product_video._held: a ceiling on its address space and its processor time, no core file,
    and no byte written into any file: it prints to its pipe alone), with nothing of this
    process's environment. ``deadline`` (monotonic): the reading ends with it; TimeoutError where
    it is past before this file was read, so that a batch is never ended by the scheduler over a
    hint."""
    from . import product_video
    seconds = GCOV_SECONDS if deadline is None else min(GCOV_SECONDS, deadline - time.monotonic())
    if seconds <= 0:
        raise TimeoutError("The time of the batch ended while the counts of the render were read")
    try:
        done = subprocess.run(asked, cwd=where, capture_output=True,
                              timeout=seconds, stdin=subprocess.DEVNULL, env=dict(product_video.CLEAN),
                              preexec_fn=product_video._held(seconds))
    except subprocess.TimeoutExpired:
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("The time of the batch ended while the counts of the render were read") from None
        return None
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 or asked[1] != "gcov" else None


def _answers(gcov, path, deadline=None, kind="gnu", started=None, tree=None):
    """A reader's own reading of one count file or notes file: its answers, or None where it gave none.
    ``gcov``: the reader of the kind ``kind`` (GNU's gcov, which answers JSON, or llvm-cov, whose
    plain text ``_text`` brings into the same form; ``_read`` runs either).

    GNU's answer says where its compiler was started, and so what a relative file name is relative
    to. Clang's does not, and llvm-cov lists the lines of a file only where it can open it: read
    from another directory than the one the compiler was started in, it names the file and no
    line of it, which would read as a file all of whose code ran. So llvm-cov is run in each
    directory in which a clang was started that wrote the object the counts lie beside, by its
    name, or one of no stated name into that directory (``started``: the wrappers' notes,
    ``_started``; where no note names the object, in each one that wrote into the directory;
    where none names the directory, in each one a clang was started in; and where there is no
    note, in the directories above the count file, up to ``tree``; MAX_TRIED at most), and a reading counts where it lists lines for every file
    of the tree it names. That directory is then the answer's working directory. Where the
    readings of two directories lay a name on two different files, or none counts, the answer is
    None: counts that are laid on the wrong file name a line that ran."""
    if kind != "clang":
        said = _read([gcov, "--json-format", "--stdout", path.name], path.parent, deadline)
        found = []
        for line in (said or "").splitlines():
            try:
                found.append(json.loads(line))
            except ValueError:
                continue
        return found or None
    above = [str(folder) for folder in path.parents if tree is None or str(folder) == str(tree)
             or str(folder).startswith(str(tree) + os.sep)]
    # The compilers that wrote into the count file's own directory; where no note names it (an output that
    # was not named by -o and a word), every directory one was started in.
    # (Only in the tree: the note lies where the render writes, and a reader is started nowhere else for it.)
    started = [start for start in started or () if tree is None or start[0] == str(tree)
               or start[0].startswith(str(tree) + os.sep)]
    # The compilers that wrote into the count file's own directory: those that were asked for this object by
    # name (the counts lie beside the object, under its name) with those that named none; where no note names
    # the directory, every directory one was started in.
    beside = [(base, stem) for base, out, stem, _ in started if out == str(path.parent)]
    named = [base for base, stem in beside if stem and (path.stem == stem or path.stem.startswith(stem + "-"))]
    tried = list(dict.fromkeys([*named, *(base for base, stem in beside if not stem)] if named else
                               [base for base, _ in beside] or [start[0] for start in started])) or above
    if len(tried) > MAX_TRIED:
        return None
    good, laid = None, set()
    for base in tried:
        said = _read([gcov, "gcov", "-b", "-t", "-m", str(path)], base, deadline) if os.path.isdir(base) else None
        read = _text(said) if said is not None else None
        if not read or not read["files"]:
            continue
        places = tuple(os.path.realpath(os.path.join(base, entry["file"])) for entry in read["files"])
        inside = [place == str(tree) or place.startswith(str(tree) + os.sep) for place in places] if tree is not None \
            else [True] * len(places)
        if all(entry["listed"] or not within for entry, within in zip(read["files"], inside)):
            good = good or {**read, "current_working_directory": base}
            laid.add(tuple(place for place, within in zip(places, inside) if within))
    return [good] if good is not None and len(laid) == 1 else None


_COUNTED = re.compile(r" *(-|#####|=====|[0-9]+)\*?: *([0-9]+):")
_ENTERED = re.compile(r"function (.+) called ([0-9]+) returned [0-9]+% blocks executed [0-9]+%\Z")


def _text(said):
    """What llvm-cov printed of one count file (``llvm-cov gcov -b -t -m``), in the form of one of
    gcov's JSON answers: {"files": [{"file", "listed": how many lines of the file it printed,
    "functions": [{"demangled_name", "start_line", "end_line", "execution_count"}], "lines":
    [{"line_number", "count"}]}]}.

    Its text is, file by file, a line ``-: 0:Source:<name>`` and then every line of the source
    behind ``<count>: <number>:``, the count ``-`` where the line holds no code and ``#####`` or
    ``=====`` where its code never ran; before the first line of a function stands ``function
    <name> called <times> ...``. A line of the source cannot be taken for one of these: it always
    stands behind its count and its number (the text is cut at new lines alone). Where a function
    ends is not said (``end_line`` is its first line), and no working directory (``_answers``)."""
    files, entry, waiting = [], None, []
    for line in said.split("\n"):  # (at a new line alone: a form feed in a source line ends no line of the reader's)
        entered = _ENTERED.match(line)
        if entered:
            waiting.append((entered.group(1), int(entered.group(2))))
            continue
        counted = _COUNTED.match(line)
        if not counted:
            continue
        times, number = counted.group(1), int(counted.group(2))
        if not number:
            if line[counted.end():].startswith("Source:"):
                entry = {"file": line[counted.end() + len("Source:"):], "listed": 0, "functions": [], "lines": []}
                files.append(entry)
                waiting = []
            continue
        if entry is None:
            continue
        entry["listed"] += 1
        for name, called in waiting:
            entry["functions"].append({"demangled_name": name, "start_line": number, "end_line": number,
                                       "execution_count": called})
        waiting = []
        if times != "-":
            entry["lines"].append({"line_number": number, "count": int(times) if times.isdigit() else 0})
    return {"files": files}


MAX_STARTED = 200000  # the different starts of one render's compilers of one kind that are kept
MAX_TRIED = 8  # the directories in which one count file is read
MAX_NOTES = 64 << 20  # bytes of a wrappers' note that are read


def _started(directory, kind):
    """Where the wrappers of the compilers of ``kind`` were started during the render (their notes in
    ``directory``): [(the directory, the directory of what it was asked to write, that output's
    name without its ending or "" where none was named, whether it was given something to
    compile)], each once, as real paths; None where no such wrapper ran, and False where the
    note cannot be trusted to hold them all: it is no regular file, larger than MAX_NOTES, or
    names more than MAX_STARTED starts. The note lies where the render writes, so it is opened
    as what it is and read up to a bound."""
    try:
        handle = os.open(Path(directory) / "data" / (RAN + kind), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError:
        return False
    found, seen, rest = {}, set(), b""
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode) or os.fstat(handle).st_size > MAX_NOTES:
            return False
        while True:
            part = os.read(handle, 1 << 20)
            lines = (rest + part).split(b"\n")
            rest = lines.pop() if part else b""
            for line in lines:
                if line in seen:
                    continue
                seen.add(line)
                base, out, compiled = (*os.fsdecode(line).split("\t"), "", "")[:3]
                if os.path.isabs(base):
                    # (Asked to write nothing by name, a compiler writes where it was started.)
                    base = os.path.realpath(base)
                    place = os.path.realpath(os.path.join(base, out)) if out else None
                    found[(base, os.path.dirname(place) if place else base,
                           os.path.splitext(os.path.basename(place))[0] if place else "", bool(compiled))] = None
                if len(found) > MAX_STARTED:
                    return False
            if not part:
                return list(found)
    except OSError:
        return False
    finally:
        os.close(handle)


def _counts(tree, gcov, deadline=None, kind="gnu", started=None):
    """What the count files a render left below ``tree`` say: ({file of the tree: {(function, first
    line): times it ran}}, {file: {line: times it ran}}, {file: {(function, first line): its last
    line}}, whether there was any count, the files of the tree nothing can be said of, or None
    where that is every file). ``gcov``: the reader of the compilers of ``kind``. ``deadline``: the
    batch's time, which every reading is held to (``_read``). ``started``: see ``_answers``."""
    found, lines, ends, any_, silent, whole = {}, {}, {}, False, set(), True
    for number, data in enumerate(sorted(Path(tree).rglob("*.gcda"))):
        answers = _answers(gcov, data, deadline, kind, started, tree) if number < MAX_DATA_FILES else None
        if answers is None:  # counts that were not read: a function they count would be named as one that never ran
            whole = False
            continue
        any_ = True
        for read in answers:
            _add(found, lines, ends, read, tree)
    # An object that was compiled and left no counts: its program did not run in this render, or it ended
    # without writing them (a signal, a closed pipe, _exit). Nothing here tells which.
    for number, notes in enumerate(sorted(Path(tree).rglob("*.gcno"))):
        if notes.with_suffix(".gcda").exists():
            continue
        answers = _answers(gcov, notes, deadline, kind, started, tree) if number < MAX_DATA_FILES else None
        if answers is None:
            whole = False
            continue
        for read in answers:
            silent.update(name for name, _ in _named(read, tree))
    return found, lines, ends, any_, silent if whole else None


def _named(read, tree):
    """(file of the tree, the reader's entry for it) of one of a reader's answers."""
    base = read.get("current_working_directory") or ""
    for entry in read.get("files") or ():
        path = os.path.realpath(os.path.join(base, str(entry.get("file") or "")))
        if path.startswith(str(tree) + os.sep):
            yield path[len(str(tree)) + 1:], entry


MAX_LINE = 1 << 22  # the largest line number that is believed of a count: no source has more lines


def _add(found, lines, ends, read, tree):
    """Add one of a reader's answers to the counts of the functions (``found``), of the lines
    (``lines``) and to where the functions end (``ends``).

    A reader lists a line once for each function that holds it: the instances of one template
    stand at the same lines, and each has counts of its own. The line ran as often as all of
    them together; the last one listed says nothing of the others."""
    for name, entry in _named(read, tree):
        counts, ran = found.setdefault(name, {}), lines.setdefault(name, {})
        own = {}
        for line in entry.get("lines") or ():
            number = int(line.get("line_number") or 0)
            if 0 < number <= MAX_LINE:
                own[number] = own.get(number, 0) + int(line.get("count") or 0)
        for number, times in own.items():
            ran[number] = ran.get(number, 0) + times
        # (The counts of the lines up to each, in the order of the lines: what the lines of a function ran
        # together is one difference, however far the reader says the function reaches.)
        numbers, sums = sorted(own), [0]
        for number in numbers:
            sums.append(sums[-1] + own[number])
        for function in entry.get("functions") or ():
            first, last = int(function.get("start_line") or 0), int(function.get("end_line") or 0)
            if not 0 < first <= MAX_LINE:
                continue
            last = min(max(first, last), MAX_LINE)
            key = (str(function.get("demangled_name") or function.get("name")), first)
            # A function ran where it was entered, or where one of its lines ran: a function the compiler put
            # into its callers is never entered, and its lines are counted there.
            counts[key] = counts.get(key, 0) + int(function.get("execution_count") or 0) + (
                sums[bisect.bisect_right(numbers, last)] - sums[bisect.bisect_left(numbers, first)])
            ends[name, key] = max(last, ends.get((name, key), 0))


def _runs(numbers):
    """Line numbers as runs of consecutive ones: [[first, last], ...], in order."""
    found = []
    for number in sorted(set(numbers)):
        if found and number == found[-1][1] + 1:
            found[-1][1] = number
        else:
            found.append([number, number])
    return found


_ENDS = re.compile(r"\r\n|\n|\r")


def numbered(data):
    """The lines of a source's bytes as text, numbered as a compiler numbers them: a line ends at a
    new line, at a carriage return with one behind it, and at a carriage return alone (GNU's
    compiler and clang count all three); a form feed ends none. The last line needs no end."""
    lines = _ENDS.split(data.decode("utf-8", "replace"))
    return lines[:-1] if lines[-1] == "" else lines


def _length(path):
    """How many lines the file at ``path`` has, as a compiler counts them (``numbered``); None where
    it cannot be read as a file of a size a source has."""
    try:
        # (The tree is the render's to write: what stands at a source's path is opened without waiting for it.)
        handle = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode) or os.fstat(handle).st_size > MAX_SOURCE:
            return None
        with os.fdopen(os.dup(handle), "rb") as source:
            data = source.read(MAX_SOURCE + 1)
    except OSError:
        return None
    finally:
        os.close(handle)
    return len(numbered(data)) if len(data) <= MAX_SOURCE else None


MAX_SOURCE = 64 << 20  # bytes of a file whose lines are spoken of


def _spoken(never, ran, whole=(), length=None):
    """What is kept of one file's lines: {"never": the lines whose code never ran, "ran": those whose
    code ran (each as runs of consecutive numbers), "whole": the extents of functions that never ran,
    where more than their first line is known}; None where nothing is known of any line. A line
    that ran is in no other list, whatever said it never did, and an extent that holds one is
    dropped: where two sources disagree, the line ran. ``length``: the lines the file has; no
    line beyond it is kept and no extent reaches beyond it, whatever the counts say (they are
    read from files the project's build wrote)."""
    most = MAX_LINE if length is None else length
    ran = {number for number in ran if 0 < number <= most}
    never = {number for number in never if 0 < number <= most} - ran
    order = sorted(ran)  # (a file of many functions and many lines: each extent is looked up, not walked)
    extents = sorted({(first, min(last, most)) for first, last in whole
                      if 0 < first < min(last, most) and bisect.bisect_left(order, first) == bisect.bisect_right(order, last)})
    if not never and not ran and not extents:
        return None
    return {"never": _runs(never), "ran": _runs(ran), "whole": [list(extent) for extent in extents]}


def _noted(path):
    """The text of one file of notes that a render left, or None where it is no regular file of at
    most MAX_NOTES bytes. The notes lie where the render writes: what stands at a note's name is
    opened as what it is (no link is followed, nothing is waited for) and read up to that bound."""
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode) or os.fstat(handle).st_size > MAX_NOTES:
            return None
        parts = []
        while sum(map(len, parts)) <= MAX_NOTES:
            part = os.read(handle, 1 << 20)
            if not part:
                return b"".join(parts).decode("utf-8", "surrogateescape")
            parts.append(part)
        return None
    except OSError:
        return None
    finally:
        os.close(handle)


def _number(text):
    """Whether a note's word is a line's number: decimal digits, and no more than a number of lines has."""
    return text.isascii() and text.isdecimal() and len(text) <= 9


def _called(directory):
    """{absolute file: {(function, first line)}} from the notes the render's Python processes left;
    {} where one of the notes cannot be read as a note (``_noted``): a function that process ran
    would be named as one that never did, so nothing is said of Python."""
    found = {}
    for notes in sorted((Path(directory) / "data").glob("python-*.txt")):
        text = _noted(notes)
        if text is None:
            return {}
        for line in text.splitlines():
            name, _, rest = line.partition("\t")
            function, _, first = rest.partition("\t")
            if _number(first):
                found.setdefault(os.path.realpath(name), set()).add((function, int(first)))
    return found


def _defined(path, bodies=False):
    """[(name, the line of its def, the lines its code can begin at)] of a Python file's functions. With
    ``bodies`` each has two more: the last line of the function, and the lines that count in it where it
    never ran (``_statements``)."""
    try:
        parsed = ast.parse(Path(path).read_bytes())
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):  # (a file too deep to parse: nothing of it)
        return None
    found = []
    for node in ast.walk(parsed):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            entry = (node.name, node.lineno, {node.lineno, *(mark.lineno for mark in node.decorator_list)})
            found.append(entry + (node.end_lineno, _statements(node)) if bodies else entry)
    return found


def _statements(function):
    """The first lines of the statements in a function, those of what is defined in it among them. A docstring
    is no statement here: it is no code, and no interpreter counts its line."""
    documents = {id(node.body[0]) for node in ast.walk(function)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                 and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)
                 and isinstance(node.body[0].value.value, str)}
    return {min([node.lineno, *(mark.lineno for mark in getattr(node, "decorator_list", ()))])
            for node in ast.walk(function)
            if isinstance(node, ast.stmt) and node is not function and id(node) not in documents}


def _notes(directory, kind):
    """(the process, the lines of its notes or None where they could not be read) of the notes of one kind
    (``python``: functions, ``pylines``: lines) that the render's Python processes left."""
    for notes in sorted((Path(directory) / "data").glob(kind + "-*.txt")):
        text = _noted(notes)
        # A file whose last note has no end was cut: what is left of that note may read as another line's.
        yield notes.stem.partition("-")[2], None if text is None or text[-1:] not in ("", "\n") else text.split("\n")[:-1]


def _python_lines(directory):
    """{absolute file: {"never": lines, "ran": lines}} from the line notes the render's Python processes left,
    for the files whose line notes are whole.

    A line counts where the code it is of started in some process (a C note names the lines of that code);
    it ran where a process noted it (an L note), and never ran where none did. That is so for a file only
    where every process that ran code of it noted lines: one on an interpreter older than 3.12 notes
    functions alone, and a line it ran must not be named. So a file is answered for where each process
    left as many C notes for it as function notes (the start-up file writes the two together: a process
    that wrote one of them alone, or functions in the old way, is found by that), and no file is where
    notes could not be read or hold a line that is no note: the note that was lost may be of a line that ran.
    """
    real, functions, starts, counted, ran = {}, {}, {}, {}, {}

    def path(name):
        if name not in real:
            real[name] = os.path.realpath(name)
        return real[name]

    for process, lines in _notes(directory, "python"):
        if lines is None:
            return {}
        for line in lines:
            fields = line.split("\t")
            if len(fields) == 3 and _number(fields[2]):  # as _called reads them
                key = (process, path(fields[0]))
                functions[key] = functions.get(key, 0) + 1
    for process, lines in _notes(directory, "pylines"):
        if lines is None:
            return {}
        for line in lines:
            fields = line.split("\t")
            numbers = fields[2].split(",") if len(fields) == 3 and fields[2] else []
            if len(fields) != 3 or not all(_number(number) for number in numbers) or (
                    fields[0] != "C" and (fields[0] != "L" or len(numbers) != 1)):
                return {}
            if fields[0] == "C":
                key = (process, path(fields[1]))
                starts[key] = starts.get(key, 0) + 1
                counted.setdefault(key[1], set()).update(map(int, numbers))
            else:
                ran.setdefault(path(fields[1]), set()).add(int(numbers[0]))
    cut = {key[1] for key in set(functions) | set(starts) if functions.get(key) != starts.get(key)}
    return {name: {"never": lines - ran.get(name, set()), "ran": ran.get(name, set())}
            for name, lines in counted.items() if name not in cut}


def _python_file(tree, name, called, lines):
    """What the render showed of the lines of one Python file of the tree (``called``: ``_called``'s answer,
    ``lines``: ``_python_lines``'s), or None where nothing is known of the file::

        {"never": {12, 13, 22, 23}, "ran": {1, 3, 10, 11, 20}, "whole": [(20, 31)]}

    ``whole``: the first and the last line of each function that never ran (the first is its first
    decorator's where it has one), a function defined in one of them not again. ``never``: the lines that
    count and never ran: those of code that started which no process ran, and the statements of the
    functions that never ran. ``ran``: the lines that ran; a line is in one of the two at most (the def of
    a function in one line ran, whether or not the function did). Both are empty where the file's line
    notes are not whole (``_python_lines``): the functions are known then and no line is.
    """
    path = str(Path(tree) / name)
    defined, ran = _defined(path, bodies=True), called.get(path)
    if defined is None or ran is None:
        return None
    unrun = sorted(((min(begins), last, body) for function, _, begins, last, body in defined
                    if not any((function, at) in ran for at in begins)), key=lambda item: (item[0], -item[1]))
    whole = []
    for first, last, _ in unrun:
        if not whole or first > whole[-1][1]:  # not inside the one before it
            whole.append((first, last))
    known = lines.get(path)
    if known is None:
        return {"never": set(), "ran": set(), "whole": whole}
    return {"never": known["never"].union(*(body for _, _, body in unrun)) - known["ran"], "ran": set(known["ran"]),
            "whole": whole}


def collect(tree, directory, files, gcov=None, deadline=None, llvm_cov=None, wrapped=(), unwrapped=False):
    """What the render with coverage showed for ``files`` (paths of ``tree``, where it ran)::

        {"unrun": {"src/common.h": [{"name": "ease", "line": 20}]},   # functions that never ran, by file
         "lines": {"src/common.h": {"never": [[20, 22]], "ran": [[3, 9], [14, 16]],   # the lines whose code
                                    "whole": [[20, 23]]}},     # never ran and ran, and the extents of functions
                                                               # that never ran (``_spoken``), by file
         "languages": {"c": True, "python": True, "node": False},   # whether that render left counts of each kind
         "nothing_for": ["tools/x.rs"],              # files this says nothing about (see the module's text)
         "silent": ["src/b.c"]}                      # those of them whose counts are missing: they may have run

    A function several programs hold (a header's) ran where any of them ran it, and so a line. Of a
    Python file the lines are known where every process that ran code of it noted lines
    (``_python_lines``); where one did not, only the functions that never ran are told, each whole. Of a
    script that Node ran, what its processes recorded when they ended (product_coverage_node.read). Nothing
    is said of a C file that an object without counts was compiled from, and of no C file where a count
    file could not be read or there were more than ``MAX_DATA_FILES`` (see the module's text). A file is
    in ``lines`` where something is known of its lines: a file all of whose code ran is there too.
    ``gcov`` and ``llvm_cov``: the programs to read GNU's and clang's counts with (those on PATH where
    None; each has to be its compiler's own). Which of the two reads them is what the wrappers noted
    (``_script``): the kind of compiler the render used, GNU's where no wrapper left a note. A render
    that used both kinds says nothing of compiled code: a count file does not say who wrote it, and
    a reader that is given the other's file answers nothing or something wrong. ``deadline``
    (monotonic): when the reading has to end (the batch's time); TimeoutError where the counts were
    not all read by then: half a reading is no hint.

    ``silent`` (only where it names a file): the files of ``nothing_for`` of which nothing is said
    because counts are missing, not because nothing counts them: an object that left no counts, a
    count file that could not be read, compilers of both kinds. Such a file may have run, which
    matters where several renders are one answer (``union``). ``wrapped``: the compilers that were
    to be wrapped where they stand (``absolute``'s answer); ``unwrapped``: whether the recorded
    render started a compiler that could not be. Where the sandbox of a step left one of the
    first as it is (check_sandbox.confine marks that beside its wrapper, where the render cannot
    write), or the second holds, a compiler may have compiled without counts, and a header
    such an object shares would have its functions named: nothing is said of compiled code. Nor
    where a wrapper noted that it compiled something into a place outside the tree: the counts
    of that object lie where none is looked for.
    """
    from . import product_coverage_node
    tree = Path(tree).resolve()
    used = {kind: _started(directory, kind) for kind in OPTIONS}
    used = {kind: started for kind, started in used.items() if started is not None}
    kind = next(iter(used), "gnu")
    reader = {"gnu": gcov, "clang": llvm_cov}[kind] or shutil.which(READERS[kind])
    plain = unwrapped or any(os.path.lexists(str(entry.get("wrapper")) + REFUSED)
                             for entry in wrapped or () if isinstance(entry, dict))
    # An object that was written outside the tree has its counts where none is looked for: a header it
    # shares with an object of the tree would have its functions named, though that object ran them.
    plain = plain or any(compiled and out != str(tree) and not out.startswith(str(tree) + os.sep)
                         for starts in used.values() for _, out, _, compiled in starts or ())
    if len(used) > 1 or plain or used.get("clang") is False:
        counts, spoken, ends, compiled, silent = {}, {}, {}, False, None
    elif not reader:
        counts, spoken, ends, compiled, silent = {}, {}, {}, False, set()
    else:
        counts, spoken, ends, compiled, silent = _counts(tree, reader, deadline, kind, used.get(kind) or None)
    called, noted = _called(directory), _python_lines(directory)
    # (Node's records are read only where a script is asked about: a render's tools write many, of their own scripts.)
    scripts = product_coverage_node.read(tree, directory, files, deadline) if any(name.endswith(NODE) for name in files) else {}
    unrun, lines, nothing, hushed = {}, {}, [], []
    for name in sorted(set(files)):
        missed = told = None
        if name.endswith(C_FAMILY):
            if name in counts and silent is not None and name not in silent:
                missed = [{"name": function, "line": line} for (function, line), times in sorted(
                    counts[name].items(), key=lambda item: (item[0][1], item[0][0])) if not times]
                told = _spoken((number for number, times in spoken.get(name, {}).items() if not times),
                               (number for number, times in spoken.get(name, {}).items() if times),
                               ((line, ends.get((name, (function, line)), line)) for (function, line), times
                                in counts[name].items() if not times), _length(tree / name))
            elif silent is None or name in silent:
                hushed.append(name)
        elif name.endswith(".py"):
            ran = called.get(str(tree / name))
            defined = _defined(tree / name) if ran is not None else None  # (a file no process ran is not parsed)
            if defined is not None and ran is not None:
                missed = [{"name": function, "line": line} for function, line, begins in sorted(
                    defined, key=lambda item: (item[1], item[0])) if not any((function, at) in ran for at in begins)]
                found = _python_file(tree, name, called, noted)
                if found is not None:
                    # What ran inside a function that never did is its head: its decorators, the line of its
                    # def and its defaults, which the code around it ran when it defined the function. They
                    # are told with it: the function never ran, and it is told whole.
                    head = found["ran"] & {number for first, last in found["whole"] for number in range(first, last + 1)}
                    told = _spoken(found["never"] | head, found["ran"] - head, found["whole"], _length(tree / name))
        elif name.endswith(NODE) and name in scripts:
            found = scripts[name]
            missed = found["functions"]
            # A function that never ran begins and ends on lines it may share with code that ran (``export``
            # before it, a call behind its brace): such a line ran, and the function is told without it.
            told = _spoken(found["never"], found["ran"], (
                (next((number for number in range(first, last + 1) if number not in found["ran"]), last),
                 next((number for number in range(last, first - 1, -1) if number not in found["ran"]), first))
                for first, last in found["whole"]))
        if missed is None:
            nothing.append(name)
            continue
        if missed:
            unrun[name] = missed
        if told:
            lines[name] = told
    return {"unrun": unrun, "lines": lines, "nothing_for": nothing, **({"silent": hushed} if hushed else {}),
            "languages": {"c": compiled, "python": bool(called), "node": product_coverage_node.recorded(directory)}}


GAP = 3  # lines nothing is known of (a brace, an empty line, a comment) that one told range may reach across
SHORT = 4  # lines of a range that are told whole; of a longer one the first and the last line are told
WIDTH = 160  # characters told of one line


def ranges(entry):
    """The lines of one file that never ran (``entry``: what ``collect`` keeps of the file's lines), as
    ranges to tell: [[first, last], ...] in order. A range is lines whose code never ran, and the
    whole of a function that never ran, joined across at most GAP lines nothing is known of (the
    brace between two statements, a comment); never across a line that ran, and not across more:
    what stands in a long stretch without counts is declarations and data, which are used without
    ever running."""
    if not isinstance(entry, dict):
        return []
    never = {number for kind in ("never", "whole") for first, last in _pairs(entry.get(kind)) for number in
             range(first, last + 1)}
    return _joined(never, {number for first, last in _pairs(entry.get("ran")) for number in range(first, last + 1)})


def _joined(never, ran, across=None):
    """Lines that never ran as ranges: runs of them, joined across at most GAP lines none of which
    ran. ``across``: the lines a range may reach across where not every line is one (a file that
    changed: only a line that was found again is known not to have run)."""
    found = []
    for first, last in _runs(never - ran):
        between = range(found[-1][1] + 1, first) if found else ()
        if found and len(between) <= GAP and not any(number in ran or across is not None and number not in across
                                                     for number in between):
            found[-1][1] = last
        else:
            found.append([first, last])
    return found


def _pairs(value):
    """The [first, last] pairs of a kept list of runs, whatever else the list holds."""
    return [(pair[0], pair[1]) for pair in value or () if isinstance(pair, (list, tuple)) and len(pair) == 2
            and all(isinstance(number, int) and not isinstance(number, bool) for number in pair)
            and 0 < pair[0] <= pair[1] and pair[1] - pair[0] < MAX_LINES] if isinstance(value, (list, tuple)) else []


MAX_LINES = MAX_LINE  # the lines one run may span: a kept record is the job's own, and still read with care


def share(entry):
    """How much of one file's counted code never ran: {"counted": the lines whose code the counts
    speak of, "never": those of them that never ran}."""
    never = sum(last - first + 1 for first, last in _pairs((entry or {}).get("never")))
    ran = sum(last - first + 1 for first, last in _pairs((entry or {}).get("ran")))
    return {"counted": never + ran, "never": never}


SEED = 8  # characters a line needs, without the space around it, to be where a passage is looked for
PASSAGE = 3  # lines that hold something, in a row and the same, that make a passage
MAX_PLACES = 20  # places in one original file at which one line stands, for a passage to be looked for by it
MAX_STEPS = 4000000  # lines that are compared for one file before the looking is given up


def placed(current, sources):
    """Where the lines that never ran stand in a file as it is now: (the numbers of its lines that
    never ran, those that ran, those that were found again at all), or None where the looking was
    given up. ``current``: the file's lines as they stand. ``sources``: [(the lines of a file of
    the original, the numbers of its lines that never ran, of those that ran)], the original's
    file of the same path and any other the current one may hold passages of.

    The counts are of the original's files, and a number is a place in the original's file: a call's
    own changes move it, a merge of copies replaces a file by one line, and a passage several units
    shared is moved into a file the original does not hold. So a line is found again by its text:
    a passage is PASSAGE or more lines in a row that hold something and are the same, without the
    space around them, in the current file and in a file of the original. A line of the current
    file ran where a line it is matched with ran, in any passage of any source; it never ran where
    every line it is matched with never ran. A passage that several files of the original
    held and that ran in one of them ran. Of a line in no passage nothing is said.

    Every line, and not one of them: a function that one file never entered is kept there by its
    whole extent, its declarations, the further lines of its statements and its comments with it,
    while a file that ran the same function keeps counts of the lines that hold code alone. Where
    the two are one text now (a file made of passages several units shared, two functions of the
    same body in one file), a line without code is matched with a line that never ran and with one
    nothing is known of; told as never run, it would be code that the other file's programs run.

    A passage is looked for from a line of SEED characters or more that stands at MAX_PLACES places
    of the original's file at most (a row of a table of equal rows is no such line: the passage
    around it is found from the line before the table), and once, from the first such line of it.
    The lines that are compared are counted, and beyond MAX_STEPS the answer is None: a hint is
    not worth the time of a job, and half a looking would tell lines without the ones that ran."""
    now = [line.strip() for line in current]
    never, ran, known, unsaid, steps = set(), set(), set(), set(), 0
    for lines, dead, live in sources:
        then = [line.strip() for line in lines]
        where = {}
        for number, line in enumerate(then):
            if len(line) >= SEED:
                where.setdefault(line, []).append(number)
        where = {line: places for line, places in where.items() if len(places) <= MAX_PLACES}
        for here, line in enumerate(now):
            for there in where.get(line, ()):
                first = 0  # how far the passage reaches before this line: to its start, or to an earlier such line
                while here + first > 0 and there + first > 0 and now[here + first - 1] == then[there + first - 1] \
                        and now[here + first - 1] not in where:
                    first -= 1
                steps -= first
                if here + first > 0 and there + first > 0 and now[here + first - 1] == then[there + first - 1]:
                    continue  # the line before is one a passage is looked for by: this passage was found from it
                last = 0
                while here + last + 1 < len(now) and there + last + 1 < len(then) \
                        and now[here + last + 1] == then[there + last + 1]:
                    last += 1
                steps += last + 1
                if steps > MAX_STEPS:
                    return None
                reach = range(first, last + 1)
                if sum(1 for step in reach if now[here + step]) < PASSAGE:
                    continue
                known.update(here + step + 1 for step in reach)
                ran.update(here + step + 1 for step in reach if there + step + 1 in live)
                never.update(here + step + 1 for step in reach if there + step + 1 in dead)
                unsaid.update(here + step + 1 for step in reach if there + step + 1 not in dead and there + step + 1 not in live)
    return never - ran - unsaid, ran, known


def told(current, sources, limit=None):
    """The ranges of a file's lines that never ran, as an author is told them: ([{"lines": [first,
    last], "text": [the lines]} for a range of at most SHORT lines, {"lines": [first, last],
    "first": the first line, "last": the last line} for a longer one], how many more there are).
    The numbers are of the file as it stands (``current``: its lines), and each range carries text
    of its lines, without the space around them and cut at WIDTH characters: a number moves with
    the author's own next change, and the text is found again. ``sources``: [(the lines of a file
    of the original, what ``collect`` kept of that file's lines, or None where it kept nothing of
    them)]; where the one source is the file itself, unchanged, its ranges are told as they are,
    and else by ``placed``. A source nothing is kept of may have run in every line: a passage
    that stands in it too is not told. In a file that changed a range reaches only across lines
    that were found again: a line that is new, or that was changed, may be one that ran.
    ``limit``: the most ranges told; the longest are told, in the order of their lines."""
    if len(sources) == 1 and sources[0][0] == current and sources[0][1] is not None:
        found = ranges(sources[0][1])
    else:
        looked = placed(current, [
            (lines, set(), set(range(1, len(lines) + 1))) if entry is None else
            (lines, {number for first, last in ranges(entry) for number in range(first, last + 1)},
             {number for first, last in _pairs(entry.get("ran")) for number in range(first, last + 1)})
            for lines, entry in sources])
        if looked is None:
            return [], 0
        never, ran, known = looked
        # A range that holds no letter and no digit (a brace that was left of a function that ran) says nothing.
        found = [pair for pair in _joined(never, ran, known)
                 if any(character.isalnum() for number in range(pair[0], pair[1] + 1) for character in current[number - 1])]
    found = [[first, min(last, len(current))] for first, last in found if first <= len(current)]
    more = 0
    if limit is not None and len(found) > limit:
        more = len(found) - limit
        found = sorted(sorted(found, key=lambda pair: (pair[0] - pair[1], pair[0]))[:limit])
    said = []
    for first, last in found:
        text = [current[number - 1].strip()[:WIDTH] for number in range(first, last + 1)]
        said.append({"lines": [first, last], **({"text": text} if len(text) <= SHORT
                                                 else {"first": text[0], "last": text[-1]})})
    return said, more


def _numbers(runs):
    """The line numbers of the runs ``runs`` ([[first, last], ...], as an answer's ``lines`` hold them), as a
    set; what is no run of two whole numbers in order, or reaches further than a source has lines, is left out."""
    return {number for first, last in _pairs(runs) for number in range(first, last + 1)}


def union(answers):
    """What several renders with coverage showed together, as one answer of ``collect``'s shape::

        {"unrun": {file: [{"name", "line"}]}, "lines": {file: {"never": [[first, last]], "ran": [...], "whole": [...]}},
         "languages": {"c": bool, ...}, "nothing_for": [file]}

    ``answers``: ``collect``'s, one of each render (a job counts the original once by each command it
    is held to), ALL ASKED ABOUT THE SAME FILES. One answer comes back as it is, in this form: its
    runs of lines joined and in order, and ``lines`` there also where it had none.

    What ran in any of the renders ran, so the hint of all of them together can only be smaller
    than each one's. An answer SPEAKS of a file where it does not list it under ``nothing_for``; an
    answer that does not speak of a file takes nothing away and adds nothing (its render neither
    compiled nor loaded the file, or left no counts of it: nothing tells which, as in one render).

    - A file no answer speaks of is in ``nothing_for``, and nowhere else; and so is a file that one
      answer lists as ``silent`` (its counts are missing there: an object that left none, a count
      file that could not be read), whatever the others say of it: it may have run in that render.
    - A function is named where EVERY answer that speaks of its file names it, by the same name at
      the same line. One answer that speaks of the file and does not name it is enough to leave it
      out: there it ran, or that render's build did not hold it, and nothing tells which.
    - ``languages`` says of each kind whether any render left counts of it.
    - A file has ``lines`` only where every answer that speaks of it knows its lines. ``ran`` holds
      every line that ran in one of them; ``never`` every line that one of them says never ran and
      none of them says ran. An extent of ``whole`` (a function that never ran) stays where no
      answer that does not list the same extent saw a line of it run.
    - Where one answer speaks of a file by its functions alone (it has no ``lines`` for it) and
      another knows its lines, the file has NO ``lines`` here, and so no line of it is told as one
      that never ran. Of that render it is known which functions were never entered, not which lines
      ran, and a function that was never entered says nothing of lines it shares with another (two
      instances of one template stand at the same lines, and that render may hold one this answer
      never heard of, which ran). The lines could be kept only by a rule that can name a line that
      ran; the functions of the file are still named by the rule above.

    So nothing is named that ran in a render whose answer speaks of its file. What stays is what
    one render has too: a program that left no counts.
    """
    answers = [answer for answer in answers if isinstance(answer, dict)]

    def held(answer, key, kind):
        return answer.get(key) if isinstance(answer.get(key), kind) else kind()
    quiet = [{name for name in held(answer, "nothing_for", list) if isinstance(name, str)} for answer in answers]
    # A file whose counts are missing in one render may have run there (``collect``'s ``silent``): no other
    # render's "never ran" stands against that, so nothing is said of it at all, as in one render.
    hushed = {name for answer in answers for name in held(answer, "silent", list) if isinstance(name, str)}
    named, lined = [held(answer, "unrun", dict) for answer in answers], [held(answer, "lines", dict) for answer in answers]
    unrun, lines, nothing = {}, {}, []
    for name in sorted({name for group in (*quiet, *named, *lined) for name in group if isinstance(name, str)}):
        speaking = [index for index in range(len(answers)) if name not in quiet[index]]
        if not speaking or name in hushed:
            nothing.append(name)
            continue
        told = [{(item["name"], item["line"]) for item in (named[index].get(name) if isinstance(named[index].get(name), list)
                                                           else ())
                 if isinstance(item, dict) and isinstance(item.get("name"), str) and type(item.get("line")) is int}
                for index in speaking]
        shared = set.intersection(*told)
        if shared:
            unrun[name] = [{"name": function, "line": line}
                           for function, line in sorted(shared, key=lambda item: (item[1], item[0]))]
        known = [lined[index].get(name) for index in speaking]
        if not all(isinstance(entry, dict) for entry in known):
            continue  # one render knows the file's functions alone: no line of it is told (see above)
        ran = [_numbers(entry.get("ran")) for entry in known]
        extents = [set(_pairs(entry.get("whole"))) for entry in known]
        everywhere = set().union(*ran)
        lines[name] = {
            "never": _runs(set().union(*(_numbers(entry.get("never")) for entry in known)) - everywhere),
            "ran": _runs(everywhere),
            "whole": [list(extent) for extent in sorted(set().union(*extents))
                      if not any(extent not in extents[other] and ran[other] & set(range(extent[0], extent[1] + 1))
                                 for other in range(len(known)))]}
    languages = {}
    for answer in answers:
        for kind, counted in held(answer, "languages", dict).items():
            languages[kind] = bool(languages.get(kind) or counted)
    return {"unrun": unrun, "lines": lines, "languages": languages, "nothing_for": nothing,
            **({"silent": sorted(hushed)} if hushed else {})}


def measure(root, block, commit, commands=None, compilers=(), seconds=None):
    """Only measure: render the original of the repository ``root`` at ``commit`` once more for each
    of ``commands`` (ids of the normalized product block ``block``; its ``full`` commands where
    None) with its code counting, where this process runs, and answer what ``collect`` answers for
    every file of the commit, with ``commands``: the ids that were counted, and ``left``: {id: why
    it was not} for the others (how its render ended, or that it left no counts). Several commands
    are one answer (``union``): a line ran where it ran for any of them.

    It changes nothing of the repository and compares nothing: each render is one of an export of
    its own, in the sandbox, as a job's counting step makes it (product_runs.product). ``compilers``:
    the compilers a recorded render of the project called by a full path, where a record names
    them. ``seconds``: what all renders may take together (the commands' own limits where None)."""
    from . import product_contract, product_runs
    from .repository import run_git
    names = [command["id"] for command in product_contract.commands(block, "full")] if commands is None else list(commands)
    # The commit's files, asked of Git by the helper that decides its repository (no hook, no program a setting of
    # the repository names, nothing fetched: the repository is the owner's, and only read).
    listed = run_git(Path(root), "ls-tree", "-r", "-z", "--name-only", commit, fetches=False)
    if listed.returncode:
        raise RuntimeError("Git does not list the files of the commit %s: %s"
                           % (commit, listed.stderr.decode("utf-8", "replace").strip()[-300:]))
    files = sorted(name for name in listed.stdout.decode("utf-8", "surrogateescape").split("\0") if name)
    renders = [{"name": "coverage-" + name, "commit": commit, "commands": [name], "coverage": files,
                **({"compilers": list(compilers)} if compilers else {})} for name in names]
    answer = product_runs.product(str(root), block, renders, product_runs.budget(block, names) if seconds is None else seconds)
    found, left = [], {}
    for name in names:
        made = (answer.get("renders") or {}).get("coverage-" + name) or {}
        status = ((made.get("commands") or {}).get(name) or {}).get("status")
        hints = made.get("coverage")
        if isinstance(hints, dict) and any((hints.get("languages") or {}).values()):
            found.append((name, hints))
        else:
            left[name] = str(answer.get("reason") or made.get("reason") or (status if status != "rendered" else None)
                             or made.get("coverage_error") or "no_counts")
    if not found:
        return {"commands": [], "left": left, "unrun": {}, "lines": {}, "languages": {}, "nothing_for": files}
    joined = found[0][1] if len(found) == 1 else union([hints for _, hints in found])
    return {"commands": [name for name, _ in found], "left": left, **joined}


def main(argv=None):
    """``python -m nanolize.product_coverage REPOSITORY --product product.json``: measure and print, for
    each unit, how much of its counted code never runs when the project renders its delivered
    commands (``measure``); nothing is changed, and no job is needed. ``--units``: a JSON file that
    names the units, [{"id", "files"}] (a list, or a mapping that holds it under ``units`` or, as a
    manifest does, under ``capabilities``); without it the files are taken by their top directory."""
    import argparse
    import sys
    from . import product_contract, product_result
    parser = argparse.ArgumentParser(prog="python -m nanolize.product_coverage")
    parser.add_argument("repository")
    parser.add_argument("--product", required=True, help="the product block as JSON, or a manifest that holds it")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--command", action="append", help="a command to count (repeat it); the full commands without")
    parser.add_argument("--units", help="the units as JSON; the top directories without")
    parser.add_argument("--graph", help="a recorded render's graph (a job's product/graph.json), for compilers "
                                        "the build calls by a full path")
    parser.add_argument("--seconds", type=float, help="what all renders may take together")
    parser.add_argument("--output", help="where the whole answer is written as JSON")
    options = parser.parse_args(argv)
    with open(options.product, encoding="utf-8") as source:
        block = json.load(source)
    block = product_contract.normalize(block.get(product_contract.FIELD, block) if isinstance(block, dict) else block)
    wrapped = ()
    if options.graph:
        with open(options.graph, encoding="utf-8") as source:
            wrapped = compilers(json.load(source))
    found = measure(os.path.realpath(options.repository), block, options.commit, options.command, wrapped, options.seconds)
    units = None
    if options.units:
        with open(options.units, encoding="utf-8") as source:
            units = json.load(source)
        if isinstance(units, dict):
            units = units.get("units") or units.get("capabilities")
    if not isinstance(units, list):
        tops = {}
        for name in sorted(set(found["lines"]) | set(found["nothing_for"])):
            tops.setdefault(name.split("/")[0] if "/" in name else "top", []).append(name)
        units = [{"id": top, "files": files} for top, files in tops.items()]
    said = product_result.never_ran(found, units)
    if options.output:
        with open(options.output, "w", encoding="utf-8") as target:
            target.write(json.dumps({**found, "share": said}, indent=1, sort_keys=True) + "\n")
    for name, why in found["left"].items():
        print("not counted: %s (%s)" % (name, why), file=sys.stderr)
    if said is None:
        print("No line was counted.", file=sys.stderr)
        return 1
    print("Counted: " + ", ".join(said["commands"]) + ". spoken: the files the counts say something of; lines: those "
          "of them that hold code a compiler or an interpreter counts; never: the lines whose code never ran.")
    rows = [(name, row["files"], row["spoken"], row["counted"], row["never"]) for name, row in said["units"].items()]
    rows.append(("all", len({name for unit in units for name in unit.get("files") or ()}),
                 sum(1 for entry in found["lines"].values() if share(entry)["counted"]), said["counted"], said["never"]))
    width = max(len(row[0]) for row in rows)
    print("%-*s  %6s  %7s  %8s  %8s  %6s" % (width, "unit", "files", "spoken", "lines", "never", "share"))
    for name, files, spoken, counted, never in rows:
        print("%-*s  %6d  %7d  %8d  %8d  %6s" % (width, name, files, spoken, counted, never,
                                                   "%.1f%%" % (100 * never / counted) if counted else "-"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
