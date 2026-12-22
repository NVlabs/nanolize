# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Integration tests for differential testing across product mode and nested project worktrees."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from nanolize import (
    cli,
    differential_adapters,
    differential_codegraph,
    differential_testing,
    execution,
    job_tools,
    mcp_server,
    product_contract,
    repository,
)
from nanolize.job_tools import acceptance, authoring, verify


class ProductModeIsolationTests(unittest.TestCase):
    def test_differential_testing_is_never_enabled_or_offered_in_product_jobs(self):
        product_cfg = {
            "product": {"kind": "video"},
            "strategy": {"name": "product"},
            "check_validation": {"differential_testing": {"enabled": True}},
        }
        self.assertFalse(differential_testing.enabled(product_cfg))
        self.assertFalse(differential_testing.available(product_cfg))
        spec = job_tools.lookup("challenge_candidate")
        self.assertIsNotNone(spec)
        self.assertFalse(job_tools.offered(spec, product_cfg))

        controller_cfg = {
            "strategy": {"name": "controller"},
            "check_validation": {"differential_testing": {"enabled": True}},
        }
        self.assertTrue(differential_testing.enabled(controller_cfg))
        self.assertTrue(differential_testing.available(controller_cfg))
        self.assertTrue(job_tools.offered(spec, controller_cfg))

    def test_cli_check_validation_preserves_product_refusal_and_default_compatibility(self):
        default_cv = cli._check_validation(None)
        self.assertEqual(default_cv, {})
        self.assertIsNone(product_contract.refusal({"check_validation": default_cv}))

        off_cv = cli._check_validation("off")
        self.assertIs(off_cv, False)
        self.assertIsNone(product_contract.refusal({"check_validation": off_cv}))

        explicit_diff_off_cv = cli._check_validation(None, diff_test="off")
        self.assertEqual(explicit_diff_off_cv, {})
        self.assertIsNone(product_contract.refusal({"check_validation": explicit_diff_off_cv}))

        diff_cv = cli._check_validation(None, diff_test="on")
        self.assertIsNotNone(product_contract.refusal({"check_validation": diff_cv}))

    def test_fixed_strategy_refuses_differential_testing_and_omitted_strategy_stays_unavailable(self):
        # Omitted "strategy" defaults to "fixed" in job_tools.strategy_of; available() and acceptance_gap()
        # must return False / None so fixed jobs never record a spurious differential_testing_incomplete gap.
        omitted_strategy_cfg = {"check_validation": {"differential_testing": True}}
        self.assertEqual(job_tools.strategy_of(omitted_strategy_cfg), "fixed")
        self.assertFalse(differential_testing.available(omitted_strategy_cfg))
        self.assertIsNone(differential_testing.acceptance_gap(omitted_strategy_cfg, None))

        explicit_fixed_cfg = {"strategy": "fixed", "check_validation": {"differential_testing": True}}
        self.assertFalse(differential_testing.available(explicit_fixed_cfg))
        self.assertIsNone(differential_testing.acceptance_gap(explicit_fixed_cfg, None))

        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td) / "repo"
            repo_dir.mkdir()
            (repo_dir / "mod.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(
                ["git", "-c", "user.name=t", "-c", "user.email=t@e.invalid", "init", "--quiet"],
                cwd=str(repo_dir),
                check=True,
            )
            subprocess.run(["git", "add", "-A"], cwd=str(repo_dir), check=True)
            subprocess.run(
                ["git", "-c", "user.name=t", "-c", "user.email=t@e.invalid", "commit", "--quiet", "-m", "init"],
                cwd=str(repo_dir),
                check=True,
            )
            manifest = {
                "schema_version": 1,
                "name": "Tiny",
                "goal": "Keep mod",
                "capabilities": [{"id": "core", "label": "Core", "parent": None, "required": True, "paths": ["mod.py"]}],
                "checks": [],
            }
            with self.assertRaisesRegex(ValueError, "requires strategy controller"):
                execution.ExecutionController(
                    repo_dir,
                    manifest=manifest,
                    state_root=Path(td) / "state",
                    runner_argv=["python3", "-c", "pass"],
                    strategy="fixed",
                    check_validation={"differential_testing": True},
                )

        # MCP doc accurately describes opt-in controller configuration
        doc = mcp_server.start_execution_review.__doc__ or ""
        self.assertIn("differential_testing", doc)
        self.assertIn("off by default and opt-in", doc)

    def test_authoring_guards_short_circuit_for_product_jobs(self):
        ctx = SimpleNamespace(
            config={"product": {"kind": "video"}, "strategy": {"name": "product"}},
            state=SimpleNamespace(progress={}, history=()),
        )
        self.assertIsNone(authoring.require_scope_criteria(ctx, ["repair", "reviewer"]))
        self.assertFalse(authoring.is_pure_differential_repair(ctx, "repair"))


class NestedProjectWorktreeDifferentialTests(unittest.TestCase):
    def _git(self, cwd: Path, *args: str) -> str:
        res = subprocess.run(
            [
                "git",
                "-c",
                "user.name=test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-C",
                str(cwd),
                *args,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return res.stdout.strip()

    def test_shared_layout_original_export_extracts_nested_project_only_and_ignores_inner_git(self):
        with tempfile.TemporaryDirectory() as td:
            top = Path(td).resolve()
            checkout = top / "monorepo"
            (checkout / "packages" / "subpkg").mkdir(parents=True)
            (checkout / "README.md").write_text("outer monorepo\n", encoding="utf-8")
            (checkout / "packages" / "subpkg" / "mod.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
            self._git(checkout, "init", "--quiet", "--initial-branch=main")
            self._git(checkout, "add", "-A")
            self._git(checkout, "commit", "--quiet", "-m", "init")
            head = self._git(checkout, "rev-parse", "HEAD")

            job_dir = top / "state" / "jobs" / "job-nested"
            job_dir.mkdir(parents=True)
            config = {
                "root": str(checkout / "packages" / "subpkg"),
                "project_subdir": "packages/subpkg/",
                "job_dir": str(job_dir),
                "branch": "nanolize/job-nested",
                "base_commit": head,
                "worktree_layout": "shared",
            }
            (job_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")
            wt_checkout = job_dir / "worktree"
            self._git(checkout, "worktree", "add", "--quiet", "-b", config["branch"], str(wt_checkout), head)

            # Mutate candidate file in shared worktree and inject an inner .git directory inside nested project
            nested_wt = execution._job_worktree(config)
            (nested_wt / "mod.py").write_text("def f(x):\n    return x + 999\n", encoding="utf-8")
            marker = top / "marker-should-not-run"
            self._git(nested_wt, "init", "--quiet")
            with (nested_wt / ".git" / "config").open("a", encoding="utf-8") as fh:
                fh.write(f'[core]\n\tfsmonitor = "touch {marker}"\n')

            ctx = SimpleNamespace(
                config=config,
                job_dir=job_dir,
                worktree=nested_wt,
                state=SimpleNamespace(progress={}),
            )
            with verify._original_tree_for_differential(ctx, {"git_head": head}) as exported:
                self.assertTrue((exported / "mod.py").is_file())
                self.assertEqual((exported / "mod.py").read_text(encoding="utf-8"), "def f(x):\n    return x + 1\n")
                self.assertFalse((exported / "README.md").exists())
                self.assertFalse((exported / "packages").exists())
            self.assertFalse(marker.exists())


class TypeScriptMtsCtsSurfaceAndBinaryMediaFilterTests(unittest.TestCase):
    def test_mts_and_cts_missing_exports_detected_while_binary_streams_ignored_across_radar_and_codegraph(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            pkg_json = json.dumps(
                {
                    "name": "ts-mod-suite",
                    "version": "1.0.0",
                    "type": "module",
                    "devDependencies": {"typescript": "^5.6.0"},
                }
            )
            for tree, keep_lost in ((orig, True), (cand, False)):
                (tree / "src").mkdir(parents=True, exist_ok=True)
                (tree / "package.json").write_text(pkg_json, encoding="utf-8")
                body = (
                    "export function keep(x: number): number { return x + 1; }\n"
                    + ("export function lost(x: number): number { return x * 2; }\n" if keep_lost else "")
                )
                (tree / "src" / "main.ts").write_text(body, encoding="utf-8")
                (tree / "src" / "esm.mts").write_text(body, encoding="utf-8")
                (tree / "src" / "cjs.cts").write_text(
                    "export function keep(x: number): number { return x + 1; }\n"
                    + ("export function lost(x: number): number { return x * 2; }\n" if keep_lost else ""),
                    encoding="utf-8",
                )
                # TypeScript declaration files must NOT be treated as runtime modules
                (tree / "src" / "types.d.mts").write_text("export declare function declOnly(): void;\n", encoding="utf-8")
                (tree / "src" / "types.d.cts").write_text("export declare function declCjs(): void;\n", encoding="utf-8")
                # Binary MPEG-TS (.mts) and binary media (.cts) files with null bytes
                (tree / "src" / "clip.mts").write_bytes(b"\x47" + b"\x00" * 187)
                (tree / "src" / "cam.cts").write_bytes(b"\x00\xff\x10\x80" * 32)
            # Candidate also adds a renamed source module `src/merged.mts`
            (cand / "src" / "merged.mts").write_text("export const extra = 1;\n", encoding="utf-8")

            # Sanity-check repository classifier agrees with our media vs module distinction
            self.assertTrue(repository.module_file(orig, "src/esm.mts"))
            self.assertTrue(repository.module_file(orig, "src/cjs.cts"))
            self.assertFalse(repository.module_file(orig, "src/clip.mts"))
            self.assertFalse(repository.module_file(orig, "src/cam.cts"))

            plan = {
                "capabilities": [
                    {
                        "id": "core",
                        "surface": "external",
                        "files": [
                            "src/main.ts",
                            "src/esm.mts",
                            "src/cjs.cts",
                            "src/types.d.mts",
                            "src/types.d.cts",
                            "src/clip.mts",
                            "src/cam.cts",
                        ],
                    }
                ],
                "selection": {
                    "kept": ["core"],
                    "removed": [],
                    "retained_files": [
                        "src/main.ts",
                        "src/esm.mts",
                        "src/cjs.cts",
                        "src/types.d.mts",
                        "src/types.d.cts",
                        "src/clip.mts",
                        "src/cam.cts",
                    ],
                },
            }

            # 1. Surface radar check: NodeTSDifferentialAdapter.scan_surface_diff detects deleted `lost`
            #    across .ts, .mts, and .cts while ignoring binary clip.mts/cam.cts and .d.mts/.d.cts!
            adapter = differential_adapters.NodeTSDifferentialAdapter()
            diff = adapter.scan_surface_diff(orig, cand, plan)
            missing_quals = {item["qualified"] for item in diff["missing_public_symbols"]}
            self.assertIn("src/main.ts:lost", missing_quals)
            self.assertIn("src/esm.mts:lost", missing_quals)
            self.assertIn("src/cjs.cts:lost", missing_quals)
            self.assertFalse(any("clip.mts" in q or "cam.cts" in q for q in missing_quals))
            self.assertFalse(any(".d.mts" in q or ".d.cts" in q for q in missing_quals))

            # 2. Codegraph file discovery check: retained & candidate file discovery includes
            #    .ts/.mts/.cts (including renamed src/merged.mts) and strictly excludes binary clip.mts/cam.cts!
            orig_cg_files, _ = differential_codegraph.retained_files_from_plan(orig, plan)
            cand_cg_files, _ = differential_codegraph.candidate_files_for_codegraph(cand, plan)
            self.assertEqual(sorted(orig_cg_files), ["src/cjs.cts", "src/esm.mts", "src/main.ts"])
            self.assertEqual(sorted(cand_cg_files), ["src/cjs.cts", "src/esm.mts", "src/main.ts", "src/merged.mts"])


if __name__ == "__main__":
    unittest.main()
