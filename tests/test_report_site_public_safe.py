# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a report site says of itself under ``public_safe``, in its manifest and in its receipt: false where it holds
a picture of a frame of a film (the report a product job keeps), true for its copy for publication and for every
other site, as always. And what the publisher makes of it: a site that says false is refused, and so is one that
says true and lists a picture.

The sites are made by the fixtures of the tests of the product report's evidence, of a report of checks and of the
publication: only their helpers are taken, none of their tests.
"""
import hashlib
import json
import unittest
from unittest import mock

from nanolize import execution, product_evidence
from nanolize import report_publication as publication
from nanolize.report_publication import _snapshot
from nanolize.report_site import write_report_site
import test_product_report_evidence as evidence
import test_report_publication as hosting
import test_report_site as checks

NAME = "nanolize-report-site.json"
TEXT = sorted(evidence.TEXT)  # the four files of every report site, in the order a manifest lists them
MESSAGE = "a report that is published holds no picture of the film.*published_site_dir"


def before(site, report_id, files=TEXT):
    """(the bytes of the manifest, the receipt as JSON) of a site at ``site`` that holds ``files``, as every site had
    them before one could say false."""
    manifest = {"schema_version": 1, "operation": "report_site", "public_safe": True, "report_id": report_id,
                "files": [{"path": name, "sha256": hashlib.sha256((site / name).read_bytes()).hexdigest()} for name in files]}
    receipt = {"schema_version": 1, "operation": "report_site", "status": "generated", "directory": str(site),
               "site_dir": str(site), "index_path": str(site / "index.html"), "manifest_path": str(site / NAME),
               "report_id": report_id, "public_safe": True}
    return (json.dumps(manifest, indent=2) + "\n").encode(), json.dumps(receipt)


class ProductSiteTests(unittest.TestCase):
    setUpClass = classmethod(evidence.ProductReportEvidenceTests.setUpClass.__func__)
    git = classmethod(evidence.ProductReportEvidenceTests.git.__func__)
    setUp = evidence.ProductReportEvidenceTests.setUp
    block = staticmethod(evidence.ProductReportEvidenceTests.block)
    gathered = evidence.ProductReportEvidenceTests.gathered
    record = evidence.ProductReportEvidenceTests.record
    delivered = evidence.ProductReportEvidenceTests.delivered
    copies = evidence.ProductReportEvidenceTests.copies

    def test_a_site_that_holds_pictures_of_frames_says_false_in_its_manifest_and_in_its_receipt(self):
        site = self.job / "site"
        receipt = write_report_site(self.root, self.record(product_evidence=self.gathered(17)), site)
        manifest = json.loads((site / NAME).read_text())
        held = ["evidence/film/%s/frame-17-%s.png" % (evidence.FOLDER, side) for side in product_evidence.SIDES]
        self.assertEqual(sorted(row["path"] for row in manifest["files"]), sorted([*TEXT, *held]))
        self.assertIs(manifest["public_safe"], False)
        self.assertIs(receipt["public_safe"], False)
        # Nothing else of either is another thing than every site's.
        self.assertEqual(list(manifest), ["schema_version", "operation", "public_safe", "report_id", "files"])
        self.assertEqual(json.dumps({**receipt, "public_safe": True}), before(site, manifest["report_id"])[1])

    def test_the_copy_for_publication_says_true_in_the_bytes_every_site_had(self):
        record = self.record(product_evidence=self.gathered(17))
        site = self.job / "copy"
        receipt = write_report_site(self.root, product_evidence.published(record), site)
        self.assertEqual(sorted(path.name for path in site.iterdir()), sorted([*TEXT, NAME]))
        self.assertEqual(((site / NAME).read_bytes(), json.dumps(receipt)), before(site, receipt["report_id"]))
        self.assertIs(json.loads((site / NAME).read_text())["public_safe"], True)

    def test_a_product_report_without_a_picture_says_true_in_the_bytes_every_site_had(self):
        # No record of frames; a record of a hidden command's, of which a report shows nothing.
        for name, record in (("plain", self.record()), ("hidden", self.record(product_evidence=self.gathered(17, tier="hidden")))):
            site = self.job / name
            receipt = write_report_site(self.root, record, site)
            self.assertEqual(((site / NAME).read_bytes(), json.dumps(receipt)), before(site, receipt["report_id"]), name)
        # A report that names the frames and holds none of their pictures (the job's picture is no longer the one
        # the row recorded): what counts is what the site holds.
        handed = self.gathered(17)
        (self.directory / "film" / evidence.FOLDER / "frame-17-original.png").write_bytes(evidence.png(99))
        site = self.job / "named"
        receipt = write_report_site(self.root, self.record(product_evidence=handed), site)
        (output,) = json.loads((site / "data.json").read_text())["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual((output["frames"], output["left_out"]["changed"], output["figures"]["largest_block"]["frames"]), ([], 1, [17, 18, 3]))
        self.assertEqual(((site / NAME).read_bytes(), json.dumps(receipt)), before(site, receipt["report_id"]))

    def test_a_delivery_records_false_of_its_site_with_pictures_and_true_of_the_copy_and_finds_both_again(self):
        self.delivered("within_bounds")
        site, away, record = self.copies()
        saved = json.loads((self.job / "report-site-published.json").read_text())
        self.assertTrue((site / "evidence").is_dir())
        self.assertFalse((away / "evidence").exists())
        self.assertEqual([record["public_safe"], json.loads((site / NAME).read_text())["public_safe"]], [False, False])
        self.assertEqual([saved["public_safe"], json.loads((away / NAME).read_text())["public_safe"]], [True, True])
        self.assertEqual((saved["site_dir"], record["published_site_dir"]), (str(away),) * 2)
        # What the delivery answers of its report holds no such mark.
        self.assertEqual(self.made, {"status": "generated", "report_id": record["report_id"], "publication_status": "not_requested"})
        # A second delivery of the same record reads the site with pictures again, and makes none: its answer is the
        # first one's, and the job's record goes on naming both sites and never says true of the one with pictures.
        with mock.patch("nanolize.report_site.write_report_site", side_effect=AssertionError("a site was made again")):
            again = execution._deliver_report_site({"job_dir": str(self.job)}, self.handed, {"status": "not_configured"})
        self.assertEqual(again, self.made)
        self.assertFalse((self.job / "report-site-error.json").exists())
        self.assertEqual(self.copies()[:2], (site, away))
        self.assertIsNot(self.copies()[2].get("public_safe"), True)
        self.assertEqual(_snapshot(site)[0]["public_safe"], False)

    def test_the_publisher_refuses_the_site_that_says_false_and_publishes_the_copy(self):
        with evidence.reports_repository(self.base) as (asked, tree):
            self.delivered("within_bounds")
            site, away, _ = self.copies()
            copied = json.loads((away / "data.json").read_text())
            with self.assertRaisesRegex(ValueError, MESSAGE):
                publication.publish_report_site(site, "example/reports", allow_publication=True)
            # By what the site says alone: were its pictures in a folder the publisher does not know, it is refused.
            with mock.patch.object(publication, "PICTURES", "elsewhere/"):
                with self.assertRaisesRegex(ValueError, MESSAGE):
                    publication.publish_report_site(site, "example/reports", allow_publication=True)
            self.assertEqual((asked, tree()), ([], []))
            self.assertEqual(publication.publish_report_site(away, "example/reports", allow_publication=True)["status"], "pending")
            self.assertEqual(tree(), sorted([".nojekyll", *("reports/%s/%s" % (copied["report_id"], name) for name in (*TEXT, NAME))]))


class CheckSiteTests(unittest.TestCase):
    setUp = checks.ReportSiteTests.setUp
    verify = checks.ReportSiteTests.verify

    def test_a_report_of_checks_says_true_in_the_bytes_it_always_had(self):
        site = self.base.resolve() / "site"
        receipt = write_report_site(self.root, self.verify(), site, mapping=self.mapping)
        self.assertEqual(sorted(path.name for path in site.iterdir()), sorted([*TEXT, NAME]))
        self.assertEqual(((site / NAME).read_bytes(), json.dumps(receipt)), before(site, receipt["report_id"]))
        self.assertIs(_snapshot(site)[0]["public_safe"], True)


class PublisherTests(unittest.TestCase):
    setUp = hosting.ReportPublicationTests.setUp
    git = hosting.ReportPublicationTests.git
    write_site = hosting.ReportPublicationTests.write_site
    save_manifest = hosting.ReportPublicationTests.save_manifest
    api = hosting.ReportPublicationTests.api
    publish = hosting.ReportPublicationTests.publish
    tree = hosting.ReportPublicationTests.tree

    def says(self, value):
        self.manifest["public_safe"] = value
        self.save_manifest()

    def test_a_site_that_says_false_is_read_and_is_refused_before_the_network(self):
        # It lists no picture: it is refused by what it says.
        self.says(False)
        manifest, files = _snapshot(self.site)
        self.assertEqual((manifest["public_safe"], sorted(files)), (False, ["index.html", NAME, "report.json"]))
        with self.assertRaisesRegex(ValueError, MESSAGE):
            self.publish()
        self.assertEqual((self.api_calls, self.commands), ([], []))

    def test_a_site_that_says_true_and_lists_a_picture_is_refused_before_the_network(self):
        # A mark somebody set by hand opens nothing: the names of the files are asked as well.
        self.write_site(extra={"evidence/film/0123456789abcdef/frame-3-original.png": b"\x89PNG\r\n\x1a\n"})
        self.assertIs(_snapshot(self.site)[0]["public_safe"], True)
        with self.assertRaisesRegex(ValueError, MESSAGE):
            self.publish()
        self.assertEqual((self.api_calls, self.commands), ([], []))

    def test_a_site_that_says_true_and_lists_no_picture_is_published(self):
        self.assertIs(_snapshot(self.site)[0]["public_safe"], True)
        self.assertEqual(self.publish()["status"], "pending")
        self.assertEqual(self.tree(), [".nojekyll", "reports/rpt_example/index.html", "reports/rpt_example/" + NAME,
                                      "reports/rpt_example/report.json"])

    def test_a_manifest_that_says_neither_true_nor_false_is_no_manifest_of_a_report_site(self):
        for value in (None, 1, 0, "true", "false", [], {}):
            with self.subTest(value=value):
                self.says(value)
                for read in (lambda: _snapshot(self.site), self.publish):
                    with self.assertRaisesRegex(ValueError, "Expected a generated public-safe report site manifest"):
                        read()
        del self.manifest["public_safe"]
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "Expected a generated public-safe report site manifest"):
            _snapshot(self.site)
        self.assertEqual((self.api_calls, self.commands), ([], []))


if __name__ == "__main__":
    unittest.main()
