# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A product job that is compared by pictures and declares a quick command beside its film: frozen,
compared at both tiers and delivered by the job's own tools.

tests/test_product_visual_job.py takes a job of the pictures project (product_pictures) through its
tools with the film's command alone; a quick command beside a film stood only in records made by
hand. Here the block is declared as a host declares one: the command that is delivered first (the
film, tier full), a quick command of the same film at half the size second (tier probe), and every
render is a real one. The freeze seals the job visual and holds BOTH commands by the pictures their
encoder reads, each with the limits of its own output and its own kept packs. The original's own
code is identical at both tiers; a candidate whose pictures differ by a level in one channel is
within the bounds at both, and each row keeps the verdict of its output; a candidate whose pictures
are visibly other ones is different at the tier it is compared at. A candidate that is within the
bounds at every declared command is delivered as succeeded, and the result says a pass within the
bounds of both commands. The tests skip themselves where the project cannot be rendered or traced.

The last class lets the job's own order (strategies.product) choose every step, as it does for the
sample film (tests/test_product_strategy.py, SampleFilm), and read what each comparison left as the
delivery will: four units in two layers and an author that is a script, which takes a curve no scene
calls out of the shared header and makes scene A's blue differ by a level. The reduced film is
within the bounds at the quick command and at the film, and the order delivers it.

The quick command's flicker is measured and not held (product_visual.UNHELD: a quick command may
render a sample of the film's frames): its sealed limit and its row's figure say so, and the film's
say nothing of the kind. The rule itself is held in tests/test_product_visual.py and
tests/test_product_visual_job.py.
"""
import hashlib
import json
import shutil
import unittest
from unittest.mock import patch

import product_film as film
import product_pictures as pictures
import product_sample as sample
import test_product_reference as reference
import test_product_visual_job as visual_job
from nanolize import execution, product_trace, product_visual, strategies
from nanolize.job_tools import invoke, product

FILM, SMALL = pictures.FILM, reference.SMALL
# The declared commands in the block's order: (id, tier, the film it writes, the size of its pictures).
COMMANDS = (("film", "full", FILM, "%dx%d" % (sample.WIDTH, sample.WIDTH // 2)),
            ("film-small", "probe", SMALL, "%dx%d" % (sample.WIDTH // 2, sample.WIDTH // 4)))
# ... and in the order a job compares them while it works: the quick one, then the one that is delivered.
TIERS = tuple((tier, name, output) for name, tier, output, _ in reversed(COMMANDS))
BOUNDS = product_visual.BOUNDS[product_visual.VERSION]
# One more thing the film job's scripted author (product_film.AUTHOR) can be told to do: the change of the
# pictures project's candidate ``changed``, a level in one channel of some of scene A's pictures.
LEVEL = "    if step == 'level': edit(%r, %r, %r)\n" % pictures.VARIANTS["changed"][0]


def declared():
    """The product block of the pictures project with a quick command, as a host declares one: the
    sample's own two commands, the one that is delivered first."""
    block = json.loads(sample.PRODUCT.read_text(encoding="utf-8"))
    return {**block, "commands": sorted(block["commands"], key=lambda command: command["tier"] != "full")}


def held(name):
    """The figures a test of the command ``name`` reads the bound of: every one of the film's, and
    of the quick command's every one but flicker (the module's last paragraph)."""
    return [figure for figure in product_visual.FIGURES if name == "film" or figure != "flicker"]


def unheld(tier):
    """Of each figure, why a command of ``tier`` is not held to it (None: it is held): what the
    sealed limits and a row's figures say under ``unheld``."""
    return {**dict.fromkeys(product_visual.FIGURES), **({"flicker": "probe"} if tier == "probe" else {})}


class TwoCommands(visual_job.Pictured):
    """A product job of the pictures project whose block declares the film and a quick command."""

    def setUp(self):
        super().setUp()
        self.block = declared()

    def compared(self, config, tier, name):
        """One comparison of the current candidate at ``tier``: (what the caller is told, the one row the
        observation keeps, the verdicts of that row by output). A tier of this block is one command."""
        found = invoke(config, "compare_product", {"tier": tier})
        self.assertEqual((found["tier"], found["match"], [told["id"] for told in found["commands"]]), (tier, "visual", [name]))
        row, = self.observation(config, found["artifact"])["commands"]
        self.assertEqual((row["id"], row["tier"], row["status"]), (name, tier, found["commands"][0]["status"]))
        return found, row, (row.get("difference") or {}).get("visual") or {}


class FreezeTests(TwoCommands):
    def test_a_job_with_a_quick_command_beside_its_film_is_frozen_visual_and_both_commands_are_held_by_their_pictures(self):
        config, directory, captured = self.frozen(self.block)
        self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "commands", "renders")},
                         {"outcome": "captured", "match": "visual", "asked": "visual", "why": None, "commands": 2, "renders": 2})
        sealed = product.contract(directory)
        self.assertEqual((sealed["match"], sealed["acceptance"]["mode"], sealed["acceptance"]["asked"], sealed["acceptance"]["why"]),
                         ("visual", "visual", "visual", None))
        # The contract keeps the commands as they were declared: the one that is delivered first.
        self.assertEqual([(command["id"], command["tier"]) for command in sealed["block"]["commands"]],
                         [(name, tier) for name, tier, _, _ in COMMANDS])
        self.assertEqual({name: found["tier"] for name, found in sealed["commands"].items()},
                         {name: tier for name, tier, _, _ in COMMANDS})
        for name, tier, output, picture in COMMANDS:
            with self.subTest(command=name):
                kept = product_visual.kept_name(output)
                stated = sealed["commands"][name]["reference"]["visual"]
                # Each command is held by the pictures of its own film, and of no other: how many, of which size,
                # and the pack of each of its two renders by its digest.
                self.assertEqual(sorted(stated), [output])
                packs = [product.render_directory(directory, name, number) / kept for number in (1, 2)]
                self.assertEqual({key: stated[output][key] for key in ("pictures", "picture", "sha256")},
                                 {"pictures": pictures.FRAMES, "picture": picture,
                                  "sha256": [hashlib.sha256(pack.read_bytes()).hexdigest() for pack in packs]})
                self.assertEqual(visual_job.packs(directory, name), {1: [kept], 2: [kept]})
                # The limits of that output: every figure has one, at the fixed bound (the original's own pictures
                # are the same in both renders, at either size).
                limits = stated[output]["limits"]
                self.assertLessEqual(set(product_visual.FIGURES), set(limits))
                self.assertEqual({figure: limits[figure]["bound"] for figure in held(name)},
                                 {figure: BOUNDS[figure] for figure in held(name)})
                # The quick command is measured by flicker and not held to it; the film is held to every figure.
                self.assertEqual({figure: limit.get("unheld") for figure, limit in limits.items()}, unheld(tier))
                # The encoder step of that command is a record of the reference: it read the pictures the render
                # wrote, which have the same names at either size.
                recorded = json.loads((directory / "product" / "reference" / name / product.VISUAL).read_text())
                self.assertEqual((sorted(recorded), recorded[output]["plan"]["pictures"]), ([output], pictures.PICTURES))
        # Two films of two sizes: the packs of the two commands are not one pack.
        digests = [sealed["commands"][name]["reference"]["visual"][output]["sha256"] for name, _, output, _ in COMMANDS]
        self.assertEqual([len(set(found)) for found in digests], [1, 1])
        self.assertNotEqual(digests[0], digests[1])
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_kept", "product_match_visual"]))
        done = invoke(config, "seal_contract")
        self.assertEqual((done["outcome"], done["match"]), ("done", "visual"))
        self.assertEqual(execution._read(directory / "verification-bundle.json")["product"]["match"], "visual")
        # The sealed original is its own reference at the quick command and at the film: nothing is measured.
        for tier, name, _ in TIERS:
            found, row, verdicts = self.compared(config, tier, name)
            self.assertEqual((found["outcome"], row["status"], row["bytes_equal"], verdicts), ("identical", "identical", True, {}), tier)


class CandidateTests(TwoCommands):
    def test_a_candidate_outside_the_bounds_is_different_and_one_within_them_is_within_bounds_at_both_tiers_and_is_delivered(self):
        config, directory = self.sealed(self.block)
        self.assertEqual(invoke(config, "start_from_original")["outcome"], "done")
        # Scene a's blue four levels up, a change an eye sees: different at the quick command and at the film.
        invoke(config, "test_product_candidate", {"files": pictures.files("far")})
        for tier, name, output in TIERS:
            with self.subTest(candidate="far", tier=tier):
                found, row, verdicts = self.compared(config, tier, name)
                self.assertEqual((found["outcome"], row["status"]), ("different", "different"))
                verdict, told = verdicts[output], found["commands"][0]
                # The film is what the original's encoder writes of these pictures: it is the pictures that are too
                # far, in frames of scene a (and at most the first one after it, which is what flicker reads).
                self.assertEqual((verdict["within"], verdict["film"]["held"], verdict["missing"]), (False, True, []))
                self.assertGreater(verdict["share"], 1)
                frames = {frame for figure in held(name) for first, last in verdict["figures"][figure]["outside"]
                          for frame in range(first, last + 1)}
                self.assertTrue(frames and frames <= set(range(sample.SCENE + 1)), sorted(frames))
                self.assertEqual((told["share"], told["worst"]), (verdict["share"], verdict["worst"]))
                self.assertGreater(told["outside"], 0)
                self.assertEqual(self.events(directory)[-1], ("product_compare", ["product_different"]))
        # Some of scene a's pictures a level off in one channel: within the bounds at both.
        saved = invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        for tier, name, output in TIERS:
            with self.subTest(candidate="changed", tier=tier):
                found, row, verdicts = self.compared(config, tier, name)
                self.assertEqual((found["outcome"], row["status"], row["bytes_equal"]), ("within_bounds", "within_bounds", False))
                # The row keeps the verdict of the command's own film: within, how much of a bound was used and of
                # which figure, and every figure's reading.
                self.assertEqual(sorted(verdicts), [output])
                verdict, told = verdicts[output], found["commands"][0]
                self.assertEqual({key: verdict[key] for key in ("within", "bounds", "pictures", "missing")},
                                 {"within": True, "bounds": product_visual.VERSION, "pictures": pictures.FRAMES, "missing": []})
                self.assertIs(verdict["film"]["held"], True)  # the film is what the original's encoder writes of these pictures
                self.assertTrue(0 < verdict["share"] <= 1, verdict)
                self.assertIn(verdict["worst"], product_visual.FIGURES)
                self.assertLessEqual(set(product_visual.FIGURES), set(verdict["figures"]))
                for figure in held(name):
                    reading = verdict["figures"][figure]
                    self.assertTrue(reading["reading"] <= reading["bound"] and not reading["outside"], (figure, reading))
                # The row says which figure the command was not held to, as its sealed limit does.
                self.assertEqual({figure: entry.get("unheld") for figure, entry in verdict["figures"].items()}, unheld(tier))
                self.assertEqual(verdict["figures"]["flicker"]["outside"], [])
                # The caller reads the same share of the same figure, and that no frame lies outside.
                self.assertEqual((told["share"], told["worst"], told["outside"]), (verdict["share"], verdict["worst"], 0))
                # ... beside where the films differ, as every differing row says it.
                self.assertEqual((row["difference"]["outputs"], row["difference"]["structure"]), ([output], []))
                self.assertGreater(row["difference"]["magnitude"]["frames_differing"], 0)
                self.assertEqual(self.events(directory)[-1], ("product_compare", ["product_within_bounds"]))
            if tier == "probe":
                # The quick command alone is no comparison of the command that is delivered: nothing is
                # delivered of it unless its owner asks by name.
                self.assertEqual(invoke(config, "deliver", {"reason": "Only the quick look"})["outcome"], "blocked")
        # Every declared command is within the bounds on this candidate: it is delivered, with no requirement named.
        self.assertEqual(invoke(config, "evaluate_acceptance", {"profile": "behavior"})["outcome"], "passed")
        delivered = invoke(config, "deliver", {"reason": "Every render is within the bounds"})
        self.assertEqual({key: delivered.get(key) for key in ("outcome", "gaps", "failed", "match", "candidate")},
                         {"outcome": "succeeded", "gaps": [], "failed": False, "match": "visual", "candidate": saved["candidate_id"]})
        public = json.loads((directory / "public.json").read_text())
        result = public["result"]
        self.assertEqual((public["status"], result["mode"], result["candidate"]), ("succeeded", "product", saved["candidate_id"]))
        self.assertEqual(result["acceptance"]["outcome"], "passed")
        block = result["product"]
        self.assertEqual((block["match"], block["acceptance"]), ("visual", product.contract(directory)["acceptance"]))
        # Both declared commands are in the result, each within the bounds at its own size: what the candidate
        # before it rendered is no row of this one.
        self.assertEqual({row["id"]: (row["tier"], row["status"], row["bytes_equal"], row["picture"]) for row in block["commands"]},
                         {name: (tier, "within_bounds", False, picture) for name, tier, _, picture in COMMANDS})
        # What the pass used of the bounds: both commands passed within them, and the largest share of a bound
        # that one of them used, with its figure, is one a candidate within the bounds can have.
        passed = block["visual"]
        self.assertEqual((passed["bounds"], passed["commands"]), (product_visual.VERSION, 2))
        self.assertTrue(0 < passed["share"] <= 1, passed)
        self.assertIn(passed["worst"], product_visual.FIGURES)
        self.assertEqual(passed["figures"][passed["worst"]]["share"], passed["share"])
        # The renders differ from the reference, and the result counts them so: a pass within the bounds is not
        # said as an identical film.
        self.assertEqual(block["candidate_difference"]["commands"], 2)
        self.assertGreater(block["candidate_difference"]["frames_differing"], 0)
        # The first words of the delivery: the mode with the version of its bounds, and how many of the declared
        # commands passed within them.
        self.assertTrue(result["summary"].startswith("Visual mode (bounds of version %d): " % product_visual.VERSION), result["summary"])
        self.assertIn("within the bounds (2 commands, 2 within the bounds)", result["summary"])
        self.assertNotIn("frame by frame", result["summary"])
        self.assertEqual(invoke(config, "deliver", {"reason": "Again"})["outcome"], "blocked")  # a delivered job is delivered


@unittest.skipIf(visual_job.MISSING, visual_job.MISSING)
class OrderTests(film.FilmJob):
    """The order of a product job on the pictures project's job with a quick command, through its delivery."""

    def setUp(self):
        super().setUp()
        traced, lacking = product_trace.usable()
        if not traced:
            self.skipTest("no trace where these tests run: " + str(lacking))
        shutil.rmtree(self.root)  # the sample's repository: the pictures project takes its place
        pictures.project(self.root)
        self.head = pictures.head(self.root)

    def test_a_reduction_within_the_bounds_at_the_quick_command_and_at_the_film_is_delivered_by_the_jobs_own_order(self):
        with patch.object(film, "AUTHOR", film.AUTHOR + LEVEL):
            self.start({"unit-shared": {"implement": ["ease"]}, "unit-scene-a": {"implement": ["header_a level"]}},
                       block=declared())
        ended = self.play(until=None)  # through the delivery
        compared = [(params.get("tier"), result["outcome"]) for tool, params, result in self.taken if tool == "compare_product"]
        # A tier whose rows are all within the bounds is a verdict the order goes on with: it does not ask for
        # the same comparison again, which is where such a job once paused before its delivery.
        self.assertEqual(ended, strategies.DONE, (ended, self.tools(), compared))
        delivered = self.taken[-1]
        self.assertEqual((delivered[0], delivered[2]["outcome"], delivered[2]["gaps"], delivered[2]["match"]),
                         ("deliver", "succeeded", [], "visual"))
        # Every comparison the order asked for rendered the product, and the last one of each tier, which is of
        # the code that is delivered, used the bounds.
        self.assertLessEqual({outcome for _, outcome in compared}, {"identical", "within_bounds"}, compared)
        self.assertEqual(dict(compared), {"probe": "within_bounds", "full": "within_bounds"}, compared)
        # What is delivered: both reductions, and the pictures that differ by a level.
        kept = self.held()
        self.assertNotIn("ease", kept["src/common.h"])
        self.assertIn(pictures.VARIANTS["changed"][0][2], kept["src/scene_a.c"])
        self.assertNotIn("Scene A, two travelling waves", kept["src/scene_a.c"])
        result = json.loads((self.directory / "public.json").read_text())["result"]
        self.assertEqual((result["product"]["match"], result["product"]["visual"]["commands"]), ("visual", 2))
        self.assertTrue(result["summary"].startswith("Visual mode (bounds of version %d): " % product_visual.VERSION), result["summary"])
        self.assertIn("2 within the bounds", result["summary"])


if __name__ == "__main__":
    unittest.main()
