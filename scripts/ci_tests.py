#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run one shard of the unit tests as a pull request's job does, and run again alone what failed.

    python scripts/ci_tests.py --shard 2/6            # the second of six shards, in one process
    python scripts/ci_tests.py --shard 2/6 --jobs 4   # the same shard across four worker processes
    python scripts/ci_tests.py --check 6              # print six shards; fail unless they hold every test once
    python scripts/ci_tests.py --only test_cli.CliTests.test_help   # the named tests, loaded the same way

Run it where ``python -m unittest discover -s tests -v`` is run. That command stays the reference:
a manual workflow run executes it whole, in one process, and a failure there is a failure. A shard
loads the suite as that command does (every test module is imported, in the same order, by the same
program), then runs its share of the test classes in the order discovery gave them, so a test sees
what the modules of the other shards did at import but nothing their tests left behind. With
``--jobs`` above one, the shard's classes are dealt out the same way across that many worker
processes (with a one-entry ``git`` symlink directory prepended to ``PATH`` across the workers and
any rerun, matching ``scripts/run_tests.py``), and every worker's discovery digest and assigned
tests are reconciled by the parent process.

A test class is never split. The classes are dealt out by the seconds ``tests/durations.json``
records for them (DEFAULT seconds a test for a class it does not list): the longest first, each
to the shard that is lightest so far. A stale file only makes the shards uneven.

When a shard fails with at most LIMIT tests, and each is an ordinary test (no module that did
not import, no fixture of a class or a module, no unexpected success, no discovery mismatch),
those tests are run once more in a new process. If every named test runs to completion and passes
there (without skipping), the shard passes and names them as flaky, in the log and in the job's
summary; if one fails again, skips, or does not complete, or the shard does not qualify, the shard
fails.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

START = "tests"                       # relative to the working directory, as for discover
DURATIONS = Path(START) / "durations.json"
DEFAULT, LIMIT = 0.5, 5               # seconds a test of an unrecorded class; tests run again
GRACE = 1.0                           # seconds a cancelled worker tree gets before SIGKILL
COPY_CHUNK = 65536
_PR_SET_CHILD_SUBREAPER = 36
_PR_GET_CHILD_SUBREAPER = 37
_HEX64 = frozenset("0123456789abcdef")


def cases(suite):
    for item in suite:
        yield from cases(item) if isinstance(item, unittest.TestSuite) else [item]


def class_of(test):
    return type(test).__module__ + "." + type(test).__qualname__


def loader_made(test):
    """A module that failed to import or skipped itself: the loader's stand-in, not a test class."""
    return type(test).__module__ == "unittest.loader"


def loader_failed(test):
    """A stand-in of the loader that represents an import or load error rather than a module skip."""
    return loader_made(test) and type(test).__name__ != "ModuleSkipped"


def _weight(durations, name, tests):
    value = durations.get(name)
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0:
        return float(value)
    return DEFAULT * tests


def deal(counts, shards, durations):
    """{class: shard index} for {class: its number of tests}, and the seconds estimated per shard."""
    seconds = {name: _weight(durations, name, tests) for name, tests in counts.items()}
    loads, where = [0.0] * shards, {}
    for name in sorted(seconds, key=lambda name: (-seconds[name], name)):
        lightest = min(range(shards), key=lambda index: (loads[index], index))
        where[name], loads[lightest] = lightest, loads[lightest] + seconds[name]
    return where, loads


def split(tests, shards, durations):
    """The tests of each shard, in the order given; a loader's stand-in is in every shard."""
    where, loads = deal(collections.Counter(class_of(test) for test in tests if not loader_made(test)),
                        shards, durations)
    return [[test for test in tests if loader_made(test) or where[class_of(test)] == index]
            for index in range(shards)], loads


def recorded():
    return json.loads(DURATIONS.read_text(encoding="utf-8")) if DURATIONS.is_file() else {}


def named(tests, names):
    found = [test for test in tests if loader_made(test) or test.id() in names]
    missing = sorted(set(names) - {test.id() for test in found if not loader_made(test)})
    if missing:
        raise SystemExit("No such test: " + ", ".join(missing))
    return found


class _TrackedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_objs = set()
        self.stopped_objs = set()
        self.skipped_objs = set()
        self.succeeded_ids = []

    def startTest(self, test):
        self.started_objs.add(id(test))
        super().startTest(test)

    def stopTest(self, test):
        self.stopped_objs.add(id(test))
        super().stopTest(test)

    def addSkip(self, test, reason):
        self.skipped_objs.add(id(test))
        super().addSkip(test, reason)

    def addSuccess(self, test):
        self.succeeded_ids.append(test.id())
        super().addSuccess(test)


class _TrackedRunner(unittest.TextTestRunner):
    resultclass = _TrackedResult


def suite_completed(result, selected_own):
    """True when the suite was not stopped early and every selected test either ran or was skipped."""
    if result.shouldStop:
        return False
    skipped_holders = {getattr(item, "id", lambda: "")() for item, _ in result.skipped}
    for test in selected_own:
        if (id(test) in result.started_objs and id(test) in result.stopped_objs) or id(test) in result.skipped_objs:
            continue
        if (
            f"setUpClass ({class_of(test)})" in skipped_holders
            or f"setUpModule ({type(test).__module__})" in skipped_holders
        ):
            continue
        return False
    return True


def as_unittest(select, run=True):
    """What ``select`` keeps of the tests ``python -m unittest discover -s tests -v`` finds: loaded
    by the default loader of the same program with the same arguments, and (with ``run``) run by
    it. Returns the tests, or the result."""
    script = Path(__file__).resolve().parent
    if sys.path and Path(sys.path[0] or ".").resolve() == script:
        sys.path[0] = os.getcwd()     # -m puts the working directory there, not this directory
    sys.argv = [os.path.basename(sys.executable) + " -m unittest", "discover", "-s", START, "-v"]
    loader, kept = unittest.defaultTestLoader, []

    def discover(*args, **kwargs):
        del loader.discover           # only the program's own discovery is filtered
        kept.extend(select(list(cases(loader.discover(*args, **kwargs)))))
        return loader.suiteClass(kept if run else [])

    loader.discover = discover
    try:
        program = unittest.main(module=None, exit=False, testRunner=_TrackedRunner) if run else None
        if not run:
            loader.discover(START)
    finally:
        vars(loader).pop("discover", None)
    return program.result if run else kept


def again(result):
    """The ids of the failed tests to run once more, or None when a second run settles nothing."""
    if result.unexpectedSuccesses:
        return None
    ids = []
    for test, _ in result.failures + result.errors:
        test = getattr(test, "test_case", test)       # a failed subTest stands for its test
        if not isinstance(test, unittest.TestCase) or loader_made(test):
            return None
        if test.id() not in ids:
            ids.append(test.id())
    return ids if 0 < len(ids) <= LIMIT else None


def summarize(title, ids):
    """Into the job's summary, where GitHub gives one."""
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write("### " + title + "\n\n" + "".join("- `" + name + "`\n" for name in ids) + "\n")


def positive_int(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("a positive integer") from None
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def shard(text):
    try:
        index, total = (int(part) for part in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError("K/N, as in 2/6") from None
    if not 1 <= index <= total:
        raise argparse.ArgumentTypeError("K/N with 1 <= K <= N")
    return index, total


def _cgroup_prefixes(raw_path):
    stripped = raw_path.strip().lstrip("/")
    if not stripped:
        return [Path(".")]
    rel = Path(stripped)
    if ".." in rel.parts:
        return [Path(".")]
    chain = [Path(".")]
    current = Path(".")
    for part in rel.parts:
        current = current / part
        chain.append(current)
    return chain


def cpu_budget(environ=None, cgroup_file=Path("/proc/self/cgroup"), cgroup_root=Path("/sys/fs/cgroup")):
    """Conservative CPU worker count respecting PYTHON_CPU_COUNT, affinity, and nested cgroup quotas."""
    env = os.environ if environ is None else environ
    candidates = []
    env_cpus = env.get("PYTHON_CPU_COUNT", "").strip()
    if env_cpus.isdigit() and int(env_cpus) >= 1:
        candidates.append(int(env_cpus))
    if environ is None and hasattr(os, "sched_getaffinity"):
        try:
            affinity = len(os.sched_getaffinity(0))
            if affinity >= 1:
                candidates.append(affinity)
        except OSError:
            pass
    try:
        lines = cgroup_file.read_text(encoding="utf-8", errors="replace").splitlines() if cgroup_file.is_file() else []
    except OSError:
        lines = []
    for line in lines:
        parts = line.split(":", 2)
        if len(parts) != 3:
            continue
        _, controllers, rel_path = parts
        prefixes = _cgroup_prefixes(rel_path)
        if controllers == "":
            for prefix in prefixes:
                try:
                    words = (cgroup_root / prefix / "cpu.max").read_text(encoding="utf-8").split()
                except OSError:
                    continue
                if len(words) >= 2 and words[0] != "max":
                    try:
                        quota, period = int(words[0]), int(words[1])
                    except ValueError:
                        continue
                    if quota > 0 and period > 0:
                        candidates.append(max(1, -(-quota // period)))
        elif "cpu" in controllers.split(","):
            for base in (cgroup_root / "cpu", cgroup_root / "cpu,cpuacct", cgroup_root):
                for prefix in prefixes:
                    try:
                        quota = int((base / prefix / "cpu.cfs_quota_us").read_text(encoding="utf-8").strip())
                        period = int((base / prefix / "cpu.cfs_period_us").read_text(encoding="utf-8").strip())
                    except (OSError, ValueError):
                        continue
                    if quota > 0 and period > 0:
                        candidates.append(max(1, -(-quota // period)))
    candidates.append(max(1, os.cpu_count() or 1))
    return max(1, min(candidates))


def jobs_spec(text):
    if text == "auto":
        return True, cpu_budget()
    return False, positive_int(text)


def jobs_count(text):
    return jobs_spec(text)[1]


def check(shards):
    tests = as_unittest(lambda tests: tests, run=False)
    parts, loads = split(tests, shards, recorded())
    own = [test for test in tests if not loader_made(test)]
    broken = [test for test in tests if loader_failed(test)]
    times = collections.Counter(id(test) for part in parts for test in part if not loader_made(test))
    for index, (part, load) in enumerate(zip(parts, loads), 1):
        print(f"{index}/{shards}: {len(part)} tests of {len({class_of(test) for test in part})} classes, "
              f"about {load / 60:.1f} minutes as recorded")
    print(f"{len(own)} tests of {len({class_of(test) for test in own})} classes"
          + (f", and {len(tests) - len(own)} stand-ins of the loader in every shard" if len(own) < len(tests) else ""))
    whole = all(times[id(test)] == 1 for test in own) and sum(times.values()) == len(own)
    empty = [index for index, part in enumerate(parts, 1) if not any(not loader_made(test) for test in part)]
    if broken or not whole or empty:
        if broken:
            print(f"{len(broken)} module(s) failed to load.")
        else:
            print("Not every test is in exactly one shard." if not whole else f"No test in shard {empty[0]}/{shards}.")
    return int(bool(broken) or not whole or bool(empty))


def discovery_digest(tests):
    entries = [[class_of(test), test.id(), type(test).__module__, type(test).__name__] for test in tests]
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode("utf-8")).hexdigest()


def select_worker(tests, index, total, worker_index, workers, durations):
    """The slice of shard ``index/total`` for ``worker_index`` out of ``workers`` processes."""
    mine = split(tests, total, durations)[0][index - 1]
    stand_ins = [test for test in mine if loader_made(test)]
    own = [test for test in mine if not loader_made(test)]
    active = min(workers, len({class_of(test) for test in own})) if own else 0
    own_slice = split(own, active, durations)[0][worker_index] if worker_index < active else []
    keep_ids = {id(test) for test in own_slice}
    if worker_index == 0:
        keep_ids.update(id(test) for test in stand_ins)
    else:
        # Ensure any worker-specific import/load failure runs and logs its traceback on that worker.
        keep_ids.update(id(test) for test in stand_ins if loader_failed(test))
    return [test for test in mine if id(test) in keep_ids]


def run_worker(argv):
    """Internal worker entrypoint: run one sub-slice of a shard and write a verified JSON verdict."""
    report_path, durations_path = Path(argv[0]), Path(argv[1])
    index, total, worker_index, workers = (int(value) for value in argv[2:6])
    durations = json.loads(durations_path.read_text(encoding="utf-8"))
    state, selected_own = {}, []

    def pick(tests):
        mine = split(tests, total, durations)[0][index - 1]
        selected = select_worker(tests, index, total, worker_index, workers, durations)
        selected_own.extend(test for test in selected if not loader_made(test))
        state["discovery"] = discovery_digest(tests)
        state["shard_ids"] = [test.id() for test in mine if not loader_made(test)]
        state["selected_ids"] = [test.id() for test in selected_own]
        state["stand_in_errors"] = sum(1 for test in mine if loader_failed(test))
        state["selected_total"] = len(selected)
        return selected

    result = as_unittest(pick)
    completed = suite_completed(result, selected_own)
    stand_errs = state.get("stand_in_errors", 0)
    ok = completed and result.wasSuccessful() and not result.unexpectedSuccesses and stand_errs == 0
    retry = None if (ok or stand_errs > 0 or not completed) else again(result)
    sys.stdout.flush()
    sys.stderr.flush()
    report_path.write_text(json.dumps({
        "schema": 1,
        "discovery": state.get("discovery", ""),
        "shard_ids": state.get("shard_ids", []),
        "selected_ids": state.get("selected_ids", []),
        "stand_in_errors": stand_errs,
        "ran": result.testsRun,
        "empty": state.get("selected_total", 0) == 0,
        "ok": ok,
        "retry": retry,
    }), encoding="utf-8")
    return 0 if ok else 1


def valid_worker_report(report, code):
    if not isinstance(report, dict):
        return False
    expected_keys = {
        "schema", "discovery", "shard_ids", "selected_ids",
        "stand_in_errors", "ran", "empty", "ok", "retry",
    }
    if set(report) != expected_keys or type(report.get("schema")) is not int or report["schema"] != 1:
        return False
    discovery = report.get("discovery")
    if not isinstance(discovery, str) or len(discovery) != 64 or not (set(discovery) <= _HEX64):
        return False
    for key in ("shard_ids", "selected_ids"):
        if not isinstance(report.get(key), list) or not all(isinstance(item, str) and item for item in report[key]):
            return False
    for key in ("stand_in_errors", "ran"):
        if type(report.get(key)) is not int or report[key] < 0:
            return False
    for key in ("empty", "ok"):
        if type(report.get(key)) is not bool:
            return False
    retry = report.get("retry")
    if retry is not None:
        if not isinstance(retry, list) or not (1 <= len(retry) <= LIMIT):
            return False
        if not all(isinstance(item, str) and item for item in retry) or len(set(retry)) != len(retry):
            return False
        if report["ok"] or report["stand_in_errors"] > 0 or not (set(retry) <= set(report["selected_ids"])):
            return False
    if report["ok"] and report["stand_in_errors"] > 0:
        return False
    if report["empty"] and (
        report["selected_ids"] or report["stand_in_errors"] > 0 or report["ran"] != 0 or not report["ok"]
    ):
        return False
    return code == (0 if report["ok"] else 1)


def valid_rerun_receipt(receipt):
    return (
        isinstance(receipt, dict)
        and set(receipt) == {"schema", "completed", "ok"}
        and type(receipt.get("schema")) is int
        and receipt["schema"] == 1
        and receipt.get("completed") is True
        and receipt.get("ok") is True
    )


def _select_named(tests, names, chosen_targets, stand_in_errors):
    selected = [test for test in named(tests, names) if not loader_made(test) or loader_failed(test)]
    chosen_targets.extend(test for test in selected if not loader_made(test))
    stand_in_errors.extend(test for test in selected if loader_failed(test))
    return selected


def _targets_ok(result, chosen_targets, target_names, stand_in_errors, *, must_pass):
    target_set = set(target_names)
    if must_pass:
        every_target_ran = all(
            id(test) in result.started_objs and id(test) in result.stopped_objs
            for test in chosen_targets
        )
        expected_ran = len(target_set)
    else:
        every_target_ran = all(
            (id(test) in result.started_objs and id(test) in result.stopped_objs)
            or id(test) in result.skipped_objs
            for test in chosen_targets
        )
        unstarted_skips = sum(
            1 for test in chosen_targets
            if id(test) in result.skipped_objs and id(test) not in result.started_objs
        )
        expected_ran = len(target_set) - unstarted_skips
    ok = (
        not stand_in_errors
        and not result.shouldStop
        and every_target_ran
        and result.wasSuccessful()
        and not result.unexpectedSuccesses
        and len(chosen_targets) == len(target_set)
        and {test.id() for test in chosen_targets} == target_set
        and result.testsRun == expected_ran
    )
    if must_pass:
        ok = (
            ok
            and not result.skipped
            and not result.expectedFailures
            and collections.Counter(result.succeeded_ids) == collections.Counter(target_set)
        )
    return ok


def run_rerun(argv):
    """Internal rerun entrypoint: run named tests alone and write a completion receipt."""
    report_path, names = Path(argv[0]), argv[1:]
    chosen_targets, stand_in_errors = [], []
    result = as_unittest(lambda tests: _select_named(tests, names, chosen_targets, stand_in_errors))
    ok = _targets_ok(result, chosen_targets, names, stand_in_errors, must_pass=True)
    sys.stdout.flush()
    sys.stderr.flush()
    report_path.write_text(json.dumps({"schema": 1, "completed": True, "ok": ok}), encoding="utf-8")
    return 0 if ok else 1


def _kill_pg(pid, sig):
    if type(pid) is int and pid > 1:
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def _pg_alive(pgid):
    if type(pgid) is not int or pgid <= 1:
        return False
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _proc_stat(proc_pid):
    try:
        raw = Path(f"/proc/{proc_pid}/stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    rpar = raw.rfind(")")
    if rpar < 0:
        return None
    fields = raw[rpar + 2:].split()
    if len(fields) < 20:
        return None
    try:
        return fields[0], int(fields[1]), int(fields[17]), int(fields[19])
    except ValueError:
        return None


def _proc_alive(parsed_stat):
    state, _, num_threads, _ = parsed_stat
    return state != "Z" or num_threads > 1


def _proc_local_pid(proc_pid, uid, ns_idx, own_pid):
    try:
        lines = Path(f"/proc/{proc_pid}/status").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    proc_uid, nspids = None, None
    for line in lines:
        if line.startswith("Uid:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                proc_uid = int(parts[1])
        elif line.startswith("NSpid:"):
            nspids = line.split()[1:]
    if proc_uid != uid or nspids is None or len(nspids) <= ns_idx or not nspids[ns_idx].isdigit():
        return None
    local_pid = int(nspids[ns_idx])
    return local_pid if local_pid > 1 and local_pid != own_pid else None


class _SignalFlag:
    """Lock-free boolean flag safe to mutate directly from a POSIX signal handler."""

    def __init__(self):
        self._value = False

    def is_set(self):
        return self._value

    def set(self):
        self._value = True


class SupervisedRun:
    """Lock-free signal supervision with subreaper tracking and bounded SIGTERM -> SIGKILL escalation."""

    def __init__(self, grace=GRACE):
        self.stopped = _SignalFlag()
        self.force = _SignalFlag()
        self.grace = grace
        self._previous = {}
        self._prev_sigchld = None
        self._has_prev_sigchld = False
        self._wait_lock = threading.Lock()
        self._tracked = {}
        self._reaped = {}
        self._libc = None
        self._prev_subreaper = None
        self._self_proc = None
        self._ns_idx = None
        self._uid = os.getuid() if hasattr(os, "getuid") else None
        self._pid = os.getpid()

    def _handle(self, *_):
        if self.stopped._value:
            self.force._value = True
        else:
            self.stopped._value = True

    def _init_subreaper(self):
        if not sys.platform.startswith("linux") or self._uid is None:
            return
        try:
            self_proc = int(os.path.basename(os.readlink("/proc/self")))
            lines = Path("/proc/self/status").read_text(encoding="utf-8", errors="replace").splitlines()
            nspids = next((line.split()[1:] for line in lines if line.startswith("NSpid:")), None)
            if self_proc > 1 and nspids and int(nspids[-1]) == self._pid:
                self._self_proc = self_proc
                self._ns_idx = len(nspids) - 1
        except (OSError, ValueError):
            self._self_proc = None
            self._ns_idx = None
        try:
            libc = ctypes.CDLL(None, use_errno=True)
            prev = ctypes.c_int(0)
            if libc.prctl(_PR_GET_CHILD_SUBREAPER, ctypes.byref(prev), 0, 0, 0) == 0:
                if libc.prctl(_PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) == 0:
                    self._libc = libc
                    self._prev_subreaper = prev.value
        except (OSError, AttributeError):
            pass

    def _descendants_pass(self):
        if self._self_proc is None or self._ns_idx is None:
            return {}
        children = collections.defaultdict(list)
        starts = {}
        try:
            entries = [int(entry.name) for entry in os.scandir("/proc") if entry.name.isdigit()]
        except OSError:
            return {}
        for proc_pid in entries:
            if proc_pid <= 1:
                continue
            parsed = _proc_stat(proc_pid)
            if parsed is None or not _proc_alive(parsed):
                continue
            _, ppid, _, starttime = parsed
            children[ppid].append(proc_pid)
            starts[proc_pid] = starttime
        found = {}
        queue = collections.deque(children.get(self._self_proc, ()))
        while queue:
            cur = queue.popleft()
            if cur <= 1 or cur == self._self_proc or cur in found:
                continue
            starttime = starts.get(cur)
            if starttime is None:
                continue
            local_pid = _proc_local_pid(cur, self._uid, self._ns_idx, self._pid)
            if local_pid is not None:
                found[cur] = (starttime, local_pid)
            queue.extend(children.get(cur, ()))
        return found

    def _descendants(self):
        if self._self_proc is None:
            return []
        first = self._descendants_pass()
        time.sleep(0.002)
        second = self._descendants_pass()
        merged = {**first, **second}
        return [(proc_pid, starttime, local_pid) for proc_pid, (starttime, local_pid) in merged.items()]

    def _signal_one_descendant(self, proc_pid, starttime, local_pid, sig):
        if type(local_pid) is not int or local_pid <= 1 or local_pid == self._pid:
            return
        if hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal"):
            fd = None
            try:
                fd = os.pidfd_open(local_pid, 0)
            except ProcessLookupError:
                return
            except OSError:
                fd = None
            if fd is not None:
                try:
                    cur_stat = _proc_stat(proc_pid)
                    if cur_stat is None or not _proc_alive(cur_stat) or cur_stat[3] != starttime:
                        return
                    if _proc_local_pid(proc_pid, self._uid, self._ns_idx, self._pid) != local_pid:
                        return
                    signal.pidfd_send_signal(fd, sig)
                    return
                except ProcessLookupError:
                    return
                except OSError:
                    pass
                finally:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
        cur_stat = _proc_stat(proc_pid)
        if cur_stat is None or not _proc_alive(cur_stat) or cur_stat[3] != starttime:
            return
        if _proc_local_pid(proc_pid, self._uid, self._ns_idx, self._pid) != local_pid:
            return
        try:
            os.kill(local_pid, sig)
        except OSError:
            pass

    def _signal_descendants(self, sig):
        for proc_pid, starttime, local_pid in self._descendants():
            self._signal_one_descendant(proc_pid, starttime, local_pid, sig)

    def _pump_reaper(self):
        if os.name != "posix":
            with self._wait_lock:
                for pid, proc in list(self._tracked.items()):
                    code = proc.poll()
                    if code is not None:
                        self._tracked.pop(pid, None)
                        self._reaped[pid] = code
            return
        with self._wait_lock:
            while True:
                try:
                    wpid, status = os.waitpid(-1, os.WNOHANG)
                except InterruptedError:
                    continue
                except ChildProcessError:
                    for pid, proc in list(self._tracked.items()):
                        self._tracked.pop(pid, None)
                        code = proc.returncode if proc.returncode is not None else -1
                        proc.returncode = code
                        self._reaped[pid] = code
                    break
                except OSError:
                    break
                if wpid <= 0:
                    break
                code = (
                    os.waitstatus_to_exitcode(status)
                    if hasattr(os, "waitstatus_to_exitcode")
                    else (-(status & 0x7F) if (status & 0x7F) else (status >> 8))
                )
                proc = self._tracked.pop(wpid, None)
                if proc is not None:
                    proc.returncode = code
                    self._reaped[wpid] = code

    def cleanup_descendants(self):
        """Best-effort sweep of leaked reparented helpers once tracked workers have exited."""
        self._pump_reaper()
        if not self._descendants_pass():
            return
        self._signal_descendants(signal.SIGTERM)
        deadline = time.monotonic() + min(0.1, self.grace)
        while time.monotonic() < deadline:
            self._pump_reaper()
            if not self._descendants_pass():
                return
            time.sleep(0.01)
        self._signal_descendants(signal.SIGKILL)
        kill_deadline = time.monotonic() + 0.2
        while time.monotonic() < kill_deadline:
            self._pump_reaper()
            if not self._descendants_pass():
                break
            time.sleep(0.01)
        self._pump_reaper()

    def _child_code(self, pid):
        self._pump_reaper()
        with self._wait_lock:
            return self._reaped.get(pid)

    def _forget_child(self, pid):
        with self._wait_lock:
            self._reaped.pop(pid, None)

    @staticmethod
    def _restore_handler(sig, handler):
        target = signal.SIG_DFL if handler is None else handler
        try:
            signal.signal(sig, target)
        except (OSError, ValueError, TypeError):
            pass

    def __enter__(self):
        try:
            self._init_subreaper()
            if threading.current_thread() is threading.main_thread():
                sigchld = getattr(signal, "SIGCHLD", None)
                if sigchld is not None and signal.getsignal(sigchld) == signal.SIG_IGN:
                    self._prev_sigchld = signal.SIG_IGN
                    self._has_prev_sigchld = True
                    signal.signal(sigchld, signal.SIG_DFL)
                for name in ("SIGINT", "SIGTERM", "SIGHUP"):
                    sig = getattr(signal, name, None)
                    if sig is not None:
                        self._previous[sig] = signal.signal(sig, self._handle)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *_):
        managed = list(self._previous.items())
        self._previous.clear()
        try:
            if self.stopped.is_set():
                self._signal_descendants(signal.SIGKILL)
            self.cleanup_descendants()
        finally:
            try:
                if self._has_prev_sigchld:
                    sigchld = getattr(signal, "SIGCHLD", None)
                    if sigchld is not None:
                        self._restore_handler(sigchld, self._prev_sigchld)
                    self._has_prev_sigchld = False
                    self._prev_sigchld = None
                for sig, handler in reversed(managed):
                    self._restore_handler(sig, handler)
            finally:
                if self._libc is not None and self._prev_subreaper is not None:
                    try:
                        self._libc.prctl(_PR_SET_CHILD_SUBREAPER, int(self._prev_subreaper), 0, 0, 0)
                    except OSError:
                        pass
                    self._libc = None
                    self._prev_subreaper = None

    def run_process(self, cmd, *, stdout=None, stderr=None, env=None):
        with self._wait_lock:
            if self.stopped.is_set():
                return None
            process = subprocess.Popen(cmd, stdout=stdout, stderr=stderr, env=env, start_new_session=True)
            pgid = process.pid
            self._tracked[pgid] = process
        subreaper_active = self._libc is not None and self._self_proc is not None
        while True:
            code = self._child_code(pgid)
            if code is not None and not self.stopped.is_set():
                self._forget_child(pgid)
                return code
            if not self.stopped.is_set():
                time.sleep(0.01)
                continue
            sig = signal.SIGKILL if self.force.is_set() else signal.SIGTERM
            if self._child_code(pgid) is None or not subreaper_active:
                _kill_pg(pgid, sig)
            self._signal_descendants(sig)
            deadline = time.monotonic() + (0.0 if self.force.is_set() else self.grace)
            while time.monotonic() < deadline and not self.force.is_set():
                pg_running = (not subreaper_active) and _pg_alive(pgid)
                if self._child_code(pgid) is not None and not pg_running and not self._descendants():
                    self._forget_child(pgid)
                    return 130
                time.sleep(0.02)
            pg_running = (not subreaper_active) and _pg_alive(pgid)
            if self._child_code(pgid) is None or pg_running or self._descendants():
                if self._child_code(pgid) is None or not subreaper_active:
                    _kill_pg(pgid, signal.SIGKILL)
                self._signal_descendants(signal.SIGKILL)
                kill_deadline = time.monotonic() + 0.5
                while time.monotonic() < kill_deadline:
                    pg_running = (not subreaper_active) and _pg_alive(pgid)
                    if self._child_code(pgid) is not None and not pg_running and not self._descendants():
                        break
                    time.sleep(0.02)
            reap_deadline = time.monotonic() + 2.0
            while self._child_code(pgid) is None and time.monotonic() < reap_deadline:
                time.sleep(0.02)
            self._forget_child(pgid)
            return 130


def _replay_file(path, target_buffer, supervisor=None):
    if supervisor is not None and supervisor.stopped.is_set():
        return False
    if path.is_file() and path.stat().st_size > 0:
        with path.open("rb") as source:
            while True:
                if supervisor is not None and supervisor.stopped.is_set():
                    return False
                chunk = source.read(COPY_CHUNK)
                if not chunk:
                    break
                while True:
                    if supervisor is not None and supervisor.stopped.is_set():
                        return False
                    try:
                        target_buffer.write(chunk)
                        target_buffer.flush()
                        break
                    except InterruptedError:
                        continue
                    except BrokenPipeError:
                        if supervisor is not None and supervisor.stopped.is_set():
                            return False
                        raise
    return not (supervisor is not None and supervisor.stopped.is_set())


def finish_failures(index, total, ids, *, env=None, supervisor=None, scratch=None):
    if supervisor is not None and supervisor.stopped.is_set():
        return 130
    if ids is None:
        print(f"Not run again: more than {LIMIT} tests failed, or what failed is no single test.", flush=True)
        return 130 if (supervisor is not None and supervisor.stopped.is_set()) else 1
    print(f"\nRunning the {len(ids)} failed test(s) once more, alone in a new process.\n", flush=True)
    sys.stderr.flush()
    with contextlib_dir(scratch) as temp_dir:
        report_path = Path(temp_dir) / "rerun-report.json"
        cmd = [sys.executable, str(Path(__file__).resolve()), "--rerun", str(report_path), *ids]
        if supervisor is not None:
            code = supervisor.run_process(cmd, env=env)
            supervisor.cleanup_descendants()
            if code is None or supervisor.stopped.is_set():
                return 130
        else:
            code = subprocess.run(cmd, env=env).returncode
        verified = False
        if code == 0 and report_path.is_file():
            try:
                receipt = json.loads(report_path.read_text(encoding="utf-8"))
                verified = valid_rerun_receipt(receipt)
            except ValueError:
                verified = False
    if supervisor is not None and supervisor.stopped.is_set():
        return 130
    if not verified:
        print(f"\nFailed in shard {index}/{total} and again alone: " + ", ".join(ids), flush=True)
        summarize(f"Failed in shard {index}/{total} and again alone", ids)
        return 130 if (supervisor is not None and supervisor.stopped.is_set()) else 1
    print("\n" + "\n".join(f"::warning title=Flaky test::{name} failed in shard {index}/{total} and passed alone"
                           for name in ids), flush=True)
    summarize(f"Flaky: failed in shard {index}/{total}, passed alone", ids)
    return 130 if (supervisor is not None and supervisor.stopped.is_set()) else 0


class contextlib_dir:
    """Use an existing scratch directory when provided, else create a temporary one."""

    def __init__(self, existing):
        self._existing = existing
        self._owned = None

    def __enter__(self):
        if self._existing is not None:
            return self._existing
        self._owned = tempfile.TemporaryDirectory(prefix="nanolize-ci-rerun-")
        return Path(self._owned.__enter__())

    def __exit__(self, *exc):
        if self._owned is not None:
            return self._owned.__exit__(*exc)
        return False


def run_parallel_shard(index, total, workers):
    """Run shard ``index/total`` across ``workers`` supervised subprocesses."""
    durations = recorded()
    with SupervisedRun() as supervisor, tempfile.TemporaryDirectory(prefix="nanolize-ci-shard-") as scratch_str:
        scratch = Path(scratch_str)
        durations_path = scratch / "durations.json"
        durations_path.write_text(json.dumps(durations), encoding="utf-8")
        env = dict(os.environ)
        git = shutil.which("git", path=env.get("PATH", os.defpath))
        if git is not None:
            bin_dir = scratch / "bin"
            bin_dir.mkdir(mode=0o700)
            (bin_dir / "git").symlink_to(os.path.realpath(git))
            env["PATH"] = os.pathsep.join([str(bin_dir), env.get("PATH", os.defpath)])

        def one(worker_index):
            report_path = scratch / f"report-{worker_index}.json"
            out_path = scratch / f"out-{worker_index}.log"
            err_path = scratch / f"err-{worker_index}.log"
            cmd = [
                sys.executable, str(Path(__file__).resolve()), "--worker",
                str(report_path), str(durations_path),
                str(index), str(total), str(worker_index), str(workers),
            ]
            with out_path.open("wb") as out_log, err_path.open("wb") as err_log:
                code = supervisor.run_process(cmd, stdout=out_log, stderr=err_log, env=env)
            if code is None or supervisor.stopped.is_set():
                return None
            report = None
            if report_path.is_file():
                try:
                    report = json.loads(report_path.read_text(encoding="utf-8"))
                except ValueError:
                    report = None
            return code, report, out_path, err_path

        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            futures = [pool.submit(one, worker_index) for worker_index in range(workers)]
            outcomes = [future.result() for future in futures]

        if supervisor.stopped.is_set() or any(item is None for item in outcomes):
            return 130

        supervisor.cleanup_descendants()
        if supervisor.stopped.is_set():
            return 130

        valid_all = all(valid_worker_report(report, code) for code, report, _, _ in outcomes)
        reports = [report for _, report, _, _ in outcomes if isinstance(report, dict)]

        for code, report, out_path, err_path in outcomes:
            show = not valid_all or not report.get("empty", False)
            if show:
                if not _replay_file(out_path, sys.stdout.buffer, supervisor):
                    return 130
                if not _replay_file(err_path, sys.stderr.buffer, supervisor):
                    return 130

        if supervisor.stopped.is_set():
            return 130

        if not valid_all or len(reports) != workers:
            print(f"Worker exited without a valid report in shard {index}/{total}; not run again.", flush=True)
            return 130 if supervisor.stopped.is_set() else 1

        digests = {report["discovery"] for report in reports}
        expected_ids = reports[0]["shard_ids"]
        same_shard = all(report["shard_ids"] == expected_ids for report in reports)
        combined_ids = [uid for report in reports for uid in report["selected_ids"]]
        exact_cover = (
            len(combined_ids) == len(expected_ids)
            and collections.Counter(combined_ids) == collections.Counter(expected_ids)
        )
        if len(digests) != 1 or not same_shard or not exact_cover:
            for _, report, out_path, err_path in outcomes:
                if report.get("empty", False):
                    if not _replay_file(out_path, sys.stdout.buffer, supervisor):
                        return 130
                    if not _replay_file(err_path, sys.stderr.buffer, supervisor):
                        return 130
            if supervisor.stopped.is_set():
                return 130
            print(f"Discovery mismatch across workers in shard {index}/{total}; not run again.", flush=True)
            return 1

        if supervisor.stopped.is_set():
            return 130

        if all(report["ok"] for report in reports):
            if not expected_ids:
                print(f"Shard {index}/{total} ran no test.", flush=True)
                return 130 if supervisor.stopped.is_set() else 5
            return 130 if supervisor.stopped.is_set() else 0

        if any(report["stand_in_errors"] > 0 or report["retry"] is None for report in reports if not report["ok"]):
            ids = None
        else:
            ids = list(dict.fromkeys(name for report in reports if not report["ok"] for name in report["retry"]))
            if not 0 < len(ids) <= LIMIT:
                ids = None
        return finish_failures(index, total, ids, env=env, supervisor=supervisor, scratch=scratch)


def run_single_shard(index, total):
    chosen_own = []
    stand_in_errors = []

    def pick(tests):
        mine = split(tests, total, recorded())[0][index - 1]
        chosen_own.extend(test for test in mine if not loader_made(test))
        stand_in_errors.extend(test for test in mine if loader_failed(test))
        return mine

    result = as_unittest(pick)
    completed = suite_completed(result, chosen_own)
    ok = completed and result.wasSuccessful() and not result.unexpectedSuccesses and not stand_in_errors
    if not ok:
        ids = None if (stand_in_errors or not completed) else again(result)
        with SupervisedRun() as supervisor:
            return finish_failures(index, total, ids, supervisor=supervisor)
    if not chosen_own:
        print(f"Shard {index}/{total} ran no test.", flush=True)
        return 5                  # what unittest itself answers from Python 3.12 on
    return 0


class _SingleOptionAction(argparse.Action):
    """Reject repeated occurrences of a CLI option instead of silently overwriting earlier values."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            label = option_string or ("--" + self.dest)
            parser.error(f"argument {label}: may not be specified more than once")
        setattr(namespace, self.dest, values)


def nonempty_test_id(text):
    if not isinstance(text, str) or not text.strip():
        raise argparse.ArgumentTypeError("must be a non-empty test id")
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--shard", action=_SingleOptionAction, type=shard, metavar="K/N",
                      help="run the K-th of N shards, and once more alone what failed")
    mode.add_argument("--check", action=_SingleOptionAction, type=positive_int, metavar="N",
                      help="print N shards and fail unless they hold every test once")
    mode.add_argument("--only", action=_SingleOptionAction, nargs="+", type=nonempty_test_id, metavar="TEST",
                      help="run the tests with these ids")
    parser.add_argument("-j", "--jobs", action=_SingleOptionAction, type=jobs_spec, default=None, metavar="N",
                        help="worker processes for --shard (positive integer or 'auto'; default: 1)")
    args = parser.parse_args(argv)
    if args.check is not None:
        return check(args.check)
    if args.only:
        chosen_targets, stand_in_errors = [], []
        result = as_unittest(lambda tests: _select_named(tests, args.only, chosen_targets, stand_in_errors))
        return int(not _targets_ok(result, chosen_targets, args.only, stand_in_errors, must_pass=False))
    index, total = args.shard
    is_auto, workers = (False, 1) if args.jobs is None else args.jobs
    if is_auto or workers > 1:
        return run_parallel_shard(index, total, workers)
    return run_single_shard(index, total)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        sys.exit(run_worker(sys.argv[2:]))
    if sys.argv[1:2] == ["--rerun"]:
        sys.exit(run_rerun(sys.argv[2:]))
    rc = main()
    if rc == 130:
        os._exit(rc)
    sys.exit(rc)
