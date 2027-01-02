# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit & live E2E tests for differential testing efficiency optimizations and multi-language adapters."""
from __future__ import annotations

import ast
import shutil
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

from nanolize import differential_adapters
from nanolize import differential_testing as differential
from nanolize import leaf_test_validity


def _write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


def _make_py_plan(files: list[str]) -> dict:
    return {
        "capabilities": [{"id": "core", "required": True, "files": list(files)}],
        "selection": {"kept": ["core"], "removed": []},
        "manifest": {
            "checks": [
                {
                    "name": "pytest-core",
                    "argv": [sys.executable, "-m", "pytest", "-q"],
                    "timeout": 60,
                }
            ]
        },
    }


class DifferentialEfficiencyAndPolishTests(unittest.TestCase):
    def test_new_efficiency_and_language_config_validation(self):
        auto = differential.diff_test_config({"differential_testing": True})
        self.assertEqual(auto["max_api_checks_per_round"], differential.DEFAULT_MAX_SURFACE_ITEMS)
        self.assertEqual(auto["max_api_checks_per_round"], 16)
        self.assertTrue(auto["batch_execution"])
        self.assertGreaterEqual(auto["verifier_workers"], 1)
        self.assertEqual(auto["language"], "auto")

        # Explicit null preserves legacy coupled slot-sharing semantics
        coupled = differential.diff_test_config({"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_api_checks_per_round": None}})
        self.assertIsNone(coupled["max_api_checks_per_round"])

        custom = leaf_test_validity.validate_policy({
            "differential_testing": {"enabled": True, "reference_oracle": "auto",
                "max_api_checks_per_round": 16,
                "batch_execution": False,
                "verifier_workers": 2,
                "language": "node",
            }
        })["differential_testing"]
        self.assertEqual(custom["max_api_checks_per_round"], 16)
        self.assertFalse(custom["batch_execution"])
        self.assertEqual(custom["verifier_workers"], 2)
        self.assertEqual(custom["language"], "node")

        for bad in [
            {"max_api_checks_per_round": 0},
            {"max_api_checks_per_round": 99},
            {"max_api_checks_per_round": True},
            {"batch_execution": "yes"},
            {"verifier_workers": 0},
            {"verifier_workers": 16},
            {"verifier_workers": False},
            {"language": "cobol"},
        ]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    leaf_test_validity.validate_policy({"differential_testing": bad})

    def test_gate1_allows_safe_tmp_path_derived_vars_and_blocks_reassignment_or_traversal(self):
        good_code = (
            "import os\n"
            "from pathlib import Path\n"
            "def test_json_writer_output(tmp_path):\n"
            "    out_file = tmp_path / 'sub' / 'metrics.json'\n"
            "    out_file.parent.mkdir(parents=True, exist_ok=True)\n"
            "    out_file.write_text('{\"ok\": 1}')\n"
            "    assert 'ok' in out_file.read_text()\n"
            "    joined = os.path.join(str(tmp_path), 'sub', 'metrics.json')\n"
            "    with open(joined, 'r') as fh:\n"
            "        assert 'ok' in fh.read()\n"
            "    p2 = Path(tmp_path, 'sub', 'metrics.json')\n"
            "    assert p2.read_bytes()\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(good_code, set())
        self.assertTrue(ok, f"Safe tmp_path derived var should pass Gate 1, got: {reasons}")

        # Attack 1: path traversal out of tmp_path
        traversal = (
            "def test_escape(tmp_path):\n"
            "    p = tmp_path / '..' / 'pkg' / 'secret.txt'\n"
            "    assert p.read_text()\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(traversal, set())
        self.assertFalse(ok)
        self.assertIn("source_file_read", reasons)

        # Attack 2: reading a .py file even under tmp_path
        py_read = (
            "def test_py_read(tmp_path):\n"
            "    p = tmp_path / 'mod.py'\n"
            "    assert p.read_text()\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(py_read, set())
        self.assertFalse(ok)
        self.assertIn("source_file_read", reasons)

        # Attack 3: variable reassignment taint bypass
        rebind = (
            "def test_rebind(tmp_path):\n"
            "    p = tmp_path / 'ok.json'\n"
            "    p = '/etc/passwd'\n"
            "    with open(p) as fh:\n"
            "        assert fh.read()\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(rebind, set())
        self.assertFalse(ok)
        self.assertIn("source_file_read", reasons)

        # Attack 4 (tmp_path parameter shadow): non-test helper abusing parameter named `tmp_path`
        helper_bypass = (
            "from pathlib import Path\n"
            "def helper(tmp_path):\n"
            "    return tmp_path.read_text()\n"
            "def test_sneaky():\n"
            "    assert helper(Path('pkg/mod.py'))\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(helper_bypass, set())
        self.assertFalse(ok)
        self.assertIn("source_file_read", reasons)

        # Attack 5: open(file='pkg/mod.py') keyword argument bypass
        kw_open = (
            "def test_kw_open():\n"
            "    with open(file='pkg/mod.py') as fh:\n"
            "        assert fh.read()\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(kw_open, set())
        self.assertFalse(ok)
        self.assertIn("source_file_read", reasons)

    def test_parallel_adjudication_preserves_order_and_runtime_guard_contextvar(self):
        from nanolize import runtime_guard
        proposals = [{"id": i} for i in range(4)]
        seen_envs: list[dict | None] = []

        def slow_inverted(prop: dict) -> dict:
            time.sleep(0.02 * (4 - prop["id"]))
            seen_envs.append(runtime_guard._INHERITED.get())
            return {"accepted": True, "seen_id": prop["id"]}

        with runtime_guard.inheriting_environment({"NANOLIZE_CHECK_SIDE": "candidate", "MARKER": "ok"}):
            paired = differential._adjudicate_proposals_batch(proposals, slow_inverted, max_workers=4)
        self.assertEqual([p["id"] for p, _ in paired], [0, 1, 2, 3])
        self.assertEqual([v["seen_id"] for _, v in paired], [0, 1, 2, 3])
        self.assertEqual(len(seen_envs), 4)
        self.assertTrue(all(isinstance(e, dict) and e.get("MARKER") == "ok" for e in seen_envs))

    def test_state_machine_p0_fixes_replaces_differential_priority_and_allow_discovery_false(self):
        from nanolize import rewrite_stages
        # differential-cleared candidate replaces smaller unchallenged C0 and is protected against rollback
        c0_prev = {"attempt": 4, "tokens": 43027, "diff_cleared": False}
        diff_size = {"total_tokens": 43960, "comparison_tokens": 43960, "complete": True}
        self.assertTrue(rewrite_stages.replaces(c0_prev, diff_size, "behavior_repair", attempt=6, diff_cleared=True))
        cleared_prev = {"attempt": 6, "tokens": 43960, "diff_cleared": True}
        smaller_unchallenged = {"total_tokens": 40000, "comparison_tokens": 40000, "complete": True}
        self.assertFalse(rewrite_stages.replaces(cleared_prev, smaller_unchallenged, "task_optimization", attempt=7, diff_cleared=False))

        # allow_discovery=False stops cleanly as budget_exhausted after ratchet passes
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/api.py": "def missing_fn(): return 1\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/api.py": ""})
            plan = _make_py_plan(["pkg/__init__.py", "pkg/api.py"])
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 2, "reference_repeats": 1, "dynamic_tests": True}}
            res = differential.run_differential_round(job, orig, cand, plan=plan, policy=policy, allow_discovery=False)
            self.assertEqual(res["outcome"], "budget_exhausted")
            self.assertEqual(res["reason"], "repair_budget_exhausted")
            self.assertEqual(res["new_counterexamples"], 0)

    def test_one_orig_one_cand_two_orig_skips_second_original_when_candidate_survives(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, scratch = root / "orig", root / "cand", root / "scratch"
            orig.mkdir(); cand.mkdir(); scratch.mkdir()
            plan = _make_py_plan(["pkg/a.py"])
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "reference_repeats": 2}}
            calls: list[str] = []

            def runner(tree: Path, _code: str) -> dict:
                calls.append("orig" if tree == orig else "cand")
                return {"exit_code": 0, "timed_out": False, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t1"], "error_types": []}

            verdict = differential.adjudicate_counterexample(
                orig, cand,
                {"test_code": "def test_ok():\n    assert 1 == 1\n"},
                plan=plan, policy=policy, scratch_dir=scratch, repeats=2, runner_fn=runner,
            )
            self.assertEqual(verdict["status"], "candidate_not_killed")
            # Must run 1-Orig -> 1-Cand and skip 2nd Orig!
            self.assertEqual(calls, ["orig", "cand"])

    def test_decoupled_stage_a_budget_and_stage_a_original_rejected_passthrough(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {
                "pkg/__init__.py": "",
                "pkg/api.py": (
                    "def f1(): return 1\n"
                    "def f2(): return 2\n"
                    "def f3(): return 3\n"
                    "def f4(): return 4\n"
                    "def f5(): return 5\n"
                    "def broken_on_orig(): return 6\n"
                ),
            })
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/api.py": ""})
            plan = _make_py_plan(["pkg/__init__.py", "pkg/api.py"])
            policy = {
                "differential_testing": {"enabled": True, "reference_oracle": "auto",
                    "max_rounds": 2,
                    "max_tests_per_round": 4,
                    "max_tests_per_module": 4,
                    "max_api_checks_per_round": 10,
                    "reference_repeats": 1,
                    "dynamic_tests": True,
                }
            }
            captured_payload: dict = {}

            def mock_runner(tree_root: Path, code: str) -> dict:
                if "broken_on_orig" in code:
                    return {"exit_code": 1, "timed_out": False, "passed": 0, "failed": 1, "passed_names": [], "error_types": ["AttributeError"]}
                if tree_root == orig:
                    return {"exit_code": 0, "timed_out": False, "passed": 1, "failed": 0, "passed_names": ["t1"], "error_types": []}
                return {"exit_code": 1, "timed_out": False, "passed": 0, "failed": 1, "passed_names": [], "error_types": ["AssertionError"]}

            def mock_challenger(_prompt, payload, _schema):
                captured_payload.update(payload)
                return {
                    "summary": "verify uncovered missing symbols",
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": f"pkg.api.{sym}",
                            "category": "missing_public_symbol",
                            "rationale": f"missing {sym}",
                            "test_code": f"from pkg.api import {sym}\ndef test_{sym}():\n    assert {sym}() > 0\n",
                        }
                        for sym in ("broken_on_orig", "f1", "f2", "f3", "f4")
                    ],
                }

            res = differential.run_differential_round(
                job, orig, cand,
                plan=plan, policy=policy,
                challenger_fn=mock_challenger,
                runner_fn=mock_runner,
            )
            self.assertEqual(res["outcome"], "counterexamples_found")
            # Unified 0-token radar surfaced all 6 missing symbols, Challenger got full 4 slots,
            # broken_on_orig failed Gate 2 on Original, and f1..f4 filled all 4 slots!
            self.assertEqual(
                len(captured_payload["surface_diff"]["uncovered_missing_public_symbols"]),
                6,
            )
            self.assertEqual(captured_payload["max_counterexamples"], 4)
            self.assertEqual(res["new_counterexamples"], 4)

    def test_real_pytest_batch_ratchet_happy_path_and_isolated_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cand, job, scratch = root / "cand", root / "job", root / "scratch"
            scratch.mkdir()
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/m.py": "def a(): return 1\ndef b(): return 2\ndef c(): return 3\n",
            })
            plan = _make_py_plan(["pkg/__init__.py", "pkg/m.py"])
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "batch_execution": True}}
            ledger = differential.load_ledger(job)
            staged = []
            for idx, (sym, expected) in enumerate([("a", 1), ("b", 2), ("c", 3)], 1):
                code = f"from pkg.m import {sym}\ndef test_{sym}():\n    assert {sym}() == {expected}\n"
                rel = f"differential/ratchet/diff-r1-0{idx}.py"
                ledger["ratchet"].append({
                    "id": f"diff-r1-0{idx}",
                    "round": 1,
                    "language": "python",
                    "capability": "core",
                    "target_symbol": f"pkg.m.{sym}",
                    "category": "behavior_divergence",
                    "error_types": ["AssertionError"],
                    "sha256": differential._code_fingerprint(code),
                    "file": rel,
                    "repaired_in_round": 1,
                })
                staged.append((rel, code))
            differential._commit_ratchet_and_ledger(job, ledger, staged)

            # 1. All 3 pass in a single batched pytest invocation -> 0 isolated rechecks!
            r_ok = differential.verify_ratchet(job, cand, ledger, plan=plan, policy=policy, scratch_dir=scratch, batch_ratchet=True)
            self.assertTrue(r_ok["batch_used"])
            self.assertEqual(r_ok["isolated_rechecks"], 0)
            self.assertEqual(r_ok["passed"], 3)
            self.assertEqual(r_ok["regressed"], [])

            # 2. Break `b()` -> batch catches failure and re-verifies ONLY `b` in full isolation
            (cand / "pkg/m.py").write_text("def a(): return 1\ndef b(): return 999\ndef c(): return 3\n")
            r_fail = differential.verify_ratchet(job, cand, ledger, plan=plan, policy=policy, scratch_dir=scratch, batch_ratchet=True)
            self.assertTrue(r_fail["batch_used"])
            self.assertEqual(r_fail["isolated_rechecks"], 1)
            self.assertEqual(r_fail["passed"], 2)
            self.assertEqual([x["id"] for x in r_fail["regressed"]], ["diff-r1-02"])
            self.assertEqual(r_fail["regressed"][0]["category"], "ratchet_regression")
            self.assertEqual(r_fail["regressed"][0]["error_types"], ["AssertionError"])


class MultiLanguageDifferentialAdapterTests(unittest.TestCase):
    def test_language_auto_detection(self):
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["pkg/a.py"]}), "python")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["src/index.ts", "src/util.mjs"]}), "node")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["pkg/calc.go"]}), "go")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["src/lib.rs"]}), "rust")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["include/vec.hpp", "src/vec.cpp"]}), "cpp")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["Sources/Ink/Ink.swift"]}), "swift")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["pkg/a.py"]}, configured="go"), "go")
        self.assertEqual(differential_adapters.detect_differential_language({"files": ["pkg/a.py"]}, configured="swift"), "swift")
        self.assertEqual(
            differential_adapters.detect_supported_differential_language({"files": ["Sources/Logging/Logger.swift"]}),
            "swift",
        )
        self.assertEqual(
            differential_adapters.detect_supported_differential_language({"files": ["main.tf", "variables.tf"]}),
            "terraform",
        )
        self.assertIsNone(
            differential_adapters.detect_supported_differential_language({"files": ["lib/app.rb", "src/Main.java"]})
        )

    def test_unsupported_ecosystem_language_does_not_false_converge_as_python(self):
        from nanolize import differential_testing
        for rel_file in ("src/Main.java", "lib/app.rb"):
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig = base / "orig"
                cand = base / "cand"
                job = base / "job"
                for root in (orig, cand):
                    p = root / rel_file
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text("// stub\n", encoding="utf-8")
                job.mkdir()
                called = False

                def should_not_run(_payload):
                    nonlocal called
                    called = True
                    return {"counterexamples": []}

                res = differential_testing.run_differential_round(
                    job_dir=job,
                    original_root=orig,
                    candidate_root=cand,
                    candidate_id="cand-1",
                    plan={"files": [rel_file]},
                    policy={"differential_testing": {"enabled": True}},
                    challenger_fn=should_not_run,
                )
                self.assertFalse(called, f"Challenger must not run for unsupported language file {rel_file}")
                self.assertEqual(res["outcome"], "unsupported_language")
                self.assertEqual(res["completeness"], "not_run")
                self.assertFalse(differential_testing.is_differential_cleared(res))
                gap = differential_testing.acceptance_gap(
                    {"strategy": "controller", "check_validation": {"differential_testing": {"enabled": True}}},
                    res,
                )
                self.assertIsNotNone(gap)
                self.assertEqual(gap[1]["status"], "unsupported_language")
                self.assertEqual(gap[1]["completeness"], "not_run")

    def test_comment_stripper_is_string_aware_and_blocks_gate1_smuggling(self):
        adapter = differential_adapters.get_adapter("node")
        # URL inside string literal must NOT truncate rest of line (no false positive missing_assertion)
        url_test = "const url = 'https://example.com/a'; assert.equal(url.startsWith('https://'), true);\n"
        clean, _, reasons = adapter.veto_and_salvage(url_test, set())
        self.assertIsNotNone(clean, f"URL test should pass Gate 1, got: {reasons}")

        # Smuggling forbidden import after `"http://"` on same line MUST still be vetoed!
        smuggle_line = 'const u = "http://"; import("node:child_process"); assert.ok(1);\n'
        clean, _, reasons = adapter.veto_and_salvage(smuggle_line, set())
        self.assertIsNone(clean)
        self.assertIn("forbidden_import:node:child_process", reasons)

        # Smuggling eval between `"/*"` and `"*/"` string literals MUST still be vetoed!
        smuggle_block = 'const a = "/*"; eval("1+1"); const b = "*/"; assert.ok(1);\n'
        clean, _, reasons = adapter.veto_and_salvage(smuggle_block, set())
        self.assertIsNone(clean)
        self.assertIn("forbidden_call:eval", reasons)

        # Unauthorized runtime must fail closed (no bare host execution without manifest check)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "src").mkdir()
            (root / "src/a.mjs").write_text("export const x = 1;\n")
            res = adapter.run_counterexample(
                root, "assert.ok(1);",
                plan={"capabilities": [], "manifest": {"checks": []}},
                policy={}, scratch_dir=root,
            )
            self.assertTrue(res.get("no_template"))

    def test_four_differential_consistency_and_repair_efficiency_enhancements(self):
        import json
        from unittest.mock import patch
        from nanolize.strategies import advice
        from nanolize.job_tools import verify

        # (1a) advice.py: partial ratchet progress (0/7 -> 6/7 under unresolved_counterexamples)
        # resets stalled_rounds & updates best; flat 6/7 increments stall without rolling best back to C0.
        plan = {
            "capabilities": [{"id": "core", "files": ["pkg/a.py"]}],
            "selection": {"kept": ["core"], "removed": [], "retained_files": ["pkg/a.py"]},
            "manifest": {"checks": [{"name": "c1", "argv": ["pytest"], "timeout": 60}]},
        }
        config = {
            "strategy": "controller",
            "max_attempts": 10,
            "max_behavior_repairs": 6,
            "check_validation": {"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 2}},
        }
        def _step(attempt, mode, diff_rec):
            return {
                "attempt": attempt,
                "candidate": f"candidate-{attempt}",
                "mode": mode,
                "authors": [mode],
                "rejected": False,
                "decided": None,
                "source": "author",
                "evidence": {
                    "passed": True,
                    "installation": {"status": "passed", "passed": True},
                    "report": {
                        "status": "checks_passed",
                        "verification_scope": "full",
                        "checks": [{
                            "name": "c1",
                            "scope": "retained",
                            "status": "passed",
                            "matched": True,
                            "baseline": {"status": "passed", "passed": True, "exit_code": 0},
                            "current": {"status": "passed", "passed": True, "exit_code": 0},
                        }],
                        "actual_size": {"complete": True, "total_tokens": 100 + attempt},
                        "differential": diff_rec,
                    },
                },
            }
        steps = [
            _step(1, "initial", {"outcome": "counterexamples_found", "reason": "new_counterexamples", "round": 1, "ratchet_total": 7, "ratchet_passed": 0, "open_counterexamples": [{"id": "c1"}]}),
            _step(2, "behavior_repair", {"outcome": "counterexamples_found", "reason": "unresolved_counterexamples", "round": 1, "ratchet_total": 7, "ratchet_passed": 6, "open_counterexamples": [{"id": "c7"}]}),
        ]
        prog2, _ = advice.replay(config, plan, steps, time_left=True, tokens_left=True)
        self.assertEqual(prog2.get("stalled_rounds", 0), 0)
        self.assertEqual(prog2.get("best"), {"attempt": 2})
        self.assertEqual(prog2.get("best_diff_ratchet_passed"), 6)

        # Flat 6/7 makes no new ratchet progress -> increments stalled_rounds, keeps best at attempt 2 (NOT C0!)
        steps.append(_step(3, "behavior_repair", {"outcome": "counterexamples_found", "reason": "unresolved_counterexamples", "round": 1, "ratchet_total": 7, "ratchet_passed": 6, "open_counterexamples": [{"id": "c7"}]}))
        prog3, _ = advice.replay(config, plan, steps, time_left=True, tokens_left=True)
        self.assertGreaterEqual(prog3.get("stalled_rounds", 0), 1)
        self.assertEqual(prog3.get("best"), {"attempt": 2})

        # Ratchet regression must NOT reset stall or overwrite best
        steps.append(_step(4, "behavior_repair", {"outcome": "counterexamples_found", "reason": "ratchet_regression", "round": 1, "ratchet_total": 7, "ratchet_passed": 5, "open_counterexamples": [{"id": "c2"}]}))
        prog4, _ = advice.replay(config, plan, steps, time_left=True, tokens_left=True)
        self.assertGreater(prog4.get("stalled_rounds", 0), prog3.get("stalled_rounds", 0))
        self.assertEqual(prog4.get("best"), {"attempt": 2})

        # (1b) verify.observe_differential: time_left=False or tokens_left=False passes allow_discovery=False
        for flag_name, patch_target in [
            ("time_left", "nanolize.execution._author_time_left"),
            ("tokens_left", "nanolize.execution._tokens_left"),
        ]:
            with self.subTest(exhausted=flag_name):
                captured_allow = []
                def _fake_run_round(*args, **kwargs):
                    captured_allow.append(kwargs.get("allow_discovery"))
                    return {"outcome": "budget_exhausted", "reason": "repair_budget_exhausted", "round": 1, "ratchet_total": 2, "ratchet_passed": 2, "new_counterexamples": 0, "open_counterexamples": [], "vetoed_in_round": 0}
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    (root / "orig").mkdir()
                    (root / "work").mkdir()
                    (root / "job" / "records").mkdir(parents=True)
                    class _State:
                        progress = {"author_attempts": 1, "repair_attempts": 0}
                        entries = []
                    class _Ctx:
                        job_dir = root / "job"
                        worktree = root / "work"
                        state = _State()
                        config = {
                            "job_dir": str(root / "job"),
                            "job_timeout": 3600,
                            "runner_timeout": 600,
                            "max_attempts": 5,
                            "max_behavior_repairs": 5,
                            "check_validation": {"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 2}},
                        }
                        def read(self, name):
                            return plan
                    with patch("nanolize.job_tools.verify.ledger.current", return_value=(None, None)), \
                         patch("nanolize.job_tools.verify.ledger.candidate", return_value="candidate-2"), \
                         patch("nanolize.job_tools.verify.bound_acceptance", return_value=({
                             "status": "checks_passed",
                             "verification_scope": "full",
                             "checks": [{
                                 "name": "c1",
                                 "scope": "retained",
                                 "status": "passed",
                                 "matched": True,
                                 "baseline": {"status": "passed", "passed": True, "exit_code": 0},
                                 "current": {"status": "passed", "passed": True, "exit_code": 0},
                             }],
                         }, True, {"status": "passed", "passed": True})), \
                         patch("nanolize.job_tools.verify._lent", return_value={}), \
                         patch("nanolize.job_tools.verify._original_tree_for_differential") as mock_orig, \
                         patch("nanolize.job_tools.verify._observe", side_effect=lambda c, label, kind, fn: (fn(), "art-1")), \
                         patch("nanolize.job_tools.verify._records", return_value=root / "job" / "records"), \
                         patch("nanolize.execution._event"), \
                         patch("nanolize.execution._deadline", return_value=1e12), \
                         patch("nanolize.execution._author_time_left", return_value=(flag_name != "time_left")), \
                         patch("nanolize.execution._tokens_left", return_value=(flag_name != "tokens_left")), \
                         patch("nanolize.differential_testing.run_differential_round", side_effect=_fake_run_round):
                        mock_orig.return_value.__enter__.return_value = root / "orig"
                        mock_orig.return_value.__exit__.return_value = False
                        out = verify.observe_differential(_Ctx())
                    self.assertEqual(captured_allow, [False])
                    self.assertEqual(out["outcome"], "budget_exhausted")
                    self.assertEqual(out["reason"], "repair_budget_exhausted")

        # (2) Unified 0-token radar + compact-repo slot calibration: all 10 missing symbols are surfaced
        #     to Challenger in uncovered_missing_public_symbols while tiny repo auto-calibrates to 4 slots.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            orig_code = "\n".join(f"def fn_{i}(x):\n    return x + {i}\n" for i in range(10))
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/ops.py": orig_code})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": "def keep(x):\n    return x\n"})
            p10 = _make_py_plan(["pkg/__init__.py", "pkg/ops.py"])
            seen_slots = []
            seen_uncovered = []
            def _chall(_p, payload, _s):
                seen_slots.append(payload["max_counterexamples"])
                seen_uncovered.extend(
                    item["qualified"] for item in payload["surface_diff"]["uncovered_missing_public_symbols"]
                )
                return {
                    "summary": "verify missing symbols",
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": f"pkg.ops.fn_{i}",
                            "category": "missing_public_symbol",
                            "rationale": f"fn_{i} missing",
                            "test_code": f"from pkg.ops import fn_{i}\ndef test_fn_{i}():\n    assert fn_{i}(1) == {1 + i}\n",
                        }
                        for i in range(4)
                    ],
                }
            res10 = differential.run_differential_round(
                job, orig, cand, plan=p10,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_tests_per_module": 4}},
                challenger_fn=_chall,
                runner_fn=lambda tree, code: {
                    "exit_code": 0 if tree == orig else 1,
                    "timed_out": False, "total": 1,
                    "passed": 1 if tree == orig else 0, "failed": 0 if tree == orig else 1, "skipped": 0,
                    "passed_names": ["t"] if tree == orig else [], "failed_names": [] if tree == orig else ["t"],
                    "error_types": [] if tree == orig else ["AttributeError"],
                },
            )
            self.assertEqual(seen_slots, [4])
            self.assertEqual(len(seen_uncovered), 10)
            self.assertEqual(res10["new_counterexamples"], 4)

        # (3) Method-level target_symbol prompt rule + zero-leakage Python AST refinement
        self.assertIn("pkg.mod.Class.method", differential.challenger_prompt())
        payload = differential.build_challenger_payload(
            {"missing_public_modules": [], "missing_public_symbols": [], "narrowed_signatures": [], "branch_reductions": [], "suspected_hardcoding": []},
            plan, differential.diff_test_config({"differential_testing": True}), 1,
        )
        self.assertTrue(any("pkg.mod.Class.method" in r for r in payload["rules"]))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {
                "pkg/__init__.py": "from .vis import Visualizer\n",
                "pkg/vis.py": (
                    "class Visualizer:\n"
                    "    def __init__(self, img):\n"
                    "        self.img = img\n"
                    "    def draw_box(self, box):\n"
                    "        return ('box', box)\n"
                    "    def draw_text(self, text):\n"
                    "        return ('text', text)\n"
                ),
            })
            _write_tree(cand, {
                "pkg/__init__.py": "from .vis import Visualizer\n",
                "pkg/vis.py": (
                    "class Visualizer:\n"
                    "    def __init__(self, img):\n"
                    "        self.img = img\n"
                    "    def draw_box(self, box):\n"
                    "        return None\n"
                    "    def draw_text(self, text):\n"
                    "        return None\n"
                ),
            })
            pv = _make_py_plan(["pkg/__init__.py", "pkg/vis.py"])
            class_methods = differential._orig_public_class_methods(orig, pv)
            self.assertEqual(class_methods["pkg.vis.Visualizer"], {"draw_box", "draw_text"})
            self.assertEqual(class_methods["pkg.Visualizer"], {"draw_box", "draw_text"})
            # Single unique public method call -> refined!
            code_one = "from pkg.vis import Visualizer\ndef test_box():\n    v = Visualizer([1])\n    assert v.draw_box((0, 1)) == ('box', (0, 1))\n"
            self.assertEqual(differential._refine_python_target_symbol("pkg.vis.Visualizer", code_one, class_methods), "pkg.vis.Visualizer.draw_box")
            self.assertEqual(differential._refine_python_target_symbol("pkg.Visualizer", code_one, class_methods), "pkg.Visualizer.draw_box")
            # Ambiguous (2 public methods called) -> stays coarse class name
            code_two = "from pkg.vis import Visualizer\ndef test_both():\n    v = Visualizer([1])\n    assert v.draw_box(1) and v.draw_text('a')\n"
            self.assertEqual(differential._refine_python_target_symbol("pkg.vis.Visualizer", code_two, class_methods), "pkg.vis.Visualizer")
            # Non-whitelisted method call -> NEVER leaked into target_symbol
            code_unknown = "from pkg.vis import Visualizer\ndef test_secret():\n    v = Visualizer([1])\n    assert v.secret_literal_probe()\n"
            self.assertEqual(differential._refine_python_target_symbol("pkg.vis.Visualizer", code_unknown, class_methods), "pkg.vis.Visualizer")

            # End-to-end inside run_differential_round + (4) sibling-class guidance & zero leakage in author_feedback
            r_vis = differential.run_differential_round(
                job, orig, cand, plan=pv,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "reference_repeats": 1}},
                challenger_fn=lambda *_: {
                    "summary": "Visualizer draw_box fails",
                    "counterexamples": [{
                        "target_capability": "core",
                        "target_symbol": "pkg.vis.Visualizer",
                        "category": "behavior_divergence",
                        "rationale": "draw_box returns None for secret_input_999",
                        "test_code": code_one,
                    }],
                },
                runner_fn=lambda tree, code: {
                    "exit_code": 0 if tree == orig else 1,
                    "timed_out": False, "total": 1,
                    "passed": 1 if tree == orig else 0, "failed": 0 if tree == orig else 1, "skipped": 0,
                    "passed_names": ["test_box"] if tree == orig else [], "failed_names": [] if tree == orig else ["test_box"],
                    "error_types": [] if tree == orig else ["AssertionError"],
                },
            )
            self.assertEqual(r_vis["open_counterexamples"][0]["target_symbol"], "pkg.vis.Visualizer.draw_box")
            fb = differential.author_feedback(r_vis)
            self.assertIsNotNone(fb)
            self.assertIn("sibling classes", fb["note"])
            self.assertIn("sibling classes", fb["open_counterexamples"][0]["guidance"])
            self.assertEqual(fb["open_counterexamples"][0]["target_symbol"], "pkg.vis.Visualizer.draw_box")
            fb_text = json.dumps(fb)
            self.assertNotIn("secret_input_999", fb_text)
            self.assertNotIn("test_box", fb_text)

    def test_graph_contract_submodule_visibility_and_stage_b_mandatory_retry(self):
        import json
        from nanolize.job_tools import verify

        # (A) graph_contract: Stage A strictly enforces only contracted modules (allows merging/deleting
        # uncontracted submodules like aspp.py), while branch_reductions STILL scans existing external
        # submodules (like deform_conv.py) for Stage B behavioral hotspots without enforcing missing probes.
        plan_gc = {
            "capabilities": [
                {"id": "layers", "surface": "external", "files": ["pkg/layers/__init__.py", "pkg/layers/deform_conv.py", "pkg/layers/aspp.py"]},
                {"id": "internal_cap", "surface": "internal", "files": ["pkg/layers/secret_impl.py"]},
                {"id": "removed_cap", "surface": "external", "files": ["pkg/export/onnx.py"]},
            ],
            "selection": {
                "kept": ["layers", "internal_cap"],
                "removed": ["removed_cap"],
                "retained_files": [
                    "pkg/layers/__init__.py", "pkg/layers/deform_conv.py",
                    "pkg/layers/aspp.py", "pkg/layers/secret_impl.py",
                ],
            },
            "manifest": {
                "capabilities": [
                    {
                        "id": "layers",
                        "surface": "external",
                        "interface": [
                            "Public callable pkg.layers.DeformConv(x)",
                            "Public callable pkg.layers.ASPP(x)",
                        ],
                    },
                    {"id": "internal_cap", "surface": "internal"},
                ],
                "checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 60}],
            },
        }
        pub_map = differential._retained_public_py_files(plan_gc)
        self.assertIn("pkg/layers/__init__.py", pub_map)
        self.assertNotIn("pkg/layers/aspp.py", pub_map)
        self.assertNotIn("pkg/layers/secret_impl.py", pub_map)
        self.assertNotIn("pkg/export/onnx.py", pub_map)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/layers/__init__.py": "from .deform_conv import DeformConv\nfrom .aspp import ASPP\n",
                "pkg/layers/deform_conv.py": (
                    "def DeformConv(x):\n"
                    "    if x == 1:\n        return 1\n"
                    "    if x == 2:\n        return 2\n"
                    "    if x == 3:\n        return 3\n"
                    "    if x == 4:\n        return 4\n"
                    "    return x\n"
                ),
                "pkg/layers/aspp.py": "def ASPP(x):\n    return x\n",
            })
            _write_tree(cand, {
                "pkg/layers/__init__.py": "from .deform_conv import DeformConv\ndef ASPP(x):\n    return x\n",
                "pkg/layers/deform_conv.py": "def DeformConv(x):\n    return x\n",
            })
            diff_gc = differential.scan_candidate_surface_diff(orig, cand, plan_gc)
            # Deleted uncontracted submodule aspp.py (inlined into __init__.py) is NOT flagged as missing_public_modules!
            self.assertEqual(diff_gc["missing_public_modules"], [])
            self.assertEqual(diff_gc["missing_public_symbols"], [])
            # Contracted package re-export surfaces branch_reductions cleanly once under canonical contract path!
            self.assertEqual([b["qualified"] for b in diff_gc["branch_reductions"]], ["pkg.layers.DeformConv"])

        # (B) Prompt & payload enforce mandatory bilateral execution + 6 boundary dimensions
        self.assertIn("MANDATORY fixed workflow", differential.challenger_prompt())
        self.assertIn("6 boundary dimensions", differential.challenger_prompt())
        cfg_default = differential.diff_test_config({"differential_testing": True})
        self.assertTrue(cfg_default["retry_empty_shards"])

        # (C) _count_challenger_commands parses Codex stdout.ndjson accurately without double-counting item.started
        with tempfile.TemporaryDirectory() as td:
            rdir = Path(td)
            (rdir / "runner").mkdir()
            (rdir / "runner" / "stdout.ndjson").write_text(
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "hi"}}) + "\n"
                + json.dumps({"type": "item.started", "item": {"type": "command_execution", "command": "ls", "exit_code": None}}) + "\n"
                + json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "ls", "exit_code": 0}}) + "\n"
                + json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "pytest -q", "exit_code": 1}}) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(verify._count_challenger_commands(rdir), (2, 1))

        # (D) Engine-level bounded retry on unverified dead proposals (0 accepted -> retry -> 1 accepted)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/math.py": "def f(x):\n    if x < 0:\n        return -x\n    return x\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/math.py": "def f(x):\n    return x\n"})
            plan = _make_py_plan(["pkg/__init__.py", "pkg/math.py"])
            seen_payloads = []

            def _chall(_prompt, payload, _schema):
                seen_payloads.append(payload)
                if len(seen_payloads) == 1:
                    # Attempt 1: paper-only guess that passes on BOTH orig & cand (candidate_not_killed)
                    return {
                        "status": "completed",
                        "command_executions": 0,
                        "result": {
                            "summary": "guess",
                            "counterexamples": [{
                                "target_capability": "core",
                                "target_symbol": "pkg.math.f",
                                "category": "behavior_divergence",
                                "rationale": "positive input",
                                "test_code": "from pkg.math import f\ndef test_pos():\n    assert f(2) == 2\n",
                            }],
                        },
                    }
                # Attempt 2: empirically verified bilateral kill
                return {
                    "status": "completed",
                    "command_executions": 4,
                    "result": {
                        "summary": "verified",
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": "pkg.math.f",
                            "category": "behavior_divergence",
                            "rationale": "negative input",
                            "test_code": "from pkg.math import f\ndef test_neg():\n    assert f(-3) == 3\n",
                        }],
                    },
                }

            res = differential.run_differential_round(
                job, orig, cand, plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "reference_repeats": 1}},
                challenger_fn=_chall,
                runner_fn=lambda tree, code: {
                    "exit_code": 0 if (tree == orig or "test_pos" in code) else 1,
                    "timed_out": False, "total": 1,
                    "passed": 1 if (tree == orig or "test_pos" in code) else 0,
                    "failed": 0 if (tree == orig or "test_pos" in code) else 1,
                    "skipped": 0,
                    "passed_names": ["t"] if (tree == orig or "test_pos" in code) else [],
                    "failed_names": [] if (tree == orig or "test_pos" in code) else ["t"],
                    "error_types": [] if (tree == orig or "test_pos" in code) else ["AssertionError"],
                },
            )
            self.assertEqual(len(seen_payloads), 2)
            self.assertNotIn("previous_attempt_feedback", seen_payloads[0])
            self.assertEqual(seen_payloads[1]["previous_attempt_feedback"]["reason"], "zero_command_execution")
            self.assertEqual(seen_payloads[1]["previous_attempt_feedback"]["rejected_statuses"], {"candidate_passed_unchanged": 1})
            self.assertEqual(res["outcome"], "counterexamples_found")
            self.assertEqual(res["new_counterexamples"], 1)
            led = differential.load_ledger(job)
            self.assertEqual(led["rounds"][0]["stage_b_attempts"], 2)
            self.assertTrue(led["rounds"][0]["stage_b_retried"])
            self.assertEqual(led["rounds"][0]["stage_b_command_executions"], [0, 4])

        # (E) Empirically verified clean convergence (command_executions > 0 and []) must NOT retry
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/math.py": "def f(x):\n    if x < 0:\n        return -x\n    return x\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/math.py": "def f(x):\n    return abs(x)\n"})
            plan = _make_py_plan(["pkg/__init__.py", "pkg/math.py"])
            calls = []

            def _clean_chall(_p, _pl, _s):
                calls.append(1)
                return {"status": "completed", "command_executions": 5, "result": {"summary": "equiv", "counterexamples": []}}

            res_clean = differential.run_differential_round(
                job, orig, cand, plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "reference_repeats": 1}},
                challenger_fn=_clean_chall,
            )
            self.assertEqual(len(calls), 1)
            self.assertEqual(res_clean["outcome"], "converged")
            led_clean = differential.load_ledger(job)
            self.assertEqual(led_clean["rounds"][0]["stage_b_attempts"], 1)
            self.assertNotIn("stage_b_retried", led_clean["rounds"][0])

    def test_hotspot_ranking_and_uncontracted_module_filtering(self):
        from nanolize import rewrite_stages as stages
        from nanolize.strategies import advice
        from nanolize.job_tools import verify

        # Partial ratchet advance (0/7 -> 6/7 at larger token size) MUST replace accepted!
        prev_acc = {"attempt": 1, "tokens": 100, "diff_cleared": False, "diff_ratchet_passed": 0}
        self.assertTrue(stages.replaces(prev_acc, {"total_tokens": 105}, "behavior_repair", 2, diff_cleared=False, diff_ratchet_passed=6))
        # Later regressed 1/7 at smaller token size must NOT replace 6/7!
        acc6 = {"attempt": 2, "tokens": 105, "diff_cleared": False, "diff_ratchet_passed": 6}
        self.assertFalse(stages.replaces(acc6, {"total_tokens": 90}, "behavior_repair", 3, diff_cleared=False, diff_ratchet_passed=1))

        # Language-aware comment stripper: Rust 'static lifetime + raw strings + C++ R"()" + Go backtick + JS regex
        rs_ad = differential_adapters.get_adapter("rust")
        # Rust &'static str must NOT swallow following // comment into a fake string
        rs_lifetime = "pub fn f() -> &'static str { \"ok\" }\n// note: avoid unsafe { } here\n#[test] fn t() { assert_eq!(f(), \"ok\"); }\n"
        clean_rs, _, reasons_rs = rs_ad.veto_and_salvage(rs_lifetime, set())
        self.assertIsNotNone(clean_rs, f"Rust &'static lifetime false-triggered Gate 1: {reasons_rs}")
        # Rust raw string bypass attempt must STILL catch unsafe
        rs_raw_bypass = 'let s = r#""/*"#;\nunsafe { let x = 1; }\n/* */\n#[test] fn t() { assert!(true); }\n'
        clean_rs2, _, reasons_rs2 = rs_ad.veto_and_salvage(rs_raw_bypass, set())
        self.assertIsNone(clean_rs2)
        self.assertIn("forbidden_unsafe_block", reasons_rs2)
        # Rust use std::fs::* and include! must be vetoed ()
        clean_rs3, _, reasons_rs3 = rs_ad.veto_and_salvage("use std::fs::*;\n#[test] fn t() { let _ = read_to_string(\"src/lib.rs\"); assert!(true); }\n", set())
        self.assertIsNone(clean_rs3)
        self.assertIn("source_file_read", reasons_rs3)
        # C++ raw string bypass attempt must catch #define private public
        cpp_ad = differential_adapters.get_adapter("cpp")
        cpp_raw = 'const char* s = R"("/*)";\n#define private public\n/* */\nint main(){ assert(1); }\n'
        clean_cpp, _, reasons_cpp = cpp_ad.veto_and_salvage(cpp_raw, set())
        self.assertIsNone(clean_cpp)
        self.assertIn("forbidden_macro_visibility_bypass", reasons_cpp)
        # Go backtick `\` must NOT escape closing backtick
        go_ad = differential_adapters.get_adapter("go")
        go_raw = 'package p_test\nimport "unsafe"\nimport "testing"\nfunc TestX(t *testing.T){ _ = `\\`; /* */ t.Fatal("x") }\n'
        clean_go, _, reasons_go = go_ad.veto_and_salvage(go_raw, set())
        self.assertIsNone(clean_go)
        self.assertIn("forbidden_import:unsafe", reasons_go)
        # JS regex /"/ must NOT mis-sync quotes and hide eval()
        js_ad = differential_adapters.get_adapter("node")
        js_re = 'const r = /"/;\n/* */ eval("1"); assert.ok(1);\n'
        clean_js, _, reasons_js = js_ad.veto_and_salvage(js_re, set())
        self.assertIsNone(clean_js)
        self.assertIn("forbidden_call:eval", reasons_js)

        # Re-exported class under graph_contract gets method whitelist + signature check even when inlined
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/st/__init__.py": "from .boxes import Boxes\n",
                "pkg/st/boxes.py": (
                    "class Boxes:\n"
                    "    def __init__(self, t, mode=None):\n        self.t = t\n"
                    "    def area(self, scale=1.0):\n"
                    "        if scale < 0:\n            return 0\n"
                    "        if scale == 0:\n            return 0\n"
                    "        if scale == 1:\n            return 1\n"
                    "        if scale > 10:\n            return 10\n"
                    "        return scale\n"
                ),
            })
            _write_tree(cand, {
                "pkg/st/__init__.py": (
                    "class Boxes:\n"
                    "    def __init__(self, t):\n        self.t = t\n"
                    "    def area(self):\n        return 1\n"
                ),
            })
            plan_re = {
                "capabilities": [{"id": "st", "surface": "external", "files": ["pkg/st/__init__.py", "pkg/st/boxes.py"]}],
                "selection": {"kept": ["st"], "removed": [], "retained_files": ["pkg/st/__init__.py", "pkg/st/boxes.py"]},
                "manifest": {"capabilities": [{"id": "st", "surface": "external", "interface": ["Public class pkg.st.Boxes"]}]},
            }
            cm = differential._orig_public_class_methods(orig, plan_re)
            self.assertEqual(cm.get("pkg.st.Boxes"), {"area"})
            diff_re = differential.scan_candidate_surface_diff(orig, cand, plan_re)
            self.assertIn("pkg.st.Boxes", [s["qualified"] for s in diff_re["narrowed_signatures"]])
            self.assertIn("pkg.st.Boxes.area", [s["qualified"] for s in diff_re["narrowed_signatures"]])

        # Python Gate 1 closes nested def(tmp_path), lambda tmp_path=..., os.symlink, match/case
        for bad_py in [
            "def test_a(tmp_path):\n    def inner(tmp_path):\n        return open(tmp_path).read()\n    assert inner('src/a.py')\n",
            "def test_b(tmp_path):\n    f = lambda tmp_path='src/a.py': open(tmp_path).read()\n    assert f()\n",
            "import os\ndef test_c(tmp_path):\n    os.symlink('src/a.py', tmp_path / 'x')\n    assert True\n",
            "def test_d(tmp_path):\n    match 'src/a.py':\n        case tmp_path:\n            assert open(tmp_path).read()\n",
        ]:
            with self.subTest(bad_py=bad_py.splitlines()[0]):
                ok, reasons, _ = differential.veto_counterexample_ast(bad_py, set())
                self.assertFalse(ok, f"Expected Gate 1 veto for: {bad_py}")

        # Rust inline #[cfg(test)] mod block stripping for Stage B original/ copy
        rust_src = "pub fn parse() -> usize { 1 }\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn secret_case() { assert_eq!(1, 1); }\n}\n"
        stripped_rs = verify._strip_rust_cfg_test_blocks(rust_src)
        self.assertIn("pub fn parse()", stripped_rs)
        self.assertNotIn("secret_case", stripped_rs)

        # Stage B prompt includes two-tier drop-in replacement slot priority
        self.assertIn("two-tier slot priority", differential.challenger_prompt())

    def test_five_language_method_branch_reductions_and_hotspot_navigation(self):
        # 1. Python: method-level + ALLOWED_DUNDERS (__getitem__) + class fallback + body_span skips def/docstring
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": "from .geom import RotatedBoxes, TinyClass\n",
                "pkg/geom.py": (
                    "class RotatedBoxes:\n"
                    "    def scale(self, sx, sy):\n"
                    '        """Scale boxes."""\n'
                    "        if sx < 0:\n            return 0\n"
                    "        if sy < 0:\n            return 0\n"
                    "        if sx == 0:\n            return 0\n"
                    "        if sy == 0:\n            return 0\n"
                    "        return sx * sy\n"
                    "    def __getitem__(self, idx):\n"
                    "        if isinstance(idx, int):\n            return idx\n"
                    "        if isinstance(idx, slice):\n            return 1\n"
                    "        if idx is None:\n            return 2\n"
                    "        return 3\n"
                    "    def area(self):\n"
                    "        if True:\n            return 1\n"
                    "        return 0\n"
                    "\n"
                    "class TinyClass:\n"
                    "    def m1(self, x):\n"
                    "        if x > 0:\n            return 1\n"
                    "        if x < 0:\n            return -1\n"
                    "        return 0\n"
                    "    def m2(self, x):\n"
                    "        if x == 1:\n            return 1\n"
                    "        if x == 2:\n            return 2\n"
                    "        return 0\n"
                ),
            })
            _write_tree(cand, {
                "pkg/__init__.py": "from .geom import RotatedBoxes, TinyClass\n",
                "pkg/geom.py": (
                    "class RotatedBoxes:\n"
                    "    def scale(self, sx, sy):\n"
                    '        """Scale boxes."""\n'
                    "        return sx * sy\n"
                    "    def __getitem__(self, idx):\n"
                    "        return idx\n"
                    "    def area(self):\n"
                    "        if True:\n            return 1\n"
                    "        return 0\n"
                    "\n"
                    "class TinyClass:\n"
                    "    def m1(self, x):\n"
                    "        return x\n"
                    "    def m2(self, x):\n"
                    "        return x\n"
                ),
            })
            plan_py = {
                "capabilities": [{"id": "geom", "surface": "external", "files": ["pkg/__init__.py", "pkg/geom.py"]}],
                "selection": {"kept": ["geom"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/geom.py"]},
                "manifest": {
                    "capabilities": [{"id": "geom", "surface": "external", "interface": ["Public class pkg.RotatedBoxes", "Public class pkg.TinyClass"]}],
                    "checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 60}],
                },
            }
            diff_py = differential.scan_candidate_surface_diff(orig, cand, plan_py)
            by_q = {b["qualified"]: b for b in diff_py["branch_reductions"]}
            self.assertIn("pkg.RotatedBoxes.scale", by_q)
            self.assertIn("pkg.RotatedBoxes.__getitem__", by_q)
            self.assertNotIn("pkg.RotatedBoxes", by_q)
            self.assertEqual(by_q["pkg.RotatedBoxes.scale"]["granularity"], "method")
            # Cross-file __init__.py re-export resolves _cand_path to pkg/geom.py (not pkg/__init__.py)
            self.assertEqual(by_q["pkg.RotatedBoxes.scale"]["_cand_path"], "pkg/geom.py")
            # Body span starts strictly AFTER `def scale` (line 2) and docstring (line 3) -> line 4
            self.assertEqual(by_q["pkg.RotatedBoxes.scale"]["_cand_body_spans"], [[4, 4]])
            # TinyClass drops 2->0 in m1 and 2->0 in m2 (below method threshold 3), so class fallback fires!
            self.assertIn("pkg.TinyClass", by_q)
            self.assertEqual(by_q["pkg.TinyClass"]["granularity"], "class")

        # Single-line Python def must return None body_span (cannot distinguish import from call)
        one_line_tree = ast.parse("def f(x): return x\n")
        self.assertIsNone(differential._python_callable_body_span(one_line_tree.body[0]))

        # 2. Node / TS: method-level with TS inline object return type, private method skip, literal masking
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "src/parser.ts": (
                    "export class Parser {\n"
                    "  parse(s: string): { ok: boolean } {\n"
                    "    const fake = 'if (a) { if (b) { if (c) {}}}';\n"
                    "    if (s === '') return { ok: false };\n"
                    "    if (s.length > 10) return { ok: false };\n"
                    "    if (s.startsWith('!')) return { ok: false };\n"
                    "    return { ok: true };\n"
                    "  }\n"
                    "  private hidden(x: number) {\n"
                    "    if (x < 0) return 0;\n"
                    "    if (x === 0) return 1;\n"
                    "    if (x > 1) return 2;\n"
                    "    return 3;\n"
                    "  }\n"
                    "}\n"
                    "export const normalize = (v: number): number => {\n"
                    "  if (v < 0) return 0;\n"
                    "  if (v === 0) return 1;\n"
                    "  if (v > 10) return 10;\n"
                    "  return v;\n"
                    "};\n"
                ),
            })
            _write_tree(cand, {
                "src/parser.ts": (
                    "export class Parser {\n"
                    "  parse(s: string): { ok: boolean } {\n"
                    "    const fake = 'if (a) { if (b) { if (c) {}}}';\n"
                    "    return { ok: true };\n"
                    "  }\n"
                    "  private hidden(x: number) { return x; }\n"
                    "}\n"
                    "export const normalize = (v: number): number => { return v; };\n"
                ),
            })
            node_ad = differential_adapters.get_adapter("node")
            diff_js = node_ad.scan_surface_diff(orig, cand, {"selection": {"kept": ["core"]}, "capabilities": [{"id": "core", "files": ["src/parser.ts"]}]})
            qs_js = {b["qualified"]: b for b in diff_js["branch_reductions"]}
            self.assertIn("src/parser.ts:Parser.parse", qs_js)
            self.assertIn("src/parser.ts:normalize", qs_js)
            self.assertNotIn("src/parser.ts:Parser.hidden", qs_js)
            self.assertEqual(qs_js["src/parser.ts:Parser.parse"]["original_branches"], 3)
            self.assertEqual(qs_js["src/parser.ts:Parser.parse"]["candidate_branches"], 0)

        # 3. Go: exported receiver method + generic + anonymous struct return type, skips unexported helper
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "geom/box.go": (
                    "package geom\n"
                    "type Box[T any] struct{}\n"
                    "func (b *Box[T]) Scale(sx float64) float64 {\n"
                    "  if sx < 0 { return 0 }\n"
                    "  if sx == 0 { return 0 }\n"
                    "  if sx > 100 { return 100 }\n"
                    "  return sx\n"
                    "}\n"
                    "func Parse(s string) struct{ A int } {\n"
                    "  if s == \"\" { return struct{ A int }{0} }\n"
                    "  if len(s) > 4 { return struct{ A int }{1} }\n"
                    "  if s[0] == 'x' { return struct{ A int }{2} }\n"
                    "  return struct{ A int }{3}\n"
                    "}\n"
                    "func helper(x int) int {\n"
                    "  if x < 0 { return 0 }\n  if x == 0 { return 1 }\n  if x > 1 { return 2 }\n  return 3\n"
                    "}\n"
                ),
            })
            _write_tree(cand, {
                "geom/box.go": (
                    "package geom\n"
                    "type Box[T any] struct{}\n"
                    "func (b *Box[T]) Scale(sx float64) float64 { return sx }\n"
                    "func Parse(s string) struct{ A int } { return struct{ A int }{0} }\n"
                    "func helper(x int) int { return x }\n"
                ),
            })
            go_ad = differential_adapters.get_adapter("go")
            diff_go = go_ad.scan_surface_diff(orig, cand, {"selection": {"kept": ["geom"]}, "capabilities": [{"id": "geom", "files": ["geom/box.go"]}]})
            qs_go = {b["qualified"] for b in diff_go["branch_reductions"]}
            self.assertEqual(qs_go, {"geom.Box.Scale", "geom.Parse"})

        # 4. Rust: pub fn + impl with HRTB for<'a> + trait impl; skips pub(crate), private, and #[cfg(test)]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "src/lib.rs": (
                    "pub struct Parser<F>(F);\n"
                    "pub fn parse(x: i32) -> i32 {\n"
                    "  match x { 0 => 0, 1 => 1, 2 => 2, _ => x }\n"
                    "}\n"
                    "pub(crate) fn internal_only(x: i32) -> i32 {\n"
                    "  if x < 0 { return 0; } if x == 0 { return 1; } if x > 1 { return 2; } 3\n"
                    "}\n"
                    "impl<F: for<'a> Fn(&'a u8)> Parser<F> {\n"
                    "  pub fn feed(&self, x: i32) -> i32 {\n"
                    "    if x < 0 { return 0; } if x == 0 { return 1; } if x > 10 { return 10; } x\n"
                    "  }\n"
                    "  fn priv_step(&self, x: i32) -> i32 {\n"
                    "    if x < 0 { return 0; } if x == 0 { return 1; } if x > 10 { return 10; } x\n"
                    "  }\n"
                    "}\n"
                    "impl core::fmt::Display for Parser<u8> {\n"
                    "  fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {\n"
                    "    if true {} if false {} if true {} Ok(())\n"
                    "  }\n"
                    "}\n"
                    "#[cfg(test)]\n"
                    "mod tests {\n"
                    "  pub fn test_helper(x: i32) -> i32 {\n"
                    "    if x < 0 { return 0; } if x == 0 { return 1; } if x > 1 { return 2; } 3\n"
                    "  }\n"
                    "}\n"
                ),
            })
            _write_tree(cand, {
                "src/lib.rs": (
                    "pub struct Parser<F>(F);\n"
                    "pub fn parse(x: i32) -> i32 { x }\n"
                    "pub(crate) fn internal_only(x: i32) -> i32 { x }\n"
                    "impl<F: for<'a> Fn(&'a u8)> Parser<F> {\n"
                    "  pub fn feed(&self, x: i32) -> i32 { x }\n"
                    "  fn priv_step(&self, x: i32) -> i32 { x }\n"
                    "}\n"
                    "impl core::fmt::Display for Parser<u8> {\n"
                    "  fn fmt(&self, _f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result { Ok(()) }\n"
                    "}\n"
                ),
            })
            rs_ad = differential_adapters.get_adapter("rust")
            diff_rs = rs_ad.scan_surface_diff(orig, cand, {"selection": {"kept": ["core"]}, "capabilities": [{"id": "core", "files": ["src/lib.rs"]}]})
            qs_rs = {b["qualified"] for b in diff_rs["branch_reductions"]}
            self.assertEqual(qs_rs, {"src/lib.rs::parse", "src/lib.rs::Parser::feed", "src/lib.rs::Parser::fmt"})

        # 5. C++: final class public/private access specifiers + out-of-line template method + brace-init ctor
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "include/box.hpp": (
                    "namespace geom {\n"
                    "class RotatedBox final {\n"
                    "private:\n"
                    "  int priv(int x) { if (x<0) return 0; if (x==0) return 1; if (x>1) return 2; return 3; }\n"
                    "public:\n"
                    "  int scale(int x) { if (x<0) return 0; if (x==0) return 1; if (x>1) return 2; return 3; }\n"
                    "};\n"
                    "}\n"
                ),
                "src/box.cpp": (
                    "namespace { int anon_fn(int x) { if (x<0) return 0; if (x==0) return 1; if (x>1) return 2; return 3; } }\n"
                    "static int tu_local(int x) { if (x<0) return 0; if (x==0) return 1; if (x>1) return 2; return 3; }\n"
                    "template<typename T>\n"
                    "int Box<T>::area(int x) {\n"
                    "  if (x < 0) return 0; if (x == 0) return 1; if (x > 10) return 10; return x;\n"
                    "}\n"
                    "Box::Box(int x) : v{x} {\n"
                    "  if (x < 0) v = 0; if (x == 1) v = 1; if (x > 10) v = 10;\n"
                    "}\n"
                ),
            })
            _write_tree(cand, {
                "include/box.hpp": (
                    "namespace geom {\n"
                    "class RotatedBox final {\n"
                    "private:\n  int priv(int x) { return x; }\n"
                    "public:\n  int scale(int x) { return x; }\n"
                    "};\n"
                    "}\n"
                ),
                "src/box.cpp": (
                    "namespace { int anon_fn(int x) { return x; } }\n"
                    "static int tu_local(int x) { return x; }\n"
                    "template<typename T>\nint Box<T>::area(int x) { return x; }\n"
                    "Box::Box(int x) : v{x} {}\n"
                ),
            })
            cpp_ad = differential_adapters.get_adapter("cpp")
            diff_cpp = cpp_ad.scan_surface_diff(
                orig, cand, {"selection": {"kept": ["geom"]}, "capabilities": [{"id": "geom", "files": ["include/box.hpp", "src/box.cpp"]}]}
            )
            qs_cpp = {b["qualified"] for b in diff_cpp["branch_reductions"]}
            self.assertEqual(qs_cpp, {"geom::RotatedBox::scale", "Box::area", "Box::Box"})

        # 6. Tiered severity + cross-module round-robin kills alphabetical [:15] starvation & respects coverage
        many_brs = [
            {
                "capability": "cfg", "module": "pkg.a_config", "path": "pkg/a_config.py",
                "symbol": f"Cfg.m{i}", "qualified": f"pkg.a_config.Cfg.m{i}",
                "granularity": "method", "original_branches": 10, "candidate_branches": 2,
                "_cand_path": "pkg/a_config.py", "_cand_body_spans": [[10 + i * 5, 13 + i * 5]],
            }
            for i in range(16)
        ] + [
            {
                "capability": "geom", "module": "pkg.z_structures", "path": "pkg/z_structures.py",
                "symbol": "RotatedBoxes.scale", "qualified": "pkg.z_structures.RotatedBoxes.scale",
                "granularity": "method", "original_branches": 8, "candidate_branches": 1,
                "_cand_path": "pkg/z_structures.py", "_cand_body_spans": [[20, 30]],
            },
            {
                "capability": "viz", "module": "pkg.y_utils", "path": "pkg/y_utils.py",
                "symbol": "Visualizer.draw", "qualified": "pkg.y_utils.Visualizer.draw",
                "granularity": "method", "original_branches": 9, "candidate_branches": 1,
                "_cand_path": "pkg/y_utils.py", "_cand_body_spans": [[5, 15]],
            },
        ]
        # Complete coverage where a_config.Cfg.m0..m15 are all covered, z_structures & y_utils are uncovered:
        cov_complete = {
            "merged_hits": {"pkg/a_config.py": set(range(10, 100))},
            "complete": True,
        }
        payload = differential.build_challenger_payload(
            {"branch_reductions": many_brs, "suspected_hardcoding": [], "missing_public_modules": [], "missing_public_symbols": [], "narrowed_signatures": []},
            {"selection": {"kept": ["cfg", "geom", "viz"], "removed": []}},
            differential.diff_test_config({"differential_testing": True}),
            1,
            hotspot_coverage=cov_complete,
        )
        ranked = payload["surface_diff"]["branch_reductions"]
        self.assertEqual(len(ranked), 15)
        # Uncovered trailing modules MUST rank #1 and #2 ahead of all 16 covered a_config methods!
        self.assertEqual([r["qualified"] for r in ranked[:2]], ["pkg.y_utils.Visualizer.draw", "pkg.z_structures.RotatedBoxes.scale"])
        self.assertEqual(ranked[0]["sealed_coverage"], "uncovered")
        self.assertEqual(ranked[2]["sealed_coverage"], "covered")
        # Internal _cand_* fields must never leak into Stage B payload
        self.assertFalse(any(k.startswith("_") for r in ranked for k in r))

        # Incomplete coverage must NEVER falsely claim "uncovered" (uses "unknown", still above "covered")
        cov_partial = {"merged_hits": {"pkg/a_config.py": set(range(10, 100))}, "complete": False}
        ranked_partial = differential.prioritize_hotspots(many_brs, kind="branch_reductions", limit=5, hotspot_coverage=cov_partial)
        self.assertEqual(ranked_partial[0]["sealed_coverage"], "unknown")
        self.assertEqual(ranked_partial[1]["sealed_coverage"], "unknown")
        self.assertEqual(ranked_partial[2]["sealed_coverage"], "covered")

        # Without coverage at all, cross-module round-robin STILL guarantees z_structures & y_utils appear in top 3!
        ranked_nocov = differential.prioritize_hotspots(many_brs, kind="branch_reductions", limit=15)
        top3_mods = {r["module"] for r in ranked_nocov[:3]}
        self.assertEqual(top3_mods, {"pkg.a_config", "pkg.y_utils", "pkg.z_structures"})

        # 7. Real end-to-end _collect_python_hotspot_coverage distinguishes called vs merely-imported def!
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cand, scratch = root / "cand", root / "scratch"
            scratch.mkdir()
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/ops.py": (
                    "class Ops:\n"
                    "    def covered_fn(self, x):\n"
                    "        if x > 0:\n            return x + 1\n"
                    "        return 0\n"
                    "    def uncovered_fn(self, x):\n"
                    "        if x > 0:\n            return x * 2\n"
                    "        return 0\n"
                ),
                "tests/test_ops.py": (
                    "from pkg.ops import Ops\n"
                    "def test_only_covered():\n"
                    "    assert Ops().covered_fn(3) == 4\n"
                ),
            })
            plan_cov = {
                "manifest": {
                    "checks": [{"name": "unit", "argv": [sys.executable, "-m", "pytest", "-q", "tests/test_ops.py"], "timeout": 30}],
                },
            }
            cov_res = differential._collect_python_hotspot_coverage(
                cand, plan_cov, {}, ["pkg/ops.py"], scratch_dir=scratch, budget_seconds=30.0
            )
            self.assertIsNotNone(cov_res)
            self.assertTrue(cov_res["complete"])
            surf = differential._parse_module_surface(cand / "pkg/ops.py", module_name="pkg.ops")
            cov_item = {"_cand_path": "pkg/ops.py", "_cand_body_spans": [surf["symbols"]["Ops"]["methods"]["covered_fn"]["body_span"]]}
            uncov_item = {"_cand_path": "pkg/ops.py", "_cand_body_spans": [surf["symbols"]["Ops"]["methods"]["uncovered_fn"]["body_span"]]}
            self.assertEqual(differential._hotspot_coverage_status(cov_item, cov_res), "covered")
            self.assertEqual(differential._hotspot_coverage_status(uncov_item, cov_res), "uncovered")

        # 8. Cross-round demotion: R1 candidate_not_killed & accepted targets demote in R2 without hiding siblings
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {
                "pkg/__init__.py": "",
                "pkg/m.py": (
                    "class A:\n"
                    "    def f1(self, x):\n        if x==1: return 1\n        if x==2: return 2\n        if x==3: return 3\n        return x\n"
                    "    def f2(self, x):\n        if x==1: return 1\n        if x==2: return 2\n        if x==3: return 3\n        return x\n"
                    "    def f3(self, x):\n        if x==1: return 1\n        if x==2: return 2\n        if x==3: return 3\n        return x\n"
                ),
            })
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/m.py": (
                    "class A:\n"
                    "    def f1(self, x):\n        return x\n"
                    "    def f2(self, x):\n        return x\n"
                    "    def f3(self, x):\n        return x\n"
                ),
            })
            plan_cr = {
                "capabilities": [{"id": "core", "surface": "external", "files": ["pkg/__init__.py", "pkg/m.py"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/m.py"]},
            }
            policy_cr = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "api_checks": False, "max_rounds": 2, "reference_repeats": 1, "retry_empty_shards": False}}
            seen_payloads: list[dict] = []

            def _mock_challenger(_prompt, pl, _schema):
                seen_payloads.append(pl)
                if pl["round"] == 1:
                    return {
                        "summary": "r1",
                        "command_executions": 2,
                        "runtime_command_executions": 2,
                        "counterexamples": [
                            {"target_capability": "core", "target_symbol": "pkg.m.A.f1", "category": "behavior_divergence", "rationale": "not killed", "test_code": "from pkg.m import A\ndef test_f1():\n    assert A().f1(9) == 9\n"},
                            {"target_capability": "core", "target_symbol": "pkg.m.A.f2", "category": "behavior_divergence", "rationale": "killed", "test_code": "from pkg.m import A\ndef test_f2():\n    assert A().f2(1) == 1\n"},
                        ],
                    }
                return {"summary": "r2", "command_executions": 1, "runtime_command_executions": 1, "counterexamples": []}

            def _mock_runner(tree_root, test_code, *_a, **_kw):
                is_orig = Path(tree_root).resolve() == orig.resolve()
                if "test_f1" in test_code:
                    return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_f1"], "failed_names": [], "error_types": []}
                if is_orig:
                    return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_f2"], "failed_names": [], "error_types": []}
                return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["t::test_f2"], "error_types": ["AssertionError"]}

            r1 = differential.run_differential_round(job, orig, cand, plan=plan_cr, policy=policy_cr, challenger_fn=_mock_challenger, runner_fn=_mock_runner)
            self.assertEqual(r1["outcome"], "counterexamples_found")
            # Now simulate candidate fixing f2 so R2 ratchet passes and reaches Stage B!
            def _mock_runner_r2(tree_root, test_code, *_a, **_kw):
                return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_f2"], "failed_names": [], "error_types": []}

            r2 = differential.run_differential_round(job, orig, cand, plan=plan_cr, policy=policy_cr, challenger_fn=_mock_challenger, runner_fn=_mock_runner_r2)
            self.assertEqual(r2["outcome"], "converged")
            self.assertEqual(len(seen_payloads), 2)
            r2_brs = seen_payloads[1]["surface_diff"]["branch_reductions"]
            # Fresh sibling f3 MUST rank #1 ahead of R1's already-probed f1 & ratcheted f2!
            self.assertEqual(r2_brs[0]["qualified"], "pkg.m.A.f3")
            self.assertNotIn("previously_probed", r2_brs[0])
            self.assertEqual({r["qualified"] for r in r2_brs[1:]}, {"pkg.m.A.f1", "pkg.m.A.f2"})
            self.assertTrue(all(r.get("previously_probed") for r in r2_brs[1:]))

    def test_multilang_callable_extraction_and_js_bypass_vetoes(self):
        """Regression suite locking in all multi-language differential audit findings."""
        import json
        from nanolize.job_tools import verify

        # _strip_rust_cfg_test_blocks must handle '}', b'}', r#"}"#, /* } */, and standalone #[test] fn
        rust_tricky = (
            "pub fn ok() -> usize { 1 }\n"
            "#[cfg(test)]\n"
            "mod tests {\n"
            "    #[test]\n"
            "    fn t1() {\n"
            "        let c = '}';\n"
            "        let b = b'}';\n"
            '        let r = r#"}"#;\n'
            "        /* } */\n"
            "        assert_eq!(c, '}');\n"
            "    }\n"
            "    #[test]\n"
            "    fn t2() { let secret_case = 99; }\n"
            "}\n"
            "#[test]\n"
            "fn standalone_secret() { let leaked = 42; }\n"
            "pub fn after() -> usize { 2 }\n"
        )
        cleaned_rs = verify._strip_rust_cfg_test_blocks(rust_tricky)
        self.assertIn("pub fn ok() -> usize { 1 }", cleaned_rs)
        self.assertIn("pub fn after() -> usize { 2 }", cleaned_rs)
        self.assertNotIn("secret_case", cleaned_rs)
        self.assertNotIn("standalone_secret", cleaned_rs)
        self.assertNotIn("');", cleaned_rs)

        # Deleted public methods on retained classes/types must surface in Python & Rust (not vanish)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": "",
                "pkg/boxes.py": (
                    "class Boxes:\n"
                    "    def clip(self, s):\n"
                    "        if s < 0:\n            return 0\n"
                    "        if s == 0:\n            return 0\n"
                    "        if s > 1:\n            return 1\n"
                    "        return s\n"
                ),
            })
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/boxes.py": "class Boxes:\n    pass\n"})
            plan_del = {
                "capabilities": [{"id": "geom", "surface": "external", "files": ["pkg/__init__.py", "pkg/boxes.py"]}],
                "selection": {"kept": ["geom"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/boxes.py"]},
            }
            diff_del = differential.scan_candidate_surface_diff(orig, cand, plan_del)
            by_q = {b["qualified"]: b for b in diff_del["branch_reductions"]}
            self.assertIn("pkg.boxes.Boxes.clip", by_q)
            self.assertTrue(by_q["pkg.boxes.Boxes.clip"].get("candidate_missing"))

            orig_r, cand_r = root / "orig_r", root / "cand_r"
            _write_tree(orig_r, {"src/lib.rs": "pub struct S;\nimpl S { pub fn clip(&self, x: i32) -> i32 { if x<0 {0} else if x==0 {1} else if x>1 {2} else {x} } }\n"})
            _write_tree(cand_r, {"src/lib.rs": "pub struct S;\nimpl S {}\n"})
            diff_rs_del = differential_adapters.get_adapter("rust").scan_surface_diff(
                orig_r, cand_r, {"selection": {"kept": ["core"]}, "capabilities": [{"id": "core", "files": ["src/lib.rs"]}]}
            )
            by_qr = {b["qualified"]: b for b in diff_rs_del["branch_reductions"]}
            self.assertIn("src/lib.rs::S::clip", by_qr)
            self.assertTrue(by_qr["src/lib.rs::S::clip"].get("candidate_missing"))

        # Coverage complete=False on timeout/partial/non-python; supports pytest binary & empty retained
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cand, scratch = root / "cand", root / "scratch"
            scratch.mkdir()
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/m.py": "def f1(x):\n    return x + 1\ndef f2(x):\n    return x * 2\n",
                "tests/test_fast.py": "from pkg.m import f1\ndef test_a():\n    assert f1(1) == 2\n",
                "tests/test_slow.py": "import time\nfrom pkg.m import f2\ndef test_b():\n    assert f2(2) == 4\n    time.sleep(10)\n",
            })
            # Empty `retained` with non-empty `retired` must NOT run retired checks
            plan_empty_ret = {
                "checks": {"retained": [], "retired": [{"name": "old"}]},
                "manifest": {"checks": [{"name": "old", "argv": [sys.executable, "-m", "pytest", "-q", "tests/test_fast.py"]}]},
            }
            self.assertIsNone(differential._collect_python_hotspot_coverage(cand, plan_empty_ret, {}, ["pkg/m.py"], scratch_dir=scratch))
            # Mixed fast + timing-out check MUST return complete=False (never falsely stamp f2 as "uncovered")
            plan_to = {
                "manifest": {
                    "checks": [
                        {"name": "fast", "argv": [sys.executable, "-m", "pytest", "-q", "tests/test_fast.py"], "timeout": 15},
                        {"name": "slow", "argv": [sys.executable, "-m", "pytest", "-q", "tests/test_slow.py"], "timeout": 5},
                    ],
                },
            }
            cov_to = differential._collect_python_hotspot_coverage(cand, plan_to, {}, ["pkg/m.py"], scratch_dir=scratch, budget_seconds=20.0)
            self.assertIsNotNone(cov_to)
            self.assertFalse(cov_to["complete"])
            self.assertTrue(cov_to["any_timed_out"])
            surf_m = differential._parse_module_surface(cand / "pkg/m.py", module_name="pkg.m")
            f1_item = {"_cand_path": "pkg/m.py", "_cand_body_spans": [surf_m["symbols"]["f1"]["body_span"]]}
            f2_item = {"_cand_path": "pkg/m.py", "_cand_body_spans": [surf_m["symbols"]["f2"]["body_span"]]}
            self.assertEqual(differential._hotspot_coverage_status(f1_item, cov_to), "covered")
            self.assertEqual(differential._hotspot_coverage_status(f2_item, cov_to), "unknown")

        # __init__ execution must NOT mark class fallback or method-level hardcoding as covered;
        # docstring-only stub returns None body_span
        doc_only = ast.parse('def stub(x):\n    """only doc"""\n')
        self.assertIsNone(differential._python_callable_body_span(doc_only.body[0]))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": "",
                "pkg/c.py": (
                    "class Tiny:\n"
                    "    def __init__(self, v):\n        self.v = v\n"
                    "    def m1(self, x):\n        if x > 0:\n            return 1\n        if x < 0:\n            return -1\n        return 0\n"
                    "    def m2(self, x):\n        if x == 1:\n            return 1\n        if x == 2:\n            return 2\n        return 0\n"
                ),
            })
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/c.py": (
                    "class Tiny:\n"
                    "    def __init__(self, v):\n        self.v = v\n"
                    "    def m1(self, x):\n        if x == 99999:\n            return 7\n        return x\n"
                    "    def m2(self, x):\n        return x\n"
                ),
            })
            plan_c = {
                "capabilities": [{"id": "core", "surface": "external", "files": ["pkg/__init__.py", "pkg/c.py"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/c.py"]},
            }
            diff_c = differential.scan_candidate_surface_diff(orig, cand, plan_c)
            # Only __init__ line 3 hit; m1 & m2 never called!
            cov_init_only = {"merged_hits": {"pkg/c.py": {3}}, "complete": True}
            br_tiny = [b for b in diff_c["branch_reductions"] if b["qualified"] == "pkg.c.Tiny"][0]
            self.assertEqual(differential._hotspot_coverage_status(br_tiny, cov_init_only), "uncovered")
            hc_m1 = [h for h in diff_c["suspected_hardcoding"] if h["qualified"] == "pkg.c.Tiny.m1"]
            self.assertEqual(len(hc_m1), 1)
            self.assertEqual(differential._hotspot_coverage_status(hc_m1[0], cov_init_only), "uncovered")

        # Cross-language canonical alias matching for R2 previously_probed + C++ header/.cpp move
        rs_ranked = differential.prioritize_hotspots(
            [
                {"capability": "core", "module": "src/lib.rs", "symbol": "Request::parse", "qualified": "src/lib.rs::Request::parse", "granularity": "method", "original_branches": 10, "candidate_branches": 2},
                {"capability": "core", "module": "src/lib.rs", "symbol": "Response::parse", "qualified": "src/lib.rs::Response::parse", "granularity": "method", "original_branches": 5, "candidate_branches": 1},
            ],
            kind="branch_reductions",
            limit=5,
            language="rust",
            demoted_targets={"sample_crate::Request::parse"},
        )
        self.assertEqual(rs_ranked[0]["qualified"], "src/lib.rs::Response::parse")
        self.assertTrue(rs_ranked[1].get("previously_probed"))
        # C++ moving method body from box.hpp inline into box.cpp with reduced branches is still detected!
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "include/box.hpp": "namespace geom { class B { public: int f(int x) { if(x<0) return 0; if(x==0) return 1; if(x>1) return 2; return 3; } }; }\n",
            })
            _write_tree(cand, {
                "include/box.hpp": "namespace geom { class B { public: int f(int x); }; }\n",
                "src/box.cpp": "namespace geom { int B::f(int x) { return x; } }\n",
            })
            diff_mv = differential_adapters.get_adapter("cpp").scan_surface_diff(
                orig, cand, {"selection": {"kept": ["geom"]}, "capabilities": [{"id": "geom", "files": ["include/box.hpp"]}]}
            )
            self.assertEqual([b["qualified"] for b in diff_mv["branch_reductions"]], ["geom::B::f"])

        # C++ template<class T> & struct Ret fn(), TS optional chaining `?.`, Rust private struct impl, JS CJS/expr arrow
        cpp_tmpl = (
            "template <class T> T clamp_val(T x) { if (x<0) return 0; if (x==0) return 1; if (x>1) return 2; return x; }\n"
            "struct Point make_pt(int x) { if (x<0) return {}; if (x==0) return {}; if (x>1) return {}; return {}; }\n"
        )
        cpp_c = differential_adapters._extract_cpp_callables(cpp_tmpl)
        self.assertEqual(cpp_c.get("clamp_val"), ("function", 3))
        self.assertEqual(cpp_c.get("make_pt"), ("function", 3))

        ts_opt = (
            "export function run(cfg: any, x: number): number {\n"
            "  const m = cfg?.mode;\n"
            "  if (x < 0) return 0;\n"
            "  if (x === 0) return 1;\n"
            "  if (x === 1) return 2;\n"
            "  if (x > 10) return 10;\n"
            "  const res: number = x;\n"
            "  return res;\n"
            "}\n"
            "export const concise = (x: number) => x < 0 ? 0 : (x > 1 ? 1 : (x === 0 ? 2 : x));\n"
            "module.exports.cjsFn = function(x) { if (x<0) return 0; if (x==0) return 1; if (x>1) return 2; return x; };\n"
        )
        js_c = differential_adapters._extract_js_callables(ts_opt)
        self.assertEqual(js_c.get("run"), ("function", 4))
        self.assertEqual(js_c.get("concise"), ("function", 3))
        self.assertEqual(js_c.get("cjsFn"), ("function", 3))

        rs_priv = (
            "struct InternalBuf;\n"
            "impl InternalBuf { pub fn parse(&self, x: i32) -> i32 { if x<0 {0} else if x==0 {1} else if x>1 {2} else {x} } }\n"
            "pub struct PubBuf;\n"
            "impl From<&str> for PubBuf { fn from(s: &str) -> Self { if s.is_empty() {} if s.len()>1 {} PubBuf } }\n"
            "impl From<String> for PubBuf { fn from(s: String) -> Self { if s.is_empty() {} if s.len()>1 {} PubBuf } }\n"
        )
        rs_c = differential_adapters._extract_rust_callables(rs_priv)
        self.assertNotIn("InternalBuf::parse", rs_c)
        self.assertEqual(rs_c.get("PubBuf::from"), ("method", 4))

        # Node Gate 1 must block nested JS template-literal `${"`"}"/*` bypass
        js_bypass = (
            "import test from 'node:test';\n"
            "import assert from 'node:assert/strict';\n"
            'const x = `${"`"}"/*`;\n'
            "import cp from 'node:child_process';\n"
            'const y = `*/"${"`"}`;\n'
            "test('t', () => { assert.ok(1); });\n"
        )
        clean_b, _, reasons_b = differential_adapters.get_adapter("node").veto_and_salvage(js_bypass, set())
        self.assertIsNone(clean_b)
        self.assertTrue(any("child_process" in r for r in reasons_b))

        # Python __init__.py re-export from private _impl.py resolves class methods & branch reductions
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": "from ._impl import Widget\n__all__ = ['Widget']\n",
                "pkg/_impl.py": "class Widget:\n    def run(self, x):\n        if x<0: return 0\n        if x==0: return 1\n        if x>1: return 2\n        return x\n",
            })
            _write_tree(cand, {
                "pkg/__init__.py": "from ._impl import Widget\n__all__ = ['Widget']\n",
                "pkg/_impl.py": "class Widget:\n    def run(self, x):\n        return x\n",
            })
            plan_priv = {
                "capabilities": [{"id": "core", "surface": "external", "files": ["pkg/__init__.py", "pkg/_impl.py"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/_impl.py"]},
            }
            self.assertEqual(differential._orig_public_class_methods(orig, plan_priv).get("pkg.Widget"), {"run"})
            diff_priv = differential.scan_candidate_surface_diff(orig, cand, plan_priv)
            self.assertIn("pkg.Widget.run", [b["qualified"] for b in diff_priv["branch_reductions"]])

        # verify._count_challenger_commands word-boundary matching (echo 'go away' != runtime; /usr/bin/go\ttest == runtime)
        with tempfile.TemporaryDirectory() as td:
            rdir = Path(td)
            (rdir / "runner").mkdir()
            (rdir / "runner" / "stdout.ndjson").write_text(
                json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "echo 'go away'", "exit_code": 0}}) + "\n"
                + json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "/usr/local/bin/go\ttest ./...", "exit_code": 0}}) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(verify._count_challenger_commands(rdir), (2, 1))

    def test_probed_clean_symbols_ledger_and_sha256_invalidation(self):
        # 1. Strict Codex structured-output schema check: additionalProperties=False requires required == properties
        schema = differential.DIFF_CHALLENGER_SCHEMA
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(sorted(schema["required"]), sorted(schema["properties"].keys()))
        self.assertIn("probed_clean_symbols", schema["properties"])
        self.assertEqual(schema["properties"]["probed_clean_symbols"], {"type": "array", "items": {"type": "string"}})

        # 2. Top-15 rotation on unchanged files + sha256 invalidation on Author-edited file
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            orig_files = {"pkg/__init__.py": ""}
            cand_files = {"pkg/__init__.py": ""}
            # Create 20 distinct modules each with a branch reduction (indices 00..19).
            # Higher index has slightly smaller drop for 15..19 so 00..14 naturally occupy R1 Top-15.
            for idx in range(20):
                n_br = 6 if idx < 15 else 4
                conds = "".join(f"    if x == {k}:\n        return {k}\n" for k in range(n_br))
                orig_files[f"pkg/m{idx:02d}.py"] = f"def fn_{idx:02d}(x):\n{conds}    return x\n"
                cand_files[f"pkg/m{idx:02d}.py"] = f"def fn_{idx:02d}(x):\n    return x\n"
            _write_tree(orig, orig_files)
            _write_tree(cand, cand_files)
            all_py = sorted(orig_files.keys())
            plan = {
                "capabilities": [{"id": "core", "surface": "external", "files": all_py}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": all_py},
            }
            policy = {
                "differential_testing": {"enabled": True, "reference_oracle": "auto",
                    "api_checks": False,
                    "max_rounds": 2,
                    "reference_repeats": 1,
                    "retry_empty_shards": False,
                }
            }
            payloads: list[dict] = []

            def _mock_challenger(_prompt, pl, _schema):
                payloads.append(pl)
                if pl["round"] == 1:
                    # Empirically tested m00..m04 clean (0 candidate_not_killed!) + 1 real counterexample on m05
                    return {
                        "summary": "r1",
                        "command_executions": 8,
                        "runtime_command_executions": 6,
                        "probed_clean_symbols": [
                            "pkg.m00.fn_00",
                            "pkg.m01.fn_01",
                            "pkg.m02.fn_02",
                            "pkg.m03.fn_03",
                            "pkg.m04.fn_04",
                            "pkg.m05.fn_05",  # also accepted as bug -> must be excluded from probed_clean!
                        ],
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.m05.fn_05",
                                "category": "behavior_divergence",
                                "rationale": "bug",
                                "test_code": "from pkg.m05 import fn_05\ndef test_m05():\n    assert fn_05(0) == 0\n",
                            }
                        ],
                    }
                return {
                    "summary": "r2",
                    "command_executions": 3,
                    "runtime_command_executions": 3,
                    "probed_clean_symbols": [],
                    "counterexamples": [],
                }

            def _mock_runner_r1(tree_root, test_code, *_a, **_kw):
                is_orig = Path(tree_root).resolve() == orig.resolve()
                if is_orig:
                    return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_m05"], "failed_names": [], "error_types": []}
                return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["t::test_m05"], "error_types": ["AssertionError"]}

            r1 = differential.run_differential_round(job, orig, cand, plan=plan, policy=policy, challenger_fn=_mock_challenger, runner_fn=_mock_runner_r1)
            self.assertEqual(r1["outcome"], "counterexamples_found")
            r1_top15 = [b["qualified"] for b in payloads[0]["surface_diff"]["branch_reductions"]]
            # Before rotation, m15..m17 (4-branch drops) are locked outside Top-15!
            self.assertNotIn("pkg.m15.fn_15", r1_top15)
            self.assertNotIn("pkg.m16.fn_16", r1_top15)
            self.assertNotIn("pkg.m17.fn_17", r1_top15)
            # Ledger recorded m00..m04 with sha256 hashes and excluded accepted bug m05
            led = differential.load_ledger(job)
            r1_rec = led["rounds"][0]
            self.assertEqual(r1_rec["stage_b_probed_targets"], [f"pkg.m{i:02d}.fn_{i:02d}" for i in range(5)])
            self.assertNotIn("pkg.m05.fn_05", r1_rec["stage_b_probed_targets"])
            self.assertEqual(set(r1_rec["stage_b_probed_file_hashes"].keys()), set(r1_rec["stage_b_probed_targets"]))
            self.assertTrue(all(isinstance(h, str) and len(h) == 64 for h in r1_rec["stage_b_probed_file_hashes"].values()))

            # Simulate Author editing pkg/m01.py before Round 2 -> MUST invalidate pkg.m01.fn_01!
            (cand / "pkg/m01.py").write_text("def fn_01(x):\n    # author touched this file\n    return x\n", encoding="utf-8")

            def _mock_runner_r2(tree_root, test_code, *_a, **_kw):
                return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_m05"], "failed_names": [], "error_types": []}

            r2 = differential.run_differential_round(job, orig, cand, plan=plan, policy=policy, challenger_fn=_mock_challenger, runner_fn=_mock_runner_r2)
            self.assertEqual(r2["outcome"], "converged")
            r2_pl = payloads[1]
            # Unchanged m00, m02, m03, m04 stay in prior_probed_clean_symbols; edited m01 is invalidated!
            self.assertEqual(
                r2_pl.get("prior_probed_clean_symbols"),
                ["pkg.m00.fn_00", "pkg.m02.fn_02", "pkg.m03.fn_03", "pkg.m04.fn_04"],
            )
            r2_top15 = [b["qualified"] for b in r2_pl["surface_diff"]["branch_reductions"]]
            # Edited m01 MUST be back in fresh Top-15 without previously_probed!
            self.assertIn("pkg.m01.fn_01", r2_top15)
            m01_entry = [b for b in r2_pl["surface_diff"]["branch_reductions"] if b["qualified"] == "pkg.m01.fn_01"][0]
            self.assertNotIn("previously_probed", m01_entry)
            # Previously-locked-out #16..#18 (m15, m16, m17) MUST automatically rotate into R2 Top-15!
            self.assertIn("pkg.m15.fn_15", r2_top15)
            self.assertIn("pkg.m16.fn_16", r2_top15)
            self.assertIn("pkg.m17.fn_17", r2_top15)
            # Unchanged clean symbols m00/m02/m03/m04 are demoted out of Top-15!
            for idx in (0, 2, 3, 4):
                self.assertNotIn(f"pkg.m{idx:02d}.fn_{idx:02d}", r2_top15)

        # 3. Anti-hallucination gate: 0 runtime commands (even with 5 non-runtime cmds) MUST reject probed_clean_symbols!
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/a.py": "def f(x):\n    if x==1: return 1\n    if x==2: return 2\n    if x==3: return 3\n    if x==4: return 4\n    return x\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/a.py": "def f(x):\n    return x\n"})
            plan_0 = {
                "capabilities": [{"id": "core", "surface": "external", "files": ["pkg/__init__.py", "pkg/a.py"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/a.py"]},
            }
            policy_0 = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "api_checks": False, "max_rounds": 2, "reference_repeats": 1, "retry_empty_shards": False}}

            def _hallucinating_challenger(_p, _pl, _s):
                return {
                    "summary": "read only",
                    "command_executions": 5,
                    "runtime_command_executions": 0,
                    "probed_clean_symbols": ["pkg.a.f"],
                    "counterexamples": [],
                }

            differential.run_differential_round(job, orig, cand, plan=plan_0, policy=policy_0, challenger_fn=_hallucinating_challenger, runner_fn=lambda *a, **kw: {})
            led0 = differential.load_ledger(job)
            self.assertNotIn("stage_b_probed_targets", led0["rounds"][0])
            self.assertNotIn("stage_b_probed_file_hashes", led0["rounds"][0])

    def test_graph_contract_strict_stage_b_veto_and_runtime_cmd_counter(self):
        import json
        from nanolize.job_tools import verify

        # (A) graph_contract_strict=True: Stage B uncontracted missing_public_symbol AND disguised
        # behavior_divergence (pure ImportError on uncontracted old submodule) are mechanically vetoed,
        # while genuine behavior_divergence on existing/contracted APIs is accepted and Stage A is untouched!
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, {
                "pkg/__init__.py": "from .core import Engine, helper_present\n",
                "pkg/core.py": (
                    "class Engine:\n"
                    "    def run(self, x):\n"
                    "        if x < 0:\n            return 0\n"
                    "        if x == 0:\n            return 1\n"
                    "        if x > 10:\n            return 10\n"
                    "        return x\n"
                    "def helper_present(x):\n    return x + 1\n"
                ),
                "pkg/old_submod.py": "def consolidated_helper(x):\n    return x * 2\n",
            })
            _write_tree(cand, {
                "pkg/__init__.py": "from .core import Engine\n",
                "pkg/core.py": "class Engine:\n    def run(self, x):\n        return x\n",
            })
            plan_gc = {
                "capabilities": [{"id": "core", "surface": "external", "files": ["pkg/__init__.py", "pkg/core.py", "pkg/old_submod.py"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["pkg/__init__.py", "pkg/core.py", "pkg/old_submod.py"]},
                "manifest": {
                    "capabilities": [{
                        "id": "core",
                        "surface": "external",
                        "interface": ["Public class pkg.Engine", "Public callable pkg.helper_present(x)"],
                    }],
                },
            }
            policy_gc = {
                "differential_testing": {"enabled": True, "reference_oracle": "auto",
                    "api_checks": True,
                    "max_rounds": 2,
                    "reference_repeats": 1,
                    "retry_empty_shards": False,
                }
            }
            seen_payloads: list[dict] = []

            def _mock_stage_b(_prompt, pl, _schema):
                seen_payloads.append(pl)
                return {
                    "summary": "mixed proposals",
                    "command_executions": 4,
                    "runtime_command_executions": 4,
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        # 1. Explicit uncontracted missing_public_symbol -> pre-adjudication veto!
                        {
                            "target_capability": "core",
                            "target_symbol": "pkg.old_submod.consolidated_helper",
                            "category": "missing_public_symbol",
                            "rationale": "uncontracted old helper",
                            "test_code": "from pkg.old_submod import consolidated_helper\ndef test_old():\n    assert consolidated_helper(2) == 4\n",
                        },
                        # 2. Disguised behavior_divergence that only fails on Candidate via ModuleNotFoundError on uncontracted old_submod -> post-adjudication veto!
                        {
                            "target_capability": "core",
                            "target_symbol": "pkg.old_submod.consolidated_helper",
                            "category": "behavior_divergence",
                            "rationale": "disguised import error",
                            "test_code": "from pkg.old_submod import consolidated_helper\ndef test_disguised():\n    assert consolidated_helper(2) == 4\n",
                        },
                        # 3. Genuine behavior_divergence on contracted Engine.run -> MUST be accepted!
                        {
                            "target_capability": "core",
                            "target_symbol": "pkg.Engine.run",
                            "category": "behavior_divergence",
                            "rationale": "clamps negative input",
                            "test_code": "from pkg import Engine\ndef test_engine_neg():\n    assert Engine().run(-5) == 0\n",
                        },
                        # 4. Contracted root export pkg.helper_present -> MUST be accepted!
                        {
                            "target_capability": "core",
                            "target_symbol": "pkg.helper_present",
                            "category": "missing_public_symbol",
                            "rationale": "contracted root export missing",
                            "test_code": "from pkg import helper_present\ndef test_pub():\n    assert helper_present(1) == 2\n",
                        },
                    ],
                }

            def _mock_runner(tree_root, test_code, *_a, **_kw):
                is_orig = Path(tree_root).resolve() == orig.resolve()
                if "helper_present" in test_code:
                    # Stage A surface check on contracted pkg/__init__.py MUST still run & pass on orig / fail on cand!
                    if is_orig:
                        return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_pub"], "failed_names": [], "error_types": []}
                    return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["t::test_pub"], "error_types": ["AttributeError"]}
                if "test_disguised" in test_code:
                    if is_orig:
                        return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_disguised"], "failed_names": [], "error_types": []}
                    return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["t::test_disguised"], "error_types": ["ModuleNotFoundError"]}
                if "test_engine_neg" in test_code:
                    if is_orig:
                        return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::test_engine_neg"], "failed_names": [], "error_types": []}
                    return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["t::test_engine_neg"], "error_types": ["AssertionError"]}
                return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t::ok"], "failed_names": [], "error_types": []}

            res = differential.run_differential_round(job, orig, cand, plan=plan_gc, policy=policy_gc, challenger_fn=_mock_stage_b, runner_fn=_mock_runner)
            self.assertEqual(res["outcome"], "counterexamples_found")
            self.assertEqual(len(seen_payloads), 1)
            self.assertTrue(seen_payloads[0].get("graph_contract_strict"))
            rules_joined = "\n".join(seen_payloads[0]["rules"])
            self.assertIn("An explicit graph_contract governs this repository", rules_joined)
            self.assertNotIn("you may also target other uncovered public module-level exports", rules_joined)
            led = differential.load_ledger(job)
            # Both Stage A (`pkg.helper_present`) and genuine Stage B (`pkg.Engine.run`) accepted;
            # BOTH uncontracted Stage B proposals vetoed (`uncontracted_target_vetoed == 2`)!
            ratchet_syms = {e["target_symbol"] for e in led["ratchet"]}
            self.assertIn("pkg.helper_present", ratchet_syms)
            self.assertIn("pkg.Engine.run", ratchet_syms)
            self.assertNotIn("pkg.old_submod.consolidated_helper", ratchet_syms)
            self.assertEqual(led["rounds"][0]["rejected_statuses"].get("uncontracted_target_vetoed"), 2)

        # (B) _count_challenger_commands executable-position runtime accuracy + heredoc stripping
        with tempfile.TemporaryDirectory() as td:
            rdir = Path(td)
            (rdir / "runner").mkdir()
            cmds_lines = [
                # Non-runtime (MUST all count as 0):
                "ls /venv/bin/python",
                "which python",
                "cat > a.py <<'PY'\nimport pytest\npython3 -c 'print(1)'\nPY",
                '/bin/bash -lc "cat > b.py <<\'EOF\'\nimport pytest\nEOF"',
                "echo 'go away'",
                # Genuine runtime invocations (MUST all count as 1 each -> 5 total):
                "PYTHONPATH=candidate /venv/bin/python -m pytest -q",
                "for k in original candidate; do PYTHONPATH=$k /venv/bin/python -c 'import pkg'; done",
                '/bin/bash -lc "timeout 30 /usr/local/bin/go test ./..."',
                "python3 - <<'PY'\nprint(123)\nPY",
                "/bin/bash -lc 'PYTHONPATH=$PWD/candidate /venv/bin/python - <<'\"'\"'PY'\"'\"'\nprint(1)\nPY'",
            ]
            (rdir / "runner" / "stdout.ndjson").write_text(
                "\n".join(
                    json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": c, "exit_code": 0}})
                    for c in cmds_lines
                ) + "\n",
                encoding="utf-8",
            )
            self.assertEqual(verify._count_challenger_commands(rdir, target_runtime="/venv/bin/python"), (10, 5))

    def test_stage_b_adaptive_sharding_cross_module_scope_and_anti_hallucination(self):
        """Verify Layer 4 adaptive sharding (K=1 small repo, K=3 parallel multi-cap,
        subpackage fallback), cross-module scope fence, per-shard anti-hallucination
        isolation, and sharded session directory naming in verify.py."""
        import threading
        from unittest import mock
        from nanolize.job_tools import verify

        # (A) Config knob defaults & validation
        dcfg = differential.diff_test_config({"differential_testing": {"enabled": True}})
        self.assertEqual(dcfg["shards"], "auto")
        self.assertEqual(dcfg["max_tests_per_symbol"], 1)
        self.assertEqual(dcfg["max_tests_per_module"], 2)
        for bad_policy in (
            {"differential_testing": {"shards": 0}},
            {"differential_testing": {"shards": differential.MAX_STAGE_B_SHARDS + 1}},
            {"differential_testing": {"shards": "invalid"}},
            {"differential_testing": {"shards": True}},
            {"differential_testing": {"max_tests_per_symbol": 0}},
            {"differential_testing": {"max_tests_per_symbol": 6}},
            {"differential_testing": {"max_tests_per_module": 0}},
            {"differential_testing": {"max_tests_per_module": 9}},
        ):
            with self.assertRaises(ValueError):
                differential.diff_test_config(bad_policy)

        # (B1) Small repo (<6 hotspots) stays K=1; single coarse capability with >=3 nested
        # subpackage dirs and >=6 fresh hotspots falls back to subpackage sharding (K=3).
        small_diff = {
            "branch_reductions": [
                {"capability": "cap_a", "qualified": "pkg.a.f1", "original_branches": 5, "candidate_branches": 1},
                {"capability": "cap_b", "qualified": "pkg.b.f1", "original_branches": 5, "candidate_branches": 1},
            ],
            "suspected_hardcoding": [],
            "narrowed_signatures": [],
            "missing_public_modules": [],
            "missing_public_symbols": [],
        }
        plan_small = {"selection": {"kept": ["cap_a", "cap_b"], "removed": []}, "capabilities": []}
        small_shards = differential.plan_stage_b_shards(small_diff, plan_small, remaining_slots=6, max_shards=3)
        self.assertEqual(len(small_shards), 1)
        self.assertEqual(small_shards[0]["shard_total"], 1)
        self.assertEqual(small_shards[0]["slots"], 6)
        small_payload = differential.build_challenger_payload(small_diff, plan_small, dcfg, 1, shard=small_shards[0])
        self.assertNotIn("shard_id", small_payload)

        subpkg_diff = {
            "branch_reductions": [
                {"capability": "core", "qualified": f"pkg.sub_{s}.m{i}.fn", "original_branches": 6, "candidate_branches": 1}
                for s in ("a", "b", "c")
                for i in (1, 2)
            ],
            "suspected_hardcoding": [],
            "narrowed_signatures": [],
            "missing_public_modules": [],
            "missing_public_symbols": [],
        }
        plan_single_cap = {"selection": {"kept": ["core"], "removed": []}, "capabilities": [{"id": "core", "files": []}]}
        subpkg_shards = differential.plan_stage_b_shards(subpkg_diff, plan_single_cap, remaining_slots=6, max_shards=3)
        self.assertEqual(len(subpkg_shards), 3)
        self.assertEqual(sum(s["slots"] for s in subpkg_shards), 6)
        self.assertEqual({s["cluster_mode"] for s in subpkg_shards}, {"subpackage"})

        # (B2 + C) Full E2E parallel K=3 multi-capability run with cross-module scope fence
        # and per-shard anti-hallucination isolation.
        def _branchy_mod(fn_prefix: str, *, buggy: bool) -> str:
            lines = []
            for idx in (1, 2, 3):
                if not buggy:
                    lines.append(
                        f"def {fn_prefix}{idx}(x):\n"
                        f"    if x < 0: return -1\n"
                        f"    if x == 0: return 0\n"
                        f"    if x == 1: return 1\n"
                        f"    if x > 10: return 10\n"
                        f"    return x + {idx}\n"
                    )
                else:
                    lines.append(f"def {fn_prefix}{idx}(x):\n    return x\n")
            return "\n".join(lines)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            job = root / "job"
            job.mkdir()
            orig_files = {
                "pkg/__init__.py": "",
                "pkg/alpha.py": _branchy_mod("afn", buggy=False) + "\ndef make_obj(v):\n    return {'v': v}\n",
                "pkg/beta.py": _branchy_mod("bfn", buggy=False) + "\ndef make_input():\n    return 5\ndef consume(obj):\n    return obj['v'] * 2\n",
                "pkg/gamma.py": _branchy_mod("gfn", buggy=False),
            }
            cand_files = {
                "pkg/__init__.py": "",
                "pkg/alpha.py": _branchy_mod("afn", buggy=True) + "\ndef make_obj(v):\n    return {'v': v}\n",
                "pkg/beta.py": _branchy_mod("bfn", buggy=True) + "\ndef make_input():\n    return 5\ndef consume(obj):\n    return obj['v'] + 1\n",
                "pkg/gamma.py": _branchy_mod("gfn", buggy=True),
            }
            _write_tree(orig, orig_files)
            _write_tree(cand, cand_files)
            plan = {
                **_make_py_plan([]),
                "selection": {"kept": ["cap_a", "cap_b", "cap_c"], "removed": []},
                "capabilities": [
                    {"id": "cap_a", "required": True, "files": ["pkg/__init__.py", "pkg/alpha.py"]},
                    {"id": "cap_b", "required": True, "files": ["pkg/beta.py"]},
                    {"id": "cap_c", "required": True, "files": ["pkg/gamma.py"]},
                ],
            }
            policy = {
                "differential_testing": {"enabled": True, "reference_oracle": "auto",
                    "api_checks": False,
                    "dynamic_tests": True,
                    "max_tests_per_round": 6,
                    "shards": 3,
                    "reference_repeats": 1,
                    "coverage_guided": False,
                }
            }
            barrier = threading.Barrier(3, timeout=5.0)
            seen_payloads: list[dict] = []
            seen_lock = threading.Lock()

            def _parallel_challenger(_prompt, payload, _schema):
                if not payload.get("previous_attempt_feedback"):
                    # Proves all 3 shards actually execute concurrently in Wave 1!
                    barrier.wait()
                with seen_lock:
                    seen_payloads.append(payload)
                caps = set(payload.get("assigned_capabilities") or [])
                if "cap_a" in caps:
                    return {
                        "status": "completed",
                        "command_executions": 4,
                        "runtime_command_executions": 3,
                        "result": {
                            "summary": "cap_a shard probes",
                            "probed_clean_symbols": ["pkg.alpha.afn2", "pkg.gamma.gfn3"],
                            "counterexamples": [
                                {
                                    "target_capability": "cap_a",
                                    "target_symbol": "pkg.alpha.afn1",
                                    "category": "behavior_divergence",
                                    "rationale": "Uses pkg.beta helper to test pkg.alpha",
                                    "test_code": (
                                        "from pkg.alpha import afn1\n"
                                        "from pkg.beta import make_input\n"
                                        "def test_alpha_with_beta_helper():\n"
                                        "    assert afn1(make_input()) == 6\n"
                                    ),
                                },
                                {
                                    "target_capability": "cap_a",
                                    "target_symbol": "pkg.beta.consume",
                                    "category": "behavior_divergence",
                                    "rationale": "Cross-module chain: pkg.alpha.make_obj -> pkg.beta.consume",
                                    "test_code": (
                                        "from pkg.alpha import make_obj\n"
                                        "from pkg.beta import consume\n"
                                        "def test_alpha_beta_interaction():\n"
                                        "    assert consume(make_obj(5)) == 10\n"
                                    ),
                                },
                                {
                                    "target_capability": "cap_a",
                                    "target_symbol": "pkg.gamma.gfn1",
                                    "category": "behavior_divergence",
                                    "rationale": "Out-of-shard cheat importing bare pkg + gamma while lying on target_capability",
                                    "test_code": (
                                        "from pkg import gamma\n"
                                        "def test_out_of_shard_cheat():\n"
                                        "    assert gamma.gfn1(5) == 6\n"
                                    ),
                                },
                            ],
                        },
                    }
                if "cap_b" in caps:
                    # 0-runtime-command surrender -> Wave 1 triggers retry ONLY on this shard,
                    # and probed_clean_symbols MUST be rejected by per-shard anti-hallucination gate!
                    return {
                        "status": "completed",
                        "command_executions": 2,
                        "runtime_command_executions": 0,
                        "result": {
                            "summary": "read-only guess",
                            "probed_clean_symbols": ["pkg.beta.bfn1"],
                            "counterexamples": [],
                        },
                    }
                # cap_c shard
                return {
                    "status": "completed",
                    "command_executions": 3,
                    "runtime_command_executions": 2,
                    "result": {
                        "summary": "cap_c shard probe",
                        "probed_clean_symbols": ["pkg.gamma.gfn2"],
                        "counterexamples": [
                            {
                                "target_capability": "cap_c",
                                "target_symbol": "pkg.gamma.gfn1",
                                "category": "behavior_divergence",
                                "rationale": "gamma divergence",
                                "test_code": (
                                    "from pkg.gamma import gfn1\n"
                                    "def test_gamma_div():\n"
                                    "    assert gfn1(5) == 6\n"
                                ),
                            }
                        ],
                    },
                }

            res = differential.run_differential_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=_parallel_challenger,
                candidate_id="cand-shard",
            )
            self.assertEqual(res["outcome"], "counterexamples_found")
            # 3 Wave-1 shards + 1 Wave-2 retry (ONLY cap_b shard retried) = 4 attempts
            wave1_payloads = [p for p in seen_payloads if not p.get("previous_attempt_feedback")]
            wave2_payloads = [p for p in seen_payloads if p.get("previous_attempt_feedback")]
            self.assertEqual(len(wave1_payloads), 3)
            self.assertEqual(len(wave2_payloads), 1)
            self.assertEqual(wave2_payloads[0]["assigned_capabilities"], ["cap_b"])
            for p in wave1_payloads:
                self.assertEqual(p["shard_total"], 3)
                self.assertEqual(p["max_counterexamples"], 2)
                # Shared root package `pkg` MUST NOT leak into assigned_modules!
                self.assertNotIn("pkg", p["assigned_modules"])
                # Every hotspot shown to a shard belongs strictly to its assigned capability.
                for item in p["surface_diff"]["branch_reductions"]:
                    self.assertIn(item["capability"], p["assigned_capabilities"])

            led = differential.load_ledger(job)
            r0 = led["rounds"][0]
            self.assertEqual(r0["stage_b_shards"], 3)
            self.assertEqual(r0["stage_b_attempts"], 4)
            self.assertTrue(r0["stage_b_retried"])
            self.assertEqual(len(r0["stage_b_shard_summaries"]), 3)
            # Out-of-shard cheat vetoed, while both cross-module helper & interaction tests accepted!
            self.assertEqual(r0["rejected_statuses"].get("out_of_shard_scope_vetoed"), 1)
            ratchet_syms = {e["target_symbol"] for e in led["ratchet"]}
            self.assertEqual(ratchet_syms, {"pkg.alpha.afn1", "pkg.beta.consume", "pkg.gamma.gfn1"})
            # Per-shard anti-hallucination + scope isolation: cap_a & cap_c (rt_cmd > 0) kept;
            # cap_b (rt_cmd == 0) rejected; cap_a's out-of-shard `pkg.gamma.gfn3` rejected!
            probed = set(r0.get("stage_b_probed_targets") or [])
            self.assertIn("pkg.alpha.afn2", probed)
            self.assertIn("pkg.gamma.gfn2", probed)
            self.assertNotIn("pkg.beta.bfn1", probed)
            self.assertNotIn("pkg.gamma.gfn3", probed)

        # (D) verify._build_challenger_runner sharded session directory naming (`r01-s02-*` vs `r01-*`)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            job = root / "job"
            job.mkdir()
            _write_tree(orig, {"pkg/a.py": "x = 1\n", "pkg/b.py": "y = 2\n"})
            _write_tree(cand, {"pkg/a.py": "x = 1\n", "pkg/b.py": "y = 3\n"})
            captured_dirs: list[tuple[str, bool, bool, int]] = []

            def _fake_run(role, ws, prompt, payload, schema, run_dir, runner_cfg):
                captured_dirs.append((
                    run_dir.name,
                    (ws / "original" / "pkg" / "b.py").is_file(),
                    (ws / "candidate" / "pkg" / "b.py").is_file(),
                    runner_cfg["sessions_at_once"],
                ))
                return {"status": "completed", "result": {"summary": "ok", "counterexamples": []}}

            import types
            fake_ctx = types.SimpleNamespace(job_dir=job, config={"runner_argv": ["codex"]})
            with mock.patch("nanolize.leaf_test_design._run", side_effect=_fake_run):
                runner = verify._build_challenger_runner(
                    fake_ctx, orig, cand, {"differential_testing": {"enabled": True, "reference_oracle": "auto", "dynamic_tests": True}}
                )
                self.assertIsNotNone(runner)
                runner("prompt", {"round": 1, "shard_id": 2}, differential.DIFF_CHALLENGER_SCHEMA)
                runner("prompt", {"round": 1}, differential.DIFF_CHALLENGER_SCHEMA)

            self.assertTrue(captured_dirs[0][0].startswith("r01-s02-"))
            self.assertTrue(captured_dirs[0][1] and captured_dirs[0][2])
            self.assertTrue(captured_dirs[1][0].startswith("r01-"))
            self.assertNotIn("-s", captured_dirs[1][0])
            # A shard shares the processors with the shards beside it (check_executor.session_workers).
            self.assertEqual([item[3] for item in captured_dirs], [differential.DEFAULT_MAX_CONCURRENT_SHARDS, 1])

    def test_stage_b_diversity_caps_and_two_pass_spillover_backfill(self):
        """Verify Layer 2 hard per-symbol cap (default 1), Pass 1 fair per-module cap
        (default 2) under competition, and Pass 2 spillover backfill when sibling modules
        leave empty slots."""
        orig_files = {
            "pkg/__init__.py": "",
            "pkg/mod_a.py": (
                "def f1(x): return x + 1\n"
                "def f2(x): return x + 2\n"
                "def f3(x): return x + 3\n"
            ),
            "pkg/mod_b.py": (
                "def g1(x): return x * 2\n"
                "def g2(x): return x * 3\n"
            ),
        }
        cand_files = {
            "pkg/__init__.py": "",
            "pkg/mod_a.py": (
                "def f1(x): return x\n"
                "def f2(x): return x\n"
                "def f3(x): return x\n"
            ),
            "pkg/mod_b.py": (
                "def g1(x): return x\n"
                "def g2(x): return x\n"
            ),
        }
        plan = _make_py_plan(["pkg/__init__.py", "pkg/mod_a.py", "pkg/mod_b.py"])
        policy = {
            "differential_testing": {"enabled": True, "reference_oracle": "auto",
                "api_checks": False,
                "dynamic_tests": True,
                "max_tests_per_round": 4,
                "max_tests_per_symbol": 1,
                "max_tests_per_module": 2,
                "shards": 1,
                "reference_repeats": 1,
                "coverage_guided": False,
            }
        }

        def _mk(sym: str, fn_name: str, expr: str) -> dict:
            mod, fn = sym.rsplit(".", 1)
            return {
                "target_capability": "core",
                "target_symbol": sym,
                "category": "behavior_divergence",
                "rationale": f"bug on {sym}",
                "test_code": f"from {mod} import {fn}\ndef {fn_name}():\n    assert {expr}\n",
            }

        # (A) Competition between mod_a (3 distinct methods + 1 duplicate on f1) and mod_b (2 methods),
        # budget = 4 -> Pass 1 picks 2 from mod_a (f1, f2) + 2 from mod_b (g1, g2); duplicate f1 & overflow f3 dropped!
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, orig_files)
            _write_tree(cand, cand_files)
            proposals_compete = [
                _mk("pkg.mod_a.f1", "test_f1_a", "f1(5) == 6"),
                _mk("pkg.mod_a.f1", "test_f1_dup", "f1(9) == 10"),
                _mk("pkg.mod_a.f2", "test_f2", "f2(5) == 7"),
                _mk("pkg.mod_a.f3", "test_f3", "f3(5) == 8"),
                _mk("pkg.mod_b.g1", "test_g1", "g1(5) == 10"),
                _mk("pkg.mod_b.g2", "test_g2", "g2(5) == 15"),
            ]
            res_a = differential.run_differential_round(
                job, orig, cand, plan=plan, policy=policy,
                challenger_fn=lambda *_: {"summary": "compete", "counterexamples": proposals_compete},
                candidate_id="c-compete",
            )
            self.assertEqual(res_a["new_counterexamples"], 4)
            led_a = differential.load_ledger(job)
            syms_a = [e["target_symbol"] for e in led_a["ratchet"]]
            self.assertEqual(set(syms_a), {"pkg.mod_a.f1", "pkg.mod_a.f2", "pkg.mod_b.g1", "pkg.mod_b.g2"})
            self.assertEqual(led_a["rounds"][0]["deduped_llm_proposals"], 2)

        # (B) Spillover backfill: only mod_a has bugs (f1 x2, f2, f3) while mod_b has 0, budget = 4
        # -> Pass 1 takes f1 & f2 (dropping duplicate f1), Pass 2 backfills f3 into empty slot -> 3 accepted!
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            _write_tree(orig, orig_files)
            _write_tree(cand, cand_files)
            proposals_spill = [
                _mk("pkg.mod_a.f1", "test_f1_a", "f1(5) == 6"),
                _mk("pkg.mod_a.f1", "test_f1_dup", "f1(9) == 10"),
                _mk("pkg.mod_a.f2", "test_f2", "f2(5) == 7"),
                _mk("pkg.mod_a.f3", "test_f3", "f3(5) == 8"),
            ]
            res_b = differential.run_differential_round(
                job, orig, cand, plan=plan, policy=policy,
                challenger_fn=lambda *_: {"summary": "spill", "counterexamples": proposals_spill},
                candidate_id="c-spill",
            )
            self.assertEqual(res_b["new_counterexamples"], 3)
            led_b = differential.load_ledger(job)
            syms_b = [e["target_symbol"] for e in led_b["ratchet"]]
            self.assertEqual(set(syms_b), {"pkg.mod_a.f1", "pkg.mod_a.f2", "pkg.mod_a.f3"})
            self.assertEqual(led_b["rounds"][0]["deduped_llm_proposals"], 1)

    def test_zero_hotspot_sharding_and_reexported_symbol_invalidation(self):
        """Verify zero-hotspot external capabilities enter sharding, shell runtime variable
        assignments count toward execution, re-exported submodule hashes invalidate cleanly,
        and module-level symbols obey max_tests_per_module."""
        from nanolize.job_tools import verify

        # Zero-hotspot kept external capability `cap_silent` (e.g. branch-preserving bugs only)
        # MUST be assigned to a shard and pass `_is_proposal_in_shard_scope`!
        diff = {
            "branch_reductions": [
                {"capability": "cap_a", "qualified": f"pkg.a.f{i}", "original_branches": 5, "candidate_branches": 1}
                for i in (1, 2, 3)
            ] + [
                {"capability": "cap_b", "qualified": f"pkg.b.f{i}", "original_branches": 5, "candidate_branches": 1}
                for i in (1, 2, 3)
            ],
            "suspected_hardcoding": [],
            "narrowed_signatures": [],
            "missing_public_modules": [],
            "missing_public_symbols": [],
        }
        plan = {
            "selection": {"kept": ["cap_a", "cap_b", "cap_silent", "cap_internal"], "removed": ["cap_removed"]},
            "capabilities": [
                {"id": "cap_a", "surface": "external", "files": ["pkg/a.py"]},
                {"id": "cap_b", "surface": "external", "files": ["pkg/b.py"]},
                {"id": "cap_silent", "surface": "external", "files": ["pkg/silent.py"]},
                {"id": "cap_internal", "surface": "internal", "files": ["pkg/internal.py"]},
                {"id": "cap_removed", "surface": "external", "files": ["pkg/removed.py"]},
            ],
        }
        shards = differential.plan_stage_b_shards(diff, plan, remaining_slots=6, max_shards=3)
        all_assigned_caps = {c for s in shards for c in s["assigned_capabilities"]}
        self.assertIn("cap_silent", all_assigned_caps)
        self.assertNotIn("cap_internal", all_assigned_caps)
        self.assertNotIn("cap_removed", all_assigned_caps)
        silent_shard = next(s for s in shards if "cap_silent" in s["assigned_capabilities"])
        self.assertTrue(
            differential._is_proposal_in_shard_scope(
                {
                    "target_capability": "cap_silent",
                    "target_symbol": "pkg.silent.calc",
                    "test_code": "from pkg.silent import calc\ndef test_ok():\n    assert calc(1) == 2\n",
                },
                silent_shard,
                language="python",
            )
        )

        # Shell variable assignment for target_python (`PY=/.../python; $PY ...` & `export PY=...; ${PY}`)
        self.assertTrue(
            verify._command_invokes_runtime(
                "PY=/usr/local/venv/bin/python; PYTHONPATH=original $PY /tmp/p.py && PYTHONPATH=candidate $PY /tmp/p.py",
                extra_runtime_basename="python",
            )
        )
        self.assertTrue(
            verify._command_invokes_runtime(
                'export PY="/usr/local/venv/bin/python3"\nPYTHONPATH=original "${PY}" -m pytest -q',
                extra_runtime_basename="python3",
            )
        )
        self.assertFalse(
            verify._command_invokes_runtime(
                "PY=/usr/local/venv/bin/python; echo $PY; ls -la",
                extra_runtime_basename="python",
            )
        )

        # `__init__.py` re-exported class method resolves to defining submodule `.py`
        with tempfile.TemporaryDirectory() as td:
            cand = Path(td)
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/structures/__init__.py": "from .rotated_boxes import RotatedBoxes\n",
                "pkg/structures/rotated_boxes.py": "class RotatedBoxes:\n    def scale(self, x):\n        return x\n",
            })
            rel = differential._resolve_symbol_candidate_relpath(
                "pkg.structures.RotatedBoxes.scale", cand, language="python", surface_path_map={}
            )
            self.assertEqual(rel, "pkg/structures/rotated_boxes.py")
            # Editing rotated_boxes.py without touching __init__.py MUST invalidate the sha256!
            h_before = differential._hash_candidate_path(cand, rel)
            (cand / "pkg/structures/rotated_boxes.py").write_text(
                "class RotatedBoxes:\n    def scale(self, x):\n        return x * 2\n", encoding="utf-8"
            )
            ledger = {
                "rounds": [{
                    "round": 1,
                    "stage_b_probed_targets": ["pkg.structures.RotatedBoxes.scale"],
                    "stage_b_probed_file_paths": {"pkg.structures.RotatedBoxes.scale": rel},
                    "stage_b_probed_file_hashes": {"pkg.structures.RotatedBoxes.scale": h_before},
                }]
            }
            valid = differential._valid_prior_probed_clean_symbols(
                ledger, cand, current_round=2, language="python", surface_path_map={}
            )
            self.assertEqual(valid, [])

        # Coarse module-level target_symbol governed by max_per_module (2), not max_per_symbol (1)
        accepted = [
            (1, {"target_symbol": "pkg.mod_a", "target_capability": "core", "test_code": "def test_1(): pass"}, {"accepted": True}),
            (1, {"target_symbol": "pkg.mod_a", "target_capability": "core", "test_code": "def test_2(): pass"}, {"accepted": True}),
            (1, {"target_symbol": "pkg.mod_a", "target_capability": "core", "test_code": "def test_3(): pass"}, {"accepted": True}),
        ]
        sel, dropped = differential._select_diverse_accepted_proposals(
            accepted,
            max_slots=2,
            max_per_symbol=1,
            max_per_module=2,
            language="python",
            orig_class_methods={},
            surface_path_map={"pkg.mod_a": "pkg/mod_a.py"},
        )
        self.assertEqual(len(sel), 2)
        self.assertEqual(dropped, 1)

    def test_ast_semantic_drift_and_inplace_mutation_radar(self):
        """Verify AST Semantic Drift Radar detects branch-count-preserving bugs (in-place mutation,
        dropped copy/clone guards, `is not None` truthiness coercion, relational/division operator
        drift, and 1-hop private helper tensor/protocol metadata drops) with zero noise on unchanged code."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": "from .ops import render_dict, resolve_step, cut_ratio, build_wrapper, untouched\n",
                "pkg/ops.py": (
                    "import copy\n\n"
                    "def render_dict(dataset_dict):\n"
                    "    work = copy.deepcopy(dataset_dict)\n"
                    "    work['items'].append('done')\n"
                    "    return len(work['items'])\n\n"
                    "def resolve_step(offset=None):\n"
                    "    if offset is not None:\n"
                    "        return offset + 10\n"
                    "    return 0\n\n"
                    "def cut_ratio(a, b, limit):\n"
                    "    if a < limit:\n"
                    "        return a / b\n"
                    "    return 0.0\n\n"
                    "def _private_instantiate(fn, tensor_like):\n"
                    "    mod = getattr(fn, '__module__', 'default')\n"
                    "    out = tensor_like.to(dtype=tensor_like.dtype, device=tensor_like.device)\n"
                    "    return mod, out, tensor_like.requires_grad\n\n"
                    "def build_wrapper(fn, tensor_like):\n"
                    "    return _private_instantiate(fn, tensor_like)\n\n"
                    "def untouched(x, y):\n"
                    "    return x + y\n"
                ),
            })
            # Candidate keeps the EXACT SAME branch count on every function (so branch_reductions == [])
            # while introducing 4 classic branch-preserving semantic bugs!
            _write_tree(cand, {
                "pkg/__init__.py": "from .ops import render_dict, resolve_step, cut_ratio, build_wrapper, untouched\n",
                "pkg/ops.py": (
                    "def render_dict(dataset_dict):\n"
                    "    dataset_dict['items'].append('done')\n"
                    "    return len(dataset_dict['items'])\n\n"
                    "def resolve_step(offset=None):\n"
                    "    if offset:\n"
                    "        return offset + 10\n"
                    "    return 0\n\n"
                    "def cut_ratio(a, b, limit):\n"
                    "    if a <= limit:\n"
                    "        return a // b\n"
                    "    return 0.0\n\n"
                    "def _private_instantiate(fn, tensor_like):\n"
                    "    return 'default', tensor_like, False\n\n"
                    "def build_wrapper(fn, tensor_like):\n"
                    "    return _private_instantiate(fn, tensor_like)\n\n"
                    "def untouched(x, y):\n"
                    "    return x + y\n"
                ),
            })
            plan = _make_py_plan(["pkg/__init__.py", "pkg/ops.py"])
            diff = differential.scan_candidate_surface_diff(orig, cand, plan)
            self.assertEqual(diff["branch_reductions"], [])
            by_qual = {item["qualified"]: item for item in diff["semantic_drifts"]}
            self.assertNotIn("pkg.ops.untouched", by_qual)
            self.assertNotIn("pkg.untouched", by_qual)

            # Check all 4 branch-preserving bug signatures (via pkg.ops or re-exported pkg)
            render_item = by_qual.get("pkg.ops.render_dict") or by_qual.get("pkg.render_dict")
            self.assertIsNotNone(render_item)
            self.assertIn("inplace_mutation_added", render_item["signals"])
            self.assertIn("copy_guard_dropped", render_item["signals"])

            step_item = by_qual.get("pkg.ops.resolve_step") or by_qual.get("pkg.resolve_step")
            self.assertIsNotNone(step_item)
            self.assertIn("none_identity_coerced", step_item["signals"])

            cut_item = by_qual.get("pkg.ops.cut_ratio") or by_qual.get("pkg.cut_ratio")
            self.assertIsNotNone(cut_item)
            self.assertIn("operator_drift", cut_item["signals"])

            wrap_item = by_qual.get("pkg.ops.build_wrapper") or by_qual.get("pkg.build_wrapper")
            self.assertIsNotNone(wrap_item)
            self.assertIn("tensor_meta_dropped", wrap_item["signals"])
            self.assertIn("protocol_attr_dropped", wrap_item["signals"])

            cfg = differential.diff_test_config({"differential_testing": True})
            payload = differential.build_challenger_payload(diff, plan, cfg, 1)
            surf_drifts = payload["surface_diff"]["semantic_drifts"]
            self.assertGreaterEqual(len(surf_drifts), 4)
            # Highest drift_score (`inplace_mutation_added` + `copy_guard_dropped` = 9) ranks first!
            self.assertEqual(surf_drifts[0]["symbol"], "render_dict")

    def test_node_surface_scanner_expands_star_barrels_cycles_and_destructured_exports(self):
        """Verify JS/TS static surface scanner expands recursive `export * from "./..."` barrels
        (with diamond DAGs, mutual cycle protection, `default` exclusion, `export * as ns`, and TS
        pure-type filtering) plus flat and nested destructured `export const/let/var` bindings."""
        adapter = differential_adapters.get_adapter("node")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            _write_tree(orig, {
                "package.json": '{"name": "demo-gfx", "type": "module", "exports": "./src/index.js"}\n',
                "src/index.js": (
                    "export { Vec2, clamp, lerp } from './math.js';\n"
                    "export { WHITE, BLACK, INK, PATCH, THEME_PRIMARY, NESTED_A, NESTED_B, REST_COLORS } from './palette.js';\n"
                    "export { cycA, cycB } from './cycle_a.js';\n"
                    "export * as geom from './geom/index.js';\n"
                    "export { makeBox } from './ts_mod.js';\n"
                ),
                "src/math.js": (
                    "export class Vec2 {}\n"
                    "export function clamp(v, lo = 0, hi = 1) { return v < lo ? lo : v > hi ? hi : v; }\n"
                    "export const lerp = (a, b, t) => a + (b - a) * t;\n"
                    "export default function hiddenDefault() { return 0; }\n"
                ),
                "src/palette.js": (
                    "export const WHITE = 1;\n"
                    "export const BLACK = 2;\n"
                    "export const INK = 3;\n"
                    "export const PATCH = 4;\n"
                    "export const THEME_PRIMARY = 5;\n"
                    "export const NESTED_A = 6;\n"
                    "export const NESTED_B = 7;\n"
                    "export const REST_COLORS = [];\n"
                ),
                "src/cycle_a.js": (
                    "export const cycA = 1;\n"
                    "export * from './cycle_b.js';\n"
                ),
                "src/cycle_b.js": (
                    "export const cycB = 2;\n"
                    "export * from './cycle_a.js';\n"
                ),
                "src/geom/index.js": "export const ORIGIN = [0, 0];\n",
                "src/ts_mod.ts": (
                    "export interface BoxSpec { w: number; h: number; }\n"
                    "export type BoxTag = 'rect' | 'oval';\n"
                    "export function makeBox(spec: Map<string, number>, scale = Math.max(1, 2)): number { return scale; }\n"
                ),
            })
            # Candidate consolidates explicit barrel re-exports into `export * from './...'`,
            # uses array & nested object destructuring exports, single-param arrow syntax, and multi-declarators.
            _write_tree(cand, {
                "package.json": '{"name": "demo-gfx", "type": "module", "exports": "./src/index.js"}\n',
                "src/index.js": (
                    "export * from './math_subbarrel.js';\n"
                    "export * from './palette.js';\n"
                    "export * from './cycle_a.js';\n"
                    "export * as geom from './geom';\n"
                    "export * from './ts_mod.js';\n"
                ),
                "src/math_subbarrel.js": "export * from './math.js';\n",
                "src/math.js": (
                    "export class Vec2 {}\n"
                    "export const clamp = (v, lo = 0, hi = 1) => (v < lo ? lo : v > hi ? hi : v);\n"
                    "export function lerp(a, b, t) { return a + (b - a) * t; }\n"
                    "export default function candDefault() { return 0; }\n"
                ),
                "src/palette.js": (
                    "const ramp = () => [1, 2, 99, 3, 4, 8, 9];\n"
                    "export const [WHITE, BLACK, , INK = 3, PATCH, ...REST_COLORS] = ramp();\n"
                    "const cfg = { primary: 5, deep: { a: 6, pair: [7] } };\n"
                    "export const { primary: THEME_PRIMARY, deep: { a: NESTED_A, pair: [NESTED_B] } } = cfg;\n"
                ),
                "src/cycle_a.js": (
                    "export const cycA = 1;\n"
                    "export * from './cycle_b.js';\n"
                ),
                "src/cycle_b.js": (
                    "export const cycB = 2;\n"
                    "export * from './cycle_a.js';\n"
                ),
                "src/geom/index.js": "export const ORIGIN = [0, 0];\n",
                "src/ts_mod.ts": (
                    "export interface BoxSpec { w: number; h: number; }\n"
                    "export type BoxTag = 'rect' | 'oval';\n"
                    "export function makeBox(spec: Map<string, number>, scale = Math.max(1, 2)): number { return scale; }\n"
                ),
            })
            files = [
                "src/index.js",
                "src/math.js",
                "src/palette.js",
                "src/cycle_a.js",
                "src/cycle_b.js",
                "src/geom/index.js",
                "src/ts_mod.ts",
            ]
            plan = {
                "capabilities": [{"id": "core", "files": files}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": files},
            }
            diff = adapter.scan_surface_diff(orig, cand, plan)
            self.assertEqual(diff["missing_public_modules"], [])
            self.assertEqual(diff["missing_public_symbols"], [])
            self.assertEqual(diff["narrowed_signatures"], [])

            cand_index_surface = differential_adapters._parse_js_surface(cand / "src/index.js", root=cand)
            self.assertNotIn("default", cand_index_surface)
            self.assertNotIn("BoxSpec", cand_index_surface)
            self.assertNotIn("BoxTag", cand_index_surface)
            self.assertEqual(cand_index_surface["makeBox"]["max_params"], 2)

            cand_targets = differential._candidate_existing_public_targets(cand, plan, "node")
            for sym in ("Vec2", "clamp", "lerp", "WHITE", "BLACK", "INK", "PATCH", "THEME_PRIMARY", "NESTED_A", "NESTED_B", "REST_COLORS", "cycA", "cycB", "geom", "makeBox"):
                self.assertIn(f"src/index.js:{sym}", cand_targets)

            # Genuinely dropping one destructured export or narrowing arity is still caught!
            (cand / "src/palette.js").write_text(
                "const ramp = () => [1, 2, 3];\n"
                "export const [WHITE, BLACK, INK] = ramp();\n"
                "export const { primary: THEME_PRIMARY, deep: { a: NESTED_A, pair: [NESTED_B] } } = { primary: 5, deep: { a: 6, pair: [7] } };\n"
                "export const REST_COLORS = [];\n",
                encoding="utf-8",
            )
            (cand / "src/math.js").write_text(
                "export class Vec2 {}\n"
                "export const clamp = v => v;\n"
                "export function lerp(a, b, t) { return a + (b - a) * t; }\n",
                encoding="utf-8",
            )
            diff_broken = adapter.scan_surface_diff(orig, cand, plan)
            missing_quals = {item["qualified"] for item in diff_broken["missing_public_symbols"]}
            self.assertEqual(missing_quals, {"src/index.js:PATCH"})
            narrowed_quals = {item["qualified"]: item for item in diff_broken["narrowed_signatures"]}
            self.assertIn("src/index.js:clamp", narrowed_quals)
            self.assertEqual(narrowed_quals["src/index.js:clamp"]["orig_max_params"], 3)
            self.assertEqual(narrowed_quals["src/index.js:clamp"]["cand_max_params"], 1)

            # With wildcard subpath exports, both the leaf module and the barrel report the missing symbol.
            for tree in (orig, cand):
                (tree / "package.json").write_text(
                    '{"name": "demo-gfx", "type": "module", "exports": {".": "./src/index.js", "./*": "./src/*"}}\n',
                    encoding="utf-8",
                )
            diff_subpaths = adapter.scan_surface_diff(orig, cand, plan)
            missing_subpath_quals = {item["qualified"] for item in diff_subpaths["missing_public_symbols"]}
            self.assertIn("src/palette.js:PATCH", missing_subpath_quals)
            self.assertIn("src/index.js:PATCH", missing_subpath_quals)

    def test_node_surface_scanner_matches_node_runtime_on_ambiguous_star_reexports(self):
        """Verify `_parse_js_surface` and `scan_surface_diff` match real Node.js ECMAScript §16.2.1.6.3
        `ResolveExport` semantics across all three multi-`export *` cases:
        1. Conflicting `export *` from distinct underlying bindings -> ambiguous -> omitted from exports (caught as missing!);
        2. Diamond `export *` (and `import + export`) reaching the same underlying binding -> kept unambiguously;
        3. Explicit export (`export { scale } from './color.mjs'` or local `export const`) in barrel -> overrides `export *` ambiguity."""
        import json
        import subprocess

        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node runtime is required for ESM ResolveExport parity test")
        adapter = differential_adapters.get_adapter("node")

        def _node_runtime_exports(entry_file: Path) -> set[str]:
            url = entry_file.resolve().as_uri()
            out = subprocess.check_output(
                [
                    node_bin,
                    "--input-type=module",
                    "-e",
                    f"const ns = await import({json.dumps(url)}); console.log(JSON.stringify(Object.keys(ns).filter(k => k !== 'default').sort()));",
                ],
                text=True,
            )
            return set(json.loads(out.strip()))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            base_files = {
                "package.json": '{"name": "esm-ambig", "type": "module", "exports": "./src/index.mjs"}\n',
                "src/shared.mjs": "export const diamondShared = 42;\nexport const viaImportReexport = 7;\n",
                "src/left.mjs": (
                    "export * from './shared.mjs';\n"
                    "export const leftOnly = 1;\n"
                ),
                "src/right.mjs": (
                    "import { viaImportReexport } from './shared.mjs';\n"
                    "export { diamondShared } from './shared.mjs';\n"
                    "export { viaImportReexport };\n"
                    "export const rightOnly = 2;\n"
                ),
                "src/color.mjs": (
                    "export function scale(c, f) { return c * f; }\n"
                    "export const tint = 0xff;\n"
                ),
                "src/fx.mjs": (
                    "export function createFrame(w, h) { return w * h; }\n"
                    "export function scale(img, ratio) { return img; }\n"
                ),
            }
            # Original uses explicit named re-export from `./fx.mjs`, so `scale` from `./color.mjs` is unambiguous.
            _write_tree(orig, {
                **base_files,
                "src/index.mjs": (
                    "export * from './left.mjs';\n"
                    "export * from './right.mjs';\n"
                    "export * from './color.mjs';\n"
                    "export { createFrame } from './fx.mjs';\n"
                ),
            })

            # Case 1: Candidate replaces `export { createFrame } from './fx.mjs'` with `export * from './fx.mjs'`.
            # Both `./color.mjs` and `./fx.mjs` define distinct `scale` bindings -> Node drops `scale` as Ambiguous!
            # Meanwhile `diamondShared` & `viaImportReexport` come from the SAME `./shared.mjs` binding -> Node keeps both!
            _write_tree(cand, {
                **base_files,
                "src/index.mjs": (
                    "export * from './left.mjs';\n"
                    "export * from './right.mjs';\n"
                    "export * from './color.mjs';\n"
                    "export * from './fx.mjs';\n"
                ),
            })

            orig_rt = _node_runtime_exports(orig / "src/index.mjs")
            cand_rt_ambig = _node_runtime_exports(cand / "src/index.mjs")
            self.assertIn("scale", orig_rt)
            self.assertNotIn("scale", cand_rt_ambig)
            self.assertIn("diamondShared", cand_rt_ambig)
            self.assertIn("viaImportReexport", cand_rt_ambig)

            orig_static = set(differential_adapters._parse_js_surface(orig / "src/index.mjs", root=orig))
            cand_static_ambig = set(differential_adapters._parse_js_surface(cand / "src/index.mjs", root=cand))
            self.assertEqual(orig_static, orig_rt)
            self.assertEqual(cand_static_ambig, cand_rt_ambig)

            files = sorted(k for k in base_files if k.endswith(".mjs")) + ["src/index.mjs"]
            plan = {
                "capabilities": [{"id": "core", "files": files}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": files},
            }
            diff_ambig = adapter.scan_surface_diff(orig, cand, plan)
            missing_quals = {it["qualified"] for it in diff_ambig["missing_public_symbols"]}
            self.assertEqual(missing_quals, {"src/index.mjs:scale"})

            # Transitive barrel & direct named re-export of ambiguous star export:
            # (a) `only_index.mjs` (`export * from './index.mjs'`) omits `scale` in both Node and static scanner;
            # (b) `reexp_ambig.mjs` (`export { scale } from './index.mjs'`) fails ESM link with SyntaxError and is omitted statically;
            # (c) `top.mjs` (`export * from './index.mjs'; export * from './color.mjs'`) provides `scale` from `./color.mjs` in Node and statically.
            (cand / "src/only_index.mjs").write_text("export * from './index.mjs';\n", encoding="utf-8")
            self.assertEqual(
                set(differential_adapters._parse_js_surface(cand / "src/only_index.mjs", root=cand)),
                _node_runtime_exports(cand / "src/only_index.mjs"),
            )
            self.assertNotIn("scale", differential_adapters._parse_js_surface(cand / "src/only_index.mjs", root=cand))

            (cand / "src/reexp_ambig.mjs").write_text("export { scale } from './index.mjs';\n", encoding="utf-8")
            proc_reexp = subprocess.run(
                [
                    node_bin,
                    "--input-type=module",
                    "-e",
                    f"await import({json.dumps((cand / 'src/reexp_ambig.mjs').resolve().as_uri())});",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc_reexp.returncode, 0)
            self.assertIn("SyntaxError", proc_reexp.stderr)
            self.assertNotIn("scale", differential_adapters._parse_js_surface(cand / "src/reexp_ambig.mjs", root=cand))

            # (c) `top.mjs` (`export * from './index.mjs'; export * from './color.mjs'`) and `top_third.mjs`
            #     (`export * from './index.mjs'; export * from './third.mjs'`) propagate `index.mjs` ambiguity per
            #     ECMAScript §16.2.1.6.3 `ResolveExport` step 10.d (throwing `SyntaxError` on `import { scale }` in Node!).
            (cand / "src/third.mjs").write_text("export function scale(z) { return z; }\n", encoding="utf-8")
            (cand / "src/top.mjs").write_text(
                "export * from './index.mjs';\nexport * from './color.mjs';\n",
                encoding="utf-8",
            )
            (cand / "src/top_third.mjs").write_text(
                "export * from './index.mjs';\nexport * from './third.mjs';\n",
                encoding="utf-8",
            )
            for top_f in ("top.mjs", "top_third.mjs"):
                consumer_f = cand / "src" / f"use_{top_f}"
                consumer_f.write_text(f"import {{ scale }} from './{top_f}';\nconsole.log(scale);\n", encoding="utf-8")
                proc_top = subprocess.run([node_bin, str(consumer_f)], capture_output=True, text=True)
                self.assertNotEqual(proc_top.returncode, 0)
                self.assertIn("SyntaxError", proc_top.stderr)
                self.assertNotIn("scale", differential_adapters._parse_js_surface(cand / "src" / top_f, root=cand))

            # Case 3: Adding an explicit `export { scale } from './color.mjs'` in `cand/src/index.mjs` resolves the
            # ambiguity in both real Node ESM and our static surface scanner!
            (cand / "src/index.mjs").write_text(
                "export * from './left.mjs';\n"
                "export * from './right.mjs';\n"
                "export * from './color.mjs';\n"
                "export * from './fx.mjs';\n"
                "export { scale } from './color.mjs';\n",
                encoding="utf-8",
            )
            cand_rt_resolved = _node_runtime_exports(cand / "src/index.mjs")
            cand_static_resolved = set(differential_adapters._parse_js_surface(cand / "src/index.mjs", root=cand))
            self.assertIn("scale", cand_rt_resolved)
            self.assertEqual(cand_static_resolved, cand_rt_resolved)

            diff_resolved = adapter.scan_surface_diff(orig, cand, plan)
            self.assertEqual(diff_resolved["missing_public_symbols"], [])

    def test_node_surface_and_entrypoints_enforce_containment_symlinks_size_and_bom(self):
        from unittest.mock import patch
        from nanolize import es_contract, public_entrypoints

        adapter = differential_adapters.get_adapter("node")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            cand = base / "cand"
            outside = base / "outside"
            outside.mkdir()
            (outside / "pkg.json").write_text(
                '{"name": "outside-pkg", "type": "module", "exports": "./src/leaked.mjs"}\n',
                encoding="utf-8",
            )
            (outside / "outside_mod.mjs").write_text("export const leakedValue = 1;\n", encoding="utf-8")
            (outside / "outside_types.ts").write_text(
                "export type OutsideType = string;\nexport const leakedTsVal = 2;\n",
                encoding="utf-8",
            )

            _write_tree(orig, {
                "src/real.mjs": "export const realSym = 10;\n",
                "src/bom.mjs": "\ufeffexport function bomFn(a, b) { return a + b; }\n",
                "src/index.ts": (
                    "export * from './real.mjs';\n"
                    "export * from './bom.mjs';\n"
                    "export * from '../../outside/outside_mod.mjs';\n"
                    "export * from './linked_dir/outside_mod.mjs';\n"
                    "export * from './file_sym.mjs';\n"
                    "export * from './intra_sym.mjs';\n"
                    "export { OutsideType } from '../../outside/outside_types.ts';\n"
                ),
                "src/hidden.mjs": "export const intraSecret = 99;\n",
            })
            # Symlinked package.json must be rejected; UTF-8 BOM package.json must be honored.
            (orig / "package.json").symlink_to(outside / "pkg.json")
            ep_sym_pkg = public_entrypoints.resolve_public_entrypoints(
                orig,
                {"inventory": ["src/index.ts", "src/real.mjs", "src/bom.mjs"]},
                "node",
            )
            self.assertFalse(ep_sym_pkg["has_exports_field"])
            self.assertEqual(ep_sym_pkg["package_name"], "")

            (orig / "package.json").unlink()
            (orig / "package.json").write_bytes(
                b'\xef\xbb\xbf{"name": "contained-pkg", "type": "module", "exports": "./src/index.ts"}\n'
            )
            ep_bom_pkg = public_entrypoints.resolve_public_entrypoints(
                orig,
                {"inventory": ["src/index.ts", "src/real.mjs", "src/bom.mjs"]},
                "node",
            )
            self.assertTrue(ep_bom_pkg["has_exports_field"])
            self.assertEqual(ep_bom_pkg["package_name"], "contained-pkg")
            self.assertEqual(ep_bom_pkg["allowed_entrypoints"], {"src/index.ts"})

            # Add symlinks inside orig/src: directory symlink, external file symlink, and intra-repo file symlink.
            (orig / "src" / "linked_dir").symlink_to(outside, target_is_directory=True)
            (orig / "src" / "file_sym.mjs").symlink_to(outside / "outside_mod.mjs")
            (orig / "src" / "intra_sym.mjs").symlink_to(orig / "src" / "hidden.mjs")

            surf = differential_adapters._parse_js_surface(orig / "src/index.ts", root=orig)
            self.assertIn("realSym", surf)
            self.assertIn("bomFn", surf)
            self.assertNotIn("leakedValue", surf)
            self.assertNotIn("intraSecret", surf)
            self.assertEqual(differential_adapters._parse_js_surface(orig / "src/file_sym.mjs", root=orig), {})
            self.assertEqual(differential_adapters._parse_js_surface(orig / "src/intra_sym.mjs", root=orig), {})

            # Candidate replacing an entrypoint with a symlink must be treated as missing, never read.
            _write_tree(cand, {
                "package.json": '{"name": "contained-pkg", "type": "module", "exports": "./src/index.ts"}\n',
                "src/real.mjs": "export const realSym = 10;\n",
                "src/bom.mjs": "export function bomFn(a, b) { return a + b; }\n",
            })
            (cand / "src" / "index.ts").symlink_to(outside / "outside_mod.mjs")
            plan = {
                "capabilities": [{"id": "core", "files": ["src/index.ts", "src/real.mjs", "src/bom.mjs"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["src/index.ts", "src/real.mjs", "src/bom.mjs"]},
            }
            diff_sym_cand = adapter.scan_surface_diff(orig, cand, plan)
            self.assertEqual([m["relpath"] for m in diff_sym_cand["missing_public_modules"]], ["src/index.ts"])

            # Size cap honors es_contract.MAX_SOURCE_BYTES dynamically.
            with patch.object(es_contract, "MAX_SOURCE_BYTES", 12):
                self.assertEqual(differential_adapters._parse_js_surface(orig / "src/real.mjs", root=orig), {})

    def test_js_cyclic_diamond_star_exports_deep_destructuring_and_missing_reexports(self):
        import time

        adapter = differential_adapters.get_adapter("node")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)

            # 1) 28-level cyclic `export *` diamond graph must resolve in linear worklist steps (< 1.5s, not 2^28).
            diamond = base / "diamond"
            diamond.mkdir()
            levels = 28
            (diamond / "root.mjs").write_text(
                'export * from "./lvl_0_a.mjs";\nexport * from "./lvl_0_b.mjs";\n',
                encoding="utf-8",
            )
            for lv in range(levels):
                for side in ("a", "b"):
                    if lv + 1 < levels:
                        body = f'export * from "./lvl_{lv + 1}_a.mjs";\nexport * from "./lvl_{lv + 1}_b.mjs";\n'
                    else:
                        extra = "export const leafVal = 42;\n" if side == "a" else ""
                        body = f'{extra}export * from "./root.mjs";\n'
                    (diamond / f"lvl_{lv}_{side}.mjs").write_text(body, encoding="utf-8")

            (diamond / "package.json").write_text(
                '{"name": "diamond-pkg", "type": "module", "exports": "./root.mjs"}\n',
                encoding="utf-8",
            )
            t0 = time.monotonic()
            surf_d = differential_adapters._parse_js_surface(diamond / "root.mjs", root=diamond)
            from nanolize import public_entrypoints
            ep_d = public_entrypoints.resolve_public_entrypoints(
                diamond,
                {"capabilities": [{"id": "core", "files": ["root.mjs"]}], "selection": {"kept": ["core"]}},
                "node",
            )
            sdiff_d = adapter.scan_surface_diff(
                diamond,
                diamond,
                {"capabilities": [{"id": "core", "files": ["root.mjs"]}], "selection": {"kept": ["core"]}},
            )
            elapsed = time.monotonic() - t0
            self.assertIn("leafVal", surf_d)
            self.assertIn("root.mjs", ep_d["allowed_entrypoints"])
            self.assertEqual(sdiff_d["missing_public_symbols"], [])
            self.assertLess(elapsed, 3.0)

            # 2) 1,200-level nested destructuring export must extract binding iteratively without RecursionError.
            deep = base / "deep"
            deep.mkdir()
            depth = 1200
            nested_pat = ("[" * depth) + "deepBound" + ("]" * depth)
            (deep / "nested.mjs").write_text(f"export const {nested_pat} = x;\n", encoding="utf-8")
            surf_deep = differential_adapters._parse_js_surface(deep / "nested.mjs", root=deep)
            self.assertIn("deepBound", surf_deep)

            # 3) Named re-export `export { f } from './impl.mjs'` whose in-repo target dropped `f` is flagged missing,
            #    AND changing `export function g(){}` / `export class C{}` to `export default function g(){}` /
            #    `export default class C{}` removes the named exports from both `impl.mjs` and `export *` barrels.
            orig = base / "orig_re"
            cand = base / "cand_re"
            _write_tree(orig, {
                "src/index.mjs": 'export { f, keep } from "./impl.mjs";\nexport * from "./defs.mjs";\n',
                "src/impl.mjs": "export function f(x) { return x + 1; }\nexport const keep = 1;\n",
                "src/defs.mjs": "export function g(y) { return y; }\nexport class C {}\n",
            })
            _write_tree(cand, {
                "src/index.mjs": 'export { f, keep } from "./impl.mjs";\nexport * from "./defs.mjs";\n',
                "src/impl.mjs": "export const keep = 1;\n",
                "src/defs.mjs": "export default function g(y) { return y; }\nexport default class C {}\n",
            })
            plan = {
                "capabilities": [{"id": "core", "files": ["src/index.mjs", "src/impl.mjs", "src/defs.mjs"]}],
                "selection": {
                    "kept": ["core"],
                    "removed": [],
                    "retained_files": ["src/index.mjs", "src/impl.mjs", "src/defs.mjs"],
                },
            }
            sdiff = adapter.scan_surface_diff(orig, cand, plan)
            missing_q = {item["qualified"] for item in sdiff["missing_public_symbols"]}
            self.assertIn("src/index.mjs:f", missing_q)
            self.assertIn("src/impl.mjs:f", missing_q)
            self.assertIn("src/index.mjs:g", missing_q)
            self.assertIn("src/index.mjs:C", missing_q)
            self.assertIn("src/defs.mjs:g", missing_q)
            self.assertIn("src/defs.mjs:C", missing_q)

            # 4) Round-4 JS/TS & runtime checks:
            #    (a) `export * as api from './sub.mjs'` and `import * as ns from './sub.mjs'; export { ns }`
            #        drop `api`/`ns` when `./sub.mjs` is deleted;
            ns_orig, ns_cand = base / "ns_orig", base / "ns_cand"
            _write_tree(ns_orig, {
                "src/index.mjs": 'export * as api from "./sub.mjs";\nimport * as ns from "./sub.mjs";\nexport { ns };\n',
                "src/sub.mjs": "export const v = 1;\n",
            })
            _write_tree(ns_cand, {
                "src/index.mjs": 'export * as api from "./sub.mjs";\nimport * as ns from "./sub.mjs";\nexport { ns };\n',
            })
            ns_diff = adapter.scan_surface_diff(
                ns_orig,
                ns_cand,
                {"capabilities": [{"id": "core", "files": ["src/index.mjs"]}], "selection": {"kept": ["core"]}},
            )
            ns_missing = {it["qualified"] for it in ns_diff["missing_public_symbols"]}
            self.assertIn("src/index.mjs:api", ns_missing)
            self.assertIn("src/index.mjs:ns", ns_missing)

            #    (b) `export { x as default }` and `export const x = 1` share canonical binding identity `(def.mjs, "x")`;
            def_dir = base / "def_alias"
            _write_tree(def_dir, {
                "def.mjs": "export const x = 1;\nexport { x as default };\n",
                "left.mjs": 'export { default as x } from "./def.mjs";\n',
                "right.mjs": 'export { x } from "./def.mjs";\n',
                "barrel.mjs": 'export * from "./left.mjs";\nexport * from "./right.mjs";\n',
            })
            self.assertIn("x", differential_adapters._parse_js_surface(def_dir / "barrel.mjs", root=def_dir))

            #    (c) Inline `/usr/bin/env PATH=/missing node --test`, empty `PATH=""`, and missing Node clearance guard;
            self.assertEqual(
                differential_adapters._resolve_authorized_executable(
                    {"manifest": {"checks": [{"name": "c", "argv": ["/usr/bin/env", "PATH=/no_such_dir", "node", "--test"]}]}},
                    ("node",),
                ),
                (None, {}),
            )
            self.assertEqual(
                differential_adapters._resolve_authorized_executable(
                    {"manifest": {"checks": [{"name": "c", "argv": ["node", "--test"], "env": {"PATH": ""}}]}},
                    ("node",),
                ),
                (None, {}),
            )
            rnd_no_node = differential.run_differential_round(
                base / "job_no_node",
                ns_orig,
                ns_orig,
                plan={
                    "files": ["src/index.mjs"],
                    "capabilities": [{"id": "core", "files": ["src/index.mjs"]}],
                    "selection": {"kept": ["core"]},
                    "manifest": {"checks": [{"name": "c", "argv": ["/no_such_dir/node", "--test"]}]},
                },
                policy={"differential_testing": {"enabled": True, "language": "node", "max_rounds": 1}},
                challenger_fn=lambda _pr, _pl, _sc: {"counterexamples": [], "probed_clean_symbols": [], "summary": "ok"},
            )
            self.assertEqual(rnd_no_node["tool_statuses"]["whitebox_audit"], "unavailable")
            self.assertFalse(differential.is_differential_cleared(rnd_no_node))

            #    (d) Relative symlink climbing above tree root (`../../orig/lib.rs`) is excluded from `_make_copy`.
            import os
            esc_src = base / "esc_src"
            (esc_src / "sub").mkdir(parents=True)
            (esc_src / "real.rs").write_text("pub fn a() {}\n", encoding="utf-8")
            (esc_src / "sub" / "climb.rs").symlink_to("../../esc_src/real.rs")
            holder_e, copy_e = differential._make_copy(esc_src, base)
            try:
                self.assertFalse(os.path.lexists(copy_e / "sub" / "climb.rs"))
            finally:
                shutil.rmtree(holder_e, ignore_errors=True)

            #    (e) `export default x` (synthetic `*default*` binding) vs `export { x as default }` star ambiguity,
            #        and `export { _f as f } from "./impl.mjs"` preserving public re-exported binding `f`.
            def_expr_dir = base / "def_expr_ambig"
            _write_tree(def_expr_dir, {
                "def.mjs": "export const x = 1;\nexport default x;\n",
                "left.mjs": 'export { default as x } from "./def.mjs";\n',
                "right.mjs": 'export { x } from "./def.mjs";\n',
                "barrel.mjs": 'export * from "./left.mjs";\nexport * from "./right.mjs";\n',
            })
            self.assertNotIn("x", differential_adapters._parse_js_surface(def_expr_dir / "barrel.mjs", root=def_expr_dir))
            fset_expr = {"def.mjs", "left.mjs", "right.mjs", "barrel.mjs"}
            expr_files = public_entrypoints.es_contract._Files(def_expr_dir, fset_expr, fset_expr)
            self.assertIsNone(
                public_entrypoints._resolve_binding_identity(expr_files, "barrel.mjs", "x")
            )
            alias_files = public_entrypoints.es_contract._Files(def_dir, fset_expr, fset_expr)
            self.assertIsNotNone(
                public_entrypoints._resolve_binding_identity(alias_files, "barrel.mjs", "x")
            )

            us_orig, us_cand = base / "us_orig", base / "us_cand"
            _write_tree(us_orig, {
                "package.json": '{"name": "us", "type": "module", "exports": "./src/index.mjs"}\n',
                "src/impl.mjs": "export function _f(a, b) { return a + b; }\n",
                "src/index.mjs": 'export { _f as f } from "./impl.mjs";\n',
            })
            _write_tree(us_cand, {
                "package.json": '{"name": "us", "type": "module", "exports": "./src/index.mjs"}\n',
                "src/impl.mjs": "export const other = 1;\n",
                "src/index.mjs": "export const other = 1;\n",
            })
            self.assertEqual(
                differential_adapters._parse_js_surface(us_orig / "src/index.mjs", root=us_orig).get("f", {}).get("max_params"),
                2,
            )
            us_diff = adapter.scan_surface_diff(
                us_orig,
                us_cand,
                {"capabilities": [{"id": "core", "files": ["src/index.mjs", "src/impl.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("src/index.mjs:f", {it["qualified"] for it in us_diff["missing_public_symbols"]})

            #    (f) `env -S "echo node --test"` and unrelated `python3 --version` never authorize `node`,
            #        `env -i` / `env -u` restrict effective `env_allowlist`, and external `export *` memoization
            #        is order-independent without fabricating `default` exports.
            self.assertEqual(
                differential_adapters._resolve_authorized_executable(
                    {"manifest": {"checks": [{"name": "c", "argv": ["/usr/bin/env", "-S", "echo node --test"]}]}},
                    ("node",),
                ),
                (None, {}),
            )
            self.assertIsNone(
                adapter.target_runtime_hint(
                    {"manifest": {"checks": [{"name": "py", "argv": ["python3", "--version"]}]}},
                    {},
                )
            )
            fake_nb_dir = base / "fake_nb"
            fake_nb_dir.mkdir()
            fake_nb = fake_nb_dir / "node"
            fake_nb.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_nb.chmod(0o755)
            _, _, allow_ign = differential_adapters._resolve_authorized_executable_with_allowlist(
                {
                    "manifest": {
                        "checks": [
                            {
                                "name": "c",
                                "argv": ["/usr/bin/env", "-i", f"PATH={fake_nb_dir}", "node", "--test"],
                                "env_allowlist": ["TEST_SAMPLE", "PATH"],
                            }
                        ]
                    }
                },
                ("node",),
            )
            self.assertEqual(allow_ign, [])
            _, _, allow_unset = differential_adapters._resolve_authorized_executable_with_allowlist(
                {
                    "manifest": {
                        "checks": [
                            {
                                "name": "c",
                                "argv": ["/usr/bin/env", "-u", "TEST_SAMPLE", f"PATH={fake_nb_dir}", "node", "--test"],
                                "env_allowlist": ["TEST_SAMPLE", "PATH"],
                            }
                        ]
                    }
                },
                ("node",),
            )
            self.assertEqual(allow_unset, ["PATH"])

            ext_orig, ext_cand = base / "ext_orig", base / "ext_cand"
            _write_tree(ext_orig, {
                "a.mjs": 'export * from "node:path";\nexport { default } from "node:path";\n',
                "b.mjs": 'export { join, default as paths } from "./a.mjs";\n',
            })
            _write_tree(ext_cand, {
                "a.mjs": 'export * from "node:path";\n',
                "b.mjs": 'export { default as paths } from "./a.mjs";\n',
            })
            ext_diff = adapter.scan_surface_diff(
                ext_orig,
                ext_cand,
                {"capabilities": [{"id": "core", "files": ["a.mjs", "b.mjs"]}], "selection": {"kept": ["core"]}},
            )
            ext_missing = {it["qualified"] for it in ext_diff["missing_public_symbols"]}
            self.assertIn("b.mjs:join", ext_missing)
            self.assertIn("b.mjs:paths", ext_missing)

            #    (g) Pre-existing `.nanolize_diff_probe/probe.test.mjs` symlink to `../src/index.mjs` is excluded
            #        from `_make_copy`, `env -- FOO=1 node` resolves `node`, and default exports are tracked.
            sym_node_orig = base / "sym_node_orig"
            _write_tree(sym_node_orig, {"src/index.mjs": "export const intact = 123;\n"})
            (sym_node_orig / ".nanolize_diff_probe").mkdir()
            (sym_node_orig / ".nanolize_diff_probe" / "probe.test.mjs").symlink_to("../src/index.mjs")
            h_sn, c_sn = differential._make_copy(sym_node_orig, base)
            try:
                self.assertFalse(os.path.lexists(c_sn / ".nanolize_diff_probe"))
                self.assertEqual((sym_node_orig / "src" / "index.mjs").read_text(encoding="utf-8"), "export const intact = 123;\n")
            finally:
                shutil.rmtree(h_sn, ignore_errors=True)

            exe_dd, env_dd = differential_adapters._resolve_authorized_executable(
                {"manifest": {"checks": [{"name": "c", "argv": ["/usr/bin/env", "--", f"PATH={fake_nb_dir}", "FOO=1", "node", "--test"]}]}},
                ("node",),
            )
            self.assertEqual(exe_dd, str(fake_nb))
            self.assertEqual(env_dd.get("FOO"), "1")

            def_only_o, def_only_c = base / "def_only_o", base / "def_only_c"
            _write_tree(def_only_o, {
                "package.json": '{"name": "do", "type": "module", "exports": {".": "./a.mjs", "./b": "./b.mjs"}}\n',
                "a.mjs": "const f = () => 1;\nexport { f as default };\n",
                "b.mjs": "export default 42;\n",
            })
            _write_tree(def_only_c, {
                "package.json": '{"name": "do", "type": "module", "exports": {".": "./a.mjs", "./b": "./b.mjs"}}\n',
                "a.mjs": "const f = () => 1;\n",
            })
            do_diff = adapter.scan_surface_diff(
                def_only_o,
                def_only_c,
                {"capabilities": [{"id": "core", "files": ["a.mjs", "b.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("a.mjs:default", {it["qualified"] for it in do_diff["missing_public_symbols"]})
            self.assertIn("b.mjs", {it["module"] for it in do_diff["missing_public_modules"]})

            #    (h) `export * as api from "./shared.mjs"` never collides in binding identity with local `const api = 123; export { api as value }`,
            #        and replacing `export default 1` with `export default interface Foo {}` triggers `missing_public_symbols` (`default`).
            ns_id_dir = base / "ns_id_collision"
            _write_tree(ns_id_dir, {
                "package.json": '{"name": "ns-id", "type": "module", "exports": "./index.mjs"}\n',
                "shared.mjs": "export const s = 1;\n",
                "internal.mjs": 'export * as api from "./shared.mjs";\nconst api = 123;\nexport { api as value };\n',
                "index.mjs": 'export { api } from "./internal.mjs";\n',
            })
            ns_salv = public_entrypoints.validate_and_salvage_probe_imports(
                'import assert from "node:assert/strict";\nimport { value } from "./internal.mjs";\nassert.equal(value, 123);\n',
                language="node",
                original_root=ns_id_dir,
                plan={"capabilities": [{"id": "core", "files": ["index.mjs", "internal.mjs", "shared.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertFalse(ns_salv["ok"], ns_salv)
            ns_ok = public_entrypoints.validate_and_salvage_probe_imports(
                'import assert from "node:assert/strict";\nimport { api } from "./internal.mjs";\nassert.equal(api.s, 1);\n',
                language="node",
                original_root=ns_id_dir,
                plan={"capabilities": [{"id": "core", "files": ["index.mjs", "internal.mjs", "shared.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertTrue(ns_ok["ok"], ns_ok)
            self.assertIn("./index.mjs", ns_ok["test_code"])

            ts_def_o, ts_def_c = base / "ts_def_o", base / "ts_def_c"
            _write_tree(ts_def_o, {
                "package.json": '{"name": "tsd", "type": "module", "exports": "./index.ts"}\n',
                "index.ts": "export const keep = 1;\nexport default 1;\n",
            })
            _write_tree(ts_def_c, {
                "package.json": '{"name": "tsd", "type": "module", "exports": "./index.ts"}\n',
                "index.ts": "export const keep = 1;\nexport default interface Foo { x: number }\n",
            })
            ts_def_diff = adapter.scan_surface_diff(
                ts_def_o,
                ts_def_c,
                {"capabilities": [{"id": "core", "files": ["index.ts"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.ts:default", {it["qualified"] for it in ts_def_diff["missing_public_symbols"]})

            #    (i) ESM `export { default as run } from "./impl.cjs"` over CommonJS `module.exports = function run() {}`
            #        resolves `run` on the ESM public surface and detects its removal.
            cjs_def_o, cjs_def_c = base / "cjs_def_o", base / "cjs_def_c"
            _write_tree(cjs_def_o, {
                "package.json": '{"name": "cd", "type": "module", "exports": "./index.mjs"}\n',
                "impl.cjs": "module.exports = function run(x) { return x + 1; };\n",
                "index.mjs": 'export { default as run } from "./impl.cjs";\nexport const keep = 1;\n',
            })
            _write_tree(cjs_def_c, {
                "package.json": '{"name": "cd", "type": "module", "exports": "./index.mjs"}\n',
                "impl.cjs": "module.exports = function run(x) { return x + 1; };\n",
                "index.mjs": "export const keep = 1;\n",
            })
            cjs_def_diff = adapter.scan_surface_diff(
                cjs_def_o,
                cjs_def_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.cjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:run", {it["qualified"] for it in cjs_def_diff["missing_public_symbols"]})

            #    (j) Two modules importing the same namespace (`import * as ns from "./shared.mjs"; export { ns as api }`)
            #        bind distinct local namespace bindings `(mod, "ns")`, so a barrel star-exporting both treats `api` as ambiguous.
            ns_amb_dir = base / "ns_local_ambig"
            _write_tree(ns_amb_dir, {
                "shared.mjs": "export const s = 1;\n",
                "left.mjs": 'import * as ns from "./shared.mjs";\nexport { ns as api };\n',
                "right.mjs": 'import * as ns from "./shared.mjs";\nexport { ns as api };\n',
                "barrel.mjs": 'export * from "./left.mjs";\nexport * from "./right.mjs";\n',
            })
            self.assertNotIn("api", differential_adapters._parse_js_surface(ns_amb_dir / "barrel.mjs", root=ns_amb_dir))
            fset_ns_amb = {"shared.mjs", "left.mjs", "right.mjs", "barrel.mjs"}
            ns_amb_files = public_entrypoints.es_contract._Files(ns_amb_dir, fset_ns_amb, fset_ns_amb)
            self.assertIsNone(public_entrypoints._resolve_binding_identity(ns_amb_files, "barrel.mjs", "api"))

            #    (k) `env_allowlist=[]` never resolves `node` from host `os.environ["PATH"]`
            #        (even on systems with `/usr/bin/node` in `os.defpath`),
            #        and `export const x = 1;` inside a multiline JS template literal never creates a phantom export.
            empty_defpath = base / "empty_defpath"
            empty_defpath.mkdir(exist_ok=True)
            old_path_env = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{fake_nb_dir}{os.pathsep}{old_path_env}"
            try:
                res_unpatched, _ = differential_adapters._resolve_authorized_executable(
                    {"manifest": {"checks": [{"name": "c", "argv": ["node", "--test"], "env_allowlist": []}]}},
                    ("node",),
                )
                self.assertNotEqual(res_unpatched, str(fake_nb_dir / "node"))
                with unittest.mock.patch.object(os, "defpath", str(empty_defpath)):
                    self.assertEqual(
                        differential_adapters._resolve_authorized_executable(
                            {"manifest": {"checks": [{"name": "c", "argv": ["node", "--test"], "env_allowlist": []}]}},
                            ("node",),
                        ),
                        (None, {}),
                    )
            finally:
                os.environ["PATH"] = old_path_env

            tmpl_o, tmpl_c = base / "tmpl_o", base / "tmpl_c"
            _write_tree(tmpl_o, {
                "lib.mjs": "export const x = 1;\nexport const doc = `\nexport const x = 1;\n`;\n",
                "index.mjs": 'export * from "./lib.mjs";\n',
            })
            _write_tree(tmpl_c, {
                "lib.mjs": "export const doc = `\nexport const x = 1;\n`;\n",
                "index.mjs": 'export * from "./lib.mjs";\n',
            })
            tmpl_diff = adapter.scan_surface_diff(
                tmpl_o,
                tmpl_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "lib.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:x", {it["qualified"] for it in tmpl_diff["missing_public_symbols"]})

            #    (l) Nested destructuring default `export const [{x} = fallback] = []` never registers `fallback`
            #        as an exported binding, and Go/Rust/C++ `run_counterexample` never raise `NameError`.
            destr_o, destr_c = base / "destr_o", base / "destr_c"
            _write_tree(destr_o, {
                "index.mjs": "const fallback = { x: 1 };\nexport { fallback };\nexport const [{ x } = fallback] = [];\n",
            })
            _write_tree(destr_c, {
                "index.mjs": "const fallback = { x: 1 };\nexport const [{ x } = fallback] = [];\n",
            })
            destr_diff = adapter.scan_surface_diff(
                destr_o,
                destr_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:fallback", {it["qualified"] for it in destr_diff["missing_public_symbols"]})

            #    (m) Round-13 checks:
            #        - JS `$` identifier exports (`$api`, `$$`) resolve identically through `export { $api } from` and `export * from`;
            #        - `effort_runner` rejects `{tmpdir}/../../shared-cache` traversal without creating directories outside `run_dir`.
            dollar_o, dollar_c = base / "dollar_o", base / "dollar_c"
            _write_tree(dollar_o, {
                "a.mjs": "export const $api = 1;\nexport function $$run(x) { return x; }\n",
                "index.mjs": 'export * from "./a.mjs";\n',
            })
            _write_tree(dollar_c, {
                "a.mjs": "export const $api = 1;\nexport function $$run(x) { return x; }\n",
                "index.mjs": 'export { $api } from "./a.mjs";\n',
            })
            self.assertIn("$api", differential_adapters._parse_js_surface(dollar_c / "index.mjs", root=dollar_c))
            dollar_diff = adapter.scan_surface_diff(
                dollar_o,
                dollar_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "a.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertEqual({it["qualified"] for it in dollar_diff["missing_public_symbols"]}, {"index.mjs:$$run"})

            from nanolize import effort_runner
            er_root = base / "er_escape"
            er_ws = er_root / "ws"
            er_ws.mkdir(parents=True)
            er_run = er_root / "runs" / "r1"
            escaped_target = er_root / "runs" / "shared-cache"
            er_cfg = effort_runner.normalize_runner_config({
                "runner_argv": ["codex", "exec", "--sandbox", "workspace-write", "-C", "{worktree}", "-o", "{result_path}"],
                "run_timeout": 5,
                "max_output_bytes": 4096,
                "synthetic": False,
                "extra_env": {"XDG_CACHE_HOME": "{tmpdir}/../../shared-cache"},
            })
            with self.assertRaises(ValueError):
                effort_runner.run_agent("solver", er_ws, "prompt", {"type": "object"}, er_run, config=er_cfg, private=[])
            self.assertFalse(escaped_target.exists())

            #    (n) Round-14 JS checks:
            #        - deleting `./b.mjs` in `export * from "./a.mjs"; export { a } from "./b.mjs"` never resurrects `a` via `export *`;
            #        - string-literal `ModuleExportName` (`export { fn as "foo-bar" }` / `export { "foo-bar" as api } from "./a.mjs"`) resolves and diffs cleanly.
            resur_o, resur_c = base / "resur_o", base / "resur_c"
            _write_tree(resur_o, {
                "a.mjs": "export const a = 1;\nexport const keep = 2;\n",
                "b.mjs": "export const a = 99;\n",
                "index.mjs": 'export * from "./a.mjs";\nexport { a } from "./b.mjs";\n',
            })
            _write_tree(resur_c, {
                "a.mjs": "export const a = 1;\nexport const keep = 2;\n",
                "index.mjs": 'export * from "./a.mjs";\nexport { a } from "./b.mjs";\n',
            })
            resur_diff = adapter.scan_surface_diff(
                resur_o,
                resur_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "a.mjs", "b.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:a", {it["qualified"] for it in resur_diff["missing_public_symbols"]})

            str_exp_o, str_exp_c = base / "str_exp_o", base / "str_exp_c"
            _write_tree(str_exp_o, {
                "a.mjs": 'const fn = (x) => x + 1;\nexport { fn as "foo-bar" };\n',
                "index.mjs": 'export { "foo-bar" as api } from "./a.mjs";\nexport const keep = 1;\n',
            })
            _write_tree(str_exp_c, {
                "a.mjs": "export const keep = 1;\n",
                "index.mjs": "export const keep = 1;\n",
            })
            self.assertIn("api", differential_adapters._parse_js_surface(str_exp_o / "index.mjs", root=str_exp_o))
            str_exp_diff = adapter.scan_surface_diff(
                str_exp_o,
                str_exp_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "a.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:api", {it["qualified"] for it in str_exp_diff["missing_public_symbols"]})

            #    (o) Round-15 JS & runtime_guard checks:
            #        - ESM query/fragment specifiers (`export { f } from "./impl.mjs?v=1#tag"`) resolve to `impl.mjs`;
            #        - `_resolve_authorized_executable` honors `runtime_guard.inherited()` rather than raw host `os.environ["PATH"]`.
            qf_o, qf_c = base / "qf_o", base / "qf_c"
            _write_tree(qf_o, {
                "impl.mjs": "export function f(x) { return x; }\n",
                "index.mjs": 'export { f } from "./impl.mjs?v=1#tag";\nexport const keep = 1;\n',
            })
            _write_tree(qf_c, {
                "impl.mjs": "export function f(x) { return x; }\n",
                "index.mjs": "export const keep = 1;\n",
            })
            self.assertIn("f", differential_adapters._parse_js_surface(qf_o / "index.mjs", root=qf_o))
            qf_diff = adapter.scan_surface_diff(
                qf_o,
                qf_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:f", {it["qualified"] for it in qf_diff["missing_public_symbols"]})

            from nanolize import runtime_guard
            inh_empty = base / "inh_empty_path"
            inh_empty.mkdir(exist_ok=True)
            old_host_p = os.environ.get("PATH", "")
            os.environ["PATH"] = f"{fake_nb_dir}{os.pathsep}{old_host_p}"
            try:
                with unittest.mock.patch.object(runtime_guard, "inherited", return_value={"PATH": str(inh_empty)}):
                    self.assertEqual(
                        differential_adapters._resolve_authorized_executable(
                            {"manifest": {"checks": [{"name": "c", "argv": ["node", "--test"]}]}},
                            ("node",),
                        ),
                        (None, {}),
                    )
            finally:
                os.environ["PATH"] = old_host_p

            #    (p) Round-16 Node checks:
            #        - `resolve_node_runner_conditions` honors `env_allowlist=[]` and never spawns a subprocess;
            #        - distinct ESM URL fragments (`export * from "./impl.mjs#a"` + `export * from "./impl.mjs#b"`)
            #          make `impl.mjs`'s own export ambiguous while preserving transitive unfragmented `leaf.mjs` exports.
            from nanolize import public_entrypoints as _pe_r16

            fake_node_r16 = base / "r16_bin"
            fake_node_r16.mkdir(exist_ok=True)
            fake_node_exe = fake_node_r16 / "node"
            fake_node_exe.write_bytes(b"\x7fELF\x00node.js/v22.14.0\x00")
            fake_node_exe.chmod(0o755)
            old_p_r16 = os.environ.get("PATH", "")
            old_no_r16 = os.environ.get("NODE_OPTIONS")
            os.environ["PATH"] = f"{fake_node_r16}{os.pathsep}{old_p_r16}"
            os.environ["NODE_OPTIONS"] = "--conditions=custom-host"
            try:
                with unittest.mock.patch("subprocess.run", side_effect=AssertionError("unexpected subprocess.run")):
                    with unittest.mock.patch.object(runtime_guard, "inherited", return_value={"PATH": os.environ["PATH"], "NODE_OPTIONS": "--conditions=custom-host"}), \
                         unittest.mock.patch("os.defpath", str(inh_empty)):
                        cond_blocked = _pe_r16.resolve_node_runner_conditions(
                            {"manifest": {"checks": [{"name": "t", "argv": ["node", "--test"], "env_allowlist": []}]}}
                        )
                    self.assertFalse(cond_blocked["runner_confirmed"])
                    self.assertNotIn("custom-host", cond_blocked["extra_active"])
                    cond_abs = _pe_r16.resolve_node_runner_conditions(
                        {"manifest": {"checks": [{"name": "t", "argv": [str(fake_node_exe), "--test"], "env_allowlist": []}]}}
                    )
                    self.assertTrue(cond_abs["runner_confirmed"])
                    self.assertNotIn("custom-host", cond_abs["extra_active"])
                    self.assertIn("module-sync", cond_abs["extra_active"])
            finally:
                os.environ["PATH"] = old_p_r16
                if old_no_r16 is None:
                    os.environ.pop("NODE_OPTIONS", None)
                else:
                    os.environ["NODE_OPTIONS"] = old_no_r16

            frag_o, frag_c = base / "frag_o", base / "frag_c"
            _write_tree(frag_o, {
                "leaf.mjs": "export const shared = 7;\n",
                "impl.mjs": 'export function f(x) { return x; }\nexport * from "./leaf.mjs";\n',
                "index.mjs": 'export * from "./impl.mjs#a";\n',
            })
            _write_tree(frag_c, {
                "leaf.mjs": "export const shared = 7;\n",
                "impl.mjs": 'export function f(x) { return x; }\nexport * from "./leaf.mjs";\n',
                "index.mjs": 'export * from "./impl.mjs#a";\nexport * from "./impl.mjs#b";\n',
            })
            cand_frag_surf = differential_adapters._parse_js_surface(frag_c / "index.mjs", root=frag_c)
            self.assertNotIn("f", cand_frag_surf)
            self.assertIn("shared", cand_frag_surf)
            frag_diff = adapter.scan_surface_diff(
                frag_o,
                frag_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.mjs", "leaf.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:f", {it["qualified"] for it in frag_diff["missing_public_symbols"]})
            self.assertNotIn("index.mjs:shared", {it["qualified"] for it in frag_diff["missing_public_symbols"]})

            #    (q) Round-17 Node checks:
            #        - rewriting `export { f } from "./impl.mjs"` to extensionless `export { f } from "./impl"`
            #          in native JS ESM drops `f` and flags `index.mjs:f` as missing;
            #        - `env -S "node --conditions=development --test"` preserves `--conditions=development`.
            extless_o, extless_c = base / "extless_o", base / "extless_c"
            _write_tree(extless_o, {
                "impl.mjs": "export function f(x) { return x; }\nexport const keep = 1;\n",
                "index.mjs": 'export { f } from "./impl.mjs";\nexport const keep = 1;\n',
            })
            _write_tree(extless_c, {
                "impl.mjs": "export function f(x) { return x; }\nexport const keep = 1;\n",
                "index.mjs": 'export { f } from "./impl";\nexport const keep = 1;\n',
            })
            self.assertNotIn("f", differential_adapters._parse_js_surface(extless_c / "index.mjs", root=extless_c))
            extless_diff = adapter.scan_surface_diff(
                extless_o,
                extless_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:f", {it["qualified"] for it in extless_diff["missing_public_symbols"]})

            cond_env_s = _pe_r16.resolve_node_runner_conditions(
                {
                    "manifest": {
                        "checks": [
                            {
                                "name": "t",
                                "argv": ["/usr/bin/env", "-S", f"{fake_node_exe} --conditions=development --test"],
                                "env_allowlist": [],
                            }
                        ]
                    }
                }
            )
            self.assertTrue(cond_env_s["runner_confirmed"])
            self.assertIn("development", cond_env_s["extra_active"])
            self.assertEqual(cond_env_s["forward_flags"], ["--conditions=development"])

            #    (r) Round-18 Node checks:
            #        - unavailable Node executable does not leak its condition flags into a second available check;
            #        - WHATWG URL suffix canonicalization treats `./impl.mjs?a b` and `./impl.mjs?a%20b` as the same module;
            #        - `.mjs` importing `./impl.js` does NOT resolve to `impl.tsx` when `impl.js` is deleted.
            cond_two = _pe_r16.resolve_node_runner_conditions(
                {
                    "manifest": {
                        "checks": [
                            {"name": "missing", "argv": [str(base / "no_such_node"), "--conditions=development", "--test"]},
                            {"name": "avail", "argv": [str(fake_node_exe), "--conditions=production", "--test"], "env_allowlist": []},
                        ]
                    }
                }
            )
            self.assertTrue(cond_two["runner_confirmed"])
            self.assertIn("production", cond_two["extra_active"])
            self.assertNotIn("development", cond_two["extra_active"])
            self.assertEqual(cond_two["forward_flags"], ["--conditions=production"])

            sp_url = base / "sp_url"
            _write_tree(sp_url, {
                "impl.mjs": "export const val = 9;\n",
                "index.mjs": 'export * from "./impl.mjs?a b";\nexport * from "./impl.mjs?a%20b";\n',
            })
            self.assertIn("val", differential_adapters._parse_js_surface(sp_url / "index.mjs", root=sp_url))

            tsx_o, tsx_c = base / "tsx_o", base / "tsx_c"
            _write_tree(tsx_o, {
                "impl.js": "export function render() { return 1; }\n",
                "impl.tsx": "export function render() { return 1; }\n",
                "index.mjs": 'export { render } from "./impl.js";\nexport const keep = 1;\n',
            })
            _write_tree(tsx_c, {
                "impl.tsx": "export function render() { return 1; }\n",
                "index.mjs": 'export { render } from "./impl.js";\nexport const keep = 1;\n',
            })
            tsx_diff = adapter.scan_surface_diff(
                tsx_o,
                tsx_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.js", "impl.tsx"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:render", {it["qualified"] for it in tsx_diff["missing_public_symbols"]})

            #    (s) Round-19 Node & copy-containment checks:
            #        - `env EXAMPLE=1 -- node --test` does NOT authorize `node` (`--` after `NAME=VALUE` is COMMAND);
            #        - `export { x as "*" } from "./impl.mjs"` exposes only `"*"`, not wildcard `export *` symbols;
            #        - `_make_copy` rejects relative symlinks whose intermediate symlinks reduce depth before `..`.
            self.assertEqual(
                differential_adapters._resolve_authorized_executable(
                    {"manifest": {"checks": [{"name": "bad_env", "argv": ["/usr/bin/env", "EXAMPLE=1", "--", str(fake_node_exe), "--test"]}]}},
                    ("node",),
                ),
                (None, {}),
            )

            star_lit_o, star_lit_c = base / "star_lit_o", base / "star_lit_c"
            _write_tree(star_lit_o, {
                "impl.mjs": "export const x = 1;\nexport const y = 2;\n",
                "index.mjs": 'export * from "./impl.mjs";\n',
            })
            _write_tree(star_lit_c, {
                "impl.mjs": "export const x = 1;\nexport const y = 2;\n",
                "index.mjs": 'export { x as "*" } from "./impl.mjs";\n',
            })
            cand_star_lit_surf = differential_adapters._parse_js_surface(star_lit_c / "index.mjs", root=star_lit_c)
            self.assertEqual(set(cand_star_lit_surf), {"*"})
            star_lit_diff = adapter.scan_surface_diff(
                star_lit_o,
                star_lit_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertEqual(
                {it["qualified"] for it in star_lit_diff["missing_public_symbols"]},
                {"index.mjs:x", "index.mjs:y"},
            )

            sym_repo = base / "sym_repo"
            (sym_repo / "d" / "e" / "f" / "g").mkdir(parents=True)
            (sym_repo / "z").mkdir()
            (sym_repo / "value").write_text("host-secret\n", encoding="utf-8")
            os.symlink("../../../../z", sym_repo / "d" / "e" / "f" / "g" / "h")
            rel_back_to_value = "/".join([".."] * (len(sym_repo.resolve().parts))) + str(sym_repo.resolve() / "value")
            os.symlink(f"d/e/f/g/h/{rel_back_to_value}", sym_repo / "alias")
            holder_sym, copy_sym = differential._make_copy(sym_repo, base, copy_files=True)
            try:
                self.assertFalse(os.path.lexists(copy_sym / "alias"))
                self.assertTrue(os.path.lexists(copy_sym / "d" / "e" / "f" / "g" / "h"))
            finally:
                shutil.rmtree(holder_sym, ignore_errors=True)

            #    (t) Round-20 Node checks:
            #        - query-qualified ESM imports (`import { x } from "./a.mjs?v=2"; export { x }`) collide
            #          ambiguously with `export * from "./a.mjs"` on a barrel and block probe-import salvage;
            #        - nested template literals containing `export function hi(){}` under `lang="js"` are masked;
            #        - explicitly authorized `nodejs` executable is accepted by `target_runtime_hint`,
            #          `run_counterexample`, and `run_batch`.
            q_amb_repo = base / "q_amb_repo"
            _write_tree(q_amb_repo, {
                "package.json": '{"name": "q-amb", "type": "module", "exports": "./barrel.mjs"}\n',
                "a.mjs": "export const x = 1;\nexport const y = 2;\n",
                "shim.mjs": 'import { x } from "./a.mjs?v=2";\nexport { x };\n',
                "barrel.mjs": 'export * from "./a.mjs";\nexport * from "./shim.mjs";\n',
            })
            q_amb_plan = {
                "inventory": ["a.mjs", "shim.mjs", "barrel.mjs", "package.json"],
                "manifest": {"checks": [{"name": "t", "argv": [str(fake_node_exe), "--test"], "env_allowlist": []}]},
            }
            q_amb_ep = public_entrypoints.resolve_public_entrypoints(q_amb_repo, q_amb_plan, "node")
            self.assertNotIn(("a.mjs", "x"), q_amb_ep["identity_reexport_map"])
            self.assertIn(("a.mjs", "y"), q_amb_ep["identity_reexport_map"])
            q_salv = public_entrypoints.validate_and_salvage_probe_imports(
                'import { x } from "./a.mjs";\n',
                language="node",
                original_root=q_amb_repo,
                plan=q_amb_plan,
                entrypoint_info=q_amb_ep,
            )
            self.assertFalse(q_salv["ok"])

            tmpl_o, tmpl_c = base / "tmpl_o", base / "tmpl_c"
            _write_tree(tmpl_o, {
                "index.mjs": (
                    "const s = `outer ${`export function hi(){}`} end`;\n"
                    "export function hi() { return s; }\n"
                ),
            })
            _write_tree(tmpl_c, {
                "index.mjs": "const s = `outer ${`export function hi(){}`} end`;\nexport const keep = s;\n",
            })
            tmpl_diff = adapter.scan_surface_diff(
                tmpl_o,
                tmpl_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:hi", {it["qualified"] for it in tmpl_diff["missing_public_symbols"]})

            nodejs_dir = base / "nodejs_bin_dir"
            nodejs_dir.mkdir()
            fake_nodejs_exe = nodejs_dir / "nodejs"
            fake_nodejs_exe.write_bytes(b"#!/bin/sh\n# v22.14.0\nexit 0\n")
            fake_nodejs_exe.chmod(0o755)
            nodejs_plan = {
                "manifest": {"checks": [{"name": "t", "argv": [str(fake_nodejs_exe), "--test"], "env_allowlist": []}]}
            }
            self.assertEqual(adapter.target_runtime_hint(nodejs_plan, {}), str(fake_nodejs_exe))
            with unittest.mock.patch.object(
                differential_adapters,
                "_prepare_node_ts_exec_flags",
                return_value=[],
            ), unittest.mock.patch.object(
                differential_adapters,
                "_run_in_diff_sandbox",
                return_value={"exit_code": 0, "stdout": "TAP version 13\n1..1\nok 1 - demo\n", "stderr": ""},
            ):
                njs_ce = adapter.run_counterexample(
                    tmpl_o,
                    'import test from "node:test";\ntest("demo", () => {});\n',
                    plan=nodejs_plan,
                    policy={},
                    scratch_dir=base,
                    ref_mode="off",
                )
            self.assertFalse(njs_ce.get("no_template", False))
            self.assertEqual(njs_ce["passed"], 1)

            #    (u) Round-21 Node checks:
            #        - symlinked `impl.js` in candidate never falls through to `impl.ts` to conceal a missing export;
            #        - real file `impl.mjs#v2.mjs` (`./impl.mjs%23v2.mjs`) and fragment-qualified `./impl.mjs#v2.mjs`
            #          keep distinct module identities and collide ambiguously on a barrel.
            sym_fall_o, sym_fall_c = base / "sym_fall_o", base / "sym_fall_c"
            _write_tree(sym_fall_o, {
                "impl.js": "export const foo = 1;\nexport const keep = 2;\n",
                "impl.ts": "export const foo = 1;\nexport const keep = 2;\n",
                "index.mjs": 'export * from "./impl.js";\n',
            })
            _write_tree(sym_fall_c, {
                "empty.js": "export const keep = 2;\n",
                "impl.ts": "export const foo = 1;\nexport const keep = 2;\n",
                "index.mjs": 'export * from "./impl.js";\n',
            })
            os.symlink("empty.js", sym_fall_c / "impl.js")
            sym_fall_diff = adapter.scan_surface_diff(
                sym_fall_o,
                sym_fall_c,
                {"capabilities": [{"id": "core", "files": ["index.mjs", "impl.js", "impl.ts"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("index.mjs:foo", {it["qualified"] for it in sym_fall_diff["missing_public_symbols"]})

            hash_fn_repo = base / "hash_fn_repo"
            _write_tree(hash_fn_repo, {
                "package.json": '{"name": "hash-fn", "type": "module", "exports": "./barrel.mjs"}\n',
                "impl.mjs": "export const x = 1;\n",
                "impl.mjs#v2.mjs": "export const x = 2;\n",
                "barrel.mjs": 'export * from "./impl.mjs#v2.mjs";\nexport * from "./impl.mjs%23v2.mjs";\n',
            })
            self.assertNotIn("x", differential_adapters._parse_js_surface(hash_fn_repo / "barrel.mjs", root=hash_fn_repo))
            hash_fn_plan = {
                "inventory": ["impl.mjs", "impl.mjs#v2.mjs", "barrel.mjs", "package.json"],
                "manifest": {"checks": [{"name": "t", "argv": [str(fake_node_exe), "--test"], "env_allowlist": []}]},
            }
            hash_fn_ep = public_entrypoints.resolve_public_entrypoints(hash_fn_repo, hash_fn_plan, "node")
            self.assertNotIn(("impl.mjs", "x"), hash_fn_ep["identity_reexport_map"])
            self.assertNotIn(("impl.mjs#v2.mjs", "x"), hash_fn_ep["identity_reexport_map"])
            self.assertEqual(hash_fn_ep["es_entries"], [])

            #    (v) Round-22 Node checks:
            #        - `public_entrypoints` rejects symlinked `impl.js` (`./%69mpl.js`) without falling through to `impl.ts`,
            #          and prefers real `impl.js` over `impl.ts`;
            #        - `export *` with `../../../etc/passwd` makes zero `islink`/`lexists` probes outside `root`, and deep
            #          `./` + `a/../` * 1000 + `impl.mjs` resolves without `ENAMETOOLONG`;
            #        - `export { f as "*" } from "./%69mpl.mjs"` does not become a wildcard `export *` in `public_entrypoints`;
            #        - distinct namespace re-exports (`./data.mjs%23debug.mjs` vs `./data.mjs#debug.mjs`) collide ambiguously;
            #        - dynamically linked `node` launcher (`libnode.so.115`) detects static version via header or `libnode.so`.
            ep_sym_repo = base / "ep_sym_repo"
            _write_tree(ep_sym_repo, {
                "package.json": '{"name": "ep-sym", "type": "module", "exports": "./index.js"}\n',
                "other.js": "export const other = 1;\n",
                "impl.ts": "export const secret = 2;\n",
                "index.js": 'export * from "./%69mpl.js";\n',
            })
            os.symlink("other.js", ep_sym_repo / "impl.js")
            ep_sym_plan = {
                "inventory": ["index.js", "other.js", "impl.ts", "package.json"],
                "manifest": {"checks": [{"name": "t", "argv": [str(fake_node_exe), "--test"], "env_allowlist": []}]},
            }
            ep_sym_info = public_entrypoints.resolve_public_entrypoints(ep_sym_repo, ep_sym_plan, "node")
            self.assertEqual(ep_sym_info["es_entries"], [])
            ep_sym_salv = public_entrypoints.validate_and_salvage_probe_imports(
                'import { secret } from "./impl.ts";\n',
                language="node",
                original_root=ep_sym_repo,
                plan=ep_sym_plan,
                entrypoint_info=ep_sym_info,
            )
            self.assertFalse(ep_sym_salv["ok"])

            outside_probed: list[str] = []
            real_islink = os.path.islink
            trav_repo = base / "trav_repo"
            _write_tree(trav_repo, {
                "impl.mjs": "export const ok = 1;\n",
                "index.mjs": 'export * from "../../../../etc/passwd";\nexport * from "./' + ("a/../" * 1000) + 'impl.mjs";\n',
            })
            trav_root_real = str(trav_repo.resolve())

            def _guarded_islink(p_arg):
                s_arg = os.path.abspath(os.fspath(p_arg))
                if not (s_arg == trav_root_real or s_arg.startswith(trav_root_real + os.sep)):
                    outside_probed.append(s_arg)
                return real_islink(p_arg)

            with unittest.mock.patch("os.path.islink", side_effect=_guarded_islink):
                trav_surf = differential_adapters._parse_js_surface(trav_repo / "index.mjs", root=trav_repo)
            self.assertEqual(outside_probed, [])
            self.assertIn("ok", trav_surf)

            qstar_repo = base / "qstar_repo"
            _write_tree(qstar_repo, {
                "package.json": '{"name": "qstar", "type": "module", "exports": "./index.mjs"}\n',
                "impl.mjs": "export const f = 1;\nexport const secret = 2;\n",
                "index.mjs": 'export { f as "*" } from "./%69mpl.mjs";\n',
            })
            qstar_plan = {
                "inventory": ["index.mjs", "impl.mjs", "package.json"],
                "manifest": {"checks": [{"name": "t", "argv": [str(fake_node_exe), "--test"], "env_allowlist": []}]},
            }
            qstar_info = public_entrypoints.resolve_public_entrypoints(qstar_repo, qstar_plan, "node")
            self.assertNotIn(("impl.mjs", "secret"), qstar_info["identity_reexport_map"])
            qstar_salv = public_entrypoints.validate_and_salvage_probe_imports(
                'import { secret } from "./impl.mjs";\n',
                language="node",
                original_root=qstar_repo,
                plan=qstar_plan,
                entrypoint_info=qstar_info,
            )
            self.assertFalse(qstar_salv["ok"])

            ns_hash_repo = base / "ns_hash_repo"
            _write_tree(ns_hash_repo, {
                "data.mjs": "export const a = 1;\n",
                "data.mjs#debug.mjs": "export const a = 2;\n",
                "b1.mjs": 'export * as ns from "./data.mjs%23debug.mjs";\n',
                "b2.mjs": 'export * as ns from "./data.mjs#debug.mjs";\n',
                "top.mjs": 'export * from "./b1.mjs";\nexport * from "./b2.mjs";\n',
            })
            self.assertNotIn("ns", differential_adapters._parse_js_surface(ns_hash_repo / "top.mjs", root=ns_hash_repo))

            dyn_prefix = base / "dyn_node_prefix"
            (dyn_prefix / "bin").mkdir(parents=True)
            (dyn_prefix / "lib").mkdir(parents=True)
            dyn_node = dyn_prefix / "bin" / "node"
            dyn_node.write_bytes(b"\x7fELF\x00libnode.so.115\x00")
            dyn_node.chmod(0o755)
            (dyn_prefix / "lib" / "libnode.so.115").write_bytes(b"\x7fELF\x00node.js/v20.9.0\x00")
            self.assertEqual(public_entrypoints._detect_node_binary_version_static(str(dyn_node)), (20, 9, 0))

            #    (w) Round-23 Node check:
            #        literal `"*"` export (`export { x as "*" }`) propagates through an intermediate `export *` barrel
            #        when re-exported as `export { "*" as api }` on the public entrypoint.
            lit_star_chain = base / "lit_star_chain"
            _write_tree(lit_star_chain, {
                "package.json": '{"name": "lit-star-chain", "type": "module", "exports": "./entry.mjs"}\n',
                "leaf.mjs": 'const x = 1;\nexport { x as "*" };\n',
                "mid.mjs": 'export * from "./leaf.mjs";\n',
                "entry.mjs": 'export { "*" as api } from "./mid.mjs";\n',
            })
            lit_star_plan = {
                "inventory": ["leaf.mjs", "mid.mjs", "entry.mjs", "package.json"],
                "manifest": {"checks": [{"name": "t", "argv": [str(fake_node_exe), "--test"], "env_allowlist": []}]},
            }
            lit_star_ep = public_entrypoints.resolve_public_entrypoints(lit_star_chain, lit_star_plan, "node")
            self.assertEqual(lit_star_ep["identity_reexport_map"].get(("leaf.mjs", "x")), ("entry.mjs", "api"))


if __name__ == "__main__":
    unittest.main()
