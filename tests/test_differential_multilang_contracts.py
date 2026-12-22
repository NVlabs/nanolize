# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""General (zero-overfit) unit and falsification tests for multi-language contract refinements:
- Intra-repository build-description closure & scope-baseline total criterion-loss guards.
- Go same-package / C translation-unit test coupling & zero-leakage CompileError diagnostics.
- Consumer public-entrypoint resolution (Node exports specificity/null/types) & full-import fence + barrel salvage.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nanolize import (
    build_closure,
    capabilities,
    case_reports,
    check_scope,
    check_trial,
    differential_testing,
    execution,
    public_entrypoints,
    repair_policy,
    test_coupling,
)


def _init_git_repo(root: Path, files: dict[str, str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    for argv in (
        ["init", "-q"],
        ["add", "."],
        ["-c", "user.name=Test", "-c", "user.email=t@example.test", "commit", "-qm", "init"],
    ):
        subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True)
    return root


class P0BuildClosureAndScopeLossTests(unittest.TestCase):
    def test_cmake_build_closure_detects_missing_subdir_cmakelists_without_carrying_removed_source(self):
        with tempfile.TemporaryDirectory() as td:
            root = _init_git_repo(
                Path(td) / "repo",
                {
                    "CMakeLists.txt": (
                        "cmake_minimum_required(VERSION 3.10)\n"
                        "project(demo C)\n"
                        "include(fuzzing/compiler_flags.cmake)\n"
                        "configure_file(${CMAKE_CURRENT_SOURCE_DIR}/config.h.in config.h)\n"
                        "add_subdirectory(tests)\n"
                        "add_subdirectory(fuzzing)\n"
                        "add_subdirectory(${DYNAMIC_PLUGIN_DIR})\n"
                    ),
                    "fuzzing/compiler_flags.cmake": "# flags\n",
                    "config.h.in": "#define DEMO_VER 1\n",
                    "demo.h": "int demo_parse(const char *s);\n",
                    "demo.c": '#include "demo.h"\nint demo_parse(const char *s) { return s ? 1 : 0; }\n',
                    "tests/CMakeLists.txt": "# tests\n",
                    "tests/test_demo.c": '#include "../demo.h"\nint main(void) { return demo_parse("a") == 1 ? 0 : 1; }\n',
                    "fuzzing/CMakeLists.txt": "# fuzzing targets\n",
                    "fuzzing/fuzz_main.c": '#include "../demo.h"\nint main(void) { return 0; }\n',
                    "extra/extra.c": "int extra_fn(void) { return 7; }\n",
                },
            )
            manifest = {
                "schema_version": 1,
                "name": "DemoC",
                "goal": "Rewrite demo C library",
                "capabilities": [
                    {"id": "root", "label": "Root", "parent": None, "required": True},
                    {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["demo.c", "demo.h"]},
                    {"id": "project", "label": "Project", "parent": "root", "paths": ["fuzzing"]},
                    {"id": "extra", "label": "Extra", "parent": "root", "paths": ["extra"]},
                ],
                "carry": ["CMakeLists.txt", "config.h.in", "fuzzing/fuzz_main.c"],
                "carried_capabilities": [{"capability": "project", "reason": "needed_by_scope"}],
                "checks": [
                    {"name": "ctest-core", "argv": ["true"], "capabilities": ["core"]},
                ],
            }
            plan = capabilities.plan_capabilities(root, manifest, excluded=["extra"])
            bc = build_closure.inspect_build_closure(root, plan)
            missing_paths = [m["path"] for m in bc["missing_in_reduced_tree"]]
            self.assertIn("fuzzing/CMakeLists.txt", missing_paths)
            self.assertIn("fuzzing/compiler_flags.cmake", missing_paths)
            # Dynamic `${DYNAMIC_PLUGIN_DIR}` is reported as ambiguous, never guessed
            self.assertEqual(len(bc["ambiguous_references"]), 1)
            self.assertEqual(bc["ambiguous_references"][0]["raw_target"], "${DYNAMIC_PLUGIN_DIR}")
            # Excluded capability C source `extra/extra.c` is NEVER auto-carried
            self.assertNotIn("extra/extra.c", bc["suggested_carry"])

            # `inspect_check_scope` surfaces `missing_build_closure_files`
            scope_ev = check_scope.inspect_check_scope(root, plan)
            self.assertEqual(scope_ev["status"], "needs_review")
            self.assertIn("missing_build_closure_files", [i["code"] for i in scope_ev["issues"]])

            # `close_build_carry` closes the missing build descriptions cleanly
            closed_manifest, _ = build_closure.close_build_carry(root, manifest, excluded=["extra"])
            closed_plan = capabilities.plan_capabilities(root, closed_manifest, excluded=["extra"])
            bc_after = build_closure.inspect_build_closure(root, closed_plan)
            self.assertEqual(bc_after["missing_in_reduced_tree"], [])

            # `check_trial.ready_for_rewrite` refuses `summary.failed == 0` when reduced tree lost all criteria
            synthetic_trial = {
                "status": "completed",
                "summary": {"failed": 0, "items": 1},
                "scope": {
                    "status": "tried",
                    "sound": True,
                    "failing": ["ctest-core"],
                    "failing_count": 1,
                    "checks": [{"name": "ctest-core", "on_original": "passed", "in_reduced_tree": "failed", "fails_for_scope": True}],
                },
            }
            ready, blockers = check_trial.ready_for_rewrite(synthetic_trial, plan=plan, root=root)
            self.assertFalse(ready)
            codes = {b["code"] for b in blockers}
            self.assertIn("missing_build_closure_files", codes)
            self.assertIn("scope_lost_all_criteria", codes)

            # Once `scope_baseline_no_criterion` occurs on a comparison with 0 surviving criteria,
            # `_repair_decision` stops immediately instead of spinning!
            unverified_report = {
                "verification_scope": "full",
                "status": "unverified",
                "actual_size": {"complete": True, "total_tokens": 100},
                "checks": [
                    {
                        "name": "ctest-core",
                        "scope": "retained",
                        "status": "unverified",
                        "reason": "fails_in_scope_baseline",
                        "criterion": False,
                        "baseline": {"status": "passed", "exit_code": 0},
                        "current": {"status": "failed", "exit_code": 1},
                    }
                ],
                "not_criteria": [{"name": "ctest-core", "reason": "fails_in_scope_baseline"}],
                "issues": [],
            }
            dec = execution._repair_decision(
                {"max_attempts": 8},
                closed_plan,
                unverified_report,
                True,
                {"status": "not_configured"},
                1,
                progress={"author_attempts": 1, "repair_attempts": 0, "phase": "implement"},
                time_left=True,
                tokens_left=True,
            )
            self.assertFalse(dec["retry"])
            self.assertEqual(dec["stop_reason"], "scope_baseline_no_criterion")

    def test_cargo_makefile_meson_build_closure_and_scope_baseline_pause(self):
        with tempfile.TemporaryDirectory() as td:
            root = _init_git_repo(
                Path(td) / "polybuild",
                {
                    "Cargo.toml": (
                        '[workspace]\nmembers = ["crates/core", "crates/subbuild", "crates/cli"]\n\n'
                        '[package]\nname = "poly"\nversion = "0.1.0"\nbuild = "build.rs"\n'
                        '[dependencies]\ncore = { path = "crates/core" }\n'
                    ),
                    "build.rs": "fn main() {}\n",
                    "crates/core/Cargo.toml": '[package]\nname = "core"\nversion = "0.1.0"\n',
                    "crates/core/src/lib.rs": "pub fn add(a: i32, b: i32) -> i32 { a + b }\n",
                    "crates/subbuild/Cargo.toml": '[package]\nname = "subbuild"\nversion = "0.1.0"\n',
                    "crates/subbuild/src/lib.rs": "pub fn helper() -> i32 { 1 }\n",
                    "crates/subbuild/common.mk": "CFLAGS=-O2\n",
                    "crates/subbuild/meson.build": "# sub meson\n",
                    "crates/cli/Cargo.toml": '[package]\nname = "cli"\nversion = "0.1.0"\n',
                    "crates/cli/src/main.rs": "fn main() {}\n",
                    "Makefile": "include crates/subbuild/common.mk\nall:\n\t@true\n",
                    "meson.build": "project('poly', 'c')\nsubdir('crates/subbuild')\n",
                },
            )
            manifest = {
                "schema_version": 1,
                "name": "PolyBuild",
                "goal": "Keep core crate only",
                "capabilities": [
                    {"id": "root", "label": "Root", "parent": None, "required": True},
                    {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["crates/core"]},
                    {"id": "subbuild", "label": "SubBuild", "parent": "root", "paths": ["crates/subbuild"]},
                    {"id": "cli", "label": "CLI", "parent": "root", "paths": ["crates/cli", "build.rs"]},
                ],
                "carry": ["Cargo.toml", "Makefile", "meson.build", "crates/subbuild/src/lib.rs"],
                "carried_capabilities": [{"capability": "subbuild", "reason": "needed_by_scope"}],
                "checks": [{"name": "cargo-check", "argv": ["true"], "capabilities": ["core"]}],
            }
            plan = capabilities.plan_capabilities(root, manifest, excluded=["cli"])
            bc = build_closure.inspect_build_closure(root, plan)
            missing = {m["path"] for m in bc["missing_in_reduced_tree"]}
            self.assertEqual(
                missing,
                {
                    "crates/core/Cargo.toml",
                    "crates/subbuild/Cargo.toml",
                    "crates/subbuild/common.mk",
                    "crates/subbuild/meson.build",
                    "crates/cli/Cargo.toml",
                },
            )
            # `crates/cli/Cargo.toml` belongs solely to removed `cli`, so it is flagged unclosable via carry alone;
            # `build.rs` is executable `.rs` code owned by removed `cli`, reported in `removed_source_references`.
            self.assertEqual([r["path"] for r in bc["unclosable_removed_references"]], ["crates/cli/Cargo.toml"])
            self.assertEqual([r["path"] for r in bc["removed_source_references"]], ["build.rs"])
            self.assertEqual(
                set(bc["suggested_carry"]),
                {
                    "crates/core/Cargo.toml",
                    "crates/subbuild/Cargo.toml",
                    "crates/subbuild/common.mk",
                    "crates/subbuild/meson.build",
                },
            )
            closed_manifest, _ = build_closure.close_build_carry(root, manifest, excluded=["cli"])
            closed_plan = capabilities.plan_capabilities(root, closed_manifest, excluded=["cli"])
            bc_closed = build_closure.inspect_build_closure(root, closed_plan)
            self.assertEqual(bc_closed["suggested_carry"], [])
            self.assertEqual([m["path"] for m in bc_closed["missing_in_reduced_tree"]], ["crates/cli/Cargo.toml"])


class P0TestCouplingAndCompileDiagnosticsTests(unittest.TestCase):
    def test_go_same_package_vs_external_shadowing_tags_and_receivers(self):
        with tempfile.TemporaryDirectory() as td:
            root = _init_git_repo(
                Path(td) / "gorepo",
                {
                    "go.mod": "module example.com/pkg\n\ngo 1.22\n",
                    "core.go": (
                        "package pkg\n\n"
                        "type alpha struct{ n int }\n"
                        "type beta struct{ n int }\n"
                        "func (a *alpha) step(v int) int { return a.n + v }\n"
                        "func (b *beta) step(v int) int { return b.n - v }\n"
                        "func unescape(s string) string { return s }\n"
                        "func shadowedFn(x int) int { return x }\n"
                        "func winOnlyUsed(x int) int { return x }\n"
                        "func commentOnly(x int) int { return x }\n"
                        "var secretTable = []int{1, 2}\n"
                        "func Parse(s string) string { return unescape(s) }\n"
                    ),
                    "core_test.go": (
                        "package pkg\n\n"
                        'import (\n\t"strings"\n\t"testing"\n)\n\n'
                        "func localTestHelper(s string) string { return s }\n\n"
                        "func TestWhitebox(t *testing.T) {\n"
                        "\t// commentOnly(123) in comment and \"commentOnly(456)\" in string\n"
                        "\t_ = `commentOnly(789)`\n"
                        "\t_ = strings.ToLower(\"A\")\n"
                        "\t_ = localTestHelper(\"x\")\n"
                        "\tshadowedFn := func(v int) int { return v + 1 }\n"
                        "\t_ = shadowedFn(3)\n"
                        "\tgot := unescape(\"hi\")\n"
                        "\tif len(secretTable) == 0 || got == \"\" { t.Fatal() }\n"
                        "\ta := alpha{n: 1}\n"
                        "\t_ = a.step(2)\n"
                        "}\n"
                    ),
                    "blackbox_test.go": (
                        "package pkg_test\n\n"
                        'import (\n\t"testing"\n\t"example.com/pkg"\n)\n\n'
                        "func TestBlackbox(t *testing.T) {\n"
                        "\tif pkg.Parse(\"ok\") != \"ok\" { t.Fatal() }\n"
                        "}\n"
                    ),
                    "win_only_windows_test.go": (
                        "package pkg\n\n"
                        'import "testing"\n'
                        "func TestWin(t *testing.T) { _ = winOnlyUsed(1) }\n"
                    ),
                    "ignored_tag_test.go": (
                        "//go:build ignore\n\n"
                        "package pkg\n\n"
                        'import "testing"\n'
                        "func TestIgnored(t *testing.T) { _ = commentOnly(1) }\n"
                    ),
                },
            )
            manifest = {
                "schema_version": 1,
                "name": "GoPkg",
                "goal": "Rewrite Go package",
                "capabilities": [
                    {"id": "root", "label": "Root", "parent": None, "required": True},
                    {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["core.go"]},
                ],
                "checks": [{"name": "go-test", "argv": ["go", "test", "-json", "./..."], "capabilities": ["core"]}],
            }
            plan = capabilities.plan_capabilities(root, manifest, excluded=[])
            rep = test_coupling.inspect_test_internal_coupling(root, plan, goos="linux", goarch="amd64")
            self.assertTrue(rep["has_internal_coupling"])
            pkg_rep = rep["go_same_package"][0]
            self.assertEqual(pkg_rep["same_package_test_files"], ["core_test.go"])
            self.assertEqual(pkg_rep["external_test_files"], ["blackbox_test.go"])
            deps = {d["symbol"]: d for d in pkg_rep["unexported_dependencies"]}
            # Must detect `unescape`, `secretTable`, `alpha`, and `alpha.step` (NOT `beta.step`, NOT `shadowedFn`,
            # NOT `winOnlyUsed`, NOT `commentOnly`, NOT `localTestHelper`)!
            self.assertEqual(sorted(deps.keys()), ["alpha", "alpha.step", "secretTable", "unescape"])
            self.assertTrue(all(d["confidence"] == "confirmed" for d in deps.values()))

            # Now verify Go `build-fail` diagnostics:
            # 1) `case_reports.read` marks `build.status == "failed"` while keeping `("available", {}, 0)`
            go_build_fail_stdout = (
                '{"ImportPath":"example.com/pkg [example.com/pkg.test]","Action":"build-output","Output":"./core_test.go:19:9: undefined: unescape\\n./core_test.go:20:9: undefined: secretTestOnlyLocal\\n"}\n'
                '{"ImportPath":"example.com/pkg [example.com/pkg.test]","Action":"build-fail"}\n'
                '{"Time":"2026-12-15T00:00:00Z","Action":"start","Package":"example.com/pkg"}\n'
                '{"Time":"2026-12-15T00:00:00Z","Action":"fail","Package":"example.com/pkg"}\n'
            )
            parsed = case_reports.read(["go", "test", "-json", "./..."], {"stdout": go_build_fail_stdout})
            self.assertEqual((parsed["case_evidence"], parsed["case_status"], parsed["cases"]["executed"]), ("available", {}, 0))
            self.assertEqual(parsed["build"], {"status": "failed", "packages": ["example.com/pkg"]})

            # 2) `classify_verification_failures(..., errors=True)` surfaces `unescape` (verified in `core.go`),
            #    STRIPS `secretTestOnlyLocal` (test-only variable -> zero test leakage!), and
            #    `execution._unresolved_failures` does NOT report 2 fake behavioral test failures!
            baseline_res = {
                "status": "passed",
                "exit_code": 0,
                "case_evidence": "available",
                "case_status": {"example.com/pkg::TestWhitebox": "passed", "example.com/pkg::TestBlackbox": "passed"},
                "cases": {"passed": 2, "failed": 0, "errors": 0, "skipped": 0, "executed": 2},
            }
            current_res = {
                "status": "failed",
                "exit_code": 1,
                "stdout": go_build_fail_stdout,
                "stderr": "",
                "output_errors": [],
                **parsed,
            }
            verif_report = {
                "verification_scope": "full",
                "status": "regressed",
                "checks": [
                    {
                        "name": "go-test",
                        "scope": "retained",
                        "status": "regressed",
                        "reason": "build_failed",
                        "baseline": baseline_res,
                        "current": current_res,
                    }
                ],
                "issues": [],
            }
            cls = repair_policy.classify_verification_failures(plan, verif_report, errors=True)
            self.assertEqual(len(cls["failed_checks"]), 1)
            fchk = cls["failed_checks"][0]
            self.assertEqual(fchk.get("build"), "failed")
            err_list = fchk.get("errors") or []
            disclosed_missing = [e.get("missing") for e in err_list if e.get("missing")]
            self.assertEqual(disclosed_missing, ["unescape"])
            self.assertNotIn("secretTestOnlyLocal", json.dumps(cls))
            self.assertEqual(err_list[0].get("coupling"), "private_structure")

            unresolved = execution._unresolved_failures(plan, verif_report)
            self.assertEqual(unresolved[0]["tests"], [])
            self.assertIn("build failed", unresolved[0]["problem"])

    def test_c_translation_unit_include_coupling_and_gcc_rustc_zero_leakage_diagnostics(self):
        with tempfile.TemporaryDirectory() as td:
            root = _init_git_repo(
                Path(td) / "crepo",
                {
                    "codec.h": "int codec_public(const char *s);\n",
                    "codec.c": (
                        '#include "codec.h"\n'
                        "static int decode_nibble(char c) { return c >= '0' ? c - '0' : -1; }\n"
                        "static int unused_static(int x) { return x; }\n"
                        "int codec_public(const char *s) { return s ? decode_nibble(s[0]) : -1; }\n"
                    ),
                    "tests/test_internal.c": (
                        '#include "../codec.c"\n'
                        "static int secret_test_fixture(void) { return 42; }\n"
                        "int main(void) { return decode_nibble('5') == 5 ? 0 : secret_test_fixture(); }\n"
                    ),
                },
            )
            manifest = {
                "schema_version": 1,
                "name": "CodecC",
                "goal": "Rewrite C codec",
                "capabilities": [
                    {"id": "root", "label": "Root", "parent": None, "required": True},
                    {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["codec.c", "codec.h"]},
                ],
                "checks": [{"name": "c-unit", "argv": ["true"], "capabilities": ["core"]}],
            }
            plan = capabilities.plan_capabilities(root, manifest, excluded=[])
            compat = test_coupling.author_compatibility_requirements(root, plan)
            self.assertIsNotNone(compat)
            # Zero test leakage: neither `tests/test_internal.c` nor `secret_test_fixture` may appear!
            dumped = json.dumps(compat)
            self.assertNotIn("test_internal.c", dumped)
            self.assertNotIn("secret_test_fixture", dumped)
            self.assertNotIn("unused_static", dumped)
            self.assertIn("decode_nibble", dumped)

            # GCC/Clang implicit/undeclared diagnostic discloses `decode_nibble` (in production `codec.c`)
            # while stripping `secret_test_fixture` (test-only helper)
            gcc_stderr = (
                "tests/test_internal.c:3:25: error: implicit declaration of function 'decode_nibble'\n"
                "tests/test_internal.c:4:12: error: 'secret_test_fixture' undeclared (first use in this function)\n"
            )
            verif_report = {
                "verification_scope": "full",
                "status": "regressed",
                "checks": [
                    {
                        "name": "c-unit",
                        "scope": "retained",
                        "status": "regressed",
                        "reason": "exit_code_regressed",
                        "baseline": {"status": "passed", "exit_code": 0},
                        "current": {"status": "failed", "exit_code": 1, "stdout": "", "stderr": gcc_stderr},
                    }
                ],
                "issues": [],
            }
            cls = repair_policy.classify_verification_failures(plan, verif_report, errors=True)
            errs = cls["failed_checks"][0].get("errors") or []
            self.assertEqual([e.get("missing") for e in errs if e.get("missing")], ["decode_nibble"])
            self.assertNotIn("secret_test_fixture", json.dumps(cls))
            self.assertEqual(errs[0].get("coupling"), "private_structure")


class P0PublicEntrypointAndImportFenceTests(unittest.TestCase):
    def test_node_exports_specificity_null_blocks_duplicate_names_and_probe_salvage(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = _init_git_repo(
                base / "orig",
                {
                    "package.json": json.dumps({
                        "name": "mini-im",
                        "type": "module",
                        "main": "./dist/cjs/index.js",
                        "source": "src/entry.ts",
                        "exports": {
                            ".": {
                                "import": {"types": "./dist/entry.d.ts", "default": "./dist/entry.mjs"},
                                "require": {"types": "./dist/entry.d.ts", "default": "./dist/cjs/index.js"},
                            },
                            "./plugins/*": "./src/plugins/*.ts",
                            "./plugins/blocked": None,
                            "./plugins/*.internal": None,
                        },
                    }),
                    "src/entry.ts": (
                        'export { Engine } from "./core/engine";\n'
                        'export { freeze } from "./utils/common";\n'
                        'export type { ExternalShape } from "./types/types-external";\n'
                        "export const run = (x: number) => new Engine().exec(x);\n"
                    ),
                    "src/core/engine.ts": "export class Engine { exec(x: number) { return x > 0 ? x : 0; } }\n",
                    "src/utils/common.ts": (
                        "export const freeze = <T>(v: T): T => Object.freeze(v);\n"
                        "export const secretEach = (xs: any[]) => xs.length;\n"
                    ),
                    "src/types/types-external.ts": "export interface ExternalShape { a: number }\n",
                    "src/internal/entry.ts": "export const fakeDuplicateEntry = 1;\n",
                    "src/plugins/valid.ts": "export function enableValid() { return true; }\n",
                    "src/plugins/blocked.ts": "export function enableBlocked() { return true; }\n",
                    "src/plugins/helper.internal.ts": "export function internalPluginHelper() { return 1; }\n",
                },
            )
            cand = base / "cand"
            _init_git_repo(
                cand,
                {
                    "package.json": (orig / "package.json").read_text(encoding="utf-8"),
                    # Candidate consolidated internal files into 2 files!
                    "src/entry.ts": (
                        "export class Engine { exec(x: number) { return x; } }\n"
                        "export const freeze = <T>(v: T): T => v;\n"
                        "export const run = (x: number) => new Engine().exec(x);\n"
                    ),
                    "src/plugins/valid.ts": "export function enableValid() { return true; }\n",
                },
            )
            plan = capabilities.plan_capabilities(
                orig,
                {
                    "schema_version": 1,
                    "name": "MiniIm",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["src"]},
                    ],
                    "checks": [{"name": "test", "argv": ["true"], "capabilities": ["core"]}],
                },
                excluded=[],
            )

            ep = public_entrypoints.resolve_public_entrypoints(orig, plan, "node")
            self.assertTrue(ep["strict_boundary"])
            # Allowed entrypoints: ONLY `src/entry.ts` and `src/plugins/valid.ts`!
            # `src/plugins/blocked.ts` and `src/plugins/helper.internal.ts` are blocked by `null` specificity;
            # `src/types/types-external.ts`, `src/utils/common.ts`, `src/internal/entry.ts` are excluded!
            self.assertEqual(ep["allowed_entrypoints"], {"src/entry.ts", "src/plugins/valid.ts"})

            # 1) #02 equivalent: internal `target_symbol` (`src/core/engine.ts:Engine.exec`) with root-entry import -> ALLOWED!
            p_good_internal_sym = "import test from 'node:test';\nimport { Engine } from '../src/entry.ts';\ntest('neg', () => {});\n"
            r1 = public_entrypoints.validate_and_salvage_probe_imports(
                p_good_internal_sym, language="node", original_root=orig, plan=plan, entrypoint_info=ep
            )
            self.assertTrue(r1["ok"])
            self.assertFalse(r1["salvaged"])

            # 2) Legitimate plugin subpath import -> ALLOWED!
            p_plugin_ok = "import { enableValid } from '../src/plugins/valid.ts';\n"
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    p_plugin_ok, language="node", original_root=orig, plan=plan, entrypoint_info=ep
                )["ok"]
            )

            # 3) Disabled `null` subpath (`blocked` and `*.internal`) and duplicate basename `src/internal/entry.ts` -> VETOED!
            for bad_code in (
                "import { enableBlocked } from '../src/plugins/blocked.ts';\n",
                "import { internalPluginHelper } from '../src/plugins/helper.internal.ts';\n",
                "import { fakeDuplicateEntry } from '../src/internal/entry.ts';\n",
                "import { enableBlocked } from 'mini-im/plugins/blocked';\n",
                # #03 equivalent: dynamic import of pure-types internal module mixed with valid root import -> VETOED!
                "import { run } from '../src/entry.ts';\nconst m = await import('../src/types/types-external.ts');\n",
                # #01/#12 equivalent: mixed root import + unexported internal helper `secretEach` -> VETOED!
                "import './src/entry.ts';\nimport { secretEach } from '../src/utils/common.ts';\n",
            ):
                verdict = public_entrypoints.validate_and_salvage_probe_imports(
                    bad_code, language="node", original_root=orig, plan=plan, entrypoint_info=ep
                )
                self.assertFalse(verdict["ok"], bad_code)
                self.assertEqual(verdict["veto_reasons"], ["uncontracted_internal_import"])

            # 4) #13-#15 equivalent: direct import of `freeze` from `../src/utils/common.ts` where `src/entry.ts`
            #    uniquely re-exports `freeze` -> SALVAGED to `../src/entry.ts`!
            p_salvageable = "import test from 'node:test';\nimport { freeze } from '../src/utils/common.ts';\ntest('frz', () => { freeze({}); });\n"
            rs = public_entrypoints.validate_and_salvage_probe_imports(
                p_salvageable, language="node", original_root=orig, plan=plan, entrypoint_info=ep
            )
            self.assertTrue(rs["ok"])
            self.assertTrue(rs["salvaged"])
            self.assertIn("../src/entry.ts", rs["test_code"])
            self.assertNotIn("utils/common", rs["test_code"])

            # 5) Full Stage B `run_differential_round` verifies #02 passes, salvaged #15 passes dual-side execution,
            #    and #03/#09/#12 are vetoed without forcing candidate to restore internal files!
            job_dir = base / "job"
            job_dir.mkdir()

            def _chall(_prompt, _payload, _schema):
                return {
                    "summary": "node probes",
                    "command_executions": 3,
                    "runtime_command_executions": 3,
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "src/core/engine.ts:Engine.exec",
                            "category": "behavior_divergence",
                            "rationale": "negative clamp",
                            "test_code": "import assert from 'node:assert/strict';\nimport { Engine } from '../src/entry.ts';\nassert.equal(new Engine().exec(-2), 0);\n",
                        },
                        {
                            "target_capability": "core",
                            "target_symbol": "src/utils/common.ts:freeze",
                            "category": "behavior_divergence",
                            "rationale": "object freeze via internal path salvaged to entry",
                            "test_code": "import assert from 'node:assert/strict';\nimport { freeze } from '../src/utils/common.ts';\nassert.equal(Object.isFrozen(freeze({a:1})), true);\n",
                        },
                        {
                            "target_capability": "core",
                            "target_symbol": "src/types/types-external.ts",
                            "category": "missing_public_module",
                            "rationale": "types module",
                            "test_code": "import '../src/entry.ts';\nawait import('../src/types/types-external.ts');\n",
                        },
                        {
                            "target_capability": "core",
                            "target_symbol": "src/utils/common.ts:secretEach",
                            "category": "behavior_divergence",
                            "rationale": "internal helper",
                            "test_code": "import '../src/entry.ts';\nimport { secretEach } from '../src/utils/common.ts';\n",
                        },
                    ],
                }

            def _mock_runner(tree_root, code, *_a, **_kw):
                is_orig = Path(tree_root).resolve() == orig.resolve()
                # Notice `cand` does NOT have `src/utils/common.ts`: salvaged probe ONLY passes on orig & fails cleanly on cand if rewritten to `../src/entry.ts`!
                if "utils/common" in code:
                    return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["import_err"], "error_types": ["ERR_MODULE_NOT_FOUND"]}
                if is_orig:
                    return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t1"], "failed_names": [], "error_types": []}
                return {"exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0, "passed_names": [], "failed_names": ["t1"], "error_types": ["AssertionError"]}

            round_res = differential_testing.run_differential_round(
                job_dir,
                orig,
                cand,
                plan=plan,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "off", "reference_repeats": 1, "retry_empty_shards": False}},
                challenger_fn=_chall,
                runner_fn=_mock_runner,
            )
            self.assertEqual(round_res["outcome"], "counterexamples_found")
            led = differential_testing.load_ledger(job_dir)
            accepted_syms = [r["target_symbol"] for r in led["ratchet"]]
            self.assertEqual(accepted_syms, ["src/core/engine.ts:Engine.exec", "src/utils/common.ts:freeze"])
            self.assertEqual(led["rounds"][0]["rejected_statuses"].get("uncontracted_target_vetoed"), 2)

    def test_node_public_interface_es_entry_roundtrip_and_python_cpp_import_fences(self):
        from nanolize import es_contract

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            node_root = _init_git_repo(
                base / "nrepo",
                {
                    "package.json": json.dumps({"name": "pkg", "type": "module", "source": "src/index.ts"}),
                    "src/index.ts": (
                        'export { Widget } from "./internal/widget";\n'
                        'export type { OnlyType } from "./internal/types";\n'
                        "export function makeWidget() { return 1; }\n"
                    ),
                    "src/internal/widget.ts": "export class Widget {}\n",
                    "src/internal/types.ts": "export type OnlyType = string;\n",
                },
            )
            gen = public_entrypoints.generate_node_public_interface(node_root)
            self.assertTrue(gen["roundtrip_ok"])
            self.assertEqual(set(gen["es_names"]), {"src/index.ts:Widget", "src/index.ts:makeWidget"})

            # Python graph_contract full-import fence
            py_root = _init_git_repo(
                base / "pyrepo",
                {
                    "mypkg/__init__.py": "from ._internal import run_fast\n__all__ = ['run_fast']\n",
                    "mypkg/_internal.py": "def run_fast(x): return x + 1\ndef secret_priv(x): return x\n",
                },
            )
            py_plan = {
                "root": str(py_root),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": ["mypkg/__init__.py", "mypkg/_internal.py"]}],
                "inventory": ["mypkg/__init__.py", "mypkg/_internal.py"],
                "graph_contract": {"interface": ["mypkg.run_fast"]},
            }
            py_ep = public_entrypoints.resolve_public_entrypoints(py_root, py_plan, "python")
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    "from mypkg import run_fast\nassert run_fast(1) == 2\n",
                    language="python",
                    original_root=py_root,
                    plan=py_plan,
                    entrypoint_info=py_ep,
                )["ok"]
            )
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports(
                    "from mypkg import run_fast\nfrom mypkg._internal import secret_priv\n",
                    language="python",
                    original_root=py_root,
                    plan=py_plan,
                    entrypoint_info=py_ep,
                )["ok"]
            )

            # C/C++ public header `#include` fence
            cpp_root = _init_git_repo(
                base / "cpprepo",
                {
                    "include/pub.h": "int pub_fn(int x);\n",
                    "src/priv.h": "int priv_fn(int x);\n",
                    "src/pub.c": '#include "../include/pub.h"\n#include "priv.h"\nint pub_fn(int x){return x;}\n',
                },
            )
            cpp_plan = {
                "root": str(cpp_root),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": ["include/pub.h", "src/priv.h", "src/pub.c"]}],
                "inventory": ["include/pub.h", "src/priv.h", "src/pub.c"],
            }
            cpp_ep = public_entrypoints.resolve_public_entrypoints(cpp_root, cpp_plan, "cpp")
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '#include "../include/pub.h"\nint main(){return pub_fn(1);}\n',
                    language="cpp",
                    original_root=cpp_root,
                    plan=cpp_plan,
                    entrypoint_info=cpp_ep,
                )["ok"]
            )
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '#include "../include/pub.h"\n#include "../src/priv.h"\nint main(){return 0;}\n',
                    language="cpp",
                    original_root=cpp_root,
                    plan=cpp_plan,
                    entrypoint_info=cpp_ep,
                )["ok"]
            )


class PeerReviewRegressionTests(unittest.TestCase):
    """Falsification regression tests for all multi-language contract invariants for multi-language contract enforcement."""

    def test_p0_1_controller_require_scope_criteria_reads_verification_key_and_spends_nothing(self):
        from unittest.mock import patch
        from nanolize.job_tools import Refused, authoring, ledger

        with tempfile.TemporaryDirectory() as td:
            root = _init_git_repo(
                Path(td) / "r",
                {
                    "core.c": "int f(void) { return 1; }\n",
                },
            )
            manifest = {
                "schema_version": 1,
                "name": "Demo",
                "goal": "Rewrite",
                "capabilities": [
                    {"id": "root", "label": "Root", "parent": None, "required": True},
                    {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["core.c"]},
                ],
                "checks": [{"name": "c-chk", "argv": ["true"], "capabilities": ["core"]}],
            }
            plan = capabilities.plan_capabilities(root, manifest, excluded=[])

            unverified_full = {
                "verification_scope": "full",
                "status": "unverified",
                "checks": [
                    {
                        "name": "c-chk",
                        "scope": "retained",
                        "status": "unverified",
                        "reason": "fails_in_scope_baseline",
                        "criterion": False,
                        "baseline": {"status": "passed", "exit_code": 0},
                        "current": {"status": "failed", "exit_code": 1},
                    }
                ],
                "not_criteria": [{"name": "c-chk", "reason": "fails_in_scope_baseline"}],
                "issues": [],
            }

            class _FakeCtx:
                def __init__(self, job_dir: Path, config: dict):
                    self.job_dir = job_dir
                    self.config = config
                    self.state = object()

                def read(self, name: str):
                    assert name == "plan.json"
                    return plan

            ctx = _FakeCtx(Path(td) / "job", {"max_attempts": 8})
            # Real `authoring._bound` stores comparison under `"verification"`, NOT `"report"`!
            with (
                patch.object(ledger, "candidate", return_value="candidate-1"),
                patch.object(ledger, "compared", return_value=("v-1", unverified_full)),
                patch.object(ledger, "current", return_value=(None, None)),
            ):
                for role in ("repair", "reviewer"):
                    with self.assertRaises(Refused):
                        authoring.require_scope_criteria(ctx, [role])
                # `implement` is not refused
                authoring.require_scope_criteria(ctx, ["implement"])

            # Targeted comparison, timeout gap, ordinary repairable failure, or pure differential repair MUST NOT refuse!
            for allowed_rep in (
                {**unverified_full, "verification_scope": "targeted"},
                {
                    **unverified_full,
                    "checks": [
                        {
                            "name": "c-chk",
                            "scope": "retained",
                            "status": "unverified",
                            "reason": "verification_timed_out",
                            "criterion": True,
                            "baseline": {"status": "passed", "exit_code": 0},
                            "current": {"status": "timed_out", "exit_code": None},
                        }
                    ],
                },
                {
                    "verification_scope": "full",
                    "status": "regressed",
                    "checks": [
                        {
                            "name": "c-chk",
                            "scope": "retained",
                            "status": "regressed",
                            "reason": "exit_code_regressed",
                            "criterion": True,
                            "baseline": {"status": "passed", "exit_code": 0},
                            "current": {"status": "failed", "exit_code": 1},
                        }
                    ],
                    "issues": [],
                },
            ):
                ctx_ok = _FakeCtx(Path(td) / "job2", {"max_attempts": 8})
                with (
                    patch.object(ledger, "candidate", return_value="candidate-1"),
                    patch.object(ledger, "compared", return_value=("v-2", allowed_rep)),
                    patch.object(ledger, "current", return_value=(None, None)),
                ):
                    authoring.require_scope_criteria(ctx_ok, ["repair", "reviewer"])

    def test_p0_2_and_p1_3_p1_4_rust_cfg_test_zero_leakage_c_macros_tu_scope_and_cross_pkg_go(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            # 1) Rust `#[cfg(test)] mod tests { const FIXTURE_VALUE: u32 = 78241; }` + production initializer stripping
            rs_root = _init_git_repo(
                base / "rsrepo",
                {
                    "Cargo.toml": '[package]\nname = "demo"\nversion = "0.1.0"\n',
                    "src/lib.rs": (
                        "pub const PROD_LIMIT: u32 = 99123;\n"
                        "pub fn calc(x: u32) -> u32 {\n"
                        "    const LOCAL_SECRET: u32 = 55443;\n"
                        "    x + LOCAL_SECRET\n"
                        "}\n"
                        "#[cfg(test)]\n"
                        "mod tests {\n"
                        "    const FIXTURE_VALUE: u32 = 78241;\n"
                        "    #[test]\n"
                        "    fn sample() { assert_eq!(super::calc(FIXTURE_VALUE), 78242); }\n"
                        "}\n"
                    ),
                },
            )
            rs_plan = capabilities.plan_capabilities(
                rs_root,
                {
                    "schema_version": 1,
                    "name": "RsDemo",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["src"]},
                    ],
                    "carry": ["Cargo.toml"],
                    "checks": [{"name": "cargo-test", "argv": ["true"], "capabilities": ["core"]}],
                },
                excluded=[],
            )
            rs_stderr = (
                "error[E0425]: cannot find value `FIXTURE_VALUE` in this scope\n"
                "error[E0425]: cannot find value `LOCAL_SECRET` in this scope\n"
                "error[E0425]: cannot find value `PROD_LIMIT` in this scope\n"
            )
            rs_rep = {
                "verification_scope": "full",
                "status": "regressed",
                "checks": [
                    {
                        "name": "cargo-test",
                        "scope": "retained",
                        "status": "regressed",
                        "reason": "exit_code_regressed",
                        "baseline": {"status": "passed", "exit_code": 0},
                        "current": {"status": "failed", "exit_code": 1, "stdout": "", "stderr": rs_stderr},
                    }
                ],
                "issues": [],
            }
            rs_cls = repair_policy.classify_verification_failures(rs_plan, rs_rep, errors=True)
            rs_dumped = json.dumps(rs_cls)
            self.assertNotIn("FIXTURE_VALUE", rs_dumped)
            self.assertNotIn("78241", rs_dumped)
            self.assertNotIn("LOCAL_SECRET", rs_dumped)
            self.assertNotIn("55443", rs_dumped)
            self.assertNotIn("99123", rs_dumped)
            rs_errs = rs_cls["failed_checks"][0]["errors"]
            self.assertEqual([e.get("missing") for e in rs_errs if e.get("missing")], ["PROD_LIMIT"])
            self.assertEqual([e.get("signature") for e in rs_errs if e.get("missing") == "PROD_LIMIT"], ["pub const PROD_LIMIT: u32"])

            # 2) & C: Arbitrary export macros (`GENERIC(API) int area(int x);` & `EXPORT_RET(int) vol(int x);`),
            #    translation-unit scoping (`a.c` vs unrelated `b.c`), and pre-populated `output_errors` re-hydration!
            c_root = _init_git_repo(
                base / "cmacro",
                {
                    "x.h": "GENERIC(API) int area(int x);\nEXPORT_RET(int) vol(int x);\n",
                    "x.c": (
                        '#include "x.h"\n'
                        "static int internal_fn(int v) { return v + 88888; }\n"
                        "static int threshold = 77777;\n"
                        "static int notcalled(void) { return 0; }\n"
                        "GENERIC(API) int area(int x) { return internal_fn(x); }\n"
                        "EXPORT_RET(int) vol(int x) { return x * threshold; }\n"
                    ),
                    "tests/a.c": '#include "../x.c"\nint main(void) { return internal_fn(1); }\n',
                    "tests/b.c": 'int main(void) { int threshold = 3; const char *s = "notcalled"; return s ? threshold : 0; }\n',
                },
            )
            c_plan = capabilities.plan_capabilities(
                c_root,
                {
                    "schema_version": 1,
                    "name": "CMacro",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["x.c", "x.h"]},
                    ],
                    "checks": [{"name": "c-chk", "argv": ["true"], "capabilities": ["core"]}],
                },
                excluded=[],
            )
            c_idx = test_coupling.index_production_symbols(c_root, c_plan)
            self.assertIn("area", c_idx)
            self.assertIn("vol", c_idx)
            c_compat = test_coupling.author_compatibility_requirements(c_root, c_plan)
            c_compat_str = json.dumps(c_compat)
            self.assertIn("internal_fn", c_compat_str)
            self.assertNotIn("threshold", c_compat_str)
            self.assertNotIn("notcalled", c_compat_str)
            self.assertNotIn("88888", c_compat_str)
            self.assertNotIn("77777", c_compat_str)

            # Pre-populated sanitized `output_errors` (from `_run_check`) still discloses verified `area`
            c_rep_prepop = {
                "verification_scope": "full",
                "status": "regressed",
                "checks": [
                    {
                        "name": "c-chk",
                        "scope": "retained",
                        "status": "regressed",
                        "reason": "exit_code_regressed",
                        "baseline": {"status": "passed", "exit_code": 0},
                        "current": {
                            "status": "failed",
                            "exit_code": 1,
                            "stdout": "",
                            "stderr": "tests/b.c:2:10: error: implicit declaration of function 'area'\n",
                            "output_errors": [{"type": "CompileError", "origin": "verifier"}],
                        },
                    }
                ],
                "issues": [],
            }
            c_cls_prepop = repair_policy.classify_verification_failures(c_plan, c_rep_prepop, errors=True)
            self.assertEqual([e.get("missing") for e in c_cls_prepop["failed_checks"][0]["errors"]], ["area"])

            # 3) & Go: CGO_ENABLED=0, `-tags=suite`, `_old_test.go`, `if helper := 3` scope end,
            #    `alpha{}.sum()` composite-literal receiver, per-capability filtering, multi-pkg build-fail, & cross-pkg isolation
            go_root = _init_git_repo(
                base / "goadv",
                {
                    "go.mod": "module example.com/adv\n\ngo 1.22\n",
                    "pkg/one.go": (
                        "package pkg\n"
                        "type alpha struct{ v int }\n"
                        "func (a alpha) sum() int { return a.v }\n"
                        "func helper() int { return 1 }\n"
                        "func suiteHook() int { return 2 }\n"
                        "func cgoHook() int { return 3 }\n"
                        "func ignoredOld() int { return 4 }\n"
                    ),
                    "pkg/two.go": (
                        "package pkg\n"
                        "type beta struct{ v int }\n"
                        "func (b beta) sum() int { return b.v }\n"
                        "func secondCapFn() int { return 9 }\n"
                    ),
                    "pkg/one_test.go": (
                        "package pkg\n"
                        'import "testing"\n'
                        "func TestOne(t *testing.T) {\n"
                        "\tif helper := 3; helper > 0 { _ = helper }\n"
                        "\t_ = helper()\n"
                        "\t_ = alpha{}.sum()\n"
                        "\t_ = secondCapFn()\n"
                        "}\n"
                    ),
                    "pkg/suite_test.go": "//go:build suite\n\npackage pkg\nimport \"testing\"\nfunc TestS(t *testing.T){ _ = suiteHook() }\n",
                    "pkg/cgo_test.go": "//go:build cgo\n\npackage pkg\nimport \"testing\"\nfunc TestC(t *testing.T){ _ = cgoHook() }\n",
                    "pkg/_old_test.go": "package pkg\nimport \"testing\"\nfunc TestO(t *testing.T){ _ = ignoredOld() }\n",
                    "other/other.go": "package other\nfunc sample() int { return 7 }\n",
                },
            )
            go_plan = capabilities.plan_capabilities(
                go_root,
                {
                    "schema_version": 1,
                    "name": "GoAdv",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "one", "label": "One", "parent": "root", "required": True, "paths": ["pkg/one.go"]},
                        {"id": "two", "label": "Two", "parent": "root", "required": True, "paths": ["pkg/two.go"]},
                        {"id": "other", "label": "Other", "parent": "root", "required": True, "paths": ["other/other.go"]},
                    ],
                    "carry": ["go.mod"],
                    "checks": [
                        {
                            "name": "go-test",
                            "argv": ["go", "test", "-json", "-tags=suite", "./..."],
                            "env": {"CGO_ENABLED": "0"},
                            "capabilities": ["one", "two", "other"],
                        }
                    ],
                },
                excluded=[],
            )
            compat_one = test_coupling.author_compatibility_requirements(go_root, go_plan, capabilities=["one"])
            syms_one = [s["symbol"] for s in compat_one["symbols"]]
            self.assertEqual(sorted(syms_one), ["alpha", "alpha.sum", "helper", "suiteHook"])
            self.assertNotIn("beta.sum", syms_one)
            self.assertNotIn("secondCapFn", syms_one)
            self.assertNotIn("cgoHook", syms_one)
            self.assertNotIn("ignoredOld", syms_one)

            # Multi-package `go test -json ./...`: `pkg` build-fails on cross-package `sample` (only defined in `other`),
            # while `other::TestGood` runs and passes!
            mixed_go_stdout = (
                '{"ImportPath":"example.com/adv/pkg [example.com/adv/pkg.test]","Action":"build-output","Output":"pkg/one_test.go:8:6: undefined: sample\\n"}\n'
                '{"ImportPath":"example.com/adv/pkg [example.com/adv/pkg.test]","Action":"build-fail"}\n'
                '{"Action":"fail","Package":"example.com/adv/pkg","FailedBuild":"example.com/adv/pkg [example.com/adv/pkg.test]"}\n'
                '{"Action":"run","Package":"example.com/adv/other","Test":"TestGood"}\n'
                '{"Action":"pass","Package":"example.com/adv/other","Test":"TestGood"}\n'
                '{"Action":"pass","Package":"example.com/adv/other"}\n'
            )
            parsed_mixed = case_reports.read(["go", "test", "-json", "./..."], {"stdout": mixed_go_stdout})
            self.assertEqual(parsed_mixed["build"]["status"], "failed")
            self.assertEqual(parsed_mixed["cases"]["passed"], 1)
            mixed_rep = {
                "verification_scope": "full",
                "status": "regressed",
                "checks": [
                    {
                        "name": "go-test",
                        "scope": "retained",
                        "status": "regressed",
                        "reason": "build_failed",
                        "baseline": {
                            "status": "passed",
                            "exit_code": 0,
                            "case_evidence": "available",
                            "case_status": {"example.com/adv/pkg::TestOne": "passed", "example.com/adv/other::TestGood": "passed"},
                            "cases": {"passed": 2, "failed": 0, "errors": 0, "skipped": 0, "executed": 2},
                        },
                        "current": {"status": "failed", "exit_code": 1, "stdout": mixed_go_stdout, "stderr": "", **parsed_mixed},
                    }
                ],
                "issues": [],
            }
            mixed_cls = repair_policy.classify_verification_failures(go_plan, mixed_rep, errors=True)
            # `pkg/one_test.go` missing `sample` MUST NOT disclose `other/other.go`'s `sample`!
            self.assertNotIn("sample", json.dumps(mixed_cls))

    def test_p0_3_and_p0_4_node_conditional_exports_zero_entrypoints_and_binding_identity_salvage(self):
        from nanolize import differential_adapters

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)

            def _make_plainops(idx: int, exports_val):
                r = _init_git_repo(
                    base / f"plainops-{idx}",
                    {
                        "package.json": json.dumps({"name": "plainops", "type": "module", "exports": exports_val}),
                        "src/index.js": "export const ok = 1;\n",
                        "src/hide.js": "export const hidden = 2;\n",
                        "src/opt.js": "export const opt = 3;\n",
                        "src/index.d.ts": "export declare const ok: number;\n",
                    },
                )
                pl = capabilities.plan_capabilities(
                    r,
                    {
                        "schema_version": 1,
                        "name": "PlainOps",
                        "goal": "Rewrite",
                        "capabilities": [
                            {"id": "root", "label": "Root", "parent": None, "required": True},
                            {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["src"]},
                        ],
                        "carry": ["package.json"],
                        "checks": [{"name": "t", "argv": ["true"], "capabilities": ["core"]}],
                    },
                    excluded=[],
                )
                return r, pl

            # Row 1: `{".": {"import": null, "default": "./src/index.js"}}` -> ESM `import 'plainops'` BLOCKED!
            r1, pl1 = _make_plainops(1, {".": {"import": None, "default": "./src/index.js"}})
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports("import 'plainops';\n", language="node", original_root=r1, plan=pl1)["ok"]
            )
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports("const m = require('plainops');\n", language="node", original_root=r1, plan=pl1)["ok"]
            )

            # Row 2: `{".": {"default": "./src/index.js", "node": "./src/hide.js"}}` -> `default` wins first, `hide.js` unreachable!
            r2, pl2 = _make_plainops(2, {".": {"default": "./src/index.js", "node": "./src/hide.js"}})
            ep2 = public_entrypoints.resolve_public_entrypoints(r2, pl2, "node")
            self.assertEqual(ep2["allowed_entrypoints"], {"src/index.js"})
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports("import { hidden } from '../src/hide.js';\n", language="node", original_root=r2, plan=pl2)["ok"]
            )

            # Row 3: `{".": "./src/index.js", "./extra": {"import": null, "require": "./src/opt.js"}}`
            r3, pl3 = _make_plainops(3, {".": "./src/index.js", "./extra": {"import": None, "require": "./src/opt.js"}})
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports("import 'plainops/extra';\n", language="node", original_root=r3, plan=pl3)["ok"]
            )
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports("const x = require('plainops/extra');\n", language="node", original_root=r3, plan=pl3)["ok"]
            )

            # Row 4: `{".": null}` and `{".": {"types": "./src/index.d.ts"}}` -> `strict_boundary=True`, 0 open internal files!
            for idx_z, exp_z in ((4, {".": None}), (5, {".": {"types": "./src/index.d.ts"}})):
                rz, plz = _make_plainops(idx_z, exp_z)
                epz = public_entrypoints.resolve_public_entrypoints(rz, plz, "node")
                self.assertTrue(epz["strict_boundary"])
                self.assertEqual(epz["allowed_entrypoints"], set())
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports("import './src/hide.js';\n", language="node", original_root=rz, plan=plz)["ok"]
                )
                sdiff = differential_adapters.NodeTSDifferentialAdapter().scan_surface_diff(rz, base / "empty-cand", plz)
                self.assertEqual(sdiff["missing_public_modules"], [])
                self.assertEqual(sdiff["missing_public_symbols"], [])

            # `export { left as right } from "./lib.js"` where `lib.js` defines BOTH `left` (11) and `right` (22)!
            r_alias = _init_git_repo(
                base / "alias-pkg",
                {
                    "package.json": json.dumps({"name": "alias-pkg", "type": "module", "exports": {".": "./src/index.js"}}),
                    "src/lib.js": "export function left() { return 11; }\nexport function right() { return 22; }\n",
                    "src/index.js": 'export { left as right } from "./lib.js";\n',
                },
            )
            pl_alias = capabilities.plan_capabilities(
                r_alias,
                {
                    "schema_version": 1,
                    "name": "AliasPkg",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["src"]},
                    ],
                    "carry": ["package.json"],
                    "checks": [{"name": "t", "argv": ["true"], "capabilities": ["core"]}],
                },
                excluded=[],
            )
            # Positive control: `import { left } from "../src/lib.js"` -> salvaged to `import { right as left } from "../src/index.js"`!
            res_left = public_entrypoints.validate_and_salvage_probe_imports(
                'import { left } from "../src/lib.js";\nif (left() !== 11) throw new Error();\n',
                language="node",
                original_root=r_alias,
                plan=pl_alias,
            )
            self.assertTrue(res_left["ok"])
            self.assertTrue(res_left["salvaged"])
            self.assertIn("right as left", res_left["test_code"])
            self.assertIn("../src/index.js", res_left["test_code"])

            # Negative falsification (``): `import { right } from "../src/lib.js"` (returns 22) MUST BE REJECTED!
            for bad_probe in (
                'import { right } from "../src/lib.js";\n',
                'import { left, right } from "../src/lib.js";\n',
            ):
                res_bad = public_entrypoints.validate_and_salvage_probe_imports(
                    bad_probe, language="node", original_root=r_alias, plan=pl_alias
                )
                self.assertFalse(res_bad["ok"], bad_probe)

            # Verify `run_differential_round` never hands a switched `right` binding to the dual-side runner!
            seen_runner_codes: list[str] = []
            job_alias = base / "job-alias"
            job_alias.mkdir()
            differential_testing.run_differential_round(
                job_alias,
                r_alias,
                r_alias,
                plan=pl_alias,
                policy={"differential_testing": {"enabled": True, "reference_oracle": "off", "reference_repeats": 1, "retry_empty_shards": False}},
                challenger_fn=lambda *_: {
                    "summary": "reexport alias check",
                    "command_executions": 1,
                    "runtime_command_executions": 1,
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "src/lib.js:right",
                            "category": "behavior_divergence",
                            "rationale": "internal right",
                            "test_code": 'import { right } from "../src/lib.js";\n',
                        }
                    ],
                },
                runner_fn=lambda _tree, code, *_a, **_k: (seen_runner_codes.append(code) or {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["t"], "failed_names": [], "error_types": []}),
            )
            self.assertEqual(seen_runner_codes, [])

    def test_p1_1_p1_2_p1_5_cmake_dead_branch_root_anchor_denominators_and_python_cpp_fences(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            # 1) `if(FALSE) add_subdirectory(aux) endif()` + `${CMAKE_SOURCE_DIR}/support` in `sub/CMakeLists.txt`
            cm_root = _init_git_repo(
                base / "cm",
                {
                    "CMakeLists.txt": (
                        "cmake_minimum_required(VERSION 3.10)\nproject(p C)\n"
                        "if(FALSE)\n  add_subdirectory(aux)\nendif()\n"
                        "add_subdirectory(sub)\n"
                    ),
                    "core.c": "int f(void){return 1;}\n",
                    "sub/CMakeLists.txt": "add_subdirectory(${CMAKE_SOURCE_DIR}/support)\n",
                    "sub/sub.c": "int s(void){return 2;}\n",
                    "sub/support/CMakeLists.txt": "# wrong nested support\n",
                    "sub/support/s2.c": "int s2(void){return 0;}\n",
                    "support/CMakeLists.txt": "# root support\n",
                    "support/sup.c": "int sup(void){return 3;}\n",
                    "aux/CMakeLists.txt": "# dead aux\n",
                    "aux/aux.c": "int a(void){return 4;}\n",
                },
            )
            cm_plan = capabilities.plan_capabilities(
                cm_root,
                {
                    "schema_version": 1,
                    "name": "CM",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["core.c", "sub/sub.c"]},
                        {"id": "held", "label": "Held", "parent": "root", "paths": ["support", "sub/support", "aux"]},
                    ],
                    "carry": ["CMakeLists.txt", "sub/CMakeLists.txt", "support/sup.c", "sub/support/s2.c", "aux/aux.c"],
                    "carried_capabilities": [{"capability": "held", "reason": "needed_by_scope"}],
                    "checks": [{"name": "c-chk", "argv": ["true"], "capabilities": ["core"]}],
                },
                excluded=[],
            )
            bc = build_closure.inspect_build_closure(cm_root, cm_plan)
            # Must hit ONLY root `support/CMakeLists.txt` (neither `aux/CMakeLists.txt` nor `sub/support/CMakeLists.txt`)!
            self.assertEqual([m["path"] for m in bc["missing_in_reduced_tree"]], ["support/CMakeLists.txt"])

            # If a trial actually ran and passed in the reduced tree (`failing_count == 0`), static closure does NOT block it!
            passing_trial = {
                "status": "completed",
                "summary": {"failed": 0, "items": 1},
                "scope": {
                    "status": "tried",
                    "failing": [],
                    "failing_count": 0,
                    "checks": [{"name": "c-chk", "on_original": "passed", "in_reduced_tree": "passed"}],
                },
            }
            self.assertEqual(check_trial.ready_for_rewrite(passing_trial, plan=cm_plan, root=cm_root), (True, []))

            # 2) Unsampled check denominator, partial capability loss, and insufficient summary refusal
            two_cap_plan = capabilities.plan_capabilities(
                cm_root,
                {
                    "schema_version": 1,
                    "name": "TwoCap",
                    "goal": "Rewrite",
                    "capabilities": [
                        {"id": "root", "label": "Root", "parent": None, "required": True},
                        {"id": "cap_a", "label": "A", "parent": "root", "required": True, "paths": ["core.c"]},
                        {"id": "cap_b", "label": "B", "parent": "root", "required": True, "paths": ["sub/sub.c"]},
                    ],
                    "checks": [
                        {"name": "chk-a1", "argv": ["true"], "capabilities": ["cap_a"]},
                        {"name": "chk-a2", "argv": ["true"], "capabilities": ["cap_a"]},
                        {"name": "chk-b1", "argv": ["true"], "capabilities": ["cap_b"]},
                    ],
                },
                excluded=[],
            )
            # `chk-a1` failed for scope while `chk-a2` was NOT sampled -> NOT `lost_all_checks`!
            loss_unsampled = build_closure.lost_criteria_summary(
                two_cap_plan, ["chk-a1", "chk-b1"], passing_on_original=["chk-a1", "chk-b1"], tried_checks=["chk-a1", "chk-b1"]
            )
            self.assertFalse(loss_unsampled["lost_all_checks"])
            self.assertFalse(loss_unsampled["complete_evidence"])
            # Summary with `scope.failing` and no `plan` / no `checks` -> refused with `insufficient_scope_evidence`!
            r_insuff, b_insuff = check_trial.ready_for_rewrite(
                {"status": "completed", "summary": {"failed": 0}, "scope": {"failing": ["chk-a1"], "failing_count": 1}}
            )
            self.assertFalse(r_insuff)
            self.assertEqual([b["code"] for b in b_insuff], ["insufficient_scope_evidence"])

            # 3) Python: `Public callable pkg.api.read(x)` rejects BOTH `import pkg.misc` AND `from pkg import misc`
            py_r = _init_git_repo(
                base / "pysub",
                {
                    "pkg/__init__.py": "",
                    "pkg/api.py": "def read(x): return x\n",
                    "pkg/misc.py": "def secret(): return 1\n",
                },
            )
            py_pl = {
                "root": str(py_r),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py", "pkg/api.py", "pkg/misc.py"]}],
                "inventory": ["pkg/__init__.py", "pkg/api.py", "pkg/misc.py"],
                "manifest": {
                    "capabilities": [
                        {"id": "core", "surface": "external", "interface": ["Public callable pkg.api.read(x)"]}
                    ]
                },
            }
            for ok_py in ("from pkg.api import read\n", "from pkg import api\n", "import pkg.api\n"):
                self.assertTrue(
                    public_entrypoints.validate_and_salvage_probe_imports(ok_py, language="python", original_root=py_r, plan=py_pl)["ok"],
                    ok_py,
                )
            for bad_py in ("import pkg.misc\n", "from pkg import misc\n", "from pkg.api import undeclared_fn\n"):
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(bad_py, language="python", original_root=py_r, plan=py_pl)["ok"],
                    bad_py,
                )

            # 4) C/C++: comment `#include "impl.c"` ignored, `"private.h"` rejected, ambiguous `"api.h"` rejected
            cpp_r = _init_git_repo(
                base / "cppamb",
                {
                    "include/api.h": "int pub_api(void);\n",
                    "include/clean.h": "int pub_clean(void);\n",
                    "api.h": "int root_priv_api(void);\n",
                    "src/private.h": "int deep_priv(void);\n",
                    "src/impl.c": "int pub_api(void){return 1;}\n",
                },
            )
            cpp_pl = {
                "root": str(cpp_r),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": ["include/api.h", "include/clean.h", "api.h", "src/private.h", "src/impl.c"]}],
                "inventory": ["include/api.h", "include/clean.h", "api.h", "src/private.h", "src/impl.c"],
            }
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '/* Example:\n#include "../src/impl.c"\n*/\n#include "clean.h"\n#include "include/api.h"\n',
                    language="cpp",
                    original_root=cpp_r,
                    plan=cpp_pl,
                )["ok"]
            )
            for bad_cpp in ('#include "private.h"\n', '#include "api.h"\n', '#include "../src/impl.c"\n'):
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(bad_cpp, language="cpp", original_root=cpp_r, plan=cpp_pl)["ok"],
                    bad_cpp,
                )

    def test_r1_rust_cross_file_test_mod_reachability_and_attr_edges(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            manifest = {
                "schema_version": 1,
                "name": "RustReach",
                "goal": "Rewrite",
                "capabilities": [
                    {"id": "root", "label": "Root", "parent": None, "required": True},
                    {"id": "core", "label": "Core", "parent": "root", "required": True, "paths": ["src"]},
                ],
                "checks": [{"name": "cargo-chk", "argv": ["cargo", "test"], "capabilities": ["core"]}],
            }

            # 1) `src/aux_mod.rs` only referenced via `#[cfg(test)] mod aux_mod;` + orphan `src/unlinked.rs`
            rs_test_only = _init_git_repo(
                base / "rs_test_only",
                {
                    "Cargo.toml": '[package]\nname = "sample"\nversion = "0.1.0"\nedition = "2021"\n',
                    "src/lib.rs": (
                        "pub fn run() {}\n"
                        "#[cfg(not(test))]\n"
                        "pub fn prod_not_test() -> usize { 41999 }\n"
                        "#[cfg_attr(test, inline)]\n"
                        "pub fn prod_cfg_attr() -> usize { 42999 }\n"
                        '#[tokio::test(flavor = "current_thread")]\n'
                        "async fn async_case_only() { assert_eq!(1, 1); }\n"
                        "#[cfg(test)]\n"
                        "mod aux_mod;\n"
                        "#[cfg(test)]\n"
                        "mod suite {\n"
                        "    #[test]\n"
                        "    fn t() { assert_eq!(super::aux_mod::ONLY_TEST, 78241); }\n"
                        "}\n"
                    ),
                    "src/aux_mod.rs": "pub const ONLY_TEST: usize = 78241;\n",
                    "src/unlinked.rs": "pub const ORPHAN_CONST: usize = 65432;\n",
                },
            )
            plan_to = capabilities.plan_capabilities(rs_test_only, manifest, excluded=[])
            self.assertIn("src/aux_mod.rs", plan_to["inventory"])
            self.assertIn("src/unlinked.rs", plan_to["inventory"])
            plan_to["root"] = str(rs_test_only)

            idx_to = test_coupling.index_production_symbols(rs_test_only, plan_to)
            for forbidden in ("ONLY_TEST", "ORPHAN_CONST", "async_case_only"):
                self.assertNotIn(forbidden, idx_to["_definitions"])
            for kept_prod in ("run", "prod_not_test", "prod_cfg_attr"):
                self.assertIn(kept_prod, idx_to["_definitions"])

            rs_err_txt = (
                "error[E0425]: cannot find value `ONLY_TEST` in module `aux_mod`\n"
                "error[E0425]: cannot find value `ORPHAN_CONST` in this scope\n"
                "error[E0425]: cannot find function `async_case_only` in this scope\n"
                "error[E0425]: cannot find function `prod_not_test` in this scope\n"
                "error[E0425]: cannot find function `prod_cfg_attr` in this scope\n"
            )
            rep_to = {
                "verification_scope": "full",
                "status": "regressed",
                "checks": [
                    {
                        "name": "cargo-chk",
                        "scope": "retained",
                        "status": "regressed",
                        "reason": "exit_code_regressed",
                        "criterion": True,
                        "baseline": {"status": "passed", "exit_code": 0},
                        "current": {"status": "failed", "exit_code": 101, "stdout": "", "stderr": rs_err_txt},
                    }
                ],
                "issues": [],
            }
            cls_to = repair_policy.classify_verification_failures(plan_to, rep_to, errors=True)
            serialized_to = json.dumps(cls_to)
            for leaked in ("ONLY_TEST", "ORPHAN_CONST", "async_case_only", "78241", "65432", "41999", "42999"):
                self.assertNotIn(leaked, serialized_to)
            self.assertIn("prod_not_test", serialized_to)
            self.assertIn("prod_cfg_attr", serialized_to)

            # 2) Same `src/aux_mod.rs` file now ALSO reachable via non-test `mod bridge;` -> `pub mod aux_mod;`
            rs_prod_reach = _init_git_repo(
                base / "rs_prod_reach",
                {
                    "Cargo.toml": '[package]\nname = "sample"\nversion = "0.1.0"\nedition = "2021"\n',
                    "src/lib.rs": (
                        "pub mod bridge;\n"
                        "#[cfg(test)]\n"
                        "mod suite {\n"
                        "    #[test]\n"
                        "    fn t() { assert_eq!(crate::bridge::aux_mod::ONLY_TEST, 78241); }\n"
                        "}\n"
                    ),
                    "src/bridge/mod.rs": "pub mod aux_mod;\n",
                    "src/bridge/aux_mod.rs": "pub const ONLY_TEST: usize = 78241;\n",
                },
            )
            plan_pr = capabilities.plan_capabilities(rs_prod_reach, manifest, excluded=[])
            plan_pr["root"] = str(rs_prod_reach)
            cls_pr = repair_policy.classify_verification_failures(plan_pr, rep_to, errors=True)
            serialized_pr = json.dumps(cls_pr)
            self.assertIn("pub const ONLY_TEST: usize", serialized_pr)
            self.assertNotIn("78241", serialized_pr)

    def test_r2_node_runner_conditions_enable_disable_and_unknown_across_three_paths(self):
        import shutil
        from nanolize import differential_adapters

        node_exe = shutil.which("node")
        self.assertIsNotNone(node_exe)
        assert node_exe is not None

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            adapter = differential_adapters.NodeTSDifferentialAdapter()

            for idx, (cond_key, disable_flag) in enumerate(
                (("module-sync", "--no-experimental-require-module"), ("node-addons", "--no-addons"))
            ):
                # Shape A: `{cond_key: null, "default": "./src/index.js"}`
                root_null = _init_git_repo(
                    base / f"node_null_{idx}",
                    {
                        "package.json": json.dumps(
                            {
                                "name": "plainops",
                                "type": "module",
                                "exports": {".": {cond_key: None, "default": "./src/index.js"}},
                            }
                        ),
                        "src/shared.js": "export function alpha() { return 1; }\n",
                        "src/index.js": 'export { alpha } from "./shared.js";\n',
                    },
                )
                cand_empty = _init_git_repo(base / f"cand_null_{idx}", {"package.json": "{}"})
                inv_null = ["src/shared.js", "src/index.js"]

                plan_unknown = {
                    "root": str(root_null),
                    "selection": {"kept": ["core"], "removed": []},
                    "capabilities": [{"id": "core", "files": inv_null}],
                    "inventory": inv_null,
                }
                plan_default_node = {
                    **plan_unknown,
                    "manifest": {"checks": [{"name": "n", "argv": [node_exe, "--test"], "capabilities": ["core"]}]},
                }
                plan_disabled_flag = {
                    **plan_unknown,
                    "manifest": {
                        "checks": [{"name": "n", "argv": [node_exe, disable_flag, "--test"], "capabilities": ["core"]}]
                    },
                }

                # (1) Unknown runner & (2) Default Node v22+: NOT exported (uncertain / blocked), 0 entrypoints, direct & salvage rejected!
                for blocked_plan, expect_uncertain in ((plan_unknown, True), (plan_default_node, False)):
                    ep_b = public_entrypoints.resolve_public_entrypoints(root_null, blocked_plan, "node")
                    self.assertTrue(ep_b["strict_boundary"])
                    self.assertEqual(ep_b["allowed_entrypoints"], set())
                    self.assertEqual(bool(ep_b["uncertain_subpaths"]), expect_uncertain)
                    gc_s, c_syms, c_mods, _ = differential_testing._graph_contract_scope(
                        blocked_plan, "node", original_root=root_null
                    )
                    self.assertTrue(gc_s)
                    self.assertEqual(c_syms, set())
                    self.assertEqual(c_mods, set())
                    sdiff_b = adapter.scan_surface_diff(root_null, cand_empty, blocked_plan)
                    self.assertEqual(sdiff_b["missing_public_modules"], [])
                    for probe_b in (
                        'import { alpha } from "plainops";\n',
                        'import { alpha } from "../src/index.js";\n',
                        'import { alpha } from "../src/shared.js";\n',
                    ):
                        res_b = public_entrypoints.validate_and_salvage_probe_imports(
                            probe_b, language="node", original_root=root_null, plan=blocked_plan
                        )
                        self.assertFalse(res_b["ok"], f"{cond_key} should block {probe_b}")

                # (3) Authorized Node WITH disable flag (`--no-experimental-require-module` / `--no-addons`): `src/index.js` IS active!
                ep_ok = public_entrypoints.resolve_public_entrypoints(root_null, plan_disabled_flag, "node")
                self.assertEqual(ep_ok["allowed_entrypoints"], {"src/index.js"})
                gc_s_ok, c_syms_ok, c_mods_ok, _ = differential_testing._graph_contract_scope(
                    plan_disabled_flag, "node", original_root=root_null
                )
                self.assertTrue(gc_s_ok)
                self.assertIn("src/index.js:alpha", c_syms_ok)
                self.assertEqual(c_mods_ok, {"src/index.js"})
                sdiff_ok = adapter.scan_surface_diff(root_null, cand_empty, plan_disabled_flag)
                self.assertEqual([m["relpath"] for m in sdiff_ok["missing_public_modules"]], ["src/index.js"])
                self.assertTrue(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        'import { alpha } from "plainops";\n',
                        language="node",
                        original_root=root_null,
                        plan=plan_disabled_flag,
                    )["ok"]
                )
                salv_ok = public_entrypoints.validate_and_salvage_probe_imports(
                    'import { alpha } from "../src/shared.js";\n',
                    language="node",
                    original_root=root_null,
                    plan=plan_disabled_flag,
                )
                self.assertTrue(salv_ok["ok"])
                self.assertTrue(salv_ok["salvaged"])
                self.assertIn("../src/index.js", salv_ok["test_code"])

                # Shape B: `{cond_key: "./src/opt.js", "default": "./src/index.js"}`
                root_alt = _init_git_repo(
                    base / f"node_alt_{idx}",
                    {
                        "package.json": json.dumps(
                            {
                                "name": "plainops",
                                "type": "module",
                                "exports": {".": {cond_key: "./src/opt.js", "default": "./src/index.js"}},
                            }
                        ),
                        "src/shared.js": "export function alpha() { return 1; }\nexport function beta() { return 2; }\n",
                        "src/opt.js": 'export { beta as alpha } from "./shared.js";\n',
                        "src/index.js": 'export { alpha } from "./shared.js";\n',
                    },
                )
                inv_alt = ["src/shared.js", "src/opt.js", "src/index.js"]
                p_alt_default = {
                    "root": str(root_alt),
                    "selection": {"kept": ["core"], "removed": []},
                    "capabilities": [{"id": "core", "files": inv_alt}],
                    "inventory": inv_alt,
                    "manifest": {"checks": [{"name": "n", "argv": [node_exe, "--test"], "capabilities": ["core"]}]},
                }
                p_alt_disabled = {
                    **p_alt_default,
                    "manifest": {
                        "checks": [{"name": "n", "argv": [node_exe, disable_flag, "--test"], "capabilities": ["core"]}]
                    },
                }

                # Default Node hits `src/opt.js` (NOT `src/index.js`!): `beta` salvages to `opt.js:alpha`, `alpha` is rejected!
                ep_alt_def = public_entrypoints.resolve_public_entrypoints(root_alt, p_alt_default, "node")
                self.assertEqual(ep_alt_def["allowed_entrypoints"], {"src/opt.js"})
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        'import { alpha } from "../src/index.js";\n',
                        language="node",
                        original_root=root_alt,
                        plan=p_alt_default,
                    )["ok"]
                )
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        'import { alpha } from "../src/shared.js";\n',
                        language="node",
                        original_root=root_alt,
                        plan=p_alt_default,
                    )["ok"]
                )
                salv_beta = public_entrypoints.validate_and_salvage_probe_imports(
                    'import { beta } from "../src/shared.js";\n',
                    language="node",
                    original_root=root_alt,
                    plan=p_alt_default,
                )
                self.assertTrue(salv_beta["ok"])
                self.assertIn("alpha as beta", salv_beta["test_code"])
                self.assertIn("../src/opt.js", salv_beta["test_code"])

                # Disabled flag hits `src/index.js` (NOT `src/opt.js`!)
                ep_alt_dis = public_entrypoints.resolve_public_entrypoints(root_alt, p_alt_disabled, "node")
                self.assertEqual(ep_alt_dis["allowed_entrypoints"], {"src/index.js"})
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        'import { alpha } from "../src/opt.js";\n',
                        language="node",
                        original_root=root_alt,
                        plan=p_alt_disabled,
                    )["ok"]
                )

    def test_r3_go_multi_goos_per_config_binding_and_version_tags(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            go_root = _init_git_repo(
                base / "gomulti",
                {
                    "go.mod": "module example.com/multi\n\ngo 1.26\n",
                    "a_linux.go": "package multi\nfunc hidden(i int) int { return i }\n",
                    "a_windows.go": "package multi\nfunc hidden(i string) string { return i }\n",
                    "v_go126.go": "//go:build go1.26\n\npackage multi\nfunc futureHelper(x int) int { return x }\n",
                    "a_windows_test.go": (
                        "package multi\nimport \"testing\"\n"
                        "func TestWin(t *testing.T) { _ = hidden(\"ok\"); _ = futureHelper(1) }\n"
                    ),
                },
            )
            inv = ["a_linux.go", "a_windows.go", "v_go126.go"]
            dual_plan = {
                "root": str(go_root),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": inv}],
                "inventory": inv,
                "manifest": {
                    "checks": [
                        {"name": "go-lin", "argv": ["go", "test", "./..."], "env": {"GOOS": "linux", "GOARCH": "amd64"}, "capabilities": ["core"]},
                        {"name": "go-win", "argv": ["go", "test", "./..."], "env": {"GOOS": "windows", "GOARCH": "amd64"}, "capabilities": ["core"]},
                    ]
                },
            }
            hint = test_coupling.author_compatibility_requirements(go_root, dual_plan)
            self.assertIsNotNone(hint)
            assert hint is not None
            by_sym = {s["symbol"]: s for s in hint["symbols"]}
            self.assertEqual(by_sym["hidden"]["signature"], "func hidden(i string) string")
            self.assertEqual([t["goos"] for t in by_sym["hidden"]["targets"]], ["windows"])
            self.assertEqual(by_sym["futureHelper"]["signature"], "func futureHelper(x int) int")

            # Without `go.mod` version (unknown Go release), `//go:build go1.26` must downgrade from `confirmed`
            (go_root / "go.mod").unlink()
            hint_no_ver = test_coupling.author_compatibility_requirements(go_root, dual_plan)
            assert hint_no_ver is not None
            syms_no_ver = {s["symbol"] for s in hint_no_ver["symbols"]}
            self.assertIn("hidden", syms_no_ver)
            self.assertNotIn("futureHelper", syms_no_ver)

    def test_r4_cpp_header_include_search_order_and_ambiguity(self):
        import shutil
        from nanolize import differential_adapters

        cxx_bin = shutil.which("c++")
        self.assertIsNotNone(cxx_bin)
        assert cxx_bin is not None

        with tempfile.TemporaryDirectory() as td:
            cpp_root = _init_git_repo(
                Path(td) / "cpporder",
                {
                    "include/api.h": "typedef int public_choice;\n",
                    "include/unique_pub.h": "int only_public(void);\n",
                    "src/secret/api.h": "typedef int private_choice;\n",
                    "src/api.cpp": '#include "../include/api.h"\nint only_public(void){return 1;}\n',
                },
            )
            inv = ["include/api.h", "include/unique_pub.h", "src/secret/api.h", "src/api.cpp"]
            base_plan = {
                "root": str(cpp_root),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": inv}],
                "inventory": inv,
            }
            plan_priv_first = {
                **base_plan,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-Isrc/secret", "-Iinclude", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }
            plan_pub_first = {
                **base_plan,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-Iinclude", "-Isrc/secret", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }
            plan_iquote_priv = {
                **base_plan,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-iquote", "src/secret", "-Iinclude", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }
            plan_isystem_priv_first = {
                **base_plan,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-isystem", "src/secret", "-Iinclude", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }
            plan_unknown_order = {
                **base_plan,
                "manifest": {"checks": [{"name": "ct", "argv": ["ctest", "--test-dir", "build"], "capabilities": ["core"]}]},
            }

            # 1) `-Isrc/secret -Iinclude` resolves both `"api.h"` and `<api.h>` to private header -> MUST reject!
            for bad_inc in ('#include "api.h"\nint main(){return 0;}\n', "#include <api.h>\nint main(){return 0;}\n"):
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        bad_inc, language="cpp", original_root=cpp_root, plan=plan_priv_first
                    )["ok"]
                )
            # 2) `-Iinclude -Isrc/secret` resolves both `"api.h"` and `<api.h>` to public header -> MUST allow!
            for ok_inc in ('#include "api.h"\nint main(){public_choice x=0;return x;}\n', "#include <api.h>\nint main(){public_choice x=0;return x;}\n"):
                self.assertTrue(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        ok_inc, language="cpp", original_root=cpp_root, plan=plan_pub_first
                    )["ok"]
                )

            # 3) `-iquote src/secret -Iinclude`: quote `"api.h"` MUST reject, angle `<api.h>` MUST allow AND compile with adapter flags!
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '#include "api.h"\nint main(){return 0;}\n',
                    language="cpp",
                    original_root=cpp_root,
                    plan=plan_iquote_priv,
                )["ok"]
            )
            angle_probe = "#include <api.h>\nint main(){public_choice x=0; return x;}\n"
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    angle_probe,
                    language="cpp",
                    original_root=cpp_root,
                    plan=plan_iquote_priv,
                )["ok"]
            )
            probe_dir = cpp_root / ".nanolize_diff_probe"
            probe_dir.mkdir(exist_ok=True)
            probe_rel = ".nanolize_diff_probe/diff_probe.cpp"
            (cpp_root / probe_rel).write_text(angle_probe, encoding="utf-8")
            for compile_plan in (plan_iquote_priv, plan_pub_first, plan_isystem_priv_first):
                inc_flags = [*differential_adapters._discover_cpp_include_flags(cpp_root, compile_plan), "-I.nanolize_diff_probe"]
                comp = subprocess.run(
                    [cxx_bin, "-std=c++17", *inc_flags, probe_rel, "-o", ".nanolize_diff_probe/probe_bin"],
                    cwd=cpp_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(comp.returncode, 0, f"Adapter flags {inc_flags} failed compile: {comp.stderr}")

            # 4) Unknown `-I` order rejects colliding `"api.h"` as ambiguous, while allowing unambiguous `"unique_pub.h"`!
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '#include "api.h"\nint main(){return 0;}\n',
                    language="cpp",
                    original_root=cpp_root,
                    plan=plan_unknown_order,
                )["ok"]
            )
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '#include "unique_pub.h"\nint main(){return 0;}\n',
                    language="cpp",
                    original_root=cpp_root,
                    plan=plan_unknown_order,
                )["ok"]
            )

            # 5) Root private `api.h` vs `-isystem include` (`include/api.h` public): auto `-I.` MUST NOT shadow `-isystem include`!
            root_isys = _init_git_repo(
                Path(td) / "cppisys",
                {
                    "include/api.h": "typedef int public_choice;\n",
                    "api.h": "typedef int private_choice;\n",
                    "src/api.cpp": '#include "../include/api.h"\nint run(void){return 1;}\n',
                },
            )
            inv_isys = ["include/api.h", "api.h", "src/api.cpp"]
            base_isys = {
                "root": str(root_isys),
                "selection": {"kept": ["core"], "removed": []},
                "capabilities": [{"id": "core", "files": inv_isys}],
                "inventory": inv_isys,
            }
            plan_only_isystem = {
                **base_isys,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-isystem", "include", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }
            plan_explicit_dot_and_isystem = {
                **base_isys,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-isystem", "include", "-I.", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }
            plan_iquote_dot_isystem = {
                **base_isys,
                "manifest": {
                    "checks": [{"name": "cxx", "argv": [cxx_bin, "-iquote", ".", "-isystem", "include", "-c", "src/api.cpp"], "capabilities": ["core"]}]
                },
            }

            (root_isys / ".nanolize_diff_probe").mkdir(exist_ok=True)
            isys_flags = [*differential_adapters._discover_cpp_include_flags(root_isys, plan_only_isystem), "-I.nanolize_diff_probe"]
            self.assertNotIn("-I.", isys_flags)
            for hdr_line in ('#include <api.h>', '#include "api.h"'):
                p_src = f"{hdr_line}\nint main(){{public_choice x=0; return x;}}\n"
                self.assertTrue(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        p_src, language="cpp", original_root=root_isys, plan=plan_only_isystem
                    )["ok"],
                    hdr_line,
                )
                (root_isys / probe_rel).write_text(p_src, encoding="utf-8")
                c_res = subprocess.run(
                    [cxx_bin, "-std=c++17", *isys_flags, probe_rel, "-o", ".nanolize_diff_probe/isys_bin"],
                    cwd=root_isys,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(c_res.returncode, 0, f"{hdr_line} failed under {isys_flags}: {c_res.stderr}")
                # Explicit `-isystem include -I.` in manifest MUST preserve `-I.` priority and statically reject both!
                self.assertFalse(
                    public_entrypoints.validate_and_salvage_probe_imports(
                        p_src, language="cpp", original_root=root_isys, plan=plan_explicit_dot_and_isystem
                    )["ok"]
                )
            self.assertIn("-I.", differential_adapters._discover_cpp_include_flags(root_isys, plan_explicit_dot_and_isystem))
            # `-iquote . -isystem include`: quote rejected, angle allowed & compiles `public_choice`!
            self.assertFalse(
                public_entrypoints.validate_and_salvage_probe_imports(
                    '#include "api.h"\nint main(){return 0;}\n',
                    language="cpp",
                    original_root=root_isys,
                    plan=plan_iquote_dot_isystem,
                )["ok"]
            )
            angle_isys = "#include <api.h>\nint main(){public_choice x=0; return x;}\n"
            self.assertTrue(
                public_entrypoints.validate_and_salvage_probe_imports(
                    angle_isys, language="cpp", original_root=root_isys, plan=plan_iquote_dot_isystem
                )["ok"]
            )
            (root_isys / probe_rel).write_text(angle_isys, encoding="utf-8")
            iq_isys_flags = [*differential_adapters._discover_cpp_include_flags(root_isys, plan_iquote_dot_isystem), "-I.nanolize_diff_probe"]
            c_iq = subprocess.run(
                [cxx_bin, "-std=c++17", *iq_isys_flags, probe_rel, "-o", ".nanolize_diff_probe/iq_isys_bin"],
                cwd=root_isys,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(c_iq.returncode, 0, c_iq.stderr)


if __name__ == "__main__":
    unittest.main()
