# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Rules of a product job's pages that no test held: each could be taken out of the code with every other
test passing. A product job is a job whose manifest declares a product (what its commands render is its
contract); test_product_page, test_public_view and test_run_flow hold the rest of what its pages are given.

What is held here:

- the run's job decides what the run is: a job without a product drops the card its review's receipt asked
  for (run_dashboard.run_view), and a step of such a job says nothing that only a product job's step says
  (run_flow.job_steps, and the same rule where a trajectory makes its steps: trajectory._steps);
- a command's row has an id of the contract's shape and one of the three tiers or none
  (run_dashboard._product_commands), and a path with a part named ``.git`` is no path of the tree
  (run_dashboard._tree_path);
- the public view of a product block is bounded (public_view._public_product): sixteen commands, eight outputs
  of a command, three hundred characters of a path, and a build step keeps the network only where the block
  says exactly true;
- what a step of a product job's own tool says of its tier, its match, its unit and its commands' statuses
  is an enum (run_flow._product_facts), and of a product run's milestones "Contract submitted" is reached by a
  job and "Reference frozen" by the freeze's checkpoint.

The records are written by hand, with the helpers and in the shapes of test_product_page and test_run_flow."""
import json
from pathlib import Path
import tempfile
import time
import unittest

from nanolize import job_tools, product_contract, public_view, run_dashboard as rd, run_flow, trajectory
from test_product_page import (CONFIG, OUTSIDE, PRIVATE, PRODUCT, PRODUCT_TITLES, SECRET_ARG, call, compared, job_directory,
                               product_job, write)
from test_run_flow import CONTROLLER, FIXED, flow, job, op, session, view as flow_view

ORDINARY_MILESTONES = ["Repository mapped", "Scope submitted", "Contract sealed", "First candidate", "Behavior accepted", "Delivered"]
# What a call of an ordinary job's tool may hold under the names a product job's step counts or says: none of
# them is a fact of such a step.
PRODUCT_LIKE = {"commands": ["film-small", "film"], "units": ["unit-scene-a", "unit-scene-b", "unit-shared-1"], "files": 1, "tier": "full",
                "match": "exact", "segments": ["seg-0"], "steps": [1, 2], "different": [], "reverted": 0}
# Values that are no enum: a path, words, an empty text, and values of other types.
NO_ENUMS = (OUTSIDE, "s3cr3t value", "two words", "", 7, True, ["full"], {"tier": "full"}, None)


class CommandRowTests(unittest.TestCase):
    """A command's row of a comparison or of a delivery (run_dashboard._product_commands), and a path of the
    tree as a record spells it (run_dashboard._tree_path)."""

    def rows(self, command, delivered):
        return rd._product_commands([{"tier": "full", "status": "identical", "seconds": 3.5, **command}], delivered=delivered)

    def test_a_row_is_of_a_command_whose_id_has_the_contracts_shape(self):
        # Before: no test gave a row an id of another shape, so the check could go, and an id that is a path and
        # an argument reached the page's data as the record held it.
        self.assertEqual(rd.COMMAND_ID.pattern, product_contract._ID.pattern)
        for delivered in (False, True):
            for name in ("film", "film-384", "0", "f" * 40):
                self.assertEqual([row["id"] for row in self.rows({"id": name}, delivered)], [name])
            for name in (OUTSIDE, "/abs/render " + SECRET_ARG, "Film", "film small", "film_small", "film.mp4", "../film", "", "-film",
                         "f" * 41, "film\n", 7, None, True, ["film"], {"id": "film"}):
                self.assertEqual(self.rows({"id": name}, delivered), [], repr(name))
            self.assertEqual(self.rows({}, delivered), [], "a row that names no command")
        # A row of another shape is left out and the rows around it stay.
        mixed = [{"id": "film-small", "tier": "probe", "status": "identical"}, {"id": "/abs/render " + SECRET_ARG, "tier": "full", "status": "different"},
                 {"id": "film", "tier": "full", "status": "different"}]
        self.assertEqual([(row["id"], row["status"]) for row in rd._product_commands(mixed)], [("film-small", "identical"), ("film", "different")])
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(rd._product_commands(mixed)), word)

    def test_a_rows_tier_is_one_of_the_three_or_none(self):
        # Before: a tier outside the three (a path, another word) reached the page's data as the record held it.
        self.assertEqual(rd.ROW_TIERS, ("probe", "full", "hidden"))
        for delivered in (False, True):
            for tier in rd.ROW_TIERS:
                self.assertEqual(self.rows({"id": "film", "tier": tier}, delivered)[0]["tier"], tier)
            for tier in ("/abs/tier", OUTSIDE, "FULL", "segment", "", 7, True, ["full"], {"tier": "full"}, None):
                row = self.rows({"id": "film", "tier": tier}, delivered)[0]
                self.assertIsNone(row["tier"], repr(tier))
                self.assertEqual((row["id"], row["status"]), ("film", "identical"), "the row stays, without a tier")
                self.assertNotIn("/", json.dumps(row), repr(tier))

    def test_a_row_whose_tier_is_not_known_says_no_number(self):
        # Before: only a row that said "hidden" was kept quiet, so a hidden command's row that lost its tier (or
        # named another) was shown like a declared command's, with its seconds, its picture and its counts.
        loud = {"id": "hidden-1", "status": "identical", "bytes_equal": True, "seconds": 12.5, "frames": 4321, "audio_units": 8765,
                "picture": "640x360", "outputs": 2}
        for delivered in (False, True):
            quiet = {"bytes_equal": None, "seconds": None, **({"frames": None, "audio_units": None, "picture": None, "outputs": None} if delivered else {})}
            for tier in ("hidden", None, "", "Hidden", "segment", "/abs/tier", 7, ["full"]):
                row = rd._product_commands([{**loud, "tier": tier}], delivered=delivered)[0]
                self.assertEqual(row, {"id": "hidden-1", "tier": "hidden" if tier == "hidden" else None, "status": "identical", **quiet}, repr(tier))
            missing = dict(loud)
            self.assertEqual(rd._product_commands([missing], delivered=delivered)[0],
                             {"id": "hidden-1", "tier": None, "status": "identical", **quiet})
            # A row that says it is a probe's or a full command's shows what its record holds.
            for tier in rd.PRODUCT_TIERS:
                row = rd._product_commands([{**loud, "tier": tier}], delivered=delivered)[0]
                self.assertEqual((row["bytes_equal"], row["seconds"]), (True, 12.5), tier)
                if delivered:
                    self.assertEqual([row[key] for key in ("frames", "audio_units", "picture", "outputs")], [4321, 8765, "640x360", 2])

    def test_a_path_with_a_part_named_git_is_no_path_of_the_tree(self):
        # Before: only a path that leaves the tree was tried, so Git's store could be named as a directory of it.
        for path in (".git", ".git/objects/x", "a/.git/config", "a/b/.git", ".git/"):
            self.assertIsNone(rd._tree_path(path), path)
        # In any case, as the contract refuses it: where a file system does not tell the cases apart it is the same store.
        for path in (".GIT", ".GIT/objects/x", "a/.Git/config", "a/b/.giT", ".Git/"):
            self.assertIsNone(rd._tree_path(path), path)
        block = {"kind": "video", "commands": [{"id": "film", "tier": "full", "outputs": [
            "out/film.mp4", ".git/x", ".GIT/objects/x", "a/.Git/config", "a/b/.giT", ".gitignore", "a/x.GIT/y"]}]}
        self.assertEqual(public_view._public_product(block)["commands"][0]["outputs"], ["out/film.mp4", ".gitignore", "a/x.GIT/y"])
        # Only a part that is that name: a file or a directory whose name starts or ends so is the tree's.
        for path in (".gitignore", "a/.gitignore", ".github/workflows", "a/x.git/y", "git/hooks", "backend/old"):
            self.assertEqual(rd._tree_path(path), path)


class OrdinaryJobTests(unittest.TestCase):
    """The whole view of a run (run_dashboard.run_view) whose review's receipt says ``product`` and whose job
    has none: the job decides what the run is."""

    RUN, REVIEW, JOB = "1" * 32, "a" * 32, "b" * 32
    ORDINARY = {"strategy": {"name": "controller"}, "selection": {"excluded": ["extra"], "retain_percent": 50},
                "manifest": {"capabilities": [{"id": "core", "label": "Core"}, {"id": "extra", "label": "Extra"}]}}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = (Path(tmp.name) / "state").resolve()
        rd._CACHE.clear()
        write(self.state / "runs" / self.RUN / "run.json", {
            "schema_version": 1, "run_id": self.RUN, "project": "film", "created_at": "2026-12-14T10:00:00+00:00", "review_id": self.REVIEW,
            "linked_epoch": None, "language": "en", "events": [],
            "stages": {"discover": {"status": "done"}, "scope": {"status": "active"}}})
        self.review = self.state / "reviews" / self.REVIEW
        write(self.review / "owner.json", {"owner_profile": "owner", "execution_state_root": str(self.state / "jobs")})

    def receipt(self, product):
        write(self.review / "receipt.json", {"status": "ready", "url": "http://127.0.0.1:9", "public": False, "product": product})

    def ordinary_job(self):
        lines = [session(1), op(2, "create_workspace", "created"),
                 op(3, "compare_behavior", "checks_passed", params={"unit": "unit-scene-a"}, result={"scope": "full", **PRODUCT_LIKE})]
        directory = job_directory(self.state / "scratch", {"owner_profile": "owner", "created_epoch": time.time() + 5, **self.ORDINARY}, lines,
                                  units=None, sealed=None, segments=None)
        target = self.state / "jobs" / "jobs" / self.JOB
        target.parent.mkdir(parents=True, exist_ok=True)
        directory.rename(target)

    def view(self):
        return rd.run_view(self.state, self.RUN, job_status=lambda *_: {"job_id": self.JOB, **job("running", ("queued", "preparing", "verifying"))})

    def test_a_job_without_a_product_drops_the_card_its_reviews_receipt_asked_for(self):
        # Before: no test gave a job without a product a receipt that says ``product``, so the one line that drops
        # the card could go: the run then kept the product's stage titles and its milestone "Renders the same".
        self.receipt(PRODUCT)
        before = rd.run_view(self.state, self.RUN)
        # (The receipt alone titles the run a product run: this is the card the job is to drop.)
        self.assertEqual(([command["id"] for command in before["product"]["contract"]["commands"]], before["job"]),
                         (["film-small", "film"], None))
        self.assertEqual([stage["title"] for stage in before["model"]["stages"]], PRODUCT_TITLES)
        self.ordinary_job()
        for said in (PRODUCT, True, {"kind": "video"}):
            self.receipt(said)
            view = self.view()
            self.assertNotIn("product", view)
            self.assertEqual(view["job"]["job_id"], self.JOB)
            self.assertIs(view["model"]["stages"], rd.STAGES)
            self.assertEqual([item["title"] for item in view["flow"]["milestones"]], ORDINARY_MILESTONES)
            self.assertEqual(view["selection"]["excluded"], [{"id": "extra", "label": "Extra"}])
            self.assertFalse([step for step in view["flow"]["steps"] if "named" in step or "product" in step])
            # Its steps say what an ordinary job's steps say, whatever its results hold.
            self.assertEqual([step["detail"] for step in view["flow"]["steps"] if step.get("tool") == "compare_behavior"], [{"scope": "full"}])
            text = json.dumps(view)
            for word in ("product", "Renders the same", "Contract submitted", "film-small", *PRIVATE):
                self.assertNotIn(word, text, word)


class PublicProductBoundsTests(unittest.TestCase):
    """The bounds of the public view of a product block (public_view._public_product), of which the contract
    card of a run's page is made too (run_dashboard._product_contract)."""

    def command(self, name, **extra):
        return {"id": name, "tier": "full", "argv": ["./render.sh", name], "outputs": ["out/%s.mp4" % name], "gpus": 0, "timeout": 600, **extra}

    def test_at_most_sixteen_commands_are_shown(self):
        # Before: no block of a test had more commands than a manifest may declare.
        self.assertEqual((public_view.MAX_PRODUCT_COMMANDS, product_contract.MAX_COMMANDS), (16, 16))
        block = {"kind": "video", "commands": [self.command("c%d" % number) for number in range(20)]}
        first = ["c%d" % number for number in range(16)]
        self.assertEqual([command["id"] for command in public_view._public_product(block)["commands"]], first)
        self.assertEqual([command["id"] for command in rd._product_contract(block)["commands"]], first)
        # (Sixteen, as many as a manifest may declare, are all shown.)
        self.assertEqual(len(public_view._public_product({**block, "commands": block["commands"][:16]})["commands"]), 16)

    def test_at_most_eight_outputs_of_a_command_are_shown(self):
        self.assertEqual((public_view.MAX_PRODUCT_OUTPUTS, product_contract.MAX_OUTPUTS), (8, 8))
        outputs = ["out/part-%d.mp4" % number for number in range(10)]
        block = {"kind": "video", "commands": [self.command("film", outputs=outputs)]}
        self.assertEqual(public_view._public_product(block)["commands"][0]["outputs"], outputs[:8])
        self.assertEqual(rd._product_contract(block)["commands"][0]["outputs"], outputs[:8])
        self.assertEqual(public_view._public_product({"commands": [self.command("film", outputs=outputs[:8])]})["commands"][0]["outputs"], outputs[:8])

    def test_an_output_path_of_more_than_three_hundred_characters_is_not_shown(self):
        fits, long = "out/" + "x" * 292 + ".mp4", "out/" + "x" * 293 + ".mp4"
        self.assertEqual((len(fits), len(long)), (300, 301))
        block = {"kind": "video", "commands": [self.command("film", outputs=[long, fits, "out/film.mp4", "out/" + "y" * 2000])]}
        self.assertEqual(public_view._public_product(block)["commands"][0]["outputs"], [fits, "out/film.mp4"])
        self.assertEqual(rd._product_contract(block)["commands"][0]["outputs"], [fits, "out/film.mp4"])

    def test_a_build_step_keeps_the_network_only_where_the_block_says_true(self):
        # Before: every build step of a test said true or nothing, so "exactly true" could become "anything that
        # is not empty" and a step whose ``network`` holds another value was counted as one that keeps it.
        said = (True, "true", "yes", "false", 1, 1.0, ["network"], {"allowed": True}, False, None, 0, "")
        steps = [{"argv": ["make"], "network": value} for value in said] + [{"argv": ["true"]}, "make"]
        shown = public_view._public_product({"kind": "video", "commands": [], "build": steps})
        self.assertEqual((shown["build_steps"], shown["build_network"]), (14, 1))
        self.assertEqual(public_view._public_product({"build": [{"network": True}, {"network": True}, {"network": 1}]})["build_network"], 2)
        card = rd._product_contract({"commands": [self.command("film")], "build": steps})
        self.assertEqual((card["build_steps"], card["build_network"]), (14, 1))


class StepFactsTests(unittest.TestCase):
    """What a step says of a call of a product job's own tool (run_flow._product_facts), and that a step of a
    job without a product says none of it."""

    def test_the_tier_the_match_and_the_unit_of_a_step_are_enums(self):
        # Before: every tier, match and unit of a test was one, so the check could go, and a path or a sentence
        # under one of the three names reached the step as the record held it.
        facts = run_flow._product_facts
        self.assertEqual(facts("compare_product", {"tier": "probe"}, {"tier": "full", "match": "tolerance"}), {"tier": "full", "match": "tolerance"})
        self.assertEqual(facts("revert_product_changes", {"unit": "unit-scene-a"}, {}), {"unit": "unit-scene-a"})
        for odd in NO_ENUMS:
            self.assertEqual(facts("compare_product", {"tier": odd, "unit": odd}, {"tier": odd, "match": odd}), {}, repr(odd))
        # A result's tier that is none leaves the tier the call was asked for.
        self.assertEqual(facts("compare_product", {"tier": "probe"}, {"tier": OUTSIDE, "match": "s3cr3t value"}), {"tier": "probe"})

    def test_a_commands_status_in_a_comparisons_step_is_an_enum(self):
        # Before: every status of a test was one, so a status that is a sentence was counted under its own words.
        facts = run_flow._product_facts
        commands = [{"id": "film-small", "status": "identical"}, {"id": "film", "status": "s3cr3t value"}, {"id": "a", "status": OUTSIDE},
                    {"id": "b", "status": "identical"}, {"id": "c", "status": "different"}, {"id": "d", "status": 7}, {"id": "e"}, "film"]
        self.assertEqual(facts("compare_product", {}, {"commands": commands}), {"commands": 8, "statuses": {"identical": 2, "different": 1}})
        self.assertEqual(facts("compare_product", {}, {"commands": [{"id": "film", "status": OUTSIDE}]}), {"commands": 1})

    def test_the_step_of_a_comparison_whose_record_is_odd_says_counts_and_enums_alone(self):
        # The same through the flow of a product job: the step the page is given.
        said = compared(OUTSIDE, "candidate-2", "different", [("film", "s3cr3t value", False), ("film-small", "identical", True)], match="two words")
        lines = [session(1), call(2, "compare_product", "different", candidate="candidate-2", params={"tier": "two words"}, result=said),
                 call(3, "revert_product_changes", params={"unit": OUTSIDE, "files": ["scene_a/main.c"]})]
        shown = flow_view(job("running", ("queued", "preparing", "product_compare")))
        shown["product"] = {"kind": "video", "held": False}
        shown["model"] = rd.stage_model(shown)
        with product_job():
            steps = {step["id"]: step for step in run_flow.build(shown, lines, CONFIG)["steps"] if step.get("id")}
        self.assertEqual(steps["op-2"]["detail"], {"commands": 2, "statuses": {"identical": 1}})
        self.assertEqual(steps["op-3"]["detail"], {"files": 1})
        for word in (*PRIVATE, "s3cr3t", "two words"):
            self.assertNotIn(word, json.dumps(steps), word)

    def test_the_step_of_a_comparison_that_ended_within_the_bounds_says_so_and_is_one_that_passed(self):
        # Before: the flow knew a comparison that ended identical or within tolerance as one that passed. One of a job
        # that compares visually, ended within the bounds, was a step of no tone: neither passed nor failed.
        said = compared("probe", "candidate-2", "within_bounds", [("film-small", "within_bounds", False)], match="visual")
        lines = [session(1), call(2, "compare_product", "within_bounds", candidate="candidate-2", params={"tier": "probe"}, result=said)]
        shown = flow_view(job("running", ("queued", "preparing", "product_compare")))
        shown["product"] = {"kind": "video", "held": False}
        shown["model"] = rd.stage_model(shown)
        with product_job():
            steps = {step["id"]: step for step in run_flow.build(shown, lines, CONFIG)["steps"] if step.get("id")}
        self.assertEqual((steps["op-2"]["outcome"], steps["op-2"]["tone"], steps["op-2"]["detail"]),
                         ("within_bounds", "good", {"tier": "probe", "match": "visual", "commands": 1, "statuses": {"within_bounds": 1}}))
        self.assertEqual([run_flow.tone(outcome) for outcome in ("identical", "within_tolerance", "within_bounds", "different", "not_built")],
                         ["good", "good", "good", "bad", "bad"])
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(steps), word)

    # Two calls of a job without a product whose records hold fields under a product job's names.
    ORDINARY_LINES = [session(1), op(2, "compare_behavior", "checks_passed", params={"unit": "unit-scene-a", "tier": "probe"},
                                     result={"scope": "full", **PRODUCT_LIKE}),
                      op(3, "run_checks", "passed", params={"unit": "unit-scene-a"}, result=dict(PRODUCT_LIKE))]

    def test_a_step_of_a_job_without_a_product_says_nothing_a_product_jobs_step_says(self):
        # Before: no call of an ordinary job in a test held a field of these names, so the condition that gives the
        # product's facts to a product job's own tools alone could go: a comparison of behavior then said
        # commands, units, files and a tier.
        for name, config in (("controller", CONTROLLER), ("fixed", FIXED)):
            steps = {step["id"]: step for step in flow(job("running", ("queued", "verifying")), self.ORDINARY_LINES, config)["steps"] if step.get("id")}
            self.assertEqual((steps["op-2"]["tool"], steps["op-2"]["detail"]), ("compare_behavior", {"scope": "full"}), name)
            self.assertEqual((steps["op-3"]["tool"], steps["op-3"]["detail"]), ("run_checks", {}), name)
        # The same fields of a product job's own tool are its step's facts: the names are a product job's.
        self.assertEqual(run_flow._product_facts("compare_product", {}, PRODUCT_LIKE),
                         {"commands": 2, "units": 3, "files": 1, "segments": 1, "steps": 2, "different": 0, "reverted": 0, "tier": "full", "match": "exact"})
        self.assertNotIn("compare_behavior", run_flow.PRODUCT_TOOLS)

    def test_a_trajectory_says_of_such_a_step_what_the_flow_says(self):
        # A job's trajectory makes its steps' details by the same rule, in its own code (trajectory._steps): the
        # facts of a product job's own tools are given to those tools alone there too.
        for name, config in (("controller", CONTROLLER), ("fixed", FIXED)):
            with tempfile.TemporaryDirectory() as base:
                directory = job_directory(base, config, self.ORDINARY_LINES, units=None, sealed=None, segments=None)
                for reader in ("public", "owner"):
                    steps = {step["id"]: step["detail"] for step in trajectory._steps(directory, config, job_tools.read_journal(directory), "running", reader)
                             if step.get("kind") == "call"}
                    self.assertEqual(steps, {"op-2": {"scope": "full"}, "op-3": {}}, (name, reader))


class MilestoneTests(unittest.TestCase):
    """The milestones of a product run that say how far its contract is (run_flow._milestones): submitted and frozen."""

    def reached(self, record, progress=None):
        shown = flow_view(record, progress=progress)
        shown["product"] = {"kind": "video", "held": False}
        shown["model"] = rd.stage_model(shown)
        with product_job():
            built = run_flow.build(shown, [session(1)] if record else [], CONFIG if record else {})
        return {item["title"]: item["reached"] for item in built["milestones"]}

    def test_the_contract_is_submitted_once_the_run_has_a_job(self):
        # Before: the milestones of a product run were read only of a run that has a job, so "reached" could be
        # said always: a run whose contract waits for its review then said it was submitted.
        before = self.reached(None)
        self.assertEqual((before["Product found"], before["Contract submitted"]), (True, False))
        self.assertTrue(self.reached(job("queued", ("queued",)))["Contract submitted"])

    def test_the_reference_is_frozen_once_the_freeze_has_its_checkpoint(self):
        # Before: nothing read this milestone's state, so it could be said reached of a job that renders the original.
        rendering = job("running", ("queued", "preparing", "product_reference"))
        self.assertEqual(self.reached(None)["Reference frozen"], False)
        self.assertEqual(self.reached(rendering)["Reference frozen"], False)
        self.assertEqual(self.reached(rendering, {"freeze": {"worktree": True, "checkpoint": None}})["Reference frozen"], False)
        frozen = self.reached(rendering, {"freeze": {"worktree": True, "checkpoint": {"phase": "frozen", "attempt": 0}}})
        self.assertEqual((frozen["Contract submitted"], frozen["Reference frozen"], frozen["First candidate"]), (True, True, False))


if __name__ == "__main__":
    unittest.main()
