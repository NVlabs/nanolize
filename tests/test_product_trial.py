# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The trial of a product before its job (product_trial): what ``prepare_product`` answers.

The sample film (docs/examples/product_video) is the repository. The trial renders the block's probe
command twice on the commit, where a job's checks would run, and says whether the two are the same
film, which files the renders needed, what a host corrects a block by when a render does not make
its output, and where the manifest is. The call does not render: a worker of its own does, and the
same call with the trial's id reads on. Where the block asks for it (it does unless it says
``"accept": "exact"``), the traced render is asked for the pictures its encoder reads, and the
answer says what a job of the block would be compared by (``acceptance``): the pictures project
(product_pictures) by its pictures, the sample film, whose frames never are files, by the films
themselves, with the reason. The tests that render skip themselves where the sample cannot be
rendered.
"""
import contextlib
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import product_pictures as pictures
import product_sample as sample
import test_check_executor as fixture
import test_product_runs as render_tests
from nanolize import (check_executor, check_trial, code_size, product_contract, product_runs, product_trace,
                      product_trial as trial,
                      product_video, stop)
from nanolize.check_executor import SlurmExecutor

MISSING = sample.missing()
SMALL, FILM = "out/film-32.mp4", "out/film-64.mp4"
SEGMENTS = ["out/a.mp4", "out/b.mp4", "out/score.wav"]
BROKEN = "int broken(void) {\n  return 1 +;\n}\n"  # the compiler's error is at line 2
# What a command of the sample (timeout 120) is given beside its render where the render is asked for the pictures
# its encoder reads (product_runs._longer): packing them, measuring them, and the encoder step once more.
# What a render that is asked for its pictures is given beside, for a command of the sample (120 s): packing and
# measuring them, and the encoder step run again as often as a freeze runs it.
PICTURES = 2 * product_runs.FINGERPRINT_SECONDS + product_runs.ENCODES * 120
NO_PICTURES = pictures.missing()


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.com", *arguments],
                          check=True, capture_output=True, text=True).stdout.strip()


def block(*commands, **more):
    """The sample's block as a manifest states it (the probe and the full command where none is named), with
    the verifier's ffmpeg as the render's."""
    commands = commands or ({"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": [SMALL],
                             "timeout": 120},
                            {"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120})
    return {"kind": "video", "env": {"FFMPEG": product_video.tools()["ffmpeg"]}, "commands": list(commands), **more}


def traced(record):
    return record.get("trace") == "strace"


@unittest.skipIf(MISSING, MISSING)
class Trial(unittest.TestCase):
    """The sample project, committed; a state beside it. Each test's workers are ended before its folder goes."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root, self.state = self.base / "repository", self.base / "state"
        self.head = sample.project(self.root)
        patcher = patch.dict(os.environ, {check_executor.ENVIRONMENT: "local"})  # a worker inherits it: no scheduler
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.ended)
        render_tests.unconfined_where_no_sandbox(self)  # a render of this process; a worker's own needs the program

    def ended(self, limit=60):
        workers = [worker for worker in check_trial._WORKERS if worker.poll() is None]
        for worker in workers:
            worker.terminate()
        for worker in workers:
            try:
                worker.wait(limit)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(limit)

    def commit(self, files):
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "changed")
        return git(self.root, "rev-parse", "HEAD")

    def run_trial(self, product=None, **more):
        more.setdefault("allow_execution", True)
        return trial.run(self.root, product or block(), more.pop("state_root", self.state), **more)

    def folders(self):
        home = self.state / "jobs" / trial.DIRECTORY
        return sorted(folder.name for folder in home.iterdir() if folder.is_dir()) if home.is_dir() else []


class RunTests(Trial):
    def test_the_probe_is_rendered_twice_on_the_commit_and_the_answer_says_what_the_film_needs(self):
        with patch.object(product_runs, "product", wraps=product_runs.product) as batch:
            record = self.run_trial()
        # One batch here: EVERY declared command once under a trace, each in an export of the commit of its own (the
        # need set and the units are of all of them), then the compared command a second time, told what its first
        # render found between its steps, as the second render of a job's reference is.
        (root,), sent = batch.call_args.args, batch.call_args.kwargs
        self.assertEqual((batch.call_count, root, sent["block"]["commands"][0]["id"], sent["kind"]),
                         (1, self.root, "film-small", None))
        # The first render is asked for the pictures its encoder reads, as the first render of a job's freeze is (the
        # block asks to be compared by them unless it says otherwise); the second is not: the freeze decides.
        self.assertEqual(sent["renders"], [{"name": "first", "commit": self.head, "commands": ["film-small", "film"], "trace": True,
                                            "visual": True},
                                           {"name": "second", "commit": self.head, "commands": ["film-small"], "look": "first"}])
        # The batch's time is its three renders' and, for each command of the render that is asked for its pictures,
        # what packing and measuring them and the encoder step run again are given (product_runs._longer).
        self.assertEqual(sent["budget"], 3 * (product_runs.EXPORT_SECONDS + 120 + product_runs.FINGERPRINT_SECONDS) + 2 * PICTURES)
        self.assertEqual(2 * PICTURES, product_runs._longer(sent["block"], sent["renders"][0]))
        # The traced render of every declared command is a row of the answer.
        self.assertEqual([(row["id"], row["tier"], row["status"], row["where"]) for row in record["commands"]],
                         [("film-small", "probe", "rendered", "local"), ("film", "full", "rendered", "local")])
        self.assertEqual((record["status"], record["operation"], record["command"], record["tier"], record["git_head"]),
                         ("ready", "product_trial", "film-small", "probe", self.head))
        self.assertEqual([(row["status"], row["where"], sorted(row)) for row in record["renders"]],
                         [("rendered", "local", ["seconds", "status", "where"])] * 2)
        self.assertIs(record["reproducible"], True)
        self.assertNotIn("difference", record)
        self.assertEqual((record["where"]["kind"], record["where"]["node"]), ("local", product_runs.here()))
        # The decoder by its release and by what it was built of, as a job's contract holds it.
        self.assertEqual(record["tools"], {"ffmpeg": product_video.tools()["version"], "build": product_video.tools()["build"]})
        # What one comparison of a candidate takes: at the compared command the slower of its two renders, whole; at
        # the tier full what every full command's render took.
        self.assertEqual(record["comparison_seconds"], {"probe": max(row["seconds"] for row in record["renders"]),
                                                        "full": record["commands"][1]["seconds"]})
        self.assertTrue(0 < record["comparison_seconds"]["probe"] and 0 < record["comparison_seconds"]["full"])
        self.assertEqual(record["renders"][0]["seconds"], record["commands"][0]["seconds"])  # each command by its own time
        # The record is kept in the review's state, and nothing was written into the checkout.
        kept = self.state / "jobs" / trial.DIRECTORY / record["trial_id"] / trial.RECORD
        self.assertEqual((record["record_path"], json.loads(kept.read_text())), (str(kept), record))
        self.assertEqual((git(self.root, "status", "--porcelain", "--ignored"), git(self.root, "rev-parse", "HEAD")),
                         ("", self.head))
        if not traced(record):
            self.skipTest("no trace where this test runs: " + str(record.get("trace_reason")))
        # The need set is what the renders read, with the command's own script; the rest is left out.
        self.assertEqual((record["need"]["listed"], record["need"]["files"]), (sorted(sample.USED), len(sample.USED)))
        encoder = code_size._tokenizer()
        self.assertEqual(record["need"]["tokens"],
                         sum(len(encoder.encode_ordinary((self.root / name).read_text())) for name in sample.USED))
        self.assertEqual(record["left_out"], {"files": len(sample.UNUSED), "listed": sorted(sample.UNUSED),
                                              "by_directory": {".": 1, "docs": 1, "src": 1, "tools": 1}})
        self.assertNotIn("trace_reason", record)

    def test_renders_that_differ_in_their_frames_are_not_reproducible_and_the_answer_says_from_which_frame(self):
        text = (self.root / "src" / "scene_b.c").read_text()
        self.assertEqual((text.count("to8(1.0 - r * 1.6)"), text.count("  int w = atoi")), (1, 1))
        # A scene that draws its noise from the system: no two renders of it are the same, in whatever process space.
        seeded = ('  unsigned seed = 0;\n  FILE *source = fopen("/dev/urandom", "rb");\n'
                  "  if (!source || fread(&seed, sizeof seed, 1, source) != 1) return 3;\n  fclose(source);\n  srand(seed);\n")
        self.commit({"src/scene_b.c": text.replace("  int w = atoi", seeded + "  int w = atoi")
                     .replace("to8(1.0 - r * 1.6)", "to8(1.0 - r * 1.6 + (rand() % 64) / 255.0)")})
        record = self.run_trial()
        self.assertEqual((record["status"], record["reproducible"]), ("ready", False))
        found = record["difference"]
        self.assertIs(found["structural"], False)
        film, = found["outputs"]
        picture = next(stream for stream in film["streams"] if stream["type"] == "video")
        self.assertEqual((film["path"], film["equal"], picture["units"], picture["first"]),
                         (SMALL, False, [2 * sample.SCENE, 2 * sample.SCENE], sample.SCENE))  # scene b is the second half
        self.assertEqual(record["notes"].count(trial.NOT_SAME), 1)
        self.assertNotIn(trial.STRUCTURAL, record["notes"])
        self.assertNotIn("digest", json.dumps(found))  # counts and frame numbers: no fingerprint of the original's film
        if traced(record):  # and of the segments both renders have, the one scene b wrote
            self.assertEqual(found["segments"], {"compared": 3, "differ": ["out/b.mp4"]})

    @unittest.skipIf(NO_PICTURES, NO_PICTURES)
    def test_a_film_that_is_encoded_from_picture_files_is_forecast_to_be_compared_by_them(self):
        shutil.rmtree(self.root)  # the sample's repository: the pictures project takes its place
        pictures.project(self.root)
        with patch.object(product_runs, "product", wraps=product_runs.product) as batch:
            record = self.run_trial(pictures.block())
        first, second = batch.call_args.kwargs["renders"]
        self.assertEqual((first["commands"], first.get("visual"), second["commands"], "visual" in second),
                         (["film"], True, ["film"], False))
        self.assertEqual((record["status"], record["reproducible"]), ("ready", True))
        if not traced(record):
            self.skipTest("no trace where this test runs: " + str(record.get("trace_reason")))
        # The traced render found the step that encodes the film from the pictures the render wrote, and that
        # step, run again, wrote the film again: a job of this block would be compared by them, and no note says
        # otherwise. The record is the kept one.
        self.assertEqual(record["acceptance"], {"asked": "visual", "mode": "visual", "why": None, "because": None})
        self.assertEqual(record["notes"], [])
        self.assertEqual(json.loads(Path(record["record_path"]).read_text())["acceptance"], record["acceptance"])

    def test_a_command_that_writes_its_film_elsewhere_says_which_output_is_missing_and_what_the_run_wrote(self):
        wrong = block({"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": ["out/film.mp4"],
                       "timeout": 120}, {"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120})
        record = self.run_trial(wrong, output=str(self.base / "manifest.json"))
        self.assertEqual((record["status"], record["reason"], record["reproducible"]), ("failed", "not_rendered", None))
        for row in record["renders"]:
            self.assertEqual((row["status"], row["missing"]), ("output_missing", [{"path": "out/film.mp4", "why": "not_made"}]))
        for absent in ("need", "left_out", "units", "manifest_path", "comparison_seconds", "acceptance"):
            self.assertNotIn(absent, record)
        self.assertFalse((self.base / "manifest.json").exists())
        if not product_trace.usable()[0]:
            self.skipTest("no trace where this test runs")
        self.assertEqual(record["renders"][0]["written_media"], ["out/a.mp4", "out/b.mp4", SMALL, "out/score.wav"])

    def test_a_command_that_fails_and_a_build_that_fails_show_their_last_lines_and_the_compilers_place(self):
        failing = block({"id": "film", "argv": ["sh", "-c", "echo before; echo the reason >&2; exit 3"], "outputs": [SMALL],
                         "timeout": 60})
        record = self.run_trial(failing)
        self.assertEqual((record["status"], record["reason"]), ("failed", "not_rendered"))
        self.assertEqual([(row["status"], row["shown"]) for row in record["renders"]], [("failed", ["before", "the reason"])] * 2)
        self.commit({"src/broken.c": BROKEN})
        broken = block(build=[{"argv": ["cc", "-c", "-o", "broken.o", "src/broken.c"], "timeout": 120}])
        record = self.run_trial(broken)
        row = record["renders"][0]
        self.assertEqual((record["status"], row["status"], row["places"]), ("failed", "build_failed", [{"file": "src/broken.c", "line": 2}]))
        self.assertTrue(any("broken.c" in line for line in row["shown"]), row["shown"])

    def test_a_machine_without_the_decoder_fails_with_the_sentence_that_names_it(self):
        product = block()
        with patch.dict(os.environ, {"NANOLIZE_FFMPEG": str(self.base / "no-ffmpeg")}):
            record = self.run_trial(product)
        self.assertEqual((record["status"], record["reason"], record["renders"]), ("failed", "product_tool_missing", []))
        self.assertIn("NANOLIZE_FFMPEG", record["detail"])

    def test_a_machine_without_a_sandbox_program_fails_the_trial_before_a_job_would_render_nothing(self):
        from nanolize import check_sandbox
        with patch.object(product_runs, "sandbox", render_tests.SANDBOX_FUNCTION), patch.object(check_sandbox, "program", return_value=None):
            record = self.run_trial(block())
        self.assertEqual((record["status"], record["reason"], record["renders"]), ("failed", "sandbox_missing", []))
        self.assertIn("confined or not at all", record["detail"])
        self.assertIn("sandbox_missing", trial.REASONS)

    def test_what_a_trial_is_refused_for_is_said_before_anything_runs_or_is_made(self):
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered")):
            with self.assertRaisesRegex(PermissionError, "allow_execution=True"):
                trial.run(self.root, block(), self.state)
            with self.assertRaisesRegex(PermissionError, "allow_execution=True"):
                trial.prepare(self.root, block(), str(self.state))
            for product, said in (({**block(), "commands": []}, "Manifest product"), ({"kind": "film"}, "Manifest product")):
                with self.assertRaisesRegex(ValueError, said):
                    self.run_trial(product)
            with self.assertRaisesRegex(ValueError, "check_executor"):
                self.run_trial(executor={"kind": "cloud"})
            with self.assertRaisesRegex(ValueError, "outside the original repository"):
                self.run_trial(state_root=self.root / "state")
            there = self.base / "there.json"
            there.write_text("{}")
            for output, said in ((self.root / "manifest.json", "outside the repository"), (there, "already exists"),
                                 (self.base / "manifest.txt", ".json extension")):
                with self.assertRaisesRegex(ValueError, said):
                    self.run_trial(output=str(output))
            bare = self.base / "no-commit"
            bare.mkdir()
            with self.assertRaisesRegex(ValueError, "no Git checkout"):
                trial.run(bare, block(), self.state, allow_execution=True)
        self.assertFalse(self.state.exists())  # a refused trial made nothing
        self.assertEqual(there.read_text(), "{}")


    def test_a_block_of_two_different_films_gets_the_need_set_and_the_units_of_both(self):
        # A second film of the repository, with a script and a scene program of its own: no file of it is read by
        # the first film's command.
        scene = (self.root / "src" / "scene_a.c").read_text()
        self.assertEqual(scene.count("0.2 * sin(t)"), 1)
        (self.root / "src" / "scene_c.c").write_text(scene.replace("0.2 * sin(t)", "0.4 * sin(t)"))
        (self.root / "other.sh").write_text(
            '#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nFFMPEG=${FFMPEG:-ffmpeg}\nmkdir -p build out\n'
            'cc -O2 -o build/scene_c src/scene_c.c -lm\n'
            './build/scene_c 64 32 0 24 | "$FFMPEG" -nostdin -v error -y -f rawvideo -pix_fmt rgb24 -s 64x32 -framerate 24 '
            '-i pipe:0 -sws_flags accurate_rnd+bitexact -c:v libx264 -preset medium -threads 1 -crf 15 -pix_fmt yuv420p '
            'out/other-64.mp4\n')
        (self.root / "other.sh").chmod(0o755)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "a second film")
        record = self.run_trial(block({"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120},
                                      {"id": "other", "argv": ["./other.sh"], "outputs": ["out/other-64.mp4"], "timeout": 120}),
                                output=str(self.base / "two-films.json"))
        # No probe: the first full command is the one that is compared; both are traced, and both are rows.
        self.assertEqual((record["status"], record["command"], [(row["id"], row["status"]) for row in record["commands"]]),
                         ("ready", "film", [("film", "rendered"), ("other", "rendered")]))
        self.assertEqual(record["comparison_seconds"]["full"], round(sum(row["seconds"] for row in record["commands"]), 3))
        if not traced(record):
            self.skipTest("no trace where this test runs: " + str(record.get("trace_reason")))
        # The need set is what EITHER film's render read: the second film's files are needed, and are not left out.
        second = {"other.sh", "src/scene_c.c"}
        self.assertTrue({*second, "render.sh", "src/scene_a.c", "src/scene_b.c", "src/common.h"} <= set(record["need"]["listed"]),
                        record["need"]["listed"])
        self.assertFalse(second & set(record["left_out"]["listed"]), record["left_out"]["listed"])
        # ... and the units are cut from both films' graphs: the second film's scene is a unit's, its own program's,
        # so an author is called for it as for the first film's.
        owned = {path: entry["id"] for entry in json.loads(Path(record["manifest_path"]).read_text())["capabilities"]
                 for path in entry.get("paths") or ()}
        self.assertTrue({"src/scene_c.c", "src/scene_a.c", "src/scene_b.c"} <= set(owned), owned)
        self.assertEqual(len({owned["src/scene_a.c"], owned["src/scene_b.c"], owned["src/scene_c.c"]}), 3)
        self.assertEqual(sum(unit["files"] for unit in record["units"]), len(owned))

    def test_a_block_the_review_would_refuse_is_refused_before_anything_is_rendered_with_the_reviews_words(self):
        from nanolize import execution_readiness
        # A film that lies in the checkout and is no file of the commit says nothing: the trial renders the commit.
        (self.root / "out").mkdir()
        (self.root / "out" / "film-32.mp4").write_bytes(b"a film nobody committed")
        self.assertEqual(execution_readiness.product_block_issues(self.root, product_contract.normalize(block()), head=self.head), [])
        # ... also one that is staged and not committed: the trial asks about the commit it renders, and goes on.
        git(self.root, "add", "-f", "out/film-32.mp4")
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered")), \
                self.assertRaisesRegex(AssertionError, "rendered"):
            self.run_trial(state_root=None)
        # The repository commits a film at the path its command writes: the review refuses such a block, so the
        # trial refuses it too, with the review's sentence, and renders nothing twice for it.
        git(self.root, "commit", "-q", "-m", "the film, committed")
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered")):
            for call in (self.run_trial, lambda: trial.prepare(self.root, block(), str(self.state), allow_execution=True)):
                with self.assertRaisesRegex(ValueError, r"would refuse it, so nothing was rendered\. Command film-small "
                                                        r"declares an output that is a file of the original"):
                    call()
            # A program that is no file of the commit, where the block has no build step that could make it.
            missing = block({"id": "film", "argv": ["./make-film.sh"], "outputs": ["out/other.mp4"], "timeout": 120})
            with self.assertRaisesRegex(ValueError, "starts ./make-film.sh, which is no file of the original"):
                self.run_trial(missing)
            # An output below a path that is a file of the commit.
            below = block({"id": "film", "argv": ["./render.sh"], "outputs": ["render.sh/film.mp4"], "timeout": 120})
            with self.assertRaisesRegex(ValueError, "below a path that is a file of the original"):
                self.run_trial(below)
        self.assertFalse(self.state.exists())  # a refused trial made nothing
        # What is said is the review's own audit of the block, word for word.
        issue, = execution_readiness.product_block_issues(self.root, product_contract.normalize(missing),
                                                          head=git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(issue["code"], "product_program_missing")
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered")), self.assertRaises(ValueError) as refused:
            self.run_trial(missing)
        self.assertTrue(str(refused.exception).endswith(issue["detail"]), str(refused.exception))


@unittest.skipIf(MISSING, MISSING)
class ReadingTests(Trial):
    """What the trial makes of one batch's answer: the batch is rendered once for the class and answered again."""

    @classmethod
    def setUpClass(cls):
        render_tests.unconfined_where_no_sandbox(cls)
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name).resolve() / "repository"
        head = sample.project(root)
        from nanolize import product_contract
        normal = product_contract.normalize(block())
        cls.value = product_runs.product(root, block=normal, renders=[
            {"name": "first", "commit": head, "commands": ["film-small", "film"], "trace": True, "visual": True},
            {"name": "second", "commit": head, "commands": ["film-small"], "look": "first"}], budget=600)
        cls.large = product_runs.product(root, block=normal, renders=[
            {"name": "first", "commit": head, "commands": ["film"], "trace": False}], budget=600)

    def answered(self, change=None, **more):
        """The record of a trial whose batch answers the class's renders, changed by ``change``."""
        value = copy.deepcopy(self.value)
        if change is not None:
            change(value)
        with patch.object(product_runs, "product", return_value=value):
            return self.run_trial(**more)

    def test_without_a_trace_every_tracked_file_is_needed_and_the_answer_says_why(self):
        def untraced(value):
            for found in value["renders"].values():
                for record in found["commands"].values():
                    record.update(trace="none", graph=None, intermediates={})
        with patch.object(product_trace, "usable", return_value=(False, "no strace here")):
            record = self.answered(untraced)
        every = sorted([*sample.USED, *sample.UNUSED])
        self.assertEqual((record["status"], record["trace"], record["trace_reason"]), ("ready", "none", "no strace here"))
        self.assertEqual((record["need"]["files"], record["need"]["listed"], record["left_out"]["files"],
                          record["left_out"]["by_directory"]), (len(every), every, 0, {}))
        self.assertIn(trial.UNTRACED, record["notes"])
        self.assertIs(record["reproducible"], True)  # the two films are still held against each other
        # Where the trace module itself gives no reason (it can trace, and this render could not be): the trial's own words.
        with patch.object(product_trace, "usable", return_value=(True, "")):
            self.assertEqual(self.answered(untraced)["trace_reason"], trial.UNTRACEABLE)
        # Where a command's trace log could not be read, the render's record says why, and the trial says it with
        # the command (the first such command of the block). It is said where the render ran, which may be a node,
        # so it comes before what this machine cannot trace.
        unread = "The trace log has more than 12000000 lines: the render started or opened too much to be followed."

        def too_long(value):
            untraced(value)
            value["renders"]["first"]["commands"]["film"]["trace_error"] = unread
        with patch.object(product_trace, "usable", return_value=(True, "")):
            self.assertEqual(self.answered(too_long)["trace_reason"], "command film: " + unread)
        with patch.object(product_trace, "usable", return_value=(False, "no strace here")):
            self.assertEqual(self.answered(too_long)["trace_reason"], "command film: " + unread)
            self.assertEqual(self.answered(untraced)["trace_reason"], "no strace here")
        # A trace that left no graph is no trace either; and the second render is never traced: the first one decides.
        def no_graph(value):
            value["renders"]["first"]["commands"]["film-small"].update(graph=None)
        self.assertEqual(self.answered(no_graph)["trace"], "none")
        # The need set is of every declared command's render: where the trace of a command that is not the compared
        # one left no graph, the trial has no trace either, and every tracked file is needed (the need set of the
        # other commands alone would leave that film's files out).
        def other_command_without_a_graph(value):
            value["renders"]["first"]["commands"]["film"].update(graph=None)
        partly = self.answered(other_command_without_a_graph)
        self.assertEqual((partly["status"], partly["trace"], partly["need"]["listed"]), ("ready", "none", every))
        whole = self.answered()
        self.assertNotIn("trace", self.value["renders"]["second"]["commands"]["film-small"])
        self.assertEqual(whole["trace"], self.value["renders"]["first"]["commands"]["film-small"]["trace"])

    def test_two_renders_that_differ_in_more_than_content_are_told_apart_from_two_that_differ_in_frames(self):
        other = self.large["renders"]["first"]["commands"]["film"]["outputs"][FILM]  # another picture size: a fact of the stream

        def another(value):
            value["renders"]["second"]["commands"]["film-small"]["outputs"][SMALL] = copy.deepcopy(other)
        record = self.answered(another)
        self.assertEqual((record["status"], record["reproducible"], record["difference"]["structural"]), ("ready", False, True))
        self.assertEqual((record["notes"].count(trial.STRUCTURAL), record["notes"].count(trial.NOT_SAME)), (1, 0))
        # A segment that is another while the films are the same is no reproducible render either.
        def segment(value):
            entry = value["renders"]["second"]["commands"]["film-small"]["intermediates"]
            if entry:  # the same segment with another content in one of its frames
                changed = copy.deepcopy(entry["out/b.mp4"]["fingerprint"])
                changed["units"][str(changed["streams"][0]["index"])][0][2] = "0" * 64
                changed["digest"] = product_video.digest(changed)
                entry["out/b.mp4"] = {**entry["out/b.mp4"], "digest": changed["digest"], "fingerprint": changed}
        record = self.answered(segment)
        if record["trace"] == "strace":
            self.assertEqual((record["reproducible"], record["difference"]["segments"], record["difference"]["structural"]),
                             (False, {"compared": 3, "differ": ["out/b.mp4"]}, False))
            self.assertTrue(all(entry["equal"] for entry in record["difference"]["outputs"]))
        # The trial decides as a job's freeze does (product_runs.held, alike). A segment that only the first render
        # leaves: the two differ in more than content, and such a block gives a job no reference.
        def lost(value):
            value["renders"]["second"]["commands"]["film-small"]["intermediates"].pop("out/b.mp4", None)
        record = self.answered(lost)
        if record["trace"] == "strace":
            self.assertEqual((record["reproducible"], record["difference"]["structural"], record["difference"]["segments"]),
                             (False, True, {"compared": 3, "differ": ["out/b.mp4"]}))
            self.assertEqual(record["notes"].count(trial.STRUCTURAL), 1)
        # A picture among the intermediates is no segment: one whose bytes differ between the renders (a time
        # written into it) says nothing of the film, at a freeze or here.
        def picture(value):
            for name, digest in (("first", "1" * 64), ("second", "2" * 64)):
                value["renders"][name]["commands"]["film-small"]["intermediates"]["out/frame.png"] = {"media": "image", "digest": digest}
        record = self.answered(picture)
        self.assertEqual((record["reproducible"], "difference" in record), (True, False))
        from nanolize.job_tools import product as job_product
        first, second = (self.value["renders"][name]["commands"]["film-small"] for name in ("first", "second"))
        self.assertEqual(job_product._files({"renders": {"1": {"commands": {"film-small": first}},
                                                         "2": {"commands": {"film-small": second}}}}, ["1", "2"], "film-small"),
                         {path: [found, product_runs.held(second).get(path)] for path, found in product_runs.held(first).items()})

    def test_what_a_job_would_be_compared_by_is_forecast_by_the_freezes_rule_and_a_note_says_why_not_by_pictures(self):
        from nanolize.job_tools import product as job
        visual = {"asked": "visual", "mode": "visual", "why": None, "because": None}
        # What a render says of an output that is encoded from pictures by a step that writes the film again.
        full = {"plan": {"step": 7, "pictures": ["out/frames/frame-0.png"], "inputs": []},
                "pack": {"pictures": 1, "picture": "64x32", "pix_fmt": "rgb24"}, "inputs": {}, "repeatable": True, "own": []}

        def pictured(said=(), then=None):
            """The class's batch whose first render says ``full`` of every output of every command, but of the
            commands of ``said`` ({id: its record, None for none at all}); ``then`` changes it further."""
            def change(value):
                for name, path in (("film-small", SMALL), ("film", FILM)):
                    record = value["renders"]["first"]["commands"][name]
                    record["visual"] = {path: copy.deepcopy(dict(said).get(name, full))}
                    if record["visual"][path] is None:
                        del record["visual"]
                if then is not None:
                    then(value)
            return change

        def forecast(record):
            """What a trial's record says a job would be compared by (what it asked, the mode, the reason as a code
            and in words), and its notes of why not by pictures."""
            return ({key: record["acceptance"][key] for key in ("asked", "mode", "why", "because")},
                    [note for note in record["notes"] if note.startswith(trial.NOT_PICTURES.partition("%s")[0])])

        def exact(why):
            return ({"asked": "visual", "mode": "exact", "why": why, "because": job.NOT_VISUAL[why]},
                    [trial.NOT_PICTURES % job.NOT_VISUAL[why]])

        # The sample film as it is: its frames reach the encoder through a pipe, so no picture ever is a file. A job
        # would compare the films themselves, and a note says so in the words a job's freeze says the reason with.
        record = self.answered()
        self.assertEqual(forecast(record), exact("no_pictures" if traced(record) else "no_trace"))
        self.assertIn("the film is not encoded from picture files", trial.NOT_PICTURES % job.NOT_VISUAL["no_pictures"])
        # Every output of every command encoded from pictures by a step that repeats: by the pictures, and no note.
        self.assertEqual(forecast(self.answered(pictured())), (visual, []))
        # ... of EVERY declared command, not of the compared one alone; and by what its record says or lacks, as a
        # freeze reads it (a render that says nothing of pictures was not traced).
        for said, why in (({"why": "no_encoder_command"}, "no_encoder_command"), ({**full, "repeatable": False}, "encoder_not_repeatable"),
                          ({key: full[key] for key in full if key != "pack"}, "pictures_unreadable"), (None, "no_trace"),
                          ({"error": "TimeoutError: the batch's time ended before this was measured"}, "not_measured")):
            with self.subTest(why=why):
                self.assertEqual(forecast(self.answered(pictured({"film": said}))), exact(why))
        # Where one output of one command gave the reason, the forecast names it and keeps what the render's record
        # said of it, as a job's contract does: which of the things a trace does not follow the render did ...
        accepted = self.answered(pictured({"film": {"why": "no_trace", "unseen": ["chroot", "mount"]}}))["acceptance"]
        self.assertEqual(sorted(accepted), ["asked", "because", "from", "mode", "said", "why"])
        self.assertEqual((accepted["why"], accepted["from"]), ("no_trace", {"command": "film", "output": FILM, "render": "first"}))
        self.assertEqual(accepted["said"], [
            "film %s, render first (no_trace): the render did what a trace does not follow: it changed its root directory, "
            "it mounted a file system (a browser's own sandbox does this, and it can be turned off inside the job's sandbox)" % FILM])
        # ... why its trace log could not be read, why its pictures were not packed ...
        for said, why in (({"why": "no_trace", "said": "The trace log has more than 12000000 lines: the render started or "
                                                      "opened too much to be followed."}, "no_trace"),
                          ({"why": "pictures_unreadable", "said": "Unreadable: 0001.png is an animation"}, "pictures_unreadable")):
            accepted = self.answered(pictured({"film": said}))["acceptance"]
            self.assertEqual((accepted["why"], accepted["said"]), (why, ["film %s, render first (%s): %s" % (FILM, why, said["said"])]))
        # ... and of a record that is the bare code, the reason's own words. The compared command's output is named
        # as any other's, and every record that speaks against the pictures has its sentence, the reason's first.
        accepted = self.answered(pictured({"film-small": {"why": "no_pictures"}, "film": {"why": "film_joined"}}))["acceptance"]
        self.assertEqual((accepted["why"], accepted["from"]), ("no_pictures", {"command": "film-small", "output": SMALL, "render": "first"}))
        self.assertEqual(accepted["said"], ["film-small %s, render first (no_pictures): %s" % (SMALL, job.NOT_VISUAL["no_pictures"]),
                                            "film %s, render first (film_joined): %s" % (FILM, job.NOT_VISUAL["film_joined"])])
        # A forecast of the pictures, and a reason of the whole job (a space, below), name no output.
        self.assertEqual(sorted(self.answered(pictured())["acceptance"]), ["asked", "because", "mode", "why"])
        # What could not be found out is the reason only where the original itself gives none.
        unknown = {"error": "OSError: the decoder did not run"}
        self.assertEqual(forecast(self.answered(pictured({"film-small": unknown, "film": {"why": "no_pictures"}}))),
                         exact("no_pictures"))

        def second(kind):
            """The second render of the compared command with another content in one unit of its film's ``kind`` stream."""
            def change(value):
                found = value["renders"]["second"]["commands"]["film-small"]["outputs"]
                changed = copy.deepcopy(found[SMALL])
                stream = next(stream for stream in changed["streams"] if stream["type"] == kind)
                changed["units"][str(stream["index"])][0][2] = "0" * 64
                found[SMALL] = {**changed, "digest": product_video.digest(changed)}
            return change

        # Two renders of the compared command that differ in frames of the picture alone are still held by the
        # pictures; two that differ in the sound, or in more than content, are not: nothing of that is made of them.
        record = self.answered(pictured(then=second("video")))
        self.assertEqual((record["reproducible"], forecast(record)), (False, (visual, [])))
        # The note of two renders that are not the same film says what such a job does: not a tolerance of the films.
        self.assertEqual([record["notes"].count(note) for note in (trial.NOT_SAME_PICTURES, trial.NOT_SAME)], [1, 0])
        self.assertIn("compares its candidates by the pictures the encoder reads", trial.NOT_SAME_PICTURES)
        record = self.answered(pictured(then=second("audio")))
        self.assertEqual(forecast(record), exact("sound_not_repeatable"))
        # The reason is the second film's, which has no record of its pictures: it is named by its place.
        self.assertEqual((record["acceptance"]["from"], record["acceptance"]["said"]),
                         ({"command": "film-small", "output": SMALL, "render": "2"},
                          ["film-small %s, render 2 (sound_not_repeatable): %s" % (SMALL, job.NOT_VISUAL["sound_not_repeatable"])]))
        self.assertEqual([record["notes"].count(note) for note in (trial.NOT_SAME_PICTURES, trial.NOT_SAME)], [0, 1])
        other = self.large["renders"]["first"]["commands"]["film"]["outputs"][FILM]  # another picture size

        def another(value):
            value["renders"]["second"]["commands"]["film-small"]["outputs"][SMALL] = copy.deepcopy(other)
        record = self.answered(pictured(then=another))
        self.assertEqual(forecast(record), exact("sound_not_repeatable"))
        self.assertEqual(sorted(record["acceptance"]), ["asked", "because", "mode", "why"])  # of the whole job: no output is named

        def lost(value):  # a segment that only the first render leaves, while the films are the same
            value["renders"]["second"]["commands"]["film-small"]["intermediates"].pop("out/b.mp4", None)
        record = self.answered(pictured(then=lost))
        if traced(record):  # more than content: such a block gives a job no reference, and nothing to hold pictures to
            self.assertEqual((record["difference"]["structural"], forecast(record)), (True, exact("sound_not_repeatable")))
        # A block with a space is never compared by pictures, and its render is not asked for them.
        space = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                 "range": {"from": 16, "to": 128, "step": 8}, "cpus": 1, "timeout": 120}
        one = product_runs.EXPORT_SECONDS + 120 + product_runs.FINGERPRINT_SECONDS
        for product, expected in ((block(space=space), exact("hidden_values")),
                                  # A block that asks to be compared exactly asks for no pictures, whatever a render
                                  # would say of them, and the answer says that it asked: no reason, no note.
                                  (block(accept="exact"), ({"asked": "exact", "mode": "exact", "why": None, "because": None}, []))):
            value = copy.deepcopy(self.value)
            pictured()(value)
            with self.subTest(asked=expected[0]["asked"]), patch.object(product_runs, "product", return_value=value) as batch:
                record = self.run_trial(product)
                self.assertEqual(forecast(record), expected)
                self.assertEqual(sorted(record["acceptance"]), ["asked", "because", "mode", "why"])
                self.assertEqual((["visual" in entry for entry in batch.call_args.kwargs["renders"]], batch.call_args.kwargs["budget"]),
                                 ([False, False], 3 * one))
        # A trial that is not ready forecasts nothing.
        def broken(value):
            value["renders"]["first"]["commands"]["film"].update(status="failed", outputs={}, output_tail={"stdout": "", "stderr": "no\n"})
        self.assertNotIn("acceptance", self.answered(broken))

    def test_the_units_the_segments_and_the_manifest_are_the_generators_and_go_where_the_call_says(self):
        seen = {}

        # The generators as the trace package has them: a survey of the tree with the graph (the need set's text cut
        # into units, each with its tokens), the manifest made of that survey, and the table of the segments.
        def survey(root, graph=None, limit=None):
            seen["survey"] = (root, graph, limit)
            return {"carry": [], "units": [
                {"id": "unit-scenes", "label": "The scene programs", "files": ["src/scene_a.c", "src/scene_b.c", "src/common.h"],
                 "depends_on": [], "replay": [2, 3], "programs": ["build/scene_a"], "tokens": 700},
                {"id": "driver", "label": "The driver", "files": ["render.sh", "tools/score.py", "tools/preview.py"],
                 "depends_on": ["unit-scenes"], "wide": ["tools/preview.py"], "wide_tokens": 40}]}

        def manifest(root, product, graph=None, name=None, found=None, limit=None):
            seen["manifest"] = (root, product, graph, found)
            seen["limit"] = limit
            return {"schema_version": 1, "name": "The film", "product": product}

        def table(graph, outputs, fingerprint_of):
            seen["table"] = (graph, outputs, {name: fingerprint_of(name) for name in (*outputs, *SEGMENTS, "out/list.txt")})
            return [{"id": "seg-0", "path": "out/a.mp4", "frames": [0, 23]}, {"id": "seg-1", "path": "out/b.mp4", "frames": [24, 47]},
                    {"id": "seg-2", "path": "out/score.wav", "frames": None}]
        from nanolize import product_manifest, product_segments

        def generators():
            """The trial reads the generators' own modules: their three functions stand in here."""
            stack = contextlib.ExitStack()
            for module, name, made in ((product_manifest, "survey", survey), (product_manifest, "manifest", manifest),
                                       (product_segments, "table", table), (product_trace, "combine", combine)):
                stack.enter_context(patch.object(module, name, side_effect=made))
            return stack

        def combine(graphs):  # the graphs of every declared command as one: what the units and the need set are of
            seen["combined"] = graphs
            return {**whole(graphs), "of": len(graphs)}
        whole = product_trace.combine

        output = self.base / "made" / "manifest.json"
        with generators():
            record = self.answered(output=str(output))
        if not traced(record):
            self.skipTest("no trace where this test runs: " + str(record.get("trace_reason")))
        first, film = (self.value["renders"]["first"]["commands"][name] for name in ("film-small", "film"))
        # The units are cut from the graphs of EVERY declared command together, in the block's order, and are asked
        # for with what one author's scope holds: one over it is split in the manifest.
        from nanolize import scopes
        self.assertEqual(seen["combined"], [first["graph"], film["graph"]])
        together = {**whole(seen["combined"]), "of": 2}
        self.assertEqual((seen["survey"], seen["limit"]), ((self.root, together, scopes.MAX_TOKENS), scopes.MAX_TOKENS))
        encoder = code_size._tokenizer()
        counted = lambda *names: sum(len(encoder.encode_ordinary((self.root / name).read_text())) for name in names)
        # A unit's tokens are counted by the one ruler a product job's size is said by, whatever the generator
        # counted for it (700 and 40 above): every text file of the unit, a launcher and a script as a source.
        self.assertEqual(record["units"], [
            {"id": "unit-scenes", "label": "The scene programs", "files": 3, "depends_on": [],
             "tokens": counted("src/scene_a.c", "src/scene_b.c", "src/common.h"), "wide": 0, "wide_tokens": 0},
            # ... and what of a unit only the wide need set holds is told beside the whole (a script's neighbour here).
            {"id": "driver", "label": "The driver", "files": 3, "depends_on": ["unit-scenes"],
             "tokens": counted("render.sh", "tools/score.py", "tools/preview.py"), "wide": 1,
             "wide_tokens": counted("tools/preview.py")}])
        from nanolize import product_result
        self.assertEqual(record["units"][1]["tokens"],
                         sum(product_result.counted(self.root, ["render.sh", "tools/score.py", "tools/preview.py"]).values()))
        # A file of a unit that was not counted: the unit's size is not known, and is not said as less.
        with generators(), patch.object(product_result, "counted", side_effect=lambda root, files: {
                name: None if name == "tools/preview.py" else 10 for name in files}):
            unknown = self.answered(output=str(self.base / "made" / "other.json"))["units"]
        self.assertEqual([(unit["tokens"], unit["wide_tokens"]) for unit in unknown], [(30, 0), (None, None)])
        # The segments that were placed in the film. The table is given the declared outputs by their paths and is
        # answered a file's fingerprint, an output's too; a list has none.
        self.assertEqual(record["segments"], 2)
        graph, outputs, prints = seen["table"]
        self.assertEqual((graph, outputs, prints["out/list.txt"]), (first["graph"], [SMALL], None))
        self.assertEqual({name: prints[name]["digest"] for name in SEGMENTS},
                         {name: first["intermediates"][name]["digest"] for name in SEGMENTS})
        self.assertEqual(prints[SMALL], first["outputs"][SMALL])
        # The manifest: of the repository, the normalized block, the first render's graph and that survey, written
        # where the call said.
        root, product, graph, found = seen["manifest"]
        self.assertEqual((root, product["commands"][0]["tier"], graph, found["units"][1]["id"]),
                         (self.root, "probe", together, "driver"))
        self.assertEqual((record["manifest_path"], json.loads(output.read_text())["name"]), (str(output), "The film"))
        # Without an output the manifest is in the trial's folder; a trial that keeps nothing has nowhere to put one.
        with generators():
            kept = self.answered()
            nowhere = self.answered(state_root=None)
        self.assertEqual(kept["manifest_path"], str(self.state / "jobs" / trial.DIRECTORY / kept["trial_id"] / trial.MANIFEST))
        self.assertEqual((nowhere["manifest_path"], nowhere["notes"].count(trial.NOWHERE), "record_path" in nowhere), (None, 1, False))
        self.assertEqual(nowhere["where"]["reason"], "no state_root")

    def test_a_block_without_a_probe_renders_its_first_full_command_and_says_what_a_full_comparison_takes(self):
        small = {"id": "film-small", "argv": ["./render.sh", "32"], "outputs": [SMALL], "timeout": 120}  # of the tier full
        film = {"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120}
        with patch.object(product_runs, "product", return_value=copy.deepcopy(self.value)) as batch:
            record = self.run_trial(block(small))
        self.assertEqual([entry["commands"] for entry in batch.call_args.kwargs["renders"]], [["film-small"]] * 2)
        self.assertEqual((record["status"], record["command"], record["tier"]), ("ready", "film-small", "full"))
        self.assertEqual(record["comparison_seconds"]["full"], record["commands"][0]["seconds"])
        # Two full commands: the first one stands in for the probe and is rendered twice; the other is traced once
        # with it, and a full comparison takes what both take.
        with patch.object(product_runs, "product", return_value=copy.deepcopy(self.value)) as batch:
            record = self.run_trial(block(small, film))
        self.assertEqual([entry["commands"] for entry in batch.call_args.kwargs["renders"]], [["film-small", "film"], ["film-small"]])
        self.assertEqual((record["command"], [row["id"] for row in record["commands"]], record["comparison_seconds"]["full"]),
                         ("film-small", ["film-small", "film"], round(sum(row["seconds"] for row in record["commands"]), 3)))
        # And where a probe is declared it is the one that is compared, wherever it stands in the block; every
        # command is traced in the block's order.
        with patch.object(product_runs, "product", return_value=copy.deepcopy(self.value)) as batch:
            record = self.run_trial(block(film, {**small, "tier": "probe"}))
        self.assertEqual(([entry["commands"] for entry in batch.call_args.kwargs["renders"]], record["command"], record["tier"]),
                         ([["film", "film-small"], ["film-small"]], "film-small", "probe"))
        # The probe's comparison takes what the slower of its two renders took, and a full one what the full
        # commands' renders took: each by what the command's own export took, not by its render's sum.
        def timed(value):
            value["renders"]["first"]["commands"]["film-small"]["render_seconds"] = 3.0
            value["renders"]["first"]["commands"]["film"]["render_seconds"] = 11.0
            value["renders"]["second"]["commands"]["film-small"]["render_seconds"] = 5.0
        record = self.answered(timed)
        self.assertEqual((record["comparison_seconds"], [row["seconds"] for row in record["renders"]],
                          [row["seconds"] for row in record["commands"]]), ({"probe": 5.0, "full": 11.0}, [3.0, 5.0], [3.0, 11.0]))
        # What a command's own export took is in the batch's answer for every command (a render's seconds are those
        # of all its commands together), and a row's seconds are that.
        first = self.value["renders"]["first"]
        took = [first["commands"][name]["render_seconds"] for name in ("film-small", "film")]
        self.assertTrue(all(seconds > 0 for seconds in took) and abs(sum(took) - first["seconds"]) < 0.01, (took, first["seconds"]))
        self.assertEqual([row["seconds"] for row in self.answered()["commands"]], took)
        # A declared command the batch's answer does not hold at all (its export was never made) is a row that
        # failed, and the trial is not ready.
        def absent(value):
            del value["renders"]["first"]["commands"]["film"]
        record = self.answered(absent)
        self.assertEqual((record["status"], record["reason"], [(row["id"], row["status"], row.get("reason")) for row in record["commands"]]),
                         ("failed", "not_rendered", [("film-small", "rendered", None), ("film", "failed", "not_rendered")]))
        # A declared command that does not render on the original fails the trial, and its row says which.
        def broken(value):
            value["renders"]["first"]["commands"]["film"].update(status="failed", outputs={}, output_tail={"stdout": "", "stderr": "no\n"})
        record = self.answered(broken)
        self.assertEqual((record["status"], record["reason"], [(row["id"], row["status"]) for row in record["commands"]],
                          [row["status"] for row in record["renders"]]),
                         ("failed", "not_rendered", [("film-small", "rendered"), ("film", "failed")], ["rendered", "rendered"]))
        self.assertEqual(record["commands"][1]["shown"], ["no"])

    def test_the_generators_are_the_merged_modules_and_the_trial_has_no_way_around_them(self):
        from nanolize import product_manifest, product_segments
        self.assertFalse(hasattr(trial, "_optional") or hasattr(trial, "NO_GENERATOR"))
        output = self.base / "manifest.json"
        record = self.answered(output=str(output))
        # The real generators: the manifest is written where the call says, with the block and the units of the answer.
        written = json.loads(output.read_text())
        self.assertEqual((record["status"], record["manifest_path"], written["product"]["kind"]), ("ready", str(output), "video"))
        self.assertEqual(len(record["units"]), len([entry for entry in written["capabilities"] if not entry.get("required")]))
        self.assertTrue(callable(product_manifest.survey) and callable(product_segments.table))

    def test_the_tokens_are_of_the_commits_text_files_however_many_calls_read_them(self):
        encoder = code_size._tokenizer()
        head = self.commit({"data/film.bin": "\0\1 no text", "notes/large.txt": "word " * 4000, "a name\nof two lines.txt": "x"})
        names = [*sample.USED, "data/film.bin", "notes/large.txt", "a name\nof two lines.txt", "src", "no/such/file.c"]
        whole = trial._tokens(self.root, head, names)
        # A file that is text is counted as the measurement counts one; one that is none, a directory, a name the
        # commit does not hold and a name Git cannot be asked for in a line have no entry.
        self.assertEqual(whole, {name: len(encoder.encode_ordinary(subprocess.run(
            ["git", "-C", str(self.root), "show", head + ":" + name], capture_output=True, text=True, check=True).stdout))
            for name in (*sample.USED, "notes/large.txt")})
        # What one call of Git returns is bounded: the same files read a few at a time are the same count.
        calls, real = [], trial._git

        def git_(root, *arguments, data=None):
            calls.append(arguments)
            return real(root, *arguments, data=data)

        with patch.object(trial, "GROUP_BYTES", 2000), patch.object(trial, "_git", side_effect=git_):
            self.assertEqual(trial._tokens(self.root, head, names), whole)
        self.assertGreater(sum(arguments[:2] == ("cat-file", "--batch") for arguments in calls), 2)
        self.assertEqual(trial._tokens(self.root, head, []), {})
        self.assertEqual(trial._tokens(self.base / "nowhere", head, names), {})  # no repository to read: nothing is counted

    def test_git_is_started_by_the_helper_that_decides_its_repository(self):
        from nanolize import repository
        real, started = repository.run_git, []

        def run_git(root, *arguments, **more):
            started.append((Path(root), arguments[0], more.get("timeout")))
            return real(root, *arguments, **more)

        with patch.object(repository, "run_git", side_effect=run_git):
            listed = trial._tracked(self.root, self.head)
            trial._tokens(self.root, self.head, listed)
            self.assertIs(trial._uncommitted(self.root), False)
        self.assertEqual(sorted(listed), sorted([*sample.USED, *sample.UNUSED]))
        self.assertEqual(started, [(self.root, "ls-tree", trial.GIT_SECONDS), (self.root, "cat-file", trial.GIT_SECONDS),
                                   (self.root, "cat-file", trial.GIT_SECONDS), (self.root, "status", trial.GIT_SECONDS)])
        with self.assertRaisesRegex(ValueError, "The files of the commit could not be listed"):
            trial._tracked(self.root, "0" * 40)

    def test_a_checkout_with_uncommitted_changes_is_told_that_the_commit_was_rendered(self):
        self.assertNotIn(trial.UNCOMMITTED, self.answered()["notes"])
        (self.root / "render.sh").write_text((self.root / "render.sh").read_text() + "# changed\n")
        self.assertEqual(self.answered()["notes"].count(trial.UNCOMMITTED), 1)

    def test_an_export_that_could_not_be_made_is_a_render_that_failed(self):
        def gone(value):
            value["renders"]["second"] = {"reason": "export_unavailable", "export_error": "ValueError: no such commit"}
        record = self.answered(gone)
        self.assertEqual((record["status"], record["reason"], record["renders"][0]["status"]), ("failed", "not_rendered", "rendered"))
        self.assertEqual(record["renders"][1], {"status": "failed", "reason": "export_unavailable", "seconds": 0.0, "where": "local",
                                                "shown": ["ValueError: no such commit"]})


@unittest.skipIf(MISSING, MISSING)
class NodeTests(Trial):
    """Where a job's checks run on compute nodes the trial's batch goes there (the scheduler here runs it on this machine)."""

    def on_nodes(self, scheduler):
        os.environ.pop(check_executor.ENVIRONMENT, None)
        clock = fixture.Clock()
        for patcher in (patch.object(check_executor, "detect", return_value={"kind": "slurm", "reason": "test"}),
                        patch.object(check_executor, "_command", fixture.unreachable),
                        patch.object(check_trial, "_executor",
                                     lambda config: SlurmExecutor(config, command=scheduler, sleep=clock.sleep, clock=clock))):
            patcher.start()
            self.addCleanup(patcher.stop)

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_the_batch_is_the_one_a_job_sends_and_its_node_is_in_the_answer(self):
        class Recording(fixture.Scheduler):
            asked = []

            def __call__(self, argv):
                if argv[0] == "sbatch":
                    self.asked.append((json.loads((Path(argv[-1]).parent / "request.json").read_text()), argv))
                return super().__call__(argv)
        scheduler = Recording(node={"SLURMD_NODENAME": "cpu-b07"})
        self.on_nodes(scheduler)
        product = block({"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": [SMALL], "timeout": 120,
                         "cpus": 2}, {"id": "film", "argv": ["./render.sh"], "outputs": [FILM], "timeout": 120})
        told = []
        record = self.run_trial(product, tell=lambda stage, **facts: told.append((stage, facts)))
        self.assertEqual((record["status"], record["reproducible"], record["where"]["kind"]), ("ready", True, "node"))
        self.assertEqual([row["where"] for row in record["renders"]], ["node", "node"])
        self.assertEqual({name: record["where"]["node"][name] for name in check_executor.NODE_IDENTITY}, fixture.HERE)
        # On a scheduler each command of each render is a batch of its own, as a job's are: one export, one build
        # and one run a request, the processors of that command, and every batch after the first on the first
        # one's kind of node.
        batches = [(request, argv) for request, argv in scheduler.asked if request["function"] == "product"]
        seconds = product_runs.EXPORT_SECONDS + 120 + product_runs.FINGERPRINT_SECONDS
        self.assertEqual([(request["arguments"]["root"], [(entry["name"], entry["commands"]) for entry in request["arguments"]["renders"]],
                           request["arguments"]["cpus"], [check["name"] for check in request["arguments"]["checks"]],
                           request["arguments"]["budget"]) for request, _ in batches],
                         # ... and the time of that command's render; a batch of the first render, which is asked for
                         # the pictures the encoder reads, has what they take beside, as a job's batch has.
                         [(str(self.root), [("first", ["film-small"])], 2, ["product-command-film-small"], seconds + PICTURES),
                          (str(self.root), [("first", ["film"])], None, ["product-command-film"], seconds + PICTURES),
                          (str(self.root), [("second", ["film-small"])], 2, ["product-command-film-small"], seconds)])
        self.assertEqual([entry.get("visual") for request, _ in batches for entry in request["arguments"]["renders"]],
                         [True, True, None])
        kinds = [request["arguments"]["kind"] for request, _ in batches]
        self.assertEqual((kinds[0], kinds[1] == kinds[2], {name: kinds[1][name] for name in check_executor.NODE_IDENTITY}),
                         (None, True, fixture.HERE))
        self.assertEqual(batches[2][0]["arguments"]["renders"][0]["look"]["film-small"], SEGMENTS if traced(record) else [])
        request, argv = batches[0]
        self.assertIn("--cpus-per-task=2", argv)  # the processors the probe declares
        self.assertEqual([row["where"] for row in record["commands"]], ["node", "node"])
        # As a job's worker sends it: nothing of this process's environment but what a worker has.
        self.assertNotIn("PYTHONDONTWRITEBYTECODE", request["environment"])
        # Whoever reads on is told where the batch is: sent, queued, started.
        self.assertEqual(told[0], ("rendering", {"where": {"kind": "node", "reason": "test"}}))
        self.assertEqual(told[1], ("rendering", {"where": {"kind": "node", "reason": "test"}, "batch": {"state": "sent"}}))
        self.assertEqual(told[-1][0], "reading")

    def test_the_trials_batch_is_given_the_time_the_scheduler_gives_it_and_asks_for_its_commands_processors(self):
        asked, calls = [], []

        class Executor:
            settings = {"partition": "cpu"}

            def _gpus(self, request):
                asked.append(request)
                return 0

            def _apart(self, request):
                return False

            def batch_seconds(self, seconds):
                return 1000.0

            def call(self, function, seconds, **arguments):
                calls.append((function, seconds, arguments))
                return {"answered": "there"}
        folder = self.base / "batch"
        folder.mkdir()
        checks = [{"name": "product-command-film", "argv": ["true"], "timeout": 60}]
        with patch.object(check_trial, "_executor", lambda config: Executor()):
            value, said = check_trial._on_node({"kind": "auto"}, {"kind": "slurm", "reason": "test"}, folder, self.root, checks, 600,
                                               5000, product={"root": str(self.root), "block": {"kind": "video"}, "renders": [],
                                                              "kind": None, "limits": None, "cpus": 4, "checks": checks})
        self.assertEqual((value, said["asked"], said["partition"]), ({"answered": "there"}, 0, "cpu"))
        self.assertEqual(asked, [{"function": "product", "arguments": {"checks": checks, "cpus": 4}}])
        (function, seconds, arguments), = calls
        self.assertEqual((function, seconds, arguments["budget"], arguments["cpus"], arguments["checks"], arguments["root"]),
                         ("product", 5000, 1000.0 - 120, 4, checks, str(self.root)))

    def test_a_scheduler_that_does_not_take_the_batch_fails_the_trial_and_nothing_is_rendered_here(self):
        self.on_nodes(fixture.Scheduler(refuse=True))
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
            record = self.run_trial()
        self.assertEqual((record["status"], record["reason"], record["renders"], record["where"]["kind"]),
                         ("failed", "node_unavailable", [], "node"))
        self.assertIn("invalid account", record["where"]["unavailable"]["message"])

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_a_later_batch_on_another_kind_of_node_or_of_another_decoder_ends_the_trial_as_nodes_that_were_not_there(self):
        self.on_nodes(fixture.Scheduler())
        render = product_runs.product
        for cause, later, said in (
                ("other_node_kind", lambda first: {**first, "seconds": 0.0, "reason": "other_node_kind", "renders": {}},
                 "another kind of node than the first"),
                ("decoder_changed", lambda first: {**first, "seconds": 0.0, "renders": {},
                                                   "tools": {**first["tools"], "build": "another build"}}, "another build")):
            sent = []

            def on_node(settings, place, directory, root, checks, queue, seconds, heard=None, product=None):
                arguments = {key: value for key, value in product.items() if key != "root"}
                sent.append((arguments, render(root, budget=seconds, **arguments) if not sent else later(sent[0][1])))
                return sent[-1][1], {"node": "cpu-%d" % len(sent)}
            with self.subTest(cause=cause), patch.object(check_trial, "_on_node", side_effect=on_node), \
                    patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
                record = self.run_trial()
                # The first batch rendered; the second was held to its kind of node and its decoder, and was not of
                # them: no third batch is sent, nothing is rendered here in its place, and the trial says of the
                # block nothing at all (no row, no need set), only that the nodes did not serve it, and why.
                self.assertEqual([[(entry["name"], entry["commands"]) for entry in arguments["renders"]] for arguments, _ in sent],
                                 [[("first", ["film-small"])], [("first", ["film"])]])
                self.assertEqual((sent[0][0]["kind"], sent[1][0]["kind"]), (None, sent[0][1]["node"]))
                self.assertEqual((record["status"], record["reason"], record["renders"], record["where"]["kind"],
                                  record["where"]["unavailable"]["cause"], "need" in record, "commands" in record),
                                 ("failed", "node_unavailable", [], "node", cause, False, False))
                self.assertIn(said, record["where"]["unavailable"]["message"])
        self.assertEqual(set(trial.REASONS), {"not_rendered", "product_tool_missing", "sandbox_missing", "node_unavailable"})

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_the_batches_end_with_the_first_that_rendered_nothing_or_reached_no_node(self):
        self.on_nodes(fixture.Scheduler())
        render = product_runs.product
        nothing = {"node": product_runs.here(), "tools": None, "seconds": 0.0, "reason": "product_tool_missing", "renders": {}}
        gone = {"cause": "sbatch", "message": "the scheduler took no job", "asked": 0, "partition": "cpu"}
        for name, answers, expected in (
                # The first batch rendered nothing, for a reason of its machine: no second batch is sent.
                ("nothing", [lambda root, seconds, arguments: (nothing, {"node": "cpu-1"})], ("product_tool_missing", 1)),
                # The first batch rendered and no node was reached for the second: the trial is that, whatever the
                # first one rendered, and no third batch is sent.
                ("gone", [lambda root, seconds, arguments: (render(root, budget=seconds, **arguments), {"node": "cpu-1"}),
                          lambda root, seconds, arguments: (None, gone)], ("node_unavailable", 2))):
            sent = []

            def on_node(settings, place, directory, root, checks, queue, seconds, heard=None, product=None):
                arguments = {key: value for key, value in product.items() if key != "root"}
                sent.append(arguments)
                return answers[min(len(sent), len(answers)) - 1](root, seconds, arguments)
            with self.subTest(name=name), patch.object(check_trial, "_on_node", side_effect=on_node), \
                    patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
                record = self.run_trial()
                self.assertEqual((record["status"], record["reason"], len(sent), record["renders"], "need" in record),
                                 ("failed", *expected, [], False))
        self.assertEqual(record["where"]["unavailable"], gone)

    def test_a_trials_worker_is_given_the_wait_and_the_time_of_all_its_batches(self):
        from nanolize import product_contract
        normal = product_contract.normalize(block())
        one = product_runs.EXPORT_SECONDS + 120 + product_runs.FINGERPRINT_SECONDS  # a command of the sample, no build step
        # Every declared command once, with what its pictures take where that render is asked for them, and the
        # compared one a second time ...
        self.assertEqual(trial._seconds(normal, product_contract.probe(normal)), 3 * one + 2 * PICTURES)
        exact = product_contract.normalize(block(accept="exact"))  # a block that asks for no pictures: the renders alone
        self.assertEqual(trial._seconds(exact, product_contract.probe(exact)), 3 * one)
        # ... and a reader on another machine waits for a claimed trial as long as all its batches may wait and run.
        with patch.object(check_trial, "_launch"), patch.object(trial, "WAIT_SECONDS", 0.05):
            claimed = trial.prepare(self.root, block(), str(self.state), allow_execution=True)
        state = json.loads((self.state / "jobs" / trial.DIRECTORY / claimed["trial_id"] / check_trial.STATE).read_text())
        self.assertEqual(state["limits"], {"queue_seconds": 3 * trial.QUEUE_SECONDS, "run_seconds": 3 * one + 2 * PICTURES})

    def test_a_process_that_keeps_every_check_here_renders_here(self):
        self.on_nodes(fixture.Scheduler())
        with patch.object(check_trial, "_on_node", return_value=(None, {"cause": None, "message": "the checks of this process "
                                                                        "do not run on a node", "asked": 0, "partition": None})):
            record = self.run_trial()
        self.assertEqual((record["status"], record["where"], [row["where"] for row in record["renders"]]),
                         ("ready", {"kind": "local", "reason": "the checks of this process do not run on a node",
                                    "node": product_runs.here()}, ["local", "local"]))


@unittest.skipIf(MISSING, MISSING)
class CallTests(Trial):
    """The call does not render: a worker does, and the same call with the trial's id reads on."""

    def call(self, **more):
        more.setdefault("allow_execution", True)
        return trial.prepare(self.root, more.pop("product", None) or block(), more.pop("state_root", str(self.state)), **more)

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_a_trial_that_ends_within_the_wait_is_answered_whole_and_kept(self):
        record = self.call()
        self.assertEqual((record["status"], record["operation"], record["command"]), ("ready", "product_trial", "film-small"))
        identifier, = self.folders()
        folder = self.state / "jobs" / trial.DIRECTORY / identifier
        self.assertEqual((record["trial_id"], json.loads((folder / trial.RECORD).read_text())), (identifier, record))
        self.assertFalse((folder / check_trial.REQUEST).exists())  # what was asked went once it was read
        state = json.loads((folder / check_trial.STATE).read_text())
        self.assertEqual((state["status"], state["operation"], state["stage"]), ("finished", "product_trial", "reading"))
        # The same id reads the record again, with no authorization, and starts nothing.
        with patch.object(check_trial, "_launch", side_effect=AssertionError("started")):
            self.assertEqual(trial.prepare(self.root, block(), str(self.state), trial_id=identifier), record)

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_a_call_that_stops_waiting_answers_that_the_trial_runs_and_a_second_call_starts_no_second_one(self):
        with patch.object(trial, "WAIT_SECONDS", 0.05):
            first = self.call()
            again = self.call()  # the same request while its trial runs
            other = self.call(product=block({"id": "film", "argv": ["./render.sh", "32"], "outputs": [SMALL], "timeout": 120}))
        self.assertEqual((first["status"], first["stage"], first["next_step"], first["command"]),
                         ("running", first["stage"], trial.READ_ON, "film-small"))
        self.assertIn(first["stage"], ("starting", "rendering", "reading"))
        self.assertEqual(first["record_path"], str(self.state / "jobs" / trial.DIRECTORY / first["trial_id"] / trial.RECORD))
        self.assertEqual((again["trial_id"], again["sent"], again["next_step"]), (first["trial_id"], False, trial.ALREADY + trial.READ_ON))
        self.assertNotEqual(other["trial_id"], first["trial_id"])  # another block is another request
        self.assertEqual(len(self.folders()), 2)
        # Reading on: the record once the trial has ended.
        record = trial.prepare(self.root, block(), str(self.state), trial_id=first["trial_id"])
        self.assertEqual((record["status"], record["trial_id"]), ("ready", first["trial_id"]))
        self.assertEqual(trial.prepare(self.root, block(), str(self.state), trial_id=other["trial_id"])["command"], "film")

    def test_a_trial_whose_worker_is_gone_is_interrupted_and_an_id_of_nothing_is_refused(self):
        home = self.state / "jobs" / trial.DIRECTORY
        lost = home / ("a" * 32)
        lost.mkdir(parents=True)
        check_trial._save(lost / check_trial.STATE, {
            "schema_version": 1, "operation": "product_trial", "id": "a" * 32, "status": "running", "stage": "rendering",
            "claimed_at": check_trial._now(), "claimed_epoch": time.time() - check_trial.LAUNCH_SECONDS - 5,
            "repository": str(self.root), "git_head": self.head, "command": "film-small", "kept": True})
        answer = trial.prepare(self.root, block(), str(self.state), trial_id="a" * 32)
        self.assertEqual((answer["status"], answer["reason"], answer["next_step"], answer["stage"]),
                         ("interrupted", check_trial.GONE, trial.INTERRUPTED, "rendering"))
        self.assertNotIn("record_path", answer)
        for identifier, said in (("b" * 32, "No product trial"), ("not-an-id", "trial_id must be")):
            with self.assertRaisesRegex(ValueError, said):
                trial.prepare(self.root, block(), str(self.state), trial_id=identifier)
        # The trial of a job's checks is no product trial, and a product trial of another repository is none of this one.
        check_trial._save(lost / check_trial.STATE, {"id": "a" * 32, "status": "finished", "repository": str(self.root)})
        with self.assertRaisesRegex(ValueError, "No product trial"):
            trial.prepare(self.root, block(), str(self.state), trial_id="a" * 32)
        check_trial._save(lost / check_trial.STATE, {"operation": "product_trial", "id": "a" * 32, "status": "finished",
                                                     "repository": str(self.base / "another")})
        with self.assertRaisesRegex(ValueError, "No product trial"):
            trial.prepare(self.root, block(), str(self.state), trial_id="a" * 32)

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_a_trial_without_a_state_keeps_nothing_and_its_folder_goes_with_the_answer(self):
        launch = check_trial._launch
        claimed = []
        with patch.object(check_trial, "_launch", side_effect=lambda folder, **more: (claimed.append(folder),
                                                                                     launch(folder, **more))[1]):
            record = self.call(state_root=None)
        self.assertEqual((record["status"], record["where"]["reason"]), ("ready", "no state_root"))
        self.assertNotIn("record_path", record)
        # Its folder was the account's own, beside those of other trials that keep nothing, and went with the answer.
        folder, = claimed
        self.assertEqual((folder.parent, folder.name, folder.exists()), (check_trial._home(None), record["trial_id"], False))
        self.assertFalse(self.state.exists())

    def test_the_worker_is_one_that_stop_finds_and_the_check_trials_worker_is_started_as_it_was(self):
        self.assertEqual(stop.WORKERS["nanolize.product_trial"], stop.WORKERS["nanolize.check_trial"])
        folder = self.base / "folder"
        folder.mkdir()
        with patch.object(check_trial.subprocess, "Popen") as started:
            check_trial._launch(folder)
            check_trial._launch(folder, module="nanolize.product_trial")
        self.assertEqual([call.args[0][1:] for call in started.call_args_list],
                         [["-P", "-m", "nanolize.check_trial", "--worker", str(folder)],
                          ["-P", "-m", "nanolize.product_trial", "--worker", str(folder)]])
        check_trial._WORKERS[:] = [worker for worker in check_trial._WORKERS if not hasattr(worker, "mock_calls")]
        self.assertEqual(stop._kind([sys.executable, "-P", "-m", "nanolize.product_trial", "--worker", str(folder)]), "check_trial")


if __name__ == "__main__":
    unittest.main()
