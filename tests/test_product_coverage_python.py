# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lines of a render's Python code that did not run (nanolize.product_coverage): real runs of the
interpreters of this machine with the start-up file, those that tell their lines (sys.monitoring, Python 3.12)
and one that does not, and what is read back of the notes they leave."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from nanolize import product_coverage


def interpreters():
    """The Python interpreters of this machine, the test's own first: (those that tell their lines, the others)."""
    found, seen = {"True": [], "False": []}, set()
    names = ("python3", "python3.14", "python3.13", "python3.12", "python3.11", "python3.10", "python3.9", "python3.8")
    for program in [sys.executable, *(shutil.which(name) for name in names), "/usr/bin/python3"]:
        if not program or os.path.realpath(program) in seen:
            continue
        seen.add(os.path.realpath(program))
        try:
            said = subprocess.run([program, "-c", "import sys; print(hasattr(sys, 'monitoring'))"], capture_output=True,
                                  text=True, timeout=60, stdin=subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin"}).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        found.get(said.strip(), []).append(program)
    return found["True"], found["False"]


NEW, OLD = interpreters()


class Scratch(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-coverage-test-")
        self.addCleanup(scratch.cleanup)
        self.top = Path(scratch.name).resolve()
        self.tree = self.top / "tree"
        self.tree.mkdir()

    def source(self, name, text):
        (self.tree / name).parent.mkdir(parents=True, exist_ok=True)
        (self.tree / name).write_text(text, encoding="utf-8")

    def at(self, name, *marks):
        """The numbers of the lines of a file of the tree that hold these texts (each the first that does)."""
        lines = (self.tree / name).read_text(encoding="utf-8").splitlines()
        return {next(number for number, line in enumerate(lines, 1) if mark in line) for mark in marks}

    def render(self, python, script, home="coverage", startup=None):
        """One run of a script of the tree with the start-up file: the folder of its notes."""
        home = self.top / home
        made = product_coverage.environment(home, {"PATH": "/usr/bin:/bin"})
        done = subprocess.run([python, script], cwd=self.tree, capture_output=True, text=True, timeout=120,
                              stdin=subprocess.DEVNULL,
                              env={"PATH": "/usr/bin:/bin", "PYTHONPATH": startup or made["env"]["PYTHONPATH"],
                                   "NANOLIZE_COVERAGE": made["env"]["NANOLIZE_COVERAGE"],
                                   "PYTHONUSERBASE": str(self.top / "installed")})
        self.assertEqual(done.returncode, 0, "%s: %s" % (python, done.stderr))
        return home

    def renders(self, script):
        """That run on each interpreter that tells its lines: (the interpreter, the folder of its notes)."""
        for number, python in enumerate(NEW):
            yield python, self.render(python, script, "coverage-%d" % number)

    def notes(self, home, kind):
        """{process: [the fields of each note]} of the notes of one kind in a folder."""
        return {path.stem.partition("-")[2]: [line.split("\t") for line in path.read_text().splitlines()]
                for path in sorted((home / "data").glob(kind + "-*.txt"))}

    def told(self, home, name):
        return product_coverage._python_file(self.tree, name, product_coverage._called(home),
                                             product_coverage._python_lines(home))


SHADE = """\
import sitecustomize


def shade(value, deep=False):
    total = 0
    for step in range(200):
        if step % 2:
            total += value
        elif deep:
            total -= 1
        else:
            total += 2
    if total < 0:
        raise ValueError(total)
    return total


print(shade(1))
sitecustomize._SEEN.clear()
print(shade(2))
"""


@unittest.skipIf(not NEW, "no interpreter of this machine tells its lines (sys.monitoring, Python 3.12)")
class LineNoteTests(Scratch):
    def test_a_branch_that_never_runs_in_a_function_that_runs_is_told_and_a_place_is_noted_once(self):
        self.source("tool.py", SHADE)
        for python, home in self.renders("tool.py"):
            found = self.told(home, "tool.py")
            never = self.at("tool.py", "total -= 1", "raise ValueError")
            self.assertEqual((found["never"], found["whole"]), (never, []), python)
            self.assertEqual(found["ran"], set(range(1, 21)) - never - {2, 3, 11, 16, 17}, python)
            # The function's note is today's, and beside it the lines of its own code: not the line of its def,
            # which is the code's around it.
            (process, functions), = self.notes(home, "python").items()
            path = str(self.tree / "tool.py")
            self.assertEqual(functions, [[path, "<module>", "1"], [path, "shade", "4"]], python)
            lines = self.notes(home, "pylines")[process]
            self.assertEqual([note for note in lines if note[0] == "C"],
                             [["C", path, "1,4,18,19,20"], ["C", path, "5,6,7,8,9,10,12,13,14,15"]], python)
            # A line is noted once, however often it runs: the 200 rounds of the loop, and the second call after
            # the program emptied what the start-up file remembers (a place that was told is switched off).
            self.assertEqual(len(lines), len(set(map(tuple, lines))), python)
            self.assertEqual(sum(note == ["L", path, "8"] for note in lines), 1, python)

    def test_a_function_that_never_runs_is_told_whole_and_by_its_statements(self):
        self.source("tool.py", '''\
import functools


def used():
    return 1


@functools.lru_cache(maxsize=None)
def spare(value):
    """Never called.

    Its docstring is no code."""
    @functools.wraps(used)
    def inner(x):
        "Nor is this one."
        return x + 1
    class Local:
        """Nor this."""
        size = 3
    if value:
        return inner(value)
    return Local.size


def tiny(): return 3


class Shape:
    def area(self):
        return 2

    def unused(self):
        return (4 +
                5)


print(used(), Shape().area())
''')
        for python, home in self.renders("tool.py"):
            found = self.told(home, "tool.py")
            # From the first decorator to the last line; inner is inside spare and not told again. A statement
            # counts by its first line (inner's by its decorator's), a docstring is none.
            self.assertEqual(found["whole"], [(8, 22), (25, 25), (32, 34)], python)
            self.assertEqual(found["never"], self.at("tool.py", "@functools.wraps", "return x + 1", "class Local", "size = 3",
                                                     "if value", "return inner", "return Local", "return (4 +"), python)
            # The def of a function in one line ran, whether or not the function did: its line is not named.
            self.assertTrue(self.at("tool.py", "@functools", "def spare", "def tiny", "def unused") <= found["ran"], python)
            self.assertEqual(found["never"] & found["ran"], set(), python)
            unrun = product_coverage.collect(self.tree, home, ["tool.py"], gcov=str(self.top / "no-gcov"))["unrun"]
            self.assertEqual([entry["name"] for entry in unrun["tool.py"]], ["spare", "inner", "tiny", "unused"], python)

    def test_what_a_forked_worker_ran_is_in_its_own_notes_and_what_its_parent_ran_in_the_parent_s(self):
        # Both end by _exit: a line is noted when it first runs. The worker has the places its parent switched
        # off: it notes no line again that the parent ran, and the lines that are new to it.
        self.source("frames.py", "import os\n\n\ndef frame(wide=False):\n    if wide:\n        return 2\n    return 1\n\n\n"
                                 "def shade():\n    return 3\n\n\ndef never():\n    return 4\n\n\n"
                                 "frame()\nworker = os.fork()\nif worker == 0:\n    frame(wide=True)\n    shade()\n"
                                 "    os._exit(0)\nos.waitpid(worker, 0)\nif frame() > 5:\n    never()\nos._exit(0)\n")
        for python, home in self.renders("frames.py"):
            path, lines = str(self.tree / "frames.py"), self.notes(home, "pylines")
            self.assertEqual(len(lines), 2, python)
            worker, = [notes for notes in lines.values() if ["C", path, "11"] in notes]
            self.assertEqual(sorted(worker), [["C", path, "11"], ["L", path, "11"], ["L", path, "20"], ["L", path, "21"],
                                              ["L", path, "22"], ["L", path, "23"], ["L", path, "6"]], python)
            found = self.told(home, "frames.py")
            self.assertEqual((found["never"], found["whole"]),
                             (self.at("frames.py", "return 4", "    never()"), [(14, 15)]), python)
            self.assertTrue(self.at("frames.py", "return 2", "return 1", "return 3", "os.waitpid") <= found["ran"], python)

    def test_the_lines_a_thread_runs_are_noted(self):
        self.source("tool.py", "import threading\n\n\ndef work(flag):\n    if flag:\n        return 'thread'\n"
                               "    return 'main'\n\n\n"
                               "worker = threading.Thread(target=work, args=(True,))\nworker.start()\nworker.join()\n")
        for python, home in self.renders("tool.py"):
            found = self.told(home, "tool.py")
            self.assertEqual((found["never"], found["whole"]), (self.at("tool.py", "return 'main'"), []), python)
            self.assertTrue(self.at("tool.py", "if flag", "return 'thread'") <= found["ran"], python)

    def test_a_module_that_was_loaded_tells_the_function_nothing_called(self):
        self.source("lib/helper.py", "LIMIT = 3\n\n\ndef used(x):\n    return x + LIMIT\n\n\ndef unused(x):\n    y = x * 2\n"
                                     "    return y\n")
        self.source("lib/other.py", "def nobody():\n    return 1\n")
        self.source("lib/broken.py", "def f(:\n")
        self.source("tool.py", "from lib import helper\nprint(helper.used(1))\n"
                               "try:\n    from lib import broken\nexcept SyntaxError:\n    pass\n")
        for python, home in self.renders("tool.py"):
            self.assertEqual(self.told(home, "lib/helper.py"), {"never": {9, 10}, "ran": {1, 4, 5, 8}, "whole": [(8, 10)]},
                             python)
            # Nothing is known of a file no process loaded, and of one that is no Python.
            self.assertEqual((self.told(home, "lib/other.py"), self.told(home, "lib/broken.py")), (None, None), python)

    def test_nothing_of_the_interpreter_s_own_is_noted(self):
        # Its library (json, textwrap), a package installed into it (the script installs one for its user), and
        # text that is no file: their functions ran and are not noted, nor is a line of them.
        self.source("tool.py", "import json, os, site, sys, textwrap\n\n\ndef tell(value):\n"
                               "    return textwrap.shorten(json.dumps(value), 40)\n\n\n"
                               "exec('def made():\\n    return 1\\nmade()')\nprint(tell({'a': [1, 2]}))\n"
                               "where = site.getusersitepackages()\nos.makedirs(where, exist_ok=True)\n"
                               "with open(os.path.join(where, 'installed.py'), 'w') as module:\n"
                               "    module.write('def run():\\n    return 1\\n')\n"
                               "sys.path.insert(0, where)\nimport installed\nprint(installed.run())\n")
        for python, home in self.renders("tool.py"):
            path = str(self.tree / "tool.py")
            (process, functions), = self.notes(home, "python").items()
            self.assertEqual(functions, [[path, "<module>", "1"], [path, "tell", "4"]], python)
            self.assertEqual({note[1] for note in self.notes(home, "pylines")[process]}, {path}, python)
            self.assertEqual(self.told(home, "tool.py")["never"], set(), python)

    def test_another_tool_of_the_program_is_left_its_number_and_without_a_number_functions_are_noted_as_before(self):
        self.source("tool.py", "def used(flag):\n    if flag:\n        return 1\n    return 2\n\n\n"
                               "def unused():\n    return 3\n\n\nprint(used(True))\n")
        product_coverage.environment(self.top / "real", {"PATH": "/usr/bin:/bin"})
        real = self.top / "real" / "python" / "sitecustomize.py"

        def taken(numbers):
            """A start-up folder in which another tool has taken these numbers before the start-up file runs."""
            first = self.top / ("first-%d" % len(numbers))
            first.mkdir(exist_ok=True)
            (first / "sitecustomize.py").write_text(
                "import sys\nfor number in %r:\n    sys.monitoring.use_tool_id(number, 'another tool')\n"
                "exec(compile(open(%r).read(), %r, 'exec'))\n" % (numbers, str(real), str(real)), encoding="utf-8")
            return str(first)

        for number, python in enumerate(NEW):
            # The number of a coverage tool (1, sys.monitoring.COVERAGE_ID) is another's: the lines are told all the same.
            home = self.render(python, "tool.py", "one-%d" % number, startup=taken([1]))
            self.assertEqual(self.told(home, "tool.py"), {"never": {4, 8}, "ran": {1, 2, 3, 7, 11}, "whole": [(7, 8)]}, python)
            # And a tool the program starts later finds the numbers of a coverage tool and of a profiler free.
            self.source("later.py", "import sys\nfor number in (sys.monitoring.COVERAGE_ID, sys.monitoring.PROFILER_ID):\n"
                                    "    sys.monitoring.use_tool_id(number, 'a tool of the program')\n")
            self.render(python, "later.py", "later-%d" % number)
            # Every number is another's: the functions are noted as an older interpreter notes them, and no line.
            home = self.render(python, "tool.py", "all-%d" % number, startup=taken(list(range(6))))
            self.assertEqual(self.notes(home, "pylines"), {}, python)
            self.assertEqual(self.told(home, "tool.py"), {"never": set(), "ran": set(), "whole": [(7, 8)]}, python)


TOOL = "from lib import helper\n\n\ndef used(flag):\n    if flag:\n        return 1\n    return 2\n\n\n" \
       "def old_only():\n    return 3\n\n\ndef unused():\n    return 4\n\n\nprint(used(True), helper.used(1))\n"
HELPER = "def used(x):\n    return x + 1\n\n\ndef unused(x):\n    return x\n"


@unittest.skipIf(not NEW, "no interpreter of this machine tells its lines (sys.monitoring, Python 3.12)")
class MixedTests(Scratch):
    def setUp(self):
        super().setUp()
        self.source("tool.py", TOOL)
        self.source("lib/helper.py", HELPER)
        self.home = self.render(NEW[0], "tool.py")
        self.tool, self.helper = str(self.tree / "tool.py"), str(self.tree / "lib" / "helper.py")
        self.assertEqual(self.told(self.home, "tool.py"), {"never": {7, 11, 15}, "ran": {1, 4, 5, 6, 10, 14, 18},
                                                           "whole": [(10, 11), (14, 15)]})
        self.assertEqual(self.told(self.home, "lib/helper.py"), {"never": {6}, "ran": {1, 2, 5}, "whole": [(5, 6)]})

    def test_no_line_is_named_of_a_file_that_a_process_without_line_notes_ran_code_of(self):
        # A render may start interpreters of two kinds. The older one notes its functions and no lines: the line
        # 7 of tool.py, which the newer process never ran, may have run there.
        (self.home / "data" / "python-1.txt").write_text(
            "%s\t<module>\t1\n%s\tused\t4\n%s\told_only\t10\n" % ((self.tool,) * 3), encoding="utf-8")
        self.assertEqual(sorted(product_coverage._python_lines(self.home)), [self.helper])
        # The functions are known as before (the one the older process alone called ran), and no line is.
        self.assertEqual(self.told(self.home, "tool.py"), {"never": set(), "ran": set(), "whole": [(14, 15)]})
        self.assertEqual(self.told(self.home, "lib/helper.py"), {"never": {6}, "ran": {1, 2, 5}, "whole": [(5, 6)]})

    def test_a_process_that_noted_a_function_and_not_the_lines_of_its_code_is_such_a_process(self):
        # The same process number with notes of both kinds (an older interpreter that replaced itself by a newer
        # one, a note that could not be written): as many C notes as function notes, or no line of the file.
        notes, = (self.home / "data").glob("python-*.txt")
        with notes.open("a", encoding="utf-8") as more:
            more.write("%s\tunused\t5\n" % self.helper)
        self.assertEqual(sorted(product_coverage._python_lines(self.home)), [self.tool])
        self.assertEqual(self.told(self.home, "lib/helper.py"), {"never": set(), "ran": set(), "whole": []})

    def test_notes_that_cannot_be_read_whole_say_nothing_of_any_line(self):
        # The note that was lost may be the one of a line that ran, of any file.
        lines, = (self.home / "data").glob("pylines-*.txt")
        whole = lines.read_bytes()
        for broken in (whole + b"L\t%s\n" % self.tool.encode(), whole + b"X\t%s\t3\n" % self.tool.encode(),
                       whole + b"L\t%s\t3,4\n" % self.tool.encode(), whole + b"C\t%s\t3,x\n" % self.tool.encode(),
                       whole[:-1], whole[:-2]):
            lines.write_bytes(broken)
            self.assertEqual(product_coverage._python_lines(self.home), {}, broken[-40:])
            self.assertEqual(self.told(self.home, "tool.py"), {"never": set(), "ran": set(), "whole": [(10, 11), (14, 15)]})
        lines.write_bytes(whole)
        self.assertEqual(sorted(product_coverage._python_lines(self.home)), [self.helper, self.tool])
        for kind in ("pylines", "python"):  # notes that are no file to read
            (self.home / "data" / (kind + "-2.txt")).mkdir()
            self.assertEqual(product_coverage._python_lines(self.home), {}, kind)
            (self.home / "data" / (kind + "-2.txt")).rmdir()

    @unittest.skipIf(not OLD, "every interpreter of this machine tells its lines")
    def test_an_interpreter_that_cannot_tell_its_lines_notes_functions_as_before(self):
        home = self.render(OLD[0], "tool.py", "older")
        self.assertEqual(self.notes(home, "pylines"), {})
        (process, functions), = self.notes(home, "python").items()
        self.assertEqual([note for note in functions if note[0] == self.tool],
                         [[self.tool, "<module>", "1"], [self.tool, "used", "4"]])
        self.assertEqual(self.told(home, "tool.py"), {"never": set(), "ran": set(), "whole": [(10, 11), (14, 15)]})
        # Its notes beside the newer interpreter's: the functions of both, and no line of what it ran.
        shutil.copy(home / "data" / ("python-%s.txt" % process), self.home / "data" / "python-1.txt")
        self.assertEqual(product_coverage._python_lines(self.home), {})


class StartupTests(Scratch):
    def test_the_start_up_file_is_a_program_of_the_oldest_python_a_render_may_start(self):
        ast.parse(product_coverage._STARTUP, feature_version=(3, 8))

    def test_a_note_that_cannot_be_written_is_not_the_program_s_matter(self):
        # Code whose file has a name no note can hold: the program runs on, and what can be noted is.
        self.source("tool.py", "def plain():\n    return 1\n\n\n"
                               "exec(compile('def odd():\\n    return 2\\nprint(odd())', '\\ud800odd.py', 'exec'))\n"
                               "print(plain())\n")
        for number, python in enumerate(NEW + OLD[:1]):
            home = self.render(python, "tool.py", "coverage-%d" % number)
            self.assertEqual(self.told(home, "tool.py")["whole"], [], python)


class NotesTests(Scratch):
    def test_what_stands_at_a_notes_name_is_read_as_a_note_or_not_at_all(self):
        self.source("tool.py", "def used():\n    return 1\n\n\ndef unused():\n    return 2\n\n\nused()\n")
        home = self.top / "coverage"
        (home / "data").mkdir(parents=True)
        path = str(self.tree / "tool.py")
        (home / "data" / "python-1.txt").write_text("%s\t<module>\t1\n%s\tused\t1\n%s\tunused\t\u00b2\n%s\tunused\t%s\n"
                                                     % (path, path, path, path, "5" * 5000))
        ask = lambda: product_coverage.collect(self.tree, home, ["tool.py"], gcov=str(self.top / "no-gcov"))
        # (A word that is a digit and no decimal number, and one longer than a line's number: no notes.)
        self.assertEqual(ask()["unrun"], {"tool.py": [{"name": "unused", "line": 5}]})
        # A pipe that nobody writes, a link to a file without end, a directory: none is waited for or followed,
        # and nothing is said of Python then: what that process ran is not known.
        os.mkfifo(home / "data" / "python-2.txt")
        began = time.monotonic()
        self.assertEqual((ask()["unrun"], ask()["nothing_for"], ask()["languages"]["python"]), ({}, ["tool.py"], False))
        self.assertLess(time.monotonic() - began, 30)
        (home / "data" / "python-2.txt").unlink()
        for kind in ("python", "pylines"):
            (home / "data" / (kind + "-3.txt")).symlink_to("/dev/zero")
            found = ask()
            self.assertEqual(found["lines"].get("tool.py", {}).get("never", []), [], kind)
            (home / "data" / (kind + "-3.txt")).unlink()
        with mock.patch.object(product_coverage, "MAX_NOTES", 20):
            self.assertEqual(ask()["nothing_for"], ["tool.py"])
        # A file too deep to parse says nothing of itself and costs nothing else; one no process ran is not parsed.
        self.source("deep.py", "x = " + "-" * 60000 + "1\n")
        (home / "data" / "python-1.txt").write_text("%s\t<module>\t1\n%s\tused\t1\n%s\t<module>\t1\n"
                                                     % (path, path, self.tree / "deep.py"))
        found = product_coverage.collect(self.tree, home, ["tool.py", "deep.py"], gcov=str(self.top / "no-gcov"))
        self.assertEqual((found["unrun"], found["nothing_for"]), ({"tool.py": [{"name": "unused", "line": 5}]}, ["deep.py"]))
        with mock.patch.object(product_coverage, "_defined", side_effect=AssertionError("parsed")):
            self.assertEqual(product_coverage.collect(self.tree, home, ["never_loaded.py"], gcov=str(self.top / "no-gcov"))
                             ["nothing_for"], ["never_loaded.py"])


@unittest.skipIf(not NEW, "no interpreter of this machine tells its lines (sys.monitoring, Python 3.12)")
class CollectTests(Scratch):
    def test_collect_tells_the_lines_and_a_function_that_never_ran_whole_with_its_head(self):
        self.source("tool.py", "import functools\n\n\ndef used(flag):\n    if flag:\n        return 1\n    return 2\n\n\n"
                               "@functools.cache\ndef unused(x=len('ab')):\n    return 3\n\n\nprint(used(True))\n")
        for python, home in self.renders("tool.py"):
            found = product_coverage.collect(self.tree, home, ["tool.py"], gcov=str(self.top / "no-gcov"))
            self.assertEqual(found["unrun"], {"tool.py": [{"name": "unused", "line": 11}]}, python)
            # The decorator and the line of the def ran when the module defined the function; the function never
            # ran, and it is told whole, they with it.
            self.assertEqual(found["lines"]["tool.py"], {"never": [[7, 7], [10, 12]], "ran": [[1, 1], [4, 6], [15, 15]],
                                                         "whole": [[10, 12]]}, python)
            # (One range: between the line that never ran and the function stand two empty lines, and none that ran.)
            self.assertEqual(product_coverage.ranges(found["lines"]["tool.py"]), [[7, 12]], python)


if __name__ == "__main__":
    unittest.main()
