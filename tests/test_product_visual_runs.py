# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a batch of renders does for a job in visual mode (product_runs._pictures, _visual).

The pictures project (product_pictures: the sample film, its frames written as picture files that
a command of their own then encodes) is rendered in batches, as a job's freeze and its comparisons
ask for them. A render of the original that is asked for its pictures says the plan of the encoder
step, keeps the pictures packed, says the digests of what else the step read and how far its
pictures lie from an earlier render's, and runs the step again; one that cannot be held so says
why. A candidate's render is measured against the kept pictures and its film is held to the
re-encode of its own pictures: within the bounds, outside them, a picture left out, a lower
quality, a changed input, other pictures than the reference's, a kept pack that is not the recorded
bytes. The tests that render skip themselves where the project cannot be rendered or traced.
"""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import product_pictures as pictures
import product_sample as sample
import test_product_runs as render_tests
from nanolize import (check_executor, check_sandbox, confinement, performance_commands as commands, product_encode,
                      product_runs as runs, product_trace, product_video, product_visual)

MISSING = pictures.missing()
FILM, SOUND = pictures.FILM, pictures.SOUND
PLACE = '-start_number "$2" "out/frames/frame-%d.png"'  # where the pictures project's render.sh writes a scene's pictures


def stream(record, name=FILM):
    """The first video stream of a render's fingerprint of the output ``name``."""
    return next(found for found in record["outputs"][name]["streams"] if found["type"] == "video")


@unittest.skipIf(MISSING, MISSING)
class Pictures(render_tests.Rendering):
    """The pictures project, committed, and its first render: traced, asked for its pictures, kept."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        pictures.project(cls.root)
        cls.head = pictures.head(cls.root)
        render_tests.unconfined_where_no_sandbox(cls)
        cls.kept = cls.top / "kept"
        cls.reference = cls.batch(name="1", trace=True, keep=str(cls.kept / "1"), visual=True)
        cls.first = cls.reference["commands"]["film"]
        if cls.first.get("trace") != "strace":
            raise unittest.SkipTest("no trace where these tests run: " + str(product_trace.usable()[1]))
        cls.pack = cls.kept / "1" / "film" / product_visual.kept_name(FILM)

    @classmethod
    def batch(cls, commit=None, name="only", root=None, block=None, **more):
        """One render of the film in a batch of its own (product_runs.product): the render's answer."""
        answer = runs.product(root or cls.root, block or pictures.block(),
                              [{"name": name, "commit": commit or cls.head, "commands": ["film"], **more}], budget=600)
        assert answer["reason"] is None, answer
        return answer["renders"][name]

    def film(self, commit=None, **more):
        """The record of the film's command of one render in a batch of its own."""
        return self.batch(commit, **more)["commands"]["film"]

    @property
    def plans(self):
        """What a later render of the original is given: the plan the first render answered."""
        return {"film": {FILM: self.first["visual"][FILM]["plan"]}}

    def probing(self, *paths):
        """The first render's plan with a step in the encoder's place that says which of ``paths`` it finds
        something in and whether it stands in its tree, and fails: what an encoder step can read."""
        line = ("for path in %s; do test -n \"$(ls -A $path 2>/dev/null)\" && echo reached $path; done; "
                "test -e render.sh && echo tree; exit 3" % " ".join(map(str, paths)))
        plan = self.first["visual"][FILM]["plan"]
        return {**plan, "runs": [{**plan["runs"][0], "argv": ["sh", "-c", line], "program": "/bin/sh"}]}


class FreezeTests(Pictures):
    """A render of the original that is asked for its pictures."""

    def test_the_traced_first_render_says_the_encoder_step_keeps_its_pictures_packed_and_runs_it_again(self):
        record = self.first
        self.assertEqual((record["status"], list(record["visual"])), ("rendered", [FILM]))
        visual = record["visual"][FILM]
        self.assertEqual(sorted(visual), ["inputs", "modes", "own", "pack", "plan", "repeatable"])
        # The plan is the graph's: the step that wrote the film, the pictures it read in the encoder's order
        # (frame-2 before frame-10), and what else of the tree it read.
        plan = visual["plan"]
        self.assertEqual((plan["pictures"], plan["inputs"]), (pictures.PICTURES, [SOUND]))
        self.assertEqual(plan, product_encode.plan(record["graph"], FILM, lambda path: "image" if path.endswith(".png") else None))
        self.assertIn(FILM, next(step for step in record["graph"]["steps"] if step["id"] == plan["step"])["writes"])
        # The pictures are packed into ONE file in the render's keep directory, beside the film and the score.
        pack = visual["pack"]
        self.assertEqual((pack["pictures"], pack["picture"]), (pictures.FRAMES, "%dx%d" % (sample.WIDTH, sample.WIDTH // 2)))
        self.assertEqual((pack["sha256"], pack["bytes"]), (commands._digest(str(self.pack)), self.pack.stat().st_size))
        self.assertEqual(sorted(str(path.relative_to(self.kept / "1" / "film")) for path in (self.kept / "1").rglob("*") if path.is_file()),
                         sorted([product_visual.kept_name(FILM), product_encode.kept(FILM) + "/0", FILM, SOUND]))
        # What else the step read is kept by its digest: here the score, which the render keeps too ...
        self.assertEqual(visual["inputs"], {SOUND: commands._digest(str(self.kept / "1" / "film" / SOUND))})
        # ... and as a copy beside the pack, which is what the step is run with from here on, with the copy's mode.
        copy = self.kept / "1" / "film" / product_encode.kept(FILM) / "0"
        self.assertEqual(commands._digest(str(copy)), visual["inputs"][SOUND])
        self.assertEqual(visual["modes"], {SOUND: copy.stat().st_mode & 0o7777})
        # The step, run again on the same pictures, wrote the same film; no earlier render to lie apart from.
        self.assertEqual((visual["repeatable"], visual["own"]), (True, []))
        # The render itself is what it is without the question: its film as it was kept, before the step ran again.
        self.assertEqual(record["files"][FILM]["sha256"], commands._digest(str(self.kept / "1" / "film" / FILM)))
        self.assertEqual((stream(record)["units"], "tree" in self.reference), (pictures.FRAMES, True))

    def test_the_original_s_step_is_run_again_with_the_kept_copies_of_what_it_read(self):
        kept = self.top / "kept-with-copies"
        real, given = product_encode.again, []

        def again(tree, *arguments, inputs=None, **more):
            given.append(inputs)
            return real(tree, *arguments, inputs=inputs, **more)

        with patch.object(product_encode, "again", side_effect=again):
            visual = self.film(keep=str(kept), visual=self.plans)["visual"][FILM]
        # Every run of the proof is given the copies this render kept, each the bytes that were recorded: what is
        # proven to write the render's film is what a comparison's step is given.
        copies = product_encode.copies(kept / "film" / product_encode.kept(FILM), visual["plan"])
        self.assertEqual((visual["repeatable"], given), (True, [copies] * runs.ENCODES))
        self.assertEqual({name: commands._digest(copy) for name, copy in copies.items()}, visual["inputs"])
        # Something that stands where the copies are kept is not the verifier's: nothing is packed, kept or run.
        blocked = self.top / "kept-blocked"
        (blocked / "film" / product_encode.kept(FILM)).parent.mkdir(parents=True)
        (blocked / "film" / product_encode.kept(FILM)).write_text("in the way")
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")), \
                patch.object(product_visual, "pack", side_effect=AssertionError("packed")):
            record = self.film(keep=str(blocked), visual=self.plans)
        self.assertEqual(record["visual"], {FILM: {"error": "a file stands where the other files of this output's encoder step are kept"}})
        self.assertEqual((blocked / "film" / product_encode.kept(FILM)).read_text(), "in the way")
        # A file the step read that cannot be kept as it was recorded: it could not be found out here, the step is
        # not run, and neither the pack nor a copy stays.
        unkept = self.top / "kept-unkept"
        with patch.object(product_encode, "digests", return_value={SOUND: "0" * 64}), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.film(keep=str(unkept), visual=self.plans)
        self.assertEqual((record["status"], list(record["visual"][FILM])), ("rendered", ["error"]))
        self.assertIn("not the bytes that were recorded", record["visual"][FILM]["error"])
        self.assertFalse(list(unkept.rglob("*.nut")))
        self.assertFalse((unkept / "film" / product_encode.kept(FILM)).exists())

    def test_a_later_render_is_given_the_plans_and_says_how_far_its_pictures_lie_from_the_earlier_packs(self):
        second = self.film(keep=str(self.kept / "2"), visual=self.plans, visual_packs={"film": {FILM: [str(self.pack)]}})
        visual = second["visual"][FILM]
        self.assertEqual((second["graph"], visual["plan"]), (None, self.plans["film"][FILM]))  # untraced: the first's plan
        self.assertEqual(visual["pack"], self.first["visual"][FILM]["pack"])  # the same pictures, the same bytes
        self.assertEqual((visual["inputs"], visual["repeatable"]), (self.first["visual"][FILM]["inputs"], True))
        self.assertEqual(visual["own"], [])  # packs of the same bytes: nothing lies apart, and nothing is measured
        self.assertTrue((self.kept / "2" / "film" / product_visual.kept_name(FILM)).is_file())
        # An original whose pictures are others in another render (here: the tree of another scene, rendered
        # as an original): one entry for each earlier pack that is not these bytes, the largest reading of each
        # figure between the two.
        far = self.commit("an-original-of-other-pictures", pictures.files("far"))
        other = self.film(far, keep=str(self.kept / "other"), visual=self.plans,
                          visual_packs={"film": {FILM: [str(self.pack), str(self.kept / "2" / "film" / product_visual.kept_name(FILM))]}})
        found = other["visual"][FILM]
        self.assertEqual((found["repeatable"], len(found["own"])), (True, 2))
        self.assertEqual(found["own"][0], found["own"][1])  # the two earlier packs are the same pictures
        self.assertEqual(sorted(found["own"][0]), sorted(product_visual.FIGURES))
        apart = self.kept / "other" / "film" / product_visual.kept_name(FILM)
        self.assertEqual(found["own"][0], product_visual.own([product_visual.measure(str(self.pack), str(apart))]))
        self.assertGreater(found["own"][0]["mean_pixel"], 0)
        # A kept pack that is no file any more, or a link to one: the original's own differences are not known.
        link = self.top / "a-link-to-the-pack.nut"
        link.symlink_to(self.pack)
        for gone in (self.top / "no-such-pack.nut", link):
            with self.subTest(gone=gone.name):
                kept = self.top / ("kept-" + gone.stem)
                again = self.film(far, keep=str(kept), visual=self.plans, visual_packs={"film": {FILM: [str(gone)]}})
                self.assertEqual((again["status"], list(again["visual"][FILM])), ("rendered", ["error"]))
                self.assertIn("no file", again["visual"][FILM]["error"])
                self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())  # ... and no pack stays

    def test_a_film_that_is_not_encoded_from_pictures_and_a_render_without_a_trace_say_why(self):
        # The sample film: its last step joins clips, and no frame is ever a picture file.
        root = self.top / "the-sample"
        head = sample.project(root)
        kept = self.top / "kept-sample"
        record = self.batch(head, root=root, block=render_tests.block(), trace=True, keep=str(kept), visual=True)["commands"]["film"]
        self.assertEqual((record["status"], record["trace"], record["visual"]),
                         ("rendered", "strace", {render_tests.FILM: {"why": "no_pictures"}}))
        self.assertFalse(list(kept.rglob("*.nut")))
        # A first render that was not traced has no graph to read a plan from; a later one that is given no plan
        # of this output neither. A plan that says why stays that why.
        for asked, why in ((True, "no_trace"), ({"film": {}}, "no_trace"), ({"another": {FILM: self.plans["film"][FILM]}}, "no_trace"),
                           ({"film": {FILM: {"why": "no_encoder_command"}}}, "no_encoder_command")):
            with self.subTest(asked=asked), patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
                record = self.film(visual=asked, keep=str(self.top / "kept-why"))
                self.assertEqual((record["status"], record["visual"]), ("rendered", {FILM: {"why": why}}))
        self.assertFalse((self.top / "kept-why" / "film" / product_visual.kept_name(FILM)).exists())

    def test_pictures_and_inputs_that_are_no_files_of_the_tree_say_why_and_keep_no_pack(self):
        plan = self.plans["film"][FILM]
        kept = self.top / "kept-unreadable"
        # A link among the pictures (the render leaves one), a picture that is not there, a path out of the tree.
        linked = self.commit("leaves-a-link", {"render.sh": (self.root / "render.sh").read_text()
                                               + "ln -s frame-0.png out/frames/frame-48.png\nln -s frames out/linked\n"})
        for more, why in ((["out/frames/frame-48.png"], "pictures_unreadable"), (["out/linked/frame-1.png"], "pictures_unreadable"),
                          (["out/frames/frame-99.png"], "pictures_unreadable"), (["../frame-0.png"], "pictures_unreadable")):
            with self.subTest(more=more), patch.object(product_encode, "again", side_effect=AssertionError("encoded")), \
                    patch.object(product_visual, "pack", side_effect=AssertionError("packed")):
                record = self.film(linked, keep=str(kept), visual={"film": {FILM: {**plan, "pictures": [*plan["pictures"], *more]}}})
                self.assertEqual((record["status"], record["visual"]), ("rendered", {FILM: {"why": why}}))
        # Another file the step read that is no regular file of the tree any more: the step cannot be held.
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")), \
                patch.object(product_visual, "pack", side_effect=AssertionError("packed")):
            record = self.film(keep=str(kept), visual={"film": {FILM: {**plan, "inputs": [SOUND, "out/list.txt"]}}})
        self.assertEqual(record["visual"], {FILM: {"why": "no_encoder_command"}})
        # Pictures that cannot be packed (of several sizes, no still pictures): the decoder's sentence is kept.
        with patch.object(product_visual, "pack", side_effect=product_visual.Unreadable("frame-3.png is of another size")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.film(keep=str(kept), visual=self.plans)
        self.assertEqual(record["visual"], {FILM: {"why": "pictures_unreadable", "said": "Unreadable: frame-3.png is of another size"}})
        self.assertFalse(list(kept.rglob("*.nut")))
        # A packing that did not do its work (no room for its file, a signal) says nothing of the pictures: it
        # could not be found out here, which is no reason of the original's.
        ended = product_video.MediaError("The pictures from frame-0.png on were not packed, which says nothing of them: "
                                         "ended with status -25 and no message")
        with patch.object(product_visual, "pack", side_effect=ended), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.film(keep=str(kept), visual=self.plans)
        self.assertEqual((record["status"], record["visual"]), ("rendered", {FILM: {"error": "MediaError: " + str(ended)}}))
        self.assertFalse(list(kept.rglob("*.nut")))
        # The rule itself: a regular file of the tree behind no link, and nothing else.
        tree = self.top / "a-tree"
        (tree / "out").mkdir(parents=True)
        (tree / "out" / "a.png").write_bytes(b"png")
        (tree / "out" / "link.png").symlink_to("a.png")
        (tree / "away").symlink_to("out")
        self.assertEqual([runs._stands(tree, name) for name in ("out/a.png", "out/link.png", "away/a.png", "out", "out/b.png",
                                                               "../a-tree/out/a.png", str(tree / "out" / "a.png"), "")],
                         [tree / "out" / "a.png", None, None, None, None, None, None, None])

    def test_an_encoder_whose_film_is_not_the_re_encode_of_its_pictures_is_not_repeatable_and_its_pack_does_not_stay(self):
        # An original that encodes with another quality than the step it is held by: the step, run again on its
        # pictures, writes another film than its render did.
        kept = self.top / "kept-unrepeatable"
        lower = self.commit("an-original-of-another-quality", pictures.files("lower_quality"))
        record = self.film(lower, keep=str(kept), visual=self.plans)
        visual = record["visual"][FILM]
        self.assertEqual((record["status"], sorted(visual), visual["why"]), ("rendered", ["encoder", "why"], "encoder_not_repeatable"))
        encoder = visual["encoder"]
        self.assertEqual((encoder["status"], "fingerprint" in encoder, encoder["digest"] == record["outputs"][FILM]["digest"]),
                         ("encoded", False, False))
        # ... the same pictures, so the film the step wrote is the first render's; and how it differs is said.
        self.assertEqual(encoder["digest"], self.first["outputs"][FILM]["digest"])
        picture = next(found for found in encoder["compared"]["streams"] if found["type"] == "video")
        self.assertEqual((encoder["compared"]["equal"], encoder["compared"]["structure"], picture["units"]),
                         (False, [], [pictures.FRAMES, pictures.FRAMES]))
        self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
        self.assertFalse((kept / "film" / product_encode.kept(FILM)).exists())  # ... nor the copies of what the step read
        self.assertTrue((kept / "film" / FILM).is_file())  # what the render keeps of itself stays
        # A step that fails: not repeatable, with what it said, for the owner.
        failed = {"status": "failed", "seconds": 0.5, "exit_code": 1, "output_tail": {"stdout": "", "stderr": "no such encoder\n"}}
        with patch.object(product_encode, "again", return_value=failed):
            record = self.film(keep=str(kept), visual=self.plans)
        self.assertEqual(record["visual"], {FILM: {"why": "encoder_not_repeatable", "encoder": failed}})
        # A step whose end says nothing of the tree (the batch's time, the sandbox program, a film that was not
        # read in its time): nothing is said of the encoder.
        for said in ({"status": "timed_out", "seconds": 0.0, "reason": "budget_exhausted"},
                     {"status": "failed", "seconds": 0.1, "reason": "verifier_failed"},
                     {"status": "output_missing", "seconds": 0.1, "why": "not_read_in_time"}):
            with self.subTest(said=said), patch.object(product_encode, "again", return_value=said):
                record = self.film(keep=str(kept), visual=self.plans)
            self.assertEqual((record["status"], list(record["visual"][FILM])), ("rendered", ["error"]))
            self.assertIn(said.get("reason") or said["why"], record["visual"][FILM]["error"])
        self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())

    def test_an_encoder_that_writes_the_render_s_film_at_one_run_and_another_at_the_next_is_not_repeatable(self):
        # One trial would call such an encoder repeatable with a fair chance, and honest candidates would then be
        # refused at random: a render of the original runs its step again ENCODES times, each in a stage of its own
        # at which nothing stands, and every one has to write the render's film.
        real, stages = product_encode.again, []

        def again(tree, *arguments, stage, **more):
            stages.append((Path(stage) == Path(tree).parent / runs.ENCODER, Path(stage).is_symlink() or Path(stage).exists()))
            said = real(tree, *arguments, stage=stage, **more)
            if len(stages) == another:  # this run writes another film of the same pictures
                said = {**said, "fingerprint": {**said["fingerprint"], "digest": "0" * 64}}
            return said

        for another, runs_started in ((2, 2), (1, 1), (None, runs.ENCODES)):
            kept = self.top / ("kept-another-at-%s" % another)
            stages.clear()
            with self.subTest(another=another), patch.object(product_encode, "again", side_effect=again):
                visual = self.film(keep=str(kept), visual=self.plans)["visual"][FILM]
                # Each beside the export, where nothing stood; the first that writes another film ends it.
                self.assertEqual(stages, [(True, False)] * runs_started)
                if another is None:
                    self.assertIs(visual["repeatable"], True)
                    self.assertTrue((kept / "film" / product_visual.kept_name(FILM)).is_file())
                else:
                    self.assertEqual((sorted(visual), visual["why"], visual["encoder"]["digest"]),
                                     (["encoder", "why"], "encoder_not_repeatable", "0" * 64))
                    self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
                    self.assertFalse((kept / "film" / product_encode.kept(FILM)).exists())
        self.assertEqual(runs.ENCODES, 2)

    def test_a_render_that_keeps_nothing_says_its_pack_and_leaves_none(self):
        scratch = self.top / "scratch-keeps-nothing"
        scratch.mkdir()
        seen = []
        real = product_encode.again

        def again(tree, *arguments, **more):
            seen.append(sorted(str(path.relative_to(Path(tree).parent)) for path in (Path(tree).parent / runs.PICTURES).rglob("*")
                               if path.is_file()))
            return real(tree, *arguments, **more)

        with patch.object(confinement, "scratch", return_value=scratch), patch.object(product_encode, "again", side_effect=again):
            record = self.film(visual=self.plans)
        visual = record["visual"][FILM]
        # The pack was made beside the export, for its facts and its digest: the same pictures as the kept one.
        self.assertEqual((visual["pack"], visual["repeatable"], visual["own"]), (self.first["visual"][FILM]["pack"], True, []))
        # ... with the copies of what the step read, at each run of the step
        self.assertEqual(seen, [[runs.PICTURES + "/" + product_encode.kept(FILM) + "/0",
                                 runs.PICTURES + "/" + product_visual.kept_name(FILM)]] * runs.ENCODES)
        self.assertEqual(list(scratch.iterdir()), [])  # ... and went with the export

    def test_nothing_of_it_fails_a_render_and_nothing_is_done_for_a_command_that_did_not_render(self):
        kept = self.top / "kept-errors"
        for name in ("pack", "measure", "own"):
            with self.subTest(raises=name), patch.object(product_visual, name, side_effect=RuntimeError("the decoder\n fell over")):
                record = self.film(self.commit("errors-" + name, pictures.files("far")), keep=str(kept), visual=self.plans,
                                   visual_packs={"film": {FILM: [str(self.pack)]}})
            self.assertEqual((record["status"], record["visual"]), ("rendered", {FILM: {"error": "RuntimeError: the decoder fell over"}}))
            self.assertTrue(record["outputs"][FILM]["digest"])
            self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
        with patch.object(product_encode, "again", side_effect=OSError("no such program")):
            record = self.film(keep=str(kept), visual=self.plans)
        self.assertEqual((record["status"], record["visual"]), ("rendered", {FILM: {"error": "OSError: no such program"}}))
        self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
        # A file that stands where the pack is to be kept is not replaced: nothing is said, and it stays.
        taken = kept / "film" / product_visual.kept_name(FILM)
        taken.parent.mkdir(parents=True, exist_ok=True)
        taken.write_bytes(b"an output of that name")
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.film(keep=str(kept), visual=self.plans)
        self.assertIn("a file stands", record["visual"][FILM]["error"])
        self.assertEqual(taken.read_bytes(), b"an output of that name")
        # A command that did not render has no pictures to say anything of.
        with patch.object(product_visual, "pack", side_effect=AssertionError("packed")):
            failed = self.film(block=pictures.block(argv=["sh", "-c", "exit 3"]), visual=self.plans)
        self.assertEqual((failed["status"], "visual" in failed), ("failed", False))

    def test_nothing_is_measured_or_run_once_the_batchs_time_has_ended(self):
        tree = self.export()
        found = {"commands": {"film": {"status": "rendered", "graph": None, "outputs": {FILM: {"digest": "f" * 64}}}}}
        with patch.object(product_visual, "pack", side_effect=AssertionError("packed")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            runs._pictures(tree, pictures.block(), "film", found, {"visual": self.plans}, tree.parent, product_video.tools(), None,
                           time.monotonic() - 1, [])
        self.assertEqual(list(found["commands"]["film"]["visual"][FILM]), ["error"])
        self.assertRegex(found["commands"]["film"]["visual"][FILM]["error"], "TimeoutError: .*time ended")
        # The time ends between the measuring and the step: the step is not started, and the pack does not stay.
        tree = self.export()
        pictures.render(tree)
        found = {"commands": {"film": {"status": "rendered", "graph": None, "outputs": {FILM: {"digest": "f" * 64}}}}}
        real, packed, kept = product_visual.pack, [], self.top / "kept-late"

        def pack(paths, target, *arguments, **more):
            packed.append(Path(target))
            return real(paths, target, *arguments, **more)

        def left(deadline):
            if packed:
                raise TimeoutError("the batch's time ended before this was measured")
            return 60.0

        with patch.object(product_visual, "pack", side_effect=pack), patch.object(runs, "_left", side_effect=left), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            runs._pictures(tree, pictures.block(), "film", found, {"visual": self.plans, "keep": str(kept)}, tree.parent,
                           product_video.tools(), None, time.monotonic() + 600, [])
        self.assertEqual((packed, list(found["commands"]["film"]["visual"][FILM])),
                         ([kept / "film" / product_visual.kept_name(FILM)], ["error"]))
        self.assertFalse(packed[0].exists())
        # Pictures that the batch's end kept from being packed are not pictures that cannot be packed.
        found = {"commands": {"film": {"status": "rendered", "graph": None, "outputs": {FILM: {"digest": "f" * 64}}}}}
        deadline = time.monotonic() + 3

        def late(paths, target, tools=None, timeout=None):
            time.sleep(max(0.0, deadline - time.monotonic()) + 0.05)
            raise product_visual.Unreadable("frame-0.png was not packed within %d seconds" % timeout)

        with patch.object(product_visual, "pack", side_effect=late), patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            runs._pictures(tree, pictures.block(), "film", found, {"visual": self.plans}, tree.parent, product_video.tools(), None,
                           deadline, [])
        self.assertEqual(list(found["commands"]["film"]["visual"][FILM]), ["error"])

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_the_encoder_step_that_is_run_again_reads_nothing_the_render_kept_or_was_kept_from(self):
        kept, named, earlier = self.top / "kept-hidden", self.top / "a-jobs-own-state", self.top / "earlier-packs"
        for directory in (named, earlier):
            directory.mkdir()
            (directory / "held").write_bytes(self.pack.read_bytes())
        scratch = self.top / "scratch-hidden"
        scratch.mkdir()
        real, started = check_sandbox.confine, []

        def confine(root, check, env, writable=(), borrowed=None):
            made = real(root, check, env, writable, borrowed)
            started.append((check["name"], made[0], Path(root).parent))
            return made

        plan = self.probing(kept, named, earlier, self.root)
        with patch.object(check_sandbox, "confine", side_effect=confine), patch.object(confinement, "scratch", return_value=scratch):
            answer = runs.product(self.root, pictures.block(), [{
                "name": "only", "commit": self.head, "commands": ["film"], "keep": str(kept), "visual": {"film": {FILM: plan}},
                "visual_packs": {"film": {FILM: [str(earlier / "held")]}}}], budget=600, hide=[str(named)])
        record = answer["renders"]["only"]["commands"]["film"]
        # The step ran in its stage, not in the tree (no render.sh where it stands), found nothing in what the
        # render kept (its own pack is there by then), in what the batch was told to hide, in the earlier packs or
        # in the repository, and failed.
        visual = record["visual"][FILM]
        self.assertEqual((visual["why"], visual["encoder"]["status"], visual["encoder"]["output_tail"]["stdout"]),
                         ("encoder_not_repeatable", "failed", ""))
        # (These files lie in the temporary directory, which a sandbox replaces whole: so what is asked is what
        # the step's sandbox was told to cover, wherever it lies.)
        command, export = next((command, export) for name, command, export in started if name == "product-encoder-film")
        covered = {command[index + 1] for index, word in enumerate(command) if word == "--tmpfs"}
        self.assertTrue({str(kept), str(named), str(earlier), str(self.root), str(export / "scratch")} <= covered,
                        sorted(covered))


class CompareTests(Pictures):
    """A candidate's render that is held to the reference's pictures."""

    def against(self, **more):
        """What a comparison holds the film against (product_runs._judged's, with the pictures): the first
        render's film and pack as the freeze kept them; ``more`` over what it says of the pictures."""
        record, visual = self.first, self.first["visual"][FILM]
        return {"film": {FILM: {
            "digests": [record["outputs"][FILM]["digest"]], "media": [str(self.kept / "1" / "film" / FILM)],
            "sha256": [record["files"][FILM]["sha256"]], "envelope": None,
            "visual": {"plan": visual["plan"], "inputs": visual["inputs"], "packs": [str(self.pack)],
                       "copies": product_encode.copies(self.kept / "1" / "film" / product_encode.kept(FILM), visual["plan"]),
                       "modes": visual["modes"],
                       "sha256": [visual["pack"]["sha256"]], **{key: visual["pack"][key] for key in runs.FACTS},
                       "limits": product_visual.limits(), "evidence": None, **more}}}}

    def candidate(self, name, files=None):
        """The commit of a candidate: the variant ``name`` of the pictures project, or ``files`` over the original."""
        return self.commit("candidate-" + name, files if files is not None else pictures.files(name))

    def compared(self, commit, **more):
        """The record of a candidate's render of ``commit``, held against the reference (``against``'s ``more``)."""
        return self.film(commit, original=self.reference["tree"], against=self.against(**more))

    def test_a_candidate_whose_pictures_are_within_the_bounds_and_whose_film_is_their_re_encode_is_within(self):
        scratch = self.top / "scratch-within"
        scratch.mkdir()
        gone = []
        real = product_encode.again

        def again(tree, *arguments, **more):
            gone.append(not (Path(tree).parent / runs.PICTURES).exists())
            return real(tree, *arguments, **more)

        evidence = self.top / "evidence-within"
        with patch.object(confinement, "scratch", return_value=scratch), patch.object(product_encode, "again", side_effect=again):
            record = self.compared(self.candidate("changed"), evidence=str(evidence))
        self.assertEqual((record["status"], list(record["judged"])), ("rendered", [FILM]))
        self.assertNotEqual(record["outputs"][FILM]["digest"], self.first["outputs"][FILM]["digest"])  # another film
        verdict = record["judged"][FILM]["visual"]
        self.assertIs(verdict["within"], True)
        # Every figure is there with its reading, its bound and the share of the bound it used.
        self.assertEqual((sorted(verdict["figures"]), verdict["pictures"], verdict["bounds"]),
                         (sorted(product_visual.FIGURES), pictures.FRAMES, product_visual.VERSION))
        for name, figure in verdict["figures"].items():
            self.assertLessEqual(figure["reading"], figure["bound"], name)
            self.assertEqual(figure["bound"], product_visual.BOUNDS[product_visual.VERSION][name])
        self.assertGreater(verdict["figures"]["mean_pixel"]["reading"], 0)  # some pixels of scene A differ by a level
        self.assertTrue(0 < verdict["share"] <= 1)
        # The film is the re-encode of the candidate's own pictures by the original's step; nothing is missing;
        # one render of the original to be nearest to; the films' similarity is recorded.
        self.assertEqual((verdict["film"], verdict["missing"], verdict["nearest"]), ({"held": True, "why": None}, [], 1))
        self.assertTrue(0.5 < verdict["similarity"]["ssim"] <= 1, verdict["similarity"])
        self.assertNotIn("facts", verdict)
        self.assertIn("magnitude", record["judged"][FILM])  # what a comparison measured of the films before stays
        # Its worst frames are written for the report though it is within: whenever the pictures were measured.
        frames = verdict["figures"][verdict["worst"]]["frames"][:runs.EVIDENCE]
        self.assertEqual((bool(frames), [entry["frame"] for entry in verdict["evidence"]]), (True, frames))
        self.assertEqual(sorted(path.name for path in evidence.iterdir()), sorted(name for entry in verdict["evidence"] for name in entry["files"]))
        self.assertEqual(gone, [True])  # the candidate's pack went before the step ran ...
        self.assertEqual(list(scratch.iterdir()), [])  # ... and nothing of the batch's own stays
        # Where no directory is named for them, none are written, and nothing is tried.
        with patch.object(product_visual, "evidence", side_effect=AssertionError("written")):
            unasked = self.compared(self.candidate("changed-no-evidence", pictures.files("changed")))["judged"][FILM]["visual"]
        self.assertEqual((unasked["within"], unasked["evidence"], "evidence_error" in unasked), (True, [], False))

    def test_a_candidate_outside_a_bound_is_not_within_and_its_worst_frames_are_written_for_the_report(self):
        output = self.top / "evidence" / "film" / "the-film"
        evidence, other = output / "this-code", output / "other-code"
        for folder in (evidence, other):
            folder.mkdir(parents=True)
            (folder / "frame-99-original.png").write_bytes(b"of an earlier comparison")
            (folder / "a-link").symlink_to(self.pack)
        (output / "frame-98-original.png").write_bytes(b"of a comparison that had no folder of its own")
        record = self.compared(self.candidate("far"), evidence=str(output), evidence_at="this-code")
        verdict = record["judged"][FILM]["visual"]
        self.assertIs(verdict["within"], False)
        outside = [name for name, figure in verdict["figures"].items() if figure["reading"] > figure["bound"]]
        self.assertTrue(outside and all(verdict["figures"][name]["outside"] for name in outside), verdict["figures"])
        self.assertIn(verdict["worst"], outside)
        self.assertGreater(verdict["share"], 1)
        # The film is still the re-encode of the candidate's pictures: it is the pictures that lie too far.
        self.assertEqual((verdict["film"], verdict["missing"]), ({"held": True, "why": None}, []))
        # The three worst frames of the figure that used the most of its bound, each as three pictures, in the
        # folder the batch was told for this comparison, which the verdict names; what an earlier comparison of
        # the same name left there is gone, and nothing a link led to was touched.
        self.assertEqual(verdict["evidence_at"], "this-code")
        frames = verdict["figures"][verdict["worst"]]["frames"][:runs.EVIDENCE]
        self.assertEqual((len(frames), [(entry["figure"], entry["frame"]) for entry in verdict["evidence"]]),
                         (runs.EVIDENCE, [(verdict["worst"], frame) for frame in frames]))
        names = [name for entry in verdict["evidence"] for name in entry["files"]]
        self.assertEqual((len(names), sorted(names)), (3 * runs.EVIDENCE, sorted(path.name for path in evidence.iterdir())))
        self.assertTrue(all((evidence / name).read_bytes().startswith(b"\x89PNG") for name in names))
        # Each entry names its three files with the digests of their bytes (a report shows a picture only where
        # it is this one) and the difference's gain.
        for entry in verdict["evidence"]:
            self.assertEqual((sorted(entry), len(entry["files"]), entry["gain"]),
                             (["figure", "files", "frame", "gain", "sha256"], 3, product_visual.GAIN))
            self.assertEqual(entry["sha256"], [commands._digest(str(evidence / name)) for name in entry["files"]])
            self.assertTrue(all(str(entry["frame"]) in name for name in entry["files"]))
        self.assertTrue(self.pack.is_file())
        self.assertNotIn("evidence_error", verdict)
        # What the comparisons of other code keep beside it is not this comparison's to take away: their folders,
        # and what a comparison left in the output's directory itself before each had a folder.
        left = lambda: (sorted(path.name for path in output.iterdir()), sorted(path.name for path in other.iterdir()),
                        (other / "frame-99-original.png").read_bytes(), (output / "frame-98-original.png").read_bytes())
        stays = (["frame-98-original.png", "other-code", "this-code"], ["a-link", "frame-99-original.png"],
                 b"of an earlier comparison", b"of a comparison that had no folder of its own")
        self.assertEqual(left(), stays)
        # Evidence that cannot be written is no part of the verdict: the verdict stands, says so, and names no folder.
        with patch.object(product_visual, "evidence", side_effect=product_video.MediaError("no frame 3")):
            record = self.compared(self.candidate("far-again", pictures.files("far")), evidence=str(output), evidence_at="this-code")
        again = record["judged"][FILM]["visual"]
        self.assertEqual((again["within"], again["evidence"], again["evidence_error"], again["film"]["held"], "evidence_at" in again),
                         (False, [], "MediaError: no frame 3", True, False))
        self.assertEqual(list(evidence.iterdir()), [])  # the earlier comparison's pictures of this name went all the same
        self.assertEqual(left(), stays)

    def test_a_batch_that_is_told_no_folder_writes_into_the_outputs_directory_and_one_told_no_name_writes_nothing(self):
        # A caller from before each comparison had a folder names the output's directory alone: the pictures go
        # there, what an earlier comparison left there goes, and the verdict names no folder.
        output = self.top / "evidence-unnamed"
        (output / "of-another-comparison").mkdir(parents=True)
        (output / "of-another-comparison" / "frame-0-original.png").write_bytes(b"of another comparison")
        (output / "frame-99-original.png").write_bytes(b"of an earlier comparison")
        commit = self.candidate("far-unnamed", pictures.files("far"))
        verdict = self.compared(commit, evidence=str(output))["judged"][FILM]["visual"]
        names = sorted(name for entry in verdict["evidence"] for name in entry["files"])
        self.assertEqual((len(names), "evidence_at" in verdict), (3 * runs.EVIDENCE, False))
        self.assertEqual(sorted(path.name for path in output.iterdir()), sorted([*names, "of-another-comparison"]))
        self.assertEqual(runs._kept_at({"evidence": str(output), "evidence_at": None}), (output, None))
        # What is no folder's name is never made a path: nothing is written and nothing is taken away, wherever
        # the string would lead, and the verdict stands without pictures.
        elsewhere = self.top / "evidence-elsewhere"
        elsewhere.mkdir()
        (elsewhere / "frame-0-original.png").write_bytes(b"not the comparison's")
        before = sorted(path.name for path in output.iterdir())
        with patch.object(product_visual, "evidence", side_effect=AssertionError("written")):
            unnamed = self.compared(commit, evidence=str(output), evidence_at="../evidence-elsewhere")["judged"][FILM]["visual"]
        self.assertEqual((unnamed["within"], unnamed["evidence"], "evidence_at" in unnamed, "evidence_error" in unnamed),
                         (False, [], False, False))
        self.assertEqual((sorted(path.name for path in output.iterdir()), [path.name for path in elsewhere.iterdir()]),
                         (before, ["frame-0-original.png"]))
        for name in ("", ".", "..", "a/b", "/a", "-a", "_a", "a.b", "a b", "a\n", "a" * 65, 7, ["a"], True):
            self.assertEqual(runs._kept_at({"evidence": str(output), "evidence_at": name}), (None, None), name)
        for name in ("a", "0123456789abcdef", "A-b_9", "a" * 64):
            self.assertEqual(runs._kept_at({"evidence": str(output), "evidence_at": name}), (output / name, name))
        self.assertEqual(runs._kept_at({"evidence": None, "evidence_at": "a"}), (None, None))  # no directory: none is kept

    def test_a_candidate_whose_film_is_the_references_is_not_measured_and_the_earlier_evidence_stays(self):
        output = self.top / "evidence-identical"
        evidence, other = output / "this-code", output / "other-code"
        for folder in (evidence, other):
            folder.mkdir(parents=True)
            (folder / "frame-0-original.png").write_bytes(b"of an earlier comparison")
        left = lambda: [[path.name for path in folder.iterdir()] for folder in (evidence, other)]
        # (One picture is opened, to see that the render left them: the test after the missing picture's.)
        with patch.object(product_visual, "measure", side_effect=AssertionError("measured")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.compared(self.head, evidence=str(output), evidence_at="this-code")
            self.assertEqual((record["status"], "judged" in record), ("rendered", False))
            # No verdict was made, so nothing is taken away: neither what a comparison of the same name showed
            # nor another comparison's pictures.
            self.assertEqual(left(), [["frame-0-original.png"]] * 2)
            # A render that failed has no film to hold; an output that is held by no pictures is left as it was.
            failed = self.film(self.candidate("fails", {"render.sh": "#!/bin/sh\nexit 3\n"}), original=self.reference["tree"],
                               against=self.against())
            self.assertEqual((failed["status"], "judged" in failed), ("failed", False))
            plain = self.against()
            del plain["film"][FILM]["visual"]
            record = self.film(self.candidate("changed-unheld", pictures.files("changed")), original=self.reference["tree"], against=plain)
            self.assertEqual(sorted(record["judged"][FILM]), ["magnitude"])
            # ... and whatever a command that did not render left of its film is not held by its pictures either.
            found = {"commands": {"film": {"status": "timed_out", "outputs": {FILM: {"digest": "f" * 64}}, "intermediates": {}}}}
            runs._visual(self.top / "no-tree", pictures.block(), found, self.against(evidence=str(output), evidence_at="this-code"),
                         self.top / "no-export", product_video.tools(), None, time.monotonic() + 600, [])
        self.assertNotIn("judged", found["commands"]["film"])
        self.assertEqual(left(), [["frame-0-original.png"]] * 2)

    def test_a_comparison_whose_measuring_fails_leaves_the_earlier_pictures_of_the_same_name_where_they_are(self):
        output = self.top / "evidence-kept"
        folder = output / "this-code"
        commit = self.candidate("far-kept", pictures.files("far"))
        first = self.compared(commit, evidence=str(output), evidence_at="this-code")["judged"][FILM]["visual"]
        stands = lambda: sorted((path.name, path.stat().st_ino, path.stat().st_mtime_ns) for path in folder.iterdir())
        before = stands()
        self.assertEqual([name for name, _, _ in before], sorted(name for entry in first["evidence"] for name in entry["files"]))
        # The same code again, held to a kept pack that is not the bytes the reference recorded: the verdict is
        # an error, which says nothing of the candidate. The row of the first comparison is then still the one
        # that stands, and its pictures are the very files it named: nothing was taken away or written again.
        with patch.object(product_visual, "evidence", side_effect=AssertionError("written")):
            again = self.compared(commit, evidence=str(output), evidence_at="this-code", sha256=["0" * 64])["judged"][FILM]["visual"]
        self.assertEqual(list(again), ["error"])
        self.assertEqual(stands(), before)
        self.assertEqual([[commands._digest(str(folder / name)) for name in entry["files"]] for entry in first["evidence"]],
                         [entry["sha256"] for entry in first["evidence"]])

    def test_a_picture_the_candidate_left_out_is_missing_and_the_encoder_step_is_not_run_again(self):
        # (The variant ``one_missing`` alone removes a picture after the original's film was encoded: that film is
        # the reference's, and the picture is missed all the same, below. Here the pictures are others too, so the
        # film is another.)
        left_out = {**pictures.files("changed"), **pictures.files("one_missing")}
        commit, started, real = self.candidate("one-missing", left_out), [], runs._encoded

        def encoded(*arguments):
            started.append(arguments[4])
            return real(*arguments)

        with patch.object(product_visual, "pack", side_effect=AssertionError("packed")), \
                patch.object(product_visual, "measure", side_effect=AssertionError("measured")), \
                patch.object(runs, "_encoded", side_effect=encoded):
            record = self.compared(commit)
            # ... and the same verdict where the film is the reference's: nothing is packed for it either.
            self.assertEqual(self.compared(self.candidate("one_missing"))["judged"][FILM]["visual"],
                             {"within": False, "film": None, "missing": [pictures.MISSING_PICTURE], "missed": 1, "nearest": None,
                              "similarity": None, "evidence": []})
        verdict = record["judged"][FILM]["visual"]
        # Nothing was measured (the pictures are paired by their paths), and the candidate is different by that
        # already: the original's encoder step is not started on the pictures that are left, and nothing is said
        # of the film.
        self.assertEqual(verdict, {"within": False, "film": None, "missing": [pictures.MISSING_PICTURE], "missed": 1,
                                   "nearest": None, "similarity": None, "evidence": []})
        self.assertEqual(started, [])
        # So no end of that step can take the place of the verdict that names the picture: not one that says
        # nothing of the tree (the batch's time, the sandbox program), which would make the candidate's own fault
        # the machine's.
        cut = RuntimeError("the encoder step was not run again to its end (budget_exhausted): nothing is said of the film")
        with patch.object(runs, "_encoded", side_effect=cut):
            self.assertEqual(self.compared(commit)["judged"][FILM]["visual"], verdict)
        # No more than NAMED of them are named, in the plan's order, and how many there are is said beside them.
        leaves = "".join('rm -f "out/frames/frame-%d.png"\n' % number for number in range(3, 12))
        record = self.compared(self.candidate("many-missing", {**left_out, "render.sh": left_out["render.sh"] + leaves}))
        verdict = record["judged"][FILM]["visual"]
        self.assertEqual((verdict["missing"], verdict["missed"]), ([pictures.PICTURE % number for number in range(3, 3 + runs.NAMED)], 9))

    def test_a_film_that_is_not_the_re_encode_of_the_candidates_pictures_is_not_held(self):
        # The same pictures, encoded with a lower quality; and a film encoded from other pictures than the ones
        # left where the encoder reads them: every figure of the pictures reads nothing, and the film is not theirs.
        real, seen = product_visual.similarity, []

        def similarity(reference, candidate, *arguments, **more):
            seen.append(commands._digest(candidate))
            return real(reference, candidate, *arguments, **more)

        for variant in ("lower_quality", "other_pictures"):
            with self.subTest(variant=variant), patch.object(product_visual, "similarity", side_effect=similarity):
                record = self.compared(self.candidate(variant))
                verdict = record["judged"][FILM]["visual"]
                self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]),
                                 (False, {"held": False, "why": "re_encode_differs"}, []))
                self.assertEqual({figure["reading"] for figure in verdict["figures"].values()}, {0})
                self.assertEqual(verdict["evidence"], [])  # no frame is worse than another
                # What was measured of the film was the candidate's own: the step writes another in its place LAST.
                self.assertEqual((seen.pop(), seen, verdict["similarity"] is None), (record["files"][FILM]["sha256"], [], False))
        # A step that did not pass: the film is not held, the step's end is said and its output is the owner's.
        tail = {"stdout": "", "stderr": "frame-7.png: no such file\n"}
        with patch.object(product_encode, "again", return_value={"status": "failed", "seconds": 0.2, "exit_code": 1, "output_tail": tail}):
            record = self.compared(self.candidate("changed-fails", pictures.files("changed")))
        verdict = record["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["film"], record["encoder_tail"]),
                         (False, {"held": False, "why": "encoder_failed", "status": "failed"}, {FILM: tail}))
        self.assertTrue(all(figure["reading"] <= figure["bound"] for figure in verdict["figures"].values()))  # the pictures were within
        # A step whose end says nothing of the tree: nothing is said of the candidate.
        for said in ({"status": "timed_out", "seconds": 0.0, "reason": "budget_exhausted"},
                     {"status": "failed", "seconds": 0.1, "reason": "verifier_failed"},
                     {"status": "output_missing", "seconds": 0.1, "why": "not_read_in_time"}):
            with self.subTest(said=said), patch.object(product_encode, "again", return_value=said):
                record = self.compared(self.candidate("changed-" + said["status"], pictures.files("changed")))
            self.assertEqual(list(record["judged"][FILM]["visual"]), ["error"])
            self.assertNotIn("encoder_tail", record)

    def test_the_original_s_step_is_run_with_its_kept_files_whatever_the_candidate_s_tree_holds_at_their_paths(self):
        score = (sample.PROJECT / "tools" / "score.py").read_text()
        self.assertEqual((score.count(pictures.PADDED_SCORE[0]), score.count("330")), (1, 1))
        # A candidate whose score tool writes the same sound into a file of other bytes, and whose scene differs
        # within the bounds.
        padded = self.candidate("padded-score", {"tools/score.py": score.replace(*pictures.PADDED_SCORE), **pictures.files("changed")})
        real, seen = product_encode.again, []

        def again(tree, *arguments, inputs=None, **more):
            seen.append((inputs, commands._digest(str(Path(tree) / SOUND))))
            return real(tree, *arguments, inputs=inputs, **more)

        with patch.object(product_encode, "again", side_effect=again):
            verdict = self.compared(padded)["judged"][FILM]["visual"]
        # The step was given the original's kept sound. The candidate's own sound file is other bytes, which
        # nobody asked: it is measured by its pictures, and its film is the film the original's step writes of them.
        (given, own), = seen
        self.assertEqual(given, self.against()["film"][FILM]["visual"]["copies"])
        self.assertNotIn(own, (None, self.first["visual"][FILM]["inputs"][SOUND]))
        self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]), (True, {"held": True, "why": None}, []))
        self.assertGreater(verdict["figures"]["mean_pixel"]["reading"], 0)
        # A candidate with another sound: its pictures are the original's to the last level, and its film is not
        # what the original's step writes of them with the original's sound. The film refuses it.
        # The candidate's own sound, which the original's step reads and which is not the original's, is named.
        verdict = self.compared(self.candidate("another-sound", {"tools/score.py": score.replace("330", "331")}))["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]),
                         (False, {"held": False, "why": "re_encode_differs", "paths": [SOUND]}, []))
        self.assertEqual({figure["reading"] for figure in verdict["figures"].values()}, {0})

    def test_a_kept_copy_that_is_not_the_recorded_bytes_is_given_to_no_step(self):
        changed = self.candidate("changed-kept-copy", pictures.files("changed"))
        copy = Path(self.against()["film"][FILM]["visual"]["copies"][SOUND])
        other = self.top / "another-sound.wav"
        other.write_bytes(copy.read_bytes() + b"\0")
        link = self.top / "a-link-to-the-kept-sound.wav"
        link.symlink_to(copy)
        mode = self.first["visual"][FILM]["modes"][SOUND]
        for more in ({"copies": {SOUND: str(other)}}, {"copies": {SOUND: str(link)}}, {"copies": {SOUND: str(self.top / "none.wav")}},
                     {"copies": {}}, {"copies": {SOUND: str(copy), "out/list.txt": str(copy)}},
                     # ... and a copy with another mode than the one that was recorded, or with none on record
                     {"modes": {SOUND: mode ^ 0o100}}, {"modes": None}, {"modes": {}}):
            with self.subTest(more=more), patch.object(product_visual, "pack", side_effect=AssertionError("packed")), \
                    patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
                record = self.compared(changed, **more)
                self.assertEqual(list(record["judged"][FILM]["visual"]), ["error"])
                self.assertIn("kept files of the encoder step are not what the reference recorded of them",
                              record["judged"][FILM]["visual"]["error"])
                self.assertEqual(record["status"], "rendered")
        # A copy that goes between that check and the step (the pictures are packed and measured meanwhile): the step
        # is not run without it, and the candidate is not said to have failed its encoder.
        with patch.object(product_encode, "held"):
            record = self.compared(changed, copies={SOUND: str(self.top / "none.wav")})
        self.assertEqual(list(record["judged"][FILM]["visual"]), ["error"])
        self.assertIn("a kept file of the encoder step is not there", record["judged"][FILM]["visual"]["error"])
        self.assertNotIn("encoder_tail", record)

    def test_of_a_reference_that_kept_no_copies_a_changed_file_that_the_encoder_reads_is_named_and_nothing_else_is_run(self):
        # A reference that was frozen before the copies were kept names none (``copies`` None): the step could only
        # be run with the candidate's own files, and is run only where they are the original's bytes.
        score = (sample.PROJECT / "tools" / "score.py").read_text()
        self.assertEqual(score.count("330"), 1)
        changed = self.candidate("another-score", {"tools/score.py": score.replace("330", "331")})
        with patch.object(product_visual, "pack", side_effect=AssertionError("packed")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.compared(changed, copies=None, modes=None)
        self.assertEqual(record["judged"][FILM]["visual"],
                         {"within": False, "film": {"held": False, "why": "input_changed", "paths": [SOUND]}, "missing": [],
                          "nearest": None, "similarity": None, "evidence": []})
        # An input the candidate's tree does not hold, or holds behind a link, is changed too; at most NAMED are named.
        many = {SOUND: self.first["visual"][FILM]["inputs"][SOUND], **{"out/table-%d.txt" % number: "0" * 64 for number in range(9)}}
        with patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.compared(self.candidate("changed-inputs", pictures.files("changed")), inputs=many, copies=None, modes=None)
        # Such a reference's step is run with the candidate's files where they are the original's: within, as before.
        verdict = self.compared(self.candidate("changed-no-copies", pictures.files("changed")), copies=None, modes=None)["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["film"]), (True, {"held": True, "why": None}))
        self.assertEqual(record["judged"][FILM]["visual"]["film"],
                         {"held": False, "why": "input_changed", "paths": ["out/table-%d.txt" % number for number in range(runs.NAMED)]})

    def test_a_film_that_is_the_references_is_asked_only_whether_its_render_left_the_pictures(self):
        script, packed, real = (self.root / "render.sh").read_text(), [], product_visual.pack
        self.assertEqual(script.count(pictures.ENCODE), 1)

        def pack(given, *arguments, **more):
            packed.append([Path(path).name for path in given])
            return real(given, *arguments, **more)

        def after(lines):
            """A candidate whose render does ``lines`` once its film is encoded: the film is the reference's."""
            return {"render.sh": script.replace(pictures.ENCODE, pictures.ENCODE + lines)}

        deeper = ('"$FFMPEG" -nostdin -v error -y -i out/frames/frame-%d.png -pix_fmt rgb48be out/frames/deeper.png\n'
                  'mv out/frames/deeper.png out/frames/frame-%d.png\n')
        mine = self.first["visual"][FILM]["pack"]
        unleft = {"within": False, "film": None, "missing": [], "nearest": None, "similarity": None, "evidence": []}
        with patch.object(product_visual, "pack", side_effect=pack), \
                patch.object(product_visual, "measure", side_effect=AssertionError("measured")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            # A candidate that changed what no picture shows: the film is the reference's, every picture is there,
            # and ONE of them was opened, the first. No verdict, as ever.
            record = self.compared(self.candidate("another-note", {"NOTES.txt": "of no picture\n"}))
            self.assertEqual((record["status"], "judged" in record, packed), ("rendered", False, [[Path(pictures.PICTURES[0]).name]]))
            # A render that leaves the first picture in another pixel format once the film is made: other pictures
            # than the reference's, by that fact.
            record = self.compared(self.candidate("deeper-first", after(deeper % (0, 0))))
            self.assertEqual(record["judged"][FILM]["visual"], {**unleft, "facts": {"pix_fmt": [mine["pix_fmt"], "rgb48be"]}})
            # ... or leaves a first picture that is no picture: the candidate's own difference, and no error.
            verdict = self.compared(self.candidate("empty-first", after(": > out/frames/frame-0.png\n")))["judged"][FILM]["visual"]
            self.assertEqual({key: value for key, value in verdict.items() if key != "unreadable"},
                             {**unleft, "facts": {"readable": [True, False]}})
            self.assertTrue(verdict["unreadable"])
            # What this does not see, for it opens one picture whatever the film's length: a LATER picture of
            # another format. (It is seen as soon as a change makes another film: the pictures are then packed whole.)
            del packed[:]
            record = self.compared(self.candidate("deeper-later", after(deeper % (9, 9))))
            self.assertEqual(("judged" in record, packed), (False, [[Path(pictures.PICTURES[0]).name]]))
            # A render that leaves none of them: the first NAMED are named, all of them are counted, none is opened.
            del packed[:]
            none_left = self.candidate("none-left", after("rm -f out/frames/frame-*.png\n"))
            self.assertEqual(self.compared(none_left)["judged"][FILM]["visual"],
                             {**unleft, "missing": pictures.PICTURES[:runs.NAMED], "missed": pictures.FRAMES})
            # Of a reference that kept no copies of its encoder step's files (one frozen before this was asked) nothing
            # is asked: a job that kept such a candidate then is held as it was when it is resumed.
            record = self.compared(none_left, copies=None, modes=None)
            self.assertEqual((record["status"], "judged" in record, packed), ("rendered", False, []))
        # A packing that did not do its work says nothing of the picture: an error, and no verdict of the candidate.
        with patch.object(product_visual, "pack", side_effect=product_video.MediaError("no room for the pack")):
            verdict = self.compared(self.candidate("a-second-note", {"NOTES.txt": "of no picture either\n"}))["judged"][FILM]["visual"]
        self.assertEqual(list(verdict), ["error"])
        self.assertIn("no room for the pack", verdict["error"])

    def test_pictures_of_another_size_or_pixel_format_than_the_references_are_not_measured(self):
        script = (self.root / "render.sh").read_text()
        self.assertEqual(script.count(PLACE), 1)
        size = "%dx%d" % (sample.WIDTH, sample.WIDTH // 2)
        larger = self.candidate("larger-pictures", {"render.sh": script.replace(PLACE, "-vf scale=128:64 " + PLACE)})
        deeper = self.candidate("deeper-pictures", {**pictures.files("changed"),
                                                    "render.sh": script.replace(PLACE, "-pix_fmt rgb48be " + PLACE)})
        mine = self.first["visual"][FILM]["pack"]
        for commit, facts in ((larger, {"picture": [size, "128x64"]}), (deeper, {"pix_fmt": [mine["pix_fmt"], "rgb48be"]})):
            with self.subTest(facts=facts), patch.object(product_visual, "measure", side_effect=AssertionError("measured")), \
                    patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
                record = self.compared(commit)
                verdict = record["judged"][FILM]["visual"]
                # The candidate's own difference, and no error. It is different by it already: the encoder step is
                # not run again on such pictures, and nothing is said of the film.
                self.assertEqual(verdict, {"within": False, "facts": facts, "film": None, "missing": [],
                                           "nearest": None, "similarity": None, "evidence": []})
        # As many pictures as the reference's pack has: a contract that says another number is not met either.
        with patch.object(product_visual, "measure", side_effect=AssertionError("measured")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            verdict = self.compared(self.candidate("changed-counted", pictures.files("changed")), pictures=47)["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["facts"], verdict["film"]), (False, {"pictures": [47, pictures.FRAMES]}, None))
        # Pictures that cannot be packed at all are the candidate's own difference too.
        with patch.object(product_visual, "pack", side_effect=product_visual.Unreadable("frame-5.png is no still picture")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            verdict = self.compared(self.candidate("changed-unreadable", pictures.files("changed")))["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["facts"], verdict["unreadable"], verdict["film"]),
                         (False, {"readable": [True, False]}, "Unreadable: frame-5.png is no still picture", None))
        # A packing that did not do its work is not: nothing is then said of the candidate, and no step is run.
        ended = product_video.MediaError("The pictures from frame-0.png on were not packed, which says nothing of them: "
                                         "ended with status -25 and no message")
        with patch.object(product_visual, "pack", side_effect=ended), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.compared(self.candidate("changed-unpacked", pictures.files("changed")))
        self.assertEqual((record["status"], record["judged"][FILM]["visual"]), ("rendered", {"error": "MediaError: " + str(ended)}))

    def test_a_kept_pack_that_is_not_the_recorded_bytes_is_measured_against_by_nothing(self):
        changed = self.candidate("changed-kept", pictures.files("changed"))
        other = self.top / "another-pack.nut"
        other.write_bytes(self.pack.read_bytes() + b"\0")
        link = self.top / "a-link-to-the-kept-pack.nut"
        link.symlink_to(self.pack)
        recorded = self.first["visual"][FILM]["pack"]["sha256"]
        for more in ({"sha256": ["0" * 64]}, {"packs": [str(other)]}, {"packs": [str(link)]}, {"packs": [str(self.top / "none.nut")]},
                     {"packs": [str(self.pack), str(other)], "sha256": [recorded, recorded]}, {"packs": [], "sha256": []},
                     {"packs": [str(self.pack), str(self.pack)]}):
            with self.subTest(more=more), patch.object(product_visual, "pack", side_effect=AssertionError("packed")), \
                    patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
                record = self.compared(changed, **more)
                self.assertEqual(list(record["judged"][FILM]["visual"]), ["error"])
                self.assertIn("not the bytes the reference recorded", record["judged"][FILM]["visual"]["error"])
                self.assertEqual(record["status"], "rendered")

    def test_the_candidate_is_measured_against_every_render_of_the_original_and_held_to_the_nearest_for_the_whole_film(self):
        # A second render of an original whose pictures lie far from the first's (the tree of another scene).
        far = self.commit("an-original-far-off", pictures.files("far"))
        kept = self.top / "kept-far"
        self.film(far, keep=str(kept), visual=self.plans)
        apart = kept / "film" / product_visual.kept_name(FILM)
        sums = [commands._digest(str(self.pack)), commands._digest(str(apart))]
        changed = self.candidate("changed-nearest", pictures.files("changed"))
        real, measured = product_visual.measure, []

        def measure(reference, candidate, *arguments, **more):
            measured.append(Path(reference))
            return real(reference, candidate, *arguments, **more)

        with patch.object(product_visual, "measure", side_effect=measure):
            for packs, digests, nearest, asked in (([self.pack, apart], sums, 1, [self.pack, apart]),
                                                   ([apart, self.pack], sums[::-1], 2, [apart, self.pack]),
                                                   ([self.pack, self.pack], sums[:1] * 2, 1, [self.pack])):  # the same bytes: once
                with self.subTest(packs=[path.parent.parent.parent.name for path in packs]):
                    measured.clear()
                    verdict = self.compared(changed, packs=[str(path) for path in packs], sha256=digests)["judged"][FILM]["visual"]
                    self.assertEqual((verdict["nearest"], verdict["within"], measured), (nearest, True, asked))
            # Held to the far render alone, the same candidate is outside: the nearest is what it is held to.
            verdict = self.compared(changed, packs=[str(apart)], sha256=sums[1:])["judged"][FILM]["visual"]
            self.assertEqual((verdict["nearest"], verdict["within"]), (1, False))
        # ... the nearest by the sum of the frames' mean_block, and that render's rows are what is judged.
        column = product_visual.FIGURES.index("mean_block")
        near, off = [[0.0, 0.1, 0.0, 0.0, 0.0]] * pictures.FRAMES, [[9.0, 0.05, 9.0, 9.0, 9.0]] * pictures.FRAMES
        self.assertEqual(column, 1)
        with patch.object(product_visual, "measure", side_effect=[near, off]), \
                patch.object(product_encode, "again", return_value={"status": "failed", "seconds": 0.0}):
            verdict = self.compared(changed, packs=[str(self.pack), str(apart)], sha256=sums)["judged"][FILM]["visual"]
        self.assertEqual((verdict["nearest"], verdict["figures"]["largest_block"]["reading"], verdict["figures"]["mean_block"]["reading"]),
                         (2, 9.0, 0.05))

    def test_what_cannot_be_measured_is_an_error_and_the_render_stands(self):
        changed = self.candidate("changed-unmeasured", pictures.files("changed"))
        rows = product_visual.measure(str(self.pack), str(self.pack))
        self.assertEqual(len(rows), pictures.FRAMES)
        # Fewer rows than the plan has pictures are no measurement of the film.
        with patch.object(product_visual, "measure", return_value=rows[:-1]), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            record = self.compared(changed)
        self.assertEqual((record["status"], list(record["judged"][FILM]["visual"])), ("rendered", ["error"]))
        self.assertIn("47 of 48 pictures", record["judged"][FILM]["visual"]["error"])
        # A decoder that did not run, limits that are none, a pack that cannot be written.
        for module, name, raised in ((product_visual, "measure", product_video.MediaError("the decoder did not run")),
                                     (product_visual, "judge", ValueError("no rows of five numbers")),
                                     (product_visual, "pack", OSError("no space left")),
                                     (product_encode, "again", RuntimeError("no sandbox"))):
            with self.subTest(raises=name), patch.object(module, name, side_effect=raised):
                record = self.compared(changed)
            self.assertEqual(record["judged"][FILM]["visual"], {"error": type(raised).__name__ + ": " + str(raised)})
            self.assertEqual((record["status"], "magnitude" in record["judged"][FILM]), ("rendered", True))
        # The films' similarity is recorded where it can be measured, and decides nothing where it cannot.
        with patch.object(product_visual, "similarity", side_effect=product_video.MediaError("no ssim filter")):
            verdict = self.compared(changed)["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["similarity"], verdict["film"]), (True, None, {"held": True, "why": None}))
        # ... and is measured against the kept film only where that is the bytes the reference recorded.
        against = self.against()
        against["film"][FILM]["sha256"] = ["0" * 64]
        with patch.object(product_visual, "similarity", side_effect=AssertionError("measured")):
            record = self.film(changed, original=self.reference["tree"], against=against)
        self.assertEqual((record["judged"][FILM]["visual"]["within"], record["judged"][FILM]["visual"]["similarity"]), (True, None))
        self.assertIn("error", record["judged"][FILM]["magnitude"])

    def test_nothing_is_measured_or_run_once_the_batchs_time_has_ended(self):
        tree = self.export()
        found = {"commands": {"film": {"status": "rendered", "outputs": {FILM: {"digest": "f" * 64}}, "intermediates": {}}}}
        with patch.object(product_visual, "pack", side_effect=AssertionError("packed")), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")), \
                patch.object(product_encode, "digests", side_effect=AssertionError("read")):
            runs._visual(tree, pictures.block(), found, self.against(), tree.parent, product_video.tools(), None,
                         time.monotonic() - 1, [])
        verdict = found["commands"]["film"]["judged"][FILM]["visual"]
        self.assertEqual(list(verdict), ["error"])
        self.assertRegex(verdict["error"], "TimeoutError: .*time ended")
        # The time ends after the pictures were measured: the step is not started, and nothing is said of the film.
        tree = self.export()
        pictures.render(tree)
        found = {"commands": {"film": {"status": "rendered", "outputs": {FILM: {"digest": "f" * 64}}, "intermediates": {}}}}
        real, judged = product_visual.judge, []

        def judge(rows, limits):
            judged.append(len(rows))
            return real(rows, limits)

        def left(deadline):
            if judged:
                raise TimeoutError("the batch's time ended before this was measured")
            return 60.0

        with patch.object(product_visual, "judge", side_effect=judge), patch.object(runs, "_left", side_effect=left), \
                patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            runs._visual(tree, pictures.block(), found, self.against(), tree.parent, product_video.tools(), None,
                         time.monotonic() + 600, [])
        verdict = found["commands"]["film"]["judged"][FILM]["visual"]
        self.assertEqual((judged, list(verdict)), ([pictures.FRAMES], ["error"]))
        self.assertFalse((tree.parent / runs.PICTURES).exists())  # the candidate's pack went all the same
        # Pictures that the batch's end kept from being packed are not the candidate's own difference.
        found = {"commands": {"film": {"status": "rendered", "outputs": {FILM: {"digest": "f" * 64}}, "intermediates": {}}}}
        deadline = time.monotonic() + 3

        def late(paths, target, tools=None, timeout=None):
            time.sleep(max(0.0, deadline - time.monotonic()) + 0.05)
            raise product_visual.Unreadable("frame-0.png was not packed within %d seconds" % timeout)

        with patch.object(product_visual, "pack", side_effect=late), patch.object(product_encode, "again", side_effect=AssertionError("encoded")):
            runs._visual(tree, pictures.block(), found, self.against(), tree.parent, product_video.tools(), None, deadline, [])
        self.assertEqual(list(found["commands"]["film"]["judged"][FILM]["visual"]), ["error"])
        # Nor is the first picture of a film that is the reference's, which is packed alone.
        found = {"commands": {"film": {"status": "rendered", "outputs": {FILM: {"digest": self.first["outputs"][FILM]["digest"]}},
                                       "intermediates": {}}}}
        deadline = time.monotonic() + 3
        with patch.object(product_visual, "pack", side_effect=late):
            runs._visual(tree, pictures.block(), found, self.against(), tree.parent, product_video.tools(), None, deadline, [])
        verdict = found["commands"]["film"]["judged"][FILM]["visual"]
        self.assertEqual(list(verdict), ["error"])
        self.assertRegex(verdict["error"], "TimeoutError: .*time ended")

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_the_encoder_step_run_again_in_a_candidates_tree_reads_no_kept_pack_and_no_evidence(self):
        evidence, named, packs = self.top / "evidence-hidden", self.top / "a-jobs-state", self.top / "kept-packs" / "@pictures"
        for directory in (evidence, named, packs):
            directory.mkdir(parents=True)
        (named / "held").write_text("the job's own")
        (packs / "held.nut").write_bytes(self.pack.read_bytes())
        scratch = self.top / "scratch-candidate"
        scratch.mkdir()
        real, started = check_sandbox.confine, []

        def confine(root, check, env, writable=(), borrowed=None):
            made = real(root, check, env, writable, borrowed)
            started.append((check["name"], made[0], Path(root).parent))
            return made

        # An earlier comparison's folder in the output's directory: pictures of the original, as this one's are.
        (evidence / "an-earlier-comparison").mkdir()
        (evidence / "an-earlier-comparison" / "frame-0-original.png").write_bytes(b"a picture of the original")
        film = self.kept / "1" / "film" / "out"  # where the reference's film is kept
        copies = self.kept / "1" / "film" / product_encode.kept(FILM)  # ... and its copies of what the step read
        plan = self.probing(packs, evidence, evidence / "an-earlier-comparison", evidence / "this-comparison", named, film, copies,
                            self.root)
        against = self.against(plan=plan, packs=[str(packs / "held.nut")], evidence=str(evidence), evidence_at="this-comparison")
        with patch.object(check_sandbox, "confine", side_effect=confine), patch.object(confinement, "scratch", return_value=scratch):
            answer = runs.product(self.root, pictures.block(), [{
                "name": "candidate", "commit": self.candidate("far-hidden", pictures.files("far")), "commands": ["film"],
                "original": self.reference["tree"], "against": against}], budget=600, hide=[str(named)])
        record = answer["renders"]["candidate"]["commands"]["film"]
        verdict = record["judged"][FILM]["visual"]
        # The step ran in its stage, not in the candidate's tree (no render.sh where it stands), and found nothing
        # in the kept packs, in the pictures this very comparison wrote for the report, in those an earlier
        # comparison left beside them, in the job's state, in the kept film's directory or in the repository.
        self.assertEqual((verdict["film"], record["encoder_tail"][FILM]["stdout"]),
                         ({"held": False, "why": "encoder_failed", "status": "failed"}, ""))
        self.assertEqual((verdict["evidence_at"], len(list((evidence / "this-comparison").iterdir()))),
                         ("this-comparison", 3 * runs.EVIDENCE))
        self.assertTrue((evidence / "an-earlier-comparison" / "frame-0-original.png").is_file())
        # (These files lie in the temporary directory, which a sandbox replaces whole: so what is asked is what
        # each sandbox was told to cover, wherever it lies.) The candidate's own render was kept from them too.
        for name in ("product-command-film", "product-encoder-film"):
            command, export = next((command, export) for check, command, export in started if check == name)
            covered = {command[index + 1] for index, word in enumerate(command) if word == "--tmpfs"}
            self.assertTrue({str(packs), str(named), str(film), str(copies), str(self.root)} <= covered, (name, sorted(covered)))
            # It is the WHOLE directory of the output that is covered, with every comparison's folder in it.
            self.assertIn(str(evidence), covered, name)
            self.assertFalse({str(evidence / "this-comparison"), str(evidence / "an-earlier-comparison")} & covered, name)
        self.assertIn(str(export / "scratch"), covered)  # the step's
        self.assertFalse((export / runs.PICTURES).exists())


class BatchTests(unittest.TestCase):
    """What a batch hides, refuses and is given time for, with no render."""

    BLOCK = {"kind": "video", "build": [{"argv": ["make"], "timeout": 900}],
             "commands": [{"id": "small", "tier": "probe", "argv": ["./render.sh", "384"], "outputs": ["out/a.mp4"], "gpus": 0,
                           "timeout": 600},
                          {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/b.mp4"], "gpus": 0,
                           "timeout": 3000}]}
    VISUAL = {"plan": {}, "inputs": {}, "packs": ["/reference/film/1/@pictures/b.nut", "/reference/film/2/@pictures/b.nut"],
              "copies": {"out/score.wav": "/reference/film/1/@pictures/b.inputs/0", "tools/encode.sh": "/reference/film/1/@pictures/b.inputs/1"},
              "sha256": ["1" * 64, "2" * 64], "limits": {}, "evidence": "/state/evidence/film/b", "evidence_at": "0123456789abcdef"}
    AGAINST = {"film": {"out/b.mp4": {"digests": [], "media": ["/reference/film/1/out/b.mp4"], "envelope": None, "visual": VISUAL}},
               "small": {"out/a.mp4": {"digests": [], "media": ["/reference/small/1/out/a.mp4"], "envelope": None}}}

    def test_a_batch_hides_the_kept_packs_and_the_evidence_from_every_command(self):
        seen = []

        def alone(root, block, entry, tools, limits, deadline, hide):
            seen.append(hide)
            return {"build": None, "commands": {}, "seconds": 0.0}

        renders = [{"name": "2", "commit": "a" * 40, "commands": ["film"], "keep": "/incoming/2", "visual": {"film": {}},
                    "visual_packs": {"film": {"out/b.mp4": ["/incoming/1/film/@pictures/b.nut"]}}},
                   {"name": "candidate", "commit": "b" * 40, "commands": ["film", "small"], "against": self.AGAINST}]
        with patch.object(runs, "_alone", side_effect=alone), patch.object(runs, "sandbox", return_value="bwrap"), \
                patch.object(product_video, "tools", return_value={"version": "7", "build": "b" * 64}):
            runs.product("/repository", self.BLOCK, renders, budget=60)
        # (The evidence: the output's whole directory, which holds the folders of the earlier comparisons beside
        # this one's, and never this comparison's folder alone.)
        # (The kept copies of what the reference's encoder step read lie below its packs' directory, and are hidden with it.)
        wanted = {"/incoming/1/film/@pictures", "/reference/film/1/@pictures", "/reference/film/2/@pictures", "/state/evidence/film/b"}
        self.assertEqual(len(seen), 2)
        for hide in seen:  # every render of the batch is kept from all of them
            self.assertTrue(wanted <= set(hide), hide)
            self.assertNotIn("/state/evidence/film/b/0123456789abcdef", hide)
            self.assertTrue({"/repository", "/incoming/2", "/reference/film/1/out", "/reference/small/1/out"} <= set(hide), hide)
        self.assertEqual(runs._unseen(renders), wanted)
        self.assertEqual(runs._unseen([{"name": "plain", "commit": "a" * 40, "commands": ["film"], "against": {
            "film": {"out/b.mp4": {"digests": [], "media": ["/reference/film/1/out/b.mp4"], "envelope": None,
                                   "visual": {**self.VISUAL, "evidence": None, "packs": [], "copies": None}}}}}]), set())
        # Copies are hidden wherever they are kept: a directory of them that lies below no pack's is named itself.
        self.assertEqual(runs._unseen([{"name": "plain", "commit": "a" * 40, "commands": ["film"], "against": {
            "film": {"out/b.mp4": {"digests": [], "media": ["/reference/film/1/out/b.mp4"], "envelope": None,
                                   "visual": {**self.VISUAL, "evidence": None, "packs": [],
                                              "copies": {"out/score.wav": "/elsewhere/b.inputs/0"}}}}}}]), {"/elsewhere/b.inputs"})

    def test_a_render_that_counts_what_ran_asks_for_no_pictures(self):
        for more in ({"visual": True}, {"visual_packs": {"film": {"out/b.mp4": ["/incoming/1/film/@pictures/b.nut"]}}}):
            with self.subTest(more=sorted(more)), patch.object(runs, "side", side_effect=AssertionError("exported")), \
                    self.assertRaisesRegex(ValueError, "keeps nothing, is compared with nothing and is not traced.*" + list(more)[0]):
                runs.product("/repository", self.BLOCK, [{"name": "counted", "commit": "a" * 40, "commands": ["film"],
                                                          "coverage": ["src/common.h"], **more}], budget=60)

    def test_a_render_that_is_asked_for_its_pictures_or_held_to_them_is_given_more_time_for_each_such_command(self):
        once = lambda command, encodes=1: 2 * runs.FINGERPRINT_SECONDS + encodes * command["timeout"]
        freeze = lambda command: once(command, runs.ENCODES)  # a render of the original runs its encoder step ENCODES times
        small, film = self.BLOCK["commands"]
        self.assertGreater(freeze(film), once(film))
        entry = {"name": "1", "commit": "a" * 40, "commands": ["small", "film"]}
        self.assertEqual(runs._longer(self.BLOCK, entry), 0)
        self.assertEqual(runs._longer(self.BLOCK, {**entry, "visual": True}), freeze(small) + freeze(film))
        self.assertEqual(runs._longer(self.BLOCK, {**entry, "commands": ["film"], "visual": {"film": {}}}), freeze(film))
        # A comparison: the commands of which an output is held by its pictures, and no other.
        self.assertEqual(runs._longer(self.BLOCK, {**entry, "against": self.AGAINST}), once(film))
        self.assertEqual(runs._longer(self.BLOCK, {**entry, "commands": ["small"], "against": self.AGAINST}), 0)
        # Once for EACH output that is held: the pictures of each are packed and measured, and the step of each is run.
        two = {**self.BLOCK, "commands": [small, {**film, "outputs": ["out/b.mp4", "out/c.mp4"]}]}
        self.assertEqual(runs._longer(two, {**entry, "visual": True}), freeze(small) + 2 * freeze(film))
        self.assertEqual(runs._longer(two, {**entry, "against": self.AGAINST}), once(film))  # one of the two is held
        both = {**self.AGAINST, "film": {path: self.AGAINST["film"]["out/b.mp4"] for path in ("out/b.mp4", "out/c.mp4")}}
        self.assertEqual(runs._longer(two, {**entry, "against": both}), 2 * once(film))
        asked = []

        class Remote:
            def batch_seconds(self, seconds):
                return seconds + 120

            def call(self, function, seconds, **arguments):
                asked.append((seconds, arguments["budget"]))
                return {"answered": "there"}

        with patch.object(check_executor, "remote", return_value=Remote()), \
                patch.object(runs, "product", side_effect=AssertionError("rendered here")):
            for more in ({}, {"visual": True}, {"against": self.AGAINST}):
                runs.send("/repository", self.BLOCK, [{**entry, "commands": ["film"], **more}], time.time() + 86400)
            runs.send("/repository", self.BLOCK, [{**entry, "commands": ["film"], "visual": True}], time.time() + 500)
        plain = runs.budget(self.BLOCK, ["film"])
        self.assertEqual(asked[:3], [(plain, plain), (plain + freeze(film), plain + freeze(film)), (plain + once(film), plain + once(film))])
        self.assertLessEqual(asked[3][0], 500)  # never more than the job has left
        # Here, where the job's checks run here: the batch's own time is as long.
        with patch.object(check_executor, "remote", return_value=None), patch.object(runs, "product", return_value={}) as here:
            runs.send("/repository", self.BLOCK, [{**entry, "commands": ["film"], "visual": True}], time.time() + 86400)
        self.assertEqual(here.call_args.kwargs["budget"], plain + freeze(film))

    def test_what_an_earlier_comparison_left_as_evidence_goes_and_nothing_a_link_leads_to(self):
        with tempfile.TemporaryDirectory() as directory:
            top = Path(directory)
            evidence, elsewhere = top / "evidence", top / "elsewhere"
            (evidence / "below").mkdir(parents=True)
            elsewhere.mkdir()
            for path in (evidence / "frame-3-original.png", evidence / "below" / "kept", elsewhere / "kept"):
                path.write_bytes(b"x")
            (evidence / "link").symlink_to(elsewhere / "kept")
            (top / "linked").symlink_to(evidence)
            runs._emptied(str(top / "linked"))  # a link in the directory's place is not followed
            self.assertEqual(len(list(evidence.iterdir())), 3)
            runs._emptied(str(evidence))
            self.assertEqual(sorted(path.name for path in evidence.iterdir()), ["below"])
            self.assertTrue((elsewhere / "kept").is_file() and (evidence / "below" / "kept").is_file())
            for nothing in (None, "", str(top / "none")):
                runs._emptied(nothing)  # no evidence is kept, or none was written yet
            self.assertFalse((top / "none").exists())

    def test_the_encoder_step_is_run_again_only_on_pictures_that_were_measured(self):
        output = "out/b.mp4"
        more = {"film": None, "missing": [], "nearest": None, "similarity": None, "evidence": []}
        measured = {"within": True, "share": 0.4, "worst": "mean_pixel", "pictures": 48, "figures": {}, **more}
        # The step's end where the batch's time ended it: it says nothing of the tree.
        cut = RuntimeError("the encoder step was not run again to its end (budget_exhausted): nothing is said of the film")
        with tempfile.TemporaryDirectory() as directory:
            for said, starts in (({"within": False, **more, "missing": ["out/frames/frame-7.png"]}, 0),
                                 ({"within": False, **more, "facts": {"pictures": [48, 47]}}, 0),
                                 ({"within": False, **more, "facts": {"readable": [True, False]},
                                   "unreadable": "Unreadable: frame-5.png is no still picture"}, 0),
                                 (measured, 1)):
                found = {"commands": {"film": {"status": "rendered", "outputs": {output: {"digest": "c" * 64}}}}}

                def within(tree, path, reference, mine, tools, deadline, had, said=said):
                    had.at[path] = {}  # (who measures an output's pictures says which files they were)
                    return dict(said)

                with self.subTest(said=said), patch.object(runs, "_within", side_effect=within), \
                        patch.object(runs, "_encoded", side_effect=cut) as encoded:
                    runs._visual(directory, self.BLOCK, found, self.AGAINST, directory, None, None, time.monotonic() + 60, [])
                # A candidate whose pictures are missing or other pictures is different by them: no step is started,
                # and the verdict that says so stands. Of pictures that were measured the step is to say whether the
                # film is theirs, and where it could not, nothing is said of the candidate.
                self.assertEqual((encoded.call_count, found["commands"]["film"]["judged"][output]["visual"]),
                                 (starts, runs._unmeasured(cut) if starts else said))

    def test_what_kept_something_from_being_measured_is_said_in_one_bounded_line(self):
        said = runs._unmeasured(ValueError("the decoder\n fell   over " + "x" * 900))["error"]
        self.assertEqual((said[:34], set(said[34:]), len(said)), ("ValueError: the decoder fell over ", {"x"}, 500))


if __name__ == "__main__":
    unittest.main()
