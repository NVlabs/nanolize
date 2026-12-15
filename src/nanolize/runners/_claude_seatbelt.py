# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Claude Seatbelt preflight and offline profile construction. No session execution.

The owner must control the adapter environment, settings, installation and all input
directories. Require stable local filesystem identities and no concurrent external
writers. A fresh scan per attempt can detect existing aliases and some replacements.
It cannot pin every descendant or enforce restrictions on links created after a scan.
"""
import os
import re
import shutil
import stat
import struct
import sys
import tempfile
import time
import unicodedata
from contextlib import contextmanager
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


# Only the offline test harness runs this profile. No Python, package tree, model access
# or general purpose host filesystem grants. Unknown policy operations must fail startup.
_OFFLINE = """(version 1)
(deny default)
(import "dyld-support.sb")
(deny network* mach-lookup file-link)
(allow process-fork)
(allow file-read* file-map-executable process-exec (literal (param "TOOL")) (literal "/bin/bash"))
(allow file-read-metadata (literal "/tmp") (literal "/var"))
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


def _profile(paths, layout, *, frozen=()):
    """Render only validated, admitted roots. Path bytes never enter the policy source."""
    parameters = {}
    rules = [_OFFLINE]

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


def _prefix(paths, layout, identities, *, frozen=()):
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
    text, parameters = _profile(paths, layout, frozen=frozen)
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


def _verify_proof(reply, nonce, paths, layout, identities, repeated):
    """Accept exactly one complete offline proof followed by fresh admission of the same inputs.

    Only the test harness invokes the fixed local probe. This never authorizes a Claude command.
    """
    if len(nonce) != 32 or reply != nonce + b" " + _CASES + b"\n":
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
              network="offline"):
    """One host-authorized handoff to the offline canary. No adapter setting enables this.

    The owner supplies the external file through the trusted caller. Never read the key
    before a fresh proof or put its value in settings, the profile, or a worker request.
    """
    from . import _claude_login

    if authorized is not True:
        raise Refused("Seatbelt API key use requires explicit owner authorization")
    if network != "offline":
        raise Refused("Only offline Seatbelt qualification is available")
    # Never silently bypass a required proxy, change the billing route or disable TLS checks.
    unsupported = {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "ANTHROPIC_BASE_URL",
                   "ANTHROPIC_CUSTOM_HEADERS", "NODE_EXTRA_CA_CERTS", "NODE_TLS_REJECT_UNAUTHORIZED",
                   "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE"}
    if any(name.upper() in unsupported and value for name, value in os.environ.items()):
        raise Refused("Seatbelt proxy, endpoint or TLS override is not qualified")
    _budget(deadline)
    checked = _verify_proof(reply, nonce, paths, layout, identities, repeated)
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
    env = _environment(layout)
    env.update(CLAUDE_CONFIG_DIR=str(layout["home"] / ".claude"), CLAUDE_CODE_SAFE_MODE="1",
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_SUBPROCESS_ENV_SCRUB="1")
    try:
        _budget(deadline)
        env["ANTHROPIC_API_KEY"] = _claude_login._seatbelt_api_key(key_file)
        # A test fixture format, never a validator for actual Anthropic credentials.
        if not re.fullmatch(r"synthetic-[0-9a-f]{32}", env["ANTHROPIC_API_KEY"]):
            raise Refused("Offline Seatbelt delivery accepts only a synthetic marker")
        _budget(deadline)
        _recheck(checked)
        yield checked, env
    finally:
        # Remove references on cancellation and failure too. Python cannot promise memory erasure.
        env.clear()
