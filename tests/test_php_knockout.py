# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native PHP function/method knockouts (php_knockout) and validity integration."""

import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from nanolize import ecosystems, leaf_test_validity, php_knockout

PHP_BIN = shutil.which("php")


class PhpKnockoutUnitTests(unittest.TestCase):
    def test_is_source_and_among(self):
        self.assertTrue(php_knockout.is_source("lib/calc.php"))
        self.assertFalse(php_knockout.is_source("lib/calc.PHP"))
        self.assertFalse(php_knockout.is_source(".php"))
        self.assertFalse(php_knockout.is_source("lib/.php"))
        self.assertTrue(php_knockout.among(["README.md", "lib/calc.php"]))
        self.assertFalse(php_knockout.among(["README.md", "lib/calc.py"]))

    def test_knocks_functions_methods_closures_arrows_and_skips_abstract_declarations(self):
        code = """<?php
declare(strict_types=1);

namespace Acme\\Demo;

use function array_map;

interface Greeter
{
    public function greet(string $name): string;
}

abstract class BaseCalc
{
    abstract public function hidden(): int;

    #[\\Override]
    public static function add(int $a, int $b): int
    {
        $fn = fn(int $x): int => $x + 1;
        $closure = function (int $y) use ($a): int {
            return $a + $y;
        };
        return $closure($fn($b));
    }

    public function &getRef(array &$items, int $i): mixed
    {
        return $items[$i];
    }

    public function gen(): \\Generator
    {
        yield 1;
        yield 2;
    }

    public function dnf((Greeter&\\Countable)|null $x): ?string
    {
        $doc = <<<'TXT'
            not a function() { }
            TXT;
        $s = "interp {$x?->greet('a')}";
        return $doc . $s . Greeter::class;
    }
}

function topHelper(int $n): int
{
    return $n * 2;
}
"""
        res = php_knockout.knock(code, "lib/calc.php", guarded=True)
        # 4 concrete methods + 1 arrow + 1 closure + 1 top function = 7 concrete bodies
        self.assertEqual(res["bodies"], 7)
        self.assertIn("lib/calc.php:Acme\\Demo\\Greeter::greet (declaration)", res["unreplaced"])
        self.assertIn("lib/calc.php:Acme\\Demo\\BaseCalc::hidden (declaration)", res["unreplaced"])
        self.assertEqual(len(res["text"].splitlines()), len(code.splitlines()))
        self.assertIn("nanolize knockout", res["text"])

        plain = php_knockout.knock(code, "lib/calc.php", guarded=False)
        self.assertEqual(plain["bodies"], 7)
        self.assertNotIn(php_knockout.LOAD_GLOBAL, plain["text"])

    def test_handles_unterminated_and_unbalanced_php(self):
        bad_str = "<?php\nfunction f() { return 'unterminated; }\n"
        r1 = php_knockout.knock(bad_str, "lib/bad.php")
        self.assertEqual(r1["bodies"], 0)
        self.assertEqual(r1["text"], bad_str)
        self.assertEqual(r1["unreplaced"], ["lib/bad.php (cannot be read)"])

        bad_brace = "<?php\nfunction f() { return 1;\n"
        r2 = php_knockout.knock(bad_brace, "lib/bad2.php")
        self.assertEqual(r2["bodies"], 0)
        self.assertEqual(r2["unreplaced"], ["lib/bad2.php (cannot be read)"])

    def test_nested_arrow_and_braced_namespace_and_comments(self):
        code = """<?php
namespace Foo {
    class Bar {
        public function make(): callable {
            // comment closing check
            # hash comment (not attribute)
            return fn(int $x) => fn(int $y) => $x + $y;
        }
    }
}
"""
        res = php_knockout.knock(code, "lib/bar.php", guarded=True)
        self.assertEqual(res["bodies"], 3)
        self.assertEqual(php_knockout.mark(code, "lib/bar.php"), code)  # braced namespace not wrapped

    def test_mark_skips_pure_declarations_and_wraps_top_level_exec(self):
        pure = "<?php\ndeclare(strict_types=1);\nnamespace A;\nuse B\\C;\nclass X { public function f(): int { return 1; } }\n"
        self.assertEqual(php_knockout.mark(pure, "lib/x.php"), pure)

        cfg = "<?php\ndeclare(strict_types=1);\nreturn ['answer' => helper()];\n"
        marked = php_knockout.mark(cfg, "config.php")
        self.assertIn(php_knockout.LOAD_GLOBAL, marked)
        self.assertIn("try {", marked)
        self.assertIn("finally {", marked)

    def test_index_places_reads_codegraph_db(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "codegraph.db"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE files (path TEXT, errors TEXT)")
            con.execute("CREATE TABLE nodes (file_path TEXT, start_line INT, start_column INT, qualified_name TEXT, kind TEXT)")
            con.execute("INSERT INTO files VALUES ('lib/a.php', '[]'), ('lib/bad.php', '[\"parse\"]')")
            con.execute("INSERT INTO nodes VALUES ('lib/a.php', 3, 4, 'Acme::A::run', 'method')")
            con.execute("INSERT INTO nodes VALUES ('lib/a.php', 2, 0, 'Acme::A', 'class')")
            con.commit()
            con.close()

            places = php_knockout.index_places(db, ["lib/a.php", "lib/bad.php", "lib/missing.php"])
            self.assertEqual(places, {"lib/a.php": [(3, 4, "Acme::A::run")]})

            src = "<?php\nclass A {\n    public function run(): int { return (fn($x) => $x + 1)(2); }\n}\n"
            res = php_knockout.knock(src, "lib/a.php", places=places["lib/a.php"])
            self.assertEqual(res["bodies"], 2)
            self.assertEqual(res["reader"], 1)  # extra arrow function placed by scanner beyond codegraph

    def test_plain_program_and_kill_kind(self):
        self.assertTrue(php_knockout.plain_program(["/usr/local/bin/php", "bin/run.php"]))
        self.assertFalse(php_knockout.plain_program(["/usr/local/bin/php", "vendor/bin/phpunit", "tests/FooTest.php"]))
        self.assertFalse(php_knockout.plain_program(["phpunit", "tests/FooTest.php"]))

        self.assertEqual(php_knockout.kill_kind("Error: something else", False, True), "unknown")
        self.assertEqual(php_knockout.kill_kind("Error: nanolize knockout", True, False), "import")
        self.assertEqual(
            php_knockout.kill_kind("ERRORS!\nTests: 2, Assertions: 1, Errors: 1.\nError: nanolize knockout", False, False),
            "behavior",
        )
        self.assertEqual(php_knockout.kill_kind("Fatal error: Uncaught Error: nanolize knockout", False, True), "behavior")
        self.assertEqual(php_knockout.kill_kind("Fatal error: Uncaught Error: nanolize knockout", False, False), "unknown")

    @unittest.skipUnless(PHP_BIN, "php CLI not installed")
    def test_real_php_execution_guarded_vs_plain(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "leaf.php").write_text(
                "<?php\ndeclare(strict_types=1);\n"
                "class Calc {\n"
                "    public static function add(int $a, int $b): int { return $a + $b; }\n"
                "    public static function mapper(): callable { return fn(int $x): int => $x * 2; }\n"
                "    public static function gen(): \\Generator { yield 10; }\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "bootstrap.php").write_text(
                "<?php\ndeclare(strict_types=1);\n"
                "require_once __DIR__ . '/leaf.php';\n"
                "$GLOBALS['boot_val'] = Calc::add(2, 3);\n"
                "return ['loaded' => $GLOBALS['boot_val']];\n",
                encoding="utf-8",
            )
            (root / "runner.php").write_text(
                "<?php\n"
                "$cfg = require __DIR__ . '/bootstrap.php';\n"
                "echo 'BOOT=' . $cfg['loaded'] . \"\\n\";\n"
                "try { Calc::add(1, 1); echo 'ADD=OK\\n'; } catch (\\Error $e) { echo 'ADD=' . $e->getMessage() . \"\\n\"; }\n"
                "try { (Calc::mapper())(5); echo 'MAP=OK\\n'; } catch (\\Error $e) { echo 'MAP=' . $e->getMessage() . \"\\n\"; }\n"
                "try { foreach (Calc::gen() as $v) {} echo 'GEN=OK\\n'; } catch (\\Error $e) { echo 'GEN=' . $e->getMessage() . \"\\n\"; }\n",
                encoding="utf-8",
            )
            bodies = php_knockout.knock_out(root, ["leaf.php"], beside=["bootstrap.php"], guarded=True)
            self.assertEqual(bodies, 4)
            # Syntax check both rewritten files
            for f in ("leaf.php", "bootstrap.php"):
                lint = subprocess.run([PHP_BIN, "-l", str(root / f)], capture_output=True, text=True)
                self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)
            run = subprocess.run([PHP_BIN, str(root / "runner.php")], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            # Top-level bootstrap call ran as written (BOOT=5), runtime calls threw nanolize knockout!
            self.assertIn("BOOT=5", run.stdout)
            self.assertIn("ADD=nanolize knockout", run.stdout)
            self.assertIn("MAP=nanolize knockout", run.stdout)
            self.assertIn("GEN=nanolize knockout", run.stdout)

    def test_leaf_test_validity_php_leaves_and_knockout_sources(self):
        plan = {
            "capabilities": [
                {"id": "core", "files": ["lib/core.php", "lib/shared.php"]},
                {"id": "extra", "files": ["lib/extra.php", "lib/shared.php"]},
                {"id": "shared_only", "files": ["lib/shared.php"]},
            ],
            "selection": {"kept": ["core", "extra", "shared_only"]},
            "inventory": {"lib/core.php": {}, "lib/extra.php": {}, "lib/shared.php": {}},
            "checks": {"retained": []},
            "manifest": {"capabilities": [], "checks": []},
        }
        self.assertEqual(leaf_test_validity.php_leaves(plan), frozenset({"core", "extra", "shared_only"}))
        self.assertTrue(leaf_test_validity.php_knocked(plan))
        sources = leaf_test_validity.knockout_sources(plan, Path("."), node=True)
        self.assertEqual(list(sources["core"]), ["lib/core.php"])
        self.assertEqual(sorted(sources["core"].beside), ["lib/extra.php", "lib/shared.php"])
        self.assertEqual(list(sources["shared_only"]), [])
        self.assertEqual(leaf_test_validity._no_source(plan, "shared_only"), leaf_test_validity.NO_EXCLUSIVE)
        self.assertTrue(ecosystems.knockable(["lib/core.php"]))

    def test_grouped_use_ternary_nested_arrows_and_attributed_methods(self):
        # 1. Grouped `use Ns\{A, B};` must not corrupt syntax under mark() or knock(guarded=True)
        grouped_only = (
            "<?php\n"
            "namespace App;\n"
            "use App\\Sub\\{A, B};\n"
            "class Service { public function run(): int { return 1; } }\n"
        )
        self.assertEqual(php_knockout.mark(grouped_only, "src/Service.php"), grouped_only)
        knocked = php_knockout.knock(grouped_only, "src/Service.php", guarded=True)
        self.assertEqual(knocked["bodies"], 1)
        self.assertNotIn("}$GLOBALS", knocked["text"])

        # Grouped `use` followed by another `use` and top-level exec statement must still mark the exec statement
        grouped_exec = (
            "<?php\n"
            "namespace App;\n"
            "use App\\Model\\{User, Order};\n"
            "use App\\Util\\Clock;\n"
            "$x = 1;\n"
        )
        marked = php_knockout.mark(grouped_exec, "src/boot.php")
        self.assertIn("try { $x = 1;", marked)

        # 2. Ternary arrow expressions stop cleanly at `:` at ternary depth 0
        ternary_src = (
            "<?php\n"
            "function pick(bool $cond): callable {\n"
            "    return $cond ? fn(int $x): int => $x + 1 : fn(int $x): int => $x + 2;\n"
            "}\n"
        )
        res_t = php_knockout.knock(ternary_src, "src/pick.php", guarded=True)
        self.assertEqual(res_t["bodies"], 3)

        # 3. Leading PHP 8 #[Attribute] lines match codegraph `places` cleanly without undecided
        attr_src = (
            "<?php\n"
            "class Foo {\n"
            "    #[\\Override]\n"
            "    public function bar(): int { return 7; }\n"
            "}\n"
        )
        res_a = php_knockout.knock(attr_src, "src/Foo.php", places=[(3, 4, "Foo::bar")], guarded=True)
        self.assertEqual(res_a["bodies"], 1)
        self.assertEqual(res_a["unreplaced"], [])
        self.assertEqual(res_a["reader"], 0)

        # 4. PHP 8.3 `new readonly class extends Base` is recognized as anonymous
        anon_src = (
            "<?php\n"
            "$obj = new readonly class extends Base {\n"
            "    public function run(): int { return 1; }\n"
            "};\n"
        )
        scanned = php_knockout.scan_functions(anon_src)
        self.assertEqual(len(scanned["functions"]), 1)
        self.assertTrue(scanned["functions"][0]["qualified"].startswith("anonymous@"))

        if PHP_BIN:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                for name, body in (
                    ("service.php", knocked["text"]),
                    ("boot.php", marked),
                    ("pick.php", res_t["text"]),
                ):
                    (root / name).write_text(body, encoding="utf-8")
                    lint = subprocess.run([PHP_BIN, "-l", str(root / name)], capture_output=True, text=True)
                    self.assertEqual(lint.returncode, 0, f"{name}: {lint.stdout}{lint.stderr}")

                # 5. Nested arrow function created during guarded top-level load MUST still throw when invoked in tests
                nested_src = (
                    "<?php\n"
                    "$make = fn(int $x): callable => fn(int $y): int => $x + $y;\n"
                    "$GLOBALS['adder'] = $make(10);\n"
                )
                (root / "nested.php").write_text(nested_src, encoding="utf-8")
                self.assertEqual(php_knockout.knock_out(root, ["nested.php"], guarded=True), 2)
                lint = subprocess.run([PHP_BIN, "-l", str(root / "nested.php")], capture_output=True, text=True)
                self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)
                driver = root / "driver.php"
                driver.write_text(
                    "<?php\nrequire __DIR__ . '/nested.php';\n"
                    "try { echo ($GLOBALS['adder'])(5); } catch (\\Error $e) { echo 'ERR=' . $e->getMessage(); }\n",
                    encoding="utf-8",
                )
                run = subprocess.run([PHP_BIN, str(driver)], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stdout, "ERR=nanolize knockout")


if __name__ == "__main__":
    unittest.main()
