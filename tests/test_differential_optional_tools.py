# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Regression suite for unified opt-in white-box differential testing and controller integration."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

from nanolize import cli, differential_testing, job_tools
from nanolize.job_tools import acceptance, invoke
from nanolize.leaf_test_validity import validate_policy
from nanolize.strategies import controller


def _write_files(root: Path, files: dict[str, str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return root


def _make_plan(kept_files: list[str], *, cap_id: str = "core") -> dict:
    return {
        "capabilities": [{"id": cap_id, "surface": "external", "required": True, "files": list(kept_files)}],
        "selection": {"kept": [cap_id], "removed": [], "retained_files": list(kept_files)},
        "manifest": {
            "checks": [
                {
                    "name": "unit",
                    "capabilities": [cap_id],
                    "argv": [sys.executable, "-m", "pytest", "-q"],
                    "timeout": 30,
                }
            ]
        },
    }


class TestUnifiedDifferentialConfigAndContract(unittest.TestCase):
    def test_zero_config_stays_off_and_opt_in_enables_unified_flow(self):
        for raw_pol in (None, {}, cli._check_validation(None), cli._check_validation(None, diff_test="off")):
            cfg = differential_testing.diff_test_config(raw_pol)
            self.assertFalse(cfg["enabled"])
            self.assertFalse(cfg["review_invariants"])
            job_cfg = {"strategy": {"name": "controller"}, "check_validation": raw_pol or {}}
            self.assertFalse(differential_testing.enabled(job_cfg))
            self.assertFalse(differential_testing.available(job_cfg))
            self.assertNotIn("challenge_candidate", [s.name for s in controller.visible_tools(job_cfg)])

        on_pol = validate_policy(cli._check_validation(None, diff_test="on"))
        cfg_on = differential_testing.diff_test_config(on_pol)
        self.assertTrue(cfg_on["enabled"])
        self.assertTrue(cfg_on["api_checks"])
        self.assertTrue(cfg_on["dynamic_tests"])
        self.assertTrue(cfg_on["review_invariants"])
        job_on = {"strategy": {"name": "controller"}, "check_validation": on_pol}
        self.assertTrue(differential_testing.enabled(job_on))
        self.assertTrue(differential_testing.available(job_on))
        self.assertIn("challenge_candidate", [s.name for s in controller.visible_tools(job_on)])

    def test_challenge_candidate_tool_is_parameterless(self):
        spec = job_tools.lookup("challenge_candidate")
        self.assertIsNotNone(spec)
        self.assertEqual(spec.params, {"type": "object", "properties": {}, "additionalProperties": False})

    def test_dedicated_differential_repair_budget_and_round_sealing(self):
        pol = validate_policy(
            {
                "differential_testing": {
                    "enabled": True,
                    "reference_oracle": "auto",
                    "max_rounds": 1,
                    "max_differential_repairs": 2,
                }
            }
        )
        cfg = {"strategy": {"name": "controller"}, "check_validation": pol}
        self.assertEqual(differential_testing.differential_repair_limit(cfg), 2)
        self.assertEqual(differential_testing.differential_repairs_left(cfg, {}), 2)
        self.assertEqual(
            differential_testing.differential_repairs_left(cfg, {"differential_repair_attempts": 1}),
            1,
        )
        self.assertEqual(
            differential_testing.differential_repairs_left(cfg, {"differential_repair_attempts": 2}),
            0,
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = _write_files(root / "orig", {"pkg/__init__.py": "", "pkg/api.py": "def f(x):\n    return x + 1\n"})
            cand = _write_files(root / "cand", {"pkg/__init__.py": "", "pkg/api.py": "def f(x):\n    return x\n"})
            job_dir = root / "job"
            plan = _make_plan(["pkg/__init__.py", "pkg/api.py"])
            r1 = differential_testing.run_differential_round(
                job_dir,
                orig,
                cand,
                plan=plan,
                policy=pol,
                candidate_id="candidate-1",
                challenger_fn=lambda _p, _pl, _s: {
                    "status": "completed",
                    "result": {
                        "summary": "found divergence",
                        "probed_clean_symbols": [],
                        "review_signals": [],
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.api.f",
                                "category": "behavior_divergence",
                                "rationale": "off by one",
                                "test_code": "from pkg.api import f\ndef test_f():\n    assert f(2) == 3\n",
                            }
                        ],
                    },
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found")
            self.assertEqual(r1["discovery_rounds_run"], 1)
            self.assertTrue(r1["discovery_locked"])

            differential_testing.seal_discovery_after_repair_start(job_dir, cfg, plan)
            _write_files(cand, {"pkg/__init__.py": "", "pkg/api.py": "def f(x):\n    return x + 1\n"})
            r2 = differential_testing.run_differential_round(
                job_dir,
                orig,
                cand,
                plan=plan,
                policy=pol,
                candidate_id="candidate-2",
                challenger_fn=lambda *_a: self.fail("Sealed single-round budget must run ratchet replay only"),
            )
            self.assertEqual(r2["outcome"], "budget_exhausted")
            self.assertEqual(r2["mode"], "ratchet_replay")
            self.assertEqual(r2["ratchet_passed"], 1)
            self.assertTrue(differential_testing.is_differential_cleared(r2))
            self.assertIsNone(differential_testing.acceptance_gap(cfg, r2))

            summary = differential_testing.delivery_summary(cfg, job_dir, r2)
            self.assertEqual(summary["completeness"], "complete")
            self.assertEqual(summary["ratchet_total"], 1)
            self.assertEqual(summary["ratchet_repaired"], 1)

    def test_partial_or_not_run_records_never_claim_differential_cleared(self):
        pol = {"differential_testing": {"enabled": True}}
        cfg = {"strategy": {"name": "controller"}, "check_validation": pol}

        not_run_rec = {
            "outcome": "budget_exhausted",
            "reason": "repair_budget_exhausted",
            "round": 0,
            "discovery_rounds_run": 0,
            "completeness": "not_run",
            "tool_statuses": {"whitebox_audit": "not_run"},
            "open_counterexamples": [],
        }
        self.assertFalse(differential_testing.is_differential_cleared(not_run_rec))
        gap_nr = differential_testing.acceptance_gap(cfg, not_run_rec)
        self.assertIsNotNone(gap_nr)
        self.assertEqual(gap_nr[0], False)
        self.assertEqual(gap_nr[1]["status"], "not_run")
        self.assertFalse(acceptance.closable(cfg, differential_testing.GAP, gap_nr[1], sealed=True))

        partial_rec = {
            "outcome": "converged",
            "reason": "partial_verification_only",
            "round": 1,
            "discovery_rounds_run": 1,
            "completeness": "partial",
            "tool_statuses": {"whitebox_audit": "truncated"},
            "open_counterexamples": [],
        }
        self.assertFalse(differential_testing.is_differential_cleared(partial_rec))
        gap_p = differential_testing.acceptance_gap(cfg, partial_rec)
        self.assertIsNotNone(gap_p)
        self.assertEqual(gap_p[0], False)
        self.assertEqual(gap_p[1]["status"], "partial")
        self.assertFalse(acceptance.closable(cfg, differential_testing.GAP, gap_p[1], sealed=True))


if __name__ == "__main__":
    unittest.main()
