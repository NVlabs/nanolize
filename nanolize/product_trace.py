# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What one render read, wrote and started, from a system-call trace (product mode).

A product job renders the original once under ``strace`` (``wrap``) and reads the log back
(``graph``): the commands the launcher started, in order, each with the files of the tree it
read, wrote, checked for and started, the commands a pipe joins, and for every file the render
wrote the files it was made from. ``need`` is the part of the repository the render used.
``combine`` puts the graphs of a product's several commands together, for the need set and the
units of all of them.

Nothing here runs a render. ``graph`` reads the log, and where the tree still stands at the
top it is given, it also looks at the tree: at its symbolic links (a log tells the file an
open ended at, not the links on the way, and of a check or a start not even that) and at the
first line of a script that was started (the program it names is started with it). The top is
taken by its real path. A log read without its tree gives the paths as they were written. Every
list is sorted, and no process id, time or absolute path of the tree is in the result (``ROOT``
stands for the tree's top inside a recorded argument or environment value), so two renders of
one commit at two places give the same graph.

A step is one command of the launcher with every process below it; commands that a pipe joins
(also a named one of the tree, or one a command opens by a name as ``/dev/fd/63``), or that
write one file through a description the launcher opened for them and a later step reads, are
one step. The launcher is the traced command; where it started exactly one command that itself
started others (``timeout``, ``make`` with one recipe, a wrapper script), that command is the
launcher. What a process without a program of its own did (a thread, a subshell) is its nearest
ancestor's that started one. A step that cannot be run again on its own says why.

What a trace does not see, and what the graph says of it:

- What is written through a description: a file a shell opened for a command (``cmd > file``)
  is that command's, and a shell's own words in the same file or the same pipe
  (``{ echo x; cmd; } > file``) are not seen. A check that replays steps is provisional for
  this reason alone.
- A file read without a call of its own (``io_uring``), a tree seen under another path (a
  mount by the older call or the newer ones, an unmount, another root), a process whose birth
  the log does not show (another process-id namespace): ``graph["unseen"]`` names which of
  these the render did (``io_uring``, ``mount``, ``chroot``, ``orphans``), and what an unborn
  process did is counted as the launcher's own. A traced render is not given io_uring at all:
  the tracer answers the call that sets one up itself, with "no such call" (``wrap``, REFUSED),
  as a kernel without it does, and a program then reads and writes with calls of their own,
  which a trace follows (a runtime asks for one when it starts, whatever its program then does:
  such a render would else never be followed). The log shows each such call as one that failed,
  and ``refused`` says which were answered so: a render that cannot do without one fails
  there, and whoever traced it renders it once more without the refusal (``wrap``'s
  ``refuse``), where a ring that was set up is named as before.
- Work a process did that the render did not start (a compile server, a job handed to a
  scheduler or a container): nothing in a log tells of it.

So a need set can be short without a sign. The job's first candidate, which holds the need set
alone, is rendered and compared on every declared command before anything else: that
comparison, not this module, is what makes a short need set harmless.
"""
from __future__ import annotations

import bisect
import collections
import heapq
import os
import re
import shutil
import subprocess
import tempfile

SCHEMA = 1
ROOT = "@ROOT@"  # the tree's top inside a recorded argv, program or environment value
# One log is read line by line, twice; these bound what a render may leave behind.
MAX_LOG_BYTES = 2 << 30
MAX_LOG_LINES = 12_000_000
STRING_LIMIT = 131072  # the longest argument Linux passes: no recorded argv is cut

# The calls of a trace. A name with "?" is one that some machine or some strace does not have.
CALLS = (
    "execve", "?execveat",
    "?open", "openat", "?openat2", "?creat",
    "chdir", "fchdir",
    "?dup", "?dup2", "dup3", "?pipe", "pipe2",
    "clone", "?clone3", "?fork", "?vfork",
    "?rename", "renameat", "?renameat2", "?unlink", "unlinkat", "?link", "linkat",
    "?stat", "?lstat", "?newfstatat", "?statx", "?access", "faccessat", "?faccessat2",
    "?readlink", "readlinkat",
    "?mkdir", "mkdirat", "?mknod", "mknodat",
    "?io_uring_setup", "?mount", "?chroot", "?pivot_root",
    "?umount", "?umount2", "?open_tree", "?open_tree_attr", "?move_mount", "?fsopen", "?fsconfig", "?fsmount", "?fspick",
    "?mount_setattr",
)
# The calls after which a trace no longer sees everything a render reads, and the word the graph says it with.
# A mount is also what the newer calls make of one (a tree that is opened as a mount of its own, configured,
# made, moved to a path or changed there: a file below it is then named by a path that is not the tree's), and
# what an unmount lays bare.
UNSEEN = {"io_uring_setup": "io_uring", "chroot": "chroot", "pivot_root": "chroot",
          **dict.fromkeys(("mount", "umount", "umount2", "open_tree", "open_tree_attr", "move_mount", "fsopen", "fsconfig",
                           "fsmount", "fspick", "mount_setattr"), "mount")}
# The calls a traced render is refused (``wrap``): the tracer answers each itself with ENOSYS, "no such call".
# Only a call a program can do without, by going on with calls a trace follows, and only one of UNSEEN.
REFUSED = ("io_uring_setup",)
# What a step's ``why`` says of one that read a file outside the tree that an earlier command had written.
OUTSIDE = "A command of this step read a file outside the tree that an earlier command wrote."
_UNLISTED_ENV = ("_", "SHLVL", "OLDPWD")  # what a shell changes by itself from command to command


class TraceError(ValueError):
    """A log that cannot be read as the trace of one render (the sentence says why)."""


def strace_path(env=None):
    """The strace to use: ``NANOLIZE_STRACE`` where it is set, else the one on PATH; None without one."""
    env = os.environ if env is None else env
    named = env.get("NANOLIZE_STRACE")
    if named:
        return named if os.path.isfile(named) and os.access(named, os.X_OK) else None
    return shutil.which("strace", path=env.get("PATH"))


def wrap(argv, log, strace=None, environment=True, refuse=True):
    """``argv`` under the trace, written to ``log``: the command a render is started with.

    The environment of every started program is in the log (it is how a step's own variables
    are known), so the log is private to the job and is not kept after ``graph`` has read it.
    It is also most of a log's size where a render starts very many programs (a login shell's
    environment is 16 KB a program): ``environment=False`` leaves it out, and the graph then
    says of no step which variables it was given (``graph["environment"]`` is false).

    The tracer answers the calls of REFUSED itself, in every process and thread it follows, and
    none of them is made (see the module); ``refuse=False`` lets them through, as a render is
    traced that failed where one was refused (``refused``).
    """
    argv = [str(word) for word in argv]
    if not argv:
        raise ValueError("wrap: the command is empty.")
    return [strace or strace_path() or "strace", "-f", "-y", "--seccomp-bpf", "-q",
            "-s", str(STRING_LIMIT), "-e", "signal=none", *(["-e", "abbrev=!execve,execveat"] if environment else []),
            "-e", "trace=" + ",".join(CALLS),
            *(["-e", "inject=" + ",".join("?" + name for name in REFUSED) + ":error=ENOSYS"] if refuse else []),
            "-o", str(log), "--", *argv]


def refused(log):
    """What the tracer that wrote ``log`` answered itself (``wrap``), as the words of UNSEEN, sorted:
    ["io_uring"] of a render that asked for one and was refused, [] of one that asked for none or
    was traced without the refusal. A log that cannot be read to its end (it is not there, too
    large, cut off: a run that was stopped) says what it shows as far as it is read."""
    found = set()
    try:
        for _, _, text in _calls(log):
            name = text.partition("(")[0]
            failed = _FAILED.search(text) if name in REFUSED else None
            if failed and _INJECTED in failed.group():
                found.add(UNSEEN[name])
    except TraceError:
        pass
    return sorted(found)


_TRACED = set()  # the straces a trial trace worked with in this process


def _usable(strace, shell):
    if not strace:
        return False, "strace is not installed on this machine."
    with tempfile.TemporaryDirectory(prefix="nanolize-trace-") as scratch:
        log = os.path.join(scratch, "trial.log")
        try:
            done = subprocess.run(wrap([shell, "-c", ": > trial.out; exec /bin/cat trial.out"], log, strace),
                                  cwd=scratch, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            return False, "strace could not be started here: %s." % (str(error).strip().splitlines() or ["no answer"])[0]
        said = done.stderr.decode("utf-8", "replace").strip().splitlines()
        if done.returncode != 0:
            return False, "a trial trace failed here: %s." % (said[-1][:200] if said else "exit status %d" % done.returncode)
        try:
            found = graph(log, scratch)
        except (OSError, ValueError) as error:
            return False, "a trial trace could not be read: %s" % error
        if "trial.out" not in found["written"]:
            return False, "a trial trace did not show the file its command wrote."
    return True, ""


def usable(env=None):
    """(True, "") where a render can be traced here: strace is installed, knows the options of
    ``wrap`` and a trial trace shows the file its command wrote. Else (False, why)."""
    strace = strace_path(env)
    if strace in _TRACED:
        return True, ""
    ok, why = _usable(strace, "/bin/sh")
    if ok:  # only a yes is remembered: a trial that failed once (a full disk, a slow machine) is tried again
        _TRACED.add(strace)
    return ok, why


# --- the lines of a log ---------------------------------------------------------------------------

_STR = r'"((?:[^"\\]|\\.)*)"(\.\.\.)?'
_FD = r"(AT_FDCWD|-?\d+)(?:<((?:[^>\\]|\\.)*)>)?"
_RET_FD = r"\s+= (\d+)(?:<(.*)>)?\s*$"
_HEAD = re.compile(r"(\d+)\s+(.*)$")
_UNFINISHED = re.compile(r"^(.*?)\s*<unfinished \.\.\.>\s*$")
_RESUMED = re.compile(r"^<\.\.\. (\w+) resumed>\s?(.*)$")
_EXITED = re.compile(r"^\+\+\+ exited with (\d+) \+\+\+")
_SUPERSEDED = re.compile(r"^\+\+\+ superseded by execve in pid (\d+) \+\+\+")
_BIRTH = re.compile(r"\s= (\d+)\s*$")
_STARTED = re.compile(r"\)\s+= 0\s*$")
# A call that failed or has no result: what stands after its closing bracket at the end of the line. A file's
# name cannot stand there: a line that names one ends with a number or with a descriptor's note. A failure the
# tracer itself answered (``wrap``: the call was not made) is written with a mark after it, and is a failure.
_INJECTED = " (INJECTED)"
_FAILED = re.compile(r"\)\s+= (?:-1 E[A-Z0-9]+ \([^()]*\)(?:%s)?|\?(?: E[A-Z0-9]+ \([^()]*\))?)\s*$" % re.escape(_INJECTED))
_FLAGS = re.compile(r"flags=([A-Z_|0-9a-fx]+)")
_STRING = re.compile(_STR)
_ESCAPE = re.compile(rb"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)", re.S)
_NAMED = {b"n": b"\n", b"t": b"\t", b"r": b"\r", b"f": b"\f", b"v": b"\v", b"a": b"\a", b"b": b"\b", b"e": b"\x1b"}
_PATTERNS = {name: re.compile(pattern) for name, pattern in {
    "openat": rf"openat\({_FD}, {_STR}, ([^,)]+)(?:, [^)]*)?\){_RET_FD}",
    "open": rf"open\({_STR}, ([^,)]+)(?:, [^)]*)?\){_RET_FD}",
    "creat": rf"creat\({_STR}, [^)]*\){_RET_FD}",
    "openat2": rf"openat2\({_FD}, {_STR}, \{{flags=([^,}}]+).*\){_RET_FD}",
    "chdir": rf"chdir\({_STR}\)\s+= 0",
    "fchdir": rf"fchdir\({_FD}\)\s+= 0",
    "rename": rf"rename\({_STR}, {_STR}\)\s+= 0",
    "renameat": rf"renameat2?\({_FD}, {_STR}, {_FD}, {_STR}(?:, [^)]*)?\)\s+= 0",
    "unlink": rf"unlink\({_STR}\)\s+= 0",
    "unlinkat": rf"unlinkat\({_FD}, {_STR}, ([^)]*)\)\s+= 0",
    "link": rf"link\({_STR}, {_STR}\)\s+= 0",
    "linkat": rf"linkat\({_FD}, {_STR}, {_FD}, {_STR}, [^)]*\)\s+= 0",
    "dup": rf"dup\({_FD}\)\s+= (\d+)",
    "dup2": rf"dup[23]\({_FD}, {_FD}(?:, [^)]*)?\)\s+= (\d+)",
    "pipe": rf"pipe2?\(\[{_FD}, {_FD}\](?:, [^)]*)?\)\s+= 0",
    "stat": rf"l?stat\({_STR}, .*\)\s+= 0\s*$",
    "statat": rf"(?:newfstatat|statx|faccessat2?)\({_FD}, {_STR}, .*\)\s+= 0\s*$",
    "access": rf"access\({_STR}, [^)]*\)\s+= 0\s*$",
    "readlink": rf"readlink\({_STR}, .*\)\s+= \d+\s*$",
    "readlinkat": rf"readlinkat\({_FD}, {_STR}, .*\)\s+= \d+\s*$",
    "made": rf"mk(?:dir|nod)\({_STR}, [^)]*\)\s+= 0",
    "madeat": rf"mk(?:dir|nod)at\({_FD}, {_STR}, [^)]*\)\s+= 0",
    "execve": rf"execve\({_STR}, \[",
    "execveat": rf"execveat\({_FD}, {_STR}, \[",
}.items()}
_BIRTHS = ("clone", "clone3", "fork", "vfork")
_LOADER = re.compile(r"ld-(?:linux|musl)[\w.-]*\.so(?:\.\d+)*$|ld\.so(?:\.\d+)*$")  # the dynamic loader by its file name
_LOADER_VALUES = ("--library-path", "--inhibit-rpath", "--audit", "--preload", "--argv0", "--glibc-hwcaps-prepend",
                  "--glibc-hwcaps-mask")  # the loader's options that take a value of their own
_DESCRIPTOR = re.compile(r"(?:/dev/fd/|/proc/(?:self|\d+)/fd/)\d+$")  # a process substitution's name for a pipe
# An interpreter by its file name, and the options after which its words are code or a module's name, no script.
_INTERPRETER = re.compile(r"(?:(?:ba|da|a|z|k)?sh|python[\d.]*|pypy[\d.]*|node(?:js)?|deno|bun|perl[\d.]*|ruby[\d.]*"
                          r"|lua(?:jit)?[\d.]*|php[\d.]*|Rscript|tclsh[\d.]*|julia)$")
_CODE = re.compile(r"-(?:[A-Za-z]*[cemrp]|-eval|-print)$")


def _text(escaped):
    """The string strace wrote between quotes, as a file name of this machine."""
    if "\\" not in escaped:
        return escaped

    def one(match):
        code = match.group(1)
        if code[:1] == b"x":
            return bytes([int(code[1:], 16)])
        if code[:1].isdigit():
            return bytes([int(code, 8) & 255])
        return _NAMED.get(code, code)
    return _ESCAPE.sub(one, escaped.encode("utf-8", "surrogateescape")).decode("utf-8", "surrogateescape")


def _strings(text, start):
    """The strings of an array that begins at ``start`` (after its bracket): (strings, cut, end)."""
    found, cut, at = [], False, start
    while at < len(text):
        if text[at] == "]":
            return found, cut, at + 1
        if text.startswith("...", at):
            cut, at = True, at + 3
            continue
        match = _STRING.match(text, at)
        if not match:
            return found, True, at
        found.append(_text(match.group(1)))
        cut = cut or bool(match.group(2))
        at = match.end()
        if text.startswith(", ", at):
            at += 2
    return found, True, at


def _calls(path):
    """(number of the line, process id, text) for every finished call and every ending of a
    process, a call that another process interrupted put together again."""
    try:
        size = os.path.getsize(path)
    except OSError as error:
        raise TraceError("The trace log cannot be read: %s." % (error.strerror or type(error).__name__)) from None
    if size > MAX_LOG_BYTES:
        raise TraceError("The trace log is larger than %d bytes: the render started or opened too much to be "
                         "followed." % MAX_LOG_BYTES)
    waiting = {}
    with open(path, encoding="utf-8", errors="surrogateescape", newline="\n") as lines:
        for number, line in enumerate(lines):
            if number >= MAX_LOG_LINES:
                raise TraceError("The trace log has more than %d lines: the render started or opened too much to "
                                 "be followed." % MAX_LOG_LINES)
            if not line.endswith("\n"):
                raise TraceError("The trace log's last line is not whole: the trace was cut off.")
            head = _HEAD.match(line)
            if not head:
                continue
            pid, text = int(head.group(1)), head.group(2)
            if text.endswith(">") and text.endswith("<unfinished ...>"):
                waiting[pid] = _UNFINISHED.match(text).group(1)
                continue
            if text.startswith("<... "):
                rest = _RESUMED.match(text)
                if not rest or pid not in waiting:
                    continue
                text = waiting.pop(pid) + rest.group(2)
            elif text.startswith("+++ superseded"):
                other = _SUPERSEDED.match(text)
                if other and int(other.group(1)) in waiting:  # a thread started a program: the process goes on
                    waiting[pid] = waiting.pop(int(other.group(1)))
                continue
            yield number, pid, text


def _births(path):
    """child process id -> [(number of the line where its birth is told, parent, flags), ...]."""
    births = collections.defaultdict(collections.deque)
    for number, pid, text in _calls(path):
        if text.startswith(_BIRTHS):
            child = _BIRTH.search(text)
            if child:
                flags = _FLAGS.search(text)
                births[int(child.group(1))].append((number, pid, flags.group(1) if flags else ""))
    return births


class _Channel:
    """What a standard stream of a process can be: a pipe made during the trace or an open file."""
    __slots__ = ("kind", "path", "mode", "opener", "number", "holders", "held", "handed")

    def __init__(self, kind, path=None, mode=None, opener=None, number=-1):
        self.kind, self.path, self.mode, self.opener, self.number = kind, path, mode, opener, number
        self.holders, self.held = [], set()  # (process, "r" | "w") in the order they took it, and the same as a set
        self.handed = False  # opened by one process for the program another started


class _Process:
    __slots__ = ("number", "pid", "parent", "children", "thread", "cwd", "fds", "execs", "born", "exited",
                 "status", "seen", "node", "orphan")

    def __init__(self, number, pid, parent, born):
        self.number, self.pid, self.parent, self.born = number, pid, parent, born
        self.children, self.thread, self.execs, self.exited, self.status = [], False, [], None, None
        self.cwd, self.fds, self.seen = None, None, {}
        self.node, self.orphan = None, False


class _Reader:
    """Reads a log into processes, their programs and the file events in the order they happened."""

    def __init__(self, log, root, cwd=None, written=None):
        self.log = str(log)
        self.root = os.path.normpath(os.path.realpath(root)) if os.path.exists(root) else os.path.normpath(str(root))
        self.start = os.path.normpath(os.path.join(self.root, cwd)) if cwd else self.root
        self.live, self.processes, self.events = {}, [], []
        # (the files outside the tree that the render wrote: with several logs, those of the earlier ones too)
        self.pipes, self.handed, self.files_written, self.wrote_at = {}, [], set() if written is None else written, {}
        self.first, self.lines, self.env0, self.unseen, self.strays = None, 0, None, set(), 0
        # The tree as it stands after the render, where it is still there: it says which names are symbolic
        # links, which a log tells only of the file an open ended at.
        self.tree = self.root if os.path.isdir(self.root) else None
        self.walked, self.links, self.fifos = {}, {}, set()

    # paths ----------------------------------------------------------------------------------------
    def inside(self, path):
        """The path relative to the tree's top, or None outside it."""
        if path == self.root:
            return "."
        if path.startswith(self.root) and path[len(self.root)] == "/":
            return path[len(self.root) + 1:]
        return None

    @staticmethod
    def noted(note, whole=False):
        """The path of a descriptor's note, or None where the note is not a file. A removed file's note ends
        with " (deleted)"; ``whole``: the file's own name ends so, and the note is the name."""
        if not note or not note.startswith("/"):
            return None
        path = _text(note)
        return path[:-10] if path.endswith(" (deleted)") and not whole else path

    def named(self, process, fd, note, text):
        """The absolute path a call named, from its directory descriptor and its string: as the tree
        leads there now where the tree stands (``settle``), else as it is written."""
        path = _text(text)
        if not path.startswith("/"):
            if fd in (None, "AT_FDCWD"):
                base = self.noted(note)
                if base:
                    process.cwd[0] = base
                base = base or process.cwd[0]
            else:
                base = self.noted(note)
            if not base:
                return None
            path = os.path.join(base, path)
        elif path.startswith("/proc/"):  # the process's own directory by another name
            own = re.match(r"/proc/(?:self|thread-self|%d)/cwd(?=/|$)" % process.pid, path)
            if own and process.cwd[0]:
                path = process.cwd[0] + path[own.end():]
        return self.settle(process, path)

    def settle(self, process, path):
        """A path with its symbolic links followed and ``..`` taken after them, as the tree stands; every
        link of the tree it went through is told. Without the tree: the path as written, made plain."""
        found = self.walk(path)
        for link in found[1]:
            if self.inside(link) not in (None, "."):
                self.event("k", process, link)
        return found[0]

    def walk(self, path):
        """``settle`` without its telling: (the path with its links followed, the links it went through)."""
        if self.tree is None:
            return os.path.normpath(path), ()
        found = self.walked.get(path)
        if found is None:
            real, links, hops = "/", [], 0
            parts = [part for part in path.split("/") if part and part != "."]
            while parts:
                part = parts.pop(0)
                if part == "..":
                    real = os.path.dirname(real)
                    continue
                here = real.rstrip("/") + "/" + part
                if here not in self.links:
                    try:
                        self.links[here] = os.readlink(here)
                    except OSError:
                        self.links[here] = None
                target = self.links[here]
                if target is None or hops >= 40:
                    real = here
                    continue
                hops += 1
                links.append(here)
                if target.startswith("/"):
                    real = "/"
                parts = [one for one in target.split("/") if one and one != "."] + parts
            found = self.walked[path] = (real, tuple(links))
        return found

    # processes ------------------------------------------------------------------------------------
    def process(self, pid, number, births):
        found = self.live.get(pid)
        if found is not None:
            return found
        queue = births.get(pid)
        birth = queue.popleft() if queue else None
        parent = self.live.get(birth[1]) if birth else None
        found = _Process(len(self.processes), pid, parent, number)
        if parent is None:
            # The traced command itself; or a process whose birth the log does not show (one of another
            # process-id namespace): where it stands is known only from the calls that say it.
            found.orphan = self.first is not None
            self.strays += found.orphan
            found.cwd, found.fds = [None if found.orphan else self.start], {}
        else:
            found.orphan = parent.orphan
            flags = birth[2]
            found.thread = "CLONE_THREAD" in flags
            found.cwd = parent.cwd if "CLONE_FS" in flags else [parent.cwd[0]]
            found.fds = parent.fds if "CLONE_FILES" in flags and "CLONE_THREAD" in flags else dict(parent.fds)
            parent.children.append(found)
        self.live[pid] = found
        self.processes.append(found)
        if self.first is None:
            self.first = found
        return found

    # events ---------------------------------------------------------------------------------------
    def event(self, kind, process, path, channel=None):
        """One file event: r read, s started, w written from nothing, u written over what was there,
        a written through a description another process opened, m made by a rename or a link,
        x removed, p checked for, l listed, k named through a symbolic link. A path outside the
        tree is kept only where the render itself wrote it."""
        inside = self.inside(path)
        if kind == "n":  # a rename: kept where either name is of the tree or of what the render wrote
            if inside is None and self.inside(channel) is None and channel not in self.files_written:
                return
            self.files_written.add(path)
            self.wrote_at[path] = self.wrote_at[channel] = len(self.events)
        elif kind in ("w", "u", "a", "m"):
            if inside is None:
                self.files_written.add(path)
            self.wrote_at[path] = len(self.events)
        elif inside is None and path not in self.files_written:
            return
        if kind in ("r", "p"):  # the same read again, with no write of the file between, says nothing new
            before = process.seen.get((kind, path))
            if before is not None and before > self.wrote_at.get(path, -1):
                return
            process.seen[(kind, path)] = len(self.events)
        self.events.append((kind, process, path, channel))

    def channel_of(self, process, fd, note):
        """The channel behind a descriptor of a call, from the process's table and the call's note."""
        known = process.fds.get(fd)
        if note is None:
            return known
        if note.startswith("pipe:["):
            return self.pipes.get(note) or _Channel("other")
        path = self.noted(note)
        if path is None:
            return _Channel("other")
        if known is not None and known.path == path:
            return known
        same = [c for c in process.fds.values() if c is not None and c.path == path]
        if same:
            return max(same, key=lambda c: c.number)
        return _Channel("null" if path == "/dev/null" else "other", path)  # what the launcher was given

    def file_channel(self, path, mode, opener):
        if path == "/dev/null":
            return _Channel("null", path, mode, opener, len(self.events))
        if path.startswith(("/dev/", "/proc/", "/sys/")):
            return _Channel("other", path, mode, opener, len(self.events))
        return _Channel("file", path, mode, opener, len(self.events))

    def hold(self, process, fd, channel):
        if fd in (0, 1, 2) and channel is not None and channel.kind in ("pipe", "file"):
            self.holder(process, "r" if fd == 0 else "w", channel)

    @staticmethod
    def holder(process, role, channel):
        if (process, role) not in channel.held:
            channel.held.add((process, role))
            channel.holders.append((process, role))

    def opened(self, process, named, flags, fd, note):
        writes = "O_WRONLY" in flags or "O_RDWR" in flags
        if note and note.startswith("pipe:["):  # a pipe opened by a name (/dev/fd/N): its reader or writer
            channel = self.pipes.get(note)
            if channel is not None:
                self.holder(process, "w" if writes else "r", channel)
            process.fds[fd] = channel or _Channel("other")
            return
        real = self.noted(note, bool(named and named.endswith(" (deleted)"))) or named
        if real is None or "O_TMPFILE" in flags:
            return
        inside = self.inside(real)
        if real in self.fifos:  # a named pipe the render made: no file. In the tree it joins its ends
            if inside is not None:
                channel = self.pipes.setdefault("fifo:" + real, _Channel("pipe", real, opener=process,
                                                                         number=len(self.events)))
                self.holder(process, "w" if writes else "r", channel)
                process.fds[fd] = channel
                self.hold(process, fd, channel)
            else:
                process.fds[fd] = None
            return
        if named and named != real and self.inside(named) not in (None, "."):
            self.event("k", process, named)  # named through a symbolic link
        if "O_DIRECTORY" in flags:
            if inside is not None:
                self.event("l", process, real)
            process.fds[fd] = None
            return
        if "O_PATH" in flags:
            self.event("p", process, real)
            process.fds[fd] = None
            return
        fresh = "O_TRUNC" in flags or ("O_CREAT" in flags and "O_EXCL" in flags)
        mode = ("truncate" if fresh else "append" if "O_APPEND" in flags else "update") if writes else "read"
        channel = self.file_channel(real, mode, process)
        process.fds[fd] = channel
        if channel.kind == "file":
            self.event(("w" if fresh else "u") if writes else "r", process, real, channel)
        self.hold(process, fd, channel)

    def started(self, process, number, program, text, at):
        argv, cut, at = _strings(text, at)
        env = None
        if text.startswith(", [", at):
            pairs, env_cut, at = _strings(text, at + 3)
            env = dict(pair.split("=", 1) for pair in pairs if "=" in pair)
            cut = cut or env_cut
        if not _STARTED.search(text, at):
            return
        if env is not None:  # only the differences from the launcher's are kept: a render can start very many
            if self.env0 is None and process is self.first and not process.execs:
                self.env0, env = env, {"set": {}, "unset": []}
            elif self.env0 is None:
                env = None
            else:
                first = self.env0
                env = {"set": {key: value for key, value in sorted(env.items())
                               if first.get(key) != value and key not in _UNLISTED_ENV},
                       "unset": sorted(key for key in first if key not in env and key not in _UNLISTED_ENV)}
        std = tuple(process.fds.get(fd) for fd in (0, 1, 2))
        process.execs.append({"at": len(self.events), "line": number, "program": program, "argv": argv,
                              "env": env, "cut": cut, "cwd": process.cwd[0], "std": std})
        if program and _LOADER.search(os.path.basename(program)):
            # The dynamic loader, started by name with a program as its argument: that program is what runs.
            words = iter(argv[1:])
            for word in words:
                if word in _LOADER_VALUES:
                    next(words, None)
                elif not word.startswith("--"):
                    program = self.settle(process, os.path.join(process.cwd[0] or self.root, word))
                    break
        for _ in range(4):  # the program, and where it is a script of the tree the program its first line names
            if not program or self.inside(program) in (None, "."):
                break
            self.event("s", process, program)
            try:
                with open(program, "rb") as script:
                    line = script.read(256) if self.tree else b""
            except OSError:
                break
            words = line[2:].split(b"\n", 1)[0].split() if line.startswith(b"#!") else []
            if not words:
                break
            program = self.settle(process, os.path.join(process.cwd[0] or self.root, os.fsdecode(words[0])))
        for fd, channel in enumerate(std):
            self.hold(process, fd, channel)
            if channel is not None and channel.kind == "file":
                if channel.opener is not None and channel.opener is not process and not channel.handed:
                    channel.handed = True
                    self.handed.append(channel)
                self.event("r" if fd == 0 else "a" if channel.mode == "truncate" else "u", process, channel.path)

    def read(self):
        births = _births(self.log)
        patterns = _PATTERNS
        for number, pid, text in _calls(self.log):
            self.lines = number + 1
            if text.startswith("+++"):
                gone = self.live.pop(pid, None)
                if gone is not None:
                    gone.exited = number
                    ended = _EXITED.match(text)
                    gone.status = int(ended.group(1)) if ended else None  # None: a signal ended it
                continue
            process = self.process(pid, number, births)
            name = text.partition("(")[0]
            if name in _BIRTHS:
                child = _BIRTH.search(text)
                if child and int(child.group(1)) not in self.live:
                    queue = births.get(int(child.group(1)))
                    if queue and queue[0][0] == number:
                        self.process(int(child.group(1)), number, births)
                continue
            if text.endswith((")", "?")) and _FAILED.search(text):
                continue
            if name == "openat" or name == "openat2":
                m = patterns[name].match(text)
                if m:
                    self.opened(process, self.named(process, m.group(1), m.group(2), m.group(3)), m.group(5),
                                int(m.group(6)), m.group(7))
            elif name == "open":
                m = patterns[name].match(text)
                if m:
                    self.opened(process, self.named(process, None, None, m.group(1)), m.group(3), int(m.group(4)),
                                m.group(5))
            elif name == "creat":
                m = patterns[name].match(text)
                if m:
                    self.opened(process, self.named(process, None, None, m.group(1)), "O_WRONLY|O_CREAT|O_TRUNC",
                                int(m.group(3)), m.group(4))
            elif name in ("stat", "lstat", "access", "readlink"):
                m = patterns["stat" if name.endswith("stat") else name].match(text)
                if m and m.group(1):
                    self.probe(process, self.named(process, None, None, m.group(1)), "st_mode=S_IFDIR" in text)
            elif name in ("newfstatat", "statx", "faccessat", "faccessat2", "readlinkat"):
                m = patterns["readlinkat" if name == "readlinkat" else "statat"].match(text)
                if m and m.group(3):
                    self.probe(process, self.named(process, m.group(1), m.group(2), m.group(3)),
                               "st_mode=S_IFDIR" in text)
            elif name in ("mkdir", "mkdirat", "mknod", "mknodat"):
                m = patterns["made" if name in ("mkdir", "mknod") else "madeat"].match(text)
                if m:
                    made = self.named(process, None, None, m.group(1)) if name in ("mkdir", "mknod") else \
                        self.named(process, m.group(1), m.group(2), m.group(3))
                    if made and name.startswith("mkdir"):
                        self.event("c", process, made)
                    elif made and "S_IFIFO" in text:
                        self.fifos.add(made)
            elif name in UNSEEN:  # (a call that failed did not come this far)
                self.unseen.add(UNSEEN[name])
            elif name == "execve":
                m = patterns[name].match(text)
                if m:
                    self.started(process, number, self.named(process, None, None, m.group(1)), text, m.end())
            elif name == "execveat":
                m = patterns[name].match(text)
                if m:
                    program = self.named(process, m.group(1), m.group(2), m.group(3)) if m.group(3) \
                        else self.noted(m.group(2))
                    self.started(process, number, program, text, m.end())
            elif name == "chdir":
                m = patterns[name].match(text)
                if m:
                    process.cwd[0] = self.named(process, None, None, m.group(1)) or process.cwd[0]
                    if process.cwd[0]:
                        self.event("d", process, process.cwd[0])
            elif name == "fchdir":
                m = patterns[name].match(text)
                if m and self.noted(m.group(2)):
                    process.cwd[0] = self.noted(m.group(2))
                    self.event("d", process, process.cwd[0])
            elif name in ("dup", "dup2", "dup3"):
                m = patterns["dup" if name == "dup" else "dup2"].match(text)
                if m:
                    target = int(m.group(m.lastindex))
                    channel = self.channel_of(process, int(m.group(1)), m.group(2))
                    process.fds[target] = channel
                    self.hold(process, target, channel)
            elif name in ("pipe", "pipe2"):
                m = patterns["pipe"].match(text)
                if m and m.group(2):
                    channel = self.pipes[m.group(2)] = _Channel("pipe", opener=process, number=len(self.events))
                    process.fds[int(m.group(1))] = process.fds[int(m.group(3))] = channel
            elif name in ("rename", "renameat", "renameat2", "link", "linkat"):
                m = patterns[name[:-1] if name.endswith("2") else name].match(text)
                if m:
                    two = [self.named(process, None, None, m.group(1)), self.named(process, None, None, m.group(3))] \
                        if name in ("rename", "link") else \
                        [self.named(process, m.group(1), m.group(2), m.group(3)),
                         self.named(process, m.group(5), m.group(6), m.group(7))]
                    if all(two) and name.startswith("rename"):
                        self.event("n", process, two[1], two[0])  # moved: the new name, and the old one
                    elif all(two):
                        self.event("r", process, two[0])
                        self.event("m", process, two[1])
            elif name in ("unlink", "unlinkat"):
                m = patterns[name].match(text)
                if m and not (name == "unlinkat" and "AT_REMOVEDIR" in m.group(5)):
                    gone = self.named(process, None, None, m.group(1)) if name == "unlink" else \
                        self.named(process, m.group(1), m.group(2), m.group(3))
                    if gone:
                        self.event("x", process, gone)
        if self.first is None or not self.first.execs:
            raise TraceError("The trace log shows no started command: it is not the trace of a render.")
        if self.first.exited is None:
            raise TraceError("The trace log ends before the traced command does: the trace was cut off.")
        return self

    def probe(self, process, path, directory=False):
        """A successful check for a path: a file that was looked for, or a directory that was used."""
        if path is not None and self.inside(path) not in (None, "."):
            directory = directory or bool(self.tree and os.path.isdir(path))
            self.event("d" if directory else "p", process, path)


# --- from processes to steps ----------------------------------------------------------------------

class _Node:
    """A process that started a program, with the threads and the children that started none."""
    __slots__ = ("process", "parent", "top", "step", "original", "inputs", "up", "writes", "probed", "lists",
                 "links", "started", "moved", "over", "part")

    def __init__(self, process):
        self.process, self.parent, self.top, self.step, self.part = process, None, None, None, None
        self.original, self.inputs, self.up, self.moved, self.over = set(), set(), set(), set(), set()
        self.writes, self.probed, self.lists, self.links, self.started = set(), set(), set(), set(), set()


def _script(reader, node):
    """The script of the tree that a process was started for: the first argument of an interpreter
    that names a file of the tree as it was before the render, where the process itself read that
    file. None after an option that takes code or a module's name, and for any other program."""
    for run in node.process.execs:
        names = (os.path.basename(run["program"] or ""), os.path.basename((run["argv"] or [""])[0]))
        if run["cut"] or not any(_INTERPRETER.match(name) for name in names):
            continue
        for word in run["argv"][1:]:
            if _CODE.match(word):
                break
            rel = reader.inside(reader.walk(os.path.join(run["cwd"] or reader.root, word))[0])
            if rel is not None and rel in node.original:
                return rel
    return None


def _token(root, text):
    """A recorded word with the tree's top replaced by ``ROOT``."""
    if root not in text:
        return text
    return re.sub(re.escape(root) + r"(?=/|$|[\s:;,='\"])", lambda _: ROOT, text)


def _union(sets):
    found = set()
    for one in sets:
        found |= one
    return found


def graph(log, root, cwd=None):
    """The dependency graph of one traced render (see the module's text for what a step is).

    ``log`` is one log, or the logs of several traced commands that ran one after the other in the
    same tree (the build steps of a product, then its render command): they are read as one render.
    The steps are numbered through the logs in their order and say which log they are of; a file
    a build step made and the command started or read ties what the build read to it, as within
    one log. Process numbers may repeat between the logs. ``root`` is the tree's top as the render
    saw it; ``cwd`` the launchers' working directory below it where that is not the top. The result::

        {"schema": 1,
         "launcher": {"commands": [[argv], ...], "cwd", "reads", "writes", "probed", "started", "lists", "links"},
         "launchers": [{"log": 0, ...the same keys...}],    # log by log; "launcher" is all of them taken together
         "steps": [{"id": 0, "log": 0, "commands": [[argv], ...], "cwd": "." | "sub" | None,
                    "reads": [...],     # files as they were before this step: the tree's own and other steps'
                    "writes": [...],    # files it wrote that are there when the render ends
                    "after": [ids],     # the steps that wrote what it read
                    "started": [...], "probed": [...], "lists": [...], "links": [...],
                    "parts": [{"run": 0,           # who read what: a command of the step (an index of "runs"),
                               "programs": [...],  # a process below it that started a file of the tree (these),
                               "script": "..." | None,   # or an interpreter that was given a script of the tree
                               "reads": [...],     # the tree's own files its processes read or checked for
                               "lists": [...],     # the directories they listed
                               "starts": [...],    # the programs and scripts of the parts below it
                               "made": [...]}],    # the written files that come from what its processes did
                    "runs": [{"argv", "program", "cwd", "env": {"set": {}, "unset": []},
                              "stdin", "stdout", "stderr",    # None (the launcher's own) or an index of channels
                              "after": [indexes of runs that had ended when this one began],
                              "exit": the status the command ended with, None where a signal ended it}],
                    "channels": [{"kind": "pipe"} | {"kind": "file", "path", "mode"} | {"kind": "null"}
                                 | {"kind": "outside"}],
                    "replayable": True | False, "why": "..."}],
         "read": [...],       # files that were read or started as they were before the render (the launcher's
                              # included): the tree's own, and any that work no trace saw had put there
         "probed": [...],     # such files that were only checked for (stat, access)
         "written": [...], "removed": [...],
         "lists": [...],      # the directories that were listed
         "links": [...],      # the symbolic links of the tree a used path went through
         "dirs": [...],       # the directories of the tree itself (not made by the render) that the render
                              # entered, checked for, listed or wrote a file into
         "made": {path: {"step": id | None, "inputs": [...]}},   # what each written file was made from
         "renamed": {path: old},     # for a file that came to its name by a rename: the name it had
         "readers": {path: [...]},   # for a file that was read as it was before the render: the programs, by
                                     # their file names, whose processes read it
         "processes": n, "environment": True | False,
         "orphans": n,        # processes whose birth the log does not show
         "unseen": [...]}     # what the render did that a trace does not follow (see the module's text)

    ``made`` names, for a file the render wrote, the step that wrote it last (None: the launcher
    itself) and the files its writer read: the tree's own and other written files, each of which
    has its own entry (``sources`` follows them down). A file that was renamed or removed keeps
    its entry; ``renamed`` names the file it was renamed from, also where it was renamed on and
    its entry no longer names that. Raises ``TraceError`` for a log that is too large or shows no command.
    """
    logs = [log] if isinstance(log, (str, os.PathLike)) else list(log)
    if not logs:
        raise TraceError("No trace log was given: there is nothing to read a graph from.")
    readers, written = [], set()
    for path in logs:  # in the order the commands ran; what one wrote outside the tree, a later one may read
        readers.append(_Reader(path, root, cwd, written).read())
    inside, root = readers[0].inside, readers[0].root
    # 1. Nodes: every process that started a program. A process that started none, and a child
    # born before its parent started one (a subshell's commands), belong to the program above.
    # A process whose birth the log does not show (and what it started) is no command of anything: what it
    # did is the launcher's own, so that a change of what it read asks for a whole render.
    for reader in readers:
        nodes = reader.nodes = {process: _Node(process) for process in reader.processes
                                if process.execs and not process.orphan}
        first = reader.first_node = nodes[reader.first]

        def above(process, line, nodes=nodes, first=first):
            while process is not None and not process.orphan:
                if process.execs and process.execs[0]["line"] < line:
                    return nodes[process]
                line, process = process.born, process.parent
            return first
        for process in reader.processes:
            process.node = nodes[process] if process in nodes else above(process.parent, process.born)
        below = reader.below = collections.defaultdict(list)
        for node in nodes.values():
            if node is not first:
                node.parent = above(node.process.parent, node.process.born)
                below[node.parent].append(node)
    every = [node for reader in readers for node in reader.nodes.values()]
    # 2. The file events in order: who made each file's content, what each node read and from whom.
    makers, gone, made_last, used = {}, set(), {}, set()
    created, dirs, moved, parents = set(), set(), [], set()
    renamed = {}  # a file made by a rename: (its old name, who had made that, who renamed it)

    def read(node, path, rel):
        before = makers.get(path)
        if before:
            for maker in before:
                if maker is not node:
                    if rel is not None:
                        node.inputs.add((rel, maker))
                    else:
                        node.up.add(maker)
            if rel is not None and any(maker is not node for maker in before):
                used.add(rel)
        elif rel is not None and path not in makers:
            node.original.add(rel)

    def wrote(node, path, rel):
        gone.discard(path)
        if rel is not None and node in makers.get(path, ()):
            node.writes.add(rel)
            above_it = os.path.dirname(path)
            if above_it not in created and inside(above_it) not in (None, "."):
                dirs.add(inside(above_it))  # a directory of the tree itself that a file was written into
    for reader, (kind, process, path, channel) in ((reader, event) for reader in readers for event in reader.events):
        if kind not in ("w", "a", "m", "c", "n"):
            for new, old in reversed(moved):  # a file of the tree itself below a directory the render renamed
                if path not in makers and (path == new or path.startswith(new + "/")):
                    path = old + path[len(new):]
        node, rel = process.node, inside(path)
        above_it = os.path.dirname(path)
        while above_it not in parents and len(above_it) > 1:
            parents.add(above_it)
            above_it = os.path.dirname(above_it)
        handed = channel is not None and kind != "n" and channel.handed  # the opener's own event of a handed file
        if kind in ("r", "s", "u") and not handed:
            read(node, path, rel)
            if kind == "s":
                node.started.add(rel)
        if kind in ("w", "u", "a", "m"):
            if kind == "w" or kind == "m":
                renamed.pop(path, None)
                makers[path] = [] if handed else [node]
            elif not handed:
                kept = makers.setdefault(path, [])
                if node not in kept:
                    kept.append(node)
            wrote(node, path, rel)
        elif kind == "n":
            old = channel
            for new_, old_ in reversed(moved):
                if old not in makers and (old == new_ or old.startswith(new_ + "/")):
                    old = old_ + old[len(new_):]
            below_it = [name for name in makers if name.startswith(old + "/")]
            if below_it or old in parents or old in created or (reader.tree and os.path.isdir(path)):
                # A directory: what was written below the old name is below the new one, with its makers; a
                # file of the tree itself there is still that file, under the name the repository has for it.
                for name in below_it:
                    writers = makers[path + name[len(old):]] = makers.pop(name)
                    for writer in writers:
                        writer.writes.discard(inside(name))
                        if inside(path + name[len(old):]) is not None:
                            writer.writes.add(inside(path + name[len(old):]))
                moved.append((path, old))
                if old in created:
                    created.add(path)
                if inside(old) not in (None, ".") and old not in created:
                    dirs.add(inside(old))
            else:
                # A file: it is what its old name was. Who renamed it read the old name and its step wrote the new
                # one, but what else that process read is not in the file (a build driver renames every program).
                before = makers.get(old)
                if before:
                    for maker in before:
                        if maker is not node:
                            if inside(old) is not None:
                                node.moved.add((inside(old), maker))
                            else:
                                node.over.add(maker)  # its step needs that file; what it writes does not come from it
                    if inside(old) is not None and any(maker is not node for maker in before):
                        used.add(inside(old))
                    renamed[path] = (old, list(before), node)
                else:
                    read(node, old, inside(old))  # a file of the tree itself under a new name: the renamer's copy
                    renamed.pop(path, None)
                makers[path] = [node]
                wrote(node, path, rel)
                if old in makers:
                    made_last[old] = makers.pop(old)
                gone.add(old)
        elif kind == "x":
            if path in makers:
                made_last[path] = makers.pop(path)
            gone.add(path)
        elif kind == "p":
            if path not in makers and path not in gone:
                node.probed.add(rel)
        elif kind in ("l", "d"):
            if kind == "l":
                node.lists.add(rel)
            if path not in created and rel != ".":
                dirs.add(rel)
        elif kind == "c":
            created.add(path)
        elif kind == "k":
            node.links.add(rel)
    # 3. Pipes: what a reader was given by the writers.
    for channel in (channel for reader in readers for channel in reader.pipes.values()):
        writers = {p.node for p, role in channel.holders if role == "w" and p.execs}
        for process, role in channel.holders:
            if role == "r":
                process.node.up |= writers - {process.node}
    present = {inside(path) for path, writers in makers.items() if writers and path not in gone} - {None}

    def delta(env):
        if env is None:
            return {"set": {}, "unset": []}
        return {"set": {key: _token(root, value) for key, value in env["set"].items()}, "unset": list(env["unset"])}

    def gather(parts):
        own = set(parts)
        original = _union(n.original for n in parts)
        inputs = _union(n.inputs | n.moved for n in parts)  # also the old names of what they renamed
        return {"reads": sorted(original | {name for name, maker in inputs if maker not in own}),
                "writes": sorted(_union(n.writes for n in parts) & present),
                "probed": sorted(_union(n.probed for n in parts) - original),
                "started": sorted(_union(n.started for n in parts)),
                "lists": sorted(_union(n.lists for n in parts)),
                "links": sorted(_union(n.links for n in parts)), "inputs": inputs}
    # 4. The launcher of each log: the traced command; or the one command it started that started the
    # others (a wrapper), as far down as the commands below can still each be run again on their own.
    # The steps are numbered through the logs, in their order.
    steps, launchers = [], []
    for number, reader in enumerate(readers):
        chain, below = [reader.first_node], reader.below
        while len(below[chain[-1]]) == 1 and below[below[chain[-1]][0]]:
            chain.append(below[chain[-1]][0])
        for depth in range(len(chain) - 1, -1, -1):
            found, by_step, apart = _steps(reader, reader.nodes, chain[depth], set(chain[:depth + 1]), below, used,
                                           delta, gather, len(steps), number)
            if apart or depth == 0:
                break
        steps.extend(found)
        own = gather(by_step[None])
        own.pop("inputs")
        launchers.append(dict(own, log=number, cwd=inside(chain[depth].process.execs[-1]["cwd"]),
                              commands=[[_token(root, word) for word in run["argv"]]
                                        for node in chain[:depth + 1] for run in node.process.execs]))
    # 5. What each written file was made from.
    made = {}
    for table in (made_last, makers):
        for path, writers in table.items():
            rel = inside(path)
            if rel is None or not writers:
                continue
            old, before, renamer = renamed.get(path, (None, (), None)) if table is makers else (None, (), None)
            behind, queue = set(), [node for node in writers if node is not renamer]
            if old is not None and inside(old) is None:
                queue.extend(before)  # renamed from a file outside the tree: what that was made of
            while queue:
                node = queue.pop()
                if node not in behind:
                    behind.add(node)
                    queue.extend(node.up)
            for node in behind:
                if node.part is not None:
                    node.part["made"].add(rel)
            inputs = _union(n.original | {name for name, _ in n.inputs} for n in behind) - {rel}
            if old is not None and inside(old) is not None:
                inputs.add(inside(old))  # renamed from a file of the tree: that file, which has its own entry
            wrote = sorted({n.step for n in writers if n.step is not None})
            made[rel] = {"step": wrote[-1] if wrote else None, "inputs": sorted(inputs)}
    for step in steps:
        for part in step["parts"]:
            part["made"] = sorted(part["made"])
    originals = _union(n.original for n in every)
    probed = _union(n.probed for n in every) - originals
    read_by = {}  # a file read as it was -> the file names of the programs whose processes read it
    for node in every:
        names = {os.path.basename(run["program"] or (run["argv"] or [""])[0]) for run in node.process.execs}
        for name in node.original:
            read_by.setdefault(name, set()).update(names)
    strays = sum(reader.strays for reader in readers)
    # ``launcher`` is what the launchers of all the logs did themselves, taken together; ``launchers`` says it
    # log by log (a build step's launcher, then the command's).
    whole = {key: sorted(_union(set(one[key]) for one in launchers))
             for key in ("reads", "writes", "probed", "started", "lists", "links")}
    return {"schema": SCHEMA,
            "launcher": dict(whole, commands=[argv for one in launchers for argv in one["commands"]],
                             cwd=launchers[-1]["cwd"]),
            "launchers": launchers,
            "steps": steps,
            "read": sorted(originals),
            "probed": sorted(probed),
            "written": sorted(present),
            "removed": sorted({inside(path) for path in gone} - {None}),
            "lists": sorted(_union(n.lists for n in every)),
            "links": sorted(_union(n.links for n in every)),
            "made": {rel: made[rel] for rel in sorted(made)},
            "renamed": {inside(path): inside(old) for path, (old, _, _) in sorted(renamed.items())
                        if inside(path) in made and inside(old) is not None},
            "readers": {name: sorted(read_by[name]) for name in sorted(read_by)},
            "dirs": sorted(dirs),
            "processes": len(every), "environment": all(reader.env0 is not None for reader in readers),
            "orphans": strays,
            "unseen": sorted(_union(reader.unseen for reader in readers) | ({"orphans"} if strays else set()))}


def _steps(reader, nodes, launcher, wrappers, below, used, delta, gather, offset=0, log=0):
    """The steps of one log whose launcher is ``launcher``, numbered from ``offset``: (steps, nodes by
    step, True where no step needs a file outside the tree that another command wrote)."""
    inside, root = reader.inside, reader.root
    tops = sorted(below[launcher], key=lambda n: n.process.execs[0]["line"])  # in the order they were started
    for node in nodes.values():
        top = node
        while top is not None and top not in wrappers and top.parent is not launcher:
            top = top.parent
        node.top = None if top in wrappers else top  # None: the launcher's own
        node.part = None
    tops_of = {}
    for channel in list(reader.pipes.values()) + reader.handed:
        held, known = [], set()
        for process, _ in channel.holders:
            if process.execs and process.node.top is not None and process.node.top not in known:
                known.add(process.node.top)
                held.append(process.node.top)
        tops_of[channel] = held
    # The launcher's commands; those a pipe joins, or a handed file that is read later, are one step.
    group = {top: top for top in tops}

    def find(top):
        while group[top] is not top:
            group[top] = group[group[top]]
            top = group[top]
        return top
    for channel, held in tops_of.items():
        if channel.kind == "pipe" or inside(channel.path) in used:
            for other in held[1:]:
                group[find(other)] = find(held[0])
    members = collections.defaultdict(list)
    for top in tops:
        members[find(top)].append(top)
    feeds = collections.defaultdict(set)  # a pipe's writer -> its readers, among the launcher's commands
    for channel in reader.pipes.values():
        ends = {"r": set(), "w": set()}
        for process, role in channel.holders:
            if process.execs and process.node.top is not None:
                ends[role].add(process.node.top)
        for writer in ends["w"]:
            feeds[writer] |= ends["r"] - {writer}

    def along(commands):
        """A step's commands, a pipe's writer before its reader, else in the order they were started."""
        place = {top: at for at, top in enumerate(commands)}
        waits = {top: 0 for top in commands}
        for top in commands:
            for reader_ in feeds.get(top, ()):
                if reader_ in waits:
                    waits[reader_] += 1
        ready = [place[top] for top in commands if not waits[top]]
        heapq.heapify(ready)
        found, taken = [], set()
        while len(found) < len(commands):
            if not ready:  # commands that feed each other in a ring: the one that was started first
                heapq.heappush(ready, min(at for at in range(len(commands)) if at not in taken))
            at = heapq.heappop(ready)
            if at in taken:
                continue
            taken.add(at)
            found.append(commands[at])
            for reader_ in feeds.get(commands[at], ()):
                if reader_ in waits:
                    waits[reader_] -= 1
                    if not waits[reader_]:
                        heapq.heappush(ready, place[reader_])
        return found
    ordered = sorted((along(commands) for commands in members.values()),
                     key=lambda commands: min(top.process.execs[0]["line"] for top in commands))
    for index, commands in enumerate(ordered):
        for top in commands:
            top.step = offset + index
    by_step = collections.defaultdict(list)
    for node in nodes.values():
        node.step = node.top.step if node.top is not None else None
        by_step[node.step].append(node)
    named_pipes = {top for channel, held in tops_of.items() if channel.kind == "pipe" and channel.path for top in held}
    steps, apart = [], True
    for index, commands in enumerate(ordered):
        place = {top: at for at, top in enumerate(commands)}
        over = sorted((top for top in commands if top.process.exited is not None), key=lambda top: top.process.exited)
        ends, latest = [top.process.exited for top in over], []
        for top in over:  # the latest birth among the commands that had ended by each ending
            latest.append(max(top.process.born, latest[-1] if latest else -1))
        ident = offset + index  # the step's number among the steps of all the logs
        got = gather(by_step[ident])
        after = {maker.step for _, maker in got.pop("inputs") if maker.step not in (None, ident)}
        beyond = _union({up for up in node.up | node.over if up.step != ident} for node in by_step[ident])
        after |= {up.step for up in beyond if up.step is not None}
        why = OUTSIDE if beyond else ""
        apart = apart and not beyond
        channels, runs = [], []
        for top in commands:
            run = top.process.execs[0]
            streams = []
            for fd, channel in enumerate(run["std"]):
                if channel is None or channel.kind == "other":
                    streams.append(None)
                    continue
                if channel.kind == "pipe":
                    holders = tops_of.get(channel, ())  # is another command of the launcher at this pipe?
                    others = len(holders) > 1 or (len(holders) == 1 and holders[0] is not top)
                    if fd == 0 and not others:  # no command wrote it: a shell's own words, which the trace lacks
                        why = why or "A command of this step read words the launcher itself wrote into a pipe."
                    if not others:
                        streams.append(None)  # a pipe to the launcher itself: what it carried is not kept
                        continue
                elif channel.kind == "file" and inside(channel.path) is None and fd == 0:
                    why = why or "A command of this step read a file outside the tree on its standard input."
                if channel not in channels:
                    channels.append(channel)
                streams.append(channels.index(channel))
            where = inside(run["cwd"])
            if where is None:
                why = why or "A command of this step ran in a directory outside the tree."
            if run["cut"]:
                why = why or "The trace cut the arguments of a command of this step."
            if any(ROOT in word for word in run["argv"]):
                why = why or "An argument of a command of this step holds the marker of the tree's top itself."
            # Every command that had ended when this one began had ended when the latest-born of them began,
            # but for those that ended after that birth: these are the ones to wait for, the others follow.
            count = bisect.bisect_right(ends, top.process.born)
            ended = [place[other] for other in over[bisect.bisect_right(ends, latest[count - 1]) if count else 0:count]]
            if any(_DESCRIPTOR.match(word) for word in run["argv"]):
                why = why or "An argument of a command of this step names a descriptor of the shell that started it."
            if top in named_pipes:
                why = why or "Commands of this step are joined by a named pipe, which a replay does not make again."
            runs.append({"argv": [_token(root, word) for word in run["argv"]],
                         "program": _token(root, run["program"] or ""), "cwd": where, "env": delta(run["env"]),
                         "stdin": streams[0], "stdout": streams[1], "stderr": streams[2], "after": sorted(ended),
                         "exit": top.process.status})

        def piped(writer, reader_):  # a writer and a reader of one pipe run at the same time
            return reader_["stdin"] is not None and channels[reader_["stdin"]].kind == "pipe" \
                and reader_["stdin"] in (writer["stdout"], writer["stderr"])
        for run in runs:
            run["after"] = [other for other in run["after"]
                            if not piped(runs[other], run) and not piped(run, runs[other])]
        described = []
        for channel in channels:
            if channel.kind in ("pipe", "null"):
                described.append({"kind": channel.kind})
            elif inside(channel.path) is None:
                described.append({"kind": "outside"})
            else:
                mode = channel.mode
                if mode != "read" and len(tops_of.get(channel, ())) > 1 and inside(channel.path) not in used:
                    mode = "append"  # several steps wrote one file the launcher opened: each adds to it
                described.append({"kind": "file", "path": inside(channel.path), "mode": mode})
        # Who read what: a command of the step, a process below it that started a file of the tree, one that
        # is an interpreter with a script of the tree. Any other process (a helper) is of the part above it.
        parts = []
        for node in sorted(by_step[ident], key=lambda node: node.process.execs[0]["line"]):  # a parent first
            script = _script(reader, node)
            if node.top is node or node.started or script is not None:
                above = None if node.top is node else node.parent.part
                node.part = {"run": place[node.top], "programs": sorted(node.started), "script": script,
                             "reads": set(), "lists": set(), "starts": set(), "made": set(), "above": above}
                parts.append(node.part)
                while above is not None:
                    above["starts"].update(node.started if script is None else node.started | {script})
                    above = above["above"]
            else:
                node.part = node.parent.part
            node.part["reads"] |= node.original | node.probed
            node.part["lists"] |= node.lists
        parts.sort(key=lambda part: part["run"])  # in the order of the step's commands
        for part in parts:
            del part["above"]
            part.update(reads=sorted(part["reads"]), lists=sorted(part["lists"]), starts=sorted(part["starts"]))
        step = {"id": ident, "log": log, "commands": [run["argv"] for run in runs], "cwd": runs[0]["cwd"],
                "parts": parts,
                "reads": got["reads"], "writes": got["writes"], "after": sorted(after),
                "started": got["started"], "probed": got["probed"], "lists": got["lists"], "links": got["links"],
                "runs": runs, "channels": described, "replayable": not why}
        if why:
            step["why"] = why
        steps.append(step)
    mine = {step["id"]: step for step in steps}
    for ring in _rings({number: step["after"] for number, step in mine.items()}):
        for number in ring:
            if mine[number]["replayable"]:
                mine[number]["replayable"] = False
                mine[number]["why"] = "This step and another that ran at the same time read each other's files."
    return steps, by_step, apart


def _rings(after):
    """The groups of steps that come after each other in a ring (each a sorted list), from ``after``."""
    index, low, stack, on, rings, count = {}, {}, [], set(), [], [0]
    for start in after:
        if start in index:
            continue
        work = [(start, iter(after[start]))]
        index[start] = low[start] = count[0]
        count[0] += 1
        stack.append(start)
        on.add(start)
        while work:
            node, rest = work[-1]
            for other in rest:
                if other not in after:
                    continue
                if other not in index:
                    index[other] = low[other] = count[0]
                    count[0] += 1
                    stack.append(other)
                    on.add(other)
                    work.append((other, iter(after[other])))
                    break
                if other in on:
                    low[node] = min(low[node], index[other])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    ring = []
                    while True:
                        member = stack.pop()
                        on.discard(member)
                        ring.append(member)
                        if member == node:
                            break
                    if len(ring) > 1:
                        rings.append(sorted(ring))
    return rings


KEEPERS = (".gitkeep", ".keep", ".gitignore")  # the files a repository keeps an otherwise empty directory with


def need(graph, tracked, listings=True):
    """The tracked files the render used, sorted. The need set is a ladder of two rungs:

    - the narrow set (``listings=False``): the files the render read, started or checked for, a
      tracked symbolic link (or a tracked directory entry, as a submodule is) that a path it used
      went through, and for a directory the render entered, checked for, listed or wrote into
      that holds none of these a file that keeps it there (a repository keeps a directory only
      by a file in it). The launcher's own script is among them: its shell read it;
    - the wide set (the default): also every tracked entry of a directory a step listed, since
      the names a listing gives can decide what a render does: each file that lies in such a
      directory, and for each directory in it one file that keeps it there (``KEEPERS`` first).
      An interpreter lists the directory of the script it runs, so the wide set holds the
      siblings of such a script.

    A first candidate that holds the narrow set and renders the same film shows that no listing
    decided anything; where it does not, the wide set is the next rung, every tracked file the last.
    ``tracked`` are the repository's files relative to the tree's top (``git ls-files``).
    """
    tracked = set(tracked)
    used = set(graph.get("read", ())) | set(graph.get("probed", ()))
    found = tracked & used
    for name in set(graph.get("links", ())) | (used - tracked):
        parts = name.split("/")
        for cut in range(len(parts), 0, -1):
            if "/".join(parts[:cut]) in tracked:
                found.add("/".join(parts[:cut]))
                break
    # A file the render itself writes is no keeper and no entry: a product someone committed stays out of
    # the need set, whatever directory it lies in.
    plain = tracked - set(graph.get("written", ())) - set(graph.get("removed", ())) - set(graph.get("made", ()))
    for directory in graph.get("dirs", ()):  # a directory the render entered, checked for, listed or wrote into
        names = [name for name in plain if name.startswith(directory + "/")]
        if names and not any(name in found for name in names):
            found.add(_keeper(directory, names, plain))
    if listings:
        found |= _entries(set(graph.get("lists", ())), plain, found)
    return sorted(found)


def _keeper(directory, names, tracked):
    """The file that keeps a directory in a tree made of the need set: one a repository keeps an empty
    directory with, where it has one, else the nearest file below it."""
    own = [directory + "/" + keeper for keeper in KEEPERS if directory + "/" + keeper in tracked]
    return own[0] if own else min(names, key=lambda name: (name.count("/"), name))


def _entries(listed, tracked, found):
    """The tracked entries of the listed directories that ``found`` does not hold: the files in
    them, and a keeper of each directory in them that holds nothing needed."""
    files, below = set(), {}
    for name in tracked:
        parts = name.split("/")
        for cut in range(len(parts)):
            if ("/".join(parts[:cut]) or ".") in listed:
                if cut == len(parts) - 1:
                    files.add(name)
                else:  # an entry of the listed directory that is a directory: the file lies below it
                    below.setdefault("/".join(parts[:cut + 1]), []).append(name)
    kept = found | files
    for directory, names in below.items():
        if not any(name in kept for name in names):
            files.add(_keeper(directory, names, tracked))
    return files - found


def combine(graphs):
    """The graphs of several commands of one product as one graph: what ``need`` and the cut into
    units (``product_manifest``) take where a product declares more than one command.

    Each graph is ``graph``'s answer for one command, traced in an export of its own (its build
    steps' logs, then its own). Nothing is read again; the graphs given are not changed. The
    answer has a graph's shape:

    - ``steps``: every command's, numbered through in the order given; a step also says
      ``"command": k`` (0 for the first graph) and its ``after`` names steps of the whole.
      ``offsets[k]`` is the number of command k's first step: step ``i`` of the whole is step
      ``i - offsets[k]`` of that command's own graph, which is what a replay and the segments
      take (they are one command's);
    - ``launchers``: every command's, each with ``command``; ``launcher``: all of them together;
    - ``read``, ``probed``, ``written``, ``removed``, ``lists``, ``links``, ``dirs``, ``unseen``:
      of all the commands (a file one command read and another only checked for was read);
      ``processes`` and ``orphans`` are sums;
    - ``made``: one entry a path. A path the commands made from the same files has the entry it
      had; one they made from different files has the files of all of them, and
      ``made_differently`` names it. Its ``step`` is the last command's that made it;
    - ``readers``: of all the commands, where every graph says them (else the whole says none);
    - ``renamed``: of all the commands, where every graph says it (a path that two commands
      renamed from two names has the last command's).

    Nothing of one command comes ``after`` a step of another: each ran in its own export.
    Raises ``TraceError`` for an empty list.
    """
    graphs = list(graphs)
    if not graphs:
        raise TraceError("No graph was given: there is nothing to put together.")
    steps, launchers, offsets, made, differently = [], [], [], {}, set()
    for number, one in enumerate(graphs):
        offset = len(steps)
        offsets.append(offset)
        for step in one.get("steps", ()):
            steps.append(dict(step, id=step["id"] + offset, after=[other + offset for other in step.get("after", ())],
                              command=number))
        for launcher in one.get("launchers") or ([one["launcher"]] if one.get("launcher") else []):
            launchers.append(dict(launcher, command=number))
        for path, entry in one.get("made", {}).items():
            step = None if entry["step"] is None else entry["step"] + offset
            inputs = set(entry["inputs"])
            if path in made and set(made[path]["inputs"]) != inputs:
                differently.add(path)
                inputs |= set(made[path]["inputs"])
            made[path] = {"step": step, "inputs": sorted(inputs)}
    readers = {}
    for one in graphs:
        for path, names in one.get("readers", {}).items():
            readers.setdefault(path, set()).update(names)

    def every(key, of=graphs):
        return _union(set(one.get(key, ())) for one in of)
    read = every("read")
    own = {key: sorted(every(key, launchers)) for key in ("reads", "writes", "probed", "started", "lists", "links")}
    told = {"readers": {path: sorted(readers[path]) for path in sorted(readers)}} \
        if all("readers" in one for one in graphs) else {}
    if all("renamed" in one for one in graphs):
        renamed = {path: old for one in graphs for path, old in one["renamed"].items()}
        told["renamed"] = {path: renamed[path] for path in sorted(renamed)}
    return {**told,
            "schema": SCHEMA,
            "launcher": dict(own, commands=[argv for one in launchers for argv in one.get("commands", ())],
                             cwd=launchers[-1].get("cwd", ".") if launchers else "."),
            "launchers": launchers,
            "steps": steps,
            "offsets": offsets,
            "read": sorted(read),
            "probed": sorted(every("probed") - read),
            "written": sorted(every("written")),
            "removed": sorted(every("removed")),
            "lists": sorted(every("lists")),
            "links": sorted(every("links")),
            "made": {path: made[path] for path in sorted(made)},
            "made_differently": sorted(differently),
            "dirs": sorted(every("dirs")),
            "processes": sum(one.get("processes", 0) for one in graphs),
            "environment": all(one.get("environment", True) for one in graphs),
            "orphans": sum(one.get("orphans", 0) for one in graphs),
            "unseen": sorted(every("unseen"))}


def sources(graph, path):
    """The files of the tree itself that a written file was made from, through every written
    file between; empty for a file the render did not write."""
    made, found, seen, queue = graph.get("made", {}), set(), set(), [path]
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        entry = made.get(name)
        if entry is not None:
            queue.extend(entry["inputs"])
        elif name != path:
            found.add(name)
    return sorted(found)
