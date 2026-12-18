# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Claude Seatbelt preflight, profiles and private host-authorized attempts.

The owner must control the adapter environment, settings, installation and all input
directories. Require stable local filesystem identities and no concurrent external
writers. A fresh scan per attempt can detect existing aliases and some replacements.
It cannot pin every descendant or enforce restrictions on links created after a scan.
"""
import math
import os
import re
import secrets
import select
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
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
           workspace_parent=None, deadline=None, expected=None):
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
        if expected is not None and settings != expected:
            raise Refused("Seatbelt settings differ from the authorized call")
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


# Keep startup exceptions identical in both modes. These two reads were needed for
# Claude Code --version and --help respectively. No whole system data directory.
_OFFLINE = """(version 1)
(deny default)
(import "dyld-support.sb")
(deny network* mach-lookup file-link)
(allow process-fork)
(allow file-read* file-map-executable process-exec (literal (param "TOOL")) (literal "/bin/bash"))
(allow file-read-metadata (literal "/tmp") (literal "/var"))
(allow sysctl-read (sysctl-name "hw.pagesize_compat"))
(allow file-read-data file-read-metadata (literal "/usr/share/icu/icudt78l.dat"))
"""


@contextmanager
def _layout():
    """Own one attempt. The workspace and any role answer directory belong to the caller."""
    parent = _physical(session.private())
    _parents(parent)
    if not shutil.rmtree.avoids_symlink_attacks:
        raise Refused("Seatbelt needs descriptor-relative cleanup")
    fd = _open_directory(parent, None)
    try:
        root = Path(tempfile.mkdtemp(prefix="seatbelt-", dir=parent))
        identity = root.lstat()
        try:
            layout = {name: root / name for name in ("home", "tmp", "proof")}
            for path in layout.values():
                path.mkdir(mode=0o700)
            yield layout
        finally:
            try:
                current = os.stat(root.name, dir_fd=fd, follow_symlinks=False)
                if not os.path.samestat(identity, current):
                    raise Refused("Seatbelt attempt directory was replaced")
                shutil.rmtree(root.name, dir_fd=fd)
                try:
                    os.stat(root.name, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise Refused("Seatbelt attempt directory remains after cleanup")
            except OSError:
                raise Refused("Seatbelt attempt cleanup failed") from None
    finally:
        os.close(fd)


def _profile(paths, layout, *, frozen=(), outbound_tcp=False):
    """Render only validated, admitted roots. Path bytes never enter the policy source."""
    parameters = {}
    rules = [_OFFLINE]
    if type(outbound_tcp) is not bool:
        raise Refused("Invalid Seatbelt network authorization")
    if outbound_tcp:
        # Includes loopback and private services. No destination, TLS or content filter.
        rules.append('(allow network-outbound (remote tcp "*:*"))')
        # Darwin's resolver uses this Unix socket. It also supports DNS-SD.
        rules.append('(allow network-outbound (literal "/private/var/run/mDNSResponder"))')

    def bind(name, path):
        if "\x00" in str(path) or path != _physical(path):
            raise Refused("Seatbelt parameters must be physical paths")
        parameters[name] = str(path)
        rules.append(f'(allow file-read-metadata file-test-existence (path-ancestors (param "{name}")))')

    def grant(name, path, writable, exclusions=()):
        bind(name, path)
        kind = "subpath" if path.is_dir() else "literal"
        rules.append(f'(allow file-read* ({kind} (param "{name}")))')
        if writable:
            if kind != "subpath":
                raise Refused("Seatbelt write grants require directories")
            # Exclude protected children in the allow filter itself. A later wildcard
            # file-write* denial did not override a specific file-write-data grant.
            filters = [f'(subpath (param "{name}"))', f'(require-not (literal (param "{name}")))']
            filters.extend(f'(require-not (subpath (param "{key}")))' for key in exclusions)
            rules.append('(allow file-write-create file-write-data file-write-unlink (require-all '
                         + " ".join(filters) + '))')

    bind("TOOL", paths.cli_real)
    exclusions = []
    for number, root in enumerate(frozen):
        # A mutable intermediate directory could be renamed around a deeper constraint.
        if root.parent != paths.workspace:
            raise Refused("Frozen Seatbelt inputs must be direct workspace children")
        exclusions.append(f"FROZEN{number}")
        bind(exclusions[-1], root)
    grant("WORK", paths.workspace, paths.writable, exclusions)
    grant("HOME", layout["home"], True)
    grant("TMP", layout["tmp"], True)
    if paths.handoff:
        grant("ANSWER", paths.handoff, True)
    for number, root in enumerate(dict.fromkeys((*paths.exposed, *paths.shown))):
        grant(f"READ{number}", root, False)
    return "\n".join(rules) + "\n", parameters


def _environment(layout):
    home, tmp = str(layout["home"]), str(layout["tmp"])
    return {"HOME": home, "TMPDIR": tmp, "TMP": tmp, "TEMP": tmp, "PATH": "/bin", "LC_ALL": "C"}


def _prefix(paths, layout, identities, *, frozen=(), outbound_tcp=False):
    """Create one private profile. The caller owns the layout and rechecks before each use."""
    launcher = Path(program())
    _remember(launcher, launcher.lstat(), identities)
    shell = Path("/bin/bash")
    if shell.lstat().st_uid != 0 or _executable(shell, (), identities) != shell:
        raise Refused("Seatbelt needs the trusted system shell")
    for root in (paths.cli_real, paths.workspace, *paths.exposed, *paths.shown, paths.handoff,
                 layout["home"], layout["tmp"]):
        if root is not None and root not in identities:
            raise Refused("Seatbelt grant was not inspected")
    _recheck(identities)
    _storage(paths, layout, identities)
    frozen = tuple(frozen)
    text, parameters = _profile(paths, layout, frozen=frozen, outbound_tcp=outbound_tcp)
    for root in frozen:
        _remember(root, root.lstat(), identities)
    root = layout["home"].parent
    profile = root / "profile.sb"
    argv = [str(launcher), "-f", str(profile)]
    for name, value in parameters.items():
        argv.extend(("-D", name + "=" + value))
    # Reserve half the kernel budget for environment, pointers and the fixed probe command.
    if sum(len(os.fsencode(arg)) + 1 for arg in argv) > os.sysconf("SC_ARG_MAX") // 2:
        raise Refused("Seatbelt parameters exceed the startup budget")
    fd = os.open(profile, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(text)
        stream.flush()
        _remember(profile, os.fstat(fd), identities)
    # APFS counts the new regular file in the directory's link count too.
    current = root.lstat()
    if (_stamp(current)[:5] != identities[root][:5]
            or set(root.iterdir()) != {layout["home"], layout["tmp"], layout["proof"], profile}):
        raise Refused("Seatbelt attempt changed while preparing its profile")
    identities[root] = _stamp(current)
    _recheck(identities)
    return argv


_CASES = b"workspace frozen dependency private aliases child shell storage profile link rename symlink ipc handoff"


def _verify_proof(reply, nonce, paths, layout, identities, repeated, *, outbound_tcp=False):
    """Require a fresh challenge under this policy, then re-admission of the same inputs."""
    cases = _CASES + (b" tcp4 tcp6 child-tcp udp-denied" if outbound_tcp else b"")
    if type(reply) is not bytes or len(nonce) != 32 or reply != nonce + b" " + cases + b"\n":
        raise Refused("Incomplete Seatbelt proof")
    again, fresh = repeated
    if again != paths or any(any(path.iterdir()) for path in (layout["home"], layout["tmp"])):
        raise Refused("Seatbelt proof left changed inputs or scratch files")
    # Create/remove controls change timestamps on writable directories. Only refresh
    # those stamps after a full rescan, retaining identity, ownership, mode and link count.
    checked = identities.copy()
    for root in (layout["home"], layout["tmp"], paths.workspace if paths.writable else None, paths.handoff):
        if root is not None and fresh[root][:6] == identities[root][:6]:
            checked[root] = fresh[root]
    _recheck(checked)
    return checked


@contextmanager
def _delivery(paths, layout, identities, *, reply, nonce, repeated, key_file, authorized, deadline,
              network="offline", approval=None):
    """One host-authorized handoff. No adapter setting enables this.

    The owner supplies the external file through the trusted caller. Never read the key
    before a fresh proof or put its value in settings, the profile, or a worker request.
    """
    native = type(approval) is _Approval and approval.native_auth is True
    if not native and authorized is not True:
        raise Refused("Seatbelt API key use requires explicit owner authorization")
    if approval is None:
        if network != "offline":
            raise Refused("Only offline Seatbelt qualification is available without an owner grant")
    elif (type(approval) is not _Approval or not approval.valid_auth()
          or network != ("offline" if native else "outbound-tcp")
          or approval.authorize_key is not authorized or approval.key_file != key_file
          or not approval._used.locked() or deadline > approval.deadline):
        raise Refused("Missing Seatbelt owner authorization")
    # Never silently bypass a required proxy, change the billing route or disable TLS checks.
    unsupported = {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "ANTHROPIC_BASE_URL",
                   "ANTHROPIC_CUSTOM_HEADERS", "NODE_EXTRA_CA_CERTS", "NODE_TLS_REJECT_UNAUTHORIZED",
                   "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CLAUDE_CODE_USE_BEDROCK",
                   "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "ANTHROPIC_PROFILE"}
    if any(name.upper() in unsupported and value for name, value in os.environ.items()):
        raise Refused("Seatbelt proxy, endpoint or TLS override is not qualified")
    _budget(deadline)
    checked = _verify_proof(reply, nonce, paths, layout, identities, repeated, outbound_tcp=network == "outbound-tcp")
    env = _environment(layout)
    env.update(CLAUDE_CONFIG_DIR=str(layout["home"] / ".claude"), CLAUDE_CODE_TMPDIR=env["TMPDIR"],
               CLAUDE_CODE_SAFE_MODE="1",
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_SUBPROCESS_ENV_SCRUB="1")
    try:
        if not native:
            env["ANTHROPIC_API_KEY"] = _api_key(paths, checked, key_file, approval, deadline)
        _budget(deadline)
        _recheck(checked)
        yield checked, env
    finally:
        # Remove references on cancellation and failure too. Python cannot promise memory erasure.
        env.clear()


def _api_key(paths, checked, key_file, approval, deadline):
    from . import _claude_login

    # The caller must have protected the dedicated owner directory in both scans,
    # before even the credential-free probe could have read a key through a broad grant.
    if not isinstance(key_file, Path) or key_file.parent not in paths.covered:
        raise Refused("Seatbelt credential directory was not protected during admission")
    protected = (*checked, *paths.kept, *paths.private, *paths.hidden, paths.adapters,
                 Path.home() / "Library/Keychains", *(p for p in paths.covered if p != key_file.parent))
    try:
        if (key_file != _physical(key_file) or any(_overlap(key_file, root) for root in protected)
                or paths.records and _overlap(key_file, paths.records)):
            raise ValueError
    except (OSError, ValueError, RuntimeError):
        raise Refused("Seatbelt credential source is unavailable or overlaps session storage") from None
    _budget(deadline)
    key = _claude_login._seatbelt_api_key(key_file)
    # A test callback cannot qualify a production key.
    if ((approval is None or type(approval.verify) is not _ControllerProbe)
            and not re.fullmatch(r"synthetic-[0-9a-f]{32}", key)):
        raise Refused("Seatbelt fixture delivery accepts only a synthetic marker")
    return key


@dataclass(frozen=True, slots=True, kw_only=True)
class _ControllerProbe:
    """Owner-pinned verifier for the fixed, disposable controller smoke layout only.

    Never give the agent permission to execute the verifier. First check the actual
    launcher with the already admitted system shell. The separate native verifier
    installs the same profile bytes and parameters on itself before testing them.
    """
    binary: Path
    sha256: str
    cli_sha256: str
    marker: bytes

    def __call__(self, paths, layout, prefix, identities, deadline, nonce, ports, *, offline=False):
        work = paths.workspace
        root = work.parent
        profile = layout["home"].parent / "profile.sb"
        if (paths.writable or paths.handoff or paths.shown or paths.exposed != (root / "dep",)
                or paths.records != root / "records" or not {root / "private", root / "peer"} <= set(paths.hidden)
                or not re.fullmatch(b"[0-9a-f]{32}", self.marker) or not root.is_relative_to("/private/tmp")
                or root.stat().st_uid != os.getuid() or stat.S_IMODE(root.stat().st_mode) != 0o700):
            raise Refused("Unexpected Seatbelt controller fixture")
        forbidden = (root, paths.cli_real, paths.adapters, *paths.private, *paths.kept, *paths.covered, *paths.hidden)
        if (self.binary != _physical(self.binary) or _executable(self.binary, forbidden, identities) != self.binary
                or records.file_sha256(self.binary) != self.sha256
                or records.file_sha256(paths.cli_real) != self.cli_sha256):
            raise Refused("Unrecognized Seatbelt verifier or Claude executable")
        text, parameters = _profile(paths, layout, frozen=(work / "frozen",), outbound_tcp=not offline)
        expected = [program(), "-f", str(profile)]
        for name, value in parameters.items():
            expected.extend(("-D", name + "=" + value))
        if tuple(expected) != prefix or profile.read_bytes() != text.encode("ascii"):
            raise Refused("Seatbelt probe and launch policy differ")
        alias = Path("/tmp") / root.relative_to("/private/tmp") / "private/source"
        markers = ("private/source", "private/tests", "private/credential", "private/state",
                   "peer/secret", "records/log", "dep/data")
        for path in (work / "visible", work / "frozen/data", *(root / name for name in markers)):
            info = path.lstat()
            if path != _physical(path) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != 32:
                raise Refused("Missing Seatbelt canary")
            _remember(path, info, identities)
        if not alias.samefile(root / "private/source") or not (root / "private/broker").is_socket():
            raise Refused("Missing Seatbelt alias or IPC fixture")
        (layout["proof"] / "secret").write_bytes(self.marker)

        def run(argv, cwd):
            _recheck(identities)
            _budget(deadline)
            with subprocess.Popen(argv, cwd=cwd, env=_environment(layout), close_fds=True, start_new_session=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
                try:
                    reply, _ = child.communicate(self.marker, timeout=max(0, deadline - time.monotonic()))
                    if child.returncode:
                        raise Refused("Seatbelt controller verifier failed")
                    return reply
                finally:
                    from . import _claude_stream
                    _claude_stream._stop(child)

        check = 'IFS= read -r -n 32 x < visible && [[ $x = "$1" ]] && ! ( : < ../private/source ) && printf ok'
        if run([*prefix, "/bin/bash", "--noprofile", "--norc", "-c", check, "probe", self.marker], work) != b"ok":
            raise Refused("Seatbelt launcher proof failed")
        with ExitStack() as stack:
            udp = []
            for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
                server = stack.enter_context(socket.socket(family, socket.SOCK_DGRAM))
                server.bind((address, 0))
                udp.append(server)
            arguments = [part for pair in parameters.items() for part in pair]
            mode = ["--offline"] if offline else []
            reply = run([self.binary, *mode, text, work, paths.cli_real, alias, *map(str, ports),
                         *(str(s.getsockname()[1]) for s in udp), nonce, *arguments], "/")
            if select.select(udp, [], [], 0)[0]:
                raise Refused("Seatbelt allowed unexpected UDP traffic")
        # _verify_proof rechecks the added identities after fresh admission. Only
        # the scratch directories' timestamps may change in this read-only case.
        return reply


@dataclass(frozen=True, kw_only=True, repr=False)
class _Approval:
    """In-process, single-attempt authority from the trusted host, never a job setting.

    Only the fixed controller verifier can authorize a non-fixture handoff.
    The host independently checks local traffic.
    """
    adapter: str
    workspace: Path
    settings_file: Path
    executable: Path
    model: str
    deadline: float
    max_budget_usd: float
    key_file: Path | None = None
    verify: Callable
    frozen: tuple[Path, ...] = ()
    native_auth: bool = False
    authorize_key: bool = False
    outbound_tcp: bool = False
    _used: threading.Lock = field(default_factory=threading.Lock, init=False)

    def valid_auth(self):
        """Native qualification is offline and cannot fall back to API billing."""
        if self.native_auth is True:
            return (self.adapter == "controller" and type(self.verify) is _ControllerProbe
                    and self.outbound_tcp is False and self.authorize_key is False and self.key_file is None)
        return (self.native_auth is False and self.outbound_tcp is True
                and self.authorize_key is True and isinstance(self.key_file, Path))


def _programs(settings, adapter, approval):
    """Check authority before any legacy account, interpreter or command setup."""
    if (type(approval) is not _Approval or not approval.valid_auth() or not callable(approval.verify)
            or settings["sandbox"] != "seatbelt" or adapter not in session.BLOCKS
            or approval.adapter != adapter or approval.workspace != Path.cwd().resolve()
            or not isinstance(approval.model, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", approval.model)
            or settings["model"] != approval.model or approval._used.locked()):
        raise Refused("Missing or mismatched Seatbelt owner authorization")
    for value in (approval.deadline, approval.max_budget_usd):
        if type(value) not in (float, int) or not 0 < value < math.inf:
            raise Refused("Seatbelt needs a finite deadline and positive CLI budget")
    _budget(approval.deadline)
    program()
    own = settings[adapter]
    if type(approval.verify) is _ControllerProbe:
        if adapter != "controller" or own["tools"] or approval.frozen != (approval.workspace / "frozen",):
            raise Refused("The Seatbelt smoke verifier requires a tool-free controller and frozen fixture")
    elif not own["tools"]:
        raise Refused("Tool-free Seatbelt calls require the trusted controller verifier")
    if (settings["path"] or own["path"] or own.get("base_python") or own.get("prompt_prefix")
            or adapter == "author" and own["attempts"] != 1):
        raise Refused("Unsupported Seatbelt setup or retries")
    try:
        keys = () if approval.native_auth else (approval.key_file,)
        for path in (approval.workspace, approval.settings_file, approval.executable, *keys):
            if not isinstance(path, Path) or path != _physical(path):
                raise ValueError
        if (any(_overlap(key.parent, approval.settings_file) for key in keys)
                or _read_settings(approval.settings_file, adapter, {}) != settings):
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise Refused("Invalid Seatbelt authorization paths or settings") from None
    return {session.CLI: str(approval.executable), "approval": approval}


def _challenge(verify, paths, layout, prefix, identities, deadline, nonce, *, offline=False):
    """Check both loopbacks. Only the pinned verifier can prove the offline policy."""
    if type(offline) is not bool or (offline and type(verify) is not _ControllerProbe):
        raise Refused("Offline controller proof requires the trusted verifier")
    try:
        with ExitStack() as stack:
            listeners = []
            for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
                server = stack.enter_context(socket.socket(family, socket.SOCK_STREAM))
                server.bind((address, 0))
                server.listen(4)
                listeners.append(server)
            ports = tuple(server.getsockname()[1] for server in listeners)
            _recheck(identities)
            _budget(deadline)
            # Carry the fixed verifier's binary and canary stamps through the final recheck.
            snapshot = identities if type(verify) is _ControllerProbe else identities.copy()
            args = paths, layout, tuple(prefix), snapshot, deadline, nonce, ports
            if offline:
                reply = verify(*args, offline=True)
                if select.select(listeners, [], [], 0)[0]:
                    raise Refused("Unexpected TCP traffic during offline Seatbelt proof")
                return reply
            reply = verify(*args)
            for server in listeners:
                for _ in range(2):
                    _budget(deadline)
                    if not select.select([server], [], [], 0)[0]:
                        raise Refused("Missing Seatbelt loopback proof")
                    server.setblocking(False)
                    with server.accept()[0] as peer:
                        peer.settimeout(max(0, min(1, deadline - time.monotonic())))
                        with peer.makefile("rb") as stream:
                            if stream.read(33) != nonce:
                                raise Refused("Incorrect Seatbelt loopback proof")
            if select.select(listeners, [], [], 0)[0]:
                raise Refused("Unexpected traffic during Seatbelt proof")
            return reply
    except Refused:
        raise
    except Exception:
        raise Refused("Seatbelt boundary proof failed") from None


def _prepare(settings, adapter, workspace, approval, handoff, covered):
    """Return the usual adapter invocation, with one absolute deadline and no retry."""
    from . import _claude_stream

    _programs(settings, adapter, approval)
    if workspace != approval.workspace or (adapter == "role") != (handoff is not None):
        raise Refused("Seatbelt workspace or handoff mismatch")

    def invoke(text, log, seconds, *, grace=20):
        if not approval._used.acquire(blocking=False):
            raise Refused("Seatbelt owner authorization already consumed")
        deadline = approval.deadline
        if seconds is not None:
            deadline = min(deadline, time.monotonic() + seconds)
        native = approval.native_auth
        protected = (*covered, log.parent) if native else (*covered, approval.key_file.parent, log.parent)

        def admit():
            paths, identities = _admit(approval.settings_file, adapter, workspace, layout,
                                       handoff=handoff, covered=protected, deadline=deadline, expected=settings)
            if paths.cli_real != approval.executable:
                raise Refused("Seatbelt executable differs from owner approval")
            return paths, identities

        with _layout() as layout:
            paths, identities = admit()
            prefix = _prefix(paths, layout, identities, frozen=approval.frozen, outbound_tcp=approval.outbound_tcp)
            if not prefix or prefix[:3] != [program(), "-f", str(layout["home"].parent / "profile.sb")]:
                raise Refused("Missing trusted Seatbelt command prefix")
            command = session._headless(settings, settings[adapter]["tools"], {session.CLI: str(paths.cli_real)})
            command += ["--restricted", "--input-format", "stream-json"] if native else ["--bare"]
            command += ["--max-turns", "1", "--max-budget-usd", str(approval.max_budget_usd)]
            nonce = secrets.token_hex(16).encode()
            reply = _challenge(approval.verify, paths, layout, prefix, identities, deadline, nonce, offline=native)
            with _delivery(paths, layout, identities, reply=reply, nonce=nonce, repeated=admit(),
                           authorized=approval.authorize_key, key_file=approval.key_file, deadline=deadline,
                           network="offline" if native else "outbound-tcp", approval=approval) as (checked, env):
                _recheck(checked)
                plan = None
                if native:
                    plan = _claude_stream._native_plan(prefix, paths.cli_real, workspace, env, deadline)
                    # The status process had writable scratch. Rescan before starting headless.
                    if admit()[0] != paths:
                        raise Refused("Seatbelt inputs changed during native Claude status check")
                    _recheck(checked)
                return _claude_stream.run([*prefix, *command], workspace, text, log, env, deadline,
                                          adapter, approval.model, handoff, type(approval.verify) is _ControllerProbe, plan)

    return invoke
