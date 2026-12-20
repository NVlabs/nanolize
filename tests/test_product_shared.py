# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The layer of repeated passages of a product job (job_tools.product_shared), and what a save holds its calls to.

- Layer: what the journal says of the layer (layer, group), what a save measures with it (measure)
  and what the delivery says of it (product_result.passages), on journals written here.
- Rules: the one refusal of a call for a group (product_drafts.problems with ``only``), on files of
  the sample project.
- Job: the find, a group's author call with its rules, the settle and what holds after it, on a
  real product job of the sample film (the fixture of tests/product_film.py), whose two scenes
  repeat seven lines of their main loops: fewer than a group is worth by the module's floor, which
  these tests lower.
"""
import json
import re
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import product_film as film
import test_next_candidates as candidates
import test_product_authoring as authoring_tests
from nanolize import job_tools, product_drafts, product_passages, product_result, prompts, rewrite
from nanolize import rewrite_stages as stages
from nanolize.job_tools import ledger, product_shared, product_steps
from nanolize.strategies import product

GROUP = {"id": "passages-1", "host": "unit-a", "units": ["unit-a", "unit-b"], "files": ["a.c", "b.c"], "file": "shared_1.inc",
         "repeated": 800, "saves": 400}
OTHER = {"id": "passages-2", "host": "unit-c", "units": ["unit-c", "unit-d"], "files": ["c.c", "d.c"], "file": "shared_2.inc",
         "repeated": 1000, "saves": 500}
FOUND = {"outcome": "done", "candidate": "candidate-1", "files": 6, "characters": 5000, "repeated": 1800, "saves": 900,
         "groups": [GROUP, OTHER], "information": {"passages-1": 700, "passages-2": 900, "unit-a": 50, "unit-b": 0,
                                                   "unit-c": 0, "unit-d": 0}, "left_out": 1}
SETTLED = {"outcome": "done", "candidate": "candidate-5", "kept": ["passages-1"], "unchanged": ["passages-2"],
           "base": {"unit-a": 520, "unit-b": 300}, "ties": [{"group": "passages-1", "unit": "unit-b", "needs": "unit-a"}],
           "tokens": {"before": 900, "after": 700},
           "group_tokens": {"passages-1": {"before": 400, "after": 200}, "passages-2": {"before": 500, "after": 500}}}


def op(tool, result, params=None, status="ok"):
    return {"kind": "op", "tool": tool, "status": status, "params": params or {}, "result": result}


def state(*ops):
    return types.SimpleNamespace(history=list(ops))


FIRST = op("start_from_original", {"outcome": "done", "candidate_id": "candidate-1"})
FIND, SETTLE = op(product_shared.FIND, FOUND), op(product_shared.SETTLE, SETTLED)


class LayerTests(unittest.TestCase):
    def test_the_layer_is_what_the_newest_find_of_the_first_candidate_named_and_whether_a_settle_followed(self):
        self.assertIsNone(product_shared.layer(state(FIRST)))
        # A find that named no group, one that was refused and one that did not return are no layer.
        for line in (op(product_shared.FIND, {"outcome": "none", "candidate": "candidate-1"}),
                     op(product_shared.FIND, FOUND, status="blocked"), {**FIND, "kind": "note"}):
            self.assertIsNone(product_shared.layer(state(FIRST, line)))
        found = product_shared.layer(state(FIRST, FIND))
        self.assertEqual((found["candidate"], list(found["groups"]), found["information"], found["settled"]),
                         ("candidate-1", ["passages-1", "passages-2"], FOUND["information"], None))
        self.assertEqual(product_shared.layer(state(FIRST, FIND, SETTLE))["settled"], SETTLED)
        # A first candidate that is laid again ends what was found on the one before it; one that laid nothing
        # more (unchanged) does not.
        self.assertIsNone(product_shared.layer(state(FIRST, FIND, SETTLE, FIRST)))
        again = op("start_from_original", {"outcome": "unchanged", "level": "wide"})
        self.assertEqual(product_shared.layer(state(FIRST, FIND, again))["candidate"], "candidate-1")
        # A settle without a find before it settles nothing.
        self.assertIsNone(product_shared.layer(state(FIRST, SETTLE)))

    def test_a_group_is_one_of_an_open_layer_alone(self):
        self.assertEqual(product_shared.group(state(FIRST, FIND), "passages-2"), OTHER)
        for journal, name in ((state(FIRST, FIND), "passages-3"), (state(FIRST, FIND), None), (state(FIRST, FIND), ""),
                              (state(FIRST), "passages-1"), (state(FIRST, FIND, SETTLE), "passages-1")):
            self.assertIsNone(product_shared.group(journal, name))

    def test_a_call_names_a_group_alone_or_with_exactly_its_units(self):
        ctx = types.SimpleNamespace(config={"product": {"kind": "video"}}, state=state(FIRST, FIND))
        for capabilities in (None, [], ["unit-a", "unit-b"], ["unit-b", "unit-a"]):
            self.assertEqual(product_shared.call_capabilities(ctx, "passages-1", capabilities), ["unit-a", "unit-b"])
        for capabilities in (["unit-a"], ["unit-a", "unit-b", "unit-c"], ["unit-c", "unit-d"]):
            with self.assertRaisesRegex(job_tools.Refused, "capabilities differ from the units of passages-1"):
                product_shared.call_capabilities(ctx, "passages-1", capabilities)
        with self.assertRaisesRegex(job_tools.Refused, "names no group of repeated passages that this job found and has not settled"):
            product_shared.call_capabilities(ctx, "passages-9", None)
        settled = types.SimpleNamespace(config=ctx.config, state=state(FIRST, FIND, SETTLE))
        with self.assertRaisesRegex(job_tools.Refused, "has not settled"):
            product_shared.call_capabilities(settled, "passages-1", None)
        other = types.SimpleNamespace(config={}, state=ctx.state)
        with self.assertRaisesRegex(job_tools.Refused, "Only a product job has groups of repeated passages"):
            product_shared.call_capabilities(other, "passages-1", None)

    def test_a_save_measures_by_group_while_the_layer_is_open_and_by_unit_again_once_it_is_settled(self):
        units = {"unit-a": ["a.c", "a.h"], "unit-b": ["b.c"], "unit-c": ["c.c"], "unit-d": ["d.c"], "unit-e": ["e.c"]}
        figures = {"unit-a": 600, "unit-b": 400, "unit-c": 500, "unit-d": 450, "unit-e": 100, product_drafts.WHOLE: 2000}
        added = {"shared_1.inc": "unit-a", "e.h": "unit-e"}
        # No layer: as it always was.
        self.assertEqual(product_shared.measure(state(FIRST), units, figures, added), (units, figures, added))
        # Open: each group's files with its new file under the group's id; a unit by its other files; the
        # original's figures of those sets; the shared file counts for the group and for no unit beside.
        sets, before, counted = product_shared.measure(state(FIRST, FIND), units, figures, added)
        self.assertEqual(sets, {"unit-a": ["a.h"], "unit-b": [], "unit-c": [], "unit-d": [], "unit-e": ["e.c"],
                                "passages-1": ["a.c", "b.c", "shared_1.inc"], "passages-2": ["c.c", "d.c", "shared_2.inc"]})
        self.assertEqual(before, {**figures, **FOUND["information"]})
        self.assertEqual(before[product_drafts.WHOLE], 2000)  # all files together are held to what they were
        self.assertEqual(counted, {"e.h": "unit-e"})
        # Settled: every unit whole again. A unit of a group that stayed may hold what the settle found where that
        # is more than the original's, and never less: unit-a held 600 and is found with 520.
        sets, before, counted = product_shared.measure(state(FIRST, FIND, SETTLE), units, figures, added)
        self.assertEqual((sets, counted), (units, added))
        self.assertEqual(before, {**figures, "unit-a": 600, "unit-b": 400})
        raised = op(product_shared.SETTLE, {**SETTLED, "base": {"unit-a": 900, "unit-b": 300, "unit-z": 10}})
        self.assertEqual(product_shared.measure(state(FIRST, FIND, raised), units, figures, added)[1],
                         {**figures, "unit-a": 900, "unit-b": 400})  # (and a unit the plan does not name is not measured)

    def test_the_record_of_an_author_call_for_a_group_names_the_group(self):
        asked = {"capabilities": ["unit-a", "unit-b"], "passages": "passages-1"}
        self.assertEqual(product_steps.call_event("implement", asked),
                         "An author session is moving the passages that files of the units unit-a, unit-b repeat into one file "
                         "they share (passages-1), without changing what the project renders.")
        self.assertEqual(product_steps.call_event("repair", asked),
                         "An author session is correcting its change of the group of repeated passages passages-1 (files of "
                         "the units unit-a, unit-b), with which the product differed from the original's.")
        self.assertEqual(product_steps.call_event("repair", {"capabilities": ["unit-a"]}),
                         "An author session is correcting its change of the unit unit-a, with which the product differed from "
                         "the original's.")

    def test_the_shared_files_of_a_layer_are_known_by_their_groups_open_or_settled(self):
        for journal in (state(FIRST, FIND), state(FIRST, FIND, SETTLE)):
            self.assertEqual(product_shared.sources(journal), {"shared_1.inc": ["a.c", "b.c"], "shared_2.inc": ["c.c", "d.c"]})
            self.assertEqual(product_shared.used(journal, ["unit-b"]), {"shared_1.inc": ["unit-a", "unit-b"]})
            self.assertEqual(product_shared.used(journal, ["unit-e"]), {})
        self.assertEqual((product_shared.sources(state(FIRST)), product_shared.used(state(FIRST), ["unit-a"])), ({}, {}))

    def test_a_job_that_compares_visually_tells_its_authors_of_groups_what_every_product_job_does(self):
        # The authors of such a job read the texts of every product job with their own job's parts in them
        # (rewrite.product_task, product_steps.note). What a product job says of a group's call and of the files the
        # groups left is in the text either job's author is given, each sentence once and in the same order.
        entries = json.loads((Path(prompts.__file__).parent / "prompts.json").read_text(encoding="utf-8"))["prompts"]
        # (In the catalog's written form a slot can share its line with the sentence after it.)
        sentences = lambda name: [re.sub(r"^\$\{[a-z_]+\} ", "", sentence)  # noqa: E731
                                  for paragraph in entries[name]["text"] for sentence in paragraph]
        given = {"author.product.task": (rewrite.product_task(), rewrite.product_task(visual=True)),
                 "author.product.feedback": (product_steps.note(), product_steps.note(visual=True))}
        for name, count in (("author.product.task", 1), ("author.product.feedback", 4)):
            mine = [sentence for sentence in sentences(name)
                    if "passages" in sentence or "unit.shared" in sentence or "files that earlier calls added" in sentence
                    or "counts for another unit" in sentence]
            self.assertEqual(len(mine), count, mine)
            for visual, text in zip((False, True), given[name]):
                with self.subTest(text=name, visual=visual):
                    self.assertEqual([text.count(sentence) for sentence in mine], [1] * count)
                    places = [text.index(sentence) for sentence in mine]
                    self.assertEqual(places, sorted(places))
        self.assertNotEqual(*given["author.product.task"])
        self.assertNotEqual(*given["author.product.feedback"])

    def test_the_delivery_says_what_became_of_each_group(self):
        self.assertIsNone(product_result.passages([FIRST]))
        none = product_result.passages([FIRST, op(product_shared.FIND, {"outcome": "none", "candidate": "candidate-1", "files": 6,
                                                                       "characters": 5000, "repeated": 300, "saves": 150,
                                                                       "left_out": 2})])
        # (A job that found no group has no layer to end: nothing of it is open.)
        self.assertEqual(none, {"found": 0, "kept": 0, "reverted": 0, "unchanged": 0, "sent_back": 0, "settled": True,
                                "characters": 5000, "repeated": 300, "saves": 150, "left_out": 2, "tokens": None, "groups": []})
        repair = op("run_agent", {"outcome": "completed"}, {"role": "repair", "capabilities": ["unit-c", "unit-d"],
                                                              "passages": "passages-2"})
        other = op("run_agent", {"outcome": "completed"}, {"role": "repair", "capabilities": ["unit-c"]})
        back = op("revert_product_changes", {"outcome": "done", "files": ["c.c", "d.c", "shared_2.inc"], "unit": "passages-2"},
                  {"unit": "passages-2", "files": ["c.c", "d.c", "shared_2.inc"]})
        # Inside the layer: the groups, their repairs so far, and no state yet.
        inside = product_result.passages([FIRST, FIND, repair, other])
        self.assertEqual((inside["settled"], inside["tokens"], [(row["state"], row["repairs"]) for row in inside["groups"]]),
                         (False, None, [(None, 0), (None, 1)]))
        self.assertEqual((inside["found"], inside["kept"], inside["reverted"], inside["unchanged"], inside["sent_back"]), (2, 0, 0, 0, 1))
        said = product_result.passages([FIRST, FIND, repair, repair, back, SETTLE])
        self.assertEqual(said, {
            "found": 2, "kept": 1, "reverted": 1, "unchanged": 0, "sent_back": 1, "settled": True,
            "characters": 5000, "repeated": 1800, "saves": 900, "left_out": 1, "tokens": {"before": 900, "after": 700},
            "groups": [{"id": "passages-1", "units": ["unit-a", "unit-b"], "host": "unit-a", "file": "shared_1.inc",
                        "files": ["a.c", "b.c"], "repeated": 800, "saves": 400, "state": "kept", "repairs": 0,
                        "tokens": {"before": 400, "after": 200}},
                       {"id": "passages-2", "units": ["unit-c", "unit-d"], "host": "unit-c", "file": "shared_2.inc",
                        "files": ["c.c", "d.c"], "repeated": 1000, "saves": 500, "state": "reverted", "repairs": 2,
                        "tokens": {"before": 500, "after": 500}}]})
        # A group that is not kept and was never put back is one whose author changed nothing.
        self.assertEqual([row["state"] for row in product_result.passages([FIRST, FIND, SETTLE])["groups"]], ["kept", "unchanged"])
        # After the settle, at the delivered size, the order lays a group's change alone from the candidate the
        # settle ran on, and puts it back to another where it alters the product: the first leaves the group kept,
        # the second says reverted and counts its files as they were.
        laid = op("revert_product_changes", {"outcome": "done", "files": ["a.c", "b.c", "shared_1.inc"], "unit": "passages-1",
                                             "reverted_to": SETTLED["candidate"]},
                  {"unit": "passages-1", "files": ["a.c", "b.c", "shared_1.inc"], "candidate_id": SETTLED["candidate"]})
        gone = op("revert_product_changes", {"outcome": "done", "files": ["a.c", "b.c", "shared_1.inc"], "unit": "passages-1",
                                             "reverted_to": "candidate-1"},
                  {"unit": "passages-1", "files": ["a.c", "b.c", "shared_1.inc"], "candidate_id": "candidate-1"})
        for journal, state_, tokens in (([laid], "kept", {"before": 900, "after": 700}),
                                        ([laid, gone], "reverted", {"before": 900, "after": 900})):
            with self.subTest(journal=len(journal)):
                said = product_result.passages([FIRST, FIND, SETTLE, *journal])
                self.assertEqual((said["groups"][0]["state"], said["tokens"], said["kept"], said["reverted"]),
                                 (state_, tokens, int(state_ == "kept"), int(state_ == "reverted")))
                self.assertEqual(said["groups"][0]["tokens"]["after"], 200 if state_ == "kept" else 400)
        # A settle whose list of kept groups is no list keeps none (and breaks nothing).
        self.assertEqual(product_result.passages([FIRST, FIND, op(product_shared.SETTLE, {**SETTLED, "kept": 7})])["kept"], 0)
        # A first candidate laid again ends it; and nothing of a record enters the result but by its name and type.
        self.assertIsNone(product_result.passages([FIRST, FIND, SETTLE, FIRST]))
        odd = {**FOUND, "characters": "many", "groups": [{**GROUP, "file": "/srv/private/shared.inc", "files": ["a.c", "../b.c"],
                                                          "units": ["unit-a", 7], "host": "a host", "saves": -1},
                                                         {"id": "no id at all"}, "text"]}
        row, = product_result.passages([FIRST, op(product_shared.FIND, odd)])["groups"]
        self.assertEqual((row["file"], row["files"], row["units"], row["host"], row["saves"]), (None, ["a.c"], ["unit-a"], None, None))
        self.assertIsNone(product_result.passages([FIRST, op(product_shared.FIND, odd)])["characters"])
        self.assertEqual((product_result.FIND, product_result.SETTLE, product.PASSAGES, product.SETTLED),
                         (product_shared.FIND, product_shared.SETTLE) * 2)


class RulesTests(authoring_tests.Sample):
    def test_a_call_for_a_group_may_change_the_group_s_files_and_its_one_new_file_and_no_other_path(self):
        group = {"src/scene_a.c", "src/scene_b.c", "src/shared_1.inc"}
        found = lambda **options: self.found(unit=group, only=True, **options)  # noqa: E731
        self.write("src/scene_a.c", "#include \"shared_1.inc\"\n")
        self.write("src/scene_b.c", "#include \"shared_1.inc\"\n")
        self.write("src/shared_1.inc", "int shared(void) { return 1; }\n")
        self.assertEqual(found(), {})
        # A file of another unit that is changed or removed, and a new file that is not the one the job named.
        self.write("src/common.h", (self.drafts / "src/common.h").read_text() + "/* touched */\n")
        self.write("src/shared_2.inc", "int more(void) { return 2; }\n")
        (self.drafts / "render.sh").unlink()
        self.assertEqual(found(), {product_drafts.OUTSIDE_PASSAGES: ["render.sh", "src/common.h", "src/shared_2.inc"]})
        # The same drafts of a unit's call: the new file is any call's to add, and the rest is another unit's.
        self.assertEqual(self.found(unit=group), {product_drafts.OTHER_UNIT: ["render.sh", "src/common.h"]})
        # A kept path is not judged here either.
        self.assertEqual(found(kept={"render.sh", "src/common.h", "src/shared_2.inc"}), {})
        self.assertIn(product_drafts.OUTSIDE_PASSAGES, product_drafts.REASONS)


    def test_a_table_the_group_s_files_repeat_is_no_stored_data_in_the_group_s_new_file(self):
        # The original's scene holds a table of numbers. The group's author moves it into the group's new file, which
        # is then mostly literal data, and the original has no file at that path to hold it against: it is held
        # against the group's files in the original, and is stored data only where it holds more than each of them.
        scene, git = self.repo / "src/scene_a.c", authoring_tests.git_of(self.repo)
        scene.write_text(scene.read_text() + authoring_tests.TABLE)
        git("-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-q", "-a", "-m", "A table")
        original = product_drafts.Original(git, git("rev-parse", "HEAD").decode().strip())
        group, sources = {"src/scene_a.c", "src/scene_b.c", "src/shared_1.inc"}, {"src/shared_1.inc": ["src/scene_b.c", "src/scene_a.c"]}

        def found(**options):
            return product_drafts.problems(self.drafts, stages.generated_files(self.drafts), original,
                                           held=self.held, unit=group, only=True, **options)
        self.write("src/shared_1.inc", authoring_tests.TABLE)
        self.assertEqual(found(), {product_drafts.EMBEDDED_DATA: ["src/shared_1.inc"]})
        self.assertEqual(found(sources=sources), {})
        self.assertEqual(found(sources={"src/shared_1.inc": ["src/scene_b.c"]}),  # (the other scene holds no table)
                         {product_drafts.EMBEDDED_DATA: ["src/shared_1.inc"]})
        # More of it than the scene held is stored all the same, and no other new file gains by the group's.
        self.write("src/shared_1.inc", authoring_tests.TABLE + authoring_tests.TABLE.replace("frame", "more"))
        self.assertEqual(found(sources=sources), {product_drafts.EMBEDDED_DATA: ["src/shared_1.inc"]})
        self.write("src/shared_1.inc", authoring_tests.TABLE)
        self.write("src/scene_b.c", (self.drafts / "src/scene_b.c").read_text() + authoring_tests.TABLE)
        self.assertEqual(found(sources=sources), {product_drafts.EMBEDDED_DATA: ["src/scene_b.c"]})


class JobTests(film.FilmJob):
    """The layer on a real product job of the sample film: its scenes repeat seven lines."""

    SCENES = ["src/scene_a.c", "src/scene_b.c"]
    NEW = "src/shared_1.inc"

    def setUp(self):
        super().setUp()
        floor = patch.object(product_passages, "MIN_SAVES", 100)  # (the sample's one group saves 173 characters)
        floor.start()
        self.addCleanup(floor.stop)

    def record(self, candidate_id):
        return next(item for item in ledger.candidates(film.read_state(self.config)) if item["id"] == candidate_id)

    def codes(self):
        return [code for event in json.loads((self.directory / "public.json").read_text())["events"] for code in event.get("codes") or ()]

    def rejection(self, saved):
        return candidates.read(self.directory / "attempts" / str(saved["attempt"]) / "rejection.json")

    def find(self):
        return self.call(product_shared.FIND, reason="The passages the units repeat")

    def test_the_find_names_the_group_its_host_and_its_one_new_file_and_makes_no_candidate(self):
        first = self.frozen({})
        found = self.find()
        self.assertEqual(found["outcome"], "done", found)
        self.assertEqual(found["groups"], [{"id": "passages-1", "host": "unit-scene-a", "units": ["unit-scene-a", "unit-scene-b"],
                                            "files": self.SCENES, "file": self.NEW, "repeated": 346, "saves": 173}])
        self.assertEqual((found["candidate"], found["files"], found["left_out"]), (first, 5, 0))
        self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        # What the group's files hold in the original, and what is left of their units without them: nothing.
        self.assertEqual(set(found["information"]), {"passages-1", "unit-scene-a", "unit-scene-b"})
        archive = self.directory / "candidates" / first
        held = product_drafts.unit_information(archive, stages.generated_files(archive), {"both": self.SCENES})["both"]
        self.assertEqual((found["information"]["passages-1"], found["information"]["unit-scene-a"]),
                         (held, product_drafts.information([])))
        # The job's record holds each passage: the file, its lines as the candidate has them, the other file.
        record = json.loads((self.directory / "product" / product_shared.RECORD).read_text())
        self.assertEqual(record["groups"][0]["passages"], [
            {"file": "src/scene_a.c", "first": 8, "last": 14, "also_in": ["src/scene_b.c"]},
            {"file": "src/scene_b.c", "first": 8, "last": 14, "also_in": ["src/scene_a.c"]}])
        self.assertIn(product_shared.FOUND_EVENT, self.codes())
        self.assertEqual(product_shared.layer(film.read_state(self.config))["groups"]["passages-1"], found["groups"][0])
        # Once a first candidate: a second find is refused, and changes nothing.
        again = self.find()
        self.assertEqual((again["outcome"], again["reason"]),
                         ("blocked", "The job found the passages its units repeat already: it looks for them once a first candidate"))

    def test_a_job_whose_units_repeat_too_little_has_no_layer_and_another_job_has_no_such_step(self):
        self.frozen({})
        with patch.object(product_passages, "MIN_SAVES", 400):  # the module's own floor
            found = self.find()
        self.assertEqual(found, {"outcome": "none", "candidate": "candidate-1", "files": 5, "characters": found["characters"],
                                 "repeated": 346, "saves": 173, "left_out": 1})
        self.assertFalse((self.directory / "product" / product_shared.RECORD).exists())
        self.assertNotIn(product_shared.FOUND_EVENT, self.codes())
        self.assertIsNone(product_shared.layer(film.read_state(self.config)))
        for name, reason in ((product_shared.SETTLE, "The job found no group of repeated passages (find_repeated_passages finds them)"),):
            refused = self.call(name, reason="The end of the layer")
            self.assertEqual((refused["outcome"], refused["reason"]), ("blocked", reason))
        called = self.call("run_agent", role="implement", passages="passages-1")
        self.assertEqual(called["outcome"], "blocked", called)
        self.assertIn("passages names no group of repeated passages", called["reason"])
        for name in (product_shared.FIND, product_shared.SETTLE):
            spec = job_tools.lookup(name)
            self.assertEqual((job_tools.offered(spec, {}), job_tools.offered(spec, self.config), spec.stage), (False, True, "rewrite"))

    def test_a_group_s_call_is_told_its_passages_and_its_change_counts_for_the_group_and_the_host(self):
        first = self.frozen({"passages-1": {"implement": ["share"]}})
        self.find()
        called = self.call("run_agent", role="implement", passages="passages-1")
        self.assertEqual(called["outcome"], "completed", called)
        # The journal's line names the group and its units; the author was told what the call is for.
        line = [item for item in film.read_state(self.config).history if item.get("tool") == "run_agent"][-1]
        self.assertEqual(line["params"]["passages"], "passages-1")
        told = self.seen("passages-1", "implement", 1)["product"]
        self.assertEqual(told["unit"]["ids"], ["unit-scene-a", "unit-scene-b"])
        self.assertEqual(told["unit"]["files"], [*self.SCENES, self.NEW])
        self.assertEqual({key: told["passages"][key] for key in ("id", "unit", "file")},
                         {"id": "passages-1", "unit": "unit-scene-a", "file": self.NEW})
        self.assertEqual(told["passages"]["note"], prompts.text("author.product.feedback.passages"))
        self.assertNotIn("shared", told["unit"])  # (what units are told once the group's file is there)
        self.assertEqual([(item["file"], item["first"], item["last"]) for item in told["passages"]["passages"]],
                         [("src/scene_a.c", 8, 14), ("src/scene_b.c", 8, 14)])
        saved = self.call("save_candidate", reason="The repeated passages of the group, moved into one file")
        self.assertEqual(saved["outcome"], "done", saved)
        held, before = self.files(saved["candidate_id"]), self.files(first)
        self.assertEqual({name for name in {*held, *before} if held.get(name) != before.get(name)}, {*self.SCENES, self.NEW})
        self.assertEqual(held["src/scene_a.c"].count('#include "shared_1.inc"'), 1)
        self.assertEqual(self.record(saved["candidate_id"])["made"]["product_added"], {self.NEW: "unit-scene-a"})
        # The film is the original's: the seven lines are compiled where they stood.
        self.assertEqual(self.call("compare_product", tier="probe")["outcome"], "identical")

    def test_a_group_s_call_that_writes_outside_its_group_or_makes_the_group_hold_more_is_refused(self):
        first = self.frozen({"passages-1": {"implement": ["share ease", "share parts_a", "share_stored", "share"]}}, max_attempts=12)
        self.find()
        for paths in (["src/common.h"], ["src/scene_a_parts.h"]):  # another unit's file; a second new file
            with self.subTest(paths=paths):
                self.call("run_agent", role="implement", passages="passages-1")
                saved = self.call("save_candidate", reason="A change", restore_drafts=True)
                self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_outside_passages"]))
                rejection = self.rejection(saved)
                self.assertEqual(rejection["categories"], {"product_outside_passages": paths})
                self.assertIn(prompts.text("shared.rejection.product_outside_passages") + ": " + paths[0], rejection["message"])
                self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        # The group's files with its new file hold 32,000 bytes more than the same files of the original: the
        # group is named, and no unit (their files are measured with the group's while the layer is open).
        self.call("run_agent", role="implement", passages="passages-1")
        saved = self.call("save_candidate", reason="A change", restore_drafts=True)
        self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_unit_grew"]))
        rejection = self.rejection(saved)
        self.assertEqual(rejection["categories"], {"product_unit_grew": ["passages-1", product_drafts.WHOLE]})
        self.assertIn(": passages-1 (its files hold ", rejection["message"])
        # The next call is told why the last hand-in was refused, and what keeps to the group is taken.
        self.call("run_agent", role="implement", passages="passages-1")
        self.assertEqual(self.seen("passages-1", "implement", 4)["rejected_output"]["categories"],
                         {"product_unit_grew": ["passages-1", product_drafts.WHOLE]})
        self.assertEqual(self.call("save_candidate", reason="The group")["outcome"], "done")

    def test_a_table_both_scenes_hold_is_moved_into_the_group_s_new_file_and_the_save_takes_it(self):
        # Both scenes of this original end with the same table of numbers. Moved into the group's new file it is
        # literal data in a file the original does not have: the save holds that file against the group's files
        # in the original, which held as much, and takes it (without that it is refused as stored data).
        for name in self.SCENES:
            (self.root / name).write_text((self.root / name).read_text() + authoring_tests.TABLE)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "A table in both scenes")
        self.head = self.git("rev-parse", "HEAD")
        first = self.frozen({"passages-1": {"implement": ["share_table"]}})
        found = self.find()
        self.assertEqual([(group["id"], group["files"], group["file"]) for group in found["groups"]],
                         [("passages-1", self.SCENES, self.NEW)])
        self.assertEqual(product_shared.sources(film.read_state(self.config)), {self.NEW: self.SCENES})
        self.assertEqual(self.call("run_agent", role="implement", passages="passages-1")["outcome"], "completed")
        saved = self.call("save_candidate", reason="The table both scenes held, moved into one file")
        self.assertEqual(saved["outcome"], "done", saved)
        held = self.files(saved["candidate_id"])
        self.assertEqual(held[self.NEW], authoring_tests.TABLE)
        self.assertTrue(product_drafts.embedded(held[self.NEW].encode()))  # (mostly literal data, and more than a job takes)
        self.assertEqual([held[name].count(authoring_tests.TABLE) for name in self.SCENES], [0, 0])
        self.assertNotEqual(saved["candidate_id"], first)
        self.assertEqual(self.call("compare_product", tier="probe")["outcome"], "identical")

    def test_the_settle_ends_the_layer_and_the_shared_file_is_the_host_s_from_then_on(self):
        self.frozen({"passages-1": {"implement": ["share"]}, "unit-scene-b": {"implement": ["note_shared"]},
                     "unit-scene-a": {"implement": ["note_shared"]}}, max_attempts=12)
        self.find()
        self.call("run_agent", role="implement", passages="passages-1")
        second = self.call("save_candidate", reason="The group")["candidate_id"]
        settled = self.call(product_shared.SETTLE, reason="The end of the layer")
        self.assertEqual((settled["outcome"], settled["kept"], settled["unchanged"]), ("done", ["passages-1"], []))
        self.assertEqual(settled["ties"], [{"group": "passages-1", "unit": "unit-scene-b", "needs": "unit-scene-a"}])
        self.assertEqual(settled["candidate"], second)
        # What each unit of the group holds now, the host with the shared file: what it may hold from here on.
        archive = self.directory / "candidates" / second
        sizes = product_drafts.unit_information(
            archive, stages.generated_files(archive), {"unit-scene-a": ["src/scene_a.c"], "unit-scene-b": ["src/scene_b.c"]},
            {self.NEW: "unit-scene-a"})
        self.assertEqual(settled["base"], {"unit-scene-a": sizes["unit-scene-a"], "unit-scene-b": sizes["unit-scene-b"]})
        self.assertLess(settled["tokens"]["after"], settled["tokens"]["before"])
        self.assertEqual(settled["group_tokens"], {"passages-1": settled["tokens"]})
        self.assertIn(product_shared.SETTLED_EVENT, self.codes())
        record = json.loads((self.directory / "product" / product_shared.RECORD).read_text())
        self.assertEqual((record["settled"]["kept"], record["groups"][0]["id"]), (["passages-1"], "passages-1"))
        # Settled: the group is no call's any more, and a second settle is refused.
        refused = self.call("run_agent", role="implement", passages="passages-1")
        self.assertEqual(refused["outcome"], "blocked", refused)
        again = self.call(product_shared.SETTLE, reason="Once more")
        self.assertEqual((again["outcome"], again["reason"]), ("blocked", "The job's layer of repeated passages is settled already"))
        # The shared file is the host's: the other unit's call may not change it, the host's may.
        self.call("run_agent", role="implement", capabilities=["unit-scene-b"])
        saved = self.call("save_candidate", reason="A change", restore_drafts=True)
        self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_other_unit"]))
        self.assertEqual(self.rejection(saved)["categories"], {"product_other_unit": [self.NEW]})
        # Both are told of it: the file, the unit it counts for and the units whose files use it. It is one of the
        # host's files, and none of the other unit's.
        between = [{"file": self.NEW, "unit": "unit-scene-a", "units": ["unit-scene-a", "unit-scene-b"]}]
        told = self.seen("unit-scene-b", "implement", 1)["product"]["unit"]
        self.assertEqual((told["files"], told["shared"]), (["src/scene_b.c"], between))
        self.call("run_agent", role="implement", capabilities=["unit-scene-a"])
        told = self.seen("unit-scene-a", "implement", 1)["product"]["unit"]
        self.assertEqual((told["files"], told["shared"]), (["src/scene_a.c", self.NEW], between))
        for words in ("unit.shared, where it is there, lists the files into which the job moved passages",
                      "one that counts for another unit is to be left as it is (a change of it is refused as product_other_unit)"):
            self.assertIn(words, prompts.text("author.product.feedback"))
        third = self.call("save_candidate", reason="The host, with the shared file")
        self.assertEqual(third["outcome"], "done", third)
        self.assertTrue(self.files(third["candidate_id"])[self.NEW].endswith("/* looked again */\n"))
        # And the first candidate's files, which hold in each scene what the group moved out, are taken again:
        # what a unit may hold was raised where it holds more now, and never lowered.
        back = self.call("revert_product_changes", reason="Back to the original's", unit="passages-1",
                         files=[*self.SCENES, self.NEW], candidate_id="candidate-1")
        self.assertEqual((back["outcome"], back["files"]), ("done", [*self.SCENES, self.NEW]))
        self.assertEqual(self.files(back["candidate_id"]), self.files("candidate-1"))


if __name__ == "__main__":
    unittest.main()
