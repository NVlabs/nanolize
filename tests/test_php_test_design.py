# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native PHPUnit test-designer support (design_static_php, templates, prompts, readiness, trial probes)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nanolize import (
    design_static_php,
    ecosystems,
    execution,
    execution_readiness,
    leaf_assignment,
    leaf_test_design,
)

IDENT = ("-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false")

VALID_PHPUNIT = """<?php
declare(strict_types=1);

use PHPUnit\\Framework\\TestCase;

final class calc_basicTest extends TestCase
{
    public function testAddsTwoNumbers(): void
    {
        self::assertSame(4, 2 + 2);
    }

    #[\\PHPUnit\\Framework\\Attributes\\Test]
    public function subtractsNumbers(): void
    {
        $this->assertEquals(1, 3 - 2);
    }
}
"""


class DesignStaticPhpTests(unittest.TestCase):
    def test_valid_phpunit_file_passes_and_lists_cases(self):
        self.assertEqual(design_static_php.static_reasons(VALID_PHPUNIT, "calc_basicTest.php"), [])
        self.assertEqual(
            design_static_php.test_names(VALID_PHPUNIT, "calc_basicTest.php"),
            ["calc_basicTest::testAddsTwoNumbers", "calc_basicTest::subtractsNumbers"],
        )

    def test_static_gate_rejects_parse_errors_missing_tests_assertions_and_forbidden_constructs(self):
        self.assertEqual(design_static_php.static_reasons("no php tag here", "aTest.php")[0], "does_not_parse")
        self.assertEqual(design_static_php.static_reasons("<?php class aTest { ", "aTest.php")[0], "does_not_parse")

        mismatched = VALID_PHPUNIT.replace("calc_basicTest", "wrongNameTest")
        self.assertIn("no_test_function", design_static_php.static_reasons(mismatched, "calc_basicTest.php"))

        no_assert = "<?php\nuse PHPUnit\\Framework\\TestCase;\nfinal class aTest extends TestCase { public function testX(): void { $x = 1; } }\n"
        self.assertIn("no_assertion", design_static_php.static_reasons(no_assert, "aTest.php"))

        bad_imports = (
            "<?php\nuse PHPUnit\\Framework\\TestCase;\nuse ReflectionClass;\nuse GuzzleHttp\\Client;\n"
            "final class aTest extends TestCase {\n"
            "    public function testX(): void {\n"
            "        exec('ls');\n"
            "        $out = `id`;\n"
            "        $this->createMock(\\stdClass::class);\n"
            "        \\Closure::bind(fn() => 1, null);\n"
            "        file_get_contents('https://example.com');\n"
            "        $GLOBALS['__nanolize_knockout_load'] = 1;\n"
            "        self::assertTrue(true);\n"
            "    }\n"
            "}\n"
        )
        reasons = design_static_php.static_reasons(bad_imports, "aTest.php")
        self.assertIn("forbidden_import", reasons)
        self.assertIn("forbidden_call", reasons)
        joined = " ".join(reasons)
        self.assertIn("ReflectionClass", joined)
        self.assertIn("GuzzleHttp\\Client", joined)
        self.assertIn("exec", joined)
        self.assertIn("backtick", joined)
        self.assertIn("createMock", joined)
        self.assertIn("Closure::bind", joined)
        self.assertIn("file_get_contents(remote URL)", joined)

    def test_standalone_check_php_script_runs_isolated(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            script_path = root / design_static_php.SCRIPT
            settings_path = root / design_static_php.SETTINGS
            script_path.parent.mkdir(parents=True, exist_ok=True)
            script_path.write_text(design_static_php.script(), encoding="utf-8")
            settings_path.write_text(
                design_static_php.settings("tests/nanolize_contracts/core/", r"[a-z0-9_]+Test\.php", "Test.php"),
                encoding="utf-8",
            )
            good = root / "tests/nanolize_contracts/core/calc_basicTest.php"
            good.parent.mkdir(parents=True, exist_ok=True)
            good.write_text(VALID_PHPUNIT, encoding="utf-8")
            bad = root / "tests/nanolize_contracts/core/badTest.php"
            bad.write_text("<?php\nuse PHPUnit\\Framework\\TestCase;\nfinal class badTest extends TestCase { public function testA(): void { shell_exec('id'); self::assertTrue(true); } }\n", encoding="utf-8")

            r_good = subprocess.run([sys.executable, "-I", str(script_path), "tests/nanolize_contracts/core/calc_basicTest.php"],
                                    cwd=root, capture_output=True, text=True)
            self.assertEqual(r_good.returncode, 0, r_good.stdout + r_good.stderr)
            self.assertIn("passes the rules before a run", r_good.stdout)

            r_bad = subprocess.run([sys.executable, "-I", str(script_path), "tests/nanolize_contracts/core/badTest.php"],
                                   cwd=root, capture_output=True, text=True)
            self.assertEqual(r_bad.returncode, 1, r_bad.stdout + r_bad.stderr)
            self.assertIn("forbidden_call", r_bad.stdout)


class PhpTestDesignerWiringTests(unittest.TestCase):
    def test_designed_template_and_runner_detection_for_phpunit_forms(self):
        # 1. Direct phpunit executable (for example an isolated test-env/bin/phpunit binary)
        direct_check = {
            "name": "phpunit-calc",
            "argv": ["/opt/env/bin/phpunit", "-c", "tests/phpunit.xml.dist", "--filter", "testFoo",
                     "--log-junit", "{junit_path}", "tests/Unit/CalcTest.php"],
            "env": {"PHPUNIT_PREPEND": "tests/bootstrap.stub"},
            "timeout": 30,
        }
        tpl = leaf_test_design.designed_template(direct_check)
        self.assertEqual(tpl["argv"], [
            "/opt/env/bin/phpunit", "-c", "tests/phpunit.xml.dist", "{test_file}", "--log-junit", "{junit_path}"
        ])
        self.assertEqual(tpl["env"], {"PHPUNIT_PREPEND": "tests/bootstrap.stub"})
        self.assertEqual(tpl["timeout"], 30)
        self.assertEqual(leaf_test_design.designed_for(tpl), ecosystems.PHP)
        self.assertEqual(leaf_test_design.form_of(tpl)["runner"], "phpunit")

        # 2. PHP interpreter + vendor/bin/phpunit with -d ini options
        interp_check = {
            "name": "phpunit-interp",
            "argv": ["php", "-d", "memory_limit=512M", "vendor/bin/phpunit", "--bootstrap", "tests/bootstrap.php",
                     "--testsuite", "unit", "tests/Unit/CalcTest.php"],
            "timeout": 45,
        }
        tpl2 = leaf_test_design.designed_template(interp_check)
        self.assertEqual(tpl2["argv"], [
            "php", "-d", "memory_limit=512M", "vendor/bin/phpunit", "--bootstrap", "tests/bootstrap.php",
            "{test_file}", "--log-junit", "{junit_path}",
        ])
        self.assertEqual(leaf_test_design.designed_for(tpl2), ecosystems.PHP)

        # 3. Direct phpunit.phar
        phar_check = {
            "name": "phpunit-phar",
            "argv": ["php", "tools/phpunit.phar", "-c", "phpunit.xml", "tests/Unit/CalcTest.php"],
        }
        tpl3 = leaf_test_design.designed_template(phar_check)
        self.assertEqual(tpl3["argv"], ["php", "tools/phpunit.phar", "-c", "phpunit.xml", "{test_file}", "--log-junit", "{junit_path}"])
        self.assertEqual(leaf_test_design.designed_for(tpl3), ecosystems.PHP)

        # 4. Inline-program detection distinguishes phpunit -c / php -c (config) from php -r (inline code)
        self.assertFalse(leaf_assignment._inline({"argv": ["/opt/env/bin/phpunit", "-c", "tests/phpunit.xml.dist", "tests/FooTest.php"]}))
        self.assertFalse(leaf_assignment._inline({"argv": ["php", "-c", "/etc/php.ini", "-d", "memory_limit=512M", "vendor/bin/phpunit", "tests/FooTest.php"]}))
        self.assertTrue(leaf_assignment._inline({"argv": ["php", "-r", "echo 1;"]}))

    def test_prompts_and_feedback_are_phpunit_native(self):
        dp = leaf_test_design._designer_prompt(60, kind=ecosystems.PHP, runner="phpunit")
        rp = leaf_test_design._reviewer_prompt(kind=ecosystems.PHP, runner="phpunit", earlier=True)
        for text in (dp, rp):
            self.assertIn("PHPUnit", text)
            self.assertNotIn("vitest", text)
            self.assertNotIn("Jest", text)
        self.assertIn(".nanolize/check_php.py", dp)
        self.assertIn("sys_get_temp_dir", dp)
        self.assertIn("For PHPUnit files the harness does not populate unchanged", rp)

        notes = leaf_test_design._knockout_notes("import_only_knockout_failure", {}, kind=ecosystems.PHP)
        self.assertTrue(any("PHPUnit" in n for n in notes))
        left = leaf_test_design._left_note(["tmp.txt"], kind=ecosystems.PHP)
        self.assertIn("sys_get_temp_dir()", left[1])
        varied = leaf_test_design._unstable_note("not_repeated_identically", {}, {}, kind=ecosystems.PHP, differed=True)
        self.assertTrue(any("PHPUnit" in v for v in varied))

    def test_proposal_reasons_and_content_tests_for_php(self):
        with tempfile.TemporaryDirectory() as td:
            tree = Path(td)
            ok = {"path": "tests/nanolize_contracts/core/calc_basicTest.php", "content": VALID_PHPUNIT}
            self.assertEqual(leaf_test_design._proposal_reasons(ok, "core", tree, set(), kind=ecosystems.PHP), [])
            bad_path = {"path": "tests/nanolize_contracts/core/test_calc.py", "content": VALID_PHPUNIT}
            self.assertIn("invalid_or_taken_path",
                          leaf_test_design._proposal_reasons(bad_path, "core", tree, set(), kind=ecosystems.PHP))
            self.assertEqual(
                leaf_test_design._content_tests(VALID_PHPUNIT, ok["path"]),
                ["calc_basicTest::testAddsTwoNumbers", "calc_basicTest::subtractsNumbers"],
            )

    def test_execution_readiness_and_trial_probes_recognize_php_as_designable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "composer.json").write_text(json.dumps({"name": "acme/php-demo"}) + "\n", encoding="utf-8")
            (root / "phpunit.xml.dist").write_text("<phpunit/>\n", encoding="utf-8")
            (root / "lib").mkdir()
            (root / "lib/calc.php").write_text("<?php\nfunction add(int $a, int $b): int { return $a + $b; }\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests/CalcTest.php").write_text(VALID_PHPUNIT, encoding="utf-8")
            for args in (["init", "-q", "-b", "main"], ["add", "--all"], ["commit", "-qm", "init"]):
                subprocess.run(["git", *IDENT, *args], cwd=root, check=True, capture_output=True)

            check = {
                "name": "phpunit-calc",
                "argv": ["phpunit", "-c", "phpunit.xml.dist", "--log-junit", "{junit_path}", "tests/CalcTest.php"],
                "capabilities": ["core"],
                "role": "original",
                "compare": "exit",
                "inputs": ["tests/CalcTest.php", "phpunit.xml.dist"],
                "test_nodes": ["tests/CalcTest.php"],
            }
            plan = {
                "capabilities": [{"id": "core", "files": ["lib/calc.php"]}],
                "selection": {"kept": ["core"]},
                "inventory": {"lib/calc.php": {"sha256": "abc"}},
                "size_measurement": {"inventory": {"lib/calc.php": {"category": "source"}, "tests/CalcTest.php": {"category": "test"}}},
                "checks": {"retained": [check]},
                "manifest": {
                    "capabilities": [{"id": "core", "files": ["lib/calc.php"]}],
                    "checks": [check],
                },
            }
            tpl = execution._test_template(plan)
            self.assertIsNotNone(tpl)
            self.assertEqual(leaf_test_design.designed_for(tpl), ecosystems.PHP)

            notes = execution_readiness.check_notes(root, plan)
            self.assertEqual([n["code"] for n in notes], [])

            probes = leaf_test_design.trial_probes(plan, root)
            self.assertIsNotNone(probes)
            self.assertEqual(probes["runner"], "phpunit")
            self.assertEqual(len(probes["probes"]), 1)
            self.assertEqual(probes["probes"][0]["path"], "tests/nanolize_contracts/nanolize_probe/collected_1Test.php")
            self.assertIn("final class collected_1Test extends TestCase", probes["probes"][0]["text"])

    def test_static_gate_distinguishes_member_calls_fqcn_static_calls_fail_and_aliases(self):
        # 1. Ordinary method calls like $pdo->exec() / $mailer->mail() are NOT forbidden global calls
        pdo_test = (
            "<?php\nuse PHPUnit\\Framework\\TestCase;\n"
            "final class dbTest extends TestCase {\n"
            "    public function testQuery(): void {\n"
            "        $pdo->exec('CREATE TABLE t (id INT)');\n"
            "        $mailer->mail('to@example.test');\n"
            "        self::assertSame(1, 1);\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(design_static_php.static_reasons(pdo_test, "dbTest.php"), [])

        # 2. Fully-qualified static call to forbidden multi-segment namespace IS rejected
        fqcn_call = (
            "<?php\nuse PHPUnit\\Framework\\TestCase;\n"
            "final class procTest extends TestCase {\n"
            "    public function testProc(): void {\n"
            "        \\Symfony\\Component\\Process\\Process::fromShellCommandline('id')->run();\n"
            "        self::assertTrue(true);\n"
            "    }\n"
            "}\n"
        )
        self.assertIn("forbidden_call", design_static_php.static_reasons(fqcn_call, "procTest.php"))

        # 3. $job->fail() does NOT count as a PHPUnit assertion, whereas self::fail() does
        job_fail = (
            "<?php\nuse PHPUnit\\Framework\\TestCase;\n"
            "final class jobTest extends TestCase {\n"
            "    public function testJob(): void { $job->fail(); }\n"
            "}\n"
        )
        self.assertIn("no_assertion", design_static_php.static_reasons(job_fail, "jobTest.php"))
        phpunit_fail = job_fail.replace("$job->fail();", "self::fail('expected');")
        self.assertEqual(design_static_php.static_reasons(phpunit_fail, "jobTest.php"), [])

        # 4. Aliased `use PHPUnit\Framework\TestCase as Base;` is recognized as a TestCase subclass
        aliased = (
            "<?php\nuse PHPUnit\\Framework\\TestCase as Base;\n"
            "final class aliasTest extends Base {\n"
            "    public function testOk(): void { self::assertTrue(true); }\n"
            "}\n"
        )
        self.assertEqual(design_static_php.static_reasons(aliased, "aliasTest.php"), [])
        self.assertEqual(design_static_php.test_names(aliased, "aliasTest.php"), ["aliasTest::testOk"])

        # 5. Trait conflict block `use TraitA { ... }` without `;` does not skip the following token
        trait_block = (
            "<?php\nuse PHPUnit\\Framework\\TestCase;\n"
            "final class traitTest extends TestCase {\n"
            "    use TraitA { TraitA::foo insteadof TraitB; }\n"
            "    public function testBad(): void { eval('1;'); self::assertTrue(true); }\n"
            "}\n"
        )
        self.assertIn("forbidden_call", design_static_php.static_reasons(trait_block, "traitTest.php"))

    def test_nothing_to_knock_out_and_claim_lines_handle_php(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "src").mkdir()
            (root / "src/Contract.php").write_text(
                "<?php\ninterface Contract { public function run(): void; }\n",
                encoding="utf-8",
            )
            plan = {
                "selection": {"kept": ["iface"]},
                "capabilities": [{"id": "iface", "files": ["src/Contract.php"]}],
                "inventory": {"src/Contract.php": {}},
                "checks": {"retained": []},
                "manifest": {"capabilities": [], "checks": []},
            }
            self.assertEqual(leaf_test_design._nothing_to_knock_out(root, plan, ["iface"]), {"iface"})

        claim_test = {
            "language": "php",
            "claims": ["fast_parse"],
            "content": "<?php\n/**\n * Parse payload.\n * claim: fast_parse\n */\nfunction broken( {\n",
        }
        self.assertEqual(leaf_test_design._claim_lines(claim_test), ["fast_parse"])


if __name__ == "__main__":
    unittest.main()
