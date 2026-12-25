# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit and live SwiftPM toolchain tests for Swift verification and differential testing."""

from __future__ import annotations

import os
import shutil
import subprocess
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
    env_sw = os.environ.get("NANOLIZE_TEST_SWIFT") or shutil.which("swift")
    if env_sw and os.path.isfile(env_sw) and os.access(env_sw, os.X_OK):
        return env_sw
    return None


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
            res = leaf_test_validity.parse_junit(str(primary), root=base)
            self.assertEqual(res["case_evidence"], "available")
            self.assertEqual(res["cases"], {"passed": 3, "failed": 1, "errors": 0, "skipped": 0, "executed": 4})
            self.assertEqual(res["case_status"]["SuiteA::tens()"], "failed")
            self.assertEqual(res["case_status"]["PkgTests.MathTests::testOne"], "passed")

            # Pure Swift Testing package where SwiftPM only emits cases-swift-testing.xml:
            primary.unlink()
            only_st = leaf_test_validity.parse_junit(str(primary), root=base)
            self.assertEqual(only_st["case_evidence"], "available")
            self.assertEqual(only_st["cases"], {"passed": 1, "failed": 1, "errors": 0, "skipped": 0, "executed": 2})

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


@unittest.skipIf(SWIFT_BIN is None, "Swift toolchain not available on this host")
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
            pj = leaf_test_validity.parse_junit(str(root / "empty.xml"), root=root)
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
            self.assertEqual(gv["status"], "candidate_failed")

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


if __name__ == "__main__":
    unittest.main()
