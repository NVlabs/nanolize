# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Transient systemd user scopes for local processes on Linux.

A process of nanolize (a job worker, or a check under limits) can run inside a systemd user scope
of its own: ``systemd-run --user --scope`` puts the process that it starts into a transient scope,
executes the command as that same process, and leaves on failure of the scope as the command's own
exit. ``OOMPolicy=continue`` keeps an OOM kill in the scope from taking the parent desktop or IDE
scope down with it, and ``MemoryMax=`` caps the memory of every process in the scope at the kernel.

Where ``systemd-run --user`` is not usable (not Linux, no user manager or bus, or a property that
this systemd does not support) nothing is changed: the caller starts its process as it was started
before. The probe is cached for the host environment it ran in; a new environment (a changed bus
address or runtime directory) is probed again."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import uuid

# The variables a systemd user command reads to find the user's manager. A check's or a worker's
# environment often does not carry them (a sandbox strips them, execution._worker_environment keeps
# only the system's names): systemd-run itself is given the host's, and the command gets its own
# values back through env(1).
BUS_VARIABLES = ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")
# The variables systemd gives a scope whether the command had them or not (INVOCATION_ID always,
# JOURNAL_STREAM when its output is the journal). The command gets its own values back, or none.
SYSTEMD_VARIABLES = ("INVOCATION_ID", "JOURNAL_STREAM")
PROBE_VARIABLES = ("PATH", *BUS_VARIABLES, "USER", "HOME")
PROBE_TIMEOUT = 2  # a probe runs /bin/true in a scope: longer only waits on a hung user bus
PROBE_MEMORY_BYTES = 1024 ** 3
_CACHE: dict[tuple, dict] = {}
_UNIT = re.compile(r"[^A-Za-z0-9_.-]+")


def clear_cache():
    """Forget the capability probes made so far (tests change the host environment or mock them)."""
    _CACHE.clear()


def _host(environ=None):
    return os.environ if environ is None else environ


PROBE_TASKS = 4096


def _probe(executable, host, memory=False, expand_environment=True, tasks=False, swap_max=False):
    """Whether systemd-run starts a transient user scope (with MemoryMax when ``memory``, with
    MemorySwapMax=0 when ``swap_max``, with TasksMax when ``tasks``) here.
    ``--expand-environment=no`` exists since systemd v254; older versions are probed without it."""
    command = [
        executable, "--user", "--scope", "--quiet", "--collect",
        "--unit=nanolize-probe-" + uuid.uuid4().hex + ".scope",
        "--property=OOMPolicy=continue",
    ]
    if memory:
        command.append("--property=MemoryMax=" + str(PROBE_MEMORY_BYTES))
    if swap_max:
        command.append("--property=MemorySwapMax=0")
    if tasks:
        command.append("--property=TasksMax=" + str(PROBE_TASKS))
    if expand_environment:
        command.append("--expand-environment=no")
    command += ["--", "/bin/true"]
    try:
        result = subprocess.run(command, env=dict(host), stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=PROBE_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def capabilities(environ=None):
    """What this host offers for a transient user scope: ``available``, ``memory_max``,
    ``swap_max`` (MemorySwapMax=0), ``tasks_max``, whether ``systemd-run`` accepts
    ``--expand-environment=no`` (``expand_environment``), and the ``systemd_run`` executable
    (None where no scope can be made). Cached by the executable and the host variables the probe
    depends on."""
    host = _host(environ)
    key = (sys.platform, os.name, tuple((name, host.get(name)) for name in PROBE_VARIABLES))
    cached = _CACHE.get(key)
    if cached is not None:
        return dict(cached)
    answer = {"available": False, "memory_max": False, "swap_max": False, "tasks_max": False,
              "expand_environment": False, "systemd_run": None}
    if sys.platform == "linux" and os.name == "posix":
        executable = shutil.which("systemd-run", path=host.get("PATH", os.defpath))
        if executable:
            expand_environment = True
            works = _probe(executable, host, expand_environment=True)
            if not works:
                expand_environment = False
                works = _probe(executable, host, expand_environment=False)
            if works:
                memory_max = _probe(executable, host, memory=True, swap_max=True,
                                    expand_environment=expand_environment)
                swap_max = memory_max
                if not memory_max:
                    # Older systemd without MemorySwapMax=0 may still cap memory.
                    memory_max = _probe(executable, host, memory=True,
                                        expand_environment=expand_environment)
                    swap_max = False
                answer.update(available=True, systemd_run=executable,
                              expand_environment=expand_environment,
                              memory_max=memory_max, swap_max=swap_max,
                              tasks_max=_probe(executable, host, expand_environment=expand_environment,
                                               tasks=True))
    _CACHE[key] = answer
    return dict(answer)


def launch_environment(env, environ=None):
    """A copy of ``env`` with the host's user-manager variables, for starting ``systemd-run``. The
    wrapped command is given its own values back by wrap() when they differ."""
    host = _host(environ)
    launch = dict(env)
    for name in BUS_VARIABLES:
        if name in host:
            launch[name] = host[name]
        else:
            launch.pop(name, None)
    return launch


def _env_program(host):
    """env(1) as found on the host's PATH: the command's own PATH may be restricted and need not
    contain it, and systemd-run is started with the host environment."""
    return shutil.which("env", path=host.get("PATH", os.defpath))


def usable(environ=None, command_env=None):
    """Whether wrap() can start a command with ``command_env`` in a scope right now."""
    host = _host(environ)
    caps = capabilities(host)
    if not caps["available"]:
        return False
    if command_env is None:
        return True
    return _env_program(host) is not None


def _unit_name(prefix):
    safe = _UNIT.sub("-", str(prefix)).strip("-.") or "nanolize"
    return safe[:120] + "-" + uuid.uuid4().hex + ".scope"


def wrap(argv, *, memory_bytes=None, tasks=None, unit_prefix="nanolize", command_env=None, environ=None):
    """``(argv, memory_limited)``: the command line that starts ``argv`` through a transient systemd
    user scope with OOMPolicy=continue and, where requested and supported, MemoryMax=``memory_bytes``
    (with MemorySwapMax=0 where supported), and TasksMax=``tasks``; (``argv``, False) unchanged where
    no scope can be made.

    ``command_env`` is the environment the command is to keep. The scope's ``systemd-run`` is given
    the host's bus variables (launch_environment), and the command is started through env(1) with
    its original values restored (bus) and systemd's own variables (SYSTEMD_VARIABLES) removed or
    restored: env's options first (``-u NAME``), then its assignments, then the command -- an option
    after an assignment is the command's name to env(1), and ``--`` there fails the same way.
    ``memory_limited`` says that MemoryMax was actually applied (the scope itself may still have
    been made without it)."""
    host = _host(environ)
    caps = capabilities(host)
    if not caps["available"]:
        return argv, False
    command = list(argv)
    if command_env is not None:
        launch = launch_environment(command_env, host)
        program = _env_program(host)
        if program is None:
            return argv, False
        unsets, assignments = [], []
        for name in BUS_VARIABLES:
            if name in command_env:
                if launch.get(name) != command_env[name]:
                    assignments.append(name + "=" + str(command_env[name]))
            elif name in launch:
                unsets.extend(["-u", name])
        for name in SYSTEMD_VARIABLES:
            if name in command_env:
                assignments.append(name + "=" + str(command_env[name]))
            else:
                unsets.extend(["-u", name])
        command = [program, *unsets, *assignments, *command]
    memory_limited = bool(memory_bytes and memory_bytes > 0 and caps["memory_max"])
    wrapped = [
        caps["systemd_run"], "--user", "--scope", "--quiet", "--collect",
        "--unit=" + _unit_name(unit_prefix),
        "--property=OOMPolicy=continue",
    ]
    if memory_limited:
        wrapped.append("--property=MemoryMax=" + str(int(memory_bytes)))
        if caps.get("swap_max"):
            # A cap that lets pages go to swap can hide an over-limit step from the launcher's
            # resident-set look and from the kernel alike.
            wrapped.append("--property=MemorySwapMax=0")
    if tasks and tasks > 0 and caps.get("tasks_max"):
        wrapped.append("--property=TasksMax=" + str(int(tasks)))
    if caps.get("expand_environment"):
        wrapped.append("--expand-environment=no")
    wrapped += ["--", *command]
    return wrapped, memory_limited
