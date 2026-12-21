# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The passages that units repeat and the groups of files that share them (nanolize.product_passages).

Every tree is written here, of small files whose lines have a known number of characters, so that
each figure of a test is one a reader can add up: a line of ``passage`` holds 24 characters outside
white space where nothing else is said, a passage of eight lines 192.

- Lines: how a file's lines are read, and what of them is comment.
- Find: what is a passage and what is none, the figures, and which files are read.
- Groups: the groups, their hosts, the path of a group's new file, and the cap.
- Ladder: passages that are none once another is none, one after the other through a tree.
- Small, Floor, Limits: the group that is not worth a call, and the limits as the module has them.
- Main: the command that measures a tree alone.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

from nanolize import product_manifest, product_passages

KEYS = ["id", "host", "units", "files", "file", "repeated", "saves", "passages"]  # a group's, in their order
# A notice as every file of a project carries it: eight lines, far more than a passage needs.
NOTICE = ["/*", " * Copyright (c) 2026 The Film Makers. All rights reserved.", " *",
          " * Licensed under the terms that the file LICENSE of this project holds:",
          " * it may be copied and changed as that file says, and it comes with no",
          " * warranty of any kind, to the extent that the law allows.", " *", " */"]


def passage(name, count=8, width=24):
    """``count`` lines of C that stand in no other passage (``name``: four letters that tell it
    from the others), each of exactly ``width`` characters outside white space."""
    assert len(name) == 4 and width > 14
    return ["%s_%02d = mix(%s);" % (name, at, "p" * (width - 14)) for at in range(count)]


def own(name, count=1):
    """Lines that only one file holds: 15 characters each."""
    return passage(name, count, 15)


class Tree(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-passages-test-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "film"
        self.root.mkdir()
        # The rules of the groups are tested on passages of a few lines: no group is too small here (SmallTests
        # hold the floor itself).
        floor = unittest.mock.patch.object(product_passages, "MIN_SAVES", 0)
        floor.start()
        self.addCleanup(floor.stop)

    def write(self, name, *parts):
        """A file of the tree that holds the lines of ``parts`` (lists of lines), one part behind the other."""
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(line + "\n" for part in parts for line in part))
        return name

    def find(self, units, **more):
        return product_passages.find(self.root, units, **more)

    def groups(self, units, **more):
        return product_passages.groups(self.find(units), **more)


class LinesTests(unittest.TestCase):
    def test_lines_are_numbered_from_one_as_the_file_has_them_and_blank_ones_are_left_out(self):
        data = b"  int  a\t=  1;  \n\n \t \r\n}\r\n\tlast   line"
        self.assertEqual(product_passages.lines(data), [(1, "int a = 1;"), (4, "}"), (5, "last line")])
        self.assertEqual(product_passages.lines(b""), [])
        self.assertEqual(product_passages.lines(b"\n \n\t\n"), [])

    def test_bytes_that_are_no_utf_8_are_read_as_the_replacement_character(self):
        self.assertEqual(product_passages.lines(b"caf\xe9 = 1;\n"), [(1, "caf\ufffd = 1;")])
        self.assertEqual(product_passages.lines("\u00e9 = 1;\n".encode("utf-8")), [(1, "\u00e9 = 1;")])

    def test_the_comments_of_a_c_like_file_are_taken_out_and_every_line_keeps_its_number(self):
        data = (b"/* a notice\n * of three\n * lines */\nint a; // why\n  // only comment\nint /* inside */ b;\n"
                b'char *s = "http://x";\n/* one */ int c; /* two\n more */ int d;\n')
        self.assertEqual(product_passages.lines(data, "src/a.c"),
                         [(4, "int a;"), (6, "int b;"), (7, 'char *s = "http://x";'), (8, "int c;"), (9, "int d;")])
        # Without a name every line is as it is written.
        read = product_passages.lines(data)
        self.assertEqual([number for number, _ in read], [1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual([read[0], read[3], read[5]],
                         [(1, "/* a notice"), (4, "int a; // why"), (6, "int /* inside */ b;")])
        self.assertEqual(product_passages.lines(data, None), read)
        # A comment that nothing closes is none.
        self.assertEqual(product_passages.lines(b"int a; /* never closed\nint b; // is\n", "a.c"),
                         [(1, "int a; /* never closed"), (2, "int b;")])

    def test_what_is_a_comment_of_a_c_like_file_is_what_the_manifests_pattern_takes(self):
        for text in ("a /* b */ c", "/*/ x */ y", "a //* b\nc */ d", "/* a *///x\ny", "x /* a\nb\nc */ y // z\n", "/**/",
                     "/* open\n// line\nrest", "a / b /", "/", "//", "/*", "/* a */ /* open // b\nc",
                     "a /* b */ /* c */ // d\n/", "x = a / *p; // q /* r\n s */ t", "/* a\n/* b */ c */ // d\n*/ e",
                     # Also behind a quote that nothing closes on its line: it is a character like any other.
                     "it's // a\nb", "don't /* a */ b", "a ' b \" c ` d /* e\n*/ f // g", "\"open /* a\n\" */ b"):
            taken = product_manifest._COMMENTS.sub(lambda found: b"\n" * found.group().count(b"\n"), text.encode())
            self.assertEqual(product_passages._uncommented(text), taken.decode(), text)

    def test_what_stands_in_a_literal_that_ends_on_its_line_is_no_comment(self):
        def read(text, name="a.c"):
            return [line for _, line in product_passages.lines(text.encode(), name)]
        # Two lines that differ only behind two slashes inside a string are two lines, and a string opens no comment.
        self.assertEqual(read('get("http://host-a/0"); // one\nget("http://host-b/0"); // other\n'),
                         ['get("http://host-a/0");', 'get("http://host-b/0");'])
        self.assertEqual(read('glob = "src/*.c";\nint a;\n/* a comment */ int b;\n'), ['glob = "src/*.c";', "int a;", "int b;"])
        for text, left in (
                ('a = "x\\"//y"; // c', 'a = "x\\"//y";'),       # a quote behind a backslash does not end the string,
                ('a = "\\\\"; // c', 'a = "\\\\";'),             # one behind two does,
                ("a = '\"'; // c", "a = '\"';"),                 # and a quote of the other kind is a character of it
                ('a = "\'"; /* c */ b', 'a = "\'"; b'),
                ("a = '\\''; // c", "a = '\\'';"),
                ("a = '/'; b = \"*/\"; /* c */", "a = '/'; b = \"*/\";"),
                ("u = `http://${host}/x`; // c", "u = `http://${host}/x`;"),
                ('a = "x"; // "y"', 'a = "x";'),                 # (a quote inside a comment opens nothing)
                ('/* "x */ a = 1; // "', "a = 1;")):
            self.assertEqual(read(text), [left], text)
        # A quote that nothing closes on its line is a character like any other: a comment behind it is one.
        self.assertEqual(read("#error don't // here\nint a; /* b */\n"), ["#error don't", "int a;"])
        self.assertEqual(read('s = "open // one\n// two "\nint a;\n'), ['s = "open', "int a;"])
        self.assertEqual(read("fn f<'a>(x: &'a str) -> &'a str { // borrowed\n", "a.rs"), ["fn f<'a>(x: &'a str) -> &'a str {"])

    def test_a_line_is_not_read_again_for_every_quote_that_nothing_closes_on_it(self):
        # No quote of the first line ends a string (a backslash stands before each but the first), so what follows
        # each of them is the end of what followed the first: the line is read to its end once, not 300 times.
        text = '"' + '\\"' * 300 + " // c\n" + 'x = "y"; // d\n'
        counted = {quote: unittest.mock.Mock(wraps=pattern) for quote, pattern in product_passages._LITERALS.items()}
        with unittest.mock.patch.dict(product_passages._LITERALS, counted):
            self.assertEqual(product_passages._uncommented(text), '"' + '\\"' * 300 + " \n" + 'x = "y"; \n')
        self.assertEqual({quote: one.match.call_count for quote, one in counted.items()}, {'"': 2, "'": 0, "`": 0})

    def test_how_a_file_writes_its_comments_is_said_by_its_suffix_or_its_name(self):
        data, whole = b"// one\n  # two\ncode();\n", [(1, "// one"), (2, "# two"), (3, "code();")]
        for name in ("a.c", "src/a.hpp", "x.inc", "a.mm", "web/a.js", "a.mjs", "a.cjs", "a.jsx", "a.ts", "a.tsx", "A.java",
                     "a.go", "a.rs", "a.cs", "a.swift", "a.kt", "a.glsl", "a.frag", "a.vert", "a.hx", "a.css", "a.scss",
                     "a.c++", "a.h++", "a.inl", "a.cu", "a.cuh", "a.geom", "a.comp", "a.tesc", "a.tese", "a.hlsl", "a.fx",
                     "a.wgsl", "a.metal", "a.cl", "a.shader", "a.dart", "a.php",
                     "a.C", "a.H", "A.CPP", "a.Hlsl"):  # a suffix says the same in whatever case it is written
            self.assertEqual(product_passages.lines(data, name), whole[1:], name)
        for name in ("a.py", "a.pyx", "a.pyi", "run.sh", "a.bash", "a.zsh", "a.rb", "a.pl", "a.yaml", "a.yml", "a.toml",
                     "a.cmake", "rules.mk", "Makefile", "sub/makefile", "GNUmakefile", "build/CMakeLists.txt", "a.PY"):
            self.assertEqual(product_passages.lines(data, name), [whole[0], whole[2]], name)
        self.assertEqual(product_passages.lines(data), whole)
        # Two dashes, a semicolon, a per cent sign: each where the file's suffix says so, and there no other.
        data, whole = b"-- one\n; two\n  % three\ncode();\n", [(1, "-- one"), (2, "; two"), (3, "% three"), (4, "code();")]
        for names, comment in ((("a.lua", "q.sql", "a.hs", "a.LUA"), 0),
                               (("a.asm", "a.s", "a.S", "set.ini", "a.lisp", "a.clj"), 1), (("a.tex", "a.erl"), 2)):
            for name in names:
                self.assertEqual(product_passages.lines(data, name), whole[:comment] + whole[comment + 1:], name)
        self.assertEqual(product_passages.lines(data, "a.toml"), whole)

    def test_no_suffix_stands_in_two_lists_and_each_is_written_in_lower_case(self):
        lists = [product_passages.C_LIKE, *product_passages.COMMENT_STARTS.values()]
        suffixes = [suffix for one in lists for suffix in one]
        self.assertEqual(len(suffixes), len(set(suffixes)))
        for suffix in (*suffixes, *product_passages.HEADERS, *product_passages.INDENTED):
            self.assertRegex(suffix, r"^\.[a-z0-9+]+$")
        self.assertLessEqual(set(product_manifest.INCLUDED), set(product_passages.C_FAMILY))
        self.assertLessEqual(set(product_passages.HEADERS), set(product_passages.C_FAMILY))
        self.assertLessEqual(set(product_passages.C_FAMILY), set(product_passages.C_LIKE))

    def test_under_a_name_that_says_nothing_a_line_that_starts_as_comments_usually_do_is_left_out(self):
        data = (b"// one\n/* two\n * three\n */\n# four\n#\n#!/bin/sh\n-- five\n; six\n  % seven\n"
                b"#include <x.h>\n#define A 1\n#eight\ncode(); // behind code\n- a\n/ b\n")
        code = [(11, "#include <x.h>"), (12, "#define A 1"), (13, "#eight"), (14, "code(); // behind code"), (15, "- a"),
                (16, "/ b")]
        for name in ("a.txt", "a.md", "Makefile.am", "py", "c", "a.c.orig", "a.xyz", ".gitignore"):
            self.assertEqual(product_passages.lines(data, name), code, name)
        # Without a name nothing is taken out, and a name that says how its comments start says it of that mark alone.
        self.assertEqual([number for number, _ in product_passages.lines(data)], list(range(1, 17)))
        self.assertEqual([number for number, _ in product_passages.lines(data, "a.lua")], [1, 2, 3, 4, 5, 6, 7, 9, *range(10, 17)])
        self.assertEqual([number for number, _ in product_passages.lines(data, "a.sh")], [1, 2, 3, 4, 8, 9, 10, 14, 15, 16])

    def test_a_hash_behind_code_is_not_cut(self):
        data = b"x = '#'  # why\n  # only comment\n#!/bin/sh\ny = 2\n"
        self.assertEqual(product_passages.lines(data, "a.py"), [(1, "x = '#' # why"), (4, "y = 2")])

    def test_where_indentation_is_meaning_the_white_space_a_line_starts_with_is_part_of_the_line(self):
        data = b"for a in b:\n    c  =  1\n\td = 2  \n  \n        # why\ne = 3\n"
        for name in ("a.py", "a.pyx", "a.pyi", "a.yaml", "a.yml", "rules.mk", "Makefile", "sub/GNUmakefile", "A.PY"):
            self.assertEqual(product_passages.lines(data, name),
                             [(1, "for a in b:"), (2, "    c = 1"), (3, "\td = 2"), (6, "e = 3")], name)
        for name in ("a.c", "a.sh", "a.toml", "a.txt", "build/CMakeLists.txt", None):
            self.assertEqual([line for _, line in product_passages.lines(data, name)][:3], ["for a in b:", "c = 1", "d = 2"], name)

    def test_a_byte_order_mark_is_no_part_of_the_first_line(self):
        mark = b"\xef\xbb\xbf"
        self.assertEqual(product_passages.lines(mark + b"int a;\nint b;\n", "a.c"), [(1, "int a;"), (2, "int b;")])
        self.assertEqual(product_passages.lines(mark + b"  a = 1\n", "a.py"), [(1, "  a = 1")])
        self.assertEqual(product_passages.lines(mark + b"\n" + mark), [(2, mark.decode())])  # only the file's first is none


class FindTests(Tree):
    def test_a_passage_copied_into_two_units_is_found_in_both_whatever_its_indentation_and_its_blank_lines(self):
        wave = passage("wave")
        self.write("a/scene.c", own("aown", 2), wave, own("atai", 3))
        self.write("b/scene.c", own("bown"), ["\t\t  " + line.replace(" ", "   ") for line in wave[:3]], [""],
                   ["    " + line + "  " for line in wave[3:]], own("btai", 2))
        found = self.find({"a": ["a/scene.c"], "b": ["b/scene.c"]})
        result = product_passages.groups(found)
        # In a: behind two lines of its own. In b: behind one, and with a blank line that is the file's fifth.
        self.assertEqual(result["groups"][0]["passages"], [
            {"file": "a/scene.c", "first": 3, "last": 10, "also_in": ["b/scene.c"]},
            {"file": "b/scene.c", "first": 2, "last": 10, "also_in": ["a/scene.c"]}])
        self.assertEqual((result["repeated"], result["saves"]), (2 * 192, 192))
        self.assertEqual(found["files"]["b/scene.c"]["numbers"], [1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12])
        self.assertEqual(found["files"]["b/scene.c"]["classes"], [None, 1, 2, 3, 4, 5, 6, 7, 8, None, None])

    def test_a_notice_that_every_file_carries_is_no_passage(self):
        # Each as its files write it: under the names that say so, and under names that say nothing of comments.
        notices = ((NOTICE, (".c", ".hlsl", ".metal", ".cu", ".txt", ".xyz", "")),
                   (["// " + line for line in passage("note")], (".c", ".wgsl", ".comp", ".txt", ".xyz", "")),
                   (["-- " + line for line in passage("note")], (".lua", ".sql", ".xyz")),
                   (["; " + line for line in passage("note")], (".ini", ".asm", ".xyz")),
                   (["% " + line for line in passage("note")], (".tex", ".xyz")),
                   (["# " + line for line in passage("note")], (".py", ".toml", ".xyz", "")))
        for number, (notice, suffixes) in enumerate(notices):
            for suffix in suffixes:
                with self.subTest(notice=notice[0], suffix=suffix):
                    one = self.write("a/%d%s" % (number, suffix), notice, own("aown", 2))
                    other = self.write("b/%d%s" % (number, suffix), notice, own("bown", 3))
                    figures = product_passages.measure(self.find({"a": [one], "b": [other]}))
                    # Nor does it count among the characters: two lines of 15 here, three there.
                    self.assertEqual((figures["files"], figures["characters"], figures["repeated"]), (2, 75, 0))
            with self.subTest(notice=notice[0]):
                # The same lines under a name whose comments start otherwise are a passage like any other.
                suffix = ".c" if notice[0].startswith("#") else ".py"
                one, other = self.write("a/%d%s" % (number, suffix), notice), self.write("b/%d%s" % (number, suffix), notice)
                figures = product_passages.measure(self.find({"a": [one], "b": [other]}))
                self.assertEqual(figures["repeated"], figures["characters"])
                self.assertGreater(figures["repeated"], 2 * 120)

    def test_code_is_the_same_passage_whatever_comments_stand_between_and_behind_its_lines(self):
        wave = passage("wave")
        self.write("a/y.c", own("aown"), wave[:3], ["// a note that only this copy has"],
                   [line + "  // why" for line in wave[3:6]], ["/* a block", "   over three", "   lines */"], wave[6:])
        self.write("b/y.c", ["/* another notice */"], [wave[0] + " /* the first */"], wave[1:5],
                   ["", "  // this copy says more here"], wave[5:], own("bown"))
        result = self.groups({"a": ["a/y.c"], "b": ["b/y.c"]})
        # The numbers are the files': in a the passage ends behind a comment of three lines.
        self.assertEqual(result["groups"][0]["passages"], [
            {"file": "a/y.c", "first": 2, "last": 13, "also_in": ["b/y.c"]},
            {"file": "b/y.c", "first": 2, "last": 11, "also_in": ["a/y.c"]}])
        self.assertEqual((result["characters"], result["repeated"], result["saves"]), (2 * (192 + 15), 2 * 192, 192))

    def test_a_line_that_starts_with_a_hash_is_a_comment_in_a_python_file_and_text_in_a_c_file(self):
        apart = ["# " + line for line in passage("note")]  # 25 characters each
        tight = ["#" + line for line in passage("note")]   # the hash with no space behind it, as "#include" is written
        for name, notes, repeated in (("notes.py", apart, 0), ("notes.py", tight, 0), ("build/Makefile", apart, 0),
                                      ("rules.toml", tight, 0), ("notes.c", apart, 2 * 200), ("notes.c", tight, 2 * 200),
                                      # A name that says nothing: only a hash that stands alone starts a comment.
                                      ("notes.txt", apart, 0), ("notes.txt", tight, 2 * 200)):
            with self.subTest(name=name, first=notes[0]):
                one = self.write("a/" + name, notes, own("aown"))
                other = self.write("b/" + name, own("bown"), notes)
                result = self.groups({"a": [one], "b": [other]})
                self.assertEqual(result["repeated"], repeated)
                self.assertEqual([(told["first"], told["last"]) for group in result["groups"] for told in group["passages"]],
                                 [(1, 8), (2, 9)] if repeated else [])
        # Behind code nothing is cut there: lines that differ in what follows a hash are not the same lines.
        code = passage("wave")
        units = {"a": [self.write("a/c.py", [line + "  # as a says it" for line in code])],
                 "b": [self.write("b/c.py", [line + "  # as b says it" for line in code])]}
        self.assertEqual(self.groups(units)["repeated"], 0)
        units = {"a": [self.write("a/c.py", code, ["# as a says it"])],
                 "b": [self.write("b/c.py", ["# as b says it"], code)]}
        self.assertEqual(self.groups(units)["repeated"], 2 * 192)

    def test_in_a_python_file_a_copy_with_another_indentation_is_no_copy(self):
        code = passage("wave")
        inside, tabbed = ["    " + line for line in code], ["\t" + line for line in code]
        for name, other, repeated in (("s.py", code, 0), ("s.py", tabbed, 0), ("s.py", inside, 2 * 192),
                                      ("s.yaml", code, 0), ("Makefile", tabbed, 0),
                                      ("s.c", code, 2 * 192), ("s.sh", tabbed, 2 * 192)):  # (where indentation says nothing)
            with self.subTest(name=name, other=other[0]):
                units = {"a": [self.write("a/" + name, ["for item in items:"], inside)],
                         "b": [self.write("b/" + name, ["while more():", "    pass"], other, own("bown"))]}
                result = self.groups(units)
                # The white space a line starts with is none of its characters, here as everywhere.
                self.assertEqual((result["characters"], result["repeated"]), (2 * 192 + 15 + 12 + 4 + 15, repeated))
                self.assertEqual([(told["first"], told["last"]) for group in result["groups"] for told in group["passages"]],
                                 [(2, 9), (3, 10)] if repeated else [])

    def test_a_copy_behind_a_byte_order_mark_is_a_copy_from_its_first_line(self):
        wave = passage("wave")
        units = {"a": [self.write("a/s.c", wave)], "b": [self.write("b/s.c", wave, own("bown"))]}
        (self.root / "a/s.c").write_bytes(b"\xef\xbb\xbf" + (self.root / "a/s.c").read_bytes())
        group, = self.groups(units)["groups"]
        self.assertEqual((group["repeated"], group["passages"]), (2 * 192, [
            {"file": "a/s.c", "first": 1, "last": 8, "also_in": ["b/s.c"]},
            {"file": "b/s.c", "first": 1, "last": 8, "also_in": ["a/s.c"]}]))

    def test_what_one_unit_repeats_inside_itself_is_not_repeated(self):
        wave = passage("wave")
        self.write("a/one.c", wave, own("aone", 2))
        self.write("a/two.c", own("atwo", 2), wave, own("amid"), wave)
        self.write("b/other.c", passage("bown"))
        found = self.find({"a": ["a/one.c", "a/two.c"], "b": ["b/other.c"]})
        self.assertEqual((product_passages.measure(found)["repeated"], product_passages.groups(found)["groups"]), (0, []))
        self.assertEqual({group for entry in found["files"].values() for group in entry["classes"]}, {None})
        # The same files as two units' files: three copies.
        found = self.find({"a": ["a/one.c"], "c": ["a/two.c"], "b": ["b/other.c"]})
        self.assertEqual(product_passages.measure(found)["repeated"], 3 * 192)

    def test_six_lines_of_braces_are_no_passage_and_five_long_lines_are_none(self):
        cases = {"six lines of braces": (["}"] * 6, 0),
                 "five lines of 40 characters": (passage("long", 5, 40), 0),
                 "six lines of 119 characters": (passage("five", 5, 20) + passage("last", 1, 19), 0),
                 "six lines of 120 characters": (passage("sixl", 6, 20), 2 * 120),
                 "seven lines of braces and a long one": (["}"] * 7 + passage("tail", 1, 113), 2 * 120)}
        for number, (case, (copied, repeated)) in enumerate(cases.items()):
            with self.subTest(case=case):
                one = self.write("a/%d.c" % number, own("aown", 2), copied, own("atai"))
                other = self.write("b/%d.c" % number, own("bown"), copied)
                found = self.find({"a": [one], "b": [other]})
                self.assertEqual(product_passages.measure(found)["repeated"], repeated)
                self.assertEqual(len(product_passages.groups(found)["groups"]), 1 if repeated else 0)

    def test_a_window_whose_other_copy_was_dropped_is_repeated_no_longer(self):
        short, wave = passage("shor", 6, 15), passage("wave")  # 90 characters: six lines that are no passage alone
        self.write("a/x.c", own("aown", 2), short, own("atai", 2))
        self.write("b/x.c", wave, short)  # here they follow a passage: one run with it, of 282 characters
        self.write("c/x.c", wave)
        found = self.find({"a": ["a/x.c"], "b": ["b/x.c"], "c": ["c/x.c"]})
        # The run in a is dropped; the six lines in b then have no copy in another unit and are not repeated.
        self.assertEqual(found["files"]["b/x.c"]["classes"], [1, 2, 3, 4, 5, 6, 7, 8] + [None] * 6)
        figures = product_passages.measure(found)
        self.assertEqual((figures["repeated"], figures["saves"]), (2 * 192, 192))
        self.assertEqual({unit: one["repeated"] for unit, one in figures["units"].items()}, {"a": 0, "b": 192, "c": 192})
        self.assertEqual(product_passages.groups(found)["groups"][0]["passages"], [
            {"file": "b/x.c", "first": 1, "last": 8, "also_in": ["c/x.c"]},
            {"file": "c/x.c", "first": 1, "last": 8, "also_in": ["b/x.c"]}])

    def test_the_figures_of_three_copies_are_three_copies_repeated_and_two_of_them_saved(self):
        wave = passage("wave")
        self.write("a/s.c", own("aown", 2), wave)   # 30 + 192
        self.write("b/s.c", wave, own("bown"))      # 192 + 15
        self.write("c/s.c", wave)                   # 192
        self.write("c/t.c", own("cown", 3))         # 45
        found = self.find({"a": ["a/s.c"], "b": ["b/s.c"], "c": ["c/s.c", "c/t.c"], "d": ["d/none.c"]})
        self.assertEqual(product_passages.measure(found), {
            "files": 4, "characters": 666, "repeated": 576, "saves": 384,
            "units": {"a": {"characters": 222, "repeated": 192}, "b": {"characters": 207, "repeated": 192},
                      "c": {"characters": 237, "repeated": 192}, "d": {"characters": 0, "repeated": 0}}})
        # A line that stands four times in two units is saved three times.
        self.write("d/none.c", wave)
        again = self.find({"a": ["a/s.c"], "b": ["b/s.c"], "c": ["c/s.c", "c/t.c", "d/none.c"]})
        self.assertEqual((product_passages.measure(again)["repeated"], product_passages.measure(again)["saves"]), (768, 576))

    def test_what_is_found_is_plain_data(self):
        wave = passage("wave")
        self.write("a/s.c", own("aown", 2), wave)
        self.write("b/s.c", wave)
        found = self.find({"a": ["a/s.c"], "b": ["b/s.c"]})
        copied = json.loads(json.dumps(found))
        self.assertEqual(copied, found)
        self.assertEqual(product_passages.groups(copied), product_passages.groups(found))
        self.assertEqual(product_passages.measure(copied), product_passages.measure(found))

    def test_a_path_that_two_units_name_counts_for_the_first_of_them_by_id(self):
        wave = passage("wave")
        self.write("both.c", wave)
        self.write("z.c", own("zown"), wave)
        found = self.find({"zeta": ["both.c", "z.c"], "alpha": ["both.c"]})
        self.assertEqual({name: entry["unit"] for name, entry in found["files"].items()}, {"both.c": "alpha", "z.c": "zeta"})
        self.assertEqual(product_passages.measure(found)["repeated"], 2 * 192)  # as alpha's it is a copy across units

    def test_a_binary_file_an_empty_one_a_link_a_kept_path_and_a_file_over_the_size_are_not_read(self):
        wave = [line.encode() + b"\n" for line in passage("wave")]
        self.write("a/ok.c", passage("wave"))
        (self.root / "b").mkdir()
        (self.root / "b/binary.c").write_bytes(b"".join(wave) + b"\0")
        (self.root / "b/empty.c").write_bytes(b"")
        os.symlink("../a/ok.c", self.root / "b/link.c")
        (self.root / "b/kept.c").write_bytes(b"".join(wave))
        (self.root / "b/big.c").write_bytes(b"".join(wave) + b"int more;\n" * 40)
        (self.root / "b/folder.c").mkdir()
        names = ["b/big.c", "b/binary.c", "b/empty.c", "b/folder.c", "b/kept.c", "b/link.c", "b/missing.c"]
        units, size = {"a": ["a/ok.c"], "b": names}, (self.root / "b/big.c").stat().st_size
        self.assertEqual(size, 8 * 27 + 40 * 10)
        with unittest.mock.patch.object(product_passages, "MAX_FILE", size - 1):
            found = self.find(units, kept=["b/kept.c"])
        self.assertEqual((sorted(found["files"]), product_passages.measure(found)["repeated"]), (["a/ok.c"], 0))
        # Each of the two that can be read is, where nothing forbids it, and is then a copy.
        with unittest.mock.patch.object(product_passages, "MAX_FILE", size):
            self.assertEqual(sorted(self.find(units, kept=["b/kept.c"])["files"]), ["a/ok.c", "b/big.c"])
        found = self.find(units)
        self.assertEqual(sorted(found["files"]), ["a/ok.c", "b/big.c", "b/kept.c"])
        self.assertEqual(product_passages.measure(found)["repeated"], 3 * 192)


class GroupTests(Tree):
    def test_two_pairs_of_files_that_share_nothing_with_each_other_are_two_groups_in_the_order_of_their_paths(self):
        wave, tide = passage("wave"), passage("tide", 10)
        self.write("a/x.c", own("aown", 2), wave)
        self.write("b/x.c", wave, own("bown", 2))
        self.write("c/y.c", tide)
        self.write("d/y.c", own("down"), tide)
        found = self.find({"d": ["d/y.c"], "c": ["c/y.c"], "b": ["b/x.c"], "a": ["a/x.c"]})
        result = product_passages.groups(found)
        self.assertEqual(result, {
            "characters": 939, "repeated": 864, "saves": 432, "files": 4,
            "groups": [{"id": "passages-1", "host": "a", "units": ["a", "b"], "files": ["a/x.c", "b/x.c"],
                        "file": "a/shared_1.inc", "repeated": 384, "saves": 192,
                        "passages": [{"file": "a/x.c", "first": 3, "last": 10, "also_in": ["b/x.c"]},
                                     {"file": "b/x.c", "first": 1, "last": 8, "also_in": ["a/x.c"]}]},
                       {"id": "passages-2", "host": "c", "units": ["c", "d"], "files": ["c/y.c", "d/y.c"],
                        "file": "c/shared_2.inc", "repeated": 480, "saves": 240,
                        "passages": [{"file": "c/y.c", "first": 1, "last": 10, "also_in": ["d/y.c"]},
                                     {"file": "d/y.c", "first": 2, "last": 11, "also_in": ["c/y.c"]}]}],
            "left_out": []})
        self.assertEqual([list(group) for group in result["groups"]], [KEYS, KEYS])
        for group in result["groups"]:  # a group is never of one unit
            self.assertGreater(len({found["files"][name]["unit"] for name in group["files"]}), 1)

    def test_a_file_that_shares_one_passage_here_and_one_there_makes_one_group_of_all_three(self):
        wave, tide = passage("wave"), passage("tide", 10)
        self.write("a/x.c", wave, own("aown"), tide)
        self.write("b/x.c", wave)
        self.write("c/x.c", own("cown", 3), tide)
        group, = self.groups({"a": ["a/x.c"], "b": ["b/x.c"], "c": ["c/x.c"]})["groups"]
        self.assertEqual((group["files"], group["units"], group["repeated"], group["saves"]),
                         (["a/x.c", "b/x.c", "c/x.c"], ["a", "b", "c"], 864, 432))
        self.assertEqual(group["passages"], [{"file": "a/x.c", "first": 1, "last": 8, "also_in": ["b/x.c"]},
                                             {"file": "a/x.c", "first": 10, "last": 19, "also_in": ["c/x.c"]},
                                             {"file": "b/x.c", "first": 1, "last": 8, "also_in": ["a/x.c"]},
                                             {"file": "c/x.c", "first": 4, "last": 13, "also_in": ["a/x.c"]}])

    def scenes(self, twice=()):
        """One passage in a file of each of three units; the files of the units ``twice`` hold it twice."""
        wave, units = passage("wave"), {}
        for unit, name in (("common", "common/util.c"), ("scene-a", "scene-a/a.c"), ("scene-b", "scene-b/b.c")):
            units[unit] = [self.write(name, wave, own("mine"), wave if unit in twice else [])]
        return self.find(units)

    def test_a_unit_that_the_others_need_hosts_whatever_the_sizes(self):
        found = self.scenes(twice=["scene-a"])
        depends = {"scene-a": ["common"], "scene-b": ["common"]}
        group, = product_passages.groups(found, depends)["groups"]
        self.assertEqual((group["host"], group["units"], group["file"]),
                         ("common", ["common", "scene-a", "scene-b"], "common/shared_1.inc"))
        self.assertEqual(depends, {"scene-a": ["common"], "scene-b": ["common"]})  # (not written into)
        # Also where it is needed through a unit that is none of the group's.
        group, = product_passages.groups(found, {"scene-a": ["mid"], "mid": ["common"]})["groups"]
        self.assertEqual(group["host"], "common")
        # And a unit that needs another of the group never hosts, however early its id.
        group, = product_passages.groups(self.scenes(), {"common": ["scene-b"]})["groups"]
        self.assertEqual((group["host"], group["units"]), ("scene-a", ["scene-a", "common", "scene-b"]))

    def test_without_needs_the_unit_with_the_most_repeated_characters_hosts_and_the_first_by_id_among_equals(self):
        group, = product_passages.groups(self.scenes(twice=["scene-a"]))["groups"]
        self.assertEqual((group["host"], group["units"], group["file"]),
                         ("scene-a", ["scene-a", "common", "scene-b"], "scene-a/shared_1.inc"))
        group, = product_passages.groups(self.scenes(twice=["scene-a", "scene-b"]), {})["groups"]
        self.assertEqual(group["host"], "scene-a")
        group, = product_passages.groups(self.scenes())["groups"]
        self.assertEqual((group["host"], group["units"]), ("common", ["common", "scene-a", "scene-b"]))

    def test_the_units_of_a_group_need_its_host_in_the_groups_that_follow(self):
        wave, tide = passage("wave"), passage("tide", 10)
        self.write("a/1.c", wave, own("aown"), wave)
        self.write("b/1.c", wave)
        self.write("a/2.c", tide)
        self.write("b/2.c", tide, own("bown"), tide)
        result = self.groups({"a": ["a/1.c", "a/2.c"], "b": ["b/1.c", "b/2.c"]})
        # b holds more of the second group, but needs a since the first: with the new file in b, a would need b too.
        self.assertEqual([(group["files"], group["host"]) for group in result["groups"]],
                         [(["a/1.c", "b/1.c"], "a"), (["a/2.c", "b/2.c"], "a")])
        self.assertEqual(result["groups"][1]["file"], "a/shared_2.inc")
        alone, = self.groups({"a": ["a/2.c"], "b": ["b/2.c"]})["groups"]
        self.assertEqual((alone["host"], alone["file"]), ("b", "b/shared_1.inc"))

    def test_a_group_whose_units_all_need_another_of_it_is_left_out_as_a_ring(self):
        wave, tide, reef = passage("wave"), passage("tide", 10), passage("reef")
        units = {}
        for unit, lines in (("a", wave), ("b", wave), ("c", tide), ("d", tide), ("e", reef), ("f", reef)):
            units[unit] = [self.write(unit + "/x.c", own("o" + unit + "wn"), lines)]
        found = self.find(units)
        result = product_passages.groups(found, {"c": ["d"], "d": ["c"]})
        # Only the group in the middle has no unit that may host. The one behind it has the next number.
        self.assertEqual([(group["id"], group["files"], group["file"]) for group in result["groups"]],
                         [("passages-1", ["a/x.c", "b/x.c"], "a/shared_1.inc"),
                          ("passages-2", ["e/x.c", "f/x.c"], "e/shared_2.inc")])
        self.assertEqual(result["left_out"], [{"files": ["c/x.c", "d/x.c"], "reason": "ring", "saves": 240}])
        self.assertEqual(result["saves"], sum(one["saves"] for one in result["groups"] + result["left_out"]))
        # A ring through a unit outside the group, and one that only passes by the group, which leaves it out not.
        through = product_passages.groups(found, {"c": ["x"], "x": ["d"], "d": ["c"]})
        self.assertEqual([one["reason"] for one in through["left_out"]], ["ring"])
        beside = product_passages.groups(found, {"c": ["x"], "x": ["c"]})
        self.assertEqual(([group["host"] for group in beside["groups"]], beside["left_out"]), (["a", "c", "e"], []))

    def shared(self, files, **more):
        """The path of the new file of the one group of a tree of its own, whose ``files`` ({path:
        the copies of one passage it holds}) are each of the unit its first folder names."""
        self.root = Path(tempfile.mkdtemp(dir=self.root.parent))
        wave, units = passage("wave"), {}
        for number, (name, copies) in enumerate(sorted(files.items())):
            lines = [part for copy in range(copies) for part in (wave, own("o%03d" % (10 * number + copy)))]
            units.setdefault(name.split("/")[0] if "/" in name else ".", []).append(self.write(name, *lines))
        group, = self.groups(units, **more)["groups"]
        return group["file"]

    def test_the_new_file_is_a_header_among_headers_an_inc_among_sources_and_otherwise_what_most_of_the_group_is(self):
        for files, path in (
                ({"a/inc/vec.h": 1, "b/vec.h": 1}, "a/inc/shared_1.h"),
                ({"a/x.hpp": 1, "b/y.hpp": 2}, "b/shared_1.hpp"),  # the one suffix of the headers
                ({"a/x.inl": 1, "b/y.inl": 1}, "a/shared_1.inl"),
                ({"a/x.H": 1, "b/x.H": 1}, "a/shared_1.H"),        # as it is written
                ({"a/x.h": 1, "b/y.hpp": 1}, "a/shared_1.inc"),    # headers of two suffixes
                ({"a/x.h": 1, "b/y.H": 1}, "a/shared_1.inc"),
                ({"a/x.c": 1, "b/x.c": 1}, "a/shared_1.inc"),      # never a name that a pattern of sources would compile
                ({"a/x.C": 1, "b/x.C": 1}, "a/shared_1.inc"),      # (the family whatever the case of a suffix)
                ({"a/x.cu": 1, "b/x.c++": 1}, "a/shared_1.inc"),
                ({"a/x.h": 1, "b/y.cpp": 1}, "a/shared_1.inc"),    # not all of them are headers, whatever the headers hold
                ({"a/x.h": 1, "b/y.cpp": 2}, "b/shared_1.inc"),
                ({"a/x.h": 3, "b/y.cpp": 1}, "a/shared_1.inc"),
                ({"a/x.hpp": 2, "b/y.inc": 1, "c/z.mm": 2}, "a/shared_1.inc"),
                # What rides with files of the family says nothing, however much it holds.
                ({"a/x.cpp": 1, "b/x.cpp": 1, "c/x.glsl": 1}, "a/shared_1.inc"),
                ({"a/x.cpp": 1, "b/x.cpp": 1, "c/build.sh": 3}, "c/shared_1.inc"),
                ({"a/x.c": 1, "b/x.py": 1}, "a/shared_1.inc"),
                ({"a/x.h": 1, "b/x.h": 1, "c/x.glsl": 3}, "c/shared_1.h"),
                # A group without a file of the family: what most of it is.
                ({"a/s.py": 1, "b/s.py": 1}, "a/shared_1.py"),
                ({"a/s.py": 1, "b/s.txt": 2}, "b/shared_1.txt"),   # most of the group
                ({"a/s.txt": 1, "b/s.py": 1}, "a/shared_1.py"),    # the first by the alphabet among equals
                ({"a/x.glsl": 1, "b/x.GLSL": 2}, "b/shared_1.GLSL"),
                ({"a/Makefile": 1, "b/Makefile": 1}, "a/shared_1")):
            with self.subTest(files=files):
                self.assertEqual(self.shared(files), path)

    def test_the_new_file_lies_beside_the_hosts_file_that_holds_the_most(self):
        self.assertEqual(self.shared({"a/one/x.c": 1, "a/two/y.c": 2, "b/x.c": 1}), "a/two/shared_1.inc")
        self.assertEqual(self.shared({"a/one/x.c": 1, "a/two/y.c": 1, "b/x.c": 1}), "a/one/shared_1.inc")
        self.assertEqual(self.shared({"a/one/x.c": 1, "b/deep/er/x.c": 3}), "b/deep/er/shared_1.inc")
        self.assertEqual(self.shared({"x.c": 1, "b/x.c": 1}), "shared_1.inc")  # the unit "." of the top hosts

    def test_a_path_that_is_taken_gets_a_number_before_its_suffix(self):
        files = {"a/x.c": 1, "b/x.c": 1}
        self.assertEqual(self.shared(files, taken=["a/shared_1.inc"]), "a/shared_1_1.inc")
        self.assertEqual(self.shared(files, taken=("a/shared_1_1.inc", "a/shared_1.inc")), "a/shared_1_2.inc")
        self.assertEqual(self.shared(files, taken=["b/shared_1.inc", "a/shared_2.inc"]), "a/shared_1.inc")
        # A file that was read is there as well, whoever says what is taken.
        self.assertEqual(self.shared({"a/x.c": 1, "b/x.c": 1, "a/shared_1.inc": 1}), "a/shared_1_1.inc")
        self.assertEqual(self.shared({"a/x": 1, "b/x": 1}, taken=["a/shared_1"]), "a/shared_1_1")
        # A folder of the tree is taken as its files are, whoever names a file below it.
        self.assertEqual(self.shared({"a/x": 1, "b/x": 1}, taken=["a/shared_1/deep/er/keep.txt"]), "a/shared_1_1")
        self.assertEqual(self.shared({"a/x": 1, "b/x": 1}, taken=["a/shared_1/keep", "a/shared_1_1/keep"]), "a/shared_1_2")
        self.assertEqual(self.shared({"a/x": 1, "b/x": 2, "b/shared_1/y": 1}), "b/shared_1_1")  # (of a file that was read)
        self.assertEqual(self.shared({"a/x.c": 1, "b/x.c": 1}, taken=["a/shared_1.inc/keep", "a/shared_1"]), "a/shared_1_1.inc")

    def chain(self):
        """Four files of four units in a row: the first two share ``wave`` (192 characters a copy),
        the two in the middle ``tide`` (288), the last two ``reef`` (192)."""
        wave, tide, reef = passage("wave"), passage("tide", 12), passage("reef")
        return {"s1": [self.write("s1/f.c", wave)], "s2": [self.write("s2/f.c", wave, tide)],
                "s3": [self.write("s3/f.c", tide, reef)], "s4": [self.write("s4/f.c", reef)]}

    def test_a_component_within_the_cap_is_one_group_with_all_it_holds(self):
        result = self.groups(self.chain(), cap=1344)
        self.assertEqual((result["repeated"], result["saves"], result["left_out"]), (1344, 672, []))
        group, = result["groups"]
        self.assertEqual((group["files"], group["repeated"], group["saves"], group["host"]),
                         (["s1/f.c", "s2/f.c", "s3/f.c", "s4/f.c"], 1344, 672, "s2"))
        self.assertEqual(group["passages"], [{"file": "s1/f.c", "first": 1, "last": 8, "also_in": ["s2/f.c"]},
                                             {"file": "s2/f.c", "first": 1, "last": 20, "also_in": ["s1/f.c", "s3/f.c"]},
                                             {"file": "s3/f.c", "first": 1, "last": 20, "also_in": ["s2/f.c", "s4/f.c"]},
                                             {"file": "s4/f.c", "first": 1, "last": 8, "also_in": ["s3/f.c"]}])

    def test_a_component_over_the_cap_is_cut_between_the_files_that_share_the_least(self):
        result = self.groups(self.chain(), cap=1151)
        # The pair that shares the most stays together (480 + 480 characters); neither end (192) fits to it.
        group, = result["groups"]
        self.assertEqual({key: group[key] for key in KEYS}, {
            "id": "passages-1", "host": "s2", "units": ["s2", "s3"], "files": ["s2/f.c", "s3/f.c"],
            "file": "s2/shared_1.inc", "repeated": 576, "saves": 288,
            # Judged anew: the passages end where the lines are no longer copies inside the group.
            "passages": [{"file": "s2/f.c", "first": 9, "last": 20, "also_in": ["s3/f.c"]},
                         {"file": "s3/f.c", "first": 1, "last": 12, "also_in": ["s2/f.c"]}]})
        self.assertEqual(result["left_out"], [{"files": ["s1/f.c", "s4/f.c"], "reason": "cut", "saves": 672 - 288}])
        self.assertEqual((result["repeated"], result["saves"], result["files"]), (1344, 672, 4))  # of all files, as before

    def test_the_pieces_stay_within_the_cap_or_are_one_pair_and_what_the_cut_cost_is_said_once(self):
        units = self.chain()
        # 959: the middle pair is over it (480 + 480), each end fits to its neighbour (192 + 480).
        result = self.groups(units, cap=959)
        self.assertEqual([(group["id"], group["files"], group["repeated"], group["saves"], group["file"])
                          for group in result["groups"]],
                         [("passages-1", ["s1/f.c", "s2/f.c"], 384, 192, "s1/shared_1.inc"),
                          ("passages-2", ["s3/f.c", "s4/f.c"], 384, 192, "s3/shared_2.inc")])
        self.assertEqual([group["passages"][-1] for group in result["groups"]],
                         [{"file": "s2/f.c", "first": 1, "last": 8, "also_in": ["s1/f.c"]},
                          {"file": "s4/f.c", "first": 1, "last": 8, "also_in": ["s3/f.c"]}])
        self.assertEqual(result["left_out"], [{"files": [], "reason": "cut", "saves": 672 - 2 * 192}])
        # 671: no two files fit together, and a file alone repeats nothing. So of the files that are left alone
        # the two that share the most are a group all the same; no third file fits to a pair.
        for cap in (671, 0):
            result = self.groups(units, cap=cap)
            self.assertEqual([(group["id"], group["files"], group["repeated"], group["saves"], group["file"])
                              for group in result["groups"]], [("passages-1", ["s2/f.c", "s3/f.c"], 576, 288, "s2/shared_1.inc")])
            self.assertEqual(result["left_out"], [{"files": ["s1/f.c", "s4/f.c"], "reason": "cut", "saves": 672 - 288}])
        # 1343: all but the last file, which is the first that the pairs in their order (by path among equals) leave.
        result = self.groups(units, cap=1343)
        self.assertEqual(([group["files"] for group in result["groups"]], result["left_out"]),
                         ([["s1/f.c", "s2/f.c", "s3/f.c"]], [{"files": ["s4/f.c"], "reason": "cut", "saves": 192}]))
        for cap in (0, 400, 671, 672, 959, 960, 1151, 1152, 1343, 1344):
            with self.subTest(cap=cap):
                result = self.groups(units, cap=cap)
                self.assertTrue(all(group["repeated"] <= cap or len(group["files"]) == 2 for group in result["groups"]))
                self.assertEqual(sum(one["saves"] for one in result["groups"] + result["left_out"]), 672)
                self.assertEqual([one["reason"] for one in result["left_out"]], [] if cap == 1344 else ["cut"])

    def test_two_files_that_fit_to_no_other_are_a_group_whatever_they_hold(self):
        wave, tide = passage("wave"), passage("tide", 10)
        units = {"a": [self.write("a/x.c", wave, own("aown"), tide)], "b": [self.write("b/x.c", tide, own("bown"), wave)]}
        whole, = self.groups(units)["groups"]
        self.assertEqual((whole["files"], whole["repeated"], whole["saves"]), (["a/x.c", "b/x.c"], 864, 432))
        # Two files cannot be cut by files: over the cap they are the group they are within it.
        for cap in (863, 432, 0):
            with self.subTest(cap=cap):
                result = self.groups(units, cap=cap)
                self.assertEqual((result["groups"], result["left_out"]), ([whole], []))
        # What the author of such a group is told is bounded as it is for any group.
        with unittest.mock.patch.object(product_passages, "MAX_TOLD", 3):
            told, = self.groups(units, cap=0)["groups"]
        self.assertEqual((told["passages"], told["passages_more"], told["repeated"]), (whole["passages"][:3], 1, 864))
        # Only files of different units are such a pair: two of one unit repeat nothing a group could hold, and
        # the first of them by its path is free for the file of another unit. The other is what the cut cost.
        units = {"a": [self.write("a/x.c", wave), self.write("a/y.c", own("aown"), wave)], "b": [self.write("b/x.c", wave)]}
        result = self.groups(units, cap=0)
        self.assertEqual([(group["files"], group["repeated"], group["saves"]) for group in result["groups"]],
                         [(["a/x.c", "b/x.c"], 384, 192)])
        self.assertEqual(result["left_out"], [{"files": ["a/y.c"], "reason": "cut", "saves": 384 - 192}])
        # A file that fits to another within the cap is no longer alone: the cut's pieces stay as they are, and
        # the file that fits to none of them is left out (384 + 192 within the cap of 600, the third file not).
        units = {"a": [self.write("a/x.c", wave, own("aown"), wave)], "b": [self.write("b/x.c", wave)],
                 "c": [self.write("c/x.c", wave, own("cown"), wave)]}
        result = self.groups(units, cap=600)
        self.assertEqual([group["files"] for group in result["groups"]], [["a/x.c", "b/x.c"]])
        self.assertEqual([(one["files"], one["reason"]) for one in result["left_out"]], [(["c/x.c"], "cut")])

    def overlap(self, more=()):
        """Three files of three units around ten lines: the first holds the first six, the second
        all ten, the third the last six (and ``more`` before them); the first has ``more`` at its end."""
        rows = passage("rows", 10)
        return {"s1": [self.write("s1/f.c", rows[:6], own("s1ow"), more)], "s2": [self.write("s2/f.c", rows)],
                "s3": [self.write("s3/f.c", more, rows[4:])]}

    def test_what_is_left_of_a_passage_below_six_lines_inside_a_piece_is_none(self):
        units = self.overlap()
        whole, = self.groups(units)["groups"]
        self.assertEqual((whole["repeated"], whole["saves"]), (144 + 240 + 144, 288))
        # The file in the middle fits to neither end (240 + 144), the ends fit together, and share two lines.
        result = self.groups(units, cap=300)
        self.assertEqual((result["groups"], result["left_out"]),
                         ([], [{"files": ["s1/f.c", "s2/f.c", "s3/f.c"], "reason": "cut", "saves": 288}]))

    def test_a_line_whose_copy_inside_the_piece_was_dropped_is_no_copy_either(self):
        units = self.overlap(passage("wave"))
        result = self.groups(units, cap=700)
        # The ends share ``wave`` and two of the ten lines. In the first file those two stand alone and are dropped;
        # in the third they follow ``wave`` in one run, and are cut from it because their copies are gone.
        group, = result["groups"]
        self.assertEqual((group["files"], group["repeated"], group["saves"]), (["s1/f.c", "s3/f.c"], 2 * 192, 192))
        self.assertEqual(group["passages"], [{"file": "s1/f.c", "first": 8, "last": 15, "also_in": ["s3/f.c"]},
                                             {"file": "s3/f.c", "first": 1, "last": 8, "also_in": ["s1/f.c"]}])
        self.assertEqual(result["left_out"], [{"files": ["s2/f.c"], "reason": "cut", "saves": 480 - 192}])

    def test_the_answer_is_the_same_in_whatever_order_the_units_and_their_files_are_given(self):
        units = self.chain()
        for name, lines in (("s1/g.c", passage("deep", 9)), ("s3/g.c", passage("deep", 9)), ("s2/h.c", passage("wave"))):
            units[name[:2]].append(self.write(name, own("o" + name[1] + name[3] + "w", 2), lines))
        turned = {unit: list(reversed(units[unit])) for unit in reversed(list(units))}
        self.assertEqual(json.dumps(self.find(turned)), json.dumps(self.find(units)))
        for cap in (product_passages.CAP, 1343, 959, 500):
            with self.subTest(cap=cap):
                self.assertEqual(json.dumps(self.groups(turned, cap=cap)), json.dumps(self.groups(units, cap=cap)))

    def test_a_group_lists_so_many_passages_and_says_how_many_more_it_has(self):
        wave, tide = passage("wave"), passage("tide", 10)
        units = {"a": [self.write("a/x.c", wave, own("aown"), tide)], "b": [self.write("b/x.c", tide, own("bown"), wave)]}
        group, = self.groups(units)["groups"]
        self.assertEqual((len(group["passages"]), "passages_more" in group), (4, False))
        with unittest.mock.patch.object(product_passages, "MAX_TOLD", 3):
            told, = self.groups(units)["groups"]
        self.assertEqual((told["passages"], told["passages_more"]), (group["passages"][:3], 1))
        self.assertEqual((told["repeated"], told["saves"]), (group["repeated"], group["saves"]))  # of all its passages


class LadderTests(Tree):
    """Passages of seven lines, each of which shares its first six lines with the one before it and
    its last six with the next. Seven lines in a row hold 130 characters here and six hold 115 or 90:
    a passage that loses one line is none, the next then loses the line it shared with that one
    alone, and so every passage falls after the one before it."""

    def ladder(self, steps, foot=False):
        """Two files of two units that hold ``steps`` such passages in turn, each before a line of
        its own, and at their ends eleven lines here and the last ten of them there, which stay a
        passage whatever falls before them (200 characters: ``steps`` is 5 beyond a multiple of 7, so
        that two of the ten are long). ``foot``: a third unit's file that holds the first passage
        whole, and so its first line a second time."""
        assert steps % 7 == 5
        rows = [passage("r%03d" % number, 1, 40 if number % 7 == 0 else 15)[0] for number in range(steps + 12)]
        parts = {"a": [], "b": []}
        for step in range(1, steps + 3):
            parts["ab"[step % 2]] += [rows[step:step + 7 if step <= steps else None], own("o%03d" % step)]
        units = {unit: [self.write(unit + "/s.c", *lines)] for unit, lines in parts.items()}
        self.ends = {name: sum(map(len, parts[name[0]])) - 1 for name in ("a/s.c", "b/s.c")}  # the last line of a passage
        return {**units, "c": [self.write("c/s.c", rows[1:8])]} if foot else units

    def left(self):
        """What is left of a ladder: in both files the ten lines before the last."""
        return [{"file": name, "first": self.ends[name] - 9, "last": self.ends[name], "also_in": [other]}
                for name, other in (("a/s.c", "b/s.c"), ("b/s.c", "a/s.c"))]

    def test_a_passage_that_is_none_takes_the_next_with_it_and_so_on_to_the_end(self):
        for steps in (5, 12, 40):
            with self.subTest(steps=steps):
                found = self.find(self.ladder(steps))
                figures = product_passages.measure(found)
                # The first passage shares its first line with nobody, and is six lines of 115 characters.
                self.assertEqual((figures["repeated"], figures["saves"]), (2 * 200, 200))
                group, = product_passages.groups(found)["groups"]
                self.assertEqual(group["passages"], self.left())

    def test_with_a_copy_of_its_first_passage_the_whole_ladder_stands(self):
        figures = product_passages.measure(self.find(self.ladder(5, foot=True)))
        # Five passages of 130 characters, eleven lines (215) and ten (200), and the copy of the first.
        self.assertEqual(figures["repeated"], 5 * 130 + 215 + 200 + 130)
        self.assertEqual(figures["units"]["c"], {"characters": 130, "repeated": 130})

    def test_a_piece_cut_from_the_copy_that_held_its_first_passage_loses_the_ladder(self):
        for steps in (5, 40):
            with self.subTest(steps=steps):
                found = self.find(self.ladder(steps, foot=True))
                everything = product_passages.measure(found)["repeated"]
                # A cap that the two long files just fit in: the third file is cut off, and with it the second copy
                # of the first passage's first line. Judged without it, the passages fall as they do without the file.
                result = product_passages.groups(found, cap=everything - 130)
                group, = result["groups"]
                self.assertEqual((group["files"], group["repeated"], group["saves"]), (["a/s.c", "b/s.c"], 2 * 200, 200))
                self.assertEqual(group["passages"], self.left())
                self.assertEqual(result["left_out"], [{"files": ["c/s.c"], "reason": "cut", "saves": result["saves"] - 200}])
                self.assertEqual(len(product_passages.groups(found, cap=everything)["groups"][0]["files"]), 3)

    def test_the_lines_of_a_file_are_passed_over_as_often_whatever_the_number_of_passages_that_fall(self):
        def passes(steps, foot, **more):
            units = self.ladder(steps, foot)
            with unittest.mock.patch.object(product_passages, "_runs", wraps=product_passages._runs) as runs:
                found = self.find(units)
                looked = runs.call_count
                product_passages.groups(found, **more)
            return looked, runs.call_count - looked
        # Each file once to find the passages. For the groups each file twice a judgement: once to drop what is
        # no passage and once to list what is left (here the whole component, and where it is cut its two pieces).
        self.assertEqual(passes(5, False), (2, 4))
        self.assertEqual(passes(47, False), (2, 4))
        for steps in (5, 47):
            everything = product_passages.measure(self.find(self.ladder(steps, foot=True)))["repeated"]
            self.assertEqual(passes(steps, True, cap=everything - 130), (3, 12), steps)


class SmallTests(Tree):
    """A group that would save less than MIN_SAVES characters is no group: it is left out as small."""

    def setUp(self):
        super().setUp()
        self.write("a/x.c", passage("near", 16, 25), own("aaaa"))
        self.write("b/x.c", passage("near", 16, 25), own("bbbb"))
        self.write("a/y.c", passage("less", 8, 25), own("cccc"))
        self.write("c/y.c", passage("less", 8, 25), own("dddd"))
        self.units = {"a": ["a/x.c", "a/y.c"], "b": ["b/x.c"], "c": ["c/y.c"]}

    def test_a_group_below_the_floor_is_left_out_as_small_and_takes_no_number(self):
        self.assertEqual(product_passages.MIN_SAVES, 0)  # (the tests' own; the module's is 400)
        with unittest.mock.patch.object(product_passages, "MIN_SAVES", 400):
            result = self.groups(self.units)
        group, = result["groups"]
        self.assertEqual((group["id"], group["files"], group["saves"], group["file"]),
                         ("passages-1", ["a/x.c", "b/x.c"], 400, "a/shared_1.inc"))
        self.assertEqual(result["left_out"], [{"files": ["a/y.c", "c/y.c"], "reason": "small", "saves": 200}])
        self.assertEqual(result["saves"], 600)  # of all files, as before: the groups' and what is left out
        # One character more on the floor, and the first is small too; a floor that is named is the one that counts.
        with unittest.mock.patch.object(product_passages, "MIN_SAVES", 401):
            self.assertEqual([entry["reason"] for entry in self.groups(self.units)["left_out"]], ["small", "small"])
            self.assertEqual(len(self.groups(self.units, least=200)["groups"]), 2)

    def test_a_small_group_makes_no_unit_need_another(self):
        # The passage that a/z.c shares stands twice in c: c holds the most of it and hosts. Were the small group
        # of a/y.c and c/y.c a group (a would host it, the first by id), c would need a from then on and could not.
        self.write("a/z.c", passage("more", 16, 25), own("eeee"))
        self.write("c/z.c", passage("more", 16, 25), own("ffff"))
        self.write("c/w.c", passage("more", 16, 25), own("gggg"))
        units = {**self.units, "a": ["a/x.c", "a/y.c", "a/z.c"], "c": ["c/y.c", "c/z.c", "c/w.c"]}

        def host(least):
            return {tuple(group["files"]): group["host"] for group in self.groups(units, least=least)["groups"]}[
                ("a/z.c", "c/w.c", "c/z.c")]
        self.assertEqual((host(400), host(0)), ("c", "a"))


class FloorTests(unittest.TestCase):
    def test_the_floor_is_four_hundred_characters_where_none_is_named(self):
        self.assertEqual(product_passages.MIN_SAVES, 400)


class LimitTests(Tree):
    """The limits as the module has them, each where a tree is just within it and just beyond it."""

    def test_the_limits_are_those_the_module_names(self):
        self.assertEqual((product_passages.MIN_LINES, product_passages.MIN_CHARACTERS), (6, 120))
        self.assertEqual((product_passages.CAP, product_passages.MAX_FILE, product_passages.MAX_TOLD),
                         (120_000, 2 * 1024 * 1024, 400))

    def test_a_component_of_more_than_120_000_repeated_characters_is_cut(self):
        long = [line for number in range(4) for line in passage("p%03d" % number, 100, 100)]   # 40,000 characters
        half = [line for number in range(2) for line in passage("q%03d" % number, 100, 100)]   # 20,000
        units = {"a": [self.write("a/x.c", long)], "b": [self.write("b/x.c", long, own("bown"), half)],
                 "c": [self.write("c/x.c", half)]}
        result = self.groups(units)
        group, = result["groups"]
        self.assertEqual((group["files"], group["repeated"], result["left_out"]), (["a/x.c", "b/x.c", "c/x.c"], 120_000, []))
        # One line of 100 characters more in the second passage: the file that holds only that fits no longer.
        more = passage("more", 1, 100)
        units = {**units, "b": [self.write("b/x.c", long, own("bown"), half, more)], "c": [self.write("c/x.c", half, more)]}
        result = self.groups(units)
        group, = result["groups"]
        self.assertEqual((group["files"], group["repeated"], result["repeated"]), (["a/x.c", "b/x.c"], 80_000, 120_200))
        self.assertEqual(result["left_out"], [{"files": ["c/x.c"], "reason": "cut", "saves": 20_100}])

    def test_a_file_of_two_mebibytes_is_read_and_one_of_a_byte_more_is_not(self):
        wave = "".join(line + "\n" for line in passage("wave")).encode()
        units = {"a": [self.write("a/x.c", passage("wave"))], "b": ["b/x.c"]}
        (self.root / "b").mkdir()
        for size, repeated in ((2 * 1024 * 1024, 2 * 192), (2 * 1024 * 1024 + 1, 0)):
            (self.root / "b/x.c").write_bytes(wave + b" " * (size - len(wave)))
            found = self.find(units)
            self.assertEqual((len(found["files"]), product_passages.measure(found)["repeated"]), (2 if repeated else 1, repeated))

    def test_a_group_lists_four_hundred_passages(self):
        def group(count):
            parts = {unit: [part for number in range(count)
                            for part in (passage("%04d" % number, 6, 20), own("%s%03d" % (unit, number)))] for unit in "ab"}
            return self.groups({unit: [self.write(unit + "/x.c", *lines)] for unit, lines in parts.items()})["groups"][0]
        told = group(200)  # 200 passages in each of the two files
        self.assertEqual((len(told["passages"]), "passages_more" in told, told["repeated"]), (400, False, 400 * 120))
        told = group(201)
        self.assertEqual((len(told["passages"]), told["passages_more"], told["repeated"]), (400, 2, 402 * 120))
        self.assertEqual(told["passages"][-1], {"file": "b/x.c", "first": 7 * 198 + 1, "last": 7 * 198 + 6, "also_in": ["a/x.c"]})

    def rows(self, short=()):
        """Three files of three units around fourteen lines of 20 characters (``short``: one of 19
        in the place of the tenth): the first holds the first ten, the second all, the third the
        last ten. So the first and the third share the six in the middle."""
        rows = passage("rows", 14, 20)
        rows[9:10] = short or rows[9:10]
        return {"s1": [self.write("s1/f.c", rows[:10])], "s2": [self.write("s2/f.c", rows)],
                "s3": [self.write("s3/f.c", rows[4:])]}

    def test_what_is_left_of_a_passage_below_120_characters_inside_a_piece_is_none(self):
        # The file in the middle fits to neither end (280 + 200 characters), the ends fit together (400).
        result = self.groups(self.rows(), cap=400)
        group, = result["groups"]
        self.assertEqual((group["files"], group["repeated"], group["saves"]), (["s1/f.c", "s3/f.c"], 2 * 120, 120))
        self.assertEqual(group["passages"], [{"file": "s1/f.c", "first": 5, "last": 10, "also_in": ["s3/f.c"]},
                                             {"file": "s3/f.c", "first": 1, "last": 6, "also_in": ["s1/f.c"]}])
        self.assertEqual(result["left_out"], [{"files": ["s2/f.c"], "reason": "cut", "saves": 400 - 120}])
        # With a character less the six lines the ends share are no passage, and no file is in a group.
        result = self.groups(self.rows(passage("less", 1, 19)), cap=400)
        self.assertEqual((result["groups"], result["left_out"]),
                         ([], [{"files": ["s1/f.c", "s2/f.c", "s3/f.c"], "reason": "cut", "saves": 400 - 2}]))
        self.assertEqual(len(self.groups(self.rows(passage("less", 1, 19)))["groups"][0]["files"]), 3)  # (uncut: one group)

    def test_what_is_left_out_stands_in_the_order_of_the_components_and_a_cut_behind_the_small_groups_of_its_component(self):
        near, late, deep = passage("near"), passage("late"), passage("deep", 10)
        units = {"a": [self.write("a/x.c", near)], "b": [self.write("b/x.c", near)],
                 "s1": [self.write("s1/f.c", passage("wave"))],
                 "s2": [self.write("s2/f.c", passage("wave"), passage("tide", 12))],
                 "s3": [self.write("s3/f.c", passage("tide", 12), passage("reef"))],
                 "s4": [self.write("s4/f.c", passage("reef"))],
                 "t1": [self.write("t1/x.c", late)], "t2": [self.write("t2/x.c", late)],
                 "z1": [self.write("z1/x.c", deep)], "z2": [self.write("z2/x.c", deep)]}
        # The four files in the middle are cut into two pairs (see GroupTests), each of which saves 192 characters,
        # as the pairs before and behind them do: one character below the floor that is named here.
        result = self.groups(units, cap=959, least=193)
        self.assertEqual([group["files"] for group in result["groups"]], [["z1/x.c", "z2/x.c"]])
        self.assertEqual(result["left_out"], [
            {"files": ["a/x.c", "b/x.c"], "reason": "small", "saves": 192},
            {"files": ["s1/f.c", "s2/f.c"], "reason": "small", "saves": 192},
            {"files": ["s3/f.c", "s4/f.c"], "reason": "small", "saves": 192},
            {"files": [], "reason": "cut", "saves": 672 - 2 * 192},
            {"files": ["t1/x.c", "t2/x.c"], "reason": "small", "saves": 192}])
        self.assertEqual(result["saves"], sum(one["saves"] for one in result["groups"] + result["left_out"]))


class MainTests(Tree):
    def setUp(self):
        super().setUp()
        wave = passage("wave")
        self.write("a/x.c", own("aown", 2), wave)   # 222 characters
        self.write("b/x.c", wave)                   # 192
        self.write("notes.txt", ["some notes"])     # 9
        self.write(".cache/x.c", wave)              # below a folder whose name starts with a dot: not looked at

    def run_main(self, *arguments):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            status = product_passages.main([str(self.root), *arguments])
        return status, printed.getvalue()

    def test_the_figures_of_a_tree_are_printed_one_a_line(self):
        status, printed = self.run_main("--depth", "1")
        self.assertEqual(status, 0)
        self.assertEqual(printed.splitlines(), ["files: 3", "characters: 423", "repeated: 384 (90.8 %)",
                                                "saves: 192 (45.4 %)", "groups: 1", "left out: 0"])
        self.assertEqual(self.run_main(), (status, printed))  # one folder names a unit where nothing is said

    def test_json_is_what_groups_answers_without_the_passages(self):
        status, printed = self.run_main("--json")
        result = json.loads(printed)
        self.assertEqual(status, 0)
        whole = self.groups({".": ["notes.txt"], "a": ["a/x.c"], "b": ["b/x.c"]})
        for group in whole["groups"]:
            del group["passages"]
        self.assertEqual(result, whole)
        self.assertEqual((result["files"], [group["units"] for group in result["groups"]]), (3, [["a", "b"]]))

    def test_a_unit_is_as_many_folders_of_a_path_as_the_depth_says(self):
        wave = passage("deep", 9)
        self.write("c/one/x.c", wave)
        self.write("c/two/x.c", wave)
        self.assertEqual(json.loads(self.run_main("--json")[1])["repeated"], 384)  # both are of the unit c
        result = json.loads(self.run_main("--json", "--depth", "2")[1])
        self.assertEqual((result["repeated"], [group["units"] for group in result["groups"]]),
                         (384 + 2 * 216, [["a", "b"], ["c/one", "c/two"]]))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_main("--depth", "0")

    def test_the_units_of_a_manifest_are_its_capabilities_with_their_files_and_their_needs(self):
        manifest = self.root.parent / "manifest.json"
        capabilities = [{"id": "product", "paths": [], "depends_on": []},
                        {"id": "unit-a", "files": ["a/x.c"], "depends_on": ["unit-b"]},
                        {"id": "unit-b", "paths": ["b/x.c"], "depends_on": []},  # as a generated manifest writes a unit
                        {"id": "unit-c", "files": []}]
        manifest.write_text(json.dumps({"schema_version": 1, "capabilities": capabilities}))
        result = json.loads(self.run_main("--manifest", str(manifest), "--json")[1])
        self.assertEqual((result["files"], result["characters"], result["repeated"]), (2, 414, 384))
        self.assertEqual([(group["host"], group["units"], group["file"]) for group in result["groups"]],
                         [("unit-b", ["unit-b", "unit-a"], "b/shared_1.inc")])

    def test_of_a_git_work_tree_the_files_git_lists_are_measured(self):
        git = ["git", "-C", str(self.root)]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "add", "a/x.c", "notes.txt"], check=True)
        self.assertEqual(json.loads(self.run_main("--json")[1])["files"], 2)  # b/x.c only lies there
        subprocess.run([*git, "add", "b/x.c"], check=True)
        result = json.loads(self.run_main("--json")[1])
        self.assertEqual((result["files"], result["repeated"]), (3, 384))

    def test_the_module_runs_as_a_program_and_prints_the_same_under_any_hash_seed(self):
        for name, lines in (("c/y.c", passage("tide", 10)), ("d/y.c", passage("tide", 10)), ("d/x.c", passage("wave"))):
            self.write(name, lines)
        expected = self.run_main("--json")[1]
        source = str(Path(product_passages.__file__).resolve().parents[1])
        for seed in ("0", "1", "4711"):
            with self.subTest(seed=seed):
                # (--least 0: the program of its own has the module's floor, and these passages are a few lines.)
                ran = subprocess.run([sys.executable, "-m", "nanolize.product_passages", str(self.root), "--json", "--least", "0"],
                                     env={**os.environ, "PYTHONPATH": source, "PYTHONHASHSEED": seed},
                                     capture_output=True, text=True, timeout=120)
                self.assertEqual((ran.returncode, ran.stdout), (0, expected), ran.stderr)


if __name__ == "__main__":
    unittest.main()
