# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Claude Seatbelt preflight. No profile, credential handling or session execution.

The owner must control the adapter environment, settings, installation and all input
directories. Require stable local filesystem identities and no concurrent external
writers. A fresh scan per attempt can detect existing aliases and some replacements.
It cannot pin every descendant or enforce restrictions on links created after a scan.
"""
import os
import shutil
import stat
import struct
import sys
import time
import unicodedata
from pathlib import Path

from .. import confinement, dependencies, records
from . import _claude_session as session
from ._claude_session import Refused


def program() -> str:
    """Check the system path. Its presence alone says nothing about what a profile enforces."""
    if sys.platform != "darwin":
        raise Refused("The Seatbelt sandbox requires macOS on the machine running the Claude adapter")
    launcher = Path("/usr/bin/sandbox-exec")
    try:
        # Never follow a redirect or take a substitute from the adapter's PATH.
        for path in (*reversed(launcher.parents), launcher):
            status = os.lstat(path)
            kind = stat.S_ISREG if path == launcher else stat.S_ISDIR
            if not kind(status.st_mode) or status.st_uid != 0 or status.st_mode & 0o022:
                raise Refused("The Seatbelt launcher " + str(launcher) + " must be a trusted system executable")
        if not os.access(launcher, os.X_OK):
            raise Refused("The Seatbelt launcher " + str(launcher) + " is not executable")
    except OSError as error:
        raise Refused(f"The Seatbelt launcher {launcher} is unavailable ({type(error).__name__})") from None
    return str(launcher)


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _remember(path, info, identities):
    stamp = _stamp(info)
    if not info.st_ino or identities.setdefault(path, stamp) != stamp:
        raise Refused("Seatbelt input changed during inspection")


def _recheck(identities):
    """Repeat immediately before use. Compare only the named roots and trusted files."""
    try:
        for path, stamp in identities.items():
            if _stamp(path.lstat()) != stamp:
                raise Refused("Seatbelt input changed after inspection")
    except OSError:
        raise Refused("Seatbelt input cannot be rechecked") from None


def _physical(value, *, missing=False):
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or records.redirected(path):
        raise Refused("Seatbelt requires absolute paths without redirects")
    str(path).encode("utf-8", "strict")
    try:
        return path.resolve(strict=True)
    except FileNotFoundError:
        if not missing:
            raise
        return path.resolve()


def _brew_directory(path, gid):
    # Homebrew makes bin and Cellar group-writable by local administrators.
    if sys.platform == "darwin" and path.parts[:3] in (("/", "opt", "homebrew"), ("/", "usr", "local")):
        import grp
        try:
            return gid == grp.getgrnam("admin").gr_gid
        except KeyError:
            pass
    return False


def _trusted(path, info):
    if info.st_uid not in (0, os.getuid()):
        raise Refused("Unexpected owner of a Seatbelt input")
    mode = info.st_mode
    if stat.S_ISDIR(mode):
        if info.st_uid == 0 and mode & stat.S_ISVTX and path in (Path("/tmp"), Path("/private/tmp")):
            return
        if not mode & 0o002 and mode & 0o020 and _brew_directory(path, info.st_gid):
            return
    if not stat.S_ISLNK(mode) and mode & 0o022:
        raise Refused("Seatbelt input is writable by another account")


def _parents(path):
    for parent in reversed(path.parents):
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise Refused("Redirected Seatbelt input directory")
        _trusted(parent, info)


def _read_settings(path, adapter, identities):
    """Bounded, read-only planner input. The adapter reads it again for admission."""
    if os.name != "posix" or adapter not in session.BLOCKS:
        raise Refused("Unsupported Seatbelt adapter or platform")
    path = _physical(path)
    _parents(path)
    info = path.lstat()
    _trusted(path, info)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > records.MAX_RECORD_BYTES:
        raise Refused("Seatbelt requires an independent regular settings file")
    _remember(path, info, identities)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        _remember(path, os.fstat(stream.fileno()), identities)
        data = stream.read(records.MAX_RECORD_BYTES + 1)
        _remember(path, os.fstat(stream.fileno()), identities)
    if len(data) != info.st_size:
        raise Refused("Seatbelt settings changed during inspection")
    value = records.loads_strict(data.decode("utf-8"))
    settings = session._settings(value, adapter)
    # The shared legacy parser normalizes '..' lexically. Never admit a different physical path.
    for block in (value, value.get(adapter, {})):
        for key in ("hide", "expose", "path", "prompt_prefix", "record_dir", "dependencies", "base_python"):
            paths = block.get(key) or []
            if any(".." in Path(item).parts for item in ([paths] if isinstance(paths, str) else paths)):
                raise Refused("Parent traversal in Seatbelt settings")
    return settings


def _native(fd, size):
    """Recognize thin and universal 64-bit Mac executable headers. No signature or loader proof."""
    def thin(offset, length, expected=None):
        if length < 32 or offset + length > size:
            return False
        magic, cpu, _, kind, count, commands, _, _ = struct.unpack("<8I", os.pread(fd, 32, offset))
        return (magic == 0xfeedfacf and cpu in (0x01000007, 0x0100000c) and expected in (None, cpu)
                and kind == 2 and 0 < 8 * count <= commands <= length - 32)

    if thin(0, size):
        return True
    if size < 8:
        return False
    magic, count = struct.unpack(">II", os.pread(fd, 8, 0))
    if magic != 0xcafebabe or not 1 <= count <= 16:
        return False
    for i in range(count):
        cpu, _, offset, length, _ = struct.unpack(">5I", os.pread(fd, 20, 8 + i * 20))
        if offset < 8 + count * 20 or not thin(offset, length, cpu):
            return False
    return True


def _executable(path, forbidden, identities):
    """Follow installation links one component at a time, checking intermediate owners too."""
    if not path.is_absolute() or ".." in path.parts:
        raise Refused("Seatbelt requires an absolute executable path")
    here, pending, links = Path("/"), list(reversed(path.parts[1:])), 0
    while pending:
        part = pending.pop()
        if part == "..":
            here = here.parent
            continue
        here /= part
        if any(_inside(here, root) for root in forbidden):
            raise Refused("Seatbelt executable crosses a protected or session-controlled path")
        info = here.lstat()
        _trusted(here, info)
        if stat.S_ISLNK(info.st_mode):
            links += 1
            if links > 32:
                raise Refused("Too many links in a Seatbelt executable path")
            _remember(here, info, identities)
            target = here.readlink()
            here = Path("/") if target.is_absolute() else here.parent
            pending.extend(reversed(target.parts[1:] if target.is_absolute() else target.parts))
        elif not stat.S_ISDIR(info.st_mode):
            if pending or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not os.access(here, os.X_OK):
                break
            _remember(here, info, identities)
            fd = os.open(here, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                _remember(here, os.fstat(fd), identities)
                if _native(fd, info.st_size):
                    return here
            finally:
                os.close(fd)
            break
    raise Refused("Seatbelt requires an independent native executable")


def _runtime(paths, settings, adapter, forbidden, identities):
    binaries = [paths.cli, Path(sys.executable)]
    if adapter == "author" and settings["author"]["base_python"]:
        binaries.append(Path(settings["author"]["base_python"]))
    resolved = tuple(_executable(path, forbidden, identities) for path in binaries)
    if resolved[:2] != (paths.cli_real, paths.interpreter):
        raise Refused("Seatbelt executable resolution changed")
    return (*binaries, *resolved)


def _author_dependencies(own):
    """Only the named directory. A link in it cannot authorize another package location."""
    from .claude_author import STARTUP_HOOKS
    root = _physical(own["dependencies"])
    if not root.is_dir():
        raise Refused("Seatbelt requires an ordinary dependency directory")
    for name in (*own["forbidden_in_dependencies"], *STARTUP_HOOKS):
        try:
            (root / name).lstat()
        except FileNotFoundError:
            continue
        raise Refused("Seatbelt dependencies contain a forbidden module or startup hook")
    return root


def _inside(path, root):
    """Conservative exclusion only. Never grant access from a folded spelling."""
    if path.is_relative_to(root):
        return True
    if len(path.parts) < len(root.parts):
        return False
    prefix = Path(*path.parts[:len(root.parts)])
    if unicodedata.normalize("NFD", str(prefix)).casefold() == unicodedata.normalize("NFD", str(root)).casefold():
        return True
    try:
        return prefix.samefile(root)
    except (FileNotFoundError, NotADirectoryError):
        return False


def _overlap(path, root):
    return _inside(path, root) or _inside(root, path)


def _budget(deadline):
    if time.monotonic() >= deadline:
        raise Refused("Seatbelt filesystem inspection exceeded its deadline")


def _open_directory(path, parent):
    """Open each component of an absolute physical root without following redirects."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    if parent is not None:
        return os.open(path.name, flags, dir_fd=parent)
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            previous, fd = fd, os.open(part, flags, dir_fd=fd)
            os.close(previous)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _inspect_tree(root, *, deadline, targets=()):
    """Stream every entry through directory descriptors, including caches and dotfiles.

    Never walk through a link. Its final target must already have an independent grant.
    """
    first = root.lstat()
    _parents(root)

    def visit(path, info, parent=None):
        _budget(deadline)
        if not info.st_ino or info.st_dev != first.st_dev:
            raise Refused("Unsupported identity or mount inside a Seatbelt input")
        _trusted(path, info)
        name = path if parent is None else path.name
        mode = info.st_mode
        if stat.S_ISLNK(mode):
            if parent is None or info.st_nlink != 1:
                raise Refused("Unexpected Seatbelt input link")
            raw = os.readlink(name, dir_fd=parent)
            direct = Path(os.path.normpath(path.parent / raw))
            allowed = (root, *targets)
            if not any(direct.is_relative_to(place) for place in allowed):
                raise Refused("Seatbelt link leaves its authorized inputs")
            target = path.resolve(strict=True)
            if target in path.parents or not any(target.is_relative_to(place) for place in allowed):
                raise Refused("Seatbelt input link is cyclic or leaves its authorized inputs")
            if _stamp(os.stat(name, dir_fd=parent, follow_symlinks=False)) != _stamp(info):
                raise Refused("Seatbelt input link changed")
            return
        directory = stat.S_ISDIR(mode)
        if not directory and (not stat.S_ISREG(mode) or info.st_nlink != 1):
            raise Refused("Seatbelt requires ordinary files without shared links")
        access = os.R_OK | (os.X_OK if directory else 0)
        if not mode & 0o444 or not os.access(name, access, dir_fd=parent, follow_symlinks=False):
            raise Refused("Unreadable Seatbelt input")
        if not directory:
            return
        fd = _open_directory(path, parent)
        try:
            if _stamp(os.fstat(fd)) != _stamp(info):
                raise Refused("Seatbelt directory was replaced")
            with os.scandir(fd) as entries:
                for entry in entries:
                    entry.name.encode("utf-8", "strict")
                    child = os.stat(entry.name, dir_fd=fd, follow_symlinks=False)
                    visit(path / entry.name, child, fd)
            if _stamp(os.fstat(fd)) != _stamp(info):
                raise Refused("Seatbelt directory changed during inspection")
        finally:
            os.close(fd)

    visit(root, first)


def _storage(paths, layout, identities):
    home, tmp = (_physical(layout[key]) for key in ("home", "tmp"))
    attempt = home.parent
    if (tmp.parent != attempt or home == tmp or attempt.parent != paths.adapters
            or paths.handoff and (paths.handoff.parent != paths.adapters or paths.handoff == attempt)):
        raise Refused("Seatbelt requires separate private session directories")
    owned = (home, tmp) + ((paths.handoff,) if paths.handoff else ())
    for path in (paths.adapters, attempt, *owned):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise Refused("Seatbelt session directories must be private to this account")
        _remember(path, info, identities)
    return owned


def _grants(paths, owned, settings_file, workspace_parent):
    protected = (*paths.covered, settings_file, Path.home() / "Library/Keychains")
    if paths.records:
        protected += (paths.records,)
    readonly = tuple(dict.fromkeys((*paths.exposed, *paths.shown)))
    grants = (paths.workspace, *owned, *readonly)
    for index, root in enumerate(grants):
        if any(_overlap(root, other) for other in grants[:index]):
            raise Refused("Overlapping Seatbelt grants")
        if any(_inside(broad, root) for broad in (Path.home(), *paths.temporary, paths.adapters)):
            raise Refused("Seatbelt grant is too broad")
        withheld = (path for path in paths.kept if path != paths.adapters or root not in owned)
        if any(_overlap(root, secret) for secret in (*protected, *withheld)):
            raise Refused("Seatbelt grant overlaps protected storage")
        for private in paths.private:
            if root == paths.workspace and private == workspace_parent and private in root.parents:
                continue
            if _overlap(root, private):
                raise Refused("Seatbelt grant overlaps harness-private storage")
        for hidden in paths.hidden:
            if (root == paths.workspace or root in paths.exposed) and hidden in root.parents:
                continue
            if _overlap(root, hidden):
                raise Refused("Seatbelt grant overlaps a hidden input")
    return readonly, (*protected, *paths.kept)


def _admit(settings_file, adapter, workspace, layout, *, shown=(), handoff=None, covered=(),
           workspace_parent=None, deadline=None):
    """Inspect one attempt without launching it. Layout and workspace authority come from the host.

    The caller supplies fresh private directories, a specific workspace exception if required,
    and only independently authorized read-only inputs in shown. Never reuse a successful scan.
    """
    try:
        limit = time.monotonic() + 30
        deadline = limit if deadline is None else min(limit, deadline)
        _budget(deadline)
        identities = {}
        settings_file = _physical(settings_file)
        workspace = _physical(workspace)
        if _overlap(settings_file, workspace):
            raise Refused("Seatbelt settings must be outside the workspace")
        settings = _read_settings(settings_file, adapter, identities)
        if settings["sandbox"] != "seatbelt" or (adapter == "role") != (handoff is not None):
            raise Refused("Wrong backend or handoff for Seatbelt admission")
        if records.loads_strict(os.environ.get(dependencies.SESSION, "[]")) != []:
            raise Refused("Seatbelt does not support mapped dependencies")
        if confinement.misnamed():
            raise Refused("Invalid private paths in Seatbelt input")
        search = [item for item in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(item)]
        cli = shutil.which(session.CLI, path=os.pathsep.join(search)) if search else None
        if not cli:
            raise Refused("No Claude executable on the trusted adapter PATH")
        settings["hide"] = [_physical(path, missing=True) for path in settings["hide"]]
        settings["expose"] = [_physical(path) for path in settings["expose"]]
        if settings["record_dir"]:
            settings["record_dir"] = _physical(settings["record_dir"], missing=True)
        if workspace_parent is not None:
            workspace_parent = _physical(workspace_parent)
        shown = tuple(map(_physical, shown))
        if adapter == "author" and settings["author"]["dependencies"]:
            shown += (_author_dependencies(settings["author"]),)
        _physical(confinement.adapters())
        paths = session._paths_for_session(
            settings, workspace, {session.CLI: cli}, writable=adapter != "controller",
            shown=shown, handoff=_physical(handoff) if handoff is not None else None,
            covered=tuple(_physical(item, missing=True) for item in covered))
        if not paths.workspace.is_dir():
            raise Refused("Seatbelt requires an ordinary workspace directory")
        owned = _storage(paths, layout, identities)
        readonly, protected = _grants(paths, owned, settings_file, workspace_parent)
        forbidden = (paths.workspace, *paths.private, *paths.hidden, *protected)
        runtime = _runtime(paths, settings, adapter, forbidden, identities)
        for item in settings[adapter].get("prompt_prefix", ()):
            prefix = _physical(item)
            if any(_inside(prefix, root) for root in forbidden):
                raise Refused("Seatbelt prompt prefix crosses a protected or session-controlled path")
            _parents(prefix)
            info = prefix.lstat()
            _trusted(prefix, info)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not os.access(prefix, os.R_OK):
                raise Refused("Seatbelt prompt prefixes must be independent readable files")
            _remember(prefix, info, identities)
        for item in settings["path"] + settings[adapter]["path"]:
            directory = _physical(item)
            if not directory.is_dir() or not any(directory.is_relative_to(root) for root in readonly):
                raise Refused("Seatbelt search paths require an authorized read-only directory")
        for root in (paths.workspace, *readonly, *owned):
            _remember(root, root.lstat(), identities)
            targets = () if root in owned else (*readonly, *runtime)
            _inspect_tree(root, deadline=deadline, targets=targets)
        _recheck(identities)
        _budget(deadline)
        return paths, identities
    except Refused:
        raise
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, struct.error) as error:
        raise Refused(f"Cannot establish Seatbelt input provenance ({type(error).__name__})") from None
