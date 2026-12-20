# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The segments of a film and the check of a change by them (nanolize.product_segments).

The table and what a change reaches are tested on the graph of the sample's recorded trace
(``product_trace_sample.strace``) with fingerprints written here; a replay on graphs written
here, which need no trace; one test traces the sample's render, changes a scene and replays
its two steps.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock

from nanolize import product_segments, product_trace

import product_sample

ROOT = "/work/film"
SAMPLE = Path(__file__).with_name("product_trace_sample.strace")
FILM = "out/film-64.mp4"


def fingerprint(hashes, kind="video", index=0, more=()):
    """A fingerprint with one stream whose units have these hashes (and further streams)."""
    streams = [{"index": index, "type": kind, "units": len(hashes)}]
    units = {str(index): [[at, 1, one] for at, one in enumerate(hashes)]}
    for other, other_kind, other_hashes in more:
        streams.append({"index": other, "type": other_kind, "units": len(other_hashes)})
        units[str(other)] = [[at, 1, one] for at, one in enumerate(other_hashes)]
    return {"schema": 1, "kind": "video", "streams": streams, "units": units,
            "digest": "digest of " + ",".join(hashes[:2]) + "/%d" % len(hashes)}


A = ["a%d" % at for at in range(24)]
B = ["b%d" % at for at in range(24)]
SCORE = ["s%d" % at for at in range(90)]
PRINTS = {"out/a.mp4": fingerprint(A), "out/b.mp4": fingerprint(B), "out/score.wav": fingerprint(SCORE, "audio"),
          FILM: fingerprint(A + B, more=[(1, "audio", ["aac%d" % at for at in range(88)])])}


def sample():
    return product_trace.graph(SAMPLE, ROOT)


def step(number, argv, reads=(), writes=(), **more):
    """A step of a graph written by hand: one command in the tree's top, unless ``runs`` says more."""
    runs = more.pop("runs", None) or [run(argv)]
    return {"id": number, "commands": [one["argv"] for one in runs], "cwd": runs[0]["cwd"], "reads": sorted(reads),
            "writes": sorted(writes), "after": [], "started": [], "probed": [], "lists": [], "links": [],
            "runs": runs, "channels": more.pop("channels", []), "replayable": True, **more}


def run(argv, cwd=".", program=None, **more):
    return {"argv": list(argv), "program": program or "", "cwd": cwd, "env": more.pop("env", {"set": {}, "unset": []}),
            "stdin": None, "stdout": None, "stderr": None, "after": [], "exit": 0, **more}


def written(steps, made):
    return {"schema": 1, "launcher": {"commands": [["./render.sh"]], "cwd": ".", "reads": ["render.sh"], "writes": [],
                                      "probed": [], "started": ["render.sh"], "lists": [], "links": []},
            "steps": steps, "read": [], "probed": [], "written": sorted(made), "removed": [], "lists": [], "links": [],
            "made": made, "processes": len(steps), "environment": True}


class TableTests(unittest.TestCase):
    def setUp(self):
        self.graph = sample()

    def test_the_samples_two_scenes_are_placed_by_their_frames_and_the_score_is_listed_unplaced(self):
        rows = product_segments.table(self.graph, [FILM], PRINTS.get)
        self.assertEqual([(row["id"], row["path"], row["frames"], row["stream"], row["output"]) for row in rows],
                         [("seg-0", "out/a.mp4", [0, 23], 0, FILM), ("seg-1", "out/b.mp4", [24, 47], 0, FILM),
                          ("seg-2", "out/score.wav", None, None, FILM)])
        first, second, score = rows
        self.assertEqual((first["step"], first["steps"], first["sources"], first["units"], first["media"]),
                         (4, [2, 4], ["src/common.h", "src/scene_a.c"], 24, "video"))
        self.assertEqual((second["step"], second["steps"], second["sources"]),
                         (5, [3, 5], ["src/common.h", "src/scene_b.c"]))
        self.assertEqual((score["step"], score["steps"], score["sources"], score["media"], score["units"]),
                         (6, [6], ["tools/score.py"], "audio", 90))
        self.assertEqual(first["digest"], PRINTS["out/a.mp4"]["digest"])

    def test_only_a_media_file_that_one_step_wrote_and_another_read_is_a_segment(self):
        prints = dict(PRINTS, **{"build/scene_a": fingerprint(["x"]), "out/list.txt": fingerprint(["y"])})

        def of(path):
            if path == "build/scene_b":
                raise ValueError("scene_b is no media file")
            return prints[path]  # a KeyError for a path without a fingerprint
        rows = product_segments.table(self.graph, [FILM], of)
        # build/scene_a is read by the step that runs it, so it is listed where it decodes; the film is an
        # output, out/list.txt is the launcher's own, build/scene_b raises.
        self.assertEqual(sorted(row["path"] for row in rows), ["build/scene_a", "out/a.mp4", "out/b.mp4", "out/score.wav"])
        alone = copy.deepcopy(self.graph)
        alone["steps"][7]["reads"].remove("out/score.wav")
        self.assertNotIn("out/score.wav", [row["path"] for row in product_segments.table(alone, [FILM], PRINTS.get)])

    def test_a_declared_output_that_a_later_step_reads_is_no_segment(self):
        # The film is an output and the preview is made from it: the film is compared whole, not as a part.
        graph = written([step(0, ["enc"], ["a.c"], ["part.mp4"]), step(1, ["join"], ["part.mp4"], ["film.mp4"]),
                         step(2, ["scale"], ["film.mp4"], ["preview.mp4"])],
                        {"part.mp4": {"step": 0, "inputs": ["a.c"]}, "film.mp4": {"step": 1, "inputs": ["part.mp4"]},
                         "preview.mp4": {"step": 2, "inputs": ["film.mp4"]}})
        prints = {name: fingerprint(A) for name in ("part.mp4", "film.mp4", "preview.mp4")}
        rows = product_segments.table(graph, ["film.mp4", "preview.mp4"], prints.get)
        self.assertEqual([(row["path"], row["output"]) for row in rows], [("part.mp4", "film.mp4")])

    def test_a_segment_whose_frames_the_join_encoded_again_has_no_place(self):
        prints = dict(PRINTS, **{FILM: fingerprint(["other%d" % at for at in range(24)] + B)})
        rows = product_segments.table(self.graph, [FILM], prints.get)
        self.assertEqual([(row["path"], row["frames"]) for row in rows],
                         [("out/b.mp4", [24, 47]), ("out/a.mp4", None), ("out/score.wav", None)])
        cut = dict(PRINTS, **{FILM: fingerprint(A + B[:20])})  # the film ends before the second scene does
        self.assertEqual(product_segments.table(self.graph, [FILM], cut.get)[1]["frames"], None)
        begun = dict(PRINTS, **{FILM: fingerprint(A[:1] + ["x%d" % at for at in range(23)] + B)})  # only its first frame
        self.assertEqual([(row["path"], row["frames"]) for row in product_segments.table(self.graph, [FILM], begun.get)][:2],
                         [("out/b.mp4", [24, 47]), ("out/a.mp4", None)])

    def test_segments_with_the_same_frames_have_no_place_since_either_order_gives_this_film(self):
        prints = dict(PRINTS, **{"out/b.mp4": fingerprint(A), FILM: fingerprint(A + A)})
        rows = product_segments.table(self.graph, [FILM], prints.get)
        self.assertEqual(sorted((row["path"], row["frames"], row["stream"], row["output"]) for row in rows[:2]),
                         [("out/a.mp4", None, None, FILM), ("out/b.mp4", None, None, FILM)])

    def test_a_place_is_said_only_where_it_is_the_only_one_possible(self):
        # Review trace2, finding 7. The film of the sample's graph is a.mp4 and b.mp4 joined; here by hand.
        def placed(a, b, film):
            prints = dict(PRINTS, **{"out/a.mp4": fingerprint(a), "out/b.mp4": fingerprint(b), FILM: fingerprint(film)})
            return {row["path"]: row["frames"] for row in product_segments.table(self.graph, [FILM], prints.get)[:2]
                    if row["path"] != "out/score.wav"}
        x, y = ["x%d" % at for at in range(24)], ["y%d" % at for at in range(24)]
        # A prefix: b is x then y, a is x again, the film is b then a. b has one place; what it takes a cannot.
        self.assertEqual(placed(x, x + y, x + y + x), {"out/a.mp4": [48, 71], "out/b.mp4": [0, 47]})
        # A still scene: 12 equal frames, then 24 of the same: every place fits both.
        self.assertEqual(placed(["k"] * 12, ["k"] * 24, ["k"] * 36), {"out/a.mp4": None, "out/b.mp4": None})
        # One frame that closes the film, and b opens on the same frame.
        self.assertEqual(placed(["k"], ["k"] + y, ["k"] + y + ["k"]), {"out/a.mp4": [25, 25], "out/b.mp4": [0, 24]})
        # A segment whose frames stand in the film twice: which of the two is its own is not known.
        self.assertEqual(placed(x, y, x + y + x), {"out/a.mp4": None, "out/b.mp4": [24, 47]})
        # Two segments whose only places share frames: neither is placed.
        self.assertEqual(placed(x[:16], x[8:], x), {"out/a.mp4": None, "out/b.mp4": None})
        # No two segments of a stream share a frame, and the ordinary film is placed as before.
        self.assertEqual(placed(x, y, y + x), {"out/a.mp4": [24, 47], "out/b.mp4": [0, 23]})

    def test_a_sound_segment_is_placed_where_the_join_kept_its_packets(self):
        prints = dict(PRINTS, **{FILM: fingerprint(A + B, more=[(1, "audio", ["lead"] + SCORE)])})
        score = product_segments.table(self.graph, [FILM], prints.get)[2]
        self.assertEqual((score["path"], score["stream"], score["frames"]), ("out/score.wav", 1, [1, 90]))

    def test_a_segment_is_looked_for_in_the_streams_of_its_own_kind(self):
        # The film's first stream is sound whose packets happen to have the scene's hashes: the scene is a picture.
        prints = dict(PRINTS, **{FILM: fingerprint(A, "audio", 0, more=[(1, "video", A + B)])})
        first = product_segments.table(self.graph, [FILM], prints.get)[0]
        self.assertEqual((first["path"], first["stream"], first["frames"]), ("out/a.mp4", 1, [0, 23]))

    def test_a_segment_is_placed_in_the_output_it_feeds(self):
        graph = written([step(0, ["enc"], ["a.c"], ["a.mp4"]), step(1, ["enc"], ["b.c"], ["b.mp4"]),
                         step(2, ["join"], ["a.mp4"], ["one.mp4"]), step(3, ["join"], ["b.mp4"], ["two.mp4"])],
                        {"a.mp4": {"step": 0, "inputs": ["a.c"]}, "b.mp4": {"step": 1, "inputs": ["b.c"]},
                         "one.mp4": {"step": 2, "inputs": ["a.mp4"]}, "two.mp4": {"step": 3, "inputs": ["b.mp4"]}})
        same = fingerprint(A)
        prints = {"a.mp4": same, "b.mp4": same, "one.mp4": same, "two.mp4": same}
        rows = product_segments.table(graph, ["two.mp4", "one.mp4"], prints.get)
        self.assertEqual([(row["path"], row["output"], row["frames"]) for row in rows],
                         [("b.mp4", "two.mp4", [0, 23]), ("a.mp4", "one.mp4", [0, 23])])


class AffectedTests(unittest.TestCase):
    def setUp(self):
        self.graph = sample()
        self.rows = product_segments.table(self.graph, [FILM], PRINTS.get)

    def affected(self, *changed, graph=None, **more):
        return product_segments.affected(graph or self.graph, self.rows, list(changed), **more)

    def test_a_changed_scene_file_gives_its_segment_and_its_two_steps(self):
        self.assertEqual(self.affected("src/scene_b.c"),
                         {"segments": ["seg-1"], "steps": [3, 5], "changed": {"seg-1": ["src/scene_b.c"]},
                          "whole": False, "reasons": []})

    def test_a_file_two_scenes_share_gives_both_and_a_file_nothing_read_gives_nothing(self):
        both = self.affected("src/common.h", "docs/README.md")
        self.assertEqual((both["segments"], both["steps"], both["whole"]), (["seg-0", "seg-1"], [2, 3, 4, 5], False))
        self.assertEqual(both["changed"], {"seg-0": ["src/common.h"], "seg-1": ["src/common.h"]})
        self.assertEqual(self.affected("docs/README.md", "src/unused_backend.c"),
                         {"segments": [], "steps": [], "changed": {}, "whole": False, "reasons": []})

    def test_a_segment_without_a_place_is_still_checked_by_its_own_step(self):
        score = self.affected("tools/score.py")
        self.assertEqual((score["segments"], score["steps"], score["whole"]), (["seg-2"], [6], False))

    def test_a_change_of_what_the_launcher_itself_read_asks_for_the_whole_render(self):
        found = self.affected("render.sh", "src/scene_a.c")
        self.assertTrue(found["whole"])
        self.assertIn("launcher", found["reasons"])
        self.assertEqual((found["segments"], found["steps"]), (["seg-0"], [2, 4]))

    def test_a_change_that_reaches_the_film_past_every_segment_asks_for_the_whole_render(self):
        # Without the score among the segments, a change of its script reaches the film unseen.
        rows = [row for row in self.rows if row["path"] != "out/score.wav"]
        found = product_segments.affected(self.graph, rows, ["tools/score.py"])
        self.assertEqual((found["segments"], found["steps"], found["whole"], found["reasons"]), ([], [], True, ["direct"]))
        self.assertEqual(product_segments.affected(self.graph, rows, ["src/scene_a.c"])["reasons"], [])
        # Named outputs are asked in place of the ones the segments name.
        self.assertEqual(product_segments.affected(self.graph, rows, ["tools/score.py"], outputs=["out/a.mp4"])["whole"],
                         False)

    def test_a_new_file_in_a_directory_that_a_step_lists_asks_for_the_whole_render(self):
        graph = copy.deepcopy(self.graph)
        graph["lists"] = ["src"]
        self.assertEqual(self.affected("src/extra.c", graph=graph)["reasons"], ["listed"])
        self.assertEqual(self.affected("docs/extra.md", graph=graph)["reasons"], [])
        self.assertEqual(self.affected("src/scene_a.c", graph=graph)["reasons"], [])  # a file the graph knows

    def test_a_step_that_cannot_be_run_again_asks_for_the_whole_render(self):
        graph = copy.deepcopy(self.graph)
        graph["steps"][3]["replayable"] = False
        self.assertEqual(self.affected("src/scene_b.c", graph=graph)["reasons"], ["unreplayable"])
        self.assertEqual(self.affected("src/scene_a.c", graph=graph)["reasons"], [])

    def test_a_file_a_step_only_checked_for_counts_as_read_by_it(self):
        graph = copy.deepcopy(self.graph)
        graph["steps"][2]["probed"] = ["src/scene_extra.c"]
        graph["probed"] = ["src/scene_extra.c"]
        found = self.affected("src/scene_extra.c", graph=graph)
        self.assertEqual((found["segments"], found["steps"], found["changed"]),
                         (["seg-0"], [2, 4], {"seg-0": ["src/scene_extra.c"]}))

    def test_only_the_steps_whose_files_the_change_reaches_are_run_again(self):
        # The segment's step reads two built programs; only one of them comes from the changed file.
        made = {"build/tool": {"step": 0, "inputs": ["tool.c"]}, "build/scene": {"step": 1, "inputs": ["scene.c"]},
                "seg.mp4": {"step": 2, "inputs": ["build/scene", "build/tool"]}, "film.mp4": {"step": 3, "inputs": ["seg.mp4"]}}
        graph = written([step(0, ["cc"], ["tool.c"], ["build/tool"]), step(1, ["cc"], ["scene.c"], ["build/scene"]),
                         step(2, ["enc"], ["build/scene", "build/tool"], ["seg.mp4"]),
                         step(3, ["join"], ["seg.mp4"], ["film.mp4"])], made)
        rows = product_segments.table(graph, ["film.mp4"], {"seg.mp4": fingerprint(A), "film.mp4": fingerprint(A)}.get)
        self.assertEqual(rows[0]["steps"], [0, 1, 2])
        self.assertEqual(product_segments.affected(graph, rows, ["scene.c"])["steps"], [1, 2])
        self.assertEqual(product_segments.affected(graph, rows, ["tool.c", "scene.c"])["steps"], [0, 1, 2])

    def test_a_step_that_reads_what_a_later_started_step_wrote_is_run_after_it(self):
        # Two commands that ran at once: the one started first read what the other wrote.
        made = {"table.bin": {"step": 1, "inputs": ["t.c"]}, "seg.mp4": {"step": 0, "inputs": ["table.bin", "s.c"]},
                "film.mp4": {"step": 2, "inputs": ["seg.mp4"]}}
        steps = [step(0, ["enc"], ["s.c", "table.bin"], ["seg.mp4"]), step(1, ["gen"], ["t.c"], ["table.bin"]),
                 step(2, ["join"], ["seg.mp4"], ["film.mp4"])]
        steps[0]["after"], steps[2]["after"] = [1], [0]
        graph = written(steps, made)
        rows = product_segments.table(graph, ["film.mp4"], {"seg.mp4": fingerprint(A), "film.mp4": fingerprint(A)}.get)
        self.assertEqual(product_segments.affected(graph, rows, ["t.c"])["steps"], [1, 0])
        self.assertEqual(product_segments.affected(graph, rows, ["s.c"])["steps"], [0])

    def test_files_that_come_from_each_other_do_not_hide_a_change(self):
        made = {"x.bin": {"step": 0, "inputs": ["y.bin", "a.c"]}, "y.bin": {"step": 1, "inputs": ["x.bin"]},
                "seg.mp4": {"step": 2, "inputs": ["y.bin"]}, "film.mp4": {"step": 3, "inputs": ["seg.mp4"]}}
        graph = written([step(0, ["x"], ["a.c"], ["x.bin"]), step(1, ["y"], ["x.bin"], ["y.bin"]),
                         step(2, ["enc"], ["y.bin"], ["seg.mp4"]), step(3, ["join"], ["seg.mp4"], ["film.mp4"])], made)
        rows = product_segments.table(graph, ["film.mp4"], {"seg.mp4": fingerprint(A), "film.mp4": fingerprint(A)}.get)
        found = product_segments.affected(graph, rows, ["a.c"])
        self.assertEqual((found["segments"], found["steps"], found["changed"]), (["seg-0"], [0, 1, 2], {"seg-0": ["a.c"]}))


class ReplayTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-segments-test-")
        self.addCleanup(scratch.cleanup)
        self.tree = Path(scratch.name).resolve() / "tree"
        (self.tree / "sub").mkdir(parents=True)

    def replay(self, steps, made=None, ids=None, **more):
        made = made if made is not None else {name: {"step": one["id"], "inputs": list(one["reads"])}
                                              for one in steps for name in one["writes"]}
        return product_segments.replay(self.tree, written(steps, made), ids or [one["id"] for one in steps], **more)

    def test_a_step_is_run_with_its_arguments_its_directory_and_the_variables_it_was_given(self):
        line = 'printf "%s %s %s" "$1" "$LEVEL" "${GONE-unset}" > made.txt; pwd > where.txt'
        rows = self.replay([step(0, [], writes=["sub/made.txt", "sub/where.txt"], runs=[
            run(["sh", "-c", line, "name", product_trace.ROOT + "/assets"], cwd="sub",
                env={"set": {"LEVEL": product_trace.ROOT + "/lv:3"}, "unset": ["GONE"]})])],
            env={**os.environ, "GONE": "here", "LEVEL": "0"})
        self.assertEqual([(row["step"], row["status"]) for row in rows], [(0, "ran")])
        self.assertEqual((self.tree / "sub" / "made.txt").read_text(), "%s/assets %s/lv:3 unset" % (self.tree, self.tree))
        self.assertEqual((self.tree / "sub" / "where.txt").read_text().strip(), str(self.tree / "sub"))
        self.assertGreaterEqual(rows[0]["seconds"], 0)

    def test_a_step_of_another_log_is_run_in_that_logs_environment(self):
        build = step(0, [], writes=["built.txt"], runs=[run(["sh", "-c", 'printf "%s" "$WHO" > built.txt'])])
        command = step(1, [], writes=["ran.txt"], runs=[run(["sh", "-c", 'printf "%s" "$WHO" > ran.txt'])], log=1)
        base = {"PATH": os.environ["PATH"]}
        rows = self.replay([build, command], env=[{**base, "WHO": "the build"}, {**base, "WHO": "the command"}])
        self.assertEqual([row["status"] for row in rows], ["ran", "ran"])
        self.assertEqual(((self.tree / "built.txt").read_text(), (self.tree / "ran.txt").read_text()),
                         ("the build", "the command"))
        self.replay([build, command], env={**base, "WHO": "one for all"})
        self.assertEqual((self.tree / "ran.txt").read_text(), "one for all")

    def test_commands_that_a_pipe_joined_run_together_and_two_writers_one_after_the_other(self):
        # ( printf one; printf two ) | tr a-z A-Z > out.txt, as three recorded commands.
        runs = [run(["sh", "-c", "sleep 0.2; printf 'one '"], stdout=0), run(["sh", "-c", "printf two"], stdout=0, after=[0]),
                run(["tr", "a-z", "A-Z"], stdin=0, stdout=1)]
        rows = self.replay([step(0, [], writes=["out.txt"], runs=runs,
                                 channels=[{"kind": "pipe"}, {"kind": "file", "path": "out.txt", "mode": "truncate"}])],
                           timeout=20)
        self.assertEqual(rows[0]["status"], "ran", rows)
        self.assertEqual((self.tree / "out.txt").read_text(), "ONE TWO")

    def test_a_command_runs_under_the_name_it_was_started_with_and_under_the_limit_of_processes(self):
        import resource
        import shutil
        named = run(["renamed-shell", "-c", 'echo "$0" > name.txt'], program=shutil.which("sh"))
        rows = self.replay([step(0, [], writes=["name.txt"], runs=[named])])
        self.assertEqual(rows[0]["status"], "ran", rows)
        self.assertEqual((self.tree / "name.txt").read_text().strip(), "renamed-shell")
        soft, hard = resource.getrlimit(resource.RLIMIT_NPROC)
        # The limit asked for is never the one this test itself runs under: a command would print that one with
        # or without the replay's own (the tests of this repository are often run under the very same number).
        wanted = product_segments.PROCESSES - (96 if soft == product_segments.PROCESSES else 0)
        if shutil.which("bash") and (hard == resource.RLIM_INFINITY or hard >= wanted):
            with unittest.mock.patch.object(product_segments, "PROCESSES", wanted):
                rows = self.replay([step(0, [], writes=["limit.txt"], runs=[run(["bash", "-c", "ulimit -u > limit.txt"])])])
            self.assertEqual(rows[0]["status"], "ran", rows)
            self.assertEqual((self.tree / "limit.txt").read_text().strip(), str(wanted))

    def test_a_file_on_a_standard_stream_is_opened_the_way_it_was(self):
        (self.tree / "in.txt").write_text("abc")
        (self.tree / "log.txt").write_text("kept ")
        rows = self.replay([step(0, [], ["in.txt"], ["log.txt"], runs=[run(["cat"], stdin=0, stdout=1, stderr=2)],
                                 channels=[{"kind": "file", "path": "in.txt", "mode": "read"},
                                           {"kind": "file", "path": "log.txt", "mode": "append"}, {"kind": "null"}])],
                           made={})
        self.assertEqual(rows[0]["status"], "ran", rows)
        self.assertEqual((self.tree / "log.txt").read_text(), "kept abc")

    def test_a_command_ends_as_it_ended_in_the_trace_or_the_step_failed(self):
        ended = [step(0, [], runs=[run(["sh", "-c", "exit 3"], exit=3)])]
        self.assertEqual(self.replay(ended)[0]["status"], "ran")
        other = [step(0, [], runs=[run(["sh", "-c", "echo broken >&2; exit 3"])]), step(1, ["true"])]
        rows = self.replay(other)
        self.assertEqual([row["status"] for row in rows], ["failed", "not_run"])
        self.assertEqual((rows[0]["exit"], rows[0]["shown"].strip()), ([3], "broken"))
        # A command that a signal ended in the trace (no status is recorded of it) has run only where a signal ends
        # it again: one that ends by itself now, with 0 too, did not run as it did (tests/test_product_replay.py).
        signalled = [step(0, [], runs=[run(["sh", "-c", "exit 0"], exit=None)])]
        self.assertEqual((self.replay(signalled)[0]["status"], self.replay(signalled)[0]["exit"]), ("failed", [0]))
        signalled = [step(0, [], runs=[run(["sh", "-c", "kill -KILL $$"], exit=None)])]
        self.assertEqual((self.replay(signalled)[0]["status"], self.replay(signalled)[0]["exit"]), ("ran", [-9]))

    def test_a_file_the_step_made_is_removed_before_it_runs_so_an_old_one_is_not_taken_for_a_new_one(self):
        (self.tree / "seg.raw").write_text("old")
        (self.tree / "table.bin").write_text("as it was")
        quiet = step(0, ["true"], reads=["table.bin"], writes=["seg.raw", "table.bin"])
        rows = self.replay([quiet])
        self.assertEqual((rows[0]["status"], rows[0]["missing"]), ("failed", ["seg.raw"]))
        self.assertFalse((self.tree / "seg.raw").exists())
        self.assertEqual((self.tree / "table.bin").read_text(), "as it was")  # a file it also read is left

    def test_a_step_that_takes_too_long_is_ended_with_everything_it_started(self):
        marker = self.tree / "late.txt"
        began = time.monotonic()
        rows = self.replay([step(0, [], runs=[run(["sh", "-c", "(sleep 3; echo late > late.txt) & sleep 30"])])],
                           timeout=1)
        self.assertEqual(rows[0]["status"], "timed_out")
        self.assertLess(time.monotonic() - began, 10)
        time.sleep(3.5)
        self.assertFalse(marker.exists())

    def test_a_step_that_no_longer_fits_the_tree_is_stale(self):
        (self.tree / "build").mkdir()
        scene = run(["./build/scene", "shot.cfg"], program=product_trace.ROOT + "/build/scene")
        self.assertEqual(self.replay([step(0, [], ["build/scene", "shot.cfg"], runs=[scene])])[0],
                         {"step": 0, "status": "stale", "seconds": 0.0, "why": "program"})
        (self.tree / "build" / "scene").write_text("#!/bin/sh\ntrue\n")
        os.chmod(self.tree / "build" / "scene", 0o755)
        self.assertEqual(self.replay([step(0, [], ["build/scene", "shot.cfg"], runs=[scene])])[0]["why"], "file")
        (self.tree / "shot.cfg").write_text("x")
        self.assertEqual(self.replay([step(0, [], ["build/scene", "shot.cfg"], runs=[scene])])[0]["status"], "ran")
        self.assertEqual(self.replay([step(0, [], runs=[run(["true"], cwd="gone")])])[0]["why"], "directory")
        self.assertEqual(self.replay([step(0, [], runs=[run(["true"], cwd=None)])])[0]["why"], "directory")
        self.assertEqual(self.replay([step(0, [], runs=[run(["true"], cwd="../..")])])[0]["why"], "directory")
        self.assertEqual(self.replay([step(0, [], runs=[run(["no-such-program-of-any-machine"])])])[0]["why"], "program")
        unfit = step(0, ["true"], replayable=False, why="A command of this step ran in a directory outside the tree.")
        self.assertEqual([row["status"] for row in self.replay([unfit, step(1, ["true"])])], ["stale", "not_run"])
        self.assertEqual(self.replay([step(0, ["true"])], ids=[7])[0], {"step": 7, "status": "stale", "seconds": 0.0,
                                                                        "why": "unknown"})

    def test_the_replay_is_one_command_for_a_caller_that_runs_it_in_a_sandbox(self):
        graph = written([step(0, [], writes=["made.txt"], runs=[run(["sh", "-c", "echo made > made.txt"])]),
                         step(1, [], runs=[run(["sh", "-c", "exit 2"])])], {"made.txt": {"step": 0, "inputs": []}})
        (self.tree.parent / "graph.json").write_text(json.dumps(graph))
        words = [sys.executable, "-m", "nanolize.product_segments", "replay", "--tree", str(self.tree), "--graph",
                 str(self.tree.parent / "graph.json")]
        done = subprocess.run([*words, "--steps", "0"], capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, [row["status"] for row in json.loads(done.stdout)]), (0, ["ran"]), done.stderr)
        self.assertEqual((self.tree / "made.txt").read_text(), "made\n")
        done = subprocess.run([*words, "--steps", "0,1", "--output", str(self.tree.parent / "rows.json")],
                              capture_output=True, text=True, timeout=120)
        rows = json.loads((self.tree.parent / "rows.json").read_text())
        self.assertEqual((done.returncode, [row["status"] for row in rows]), (1, ["ran", "failed"]))

    def test_the_command_takes_one_environment_a_log_and_refuses_several_logs_without_them(self):
        # Review trace2, finding 13: a build step's launcher and the command's each had an environment of its own.
        build = step(0, [], writes=["built.txt"], runs=[run(["sh", "-c", 'printf "%s" "$WHO" > built.txt'])])
        command = step(1, [], writes=["ran.txt"], runs=[run(["sh", "-c", 'printf "%s" "$WHO" > ran.txt'])], log=1)
        graph = written([build, command], {"built.txt": {"step": 0, "inputs": []}, "ran.txt": {"step": 1, "inputs": []}})
        (self.tree.parent / "graph.json").write_text(json.dumps(graph))
        base = {"PATH": os.environ["PATH"]}
        (self.tree.parent / "env.json").write_text(json.dumps([{**base, "WHO": "the build"}, {**base, "WHO": "the command"}]))
        words = [sys.executable, "-m", "nanolize.product_segments", "replay", "--tree", str(self.tree), "--graph",
                 str(self.tree.parent / "graph.json"), "--steps", "0,1"]
        refused = subprocess.run(words, capture_output=True, text=True, timeout=120)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("--env is needed for a graph of several logs", refused.stderr)
        self.assertFalse((self.tree / "built.txt").exists())
        done = subprocess.run([*words, "--env", str(self.tree.parent / "env.json")], capture_output=True, text=True,
                              timeout=120)
        self.assertEqual((done.returncode, [row["status"] for row in json.loads(done.stdout)]), (0, ["ran", "ran"]), done.stderr)
        self.assertEqual(((self.tree / "built.txt").read_text(), (self.tree / "ran.txt").read_text()),
                         ("the build", "the command"))


class BisectTests(unittest.TestCase):
    def trial(self, bad=(), broken=()):
        """A test that passes unless a bad file is among the changes; a set in ``broken`` does not build."""
        self.asked = []

        def test(subset):
            self.asked.append(tuple(subset))
            if any(set(group) <= set(subset) and not set(need) <= set(subset) for group, need in broken):
                return None
            return not set(subset) & set(bad)
        return test

    def test_of_three_changed_files_the_one_that_changes_the_film_is_dropped(self):
        for bad in ("a.c", "b.c", "c.c"):
            kept, dropped = product_segments.bisect(["a.c", "b.c", "c.c"], self.trial(bad=[bad]))
            self.assertEqual((kept, dropped), ([name for name in ("a.c", "b.c", "c.c") if name != bad], [bad]))
            self.assertLessEqual(len(self.asked), 6)

    def test_a_subset_that_does_not_build_is_no_answer_and_the_good_changes_are_still_kept(self):
        # a.c's change needs b.c's (alone it does not build); c.c changes the film.
        test = self.trial(bad=["c.c"], broken=[(["a.c"], ["b.c"])])
        self.assertEqual(product_segments.bisect(["a.c", "b.c", "c.c"], test), (["a.c", "b.c"], ["c.c"]))
        # b.c changes the film and a.c does not build without it: both go, c.c stays.
        test = self.trial(bad=["b.c"], broken=[(["a.c"], ["b.c"])])
        self.assertEqual(product_segments.bisect(["a.c", "b.c", "c.c"], test), (["c.c"], ["a.c", "b.c"]))

    def test_all_changes_are_kept_where_they_pass_together_with_one_trial(self):
        self.assertEqual(product_segments.bisect(["a.c", "b.c"], self.trial()), (["a.c", "b.c"], []))
        self.assertEqual(self.asked, [("a.c", "b.c")])
        self.assertEqual(product_segments.bisect([], self.trial()), ([], []))
        self.assertEqual(self.asked, [])

    def test_several_bad_files_among_many_are_all_found_and_nothing_is_asked_twice(self):
        names = ["f%02d.c" % at for at in range(16)]
        kept, dropped = product_segments.bisect(names, self.trial(bad=["f03.c", "f11.c"]))
        self.assertEqual(dropped, ["f03.c", "f11.c"])
        self.assertEqual(kept, [name for name in names if name not in dropped])
        self.assertEqual(len(self.asked), len(set(self.asked)))
        self.assertLessEqual(len(self.asked), 40)

    def test_only_a_pass_counts(self):
        # Nothing passes, not even no change at all: everything is dropped, after two trials.
        names = ["f%d.c" % at for at in range(8)]
        self.assertEqual(product_segments.bisect(names, self.trial(bad=names, broken=[([], ["no", "such"])])), ([], names))
        self.assertEqual(self.asked, [tuple(names), ()])
        self.assertEqual(product_segments.bisect(["a.c", "b.c"], lambda subset: False), ([], ["a.c", "b.c"]))
        self.assertEqual(product_segments.bisect(["a.c", "b.c"], lambda subset: None), ([], ["a.c", "b.c"]))
        # What is kept in the end was tested together and passed.
        test = self.trial(bad=["b.c"])
        kept, _ = product_segments.bisect(["a.c", "b.c", "c.c", "d.c"], test)
        self.assertIn(tuple(kept), self.asked)
        self.assertTrue(test(kept))

    def test_the_trials_are_limited_and_what_is_dropped_then_still_passes(self):
        names = ["f%02d.c" % at for at in range(32)]
        test = self.trial(bad=["f05.c", "f17.c", "f29.c"])
        kept, dropped = product_segments.bisect(names, test, limit=6)
        self.assertLessEqual(len(self.asked), 6)
        self.assertTrue({"f05.c", "f17.c", "f29.c"} <= set(dropped))
        self.assertTrue(test(kept))


def unavailable():
    for _ in range(3):  # a trial that fails on a loaded machine is tried again before the live tests are skipped
        ok, why = product_trace.usable()
        if ok:
            break
    return product_sample.missing() or (None if ok else "no trace here: " + why)


@unittest.skipIf(unavailable(), unavailable())
class SampleReplayTests(unittest.TestCase):
    """The sample, traced: a changed scene is found by its segment and checked by its two steps."""

    @classmethod
    def setUpClass(cls):
        from nanolize import product_video
        cls.video = product_video
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-segments-sample-")
        cls.addClassCleanup(scratch.cleanup)
        cls.tree = Path(scratch.name).resolve() / "kept"
        product_sample.project(cls.tree, commit=False)
        cls.env = {**os.environ, "FFMPEG": product_video.tools()["ffmpeg"]}
        log = Path(scratch.name) / "trace.log"
        done = subprocess.run(["bash", "-c", 'ulimit -u 4096; exec "$@"', "_", *product_trace.wrap(["./render.sh"], log)],
                              cwd=cls.tree, env=cls.env, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              timeout=300)
        assert done.returncode == 0, done.stdout + done.stderr
        cls.graph = product_trace.graph(log, cls.tree)
        cls.frozen = {}

        def of(path):
            cls.frozen[path] = product_video.fingerprint(cls.tree / path)
            return cls.frozen[path]
        cls.rows = product_segments.table(cls.graph, [FILM], of)

    def test_the_two_scenes_are_frames_0_to_23_and_24_to_47_of_the_film(self):
        self.assertEqual([(row["path"], row["frames"], row["stream"]) for row in self.rows],
                         [("out/a.mp4", [0, 23], 0), ("out/b.mp4", [24, 47], 0), ("out/score.wav", None, None)])
        self.assertEqual(self.rows[1]["digest"], self.frozen["out/b.mp4"]["digest"])

    def test_a_changed_scene_is_found_replayed_by_its_two_steps_and_is_the_same_again_when_put_back(self):
        scene = self.tree / "src" / "scene_b.c"
        before = scene.read_text(encoding="utf-8")
        other = self.tree / "build" / "scene_a"
        stamp = (other.stat().st_mtime_ns, (self.tree / "out" / "a.mp4").stat().st_mtime_ns)
        found = product_segments.affected(self.graph, self.rows, ["src/scene_b.c"])
        self.assertEqual((found["segments"], found["steps"], found["whole"]), (["seg-1"], [3, 5], False))
        # A change that keeps the program building and changes the pictures it draws.
        product_sample.edit(self.tree, "src/scene_b.c", "sin(40.0 * r - 3.0 * t)", "sin(41.0 * r - 3.0 * t)")
        rows = product_segments.replay(self.tree, self.graph, found["steps"], env=self.env)
        self.assertEqual([(row["step"], row["status"]) for row in rows], [(3, "ran"), (5, "ran")], rows)
        changed = self.video.fingerprint(self.tree / "out" / "b.mp4")
        self.assertNotEqual(changed["digest"], self.frozen["out/b.mp4"]["digest"])
        self.assertEqual(changed["streams"][0]["units"], 24)
        scene.write_text(before, encoding="utf-8")
        rows = product_segments.replay(self.tree, self.graph, found["steps"], env=self.env)
        self.assertEqual([row["status"] for row in rows], ["ran", "ran"], rows)
        self.assertEqual(self.video.fingerprint(self.tree / "out" / "b.mp4")["digest"], self.frozen["out/b.mp4"]["digest"])
        # The other scene's program was not built again and its segment was not rendered again.
        self.assertEqual((other.stat().st_mtime_ns, (self.tree / "out" / "a.mp4").stat().st_mtime_ns), stamp)

    def test_a_build_step_traced_by_itself_gives_the_same_segments_units_and_replay(self):
        # The sample with its two compile lines in a build script of their own: two logs, one graph.
        from nanolize import product_manifest
        tree = self.tree.parent / "apart"
        product_sample.project(tree, commit=False)
        script = (tree / "render.sh").read_text(encoding="utf-8")
        compile_lines = [line for line in script.splitlines() if line.startswith("cc ")]
        self.assertEqual(len(compile_lines), 2)
        (tree / "build.sh").write_text("#!/bin/sh\nset -eu\nmkdir -p build out\n" + "\n".join(compile_lines) + "\n")
        (tree / "render.sh").write_text("\n".join(line for line in script.splitlines() if line not in compile_lines) + "\n")
        logs = []
        for name, argv in (("build", ["sh", "build.sh"]), ("command", ["./render.sh"])):
            logs.append(tree.parent / (name + ".log"))
            done = subprocess.run(["bash", "-c", 'ulimit -u 4096; exec "$@"', "_", *product_trace.wrap(argv, logs[-1])],
                                  cwd=tree, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                  timeout=300)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        graph = product_trace.graph(logs, tree)
        tracked = [*product_sample.USED, *product_sample.UNUSED, "build.sh"]
        self.assertEqual(product_trace.need(graph, tracked, listings=False),
                         ["build.sh", "render.sh", "src/common.h", "src/scene_a.c", "src/scene_b.c", "tools/score.py"])
        units = {unit["id"]: unit for unit in product_manifest.units(graph, product_trace.need(graph, tracked, listings=False))}
        self.assertEqual(sorted(units), ["driver", "shared-1", "unit-scene_a", "unit-scene_b", "unit-score"])
        self.assertEqual((units["unit-scene_b"]["files"], units["unit-scene_b"]["programs"], units["driver"]["files"]),
                         (["src/scene_b.c"], ["build/scene_b"], ["build.sh", "render.sh"]))
        frozen = {}
        rows = product_segments.table(graph, [FILM], lambda path: frozen.setdefault(path, self.video.fingerprint(tree / path)))
        self.assertEqual([(row["path"], row["frames"]) for row in rows[:2]], [("out/a.mp4", [0, 23]), ("out/b.mp4", [24, 47])])
        found = product_segments.affected(graph, rows, ["src/scene_b.c"])
        steps = {step["id"]: step for step in graph["steps"]}
        self.assertEqual([(steps[number]["log"], steps[number]["commands"][0][0]) for number in found["steps"]],
                         [(0, "cc"), (1, "./build/scene_b")])
        product_sample.edit(tree, "src/scene_b.c", "sin(40.0 * r - 3.0 * t)", "sin(41.0 * r - 3.0 * t)")
        again = product_segments.replay(tree, graph, found["steps"], env=[self.env, self.env])
        self.assertEqual([row["status"] for row in again], ["ran", "ran"], again)
        self.assertNotEqual(self.video.fingerprint(tree / "out" / "b.mp4")["digest"], frozen["out/b.mp4"]["digest"])

    def test_a_scene_that_no_longer_compiles_fails_at_its_compile_step_and_its_segment_is_not_rendered(self):
        scene = self.tree / "src" / "scene_a.c"
        before = scene.read_text(encoding="utf-8")
        self.addCleanup(lambda: (scene.write_text(before, encoding="utf-8"),
                                 product_segments.replay(self.tree, self.graph, [2, 4], env=self.env)))
        scene.write_text(before + "\nthis is no C\n", encoding="utf-8")
        rows = product_segments.replay(self.tree, self.graph, [2, 4], env=self.env)
        self.assertEqual([(row["step"], row["status"]) for row in rows], [(2, "failed"), (4, "not_run")])
        self.assertIn("scene_a.c", rows[0]["shown"])


if __name__ == "__main__":
    unittest.main()
