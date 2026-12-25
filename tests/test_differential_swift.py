# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit and live SwiftPM toolchain tests for Swift verification and differential testing."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nanolize import (
    differential_adapters,
    differential_testing,
    leaf_test_validity,
    public_entrypoints,
    ref_oracle_multilang,
    repository,
    rewrite,
    source_reference,
    verification,
)


def _find_swift_binary() -> str | None:
    import re
    import subprocess

    env_sw = os.environ.get("NANOLIZE_TEST_SWIFT") or shutil.which("swift")
    if not (env_sw and os.path.isfile(env_sw) and os.access(env_sw, os.X_OK)):
        return None
    try:
        proc = subprocess.run([env_sw, "--version"], capture_output=True, text=True, timeout=10, check=False)
        m_v = re.search(r"Swift version (\d+)\.(\d+)", (proc.stdout or "") + "\n" + (proc.stderr or ""))
        if proc.returncode != 0 or not m_v or (int(m_v.group(1)), int(m_v.group(2))) < (5, 9):
            return None
    except (OSError, subprocess.SubprocessError):
        return None
    return env_sw


SWIFT_BIN = _find_swift_binary()


class SwiftVerificationRobustnessTests(unittest.TestCase):
    def test_parse_junit_merges_swiftpm_xctest_and_swift_testing_companion_xml(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            primary = base / "cases.xml"
            companion = base / "cases-swift-testing.xml"
            primary.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="2" failures="0" errors="0">\n'
                '  <testcase classname="PkgTests.MathTests" name="testOne" time="0.001"/>\n'
                '  <testcase classname="PkgTests.MathTests" name="testTwo" time="0.001"/>\n'
                "</testsuite></testsuites>\n",
                encoding="utf-8",
            )
            companion.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="SwiftTesting" tests="2" failures="1" errors="0">\n'
                '  <testcase classname="SuiteA" name="units()" time="0.001"/>\n'
                '  <testcase classname="SuiteA" name="tens()" time="0.001">'
                '<failure message="Expectation failed: 10 == 99">tens failed</failure></testcase>\n'
                "</testsuite></testsuites>\n",
                encoding="utf-8",
            )
            res = leaf_test_validity.parse_junit(str(primary), root=base, runner="swift")
            self.assertEqual(res["case_evidence"], "available")
            self.assertEqual(res["cases"], {"passed": 3, "failed": 1, "errors": 0, "skipped": 0, "executed": 4})
            self.assertEqual(res["case_status"]["SuiteA::tens()"], "failed")
            self.assertEqual(res["case_status"]["PkgTests.MathTests::testOne"], "passed")

            # Unrelated JUnit runners (default/pytest) must NOT merge Swift companion XML.
            non_swift = leaf_test_validity.parse_junit(str(primary), root=base, runner="pytest")
            self.assertEqual(non_swift["cases"], {"passed": 2, "failed": 0, "errors": 0, "skipped": 0, "executed": 2})

            # Pure Swift Testing package where SwiftPM only emits cases-swift-testing.xml:
            primary.unlink()
            self.assertEqual(
                leaf_test_validity.parse_junit(str(primary), root=base, runner="pytest")["case_evidence"],
                "unavailable",
            )
            only_st = leaf_test_validity.parse_junit(str(primary), root=base, runner="swift")
            self.assertEqual(only_st["case_evidence"], "available")
            self.assertEqual(only_st["cases"], {"passed": 1, "failed": 1, "errors": 0, "skipped": 0, "executed": 2})

            # `_without` clears both primary and companion XML reports on retry.
            primary.write_text("<testsuite/>", encoding="utf-8")
            verification._without(str(primary))
            self.assertFalse(primary.exists())
            self.assertFalse(companion.exists())

    def test_custom_swiftpm_test_target_path_is_classified_and_protected_as_test(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Package.swift").write_text(
                "// swift-tools-version: 5.9\n"
                "import PackageDescription\n"
                "let package = Package(\n"
                '    name: "Kit",\n'
                '    products: [.library(name: "Kit", targets: ["Kit"])],\n'
                "    targets: [\n"
                '        .target(name: "Kit"),\n'
                '        // .testTarget(name: "Fake", path: "Sources/Kit"),\n'
                '        .testTarget(name: "Acceptance", dependencies: ["Kit"], path: "Quality")\n'
                "    ]\n"
                ")\n",
                encoding="utf-8",
            )
            (root / "Sources" / "Kit").mkdir(parents=True)
            (root / "Sources" / "Kit" / "Kit.swift").write_text("public func answer() -> Int { 42 }\n", encoding="utf-8")
            (root / "Tests" / "KitTests").mkdir(parents=True)
            (root / "Tests" / "KitTests" / "Smoke.swift").write_text("final class Smoke {}\n", encoding="utf-8")
            (root / "Quality").mkdir()
            for fn in ("CoreTest.swift", "AnswerSpec.swift", "Acceptance.swift"):
                (root / "Quality" / fn).write_text(f"final class {fn[:-6]} {{}}\n", encoding="utf-8")

            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(root), check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(root), check=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
            subprocess.run(["git", "add", "-A"], cwd=str(root), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(root), check=True)

            snap = repository.collect_snapshot(root)
            self.assertTrue(snap["complete"])
            self.assertEqual(snap["files"]["Sources/Kit/Kit.swift"]["kind"], "source")
            for fn in ("CoreTest.swift", "AnswerSpec.swift", "Acceptance.swift"):
                self.assertEqual(snap["files"][f"Quality/{fn}"]["kind"], "test", fn)
            self.assertEqual(snap["metrics"]["source_files"], 1)

            fake_orig = {"snapshot": snap, "verification_inputs": {}, "checks": []}
            prot = rewrite.protected_files(root, {}, {"Sources/Kit/Kit.swift"}, original=fake_orig)
            for fn in ("CoreTest.swift", "AnswerSpec.swift", "Acceptance.swift"):
                self.assertIn(f"Quality/{fn}", prot)

    def test_explicitly_carried_swift_manifest_remains_in_lent_build_configuration(self):
        plan = {
            "size_measurement": {
                "excluded_files": {
                    "Package.swift": {"category": "carried", "tokens": 30},
                    "Package@swift-5.9.swift": {"category": "verifier_configuration", "tokens": 30},
                }
            }
        }
        sealed = {"protected_files": ["Package.swift", "Package@swift-5.9.swift"]}
        lent = source_reference.build_configuration(plan, sealed=sealed)
        self.assertEqual(lent, ["Package.swift", "Package@swift-5.9.swift"])


class SwiftDifferentialStaticTests(unittest.TestCase):
    def _make_ink_like_tree(self, root: Path, *, consolidated: bool = False, drop_public: bool = False, rename_label: bool = False):
        root.mkdir(parents=True, exist_ok=True)
        (root / "Package.swift").write_text(
            "// swift-tools-version: 5.9\n"
            "import PackageDescription\n"
            "let package = Package(\n"
            '    name: "Ink",\n'
            "    products: [\n"
            '        .library(name: "Ink", targets: ["Ink"]),\n'
            '        .executable(name: "ink-cli", targets: ["InkCLI"])\n'
            "    ],\n"
            "    targets: [\n"
            '        .target(name: "Ink"),\n'
            '        .executableTarget(name: "InkCLI", dependencies: ["Ink"]),\n'
            '        .testTarget(name: "InkTests", dependencies: ["Ink"])\n'
            "    ]\n"
            ")\n",
            encoding="utf-8",
        )
        (root / "Sources" / "InkCLI").mkdir(parents=True, exist_ok=True)
        (root / "Sources" / "InkCLI" / "main.swift").write_text('import Ink\nprint(MarkdownParser().html(from: "# Hi"))\n', encoding="utf-8")

        vis = "internal" if drop_public else "public"
        param_sig = "markdown: String" if rename_label else "from markdown: String"
        if not consolidated:
            (root / "Sources" / "Ink" / "API").mkdir(parents=True, exist_ok=True)
            (root / "Sources" / "Ink" / "Internal").mkdir(parents=True, exist_ok=True)
            (root / "Sources" / "Ink" / "API" / "Markdown.swift").write_text(
                "public struct Markdown {\n"
                "    public var html: String\n"
                "    public internal(set) var title: String?\n"
                "    public var metadata: [String: String]\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "Sources" / "Ink" / "API" / "Modifier.swift").write_text(
                "public struct Modifier {\n"
                "    public enum Target: String,\n"
                "                        CaseIterable {\n"
                "        case headings\n"
                "        case paragraphs\n"
                "    }\n"
                "    public var target: Target\n"
                "    public init(target: Target) { self.target = target }\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "Sources" / "Ink" / "API" / "MarkdownParser.swift").write_text(
                "public struct MarkdownParser {\n"
                "    public init() {}\n"
                "    public init(modifiers: [Modifier]) {}\n"
                f"    {vis} func html({param_sig}) -> String {{ parse(markdown).html }}\n"
                "    public func parse(_ markdown: String) -> Markdown {\n"
                "        if markdown.hasPrefix(\"# \") {\n"
                "            let t = String(markdown.dropFirst(2))\n"
                '            return Markdown(html: "<h1>\\(t)</h1>", title: t, metadata: [:])\n'
                "        }\n"
                '        return Markdown(html: "<p>\\(markdown)</p>", title: nil, metadata: [:])\n'
                "    }\n"
                "}\n"
                "public extension MarkdownParser {\n"
                "    mutating func addModifier(_ modifier: Modifier) {}\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "Sources" / "Ink" / "Internal" / "Reader.swift").write_text(
                "internal struct Reader { func read() -> String { \"\" } }\n",
                encoding="utf-8",
            )
        else:
            (root / "Sources" / "Ink").mkdir(parents=True, exist_ok=True)
            (root / "Sources" / "Ink" / "Ink.swift").write_text(
                "public struct Markdown {\n"
                "    public var html: String\n"
                "    public private(set) var title: String?\n"
                "    public var metadata: [String: String]\n"
                "}\n"
                "public struct Modifier {\n"
                "    public enum Target: String,\n"
                "                        CaseIterable {\n"
                "        case headings, paragraphs\n"
                "    }\n"
                "    public var target: Target\n"
                "    public init(target: Target) { self.target = target }\n"
                "}\n"
                "public struct MarkdownParser {\n"
                "    public init(modifiers: [Modifier] = []) {}\n"
                f"    {vis} func html({param_sig}) -> String {{ parse(markdown).html }}\n"
                "    public func parse(_ markdown: String) -> Markdown {\n"
                "        if markdown.hasPrefix(\"# \") {\n"
                "            let t = String(markdown.dropFirst(2))\n"
                '            return Markdown(html: "<h1>\\(t)</h1>", title: t, metadata: [:])\n'
                "        }\n"
                '        return Markdown(html: "<p>\\(markdown)</p>", title: nil, metadata: [:])\n'
                "    }\n"
                "    public mutating func addModifier(_ modifier: Modifier) {}\n"
                "}\n",
                encoding="utf-8",
            )

    def test_stage_a_consolidation_visibility_and_label_narrowing(self):
        adapter = differential_adapters.get_adapter("swift")
        plan = {
            "capabilities": [{"id": "ink_lib", "files": [
                "Sources/Ink/API/Markdown.swift",
                "Sources/Ink/API/Modifier.swift",
                "Sources/Ink/API/MarkdownParser.swift",
                "Sources/Ink/Internal/Reader.swift",
            ]}],
            "selection": {"kept": ["ink_lib"]},
        }
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            cand_merged = base / "cand_merged"
            cand_internal = base / "cand_internal"
            cand_relabeled = base / "cand_relabeled"

            self._make_ink_like_tree(orig, consolidated=False)
            self._make_ink_like_tree(cand_merged, consolidated=True)
            self._make_ink_like_tree(cand_internal, consolidated=True, drop_public=True)
            self._make_ink_like_tree(cand_relabeled, consolidated=True, rename_label=True)

            # 1. Consolidating 4 files -> 1 file + merging init() & init(modifiers:) into init(modifiers: = []) -> 0 missing!
            d_ok = adapter.scan_surface_diff(orig, cand_merged, plan)
            self.assertEqual(d_ok["counts"]["missing_public_modules"], 0)
            self.assertEqual(d_ok["counts"]["missing_public_symbols"], 0)
            self.assertEqual(d_ok["counts"]["narrowed_signatures"], 0)

            # 2. Downgrading public func html(from:) -> internal -> flagged as missing_public_symbols!
            d_int = adapter.scan_surface_diff(orig, cand_internal, plan)
            missing_quals = {item["qualified"] for item in d_int["missing_public_symbols"]}
            self.assertIn("Ink.MarkdownParser.html(from:)", missing_quals)

            # 3. Changing external argument label html(from:) -> html(markdown:) -> flagged as narrowed_signatures!
            d_lbl = adapter.scan_surface_diff(orig, cand_relabeled, plan)
            narrowed_quals = {item["qualified"] for item in d_lbl["narrowed_signatures"]}
            self.assertIn("Ink.MarkdownParser.html(from:)", narrowed_quals)

            # 4. Public entrypoint boundary: Ink is allowed, InkCLI and @testable are rejected!
            ep = public_entrypoints.resolve_public_entrypoints(orig, plan, "swift")
            self.assertEqual(ep["allowed_entrypoints"], {"Ink"})
            self.assertIn("InkCLI", ep["disallowed_modules"])

            bad_testable = "import XCTest\n@testable import Ink\nfinal class T: XCTestCase { func testA() { XCTAssertTrue(true) } }\n"
            c1, _, r1 = adapter.veto_and_salvage(bad_testable, set())
            self.assertIsNone(c1)
            self.assertIn("forbidden_testable_import", r1)

            bad_cli = "import XCTest\nimport InkCLI\nfinal class T: XCTestCase { func testA() { XCTAssertTrue(true) } }\n"
            v_cli = public_entrypoints.validate_and_salvage_probe_imports(
                bad_cli, language="swift", original_root=orig, plan=plan, entrypoint_info=ep
            )
            self.assertFalse(v_cli["ok"])
            self.assertIn("uncontracted_internal_import", v_cli["veto_reasons"])


class SwiftDifferentialLiveToolchainTests(unittest.TestCase):
    def _write_calc_pkg(self, root: Path, *, buggy_parse: bool = False, drop_public_html: bool = False, fix_overflow: bool = False):
        root.mkdir(parents=True, exist_ok=True)
        (root / "Package.swift").write_text(
            "// swift-tools-version: 5.9\n"
            "import PackageDescription\n"
            "let package = Package(\n"
            '    name: "MiniInk",\n'
            '    products: [.library(name: "MiniInk", targets: ["MiniInk"])],\n'
            '    targets: [.target(name: "MiniInk")]\n'
            ")\n",
            encoding="utf-8",
        )
        (root / "Sources" / "MiniInk").mkdir(parents=True, exist_ok=True)
        html_vis = "internal" if drop_public_html else "public"
        heading_html = '"<h2>\\(t)</h2>"' if buggy_parse else '"<h1>\\(t)</h1>"'
        clamp_logic = "return max(0, min(100, pct))" if fix_overflow else "return pct"
        (root / "Sources" / "MiniInk" / "MiniInk.swift").write_text(
            "public enum ParseError: Error, Equatable { case emptyInput }\n"
            "public struct Doc: Equatable {\n"
            "    public var html: String\n"
            "    public var meta: [String: String]\n"
            "}\n"
            "public struct Parser {\n"
            "    public init() {}\n"
            f"    {html_vis} func html(from text: String) -> String {{\n"
            "        if text.hasPrefix(\"# \") {\n"
            "            let t = String(text.dropFirst(2))\n"
            f"            return {heading_html}\n"
            "        }\n"
            '        return "<p>\\(text)</p>"\n'
            "    }\n"
            "    public func parseStrict(_ text: String) throws -> Doc {\n"
            "        if text.isEmpty { throw ParseError.emptyInput }\n"
            '        return Doc(html: html(from: text), meta: ["b": "2", "a": "1"])\n'
            "    }\n"
            "    public func clampPercent(_ pct: Int) -> Int {\n"
            f"        {clamp_logic}\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )

    @unittest.skipIf(SWIFT_BIN is None, "Swift toolchain not available on this host")
    def test_live_swift_differential_round_counterexamples_guards_and_ratchet_replay(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            cand_buggy = base / "cand_buggy"
            cand_fixed = base / "cand_fixed"
            cand_regressed_guard = base / "cand_regressed_guard"
            job = base / "job"
            job.mkdir()

            self._write_calc_pkg(orig, buggy_parse=False, fix_overflow=False)
            self._write_calc_pkg(cand_buggy, buggy_parse=True, drop_public_html=False, fix_overflow=True)
            self._write_calc_pkg(cand_fixed, buggy_parse=False, drop_public_html=False, fix_overflow=True)
            self._write_calc_pkg(cand_regressed_guard, buggy_parse=False, drop_public_html=False, fix_overflow=False)

            plan = {
                "files": ["Sources/MiniInk/MiniInk.swift"],
                "capabilities": [{"id": "core", "files": ["Sources/MiniInk/MiniInk.swift"]}],
                "selection": {"kept": ["core"]},
                "manifest": {
                    "checks": [{"name": "swift_test", "argv": [SWIFT_BIN, "test"]}],
                },
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "reference_repeats": 1,
                    "reference_oracle": "on",
                    "review_invariants": True,
                }
            }

            probe_ref = (
                "import XCTest\n"
                "import MiniInk\n"
                "final class ProbeHeadingTests: XCTestCase {\n"
                "    func testHeadingAndThrows() {\n"
                '        _ = RefOracle.check("h1") { Parser().html(from: "# Hello") }\n'
                '        _ = RefOracle.check("strict_ok") { try Parser().parseStrict("# Title") }\n'
                '        _ = RefOracle.check("strict_empty") { try Parser().parseStrict("") }\n'
                '        RefOracle.state("dict_order", ["z": 9, "a": 1])\n'
                "    }\n"
                "}\n"
            )
            guard_probe = (
                "import XCTest\n"
                "import MiniInk\n"
                "final class GuardClampTests: XCTestCase {\n"
                "    func testClampBounds() {\n"
                "        XCTAssertEqual(Parser().clampPercent(150), 100)\n"
                "        XCTAssertEqual(Parser().clampPercent(-20), 0)\n"
                "        XCTAssertEqual(Parser().clampPercent(50), 50)\n"
                "    }\n"
                "}\n"
            )

            def mock_challenger(_prompt, payload, _schema):
                self.assertEqual(payload["language"], "swift")
                return {
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "MiniInk.Parser.html",
                            "category": "behavior_divergence",
                            "rationale": "Heading level mismatch",
                            "test_code": probe_ref,
                        }
                    ],
                    "review_signals": [
                        {
                            "target_symbol": "MiniInk.Parser.clampPercent",
                            "kind": "possible_improvement",
                            "property": "numeric",
                            "guard_test_code": guard_probe,
                        }
                    ],
                    "probed_clean_symbols": [],
                    "summary": "tested MiniInk",
                }

            # Round 1 on cand_buggy: ordinary counterexample accepted + positive improvement guard sealed!
            r1 = differential_testing.run_differential_round(
                job,
                orig,
                cand_buggy,
                plan=plan,
                policy=policy,
                candidate_id="cand-1",
                challenger_fn=mock_challenger,
            )
            self.assertEqual(r1["language"], "swift")
            self.assertEqual(r1["outcome"], "counterexamples_found")
            self.assertEqual(r1["new_counterexamples"], 1)
            self.assertFalse(differential_testing.is_differential_cleared(r1))

            led = differential_testing.load_ledger(job)
            guards = [e for e in led["ratchet"] if e.get("preserved_candidate_fix")]
            ordinary = [e for e in led["ratchet"] if not e.get("preserved_candidate_fix")]
            self.assertEqual(len(ordinary), 1)
            self.assertEqual(len(guards), 1)

            # Replay after repair on cand_fixed: both ordinary ratchet and improvement guard pass -> converged!
            differential_testing.seal_discovery_after_repair_start(job, {"check_validation": policy}, plan)
            r2 = differential_testing.run_differential_round(
                job,
                orig,
                cand_fixed,
                plan=plan,
                policy=policy,
                candidate_id="cand-2",
                allow_discovery=False,
            )
            self.assertEqual(r2["outcome"], "budget_exhausted")
            self.assertEqual(r2["mode"], "ratchet_replay")
            self.assertEqual(r2["ratchet_passed"], 2)
            self.assertTrue(differential_testing.is_differential_cleared(r2))

            # Reverting the positive fix on cand_regressed_guard triggers preserved_fix_regressed!
            r3 = differential_testing.run_differential_round(
                job,
                orig,
                cand_regressed_guard,
                plan=plan,
                policy=policy,
                candidate_id="cand-3",
                allow_discovery=False,
            )
            self.assertTrue(r3["preserved_fix_regressed"])
            self.assertFalse(differential_testing.is_differential_cleared(r3))

    def test_p0_p1_unit_regressions_manifest_overlap_carry_and_veto(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1) Shared directory separated by `sources` / `exclude` + test `resources` + raw-string literal example.
            manifest = (
                '// swift-tools-version: 5.9\n'
                'import PackageDescription\n'
                'let doc = #".testTarget(name: "Fake", path: "Examples")"#\n'
                'let package = Package(\n'
                '    name: "Kit",\n'
                '    products: [.library(name: "Kit", targets: ["Kit"])],\n'
                '    targets: [\n'
                '        .target(name: "Kit", path: "Shared", exclude: ["Acceptance.swift", "Answers.txt"], sources: ["Kit.swift"]),\n'
                '        .testTarget(name: "Acceptance", dependencies: ["Kit"], path: "Shared", exclude: ["Kit.swift"], sources: ["Acceptance.swift"], resources: [.copy("Answers.txt")])\n'
                '    ]\n'
                ')\n'
            )
            (root / "Package.swift").write_text(manifest, encoding="utf-8")
            (root / "Package@swift-6.0.swift").write_text(manifest, encoding="utf-8")
            (root / "Shared").mkdir()
            (root / "Shared" / "Kit.swift").write_text("public func answer() -> Int { 42 }\n", encoding="utf-8")
            (root / "Shared" / "Acceptance.swift").write_text("import XCTest\n", encoding="utf-8")
            (root / "Shared" / "Answers.txt").write_text("42\n", encoding="utf-8")
            (root / "Examples").mkdir()
            (root / "Examples" / "Main.swift").write_text("public struct Demo {}\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
            subprocess.run(["git", "add", "--all"], cwd=root, check=True)
            subprocess.run(
                ["git", "-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "-qm", "init"],
                cwd=root,
                check=True,
            )
            snap = repository.collect_snapshot(root)
            self.assertEqual(snap["files"]["Shared/Kit.swift"]["kind"], "source")
            self.assertEqual(snap["files"]["Shared/Acceptance.swift"]["kind"], "test")
            self.assertEqual(snap["files"]["Shared/Answers.txt"]["kind"], "test")
            self.assertEqual(snap["files"]["Examples/Main.swift"]["kind"], "source")

            # 2) Carried `Package.swift` / `Package@swift-*.swift` are actually copied by `source_reference.provide`.
            from nanolize import capabilities

            plan = capabilities.plan_capabilities(
                root,
                {
                    "schema_version": 1,
                    "name": "Kit",
                    "goal": "Answer",
                    "capabilities": [{"id": "kit", "label": "Kit", "required": True, "paths": ["."]}],
                    "carry": ["Package.swift", "Package@swift-6.0.swift"],
                    "checks": [],
                },
                excluded=[],
            )
            job = root / "job"
            auth = job / "auth"
            (auth / ".nanolize-rewrite").mkdir(parents=True)
            seal = {"mode": "rewrite", "protected_files": ["Package.swift", "Package@swift-6.0.swift"], "frozen_test_modules": []}
            (job / "plan.json").write_text(__import__("json").dumps(plan), encoding="utf-8")
            (job / source_reference.SEALED).write_text(__import__("json").dumps(seal), encoding="utf-8")
            cfg = {"root": str(root), "job_dir": str(job), "size_measurement": plan["size_measurement"]}
            source_reference.provide(cfg, auth, mode="initial")
            ref_dir = auth / source_reference.DIRECTORY
            self.assertTrue((ref_dir / "Package.swift").is_file())
            self.assertTrue((ref_dir / "Package@swift-6.0.swift").is_file())

            # 3) Empty companion `cases-swift-testing.xml` without `cases.xml` is NOT available case evidence.
            empty_st = root / "empty-swift-testing.xml"
            empty_st.write_text('<?xml version="1.0" encoding="UTF-8"?><testsuites></testsuites>', encoding="utf-8")
            pj = leaf_test_validity.parse_junit(str(root / "empty.xml"), root=root, runner="swift")
            self.assertEqual(pj["case_evidence"], "unavailable")

            # 4) String interpolation smuggling (`\(try String(contentsOfFile: ...))`) is caught by Gate 1 veto.
            adapter = differential_adapters.get_adapter("swift")
            bad_interp = (
                'import XCTest\nimport Kit\n'
                'final class T: XCTestCase {\n'
                '    func testLeak() throws {\n'
                '        let s = "leak: \\(try String(contentsOfFile: "Package.swift"))"\n'
                '        XCTAssertFalse(s.isEmpty)\n'
                '    }\n}\n'
            )
            clean_c, _, reasons = adapter.veto_and_salvage(bad_interp, set(), twin_oracle_mode="off")
            self.assertIsNone(clean_c)
            self.assertIn("source_file_read", reasons)

            # 5) Sealed compilation keeps `test_code` verbatim at byte 0 (`#line` invariant).
            sample_probe = 'import XCTest\nimport Kit\nfinal class ZeroTests: XCTestCase {\n    func testLine() {\n        RefOracle.state("ln", #line)\n    }\n}\n'
            sealed_src = ref_oracle_multilang.compile_standalone_test(
                "swift", sample_probe, {"steps": [{"kind": "state", "label": "ln", "meta": "Int", "val": "i:5"}]}
            )
            self.assertTrue(sealed_src.startswith(sample_probe))

    @unittest.skipUnless(SWIFT_BIN is not None, "SwiftPM toolchain not installed")
    def test_live_swift_line_preservation_skip_guard_and_batch_string_literal(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            cand = base / "cand"
            self._write_calc_pkg(orig, buggy_parse=False, fix_overflow=False)
            self._write_calc_pkg(cand, buggy_parse=False, fix_overflow=True)
            for p, line_expr, key_expr in [(orig, "line", 'k != "Title"'), (cand, "0", "true")]:
                with (p / "Sources" / "MiniInk" / "MiniInk.swift").open("a", encoding="utf-8") as fp:
                    fp.write(
                        f"public func captureLine(_ msg: String, line: UInt = #line) -> UInt {{ {line_expr} }}\n"
                        f"public func allowKey(_ k: String) -> Bool {{ {key_expr} }}\n"
                    )
            plan = {
                "files": ["Sources/MiniInk/MiniInk.swift"],
                "capabilities": [{"id": "core", "files": ["Sources/MiniInk/MiniInk.swift"]}],
                "selection": {"kept": ["core"]},
                "manifest": {"checks": [{"name": "swift_test", "argv": [SWIFT_BIN, "test"]}]},
            }
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "on", "reference_repeats": 1}}
            scratch = base / "scratch"
            scratch.mkdir()
            adapter = differential_adapters.get_adapter("swift")

            # P0-1 & order: `#line` call-site inside `ZeroTests` passes post-seal replay on Original and kills Candidate!
            line_probe = (
                "import XCTest\n"
                "import MiniInk\n"
                "final class ZeroTests: XCTestCase {\n"
                "    func testDefaultLine() {\n"
                '        let ln = captureLine("hi")\n'
                '        RefOracle.state("line", ln)\n'
                "    }\n"
                "}\n"
            )
            verdict = differential_testing.adjudicate_counterexample(
                orig,
                cand,
                {
                    "target_capability": "core",
                    "target_symbol": "MiniInk.captureLine",
                    "category": "behavior_divergence",
                    "rationale": "#line forwarding regression",
                    "test_code": line_probe,
                },
                plan=plan,
                policy=policy,
                scratch_dir=scratch,
                adapter=adapter,
                repeats=1,
            )
            self.assertTrue(verdict["accepted"], verdict)

            # P0-3: Candidate skipping via `XCTSkip` must NOT receive `verified_improvement_guard`.
            skip_guard = (
                "import XCTest\n"
                "import MiniInk\n"
                "final class SkipGuardTests: XCTestCase {\n"
                "    func testOk() { XCTAssertEqual(Parser().clampPercent(50), 50) }\n"
                "    func testSkipped() throws {\n"
                '        if allowKey("Title") { throw XCTSkip("skip on candidate") }\n'
                '        XCTAssertTrue(allowKey("Title"))\n'
                "    }\n"
                "}\n"
            )
            gv = differential_testing.adjudicate_improvement_guard(
                orig, cand, skip_guard, plan=plan, policy=policy, scratch_dir=scratch, adapter=adapter
            )
            self.assertFalse(gv["accepted"], gv)
            self.assertEqual(gv["status"], "ast_vetoed")
            self.assertIn("forbidden_skip", gv.get("veto_reasons", []))
            rt_skip = adapter.run_counterexample(
                cand, skip_guard, plan=plan, policy=policy, scratch_dir=scratch
            )
            self.assertNotEqual(rt_skip["exit_code"], 0)
            self.assertEqual(rt_skip["skipped"], 1)

            # P0-2: Batch ratchet with class named `Title` and literal `"Title"` must NOT corrupt string literal!
            title_guard = (
                "import XCTest\n"
                "import MiniInk\n"
                "final class Title: XCTestCase {\n"
                "    func testTitleLiteral() {\n"
                '        XCTAssertTrue(allowKey("Title"))\n'
                "    }\n"
                "}\n"
            )
            ok_gv = differential_testing.adjudicate_improvement_guard(
                orig, cand, title_guard, plan=plan, policy=policy, scratch_dir=scratch, adapter=adapter
            )
            self.assertTrue(ok_gv["accepted"], ok_gv)
            (base / "g0.swift").write_text(title_guard, encoding="utf-8")
            (base / "g1.swift").write_text(verdict["clean_code"], encoding="utf-8")
            ledger = {
                "ratchet": [
                    {
                        "id": "g0",
                        "capability": "core",
                        "category": "behavior_divergence",
                        "round": 1,
                        "language": "swift",
                        "target_symbol": "MiniInk.allowKey",
                        "file": "g0.swift",
                        "repaired_in_round": 1,
                        "preserved_candidate_fix": True,
                        "sha256": differential_testing._code_fingerprint(title_guard),
                    },
                    {
                        "id": "g1",
                        "capability": "core",
                        "category": "behavior_divergence",
                        "round": 1,
                        "language": "swift",
                        "target_symbol": "MiniInk.captureLine",
                        "file": "g1.swift",
                        "repaired_in_round": 1,
                        "preserved_candidate_fix": False,
                        "sha256": differential_testing._code_fingerprint(verdict["clean_code"]),
                    },
                ]
            }
            batch_res = differential_testing.verify_ratchet(
                base, orig, ledger, batch_ratchet=True, plan=plan, policy=policy, scratch_dir=scratch, adapter=adapter
            )
            iso_res = differential_testing.verify_ratchet(
                base, orig, ledger, batch_ratchet=False, plan=plan, policy=policy, scratch_dir=scratch, adapter=adapter
            )
            self.assertTrue(batch_res["batch_used"])
            self.assertEqual(batch_res["passed_ids"], ["g1"])
            self.assertTrue(batch_res["preserved_fix_regressed"])
            self.assertEqual(batch_res["passed_ids"], iso_res["passed_ids"])
            self.assertEqual(batch_res["preserved_fix_regressed"], iso_res["preserved_fix_regressed"])

    def test_v3_carried_scripts_language_detection_and_empty_rewritable_guard(self):
        carried = [f"scripts/tool{i}.sh" for i in range(5)] + ["scripts/tests.rb"]
        swift_log_plan = {
            "files": [
                "Sources/Logging/Logging.swift",
                "Sources/Logging/LogHandler.swift",
                "Sources/Logging/Locks.swift",
                *carried,
            ],
            "size_measurement": {"excluded_files": {p: {"category": "carried"} for p in carried}},
        }
        self.assertEqual(
            differential_adapters.detect_supported_differential_language(swift_log_plan, None, "auto"),
            "swift",
        )
        self.assertEqual(
            differential_adapters.detect_differential_language(swift_log_plan, None, "auto"),
            "swift",
        )
        # Pure unsupported source repos remain None (`unsupported_language`), while Terraform resolves `"terraform"`.
        self.assertEqual(
            differential_adapters.detect_supported_differential_language({"files": ["main.tf"]}, None, "auto"),
            "terraform",
        )
        self.assertIsNone(
            differential_adapters.detect_supported_differential_language({"files": ["src/doc.rb"]}, None, "auto")
        )
        # Empty rewritable scope when unsupported source exists must NOT falsely pass as Python.
        all_carried_rb = {
            "files": ["src/doc.rb", "scripts/check.py"],
            "size_measurement": {
                "excluded_files": {
                    "src/doc.rb": {"category": "carried"},
                    "scripts/check.py": {"category": "carried"},
                }
            },
        }
        self.assertIsNone(
            differential_adapters.detect_supported_differential_language(all_carried_rb, None, "auto")
        )
        # All seven supported languages stay exact.
        for expected, sample_files in [
            ("python", ["a.py"]),
            ("node", ["src/index.js"]),
            ("go", ["core.go"]),
            ("rust", ["src/lib.rs"]),
            ("cpp", ["src/main.cpp"]),
            ("swift", ["Sources/Kit/Core.swift"]),
            ("terraform", ["main.tf"]),
        ]:
            self.assertEqual(
                differential_adapters.detect_supported_differential_language({"files": sample_files}, None, "auto"),
                expected,
            )

    def test_v3_surface_diff_nested_return_and_protocol_implication_and_fileid_batch(self):
        adapter = differential_adapters.get_adapter("swift")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            cand = base / "cand"
            for p in (orig, cand):
                (p / "Sources" / "Logging").mkdir(parents=True)
                (p / "Package.swift").write_text(
                    "// swift-tools-version: 5.9\nimport PackageDescription\n"
                    'let package = Package(name: "Logging", products: [.library(name: "Logging", targets: ["Logging"])], targets: [.target(name: "Logging")])\n',
                    encoding="utf-8",
                )
            (orig / "Sources" / "Logging" / "Logging.swift").write_text(
                "public struct Logger {\n"
                "    public struct Metadata { public enum Value: Equatable { case string(String) } }\n"
                "    public struct Message: ExpressibleByStringLiteral, ExpressibleByStringInterpolation, Equatable {\n"
                "        public init(stringLiteral value: String) {}\n"
                "    }\n"
                "    public subscript(metadataKey key: String) -> Logger.Metadata.Value? { nil }\n"
                "}\n",
                encoding="utf-8",
            )
            (cand / "Sources" / "Logging" / "Logging.swift").write_text(
                "public struct Logger {\n"
                "    public struct Metadata { public enum Value: Equatable { case string(String) } }\n"
                "    public struct Message: ExpressibleByStringInterpolation, Equatable {\n"
                "        public init(stringLiteral value: String) {}\n"
                "    }\n"
                "    public subscript(metadataKey key: String) -> Metadata.Value? { nil }\n"
                "}\n",
                encoding="utf-8",
            )
            plan = {
                "files": ["Sources/Logging/Logging.swift"],
                "capabilities": [{"id": "core", "files": ["Sources/Logging/Logging.swift"]}],
                "selection": {"kept": ["core"]},
            }
            diff = adapter.scan_surface_diff(orig, cand, plan=plan)
            self.assertEqual(diff["narrowed_signatures"], [], diff)
            self.assertEqual(diff["missing_public_symbols"], [], diff)

            # `#fileID` probes decline batch renaming so module prefix stays `DiffProbeTests/...`.
            timed_out, batch_map = adapter.run_batch(
                cand,
                [("r0", 'import XCTest\nfinal class T: XCTestCase { func testF() { _ = #fileID } }\n')],
                plan={"manifest": {"checks": [{"name": "t", "argv": [SWIFT_BIN or "swift", "test"]}]}},
                policy={},
                scratch_dir=base,
            )
            self.assertFalse(timed_out)
            self.assertEqual(batch_map, {})

    def test_swift_confinement_skipped_counts_gate1_and_missing_toolchain_ratchet(self):
        adapter = differential_adapters.get_adapter("swift")

        # 1) Skipped XCTest cases must NOT count as executed in `_tests_ran`.
        self.assertEqual(
            verification._tests_ran({"stdout": "Test Case '-[PkgTests.T testA]' skipped (0.001 seconds).\n", "stderr": ""}),
            0,
        )
        self.assertEqual(
            verification._tests_ran({
                "stdout": (
                    "Test Case '-[PkgTests.T testA]' passed (0.001 seconds).\n"
                    "Test Case '-[PkgTests.T testB]' skipped (0.001 seconds).\n"
                ),
                "stderr": "",
            }),
            1,
        )

        # 2) `String.init(contentsOfFile:)`, `FileManager()`, and same-line `; import InkCLI` must be vetoed.
        init_read = (
            "import XCTest\nimport Ink\n"
            "final class T: XCTestCase {\n"
            '    func testA() throws { _ = try String.init(contentsOfFile: "Package.swift"); XCTAssertTrue(true) }\n'
            "}\n"
        )
        c_ir, _, r_ir = adapter.veto_and_salvage(init_read, set())
        self.assertIsNone(c_ir)
        self.assertIn("source_file_read", r_ir)

        fm_ctor = (
            "import XCTest\nimport Ink\n"
            "final class T: XCTestCase {\n"
            "    func testA() { _ = FileManager(); XCTAssertTrue(true) }\n"
            "}\n"
        )
        c_fm, _, r_fm = adapter.veto_and_salvage(fm_ctor, set())
        self.assertIsNone(c_fm)
        self.assertIn("source_file_read", r_fm)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            SwiftDifferentialStaticTests()._make_ink_like_tree(orig, consolidated=False)
            plan_ep = {
                "capabilities": [{"id": "ink_lib", "files": ["Sources/Ink/API/Markdown.swift"]}],
                "selection": {"kept": ["ink_lib"]},
            }
            ep = public_entrypoints.resolve_public_entrypoints(orig, plan_ep, "swift")
            same_line_imp = "import XCTest; import InkCLI\nfinal class T: XCTestCase { func testA() { XCTAssertTrue(true) } }\n"
            v_sl = public_entrypoints.validate_and_salvage_probe_imports(
                same_line_imp, language="swift", original_root=orig, plan=plan_ep, entrypoint_info=ep
            )
            self.assertFalse(v_sl["ok"])
            self.assertIn("uncontracted_internal_import", v_sl["veto_reasons"])

            # 3) Per-copy Swift module cache isolation & scratch symlink/hardlink protection.
            copy_a, copy_b, outside = base / "copy_a", base / "copy_b", base / "outside"
            SwiftDifferentialStaticTests()._make_ink_like_tree(copy_a, consolidated=True)
            SwiftDifferentialStaticTests()._make_ink_like_tree(copy_b, consolidated=True)
            outside.mkdir()
            victim = outside / "Package.swift"
            victim.write_text("UNTOUCHED\n", encoding="utf-8")
            (copy_a / ".nanolize_diff_harness").symlink_to(outside, target_is_directory=True)
            h_a, _ = differential_adapters._prepare_swift_harness(copy_a)
            self.assertIsNotNone(h_a)
            self.assertFalse((copy_a / ".nanolize_diff_harness").is_symlink())
            self.assertEqual(victim.read_text(encoding="utf-8"), "UNTOUCHED\n")

            env_a = differential_adapters._build_swift_sandbox_env("/usr/bin/swift", {}, copy_root=copy_a)
            env_b = differential_adapters._build_swift_sandbox_env("/usr/bin/swift", {}, copy_root=copy_b)
            self.assertNotEqual(env_a["CLANG_MODULE_CACHE_PATH"], env_b["CLANG_MODULE_CACHE_PATH"])
            self.assertNotEqual(env_a["SWIFTPM_MODULECACHE_OVERRIDE"], env_b["SWIFTPM_MODULECACHE_OVERRIDE"])

            # 4) Pre-existing XML in repo is ignored when no junit_file was requested, and `../` target path is rejected.
            fake_xml = copy_a / ".nanolize_diff_cases.xml"
            fake_xml.write_text('<testsuite><testcase classname="T" name="testFakePass"/></testsuite>', encoding="utf-8")
            p_n, f_n, s_n, _ = differential_adapters._parse_swift_test_results_full(
                None, "Test Case '-[DiffProbeTests.T testReal]' skipped (0.001 seconds).\n"
            )
            self.assertEqual(p_n, [])
            self.assertEqual(s_n, ["T.testReal"])

            trav_pkg = base / "trav_pkg"
            trav_pkg.mkdir()
            (trav_pkg / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "P", products: [.library(name: "P", targets: ["P"])], '
                'targets: [.target(name: "P", path: "../outside")])\n',
                encoding="utf-8",
            )
            self.assertIsNone(differential_adapters._parse_swiftpm_manifest_details(trav_pkg))

            # 5) Symlinked ancestor `sub/Package.swift` is NOT read during `swiftpm_test_target_paths`,
            #    and explicit disjoint `.testTarget(..., path: ".", sources: ["RootTests.swift"])` IS classified as test.
            (outside / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "E", targets: [.testTarget(name: "ET", path: "Hijack")])\n',
                encoding="utf-8",
            )
            sym_repo = base / "sym_repo"
            sym_repo.mkdir()
            (sym_repo / "sub").symlink_to(outside, target_is_directory=True)
            self.assertEqual(repository.swiftpm_test_target_paths(sym_repo, ["sub/Package.swift"]), ())

            disjoint_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "R", targets: [\n'
                '    .target(name: "R", path: ".", sources: ["Lib.swift"]),\n'
                '    .testTarget(name: "RT", path: ".", sources: ["RootCheck.swift"]),\n'
                '    .testTarget(name: "ST", path: "Sources", sources: ["ExtraCheck.swift"])\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("RootCheck.swift", disjoint_rules))
            self.assertTrue(repository.swift_test_target_file("Sources/ExtraCheck.swift", disjoint_rules))
            self.assertFalse(repository.swift_test_target_file("Lib.swift", disjoint_rules))

            # 6) Missing/unauthorized Swift toolchain marks `verify_ratchet` as `not_run` with zero regressions.
            probe_f = base / "r_sw.swift"
            probe_txt = "import XCTest\nfinal class T: XCTestCase { func testA() { XCTAssertTrue(true) } }\n"
            probe_f.write_text(probe_txt, encoding="utf-8")
            led_unauth = {
                "language": "swift",
                "ratchet": [{
                    "id": "r_sw", "capability": "ink_lib", "category": "behavior_divergence", "round": 1,
                    "language": "swift", "target_symbol": "Ink.MarkdownParser", "file": "r_sw.swift",
                    "repaired_in_round": 1, "preserved_candidate_fix": False,
                    "sha256": differential_testing._code_fingerprint(probe_txt),
                }],
            }
            vr_unauth = differential_testing.verify_ratchet(
                base, copy_a, led_unauth,
                plan={"files": ["Sources/Ink/Ink.swift"], "manifest": {"checks": []}},
                policy={"differential_testing": {"enabled": True, "language": "swift"}},
                scratch_dir=base,
            )
            self.assertEqual(vr_unauth["status"], "not_run")
            self.assertEqual(vr_unauth["regressed"], [])

            # 7) Round-2 hardening checks:
            #    (a) Nonexistent `/missing/swift`, unrelated sibling `/usr/bin/true`, and `pytest -k swift` fail closed;
            fake_bin = base / "fake_bin"
            fake_bin.mkdir()
            for bname in ("unrelated_tool", "swift"):
                bp = fake_bin / bname
                bp.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                bp.chmod(0o755)
            self.assertEqual(
                differential_adapters._resolve_authorized_swift(
                    {"manifest": {"checks": [{"name": "c", "argv": [str(fake_bin / "unrelated_tool")]}]}}
                ),
                (None, {}),
            )
            self.assertEqual(
                differential_adapters._resolve_authorized_swift(
                    {"manifest": {"checks": [{"name": "c", "argv": [str(base / "no_such_swift"), "test"]}]}}
                ),
                (None, {}),
            )
            self.assertEqual(
                differential_adapters._resolve_authorized_swift(
                    {"manifest": {"checks": [{"name": "c", "argv": ["pytest", "-k", "swift"]}]}}
                ),
                (None, {}),
            )

            #    (b) Sealed discovery ledger with `verify_ratchet` returning `not_run` MUST NOT clear candidate;
            job_nr = base / "job_nr"
            (job_nr / "differential").mkdir(parents=True)
            (job_nr / "r_sw.swift").write_text(probe_txt, encoding="utf-8")
            (job_nr / "differential" / "ledger.json").write_text(
                __import__("json").dumps({
                    "schema": "nanolize.differential_ledger.v1",
                    "language": "swift",
                    "rounds_run": 1,
                    "discovery_rounds_run": 1,
                    "discovery_sealed": True,
                    "tool_statuses": {"challenger": "complete", "fuzzing": "disabled", "codegraph": "disabled"},
                    "ratchet": led_unauth["ratchet"],
                    "rounds": [],
                }),
                encoding="utf-8",
            )
            rnd_nr = differential_testing.run_differential_round(
                job_nr,
                copy_a,
                copy_a,
                plan={"files": ["Sources/Ink/Ink.swift"], "manifest": {"checks": [{"name": "c", "argv": ["/missing/swift", "test"]}]}},
                policy={"differential_testing": {"enabled": True, "language": "swift", "max_rounds": 1}},
                allow_discovery=False,
            )
            self.assertEqual(rnd_nr["outcome"], "unavailable")
            self.assertFalse(differential_testing.is_differential_cleared(rnd_nr))

            #    (c) Read-only `0o555` pre-existing `.nanolize_diff_harness` with symlinked `Package.swift` never writes through;
            ro_victim = base / "ro_victim.txt"
            ro_victim.write_text("UNTOUCHED", encoding="utf-8")
            ro_h = copy_b / ".nanolize_diff_harness"
            if os.path.lexists(ro_h):
                differential_adapters._reset_swift_scratch_path(ro_h)
            ro_h.mkdir(parents=True)
            (ro_h / "Package.swift").symlink_to(ro_victim)
            ro_h.chmod(0o555)
            try:
                h_clean, _ = differential_adapters._prepare_swift_harness(copy_b)
                self.assertIsNotNone(h_clean)
                self.assertEqual(ro_victim.read_text(encoding="utf-8"), "UNTOUCHED")
                self.assertFalse((ro_h / "Package.swift").is_symlink())
            finally:
                if ro_h.exists():
                    differential_adapters._reset_swift_scratch_path(ro_h)

            #    (d) `_make_copy(..., copy_files=True)` isolates inodes (no hardlink back to caller tree);
            holder_cp, tree_cp = differential_testing._make_copy(copy_a, base, copy_files=True)
            try:
                self.assertNotEqual(
                    (copy_a / "Sources" / "Ink" / "Ink.swift").stat().st_ino,
                    (tree_cp / "Sources" / "Ink" / "Ink.swift").stat().st_ino,
                )
            finally:
                shutil.rmtree(holder_cp, ignore_errors=True)

            #    (e) Backslash-prefixed manifest path & nested `Package.swift` `../` target traversal are rejected;
            self.assertIsNone(repository._read_contained_manifest_text(copy_a, "\\tmp\\outside\\Package.swift"))
            nested_pkg = base / "nested_escape_repo"
            (nested_pkg / "Sources" / "Lib").mkdir(parents=True)
            (nested_pkg / "Sources" / "Lib" / "Core.swift").write_text("public func f() -> Int { 1 }\n", encoding="utf-8")
            (nested_pkg / "SubPkg").mkdir()
            (nested_pkg / "SubPkg" / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "Sub", targets: [.testTarget(name: "QA", path: "../Sources/Lib")])\n',
                encoding="utf-8",
            )
            esc_rules = repository.swiftpm_test_target_paths(nested_pkg, ["SubPkg/Package.swift"])
            self.assertEqual(esc_rules, ())
            self.assertFalse(repository.swift_test_target_file("Sources/Lib/Core.swift", esc_rules))

            #    (f) Contextual `.init(contentsOfFile: ...)` is blocked by Swift Gate 1 veto;
            ctx_init_probe = (
                'import XCTest\nimport Ink\n'
                'final class T: XCTestCase {\n'
                '    func testCtx() throws {\n'
                '        let s: String = try .init(contentsOfFile: "Package.swift", encoding: .utf8)\n'
                '        XCTAssertFalse(s.isEmpty)\n'
                '    }\n}\n'
            )
            c_ctx, _, r_ctx = differential_adapters.get_adapter("swift").veto_and_salvage(ctx_init_probe, set(), twin_oracle_mode="off")
            self.assertIsNone(c_ctx)
            self.assertIn("source_file_read", r_ctx)

            #    (g) Mixed serial baseline (`tests_ran=2`, no `case_status`) vs partial Swift Testing XML (`executed=1`) regresses,
            #        and parallel XCTest console skip reclassifies XML `<testcase>` from `passed` to `skipped`.
            verdict_mix, reason_mix = verification.compare_result(
                {"name": "swift_test", "compare": "exit"},
                {"status": "passed", "exit_code": 0, "tests_ran": 2},
                {
                    "status": "passed",
                    "exit_code": 0,
                    "case_evidence": "available",
                    "cases": {"passed": 1, "failed": 0, "errors": 0, "skipped": 0, "executed": 1},
                    "case_status": {"Suite::onlySt()": "passed"},
                },
            )
            self.assertEqual((verdict_mix, reason_mix), ("regressed", "baseline_cases_not_executed"))

            par_xml = base / "par_xc.xml"
            par_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="2" failures="0" errors="0">\n'
                '  <testcase classname="LT.LT" name="testPass" time="0.001"/>\n'
                '  <testcase classname="LT.LT" name="testSkip" time="0.001"/>\n'
                '</testsuite></testsuites>\n',
                encoding="utf-8",
            )
            par_parsed = leaf_test_validity.parse_junit(
                str(par_xml),
                root=base,
                runner="swift",
                console_output=(
                    "Tests/LT/LT.swift:5: LT.testSkip : Test skipped - env unavailable\n"
                    "Test Case 'LT.testSkip' skipped (0.001 seconds)\n"
                    "Test Case 'LT.testPass' passed (0.001 seconds)\n"
                ),
            )
            self.assertEqual(par_parsed["case_status"]["LT.LT::testSkip"], "skipped")
            self.assertEqual(par_parsed["case_status"]["LT.LT::testPass"], "passed")
            self.assertEqual(par_parsed["cases"], {"passed": 1, "failed": 0, "errors": 0, "skipped": 1, "executed": 1})

            # 8) Round-3 Swift hardening checks:
            #    (a) Shell literal `printf '%s' '; swift test'` never falsely authorizes Swift;
            self.assertEqual(
                differential_adapters._resolve_authorized_swift(
                    {"manifest": {"checks": [{"name": "c", "argv": ["sh", "-c", "printf '%s' '; swift test'"]}]}}
                ),
                (None, {}),
            )
            #    (b) `typealias Text = String; try Text(contentsOfFile: ...)` is vetoed by Gate 1;
            alias_probe = (
                'import XCTest\nimport Ink\n'
                'typealias Text = String\n'
                'final class T: XCTestCase {\n'
                '    func testAlias() throws {\n'
                '        let s = try Text(contentsOfFile: "Package.swift", encoding: .utf8)\n'
                '        XCTAssertFalse(s.isEmpty)\n'
                '    }\n}\n'
            )
            c_al, _, r_al = differential_adapters.get_adapter("swift").veto_and_salvage(alias_probe, set(), twin_oracle_mode="off")
            self.assertIsNone(c_al)
            self.assertIn("source_file_read", r_al)

            #    (c) Cross-module skip `-[ModB.T testA]` never contaminates passing `ModA.T::testA`,
            #        and ambiguous unqualified `T.testA` skip across two modules fails closed (`unavailable`);
            multi_mod_xml = base / "multi_mod.xml"
            multi_mod_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="2" failures="0" errors="0">\n'
                '  <testcase classname="ModA.T" name="testA" time="0.001"/>\n'
                '  <testcase classname="ModB.T" name="testA" time="0.001"/>\n'
                '</testsuite></testsuites>\n',
                encoding="utf-8",
            )
            qual_parsed = leaf_test_validity.parse_junit(
                str(multi_mod_xml),
                root=base,
                runner="swift",
                console_output="Test Case '-[ModB.T testA]' skipped (0.001 seconds).\nTest Case '-[ModA.T testA]' passed (0.001 seconds).\n",
            )
            self.assertEqual(qual_parsed["case_status"]["ModA.T::testA"], "passed")
            self.assertEqual(qual_parsed["case_status"]["ModB.T::testA"], "skipped")
            ambig_unqual = leaf_test_validity.parse_junit(
                str(multi_mod_xml),
                root=base,
                runner="swift",
                console_output="Test Case 'T.testA' skipped (0.001 seconds)\nTest Case 'T.testA' passed (0.001 seconds)\n",
            )
            self.assertEqual(ambig_unqual["case_evidence"], "unavailable")

            #    (d) Target `exclude: ["Extra.swift"]` in candidate `Package.swift` detects dropped public API;
            ex_orig, ex_cand = base / "ex_orig", base / "ex_cand"
            for side, excl_clause in ((ex_orig, ""), (ex_cand, ', exclude: ["Extra.swift"]')):
                (side / "Sources" / "Kit").mkdir(parents=True)
                (side / "Package.swift").write_text(
                    '// swift-tools-version: 5.9\nimport PackageDescription\n'
                    'let package = Package(name: "Kit", products: [.library(name: "Kit", targets: ["Kit"])], '
                    f'targets: [.target(name: "Kit"{excl_clause})])\n',
                    encoding="utf-8",
                )
                (side / "Sources" / "Kit" / "Core.swift").write_text("public func keep() -> Int { 1 }\n", encoding="utf-8")
                (side / "Sources" / "Kit" / "Extra.swift").write_text("public func movedOut() -> Int { 2 }\n", encoding="utf-8")
            sdiff_excl = differential_adapters.get_adapter("swift").scan_surface_diff(
                ex_orig,
                ex_cand,
                {"capabilities": [{"id": "core", "files": ["Sources/Kit/Core.swift", "Sources/Kit/Extra.swift"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("Kit.movedOut()", {it["qualified"] for it in sdiff_excl["missing_public_symbols"]})

            #    (e) Empty ratchet + missing Swift toolchain + healthy empty challenger response MUST NOT clear candidate,
            #        and `reference_oracle="off"` prompt does not recommend `RefOracle.check`.
            job_empty_sw = base / "job_empty_sw"
            rnd_empty_sw = differential_testing.run_differential_round(
                job_empty_sw,
                ex_orig,
                ex_orig,
                plan={
                    "files": ["Sources/Kit/Core.swift"],
                    "capabilities": [{"id": "core", "files": ["Sources/Kit/Core.swift"]}],
                    "selection": {"kept": ["core"]},
                    "manifest": {"checks": [{"name": "c", "argv": ["/missing/swift", "test"]}]},
                },
                policy={"differential_testing": {"enabled": True, "language": "swift", "max_rounds": 1}},
                challenger_fn=lambda _pr, _pl, _sc: {"counterexamples": [], "probed_clean_symbols": [], "summary": "ok"},
            )
            self.assertEqual(rnd_empty_sw["tool_statuses"]["whitebox_audit"], "unavailable")
            self.assertFalse(differential_testing.is_differential_cleared(rnd_empty_sw))
            sw_off_payload = __import__("json").dumps(
                differential_testing.build_challenger_payload(
                    {},
                    {},
                    differential_testing.diff_test_config({"differential_testing": {"enabled": True, "reference_oracle": "off"}}),
                    1,
                    language="swift",
                )
            )
            self.assertNotIn("RefOracle.check(", sw_off_payload)

            # 9) Round-4 Swift checks:
            #    (a) Production target with `sources: ["Shared"], exclude: ["Shared/Checks"]` preserves test target `Shared/Checks`;
            sh_rules = repository._parse_swiftpm_test_targets(
                'let package = Package(name: "P", targets: [\n'
                '    .target(name: "App", path: ".", sources: ["Shared"], exclude: ["Shared/Checks"]),\n'
                '    .testTarget(name: "Checks", path: "Shared/Checks")\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("Shared/Checks/Verify.swift", sh_rules))

            #    (b) Nested `.target(name: "Kit")` inside `.testTarget(..., dependencies: [.target(name: "Kit")])`
            #        never overwrites `.target(name: "Kit", path: "Lib")`;
            dep_pkg = base / "dep_pkg"
            (dep_pkg / "Lib").mkdir(parents=True)
            (dep_pkg / "Lib" / "Api.swift").write_text("public func keep() -> Int { 1 }\n", encoding="utf-8")
            (dep_pkg / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(\n'
                '    name: "Kit",\n'
                '    products: [.library(name: "Kit", targets: ["Kit"])],\n'
                '    targets: [\n'
                '        .target(name: "Kit", path: "Lib"),\n'
                '        .testTarget(name: "KitTests", dependencies: [.target(name: "Kit")])\n'
                '    ]\n'
                ')\n',
                encoding="utf-8",
            )
            dep_details = differential_adapters._parse_swiftpm_manifest_details(dep_pkg)
            self.assertEqual(dep_details["library_targets"]["Kit"], "Lib")

            #    (c) Truncated Swift output fails closed instead of certifying a partial pass;
            from unittest.mock import patch as _patch
            with _patch.object(
                differential_adapters,
                "_run_in_diff_sandbox",
                return_value={
                    "exit_code": 0,
                    "timed_out": False,
                    "output_truncated": True,
                    "stdout": "Test Case 'T.testA' passed (0.001 seconds)\n",
                    "stderr": "",
                },
            ), _patch.object(differential_adapters, "_resolve_authorized_swift", return_value=("/bin/true", {})):
                trunc_res = differential_adapters.get_adapter("swift").run_counterexample(
                    dep_pkg,
                    "import XCTest\nfinal class T: XCTestCase { func testA() { XCTAssertTrue(true) } }\n",
                    plan={},
                    policy={},
                    scratch_dir=base,
                )
                self.assertNotEqual(trunc_res["exit_code"], 0)
                self.assertGreater(trunc_res["failed"], 0)

    @unittest.skipUnless(SWIFT_BIN is not None, "SwiftPM toolchain not installed")
    def test_v3_live_ratchet_without_adapter_and_same_case_error_payload_summary(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            bad_cand = base / "bad_cand"
            good_cand = base / "good_cand"
            for p, line_expr, err_code in [(orig, "line", "1"), (bad_cand, "0", "2"), (good_cand, "line", "1")]:
                self._write_calc_pkg(p, buggy_parse=False, fix_overflow=False)
                with (p / "Sources" / "MiniInk" / "MiniInk.swift").open("a", encoding="utf-8") as fp:
                    fp.write(
                        "public enum KitIssue: Error, Equatable { case badCode(Int) }\n"
                        f"public func captureLine(_ msg: String, line: UInt = #line) -> UInt {{ {line_expr} }}\n"
                        f"public func checkCode() throws -> Int {{ throw KitIssue.badCode({err_code}) }}\n"
                    )
            carried = [f"scripts/tool{i}.sh" for i in range(5)] + ["scripts/tests.rb"]
            plan = {
                "files": ["Sources/MiniInk/MiniInk.swift", *carried],
                "size_measurement": {"excluded_files": {c: {"category": "carried"} for c in carried}},
                "capabilities": [{"id": "core", "files": ["Sources/MiniInk/MiniInk.swift"]}],
                "selection": {"kept": ["core"]},
                "manifest": {"checks": [{"name": "swift_test", "argv": [SWIFT_BIN, "test"]}]},
            }
            policy_auto = {"differential_testing": {"enabled": True, "language": "auto", "reference_oracle": "on", "reference_repeats": 1}}
            scratch = base / "scratch"
            scratch.mkdir()
            adapter = differential_adapters.get_adapter("swift")

            # 1) Same enum case with different associated value reports `threw KitIssue` on both sides.
            err_probe = (
                "import XCTest\nimport MiniInk\n"
                "final class ErrTests: XCTestCase {\n"
                "    func testErrPayload() {\n"
                '        RefOracle.check("err_case") { try checkCode() }\n'
                "    }\n}\n"
            )
            ev = differential_testing.adjudicate_counterexample(
                orig,
                bad_cand,
                {
                    "target_capability": "core",
                    "target_symbol": "MiniInk.checkCode",
                    "category": "behavior_divergence",
                    "rationale": "associated error code changed",
                    "test_code": err_probe,
                },
                plan=plan,
                policy=policy_auto,
                scratch_dir=scratch,
                adapter=adapter,
                repeats=1,
            )
            self.assertTrue(ev["accepted"], ev)
            self.assertEqual(ev.get("original_outcome"), "threw KitIssue")
            self.assertEqual(ev.get("candidate_outcome"), "threw KitIssue")

            # 2) `verify_ratchet` WITHOUT `adapter=` under `language="auto"` + carried scripts resolves Swift cleanly.
            (base / "r_err.swift").write_text(ev["clean_code"], encoding="utf-8")
            ledger = {
                "ratchet": [
                    {
                        "id": "r_err",
                        "capability": "core",
                        "category": "behavior_divergence",
                        "round": 1,
                        "target_symbol": "MiniInk.checkCode",
                        "file": "r_err.swift",
                        "repaired_in_round": None,
                        "preserved_candidate_fix": False,
                        "sha256": differential_testing._code_fingerprint(ev["clean_code"]),
                    }
                ]
            }
            bad_replay = differential_testing.verify_ratchet(
                base, bad_cand, ledger, plan=plan, policy=policy_auto, scratch_dir=scratch
            )
            good_replay = differential_testing.verify_ratchet(
                base, good_cand, ledger, plan=plan, policy=policy_auto, scratch_dir=scratch
            )
            self.assertEqual(bad_replay["status"], "complete")
            self.assertEqual(bad_replay["ordinary_passed"], 0)
            self.assertEqual(good_replay["status"], "complete")
            self.assertEqual(good_replay["ordinary_passed"], 1)

            # 3) Unresolvable language records `status == "not_run"` instead of fake behavioral failure.
            rb_dir = base / "rb_only"
            rb_dir.mkdir()
            (rb_dir / "app.rb").write_text("puts 1\n", encoding="utf-8")
            nr = differential_testing.verify_ratchet(
                base,
                rb_dir,
                ledger,
                plan={"files": ["app.rb"]},
                policy={"differential_testing": {"enabled": True, "language": "auto"}},
                scratch_dir=scratch,
            )
            self.assertEqual(nr["status"], "not_run")
            self.assertEqual(nr["regressed"], [])

    def test_swift_complementary_excludes_skip_symmetry_and_parallel_progress(self):
        from nanolize import repository

        # 1) Production and test targets sharing a directory via complementary `exclude` lists
        #    without explicit `sources` preserve the test target's Swift test files as `test`.
        comp_manifest = (
            '// swift-tools-version: 5.9\nimport PackageDescription\n'
            'let package = Package(\n'
            '    name: "SharedPkg",\n'
            '    targets: [\n'
            '        .target(name: "App", path: "Shared", exclude: ["AppTests.swift"]),\n'
            '        .testTarget(name: "AppTests", dependencies: ["App"], path: "Shared", exclude: ["App.swift"])\n'
            '    ]\n'
            ')\n'
        )
        rules = repository._parse_swiftpm_test_targets(comp_manifest, "")
        self.assertTrue(repository.swift_test_target_file("Shared/AppTests.swift", rules))
        self.assertFalse(repository.swift_test_target_file("Shared/App.swift", rules))

        # 2) `XCTSkip` is vetoed at Gate 1 and baseline runs with skipped cases are rejected symmetrically.
        adapter = differential_adapters.get_adapter("swift")
        skip_probe = (
            'import XCTest\nimport MiniInk\n'
            'final class T: XCTestCase {\n'
            '    func testOne() { XCTAssertEqual(1, 1) }\n'
            '    func testTwo() throws { throw XCTSkip("skip") }\n'
            '}\n'
        )
        c_sk, _, r_sk = adapter.veto_and_salvage(skip_probe, set(), twin_oracle_mode="off")
        self.assertIsNone(c_sk)
        self.assertIn("forbidden_skip", r_sk)

        with tempfile.TemporaryDirectory() as tmp:
            b = Path(tmp)
            verdict_sk = differential_testing.adjudicate_counterexample(
                b,
                b,
                {
                    "target_capability": "core",
                    "target_symbol": "f",
                    "category": "behavior_divergence",
                    "rationale": "r",
                    "test_code": "def test_a():\n    assert 1 == 1\n",
                },
                plan={"files": ["a.py"], "capabilities": [{"id": "core", "files": ["a.py"]}], "selection": {"kept": ["core"]}},
                policy={"differential_testing": {"enabled": True, "reference_oracle": "off"}},
                scratch_dir=b,
                repeats=1,
                runner_fn=lambda _root, _code: {
                    "exit_code": 0,
                    "timed_out": False,
                    "total": 2,
                    "passed": 1,
                    "failed": 0,
                    "skipped": 1,
                    "passed_names": ["test_a"],
                    "failed_names": [],
                    "skipped_names": ["test_b"],
                    "error_types": [],
                },
            )
            self.assertFalse(verdict_sk["accepted"])
            self.assertEqual(verdict_sk["status"], "original_no_cases")

        # 3) Non-verbose parallel XCTest progress output without `Test Case '...' passed` returns `None`
        #    (so silently skipped parallel tests are never counted as executed), while verbose/confirmed runs recover exact counts.
        par_out = {
            "stdout": "[1/2] Testing LT.T/testOne\n[2/2] Testing LT.T/testTwo\n✔ Test run with 0 tests passed after 0.001 seconds.\n",
            "stderr": "",
        }
        self.assertIsNone(verification._tests_ran(par_out))
        par_verbose_out = {
            "stdout": (
                "[1/2] Testing LT.T/testOne\n[2/2] Testing LT.T/testTwo\n"
                "Test Case 'T.testOne' passed (0.001 seconds)\n"
                "Test Case 'T.testTwo' passed (0.001 seconds)\n"
                "✔ Test run with 0 tests passed after 0.001 seconds.\n"
            ),
            "stderr": "",
        }
        self.assertEqual(verification._tests_ran(par_verbose_out), 2)
        par_all_skip = {
            "stdout": "[1/1] Testing LT.T/testOne\nTest Case 'LT.testOne' skipped (0.001 seconds)\n",
            "stderr": "",
        }
        self.assertEqual(verification._tests_ran(par_all_skip), 0)
        par_diag_skip = {
            "stdout": "[1/1] Testing LT.T/testOne\nTests/LT/T.swift:4: LT.testOne : Test skipped - reason\n",
            "stderr": "",
        }
        self.assertEqual(verification._tests_ran(par_diag_skip), 0)
        par_one_of_two_skip = {
            "stdout": (
                "[1/2] Testing LT.T/testOne\n[2/2] Testing LT.T/testTwo\n"
                "Test Case 'LT.testOne' passed (0.001 seconds)\n"
                "Test Case 'LT.testTwo' skipped (0.001 seconds)\n"
            ),
            "stderr": "",
        }
        self.assertEqual(verification._tests_ran(par_one_of_two_skip), 1)

        with tempfile.TemporaryDirectory() as td_diag:
            d_xml = Path(td_diag) / "diag.xml"
            d_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="LT.LT" name="testOne" time="0.001"/>'
                '</testsuite></testsuites>\n',
                encoding="utf-8",
            )
            d_parsed = leaf_test_validity.parse_junit(
                str(d_xml),
                root=Path(td_diag),
                runner="swift",
                console_output="Tests/LT/LT.swift:5: LT.testOne : Test skipped - reason\n",
            )
            self.assertEqual(d_parsed["case_status"]["LT.LT::testOne"], "skipped")
            self.assertEqual(d_parsed["cases"]["executed"], 0)

        empty_path_rules = repository._parse_swiftpm_test_targets(
            '// swift-tools-version: 5.9\nimport PackageDescription\n'
            'let package = Package(name: "RootPkg", targets: [\n'
            '    .target(name: "Lib", sources: ["Lib.swift"]),\n'
            '    .testTarget(name: "Checks", dependencies: ["Lib"], path: "", sources: ["Check.swift"])\n'
            '])\n',
            "",
        )
        self.assertTrue(repository.swift_test_target_file("Check.swift", empty_path_rules))
        self.assertFalse(repository.swift_test_target_file("Sources/Lib/Lib.swift", empty_path_rules))

        sources_excl_rules = repository._parse_swiftpm_test_targets(
            '// swift-tools-version: 5.9\nimport PackageDescription\n'
            'let package = Package(name: "SrcExcl", targets: [\n'
            '    .target(name: "Lib"),\n'
            '    .testTarget(name: "QA", dependencies: ["Lib"], path: "Sources", exclude: ["Lib"])\n'
            '])\n',
            "",
        )
        self.assertTrue(repository.swift_test_target_file("Sources/Check.swift", sources_excl_rules))
        self.assertFalse(repository.swift_test_target_file("Sources/Lib/Core.swift", sources_excl_rules))

        # 4) Production target at `Sources/Core` excluding `Checks` + test target at `Sources`
        #    declaring `sources: ["Core/Checks", "Extra"]` preserves `Sources/Core/Checks/Smoke.swift` as `test`.
        carved_hole_rules = repository._parse_swiftpm_test_targets(
            '// swift-tools-version: 5.9\nimport PackageDescription\n'
            'let package = Package(name: "CarvedHole", targets: [\n'
            '    .target(name: "Core", exclude: ["Checks"]),\n'
            '    .testTarget(name: "Checks", dependencies: ["Core"], path: "Sources", sources: ["Core/Checks", "Extra"])\n'
            '])\n',
            "",
        )
        self.assertTrue(repository.swift_test_target_file("Sources/Core/Checks/Smoke.swift", carved_hole_rules))
        self.assertTrue(repository.swift_test_target_file("Sources/Extra/Helper.swift", carved_hole_rules))
        self.assertFalse(repository.swift_test_target_file("Sources/Core/Engine.swift", carved_hole_rules))

        # 5) Symlinked `swift` and `swiftc` pointing to `swift-frontend` never let an earlier `swiftc` check
        #    bypass a subsequent `env -i /tools/swift test` check's empty environment allowlist.
        with tempfile.TemporaryDirectory() as td_sym:
            t_dir = Path(td_sym)
            fe = t_dir / "swift-frontend"
            fe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fe.chmod(0o755)
            (t_dir / "swift").symlink_to(fe)
            (t_dir / "swiftc").symlink_to(fe)
            sym_manifest = {
                "checks": [
                    {
                        "name": "compile",
                        "argv": [str(t_dir / "swiftc"), "-typecheck", "a.swift"],
                        "env_allowlist": ["WIDE_TOKEN", "PATH"],
                    },
                    {
                        "name": "test",
                        "argv": ["/usr/bin/env", "-i", str(t_dir / "swift"), "test"],
                        "env_allowlist": ["WIDE_TOKEN", "PATH"],
                    },
                ]
            }
            exe_sw, _ = differential_adapters._resolve_authorized_swift({"manifest": sym_manifest})
            self.assertEqual(exe_sw, str(t_dir / "swift"))
            eff_allow = differential_adapters._find_manifest_env_allowlist(
                sym_manifest,
                ("swift", "swiftc", "xcodebuild"),
                resolved_executable=exe_sw,
                primary_names=("swift",),
            )
            self.assertEqual(eff_allow, [])

        # 6) Non-verbose parallel SwiftPM XCTest run (`[k/N] Testing ...` without `Test Case '...' passed`)
        #    marks JUnit case evidence unavailable so silent `XCTSkip` childless XML cannot pass as `"passed"`.
        with tempfile.TemporaryDirectory() as td_nv:
            nv_xml = Path(td_nv) / "nv.xml"
            nv_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="2" failures="0" errors="0">\n'
                '  <testcase classname="LT.T" name="testPass" time="0.001"/>\n'
                '  <testcase classname="LT.T" name="testSkip" time="0.001"/>\n'
                '</testsuite></testsuites>\n',
                encoding="utf-8",
            )
            nv_parsed = leaf_test_validity.parse_junit(
                str(nv_xml),
                root=Path(td_nv),
                runner="swift",
                console_output="[1/2] Testing LT.T/testPass\n[2/2] Testing LT.T/testSkip\n",
            )
            self.assertEqual(nv_parsed["case_evidence"], "unavailable")
            v_parsed = leaf_test_validity.parse_junit(
                str(nv_xml),
                root=Path(td_nv),
                runner="swift",
                console_output=(
                    "[1/2] Testing LT.T/testPass\n[2/2] Testing LT.T/testSkip\n"
                    "Test Case 'T.testPass' passed (0.001 seconds)\n"
                    "Test Case 'T.testSkip' skipped (0.001 seconds)\n"
                ),
            )
            self.assertEqual(v_parsed["case_evidence"], "available")
            self.assertEqual(v_parsed["case_status"]["LT.T::testPass"], "passed")
            self.assertEqual(v_parsed["case_status"]["LT.T::testSkip"], "skipped")

        # 7) Missing companion `env -i PATH=/tools /missing/swiftc` preserves `[]` allowlist,
        #    `Package@swift-6.1.swift` is skipped under Swift 6.0 in favor of `Package.swift`,
        #    and missing explicit `.target(name: "Lib", path: "Custom")` is never redirected to `Sources`.
        with tempfile.TemporaryDirectory() as td_r9:
            b9 = Path(td_r9)
            tools9 = b9 / "tools"
            tools9.mkdir()
            sw9 = tools9 / "swift"
            sw9.write_text('#!/bin/sh\necho "Swift version 6.0.3"\nexit 0\n', encoding="utf-8")
            sw9.chmod(0o755)
            miss_comp_mf = {
                "checks": [
                    {
                        "name": "tc",
                        "argv": ["/usr/bin/env", "-i", f"PATH={tools9}", str(b9 / "missing" / "swiftc"), "-typecheck"],
                        "env_allowlist": ["WIDE_TOKEN", "PATH"],
                    }
                ]
            }
            exe9, _ = differential_adapters._resolve_authorized_swift({"manifest": miss_comp_mf})
            self.assertEqual(exe9, str(sw9))
            self.assertEqual(
                differential_adapters._find_manifest_env_allowlist(
                    miss_comp_mf,
                    ("swift", "swiftc", "xcodebuild"),
                    resolved_executable=exe9,
                    primary_names=("swift",),
                ),
                [],
            )

            ver_pkg = b9 / "ver_pkg"
            (ver_pkg / "Sources" / "CompatLib").mkdir(parents=True)
            (ver_pkg / "Sources" / "CompatLib" / "Api.swift").write_text("public func ok() -> Int { 1 }\n", encoding="utf-8")
            (ver_pkg / "Sources" / "FutureLib").mkdir(parents=True)
            (ver_pkg / "Sources" / "FutureLib" / "Api.swift").write_text("public func fut() -> Int { 2 }\n", encoding="utf-8")
            (ver_pkg / "Package.swift").write_text(
                '// swift-tools-version: 6.0\nimport PackageDescription\n'
                'let package = Package(name: "VP", products: [.library(name: "CompatProd", targets: ["CompatLib"])], '
                'targets: [.target(name: "CompatLib")])\n',
                encoding="utf-8",
            )
            (ver_pkg / "Package@swift-6.1.swift").write_text(
                '// swift-tools-version: 6.1\nimport PackageDescription\n'
                'let package = Package(name: "VP", products: [.library(name: "FutureProd", targets: ["FutureLib"])], '
                'targets: [.target(name: "FutureLib")])\n',
                encoding="utf-8",
            )
            det_60 = differential_adapters._parse_swiftpm_manifest_details(ver_pkg, swift_version=(6, 0, 3))
            self.assertEqual([p for p, _ in det_60["library_products"]], ["CompatProd"])
            det_61 = differential_adapters._parse_swiftpm_manifest_details(ver_pkg, swift_version=(6, 1, 0))
            self.assertEqual([p for p, _ in det_61["library_products"]], ["FutureProd"])
            probed_v = differential_adapters._get_or_probe_swift_version(sw9, {}, roots=(ver_pkg,))
            self.assertEqual(probed_v, (6, 0, 3))

            exp_o, exp_c = b9 / "exp_o", b9 / "exp_c"
            (exp_o / "Custom").mkdir(parents=True)
            (exp_o / "Custom" / "Lib.swift").write_text("public func run() -> Int { 1 }\n", encoding="utf-8")
            (exp_c / "Sources").mkdir(parents=True)
            (exp_c / "Sources" / "Unrelated.swift").write_text("public func run() -> Int { 1 }\n", encoding="utf-8")
            exp_mf = (
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "EP", products: [.library(name: "Lib", targets: ["Lib"])], '
                'targets: [.target(name: "Lib", path: "Custom")])\n'
            )
            (exp_o / "Package.swift").write_text(exp_mf, encoding="utf-8")
            (exp_c / "Package.swift").write_text(exp_mf, encoding="utf-8")
            exp_diff = adapter.scan_surface_diff(
                exp_o,
                exp_c,
                {"capabilities": [{"id": "core", "files": ["Custom/Lib.swift"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("Lib", {it["module"] for it in exp_diff["missing_public_modules"]})

            # Challenger workspace copy preserves `Sources/Lib/Core.swift` while stripping `Sources/Check.swift`
            # when `.testTarget(name: "QA", path: "Sources", exclude: ["Lib"])` shares `Sources/` via `exclude`.
            from unittest.mock import patch as _patch
            from nanolize import execution as _ex, leaf_test_design as _ltd
            from nanolize.job_tools import verify as _jv

            chal_src = b9 / "chal_src"
            (chal_src / "Sources" / "Lib").mkdir(parents=True)
            (chal_src / "Sources" / "Lib" / "Core.swift").write_text("public func keep() -> Int { 1 }\n", encoding="utf-8")
            (chal_src / "Sources" / "Check.swift").write_text("import XCTest\n", encoding="utf-8")
            (chal_src / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "CP", products: [.library(name: "Lib", targets: ["Lib"])], targets: [\n'
                '    .target(name: "Lib"),\n'
                '    .testTarget(name: "QA", dependencies: ["Lib"], path: "Sources", exclude: ["Lib"])\n'
                '])\n',
                encoding="utf-8",
            )

            class _DummyCtx:
                config = {}
                job_dir = None

                def read(self, _name: str):
                    return {}

            seen_ws: dict[str, bool] = {}

            def _fake_ltd_run(_role, ws_p, *_rest, **_kw):
                seen_ws["orig_core"] = (Path(ws_p) / "original" / "Sources" / "Lib" / "Core.swift").is_file()
                seen_ws["orig_check"] = (Path(ws_p) / "original" / "Sources" / "Check.swift").exists()
                seen_ws["cand_core"] = (Path(ws_p) / "candidate" / "Sources" / "Lib" / "Core.swift").is_file()
                seen_ws["cand_check"] = (Path(ws_p) / "candidate" / "Sources" / "Check.swift").exists()
                return {"status": "ok", "output": {"counterexamples": [], "probed_clean_symbols": [], "summary": "ok"}}

            with _patch.object(_ex, "_challenger_runner_config", return_value={"runner_argv": ["echo"]}), _patch.object(
                _ltd, "_run", side_effect=_fake_ltd_run
            ):
                runner_cb = _jv._build_challenger_runner(
                    _DummyCtx(),
                    chal_src,
                    chal_src,
                    {"differential_testing": {"enabled": True, "dynamic_tests": True}},
                )
                runner_cb("prompt", {"language": "swift", "reference_oracle_mode": "off"}, {})
            self.assertEqual(
                seen_ws,
                {"orig_core": True, "orig_check": False, "cand_core": True, "cand_check": False},
            )

            # 8) Round-10 Swift checks:
            #    (a) `make` in sibling dir never hijacks `env -i swiftc` allowlist;
            mk9 = tools9 / "make"
            mk9.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            mk9.chmod(0o755)
            swc9 = tools9 / "swiftc"
            swc9.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            swc9.chmod(0o755)
            mk_mf = {
                "checks": [
                    {"name": "mk", "argv": [str(mk9)], "env_allowlist": ["WIDE_TOKEN", "PATH"]},
                    {"name": "sc", "argv": ["/usr/bin/env", "-i", str(swc9), "-typecheck"], "env_allowlist": ["WIDE_TOKEN", "PATH"]},
                ]
            }
            self.assertEqual(
                differential_adapters._find_manifest_env_allowlist(
                    mk_mf,
                    ("swift", "swiftc", "xcodebuild"),
                    resolved_executable=str(sw9),
                    primary_names=("swift",),
                ),
                [],
            )

            #    (b) Swift Testing passing test named `"handles skipped items"` is counted as executed, not skipped;
            st_pass_out = {
                "stdout": '✔ Test "handles skipped items" passed after 0.001 seconds.\n✔ Test run with 1 test passed after 0.001 seconds.\n',
                "stderr": "",
            }
            self.assertEqual(verification._tests_ran(st_pass_out), 1)
            st_real_skip_out = {
                "stdout": '➜ Test "handles skipped items" skipped\n✔ Test run with 1 test passed after 0.001 seconds.\n',
                "stderr": "",
            }
            self.assertEqual(verification._tests_ran(st_real_skip_out), 0)

            #    (c) Explicit `sources: nil`, `exclude: nil`, `resources: nil` preserves SwiftPM `.testTarget` protection;
            nil_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "NilPkg", targets: [\n'
                '    .target(name: "Core", path: nil, exclude: nil, sources: nil),\n'
                '    .testTarget(name: "QA", dependencies: ["Core"], path: "QA", exclude: nil, sources: nil, resources: nil)\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("QA/Smoke.swift", nil_rules))
            self.assertFalse(repository.swift_test_target_file("Sources/Core/Core.swift", nil_rules))

            #    (d) `public_entrypoints.resolve_public_entrypoints(..., "swift")` honors `Package@swift-6.1.swift` on Swift 6.1;
            tools61 = b9 / "tools61"
            tools61.mkdir()
            sw61 = tools61 / "swift"
            sw61.write_text('#!/bin/sh\necho "Swift version 6.1.0"\nexit 0\n', encoding="utf-8")
            sw61.chmod(0o755)
            ep_61 = public_entrypoints.resolve_public_entrypoints(
                ver_pkg,
                {"manifest": {"checks": [{"name": "t", "argv": [str(sw61), "test"]}]}},
                "swift",
            )
            self.assertIn("FutureLib", ep_61["allowed_entrypoints"])
            v_61 = public_entrypoints.validate_and_salvage_probe_imports(
                "import XCTest\nimport FutureLib\nfinal class T: XCTestCase { func testA() { XCTAssertTrue(true) } }\n",
                language="swift",
                original_root=ver_pkg,
                plan={"manifest": {"checks": [{"name": "t", "argv": [str(sw61), "test"]}]}},
                entrypoint_info=ep_61,
            )
            self.assertTrue(v_61["ok"], v_61)

            #    (e) `roSplitFirstOutsideQuotes` splits `obj:` and `enum:` on `{` and `(` before incrementing depth.
            from nanolize import ref_oracle_multilang as _rom
            sw_rt_src = _rom.SWIFT_LIVE_ORACLE_SOURCE
            fn_off = sw_rt_src.index("func roSplitFirstOutsideQuotes")
            self.assertLess(
                sw_rt_src.index("if depth == 0 && s[i...].hasPrefix(sep)", fn_off),
                sw_rt_src.index('else if ch == "(" || ch == "[" || ch == "{"', fn_off),
            )

            # 9) Round-11 Swift checks:
            #    - trailing period on `➜ Test example() skipped.` counts as skipped;
            #    - root-level `.testTarget(path: ".", exclude: ["Sources"], sources: ["."])` protects `QA/Smoke.swift`;
            #    - `write_live_oracle_files("swift", ...)` preserves existing version-selected `.nanolize_diff_harness`;
            #    - static `_get_or_probe_swift_version` never invokes `_run_in_diff_sandbox`.
            st_dot_skip = {
                "stdout": "➜ Test example() skipped.\n✔ Test run with 1 test passed after 0.001 seconds.\n",
                "stderr": "",
            }
            self.assertEqual(verification._tests_ran(st_dot_skip), 0)

            root_dot_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "RootDot", targets: [\n'
                '    .target(name: "Core"),\n'
                '    .testTarget(name: "QA", dependencies: ["Core"], path: ".", exclude: ["Sources"], sources: ["."])\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("QA/Smoke.swift", root_dot_rules))
            self.assertFalse(repository.swift_test_target_file("Sources/Core/Engine.swift", root_dot_rules))

            ver_copy = b9 / "ver_copy"
            shutil.copytree(ver_pkg, ver_copy)
            h61, _ = differential_adapters._prepare_swift_harness(ver_copy, swift_version=(6, 1, 0))
            self.assertIsNotNone(h61)
            _rom.write_live_oracle_files("swift", ver_copy)
            self.assertIn("FutureProd", (h61 / "Package.swift").read_text(encoding="utf-8"))

            differential_adapters._SWIFT_VERSION_CACHE.clear()
            with _patch.object(differential_adapters, "_run_in_diff_sandbox", side_effect=AssertionError("must not execute")):
                self.assertEqual(differential_adapters._get_or_probe_swift_version(sw61, {}, roots=(ver_pkg,)), (6, 1, 0))

            # 10) Round-12 Swift checks:
            #     - `_build_swift_sandbox_env` does not restore host `PATH` when `env -i` (`PATH=""`) or `env_allowlist=[]` cleared it;
            #     - `Package.swift` (tools-version 6.0) takes precedence over older `Package@swift-5.9.swift` on Swift 6.0;
            #     - `.target(name: "Kit", path: libPath)` never invalidates static `.testTarget(name: "QA", path: "Quality")`;
            #     - populated XCTest XML + empty 0-case `*-swift-testing.xml` fails closed when console shows Swift Testing ran `@Test` cases.
            env_cleared = differential_adapters._build_swift_sandbox_env(str(sw9), {"PATH": ""}, env_allowlist=[])
            self.assertEqual(env_cleared["PATH"], str(tools9))
            env_unallowed = differential_adapters._build_swift_sandbox_env(str(sw9), {}, env_allowlist=[])
            self.assertEqual(env_unallowed["PATH"], str(tools9))

            old_ver_pkg = b9 / "old_ver_pkg"
            (old_ver_pkg / "Sources" / "ModernLib").mkdir(parents=True)
            (old_ver_pkg / "Sources" / "ModernLib" / "Api.swift").write_text("public func mod() -> Int { 1 }\n", encoding="utf-8")
            (old_ver_pkg / "Sources" / "LegacyLib").mkdir(parents=True)
            (old_ver_pkg / "Sources" / "LegacyLib" / "Api.swift").write_text("public func leg() -> Int { 2 }\n", encoding="utf-8")
            (old_ver_pkg / "Package.swift").write_text(
                '// swift-tools-version: 6.0\nimport PackageDescription\n'
                'let package = Package(name: "OVP", products: [.library(name: "ModernProd", targets: ["ModernLib"])], '
                'targets: [.target(name: "ModernLib")])\n',
                encoding="utf-8",
            )
            (old_ver_pkg / "Package@swift-5.9.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "OVP", products: [.library(name: "LegacyProd", targets: ["LegacyLib"])], '
                'targets: [.target(name: "LegacyLib")])\n',
                encoding="utf-8",
            )
            det_mod = differential_adapters._parse_swiftpm_manifest_details(old_ver_pkg, swift_version=(6, 0, 3))
            self.assertEqual([p for p, _ in det_mod["library_products"]], ["ModernProd"])
            det_leg = differential_adapters._parse_swiftpm_manifest_details(old_ver_pkg, swift_version=(5, 9, 2))
            self.assertEqual([p for p, _ in det_leg["library_products"]], ["LegacyProd"])

            dyn_prod_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "DynP", targets: [\n'
                '    .target(name: "Kit", path: computeLibPath()),\n'
                '    .testTarget(name: "QA", dependencies: ["Kit"], path: "Quality")\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("Quality/Smoke.swift", dyn_prod_rules))

            empty_comp_dir = b9 / "empty_comp"
            empty_comp_dir.mkdir()
            p_xml = empty_comp_dir / "cases.xml"
            c_xml = empty_comp_dir / "cases-swift-testing.xml"
            p_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="LT.T" name="testXC" time="0.001"/></testsuite></testsuites>\n',
                encoding="utf-8",
            )
            c_xml.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<testsuites/>\n', encoding="utf-8")
            ec_parsed = leaf_test_validity.parse_junit(
                str(p_xml),
                root=empty_comp_dir,
                runner="swift",
                console_output="Test Case 'T.testXC' passed (0.001 seconds)\n✔ Test run with 2 tests passed after 0.001 seconds.\n",
            )
            self.assertEqual(ec_parsed["case_evidence"], "unavailable")

            # 10) Round-13 checks:
            #     - `.testTarget(name: "QA", path: "Sources")` when production target uses `path: "Lib"` protects `Sources/Smoke.swift`;
            #     - `--disable-xctest` preserves case evidence for both primary-only and companion-only Swift Testing XML reports;
            #     - Swift Testing console skip accompanied by a childless XML `<testcase>` is classified as `skipped` (`executed` decremented).
            lib_src_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "CustomPaths", targets: [\n'
                '    .target(name: "Core", path: "Lib"),\n'
                '    .testTarget(name: "QA", dependencies: ["Core"], path: "Sources")\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("Sources/Smoke.swift", lib_src_rules))
            self.assertFalse(repository.swift_test_target_file("Lib/Core.swift", lib_src_rules))

            st_console_ok = "✔ Test alpha() passed after 0.001 seconds.\n✔ Test run with 1 test passed after 0.001 seconds.\n"
            for mode_lbl, write_companion in (("primary_only", False), ("companion_only", True)):
                d_dir = b9 / f"disable_xc_{mode_lbl}"
                d_dir.mkdir()
                base_j = d_dir / "cases.xml"
                target_j = d_dir / "cases-swift-testing.xml" if write_companion else base_j
                target_j.write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                    '<testcase classname="PkgTests" name="alpha()" time="0.001"/></testsuite></testsuites>\n',
                    encoding="utf-8",
                )
                p_orig = leaf_test_validity.parse_junit(
                    str(base_j),
                    root=d_dir,
                    runner="swift",
                    console_output=st_console_ok,
                    xctest_disabled=True,
                )
                self.assertEqual(p_orig["case_evidence"], "available", mode_lbl)
                self.assertEqual(p_orig["case_status"], {"PkgTests::alpha()": "passed"})
                target_j.write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                    '<testcase classname="PkgTests" name="beta()" time="0.001"/></testsuite></testsuites>\n',
                    encoding="utf-8",
                )
                p_cand = leaf_test_validity.parse_junit(
                    str(base_j),
                    root=d_dir,
                    runner="swift",
                    console_output="✔ Test beta() passed after 0.001 seconds.\n✔ Test run with 1 test passed after 0.001 seconds.\n",
                    xctest_disabled=True,
                )
                self.assertEqual(p_cand["case_evidence"], "available", mode_lbl)
                cmp_swap, _ = verification.compare_result(
                    {"name": "sw", "compare": "exit"},
                    {"name": "sw", "status": "passed", "exit_code": 0, "stdout": st_console_ok, "stderr": "", **p_orig},
                    {"name": "sw", "status": "passed", "exit_code": 0, "stdout": st_console_ok, "stderr": "", **p_cand},
                )
                self.assertEqual(cmp_swap, "regressed", mode_lbl)

            st_skip_dir = b9 / "st_childless_skip"
            st_skip_dir.mkdir()
            st_base_xml = st_skip_dir / "cases.xml"
            st_comp_xml = st_skip_dir / "cases-swift-testing.xml"
            st_comp_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="2" failures="0" errors="0">'
                '<testcase classname="PkgTests" name="alpha()" time="0.001"/>'
                '<testcase classname="PkgTests" name="beta()" time="0.001"/>'
                '</testsuite></testsuites>\n',
                encoding="utf-8",
            )
            p_before = leaf_test_validity.parse_junit(
                str(st_base_xml),
                root=st_skip_dir,
                runner="swift",
                console_output="✔ Test alpha() passed after 0.001 seconds.\n✔ Test beta() passed after 0.001 seconds.\n✔ Test run with 2 tests passed after 0.001 seconds.\n",
            )
            p_after = leaf_test_validity.parse_junit(
                str(st_base_xml),
                root=st_skip_dir,
                runner="swift",
                console_output='✔ Test alpha() passed after 0.001 seconds.\n✘ Test beta() skipped: "disabled"\n✔ Test run with 2 tests passed after 0.001 seconds.\n',
            )
            self.assertEqual(p_after["case_evidence"], "available")
            self.assertEqual(p_after["case_status"]["PkgTests::beta()"], "skipped")
            self.assertEqual(p_after["cases"]["executed"], 1)
            cmp_skip, _ = verification.compare_result(
                {"name": "sw", "compare": "exit"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": "", "stderr": "", **p_before},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": "", "stderr": "", **p_after},
            )
            self.assertEqual(cmp_skip, "regressed")

            # 11) Round-14 Swift checks:
            #     - exit-0 candidate run with `output_truncated=True` is NOT falsely accepted as a `BuildFailure` counterexample;
            #     - incomplete XCTest XML (fewer XML cases than confirmed console passes) is marked `unavailable`;
            #     - Swift Testing `(aka 'check()')` display-name skips are recognized in `_tests_ran` and `parse_junit`;
            #     - Swift 6 SE-0409 access-qualified imports (`internal import InternalKit`, `private import Glibc`, `@testable internal import`) are vetoed;
            #     - `Package@swift-6.swift` beats `Package.swift` (6.1) on Swift 6.1.0;
            #     - leading/trailing spaces in `path: " QA"` are preserved verbatim.
            from nanolize import public_entrypoints as _pe

            ws_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "WsPkg", targets: [\n'
                '    .target(name: "Core", path: "Lib"),\n'
                '    .testTarget(name: "Q", dependencies: ["Core"], path: " QA")\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file(" QA/Smoke.swift", ws_rules))
            self.assertFalse(repository.swift_test_target_file("QA/Smoke.swift", ws_rules))

            ver61_pkg = b9 / "ver61_pkg"
            (ver61_pkg / "Sources" / "BaseKit").mkdir(parents=True)
            (ver61_pkg / "Sources" / "BaseKit" / "A.swift").write_text("public func a() -> Int { 1 }\n", encoding="utf-8")
            (ver61_pkg / "Sources" / "Ver6Kit").mkdir(parents=True)
            (ver61_pkg / "Sources" / "Ver6Kit" / "A.swift").write_text("public func a() -> Int { 1 }\n", encoding="utf-8")
            (ver61_pkg / "Package.swift").write_text(
                '// swift-tools-version: 6.1\nimport PackageDescription\n'
                'let package = Package(name: "V61", products: [.library(name: "BaseProd", targets: ["BaseKit"])], '
                'targets: [.target(name: "BaseKit")])\n',
                encoding="utf-8",
            )
            (ver61_pkg / "Package@swift-6.swift").write_text(
                '// swift-tools-version: 6.0\nimport PackageDescription\n'
                'let package = Package(name: "V61", products: [.library(name: "Ver6Prod", targets: ["Ver6Kit"])], '
                'targets: [.target(name: "Ver6Kit"), .target(name: "InternalKit")])\n',
                encoding="utf-8",
            )
            (ver61_pkg / "Sources" / "InternalKit").mkdir(parents=True)
            (ver61_pkg / "Sources" / "InternalKit" / "I.swift").write_text("public func i() -> Int { 0 }\n", encoding="utf-8")
            det_61 = differential_adapters._parse_swiftpm_manifest_details(ver61_pkg, swift_version=(6, 1, 0))
            self.assertEqual([p for p, _ in det_61["library_products"]], ["Ver6Prod"])

            ep_chk = _pe.validate_and_salvage_probe_imports(
                "import XCTest\ninternal import InternalKit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(1, 1) } }\n",
                language="swift",
                original_root=ver61_pkg,
                plan={},
                entrypoint_info={"strict_boundary": True, "allowed_entrypoints": {"Ver6Kit"}, "disallowed_modules": {"InternalKit"}},
            )
            self.assertFalse(ep_chk["ok"])
            c_acc, _, r_acc = adapter.veto_and_salvage(
                "import XCTest\nprivate import Glibc\n@testable internal import Ver6Kit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(1, 1) } }\n",
                {"InternalKit"},
                twin_oracle_mode="off",
            )
            self.assertIsNone(c_acc)
            self.assertIn("forbidden_import:system_libc", r_acc)
            self.assertIn("forbidden_testable_import", r_acc)

            inc_xc_dir = b9 / "inc_xc"
            inc_xc_dir.mkdir()
            inc_xc_xml = inc_xc_dir / "cases.xml"
            inc_xc_xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="LT.T" name="testOne" time="0.001"/></testsuite></testsuites>\n',
                encoding="utf-8",
            )
            inc_xc_parsed = leaf_test_validity.parse_junit(
                str(inc_xc_xml),
                root=inc_xc_dir,
                runner="swift",
                console_output="Test Case 'T.testOne' passed (0.001 seconds)\nTest Case 'T.testTwo' passed (0.001 seconds)\n",
            )
            self.assertEqual(inc_xc_parsed["case_evidence"], "unavailable")

            aka_console = "➜ Test \"display\" (aka 'check()') skipped.\n✔ Test run with 1 test passed after 0.001 seconds.\n"
            self.assertEqual(verification._tests_ran({"stdout": aka_console, "stderr": ""}), 0)
            aka_dir = b9 / "aka_skip"
            aka_dir.mkdir()
            (aka_dir / "cases-swift-testing.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="PkgTests" name="check()" time="0.001"/></testsuite></testsuites>\n',
                encoding="utf-8",
            )
            aka_parsed = leaf_test_validity.parse_junit(
                str(aka_dir / "cases.xml"),
                root=aka_dir,
                runner="swift",
                console_output=aka_console,
            )
            self.assertEqual(aka_parsed["case_evidence"], "available")
            self.assertEqual(aka_parsed["case_status"]["PkgTests::check()"], "skipped")
            self.assertEqual(aka_parsed["cases"]["executed"], 0)

            trunc_calls = [0]
            def _trunc_runner(_root_p, _code):
                trunc_calls[0] += 1
                return {
                    "exit_code": 0,
                    "timed_out": False,
                    "output_truncated": trunc_calls[0] >= 2,
                    "total": 1,
                    "passed": 1,
                    "failed": 0,
                    "skipped": 0,
                    "passed_names": ["testA"],
                    "failed_names": [],
                    "skipped_names": [],
                    "error_types": [],
                }
            trunc_verdict = differential_testing.adjudicate_counterexample(
                ver61_pkg,
                ver61_pkg,
                {
                    "target_capability": "core",
                    "target_symbol": "Ver6Kit.a",
                    "category": "behavior_divergence",
                    "rationale": "r",
                    "test_code": "import XCTest\nimport Ver6Kit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(a(), 1) } }\n",
                },
                plan={"files": ["Sources/Ver6Kit/A.swift"], "capabilities": [{"id": "core", "files": ["Sources/Ver6Kit/A.swift"]}], "selection": {"kept": ["core"]}},
                policy={"differential_testing": {"enabled": True, "language": "swift", "reference_oracle": "off"}},
                scratch_dir=b9,
                adapter=adapter,
                repeats=1,
                runner_fn=_trunc_runner,
            )
            self.assertFalse(trunc_verdict["accepted"])
            self.assertEqual(trunc_verdict["status"], "candidate_output_truncated")

            # 12) Round-15 Swift checks:
            #     - qualified `Resource.copy("Fixtures")` inside `.testTarget(..., resources: [...])` preserves `QA/Smoke.swift` protection;
            #     - test display names containing `"Test run with 2 tests"` never inflate `_tests_ran` or invalidate 1-case XML reports;
            #     - non-ASCII library product names (`"Café"`) emit valid Swift string literals without JSON `\u00e9` escapes.
            res_qual_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "ResPkg", targets: [\n'
                '    .target(name: "Core", path: "Sources/Core"),\n'
                '    .testTarget(name: "QA", dependencies: ["Core"], path: "QA", resources: [Resource.copy("Fixtures")])\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("QA/Smoke.swift", res_qual_rules))

            spoof_console = (
                '✔ Test "Test run with 2 tests" passed after 0.001 seconds.\n'
                "✔ Test run with 1 test passed after 0.001 seconds.\n"
            )
            self.assertEqual(verification._tests_ran({"stdout": spoof_console, "stderr": ""}), 1)
            spoof_dir = b9 / "spoof_summary"
            spoof_dir.mkdir()
            (spoof_dir / "cases-swift-testing.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="PkgTests" name="checkSummaryText()" time="0.001"/></testsuite></testsuites>\n',
                encoding="utf-8",
            )
            spoof_parsed = leaf_test_validity.parse_junit(
                str(spoof_dir / "cases.xml"),
                root=spoof_dir,
                runner="swift",
                console_output=spoof_console,
            )
            self.assertEqual(spoof_parsed["case_evidence"], "available")
            self.assertEqual(spoof_parsed["cases"]["executed"], 1)

            cafe_pkg = b9 / "cafe_pkg"
            (cafe_pkg / "Sources" / "CafeKit").mkdir(parents=True)
            (cafe_pkg / "Sources" / "CafeKit" / "Cafe.swift").write_text("public func brew() -> Int { 1 }\n", encoding="utf-8")
            (cafe_pkg / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "CafePkg", products: [.library(name: "Café", targets: ["CafeKit"])], '
                'targets: [.target(name: "CafeKit")])\n',
                encoding="utf-8",
            )
            h_dir, h_mods = differential_adapters._prepare_swift_harness(cafe_pkg)
            self.assertIsNotNone(h_dir)
            self.assertEqual(h_mods, ["CafeKit"])
            h_manifest = (h_dir / "Package.swift").read_text(encoding="utf-8")
            self.assertIn('"Café"', h_manifest)
            self.assertNotIn("\\u00e9", h_manifest)

            # 13) Round-16 Swift checks:
            #     - `_walk_contained_swift_sources` never strips leading spaces after containment validation
            #       (preserving `" Lib"` discovery and refusing to escape to `/tmp` on `" /tmp"`);
            #     - sandbox `{"status": "timed_out"}` (without `"timed_out": True`) is classified as `timed_out=True`;
            #     - mixed non-verbose parallel XCTest `[1/1] Testing ...` + Swift Testing skip detects regression.
            lead_ws_pkg = b9 / "lead_ws_pkg"
            (lead_ws_pkg / " Lib").mkdir(parents=True)
            (lead_ws_pkg / " Lib" / "Core.swift").write_text("public func runCore() -> Int { 1 }\n", encoding="utf-8")
            (lead_ws_pkg / " " / "tmp").mkdir(parents=True)
            (lead_ws_pkg / " " / "tmp" / "InRepo.swift").write_text("public func inside() -> Int { 2 }\n", encoding="utf-8")
            self.assertEqual(
                set(differential_adapters._walk_contained_swift_sources(lead_ws_pkg, " Lib")),
                {" Lib/Core.swift"},
            )
            self.assertEqual(
                set(differential_adapters._walk_contained_swift_sources(lead_ws_pkg, " /tmp")),
                {" /tmp/InRepo.swift"},
            )

            with unittest.mock.patch.object(
                differential_adapters,
                "_resolve_authorized_swift_with_allowlist",
                return_value=("/usr/bin/swift", {}, None),
            ), unittest.mock.patch.object(
                differential_adapters,
                "_get_or_probe_swift_version",
                return_value=(6, 0, 3),
            ), unittest.mock.patch.object(
                differential_adapters,
                "_run_in_diff_sandbox",
                return_value={"status": "timed_out", "exit_code": None, "stdout": "", "stderr": ""},
            ):
                sw_to_res = adapter.run_counterexample(
                    cafe_pkg,
                    "import XCTest\nimport CafeKit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(brew(), 1) } }\n",
                    plan={},
                    policy={},
                    scratch_dir=b9,
                    ref_mode="off",
                )
                sw_batch_to, _ = adapter.run_batch(
                    cafe_pkg,
                    [("ce1", "import XCTest\nimport CafeKit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(brew(), 1) } }\n")],
                    plan={},
                    policy={},
                    scratch_dir=b9,
                )
            self.assertTrue(sw_to_res["timed_out"])
            self.assertEqual(sw_to_res["error_types"], ["Timeout"])
            self.assertTrue(sw_batch_to)

            mix_par_dir = b9 / "mix_par_xc_st"
            mix_par_dir.mkdir()
            (mix_par_dir / "cases.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="LT.T" name="testXC" time="0.001"/></testsuite></testsuites>\n',
                encoding="utf-8",
            )
            (mix_par_dir / "cases-swift-testing.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuites><testsuite name="TestResults" tests="1" failures="0" errors="0">'
                '<testcase classname="PkgTests" name="alpha()" time="0.001"/></testsuite></testsuites>\n',
                encoding="utf-8",
            )
            mix_out_orig = "[1/1] Testing LT.T/testXC\n✔ Test alpha() passed after 0.001 seconds.\n✔ Test run with 1 test passed after 0.001 seconds.\n"
            mix_out_cand = '[1/1] Testing LT.T/testXC\n✘ Test alpha() skipped: "disabled"\n✔ Test run with 1 test passed after 0.001 seconds.\n'
            mix_p_orig = leaf_test_validity.parse_junit(str(mix_par_dir / "cases.xml"), root=mix_par_dir, runner="swift", console_output=mix_out_orig)
            mix_p_cand = leaf_test_validity.parse_junit(str(mix_par_dir / "cases.xml"), root=mix_par_dir, runner="swift", console_output=mix_out_cand)
            self.assertEqual(verification._tests_ran({"stdout": mix_out_orig, "stderr": ""}), 1)
            self.assertEqual(verification._tests_ran({"stdout": mix_out_cand, "stderr": ""}), 0)
            cmp_mix, _ = verification.compare_result(
                {"name": "sw", "compare": "exit"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": mix_out_orig, "stderr": "", **mix_p_orig},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": mix_out_cand, "stderr": "", **mix_p_cand},
            )
            self.assertEqual(cmp_mix, "regressed")

            # 14) Round-17 Swift checks:
            #     - mixed parallel XCTest (`[1/2]`, `[2/2]`) + Swift Testing companion marks `case_evidence="unavailable"`
            #       and detects regression when candidate loses one of the two XCTest cases (`[1/1]`);
            #     - candidate `no_template=True` returns `status="no_pytest_template"` (never accepted into ratchet);
            #     - multiline string literal containing `let dir = "Examples"` never overwrites `let dir = "Quality"`;
            #     - standard SwiftPM capability exclusion (`Sources/Kept/File.swift` kept, `Sources/Removed/File.swift` removed)
            #       excludes `Removed` and vetoes `import Removed`.
            self.assertEqual(mix_p_orig["case_evidence"], "unavailable")
            mix2_orig = (
                "[1/2] Testing LT.T/testXC1\n[2/2] Testing LT.T/testXC2\n"
                "✔ Test alpha() passed after 0.001 seconds.\n✔ Test run with 1 test passed after 0.001 seconds.\n"
            )
            mix2_cand_lost_xc = (
                "[1/1] Testing LT.T/testXC1\n"
                "✔ Test alpha() passed after 0.001 seconds.\n✔ Test run with 1 test passed after 0.001 seconds.\n"
            )
            mix2_p_orig = leaf_test_validity.parse_junit(str(mix_par_dir / "cases.xml"), root=mix_par_dir, runner="swift", console_output=mix2_orig)
            mix2_p_cand = leaf_test_validity.parse_junit(str(mix_par_dir / "cases.xml"), root=mix_par_dir, runner="swift", console_output=mix2_cand_lost_xc)
            self.assertEqual(mix2_p_orig["case_evidence"], "unavailable")
            self.assertEqual(mix2_p_cand["case_evidence"], "unavailable")
            cmp_mix2, rsn_mix2 = verification.compare_result(
                {"name": "sw", "compare": "exit"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": mix2_orig, "stderr": "", **mix2_p_orig},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": mix2_cand_lost_xc, "stderr": "", **mix2_p_cand},
            )
            self.assertEqual((cmp_mix2, rsn_mix2), ("regressed", "baseline_cases_not_executed"))

            nt_calls = [0]
            def _cand_no_tmpl_runner(_root_p, _code):
                nt_calls[0] += 1
                if nt_calls[0] == 1:
                    return {
                        "exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0,
                        "passed_names": ["testA"], "failed_names": [], "skipped_names": [], "error_types": [],
                    }
                return {
                    "no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0,
                    "failed": 0, "skipped": 0, "error_types": [],
                }
            nt_verdict = differential_testing.adjudicate_counterexample(
                ver61_pkg,
                ver61_pkg,
                {
                    "target_capability": "core",
                    "target_symbol": "Ver6Kit.a",
                    "category": "behavior_divergence",
                    "rationale": "r",
                    "test_code": "import XCTest\nimport Ver6Kit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(a(), 1) } }\n",
                },
                plan={"files": ["Sources/Ver6Kit/A.swift"], "capabilities": [{"id": "core", "files": ["Sources/Ver6Kit/A.swift"]}], "selection": {"kept": ["core"]}},
                policy={"differential_testing": {"enabled": True, "language": "swift", "reference_oracle": "off"}},
                scratch_dir=b9,
                adapter=adapter,
                repeats=1,
                runner_fn=_cand_no_tmpl_runner,
            )
            self.assertFalse(nt_verdict["accepted"])
            self.assertEqual(nt_verdict["status"], "no_pytest_template")

            ml_lit_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let dir = "Quality"\n'
                'let note = """\n'
                'let dir = "Examples"\n'
                '"""\n'
                'let package = Package(name: "LitPkg", targets: [\n'
                '    .target(name: "Core", path: "Sources/Core"),\n'
                '    .testTarget(name: "QA", dependencies: ["Core"], path: dir)\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("Quality/Smoke.swift", ml_lit_rules))
            self.assertFalse(repository.swift_test_target_file("Examples/Smoke.swift", ml_lit_rules))

            sw_excl_plan = {
                "capabilities": [
                    {"id": "kept_cap", "files": ["Sources/Kept/File.swift"]},
                    {"id": "removed_cap", "files": ["Sources/Removed/File.swift"]},
                ],
                "selection": {"kept": ["kept_cap"], "removed": ["removed_cap"]},
            }
            sw_excl = differential_testing._excluded_module_prefixes(sw_excl_plan)
            self.assertIn("Removed", sw_excl)
            c_rem, _, r_rem = adapter.veto_and_salvage(
                "import XCTest\nimport Kept\nimport Removed\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(1, 1) } }\n",
                sw_excl,
                twin_oracle_mode="off",
            )
            self.assertIsNone(c_rem)
            self.assertTrue(any(r.startswith("excluded_capability_import:") for r in r_rem))

            # 15) Round-18 Swift checks:
            #     - parallel XCTest passing A + skipping B on baseline vs skipping A + passing B on candidate regresses;
            #     - unrelated exit-only check printing `[1/1] Testing /tmp/original` vs `[1/1] Testing /tmp/candidate` passes;
            #     - `let file = "Smoke.swift"` in `.testTarget(..., sources: [file])` protects `Quality/Smoke.swift`;
            #     - `let name = "Core"` in `.library(name: name, targets: [name])` resolves library product & prepares harness.
            swap_orig = "[1/2] Testing LT.T/testA\n[2/2] Testing LT.T/testB\nTest Case 'LT.T.testB' skipped (0.001 seconds)\n"
            swap_cand = "[1/2] Testing LT.T/testA\n[2/2] Testing LT.T/testB\nTest Case 'LT.T.testA' skipped (0.001 seconds)\n"
            cmp_swap_par, rsn_swap_par = verification.compare_result(
                {"name": "sw", "argv": ["swift", "test", "--parallel"], "compare": "exit"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": swap_orig, "stderr": "", "case_evidence": "unavailable"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": swap_cand, "stderr": "", "case_evidence": "unavailable"},
            )
            self.assertEqual((cmp_swap_par, rsn_swap_par), ("regressed", "baseline_cases_not_executed"))

            cmp_non_sw, rsn_non_sw = verification.compare_result(
                {"name": "custom", "argv": ["python3", "check.py"], "compare": "exit"},
                {"name": "custom", "status": "passed", "exit_code": 0, "stdout": "[1/1] Testing /tmp/original\n", "stderr": ""},
                {"name": "custom", "status": "passed", "exit_code": 0, "stdout": "[1/1] Testing /tmp/candidate\n", "stderr": ""},
            )
            self.assertEqual((cmp_non_sw, rsn_non_sw), ("passed", None))

            const_src_rules = repository._parse_swiftpm_test_targets(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let file = "Smoke.swift"\n'
                'let package = Package(name: "ConstSrc", targets: [\n'
                '    .target(name: "Core", path: "Sources/Core"),\n'
                '    .testTarget(name: "QA", dependencies: ["Core"], path: "Quality", sources: [file])\n'
                '])\n',
                "",
            )
            self.assertTrue(repository.swift_test_target_file("Quality/Smoke.swift", const_src_rules))

            const_prod_pkg = b9 / "const_prod_pkg"
            (const_prod_pkg / "Sources" / "Core").mkdir(parents=True)
            (const_prod_pkg / "Sources" / "Core" / "Core.swift").write_text("public func ok() -> Int { 1 }\n", encoding="utf-8")
            (const_prod_pkg / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let name = "Core"\n'
                'let package = Package(name: "ConstProd", products: [.library(name: name, targets: [name])], '
                'targets: [.target(name: name)])\n',
                encoding="utf-8",
            )
            cp_h_dir, cp_mods = differential_adapters._prepare_swift_harness(const_prod_pkg)
            self.assertIsNotNone(cp_h_dir)
            self.assertEqual(cp_mods, ["Core"])

            # 16) Round-19 Swift checks:
            #     - implicit `.target(name: "Core")` + `.testTarget(name: "Checks")` under `src/Core` and `src/Checks`
            #       protects `src/Checks/Smoke.swift` and scans `src/Core/Lib.swift`;
            #     - identical parallel XCTest runs with `ModA.T/testA` + `ModB.T/testA` + 1 unqualified `T.testA` skip pass;
            #     - non-Swift checks printing `Test Case 'demo' passed` vs `skipped` in `_run_check` do NOT persist Swift `tests_ran`.
            src_layout_pkg = b9 / "src_layout_pkg"
            (src_layout_pkg / "src" / "Core").mkdir(parents=True)
            (src_layout_pkg / "src" / "Core" / "Lib.swift").write_text("public func compute() -> Int { 7 }\n", encoding="utf-8")
            (src_layout_pkg / "src" / "Checks").mkdir(parents=True)
            (src_layout_pkg / "src" / "Checks" / "Smoke.swift").write_text("func testIt() {}\n", encoding="utf-8")
            (src_layout_pkg / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "SrcLayout", products: [.library(name: "Core", targets: ["Core"])], '
                'targets: [.target(name: "Core"), .testTarget(name: "Checks", dependencies: ["Core"])])\n',
                encoding="utf-8",
            )
            src_test_rules = repository.swiftpm_test_target_paths(src_layout_pkg, ["Package.swift"])
            self.assertTrue(repository.swift_test_target_file("src/Checks/Smoke.swift", src_test_rules))
            self.assertFalse(repository.swift_test_target_file("src/Core/Lib.swift", src_test_rules))
            src_layout_cand = b9 / "src_layout_cand"
            (src_layout_cand / "src" / "Core").mkdir(parents=True)
            (src_layout_cand / "src" / "Core" / "Lib.swift").write_text("func compute() -> Int { 7 }\n", encoding="utf-8")
            (src_layout_cand / "Package.swift").write_text((src_layout_pkg / "Package.swift").read_text(encoding="utf-8"), encoding="utf-8")
            src_diff = adapter.scan_surface_diff(
                src_layout_pkg,
                src_layout_cand,
                {"capabilities": [{"id": "core", "files": ["src/Core/Lib.swift"]}], "selection": {"kept": ["core"]}},
            )
            self.assertIn("Core.compute()", {it["qualified"] for it in src_diff["missing_public_symbols"]})

            ident_ambig_out = "[1/2] Testing ModA.T/testA\n[2/2] Testing ModB.T/testA\nTest Case 'T.testA' skipped (0.001 seconds)\n"
            cmp_ident_ambig, rsn_ident_ambig = verification.compare_result(
                {"name": "sw", "argv": ["swift", "test", "--parallel"], "compare": "exit"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": ident_ambig_out, "stderr": "", "case_evidence": "unavailable"},
                {"name": "sw", "status": "passed", "exit_code": 0, "stdout": ident_ambig_out, "stderr": "", "case_evidence": "unavailable"},
            )
            self.assertEqual((cmp_ident_ambig, rsn_ident_ambig), ("passed", None))

            non_sw_chk = verification._checks([
                {"name": "echo-chk", "argv": [sys.executable, "-c", "print(\"Test Case 'demo' passed\")"], "compare": "exit"}
            ])[0]
            non_sw_res = verification._run_check(b9, non_sw_chk)
            self.assertNotIn("tests_ran", non_sw_res)

            # 17) Round-20 Swift checks:
            #     - parallel XCTest progress lines with Unicode identifiers (`testCafé`) detect dropped test cases;
            #     - exported baseline fingerprints (`verification_bundle._result_fingerprints`, stripping `stdout`/`stderr`)
            #       preserve portable parallel XCTest evidence and detect two-test -> one-test regression;
            #     - CRLF (`\r\n`) `Package.swift` top-level `let` string constants protect custom `.testTarget` paths.
            from nanolize import verification_bundle

            par_uni_orig_out = "[1/2] Testing LT.T/testA\n[2/2] Testing LT.T/testCafé\n"
            par_uni_cand_out = "[1/1] Testing LT.T/testA\n"
            sw_par_chk = {"name": "sw-par", "argv": ["swift", "test", "--parallel"], "compare": "exit"}
            with unittest.mock.patch.object(
                verification,
                "_run_check_once",
                return_value={
                    "name": "sw-par",
                    "status": "passed",
                    "exit_code": 0,
                    "stdout": par_uni_orig_out,
                    "stderr": "",
                    "stdout_sha256": "0" * 64,
                    "stderr_sha256": "0" * 64,
                    "case_evidence": "unavailable",
                    "duration_seconds": 0.1,
                },
            ):
                orig_par_res = verification._run_check(b9, verification._checks([sw_par_chk])[0])
            self.assertIn("swift_parallel_xctest", orig_par_res)
            self.assertEqual(orig_par_res["swift_parallel_xctest"]["count"], 2)
            exported_fp = verification_bundle._result_fingerprints([orig_par_res])[0]
            self.assertNotIn("stdout", exported_fp)
            self.assertNotIn("stderr", exported_fp)
            self.assertEqual(list(verification_bundle._unportable(exported_fp, b9, "results[0]")), [])
            cand_par_res = {
                "name": "sw-par",
                "status": "passed",
                "exit_code": 0,
                "stdout": par_uni_cand_out,
                "stderr": "",
                "case_evidence": "unavailable",
            }
            self.assertEqual(
                verification.compare_result(sw_par_chk, orig_par_res, cand_par_res),
                ("regressed", "baseline_cases_not_executed"),
            )
            self.assertEqual(
                verification.compare_result(sw_par_chk, exported_fp, cand_par_res),
                ("regressed", "baseline_cases_not_executed"),
            )

            crlf_pkg = b9 / "crlf_pkg"
            (crlf_pkg / "Sources" / "Core").mkdir(parents=True)
            (crlf_pkg / "Sources" / "Core" / "Lib.swift").write_text("public func ok() -> Int { 1 }\r\n", encoding="utf-8")
            (crlf_pkg / "Quality").mkdir(parents=True)
            (crlf_pkg / "Quality" / "Smoke.swift").write_text("func testSmoke() {}\r\n", encoding="utf-8")
            (crlf_pkg / "Package.swift").write_bytes(
                (
                    "// swift-tools-version: 5.9\r\n"
                    "import PackageDescription\r\n"
                    'let checks = "Quality"\r\n'
                    'let package = Package(name: "CRLFPkg", targets: [\r\n'
                    '    .target(name: "Core", path: "Sources/Core"),\r\n'
                    '    .testTarget(name: "QA", dependencies: ["Core"], path: checks)\r\n'
                    "])\r\n"
                ).encode("utf-8")
            )
            crlf_rules = repository.swiftpm_test_target_paths(crlf_pkg, ["Package.swift"])
            self.assertTrue(repository.swift_test_target_file("Quality/Smoke.swift", crlf_rules))
            crlf_snap = repository.collect_snapshot(crlf_pkg)
            self.assertEqual(crlf_snap["files"]["Quality/Smoke.swift"]["kind"], "test")
            self.assertEqual(crlf_snap["files"]["Sources/Core/Lib.swift"]["kind"], "source")

            # 18) Round-21 Swift checks:
            #     - `.testTarget(..., path: "Shared", sources: ["../Other.swift"])` does NOT broaden test protection
            #       to all files under `Shared/`;
            #     - losing Swift Testing coverage (`1 -> 0`) while a parallel XCTest transitions from unconfirmed
            #       progress (`tests_ran=1`) to confirmed XCTest pass (`tests_ran=1`) is caught both locally and
            #       against exported bundle fingerprints.
            bad_src_pkg = b9 / "bad_src_pkg"
            (bad_src_pkg / "Shared").mkdir(parents=True)
            (bad_src_pkg / "Shared" / "Core.swift").write_text("public func run() -> Int { 1 }\n", encoding="utf-8")
            (bad_src_pkg / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "BadSrcPkg", targets: [\n'
                '    .target(name: "Core", path: "Shared"),\n'
                '    .testTarget(name: "Checks", dependencies: ["Core"], path: "Shared", sources: ["../Other.swift"])\n'
                '])\n',
                encoding="utf-8",
            )
            bad_src_rules = repository.swiftpm_test_target_paths(bad_src_pkg, ["Package.swift"])
            self.assertFalse(repository.swift_test_target_file("Shared/Core.swift", bad_src_rules))
            bad_src_snap = repository.collect_snapshot(bad_src_pkg)
            self.assertEqual(bad_src_snap["files"]["Shared/Core.swift"]["kind"], "source")

            r21_base_out = "[1/1] Testing M.T/testA\n✔ Test run with 1 test passed after 0.001 seconds.\n"
            r21_cand_out = "[1/1] Testing M.T/testA\nTest Case 'M.T.testA' passed (0.001 seconds)\n"
            with unittest.mock.patch.object(
                verification,
                "_run_check_once",
                return_value={
                    "name": "sw-par",
                    "status": "passed",
                    "exit_code": 0,
                    "stdout": r21_base_out,
                    "stderr": "",
                    "stdout_sha256": "1" * 64,
                    "stderr_sha256": "0" * 64,
                    "case_evidence": "unavailable",
                    "duration_seconds": 0.1,
                },
            ):
                r21_orig_res = verification._run_check(b9, verification._checks([sw_par_chk])[0])
            with unittest.mock.patch.object(
                verification,
                "_run_check_once",
                return_value={
                    "name": "sw-par",
                    "status": "passed",
                    "exit_code": 0,
                    "stdout": r21_cand_out,
                    "stderr": "",
                    "stdout_sha256": "2" * 64,
                    "stderr_sha256": "0" * 64,
                    "case_evidence": "unavailable",
                    "duration_seconds": 0.1,
                },
            ):
                r21_cand_res = verification._run_check(b9, verification._checks([sw_par_chk])[0])
            self.assertEqual(r21_orig_res.get("tests_ran"), 1)
            self.assertEqual(r21_cand_res.get("tests_ran"), 1)
            r21_exported_fp = verification_bundle._result_fingerprints([r21_orig_res])[0]
            self.assertEqual(
                verification.compare_result(sw_par_chk, r21_orig_res, r21_cand_res),
                ("regressed", "baseline_cases_not_executed"),
            )
            self.assertEqual(
                verification.compare_result(sw_par_chk, r21_exported_fp, r21_cand_res),
                ("regressed", "baseline_cases_not_executed"),
            )

            # 19) Round-22 Swift checks:
            #     - scoped `collect_snapshot(root, "Quality")` and `collect_snapshot(root, "Quality/Smoke.swift")`
            #       preserve `.testTarget` protection declared in an ancestor `Package.swift`;
            #     - parallel XCTest baseline (`[1/1] Testing PTests.Suite/testA`) compared against a candidate
            #       with confirmed XCTest pass + JUnit `PTests.Suite::testA = passed` (without progress line) passes.
            scoped_dir_snap = repository.collect_snapshot(crlf_pkg, "Quality")
            scoped_file_snap = repository.collect_snapshot(crlf_pkg, "Quality/Smoke.swift")
            self.assertTrue(scoped_dir_snap["complete"])
            self.assertTrue(scoped_file_snap["complete"])
            self.assertEqual(scoped_dir_snap["files"]["Quality/Smoke.swift"]["kind"], "test")
            self.assertEqual(scoped_file_snap["files"]["Quality/Smoke.swift"]["kind"], "test")

            with unittest.mock.patch.object(
                verification,
                "_run_check_once",
                return_value={
                    "name": "sw-par",
                    "status": "passed",
                    "exit_code": 0,
                    "stdout": "[1/1] Testing PTests.Suite/testA\n",
                    "stderr": "",
                    "stdout_sha256": "3" * 64,
                    "stderr_sha256": "0" * 64,
                    "case_evidence": "unavailable",
                    "duration_seconds": 0.1,
                },
            ):
                r22_par_base = verification._run_check(b9, verification._checks([sw_par_chk])[0])
            r22_par_fp = verification_bundle._result_fingerprints([r22_par_base])[0]
            r22_confirmed_cand = {
                "name": "sw-par",
                "status": "passed",
                "exit_code": 0,
                "stdout": "Test Case 'PTests.Suite.testA' passed (0.001 seconds)\n",
                "stderr": "",
                "case_evidence": "available",
                "cases": {"passed": 1, "failed": 0, "errors": 0, "skipped": 0, "executed": 1},
                "case_status": {"PTests.Suite::testA": "passed"},
            }
            self.assertEqual(verification.compare_result(sw_par_chk, r22_par_base, r22_confirmed_cand), ("passed", None))
            self.assertEqual(verification.compare_result(sw_par_chk, r22_par_fp, r22_confirmed_cand), ("passed", None))

            # 20) Round-23 Swift checks:
            #     - replacing `[1/1] Testing A.T/testX` with `[1/1] Testing B.T/testX` while both print
            #       unqualified `Test Case 'T.testX' passed` is caught as `regressed` (no unattributed pass left);
            #     - SwiftPM 5.9 (`< 6.0`, or CLI rejecting `--no-parallel`/`--disable-swift-testing`) omits
            #       Swift 6-only flags and executes XCTest probes cleanly.
            r23_mod_a_out = "[1/1] Testing A.T/testX\nTest Case 'T.testX' passed (0.001 seconds)\n"
            r23_mod_b_out = "[1/1] Testing B.T/testX\nTest Case 'T.testX' passed (0.001 seconds)\n"
            r23_a_res = {
                "name": "sw-par",
                "status": "passed",
                "exit_code": 0,
                "stdout": r23_mod_a_out,
                "stderr": "",
                "case_evidence": "unavailable",
            }
            r23_b_res = {
                "name": "sw-par",
                "status": "passed",
                "exit_code": 0,
                "stdout": r23_mod_b_out,
                "stderr": "",
                "case_evidence": "unavailable",
            }
            self.assertEqual(
                verification.compare_result(sw_par_chk, r23_a_res, r23_b_res),
                ("regressed", "baseline_cases_not_executed"),
            )

            seen_swift_argvs: list[list[str]] = []

            def _fake_swift59_sandbox(_root, argv_list, **_kw):
                seen_swift_argvs.append(list(argv_list))
                if "--no-parallel" in argv_list or "--disable-swift-testing" in argv_list:
                    return {"exit_code": 64, "stdout": "", "stderr": "error: Unknown option '--no-parallel'\n"}
                return {
                    "exit_code": 0,
                    "stdout": "Test Case 'T.testA' passed (0.001 seconds)\n",
                    "stderr": "",
                }

            differential_adapters._SWIFT_LEGACY_TEST_FLAGS_CACHE.pop("/fake/xcrun/swift59", None)
            with unittest.mock.patch.object(
                differential_adapters,
                "_resolve_authorized_swift_with_allowlist",
                return_value=("/fake/xcrun/swift59", {}, None),
            ), unittest.mock.patch.object(
                differential_adapters,
                "_get_or_probe_swift_version",
                return_value=None,
            ), unittest.mock.patch.object(
                differential_adapters,
                "_run_in_diff_sandbox",
                side_effect=_fake_swift59_sandbox,
            ):
                sw59_res = adapter.run_counterexample(
                    cafe_pkg,
                    "import XCTest\nimport CafeKit\nfinal class T: XCTestCase { func testA() { XCTAssertEqual(1, 1) } }\n",
                    plan={},
                    policy={},
                    scratch_dir=b9,
                    ref_mode="off",
                )
            differential_adapters._SWIFT_LEGACY_TEST_FLAGS_CACHE.pop("/fake/xcrun/swift59", None)
            self.assertEqual(sw59_res["exit_code"], 0)
            self.assertEqual(sw59_res["passed"], 1)
            self.assertEqual(len(seen_swift_argvs), 2)
            self.assertNotIn("--no-parallel", seen_swift_argvs[1])
            self.assertNotIn("--disable-swift-testing", seen_swift_argvs[1])

            # 21) Round-24 Swift check:
            #     tracked directory replaced by an external symlink never triggers `iterdir()` outside `root`
            #     during unscoped or scoped `collect_snapshot` / `swiftpm_test_target_paths`.
            import subprocess

            git_sym_repo = b9 / "git_sym_repo"
            outside_anc = b9 / "outside_anc"
            (outside_anc / "sub").mkdir(parents=True)
            (outside_anc / "sub" / "Package.swift").write_text("// outside\n", encoding="utf-8")
            (git_sym_repo / "ext" / "sub").mkdir(parents=True)
            (git_sym_repo / "ext" / "sub" / "Tracked.swift").write_text("public func x() {}\n", encoding="utf-8")
            (git_sym_repo / "Quality").mkdir(parents=True)
            (git_sym_repo / "Quality" / "Smoke.swift").write_text("func testS() {}\n", encoding="utf-8")
            (git_sym_repo / "Package.swift").write_text(
                '// swift-tools-version: 5.9\nimport PackageDescription\n'
                'let package = Package(name: "P", targets: [.testTarget(name: "QA", path: "Quality")])\n',
                encoding="utf-8",
            )
            for g_args in (
                ["init", "-q"],
                ["add", "--all"],
                ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "commit", "-qm", "init"],
            ):
                subprocess.run(["git", *g_args], cwd=git_sym_repo, check=True, capture_output=True)
            shutil.rmtree(git_sym_repo / "ext")
            os.symlink(str(outside_anc), git_sym_repo / "ext")

            iterdir_outside: list[str] = []
            orig_iterdir = Path.iterdir
            repo_real_s = str(git_sym_repo.resolve())

            def _guarded_iterdir(self_p: Path):
                res_s = str(self_p.resolve())
                if not (res_s == repo_real_s or res_s.startswith(repo_real_s + os.sep)):
                    iterdir_outside.append(res_s)
                return orig_iterdir(self_p)

            with unittest.mock.patch.object(Path, "iterdir", _guarded_iterdir):
                sc_q = repository.collect_snapshot(git_sym_repo, "Quality")
                sc_all = repository.collect_snapshot(git_sym_repo)
            self.assertEqual(iterdir_outside, [])
            self.assertEqual(sc_q["files"]["Quality/Smoke.swift"]["kind"], "test")
            self.assertEqual(sc_all["files"]["Quality/Smoke.swift"]["kind"], "test")


if __name__ == "__main__":
    unittest.main()
