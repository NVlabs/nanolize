# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lines of a render's code that never ran (nanolize.product_coverage): what is read of clang's
counts, where a count's relative name is laid, the ranges that are told, how they are found again
by their text in a file that changed, and one build with each real compiler."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

from nanolize import product_coverage

from test_product_coverage import Scratch

# What llvm-cov prints of one count file (``llvm-cov gcov -b -t -m``), shortened: a header whose inline
# function never ran, and a program with a branch that never ran.
PRINTED = """\
        -:    0:Source:%(header)s
        -:    0:Graph:main-main.gcno
        -:    0:Data:main-main.gcda
        -:    0:Runs:1
        -:    1:#ifndef COMMON_H
function used(int) called 10 returned 100%% blocks executed 66%%
       10:    3:static inline int used(int x) {
       10:    4:    if (x > 100) {
branch  0 taken 0%% (fallthrough)
branch  1 taken 100%%
    #####:    5:        x -= 100;
    =====:    6:        x *= 2;
        -:    7:    }
       10:    8:    return x + 1;
        -:    9:}
function unused(int) called 0 returned 0%% blocks executed 0%%
    #####:   10:static inline int unused(int x) {
    #####:   11:    return x * 3;
        -:   12:}
        -:    0:Source:%(program)s
        -:    0:Graph:main-main.gcno
        -:    0:Data:main-main.gcda
function main called 1 returned 100%% blocks executed 87%%
        1:    6:int main(int argc, char **argv) {
        1:   11:    if (argc > 5) {
        -:   12:        /* function nobody called 0 returned 0%% blocks executed 0%% */
    #####:   13:        total = spare(total);
        1:   16:    printf("%%d\\n", total);
"""


class TextTests(unittest.TestCase):
    def test_llvm_covs_text_is_read_as_gcovs_answer_is(self):
        read = product_coverage._text(PRINTED % {"header": "common.h", "program": "/abs/main.c"})
        self.assertEqual([entry["file"] for entry in read["files"]], ["common.h", "/abs/main.c"])
        header, program = read["files"]
        self.assertEqual(header["functions"], [
            {"demangled_name": "used(int)", "start_line": 3, "end_line": 3, "execution_count": 10},
            {"demangled_name": "unused(int)", "start_line": 10, "end_line": 10, "execution_count": 0}])
        # A line without code (-) has no count; one that never ran (##### and =====) has the count 0.
        self.assertEqual([(line["line_number"], line["count"]) for line in header["lines"]],
                         [(3, 10), (4, 10), (5, 0), (6, 0), (8, 10), (10, 0), (11, 0)])
        # A line of the source that reads like llvm-cov's own line about a function stands behind its count.
        self.assertEqual([function["demangled_name"] for function in program["functions"]], ["main"])
        self.assertEqual([(line["line_number"], line["count"]) for line in program["lines"]],
                         [(6, 1), (11, 1), (13, 0), (16, 1)])

    def test_text_that_names_no_source_is_no_answer(self):
        self.assertEqual(product_coverage._text("main-main.gcno: No such file or directory\n"), {"files": []})
        self.assertEqual(product_coverage._text("    #####:    5:        x -= 100;\n"), {"files": []})


class ClangTests(Scratch):
    def llvm_cov(self, **printed):
        """A stand-in of llvm-cov that prints, for a count file, the text written beside it, file by file, and
        as the real one does: the lines of a file only where it can open the file from where it was started."""
        for name, text in printed.items():
            (self.tree / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tree / (name + ".gcda")).write_bytes(b"")
            (self.tree / (name + ".gcda.txt")).write_text(text, encoding="utf-8")
        tool = self.top / "tools" / "llvm-cov"
        tool.parent.mkdir(parents=True, exist_ok=True)
        tool.write_text("#!%s\nimport os, sys\nif sys.argv[1:5] != ['gcov', '-b', '-t', '-m']:\n    sys.exit(2)\n"
                        "shown = True\nfor line in open(sys.argv[5] + '.txt'):\n"
                        "    if ':Source:' in line:\n        shown = os.path.isfile(line.split(':Source:', 1)[1].strip())\n"
                        "    if shown or ':    0:' in line:\n        sys.stdout.write(line)\n" % sys.executable, encoding="utf-8")
        tool.chmod(0o755)
        return str(tool)

    def started(self, *directories, kind="clang"):
        """The note of the wrappers: each started in one of these directories and asked to write there, or
        (a pair) asked to write into another."""
        (self.home / "data" / ("ran-" + kind)).write_text("".join(
            "%s\t%s\n" % (path if isinstance(path, tuple) else (path, "a.o")) for path in directories))

    def source(self, *names):
        for name in names:
            (self.tree / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tree / name).write_text("int x;\n" * 20, encoding="utf-8")  # (of the length the counts speak of)

    def test_clangs_counts_are_read_by_llvm_cov_and_a_relative_name_is_laid_where_the_compiler_was_started(self):
        self.source("src/common.h", "src/main.c", "common.h")
        reader = self.llvm_cov(**{"build/main-main": PRINTED % {"header": "common.h", "program": str(self.tree / "src/main.c")}})
        self.started((self.tree / "src", "../build/main.o"), (self.tree / "src", "../build/main.o"), (self.tree, "other.o"))
        found = product_coverage.collect(self.tree, self.home, ["src/common.h", "src/main.c", "common.h"],
                                         gcov=str(self.top / "no-gcov"), llvm_cov=reader)
        self.assertEqual(found["unrun"], {"src/common.h": [{"name": "unused(int)", "line": 10}]})
        self.assertEqual(found["lines"], {
            "src/common.h": {"never": [[5, 6], [10, 11]], "ran": [[3, 4], [8, 8]], "whole": []},
            "src/main.c": {"never": [[13, 13]], "ran": [[6, 6], [11, 11], [16, 16]], "whole": []}})
        # The header of the same name at the top was not what the compiler read: nothing is said of it.
        self.assertEqual((found["nothing_for"], found["languages"]["c"]), (["common.h"], True))

    def test_a_count_file_is_read_where_the_compiler_that_wrote_beside_it_started_and_two_such_places_say_nothing(self):
        self.source("a/common.h", "b/common.h", "a/main.c", "b/main.c")
        text = PRINTED % {"header": "common.h", "program": "main.c"}
        reader = self.llvm_cov(**{"a/main-main": text})
        self.started(self.tree / "a", self.tree / "b")
        files = ["a/common.h", "a/main.c", "b/common.h", "b/main.c"]
        found = product_coverage.collect(self.tree, self.home, files, llvm_cov=reader)
        # Both scenes were compiled where they stand and wrote there; the counts beside scene a are scene a's.
        self.assertEqual((sorted(found["lines"]), found["nothing_for"]), (["a/common.h", "a/main.c"], ["b/common.h", "b/main.c"]))
        self.assertNotIn("silent", found)
        # A second compiler, started in b, wrote into a as well: the name could be either file's, and counts
        # that are laid on the wrong file name what ran. Nothing is said of any compiled file, and the answer
        # says that it is for want of counts.
        self.started(self.tree / "a", self.tree / "b", (self.tree / "b", "../a/extra.o"), (self.top, "x.o"))
        found = product_coverage.collect(self.tree, self.home, files, llvm_cov=reader)
        self.assertEqual((found["lines"], found["unrun"], found["nothing_for"], found["silent"]), ({}, {}, files, files))
        # Counts in a directory no note names: every directory a compiler started in is tried, with the same end.
        self.started(self.tree / "a", self.tree / "b")
        (self.tree / "a" / "main-main.gcda").rename(self.tree / "main-main.gcda")
        (self.tree / "a" / "main-main.gcda.txt").rename(self.tree / "main-main.gcda.txt")
        found = product_coverage.collect(self.tree, self.home, files, llvm_cov=reader)
        self.assertEqual((found["lines"], found["unrun"], found["nothing_for"]), ({}, {}, files))

    def test_a_reading_that_lists_no_line_of_a_file_of_the_tree_is_no_reading(self):
        # The compiler was started at the top and wrote into build/: from build/ the reader opens neither file,
        # names both and lists nothing, which would read as two files all of whose code ran.
        self.source("common.h", "src/main.c")
        reader = self.llvm_cov(**{"build/main": PRINTED % {"header": "common.h", "program": "src/main.c"}})
        self.started((self.tree, "build/main.o"))
        found = product_coverage.collect(self.tree, self.home, ["common.h", "src/main.c"], llvm_cov=reader)
        self.assertEqual(found["unrun"], {"common.h": [{"name": "unused(int)", "line": 10}]})
        self.assertEqual(sorted(found["lines"]), ["common.h", "src/main.c"])
        # Where the only directory a compiler started in is one the files do not open from, the counts are not read.
        self.started((self.tree / "build", "main.o"))
        found = product_coverage.collect(self.tree, self.home, ["common.h", "src/main.c"], llvm_cov=reader)
        self.assertEqual((found["unrun"], found["lines"], found["nothing_for"], found["silent"]),
                         ({}, {}, ["common.h", "src/main.c"], ["common.h", "src/main.c"]))

    def test_a_compiler_that_was_asked_to_write_nothing_by_name_wrote_where_it_started(self):
        # The top's main.c and sub/main.c, each compiled where it stands without -o (noted with no output), and
        # one compiled with the output joined to -o: the counts beside each are read where its compiler started.
        (self.home / "data" / "ran-clang").write_text("%s\t\n%s/sub\t\n%s\tbuild/joined.o\n" % ((self.tree,) * 3))
        self.assertEqual(product_coverage._started(self.home, "clang"),
                         [(str(self.tree), str(self.tree), "", False), (str(self.tree / "sub"), str(self.tree / "sub"), "", False),
                          (str(self.tree), str(self.tree / "build"), "joined", False)])
        self.source("main.c", "common.h", "sub/main.c", "sub/common.h")
        text = PRINTED % {"header": "common.h", "program": "main.c"}
        reader = self.llvm_cov(**{"main": text})
        found = product_coverage.collect(self.tree, self.home, ["common.h", "main.c", "sub/common.h", "sub/main.c"], llvm_cov=reader)
        self.assertEqual((sorted(found["lines"]), found["nothing_for"]), (["common.h", "main.c"], ["sub/common.h", "sub/main.c"]))

    def test_a_note_that_cannot_hold_every_start_says_nothing_and_the_same_start_counts_once(self):
        self.source("src/main.c")
        reader = self.llvm_cov(**{"build/main-main": PRINTED % {"header": "/usr/x.h", "program": str(self.tree / "src/main.c")}})
        note = self.home / "data" / "ran-clang"
        note.write_text(("%s\tmain.o\n" % self.tree) * 50000 + "relative/place\tx.o\n\n")
        self.assertEqual(product_coverage._started(self.home, "clang"), [(str(self.tree), str(self.tree), "main", False)])
        self.assertEqual(sorted(product_coverage.collect(self.tree, self.home, ["src/main.c"], llvm_cov=reader)["lines"]),
                         ["src/main.c"])
        with mock.patch.object(product_coverage, "MAX_STARTED", 3):
            note.write_text("".join("%s/d%d\tmain.o\n" % (self.tree, number) for number in range(5)))
            self.assertIs(product_coverage._started(self.home, "clang"), False)
            found = product_coverage.collect(self.tree, self.home, ["src/main.c"], llvm_cov=reader)
            self.assertEqual((found["lines"], found["silent"]), ({}, ["src/main.c"]))
        with mock.patch.object(product_coverage, "MAX_NOTES", 10):
            self.assertIs(product_coverage._started(self.home, "clang"), False)
        note.unlink()
        self.assertIsNone(product_coverage._started(self.home, "clang"))
        note.mkdir()  # no regular file: what the render left in its place is not read
        self.assertIs(product_coverage._started(self.home, "clang"), False)
        note.rmdir()
        note.symlink_to(self.tree / "src" / "main.c")
        self.assertIs(product_coverage._started(self.home, "clang"), False)
        # GNU's counts say where their compiler was started themselves: its note is read for no directory, and
        # one that cannot be trusted silences nothing.
        note.unlink()
        scene = self.counted("src/main.c", [("main", 1, 9, 1), ("spare", 11, 12, 0)], [(1, 1), (11, 0)])
        gcov = self.gcov(**{"gnu/a": {"current_working_directory": str(self.tree), "files": [scene]}})
        (self.tree / "build" / "main-main.gcda").unlink()
        with mock.patch.object(product_coverage, "MAX_STARTED", 3):
            (self.home / "data" / "ran-gnu").write_text("".join("%s\tobj/x%d.o\tcompiled\n" % (self.tree, number) for number in range(9)))
            self.assertIs(product_coverage._started(self.home, "gnu"), False)
            found = product_coverage.collect(self.tree, self.home, ["src/main.c"], gcov=gcov)
            self.assertEqual(found["unrun"], {"src/main.c": [{"name": "spare", "line": 11}]})

    def test_a_count_file_is_read_where_the_compiler_that_wrote_its_own_object_started(self):
        # Two compilers wrote into build/, one started at the top and one in tools/, each a main.c of its own.
        self.source("main.c", "common.h", "tools/main.c", "tools/common.h")
        text = PRINTED % {"header": "common.h", "program": "main.c"}
        reader = self.llvm_cov(**{"build/top_main": text})
        self.started((self.tree, "build/top_main.o"), (self.tree / "tools", "../build/tools_main.o"))
        files = ["common.h", "main.c", "tools/common.h", "tools/main.c"]
        found = product_coverage.collect(self.tree, self.home, files, llvm_cov=reader)
        # The counts lie beside the object under its name: they are the top's, whatever else was written there.
        self.assertEqual((sorted(found["lines"]), found["nothing_for"]), (["common.h", "main.c"], ["tools/common.h", "tools/main.c"]))
        # A program that was compiled and linked in one start: its counts carry the program's name before the source's.
        (self.tree / "build" / "top_main.gcda").rename(self.tree / "build" / "tools_main-main.gcda")
        (self.tree / "build" / "top_main.gcda.txt").rename(self.tree / "build" / "tools_main-main.gcda.txt")
        found = product_coverage.collect(self.tree, self.home, files, llvm_cov=reader)
        self.assertEqual(sorted(found["lines"]), ["tools/common.h", "tools/main.c"])

    def test_an_object_that_was_compiled_into_a_place_outside_the_tree_silences_compiled_code(self):
        scene = self.counted("src/a.c", [("main", 1, 9, 1), ("spare", 11, 12, 0)], [(1, 1), (11, 0)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [scene]}})
        (self.home / "data" / "ran-gnu").write_text("%s\tbuild/a.o\tcompiled\n%s\t../out/prog\t\n" % (self.tree, self.tree))
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov)
        self.assertEqual(found["unrun"], {"src/a.c": [{"name": "spare", "line": 11}]})  # (a link to a place outside compiled nothing)
        # film.o went to ../out: its counts lie where none is looked for, and what it ran of a header it shares
        # with a.o would be told as never run.
        (self.home / "data" / "ran-gnu").write_text("%s\tbuild/a.o\tcompiled\n%s\t../out/film.o\tcompiled\n" % (self.tree, self.tree))
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov)
        self.assertEqual((found["unrun"], found["lines"], found["silent"]), ({}, {}, ["src/a.c"]))

    def test_without_a_note_of_where_a_compiler_started_the_directories_above_the_counts_are_tried(self):
        self.source("a/common.h", "a/main.c", "common.h")
        reader = self.llvm_cov(**{"a/obj/main-main": PRINTED % {"header": "common.h", "program": "main.c"}})
        self.started()  # a wrapper ran, and its note holds no directory
        found = product_coverage.collect(self.tree, self.home, ["a/common.h", "a/main.c", "common.h"], llvm_cov=reader)
        # Only from a/ does the reader open both files: that is where their names are relative to.
        self.assertEqual((sorted(found["lines"]), found["nothing_for"]), (["a/common.h", "a/main.c"], ["common.h"]))
        # A main.c at the top as well: from the top the reader opens both names too, and they are other files.
        (self.tree / "main.c").write_text("int y;\n")
        found = product_coverage.collect(self.tree, self.home, ["a/common.h", "a/main.c", "common.h"], llvm_cov=reader)
        self.assertEqual((found["lines"], found["nothing_for"]), ({}, ["a/common.h", "a/main.c", "common.h"]))

    def test_a_render_that_used_both_kinds_of_compiler_says_nothing_of_compiled_code(self):
        self.source("src/main.c")
        reader = self.llvm_cov(**{"build/main-main": PRINTED % {"header": "/usr/x.h", "program": str(self.tree / "src/main.c")}})
        self.started(self.tree)
        one = product_coverage.collect(self.tree, self.home, ["src/main.c"], llvm_cov=reader)
        self.assertEqual((sorted(one["lines"]), one["languages"]["c"]), (["src/main.c"], True))
        # A GNU compiler ran too, and its reader would answer for the same count file: neither is asked.
        self.started(self.tree, kind="gnu")
        gcov = self.gcov(**{"build/main-main": {"current_working_directory": str(self.tree), "files": [
            self.counted("src/main.c", [("main", 6, 16, 1)], [(6, 1), (13, 0)])]}})
        alone = product_coverage.collect(self.tree, self.top / "another", ["src/main.c"], gcov=gcov)
        self.assertEqual(sorted(alone["lines"]), ["src/main.c"])
        both = product_coverage.collect(self.tree, self.home, ["src/main.c"], llvm_cov=reader, gcov=gcov)
        self.assertEqual((both["lines"], both["unrun"], both["nothing_for"], both["languages"]["c"]),
                         ({}, {}, ["src/main.c"], False))

    def test_a_reader_that_fails_or_is_not_there_leaves_nothing_said(self):
        self.source("src/main.c")
        self.llvm_cov(**{"build/main-main": PRINTED % {"header": "/usr/x.h", "program": str(self.tree / "src/main.c")}})
        self.started(self.tree)
        failing = self.program(self.top / "tools" / "failing", 'cat "$5.txt"; exit 3\n')
        for reader in (failing, str(self.top / "no-llvm-cov")):
            found = product_coverage.collect(self.tree, self.home, ["src/main.c"], llvm_cov=reader)
            self.assertEqual((found["lines"], found["nothing_for"]), ({}, ["src/main.c"]))


class GnuLinesTests(Scratch):
    def test_the_lines_of_a_file_are_kept_as_runs_and_a_line_ran_where_any_program_ran_it(self):
        functions = [("to8", 10, 13, 0), ("ease", 20, 23, 0)]
        one = self.counted("src/common.h", functions, [(10, 0), (11, 0), (12, 0), (20, 0), (21, 0)])
        two = self.counted("src/common.h", functions, [(10, 0), (11, 7), (12, 7), (20, 0), (21, 0)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [one]},
                            "build/b": {"current_working_directory": str(self.tree), "files": [two]}})
        found = product_coverage.collect(self.tree, self.home, ["src/common.h"], gcov=gcov)
        # to8 ran in the second program (its lines did): no line of it never ran, and it is no function to tell whole.
        self.assertEqual(found["lines"], {"src/common.h": {"never": [[10, 10], [20, 21]], "ran": [[11, 12]], "whole": [[20, 23]]}})
        self.assertEqual(found["unrun"], {"src/common.h": [{"name": "ease", "line": 20}]})
        self.assertEqual(product_coverage.ranges(found["lines"]["src/common.h"]), [[10, 10], [20, 23]])
        self.assertEqual(product_coverage.share(found["lines"]["src/common.h"]), {"counted": 5, "never": 3})

    def test_a_file_all_of_whose_code_ran_is_among_the_lines_and_tells_no_range(self):
        scene = self.counted("src/a.c", [("main", 1, 9, 1)], [(1, 1), (2, 5), (8, 1)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [scene]}})
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov)
        self.assertEqual(found["lines"], {"src/a.c": {"never": [], "ran": [[1, 2], [8, 8]], "whole": []}})
        self.assertEqual((product_coverage.ranges(found["lines"]["src/a.c"]), found["unrun"]), ([], {}))


class CountsTests(Scratch):
    def test_a_line_that_several_functions_hold_ran_as_often_as_all_of_them_together(self):
        # gcov lists a line once for each instance of a template: the first ran, the one listed last did not.
        entry = {"file": "src/t.cpp", "functions": [
            {"name": "twice<int>", "demangled_name": "int twice<int>(int)", "start_line": 2, "end_line": 6, "execution_count": 1},
            {"name": "twice<double>", "demangled_name": "double twice<double>(double)", "start_line": 2, "end_line": 6,
             "execution_count": 0}],
            "lines": [{"line_number": number, "count": times} for number, times in ((2, 1), (3, 1), (4, 1), (5, 0),
                                                                                    (2, 0), (3, 0), (4, 0), (5, 0))]}
        gcov = self.gcov(**{"build/t": {"current_working_directory": str(self.tree), "files": [entry]}})
        found = product_coverage.collect(self.tree, self.home, ["src/t.cpp"], gcov=gcov)
        self.assertEqual(found["lines"], {"src/t.cpp": {"never": [[5, 5]], "ran": [[2, 4]], "whole": []}})
        # (The instance that was never entered is not named either: lines it holds ran, and nothing says in which.)
        self.assertEqual(found["unrun"], {})

    def test_counts_that_name_a_line_no_source_has_cost_nothing_and_no_extent_reaches_beyond_the_file(self):
        (self.tree / "src" / "a.c").write_text("int f(void) {\n  return 1;\n}\n" * 4, encoding="utf-8")
        far = self.counted("src/a.c", [("f", 1, 3, 0), ("g", 4, 2 ** 31 - 1, 0), ("h", 2 ** 40, 2 ** 41, 0)],
                           [(1, 0), (2, 0), (4, 0), (2 ** 31 - 2, 0), (2 ** 40, 5)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [far]}})
        began = time.monotonic()
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov)
        self.assertLess(time.monotonic() - began, 10)
        # The file has twelve lines: what the counts say beyond them is not kept, and g is told to the file's end.
        self.assertEqual(found["lines"], {"src/a.c": {"never": [[1, 2], [4, 4]], "ran": [], "whole": [[1, 3], [4, 12]]}})
        self.assertEqual(product_coverage.ranges(found["lines"]["src/a.c"]), [[1, 12]])
        # A kept record that names such a run is read without it (the record is the job's own, and still read with care).
        self.assertEqual(product_coverage.union([{"lines": {"a.c": {"never": [[1, 2 ** 40]], "ran": [[3, 3]], "whole": [[1, 2 ** 40]]}}}])
                         ["lines"], {"a.c": {"never": [], "ran": [[3, 3]], "whole": []}})

    def test_many_functions_that_never_ran_beside_many_lines_that_ran_cost_little_and_a_pipe_in_a_sources_place_is_not_waited_for(self):
        began = time.monotonic()
        kept = product_coverage._spoken(range(1, 400001, 4), range(3, 400001, 4), ((first, first + 1) for first in range(1, 400001, 4)), 400000)
        self.assertLess(time.monotonic() - began, 20)
        self.assertEqual((len(kept["whole"]), kept["whole"][0], len(kept["never"])), (100000, [1, 2], 100000))
        os.mkfifo(self.tree / "src" / "pipe.c")
        began = time.monotonic()
        self.assertIsNone(product_coverage._length(self.tree / "src" / "pipe.c"))
        self.assertLess(time.monotonic() - began, 10)
        (self.tree / "src" / "three.c").write_text("a\nb\rc")
        self.assertEqual(product_coverage._length(self.tree / "src" / "three.c"), 3)
        with mock.patch.object(product_coverage, "MAX_SOURCE", 2):
            self.assertIsNone(product_coverage._length(self.tree / "src" / "three.c"))

    def test_what_node_recorded_is_read_only_where_a_script_is_asked_about(self):
        from nanolize import product_coverage_node
        with mock.patch.object(product_coverage_node, "read", side_effect=AssertionError("the records were read")):
            found = product_coverage.collect(self.tree, self.home, ["src/a.c", "tool.py"], gcov=str(self.top / "no-gcov"))
            self.assertEqual(found["nothing_for"], ["src/a.c", "tool.py"])
            with self.assertRaises(AssertionError):
                product_coverage.collect(self.tree, self.home, ["tools/frames.mjs"], gcov=str(self.top / "no-gcov"))

    def test_a_count_file_is_read_in_a_few_directories_at_most(self):
        started = []
        for number in range(product_coverage.MAX_TRIED + 1):
            (self.tree / ("d%d" % number)).mkdir()
            started.append((str(self.tree / ("d%d" % number)), str(self.tree / "out"), "", True))
        with mock.patch.object(product_coverage, "_read", side_effect=AssertionError("a reader was started")):
            self.assertIsNone(product_coverage._answers("llvm-cov", self.tree / "out" / "x.gcda", None, "clang", started, self.tree))
            with self.assertRaises(AssertionError):  # (one directory fewer: the reader is started)
                product_coverage._answers("llvm-cov", self.tree / "out" / "x.gcda", None, "clang", started[1:], self.tree)

    def test_a_line_number_no_source_has_is_not_believed(self):
        entry = self.counted("src/a.c", [("f", 1, 3, 0)], [(1, 0), (product_coverage.MAX_LINE + 1, 7)])
        found, lines, ends = {}, {}, {}
        product_coverage._add(found, lines, ends, {"current_working_directory": str(self.tree), "files": [entry]}, self.tree)
        self.assertEqual(lines, {"src/a.c": {1: 0}})

    def test_an_object_that_left_no_counts_and_whose_reading_fails_leaves_nothing_said_of_any_file(self):
        scene = self.counted("src/a.c", [("main", 1, 9, 1)], [(1, 1)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [scene]}})
        self.assertEqual(sorted(product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov)["lines"]), ["src/a.c"])
        (self.tree / "build" / "b.gcno").write_bytes(b"")  # compiled, no counts, and gcov answers nothing for it
        found = product_coverage.collect(self.tree, self.home, ["src/a.c", "src/b.c"], gcov=gcov)
        self.assertEqual((found["lines"], found["nothing_for"], found["silent"]), ({}, ["src/a.c", "src/b.c"], ["src/a.c", "src/b.c"]))

    def test_several_renders_say_nothing_of_a_file_whose_counts_are_missing_in_one(self):
        full = {"unrun": {"a.c": [{"name": "big_size_path", "line": 3}]}, "lines": {"a.c": {"never": [[3, 5]], "ran": [[1, 2]]},
                                                                                    "b.c": {"never": [[7, 7]], "ran": []}},
                "languages": {"c": True}, "nothing_for": ["x.glsl"]}
        probe = {"unrun": {}, "lines": {"b.c": {"never": [[7, 7]], "ran": []}}, "languages": {"c": True},
                 "nothing_for": ["a.c", "x.glsl"], "silent": ["a.c"]}
        found = product_coverage.union([full, probe])
        # In the probe's render the program of a.c left no counts: it may have run there, whatever the other says.
        self.assertEqual((found["unrun"], sorted(found["lines"]), found["nothing_for"], found["silent"]),
                         ({}, ["b.c"], ["a.c", "x.glsl"], ["a.c"]))
        # A file a render does not speak of for another reason (it was not compiled there) takes nothing away.
        probe = {**probe, "silent": []}
        self.assertEqual(sorted(product_coverage.union([full, probe])["lines"]), ["a.c", "b.c"])
        self.assertNotIn("silent", product_coverage.union([full, probe]))

    def test_a_compiler_that_the_sandbox_left_as_it_is_or_that_has_no_wrapper_says_nothing_of_compiled_code(self):
        scene = self.counted("src/a.c", [("main", 1, 9, 1), ("spare", 11, 12, 0)], [(1, 1), (11, 0)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [scene]}})
        wrapped = [{"real": "/usr/bin/gcc-13", "wrapper": str(self.top / "wrapped" / "over" / "1"), "mirror": "x", "kind": "gnu"}]
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov, wrapped=wrapped)
        self.assertEqual(found["unrun"], {"src/a.c": [{"name": "spare", "line": 11}]})
        # The sandbox of a step left the compiler as it is and said so beside its wrapper: an object of it has no
        # counts at all, and a header it shares with a counted object would have its functions named.
        (self.top / "wrapped" / "over").mkdir(parents=True)
        (self.top / "wrapped" / "over" / "1.refused").write_text("")
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov, wrapped=wrapped)
        self.assertEqual((found["unrun"], found["lines"], found["silent"]), ({}, {}, ["src/a.c"]))
        (self.top / "wrapped" / "over" / "1.refused").unlink()
        # A compiler of the recorded render for which no wrapper could be made at all: the same.
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov, wrapped=wrapped, unwrapped=True)
        self.assertEqual((found["unrun"], found["silent"]), ({}, ["src/a.c"]))


class NumberedTests(unittest.TestCase):
    def test_lines_are_numbered_as_the_compilers_number_them(self):
        # A carriage return alone ends a line for GNU's compiler and for clang; a form feed ends none.
        self.assertEqual(product_coverage.numbered(b"one\r\ntwo\rthree\nfour\x0cstill four\n\nsix"),
                         ["one", "two", "three", "four\x0cstill four", "", "six"])
        self.assertEqual((product_coverage.numbered(b""), product_coverage.numbered(b"\n"), product_coverage.numbered(b"a\n")),
                         ([], [""], ["a"]))


class RangesTests(unittest.TestCase):
    def test_a_range_reaches_across_a_few_lines_without_counts_and_never_across_one_that_ran(self):
        ranges = product_coverage.ranges
        self.assertEqual(ranges({"never": [[5, 6], [10, 11]], "ran": [[3, 4]], "whole": []}), [[5, 11]])  # three lines between
        self.assertEqual(ranges({"never": [[5, 6], [10, 11]], "ran": [[8, 8]], "whole": []}), [[5, 6], [10, 11]])
        self.assertEqual(ranges({"never": [[5, 6], [11, 11]], "ran": [], "whole": []}), [[5, 6], [11, 11]])  # four: declarations
        # A function that never ran is told whole, to its brace; a line that ran is in no range, whatever names it.
        self.assertEqual(ranges({"never": [[20, 21]], "ran": [], "whole": [[20, 23]]}), [[20, 23]])
        self.assertEqual(ranges({"never": [[20, 22]], "ran": [[21, 21]], "whole": [[20, 23]]}), [[20, 20], [22, 23]])

    def test_what_is_kept_of_a_file_never_says_of_a_line_that_ran_that_it_did_not(self):
        spoken = product_coverage._spoken
        self.assertEqual(spoken([5, 6, 7], [6], [(5, 9), (20, 23), (30, 30)]),
                         {"never": [[5, 5], [7, 7]], "ran": [[6, 6]], "whole": [[20, 23]]})
        self.assertEqual(spoken([], [], [(4, 4)]), None)  # an extent of one line says no more than the function's name

    def test_a_kept_record_of_any_shape_is_read_without_a_failure(self):
        for entry in (None, [], {"never": "x"}, {"never": [[3]], "ran": [[2, 1]], "whole": [[True, 4]]},
                      {"never": [[1, 1 << 40]]}, {"never": [["1", 2], [0, 3], [-4, -1]]}):
            self.assertEqual((product_coverage.ranges(entry), product_coverage.share(entry)), ([], {"counted": 0, "never": 0}))


ORIGINAL = """\
#include "common.h"
static int scale(int value) {
    if (value > 100) {
        value -= 100;
        value *= 2;
    }
    return value + 1;
}
static int spare_helper(int value) {
    return value * 3;
}
int main(void) { return scale(3); }
""".splitlines()
KEPT = {"never": [[4, 5], [9, 10]], "ran": [[2, 3], [7, 7], [12, 12]], "whole": [[9, 11]]}


class PlacedTests(unittest.TestCase):
    def test_an_unchanged_file_tells_its_ranges_with_their_numbers_and_their_text(self):
        told, more = product_coverage.told(ORIGINAL, [(ORIGINAL, KEPT)])
        self.assertEqual((told, more), ([
            {"lines": [4, 5], "text": ["value -= 100;", "value *= 2;"]},
            {"lines": [9, 11], "text": ["static int spare_helper(int value) {", "return value * 3;", "}"]}], 0))

    def test_lines_that_moved_are_found_by_their_text_and_told_where_they_stand_now(self):
        current = ["// two lines an author put in front", "", *ORIGINAL[:8], "int more(void);", *ORIGINAL[8:]]
        told, _ = product_coverage.told(current, [(ORIGINAL, KEPT)])
        self.assertEqual([entry["lines"] for entry in told], [[6, 7], [12, 14]])
        self.assertEqual(told[0]["text"], ["value -= 100;", "value *= 2;"])
        # Indented otherwise, the lines are the same lines.
        told, _ = product_coverage.told(["\t" + line.strip() for line in ORIGINAL], [(ORIGINAL, KEPT)])
        self.assertEqual([entry["lines"] for entry in told], [[4, 5], [9, 11]])

    def test_a_passage_in_a_file_the_original_does_not_hold_ran_where_it_ran_in_any_file_it_came_from(self):
        shared = ["#pragma once", *ORIGINAL[1:11]]
        told, _ = product_coverage.told(shared, [(ORIGINAL, KEPT)])
        self.assertEqual([entry["lines"] for entry in told], [[4, 5], [9, 11]])
        # In a second file that held the same passage, spare_helper ran: it is told of neither. The brace that
        # is left of it, which no count speaks of, is no range to tell.
        other = {"never": [[4, 5]], "ran": [[2, 3], [7, 7], [9, 10]], "whole": []}
        told, _ = product_coverage.told(shared, [(ORIGINAL, KEPT), (ORIGINAL, other)])
        self.assertEqual([entry["lines"] for entry in told], [[4, 5]])
        self.assertEqual(product_coverage.placed(shared, [(ORIGINAL, {4, 5, 9, 10}, {2, 3, 7}),
                                                          (ORIGINAL, {4, 5}, {2, 3, 7, 9, 10})]),
                         ({4, 5}, {2, 3, 7, 9, 10}, set(range(2, 12))))
        # A file it came from of which nothing is kept (its object left no counts) may have run in every line:
        # no passage that stands in it too is told.
        self.assertEqual(product_coverage.told(shared, [(ORIGINAL, KEPT), (ORIGINAL, None)]), ([], 0))
        self.assertEqual(product_coverage.told(ORIGINAL, [(ORIGINAL, None)]), ([], 0))

    def test_a_line_never_ran_where_every_line_it_is_matched_with_never_ran(self):
        # A function two files held line for line, now in one file that both include. One file never entered it
        # and keeps its whole extent as never run; the other ran it and keeps counts of its lines with code alone.
        blur = ["static float blur(float value, float weight)", "{", "    float total;", "    total = value * weight",
                "            + value * 0.25f;", "    /* the share of the neighbours */", "    if (total < 0.0f)",
                "        total = 0.0f;", "    return total;", "}"]
        first, second = ["#include <stdio.h>", "", *blur, "", "int a;"], ["#include <math.h>", "", *blur, "", "int b;"]
        whole, code = set(range(3, 13)), {3, 6, 9, 10, 11, 12}  # the function's lines in either file; those that hold code
        # Entered in neither: every line is told, as each file's own author was told it.
        self.assertEqual(product_coverage.placed(blur, [(first, whole, set()), (second, whole, set())])[0], set(range(1, 11)))
        # Ran in the second: no line is told. Before, the lines without code were (2, 3, 5 and 6 of the shared
        # file: a brace, a declaration, the further line of a statement, a comment).
        self.assertEqual(product_coverage.placed(blur, [(first, whole, set()), (second, set(), code)]),
                         (set(), {1, 4, 7, 8, 9, 10}, set(range(1, 11))))
        # Ran in the second but for one branch: the branch alone is told, and a range of it reaches no further.
        never, ran, known = product_coverage.placed(blur, [(first, whole, set()), (second, {10}, code - {10})])
        self.assertEqual((never, ran), ({8}, {1, 4, 7, 9, 10}))
        self.assertEqual(product_coverage._joined(never, ran, known), [[8, 8]])
        # The same within one file: two functions of one body, of which one ran.
        twice = [*first, *blur]
        self.assertEqual(product_coverage.placed(twice, [(twice, whole, {number + 12 for number in code})])[0], set())

    def test_lines_in_no_passage_are_not_told(self):
        rewritten = ["static int scale(int value) {", "    return value > 100 ? 2 * value - 199 : value + 1;", "}",
                     "    value -= 100;", "int main(void) { return scale(3); }"]
        self.assertEqual(product_coverage.told(rewritten, [(ORIGINAL, KEPT)]), ([], 0))
        self.assertEqual(product_coverage.placed(["value -= 100;", "value *= 2;"], [(ORIGINAL, {4, 5}, set())]),
                         (set(), set(), set()))
        self.assertEqual(product_coverage.placed(ORIGINAL[2:6], [(ORIGINAL, {4, 5}, {3})]), ({2, 3}, {1}, {1, 2, 3, 4}))

    def test_in_a_file_that_changed_a_range_ends_at_a_line_that_was_not_found_again(self):
        original = ["int step(int mode, int value) {", "    int total = 0;", "    switch (mode) {", "    case 1:",
                    "        total = slow_path_one(value);", "        break;", "    case 2:",
                    "        total = fast_path(value);", "        break;", "    case 3:",
                    "        total = slow_path_three(value);", "        break;", "    }", "    return total;", "}"]
        kept = {"never": [[5, 6], [11, 12]], "ran": [[2, 3], [8, 9], [14, 15]], "whole": []}
        self.assertEqual([entry["lines"] for entry in product_coverage.told(original, [(original, kept)])[0]], [[5, 6], [11, 12]])
        # An earlier call made the two lines that ran one: that line is in no passage. It is not known not to
        # have run, and the two ranges beside it stay two.
        current = original[:7] + ["        return fast_path(value);"] + original[9:]
        self.assertEqual([entry["lines"] for entry in product_coverage.told(current, [(original, kept)])[0]], [[5, 6], [10, 11]])
        # Across lines that were found again and that no count speaks of, a range still reaches.
        apart = {"never": [[5, 5], [8, 8]], "ran": [[2, 3], [14, 15]], "whole": []}
        self.assertEqual([entry["lines"] for entry in product_coverage.told(["// new"] + original, [(original, apart)])[0]],
                         [[6, 9]])

    def test_the_looking_is_bounded_and_a_file_of_equal_rows_costs_no_more_than_its_length(self):
        rows = ["    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,"] * 20000
        original = ["int f(int x) {", "    if (x > 9) {", "        x -= 9;", "    }", "    return x + 1;", "}",
                    "static const unsigned char table[] = {", *rows, "};", "int g(int x) {", "    return x * 2;", "}"]
        kept = {"never": [[3, 3], [len(original) - 2, len(original) - 1]], "ran": [[1, 2], [5, 5]], "whole": []}
        current = ["// one line more", *original]
        began = time.monotonic()
        told, _ = product_coverage.told(current, [(original, kept)])
        self.assertLess(time.monotonic() - began, 20)
        self.assertEqual([entry["lines"] for entry in told], [[4, 4], [len(current) - 2, len(current) - 1]])
        # A line that stands at more places than a passage is looked for at is no line to look by ...
        many = ["    value = next(value);"] * (product_coverage.MAX_PLACES + 1)
        self.assertEqual(product_coverage.placed(many, [(many, {1, 2, 3}, set())]), (set(), set(), set()))
        # (At that many places it is: each line of the file is the same as each of the twenty that never ran.)
        every = set(range(1, 21))
        self.assertEqual(product_coverage.placed(many[1:], [(many[1:], every, set())])[0], every)
        # Each row is matched with every row: where three of them never ran and nothing is known of the others,
        # nothing says which row is which, and none is told; where one ran, the same.
        self.assertEqual(product_coverage.placed(many[1:], [(many[1:], {1, 2, 3}, set())])[0], set())
        self.assertEqual(product_coverage.placed(many[1:], [(many[1:], {1, 2, 3}, {9})])[0], set())
        # ... and beyond the bound of what is compared the file says nothing, never a half.
        with mock.patch.object(product_coverage, "MAX_STEPS", 1000):
            self.assertIsNone(product_coverage.placed(current, [(original, {3}, {1})]))
            self.assertEqual(product_coverage.told(current, [(original, kept)]), ([], 0))

    def test_a_passage_is_walked_once_however_many_of_its_lines_a_passage_is_looked_for_by(self):
        lines = ["int f%d(void) { return %d; }" % (number, number) for number in range(1, 3001)]
        changed = lines[:1500] + ["int other(void) { return 0; }"] + lines[1501:]
        with mock.patch.object(product_coverage, "MAX_STEPS", 20000):
            never, ran, known = product_coverage.placed(changed, [(lines, {10, 2990}, {11})])
        self.assertEqual((never, ran, len(known)), ({10, 2990}, {11}, 2999))

    def test_a_kept_range_beyond_the_files_end_is_cut_or_dropped(self):
        lines = ["int f%d(void) { return %d; }" % (number, number) for number in range(1, 6)]
        told, _ = product_coverage.told(lines, [(lines, {"never": [[4, 9], [12, 14]], "ran": [], "whole": []})])
        self.assertEqual([entry["lines"] for entry in told], [[4, 5]])

    def test_a_long_range_is_told_by_its_first_and_last_line_and_beyond_the_limit_the_longest_are_told(self):
        lines = ["int f%d(void) { return %d; }" % (number, number) for number in range(1, 41)]
        kept = {"never": [[1, 2], [10, 19], [30, 34]], "ran": [[5, 5], [25, 25], [38, 38]], "whole": []}
        told, more = product_coverage.told(lines, [(lines, kept)])
        self.assertEqual((told[1], more), ({"lines": [10, 19], "first": lines[9], "last": lines[18]}, 0))
        told, more = product_coverage.told(lines, [(lines, kept)], limit=2)
        self.assertEqual(([entry["lines"] for entry in told], more), ([[10, 19], [30, 34]], 1))
        wide = ["x = %s;" % ("1 + " * 100)]
        told, _ = product_coverage.told(wide, [(wide, {"never": [[1, 1]], "ran": [], "whole": []})])
        self.assertEqual(len(told[0]["text"][0]), product_coverage.WIDTH)


PROGRAM = """\
#include <stdio.h>
#include "common.h"
static int spare(int a) {
    return a - 1;
}
int main(int argc, char **argv) {
    int total = 0;
    for (int i = 0; i < 10; i++) {
        total += used(i);
    }
    if (argc > 5) {
        total = spare(total);
    }
    printf("%d\\n", total);
    return 0;
}
"""
HEADER = """\
static inline int used(int x) {
    if (x > 100) {
        x -= 100;
    }
    return x + 1;
}
static inline int unused(int x) {
    return x * 3;
}
"""


TEMPLATE = """\
#include <cstdio>
template <class T> T twice(T x) {
    if (x > 0)
        return x * 2;
    return x;
}
int main(int argc, char **) {
    volatile double d = 0;
    if (argc > 5)
        d = twice<double>(1.5);
    int r = twice<int>(argc);
    std::printf("%d\\n", r);
    return 0;
}
"""


class CompiledLinesTests(Scratch):
    def build(self, compiler):
        (self.tree / "main.c").write_text(PROGRAM, encoding="utf-8")
        (self.tree / "common.h").write_text(HEADER, encoding="utf-8")
        made = product_coverage.environment(self.home)
        if compiler not in made["compilers"]:
            self.skipTest(compiler + " is no compiler that is counted here")
        env = {**os.environ, **made["env"]}
        subprocess.run([compiler, "-O2", "-o", "main", "main.c"], cwd=self.tree, env=env, check=True, capture_output=True,
                       timeout=300)
        said = subprocess.run(["./main"], cwd=self.tree, env=env, check=True, capture_output=True, text=True, timeout=60)
        self.assertEqual(said.stdout, "55\n")
        return product_coverage.collect(self.tree, self.home, ["main.c", "common.h"])

    def check(self, found):
        self.assertEqual(found["nothing_for"], [])
        self.assertEqual({name: [function["name"].partition("(")[0] for function in functions]
                          for name, functions in found["unrun"].items()}, {"common.h": ["unused"], "main.c": ["spare"]})
        told = {name: product_coverage.ranges(entry) for name, entry in found["lines"].items()}
        never = {name: {number for first, last in pairs for number in range(first, last + 1)} for name, pairs in told.items()}
        # The branch that never ran, the function nothing calls and the one only that branch calls are told ...
        self.assertLessEqual({3, 7, 8}, never["common.h"])
        self.assertLessEqual({3, 4, 12}, never["main.c"])
        # ... and no line of what ran.
        self.assertFalse(never["common.h"] & {1, 2, 5}, told)
        self.assertFalse(never["main.c"] & {6, 7, 8, 9, 11, 14, 15}, told)

    @unittest.skipIf(not (shutil.which("cc") and shutil.which("gcov")), "a compiled program's counts need cc and gcov")
    def test_the_gnu_compiler_counts_lines(self):
        self.check(self.build("cc"))

    @unittest.skipIf(not (shutil.which("g++") and shutil.which("gcov")), "a compiled program's counts need g++ and gcov")
    def test_a_template_that_ran_in_one_instance_is_not_told_with_the_gnu_compiler(self):
        (self.tree / "t.cpp").write_text(TEMPLATE, encoding="utf-8")
        made = product_coverage.environment(self.home)
        if "g++" not in made["compilers"]:
            self.skipTest("g++ is no compiler that is counted here")
        env = {**os.environ, **made["env"]}
        for words in (["g++", "-O2", "-c", "t.cpp", "-o", "t.o"], ["g++", "t.o", "-o", "t"], ["./t"]):
            subprocess.run(words, cwd=self.tree, env=env, check=True, capture_output=True, timeout=300)
        found = product_coverage.collect(self.tree, self.home, ["t.cpp"])
        never = {number for first, last in product_coverage.ranges(found["lines"]["t.cpp"]) for number in range(first, last + 1)}
        # twice<int> ran and twice<double> did not: the lines they share ran. What never ran is the call of the other.
        self.assertFalse(never & {2, 3, 4}, found["lines"])
        self.assertIn(10, never)

    @unittest.skipIf(not (shutil.which("clang") and shutil.which("llvm-cov")), "clang's counts need clang and llvm-cov")
    def test_clang_objects_that_lie_in_another_directory_than_their_compiler_started_in_are_read_from_there(self):
        (self.tree / "src").mkdir(exist_ok=True)
        (self.tree / "build").mkdir()
        (self.tree / "common.h").write_text("static inline int blend(int a, int b) {\n  int mixed = a * 3 + b;\n"
                                            "  return mixed / 4;\n}\nstatic inline int never_blend(int a) {\n  return a;\n}\n")
        (self.tree / "src" / "film.c").write_text('#include "../common.h"\nint film(int n) {\n  int t = 0;\n'
                                                  "  for (int i = 0; i < n; i++)\n    t += blend(i, 1);\n  return t;\n}\n")
        (self.tree / "main.c").write_text('#include <stdio.h>\n#include "common.h"\nint film(int);\n'
                                          'int main(void) {\n  printf("%d\\n", film(10));\n  return 0;\n}\n')
        made = product_coverage.environment(self.home)
        if "clang" not in made["compilers"]:
            self.skipTest("clang is no compiler that is counted here")
        env = {**os.environ, **made["env"]}
        for words in (["clang", "-O2", "-c", "main.c", "-o", "main.o"], ["clang", "-O2", "-I.", "-c", "src/film.c", "-o", "build/film.o"],
                      ["clang", "main.o", "build/film.o", "-o", "prog"], ["./prog"]):
            subprocess.run(words, cwd=self.tree, env=env, check=True, capture_output=True, timeout=300)
        found = product_coverage.collect(self.tree, self.home, ["common.h", "main.c", "src/film.c"])
        # blend ran in every round, in the object that lies in build/; main.o holds it too and never ran it.
        self.assertEqual((found["unrun"], found["nothing_for"]), ({"common.h": [{"name": "never_blend", "line": 5}]}, []))
        self.assertEqual(product_coverage.ranges(found["lines"]["common.h"]), [[5, 6]])
        self.assertEqual(sorted(found["lines"]), ["common.h", "main.c", "src/film.c"])

    @unittest.skipIf(not (shutil.which("clang") and shutil.which("llvm-cov")), "clang's counts need clang and llvm-cov")
    def test_clang_counts_lines_and_a_function_nothing_calls(self):
        found = self.build("clang")
        self.assertEqual(sorted(path.name for path in (self.home / "data").iterdir() if path.name.startswith("ran-")),
                         ["ran-clang"])
        self.check(found)


SCRIPT = """\
function used(x) {
  if (x > 100) {
    return x - 100;
  }
  return x + 1;
}
function unused(x) {
  return x * 3;
}
console.log(used(1));
exports.spare = function spare(x) {
  const y = x * 2;




  return y;
};
"""


@unittest.skipIf(not shutil.which("node"), "what Node records of itself needs node")
class NodeTests(Scratch):
    def test_a_script_that_node_ran_is_told_by_its_functions_and_its_lines(self):
        (self.tree / "tool.js").write_text(SCRIPT, encoding="utf-8")
        (self.tree / "other.js").write_text("exports.x = 1;\n", encoding="utf-8")
        made = product_coverage.environment(self.home)
        said = subprocess.run(["node", "tool.js"], cwd=self.tree, env={**os.environ, **made["env"]}, check=True,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(said.stdout, "2\n")
        found = product_coverage.collect(self.tree, self.home, ["tool.js", "other.js"], gcov=str(self.top / "no-gcov"))
        self.assertEqual((found["unrun"], found["nothing_for"], found["languages"]),
                         ({"tool.js": [{"name": "unused", "line": 7}, {"name": "spare", "line": 11}]}, ["other.js"],
                          {"c": False, "python": False, "node": True}))
        # The branch that never ran and the function nothing calls; and the function that is assigned and never
        # called without its first and its last line, which the assignment around it ran, and in one range
        # across the empty lines no count speaks of.
        self.assertEqual(product_coverage.ranges(found["lines"]["tool.js"]), [[3, 4], [7, 9], [12, 17]])
        self.assertEqual(found["lines"]["tool.js"]["whole"], [[7, 9], [12, 17]])
        ran = {number for first, last in found["lines"]["tool.js"]["ran"] for number in range(first, last + 1)}
        self.assertEqual(ran, {1, 2, 5, 6, 10, 11, 18})


if __name__ == "__main__":
    unittest.main()
