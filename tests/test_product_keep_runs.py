# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A render that takes its pictures away again, under a directory it names anew each time (product_runs, product_keep).

The removing project is the pictures project (product_pictures) with one difference, in
``render.sh`` alone (``REMOVING``): the frames and the score are written into a scratch directory
named by the shell's process number, ``out/.tmp_<pid>``, the encoder reads them there and writes
the film straight to the declared output, and the script removes the directory when it ends. A
job in visual mode has to seal such a project by its pictures and compare its candidates by
theirs: the first render keeps what its command writes and its plan says so, every later render
is kept for that word and found under the name its directory has that time, and each way of not
having a picture is said apart: the machine's is never a verdict, and none is a pass.

A project that leaves its pictures (the pictures project itself) is rendered beside it: no later
render of it has a keeper, and its records are what they were before there was one. And one that
leaves them in a directory it names anew at every run (``LEFT``): no later render has a keeper
either, and the pictures are found in the tree under the name their directory has that time.

The first class needs no render: where a plan's file is read, and which render keeps. The last
is a job of the removing project, driven by its tools: frozen, sealed and compared.
"""
import errno
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import product_pictures as pictures
import test_product_runs as render_tests
import test_product_visual_job as job_tests
import test_product_visual_runs as visual_tests
from nanolize import performance_commands as commands
from nanolize import product_encode, product_keep, product_runs as runs, product_trace, product_visual
from nanolize.job_tools import invoke, product

FILM = pictures.FILM
# What the removing project's render.sh has in the place of the pictures project's lines.
REMOVING = (
    ("mkdir -p build out/frames\n", 'mkdir -p build out\nwork="out/.tmp_$$"\nmkdir "$work"\ntrap \'rm -rf "$work"\' EXIT\n'),
    ('-start_number "$2" "out/frames/frame-%d.png"\n', '-start_number "$2" "$work/frame-%d.png"\n'),
    ("python3 tools/score.py out/score.wav\n", 'python3 tools/score.py "$work/score.wav"\n'),
    ('-i "out/frames/frame-%d.png" -i out/score.wav ', '-i "$work/frame-%d.png" -i "$work/score.wav" '),
)
OUTSIDE = ('work="out/.tmp_$$"\n', 'work="/tmp/.frames_$$"\n')  # a candidate that writes no picture into its tree
# The same project where the script names the directory at random and leaves it.
LEFT = (("mkdir -p build out/frames\n", "mkdir -p build out\nwork=$(mktemp -d out/.tmp_XXXXXX)\n"), *REMOVING[1:])
NO_INOTIFY = OSError(errno.ENOSYS, "this system has no inotify: none")  # a machine whose keeper keeps nothing


def removing(target, lines=REMOVING):
    """Make the removing project at ``target`` (a path that does not exist), a repository with one commit;
    with ``lines`` (LEFT) the project that leaves its directory."""
    pictures.project(target, commit=False)
    for old, new in lines:
        pictures.sample.edit(target, "render.sh", old, new)
    pictures._git(target, "init", "--quiet", "--initial-branch=main")
    pictures._git(target, "add", "--all")
    pictures._git(target, "commit", "--quiet", "--message", "The removing project")


class HadTests(unittest.TestCase):
    """Where a file of a plan is read after a render, and which render keeps what its command writes."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.top = Path(temporary.name).resolve()
        self.tree, self.store = self.top / "tree", self.top / "scratch" / runs.KEPT / "film"
        for path in (self.tree / "out" / "frames", self.store / "out" / ".tmp_2"):
            path.mkdir(parents=True)

    def write(self, top, *names):
        for name in names:
            (top / name).parent.mkdir(parents=True, exist_ok=True)
            (top / name).write_text("the file " + name)

    def kept(self, **more):
        return {"store": str(self.store), "complete": True, "kept": 2, **more}

    def test_a_file_is_the_tree_s_where_it_stands_else_the_kept_one_and_never_one_of_a_keeper_that_was_not_complete(self):
        self.write(self.tree, "out/frames/a.png", "out/both.png")
        self.write(self.store, "out/.tmp_2/a.png", "out/both.png")
        had = runs._Had(self.tree, self.kept())
        self.assertEqual((had.cause, had.file("out/frames/a.png"), had.file("out/.tmp_2/a.png")),
                         (None, self.tree / "out/frames/a.png", self.store / "out/.tmp_2/a.png"))
        self.assertEqual(had.file("out/both.png"), self.tree / "out/both.png")  # the tree's first, as ever
        self.assertEqual([had.file(name) for name in ("out/none.png", "../tree/out/both.png", "/etc/passwd", "out")], [None] * 4)
        # A link in the tree is no file of it; what was kept under that path is a file the render wrote there.
        (self.tree / "out" / "link.png").symlink_to("both.png")
        self.assertIsNone(had.file("out/link.png"))
        self.write(self.store, "out/link.png")
        self.assertEqual(had.file("out/link.png"), self.store / "out/link.png")
        # No keeper: the tree alone. A keeper that was not complete: the tree alone, and its cause.
        self.assertEqual((runs._Had(self.tree).cause, runs._Had(self.tree).file("out/.tmp_2/a.png")), (None, None))
        short = runs._Had(self.tree, self.kept(complete=False, cause="OSError: no watch"))
        self.assertEqual((short.cause, short.file("out/.tmp_2/a.png"), short.file("out/both.png")),
                         ("OSError: no watch", None, self.tree / "out/both.png"))
        with self.assertRaisesRegex(RuntimeError, r"not all kept \(OSError: no watch\)"):
            short.unkept()
        self.assertEqual(short.said(), {"said": "the files the render took away before it ended were not all kept: OSError: no watch"})
        for sure in (had, runs._Had(self.tree)):
            sure.unkept()  # (a complete keeper, or none: nothing is the machine's)
            self.assertEqual((sure.cause, sure.said()), (None, {}))

    def test_a_plan_s_files_are_found_under_their_own_paths_and_else_in_the_one_directory_of_another_name(self):
        plan = ["out/.tmp_7/a.png", "out/.tmp_7/b.png", "out/.tmp_7/score.wav"]
        self.write(self.store, "out/.tmp_2/a.png", "out/.tmp_2/b.png", "out/.tmp_2/score.wav")
        had = runs._Had(self.tree, self.kept())
        # Under their own paths alone: none is there (what the plan of a first render is asked).
        self.assertEqual(had.find(plan, False), ({}, plan, {}))
        # Elsewhere: the one directory at the same place that differs in one component and holds them all.
        found, missing, doubled = had.find(plan)
        self.assertEqual((found, missing, doubled),
                         ({name: self.store / name.replace(".tmp_7", ".tmp_2") for name in plan}, [], {}))
        self.assertEqual(had.at, {})  # a search keeps nothing: who packs an output's pictures says which files they were
        # ... in the tree as in what was kept, and a link is no directory of either.
        self.write(self.tree, "out/frames/a.png", "out/frames/b.png")
        (self.tree / "out" / "linked").symlink_to("frames")
        self.assertEqual(runs._Had(self.tree).find(["out/.tmp_7/a.png", "out/.tmp_7/b.png"]),
                         ({"out/.tmp_7/a.png": self.tree / "out/frames/a.png", "out/.tmp_7/b.png": self.tree / "out/frames/b.png"}, [], {}))
        self.assertEqual(sorted(runs._folders(self.tree, "out")), ["frames"])
        self.assertEqual([runs._folders(self.tree, name) for name in ("out/linked", "out/none", "../scratch", "out/frames/a.png")],
                         [[]] * 4)
        # Two directories that hold them as different files: neither, and both are named.
        found, missing, doubled = had.find(["out/.tmp_7/a.png", "out/.tmp_7/b.png"])
        self.assertEqual((found, missing, doubled), ({}, [], {"out/.tmp_7": ["out/.tmp_2", "out/frames"]}))
        # What a render of the original says of files it lacks. Its first: the tree's reason, with the keeper's cause.
        pictured = {"pictures": plan[:2], "inputs": plan[2:]}
        self.assertEqual(runs._files(had, pictured, True), (None, {"why": "pictures_unreadable"}))
        short = runs._Had(self.tree, self.kept(complete=False, cause="OSError: no watch"))
        self.assertEqual(runs._files(short, pictured, True), (None, {"why": "pictures_unreadable", **short.said()}))
        # A later one has them in the directory of another name; where its keeper kept not all, that is the machine's.
        self.assertEqual(runs._files(had, pictured, False), ({name: self.store / name.replace(".tmp_7", ".tmp_2") for name in plan}, None))
        self.assertRaises(RuntimeError, runs._files, short, pictured, False)
        # It says the bare code where the plan's files were left (as it always did), and the files where the plan
        # says that they were kept or a directory is there twice.
        lacks = {"pictures": ["out/frames/a.png"], "inputs": ["out/none.txt"]}
        self.assertEqual(runs._files(had, lacks, False), (None, {"why": "no_encoder_command"}))
        self.assertEqual(runs._files(had, {**lacks, "kept": True}, False),
                         (None, {"why": "no_encoder_command", "said": runs._lacking(["out/none.txt"], {})}))
        self.assertEqual(runs._files(had, {"pictures": plan[:2], "inputs": []}, False),
                         (None, {"why": "pictures_unreadable", "said": runs._lacking([], doubled)}))
        self.assertEqual(runs._absent(had, {"pictures": ["out/.tmp_7/a.png", "out/.tmp_7/b.png"]}, found, doubled),
                         {"missing": ["out/.tmp_7/a.png", "out/.tmp_7/b.png"], "missed": 2,
                          "doubled": {"out/.tmp_7": ["out/.tmp_2", "out/frames"]}})
        self.assertIn("more than one directory, as different files: out/.tmp_2, out/frames", runs._lacking([], doubled))
        self.assertEqual(runs._lacking(plan, {}), "3 of the files the encoder step read are not there, under their own paths "
                         "or together in a directory of another name: " + ", ".join(plan))

    def test_each_output_s_files_are_those_that_were_packed_for_it_whatever_is_found_for_another_afterwards(self):
        # Two outputs of one command whose plans name the same paths. The first's pictures stand under their own
        # paths; the second's, one more, are all in one directory of another name, as other files.
        self.write(self.tree, "out/frames/1.png", "out/frames/2.png", *("out/frames_x/%d.png" % number for number in (1, 2, 3)))
        plans = {"out/a.mp4": {"pictures": ["out/frames/1.png", "out/frames/2.png"], "inputs": []},
                 "out/b.mp4": {"pictures": ["out/frames/1.png", "out/frames/2.png", "out/frames/3.png"], "inputs": []}}
        had, packed = runs._Had(self.tree), {}

        def pack(pictures, target, tools, timeout):
            packed[Path(target).name] = pictures
            return {"sha256": "0" * 64, "pictures": len(pictures)}

        with patch.object(product_visual, "pack", side_effect=pack):
            for output, plan in plans.items():
                answer = runs._packed(self.tree, {}, plan, (), output, self.top / Path(output).name, {}, time.monotonic() + 60, had)
                self.assertEqual(answer["pack"]["pictures"], len(plan["pictures"]))
        # What the encoder step of each is run on afterwards (``_Had.at``'s of the output) is what was packed for it.
        for output, plan in plans.items():
            self.assertEqual([str(had.at[output][path]) for path in plan["pictures"]], packed[Path(output).name])
        self.assertEqual((had.at["out/a.mp4"]["out/frames/1.png"], had.at["out/b.mp4"]["out/frames/1.png"]),
                         (self.tree / "out/frames/1.png", self.tree / "out/frames_x/1.png"))
        stage = self.top / "stage"
        stage.mkdir()
        self.assertTrue(product_encode._staged(str(self.tree), str(stage), {**plans["out/a.mp4"], "runs": [{"cwd": "."}]},
                                               "out/a.mp4", {}, had.at["out/a.mp4"]))
        self.assertTrue(os.path.samefile(stage / "out/frames/1.png", self.tree / "out/frames/1.png"))

    def test_only_the_traced_first_render_and_the_renders_of_a_plan_that_says_kept_keep(self):
        plan, kept = {"pictures": ["out/frames/a.png"], "inputs": []}, {"pictures": ["out/.tmp_7/a.png"], "inputs": [], "kept": True}
        against = lambda plan: {"film": {FILM: {"digests": [], "visual": {"plan": plan}}, "out/other.mp4": {"digests": []}}}  # noqa: E731
        for entry, keeps in (({"visual": True, "trace": True}, True), ({"visual": True}, False), ({"trace": True}, False), ({}, False),
                             ({"visual": {"film": {FILM: plan}}}, False), ({"visual": {"film": {FILM: kept}}}, True),
                             ({"visual": {"film": {FILM: {"why": "no_pictures"}}}}, False),
                             ({"visual": {"other": {FILM: kept}}}, False), ({"visual": {"film": None}}, False),
                             ({"against": against(plan)}, False), ({"against": against(kept)}, True),
                             ({"against": {"other": against(kept)["film"]}}, False),
                             ({"against": against({**kept, "kept": "yes"})}, False)):
            with self.subTest(entry=entry):
                self.assertIs(runs._keeps(entry, "film"), keeps)

    def test_the_digests_the_copies_and_the_stage_take_a_file_from_where_the_render_has_it(self):
        self.write(self.store, "out/.tmp_2/a.png", "out/.tmp_2/score.wav")
        self.write(self.tree, "tools/encode.sh")
        plan = {"pictures": ["out/.tmp_7/a.png"], "inputs": ["out/.tmp_7/score.wav", "tools/encode.sh"],
                "runs": [{"cwd": "."}]}
        at = runs._Had(self.tree, self.kept()).find([*plan["pictures"], *plan["inputs"]])[0]
        recorded = product_encode.digests(self.tree, plan["inputs"], at)
        self.assertEqual(recorded, {"out/.tmp_7/score.wav": commands._digest(str(self.store / "out/.tmp_2/score.wav")),
                                    "tools/encode.sh": commands._digest(str(self.tree / "tools/encode.sh"))})
        self.assertEqual(product_encode.digests(self.tree, plan["inputs"]),  # told nothing: the tree's own, as ever
                         {"out/.tmp_7/score.wav": None, "tools/encode.sh": recorded["tools/encode.sh"]})
        copies = self.top / "kept" / "film.inputs"
        copies.parent.mkdir()
        product_encode.keep(self.tree, plan, recorded, copies, at)
        self.assertEqual((copies / "0").read_text(), "the file out/.tmp_2/score.wav")
        with self.assertRaises(ValueError):  # told nothing, the file is no file of the tree: no copy is kept
            product_encode.keep(self.tree, plan, recorded, self.top / "kept" / "untold.inputs")
        # The stage holds each picture at the PLAN's own path, whatever name its directory had this time.
        stage = self.top / "stage"
        stage.mkdir()
        self.assertTrue(product_encode._staged(str(self.tree), str(stage), plan, FILM, product_encode.copies(copies, plan), at))
        self.assertEqual(sorted(str(path.relative_to(stage)) for path in stage.rglob("*") if path.is_file()),
                         ["out/.tmp_7/a.png", "out/.tmp_7/score.wav", "tools/encode.sh"])
        self.assertTrue(os.path.samefile(stage / "out/.tmp_7/a.png", self.store / "out/.tmp_2/a.png"))


@unittest.skipIf(visual_tests.MISSING, visual_tests.MISSING)
class Removing(visual_tests.Pictures):
    """The removing project, committed, and its first render: traced, asked for its pictures, kept."""

    LINES = REMOVING

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        removing(cls.root, cls.LINES)
        cls.head = pictures.head(cls.root)
        render_tests.unconfined_where_no_sandbox(cls)
        cls.kept = cls.top / "kept"
        cls.reference = cls.batch(name="1", trace=True, keep=str(cls.kept / "1"), visual=True)
        cls.first = cls.reference["commands"]["film"]
        if cls.first.get("trace") != "strace":
            raise unittest.SkipTest("no trace where these tests run: " + str(product_trace.usable()[1]))
        cls.pack = cls.kept / "1" / "film" / product_visual.kept_name(FILM)
        cls.script = (cls.root / "render.sh").read_text()

    def against(self, **more):
        """What a comparison holds the film against (product_runs._judged's, with the pictures): the first
        render's film, pack and copies as the freeze kept them."""
        record, visual = self.first, self.first["visual"][FILM]
        return {"film": {FILM: {
            "digests": [record["outputs"][FILM]["digest"]], "media": [str(self.kept / "1" / "film" / FILM)],
            "sha256": [record["files"][FILM]["sha256"]], "envelope": None,
            "visual": {"plan": visual["plan"], "inputs": visual["inputs"], "packs": [str(self.pack)],
                       "copies": product_encode.copies(self.kept / "1" / "film" / product_encode.kept(FILM), visual["plan"]),
                       "modes": visual["modes"],
                       "sha256": [visual["pack"]["sha256"]], **{key: visual["pack"][key] for key in runs.FACTS},
                       "limits": product_visual.limits(), "evidence": None, **more}}}}

    def candidate(self, name, *changes, scene=None):
        """The commit of a candidate: render.sh with the replacements ``changes``, and scene A as ``scene``
        (one of product_pictures.VARIANTS) where one is named."""
        script = self.script
        for old, new in changes:
            self.assertEqual(script.count(old), 1, old)
            script = script.replace(old, new)
        return self.commit("candidate-" + name, {**({"render.sh": script} if changes else {}),
                                                 **({"src/scene_a.c": pictures.files(scene)["src/scene_a.c"]} if scene else {})})

    def compared(self, commit):
        """The record of a candidate's render of ``commit``, held against the reference."""
        return self.film(commit, original=self.reference["tree"], against=self.against())

    def verdict(self, commit):
        return (self.compared(commit).get("judged") or {}).get(FILM, {}).get("visual")


class FreezeTests(Removing):
    """The original's renders: sealed by pictures the render took away, under whatever name their directory had."""

    def test_the_first_render_is_held_by_the_pictures_it_took_away_and_its_plan_says_that_they_were_kept(self):
        record = self.first
        self.assertEqual((record["status"], list(record["visual"])), ("rendered", [FILM]))
        visual = record["visual"][FILM]
        self.assertEqual(sorted(visual), ["inputs", "modes", "own", "pack", "plan", "repeatable"], visual)
        plan = visual["plan"]
        # The pictures and the score lay in the directory the script named by its process and removed.
        work = os.path.dirname(plan["pictures"][0])
        self.assertRegex(work, r"^out/\.tmp_\d+$")
        self.assertEqual((plan["pictures"], plan["inputs"], plan["kept"]),
                         ([work + "/frame-%d.png" % number for number in range(pictures.FRAMES)], [work + "/score.wav"], True))
        # The render left none of them in its tree, and nothing of the keeper's is among what it wrote.
        self.assertEqual([name for name in self.reference["tree"]["products"] if ".tmp_" in name or runs.KEPT in name], [])
        # They are packed, the score is kept as a copy, and the step, run again on them, wrote the render's film.
        self.assertEqual((visual["pack"]["pictures"], visual["repeatable"], visual["own"]), (pictures.FRAMES, True, []))
        self.assertEqual(visual["pack"]["sha256"], commands._digest(str(self.pack)))
        copy = self.kept / "1" / "film" / product_encode.kept(FILM) / "0"
        self.assertEqual(commands._digest(str(copy)), visual["inputs"][work + "/score.wav"])

    def test_a_later_render_is_kept_for_the_plan_s_word_and_its_pictures_are_found_under_another_name(self):
        started, real = [], product_keep.Keeper

        def keeper(tree, store, *more):
            started.append(Path(store).name)
            return real(tree, store, *more)

        with patch.object(product_keep, "Keeper", side_effect=keeper):
            record = self.film(visual=self.plans, visual_packs={"film": {FILM: [str(self.pack)]}}, keep=str(self.top / "kept-2"))
        visual = record["visual"][FILM]
        self.assertEqual((started, sorted(visual)), (["film"], ["inputs", "modes", "own", "pack", "plan", "repeatable"]), visual)
        # The same pictures, byte for byte, the same score under the plan's own path, and the step repeats.
        first = self.first["visual"][FILM]
        self.assertEqual((visual["plan"], visual["inputs"], visual["pack"]["sha256"], visual["repeatable"], visual["own"]),
                         (first["plan"], first["inputs"], first["pack"]["sha256"], True, []))
        # A plan without the word gives its render no keeper: the tree alone is searched, where this render left nothing.
        plain = {key: value for key, value in first["plan"].items() if key != "kept"}
        with patch.object(product_keep, "Keeper", side_effect=AssertionError("kept")):
            record = self.film(visual={"film": {FILM: plain}}, keep=str(self.top / "kept-3"))
        self.assertEqual(record["visual"], {FILM: {"why": "pictures_unreadable"}})

    def test_a_later_render_that_lacks_a_file_of_the_plan_names_it_and_one_whose_keeper_failed_is_the_machine_s(self):
        plan = self.plans["film"][FILM]
        work = os.path.dirname(plan["pictures"][0])
        # Never written: a picture no render of the original has. The reason is the original's, with the names.
        more = {**plan, "pictures": [*plan["pictures"], work + "/frame-99.png"]}
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            visual = self.film(visual={"film": {FILM: more}}, keep=str(self.top / "kept-lacks"))["visual"][FILM]
        self.assertEqual((sorted(visual), visual["why"]), (["said", "why"], "pictures_unreadable"), visual)
        self.assertRegex(visual["said"], r"^%d of the files the encoder step read are not there, .*: %s/frame-0\.png, "
                         % (pictures.FRAMES + 2, work.replace(".", r"\.")))
        # ... and another file of the step: the step cannot be held.
        more = {**plan, "inputs": [*plan["inputs"], "out/list.txt"]}
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            visual = self.film(visual={"film": {FILM: more}}, keep=str(self.top / "kept-lacks-2"))["visual"][FILM]
        self.assertEqual((visual["why"], visual["said"]), ("no_encoder_command", "1 of the files the encoder step read are not there, "
                                                           "under their own paths or together in a directory of another name: out/list.txt"))
        # The machine's: a keeper that kept nothing. It could not be found out, which is no reason of the original's.
        with patch.object(product_keep, "_system", side_effect=NO_INOTIFY), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.film(visual=self.plans, keep=str(self.top / "kept-unkept"))
        self.assertEqual((record["status"], list(record["visual"][FILM])), ("rendered", ["error"]))
        self.assertRegex(record["visual"][FILM]["error"], r"^RuntimeError: .*not all kept \(OSError: .*no inotify")
        self.assertFalse(list((self.top / "kept-unkept").rglob("*.nut")))

    def test_a_first_render_whose_keeper_failed_is_not_held_by_pictures_and_says_the_keeper_s_cause(self):
        with patch.object(product_keep, "_system", side_effect=NO_INOTIFY), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.film(trace=True, visual=True, keep=str(self.top / "kept-first-unkept"))
        visual = record["visual"][FILM]
        self.assertEqual((record["status"], sorted(visual)), ("rendered", ["said", "why"]), visual)
        self.assertIn(visual["why"], runs.UNKEPT)
        self.assertRegex(visual["said"], r"^the files the render took away before it ended were not all kept: OSError: .*no inotify")
        self.assertFalse(list((self.top / "kept-first-unkept").rglob("*.nut")))


class CompareTests(Removing):
    """A candidate's render, held to the pictures it wrote and took away."""

    def test_the_original_itself_and_a_candidate_within_the_bounds_pass(self):
        # The reference's own film: its render wrote the plan's pictures and took them away as the original did.
        self.assertIsNone(self.verdict(self.head))
        # Other pictures within the bounds, and the film is the original's encoder step's film of them.
        verdict = self.verdict(self.candidate("changed", scene="changed"))
        self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]), (True, {"held": True, "why": None}, []), verdict)
        self.assertGreater(max(figure["reading"] for figure in verdict["figures"].values()), 0)

    def test_a_candidate_whose_film_is_not_the_original_encoder_s_film_of_its_kept_pictures_is_refused(self):
        verdict = self.verdict(self.candidate("lower-quality", ("-crf 15 ", "-crf 30 ")))
        self.assertEqual((verdict["within"], verdict["film"]["held"], verdict["film"]["why"], verdict["missing"]),
                         (False, False, "re_encode_differs", []), verdict)
        # (Its pictures are the original's: they were measured, from what was kept of them.)
        self.assertEqual(max(figure["reading"] for figure in verdict["figures"].values()), 0)
        # Pictures outside the bounds are refused by the pictures, whatever the film.
        far = self.verdict(self.candidate("far", scene="far"))
        self.assertEqual((far["within"], far["missing"]), (False, []), far)

    def test_a_candidate_that_never_writes_a_picture_is_missing_with_names(self):
        plan = self.first["visual"][FILM]["plan"]
        missing = {"within": False, "film": None, "missing": plan["pictures"][:runs.NAMED], "missed": pictures.FRAMES,
                   "nearest": None, "similarity": None, "evidence": []}
        # Its film is the reference's (the pictures lie outside its tree): it did not write the plan's pictures.
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            self.assertEqual(self.verdict(self.candidate("outside", OUTSIDE)), missing)
            # ... and the same where its film is another.
            self.assertEqual(self.verdict(self.candidate("outside-changed", OUTSIDE, scene="changed")), missing)

    def test_a_candidate_whose_keeper_failed_is_not_compared_and_never_different_or_passed(self):
        for name, commit in (("the reference's film", self.head),
                             ("another film", self.candidate("changed-unkept", scene="changed"))):
            with self.subTest(name=name), patch.object(product_keep, "_system", side_effect=NO_INOTIFY), \
                    patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
                verdict = self.verdict(commit)
                self.assertEqual(list(verdict), ["error"], verdict)
                self.assertRegex(verdict["error"], r"^RuntimeError: .*not all kept \(OSError: .*no inotify.*nothing is said")


class LeftTests(Removing):
    """A render that leaves its pictures in a directory it names anew at every run: only its first render is kept,
    and the tree is searched for the one directory that holds the plan's files."""

    LINES = LEFT

    def test_the_pictures_are_found_in_the_tree_under_the_name_their_directory_has_that_time(self):
        first = self.first["visual"][FILM]
        work = os.path.dirname(first["plan"]["pictures"][0])
        self.assertRegex(work, r"^out/\.tmp_\w{6}$")
        self.assertEqual((sorted(first), "kept" in first["plan"], first["repeatable"]),
                         (["inputs", "modes", "own", "pack", "plan", "repeatable"], False, True), first)
        plan = first["plan"]
        with patch.object(product_keep, "Keeper", side_effect=AssertionError("a keeper")):
            later = self.batch(name="2", visual=self.plans, visual_packs={"film": {FILM: [str(self.pack)]}},
                               keep=str(self.top / "kept-2"))
            same = self.verdict(self.head)
            within = self.verdict(self.candidate("changed", scene="changed"))
            lower = self.verdict(self.candidate("lower-quality", ("-crf 15 ", "-crf 30 ")))
            outside = self.verdict(self.candidate("outside", ("work=$(mktemp -d out/.tmp_XXXXXX)\n", 'work=$(mktemp -d /tmp/.frames_XXXXXX)\n')))
        # The later render's directory had another name ...
        names = {name.split("/")[1] for name in later["tree"]["products"] if name.startswith("out/.tmp_")}
        self.assertEqual((len(names), os.path.basename(work) in names), (1, False), names)
        # ... its pictures were found there and packed (the first render's, byte for byte), the score is recorded
        # under the plan's own path, and the step, staged at the plan's own paths, wrote the render's film.
        visual = later["commands"]["film"]["visual"][FILM]
        self.assertEqual(sorted(visual), ["inputs", "modes", "own", "pack", "plan", "repeatable"], visual)
        self.assertEqual((visual["plan"], visual["inputs"], visual["pack"]["sha256"], visual["repeatable"], visual["own"]),
                         (plan, first["inputs"], first["pack"]["sha256"], True, []))
        # A candidate's pictures are found the same way: the reference's own film, pictures within the bounds, a
        # film that is not the original encoder's film of them, and pictures that are not in the tree at all.
        self.assertIsNone(same)
        self.assertEqual((within["within"], within["film"], within["missing"]), (True, {"held": True, "why": None}, []), within)
        self.assertEqual((lower["within"], lower["film"]["held"], lower["film"]["why"]), (False, False, "re_encode_differs"), lower)
        self.assertEqual(outside, {"within": False, "film": None, "missing": plan["pictures"][:runs.NAMED], "missed": pictures.FRAMES,
                                   "nearest": None, "similarity": None, "evidence": []})


class LeavingTests(visual_tests.Pictures):
    """A project that leaves its pictures: kept in its first render alone, and its records are what they were."""

    def test_the_plan_does_not_say_kept_and_no_later_render_and_no_candidate_has_a_keeper(self):
        first = self.first["visual"][FILM]
        self.assertNotIn("kept", first["plan"])
        self.assertEqual(first["plan"], product_encode.plan(self.first["graph"], FILM,
                                                             lambda path: "image" if path.endswith(".png") else None))
        compare = visual_tests.CompareTests.against(self)
        with patch.object(product_keep, "Keeper", side_effect=AssertionError("a keeper")):
            later = self.film(visual=self.plans, visual_packs={"film": {FILM: [str(self.pack)]}}, keep=str(self.top / "kept-2"))
            changed = self.film(self.commit("candidate-changed", pictures.files("changed")),
                                original=self.reference["tree"], against=compare)
            missing = self.film(self.commit("candidate-one-missing", pictures.files("one_missing")),
                                original=self.reference["tree"], against=compare)
        visual = later["visual"][FILM]
        self.assertEqual((sorted(visual), visual["plan"], visual["inputs"], visual["pack"]["sha256"], visual["repeatable"]),
                         (["inputs", "modes", "own", "pack", "plan", "repeatable"], first["plan"], first["inputs"],
                          first["pack"]["sha256"], True))
        verdict = changed["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]), (True, {"held": True, "why": None}, []))
        self.assertEqual(missing["judged"][FILM]["visual"],
                         {"within": False, "film": None, "missing": [pictures.MISSING_PICTURE], "missed": 1, "nearest": None,
                          "similarity": None, "evidence": []})

    def test_its_first_render_says_the_same_with_a_keeper_and_with_one_that_failed(self):
        first = self.first["visual"][FILM]
        with patch.object(product_keep, "_system", side_effect=NO_INOTIFY):
            record = self.film(trace=True, visual=True, keep=str(self.top / "kept-unkept"))
        visual = record["visual"][FILM]
        self.assertEqual(sorted(visual), sorted(first))
        self.assertEqual({key: visual[key] for key in ("inputs", "modes", "own", "repeatable")},
                         {key: first[key] for key in ("inputs", "modes", "own", "repeatable")})
        self.assertEqual((visual["plan"]["pictures"], visual["plan"]["inputs"], "kept" in visual["plan"], visual["pack"]["sha256"]),
                         (first["plan"]["pictures"], first["plan"]["inputs"], False, first["pack"]["sha256"]))


class JobTests(job_tests.Pictured):
    """A product job of the removing project, submitted and not started: its tools are called by hand."""

    def setUp(self):
        super().setUp()
        shutil.rmtree(self.root)  # the pictures project: the removing project takes its place
        removing(self.root)
        self.block, self.head = pictures.product(), pictures.head(self.root)

    def test_the_job_is_sealed_to_be_compared_by_pictures_its_render_took_away_and_compares_its_candidates_by_theirs(self):
        watching, sent = job_tests.sending()
        with watching:
            config, directory, captured = self.frozen(self.block)
        self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "because", "commands", "renders")},
                         {"outcome": "captured", "match": "visual", "asked": "visual", "why": None, "because": None,
                          "commands": 1, "renders": 2}, product.contract(directory).get("found"))
        # The first render's plan says that its files were kept; the second render is told that plan, which is
        # what keeps it, and has the same pictures under the name its directory had; the plan is sealed as it is.
        (first, _, one), (second, _, two) = sent
        records = [answer["renders"][number]["commands"]["film"]["visual"][FILM] for number, answer in (("1", one), ("2", two))]
        plan = records[0]["plan"]
        self.assertIs(plan.get("kept"), True)
        self.assertRegex(plan["pictures"][0], r"^out/\.tmp_\d+/frame-0\.png$")
        self.assertEqual((first[0]["visual"], second[0]["visual"]), (True, {"film": {FILM: plan}}))
        self.assertEqual([(record["repeatable"], record["plan"], record["inputs"], record["pack"]["sha256"]) for record in records],
                         [(True, plan, records[0]["inputs"], records[0]["pack"]["sha256"])] * 2)
        recorded = json.loads((directory / "product" / "reference" / "film" / product.VISUAL).read_text())[FILM]
        self.assertEqual(recorded["plan"], plan)
        done = invoke(config, "seal_contract")
        self.assertEqual((done["outcome"], done["match"]), ("done", "visual"))
        # A candidate within the bounds is held to the sealed plan (whose word keeps its render) and is within bounds.
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        watching, sent = job_tests.sending()
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual(sent[0][0][0]["against"]["film"][FILM]["visual"]["plan"], plan)
        told, = found["commands"]
        self.assertEqual((found["outcome"], found["match"], told["status"], told["bytes_equal"]),
                         ("within_bounds", "visual", "within_bounds", False), found)
        # One that writes no picture into its tree is different, by the pictures it did not write.
        invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *OUTSIDE)})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["missing"]),
                         ("different", "different", False, plan["pictures"][:runs.NAMED]), found)


if __name__ == "__main__":
    unittest.main()
