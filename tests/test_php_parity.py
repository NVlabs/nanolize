# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native PHP feature-parity tests covering:
- static PHP symbol/import analysis (php_modules, check_scope, static_imports, capabilities, scope_check),
- carried-file join checks (carried_joins),
- static delivery comparison (delivery_lacks),
- PHP author selfcheck and author prompts (author_selfcheck, rewrite),
- native PHP function slowdown and PHPUnit benchmark generator (php_slowdown, php_bench, php_benchmarks,
  leaf_test_design, languages, repository),
- Composer/PHPUnit environment proposal metadata (test_environment).
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nanolize import (
    author_selfcheck,
    benchmark_generators,
    capability_verification,
    carried_joins,
    check_scope,
    delivery_lacks,
    design_static_php,
    ecosystems,
    failure_digest,
    languages,
    leaf_assignment,
    leaf_test_design,
    leaf_test_validity,
    performance,
    performance_claims,
    php_bench,
    php_benchmarks,
    php_knockout,
    php_modules,
    php_slowdown,
    repository,
    rewrite,
    scope_check,
    static_imports,
    test_environment,
    test_machinery,
)
from nanolize.capabilities import plan_capabilities
from nanolize.job_tools import joins as job_joins

IDENT = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "-c", "commit.gpgsign=false"]
HAS_PHP = shutil.which("php") is not None


class PhpParityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()

    def make_repo(self, name, files):
        root = self.base / name
        for rel, text in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        for args in (["init", "-q", "-b", "main"], ["add", "--all"], ["commit", "-qm", "Initial"]):
            subprocess.run(["git", *IDENT, *args], cwd=root, check=True, capture_output=True)
        return root

    def commit_all(self, root, message="Update"):
        for args in (["add", "--all"], ["commit", "-qm", message]):
            subprocess.run(["git", *IDENT, *args], cwd=root, check=True, capture_output=True)
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

    def test_php_modules_reads_namespaces_grouped_uses_and_declarations(self):
        src = """<?php
declare(strict_types=1);
namespace App\\Core;

use App\\Support\\{Logger, Formatter as Fmt, function helper_fn, const VERSION};
use App\\Util\\Clock;

interface RunnerInterface {
    public function run(): void;
}

final class Engine implements RunnerInterface {
    use SomeInternalTrait;

    public function __construct() {}
    public function run(): void {
        $x = 1;
        $closure = function () use ($x) { return $x; };
    }
    protected function secret(): void {}
    private function hidden(): void {}
}

enum Mode: string {
    case Fast = 'fast';
    public function label(): string { return $this->value; }
}

function boot_engine(): void {}
"""
        rec = php_modules.read(src, "src/Engine.php")
        self.assertTrue(rec["complete"])
        self.assertFalse(rec["dynamic"])
        self.assertEqual(rec["namespace"], "App\\Core")
        imported = {(i["kind"], i["name"], i["as"]) for i in rec["imports"]}
        self.assertEqual(imported, {
            ("class", "App\\Support\\Logger", "Logger"),
            ("class", "App\\Support\\Formatter", "Fmt"),
            ("function", "App\\Support\\helper_fn", "helper_fn"),
            ("const", "App\\Support\\VERSION", "VERSION"),
            ("class", "App\\Util\\Clock", "Clock"),
        })
        decls = {d["qualified"]: (d["kind"], d["methods"]) for d in rec["declarations"]}
        self.assertEqual(decls, {
            "App\\Core\\RunnerInterface": ("interface", ["run"]),
            "App\\Core\\Engine": ("class", ["run"]),
            "App\\Core\\Mode": ("enum", ["label"]),
            "App\\Core\\boot_engine": ("function", []),
        })
        dyn = php_modules.read("<?php class_alias('A', 'B');\n", "src/Alias.php")
        self.assertTrue(dyn["dynamic"])

    def test_check_scope_and_static_imports_for_php(self):
        root = self.make_repo("php-scope", {
            "composer.json": json.dumps({"name": "acme/scope", "require": {"php": ">=8.2"}}) + "\n",
            "src/Calc.php": "<?php\nnamespace Acme;\nfinal class Calc { public static function add(int $a, int $b): int { return $a + $b; } }\n",
            "src/Extra.php": "<?php\nnamespace Acme;\nfinal class Extra { public static function mul(int $a, int $b): int { return $a * $b; } }\n",
            "tests/CalcTest.php": "<?php\nuse PHPUnit\\Framework\\TestCase;\nuse Acme\\Calc;\nfinal class CalcTest extends TestCase { public function testAdd(): void { $this->assertSame(3, Calc::add(1, 2)); } }\n",
            "tests/MixedTest.php": "<?php\nuse PHPUnit\\Framework\\TestCase;\nuse Acme\\Calc;\nuse Acme\\Extra;\nfinal class MixedTest extends TestCase { public function testBoth(): void { $this->assertSame(6, Extra::mul(Calc::add(1, 2), 2)); } }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-scope",
            "goal": "Compact Calc",
            "capabilities": [
                {"id": "calc", "label": "Calc", "description": "Adds", "required": True, "paths": ["src/Calc.php"]},
                {"id": "extra", "label": "Extra", "description": "Multiplies", "required": False, "paths": ["src/Extra.php"]},
            ],
            "checks": [
                {"name": "calc-unit", "argv": ["phpunit", "tests/CalcTest.php"], "capabilities": ["calc"]},
                {"name": "mixed-unit", "argv": ["phpunit", "tests/MixedTest.php"], "capabilities": ["calc"]},
            ],
        }, excluded=["extra"])

        evidence = check_scope.inspect_check_scope(root, plan, include_project_closure=False)
        by_name = {item["name"]: item for item in evidence["checks"]}
        self.assertEqual(by_name["calc-unit"]["status"], "inspected")
        calc_imports = [i for i in by_name["calc-unit"]["imports"] if i["paths"]]
        self.assertEqual(len(calc_imports), 1)
        self.assertEqual(calc_imports[0]["module"], "Acme\\Calc")
        self.assertEqual(calc_imports[0]["capabilities"], ["calc"])
        # mixed-unit imports retired Acme\Extra not listed in check capabilities -> flagged!
        self.assertTrue(any(iss["code"] == "check_scope_mapping_incomplete" and iss["check"] == "mixed-unit"
                            for iss in evidence["issues"]))

        # static_imports.required_imports + missing_imports
        req = static_imports.required_imports(evidence, retained={"calc-unit"})
        self.assertEqual(req, [{"module": "Acme\\Calc", "names": []}])
        miss_ok, _ = static_imports.missing_imports(evidence, root)
        self.assertEqual(miss_ok, [])

        cand = self.base / "php-cand"
        cand.mkdir()
        (cand / "src").mkdir()
        (cand / "src/Other.php").write_text("<?php\nnamespace Acme;\nfinal class Other {}\n", encoding="utf-8")
        miss_bad, _ = static_imports.missing_imports(evidence, cand)
        missing_mods = {item["module"] for item in miss_bad}
        self.assertIn("Acme\\Calc", missing_mods)

    def test_author_selfcheck_and_rewrite_php_prompts(self):
        root = self.make_repo("php-author", {
            "composer.json": json.dumps({"name": "acme/auth"}) + "\n",
            "src/Calc.php": "<?php\nnamespace Acme;\nfinal class Calc { public static function add(int $a, int $b): int { return $a + $b; } }\n",
            "src/Kept.php": "<?php\nnamespace Acme;\nfinal class Kept {}\n",
            "tests/CalcTest.php": "<?php\nuse PHPUnit\\Framework\\TestCase;\nuse Acme\\Calc;\nuse Acme\\Kept;\nfinal class CalcTest extends TestCase { public function testAdd(): void { $this->assertSame(3, Calc::add(1, 2)); } }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-author",
            "goal": "Rewrite Calc",
            "carry": ["src/Kept.php"],
            "capabilities": [
                {"id": "calc", "label": "Calc", "description": "Adds", "required": True, "paths": ["src/Calc.php"]},
            ],
            "checks": [
                {"name": "calc-unit", "argv": ["phpunit", "tests/CalcTest.php"], "capabilities": ["calc"]},
            ],
        }, excluded=[])
        self.assertTrue(rewrite._php_selection(plan))
        prompt = rewrite.author_prompt(root, self.base / "plan.json", ecosystem=ecosystems.PHP)
        self.assertIn("php -l", prompt)
        self.assertIn("relative/source.php", prompt)
        notice = rewrite.verifier_notice(["composer.json", "phpunit.xml.dist"], php=True)
        self.assertIn("php_project", notice)

        evidence = check_scope.inspect_check_scope(root, plan, include_project_closure=False)
        ws = self.base / "author-ws"
        (ws / "src").mkdir(parents=True)
        (ws / "src/Calc.php").write_text("<?php\nnamespace Acme;\nfinal class Calc {}\n", encoding="utf-8")
        author_selfcheck.install(ws, evidence, plan)

        r_ok = subprocess.run([sys.executable, ".nanolize-rewrite/selfcheck.py"], cwd=ws, capture_output=True, text=True)
        out_ok = json.loads(r_ok.stdout)
        self.assertEqual(r_ok.returncode, 0, out_ok)
        self.assertNotIn("missing_symbols", out_ok)
        if HAS_PHP:
            self.assertEqual(out_ok["php_syntax"]["errors"], 0)

        # Remove Acme\Calc -> Acme\Kept is in kept-modules.json so only Acme\Calc is reported missing!
        (ws / "src/Calc.php").write_text("<?php\nnamespace Acme;\nfinal class Renamed {}\n", encoding="utf-8")
        r_miss = subprocess.run([sys.executable, ".nanolize-rewrite/selfcheck.py"], cwd=ws, capture_output=True, text=True)
        out_miss = json.loads(r_miss.stdout)
        self.assertEqual(r_miss.returncode, 1)
        self.assertEqual(out_miss.get("missing_symbols"), ["Acme\\Calc"])

        if HAS_PHP:
            (ws / "src/Calc.php").write_text("<?php function broken( { }\n", encoding="utf-8")
            r_syn = subprocess.run([sys.executable, ".nanolize-rewrite/selfcheck.py"], cwd=ws, capture_output=True, text=True)
            out_syn = json.loads(r_syn.stdout)
            self.assertEqual(r_syn.returncode, 1)
            self.assertEqual(out_syn["php_syntax"]["errors"], 1)

    def test_carried_joins_for_php(self):
        root = self.make_repo("php-joins", {
            "src/Core.php": "<?php\nnamespace Acme;\nfinal class Core { public static function id(): int { return 1; } }\n",
            "src/Kept.php": "<?php\nnamespace Acme;\nuse Acme\\Core;\nfinal class Kept { public function go(): int { return Core::id(); } }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-joins",
            "goal": "Rewrite Core, keep Kept",
            "carry": ["src/Kept.php"],
            "capabilities": [
                {"id": "core", "label": "Core", "description": "Core", "required": True, "paths": ["src/Core.php"]},
            ],
            "checks": [{"name": "ok", "argv": ["php", "-r", "exit(0);"], "capabilities": ["core"]}],
        }, excluded=[])
        self.assertTrue(carried_joins.reads(["src/Kept.php"]))
        self.assertEqual(carried_joins._other_files(["src/Kept.php"]), [])

        ok_res = carried_joins.check(plan, root, original=root)
        self.assertEqual(ok_res["status"], "passed")
        self.assertIn("php", ok_res["by_ecosystem"])
        self.assertEqual(ok_res["by_ecosystem"]["php"]["imports"], 1)

        bad_tree = self.base / "php-joins-bad"
        shutil.copytree(root, bad_tree)
        (bad_tree / "src/Core.php").write_text("<?php\nnamespace Acme;\nfinal class Renamed {}\n", encoding="utf-8")
        bad_res = carried_joins.check(plan, bad_tree, original=root)
        self.assertEqual(bad_res["status"], "failed")
        self.assertEqual(bad_res["missing"][0]["module"], "Acme\\Core")
        author_items = carried_joins.for_author(plan, bad_res)
        self.assertEqual(author_items[0]["module"], "Acme\\Core")
        self.assertEqual(author_items[0]["capabilities"], ["core"])

    def test_delivery_lacks_for_php(self):
        root = self.make_repo("php-lacks", {
            "src/Alpha.php": "<?php\nnamespace Acme;\nfinal class Alpha { public function keep(): int { return 1; } public function dropMe(): int { return 2; } }\n",
            "src/Beta.php": "<?php\nnamespace Acme;\nfinal class Beta { public function run(): int { return 3; } }\n",
        })
        orig_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-lacks",
            "goal": "Compact PHP",
            "capabilities": [
                {"id": "main", "label": "Main", "description": "Main", "required": True, "paths": ["src/Alpha.php", "src/Beta.php"]},
            ],
            "checks": [{"name": "ok", "argv": ["php", "-r", "exit(0);"], "capabilities": ["main"]}],
        }, excluded=[])

        same = delivery_lacks.compare(plan, root, orig_head)
        self.assertEqual(same["status"], "computed")
        self.assertEqual(same["counts"]["public_names_gone"], 0)
        self.assertEqual(same["compared"]["by_ecosystem"]["php"]["files"], 2)

        # Drop method Alpha::dropMe, move Beta into Alpha.php, remove Beta.php
        (root / "src/Alpha.php").write_text(
            "<?php\nnamespace Acme;\nfinal class Alpha { public function keep(): int { return 1; } }\n"
            "final class Beta { public function run(): int { return 3; } }\n", encoding="utf-8"
        )
        (root / "src/Beta.php").unlink()
        deliv_head = self.commit_all(root, "Delivered")
        diff = delivery_lacks.compare(plan, root, deliv_head)
        self.assertEqual(diff["status"], "computed")
        self.assertEqual(diff["files_gone"], ["src/Beta.php"])
        self.assertEqual(diff["module_paths_gone"][0]["moved_to"], {"src/Alpha.php": ["Acme\\Beta"]})
        self.assertEqual([r["name"] for r in diff["public_names_gone"]], ["Acme\\Alpha::dropMe"])
        summary = delivery_lacks.said(diff["counts"], diff["other_files_changed"], diff["compared"])
        self.assertIn("2 PHP files", summary)

    def test_scope_check_php_references_and_collects(self):
        self.assertEqual(scope_check._collects(["phpunit", "-c", "phpunit.xml.dist"]), "other")
        self.assertEqual(scope_check._collects(["vendor/bin/phpunit"]), "other")
        self.assertEqual(scope_check._collects(["php", "phpunit.phar"]), "other")
        self.assertEqual(scope_check._collects(["php", "-d", "memory_limit=1G", "vendor/bin/phpunit"]), "other")
        self.assertEqual(scope_check._collects(["composer", "test"]), "other")
        self.assertIsNone(scope_check._collects(["php", "-r", "echo 'phpunit';"]))
        self.assertIsNone(scope_check._collects(["php", "scripts/build.php"]))

        root = self.make_repo("php-scope-check", {
            "src/Kept.php": "<?php\nnamespace Acme;\nuse Acme\\Removed;\nfinal class Kept { public function go(): int { return Removed::val(); } }\n",
            "src/Removed.php": "<?php\nnamespace Acme;\nfinal class Removed { public static function val(): int { return 7; } }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-scope-check",
            "goal": "Check PHP scope",
            "capabilities": [
                {"id": "kept", "label": "Kept", "description": "Kept", "required": True, "paths": ["src/Kept.php"]},
                {"id": "removed", "label": "Removed", "description": "Removed", "required": False, "paths": ["src/Removed.php"]},
            ],
            "checks": [{"name": "ok", "argv": ["php", "-r", "exit(0);"], "capabilities": ["kept"]}],
        }, excluded=["removed"])
        self.assertEqual(plan["file_imports"], {"src/Kept.php": ["src/Removed.php"]})
        report = scope_check.check_scope(root, plan)
        self.assertTrue(any(item["source"] == "src/Kept.php" and item["target"] == "src/Removed.php"
                            for item in report["kept_uses_removed"]))

    def test_php_slowdown_preserves_lines_skips_generators_and_slows_real_php(self):
        src = """<?php
declare(strict_types=1);
namespace Demo {
    final class Work {
        public static function busy(int $n): int {
            $acc = 0;
            for ($i = 0; $i < $n; $i++) {
                $acc = ($acc * 31 + $i) & 0x7fffffff;
            }
            return $acc;
        }
        public static function gen(): \\Generator {
            yield 1;
            yield 2;
        }
        public static function emptyBody(): void {}
    }
}
"""
        rewritten, count, unslowed = php_slowdown.slow_text(src, "src/Work.php", factor=2.0)
        self.assertEqual(count, 1)
        self.assertEqual(len(src.splitlines()), len(rewritten.splitlines()))
        self.assertEqual([u["reason"] for u in unslowed], ["generator"])
        # Re-running on already-slowed text skips cleanly
        again, count2, unslowed2 = php_slowdown.slow_text(rewritten, "src/Work.php", factor=2.0)
        self.assertEqual(count2, 0)
        self.assertEqual(again, rewritten)
        self.assertEqual(unslowed2[0]["reason"], php_slowdown.SLOWED)

        if HAS_PHP:
            marked_text, m_count, _ = php_slowdown.slow_text(src, "src/Work.php", factor=0.0)
            self.assertEqual(m_count, 1)
            f_mark = self.base / "WorkMark.php"
            f_slow = self.base / "WorkSlow.php"
            f_mark.write_text(marked_text, encoding="utf-8")
            f_slow.write_text(rewritten, encoding="utf-8")
            for f in (f_mark, f_slow):
                lint = subprocess.run(["php", "-l", str(f)], capture_output=True, text=True)
                self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)
            driver = (
                "require $argv[1]; "
                "$t0 = hrtime(true); "
                "for ($k = 0; $k < 5; $k++) { \\Demo\\Work::busy(40000); } "
                "$dt = (hrtime(true) - $t0) / 1e9; "
                "echo json_encode(['dt' => $dt, 'files' => $GLOBALS['__nanolize_slowdown']['files']]);"
            )
            r1 = json.loads(subprocess.check_output(["php", "-r", driver, str(f_mark)], text=True))
            r2 = json.loads(subprocess.check_output(["php", "-r", driver, str(f_slow)], text=True))
            self.assertEqual(r1["files"]["src/Work.php"]["factor"], 0)
            self.assertEqual(r2["files"]["src/Work.php"]["factor"], 2)
            self.assertGreater(r2["dt"] / max(r1["dt"], 1e-9), 1.7)

    def test_php_bench_and_generator_row_and_targets(self):
        php_lang = languages.get(languages.PHP)
        self.assertEqual(php_lang.generators["benchmark"], "php")
        self.assertEqual(php_lang.designed_name("benchmark", "calc"), "bench_calc.timed.php")
        self.assertEqual(languages.designed("bench_calc.timed.php"), (languages.PHP, "benchmark"))
        self.assertEqual(repository.classify("src/nanolize_contracts/calc/bench_calc.timed.php"), "test")

        row = benchmark_generators.of(languages.PHP)
        self.assertEqual(row.name, benchmark_generators.PHP)
        self.assertEqual(row.file_name(languages.PHP), "bench_<name>.timed.php")

        good = """<?php
declare(strict_types=1);
function setup_add(): array { return [1, 2]; }
// Times addition on small integers
// claim: fast_add
function bench_add(array $data): void { $data[0] + $data[1]; }
"""
        fns = php_bench.functions(good, "bench_calc.timed.php")
        self.assertEqual(len(fns), 1)
        self.assertEqual(fns[0][0], "bench_add")
        self.assertIsNone(fns[0][2])
        self.assertEqual(php_bench.check_file("benchmark", good), [])

        parsed = row.benchmarks({"content": good, "path": "tests/nanolize_contracts/calc/bench_calc.timed.php"})
        self.assertEqual(parsed, [("bench_add", "Times addition on small integers", None, "fast_add")])

        bad = """<?php
function bench_missing_setup($data): void {}
function bench_gen(): Generator { yield 1; }
"""
        bad_reasons = php_bench.check_file("benchmark", bad)
        self.assertTrue(any("setup_" in r for r in bad_reasons))
        self.assertTrue(any("generator" in r for r in bad_reasons))

        # Gate rejects PHPUnit TestCase / imports inside a benchmark file
        root = self.make_repo("php-bench-gate", {"src/Calc.php": "<?php\nfunction add($a, $b) { return $a + $b; }\n"})
        bad_bench = "<?php\nuse PHPUnit\\Framework\\TestCase;\nfinal class BadTest extends TestCase { public function testX(): void {} }\n"
        reasons, _ = row.gate({"path": "tests/nanolize_contracts/calc/bench_bad.timed.php", "content": bad_bench, "language": "php"},
                              "calc", root, set())
        self.assertIn("test_in_benchmark_file", reasons)
        self.assertIn("uses_test_runner", reasons)

        # Borrowed check rejects test files requiring bench_*.timed.php
        self.assertIn("imports_benchmark_file",
                      php_benchmarks.borrowed("<?php require_once __DIR__ . '/bench_calc.timed.php';\n", "calcTest.php"))

        # Wrapper placement and cleanup
        template = {"argv": ["phpunit", "-c", "phpunit.xml.dist", "{test_file}"]}
        bench_path = "tests/nanolize_contracts/calc/bench_calc.timed.php"
        with php_bench.placed(root, bench_path, template) as wrapper:
            self.assertTrue(wrapper.endswith("Test.php"))
            self.assertTrue((root / wrapper).is_file())
            if HAS_PHP:
                lint = subprocess.run(["php", "-l", str(root / wrapper)], capture_output=True, text=True)
                self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)
        self.assertFalse((root / php_bench.runner_file(bench_path)).exists())

        # Designer, reviewer, and feedback sentences render cleanly
        d_prompt = row.designer(languages.PHP, 5, {"tolerance_percent": 10}, declared=False)
        self.assertIn("bench_<name>.timed.php", d_prompt)
        self.assertIn("$data", d_prompt)
        r_prompt = row.reviewer(languages.PHP)
        self.assertIn("bench_<name>", r_prompt)
        self.assertIn("PHP", row.sentence("no_exclusive_source")({}))

        # TrialMarks marks and restores byte-for-byte
        orig_bytes = (root / "src/Calc.php").read_bytes()
        t_marks = php_benchmarks.TrialMarks([root], {"language": "php", "slow": ["src/Calc.php"]})
        t_marks.on()
        self.assertIn("__nanolize_slowdown", (root / "src/Calc.php").read_text(encoding="utf-8"))
        t_marks.off()
        self.assertEqual((root / "src/Calc.php").read_bytes(), orig_bytes)

        # design_static_php.report accepts benchmark files when benchmark pattern is set
        bfile = root / bench_path
        bfile.parent.mkdir(parents=True, exist_ok=True)
        bfile.write_text(good, encoding="utf-8")
        ok_b, lines_b = design_static_php.report(str(bfile), "tests/nanolize_contracts/calc/",
                                                 r"[a-z0-9_]+Test\.php", str(root), "Test.php", php_bench.pattern())
        self.assertTrue(ok_b, lines_b)

        # performance_targets recognizes PHP leaves with PHPUnit check vs without
        plan_phpunit = plan_capabilities(root, manifest={
            "schema_version": 1, "name": "php-perf", "goal": "Perf",
            "capabilities": [{"id": "calc", "label": "Calc", "description": "Calc", "required": True, "paths": ["src/Calc.php"]}],
            "checks": [{"name": "unit", "argv": ["phpunit", "tests/CalcTest.php"], "capabilities": ["calc"]}],
        }, excluded=[])
        targets_ok, without_ok = leaf_test_design.performance_targets(plan_phpunit, {"test_template": template})
        self.assertEqual(targets_ok, ["calc"])
        self.assertEqual(without_ok, {})

        targets_no, without_no = leaf_test_design.performance_targets(plan_phpunit, {"test_template": {"argv": ["php", "{test_file}"]}})
        self.assertEqual(targets_no, [])
        self.assertEqual(without_no, {"calc": leaf_test_design.NO_PHP_TEST_RUNNER})

    def test_php_environment_proposal_metadata(self):
        root = self.make_repo("php-env", {
            "composer.json": json.dumps({
                "name": "acme/env-demo",
                "require": {"php": ">=8.3"},
                "require-dev": {"phpunit/phpunit": "^10.5"},
                "scripts": {"test": "vendor/bin/phpunit -c phpunit.xml.dist"},
            }) + "\n",
            "composer.lock": "{}\n",
            "phpunit.xml.dist": "<phpunit/>\n",
            "src/App.php": "<?php\nfunction ok(): int { return 1; }\n",
        })
        proposal = test_environment.propose_test_environment(root)
        self.assertEqual(len(proposal["other_ecosystems"]), 1)
        eco = proposal["other_ecosystems"][0]
        self.assertEqual(eco["name"], "php")
        self.assertEqual(eco["package_manager"], "composer")
        self.assertEqual(eco["lock_files"], ["composer.lock"])
        self.assertEqual(eco["php_version"], {"require": ">=8.3"})
        self.assertEqual(eco["phpunit_config"], "phpunit.xml.dist")
        self.assertTrue(eco["phpunit_detected"])
        self.assertEqual(eco["test_script"], "vendor/bin/phpunit -c phpunit.xml.dist")

    def test_php_benchmarks_units_and_knockout_sources_php_kwarg(self):
        root = self.make_repo("php-units", {
            "composer.json": json.dumps({"name": "acme/units"}) + "\n",
            "src/Calc.php": "<?php\nfunction double_val(int $n): int { return $n * 2; }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1, "name": "php-units", "goal": "Units",
            "capabilities": [{"id": "calc", "label": "Calc", "description": "Calc", "required": True, "paths": ["src/Calc.php"]}],
            "checks": [{"name": "unit", "argv": ["phpunit", "tests/CalcTest.php"], "capabilities": ["calc"]}],
        }, excluded=[])
        sources = leaf_test_validity.knockout_sources(plan, root, php=True)
        self.assertEqual(list(sources["calc"]), ["src/Calc.php"])
        unit = php_benchmarks.Php().units(root, plan, "calc", [])
        self.assertEqual(unit["language"], "php")
        self.assertEqual(unit["slow"], ["src/Calc.php"])

    def test_structure_places_dispatches_php_to_php_knockout_index_places(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            state_root = base / "state"
            db_path = base / "index.sqlite"
            con = sqlite3.connect(db_path)
            con.execute("CREATE TABLE files (path TEXT, errors TEXT)")
            con.execute("CREATE TABLE nodes (file_path TEXT, kind TEXT, start_line INTEGER, start_column INTEGER, qualified_name TEXT)")
            con.execute("INSERT INTO files VALUES ('src/Calc.php', NULL)")
            con.execute("INSERT INTO nodes VALUES ('src/Calc.php', 'method', 4, 4, 'Acme::Calc::add')")
            con.commit()
            con.close()
            plan = {
                "selection": {"kept": ["calc"]},
                "capabilities": [{"id": "calc", "files": ["src/Calc.php"]}],
                "inventory": {"src/Calc.php": {"sha256": "abc123"}},
                "understanding": {
                    "schema_version": 2,
                    "provider": "codegraph",
                    "graph_sha256": "a" * 64,
                    "ownership_sha256": "b" * 64,
                    "source": {"files": {"src/Calc.php": "abc123"}},
                },
            }
            from unittest.mock import patch
            with patch("nanolize.codegraph_tool.stored_index", return_value={"db_path": str(db_path)}):
                places = leaf_test_validity.structure_places(plan, [state_root])
            self.assertEqual(places, {"src/Calc.php": [(4, 4, "Acme::Calc::add")]})

    def test_mixed_words_handles_php_only_by_ecosystem_without_node(self):
        report = {
            "checked_files": 2,
            "imports": 3,
            "undecided": 0,
            "not_read": 0,
            "missing": [],
            "by_ecosystem": {
                "php": {"checked_files": 2, "imports": 3, "missing": 0, "undecided": 0, "incomplete": 1},
            },
        }
        sentence = job_joins._mixed_words(report, {"missing_total": 0, "repaired": 0})
        self.assertIn("2 kept PHP files", sentence)
        self.assertIn("1 kept PHP file was not read to the end", sentence)
        self.assertNotIn("TypeScript", sentence)

    def test_no_php_test_runner_reason_class_and_claim_ways(self):
        self.assertEqual(performance.reason_class("no_php_test_runner"), "cannot_measure")
        self.assertIn("no_php_test_runner", performance.NOT_MEASURED)
        self.assertIn("php", performance_claims._LANGUAGES)
        self.assertIn("no_php_test_runner", performance_claims._WHY)
        root = self.make_repo("php-claim-ways", {
            "composer.json": json.dumps({"name": "acme/claims"}) + "\n",
            "src/Calc.php": "<?php\nfunction compute(int $n): int { return $n * 2; }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1, "name": "php-claims", "goal": "Claims",
            "capabilities": [{"id": "calc", "label": "Calc", "description": "Calc", "required": True, "paths": ["src/Calc.php"]}],
            "checks": [{"name": "unit", "argv": ["php", "run.php"], "capabilities": ["calc"]}],
        }, excluded=[])
        claim = {
            "id": "claim-php-1",
            "capability": "calc",
            "device": "cpu",
            "statement": "Fast calculation",
            "source": {"file": "README.md", "line": 1, "quote": "Fast calculation"},
        }
        row, = performance_claims.ways(plan, {}, [claim])
        self.assertEqual((row["way"], row["reason"], row["reason_class"]), ("none", "no_php_test_runner", "cannot_measure"))
        self.assertIn("PHPUnit", row["said"])

    def test_php_edge_cases_halt_compiler_attributes_anonymous_class_and_digest(self):
        # __halt_compiler() cannot be wrapped inside try { ... } finally { ... }
        halted = "<?php\n$x = 1;\n__halt_compiler();\nRAW BINARY PAYLOAD"
        self.assertEqual(php_knockout.mark(halted, "bin.php"), halted)

        # PHP 8 #[Attribute] lines are not stripped as comments by test_machinery
        attributed = "<?php\n#[\\PHPUnit\\Framework\\Attributes\\CoversNothing]\nfunction f(): void {}\n"
        self.assertIn("names_test_runner", test_machinery.php_kinds(attributed))

        # failure_digest._php_text rejects arbitrary backslashes that are not PHP namespaces
        self.assertFalse(failure_digest._php_text("plain text", declared_type="bad\\"))
        self.assertTrue(failure_digest._php_text("plain text", declared_type="App\\CustomException"))

    @unittest.skipUnless(HAS_PHP, "php CLI not installed")
    def test_php_benchmark_runner_real_execution_and_ob_level_safety(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bench = root / "bench_calc.timed.php"
            bench.write_text(
                "<?php\n"
                "declare(strict_types=1);\n"
                "function setup_work(): int { return 500; }\n"
                "// Sums integers in a loop.\n"
                "function bench_work(int $n): void {\n"
                "    echo 'noisy output';\n"
                "    $s = 0;\n"
                "    for ($i = 0; $i < $n; $i++) { $s += $i; }\n"
                "}\n",
                encoding="utf-8",
            )
            runner_code = php_bench.RUNNER.read_text(encoding="utf-8")
            driver = root / "driver.php"
            driver.write_text(
                "<?php\n"
                "declare(strict_types=1);\n"
                "ob_start();\n"
                "echo 'outer_marker';\n"
                "$outerBefore = ob_get_level();\n"
                + runner_code + "\n"
                "$nanolizeRunBenchmark(" + json.dumps(str(bench)) + ");\n"
                "$outerAfter = ob_get_level();\n"
                "$outerText = ob_get_clean();\n"
                "if ($outerBefore !== $outerAfter || $outerText !== 'outer_marker') {\n"
                "    fwrite(STDERR, 'ob mismatch: ' . $outerBefore . ' vs ' . $outerAfter . ' text=' . $outerText);\n"
                "    exit(2);\n"
                "}\n",
                encoding="utf-8",
            )
            report = root / "report.json"
            env = {
                **os.environ,
                "NANOLIZE_BENCHMARK_REPORT": str(report),
                "NANOLIZE_BENCHMARK_OPTIONS": json.dumps({"warm_seconds": 0.01, "sample_seconds": 0.02}),
            }
            done = subprocess.run(["php", str(driver)], cwd=root, env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertTrue(payload["loaded"])
            self.assertTrue(payload["complete"])
            self.assertEqual(len(payload["cases"]), 1)
            case = payload["cases"][0]
            self.assertEqual(case["name"], "bench_work")
            self.assertGreaterEqual(case["calls"], 5)
            self.assertEqual(len(case["seconds"]), case["calls"])

    def test_review_regressions_slowdown_quoting_rewrite_contract_anon_classes_and_joins(self):
        # 1. Single-quoted PHP path literals prevent $var / {$expr} interpolation in slowdown & bench wrapper
        evil_path = "src/{${var_dump(12345)}}_$evil.php"
        slowed, count, _ = php_slowdown.slow_text(
            "<?php\nfunction f(): int { return 42; }\n", evil_path, factor=1.0
        )
        self.assertEqual(count, 1)
        self.assertIn("'" + evil_path + "'", slowed)
        if HAS_PHP:
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "test.php"
                p.write_text(
                    slowed + "\n$v = f();\n"
                    "$keys = array_keys($GLOBALS['__nanolize_slowdown']['files']);\n"
                    "echo json_encode(['v' => $v, 'keys' => $keys]);\n",
                    encoding="utf-8",
                )
                run = subprocess.run(["php", str(p)], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stderr, "")
                out = json.loads(run.stdout)
                self.assertEqual(out["v"], 42)
                self.assertEqual(out["keys"], [evil_path])

        wrapper_src = php_bench.runner_text("bench_$foo.timed.php")
        self.assertIn("'bench_$foo.timed.php'", wrapper_src)

        # 2. rewrite.make_contract -> _workspace_ecosystem -> runner_prompt uses PHP prompts in real jobs
        root = self.make_repo("php-contract-eco", {
            "composer.json": json.dumps({"name": "acme/contract-eco"}) + "\n",
            "src/Calc.php": "<?php\nnamespace Acme;\nclass Calc { public static function add(int $a, int $b): int { return $a + $b; } }\n",
            "tests/CalcTest.php": "<?php\nfinal class CalcTest {}\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1, "name": "php-contract-eco", "goal": "Simplify",
            "capabilities": [{"id": "calc", "label": "Calc", "description": "Calc", "required": True, "paths": ["src/Calc.php"]}],
            "checks": [{"name": "unit", "argv": ["phpunit", "tests/CalcTest.php"], "capabilities": ["calc"]}],
        }, excluded=[])
        contract = rewrite.contract(plan)
        self.assertEqual(contract.get("ecosystem"), "php")
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "contract.json"
            cpath.write_text(json.dumps(contract), encoding="utf-8")
            self.assertEqual(rewrite._workspace_ecosystem(cpath), "php")
            prompt = rewrite.runner_prompt({
                "worktree": td,
                "plan_path": str(cpath),
                "feedback_path": str(Path(td) / "feedback.json"),
            })
            self.assertIn("php -l", prompt)
            self.assertIn("relative/source.php", prompt)

        # 3. Anonymous classes (including PHP 8.3 `new readonly class`) do not leak traits/methods/benchmarks
        anon_src = (
            "<?php\nnamespace App;\n"
            "$x = new readonly class extends Base {\n"
            "    use HelperTrait;\n"
            "    public function innerMethod(): int { return 1; }\n"
            "    public function bench_fake(): void {}\n"
            "};\n"
            "function setup_Work(): int { return 1; }\n"
            "// Real benchmark.\n"
            "function bench_work(int $data): void {}\n"
        )
        mod = php_modules.read(anon_src, "src/Anon.php")
        self.assertEqual(mod["imports"], [])
        self.assertEqual([d["qualified"] for d in mod["declarations"]], ["App\\setup_Work", "App\\bench_work"])
        benches = php_bench.functions(anon_src)
        self.assertEqual([b[0] for b in benches], ["bench_work"])
        self.assertIsNone(benches[0][2])  # case-insensitive pairing with setup_Work

        # 4. php_benchmarks.borrowed ignores comments mentioning bench_*.timed.php
        comment_only = "<?php\n// Do not require bench_calc.timed.php\nclass A {}\n"
        self.assertEqual(php_benchmarks.borrowed(comment_only, "aTest.php"), [])
        string_ref = "<?php\nrequire_once __DIR__ . '/bench_calc.timed.php';\n"
        self.assertEqual(php_benchmarks.borrowed(string_ref, "aTest.php")[0], "imports_benchmark_file")

        # 5. carried_joins with original=None returns undecided (not passed) for absent PHP imports,
        #    and ignores symbols declared only inside *Test.php
        cj_root = self.make_repo("php-cj-no-orig", {
            "composer.json": json.dumps({"name": "acme/cj"}) + "\n",
            "src/Kept.php": "<?php\nnamespace Acme;\nuse Acme\\Deleted;\nclass Kept {}\n",
            "tests/DeletedTest.php": "<?php\nnamespace Acme;\nclass Deleted {}\n",
        })
        cj_plan = plan_capabilities(cj_root, manifest={
            "schema_version": 1, "name": "php-cj", "goal": "CJ",
            "carry": ["src/Kept.php"],
            "capabilities": [{"id": "core", "label": "Core", "description": "Core", "required": True, "paths": ["src/Kept.php"]}],
            "checks": [],
        }, excluded=[])
        cj_res = carried_joins.check(cj_plan, cj_root, original=None)
        self.assertEqual(cj_res["status"], "undecided")
        self.assertGreaterEqual(cj_res["undecided"], 1)

        # 6. delivery_lacks._not_compared retains Node not_computed explanation when PHP is also present,
        #    and moved symbols under dynamic_any=True are not reported as defined_nowhere
        summary = delivery_lacks._not_compared({
            "by_ecosystem": {
                "python": {"files": 0},
                "node": {"status": "not_computed", "reason": "too_large"},
                "php": {"files": 2},
            }
        })
        self.assertIn("TypeScript and JavaScript files were not computed", summary)
        self.assertIn("2 PHP files", summary)
        dl_root = self.make_repo("php-dl-dynamic", {
            "composer.json": json.dumps({"name": "acme/dl-dyn"}) + "\n",
            "src/A.php": "<?php\nnamespace Acme;\nclass A {}\n",
            "src/B.php": "<?php\nnamespace Acme;\nclass B {}\n",
        })
        dl_plan = plan_capabilities(dl_root, manifest={
            "schema_version": 1, "name": "php-dl-dyn", "goal": "DL",
            "capabilities": [{"id": "core", "label": "Core", "description": "Core", "required": True,
                              "paths": ["src/A.php", "src/B.php"]}],
            "checks": [],
        }, excluded=[])
        (dl_root / "src/A.php").write_text(
            "<?php\nnamespace Acme;\nclass A {}\nclass B {}\nclass_alias(A::class, 'Acme\\\\Alias');\n",
            encoding="utf-8",
        )
        (dl_root / "src/B.php").unlink()
        subprocess.run(["git", *IDENT, "add", "--all"], cwd=dl_root, check=True, capture_output=True)
        subprocess.run(["git", *IDENT, "commit", "-qm", "merge B into A with class_alias"], cwd=dl_root, check=True, capture_output=True)
        head_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=dl_root, text=True).strip()
        dl_res = delivery_lacks.compare(dl_plan, dl_root, head_sha)
        self.assertEqual(len(dl_res["module_paths_gone"]), 1)
        self.assertEqual(dl_res["module_paths_gone"][0]["moved_to"], {"src/A.php": ["Acme\\B"]})
        self.assertEqual(dl_res["module_paths_gone"][0]["defined_nowhere"], [])

        # 7. scope_check._collects handles php -f, -R, --run= properly
        self.assertIsNone(scope_check._collects(["php", "-f", "scripts/run.php", "phpunit"]))
        self.assertIsNone(scope_check._collects(["php", "-R", "echo 1;", "phpunit"]))
        self.assertIsNone(scope_check._collects(["php", "--run=echo 1;", "phpunit"]))
        self.assertEqual(scope_check._collects(["php", "-f", "vendor/bin/phpunit", "tests"]), "other")

        # 8. test_environment._php_project detects phpunit.dist.xml and list-form scripts.test
        env_root = self.make_repo("php-env-list", {
            "composer.json": json.dumps({
                "name": "acme/env-list",
                "scripts": {"test": ["@php vendor/bin/phpunit", "@php -l src/App.php"]},
            }) + "\n",
            "phpunit.dist.xml": "<phpunit/>\n",
            "src/App.php": "<?php\nfunction ok(): int { return 1; }\n",
        })
        eco = test_environment.propose_test_environment(env_root)["other_ecosystems"][0]
        self.assertEqual(eco["phpunit_config"], "phpunit.dist.xml")
        self.assertTrue(eco["phpunit_detected"])
        self.assertEqual(eco["test_script"], "@php vendor/bin/phpunit && @php -l src/App.php")
        self.assertEqual(ecosystems.verifier_owner("phpunit.dist.xml"), "php")

        # 9. author_selfcheck SCRIPT_PHP ignores symlink escapes and commented class declarations
        with tempfile.TemporaryDirectory() as td:
            outside = Path(td) / "outside.php"
            outside.write_text("<?php\nnamespace Acme;\nclass Escaped {}\n", encoding="utf-8")
            ws = Path(td) / "ws"
            (ws / "src").mkdir(parents=True)
            (ws / "src/Link.php").symlink_to(outside)
            (ws / "src/Real.php").write_text(
                "<?php\nnamespace Acme;\n// class Missing {}\nclass Real { function helper(): void {} }\n",
                encoding="utf-8",
            )
            (ws / ".nanolize-rewrite").mkdir()
            (ws / ".nanolize-rewrite/required-imports.json").write_text(
                json.dumps([{"module": "Acme\\Escaped"}, {"module": "Acme\\Missing"}, {"module": "Acme\\helper"}]),
                encoding="utf-8",
            )
            (ws / ".nanolize-rewrite/selfcheck.py").write_text(author_selfcheck.SCRIPT_PHP, encoding="utf-8")
            done = subprocess.run([sys.executable, "-I", ".nanolize-rewrite/selfcheck.py"],
                                  cwd=ws, capture_output=True, text=True)
            self.assertEqual(done.returncode, 1)
            rep = json.loads(done.stdout)
            self.assertEqual(rep["missing_symbols"], ["Acme\\Escaped", "Acme\\Missing", "Acme\\helper"])

    def test_php_leaf_assignment_reads_php_imports(self):
        root = self.make_repo("php-leaf-assign", {
            "composer.json": json.dumps({"name": "acme/assign"}) + "\n",
            "src/Calc.php": "<?php\nnamespace Acme;\nfinal class Calc { public static function add(int $a, int $b): int { return $a + $b; } }\n",
            "src/Helper.php": "<?php\nnamespace Acme;\nfinal class Helper { public static function one(): int { return 1; } }\n",
            "tests/CalcTest.php": "<?php\nuse PHPUnit\\Framework\\TestCase;\nuse Acme\\Calc;\nfinal class CalcTest extends TestCase { public function testAdd(): void { self::assertSame(3, Calc::add(1, 2)); } }\n",
            "tests/BothTest.php": "<?php\nuse PHPUnit\\Framework\\TestCase;\nuse Acme\\Calc;\nuse Acme\\Helper;\nfinal class BothTest extends TestCase { public function testBoth(): void { self::assertSame(2, Calc::add(1, Helper::one())); } }\n",
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-assign",
            "goal": "Check PHP leaf_assignment static evidence",
            "capabilities": [
                {"id": "calc", "label": "Calc", "description": "Adds", "required": True, "paths": ["src/Calc.php"]},
                {"id": "helper", "label": "Helper", "description": "Helps", "required": True, "paths": ["src/Helper.php"]},
            ],
            "checks": [
                {"name": "calc-unit", "argv": ["phpunit", "tests/CalcTest.php"], "capabilities": ["calc"]},
                {"name": "both-unit", "argv": ["phpunit", "tests/BothTest.php"], "capabilities": ["calc"]},
            ],
        }, excluded=[])

        self.assertEqual(
            php_modules.imported_files(root, plan["inventory"], {"tests/CalcTest.php"}),
            [["src/Calc.php"]],
        )
        executable = {c["name"]: c for c in plan["checks"]["retained"]}
        policy = dict(leaf_test_validity.DEFAULT_POLICY)
        info, issues = leaf_assignment.static_evidence(
            root, plan, executable, policy, leaf_test_validity.selected_leaves(plan)
        )
        self.assertEqual(info["calc-unit"]["static_capabilities"], ["calc"])
        self.assertEqual(info["calc-unit"]["mapping_warnings"], [])
        self.assertEqual(info["both-unit"]["static_capabilities"], ["calc", "helper"])
        self.assertIn("mapping_omits_imported_capability", info["both-unit"]["mapping_warnings"])
        self.assertTrue(any(
            i["code"] == "mapping_omits_imported_capability" and i["check"] == "both-unit" and i["capabilities"] == ["helper"]
            for i in issues
        ))

    def test_real_phpunit_end_to_end_when_installed(self):
        phpunit_bin = os.environ.get("NANOLIZE_PHPUNIT") or shutil.which("phpunit")
        if not (HAS_PHP and phpunit_bin and Path(phpunit_bin).is_file()):
            self.skipTest("real phpunit binary not available (set NANOLIZE_PHPUNIT or install phpunit)")

        import statistics

        root = self.make_repo("php-real-phpunit", {
            ".gitignore": "/.phpunit.result.cache\n",
            "composer.json": json.dumps({"name": "acme/real-e2e", "require": {"php": ">=8.1"}}) + "\n",
            "phpunit.xml.dist": (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<phpunit bootstrap="tests/bootstrap.php" colors="false" cacheResult="false" '
                'beStrictAboutOutputDuringTests="true" failOnRisky="true" failOnWarning="true">\n'
                '  <testsuites><testsuite name="Unit"><directory>tests</directory></testsuite></testsuites>\n'
                '</phpunit>\n'
            ),
            "tests/bootstrap.php": (
                "<?php\n"
                "spl_autoload_register(static function (string $c): void {\n"
                "    if (str_starts_with($c, 'Acme\\\\')) {\n"
                "        $f = dirname(__DIR__) . '/src/' . str_replace('\\\\', '/', substr($c, 5)) . '.php';\n"
                "        if (is_file($f)) { require $f; }\n"
                "    }\n"
                "});\n"
            ),
            "src/Calc.php": (
                "<?php\ndeclare(strict_types=1);\nnamespace Acme;\n"
                "final class Calc {\n"
                "    public static function add(int $a, int $b): int { return $a + $b; }\n"
                "    public static function busy(int $n): int {\n"
                "        $acc = 0;\n"
                "        for ($i = 0; $i < $n; $i++) { $acc = ($acc * 31 + $i) & 0x7fffffff; }\n"
                "        return $acc;\n"
                "    }\n"
                "}\n"
            ),
            "tests/CalcTest.php": (
                "<?php\ndeclare(strict_types=1);\nuse Acme\\Calc;\nuse PHPUnit\\Framework\\TestCase;\n"
                "final class CalcTest extends TestCase {\n"
                "    public function testAdd(): void { self::assertSame(5, Calc::add(2, 3)); }\n"
                "}\n"
            ),
        })
        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-real-e2e",
            "goal": "Real PHPUnit E2E",
            "capabilities": [
                {"id": "calc", "label": "Calc", "description": "Calc", "required": True, "paths": ["src/Calc.php"]},
            ],
            "checks": [
                {
                    "name": "calc-unit",
                    "argv": ["php", str(phpunit_bin), "-c", "phpunit.xml.dist", "tests/CalcTest.php", "--log-junit", "{junit_path}"],
                    "capabilities": ["calc"],
                },
            ],
        }, excluded=[])

        baseline_file = self.base / "real-phpunit-baseline.json"
        baseline = capability_verification.capture_capability_baseline(
            root, plan, baseline_file, allow_execution=True,
            check_validation={"repetitions": 2, "knockout_scope": "declared", "design": False},
        )
        self.assertEqual(baseline["verification_status"], "ready")
        pair = baseline["validity"]["matrix"]["calc-unit"]["calc"]
        self.assertEqual(pair["outcome"], "killed")
        self.assertEqual(pair["kill_kind"], "behavior")
        self.assertEqual(baseline["validity"]["checks"]["calc-unit"]["static_capabilities"], ["calc"])
        self.assertEqual(baseline["validity"]["issues"], [])

        # Verify passing and regressed git worktree candidates
        cand = self.base / "real-phpunit-cand"
        subprocess.run(["git", "worktree", "add", "-q", "-b", "cand-real", str(cand)], cwd=root, check=True)
        ver_ok = capability_verification.verify_capability_scope(cand, baseline_file, allow_execution=True)
        self.assertEqual(ver_ok["status"], "checks_passed")

        (cand / "src/Calc.php").write_text(
            (cand / "src/Calc.php").read_text(encoding="utf-8").replace("return $a + $b;", "return $a + $b + 9;"),
            encoding="utf-8",
        )
        subprocess.run(["git", *IDENT, "add", "--all"], cwd=cand, check=True)
        subprocess.run(["git", *IDENT, "commit", "-qm", "Regress add"], cwd=cand, check=True)
        ver_bad = capability_verification.verify_capability_scope(cand, baseline_file, allow_execution=True)
        self.assertEqual(ver_bad["status"], "regressed")
        cur = ver_bad["checks"][0]["current"]
        self.assertTrue(any("14 is identical to 5" in " ".join(v) for v in (cur.get("case_assertions") or {}).values()))

        # Real strict-PHPUnit benchmark + slowdown arm comparison (including echo inside benchmark)
        tpl = leaf_test_design.designed_template(plan["checks"]["retained"][0])
        bench_rel = "tests/nanolize_contracts/calc/bench_calc.timed.php"
        bench_src = (
            "<?php\ndeclare(strict_types=1);\nuse Acme\\Calc;\n"
            "function setup_busy(): int { return 30000; }\n"
            "function bench_busy(int $data): void { echo 'noise'; Calc::busy($data); }\n"
        )
        medians = {}
        for label, factor in (("marked", 0.0), ("slowed", 2.0)):
            arm = self.base / f"bench-{label}"
            shutil.copytree(root, arm)
            (arm / bench_rel).parent.mkdir(parents=True, exist_ok=True)
            (arm / bench_rel).write_text(bench_src, encoding="utf-8")
            if factor == 0.0:
                php_slowdown.mark_tree(arm, ["src/Calc.php"])
            else:
                php_slowdown.slow_tree(arm, ["src/Calc.php"], factor=factor)
            rep_file = self.base / f"bench-{label}.json"
            with php_bench.placed(arm, bench_rel, tpl):
                cmd = php_bench.command(tpl, bench_rel, str(rep_file), {"warm_seconds": 0.05, "sample_seconds": 0.1, "calls": {"bench_busy": 5}})
                proc = subprocess.run(cmd["argv"], cwd=arm, env={**os.environ, **cmd["env"]}, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse((arm / php_bench.runner_file(bench_rel)).exists())
            parsed = json.loads(rep_file.read_text(encoding="utf-8"))
            self.assertTrue(parsed["loaded"] and parsed["complete"])
            self.assertEqual(php_bench.slowdown(rep_file).get("src/Calc.php"), factor)
            medians[label] = statistics.median(parsed["cases"][0]["seconds"])
        self.assertGreater(medians["slowed"] / max(medians["marked"], 1e-9), 1.4)


if __name__ == "__main__":
    unittest.main()
