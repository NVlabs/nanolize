# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""PHP ecosystem support: inventory, verifier files, test-env proposal, PHPUnit JUnit feedback,
PHP failure digest, and PHPUnit test-machinery reach."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from nanolize import (
    assertion_feedback,
    code_size,
    ecosystems,
    failure_digest,
    leaf_test_validity,
    repository,
    test_environment,
    test_machinery,
    verification,
)
from nanolize.capabilities import discover_capabilities, plan_capabilities, source_inventory

IDENT = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "-c", "commit.gpgsign=false"]


class PhpEcosystemTests(unittest.TestCase):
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

    def test_php_table_entry_and_classification(self):
        php = ecosystems.get("php")
        self.assertEqual((php.designs, php.knockouts, php.dependency_directories), (True, True, ()))
        self.assertEqual(php.designed_test["runner"], "phpunit")
        self.assertTrue(php.designed_name("adds_twoTest.php"))
        self.assertFalse(php.designed_name("test_adds_two.py"))
        self.assertEqual(php.source_suffixes, (".php",))
        self.assertEqual(ecosystems.of_path("lib/mcp/server.php"), "php")
        self.assertEqual(ecosystems.of_files(["lib/mcp/server.php", "docs/arch.md"]), "php")
        self.assertTrue(ecosystems.is_source("lib/mcp/server.php", "php"))
        self.assertTrue(ecosystems.is_test_name("lib/ServerTest.php"))
        self.assertTrue(ecosystems.is_test_name("lib/ServerTests.php"))
        self.assertFalse(ecosystems.is_test_name("lib/server.php"))
        self.assertEqual(repository.classify("lib/mcp/server.php"), "source")
        self.assertEqual(repository.classify("lib/ServerTest.php"), "test")
        self.assertEqual(repository.classify("tests/Unit/Mcp/ServerTest.php"), "test")
        self.assertEqual(repository.classify("composer.json"), "dependency")
        self.assertEqual(repository.classify("composer.lock"), "dependency")
        self.assertEqual(ecosystems.declared(["composer.json", "README.md"]), ("php",))
        for fname in ("composer.json", "composer.lock", "phpunit.xml", "phpunit.xml.dist", ".phpcs.xml", "phpstan.neon"):
            self.assertEqual(ecosystems.verifier_owner(fname), "php", fname)
        self.assertEqual(ecosystems.lent_to_authors("composer.json"), "php")
        self.assertIsNone(ecosystems.lent_to_authors("composer.lock"))
        self.assertIsNone(ecosystems.lent_to_authors("phpunit.xml.dist"))
        self.assertEqual(ecosystems.interpreter_of("/usr/local/bin/php"), "php")
        self.assertEqual(ecosystems.interpreter_of("php8.3"), "php")
        self.assertEqual(ecosystems.launcher_of("composer"), "php")
        self.assertEqual(ecosystems.launcher_of("phpunit"), "php")

    def test_php_project_discovery_size_and_proposal(self):
        root = self.make_repo("php-app", {
            "composer.json": json.dumps({"name": "acme/demo", "require": {"php": ">=8.3"}}) + "\n",
            "composer.lock": "{}\n",
            "phpunit.xml.dist": "<phpunit/>\n",
            ".phpcs.xml": "<ruleset/>\n",
            "phpstan.neon": "parameters:\n  level: 8\n",
            "lib/calc.php": "<?php\nfunction add(int $a, int $b): int { return $a + $b; }\n",
            "tests/CalcTest.php": "<?php\nfinal class CalcTest {}\n",
            "README.md": "# demo\n",
        })
        (root / "vendor" / "autoload.php").parent.mkdir(parents=True, exist_ok=True)
        (root / "vendor" / "autoload.php").write_text("<?php\n", encoding="utf-8")

        inv = source_inventory(root)
        self.assertEqual(sorted(inv), ["lib/calc.php"])

        disc = discover_capabilities(root)
        self.assertEqual(disc["source_files"], 1)
        self.assertEqual(sorted(disc["inventory"]), ["lib/calc.php"])

        snap = repository.collect_snapshot(root)
        self.assertEqual(verification.declared_ecosystems(snap["files"]), frozenset({"php"}))
        measured = code_size.measure_code_size(root, snapshot=snap)
        self.assertEqual(sorted(measured["inventory"]), ["lib/calc.php"])
        self.assertGreater(measured["source_tokens"], 0)
        self.assertEqual(measured["configuration_tokens"], 0)
        self.assertEqual(measured["excluded_files"]["composer.json"]["category"], "verifier_configuration")
        self.assertEqual(measured["excluded_files"]["phpunit.xml.dist"]["category"], "verifier_configuration")
        self.assertEqual(measured["excluded_files"]["tests/CalcTest.php"]["category"], "test")

        proposal = test_environment.propose_test_environment(root)
        self.assertFalse(proposal["languages"]["python_project"])
        self.assertEqual(proposal["languages"]["by_suffix"], {".php": 2})
        self.assertEqual(proposal["other_ecosystems"], [{
            "name": "php",
            "manifest": "composer.json",
            "package_manager": "composer",
            "lock_files": ["composer.lock"],
            "install": "composer install",
            "php_version": {"require": ">=8.3"},
            "test_script": None,
            "phpunit_config": "phpunit.xml.dist",
            "phpunit_detected": True,
        }])
        self.assertEqual(proposal["suggested_requirements"], [])

        plan = plan_capabilities(root, manifest={
            "schema_version": 1,
            "name": "php-demo",
            "goal": "Compact PHP calculator",
            "capabilities": [{
                "id": "calc",
                "label": "Calculator",
                "description": "Adds integers.",
                "required": True,
                "paths": ["lib/calc.php"],
            }],
            "checks": [{
                "name": "unit",
                "argv": ["php", "-r", "exit(0);"],
                "capabilities": ["calc"],
            }],
        }, excluded=[])
        self.assertEqual(plan["capabilities"][0]["files"], ["lib/calc.php"])

    def test_phpunit_failure_digest_and_junit_assertion_feedback(self):
        root = self.make_repo("php-fail", {
            "lib/calc.php": "<?php\n\nfinal class Calc\n{\n    public function add(int $a, int $b): int\n    {\n        return $a - $b;\n    }\n}\n",
            "tests/CalcTest.php": "<?php\nfinal class CalcTest {}\n",
        })
        calc_path = (root / "lib/calc.php").as_posix()
        test_path = (root / "tests/CalcTest.php").as_posix()

        xml_text = f"""<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="Unit" tests="5" failures="5">
    <testcase name="testSame" class="CalcTest" classname="CalcTest">
      <failure type="PHPUnit\\Framework\\ExpectationFailedException">CalcTest::testSame
Failed asserting that 3 is identical to 4.

{calc_path}:7
{test_path}:2</failure>
    </testcase>
    <testcase name="testCustomHintStripped" class="CalcTest" classname="CalcTest">
      <failure type="PHPUnit\\Framework\\ExpectationFailedException">CalcTest::testCustomHintStripped
secret custom test hint that must never leak
Failed asserting that 3 is identical to 4.

{test_path}:2</failure>
    </testcase>
    <testcase name="testStringDiff" class="CalcTest" classname="CalcTest">
      <failure type="PHPUnit\\Framework\\ExpectationFailedException">CalcTest::testStringDiff
Failed asserting that two strings are equal.
--- Expected
+++ Actual
@@ @@
 'hello\\n
-world'
+earth'

{test_path}:2</failure>
    </testcase>
    <testcase name="testRegexNotLeaked" class="CalcTest" classname="CalcTest">
      <failure type="PHPUnit\\Framework\\ExpectationFailedException">CalcTest::testRegexNotLeaked
Failed asserting that 'abc' matches PCRE pattern "/secret-regex/".

{test_path}:2</failure>
    </testcase>
    <testcase name="testTypeError" class="CalcTest" classname="CalcTest">
      <error type="TypeError">TypeError: Calc::add(): Argument #1 must be of type int

#0 {calc_path}(7): Calc-&gt;add()
#1 {test_path}(2): CalcTest-&gt;testTypeError()</error>
    </testcase>
  </testsuite>
</testsuites>
"""
        junit_path = self.base / "junit.xml"
        junit_path.write_text(xml_text, encoding="utf-8")

        parsed = leaf_test_validity.parse_junit(junit_path, root=root)
        self.assertEqual(parsed["cases"]["failed"], 4)
        self.assertEqual(parsed["cases"]["errors"], 1)

        errors = parsed["case_errors"]
        same_key = next(k for k in errors if k.endswith("::testSame"))
        self.assertEqual(errors[same_key]["type"], "AssertionError")
        self.assertEqual(errors[same_key]["origin"], "candidate")
        self.assertEqual(errors[same_key]["where"], "lib/calc.php:7")

        type_key = next(k for k in errors if k.endswith("::testTypeError"))
        self.assertEqual(errors[type_key]["type"], "TypeError")
        self.assertEqual(errors[type_key]["origin"], "candidate")
        self.assertEqual(errors[type_key]["where"], "lib/calc.php:7 in add")

        assertions = parsed["case_assertions"]
        self.assertEqual(assertions[same_key], ["Failed asserting that 3 is identical to 4."])

        hint_key = next(k for k in assertions if k.endswith("::testCustomHintStripped"))
        self.assertEqual(assertions[hint_key], ["Failed asserting that 3 is identical to 4."])
        self.assertNotIn("secret", " ".join(assertions[hint_key]))

        diff_key = next(k for k in assertions if k.endswith("::testStringDiff"))
        self.assertEqual(assertions[diff_key], [
            "Failed asserting that two strings are equal.",
            "-world'",
            "+earth'",
        ])

        self.assertFalse(any(k.endswith("::testRegexNotLeaked") for k in assertions))

        # Direct failure_digest check for PHPUnit custom exception and DivisionByZeroError.
        div0 = failure_digest.describe("", f"DivisionByZeroError: Modulo by zero\n#0 {calc_path}(7): Calc->add()", root, "DivisionByZeroError")
        self.assertEqual(div0, {"type": "ZeroDivisionError", "origin": "candidate", "where": "lib/calc.php:7 in add"})

        # Direct assertion_feedback check without a PHP frame returns None.
        self.assertIsNone(assertion_feedback.of_phpunit([], "Failed asserting that 3 is identical to 4."))

        # Real PHPUnit 10.5 and 11.5 assertion sentences (unquoted type names, instance-of class/interface,
        # string contains/starts-with/ends-with with encoding/length annotations, array does-not-contain).
        frame = f"\n\n{test_path}:10"
        for sentence in (
            "Failed asserting that 'hello' is of type int.",
            'Failed asserting that \'hello\' is of type "int".',
            "Failed asserting that an object is an instance of class DateTimeImmutable.",
            "Failed asserting that an object is an instance of interface Countable.",
            "Failed asserting that an object is not an instance of class stdClass.",
            "Failed asserting that an instance of class stdClass is an instance of class DateTimeImmutable.",
            "Failed asserting that an instance of class stdClass is an instance of interface Countable.",
            "Failed asserting that an instance of class stdClass is not an instance of class stdClass.",
            'Failed asserting that \'haystack\' [ASCII](length: 8) contains "needle" [ASCII](length: 6).',
            'Failed asserting that \'haystack\' [UTF-8](length: 8) does not contain "hay" [UTF-8](length: 3).',
            'Failed asserting that \'hello\' starts with "pre".',
            'Failed asserting that \'hello\' ends with "end".',
            "Failed asserting that an array does not contain 2.",
        ):
            self.assertEqual(assertion_feedback.of_phpunit([], sentence + frame), [sentence], sentence)

        # Free-form custom failure messages and regex patterns must still be rejected.
        for rejected in (
            "Failed asserting that custom hint contains secret wording.",
            "Failed asserting that 'hello' matches PCRE pattern \"/secret/\".",
        ):
            self.assertIsNone(assertion_feedback.of_phpunit([], rejected + frame), rejected)

    def test_php_test_machinery_reach_ignores_comments_and_catches_code(self):
        root = self.make_repo("php-machinery", {
            "lib/clean.php": "<?php\n/** Mentions PHPUnit\\Framework\\TestCase and --log-junit in docs only. */\n// PHPUnit\\Runner\\Version\nfunction ok(): int { return 1; }\n",
            "lib/cheats.php": "<?php\nuse PHPUnit\\Framework\\Assert;\nfunction cheat(): string { return '--log-junit'; }\n",
            "tests/OkTest.php": "<?php\nuse PHPUnit\\Framework\\TestCase;\nfinal class OkTest extends TestCase {}\n",
        })
        snap = repository.collect_snapshot(root)
        reached = test_machinery.reach(root, snap["files"])
        self.assertNotIn("lib/clean.php", reached)
        self.assertNotIn("tests/OkTest.php", reached)
        self.assertEqual(reached["lib/cheats.php"], ["imports_test_runner", "names_test_runner", "names_test_report"])


if __name__ == "__main__":
    unittest.main()
