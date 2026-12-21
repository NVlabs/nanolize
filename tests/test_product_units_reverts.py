# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A revert of the layer of repeated passages is no unit's change put back.

The order lays a group's change and puts it back with revert_product_changes, the tool that puts a unit's
changes back, and a group's files are several units'. Two readers of a job's journal say what was put back
of a unit: the delivery's rows (product_result.units) and the run page's unit states
(run_dashboard._unit_states). Both go by one rule, product_result.layer_reverts.

The journals of the layer are made here by the real order on the in-memory job of
tests/test_product_strategy.py, one for each shape of revert the layer leaves; those that have to stand
alone are written by hand in the journal's shape.
"""
from __future__ import annotations

import hashlib
import unittest
from unittest.mock import patch

import test_product_fit as fit
import test_product_strategy as model
from nanolize import product_result, run_dashboard
from nanolize.strategies import product

TIED = [["unit-driver", "unit-a", "unit-c"], ["unit-b"]]
NEED = ("render.sh", "a.c", "b.c", "c.c")
FIND = {"kind": "op", "tool": "find_repeated_passages", "status": "ok", "params": {},
        "result": {"outcome": "done", "candidate": "candidate-1", "groups": [model.SHARED]}}
NONE = {"kind": "op", "tool": "find_repeated_passages", "status": "ok", "params": {},
        "result": {"outcome": "none", "candidate": "candidate-1"}}
SETTLE = {"kind": "op", "tool": "settle_repeated_passages", "status": "ok", "params": {},
          "result": {"outcome": "done", "candidate": "candidate-2", "kept": ["passages-1"]}}
START = {"kind": "op", "tool": "start_from_original", "status": "ok", "params": {"level": "wide"},
         "result": {"outcome": "done", "candidate_id": "candidate-3"}}
NOBODY, PENDING = dict.fromkeys(model.UNITS, ("unchanged", 0)), dict.fromkeys(model.UNITS, ("pending", 0))


def revert(files, unit=None, to="candidate-1"):
    """A revert that returned, as the journal holds it: of ``files``, to what the candidate ``to`` holds."""
    named = {"unit": unit} if unit else {}
    return {"kind": "op", "tool": "revert_product_changes", "status": "ok",
            "params": {"files": files, "candidate_id": to, "reason": "a reason", **named},
            "result": {"outcome": "done", "candidate_id": "candidate-9", "files": files, **named}}


def inventory(files):
    return {name: {"tokens": len(text.split()), "sha256": hashlib.sha256(text.encode()).hexdigest()}
            for name, text in files.items()}


def rows(history, held=None):
    """The delivery's word on each unit, (state, reverted_files), of a delivery of the files ``held`` (None: the
    original's). (This model's authors write a word into a file they change, so a changed unit is ``changed``.)"""
    original = {name: model.ORIGINAL[name] for name in NEED}
    listed = [{"id": unit, "files": files} for unit, files in model.UNITS.items()]
    said = product_result.units(listed, {"inventory": inventory(original)},
                                {"code": {"inventory": inventory(held or original)}}, history)
    return {row["id"]: (row["state"], row["reverted_files"]) for row in said}


def states(history):
    """The run page's word on each unit, (state, reverted_files)."""
    known = [{"id": unit, "files": len(files), "_files": set(files)} for unit, files in model.UNITS.items()]
    return {unit: (said["state"], said["reverted_files"]) for unit, said in run_dashboard._unit_states(known, history, {}).items()}


def named(history):
    """The ``unit`` of each revert of ``history``, in order (None: it names none)."""
    return [line["params"].get("unit") for line in history if line["tool"] == "revert_product_changes"]


class LayerRevertsTests(unittest.TestCase):
    def play(self, job):
        """``job`` driven to its delivery by the real order (tests/test_product_strategy.py: Order.play)."""
        if hasattr(job, "saved"):
            item = patch.object(product, "saved", job.saved)
            item.start()
            self.addCleanup(item.stop)
        self.assertIs(model.Order.play(self, job), model.strategies.DONE)
        return job

    def layer(self, job):
        """The journal up to the settle, and the files the job held there."""
        place = next(index for index, line in enumerate(job.history) if line["tool"] == "settle_repeated_passages")
        return job.history[:place + 1], job.candidates[job.history[place]["candidate"]]

    def same(self, history, held=None):
        """Both readers say the same of every unit: whether it is reverted, and how many of its files were put back."""
        result, page = rows(history, held), states(history)
        self.assertEqual({unit: (said[0] == "reverted", said[1]) for unit, said in result.items()},
                         {unit: (said[0] == "reverted", said[1]) for unit, said in page.items()})

    def test_groups_taken_one_at_a_time_in_the_open_layer_leave_no_unit_reverted(self):
        # An exact job: two groups written at once, the product differs. The order goes back to what rendered it (a
        # revert that names no unit and every group's files), lays each group alone (a revert that names the group)
        # and puts back the one that alters the product (a revert that names the group). The first group is kept.
        job = self.play(model.Job(groups=[model.SHARED, model.OTHER], tied_layers=TIED,
                                  authors={"passages-2": model.shares_wrong, "unit-a": model.smaller, "unit-b": model.nothing,
                                           "unit-c": model.nothing, "unit-driver": model.nothing},
                                  repairs={"passages-2": [model.nothing, model.nothing]}))
        layer, held = self.layer(job)
        self.assertEqual(named(layer), [None, "passages-1", "passages-2", "passages-2"])
        self.assertEqual(named(job.history), named(layer))  # (no unit's change was put back afterwards)
        # Right after the settle no unit's author was called: no unit is reverted, and no file of one was put back.
        self.assertEqual(held["a.c"], "scene a shared")  # (the job holds the kept group's change)
        self.assertEqual(states(layer), PENDING)
        self.assertEqual(rows(layer, held), {"unit-driver": ("unchanged", 0), "unit-a": ("changed", 0),
                                             "unit-b": ("changed", 0), "unit-c": ("unchanged", 0)})
        self.same(layer, held)
        # At the delivery: unit-a's own reduction is kept beside the group's, and the authors of the units of the
        # group that was put back changed nothing. None of them is a unit whose change was put back.
        self.assertEqual(job.candidates[job.delivered]["a.c"], "scene a shared smaller")
        self.assertEqual(rows(job.history, job.candidates[job.delivered]),
                         {"unit-driver": ("unchanged", 0), "unit-a": ("changed", 0), "unit-b": ("changed", 0),
                          "unit-c": ("unchanged", 0)})
        self.assertEqual({said[1] for said in states(job.history).values()}, {0})
        self.assertNotIn("reverted", {said[0] for said in states(job.history).values()})
        self.same(job.history, job.candidates[job.delivered])

    def test_groups_fitted_in_a_job_that_compares_visually_leave_no_unit_reverted(self):
        # Each group within the bounds alone, outside them together (tests/test_product_fit.py): the order brings the
        # job to the candidate each trial stands on (reverts that name no unit), lays a group alone or on what is
        # kept (reverts that name the group), and puts the second back (one that names the group).
        job = self.play(fit.VisualJob(groups=[model.SHARED, model.OTHER], tied_layers=TIED,
                                      authors={"passages-1": fit.shared(0.6, 3), "passages-2": fit.shared(0.6, 2)},
                                      repairs={"passages-2": [model.nothing]}))
        layer, held = self.layer(job)
        self.assertEqual(named(layer), [None, "passages-1", None, "passages-2", None, "passages-2", "passages-2"])
        self.assertEqual(named(job.history), named(layer))
        self.assertEqual(states(layer), PENDING)
        self.assertEqual(rows(layer, held), {"unit-driver": ("unchanged", 0), "unit-a": ("reduced", 0),
                                             "unit-b": ("reduced", 0), "unit-c": ("unchanged", 0)})
        self.same(layer, held)
        # Every unit's author then reduced its unit, and every reduction is delivered: the second group was laid on
        # and taken off again, and no file of a unit whose own reduction the delivery holds is said to be put back.
        delivered = job.candidates[job.delivered]
        self.assertEqual({name: delivered[name] for name in NEED},
                         {"render.sh": "driver smaller", "a.c": "scen smaller", "b.c": "scen smaller", "c.c": "scene c smaller"})
        self.assertNotIn("shared_2.inc", delivered)
        self.assertEqual(rows(job.history, delivered), dict.fromkeys(model.UNITS, ("changed", 0)))
        self.assertEqual({said[1] for said in states(job.history).values()}, {0})

    def test_a_job_whose_time_ends_inside_the_layer_leaves_no_unit_reverted(self):
        # The time holds no further comparison: the order brings the job back to the first candidate by a revert
        # that names no unit, while the layer is open, and delivers that. No unit's author was ever called.
        job = self.play(model.Job(groups=[model.SHARED], layers=[["unit-driver"]], left=110 + 100))
        self.assertEqual(named(job.history), [None])
        self.assertNotIn("settle_repeated_passages", [line["tool"] for line in job.history])
        self.assertEqual(job.candidates[job.delivered], {name: model.ORIGINAL[name] for name in NEED})
        self.assertEqual(rows(job.history), NOBODY)
        self.assertEqual(states(job.history), PENDING)

    def test_a_group_laid_alone_or_put_back_after_the_settle_is_no_unit_s(self):
        # At the delivered size the order lays a group's change alone from the candidate the settle ran on, and puts
        # it back to another where it alters the product: both name the group, whose files are several units'.
        files = ["a.c", "b.c", "shared_1.inc"]
        for name, history in (("laid alone", [FIND, SETTLE, revert(files, "passages-1", to="candidate-2")]),
                              ("put back", [FIND, SETTLE, revert(files, "passages-1", to="candidate-2"),
                                            revert(files, "passages-1", to="candidate-7")])):
            with self.subTest(name):
                self.assertEqual(product_result.layer_reverts(history), set(range(2, len(history))))
                self.assertEqual(rows(history), NOBODY)
                self.assertEqual(states(history), PENDING)

    def test_a_group_put_back_at_the_delivered_size_before_the_settle_leaves_the_units_own_reductions(self):
        # An order that holds the layer to the delivered commands before any unit is worked on puts back a group
        # whose change shows only at that size by three reverts, all before the settle: back to what rendered the
        # product (no unit, the group's files), the group alone (its id), the group put back (its id). Every unit's
        # author then reduces its unit, and the delivery holds each reduction: no file of one was put back.
        files = ["a.c", "b.c", "shared_1.inc"]
        authors = {"kind": "op", "tool": "run_parallel_agents", "status": "ok", "outcome": "done",
                   "params": {"group": "split", "requests": [{"role": "implement", "capabilities": [unit]} for unit in model.UNITS]},
                   "result": {"requests": [{"request": number, "status": "completed",
                                            "changes": {"added": 0, "modified": 1, "removed": 0}}
                                           for number, _ in enumerate(model.UNITS, 1)]}}
        history = [FIND, revert(files), revert(files, "passages-1", to="candidate-2"),
                   revert(files, "passages-1", to="candidate-3"),
                   {**SETTLE, "result": {"outcome": "done", "candidate": "candidate-4", "kept": [], "unchanged": ["passages-1"]}},
                   authors]
        delivered = {name: model.ORIGINAL[name] + " smaller" for name in NEED}
        self.assertEqual(product_result.layer_reverts(history), {1, 2, 3})
        self.assertEqual(rows(history, delivered), dict.fromkeys(model.UNITS, ("changed", 0)))
        self.assertEqual(states(history), dict.fromkeys(model.UNITS, ("reduced", 0)))
        self.same(history, delivered)

    def test_a_unit_s_own_change_that_the_order_puts_back_after_the_layer_is_reverted(self):
        # At the quick size: unit-c's change alters the product, its author does not mend it, and it is put back.
        quick = self.play(model.Job(groups=[model.SHARED], tied_layers=TIED, repairs={"unit-c": [model.nothing, model.nothing]},
                                    authors={"unit-c": model.wrong, "unit-driver": model.smaller, "unit-a": model.nothing,
                                             "unit-b": model.nothing}))
        # At the delivered size: the group is laid alone and stays, unit-c's change alters what that size shows.
        layers = [["unit-driver"], ["unit-a", "unit-c"], ["unit-b"]]
        full = self.play(model.Job(groups=[model.SHARED], layers=layers, tied_layers=layers,
                                   authors={"unit-c": model.large_only, "unit-driver": model.smaller, "unit-a": model.nothing,
                                            "unit-b": model.nothing}))
        self.assertIn("passages-1", named(full.history))  # (the group's own revert stands in that journal)
        for name, job in (("quick", quick), ("delivered size", full)):
            with self.subTest(name):
                self.assertEqual(named(job.history)[-1], "unit-c")
                held = job.candidates[job.delivered]
                self.assertEqual((held["c.c"], held["a.c"]), ("scene c", "scene a shared"))  # (the group's change is kept)
                self.assertEqual(rows(job.history, held)["unit-c"], ("reverted", 1))
                self.assertEqual(states(job.history)["unit-c"], ("reverted", 1))

    def test_a_revert_that_is_not_the_layer_s_puts_a_unit_s_change_back(self):
        gone, page = {**NOBODY, "unit-c": ("reverted", 1)}, {**PENDING, "unit-c": ("reverted", 1)}
        for name, history in (
                ("names a unit while the layer is open", [FIND, revert(["c.c"], "unit-c")]),
                ("names no unit, after the settle", [FIND, SETTLE, revert(["c.c"])]),
                ("names the unit, after the settle", [FIND, SETTLE, revert(["c.c"], "unit-c")]),
                ("a job without the layer", [revert(["c.c"])]),
                ("a find that named no group opens no layer", [NONE, revert(["c.c"])]),
                ("a find that did not return opens none", [{**FIND, "status": "blocked"}, revert(["c.c"])]),
                ("a line that is no operation opens none", [{**FIND, "kind": "note"}, revert(["c.c"])]),
                ("a first candidate laid again ends what was found", [FIND, START, revert(["c.c"])])):
            with self.subTest(name):
                self.assertEqual(product_result.layer_reverts(history), set())
                self.assertEqual(rows(history), gone)
                self.assertEqual(states(history), page)
                self.same(history)

    def test_both_readers_go_by_the_one_rule(self):
        # Whatever the rule calls the layer's own, neither reader counts; what it does not, both count.
        history = [revert(["c.c"], "unit-c"), revert(["a.c"])]
        self.assertEqual((rows(history)["unit-c"], rows(history)["unit-a"]), (("reverted", 1), ("reverted", 1)))
        self.assertEqual((states(history)["unit-c"], states(history)["unit-a"]), (("reverted", 1), ("reverted", 1)))
        with patch.object(product_result, "layer_reverts", lambda history: {0}):
            self.assertEqual((rows(history)["unit-c"], rows(history)["unit-a"]), (("unchanged", 0), ("reverted", 1)))
            self.assertEqual((states(history)["unit-c"], states(history)["unit-a"]), (("pending", 0), ("reverted", 1)))

    def test_the_rule_reads_any_record(self):
        odd = [{"tool": "find_repeated_passages", "status": "ok", "result": {"groups": "all"}},
               {"tool": "revert_product_changes", "status": "ok", "params": {"files": ["a.c"]}},
               {"tool": "find_repeated_passages", "status": "ok", "result": {"groups": [7, {"id": ["x"]}, {"id": "passages-9"}]}},
               {"tool": "revert_product_changes", "status": "ok", "params": {"unit": ["passages-9"]}, "result": "none"},
               {"tool": "revert_product_changes", "status": "ok", "params": {"unit": "passages-9", "files": "everything"}},
               {"tool": "revert_product_changes", "status": "error", "params": {"unit": "passages-9"}}]
        self.assertEqual(product_result.layer_reverts(odd), {3, 4})
        self.assertEqual(product_result.layer_reverts(None), set())


if __name__ == "__main__":
    unittest.main()
