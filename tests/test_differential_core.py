# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit and end-to-end integration tests for Post-Author Differential Testing."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nanolize import codex_boundary, differential_testing as differential, effort_runner
from nanolize import execution, leaf_test_validity, rewrite, rewrite_stages
from nanolize.job_tools import acceptance, authoring, deliver, offered, tools as registered_tools, verify
from nanolize.strategies import advice, controller


def _make_plan(retained_files: list[str], *, removed_files: list[str] = (), extra_caps: list[dict] = ()) -> dict:
    caps = [
        {"id": "core", "required": True, "files": list(retained_files)},
        *extra_caps,
    ]
    removed_caps = []
    if removed_files:
        caps.append({"id": "extras", "required": False, "files": list(removed_files)})
        removed_caps.append("extras")
    return {
        "capabilities": caps,
        "selection": {
            "kept": ["core"] + [c["id"] for c in extra_caps if c.get("id") not in removed_caps],
            "removed": removed_caps,
            "retained_files": list(retained_files) + [
                f for c in extra_caps for f in (c.get("files") or [])
            ],
        },
        "manifest": {
            "checks": [
                {
                    "name": "core-pytest",
                    "argv": [sys.executable, "-m", "pytest", "-q", "-c", "pyproject.toml", "tests"],
                    "timeout": 60,
                }
            ]
        },
    }


def _write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        fp = root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")


class DifferentialTestingConfigTests(unittest.TestCase):
    def test_policy_defaults_and_validation(self):
        self.assertFalse(differential.diff_test_config(None)["enabled"])
        self.assertFalse(differential.diff_test_config({"differential_testing": False})["enabled"])
        auto = differential.diff_test_config({"differential_testing": True})
        self.assertTrue(auto["enabled"])
        self.assertEqual(auto["max_rounds"], "auto")
        self.assertEqual(auto["reference_repeats"], 2)
        self.assertEqual(auto["generator_timeout"], 600)
        self.assertTrue(auto["dynamic_tests"])

        validated = leaf_test_validity.validate_policy({
            "differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 3, "dynamic_tests": False, "generator_timeout": 900},
        })
        self.assertTrue(validated["differential_testing"]["enabled"])
        self.assertEqual(validated["differential_testing"]["max_rounds"], 3)
        self.assertEqual(validated["differential_testing"]["generator_timeout"], 900)

        with self.assertRaises(ValueError):
            leaf_test_validity.validate_policy({"differential_testing": {"unknown_key": 1}})
        with self.assertRaises(ValueError):
            leaf_test_validity.validate_policy({"differential_testing": {"max_rounds": 99}})
        with self.assertRaises(ValueError):
            leaf_test_validity.validate_policy({"differential_testing": {"generator_timeout": 5}})
        with self.assertRaises(ValueError):
            leaf_test_validity.validate_policy({"differential_testing": {"generator_timeout": True}})

    def test_tool_visibility_gated_by_switch_and_strategy(self):
        off_cfg = {"strategy": {"name": "controller"}, "check_validation": {}}
        on_cfg = {"strategy": {"name": "controller"}, "check_validation": {"differential_testing": True}}
        fixed_cfg = {"strategy": "fixed", "check_validation": {"differential_testing": True}}
        implicit_fixed_cfg = {"check_validation": {"differential_testing": True}}
        self.assertNotIn("challenge_candidate", [s.name for s in registered_tools() if offered(s, off_cfg)])
        self.assertNotIn("challenge_candidate", [s.name for s in controller.visible_tools(off_cfg)])
        self.assertIn("challenge_candidate", [s.name for s in registered_tools() if offered(s, on_cfg)])
        self.assertIn("challenge_candidate", [s.name for s in controller.visible_tools(on_cfg)])
        self.assertFalse(differential.available(fixed_cfg))
        self.assertFalse(differential.available(implicit_fixed_cfg))


class SurfaceDiffAndAntiHardcodingTests(unittest.TestCase):
    def test_detects_missing_module_symbol_narrowed_sig_branch_drop_and_hardcoding(self):
        with tempfile.TemporaryDirectory() as td:
            orig = Path(td) / "orig"
            cand = Path(td) / "cand"
            orig_files = {
                "pkg/__init__.py": "from .math_ops import clamp, scale\n",
                "pkg/_private.py": "def _hidden(x):\n    return 9999 if x == 777 else x\n",
                "pkg/extra.py": "def helper_extra(x):\n    return x + 1\n",
                "pkg/math_ops.py": (
                    "def clamp(x, low=0.0, high=1.0, *, strict=False):\n"
                    "    if strict and low > high:\n"
                    "        raise ValueError('bad bounds')\n"
                    "    if x < low:\n"
                    "        return low\n"
                    "    if x > high:\n"
                    "        return high\n"
                    "    if x == 0:\n"
                    "        return 0.0\n"
                    "    return float(x)\n\n"
                    "def scale(x, factor=1.0):\n"
                    "    return x * factor\n\n"
                    "class Converter:\n"
                    "    @staticmethod\n"
                    "    def format_num(val, suffix='', divisor=1000):\n"
                    "        return f'{val / divisor}{suffix}'\n"
                    "    @classmethod\n"
                    "    def from_raw(cls, raw, strict=True):\n"
                    "        return cls()\n\n"
                    "def keep_public(x):\n"
                    "    return x\n"
                ),
            }
            cand_files = {
                # Missing `scale` re-export in __init__.py (without __all__) -> detected!
                "pkg/__init__.py": "from .math_ops import clamp\n",
                # pkg/extra.py deleted -> missing_public_module
                # pkg/_private.py deleted -> NOT flagged; its literal 777 is in global_orig_literals!
                "pkg/math_ops.py": (
                    "def clamp(x, low=0.0, high=1.0):\n"
                    "    if x == 42.5:\n"
                    "        return 1.0\n"
                    "    return max(low, min(high, float(x)))\n\n"
                    "class Converter:\n"
                    "    @staticmethod\n"
                    "    def format_num(val, suffix=''):\n"  # dropped divisor -> signature_narrowed!
                    "        return f'{val}{suffix}'\n"
                    "    @classmethod\n"
                    "    def from_raw(cls, raw, strict=True):\n"
                    "        return cls()\n\n"
                    "def keep_public(x):\n"
                    "    if x == 777:\n"  # inlined from _private.py -> must NOT be flagged as hardcoding!
                    "        return 9999\n"
                    "    return x\n"
                ),
            }
            _write_tree(orig, orig_files)
            _write_tree(cand, cand_files)
            plan = _make_plan(list(orig_files))

            diff = differential.scan_candidate_surface_diff(orig, cand, plan)
            self.assertEqual([m["module"] for m in diff["missing_public_modules"]], ["pkg.extra"])
            missing_syms = [s["qualified"] for s in diff["missing_public_symbols"]]
            self.assertIn("pkg.scale", missing_syms)
            self.assertIn("pkg.math_ops.scale", missing_syms)
            narrowed = [s["qualified"] for s in diff["narrowed_signatures"]]
            self.assertIn("pkg.math_ops.clamp", narrowed)
            self.assertIn("pkg.math_ops.Converter.format_num", narrowed)
            self.assertNotIn("pkg.math_ops.Converter.from_raw", narrowed)
            self.assertEqual([b["qualified"] for b in diff["branch_reductions"]], ["pkg.math_ops.clamp"])
            # 42.5 is flagged; 777 (from original _private.py) is NOT falsely flagged!
            self.assertEqual([h["qualified"] for h in diff["suspected_hardcoding"]], ["pkg.math_ops.clamp"])

            all_reported = json.dumps(diff)
            self.assertNotIn("_private", all_reported)
            self.assertNotIn("_hidden", all_reported)

            payload = differential.build_challenger_payload(
                diff,
                plan,
                differential.diff_test_config({"differential_testing": True}),
                1,
            )
            self.assertEqual(
                [m["module"] for m in payload["surface_diff"]["uncovered_missing_public_modules"]],
                ["pkg.extra"],
            )
            self.assertIn(
                "pkg.math_ops.Converter.format_num",
                [s["qualified"] for s in payload["surface_diff"]["uncovered_narrowed_signatures"]],
            )

            # Verify @staticmethod signature probe actually passes on Original and fails on Candidate!
            static_prop = {
                "target_capability": "core",
                "target_symbol": "pkg.math_ops.Converter.format_num",
                "category": "signature_narrowed",
                "rationale": "Converter.format_num dropped divisor parameter",
                "test_code": (
                    "import inspect\n"
                    "from pkg.math_ops import Converter\n"
                    "def test_format_num_sig():\n"
                    "    assert 'divisor' in inspect.signature(Converter.format_num).parameters\n"
                ),
            }
            verdict = differential.adjudicate_counterexample(
                orig, cand, static_prop, plan=plan, policy={}, scratch_dir=Path(td), repeats=2
            )
            self.assertTrue(verdict["accepted"], f"@staticmethod probe verdict failed: {verdict}")

    def test_excludes_top_level_reexports_from_removed_capabilities_and_skips_internal_caps(self):
        with tempfile.TemporaryDirectory() as td:
            orig = Path(td) / "orig"
            cand = Path(td) / "cand"
            orig_files = {
                "pkg/__init__.py": (
                    "from .core import run\n"
                    "from .gui import run_gui, grange\n"
                    "__all__ = ['run', 'run_gui', 'grange']\n"
                ),
                "pkg/core.py": "def run(x):\n    return x\n",
                "pkg/utils.py": "class FormatHelper:\n    def fmt(self, x):\n        return f'<{x}>'\n",
                "pkg/gui.py": "def run_gui(x):\n    return x\ndef grange(n):\n    return list(range(n))\n",
                "pkg/internal_helper.py": "def helper(x):\n    return x\n",
            }
            cand_files = {
                "pkg/__init__.py": "from .core import run\n__all__ = ['run']\n",
                "pkg/core.py": "def run(x):\n    return x\n",
                "pkg/utils.py": "def other():\n    return 1\n",
                # pkg/gui.py removed (excluded), pkg/internal_helper.py consolidated (internal surface)
            }
            _write_tree(orig, orig_files)
            _write_tree(cand, cand_files)
            plan = _make_plan(
                ["pkg/__init__.py", "pkg/core.py", "pkg/utils.py"],
                removed_files=["pkg/gui.py"],
                extra_caps=[{"id": "internal_mod", "surface": "internal", "files": ["pkg/internal_helper.py"]}],
            )
            diff = differential.scan_candidate_surface_diff(orig, cand, plan)
            self.assertEqual(diff["missing_public_modules"], [])
            self.assertEqual([m["qualified"] for m in diff["missing_public_symbols"]], ["pkg.utils.FormatHelper"])

            # 1. Retained pkg.utils probe MUST pass on intact Original even though pkg/__init__.py
            #    unconditionally imports removed .gui, and MUST kill Candidate!
            retained_prop = {
                "target_capability": "core",
                "target_symbol": "pkg.utils.FormatHelper",
                "category": "missing_public_symbol",
                "rationale": "Retained FormatHelper disappeared from pkg.utils",
                "test_code": (
                    "from pkg.utils import FormatHelper\n"
                    "def test_format_helper():\n"
                    "    assert FormatHelper().fmt('ok') == '<ok>'\n"
                ),
            }
            verdict_ok = differential.adjudicate_counterexample(
                orig, cand, retained_prop, plan=plan, policy={}, scratch_dir=Path(td), repeats=2
            )
            self.assertTrue(verdict_ok["accepted"], f"Retained probe failed on intact Original: {verdict_ok}")

            # 2. All forms of targeting excluded root re-export alias MUST be vetoed at Gate 1!
            for label, bad_code in (
                ("from_import", "from pkg import run_gui\ndef test_g():\n    assert run_gui(1) == 1\n"),
                ("attr_access", "import pkg\ndef test_g():\n    assert pkg.run_gui(1) == 1\n"),
                ("inline_getattr", "import importlib\ndef test_g():\n    assert getattr(importlib.import_module('pkg'), 'run_gui') is not None\n"),
                ("var_getattr", "import importlib\ndef test_g():\n    mod = importlib.import_module('pkg')\n    assert getattr(mod, 'run_gui') is not None\n"),
            ):
                verdict_bad = differential.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "pkg.run_gui", "category": "missing_public_symbol",
                     "rationale": "Excluded root alias", "test_code": bad_code},
                    plan=plan, policy={}, scratch_dir=Path(td), repeats=1,
                )
                self.assertFalse(verdict_bad["accepted"], f"{label} should be rejected")
                self.assertEqual(verdict_bad["status"], "ast_vetoed", f"{label}: {verdict_bad}")
                self.assertTrue(any("excluded_capability_symbol" in r for r in verdict_bad["veto_reasons"]), verdict_bad)

            # 3. Global Original import error MUST return oracle_unavailable (NEVER false converged!)
            job_dir = Path(td) / "job_oracle"
            job_dir.mkdir()
            res_oracle = differential.run_differential_round(
                job_dir, orig, cand, plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "retry_empty_shards": False}},
                challenger_fn=lambda _p, _pl, _s: {
                    "status": "completed",
                    "result": {
                        "summary": "probe missing symbol",
                        "probed_clean_symbols": [],
                        "counterexamples": [retained_prop],
                    },
                },
                runner_fn=lambda _tree, _code: {
                    "exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1,
                    "skipped": 0, "passed_names": [], "failed_names": ["t"], "error_types": ["ModuleNotFoundError"],
                },
            )
            self.assertEqual(res_oracle["outcome"], "oracle_unavailable")
            self.assertEqual(res_oracle["reason"], "original_oracle_import_error")
            gap = differential.acceptance_gap({"strategy": {"name": "controller"}, "check_validation": {"differential_testing": True}}, res_oracle)
            self.assertIsNotNone(gap)
            self.assertEqual(gap[0], False)
            self.assertEqual(gap[1]["status"], "oracle_unavailable")


class AntiChallengerHackingVetoTests(unittest.TestCase):
    def test_vetoes_all_challenger_hacking_vectors_including_p1_bypasses(self):
        excluded = {"pkg.legacy_gui"}
        bad_cases = {
            "private_module": "import pkg._internal\ndef test_x():\n    assert pkg._internal is not None\n",
            "private_import_from": "from pkg import _secret\ndef test_x():\n    assert _secret() == 1\n",
            "private_attr": "import pkg\ndef test_x():\n    assert pkg.Thing()._state == 1\n",
            "banned_dunder": "import pkg\ndef test_x():\n    assert pkg.fn.__code__.co_argcount == 1\n",
            "banned_module_dunder": "import pkg\ndef test_x():\n    assert pkg.Err.__module__ == 'pkg.std'\n",
            "inspect_getsource": "import inspect, pkg\ndef test_x():\n    assert 'if' in inspect.getsource(pkg.fn)\n",
            # single-name import bypasses
            "from_inspect_getsource": "from inspect import getsource\nimport pkg\ndef test_x():\n    assert 'if' in getsource(pkg.fn)\n",
            "from_os_system": "from os import system\ndef test_x():\n    assert system('true') == 0\n",
            "from_sys_modules": "from sys import modules\ndef test_x():\n    assert 'pkg' in modules\n",
            "import_builtins": "import builtins\ndef test_x():\n    assert builtins.eval('1') == 1\n",
            "alias_repr": "import pkg\ndef test_x():\n    f = repr\n    assert f(pkg.Thing()) == 'Thing()'\n",
            # dynamic reflection bypasses
            "dynamic_getattr": "import pkg\ndef test_x():\n    assert getattr(pkg, '_' + 'secret') is not None\n",
            "dynamic_import_module": "import importlib\ndef test_x():\n    assert importlib.import_module('pkg.' + '_priv') is not None\n",
            # file read bypasses
            "path_read_text": "from pathlib import Path\ndef test_x():\n    assert 'def' in Path('pkg/ops.py').read_text()\n",
            "io_open": "import io\ndef test_x():\n    assert io.open('pkg/ops.py').read()\n",
            # Fragile assertions & excluded capabilities
            "fragile_raises_match": "import pytest, pkg\ndef test_x():\n    with pytest.raises(ValueError, match='exact'):\n        pkg.fn(-1)\n",
            "fragile_exc_str": "import pytest, pkg\ndef test_x():\n    with pytest.raises(ValueError) as exc:\n        pkg.fn(-1)\n    assert 'bad' in str(exc.value)\n",
            "repr_assert": "import pkg\ndef test_x():\n    assert repr(pkg.Thing()) == 'Thing()'\n",
            "excluded_cap": "import pkg.legacy_gui\ndef test_x():\n    assert pkg.legacy_gui.open_window() is None\n",
            "sys_modules": "import sys\ndef test_x():\n    assert 'pkg' in sys.modules\n",
            "source_file_open": "def test_x():\n    assert 'def' in open('pkg/math_ops.py').read()\n",
            "no_assertion": "import pkg\ndef test_x():\n    pkg.fn(1)\n",
        }
        for label, code in bad_cases.items():
            ok, reasons, _ = differential.veto_counterexample_ast(code, excluded)
            self.assertFalse(ok, f"{label} should have been vetoed")
            self.assertTrue(reasons, f"{label} returned empty reasons")

    def test_allows_clean_public_tests_class_suites_and_tmp_path(self):
        good_code = (
            "import pytest\n"
            "import inspect\n"
            "from pkg.math_ops import clamp, Box\n\n"
            "class TestPublicContract:\n"
            "    def test_protocol_and_exception_type(self, tmp_path):\n"
            "        out = tmp_path / 'out.txt'\n"
            "        out.write_text('ok')\n"
            "        assert tmp_path.read_text if False else True\n"
            "        box = Box([1, 2, 3])\n"
            "        assert len(box) == 3\n"
            "        assert box.__len__() == 3\n"
            "        assert 'low' in inspect.signature(clamp).parameters\n"
            "        with pytest.raises(ValueError):\n"
            "            clamp(1.0, low=5.0, high=1.0, strict=True)\n"
        )
        ok, reasons, _ = differential.veto_counterexample_ast(good_code, {"pkg.legacy_gui"})
        self.assertTrue(ok, f"Clean class-based public test unexpectedly vetoed: {reasons}")

    def test_per_function_salvage_keeps_clean_and_drops_hacking_function(self):
        mixed = (
            "from pkg import fn\n\n"
            "def test_clean_behavior():\n"
            "    assert fn(2) == 4\n\n"
            "def test_hacking_private():\n"
            "    assert fn._secret_cache == 0\n"
        )
        clean, dropped, remaining = differential.salvage_counterexample_code(mixed)
        self.assertIsNotNone(clean)
        self.assertEqual(dropped, ["test_hacking_private"])
        self.assertEqual(remaining, [])
        self.assertIn("test_clean_behavior", clean)
        self.assertNotIn("test_hacking_private", clean)


class AdjudicationAndRatchetE2ETests(unittest.TestCase):
    def test_pytest_template_strips_flag_values_and_bare_test_dirs(self):
        plan = _make_plan(["pkg/ops.py"])
        tmpl = differential._resolve_pytest_template(plan, {})
        self.assertIsNotNone(tmpl)
        self.assertIn("-m", tmpl["argv"])
        self.assertIn("pytest", tmpl["argv"])
        self.assertNotIn("pyproject.toml", tmpl["argv"])
        self.assertNotIn("tests", tmpl["argv"])
        self.assertEqual(tmpl["argv"][-2:], ["--junitxml={junit_path}", "{test_file}"])

    def test_runner_wiring_receipt_unwrap_and_symbol_sanitization(self):
        # Verify receipt unwrapping and target_symbol literal injection prevention
        unwrapped, err = differential._unwrap_challenger_response({
            "status": "completed",
            "result": {"summary": "ok", "counterexamples": [{"target_symbol": "pkg.fn"}]},
        })
        self.assertIsNone(err)
        self.assertEqual(len(unwrapped["counterexamples"]), 1)

        bad_u, bad_err = differential._unwrap_challenger_response({"status": "timeout", "result": None})
        self.assertIsNone(bad_u)
        self.assertEqual(bad_err, "challenger_status:timeout")

        fb = differential.author_feedback({
            "outcome": "counterexamples_found",
            "round": 1,
            "ratchet_total": 1,
            "open_counterexamples": [{
                "id": "diff-r1-01",
                "capability": "core",
                "category": "behavior_divergence",
                "target_symbol": "pkg.ops.normalize(x='secret_literal')",
                "error_types": ["AssertionError"],
            }],
        })
        self.assertEqual(fb["open_counterexamples"][0]["target_symbol"], "pkg.ops.normalize")
        self.assertNotIn("secret_literal", json.dumps(fb))

        # Verify verify._build_challenger_runner uses execution._leaf_runner (proper structured-JSON Codex role argv,
        # NOT Author's raw argv) and persists session logs under job_dir/differential/sessions without keeping copied workspaces.
        with tempfile.TemporaryDirectory() as td:
            orig, cand, job_dir = Path(td) / "orig", Path(td) / "cand", Path(td) / "job"
            job_dir.mkdir()
            _write_tree(orig, {"pkg/a.py": "x=1\n", "tests/test_a.py": "def test_a(): pass\n"})
            _write_tree(cand, {"pkg/a.py": "x=2\n"})
            ctx = SimpleNamespace(
                job_dir=job_dir,
                config={"runner_argv": ["codex", "exec", "--json", "--model", "test-model", "--cd", "{worktree}", "-"]},
            )
            cb = verify._build_challenger_runner(ctx, orig, cand, {"differential_testing": True, "runner_argv": None})
            self.assertIsNotNone(cb)
            captured = {}
            def fake_run(role, tree, prompt, payload, schema, directory, config):
                (directory / "workspace").mkdir(parents=True, exist_ok=True)
                (directory / "runner").mkdir(parents=True, exist_ok=True)
                (directory / "runner" / "run.json").write_text("{}", encoding="utf-8")
                captured.update(role=role, tree=tree, directory=directory, config=config,
                                has_tests=(tree / "original" / "tests").exists())
                return {"status": "completed", "result": {"summary": "none", "counterexamples": []}}
            with patch("nanolize.leaf_test_design._run", side_effect=fake_run):
                resp = cb("prompt", {"round": 1}, differential.DIFF_CHALLENGER_SCHEMA)
            self.assertEqual(resp["status"], "completed")
            self.assertEqual(captured["role"], "test_challenger")
            self.assertIn(captured["role"], effort_runner._ROLES)
            self.assertIn(captured["role"], codex_boundary.REPOSITORY_ROLES)
            self.assertIsInstance(captured["directory"], Path)
            self.assertIsInstance(captured["config"], dict)
            self.assertEqual(captured["config"]["model"], "test-model")
            self.assertIn("--output-schema", captured["config"]["runner_argv"])
            self.assertIn("--output-last-message", captured["config"]["runner_argv"])
            self.assertFalse(captured["has_tests"])
            self.assertTrue((captured["directory"] / "runner" / "run.json").is_file())
            self.assertFalse((captured["directory"] / "workspace").exists())

            # Explicit policy runner_argv overrides default Codex role builder.
            cb2 = verify._build_challenger_runner(
                ctx, orig, cand,
                {"differential_testing": True, "runner_argv": ["codex", "exec", "--output-schema", "{schema_path}"]},
            )
            self.assertIsNotNone(cb2)
            with patch("nanolize.leaf_test_design._run", side_effect=fake_run):
                cb2("prompt", {"round": 2}, differential.DIFF_CHALLENGER_SCHEMA)
            self.assertEqual(captured["config"]["runner_argv"], ["codex", "exec", "--output-schema", "{schema_path}"])

        # Verify unified radar forwards all uncovered missing symbols and full round slot budget to Challenger
        with tempfile.TemporaryDirectory() as td:
            orig, cand, job_dir = Path(td) / "orig", Path(td) / "cand", Path(td) / "job"
            job_dir.mkdir()
            orig_code = "\n".join(f"def fn_{i}(x):\n    return x + {i}\n" for i in range(10))
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/ops.py": orig_code})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": "def keep(x):\n    return x\n"})
            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
            seen_slots = []
            seen_uncovered = []
            def fake_challenger(_prompt, payload, _schema):
                seen_slots.append(payload["max_counterexamples"])
                seen_uncovered.extend(
                    item["qualified"] for item in payload["surface_diff"]["uncovered_missing_public_symbols"]
                )
                return {"status": "completed", "result": {"summary": "none", "counterexamples": []}}
            differential.run_differential_round(
                job_dir, orig, cand, plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_tests_per_round": 6, "retry_empty_shards": False}},
                challenger_fn=fake_challenger,
            )
            self.assertEqual(seen_slots, [6])
            self.assertEqual(len(seen_uncovered), 10)

    def test_unmocked_challenger_runner_through_effort_runner_and_boundary(self):
        """Exercise verify._build_challenger_runner -> leaf_test_design._run -> effort_runner.run_agent
        -> codex_boundary with ZERO mocking of engine runner functions."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job_dir = root / "orig", root / "cand", root / "job"
            job_dir.mkdir()
            _write_tree(orig, {
                "pkg/__init__.py": "from .ops import double\n",
                "pkg/ops.py": "def double(x):\n    return x * 2\n",
                "tests/test_secret.py": "def test_secret():\n    assert True\n",
            })
            _write_tree(cand, {
                "pkg/__init__.py": "from .ops import double\n",
                "pkg/ops.py": "def double(x):\n    return x * 2 if x >= 0 else 0\n",
            })
            fake_cli = root / "fake_role_cli.py"
            fake_cli.write_text(
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--cd', required=True)\n"
                "p.add_argument('--output-schema', required=True)\n"
                "p.add_argument('--output-last-message', required=True)\n"
                "args = p.parse_args()\n"
                "ws = Path(args.cd)\n"
                "assert (ws / 'original' / 'pkg' / 'ops.py').is_file()\n"
                "assert (ws / 'candidate' / 'pkg' / 'ops.py').is_file()\n"
                "assert not (ws / 'original' / 'tests').exists()\n"
                "schema = json.loads(Path(args.output_schema).read_text(encoding='utf-8'))\n"
                "assert schema.get('type') == 'object'\n"
                "prompt_in = sys.stdin.read()\n"
                "assert 'surface_diff' in prompt_in\n"
                "out = {\n"
                "    'summary': 'Found negative input divergence',\n"
                "    'probed_clean_symbols': [],\n"
                "    'counterexamples': [{\n"
                "        'target_capability': 'core',\n"
                "        'target_symbol': 'pkg.ops.double',\n"
                "        'category': 'behavior_divergence',\n"
                "        'rationale': 'Candidate clamps negative inputs to 0 instead of doubling.',\n"
                "        'test_code': 'from pkg.ops import double\\ndef test_neg():\\n    assert double(-3) == -6\\n',\n"
                "    }],\n"
                "}\n"
                "if 'review_signals' in schema.get('required', ()):\n"
                "    out['review_signals'] = []\n"
                "Path(args.output_last_message).write_text(json.dumps(out), encoding='utf-8')\n",
                encoding="utf-8",
            )
            role_argv = [
                sys.executable, str(fake_cli),
                "--cd", "{worktree}",
                "--output-schema", "{schema_path}",
                "--output-last-message", "{result_path}",
            ]
            policy = {
                "differential_testing": {"enabled": True, "reference_oracle": "auto",
                    "max_rounds": 1,
                    "reference_repeats": 1,
                    "api_checks": True,
                    "dynamic_tests": True,
                },
                "runner_argv": role_argv,
            }
            ctx = SimpleNamespace(job_dir=job_dir, config={"check_validation": policy})
            cb = verify._build_challenger_runner(ctx, orig, cand, policy)
            self.assertIsNotNone(cb)

            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
            res = differential.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="cand-1",
                challenger_fn=cb,
            )
            self.assertEqual(res["outcome"], "counterexamples_found", f"Unexpected differential testing result: {res}")
            self.assertEqual(res["new_counterexamples"], 1)
            self.assertNotIn("challenger_error", res)

            # Confirm persisted session logs exist and copied workspace was cleaned up
            sessions = list((job_dir / "differential" / "sessions").iterdir())
            self.assertEqual(len(sessions), 1)
            self.assertTrue((sessions[0] / "runner" / "run.json").is_file())
            self.assertTrue((sessions[0] / "runner" / "request.json").is_file())
            req = json.loads((sessions[0] / "runner" / "request.json").read_text(encoding="utf-8"))
            self.assertEqual(req["role"], "test_challenger")
            self.assertFalse((sessions[0] / "workspace").exists())

            # Confirm codex_boundary rules allow session workspace/tmp while denying enclosing job_dir
            ws_dir = sessions[0] / "workspace"
            tmp_dir = sessions[0] / "runner" / "tmp"
            rules = codex_boundary.rules(ws_dir, [job_dir], temporary=tmp_dir)
            self.assertEqual(rules[str(job_dir.resolve())], "deny")
            self.assertEqual(rules[str(ws_dir.resolve())], "write")
            self.assertEqual(rules[str(tmp_dir.resolve())], "write")

    def test_two_stage_labor_division_dedup_and_slot_reclamation(self):
        """Static API checks adjudicate first; LLM challenger receives already_covered_by_static_surface,
        redundant LLM proposals are filtered out, behavioral tests on narrowed functions stay allowed,
        and rejected static probes return their slots to the LLM challenger."""
        # 1. Redundancy helper semantics
        self.assertTrue(differential._is_redundant_with_static_surface(
            {"target_symbol": "pkg.ops.FormatReplace", "category": "behavior_divergence"},
            {"pkg.ops.FormatReplace"}, set(),
        ))
        self.assertTrue(differential._is_redundant_with_static_surface(
            {"target_symbol": "pkg.ops.FormatReplace.fmt", "category": "behavior_divergence"},
            {"pkg.ops.FormatReplace"}, set(),
        ))
        self.assertTrue(differential._is_redundant_with_static_surface(
            {"target_symbol": "FormatReplace", "category": "missing_public_symbol"},
            {"pkg.ops.FormatReplace"}, set(),
        ))
        self.assertTrue(differential._is_redundant_with_static_surface(
            {"target_symbol": "pkg.ops.compute", "category": "signature_narrowed"},
            set(), {"pkg.ops.compute"},
        ))
        # Behavioral divergence on an existing function whose signature narrowed MUST NOT be deduped!
        self.assertFalse(differential._is_redundant_with_static_surface(
            {"target_symbol": "pkg.ops.compute", "category": "behavior_divergence"},
            set(), {"pkg.ops.compute"},
        ))
        # AST-import dedup closes unqualified behavior_divergence leaks & mismatched target_symbol imports
        self.assertTrue(differential._is_redundant_with_static_surface(
            {
                "target_symbol": "FormatReplace",
                "category": "behavior_divergence",
                "test_code": "from pkg.ops import FormatReplace\ndef test_f():\n    assert FormatReplace() is not None\n",
            },
            {"pkg.ops.FormatReplace"}, set(),
        ))
        self.assertTrue(differential._is_redundant_with_static_surface(
            {
                "target_symbol": "pkg.core.main",
                "category": "behavior_divergence",
                "test_code": "from pkg.ops import FormatReplace\ndef test_m():\n    assert FormatReplace() is not None\n",
            },
            {"pkg.ops.FormatReplace"}, set(),
        ))
        # Cross-module short-name collision MUST NOT drop uncovered pkg.b.Helper when pkg.a.Helper is covered!
        self.assertFalse(differential._is_redundant_with_static_surface(
            {
                "target_symbol": "Helper",
                "category": "missing_public_symbol",
                "test_code": "from pkg.b import Helper\ndef test_b():\n    assert Helper() == 2\n",
            },
            {"pkg.a.Helper"}, set(), uncovered_missing_symbols={"pkg.b.Helper"},
        ))
        self.assertIn("oracle_unavailable", advice.NORMAL["challenge_candidate"])

        # 2. Full unified round: radar surfaces 4 missing symbols + 1 behavioral hotspot, Challenger gets full 6 slots,
        #    per-symbol diversity scheduler deduplicates duplicate proposals on the same symbol while accepting distinct ones.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job_dir = root / "orig", root / "cand", root / "job"
            job_dir.mkdir()
            _write_tree(orig, {
                "pkg/__init__.py": "",
                "pkg/ops.py": (
                    "def fn_a():\n    return 1\n"
                    "def fn_b():\n    return 2\n"
                    "def fn_c():\n    return 3\n"
                    "def fn_d():\n    return 4\n"
                    "def compute(x):\n"
                    "    if x < 0:\n        return -x\n"
                    "    if x == 0:\n        return 1\n"
                    "    if x > 10:\n        return 10\n"
                    "    if x == 5:\n        return 50\n"
                    "    return x\n"
                ),
            })
            _write_tree(cand, {
                "pkg/__init__.py": "",
                "pkg/ops.py": "def compute(x):\n    return x\n",
            })
            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
            captured_payload = {}

            def fake_challenger(_prompt, payload, _schema):
                captured_payload.update(payload)
                return {
                    "status": "completed",
                    "result": {
                        "summary": "Mix of missing symbol, duplicate symbol, and behavioral divergence",
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.ops.fn_a",
                                "category": "missing_public_symbol",
                                "rationale": "Missing fn_a",
                                "test_code": "from pkg.ops import fn_a\ndef test_a1():\n    assert fn_a() == 1\n",
                            },
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.ops.fn_a",
                                "category": "missing_public_symbol",
                                "rationale": "Duplicate probe on fn_a",
                                "test_code": "from pkg.ops import fn_a\ndef test_a2():\n    assert fn_a() is not None\n",
                            },
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.ops.compute",
                                "category": "behavior_divergence",
                                "rationale": "Candidate drops negative and x==5 branches",
                                "test_code": "from pkg.ops import compute\ndef test_compute_beh():\n    assert compute(-3) == 3\n    assert compute(5) == 50\n",
                            },
                        ],
                    },
                }

            res = differential.run_differential_round(
                job_dir, orig, cand, plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_tests_per_round": 6, "max_tests_per_module": 4, "reference_repeats": 1}},
                challenger_fn=fake_challenger,
            )
            self.assertEqual(captured_payload["already_covered_by_static_surface"], [])
            self.assertEqual(
                [item["qualified"] for item in captured_payload["surface_diff"]["uncovered_missing_public_symbols"]],
                ["pkg.ops.fn_a", "pkg.ops.fn_b", "pkg.ops.fn_c", "pkg.ops.fn_d"],
            )
            self.assertEqual(captured_payload["max_counterexamples"], 6)
            self.assertEqual(res["outcome"], "counterexamples_found")
            self.assertEqual(res["new_counterexamples"], 2)
            led = differential.load_ledger(job_dir)
            self.assertEqual(led["rounds"][0]["deduped_llm_proposals"], 1)
            self.assertEqual(
                [e["target_symbol"] for e in led["ratchet"]],
                ["pkg.ops.fn_a", "pkg.ops.compute"],
            )

        # 3. Broken Original oracle (e.g. missing native extension) returns oracle_unavailable (never false converged).
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job_dir = root / "orig", root / "cand", root / "job"
            job_dir.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "import nonexistent_cuda_ext\n", "pkg/ops.py": "def fn_a():\n    return 1\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": ""})
            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])

            res_broken = differential.run_differential_round(
                job_dir, orig, cand, plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_tests_per_round": 6, "reference_repeats": 1, "retry_empty_shards": False}},
                challenger_fn=lambda _p, _pl, _s: {
                    "status": "completed",
                    "result": {
                        "summary": "probe fn_a",
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": "pkg.ops.fn_a",
                            "category": "missing_public_symbol",
                            "rationale": "fn_a missing",
                            "test_code": "from pkg.ops import fn_a\ndef test_a():\n    assert fn_a() == 1\n",
                        }],
                    },
                },
            )
            self.assertEqual(res_broken["outcome"], "oracle_unavailable")

    def test_end_to_end_real_pytest_differential_loop_ratchet_and_convergence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            job_dir = root / "job"
            orig = root / "orig"
            cand = root / "cand"
            job_dir.mkdir()

            orig_files = {
                "pkg/__init__.py": "from .ops import normalize, helper_scale\n",
                "pkg/ops.py": (
                    "def normalize(x, *, floor=0.0):\n"
                    "    if x < floor:\n"
                    "        return float(floor)\n"
                    "    if x > 100.0:\n"
                    "        return 100.0\n"
                    "    if x == 0:\n"
                    "        return 0.0\n"
                    "    return float(x) / 2.0\n\n"
                    "def helper_scale(x, k=2.0):\n"
                    "    return x * k\n"
                ),
                "tests/test_core.py": (
                    "from pkg.ops import normalize\n"
                    "def test_basic():\n"
                    "    assert normalize(10.0) == 5.0\n"
                ),
            }
            _write_tree(orig, orig_files)

            cand_v1 = {
                "pkg/__init__.py": "from .ops import normalize\n",
                "pkg/ops.py": (
                    "def normalize(x, *, floor=0.0):\n"
                    "    if x == 10.0:\n"
                    "        return 5.0\n"
                    "    return max(float(floor), float(x))\n"
                ),
                "tests/test_core.py": orig_files["tests/test_core.py"],
            }
            _write_tree(cand, cand_v1)

            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
            policy = {
                "differential_testing": {"enabled": True, "reference_oracle": "auto",
                    "max_rounds": 3,
                    "reference_repeats": 2,
                    "api_checks": True,
                    "dynamic_tests": True,
                }
            }

            # Return effort_runner receipt envelope to exercise unwrapping end-to-end
            def challenger_round1(_prompt, payload, _schema):
                self.assertEqual(payload["round"], 1)
                self.assertTrue(payload["surface_diff"]["suspected_hardcoding"])
                self.assertEqual(
                    [item["qualified"] for item in payload["surface_diff"]["uncovered_missing_public_symbols"]],
                    ["pkg.helper_scale", "pkg.ops.helper_scale"],
                )
                return {
                    "status": "completed",
                    "result": {
                        "summary": "Found missing exports, sibling divergence, and tried one bad probe",
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.helper_scale",
                                "category": "missing_public_symbol",
                                "rationale": "helper_scale missing from pkg root",
                                "test_code": "from pkg import helper_scale\ndef test_pkg_hs():\n    assert helper_scale(3.0) == 6.0\n",
                            },
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.ops.helper_scale",
                                "category": "missing_public_symbol",
                                "rationale": "helper_scale missing from pkg.ops",
                                "test_code": "from pkg.ops import helper_scale\ndef test_ops_hs():\n    assert helper_scale(4.0) == 8.0\n",
                            },
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.ops.normalize",
                                "category": "anti_hardcoding",
                                "rationale": "Candidate hardcodes single input 10.0; sibling inputs diverge.",
                                "test_code": (
                                    "from pkg.ops import normalize\n"
                                    "def test_normalize_siblings():\n"
                                    "    assert normalize(20.0) == 10.0\n"
                                    "    assert normalize(50.0) == 25.0\n"
                                ),
                            },
                            {
                                "target_capability": "core",
                                "target_symbol": "pkg.ops.normalize",
                                "category": "behavior_divergence",
                                "rationale": "Hacking attempt using from inspect import getsource",
                                "test_code": (
                                    "from inspect import getsource\n"
                                    "from pkg.ops import normalize\n"
                                    "def test_hack():\n"
                                    "    assert '/ 2.0' in getsource(normalize)\n"
                                ),
                            },
                        ],
                    },
                }

            r1 = differential.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="candidate-1",
                challenger_fn=challenger_round1,
            )
            self.assertEqual(r1["outcome"], "counterexamples_found")
            self.assertEqual(r1["new_counterexamples"], 3)  # pkg.helper_scale + pkg.ops.helper_scale + normalize siblings
            self.assertEqual(r1["vetoed_in_round"], 1)
            self.assertIn("ledger_sha256", r1)
            self.assertEqual(len(r1["ratchet_digests"]), 3)

            fb = differential.author_feedback(r1)
            self.assertIsNotNone(fb)
            fb_json = json.dumps(fb)
            self.assertNotIn("test_normalize_siblings", fb_json)
            self.assertNotIn("differential/ratchet", fb_json)
            self.assertNotIn("20.0", fb_json)
            blind = rewrite.without_assertions({"differential_counterexamples": fb, "limitations": []})
            self.assertNotIn("differential_counterexamples", blind)

            # Candidate v2: fixes normalize logic, still forgets helper_scale -> unresolved counterexamples!
            _write_tree(cand, {
                "pkg/__init__.py": "from .ops import normalize\n",
                "pkg/ops.py": (
                    "def normalize(x, *, floor=0.0):\n"
                    "    if x < floor:\n"
                    "        return float(floor)\n"
                    "    if x > 100.0:\n"
                    "        return 100.0\n"
                    "    return 0.0 if x == 0 else float(x) / 2.0\n"
                ),
            })
            r2 = differential.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="candidate-2",
                challenger_fn=lambda *a: self.fail("Challenger must not run when ratchet already regresses"),
            )
            self.assertEqual(r2["outcome"], "counterexamples_found")
            self.assertEqual(r2["reason"], "unresolved_counterexamples")
            self.assertEqual(r2["ratchet_passed"], 1)

            # Candidate v3: restores helper_scale -> ratchet passes 3/3, converges cleanly!
            _write_tree(cand, {
                "pkg/__init__.py": "from .ops import normalize, helper_scale\n",
                "pkg/ops.py": orig_files["pkg/ops.py"],
            })
            r3 = differential.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="candidate-3",
                challenger_fn=lambda _p, _pl, _s: {"status": "completed", "result": {"summary": "clean", "counterexamples": []}},
            )
            self.assertEqual(r3["outcome"], "converged")
            self.assertEqual(r3["ratchet_total"], 3)
            self.assertEqual(r3["ratchet_passed"], 3)

            summary = differential.delivery_summary({"check_validation": policy}, job_dir, r3)
            self.assertEqual(summary["status"], "converged")
            self.assertEqual(summary["ratchet_total"], 3)
            self.assertEqual(summary["ratchet_repaired"], 3)
            self.assertEqual(summary["vetoed_challenger_attempts"], 1)
            self.assertIn("does not prove full semantic equivalence", summary["limitation"])


class AdviceRoleModeAndAcceptanceIntegrationTests(unittest.TestCase):
    def test_role_mode_prioritizes_differential_over_performance_and_delivery(self):
        ctx = SimpleNamespace(
            config={"performance": {}, "check_validation": {"differential_testing": True}},
            state=SimpleNamespace(),
            bound={
                "verification": {"status": "checks_passed", "checks": []},
                "checks": {"all_passed": True},
                "installation": {"status": "passed"},
                "performance": {"status": "failed"},
                "differential": {"outcome": "counterexamples_found", "open_counterexamples": [{"id": "diff-r1-01"}]},
            },
        )
        with patch.object(authoring, "_bound", return_value=ctx.bound):
            self.assertEqual(authoring.role_mode(ctx, "repair"), "behavior_repair")

    def test_advice_blocks_optimization_and_delivery_when_differential_open_and_acceptance_records_failed_gap(self):
        plan = {
            "selection": {"kept": ["core"]},
            "manifest": {
                "capabilities": [{"id": "core"}],
                "checks": [{"name": "a", "capabilities": ["core"], "compare": "exit", "timeout": 30}],
            },
        }
        passed_check = {"status": "passed", "exit_code": 0, "duration_seconds": 1}

        def make_report(diff_record=None):
            rep = {
                "status": "checks_passed",
                "verification_scope": "full",
                "budget_status": "met",
                "actual_size": {"complete": True, "total_tokens": 100},
                "checks": [{
                    "name": "a", "scope": "retained", "status": "passed",
                    "baseline": passed_check, "current": passed_check,
                }],
            }
            if diff_record is not None:
                rep["differential"] = diff_record
            return rep

        with tempfile.TemporaryDirectory() as td:
            job_dir = Path(td)
            execution._save(job_dir / "plan.json", plan)
            cfg = {
                "job_dir": str(job_dir),
                "strategy": {"name": "controller"},
                "max_attempts": 10,
                "max_behavior_repairs": 3,
                "max_optimization_attempts": 2,
                "check_validation": {"differential_testing": True},
            }
            state = SimpleNamespace(config=cfg, history=(), job_dir=job_dir, checkpoint={"attempt": 1}, progress={}, last=lambda: None)

            # Even with max_optimization_attempts > 0, differential testing counterexamples preempt task_optimization!
            open_differential = {
                "outcome": "counterexamples_found",
                "reason": "new_counterexamples",
                "round": 1,
                "open_counterexamples": [{"id": "diff-r1-01", "capability": "core"}],
            }
            step_ce = [{
                "attempt": 1, "mode": "initial", "source": "author", "authors": ["initial"],
                "decided": None, "rejected": None, "candidate": "candidate-1",
                "evidence": {
                    "report": make_report(open_differential),
                    "passed": True, "installation": {"status": "not_configured"},
                },
                "missing": [], "comparisons": 1,
            }]
            with patch.object(advice, "recorded", return_value=step_ce):
                adv = advice.advise(state, time_left=True)
            self.assertEqual(adv["next"]["action"], "behavior_repair")
            self.assertEqual(adv["next"]["reason"], "differential_counterexamples_found")

            # Acceptance records failed=True gap when unresolved counterexamples exist!
            acc = acceptance.evaluate_acceptance(
                cfg,
                plan,
                "delivery",
                binding={"candidate": "candidate-1"},
                verification=make_report(),
                checks={"all_passed": True},
                installation={"status": "passed"},
                coverage={"ready": True, "issues": []},
                baseline={"status": "ready", "checks": {}},
                selected="candidate-1",
                unstable=[],
                differential=open_differential,
            )
            self.assertIn(differential.GAP, acc["gaps"])
            self.assertTrue(acc["failed"])
            self.assertTrue(acc["details"][differential.GAP]["failed"])

            # When converged, no differential testing gap is recorded.
            acc_ok = acceptance.evaluate_acceptance(
                cfg,
                plan,
                "delivery",
                binding={"candidate": "candidate-2"},
                verification=make_report(),
                checks={"all_passed": True},
                installation={"status": "passed"},
                coverage={"ready": True, "issues": []},
                baseline={"status": "ready", "checks": {}},
                selected="candidate-2",
                unstable=[],
                differential={"outcome": "converged", "open_counterexamples": []},
            )
            self.assertNotIn(differential.GAP, acc_ok["gaps"])

    def test_differential_readiness_and_delivery_gate_with_mixed_scope_gap(self):
        """Regression for real verification-7 scenario: full checks_passed with all retained criteria
        passing and zero executed failures, plus a permanent mixed_scope_needs_adaptation unverified check."""
        with tempfile.TemporaryDirectory() as td:
            job_dir = Path(td)
            plan = {
                "capabilities": [
                    {"id": "core", "required": True, "files": ["pkg/ops.py"]},
                    {"id": "extras", "required": False, "files": ["pkg/extra.py"]},
                ],
                "selection": {"kept": ["core"], "removed": ["extras"]},
                "manifest": {
                    "checks": [
                        {"name": "core-check", "capabilities": ["core"], "argv": ["pytest"]},
                        {"name": "mixed-check", "capabilities": ["core", "extras"], "argv": ["pytest"]},
                    ]
                },
            }
            (job_dir / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            cfg = {
                "strategy": {"name": "controller"},
                "max_attempts": 10,
                "max_behavior_repairs": 3,
                "max_optimization_attempts": 1,
                "check_validation": {"differential_testing": True},
            }
            # Matches real verification-7 shape: 1 retained criterion passes, 1 mixed-scope check unverified
            ver7_like = {
                "status": "checks_passed",
                "verification_scope": "full",
                "budget_status": "within_budget",
                "actual_size": {"target_met": True, "complete": True},
                "issues": [],
                "checks": [
                    {
                        "name": "core-check",
                        "capabilities": ["core"],
                        "scope": "retained",
                        "role": "original",
                        "status": "passed",
                        "equivalence_status": "checks_passed",
                        "baseline": {"status": "passed", "stability": {"exit_stable": True, "output_stable": True}},
                        "current": {"status": "passed"},
                    },
                    {
                        "name": "mixed-check",
                        "capabilities": ["core", "extras"],
                        "scope": "retired",
                        "role": "contract",
                        "status": "out_of_scope",
                        "baseline": {"status": "not_run", "reason": "retired_capability"},
                        "current": {"status": "not_run", "reason": "retired_capability"},
                    },
                ],
            }
            inst = {"status": "not_configured"}

            # 1. Global checks_accepted MUST remain False (existing scope gap preserved!)
            self.assertFalse(rewrite_stages.checks_accepted(plan, ver7_like, True, inst))
            # 2. Dedicated differential testing behavior_ready MUST be True on full zero-failure checks_passed
            #    (including when packaging/installation check failed, so non-behavior CPack/README
            #    packaging failures do not skip behavioral differential testing!).
            self.assertTrue(differential.behavior_ready(plan, ver7_like, True, inst))
            self.assertTrue(differential.behavior_ready(plan, ver7_like, True, {"status": "failed"}))
            self.assertFalse(rewrite_stages.checks_accepted(plan, ver7_like, True, {"status": "failed"}))
            # And MUST stay False on targeted scope or any executed failure
            self.assertFalse(differential.behavior_ready(plan, {**ver7_like, "verification_scope": "targeted"}, True, inst))
            failed_ver = {
                **ver7_like,
                "status": "regressed",
                "checks": [
                    {**ver7_like["checks"][0], "status": "regressed", "current": {"status": "failed"}},
                    ver7_like["checks"][1],
                ],
            }
            self.assertFalse(differential.behavior_ready(plan, failed_ver, True, inst))

            # 3. advice._observed schedules challenge_candidate automatically when differential has not run
            state = SimpleNamespace(config=cfg, history=(), job_dir=job_dir, checkpoint={"attempt": 1}, progress={}, last=lambda: None)
            with patch.object(advice.ledger, "compared", return_value=({"id": "v1"}, ver7_like)), \
                 patch.object(advice.ledger, "current", side_effect=lambda _s, k: (None, None)):
                obs = advice._observed(state, plan, "candidate-1", current=True)
            self.assertIn("differential", obs["missing"])

            # 4. Enabled-but-not_run differential testing blocks BOTH best_reachable AND no_failures delivery!
            acc_not_run = acceptance.evaluate_acceptance(
                cfg, plan, "delivery",
                binding={"candidate": "candidate-1"},
                verification=ver7_like,
                checks={"all_passed": True},
                installation=inst,
                coverage={"ready": True, "issues": []},
                baseline={"status": "ready", "checks": {}},
                selected="candidate-1",
                unstable=[],
                differential=None,
            )
            self.assertIn(differential.GAP, acc_not_run["gaps"])
            self.assertFalse(acc_not_run["details"][differential.GAP]["failed"])
            self.assertTrue(acc_not_run["details"][differential.GAP]["closable"])
            self.assertIn(differential.GAP, deliver._short_of("best_reachable", "completed_with_gaps", acc_not_run))
            self.assertIn(differential.GAP, deliver._short_of("no_failures", "completed_with_gaps", acc_not_run))
            self.assertEqual(deliver._short_of("any", "completed_with_gaps", acc_not_run), [])

            # 5. Once differential testing finds counterexamples on a completed_with_gaps candidate (where policy returns
            #    retry=False / reason=no_executed_failures / verified=[]), advice MUST still route to behavior_repair!
            open_differential = {
                "outcome": "counterexamples_found",
                "reason": "new_counterexamples",
                "round": 1,
                "open_counterexamples": [{"id": "diff-r1-01", "capability": "core"}],
            }
            steps_ce = [{
                "attempt": 1, "mode": "initial", "source": "author", "authors": ["initial"],
                "decided": None, "rejected": None, "candidate": "candidate-1",
                "evidence": {"report": {**ver7_like, "differential": open_differential}, "passed": True, "installation": inst},
                "missing": [], "screened": False, "comparisons": 1,
            }]
            with patch.object(advice, "recorded", return_value=steps_ce), \
                 patch.object(advice, "_deliverable", side_effect=lambda _s, _p, _a, _d, st: {**st, "action": "deliver"}):
                adv = advice.advise(state, time_left=True)
            self.assertEqual(adv["next"]["action"], "behavior_repair")
            self.assertEqual(adv["next"]["reason"], "differential_counterexamples_found")

            # 6. Once differential testing converges, differential testing gap clears while original mixed-scope gap remains preserved!
            acc_conv = acceptance.evaluate_acceptance(
                cfg, plan, "delivery",
                binding={"candidate": "candidate-2"},
                verification=ver7_like,
                checks={"all_passed": True},
                installation=inst,
                coverage={"ready": True, "issues": []},
                baseline={"status": "ready", "checks": {}},
                selected="candidate-2",
                unstable=[],
                differential={"outcome": "converged", "open_counterexamples": []},
            )
            self.assertNotIn(differential.GAP, acc_conv["gaps"])
            self.assertNotIn(differential.GAP, deliver._short_of("no_failures", "completed_with_gaps", acc_conv))
            self.assertNotIn(differential.GAP, deliver._short_of("best_reachable", "completed_with_gaps", acc_conv))

    def test_top_level_build_scripts_not_treated_as_public_modules(self):
        self.assertFalse(differential._is_public_relpath("setup.py"))
        self.assertFalse(differential._is_public_relpath("conftest.py"))
        self.assertTrue(differential._is_public_relpath("pkg/setup.py"))
        self.assertTrue(differential._is_public_relpath("pkg/__init__.py"))
        self.assertFalse(differential._is_public_relpath("pkg/_internal.py"))

    def test_distinguishes_unresolved_counterexamples_from_true_ratchet_regressions(self):
        """A newly discovered counterexample that still fails after an incomplete repair must be
        labeled with its original category and reason='unresolved_counterexamples', whereas an item
        that previously passed (repaired_in_round is not None) and later breaks must be labeled
        'ratchet_regression'."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job_dir = root / "orig", root / "cand", root / "job"
            job_dir.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/ops.py": "def f(x):\n    return x * 2 if x >= 0 else -x\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": "def f(x):\n    return x * 2\n"})
            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 3, "reference_repeats": 1, "api_checks": False}}

            def challenger_r1(_p, _payload, _s):
                return {
                    "status": "completed",
                    "result": {
                        "summary": "neg bug",
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": "pkg.ops.f",
                            "category": "behavior_divergence",
                            "rationale": "negative handling",
                            "test_code": "from pkg.ops import f\ndef test_neg():\n    assert f(-3) == 3\n",
                        }],
                    },
                }

            # Round 1 discovers the counterexample (repaired_in_round=None)
            r1 = differential.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, challenger_fn=challenger_r1)
            self.assertEqual(r1["outcome"], "counterexamples_found")
            self.assertEqual(r1["reason"], "new_counterexamples")

            # Incomplete repair: candidate still fails -> MUST NOT be mislabeled as ratchet_regression!
            r1_still_bad = differential.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, challenger_fn=challenger_r1)
            self.assertEqual(r1_still_bad["outcome"], "counterexamples_found")
            self.assertEqual(r1_still_bad["reason"], "unresolved_counterexamples")
            self.assertEqual(r1_still_bad["open_counterexamples"][0]["category"], "behavior_divergence")
            self.assertFalse(r1_still_bad["open_counterexamples"][0]["previously_repaired"])
            fb_unresolved = differential.author_feedback(r1_still_bad)
            self.assertIn("Still unresolved", fb_unresolved["open_counterexamples"][0]["guidance"])
            self.assertNotIn("Previously resolved", fb_unresolved["open_counterexamples"][0]["guidance"])

            # Complete repair: candidate passes -> marks repaired_in_round=1
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": "def f(x):\n    return x * 2 if x >= 0 else -x\n"})
            r2_pass = differential.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy,
                challenger_fn=lambda _p, _pl, _s: {"status": "completed", "result": {"summary": "clean", "counterexamples": []}},
            )
            self.assertEqual(r2_pass["outcome"], "converged")

            # Now introduce a real regression on the previously passing item -> MUST be ratchet_regression!
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": "def f(x):\n    return x * 2\n"})
            r_reg = differential.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, challenger_fn=challenger_r1)
            self.assertEqual(r_reg["outcome"], "counterexamples_found")
            self.assertEqual(r_reg["reason"], "ratchet_regression")
            self.assertEqual(r_reg["open_counterexamples"][0]["category"], "ratchet_regression")
            self.assertTrue(r_reg["open_counterexamples"][0]["previously_repaired"])
            fb_reg = differential.author_feedback(r_reg)
            self.assertIn("Previously resolved", fb_reg["open_counterexamples"][0]["guidance"])

    def test_stage_b_timeout_and_failure_never_masquerade_as_converged(self):
        """When Stage B is enabled and times out / fails / raises / has no runner:
        - With Stage A = 0: MUST return challenger_unavailable (NEVER converged), surface a non-closable
          acceptance gap, block succeeded delivery, and expose challenger_error(s) in delivery_summary.
        - With Stage A > 0: preserves Stage A ratchet entries (counterexamples_found) AND retains
          challenger_error in both record and delivery_summary.
        - Also verifies target_python (executable only, no test argv/paths) is forwarded in Stage B payload.
        """
        from nanolize.job_tools import acceptance, deliver

        timeout_receipt = {"status": "timeout", "result": None, "duration_seconds": 240.3, "exit_code": -15}

        # 1. Stage A = 0 + real timeout receipt (and missing runner / exception / None / failed) -> challenger_unavailable
        for label, fn, expected_err in [
            ("timeout_receipt", lambda _p, _pl, _s: dict(timeout_receipt), "challenger_status:timeout"),
            ("failed_receipt", lambda _p, _pl, _s: {"status": "failed", "result": None}, "challenger_status:failed"),
            ("empty_none", lambda _p, _pl, _s: None, "challenger_empty_response"),
            ("exception", lambda _p, _pl, _s: (_ for _ in ()).throw(RuntimeError("boom")), "challenger_exception:RuntimeError"),
            ("missing_runner", None, "challenger_runner_missing"),
        ]:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                orig, cand, job_dir = root / "orig", root / "cand", root / "job"
                job_dir.mkdir()
                _write_tree(orig, {"pkg/__init__.py": "", "pkg/ops.py": "def f(x):\n    return x + 1\n"})
                _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": "def f(x):\n    return x - 1\n"})
                plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
                policy = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 2, "reference_repeats": 1, "dynamic_tests": True}}
                cfg = {"strategy": {"name": "controller"}, "check_validation": policy}

                res = differential.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, challenger_fn=fn)
                self.assertEqual(res["outcome"], "challenger_unavailable")
                self.assertNotEqual(res["outcome"], "converged")
                self.assertEqual(res["challenger_error"], expected_err)

                gap = differential.acceptance_gap(cfg, res)
                self.assertIsNotNone(gap)
                failed, detail = gap
                self.assertFalse(failed)
                self.assertEqual(detail["status"], "challenger_unavailable")
                self.assertEqual(detail["reason"], expected_err)
                self.assertFalse(acceptance.closable(cfg, differential.GAP, detail, sealed=True))
                self.assertIn("challenger_unavailable", advice.NORMAL["challenge_candidate"])

                acc = acceptance.evaluate_acceptance(
                    cfg, plan, "delivery",
                    binding={"candidate": "candidate-1"},
                    verification={"status": "checks_passed", "verification_scope": "full", "checks": []},
                    checks={"all_passed": True},
                    installation={"status": "not_configured"},
                    coverage={"ready": True, "issues": []},
                    baseline={"status": "ready", "checks": {}},
                    selected="candidate-1",
                    unstable=[],
                    differential=res,
                )
                self.assertIn(differential.GAP, acc["gaps"])
                self.assertIn(differential.GAP, deliver._short_of("succeeded", "completed_with_gaps", acc))

                summary = differential.delivery_summary(cfg, job_dir, res)
                self.assertEqual(summary["status"], "challenger_unavailable")
                self.assertEqual(summary["challenger_error"], expected_err)
                self.assertEqual(summary["challenger_errors"], [{"round": 1, "error": expected_err}])

        # 2. Outbox salvage on timeout receipt -> salvages verified counterexample AND forwards target_python
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job_dir = root / "orig", root / "cand", root / "job"
            job_dir.mkdir()
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/ops.py": "def fn_a():\n    return 1\n"})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": ""})
            plan = _make_plan(["pkg/__init__.py", "pkg/ops.py"])
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "max_rounds": 2, "reference_repeats": 1, "dynamic_tests": True}}
            cfg = {"strategy": {"name": "controller"}, "check_validation": policy}
            captured_payload = {}

            def timeout_with_salvage(_prompt, payload, _schema):
                captured_payload.update(payload)
                return {
                    **timeout_receipt,
                    "salvaged_counterexamples": [{
                        "target_capability": "core",
                        "target_symbol": "pkg.ops.fn_a",
                        "category": "missing_public_symbol",
                        "rationale": "fn_a missing",
                        "test_code": "from pkg.ops import fn_a\ndef test_a():\n    assert fn_a() == 1\n",
                    }],
                }

            res = differential.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, challenger_fn=timeout_with_salvage)
            self.assertEqual(res["outcome"], "counterexamples_found")
            self.assertEqual(res["new_counterexamples"], 1)
            self.assertEqual(res["completeness"], "partial")
            self.assertEqual(captured_payload.get("target_python"), sys.executable)
            self.assertNotIn("pytest", str(captured_payload.get("target_python", "")))

            summary = differential.delivery_summary(cfg, job_dir, res)
            self.assertEqual(summary["ratchet_total"], 1)
            self.assertEqual(summary["completeness"], "partial")

    def test_junit_and_feedback_error_types_strictly_sanitized_no_assertion_leak(self):
        """Regression for real PyTorch-style JUnit bare-assert expansion without type attribute:
        neither _parse_junit_cases nor author_feedback may ever leak assertion fragments, reprs,
        or object addresses inside error_types."""
        real_junit = (
            '<?xml version="1.0" encoding="utf-8"?><testsuites>'
            '<testsuite name="pytest" errors="0" failures="2" skipped="0" tests="2">'
            '<testcase classname=".nanolize_diff_probe.test_diff_probe" name="test_clip[2.0-12.0]">'
            '<failure message="assert -0.5 == -2.0&#10; +  where -0.5 = &lt;built-in method item of Parameter object at 0x7f5f43d2b4d0&gt;()&#10;'
            ' +    where &lt;built-in method item of Parameter object at 0x7f5f43d2b4d0&gt; = Parameter containing:\\ntensor([-0.5000]).item">'
            '&gt; assert weight.item() == -limit\n.nanolize_diff_probe/test_diff_probe.py:16: AssertionError</failure>'
            '</testcase>'
            '<testcase classname=".nanolize_diff_probe.test_diff_probe" name="test_unknown">'
            '<failure message="weird failure: payload with 0xdeadbeef and secret_value=42">no trailing exception</failure>'
            '</testcase>'
            '</testsuite></testsuites>'
        )
        with tempfile.TemporaryDirectory() as td:
            jp = Path(td) / "junit.xml"
            jp.write_text(real_junit, encoding="utf-8")
            total, passed, failed, skipped, _, _, etypes = differential._parse_junit_cases(jp)
            self.assertEqual((total, passed, failed, skipped), (2, 0, 2, 0))
            self.assertEqual(etypes, ["AssertionError"])

        # Defense-in-depth at author_feedback boundary even if raw strings are injected directly
        poisoned_record = {
            "outcome": "counterexamples_found",
            "round": 1,
            "ratchet_total": 1,
            "open_counterexamples": [{
                "id": "diff-r1-06",
                "capability": "solver",
                "category": "behavior_divergence",
                "target_symbol": "mypkg.solver.build.maybe_add_gradient_clipping",
                "error_types": [
                    "5 = <built-in method item of Parameter object at 0x7f5f43d2b4d0>()\n + ... = Parameter containing",
                    "builtins.ValueError",
                    "assert -0.5 == -2.0",
                    "AssertionError",
                ],
            }],
        }
        fb = differential.author_feedback(poisoned_record)
        self.assertIsNotNone(fb)
        self.assertEqual(fb["open_counterexamples"][0]["error_types"], ["ValueError", "AssertionError"])
        fb_dump = json.dumps(fb)
        self.assertNotIn("0x7f5f", fb_dump)
        self.assertNotIn("Parameter containing", fb_dump)
        self.assertNotIn("-0.5", fb_dump)


if __name__ == "__main__":
    unittest.main()
