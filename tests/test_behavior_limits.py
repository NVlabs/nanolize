# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Memory and process limits on behavior checks (issue #85).

A regular behavior check runs under the default limits (verification.behavior_limits) where its
caller named none, and under its own where it did. On Linux a step under limits runs in a transient
systemd user scope of its own (user_scope.wrap: OOMPolicy=continue, MemoryMax where the host
supports it), and a check ended for its limit is a regression to repair
(repair_policy.classify_verification_failures: failure_kind "limit_exceeded"), never a gap. These
tests mock the host (memory size, workers, systemd-run, cgroups) so they run anywhere.
"""
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nanolize import (
    check_executor,
    execution,
    execution_backends,
    pair,
    step_launcher,
    user_scope,
    verification,
)
from nanolize.repair_policy import classify_verification_failures


def plain_check(**more):
    made, = verification._checks([{"name": "plain", "argv": [sys.executable, "-c", "pass"], "timeout": 30, **more}])
    return made


class BehaviorLimitsTests(unittest.TestCase):
    def test_no_memory_read_gives_processes_only_and_limited_is_unchanged(self):
        with patch.object(pair, "memory_gb", return_value=None):
            self.assertEqual(verification.behavior_limits(), {"processes": verification.LIMITS["processes"]})
        self.assertEqual(verification.limited({"name": "c"}),
                         {"name": "c", "_limits": {"processes": verification.LIMITS["processes"]}})

    def test_memory_is_the_share_shared_among_workers_above_the_floor(self):
        with patch.object(pair, "memory_gb", return_value=32.0), \
                patch.object(check_executor, "workers", return_value=4):
            share = int(verification.MEMORY_SHARE * 32.0 * 2 ** 30)
            allowed = max(share // 4, min(share // 2, 4 * 2 ** 30))
            self.assertEqual(verification.behavior_limits(),
                             {"processes": verification.LIMITS["processes"],
                              "memory_mb": max(1, allowed // (1024 * 1024))})

    def test_a_lone_check_keeps_a_floor_of_the_share_not_a_workers_slice(self):
        # 16 workers configured but one check running: its cap is the floor (half the share, at most
        # four gibibytes), not a sixteenth of the machine.
        with patch.object(pair, "memory_gb", return_value=16.0), \
                patch.object(check_executor, "workers", return_value=16):
            self.assertEqual(verification.behavior_limits()["memory_mb"], 4 * 1024)

    def test_workers_never_below_one_and_memory_never_below_one_megabyte(self):
        with patch.object(pair, "memory_gb", return_value=0.000001), \
                patch.object(check_executor, "workers", return_value=0):
            self.assertEqual(verification.behavior_limits()["memory_mb"], 1)

    def test_a_check_without_limits_gets_the_defaults_and_one_with_limits_keeps_them(self):
        captured = {}

        def run_process(root, check, **options):
            captured.update(check)
            return {"status": "passed", "exit_code": 0, "stdout": "", "stderr": ""}

        def with_limits(limits):
            check = plain_check()
            check["_limits"] = limits  # _checks takes no _limits of its own: a caller's, put on after
            return check

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(verification, "behavior_limits", return_value={"processes": 7}) as defaults, \
                    patch.object(verification, "_run_process", run_process):
                verification._run_check_once(root, plain_check())
                self.assertEqual((captured["_limits"], captured.get("_limits_default")), ({"processes": 7}, True))
                defaults.assert_called_once_with()
                captured.clear()
                verification._run_check_once(root, with_limits({"processes": 9, "memory_mb": 5}))
                self.assertEqual(captured["_limits"], {"processes": 9, "memory_mb": 5})
                self.assertNotIn("_limits_default", captured)
                defaults.assert_called_once_with()  # named limits win: the defaults were not asked again
                captured.clear()
                verification._run_check_once(root, with_limits(None))
                self.assertEqual((captured["_limits"], captured.get("_limits_default")), ({"processes": 7}, True))

    def test_a_compiled_check_gets_no_behavior_limits(self):
        # Its build steps and built program keep _step's limits (limited's defaults), as before.
        seen = {}

        def run_compiled(root, check, started=None, tracked=None):
            seen.update(check)
            return {"status": "passed", "exit_code": 0}

        compiled = plain_check()
        compiled["argv"] = [verification.COMPILED, "cpp", "test"]
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(verification, "behavior_limits") as defaults, \
                    patch.object(verification, "_run_compiled", run_compiled):
                verification._run_check_once(Path(directory), compiled)
        defaults.assert_not_called()
        self.assertNotIn("_limits", seen)

    def test_a_runtime_check_ended_for_a_limit_keeps_that_status(self):
        over = {"status": verification.OVER_LIMIT, "exit_code": None,
                "limit": {"kind": "memory", "allowed": 100, "seen": 101}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scratch = Path(directory) / "scratch"
            scratch.mkdir()
            with patch.object(verification.runtime_guard, "resolved_policy", return_value={}), \
                    patch.object(verification.runtime_guard, "child_command", return_value=["audit"]), \
                    patch("nanolize.confinement.scratch", return_value=str(scratch)), \
                    patch.object(verification, "_run_process", return_value=dict(over)):
                result = verification._run_check_once(root, plain_check(runtime={"python": True, "modules": ["pkg"]}))
            self.assertEqual(result["status"], verification.OVER_LIMIT)
            self.assertEqual(result["runtime"]["status"], "incomplete")

    @unittest.skipUnless(os.name == "posix" and Path("/bin/true").exists(), "needs /bin/sh and /bin/true")
    def test_the_process_limit_keeps_a_floor_for_shared_uid_hosts(self):
        # The kernel counts the account's tasks host-wide, _tasks only this container's /proc: a cap
        # under the host's true count refuses the step's first fork, so the cap never falls below
        # compiled steps' default floor.
        def cap(counted, processes):
            with patch.object(verification, "_tasks", return_value=counted):
                behind = verification._under_limit(["/bin/true"], {"processes": processes},
                                                   env={"PATH": "/usr/bin:/bin"}, root=None)
            numbers = [int(word) for word in behind[2].replace(";", " ").split() if word.isdigit()]
            return max(numbers)

        self.assertEqual(cap(7, 16), 7 + verification.ROOM_FLOOR)
        self.assertEqual(cap(7, 1000), 7 + 4 * 1000)
        self.assertEqual(cap(1000, 500), 1000 + 4 * 500)
        self.assertEqual(cap(4100, 4096), 32768)
        self.assertEqual(cap(30000, 4096), 30000 + 4 * 4096)

    @unittest.skipUnless(os.name == "posix" and Path("/bin/sh").exists(), "needs POSIX /bin/sh")
    def test_default_limits_leave_a_checks_environment_as_it_is_without_limits(self):
        # A check under the default limits sees the environment it has without limits: no step marker
        # (that is for limits a caller named) and no PWD from the shell line that sets its process limit.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def seen(name, check):
                report = root / name
                check = {**check, "argv": [sys.executable, "-c",
                                           "import json, os, pathlib, sys; "
                                           "pathlib.Path(sys.argv[1]).write_text(json.dumps(dict(os.environ)))",
                                           str(report)]}
                result = verification._run_process(root, check)
                self.assertEqual(result["status"], "passed", result)
                return json.loads(report.read_text())

            plain = seen("plain.json", plain_check())
            defaulted = seen("default.json", {**plain_check(), "_limits": verification.behavior_limits(),
                                              "_limits_default": True})
            self.assertEqual(defaulted, plain)
            self.assertNotIn(verification.STEP, defaulted)
            named = seen("named.json", verification.limited(plain_check(), processes=4096))
            self.assertIn(verification.STEP, named)
            self.assertEqual({name: value for name, value in named.items() if name != verification.STEP}, plain)


class UserScopeTests(unittest.TestCase):
    HOST = {"PATH": "/usr/bin:/bin", "XDG_RUNTIME_DIR": "/host/run",
            "DBUS_SESSION_BUS_ADDRESS": "unix:path=/host/bus", "USER": "u", "HOME": "/home/u"}
    CAPS = {"available": True, "memory_max": True, "expand_environment": True,
            "systemd_run": "/usr/bin/systemd-run"}

    def setUp(self):
        user_scope.clear_cache()
        self.addCleanup(user_scope.clear_cache)

    def capabilities(self, caps):
        return patch.object(user_scope, "capabilities", return_value=dict(caps))

    def test_no_scope_available_leaves_argv_unchanged(self):
        argv = ["/bin/true"]
        with self.capabilities({**self.CAPS, "available": False}):
            wrapped, limited = user_scope.wrap(argv, memory_bytes=1024, command_env={})
        self.assertIs(wrapped, argv)
        self.assertFalse(limited)

    def test_wrap_scopes_with_oom_policy_and_memory_cap(self):
        with self.capabilities(self.CAPS):
            wrapped, limited = user_scope.wrap(["/bin/true"], memory_bytes=1234)
        self.assertTrue(limited)
        self.assertEqual(wrapped[0], "/usr/bin/systemd-run")
        self.assertIn("--property=OOMPolicy=continue", wrapped)
        self.assertIn("--property=MemoryMax=1234", wrapped)
        self.assertNotIn("--property=MemorySwapMax=0", wrapped)
        self.assertIn("--expand-environment=no", wrapped)
        self.assertEqual(wrapped[-1], "/bin/true")
        with self.capabilities({**self.CAPS, "swap_max": True}):
            wrapped, limited = user_scope.wrap(["/bin/true"], memory_bytes=1234)
        self.assertTrue(limited)
        self.assertIn("--property=MemorySwapMax=0", wrapped)

    def test_an_old_systemd_without_the_capability_still_scopes(self):
        with self.capabilities({**self.CAPS, "expand_environment": False}):
            wrapped, limited = user_scope.wrap(["/bin/true"], memory_bytes=1234)
        self.assertTrue(limited)
        self.assertNotIn("--expand-environment=no", wrapped)
        self.assertIn("--property=MemoryMax=1234", wrapped)

    def test_without_memory_support_the_scope_is_made_without_the_cap(self):
        with self.capabilities({**self.CAPS, "memory_max": False}):
            wrapped, limited = user_scope.wrap(["/bin/true"], memory_bytes=1234)
        self.assertFalse(limited)
        self.assertEqual(wrapped[0], "/usr/bin/systemd-run")
        self.assertFalse(any(part.startswith("--property=MemoryMax=") for part in wrapped))

    def test_the_command_gets_its_own_environment_back_through_the_host_env(self):
        command_env = {"PATH": "/restricted", "XDG_RUNTIME_DIR": "/command/run"}
        with self.capabilities(self.CAPS), \
                patch.object(user_scope.shutil, "which", return_value="/usr/bin/env") as which:
            wrapped, _ = user_scope.wrap(["/bin/true"], command_env=command_env, environ=self.HOST)
        # env(1) is looked for on the host's PATH, never the command's restricted one. Its options
        # come first, then its assignments, then the command: env stops reading options at the first
        # assignment, so a -u or -- after one is the command's name to it (exit 127).
        which.assert_called_once_with("env", path=self.HOST["PATH"])
        command = wrapped[wrapped.index("--") + 1:]
        self.assertEqual(command, ["/usr/bin/env", "-u", "DBUS_SESSION_BUS_ADDRESS",
                                   "-u", "INVOCATION_ID", "-u", "JOURNAL_STREAM",
                                   "XDG_RUNTIME_DIR=/command/run", "/bin/true"])

    @unittest.skipUnless(os.name == "posix" and Path("/usr/bin/env").exists(), "needs /usr/bin/env")
    def test_the_restored_environment_is_the_commands_when_executed(self):
        program = [sys.executable, "-c", "import os; print(os.environ.get('XDG_RUNTIME_DIR')); "
                                          "print(os.environ.get('DBUS_SESSION_BUS_ADDRESS')); "
                                          "print(os.environ.get('INVOCATION_ID')); "
                                          "print(os.environ.get('JOURNAL_STREAM'))"]
        command_env = {"PATH": "/usr/bin:/bin", "XDG_RUNTIME_DIR": "/command/run",
                       "INVOCATION_ID": "original"}
        with self.capabilities(self.CAPS):
            wrapped, _ = user_scope.wrap(program, command_env=command_env, environ=self.HOST)
        command = wrapped[wrapped.index("--") + 1:]
        # What the scope itself adds and changes is what the command does not see.
        launch = {**user_scope.launch_environment(command_env, self.HOST),
                  "INVOCATION_ID": "scope", "JOURNAL_STREAM": "scope"}
        ran = subprocess.run(command, env=launch, capture_output=True, text=True, timeout=30)
        self.assertEqual((ran.returncode, ran.stdout.splitlines()),
                         (0, ["/command/run", "None", "original", "None"]), ran.stderr)

    def test_without_an_env_helper_the_command_is_started_as_it_was(self):
        argv = ["/bin/true"]
        with self.capabilities(self.CAPS), \
                patch.object(user_scope.shutil, "which", return_value=None):
            wrapped, limited = user_scope.wrap(argv, command_env={"PATH": "/restricted"}, environ=self.HOST)
        self.assertIs(wrapped, argv)
        self.assertFalse(limited)

    def test_launch_environment_carries_the_hosts_bus_variables(self):
        launch = user_scope.launch_environment({"PATH": "/x"}, environ=self.HOST)
        self.assertEqual((launch["XDG_RUNTIME_DIR"], launch["DBUS_SESSION_BUS_ADDRESS"]),
                         ("/host/run", "unix:path=/host/bus"))
        self.assertEqual(user_scope.launch_environment({"XDG_RUNTIME_DIR": "/y"}, environ={"PATH": "/z"}), {})

    def test_wrap_with_tasks_max_where_supported(self):
        with self.capabilities({**self.CAPS, "tasks_max": True}):
            wrapped, _ = user_scope.wrap(["/bin/true"], tasks=4096)
        self.assertIn("--property=TasksMax=4096", wrapped)
        with self.capabilities({**self.CAPS, "tasks_max": False}):
            wrapped, _ = user_scope.wrap(["/bin/true"], tasks=4096)
        self.assertFalse(any(part.startswith("--property=TasksMax=") for part in wrapped))

    def test_capabilities_fall_back_to_a_probe_without_expand_environment(self):
        seen = []

        def probe(executable, host, memory=False, expand_environment=True, tasks=False, swap_max=False):
            seen.append((memory, swap_max, tasks, expand_environment))
            if expand_environment:  # an old systemd-run rejects the unknown option
                return False
            if swap_max:  # an older systemd without MemorySwapMax=0
                return False
            return True

        with patch.object(user_scope, "_probe", probe), \
                patch.object(user_scope.shutil, "which", return_value="/usr/bin/systemd-run"), \
                patch.object(user_scope.sys, "platform", "linux"), \
                patch.object(user_scope.os, "name", "posix"):
            caps = user_scope.capabilities(self.HOST)
        self.assertEqual((caps["available"], caps["expand_environment"], caps["memory_max"],
                          caps["swap_max"], caps["tasks_max"]), (True, False, True, False, True))
        self.assertEqual(seen, [(False, False, False, True), (False, False, False, False),
                                (True, True, False, False), (True, False, False, False),
                                (False, False, True, False)])

    def test_capabilities_are_cached_per_host_environment(self):
        calls = []

        def probe(executable, host, memory=False, expand_environment=True, tasks=False, swap_max=False):
            calls.append((memory, swap_max, tasks))
            return True

        with patch.object(user_scope, "_probe", probe), \
                patch.object(user_scope.shutil, "which", return_value="/usr/bin/systemd-run"), \
                patch.object(user_scope.sys, "platform", "linux"), \
                patch.object(user_scope.os, "name", "posix"):
            first = user_scope.capabilities(self.HOST)
            second = user_scope.capabilities(self.HOST)
            probed = len(calls)
            user_scope.clear_cache()
            user_scope.capabilities(self.HOST)
        self.assertEqual(first, second)
        self.assertEqual(probed, 3)  # the plain, MemoryMax (+MemorySwapMax) and TasksMax probes, once
        self.assertEqual(len(calls), 6)


class LaunchedSettingsTests(unittest.TestCase):
    def settings(self, **more):
        limits = more.pop("limits", {"processes": 4096})
        return verification._launched(["true"], limits, 100 * 1024 * 1024, 3, **more)[6]

    def test_a_step_that_does_not_ask_keeps_its_settings(self):
        settings = self.settings()
        self.assertIn("tasks=3072,", settings + ",")
        self.assertNotIn("most=", settings)
        self.assertNotIn("oom=", settings)

    def test_oom_asks_for_the_oom_kills_without_changing_what_most_asks(self):
        settings = self.settings(oom=True)
        self.assertTrue(settings.endswith(",oom=1"), settings)
        self.assertNotIn("most=", settings)
        self.assertNotIn("oom=", self.settings(most=True))


class OomKillCountTests(unittest.TestCase):
    def tree(self, own_text, files):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        own = root / "cgroup"
        own.write_text(own_text)
        base = root / "cgroupfs"
        for relative, text in files.items():
            path = base / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return str(own), str(base)

    def test_cgroup_v2_prefers_oom_kill_over_oom(self):
        own, root = self.tree("0::/user.slice/app.scope\n",
                              {"user.slice/app.scope/memory.events": "oom_kill 3\noom 5\n"})
        self.assertEqual(step_launcher.oom_kill_count(own, root), 3)

    def test_cgroup_v2_falls_back_to_oom(self):
        own, root = self.tree("0::/app.scope\n", {"app.scope/memory.events": "oom 7\n"})
        self.assertEqual(step_launcher.oom_kill_count(own, root), 7)

    def test_cgroup_v1_reads_memory_oom_control(self):
        own, root = self.tree("5:memory:/user.slice/app\n",
                              {"memory/user.slice/app/memory.oom_control": "oom_kill 4\n"})
        self.assertEqual(step_launcher.oom_kill_count(own, root), 4)

    def test_an_unreadable_group_is_none(self):
        self.assertIsNone(step_launcher.oom_kill_count("/no/such/cgroup", "/no/such/root"))
        own, root = self.tree("garbage\n", {})
        self.assertIsNone(step_launcher.oom_kill_count(own, root))


@unittest.skipUnless(os.name == "posix", "a step under limits is started through the launcher on POSIX only")
class ScopedStepTests(unittest.TestCase):
    """_run_process with a fake launcher and a fake scope wrapper: which settings the launcher is
    started with is what user_scope.wrap decided."""

    RECORD = b"reaper 1\nexit 0\nwall 0.1\ncpu 0.1\nrss 2048\ndone\n"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)
        self.capture = self.tree / "argv.txt"
        self.launcher = (
            "import os, sys\n"
            "open(%r, 'w').write('\\n'.join(sys.argv))\n"
            "os.write(int(sys.argv[1]), %r)\n"
            "os._exit(0)\n" % (str(self.capture), self.RECORD))
        self.caps = {"available": True, "memory_max": True, "expand_environment": True,
                     "systemd_run": "/usr/bin/systemd-run"}
        self.wraps = []

    def shim(self, argv):
        code = ("import os, sys; os.execv(sys.argv[1], sys.argv[1:])")
        return [sys.executable, "-I", "-c", code, *argv]

    def run_step(self, wrap, launcher=None, check=None, caps=None):
        check = check or verification.limited(plain_check(), processes=4096, memory_mb=100)
        with patch.object(verification, "_LAUNCHER", [launcher or self.launcher]), \
                patch.object(verification, "_under_limit",
                             lambda command, limits, env=None, root=None: command), \
                patch.object(user_scope, "usable", return_value=True), \
                patch.object(user_scope, "capabilities", return_value=dict(caps or self.caps)), \
                patch.object(user_scope, "wrap", wrap):
            return verification._run_process(self.tree, check)

    def settings(self):
        return [line for line in self.capture.read_text().splitlines() if line.startswith("tasks=")]

    def test_a_scoped_step_with_a_cap_asks_the_launcher_for_its_oom_kills(self):
        def wrap(argv, **more):
            self.wraps.append((list(argv), more))
            return self.shim(argv), True

        result = self.run_step(wrap)
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(len(self.settings()), 1)
        self.assertIn("oom=1", self.settings()[0])
        self.assertNotIn("most=", self.settings()[0])

    def test_a_tasks_scoped_step_carries_the_rooms_tasks_max(self):
        seen = {}

        def wrap(argv, **more):
            seen.update(more)
            return self.shim(argv), True

        result = self.run_step(wrap, caps={**self.caps, "tasks_max": True})
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(seen.get("tasks"), max(verification.ACCOUNT_ROOM * 4096, verification.ROOM_FLOOR))

    def test_a_scope_that_cannot_be_made_starts_the_step_without_oom(self):
        def wrap(argv, **more):
            self.wraps.append(list(argv))
            return argv, False

        result = self.run_step(wrap)
        self.assertEqual(result["status"], "passed", result)
        self.assertNotIn("oom=", self.settings()[0])

    def test_a_scope_without_the_cap_does_not_ask_for_oom_kills(self):
        def wrap(argv, **more):
            self.wraps.append(more.get("memory_bytes"))
            if more.get("memory_bytes"):
                return self.shim(argv), False  # scoped, but the cap was not applied
            return self.shim(argv), False

        result = self.run_step(wrap)
        self.assertEqual(result["status"], "passed", result)
        self.assertNotIn("oom=", self.settings()[0])
        self.assertEqual(self.wraps, [100 * 1024 * 1024 + verification.SCOPE_MEMORY_HEADROOM, None])

    def test_a_scope_that_fails_when_started_is_started_again_without_one(self):
        def wrap(argv, **more):
            self.wraps.append(list(argv))
            # systemd-run in place of the scope: it ends at once with status 1, before the launcher.
            return [sys.executable, "-I", "-c", "import sys; sys.exit(1)"], True

        check = verification.limited(plain_check(), processes=4096, memory_mb=100)
        with patch.object(verification, "_LAUNCHER", [self.launcher]), \
                patch.object(verification, "_under_limit",
                             lambda command, limits, env=None, root=None: command), \
                patch.object(user_scope, "usable", return_value=True), \
                patch.object(user_scope, "capabilities", return_value=dict(self.caps)), \
                patch.object(user_scope, "wrap", wrap), \
                patch.object(user_scope, "clear_cache", wraps=user_scope.clear_cache) as cleared:
            result = verification._run_process(self.tree, check)
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(len(self.wraps), 1)  # the retry was not scoped again
        cleared.assert_called_once_with()
        self.assertNotIn("oom=", self.settings()[0])

    def test_a_timed_out_step_in_a_capped_scope_is_not_over_its_memory(self):
        def wrap(argv, **more):
            return self.shim(argv), True

        hanging = "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\ntime.sleep(60)\n"
        check = verification.limited(plain_check(timeout=0.2), processes=4096, memory_mb=100)
        with patch.object(verification, "END_SECONDS", 0.1):
            result = self.run_step(wrap, launcher=hanging, check=check)
        self.assertEqual(result["status"], "timed_out", result)
        self.assertNotIn("limit", result)


def classified(check, baseline, current):
    plan = {"selection": {"kept": ["core"]}, "manifest": {"capabilities": [{"id": "core"}], "checks": [
        {"name": check["name"], "capabilities": ["core"], "compare": check.get("compare", "exit"),
         "timeout": check["timeout"], "argv": check["argv"]}]}}
    report = {"checks": [{"name": check["name"], "scope": "retained", "status": "regressed",
                          "baseline": baseline, "current": current}]}
    return plan, classify_verification_failures(plan, report), report


class LimitExceededRepairTests(unittest.TestCase):
    PASSED = {"status": "passed", "exit_code": 0, "stdout_sha256": "a" * 64, "stderr_sha256": "b" * 64,
              "duration_seconds": 1}
    OVER = {"status": verification.OVER_LIMIT, "exit_code": None,
            "limit": {"kind": "memory", "allowed": 100, "seen": 101},
            "case_status": {"t.py::a": "passed", "t.py::b": "passed"}}

    def test_a_candidate_over_a_limit_is_repairable(self):
        check = plain_check()
        _, decision, _ = classified(check, {**self.PASSED, "case_status": self.OVER["case_status"]}, self.OVER)
        self.assertEqual([(item["failure_kind"], item["current_status"]) for item in decision["failed_checks"]],
                         [("limit_exceeded", verification.OVER_LIMIT)])
        self.assertEqual(decision["failed_checks"][0]["limit"],
                         {"kind": "memory", "allowed": 100, "seen": 101})  # which limit, for the author
        self.assertEqual(decision["unverified_checks"], [])

    def test_an_original_over_a_limit_is_a_baseline_gap(self):
        _, decision, _ = classified(plain_check(), self.OVER, self.PASSED)
        self.assertEqual(decision["failed_checks"], [])
        self.assertEqual([item["reason"] for item in decision["unverified_checks"]],
                         ["original_baseline_not_passed"])

    def test_unresolved_failures_name_the_limit_and_count_the_originally_passing_tests(self):
        check = plain_check()
        baseline = {**self.PASSED, "case_status": self.OVER["case_status"]}
        plan, _, report = classified(check, baseline, self.OVER)
        [failure] = execution._unresolved_failures(plan, report)
        self.assertEqual((failure["problem"], failure["tests"], failure["count"]),
                         ("exceeded the memory limit", [], 2))
        plan, _, report = classified(check, baseline, {**self.OVER, "limit": {"kind": "processes"}})
        [failure] = execution._unresolved_failures(plan, report)
        self.assertEqual(failure["problem"], "exceeded the processes limit")
        plan, _, report = classified(check, baseline, {**self.OVER, "limit": {"kind": "widgets"}})
        [failure] = execution._unresolved_failures(plan, report)
        self.assertEqual(failure["problem"], "exceeded its resource limit")


class LocalBackendWorkerTests(unittest.TestCase):
    """A detached worker is started as it was, never in a user scope: a scope under
    user@<uid>.service ends with the last session where lingering is off, and the worker
    must outlive it. The checks it runs are scoped one by one instead."""

    def submit(self, wrap):
        started = {}

        class FakeProcess:
            pid = 424242

            def terminate(self):
                started["terminated"] = True

            def wait(self, timeout=None):
                return 0

            def kill(self):
                started["killed"] = True

        def popen(argv, **more):
            started.update(argv=argv, **more)
            return FakeProcess()

        @contextlib.contextmanager
        def unlocked(path):
            yield

        with tempfile.TemporaryDirectory() as directory:
            env = {"PATH": os.environ.get("PATH", "")}
            with patch.object(user_scope, "wrap", wrap), \
                    patch.object(execution_backends, "file_lock", unlocked), \
                    patch.object(execution_backends.subprocess, "Popen", popen), \
                    patch.object(execution_backends, "process_identity", return_value={"pid": 424242}):
                handle = execution_backends.LocalBackend().submit(
                    [sys.executable, "-c", "pass"], cwd=directory, env=dict(env),
                    lease_path=str(Path(directory) / "lease.json"), owner="owner")
            self.assertEqual(handle["owner"], "owner")
        return started, env

    def test_a_worker_is_never_started_in_a_scope(self):
        def wrap(argv, **more):
            raise AssertionError("a worker is not scoped")

        started, env = self.submit(wrap)
        self.assertEqual(started["argv"], [sys.executable, "-c", "pass"])
        self.assertEqual(started["env"], env)


if __name__ == "__main__":
    unittest.main()
