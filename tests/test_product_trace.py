# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The graph of a traced render (nanolize.product_trace): recorded logs, and one live trace.

``product_trace_sample.strace`` is a real trace of the sample project's render, made small: the
calls on files of the tree and on the compiler's temporary files, the processes and the pipes,
the tree named /work/film. The other logs are written here line by line in strace's own form,
one rule a test.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from nanolize import product_trace

import product_sample

ROOT = "/work/film"
SAMPLE = Path(__file__).with_name("product_trace_sample.strace")
ENV = '["HOME=/home/user", "PATH=/usr/bin:/bin"]'
READ, WRITE, UPDATE = "O_RDONLY", "O_WRONLY|O_CREAT|O_TRUNC", "O_RDWR|O_CREAT"
FILE = "{st_mode=S_IFREG|0644, st_size=4, ...}"


def quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def execve(pid, program, argv, env=ENV):
    return "%d execve(%s, [%s], %s) = 0" % (pid, quote(program), ", ".join(quote(word) for word in argv), env)


def spawn(parent, child, program, argv, env=ENV):
    """A shell starts a command: the child's first call is told before the parent's own returns."""
    return ["%d vfork( <unfinished ...>" % parent,
            "%d execve(%s, [%s], %s <unfinished ...>" % (child, quote(program), ", ".join(map(quote, argv)), env),
            "%d <... vfork resumed>)            = %d" % (parent, child),
            "%d <... execve resumed>)           = 0" % child]


def fork(parent, child):
    return "%d clone(child_stack=NULL, flags=CLONE_CHILD_CLEARTID|CLONE_CHILD_SETTID|SIGCHLD, " \
           "child_tidptr=0x7f0000000000) = %d" % (parent, child)


def thread(parent, child):
    return "%d clone3({flags=CLONE_VM|CLONE_FS|CLONE_FILES|CLONE_SIGHAND|CLONE_THREAD|CLONE_SYSVSEM|CLONE_SETTLS|" \
           "CLONE_PARENT_SETTID|CLONE_CHILD_CLEARTID, child_tid=0x7f0000000000, parent_tid=0x7f0000000000, " \
           "exit_signal=0, stack=0x7f0000000000, stack_size=0x3ffff00, tls=0x7f0000000000} => " \
           "{parent_tid=[%d]}, 88) = %d" % (parent, child, child)


def opened(pid, name, flags=READ, fd=3, cwd=ROOT, real=None):
    real = real or posixpath.normpath(posixpath.join(cwd, name))
    return "%d openat(AT_FDCWD<%s>, %s, %s%s) = %d<%s>" % (pid, cwd, quote(name), flags,
                                                           ", 0666" if "O_CREAT" in flags else "", fd, real)


def exited(pid):
    return "%d +++ exited with 0 +++" % pid


def pipe(pid, inode, read=3, write=4):
    return "%d pipe2([%d<pipe:[%d]>, %d<pipe:[%d]>], 0) = 0" % (pid, read, inode, write, inode)


def dup2(pid, source, note, target, before="/dev/pts/0"):
    return "%d dup2(%d<%s>, %d<%s>) = %d<%s>" % (pid, source, note, target, before, target, note)


LAUNCH = [execve(100, "./render.sh", ["./render.sh"]), opened(100, "./render.sh")]
# What strace 5.16 writes of a process that asks for an io_uring (measured with the options of ``wrap``): the call
# as it begins, and its end where the tracer answered it itself, or where the kernel gave one.
ASKED = "io_uring_setup(4, {flags=0, sq_thread_cpu=0, sq_thread_idle=0"
REFUSAL = "= -1 ENOSYS (Function not implemented) (INJECTED)"
GIVEN = ", sq_entries=4, cq_entries=8, features=IORING_FEAT_SINGLE_MMAP|IORING_FEAT_NODROP}) = %d<anon_inode:[io_uring]>"


def asked(pid, given=None):
    """A process asks for an io_uring: the tracer refuses it, or the kernel gives it the descriptor ``given``."""
    return "%d %s%s" % (pid, ASKED, "}) " + REFUSAL if given is None else GIVEN % given)


class Logs(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-trace-test-")
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)

    def write(self, *lines):
        flat = []

        def add(line):
            if isinstance(line, list):
                for one in line:
                    add(one)
            else:
                flat.append(line)
        add(list(lines))
        path = self.scratch / ("%d.strace" % len(list(self.scratch.iterdir())))
        path.write_text("\n".join(flat) + "\n", encoding="utf-8")
        return path

    def graph(self, *lines, root=ROOT, cwd=None):
        return product_trace.graph(self.write(*lines), root, cwd)

    def step(self, found, command):
        steps = [step for step in found["steps"] if any(argv[0] == command for argv in step["commands"])]
        self.assertEqual(len(steps), 1, [step["commands"] for step in found["steps"]])
        return steps[0]


class SampleLogTests(Logs):
    """The recorded trace of the sample project: eight steps, what each read and wrote."""

    def setUp(self):
        super().setUp()
        self.found = product_trace.graph(SAMPLE, ROOT)

    def test_the_render_is_eight_steps_in_the_order_they_were_started(self):
        steps = self.found["steps"]
        self.assertEqual([step["id"] for step in steps], list(range(8)))
        self.assertEqual([[argv[0] for argv in step["commands"]] for step in steps],
                         [["dirname"], ["mkdir"], ["cc"], ["cc"], ["./build/scene_a", "ffmpeg"],
                          ["./build/scene_b", "ffmpeg"], ["python3"], ["ffmpeg"]])
        self.assertEqual(steps[2]["commands"], [["cc", "-O2", "-o", "build/scene_a", "src/scene_a.c", "-lm"]])
        self.assertTrue(all(step["cwd"] == "." and step["replayable"] for step in steps))

    def test_each_step_reads_what_it_did_not_make_and_comes_after_the_steps_that_made_it(self):
        told = [(step["reads"], step["writes"], step["after"]) for step in self.found["steps"]]
        self.assertEqual(told, [
            ([], [], []),
            ([], [], []),
            (["src/common.h", "src/scene_a.c"], ["build/scene_a"], []),
            (["src/common.h", "src/scene_b.c"], ["build/scene_b"], []),
            (["build/scene_a"], ["out/a.mp4"], [2]),
            (["build/scene_b"], ["out/b.mp4"], [3]),
            (["tools/score.py"], ["out/score.wav"], []),
            (["out/a.mp4", "out/b.mp4", "out/list.txt", "out/score.wav"], ["out/film-64.mp4"], [4, 5, 6])])
        self.assertEqual(self.found["steps"][4]["started"], ["build/scene_a"])
        # Who read what, command by command: a scene is its built program and read no file of the tree; the
        # score's interpreter was given its script, listed the script's directory and wrote the sound.
        plain = {"programs": [], "script": None, "reads": [], "lists": [], "starts": []}
        self.assertEqual(self.found["steps"][4]["parts"],
                         [dict(plain, run=0, programs=["build/scene_a"], made=["out/a.mp4"]),
                          dict(plain, run=1, made=["out/a.mp4"])])
        self.assertEqual(self.found["steps"][6]["parts"],
                         [dict(plain, run=0, script="tools/score.py", reads=["tools/score.py"], lists=["tools"],
                               made=["out/score.wav"])])
        self.assertEqual(self.found["steps"][2]["parts"],
                         [dict(plain, run=0, reads=["src/common.h", "src/scene_a.c"], made=["build/scene_a"])])

    def test_a_pipe_joins_two_commands_into_one_step_the_writer_first(self):
        step = self.found["steps"][4]
        scene, encoder = step["runs"]
        self.assertEqual(step["channels"], [{"kind": "pipe"}])
        self.assertEqual((scene["stdout"], encoder["stdin"]), (0, 0))
        self.assertEqual((scene["stdin"], encoder["stdout"], scene["after"], encoder["after"]), (None, None, [], []))
        self.assertEqual(scene["program"], product_trace.ROOT + "/build/scene_a")
        self.assertEqual(scene["argv"], ["./build/scene_a", "64", "32", "0", "24"])

    def test_the_launcher_is_not_a_step_and_what_its_own_words_wrote_is_its_own(self):
        launcher = self.found["launcher"]
        self.assertEqual(launcher["commands"], [["./render.sh"]])
        self.assertEqual((launcher["reads"], launcher["writes"], launcher["started"]),
                         (["render.sh"], ["out/list.txt"], ["render.sh"]))
        self.assertEqual(self.found["made"]["out/list.txt"], {"step": None, "inputs": ["render.sh"]})

    def test_the_narrow_need_set_is_the_five_files_the_render_read_and_the_wide_one_has_a_listed_sibling(self):
        tracked = product_sample.USED + product_sample.UNUSED
        self.assertEqual(product_trace.need(self.found, tracked, listings=False), sorted(product_sample.USED))
        # Python listed the directory of the script it ran: the script's sibling is an entry of that listing.
        self.assertEqual(self.found["lists"], ["tools"])
        self.assertEqual(product_trace.need(self.found, tracked), sorted(product_sample.USED + ("tools/preview.py",)))
        self.assertEqual(self.found["read"], sorted(product_sample.USED))
        self.assertEqual(self.found["written"], ["build/scene_a", "build/scene_b", "out/a.mp4", "out/b.mp4",
                                                 "out/film-64.mp4", "out/list.txt", "out/score.wav"])

    def test_a_written_file_is_traced_back_to_its_sources_through_the_compilers_temporary_files(self):
        # cc1 wrote /tmp/cc*.s, as read it and wrote /tmp/cc*.o, the linker read that: none is in the tree.
        self.assertEqual(self.found["made"]["build/scene_a"], {"step": 2, "inputs": ["src/common.h", "src/scene_a.c"]})
        self.assertEqual(product_trace.sources(self.found, "out/a.mp4"), ["src/common.h", "src/scene_a.c"])
        self.assertEqual(product_trace.sources(self.found, "out/b.mp4"), ["src/common.h", "src/scene_b.c"])
        self.assertEqual(product_trace.sources(self.found, "out/film-64.mp4"), sorted(product_sample.USED))
        self.assertEqual(product_trace.sources(self.found, "src/scene_a.c"), [])

    def test_the_graph_holds_no_process_id_and_no_path_of_the_machine(self):
        text = json.dumps(self.found)
        self.assertNotIn(ROOT, text)
        self.assertEqual(self.found, product_trace.graph(SAMPLE, ROOT))
        moved = SAMPLE.read_text(encoding="utf-8").replace(ROOT, "/srv/other/tree")
        lines = []
        for line in moved.splitlines():  # every process id 7,000 higher: 1000 becomes 8000
            head, _, rest = line.partition(" ")
            if rest.startswith(("clone", "vfork", "<... vfork", "<... clone")):
                rest = re.sub(r"(= |_tid=\[)(\d{4})\b", lambda m: m.group(1) + str(int(m.group(2)) + 7000), rest)
            lines.append("%d %s" % (int(head) + 7000, rest))
        self.assertEqual(product_trace.graph(self.write(lines), "/srv/other/tree"), self.found)


class LineTests(Logs):
    def test_a_call_that_another_process_interrupted_is_read_as_one(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           '101 openat(AT_FDCWD</work/film>, "out.bin", O_WRONLY|O_CREAT|O_TRUNC, 0666 <unfinished ...>',
                           opened(100, "notes.txt"),
                           "101 <... openat resumed>)           = 3</work/film/out.bin>",
                           exited(101), exited(100))
        self.assertEqual(found["steps"][0]["writes"], ["out.bin"])
        self.assertEqual(found["launcher"]["reads"], ["notes.txt", "render.sh"])

    def test_arguments_with_quotes_escapes_and_bytes_are_read_back(self):
        found = self.graph(LAUNCH,
                           '100 vfork( <unfinished ...>',
                           r'101 execve("/usr/bin/tool", ["tool", "say \"hi\"", "a\\b", "two\nlines", "caf\303\251", '
                           r'"tab\there", "\1\x41"], ' + ENV + ') = 0',
                           '100 <... vfork resumed>)            = 101',
                           r'101 openat(AT_FDCWD</work/film>, "we<ir>d \"q\".txt", O_RDONLY) = 3</work/film/we\74ir\76d \"q\".txt>',
                           exited(101), exited(100))
        self.assertEqual(found["steps"][0]["commands"],
                         [["tool", 'say "hi"', "a\\b", "two\nlines", "caf\u00e9", "tab\there", "\x01A"]])
        self.assertEqual(found["steps"][0]["reads"], ['we<ir>d "q".txt'])

    def test_a_cut_argument_makes_the_step_one_that_cannot_be_replayed(self):
        found = self.graph(LAUNCH, '100 vfork( <unfinished ...>',
                           '101 execve("/usr/bin/tool", ["tool", "very long"...], ' + ENV + ') = 0',
                           '100 <... vfork resumed>)            = 101', exited(101), exited(100))
        self.assertFalse(found["steps"][0]["replayable"])
        self.assertIn("cut the arguments", found["steps"][0]["why"])

    def test_a_short_call_whose_result_is_padded_is_read(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           '101 chdir("sub")                    = 0',
                           '101 stat("lut.cube", %s) = 0' % FILE, exited(101), exited(100))
        self.assertEqual(found["probed"], ["sub/lut.cube"])

    def test_a_failed_call_is_nothing(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           '101 openat(AT_FDCWD</work/film>, "missing.txt", O_RDONLY) = -1 ENOENT (No such file or directory)',
                           '101 execve("./missing", ["missing"], %s) = -1 ENOENT (No such file or directory)' % ENV,
                           '101 stat("missing.cfg", 0x7f0000000000) = -1 ENOENT (No such file or directory)',
                           exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["reads"], step["probed"], step["started"], step["commands"]), ([], [], [], [["tool"]]))


class PathTests(Logs):
    def test_a_relative_path_is_read_against_the_directory_of_its_process(self):
        # An older strace does not note the working directory: chdir is followed.
        found = self.graph(LAUNCH, '100 chdir("scenes")                 = 0',
                           spawn(100, 101, "./tool", ["./tool"]),
                           '101 stat("a.cfg", %s) = 0' % FILE,
                           '101 chdir("../assets")              = 0',
                           '101 access("font.ttf", R_OK)        = 0',
                           '101 rename("draft.bin", "final.bin") = 0',
                           exited(101),
                           spawn(100, 102, "/usr/bin/other", ["other"]),
                           '102 lstat("b.cfg", %s) = 0' % FILE, exited(102), exited(100))
        first, second = found["steps"]
        self.assertEqual((first["cwd"], second["cwd"]), ("scenes", "scenes"))
        self.assertEqual(first["started"], ["scenes/tool"])
        self.assertEqual(first["probed"], ["assets/font.ttf", "scenes/a.cfg"])
        self.assertEqual(first["writes"], ["assets/final.bin"])
        self.assertEqual(second["probed"], ["scenes/b.cfg"])  # the launcher's directory, not the first command's

    def test_the_noted_directory_of_a_call_wins_and_a_descriptor_names_a_directory(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           '101 fchdir(5</work/film/deep/down>) = 0',
                           '101 unlink("old.tmp")               = 0',
                           '101 newfstatat(AT_FDCWD</work/film/deep>, "x.cfg", %s, 0) = 0' % FILE,
                           '101 unlink("gone.tmp")              = 0',
                           '101 openat(7</work/film/src>, "a.c", O_RDONLY) = 8</work/film/src/a.c>',
                           '101 newfstatat(7</work/film/src>, "b.c", %s, AT_SYMLINK_NOFOLLOW) = 0' % FILE,
                           exited(101), exited(100))
        self.assertEqual(found["removed"], ["deep/down/old.tmp", "deep/gone.tmp"])
        self.assertEqual(found["steps"][0]["reads"], ["src/a.c"])
        self.assertEqual(found["probed"], ["deep/x.cfg", "src/b.c"])

    def test_a_child_takes_its_parents_directory_and_a_thread_moves_its_process(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           '101 chdir("one")                    = 0',
                           fork(101, 102), thread(101, 103),
                           '103 chdir("/work/film/two")         = 0',
                           '101 stat("p.cfg", %s) = 0' % FILE,
                           '102 stat("c.cfg", %s) = 0' % FILE,
                           exited(103), exited(102), exited(101), exited(100))
        self.assertEqual(found["steps"][0]["probed"], ["one/c.cfg", "two/p.cfg"])

    def test_a_path_outside_the_tree_is_ignored(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc"]),
                           opened(101, "/usr/include/stdio.h", real="/usr/include/stdio.h"),
                           opened(101, "/work/filmography/x.c", real="/work/filmography/x.c"),
                           opened(101, "../elsewhere/y.c", real="/work/elsewhere/y.c"),
                           opened(101, "/var/log/render.log", WRITE, real="/var/log/render.log"),
                           '101 stat("/etc/hosts", %s) = 0' % FILE,
                           exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["reads"], step["writes"], step["probed"]), ([], [], []))
        self.assertEqual((found["read"], found["written"]), (["render.sh"], []))

    def test_a_file_named_through_a_symbolic_link_is_its_real_file_and_the_link_is_told(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           opened(101, "assets/font.ttf", real="/work/film/shared/assets/font.ttf"),
                           opened(101, "current.cfg", real="/work/film/configs/v2.cfg"),
                           opened(101, "vendor/zlib.h", real="/usr/include/zlib.h"),
                           exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual(step["reads"], ["configs/v2.cfg", "shared/assets/font.ttf"])
        self.assertEqual(step["links"], ["assets/font.ttf", "current.cfg", "vendor/zlib.h"])
        tracked = ["assets", "current.cfg", "vendor", "configs/v2.cfg", "configs/v1.cfg", "shared/assets/font.ttf",
                   "render.sh"]
        self.assertEqual(product_trace.need(found, tracked),
                         ["assets", "configs/v2.cfg", "current.cfg", "render.sh", "shared/assets/font.ttf", "vendor"])

    def test_a_directory_that_is_opened_is_listed_not_read(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           opened(101, "shots", "O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY"),
                           '101 stat("shots", {st_mode=S_IFDIR|0755, st_size=4096, ...}) = 0',
                           exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["lists"], step["reads"], step["probed"]), (["shots"], [], []))

    def test_the_launchers_directory_below_the_top_is_named(self):
        found = self.graph(execve(100, "./go.sh", ["./go.sh"]), '100 stat("in.cfg", %s) = 0' % FILE, exited(100),
                           cwd="tools")
        self.assertEqual((found["launcher"]["started"], found["probed"], found["launcher"]["cwd"]),
                         (["tools/go.sh"], ["tools/in.cfg"], "tools"))


class WriteTests(Logs):
    def test_a_file_a_step_writes_and_reads_is_its_product_and_another_steps_input(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/gen", ["gen"]), opened(101, "seed.cfg"),
                           opened(101, "table.bin", WRITE), opened(101, "table.bin"),
                           opened(101, "index.bin", WRITE, fd=4), exited(101),
                           spawn(100, 102, "/usr/bin/use", ["use"]), opened(102, "table.bin"), exited(102),
                           exited(100))
        made, user = found["steps"]
        self.assertEqual((made["reads"], made["writes"], made["after"]), (["seed.cfg"], ["index.bin", "table.bin"], []))
        # What it wrote next comes from what it read of the tree, not from its own file that it read back.
        self.assertEqual(found["made"]["index.bin"], {"step": 0, "inputs": ["seed.cfg"]})
        self.assertEqual((user["reads"], user["writes"], user["after"]), (["table.bin"], [], [0]))
        self.assertEqual(found["read"], ["render.sh", "seed.cfg"])  # table.bin as the tree had it was never read

    def test_a_file_read_as_it_was_and_then_written_is_both(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/sed", ["sed", "-i", "s/a/b/", "params.h"]),
                           opened(101, "params.h"), opened(101, "params.h", WRITE, fd=4), exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["reads"], step["writes"]), (["params.h"], ["params.h"]))
        self.assertEqual(found["made"]["params.h"], {"step": 0, "inputs": []})  # a file is not made from itself
        self.assertEqual(product_trace.need(found, ["params.h", "other.h"]), ["params.h"])

    def test_a_tracked_file_the_render_writes_before_any_read_is_not_needed(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/ffmpeg", ["ffmpeg"]),
                           opened(101, "out/film.mp4", WRITE), exited(101),
                           spawn(100, 102, "/usr/bin/ffprobe", ["ffprobe"]), opened(102, "out/film.mp4"),
                           exited(102), exited(100))
        self.assertEqual(product_trace.need(found, ["out/film.mp4", "render.sh"]), ["render.sh"])

    def test_a_file_opened_for_update_keeps_what_was_there(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/ar", ["ar"]),
                           opened(101, "lib/base.a", UPDATE), exited(101),
                           spawn(100, 102, "/usr/bin/ar", ["ar"]), opened(102, "lib/base.a", "O_WRONLY|O_APPEND"),
                           exited(102), exited(100))
        first, second = found["steps"]
        self.assertEqual((first["reads"], first["writes"]), (["lib/base.a"], ["lib/base.a"]))
        self.assertEqual((second["reads"], second["writes"], second["after"]), (["lib/base.a"], ["lib/base.a"], [0]))
        self.assertEqual(found["read"], ["lib/base.a", "render.sh"])

    def test_a_file_written_under_one_name_and_renamed_was_written_under_the_last(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/enc", ["enc"]), opened(101, "shot.cfg"),
                           opened(101, "out/a.mp4.partial", WRITE, fd=4),
                           '101 renameat2(AT_FDCWD</work/film>, "out/a.mp4.partial", AT_FDCWD</work/film>, "out/a.mp4", '
                           'RENAME_NOREPLACE) = -1 EINVAL (Invalid argument)',
                           '101 renameat(AT_FDCWD</work/film>, "out/a.mp4.partial", AT_FDCWD</work/film>, "out/a.mp4") = 0',
                           exited(101),
                           spawn(100, 102, "/usr/bin/mv", ["mv", "out/a.mp4", "out/final.mp4"]),
                           '102 rename("out/a.mp4", "out/final.mp4") = 0', exited(102), exited(100))
        first, second = found["steps"]
        self.assertEqual(first["writes"], [])  # the name it wrote was moved away by the second step
        self.assertEqual((second["reads"], second["writes"], second["after"]), (["out/a.mp4"], ["out/final.mp4"], [0]))
        self.assertEqual((found["written"], found["removed"]), (["out/final.mp4"], ["out/a.mp4", "out/a.mp4.partial"]))
        self.assertEqual(found["made"]["out/a.mp4"], {"step": 0, "inputs": ["shot.cfg"]})
        self.assertEqual(product_trace.sources(found, "out/final.mp4"), ["shot.cfg"])
        # Each file that came to its name by a rename, and the name it had: also of one that was renamed on, whose
        # entry (above) does not name it. A file the tree had, under a new name, is the renamer's copy and is not here.
        self.assertEqual(found["renamed"], {"out/a.mp4": "out/a.mp4.partial", "out/final.mp4": "out/a.mp4"})
        self.assertEqual(self.graph(LAUNCH, spawn(100, 101, "/usr/bin/mv", ["mv", "x", "y"]), '101 rename("x", "y") = 0',
                                    exited(101), exited(100))["renamed"], {})

    def test_a_file_that_was_removed_is_not_among_the_written(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/gen", ["gen"]),
                           opened(101, "out/tmp.raw", WRITE), opened(101, "out/keep.raw", WRITE, fd=4),
                           '101 unlinkat(AT_FDCWD</work/film>, "out/tmp.raw", 0) = 0',
                           '101 unlinkat(AT_FDCWD</work/film>, "out/emptydir", AT_REMOVEDIR) = 0',
                           exited(101), exited(100))
        self.assertEqual((found["steps"][0]["writes"], found["written"], found["removed"]),
                         (["out/keep.raw"], ["out/keep.raw"], ["out/tmp.raw"]))

    def test_a_temporary_file_outside_the_tree_carries_what_it_was_made_from(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc", "a.c"]),
                           fork(101, 102), execve(102, "/usr/lib/cc1", ["cc1", "a.c"]),
                           opened(102, "a.c"), opened(102, "/tmp/cc1.s", WRITE, real="/tmp/cc1.s"), exited(102),
                           fork(101, 103), execve(103, "/usr/bin/as", ["as"]),
                           opened(103, "/tmp/cc1.s", real="/tmp/cc1.s"), opened(103, "a.o", WRITE, fd=4), exited(103),
                           fork(101, 104), execve(104, "/usr/bin/other", ["other"]),
                           opened(104, "b.c"), opened(104, "/tmp/other.s", WRITE, real="/tmp/other.s"), exited(104),
                           exited(101), spawn(100, 105, "/usr/bin/true", ["true"]), exited(105), exited(100))
        self.assertEqual(found["made"], {"a.o": {"step": 0, "inputs": ["a.c"]}})
        self.assertEqual(found["steps"][0]["reads"], ["a.c", "b.c"])
        self.assertTrue(found["steps"][0]["replayable"])

    def test_a_step_that_reads_another_steps_file_outside_the_tree_cannot_be_replayed(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/gen", ["gen"]),
                           opened(101, "/tmp/state.bin", WRITE, real="/tmp/state.bin"), exited(101),
                           spawn(100, 102, "/usr/bin/use", ["use"]),
                           opened(102, "/tmp/state.bin", real="/tmp/state.bin"), exited(102), exited(100))
        first, second = found["steps"]
        self.assertTrue(first["replayable"])
        self.assertEqual((second["replayable"], second["after"]), (False, [0]))
        self.assertIn("outside the tree", second["why"])


class ProcessTests(Logs):
    def test_a_thread_and_a_child_that_starts_no_program_are_their_process(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/render", ["render"]),
                           thread(101, 102), opened(102, "scene.cfg"), opened(102, "out/t.raw", WRITE, fd=4),
                           fork(101, 103), opened(103, "out/c.raw", WRITE), fork(103, 104), opened(104, "deep.cfg"),
                           exited(104), exited(103), exited(102), exited(101), exited(100))
        self.assertEqual(len(found["steps"]), 1)
        step = found["steps"][0]
        self.assertEqual((step["reads"], step["writes"]), (["deep.cfg", "scene.cfg"], ["out/c.raw", "out/t.raw"]))
        self.assertEqual(found["processes"], 2)

    def test_the_commands_of_a_subshell_that_ends_by_starting_one_are_the_launchers_commands(self):
        # ( a > x && mv x y ): the subshell starts a, then becomes mv; a is not a part of mv.
        found = self.graph(LAUNCH, fork(100, 101), fork(101, 102),
                           execve(102, "/usr/bin/a", ["a"]), opened(102, "x", WRITE), exited(102),
                           execve(101, "/usr/bin/mv", ["mv", "x", "y"]), '101 rename("x", "y")                = 0',
                           exited(101), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["a"]], [["mv", "x", "y"]]])
        self.assertEqual(found["steps"][1]["after"], [0])

    def test_a_process_that_outlives_the_launcher_is_still_followed(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/late", ["late"]), exited(100),
                           opened(101, "late.cfg"), opened(101, "out/late.bin", WRITE, fd=4), exited(101))
        self.assertEqual((found["steps"][0]["reads"], found["steps"][0]["writes"]), (["late.cfg"], ["out/late.bin"]))

    def test_a_process_id_that_comes_again_is_a_new_process(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/one", ["one"]), opened(101, "one.cfg"), exited(101),
                           spawn(100, 101, "/usr/bin/two", ["two"]), opened(101, "two.cfg"), exited(101), exited(100))
        self.assertEqual([(step["commands"], step["reads"]) for step in found["steps"]],
                         [([["one"]], ["one.cfg"]), ([["two"]], ["two.cfg"])])

    def test_a_launcher_that_starts_one_command_that_starts_the_others_hands_the_role_on(self):
        found = self.graph(execve(100, "/usr/bin/timeout", ["timeout", "60", "./render.sh"]),
                           fork(100, 101), execve(101, "./render.sh", ["./render.sh"]), opened(101, "./render.sh"),
                           spawn(101, 102, "/usr/bin/cc", ["cc"]), opened(102, "a.c"), exited(102),
                           spawn(101, 103, "/usr/bin/ld", ["ld"]), opened(103, "b.o"), exited(103),
                           exited(101), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["cc"]], [["ld"]]])
        self.assertEqual(found["launcher"]["commands"], [["timeout", "60", "./render.sh"], ["./render.sh"]])
        self.assertEqual(found["launcher"]["reads"], ["render.sh"])

    def test_a_command_is_told_with_the_status_it_ended_with(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/grep", ["grep"]), "101 +++ exited with 1 +++",
                           spawn(100, 102, "/usr/bin/true", ["true"]), exited(102),
                           spawn(100, 103, "/usr/bin/sleep", ["sleep"]), "103 +++ killed by SIGKILL +++",
                           spawn(100, 104, "/usr/bin/late", ["late"]), exited(100))
        self.assertEqual([step["runs"][0]["exit"] for step in found["steps"]], [1, 0, None, None])

    def test_a_launcher_with_one_command_that_starts_nothing_keeps_it_as_its_step(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/ffmpeg", ["ffmpeg"]),
                           opened(101, "out/film.mp4", WRITE), exited(101), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["ffmpeg"]]])

    def test_the_role_is_not_handed_to_a_command_whose_parts_cannot_run_on_their_own(self):
        # The launcher's one command is a compiler: its parts pass a file outside the tree to each other.
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc", "a.c"]),
                           fork(101, 102), execve(102, "/usr/lib/cc1", ["cc1", "a.c"]),
                           opened(102, "a.c"), opened(102, "/tmp/cc1.s", WRITE, real="/tmp/cc1.s"), exited(102),
                           fork(101, 103), execve(103, "/usr/bin/as", ["as"]),
                           opened(103, "/tmp/cc1.s", real="/tmp/cc1.s"), opened(103, "a.o", WRITE, fd=4), exited(103),
                           exited(101), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["cc", "a.c"]]])
        self.assertEqual((found["steps"][0]["replayable"], found["launcher"]["commands"]), (True, [["./render.sh"]]))

    def test_a_command_is_named_by_the_first_program_its_process_started(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/env", ["env", "X=1", "./tool"]),
                           execve(101, "./tool", ["./tool"], '["HOME=/home/user", "PATH=/usr/bin:/bin", "X=1"]'),
                           exited(101), exited(100))
        self.assertEqual(found["steps"][0]["commands"], [["env", "X=1", "./tool"]])
        self.assertEqual(found["steps"][0]["started"], ["tool"])

    def test_a_program_started_by_a_thread_goes_on_as_its_process(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/java", ["java"]), thread(101, 102),
                           '102 execve("./tool", ["./tool"], %s <unfinished ...>' % ENV,
                           "101 +++ superseded by execve in pid 102 +++",
                           "101 <... execve resumed>)           = 0",
                           opened(101, "tool.cfg"), exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["commands"], step["started"], step["reads"]), ([["java"]], ["tool"], ["tool", "tool.cfg"]))


class ChannelTests(Logs):
    def pipeline(self):
        # ( a ; b ) | c : the subshell 101 holds the pipe's writing end, a and b take it over one after the other.
        return [LAUNCH, pipe(100, 77), fork(100, 101), dup2(101, 4, "pipe:[77]", 1),
                fork(100, 104), dup2(104, 3, "pipe:[77]", 0), execve(104, "/usr/bin/c", ["c"]),
                fork(101, 102), execve(102, "/usr/bin/a", ["a"]), exited(102),
                fork(101, 103), execve(103, "/usr/bin/b", ["b"]), exited(103), exited(101),
                opened(104, "out/joined.bin", WRITE, fd=5), exited(104), exited(100)]

    def test_commands_that_share_a_pipe_are_one_step_and_two_writers_keep_their_order(self):
        found = self.graph(self.pipeline())
        self.assertEqual([step["commands"] for step in found["steps"]], [[["a"], ["b"], ["c"]]])
        first, second, reader = found["steps"][0]["runs"]
        self.assertEqual((first["stdout"], second["stdout"], reader["stdin"]), (0, 0, 0))
        self.assertEqual((first["after"], second["after"], reader["after"]), ([], [0], []))
        self.assertTrue(found["steps"][0]["replayable"])

    def test_a_writer_that_ended_before_its_reader_began_still_runs_with_it(self):
        # a | c where a is so short that it has ended when the shell starts c: c reads a's pipe, it does not wait.
        found = self.graph(LAUNCH, pipe(100, 77), fork(100, 101), dup2(101, 4, "pipe:[77]", 1),
                           execve(101, "/usr/bin/a", ["a"]), exited(101),
                           fork(100, 102), dup2(102, 3, "pipe:[77]", 0), execve(102, "/usr/bin/c", ["c"]),
                           spawn(102, 103, "/usr/bin/helper", ["helper"]), exited(103), exited(102), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["a"], ["c"]]])
        self.assertEqual([run["after"] for run in found["steps"][0]["runs"]], [[], []])

    def test_a_pipe_the_launcher_itself_wrote_into_cannot_be_replayed(self):
        # printf x | c : the writer is a child of the shell that starts no program.
        found = self.graph(LAUNCH, pipe(100, 77), fork(100, 101), dup2(101, 4, "pipe:[77]", 1),
                           fork(100, 102), dup2(102, 3, "pipe:[77]", 0), execve(102, "/usr/bin/c", ["c"]),
                           exited(101), exited(102), exited(100))
        step = found["steps"][0]
        self.assertFalse(step["replayable"])
        self.assertIn("the launcher itself wrote into a pipe", step["why"])

    def test_a_pipe_that_only_the_launcher_feeds_from_a_descriptor_of_its_own_cannot_be_replayed(self):
        found = self.graph(LAUNCH, pipe(100, 77), fork(100, 102), dup2(102, 3, "pipe:[77]", 0),
                           execve(102, "/usr/bin/c", ["c"]), exited(102), exited(100))
        self.assertFalse(found["steps"][0]["replayable"])

    def test_the_output_a_launcher_captures_is_no_channel(self):
        # x=$(dirname y)
        found = self.graph(LAUNCH, pipe(100, 77), fork(100, 101), dup2(101, 4, "pipe:[77]", 1),
                           execve(101, "/usr/bin/dirname", ["dirname", "y"]), exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["runs"][0]["stdout"], step["channels"], step["replayable"]), (None, [], True))

    def test_a_file_the_shell_opened_for_a_command_is_the_commands(self):
        # cmd > out/a.raw 2>&1, the way a shell does it that opens in the parent and restores afterwards.
        found = self.graph(LAUNCH, opened(100, "out/a.raw", WRITE), dup2(100, 3, "/work/film/out/a.raw", 1),
                           dup2(100, 1, "/work/film/out/a.raw", 2),
                           spawn(100, 101, "/usr/bin/cmd", ["cmd"]),
                           dup2(100, 11, "/job/logs/render.out", 1, before="/work/film/out/a.raw"),
                           dup2(100, 12, "/job/logs/render.out", 2, before="/work/film/out/a.raw"), exited(101),
                           spawn(100, 102, "/usr/bin/next", ["next"]), exited(102), exited(100))
        step, later = found["steps"]
        self.assertEqual(step["writes"], ["out/a.raw"])
        self.assertEqual(step["channels"], [{"kind": "file", "path": "out/a.raw", "mode": "truncate"}])
        self.assertEqual((step["runs"][0]["stdout"], step["runs"][0]["stderr"]), (0, 0))
        self.assertEqual(found["launcher"]["writes"], [])
        self.assertEqual(found["made"]["out/a.raw"]["step"], 0)
        # The shell's own stream is back: the file its caller gave it is no channel of a step.
        self.assertEqual((later["writes"], later["runs"][0]["stdout"], later["channels"]), ([], None, []))

    def test_a_file_the_command_opened_for_itself_before_it_started_is_the_commands_too(self):
        found = self.graph(LAUNCH, fork(100, 101), opened(101, "log.txt", "O_WRONLY|O_CREAT|O_APPEND"),
                           dup2(101, 3, "/work/film/log.txt", 1), execve(101, "/usr/bin/cmd", ["cmd"]),
                           exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual(step["channels"], [{"kind": "file", "path": "log.txt", "mode": "append"}])
        self.assertEqual((step["writes"], step["reads"], found["launcher"]["writes"]), (["log.txt"], ["log.txt"], []))

    def test_a_file_on_standard_input_is_read_by_the_command_not_by_the_shell(self):
        found = self.graph(LAUNCH, opened(100, "shots.txt"), dup2(100, 3, "/work/film/shots.txt", 0),
                           spawn(100, 101, "/usr/bin/cmd", ["cmd"]), exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["reads"], found["launcher"]["reads"]), (["shots.txt"], ["render.sh"]))
        self.assertEqual(step["channels"], [{"kind": "file", "path": "shots.txt", "mode": "read"}])
        self.assertEqual((step["runs"][0]["stdin"], step["replayable"]), (0, True))

    def test_two_commands_writing_one_handed_file_are_one_step_only_where_it_is_read_later(self):
        # { a; b; } > all.raw
        group = [LAUNCH, opened(100, "all.raw", WRITE), dup2(100, 3, "/work/film/all.raw", 1),
                 spawn(100, 101, "/usr/bin/a", ["a"]), exited(101),
                 spawn(100, 102, "/usr/bin/b", ["b"]), exited(102),
                 dup2(100, 11, "/dev/pts/0", 1, before="/work/film/all.raw")]
        apart = self.graph(group, exited(100))
        self.assertEqual([step["commands"] for step in apart["steps"]], [[["a"]], [["b"]]])
        self.assertEqual([step["channels"] for step in apart["steps"]],
                         [[{"kind": "file", "path": "all.raw", "mode": "append"}]] * 2)
        joined = self.graph(group, spawn(100, 103, "/usr/bin/enc", ["enc"]), opened(103, "all.raw"), exited(103),
                            exited(100))
        self.assertEqual([step["commands"] for step in joined["steps"]], [[["a"], ["b"]], [["enc"]]])
        first = joined["steps"][0]
        self.assertEqual(first["channels"], [{"kind": "file", "path": "all.raw", "mode": "truncate"}])
        self.assertEqual([run["after"] for run in first["runs"]], [[], [0]])
        self.assertEqual(joined["steps"][1]["after"], [0])

    def test_what_a_step_was_given_beyond_the_launchers_environment_is_told_with_the_trees_top_named(self):
        home = '"HOME=/home/user", "PATH=/usr/bin:/bin", "SHLVL=1"'
        found = self.graph(execve(100, "./render.sh", ["./render.sh"], "[%s]" % home),
                           spawn(100, 101, "/work/film/build/scene", ["scene", "--assets=/work/film/assets", "/work/filmx"],
                                 '["PATH=/work/film/build:/usr/bin:/bin", "THREADS=4", "SHLVL=2", "_=/usr/bin/x"]'),
                           exited(101), exited(100))
        run = found["steps"][0]["runs"][0]
        self.assertEqual(run["env"], {"set": {"PATH": "@ROOT@/build:/usr/bin:/bin", "THREADS": "4"}, "unset": ["HOME"]})
        self.assertEqual(run["argv"], ["scene", "--assets=@ROOT@/assets", "/work/filmx"])
        self.assertEqual(run["program"], "@ROOT@/build/scene")
        self.assertTrue(found["environment"])

    def test_a_log_without_environments_gives_no_differences(self):
        found = self.graph('100 execve("./render.sh", ["./render.sh"], 0x7f0000000000 /* 47 vars */) = 0',
                           "100 vfork( <unfinished ...>",
                           '101 execve("/usr/bin/cc", ["cc"], 0x7f0000000000 /* 48 vars */ <unfinished ...>',
                           "100 <... vfork resumed>)            = 101", "101 <... execve resumed>)           = 0",
                           exited(101), exited(100))
        self.assertEqual(found["steps"][0]["runs"][0]["env"], {"set": {}, "unset": []})
        self.assertFalse(found["environment"])

    def test_a_step_that_ran_outside_the_tree_cannot_be_replayed(self):
        found = self.graph(LAUNCH, '100 chdir("/tmp/build")             = 0',
                           spawn(100, 101, "/usr/bin/make", ["make"]), exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual((step["cwd"], step["replayable"]), (None, False))
        self.assertIn("outside the tree", step["why"])


class ReviewTests(Logs):
    """What a second reader found in the first version (review trace1), a rule a test."""

    def test_a_name_that_reads_like_a_failed_call_is_a_name(self):
        odd = "n/x = -1 ENOENT (No such file or directory)"
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]), opened(101, "n/x = -1 ENOENT"),
                           opened(101, odd, fd=4), '101 stat(%s, %s) = 0' % (quote("n/y = -1 EIO (Input/output error)"), FILE),
                           '101 openat(AT_FDCWD</work/film>, "really.missing", O_RDONLY) = -1 ENOENT (No such file or directory)',
                           '101 stat("unknown.result", 0x7f0000000000) = ?', exited(101), exited(100))
        self.assertEqual(found["steps"][0]["reads"], ["n/x = -1 ENOENT", odd])
        self.assertEqual(found["probed"], ["n/y = -1 EIO (Input/output error)"])

    def test_a_removed_files_note_loses_its_ending_and_a_name_that_ends_so_keeps_it(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           opened(101, "tmp.bin", real="/work/film/tmp.bin (deleted)"),
                           opened(101, "gone (deleted)", fd=4), exited(101), exited(100))
        self.assertEqual(found["steps"][0]["reads"], ["gone (deleted)", "tmp.bin"])

    def test_a_log_that_was_cut_off_is_an_error(self):
        with self.assertRaisesRegex(product_trace.TraceError, "ends before the traced command does"):
            self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]), exited(101))
        cut = self.scratch / "cut.strace"
        cut.write_text("\n".join(LAUNCH + [exited(100)[:-3]]), encoding="utf-8")
        with self.assertRaisesRegex(product_trace.TraceError, "last line is not whole"):
            product_trace.graph(cut, ROOT)

    def test_a_process_whose_birth_the_log_does_not_show_is_no_step_and_what_it_read_is_the_launchers(self):
        # Another process-id namespace: the births are told with numbers the log's lines do not have.
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/unshare", ["unshare", "-pf", "sh"]), fork(101, 2),
                           execve(300, "/usr/bin/cat", ["cat", "x.txt"]),
                           '300 stat("rel.cfg", %s) = 0' % FILE,  # where it stands is not known yet: no file is named
                           opened(300, "x.txt"), '300 stat("now.cfg", %s) = 0' % FILE, fork(300, 3), fork(300, 302),
                           execve(302, "/usr/bin/sort", ["sort"]), opened(302, "x.txt"), opened(302, "s.txt", WRITE, fd=4),
                           exited(302),
                           execve(301, "/usr/bin/tee", ["tee"]), opened(301, "o.txt", WRITE), exited(301), exited(300),
                           exited(101), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["unshare", "-pf", "sh"]]])
        self.assertEqual((found["launcher"]["reads"], found["launcher"]["writes"]),
                         (["render.sh", "x.txt"], ["o.txt", "s.txt"]))  # also what an unborn process started
        self.assertEqual((found["orphans"], found["unseen"], found["probed"]), (2, ["orphans"], ["now.cfg"]))
        self.assertEqual(found["launcher"]["probed"], ["now.cfg"])
        plain = self.graph(LAUNCH, exited(100))
        self.assertEqual((plain["orphans"], plain["unseen"]), (0, []))

    def test_a_directory_the_render_used_is_kept_by_a_file_of_it(self):
        found = self.graph(LAUNCH, '100 chdir("build")                  = 0', '100 chdir("..")                     = 0',
                           '100 stat("cfgdir", {st_mode=S_IFDIR|0755, st_size=4096, ...}) = 0',
                           opened(100, "out/film.txt", WRITE), opened(100, "shots", "O_RDONLY|O_DIRECTORY", fd=4),
                           '100 mkdirat(AT_FDCWD</work/film>, "made", 0777) = 0', opened(100, "made/x.bin", WRITE),
                           '100 mkdir("made/deep", 0777)          = 0', '100 chdir("made/deep")              = 0',
                           opened(100, "used/a.cfg", cwd="/work/film"), '100 chdir("/work/film/used")        = 0',
                           exited(100))
        self.assertEqual(found["dirs"], ["build", "cfgdir", "out", "shots", "used"])  # not the ones it made itself
        tracked = ["render.sh", "build/.gitignore", "build/z.txt", "cfgdir/unused.txt", "cfgdir/deep/a.txt",
                   "out/.gitkeep", "out/film.txt", "shots/b/s.txt", "shots/a.txt", "used/a.cfg", "used/b.cfg",
                   "made/x.bin", "elsewhere/y.txt"]
        self.assertEqual(product_trace.need(found, tracked, listings=False),
                         ["build/.gitignore", "cfgdir/unused.txt", "out/.gitkeep", "render.sh", "shots/a.txt", "used/a.cfg"])
        # A file the render writes keeps no directory: a committed product stays out.
        self.assertEqual(product_trace.need(found, ["render.sh", "out/film.txt"], listings=False), ["render.sh"])

    def test_a_renamed_directory_takes_what_lies_below_it_along(self):
        found = self.graph(LAUNCH, '100 mkdir("o.tmp", 0777)            = 0',
                           spawn(100, 101, "/usr/bin/gen", ["gen"]), opened(101, "o.tmp/f", WRITE), exited(101),
                           spawn(100, 102, "/usr/bin/mv", ["mv", "o.tmp", "o"]), '102 rename("o.tmp", "o")            = 0',
                           exited(102),
                           spawn(100, 103, "/usr/bin/cat", ["cat", "o/f"]), opened(103, "o/f"),
                           opened(103, "final2.txt", WRITE, fd=4), exited(103),
                           spawn(100, 104, "/usr/bin/cat", ["cat", "src/s.c"]), opened(104, "src/s.c"), exited(104),
                           spawn(100, 105, "/usr/bin/mv", ["mv", "src", "src2"]), '105 rename("src", "src2")          = 0',
                           exited(105),
                           spawn(100, 106, "/usr/bin/cat", ["cat", "src2/t.c"]), opened(106, "src2/t.c"),
                           opened(106, "src2/new.o", WRITE, fd=4), exited(106), exited(100))
        self.assertEqual(found["read"], ["render.sh", "src/s.c", "src/t.c"])  # under the names the repository has
        self.assertEqual(found["written"], ["final2.txt", "o/f", "src2/new.o"])
        self.assertEqual((found["steps"][0]["writes"], found["steps"][2]["reads"], found["steps"][2]["after"]),
                         (["o/f"], ["o/f"], [0]))
        self.assertEqual(found["made"]["o/f"], {"step": 0, "inputs": []})
        self.assertEqual(product_trace.need(found, ["render.sh", "src/s.c", "src/t.c", "src/u.c"], listings=False),
                         ["render.sh", "src/s.c", "src/t.c"])

    def test_a_renamed_file_comes_from_its_old_name_not_from_all_its_renamer_read(self):
        # A build driver lets each compiler write <program>.new and then gives every program its name itself.
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/python3", ["python3", "build.py"]), opened(101, "build.py"),
                           fork(101, 102), execve(102, "/usr/bin/cc", ["cc", "a/main.c"]), opened(102, "a/main.c"),
                           opened(102, "a/render.new", WRITE, fd=4), exited(102),
                           '101 rename("a/render.new", "a/render") = 0',
                           fork(101, 103), execve(103, "/usr/bin/cc", ["cc", "b/main.c"]), opened(103, "b/main.c"),
                           opened(103, "/tmp/b.partial", WRITE, fd=4, real="/tmp/b.partial"), exited(103),
                           '101 rename("/tmp/b.partial", "/work/film/b/render") = 0', opened(101, "stamp.txt", WRITE),
                           exited(101), spawn(100, 104, "/usr/bin/true", ["true"]), exited(104), exited(100))
        self.assertEqual(found["made"]["a/render"], {"step": 0, "inputs": ["a/render.new"]})
        self.assertEqual(found["made"]["a/render.new"], {"step": 0, "inputs": ["a/main.c"]})
        self.assertEqual(product_trace.sources(found, "a/render"), ["a/main.c"])   # not b/main.c, not build.py
        self.assertEqual(product_trace.sources(found, "b/render"), ["b/main.c"])   # through a file outside the tree
        self.assertEqual(product_trace.sources(found, "stamp.txt"), ["build.py"])  # what the driver itself wrote
        self.assertEqual(found["steps"][0]["writes"], ["a/render", "b/render", "stamp.txt"])

    def test_a_program_started_through_the_dynamic_loader_is_started(self):
        found = self.graph(LAUNCH, '100 chdir("scene")                  = 0', spawn(
            100, 101, "/opt/runtime/ld-linux-x86-64.so.2",
            ["/opt/runtime/ld-linux-x86-64.so.2", "--library-path", "render-libs", "--inhibit-cache", "./render", "12.5"]),
            exited(101), spawn(100, 102, "/lib/ld-musl-x86_64.so.1", ["ld-musl-x86_64.so.1", "--", "tool"]), exited(102),
            spawn(100, 103, "/usr/bin/ld", ["ld", "x.o"]), exited(103), exited(100))
        # The loader with a program; another loader with "--" before its program; the linker, which is no loader.
        self.assertEqual([step["started"] for step in found["steps"]], [["scene/render"], ["scene/tool"], []])
        self.assertEqual(found["steps"][0]["reads"], ["scene/render"])

    def test_a_step_says_who_read_what_a_command_a_started_program_and_a_helper_with_the_part_above_it(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/python3", ["python3", "blocks.py"]), opened(101, "blocks.py"),
                           opened(101, "cut.json"), fork(101, 102), execve(102, "./bin/a", ["./bin/a"]),
                           opened(102, "a/table.cfg"), '102 stat("a/lut.cube", %s) = 0' % FILE,
                           fork(102, 103), execve(103, "/usr/bin/cat", ["cat"]), opened(103, "a/helper.txt"),
                           opened(103, "a", "O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY", fd=4), exited(103),
                           exited(102), fork(101, 105), execve(105, "/usr/bin/env", ["env", "sort"]),
                           execve(105, "/usr/bin/sort", ["sort"]), opened(105, "names.txt"),
                           exited(105), exited(101), spawn(100, 104, "/usr/bin/true", ["true"]), exited(104), exited(100))
        step = found["steps"][0]
        self.assertEqual(step["reads"], ["a/helper.txt", "a/table.cfg", "bin/a", "blocks.py", "cut.json", "names.txt"])
        # The command is an interpreter with its script and starts the program; the program's own process and
        # the helper it started are the program's part, the helper the script started is the script's.
        self.assertEqual(step["parts"], [
            {"run": 0, "programs": [], "script": "blocks.py", "reads": ["blocks.py", "cut.json", "names.txt"],
             "lists": [], "starts": ["bin/a"], "made": []},
            {"run": 0, "programs": ["bin/a"], "script": None,
             "reads": ["a/helper.txt", "a/lut.cube", "a/table.cfg", "bin/a"], "lists": ["a"], "starts": [], "made": []}])
        self.assertNotIn("ran", step)
        # The programs whose processes read each file as it was, by their file names (a check is no reading).
        self.assertEqual(found["readers"], {"a/helper.txt": ["cat"], "a/table.cfg": ["a"], "bin/a": ["a"],
                                            "blocks.py": ["python3"], "cut.json": ["python3"], "names.txt": ["env", "sort"],
                                            "render.sh": ["render.sh"]})

    def test_a_script_is_the_first_file_of_the_tree_an_interpreter_was_given_and_itself_read(self):
        mix = [opened(0, "tools/mix.py"), opened(0, "notes.txt")]

        def reads(pid, lines=mix):
            return [line.replace("0 ", "%d " % pid, 1) for line in lines] + [exited(pid)]
        found = self.graph(
            LAUNCH,
            # options and their values are passed over: the script is the first word that is a file it read
            spawn(100, 101, "/usr/bin/python3.11", ["python3", "-u", "-W", "ignore", "tools/mix.py", "notes.txt"]), reads(101),
            # a module's name is no file; the words after -c are code and its arguments
            spawn(100, 102, "/usr/bin/python3.11", ["python3", "-m", "tools.mix", "notes.txt"]), reads(102),
            spawn(100, 103, "/usr/bin/dash", ["sh", "-c", ". tools/mix.py", "notes.txt"]), reads(103),
            # a program that is no interpreter was started for no script, whatever it reads
            spawn(100, 104, "/usr/bin/cat", ["cat", "notes.txt", "tools/mix.py"]), reads(104),
            # an interpreter that did not read the file it was given (it only passed the name on)
            spawn(100, 105, "/usr/bin/node", ["node", "tools/mix.py"]), reads(105, [opened(0, "notes.txt")]),
            # an interpreter by the name it was called with; one that another program became
            spawn(100, 106, "/usr/bin/busybox", ["sh", "tools/mix.py"]), reads(106),
            spawn(100, 107, "/usr/bin/env", ["env", "python3", "tools/mix.py"]),
            execve(107, "/usr/bin/python3", ["python3", "tools/mix.py"]), reads(107),
            # the words the trace cut are not read
            fork(100, 108), '108 execve("/usr/bin/python3", ["python3", "tools/mix.py"...], %s) = 0' % ENV, reads(108),
            # an interpreter by its file, whatever it was called; code after several short options in one word
            spawn(100, 110, "/usr/bin/python3.11", ["film-tool", "tools/mix.py"]), reads(110),
            spawn(100, 111, "/usr/bin/perl", ["perl", "-ne", "print", "notes.txt"]), reads(111, [opened(0, "notes.txt")]),
            # a name below the directory the command ran in
            '100 chdir("tools")                  = 0',
            spawn(100, 109, "/usr/bin/bash", ["bash", "-x", "mix.py"]),
            reads(109, [opened(0, "mix.py", cwd=ROOT + "/tools")]), exited(100))
        self.assertEqual([[part["script"] for part in step["parts"]] for step in found["steps"]],
                         [["tools/mix.py"], [None], [None], [None], [None], ["tools/mix.py"], ["tools/mix.py"], [None],
                          ["tools/mix.py"], [None], ["tools/mix.py"]])
        self.assertEqual([step["commands"][0][:2] for step in found["steps"]][5:7], [["sh", "tools/mix.py"], ["env", "python3"]])

    def test_an_interpreter_below_a_command_is_a_part_of_its_own_and_every_part_above_starts_what_is_below(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/dash", ["sh", "-c", "python3 tools/mix.py > out/x"]),
                           fork(101, 102), execve(102, "/usr/bin/python3", ["python3", "tools/mix.py"]),
                           opened(102, "tools/mix.py"), opened(102, "out/x", WRITE),
                           fork(102, 103), execve(103, "./tools/gen.sh", ["./tools/gen.sh"]), opened(103, "tools/gen.sh"),
                           opened(103, "tables.in"), exited(103), exited(102), exited(101),
                           spawn(100, 104, "/usr/bin/true", ["true"]), exited(104), exited(100))
        self.assertEqual(found["steps"][0]["parts"], [
            {"run": 0, "programs": [], "script": None, "reads": [], "lists": [], "starts": ["tools/gen.sh", "tools/mix.py"],
             "made": []},
            {"run": 0, "programs": [], "script": "tools/mix.py", "reads": ["tools/mix.py"], "lists": [],
             "starts": ["tools/gen.sh"], "made": ["out/x"]},
            {"run": 0, "programs": ["tools/gen.sh"], "script": None, "reads": ["tables.in", "tools/gen.sh"], "lists": [],
             "starts": [], "made": []}])

    def test_a_script_that_was_named_through_a_link_of_the_tree_is_the_file_the_link_leads_to(self):
        tree = self.scratch / "tree"
        (tree / "tools").mkdir(parents=True)
        (tree / "tools" / "mix.py").write_text("print(1)\n", encoding="utf-8")
        (tree / "t").symlink_to("tools")
        root = str(tree.resolve())
        found = self.graph(execve(100, "./render.sh", ["./render.sh"]), spawn(100, 101, "/usr/bin/python3", ["python3", "t/mix.py"]),
                           opened(101, "t/mix.py", cwd=root, real=root + "/tools/mix.py"), exited(101),
                           spawn(100, 104, "/usr/bin/true", ["true"]), exited(104), exited(100), root=root)
        self.assertEqual([part["script"] for part in found["steps"][0]["parts"]], ["tools/mix.py"])

    def test_a_part_names_the_written_files_that_come_from_what_its_processes_did(self):
        # gen.py | encoder > out/film.mp4, the launcher having opened the film: what the script wrote into the pipe
        # is in the film; then two commands of one step in the order of the step's commands.
        found = self.graph(LAUNCH, pipe(100, 77), opened(100, "out/film.mp4", WRITE, fd=5),
                           fork(100, 101), dup2(101, 4, "pipe:[77]", 1),
                           execve(101, "/usr/bin/python3", ["python3", "gen.py"]), opened(101, "gen.py"),
                           fork(100, 102), dup2(102, 3, "pipe:[77]", 0), dup2(102, 5, ROOT + "/out/film.mp4", 1),
                           execve(102, "/usr/bin/encoder", ["encoder"]), opened(102, "codec.cfg"),
                           exited(101), exited(102), exited(100))
        step = found["steps"][0]
        self.assertEqual([argv[0] for argv in step["commands"]], ["python3", "encoder"])
        self.assertEqual([(part["run"], part["script"], part["reads"], part["made"]) for part in step["parts"]],
                         [(0, "gen.py", ["gen.py"], ["out/film.mp4"]), (1, None, ["codec.cfg"], ["out/film.mp4"])])

    def test_a_pipe_read_through_a_name_joins_its_commands_and_cannot_be_replayed(self):
        # diff <(cat d.txt) e.txt : the reader opens /dev/fd/63, which is the pipe.
        found = self.graph(LAUNCH, pipe(100, 77), fork(100, 101), dup2(101, 4, "pipe:[77]", 1),
                           execve(101, "/usr/bin/cat", ["cat", "d.txt"]), opened(101, "d.txt"), exited(101),
                           fork(100, 102), execve(102, "/usr/bin/diff", ["diff", "/dev/fd/63", "e.txt"]),
                           '102 openat(AT_FDCWD</work/film>, "/dev/fd/63", O_RDONLY) = 3<pipe:[77]>',
                           opened(102, "e.txt", fd=4), opened(102, "p4.txt", WRITE, fd=5), exited(102), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["cat", "d.txt"], ["diff", "/dev/fd/63", "e.txt"]]])
        self.assertEqual(found["made"]["p4.txt"], {"step": 0, "inputs": ["d.txt", "e.txt"]})
        self.assertFalse(found["steps"][0]["replayable"])
        self.assertIn("names a descriptor", found["steps"][0]["why"])

    def test_a_named_pipe_of_the_tree_joins_its_ends_and_one_outside_is_nothing(self):
        ends = [spawn(100, 101, "/usr/bin/cat", ["cat", "h.txt"]), opened(101, "h.txt"),
                spawn(100, 102, "/usr/bin/wc", ["wc"])]
        found = self.graph(LAUNCH, '100 mknodat(AT_FDCWD</work/film>, "fifo", S_IFIFO|0666) = 0', ends,
                           opened(101, "fifo", "O_WRONLY", fd=4), opened(102, "fifo"),
                           opened(102, "p9.txt", WRITE, fd=4), exited(101), exited(102), exited(100))
        self.assertEqual([step["commands"] for step in found["steps"]], [[["cat", "h.txt"], ["wc"]]])
        self.assertEqual((found["steps"][0]["replayable"], found["written"], found["read"]),
                         (False, ["p9.txt"], ["h.txt", "render.sh"]))
        self.assertIn("named pipe", found["steps"][0]["why"])
        self.assertEqual(found["made"]["p9.txt"]["inputs"], ["h.txt"])
        away = self.graph(LAUNCH, '100 mknod("/tmp/jobs.fifo", S_IFIFO|0600) = 0', ends,
                          opened(101, "/tmp/jobs.fifo", "O_WRONLY", fd=4, real="/tmp/jobs.fifo"),
                          opened(102, "/tmp/jobs.fifo", real="/tmp/jobs.fifo"), exited(101), exited(102), exited(100))
        self.assertEqual([(step["commands"], step["replayable"]) for step in away["steps"]],
                         [([["cat", "h.txt"]], True), ([["wc"]], True)])

    def test_work_a_trace_cannot_follow_is_told(self):
        found = self.graph(LAUNCH, '100 io_uring_setup(64, {flags=0, sq_entries=64, cq_entries=128}) = 5<anon_inode:[io_uring]>',
                           '100 mount("/work/film", "/mnt", NULL, MS_BIND, NULL) = 0',
                           '100 chroot("/mnt")                  = -1 EPERM (Operation not permitted)', exited(100))
        self.assertEqual(found["unseen"], ["io_uring", "mount"])
        self.assertEqual(self.graph(LAUNCH, '100 pivot_root(".", "old")          = 0', exited(100))["unseen"], ["chroot"])

    def test_each_newer_mount_call_and_an_unmount_is_work_a_trace_cannot_follow(self):
        # (the lines of strace 5.16 for a tree bound to another path in a user namespace, with no call of ``mount``)
        calls = ('open_tree(AT_FDCWD</work/film>, "/work/film/a", OPEN_TREE_CLONE|OPEN_TREE_CLOEXEC) = 3</>',
                 'open_tree_attr(AT_FDCWD</work/film>, "/work/film/a", OPEN_TREE_CLONE, {attr_set=MOUNT_ATTR_RDONLY}, 32) = 3</>',
                 'move_mount(3</>, "", AT_FDCWD</work/film>, "/work/film/b", MOVE_MOUNT_F_EMPTY_PATH) = 0',
                 'fsopen("tmpfs", 0)              = 4<anon_inode:[fscontext]>',
                 'fsconfig(4<anon_inode:[fscontext]>, FSCONFIG_CMD_CREATE, NULL, NULL, 0) = 0',
                 'fsmount(4<anon_inode:[fscontext]>, 0, 0) = 5</>',
                 'fspick(AT_FDCWD</work/film>, "/work/film/b", 0) = 6<anon_inode:[fscontext]>',
                 'mount_setattr(AT_FDCWD</work/film>, "/work/film/b", 0, {attr_set=0, attr_clr=0, propagation=0 /* MS_??? */, '
                 'userns_fd=0}, 32) = 0</dev/null>',
                 'umount2("/work/film/b", MNT_DETACH) = 0', 'umount("/work/film/b")            = 0')
        for call in calls:
            name = call.partition("(")[0]
            with self.subTest(call=name):
                self.assertEqual(self.graph(LAUNCH, "100 " + call, exited(100))["unseen"], ["mount"])
                self.assertIn("?" + name, product_trace.CALLS)  # asked of the tracer so that one that does not know it goes on
        failed = ['100 umount2("/work/film/b", 0) = -1 EBUSY (Device or resource busy)',
                  '100 move_mount(3</>, "", AT_FDCWD</work/film>, "/work/film/b", MOVE_MOUNT_F_EMPTY_PATH) = -1 EPERM '
                  '(Operation not permitted)']
        self.assertEqual(self.graph(LAUNCH, failed, exited(100))["unseen"], [])  # one that failed changed no path

    def test_steps_that_read_each_others_files_cannot_be_replayed(self):
        found = self.graph(LAUNCH, fork(100, 101), execve(101, "/usr/bin/a", ["a"]), fork(100, 102),
                           execve(102, "/usr/bin/b", ["b"]), opened(101, "f1", WRITE), opened(102, "f1"),
                           opened(102, "f2", WRITE, fd=4), opened(101, "f2", fd=4), exited(101), exited(102),
                           spawn(100, 103, "/usr/bin/c", ["c"]), opened(103, "f2"), exited(103), exited(100))
        self.assertEqual([(step["after"], step["replayable"]) for step in found["steps"]],
                         [([1], False), ([0], False), ([1], True)])
        self.assertIn("read each other's files", found["steps"][0]["why"])

    def test_a_command_waits_only_for_those_no_other_already_waits_for(self):
        # ( a1; a2; a3; a4 ) | r : each writer after the one before it, not after all before it.
        lines = [LAUNCH, pipe(100, 77), fork(100, 110), dup2(110, 3, "pipe:[77]", 0), execve(110, "/usr/bin/r", ["r"]),
                 fork(100, 101), dup2(101, 4, "pipe:[77]", 1)]
        for at in range(4):
            lines += [fork(101, 120 + at), execve(120 + at, "/usr/bin/a", ["a%d" % at]), exited(120 + at)]
        found = self.graph(lines, exited(101), exited(110), exited(100))
        self.assertEqual([run["argv"][0] for run in found["steps"][0]["runs"]], ["a0", "a1", "a2", "a3", "r"])
        self.assertEqual([run["after"] for run in found["steps"][0]["runs"]], [[], [0], [1], [2], []])
        # Two that ran at once and a third after both: it waits for both.
        both = self.graph(LAUNCH, opened(100, "all.raw", WRITE), dup2(100, 3, "/work/film/all.raw", 1),
                          fork(100, 101), execve(101, "/usr/bin/a", ["a"]), fork(100, 102),
                          execve(102, "/usr/bin/b", ["b"]), exited(101), exited(102),
                          spawn(100, 103, "/usr/bin/c", ["c"]), exited(103),
                          dup2(100, 11, "/job/render.out", 1, before="/work/film/all.raw"),
                          spawn(100, 104, "/usr/bin/enc", ["enc"]), opened(104, "all.raw"), exited(104), exited(100))
        self.assertEqual([run["after"] for run in both["steps"][0]["runs"]], [[], [], [0, 1]])

    def test_the_calls_of_other_names_are_read_like_their_kin(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]),
                           '101 openat2(AT_FDCWD</work/film>, "a2.txt", {flags=O_RDONLY, resolve=0}, 24) = 3</work/film/a2.txt>',
                           '101 open("old.txt", O_RDONLY)       = 3</work/film/old.txt>',
                           '101 creat("made.bin", 0666)         = 4</work/film/made.bin>',
                           '101 link("old.txt", "hard.txt")     = 0',
                           '101 linkat(AT_FDCWD</work/film>, "a2.txt", AT_FDCWD</work/film>, "hard2.txt", 0) = 0',
                           '101 readlinkat(AT_FDCWD</work/film>, "l1", "x", 4096) = 1',
                           '101 statx(AT_FDCWD</work/film>, "s1", AT_STATX_SYNC_AS_STAT, STATX_ALL, {stx_mode=S_IFREG|0644, ...}) = 0',
                           '101 faccessat(AT_FDCWD</work/film>, "f1", R_OK) = 0',
                           '101 faccessat2(AT_FDCWD</work/film>, "f2", R_OK, AT_EACCESS) = 0',
                           '101 openat(AT_FDCWD</work/film>, "p1", O_RDONLY|O_PATH) = 5</work/film/p1>',
                           '101 openat(AT_FDCWD</work/film>, "out", O_RDWR|O_TMPFILE, 0600) = 6</work/film/out/#77 (deleted)>',
                           '101 openat(AT_FDCWD</work/film>, "/work/film/sub/../abs.txt", O_RDONLY) = 7</work/film/abs.txt>',
                           '101 openat(AT_FDCWD</work/film>, "/dev/urandom", O_RDONLY) = 8</dev/urandom>',
                           '101 openat(AT_FDCWD</work/film>, "/proc/cpuinfo", O_RDONLY) = 9</proc/cpuinfo>',
                           '101 execveat(AT_FDCWD</work/film>, "bin/next", ["next"], %s, 0) = 0' % ENV,
                           exited(101), exited(100))
        step = found["steps"][0]
        self.assertEqual(step["reads"], ["a2.txt", "abs.txt", "bin/next", "old.txt"])
        self.assertEqual(step["writes"], ["hard.txt", "hard2.txt", "made.bin"])
        self.assertEqual((step["probed"], step["started"], step["links"]), (["f1", "f2", "l1", "p1", "s1"], ["bin/next"], []))
        self.assertEqual(found["made"]["hard.txt"], {"step": 0, "inputs": ["a2.txt", "abs.txt", "bin/next", "old.txt"]})

    def test_a_descriptor_that_was_copied_once_and_a_threads_descriptor_are_the_processs(self):
        found = self.graph(LAUNCH, fork(100, 101), opened(101, "log.txt", WRITE), '101 close(1)                        = 0',
                           '101 dup(3</work/film/log.txt>)      = 1', execve(101, "/usr/bin/a", ["a"]), exited(101),
                           spawn(100, 102, "/usr/bin/b", ["b"]), thread(102, 103), opened(103, "t.txt", WRITE, fd=5),
                           '102 dup2(5</work/film/t.txt>, 1</dev/pts/0>) = 1</work/film/t.txt>', fork(102, 104),
                           execve(104, "/usr/bin/c", ["c"]), opened(104, "c.cfg"), exited(104), exited(103), exited(102),
                           exited(100))
        first, second = found["steps"]
        self.assertEqual((first["channels"], first["runs"][0]["stdout"]),
                         ([{"kind": "file", "path": "log.txt", "mode": "truncate"}], 0))
        self.assertEqual((second["writes"], found["processes"]), (["t.txt"], 4))
        # The file the thread opened is the one its process handed to the program it started: that program's.
        self.assertEqual(found["made"]["t.txt"]["inputs"], ["c.cfg"])

    def test_a_file_that_was_removed_and_made_again_is_read_again(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/a", ["a"]), opened(101, "cfg.txt"), exited(101),
                           spawn(100, 102, "/usr/bin/b", ["b"]), opened(102, "state.bin"),
                           '100 unlink("state.bin")             = 0', opened(100, "state.bin", WRITE),
                           opened(102, "state.bin"), exited(102), exited(100))
        self.assertEqual(found["read"], ["cfg.txt", "render.sh", "state.bin"])
        self.assertEqual(found["steps"][1]["reads"], ["state.bin"])
        self.assertEqual(found["made"]["state.bin"], {"step": None, "inputs": ["render.sh"]})

    def test_an_argument_that_holds_the_marker_of_the_top_cannot_be_replayed(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/echo", ["echo", product_trace.ROOT + "/x"]), exited(101),
                           exited(100))
        self.assertFalse(found["steps"][0]["replayable"])
        self.assertIn("marker of the tree's top", found["steps"][0]["why"])

    def test_the_top_can_be_given_with_a_trailing_slash(self):
        log = self.write(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc"]), opened(101, "a.c"), exited(101), exited(100))
        self.assertEqual(product_trace.graph(log, ROOT + "/"), product_trace.graph(log, ROOT))
        self.assertEqual(product_trace.graph(log, ROOT + "/")["steps"][0]["reads"], ["a.c"])


class TreeTests(Logs):
    """Logs written for a tree that stands: its symbolic links and its scripts are looked at."""

    def setUp(self):
        super().setUp()
        self.tree = (self.scratch / "tree").resolve()
        for name in ("real", "src/include", "tools", "data"):
            (self.tree / name).mkdir(parents=True)
        for name, text in (("real/cfg", "c"), ("src/include/a.h", "h"), ("src/common.h", "h"), ("data/r.txt", "r"),
                           ("data/y.txt", "y"), ("tools/mycat", "\x7fELF"), ("show.txt", "#!tools/mycat\nwords\n"),
                           ("plain.sh", "#!/bin/sh\n")):
            (self.tree / name).write_text(text)
        for link, target in (("a.cfg", "b.cfg"), ("b.cfg", "real/cfg"), ("inc1", "src/include"), ("inc2", "inc1"),
                             ("lnk", "tools"), ("catlink", "tools/mycat")):
            os.symlink(target, self.tree / link)
        self.top = str(self.tree)
        self.tracked = ["a.cfg", "b.cfg", "inc1", "inc2", "lnk", "catlink", "real/cfg", "src/include/a.h", "src/common.h",
                        "data/r.txt", "data/y.txt", "tools/mycat", "show.txt", "plain.sh", "render.sh"]

    def lines(self, *more):
        top = self.top
        return [execve(100, "./render.sh", ["./render.sh"]), opened(100, "./render.sh", cwd=top),
                *spawn(100, 101, "/usr/bin/tool", ["tool"]), *[line.replace("@", top) for line in more],
                exited(101), exited(100)]

    def test_every_link_on_the_way_is_needed_and_the_file_at_its_end(self):
        found = self.graph(self.lines(
            '101 openat(AT_FDCWD<@>, "a.cfg", O_RDONLY) = 3<@/real/cfg>',
            '101 openat(AT_FDCWD<@>, "inc2/a.h", O_RDONLY) = 4<@/src/include/a.h>',
            '101 openat(AT_FDCWD<@>, "inc1/../common.h", O_RDONLY) = 5<@/src/common.h>'), root=self.top)
        self.assertEqual(found["steps"][0]["reads"], ["real/cfg", "src/common.h", "src/include/a.h"])
        self.assertEqual(found["links"], ["a.cfg", "b.cfg", "inc1", "inc2"])
        self.assertEqual(product_trace.need(found, self.tracked, listings=False),
                         ["a.cfg", "b.cfg", "inc1", "inc2", "real/cfg", "render.sh", "src/common.h", "src/include/a.h"])

    def test_a_check_and_a_start_through_a_link_name_the_real_file(self):
        found = self.graph(self.lines(
            '101 stat("inc1/a.h", %s) = 0' % FILE, '101 access("b.cfg", R_OK)           = 0',
            '101 chdir("inc2")                   = 0', '101 stat("a.h", %s) = 0' % FILE,
            '101 chdir("@")' + " " * 8 + "= 0",
            '101 stat("/proc/self/cwd/data/r.txt", %s) = 0' % FILE, '101 stat("/proc/101/cwd/data/y.txt", %s) = 0' % FILE,
            '101 execve("./lnk/mycat", ["mycat"], %s) = 0' % ENV), root=self.top)
        step = found["steps"][0]
        self.assertEqual(step["probed"], ["data/r.txt", "data/y.txt", "real/cfg", "src/include/a.h"])
        self.assertEqual((step["started"], found["links"]), (["tools/mycat"], ["b.cfg", "inc1", "inc2", "lnk"]))
        self.assertIn("src/include", found["dirs"])  # the directory it entered, by its real name

    def test_two_dots_after_a_link_lead_out_of_the_directory_the_link_leads_to(self):
        # inc1 -> src/include: inc1/../common.h is src/common.h, and the link was gone through.
        found = self.graph(self.lines('101 stat("inc1/../common.h", %s) = 0' % FILE), root=self.top)
        self.assertEqual((found["probed"], found["links"]), (["src/common.h"], ["inc1"]))

    def test_the_program_a_scripts_first_line_names_is_started_with_it(self):
        found = self.graph(self.lines('101 execve("./show.txt", ["./show.txt"], %s) = 0' % ENV,
                                      '101 execve("./plain.sh", ["./plain.sh"], %s) = 0' % ENV), root=self.top)
        self.assertEqual(found["steps"][0]["started"], ["plain.sh", "show.txt", "tools/mycat"])
        self.assertIn("tools/mycat", product_trace.need(found, self.tracked, listings=False))

    def test_the_top_through_a_link_and_a_path_through_a_link_above_the_tree_are_the_tree(self):
        os.symlink(self.top, self.scratch / "logical")
        log = self.write(self.lines('101 stat("%s/logical/data/y.txt", %s) = 0' % (self.scratch.resolve(), FILE),
                                    '101 openat(AT_FDCWD<@>, "data/r.txt", O_RDONLY) = 3<@/data/r.txt>'))
        found = product_trace.graph(log, self.top)
        self.assertEqual((found["probed"], found["steps"][0]["reads"]), (["data/y.txt"], ["data/r.txt"]))
        self.assertEqual(product_trace.graph(log, str(self.scratch / "logical")), found)


class SeveralLogsTests(Logs):
    """The build steps of a product and its command, each traced by itself: one graph of all of them."""

    def logs(self):
        build = self.write(execve(100, "/bin/sh", ["sh", "build.sh"]), opened(100, "build.sh"),
                           spawn(100, 101, "/usr/bin/cc", ["cc", "-o", "build/a", "src/a.c"]), opened(101, "src/a.c"),
                           opened(101, "/tmp/shared.cache", WRITE, real="/tmp/shared.cache"),
                           opened(101, "build/a", WRITE, fd=4), exited(101),
                           spawn(100, 102, "/usr/bin/cc", ["cc", "-o", "build/b", "src/b.c"]), opened(102, "src/b.c"),
                           opened(102, "build/b", WRITE, fd=4), exited(102), exited(100))
        # The command's processes have the numbers the build's had: each ran in a sandbox of its own.
        command = self.write(execve(100, "./render.sh", ["./render.sh"]), opened(100, "./render.sh"),
                             spawn(100, 101, "./build/a", ["./build/a"]), opened(101, "shots.cfg"),
                             opened(101, "/tmp/shared.cache", real="/tmp/shared.cache"),
                             opened(101, "out/a.raw", WRITE, fd=4), exited(101),
                             spawn(100, 102, "/usr/bin/enc", ["enc"]), opened(102, "out/a.raw"),
                             opened(102, "out/film.mp4", WRITE, fd=4), exited(102), exited(100))
        return [build, command]

    def test_the_launcher_of_all_logs_together_has_the_directory_of_the_last_logs_launcher(self):
        build, _ = self.logs()
        # env -C tools ./go.sh: the process enters tools/ and becomes the command, which is that log's launcher.
        below = self.write(execve(100, "/usr/bin/env", ["env", "-C", "tools", "./go.sh"]),
                           '100 chdir("tools")                  = 0',
                           execve(100, "./go.sh", ["./go.sh"]), opened(100, "go.sh", cwd=ROOT + "/tools"),
                           spawn(100, 101, "/usr/bin/enc", ["enc"]), exited(101), exited(100))
        found = product_trace.graph([build, below], ROOT)
        self.assertEqual(([one["cwd"] for one in found["launchers"]], found["launcher"]["cwd"]), ([".", "tools"], "tools"))
        self.assertEqual(product_trace.graph([below, build], ROOT)["launcher"]["cwd"], ".")

    def test_the_steps_are_numbered_through_the_logs_and_a_built_program_ties_its_sources_to_the_command(self):
        found = product_trace.graph(self.logs(), ROOT)
        self.assertEqual([(step["id"], step["log"], step["commands"][0][0]) for step in found["steps"]],
                         [(0, 0, "cc"), (1, 0, "cc"), (2, 1, "./build/a"), (3, 1, "enc")])
        run, encode = found["steps"][2:]
        self.assertEqual((run["started"], run["reads"], run["after"]), (["build/a"], ["build/a", "shots.cfg"], [0]))
        self.assertEqual((encode["reads"], encode["after"]), (["out/a.raw"], [2]))
        self.assertEqual(found["made"]["build/a"], {"step": 0, "inputs": ["src/a.c"]})
        self.assertEqual(product_trace.sources(found, "out/film.mp4"), ["shots.cfg", "src/a.c"])
        # What a build step read is needed, also for a program the command never starts.
        self.assertEqual(found["read"], ["build.sh", "render.sh", "shots.cfg", "src/a.c", "src/b.c"])
        self.assertEqual(product_trace.need(found, ["build.sh", "render.sh", "shots.cfg", "src/a.c", "src/b.c", "x.md"]),
                         ["build.sh", "render.sh", "shots.cfg", "src/a.c", "src/b.c"])
        self.assertEqual(found["processes"], 6)

    def test_each_log_has_its_launcher_and_the_launcher_of_the_graph_is_all_of_them(self):
        found = product_trace.graph(self.logs(), ROOT)
        self.assertEqual([(one["log"], one["commands"], one["reads"]) for one in found["launchers"]],
                         [(0, [["sh", "build.sh"]], ["build.sh"]), (1, [["./render.sh"]], ["render.sh"])])
        self.assertEqual((found["launcher"]["commands"], found["launcher"]["reads"], found["launcher"]["started"]),
                         ([["sh", "build.sh"], ["./render.sh"]], ["build.sh", "render.sh"], ["render.sh"]))

    def test_a_file_outside_the_tree_that_a_build_step_wrote_is_known_to_the_command(self):
        found = product_trace.graph(self.logs(), ROOT)
        run = found["steps"][2]
        self.assertEqual((run["replayable"], run["after"]), (False, [0]))
        self.assertIn("outside the tree", run["why"])

    def test_one_log_is_read_as_before_and_no_log_is_an_error(self):
        build, command = self.logs()
        alone = product_trace.graph(command, ROOT)
        self.assertEqual(alone, product_trace.graph([command], ROOT))
        self.assertEqual([step["log"] for step in alone["steps"]], [0, 0])
        self.assertEqual(alone["steps"][0]["reads"], ["build/a", "shots.cfg"])  # nothing says who made the program
        self.assertEqual(len(alone["launchers"]), 1)
        with self.assertRaisesRegex(product_trace.TraceError, "No trace log was given"):
            product_trace.graph([], ROOT)
        cut = self.write(execve(100, "/bin/sh", ["sh", "build.sh"]))
        with self.assertRaisesRegex(product_trace.TraceError, "ends before the traced command does"):
            product_trace.graph([cut, command], ROOT)


class SeveralCommandsTests(Logs):
    """The graphs of a product's several commands as one graph (``combine``)."""

    def two(self):
        """Two commands, each traced in an export of its own: both build bin/a, from different files."""
        first = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc", "a.c"]), opened(101, "a.c"), opened(101, "all.h"),
                           opened(101, "bin/a", WRITE, fd=4), exited(101),
                           spawn(100, 102, "./bin/a", ["./bin/a"]), opened(102, "a.cfg"),
                           opened(102, "out/a.raw", WRITE, fd=4), exited(102), exited(100))
        second = self.graph(execve(200, "./other.sh", ["./other.sh"]), opened(200, "./other.sh"),
                            spawn(200, 201, "/usr/bin/cc", ["cc", "b.c"]), opened(201, "b.c"), opened(201, "all.h"),
                            opened(201, "bin/b", WRITE, fd=4), exited(201),
                            spawn(200, 202, "/usr/bin/cc", ["cc", "a.c", "extra.c"]), opened(202, "a.c"),
                            opened(202, "extra.c"), opened(202, "bin/a", WRITE, fd=4), exited(202),
                            spawn(200, 203, "./bin/b", ["./bin/b"]), '203 stat("a.cfg", %s) = 0' % FILE,
                            '203 stat("b.cfg", %s) = 0' % FILE,
                            opened(203, "shots", "O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY"), exited(203), exited(200))
        second.update(links=["latest"], removed=["stale.o"], unseen=["mount"], orphans=2, environment=False)
        return first, second

    def test_the_steps_are_numbered_through_and_say_their_command(self):
        first, second = self.two()
        before = json.dumps([first, second], sort_keys=True)
        whole = product_trace.combine([first, second])
        self.assertEqual(json.dumps([first, second], sort_keys=True), before)  # the graphs given are not changed
        self.assertEqual([(step["id"], step["command"], step["log"], step["commands"][0][0], step["after"])
                          for step in whole["steps"]],
                         [(0, 0, 0, "cc", []), (1, 0, 0, "./bin/a", [0]), (2, 1, 0, "cc", []), (3, 1, 0, "cc", []),
                          (4, 1, 0, "./bin/b", [2])])
        self.assertEqual(whole["offsets"], [0, 2])
        # Step i of the whole is step i - offsets[k] of command k's own graph, with nothing else changed.
        for step in whole["steps"]:
            own = (first, second)[step["command"]]["steps"][step["id"] - whole["offsets"][step["command"]]]
            self.assertEqual({key: value for key, value in step.items() if key not in ("id", "after", "command")},
                             {key: value for key, value in own.items() if key not in ("id", "after")})
        self.assertEqual(whole["schema"], product_trace.SCHEMA)

    def test_what_the_commands_used_is_taken_together(self):
        first, second = self.two()
        whole = product_trace.combine([first, second])
        self.assertEqual(whole["read"], ["a.c", "a.cfg", "all.h", "b.c", "extra.c", "other.sh", "render.sh"])
        self.assertEqual((first["probed"], second["probed"]), ([], ["a.cfg", "b.cfg"]))
        self.assertEqual(whole["probed"], ["b.cfg"])  # one command read a.cfg: it was read
        self.assertEqual(whole["written"], ["bin/a", "bin/b", "out/a.raw"])
        self.assertEqual((whole["removed"], whole["links"], whole["lists"], whole["unseen"]),
                         (["stale.o"], ["latest"], ["shots"], ["mount"]))
        self.assertEqual(whole["dirs"], sorted(set(first["dirs"]) | set(second["dirs"])))
        self.assertTrue(set(first["dirs"]) - set(second["dirs"]) and set(second["dirs"]) - set(first["dirs"]))
        self.assertEqual((whole["processes"], whole["orphans"], whole["environment"]),
                         (first["processes"] + second["processes"], 2, False))
        self.assertTrue(product_trace.combine([first, first])["environment"])
        # The launchers: every command's, each with its command; and all of them together.
        self.assertEqual([(one["command"], one["log"], one["commands"], one["reads"]) for one in whole["launchers"]],
                         [(0, 0, [["./render.sh"]], ["render.sh"]), (1, 0, [["./other.sh"]], ["other.sh"])])
        self.assertEqual((whole["launcher"]["reads"], whole["launcher"]["commands"], whole["launcher"]["cwd"]),
                         (["other.sh", "render.sh"], [["./render.sh"], ["./other.sh"]], "."))
        self.assertEqual(sorted(whole["launcher"]), sorted(first["launcher"]))
        tracked = ["a.c", "a.cfg", "all.h", "b.c", "b.cfg", "extra.c", "other.sh", "render.sh", "shots/one.txt", "unused.c"]
        self.assertEqual(product_trace.need(whole, tracked, listings=False),
                         ["a.c", "a.cfg", "all.h", "b.c", "b.cfg", "extra.c", "other.sh", "render.sh", "shots/one.txt"])

    def test_a_path_two_commands_made_from_different_files_has_the_files_of_both_and_is_named(self):
        first, second = self.two()
        whole = product_trace.combine([first, second])
        self.assertEqual((first["made"]["bin/a"], second["made"]["bin/a"]),
                         ({"step": 0, "inputs": ["a.c", "all.h"]}, {"step": 1, "inputs": ["a.c", "extra.c"]}))
        self.assertEqual(whole["made"], {"bin/a": {"step": 3, "inputs": ["a.c", "all.h", "extra.c"]},
                                         "bin/b": {"step": 2, "inputs": ["all.h", "b.c"]},
                                         "out/a.raw": {"step": 1, "inputs": ["a.cfg", "bin/a"]}})
        self.assertEqual(whole["made_differently"], ["bin/a"])
        self.assertEqual(list(whole["made"]), ["bin/a", "bin/b", "out/a.raw"])  # sorted, as every graph's
        # The programs that read a file: of both commands; of none where one graph does not say them.
        self.assertEqual((first["readers"]["a.c"], second["readers"]["a.c"], second["readers"]["b.c"]), (["cc"], ["cc"], ["cc"]))
        self.assertEqual(product_trace.combine([first, dict(second, readers={"a.c": ["gen"], "z.h": ["cpp"]})])["readers"],
                         {**first["readers"], "a.c": ["cc", "gen"], "z.h": ["cpp"]})
        self.assertNotIn("readers", product_trace.combine([first, {key: value for key, value in second.items() if key != "readers"}]))
        self.assertEqual(product_trace.sources(whole, "out/a.raw"), ["a.c", "a.cfg", "all.h", "extra.c"])
        # The same path made the same way in two commands is one entry as it was, of the last that made it.
        twice = product_trace.combine([first, first])
        self.assertEqual((twice["made"]["bin/a"], twice["made_differently"]), ({"step": 2, "inputs": ["a.c", "all.h"]}, []))
        launched = dict(first, made={"bin/a": {"step": None, "inputs": ["a.c"]}})  # the launcher itself made it
        self.assertEqual(product_trace.combine([first, launched])["made"]["bin/a"], {"step": None, "inputs": ["a.c", "all.h"]})

    def test_one_graph_is_that_graph_with_its_command_and_no_graph_is_refused(self):
        first, _ = self.two()
        whole = product_trace.combine([first])
        self.assertEqual({key: value for key, value in whole.items() if key not in ("steps", "offsets", "made_differently", "launchers")},
                         {key: value for key, value in first.items() if key not in ("steps", "launchers")})
        self.assertEqual(whole["steps"], [dict(step, command=0) for step in first["steps"]])
        self.assertEqual(whole["launchers"], [dict(one, command=0) for one in first["launchers"]])
        self.assertEqual((whole["offsets"], whole["made_differently"]), ([0], []))
        with self.assertRaisesRegex(product_trace.TraceError, "No graph was given"):
            product_trace.combine([])
        # A graph without the list of its launchers (one written by hand) gives the launcher it names.
        bare = {key: value for key, value in first.items() if key != "launchers"}
        self.assertEqual(product_trace.combine([bare])["launcher"]["reads"], ["render.sh"])
        self.assertEqual(product_trace.combine([{"schema": 1, "steps": [], "read": ["a.c"], "made": {}}])["read"], ["a.c"])


class BoundTests(Logs):
    def test_a_log_with_too_many_lines_is_an_error_with_a_sentence(self):
        log = self.write(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc"]), exited(101), exited(100))
        with mock.patch.object(product_trace, "MAX_LOG_LINES", 4):
            with self.assertRaisesRegex(product_trace.TraceError, "more than 4 lines"):
                product_trace.graph(log, ROOT)
        self.assertEqual(len(product_trace.graph(log, ROOT)["steps"]), 1)

    def test_a_log_that_is_too_large_is_an_error_with_a_sentence(self):
        log = self.write(LAUNCH, exited(100))
        with mock.patch.object(product_trace, "MAX_LOG_BYTES", 64):
            with self.assertRaisesRegex(product_trace.TraceError, "larger than 64 bytes"):
                product_trace.graph(log, ROOT)

    def test_a_log_without_a_command_or_a_log_that_is_not_there_is_an_error(self):
        with self.assertRaisesRegex(product_trace.TraceError, "no started command"):
            self.graph("strace: exec: No such file or directory")
        with self.assertRaisesRegex(product_trace.TraceError, "cannot be read"):
            product_trace.graph(self.scratch / "absent.strace", ROOT)
        self.assertTrue(issubclass(product_trace.TraceError, ValueError))


class NeedTests(Logs):
    def test_a_file_that_was_only_checked_for_is_needed_and_an_untracked_one_is_not(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/cmake", ["cmake"]),
                           '101 access("src/unbuilt.c", R_OK)   = 0', opened(101, "CMakeLists.txt"),
                           opened(101, "build/cache.txt", WRITE, fd=4), '101 access("build/cache.txt", R_OK) = 0',
                           '101 stat("CMakeLists.txt", %s) = 0' % FILE,
                           '101 readlink("src/link.c", "real.c", 4096) = 6', exited(101), exited(100))
        self.assertEqual(found["probed"], ["src/link.c", "src/unbuilt.c"])  # not the read one, not the written one
        tracked = ["CMakeLists.txt", "render.sh", "src/unbuilt.c", "src/link.c", "src/never.c", "docs/README.md"]
        self.assertEqual(product_trace.need(found, tracked),
                         ["CMakeLists.txt", "render.sh", "src/link.c", "src/unbuilt.c"])
        self.assertEqual(product_trace.need(found, []), [])

    def test_the_wide_need_set_holds_the_entries_of_a_listed_directory(self):
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/ls", ["ls", "scenes"]),
                           opened(101, "scenes", "O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY"),
                           opened(101, ".", "O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY", fd=4), exited(101),
                           spawn(100, 102, "/usr/bin/cat", ["cat"]), opened(102, "scenes/deep/used/x.cfg"),
                           exited(102), exited(100))
        tracked = ["render.sh", "top.txt", "scenes/a.dat", "scenes/b.dat", "scenes/sub/one/f.txt", "scenes/sub/z.txt",
                   "scenes/kept/+before.txt", "scenes/kept/.gitkeep", "scenes/kept/more.txt",
                   "scenes/deep/used/x.cfg", "scenes/deep/other.cfg",
                   "docs/guide/a.md", "docs/guide/.gitignore", "other/deep/file.txt", "other/b.txt"]
        narrow = ["render.sh", "scenes/deep/used/x.cfg"]
        self.assertEqual(product_trace.need(found, tracked, listings=False), narrow)
        # The files in the listed directories; of a directory in them one file that keeps it (a keeper's name first,
        # else the nearest file), and nothing more where a needed file already lies below it.
        self.assertEqual(product_trace.need(found, tracked),
                         sorted(narrow + ["top.txt", "scenes/a.dat", "scenes/b.dat", "scenes/sub/z.txt",
                                          "scenes/kept/.gitkeep", "docs/guide/.gitignore", "other/b.txt"]))
        self.assertEqual(product_trace.need(found, tracked, listings=True), product_trace.need(found, tracked))

    def test_a_tracked_entry_that_a_used_path_lies_below_is_needed(self):
        # A submodule is one tracked entry; its files are not tracked by the repository itself.
        found = self.graph(LAUNCH, spawn(100, 101, "/usr/bin/cc", ["cc"]), opened(101, "vendor/lib/src/x.c"),
                           exited(101), exited(100))
        self.assertEqual(product_trace.need(found, ["vendor/lib", "vendor/other", "render.sh"]),
                         ["render.sh", "vendor/lib"])


class RefusedTests(Logs):
    """A traced render is refused io_uring: what the log says of it, and what is read from that."""

    def render(self, *lines):
        """The log of a launcher whose one command (101) does ``lines`` and then writes out.bin with a call of its own."""
        return self.write(LAUNCH, spawn(100, 101, "/usr/bin/tool", ["tool"]), *lines,
                          opened(101, "out.bin", WRITE, fd=5), exited(101), exited(100))

    def test_a_call_the_tracer_refused_is_a_failed_call_in_every_shape_and_the_graph_is_whole(self):
        shapes = {
            "the main thread": [asked(101)],
            "several threads": [thread(101, 102), thread(101, 103), asked(102), asked(103), asked(101), exited(102), exited(103)],
            "a child and a grandchild": [fork(101, 104), fork(104, 105), asked(104), asked(105), exited(105), exited(104)],
            "a call another thread interrupted": [thread(101, 102), "101 %s <unfinished ...>" % ASKED, asked(102),
                                                  "101 <... io_uring_setup resumed>})  " + REFUSAL, exited(102)]}
        for shape, lines in shapes.items():
            with self.subTest(shape=shape):
                log = self.render(*lines)
                found = product_trace.graph(log, ROOT)
                self.assertEqual((found["unseen"], found["written"], found["steps"][0]["writes"]), ([], ["out.bin"], ["out.bin"]))
                self.assertEqual(product_trace.refused(log), ["io_uring"])

    def test_one_that_was_given_is_work_a_trace_cannot_follow_whatever_was_refused_beside_it(self):
        interrupted = [thread(101, 102), asked(101), "102 %s <unfinished ...>" % ASKED, opened(101, "notes.txt"),
                       "102 <... io_uring_setup resumed>" + GIVEN % 3, exited(102)]
        for lines in ([asked(101, 3)], [asked(101), asked(101, 3)], [asked(101, 3), asked(101)], interrupted):
            self.assertEqual(product_trace.graph(self.render(*lines), ROOT)["unseen"], ["io_uring"], lines)
        # What the tracer refused is said of the refusals alone: a ring that was given is none ...
        self.assertEqual(product_trace.refused(self.render(asked(101, 3))), [])
        self.assertEqual(product_trace.refused(self.render(asked(101), asked(101, 3))), ["io_uring"])
        # ... and a call the kernel itself failed is a failed call, and no refusal of the tracer's.
        own = self.render("101 %s}) = -1 EPERM (Operation not permitted)" % ASKED)
        self.assertEqual((product_trace.graph(own, ROOT)["unseen"], product_trace.refused(own)), ([], []))

    def test_what_was_refused_is_read_as_far_as_a_log_goes_and_of_the_refused_calls_alone(self):
        cut = self.scratch / "cut.strace"
        cut.write_text("\n".join(LAUNCH + [asked(100), '100 openat(AT_FDCWD</work/film>, "x']), encoding="utf-8")
        self.assertEqual(product_trace.refused(cut), ["io_uring"])  # a run that was stopped: its log's last line is not whole
        self.assertEqual(product_trace.refused(self.scratch / "none.strace"), [])
        # Another call that failed with the tracer's mark, and the same words as an argument of a program, are none.
        other = self.write(LAUNCH, '100 openat(AT_FDCWD</work/film>, "x", O_RDONLY) ' + REFUSAL,
                           spawn(100, 101, "/usr/bin/tool", ["tool", "io_uring_setup(4) " + REFUSAL]), exited(101), exited(100))
        self.assertEqual(product_trace.refused(other), [])
        self.assertEqual(product_trace.graph(other, ROOT)["launcher"]["reads"], ["render.sh"])  # (the open failed)


class WrapTests(unittest.TestCase):
    def test_the_command_is_started_under_the_trace_with_its_words_unchanged(self):
        argv = product_trace.wrap(["./render.sh", 384, "a b"], "/job/trace.log", "/usr/bin/strace")
        self.assertEqual(argv[0], "/usr/bin/strace")
        self.assertEqual(argv[-4:], ["--", "./render.sh", "384", "a b"])
        self.assertEqual(argv[argv.index("-o") + 1], "/job/trace.log")
        for option in ("-f", "-y", "--seccomp-bpf", "-q"):  # -q, not -qq: the endings of processes are in the log
            self.assertIn(option, argv)
        self.assertNotIn("-qq", argv)
        bare = product_trace.wrap(["./render.sh"], "/job/trace.log", "/usr/bin/strace", environment=False)
        self.assertNotIn("abbrev=!execve,execveat", bare)
        self.assertEqual(bare[-2:], ["--", "./render.sh"])
        traced = argv[argv.index("-e", argv.index("abbrev=!execve,execveat")) + 1]
        self.assertTrue(traced.startswith("trace=execve,"))
        for call in ("openat", "chdir", "renameat", "?renameat2", "?clone3", "?dup2", "pipe2", "?newfstatat",
                     "mkdirat", "mknodat", "?io_uring_setup", "?mount"):
            self.assertIn(call, traced.split("=", 1)[1].split(","))
        self.assertEqual(argv[argv.index("-s") + 1], "131072")
        with self.assertRaises(ValueError):
            product_trace.wrap([], "/job/trace.log")

    def test_the_tracer_is_told_to_refuse_io_uring_unless_the_caller_says_not_to(self):
        argv = product_trace.wrap(["./render.sh"], "/job/trace.log", "/usr/bin/strace")
        at = argv.index("inject=?io_uring_setup:error=ENOSYS")
        self.assertEqual((argv[at - 1], argv[at + 1:]), ("-e", ["-o", "/job/trace.log", "--", "./render.sh"]))
        plain = product_trace.wrap(["./render.sh"], "/job/trace.log", "/usr/bin/strace", refuse=False)
        self.assertEqual(plain, argv[:at - 1] + argv[at + 1:])  # the same words without the refusal
        self.assertLessEqual(set(product_trace.REFUSED), set(product_trace.UNSEEN))  # only what a trace cannot follow

    def test_every_call_the_graph_reads_as_work_it_cannot_follow_is_asked_of_the_tracer(self):
        argv = product_trace.wrap(["./render.sh"], "/job/trace.log", "/usr/bin/strace")
        traced = {call.lstrip("?") for call in next(word for word in argv if word.startswith("trace=")).split("=", 1)[1].split(",")}
        self.assertLessEqual(set(product_trace.UNSEEN), traced)
        self.assertEqual({product_trace.UNSEEN[name] for name in ("open_tree", "move_mount", "fsopen", "fsconfig", "fsmount",
                                                                   "mount_setattr", "umount2", "mount")}, {"mount"})

    def test_a_machine_without_strace_says_so(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(product_trace.strace_path({"PATH": empty}))
            self.assertEqual(product_trace.usable({"PATH": empty}), (False, "strace is not installed on this machine."))
            self.assertIsNone(product_trace.strace_path({"NANOLIZE_STRACE": os.path.join(empty, "strace"), "PATH": "/usr/bin"}))

    def test_a_strace_that_cannot_trace_says_why(self):
        with tempfile.TemporaryDirectory() as scratch:
            fake = os.path.join(scratch, "strace")
            Path(fake).write_text("#!/bin/sh\necho 'strace: ptrace is not permitted here' >&2\nexit 1\n", encoding="utf-8")
            os.chmod(fake, 0o755)
            ok, why = product_trace.usable({"NANOLIZE_STRACE": fake})
            self.assertFalse(ok)
            self.assertIn("ptrace is not permitted here", why)


def unavailable():
    """Why no trace can be made here, or None. A trial that fails is tried again: on a loaded machine one
    failed trial would else skip every live test without a word."""
    for _ in range(3):
        ok, why = product_trace.usable()
        if ok:
            return None
    return "no trace here: " + why


@unittest.skipIf(unavailable(), unavailable())
class UsableTests(unittest.TestCase):
    def setUp(self):
        remembered = set(product_trace._TRACED)
        self.addCleanup(lambda: (product_trace._TRACED.clear(), product_trace._TRACED.update(remembered)))
        product_trace._TRACED.clear()

    def test_a_trial_that_failed_once_is_tried_again_and_a_yes_is_remembered(self):
        with mock.patch.object(product_trace, "graph", side_effect=ValueError("the disk was full")):
            ok, why = product_trace.usable()
            self.assertEqual((ok, why), (False, "a trial trace could not be read: the disk was full"))
            self.assertFalse(product_trace.usable()[0])  # a failed trial is no yes the next time either
        self.assertEqual(product_trace.usable(), (True, ""))
        with mock.patch.object(product_trace, "graph", side_effect=ValueError("never asked")):
            self.assertEqual(product_trace.usable(), (True, ""))


# A program that asks the kernel for an io_uring where a runtime does (its first thread, eight threads at once and
# many times, so that some of the calls are interrupted, a child, a grandchild), says what each was answered and
# then writes that into out.txt with calls of its own. (425: the call's number on every machine but one.)
ASKS = """import ctypes, errno, os, threading
libc = ctypes.CDLL(None, use_errno=True)

def ask():
    ring = libc.syscall(425, 4, ctypes.create_string_buffer(120))
    if ring < 0:
        return errno.errorcode.get(ctypes.get_errno(), "?")
    os.close(ring)
    return "given"

def together(count, times):
    got = []
    threads = [threading.Thread(target=lambda: got.extend(ask() for _ in range(times))) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return "%d:%s" % (len(got), ",".join(sorted(set(got))))

def below(depth):
    read, write = os.pipe()
    if os.fork() == 0:
        os.close(read)
        os.write(write, (below(depth - 1) if depth else ask()).encode())
        os._exit(0)
    os.close(write)
    said = os.read(read, 64).decode()
    os.wait()
    return said

said = ["main=" + ask(), "threads=" + together(8, 40), "child=" + below(0), "grandchild=" + below(1)]
with open("out.txt", "w") as out:
    out.write(" ".join(said))
"""


@unittest.skipIf(unavailable(), unavailable())
class LiveTraceTests(Logs):
    def trace(self, tree, argv, env=None, refuse=True):
        log = self.scratch / (Path(tree).name + ".strace")
        done = subprocess.run(["bash", "-c", 'ulimit -u 4096; exec "$@"', "_", *product_trace.wrap(argv, log, refuse=refuse)],
                              cwd=tree, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return product_trace.graph(log, tree)

    def asking(self, refuse):
        """The program ASKS under the trace: (its graph, what each of its asks was answered, what the tracer refused)."""
        tree = self.scratch / "ring"
        tree.mkdir(exist_ok=True)
        (tree / "ask.py").write_text(ASKS, encoding="utf-8")
        found = self.trace(tree, [sys.executable, "ask.py"], refuse=refuse)
        said = dict(word.split("=") for word in (tree / "out.txt").read_text(encoding="utf-8").split())
        return found, said, product_trace.refused(self.scratch / "ring.strace")

    def test_a_program_that_asks_for_io_uring_is_refused_it_in_every_thread_and_process_and_its_write_is_followed(self):
        found, said, refused = self.asking(True)
        # Every ask was answered "no such call", whoever asked: none of the 323 was let through to the kernel.
        self.assertEqual(said, {"main": "ENOSYS", "threads": "320:ENOSYS", "child": "ENOSYS", "grandchild": "ENOSYS"})
        self.assertEqual(refused, ["io_uring"])
        # ... so the trace followed everything, and the file the program then wrote with calls of its own is recorded.
        self.assertEqual((found["unseen"], found["orphans"], found["written"]), ([], 0, ["out.txt"]))
        self.assertEqual((found["read"], found["launcher"]["writes"]), (["ask.py"], ["out.txt"]))

    def test_the_same_program_traced_without_the_refusal_is_one_a_trace_does_not_follow(self):
        found, said, refused = self.asking(False)
        if said["main"] != "given":
            self.skipTest("the kernel of this machine gives no io_uring (%s): what a ring that was set up makes of a "
                          "graph is not shown here" % said["main"])
        self.assertEqual(said, {"main": "given", "threads": "320:given", "child": "given", "grandchild": "given"})
        self.assertEqual((found["unseen"], refused), (["io_uring"], []))

    def test_a_small_script_is_traced_with_its_pipe_its_rename_and_its_environment(self):
        tree = self.scratch / "tree"
        (tree / "sub").mkdir(parents=True)
        (tree / "in.txt").write_text("abc\n", encoding="utf-8")
        (tree / "unused.txt").write_text("no\n", encoding="utf-8")
        (tree / "run.sh").write_text(
            "#!/bin/sh\nset -eu\ncd \"$(dirname \"$0\")\"\n"
            "cat in.txt | tr a-z A-Z > sub/upper.partial\n"
            "mv sub/upper.partial sub/upper.txt\n"
            "LEVEL=3 sh -c 'cat sub/upper.txt > \"sub/level $LEVEL.txt\"'\n", encoding="utf-8")
        os.chmod(tree / "run.sh", 0o755)
        found = self.trace(tree, ["./run.sh"])
        self.assertEqual(product_trace.need(found, ["in.txt", "run.sh", "unused.txt"]), ["in.txt", "run.sh"])
        self.assertEqual(found["written"], ["sub/level 3.txt", "sub/upper.txt"])
        self.assertEqual(found["removed"], ["sub/upper.partial"])
        piped = self.step(found, "cat")
        self.assertEqual([argv[0] for argv in piped["commands"]], ["cat", "tr"])
        self.assertEqual(piped["reads"], ["in.txt"])
        moved = self.step(found, "mv")
        self.assertEqual((moved["writes"], moved["after"]), (["sub/upper.txt"], [piped["id"]]))
        last = self.step(found, "sh")
        self.assertEqual(last["runs"][0]["env"]["set"].get("LEVEL"), "3")
        self.assertEqual((last["reads"], last["writes"]), (["sub/upper.txt"], ["sub/level 3.txt"]))
        self.assertEqual(product_trace.sources(found, "sub/level 3.txt"), ["in.txt"])
        self.assertTrue(all(step["replayable"] for step in found["steps"]))

    @unittest.skipIf(product_sample.missing(), product_sample.missing())
    def test_the_sample_render_gives_the_same_graph_from_two_trees(self):
        from nanolize import product_video
        env = {**os.environ, "FFMPEG": product_video.tools()["ffmpeg"]}
        graphs = []
        for name in ("one", "another"):
            product_sample.project(self.scratch / name, commit=False)
            graphs.append(self.trace(self.scratch / name, ["./render.sh"], env))
        found = graphs[0]
        self.assertEqual(found, graphs[1])
        self.assertEqual(len(found["steps"]), 8)
        tracked = product_sample.USED + product_sample.UNUSED
        self.assertEqual(product_trace.need(found, tracked, listings=False), sorted(product_sample.USED))
        self.assertEqual(product_trace.need(found, tracked), sorted(product_sample.USED + ("tools/preview.py",)))
        self.assertEqual([step["writes"] for step in found["steps"][4:]],
                         [["out/a.mp4"], ["out/b.mp4"], ["out/score.wav"], ["out/film-64.mp4"]])
        self.assertEqual(found["steps"][7]["after"], [4, 5, 6])
        self.assertEqual(product_trace.sources(found, "out/b.mp4"), ["src/common.h", "src/scene_b.c"])


if __name__ == "__main__":
    unittest.main()
