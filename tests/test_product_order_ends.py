# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two places where the order of a product job went round without an end, one where it said nothing, and one
where a group of repeated passages took its units' reductions with it.

The order (strategies.product) on the model of a job that tests/test_product_strategy.py drives it against
(Job) and on the model's visual twin of tests/test_product_fit.py (AsDelivered, whose delivery reads the
evidence with the order's own reader):

- the delivery. Where the layers pass at the quick command and the delivered commands differ, the units are
  taken one at a time at the delivered size, and what that leaves was compared by the delivered commands
  alone. The quick command renders it for the first time when the delivery asks for its comparison; where it
  differs there, the newest change that is left is put back, and so on until both hold on the same files.
  Before, the job waited for its owner there, and waited again after every resume;
- the step that counts what the original runs. One that did not end (its worker died in it, it was stopped,
  it raised) is not taken again: before, every new session took it again, without a bound, before any author
  was called;
- the same step where the job's clock does not hold it: it is asked to render nothing and to say so, where the
  order left it out before without a line of the journal or an event;
- the layer of repeated passages in a job with a quick command. What the groups left is compared by the
  delivered commands before any unit is worked on, and a group whose change shows only there is put back
  then. Before, it was found after the last unit, and every unit of the group lost its own reduction with it:
  their files no longer built without the group's.
"""
import contextlib
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import test_product_fit as fit
import test_product_strategy as model
from nanolize import execution, job_tools, product_contract, product_result, product_runs, strategies
from nanolize.job_tools import freeze, product as reference, product_steps
from nanolize.strategies import product

ORIGINAL = model.ORIGINAL


def changed(files, name):
    return files[name] != ORIGINAL[name]


def every(files):
    return all(changed(files, name) for names in model.UNITS.values() for name in names)


def cancels(files, tier, hidden=True):
    """Which files render the product where the changes of unit-a and unit-b cancel in the frames the quick command
    renders (it shows neither or both) and the delivered command shows unit-b's."""
    a, b = changed(files, "a.c"), changed(files, "b.c")
    return a == b if tier == "probe" else not b


class Film(model.Job):
    """A job in which a file that uses a group's new file does not build without it, at either size: what a unit's
    author made of such a file goes when the group's change goes."""

    def renders(self, files, tier, hidden=True):
        for group in model.GROUPS.values():
            if group["file"] not in files and any(" shared" in files.get(name, "") for name in group["files"]):
                return False
        return super().renders(files, tier, hidden)


def shares_large(files, group):
    """A group's author whose new file alters only what the delivered size shows."""
    return {**model.shares(files, group), model.GROUPS[group]["file"]: "what they repeat LARGE"}


class TwoSizes(fit.AsDelivered):
    """A job that compares visually, whose pictures use another share of a bound at the quick command than at the
    delivered one: ``rule(tier, files)`` gives the share."""

    def __init__(self, *args, rule, **kwargs):
        super().__init__(*args, **kwargs)
        self.rule = rule

    def compare_product(self, tier, hidden=True):
        name, share = "film-small" if tier == "probe" else "film", self.rule(tier, self.candidates[self.current])
        status = "identical" if share == 0 else "within_bounds" if share <= 1 else "different"
        return {"outcome": status, "tier": tier, "match": "visual",
                "commands": [{"id": name, "tier": tier, "status": status, **({"share": share, "worst": "mean_pixel"} if share else {})}]}


def cancelling(tier, files):
    """The share of a bound: the quick command reads the changes of unit-a and unit-b together as 0.5 and unit-a's
    alone as 1.2; the delivered one reads unit-a's as 0.3 and unit-b's as 0.9 more."""
    a, b = changed(files, "a.c"), changed(files, "b.c")
    if tier == "probe":
        return 0.5 if a and b else 1.2 if a else 0.4 if b else 0
    return (0.3 if a else 0) + (0.9 if b else 0)


# What the order does after the second layer's authors where the quick command holds on all the changes, the
# delivered one does not, and the quick one does not hold on what the delivered size left.
AFTER = [
    "compare_product:probe",                              # the layer: the quick command renders the product
    "compare_product:full",                               # the delivered one does not
    "revert_product_changes",                             # the first candidate's files, which rendered it
    "revert_product_changes", "compare_product:full",     # unit-driver
    "revert_product_changes", "compare_product:full",     # unit-a
    "revert_product_changes", "compare_product:full",     # unit-b: differs, no repair at this size
    "revert_product_changes",
    "revert_product_changes", "compare_product:full",     # unit-c
    "compare_product:probe",                              # what is left, by the quick command for the first time: differs
    "revert_product_changes",                             # the newest change that is left goes: unit-c's
    "compare_product:probe",                              # unit-driver's and unit-a's: differs
    "revert_product_changes",                             # unit-a's goes
    "deliver"]                                            # unit-driver's alone: both commands rendered these files


class Played(unittest.TestCase):
    tools, delivered, reduced, until, paused = (model.Order.tools, model.Order.delivered, model.Order.reduced,
                                                model.Order.until, model.Order.paused)

    def play(self, job, **more):
        item = patch.object(product, "saved", getattr(job, "saved", product.saved))
        item.start()
        self.addCleanup(item.stop)
        return model.Order.play(self, job, **more)

    def after(self):
        return self.tools()[self.tools().index("run_parallel_agents") + 1:]


class DeliveryTests(Played):
    def jobs(self):
        exact = model.Job(strict=True)  # (its delivery reads the quick command's evidence too)
        exact.renders = cancels
        visual = TwoSizes(authors={"unit-a": fit.reduced("a", 0.3, drop=1), "unit-b": fit.reduced("b", 0.3, drop=2)},
                          rule=cancelling)
        return {"exact": exact, "visual": visual}

    def test_a_quick_command_that_differs_on_what_the_delivered_size_left_puts_changes_back_until_both_hold(self):
        for match, job in self.jobs().items():
            with self.subTest(match=match):
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertEqual(self.after(), AFTER)
                self.assertEqual(self.reduced(), ["unit-driver"])
                self.assertNotIn("run_agent:repair", self.tools())  # no author is asked, as at the delivered size
                # The delivery is the one the order means, and what it reads holds at both sizes on the files it delivers.
                self.assertEqual((job.history[-1]["params"]["require"], job.history[-1]["result"]["outcome"]),
                                 ("succeeded", "succeeded"))
                self.assertEqual(job.current, job.delivered)
                for tier in ("probe", "full"):
                    self.assertIn(job.evidence(tier)["outcome"], product.GOOD, tier)
                # What was put back names the unit, and is put back to the candidate its change stood on.
                back = [line for line in job.history if line["tool"] == "revert_product_changes"][-2:]
                self.assertEqual([line["params"]["unit"] for line in back], ["unit-c", "unit-a"])
                self.assertEqual([line["params"]["files"] for line in back], [["c.c"], ["a.c"]])
                for line in back:
                    self.assertIn("The quick command's product differs on what the delivered size left", line["params"]["reason"])

    def test_a_worker_that_dies_after_every_step_finds_the_same_steps(self):
        for match, job in self.jobs().items():
            with self.subTest(match=match):
                self.assertEqual(self.play(job, resume_each=True), strategies.DONE)
                self.assertEqual(self.after(), AFTER)
                self.assertEqual(self.reduced(), ["unit-driver"])

    def test_the_rounds_cost_one_comparison_of_the_quick_command_each_and_no_more_than_the_changes_that_were_left(self):
        # Whatever the quick command answers on what is left, the stage ends: the delivered commands are compared once
        # on all the changes and once for each changed unit (unit-b's alters what they show), the quick one at most
        # once for each change that was left, and where it holds on none of them the job delivers the first
        # candidate's files.
        together = [[unit for layer in model.LAYERS for unit in layer]]  # one layer: no unit's change was rendered alone
        for name, layers, quick, rounds, kept in (
                ("on none of them", together, lambda files: every(files) or files == {key: ORIGINAL[key] for key in files}, 3, []),
                ("at once", model.LAYERS, lambda files: True, 1, ["unit-driver", "unit-a", "unit-c"]),
                ("without unit-c's", model.LAYERS, lambda files: every(files) or not changed(files, "c.c"), 2,
                 ["unit-driver", "unit-a"])):
            with self.subTest(quick=name):
                job = model.Job(strict=True, layers=layers)
                job.renders = lambda files, tier, hidden=True, quick=quick: (quick(files) if tier == "probe"
                                                                             else not changed(files, "b.c"))
                self.assertEqual(self.play(job), strategies.DONE)
                steps = self.after()
                stage = steps[steps.index("compare_product:full"):]
                self.assertEqual(stage.count("compare_product:full"), 1 + 4)
                self.assertEqual(stage.count("compare_product:probe"), rounds)
                self.assertLessEqual(rounds, 3)  # unit-driver's, unit-a's and unit-c's changes hold at the delivered size
                self.assertEqual(self.reduced(), kept)
                self.assertEqual(job.history[-1]["result"]["outcome"], "succeeded")
                for tier in ("probe", "full"):
                    self.assertEqual(job.evidence(tier)["outcome"], "identical", tier)

    def test_files_of_which_the_journal_holds_both_answers_are_no_change_s_fault_and_the_job_waits(self):
        # The quick command held on what was left once unit-c's change was put back, and the delivery of those files
        # was refused. A session elsewhere (the delivery reads no evidence of the first place) compares the same
        # files by the quick command once more, and there it does not find the product. That is no verdict on a
        # change: nothing more is put back, the comparison is asked once in the session, and the job waits.
        job = model.Job(strict=True, refuse={"deliver"})
        job.renders = lambda files, tier, hidden=True: (every(files) or not changed(files, "c.c") if tier == "probe"
                                                        else not changed(files, "b.c"))
        self.paused(self.play(job), "The step deliver of the product job is refused where it stands")
        self.assertEqual(self.held(job), ["unit-driver", "unit-a"])
        reverts = self.tools().count("revert_product_changes")
        job.refuse = set()
        job.resume(place="node-b")
        job.renders = lambda files, tier, hidden=True: not changed(files, "a.c" if tier == "probe" else "b.c")
        self.paused(self.play(job), "would take the step compare_product again")
        self.assertEqual(self.tools()[-1], "compare_product:probe")
        self.assertEqual(self.tools().count("revert_product_changes"), reverts)
        self.assertIsNone(job.delivered)
        self.assertEqual(self.held(job), ["unit-driver", "unit-a"])
        probes = [line["result"]["outcome"] for line in job.history if line["tool"] == "compare_product"
                  and line["params"]["tier"] == "probe" and job.candidates[line["candidate"]] == job.candidates[job.current]]
        self.assertEqual(probes, ["identical", "different"])
        self.assertFalse(product._refuted(job.state(), "probe", job.current))
        # The next session asks once more, and where the quick command finds the product there, the job delivers.
        job.resume(place="node-c")
        job.renders = lambda files, tier, hidden=True: tier == "probe" or not changed(files, "b.c")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a"])

    def held(self, job):
        files = job.candidates[job.current]
        return [unit for unit, names in model.UNITS.items() if any(files[name] != ORIGINAL[name] for name in names)]

    def test_what_refutes_files_is_a_comparison_of_them_that_found_no_product_and_none_that_did(self):
        job = model.Job(strict=True)
        job.renders = cancels
        self.assertEqual(self.play(job), strategies.DONE)
        state = job.state()
        probes = [line for line in job.history if line["tool"] == "compare_product" and line["params"]["tier"] == "probe"]
        left = probes[-2]["candidate"]  # what the delivered size left: the quick command differs, the delivered one holds
        self.assertEqual(probes[-2]["result"]["outcome"], "different")
        self.assertEqual((product._refuted(state, "probe", left), product._refuted(state, "full", left)), (True, False))
        # What is delivered is refuted at neither size, nor are files no comparison of a size speaks of.
        self.assertEqual((product._refuted(state, "probe", job.delivered), product._refuted(state, "full", job.delivered)),
                         (False, False))
        merged = next(line["result"]["candidate_id"] for line in job.history if line["tool"] == "run_parallel_agents")
        self.assertEqual((product._refuted(state, "probe", merged), product._refuted(state, "full", merged)), (False, True))
        # A comparison that says nothing of the candidate refutes nothing.
        with patch.dict(probes[-2]["result"], {"outcome": "not_compared"}):
            self.assertFalse(product._refuted(job.state(), "probe", left))


class GroupTests(Played):
    TIED = [["unit-driver"], ["unit-a", "unit-c"], ["unit-b"]]  # the layers once unit-b waits for the group's host

    def layer(self):
        steps = self.tools()
        return steps[steps.index("find_repeated_passages") + 1:steps.index("settle_repeated_passages")]

    def units(self):
        steps = self.tools()
        return steps[steps.index("settle_repeated_passages") + 1:]

    def settled(self, job):
        found = next(line["result"] for line in job.history if line["tool"] == "settle_repeated_passages")
        return found["kept"], found["unchanged"], [(tie["unit"], tie["needs"]) for tie in found["ties"]]

    def test_a_group_that_alters_only_the_delivered_size_is_put_back_before_any_unit_is_reduced_on_it(self):
        for dies in (False, True):
            with self.subTest(a_worker_that_dies_after_every_step=dies):
                job = Film(groups=[model.SHARED], authors={"passages-1": shares_large}, tied_layers=self.TIED)
                self.assertEqual(self.play(job, resume_each=dies), strategies.DONE)
                self.assertEqual(self.layer(), [
                    "run_agent:implement", "save_candidate", "compare_product:probe",  # the group: the quick command holds
                    "compare_product:full",                                            # the delivered one does not
                    "revert_product_changes",                                          # what the job held before the layer
                    "revert_product_changes",                                          # the group alone: the files just compared
                    "revert_product_changes"])                                         # put back, and no author is asked
                # The layer ends with no group, so no unit waits for a host, and every unit keeps its own reduction.
                self.assertEqual(self.settled(job), ([], ["passages-1"], []))
                self.assertEqual(self.units(), [
                    "run_agent:implement", "save_candidate", "compare_product:probe",  # the driver
                    "run_parallel_agents", "compare_product:probe",                    # the three scenes at once
                    "compare_product:full", "deliver"])
                self.assertEqual(self.reduced(), list(model.UNITS))
                self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a smaller",
                                                    "b.c": "scene b smaller", "c.c": "scene c smaller"})
                back = [line["params"] for line in job.history if line["tool"] == "revert_product_changes"][-1]
                self.assertEqual((back["unit"], back["files"]), ("passages-1", ["a.c", "b.c", "shared_1.inc"]))
                said = product_result.passages(job.history)
                self.assertEqual([(row["id"], row["state"]) for row in said["groups"]], [("passages-1", "reverted")])
                # The delivered command rendered three times: the first candidate, the layer, what is delivered.
                self.assertEqual(self.tools().count("compare_product:full"), 3)

    def test_of_several_groups_the_one_that_alters_the_delivered_size_goes_and_the_others_stay(self):
        job = Film(groups=[model.SHARED, model.OTHER], authors={"passages-2": shares_large},
                   tied_layers=[["unit-driver", "unit-a", "unit-c"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.layer(), [
            "run_parallel_agents", "compare_product:probe",     # both groups at once: the quick command holds
            "compare_product:full",                             # the delivered one does not
            "revert_product_changes",                           # what the job held before the layer
            "revert_product_changes", "compare_product:full",   # the first group alone: it holds
            "revert_product_changes",                           # the second on top: the layer's files, which differ
            "revert_product_changes"])                          # put back
        self.assertNotIn("run_agent:repair", self.tools())
        self.assertEqual(self.settled(job), (["passages-1"], ["passages-2"], [("unit-b", "unit-a")]))
        self.assertEqual(self.reduced(), list(model.UNITS))
        self.assertEqual((self.delivered()["shared_1.inc"], "shared_2.inc" in self.delivered()), ("what they repeat", False))
        said = product_result.passages(job.history)
        self.assertEqual([(row["id"], row["state"]) for row in said["groups"]],
                         [("passages-1", "kept"), ("passages-2", "reverted")])

    def test_a_group_is_put_back_onto_what_the_job_held_before_the_layer_and_the_merged_copies_stay(self):
        # The groups are taken one at a time on the files the layer began from: here the merged copies, which are
        # no group's change and stay when the group goes.
        job = Film(copies={"b.c": "include a.c"}, groups=[model.OTHER], authors={"passages-2": shares_large},
                   layers=[["unit-a", "unit-b"]], tied_layers=[["unit-a"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.settled(job)[:2], ([], ["passages-2"]))
        self.assertEqual(self.layer(), ["run_agent:implement", "save_candidate", "compare_product:probe", "compare_product:full",
                                        "revert_product_changes", "revert_product_changes", "revert_product_changes"])
        self.assertIn("include a.c", self.delivered()["b.c"])
        self.assertEqual((self.delivered()["c.c"], "shared_2.inc" in self.delivered()), ("scene c", False))

    def test_a_group_that_holds_at_the_delivered_size_stays_at_the_cost_of_one_comparison(self):
        job = Film(groups=[model.SHARED], tied_layers=self.TIED)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.layer(), ["run_agent:implement", "save_candidate", "compare_product:probe",
                                        "compare_product:full"])
        self.assertEqual(self.settled(job), (["passages-1"], [], [("unit-b", "unit-a")]))
        self.assertEqual(self.delivered()["shared_1.inc"], "what they repeat")

    def test_a_job_without_a_quick_command_and_one_in_which_no_group_stayed_take_no_step_more(self):
        # The delivered command is what the layer is held to: its comparison is on record.
        job = Film(groups=[model.SHARED], probe=False, tied_layers=self.TIED)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.layer(), ["run_agent:implement", "save_candidate", "compare_product:full"])
        self.assertEqual(self.settled(job)[0], ["passages-1"])
        # No group stayed: the job holds what it held before the layer (here the merged copies, which the delivered
        # command has not rendered yet), and nothing is asked of it.
        job = model.Job(copies={"b.c": "include a.c"}, groups=[model.OTHER], authors={"passages-2": model.shares_wrong},
                        repairs={"passages-2": [model.nothing, model.nothing]}, layers=[["unit-a", "unit-b"]],
                        tied_layers=[["unit-a"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertIn("merge_identical_files", self.tools())
        self.assertEqual(self.settled(job)[:2], ([], ["passages-2"]))
        self.assertNotIn("compare_product:full", self.layer())

    def test_a_layer_that_was_settled_before_the_order_asked_for_that_comparison_is_left_as_it_is(self):
        # The settle is taken once a first candidate: a job whose journal holds it without the delivered commands'
        # comparison before it goes on to its units, and what the layer left is compared at the end as it was.
        job = Film(groups=[model.SHARED], authors={"passages-1": shares_large}, tied_layers=self.TIED)
        with patch.object(product, "_at_full_size", lambda walk, state, before, current, wrote: (current, wrote)):
            job.run(self.until(job, product.SETTLED))
        job.resume()
        step = product.next_step(job.state())
        self.assertEqual((step.tool, step.params["capabilities"]), ("run_agent", ["unit-driver"]))
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.layer(), ["run_agent:implement", "save_candidate", "compare_product:probe"])
        self.assertEqual(self.units()[:3], ["run_agent:implement", "save_candidate", "compare_product:probe"])
        self.assertEqual(job.history[-1]["result"]["outcome"], "succeeded")


class CountingTests(Played):
    def counted(self, job):
        return [(line["status"], line["params"], line["result"].get("outcome")) for line in job.history
                if line["tool"] == product.COVERAGE]

    def test_a_counting_step_that_did_not_end_is_never_taken_again(self):
        for status in ("interrupted", "error", "stopped", "cancelled", "blocked"):
            with self.subTest(status=status):
                job = model.Job(layers=[["unit-driver"]], coverage="done")
                step = self.until(job, product.COVERAGE)
                for _ in range(3):  # three sessions, each of which reads the journal anew
                    if step.tool != product.COVERAGE:
                        break
                    job.at = job.current
                    job.record(step, {}, status=status)  # the step as the journal holds it when it did not end
                    job.resume()
                    step = product.next_step(job.state())
                self.assertNotEqual(step.tool, product.COVERAGE)
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertEqual(self.counted(job), [(status, {}, None)])
                self.assertEqual(self.reduced(), ["unit-driver"])
                self.assertEqual(self.tools()[7:], ["run_agent:implement", "save_candidate", "compare_product:probe",
                                                    "compare_product:full", "deliver"])

    def test_a_counting_step_the_clock_does_not_hold_is_asked_to_render_nothing_and_says_so(self):
        # The step renders the delivered command within a limit of its own (1,500 s for a command that names none),
        # and after it the order owes the quick comparison and the delivered one (137.5 s with the margin). The
        # first two comparisons took 110 s.
        for left, skipped in ((110 + 120, True), (110 + 1500 + 137, True), (110 + 1500 + 138, False)):
            with self.subTest(left=left):
                job = model.Job(layers=[["unit-driver"]], coverage="done", left=left)
                self.assertEqual(self.play(job, resume_each=True), strategies.DONE)
                self.assertEqual(self.counted(job), [("ok", {"skip": product.NO_TIME}, "skipped")] if skipped
                                 else [("ok", {}, "done")])
                if skipped:
                    self.assertEqual(next(line["result"] for line in job.history if line["tool"] == product.COVERAGE),
                                     {"outcome": "skipped", "reason": "no_time"})
                # (With 120 s the time holds no layer either: the job delivers the first candidate's files.)
                self.assertEqual(self.reduced(), [] if left == 110 + 120 else ["unit-driver"])
        # A job without a clock is never asked so.
        job = model.Job(layers=[["unit-driver"]], coverage="done")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.counted(job), [("ok", {}, "done")])

    def test_the_step_that_is_asked_to_render_nothing_renders_nothing_and_leaves_one_event(self):
        self.assertEqual(list(product_steps.SKIPS), [product.NO_TIME])
        directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        made = product_contract.normalize({"kind": "video", "commands": [
            {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], "timeout": 3600}]})
        config = {"job_dir": str(directory), "product": made, "base_commit": "c" * 40, "deadline_epoch": time.time() + 10 ** 6}
        (directory / "product").mkdir()
        (directory / "product" / "coverage.json").write_text("{}")  # of an earlier call: it is not touched
        events, sent = [], []
        for item in (patch.object(freeze, "_telling", lambda ctx, tool, **first: contextlib.nullcontext()),
                     patch.object(reference, "_private", lambda config: []),
                     patch.object(execution, "_event", lambda job_dir, phase, message, **more: events.append(
                         (phase, more.get("event_codes"), message))),
                     patch.object(product_runs, "send", lambda *args, **more: sent.append(args))):
            item.start()
            self.addCleanup(item.stop)

        def read(name):
            raise AssertionError("the step read " + name)
        ctx = types.SimpleNamespace(config=config, job_dir=directory, worktree=directory / "worktree", read=read)
        self.assertEqual(product_steps.collect_product_coverage(ctx, skip="no_time"), {"outcome": "skipped", "reason": "no_time"})
        self.assertEqual(sent, [])
        self.assertTrue((directory / "product" / "coverage.json").exists())
        (phase, codes, said), = events
        self.assertEqual((phase, codes), ("restoring", ["product_coverage_none"]))
        self.assertEqual(said, "No hint of what a render of the original leaves unrun: the time the job has left does not hold "
                               "the renders that count it beside the comparisons the job still owes. The authors are told "
                               "nothing of it, and nothing else of the job depends on it.")
        # A reason the step does not know is refused, and nothing is said.
        with self.assertRaisesRegex(Exception, "skip names no reason to count nothing"):
            product_steps.collect_product_coverage(ctx, skip="because")
        self.assertEqual(len(events), 1)
        # The step's schema names the reasons, and none is the default.
        schema = job_tools.TOOLS[product.COVERAGE].params
        self.assertEqual(schema["properties"]["skip"]["enum"], ["no_time", None])
        self.assertNotIn("required", schema)


if __name__ == "__main__":
    unittest.main()
