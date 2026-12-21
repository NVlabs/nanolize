# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A compiler that a build names by a full path, in a render that counts what ran: which programs of
a recorded render are compilers, the wrapper that is prepared for each, when the sandbox puts it in
the compiler's place, and one real build through the sandbox."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from nanolize import check_sandbox, confinement, product_contract, product_coverage, product_runs

from test_product_coverage_lines import HEADER, PROGRAM


class Scratch(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-coverage-test-")
        self.addCleanup(scratch.cleanup)
        self.top = Path(scratch.name).resolve()
        self.home = self.top / "coverage"
        self.wrapped = self.top / "coverage-wrapped"  # where the wrappers lie: beside the counts, not in them

    def program(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n" + text, encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def wrapper(self, number, real):
        """A wrapper as the verifier prepares one, at its place beside the counts."""
        path = self.wrapped / "over" / number
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(product_coverage._script(real, "gnu", self.home), encoding="utf-8")
        return str(path)

    def compiler(self, path, says="cc (GCC) 13.3.0\nCopyright (C) 2023 Free Software Foundation, Inc."):
        return self.program(path, 'if [ "$1" = --version ]; then echo "%s"; else echo "${0##*/}: $*"; fi\n' % says)


class CompilersTests(unittest.TestCase):
    def test_the_compilers_a_recorded_render_started_by_a_path_outside_its_tree_are_found(self):
        runs = ["/usr/bin/gcc", "/usr/bin/gcc", "/opt/cross/bin/aarch64-linux-gnu-g++-13", "/usr/lib/llvm-18/bin/clang++",
                "/usr/bin/../bin/cc", "/usr/bin/c++-", "/usr/bin/python3", "/usr/bin/gcc-ar", "/usr/bin/ccache",
                "@ROOT@/build/cc", "gcc", "", None, 7]
        graph = {"steps": [{"runs": [{"program": program} for program in runs[:5]]}, {"runs": "none"}, "a step",
                           {"runs": [{"program": program} for program in runs[5:]] + ["a run"]}], "launcher": {"commands": [["/usr/bin/gcc"]]}}
        # Each once, a full path made plain; not a tool beside a compiler. A compiler of the tree and one without
        # a full path are answered as the record names them: no wrapper can stand for them, and the render is to know.
        self.assertEqual(product_coverage.compilers(graph), ["/opt/cross/bin/aarch64-linux-gnu-g++-13", "/usr/bin/cc",
                                                             "/usr/bin/gcc", "/usr/lib/llvm-18/bin/clang++",
                                                             "@ROOT@/build/cc", "gcc"])
        named = {"steps": [{"runs": [{"program": name} for name in ("/usr/local/bin/gcc13", "/usr/bin/clang18", "/usr/bin/zig")]}]}
        self.assertEqual(product_coverage.compilers(named), ["/usr/bin/clang18", "/usr/local/bin/gcc13"])
        for nothing in (None, [], {}, {"steps": None}, {"steps": [{"runs": [{"argv": ["/usr/bin/gcc"]}]}]}):
            self.assertEqual(product_coverage.compilers(nothing), [], nothing)


class AbsoluteTests(Scratch):
    def test_a_wrapper_is_prepared_for_each_compilers_own_file_and_becomes_it_under_the_name_it_was_called_by(self):
        tools = self.top / "prefix" / "bin"
        real = self.compiler(tools / "tool-gcc-9")
        (tools / "gcc").symlink_to("tool-gcc-9")                 # a name of the same directory: the compiler under that name
        (tools / "gcc-9").symlink_to("gcc")                      # ... also through a second link of that directory
        (tools / "cc").symlink_to(real)                          # a link that names the file by its full path: not such a name
        (tools / "notes-gcc").symlink_to("tool-gcc-9")           # a name that is no compiler's
        other = self.top / "elsewhere" / "g++"
        other.parent.mkdir()
        other.symlink_to(real)                                   # a name of another directory
        clang = self.compiler(self.top / "llvm" / "bin" / "clang-23", "clang version 23.1.7")
        self.program(self.top / "prefix" / "bin" / "ld", "exit 0\n")   # says nothing of itself: no compiler
        (tools / "plain").write_text("no program")
        made = product_coverage.absolute(self.home, [str(tools / "gcc"), str(other), real, clang, str(tools / "ld"),
                                                     str(tools / "plain"), str(tools / "gone"), "/"])
        self.assertEqual(made, [
            {"real": real, "wrapper": str(self.wrapped / "over" / "1"), "mirror": str(self.wrapped / "real" / "1"), "kind": "gnu"},
            {"real": clang, "wrapper": str(self.wrapped / "over" / "2"), "mirror": str(self.wrapped / "real" / "2"), "kind": "clang"}])
        self.assertEqual([sorted(path.name for path in (self.wrapped / name).iterdir()) for name in ("over", "real")],
                         [["1", "2"], ["1", "2"]])
        self.assertEqual(list((self.wrapped / "real" / "1").iterdir()), [])  # the sandbox fills it; nothing is copied
        # Nothing of it lies in the directory of the counts, which the render writes; a caller names another place.
        self.assertEqual(sorted(path.name for path in self.home.iterdir()), ["data"])
        named = product_coverage.absolute(self.home, [real], self.top / "the-verifier-s-own")
        self.assertEqual(named[0]["wrapper"], str(self.top / "the-verifier-s-own" / "over" / "1"))
        # Where the sandbox shows the compiler's directory again, the wrapper becomes the compiler there, under
        # the name it was itself called by, with the kind's options, and notes where it was started.
        again = self.wrapped / "real" / "1" / "bin"
        again.mkdir()
        for name in ("tool-gcc-9", "gcc", "gcc-9", "cc"):
            self.compiler(again / name)

        def started(name):
            link = self.top / "called" / name
            link.parent.mkdir(exist_ok=True)
            link.symlink_to(self.wrapped / "over" / "1")
            return subprocess.run([str(link), "a b.c"], capture_output=True, text=True, cwd=self.top).stdout

        options = " --coverage -fkeep-inline-functions -fkeep-static-functions -fno-early-inlining\n"
        self.assertEqual([started(name) for name in ("gcc", "gcc-9", "cc", "g++", "tool-gcc-9")],
                         ["gcc: a b.c" + options, "gcc-9: a b.c" + options, "tool-gcc-9: a b.c" + options,
                          "tool-gcc-9: a b.c" + options, "tool-gcc-9: a b.c" + options])
        self.assertEqual((self.home / "data" / "ran-gnu").read_text(), (str(self.top) + "\t\tcompiled\n") * 5)
        # And that it ran at all: a compiler that was to be wrapped and left no such note compiled without counts.
        self.assertEqual(sorted(path.name for path in (self.home / "data").iterdir()), ["over-1", "ran-gnu"])
        # Of a long record only the first programs are asked what they are.
        seen = []
        product_coverage.absolute(self.top / "long", ["/nowhere/gcc-%d" % number for number in range(200)] + [real],
                                  kind=lambda program: seen.append(program))
        self.assertEqual(seen, [])  # (none of the first is a file; the one behind them is not asked)

    def test_no_more_than_a_few_compilers_are_wrapped(self):
        tools = self.top / "many" / "bin"
        made = product_coverage.absolute(self.home, [self.compiler(tools / ("gcc-%d" % number)) for number in range(1, 20)])
        self.assertEqual((len(made), product_coverage.MAX_ABSOLUTE), (16, 16))


class OverTests(Scratch):
    def entry(self, real):
        (self.home / "over").mkdir(parents=True, exist_ok=True)
        (self.home / "real" / "1").mkdir(parents=True, exist_ok=True)
        (self.home / "over" / "1").write_text(product_coverage._script(str(real), "gnu", self.home))
        return {"real": str(real), "wrapper": str(self.home / "over" / "1"), "mirror": str(self.home / "real" / "1"), "kind": "gnu"}

    def test_a_wrapper_stands_in_a_compilers_place_only_where_the_second_view_shows_nothing_that_is_kept(self):
        real = Path(self.program(self.top / "prefix" / "bin" / "gcc", "exit 0\n"))
        prefix, entry = self.top / "prefix", self.entry(real)
        binds = ["--ro-bind", str(prefix), entry["mirror"], "--ro-bind", entry["wrapper"], str(real)]
        elsewhere = [self.top / "tree", self.top / "hidden", self.top / "temporary"]
        self.assertEqual(check_sandbox._over([entry], elsewhere), binds)
        # The directory two above the compiler holds something that is kept, is something that is kept, or lies in it.
        for kept in (prefix / "share" / "secret", prefix, self.top):
            self.assertEqual(check_sandbox._over([entry], [*elsewhere, kept]), [], kept)
        # The top of the machine is never seen a second time.
        top = self.entry(Path("/bin"))
        self.assertEqual(check_sandbox._over([{**top, "real": "/etc/passwd"}, {**top, "real": "/"}], []), [])
        # What the check could have written is not bound, nor a link in the wrapper's or the second view's place:
        # the sandbox program follows a link at a bind's source outside the sandbox, to a file the check may not read.
        self.assertEqual(check_sandbox._over([entry], elsewhere, [self.home]), [])
        self.assertEqual(check_sandbox._over([entry], elsewhere, [self.top / "tree"]), binds)
        secret = self.top / "hidden" / "key"
        secret.parent.mkdir()
        secret.write_text("kept from the check")
        for name in ("wrapper", "mirror"):
            moved = Path(entry[name]).rename(self.top / ("moved-" + name))
            Path(entry[name]).symlink_to(secret if name == "wrapper" else self.top / "hidden")
            self.assertEqual(check_sandbox._over([entry], elsewhere), [], name)
            Path(entry[name]).unlink()
            moved.rename(entry[name])
        self.assertEqual(check_sandbox._over([entry], elsewhere), binds)
        # A file in the wrapper's place that is no wrapper (any file of the machine an entry could name) is not bound.
        other = self.home / "over" / "3"
        other.write_text("#!/bin/sh\necho a script of another making\n")
        self.assertEqual(check_sandbox._over([{**entry, "wrapper": str(other)}], elsewhere), [])
        # What was not prepared, or is no entry: nothing for it, and the others stand.
        gone = {**entry, "wrapper": str(self.home / "over" / "2")}
        self.assertEqual(check_sandbox._over([gone, {**entry, "mirror": str(self.home / "real" / "2")},
                                              {**entry, "real": str(prefix / "bin" / "none")}, {"real": str(real)}, "x", entry], elsewhere), binds)
        for nothing in (None, [], "entries", {"real": str(real)}):
            self.assertEqual(check_sandbox._over(nothing, elsewhere), [])

    def test_no_manifest_can_name_what_the_sandbox_puts_over_a_file(self):
        block = {"kind": "video", "commands": [{"id": "film", "argv": ["./render.sh"], "outputs": ["out/film.mp4"]}]}
        product_contract.normalize(block)
        for where in ("commands", "build"):
            made = {**block, "build": [{"argv": ["make"]}]}
            made[where] = [{**made[where][0], "_over": [{"real": "/usr/bin/gcc", "wrapper": "/tmp/x", "mirror": "/tmp/y"}]}]
            with self.assertRaisesRegex(ValueError, "unknown field _over"):
                product_contract.normalize(made)


class CountingTests(Scratch):
    def test_a_counted_render_prepares_the_wrappers_once_and_every_step_is_given_them(self):
        real = self.compiler(self.top / "prefix" / "bin" / "gcc")
        checks = [{"name": "product-build-1", "argv": ["make"]}, {"name": "product-command-film", "argv": ["./render.sh"]}]
        asked = product_coverage._kind  # (the stand-ins are this test's own; a batch asks inside the sandbox)
        more = product_runs._counting({"coverage": self.home, "writable": [self.home]}, checks, [real, real], asked)
        self.assertEqual(more["_over"], [{"real": real, "wrapper": str(self.wrapped / "over" / "1"),
                                          "mirror": str(self.wrapped / "real" / "1"), "kind": "gnu"}])
        # (A batch names the place of the wrappers itself: beside the tree and the counts, in what it made for the render.)
        named = product_runs._counting({"coverage": self.top / "named", "writable": [], "wrapped": self.top / "own"}, checks,
                                       [real], asked)
        self.assertEqual(named["_over"][0]["wrapper"], str(self.top / "own" / "over" / "1"))
        self.assertEqual([product_runs._given(made, more)["_over"] for made in checks], [more["_over"]] * 2)
        self.assertIs(more["_plain"], False)
        # A compiler of the recorded render that cannot be wrapped (it says nothing of itself): the batch says so,
        # and collect then says nothing of compiled code.
        odd = self.program(self.top / "prefix" / "bin" / "cc", "exit 0\n")
        self.assertIs(product_runs._counting({"coverage": self.top / "odd", "writable": []}, checks, [real, odd], asked)["_plain"], True)
        # ... and so is one of the tree, or one the record names without a full path: none of them is asked.
        for name in ("@ROOT@/tools/gcc", "tools/bin/clang"):
            made = product_runs._counting({"coverage": self.top / "tree-s-own", "writable": []}, checks, [real, name], asked)
            self.assertEqual((len(made["_over"]), made["_plain"]), (1, True), name)
        # Without somebody who asks inside the sandbox no program of the record is started, and none is wrapped.
        marked = self.program(self.top / "prefix" / "bin" / "g++", "touch %s\necho 'Free Software Foundation'\n" % (self.top / "started"))
        unasked = product_runs._counting({"coverage": self.top / "unasked", "writable": []}, checks, [marked])
        self.assertEqual((unasked["_over"], unasked["_plain"], (self.top / "started").exists()), ([], True, False))
        # A render whose build names no compiler by a full path: nothing is prepared, and no step has the key.
        plain = product_runs._counting({"coverage": self.top / "plain", "writable": [self.top / "plain"]}, checks)
        self.assertEqual((plain["_over"], "_over" in product_runs._given(checks[0], plain)), ([], False))
        self.assertFalse((self.top / "plain-wrapped").exists())
        # The reader of such a compiler's counts stands beside it, where the steps' PATH names none ...
        more["_paths"] = [str(self.top / "a-path-without-tools")]
        self.assertFalse(Path(product_runs._reader(more)).exists())
        gcov = self.program(self.top / "prefix" / "bin" / "gcov", "exit 0\n")
        self.assertEqual(product_runs._reader(more), gcov)
        self.assertFalse(Path(product_runs._reader(more, "llvm-cov")).exists())  # (a GNU compiler: no reader of clang's)
        # ... and where that PATH names another one, there are two and none is taken: a reader of another
        # release reads the counts wrongly.
        self.program(self.top / "a-path-without-tools" / "gcov", "exit 0\n")
        self.assertFalse(Path(product_runs._reader(more)).exists())
        more["_paths"] = [str(self.top / "prefix" / "bin")]
        self.assertEqual(product_runs._reader(more), gcov)


def usable():
    if check_sandbox.program() is None:
        return "this machine has no usable sandbox"
    return None if shutil.which("gcc") and shutil.which("gcov") else "a compiled program's counts need gcc and gcov"


@unittest.skipIf(usable(), usable())
class SandboxTests(Scratch):
    def build(self, hidden=()):
        """One build and run in the sandbox by the machine's gcc, named by its full path: what collect says."""
        tree = self.top / "tree"
        tree.mkdir()
        (tree / "main.c").write_text(PROGRAM, encoding="utf-8")
        (tree / "common.h").write_text(HEADER, encoding="utf-8")
        gcc = shutil.which("gcc")
        self.assertTrue(os.path.isabs(gcc))
        product_coverage.environment(self.home, {"PATH": str(self.top / "no-compiler-on-this-path")})
        check = {"name": "product-build-1", "argv": ["sh", "-c", gcc + " -O2 -o main main.c && ./main"],
                 "_over": product_coverage.absolute(self.home, product_coverage.compilers(
                     {"steps": [{"runs": [{"program": gcc}]}]}))}
        self.assertEqual(len(check["_over"]), 1)
        with confinement.keeping([str(path) for path in hidden]):
            command, env, done = check_sandbox.confine(tree, check, {"PATH": "/usr/bin:/bin"}, [self.home])
        try:
            ran = subprocess.run(command, env=env, cwd=tree, capture_output=True, text=True, timeout=300)
        finally:
            done()
        self.assertEqual((ran.returncode, ran.stdout), (0, "55\n"), ran.stderr)
        mirror = check["_over"][0]["mirror"]
        return command, product_coverage.collect(tree, self.home, ["main.c", "common.h"])

    def test_a_build_that_names_its_compiler_by_a_full_path_is_counted_inside_the_sandbox(self):
        command, found = self.build()
        # After the directory of the counts is there, the compiler's directory a second time and the wrapper over it.
        writable = command.index("--bind", command.index(str(self.home)) - 2)
        self.assertEqual(command.count(str(self.wrapped / "over" / "1")), 1)
        self.assertGreater(command.index(str(self.wrapped / "over" / "1")), writable)
        self.assertEqual(found["nothing_for"], [])
        self.assertEqual({name: [function["name"] for function in functions] for name, functions in found["unrun"].items()},
                         {"common.h": ["unused"], "main.c": ["spare"]})
        self.assertEqual(product_coverage.ranges(found["lines"]["common.h"])[-1], [7, 9])
        # Outside the sandbox the compiler is what it was: nothing was written over it.
        self.assertFalse(Path(os.path.realpath(shutil.which("gcc"))).read_bytes().startswith(b"#!/bin/sh\nprintf"))

    def test_where_the_second_view_would_show_something_hidden_the_compiler_is_left_as_it_is(self):
        prefix = Path(os.path.realpath(shutil.which("gcc"))).parent.parent
        command, found = self.build(hidden=[prefix / "share" / "a-place-that-is-kept"])
        self.assertNotIn(str(self.wrapped / "over" / "1"), command)
        # The sandbox said so beside the wrapper, where the render cannot write; collect is silent by that.
        self.assertTrue((self.wrapped / "over" / "1.refused").is_file())
        # It compiled without counts: nothing is said of what it built.
        self.assertEqual((found["unrun"], found["lines"], found["nothing_for"]), ({}, {}, ["common.h", "main.c"]))

    def test_the_sandbox_counts_the_tree_among_what_a_second_view_may_not_hold(self):
        # A compiler two levels below the directory that holds the tree: its second view would show the tree
        # again, without what the sandbox lays over it.
        tree = self.top / "tree"
        tree.mkdir()
        real = self.program(self.top / "bin" / "gcc", "exit 0\n")
        over = [{"real": real, "wrapper": self.wrapper("1", real), "mirror": str(self.wrapped / "real" / "1"), "kind": "gnu"}]
        (self.wrapped / "real" / "1").mkdir(parents=True)
        with mock.patch.object(check_sandbox, "_over", wraps=check_sandbox._over) as asked:
            command, _, done = check_sandbox.confine(tree, {"name": "product-build-1", "argv": ["true"], "_over": over},
                                                     {"PATH": "/usr/bin:/bin"}, [self.home])
        done()
        self.assertEqual((command.count(real), (self.wrapped / "over" / "1.refused").is_file()), (0, True))
        # (What the rule is asked with: the tree and what the check writes are among what is kept, and are what it may write.)
        kept, writable = asked.call_args[0][1], asked.call_args[0][2]
        self.assertTrue({tree, self.home} <= set(map(Path, kept)), kept)
        self.assertEqual(list(map(Path, writable)), [tree, self.home])
        # Nor of what a sandbox makes anew: a compiler that lies in the machine's shared memory.
        shared = Path(tempfile.mkdtemp(dir="/dev/shm")) if os.access("/dev/shm", os.W_OK) else None
        if shared is not None:
            self.addCleanup(shutil.rmtree, shared, True)
            inside = self.program(shared / "bin" / "gcc", "exit 0\n")
            over[0] = {**over[0], "real": inside, "wrapper": self.wrapper("2", inside)}
            command, _, done = check_sandbox.confine(tree, {"name": "product-build-1", "argv": ["true"], "_over": over},
                                                     {"PATH": "/usr/bin:/bin"}, [self.home])
            done()
            self.assertEqual((command.count(over[0]["real"]), (self.wrapped / "over" / "2.refused").is_file()), (0, True))

    def test_a_compiler_of_the_record_is_asked_what_it_is_inside_the_sandbox(self):
        tree = self.top / "tree"
        tree.mkdir()
        made = {"name": "product-command-film", "argv": ["./render.sh"], "timeout": 60}
        asked = product_runs._kinds(tree, made)
        self.assertEqual(asked(os.path.realpath(shutil.which("gcc"))), "gnu")
        # A program that tries to write where the render may not (the account's own places are not there for it).
        outside = self.top / "written-by-the-program"
        spy = self.program(tree / "gcc", "echo started > %s\necho 'Free Software Foundation'\n" % outside)
        self.assertEqual((asked(spy), outside.exists()), ("gnu", False))
        self.assertIsNone(asked(str(self.top / "no-such-program")))

    def test_a_step_of_the_render_cannot_put_anything_in_the_wrappers_place(self):
        command, _ = self.build()
        wrapper = self.wrapped / "over" / "1"
        before = wrapper.read_bytes()
        tree = self.top / "tree"
        check = {"name": "product-command-film", "_over": product_coverage.absolute(self.home, [shutil.which("gcc")]),
                 "argv": ["sh", "-c", "rm -f %s; ln -s /etc/hostname %s; echo done > %s/data/written" % (wrapper, wrapper, self.home)]}
        command, env, done = check_sandbox.confine(tree, check, {"PATH": "/usr/bin:/bin"}, [self.home])
        try:
            subprocess.run(command, env=env, cwd=tree, capture_output=True, text=True, timeout=300)
        finally:
            done()
        # The step wrote where it may (the notes), and the wrapper is the file the verifier made.
        self.assertTrue((self.home / "data" / "written").is_file())
        self.assertEqual((wrapper.is_symlink(), wrapper.read_bytes()), (False, before))


if __name__ == "__main__":
    unittest.main()
