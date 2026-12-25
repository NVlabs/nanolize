# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The account's Antigravity CLI login, for an isolated session of the agy adapters.

Antigravity CLI keeps a user OAuth login either in one file under ``~/.gemini/antigravity-cli/``
(LOGIN) or, on newer releases, in the operating system keyring under service ``gemini`` and
account ``antigravity`` (or ``antigravity-unified``): a JSON envelope containing a ``token``
object with ``access_token``, ``refresh_token`` and ``expiry``. A runner session must not hold
``refresh_token``, access the host keyring, or write into the account's own ``~/.gemini/``
directory.

Each session therefore runs with its own temporary home directory and receives a file copy of
the login with refresh keys stripped (handed), which Antigravity CLI falls back to when the
keyring is unreachable inside the sandbox. While the session runs, ``Keeper`` watches the
account's real token (file and keyring, picking the freshest valid envelope) and updates the
session copy whenever it changes; when the access token is close to expiry (due), ``renew`` asks
the account's own ``agy`` binary (outside any sandbox, under a lock) to run a minimal call so
``agy`` renews its own token safely.

The copy is written through directory file descriptors opened with ``O_NOFOLLOW`` (place), so
a session cannot redirect writes via symlinks inside its own home directory.
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

from .. import confinement, records

CONFIG_TOP = ".gemini"
CONFIG_SUB = "antigravity-cli"
LOGIN = "antigravity-oauth-token"
KEYRING_SERVICE = "gemini"
KEYRING_USERS = ("antigravity", "antigravity-unified")
KEYRING_TIMEOUT = 2.0
_DBUS_MAX_MESSAGE = 1 << 20
_DBUS_ERRORS = (OSError, EOFError, ValueError, TimeoutError, IndexError, struct.error)
GIVEN = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
DUE = 295      # seconds before access token expiry to trigger renewal (strictly inside agy's 300s early-expiry window)
CLIFF = 310    # pre-startup window just above DUE where agy's ~2-3s startup could cross the 300s refresh threshold
LOOK = 10      # seconds between checks while a session runs
PAUSE = 60     # seconds before retrying a failed renewal
ASKED = 3      # renewal attempts per session before giving up
RENEWAL = 120  # seconds to wait for account agy CLI to renew
CALL = [
    "-p", "Reply with the single word: ok",
    "--model", "gemini-4-hydrogen-low",
    "--disable-slash-commands",
    "--output-format", "json",
    "--print-timeout", "60s",
]
_FRACTIONAL = re.compile(r"\.(\d{6})\d+")


def _align(pos, step):
    return (pos + step - 1) & ~(step - 1)


class _DBusEncoder:
    """Minimal little-endian D-Bus wire encoder for org.freedesktop.secrets calls."""

    def __init__(self):
        self.buf = bytearray()

    def pad(self, step):
        rem = len(self.buf) % step
        if rem:
            self.buf.extend(b"\x00" * (step - rem))

    def u8(self, value):
        self.buf.append(value & 0xFF)

    def u32(self, value):
        self.pad(4)
        self.buf.extend(struct.pack("<I", value))

    def string(self, text):
        raw = text.encode("utf-8")
        self.u32(len(raw))
        self.buf.extend(raw)
        self.buf.append(0)

    def sig(self, text):
        raw = text.encode("ascii")
        self.u8(len(raw))
        self.buf.extend(raw)
        self.buf.append(0)

    def variant_string(self, text):
        self.sig("s")
        self.string(text)

    def variant_object_path(self, path):
        self.sig("o")
        self.string(path)

    def variant_sig(self, text):
        self.sig("g")
        self.sig(text)

    def dict_ss(self, items):
        inner = _DBusEncoder()
        for key, value in items.items():
            inner.pad(8)
            inner.string(key)
            inner.string(value)
        self.u32(len(inner.buf))
        self.pad(8)
        self.buf.extend(inner.buf)


class _DBusDecoder:
    """Minimal D-Bus wire decoder for org.freedesktop.secrets replies."""

    def __init__(self, data, endian="<", pos=0):
        self.data, self.endian, self.pos = data, endian, pos

    def pad(self, step):
        self.pos = _align(self.pos, step)

    def u8(self):
        value = self.data[self.pos]
        self.pos += 1
        return value

    def u32(self):
        self.pad(4)
        (value,) = struct.unpack_from(self.endian + "I", self.data, self.pos)
        self.pos += 4
        return value

    def string(self):
        length = self.u32()
        end = self.pos + length
        text = self.data[self.pos:end].decode("utf-8")
        self.pos = end + 1
        return text

    def sig(self):
        length = self.u8()
        end = self.pos + length
        text = self.data[self.pos:end].decode("ascii")
        self.pos = end + 1
        return text

    def byte_array(self):
        length = self.u32()
        raw = self.data[self.pos:self.pos + length]
        self.pos += length
        return raw

    def skip_variant(self):
        self._skip_one(self.sig(), 0)

    def _skip_one(self, signature, idx):
        kind = signature[idx]
        if kind == "y":
            self.pos += 1
            return idx + 1
        if kind in ("b", "i", "u", "h"):
            self.u32()
            return idx + 1
        if kind in ("n", "q"):
            self.pad(2)
            self.pos += 2
            return idx + 1
        if kind in ("x", "t", "d"):
            self.pad(8)
            self.pos += 8
            return idx + 1
        if kind in ("s", "o"):
            self.string()
            return idx + 1
        if kind == "g":
            self.sig()
            return idx + 1
        if kind == "v":
            self.skip_variant()
            return idx + 1
        if kind == "a":
            length = self.u32()
            elem = signature[idx + 1]
            if elem in ("{", "(", "x", "t", "d"):
                self.pad(8)
            elif elem in ("b", "i", "u", "h", "s", "o", "a"):
                self.pad(4)
            elif elem in ("n", "q"):
                self.pad(2)
            self.pos += length
            return self._skip_signature(signature, idx + 1)
        if kind == "(":
            self.pad(8)
            cur = idx + 1
            while cur < len(signature) and signature[cur] != ")":
                cur = self._skip_one(signature, cur)
            return cur + 1
        raise ValueError(kind)

    @staticmethod
    def _skip_signature(signature, idx):
        kind = signature[idx]
        if kind == "a":
            return _DBusDecoder._skip_signature(signature, idx + 1)
        if kind in ("(", "{"):
            close = ")" if kind == "(" else "}"
            depth, cur = 1, idx + 1
            while cur < len(signature) and depth:
                if signature[cur] == kind:
                    depth += 1
                elif signature[cur] == close:
                    depth -= 1
                cur += 1
            return cur
        return idx + 1


def _unix_targets(address):
    for entry in address.split(";"):
        if not entry.startswith("unix:"):
            continue
        params = dict(part.split("=", 1) for part in entry[5:].split(",") if "=" in part)
        if "path" in params:
            yield unquote(params["path"])
        elif "abstract" in params:
            yield "\x00" + unquote(params["abstract"])


class _DBusSession:
    """Short-lived D-Bus session client over AF_UNIX using SASL EXTERNAL."""

    def __init__(self, address, timeout=KEYRING_TIMEOUT):
        self.deadline = time.monotonic() + timeout
        self.sock = self._connect(address, timeout)
        self.serial = 0
        try:
            self._auth()
            mtype, _, _ = self.call(
                "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello"
            )
            if mtype != 2:
                raise OSError("D-Bus Hello failed")
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _connect(address, timeout):
        last = None
        for target in _unix_targets(address):
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.settimeout(timeout)
                sock.connect(target)
                return sock
            except OSError as error:
                last = error
                sock.close()
        raise last or OSError("No unix D-Bus address")

    def _remaining(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("D-Bus timeout")
        self.sock.settimeout(left)

    def _readline(self):
        buf = bytearray()
        while not buf.endswith(b"\r\n"):
            self._remaining()
            chunk = self.sock.recv(1)
            if not chunk or len(buf) >= 4096:
                raise EOFError("D-Bus SASL EOF")
            buf.extend(chunk)
        return bytes(buf)

    def _recv_exact(self, length):
        if length > _DBUS_MAX_MESSAGE:
            raise ValueError("D-Bus message too large")
        buf = bytearray()
        while len(buf) < length:
            self._remaining()
            chunk = self.sock.recv(length - len(buf))
            if not chunk:
                raise EOFError("D-Bus EOF")
            buf.extend(chunk)
        return bytes(buf)

    def _auth(self):
        uid_hex = str(os.getuid()).encode("ascii").hex().encode("ascii")
        self._remaining()
        self.sock.sendall(b"\x00AUTH EXTERNAL " + uid_hex + b"\r\n")
        if not self._readline().startswith(b"OK "):
            raise OSError("D-Bus auth rejected")
        self._remaining()
        self.sock.sendall(b"BEGIN\r\n")

    def call(self, dest, path, iface, member, sig="", body=b""):
        self.serial += 1
        serial = self.serial
        fields = _DBusEncoder()
        for code, writer in (
            (1, lambda: fields.variant_object_path(path)),
            (2, lambda: fields.variant_string(iface)),
            (3, lambda: fields.variant_string(member)),
            (6, lambda: fields.variant_string(dest)),
            *(([(8, lambda: fields.variant_sig(sig))] if sig else [])),
        ):
            fields.pad(8)
            fields.u8(code)
            writer()
        header = _DBusEncoder()
        header.buf.extend(struct.pack("<BBBBII", ord("l"), 1, 0, 1, len(body), serial))
        header.u32(len(fields.buf))
        header.buf.extend(fields.buf)
        header.pad(8)
        self._remaining()
        self.sock.sendall(bytes(header.buf) + body)

        while True:
            fixed = self._recv_exact(16)
            endian = "<" if fixed[0] == ord("l") else ">"
            msg_type = fixed[1]
            body_len, _, fields_len = struct.unpack_from(endian + "III", fixed, 4)
            fields_raw = self._recv_exact(_align(fields_len, 8))
            body_raw = self._recv_exact(body_len)
            dec = _DBusDecoder(fields_raw[:fields_len], endian)
            reply_serial = None
            while dec.pos < fields_len:
                dec.pad(8)
                code = dec.u8()
                if code == 5:
                    dec.sig()
                    reply_serial = dec.u32()
                else:
                    dec.skip_variant()
            if reply_serial == serial and msg_type in (2, 3):
                return msg_type, endian, body_raw

    def close(self):
        with contextlib.suppress(OSError):
            self.sock.close()


def _valid_envelope(found):
    if not isinstance(found, dict):
        return None
    token = found.get("token")
    if isinstance(token, dict) and isinstance(token.get("access_token"), str) and token["access_token"]:
        return found
    return None


def _parse_envelope(raw):
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        found = json.loads(text)
    except ValueError:
        return None
    return _valid_envelope(found)


def _real_user_home():
    try:
        import pwd
        return Path(os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir))
    except (ImportError, KeyError, OSError):
        return None


def _is_host_default_bus(address):
    if not hasattr(os, "getuid"):
        return False
    default_bus = os.path.realpath(Path(confinement.SOCKETS % os.getuid()) / "bus")
    return any(
        not target.startswith("\x00") and os.path.realpath(target) == default_bus
        for target in _unix_targets(address)
    )


def _keyring_allowed(path, environment=None):
    """Whether OS keyring lookup applies to ``path``.

    Keyring entries are scoped to the OS user rather than a directory path. Skip keyring access
    for non-default paths (such as test fixtures) or redirected ``HOME`` directories unless a
    non-default ``DBUS_SESSION_BUS_ADDRESS`` is provided in ``environment``.
    """
    env = os.environ if environment is None else environment
    home = Path(os.path.realpath(env.get("HOME") or Path.home()))
    if os.path.realpath(path) != os.path.realpath(home / CONFIG_TOP / CONFIG_SUB / LOGIN):
        return False
    real_home = _real_user_home()
    if real_home is not None and home == real_home:
        return True
    address = env.get("DBUS_SESSION_BUS_ADDRESS")
    if not address:
        return False
    return not (real_home is not None and _is_host_default_bus(address))


def _dbus_address(environment=None):
    env = os.environ if environment is None else environment
    explicit = env.get("DBUS_SESSION_BUS_ADDRESS")
    if explicit:
        return explicit
    candidates = []
    runtime = env.get("XDG_RUNTIME_DIR")
    if runtime:
        candidates.append(Path(runtime) / "bus")
    if hasattr(os, "getuid"):
        candidates.append(Path(confinement.SOCKETS % os.getuid()) / "bus")
    for candidate in candidates:
        with contextlib.suppress(OSError):
            if candidate.exists():
                return f"unix:path={candidate}"
    return None


def _read_linux_keyring(service, usernames, address):
    if not address or not hasattr(os, "getuid"):
        return []
    found = []
    try:
        bus = _DBusSession(address)
    except _DBUS_ERRORS:
        return []
    try:
        open_enc = _DBusEncoder()
        open_enc.string("plain")
        open_enc.variant_string("")
        mtype, endian, raw = bus.call(
            "org.freedesktop.secrets",
            "/org/freedesktop/secrets",
            "org.freedesktop.Secret.Service",
            "OpenSession",
            "sv",
            bytes(open_enc.buf),
        )
        if mtype != 2:
            return []
        open_dec = _DBusDecoder(raw, endian)
        open_dec.skip_variant()
        session_path = open_dec.string()
        try:
            for username in usernames:
                search_enc = _DBusEncoder()
                search_enc.dict_ss({"service": service, "username": username})
                mtype, endian, raw = bus.call(
                    "org.freedesktop.secrets",
                    "/org/freedesktop/secrets",
                    "org.freedesktop.Secret.Service",
                    "SearchItems",
                    "a{ss}",
                    bytes(search_enc.buf),
                )
                if mtype != 2:
                    continue
                dec = _DBusDecoder(raw, endian)
                unlocked_len = dec.u32()
                unlocked_end = dec.pos + unlocked_len
                items = []
                while dec.pos < unlocked_end:
                    items.append(dec.string())
                for item_path in items:
                    get_enc = _DBusEncoder()
                    get_enc.string(session_path)
                    mtype, endian, raw = bus.call(
                        "org.freedesktop.secrets",
                        item_path,
                        "org.freedesktop.Secret.Item",
                        "GetSecret",
                        "o",
                        bytes(get_enc.buf),
                    )
                    if mtype != 2:
                        continue
                    sec_dec = _DBusDecoder(raw, endian)
                    sec_dec.pad(8)
                    sec_dec.string()
                    sec_dec.byte_array()
                    envelope = _parse_envelope(sec_dec.byte_array())
                    if envelope is not None:
                        found.append((username, envelope))
        finally:
            with contextlib.suppress(*_DBUS_ERRORS):
                bus.call(
                    "org.freedesktop.secrets",
                    session_path,
                    "org.freedesktop.Secret.Session",
                    "Close",
                )
    except _DBUS_ERRORS:
        pass
    finally:
        bus.close()
    return found


def _read_keyring(service=KEYRING_SERVICE, usernames=KEYRING_USERS, environment=None):
    if sys.platform.startswith("linux"):
        return _read_linux_keyring(service, usernames, _dbus_address(environment))
    if sys.platform == "darwin":
        # Reserved for macOS Keychain support (untested here; falls back to file-based login).
        return []
    return []


def _digest(envelope):
    payload = json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _file_stat(path):
    try:
        status = os.stat(path)
    except OSError:
        return None
    return status.st_ino, status.st_mtime_ns, status.st_size


def _rank(candidate):
    index, envelope, _ = candidate
    token = envelope["token"]
    ends = _expiry_epoch(token)
    has_refresh = isinstance(token.get("refresh_token"), str) and bool(token["refresh_token"])
    return (ends is not None, ends if ends is not None else 0.0, has_refresh, -index)


def _load(path, environment=None):
    """Return ``(envelope, state_stamp)`` for the freshest valid login across file and keyring."""
    candidates = []
    file_envelope = _valid_envelope(records.read_object(path, None))
    if file_envelope is not None:
        candidates.append((0, file_envelope, ("file", _file_stat(path), _digest(file_envelope))))
    if _keyring_allowed(path, environment):
        for offset, (username, envelope) in enumerate(_read_keyring(environment=environment), start=1):
            candidates.append((offset, envelope, ("keyring", username, _digest(envelope))))
    if not candidates:
        return None, None
    _, best_envelope, best_stamp = max(candidates, key=_rank)
    return best_envelope, best_stamp


def read(path):
    """The account's OAuth envelope at ``path`` (or OS keyring), or None if unavailable."""
    return _load(path)[0]


def handed(envelope):
    """The text of a session's copy: the envelope without refresh token fields."""
    token = envelope.get("token") if isinstance(envelope.get("token"), dict) else {}
    stripped = {name: value for name, value in token.items() if "refresh" not in name.lower()}
    return json.dumps({**envelope, "token": stripped})


def stamp(path):
    """State fingerprint of the account's active OAuth login; None if absent."""
    return _load(path)[1]


def _open_subdir(parent_fd, name):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    for _ in range(3):
        try:
            found = os.open(name, flags, dir_fd=parent_fd)
        except FileNotFoundError:
            with contextlib.suppress(FileExistsError):
                os.mkdir(name, 0o700, dir_fd=parent_fd)
            continue
        except OSError as error:
            if error.errno not in (errno.ELOOP, errno.ENOTDIR):
                raise
            os.unlink(name, dir_fd=parent_fd)
            continue
        os.fchmod(found, 0o700)
        return found
    raise OSError(errno.ELOOP, "A session keeps replacing its Antigravity config directory", name)


def place(home):
    """Open descriptor of ``<home>/.gemini/antigravity-cli`` without following symlinks."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    top = os.open(home, flags)
    try:
        mid = _open_subdir(top, CONFIG_TOP)
        try:
            return _open_subdir(mid, CONFIG_SUB)
        finally:
            os.close(mid)
    finally:
        os.close(top)


def written(home):
    """State fingerprint of the session's token copy (without following symlinks); None if absent."""
    try:
        directory = place(home)
    except OSError:
        return None
    try:
        status = os.stat(LOGIN, dir_fd=directory, follow_symlinks=False)
    except OSError:
        return None
    finally:
        os.close(directory)
    return status.st_ino, status.st_mtime_ns, status.st_size, status.st_mode


def write(home, text):
    """Atomically write ``text`` as the session's token copy through descriptor-safe directories."""
    directory = place(home)
    name = ".login-" + secrets.token_hex(8)
    try:
        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(text)
            try:
                os.replace(name, LOGIN, src_dir_fd=directory, dst_dir_fd=directory)
            except (IsADirectoryError, NotADirectoryError, PermissionError):
                shutil.rmtree(LOGIN, ignore_errors=True, dir_fd=directory)
                os.replace(name, LOGIN, src_dir_fd=directory, dst_dir_fd=directory)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(name, dir_fd=directory)
            raise
    finally:
        os.close(directory)


def _expiry_epoch(token):
    """Parse ``token['expiry']`` (RFC3339 / ISO-8601, including nanoseconds) to epoch seconds."""
    raw = token.get("expiry")
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw) / 1000.0 if raw > 1e12 else float(raw)
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = _FRACTIONAL.sub(r".\1", raw.strip())
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def remaining(envelope, now=None):
    """Seconds until ``envelope``'s access token expires, or None if unavailable."""
    if not isinstance(envelope, dict):
        return None
    token = envelope.get("token")
    if not isinstance(token, dict):
        return None
    ends = _expiry_epoch(token)
    if ends is None:
        return None
    return ends - (time.time() if now is None else now)


def due(envelope, now=None):
    """Whether ``envelope`` has a refresh token and its access token ends within DUE seconds."""
    if not isinstance(envelope, dict):
        return False
    token = envelope.get("token")
    if not isinstance(token, dict):
        return False
    refresh = token.get("refresh_token")
    if not isinstance(refresh, str) or not refresh:
        return False
    left = remaining(envelope, now=now)
    return left is not None and left <= DUE


def renew(account, program, directory, environment, stop=None):
    """Ask the account's own ``agy`` binary to refresh ``account`` outside any sandbox."""
    import fcntl

    stop = threading.Event() if stop is None else stop
    until = time.monotonic() + RENEWAL
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=True)
    with open(directory / "lock", "ab") as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if stop.wait(0.5) or time.monotonic() > until:
                    return not due(_load(account, environment)[0])
        if not due(_load(account, environment)[0]):
            return True
        renew_env = dict(environment)
        if sys.platform.startswith("linux") and not renew_env.get("DBUS_SESSION_BUS_ADDRESS"):
            bus = _dbus_address(renew_env)
            if bus:
                renew_env["DBUS_SESSION_BUS_ADDRESS"] = bus
        try:
            process = subprocess.Popen(
                [program, *CALL], cwd=directory, env=renew_env,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
        except OSError:
            return False
        while process.poll() is None and time.monotonic() <= until and not stop.wait(0.2):
            pass
        return not due(_load(account, environment)[0])


class Keeper:
    """Keeps a session's stripped copy of the account's Antigravity OAuth token up to date."""

    def __init__(self, account, home, program, directory, environment):
        self.account, self.home, self.program = Path(account), Path(home), program
        self.copy = self.home / CONFIG_TOP / CONFIG_SUB / LOGIN
        self.directory, self.environment = Path(directory), environment
        self.seen, self.mine, self.asked, self.failed, self.said = None, None, None, 0, False
        self.done, self.thread = threading.Event(), None
        self.renews = not any(environment.get(name) for name in GIVEN)

    def hand(self):
        """Write initial stripped token copy; return False if no account login is available."""
        loaded = _load(self.account, self.environment)
        envelope, _ = loaded
        if envelope is None:
            return False
        token = envelope.get("token") if isinstance(envelope.get("token"), dict) else {}
        left = remaining(envelope)
        if (self.renews and isinstance(token.get("refresh_token"), str) and token["refresh_token"]
                and left is not None and DUE < left <= CLIFF):
            # Avoid starting a sandboxed session seconds above agy's 300s early-expiry threshold,
            # where CLI startup latency would trigger an interactive OAuth prompt instead of renewing.
            self.done.wait(min(left - DUE + 0.5, CLIFF - DUE + 1.0))
            loaded = None
        self._look(loaded)
        return True

    def watch(self):
        self.done.clear()
        self.thread = threading.Thread(target=self._watch, daemon=True)
        self.thread.start()

    def end(self):
        self.done.set()
        if self.thread is not None:
            self.thread.join(5)
            self.thread = None

    def _watch(self):
        while not self.done.wait(LOOK):
            try:
                self._look()
            except Exception:
                pass

    def _look(self, loaded=None):
        envelope = self._copy(loaded)
        if (self.renews and self.failed < ASKED and due(envelope)
                and (self.asked is None or time.monotonic() - self.asked >= PAUSE)):
            self.asked = time.monotonic()
            renewed = renew(self.account, self.program, self.directory, self.environment, self.done)
            self._copy()
            self.failed = 0 if renewed else self.failed + 1
            if not renewed and not self.said and not self.done.is_set():
                self.said = True
                sys.stderr.write(
                    "nanolize: the Antigravity CLI login of this account is about to expire and "
                    "could not be renewed; sessions fail once it has expired. Log in again with `agy`.\n"
                )

    def _copy(self, loaded=None):
        envelope, now = _load(self.account, self.environment) if loaded is None else loaded
        if envelope is not None and (now != self.seen or self.mine is None or written(self.home) != self.mine):
            write(self.home, handed(envelope))
            self.seen, self.mine = now, written(self.home)
        return envelope
