# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A pull request's shards (scripts/ci_tests.py): every test runs in one of them, and a failed
shard runs again alone only what a second run can settle."""
import importlib.util
import errno
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ci_tests.py"
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
spec = importlib.util.spec_from_file_location("ci_tests", SCRIPT)
shards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shards)
HEAD = "import json, os, sys, unittest\nfrom pathlib import Path\n"
PASS = "".join("class {0}(unittest.TestCase):\n    def test_one(self): pass\n    def test_two(self): pass\n".format(name)
               for name in ("A", "B"))
# Fails the first time it runs in a tree and passes from then on; a subTest of it does the same.
ONCE = """class Once(unittest.TestCase):
    def test_once(self):
        seen = Path(__file__).with_name("seen")
        if not seen.exists():
            seen.write_text("")
            self.fail("the first time")
    def test_part(self):
        seen = Path(__file__).with_name("part")
        for number in range(2):
            with self.subTest(number=number):
                self.assertTrue(number == 0 or seen.exists())
        seen.write_text("")
"""
ALWAYS = "class Always(unittest.TestCase):\n    def test_fails(self): self.fail('every time')\n"
MANY = "class Many(unittest.TestCase):\n" + "".join("    def test_%d(self): self.fail('no')\n" % n for n in range(6))
SEES = """class Sees(unittest.TestCase):
    def test_what_the_program_is(self):
        Path(os.environ["SEEN"]).write_text(json.dumps([sys.argv, sys.path[:2]]))
"""


def classes(*names):
    """Test classes of two tests each that discovery does not find here: made, not defined."""
    return [type(name, (unittest.TestCase,), {"test_one": lambda self: None, "test_two": lambda self: None})
            for name in names]


def outcome(body):
    """The result of running the one test class whose body this is."""
    made = type("Made", (unittest.TestCase,), body)
    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(made).run(result)
    return result


class DealTests(unittest.TestCase):
    def test_every_class_has_one_shard_whatever_order_they_come_in(self):
        counts = {"m%d.C%d" % (number % 5, number): number % 7 + 1 for number in range(40)}
        durations = {"m0.C0": 90, "m0.C5": 30, "m1.C1": 12}
        where, loads = shards.deal(counts, 4, durations)
        self.assertEqual(set(where), set(counts))
        self.assertEqual(set(where.values()), {0, 1, 2, 3})
        self.assertEqual(shards.deal(dict(reversed(counts.items())), 4, durations), (where, loads))
        # A recorded class weighs what is recorded, another one DEFAULT seconds a test.
        self.assertAlmostEqual(sum(loads), 132 + shards.DEFAULT * sum(tests for name, tests in counts.items()
                                                                    if name not in durations))

    def test_the_longest_classes_go_first_each_to_the_lightest_shard(self):
        where, loads = shards.deal({"a": 1, "b": 1, "c": 1, "d": 1, "e": 1}, 2,
                                   {"a": 100, "b": 90, "c": 30, "d": 20, "e": 10})
        self.assertNotEqual(where["a"], where["b"])
        self.assertEqual((where["c"], where["d"], where["e"]), (where["b"], where["a"], where["a"]))
        self.assertEqual(sorted(loads), [120, 130])

    def test_a_shard_holds_whole_classes_in_the_order_given_and_the_shards_every_test_once(self):
        made = classes("A", "B", "C", "D", "E")
        tests = [cls(name) for name in ("test_one", "test_two") for cls in made]     # classes interleaved
        parts, _ = shards.split(tests, 3, {})
        self.assertEqual(sorted(map(id, tests)), sorted(id(test) for part in parts for test in part))
        for part in parts:
            self.assertTrue(part)
            self.assertEqual(part, [test for test in tests if test in part])
            for other in parts:
                if other is not part:
                    self.assertFalse({type(test) for test in part} & {type(test) for test in other})

    def test_non_positive_or_non_numeric_weights_fall_back_to_default_and_cpu_budget_respects_quotas(self):
        where, loads = shards.deal({"A": 2, "B": 2}, 2, {"A": 0, "B": -5, "C": False})
        self.assertEqual(set(where.values()), {0, 1})
        self.assertEqual(loads, [1.0, 1.0])

        with tempfile.TemporaryDirectory(prefix="nanolize-ci-cgroup-") as tmp:
            base = Path(tmp)
            cg_root = base / "cgroup"
            (cg_root / "kubepods.slice" / "pod1").mkdir(parents=True)
            # Root has no cpu.max, parent is max, leaf caps at 3.5 cores -> ceiling 4.
            (cg_root / "kubepods.slice" / "cpu.max").write_text("max 100000\n", encoding="utf-8")
            (cg_root / "kubepods.slice" / "pod1" / "cpu.max").write_text("350000 100000\n", encoding="utf-8")
            cg_file = base / "self.cgroup"
            cg_file.write_text("0::/kubepods.slice/pod1\n", encoding="utf-8")
            self.assertEqual(shards.cpu_budget(environ={}, cgroup_file=cg_file, cgroup_root=cg_root),
                             min(4, max(1, os.cpu_count() or 1)))
            self.assertEqual(
                shards.cpu_budget(environ={"PYTHON_CPU_COUNT": "2"}, cgroup_file=cg_file, cgroup_root=cg_root),
                min(2, max(1, os.cpu_count() or 1)),
            )

            # cgroup v1 cpu,cpuacct hierarchy: 300000 / 100000 -> 3 cores; -1 unlimited ignored.
            v1_root = base / "cgroup_v1"
            (v1_root / "cpu,cpuacct" / "docker" / "c1").mkdir(parents=True)
            (v1_root / "cpu,cpuacct" / "docker" / "cpu.cfs_quota_us").write_text("-1\n", encoding="utf-8")
            (v1_root / "cpu,cpuacct" / "docker" / "cpu.cfs_period_us").write_text("100000\n", encoding="utf-8")
            (v1_root / "cpu,cpuacct" / "docker" / "c1" / "cpu.cfs_quota_us").write_text("300000\n", encoding="utf-8")
            (v1_root / "cpu,cpuacct" / "docker" / "c1" / "cpu.cfs_period_us").write_text("100000\n", encoding="utf-8")
            v1_file = base / "v1.cgroup"
            v1_file.write_text("4:cpu,cpuacct:/docker/c1\n", encoding="utf-8")
            self.assertEqual(shards.cpu_budget(environ={}, cgroup_file=v1_file, cgroup_root=v1_root),
                             min(3, max(1, os.cpu_count() or 1)))


class AgainTests(unittest.TestCase):
    def test_tests_that_failed_are_run_again_each_once_a_part_as_its_test(self):
        def part(self):
            for number in range(3):
                with self.subTest(number=number):
                    self.assertEqual(number, 0)
        result = outcome({"test_fails": lambda self: self.fail("no"), "test_raises": lambda self: 1 / 0,
                          "test_part": part, "test_passes": lambda self: None})
        self.assertEqual(len(result.failures) + len(result.errors), 4)
        self.assertEqual(sorted(shards.again(result)),
                         [__name__ + ".Made.test_fails", __name__ + ".Made.test_part", __name__ + ".Made.test_raises"])

    def test_what_is_no_single_test_or_too_many_is_not_run_again(self):
        self.assertIsNone(shards.again(outcome({"test_passes": lambda self: None})))
        # A fixture of the class: no test of it ran, and none is named.
        broken = outcome({"setUpClass": classmethod(lambda cls: 1 / 0), "test_one": lambda self: None})
        self.assertEqual((broken.testsRun, len(broken.errors)), (0, 1))
        self.assertIsNone(shards.again(broken))
        # A test that was expected to fail and did not is no flaky failure.
        surprise = outcome({"test_fails": lambda self: self.fail("no"),
                            "test_expected": unittest.expectedFailure(lambda self: None)})
        self.assertEqual(len(surprise.unexpectedSuccesses), 1)
        self.assertIsNone(shards.again(surprise))
        failing = {"test_%d" % number: (lambda self: self.fail("no")) for number in range(shards.LIMIT + 1)}
        self.assertIsNone(shards.again(outcome(failing)))
        failing.popitem()
        self.assertEqual(len(shards.again(outcome(failing))), shards.LIMIT)


class Trees(unittest.TestCase):
    def tree(self, **modules):
        """A directory whose tests directory holds only ``modules``."""
        root = Path(tempfile.mkdtemp(prefix="nanolize-ci-tests-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        (root / "tests").mkdir()
        for name, body in modules.items():
            (root / "tests" / (name + ".py")).write_text(HEAD + body)
        return root

    @staticmethod
    def launch(root, *arguments, program=None):
        """The runner in ``root`` (or ``program`` there), with a job summary of its own."""
        environment = {**os.environ, "GITHUB_STEP_SUMMARY": str(root / "summary.md"), "SEEN": str(root / "seen.json")}
        return subprocess.run(program or [sys.executable, str(SCRIPT), *arguments], cwd=root, env=environment,
                              capture_output=True, text=True, timeout=120)

    @staticmethod
    def ran(process):
        return re.findall(r"^\w+ \(([\w.]+)\) \.\.\. ok$", process.stderr, re.M)


class ShardRunTests(Trees):
    def test_the_shards_run_every_test_once_and_each_in_one_run(self):
        root = self.tree(test_first=PASS, test_second=PASS.replace("A", "C").replace("B", "D"), test_third=PASS.replace("B", "E"))
        seen = []
        for index in (1, 2, 3):
            process = self.launch(root, "--shard", "%d/3" % index)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(len(re.findall(r"^Ran \d+ tests? in", process.stderr, re.M)), 1)
            self.assertTrue(self.ran(process))
            seen += self.ran(process)
        expected = [module + "." + cls + "." + test for module, names in
                    (("test_first", "AB"), ("test_second", "CD"), ("test_third", "AE"))
                    for cls in names for test in ("test_one", "test_two")]
        self.assertEqual(sorted(seen), sorted(expected))
        checked = self.launch(root, "--check", "3")
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertIn("12 tests of 6 classes", checked.stdout)
        # More shards than classes leave one empty: the check says so, and that shard fails instead of passing.
        self.assertEqual(self.launch(root, "--check", "7").returncode, 1)
        empty = self.launch(self.tree(test_only=PASS.split("class B")[0]), "--shard", "2/2")
        self.assertEqual(empty.returncode, 5)
        self.assertIn("ran no test", empty.stdout)

    def test_a_shard_is_the_reference_program_with_fewer_tests(self):
        root = self.tree(test_sees=SEES)
        reference = self.launch(root, program=[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
        self.assertEqual(reference.returncode, 0, reference.stderr)
        expected = json.loads((root / "seen.json").read_text())
        self.assertEqual(expected[0][1:], ["discover", "-s", "tests", "-v"])
        for arguments in (("--shard", "1/1"), ("--only", "test_sees.Sees.test_what_the_program_is")):
            (root / "seen.json").unlink()
            self.assertEqual(self.launch(root, *arguments).returncode, 0)
            self.assertEqual(json.loads((root / "seen.json").read_text()), expected, arguments)

    def test_a_module_that_does_not_import_fails_every_shard(self):
        root = self.tree(test_fine=PASS, test_broken="import no_such_module_of_this_test\n")
        for index in (1, 2):
            process = self.launch(root, "--shard", "%d/2" % index)
            self.assertEqual(process.returncode, 1, process.stderr)
            self.assertIn("no_such_module_of_this_test", process.stderr)


class RerunTests(Trees):
    def test_a_test_that_failed_once_passes_alone_and_is_named_as_flaky(self):
        root = self.tree(test_fine=PASS, test_once=ONCE)
        process = self.launch(root, "--shard", "1/1")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertEqual(re.findall(r"^Ran (\d+) tests? in", process.stderr, re.M), ["6", "2"])
        names = ["test_once.Once.test_once", "test_once.Once.test_part"]
        for name in names:
            self.assertIn("::warning title=Flaky test::" + name + " failed in shard 1/1 and passed alone", process.stdout)
        summary = (root / "summary.md").read_text()
        self.assertIn("Flaky: failed in shard 1/1, passed alone", summary)
        self.assertEqual(re.findall(r"^- `(.+)`$", summary, re.M), names)
        # Nothing fails now, so nothing is run again or reported.
        (root / "summary.md").unlink()
        quiet = self.launch(root, "--shard", "1/1")
        self.assertEqual((quiet.returncode, "::warning" in quiet.stdout, (root / "summary.md").exists()), (0, False, False))
        # The tests a shard runs again are loaded as the shard loads them, and only they run.
        alone = self.launch(root, "--only", *names)
        self.assertEqual((alone.returncode, self.ran(alone)), (0, names))
        self.assertNotEqual(self.launch(root, "--only", "test_once.Once.test_no_such").returncode, 0)

    def test_a_test_that_fails_again_alone_fails_the_shard(self):
        root = self.tree(test_fine=PASS, test_once=ONCE, test_always=ALWAYS)
        process = self.launch(root, "--shard", "1/1")
        self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
        self.assertNotIn("::warning", process.stdout)
        self.assertIn("Failed in shard 1/1 and again alone", (root / "summary.md").read_text())

    def test_many_failures_or_a_module_that_does_not_import_are_not_run_again(self):
        many = self.launch(self.tree(test_fine=PASS, test_many=MANY), "--shard", "1/1")
        self.assertEqual(many.returncode, 1)
        self.assertEqual(len(re.findall(r"^Ran \d+ tests? in", many.stderr, re.M)), 1)
        self.assertIn("Not run again", many.stdout)
        root = self.tree(test_fine=PASS, test_broken="import no_such_module_of_this_test\n")
        broken = self.launch(root, "--shard", "1/2")
        self.assertEqual(broken.returncode, 1, broken.stderr)
        self.assertIn("Not run again", broken.stdout)
        self.assertFalse((root / "summary.md").exists())


class ParallelWorkerTests(Trees):
    def test_parallel_workers_run_every_test_once_with_reference_environment_and_argv(self):
        probe = """class ProbeA(unittest.TestCase):
    def test_env_a(self):
        out = Path(os.environ["SEEN"]) / "a.json"
        out.write_text(json.dumps({
            "prog": [sys.argv, sys.path[:2]],
            "tmp": tempfile.gettempdir(),
            "exec": os.environ.get("NANOLIZE_CHECK_EXECUTOR"),
            "pid": os.getpid(),
        }))
class ProbeB(unittest.TestCase):
    def test_env_b(self):
        out = Path(os.environ["SEEN"]) / "b.json"
        out.write_text(json.dumps({
            "prog": [sys.argv, sys.path[:2]],
            "tmp": tempfile.gettempdir(),
            "exec": os.environ.get("NANOLIZE_CHECK_EXECUTOR"),
            "pid": os.getpid(),
        }))
"""
        # Same shard across 2 workers + a deterministic module-level SkipTest:
        # distinct worker PIDs run in parallel with identical argv, sys.path, tempdir, and env.
        iso_root = self.tree(
            test_probes="import tempfile\n" + probe,
            test_mod_skip='raise unittest.SkipTest("optional dependency absent")\n',
        )
        (iso_root / "seen.json").mkdir()
        self.assertEqual(
            self.launch(iso_root, program=[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]).returncode,
            0,
        )
        expected = json.loads((iso_root / "seen.json" / "a.json").read_text())
        (iso_root / "seen.json" / "a.json").unlink()
        (iso_root / "seen.json" / "b.json").unlink()
        iso_proc = self.launch(iso_root, "--shard", "1/1", "--jobs", "2")
        self.assertEqual(iso_proc.returncode, 0, iso_proc.stderr)
        rec_a = json.loads((iso_root / "seen.json" / "a.json").read_text())
        rec_b = json.loads((iso_root / "seen.json" / "b.json").read_text())
        for key in ("prog", "tmp", "exec"):
            self.assertEqual(rec_a[key], expected[key], key)
            self.assertEqual(rec_b[key], expected[key], key)
        self.assertNotEqual(rec_a["pid"], rec_b["pid"])

        # Multi-shard + multi-worker covers every test across the suite exactly once.
        root = self.tree(
            test_first=PASS,
            test_second=PASS.replace("A", "C").replace("B", "D"),
            test_third=PASS.replace("B", "E"),
        )
        ran_all = []
        for index in (1, 2):
            process = self.launch(root, "--shard", "%d/2" % index, "--jobs", "2")
            self.assertEqual(process.returncode, 0, process.stderr)
            ran_all += self.ran(process)
        self.assertEqual(len(ran_all), 12)
        self.assertEqual(len(set(ran_all)), 12)

        # Spare workers beyond class count and truly empty shards (even with a ModuleSkipped stand-in) behave cleanly.
        one_cls = self.tree(
            test_only=PASS.split("class B")[0],
            test_mod_skip='raise unittest.SkipTest("optional")\n',
        )
        ok_proc = self.launch(one_cls, "--shard", "1/2", "--jobs", "2")
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
        self.assertEqual(len(re.findall(r"^Ran \d+ tests? in", ok_proc.stderr, re.M)), 1)
        for jobs in ("1", "2"):
            empty_proc = self.launch(one_cls, "--shard", "2/2", "--jobs", jobs)
            self.assertEqual(empty_proc.returncode, 5, jobs)
            self.assertIn("ran no test", empty_proc.stdout)

        # Invalid non-positive CLI counts are rejected by argparse (rc 2).
        self.assertEqual(self.launch(one_cls, "--check", "0").returncode, 2)
        self.assertEqual(self.launch(one_cls, "--shard", "1/1", "--jobs", "0").returncode, 2)

    def test_parallel_workers_rerun_flaky_failures_across_classes_with_identical_path(self):
        # Two distinct classes on separate workers fail once (recording PATH) and pass together in one rerun.
        flaky_two = """class OnceA(unittest.TestCase):
    def test_a(self):
        marker = Path(__file__).with_name("once_a.json")
        if not marker.exists():
            marker.write_text(json.dumps(os.environ.get("PATH", "")))
            self.fail("worker a first run")
        self.assertEqual(os.environ.get("PATH", ""), json.loads(marker.read_text()))
        first = os.environ.get("PATH", "").split(os.pathsep)[0]
        git_link = Path(first) / "git"
        if git_link.is_symlink():
            self.assertTrue(Path(os.readlink(git_link)).is_absolute())

class OnceB(unittest.TestCase):
    def test_b(self):
        marker = Path(__file__).with_name("once_b")
        for step in range(2):
            with self.subTest(step=step):
                self.assertTrue(step == 0 or marker.exists())
        marker.write_text("")
"""
        flaky_root = self.tree(test_flaky_pair=flaky_two)
        flaky_proc = self.launch(flaky_root, "--shard", "1/1", "--jobs", "2")
        self.assertEqual(flaky_proc.returncode, 0, flaky_proc.stdout + flaky_proc.stderr)
        for name in ("test_flaky_pair.OnceA.test_a", "test_flaky_pair.OnceB.test_b"):
            self.assertIn("::warning title=Flaky test::" + name + " failed in shard 1/1 and passed alone",
                          flaky_proc.stdout)

        # Persistent failure across workers fails shard after single-process rerun.
        always_root = self.tree(test_fine=PASS, test_once=ONCE, test_always=ALWAYS)
        always_proc = self.launch(always_root, "--shard", "1/1", "--jobs", "2")
        self.assertEqual(always_proc.returncode, 1)
        self.assertIn("Failed in shard 1/1 and again alone", (always_root / "summary.md").read_text())

        # Combined failures across workers exceeding LIMIT (3 + 3 = 6 > 5) are not rerun.
        three_a = "class FailA(unittest.TestCase):\n" + "".join("    def test_%d(self): self.fail('a')\n" % n for n in range(3))
        three_b = "class FailB(unittest.TestCase):\n" + "".join("    def test_%d(self): self.fail('b')\n" % n for n in range(3))
        many_proc = self.launch(self.tree(test_a=three_a, test_b=three_b), "--shard", "1/1", "--jobs", "2")
        self.assertEqual(many_proc.returncode, 1)
        self.assertIn("Not run again", many_proc.stdout)

        # Consistent module import failure fails cleanly once without rerunning.
        broken_root = self.tree(test_fine=PASS, test_broken="import no_such_module_of_this_test\n")
        broken_proc = self.launch(broken_root, "--shard", "1/2", "--jobs", "2")
        self.assertEqual(broken_proc.returncode, 1)
        self.assertIn("no_such_module_of_this_test", broken_proc.stderr)
        self.assertIn("Not run again", broken_proc.stdout)

    def test_single_worker_import_error_or_discovery_drift_never_passes_silently(self):
        # --check also rejects a module that fails to load, while permitting ModuleSkipped.
        chk_broken = self.tree(test_pair=PASS, test_broken="import no_such_module_for_check\n")
        self.assertEqual(self.launch(chk_broken, "--check", "2").returncode, 1)
        chk_skip = self.tree(test_pair=PASS, test_opt='raise unittest.SkipTest("optional")\n')
        self.assertEqual(self.launch(chk_skip, "--check", "2").returncode, 0)

        # Worker-1-only ImportError on an otherwise empty module must fail with diagnostics and no retry.
        w1_import_err = """if getattr(sys, "orig_argv", None) and "--worker" in sys.orig_argv and sys.orig_argv[-2] == "1":
    raise ImportError("boom_only_on_worker_1")
"""
        err_root = self.tree(test_pair=PASS, test_w1_broken=w1_import_err)
        err_proc = self.launch(err_root, "--shard", "1/1", "--jobs", "2")
        self.assertEqual(err_proc.returncode, 1, err_proc.stdout + err_proc.stderr)
        self.assertIn("boom_only_on_worker_1", err_proc.stderr)
        self.assertIn("Discovery mismatch", err_proc.stdout)
        self.assertNotIn("::warning", err_proc.stdout)

        # Worker-1-only extra class AA shifting B out of execution must fail even when total testsRun matches.
        w1_drift = """class A(unittest.TestCase):
    def test_one(self): pass
if getattr(sys, "orig_argv", None) and "--worker" in sys.orig_argv and sys.orig_argv[-2] == "1":
    class AA(unittest.TestCase):
        def test_extra(self): pass
class B(unittest.TestCase):
    def test_one(self): pass
"""
        drift_root = self.tree(test_drift=w1_drift)
        drift_proc = self.launch(drift_root, "--shard", "1/1", "--jobs", "2")
        self.assertEqual(drift_proc.returncode, 1, drift_proc.stdout + drift_proc.stderr)
        self.assertIn("Discovery mismatch", drift_proc.stdout)

    def test_class_fixtures_and_strict_rerun_verification_prevent_false_flaky_greens(self):
        # Single-class setUpClass error -> rc 1 (never rc 5), and setUpClass SkipTest -> rc 0 (never rc 5).
        cls_err = self.tree(test_cls_err="""class BrokenFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise RuntimeError("fixture exploded")
    def test_one(self): pass
""")
        cls_skip = self.tree(test_cls_skip="""class SkippedFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise unittest.SkipTest("fixture skipped")
    def test_one(self): pass
""")
        for jobs in ("1", "2"):
            err_res = self.launch(cls_err, "--shard", "1/1", "--jobs", jobs)
            self.assertEqual(err_res.returncode, 1, jobs + ": " + err_res.stdout + err_res.stderr)
            self.assertIn("Not run again", err_res.stdout)
            skip_res = self.launch(cls_skip, "--shard", "1/1", "--jobs", jobs)
            self.assertEqual(skip_res.returncode, 0, jobs + ": " + skip_res.stdout + skip_res.stderr)

        # Rerun must reject method skip, setUpClass skip, early os._exit(0), and rerun-only ImportError.
        cases = [
            ("method_skip", """class FlakySkip(unittest.TestCase):
    def test_it(self):
        m = Path(__file__).with_name("m")
        if not m.exists():
            m.write_text("")
            self.fail("first")
        self.skipTest("skipped on rerun")
""", 'raise unittest.SkipTest("unrelated module skip")\n'),
            ("class_skip", """class FlakyClassSkip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if Path(__file__).with_name("m").exists():
            raise unittest.SkipTest("class skipped on rerun")
    def test_it(self):
        Path(__file__).with_name("m").write_text("")
        self.fail("first")
""", 'raise unittest.SkipTest("unrelated module skip")\n'),
            ("early_exit", """class FlakyExit(unittest.TestCase):
    def test_it(self):
        m = Path(__file__).with_name("m")
        if not m.exists():
            m.write_text("")
            self.fail("first")
        os._exit(0)
""", PASS),
            ("rerun_import_err", """class FlakyTarget(unittest.TestCase):
    def test_it(self):
        m = Path(__file__).with_name("m")
        if not m.exists():
            m.write_text("")
            self.fail("first")
""", """if getattr(sys, "orig_argv", None) and "--rerun" in sys.orig_argv:
    raise ImportError("broken_only_in_rerun")
"""),
            ("expected_failure_not_pass", """class ExpectedFailTarget(unittest.TestCase):
    def setUp(self):
        m = Path(__file__).with_name("m")
        if not m.exists():
            m.write_text("")
            raise RuntimeError("transient setup error")
    @unittest.expectedFailure
    def test_it(self):
        self.fail("still failing as expected, not passed alone")
""", PASS),
        ]
        for label, target_body, extra_body in cases:
            with self.subTest(case=label):
                root = self.tree(test_target=target_body, test_extra=extra_body)
                for jobs in ("1", "2"):
                    for marker in (root / "tests" / "m",):
                        if marker.exists():
                            marker.unlink()
                    proc = self.launch(root, "--shard", "1/1", "--jobs", jobs)
                    self.assertEqual(proc.returncode, 1, f"{label} -j{jobs}: " + proc.stdout + proc.stderr)
                    self.assertNotIn("::warning", proc.stdout)

        # Public --only must require each named target to actually run once (rejecting setUpClass skip and alias dup).
        self.assertEqual(
            self.launch(cls_skip, "--only", "test_cls_skip.SkippedFixture.test_one").returncode,
            1,
        )
        dup_root = self.tree(
            test_orig="class Dup(unittest.TestCase):\n    def test_one(self): pass\n",
            test_alias="from test_orig import Dup\n",
        )
        self.assertEqual(self.launch(dup_root, "--only", "test_orig.Dup.test_one").returncode, 1)

        # Premature result.stop() leaving later tests unrun must fail without flaky retry in -j1, -j2, and --only.
        stop_root = self.tree(
            test_stopper="""class Stopper(unittest.TestCase):
    def run(self, result=None):
        out = super().run(result)
        if self._testMethodName == "test_1":
            result.stop()
        return out
    def test_1(self): pass
    def test_2(self): self.fail("must not be skipped silently")
""",
            test_peer=PASS.split("class B")[0],
        )
        for jobs in ("1", "2"):
            stop_res = self.launch(stop_root, "--shard", "1/1", "--jobs", jobs)
            self.assertEqual(stop_res.returncode, 1, jobs + ": " + stop_res.stdout + stop_res.stderr)
            self.assertIn("Not run again", stop_res.stdout)
        self.assertEqual(
            self.launch(stop_root, "--only", "test_stopper.Stopper.test_1", "test_stopper.Stopper.test_2").returncode,
            1,
        )

        # Strict schema & receipt validation rejects boolean schema, bad digests, and contradictory fields.
        good_digest = "a" * 64
        base_rep = {
            "schema": 1, "discovery": good_digest, "shard_ids": ["t.A.test_1"],
            "selected_ids": ["t.A.test_1"], "stand_in_errors": 0, "ran": 1,
            "empty": False, "ok": True, "retry": None,
        }
        self.assertTrue(shards.valid_worker_report(base_rep, 0))
        for bad in (
            {**base_rep, "schema": True},
            {**base_rep, "discovery": "not-hex"},
            {**base_rep, "stand_in_errors": 1},
            {**base_rep, "empty": True},
            {**base_rep, "retry": ["t.A.test_1"]},
        ):
            self.assertFalse(shards.valid_worker_report(bad, 0), bad)
        self.assertTrue(shards.valid_rerun_receipt({"schema": 1, "completed": True, "ok": True}))
        self.assertFalse(shards.valid_rerun_receipt({"schema": True, "completed": True, "ok": True}))
        self.assertFalse(shards.valid_rerun_receipt({"schema": 1, "completed": 1, "ok": 1}))

    def test_signal_cancellation_terminates_same_group_detached_session_rerun_and_replay(self):
        # 1. Both a same-group helper ignoring SIGTERM and a detached-session (setsid) helper are killed
        #    before their short scheduled write time (observed strictly AFTER that deadline).
        helpers = """import signal, subprocess, time
class StubbornAndDetached(unittest.TestCase):
    def test_hold(self):
        base = Path(__file__).parent
        same_code = (
            "import signal, time\\nfrom pathlib import Path\\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\\n"
            f"Path({str(base / 'same_ready')!r}).write_text('')\\n"
            "time.sleep(1.45)\\n"
            f"Path({str(base / 'same_late')!r}).write_text('')\\n"
        )
        det_code = (
            "import signal, time\\nfrom pathlib import Path\\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\\n"
            f"Path({str(base / 'det_ready')!r}).write_text('')\\n"
            "time.sleep(1.45)\\n"
            f"Path({str(base / 'det_late')!r}).write_text('')\\n"
        )
        subprocess.Popen([sys.executable, "-c", same_code])
        subprocess.Popen([sys.executable, "-c", det_code], start_new_session=True)
        time.sleep(5.0)
"""
        w_root = self.tree(test_stubborn=helpers, test_other=PASS.split("class B")[0])
        proc = subprocess.Popen(
            [sys.executable, str(SCRIPT), "--shard", "1/1", "--jobs", "2"],
            cwd=w_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(lambda: proc.kill() if proc.poll() is None else None)
        started = time.monotonic()
        deadline = started + 15.0
        while (
            not ((w_root / "tests" / "same_ready").exists() and (w_root / "tests" / "det_ready").exists())
            and time.monotonic() < deadline
        ):
            self.assertIsNone(proc.poll(), "runner exited before helpers ready")
            time.sleep(0.03)
        self.assertTrue((w_root / "tests" / "same_ready").exists())
        self.assertTrue((w_root / "tests" / "det_ready").exists())
        ready_at = time.monotonic()
        proc.send_signal(signal.SIGTERM)
        code = proc.wait(timeout=10)
        proc.stdout.close()
        proc.stderr.close()
        self.assertEqual(code, 130)
        # Wait strictly past the 1.45s write schedule of both helpers to prove neither survived in background.
        remaining = (ready_at + 1.75) - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        self.assertFalse((w_root / "tests" / "same_late").exists())
        self.assertFalse((w_root / "tests" / "det_late").exists())

        # 2. SIGTERM during --rerun returns 130 (not -15) and kills the rerun before its short write time.
        rerun_hold = """import time
class HoldOnRerun(unittest.TestCase):
    def test_hold(self):
        first = Path(__file__).with_name("first_failed")
        if not first.exists():
            first.write_text("")
            self.fail("trigger rerun")
        Path(__file__).with_name("rerun_ready").write_text("")
        time.sleep(0.5)
        Path(__file__).with_name("rerun_late").write_text("")
"""
        r_root = self.tree(test_rerun_hold=rerun_hold, test_other=PASS.split("class B")[0])
        r_proc = subprocess.Popen(
            [sys.executable, str(SCRIPT), "--shard", "1/1", "--jobs", "2"],
            cwd=r_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(lambda: r_proc.kill() if r_proc.poll() is None else None)
        deadline = time.monotonic() + 15.0
        while not (r_root / "tests" / "rerun_ready").exists() and time.monotonic() < deadline:
            self.assertIsNone(r_proc.poll(), "runner exited before rerun_ready")
            time.sleep(0.03)
        self.assertTrue((r_root / "tests" / "rerun_ready").exists())
        r_ready = time.monotonic()
        r_proc.send_signal(signal.SIGTERM)
        r_code = r_proc.wait(timeout=10)
        r_proc.stdout.close()
        r_proc.stderr.close()
        self.assertEqual(r_code, 130)
        rem_r = (r_ready + 0.75) - time.monotonic()
        if rem_r > 0:
            time.sleep(rem_r)
        self.assertFalse((r_root / "tests" / "rerun_late").exists())

        # 3. SIGTERM arriving after workers succeeded while parent is replaying large stdout returns 130 (not 0).
        chatty = """class Chatty(unittest.TestCase):
    def test_output(self):
        sys.stdout.write("X" * 4194304 + "\\n")
        sys.stdout.flush()
"""
        c_root = self.tree(test_chatty=chatty, test_other=PASS.split("class B")[0])
        c_proc = subprocess.Popen(
            [sys.executable, str(SCRIPT), "--shard", "1/1", "--jobs", "2"],
            cwd=c_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.addCleanup(lambda: c_proc.kill() if c_proc.poll() is None else None)
        first_chunk = c_proc.stdout.read(4096)
        self.assertEqual(len(first_chunk), 4096)
        self.assertIsNone(c_proc.poll(), "runner finished replay before SIGTERM could be delivered")
        c_proc.send_signal(signal.SIGTERM)
        c_proc.communicate(timeout=10)
        self.assertEqual(c_proc.returncode, 130)

    @unittest.skipUnless(os.name == "posix", "POSIX signal supervision")
    def test_lock_free_signals_sigchld_pidfd_fallback_and_decorator_skips(self):
        # Lock-free _SignalFlag + SIGCHLD=SIG_IGN normalization and restoration.
        sup = shards.SupervisedRun()
        self.assertNotIsInstance(sup.stopped, threading.Event)
        self.assertNotIsInstance(sup.force, threading.Event)
        sup._handle(signal.SIGTERM, None)
        self.assertTrue(sup.stopped.is_set())
        self.assertFalse(sup.force.is_set())
        sup._handle(signal.SIGINT, None)
        self.assertTrue(sup.force.is_set())

        orig_chld = signal.getsignal(signal.SIGCHLD)
        try:
            signal.signal(signal.SIGCHLD, signal.SIG_IGN)
            with shards.SupervisedRun():
                self.assertEqual(signal.getsignal(signal.SIGCHLD), signal.SIG_DFL)
            self.assertEqual(signal.getsignal(signal.SIGCHLD), signal.SIG_IGN)
        finally:
            signal.signal(signal.SIGCHLD, orig_chld)

        sig_ign_root = self.tree(test_a=PASS, test_b=PASS.replace("A", "C").replace("B", "D"))
        sig_ign_proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--shard", "1/1", "--jobs", "2"],
            cwd=sig_ign_root, capture_output=True, text=True, timeout=30,
            preexec_fn=lambda: signal.signal(signal.SIGCHLD, signal.SIG_IGN),
        )
        self.assertEqual(sig_ign_proc.returncode, 0, sig_ign_proc.stdout + sig_ign_proc.stderr)

        # pidfd_open non-ESRCH OSError falls back to starttime-checked os.kill, rejecting mismatched starttime.
        fallback_sup = shards.SupervisedRun()
        fallback_sup._uid = 1000
        fallback_sup._ns_idx = 0
        with (
            mock.patch.object(shards, "_proc_stat", return_value=("S", 1, 1, 12345)),
            mock.patch.object(shards, "_proc_local_pid", return_value=4321),
            mock.patch.object(os, "pidfd_open", side_effect=OSError(errno.EPERM, "seccomp blocked"), create=True),
            mock.patch.object(signal, "pidfd_send_signal", mock.Mock(), create=True),
            mock.patch("os.kill") as kill_ok,
        ):
            fallback_sup._signal_one_descendant(4321, 12345, 4321, signal.SIGTERM)
            kill_ok.assert_called_once_with(4321, signal.SIGTERM)
        with (
            mock.patch.object(shards, "_proc_stat", return_value=("S", 1, 1, 99999)),
            mock.patch.object(shards, "_proc_local_pid", return_value=4321),
            mock.patch.object(os, "pidfd_open", side_effect=OSError(errno.EPERM, "seccomp blocked"), create=True),
            mock.patch.object(signal, "pidfd_send_signal", mock.Mock(), create=True),
            mock.patch("os.kill") as kill_mismatch,
        ):
            fallback_sup._signal_one_descendant(4321, 12345, 4321, signal.SIGTERM)
            kill_mismatch.assert_not_called()

        # Python 3.12+ @unittest.skip class & method decorators (which skip without startTest) pass in -j1, -j2,
        # and --only, while duplicate CLI flags / blank test IDs are rejected with exit code 2.
        dec_skip = self.tree(
            test_dec="""class PartiallySkipped(unittest.TestCase):
    @unittest.skip("decorator method skip")
    def test_skipped(self):
        self.fail("must not run")
    def test_runs(self):
        pass

@unittest.skip("decorator class skip")
class WholeSkipped(unittest.TestCase):
    def test_skipped_cls(self):
        self.fail("must not run")
""",
        )
        for jobs in ("1", "2", "auto"):
            res = self.launch(dec_skip, "--shard", "1/1", "--jobs", jobs)
            self.assertEqual(res.returncode, 0, f"-j {jobs}: " + res.stdout + res.stderr)
        only_skip = self.launch(dec_skip, "--only", "test_dec.PartiallySkipped.test_skipped")
        self.assertEqual(only_skip.returncode, 0, only_skip.stdout + only_skip.stderr)
        self.assertEqual(self.launch(dec_skip, "--shard", "1/1", "--shard", "1/1").returncode, 2)
        self.assertEqual(self.launch(dec_skip, "--only", "   ").returncode, 2)

        # Best-effort post-worker descendant cleanup reaps a leaked detached helper on Linux without failing a passing shard.
        if sys.platform.startswith("linux"):
            leak_pid_file = dec_skip / "leaked_helper.pid"
            leak_root = self.tree(
                test_leaker=f"""import subprocess
class Leaker(unittest.TestCase):
    def test_leak_and_pass(self):
        h = subprocess.Popen(
            [sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(20)"],
            start_new_session=True,
        )
        Path({str(leak_pid_file)!r}).write_text(str(h.pid))
""",
                test_peer=PASS.split("class B")[0],
            )
            leak_res = self.launch(leak_root, "--shard", "1/1", "--jobs", "2")
            self.assertEqual(leak_res.returncode, 0, leak_res.stdout + leak_res.stderr)
            leaked_pid = int(leak_pid_file.read_text())
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                try:
                    os.kill(leaked_pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.02)
            with self.assertRaises(ProcessLookupError):
                os.kill(leaked_pid, 0)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux PR_SET_CHILD_SUBREAPER orphan reaping")
    def test_reparented_orphans_are_reaped_promptly_during_normal_parallel_runs_and_reruns(self):
        # A short-lived launcher exits after spawning a 0.12s detached helper; the test requires the helper PID
        # to be reaped (os.kill(pid, 0) -> ProcessLookupError) within 3.0s in both round 1 (-j2) and flaky --rerun.
        orphan_probe = """import subprocess, time
class OrphanReap(unittest.TestCase):
    def test_orphan_disappears_while_shard_and_rerun_are_active(self):
        pid_file = Path(__file__).with_name("orphan.pid")
        if pid_file.exists():
            pid_file.unlink()
        launcher = (
            "import subprocess, sys\\nfrom pathlib import Path\\n"
            "h = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(0.12)'], start_new_session=True)\\n"
            f"Path({str(pid_file)!r}).write_text(str(h.pid))\\n"
        )
        subprocess.run([sys.executable, "-c", launcher], check=True)
        orphan_pid = int(pid_file.read_text())
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            try:
                os.kill(orphan_pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.02)
        else:
            self.fail(f"reparented orphan {orphan_pid} remained un-reaped (zombie)")
        first = Path(__file__).with_name("trigger_rerun")
        if not first.exists():
            first.write_text("")
            self.fail("exercise the same orphan check inside --rerun too")
"""
        o_root = self.tree(test_orphan=orphan_probe, test_peer=PASS.split("class B")[0])
        o_proc = self.launch(o_root, "--shard", "1/1", "--jobs", "2")
        self.assertEqual(o_proc.returncode, 0, o_proc.stdout + o_proc.stderr)
        self.assertIn("::warning title=Flaky test::test_orphan.OrphanReap.test_orphan_disappears_while_shard_and_rerun_are_active",
                      o_proc.stdout)


class WorkflowTests(unittest.TestCase):
    @unittest.skipUnless(WORKFLOW.is_file(), "a tree without the workflow")
    def test_a_pull_request_runs_every_shard(self):
        listed = re.findall(r'"(\d+)/(\d+)"', WORKFLOW.read_text(encoding="utf-8"))
        total = len(listed)
        self.assertGreater(total, 1)
        self.assertEqual(listed, [(str(index), str(total)) for index in range(1, total + 1)])

    @unittest.skipUnless(WORKFLOW.is_file(), "a tree without the workflow")
    def test_the_runner_gets_what_the_product_tests_render_and_trace_with(self):
        # The tests of product mode skip themselves where ffmpeg or strace is missing: the workflow installs
        # both, in the test job and before its first test step, so that a pull request runs them.
        text = WORKFLOW.read_text(encoding="utf-8")
        job = text[text.index("\n  test:"):text.index("\n  distribution:")]
        installed = re.search(r"sudo apt-get install -y ([^\n]+)", job)
        self.assertIsNotNone(installed, "the test job installs no system package")
        self.assertLessEqual({"ffmpeg", "strace"}, set(installed.group(1).split()))
        self.assertIn("sudo apt-get update && sudo apt-get install", job)
        self.assertLess(installed.start(), job.index("python -m unittest discover"))
        self.assertLess(installed.start(), job.index("python scripts/ci_tests.py"))


if __name__ == "__main__":
    unittest.main()
