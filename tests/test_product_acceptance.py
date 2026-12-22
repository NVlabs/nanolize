# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Acceptance and delivery of a product job: a job whose manifest declares a ``product`` (render
commands and their output files) is judged by what its declared commands render on the current code.

The evidence is the ``product`` observation the comparison of the renders saves (compare_product):
here hand-made ones, in the shape the comparison writes. Every declared command decides: the probe,
the full ones and the hidden ones a job drew. A job without a ``product`` is judged exactly as it
was. The deliveries of real product jobs, by the job's own tools, are in
tests/test_product_delivery.py."""
import copy
import json
import tempfile
import types
import unittest
import unittest.mock
from pathlib import Path

import test_job_acceptance as ordinary
import test_job_tools as tools
from nanolize import product_result, product_tolerance
from nanolize.job_tools import Refused, acceptance, ledger, product

DIFFERS, MISSING, UNSTABLE = "product_not_identical", "product_not_compared", "unstable_observations"
COMMANDS = [
    {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "64"], "outputs": ["out/film-64.mp4"],
     "cpus": 1, "gpus": 0, "timeout": 600},
    {"id": "film", "tier": "full", "argv": ["./render.sh", "384"], "outputs": ["out/film-384.mp4"],
     "cpus": 8, "gpus": 0, "timeout": 900, "env": {"RENDER_KEY": "an-environment-value"}},
    {"id": "trailer", "tier": "full", "argv": ["./render.sh", "--trailer"], "outputs": ["out/trailer.mp4", "out/trailer.wav"],
     "cpus": 8, "gpus": 0, "timeout": 900}]
TIER = {command["id"]: command["tier"] for command in COMMANDS}
BLOCK = {"kind": "video", "build": [{"argv": ["make"], "timeout": 900, "network": True}], "env": {}, "commands": COMMANDS}
CONFIG = {"product": BLOCK}
BINDING = {"candidate": "candidate-2", "commit": "2" * 40, "content_sha256": "2" * 64}
MEASURED = {"ruler": "product", "tokenizer": {"encoding": "cl100k_base"},
            "original": {"complete": True, "whole": True, "total_tokens": 900, "inventory": {}, "excluded_files": {}},
            "code": {"complete": True, "whole": True, "total_tokens": 600, "inventory": {}, "excluded_files": {}}}


def row(name, status="identical", **fields):
    tier = TIER.get(name, "hidden")
    return {"id": name, "tier": tier, "status": status, "bytes_equal": status == "identical", "seconds": 2.5, **fields}


def observation(*rows, tier="full", match="exact", candidate="candidate-2"):
    held = acceptance.PRODUCT_HELD[match]
    statuses = [item.get("status") for item in rows if isinstance(item, dict)]
    outcome = ("not_built" if "not_built" in statuses else "different" if any(status not in held for status in statuses)
               else "within_tolerance" if "within_tolerance" in statuses
               else "within_bounds" if "within_bounds" in statuses else "identical")
    return {"kind": "product", "tier": tier, "candidate": candidate, "match": match, "commands": list(rows),
            "outcome": outcome}


def every(status="identical", match="exact", **changed):
    """A comparison of every command of the block: each ``status``, but those ``changed`` says otherwise."""
    return observation(*(row(name, changed.get(name.replace("-", "_"), status)) for name in TIER), match=match)


IDENTICAL = every()


def evaluate(profile="delivery", config=CONFIG, **evidence):
    given = dict(binding=BINDING, verification=None, checks=None, installation=None, coverage=None, baseline=None,
                 selected=BINDING["candidate"], unstable=[], product=[IDENTICAL], measurement=MEASURED,
                 product_match="exact")
    return acceptance.evaluate_acceptance(config, {}, profile, **{**given, **evidence})


def status(report):
    return acceptance.delivery(CONFIG, report)["outcome"]


class ProductAcceptanceTests(unittest.TestCase):
    def test_every_declared_command_identical_is_a_passed_report_and_a_succeeded_delivery(self):
        report = evaluate()
        self.assertEqual((report["outcome"], report["gaps"], report["failed"], report["details"]),
                         ("passed", [], False, {}))
        self.assertEqual(status(report), "succeeded")
        self.assertEqual(report["product"], {"match": "exact", "commands": [
            {"id": "film-small", "tier": "probe", "status": "identical"},
            {"id": "film", "tier": "full", "status": "identical"},
            {"id": "trailer", "tier": "full", "status": "identical"}]})
        self.assertEqual(report["binding"], BINDING)
        # What a report of a product job does not prove is said in its own words.
        self.assertEqual(report["limitations"], acceptance.PRODUCT_LIMITATIONS)
        self.assertNotEqual(acceptance.PRODUCT_LIMITATIONS, acceptance.LIMITATIONS)

    def test_a_render_within_tolerance_holds_the_product_only_under_a_contract_sealed_with_a_tolerance(self):
        tolerated = evaluate(product=[every(match="tolerance", film="within_tolerance")], product_match="tolerance")
        self.assertEqual((tolerated["outcome"], status(tolerated), tolerated["product"]["match"]),
                         ("passed", "succeeded", "tolerance"))
        # The same rows under a contract that asks for equal renders are a render that differs.
        exact = evaluate(product=[every(film="within_tolerance")])
        self.assertEqual((exact["gaps"], exact["failed"], status(exact)), ([DIFFERS], True, "delivered_with_failures"))
        self.assertEqual(exact["details"][DIFFERS], {"failed": True, "match": "exact",
                                                     "commands": {"within_tolerance": ["film"]}, "closable": True})

    def test_a_render_within_the_bounds_holds_the_product_only_under_a_contract_sealed_as_visual(self):
        looked = evaluate(product=[every(match="visual", film="within_bounds")], product_match="visual")
        self.assertEqual((looked["outcome"], status(looked), looked["product"]["match"]), ("passed", "succeeded", "visual"))
        # The same rows under a contract that asks for equal renders, or one sealed with a tolerance, are a render
        # that differs; and so is a render within a tolerance under a contract that is held visually.
        for match, said in (("exact", "within_bounds"), ("tolerance", "within_bounds"), ("visual", "within_tolerance")):
            other = evaluate(product=[every(match=match, film=said)], product_match=match)
            self.assertEqual((other["gaps"], other["failed"], status(other)), ([DIFFERS], True, "delivered_with_failures"), match)
            self.assertEqual(other["details"][DIFFERS], {"failed": True, "match": match, "commands": {said: ["film"]},
                                                         "closable": True})

    def test_a_command_that_differs_was_not_built_or_failed_is_a_failure_named_by_what_was_observed(self):
        for observed in ("different", "not_built", "failed"):
            report = evaluate(product=[every(film=observed)])
            self.assertEqual((report["outcome"], report["gaps"], report["failed"]), ("incomplete", [DIFFERS], True), observed)
            self.assertEqual(report["details"][DIFFERS]["commands"], {observed: ["film"]})
            self.assertEqual(status(report), "delivered_with_failures", observed)
        both = evaluate(product=[every(film="different", trailer="not_built")])
        self.assertEqual(both["details"][DIFFERS]["commands"], {"different": ["film"], "not_built": ["trailer"]})
        # In tolerance mode too: a render outside the tolerance is a render that differs.
        outside = evaluate(product=[every(match="tolerance", film="different")], product_match="tolerance")
        self.assertEqual((outside["gaps"], outside["details"][DIFFERS]["match"]), ([DIFFERS], "tolerance"))

    def test_every_declared_command_decides_the_probe_and_the_hidden_ones_as_the_full_ones(self):
        # The quick command is a declared command of the product: the delivered code renders it differently.
        probe = evaluate(product=[every(film_small="different")])
        self.assertEqual((probe["gaps"], probe["failed"], probe["details"][DIFFERS]["commands"], status(probe)),
                         ([DIFFERS], True, {"different": ["film-small"]}, "delivered_with_failures"))
        # Not compared on this content: the full commands alone do not make a succeeded delivery.
        unlooked = evaluate(product=[observation(row("film"), row("trailer"))])
        self.assertEqual((unlooked["gaps"], unlooked["details"][MISSING]["commands"], status(unlooked)),
                         ([MISSING], ["film-small"], "completed_with_gaps"))
        # The commands a job drew at the freeze, which no author saw, are declared commands of its contract.
        hidden = ["hidden-1", "hidden-2"]
        seen = [IDENTICAL, observation(row("hidden-1"), row("hidden-2", "different"))]
        report = evaluate(product=seen, product_hidden=hidden)
        self.assertEqual((report["gaps"], report["details"][DIFFERS]["commands"]), ([DIFFERS], {"different": ["hidden-2"]}))
        self.assertEqual(report["product"]["commands"][3:], [{"id": "hidden-1", "tier": "hidden", "status": "identical"},
                                                             {"id": "hidden-2", "tier": "hidden", "status": "different"}])
        absent = evaluate(product_hidden=hidden)
        self.assertEqual(absent["details"][MISSING], {"failed": False, "commands": hidden, "compared": 3, "declared": 5,
                                                      "closable": True})
        self.assertEqual(evaluate(product=[IDENTICAL, observation(row("hidden-1"), row("hidden-2"))],
                                  product_hidden=hidden)["outcome"], "passed")
        # A row of a hidden command a contract does not hold is a row of no declared command.
        self.assertEqual(evaluate(product=[IDENTICAL, observation(row("hidden-9", "different"))])["outcome"], "passed")

    def test_a_command_without_a_comparison_on_this_code_is_missing_evidence_and_never_a_failure(self):
        for rows in ([row("film-small"), row("film")], [row("film-small"), row("film"), row("trailer", "not_compared")]):
            report = evaluate(product=[observation(*rows)])
            self.assertEqual((report["gaps"], report["failed"]), ([MISSING], False))
            self.assertEqual(report["details"][MISSING], {"failed": False, "commands": ["trailer"], "compared": 2,
                                                          "declared": 3, "closable": True})
            self.assertEqual(status(report), "completed_with_gaps")
        # One command differs and the others were not compared: both are said, and the delivery is one with failures.
        mixed = evaluate(product=[observation(row("film", "different"))])
        self.assertEqual((mixed["gaps"], mixed["failed"], status(mixed)), ([DIFFERS, MISSING], True, "delivered_with_failures"))
        # A block that declares no command has nothing that was compared.
        empty = evaluate(config={"product": {**BLOCK, "commands": []}}, product=[])
        self.assertEqual(empty["details"][MISSING], {"failed": False, "commands": [], "compared": 0, "declared": 0,
                                                     "closable": True})

    def test_nothing_is_delivered_where_no_declared_command_was_compared_on_this_code(self):
        for compared in (None, [], [observation(row("film", "not_compared"))]):
            report = evaluate(product=compared)
            self.assertEqual(report["details"][MISSING], {"failed": False, "commands": ["film-small", "film", "trailer"],
                                                          "compared": 0, "declared": 3, "closable": True})
            decided = acceptance.delivery(CONFIG, report)
            self.assertEqual((decided["outcome"], decided["reason"]),
                             ("blocked", acceptance.UNDELIVERABLE[MISSING]))
            self.assertIn("compare_product", decided["reason"])
        # Without a candidate the first reason is that one, as for every job.
        nothing = acceptance.delivery(CONFIG, evaluate(binding={"candidate": None}, selected=None, product=None))
        self.assertEqual(nothing["reason"], "No candidate to deliver: save one and compare it first")
        # No candidate is never the selected one, whatever the head says.
        self.assertIn("candidate_not_selected", evaluate(binding={"candidate": None}, selected=None)["gaps"])

    def test_the_newest_row_of_a_command_decides_and_a_status_the_code_does_not_know_is_never_skipped(self):
        first = observation(row("film-small"), row("film"))
        again = observation(row("trailer"))  # the other command alone: it stands beside the others' earlier render
        self.assertEqual(evaluate(product=[first, again])["outcome"], "passed")
        self.assertEqual(evaluate(product=[again, first])["outcome"], "passed")
        # A later comparison that says it did not compare a command leaves its earlier row standing.
        partial = observation(row("film"), row("trailer", "not_compared"))
        self.assertEqual(evaluate(product=[IDENTICAL, partial])["outcome"], "passed")
        # The newest row says whether the product is held now: a render that failed twice and then differs, differs.
        thrice = [every(film="failed"), observation(row("film", "failed")), observation(row("film", "different"))]
        self.assertEqual(evaluate(product=thrice)["details"][DIFFERS]["commands"], {"different": ["film"]})
        # A status this code does not know, after a pass on the same code: the newest thing said of the command
        # cannot be read, so the pass does not stand. It is no row: the command was not compared.
        for strange in ("crashed", "timed_out", "IDENTICAL", "identical ", None, 7, ["identical"], {"status": "identical"}):
            report = evaluate(product=[IDENTICAL, observation({**row("film"), "status": strange})])
            self.assertEqual((report["outcome"], report["gaps"], report["details"][MISSING]["commands"]),
                             ("incomplete", [MISSING], ["film"]), strange)
            self.assertEqual(report["product"]["commands"][1], {"id": "film", "tier": "full", "status": "not_compared"})
            self.assertEqual(status(report), "completed_with_gaps")
        # Alone such a row is no comparison either, and a later row the code knows is read again.
        self.assertEqual(evaluate(product=[observation(row("film-small"), row("trailer"), row("film", "rendered"))])["gaps"], [MISSING])
        self.assertEqual(evaluate(product=[IDENTICAL, observation(row("film", "crashed")), observation(row("film"))])["outcome"],
                         "passed")
        # A row of a command the contract does not declare is no evidence of anything, and a row whose id is no id
        # is no row.
        stray = observation({"id": "bonus", "tier": "full", "status": "different"}, {"id": ["film"], "status": "different"})
        self.assertEqual(evaluate(product=[IDENTICAL, stray])["outcome"], "passed")

    def test_the_statuses_acceptance_reads_are_the_ones_the_comparison_writes(self):
        # One list: a status compare_product can write that acceptance did not know would be skipped or misread.
        self.assertIs(product.STATUSES, product_result.STATUSES)
        self.assertIs(acceptance.PRODUCT_HELD, product_result.HELD)
        self.assertEqual(product_result.STATUSES, ("identical", "within_tolerance", "within_bounds", "different", "not_built",
                                                   "failed", "not_compared"))
        self.assertEqual(product_result.MATCHES, ("exact", "tolerance", "visual"))
        self.assertEqual(product_result.HELD["visual"], ("identical", "within_bounds"))
        self.assertEqual(set(product_result.HELD), set(product_result.MATCHES))
        for held in product_result.HELD.values():
            self.assertLess(set(held), set(product_result.STATUSES) - {"not_compared"})
        # Each of them is read: it holds, it fails, or it compared nothing; none falls through as unknown.
        own = {"within_tolerance": "tolerance", "within_bounds": "visual"}  # the match such a status holds under
        for said in product_result.STATUSES:
            match = own.get(said, "exact")
            report = evaluate(product=[every(match=match, film=said)], product_match=match)
            expected = ([] if said in ("identical", *own) else [MISSING] if said == "not_compared" else [DIFFERS])
            self.assertEqual(report["gaps"], expected, said)
        # And the outcomes a comparison states are of the same words.
        self.assertLessEqual(set(product.OUTCOMES), set(product_result.STATUSES))

    def test_a_comparison_of_another_shape_is_no_evidence_and_never_an_error(self):
        odd = [7, "identical", None, ["rows"], {"match": "exact", "commands": 7}, {"match": "exact", "commands": "film"},
               {"match": "exact", "commands": {"film": "identical"}}, {"match": "exact", "commands": [7, None, "film", ["film"]]},
               {"match": ["exact"], "commands": [row("film", "different")]}, {"commands": [row("film", "different")]}]
        self.assertEqual(evaluate(product=[IDENTICAL, *odd])["outcome"], "passed")
        alone = evaluate(product=odd)
        self.assertEqual((alone["gaps"], alone["details"][MISSING]["compared"]), ([MISSING], 0))

    def test_a_command_that_rendered_the_product_and_something_else_on_one_code_is_unstable(self):
        # Rendering again until the product is held is never a pass, as for a check that failed and passed.
        differed = every(film="different")
        for failing in ("different", "failed", "not_built"):
            report = evaluate(product=[every(film=failing), observation(row("film"))])
            self.assertEqual((report["outcome"], report["gaps"], report["failed"]), ("incomplete", [UNSTABLE], False), failing)
            self.assertEqual(report["details"][UNSTABLE]["commands"], ["film"])
            self.assertEqual(status(report), "completed_with_gaps")
        # The other way round the product is not held now, and the code is unstable too.
        worse = evaluate(product=[IDENTICAL, differed])
        self.assertEqual((worse["gaps"], worse["failed"]), ([DIFFERS, UNSTABLE], True))
        # Whether a row holds is the contract's: within tolerance beside identical is two holds under a tolerance,
        # and a hold and a failure where equal renders are asked.
        mixed = [every(film="within_tolerance"), observation(row("film"))]
        self.assertEqual(evaluate(product=mixed)["gaps"], [UNSTABLE])
        for item in mixed:
            item["match"] = "tolerance"
        self.assertEqual(evaluate(product=mixed, product_match="tolerance")["outcome"], "passed")
        # The same result twice is no instability, and the probe's two results are one as a full command's are.
        self.assertEqual(evaluate(product=[differed, differed])["gaps"], [DIFFERS])
        probes = [IDENTICAL, observation(row("film-small", "different"), tier="probe"), observation(row("film-small"), tier="probe")]
        self.assertEqual(evaluate(product=probes)["details"][UNSTABLE]["commands"], ["film-small"])
        # Behavior is asked of the product: an unstable render is a gap of that profile too.
        self.assertEqual(evaluate("behavior", product=[differed, IDENTICAL])["gaps"], [UNSTABLE])

    def test_the_sealed_contract_says_how_renders_are_compared_and_without_it_nothing_is_evidence(self):
        tolerant = every(match="tolerance", film="within_tolerance")
        self.assertEqual(evaluate(product=[tolerant], product_match="tolerance")["outcome"], "passed")
        # A contract sealed for equal renders is not loosened by a comparison that says tolerance.
        strict = evaluate(product=[tolerant])
        self.assertEqual((strict["product"]["match"], strict["details"][MISSING]["compared"]), ("exact", 0))
        self.assertEqual(evaluate(product=[IDENTICAL, tolerant])["outcome"], "passed")
        # Nor does a later quick look that says tolerance turn the earlier rows into holds.
        looked = observation(row("film-small"), tier="probe", match="tolerance")
        self.assertEqual(evaluate(product=[every(film="within_tolerance"), looked])["gaps"], [DIFFERS])
        # A comparison that states no match was not made under the sealed contract.
        unstated = every()
        del unstated["match"]
        self.assertEqual(evaluate(product=[unstated])["details"][MISSING]["compared"], 0)
        # No readable sealed match: nothing is evidence of a held product, whatever a comparison says of itself.
        for said in (None, "strict", ["exact"]):
            for seen in ([IDENTICAL], [tolerant], [unstated]):
                report = evaluate(product=seen, product_match=said)
                self.assertEqual((report["product"]["match"], report["details"][MISSING]["compared"]), (None, 0))
                self.assertEqual(acceptance.delivery(CONFIG, report)["outcome"], "blocked")

    def test_a_product_job_reads_the_product_and_the_size_and_nothing_of_a_job_of_checks(self):
        expected = evaluate()
        regressed = {"status": "regressed", "verification_scope": "full", "issues": [{"code": "environment_changed"}],
                     "budget_status": "unverified", "obligation_ledger": {"summary": {"complete": False}}}
        failing = dict(verification=regressed, checks={"all_passed": False, "results": []},
                       installation={"status": "failed", "results": []}, coverage={"outcome": "incomplete", "issues": []},
                       baseline={"verification_status": "unverified"}, unstable=[{"id": "check-1"}], diagnostic=True,
                       baseline_problems=["No stable output comparison"], preparation={"recipes": 1, "not_passed": 1},
                       joins={"names": 3}, performance={"status": "failed"}, performance_repairs=2,
                       original={"summary": {"unverified": 4, "checks": 1, "tests": 4, "public": 4, "public_unverified": 4}})
        self.assertEqual(evaluate(**failing), expected)
        config = {**CONFIG, "installation_checks": [{"name": "smoke"}], "candidate_checks": [{"name": "owner"}],
                  "performance": {"enabled": True}}
        self.assertEqual(evaluate(config=config, **failing), expected)
        # Every gap such a report can have is the product's, the size's, or one of the job's own record.
        worst = evaluate(product=[observation(row("film", "different"))], measurement=None, selected=None,
                         unknowns=[{"id": "unknown-1", "capabilities": ["product"]}], **failing)
        self.assertEqual(worst["gaps"], [DIFFERS, MISSING, "code_size_not_measured", "unresolved_unknowns",
                                         "candidate_not_selected"])
        self.assertTrue(set(worst["gaps"]) | {UNSTABLE} == set(acceptance.PRODUCT_GAPS))

    def test_the_size_is_reported_has_no_target_and_is_never_a_failure_of_a_product_job(self):
        unsaid = {**MEASURED, "code": {key: value for key, value in MEASURED["code"].items() if key != "complete"}}
        # Both sides are asked: a size whose original was not counted is no size either.
        for measurement, reason in ((None, "not_measured"), ({**MEASURED, "code": {**MEASURED["code"], "complete": False}}, "incomplete"),
                                    ({**MEASURED, "original": {**MEASURED["original"], "complete": False}}, "incomplete"),
                                    ({"code": MEASURED["code"]}, "incomplete"),
                                    (unsaid, "incomplete"), ("measured", "incomplete")):
            report = evaluate(measurement=measurement)
            self.assertEqual((report["gaps"], report["failed"]), (["code_size_not_measured"], False))
            # Nothing of a target: a product job's size is not met or unmet.
            self.assertEqual(report["details"]["code_size_not_measured"], {"failed": False, "reason": reason, "closable": True})
            self.assertEqual(status(report), "completed_with_gaps")
            # Whether the product is held is asked without the size.
            self.assertEqual(evaluate("behavior", measurement=measurement)["outcome"], "passed")

    def test_the_selection_and_a_question_left_blocked_are_gaps_of_delivery_alone(self):
        unselected = evaluate(selected=None)
        self.assertEqual(unselected["details"], {"candidate_not_selected": {
            "failed": False, "candidate": "candidate-2", "selected": None, "closable": True}})
        self.assertIn("candidate_not_selected", evaluate(selected="candidate-1")["gaps"])
        blocked = evaluate(unknowns=[{"id": "unknown-3", "capabilities": ["unit-driver"]}])
        self.assertEqual(blocked["details"]["unresolved_unknowns"], {
            "failed": False, "count": 1, "unknowns": ["unknown-3"], "capabilities": ["unit-driver"], "closable": True})
        self.assertEqual(evaluate("behavior", selected=None, unknowns=[{"id": "unknown-3"}])["outcome"], "passed")
        with self.assertRaisesRegex(ValueError, "behavior or delivery"):
            evaluate("size")


class OrdinaryJobTests(unittest.TestCase):
    """A job whose manifest declares no product is judged as it was: on a recorded ledger of checks."""
    CHECKS = tools.MemoryTests.CHECKS
    setUp = tools.MemoryTests.setUp
    observe = tools.MemoryTests.observe
    compare = tools.MemoryTests.compare
    views = tools.MemoryTests.views
    binding = staticmethod(ordinary.UnstableObservationTests.binding)
    history = ordinary.UnstableObservationTests.history
    evaluate = ordinary.UnstableObservationTests.evaluate

    def test_the_names_and_the_order_of_the_gaps_and_the_evidence_of_a_job_of_checks_are_what_they_were(self):
        self.assertEqual(acceptance.GAPS, (
            "current_full_behavior_comparison_missing_or_failed", "original_retained_checks_not_passed",
            "owner_delivery_checks_not_passed", "installation_not_passed", "unstable_observations",
            "candidate_preparation_not_passed", "carried_joins_broken", "original_coverage_incomplete",
            "behavior_obligations_incomplete", "original_checks_not_verified", "performance_not_preserved",
            "performance_not_measured", "differential_counterexamples_unresolved",
            "code_size_not_measured", "unresolved_unknowns", "candidate_not_selected"))
        # A product job's report lists its own two first, then the four of that list that are of no check.
        self.assertEqual(acceptance.PRODUCT_GAPS, (DIFFERS, MISSING, UNSTABLE, "code_size_not_measured",
                                                   "unresolved_unknowns", "candidate_not_selected"))
        # The kinds of evidence of a job of checks are the four they were; a product job reads two of its own.
        self.assertEqual(acceptance.EVIDENCE, ("verification", "checks", "installation", "performance"))
        self.assertEqual(acceptance.PRODUCT_EVIDENCE, ("product", "measurement"))
        self.assertIsNone(acceptance.product_job(self.config))
        self.assertIsNone(acceptance.product_job({"product": None}))

    def test_a_job_without_a_product_reads_no_product_evidence(self):
        self.observe(1, a=False, b=True)
        self.observe(2, a=True, b=True)
        for candidate in (1, 2):
            for profile in ("behavior", "delivery"):
                before = self.evaluate(candidate, profile)
                # Product evidence handed to such a job, failing or passing, changes nothing of its report.
                for seen in ([every(film="different")], [IDENTICAL]):
                    self.assertEqual(self.evaluate(candidate, profile, product=seen, measurement=MEASURED,
                                                   product_match="exact", product_hidden=["hidden-1"]), before)
                self.assertFalse({DIFFERS, MISSING} & set(before["gaps"]))
                self.assertNotIn("product", before)
                self.assertEqual(before["limitations"], acceptance.LIMITATIONS)
        # And the report of such a job is the one a product job would not get: it has the gaps of checks.
        self.assertIn(acceptance.COMPARISON, self.evaluate(1)["gaps"])


ORIGINAL = {"total_tokens": 5000, "complete": True, "whole": True, "inventory": {
    "scenes/a.c": {"tokens": 1000, "sha256": "a" * 64}, "scenes/b.c": {"tokens": 800, "sha256": "b" * 64},
    "scenes/common.h": {"tokens": 200, "sha256": "c" * 64}, "render.sh": {"tokens": 100, "sha256": "d" * 64},
    "backend/unused.c": {"tokens": 2000, "sha256": "e" * 64}, "tools/inspect.py": {"tokens": 900, "sha256": "f" * 64}},
    "excluded_files": {"README.md": {"category": "link", "tokens": 0, "sha256": "1" * 64},
                       "backend/notes.txt": {"category": "not_text", "tokens": 0, "sha256": "2" * 64}}}
DELIVERED = {"ruler": "product", "tokenizer": {"encoding": "cl100k_base"}, "original": ORIGINAL,
             "code": {"complete": True, "total_tokens": 1500,
                      "inventory": {"scenes/a.c": {"tokens": 600, "sha256": "9" * 64},      # reduced
                                    "scenes/b.c": {"tokens": 800, "sha256": "b" * 64},      # the original's bytes
                                    "render.sh": {"tokens": 100, "sha256": "d" * 64}},
                      "excluded_files": {}}}                                               # scenes/common.h is gone
UNITS = [{"id": "unit-scene-a", "label": "scene a", "files": ["scenes/a.c"], "depends_on": ["shared-1"]},
         {"id": "unit-scene-b", "label": "scene b", "files": ["scenes/b.c"], "depends_on": ["shared-1"]},
         {"id": "shared-1", "label": "shared", "files": ["scenes/common.h"], "depends_on": []},
         {"id": "driver", "label": "driver", "files": ["render.sh"], "depends_on": []}]
CONTRACT = {"match": "exact", "trace": "strace", "need": ["render.sh", "scenes/a.c", "scenes/b.c", "scenes/common.h"],
            "commands": {"film-small": {"tier": "probe", "reference": {
                             "renders": 2, "frames": 24, "audio_units": 40, "picture": "64x32",
                             "outputs": {"out/film-64.mp4": {"digest": "c" * 64}}}},
                         "film": {"tier": "full", "reference": {
                             "renders": 2, "frames": 96, "audio_units": 173, "picture": "384x192",
                             "outputs": {"out/film-384.mp4": {"digest": "0" * 64, "frames": 96}}}},
                         "trailer": {"tier": "full", "reference": {
                             "renders": 2, "frames": 48, "audio_units": 0,
                             "outputs": {"out/trailer.mp4": {"digest": "3" * 64}}}}}}
TOLERANT = {**CONTRACT, "match": "tolerance"}
# What a freeze seals of what the film is held to (product_contract.seal_acceptance): a job held visually, and one
# whose owner asked for that and whose film is held frame for frame.
VISUAL = {**CONTRACT, "match": "visual",
          "acceptance": {"asked": "visual", "mode": "visual", "bounds": 1, "at": "pictures", "why": None}}
FALLEN = {**CONTRACT, "acceptance": {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "no_pictures"}}
NOT_USED = "visual acceptance was asked and is not used: the frames do not reach the encoder as picture files"
REVERTED = [{"tool": "revert_product_changes", "status": "ok", "params": {"unit": "unit-scene-b"},
             "result": {"outcome": "done", "files": ["scenes/b.c"], "unit": "unit-scene-b"}}]


def build(observations=(IDENTICAL,), **changes):
    given = dict(observations=list(observations), contract=CONTRACT, units_listed=UNITS, original=ORIGINAL,
                 measurement=DELIVERED, history=REVERTED)
    return product_result.build(BLOCK, **{**given, **changes})


def verdict(original, candidate):
    """A tolerance verdict's figures: what the original's own renders and the candidate differ by at most."""
    return {"within": True, "largest": {"original": original, "candidate": candidate}}


class ProductResultTests(unittest.TestCase):
    """The ``product`` block of a delivery's result, from the job's records alone."""

    def test_each_declared_command_is_listed_with_what_its_newest_comparison_and_the_sealed_contract_say(self):
        block = build()
        self.assertEqual((block["kind"], block["match"]), ("video", "exact"))
        self.assertEqual(block["commands"], [
            {"id": "film-small", "tier": "probe", "status": "identical", "bytes_equal": True, "frames": 24,
             "audio_units": 40, "seconds": 2.5, "picture": "64x32", "outputs": 1},
            {"id": "film", "tier": "full", "status": "identical", "bytes_equal": True, "frames": 96, "audio_units": 173,
             "seconds": 2.5, "picture": "384x192", "outputs": 1},
            {"id": "trailer", "tier": "full", "status": "identical", "bytes_equal": True, "frames": 48, "audio_units": 0,
             "seconds": 2.5, "picture": None, "outputs": 2}])
        # What the comparison's own row counts is read before the contract's.
        counted = build([observation(row("film", frames=97, audio_units=174, picture="640x320"), row("trailer"))])
        self.assertEqual([counted["commands"][1][key] for key in ("frames", "audio_units", "picture")], [97, 174, "640x320"])
        # A number the records do not hold is None, never a zero; a command nothing compared is said as that.
        bare = build([observation(row("film"))], contract={"match": "exact"})
        self.assertEqual([bare["commands"][1][key] for key in ("status", "frames", "audio_units", "picture")],
                         ["identical", None, None, None])
        self.assertEqual([item["status"] for item in bare["commands"]], ["not_compared", "identical", "not_compared"])
        # A status the code does not know is shown as no comparison, and a flag that is no flag as unknown.
        odd = build([observation(row("film", "rendered"), {**row("trailer"), "bytes_equal": "yes"})])["commands"]
        self.assertEqual((odd[1]["status"], odd[2]["status"], odd[2]["bytes_equal"]), ("not_compared", "identical", None))
        # Without a readable sealed contract nothing was compared under it: no status is shown as held.
        for unsealed in (None, {"match": "loose"}, ["exact"]):
            self.assertEqual({item["status"] for item in build(contract=unsealed)["commands"]}, {"not_compared"})
            self.assertIsNone(build(contract=unsealed)["match"])
        # A command whose id is not an id, and a tier that is none, are not shown as declared.
        strange = {**BLOCK, "commands": [{"id": "Film One", "tier": "full"}, {"id": "../film", "tier": "full"},
                                         {"id": 7, "tier": "full"}, {"id": "cut", "tier": "final", "outputs": ["a", "b"]}]}
        self.assertEqual(product_result.build(strange, observations=[], contract=CONTRACT)["commands"], [
            {"id": "cut", "tier": None, "status": "not_compared", "bytes_equal": None, "frames": None, "audio_units": None,
             "seconds": None, "picture": None, "outputs": 2}])

    def test_the_block_says_how_much_of_each_units_counted_code_never_ran_where_the_job_counted_it(self):
        kept = {"commands": ["film", "Not An Id", 7], "unrun": {"a.c": [{"name": "f", "line": 3}]},
                "lines": {"a.c": {"never": [[3, 4]], "ran": [[1, 2], [6, 9]], "whole": [[3, 5]]},
                          "b.c": {"never": [], "ran": [[1, 5]]}, "tool.py": {"whole": [[1, 9]]}, 3: {"never": [[1, 2]]}}}
        units = [{"id": "scene-a", "files": ["a.c", "tool.py", "look.glsl"]}, {"id": "scene-b", "files": ["b.c"]},
                 {"id": "notes", "files": ["README"]}, {"id": "no id!", "files": ["a.c"]}, "scene-c"]
        said = {"commands": ["film"], "counted": 13, "never": 2,
                "units": {"scene-a": {"files": 3, "spoken": 1, "counted": 8, "never": 2},
                          "scene-b": {"files": 1, "spoken": 1, "counted": 5, "never": 0},
                          "notes": {"files": 1, "spoken": 0, "counted": 0, "never": 0}}}
        self.assertEqual(product_result.never_ran(kept, units), said)
        # A record of an earlier form names its one command; without units the totals stand alone.
        self.assertEqual(product_result.never_ran({"command": "film", "lines": kept["lines"]}, None),
                         {**said, "units": {}})
        # No record, or one that speaks of no line whose code is counted: nothing is said, never a zero.
        for nothing in (None, {}, [], {"lines": []}, {"lines": {"tool.py": {"whole": [[1, 9]]}}}, {"unrun": kept["unrun"]}):
            self.assertIsNone(product_result.never_ran(nothing, units), nothing)
        # The block holds it only where there is something to say.
        self.assertEqual(build(units_listed=units, coverage=kept)["coverage"], said)
        self.assertNotIn("coverage", build())
        self.assertNotIn("coverage", build(coverage={"lines": {}}))

    def test_of_a_hidden_command_only_its_id_its_tier_and_how_its_comparison_ended_are_said(self):
        sealed = {**CONTRACT, "hidden": {"space": {"samples": 2, "commitment": "5" * 64},
                                         "commands": {"hidden-2": {"renders": 2, "outputs": [{"digest": "6" * 64}]},
                                                      "hidden-10": {"renders": 2, "outputs": [{"digest": "7" * 64}]},
                                                      "Hidden 3": {}}}}
        self.assertEqual(product_result.hidden(sealed), ["hidden-2", "hidden-10"])
        self.assertEqual(product_result.hidden(CONTRACT), [])
        told = observation({**row("hidden-2", "different"), "frames": 640, "audio_units": 9, "picture": "640x320",
                            "outputs": ["out/film-640.mp4"], "argv": ["./render.sh", "640"], "value": 640})
        block = build([IDENTICAL, told], contract=sealed)
        self.assertEqual(block["commands"][3:], [
            {"id": "hidden-2", "tier": "hidden", "status": "different", "bytes_equal": False, "frames": None,
             "audio_units": None, "seconds": None, "picture": None, "outputs": None},  # no seconds: they tell of the value
            {"id": "hidden-10", "tier": "hidden", "status": "not_compared", "bytes_equal": None, "frames": None,
             "audio_units": None, "seconds": None, "picture": None, "outputs": None}])
        text = json.dumps(block)
        for hidden in ("640", "5" * 64, "6" * 64, "7" * 64, "Hidden 3"):
            self.assertNotIn(hidden, text)

    def test_nothing_of_a_reference_an_argument_or_an_environment_value_enters_the_result(self):
        secret = {"digest": "5" * 64, "sha256": "6" * 64, "path": "/secret/reference/film.mp4", "argv": ["--key", "K"]}
        loud = observation(
            row("film-small"),
            {**row("film", "within_tolerance"), "reference": secret, "digest": "7" * 64, "picture": "/abs/olute",
             "frames": "96", "seconds": "fast",
             "difference": {"magnitude": {"largest_block_mean": 0.5, "note": "/secret/reference", "digest": "8" * 64},
                            "tolerance": {"/secret/out/film.mp4": {"within": True, "path": "/secret/out/film.mp4", "largest": {
                                "original": {"mean": 0.31, "digest": "b" * 64, "note": "/secret/x"},
                                "candidate": {"mean": 0.44, "step": "/secret/step", "rms": float("nan"), "peak": -1}}}},
                            "streams": [{"stream": 0, "type": "video", "units": [96, 96], "equal": 92, "sha256": "4" * 64}]}},
            row("trailer"), match="tolerance")
        contract = {**TOLERANT, "node": {"flags_sha256": "9" * 64},
                    "jitter": {"renders": 3, "largest_block_mean": 0.8, "reference": "/secret/reference", "digest": "a" * 64,
                               "Bad Key": 1, "nested": {"x": 1}, "e3b0c44298fc1c14": 3, "film_reference_mp4": 2,
                               "frames": float("nan"), "frames_differing": -4, "audio_units": True}}
        units = UNITS + [{"id": "../escape", "files": ["x"]}, {"id": "unit-out", "files": ["/etc/passwd", "../up", "ok.c"]}]
        text = json.dumps(build([loud], contract=contract, units_listed=units))
        for hidden in ("/secret", "/abs", "/etc/passwd", "../", "an-environment-value", "--trailer", "render.sh\", \"384",
                       "0" * 64, "3" * 64, "4" * 64, "5" * 64, "6" * 64, "7" * 64, "8" * 64, "9" * 64, "a" * 64, "b" * 64,
                       "c" * 64, "e3b0c44298fc1c14", "film_reference_mp4", "out/film-384.mp4", "NaN"):
            self.assertNotIn(hidden, text, hidden)
        block = build([loud], contract=contract)
        self.assertEqual(block["original_jitter"], {"largest_block_mean": 0.8, "renders": 3})
        self.assertEqual(block["candidate_difference"], {"commands": 1, "frames_differing": 4, "largest_block_mean": 0.5})
        self.assertEqual(block["tolerance"], {"factor": product_tolerance.FACTOR, "commands": 1,
                                              "original": {"mean": 0.31}, "candidate": {"mean": 0.44}})
        film = block["commands"][1]
        self.assertEqual((film["frames"], film["seconds"], film["picture"]), (96, None, "384x192"))  # the contract's
        # A unit's file outside the tree counts nothing, and a file of the original outside it is not left out.
        outside = copy.deepcopy(ORIGINAL)
        outside["inventory"]["/etc/passwd"] = {"tokens": 5, "sha256": "0" * 64}
        outside["inventory"]["../up"] = {"tokens": 5, "sha256": "0" * 64}
        self.assertEqual(build(units_listed=units, original=outside)["units"][-1], {
            "id": "unit-out", "original_tokens": 0, "tokens": 0, "state": "unchanged", "reverted_files": 0})
        self.assertEqual(build(original=outside)["left_out"], build()["left_out"])

    def test_a_pass_within_tolerance_gives_both_figures_of_one_measure(self):
        def within(name, **verdicts):
            return {**row(name, "within_tolerance"), "difference": {"tolerance": verdicts}}
        seen = observation(
            row("film-small"),
            within("film", picture=verdict({"mean": 0.31, "step": 2, "rms": 0.004, "peak": 0.02},
                                           {"mean": 0.44, "step": 5, "rms": 0.003, "peak": 0.01})),
            within("trailer", picture=verdict({"mean": 0.2, "step": 9}, {"mean": 0.1, "step": 1}),
                   sound=verdict({"rms": 0.006}, {"rms": 0.002, "peak": 0.5})), match="tolerance")
        block = build([seen], contract=TOLERANT)
        # Of each measure the largest among the original's own renders and the largest of the delivered code's, over
        # the commands that passed within tolerance: the two sides of one measure are a pair.
        self.assertEqual(block["tolerance"], {
            "factor": 1.5, "commands": 2, "original": {"mean": 0.31, "step": 9, "rms": 0.006, "peak": 0.02},
            "candidate": {"mean": 0.44, "step": 5, "rms": 0.003, "peak": 0.5}})
        report = evaluate(product=[seen], product_match="tolerance")
        # The picture and the sound both differ: the pair of each, each named.
        picture = ("in the picture the original's own renders differ by at most %s, the delivered code's from the original "
                   "by at most %s (the mean difference of a 16 by 16 block of a frame, in levels of 256)")
        sound = ("in the sound the original's own renders differ by at most %s, the delivered code's from the original by "
                 "at most %s (the difference of a stretch of sound, as a share of full scale)")
        first = ("Tolerance mode: every render of the delivered code is identical to the original's or within 1.5 times the "
                 "original's own differences (3 commands, %d within tolerance): ")
        self.assertEqual(product_result.summary("succeeded", report, block), (
            first % 2 + picture % ("0.31", "0.44") + "; " + sound % ("0.006", "0.003") + ". Code size is reported separately."))

        def line(*verdicts, **sides):
            seen = observation(row("film-small"), within("film", *verdicts, **sides), row("trailer"), match="tolerance")
            return product_result.summary("succeeded", report, build([seen], contract=TOLERANT))

        # A film without a measured picture: the pair of the sound's measure, said to be the sound's.
        self.assertEqual(line(sound=verdict({"rms": 0.006}, {"rms": 0.002})),
                         first % 1 + sound % ("0.006", "0.002") + ". Code size is reported separately.")
        # A film whose frames are the same in every render and whose sound is not (the figures of a real run): the two
        # zeros of the picture say nothing of where the renders differ, so the first line gives the sound's pair alone.
        nondeterministic = verdict({"mean": 0.0, "step": 0, "rms": 0.17869419730863004, "peak": 0.7684866014759543},
                                   {"mean": 0.0, "step": 0, "rms": 0.15970709127374552, "peak": 0.7365032201306716})
        self.assertEqual(line(picture=nondeterministic),
                         first % 1 + sound % ("0.179", "0.16") + ". Code size is reported separately.")
        self.assertNotIn("at most 0,", line(picture=nondeterministic))
        # The other way round, the picture's pair alone; a measure differs when either side's figure is above zero.
        self.assertEqual(line(picture=verdict({"mean": 0.31, "rms": 0}, {"mean": 0.44, "rms": 0})),
                         first % 1 + picture % ("0.31", "0.44") + ". Code size is reported separately.")
        self.assertEqual(line(picture=verdict({"mean": 0, "rms": 0}, {"mean": 0, "rms": 0.002})),
                         first % 1 + sound % ("0", "0.002") + ". Code size is reported separately.")
        # Where no measure differs the first that both sides have is said, as it is on record.
        self.assertEqual(line(picture=verdict({"mean": 0, "rms": 0.0}, {"mean": 0.0, "rms": 0})),
                         first % 1 + picture % ("0", "0") + ". Code size is reported separately.")
        # A figure has three significant digits and no exponent, as the report and the run page write it.
        self.assertEqual([product_result._figure(value) for value in (0, 0.0, 2, 0.17869419730863004, 0.15970709127374552,
                                                                      0.000012345, 254.96, 1234.5)],
                         ["0", "0", "2", "0.179", "0.16", "0.0000123", "255", "1230"])
        # A figure that is not on record is said, never left out; a pair needs both of its sides.
        for unmeasured in (within("film"), within("film", picture=verdict({"mean": 0.3}, {"rms": 0.1})),
                           within("film", picture="lost"), {**row("film", "within_tolerance"), "difference": "lost"}):
            quiet = build([observation(row("film-small"), unmeasured, row("trailer"), match="tolerance")], contract=TOLERANT)
            self.assertTrue(product_result.summary("succeeded", report, quiet).startswith(
                "Tolerance mode: every render of the delivered code is identical to the original's or within 1.5 times the "
                "original's own differences (3 commands, 1 within tolerance): the two figures of that difference are not "
                "on record."))
        # In tolerance mode a delivery whose every command is identical says so: no tolerance was used.
        equal = build([every(match="tolerance")], contract=TOLERANT)
        self.assertIsNone(equal["tolerance"])
        self.assertEqual(product_result.summary("succeeded", evaluate(product=[every(match="tolerance")],
                                                                     product_match="tolerance"), equal), (
            "Tolerance mode: every render of the delivered code is identical to the original's, frame by frame "
            "(3 commands); no tolerance was used. Code size is reported separately."))
        # In exact mode there is no such block, whatever a row holds.
        self.assertIsNone(build([every(film="within_tolerance")])["tolerance"])

    def test_the_result_says_what_was_asked_and_what_the_film_was_held_to(self):
        exact = {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None}
        # A contract of before the record asked for equal frames; one with the record says it as it was sealed.
        self.assertEqual(build()["acceptance"], exact)
        self.assertEqual(build(contract=TOLERANT)["acceptance"], exact)
        self.assertEqual(build(contract=VISUAL)["acceptance"], VISUAL["acceptance"])
        self.assertEqual(build(contract=FALLEN)["acceptance"], FALLEN["acceptance"])
        # A record that cannot be read, or that says another thing than the match, is no record, and its contract no
        # sealed contract: the result names no match either, and no comparison is a row of it. Nothing is made up.
        for odd in ({**CONTRACT, "acceptance": "visual"}, {**CONTRACT, "acceptance": {**VISUAL["acceptance"], "bounds": None}},
                    {**CONTRACT, "acceptance": VISUAL["acceptance"]}, {**CONTRACT, "match": "visual"},
                    {**VISUAL, "acceptance": FALLEN["acceptance"]}, {**VISUAL, "match": None}, None):
            for seen in ([IDENTICAL], [every(match="visual", film="within_bounds")], [every(match="tolerance")]):
                block = build(seen, contract=odd)
                self.assertEqual([block[key] for key in ("acceptance", "match", "visual", "tolerance")], [None] * 4, odd)
                self.assertEqual({found["status"] for found in block["commands"]}, {"not_compared"}, odd)

    def test_a_contract_whose_record_does_not_go_with_its_match_is_no_sealed_contract(self):
        exact = {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None}
        visual, fallen = VISUAL["acceptance"], FALLEN["acceptance"]
        # What reads the match of a sealed contract reads none where the record of what the film is held to does not
        # go with it: the match is visual in the mode visual and in no other.
        for match, record, read in (("exact", exact, "exact"), ("tolerance", exact, "tolerance"), ("exact", fallen, "exact"),
                                    ("tolerance", fallen, "tolerance"), ("visual", visual, "visual"),
                                    ("visual", exact, None), ("visual", fallen, None), ("exact", visual, None),
                                    ("tolerance", visual, None), (None, visual, None), (None, exact, None),
                                    ("visual", "visual", None), ("exact", {**exact, "why": "no_pictures"}, None),
                                    ("exact", {key: exact[key] for key in exact if key != "at"}, None)):
            self.assertEqual(product_result.sealed_match({**CONTRACT, "match": match, "acceptance": record}), read, (match, record))
        for match, read in (("exact", "exact"), ("tolerance", "tolerance"), ("visual", None), ("loose", None), (["exact"], None)):
            self.assertEqual(product_result.sealed_match({**CONTRACT, "match": match}), read, match)  # (without the record)
        # The owner asked for equal frames and the record says they are held; the match says visual, and the one
        # comparison says that the film is within the bounds.
        single = {**BLOCK, "accept": "exact", "commands": COMMANDS[1:2]}
        said = {**CONTRACT, "match": "visual", "acceptance": exact, "hidden": {"commands": {"hidden-1": {}}}}
        within = [observation(row("film", "within_bounds"), match="visual")]
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            (job / "product").mkdir()
            (job / "product" / "contract.json").write_text(json.dumps(said))
            match, hidden = acceptance.product_sealed(job)
            # (The same contract with the record that goes with its match is read as it says.)
            (job / "product" / "contract.json").write_text(json.dumps({**said, "acceptance": visual}))
            self.assertEqual(acceptance.product_sealed(job), ("visual", ["hidden-1"]))
        self.assertEqual((match, hidden), (None, ["hidden-1"]))
        # Nothing is evidence, as for any contract this code cannot read: no pass, and nothing is delivered.
        report = acceptance.product_acceptance({"product": single}, "delivery", binding=BINDING, product=within,
                                               measurement=MEASURED, selected=BINDING["candidate"], match=match)
        self.assertEqual((report["outcome"], report["gaps"], report["details"][MISSING]["compared"]), ("incomplete", [MISSING], 0))
        self.assertEqual(report["product"], {"match": None, "commands": [{"id": "film", "tier": "full", "status": "not_compared"}]})
        self.assertEqual(acceptance.delivery({"product": single}, report)["outcome"], "blocked")
        # ... and the result of such a job names no mode the record denies: no "Visual mode", no film that looks the same.
        product = product_result.build(single, observations=within, contract=said)
        self.assertEqual([product[key] for key in ("match", "acceptance", "visual")], [None, None, None])
        self.assertEqual([(found["id"], found["status"]) for found in product["commands"]],
                         [("film", "not_compared"), ("hidden-1", "not_compared")])
        text = product_result.summary("completed_with_gaps", report, product)
        self.assertTrue(text.endswith("delivered with gaps (product not compared: 1 of 1 declared commands have no comparison on "
                                      "the delivered code); no claim of an equal product is made."), text)
        for word in ("Visual mode", "looks the same", "within the bounds", "identical"):
            self.assertNotIn(word, text)
        # (With the record that goes with the match, the same comparison is the pass it says.)
        held = product_result.build(single, observations=within, contract={**said, "acceptance": visual})
        self.assertEqual((held["match"], held["commands"][0]["status"]), ("visual", "within_bounds"))

    def test_a_pass_within_the_bounds_gives_the_largest_share_of_a_bound_that_was_used(self):
        def within(name, *verdicts, **outputs):
            return {**row(name, "within_bounds"), "difference": {"visual": verdicts[0] if verdicts else outputs}}

        def looked(**readings):
            return {"within": True, "bounds": 1, "pictures": 96, "figures": {
                name: {"reading": reading, "bound": bound, "share": reading / bound, "frames": [3, 4], "outside": []}
                for name, (reading, bound) in readings.items()}}
        seen = observation(
            row("film-small"),
            within("film", **{"out/film-384.mp4": looked(largest_block=(0.74, 2), mean_block=(0.1, 0.5), far_pixels=(0.05, 0.5))}),
            within("trailer", **{"out/trailer.mp4": looked(largest_block=(0.5, 2), mean_block=(0.3, 0.5), flicker=(1.0, 2)),
                                 "out/trailer.wav": looked()}), match="visual")
        block = build([seen], contract=VISUAL)
        # Of each figure the reading that used the largest share of its bound, over the outputs of the commands that
        # passed within the bounds, in the order a result names the figures; the largest of those shares and its figure.
        # Each with the command it was read in (a share is of one command's film), and whether its bound is the
        # wider one of an output whose original's own renders differ; the block's own command is the one of worst.
        self.assertEqual(block["visual"], {
            "bounds": 1, "commands": 2, "share": 0.6, "worst": "mean_block", "command": "trailer",
            "figures": {"largest_block": {"reading": 0.74, "bound": 2, "share": 0.37, "command": "film", "widened": False},
                        "mean_block": {"reading": 0.3, "bound": 0.5, "share": 0.6, "command": "trailer", "widened": False},
                        "far_pixels": {"reading": 0.05, "bound": 0.5, "share": 0.1, "command": "film", "widened": False},
                        "flicker": {"reading": 1.0, "bound": 2, "share": 0.5, "command": "trailer", "widened": False}}})
        self.assertEqual(list(block["visual"]["figures"]), ["largest_block", "mean_block", "far_pixels", "flicker"])
        self.assertEqual([name for name, _ in product_result.VISUAL],
                         ["largest_block", "mean_block", "mean_pixel", "far_pixels", "flicker"])
        self.assertEqual(block["candidate_difference"], {"commands": 2})
        report = evaluate(product=[seen], product_match="visual")
        first = ("Visual mode (bounds of version 1): every render of the delivered code is identical to the original's or "
                 "looks the same, the pictures its encoder reads within the bounds (3 commands, %d within the bounds): ")
        self.assertEqual(product_result.summary("succeeded", report, block), (
            first % 2 + "the largest share of a bound that was used is 60% (the mean of the differences of a picture's 16 "
            "by 16 blocks, in levels of 256: 0.3, at most 0.5 allowed), read in the command trailer. Code size is reported "
            "separately."))
        # Numbers by the figures' names alone: no path of an output, no frame, no other name, nothing that is no number.
        loud = looked(largest_block=(0.5, 2))
        loud["figures"].update(secret={"reading": 1, "bound": 2, "share": 0.5}, mean_pixel={"reading": "0.2", "bound": 1, "share": 0.2},
                               flicker={"reading": float("nan"), "bound": 2, "share": 0.1}, far_pixels={"reading": 0.1, "bound": 0.5},
                               mean_block="lost")
        quiet = build([observation(row("film-small"), within("film", **{"/abs/out/film.mp4": loud}), row("trailer"), match="visual")],
                      contract=VISUAL)
        self.assertEqual(quiet["visual"], {"bounds": 1, "commands": 1, "share": 0.25, "worst": "largest_block", "command": "film",
                                           "figures": {"largest_block": {"reading": 0.5, "bound": 2, "share": 0.25,
                                                                         "command": "film", "widened": False}}})
        for text in (json.dumps(block["visual"]), json.dumps(quiet["visual"])):
            for hidden in ("out/", "/abs", "frames", "secret", "NaN", "pictures"):
                self.assertNotIn(hidden, text)
        # Figures that are not on record are said, never left out.
        for unmeasured in (within("film"), within("film", "lost"), within("film", **{"out/film-384.mp4": "lost"}),
                           within("film", **{"out/film-384.mp4": {"within": True, "figures": {"largest_block": {"reading": 1}}}}),
                           {**row("film", "within_bounds"), "difference": "lost"}):
            silent = build([observation(row("film-small"), unmeasured, row("trailer"), match="visual")], contract=VISUAL)
            self.assertEqual(silent["visual"], {"bounds": 1, "commands": 1, "share": None, "worst": None, "command": None,
                                                "figures": {}})
            self.assertEqual(product_result.summary("succeeded", report, silent),
                             first % 1 + "the figures of that difference are not on record. Code size is reported separately.")
        # A delivery whose every command is identical says so: no bound was used.
        equal = build([every(match="visual")], contract=VISUAL)
        self.assertIsNone(equal["visual"])
        self.assertEqual(product_result.summary("succeeded", evaluate(product=[every(match="visual")], product_match="visual"),
                                                equal), (
            "Visual mode (bounds of version 1): every render of the delivered code is identical to the original's, frame by "
            "frame (3 commands); no bound was used. Code size is reported separately."))
        # A contract that is compared visually and holds no record of the bounds says two things: it is no sealed
        # contract, so the same comparison is no pass under it and no row of the result.
        bare = build([seen], contract={**CONTRACT, "match": "visual"})
        self.assertEqual([bare[key] for key in ("match", "acceptance", "visual")], [None, None, None])
        self.assertEqual({found["status"] for found in bare["commands"]}, {"not_compared"})
        # What is given a visual match and no record names no version, and makes none up.
        unversioned = product_result.visual("visual", {found["id"]: found for found in seen["commands"]})
        self.assertEqual((unversioned["bounds"], unversioned["commands"], unversioned["share"]), (None, 2, 0.6))
        self.assertTrue(product_result.summary("succeeded", report, {**block, "acceptance": None, "visual": unversioned})
                        .startswith("Visual mode: every render"))
        # In the other modes there is no such block, whatever a row holds.
        self.assertIsNone(build([every(film="within_bounds")])["visual"])
        self.assertIsNone(build([every(match="tolerance", film="within_bounds")], contract=TOLERANT)["visual"])

    def test_the_jitter_of_the_original_is_said_in_tolerance_mode_and_the_candidates_difference_where_it_differs(self):
        exact = build()
        self.assertEqual((exact["original_jitter"], exact["candidate_difference"]), (None, None))
        jittery = {**TOLERANT, "jitter": {"renders": 3, "frames": 96, "frames_differing": 4}}
        within = build([every(match="tolerance", film="within_tolerance")], contract=jittery)
        self.assertEqual(within["original_jitter"], {"frames": 96, "frames_differing": 4, "renders": 3})
        self.assertEqual(within["candidate_difference"], {"commands": 1})
        # A contract sealed with a tolerance that holds no numbers of the jitter says nothing of it.
        self.assertIsNone(build(contract={**TOLERANT, "jitter": {"note": "unsteady"}})["original_jitter"])
        # Over several commands: the frames and the audio units that differ are counted apart and summed, a frame
        # only one render has differs too, and of each measured number the largest is said.
        def differing(name, streams, **magnitude):
            return {**row(name, "within_tolerance"), "difference": {"streams": streams, "magnitude": magnitude}}
        two = observation(
            differing("film", [{"type": "video", "units": [96, 96], "equal": 92}, {"type": "audio", "units": [173, 173], "equal": 170}],
                      largest_block_mean=0.5, largest_pixel_step=2),
            differing("trailer", [{"type": "video", "units": [48, 60], "equal": 48}], largest_block_mean=0.9, largest_pixel_step=1),
            match="tolerance")
        self.assertEqual(build([two], contract=TOLERANT)["candidate_difference"], {
            "commands": 2, "frames_differing": 16, "audio_units_differing": 3, "largest_block_mean": 0.9,
            "largest_pixel_step": 2})
        # The names a comparison's magnitude has are kept; where a frame first differs is a place, not a size.
        measured = every(film="different")
        measured["commands"][1]["difference"] = {"magnitude": {
            "frames": 96, "frames_differing": 4, "first": 17, "largest_mean": 1.5, "largest_step": 9}}
        self.assertEqual(build([measured])["candidate_difference"], {"commands": 1, "frames": 96, "largest_mean": 1.5,
                                                                     "largest_step": 9})
        # The sealed contract says the match: a comparison made under another is not read.
        self.assertEqual(build([two])["commands"][1]["status"], "not_compared")
        # A contract that holds a record of jitter says nothing of it in exact mode.
        self.assertIsNone(build(contract={**CONTRACT, "jitter": {"renders": 3}})["original_jitter"])
        # A row of a command the contract does not declare is no difference of the delivered product.
        stray = observation({"id": "bonus", "tier": "full", "status": "different"})
        self.assertIsNone(build([IDENTICAL, stray])["candidate_difference"])

    def test_the_first_line_names_the_command_of_the_largest_share_and_a_bound_that_is_the_wider_one(self):
        def looked(own=None, **readings):
            return {"within": True, "bounds": 1, "pictures": 24, "figures": {
                name: {"reading": reading, "bound": bound, "share": reading / bound, "frames": [3], "outside": [],
                       **({"own": own} if bound > 2 else {})}
                for name, (reading, bound) in readings.items()}}

        def limits(**wider):
            return {name: {"bound": wider.get(name, fixed), "fixed": fixed, "own": wider[name] / 1.5 if name in wider else None}
                    for name, fixed in (("largest_block", 2), ("mean_block", 0.5), ("mean_pixel", 0.25), ("far_pixels", 0.5),
                                        ("flicker", 2))}
        # The quick command's original renders differ from each other: its largest_block is held to 3.6 (1.5 times
        # 2.4) and not to the version's 2. A candidate reads 2.7 there, three quarters of that bound, and the
        # delivered film a quarter of its own.
        sealed = copy.deepcopy(VISUAL)
        sealed["commands"]["film-small"]["reference"]["visual"] = {"out/film-64.mp4": {"limits": limits(largest_block=3.6)}}
        sealed["commands"]["film"]["reference"]["visual"] = {"out/film-384.mp4": {"limits": limits()}}
        seen = observation(
            {**row("film-small", "within_bounds"), "difference": {"visual": {
                "out/film-64.mp4": looked(own=2.4, largest_block=(2.7, 3.6), mean_block=(0.1, 0.5))}}},
            {**row("film", "within_bounds"), "difference": {"visual": {
                "out/film-384.mp4": looked(largest_block=(0.5, 2), mean_block=(0.2, 0.5))}}},
            row("trailer"), match="visual")
        block = build([seen], contract=sealed)
        self.assertEqual((block["visual"]["worst"], block["visual"]["command"], block["visual"]["share"]),
                         ("largest_block", "film-small", 0.75))
        self.assertEqual(block["visual"]["figures"], {
            "largest_block": {"reading": 2.7, "bound": 3.6, "share": 0.75, "command": "film-small", "widened": True},
            "mean_block": {"reading": 0.2, "bound": 0.5, "share": 0.4, "command": "film", "widened": False}})
        # The first line says whose film the share is of, that it is the quick command's, and that its bound is not
        # the version's: a reader does not take 2.7 "at most 3.6 allowed" for the delivered film under version 1.
        report = evaluate(product=[seen], product_match="visual")
        self.assertEqual(product_result.summary("succeeded", report, block), (
            "Visual mode (bounds of version 1): every render of the delivered code is identical to the original's or looks "
            "the same, the pictures its encoder reads within the bounds (3 commands, 2 within the bounds): the largest share "
            "of a bound that was used is 75% (the largest mean difference of a 16 by 16 block of a picture, in levels of 256: "
            "2.7, at most 3.6 allowed), read in the quick command film-small; that bound is wider than the version's own, 1.5 "
            "times what the original's own renders differ by. Code size is reported separately."))
        from nanolize import product_visual
        self.assertEqual(product_visual.FACTOR, 1.5)
        # What the delivery does not claim says which commands were held to a wider bound, and in which figures:
        # read from the seal, so also of a command whose every render was identical.
        self.assertEqual(product_result.widened(sealed), {"film-small": ["largest_block"]})
        wider = ("Not every one of those bounds is the version's own: the original's own renders of the command film-small "
                 "differ from each other, and a figure whose bound of the version is less than 1.5 times that difference was "
                 "held to that instead (film-small: largest_block).")
        self.assertIn(wider, block["not_held"])
        self.assertEqual(block["not_held"].index(wider), 1 + next(
            index for index, said in enumerate(block["not_held"]) if "within the bounds of version 1" in said))
        self.assertIn(wider, build([every(match="visual")], contract=sealed)["not_held"])
        both = copy.deepcopy(sealed)
        both["commands"]["film"]["reference"]["visual"]["out/film-384.mp4"]["limits"] = limits(flicker=3, mean_block=0.9)
        self.assertEqual(product_result.widened(both), {"film-small": ["largest_block"], "film": ["mean_block", "flicker"]})
        self.assertIn("the original's own renders of the commands film-small and film differ from each other, and a figure "
                      "whose bound of the version is less than 1.5 times that difference was held to that instead "
                      "(film-small: largest_block; film: mean_block, flicker).",
                      " ".join(build([every(match="visual")], contract=both)["not_held"]))
        # A seal whose every bound is the version's own says nothing of it, and neither does a job in another mode.
        self.assertEqual((product_result.widened(VISUAL), product_result.widened(CONTRACT)), ({}, {}))
        for plain in (VISUAL, CONTRACT, {**both, "match": "exact", "acceptance": None}):
            self.assertFalse([said for said in build([every(match=plain["match"])], contract=plain)["not_held"]
                              if "version's own" in said])
        # A limit that is no three numbers, an entry that is no limits, a command that is no record: not a wider bound.
        for lost in ({"limits": {"flicker": {"bound": "3", "fixed": 2}}}, {"limits": {"flicker": {"bound": 3}}},
                     {"limits": "lost"}, "lost", {"limits": {"flicker": {"bound": float("nan"), "fixed": 2}}}):
            self.assertEqual(product_result.widened({"commands": {"film": {"reference": {"visual": {"out/a.mp4": lost}}}}}), {})
        self.assertEqual(product_result.widened({"commands": {"film": "lost"}}), {})
        self.assertEqual(product_result.widened(None), {})
        # One declared command: its id stands in the line already, and is not said twice; a share of a delivered
        # command is not called the quick one's.
        single = {**BLOCK, "commands": [command for command in COMMANDS if command["id"] == "film"]}
        alone = observation({**row("film", "within_bounds"), "difference": {"visual": {
            "out/film-384.mp4": looked(largest_block=(0.5, 2))}}}, match="visual")
        one = product_result.build(single, observations=[alone], contract=VISUAL)
        self.assertEqual(one["visual"]["command"], "film")
        self.assertNotIn("read in the", product_result.held_words(one))
        self.assertTrue(product_result.held_words(build([observation(
            row("film-small"), {**row("film", "within_bounds"), "difference": {"visual": {
                "out/film-384.mp4": looked(largest_block=(0.5, 2))}}}, row("trailer"), match="visual")], contract=VISUAL)
        ).endswith("at most 2 allowed), read in the command film"))
        # A hidden command's reading counts as any other and is not said to be its: no command is named for it, in
        # the figure, in the block or in the line (of a hidden command the result says its id, its tier and how its
        # comparison ended), and what is sealed beside the declared commands is not read for the wider bounds.
        drawn = copy.deepcopy(sealed)
        drawn["hidden"] = {"commands": {"hidden-1": {"reference": {"visual": {"out/h.mp4": {"limits": limits(flicker=9)}}}}}}
        unseen = build([seen, observation({**row("hidden-1", "within_bounds"), "difference": {"visual": {
            "out/h.mp4": looked(largest_block=(1.8, 2), mean_block=(0.1, 0.5))}}}, match="visual")], contract=drawn)
        self.assertEqual(unseen["visual"]["figures"], {
            "largest_block": {"reading": 1.8, "bound": 2, "share": 0.9, "command": None, "widened": False},
            "mean_block": {"reading": 0.2, "bound": 0.5, "share": 0.4, "command": "film", "widened": False}})
        self.assertEqual((unseen["visual"]["worst"], unseen["visual"]["command"], unseen["visual"]["commands"]),
                         ("largest_block", None, 3))
        self.assertTrue(product_result.held_words(unseen).endswith("1.8, at most 2 allowed)"))
        self.assertNotIn("hidden-1", json.dumps([unseen["visual"], unseen["not_held"]]))
        self.assertEqual(product_result.widened(drawn), {"film-small": ["largest_block"]})
        # A figure the quick command is measured by and not held to was held to no bound, wider or not: it is not
        # named, and a code the measure does not know leaves the figure held.
        loose = copy.deepcopy(sealed)
        quick = loose["commands"]["film-small"]["reference"]["visual"]["out/film-64.mp4"]["limits"]
        quick["flicker"] = {"bound": 4.5, "fixed": 2, "own": 3.0, "unheld": "probe"}
        self.assertIn("probe", product_visual.UNHELD)
        self.assertEqual(product_result.widened(loose), {"film-small": ["largest_block"]})
        quick["largest_block"]["unheld"] = "probe"
        self.assertEqual(product_result.widened(loose), {})
        self.assertNotIn("version's own", " ".join(build([every(match="visual")], contract=loose)["not_held"]))
        quick["flicker"]["unheld"], quick["largest_block"]["unheld"] = "another", ["probe"]
        self.assertEqual(product_result.widened(loose), {"film-small": ["largest_block", "flicker"]})

    def test_each_unit_says_its_tokens_its_state_and_what_was_put_back(self):
        self.assertEqual(build()["units"], [
            {"id": "unit-scene-a", "original_tokens": 1000, "tokens": 600, "state": "reduced", "reverted_files": 0},
            {"id": "unit-scene-b", "original_tokens": 800, "tokens": 800, "state": "reverted", "reverted_files": 1},
            {"id": "shared-1", "original_tokens": 200, "tokens": 0, "state": "reduced", "reverted_files": 0},
            {"id": "driver", "original_tokens": 100, "tokens": 100, "state": "unchanged", "reverted_files": 0}])
        # Without the operation that put it back, the same files are an unchanged unit.
        self.assertEqual(build(history=[])["units"][1]["state"], "unchanged")
        # One that did not return put nothing back.
        failed = [{**REVERTED[0], "status": "error"}]
        self.assertEqual(build(history=failed)["units"][1]["state"], "unchanged")
        # A unit put back whole by an operation that names no file: how many files is not known.
        whole = [{"tool": "revert_product_changes", "status": "ok", "params": {"unit": "driver"}, "result": {}}]
        self.assertEqual(build(history=whole)["units"][3], {"id": "driver", "original_tokens": 100, "tokens": 100,
                                                            "state": "reverted", "reverted_files": None})
        # A unit some of whose changes were put back and some kept is a reduced one that says how many.
        partly = [{"tool": "revert_product_changes", "status": "ok", "params": {"files": ["scenes/a.c"]}, "result": {}}]
        self.assertEqual(build(history=partly)["units"][0]["state"], "reduced")
        self.assertEqual(build(history=partly)["units"][0]["reverted_files"], 1)
        # What the operation says it put back is read before what it was asked for.
        said = [{"tool": "revert_product_changes", "status": "ok", "params": {"files": ["scenes/a.c", "scenes/b.c"]},
                 "result": {"files": ["scenes/b.c"]}}]
        self.assertEqual([unit["reverted_files"] for unit in build(history=said)["units"][:2]], [0, 1])
        # Without a measurement of the delivered code nothing is said of it: no state, no tokens.
        unmeasured = build(measurement=None)["units"][0]
        self.assertEqual(unmeasured, {"id": "unit-scene-a", "original_tokens": 1000, "tokens": None, "state": None,
                                      "reverted_files": 0})
        # A changed file whose tokens the measurement does not hold leaves the unit's tokens unknown.
        partial = copy.deepcopy(DELIVERED)
        partial["code"]["excluded_files"]["scenes/a.c"] = partial["code"]["inventory"].pop("scenes/a.c")
        del partial["code"]["excluded_files"]["scenes/a.c"]["tokens"]
        self.assertEqual(build(measurement=partial)["units"][0]["tokens"], None)
        # A file with the original's bytes counts the original's tokens, however the delivery's measurement files it.
        filed = copy.deepcopy(DELIVERED)
        filed["code"]["excluded_files"]["scenes/b.c"] = {"category": "tool_file", "sha256": "b" * 64}
        del filed["code"]["inventory"]["scenes/b.c"]
        self.assertEqual(build(measurement=filed)["units"][1]["tokens"], 800)
        # A unit whose files changed is "reduced" only where it became smaller. One that grew, one that kept its size
        # and one whose changed file could not be counted are "changed": nothing that did not become smaller is
        # called reduced.
        self.assertEqual(product_result.STATES, ("reduced", "changed", "unchanged", "reverted"))
        self.assertEqual([(unit["state"], unit["tokens"]) for unit in build()["units"]][0], ("reduced", 600))
        for tokens in (1200, 1000):
            other = copy.deepcopy(DELIVERED)
            other["code"]["inventory"]["scenes/a.c"] = {"tokens": tokens, "sha256": "9" * 64}
            self.assertEqual([build(measurement=other)["units"][0][key] for key in ("state", "tokens")], ["changed", tokens])
        self.assertEqual(build(measurement=partial)["units"][0]["state"], "changed")
        # (A unit whose only file is gone holds no token: it became smaller.)
        self.assertEqual([build()["units"][2][key] for key in ("id", "state", "tokens")], ["shared-1", "reduced", 0])
        self.assertEqual(build(units_listed=None)["units"], [])

    def test_a_file_only_the_wide_set_holds_is_no_part_of_a_unit_that_started_narrow(self):
        # The units own the files of the wide set; a unit names under wide those the narrow set lacks. A job whose
        # first candidate was laid down narrow never held them.
        wide = copy.deepcopy(UNITS)
        wide[3] = {**wide[3], "files": ["render.sh", "tools/inspect.py"], "wide": ["tools/inspect.py"]}
        driver = {"id": "driver", "original_tokens": 100, "tokens": 100, "state": "unchanged", "reverted_files": 0}
        self.assertEqual(build(units_listed=wide, level="narrow")["units"][3], driver)
        # At a wider level the job held the file: the original's size counts it, and its absence is a reduction.
        for level in ("wide", "all"):
            self.assertEqual(build(units_listed=wide, level=level)["units"][3], {**driver, "original_tokens": 1000,
                                                                                "state": "reduced"})
        # Where the record names no level, and for a unit that names no such files, every file counts as before.
        self.assertEqual(build(units_listed=wide)["units"][3]["state"], "reduced")
        self.assertEqual(build(level="narrow")["units"], build()["units"])
        plain = copy.deepcopy(UNITS)
        plain[3] = {**plain[3], "files": ["render.sh", "tools/inspect.py"]}
        self.assertEqual(build(units_listed=plain, level="narrow")["units"][3]["state"], "reduced")
        self.assertEqual(build(units_listed=[{**wide[3], "wide": "tools/inspect.py"}], level="narrow")["units"][0]["state"],
                         "reduced")  # a record that lists no files under wide names none
        # A file of the narrow set that is gone is a reduction at every level.
        self.assertEqual(build(units_listed=wide, level="narrow")["units"][2]["state"], "reduced")
        # The size of the result is the units' at the job's level, not the sealed narrow set's: a job that started
        # wide is reduced from the wide set's files too.
        self.assertEqual([build(units_listed=wide, level=level)["size"]["need_tokens"] for level in ("narrow", "wide", "all")],
                         [2100, 3000, 3000])
        for level in ("narrow", "wide"):
            block = build(units_listed=wide, level=level)
            self.assertEqual(block["size"]["need_tokens"], sum(unit["original_tokens"] for unit in block["units"]))
            self.assertEqual(block["size"]["delivered_tokens"], sum(unit["tokens"] for unit in block["units"]))

    def test_the_sizes_and_the_files_left_out_come_from_the_need_set_and_the_two_measurements(self):
        block = build()
        self.assertEqual(block["size"], {"original_tokens": 5000, "need_tokens": 2100, "delivered_tokens": 1500,
                                         "new_files": 0, "new_tokens": 0})
        self.assertEqual(block["left_out"], {"files": 4, "by_directory": {"backend": 2, ".": 1, "tools": 1}})
        self.assertIn("4 files of the original are not in the delivery", block["not_held"][-1])
        # A job that widened its need set delivers what the sealed one left out: nothing is said to be left out,
        # and the files it started from are all of them.
        whole = copy.deepcopy(DELIVERED)
        whole["code"]["inventory"] = copy.deepcopy(ORIGINAL["inventory"])
        whole["code"]["excluded_files"] = copy.deepcopy(ORIGINAL["excluded_files"])
        widened = build(measurement=whole)
        self.assertEqual(widened["left_out"], {"files": 0, "by_directory": {}})
        self.assertFalse(any("not in the delivery" in sentence for sentence in widened["not_held"]))
        # The size is the units': a file of the original that the delivery holds and no unit owns is not the
        # code the job reduces, on either side.
        self.assertEqual([widened["size"][key] for key in ("need_tokens", "delivered_tokens")], [2100, 2100])
        # A file the delivery holds that the original does not have belongs to no unit: it is counted apart,
        # and the delivered size is the units' with it.
        added = copy.deepcopy(DELIVERED)
        added["code"]["inventory"]["scenes/shared.h"] = {"tokens": 390, "sha256": "7" * 64}
        self.assertEqual([build(measurement=added)["size"][key] for key in ("new_files", "new_tokens", "delivered_tokens")],
                         [1, 390, 1890])
        self.assertEqual([build(measurement=None)["size"][key] for key in ("new_files", "need_tokens", "delivered_tokens")],
                         [None, 2100, None])
        self.assertEqual(build(measurement=None)["left_out"], {"files": None, "by_directory": {}})
        # Without a sealed need set the job's records do not say what was left out: nothing is made up.
        unknown = build(contract={"match": "exact"})
        self.assertEqual(unknown["left_out"], {"files": None, "by_directory": {}})
        self.assertFalse(any("not in the delivery" in sentence for sentence in unknown["not_held"]))
        # A changed file that holds no text any more counts nothing, as on the original's side.
        picture = copy.deepcopy(DELIVERED)
        picture["code"]["excluded_files"]["scenes/a.c"] = {"category": "not_text", "tokens": 0, "sha256": "8" * 64}
        del picture["code"]["inventory"]["scenes/a.c"]
        self.assertEqual((build(measurement=picture)["units"][0]["tokens"], build(measurement=picture)["size"]["delivered_tokens"]),
                         (0, 900))
        # Without the original's side nothing is said of the original's size, and so of the delivered one.
        self.assertEqual([build(original=None)["size"][key] for key in ("original_tokens", "need_tokens", "delivered_tokens")],
                         [None, None, None])
        # A job without a list of units: the two sizes are the sealed need set's, by the same count of each file.
        plain = build(units_listed=None)["size"]
        self.assertEqual([plain[key] for key in ("need_tokens", "delivered_tokens")], [2100, 1500])
        nothing = build(units_listed=None, contract={"match": "exact"})["size"]
        self.assertEqual([nothing[key] for key in ("need_tokens", "delivered_tokens")], [None, None])
        # A need set that holds every file left nothing out, and nothing is said of it.
        everything = build(contract={**CONTRACT, "need": sorted({**ORIGINAL["inventory"], **ORIGINAL["excluded_files"]})})
        self.assertEqual(everything["left_out"], {"files": 0, "by_directory": {}})
        self.assertFalse(any("not in the delivery" in sentence for sentence in everything["not_held"]))
        # A changed file of a unit that could not be counted leaves the delivered size unknown; one of no unit does not.
        uncounted = copy.deepcopy(DELIVERED)
        uncounted["code"]["excluded_files"]["scenes/a.c"] = {"category": "unmeasured"}
        del uncounted["code"]["inventory"]["scenes/a.c"]
        self.assertIsNone(build(measurement=uncounted)["size"]["delivered_tokens"])
        elsewhere = copy.deepcopy(DELIVERED)
        elsewhere["code"]["excluded_files"]["notes/big.txt"] = {"category": "unmeasured"}
        self.assertEqual(build(measurement=elsewhere)["size"]["delivered_tokens"], 1500)
        # Many directories: the largest are named, and the count is of every file.
        wide = {"total_tokens": 1, "inventory": {"d%02d/f.c" % n: {"tokens": 1, "sha256": "0" * 64} for n in range(60)},
                "excluded_files": {}}
        many = build(original=wide, contract={**CONTRACT, "need": []})["left_out"]
        self.assertEqual((many["files"], len(many["by_directory"])), (60, product_result.DIRECTORIES))

    def test_what_was_not_held_is_said_in_sentences(self):
        said = build()["not_held"]
        self.assertEqual(len(said), 4)
        self.assertIn("Only the declared commands", said[0])
        self.assertIn("one kind of machine", said[1])
        # A job whose manifest declares no space was held to its declared commands and to nothing else of the render.
        # Three commands (the trailer's reference holds no picture size): the film was rendered by them alone.
        several = ("The film was rendered by the %d declared commands alone%s: no other size, length or argument of the "
                   "render was held, and the delivered code may not support one.")
        self.assertEqual(said[2], several % (3, " (at 64x32 and 384x192; 1 has no picture size on record)"))
        self.assertIn("not in the delivery because no declared command read them", said[3])
        # One that was held to hidden values of a space says nothing of it.
        spaced = build(contract={**CONTRACT, "hidden": {"commands": {"hidden-1": {}}}})["not_held"]
        self.assertEqual(len(spaced), 3)
        self.assertFalse(any("no other size" in sentence for sentence in spaced))

        def sizes(*pictures):
            return product_result.not_held("exact", {}, None, list(pictures))[2]
        # One declared command: one size, one length, one set of arguments, and the sentence says so.
        one = ("The film was rendered at %s and at no other size, length or argument of the render: the delivered code was "
               "not held at another, and may not support it.")
        self.assertEqual(sizes("1920x1080"), one % "1920x1080")
        single = product_result.build({**BLOCK, "commands": COMMANDS[1:2]}, observations=[IDENTICAL], contract=CONTRACT)
        self.assertEqual(single["not_held"][2], one % "384x192")
        # Several commands differ in more than their size (a probe that renders a sample of the frames at the film's
        # size has another length and another argument): "at no other length or argument" would be false of them,
        # whether their pictures have one size or several. A size is said once.
        self.assertEqual(sizes("1920x1080", "1920x1080"), several % (2, " (at 1920x1080)"))
        self.assertEqual(sizes("64x32", "384x192"), several % (2, " (at 64x32 and 384x192)"))
        self.assertEqual(sizes("64x32", "384x192", "64x32", "1920x1080"), several % (4, " (at 64x32, 384x192 and 1920x1080)"))
        for sentence in (sizes("1920x1080", "1920x1080"), sizes("64x32", "384x192"), said[2]):
            self.assertNotIn("at no other", sentence)
        # Sizes that are not on record are not made up: how many commands have none is said beside the others, and
        # nothing of sizes where no command has one.
        self.assertEqual(sizes("64x32", None, "1920"), several % (3, " (at 64x32; 2 have no picture size on record)"))
        self.assertEqual(sizes(None, "1920"), several % (2, ""))
        self.assertEqual(sizes(None), one % "the declared commands' own size")
        self.assertEqual(sizes(), one % "the declared commands' own size")
        self.assertEqual(len(product_result.not_held("exact", {})), 2)
        # The longest a block can make each form (16 commands, a size of 11 characters) is a sentence a report shows.
        wide = ["%dx54321" % (12345 + number) for number in range(16)]
        longest = [sizes(*wide), sizes(*wide[:15], None), sizes(*wide[:14], None, None), sizes(wide[0]),
                   sizes(*("%dx2160" % (3840 + number) for number in range(8)))]
        self.assertEqual([len(sentence) for sentence in longest[:2]], [373, 393])
        for sentence in longest:
            self.assertLessEqual(len(sentence), 400)
        tolerant = build([every(match="tolerance")], contract=TOLERANT)["not_held"]
        self.assertEqual(len(tolerant), 5)
        # The rule that passes a render is wider than the original's own difference, and the sentence says by how much.
        self.assertIn("differ from run to run: the delivered code was held to within 1.5 times that measured difference",
                      tolerant[3])
        # A film that was held visually is not said to have equal frames: what it was held to, and the bounds' version.
        visual = build([every(match="visual")], contract=VISUAL)["not_held"]
        self.assertEqual(len(visual), 5)
        self.assertEqual(visual[3], "The delivered code's film was held to look the same as the original's, not to equal "
                                    "frames: the pictures its encoder reads lie within the bounds of version 1 of the "
                                    "original's pictures, and the film is what the original's own encoder makes of them.")
        self.assertIn("lie within fixed bounds of the original's pictures", product_result.not_held("visual", {})[2])
        for sentence in visual + said:
            self.assertLessEqual(len(sentence), 400)  # what a report shows of one (report_site.MAX_NOT_HELD_SENTENCE)

    def test_the_summary_says_the_mode_first_and_then_how_the_delivery_ended(self):
        def said(observations, contract=CONTRACT, **evidence):
            report = evaluate(product=observations, product_match=contract["match"], **evidence)
            decided = acceptance.delivery(CONFIG, report)["outcome"]
            return decided, product_result.summary(decided, report, build(observations, contract=contract))
        self.assertEqual(said([IDENTICAL]), ("succeeded", (
            "Exact mode: every render of the delivered code is identical to the original's, frame by frame "
            "(3 commands). Code size is reported separately.")))
        # No size target is named: a product job has none.
        self.assertNotIn("target", said([IDENTICAL])[1])
        self.assertEqual(said([observation(row("film-small"), row("film"))], measurement=None), ("completed_with_gaps", (
            "Exact mode: delivered with gaps (product not compared: 1 of 3 declared commands have no comparison on the "
            "delivered code; code size not measured); no claim of an equal product is made.")))
        # Where every gap is of something else than the product, what the renders showed is still said.
        self.assertEqual(said([IDENTICAL], measurement=None), ("completed_with_gaps", (
            "Exact mode: every render of the delivered code is identical to the original's, frame by frame "
            "(3 commands); delivered with gaps (code size not measured).")))
        unsteady = said([every(film="different"), observation(row("film"))])
        self.assertEqual(unsteady, ("completed_with_gaps", (
            "Exact mode: delivered with gaps (renders not stable: film rendered the product and something else on the "
            "same code); no claim of an equal product is made.")))
        # One command, and hidden ones: how many, and that no author saw their values.
        single = {"product": {**BLOCK, "commands": COMMANDS[1:2]}}
        one = acceptance.evaluate_acceptance(single, {}, "delivery", binding=BINDING, verification=None, checks=None,
                                             installation=None, coverage=None, baseline=None, selected="candidate-2",
                                             unstable=[], product=[observation(row("film"))], measurement=MEASURED,
                                             product_match="exact")
        # A manifest with one command: its id and the size of its picture, the one size the film was verified at.
        self.assertIn("(1 command, film at 384x192).", product_result.summary("succeeded", one, product_result.build(
            single["product"], observations=[observation(row("film"))], contract=CONTRACT)))
        trailer = {"product": {**BLOCK, "commands": COMMANDS[2:]}}  # the contract holds no picture size of it
        self.assertIn("(1 command, trailer).", product_result.summary("succeeded", one, product_result.build(
            trailer["product"], observations=[observation(row("trailer"))], contract=CONTRACT)))
        # A visual acceptance that was asked and is not used is said with the mode, and why, in every status.
        self.assertEqual(said([IDENTICAL], FALLEN), ("succeeded", (
            "Exact mode (" + NOT_USED + "): every render of the delivered code is identical to the original's, frame by "
            "frame (3 commands). Code size is reported separately.")))
        self.assertEqual(said([every(film="different")], FALLEN)[1], (
            "Exact mode (" + NOT_USED + "): delivered for review with failures: product not identical: film (different)."))
        self.assertTrue(said([observation(row("film"))], FALLEN)[1].startswith(
            "Exact mode (" + NOT_USED + "): delivered with gaps (product not compared: 2 of 3 declared commands"))
        self.assertTrue(said([every(match="tolerance")], {**FALLEN, "match": "tolerance"})[1].startswith(
            "Tolerance mode (" + NOT_USED + "): every render of the delivered code is identical to the original's, frame by "
            "frame (3 commands); no tolerance was used."))
        self.assertEqual(said([every(match="visual", film="different")], VISUAL)[1], (
            "Visual mode (bounds of version 1): delivered for review with failures: product not identical: film (different)."))
        # A job whose manifest declares a space says in its first words how many hidden values it was held to: the
        # number of the sealed contract, in every status, and none drawn is said too.
        sealed = {**CONTRACT, "hidden": {"commands": {"hidden-1": {}, "hidden-2": {}}, "space": {"samples": 2}}}
        unseen = [IDENTICAL, observation(row("hidden-1"), row("hidden-2"))]
        held = evaluate(product=unseen, product_hidden=["hidden-1", "hidden-2"])
        self.assertEqual(build(unseen, contract=sealed)["hidden_values"], 2)
        self.assertEqual(product_result.summary("succeeded", held, build(unseen, contract=sealed)), (
            "Exact mode: every render of the delivered code is identical to the original's, frame by frame (3 commands and "
            "2 hidden values no author saw). Code size is reported separately."))
        one = {**CONTRACT, "hidden": {"commands": {"hidden-1": {}}}}
        self.assertIn("(3 commands and 1 hidden value no author saw).", product_result.summary(
            "succeeded", held, build([IDENTICAL, observation(row("hidden-1"))], contract=one)))
        none = {**CONTRACT, "hidden": {"commands": {}, "space": {"samples": 0}}}
        self.assertEqual(build(contract=none)["hidden_values"], 0)
        self.assertIn("frame by frame (3 commands and no hidden value). Code", product_result.summary(
            "succeeded", held, build(contract=none)))
        self.assertIn("frame by frame (3 commands and 2 hidden values no author saw); no tolerance was used.", product_result.summary(
            "succeeded", held, build([every(match="tolerance"), observation(row("hidden-1"), row("hidden-2"), match="tolerance")],
                                     contract={**sealed, "match": "tolerance"})))
        failed = evaluate(product=[IDENTICAL, observation(row("hidden-1", "different"), row("hidden-2"))],
                          product_hidden=["hidden-1", "hidden-2"])
        self.assertEqual(product_result.summary("delivered_with_failures", failed, build(unseen, contract=sealed)), (
            "Exact mode, held to 2 hidden values no author saw: delivered for review with failures: product not identical: "
            "hidden-1 (different)."))
        missing = evaluate(product=[IDENTICAL], product_hidden=[])
        self.assertTrue(product_result.summary("completed_with_gaps", evaluate(product=[observation(row("film"))]),
                                               build(contract=none)).startswith("Exact mode, held to no hidden value: delivered with gaps ("))
        # A job without a space: nothing of hidden values, in any sentence (what it said before).
        self.assertIsNone(build()["hidden_values"])
        self.assertIsNone(build(contract={"match": "exact", "hidden": "none"})["hidden_values"])
        for text in (product_result.summary("succeeded", missing, build()),
                     product_result.summary("delivered_with_failures", evaluate(product=[every(film="different")]), build())):
            self.assertNotIn("hidden", text)
        many = {"commands": {"different": ["c%d" % n for n in range(7)]}}
        self.assertEqual(product_result.gap_words(DIFFERS, many),
                         "product not identical: c0, c1, c2, c3, c4 and 2 more (different)")
        self.assertEqual(product_result.gap_words("unresolved_unknowns", {"count": 2}),
                         "unresolved unknowns: 2 recorded as blocked and not settled")
        # A delivery with failures names the failures, not what is only missing; a probe that differs is one.
        self.assertEqual(said([every(film="different", trailer="not_built")], measurement=None), (
            "delivered_with_failures", "Exact mode: delivered for review with failures: product not identical: film "
            "(different); trailer (not built)."))
        self.assertEqual(said([every(film_small="different")])[1],
                         "Exact mode: delivered for review with failures: product not identical: film-small (different).")
        # The mode is the sealed contract's in every one of these sentences.
        self.assertEqual(said([every(match="tolerance", film="different")], TOLERANT)[1],
                         "Tolerance mode: delivered for review with failures: product not identical: film (different).")
        self.assertTrue(said([observation(row("film"), match="tolerance")], TOLERANT)[1].startswith(
            "Tolerance mode: delivered with gaps (product not compared: 2 of 3 declared commands"))

    def test_the_size_of_the_result_is_the_units_sum_by_one_ruler_and_has_no_target(self):
        block = build()
        size = product_result.size(block["size"], DELIVERED)
        # The original's side is the units' files as the original holds them, the delivered side the same files
        # as the delivery holds them with the files it added: what the units say, added up.
        self.assertEqual(size, {"metric": "tokens", "tokenizer": {"encoding": "cl100k_base"}, "baseline_tokens": 2100,
                                "total_tokens": 1500, "retained_percent": 100 * 1500 / 2100, "complete": True})
        self.assertEqual(size["baseline_tokens"], sum(unit["original_tokens"] for unit in block["units"]))
        self.assertEqual(size["total_tokens"], sum(unit["tokens"] for unit in block["units"]) + block["size"]["new_tokens"])
        # Nothing of a target, met or unmet, and no split by a kind of file: every file is counted alike.
        self.assertFalse({"target_tokens", "target_met", "target_percent", "source_tokens", "configuration_tokens"} & set(size))
        for side in ("original", "code"):
            incomplete = {**DELIVERED, side: {**DELIVERED[side], "complete": False}}
            self.assertFalse(product_result.size(build(measurement=incomplete)["size"], incomplete)["complete"], side)
        # The whole original's total is a subtotal where a file of it elsewhere was not counted: it is not said.
        partly = {**ORIGINAL, "whole": False}
        self.assertEqual([build(original=partly)["size"][key] for key in ("original_tokens", "need_tokens")], [None, 2100])
        self.assertEqual(block["size"]["original_tokens"], 5000)
        unknown = build(measurement=None)["size"]
        self.assertEqual(product_result.size(unknown, None), {})
        self.assertEqual(product_result.size(unknown, DELIVERED)["retained_percent"], None)


class ProductEvidenceTests(unittest.TestCase):
    """Which comparisons are evidence for a code: product_observations on a hand-made journal."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.job = Path(self.directory.name)

    def journal(self, *lines):
        history = []
        for seq, (binding, state) in enumerate(lines, 1):
            history.append({**tools.op("compare_product", status=state), "seq": seq, "binding": binding,
                            "candidate": binding["candidate"],
                            "artifacts": [ledger.put(self.job, "product", observation(row("film"), candidate=binding["candidate"]))]})
        return tuple(history)

    def read(self, strategy, history, now):
        state = types.SimpleNamespace(config={"strategy": strategy, "job_dir": str(self.job)}, history=history,
                                      job_dir=self.job)
        return [entry["candidate"] for entry, _ in acceptance.product_observations(state, now)]

    def test_a_comparison_counts_for_the_code_it_was_made_on(self):
        def binding(candidate, content):
            return {"candidate": "candidate-%d" % candidate, "commit": "%040d" % candidate, "content_sha256": "%064d" % content,
                    "contract": "initial"}
        history = self.journal((binding(1, 1), "ok"), (binding(2, 2), "ok"), (binding(3, 1), "ok"), (binding(3, 1), "stopped"),
                               ({**binding(4, 1), "contract": "another"}, "ok"))
        now = binding(3, 1)
        # The controller's ledger: the same content on another candidate is the same code, oldest first.
        for strategy in ({"name": "controller"}, {"name": "controller", "evidence_reuse": True}):
            self.assertEqual(self.read(strategy, history, now), ["candidate-1", "candidate-3"])
        # Its owner turned evidence reuse off, or the job keeps no such ledger: exactly this binding.
        for strategy in ({"name": "controller", "evidence_reuse": False}, {"name": "fixed"}, {}):
            self.assertEqual(self.read(strategy, history, now), ["candidate-3"])
        self.assertEqual(self.read({"name": "controller"}, history, binding(2, 2)), ["candidate-2"])
        self.assertEqual(self.read({"name": "controller"}, history, binding(5, 5)), [])

    def test_which_comparisons_a_verdict_was_read_from(self):
        seen = [observation(row("film-small"), row("film")), observation(row("trailer", "not_compared")),
                observation(row("trailer")), observation(row("film"), match="tolerance"), observation(row("film"))]
        # The newest row of each command, of the comparisons made under the sealed match.
        self.assertEqual(product_result.read_from(BLOCK, seen, "exact"), [0, 2, 4])
        self.assertEqual(product_result.read_from(BLOCK, seen, "tolerance"), [3])
        self.assertEqual(product_result.read_from(BLOCK, seen, None), [])


class ProductRulerTests(unittest.TestCase):
    """The product's own measure: every text file counted alike, on both sides."""

    def test_a_file_is_counted_whatever_kind_it_is_and_what_is_no_text_is_said(self):
        from nanolize.code_size import measure_code_size
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "tree"
            files = {"examples/film/film.mjs": "export const frames = 24;\n", "docs/README.md": "# The film\n\nA film.\n",
                     "Makefile": "film:\n\tnode examples/film/film.mjs\n", "tests/test_film.py": "def test_film():\n    assert True\n",
                     "src/core.py": "FRAMES = 24\n"}
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            (root / "art.bin").write_bytes(b"\x00\x01\x02film")
            (root / "latin.txt").write_bytes("caf\xe9".encode("latin-1"))
            (root / "link").symlink_to("src/core.py")
            (root.parent / "outside.c").write_text("int outside;\n")
            (root / "vendor").mkdir()
            names = [*files, "art.bin", "latin.txt", "link", "vendor", "gone.c", "../outside.c"]
            counted = product_result.count(root, names)
            # Every text file has its tokens: the example, the document, the build file and the test as the source.
            self.assertEqual(sorted(counted["inventory"]), sorted(files))
            self.assertTrue(all(entry["tokens"] > 0 and len(entry["sha256"]) == 64 for entry in counted["inventory"].values()))
            self.assertEqual(counted["total_tokens"], sum(entry["tokens"] for entry in counted["inventory"].values()))
            # What holds no text counts nothing and is said (a picture, a link, a directory Git names), and the count
            # is complete with it; what could not be read, or lies outside the tree, leaves the count incomplete.
            self.assertEqual({name: entry["category"] for name, entry in counted["excluded_files"].items()},
                             {"art.bin": "not_text", "latin.txt": "not_text", "link": "link", "vendor": "not_text",
                              "gone.c": "unmeasured", "../outside.c": "unmeasured"})
            self.assertTrue(all(entry.get("tokens") == 0 for entry in counted["excluded_files"].values()
                                if entry["category"] != "unmeasured"))
            self.assertEqual((counted["complete"], counted["whole"]), (False, False))
            held = product_result.count(root, [*files, "art.bin", "latin.txt", "link", "vendor"])
            self.assertEqual((held["complete"], held["whole"], held["total_tokens"]), (True, True, counted["total_tokens"]))
            # The same count of some files, for a caller that has no job: the tokens by path, 0 for what holds no
            # text and None for what was not counted.
            some = ["docs/README.md", "examples/film/film.mjs", "art.bin", "link", "vendor", "gone.c", "../outside.c"]
            self.assertEqual(product_result.counted(root, some), {
                "docs/README.md": counted["inventory"]["docs/README.md"]["tokens"],
                "examples/film/film.mjs": counted["inventory"]["examples/film/film.mjs"]["tokens"],
                "art.bin": 0, "link": 0, "vendor": 0, "gone.c": None, "../outside.c": None})
            self.assertEqual(product_result.counted(root, []), {})
            # A link is known by where it leads, a file that is no text by its bytes: a changed one is a changed file.
            (root / "link").unlink()
            (root / "link").symlink_to("Makefile")
            (root / "art.bin").write_bytes(b"\x00other")
            again = product_result.count(root, ["link", "art.bin"])["excluded_files"]
            self.assertTrue(all(again[name]["sha256"] != counted["excluded_files"][name]["sha256"] for name in again))
            # Completeness is asked of the files the size is read from: one elsewhere that was not counted leaves
            # the whole tree's total a subtotal, and nothing else.
            asked = product_result.count(root, names, first={"src/core.py", "Makefile"})
            self.assertEqual((asked["complete"], asked["whole"]), (True, False))
            asked = product_result.count(root, names, first={"src/core.py", "gone.c"})
            self.assertEqual((asked["complete"], asked["whole"]), (False, False))
            # The measure of a job of checks files three of the five by their kind and counts nothing for them.
            generic = measure_code_size(root)
            self.assertLess(set(generic["inventory"]) & set(files), set(files))
            self.assertLess(generic["total_tokens"], counted["total_tokens"])
            # A file beyond what one measurement reads is not read, and the count says it is not complete.
            with unittest.mock.patch.object(product_result, "TEXT_ROOM", 30):
                short = product_result.count(root, [*files, "art.bin"])
                # The files the size is read from are read first: the room goes to them.
                asked = product_result.count(root, [*files, "art.bin"], first={"src/core.py"})
            self.assertFalse(short["complete"])
            self.assertEqual({entry["category"] for entry in short["excluded_files"].values()}, {"unmeasured", "not_text"})
            self.assertEqual((sorted(asked["inventory"]), asked["complete"], asked["whole"]), (["src/core.py"], True, False))
            # A file that grew while it was read was not read as it is: it is not counted.
            import os
            with unittest.mock.patch.object(os, "fstat", return_value=types.SimpleNamespace(st_size=3)):
                grown = product_result.count(root, ["src/core.py"])
            self.assertEqual((grown["inventory"], grown["excluded_files"], grown["complete"]),
                             ({}, {"src/core.py": {"category": "unmeasured"}}, False))

    def test_both_sides_are_counted_alike_from_the_jobs_copy_of_the_original_and_the_candidates_tracked_files(self):
        import subprocess
        from nanolize.job_tools import freeze
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            reviewed, job, tree = base / "reviewed", base / "job", base / "job" / "worktree"

            def write(root, files):
                for name, text in files.items():
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text(text)

            def git(*arguments):
                subprocess.run(["git", "-C", str(tree), "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                                "-c", "commit.gpgsign=false", *arguments], check=True, capture_output=True)

            original = {"film.mjs": "export const frames = 24;\n", "docs/README.md": "# The film\n\nA film in two scenes.\n",
                        "lib/shapes.mjs": "export const shapes = [];\n"}
            write(reviewed, original)
            write(tree, {**original, "docs/README.md": "# The film\n", "lib/new.mjs": "export const added = 1;\n"})
            git("init", "--quiet")
            git("add", "--all")
            git("commit", "--quiet", "-m", "candidate")
            write(tree, {"build/frame.txt": "what a render left behind\n"})  # in the tree, tracked by nothing
            # The plan's measure counted one file and filed the two others by their kind.
            plan = {"root": str(reviewed), "size_measurement": {
                "inventory": {"film.mjs": {"tokens": 7}},
                "excluded_files": {"docs/README.md": {"category": "outside"}, "lib/shapes.mjs": {"category": "outside"}}}}
            record = acceptance.product_measurement({}, plan, job, tree)
            self.assertEqual((record["ruler"], sorted(record["tokenizer"])),
                             ("product", ["encoding", "library", "ranks_sha256", "version"]))
            # Every file of the original the plan lists is counted, however the plan filed it; of the candidate
            # every file its tree tracks, and nothing a render left there.
            self.assertEqual(sorted(record["original"]["inventory"]), sorted(original))
            self.assertEqual(sorted(record["code"]["inventory"]), ["docs/README.md", "film.mjs", "lib/new.mjs", "lib/shapes.mjs"])
            # One ruler: the same bytes are the same count on both sides, and a shortened document is fewer tokens.
            for name in ("film.mjs", "lib/shapes.mjs"):
                self.assertEqual(record["original"]["inventory"][name], record["code"]["inventory"][name])
            self.assertGreater(record["original"]["inventory"]["docs/README.md"]["tokens"],
                               record["code"]["inventory"]["docs/README.md"]["tokens"])
            self.assertEqual([(record[side]["complete"], record[side]["whole"]) for side in ("original", "code")], [(True, True)] * 2)
            # The original is the job's own copy of it where the job has one, not the tree that was reviewed.
            write(job / freeze.ORIGINAL, {**original, "film.mjs": "export const frames = 24;\nexport const rate = 12;\n"})
            kept = acceptance.product_measurement({}, plan, job, tree)["original"]["inventory"]["film.mjs"]
            self.assertGreater(kept["tokens"], record["original"]["inventory"]["film.mjs"]["tokens"])
            # Which files a side must have counted to be complete: the units' and the need sets', and in the
            # candidate the files the original does not have. A file elsewhere leaves only the total a subtotal.
            write(job / "product", {"units.json": json.dumps([{"id": "film", "files": ["film.mjs", "docs/README.md"]}])})
            (job / freeze.ORIGINAL / "lib" / "shapes.mjs").unlink()
            (tree / "lib" / "shapes.mjs").unlink()
            elsewhere = acceptance.product_measurement({}, plan, job, tree)
            self.assertEqual([(elsewhere[side]["complete"], elsewhere[side]["whole"]) for side in ("original", "code")],
                             [(True, False)] * 2)
            (tree / "lib" / "new.mjs").unlink()
            added = acceptance.product_measurement({}, plan, job, tree)
            self.assertEqual((added["original"]["complete"], added["code"]["complete"]), (True, False))
            (tree / "film.mjs").unlink()
            (job / freeze.ORIGINAL / "film.mjs").unlink()
            owned = acceptance.product_measurement({}, plan, job, tree)
            self.assertEqual((owned["original"]["complete"], owned["code"]["complete"]), (False, False))
            # A tree whose files Git cannot list is no measurement: nothing is counted of it.
            with self.assertRaisesRegex(RuntimeError, "could not be listed"):
                acceptance.product_measurement({}, plan, job, reviewed)

    def test_a_file_below_a_directory_the_plan_skips_is_counted_once_on_each_side(self):
        import subprocess
        from nanolize import repository
        from nanolize.job_tools import freeze
        # The plan's snapshot lists nothing below such a directory, and Git tracks what lies there: the need set,
        # the units and the candidate's list are cut from Git.
        self.assertIn("vendor", repository.SKIP_DIRS)

        def write(root, files):
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)

        def commit(root):
            for arguments in (("init", "--quiet"), ("add", "--all"), ("commit", "--quiet", "-m", "fixture")):
                subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                                "-c", "commit.gpgsign=false", *arguments], check=True, capture_output=True)

        library = "".join("export function part%d(x) { return x * %d + 1; }\n" % (index, index) for index in range(40))
        original = {"film.mjs": "import { part1 } from './vendor/lib/three.js';\nexport const frames = part1(24);\n"
                                "export const unused = [1, 2, 3, 4, 5, 6, 7, 8];\n",
                    "vendor/lib/three.js": library, "vendor/lib/LICENSE": "Permission is hereby granted, free of charge.\n",
                    "vendor/lib/extra.js": "export const never = 'no render reads this';\n", "notes.md": "# Notes\n"}
        delivered = {"film.mjs": "import { part1 } from './vendor/lib/three.js';\nexport const frames = part1(24);\n",
                     "vendor/lib/three.js": library, "vendor/lib/LICENSE": original["vendor/lib/LICENSE"]}
        units = [{"id": "film", "files": ["film.mjs", "vendor/lib/three.js"]}]
        contract = {**CONTRACT, "need": ["film.mjs", "vendor/lib/three.js"]}
        # What the snapshot gives: the files outside the skipped directory.
        measured = {"inventory": {"film.mjs": {"tokens": 30}}, "excluded_files": {"notes.md": {"category": "outside"}}}

        def said(record):
            rows = product_result.units(units, record["original"], record)
            sizes = product_result.sizes(contract, record["original"], record, rows)
            return rows[0], sizes, product_result.size(sizes, record)

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            job, tree = base / "job", base / "job" / "worktree"
            kept = job / freeze.ORIGINAL
            write(kept, original)
            commit(kept)
            write(tree, delivered)
            commit(tree)
            write(job / "product", {"units.json": json.dumps(units), "contract.json": json.dumps(contract)})
            plan = {"root": str(base / "reviewed"), "size_measurement": measured}
            record = acceptance.product_measurement({}, plan, job, tree)
            before, after = record["original"]["inventory"], record["code"]["inventory"]
            # The original is listed as the candidate is: every file Git tracks of it, the plan's names among them.
            self.assertEqual(sorted(before), sorted(original))
            for name in ("vendor/lib/three.js", "vendor/lib/LICENSE"):
                self.assertEqual(before[name], after[name])
            self.assertEqual([(record[side]["complete"], record[side]["whole"]) for side in ("original", "code")], [(True, True)] * 2)
            row, sizes, size = said(record)
            library_tokens, film = before["vendor/lib/three.js"]["tokens"], before["film.mjs"]["tokens"]
            self.assertGreater(library_tokens, 10 * film)
            # The unit's file below vendor/ counts on both sides, once: the unit became smaller by what film.mjs lost,
            # nothing the original holds is called new, and less than the whole is retained.
            self.assertEqual(row, {"id": "film", "original_tokens": film + library_tokens,
                                   "tokens": after["film.mjs"]["tokens"] + library_tokens, "state": "reduced",
                                   "reverted_files": 0})
            self.assertLess(after["film.mjs"]["tokens"], film)
            self.assertEqual((sizes["new_files"], sizes["new_tokens"]), (0, 0))
            self.assertEqual((sizes["need_tokens"], sizes["delivered_tokens"]),
                             (film + library_tokens, after["film.mjs"]["tokens"] + library_tokens))
            self.assertEqual(sizes["original_tokens"], sum(entry["tokens"] for entry in before.values()))
            self.assertEqual((size["baseline_tokens"], size["total_tokens"]), (sizes["need_tokens"], sizes["delivered_tokens"]))
            self.assertLess(size["retained_percent"], 100)
            self.assertGreater(size["retained_percent"], 90)
            # A tracked file there that no render read and the delivery does not hold is left out, and is counted so.
            self.assertEqual(product_result.left_out(contract, record["original"], record)["files"], 2)
            # Listed by the plan's names alone, the same job read the library as 0 tokens in the original, its unit as
            # grown, the library and its licence as new files, and more than the whole as retained: the fault.
            narrow = {**record, "original": product_result.count(kept, set(measured["inventory"]) | set(measured["excluded_files"]),
                                                                 {"film.mjs", "vendor/lib/three.js"})}
            wrong = said(narrow)
            self.assertEqual((wrong[0]["original_tokens"], wrong[0]["state"], wrong[1]["new_files"]), (film, "changed", 2))
            self.assertGreater(wrong[2]["retained_percent"], 1000)
            # A file the delivery holds that the original does not have is still new, once, and of no unit.
            write(tree, {"shared/common.mjs": "export const shared = 1;\n"})
            commit(tree)
            more = acceptance.product_measurement({}, plan, job, tree)
            self.assertEqual(said(more)[1]["new_files"], 1)
            self.assertEqual(said(more)[1]["delivered_tokens"],
                             sizes["delivered_tokens"] + more["code"]["inventory"]["shared/common.mjs"]["tokens"])
            # A unit that names a file the original does not hold (one the job made) asks nothing of the original:
            # that side is complete, and it does not say of a file it never had that it could not be counted.
            write(job / "product", {"units.json": json.dumps([{"id": "film", "files": [*units[0]["files"], "shared/common.mjs"]}])})
            made = acceptance.product_measurement({}, plan, job, tree)["original"]
            self.assertEqual((made["complete"], made["whole"], "shared/common.mjs" in made["excluded_files"]), (True, True, False))
            write(job / "product", {"units.json": json.dumps(units)})

        # A project that is a folder of its repository is listed below that folder, as its candidate is.
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            job = base / "job"
            write(job / freeze.ORIGINAL / "app", original)
            write(job / freeze.ORIGINAL, {"README.md": "# The repository\n"})
            commit(job / freeze.ORIGINAL)
            write(job / "worktree" / "app", delivered)
            commit(job / "worktree")
            write(job / "product", {"units.json": json.dumps(units), "contract.json": json.dumps(contract)})
            below = acceptance.product_measurement({"project_subdir": "app"}, {"root": str(base / "reviewed"), "size_measurement": measured},
                                                   job, job / "worktree" / "app")
            self.assertEqual(sorted(below["original"]["inventory"]), sorted(original))
            self.assertEqual((said(below)[1]["new_files"], said(below)[0]["state"]), (0, "reduced"))

        # An original that Git does not list (a plain folder): the plan's names, and each file the size is read from
        # that the folder holds, so the unit's file below vendor/ counts there too. What nothing names is not known
        # of such a folder: the licence is then a file the original is not said to have.
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            job, tree = base / "job", base / "job" / "worktree"
            write(job / freeze.ORIGINAL, original)
            write(tree, delivered)
            for root in (job / freeze.ORIGINAL, tree):  # a link that leads nowhere: held, and no text
                (root / "latest").symlink_to("out/film.mp4")
            commit(tree)
            linked = [{"id": "film", "files": [*units[0]["files"], "latest"]}]
            write(job / "product", {"units.json": json.dumps(linked), "contract.json": json.dumps(contract)})
            self.assertIsNone(acceptance._tracked(job / freeze.ORIGINAL))
            plain = acceptance.product_measurement({}, {"root": str(base / "reviewed"), "size_measurement": measured}, job, tree)
            self.assertEqual(sorted(plain["original"]["inventory"]), ["film.mjs", "notes.md", "vendor/lib/three.js"])
            self.assertEqual({name: entry["category"] for name, entry in plain["original"]["excluded_files"].items()},
                             {"latest": "link"})
            row, sizes, size = said(plain)
            self.assertEqual((row["state"], sizes["new_files"]), ("reduced", 1))
            self.assertEqual(sizes["new_tokens"], plain["code"]["inventory"]["vendor/lib/LICENSE"]["tokens"])
            self.assertLess(size["retained_percent"], 101)
            # A name of the records that is no path below the tree is not looked for outside it.
            write(job / "product", {"units.json": json.dumps([{"id": "film", "files": [*units[0]["files"], "../" + freeze.ORIGINAL
                                                                                     + "/notes.md", str(base / "job" / "product"
                                                                                                         / "units.json")]}])})
            odd = acceptance.product_measurement({}, {"root": str(base / "reviewed"), "size_measurement": measured}, job, tree)
            self.assertEqual(sorted(odd["original"]["inventory"]), ["film.mjs", "notes.md", "vendor/lib/three.js"])
            self.assertEqual((odd["original"]["excluded_files"], odd["original"]["complete"]), ({}, True))

    def test_the_measure_tool_of_a_product_job_keeps_the_products_measurement_and_says_what_was_counted(self):
        code = {"complete": True, "whole": True, "total_tokens": 600, "inventory": {"film.mjs": {"tokens": 600}},
                "excluded_files": {"logo.png": {"category": "not_text", "tokens": 0}, "latest": {"category": "link", "tokens": 0},
                                   "big.json": {"category": "unmeasured"}}}
        for sides, outcome in (({}, "measured"), ({"original": {**MEASURED["original"], "complete": False}}, "incomplete"),
                               ({"code": {**code, "complete": False}}, "incomplete")):
            record, saved = {**MEASURED, "code": code, **sides}, []
            ctx = types.SimpleNamespace(config={"product": BLOCK}, read=lambda name: {"read": name}, job_dir="job",
                                        worktree="tree", save=lambda kind, value: saved.append((kind, value)))
            with unittest.mock.patch.object(acceptance, "product_measurement", return_value=record) as made, \
                    unittest.mock.patch.object(acceptance, "measure_code") as ordinary_measure:
                answer = acceptance.measure(ctx)
            made.assert_called_once_with(ctx.config, {"read": "plan.json"}, "job", "tree")
            ordinary_measure.assert_not_called()  # the ruler of a job of checks is not asked
            self.assertEqual(saved, [("measurement", record)])
            self.assertEqual(answer, {"outcome": outcome, "tokens": {"total": 600, "original": 900},
                                      "files": {"counted": 1, "not_text": 2, "unmeasured": 1}})
        # A job of checks is measured as it always was.
        ctx = types.SimpleNamespace(config={}, read=lambda name: {"read": name}, worktree="tree", save=lambda kind, value: None)
        with unittest.mock.patch.object(acceptance, "product_measurement") as made, \
                unittest.mock.patch.object(acceptance, "measure_code", return_value=({"code": {}}, {"outcome": "measured"})):
            self.assertEqual(acceptance.measure(ctx), {"outcome": "measured"})
        made.assert_not_called()

    def test_the_files_the_size_is_read_from_are_the_units_and_the_need_sets(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            self.assertIsNone(acceptance._reduced(job))  # no record names any: every file is asked for
            (job / "product").mkdir()
            (job / "product" / "contract.json").write_text(json.dumps({"need": ["a.c"], "need_wide": ["a.c", "tools/t.py"]}))
            self.assertEqual(acceptance._reduced(job), {"a.c", "tools/t.py"})
            (job / "product" / "units.json").write_text(json.dumps([{"id": "u", "files": ["a.c", "docs/README.md"]}, "x"]))
            self.assertEqual(acceptance._reduced(job), {"a.c", "tools/t.py", "docs/README.md"})
            self.assertEqual(acceptance.product_units(job), [{"id": "u", "files": ["a.c", "docs/README.md"]}, "x"])
            (job / "product" / "units.json").write_text(json.dumps({"units": [{"id": "u", "files": ["b.c"]}]}))
            self.assertEqual((acceptance.product_units(job), acceptance._reduced(job)),
                             ([{"id": "u", "files": ["b.c"]}], {"a.c", "tools/t.py", "b.c"}))
            (job / "product" / "units.json").write_text("{no json")
            (job / "product" / "contract.json").write_text("[]")
            self.assertEqual((acceptance.product_units(job), acceptance.product_record(job, "contract.json"),
                              acceptance._reduced(job)), (None, [], None))


class ProductRecordsTests(unittest.TestCase):
    """The job's own records acceptance and a delivery read beside the comparisons."""

    def test_the_level_a_delivered_candidate_started_from_is_the_newest_start_up_to_it(self):
        from nanolize.job_tools import deliver

        def state(*made):
            records = [{"id": "candidate-%d" % number, "made": item} for number, item in enumerate(made, 1)]
            with unittest.mock.patch.object(ledger, "candidates", return_value=records):
                return [deliver._level(None, record["id"]) for record in records]
        start = {"by": "original", "mode": "product_start"}
        author = {"by": "author", "mode": "repair"}
        self.assertEqual(state({**start, "level": "narrow"}, author, {**start, "level": "wide"}, author),
                         ["narrow", "narrow", "wide", "wide"])
        # A start that names no level, or one the code does not know, says none; an author's candidate says none.
        self.assertEqual(state(start, author, {**start, "level": "everything"}, {"by": "author", "level": "wide"}),
                         [None, None, None, None])

    def test_the_units_are_read_from_a_list_or_from_a_record_that_holds_it(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            self.assertIsNone(acceptance.product_units(job))  # a job without the record
            (job / "product").mkdir()
            record = job / "product" / "units.json"
            record.write_text(json.dumps(UNITS))
            self.assertEqual([unit["id"] for unit in acceptance.product_units(job)], [unit["id"] for unit in UNITS])
            record.write_text(json.dumps({"units": UNITS[:1], "schema": 1}))
            self.assertEqual([unit["id"] for unit in acceptance.product_units(job)], ["unit-scene-a"])
            for other in ("{not json", json.dumps({"units": "many"}), json.dumps("units")):
                record.write_text(other)
                self.assertIsNone(acceptance.product_units(job), other)  # a record that is no list says less, and ends nothing

    def test_the_sealed_contract_is_read_for_its_match_and_its_hidden_commands_and_one_that_cannot_be_read_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            self.assertEqual(acceptance.product_sealed(job), (None, []))  # not sealed yet: nothing is evidence
            (job / "product").mkdir()
            sealed = job / "product" / "contract.json"
            for match in ("exact", "tolerance"):
                sealed.write_text(json.dumps({"match": match, "hidden": {"commands": {"hidden-1": {}}}}))
                self.assertEqual(acceptance.product_sealed(job), (match, ["hidden-1"]))
            sealed.write_text(json.dumps({"match": "visual", "acceptance": VISUAL["acceptance"]}))
            self.assertEqual(acceptance.product_sealed(job), ("visual", []))
            # A match this code does not know is none: nothing is evidence, as without a contract.
            for unknown in ({"match": "loose"}, {"commands": {}}, {"match": None}):
                sealed.write_text(json.dumps(unknown))
                self.assertEqual(acceptance.product_sealed(job), (None, []))
            # A contract that holds no JSON object is no contract: said as that, never a guess and never a plain error.
            for broken in ("{not json", json.dumps(["exact"]), json.dumps("exact"), ""):
                sealed.write_text(broken)
                with self.assertRaises(Refused) as refused:
                    acceptance.product_sealed(job)
                self.assertEqual(str(refused.exception), acceptance.PRODUCT_UNREADABLE)


if __name__ == "__main__":
    unittest.main()
