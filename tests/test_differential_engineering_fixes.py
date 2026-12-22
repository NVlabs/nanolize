# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for Stage B incremental outbox timeout salvage, flat single-capability
module-group sharding, and bare-symbol scoped clean-ledger resolution."""

from __future__ import annotations

import json
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from nanolize import differential_testing as differential
from nanolize.job_tools import verify


def _write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


class StageBEngineeringFixesTests(unittest.TestCase):
    def test_verify_runner_salvages_incremental_outbox_and_blocks_symlinks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            job = root / "job"
            job.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "def f(x):\n    return x + 1\n"})
            _write_tree(cand, {"pkg/__init__.py": "def f(x):\n    return x\n"})

            probe_line = json.dumps({
                "category": "behavior_divergence",
                "target_capability": "core",
                "target_symbol": "pkg.f",
                "rationale": "off by one",
                "test_code": "import ref_oracle, pkg\ndef test_f():\n    ref_oracle.check(pkg.f, 3)\n",
            })

            def _timed_out_run(role, tree_ws, prompt, payload, schema, run_dir, runner_cfg):
                live_ws = run_dir / "workspace"
                live_ws.mkdir(parents=True, exist_ok=True)
                (live_ws / differential.CHALLENGER_OUTBOX_FILENAME).write_text(
                    probe_line + "\n" + probe_line + "\n{bad json\n",
                    encoding="utf-8",
                )
                return {"status": "timed_out", "error": "timed_out", "result": None}

            fake_ctx = types.SimpleNamespace(job_dir=job, config={"runner_argv": ["codex"]})
            pol = {"differential_testing": {"enabled": True, "reference_oracle": "on", "dynamic_tests": True}}
            with mock.patch("nanolize.leaf_test_design._run", side_effect=_timed_out_run):
                runner = verify._build_challenger_runner(fake_ctx, orig, cand, pol)
                res = runner("prompt", {"round": 1, "shard_id": 1}, differential.DIFF_CHALLENGER_SCHEMA)

            self.assertEqual(res["status"], "timed_out")
            self.assertIn("salvaged_counterexamples", res)
            self.assertEqual(len(res["salvaged_counterexamples"]), 1)
            self.assertEqual(res["salvaged_counterexamples"][0]["target_symbol"], "pkg.f")
            sess_dirs = list((job / "differential" / "sessions").glob("r01-s01-*"))
            self.assertEqual(len(sess_dirs), 1)
            self.assertTrue((sess_dirs[0] / "salvaged_outbox.jsonl").is_file())
            self.assertFalse((sess_dirs[0] / "workspace").exists())

            # Symlink outbox must be rejected
            outside = root / "outside.jsonl"
            outside.write_text(probe_line + "\n", encoding="utf-8")
            sym_run_dir = root / "sym_run"
            (sym_run_dir / "workspace").mkdir(parents=True)
            (sym_run_dir / "workspace" / differential.CHALLENGER_OUTBOX_FILENAME).symlink_to(outside)
            self.assertEqual(verify._salvage_challenger_outbox(sym_run_dir), [])

    def test_differential_salvages_per_shard_timeout_without_retry_and_respects_job_deadline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            job = root / "job"
            job.mkdir()
            _write_tree(
                orig,
                {"pkg/__init__.py": "from .api import calc\n", "pkg/api.py": "def calc(x):\n    return x * 2 if x > 0 else 0\n"},
            )
            _write_tree(
                cand,
                {"pkg/__init__.py": "from .api import calc\n", "pkg/api.py": "def calc(x):\n    return x + 2 if x > 0 else 0\n"},
            )
            plan = {
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "required": True, "files": ["pkg/__init__.py", "pkg/api.py"]}],
                "inventory": ["pkg/__init__.py", "pkg/api.py"],
            }
            policy = {
                "test_template": {
                    "argv": [sys.executable, "-m", "pytest", "-q", "{test_file}", "--junitxml={junit_path}"]
                },
                "differential_testing": {
                    "enabled": True,
                    "reference_repeats": 1,
                    "coverage_guided": False,
                },
            }
            calls = []

            def _timeout_with_outbox(_prompt, payload, _schema):
                calls.append(payload)
                return {
                    "status": "timed_out",
                    "error": "timed_out",
                    "command_executions": 5,
                    "runtime_command_executions": 3,
                    "salvaged_counterexamples": [
                        {
                            "category": "behavior_divergence",
                            "target_capability": "core",
                            "target_symbol": "pkg.api.calc",
                            "rationale": "wrong positive branch",
                            "test_code": (
                                "import ref_oracle\n"
                                "from pkg.api import calc\n"
                                "def test_calc():\n"
                                "    ref_oracle.check(calc, 5)\n"
                            ),
                        }
                    ],
                }

            res = differential.run_differential_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=_timeout_with_outbox,
                candidate_id="cand-1",
                deadline=time.time() + 600.0,
            )
            # Rescued without triggering a second 10-minute Wave-2 retry!
            self.assertEqual(len(calls), 1)
            self.assertEqual(res["outcome"], "counterexamples_found")
            self.assertEqual(res["new_counterexamples"], 1)
            self.assertEqual(res["tool_statuses"]["whitebox_audit"], "truncated")
            self.assertEqual(res["completeness"], "partial")

            # If job deadline ALREADY expired (`late_after_deadline`), salvaged probes must NOT be adjudicated!
            job_late = root / "job_late"
            job_late.mkdir()

            def _late_timeout(_prompt, _payload, _schema):
                time.sleep(0.05)
                return {
                    "status": "timed_out",
                    "error": "timed_out",
                    "salvaged_counterexamples": [
                        {
                            "category": "behavior_divergence",
                            "target_capability": "core",
                            "target_symbol": "pkg.api.calc",
                            "rationale": "late",
                            "test_code": (
                                "import ref_oracle\n"
                                "from pkg.api import calc\n"
                                "def test_calc():\n"
                                "    ref_oracle.check(calc, 5)\n"
                            ),
                        }
                    ],
                }

            res_late = differential.run_differential_round(
                job_late,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=_late_timeout,
                candidate_id="cand-1",
                deadline=time.time() + 0.01,
            )
            self.assertEqual(res_late["new_counterexamples"], 0)
            self.assertNotEqual(res_late["outcome"], "converged")

    def test_flat_single_capability_large_repo_module_group_sharding_and_barrel_scope(self):
        cand_files = [f"src/mod_{i}.ts" for i in range(9)] + ["src/index.ts"]
        sd = {
            "branch_reductions": [],
            "semantic_drifts": [
                {
                    "capability": "core",
                    "module": f"src/mod_{i % 9}.ts",
                    "path": f"src/mod_{i % 9}.ts",
                    "qualified": f"src/mod_{i % 9}.ts:fn_{i}",
                    "symbol": f"fn_{i}",
                    "drift_score": 3,
                }
                for i in range(18)
            ],
            "suspected_hardcoding": [],
            "narrowed_signatures": [],
            "missing_public_modules": [],
            "missing_public_symbols": [],
        }
        plan = {
            "selection": {"kept": ["core"], "removed": []},
            "capabilities": [{"id": "core", "files": cand_files}],
            "graph_contract": {"es_entry": ["src/index.ts"]},
        }
        shards = differential.plan_stage_b_shards(
            sd,
            plan,
            remaining_slots=24,
            max_shards="auto",
            language="node",
            graph_contract_strict=True,
            candidate_files=cand_files,
        )
        self.assertEqual(len(shards), 3)
        self.assertEqual({s["cluster_mode"] for s in shards}, {"module_group"})
        self.assertEqual(sum(s["slots"] for s in shards), 24)
        covered_mods = {m for s in shards for m in s["assigned_modules"]}
        self.assertEqual(covered_mods, set(cand_files))

        # Shard without `src/index.ts` in its assigned_modules can still submit probes against
        # the capability's public barrel entrypoint `src/index.ts:publicFn` without out-of-scope veto!
        non_index_shard = next(s for s in shards if "src/index.ts" not in s["assigned_modules"])
        prop = {
            "target_capability": "core",
            "target_symbol": "src/index.ts:publicFn",
            "test_code": "import { publicFn } from './src/index.ts';\n",
        }
        self.assertTrue(differential._is_proposal_in_shard_scope(prop, non_index_shard, language="node"))
        bad_cap_prop = {**prop, "target_capability": "other_cap"}
        self.assertFalse(differential._is_proposal_in_shard_scope(bad_cap_prop, non_index_shard, language="node"))

    def test_lightweight_baseline_subtraction_removes_coercive_slot_padding(self):
        pol = {"differential_testing": {"enabled": True}}
        cfg = differential.diff_test_config(pol)
        p_txt = differential.challenger_prompt(pol, fuzzing=False)
        pl = differential.build_challenger_payload(
            {"branch_reductions": [], "semantic_drifts": [], "suspected_hardcoding": []},
            {
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": ["pkg/a.py"]}],
                "inventory": ["pkg/a.py"],
                "graph_contract": {"interface": ["pkg.a.fn"]},
            },
            cfg,
            1,
        )
        r_txt = "\n".join(pl["rules"])
        for txt in (p_txt, r_txt):
            self.assertIn("upper cap, not a quota to fill", txt)
            self.assertNotIn("whenever slots remain", txt)
            self.assertNotIn("100% of your slots", txt)


if __name__ == "__main__":
    unittest.main()
