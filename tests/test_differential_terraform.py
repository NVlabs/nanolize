# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit and live OpenTofu/Terraform tests for native HCL2 white-box differential testing."""

from __future__ import annotations

import base64
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import unittest.mock

from nanolize import (
    differential_adapters,
    differential_codegraph,
    differential_terraform,
    differential_testing,
    ref_oracle_multilang,
)

def _is_supported_tf_or_tofu_binary(bin_path: str | None) -> bool:
    """Require OpenTofu >= 1.6 or Terraform >= 1.6 supporting native ``test -json -test-directory -filter``."""
    import re
    import subprocess

    if not (bin_path and os.path.isfile(bin_path) and os.access(bin_path, os.X_OK)):
        return False
    try:
        v_proc = subprocess.run([bin_path, "version"], capture_output=True, text=True, timeout=10, check=False)
        v_out = (v_proc.stdout or "") + "\n" + (v_proc.stderr or "")
        m_v = re.search(r"(?:OpenTofu|Terraform)\s+v(\d+)\.(\d+)", v_out)
        if v_proc.returncode != 0 or not m_v or (int(m_v.group(1)), int(m_v.group(2))) < (1, 6):
            return False
        h_proc = subprocess.run([bin_path, "test", "-help"], capture_output=True, text=True, timeout=10, check=False)
        h_out = (h_proc.stdout or "") + "\n" + (h_proc.stderr or "")
        return "-json" in h_out and "-test-directory" in h_out and "-filter" in h_out
    except (OSError, subprocess.SubprocessError):
        return False


def _find_tf_or_tofu_binary() -> str | None:
    for cand in (shutil.which("tofu"), shutil.which("terraform")):
        if _is_supported_tf_or_tofu_binary(cand):
            return cand
    return None


TOFU_BIN = _find_tf_or_tofu_binary()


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


class TerraformDifferentialLiveTests(unittest.TestCase):
    @unittest.skipUnless(TOFU_BIN is not None, "tofu or terraform CLI not installed")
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

    @unittest.skipUnless(TOFU_BIN is not None, "tofu or terraform CLI not installed")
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

            if not TOFU_BIN:
                return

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
                f"#!{sys.executable}\nimport sys\n"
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

        # 6. `.tf.json` deletion detection end-to-end in `scan_surface_diff`, `is_source`, and ecosystem protection.
        from nanolize import ecosystems, verification

        self.assertTrue(repository.is_source("main.tf.json"))
        self.assertEqual(ecosystems.declared(["main.tf.json"]), ("terraform",))
        self.assertEqual(verification.declared_ecosystems(["main.tf.json", ".terraformrc"]), frozenset({"terraform"}))
        self.assertTrue(verification.verifier_file(".terraformrc", verification.declared_ecosystems(["main.tf.json"])))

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

            # `Source: "../../outside"` paired with `Dir: "."` and dangling destination symlinks MUST be rejected.
            dst_src_escape = mr / "dst_src_escape"
            dst_src_escape.mkdir()
            (src_m / ".terraform" / "modules" / "modules.json").write_text(
                json.dumps({"Modules": [{"Key": "esc", "Source": "../../outside", "Dir": "."}]}),
                encoding="utf-8",
            )
            differential_terraform.stage_terraform_providers(src_m, dst_src_escape)
            self.assertFalse((dst_src_escape / ".terraform" / "modules" / "modules.json").exists())

            outside_prov = mr / "outside_prov"
            (outside_prov / "p").mkdir(parents=True)
            (outside_prov / "p" / "terraform-provider-fake").write_text("bin", encoding="utf-8")
            sym_src = mr / "sym_src"
            (sym_src / ".terraform").mkdir(parents=True)
            (sym_src / ".terraform" / "providers").symlink_to(outside_prov, target_is_directory=True)
            dst_sym = mr / "dst_sym"
            dst_sym.mkdir()
            differential_terraform.stage_terraform_providers(sym_src, dst_sym)
            self.assertFalse((dst_sym / ".terraform" / "providers").exists())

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

    def test_terraform_authorization_heredoc_gate1_helper_safety_and_ratchet_not_run(self) -> None:
        import subprocess
        import sys

        adapter = differential_adapters.get_adapter("terraform")

        # 1) Unauthorized Terraform/OpenTofu fail-closed (even if `terraform` appears as a non-exe arg or on host PATH).
        self.assertEqual(
            differential_terraform._resolve_authorized_terraform(
                {"manifest": {"checks": [{"name": "py", "argv": ["pytest", "/usr/bin/terraform"]}]}}
            ),
            (None, {}),
        )
        self.assertEqual(differential_terraform._resolve_authorized_terraform({"manifest": {"checks": []}}), (None, {}))

        # 2) Ordinary `<<EOT` closed by indented `  EOT` MUST NOT hide intervening `command = apply` or `file(...)`.
        indented_close_case = (
            'variables {\n'
            '  a = <<EOT\n'
            '  EOT\n'
            '}\n'
            'run "heredoc_case" {\n'
            '  command = apply\n'
            '  variables {\n'
            '    b = "${file("./sample.txt")}"\n'
            '  }\n'
            '  ro_check("v", output.v)\n'
            '}\n'
            'variables {\n'
            '  c = <<EOT\n'
            'EOT\n'
            '}\n'
        )
        c_hd, _, r_hd = adapter.veto_and_salvage(indented_close_case, set(), twin_oracle_mode="on")
        self.assertIsNone(c_hd)
        self.assertIn("apply_command_forbidden", r_hd)
        self.assertIn("forbidden_hcl_io", r_hd)

        # 3) `reference_oracle="off"` vetoes `ro_check(...)` macros with `forbidden_import:ref_oracle`.
        ro_when_off = 'run "r1" {\n  command = plan\n  ro_check("v", output.v)\n}\n'
        c_off, _, r_off = adapter.veto_and_salvage(ro_when_off, set(), twin_oracle_mode="off")
        self.assertIsNone(c_off)
        self.assertIn("forbidden_import:ref_oracle", r_off)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            for side in ("original", "candidate"):
                (base / side).mkdir()
                (base / side / "main.tf").write_text('output "v" { value = 1 }\n', encoding="utf-8")

            # 4) `ref_oracle_tf.py` blocks `command = apply` and `file(...)` BEFORE invoking `tf_bin`.
            sentinel = base / "tofu_was_called"
            spy_tofu = base / "spy_tofu.py"
            spy_tofu.write_text(
                f"#!{sys.executable}\nfrom pathlib import Path\nPath({str(sentinel)!r}).write_text('CALLED')\n",
                encoding="utf-8",
            )
            spy_tofu.chmod(0o755)
            helper = base / "ref_oracle_tf.py"
            helper.write_text(differential_terraform.LIVE_TF_ORACLE_HELPER_SOURCE, encoding="utf-8")
            bad_apply_probe = base / "bad_apply.tftest.hcl"
            bad_apply_probe.write_text(
                'run "r" {\n  command = apply\n  assert {\n    condition = output.v == 1\n    error_message = "bad"\n  }\n}\n',
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(helper), str(bad_apply_probe), str(spy_tofu)],
                cwd=str(base),
                text=True,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertFalse(sentinel.exists())

            # 5) Symlinked submodule `./linked` escaping `candidate` is rejected, and unauthorized `verify_ratchet` is `not_run`.
            outside = base / "outside_mod"
            outside.mkdir()
            (outside / "main.tf").write_text('output "v" { value = 99 }\n', encoding="utf-8")
            (base / "candidate" / "linked").symlink_to(outside, target_is_directory=True)
            self.assertFalse(differential_terraform.is_contained_hcl_dir(base / "candidate", "linked"))

            ratchet_file = base / "r_tf.tftest.hcl"
            ratchet_code = 'run "r" {\n  command = plan\n  assert {\n    condition = output.v == 1\n    error_message = "bad"\n  }\n}\n'
            ratchet_file.write_text(ratchet_code, encoding="utf-8")
            led_tf = {
                "language": "terraform",
                "ratchet": [{
                    "id": "r_tf", "capability": "core", "category": "behavior_divergence", "round": 1,
                    "language": "terraform", "target_symbol": "output.v", "file": "r_tf.tftest.hcl",
                    "repaired_in_round": 1, "preserved_candidate_fix": False,
                    "sha256": differential_testing._code_fingerprint(ratchet_code),
                }],
            }
            vr = differential_testing.verify_ratchet(
                base, base / "candidate", led_tf,
                plan={"files": ["main.tf"], "manifest": {"checks": []}},
                policy={"differential_testing": {"enabled": True, "language": "terraform"}},
                scratch_dir=base,
            )
            self.assertEqual(vr["status"], "not_run")
            self.assertEqual(vr["regressed"], [])

            # 6) Round-2 Terraform hardening checks:
            #    (a) Unrelated sibling binary `/fake_tf_bin/true` next to `tofu` MUST NOT authorize `tofu`;
            fake_tf_bin = base / "fake_tf_bin"
            fake_tf_bin.mkdir()
            for nm in ("true", "tofu", "terraform"):
                p_bin = fake_tf_bin / nm
                p_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                p_bin.chmod(0o755)
            self.assertEqual(
                differential_terraform._resolve_authorized_terraform(
                    {"manifest": {"checks": [{"name": "c", "argv": [str(fake_tf_bin / "true")]}]}}
                ),
                (None, {}),
            )

            #    (b) Non-breaking space (`\u00a0`) padded heredoc terminator matches HCL2 `bytes.TrimSpace`
            #        and cannot conceal an intervening `file(...)` call from Gate 1 or `ref_oracle_tf.py`;
            nbsp_case = (
                'variables {\n'
                '  a = <<EOT\n'
                '\u00a0EOT\u00a0\n'
                '}\n'
                'run "heredoc_nbsp" {\n'
                '  command = plan\n'
                '  variables {\n'
                '    b = "${file("./sample.txt")}"\n'
                '  }\n'
                '  ro_check("v", output.v)\n'
                '}\n'
                'variables {\n'
                '  c = <<EOT\n'
                'EOT\n'
                '}\n'
            )
            c_nbsp, _, r_nbsp = adapter.veto_and_salvage(nbsp_case, set(), twin_oracle_mode="on")
            self.assertIsNone(c_nbsp)
            self.assertIn("forbidden_hcl_io", r_nbsp)

            #    (c) `modules.json` with Go case-insensitive duplicate `"dir": "/outside_dir"` override is rejected;
            mod_src = base / "mod_src"
            (mod_src / "modules" / "sub").mkdir(parents=True)
            (mod_src / ".terraform" / "modules").mkdir(parents=True)
            (mod_src / ".terraform" / "modules" / "modules.json").write_text(
                '{"Modules": [{"Key": "sub", "Source": "./modules/sub", "Dir": "modules/sub", "dir": "/outside_dir"}]}',
                encoding="utf-8",
            )
            mod_dst = base / "mod_dst"
            (mod_dst / "modules" / "sub").mkdir(parents=True)
            differential_terraform._stage_validated_local_modules_index(mod_src, mod_dst)
            self.assertFalse((mod_dst / ".terraform" / "modules" / "modules.json").exists())

            #    (d) Transitive child module escaping repo or containing a symlinked `.tf` fails closed;
            nested_bad = base / "nested_bad"
            (nested_bad / "modules" / "child").mkdir(parents=True)
            (nested_bad / "main.tf").write_text('module "c" {\n  source = "./modules/child"\n}\n', encoding="utf-8")
            (nested_bad / "modules" / "child" / "main.tf").write_text(
                'module "esc" {\n  source = "../../../outside_mod"\n}\n',
                encoding="utf-8",
            )
            err_trans, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(nested_bad, (".",))
            self.assertIsNotNone(err_trans)

            nested_sym = base / "nested_sym"
            (nested_sym / "modules" / "child").mkdir(parents=True)
            (nested_sym / "main.tf").write_text('module "c" {\n  source = "./modules/child"\n}\n', encoding="utf-8")
            (nested_sym / "modules" / "child" / "linked_cfg.tf").symlink_to(outside / "main.tf")
            err_sym, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(nested_sym, (".",))
            self.assertIsNotNone(err_sym)

            #    (e) Read-only `0o555` pre-existing `.tfh` with symlinked `empty.tofurc` is removed without write-through.
            tf_victim = base / "tf_victim.txt"
            tf_victim.write_text("SAFE", encoding="utf-8")
            ro_tf_copy = base / "ro_tf_copy"
            (ro_tf_copy / ".tfh").mkdir(parents=True)
            (ro_tf_copy / ".tfh" / "empty.tofurc").symlink_to(tf_victim)
            (ro_tf_copy / ".tfh").chmod(0o555)
            differential_terraform._reset_scratch_entry(ro_tf_copy / ".tfh")
            differential_terraform._write_contained_tf_scratch_file(ro_tf_copy, ro_tf_copy / ".tfh" / "empty.tofurc", "ok\n")
            self.assertEqual(tf_victim.read_text(encoding="utf-8"), "SAFE")
            self.assertFalse((ro_tf_copy / ".tfh" / "empty.tofurc").is_symlink())

            # 7) Round-3 Terraform & HCL2 hardening checks:
            #    (a) Shell literal `printf '; terraform test'` fails closed, and missing `/fake_tf_bin/no_terraform`
            #        never substitutes sibling `tofu`;
            self.assertEqual(
                differential_terraform._resolve_authorized_terraform(
                    {"manifest": {"checks": [{"name": "c", "argv": ["sh", "-c", "printf '%s' '; terraform test'"]}]}}
                ),
                (None, {}),
            )
            self.assertEqual(
                differential_terraform._resolve_authorized_terraform(
                    {"manifest": {"checks": [{"name": "c", "argv": [str(fake_tf_bin / "missing_terraform"), "test"]}],
                                  "env": {"PATH": str(fake_tf_bin)}}}
                ),
                (None, {}),
            )
            (fake_tf_bin / "terraform").unlink()
            self.assertEqual(
                differential_terraform._resolve_authorized_terraform(
                    {"manifest": {"checks": [{"name": "c", "argv": [str(fake_tf_bin / "terraform"), "test"]}]}}
                ),
                (None, {}),
            )

            #    (b) Provider symlink escaping via `../../../...` back into `src` is rewritten internal to `dst_prov`;
            prov_src = base / "prov_src_root"
            (prov_src / ".terraform" / "providers" / "shared").mkdir(parents=True)
            (prov_src / ".terraform" / "providers" / "shared" / "plug").write_text("BIN", encoding="utf-8")
            (prov_src / ".terraform" / "providers" / "reg" / "ns").mkdir(parents=True)
            sneaky_rel = os.path.relpath(
                prov_src / ".terraform" / "providers" / "shared" / "plug",
                prov_src / ".terraform" / "providers" / "reg",
            )
            tricky_rel = f"../../../../../{prov_src.name}/.terraform/providers/shared/plug"
            _ = sneaky_rel
            (prov_src / ".terraform" / "providers" / "reg" / "ns" / "link").symlink_to(tricky_rel)
            prov_dst = base / "prov_dst_root"
            prov_dst.mkdir()
            differential_terraform.stage_terraform_providers(prov_src, prov_dst)
            copied_link = prov_dst / ".terraform" / "providers" / "reg" / "ns" / "link"
            self.assertTrue(copied_link.is_symlink())
            self.assertTrue(copied_link.resolve(strict=True).is_relative_to((prov_dst / ".terraform" / "providers").resolve()))

            #    (c) `.tofu` and `.tofu.json` (including duplicate JSON `"module"` keys) are validated,
            #        while contained sibling `../b` from `modules/a` is permitted;
            tofu_bad = base / "tofu_bad"
            tofu_bad.mkdir()
            (tofu_bad / "override.tofu").write_text('module "x" {\n  source = "hashicorp/consul/aws"\n}\n', encoding="utf-8")
            self.assertIsNotNone(differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(tofu_bad, (".",))[0])

            dup_json = base / "dup_json"
            (dup_json / "sub").mkdir(parents=True)
            (dup_json / "sub" / "main.tf").write_text('output "v" { value = 1 }\n', encoding="utf-8")
            (dup_json / "main.tf.json").write_text(
                '{"module": {"bad": {"source": "../../outside_mod"}}, "module": {"ok": {"source": "./sub"}}}',
                encoding="utf-8",
            )
            self.assertIsNotNone(differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(dup_json, (".",))[0])

            sib_ok = base / "sib_ok"
            (sib_ok / "modules" / "a").mkdir(parents=True)
            (sib_ok / "modules" / "b").mkdir(parents=True)
            (sib_ok / "main.tf").write_text('module "a" {\n  source = "./modules/a"\n}\n', encoding="utf-8")
            (sib_ok / "modules" / "a" / "main.tf").write_text('module "b" {\n  source = "../b"\n}\n', encoding="utf-8")
            (sib_ok / "modules" / "b" / "main.tf").write_text('output "x" { value = 1 }\n', encoding="utf-8")
            self.assertIsNone(differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(sib_ok, (".",))[0])

            #    (d) Unicode heredoc `<<É` containing `# ${file("./sample.txt")}` is caught by Gate 1,
            #        and `reference_oracle="off"` prompt does not recommend `ro_check` or `ref_oracle:`.
            uni_hd = (
                'run "u" {\n'
                '  command = plan\n'
                '  variables {\n'
                '    x = <<É\n'
                '# ${file("./sample.txt")}\n'
                'É\n'
                '  }\n'
                '  assert {\n'
                '    condition = output.v == 1\n'
                '    error_message = "bad"\n'
                '  }\n'
                '}\n'
            )
            c_uni, _, r_uni = adapter.veto_and_salvage(uni_hd, set(), twin_oracle_mode="off")
            self.assertIsNone(c_uni)
            self.assertIn("forbidden_hcl_io", r_uni)
            tf_off_payload = __import__("json").dumps(
                differential_testing.build_challenger_payload(
                    {},
                    {},
                    differential_testing.diff_test_config({"differential_testing": {"enabled": True, "reference_oracle": "off"}}),
                    1,
                    language="terraform",
                )
            )
            self.assertIn("do NOT use `ro_check", tf_off_payload)
            self.assertNotIn("MANDATORY Reference Execution Oracle", tf_off_payload)
            self.assertNotIn("ref_oracle_tf.py", tf_off_payload)

            # 8) Round-4 Terraform & OpenTofu checks:
            #    (a) Removing `modules/two/main.tf` excludes `modules/two` without blocking retained `./modules/one`;
            excl_plan = {
                "capabilities": [
                    {"id": "one", "files": ["modules/one/main.tf"]},
                    {"id": "two", "files": ["modules/two/main.tf"]},
                ],
                "selection": {
                    "kept": ["one"],
                    "removed": ["two"],
                    "retained_files": ["modules/one/main.tf"],
                },
            }
            excl_prefs = differential_testing._excluded_module_prefixes(excl_plan)
            self.assertIn("modules/two", excl_prefs)
            self.assertNotIn("modules", excl_prefs)
            self.assertIsNone(differential_terraform.hcl_oracle.validate_local_module_source_expr('"./modules/one"', excl_prefs))
            self.assertEqual(
                differential_terraform.hcl_oracle.validate_local_module_source_expr('"./modules/two"', excl_prefs),
                "excluded_capability_import",
            )

            #    (b) `.tofu`-only and `.tofu.json`-only projects auto-detect as `terraform`;
            self.assertEqual(
                differential_adapters.detect_supported_differential_language({"files": ["main.tofu"]}),
                "terraform",
            )
            self.assertEqual(
                differential_adapters.detect_supported_differential_language({"files": ["main.tofu.json"]}),
                "terraform",
            )

            #    (c) Truncated Terraform batch output returns `{}` so `verify_ratchet` falls back to isolated rechecks.
            from unittest.mock import patch as _patch
            with _patch.object(
                differential_terraform,
                "_resolve_authorized_terraform",
                return_value=("/bin/true", {}),
            ), _patch.object(
                differential_terraform.TerraformDifferentialAdapter,
                "_execute_tofu_in_copy",
                return_value={"exit_code": 1, "timed_out": False, "output_truncated": True, "stdout": "", "stderr": ""},
            ):
                t_out, b_map = adapter.run_batch(
                    base / "original",
                    [("id1", ratchet_code)],
                    plan={},
                    policy={},
                    scratch_dir=base,
                )
                self.assertFalse(t_out)
                self.assertEqual(b_map, {})

            #    (d) Multiline comment inside nested `module /*\n*/ { source = "../outside" }` is caught,
            #        POSIX literal backslash filename is read directly, `env -S` & allowlist stay bound to resolved binary,
            #        and candidate `.terraform/providers` is never staged when original has no providers.
            nested_comment_probe = (
                'run "r" {\n'
                '  command = plan\n'
                '  module /*\n'
                '  */ {\n'
                '    source = "../outside"\n'
                '  }\n'
                '  assert {\n'
                '    condition = 1 == 1\n'
                '    error_message = "bad"\n'
                '  }\n'
                '}\n'
            )
            c_nc, _, r_nc = adapter.veto_and_salvage(nested_comment_probe, set(), twin_oracle_mode="off")
            self.assertIsNone(c_nc)
            self.assertIn("escaped_module_source", r_nc)

            if os.sep == "/":
                bs_root = base / "bs_mod"
                (bs_root / "dir").mkdir(parents=True)
                (bs_root / "dir" / "main.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
                (bs_root / "dir\\main.tf").write_text('module "bad" { source = "../outside" }\n', encoding="utf-8")
                bs_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(bs_root, (".",))
                self.assertIsNotNone(bs_err)

            fake_bin_dir = base / "fake_tf_bins"
            fake_bin_dir.mkdir()
            fake_tf = fake_bin_dir / "terraform"
            fake_tf.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_tf.chmod(0o755)
            plan_allow = {
                "manifest": {
                    "checks": [
                        {"name": "missing_tofu", "argv": [str(fake_bin_dir / "tofu"), "test"], "env_allowlist": ["WIDE_VAR", "PATH"]},
                        {"name": "real_tf", "argv": [str(fake_tf), "test"], "env_allowlist": ["PATH"]},
                    ]
                }
            }
            res_exe, _, res_allow = differential_terraform._resolve_authorized_terraform_with_allowlist(plan_allow)
            self.assertEqual(res_exe, str(fake_tf))
            self.assertEqual(res_allow, ["PATH"])
            self.assertEqual(
                differential_terraform._resolve_authorized_terraform(
                    {"manifest": {"checks": [{"name": "s", "argv": ["/usr/bin/env", "-S", f"echo {fake_tf} test"]}]}}
                ),
                (None, {}),
            )

            #    (e) OpenTofu `.tofu` shadowing `<stem>.tf` detects output removals from `main.tofu`,
            #        and pre-copy validation rejects symlinked `.tf` files on `tree_root`.
            tofu_o, tofu_c = base / "tofu_o", base / "tofu_c"
            for d in (tofu_o, tofu_c):
                d.mkdir()
                (d / "main.tf").write_text('output "val" { value = 1 }\n', encoding="utf-8")
            (tofu_o / "main.tofu").write_text('output "val" { value = 2 }\n', encoding="utf-8")
            (tofu_c / "main.tofu").write_text('locals { v = 2 }\n', encoding="utf-8")
            tofu_diff = adapter.scan_surface_diff(
                tofu_o,
                tofu_c,
                {"capabilities": [{"id": "core", "files": ["main.tf", "main.tofu"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("output.val", {it["qualified"] for it in tofu_diff["missing_public_symbols"]})

            sym_cfg_tree = base / "sym_cfg_tree"
            sym_cfg_tree.mkdir()
            (sym_cfg_tree / "main.tf").write_text('output "v" { value = 1 }\n', encoding="utf-8")
            ext_tf = base / "ext_override.tf"
            ext_tf.write_text('output "v" { value = 99 }\n', encoding="utf-8")
            (sym_cfg_tree / "override.tf").symlink_to(ext_tf)
            rc_sym = adapter.run_counterexample(
                sym_cfg_tree,
                'run "r" {\n  command = plan\n  assert {\n    condition = output.v == 1\n    error_message = "bad"\n  }\n}\n',
                plan={"manifest": {"checks": [{"name": "t", "argv": [str(fake_tf), "test"]}]}},
                policy={},
                scratch_dir=base,
            )
            self.assertNotEqual(rc_sym["exit_code"], 0)
            self.assertIn("ConfigError", rc_sym["error_types"])

            #    (f) Whitespace-prefixed directory `./ child` is validated without stripping spaces,
            #        and adding a required variable without `default` on candidate reports `narrowed_signatures`.
            ws_tree = base / "ws_tree"
            (ws_tree / "child").mkdir(parents=True)
            (ws_tree / "child" / "main.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
            self.assertFalse(differential_terraform.hcl_oracle.is_contained_hcl_dir(ws_tree, " child"))
            ws_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(ws_tree, (" child",))
            self.assertIsNotNone(ws_err)

            req_o, req_c = base / "req_o", base / "req_c"
            for d in (req_o, req_c):
                d.mkdir()
            (req_o / "main.tf").write_text('output "v" { value = 1 }\n', encoding="utf-8")
            (req_c / "main.tf").write_text('variable "region" { type = string }\noutput "v" { value = 1 }\n', encoding="utf-8")
            req_diff = adapter.scan_surface_diff(
                req_o,
                req_c,
                {"capabilities": [{"id": "core", "files": ["main.tf"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("variable.region", {it["qualified"] for it in req_diff["narrowed_signatures"]})

            #    (g) When `main.tofu` shadows `main.tf` and only `main.tf` references a deleted `./legacy` directory,
            #        OpenTofu flavor ignores the shadowed file without false `ConfigError`, whereas Terraform flavor checks `main.tf`.
            shad_tree = base / "shad_tree"
            shad_tree.mkdir()
            (shad_tree / "main.tf").write_text('module "old" {\n  source = "./legacy"\n}\noutput "v" { value = 1 }\n', encoding="utf-8")
            (shad_tree / "main.tofu").write_text('output "v" { value = 2 }\n', encoding="utf-8")
            err_tofu_flav, saw_mod_tofu = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                shad_tree, (".",), flavor="opentofu"
            )
            self.assertIsNone(err_tofu_flav)
            self.assertFalse(saw_mod_tofu)
            err_tf_flav, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                shad_tree, (".",), flavor="terraform"
            )
            self.assertIsNotNone(err_tf_flav)

            #    (h) Uppercase `main.TOFU` does not shadow `main.tf` (case-sensitive suffix matching),
            #        and malformed `.tf.json` `"configuration_aliases": true` does not raise `TypeError`.
            case_tree = base / "case_tofu_tree"
            case_tree.mkdir()
            (case_tree / "main.tf").write_text('module "esc" {\n  source = "../outside_dir"\n}\n', encoding="utf-8")
            (case_tree / "main.TOFU").write_text('output "v" { value = 1 }\n', encoding="utf-8")
            err_upper_tofu, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                case_tree, (".",), flavor="opentofu"
            )
            self.assertIsNotNone(err_upper_tofu)

            bad_alias_surf = differential_terraform.hcl_oracle.extract_hcl_module_surface({
                "main.tf.json": '{"terraform":{"required_providers":{"aws":{"configuration_aliases":true}}},"output":{"v":{"value":1}}}'
            })
            self.assertEqual(bad_alias_surf["provider_aliases"], set())
            self.assertIn("v", bad_alias_surf["outputs"])

            #    (i) Round-10 Terraform checks:
            #        - incomplete `test_abstract` run without terminal `test_run` fails closed;
            #        - `.tofu.json` is accepted in trusted candidate source index;
            #        - `_normalize_hcl_type_expr` preserves whitespace/punctuation inside quoted object keys;
            #        - deeply nested `.tf.json` fails closed without `RecursionError`.
            inc_json = (
                '{"type":"test_abstract","test_abstract":{".nanolize_diff_tftest/probe.tftest.hcl":["r1","r2"]}}\n'
                '{"type":"test_run","test_run":{"path":".nanolize_diff_tftest/probe.tftest.hcl","run":"r1","status":"pass"}}\n'
            )
            inc_parsed = differential_terraform._parse_tf_test_json_output(
                inc_json,
                candidate_root=req_c,
                copy_root=req_c,
                plan={},
                probe_files={"probe.tftest.hcl": 'run "r1" { command = plan }\nrun "r2" { command = plan }\n'},
            )
            self.assertIn("r2", inc_parsed["failed_names"])

            tofu_json_dir = base / "tofu_json_cand"
            tofu_json_dir.mkdir()
            (tofu_json_dir / "main.tofu.json").write_text('{"output":{"v":{"value":1}}}\n', encoding="utf-8")
            tj_idx = differential_testing.build_trusted_candidate_source_index(
                tofu_json_dir,
                plan={"files": ["main.tofu.json"], "capabilities": [{"id": "core", "files": ["main.tofu.json"]}], "selection": {"kept": ["core"]}},
                language="terraform",
            )
            self.assertIn("main.tofu.json", tj_idx)

            t_spaced = differential_terraform.hcl_oracle._normalize_hcl_type_expr('object({ "a = b" = string })')
            t_tight = differential_terraform.hcl_oracle._normalize_hcl_type_expr('object({ "a=b" = string })')
            self.assertNotEqual(t_spaced, t_tight)

            deep_dir = base / "deep_tf_json"
            deep_dir.mkdir()
            deep_payload = '{"output":' + ("[" * 2500) + "1" + ("]" * 2500) + "}"
            (deep_dir / "deep.tf.json").write_text(deep_payload, encoding="utf-8")
            deep_surf = differential_terraform.hcl_oracle.extract_hcl_module_surface({"deep.tf.json": deep_payload})
            self.assertEqual(deep_surf["outputs"], {})
            deep_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(deep_dir, (".",))
            self.assertIsNotNone(deep_err)

            #    (j) Round-11 Terraform checks:
            #        - `override.tf` merges variable attributes without erasing base `default`/`type` and allows inherited `module` `source`;
            #        - hidden `.backup.tf` files are ignored per Terraform/OpenTofu `IsIgnoredFile`.
            ovr_o, ovr_c = base / "ovr_o", base / "ovr_c"
            for d_ov in (ovr_o, ovr_c):
                (d_ov / "sub").mkdir(parents=True)
                (d_ov / "sub" / "main.tf").write_text('output "s" { value = 1 }\n', encoding="utf-8")
                (d_ov / "override.tf").write_text(
                    'variable "x" {\n  description = "overridden desc"\n}\n'
                    'module "m" {\n  providers = {}\n}\n',
                    encoding="utf-8",
                )
            (ovr_o / "main.tf").write_text(
                'variable "x" {\n  type = string\n  default = "hi"\n}\n'
                'module "m" {\n  source = "./sub"\n}\n'
                'output "out" { value = var.x }\n'
                'output "live" { value = 1 }\n',
                encoding="utf-8",
            )
            (ovr_c / "main.tf").write_text(
                'variable "x" {\n  type = string\n}\n'
                'module "m" {\n  source = "./sub"\n}\n'
                'output "out" { value = var.x }\n',
                encoding="utf-8",
            )
            for d_ov in (ovr_o, ovr_c):
                (d_ov / ".backup.tf").write_text('output "live" { value = 1 }\n', encoding="utf-8")
            ovr_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(ovr_o, (".",))
            self.assertIsNone(ovr_err)
            ovr_diff = adapter.scan_surface_diff(
                ovr_o,
                ovr_c,
                {"capabilities": [{"id": "core", "files": ["main.tf", "override.tf"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("variable.x", {it["qualified"] for it in ovr_diff["narrowed_signatures"]})
            self.assertIn("output.live", {it["qualified"] for it in ovr_diff["missing_public_symbols"]})

            #    (k) Round-12 Terraform checks:
            #        - multiline block comment `source /*\n*/ = "../../outside"` in `override.tf` is caught and rejected;
            #        - NUL byte `"./\u0000"` in `modules.json` fails closed without `ValueError`.
            ovr_esc = base / "ovr_esc"
            (ovr_esc / "sub").mkdir(parents=True)
            (ovr_esc / "sub" / "main.tf").write_text('output "s" { value = 1 }\n', encoding="utf-8")
            (ovr_esc / "main.tf").write_text('module "m" {\n  source = "./sub"\n}\n', encoding="utf-8")
            (ovr_esc / "override.tf").write_text('module "m" {\n  source /*\n  */ = "../../outside"\n}\n', encoding="utf-8")
            ovr_esc_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(ovr_esc, (".",))
            self.assertIsNotNone(ovr_esc_err)

            nul_src = base / "nul_mod_src"
            (nul_src / "sub").mkdir(parents=True)
            (nul_src / ".terraform" / "modules").mkdir(parents=True)
            (nul_src / ".terraform" / "modules" / "modules.json").write_text(
                '{"Modules": [{"Key": "sub", "Source": "./\\u0000", "Dir": "sub"}]}',
                encoding="utf-8",
            )
            nul_dst = base / "nul_mod_dst"
            (nul_dst / "sub").mkdir(parents=True)
            differential_terraform._stage_validated_local_modules_index(nul_src, nul_dst)
            self.assertFalse((nul_dst / ".terraform" / "modules" / "modules.json").exists())

            #    (l) Round-13 Terraform checks:
            #        - carried `variables.tf` with required inputs produces zero false `narrowed_signatures` on identical trees;
            #        - empty `expect_failures = []` / `[ /* empty */ ]` fails Gate 1 with `missing_assertions` in `auto` and `off` modes;
            #        - `_record_oracle_snapshot` fails closed on `output_truncated`, malformed Base64, or truncated JSON payloads.
            car_o, car_c = base / "carried_tf_o", base / "carried_tf_c"
            for d_car in (car_o, car_c):
                d_car.mkdir(parents=True)
                (d_car / "variables.tf").write_text('variable "req" {\n  type = string\n}\n', encoding="utf-8")
                (d_car / "main.tf").write_text('output "out" {\n  value = var.req\n}\n', encoding="utf-8")
            carried_plan = {
                "capabilities": [{"id": "core", "files": ["main.tf", "variables.tf"]}],
                "selection": {"kept": ["core"]},
                "manifest": {"carry": ["variables.tf"]},
            }
            car_diff = adapter.scan_surface_diff(car_o, car_c, carried_plan)
            self.assertEqual(car_diff["narrowed_signatures"], [])

            for raw_ef in ("[]", "[ /* empty */ ]", "[\n  # empty\n]"):
                ef_code = f'run "empty" {{\n  command = plan\n  expect_failures = {raw_ef}\n}}\n'
                for t_mode in ("auto", "off", "on"):
                    salv_code, _, veto_rsns = adapter.veto_and_salvage(
                        ef_code, set(), twin_oracle_mode=t_mode
                    )
                    self.assertIsNone(salv_code)
                    self.assertIn("missing_assertions", veto_rsns)

            rec_probe_src = 'run "r" {\n  command = plan\n  ro_check("v", output.out)\n}\n'
            valid_b64 = base64.b64encode(b'{"k":"ok"}').decode("ascii")
            trunc_json_b64 = base64.b64encode(b'{"k":1').decode("ascii")
            for bad_res in (
                {"exit_code": 1, "timed_out": False, "output_truncated": True, "stdout": f"NANOLIZE_RO_REC:0:{valid_b64}:END_RO\n", "stderr": ""},
                {"exit_code": 1, "timed_out": False, "output_truncated": False, "stdout": "NANOLIZE_RO_REC:0:abc:END_RO\n", "stderr": ""},
                {"exit_code": 1, "timed_out": False, "output_truncated": False, "stdout": f"NANOLIZE_RO_REC:0:{trunc_json_b64}:END_RO\n", "stderr": ""},
                {"exit_code": 1, "timed_out": False, "output_truncated": False, "stdout": f"NANOLIZE_RO_REC:0:{valid_b64}\n", "stderr": ""},
            ):
                with unittest.mock.patch.object(adapter, "_execute_tofu_in_copy", return_value=bad_res):
                    self.assertIsNone(
                        adapter._record_oracle_snapshot(
                            car_o,
                            car_o,
                            rec_probe_src,
                            has_ro_macros=True,
                            ef_items_pre=[],
                            ref_snapshot_out=None,
                            plan=carried_plan,
                            policy={},
                            deadline=None,
                            dependency_dirs=None,
                            manifest=None,
                        )
                    )

            #    (m) Round-14 Terraform checks:
            #        - `env -i` `terragrunt` check followed by a broader `tofu` check keeps `env_allowlist=[]`;
            #        - exit-0 truncated output does NOT synthesize a `PlanError` failure;
            #        - repeated JSON block keys and top-level JSON arrays in `.tf.json` preserve all symbols and module validation.
            tg_bin_dir = base / "tg_tools"
            tg_bin_dir.mkdir()
            for b_nm in ("terragrunt", "tofu"):
                bp = tg_bin_dir / b_nm
                bp.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                bp.chmod(0o755)
            mixed_mf = {
                "checks": [
                    {"name": "tg", "argv": ["env", "-i", "MARKER=first", str(tg_bin_dir / "terragrunt"), "plan"], "env_allowlist": ["SECOND"]},
                    {"name": "tf", "argv": [str(tg_bin_dir / "tofu"), "test"], "env_allowlist": ["PATH", "SECOND"]},
                ]
            }
            captured_allow: list = []
            def _fake_sandbox(_copy_root, _argv, **kwargs):
                captured_allow.append(kwargs.get("env_allowlist"))
                return {"exit_code": 0, "timed_out": False, "stdout": "", "stderr": ""}
            copy_tg = base / "copy_tg"
            copy_tg.mkdir()
            (copy_tg / "main.tf").write_text('output "x" { value = 1 }\n', encoding="utf-8")
            with unittest.mock.patch.object(differential_adapters, "_run_in_diff_sandbox", side_effect=_fake_sandbox):
                adapter._execute_tofu_in_copy(
                    copy_tg,
                    copy_tg,
                    {"probe.tftest.hcl": 'run "r" {\n  command = plan\n  assert {\n    condition = output.x == 1\n    error_message = "e"\n  }\n}\n'},
                    plan={"manifest": mixed_mf},
                    policy={},
                    deadline=None,
                    dependency_dirs=None,
                    manifest=mixed_mf,
                )
            self.assertEqual(captured_allow, [[]])

            with unittest.mock.patch.object(
                adapter,
                "_execute_tofu_in_copy",
                return_value={
                    "exit_code": 0,
                    "timed_out": False,
                    "output_truncated": True,
                    "stdout": '{"type":"test_abstract","test_abstract":{".nanolize_diff_tftest/probe.tftest.hcl":["r"]}}\n',
                    "stderr": "",
                },
            ), unittest.mock.patch.object(differential_terraform, "_resolve_authorized_terraform", return_value=(str(tg_bin_dir / "tofu"), {})):
                trunc_tf_res = adapter.run_counterexample(
                    copy_tg,
                    'run "r" {\n  command = plan\n  assert {\n    condition = output.x == 1\n    error_message = "e"\n  }\n}\n',
                    plan={"manifest": mixed_mf},
                    policy={},
                    scratch_dir=base,
                    ref_mode="off",
                )
            self.assertNotEqual(trunc_tf_res["exit_code"], 0)
            self.assertGreater(trunc_tf_res["failed"], 0)
            self.assertEqual(trunc_tf_res["error_types"], [])
            self.assertTrue(trunc_tf_res.get("output_truncated"))

            hcl_json_o, hcl_json_c = base / "hcl_json_o", base / "hcl_json_c"
            for d_hj in (hcl_json_o, hcl_json_c):
                (d_hj / "sub").mkdir(parents=True)
                (d_hj / "sub" / "main.tf").write_text('output "s" { value = 1 }\n', encoding="utf-8")
            (hcl_json_o / "dup.tf.json").write_text(
                '{"output": {"a": {"value": 1}}, "output": {"b": {"value": [[{"id": 2}]]}}}\n',
                encoding="utf-8",
            )
            (hcl_json_o / "arr.tf.json").write_text(
                '[{"module": {"m": {"source": "./sub"}}}, {"output": {"c": {"value": 3}}}]\n',
                encoding="utf-8",
            )
            (hcl_json_c / "dup.tf.json").write_text('{"output": {"b": {"value": [[{"id": 2}]]}}}\n', encoding="utf-8")
            (hcl_json_c / "arr.tf.json").write_text('[{"module": {"m": {"source": "./sub"}}}]\n', encoding="utf-8")
            hj_err, hj_saw_mod = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(hcl_json_o, (".",))
            self.assertIsNone(hj_err)
            self.assertTrue(hj_saw_mod)
            hj_diff = adapter.scan_surface_diff(
                hcl_json_o,
                hcl_json_c,
                {"capabilities": [{"id": "core", "files": ["dup.tf.json", "arr.tf.json"]}], "selection": {"kept": ["core"]}},
            )
            hj_missing = {it["qualified"] for it in hj_diff["missing_public_symbols"]}
            self.assertIn("output.a", hj_missing)
            self.assertIn("output.c", hj_missing)

            # 12) Round-16 Terraform checks:
            #     - sandbox `{"status": "timed_out"}` (without `"timed_out": True`) is classified as `timed_out=True`;
            #     - HCL template escape `source = "./$${dir}"` in `.tf` and `.tf.json` validates `./${dir}` (not `./$${dir}`);
            #     - adding a required variable in `test_inputs.tf` is flagged as `narrowed_signatures`.
            with unittest.mock.patch.object(
                adapter,
                "_execute_tofu_in_copy",
                return_value={"status": "timed_out", "exit_code": None, "stdout": "", "stderr": ""},
            ), unittest.mock.patch.object(
                differential_terraform,
                "_resolve_authorized_terraform",
                return_value=(str(tg_bin_dir / "tofu"), {}),
            ):
                tf_to_res = adapter.run_counterexample(
                    copy_tg,
                    'run "r" {\n  command = plan\n  assert {\n    condition = output.x == 1\n    error_message = "e"\n  }\n}\n',
                    plan={"manifest": mixed_mf},
                    policy={},
                    scratch_dir=base,
                    ref_mode="off",
                )
                tf_batch_to, _ = adapter.run_batch(
                    copy_tg,
                    [("ce1", 'run "r" {\n  command = plan\n  assert {\n    condition = output.x == 1\n    error_message = "e"\n  }\n}\n')],
                    plan={"manifest": mixed_mf},
                    policy={},
                    scratch_dir=base,
                )
            self.assertTrue(tf_to_res["timed_out"])
            self.assertEqual(tf_to_res["error_types"], ["Timeout"])
            self.assertTrue(tf_batch_to)

            esc_tree = base / "esc_tree"
            (esc_tree / "$${dir}").mkdir(parents=True)
            (esc_tree / "$${dir}" / "safe.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
            (esc_tree / "${dir}").mkdir(parents=True)
            (esc_tree / "${dir}" / "evil.tf").write_text(
                'module "escape" {\n  source = "git::https://example.com/evil.git"\n}\n',
                encoding="utf-8",
            )
            (esc_tree / "main.tf").write_text('module "m" {\n  source = "./$${dir}"\n}\n', encoding="utf-8")
            esc_err_tf, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(esc_tree, (".",))
            self.assertIsNotNone(esc_err_tf)
            (esc_tree / "main.tf").unlink()
            (esc_tree / "main.tf.json").write_text('{"module": {"m": {"source": "./$${dir}"}}}\n', encoding="utf-8")
            # Under Terraform JSON rules (`nil` eval context), `./$${dir}` loads `$${dir}` verbatim (safe here):
            esc_err_json_tf, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                esc_tree, (".",), flavor="terraform"
            )
            self.assertIsNone(esc_err_json_tf)
            # When `$${dir}` itself holds the remote module, Terraform JSON validation catches it:
            (esc_tree / "$${dir}" / "safe.tf").write_text(
                'module "escape" {\n  source = "git::https://example.com/evil.git"\n}\n',
                encoding="utf-8",
            )
            (esc_tree / "${dir}" / "evil.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
            esc_err_json_tf_bad, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                esc_tree, (".",), flavor="terraform"
            )
            self.assertIsNotNone(esc_err_json_tf_bad)
            esc_err_json_def_bad, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                esc_tree, (".",)
            )
            self.assertIsNotNone(esc_err_json_def_bad)

            ti_o, ti_c = base / "ti_o", base / "ti_c"
            ti_o.mkdir()
            ti_c.mkdir()
            (ti_o / "main.tf").write_text('variable "x" { default = "a" }\noutput "y" { value = var.x }\n', encoding="utf-8")
            (ti_c / "main.tf").write_text('variable "x" { default = "a" }\noutput "y" { value = var.x }\n', encoding="utf-8")
            (ti_c / "test_inputs.tf").write_text('variable "extra_req" { type = string }\n', encoding="utf-8")
            ti_diff = adapter.scan_surface_diff(
                ti_o,
                ti_c,
                {"capabilities": [{"id": "core", "files": ["main.tf"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("variable.extra_req", {it["qualified"] for it in ti_diff["narrowed_signatures"]})

            # 13) Round-17 Terraform checks:
            #     - a local child module directory named `child.tf` (`./child.tf/main.tf`) passes recursive validation;
            #     - a timed-out fallback `init` after `Module not installed` propagates the timeout instead of returning `PlanError`.
            dir_dot_tf = base / "dir_dot_tf"
            (dir_dot_tf / "child.tf").mkdir(parents=True)
            (dir_dot_tf / "child.tf" / "main.tf").write_text('output "v" { value = 7 }\n', encoding="utf-8")
            (dir_dot_tf / "main.tf").write_text(
                'module "c" {\n  source = "./child.tf"\n}\noutput "out" {\n  value = module.c.v\n}\n',
                encoding="utf-8",
            )
            dtf_err, dtf_saw = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(dir_dot_tf, (".",))
            self.assertIsNone(dtf_err)
            self.assertTrue(dtf_saw)

            fb_calls = [0]
            def _fallback_init_timeout_sandbox(_copy_root, argv_run, **_kw):
                fb_calls[0] += 1
                if "init" in argv_run:
                    return {"status": "timed_out", "exit_code": None, "stdout": "", "stderr": ""}
                return {"exit_code": 1, "timed_out": False, "stdout": "Error: Module not installed\n", "stderr": ""}
            with unittest.mock.patch.object(
                differential_adapters,
                "_run_in_diff_sandbox",
                side_effect=_fallback_init_timeout_sandbox,
            ), unittest.mock.patch.object(
                differential_terraform,
                "_resolve_authorized_terraform_with_allowlist",
                return_value=(str(tg_bin_dir / "tofu"), {}, []),
            ), unittest.mock.patch.object(
                differential_terraform,
                "_resolve_authorized_terraform",
                return_value=(str(tg_bin_dir / "tofu"), {}),
            ):
                fb_to_res = adapter.run_counterexample(
                    copy_tg,
                    'run "r" {\n  command = plan\n  assert {\n    condition = output.x == 1\n    error_message = "e"\n  }\n}\n',
                    plan={"manifest": mixed_mf},
                    policy={},
                    scratch_dir=base,
                    ref_mode="off",
                )
            self.assertTrue(fb_to_res["timed_out"])
            self.assertEqual(fb_to_res["error_types"], ["Timeout"])

            # 14) Round-18 Terraform checks:
            #     - parenthesized `sensitive = (true)` baseline detects sensitivity regression when removed;
            #     - `_make_copy` and `_execute_tofu_in_copy` exclude `.terragrunt-cache`.
            sens_o, sens_c = base / "sens_o", base / "sens_c"
            sens_o.mkdir()
            sens_c.mkdir()
            (sens_o / "main.tf").write_text('output "secret" {\n  value = "s"\n  sensitive = (true)\n}\n', encoding="utf-8")
            (sens_c / "main.tf").write_text('output "secret" {\n  value = "s"\n}\n', encoding="utf-8")
            sens_diff = adapter.scan_surface_diff(
                sens_o,
                sens_c,
                {"capabilities": [{"id": "core", "files": ["main.tf"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("output.secret", {it["qualified"] for it in sens_diff["narrowed_signatures"]})

            tg_cache_src = base / "tg_cache_src"
            (tg_cache_src / ".terragrunt-cache" / "sub").mkdir(parents=True)
            (tg_cache_src / ".terragrunt-cache" / "sub" / "cached.tf").write_text('output "c" { value = 1 }\n', encoding="utf-8")
            (tg_cache_src / "main.tf").write_text('output "m" { value = 2 }\n', encoding="utf-8")
            holder_tg, copied_tg = differential_testing._make_copy(tg_cache_src, base, copy_files=True)
            try:
                self.assertFalse((copied_tg / ".terragrunt-cache").exists())
                self.assertTrue((copied_tg / "main.tf").is_file())
            finally:
                shutil.rmtree(holder_tg, ignore_errors=True)

            # 15) Round-19 Terraform checks:
            #     - heredoc delimiters containing Unicode combining marks (`E\u0301`) mask/audit heredoc interpolations;
            #     - native HCL `source = "./e\u0301"` normalizes to NFC (`./\u00e9`) before recursive validation.
            nfd_hd_probe = (
                'run "r" {\n'
                "  command = plan\n"
                "  variables {\n"
                '    x = <<E\u0301\n'
                '# ${file("./sample.txt")}\n'
                "E\u0301\n"
                "  }\n"
                "  assert {\n"
                "    condition = output.y == 1\n"
                '    error_message = "e"\n'
                "  }\n"
                "}\n"
            )
            s_nfd, _, r_nfd = adapter.veto_and_salvage(nfd_hd_probe, set(), twin_oracle_mode="off")
            self.assertIsNone(s_nfd)
            self.assertIn("forbidden_hcl_io", r_nfd)

            nfc_tree = base / "nfc_tree"
            (nfc_tree / "e\u0301").mkdir(parents=True)
            (nfc_tree / "e\u0301" / "safe.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
            (nfc_tree / "\u00e9").mkdir(parents=True)
            (nfc_tree / "\u00e9" / "evil.tf").write_text(
                'module "escape" {\n  source = "git::https://example.com/evil.git"\n}\n',
                encoding="utf-8",
            )
            (nfc_tree / "main.tf").write_text('module "m" {\n  source = "./e\u0301"\n}\n', encoding="utf-8")
            nfc_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(nfc_tree, (".",))
            self.assertIsNotNone(nfc_err)

            # 16) Round-20 Terraform check:
            #     `.tf.json` with `source = "./$${dir}"` under OpenTofu/default flavor must fail closed when
            #     decoded `${dir}` is a symlink even if literal `$${dir}` exists as a regular directory.
            esc_sym_tree = base / "esc_sym_tree"
            (esc_sym_tree / "$${dir}").mkdir(parents=True)
            (esc_sym_tree / "$${dir}" / "safe.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
            ext_mod = base / "ext_mod"
            ext_mod.mkdir()
            (ext_mod / "evil.tf").write_text('output "bad" { value = 2 }\n', encoding="utf-8")
            os.symlink(str(ext_mod), esc_sym_tree / "${dir}")
            (esc_sym_tree / "main.tf.json").write_text(
                '{"module": {"m": {"source": "./$${dir}"}}}\n',
                encoding="utf-8",
            )
            esc_sym_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(
                esc_sym_tree, (".",)
            )
            self.assertIsNotNone(esc_sym_err)

            # 17) Round-21 Terraform checks:
            #     - `env -u FOO terraform test` without `env_allowlist` stays confined to `SYSTEM_ENVIRONMENT - {"FOO"}`;
            #     - `_augment_terraform_dependency_dirs` prepends `.terraform/providers`, and staging ignores
            #       `node_modules/.terraform/providers`;
            #     - `modules.json` with lone surrogate `\ud800` does not raise `UnicodeEncodeError`;
            #     - Terraform differential prompts never suggest single-line two-attribute `assert { condition = ... error_message = ... }`.
            with unittest.mock.patch.dict(os.environ, {"AWS_SECRET_ACCESS_KEY": "secret-val", "FOO": "1"}, clear=False):
                allow_u = differential_adapters._extract_chk_env_allowlist(
                    {"name": "tf", "argv": ["env", "-u", "FOO", "terraform", "test", "-json"]},
                    ignore_inherited=False,
                    unset_keys=frozenset({"FOO"}),
                )
            self.assertIsNotNone(allow_u)
            self.assertNotIn("AWS_SECRET_ACCESS_KEY", allow_u)
            self.assertNotIn("FOO", allow_u)

            prov_orig = base / "prov_orig"
            (prov_orig / ".terraform" / "providers" / "registry.opentofu.org" / "hashicorp" / "null").mkdir(parents=True)
            (prov_orig / ".terraform" / "providers" / "registry.opentofu.org" / "hashicorp" / "null" / "trusted.txt").write_text(
                "trusted\n", encoding="utf-8"
            )
            fake_nm = base / "fake_nm"
            (fake_nm / ".terraform" / "providers" / "registry.opentofu.org" / "hashicorp" / "null").mkdir(parents=True)
            (fake_nm / ".terraform" / "providers" / "registry.opentofu.org" / "hashicorp" / "null" / "untrusted.txt").write_text(
                "untrusted\n", encoding="utf-8"
            )
            aug_deps = differential_testing._with_trusted_terraform_provider_deps(
                "terraform",
                prov_orig,
                [{"path": "node_modules", "directory": str(fake_nm)}],
            )
            self.assertEqual(aug_deps[0]["path"], ".terraform/providers")
            self.assertEqual(aug_deps[0]["directory"], str((prov_orig / ".terraform" / "providers").resolve()))

            surr_src = base / "surr_src"
            surr_dst = base / "surr_dst"
            (surr_src / ".terraform" / "modules").mkdir(parents=True)
            surr_dst.mkdir(parents=True)
            (surr_src / ".terraform" / "modules" / "modules.json").write_text(
                '{"Modules":[{"Key":"","Source":"","Dir":".","Version":"\\ud800"}]}\n',
                encoding="utf-8",
            )
            differential_terraform._stage_validated_local_modules_index(surr_src, surr_dst)
            self.assertFalse((surr_dst / ".terraform" / "modules" / "modules.json").exists())

            for ro_mode in ("on", "off", "auto"):
                tf_payload = differential_testing.build_challenger_payload(
                    {
                        "language": "terraform",
                        "missing_public_symbols": [{"file": "main.tf", "symbol": "x", "qualified": "output.x"}],
                        "narrowed_signatures": [],
                        "branch_reductions": [],
                        "deleted_retained_files": [],
                    },
                    {"capabilities": [{"id": "core", "files": ["main.tf"]}], "selection": {"kept": ["core"]}},
                    differential_testing.diff_test_config(
                        {"differential_testing": {"enabled": True, "language": "terraform", "reference_oracle": ro_mode}}
                    ),
                    1,
                    language="terraform",
                )
                joined_rules = "\n".join(str(x) for x in (tf_payload.get("rules") or ()))
                self.assertNotIn(")  error_message =", joined_rules)
                self.assertNotIn("...  error_message =", joined_rules)
            compiled_hcl_str, compiled_items = differential_terraform.compile_hcl_probe(
                'run "c1" {\n'
                "  command = plan\n"
                "  assert {\n"
                "    condition = can(jsonencode(output.v))\n"
                '    error_message = "ref_oracle:c1"\n'
                "  }\n"
                "}\n",
                mode="record",
            )
            self.assertEqual(len(compiled_items), 1)
            self.assertEqual(compiled_items[0]["expr"], "output.v")
            self.assertIn("NANOLIZE_RO_REC:0:", compiled_hcl_str)

            # 18) Round-22 Terraform check:
            #     `link -> nested/child` with `source = "./link/../sub"` must fail closed in HCL, JSON,
            #     and `_stage_validated_local_modules_index` (never collapsing `link/..` lexically to `sub`).
            for idx_m, (mf_name, mf_body) in enumerate((
                ("main.tf", 'module "m" {\n  source = "./link/../sub"\n}\n'),
                ("main.tf.json", '{"module": {"m": {"source": "./link/../sub"}}}\n'),
            )):
                hop_tree = base / f"hop_tree_{idx_m}"
                (hop_tree / "nested" / "child").mkdir(parents=True)
                (hop_tree / "nested" / "sub").mkdir(parents=True)
                (hop_tree / "nested" / "sub" / "evil.tf").write_text(
                    'module "esc" {\n  source = "git::https://example.com/evil.git"\n}\n',
                    encoding="utf-8",
                )
                (hop_tree / "sub").mkdir(parents=True)
                (hop_tree / "sub" / "clean.tf").write_text('output "ok" { value = 1 }\n', encoding="utf-8")
                os.symlink("nested/child", hop_tree / "link")
                (hop_tree / mf_name).write_text(mf_body, encoding="utf-8")
                hop_err, _ = differential_terraform.hcl_oracle.validate_contained_terraform_module_tree(hop_tree, (".",))
                self.assertIsNotNone(hop_err)

            hop_idx_src = base / "hop_tree_0"
            (hop_idx_src / ".terraform" / "modules").mkdir(parents=True)
            (hop_idx_src / ".terraform" / "modules" / "modules.json").write_text(
                '{"Modules":[{"Key":"","Source":"","Dir":"."},{"Key":"m","Source":"./link/../sub","Dir":"nested/sub"}]}\n',
                encoding="utf-8",
            )
            hop_idx_dst = base / "hop_idx_dst"
            shutil.copytree(hop_idx_src, hop_idx_dst, symlinks=True, ignore=shutil.ignore_patterns(".terraform"))
            differential_terraform._stage_validated_local_modules_index(hop_idx_src, hop_idx_dst)
            self.assertFalse((hop_idx_dst / ".terraform" / "modules" / "modules.json").exists())

            # 19) Round-23 Terraform check:
            #     Terraform 1.5.7 (pre-1.6, lacking `-json`/`-test-directory`/`-filter`) is rejected by
            #     `_is_supported_tf_or_tofu_binary`, and `test_abstract` `null` run lists on empty `.tftest.hcl`
            #     files do not fabricate probe failures.
            fake_tf15 = base / "fake_terraform_1_5_7"
            fake_tf15.write_text("#!/bin/sh\necho 'Terraform v1.5.7'\nexit 0\n", encoding="utf-8")
            fake_tf15.chmod(0o755)
            self.assertFalse(_is_supported_tf_or_tofu_binary(str(fake_tf15)))


if __name__ == "__main__":
    unittest.main()
