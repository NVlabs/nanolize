# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Keeping the files a render writes while it runs, and finding a plan's files in what a render left (product mode).

A job in visual mode reads the pictures its encoder step read when the render has ended
(product_runs, product_encode). A render that removes its own scratch directory when it ends
leaves none to read, and one that names that directory by a process's number leaves them under
another name each time. Neither is a fault of the render. Two things here are for such renders,
and they know nothing of a job.

**Keeper.** While a render's command runs in its sandbox, a thread of the process that started
it (outside every sandbox) is told by the system what appears in the tree (inotify) and gives
every regular file that appears a second name (a hard link) in a directory of its own, the
store, at the file's path below the tree's top. The command removes its own name of a file; the
file is still there under the keeper's when every process of the render has ended, and it is
the same file: what the command wrote into it last is in it. Nothing of the render is wrapped
or replaced, no process is added, and nothing is written into the tree.

- What is kept: a regular file that is created, moved to its name, or closed after writing in
  a directory of the tree while the keeper runs, and every regular file of a directory that is
  created or moved into the tree then (a new directory is watched first and listed after, so a
  file that was written before the watch was there is kept too). A file that was in the tree
  before, and that the command does not write, has no second name: it is read where it stands.
- Under a name of the store is the last file the keeper reached under that name of the tree: a
  name that is written again takes the new file. (A new file that is gone again before the
  keeper reaches it leaves the name with the file before it, and one that is written and gone
  before the keeper reaches it at all is not kept. Whoever reads the store holds the film to
  the pictures it reads there, so such a picture is refused by the film and never passed.) A
  directory that is renamed has its files under both names, as the same files. One store
  cannot keep a file and a directory under one name: where a name whose file was kept is a
  directory's now, or a name below which files were kept is a file's now, nothing that was
  kept is taken away for it, and that is a failure of the keeper's own (what is no regular
  file, a link, is never kept and changes nothing; a kept directory that holds no file goes).
- No link is followed. A directory is opened below the tree's top one component at a time,
  never through a link, the watch is put on the directory that was opened and a file is given
  its second name from that opened directory: a command that puts a link where a directory
  was, at any moment, leads the keeper nowhere. What gets a second name and is no regular file
  (a link, a pipe, a device) loses it again at once. The store must be on the tree's file
  system and where no command of the render reaches (product_runs puts it in the render's own
  files, which every command is kept from).
- ``stop`` is called when every process of the command has ended. It lets the thread read what
  the system still holds for it, and answers what was kept.
- A file the command removes stays on the disk while the store names it. Where the store's
  file system has less room than is kept free (RESERVE of it, or ROOM where that is less),
  the keeper gives up: it empties the store, so that the room is the render's again, and that
  is a failure of its own.
- A failure of the keeper's own (no inotify on this system, the limit of watches, a tree of
  more directories than it watches, a queue of events that ran over, so that nothing says
  what was written and removed in between, a file system that gives a file no second name, a
  disk that runs short, a thread that does not end) makes the answer "not complete", with the
  cause as a sentence, for good, and the keeper lets its watches go at once. It
  never raises into the render, and "not complete" is never read as "all kept": whoever reads
  the store reads nothing from one that is not complete. What a render does to its own files
  (a file that goes before it is kept, a directory it closes to its owner) is no failure of
  the keeper: such a file is not in the store, and that is all.

What it costs: one watch a directory, held until the keeper's thread ends (at ``stop``, or when
the keeper fails; the system gives an account a number of watches for all its processes
together, and one keeper takes at most half of it); a second
name a file, which takes no room of its own but keeps a file the command removed on the disk
until the store is removed. A file of the tree has two names while the command runs.

**places.** Where each file of a plan is among the files a finished render has. Pure: it is
given how to ask whether a path is a file and which directories a directory holds.
"""
from __future__ import annotations

import ctypes
import errno
import functools
import os
import posixpath
import select
import shutil
import stat
import struct
import threading

# The system's words for what a watch is asked to tell (inotify(7)), and for what it tells unasked.
CLOSE_WRITE, MOVED_TO, CREATE = 0x8, 0x80, 0x100
UNMOUNT, OVERFLOW, IGNORED, ONLYDIR, ISDIR = 0x2000, 0x4000, 0x8000, 0x1000000, 0x40000000
MASK = CREATE | MOVED_TO | CLOSE_WRITE | ONLYDIR
EVENT = struct.Struct("iIII")  # an event's head: the watch, what happened, a cookie, the length of the name after it
BUFFER = 1 << 16               # bytes of events read at a time
# Directories one keeper watches at most: a tree of more is not kept. Watching costs about 10 microseconds and a
# quarter of a kilobyte a directory where it was measured (a node's own disk: 0.11 s for 11,000 directories, 0.55 s
# for 55,000, 1.5 s for 165,000), and the system gives an account a number of watches for all its processes together.
WATCHES = 200_000
STOP_SECONDS = 120.0           # what the thread is given to read what the system still holds when the command has ended
RESERVE = 0.05                 # the share of the store's file system that stays free: below it nothing is kept any more
ROOM = 4 << 30                 # ... or this many bytes, where that share is more (a large disk that is nearly full)
LIMIT = "/proc/sys/fs/inotify/max_user_watches"  # where the system says how many watches it gives the account
LOOK_SECONDS = 1.0             # how long the thread waits for an event before it looks at the disk's room again
# How a directory of the tree is opened: itself, never what a link at its name leads to.
_DIRECTORY = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
# What the system says of a name of the tree that is not there any more, is no directory, is a link, or lies in a
# directory its render closed: the render's own doing, and no failure of the keeper.
_RENDERS = (errno.ENOENT, errno.ENOTDIR, errno.ELOOP, errno.EACCES)


@functools.cache
def _system():
    """The system's own library, for the two calls Python has no name for. OSError where it has no inotify."""
    try:
        library = ctypes.CDLL(None, use_errno=True)
        library.inotify_init1.argtypes, library.inotify_init1.restype = [ctypes.c_int], ctypes.c_int
        library.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        library.inotify_add_watch.restype = ctypes.c_int
    except (OSError, AttributeError, TypeError) as error:
        raise OSError(errno.ENOSYS, "this system has no inotify: " + " ".join(str(error).split())) from None
    return library


class Keeper:
    """Keeps, in the new directory ``store``, the regular files that appear in the tree ``tree``
    between ``start`` and ``stop`` (see the module). ``most``: the directories it watches at most
    (and never more than half of what the system gives the account, where it says that: LIMIT).
    Beside the store it uses one name of its own for a moment at a time (the store's with ``.next``)."""

    def __init__(self, tree, store, most=WATCHES):
        self.tree, self.store, self.most = os.fspath(tree), os.fspath(store), most
        self._next = self.store + ".next"  # beside the store: where a new file of a kept name waits for a moment
        self.cause = None            # why not everything was kept: the first failure of the keeper's own
        self.kept = 0                # names of the store that hold a file
        self._watched = {}           # watch -> (the directory's path below the top, (its device, its number))
        self._folders = set()        # the directories of the store that are made
        self._open_at = (None, None)  # the watch whose directory is open, and where
        self._fd = self._top = self._wake = self._thread = None

    def start(self):
        """Watch every real directory of the tree and begin to keep what appears in them. Never
        raises: where the tree cannot be watched the keeper is not complete, and nothing is kept."""
        try:
            os.makedirs(self.store)  # (FileExistsError: what stands there is not this keeper's)
            self._top = os.open(self.tree, _DIRECTORY)
            fd = _system().inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
            if fd < 0:
                raise OSError(ctypes.get_errno(), "no inotify instance (fs.inotify.max_user_instances): "
                              + os.strerror(ctypes.get_errno()))
            self._fd = fd
            try:
                with open(LIMIT) as said:
                    self.most = min(self.most, int(said.read()) // 2)
            except (OSError, ValueError):
                pass  # (it does not say: the system refuses the watch that is one too many)
            self._enter("", self._top, listing=False)
            self._wake = os.pipe()
            thread = threading.Thread(target=self._run, name="nanolize-product-keeper", daemon=True)
            thread.start()
            self._thread = thread  # (only one that runs is waited for)
        except Exception as error:  # whatever it is: it is the keeper's, and the render runs unkept
            self._failed(error)
            self._unwatch()
        return self

    def stop(self):
        """End the keeping, when every process of the command has ended: what the system still
        holds of the tree is read first. The answer, which is also all that is to be read of the
        keeper afterwards:

            {"store": the directory, "complete": bool, "cause": a sentence (where not complete),
             "kept": how many names of the store hold a file}
        """
        try:
            if self._thread is not None:
                os.write(self._wake[1], b"\0")
                self._thread.join(STOP_SECONDS)
                if self._thread.is_alive():
                    # What it holds open stays its own: it may still use it. It ends, and lets its watches go,
                    # when it sees that the keeper has failed; the tree's top and the pipe (three descriptors)
                    # stay open unless a later ``stop`` finds it ended.
                    raise TimeoutError("the keeper had not read what the render did %d seconds after it ended" % STOP_SECONDS)
                self._thread = None
            self._release()
            self._unwatch()
            for fd in (self._top, *(self._wake or ())):
                if fd is not None:
                    os.close(fd)
            self._top = self._wake = None
            if os.path.lexists(self._next):
                os.unlink(self._next)
        except Exception as error:
            self._failed(error)
        return {"store": self.store, "complete": self.cause is None, **({"cause": self.cause} if self.cause else {}),
                "kept": self.kept}

    def _failed(self, error):
        if self.cause is None:
            self.cause = (type(error).__name__ + ": " + " ".join(str(error).split()))[:300]

    def _unwatch(self):
        """Give the system its watches back: nothing is told to the keeper any more."""
        fd, self._fd = self._fd, None
        if fd is not None:
            os.close(fd)
        self._watched.clear()

    def _run(self):
        """The thread: read what the system tells and keep what it names, until ``stop`` has asked
        for the end AND nothing waits to be read, or until the keeper fails."""
        try:
            poller = select.poll()
            for fd in (self._fd, self._wake[0]):
                poller.register(fd, select.POLLIN)
            while self.cause is None:
                ready = {fd for fd, _ in poller.poll(LOOK_SECONDS * 1000)}
                self._room()
                data = self._taken()
                if data:
                    self._events(data)
                elif self._wake[0] in ready:
                    break
        except Exception as error:
            self._failed(error)
        finally:  # it keeps nothing more: its watches are the account's again, whoever waits for it or not
            self._release()
            self._unwatch()

    def _room(self):
        """OSError where the store's file system runs short of room (RESERVE of it, or ROOM where
        that is less), with the store emptied first: what the command removes is on the disk only
        as long as the store names it."""
        found = os.statvfs(self.store)
        if found.f_bavail * found.f_frsize < min(RESERVE * found.f_blocks * found.f_frsize, ROOM):
            shutil.rmtree(self.store, ignore_errors=True)
            self.kept = 0
            raise OSError(errno.ENOSPC, "less than %d%% of the disk the render runs on is free (or %d GiB of a large "
                          "one): what the render removes is not kept" % (round(RESERVE * 100), ROOM >> 30))

    def _taken(self):
        """The events the system holds for the keeper now (b"" where none waits)."""
        try:
            return os.read(self._fd, BUFFER)
        except BlockingIOError:
            return b""

    def _events(self, data):
        offset = 0
        while offset < len(data):
            watch, mask, _, length = EVENT.unpack_from(data, offset)
            name = os.fsdecode(data[offset + EVENT.size:offset + EVENT.size + length].split(b"\0", 1)[0])
            offset += EVENT.size + length
            if mask & OVERFLOW:  # events were lost: nothing says what was written and removed in between
                raise OSError(errno.EOVERFLOW, "the system's queue of events ran over (fs.inotify.max_queued_events): "
                              "what the render wrote and removed meanwhile is not known")
            elif mask & UNMOUNT:
                raise OSError(errno.ENODEV, "the tree's file system was taken away under the keeper")
            elif mask & IGNORED:  # the directory is gone, and its watch with it
                self._watched.pop(watch, None)
                if self._open_at[0] == watch:
                    self._release()
            elif watch in self._watched:
                at, below = self._at(watch)
                if at is None:
                    continue  # it is not at its path any more: gone, or moved (its new name is an event of its own)
                if mask & ISDIR:
                    if mask & (CREATE | MOVED_TO):
                        self._below(at, below, name, listing=True)
                else:
                    self._link(at, below, name)

    def _open(self, below):
        """The directory at the path ``below`` of the tree, opened from the top one component at a
        time: OSError where a component is no directory (a link is none)."""
        at = os.open(".", _DIRECTORY, dir_fd=self._top)
        for part in below.split("/") if below else ():
            try:
                inner = os.open(part, _DIRECTORY, dir_fd=at)
            finally:
                os.close(at)
            at = inner
        return at

    def _at(self, watch):
        """(The watched directory ``watch``, open; its path below the top), or (None, None) where
        the directory that was watched is not the one at that path now. The one that was opened
        last stays open: the events of a render come in runs of one directory."""
        below, same = self._watched[watch]
        if self._open_at[0] != watch:
            self._release()
            try:
                at = self._open(below)
            except OSError as error:
                if error.errno in _RENDERS:
                    return None, None
                raise
            found = os.fstat(at)
            if (found.st_dev, found.st_ino) != same:
                os.close(at)
                return None, None
            self._open_at = (watch, at)
        return self._open_at[1], below

    def _release(self):
        at, self._open_at = self._open_at[1], (None, None)
        if at is not None:
            os.close(at)

    def _enter(self, below, at, listing):
        """Watch the directory that is open at ``at`` (``below``: its path below the top, "" of the
        top itself), then every real directory in it, and with ``listing`` keep every regular
        file that is in them: the watch first, so that what is written from now on is told, and
        the listing after, for what was written before."""
        watch = _system().inotify_add_watch(self._fd, b"/proc/self/fd/%d" % at, MASK)
        if watch < 0:
            code = ctypes.get_errno()
            raise OSError(code, "the system's limit of watched directories is reached (fs.inotify.max_user_watches)"
                          if code == errno.ENOSPC else "a directory of the tree cannot be watched: " + os.strerror(code))
        found = os.fstat(at)
        self._watched[watch] = (below, (found.st_dev, found.st_ino))
        if len(self._watched) > self.most:
            raise OSError(errno.ENOSPC, "the tree has more than %d directories (WATCHES, or half of "
                          "fs.inotify.max_user_watches): it is not watched" % self.most)
        with os.scandir(at) as entries:
            inside = [(entry.name, entry.is_dir(follow_symlinks=False)) for entry in entries]
        for name, folder in inside:
            if folder:
                self._below(at, below, name, listing)
            elif listing:
                self._link(at, below, name)

    def _below(self, at, below, name, listing):
        """``_enter`` the directory ``name`` of the directory that is open at ``at``; nothing where
        it is none (any more), or a link."""
        try:
            inner = os.open(name, _DIRECTORY, dir_fd=at)
        except OSError as error:
            if error.errno in _RENDERS:
                return
            raise
        try:
            self._enter(posixpath.join(below, name) if below else name, inner, listing)
        finally:
            os.close(inner)

    def _link(self, at, below, name):
        """Give the file ``name`` of the directory that is open at ``at`` (``below``: its path below
        the top) its name in the store, where it is a regular file and has none yet."""
        try:
            if not stat.S_ISREG(os.stat(name, dir_fd=at, follow_symlinks=False).st_mode):
                return  # a link, a pipe, a directory: never kept, and it takes no kept file's place
        except OSError as error:
            if error.errno in _RENDERS:
                return  # it went before it was reached
            raise
        folder = os.path.join(self.store, below) if below else self.store
        if folder not in self._folders:
            try:
                os.makedirs(folder, exist_ok=True)
            except (FileExistsError, NotADirectoryError):
                # A name on the way holds a kept file: the tree had a file there before it had this directory.
                raise OSError(errno.ENOTDIR, "a name on the way to %s was a file's when it was kept and is a directory's "
                              "now: one store does not keep both" % below) from None
            self._folders.add(folder)
        target = os.path.join(folder, name)
        try:
            try:
                os.link(name, target, src_dir_fd=at, follow_symlinks=False)
            except FileExistsError:
                held = os.lstat(target)
                if stat.S_ISDIR(held.st_mode):
                    # The tree had a directory under the name before: one that holds no kept file goes.
                    self._bare(target, os.path.join(below, name))
                    os.link(name, target, src_dir_fd=at, follow_symlinks=False)
                elif os.path.samestat(held, os.stat(name, dir_fd=at, follow_symlinks=False)):
                    return  # the file that is kept under the name already
                else:
                    # The name was written again: it takes the new file, in one step (where the new file is gone
                    # already nothing is taken, and the name keeps the file before it; nor where it is no
                    # regular file any more).
                    os.link(name, self._next, src_dir_fd=at, follow_symlinks=False)
                    if not stat.S_ISREG(os.lstat(self._next).st_mode):
                        os.unlink(self._next)
                        return
                    os.replace(self._next, target)
                    self.kept -= 1
        except OSError as error:
            if error.errno not in _RENDERS:
                try:
                    regular = stat.S_ISREG(os.stat(name, dir_fd=at, follow_symlinks=False).st_mode)
                except OSError:
                    regular = False
                if regular:
                    raise  # a regular file that is given no second name: the keeper's failure
            return  # it went before it was reached, or it is a directory or what else has no second name
        if stat.S_ISREG(os.lstat(target).st_mode):
            self.kept += 1
        else:
            os.unlink(target)  # a link, a pipe, a device: never kept

    def _bare(self, folder, name):
        """Take the store's directory ``folder`` away for a file of its name (``name``: its path below
        the top), where no file is kept below it. With rmdir alone, which removes no file: OSError,
        the keeper's failure, where a file is kept there or the directory cannot be listed."""
        self._folders = {made for made in self._folders if made != folder and not made.startswith(folder + os.sep)}

        def unlisted(error):
            raise error
        try:
            for inner, _, _ in os.walk(folder, topdown=False, onerror=unlisted):
                os.rmdir(inner)
        except OSError as error:
            raise OSError(errno.EISDIR, "the name %s was a directory's when files below it were kept and is a file's now: "
                          "one store does not keep both (%s)" % (name, os.strerror(error.errno or errno.EIO))) from None

def places(paths, has, folders):
    """Where each file of a plan is among the files a finished render has: ({path: the path it is
    at}, [the paths that are missing], {a directory of the plan: [the directories its files are
    in, where they are in more than one]}).

    ``paths``: the plan's files, as paths below the tree's top. ``has``: a function of such a
    path that answers what says which file is there (anything two names of ONE file answer the
    same, and two files never), or None where there is no file. ``folders``: a function of a
    directory's path ("" for the top) that answers the names of the directories in it.

    The plan's files are taken directory by directory:

    - a directory whose files are all there under their own paths: those;
    - else the directories at the same place of the tree whose path differs from the plan's
      in exactly ONE component and that hold every file of it (and are no directory of the
      plan themselves: that one's files are its own). A render that names its scratch
      directory by a process's number has it under another name each time, whichever component
      that is. Exactly one such directory: the files are there. Two names of the same files (a
      directory that was renamed while it was kept) are one;
    - none: each file that is under its own path is there, and the others are missing;
    - two that hold different files: nothing says which the encoder read. The plan's directory
      is answered with both, and every file of it is neither found nor missing.
    """
    found, missing, doubled, groups = {}, [], {}, {}
    for path in paths:
        groups.setdefault(posixpath.dirname(path), []).append(path)
    for directory, names in groups.items():
        if all(has(name) is not None for name in names):
            found.update((name, name) for name in names)
            continue
        parts = directory.split("/") if directory else []
        others = {}  # {the files a directory holds, as ``has`` says them: the first directory that holds them}
        for depth, part in enumerate(parts):
            for other in sorted(folders("/".join(parts[:depth]))):
                place = "/".join([*parts[:depth], other, *parts[depth + 1:]])
                if other == part or place in groups:
                    continue
                held = []
                for name in names:
                    held.append(has(posixpath.join(place, posixpath.basename(name))))
                    if held[-1] is None:
                        break
                else:
                    others.setdefault(tuple(held), place)
        if len(others) == 1:
            place = next(iter(others.values()))
            found.update((name, posixpath.join(place, posixpath.basename(name))) for name in names)
        elif others:
            doubled[directory] = sorted(others.values())
        else:
            for name in names:
                if has(name) is None:
                    missing.append(name)
                else:
                    found[name] = name
    return found, missing, doubled
