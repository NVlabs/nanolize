# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The report of a product job that is compared by its pictures, made by the job's own tools.

A job of the pictures project (product_pictures) is frozen in visual mode, its candidate is compared
(compare_product: the comparison itself measures the pictures and writes those of the worst frames,
product_visual.evidence) and delivered (deliver). Nothing here is made by hand: the verdicts are the rows',
the pictures the comparison's. What the delivery's report shows is held to them: the pictures in its site
are the ones the comparison the delivery was decided by wrote, whatever was compared after it.

The tests render, so they skip themselves where the project cannot be rendered or traced.
"""
import hashlib
import json
import unittest
from pathlib import Path

import product_pictures as pictures
import test_product_visual_job as visual_job
from nanolize import product_evidence
from nanolize.job_tools import invoke, product

FILM = pictures.FILM
FOLDER = hashlib.sha256(FILM.encode()).hexdigest()[:16]
NONE_LEFT_OUT = {"changed": 0, "unreadable": 0, "too_large": 0}


class RealVisualDeliveryTests(visual_job.Pictured):
    def compared(self, config, variant):
        """Make the candidate the variant ``variant`` of the pictures project and compare it: (what the
        comparison answered, the verdict its row keeps of the film)."""
        self.assertEqual(invoke(config, "test_product_candidate", {"files": pictures.files(variant)})["outcome"], "done")
        found = invoke(config, "compare_product", {"tier": "full"})
        return found, self.verdict(config, found)[0]

    def wrote(self, directory, verdict):
        """{frame: what a report holds of its three pictures} for the frames the comparison of ``verdict``
        wrote pictures of and a report shows, read where the verdict says they lie."""
        home = directory / "product" / product.EVIDENCE / "film" / FOLDER / (verdict.get(product_evidence.AT) or "")
        found = {}
        for entry in verdict["evidence"][:product_evidence.MAX_SHOWN]:
            raw = [(home / name).read_bytes() for name in entry["files"]]
            self.assertEqual([hashlib.sha256(data).hexdigest() for data in raw], entry["sha256"])
            found[entry["frame"]] = [product_evidence.picture(data) for data in raw]
        self.assertTrue(found and all(all(made) for made in found.values()), verdict["evidence"])
        return found

    def delivered(self, config, directory):
        """Deliver the candidate: (the delivery's answer, its report's site, what the report says of the film)."""
        answer = invoke(config, "deliver", {"reason": "For review", "require": "any"})
        public = json.loads((directory / "public.json").read_text())
        failed = directory / "report-site-error.json"
        self.assertEqual(public["result"]["report_site"]["status"], "generated", json.loads(failed.read_text()) if failed.exists() else answer)
        site = Path(json.loads((directory / "report-site.json").read_text())["site_dir"])
        (command,) = json.loads((site / "data.json").read_text())["product"]["evidence"]["commands"]
        (output,) = command["outputs"]
        self.assertEqual((command["id"], output["output"]), ("film", FILM))
        return answer, site, output

    def shows(self, site, output, wrote):
        """The report shows the frames of ``wrote`` and its site holds their pictures, byte for byte."""
        self.assertEqual(([frame["frame"] for frame in output["frames"]], output["left_out"]), (list(wrote), NONE_LEFT_OUT))
        for frame in output["frames"]:
            self.assertEqual([(site / frame[side]).read_bytes() for side in product_evidence.SIDES], wrote[frame["frame"]], frame["frame"])
        held = sorted(path.relative_to(site).as_posix() for path in (site / product_evidence.SITE).rglob("*") if path.is_file())
        self.assertEqual(held, sorted(frame[side] for frame in output["frames"] for side in product_evidence.SIDES))

    def test_the_report_of_a_delivery_shows_the_pictures_its_one_comparison_wrote(self):
        config, directory = self.sealed(self.block)
        found, verdict = self.compared(config, "changed")
        self.assertEqual((found["outcome"], verdict["within"]), ("within_bounds", True))
        wrote = self.wrote(directory, verdict)
        answer, site, output = self.delivered(config, directory)
        self.assertEqual((output["within"], output["measured"]), (True, pictures.FRAMES), answer)
        self.shows(site, output, wrote)

    def test_the_report_shows_the_pictures_of_the_comparison_the_delivery_was_decided_by_not_of_a_later_one(self):
        config, directory = self.sealed(self.block)
        # A change is compared within the bounds and kept. A second is compared outside them and put back: the
        # candidate holds the first again, and that is what is delivered.
        _, kept = self.compared(config, "changed")
        wrote = self.wrote(directory, kept)
        found, put_back = self.compared(config, "far")
        self.assertEqual((found["outcome"], put_back["within"]), ("different", False))
        self.assertTrue(put_back["evidence"])
        self.assertEqual(invoke(config, "test_product_candidate", {"files": pictures.files("changed")})["outcome"], "done")
        answer, site, output = self.delivered(config, directory)
        # The delivery is decided by the first comparison's row, and its report shows that comparison's pictures.
        self.assertEqual((output["within"], output["share"]), (True, kept["share"]), answer)
        self.shows(site, output, wrote)


if __name__ == "__main__":
    unittest.main()
