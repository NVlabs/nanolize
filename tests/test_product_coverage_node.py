# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lines of a render's scripts that Node did not run (nanolize.product_coverage_node): what is
read back from records written here by hand, the shapes of a record that must say nothing, and
runs of the real ``node``."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest
from unittest import mock

from nanolize import product_coverage_node


def units(text):
    """The length of a text as Node counts it."""
    return len(text.encode("utf-16-le")) // 2


def span(text, piece, count=1):
    """(start, end, count) of the first place of ``piece`` in ``text``, as a record's range."""
    start = units(text[:text.index(piece)])
    return (start, start + units(piece), count)


def function(name, *ranges):
    return {"functionName": name, "isBlockCoverage": True,
            "ranges": [{"startOffset": start, "endOffset": end, "count": count} for start, end, count in ranges]}


class Scratch(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-coverage-node-test-")
        self.addCleanup(scratch.cleanup)
        self.top = Path(scratch.name).resolve()
        self.tree, self.home = self.top / "tree", self.top / "coverage"
        (self.tree / "src").mkdir(parents=True)
        self.given = product_coverage_node.environment(self.home)
        self.records = Path(self.given["NODE_V8_COVERAGE"])

    def source(self, name, text):
        path = self.tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return text

    def script(self, name, text, *functions, own=1, url=None):
        """One script of a record: its own function over the whole text, then ``functions``."""
        return {"scriptId": "7", "url": url or (self.tree / name).as_uri(),
                "functions": [function("", (0, units(text), own)), *functions]}

    def record(self, name, *scripts):
        (self.records / name).write_text(json.dumps({"result": list(scripts), "timestamp": 1}), encoding="utf-8")

    def read(self, *files, **more):
        return product_coverage_node.read(self.tree, self.home, list(files), **more)


class EnvironmentTests(Scratch):
    def test_the_render_is_given_one_variable_that_names_a_folder_made_for_the_records(self):
        self.assertEqual(self.given, {"NODE_V8_COVERAGE": str(self.home / "data" / "node")})
        self.assertTrue(self.records.is_dir())
        self.assertEqual(product_coverage_node.environment(self.home), self.given)  # a second step of one render
        self.assertFalse(product_coverage_node.recorded(self.home))
        self.assertFalse(product_coverage_node.recorded(self.top / "no-such-place"))
        self.assertEqual(self.read("src/a.js"), {})
        self.assertEqual(product_coverage_node.read(self.tree, self.top / "no-such-place", ["src/a.js"]), {})
        self.record("coverage-1-1-0.json")
        self.assertTrue(product_coverage_node.recorded(self.home))


class ReadTests(Scratch):
    TEXT = ("function used(x) {\n"                    # 1
            "  if (x) {\n"                            # 2: its brace is of the block that never ran, the test ran
            "    return 1;\n"                         # 3
            "  }\n"                                   # 4
            "  \n"                                    # 5: white space alone
            "  return 2;\n"                           # 6
            "}\n"                                     # 7
            "function never(y) {\n"                   # 8
            "  // a comment\n"                        # 9
            "  const inner = function named() {\n"    # 10
            "    return y;\n"                         # 11
            "  };\n"                                  # 12
            "}\n"                                     # 13
            "call(() => {\n"                          # 14
            "  later();\n"                            # 15
            "});\n"                                   # 16
            "  function tail() {}\n"                  # 17: the white space before it is the script's own, which ran
            "used(0);\n")                             # 18

    def functions(self, text=None):
        text = text or self.TEXT
        return [function("used", span(text, text[:text.index("function never") - 1]),
                         span(text, "{\n    return 1;\n  }", 0)),
                function("never", span(text, "function never(y) {\n  // a comment\n  const inner = function named() {\n"
                                             "    return y;\n  };\n}", 0)),
                function("named", span(text, "function named() {\n    return y;\n  }", 0)),
                function("", span(text, "() => {\n  later();\n}", 0)),
                function("tail", span(text, "function tail() {}", 0))]

    def test_the_innermost_range_decides_and_a_line_ran_where_any_code_of_it_ran(self):
        text = self.source("src/draw.js", self.TEXT)
        self.record("coverage-1-1-0.json", self.script("src/draw.js", text, *self.functions()))
        self.assertEqual(self.read("src/draw.js"), {"src/draw.js": {
            "functions": [{"name": "never", "line": 8}, {"name": "named", "line": 10}, {"name": "tail", "line": 17}],
            "never": {3, 4, 8, 9, 10, 11, 12, 13, 15, 17}, "ran": {1, 2, 6, 7, 14, 16, 18},
            # every function that never ran, named or not; the one within another is not told again
            "whole": [(8, 13), (14, 16), (17, 17)]}})

    def test_the_order_a_record_lists_its_ranges_in_decides_nothing(self):
        text = self.source("src/draw.js", self.TEXT)
        listed = self.functions()
        backwards = dict(self.script("src/draw.js", text), functions=[*reversed(listed), function("", (0, units(text), 1))])
        self.record("coverage-1-1-0.json", backwards)
        self.assertEqual(self.read("src/draw.js")["src/draw.js"]["never"], {3, 4, 8, 9, 10, 11, 12, 13, 15, 17})
        # Of two ranges that are the same the one that ran decides, whichever is listed first (V8 gives the two
        # functions it makes of a class's static and other fields one range).
        text = self.source("src/same.js", "function twice() {}\ntwice();\n")
        own = span(text, "function twice() {}")
        for ranges in ((own, own[:2] + (0,)), (own[:2] + (0,), own)):
            self.record("coverage-1-1-0.json", self.script("src/same.js", text, function("twice", *ranges)))
            self.assertEqual(self.read("src/same.js"), {"src/same.js": {"functions": [], "never": set(), "ran": {1, 2},
                                                                        "whole": []}})

    def test_a_function_never_ran_where_no_process_ran_it_and_nothing_within_it_ran(self):
        text = self.source("src/f.js", "function outer() {\n  function inner() {}\n  more();\n}\nlater();\n")
        outer, inner = span(text, text[:text.index("later") - 1], 0), span(text, "function inner() {}", 0)
        self.record("coverage-1-1-0.json", self.script("src/f.js", text, function("outer", outer), function("inner", inner)))
        told = {"functions": [{"name": "outer", "line": 1}, {"name": "inner", "line": 2}], "never": {1, 2, 3, 4}, "ran": {5},
                "whole": [(1, 4)]}
        self.assertEqual(self.read("src/f.js"), {"src/f.js": told})
        # Another process ran it, and what it recorded leaves no character of it as one that ran (two blocks
        # that never ran take all of it): it is still no function that never ran.
        half = outer[0] + 9
        self.record("coverage-2-1-0.json", self.script("src/f.js", text, function(
            "outer", outer[:2] + (4,), (outer[0], half, 0), (half, outer[1], 0)), function("inner", inner)))
        self.assertEqual(self.read("src/f.js"), {"src/f.js": dict(told, functions=[{"name": "inner", "line": 2}],
                                                                  whole=[(2, 2)])})
        # A record in which a function never ran and one within it did: the outer one is not told.
        self.record("coverage-2-1-0.json", self.script("src/f.js", text, function("outer", outer),
                                                        function("inner", inner[:2] + (1,))))
        self.assertEqual(self.read("src/f.js"), {"src/f.js": {"functions": [], "never": {1, 3, 4}, "ran": {2, 5}, "whole": []}})

    def test_a_line_ran_where_any_process_ran_it_and_a_function_where_any_process_did(self):
        text = self.source("src/lib.js", "function pick(flag) {\n  if (flag) {\n    return 'one';\n  } else {\n"
                                         "    return 'other';\n  }\n}\nfunction idle() {}\nfunction once() {}\n")
        pick = span(text, text[:text.index("function idle") - 1])
        first = self.script("src/lib.js", text, function("pick", pick, span(text, "{\n    return 'one';\n  }", 0)),
                            function("idle", span(text, "function idle() {}", 0)),
                            function("once", span(text, "function once() {}", 0)))
        second = self.script("src/lib.js", text, function("pick", pick, span(text, " else {\n    return 'other';\n  }", 0)),
                             function("idle", span(text, "function idle() {}", 0)),
                             function("once", span(text, "function once() {}", 3)))
        other = self.script("src/other.js", self.source("src/other.js", "1;\n"))
        self.record("coverage-1-1-0.json", first, other)
        self.assertEqual(self.read("src/lib.js")["src/lib.js"]["never"], {3, 8, 9})
        self.record("coverage-2-1-0.json", second)
        self.record("coverage-3-1-0.json", other)  # a process that did not load the script says nothing of it
        self.assertEqual(self.read("src/lib.js", "src/other.js", "src/absent.js"), {
            "src/lib.js": {"functions": [{"name": "idle", "line": 8}], "never": {8}, "ran": {1, 2, 3, 4, 5, 6, 7, 9},
                           "whole": [(8, 8)]},
            "src/other.js": {"functions": [], "never": set(), "ran": {1}, "whole": []}})

    def test_offsets_count_the_units_of_utf_16_and_a_byte_order_mark_may_be_taken_off(self):
        text = self.source("src/text.js", "// é 你好 😀\nfunction f() { return '😀'; }\nfunction g() {}\nf();\n")
        self.assertEqual(units(text), len(text) + 2)  # the two that are outside the basic plane
        self.record("coverage-1-1-0.json", self.script(
            "src/text.js", text, function("f", span(text, "function f() { return '😀'; }")),
            function("g", span(text, "function g() {}", 0))))
        self.assertEqual(self.read("src/text.js"), {"src/text.js": {
            "functions": [{"name": "g", "line": 3}], "never": {3}, "ran": {1, 2, 4}, "whole": [(3, 3)]}})
        # A CommonJS file keeps its mark in the text Node compiles; an ES module's is taken off, and its offsets
        # begin after it.
        text = self.source("src/mark.js", "\ufefffunction a() {}\na;\n")
        # (The mark is white space to Node: the first line holds no code but the function's, which never ran.)
        expected = {"src/mark.js": {"functions": [{"name": "a", "line": 1}], "never": {1}, "ran": {2}, "whole": [(1, 1)]}}
        self.record("coverage-1-1-0.json", self.script("src/mark.js", text, function("a", span(text, "function a() {}", 0))))
        self.assertEqual(self.read("src/mark.js"), expected)
        bare = text[1:]
        self.record("coverage-1-1-0.json", self.script("src/mark.js", bare, function("a", span(bare, "function a() {}", 0))))
        self.assertEqual(self.read("src/mark.js"), expected)
        # Carriage returns are white space and no line ends at one.
        text = self.source("src/dos.js", "a();\r\n\r\nfunction n() {\r\n  x;\r\n}\r\n")
        self.record("coverage-1-1-0.json", self.script(
            "src/dos.js", text, function("n", span(text, "function n() {\r\n  x;\r\n}", 0))))
        self.assertEqual(self.read("src/dos.js"), {"src/dos.js": {
            "functions": [{"name": "n", "line": 3}], "never": {3, 4, 5}, "ran": {1}, "whole": [(3, 5)]}})

    def test_a_record_that_is_not_of_the_file_s_text_says_nothing_of_the_file(self):
        text = self.source("src/a.js", "function a() {}\nlater();\n")
        idle = function("a", span(text, "function a() {}", 0))
        good = self.script("src/good.js", self.source("src/good.js", "1;\n"))
        for other in (text + "more();\n", text[:-1], "\ufeff" + text + " ", ""):
            # the file was changed since, or a loader compiled another text under its name
            self.record("coverage-1-1-0.json", self.script("src/a.js", other, idle), good)
            self.assertEqual(sorted(self.read("src/a.js", "src/good.js")), ["src/good.js"], repr(other))
        # No range of the script's own: the text Node compiled is not known to be the file's.
        self.record("coverage-1-1-0.json", dict(self.script("src/a.js", text), functions=[idle]), good)
        self.assertEqual(sorted(self.read("src/a.js", "src/good.js")), ["src/good.js"])
        # And what one process recorded that way is not made good by another: its part is not known.
        self.record("coverage-2-1-0.json", self.script("src/a.js", text, idle))
        self.assertEqual(sorted(self.read("src/a.js", "src/good.js")), ["src/good.js"])
        self.record("coverage-1-1-0.json", good)
        self.assertEqual(sorted(self.read("src/a.js", "src/good.js")), ["src/a.js", "src/good.js"])

    def test_only_the_scripts_of_the_tree_that_were_asked_for_are_answered_for(self):
        text = "function ghost() {}\n"
        ghost = function("ghost", span(text, "function ghost() {}", 0))
        beside = self.top / "eert"  # a folder beside the tree whose path is as long as the tree's
        (beside / "src").mkdir(parents=True)
        (beside / "src" / "a.js").write_text(text, encoding="utf-8")
        for name in ("src/a.js", "src/asked.js", "src/not asked.js", "a b/c é.mjs", "notes.txt", "src/real.cjs"):
            self.source(name, text)
        (self.tree / "alias").symlink_to(self.tree / "src")
        (self.tree / "src" / "out.js").symlink_to(beside / "src" / "a.js")
        there = (self.tree / "src" / "a.js").as_uri()
        urls = {
            "node:internal/modules/cjs/loader": None, "": None, "evalmachine.<anonymous>": None,
            str(self.tree / "src" / "a.js"): None,                      # a name a program gave its own text
            "https://example.com/src/a.js": None, "file://elsewhere" + str(self.tree / "src" / "a.js"): None,
            (beside / "src" / "a.js").as_uri(): None,
            self.tree.as_uri() + "/../eert/src/a.js": None,
            self.tree.as_uri() + "/src/out.js": None,                  # a link out of the tree
            "file:///%00": None, "file:///": None, self.tree.as_uri(): None,
            self.tree.as_uri() + "/src/asked.js": "src/asked.js",
            self.tree.as_uri() + "/src/not%20asked.js": None,
            self.tree.as_uri() + "/a%20b/c%20%C3%A9.mjs?v=2#part": "a b/c é.mjs",   # as an import by URL names it
            self.tree.as_uri() + "/notes.txt": None,                    # no script by its name
            self.tree.as_uri() + "/alias/real.cjs": "src/real.cjs",     # a link within the tree: the file it leads to
        }
        self.assertNotIn(there, urls)
        # (Node's own modules and the like are not looked into: what a record says of them may have any shape.)
        self.record("coverage-1-1-0.json", *({"url": url, "functions": 7} if not url or url[0] in "ne"
                                             else self.script("x", text, ghost, url=url) for url in urls))
        asked = ["src/a.js", "src/asked.js", "a b/c é.mjs", "notes.txt", "src/real.cjs", "src/out.js", "alias/real.cjs"]
        found = self.read(*asked)
        self.assertEqual(sorted(found), sorted(filter(None, urls.values())))
        self.assertEqual(found["a b/c é.mjs"], {"functions": [{"name": "ghost", "line": 1}], "never": {1}, "ran": set(),
                                                "whole": [(1, 1)]})

    def good(self):
        text = self.source("src/good.js", "function idle() {}\nlater();\n")
        return self.script("src/good.js", text, function("idle", span(text, "function idle() {}", 0)))

    def test_where_a_record_cannot_be_read_nothing_is_said_of_any_script(self):
        # The records are the render's: code of the project wrote them, and they are read outside its sandbox.
        self.record("coverage-1-1-0.json", self.good())
        whole = self.read("src/good.js")
        self.assertEqual(sorted(whole), ["src/good.js"])
        elsewhere = self.top / "elsewhere.json"
        shutil.copy(self.records / "coverage-1-1-0.json", elsewhere)
        extra = self.records / "coverage-2-1-0.json"

        def silent(why):
            self.assertEqual(self.read("src/good.js"), {}, why)
            if extra.is_dir() and not extra.is_symlink():
                extra.rmdir()
            else:
                extra.unlink()
            self.assertEqual(self.read("src/good.js"), whole, why)

        extra.symlink_to(elsewhere)  # a link is not followed, whatever it leads to
        silent("a link")
        extra.mkdir()
        silent("a folder")
        # A pipe that holds a record whole: it is no file, and what stands in it is not taken.
        os.mkfifo(extra)
        kept = os.open(extra, os.O_RDONLY | os.O_NONBLOCK)
        self.addCleanup(os.close, kept)
        writer = os.open(extra, os.O_WRONLY | os.O_NONBLOCK)
        os.write(writer, elsewhere.read_bytes())
        os.close(writer)
        silent("a pipe")
        extra.write_bytes(elsewhere.read_bytes()[:-9])  # a process that was ended while it wrote
        silent("cut off")
        for text in ("", "not json", "null", "[]", "7", '{"result": {}}', '{"result": [7]}', '{"result": [{"url": 5}]}',
                     '{"result": [{"functions": []}]}', '{"timestamp": 1}', "[" * 100000 + "]" * 100000,
                     '{"result": [], "timestamp": %s}' % ("9" * 5000), b"\xff\xfe\x00".decode("latin-1")):
            extra.write_bytes(text.encode("latin-1"))
            silent(text[:40])
        extra.write_bytes(elsewhere.read_bytes() + b" " * 4096)
        self.assertEqual(self.read("src/good.js"), whole)
        with mock.patch.object(product_coverage_node, "MAX_RECORD_BYTES", extra.stat().st_size - 1):
            self.assertEqual(self.read("src/good.js"), {})  # larger than is read
        with mock.patch.object(product_coverage_node, "MAX_RECORD_BYTES", extra.stat().st_size):
            self.assertEqual(self.read("src/good.js"), whole)
        with mock.patch.object(product_coverage_node, "MAX_RECORDS", 1):
            self.assertEqual(self.read("src/good.js"), {})  # more than are read
        with mock.patch.object(product_coverage_node, "MAX_RECORDS", 2):
            self.assertEqual(self.read("src/good.js"), whole)
        extra.unlink()
        # The place of the records itself: a link in its stead is not followed.
        moved = self.top / "moved"
        self.records.rename(moved)
        self.records.symlink_to(moved)
        self.assertEqual(self.read("src/good.js"), {})

    def test_what_is_not_node_s_shape_of_one_script_says_nothing_of_that_script_alone(self):
        text = self.source("src/bad.js", "function a() {}\nlater();\n")
        size, own = units(text), function("", (0, units(text), 1))

        def ranges(*held):
            return [own, {"functionName": "a", "ranges": [dict(zip(("startOffset", "endOffset", "count"), one)) for one in held]}]

        shapes = [None, {}, "functions", 7, [7], [None], [own, {}], [own, {"ranges": []}], [own, {"ranges": {}}],
                  [own, {"ranges": [7]}], [own, {"ranges": [[0, 5, 1]]}], ranges((0, 5)), ranges((0,)), ranges(()),
                  ranges((0.0, 5, 0)), ranges((0, 5.5, 0)), ranges((0, 5, 0.0)), ranges((False, 5, 0)), ranges((0, True, 0)),
                  ranges((0, 5, False)), ranges(("0", "5", "0")), ranges((None, 5, 0)), ranges((0, 5, None)),
                  ranges((-1, 5, 0)), ranges((0, 5, -1)), ranges((9, 5, 0)), ranges((0, size + 1, 0)), ranges((0, 10 ** 30, 0)),
                  ranges((0, 5, 0), (3, 9, 1)),                          # two ranges that cross
                  ranges((0, 15, 1), (3, 9, 0), (5, 12, 1)),
                  [function("", (0, size, 1), (2, size + 3, 0))], [function("", (1, size, 1))], []]
        for number, shape in enumerate(shapes):
            self.record("coverage-1-1-0.json", dict(self.script("src/bad.js", text), functions=shape), self.good())
            self.assertEqual(sorted(self.read("src/bad.js", "src/good.js")), ["src/good.js"], (number, shape))
        for word in ("1e999", "-1e999", "NaN", "Infinity", "1.5e3", '"5"', "null", "{}", "[5]"):  # as JSON has them
            raw = json.dumps({"result": [dict(self.script("src/bad.js", text), functions=ranges((0, "@", 0))), self.good()]})
            (self.records / "coverage-1-1-0.json").write_text(raw.replace('"@"', word), encoding="utf-8")
            self.assertEqual(sorted(self.read("src/bad.js", "src/good.js")), ["src/good.js"], word)
        # What is not asked of a range is of no weight: a name that is no text is no name.
        self.record("coverage-1-1-0.json", dict(self.script("src/bad.js", text), functions=[
            own, {"functionName": 7, "ranges": [{"startOffset": 0, "endOffset": 15, "count": 0, "more": [1]}], "is": "new"}]))
        self.assertEqual(self.read("src/bad.js"), {"src/bad.js": {"functions": [], "never": {1}, "ran": {2}, "whole": [(1, 1)]}})

    def test_nothing_is_told_of_what_the_function_v8_makes_of_a_class_s_fields_alone_holds(self):
        text = self.source("src/shape.js", "class Never extends base() {\n  field = 1;\n  static only() { return 5; }\n"
                                           "  static { count(); }\n  method() {}\n  other = 3;\n}\nNever.only();\n")
        body = span(text, text[text.index("{"):text.index("Never.only") - 1], 0)
        method = function("method", span(text, "method() {}", 0))
        only = function("only", span(text, "only() { return 5; }", 2))
        expected = {"src/shape.js": {"functions": [{"name": "method", "line": 5}], "never": {5}, "ran": {1, 3, 8},
                                     "whole": [(5, 5)]}}
        # As Node 22 has it: both functions have the extent of the class's body; no object was made, and the
        # static block ran. Of two ranges that are the same the one that ran decides: the whole body ran.
        self.record("coverage-1-1-0.json", self.script("src/shape.js", text, function("<static_initializer>", body[:2] + (1,)),
                                                        function("<instance_members_initializer>", body), only, method))
        self.assertEqual(self.read("src/shape.js"), {"src/shape.js": dict(expected["src/shape.js"], ran={1, 2, 3, 4, 6, 7, 8})})
        # As Node 18 and 20 have it: the whole class, with the class it extends, which ran when the class was made.
        # The lines of the fields and of the class's first and last are neither lines that ran nor lines that never did.
        whole = span(text, text[:text.index("Never.only") - 1], 0)
        self.record("coverage-1-1-0.json", self.script("src/shape.js", text, function("<instance_members_initializer>", whole),
                                                        function("<static_initializer>", span(text, "static { count(); }")), only,
                                                        method))
        self.assertEqual(self.read("src/shape.js"), {"src/shape.js": dict(expected["src/shape.js"], ran={3, 4, 8})})
        # Where an object was made, the function ran, and a part of it that did not is told as any other.
        self.record("coverage-1-1-0.json", self.script("src/shape.js", text, function(
            "<instance_members_initializer>", body[:2] + (1,), span(text, "other = 3;", 0)), only, method))
        self.assertEqual(self.read("src/shape.js"), {"src/shape.js": dict(expected["src/shape.js"], never={5, 6},
                                                                          ran={1, 2, 3, 4, 7, 8})})

    def test_nothing_is_told_of_a_method_whose_name_is_worked_out(self):
        # Its range begins at the name, and the name ran when the class or the object was made.
        text = self.source("src/keys.js", "const o = { // 😀😀\n  [key()]() {},\n  get [key()]() { return 1; },\n"
                                          "  async *[key()]() {},\n  plain([first]) {},\n  arrow: ([first]) => first[0],\n};\n"
                                          "class K {\n  [key()]() {\n    body();\n  }\n}\n")
        pieces = ("[key()]() {}", "get [key()]() { return 1; }", "async *[key()]() {}", "plain([first]) {}",
                  "([first]) => first[0]", "[key()]() {\n    body();\n  }")
        self.record("coverage-1-1-0.json", self.script("src/keys.js", text, *(function("o", span(text, piece, 0))
                                                                              for piece in pieces)))
        # (The lines of the object end in a comma, which is the script's own; those of the class's method are
        # neither lines that ran nor lines that never ran.)
        self.assertEqual(self.read("src/keys.js"), {"src/keys.js": {
            "functions": [{"name": "o", "line": 5}, {"name": "o", "line": 6}], "never": set(),
            "ran": {1, 2, 3, 4, 5, 6, 7, 8, 12}, "whole": [(5, 5), (6, 6)]}})

    def test_the_script_s_own_function_and_the_ones_v8_makes_or_misnames_are_not_named(self):
        text = self.source("src/names.js", "const f = function () {};\nconst g = () => {}, h = () => {};\n"
                                           "class Made { field = 1; }\nnew Made();\n")
        self.record("coverage-1-1-0.json", self.script(
            "src/names.js", text, function("", span(text, "function () {}", 0)),
            function("a\nb", span(text, "() => {}", 0)), function("h" * 201, span(text, "() => {};", 0)[:1] + (
                span(text, "() => {};", 0)[1] - 1, 0)),
            function("<instance_members_initializer>", span(text, "{ field = 1; }"), span(text, "= 1", 0))))
        self.assertEqual(self.read("src/names.js"), {"src/names.js": {
            "functions": [], "never": set(), "ran": {1, 2, 3, 4}, "whole": [(1, 1), (2, 2)]}})
        # A script that was compiled and never ran: its lines say so; its own function has no name and no extent
        # to show, and the functions in it are told.
        text = self.source("src/idle.js", "const list = [1];\nfunction a() {}\nfunction b() {}\nlater();\n")
        self.record("coverage-1-1-0.json", self.script("src/idle.js", text, function("a", span(text, "function a() {}", 0)),
                                                        function("b", span(text, "function b() {}", 0)), own=0))
        self.assertEqual(self.read("src/idle.js"), {"src/idle.js": {
            "functions": [{"name": "a", "line": 2}, {"name": "b", "line": 3}], "never": {1, 2, 3, 4}, "ran": set(),
            "whole": [(2, 2), (3, 3)]}})

    def test_nothing_is_said_of_a_script_that_is_too_large_or_no_file(self):
        self.record("coverage-1-1-0.json", self.good())
        size = (self.tree / "src" / "good.js").stat().st_size
        with mock.patch.object(product_coverage_node, "MAX_SCRIPT_BYTES", size - 1):
            self.assertEqual(self.read("src/good.js"), {})
        with mock.patch.object(product_coverage_node, "MAX_SCRIPT_BYTES", size):
            self.assertEqual(sorted(self.read("src/good.js")), ["src/good.js"])
        (self.tree / "src" / "good.js").unlink()  # the render took it away again
        self.assertEqual(self.read("src/good.js"), {})

    def test_the_reading_ends_with_the_time_it_is_given(self):
        self.record("coverage-1-1-0.json", self.good())
        self.record("coverage-2-1-0.json", self.good())

        def reading(deadline):
            """read with a clock of the test's own, which every look at it moves on by ten seconds: (the answer
            or the error, the times the clock was looked at)."""
            clock = [1000.0]

            def monotonic():
                clock[0] += 10
                return clock[0]

            with mock.patch.object(product_coverage_node, "time", types.SimpleNamespace(monotonic=monotonic)):
                try:
                    return sorted(self.read("src/good.js", **({} if deadline is None else {"deadline": deadline}))), clock[0]
                except TimeoutError as error:
                    return type(error), clock[0]

        self.assertEqual(reading(None), (["src/good.js"], 1000.0))
        self.assertEqual(reading(5000.0), (["src/good.js"], 1030.0))  # before each record and before each file's answer
        self.assertEqual(reading(1030.0), (TimeoutError, 1030.0))     # half a reading is no hint: an error, no answer
        self.assertEqual(reading(1020.0), (TimeoutError, 1020.0))     # no record is opened when the time is over
        self.assertEqual(reading(999.0), (TimeoutError, 1010.0))


ZOO = r'''
const hits = new Set(); const H = (line) => { hits.add(line); return true; };
function plain(a) { H(@);
  if (a) { H(@);
    return 1;
  } else { H(@);
    return 2;
  }
}
const arrows = [(x) => H(@) && x, (x) => { H(@);
  return x; }, async (x) => { H(@); await null; H(@);
  return x; }];
function* gen() { H(@);
  yield 1; H(@);
  yield 2; H(@);
}
class Shape { size = (H(@), 1);
  static kind = (H(@), 'k');
  static { H(@); }
  constructor() { H(@); }
  area() { H(@); return this.size; }
  unused() { H(@); return 0; }
  get half() { H(@); return this.size / 2; }
  static make() { H(@); return new Shape(); }
}
class Never { field = (H(@), 2);
  method() { H(@); }
  static only() { H(@); return 5; }
  other = (H(@), 3);
}
function tries(mode) { H(@);
  try { H(@);
    if (mode === 1) throw new Error('x'); H(@);
    if (mode === 2) return 'early'; H(@);
  } catch (error) { H(@);
    return 'caught';
  } finally { H(@);
  }
  H(@);
  return 'end';
}
function loops(k) { H(@);
  outer: for (let i = 0; i < 3; i++) { H(@);
    for (const j of [1, 2]) { H(@);
      if (j === k) continue outer; H(@);
      if (i === 5) break outer; H(@);
    }
  }
  let w = 0; while (w < 0) { H(@);
    w++;
  }
  do { H(@); } while (false);
  switch (k) { case 1: H(@);
    break;
    case 2: H(@);
    case 3: H(@);
      break;
    default: H(@);
  }
  return k > 1 ? H(@)
    : H(@);
}
const short = (v) => v
  || H(@);
const chain = (o) => o
  ?.deep?.(H(@));
function thrower() { H(@);
  JSON.parse('{'); H(@);
  return 1;
}
function nested() { H(@);
  function inner() { H(@);
    const deep = () => { H(@); }; H(@);
    return deep;
  }
  const never = function () { H(@); };
  return inner;
}
function never() { H(@);
  const within = () => { H(@); };
}
plain(true); arrows[0](1); arrows[2](1).then(() => { H(@); });
const g = gen(); g.next(); g.next();
const s = Shape.make(); s.area(); s.half; Never.only();
tries(0); tries(1); loops(2); short(0); short(1); chain({}); chain(null);
try { thrower(); } catch (error) { H(@); }
nested()();
class Mixed { static count = (H(@), 1);
  field = (H(@), 2);
  static { H(@); }
  later = (H(@), 3);
  static tail = (H(@), 4);
}
class Keyed extends (H(@), Object) {
  [(H(@), 'computed')]() { H(@); }
  static [(H(@), 'fixed')]() { H(@); }
  get [(H(@), 'got')]() { H(@); return 1; }
  [(H(@), 'field')] = (H(@), 1);
  static [(H(@), 'sfield')] = (H(@), 1);
}
const literal = { [(H(@), 'm')]() { H(@); }, async [(H(@), 'n')]() { H(@); },
  get [(H(@), 'g')]() { H(@); return 1; }, *[(H(@), 'i')]() { H(@); },
  [(H(@), 'arrow')]: () => { H(@); }, [(H(@), 'fn')]: function () { H(@); } };
class Plain extends (H(@), Object) {
  method() { H(@); }
  [(H(@), 'name')]() {
    H(@);
  }
}
class Fielded extends (H(@), Object) {
  field = (H(@), 1);
  method() { H(@); }
}
const expr = class extends (H(@), Object) { field = (H(@), 1); };
function outer(a = (H(@), 1)) { H(@); }
process.on('exit', () => { H(@);
  console.log(JSON.stringify([...hits])); });
'''.lstrip("\n")


@unittest.skipIf(not shutil.which("node"), "the records of Node are written by node")
class NodeTests(Scratch):
    def node(self, *arguments, check=True):
        done = subprocess.run(["node", *arguments], cwd=self.tree, env={**os.environ, **self.given}, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=300)
        if check:
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done

    def lists(self, name, start):
        """Whether a record Node wrote lists a function of the file ``name`` that begins at ``start``."""
        return any(listed["ranges"][0]["startOffset"] == start
                   for record in self.records.iterdir()
                   for script in json.loads(record.read_text(encoding="utf-8"))["result"]
                   if script["url"].endswith("/" + name) for listed in script["functions"])

    def test_a_commonjs_script_and_the_child_it_forks_which_takes_the_other_branch(self):
        self.source("main.js",
                    "#!/usr/bin/env node\n"                                      # 1
                    "// héllo 你好 😀: text before the ranges that is not ASCII\n"  # 2
                    "const { fork } = require('child_process');\n"               # 3
                    "const lib = require('./sub/lib.js');\n"                     # 4
                    "function used(x) {\n"                                       # 5
                    "  if (x > 100) {\n"                                         # 6
                    "    return 'big 你好';\n"                                    # 7
                    "  }\n"                                                      # 8
                    "  return x + 1;\n"                                          # 9
                    "}\n"                                                        # 10
                    "function never(y) {\n"                                      # 11
                    "  return y * 2;\n"                                          # 12
                    "}\n"                                                        # 13
                    "const arrow = () => 3;\n"                                   # 14
                    "const anon = function () { return 4; };\n"                  # 15
                    "class K { m() { return 1; } n() { return 2; } }\n"          # 16
                    "console.log(used(1), lib.a(process.argv[2] === 'child'), new K().m());\n"
                    "if (process.argv[2] !== 'child') {\n"                       # 18
                    "  fork(__filename, ['child']);\n"                           # 19
                    "}\n")
        self.source("sub/lib.js", "\ufefffunction a(flag) {\r\n  if (flag) {\r\n    return 'in the child';\r\n  } else {\r\n"
                                  "    return 'in the parent';\r\n  }\r\n}\r\nfunction b() { return 0; }\r\n"
                                  "module.exports = { a, b };\r\n")
        self.source("unloaded.js", "function z() { return 1; }\n")
        self.assertEqual(sorted(self.node("main.js").stdout.splitlines()), ["2 in the child 1", "2 in the parent 1"])
        self.assertEqual(len(list(self.records.iterdir())), 2)
        self.assertTrue(product_coverage_node.recorded(self.home))
        found = self.read("main.js", "sub/lib.js", "unloaded.js")
        self.assertEqual(found, {
            "main.js": {"functions": [{"name": "never", "line": 11}, {"name": "arrow", "line": 14}, {"name": "anon", "line": 15},
                                      {"name": "n", "line": 16}],
                        "never": {7, 8, 11, 12, 13}, "ran": {1, 2, 3, 4, 5, 6, 9, 10, 14, 15, 16, 17, 18, 19, 20},
                        "whole": [(11, 13), (14, 14), (15, 15), (16, 16)]},
            # each of the two processes left one branch of a; together they ran both
            "sub/lib.js": {"functions": [{"name": "b", "line": 8}], "never": {8}, "ran": {1, 2, 3, 4, 5, 6, 7, 9},
                           "whole": [(8, 8)]}})
        # Either record alone tells the branch its process did not take.
        for record in sorted(self.records.iterdir()):
            kept = record.read_bytes()
            record.unlink()
            self.assertIn(self.read("sub/lib.js")["sub/lib.js"]["never"], ({3, 8}, {5, 6, 8}))
            record.write_bytes(kept)

    def test_an_es_module_with_a_mark_that_is_imported_by_its_url_too(self):
        self.source("main.mjs",
                    "// 你好 😀\n"
                    "import { a } from './dir with space/lib é.mjs';\n"
                    "import { pathToFileURL } from 'node:url';\n"
                    "export function used(x) { return x ? a(1) : a(4); }\n"       # 4
                    "export function never() { return 0; }\n"                     # 5
                    "used(true);\n"
                    "const again = await import(pathToFileURL('./dir with space/lib é.mjs').href + '?v=2#part');\n"
                    "console.log(again.a(3), again.a === a);\n")
        self.source("dir with space/lib é.mjs", "\ufeffexport function a(n) {\n  if (n === 2) {\n    return 'two';\n  }\n"
                                                "  return n;\n}\nexport const b = () => 1;\n")
        self.assertEqual(self.node("main.mjs").stdout, "3 false\n")  # the module was loaded twice
        self.assertEqual(self.read("main.mjs", "dir with space/lib é.mjs"), {
            # (the word export before the function that never ran is the module's own, which ran)
            "main.mjs": {"functions": [{"name": "never", "line": 5}], "never": set(), "ran": {1, 2, 3, 4, 5, 6, 7, 8},
                         "whole": [(5, 5)]},
            "dir with space/lib é.mjs": {"functions": [{"name": "b", "line": 7}], "never": {3, 4}, "ran": {1, 2, 5, 6, 7},
                                         "whole": [(7, 7)]}})

    def test_a_worker_thread_writes_a_record_of_its_own(self):
        self.source("threads.js", "const { Worker, isMainThread } = require('worker_threads');\n"
                                  "function inWorker() { return 1; }\n"
                                  "function inMain() { return 2; }\n"
                                  "function nowhere() { return 3; }\n"
                                  "if (isMainThread) {\n"
                                  "  inMain();\n"
                                  "  new Worker(__filename);\n"
                                  "} else {\n"
                                  "  inWorker();\n"
                                  "}\n")
        self.node("threads.js")
        self.assertEqual(len(list(self.records.iterdir())), 2)
        self.assertEqual(self.read("threads.js"), {"threads.js": {
            "functions": [{"name": "nowhere", "line": 4}], "never": {4}, "ran": {1, 2, 3, 5, 6, 7, 8, 9, 10}, "whole": [(4, 4)]}})

    def test_a_process_that_was_killed_leaves_no_record_and_nothing_is_said_of_a_script_it_alone_loaded(self):
        self.source("main.js", "const { fork } = require('child_process');\n"
                               "const child = fork(require.resolve('./server.js'));\n"
                               "child.on('message', () => child.kill('SIGKILL'));\n"
                               "child.on('exit', (code, signal) => console.log(signal));\n")
        self.source("server.js", "function serve() { return 1; }\nfunction idle() { return 2; }\nserve();\n"
                                 "process.send('ready');\nsetInterval(() => {}, 1000);\n")
        self.assertEqual(self.node("main.js").stdout, "SIGKILL\n")
        self.assertEqual(len(list(self.records.iterdir())), 1)
        self.assertEqual(sorted(self.read("main.js", "server.js")), ["main.js"])

    def test_no_line_that_ran_is_told_as_one_that_never_ran(self):
        # Every marked line notes its own number when it runs (H): the forms of the language whose ranges nest
        # in other ways than a block's do.
        lines = ZOO.split("\n")
        text = "\n".join(line.replace("@", str(number)) for number, line in enumerate(lines, 1))
        marked = {number for number, line in enumerate(lines, 1) if "@" in line}
        for name in ("zoo.js", "zoo.mjs"):
            self.source(name, text)
            ran = set(json.loads(self.node(name).stdout))
            found = self.read(name)[name]
            self.assertEqual(ran & found["never"], set(), name)
            self.assertEqual(found["never"] & found["ran"], set(), name)
            self.assertLess(ran, marked)
            # ... and it is no empty answer: the lines that hold nothing that ran, but for those of a class's fields
            # and of a method whose name is worked out. One line is told only where V8 lists it (line 111, a method
            # that never ran in a class with a field of which no object was made): up to V8 12.4 the function V8
            # makes of the fields has the extent of the class's body and the method is not in the record (Node 18.20,
            # 20.18, 22.6 and 22.24); from V8 13.6 that function is the field alone and the method is listed by
            # itself (Node 24.22 and 26.15).
            alone = [111] if self.lists(name, span(text, "method() { H(111); }")[0]) else []
            self.assertEqual(found["never"], {6, 7, 21, 47, 49, 50, 53, 57, 78, 79, 80, 104, 114, *alone}, name)
            self.assertEqual([(told["name"], told["line"]) for told in found["functions"]],
                             [("unused", 21), ("deep", 72), ("never", 75), ("never", 78), ("literal", 102), ("method", 104),
                              *(("method", line) for line in alone), ("outer", 114)], name)
            self.assertEqual(found["whole"], [(9, 10), (21, 21), (72, 72), (75, 75), (78, 80), (102, 102), (104, 104),
                                              *((line, line) for line in alone), (114, 114)], name)


if __name__ == "__main__":
    unittest.main()
