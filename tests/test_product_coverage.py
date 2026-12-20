# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The functions of a render's code that did not run (nanolize.product_coverage): what is prepared
for the render, what is read back from counts written here by hand, and one render of the
sample with the real compiler."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from nanolize import product_coverage

import product_sample


class Scratch(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-coverage-test-")
        self.addCleanup(scratch.cleanup)
        self.top = Path(scratch.name).resolve()
        self.tree, self.home = self.top / "tree", self.top / "coverage"
        (self.tree / "src").mkdir(parents=True)
        (self.home / "data").mkdir(parents=True)

    def program(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n" + text, encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def gcov(self, **answers):
        """A stand-in of gcov that answers, for a count file, the JSON written beside it."""
        for name, read in answers.items():
            (self.tree / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tree / (name + ".gcda")).write_bytes(b"")
            (self.tree / (name + ".gcda.json")).write_text(json.dumps(read) + "\n", encoding="utf-8")
        return self.program(self.top / "tools" / "gcov", 'cat "$3.json"\n')

    def counted(self, name, functions, lines=()):
        return {"file": name, "functions": [{"name": function, "demangled_name": function, "start_line": first,
                                             "end_line": last, "execution_count": times}
                                            for function, first, last, times in functions],
                "lines": [{"line_number": number, "count": times} for number, times in lines]}


class EnvironmentTests(Scratch):
    def test_the_compilers_on_the_path_are_wrapped_by_their_kind_and_the_render_is_given_four_variables(self):
        tools = self.top / "tools"
        self.program(tools / "cc", 'if [ "$1" = --version ]; then echo "cc (GCC) 11.4.0"; '
                                   'echo "Copyright (C) 2021 Free Software Foundation, Inc."; else echo "ran: $*"; fi\n')
        # A program that says it is clang is clang, whatever name it stands under and whomever it also names.
        self.program(tools / "gcc", 'if [ "$1" = --version ]; then echo "clang version 14.0.0"; '
                                    'echo "Free Software Foundation"; else echo "ran: $*"; fi\n')
        self.program(tools / "clang", 'echo "a compiler of another make"\n')  # neither of the two kinds
        self.program(tools / "c++", "exit 1\n")
        (tools / "g++").write_text("#!/no/such/interpreter\n", encoding="utf-8")  # a program that cannot be started
        (tools / "g++").chmod(0o755)
        made = product_coverage.environment(self.home, {"PATH": str(tools), "PYTHONPATH": "/site"})
        self.assertEqual((made["compilers"], made["python"]), (["cc", "gcc"], True))  # not the other three, not a missing clang++
        self.assertEqual(made["env"], {"PATH": "%s/bin:%s" % (self.home, tools),
                                       "PYTHONPATH": "%s/python:/site" % self.home,
                                       "NANOLIZE_COVERAGE": str(self.home),
                                       "NODE_V8_COVERAGE": "%s/data/node" % self.home})  # where Node records by itself
        self.assertEqual(sorted(path.name for path in (self.home / "bin").iterdir()), ["cc", "gcc"])
        said = subprocess.run([str(self.home / "bin" / "cc"), "-O2", "a b.c"], capture_output=True, text=True,
                              cwd=self.top).stdout
        self.assertEqual(said, "ran: -O2 a b.c --coverage -fkeep-inline-functions -fkeep-static-functions "
                               "-fno-early-inlining\n")
        said = subprocess.run([str(self.home / "bin" / "gcc"), "it's.c", "-c", "-o", "build dir/it's.o"], capture_output=True,
                              text=True, cwd=self.tree).stdout
        self.assertEqual(said, "ran: it's.c -c -o build dir/it's.o --coverage -femit-all-decls\n")
        # Each wrapper noted where it was started, what it was asked to write and that it had something to
        # compile: which kinds of compiler the render used, and where the compiler of an object's counts was started.
        self.assertEqual({path.name: path.read_text() for path in (self.home / "data").iterdir() if path.is_file()},
                         {"ran-gnu": str(self.top) + "\t\tcompiled\n",
                          "ran-clang": str(self.tree) + "\tbuild dir/it's.o\tcompiled\n"})
        # (An output that is joined to its option is noted too; a start that only links compiled nothing.)
        subprocess.run([str(self.home / "bin" / "cc"), "-c", "a.c", "-oobj/a.o"], capture_output=True, text=True, cwd=self.top)
        subprocess.run([str(self.home / "bin" / "cc"), "obj/a.o", "-o", "prog"], capture_output=True, text=True, cwd=self.top)
        self.assertEqual((self.home / "data" / "ran-gnu").read_text(),
                         "%s\t\tcompiled\n%s\tobj/a.o\tcompiled\n%s\tprog\t\n" % ((self.top,) * 3))
        # A note that cannot be written is no failure of a compile.
        shutil.rmtree(self.home / "data")
        done = subprocess.run([str(self.home / "bin" / "cc"), "a.c"], capture_output=True, text=True, cwd=self.top)
        self.assertEqual((done.returncode, done.stdout, done.stderr),
                         (0, "ran: a.c --coverage -fkeep-inline-functions -fkeep-static-functions -fno-early-inlining\n", ""))
        bare = product_coverage.environment(self.top / "other", {"PATH": str(self.top / "nothing")})
        self.assertEqual((bare["compilers"], bare["env"]["PYTHONPATH"]), ([], "%s/other/python" % self.top))

    def test_the_steps_of_one_render_that_run_with_another_path_get_wrappers_of_their_own(self):
        first, second = self.top / "first", self.top / "second"
        for tools in (first, second):
            self.program(tools / "cc", 'if [ "$1" = --version ]; then echo "Free Software Foundation"; '
                                       'else echo "%s"; fi\n' % tools.name)
        one = product_coverage.environment(self.home, {"PATH": str(first)})
        two = product_coverage.environment(self.home, {"PATH": str(second), "PYTHONPATH": "/its/own"}, wrappers="bin-1")
        self.assertEqual((one["env"]["PATH"], two["env"]["PATH"]),
                         ("%s/bin:%s" % (self.home, first), "%s/bin-1:%s" % (self.home, second)))
        self.assertEqual((one["env"]["PYTHONPATH"], two["env"]["PYTHONPATH"]),
                         ("%s/python" % self.home, "%s/python:/its/own" % self.home))
        # Each is built by the compiler its own PATH names, and the counts of both lie in the one place.
        said = [subprocess.run([str(self.home / name / "cc"), "a.c"], capture_output=True, text=True).stdout
                for name in ("bin", "bin-1")]
        self.assertEqual(said, ["first\n", "second\n"])
        self.assertEqual((one["env"]["NANOLIZE_COVERAGE"], two["env"]["NANOLIZE_COVERAGE"]), (str(self.home),) * 2)

    def test_a_python_process_started_with_those_variables_notes_the_functions_it_calls(self):
        made = product_coverage.environment(self.home, {"PATH": "/usr/bin:/bin"})
        (self.tree / "tool.py").write_text(
            "import threading\ndef used(x):\n    return x + 1\ndef unused():\n    return 0\n"
            "def in_thread():\n    used(2)\nworker = threading.Thread(target=in_thread)\nworker.start()\nworker.join()\n"
            "print(used(1))\n", encoding="utf-8")
        done = subprocess.run([sys.executable, "tool.py"], cwd=self.tree, capture_output=True, text=True, timeout=120,
                              env={"PATH": "/usr/bin:/bin", "PYTHONPATH": made["env"]["PYTHONPATH"],
                                   "NANOLIZE_COVERAGE": made["env"]["NANOLIZE_COVERAGE"]})
        self.assertEqual((done.returncode, done.stdout), (0, "2\n"), done.stderr)
        noted = [line for notes in (self.home / "data").iterdir() if notes.is_file() for line in notes.read_text().splitlines()]
        self.assertEqual(len(noted), len(set(noted)))  # a function is noted once, however often it is called
        self.assertEqual(sum(line.endswith("\tused\t2") for line in noted), 1)
        found = product_coverage.collect(self.tree, self.home, ["tool.py"], gcov=self.gcov())
        self.assertEqual({key: found[key] for key in ("unrun", "languages", "nothing_for")},
                         {"unrun": {"tool.py": [{"name": "unused", "line": 4}]},
                          "languages": {"c": False, "python": True, "node": False}, "nothing_for": []})
        # The function that never ran is told whole, by an interpreter that notes lines and by one that does not;
        # only the first knows which lines ran.
        self.assertEqual(product_coverage.ranges(found["lines"]["tool.py"]), [[4, 5]])
        self.assertEqual(found["lines"]["tool.py"]["whole"], [[4, 5]])
        if hasattr(sys, "monitoring"):
            self.assertEqual(found["lines"]["tool.py"], {"never": [[4, 5]], "ran": [[1, 3], [6, 11]], "whole": [[4, 5]]})
        else:
            self.assertEqual(found["lines"]["tool.py"], {"never": [], "ran": [], "whole": [[4, 5]]})
        # Without the variable the start-up file does nothing. (One file of function notes a process; an
        # interpreter that tells its lines leaves a second, of lines.)
        left = sorted(path.name for path in (self.home / "data").iterdir() if path.is_file())
        self.assertEqual([name.partition("-")[0] for name in left if not name.startswith("pylines-")], ["python"])
        quiet = subprocess.run([sys.executable, "-c", "print(1)"], capture_output=True, text=True, timeout=120,
                               env={"PATH": "/usr/bin:/bin", "PYTHONPATH": made["env"]["PYTHONPATH"]})
        self.assertEqual((quiet.returncode, quiet.stderr,
                          sorted(path.name for path in (self.home / "data").iterdir() if path.is_file())), (0, "", left))


    def test_a_process_that_ends_without_its_exit_handlers_has_left_its_notes(self):
        # Review trace2, finding 8: a pool's workers end by _exit. A function is noted at its first call, and a
        # forked worker writes a file of its own.
        made = product_coverage.environment(self.home, {"PATH": "/usr/bin:/bin"})
        (self.tree / "frames.py").write_text(
            "import os\ndef frame():\n    return 1\ndef shade():\n    return 2\ndef never():\n    return 3\n"
            "frame()\nworker = os.fork()\nif worker == 0:\n    shade()\n    os._exit(0)\n"
            "os.waitpid(worker, 0)\nos._exit(0)\n", encoding="utf-8")
        done = subprocess.run([sys.executable, "frames.py"], cwd=self.tree, capture_output=True, text=True, timeout=120,
                              env={"PATH": "/usr/bin:/bin", "PYTHONPATH": made["env"]["PYTHONPATH"],
                                   "NANOLIZE_COVERAGE": made["env"]["NANOLIZE_COVERAGE"]})
        self.assertEqual(done.returncode, 0, done.stderr)
        # The process's notes and its worker's (and of each, where the interpreter tells its lines, a file of lines).
        self.assertEqual([path.name.partition("-")[0] for path in sorted((self.home / "data").iterdir())
                          if path.is_file() and not path.name.startswith("pylines-")], ["python", "python"])
        found = product_coverage.collect(self.tree, self.home, ["frames.py"], gcov=self.gcov())
        self.assertEqual(found["unrun"], {"frames.py": [{"name": "never", "line": 6}]})


    def test_no_note_is_written_into_a_file_the_program_opens_after_it_closed_its_descriptors(self):
        # A program that closes every descriptor it does not know and then opens a file of its own is given the
        # lowest free number: a descriptor kept for the notes would be that file now.
        made = product_coverage.environment(self.home, {"PATH": "/usr/bin:/bin"})
        (self.tree / "daemon.py").write_text(
            "import os\ndef first():\n    return 1\ndef second():\n    return 2\ndef never():\n    return 3\n"
            "first()\nos.closerange(3, 64)\nown = os.open('own.txt', os.O_WRONLY | os.O_CREAT, 0o644)\n"
            "second()\nos.write(own, b'mine\\n')\nos.close(own)\n", encoding="utf-8")
        done = subprocess.run([sys.executable, "daemon.py"], cwd=self.tree, capture_output=True, text=True, timeout=120,
                              env={"PATH": "/usr/bin:/bin", "PYTHONPATH": made["env"]["PYTHONPATH"],
                                   "NANOLIZE_COVERAGE": made["env"]["NANOLIZE_COVERAGE"]})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.tree / "own.txt").read_text(), "mine\n")
        found = product_coverage.collect(self.tree, self.home, ["daemon.py"], gcov=self.gcov())
        self.assertEqual(found["unrun"], {"daemon.py": [{"name": "never", "line": 6}]})


class CollectTests(Scratch):
    def test_a_function_ran_where_it_was_entered_or_where_one_of_its_lines_ran(self):
        # to8 was put into its callers by the compiler: never entered, its lines ran. ease never ran at all.
        header = self.counted("src/common.h", [("to8", 10, 13, 0), ("wave", 15, 17, 0), ("ease", 20, 22, 0)],
                              [(10, 0), (11, 147456), (12, 146088), (15, 0), (16, 0), (20, 0), (21, 0)])
        scene = self.counted("src/scene_b.c", [("main", 5, 30, 1), ("helper", 40, 44, 0)], [(6, 1), (41, 0)])
        gcov = self.gcov(**{"build/scene_b": {"current_working_directory": str(self.tree), "files": [header, scene]}})
        found = product_coverage.collect(self.tree, self.home, ["src/common.h", "src/scene_b.c"], gcov=gcov)
        self.assertEqual(found["unrun"], {"src/common.h": [{"name": "wave", "line": 15}, {"name": "ease", "line": 20}],
                                          "src/scene_b.c": [{"name": "helper", "line": 40}]})
        self.assertEqual((found["languages"], found["nothing_for"]), ({"c": True, "python": False, "node": False}, []))

    def test_a_function_of_a_file_two_programs_hold_ran_where_either_ran_it(self):
        functions = [("wave", 15, 17, 0), ("ease", 20, 22, 0), ("extra", 30, 32, 0)]
        in_a = self.counted("src/common.h", functions, [(16, 96)])      # wave ran in the first program
        in_b = self.counted("../src/common.h", functions, [(21, 5)])    # ease in the second, compiled in build/
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [in_a]},
                            "build/b": {"current_working_directory": str(self.tree / "build"), "files": [in_b]}})
        found = product_coverage.collect(self.tree, self.home, ["src/common.h"], gcov=gcov)
        self.assertEqual(found["unrun"], {"src/common.h": [{"name": "extra", "line": 30}]})

    def test_nothing_is_said_of_the_sources_of_an_object_that_left_no_counts(self):
        # Review trace2, finding 8: program b was ended by a closed pipe and wrote no counts. Its object's notes
        # are there; the header it shares with program a has count 0 for only_b in a's counts, and only_b ran.
        functions = [("only_b", 5, 5, 0), ("nobody", 7, 7, 0)]
        in_a = {"current_working_directory": str(self.tree),
                "files": [self.counted("src/common.h", functions), self.counted("src/a.c", [("main", 1, 9, 1), ("spare", 11, 12, 0)]),
                          self.counted("src/own.h", [("idle", 3, 4, 0)])]}
        in_b = {"current_working_directory": str(self.tree),
                "files": [self.counted("src/common.h", functions), self.counted("src/b.c", [("main", 1, 9, 0)])]}
        gcov = self.gcov(**{"build/a": in_a})
        (self.tree / "build" / "a.gcno").write_bytes(b"")  # the notes of an object that has its counts
        (self.tree / "build" / "b.gcno").write_bytes(b"")
        (self.tree / "build" / "b.gcno.json").write_text(json.dumps(in_b) + "\n", encoding="utf-8")
        files = ["src/a.c", "src/b.c", "src/common.h", "src/own.h"]
        found = product_coverage.collect(self.tree, self.home, files, gcov=gcov)
        self.assertEqual(found["unrun"], {"src/a.c": [{"name": "spare", "line": 11}], "src/own.h": [{"name": "idle", "line": 3}]})
        self.assertEqual((found["nothing_for"], found["languages"]["c"]), (["src/b.c", "src/common.h"], True))
        # An object's notes that cannot be read: which sources it has is not known, so no C file is answered for.
        (self.tree / "build" / "c.gcno").write_bytes(b"")
        found = product_coverage.collect(self.tree, self.home, files, gcov=gcov)
        self.assertEqual((found["unrun"], found["nothing_for"]), ({}, files))
        (self.tree / "build" / "c.gcno").unlink()
        # A count file that cannot be read: the same.
        (self.tree / "build" / "d.gcda").write_bytes(b"")
        found = product_coverage.collect(self.tree, self.home, files, gcov=gcov)
        self.assertEqual((found["unrun"], found["nothing_for"], found["languages"]["c"]), ({}, files, True))

    def test_a_count_of_a_file_outside_the_tree_is_not_taken_for_a_file_of_the_tree(self):
        # A folder beside the tree whose path is as long as the tree's: its src/a.c is not the tree's src/a.c.
        beside = self.top / "eert"
        (beside / "src").mkdir(parents=True)
        other = self.counted(str(beside / "src" / "a.c"), [("ghost", 1, 2, 0)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [other]}})
        found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=gcov)
        self.assertEqual((found["unrun"], found["nothing_for"]), ({}, ["src/a.c"]))

    def test_what_nothing_can_be_said_of_is_named(self):
        outside = self.counted("/usr/include/stdio.h", [("putc", 1, 2, 0)])
        mine = self.counted("src/a.c", [("main", 1, 9, 1)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [outside, mine]}})
        (self.tree / "src" / "broken.py").write_text("def f(:\n", encoding="utf-8")
        (self.home / "data" / "python-9.txt").write_text("%s\t<module>\t1\n" % (self.tree / "src" / "broken.py"))
        (self.tree / "src" / "never.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        files = ["src/a.c", "src/not_built.c", "shader.glsl", "render.sh", "src/broken.py", "src/never.py"]
        found = product_coverage.collect(self.tree, self.home, files, gcov=gcov)
        self.assertEqual(found["unrun"], {})  # a file all of whose functions ran is not listed
        self.assertEqual(found["nothing_for"], ["render.sh", "shader.glsl", "src/broken.py", "src/never.py",
                                                "src/not_built.c"])
        none = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=str(self.top / "no-such-gcov"))
        # (python: the note this test wrote for the file that does not parse)
        # (silent: nothing is said of the file because its counts could not be read, not because nothing counts it)
        self.assertEqual(none, {"unrun": {}, "lines": {}, "languages": {"c": False, "python": True, "node": False},
                                "nothing_for": ["src/a.c"], "silent": ["src/a.c"]})
        self.assertNotIn("silent", found)

    def test_a_python_function_is_known_by_its_def_or_by_its_first_decorator(self):
        (self.tree / "tools").mkdir()
        (self.tree / "tools" / "mix.py").write_text(
            "import functools\n\n@functools.lru_cache\ndef cached(x):\n    return x\n\n\ndef plain():\n    return 1\n\n\n"
            "class Mixer:\n    def run(self):\n        return 2\n\n    async def later(self):\n        return 3\n",
            encoding="utf-8")
        path = str(self.tree / "tools" / "mix.py")
        (self.home / "data" / "python-7.txt").write_text(
            "%s\t<module>\t1\n%s\tcached\t3\n%s\trun\t13\n/usr/lib/python3/wave.py\topen\t500\nnot a line\n"
            % (path, path, path), encoding="utf-8")
        (self.tree / "tools" / "loaded.py").write_text("def never_called():\n    return 1\n", encoding="utf-8")
        with (self.home / "data" / "python-8.txt").open("w", encoding="utf-8") as notes:
            notes.write("%s\t<module>\t1\n" % (self.tree / "tools" / "loaded.py"))  # loaded, and nothing of it called
        found = product_coverage.collect(self.tree, self.home, ["tools/mix.py", "tools/loaded.py"], gcov=self.gcov())
        self.assertEqual(found["unrun"], {"tools/loaded.py": [{"name": "never_called", "line": 1}],
                                          "tools/mix.py": [{"name": "plain", "line": 8}, {"name": "later", "line": 16}]})
        self.assertEqual(found["nothing_for"], [])

    def test_the_program_that_reads_the_counts_is_held_as_the_verifier_s_decoder_is(self):
        # The count files are the render's: code of the project wrote them. The program that reads them outside
        # the render's sandbox may write no byte into a file, has a ceiling on its memory and no core file,
        # and gets nothing of this process's environment.
        import resource
        from unittest import mock
        from nanolize import product_video
        read = {"current_working_directory": str(self.tree),
                "files": [self.counted("src/a.c", [("main", 1, 9, 1), ("unused", 11, 13, 0)])]}
        self.gcov(**{"build/a": read})
        hard = resource.getrlimit(resource.RLIMIT_AS)[1]
        memory = product_video.MEMORY if hard == resource.RLIM_INFINITY else min(product_video.MEMORY, hard)
        careful = self.program(self.top / "tools" / "careful",
                               '[ "$(ulimit -f)" = 0 ] && [ "$(ulimit -c)" = 0 ] && [ "$(ulimit -v)" = %d ] || exit 8\n'
                               '[ -z "$A_WORD_OF_THE_CALLER" ] && [ "$PATH" = "%s" ] || exit 9\ncat "$3.json"\n'
                               % (memory // 1024, os.defpath))
        with mock.patch.dict(os.environ, {"A_WORD_OF_THE_CALLER": "kept from it"}):
            found = product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=careful)
        self.assertEqual((found["unrun"], found["nothing_for"]), ({"src/a.c": [{"name": "unused", "line": 11}]}, []))
        # One that writes beside the count file gets no byte into it (and what it read is not taken where the
        # system ended it for the attempt).
        writing = self.program(self.top / "tools" / "writing", 'echo taken > "$3.copy"\ncat "$3.json"\n')
        product_coverage.collect(self.tree, self.home, ["src/a.c"], gcov=writing)
        copy = self.tree / "build" / "a.gcda.copy"
        self.assertEqual(copy.stat().st_size if copy.exists() else 0, 0)

    def test_the_reading_of_the_counts_ends_with_the_time_it_is_given(self):
        import types
        from unittest import mock
        files = {"build/" + name: {"current_working_directory": str(self.tree),
                                   "files": [self.counted("src/%s.c" % name, [("main", 1, 9, 1)])]} for name in "ab"}
        gcov, real, wanted = self.gcov(**files), subprocess.run, ["src/a.c", "src/b.c"]

        def reading(deadline, takes=20, cut=()):
            """collect with a clock of the test's own: each reading takes ``takes`` seconds of it; the readings
            numbered in ``cut`` end as one that ran out of the time it was given. (The answer or the error,
            the times the readings were given)."""
            clock, given = [1000.0], []

            def run(*arguments, **more):
                given.append(more["timeout"])
                clock[0] += takes
                if len(given) in cut:
                    raise subprocess.TimeoutExpired(arguments[0], more["timeout"])
                return real(*arguments, **more)

            with mock.patch.object(product_coverage, "time", types.SimpleNamespace(monotonic=lambda: clock[0])), \
                    mock.patch.object(product_coverage.subprocess, "run", run):
                try:
                    return product_coverage.collect(self.tree, self.home, wanted, gcov=gcov,
                                                    **({} if deadline is None else {"deadline": deadline})), given
                except TimeoutError as error:
                    return error, given

        limit = product_coverage.GCOV_SECONDS
        found, given = reading(None)
        self.assertEqual((found["nothing_for"], given), ([], [limit, limit]))
        # A reading is given what is left of the batch's time where that is less than its own.
        found, given = reading(1030.0)
        self.assertEqual((found["nothing_for"], given), ([], [30.0, 10.0]))
        # No reading starts when the time is over, and half a reading is no hint: an error, not an answer.
        found, given = reading(1015.0)
        self.assertEqual((type(found), given), (TimeoutError, [15.0]))
        found, given = reading(999.0)
        self.assertEqual((type(found), given), (TimeoutError, []))
        # A reading that the batch's time cut is that error too; one that its own time cut, with time left for
        # the batch, is a count file that was not read: the reading goes on, and nothing is said of any file.
        found, given = reading(1015.0, cut=(2,), takes=10)
        self.assertEqual((type(found), given), (TimeoutError, [15.0, 5.0]))
        found, given = reading(5000.0, cut=(1,))
        self.assertEqual((found["nothing_for"], found["unrun"], given), (["src/a.c", "src/b.c"], {}, [limit, limit]))
        # The notes of an object that left no counts are read in the same time as the counts.
        (self.tree / "build" / "c.gcno").write_bytes(b"")
        (self.tree / "build" / "c.gcno.json").write_text(json.dumps({"current_working_directory": str(self.tree), "files": [
            self.counted("src/c.c", [("main", 1, 9, 0)])]}) + "\n", encoding="utf-8")
        found, given = reading(1045.0)
        self.assertEqual((found["nothing_for"], given), ([], [45.0, 25.0, 5.0]))
        found, given = reading(1041.0, takes=20, cut=(3,))
        self.assertEqual((type(found), given), (TimeoutError, [41.0, 21.0, 1.0]))

    def test_only_so_many_count_files_of_one_render_are_read(self):
        from unittest import mock
        first = self.counted("src/a.c", [("main", 1, 9, 1)])
        second = self.counted("src/b.c", [("main", 1, 9, 1)])
        gcov = self.gcov(**{"build/a": {"current_working_directory": str(self.tree), "files": [first]},
                            "build/b": {"current_working_directory": str(self.tree), "files": [second]}})
        with mock.patch.object(product_coverage, "MAX_DATA_FILES", 1):  # counts that were not read: nothing is said
            self.assertEqual(product_coverage.collect(self.tree, self.home, ["src/a.c", "src/b.c"], gcov=gcov)["nothing_for"],
                             ["src/a.c", "src/b.c"])
        self.assertEqual(product_coverage.collect(self.tree, self.home, ["src/a.c", "src/b.c"], gcov=gcov)["nothing_for"], [])


@unittest.skipIf(not (shutil.which("cc") and shutil.which("gcov")), "a compiled program's counts need cc and gcov")
class CompiledTests(Scratch):
    def test_a_folded_call_ran_and_a_program_that_left_by_exit_says_nothing(self):
        # Review trace2, finding 8, with the real compiler: folded(3) is worked out by the compiler; program b
        # leaves by _exit and writes no counts.
        (self.tree / "fold.h").write_text("static inline int folded(int x) { return x * 3; }\n"
                                          "static int nobody(int x) { return x + 1; }\n", encoding="utf-8")
        (self.tree / "common.h").write_text("static int only_b(int x) { return x - 1; }\n"
                                            "static int nowhere(int x) { return x; }\n", encoding="utf-8")
        (self.tree / "a.c").write_text('#include <stdio.h>\n#include "fold.h"\n#include "common.h"\n'
                                       'int main(void) { printf("a %d\\n", folded(3)); return 0; }\n', encoding="utf-8")
        (self.tree / "b.c").write_text('#include <stdio.h>\n#include <unistd.h>\n#include "common.h"\n'
                                       'int main(int n, char **v) { printf("b %d\\n", only_b(n)); fflush(stdout); _exit(0); }\n',
                                       encoding="utf-8")
        made = product_coverage.environment(self.home)
        if "cc" not in made["compilers"]:
            self.skipTest("cc is no GNU compiler here")
        env = {**os.environ, **made["env"]}
        said = ""
        for name in ("a", "b"):
            subprocess.run(["cc", "-O2", "-o", name, name + ".c"], cwd=self.tree, env=env, check=True, capture_output=True,
                           timeout=300)
            said += subprocess.run(["./" + name], cwd=self.tree, env=env, check=True, capture_output=True, text=True,
                                   timeout=60).stdout
        self.assertEqual(said, "a 9\nb 0\n")
        found = product_coverage.collect(self.tree, self.home, ["a.c", "b.c", "common.h", "fold.h"])
        self.assertEqual(found["unrun"], {"fold.h": [{"name": "nobody", "line": 2}]})
        self.assertEqual(found["nothing_for"], ["b.c", "common.h"])


def unusable():
    wanted = product_sample.missing()
    return wanted or (None if shutil.which("gcov") else "the counts of a compiled function are read with gcov")


@unittest.skipIf(unusable(), unusable())
class SampleTests(Scratch):
    def test_the_one_function_of_the_sample_that_never_runs_is_named(self):
        from nanolize import product_video
        tree = self.top / "film"
        product_sample.project(tree, commit=False)
        made = product_coverage.environment(self.home)
        self.assertIn("cc", made["compilers"])
        env = {**os.environ, "FFMPEG": product_video.tools()["ffmpeg"], **made["env"]}
        done = subprocess.run(["bash", "-c", 'ulimit -u 4096; exec "$@"', "_", "./render.sh"], cwd=tree, env=env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        found = product_coverage.collect(tree, self.home, product_sample.USED)
        # ease: "an easing curve of an earlier cut of the film: no scene calls it". to8 and wave are put into their
        # callers by the compiler and ran there; the score's one function ran.
        self.assertEqual({key: found[key] for key in ("unrun", "languages", "nothing_for")},
                         {"unrun": {"src/common.h": [{"name": "ease", "line": 20}]},
                          "languages": {"c": True, "python": True, "node": False}, "nothing_for": ["render.sh"]})
        # And by line: ease is told whole, from its first line to its brace, and no line of to8 or of wave is.
        self.assertLessEqual({"src/common.h", "src/scene_a.c", "src/scene_b.c"}, set(found["lines"]))
        self.assertEqual(product_coverage.ranges(found["lines"]["src/common.h"]), [[20, 22]])
        ran = {number for first, last in found["lines"]["src/common.h"]["ran"] for number in range(first, last + 1)}
        self.assertTrue({11, 12, 16} <= ran, ran)


class MeasureTests(unittest.TestCase):
    """Only measuring (``measure``): what it asks of Git and of a batch of renders."""

    def test_the_commit_s_files_are_asked_of_git_by_the_helper_that_decides_its_repository(self):
        from unittest.mock import patch

        from nanolize import product_runs, repository
        asked, sent, code = [], [], [0]

        def listed(root, *arguments, **more):
            asked.append((root, arguments, more))
            return subprocess.CompletedProcess(arguments, code[0], stdout=b"src/a.c\0render.sh\0", stderr=b"fatal: not a tree\n")

        def rendered(root, block, renders, seconds):
            sent.extend(renders)
            return {"renders": {}}

        block = {"kind": "video", "build": [], "commands": [
            {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], "timeout": 60}]}
        with patch.object(repository, "run_git", side_effect=listed), patch.object(product_runs, "product", side_effect=rendered):
            found = product_coverage.measure("/the/owner/s/checkout", block, "abc123")
            # (run_git runs no hook and no program a setting of the repository names; with fetches false it
            # fetches nothing either: the repository is the owner's, and only read. tests/test_git_places.py
            # holds that no other module of the package starts git.)
            self.assertEqual(asked, [(Path("/the/owner/s/checkout"), ("ls-tree", "-r", "-z", "--name-only", "abc123"),
                                      {"fetches": False})])
            self.assertEqual([(entry["commands"], entry["coverage"]) for entry in sent], [(["film"], ["render.sh", "src/a.c"])])
            self.assertEqual((found["commands"], found["nothing_for"]), ([], ["render.sh", "src/a.c"]))
            code[0] = 128  # a commit the repository does not hold: said, and nothing is rendered
            with self.assertRaisesRegex(RuntimeError, "does not list the files of the commit abc123: fatal: not a tree$"):
                product_coverage.measure("/the/owner/s/checkout", block, "abc123")
            self.assertEqual(len(sent), 1)


if __name__ == "__main__":
    unittest.main()
