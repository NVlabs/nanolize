# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit and live OpenTofu/Terraform tests for native HCL2 white-box differential testing."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import tempfile
import unittest

from nanolize import (
    differential_adapters,
    differential_codegraph,
    differential_terraform,
    differential_testing,
    ref_oracle_multilang,
)

TOFU_BIN = shutil.which("tofu") or shutil.which("terraform")


class TerraformDifferentialUnitTests(unittest.TestCase):
    def test_hcl_lexer_handles_nested_interpolations_escaped_dollars_and_heredocs(self):
        src = (
            '# Top comment with local.fake and file("/etc/passwd")\n'
            'variable "prefix" {\n'
            '  type    = string\n'
            '  default = "p-${replace(var.env, "_", "-")}-$${local.not_real}"\n'
            "}\n"
            'output "policy" {\n'
            "  value = <<-EOT\n"
            '    local.inside_heredoc_is_literal = file("ignored")\n'
            "  EOT\n"
            "}\n"
        )
        masked = differential_terraform.mask_hcl_source(src, mask_literals=True)
        self.assertEqual(src.count("\n"), masked.count("\n"))
        self.assertNotIn("local.fake", masked)
        self.assertNotIn("local.not_real", masked)
        self.assertNotIn("local.inside_heredoc_is_literal", masked)
        self.assertIn("var.env", masked)

        blocks = differential_terraform.iter_top_level_hcl_blocks(src)
        self.assertEqual([(b["kind"], b["labels"]) for b in blocks], [("variable", ["prefix"]), ("output", ["policy"])])

    def test_stage_a_surface_diff_and_codegraph_module_alignment(self):
        adapter = differential_adapters.get_adapter("terraform")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            good_cand = base / "good_cand"
            bad_cand = base / "bad_cand"
            for p in (orig, good_cand, bad_cand):
                p.mkdir()

            (orig / "variables.tf").write_text(
                'variable "prefix" {\n  type = string\n}\n'
                'variable "env" {\n  type = string\n  default = "dev"\n'
                '  validation {\n    condition = length(var.env) > 0\n    error_message = "bad"\n  }\n}\n'
                'variable "tags" {\n  type = map(string)\n  default = {}\n}\n',
                encoding="utf-8",
            )
            (orig / "outputs.tf").write_text(
                'output "bucket_name" {\n  value = "${var.prefix}-${var.env}"\n}\n'
                'output "secret_arn" {\n  value = var.prefix\n  sensitive = true\n}\n',
                encoding="utf-8",
            )

            # Consolidated clean single-file candidate (`variables.tf` + `outputs.tf` -> `main.tf`).
            (good_cand / "main.tf").write_text(
                (orig / "variables.tf").read_text(encoding="utf-8")
                + "\n"
                + (orig / "outputs.tf").read_text(encoding="utf-8"),
                encoding="utf-8",
            )

            # Regressed candidate: dropped `tags`, removed default & validation from `env`, dropped `sensitive` on `secret_arn`.
            (bad_cand / "main.tf").write_text(
                'variable "prefix" {\n  type = string\n}\n'
                'variable "env" {\n  type = string\n}\n'
                'output "bucket_name" {\n  value = "${var.prefix}-${var.env}"\n}\n'
                'output "secret_arn" {\n  value = var.prefix\n}\n',
                encoding="utf-8",
            )

            plan = {
                "files": ["variables.tf", "outputs.tf"],
                "capabilities": [{"id": "core", "files": ["variables.tf", "outputs.tf"]}],
                "selection": {"kept": ["core"]},
            }
            clean_diff = adapter.scan_surface_diff(orig, good_cand, plan=plan)
            self.assertEqual(clean_diff["missing_public_symbols"], [])
            self.assertEqual(clean_diff["narrowed_signatures"], [])
            self.assertEqual(clean_diff["branch_reductions"], [])

            # Codegraph aligns `outputs.tf:output.bucket_name` with consolidated `main.tf:output.bucket_name`!
            align_res = differential_codegraph.align_dual_repo_call_cones(orig, good_cand, plan, base / "cg_state")
            aligned_qnames = {c.cand_entry.qualified_name for c in align_res["aligned_cones"]}
            self.assertIn("output.bucket_name", aligned_qnames)
            self.assertIn("variable.env", aligned_qnames)

            bad_diff = adapter.scan_surface_diff(orig, bad_cand, plan=plan)
            self.assertEqual([x["symbol"] for x in bad_diff["missing_public_symbols"]], ["variable.tags"])
            narrowed_syms = {x["qualified"] for x in bad_diff["narrowed_signatures"]}
            self.assertIn("variable.env", narrowed_syms)
            self.assertIn("output.secret_arn", narrowed_syms)
            self.assertEqual([x["qualified"] for x in bad_diff["branch_reductions"]], ["variable.env"])

    def test_gate1_veto_blocks_apply_private_locals_and_file_io(self):
        adapter = differential_adapters.get_adapter("terraform")

        # 1) `command = apply` must be vetoed.
        bad_apply = (
            'run "r1" {\n'
            "  command = apply\n"
            '  assert {\n    condition = output.x == "a"\n    error_message = "bad"\n  }\n'
            "}\n"
        )
        c1, _, r1 = adapter.veto_and_salvage(bad_apply, set())
        self.assertIsNone(c1)
        self.assertIn("apply_command_forbidden", r1)

        # 2) Private `local.*` reference must be vetoed.
        bad_local = (
            'run "r1" {\n'
            "  command = plan\n"
            '  assert {\n    condition = local.internal_name == "a"\n    error_message = "bad"\n  }\n'
            "}\n"
        )
        c2, _, r2 = adapter.veto_and_salvage(bad_local, set())
        self.assertIsNone(c2)
        self.assertIn("private_local_access", r2)

        # 3) `file(...)` filesystem read must be vetoed even inside `${...}` string interpolation!
        bad_file = (
            'run "r1" {\n'
            "  command = plan\n"
            '  assert {\n    condition = output.x == "${file("main.tf")}"\n    error_message = "bad"\n  }\n'
            "}\n"
        )
        c3, _, r3 = adapter.veto_and_salvage(bad_file, set())
        self.assertIsNone(c3)
        self.assertIn("forbidden_hcl_io", r3)

        # 4) Valid `ro_check` plan probe passes Gate 1 under `twin_oracle_mode='on'`.
        good_ro = (
            'mock_provider "aws" {}\n'
            'run "r1" {\n'
            "  command = plan\n"
            '  variables {\n    prefix = "my-app"\n  }\n'
            '  ro_check("integration_name", output.storage_integration_name)\n'
            "}\n"
        )
        c4, _, r4 = adapter.veto_and_salvage(good_ro, set(), twin_oracle_mode="on")
        self.assertEqual(r4, [])
        self.assertEqual(c4, good_ro)
        self.assertTrue(ref_oracle_multilang.uses_ref_oracle("terraform", good_ro))
        self.assertIsInstance(adapter, differential_adapters.DifferentialLanguageAdapter)

        # 5) Multi-run probe salvages clean `run` block when sibling `run` touches `local.*` or omits `command = plan`.
        mixed_runs = (
            'run "clean_case" {\n'
            "  command = plan\n"
            '  variables {\n    prefix = "ok"\n  }\n'
            '  ro_check("out_x", output.x)\n'
            "}\n"
            'run "leaky_case" {\n'
            "  command = plan\n"
            '  assert {\n    condition = local.secret == "a"\n    error_message = "bad"\n  }\n'
            "}\n"
        )
        c5, dropped5, r5 = adapter.veto_and_salvage(mixed_runs, set(), twin_oracle_mode="on")
        self.assertEqual(r5, [])
        self.assertEqual(dropped5, ["leaky_case"])
        self.assertIn('run "clean_case"', c5)
        self.assertNotIn('run "leaky_case"', c5)


@unittest.skipUnless(TOFU_BIN is not None, "tofu or terraform CLI not installed")
class TerraformDifferentialLiveTests(unittest.TestCase):
    def test_live_terraform_round_ref_oracle_sealing_guard_and_batch_ratchet(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            bad_cand = base / "bad_cand"
            repaired_cand = base / "repaired_cand"
            job = base / "job"
            for p in (orig, bad_cand, repaired_cand, job):
                p.mkdir()

            # Upstream module: normalizes `-` -> `_` in integration_name, has an upstream bug allowing empty prefix (`""`).
            (orig / "variables.tf").write_text(
                'variable "prefix" {\n  type = string\n}\n'
                'variable "env" {\n  type    = string\n  default = "dev"\n}\n',
                encoding="utf-8",
            )
            (orig / "outputs.tf").write_text(
                "locals {\n"
                '  clean_prefix = upper(replace(var.prefix, "-", "_"))\n'
                "}\n"
                'output "integration_meta" {\n'
                "  value = {\n"
                '    name   = "${local.clean_prefix}_INTEGRATION"\n'
                '    bucket = "${var.prefix}-${var.env}-bkt"\n'
                "  }\n"
                "}\n"
                'output "secret_token" {\n'
                '  value     = "${local.clean_prefix}:secret"\n'
                "  sensitive = true\n"
                "}\n",
                encoding="utf-8",
            )

            # Candidate draft: consolidated into `main.tf` AND added input validation rejecting empty `prefix = ""` (positive improvement!),
            # BUT regressed hyphen-to-underscore normalization (`upper(var.prefix)` instead of `upper(replace(var.prefix, "-", "_"))`)!
            bad_main = (
                'variable "prefix" {\n'
                "  type = string\n"
                "  validation {\n"
                '    condition     = length(trimspace(var.prefix)) > 0\n'
                '    error_message = "prefix must be non-empty"\n'
                "  }\n"
                "}\n"
                'variable "env" {\n  type    = string\n  default = "dev"\n}\n'
                'output "integration_meta" {\n'
                "  value = {\n"
                '    name   = "${upper(var.prefix)}_INTEGRATION"\n'
                '    bucket = "${var.prefix}-${var.env}-bkt"\n'
                "  }\n"
                "}\n"
                'output "secret_token" {\n'
                '  value     = "${upper(var.prefix)}:secret"\n'
                "  sensitive = true\n"
                "}\n"
            )
            (bad_cand / "main.tf").write_text(bad_main, encoding="utf-8")
            (repaired_cand / "main.tf").write_text(
                bad_main.replace("upper(var.prefix)", 'upper(replace(var.prefix, "-", "_"))'),
                encoding="utf-8",
            )

            plan = {
                "files": ["variables.tf", "outputs.tf"],
                "capabilities": [{"id": "core", "files": ["variables.tf", "outputs.tf"]}],
                "selection": {"kept": ["core"]},
                "manifest": {"checks": [{"name": "tofu_test", "argv": [TOFU_BIN, "test", "-json"]}]},
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "language": "auto",
                    "reference_oracle": "on",
                    "reference_repeats": 1,
                    "review_invariants": True,
                    "max_rounds": 2,
                }
            }

            ro_probe = (
                'run "hyphen_prefix_normalization" {\n'
                "  command = plan\n"
                "  variables {\n"
                '    prefix = "my-team"\n'
                "  }\n"
                '  ro_check("meta", output.integration_meta)\n'
                '  ro_check("secret", output.secret_token)\n'
                "}\n"
            )
            guard_probe = (
                'run "reject_blank_prefix" {\n'
                "  command = plan\n"
                "  variables {\n"
                '    prefix = "   "\n'
                "  }\n"
                "  expect_failures = [var.prefix]\n"
                "}\n"
            )

            r1 = differential_testing.run_differential_round(
                job,
                orig,
                bad_cand,
                plan=plan,
                policy=policy,
                candidate_id="cand-1",
                challenger_fn=lambda _prompt, payload, _schema: {
                    "status": "completed",
                    "command_executions": 2,
                    "runtime_command_executions": 2,
                    "result": {
                        "summary": "hyphen normalization regression + blank prefix validation guard",
                        "probed_clean_symbols": [],
                        "review_signals": [
                            {
                                "target_symbol": "variable.prefix",
                                "kind": "possible_improvement",
                                "property": "protocol",
                                "guard_test_code": guard_probe,
                            }
                        ],
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": "output.integration_meta",
                                "category": "behavior_divergence",
                                "rationale": "hyphenated prefix was not normalized to underscores",
                                "test_code": ro_probe,
                            }
                        ],
                    },
                },
            )
            self.assertEqual(r1["language"], "terraform")
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_counterexamples"], 1)
            self.assertEqual(r1["ratchet_total"], 2)  # 1 ordinary + 1 improvement guard

            # Verify sealed ratchet file is 100% pure standalone HCL (zero `ro_check` macros remaining!).
            ledger = differential_testing.load_ledger(job)
            ord_entry = next(e for e in ledger["ratchet"] if not e.get("preserved_candidate_fix"))
            sealed_hcl = (job / ord_entry["file"]).read_text(encoding="utf-8")
            self.assertNotIn("ro_check", sealed_hcl)
            self.assertIn("base64decode(", sealed_hcl)

            # Verify adapter-omitted `verify_ratchet` (both batch and isolated) rejects `bad_cand` (1/2) and passes `repaired_cand` (2/2)!
            scratch = base / "scratch"
            scratch.mkdir()
            bad_rep = differential_testing.verify_ratchet(
                job, bad_cand, ledger, batch_ratchet=True, plan=plan, policy=policy, scratch_dir=scratch
            )
            self.assertTrue(bad_rep["batch_used"])
            self.assertEqual(bad_rep["ordinary_passed"], 0)
            self.assertEqual(bad_rep["passed"], 1)  # guard passed, ordinary failed

            good_rep = differential_testing.verify_ratchet(
                job, repaired_cand, ledger, batch_ratchet=True, plan=plan, policy=policy, scratch_dir=scratch
            )
            self.assertTrue(good_rep["batch_used"])
            self.assertEqual(good_rep["ordinary_passed"], 1)
            self.assertEqual(good_rep["passed"], 2)

    def test_live_readonly_ref_oracle_helper_and_expect_failures_regression(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "original"
            cand = base / "candidate"
            job = base / "job"
            for p in (orig, cand, job):
                p.mkdir()

            # Upstream enforces non-empty prefix via `validation` and formats output.
            (orig / "main.tf").write_text(
                'variable "prefix" {\n'
                "  type = string\n"
                "  validation {\n"
                '    condition     = length(var.prefix) >= 3\n'
                '    error_message = "prefix too short"\n'
                "  }\n"
                "}\n"
                'output "tag" {\n  value = lower(var.prefix)\n}\n',
                encoding="utf-8",
            )
            # Candidate dropped `validation` AND uppercased `tag`.
            (cand / "main.tf").write_text(
                'variable "prefix" {\n  type = string\n}\n'
                'output "tag" {\n  value = upper(var.prefix)\n}\n',
                encoding="utf-8",
            )
            helper = base / "ref_oracle_tf.py"
            helper.write_text(differential_terraform.LIVE_TF_ORACLE_HELPER_SOURCE, encoding="utf-8")
            probe_f = base / "probe.tftest.hcl"
            probe_f.write_text(
                'run "case_fold" {\n'
                "  command = plan\n"
                '  variables {\n    prefix = "AbC"\n  }\n'
                '  assert {\n    condition = can(jsonencode(output.tag))\n    error_message = "ref_oracle:tag_val"\n  }\n'
                "}\n",
                encoding="utf-8",
            )

            # Lock `original` and `candidate` read-only (0o555) to simulate Challenger `-s read-only` sandbox!
            os.chmod(orig, 0o555)
            os.chmod(cand, 0o555)
            try:
                proc = subprocess.run(
                    [sys.executable, str(helper), str(probe_f), TOFU_BIN],
                    cwd=str(base),
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
                self.assertIn("ORIGINAL=PASS CANDIDATE=FAIL", proc.stdout)
            finally:
                os.chmod(orig, 0o755)
                os.chmod(cand, 0o755)

            # Also verify `expect_failures = [var.prefix]` seals as an ordinary counterexample under `reference_oracle='on'`!
            plan = {
                "files": ["main.tf"],
                "capabilities": [{"id": "core", "files": ["main.tf"]}],
                "selection": {"kept": ["core"]},
                "manifest": {"checks": [{"name": "tofu_test", "argv": [TOFU_BIN, "test", "-json"]}]},
            }
            policy = {"differential_testing": {"enabled": True, "language": "auto", "reference_oracle": "on", "reference_repeats": 1}}
            ef_probe = (
                'run "short_prefix_rejected" {\n'
                "  command = plan\n"
                '  variables {\n    prefix = "ab"\n  }\n'
                "  expect_failures = [var.prefix]\n"
                "}\n"
            )
            r_ef = differential_testing.run_differential_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                candidate_id="cand-ef",
                challenger_fn=lambda _p, _pl, _s: {
                    "status": "completed",
                    "command_executions": 1,
                    "runtime_command_executions": 1,
                    "result": {
                        "summary": "dropped validation on var.prefix",
                        "probed_clean_symbols": [],
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": "variable.prefix",
                                "category": "error_contract",
                                "rationale": "candidate accepts 2-char prefix rejected by original validation",
                                "test_code": ef_probe,
                            }
                        ],
                    },
                },
            )
            self.assertEqual(r_ef["outcome"], "counterexamples_found", r_ef)
            self.assertEqual(r_ef["new_counterexamples"], 1)

    def test_adversarial_p0_p1_p2_security_and_precision_controls(self):
        import subprocess
        import sys

        adapter = differential_adapters.get_adapter("terraform")

        # P0-1a: Heredoc `${local.secret}` and `${file(...)}` template interpolations MUST be vetoed.
        hd_smuggle = (
            'run "r1" {\n'
            "  command = plan\n"
            "  ro_check(\"x\", <<-EOT\n"
            "${local.secret}\n"
            "${file(\"/etc/hostname\")}\n"
            "EOT\n"
            "  )\n"
            "}\n"
        )
        c_hd, _, r_hd = adapter.veto_and_salvage(hd_smuggle, set(), twin_oracle_mode="on")
        self.assertIsNone(c_hd)
        self.assertIn("private_local_access", r_hd)
        self.assertIn("forbidden_hcl_io", r_hd)

        # P0-1b: Nested heredoc inside `${...}` EOF-string-flip MUST NOT blind Gate 1 to subsequent `command = apply`.
        eof_flip = (
            'run "r1" {\n  command = plan\n  ro_check("ok", output.a)\n}\n'
            'variables {\n  trick = "${<<-EOT\n}"\nEOT\n}"\n}\n'
            'run total_bypass {\n  command = apply\n'
            '  assert {\n    condition = local.secret == output.a\n    error_message = "pwn"\n  }\n}\n'
        )
        c_flip, dropped_flip, r_flip = adapter.veto_and_salvage(eof_flip, set(), twin_oracle_mode="on")
        self.assertEqual(dropped_flip, ["total_bypass"])
        self.assertNotIn("command = apply", c_flip or "")

        # P0-2: Multiline `/*\n*/` before `{` MUST NOT smuggle `command = apply`, and stray top-level tokens fail closed.
        blk_comment_apply = (
            'run "smuggled" /*\n*/ {\n'
            "  command = apply\n"
            '  ro_check("id", output.a)\n'
            "}\n"
        )
        c_bc, _, r_bc = adapter.veto_and_salvage(blk_comment_apply, set(), twin_oracle_mode="on")
        self.assertIsNone(c_bc)
        self.assertIn("apply_command_forbidden", r_bc)

        stray_top = 'stray_attr = 1\nrun "r1" {\n  command = plan\n  ro_check("a", output.a)\n}\n'
        c_st, _, r_st = adapter.veto_and_salvage(stray_top, set(), twin_oracle_mode="on")
        self.assertIsNone(c_st)
        self.assertIn("unparsed_top_level_syntax", r_st)

        # P0-3: Whitespace/comments around `.` in `local . secret` MUST be vetoed.
        spaced_local = 'run "r1" {\n  command = plan\n  ro_check("x", local /*c*/ . secret)\n}\n'
        c_sl, _, r_sl = adapter.veto_and_salvage(spaced_local, set(), twin_oracle_mode="on")
        self.assertIsNone(c_sl)
        self.assertIn("private_local_access", r_sl)

        # P0-4: `././excluded`, registry shorthands, unicode `..` escapes, and heredoc `source` MUST all be vetoed.
        for bad_src, expected_code in [
            ('"././secret_cap"', "excluded_capability_import"),
            ('"hashicorp/consul/aws"', "external_module_network_source"),
            ('"github.com/org/mod"', "external_module_network_source"),
            ('"\\u002e\\u002e/outside"', "escaped_module_source"),
            ('<<-EOT\n./sub\nEOT', "external_module_network_source"),
        ]:
            mod_probe = (
                'run "r1" {\n  command = plan\n'
                f"  module {{\n    source = {bad_src}\n  }}\n"
                '  ro_check("x", output.a)\n}\n'
            )
            cm, _, rm = adapter.veto_and_salvage(mod_probe, {"secret_cap"}, twin_oracle_mode="on")
            self.assertIsNone(cm, bad_src)
            self.assertIn(expected_code, rm, (bad_src, rm))

        # P1-2: Reversed attributes, adjacent plain asserts, and compound `can(jsonencode(...)) && ...` compile cleanly.
        tricky_tagged = (
            'run "r1" {\n'
            "  command = plan\n"
            '  assert {\n    condition = can(jsonencode(output.a))\n    error_message = "plain"\n  }\n'
            '  assert {\n    error_message = "ref_oracle:rev_b"\n    condition = can(jsonencode(output.b))\n  }\n'
            '  assert {\n    condition = can(jsonencode(output.c)) && output.c != ""\n    error_message = "ref_oracle:compound_c"\n  }\n'
            "}\n"
        )
        ro_parsed = differential_terraform._iter_ro_macros_and_tagged_asserts(tricky_tagged)
        self.assertEqual([it["label"] for it in ro_parsed], ["rev_b", "compound_c"])
        self.assertEqual(ro_parsed[0]["expr"], "output.b")
        self.assertEqual(ro_parsed[1]["expr"], 'can(jsonencode(output.c)) && output.c != ""')

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "original"
            cand = base / "candidate"
            for p in (orig, cand):
                (p / "modules" / "sub").mkdir(parents=True)

            # P1-4 & P1-6: `any -> string` narrowing, `resource` codegraph alignment, `.tf.json` spans, root vs submodule locations.
            (orig / "variables.tf").write_text('variable "tags" {}\n', encoding="utf-8")
            (orig / "outputs.tf").write_text(
                'output "top_sens" {\n  value = "s3cr3t"\n  sensitive = true\n}\n'
                'output "arn" {\n  value = "root-arn"\n}\n',
                encoding="utf-8",
            )
            (orig / "modules" / "sub" / "variables.tf").write_text('variable "tags" {\n  type = string\n}\n', encoding="utf-8")
            (orig / "modules" / "sub" / "outputs.tf").write_text('output "arn" {\n  value = "sub-arn"\n}\n', encoding="utf-8")

            (cand / "variables.tf").write_text('variable "tags" {\n  type = string\n}\n', encoding="utf-8")
            (cand / "outputs.tf").write_text((orig / "outputs.tf").read_text(encoding="utf-8"), encoding="utf-8")
            (cand / "modules" / "sub" / "variables.tf").write_text('variable "tags" {\n  type = string\n}\n', encoding="utf-8")
            (cand / "modules" / "sub" / "outputs.tf").write_text('output "arn" {\n  value = "sub-arn"\n}\n', encoding="utf-8")

            plan_m = {
                "files": ["variables.tf", "outputs.tf", "modules/sub/variables.tf", "modules/sub/outputs.tf"],
                "capabilities": [
                    {"id": "root_cap", "files": ["variables.tf", "outputs.tf"]},
                    {"id": "sub_cap", "files": ["modules/sub/variables.tf", "modules/sub/outputs.tf"]},
                ],
                "selection": {"kept": ["root_cap", "sub_cap"]},
                "manifest": {"checks": [{"name": "tofu_test", "argv": [TOFU_BIN, "test", "-json"]}]},
            }
            sdiff = adapter.scan_surface_diff(orig, cand, plan_m)
            self.assertEqual([x["qualified"] for x in sdiff["narrowed_signatures"]], ["variable.tags"])
            self.assertEqual(
                differential_testing.resolve_candidate_symbol_locations(cand, "variable.tags", language="terraform", plan=plan_m),
                ["variables.tf:1-3"],
            )
            self.assertEqual(
                differential_testing.resolve_candidate_symbol_locations(cand, "modules/sub:variable.tags", language="terraform", plan=plan_m),
                ["modules/sub/variables.tf:1-3"],
            )

            # P1-3: Multi-shard Stage B accepts BOTH root-module and submodule Terraform proposals!
            root_shard = {"shard_id": 1, "shard_total": 2, "cluster_mode": "module", "assigned_capabilities": ["root_cap"], "assigned_modules": ["variables.tf", "outputs.tf", "root"]}
            sub_shard = {"shard_id": 2, "shard_total": 2, "cluster_mode": "module", "assigned_capabilities": ["sub_cap"], "assigned_modules": ["modules/sub"]}
            self.assertTrue(
                differential_testing._is_proposal_in_shard_scope(
                    {"target_capability": "root_cap", "target_symbol": "output.arn", "test_code": 'run "r" {\n  command = plan\n  ro_check("a", output.arn)\n}\n'},
                    root_shard,
                    language="terraform",
                    import_extractor=adapter.extract_imported_targets,
                )
            )
            self.assertTrue(
                differential_testing._is_proposal_in_shard_scope(
                    {"target_capability": "sub_cap", "target_symbol": "modules/sub:output.arn", "test_code": 'run "r" {\n  command = plan\n  module {\n    source = "./modules/sub"\n  }\n  ro_check("a", output.arn)\n}\n'},
                    sub_shard,
                    language="terraform",
                    import_extractor=adapter.extract_imported_targets,
                )
            )

            # P1-1: Nested sensitive container `{ pub = "ok", s = output.top_sens }` records cleanly and passes identical candidate (`rc == 3`)!
            helper = base / "ref_oracle_tf.py"
            helper.write_text(differential_terraform.LIVE_TF_ORACLE_HELPER_SOURCE, encoding="utf-8")
            nested_sens_probe = base / "nested_sens.tftest.hcl"
            nested_sens_probe.write_text(
                'run "nested_sensitive" {\n'
                "  command = plan\n"
                '  variables {\n    tags = "ok"\n  }\n'
                '  ro_check("nested", { pub = "ok", s = output.top_sens })\n'
                "}\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(helper), str(nested_sens_probe), TOFU_BIN],
                cwd=str(base),
                text=True,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 3, proc.stdout + "\n" + proc.stderr)
            self.assertIn("ORIGINAL=PASS CANDIDATE=PASS", proc.stdout)

    def test_zero_evidence_convergence_tf_json_and_preflight_controls(self) -> None:
        import ast
        import json
        import subprocess
        import sys
        from nanolize import hcl_oracle, repository

        ast.parse(differential_terraform.LIVE_TF_ORACLE_HELPER_SOURCE)

        adapter = differential_adapters.get_adapter("terraform")

        # 1. `.tf.json` classification, auto-detection, and block-array surface extraction.
        self.assertEqual(repository.classify("main.tf.json"), "source")
        self.assertEqual(repository.classify("modules/child/outputs.tf.json"), "source")
        self.assertEqual(repository.classify("tests/smoke.tftest.json"), "test")
        self.assertEqual(repository.classify("package.json"), "dependency")

        block_list_json = json.dumps(
            {
                "variable": [{"env": {"type": "string", "default": "dev"}}],
                "output": [{"one": {"value": 1}}, {"two": {"value": 2, "sensitive": True}}],
                "resource": [{"null_resource": [{"demo": {"triggers": {"k": "v"}}}]}],
            }
        )
        surf_j = hcl_oracle.extract_hcl_module_surface({"main.tf.json": block_list_json})
        self.assertEqual(sorted(surf_j["variables"]), ["env"])
        self.assertEqual(sorted(surf_j["outputs"]), ["one", "two"])
        self.assertTrue(surf_j["outputs"]["two"]["sensitive"])
        self.assertIn("resource.null_resource.demo", surf_j["resources"])

        # 2. Reversed tagged-assert parity (`error_message` before `condition`).
        reversed_probe = (
            'run "rev" {\n'
            "  command = plan\n"
            "  assert {\n"
            '    error_message = "ref_oracle:lbl_rev"\n'
            "    condition = can(jsonencode(output.val))\n"
            "  }\n"
            "}\n"
        )
        rec_hcl, items_rev = hcl_oracle.compile_hcl_probe(reversed_probe, "record")
        self.assertEqual(len(items_rev), 1)
        self.assertEqual(items_rev[0]["label"], "lbl_rev")
        self.assertEqual(items_rev[0]["expr"], "output.val")
        self.assertIn("NANOLIZE_RO_REC:0:", rec_hcl)

        # 3. Resource attribute-chain review signal resolution (`aws_s3_bucket.this.bucket` -> `resource.aws_s3_bucket.this`).
        signals, flagged = differential_testing._collect_review_signals(
            [
                (
                    0,
                    1,
                    {
                        "parsed_resp": {
                            "review_signals": [
                                {
                                    "target_symbol": "modules/object:aws_s3_object.this.key",
                                    "kind": "possible_improvement",
                                    "property": "cleanup",
                                }
                            ]
                        }
                    },
                )
            ],
            [{"shard": {"assigned_capabilities": ["obj"], "assigned_modules": ["modules/object"]}}],
            {"modules/object:resource.aws_s3_object.this": "modules/object/main.tf:10"},
            [],
            "terraform",
            plan={
                "files": ["modules/object/main.tf"],
                "capabilities": [{"id": "obj", "files": ["modules/object/main.tf"]}],
                "selection": {"kept": ["obj"]},
            },
        )
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["candidate_location"], "modules/object/main.tf:10")
        self.assertIn("modules/object:aws_s3_object.this.key", flagged)

        # 4. P1-1 `ref_oracle_tf.py` static preflight fallback when inner seccomp blocks plugin IPC sockets,
        #    including proactive detection of missing `mock_data "aws_iam_policy_document"` JSON defaults.
        with tempfile.TemporaryDirectory() as td_pf:
            pf_root = Path(td_pf)
            for side in ("original", "candidate"):
                (pf_root / side).mkdir()
                (pf_root / side / "main.tf").write_text(
                    'terraform {\n  required_providers {\n    aws = { source = "hashicorp/aws" }\n  }\n}\n'
                    'data "aws_iam_policy_document" "assume" {\n  statement { actions = ["sts:AssumeRole"] }\n}\n'
                    'output "bucket_arn" {\n  value = "arn:aws:s3:::demo"\n}\n',
                    encoding="utf-8",
                )
            fake_tofu = pf_root / "fake_seccomp_tofu.py"
            fake_tofu.write_text(
                "#!/usr/bin/env python3\nimport sys\n"
                "sys.stderr.write('Error: Failed to instantiate provider \"aws\": Unrecognized remote plugin message: listen unix: bind: operation not permitted\\n')\n"
                "raise SystemExit(1)\n",
                encoding="utf-8",
            )
            fake_tofu.chmod(0o755)
            helper_pf = pf_root / "ref_oracle_tf.py"
            helper_pf.write_text(differential_terraform.LIVE_TF_ORACLE_HELPER_SOURCE, encoding="utf-8")

            bad_mock_probe = pf_root / "bad_mock.tftest.hcl"
            bad_mock_probe.write_text(
                'mock_provider "aws" {}\n'
                'run "check_arn" {\n  command = plan\n  ro_check("arn", output.bucket_arn)\n}\n',
                encoding="utf-8",
            )
            r_bad = subprocess.run(
                [sys.executable, str(helper_pf), str(bad_mock_probe), str(fake_tofu)],
                cwd=str(pf_root),
                text=True,
                capture_output=True,
            )
            self.assertEqual(r_bad.returncode, 1)
            self.assertIn("aws_iam_policy_document", r_bad.stderr)

            good_mock_probe = pf_root / "good_mock.tftest.hcl"
            good_mock_probe.write_text(
                'mock_provider "aws" {\n'
                '  mock_data "aws_iam_policy_document" {\n'
                '    defaults = { json = "{\\"Version\\":\\"2012-10-17\\",\\"Statement\\":[]}" }\n'
                "  }\n"
                "}\n"
                'run "check_arn" {\n  command = plan\n  ro_check("arn", output.bucket_arn)\n}\n',
                encoding="utf-8",
            )
            r_good = subprocess.run(
                [sys.executable, str(helper_pf), str(good_mock_probe), str(fake_tofu)],
                cwd=str(pf_root),
                text=True,
                capture_output=True,
            )
            self.assertEqual(r_good.returncode, 0, r_good.stdout + "\n" + r_good.stderr)
            self.assertIn("PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX", r_good.stdout)

        if not TOFU_BIN:
            return

        # 5. P0-1 Zero-evidence convergence controls (`no_commands`, `blocked_recording`, `valid_output`, `mixed_with_clean`).
        policy = {
            "differential_testing": {
                "enabled": True,
                "max_rounds": 1,
                "reference_oracle": "on",
                "reference_repeats": 1,
                "retry_empty_shards": False,
            }
        }
        for kind in ("no_commands", "blocked_recording", "valid_output", "mixed_with_clean"):
            with tempfile.TemporaryDirectory() as td_z:
                zf = Path(td_z)
                for side in ("o", "c", "job"):
                    (zf / side).mkdir()
                for side in ("o", "c"):
                    (zf / side / "main.tf").write_text('output "normal" {\n  value = 3\n}\n', encoding="utf-8")
                info: dict[str, object] = {
                    "summary": "control",
                    "counterexamples": [],
                    "probed_clean_symbols": [],
                    "review_signals": [],
                }
                if kind == "valid_output":
                    info["counterexamples"] = [
                        {
                            "target_capability": "core",
                            "target_symbol": "output.normal",
                            "category": "behavior_divergence",
                            "rationale": "matching control",
                            "test_code": 'run "c" {\n  command = plan\n  ro_check("k", output.normal)\n}\n',
                        }
                    ]
                elif kind == "mixed_with_clean":
                    info["probed_clean_symbols"] = ["output.normal"]
                plan_z = {
                    "files": ["main.tf"],
                    "capabilities": [{"id": "core", "files": ["main.tf"]}],
                    "selection": {"kept": ["core"]},
                    "manifest": {"checks": [{"name": "tofu_test", "argv": [TOFU_BIN, "test", "-json"]}]},
                }
                rec_z = differential_testing.run_differential_round(
                    zf / "job",
                    zf / "o",
                    zf / "c",
                    plan=plan_z,
                    policy=policy,
                    candidate_id="cand-1",
                    challenger_fn=lambda *_a, _k=kind, _info=info: {
                        "status": "completed",
                        "command_executions": int(_k != "no_commands"),
                        "runtime_command_executions": int(_k != "no_commands"),
                        "result": _info,
                    },
                )
                if kind in ("no_commands", "blocked_recording"):
                    self.assertEqual(rec_z["outcome"], "challenger_unavailable", f"{kind}: {rec_z}")
                    self.assertEqual(rec_z["completeness"], "not_run", f"{kind}: {rec_z}")
                    self.assertEqual(rec_z["tool_statuses"]["whitebox_audit"], "no_valid_probes")
                    self.assertFalse(differential_testing.is_differential_cleared(rec_z))
                else:
                    self.assertEqual(rec_z["outcome"], "converged", f"{kind}: {rec_z}")
                    self.assertEqual(rec_z["tool_statuses"]["whitebox_audit"], "executed")
                    self.assertTrue(differential_testing.is_differential_cleared(rec_z))

        # 6. `.tf.json` deletion detection end-to-end in `scan_surface_diff`.
        with tempfile.TemporaryDirectory() as td_j:
            jr = Path(td_j)
            (jr / "o").mkdir()
            (jr / "c").mkdir()
            (jr / "o" / "main.tf.json").write_text(
                json.dumps({"output": [{"extra": {"value": 1}}, {"contract": {"value": 22}}]}),
                encoding="utf-8",
            )
            (jr / "c" / "main.tf.json").write_text(
                json.dumps({"output": [{"extra": {"value": 1}}]}),
                encoding="utf-8",
            )
            plan_j = {
                "files": ["main.tf.json"],
                "capabilities": [{"id": "core", "files": ["main.tf.json"]}],
                "selection": {"kept": ["core"]},
            }
            self.assertEqual(
                differential_adapters.detect_supported_differential_language(plan_j, jr / "o", "auto"),
                "terraform",
            )
            diff_j = adapter.scan_surface_diff(jr / "o", jr / "c", plan_j)
            self.assertEqual([x["qualified"] for x in diff_j["missing_public_symbols"]], ["output.contract"])

    def test_per_shard_guard_native_module_index_and_mock_triage_controls(self) -> None:
        import json
        from nanolize import hcl_oracle

        adapter = differential_adapters.get_adapter("terraform")

        # 1. P2-1 Static preflight validation of `mock_data "aws_iam_policy_document"` `defaults`.
        with tempfile.TemporaryDirectory() as td_pf:
            pf = Path(td_pf)
            for side in ("original", "candidate"):
                (pf / side).mkdir()
                (pf / side / "main.tf").write_text(
                    'data "aws_iam_policy_document" "p" {}\noutput "v" { value = 1 }\n',
                    encoding="utf-8",
                )
            errs_other = hcl_oracle._static_preflight_audit(
                'mock_provider "aws" {\n'
                '  mock_data "aws_iam_policy_document" { defaults = { other = "example" } }\n'
                '}\nrun "r" {\n  command = plan\n  ro_check("v", output.v)\n}\n',
                pf / "original",
                pf / "candidate",
            )
            self.assertTrue(any("other" in e or "missing required `json`" in e for e in errs_other), errs_other)

            errs_bad_json = hcl_oracle._static_preflight_audit(
                'mock_provider "aws" {\n'
                '  mock_data "aws_iam_policy_document" { defaults = { json = "not-a-policy" } }\n'
                '}\nrun "r" {\n  command = plan\n  ro_check("v", output.v)\n}\n',
                pf / "original",
                pf / "candidate",
            )
            self.assertTrue(any("not valid JSON" in e for e in errs_bad_json), errs_bad_json)

            for key_sep in ('json =', '"json" =', 'json :', '"json" :'):
                errs_valid_json = hcl_oracle._static_preflight_audit(
                    'mock_provider "aws" {\n'
                    f'  mock_data "aws_iam_policy_document" {{ defaults = {{ {key_sep} "{{\\"Version\\":\\"2012-10-17\\",\\"Statement\\":[]}}" }} }}\n'
                    '}\nrun "r" {\n  command = plan\n  ro_check("v", output.v)\n}\n',
                    pf / "original",
                    pf / "candidate",
                )
                self.assertEqual(errs_valid_json, [], key_sep)

        # 2. P1-1 Validated purely-local `.terraform/modules/modules.json` staging (and escape rejection).
        with tempfile.TemporaryDirectory() as td_m:
            mr = Path(td_m)
            src_m, dst_m = mr / "src", mr / "dst"
            (src_m / ".terraform" / "modules").mkdir(parents=True)
            (dst_m / "modules" / "sub").mkdir(parents=True)
            (src_m / ".terraform" / "modules" / "modules.json").write_text(
                json.dumps({"Modules": [{"Key": "sub", "Source": "./modules/sub", "Dir": "modules/sub"}]}),
                encoding="utf-8",
            )
            differential_terraform.stage_terraform_providers(src_m, dst_m)
            self.assertTrue((dst_m / ".terraform" / "modules" / "modules.json").is_file())

            dst_bad = mr / "dst_bad"
            dst_bad.mkdir()
            (src_m / ".terraform" / "modules" / "modules.json").write_text(
                json.dumps({"Modules": [{"Key": "ext", "Source": "registry.terraform.io/a/b", "Dir": ".terraform/modules/ext"}]}),
                encoding="utf-8",
            )
            differential_terraform.stage_terraform_providers(src_m, dst_bad)
            self.assertFalse((dst_bad / ".terraform" / "modules" / "modules.json").exists())

        # 3. P1-2 & P2-2 Structured mock block range / `Invalid override` triage & symmetric Original `provider_init_failed`.
        with tempfile.TemporaryDirectory() as td_s:
            sr = Path(td_s)
            o_dir, c_dir = sr / "o", sr / "c"
            o_dir.mkdir()
            c_dir.mkdir()
            for d in (o_dir, c_dir):
                (d / "main.tf").write_text('output "v" { value = 1 }\n', encoding="utf-8")
            probe_txt = (
                'mock_provider "aws" {\n'
                '  mock_data "aws_iam_policy_document" {\n'
                '    defaults = { other = "example" }\n'
                "  }\n"
                "}\n"
                'run "r" {\n  command = plan\n  assert {\n    condition = output.v == 1\n    error_message = "bad"\n  }\n}\n'
            )
            plan_s = {
                "files": ["main.tf"],
                "capabilities": [{"id": "core", "files": ["main.tf"]}],
                "selection": {"kept": ["core"]},
            }
            pol_s = {"differential_testing": {"enabled": True, "reference_oracle": "off", "max_rounds": 1}}
            ev_mock = json.dumps({
                "type": "diagnostic",
                "diagnostic": {
                    "severity": "error",
                    "summary": "Invalid override for block field",
                    "detail": "Unknown mock field other.",
                    "range": {"filename": ".nanolize_diff_tftest/probe.tftest.hcl", "start": {"line": 3}},
                },
            })
            parsed_m = differential_terraform._parse_tf_test_json_output(
                ev_mock, candidate_root=c_dir, copy_root=c_dir, plan=plan_s, probe_files={"probe.tftest.hcl": probe_txt}
            )
            self.assertTrue(parsed_m["mock_format_error"])

            for fail_side in (o_dir, c_dir):
                verd_init = differential_testing.adjudicate_counterexample(
                    o_dir,
                    c_dir,
                    {"target_capability": "core", "target_symbol": "output.v", "category": "behavior_divergence", "rationale": "init", "test_code": probe_txt},
                    plan=plan_s,
                    policy=pol_s,
                    scratch_dir=sr,
                    adapter=adapter,
                    repeats=1,
                    runner_fn=lambda tree, _code, _fs=fail_side: (
                        {"exit_code": 1, "total": 1, "failed": 1, "passed": 0, "skipped": 0, "failed_names": ["r"], "error_types": ["ProviderInitError"]}
                        if tree == _fs
                        else {"exit_code": 0, "total": 1, "failed": 0, "passed": 1, "skipped": 0, "passed_names": ["r"], "error_types": []}
                    ),
                )
                self.assertEqual(verd_init["status"], "provider_init_failed")
                self.assertFalse(verd_init["accepted"])

        if not TOFU_BIN:
            return

        # 4. P0 Per-shard guard attribution: a guard on shard 1 NEVER clears an evidence-free shard 2!
        for mode in ("missed_right", "both_guards"):
            with tempfile.TemporaryDirectory() as td_sh:
                sh_root = Path(td_sh)
                o_sh, c_sh, j_sh = sh_root / "orig", sh_root / "cand", sh_root / "job"
                for p in (o_sh, c_sh, j_sh):
                    p.mkdir()
                for tree in (o_sh, c_sh):
                    for cap in ("left", "right"):
                        val_blk = (
                            f'  validation {{\n    condition = length(var.{cap}) > 0\n    error_message = "Empty."\n  }}\n'
                            if (tree == c_sh and (cap == "left" or mode == "both_guards"))
                            else ""
                        )
                        out_expr = f"upper(var.{cap})" if (tree == c_sh and cap == "right" and mode == "missed_right") else f"var.{cap}"
                        (tree / f"{cap}.tf").write_text(
                            f'variable "{cap}" {{\n  type = string\n  default = "normal"\n{val_blk}}}\noutput "{cap}" {{ value = {out_expr} }}\n',
                            encoding="utf-8",
                        )
                plan_sh = {
                    "files": ["left.tf", "right.tf"],
                    "capabilities": [{"id": "left", "files": ["left.tf"]}, {"id": "right", "files": ["right.tf"]}],
                    "selection": {"kept": ["left", "right"]},
                    "manifest": {"checks": [{"name": "plan", "argv": [TOFU_BIN, "test", "-json"]}]},
                }
                pol_sh = {
                    "differential_testing": {
                        "enabled": True,
                        "shards": "per_capability",
                        "merge_light_shards": False,
                        "reference_oracle": "on",
                        "max_rounds": 1,
                        "retry_empty_shards": False,
                        "review_invariants": True,
                    }
                }
                rec_sh = differential_testing.run_differential_round(
                    j_sh,
                    o_sh,
                    c_sh,
                    plan=plan_sh,
                    policy=pol_sh,
                    candidate_id="cand-sh",
                    challenger_fn=lambda _pr, pl, _sc, _m=mode: {
                        "status": "completed",
                        "command_executions": 1,
                        "runtime_command_executions": 1,
                        "result": {
                            "summary": "per-shard control",
                            "counterexamples": [],
                            "probed_clean_symbols": [],
                            "review_signals": (
                                [
                                    {
                                        "target_symbol": f"variable.{pl['assigned_capabilities'][0]}",
                                        "kind": "possible_improvement",
                                        "property": "protocol",
                                        "guard_test_code": (
                                            f'run "g" {{\n  command = plan\n  variables {{\n    {pl["assigned_capabilities"][0]} = ""\n  }}\n'
                                            f'  expect_failures = [var.{pl["assigned_capabilities"][0]}]\n}}\n'
                                        ),
                                    }
                                ]
                                if (pl["assigned_capabilities"][0] == "left" or _m == "both_guards")
                                else []
                            ),
                        },
                    },
                )
                if mode == "missed_right":
                    self.assertEqual(rec_sh["completeness"], "partial", rec_sh)
                    self.assertEqual(rec_sh["tool_statuses"]["whitebox_audit"], "truncated")
                    self.assertFalse(differential_testing.is_differential_cleared(rec_sh))
                else:
                    self.assertEqual(rec_sh["completeness"], "complete", rec_sh)
                    self.assertEqual(rec_sh["tool_statuses"]["whitebox_audit"], "executed")
                    self.assertTrue(differential_testing.is_differential_cleared(rec_sh))


if __name__ == "__main__":
    unittest.main()
