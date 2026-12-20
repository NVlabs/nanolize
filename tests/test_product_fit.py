# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A layer of a job that compares visually whose units are within the bounds each and outside them together.

The order of a product job (strategies.product) on the model of a job that tests/test_product_strategy.py
drives it against (Job), with a comparison that answers as one of a visual job does: each file a change
wrote says how much of a bound it uses (" USES 0.4" in its text), a candidate uses what its files use together
(added up, unless the test gives another rule), it is within the bounds up to 1 and different above, and each
command's row carries that share. What is tested is which changes the order keeps, which it sends back to
their authors and how often, and what it costs in comparisons:

- units that do not fit together: those that save the most for what they use are kept, the one that is left
  out goes back to its author once, and is put back where that does not help;
- a change the pictures do not show is kept before any other;
- the groups of repeated passages, which have a layer of their own before the units, are chosen the same way;
- a unit that is outside alone is its author's as in any job (twice), and the others are kept;
- shares that do not add up: a guess that is outside loses its last unit, which is tried again in its turn;
- a job that compares exactly takes the units one at a time, as it always did: its journal is main's, line for line
  (but for the find of repeated passages, which names no group there);
- whatever the comparisons answer, a layer costs no more comparisons than the ceiling the order names;
- any state has one next step.
"""
import hashlib
import itertools
import json
import re
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import test_product_strategy as model
from nanolize.strategies import product

ORIGINAL, UNITS = model.ORIGINAL, model.UNITS
FIVE = ["unit-a", "unit-b", "unit-c", "unit-d", "unit-e"]

# The journals of four jobs that compare exactly, as main (903de3b5) plays them on the model: how many lines, and the
# SHA-256 of the lines (json.dumps(job.history, sort_keys=True, default=str)). Nothing of what this module tests may
# change a line of them. (The find of repeated passages, which came after, adds one line that names no group.)
EXACT = {
    "harmless": (15, "006df30e1bb2b4d5d683a9eae0d316831c3d6517b0c50de649cf1a48ba8eb13f"),
    "one-wrong-twice": (29, "70974180dcf2f366dc006eccc0acac770a6475e9f45e7f68e37ef97a301e8cbe"),
    "one-wrong-fixed": (25, "bd91a1b488502cbaa42ca7fe338a32f707b5d11e3ac7733dc153e4a73ed71e0c"),
    "two-wrong": (33, "e2d92fced2f4cefdae90e15b2f4a4de1d29da4411a4d064a2ca279d20d70face"),
}


def exact(name):
    return {"harmless": lambda: model.Job(),
            "one-wrong-twice": lambda: model.Job(authors={"unit-a": model.wrong}, repairs={"unit-a": [model.wrong, model.wrong]}),
            "one-wrong-fixed": lambda: model.Job(authors={"unit-a": model.wrong}, repairs={"unit-a": [model.fixed, model.fixed]}),
            "two-wrong": lambda: model.Job(authors={"unit-a": model.wrong, "unit-b": model.wrong},
                                           repairs={"unit-a": [model.nothing, model.nothing],
                                                    "unit-b": [model.wrong, model.fixed]})}[name]()
USES = re.compile(r" USES (\d+(?:\.\d+)?)")


def reduced(text, share, drop=5):
    """An author's script: its unit's files lose ``drop`` characters and the change uses ``share`` of a bound."""
    def script(files, unit):
        return {**files, **{name: files[name][:-drop] + ((" USES %s" % share) if share else " SMALL")
                            for name in UNITS[unit] if name in files}}
    return script


def shared(share, drop):
    """The author of a group of repeated passages: each of the group's files loses ``drop`` characters to the group's
    new file, and the change uses ``share`` of a bound."""
    def script(files, group):
        found = model.GROUPS[group]
        return {**files, **{name: files[name][:-drop] for name in found["files"]}, found["file"]: "rep USES %s" % share}
    return script


class VisualJob(model.Job):
    """A job that compares visually: a comparison says how much of a bound the candidate's pictures use."""

    def __init__(self, *args, together=sum, **kwargs):
        super().__init__(*args, **kwargs)
        self.together = together  # what the shares of a candidate's files make together

    def share(self, files):
        return self.together([float(found) for text in files.values() for found in USES.findall(text)])

    def compare_product(self, tier, hidden=True):
        files = self.candidates[self.current]
        name = "film-small" if tier == "probe" else "film"
        if any(" WRONG" in text for text in files.values()):  # a film that is not its pictures' re-encode: no share
            return {"outcome": "different", "tier": tier, "match": "visual",
                    "commands": [{"id": name, "tier": tier, "status": "different"}]}
        share = self.share(files)
        status = "identical" if share == 0 else "within_bounds" if share <= 1 else "different"
        return {"outcome": status, "tier": tier, "match": "visual",
                "commands": [{"id": name, "tier": tier, "status": status, **({"share": share, "worst": "mean_pixel"} if share else {})}]}

    def deliver(self, reason, require="any"):
        seen = [self.evidence("full")]
        if any(found is None for found in seen):
            return {"outcome": "blocked", "reason": "No comparison of a full command of the product contract on the current code"}
        good = all(found["outcome"] in product.GOOD for found in seen)
        if not good and require == "succeeded":
            return {"outcome": "blocked", "reason": "Not delivered: require succeeded asks for a succeeded delivery"}
        self.delivered = self.current
        return {"outcome": "succeeded" if good else "delivered_with_failures", "candidate": self.current}

    def saved(self, state, candidate, base, paths):
        """The characters a change took out of ``paths`` (without the words this model writes into a changed file)."""
        ours, theirs = self.candidates[candidate], self.candidates[base]
        size = lambda files, path: len(USES.sub("", files.get(path, "")).replace(" SMALL", ""))
        return sum(size(theirs, path) - size(ours, path) for path in paths)


class AsDelivered(VisualJob):
    """The same job, read as its delivery reads it: by the order's own reader of the evidence (product._evidence,
    in whose place Order.play puts this model's) over the comparisons of the files the job holds, each an
    observation with its commands' rows."""

    read = staticmethod(product._evidence)

    def observations(self, state, binding=None):
        now = self.candidates.get(self.current)
        return [(None, line["result"]) for line in self.history
                if line["tool"] == "compare_product" and line["status"] == "ok" and line["place"] == self.place
                and line["params"].get("hidden") is not False and self.candidates.get(line["candidate"]) == now]

    def evidence(self, tier):
        from nanolize.job_tools import acceptance
        with patch.object(acceptance, "product_observations", self.observations):
            return self.read(self.state(), tier)


class FitTests(unittest.TestCase):
    tools, delivered = model.Order.tools, model.Order.delivered

    def play(self, job, **more):
        item = patch.object(product, "saved", job.saved)
        item.start()
        self.addCleanup(item.stop)
        return model.Order.play(self, job, **more)

    def kept(self):
        """The units whose change the delivered candidate holds, each with the share of a bound it says it uses."""
        files = self.delivered()
        return {unit: sum(float(found) for name in names for found in USES.findall(files.get(name, "")))
                for unit, names in UNITS.items() if any(files.get(name) != ORIGINAL[name] for name in names)}

    def layer(self):
        """The steps of the second layer: what follows the merge of its three units, up to the delivery's comparison."""
        steps = self.tools()
        start = steps.index("run_parallel_agents")
        return steps[start + 1:steps.index("compare_product:full", start)]

    def test_a_job_whose_pictures_are_within_the_bounds_is_delivered_by_the_delivery_s_own_reading(self):
        # One delivered command and no quick one (sizes=one), and a change the pictures show within the bounds:
        # the order reads the last comparison as the delivery will, takes it for the product and delivers.
        for probe in (False, True):
            job = AsDelivered(layers=[["unit-a"]], probe=probe, authors={"unit-a": reduced("a", 0.6)})
            self.assertIs(self.play(job), model.strategies.DONE)
            self.assertEqual(self.tools()[-2:], ["compare_product:full", "deliver"])
            self.assertEqual(self.kept(), {"unit-a": 0.6})
            self.assertEqual(job.evidence("full")["outcome"], "within_bounds")
            self.assertEqual(self.tools().count("deliver"), 1)

    def test_units_that_are_within_the_bounds_each_and_outside_together_are_kept_by_what_they_save_for_what_they_use(self):
        # a saves 2 for 0.6 of a bound, b saves 6 for 0.5, c saves 4 for 0.2: the three use 1.3 together.
        # By what they save over what they use: c (20), b (12), a (3.3). c and b fit (0.7), a does not (1.3).
        job = VisualJob(authors={"unit-a": reduced("a", 0.6, drop=2), "unit-b": reduced("b", 0.5, drop=6),
                                 "unit-c": reduced("c", 0.2, drop=4)},
                        repairs={"unit-a": [model.wrong]})
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-b": 0.5, "unit-c": 0.2})
        # The layer's candidate is outside (1 comparison); each unit alone (3); c and b together (1); a on top of
        # them is the layer's own candidate, which was compared: its author is called once, and that one compared.
        self.assertEqual([step for step in self.layer() if not step.startswith("revert")],
                         ["compare_product:probe"] * 5 + ["run_agent:repair", "save_candidate", "compare_product:probe"])
        self.assertEqual(self.tools().count("run_agent:repair"), 1)  # once, not twice

    def test_the_unit_that_was_left_out_is_kept_where_its_author_brings_it_within_what_is_left(self):
        job = VisualJob(authors={"unit-a": reduced("a", 0.6, drop=2), "unit-b": reduced("b", 0.5, drop=6),
                                 "unit-c": reduced("c", 0.2, drop=4)},
                        repairs={"unit-a": [reduced("a", 0.25, drop=1)]})
        self.assertIs(self.play(job), model.strategies.DONE)
        kept = self.kept()
        self.assertEqual(set(kept), {"unit-driver", "unit-a", "unit-b", "unit-c"})
        self.assertLessEqual(sum(kept.values()), 1)

    def test_a_change_the_pictures_do_not_show_is_kept_before_one_that_saves_more_and_shows(self):
        # a saves much and uses 0.9; b and c save less and use nothing and 0.3. By saving alone a would be first and
        # c would not fit; by what is saved over what is used b (nothing used) and c come first, and a is left out.
        job = VisualJob(authors={"unit-a": reduced("a", 0.9, drop=7), "unit-b": reduced("b", 0, drop=3),
                                 "unit-c": reduced("c", 0.3, drop=3)},
                        repairs={"unit-a": [model.nothing]})
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-b": 0, "unit-c": 0.3})
        # b is in the first candidate of several units: the layer's own, three alone, b and c together.
        self.assertEqual(self.layer().count("compare_product:probe"), 1 + 3 + 1)

    def test_a_unit_that_is_outside_alone_is_its_author_s_as_in_any_job_and_the_others_are_kept(self):
        job = VisualJob(authors={"unit-a": reduced("a", 1.5), "unit-b": reduced("b", 0.3), "unit-c": reduced("c", 0.3)},
                        repairs={"unit-a": [reduced("a", 1.2), reduced("a", 1.1)]})
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-b": 0.3, "unit-c": 0.3})
        self.assertEqual(self.tools().count("run_agent:repair"), product.MAX_REPAIRS)
        # ... and one whose film is not held (no share at all) likewise.
        job = VisualJob(authors={"unit-a": model.wrong, "unit-b": reduced("b", 0.3), "unit-c": reduced("c", 0.3)},
                        repairs={"unit-a": [model.fixed]})
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(set(self.kept()), {"unit-driver", "unit-a", "unit-b", "unit-c"})

    def test_shares_that_do_not_add_up_cost_one_comparison_more_and_no_change_that_fits(self):
        # Each uses 0.4 alone; together the pictures show more than the sum (twice it). The guess (two units,
        # 0.8 by the sum) is outside at 1.6, so its last unit is taken out; one unit is kept, and each of the two
        # others is tried on it in its turn and goes back to its author once.
        more = lambda shares: sum(shares) * (2 if len(shares) > 1 else 1)
        job = VisualJob(authors={"unit-a": reduced("a", 0.4, drop=6), "unit-b": reduced("b", 0.4, drop=4),
                                 "unit-c": reduced("c", 0.4, drop=2)},
                        repairs={"unit-b": [model.nothing], "unit-c": [model.nothing]}, together=more)
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-a": 0.4})  # the one that saves the most for what it uses
        self.assertEqual(self.tools().count("run_agent:repair"), 2)
        # ... and where they show less than the sum, a unit the guess left out is kept without a call of its author.
        less = lambda shares: max(shares, default=0)
        job = VisualJob(authors={"unit-a": reduced("a", 0.6), "unit-b": reduced("b", 0.6), "unit-c": reduced("c", 1.2)},
                        repairs={"unit-c": [model.nothing, model.nothing]}, together=less)
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-a": 0.6, "unit-b": 0.6})
        self.assertEqual(self.tools().count("run_agent:repair"), product.MAX_REPAIRS)  # of c alone, which is outside alone

    def test_the_groups_of_repeated_passages_are_fitted_like_the_units_of_a_layer(self):
        # Two groups whose changes are within the bounds each (0.6) and outside them together. A group's change is a
        # change of files like a unit's, so the same choice is made of them: the first group saves 3 characters for
        # what it uses and the second 1, the first is kept, and the second goes back to its author ONCE (in a job
        # that compares exactly it would go back twice: tests/test_product_strategy.py) and is put back.
        job = VisualJob(groups=[model.SHARED, model.OTHER], authors={"passages-1": shared(0.6, 3), "passages-2": shared(0.6, 2)},
                        repairs={"passages-2": [model.nothing]}, tied_layers=[["unit-driver", "unit-a", "unit-c"], ["unit-b"]])
        self.assertIs(self.play(job), model.strategies.DONE)
        steps = self.tools()
        layer = steps[steps.index("find_repeated_passages") + 1:steps.index("settle_repeated_passages")]
        # The groups' own candidate (outside), each group alone (within); the first alone is what is kept, and the
        # second on top of it is the groups' own candidate again, which was compared. What is kept is then
        # compared by the delivered command, before any unit is worked on.
        self.assertEqual([step for step in layer if not step.startswith("revert")],
                         ["run_parallel_agents"] + ["compare_product:probe"] * 3 + ["run_agent:repair", "save_candidate"]
                         + ["compare_product:full"])
        repairs = [line["params"] for line in job.history if line["tool"] == "run_agent" and line["params"]["role"] == "repair"]
        self.assertEqual(repairs, [{"role": "repair", "capabilities": ["unit-c", "unit-driver"], "passages": "passages-2"}])
        put = [line["params"]["reason"] for line in job.history if line["tool"] == "revert_product_changes"]
        self.assertIn("The change of the group of repeated passages passages-1 alone, on what renders the product", put)
        self.assertIn("The change of the group of repeated passages passages-2, on the changes that are kept", put)
        settled = next(line["result"] for line in job.history if line["tool"] == "settle_repeated_passages")
        self.assertEqual((settled["kept"], settled["unchanged"]), (["passages-1"], ["passages-2"]))
        self.assertEqual({name: text for name, text in self.delivered().items() if name.startswith("shared_")},
                         {"shared_1.inc": "rep USES 0.6"})

    def test_a_layer_within_the_bounds_is_kept_whole_after_one_comparison(self):
        job = VisualJob(authors={"unit-a": reduced("a", 0.3), "unit-b": reduced("b", 0.3), "unit-c": reduced("c", 0.3)})
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(set(self.kept()), {"unit-driver", "unit-a", "unit-b", "unit-c"})
        self.assertEqual(self.layer(), ["compare_product:probe"])

    def test_a_job_that_compares_exactly_takes_the_units_one_at_a_time_as_it_always_did(self):
        authors = {"unit-a": model.wrong}
        plain = model.Job(authors=dict(authors), repairs={"unit-a": [model.wrong, model.wrong]})
        self.assertIs(model.Order.play(self, plain), model.strategies.DONE)
        steps = self.tools()
        with patch.object(product, "_fit", side_effect=AssertionError("an exact job fits nothing")):
            again = model.Job(authors=dict(authors), repairs={"unit-a": [model.wrong, model.wrong]})
            self.assertIs(model.Order.play(self, again), model.strategies.DONE)
        self.assertEqual(self.tools(), steps)

    def test_the_journal_of_a_job_that_compares_exactly_is_main_s_line_for_line(self):
        for name, (lines, digest) in EXACT.items():
            with self.subTest(job=name):
                job = exact(name)
                self.assertIs(model.Order.play(self, job), model.strategies.DONE)
                # One line is not main's: the find of repeated passages, which names no group in these jobs. Every
                # other line is main's, the lines after it with the number main gave them.
                find = [op for op in job.history if op["tool"] == product.PASSAGES]
                self.assertEqual([op["result"]["outcome"] for op in find], ["none"])
                history = [{**op, "seq": op["seq"] - (op["seq"] > find[0]["seq"])} for op in job.history if op is not find[0]]
                self.assertEqual((len(history), hashlib.sha256(
                    json.dumps(history, sort_keys=True, default=str).encode()).hexdigest()), (lines, digest))

    def five(self):
        """The model with a second layer of five units: what a job of it is made with."""
        for item in (patch.dict(model.UNITS, {"unit-d": ["d.c"], "unit-e": ["e.c"]}),
                     patch.dict(model.ORIGINAL, {"d.c": "scene d", "e.c": "scene e"})):
            item.start()
            self.addCleanup(item.stop)
        return {"layers": [["unit-driver"], FIVE], "need": ("render.sh", "a.c", "b.c", "c.c", "d.c", "e.c")}

    def together(self, job):
        """The candidates of several units' changes together that the order made."""
        return [line for line in job.history if line["tool"] == "revert_product_changes"
                and line["params"]["reason"].startswith("The changes of ")]

    def test_a_layer_whose_changes_never_fit_together_costs_two_candidates_of_several_units_and_no_more(self):
        made = self.five()
        # Five changes that each use 0.15 of a bound, so that all five fit by the sum, and any two of which are
        # outside together. The layer's own candidate is the first guess (compared already); four units and then
        # three are compared, and after these two the first of the order is kept alone and the others tried on it.
        outside = lambda shares: 5 if len(shares) > 1 else sum(shares)
        job = VisualJob(authors={unit: reduced(unit, 0.15, drop=7 - at) for at, unit in enumerate(FIVE)},
                        repairs={unit: [model.nothing] for unit in FIVE}, together=outside, **made)
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-a": 0.15})  # the one that saves the most for what it uses
        self.assertEqual([line["params"]["reason"][:25] for line in self.together(job)],
                         ["The changes of 4 units of", "The changes of 3 units of"])
        self.assertEqual(len(self.together(job)), product.MAX_TOGETHER)
        # The layer's candidate, five alone, two together, four on the one that is kept; no author's call changed a file.
        self.assertEqual(self.layer().count("compare_product:probe"), 1 + 5 + 2 + 4)
        self.assertEqual(self.tools().count("run_agent:repair"), 4)  # each unit that was left out, once

    def test_the_first_candidate_of_several_units_is_the_longest_beginning_of_the_order_that_fits_by_the_sum(self):
        made = self.five()
        # What the guess is for is what the layer costs: the units that are kept are the same whichever is compared first.
        for share, kept, cost in (
                # 0.4 each: a and b (0.8) are compared together and kept, and c, d and e are tried on them.
                (0.4, ["unit-a", "unit-b"], 1 + 5 + 1 + 3),
                # 0.3 each: a, b and c (0.9) together, and d and e on them.
                (0.3, ["unit-a", "unit-b", "unit-c"], 1 + 5 + 1 + 2)):
            with self.subTest(share=share):
                job = VisualJob(authors={unit: reduced(unit, share, drop=7 - at) for at, unit in enumerate(FIVE)},
                                repairs={unit: [model.nothing] for unit in FIVE}, **made)
                self.assertIs(self.play(job), model.strategies.DONE)
                self.assertEqual(self.kept(), {"unit-driver": 0, **{unit: share for unit in kept}})
                self.assertEqual(self.layer().count("compare_product:probe"), cost)
                self.assertEqual(len(self.together(job)), 1)

    def test_a_unit_that_is_taken_out_of_the_guess_is_tried_before_the_units_the_guess_never_held(self):
        made = self.five()
        # e changes nothing the pictures show; a, b, c and d use 0.3 each, and any three of them are outside
        # together. By the sum the guess is e, a, b, c (0.9) and d is left out; the guess is outside, c is taken
        # out of it, and e, a, b are kept. c saves more for what it uses than d: it is tried first.
        three = lambda shares: 5 if len(shares) >= 3 else sum(shares)
        job = VisualJob(authors={unit: reduced(unit, 0.3, drop=7 - at) for at, unit in enumerate(FIVE[:4])},
                        repairs={unit: [model.nothing] for unit in FIVE}, together=three, **made)
        self.assertIs(self.play(job), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-a": 0.3, "unit-b": 0.3, "unit-e": 0})
        self.assertEqual([line["params"]["capabilities"] for line in job.history
                          if line["tool"] == "run_agent" and line["params"].get("role") == "repair"], [["unit-c"], ["unit-d"]])
        self.assertEqual([line["params"]["reason"][:25] for line in self.together(job)],
                         ["The changes of 4 units of", "The changes of 3 units of"])

    def test_whatever_the_comparisons_answer_a_layer_costs_no_more_than_the_ceiling(self):
        made = self.five()
        self.assertEqual(product.most_comparisons(5), 5 * (2 + product.MAX_REPAIRS) + product.MAX_TOGETHER)
        rules = {"sum": sum, "twice the sum": lambda shares: sum(shares) * (2 if len(shares) > 1 else 1),
                 "the largest": lambda shares: max(shares, default=0),
                 "any two are outside": lambda shares: 5 if len(shares) > 1 else sum(shares)}
        # Shares that fit by the sum and shares that do not, one unit that is outside alone, and repairs that
        # help, that do not and that make it worse.
        shares = ((0.15,) * 5, (0.3, 0.3, 0.3, 0.3, 0.3), (0.6, 0.5, 0.2, 0.4, 0.1), (1.5, 0.3, 0.3, 0.3, 0.3))
        mends = {"none": lambda unit: [model.nothing] * 4, "smaller": lambda unit: [reduced(unit, 0.05, drop=1)] * 4,
                 "worse": lambda unit: [reduced(unit, 0.9, drop=1)] * 4}
        most = 0
        for (rule, together), each, (mend, script) in itertools.product(rules.items(), shares, mends.items()):
            with self.subTest(rule=rule, shares=each, repairs=mend):
                job = VisualJob(authors={unit: reduced(unit, share, drop=7 - at) for at, (unit, share) in enumerate(zip(FIVE, each))},
                                repairs={unit: script(unit) for unit in FIVE}, together=together, **made)
                self.assertIs(self.play(job, steps=400), model.strategies.DONE)
                cost = self.layer().count("compare_product:probe") - 1  # after the comparison of the layer's own candidate
                self.assertLessEqual(cost, product.most_comparisons(5))
                self.assertLessEqual(len(self.together(job)), product.MAX_TOGETHER)
                self.assertLessEqual(sum(self.kept().values()) if rule == "sum" else 0, 1)
                most = max(most, cost)
        self.assertGreater(most, 5)  # (the plays did fit layers: more than the units alone)

    def test_taking_the_units_one_at_a_time_delivers_a_visual_job_too(self):
        # What a visual job does without the fitting (the order of every other job): the units are taken in the
        # layer's own order, each kept where the candidate stays within the bounds, and the one that does not fit
        # is its author's, twice. The film that is delivered is within the bounds either way.
        scripts = lambda: {"authors": {"unit-a": reduced("a", 0.6, drop=2), "unit-b": reduced("b", 0.5, drop=6),
                                       "unit-c": reduced("c", 0.2, drop=4)},
                           "repairs": {unit: [model.nothing, model.nothing] for unit in ("unit-a", "unit-b", "unit-c")}}
        with patch.object(product, "_fit", product._one_at_a_time):
            job = VisualJob(**scripts())
            self.assertIs(self.play(job), model.strategies.DONE)
        plain = self.kept()
        self.assertEqual(plain, {"unit-driver": 0, "unit-a": 0.6, "unit-c": 0.2})  # a came first, so b is the one left out
        self.assertEqual(self.tools().count("run_agent:repair"), product.MAX_REPAIRS)
        # The fitting keeps b and c of the same layer: more is saved (10 characters and not 6) within the same bound.
        self.assertIs(self.play(VisualJob(**scripts())), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-b": 0.5, "unit-c": 0.2})
        self.assertEqual(self.tools().count("run_agent:repair"), 1)

    def test_between_layers_the_change_that_came_first_keeps_the_bound_whatever_the_later_one_saves(self):
        # a saves 1 character for 0.8 of a bound, b saves 9 for 0.5: together they are outside.
        scripts = lambda: {"authors": {"unit-driver": model.nothing, "unit-a": reduced("a", 0.8, drop=1),
                                       "unit-b": reduced("b", 0.5, drop=9)},
                           "repairs": {unit: [model.nothing, model.nothing] for unit in ("unit-a", "unit-b")}}
        # Written at the same time (one layer), the job chooses: b is kept, and a goes back to its author once.
        self.assertIs(self.play(VisualJob(layers=[["unit-a", "unit-b"]], **scripts())), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-b": 0.5})
        self.assertEqual(self.tools().count("run_agent:repair"), 1)
        # Written one after the other (two layers), there is no choice: a came first and keeps what it uses, and
        # b, which saves nine times as much for less of the bound, goes back to its author twice and is put back.
        self.assertIs(self.play(VisualJob(layers=[["unit-a"], ["unit-b"]], **scripts())), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-a": 0.8})
        self.assertEqual(self.tools().count("run_agent:repair"), product.MAX_REPAIRS)
        self.assertNotIn("run_parallel_agents", self.tools())  # (no two units were written at the same time)

    def test_with_a_quick_command_the_choice_reads_its_pictures_and_the_film_takes_the_changes_in_the_order_written(self):
        # Three units of one layer, each 0.3 of a bound in the quick command's pictures and half again as much in the
        # film's; c saves the most and a the least.
        scripts = lambda: {"authors": {"unit-driver": model.nothing, "unit-a": reduced("a", 0.3, drop=1),
                                       "unit-b": reduced("b", 0.3, drop=3), "unit-c": reduced("c", 0.3, drop=6)},
                           "repairs": {unit: [model.nothing, model.nothing] for unit in ("unit-a", "unit-b", "unit-c")}}
        # With a quick command the layer is within its bounds (0.9) and is kept whole; the film is outside (1.35) at
        # the end, and the changes are put on again in the order they were written: a, b, and c does not fit. No
        # unit is measured alone, and no author is called.
        self.assertIs(self.play(FilmShowsMore(probe=True, **scripts())), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-a": 0.3, "unit-b": 0.3})
        self.assertEqual(self.tools().count("run_agent:repair"), 0)
        # Without one every comparison is of the film: the layer is outside, the job chooses by what each change
        # saves for what it uses (c, then b), and a goes back to its author once.
        self.assertIs(self.play(FilmShowsMore(probe=False, **scripts())), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-b": 0.3, "unit-c": 0.3})
        self.assertEqual(self.tools().count("run_agent:repair"), 1)

    def test_the_document_says_how_the_units_of_a_layer_are_chosen_and_what_that_costs(self):
        text = " ".join((Path(__file__).resolve().parents[1] / "docs" / "product-mode.md").read_text(encoding="utf-8").split())
        for words in (
                "put in the order of what they save (the bytes the change took out of its files) over what they use "
                "(the largest share of a bound), the largest first, and before all of them the changes that the pictures "
                "do not show",
                "otherwise goes back to its author once",
                "goes back to its author as in any job, twice at most",
                "a layer that is within the bounds costs one, as before",
                "In visual mode the units of a layer that is outside the bounds are chosen by what each saves for what it "
                "uses of a bound"):
            self.assertIn(words, text)
        # The numbers the document names are the order's own.
        self.assertEqual((product.MAX_REPAIRS, product.MAX_TOGETHER), (2, 2))
        self.assertIn("after two such candidates the first unit of the order is kept alone", text)
        # Where the choice is made and where it is not (the two tests before this one).
        for words in (
                "The choice is made in one place: among the units of one layer that were written at the same time (%d at "
                "most" % product.GROUP,
                "Between layers, and between the groups of %d of one layer, there is no choice" % product.GROUP,
                "a later change that does not fit on top of them goes back to its author, twice at most, and is put back "
                "where that does not help, whatever it saves",
                "In a job with a quick command the layers are compared with the quick command alone, so the choice reads "
                "the quick command's shares and not the film's",
                "the changes are put on again one at a time in the order they were written, each kept where the candidate "
                "stays within the bounds and put back whole where it does not: none is measured alone and none goes back "
                "to its author",
                "This is a limit of the order as it stands"):
            self.assertIn(words, text)
        self.assertIn("never more than `n * (2 + %d) + %d` renders" % (product.MAX_REPAIRS, product.MAX_TOGETHER), text)
        self.assertEqual(product.most_comparisons(7), 7 * (2 + product.MAX_REPAIRS) + product.MAX_TOGETHER)

    def test_every_state_of_a_layer_that_is_fitted_has_one_next_step(self):
        # A worker that dies after every step: the next session finds the same step, also in the middle of the choice.
        job = VisualJob(authors={"unit-a": reduced("a", 0.6, drop=2), "unit-b": reduced("b", 0.5, drop=6),
                                 "unit-c": reduced("c", 0.2, drop=4)},
                        repairs={"unit-a": [model.wrong] * 8})
        self.assertIs(self.play(job, resume_each=True), model.strategies.DONE)
        self.assertEqual(self.kept(), {"unit-driver": 0, "unit-b": 0.5, "unit-c": 0.2})

    def test_what_a_comparison_says_is_used_and_what_a_change_saved(self):
        self.assertEqual(product.used({"commands": [{"share": 0.25}, {"share": 0.75}, {"status": "identical"}, None]}), 0.75)
        self.assertEqual(product.used({"commands": [{"status": "identical"}]}), 0)
        self.assertEqual(product.used({}), 0)
        self.assertEqual(product.used({"commands": [{"share": True}, {"share": "2"}]}), 0)  # no numbers

    def test_what_a_change_saved_is_read_from_the_sizes_of_the_files_the_two_candidates_hold(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        held = {"candidate-1": {"a.c": "x" * 100, "b.c": "y" * 40, "gone.c": "z" * 7},
                "candidate-2": {"a.c": "x" * 60, "b.c": "y" * 45, "new.c": "n" * 5}}
        for name, files in held.items():
            for path, text in files.items():
                (base / "candidates" / ("attempt-" + name)).mkdir(parents=True, exist_ok=True)
                (base / "candidates" / ("attempt-" + name) / path).write_text(text)
        state = types.SimpleNamespace(job_dir=base)
        with patch.object(product, "_record", lambda state, name: {"archive": {"attempt": "attempt-" + name}}):
            saved = lambda *paths: product.saved(state, "candidate-2", "candidate-1", paths)
            self.assertEqual(saved("a.c"), 40)             # what the change took out of the file
            self.assertEqual(saved("b.c"), -5)             # a file that grew counts against it
            self.assertEqual(saved("a.c", "b.c"), 35)
            self.assertEqual(saved("gone.c"), 7)           # a file the candidate no longer has: all of it
            self.assertEqual(saved("new.c"), -5)           # a file the base did not have: none of it was there
            self.assertEqual(saved("neither.c"), 0)
            self.assertEqual(saved(), 0)


class FilmShowsMore(VisualJob):
    """The same job, where the delivered command's pictures show every change half again as much as the quick
    command's do (a larger picture, more frames)."""

    def compare_product(self, tier, hidden=True):
        self.shown = 1.5 if tier == "full" else 1
        return super().compare_product(tier, hidden)

    def share(self, files):
        return round(self.shown * super().share(files), 6)


if __name__ == "__main__":
    unittest.main()
