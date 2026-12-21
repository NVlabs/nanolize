# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One render of one side of a product job (product_runs.render), and the batch that renders.

The sample film (docs/examples/product_video) is rendered in fresh exports: twice the same, traced and
untraced; a command that fails, runs out of its time, passes a limit or leaves its output unmade
says which; what stands at an output's path before the run is no output of it; a build that fails
keeps the compiler's places; a candidate's tree loses its compiled files and what it holds where
the original's render writes. The tests that render skip themselves where the sample cannot be
rendered (a C compiler, ffmpeg with its encoders).

A batch (product_runs.product, sent by product_runs.send) renders each of its renders in an export
of its own where the job's checks run and says what its machine is, with the instruction sets of
its processor; a batch that is held to another kind of node renders nothing, and the scheduler is
asked again without that node (the scheduler of these tests runs every batch on this machine).
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import test_check_executor as fixture
from nanolize import (check_executor, check_sandbox, check_worker, confinement, execution, performance_commands as commands,
                      product_runs as runs, runtime_guard, verification)

import product_sample as sample
from nanolize import product_trace, product_video

MISSING = sample.missing()

FILM, SMALL = "out/film-64.mp4", "out/film-32.mp4"
SEGMENTS = ["out/a.mp4", "out/b.mp4", "out/score.wav"]  # what the sample's render writes and its last step joins
BROKEN = "int broken(void) {\n  return 1 +;\n}\n"  # the compiler's error is at line 2


def unconfined_where_no_sandbox(case):
    """Let the renders of the test (or test class) ``case`` run on a machine without a usable sandbox program,
    as the account: what such a test is about is not the sandbox. A render requires one (product_runs.sandbox);
    the tests of that rule, and of what a sandbox keeps from a command, do not use this and skip themselves
    where there is none (SANDBOX)."""
    if check_sandbox.program() is None:
        allowed = patch.object(runs, "sandbox", return_value="none")
        allowed.start()
        (case.addClassCleanup if isinstance(case, type) else case.addCleanup)(allowed.stop)


SANDBOX = None if check_sandbox.program() else "no usable sandbox program on this machine's PATH"


def separate_build():
    """The sample film with its build as a step of its own: ({path: text} to commit over the sample, the block's
    build step, the film's command). ``build.sh`` compiles the two scene programs, and ``render.sh`` only starts
    them: the command reads no source."""
    lines = (sample.PROJECT / "render.sh").read_text().splitlines(keepends=True)
    compiles = [line for line in lines if line.startswith("cc ")]
    assert len(compiles) == 2, compiles
    build = '#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nmkdir -p build out\n' + "".join(compiles)
    return ({"build.sh": build, "render.sh": "".join(line for line in lines if not line.startswith("cc "))},
            {"argv": ["sh", "build.sh"], "timeout": 120},
            {"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120})


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.com", *arguments],
                          check=True, capture_output=True, text=True).stdout.strip()


def block(*stated, build=()):
    """A product block of the sample as a job keeps it (product_contract.normalize): the commands ``stated``
    (the film's where none), with the verifier's ffmpeg as the render's."""
    stated = stated or ({"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120},)
    return {"kind": "video", "build": [dict(step) for step in build], "env": {"FFMPEG": product_video.tools()["ffmpeg"]},
            "commands": [{"tier": "full", "gpus": 0, **command} for command in stated]}


def shell(line, output="out/made.mp4", **more):
    return {"id": "made", "argv": ["sh", "-c", line], "outputs": [output], "timeout": 60, **more}


@unittest.skipIf(MISSING, MISSING)
class Rendering(unittest.TestCase):
    """The sample project, committed; each test renders in exports of its own."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        cls.head = sample.project(cls.root)
        unconfined_where_no_sandbox(cls)

    @classmethod
    def commit(cls, branch, files, base=None):
        """A commit on ``branch`` that adds or changes ``files`` ({path: text, bytes, or a link's target as a
        tuple}); the checkout is left at the original."""
        git(cls.root, "checkout", "-q", "-b", branch, base or cls.head)
        try:
            for name, content in files.items():
                target = cls.root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, tuple):
                    target.symlink_to(content[0])
                elif isinstance(content, bytes):
                    target.write_bytes(content)
                else:
                    target.write_text(content)
            git(cls.root, "add", "-A", "-f")
            git(cls.root, "commit", "-q", "-m", branch)
            return git(cls.root, "rev-parse", "HEAD")
        finally:
            git(cls.root, "checkout", "-q", "-f", cls.head)
            git(cls.root, "clean", "-q", "-f", "-d", "-x")

    def export(self, commit=None):
        directory = Path(tempfile.mkdtemp(dir=self.top))
        tree, reason, error = runs.side(directory, self.root, commit or self.head, time.monotonic() + 120)
        self.assertIsNone(reason, error)
        return tree

    def render(self, product, commit=None, ids=None, **more):
        tree = self.export(commit)
        answer = runs.render(tree, product, ids or [command["id"] for command in product["commands"]],
                             scratch=tree.parent / "scratch", **more)
        return tree, answer


class TwiceTests(Rendering):
    def test_two_renders_in_two_exports_are_the_same_film_with_the_same_segments(self):
        product = block()
        first_tree, first = self.render(product, look={"film": SEGMENTS}, keep_media=self.top / "kept-1")
        record = first["commands"]["film"]
        self.assertEqual((record["status"], record["build"], record["exit_code"]), ("rendered", {"status": "built", "where": []}, 0))
        self.assertEqual(list(record["outputs"]), [FILM])
        self.assertEqual(product_video.check(record["outputs"][FILM])["streams"][0]["units"], 2 * sample.SCENE)
        self.assertEqual(record["files"][FILM], {"sha256": commands._digest(str(first_tree / FILM)),
                                                 "bytes": (first_tree / FILM).stat().st_size})
        self.assertGreater(record["seconds"], 0)
        self.assertIsNone(record["graph"])
        self.assertNotIn("trace", record)  # no trace was asked for
        second_tree, second = self.render(product, look={"film": [*SEGMENTS, "out/list.txt", "build/scene_a", "out/none.mp4"]},
                                          keep_media=self.top / "kept-2")
        again = second["commands"]["film"]
        self.assertNotEqual(first_tree, second_tree)
        self.assertEqual(len(str(first_tree)), len(str(second_tree)))  # as long as each other: a side's path
        self.assertEqual(again["status"], "rendered")
        self.assertEqual(again["outputs"][FILM]["digest"], record["outputs"][FILM]["digest"])
        # The segments: video and sound, each with its fingerprint; a list, a program and a path that is not there are none.
        self.assertEqual({name: (entry["media"], entry["digest"]) for name, entry in again["intermediates"].items()},
                         {"out/a.mp4": ("video", again["intermediates"]["out/a.mp4"]["fingerprint"]["digest"]),
                          "out/b.mp4": ("video", again["intermediates"]["out/b.mp4"]["fingerprint"]["digest"]),
                          "out/score.wav": ("audio", again["intermediates"]["out/score.wav"]["fingerprint"]["digest"])})
        self.assertEqual({name: entry["digest"] for name, entry in record["intermediates"].items()},
                         {name: entry["digest"] for name, entry in again["intermediates"].items()})
        # What a candidate's tree is cleaned by: nothing compiled in the export, and what the render created.
        self.assertEqual(first["tree"], {"compiled": {}, "products": ["build/scene_a", "build/scene_b", *SEGMENTS[:2], FILM,
                                                                      "out/list.txt", "out/score.wav"]})
        self.assertEqual(second["tree"], first["tree"])
        # The media of both renders is kept below the command's id: the film and its segments, nothing else.
        for kept in (self.top / "kept-1", self.top / "kept-2"):
            self.assertEqual(sorted(str(path.relative_to(kept)) for path in kept.rglob("*") if path.is_file()),
                             sorted("film/" + name for name in (FILM, *SEGMENTS)))
        self.assertEqual((self.top / "kept-1" / "film" / FILM).read_bytes(), (first_tree / FILM).read_bytes())

    def test_a_traced_render_says_how_the_film_was_made_and_finds_the_segments_itself(self):
        tree, answer = self.render(block(), trace=True)
        record = answer["commands"]["film"]
        self.assertEqual(record["status"], "rendered")
        if record["trace"] != "strace":
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        # The segments are what one step of the render wrote and another read, and are video or sound. (The last
        # step reads the second scene from a thread it starts later: a trace that cannot tell whose a thread is
        # loses that segment, as a tracer in front of a sandbox with process numbers of its own does.)
        self.assertEqual(sorted(record["intermediates"]), SEGMENTS)
        joined = next(step for step in record["graph"]["steps"] if FILM in step["writes"])
        self.assertTrue(set(SEGMENTS) <= set(joined["reads"]), joined)
        read = set(record["graph"]["read"])
        self.assertTrue(set(sample.USED) - {"render.sh"} <= read, read)  # the launcher itself is the caller's to add
        self.assertFalse(set(sample.UNUSED) & read, read)
        self.assertFalse(list(tree.glob("*.log")))  # the trace's log is no file of the tree
        # The same film as an untraced render's: a trace changes nothing of what is rendered.
        _, plain = self.render(block())
        self.assertEqual(plain["commands"]["film"]["outputs"][FILM]["digest"], record["outputs"][FILM]["digest"])

    def test_a_render_that_cannot_be_traced_is_rendered_all_the_same_and_says_so(self):
        with patch.object(product_trace, "usable", return_value=(False, "no strace here")):
            _, answer = self.render(block(), trace=True)
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["trace"], record["graph"], record["intermediates"]), ("rendered", "none", None, {}))

    def test_a_trace_whose_log_cannot_be_read_leaves_the_render_standing(self):
        with patch.object(product_trace, "graph", side_effect=ValueError("no log of a trace")):
            _, answer = self.render(block(), trace=True)
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["trace"], record["graph"]), ("rendered", "none", None))
        _, traced = self.render(block(), trace=True)
        if traced["commands"]["film"]["trace"] != "strace":
            return  # nothing is traced where this test runs: there was no log to read
        self.assertNotIn("trace_error", traced["commands"]["film"])  # a log that was read says nothing of the kind
        # Where renders are traced (the machine's own trial of a trace has passed, above), a render whose log
        # cannot be read says why, without a word of the log: of an error of another kind, its kind alone; of a
        # log the trace does not read (larger than it follows, cut off), the trace's own sentence.
        with patch.object(product_trace, "graph", side_effect=ValueError("no log of a trace")):
            _, answer = self.render(block(), trace=True)
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["trace"], record["graph"]), ("rendered", "none", None))
        self.assertEqual(record["trace_error"], "The trace log could not be read (ValueError).")
        with patch.object(product_trace, "MAX_LOG_LINES", 4):
            _, answer = self.render(block(), trace=True)
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["trace"], record["graph"]), ("rendered", "none", None))
        self.assertEqual(record["trace_error"], "The trace log has more than 4 lines: the render started or opened too much "
                                                "to be followed.")

    def test_the_commands_run_in_the_blocks_order_and_only_the_named_ones(self):
        product = block({"id": "second", "argv": ["sh", "-c", "test -f out/film-64.mp4 && ./render.sh 32"],
                         "outputs": ["out/film-32.mp4"], "timeout": 120},
                        {"id": "film", "tier": "probe", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120},
                        {"id": "never", "argv": ["sh", "-c", "exit 9"], "outputs": ["out/never.mp4"], "timeout": 60})
        _, answer = self.render(product, ids=["film", "second"])
        # ``second`` needs the film of ``film``: it stands before it in the block, so it runs first and fails.
        self.assertEqual({name: record["status"] for name, record in answer["commands"].items()},
                         {"second": "failed", "film": "rendered"})
        with self.assertRaisesRegex(ValueError, "no command other"):
            runs.render(self.root, product, ["film", "other"], scratch=self.top / "none")


class FailureTests(Rendering):
    def test_a_command_that_fails_says_so_and_keeps_the_tail_of_its_output_for_the_owner(self):
        _, answer = self.render(block(shell("echo before; echo wrong >&2; exit 3")))
        record = answer["commands"]["made"]
        self.assertEqual((record["status"], record["exit_code"], record["outputs"]), ("failed", 3, {}))
        self.assertEqual(record["output_tail"], {"stdout": "before\n", "stderr": "wrong\n"})
        self.assertNotIn("reason", record)

    def test_a_command_whose_program_is_not_there_was_not_started(self):
        _, answer = self.render(block({"id": "made", "argv": ["./no-such-program"], "outputs": ["out/made.mp4"], "timeout": 60}))
        record = answer["commands"]["made"]
        self.assertEqual((record["status"], record.get("reason")), ("failed", "not_started"))

    def test_a_command_that_runs_out_of_its_time_is_timed_out_and_not_a_failure_of_the_batch(self):
        _, answer = self.render(block(shell("sleep 30", timeout=1)))
        record = answer["commands"]["made"]
        self.assertEqual(record["status"], "timed_out")
        self.assertNotIn("reason", record)  # its own limit ended it
        # The batch's time, where that is what ends it: the same status says which of the two it was.
        tree = self.export()
        ended = runs.render(tree, block(shell("sleep 30")), ["made"], scratch=tree.parent / "scratch",
                            deadline=time.monotonic() + 1.5)["commands"]["made"]
        self.assertEqual((ended["status"], ended.get("reason")), ("timed_out", "budget_exhausted"))
        tree = self.export()
        late = runs.render(tree, block(shell("true")), ["made"], scratch=tree.parent / "scratch",
                           deadline=time.monotonic() - 1)["commands"]["made"]
        self.assertEqual((late["status"], late.get("reason"), late["seconds"]), ("timed_out", "budget_exhausted", 0.0))

    def test_a_command_whose_processes_hold_more_memory_than_its_limit_is_ended_and_says_which_limit(self):
        hold = sys.executable + " -c 'import time; held = bytearray(400 * 1024 * 1024); time.sleep(60)'"
        _, answer = self.render(block(shell(hold, limits={"memory_mb": 100})))
        record = answer["commands"]["made"]
        self.assertEqual((record["status"], record["limit"]["kind"]), ("over_limit", "memory"), record)
        # The render's own limits stand for a command that names none.
        _, answer = self.render(block(shell(hold)), limits={"processes": 4096, "memory_mb": 100})
        self.assertEqual(answer["commands"]["made"]["status"], "over_limit")

    def test_a_declared_output_the_run_did_not_make_is_missing_with_the_reason(self):
        film = "cp %s out/made.mp4" % FILM
        for line, output, why in (
                ("true", "out/made.mp4", "not_made"),
                ("mkdir -p out/made.mp4", "out/made.mp4", "not_a_file"),
                ("./render.sh && ln -s film-64.mp4 out/made.mp4", "out/made.mp4", "not_a_file"),
                ("./render.sh && ln -s out linked && cp %s linked/made.mp4" % FILM, "linked/made.mp4", "behind_a_link"),
                ("mkdir -p out && echo text > out/made.mp4", "out/made.mp4", "not_decodable")):
            with self.subTest(why=why, line=line):
                _, answer = self.render(block(shell(line, output)))
                record = answer["commands"]["made"]
                self.assertEqual((record["status"], [(entry["path"], entry["why"]) for entry in record["missing"]], record["outputs"]),
                                 ("output_missing", [(output, why)], {}))
        # One output of two that is not made: the command is not rendered, and the other is still read.
        _, answer = self.render(block({**shell("./render.sh && " + film), "outputs": ["out/made.mp4", "out/other.mp4"]}))
        record = answer["commands"]["made"]
        self.assertEqual((record["status"], list(record["outputs"]), [entry["path"] for entry in record["missing"]]),
                         ("output_missing", ["out/made.mp4"], ["out/other.mp4"]))

    def test_what_stands_at_an_outputs_path_before_the_run_is_no_output_of_it(self):
        # The film, committed where the command is to write it: a run that makes nothing has made no output.
        tree, answer = self.render(block())
        held = self.commit("holds-the-film", {FILM: (tree / FILM).read_bytes()})
        _, answer = self.render(block(shell("true", FILM)), commit=held)
        record = answer["commands"]["made"]
        self.assertEqual((record["status"], record["replaced"], record["missing"]),
                         ("output_missing", [FILM], [{"path": FILM, "why": "not_made"}]))
        # And one that renders has made it: the same film as from a tree that never held one.
        _, again = self.render(block(), commit=held)
        self.assertEqual((again["commands"]["film"]["status"], again["commands"]["film"]["replaced"]), ("rendered", [FILM]))
        self.assertEqual(again["commands"]["film"]["outputs"][FILM]["digest"], answer_digest(tree, FILM))
        # What the build left at the path is taken away as well: the command finds no file there, and makes none.
        stale = block(shell("test ! -e out/made.mp4"),
                      build=[{"argv": ["sh", "-c", "./render.sh && cp %s out/made.mp4" % FILM], "timeout": 120}])
        _, built = self.render(stale)
        record = built["commands"]["made"]
        self.assertEqual((built["build"]["status"], record["status"], record["exit_code"], record["replaced"],
                          record["missing"]), ("built", "output_missing", 0, ["out/made.mp4"], [{"path": "out/made.mp4", "why": "not_made"}]))

    def test_a_build_that_fails_keeps_the_compilers_places_and_no_command_runs(self):
        broken = self.commit("broken-build", {"src/broken.c": BROKEN})
        product = block(build=[{"argv": ["mkdir", "-p", "build"], "timeout": 60},
                               {"argv": ["cc", "-c", "-o", "build/broken.o", "src/broken.c"], "timeout": 120}])
        tree, answer = self.render(product, commit=broken)
        build = answer["build"]
        self.assertEqual((build["status"], build["step"], [step["status"] for step in build["steps"]]),
                         ("failed", 2, ["passed", "failed"]))
        self.assertEqual([(place["file"], place["line"], place["word"]) for place in build["where"]], [("src/broken.c", 2, "error")])
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["build"], record["outputs"], record["seconds"]),
                         ("build_failed", {"status": "failed", "where": build["where"]}, {}, 0.0))
        self.assertFalse((tree / "out").exists())  # nothing of the command ran
        # The same build on the original, which has no such file, and a build that passes: the film is rendered.
        _, fine = self.render(block(build=[{"argv": ["mkdir", "-p", "build"], "timeout": 60}]))
        self.assertEqual((fine["build"]["status"], fine["build"]["where"], fine["commands"]["film"]["status"]), ("built", [], "rendered"))

    def test_the_tools_that_are_not_there_stop_a_render_before_anything_runs(self):
        tree, product = self.export(), block()
        with patch.dict("os.environ", {"NANOLIZE_FFMPEG": str(self.top / "no-ffmpeg")}):
            with self.assertRaises(product_video.ToolMissing):
                runs.render(tree, product, ["film"], scratch=tree.parent / "scratch")
        self.assertFalse((tree / "build").exists())


def answer_digest(tree, name):
    return product_video.fingerprint(str(Path(tree) / name))["digest"]


class CandidateTests(Rendering):
    def test_a_candidates_tree_loses_its_compiled_files_and_what_it_holds_where_the_originals_render_writes(self):
        product = block()
        tree, original = self.render(product)
        reference = original["commands"]["film"]["outputs"][FILM]["digest"]
        # A candidate that commits a program where the render compiles one, the original's segment where the
        # render writes one, and an object elsewhere: each would be taken for the render's own work.
        program = (tree / "build" / "scene_a").read_bytes()
        candidate = self.commit("commits-products", {"build/scene_a": program, "out/list.txt": "file 'nothing.mp4'\n",
                                                     "tools/extra.o": program, "docs/notes.txt": "kept\n"})
        candidate_tree, answer = self.render(product, commit=candidate, original=original["tree"])
        build = answer["build"]
        self.assertEqual((build["products_removed"], build["products_removed_kinds"]), (3, {"elf": 2, "other": 1}))
        self.assertEqual(build["products_removed_files"],
                         [{"path": "out/list.txt", "reason": "at_a_path_the_build_creates"},
                          {"path": "build/scene_a", "reason": "compiled_file"}, {"path": "tools/extra.o", "reason": "compiled_file"}])
        self.assertTrue((candidate_tree / "docs" / "notes.txt").is_file())
        self.assertFalse((candidate_tree / "tools" / "extra.o").exists())
        self.assertEqual((answer["commands"]["film"]["status"], answer["commands"]["film"]["outputs"][FILM]["digest"]),
                         ("rendered", reference))
        self.assertNotIn("tree", answer)  # of an original's render alone
        # A candidate that changed nothing loses nothing, and its record says nothing of it.
        _, same = self.render(product, original=original["tree"])
        self.assertEqual(sorted(same["build"]), ["seconds", "status", "steps", "where"])

    def test_a_candidate_that_renders_another_film_has_another_fingerprint_from_the_frame_it_changed(self):
        product = block()
        _, original = self.render(product)
        text = (self.root / "src" / "scene_b.c").read_text()
        self.assertEqual(text.count("1.0 - r * 1.6"), 1)
        changed = self.commit("another-scene", {"src/scene_b.c": text.replace("1.0 - r * 1.6", "1.0 - r * 1.2")})
        _, answer = self.render(product, commit=changed, original=original["tree"], look={"film": SEGMENTS})
        record, reference = answer["commands"]["film"], original["commands"]["film"]
        self.assertEqual(record["status"], "rendered")
        found = product_video.compare(reference["outputs"][FILM], record["outputs"][FILM])
        picture = next(entry for entry in found["streams"] if entry["type"] == "video")
        self.assertEqual((found["equal"], found["structure"], picture["first"], picture["units"]),
                         (False, [], sample.SCENE, [2 * sample.SCENE, 2 * sample.SCENE]))  # scene b is the second half
        # And the segment that scene wrote is the one that is another: what a comparison names without a trace.
        _, again = self.render(product, look={"film": SEGMENTS})
        differs = [name for name in SEGMENTS
                   if record["intermediates"][name]["digest"] != again["commands"]["film"]["intermediates"][name]["digest"]]
        self.assertEqual(differs, ["out/b.mp4"])


class DeclarationTests(unittest.TestCase):
    """What a command and a build step are started as, with no render."""

    PRODUCT = {"kind": "video", "env": {"SHARED": "1", "MODE": "block"},
               "build": [{"argv": ["make", "tools"], "timeout": 900},
                         {"argv": ["make", "fetch"], "timeout": 7200, "env": {"MODE": "step"}, "network": True}],
               "commands": [{"id": "film-small", "tier": "probe", "argv": ["./render.sh", "384"], "outputs": ["out/film-384.mp4"],
                             "gpus": 0, "timeout": 900, "env": {"MODE": "command"}},
                            {"id": "film", "tier": "full", "argv": ["./render.sh", "3840"], "outputs": ["out/film-3840.mp4"],
                             "cpus": 8, "gpus": 2, "timeout": 14400, "limits": {"processes": 64}}]}

    def test_a_command_runs_without_the_network_with_the_blocks_environment_and_its_own_over_it(self):
        made = runs.check(self.PRODUCT, self.PRODUCT["commands"][0])
        self.assertEqual(made, {"name": "product-command-film-small", "argv": ["./render.sh", "384"], "compare": "exit", "timeout": 900,
                                "env": {"SHARED": "1", "MODE": "command", "CUDA_VISIBLE_DEVICES": ""}})
        # A render may take longer than a check may declare, and one that declares GPUs sees the devices.
        long = runs.check(self.PRODUCT, self.PRODUCT["commands"][1])
        self.assertGreater(long["timeout"], verification.MAX_CHECK_TIMEOUT)
        self.assertEqual((long["timeout"], long["gpus"], long["env"]), (14400, 2, {"SHARED": "1", "MODE": "block"}))
        self.assertNotIn("network", long)

    def test_a_build_step_has_the_network_only_where_it_says_so(self):
        first, second = runs.steps(self.PRODUCT)
        self.assertEqual((first["name"], first["argv"], first["timeout"], first["network"], first["gpus"], first["env"]),
                         ("product-build-1", ["make", "tools"], 900, False, 2, {"SHARED": "1", "MODE": "block"}))
        self.assertEqual((second["network"], second["timeout"], second["env"]), (True, 7200, {"SHARED": "1", "MODE": "step"}))
        self.assertEqual(runs.steps({**self.PRODUCT, "build": []}), [])
        hidden = runs.steps({**self.PRODUCT, "commands": self.PRODUCT["commands"][:1]})[0]
        self.assertEqual((hidden["env"]["CUDA_VISIBLE_DEVICES"], "gpus" in hidden), ("", False))

    def test_a_batch_is_asked_the_time_of_its_builds_its_runs_and_the_reading_of_what_they_wrote(self):
        # Each command has an export of its own: the export, every build step, the run, the reading of what it wrote.
        own = runs.EXPORT_SECONDS + 900 + 7200 + runs.FINGERPRINT_SECONDS
        self.assertEqual(runs.budget(self.PRODUCT, ["film-small"]), own + 900)
        self.assertEqual(runs.budget(self.PRODUCT, ["film", "film-small"], renders=2), 2 * ((own + 900) + (own + 14400)))
        self.assertEqual([command["id"] for command in runs.chosen(self.PRODUCT, ["film", "film-small"])], ["film-small", "film"])
        with self.assertRaisesRegex(ValueError, "no command film-large"):
            runs.budget(self.PRODUCT, ["film-large"])

    def test_a_run_is_started_as_a_command_claims_run_is_on_its_processors_and_under_its_limits(self):
        seen = []

        def ran(tree, check, **more):
            seen.append(check)
            return {"name": check["name"], "status": "failed", "exit_code": 1, "duration_seconds": 0.25}

        command = {"id": "film", "argv": ["render", "-j", "{cpus}", "{env:SIZE}"], "outputs": ["out/film.mp4"], "cpus": 1,
                   "timeout": 60, "limits": {"processes": 64}, "env": {"SIZE": "384"}}
        product = {"kind": "video", "build": [], "commands": [command]}
        with tempfile.TemporaryDirectory() as directory, patch.object(verification, "_run_process", side_effect=ran), \
                patch.object(runs, "sandbox", return_value="bwrap"):
            answer = runs.render(Path(directory) / "tree", product, ["film"], scratch=Path(directory) / "scratch", tools={},
                                 limits={"processes": 4096, "memory_mb": 512})
            runs.render(Path(directory) / "other", product, ["film"], scratch=Path(directory) / "scratch", tools={},
                        original={"compiled": {}, "products": []})
        check, candidates = seen
        self.assertEqual((check["argv"], check["_limits"], len(check["_cpus"])),
                         (["render", "-j", "1", "384"], {"processes": 64, "memory_mb": 512}, 1))  # each limit it does not name is the render's
        # Whose tree a run is of stands on its check: what a second run after a stopping signal is recorded by.
        self.assertEqual((check["_tree_side"], candidates["_tree_side"], candidates["_limits"]), ("original", "candidate", {"processes": 64}))
        self.assertEqual((check["timeout"] <= 60, check.get("network")), (True, None))
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["cpus"], record["seconds"], record["exit_code"], record["sandbox"]),
                         ("failed", 1, 0.25, 1, "bwrap"))

    def test_the_run_of_a_command_claim_is_started_through_the_same_function(self):
        with patch.object(commands, "started", return_value=({"status": "failed", "exit_code": 2}, None)) as started:
            claim = {"id": "speed", "numbers": [{"name": "rows", "regex": "(\\d+)"}]}
            run = commands._run("/nowhere", claim, {"name": "performance-command-speed", "argv": ["bench"], "timeout": 5}, 3, "side")
        self.assertEqual(started.call_args.args[:5], ("/nowhere", claim, {"name": "performance-command-speed", "argv": ["bench"],
                                                                          "timeout": 5}, 3, "side"))
        self.assertEqual((run["status"], run["exit_code"], run["missing"]), ("failed", 2, ["rows"]))


class SandboxTests(Rendering):
    """A product's commands are run confined or not at all, and a confined command reaches nothing of the reference."""

    def test_without_a_usable_sandbox_program_nothing_is_rendered_and_the_batch_says_so(self):
        tree, product = self.export(), block()
        with patch.object(runs, "sandbox", SANDBOX_FUNCTION), patch.object(check_sandbox, "program", return_value=None):
            with self.assertRaisesRegex(runs.SandboxMissing, "run confined or not at all"):
                runs.render(tree, product, ["film"], scratch=tree.parent / "scratch")
            self.assertFalse((tree / "build").exists())  # nothing ran
            with patch.object(runs, "side", side_effect=AssertionError("exported")):
                answer = runs.product(self.root, product, [{"name": "only", "commit": self.head, "commands": ["film"]}], budget=300)
        self.assertEqual((answer["reason"], answer["renders"], "sandbox" in answer), ("sandbox_missing", {}, False))
        self.assertIn("bwrap", answer["detail"])
        self.assertIn("sandbox_missing", runs.REASONS)

    @unittest.skipIf(SANDBOX, SANDBOX)
    def test_a_confined_command_reads_nothing_the_render_keeps_hides_or_writes_for_itself(self):
        product = block()
        tree, reference = self.render(product, keep_media=self.top / "kept-reference")
        film = self.top / "kept-reference" / "film" / FILM
        self.assertTrue(film.is_file())
        self.assertEqual((reference["commands"]["film"]["status"], reference["commands"]["film"]["sandbox"]), ("rendered", "bwrap"))
        # A candidate whose render copies the kept reference's film, as the account could: nothing is there to copy.
        copies = self.commit("copies-the-reference", {"render.sh": "#!/bin/sh\nmkdir -p out && cp %s out/film-64.mp4\n" % film})
        _, answer = self.render(product, commit=copies, original=reference["tree"], hide=[self.top / "kept-reference"])
        self.assertEqual((answer["commands"]["film"]["status"], answer["commands"]["film"]["outputs"]), ("failed", {}))
        # What a render keeps, its own files and what its caller names are not there for a command, whatever the
        # process's environment names as private; its tree is. (A failing command: its output is in the record.)
        candidate, other = self.export(), self.export()
        keeps, scratch = candidate.parent / "keeps", candidate.parent / "scratch"
        (keeps / "made").mkdir(parents=True)
        (keeps / "made" / "earlier.mp4").write_bytes(film.read_bytes())  # what an earlier render kept
        real, started = check_sandbox.confine, []

        def confine(root, check, env, writable=(), borrowed=None):
            made = real(root, check, env, writable, borrowed)
            started.append(made[0])
            return made

        def covered():
            """The directories an empty one stands in the place of, in the sandboxes that were made."""
            found = {command[index + 1] for command in started for index, word in enumerate(command) if word == "--tmpfs"}
            started.clear()
            return found

        with patch.object(check_sandbox, "confine", side_effect=confine):
            told = runs.render(candidate, block(shell(
                "for path in %s %s %s %s; do test -n \"$(ls -A $path 2>/dev/null)\" && echo reached $path; done; "
                "test -e render.sh && echo tree; exit 3" % (keeps, scratch, other, self.root))), ["made"], scratch=scratch,
                keep_media=keeps, hide=[other, self.root])["commands"]["made"]
            self.assertEqual((told["status"], told["output_tail"]["stdout"], told["sandbox"]), ("failed", "tree\n", "bwrap"))
            # (This test's own files lie in the temporary directory, which a sandbox replaces whole: so what is
            # asked is what each sandbox was told to cover, wherever it lies.)
            self.assertTrue({str(keeps), str(scratch), str(other), str(self.root)} <= covered())
            # Without ``hide`` the render covers what it keeps and its own files, and nothing it was not told of.
            plain = self.export()
            runs.render(plain, block(shell("exit 3")), ["made"], scratch=plain.parent / "scratch", keep_media=plain.parent / "keeps")
            found = covered()
            self.assertTrue({str(plain.parent / "scratch"), str(plain.parent / "keeps")} <= found)
            self.assertFalse({str(other), str(self.root)} & found)
            # The batch names the repository, what its renders keep and what a render is held against by itself,
            # and what its caller names beside them (a job: its state and the original repository).
            kept, named = self.top / "batch-keeps", self.top / "a-jobs-state"
            named.mkdir()
            answer = runs.product(self.root, block(shell("exit 3")), [{
                "name": "only", "commit": self.head, "commands": ["made"], "keep": str(kept),
                "against": {"made": {"out/made.mp4": {"digests": [], "media": [str(film)], "envelope": None}}}}], budget=300,
                hide=[str(named)])
            self.assertEqual((answer["sandbox"], answer["renders"]["only"]["commands"]["made"]["status"]), ("bwrap", "failed"))
            self.assertTrue({str(self.root), str(kept), str(film.parent), str(named)} <= covered())

    def test_the_build_steps_of_a_traced_render_are_traced_and_read_with_the_command_in_the_order_they_ran(self):
        if not product_trace.usable()[0]:
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        files, step, film = separate_build()
        commit = self.commit("a-build-of-its-own", files)
        seen = []

        def graph(log, root, cwd=None):
            logs = log if isinstance(log, list) else [log]
            seen.append((type(log), [Path(path).parent.name for path in logs],
                         [Path(path).read_text(errors="replace") for path in logs], root))
            return {"schema": 1, "steps": [], "read": [], "made": {}}

        with patch.object(product_trace, "graph", side_effect=graph):
            tree, answer = self.render(block(film, build=[step, {"argv": ["true"], "timeout": 60}]), commit=commit, trace=True)
            record = answer["commands"]["film"]
            self.assertEqual((answer["build"]["status"], record["status"], record["trace"]), ("built", "rendered", "strace"))
            # One graph is asked of the logs of the build steps and of the command, in the order they ran.
            (kind, names, texts, root), = seen
            self.assertEqual((kind, names, root), (list, ["trace-build-1", "trace-build-2", "trace-film"], str(tree)))
            # Each log is of its own step: the compiler read the sources in the build's, the command only starts
            # what was built and writes the film.
            self.assertTrue("scene_a.c" in texts[0] and "scene_b.c" in texts[0] and "film-64.mp4" not in texts[0], texts[0][-600:])
            self.assertTrue("scene_a.c" not in texts[2] and "build/scene_a" in texts[2] and "film-64.mp4" in texts[2])
            self.assertTrue(all(texts))
            self.assertFalse(list((tree.parent / "scratch").rglob("*.log")))  # read once, and gone: the build's too
            # A block without a build step: the one log of the command, as a path.
            seen.clear()
            self.render(block(), trace=True)
            self.assertEqual([(kind, names) for kind, names, _, _ in seen], [(str, ["trace-film"])])
            # A build that does not pass: nothing is read, and its log does not stay.
            seen.clear()
            tree, answer = self.render(block(film, build=[step, {"argv": ["false"], "timeout": 60}]), commit=commit, trace=True)
            self.assertEqual((answer["commands"]["film"]["status"], seen), ("build_failed", []))
            self.assertFalse(list((tree.parent / "scratch").rglob("*.log")))

    def test_a_build_step_that_leaves_no_log_leaves_the_render_untraced(self):
        if not product_trace.usable()[0]:
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        files, step, film = separate_build()
        tree = self.export(self.commit("a-build-that-removes-its-log", files))
        scratch = tree.parent / "scratch"
        gone = {"argv": ["sh", "-c", "sh build.sh && rm -f %s" % (scratch / "trace-build-1" / "strace.log")], "timeout": 120}
        with patch.object(product_trace, "graph", side_effect=AssertionError("a graph of half a render")):
            record = runs.render(tree, block(film, build=[gone]), ["film"], scratch=scratch, trace=True)["commands"]["film"]
        self.assertEqual((record["status"], record["trace"], record["graph"]), ("rendered", "none", None))
        self.assertFalse(list(scratch.rglob("*.log")))

    def test_a_command_that_only_starts_what_its_build_compiled_needs_the_sources_too(self):
        if not product_trace.usable()[0]:
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        files, step, film = separate_build()
        commit = self.commit("a-build-apart", files)
        tree, answer = self.render(block(film, build=[step]), commit=commit, trace=True)
        record = answer["commands"]["film"]
        self.assertEqual(record["status"], "rendered")
        if record["trace"] != "strace":
            self.skipTest("the trace module of this tree reads one log alone")
        tracked = sorted([*sample.USED, *sample.UNUSED, "build.sh"])
        need = set(product_trace.need(record["graph"], tracked, listings=False))
        # What the build read is needed as what the command read is; what neither read is not.
        self.assertTrue({"src/scene_a.c", "src/scene_b.c", "src/common.h", "tools/score.py"} <= need, sorted(need))
        self.assertFalse({"src/unused_backend.c", "docs/README.md"} & need, sorted(need))
        # The programs the command starts are made of their sources, by a step of the build.
        made = record["graph"]["made"]
        self.assertTrue({"build/scene_a", "build/scene_b"} <= set(made), sorted(made))
        self.assertIn("src/scene_a.c", product_trace.sources(record["graph"], "build/scene_a"))
        self.assertNotIn("src/scene_b.c", product_trace.sources(record["graph"], "build/scene_a"))
        self.assertEqual(sorted(record["intermediates"]), SEGMENTS)

    def test_the_log_of_a_trace_is_read_once_and_does_not_stay_whatever_the_run_did(self):
        if not product_trace.usable()[0]:
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        tree = self.export()
        scratch = tree.parent / "scratch"
        record = runs.render(tree, block(shell("./render.sh && cp %s out/made.mp4" % FILM)), ["made"], scratch=scratch,
                             trace=True)["commands"]["made"]
        self.assertEqual((record["status"], record["trace"]), ("rendered", "strace"))
        self.assertTrue(record["graph"]["steps"])
        self.assertFalse(list(scratch.rglob("*.log")))  # read once, and gone
        failing = runs.render(self.export(), block(shell("sleep 1; exit 4")), ["made"], scratch=scratch,
                              trace=True)["commands"]["made"]
        self.assertEqual((failing["status"], failing["trace"]), ("failed", "strace"))
        self.assertFalse(list(scratch.rglob("*.log")))  # nor does the log of a run that did not pass stay

    @unittest.skipIf(SANDBOX, SANDBOX)
    def test_of_the_renders_own_files_a_traced_run_sees_the_directory_of_its_log_alone(self):
        if not product_trace.usable()[0]:
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        tree = self.export()
        scratch = tree.parent / "scratch"
        (scratch / "other").mkdir(parents=True)
        (scratch / "other" / "kept").write_text("of another command")
        real, started = check_sandbox.confine, []

        def confine(root, check, env, writable=(), borrowed=None):
            made = real(root, check, env, writable, borrowed)
            started.append(made[0])
            return made

        with patch.object(check_sandbox, "confine", side_effect=confine):
            record = runs.render(tree, block(shell("exit 4")), ["made"], scratch=scratch, trace=True)["commands"]["made"]
        self.assertEqual((record["status"], record["trace"]), ("failed", "strace"))
        run = next(command for command in started if "exit 4" in command)  # the command's own sandbox (not the trial's)
        covered = {run[index + 1] for index, word in enumerate(run) if word == "--tmpfs"}
        written = {run[index + 1] for index, word in enumerate(run) if word == "--bind"}
        self.assertIn(str(scratch), covered)
        self.assertEqual({path for path in written if path.startswith(str(scratch))}, {str(scratch / "trace-made")})


SANDBOX_FUNCTION = runs.sandbox  # the rule itself, where a class's renders are let run without one


class TimeTests(Rendering):
    """Which limit ended a run, and how long the reading of what it wrote may take."""

    def test_a_run_its_own_limit_ended_is_its_own_whatever_the_clock_says_when_it_is_cleared_up(self):
        def slow_to_clear(tree, command, made, limit=None, **more):
            time.sleep(max(0.0, deadline - time.monotonic()) + 0.2)  # the run's clean-up lasts past the batch's end
            return {"status": "timed_out", "exit_code": None, "duration_seconds": 1.0}, None

        tree = self.export()
        deadline = time.monotonic() + 3.0
        with patch.object(commands, "started", side_effect=slow_to_clear):
            record = runs.render(tree, block(shell("sleep 30", timeout=1)), ["made"], scratch=tree.parent / "scratch",
                                 deadline=deadline)["commands"]["made"]
        self.assertGreater(time.monotonic(), deadline)
        self.assertEqual((record["status"], record.get("reason")), ("timed_out", None))  # 1 s of its own against 3 s left

    def test_a_run_that_counts_what_ran_has_what_the_batch_has_left_and_not_the_command_s_own_limit(self):
        given = []

        def cut(tree, command, made, limit=None, **more):
            given.append((made["timeout"], limit))
            return {"status": "timed_out", "exit_code": None, "duration_seconds": 1.0}, None

        tree = self.export()
        product, counted = block(shell("sleep 30", timeout=1)), tree.parent / "counts"
        more = runs._counting({"coverage": counted, "writable": [counted]}, [runs.check(product, product["commands"][0])])
        with patch.object(commands, "started", side_effect=cut):
            plain, counting = (runs.render(tree, product, ["made"], scratch=tree.parent / "scratch", more=given_more,
                                           deadline=time.monotonic() + 300)["commands"]["made"] for given_more in (None, more))
        (own, _), (whole, left) = given
        # The limit was declared for a run that counts nothing: that run is held to its one second, the counting
        # one to the batch's time, which is the limit its record then names.
        self.assertEqual((own, whole), (1, left))
        self.assertGreater(left, 290)
        self.assertEqual((plain["status"], plain.get("reason")), ("timed_out", None))
        self.assertEqual((counting["status"], counting.get("reason")), ("timed_out", "budget_exhausted"))

    def test_a_build_step_its_own_limit_ended_is_the_builds_own_and_its_second_run_is_kept_as_a_products(self):
        gates = []

        def once(check, run, gate="check"):
            gates.append(gate)
            time.sleep(max(0.0, deadline - time.monotonic()) + 0.2)  # the step's clean-up lasts past the batch's end
            return {"name": check["name"], "status": "timed_out", "exit_code": None, "duration_seconds": 1.0}

        tree = self.export()
        deadline = time.monotonic() + 3.0
        with patch.object(check_executor, "twice_if_stopped", side_effect=once):
            answer = runs.render(tree, block(build=[{"argv": ["sleep", "30"], "timeout": 1}]), ["film"],
                                 scratch=tree.parent / "scratch", deadline=deadline)
        self.assertGreater(time.monotonic(), deadline)
        self.assertEqual((answer["build"]["status"], answer["build"].get("reason"), gates), ("timed_out", None, ["product"]))
        self.assertEqual((answer["commands"]["film"]["status"], answer["commands"]["film"].get("reason")), ("build_failed", None))

    def test_a_command_is_not_started_once_the_batchs_time_is_over_and_a_build_it_ended_is_the_batchs(self):
        product = block(shell("sleep 30"), {"id": "second", "argv": ["sh", "-c", "touch ran-second"], "outputs": ["out/x.mp4"],
                                            "timeout": 60})
        tree = self.export()
        answer = runs.render(tree, product, ["made", "second"], scratch=tree.parent / "scratch", deadline=time.monotonic() + 2.5)
        self.assertEqual([(record["status"], record.get("reason"), record["seconds"] > 0) for record in answer["commands"].values()],
                         [("timed_out", "budget_exhausted", True), ("timed_out", "budget_exhausted", False)])
        self.assertFalse((tree / "ran-second").exists())
        # A build step that the batch's end stopped: the build is the batch's, and every command says so.
        tree = self.export()
        answer = runs.render(tree, block(build=[{"argv": ["sleep", "30"], "timeout": 600}]), ["film"],
                             scratch=tree.parent / "scratch", deadline=time.monotonic() + 2.5)
        self.assertEqual((answer["build"]["status"], answer["build"]["reason"], answer["build"]["where"]),
                         ("timed_out", "budget_exhausted", []))
        self.assertEqual((answer["commands"]["film"]["status"], answer["commands"]["film"]["reason"]),
                         ("build_failed", "budget_exhausted"))
        # ... and one its own limit stopped is the build's own failure.
        tree = self.export()
        answer = runs.render(tree, block(build=[{"argv": ["sleep", "30"], "timeout": 1}]), ["film"], scratch=tree.parent / "scratch")
        self.assertEqual((answer["build"]["status"], answer["build"].get("reason"), answer["commands"]["film"]["status"],
                          answer["commands"]["film"].get("reason")), ("timed_out", None, "build_failed", None))

    def test_what_a_command_wrote_is_read_in_its_own_time_and_no_other_command_pays_for_it(self):
        real, asked, roots = product_video.fingerprint, [], set()

        def slow(path, tools=None, timeout=3600, root=None):
            asked.append((Path(path).name, timeout))
            roots.add(root)
            if Path(path).name == "made.mp4":
                time.sleep(min(timeout, 5) + 0.05)
                raise product_video.MediaError("made.mp4 was not decoded within %d seconds" % timeout)
            return real(path, tools, timeout, root)

        product = block({"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120},
                        shell("cp %s out/made.mp4" % FILM))
        with patch.object(product_video, "fingerprint", side_effect=slow), patch.object(runs, "FINGERPRINT_SECONDS", 1.5):
            tree, answer = self.render(product)
        self.assertEqual(roots, {str(tree)})  # ... and is read as a file of the tree: none that leads out of it
        slow_one, film = answer["commands"]["made"], answer["commands"]["film"]
        self.assertEqual((film["status"], slow_one["status"], slow_one["missing"]),
                         ("rendered", "output_missing", [{"path": "out/made.mp4", "why": "not_read_in_time"}]))
        self.assertTrue(all(timeout <= 1.5 for _, timeout in asked), asked)  # every reading is given a time
        # Where the batch's end is what cut the reading, nothing is said of the command.
        tree = self.export()
        with patch.object(product_video, "fingerprint", side_effect=slow):
            cut = runs.render(tree, block(shell("./render.sh && cp %s out/made.mp4" % FILM)), ["made"],
                              scratch=tree.parent / "scratch", deadline=time.monotonic() + 4)["commands"]["made"]
        self.assertEqual((cut["status"], cut["reason"], cut["outputs"]), ("timed_out", "budget_exhausted", {}))
        with self.assertRaises(TimeoutError):
            runs._fingerprint(tree / FILM, None, time.monotonic() - 1, tree)

    def test_a_run_that_was_never_started_for_a_reason_of_the_verifiers_is_not_the_trees(self):
        def interrupted(tree, command, made, limit=None, **more):
            return {"status": "execution_failed", "exit_code": None, "error": "interrupted", "duration_seconds": 0.0}, None

        tree = self.export()
        with patch.object(commands, "started", side_effect=interrupted):
            record = runs.render(tree, block(), ["film"], scratch=tree.parent / "scratch")["commands"]["film"]
        self.assertEqual((record["status"], record["reason"], record["error"]), ("failed", "verifier_failed", "interrupted"))


class EndedTests(Rendering):
    """A run that the sandbox program itself ended is no run of the command."""

    SAID = "bwrap: Can't create file at /home/someone/.claude.json: Read-only file system\n"

    def ended(self, times, of="product-command-", stdout=""):
        """verification._run_process with the first ``times`` runs of the checks whose name begins with ``of``
        ended as the sandbox program ends one before its command: (the stand-in, the names of the checks run)."""
        from nanolize import verification
        real, ran = verification._run_process, []

        def run(tree, check, **more):
            ran.append(check["name"])
            if check["name"].startswith(of) and sum(name.startswith(of) for name in ran) <= times:
                return {"name": check["name"], "status": "failed", "exit_code": 1, "stdout": stdout, "stderr": self.SAID,
                        "duration_seconds": 0.01}
            return real(tree, check, **more)

        return patch.object(verification, "_run_process", side_effect=run), ran

    def test_a_run_the_sandbox_program_ended_is_started_again_and_says_nothing_of_the_tree(self):
        # Once: the command is started again, and the render is the command's.
        stand_in, ran = self.ended(1)
        with stand_in:
            _, answer = self.render(block())
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record.get("reason"), ran.count("product-command-film")), ("rendered", None, 2))
        # Every time: after as many starts as a run is given, nothing is said of the tree.
        stand_in, ran = self.ended(99)
        with stand_in:
            _, answer = self.render(block())
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record["reason"], ran.count("product-command-film")),
                         ("failed", "verifier_failed", runs.SANDBOX_TRIES))
        self.assertEqual(record["output_tail"]["stderr"], self.SAID)  # the owner reads what the sandbox program said
        # A command that ran, wrote something and failed with such a line of its own is the tree's failure.
        stand_in, ran = self.ended(99, stdout="rendering\n")
        with stand_in:
            _, answer = self.render(block())
        record = answer["commands"]["film"]
        self.assertEqual((record["status"], record.get("reason"), ran.count("product-command-film")), ("failed", None, 1))
        _, answer = self.render(block(shell("echo 'bwrap: not the sandbox' >&2; exit 0")))
        self.assertEqual(answer["commands"]["made"]["status"], "output_missing")  # a run that passed is a run
        # A command that wrote nothing and failed with a line of its own is the tree's failure, started once.
        stand_in, ran = self.ended(0)
        with stand_in:
            _, answer = self.render(block(shell("echo 'render: no such scene' >&2; exit 2")))
        self.assertEqual((answer["commands"]["made"]["status"], answer["commands"]["made"].get("reason"),
                          ran.count("product-command-made")), ("failed", None, 1))
        self.assertEqual(runs.SANDBOX_TRIES, 3)  # as many starts as a busy moment of the machine takes, and no more

    def test_a_build_step_the_sandbox_program_ended_is_run_again_and_is_no_failed_build(self):
        step = {"argv": ["sh", "-c", "mkdir -p build && echo built > build/mark"], "timeout": 60}
        stand_in, ran = self.ended(1, of="product-build-")
        with stand_in:
            tree, answer = self.render(block(build=[step]))
        self.assertEqual((answer["build"]["status"], answer["commands"]["film"]["status"], ran.count("product-build-1")),
                         ("built", "rendered", 2))
        stand_in, ran = self.ended(99, of="product-build-")
        with stand_in:
            tree, answer = self.render(block(build=[step]))
        record = answer["commands"]["film"]
        # No command runs, and it is the machine's: not a build that the tree failed.
        self.assertEqual((record["status"], record["reason"], ran.count("product-build-1"), ran.count("product-command-film")),
                         ("failed", "verifier_failed", runs.SANDBOX_TRIES, 0))
        self.assertEqual(answer["build"]["output_tail"]["stderr"], self.SAID)
        # A step that fails by itself is the build's failure, once.
        stand_in, ran = self.ended(0)
        with stand_in:
            _, answer = self.render(block(build=[{"argv": ["sh", "-c", "echo 'cc: error' >&2; exit 1"], "timeout": 60}]))
        self.assertEqual((answer["commands"]["film"]["status"], answer["commands"]["film"].get("reason"), ran.count("product-build-1")),
                         ("build_failed", None, 1))


class HandsTests(Rendering):
    """What keeps the verifier's own hands, which are outside every sandbox, inside the tree."""

    def test_an_output_behind_a_link_is_neither_cleared_nor_read_and_a_link_at_its_path_goes_before_the_run(self):
        outside = self.top / "outside-the-tree"
        outside.mkdir(exist_ok=True)
        (outside / "made.mp4").write_text("the account's own file")
        product = block(shell("true", "linked/made.mp4"), build=[{"argv": ["ln", "-s", str(outside), "linked"], "timeout": 60}])
        _, answer = self.render(product)
        self.assertEqual((answer["commands"]["made"]["status"], answer["commands"]["made"]["missing"]),
                         ("output_missing", [{"path": "linked/made.mp4", "why": "behind_a_link"}]))
        self.assertEqual((outside / "made.mp4").read_text(), "the account's own file")
        self.assertNotIn("replaced", answer["commands"]["made"])
        # A link at the output's own path, which a run would write through: taken away, and the run's file is a file.
        link = block(shell("./render.sh && cp %s out/made.mp4" % FILM),
                     build=[{"argv": ["sh", "-c", "mkdir -p out && ln -s ../elsewhere.mp4 out/made.mp4"], "timeout": 60}])
        tree, answer = self.render(link)
        self.assertEqual((answer["commands"]["made"]["status"], answer["commands"]["made"]["replaced"]), ("rendered", ["out/made.mp4"]))
        self.assertFalse((tree / "elsewhere.mp4").exists())
        # A link the run itself leaves there, to nothing: no file, and not "not made".
        _, answer = self.render(block(shell("mkdir -p out && ln -s nowhere out/made.mp4")))
        self.assertEqual(answer["commands"]["made"]["missing"], [{"path": "out/made.mp4", "why": "not_a_file"}])
        # A path that leaves the tree is no output (the block's own check refuses it first).
        for name in ("../made.mp4", "/tmp/made.mp4", ""):
            with self.assertRaisesRegex(ValueError, "no path of a file inside the tree"):
                runs._inside(name)
        with self.assertRaises(ValueError):
            self.render(block(shell("true", "../made.mp4")))

    def test_an_intermediate_that_is_a_link_or_lies_behind_one_is_not_looked_at_and_their_number_is_bounded(self):
        outside = self.top / "outside-media"
        outside.mkdir(exist_ok=True)
        tree, first = self.render(block())
        (outside / "a.mp4").write_bytes((tree / "out" / "a.mp4").read_bytes())
        line = "./render.sh && ln -s %s out/linked.mp4 && ln -s %s away" % (outside / "a.mp4", outside)
        kept = self.top / "kept-links"
        _, answer = self.render(block({"id": "film", "argv": ["sh", "-c", line], "outputs": [FILM], "timeout": 120}),
                                look={"film": ["out/linked.mp4", "away/a.mp4", "out/a.mp4", "../a.mp4"]}, keep_media=kept)
        self.assertEqual(sorted(answer["commands"]["film"]["intermediates"]), ["out/a.mp4"])
        self.assertEqual(sorted(str(path.relative_to(kept)) for path in kept.rglob("*") if path.is_file()),
                         sorted(["film/" + FILM, "film/out/a.mp4"]))
        # No more than MAX_INTERMEDIATES are looked at; the rest is counted.
        with patch.object(runs, "MAX_INTERMEDIATES", 1):
            _, bounded = self.render(block(), look={"film": SEGMENTS})
        self.assertEqual((len(bounded["commands"]["film"]["intermediates"]), bounded["commands"]["film"]["intermediates_left"]), (1, 2))

    def test_an_export_holds_the_commit_and_nothing_a_build_left_in_the_checkout_and_says_why_it_could_not_be_made(self):
        (self.root / "build").mkdir(exist_ok=True)
        (self.root / "build" / "libleft.so").write_bytes(b"\x7fELF" + b"\0" * 60)  # ignored, and no file of the commit:
        self.addCleanup(lambda: (self.root / "build" / "libleft.so").unlink(missing_ok=True))  # what an export is lent elsewhere
        tree = self.export()
        self.assertFalse((tree / "build").exists())
        self.assertTrue((tree / "render.sh").is_file())
        from nanolize import leaf_test_validity
        for raised, reason in ((subprocess.TimeoutExpired("git", 1), "budget_exhausted"), (OSError("the disk is full"), "export_unavailable")):
            with patch.object(leaf_test_validity, "export", side_effect=raised):
                found = runs.side(tempfile.mkdtemp(dir=self.top), self.root, self.head, time.monotonic() + 60)
            self.assertEqual(found[:2], (None, reason))
        self.assertEqual(found[2], "OSError: the disk is full")
        # A tree with a link that leaves it is not exported at all: what the export itself says is passed on.
        escaping = self.commit("a-link-that-leaves", {"away": ("/etc",)})
        self.assertEqual(runs.side(tempfile.mkdtemp(dir=self.top), self.root, escaping, time.monotonic() + 60),
                         (None, "symlink_escapes_export", None))

    def test_a_compiled_file_the_original_holds_with_the_same_bytes_stays_in_a_candidates_tree(self):
        program = b"\x7fELF" + b"\1" * 60
        holds = self.commit("holds-a-program", {"tools/helper.bin": program})
        product = block()
        _, original = self.render(product, commit=holds)
        self.assertEqual(sorted(original["tree"]["compiled"]), ["tools/helper.bin"])
        tree, same = self.render(product, commit=holds, original=original["tree"])
        self.assertTrue((tree / "tools" / "helper.bin").is_file())
        self.assertNotIn("products_removed", same["build"])
        other = self.commit("holds-another-program", {"tools/helper.bin": program + b"\2"}, base=holds)
        tree, changed = self.render(product, commit=other, original=original["tree"])
        self.assertFalse((tree / "tools" / "helper.bin").exists())
        self.assertEqual(changed["build"]["products_removed_files"], [{"path": "tools/helper.bin", "reason": "compiled_file"}])


class OutsideTests(unittest.TestCase):
    """Which verdicts of a tolerance are confirmed by one more render (product_runs.outside): those that say
    "outside" by what was measured alone."""

    def test_only_frames_or_sound_that_lie_too_far_are_rendered_again_and_nothing_firmer_or_unknown(self):
        within = {"within": True, "structure": [], "timing": {}, "exact_frames_differ": [], "frames_outside": [],
                  "exact_sound_differs": [], "sound_outside": [], "other_streams_differ": []}
        frames, sound = {**within, "within": False, "frames_outside": [[24, 27]]}, {**within, "within": False, "sound_outside": [[0, 3]]}
        for verdicts in ([frames], [sound], [within, frames], [frames, sound], [{"within": False, "frames_outside": [[1, 1]]}]):
            self.assertIs(runs.outside(verdicts), True, verdicts)
        self.assertIs(runs.outside(iter([frames])), True)  # what a record's judged files give, one after another
        # Nothing differs, or every differing file is within: there is nothing to confirm.
        for verdicts in ([], [within], [within, within]):
            self.assertIs(runs.outside(verdicts), False, verdicts)
        # Another structure, other times, a frame or a packet every render of the original has the same, another
        # stream: no chance of the original's, in whichever of the files it stands.
        self.assertEqual(runs.FIRM, ("structure", "timing", "exact_frames_differ", "exact_sound_differs", "other_streams_differ"))
        for key, value in (("structure", ["another codec"]), ("timing", {"0": [[5, 5]]}), ("exact_frames_differ", [[3, 3]]),
                           ("exact_sound_differs", [[0, 1]]), ("other_streams_differ", [2])):
            self.assertIs(runs.outside([{**frames, key: value}]), False, key)
            self.assertIs(runs.outside([frames, {**within, "within": False, key: value}]), False, key)
        # A verdict that was not reached, or does not say whether it is within, or says "not within" and names
        # nothing that lies too far: nothing is known, and nothing is rendered for it.
        for other in ({"error": "the measurement did not run"}, None, {**frames, "within": None}, {**frames, "within": 0},
                      {key: value for key, value in frames.items() if key != "within"}, {**within, "within": False}):
            self.assertIs(runs.outside([frames, other]), False, other)


class BatchTests(Rendering):
    """One batch of renders where this process runs it."""

    def entry(self, name, **more):
        return {"name": name, "commit": self.head, "commands": ["film"], **more}

    def test_a_batch_renders_each_render_in_an_export_of_its_own_and_says_what_its_machine_is(self):
        scratch = self.top / "batch-scratch"
        scratch.mkdir()
        with patch.object(confinement, "scratch", return_value=scratch):
            answer = runs.product(self.root, block(), [self.entry("first", keep=str(self.top / "batch-kept"), look={"film": SEGMENTS}),
                                                       self.entry("second")], budget=300)
        self.assertEqual((answer["reason"], sorted(answer["renders"]), answer["tools"]),
                         (None, ["first", "second"], {key: product_video.tools()[key] for key in ("version", "build")}))
        first, second = (answer["renders"][name]["commands"]["film"] for name in ("first", "second"))
        self.assertEqual((first["status"], second["status"]), ("rendered", "rendered"))
        self.assertEqual(first["outputs"][FILM]["digest"], second["outputs"][FILM]["digest"])
        self.assertEqual((sorted(first["intermediates"]), second["intermediates"]), (SEGMENTS, {}))  # what each was asked
        self.assertTrue((self.top / "batch-kept" / "film" / FILM).is_file())
        self.assertEqual(list(scratch.iterdir()), [])  # the exports went with the batch
        self.assertGreater(answer["seconds"], 0)
        # What the machine is: what a node says of itself, and the instruction sets of its processor.
        self.assertEqual(answer["node"], {**fixture.HERE, "flags": check_executor.cpu_flags()})
        self.assertEqual(json.loads(json.dumps(answer)), answer)  # a batch's answer travels as JSON

    def test_every_command_of_a_render_has_an_export_of_its_own_and_finds_nothing_an_earlier_command_left(self):
        # An original whose render keeps what is already in its tree: a scene that is rendered is not rendered again.
        script = (sample.PROJECT / "render.sh").read_text()
        for line in ("scene a 0\n", "scene b 24\n"):
            self.assertEqual(script.count("\n" + line), 1)
            script = script.replace("\n" + line, "\n[ -f out/%s.mp4 ] || %s" % (line.split()[1], line))
        reuses = self.commit("reuses-what-is-there", {"render.sh": script})
        small = {"id": "small", "argv": ["./render.sh", "32"], "outputs": [SMALL], "timeout": 120}
        film = {"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120}
        real, exported = runs.side, []

        def side(directory, root, commit, deadline):
            exported.append(str(directory))
            return real(directory, root, commit, deadline)

        with patch.object(runs, "side", side_effect=side):
            answer = runs.product(self.root, block(small, film), [{"name": "one", "commit": reuses, "commands": ["small", "film"]}],
                                  budget=600)
        found = answer["renders"]["one"]
        self.assertEqual({name: record["status"] for name, record in found["commands"].items()},
                         {"small": "rendered", "film": "rendered"})
        self.assertEqual(len(set(exported)), 2)  # one export for each command
        # The film is the one its command renders alone: in the small film's tree it would be made of the small scenes.
        width = lambda record, name: next(stream for stream in record["outputs"][name]["streams"]
                                          if stream["type"] == "video")["width"]
        self.assertEqual((width(found["commands"]["small"], SMALL), width(found["commands"]["film"], FILM)), (32, 64))
        alone = runs.product(self.root, block(small, film), [{"name": "one", "commit": reuses, "commands": ["film"]}], budget=600)
        self.assertEqual(found["commands"]["film"]["outputs"][FILM]["digest"],
                         alone["renders"]["one"]["commands"]["film"]["outputs"][FILM]["digest"])
        # The render's answer is one answer: one build record, the paths both commands' trees gained, the time of both.
        self.assertEqual((found["build"]["status"], {SMALL, FILM} <= set(found["tree"]["products"])), ("built", True))
        self.assertGreaterEqual(found["seconds"], sum(record["seconds"] for record in found["commands"].values()))
        # A command whose export cannot be made: the render is no render, whatever its other commands gave.
        calls = []

        def second_fails(directory, root, commit, deadline):
            calls.append(directory)
            return real(directory, root, commit, deadline) if len(calls) == 1 else (None, "export_unavailable", "OSError: gone")

        with patch.object(runs, "side", side_effect=second_fails):
            answer = runs.product(self.root, block(small, film), [{"name": "one", "commit": reuses, "commands": ["small", "film"]}],
                                  budget=600)
        self.assertEqual(answer["renders"]["one"], {"reason": "export_unavailable", "export_error": "OSError: gone"})

    def test_a_render_that_looks_where_an_earlier_render_of_its_batch_found_files_is_told_them(self):
        seen = []

        def render(tree, block, ids, **more):
            seen.append((ids, more["look"]))
            return {"build": {"status": "built", "where": []}, "seconds": 0.0, "commands": {
                ids[0]: {"id": ids[0], "status": "rendered", "intermediates": {"out/b.mp4": {}, "out/a.mp4": {}}}}}

        with patch.object(runs, "side", return_value=(self.top / "nowhere", None, None)), patch.object(runs, "render", side_effect=render):
            runs.product(self.root, block(), [self.entry("first"), self.entry("second", look="first"),
                                              self.entry("third", look="nobody"), self.entry("fourth", look={"film": ["x"]})], budget=60)
        self.assertEqual(seen, [(["film"], None), (["film"], {"film": ["out/a.mp4", "out/b.mp4"]}), (["film"], {}),
                                (["film"], {"film": ["x"]})])

    def test_a_render_that_counts_what_ran_is_no_render_of_a_reference_and_no_comparison(self):
        from nanolize import product_coverage
        hints = {"unrun": {"src/common.h": [{"name": "ease", "line": 20}]}, "languages": {"c": True, "python": True},
                 "nothing_for": []}
        with patch.object(product_coverage, "collect", return_value=hints) as collected:
            answer = runs.product(self.root, block(), [{"name": "counted", "commit": self.head, "commands": ["film"],
                                                        "coverage": ["src/common.h"]}], budget=300)
        found = answer["renders"]["counted"]
        record = found["commands"]["film"]
        # It rendered, with its compilers and its interpreter counting, and says which functions did not run ...
        self.assertEqual((record["status"], found["coverage"], collected.call_args.args[2]), ("rendered", hints, ["src/common.h"]))
        # ... and holds nothing that a reference is made of or a candidate is compared with or cleaned by: a
        # render with other compilers is no film of the job's.
        self.assertEqual((record["outputs"], record["files"], record["intermediates"], record["graph"], record["counted"],
                          "tree" in found), ({}, {}, {}, None, True, False))
        # An entry that asks for counts and for what makes a render a reference's or a comparison's: nothing runs.
        kept = self.top / "counted-kept"
        for more in ({"keep": str(kept)}, {"trace": True}, {"original": {"compiled": {}, "products": []}}, {"look": {"film": SEGMENTS}},
                     {"against": {"film": {FILM: {"digests": [], "media": ["/kept/film.mp4"], "envelope": None}}}},
                     {"kept": {"film": {}}, "decoder": {"version": "7"}}, {"apart": ["film"]}):
            with self.subTest(more=sorted(more)), patch.object(runs, "side", side_effect=AssertionError("exported")), \
                    self.assertRaisesRegex(ValueError, "keeps nothing, is compared with nothing and is not traced"):
                runs.product(self.root, block(), [{"name": "counted", "commit": self.head, "commands": ["film"],
                                                   "coverage": ["src/common.h"], **more}], budget=300)
        self.assertFalse(kept.exists())
        # The same entry without the counts is a render like every other.
        plain = runs.product(self.root, block(), [{"name": "plain", "commit": self.head, "commands": ["film"]}], budget=300)
        self.assertTrue(plain["renders"]["plain"]["commands"]["film"]["outputs"] and "tree" in plain["renders"]["plain"])
        self.assertNotIn("counted", plain["renders"]["plain"]["commands"]["film"])

    def test_a_batch_that_is_held_to_another_kind_of_node_renders_nothing(self):
        mine = runs.here()
        for other in ({**mine, "flags": "0" * 64}, {**mine, "cpu": "another CPU model"}):
            with self.subTest(other=other), patch.object(runs, "render", side_effect=AssertionError("rendered")):
                answer = runs.product(self.root, block(), [self.entry("only")], budget=300, kind=other)
                self.assertEqual((answer["reason"], answer["renders"], answer["node"]), ("other_node_kind", {}, mine))
        # Its own kind, and a kind sealed before a node said its instruction sets: rendered.
        for same in (mine, {name: value for name, value in mine.items() if name != "flags"}):
            answer = runs.product(self.root, block(), [self.entry("only")], budget=300, kind=same)
            self.assertEqual((answer["reason"], answer["renders"]["only"]["commands"]["film"]["status"]), (None, "rendered"))

    def test_a_batch_without_the_verifiers_decoder_says_which_program_is_missing_and_renders_nothing(self):
        product = block()
        with patch.dict(os.environ, {"NANOLIZE_FFPROBE": str(self.top / "no-ffprobe")}), \
                patch.object(runs, "side", side_effect=AssertionError("exported")):
            answer = runs.product(self.root, product, [self.entry("only")], budget=300)
        self.assertEqual((answer["reason"], answer["renders"], answer["tools"]), ("product_tool_missing", {}, None))
        self.assertIn("NANOLIZE_FFPROBE", answer["detail"])

    def test_a_commit_that_cannot_be_exported_is_that_renders_answer_and_the_next_one_is_rendered(self):
        answer = runs.product(self.root, block(), [{**self.entry("gone"), "commit": "0" * 40}, self.entry("there")], budget=300)
        self.assertEqual(answer["renders"]["gone"]["reason"], "export_unavailable")
        self.assertTrue(answer["renders"]["gone"]["export_error"])
        self.assertEqual(answer["renders"]["there"]["commands"]["film"]["status"], "rendered")

    def test_a_candidates_render_of_a_batch_is_cleaned_by_what_the_reference_recorded(self):
        product = block()
        reference = runs.product(self.root, product, [self.entry("reference")], budget=300)["renders"]["reference"]
        program = b"\x7fELF" + b"\0" * 60
        candidate = self.commit("batch-commits-a-program", {"tools/extra.o": program})
        answer = runs.product(self.root, product, [{**self.entry("candidate"), "commit": candidate, "original": reference["tree"]}],
                              budget=300)["renders"]["candidate"]
        self.assertEqual(answer["build"]["products_removed_files"], [{"path": "tools/extra.o", "reason": "compiled_file"}])
        self.assertEqual(answer["commands"]["film"]["outputs"][FILM]["digest"],
                         reference["commands"]["film"]["outputs"][FILM]["digest"])


class SendTests(unittest.TestCase):
    """What a batch is asked with, on a node and here."""

    PRODUCT = {"kind": "video", "build": [{"argv": ["make"], "timeout": 900}],
               "commands": [{"id": "small", "tier": "probe", "argv": ["./render.sh", "384"], "outputs": ["out/a.mp4"], "gpus": 0,
                             "timeout": 600, "cpus": 4},
                            {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/b.mp4"], "gpus": 1,
                             "timeout": 3000, "cpus": 16},
                            {"id": "other", "tier": "full", "argv": ["./render.sh", "8"], "outputs": ["out/c.mp4"], "gpus": 0,
                             "timeout": 60, "cpus": 64}]}
    RENDERS = [{"name": "one", "commit": "a" * 40, "commands": ["small", "film"]},
               {"name": "two", "commit": "a" * 40, "commands": ["small"]}]
    # Each command of each render: its export, the build, its run and the reading of what it wrote.
    SECONDS = [runs.EXPORT_SECONDS + 900 + 600 + runs.FINGERPRINT_SECONDS, runs.EXPORT_SECONDS + 900 + 3000 + runs.FINGERPRINT_SECONDS,
               runs.EXPORT_SECONDS + 900 + 600 + runs.FINGERPRINT_SECONDS]
    NODE = {"machine": "x86_64", "flags": "a" * 64}

    @staticmethod
    def answered(renders, tools="7.0.2", **more):
        """What a batch of the renders ``renders`` answers (product_runs.product), every command rendered."""
        return {"node": SendTests.NODE, "sandbox": "bwrap", "tools": {"version": tools, "build": "b" * 64}, "seconds": 2.0,
                "reason": None, **more,
                "renders": {entry["name"]: {
                    "build": {"status": "built", "where": []}, "seconds": 1.0,
                    "commands": {name: {"id": name, "status": "rendered", "intermediates": {"out/%s-part.mp4" % name: {}}}
                                 for name in entry["commands"]},
                    "tree": {"compiled": {}, "products": ["out/%s.mp4" % name for name in entry["commands"]]}}
                    for entry in renders}}

    def test_a_node_is_asked_for_the_batchs_time_its_most_processors_and_its_gpus(self):
        asked = []

        class Remote:
            def batch_seconds(self, seconds):
                return 1000.0

            def call(self, function, seconds, **arguments):
                asked.append((function, seconds, arguments))
                return {"answered": "there"}

        kind = {"machine": "x86_64", "flags": "f" * 64}
        with patch.object(check_executor, "remote", return_value=Remote()), \
                patch.object(runs, "product", side_effect=AssertionError("rendered here")):
            answer = runs.send("/repository", self.PRODUCT, self.RENDERS, time.time() + 86400, kind=kind, limits={"processes": 64})
        # Each command of each render is a batch of its own: one export, one build and one run are asked for.
        self.assertEqual([(function, seconds, [(entry["name"], entry["commands"]) for entry in arguments["renders"]])
                          for function, seconds, arguments in asked],
                         [("product", self.SECONDS[0], [("one", ["small"])]), ("product", self.SECONDS[1], [("one", ["film"])]),
                          ("product", self.SECONDS[2], [("two", ["small"])])])
        self.assertEqual(answer["answered"], "there")
        function, seconds, arguments = asked[1]
        self.assertEqual((arguments["root"], arguments["block"], arguments["kind"], arguments["limits"]),
                         ("/repository", self.PRODUCT, kind, {"processes": 64}))
        # The processors its command declares, and the command as a check, for the GPUs the executor reads of it.
        self.assertEqual([(arguments["cpus"], [(check["name"], check.get("gpus")) for check in arguments["checks"]])
                          for _, _, arguments in asked],
                         [(4, [("product-command-small", None)]), (16, [("product-command-film", 1)]),
                          (4, [("product-command-small", None)])])
        self.assertEqual(arguments["budget"], 1000.0 - 120)  # what the scheduler gives the batch, less its own start and end
        self.assertEqual(json.loads(json.dumps(arguments)), arguments)
        # Never more than the job has left.
        with patch.object(check_executor, "remote", return_value=Remote()):
            runs.send("/repository", self.PRODUCT, self.RENDERS, time.time() + 500)
        self.assertLessEqual(asked[-1][1], 500)
        self.assertLessEqual(asked[-1][2]["budget"], 500)

    def sent(self, answers=None, renders=None, **more):
        """Send ``renders`` through a scheduler whose batches answer ``answers(index, the batch's renders)``:
        (the answer of the sending, what each batch was asked)."""
        asked = []

        class Remote:
            def batch_seconds(self, seconds):
                return seconds + 120

            def call(self, function, seconds, **arguments):
                asked.append(arguments)
                return (answers or (lambda index, renders: SendTests.answered(renders)))(len(asked) - 1, arguments["renders"])

        with patch.object(check_executor, "remote", return_value=Remote()), \
                patch.object(runs, "product", side_effect=AssertionError("rendered here")):
            return runs.send("/repository", self.PRODUCT, renders or self.RENDERS, time.time() + 86400, **more), asked

    def test_the_batches_of_one_sending_are_one_answer_of_one_kind_of_node(self):
        renders = [{"name": "one", "commit": "a" * 40, "commands": ["small", "film"], "trace": True},
                   {"name": "two", "commit": "a" * 40, "commands": ["small", "film"], "look": "one"}]
        envelopes = {"film:out/b.mp4": ["/kept/1/b.mp4", "/kept/2/b.mp4"]}
        answer, asked = self.sent(lambda index, renders: self.answered(renders, **({"envelopes": {"measured": index}} if index == 3 else {})),
                                  renders, envelopes=envelopes)
        self.assertEqual(len(asked), 4)
        # One answer: each render with the commands of its batches, one build record, the paths of both trees.
        self.assertEqual({name: sorted(found["commands"]) for name, found in answer["renders"].items()},
                         {"one": ["film", "small"], "two": ["film", "small"]})
        self.assertEqual((answer["renders"]["one"]["tree"]["products"], answer["renders"]["one"]["seconds"], answer["seconds"]),
                         (["out/film.mp4", "out/small.mp4"], 2.0, 8.0))
        self.assertEqual((answer["node"], answer["tools"]["version"], answer["reason"]), (self.NODE, "7.0.2", None))
        # No kind was named: the first batch goes where the scheduler puts it, every later one to its kind of node.
        self.assertEqual([arguments["kind"] for arguments in asked], [None, self.NODE, self.NODE, self.NODE])
        # A render that is told to look where an earlier one found files is told those files, command by command.
        self.assertEqual([arguments["renders"][0].get("look") for arguments in asked],
                         [None, None, {"small": ["out/small-part.mp4"], "film": ["out/film-part.mp4"]},
                          {"small": ["out/small-part.mp4"], "film": ["out/film-part.mp4"]}])
        # What the renders of the original differ in is measured by the last batch, when all of them are kept.
        self.assertEqual([arguments.get("envelopes") for arguments in asked], [None, None, None, envelopes])
        self.assertEqual(answer["envelopes"], {"measured": 3})
        # A kind the caller names is every batch's, and so is what the caller hides from every command.
        _, asked = self.sent(kind={"machine": "arm"}, hide=["/state", Path("/original")])
        self.assertEqual([(arguments["kind"], arguments["hide"]) for arguments in asked],
                         [({"machine": "arm"}, ["/state", "/original"])] * 3)
        self.assertNotIn("hide", self.sent()[1][0])
        # Reading the kept reference again with another decoder is given its time, where the caller says it will
        # be read: for each kept file of the batch's command what reading one command's output may take.
        kept = {"small": {"out/a.mp4": {"media": ["/kept/1/a.mp4", "/kept/2/a.mp4"]}, "out/part.mp4": {"media": ["/kept/1/part.mp4"]}},
                "film": {"out/b.mp4": {"media": ["/kept/1/b.mp4"]}}}
        plain, _ = (self.sent(renders=[{**self.RENDERS[1], "kept": kept}])[1][0], None)
        again, _ = (self.sent(renders=[{**self.RENDERS[1], "kept": kept, "reread": True}])[1][0], None)
        self.assertEqual(again["budget"] - plain["budget"], 3 * runs.FINGERPRINT_SECONDS)

    def test_every_measurement_of_a_batch_is_given_no_more_time_than_the_batch_has_left(self):
        from nanolize import product_tolerance
        seen = {}

        def magnitude(reference, made, tools=None, block=1, timeout=None):
            seen["magnitude"] = timeout
            return [(0.0, 0), (0.5, 3)]

        def judge(envelope, references, made, tools=None, timeout=None):
            seen["judge"] = timeout
            return {"within": True}

        def envelope(paths, tools=None, timeout=None):
            seen["envelope"] = timeout
            return {"schema": 1}

        found = {"commands": {"film": {"outputs": {"out/b.mp4": {"digest": "x" * 64}}, "intermediates": {}}}}
        against = {"film": {"out/b.mp4": {"digests": ["y" * 64], "media": ["/kept/1/b.mp4"], "envelope": {"schema": 1}}}}
        with patch.object(product_video, "magnitude", side_effect=magnitude), patch.object(product_tolerance, "judge", side_effect=judge):
            runs._judged("/tree", found, against, None, time.monotonic() + 50)
        judged = found["commands"]["film"]["judged"]["out/b.mp4"]
        self.assertEqual((judged["magnitude"]["frames_differing"], judged["tolerance"]), (1, {"within": True}))
        self.assertTrue(0 < seen["magnitude"] <= 50 and 0 < seen["judge"] <= 50, seen)
        with patch.object(product_tolerance, "envelope", side_effect=envelope), \
                patch.object(runs, "sandbox", return_value="bwrap"), patch.object(product_video, "tools", return_value={"version": "7"}):
            answer = runs.product("/repository", self.PRODUCT, [], budget=40, envelopes={"film:out/b.mp4": ["/kept/1", "/kept/2"]})
        self.assertEqual(answer["envelopes"], {"film:out/b.mp4": {"schema": 1}})
        self.assertTrue(0 < seen["envelope"] <= 40, seen)
        # With no time left no decoder is started, and the measurement says so.
        with self.assertRaises(TimeoutError):
            runs._left(time.monotonic() - 1)
        with patch.object(product_tolerance, "envelope", side_effect=AssertionError("started")), \
                patch.object(runs, "sandbox", return_value="bwrap"), patch.object(product_video, "tools", return_value={"version": "7"}):
            answer = runs.product("/repository", self.PRODUCT, [], budget=0, envelopes={"film:out/b.mp4": ["/kept/1", "/kept/2"]})
        self.assertRegex(answer["envelopes"]["film:out/b.mp4"]["error"], "time ended")

    def test_the_answers_for_two_commands_of_one_render_are_one_answer(self):
        def found(name, status="built", **more):
            return {"build": {"status": status, "where": []}, "seconds": 1.5, "commands": {name: {"id": name, "status": "rendered"}},
                    "tree": {"compiled": {"lib/%s.o" % name: name * 64}, "products": ["out/%s.mp4" % name, "build/tool"]}, **more}

        united = runs._united(found("a"), found("b"))
        self.assertEqual((sorted(united["commands"]), united["seconds"], united["build"]["status"]), (["a", "b"], 3.0, "built"))
        self.assertEqual(united["tree"], {"compiled": {"lib/a.o": "a" * 64, "lib/b.o": "b" * 64},
                                          "products": ["build/tool", "out/a.mp4", "out/b.mp4"]})
        self.assertEqual(runs._united(None, found("a")), found("a"))
        # A build that did not pass is the one the render's answer shows, whichever command's export it was in.
        self.assertEqual([runs._united(*pair)["build"]["status"] for pair in
                          ((found("a"), found("b", "failed")), (found("a", "timed_out"), found("b")))], ["failed", "timed_out"])
        # A candidate's render has no tree of its own to say; an export that could not be made stands for the render.
        candidate = {key: value for key, value in found("a").items() if key != "tree"}
        self.assertNotIn("tree", runs._united(candidate, {key: value for key, value in found("b").items() if key != "tree"}))
        gone = {"reason": "export_unavailable"}
        self.assertEqual((runs._united(found("a"), gone), runs._united(gone, found("b"))), (gone, gone))

    def test_a_sending_ends_with_the_first_batch_that_rendered_nothing_and_with_one_of_another_decoder(self):
        def other_kind(index, renders):
            return self.answered(renders) if index == 0 else {"node": {"machine": "arm"}, "tools": None, "seconds": 0.0,
                                                               "reason": "other_node_kind", "renders": {}}

        answer, asked = self.sent(other_kind)
        self.assertEqual((len(asked), answer["reason"], sorted(answer["renders"]["one"]["commands"])), (2, "other_node_kind", ["small"]))

        def no_sandbox(index, renders):
            return {"node": self.NODE, "tools": None, "seconds": 0.0, "reason": "sandbox_missing", "detail": "No usable sandbox",
                    "renders": {}}

        answer, asked = self.sent(no_sandbox)
        self.assertEqual((len(asked), answer["reason"], answer["detail"]), (1, "sandbox_missing", "No usable sandbox"))
        # Fingerprints of two decoders are not compared: a batch of another decoder is no part of the answer.
        answer, asked = self.sent(lambda index, renders: self.answered(renders, tools="7.0.2" if index == 0 else "6.1"))
        self.assertEqual((len(asked), answer["reason"]), (2, "decoder_changed"))
        self.assertIn(answer["reason"], runs.REASONS)
        self.assertIn("another decoder", answer["detail"])
        # One command of one render is one batch, as it is without a scheduler's batches to join.
        answer, asked = self.sent(renders=self.RENDERS[1:])
        self.assertEqual((len(asked), answer), (1, self.answered(self.RENDERS[1:])))

    def test_a_job_whose_checks_run_here_renders_here_with_the_same_arguments(self):
        seen = []

        def here(root, **arguments):
            seen.append((root, arguments))
            return {"answered": "here"}

        class Fallen:  # a job whose probe fell back: the node answers nothing, the caller runs the batch
            def batch_seconds(self, seconds):
                return seconds

            def call(self, function, seconds, **arguments):
                return None

        for remote in (None, Fallen()):
            with self.subTest(remote=remote), patch.object(check_executor, "remote", return_value=remote), \
                    patch.object(runs, "product", side_effect=here):
                self.assertEqual(runs.send("/repository", self.PRODUCT, self.RENDERS[1:], time.time() + 86400), {"answered": "here"})
                root, arguments = seen.pop()
                self.assertEqual((root, arguments["budget"], arguments["cpus"], arguments["kind"]),
                                 (Path("/repository"), runs.EXPORT_SECONDS + 900 + 600 + runs.FINGERPRINT_SECONDS, 4, None))


class Recording(fixture.Scheduler):
    """A scheduler that keeps what each batch was asked (``asked``) and what its node answered (``answered``)."""

    def __init__(self, **options):
        super().__init__(**options)
        self.asked, self.answered = [], []

    def __call__(self, argv):
        if argv[0] != "sbatch":
            return super().__call__(argv)
        batch = Path(argv[-1]).parent
        self.asked.append(json.loads((batch / "request.json").read_text()))
        value = super().__call__(argv)
        result = batch / "result.json"
        self.answered.append(json.loads(result.read_text()) if result.is_file() else None)
        return value


class KindTests(unittest.TestCase):
    """The kind of node a product job's renders are held to names the instruction sets of its processor."""
    resolve, executor, state, batches = (fixture.NodeTests.resolve, fixture.NodeTests.executor, fixture.NodeTests.state,
                                         fixture.NodeTests.batches)
    BLOCK = {"kind": "video", "build": [], "commands": [{"id": "film", "tier": "full", "argv": ["true"], "outputs": ["out/a.mp4"],
                                                          "gpus": 0, "timeout": 60}]}

    def setUp(self):
        fixture.NodeTests.setUp(self)

    def test_the_digest_of_a_processors_instruction_sets_is_of_what_it_names_whatever_the_order(self):
        def digest(text):
            path = self.base / "cpuinfo"
            path.write_text(text)
            return check_executor.cpu_flags(str(path))
        one = digest("processor\t: 0\nmodel name\t: A CPU\nflags\t\t: fpu sse2 avx2\n\nprocessor\t: 1\nflags\t\t: fpu\n")
        self.assertRegex(one, r"\A[0-9a-f]{64}\Z")
        self.assertEqual(digest("model name\t: A CPU\nflags\t\t: avx2 fpu  sse2\n"), one)  # the first block's, in any order
        self.assertNotEqual(digest("model name\t: A CPU\nflags\t\t: fpu sse2 avx2 avx512f\n"), one)  # one model, another set
        self.assertEqual(digest("CPU implementer\t: 0x41\nFeatures\t: fp asimd\n"), digest("Features : asimd fp\n"))
        self.assertIsNone(digest("model name\t: A CPU\n"))
        self.assertIsNone(check_executor.cpu_flags(str(self.base / "none")))

    def test_two_nodes_are_one_kind_by_their_instruction_sets_only_where_the_expected_kind_names_them(self):
        here = dict(fixture.HERE)
        self.assertNotIn("flags", check_executor.NODE_IDENTITY)  # what every other job's kind of node is made of
        self.assertTrue(check_executor.same_kind(here, {**here, "flags": "a"}))
        self.assertTrue(check_executor.same_kind({**here, "flags": "a"}, {**here, "flags": "a"}))
        self.assertFalse(check_executor.same_kind({**here, "flags": "a"}, {**here, "flags": "b"}))
        self.assertFalse(check_executor.same_kind({**here, "flags": "a"}, here))  # a node that does not say is not that kind

    def test_a_batch_of_renders_asks_for_the_processors_of_its_commands(self):
        def asked(settings, request):
            return check_executor.SlurmExecutor._cpus(SimpleNamespace(settings=settings, _pool=lambda request: 1), request)
        renders = {"function": "product", "arguments": {"cpus": 16}}
        self.assertEqual((asked({}, renders), asked({"cpus": 4}, renders), asked({"cpus": 32}, renders)), (16, 16, 32))
        self.assertEqual((asked({"workers": 3}, {"function": "product", "arguments": {"cpus": None}}),
                          asked({}, {"function": "run_each", "arguments": {"cpus": 16}})), (3, 1))

    def render(self, scheduler, kind):
        return self.executor(scheduler).call("product", 60, root=str(self.root), block=self.BLOCK, renders=[], budget=30, kind=kind,
                                             checks=[runs.check(self.BLOCK, self.BLOCK["commands"][0])])

    def test_a_node_that_names_other_instruction_sets_runs_nothing_of_the_batch_and_is_left_out(self):
        self.resolve()
        scheduler = Recording(node={"SLURMD_NODENAME": "cpu-b07"})
        other = {**fixture.HERE, "flags": "0" * 64}
        value = self.render(scheduler, other)
        submitted = scheduler.ran("sbatch")
        self.assertEqual(len(submitted), check_executor.OTHER_NODE_TRIES + 1)
        for later in submitted[1:-1]:
            self.assertIn("--exclude=cpu-b07", later)
        # Every attempt named the kind with its instruction sets, and each node said its own and ran nothing.
        self.assertEqual([request.get("node") for request in scheduler.asked], [other] * check_executor.OTHER_NODE_TRIES + [None])
        mine = check_executor.cpu_flags()
        self.assertEqual([(answer["value"], answer.get("other_node"), answer["node"]["flags"]) for answer in scheduler.answered[:-1]],
                         [(None, True, mine)] * check_executor.OTHER_NODE_TRIES)
        # The job's own request then lands where it lands: the batch itself is held to the kind, and renders nothing.
        self.assertEqual((value["reason"], value["renders"], value["node"]["flags"]),
                         ("other_node_kind", {}, check_executor.cpu_flags()))
        self.assertEqual(self.state()["node"], fixture.HERE)  # the job's kind of node is what it was: no instruction sets

    def test_a_node_of_the_kind_takes_the_batch_at_once_and_no_other_batchs_node_says_its_instruction_sets(self):
        self.resolve()
        scheduler = Recording(node={"SLURMD_NODENAME": "cpu-b07"})
        mine = {**fixture.HERE, "flags": check_executor.cpu_flags()}
        value = self.render(scheduler, mine)
        self.assertEqual(len(scheduler.ran("sbatch")), 1)
        # It went on to its renders (of which it has none), as far as this machine has what a render needs.
        self.assertIn(value["reason"], (None, "product_tool_missing", "sandbox_missing"))
        self.assertEqual((value["renders"], scheduler.asked[0]["node"], scheduler.answered[0]["node"]["flags"]),
                         ({}, mine, mine["flags"]))
        # A batch of renders that is held to no kind yet (the reference's own), and a batch of checks: as every batch was.
        self.render(scheduler, None)
        self.executor(scheduler).call("run_each", 10, root=str(self.root), checks=[fixture.passing("plain")], stop=None)
        self.assertEqual([request["function"] for request in scheduler.asked], ["product", "product", "run_each"])
        self.assertEqual([request.get("node") for request in scheduler.asked[1:]], [fixture.HERE, fixture.HERE])
        for answer in scheduler.answered[1:]:
            self.assertEqual(sorted(answer["node"]), sorted([*fixture.HERE, "release"]))  # no instruction sets
        self.assertEqual(self.state()["node"], fixture.HERE)

    def test_the_batch_function_is_the_one_a_node_calls(self):
        self.assertEqual(check_worker.FUNCTIONS["product"], "product_runs")
        self.assertTrue(callable(runs.product))


class EnvironmentTests(unittest.TestCase):
    def test_a_jobs_worker_carries_the_verifiers_decoder_and_no_check_is_given_it(self):
        named = {"NANOLIZE_FFMPEG": "/tools/ffmpeg", "NANOLIZE_FFPROBE": "/tools/ffprobe"}
        with patch.dict(os.environ, named):
            worker = execution._worker_environment(scheduler=False)
            self.assertEqual({name: worker.get(name) for name in named}, named)
            with runtime_guard.inheriting_environment(worker):
                env = runtime_guard.check_environment({"name": "render", "argv": ["true"]})
        self.assertEqual([name for name in env if name.startswith("NANOLIZE_FF")], [])
        self.assertEqual(env["PATH"], worker["PATH"])  # and nothing else of the worker's is taken from a check


if __name__ == "__main__":
    unittest.main()
