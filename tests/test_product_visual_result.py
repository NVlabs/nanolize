# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a delivery's result says of a pass within the bounds (product_result.visual), read from the
rows that a comparison of a job that compares by the pictures writes.

The rows here are made as the job makes them: each output's verdict is product_visual.judge's, with
what a render's record adds to it (whether the film is the re-encode of its pictures, the pictures
that are missing), and the row is job_tools.product._bounded's. So the result's reader is held to
the writer of the rows, and to no shape a test made up. Nothing here renders."""
import json
import unittest

from nanolize import product_contract, product_result, product_visual
from nanolize.job_tools import product

FILM, TITLES = "out/film.mp4", "out/titles.mp4"
BLOCK = {"kind": "video", "commands": [{"id": "film-small", "tier": "probe", "outputs": ["out/small.mp4"]},
                                       {"id": "film", "tier": "full", "outputs": [FILM]},
                                       {"id": "titles", "tier": "full", "outputs": [TITLES]}]}
SEALED = {"match": "visual", "commands": {},
          "acceptance": product_contract.seal_acceptance("visual", "visual", bounds=product_visual.VERSION, at="pictures")}
# One row of five readings a frame, in the order of product_visual.FIGURES: a film of three frames that is
# within every bound, and one whose second frame is above the bound of the largest block.
NEAR = [[0.5, 0.1, 0.2, 0.05, 0.0], [1.5, 0.3, 0.4, 0.1, 1.0], [0.0, 0.0, 0.0, 0.0, 0.5]]
FAR = [[0.5, 0.1, 0.2, 0.05, 0.0], [2.5, 0.3, 0.4, 0.1, 1.0], [0.0, 0.0, 0.0, 0.0, 0.5]]


def compared(name, output, readings, own=None):
    """The row of the command ``name`` whose film at ``output`` differs from the reference's in frames of its
    picture alone, as a comparison writes it: its pictures read ``readings``, against bounds widened by what
    the original's own renders read (``own``), and its film is the re-encode of its pictures."""
    found = {"equal": False, "structure": [], "streams": [
        {"output": output, "stream": 0, "type": "video", "units": [3, 3], "equal": 1, "differs": [[0, 1]], "first": 0, "timing": []},
        {"output": output, "stream": 1, "type": "audio", "units": [5, 5], "equal": 5, "differs": [], "first": None, "timing": []}]}
    verdict = {**product_visual.judge(readings, product_visual.limits(own=own)),
               "film": {"held": True, "why": None, "paths": []}, "missing": [], "nearest": 1,
               "similarity": {"ssim": 0.99, "vmaf": None}, "evidence": []}
    return product._bounded({"id": name, "tier": "full", "status": "not_compared", "bytes_equal": False},
                            {**found, "outputs": [output]}, found, {output: verdict})


def built(*rows, match="visual", contract=SEALED):
    """The result's product block of a delivery whose newest comparison holds ``rows``."""
    observed = {"kind": "product", "tier": "full", "match": match, "commands": [
        {"id": "film-small", "tier": "probe", "status": "identical", "bytes_equal": True}, *rows]}
    return product_result.build(BLOCK, observations=[observed], contract=contract)


class WithinTheBounds(unittest.TestCase):
    def test_the_figures_a_result_names_are_the_ones_a_verdict_measures(self):
        self.assertEqual([name for name, _ in product_result.VISUAL], list(product_visual.FIGURES))
        self.assertEqual(set(product_visual.judge(NEAR, product_visual.limits())["figures"]), set(product_visual.FIGURES))

    def test_a_pass_within_the_bounds_says_of_each_figure_the_reading_that_used_most_of_its_bound(self):
        film, titles = compared("film", FILM, NEAR), compared("titles", TITLES, NEAR, own={"largest_block": 4.0})
        self.assertEqual((film["status"], titles["status"]), ("within_bounds", "within_bounds"))
        said = built(film, titles)["visual"]
        # Both films read 1.5 at their largest block. The first is held to the fixed bound of 2, the second to 1.5
        # times what the original's own renders read (6): the figure is said as the first used it, three quarters
        # of its bound, and a reading is never set beside the bound of another output.
        # Each is said with the command it was read in and whether its bound there is the wider one.
        first = {"command": "film", "widened": False}
        self.assertEqual(said, {
            "bounds": product_visual.VERSION, "commands": 2, "share": 0.75, "worst": "largest_block", "command": "film",
            "figures": {"largest_block": {"reading": 1.5, "bound": 2.0, "share": 0.75, **first},
                        "mean_block": {"reading": 0.3, "bound": 0.5, "share": 0.6, **first},
                        "mean_pixel": {"reading": 0.4, "bound": 1.0, "share": 0.4, **first},
                        "far_pixels": {"reading": 0.1, "bound": 0.5, "share": 0.2, **first},
                        "flicker": {"reading": 1.0, "bound": 2.0, "share": 0.5, **first}}})
        self.assertEqual(list(said["figures"]), list(product_visual.FIGURES))
        self.assertEqual(built(titles)["visual"]["figures"]["largest_block"],
                         {"reading": 1.5, "bound": 6.0, "share": 0.25, "command": "titles", "widened": True})
        # Numbers by the figures' names and the id of a command: no output's path, no frame, nothing else of a
        # verdict (``"film":`` is the verdict's record of the film; the command of that id is named as a value).
        for word in ("out/", "frames", "outside", "own", "pictures", '"film":', "nearest", "similarity"):
            self.assertNotIn(word, json.dumps(said), word)

    def test_only_a_command_within_the_bounds_of_a_visual_job_counts(self):
        film, outside = compared("film", FILM, NEAR), compared("titles", TITLES, FAR)
        self.assertEqual(outside["status"], "different")
        # A command above a bound passed nothing: its figures are no part of what the pass was held to.
        partly = built(film, outside)["visual"]
        self.assertEqual((partly["commands"], partly["figures"]["largest_block"]["reading"]), (1, 1.5))
        # No bound was used where every render is identical, or where none is within: nothing is said then.
        same = {"id": "film", "tier": "full", "status": "identical", "bytes_equal": True}
        self.assertIsNone(built(same, {**same, "id": "titles"})["visual"])
        self.assertIsNone(built(same, outside)["visual"])
        # And under another match a row within the bounds is no pass: no such block, whatever the row holds.
        for match in ("exact", "tolerance"):
            self.assertIsNone(built(film, match=match, contract={"match": match, "commands": {}})["visual"], match)

    def test_a_render_within_the_bounds_differs_from_the_reference_and_is_counted_so(self):
        film, outside = compared("film", FILM, NEAR), compared("titles", TITLES, FAR)
        self.assertEqual(built(film)["candidate_difference"], {"commands": 1, "frames_differing": 2, "audio_units_differing": 0})
        self.assertEqual(built(film, outside)["candidate_difference"]["commands"], 2)
        # (Without one that differs there is no such record.)
        self.assertIsNone(built({"id": "film", "tier": "full", "status": "identical", "bytes_equal": True})["candidate_difference"])

    def test_a_command_whose_pictures_could_not_be_measured_is_not_compared_whatever_its_row_keeps_of_why(self):
        film, why = compared("film", FILM, NEAR), "MediaError: the decoder did not run"
        found = {"equal": False, "structure": [], "streams": [
            {"output": TITLES, "stream": 0, "type": "video", "units": [3, 3], "equal": 1, "differs": [[0, 1]], "first": 0, "timing": []}]}
        unknown = product._bounded({"id": "titles", "tier": "full", "status": "not_compared", "bytes_equal": False},
                                   {**found, "outputs": [TITLES]}, found, {TITLES: {"error": why}})
        self.assertEqual((unknown["status"], unknown["reason"], unknown["unmeasured"]), ("not_compared", "visual_unavailable", {TITLES: why}))
        # The sentence is the owner's, in the comparison's record: a result reads the row as it read one without.
        without = {key: value for key, value in unknown.items() if key != "unmeasured"}
        said = built(film, unknown)
        self.assertEqual(said, built(film, without))
        self.assertEqual({row["id"]: row["status"] for row in said["commands"]},
                         {"film-small": "identical", "film": "within_bounds", "titles": "not_compared"})
        self.assertEqual((said["visual"]["commands"], said["candidate_difference"]["commands"]), (1, 1))
        self.assertNotIn("decoder", json.dumps(said))
        # A comparison that could not measure says nothing of the candidate: an earlier verdict of the command stands.
        earlier = {"kind": "product", "tier": "full", "match": "visual", "commands": [compared("titles", TITLES, NEAR)]}
        later = {"kind": "product", "tier": "full", "match": "visual", "commands": [film, unknown]}
        result = product_result.build(BLOCK, observations=[earlier, later], contract=SEALED)
        self.assertEqual({row["id"]: row["status"] for row in result["commands"]},
                         {"film-small": "not_compared", "film": "within_bounds", "titles": "within_bounds"})


if __name__ == "__main__":
    unittest.main()
