# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The encoder step of a render and that step run again (nanolize.product_encode).

``plan`` is tested on graphs written here, one rule a test, and on the graphs of two traced
renders: the pictures project (product_pictures: the sample film with its frames written as PNG
files and encoded by a command of its own) and the sample film itself, which joins clips. The
bytes ``digests`` reads are files written here. ``again`` is tested on words written here (what a
step is started with, what the stage it runs in holds and that it is gone afterwards, and that
the step is confined as a render's command is) and on the pictures project: the film of the
original is the re-encode of its pictures, a candidate that changed a scene still renders the
re-encode of its own pictures, and one that encodes worse, encodes other pictures or leaves one
out does not; the tree's own film stays as the render wrote it. The tests that render skip themselves where the project
cannot be rendered, and those that need a trace where a render cannot be traced.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import signal
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import product_pictures as pictures
import product_sample as sample
import test_product_runs as render_tests
from nanolize import (check_sandbox, confinement, performance_commands as commands, product_contract, product_encode as encode,
                      product_runs as runs, product_trace, product_video, product_visual)

MISSING = pictures.missing()
FILM, SOUND = pictures.FILM, pictures.SOUND
ENCODER = ["/usr/bin/ffmpeg", "-i", "out/frames/frame-%d.png", "-i", "out/score.wav", FILM]


def run(argv=ENCODER, **more):
    return {"argv": list(argv), "program": argv[0] if argv else "", "cwd": ".", "env": {"set": {}, "unset": []}, "stdin": None,
            "stdout": None, "stderr": None, "after": [], "exit": 0, **more}


def step(number, reads=(), writes=(), **more):
    """A step of a graph written by hand: one command in the tree's top, unless ``runs`` says more."""
    made = more.pop("runs", None) or [run()]
    return {"id": number, "log": 0, "commands": [one["argv"] for one in made], "cwd": made[0]["cwd"], "parts": [],
            "reads": sorted(reads), "writes": sorted(writes), "after": [], "started": [], "probed": [], "lists": [],
            "links": [], "runs": made, "channels": [], "replayable": True, **more}


def written(*steps, made=None, **more):
    """A graph written by hand of ``steps``: every file a step writes is made by it, unless ``made`` says."""
    found = {name: {"step": one["id"], "inputs": list(one["reads"])} for one in steps for name in one["writes"]}
    found.update(made or {})
    return {"schema": 1, "steps": list(steps), "made": found, "written": sorted(found), "environment": True, "unseen": [],
            **more}


FRAMES = ["out/frames/frame-%d.png" % number for number in (0, 1, 2, 10, 11)]


def drawn(**more):
    """A render of five pictures by one step and a film of them, the sound and a table by the next."""
    return written(step(0, ["src/scene.c"], FRAMES, runs=[run(["./scene"])]),
                   step(1, ["tools/score.py"], [SOUND], runs=[run(["python3", "tools/score.py", SOUND])]),
                   step(2, [*FRAMES, SOUND, "tables/grade.cube"], [FILM], **more))


def kinds(path):
    return "image" if path.endswith(".png") else "audio" if path.endswith(".wav") else "video" if path.endswith(".mp4") else None


class PlanTests(unittest.TestCase):
    def test_the_step_that_wrote_the_film_with_its_pictures_in_natural_order_and_its_other_inputs(self):
        found = encode.plan(drawn(), FILM, kinds)
        self.assertEqual(found, {
            "step": 2, "cwd": ".",
            "runs": [{"argv": ENCODER, "program": "/usr/bin/ffmpeg", "cwd": ".", "env": {"set": {}, "unset": []},
                      "stdin": None, "stdout": None, "stderr": None, "exit": 0}],
            "channels": [],
            "pictures": FRAMES,  # 2 before 10: not the order of the names as text
            "inputs": [SOUND, "tables/grade.cube"]})
        self.assertNotEqual(sorted(FRAMES), FRAMES)
        # A plan is plain data: it is sealed and sent to a node as JSON, and comes back as it went.
        self.assertEqual(json.loads(json.dumps(found)), found)

    def test_a_program_or_a_script_of_the_tree_that_the_step_started_is_an_input(self):
        found = encode.plan(drawn(started=["tools/encode.sh", "tools/ffmpeg"]), FILM, kinds)
        self.assertEqual(found["inputs"], [SOUND, "tables/grade.cube", "tools/encode.sh", "tools/ffmpeg"])

    def test_only_a_picture_the_render_wrote_before_the_step_is_a_picture(self):
        # The tree's own picture (a title card) is an input, held to its bytes; so is a file the render wrote
        # that is no picture when the render has ended.
        graph = drawn()
        graph["steps"][2]["reads"] = sorted([*graph["steps"][2]["reads"], "art/title.png"])
        found = encode.plan(graph, FILM, kinds)
        self.assertEqual((found["pictures"], found["inputs"]), (FRAMES, ["art/title.png", SOUND, "tables/grade.cube"]))
        asked = []
        encode.plan(graph, FILM, lambda path: asked.append(path) or kinds(path))
        self.assertEqual(sorted(asked), sorted([*FRAMES, SOUND]))  # the tree's own files are not asked about
        # A picture the launcher itself wrote (no step's) is the render's as well.
        graph["made"][FRAMES[0]] = {"step": None, "inputs": []}
        self.assertEqual(encode.plan(graph, FILM, kinds)["pictures"], FRAMES)

    def test_a_film_that_was_written_from_no_picture_of_the_render_has_no_pictures(self):
        clips = written(step(0, ["src/a.c"], ["out/a.mp4"]), step(1, ["out/a.mp4", "out/list.txt", "art/title.png"], [FILM]))
        self.assertEqual(encode.plan(clips, FILM, kinds), {"why": "no_pictures"})
        # A step that draws and encodes in one: the pictures it read are its own, and nothing was measured before it.
        one = written(step(0, ["src/scene.c", *FRAMES], [*FRAMES, FILM]))
        self.assertEqual(encode.plan(one, FILM, kinds), {"why": "no_pictures"})
        # What is no picture any more when the render has ended (``kind``) is none.
        self.assertEqual(encode.plan(drawn(), FILM, lambda path: None), {"why": "no_pictures"})

    def test_a_render_without_a_trace_or_with_one_that_does_not_show_everything_has_no_plan(self):
        self.assertEqual(encode.plan(None, FILM, kinds), {"why": "no_trace"})
        self.assertEqual(encode.plan({}, FILM, kinds), {"why": "no_trace"})
        # A trace that did not follow everything says which kinds with the reason (who says why reads them).
        for unseen in (["io_uring"], ["orphans"], ["chroot", "mount"], ["mount", "chroot"]):
            self.assertEqual(encode.plan({**drawn(), "unseen": unseen}, FILM, kinds), {"why": "no_trace", "unseen": sorted(unseen)})
        self.assertEqual(encode.plan({**drawn(), "unseen": []}, FILM, kinds)["pictures"], FRAMES)  # (one that followed all)

    def test_a_film_that_no_one_step_wrote_has_no_encoder_command(self):
        graph = drawn()
        # The launcher itself wrote it; nothing wrote it; two steps wrote it.
        launcher = copy.deepcopy(graph)
        launcher["steps"][2]["writes"] = []
        launcher["made"][FILM] = {"step": None, "inputs": FRAMES}
        self.assertEqual(encode.plan(launcher, FILM, kinds), {"why": "no_encoder_command"})
        self.assertEqual(encode.plan(drawn(), "out/other.mp4", kinds), {"why": "no_encoder_command"})
        twice = copy.deepcopy(graph)
        twice["steps"].append(step(3, [FILM], [FILM], runs=[run(["./faststart", FILM])]))
        twice["made"][FILM] = {"step": 3, "inputs": [FILM]}
        self.assertEqual(encode.plan(twice, FILM, kinds), {"why": "no_encoder_command"})

    def test_a_step_that_is_not_one_command_started_again_as_recorded_has_no_encoder_command(self):
        null, outside = {"kind": "null"}, {"kind": "outside"}
        for why, more in {
                "it cannot be run again on its own": {"replayable": False, "why": "A command of this step read words ..."},
                "two commands joined by a pipe": {"runs": [run(["./scene"], stdout=0), run(stdin=0)], "channels": [{"kind": "pipe"}]},
                "two commands": {"runs": [run(), run(["./tag", FILM])]},
                "its output is a file of the tree": {"runs": [run(stdout=0)],
                                                     "channels": [{"kind": "file", "path": "out/log.txt", "mode": "truncate"}]},
                "its input is a file of the tree": {"runs": [run(stdin=0)],
                                                    "channels": [{"kind": "file", "path": "out/list.txt", "mode": "read"}]},
                "a pipe on its error stream": {"runs": [run(stderr=0)], "channels": [{"kind": "pipe"}]},
                "it failed": {"runs": [run(exit=1)]},
                "a signal ended it": {"runs": [run(exit=None)]},
                "its directory is not known": {"runs": [run(cwd=None)]},
                "it has no words": {"runs": [run(argv=[])]},
                "a placeholder of a declared command in an argument": {"runs": [run([*ENCODER[:-1], "-threads", "{cpus}", FILM])]},
                "a variable's placeholder in an argument": {"runs": [run([*ENCODER[:-1], "-metadata", "by={env:USER}", FILM])]},
        }.items():
            self.assertEqual(encode.plan(drawn(**more), FILM, kinds), {"why": "no_encoder_command"}, why)
        # A stream that is no file and no pipe of the tree keeps the step a command: the null device, a file outside.
        found = encode.plan(drawn(runs=[run(stdin=0, stderr=1)], channels=[null, outside]), FILM, kinds)
        self.assertEqual((found["step"], found["channels"], found["runs"][0]["stdin"], found["runs"][0]["stderr"]),
                         (2, [null, outside], 0, 1))
        # A graph that does not say which variables a step was given, and a step that reads the film it writes.
        self.assertEqual(encode.plan({**drawn(), "environment": False}, FILM, kinds), {"why": "no_encoder_command"})
        again = drawn()
        again["steps"][2]["reads"].append(FILM)
        self.assertEqual(encode.plan(again, FILM, kinds), {"why": "no_encoder_command"})
        self.assertEqual(set(encode.WHYS), {"no_trace", "no_encoder_command", "no_pictures", "pictures_removed",
                                            "pictures_outside", "film_joined", "input_from_pictures"})
        self.assertLess(set(encode.WHYS), set(product_contract.WHYS))  # each has its words where a reason is said


class DigestTests(unittest.TestCase):
    def test_the_bytes_of_regular_files_of_the_tree_and_none_for_everything_else(self):
        with tempfile.TemporaryDirectory() as directory:
            tree, elsewhere = Path(directory) / "tree", Path(directory) / "elsewhere"
            (tree / "out" / "frames").mkdir(parents=True)
            elsewhere.mkdir()
            (tree / "out" / "frames" / "frame-0.png").write_bytes(b"a picture")
            (elsewhere / "frame-1.png").write_bytes(b"another")
            (tree / "out" / "frames" / "frame-1.png").symlink_to(elsewhere / "frame-1.png")  # a link
            (tree / "out" / "frames" / "frame-2.png").symlink_to("frame-0.png")              # a link inside the tree
            (tree / "linked").symlink_to(elsewhere)                                           # a directory that is a link
            (tree / "out" / "inside").symlink_to("frames")
            names = ["out/frames/frame-0.png", "out/frames/frame-1.png", "out/frames/frame-2.png", "out/frames/frame-3.png",
                     "linked/frame-1.png", "out/inside/frame-0.png", "out/frames", "../elsewhere/frame-1.png",
                     str(elsewhere / "frame-1.png")]
            found = encode.digests(tree, names)
            self.assertEqual(list(found), names)
            self.assertEqual(found.pop("out/frames/frame-0.png"), hashlib.sha256(b"a picture").hexdigest())
            self.assertEqual(set(found.values()), {None}, found)
            # The same on a system that cannot refuse a link as it opens a file: no link is read through.
            with patch.object(os, "O_NOFOLLOW", 0):
                unrefused = encode.digests(tree, names)
            self.assertEqual(unrefused, {**dict.fromkeys(names), names[0]: hashlib.sha256(b"a picture").hexdigest()})
            self.assertEqual(encode.digests(tree, []), {})
            if os.geteuid():  # (the superuser looks into every directory)
                # A file in a directory the render closed is no file of the tree: it is the render that lacks it,
                # and neither look ends in an error, which would be read as the machine's and refuse nothing.
                closed = tree / "out" / "frames"
                closed.chmod(0)
                try:
                    self.assertEqual(encode.digests(tree, names[:1]), {names[0]: None})
                    self.assertIsNone(runs._stands(tree, names[0]))
                finally:
                    closed.chmod(0o700)
                self.assertEqual(runs._stands(tree, names[0]), tree / names[0])
            if hasattr(os, "mkfifo"):
                # A named pipe is no file: nothing waits there for a writer (a candidate's tree is not trusted).
                pipe, answers = tree / "out" / "frames" / "frame-4.png", []
                os.mkfifo(pipe)
                reader = threading.Thread(target=lambda: answers.append(encode.digests(tree, ["out/frames/frame-4.png"])),
                                          daemon=True)
                reader.start()
                reader.join(10)
                try:
                    self.assertEqual(answers, [{"out/frames/frame-4.png": None}])
                finally:
                    try:  # (a reader that does wait is let go)
                        os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))
                    except OSError:
                        pass


def git(root, *arguments):
    return render_tests.git(root, *arguments)


class StartTests(unittest.TestCase):
    """What a planned step is started with, on a tree and a block written here: no render, no encoder."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tree = Path(self.temporary.name).resolve() / "tree"
        (self.tree / "sub").mkdir(parents=True)
        (self.tree / "out").mkdir()
        self.stage = self.tree.parent / "stage"  # beside the tree, as a batch has it: nothing stands there
        render_tests.unconfined_where_no_sandbox(self)
        self.block = {"kind": "video", "build": [], "env": {"FFMPEG": "/opt/ffmpeg", "SHARED": "block"},
                      "commands": [{"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": [FILM], "cpus": 2,
                                    "gpus": 0, "timeout": 90, "env": {"OWN": "command"}}]}

    def plan(self, argv, cwd=".", **more):
        return {"step": 4, "cwd": cwd, "runs": [{key: value for key, value in run(argv, cwd=cwd, **more).items() if key != "after"}],
                "channels": [], "pictures": FRAMES, "inputs": [SOUND]}

    def again(self, plan, **more):
        try:
            return encode.again(self.tree, self.block, self.block["commands"][0], plan, FILM,
                                **{"stage": self.stage, "deadline": time.monotonic() + 120, "tools": None, **more})
        finally:
            self.assertFalse(os.path.lexists(more.get("stage", self.stage)))  # the stage is gone, however it ended

    def shell(self, line, **more):
        return self.plan(["sh", "-c", line], program="/bin/sh", **more)

    def test_the_step_runs_in_its_directory_with_its_variables_over_the_blocks_and_under_its_name(self):
        plan = self.shell('echo "$PWD|$0|$SHARED|$OWN|$STEP|$PLACE|${GONE-unset}|$FFMPEG|$CUDA_VISIBLE_DEVICES|"; exit 3',
                          cwd="sub", env={"set": {"SHARED": "step", "STEP": "its own", "PLACE": product_trace.ROOT + "/out:x"},
                                          "unset": ["GONE", "NEVER_THERE"]})
        plan["runs"][0]["argv"][0] = "render-shell"  # the name it was started under is not its file's
        with patch.dict(os.environ, {"GONE": "inherited"}):
            found = self.again(plan)
        self.assertEqual((found["status"], found["exit_code"]), ("failed", 3))
        said = found["output_tail"]["stdout"].strip().split("|")
        self.assertEqual(said[:2], [str(self.stage / "sub"), "render-shell"])  # a directory of the stage, made for it
        # The block's variables, the command's over them, the step's over both; a variable the step did not have
        # is gone; the stage's top stands where the trace's marker stood; no device where the command declares none.
        self.assertEqual(said[2:8], ["step", "command", "its own", str(self.stage) + "/out:x", "unset", "/opt/ffmpeg"])
        self.assertEqual(said[8], "")
        self.assertNotIn("fingerprint", found)

    def test_a_step_that_leaves_a_closed_directory_leaves_no_stage(self):
        # A stage that stayed would stand where the next run's is made, and a freeze, which runs the step more
        # than once, would end at the second run. The directories are opened to remove them; a file is not, for
        # it may be a second name of a file of the tree, whose mode is the tree's.
        (self.tree / SOUND).parent.mkdir(parents=True, exist_ok=True)
        (self.tree / SOUND).write_bytes(b"a sound")
        (self.tree / SOUND).chmod(0o640)
        for mode in ("500", "000"):
            with self.subTest(mode=mode):
                found = self.again(self.shell("mkdir -p left/inner/more && chmod %s left/inner left; exit 3" % mode))
                self.assertEqual((found["status"], found["exit_code"]), ("failed", 3))  # (``again`` saw the stage gone)
                self.assertEqual(((self.tree / SOUND).stat().st_mode & 0o777, (self.tree / SOUND).read_bytes()), (0o640, b"a sound"))

    @unittest.skipUnless(os.path.exists("/proc/self/status"), "the system does not say which signals a process ignores")
    def test_the_step_ignores_no_signal_that_a_command_does_not(self):
        # The interpreter that starts the step ignores a closed pipe for itself; the step's program must not
        # (an encoder that writes into a pipe whose reader has gone would never end).
        found = self.again(self.shell("grep SigIgn /proc/self/status; exit 3"))
        self.assertEqual(found["status"], "failed", found)
        ignored = int(found["output_tail"]["stdout"].split()[1], 16)
        self.assertFalse(ignored & (1 << (signal.SIGPIPE - 1)), found["output_tail"]["stdout"])

    def test_the_step_is_the_commands_own_check_with_the_steps_words_on_its_processors_under_its_limits(self):
        started = []

        def start(tree, command, made, limit=None, side=None, taken=None, gate="performance"):
            started.append((tree, command, made, limit, gate))
            return {"status": "failed", "exit_code": 1, "stdout": "", "stderr": "no encoder", "duration_seconds": 0.25}, [0, 1]

        plan = self.plan(["ffmpeg", "-i", product_trace.ROOT + "/out/frames/frame-%d.png", FILM], program="/usr/bin/ffmpeg",
                         env={"set": {"OMP_NUM_THREADS": "1"}, "unset": ["DISPLAY"]})
        command = {**self.block["commands"][0], "limits": {"memory_mb": 512}}
        with patch.object(commands, "started", side_effect=start):
            found = encode.again(self.tree, self.block, command, plan, FILM, stage=self.stage,
                                 limits={"processes": 64, "memory_mb": 4096}, deadline=time.monotonic() + 30, tools=None,
                                 name="candidate")
        self.assertEqual((found["status"], found["seconds"], found["cpus"], found["exit_code"], found["output_tail"]["stderr"]),
                         ("failed", 0.25, 2, 1, "no encoder"))
        (tree, given, made, limit, gate), = started
        own = runs.check(self.block, command)
        self.assertEqual(tree, self.stage)  # the step's tree is the stage, not the tree whose pictures it encodes
        # The command, for its processors and its limits: each limit it does not name is the render's.
        self.assertEqual(given, {**command, "limits": {"processes": 64, "memory_mb": 512}})
        self.assertEqual((gate, made["timeout"], made["compare"], made.get("network"), made.get("sandbox"), made.get("gpus")),
                         ("product", 90, "exit", own.get("network"), own.get("sandbox"), own.get("gpus")))
        self.assertLessEqual(limit, 30)
        self.assertNotIn("_writable", made)  # nothing outside the tree that a command is not given
        self.assertEqual(set(made) - set(own), {"_tree_side"})
        self.assertEqual(made["_tree_side"], "candidate")
        self.assertEqual(made["env"], {**own["env"], "OMP_NUM_THREADS": "1"})
        self.assertEqual(made["name"], "product-encoder-film")
        # The words: a line of the verifier's interpreter, which loads nothing of the tree or of the environment,
        # then the directory, the variables to drop, the program's name and file, its arguments.
        words = made["argv"]
        self.assertEqual(words[:4], [sys.executable, "-I", "-S", "-c"])
        self.assertEqual(words[5:], [str(self.stage), "1", "DISPLAY", "ffmpeg", "/usr/bin/ffmpeg", "-i",
                                     str(self.stage) + "/out/frames/frame-%d.png", FILM])

    def test_the_render_s_film_stays_in_the_tree_and_the_step_s_is_read_from_the_stage(self):
        (self.tree / FILM).write_bytes(b"the film of the render")
        (self.tree / "out" / "kept.txt").write_text("kept")
        # The step finds nothing at the output (the render's film is no file of the stage), and the tree is not changed.
        found = self.again(self.shell("test -e %s && echo there; echo more > out/more.txt; exit 0" % FILM))
        self.assertEqual((found["status"], found["why"], found["output_tail"]["stdout"]), ("output_missing", "not_made", ""))
        self.assertEqual((self.tree / FILM).read_bytes(), b"the film of the render")
        self.assertEqual(sorted(path.name for path in (self.tree / "out").iterdir()), [Path(FILM).name, "kept.txt"])
        # What the step leaves there must be a regular file of the stage that decodes.
        found = self.again(self.shell("echo no film > %s" % FILM))
        self.assertEqual((found["status"], found["why"]), ("output_missing", "not_decodable"))
        found = self.again(self.shell("ln -s kept.txt %s" % FILM))
        self.assertEqual((found["status"], found["why"]), ("output_missing", "not_a_file"))
        self.assertEqual((self.tree / FILM).read_bytes(), b"the film of the render")

    def test_the_stage_holds_the_plan_s_files_as_the_tree_has_them_and_nothing_else_of_the_tree(self):
        for name, data in {"out/frames/frame-0.png": b"zero", "out/frames/frame-1.png": b"one", "out/frames/frame-2.png": b"two",
                           "out/frames/a-100.png": b"one more under the pattern", SOUND: b"the sound",
                           "tools/encode.py": b"the script", "tools/subprocess.py": b"a module the original lacks",
                           "sub/Makefile": b"beside the step"}.items():
            (self.tree / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tree / name).write_bytes(data)
        (self.tree / "tools" / "encode.py").chmod(0o750)
        (self.tree / "out" / "frames" / "frame-10.png").symlink_to("a-100.png")          # a link is no file of the plan's
        (self.tree / "linked").symlink_to(self.tree / "out" / "frames")                   # ... nor is a file behind one
        plan = self.shell("find .. -mindepth 1 | LC_ALL=C sort; cat ../out/frames/frame-1.png; "
                          "stat -c ' %a %h' ../tools/encode.py; exit 3", cwd="sub")
        plan.update(pictures=FRAMES, inputs=[SOUND, "tools/encode.py", "linked/frame-0.png", "tools/gone.py"])
        real = encode._staged

        def copied(*arguments):  # a file system that gives a file no second name
            with patch.object(os, "link", side_effect=OSError("no second name here")):
                return real(*arguments)

        for names in (2, 1):  # the same file under a second name, or a copy with its mode where there is none
            with self.subTest(names=names), patch.object(encode, "_staged", side_effect=real if names == 2 else copied):
                found = self.again(plan)
                self.assertEqual((found["status"], found["exit_code"]), ("failed", 3), found)
                self.assertEqual(found["output_tail"]["stdout"].splitlines(), [
                    "../out", "../out/frames", "../out/frames/frame-0.png", "../out/frames/frame-1.png", "../out/frames/frame-2.png",
                    "../out/score.wav", "../sub", "../tools", "../tools/encode.py", "one 750 %d" % names])
        self.assertEqual((self.tree / "out" / "frames" / "frame-1.png").read_bytes(), b"one")

    def kept_original(self):
        """An original's tree beside the candidate's (``self.tree``), whose sound and script are kept as a
        freeze keeps them: (the original's tree, the plan, the kept copies by path, the digests that were
        recorded of them, their modes as the freeze says them)."""
        original = self.tree.parent / "original"
        for tree, whose in ((original, b"the original's"), (self.tree, b"the candidate's")):
            for name, data in {SOUND: whose + b" sound", "tools/encode.py": whose + b" script"}.items():
                (tree / name).parent.mkdir(parents=True, exist_ok=True)
                (tree / name).write_bytes(data)
        (original / "tools" / "encode.py").chmod(0o750)
        (self.tree / "out" / "frames").mkdir()
        (self.tree / "out" / "frames" / "frame-0.png").write_bytes(b"the candidate's picture")
        plan = self.shell("cat ../out/score.wav ../tools/encode.py ../out/frames/frame-0.png; stat -c ' %a %h' ../tools/encode.py; "
                          "echo more >> ../out/score.wav; exit 3", cwd="sub")
        plan.update(pictures=FRAMES[:1], inputs=[SOUND, "tools/encode.py"])
        recorded, directory = encode.digests(original, plan["inputs"]), self.tree.parent / "kept" / encode.kept(FILM)
        modes = encode.keep(original, plan, recorded, directory)
        return original, plan, encode.copies(directory, plan), recorded, modes

    def test_the_other_files_a_step_read_are_kept_as_copies_with_their_modes_beside_the_render_s_kept_files(self):
        original, plan, copies, recorded, modes = self.kept_original()
        directory = self.tree.parent / "kept" / encode.kept(FILM)
        # Named beside the output's pack, under the one name that the block's rule keeps every output's path out
        # of: another directory for another output, a file for each path in the plan's order.
        self.assertRegex(encode.kept(FILM), r"\A@pictures/[0-9a-f]{16}\.inputs\Z")
        self.assertEqual(encode.kept(FILM), product_visual.kept_name(FILM)[:-len(".nut")] + ".inputs")
        self.assertFalse(product_contract.is_output_path(encode.kept(FILM) + "/0"))
        self.assertNotEqual(encode.kept(FILM), encode.kept("out/other.mp4"))
        self.assertEqual(copies, {SOUND: str(directory / "0"), "tools/encode.py": str(directory / "1")})
        # What the freeze says of them: the mode of each copy, which is the file's own.
        self.assertEqual(modes, {SOUND: (original / SOUND).stat().st_mode & 0o7777, "tools/encode.py": 0o750})
        self.assertEqual(sorted(path.name for path in directory.iterdir()), ["0", "1"])
        self.assertEqual({name: commands._digest(copy) for name, copy in copies.items()}, recorded)
        self.assertEqual(Path(copies["tools/encode.py"]).stat().st_mode & 0o777, 0o750)  # a script that is started
        self.assertEqual([Path(copy).stat().st_nlink for copy in copies.values()], [1, 1])  # no second name of the tree's
        # Nothing is kept of a file that is not what was recorded of it: other bytes, a link, no file.
        (original / "linked.wav").symlink_to(original / SOUND)
        for number, (name, digest) in enumerate(((SOUND, "0" * 64), ("linked.wav", recorded[SOUND]), ("gone.wav", None))):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "not the bytes that were recorded"):
                encode.keep(original, {"inputs": [name]}, {name: digest}, self.tree.parent / ("refused-%d" % number))

    def test_kept_copies_are_held_to_the_bytes_and_the_modes_that_were_recorded_of_them(self):
        original, plan, copies, recorded, modes = self.kept_original()
        encode.held(copies, recorded, modes)  # as they were kept
        encode.held({}, {}, {})               # a step that read nothing beside its pictures
        sound, script = Path(copies[SOUND]), Path(copies["tools/encode.py"])
        elsewhere = self.tree.parent / "elsewhere.wav"
        elsewhere.write_bytes(sound.read_bytes())
        link = self.tree.parent / "link.wav"
        link.symlink_to(sound)
        for why, given in (
                ("another mode", (copies, recorded, {**modes, "tools/encode.py": 0o640})),
                ("no mode on record", (copies, recorded, None)),
                ("a mode too few", (copies, recorded, {SOUND: modes[SOUND]})),
                ("a copy too few", ({SOUND: copies[SOUND]}, recorded, modes)),
                ("a copy too many", ({**copies, "out/list.txt": copies[SOUND]}, recorded, modes)),
                ("another digest", (copies, {**recorded, SOUND: "0" * 64}, modes)),
                ("a link to the copy", ({**copies, SOUND: str(link)}, recorded, modes)),
                ("a directory", ({**copies, SOUND: str(self.tree.parent)}, recorded, modes)),
                ("no file", ({**copies, SOUND: str(self.tree.parent / "none.wav")}, recorded, modes))):
            with self.subTest(why), self.assertRaisesRegex(ValueError, "not what the reference recorded of them"):
                encode.held(*given)
        # What is no regular file is not opened (a pipe would hold the comparison until someone wrote into it).
        pipe = self.tree.parent / "pipe.wav"
        os.mkfifo(pipe)
        pipe.chmod(modes[SOUND])
        with patch.object(commands, "_digest", side_effect=AssertionError("opened")), \
                self.assertRaisesRegex(ValueError, "not what the reference recorded of them"):
            encode.held({SOUND: str(pipe)}, {SOUND: recorded[SOUND]}, {SOUND: modes[SOUND]})
        # The same bytes at another place are the recorded file: where a copy lies is the caller's to say.
        elsewhere.chmod(modes[SOUND])
        encode.held({**copies, SOUND: str(elsewhere)}, recorded, modes)
        # A copy whose mode was changed after the freeze (the script cannot be started any more), or whose bytes were.
        script.chmod(0o640)
        with self.assertRaisesRegex(ValueError, "not what the reference recorded of them"):
            encode.held(copies, recorded, modes)
        script.chmod(0o750)
        encode.held(copies, recorded, modes)
        sound.write_bytes(sound.read_bytes() + b"\0")
        with self.assertRaisesRegex(ValueError, "not what the reference recorded of them"):
            encode.held(copies, recorded, modes)

    def test_the_step_is_run_with_copies_of_the_kept_files_whatever_the_tree_holds_at_their_paths(self):
        original, plan, copies, recorded, modes = self.kept_original()
        found = self.again(plan, inputs=copies)
        # The ORIGINAL's sound and script, with the script's mode, each under ONE name (a copy, also where the file
        # system gives second names), and the candidate's own picture.
        self.assertEqual((found["status"], found["exit_code"]), ("failed", 3), found)
        self.assertEqual(found["output_tail"]["stdout"],
                         "the original's soundthe original's scriptthe candidate's picture 750 1\n")
        # The step wrote into the sound it read: into its own copy. The kept file is what was recorded, for every
        # later run, and the candidate's tree holds what it held.
        self.assertEqual({name: commands._digest(copy) for name, copy in copies.items()}, recorded)
        self.assertEqual((self.tree / SOUND).read_bytes(), b"the candidate's sound")
        self.assertEqual(self.again(plan, inputs=copies)["output_tail"]["stdout"], found["output_tail"]["stdout"])
        # A kept file that is a link, a directory, not there or not named: the step is not run without it (it
        # would fail, and that would be told as the candidate's failure), and no stage is made.
        elsewhere = self.tree.parent / "elsewhere.wav"
        elsewhere.write_bytes(b"from elsewhere")
        (self.tree.parent / "link.wav").symlink_to(elsewhere)
        for lacking in ({**copies, SOUND: str(self.tree.parent / "link.wav")}, {**copies, SOUND: str(self.tree.parent / "none.wav")},
                        {**copies, SOUND: str(self.tree.parent)}, {"tools/encode.py": copies["tools/encode.py"]}):
            with self.subTest(sound=lacking.get(SOUND)), patch.object(encode.os, "mkdir", side_effect=AssertionError("made")), \
                    self.assertRaisesRegex(ValueError, "a kept file of the encoder step is not there"):
                self.again(plan, inputs=lacking)
        # A reference that kept none: the files are the tree's own, the candidate's.
        self.assertEqual(self.again(plan)["output_tail"]["stdout"].split(" 6")[0],
                         "the candidate's soundthe candidate's scriptthe candidate's picture")

    def test_a_kept_file_that_goes_while_the_stage_is_made_is_not_left_out_of_the_stage(self):
        original, plan, copies, recorded, modes = self.kept_original()
        real = os.mkdir

        def made(path, *arguments, **more):  # the stage is made, and the kept sound goes
            real(path, *arguments, **more)
            if os.path.exists(copies[SOUND]):
                os.unlink(copies[SOUND])

        # ``again`` looked at it just before. The step is not run without the file (it would fail, and that would be
        # told as the candidate's failure): an error, and the stage is gone.
        with patch.object(encode.os, "mkdir", side_effect=made), self.assertRaises(FileNotFoundError):
            self.again(plan, inputs=copies)
        self.assertFalse(os.path.exists(copies[SOUND]))

    def test_the_copies_in_a_stage_all_have_one_time_and_a_picture_keeps_its_own(self):
        original, plan, copies, recorded, modes = self.kept_original()
        picture, stage = self.tree / "out" / "frames" / "frame-0.png", self.tree.parent / "staged"
        os.utime(picture, ns=(10**18, 10**18))
        os.utime(copies[SOUND], ns=(10**18, 10**18))  # (kept long before the script was)
        stage.mkdir()
        moment = 1_700_000_000 * 10**9
        with patch.object(encode.time, "time_ns", return_value=moment):
            self.assertTrue(encode._staged(str(self.tree), str(stage), plan, FILM, copies))
        # Whatever times the kept files have and however long the copying took: one time, the staging's.
        self.assertEqual([(stage / name).stat().st_mtime_ns for name in plan["inputs"]], [moment, moment])
        # The picture is the tree's own file: its time is not touched, in the stage or in the tree.
        self.assertEqual((stage / plan["pictures"][0]).read_bytes(), b"the candidate's picture")
        self.assertNotEqual((stage / plan["pictures"][0]).stat().st_mtime_ns, moment)
        self.assertEqual(picture.stat().st_mtime_ns, 10**18)
        # Nor is a kept file's: it is what was recorded, with the time it had.
        self.assertEqual(Path(copies[SOUND]).stat().st_mtime_ns, 10**18)
        encode.held(copies, recorded, modes)

    def test_a_path_of_the_plan_that_leads_out_of_the_tree_or_stands_in_another_s_way_starts_nothing(self):
        (self.tree.parent / "outside.png").write_bytes(b"outside")
        (self.tree / SOUND).write_bytes(b"the sound")
        with patch.object(commands, "started", side_effect=AssertionError("started")):
            for more in ({"pictures": ["../outside.png"]}, {"inputs": [str(self.tree.parent / "outside.png")]},
                         {"inputs": [""]}, {"cwd": "../outside"}, {"cwd": "/"},
                         {"cwd": SOUND}):  # (the last: a directory of the plan where a file of the plan is)
                with self.subTest(more):
                    plan = self.shell("exit 0", cwd=more.get("cwd", "."))
                    plan.update({key: value for key, value in more.items() if key != "cwd"})
                    found = self.again(plan)
                    self.assertEqual((found["status"], found["why"], found["seconds"]), ("failed", "directory", 0.0))
            self.assertFalse((self.tree.parent / "outside").exists())  # nothing was made beside the stage either
            found = encode.again(self.tree, self.block, self.block["commands"][0], self.shell("exit 0"), "../film.mp4",
                                 stage=self.stage, deadline=time.monotonic() + 30, tools=None)
            self.assertEqual((found["status"], found["why"], self.stage.exists()), ("failed", "directory", False))

    def test_a_stage_at_which_something_stands_is_refused_and_what_stands_there_stays(self):
        with patch.object(commands, "started", side_effect=AssertionError("started")):
            self.stage.mkdir()
            (self.stage / "another's").write_text("kept")
            with self.assertRaises(FileExistsError):
                encode.again(self.tree, self.block, self.block["commands"][0], self.shell("exit 0"), FILM, stage=self.stage,
                             deadline=time.monotonic() + 30, tools=None)
            self.assertEqual((self.stage / "another's").read_text(), "kept")
            link = self.tree.parent / "a-link"
            link.symlink_to(self.tree.parent / "nowhere")  # also a link that leads nowhere
            with self.assertRaises(FileExistsError):
                encode.again(self.tree, self.block, self.block["commands"][0], self.shell("exit 0"), FILM, stage=link,
                             deadline=time.monotonic() + 30, tools=None)
            self.assertTrue(link.is_symlink())
            self.assertFalse((self.tree.parent / "nowhere").exists())

    def test_the_stage_is_gone_however_the_step_ended(self):
        (self.tree / SOUND).write_bytes(b"the sound")
        self.block["commands"][0]["timeout"] = 2
        for line, status in (("echo left > out/left.txt; exit 3", "failed"), ("echo left > left.txt; sleep 30", "timed_out"),
                             ("exit 0", "output_missing")):
            with self.subTest(line):
                self.assertEqual(self.again(self.shell(line))["status"], status)  # (``again`` here looks for the stage)
        with patch.object(commands, "started", side_effect=RuntimeError("the verifier's own")):
            with self.assertRaisesRegex(RuntimeError, "the verifier's own"):
                self.again(self.shell("exit 0"))
        self.assertEqual((self.tree / SOUND).read_bytes(), b"the sound")  # a second name that went takes nothing from the tree

    def test_the_step_s_directory_is_one_the_verifier_made_whatever_the_tree_has_there(self):
        outside = self.tree.parent / "outside"
        outside.mkdir()
        (outside / "found.txt").write_text("what a link leads to")
        (self.tree / "away").symlink_to(outside)                 # a link out of the tree
        (self.tree / "within").symlink_to(self.tree / "out")     # a link to another directory of the tree
        (self.tree / "out" / "found.txt").write_text("another directory's")
        (self.tree / "file").write_text("no directory")
        for cwd in ("gone", "away", "within", "file", "sub"):
            found = self.again(self.shell("pwd -P; ls -A; exit 3", cwd=cwd))
            self.assertEqual((found["status"], found["exit_code"]), ("failed", 3), cwd)
            self.assertEqual(found["output_tail"]["stdout"], str(self.stage / cwd) + "\n", cwd)  # ... and empty

    def test_a_step_that_runs_out_of_the_batchs_time_or_its_own_says_which(self):
        with patch.object(commands, "started", side_effect=AssertionError("started")):
            found = self.again(self.shell("exit 0"), deadline=time.monotonic() - 1)
        self.assertEqual((found["status"], found["reason"]), ("timed_out", "budget_exhausted"))
        found = self.again(self.shell("sleep 30"), deadline=time.monotonic() + 2)
        self.assertEqual((found["status"], found["reason"]), ("timed_out", "budget_exhausted"))
        self.block["commands"][0]["timeout"] = 1
        found = self.again(self.shell("sleep 30"))
        self.assertEqual((found["status"], found.get("reason")), ("timed_out", None))

    def test_a_step_that_passed_a_limit_or_could_not_be_started_says_so(self):
        over = {"status": "limit_exceeded", "exit_code": None, "stdout": "", "stderr": "", "duration_seconds": 1.5,
                "limit": {"kind": "memory", "allowed": 1, "seen": 2}}
        with patch.object(commands, "started", return_value=(over, None)):
            found = self.again(self.shell("exit 0"))
        self.assertEqual((found["status"], found["limit"], found.get("reason"), found["seconds"]),
                         ("failed", over["limit"], None, 1.5))
        # A start that failed is the verifier's own (the words begin with its interpreter): nothing is said of the tree.
        unstarted = {"status": "execution_failed", "exit_code": None, "error": "FileNotFoundError: no interpreter"}
        with patch.object(commands, "started", return_value=(unstarted, None)):
            found = self.again(self.shell("exit 0"))
        self.assertEqual((found["status"], found["reason"], found["error"]),
                         ("failed", "verifier_failed", "FileNotFoundError: no interpreter"))
        # The step's own program that is not there any more is the tree's: the step failed.
        found = self.again(self.plan(["encoder"], program=product_trace.ROOT + "/tools/encoder"))
        self.assertEqual((found["status"], found["exit_code"], found.get("reason")), ("failed", 127, None))
        self.assertIn("could not be started", found["output_tail"]["stderr"])
        # Where it is there, it is what is started: the tree's top stands where the trace's marker stood.
        tool = self.tree / "tools" / "encoder"
        tool.parent.mkdir()
        tool.write_text("#!/bin/sh\nexit 5\n")
        tool.chmod(0o755)
        self.assertEqual(self.again(self.plan(["encoder"], program=product_trace.ROOT + "/tools/encoder"))["exit_code"], 127)
        plan = self.plan(["encoder"], program=product_trace.ROOT + "/tools/encoder")
        plan["inputs"] = [SOUND, "tools/encoder"]  # (what a step started is an input of the plan: only so is it on the stage)
        found = self.again(plan)
        self.assertEqual((found["status"], found["exit_code"]), ("failed", 5))

    def test_a_film_that_is_not_read_in_time_is_the_batchs_end_or_no_output(self):
        unread, asked = ({}, {}, [{"path": FILM, "why": "not_read_in_time"}]), []

        def outputs(tree, command, tools, keep, until):
            asked.append((command["outputs"], keep, until))
            return unread

        with patch.object(runs, "_outputs", side_effect=outputs):
            end = time.monotonic() + 60  # sooner than a command's outputs are given (FINGERPRINT_SECONDS)
            found = self.again(self.shell("exit 0"), deadline=end)
            self.assertEqual((found["status"], found["reason"]), ("timed_out", "budget_exhausted"))
            self.assertEqual(asked.pop(), ([FILM], None, end))  # read by the batch's end at the latest; nothing is kept
            found = self.again(self.shell("exit 0"), deadline=time.monotonic() + 2 * runs.FINGERPRINT_SECONDS)
            self.assertEqual((found["status"], found["why"]), ("output_missing", "not_read_in_time"))
            self.assertLess(asked.pop()[2], time.monotonic() + runs.FINGERPRINT_SECONDS + 1)

    def test_a_step_that_wrote_a_film_is_answered_with_its_fingerprint_and_its_bytes(self):
        read = ({FILM: {"digest": "of the frames"}}, {FILM: {"sha256": "of the bytes", "bytes": 9}}, [])
        with patch.object(runs, "_outputs", return_value=read):
            found = self.again(self.shell("exit 0"))
        self.assertEqual({key: found.pop(key) for key in ("status", "fingerprint", "sha256", "bytes", "exit_code")},
                         {"status": "encoded", "fingerprint": {"digest": "of the frames"}, "sha256": "of the bytes",
                          "bytes": 9, "exit_code": 0})
        self.assertEqual(set(found), {"seconds", "cpus"})  # nothing of a step that did not pass
        self.assertIn("encoded", encode.STATUSES)

    def test_without_a_usable_sandbox_program_the_step_is_not_run(self):
        (self.tree / FILM).write_bytes(b"the film of the render")
        with patch.object(runs, "sandbox", render_tests.SANDBOX_FUNCTION), patch.object(check_sandbox, "program", return_value=None):
            with self.assertRaisesRegex(runs.SandboxMissing, "run confined or not at all"):
                self.again(self.shell("echo ran > out/ran"))
        self.assertFalse((self.tree / "out" / "ran").exists())
        self.assertFalse(self.stage.exists())  # nothing was made either

    def test_a_run_the_sandbox_program_ended_is_started_again(self):
        ran = []

        def start(tree, command, made, limit=None, side=None, taken=None, gate="performance"):
            ran.append(made["name"])
            return {"status": "failed", "exit_code": 1, "stdout": "", "stderr": "bwrap: Can't create file at /x: No such file",
                    "duration_seconds": 0.1}, None

        with patch.object(commands, "started", side_effect=start):
            found = self.again(self.shell("exit 0"))
        self.assertEqual((found["status"], found["reason"], len(ran)), ("failed", "verifier_failed", runs.SANDBOX_TRIES))

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_the_step_is_confined_as_a_command_is(self):
        kept = self.tree.parent / "kept"
        kept.mkdir()
        (kept / "film.mp4").write_bytes(b"the reference")
        beside = self.tree.parent / "beside"
        real, made = check_sandbox.confine, []

        def confine(root, check, env, writable=(), borrowed=None):
            found = real(root, check, env, writable, borrowed)
            made.append((found[0], list(writable)))
            return found

        line = ('echo "home $HOME"; test -n "$(ls -A %s 2>/dev/null)" && echo reached; touch %s 2>/dev/null; '
                'touch out/inside && echo tree; exit 3' % (kept, beside))
        with patch.object(check_sandbox, "confine", side_effect=confine):
            found = self.again(self.shell(line), hide=[kept])
            self.assertEqual((found["status"], found["output_tail"]["stdout"]), ("failed", "home /tmp/home\ntree\n"))
            (command, writable), = made
            self.assertEqual(writable, [])
            self.assertIn("--unshare-net", command)  # no network
            # It writes its stage and the temporary directory of its own, as a command its tree, and nothing else.
            self.assertEqual({command[index + 2] for index, word in enumerate(command) if word == "--bind"},
                             {"/tmp", str(self.stage)})
            covered = {command[index + 1] for index, word in enumerate(command) if word == "--tmpfs"}
            self.assertIn(str(kept), covered)
            self.assertIn(str(self.tree), covered)  # the tree whose pictures it encodes is no place of the step's
            # Without ``hide`` nothing more is covered than for any command of this process.
            made.clear()
            self.again(self.shell("exit 3"))
            covered = {made[0][0][index + 1] for index, word in enumerate(made[0][0]) if word == "--tmpfs"}
            self.assertNotIn(str(kept), covered)
            self.assertIn(str(self.tree), covered)
            # (A stage inside the tree could not be reached below a hidden tree: the tree is then not hidden.)
            made.clear()
            self.again(self.shell("exit 3"), stage=self.tree / "stage")
            self.assertNotIn(str(self.tree), {made[0][0][index + 1] for index, word in enumerate(made[0][0]) if word == "--tmpfs"})
            # What the context it is called from keeps private stays hidden, and what ``hide`` names beside it.
            made.clear()
            other = self.tree.parent / "other"
            other.mkdir()
            with confinement.keeping([str(kept)]):
                self.again(self.shell("exit 3"), hide=[other])
            covered = {made[0][0][index + 1] for index, word in enumerate(made[0][0]) if word == "--tmpfs"}
            self.assertTrue({str(kept), str(other)} <= covered, covered)
        self.assertFalse(beside.exists())
        self.assertEqual(confinement.private(), confinement.private())  # (the context is left as it was)


@unittest.skipIf(MISSING, MISSING)
class Encoding(unittest.TestCase):
    """The pictures project, committed and rendered once under the trace; each candidate in an export of its own."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        pictures.project(cls.root)
        cls.head = pictures.head(cls.root)
        render_tests.unconfined_where_no_sandbox(cls)
        cls.tools = product_video.tools()
        cls.block = pictures.block()
        cls.tree, cls.answer = cls.render(cls.head, trace=True)
        cls.record = cls.answer["commands"]["film"]
        cls.traced = cls.record["status"] == "rendered" and cls.record.get("trace") == "strace"
        cls.plan = encode.plan(cls.record["graph"], FILM, cls.kind(cls.tree)) if cls.traced else None

    @classmethod
    def export(cls, commit):
        directory = Path(tempfile.mkdtemp(dir=cls.top))
        tree, reason, error = runs.side(directory, cls.root, commit, time.monotonic() + 120)
        assert reason is None, error
        return tree

    @classmethod
    def render(cls, commit, block=None, **more):
        tree = cls.export(commit)
        return tree, runs.render(tree, block or cls.block, ["film"], scratch=tree.parent / "scratch", tools=cls.tools, **more)

    @classmethod
    def kind(cls, tree):
        return lambda path: product_video.is_media(str(Path(tree) / path), cls.tools)

    def setUp(self):
        self.assertEqual(self.record["status"], "rendered", self.record)
        if not self.traced:
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))

    def candidate(self, variant):
        """The candidate ``variant`` of the pictures project, committed and rendered as a candidate is: (its
        tree, its render's record)."""
        git(self.root, "checkout", "-q", "-b", variant, self.head)
        try:
            for name, text in pictures.files(variant).items():
                (self.root / name).write_text(text)
            git(self.root, "commit", "-q", "-a", "-m", variant)
            commit = git(self.root, "rev-parse", "HEAD")
        finally:
            git(self.root, "checkout", "-q", "-f", "main")
        tree, answer = self.render(commit, original=self.answer["tree"])
        record = answer["commands"]["film"]
        self.assertEqual(record["status"], "rendered", record)
        return tree, record

    def again(self, tree, name="candidate", plan=None, block=None):
        block = block or self.block
        stage = Path(tree).parent / runs.ENCODER  # beside the export, as a batch has it
        try:
            return encode.again(tree, block, block["commands"][0], plan or self.plan, FILM, stage=stage,
                                deadline=time.monotonic() + 300, tools=self.tools, name=name)
        finally:
            self.assertFalse(os.path.lexists(stage))


class PicturesTests(Encoding):
    def test_the_plan_of_the_pictures_project_is_its_last_command_with_the_pictures_and_the_sound(self):
        graph, plan = self.record["graph"], self.plan
        wrote = next(step for step in graph["steps"] if FILM in step["writes"])
        self.assertEqual((plan["step"], plan["cwd"], len(plan["runs"]), plan["channels"]), (wrote["id"], ".", 1, []))
        self.assertEqual(plan["pictures"], pictures.PICTURES)  # frame-2 before frame-10
        self.assertEqual(plan["inputs"], [SOUND])
        planned = plan["runs"][0]
        self.assertEqual(planned["argv"][-1], FILM)
        self.assertIn("out/frames/frame-%d.png", planned["argv"])
        self.assertEqual((Path(planned["program"]).name, planned["exit"], planned["cwd"]), ("ffmpeg", 0, "."))
        self.assertEqual(json.loads(json.dumps(plan)), plan)
        self.assertNotIn(str(self.tree), json.dumps(plan))  # no path of this render's tree
        # The pictures were written by the two scenes' steps, each a scene program piped into an encoder of pictures.
        makers = {graph["made"][name]["step"] for name in pictures.PICTURES}
        self.assertEqual(len(makers), 2)
        self.assertNotIn(plan["step"], makers)

    def test_the_film_of_the_original_is_the_re_encode_of_its_own_pictures(self):
        film = self.record["outputs"][FILM]
        before = {name: (self.tree / name).read_bytes() for name in [*pictures.PICTURES, SOUND, FILM]}
        for _ in range(2):  # and it is so each time
            found = self.again(self.tree, name="original")
            self.assertEqual((found["status"], found["exit_code"], found["cpus"]), ("encoded", 0, 1), found)
            self.assertEqual(found["fingerprint"]["digest"], film["digest"])
            self.assertEqual({"sha256": found["sha256"], "bytes": found["bytes"]}, self.record["files"][FILM])  # the bytes too
            self.assertGreater(found["seconds"], 0)
            self.assertNotIn("output_tail", found)
        # The tree is as the render left it, its own film too: the step ran beside it.
        self.assertEqual({name: (self.tree / name).read_bytes() for name in before}, before)

    def test_a_candidate_that_changed_a_scene_renders_the_re_encode_of_its_own_pictures(self):
        tree, record = self.candidate("changed")
        self.assertNotEqual(record["outputs"][FILM]["digest"], self.record["outputs"][FILM]["digest"])
        changed = [name for name in pictures.PICTURES if (tree / name).read_bytes() != (self.tree / name).read_bytes()]
        self.assertTrue(changed)
        self.assertTrue(set(changed) <= set(pictures.PICTURES[:sample.SCENE]), changed)  # scene A's pictures alone
        self.assertEqual(encode.digests(tree, self.plan["inputs"]), encode.digests(self.tree, self.plan["inputs"]))
        found = self.again(tree)  # the ORIGINAL's recorded step, on the candidate's pictures
        self.assertEqual(found["status"], "encoded", found)
        self.assertEqual(found["fingerprint"]["digest"], record["outputs"][FILM]["digest"])
        self.assertEqual(found["sha256"], record["files"][FILM]["sha256"])

    def test_a_candidate_that_encodes_with_a_lower_quality_does_not(self):
        tree, record = self.candidate("lower_quality")
        # Its pictures are the original's, every one: measured at the pictures it is the original.
        self.assertEqual(encode.digests(tree, self.plan["pictures"]), encode.digests(self.tree, self.plan["pictures"]))
        self.assertNotEqual(record["outputs"][FILM]["digest"], self.record["outputs"][FILM]["digest"])
        found = self.again(tree)
        self.assertEqual(found["status"], "encoded", found)
        self.assertNotEqual(found["fingerprint"]["digest"], record["outputs"][FILM]["digest"])
        self.assertEqual(found["fingerprint"]["digest"], self.record["outputs"][FILM]["digest"])  # what it should have rendered
        # The candidate's own film still stands in its tree, as its render wrote it.
        self.assertEqual(commands._digest(str(tree / FILM)), record["files"][FILM]["sha256"])

    def test_a_candidate_that_encodes_other_pictures_than_it_leaves_does_not(self):
        tree, record = self.candidate("other_pictures")
        self.assertEqual(encode.digests(tree, self.plan["pictures"]), encode.digests(self.tree, self.plan["pictures"]))
        found = self.again(tree)
        self.assertEqual(found["status"], "encoded", found)
        self.assertNotEqual(found["fingerprint"]["digest"], record["outputs"][FILM]["digest"])
        self.assertEqual(found["fingerprint"]["digest"], self.record["outputs"][FILM]["digest"])

    def test_a_candidate_that_leaves_a_picture_out_lacks_it_and_its_film_is_not_the_re_encode(self):
        tree, record = self.candidate("one_missing")
        self.assertEqual(record["outputs"][FILM]["digest"], self.record["outputs"][FILM]["digest"])  # its film is the original's
        lacking = [name for name, digest in encode.digests(tree, self.plan["pictures"]).items() if digest is None]
        self.assertEqual(lacking, [pictures.MISSING_PICTURE])
        found = self.again(tree)
        self.assertNotEqual((found.get("fingerprint") or {}).get("digest"), record["outputs"][FILM]["digest"], found)

    def test_the_step_follows_the_processors_it_is_started_on(self):
        # An encoder that takes as many threads as it has processors (x264 does, unless it is told a number)
        # writes another film on other processors: so the step is started on the command's own, as the render was.
        # (At a size where the encoder can use several: 640 by 320.)
        if len(os.sched_getaffinity(0)) < 4:
            self.skipTest("fewer than four processors where this test runs")
        wide, root = "out/film-640.mp4", self.top / "threads"
        pictures.project(root, threads=None)
        directory = Path(tempfile.mkdtemp(dir=self.top))
        tree, reason, error = runs.side(directory, root, pictures.head(root), time.monotonic() + 120)
        self.assertIsNone(reason, error)
        four, one = (pictures.block(cpus=cpus, argv=["./render.sh", "640"], outputs=[wide]) for cpus in (4, 1))
        record = runs.render(tree, four, ["film"], scratch=directory / "scratch", tools=self.tools, trace=True)["commands"]["film"]
        self.assertEqual((record["status"], record["cpus"]), ("rendered", 4), record)
        plan = encode.plan(record["graph"], wide, self.kind(tree))
        self.assertNotIn("-threads", plan["runs"][0]["argv"])

        def again(block):
            return encode.again(tree, block, block["commands"][0], plan, wide, stage=directory / runs.ENCODER,
                                deadline=time.monotonic() + 300, tools=self.tools)

        same = again(four)
        self.assertEqual((same["status"], same["cpus"]), ("encoded", 4), same)
        self.assertEqual(same["fingerprint"]["digest"], record["outputs"][wide]["digest"])
        self.assertEqual(same["sha256"], record["files"][wide]["sha256"])
        other = again(one)
        self.assertEqual((other["status"], other["cpus"]), ("encoded", 1), other)
        self.assertNotEqual(other["sha256"], record["files"][wide]["sha256"])


@unittest.skipIf(sample.missing(), sample.missing())
class SampleFilmTests(unittest.TestCase):
    def test_the_sample_film_is_joined_of_clips_and_an_untraced_render_has_no_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            top = Path(directory).resolve()
            head = sample.project(top / "repository")
            render_tests.unconfined_where_no_sandbox(self)
            tools = product_video.tools()

            def render(trace):
                tree, reason, error = runs.side(Path(tempfile.mkdtemp(dir=top)), top / "repository", head, time.monotonic() + 120)
                self.assertIsNone(reason, error)
                record = runs.render(tree, render_tests.block(), ["film"], scratch=tree.parent / "scratch", tools=tools,
                                     trace=trace)["commands"]["film"]
                self.assertEqual(record["status"], "rendered", record)
                return record, lambda path: product_video.is_media(str(tree / path), tools)

            record, kind = render(False)
            self.assertEqual(encode.plan(record["graph"], FILM, kind), {"why": "no_trace"})
            record, kind = render(True)
            if record["trace"] != "strace":
                self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
            self.assertEqual(encode.plan(record["graph"], FILM, kind), {"why": "no_pictures"})


if __name__ == "__main__":
    unittest.main()
