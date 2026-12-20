# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The report of a product job: the delivery's own record, bound to the delivered commit, and nothing private."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from nanolize import execution, product_contract, product_result
from nanolize.capabilities import plan_capabilities
from nanolize.capability_verification import capture_capability_baseline, verify_capability_scope
from nanolize.report_publication import _snapshot
from nanolize.report_site import (MAX_DIFFERENCE_NUMBERS, MAX_NOT_HELD_SENTENCE, PRODUCT_ACCEPTANCE, PRODUCT_FIGURES,
                                  PRODUCT_MATCHES, PRODUCT_METHODOLOGY, PRODUCT_PASSED, PRODUCT_RESULTS, PRODUCT_SIZE,
                                  PRODUCT_STATUSES, PRODUCT_TIERS, PRODUCT_VISUAL_NUMBERS, build_report_data, write_report_site)
from test_public_view import embedded_payload

ASSETS = Path(__file__).resolve().parents[1] / "src" / "nanolize" / "assets"
DIGEST = "ab" * 32  # what a reference's digest or a fingerprint looks like
PRIVATE = ("PRIVATE_ARGV", "PRIVATE_ENV_VALUE", "/srv/private", DIGEST)
# What a film is held to, as a delivery writes it of its sealed contract (product_contract.seal_acceptance): exact
# that was asked, a visual acceptance that is used, and one that was asked and is not used.
EXACT = {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None}
SEEN = {"asked": "visual", "mode": "visual", "bounds": 1, "at": "pictures", "why": None}
UNUSED = {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "no_pictures"}
# What a pass within the bounds used of them, as a delivery writes it: of each figure the reading that used the
# largest share of its bound, that bound and the share (0.4 is 40 percent), and which figure used the most.
USED = {"bounds": 1, "commands": 1, "share": 0.4, "worst": "mean_block",
        "figures": {"largest_block": {"reading": 3, "bound": 12, "share": 0.25},
                    "mean_block": {"reading": 0.8, "bound": 2, "share": 0.4},
                    "mean_pixel": {"reading": 0.5, "bound": 2, "share": 0.25},
                    "far_pixels": {"reading": 0, "bound": 1.5, "share": 0},
                    "flicker": {"reading": 1, "bound": 8, "share": 0.125}}}
# (The same as a report states it: each figure with what it is, in the result's words.)
STATED = {**USED, "figures": {name: {"what": what, **USED["figures"][name]} for name, what in product_result.VISUAL}}


class ProductReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="nanolize-product-report-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.base = Path(cls.temporary.name).resolve()
        # As a job has it: the delivered code is the job's worktree, and the job's records lie beside it.
        cls.job = cls.base / "job"
        cls.root = cls.job / "worktree"
        (cls.root / "scenes").mkdir(parents=True)
        (cls.root / "scenes/a.py").write_text("def frame(n):\n    return n * 2\n")
        (cls.root / "score.py").write_text("def notes():\n    return [440, 660]\n")
        (cls.root / "render.sh").write_text("#!/bin/sh\npython3 score.py\n")
        cls.git("init", "-q")
        cls.git("add", "-A")
        cls.git("commit", "-qm", "the delivered code")
        cls.head = cls.git("rev-parse", "HEAD")
        # The manifest of a product job: a generated capability tree (a required root and a capability for each
        # unit), no check, and the product block with the commands' own lines and environment, which the job's
        # plan carries and no report shows.
        cls.plan = plan_capabilities(cls.root, {
            "schema_version": 1, "name": "Film", "goal": "Render the film",
            "capabilities": [{"id": "product", "label": "The product", "required": True},
                             {"id": "unit-scene-a", "label": "Scene a", "parent": "product", "paths": ["scenes/a.py"]},
                             {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["score.py"]}],
            "checks": [],
            "product": {"kind": "video", "env": {"RENDER_TOKEN": "PRIVATE_ENV_VALUE"}, "commands": [
                {"id": "film", "tier": "full", "argv": ["./render.sh", "PRIVATE_ARGV"], "outputs": ["out/film.mp4"]},
                {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "PRIVATE_ARGV", "32"],
                 "outputs": ["out/film-32.mp4"]}]}}, 100, scope_preset="all")

    @classmethod
    def git(cls, *arguments):
        return subprocess.run(["git", "-C", str(cls.root), "-c", "user.name=nanolize", "-c", "user.email=nanolize@example.com",
                               *arguments], check=True, capture_output=True, text=True).stdout.strip()

    @staticmethod
    def product(**changes):
        """The ``product`` block of a delivery's result, as the delivery writes it."""
        return {"kind": "video", "match": "exact",
                # (What the film is held to, as the freeze sealed it: exact that was asked. No bound was used.)
                "acceptance": {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None}, "visual": None,
                "commands": [{"id": "film", "tier": "full", "status": "identical", "bytes_equal": True, "frames": 96,
                              "audio_units": 173, "seconds": 41.2, "picture": "384x192", "outputs": 1},
                             {"id": "film-small", "tier": "probe", "status": "identical", "bytes_equal": False, "frames": 24,
                              "audio_units": 44, "seconds": 3, "picture": "64x32", "outputs": 1}],
                "hidden_values": None,  # a job without a space
                "original_jitter": None, "candidate_difference": None, "tolerance": None,
                "units": [{"id": "unit-scene-a", "original_tokens": 1200, "tokens": 800, "state": "reduced", "reverted_files": 0},
                          {"id": "unit-driver", "original_tokens": 300, "tokens": 300, "state": "reverted", "reverted_files": 2}],
                # (By one ruler: the need set is the units' files in the original, the delivered size the same files
                # in the delivered code and the files it added.)
                "size": {"original_tokens": 20000, "need_tokens": 1500, "delivered_tokens": 1410, "new_files": 2, "new_tokens": 310},
                "not_held": ["Only the declared commands are held: nothing else the project does was compared.",
                             "The renders were compared on one kind of node; other kinds are not held."],
                "left_out": {"files": 12, "by_directory": {"tools": 5, "backend": 7}}, **changes}

    @staticmethod
    def hidden(number=1, status="identical", **changes):
        """The row of a command the job drew at its freeze, as a delivery writes it: nothing of what it rendered."""
        return {"id": "hidden-%d" % number, "tier": "hidden", "status": status, "bytes_equal": status == "identical", "seconds": 12.5,
                "frames": None, "audio_units": None, "picture": None, "outputs": None, **changes}

    # What a pass within tolerance was held to, as a delivery writes it: both sides' largest figure of each measure.
    HELD = {"factor": 1.5, "commands": 1, "original": {"mean": 0.31, "step": 2, "rms": 0.004, "peak": 0.02},
            "candidate": {"mean": 0.44, "step": 5, "rms": 0.003, "peak": 0.02}}

    def within(self, **changes):
        """A block of tolerance mode whose full command passed within tolerance."""
        block = self.product(**{"match": "tolerance", "tolerance": copy.deepcopy(self.HELD), **changes})
        block["commands"][0]["status"] = "within_tolerance"
        return block

    def bounded(self, **changes):
        """A block of visual mode whose full command passed within the bounds."""
        block = self.product(**{"match": "visual", "acceptance": dict(SEEN), "visual": copy.deepcopy(USED), **changes})
        block["commands"][0]["status"] = "within_bounds"
        return block

    def record(self, **changes):
        """What a product delivery hands over in the place of a verification."""
        return {"plan": self.plan, "status": "succeeded", "candidate_git_head": self.head, **changes}

    def report(self, product=None, **changes):
        return build_report_data(self.root, self.record(**changes), product=self.product() if product is None else product)

    def refused(self, words, product=None, **changes):
        with self.assertRaisesRegex(ValueError, words):
            self.report(product, **changes)

    def test_a_product_report_is_the_deliverys_record_bound_to_the_delivered_commit(self):
        # Before: a report could only be made from a capability verification, which a product job does not have.
        report = self.report()
        given = self.product()
        # (Of what the film was held to a report adds why the mode is not the one asked, in words: here it is.)
        self.assertEqual(report["product"], {**given, "acceptance": {**given["acceptance"], "said": None},
                                             "left_out": {"files": 12, "by_directory": {"backend": 7, "tools": 5}}})
        self.assertEqual(report["summary"], {"mode": "product", "status": "succeeded", "commands": 2, "units": 2})
        self.assertEqual((report["schema_version"], report["operation"], report["nodes"]), (1, "nanolize_report", []))
        self.assertEqual(report["methodology"], PRODUCT_METHODOLOGY)
        self.assertEqual(sorted(report), ["binding", "methodology", "nodes", "operation", "product", "report_id", "schema_version", "summary"])
        # Bound to the commit that is delivered and to the code at it; the plan is named by its digest.
        binding = report["binding"]
        self.assertEqual(sorted(binding), ["candidate_contract_sha256", "candidate_git_head", "candidate_source_sha256",
                                           "original_git_head", "plan_sha256"])
        self.assertEqual(binding["candidate_git_head"], self.head)
        self.assertRegex(report["report_id"], r"\Anrs_[0-9a-f]{64}\Z")
        # The report's id is of what it says: the same record gives the same report, another one another.
        self.assertEqual(self.report(), report)
        other = self.report(self.product(match="tolerance"))
        self.assertNotEqual(other["report_id"], report["report_id"])
        self.assertNotEqual(self.report(status="completed_with_gaps", product=self.product())["report_id"], report["report_id"])
        # Tolerance mode: what the original's own renders differ by and what the delivered code differs by, in numbers.
        jitter = {"renders": 3, "frames": 96, "frames_differing": 4, "largest_block_mean": 0.8, "largest_pixel_step": 3,
                  "audio_units_differing": 0}
        difference = {"commands": 1, "frames_differing": 4, "frames_outside": 0, "largest_block_mean": 0.6, "largest_pixel_step": 2}
        wide = self.within(original_jitter=jitter, candidate_difference=difference)
        shown = self.report(wide)["product"]
        self.assertEqual((shown["match"], shown["original_jitter"], shown["candidate_difference"]), ("tolerance", jitter, difference))
        self.assertEqual(shown["commands"][0]["status"], "within_tolerance")
        # And what the pass within tolerance was held to: both sides' figures of each measure, as the delivery says them.
        self.assertEqual(shown["tolerance"], self.HELD)
        # Each side is a flat record of numbers by the name of a field, whatever fields the job measured: a name
        # the report has never heard of passes with its number, a whole one or a fraction, by name.
        measured = {"psnr_floor": 41.5, "audio_energy": 0, "commands": 2}
        parts = self.report(self.product(match="tolerance", original_jitter={"zeta": 1, "alpha": 2.5},
                                         candidate_difference=measured))["product"]
        self.assertEqual((list(parts["original_jitter"].items()), parts["candidate_difference"]),
                         ([("alpha", 2.5), ("zeta", 1)], measured))
        # In exact mode a render that differs has its numbers too.
        self.assertEqual(self.report(self.product(candidate_difference=difference),
                                     status="delivered_with_failures")["product"]["candidate_difference"], difference)
        # A side keeps sixteen numbers at most, the first by name.
        many = {"field_%02d" % index: index for index in range(20)}
        kept = self.report(self.product(candidate_difference=many))["product"]["candidate_difference"]
        self.assertEqual(kept, {"field_%02d" % index: index for index in range(MAX_DIFFERENCE_NUMBERS)})
        # A job that was taken onto other nanolize code says so, as any job's report does.
        history = [{"version": "1.0", "digest": "a" * 12, "left": "2026-12-14T10:00:00+00:00"}]
        self.assertEqual(self.report(runtime_history=history)["summary"]["runtime_history"], history)
        # No other argument makes anything of such a report: it has no checks, no installation and no mapping.
        self.assertEqual(build_report_data(self.root, self.record(), product=self.product(), installation=None, mapping=None,
                                           source_reference={"author_calls": 3, "files": 7, "calls": []},
                                           structure_index={"state": "none", "reason": None}), report)

    def test_the_block_is_given_as_the_argument_or_in_the_record_and_never_both(self):
        # A delivery that goes through the job's own report step hands one record over (execution._deliver_report_site
        # has no argument for the block): the block may ride in it, and the report is the same.
        report = self.report()
        self.assertEqual(build_report_data(self.root, self.record(product=self.product())), report)
        with self.assertRaisesRegex(ValueError, "given once"):
            build_report_data(self.root, self.record(product=self.product()), product=self.product())
        # A record that is given is not changed by the report made from it.
        record = self.record(product=self.product(), runtime_history=[{"version": "1.0", "digest": "a" * 12, "left": "now"}])
        before = copy.deepcopy(record)
        build_report_data(self.root, record)
        self.assertEqual(record, before)

    def test_a_report_without_a_product_block_is_the_report_it_always_was(self):
        root = self.base / "ordinary"
        root.mkdir()
        (root / "old_core.py").write_text("# original explanation\n" * 10 + "def value():\n    return 7\n")
        (root / "api.py").write_text("from old_core import value\n")
        (root / "tests").mkdir()
        (root / "tests/check.py").write_text("import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).parents[1]))\n"
                                             "from api import value\nassert value() == 7\nprint(value())\n")
        plan = plan_capabilities(root, {
            "schema_version": 1, "name": "Example engine", "goal": "Retain the public result",
            "capabilities": [{"id": "app", "label": "Application", "required": True},
                             {"id": "core", "label": "Core", "parent": "app", "required": True, "paths": ["api.py", "old_core.py"]}],
            "checks": [{"name": "value", "argv": [sys.executable, "-B", "tests/check.py"], "capabilities": ["core"],
                        "compare": "output", "inputs": ["tests/check.py"]}]}, 50, scope_preset="all")
        baseline = capture_capability_baseline(root, plan, allow_execution=True)
        (root / "old_core.py").unlink()
        (root / "api.py").write_text("def value():\n    return 7\n")
        verification = verify_capability_scope(root, baseline["baseline_path"], allow_execution=True)
        mapping = {"schema_version": 1, "capabilities": {"core": ["api.py"]}}
        self.assertNotIn("product", verification)
        report = build_report_data(root, verification, mapping=mapping)
        self.assertEqual(build_report_data(root, verification, mapping=mapping, product=None), report)
        self.assertNotIn("product", report)
        self.assertNotIn("mode", report["summary"])
        self.assertEqual(sorted(report), ["binding", "installation", "methodology", "nodes", "operation", "report_id", "schema_version",
                                          "scope", "summary"])
        self.assertIn("verification_sha256", report["binding"])
        self.assertNotIn(PRODUCT_METHODOLOGY[0], report["methodology"])
        site = self.base / "ordinary-site"
        receipt = write_report_site(root, verification, site, mapping=mapping)
        self.assertEqual(receipt["report_id"], report["report_id"])
        self.assertEqual(json.loads((site / "data.json").read_text()), report)
        self.assertEqual(json.loads((site / "evidence.json").read_text())["status"], "checks_passed")
        with (site / "metrics.csv").open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual((rows[0][0], [row[0] for row in rows[1:]]), ("capability_id", ["app", "core"]))
        self.assertIsNotNone(embedded_payload((site / "index.html").read_bytes())["verification"])

    def test_a_number_the_delivery_does_not_hold_stays_null_and_is_never_zero(self):
        bare = self.product(
            commands=[{"id": "film", "tier": "full", "status": "not_compared", "bytes_equal": None, "frames": None,
                       "audio_units": None, "seconds": None, "picture": None, "outputs": None},
                      {"id": "trailer", "tier": "full", "status": "identical"}],
            units=[{"id": "unit-scene-a", "original_tokens": None, "tokens": None, "state": "unchanged", "reverted_files": None},
                   {"id": "unit-driver"}],
            size={"original_tokens": None, "need_tokens": None, "delivered_tokens": None, "new_files": None, "new_tokens": None},
            left_out={"files": None, "by_directory": {}})
        shown = self.report(bare, status="completed_with_gaps")["product"]
        nothing = {"bytes_equal": None, "frames": None, "audio_units": None, "seconds": None, "picture": None, "outputs": None}
        self.assertEqual(shown["commands"], [{"id": "film", "tier": "full", "status": "not_compared", **nothing},
                                             {"id": "trailer", "tier": "full", "status": "identical", **nothing}])
        self.assertEqual(shown["units"], [
            {"id": "unit-scene-a", "original_tokens": None, "tokens": None, "state": "unchanged", "reverted_files": None},
            {"id": "unit-driver", "original_tokens": None, "tokens": None, "state": None, "reverted_files": None}])
        self.assertEqual(shown["size"], dict.fromkeys(PRODUCT_SIZE))
        self.assertEqual(shown["left_out"], {"files": None, "by_directory": {}})
        # A block without the parts that may be missing: no size, no unit, nothing left out, no sentence.
        least = {"kind": "video", "match": "tolerance", "commands": [{"id": "film", "tier": "full", "status": "within_tolerance"}]}
        shown = self.report(least)["product"]
        self.assertEqual((shown["units"], shown["not_held"], shown["left_out"], shown["original_jitter"], shown["candidate_difference"]),
                         ([], [], None, None, None))
        self.assertIsNone(shown["tolerance"], "a pass within tolerance whose figures are not on record has none, never a made-up one")
        self.assertEqual(shown["size"], dict.fromkeys(PRODUCT_SIZE))
        # A side says the numbers it has: one that names a single number is that number, one that names none is empty.
        partly = self.report({**least, "original_jitter": {"renders": 3}, "candidate_difference": {}})["product"]
        self.assertEqual((partly["original_jitter"], partly["candidate_difference"]), ({"renders": 3}, {}))
        # The metrics file leaves such a cell empty.
        site = self.base / "bare-site"
        write_report_site(self.root, self.record(status="completed_with_gaps"), site, product=bare)
        with (site / "metrics.csv").open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[1], ["command", "film", "full", "not_compared", "", "", "", "", "", "", "", "", "", ""])
        self.assertEqual(rows[3], ["unit", "unit-scene-a", "", "", "", "", "", "", "", "", "", "", "unchanged", ""])
        self.assertNotIn("0", {cell for row in rows[1:] for cell in row})

    def test_nothing_but_the_named_fields_of_a_block_reaches_a_report(self):
        # A whitelist: what a delivery's records hold beside the block's fields (a command line, an environment,
        # the digest of a reference, a fingerprint, where a render was kept) is not copied, wherever it is put.
        clean = self.report()
        loud = self.product(argv=["./render.sh", "PRIVATE_ARGV"], env={"TOKEN": "PRIVATE_ENV_VALUE"}, reference=DIGEST,
                            fingerprint={"digest": DIGEST}, kept="/srv/private/reference/film/0")
        loud["commands"][0].update(argv=["PRIVATE_ARGV"], env={"KEY": "PRIVATE_ENV_VALUE"}, digest=DIGEST,
                                   reference="/srv/private/reference", difference={"first": 3, "sha256": DIGEST})
        loud["units"][0].update(files=["/srv/private/scenes/a.py"], digest=DIGEST)
        loud["size"]["measurement_sha256"] = DIGEST
        loud["left_out"]["paths"] = ["/srv/private/tools/x.py"]
        self.assertEqual(self.report(loud), clean)
        self.assertEqual(self.report(private="PRIVATE_ARGV", root="/srv/private", argv=["PRIVATE_ARGV"]), clean)
        # A value in the place of a number or of a word of the report's is no number and no word: it is left out.
        wrong = self.product()
        wrong["commands"][0].update(frames="/srv/private", audio_units=DIGEST, seconds=["PRIVATE_ARGV"], picture="/srv/private/out.mp4",
                                    outputs={"path": "/srv/private"}, bytes_equal="PRIVATE_ENV_VALUE")
        wrong["commands"][1].update(frames=-1, audio_units=1.5, seconds=float("inf"), picture="384x192;" + DIGEST, outputs=True,
                                    bytes_equal=1)
        wrong["units"][0].update(original_tokens="PRIVATE_ARGV", tokens=DIGEST, state="/srv/private", reverted_files=[DIGEST])
        wrong["units"][1].update(state=["reduced"], tokens=float("nan"))
        # (A unit that changed and did not become smaller is "changed"; a word the report does not know is no state.)
        from nanolize.report_site import PRODUCT_STATES
        self.assertEqual(PRODUCT_STATES, ("reduced", "changed", "unchanged", "reverted"))
        states = self.product()
        states["units"][0]["state"], states["units"][1]["state"] = "changed", "grown"
        self.assertEqual([unit["state"] for unit in self.report(states)["product"]["units"]], ["changed", None])
        wrong["size"] = {"original_tokens": "/srv/private", "need_tokens": DIGEST, "delivered_tokens": -5, "new_files": [DIGEST], "new_tokens": 1.5}
        wrong["original_jitter"] = {"renders": DIGEST, "frames": "/srv/private", "largest_block_mean": "PRIVATE_ARGV", "note": DIGEST}
        wrong["candidate_difference"] = ["/srv/private"]
        wrong["left_out"]["files"] = "/srv/private"
        shown = self.report(wrong)["product"]
        nothing = {"bytes_equal": None, "frames": None, "audio_units": None, "seconds": None, "picture": None, "outputs": None}
        self.assertEqual([{key: row[key] for key in nothing} for row in shown["commands"]], [nothing, nothing])
        self.assertEqual(shown["units"][0], {"id": "unit-scene-a", "original_tokens": None, "tokens": None, "state": None,
                                             "reverted_files": None})
        self.assertEqual((shown["units"][1]["state"], shown["units"][1]["tokens"]), (None, None))
        self.assertEqual(set(shown["size"].values()) | set(shown["original_jitter"].values()), {None})
        self.assertEqual((shown["candidate_difference"], shown["left_out"]["files"]), (None, None))
        # A measured difference is named by a field's name: a path, a digest, a sentence or anything else in the
        # place of one is no name, and its number is not shown.
        named = self.product(candidate_difference={"commands": 1, "/srv/private/x": 2, "ab" * 20: 3, "Frames": 4, "PRIVATE_ARGV": 5,
                                                   "x" * 41: 6, 7: 8, "": 9, "frames differing": 10, "a/b": 11, "out.mp4": 12})
        self.assertEqual(self.report(named, status="completed_with_gaps")["product"]["candidate_difference"], {"commands": 1})
        for report in (self.report(loud), self.report(wrong)):
            for secret in PRIVATE:
                self.assertNotIn(secret, json.dumps(report))
        self.assertNotIn(str(self.root), json.dumps(clean))

    def test_a_digest_or_a_path_is_no_id_of_a_command_or_a_unit(self):
        for name in (DIGEST, "c" * 40, "/srv/private/film", "film small", "Film", "../film", "", None, 7, ["film"], "f" * 41):
            with self.subTest(command=name):
                product = self.product()
                product["commands"][0]["id"] = name
                self.refused("command needs an id", product)
        for name in (DIGEST, "c" * 40, "/srv/private/unit", "unit scene", "scenes/a.py", "", None, 7, "u" * 101):
            with self.subTest(unit=name):
                product = self.product()
                product["units"][0]["id"] = name
                self.refused("unit needs an id", product)
        # An id is given once: a second row of the same command or unit is refused, never merged or dropped.
        product = self.product()
        product["commands"][1]["id"] = "film"
        self.refused("id of its own", product)
        product = self.product()
        product["units"][1]["id"] = "unit-scene-a"
        self.refused("id of its own", product)
        for rows in ("film", {"film": {}}, [["film"]], ["film"]):
            self.refused("command", self.product(commands=rows))
        for rows in ("unit-a", {"unit-a": {}}, ["unit-a"]):
            self.refused("unit", self.product(units=rows))

    def test_a_verdict_a_report_does_not_know_is_refused_and_none_is_guessed(self):
        for words, product in (("kind", self.product(kind="audio")), ("kind", self.product(match="loose")),
                               ("kind", self.product(match=None)), ("kind", "video"), ("kind", ["video"]),
                               ("declared commands", self.product(commands=[])), ("declared commands", self.product(commands=None))):
            with self.subTest(product=product):
                self.refused(words, product)
        for field, value in (("status", "passed"), ("status", "/srv/private"), ("status", None), ("tier", "smoke"), ("tier", None)):
            with self.subTest(field=field, value=value):
                product = self.product()
                product["commands"][0][field] = value
                self.refused("a tier and a result", product)
        # Every result a comparison can end in is one the report knows.
        for result in PRODUCT_RESULTS:
            product = self.product()
            product["commands"][0]["status"] = result
            self.assertEqual(self.report(product, status="delivered_with_failures")["product"]["commands"][0]["status"], result)
        # The delivery's status is one of a delivery's three.
        for status in PRODUCT_STATUSES:
            product = self.product()
            self.assertEqual(self.report(product, status=status)["summary"]["status"], status)
        for status in ("checks_passed", "failed", "blocked", "/srv/private", None, ["succeeded"]):
            with self.subTest(status=status):
                self.refused("status of its delivery", status=status)

    def test_every_declared_command_decides_a_delivery_whatever_its_tier(self):
        # Before: only commands of the tier full decided, so a report said "succeeded" beside a probe that differed.
        # A report is held to the rule by which the job accepts: no delivery has succeeded beside a declared command
        # that did not pass in its mode, of the tier full, of the tier probe, or hidden.
        self.assertEqual(PRODUCT_TIERS, ("probe", "full", "hidden"))
        for row, tier in ((0, "full"), (1, "probe"), (2, "hidden")):
            for result in ("different", "not_built", "failed", "not_compared", "within_tolerance"):
                with self.subTest(tier=tier, result=result):
                    product = self.product()
                    product["commands"].append(self.hidden())
                    self.assertEqual(product["commands"][row]["tier"], tier)
                    product["commands"][row]["status"] = result
                    self.refused("cannot have succeeded beside a declared command", product)
                    for status in ("completed_with_gaps", "delivered_with_failures"):
                        self.assertEqual(self.report(product, status=status)["product"]["commands"][row]["status"], result)
        # In tolerance mode a command of any tier passes within tolerance too.
        for row in range(3):
            product = self.product(match="tolerance")
            product["commands"].append(self.hidden())
            product["commands"][row]["status"] = "within_tolerance"
            self.assertEqual(self.report(product)["summary"], {"mode": "product", "status": "succeeded", "commands": 3, "units": 2})
        # A delivery of probes alone, or of one hidden command, is held like any other: there is no tier that must be there.
        self.assertEqual(self.report(self.product(commands=[self.product()["commands"][1]]))["summary"]["commands"], 1)
        self.assertEqual(self.report(self.product(commands=[self.hidden()]))["summary"]["commands"], 1)
        self.refused("cannot have succeeded", self.product(commands=[self.hidden(status="different")]))
        # The text beside the tables says the rule, and no longer that only the tier full decides.
        said = " ".join(PRODUCT_METHODOLOGY)
        self.assertIn("Every declared command decides the delivery", said)
        self.assertNotIn("Only commands of the tier full", said)
        self.assertNotIn("A probe command is the quick render made between steps; it is listed", said)

    def test_of_a_hidden_command_only_how_its_comparison_ended_is_said(self):
        # A hidden command renders a value the job drew at its freeze. Its picture size, its counts and its output
        # files can give that value away: none of them reaches a report, whatever a row holds.
        product = self.product()
        product["commands"] += [self.hidden(1), self.hidden(2, frames=4321, audio_units=8765, picture="640x360", outputs=2, bytes_equal=False,
                                            argv=["./render.sh", "PRIVATE_ARGV", "384"], value=384, difference={"sha256": DIGEST},
                                            reason="/srv/private")]
        report = self.report(product)
        # (Nor do the seconds of its render: they grow with what is rendered.)
        unsaid = {"frames": None, "audio_units": None, "picture": None, "outputs": None, "seconds": None}
        self.assertEqual(report["product"]["commands"][2:], [
            {"id": "hidden-1", "tier": "hidden", "status": "identical", "bytes_equal": True, **unsaid},
            {"id": "hidden-2", "tier": "hidden", "status": "identical", "bytes_equal": False, **unsaid}])
        self.assertEqual(report["summary"]["commands"], 4)
        # The same numbers in the row of a command the manifest declares are shown: they are the manifest's own.
        self.assertEqual({key: report["product"]["commands"][0][key] for key in unsaid},
                         {"frames": 96, "audio_units": 173, "picture": "384x192", "outputs": 1, "seconds": 41.2})
        # How many hidden values the job was held to is the delivery's count (0 where its space left none to draw), which
        # the first sentence says; a job without a space has none, and what is no count is none.
        self.assertIsNone(report["product"]["hidden_values"])
        self.assertEqual([self.report(self.product(hidden_values=value))["product"]["hidden_values"]
                          for value in (2, 0, None, "2", -1, 1.5, True, [2], {"n": 2}, "/srv/private")],
                         [2, 0, None, None, None, None, None, None, None, None])
        self.assertIn("The first sentence says how many hidden values the job was held to.", " ".join(PRODUCT_METHODOLOGY))
        self.assertNotIn("and the seconds are stated", " ".join(PRODUCT_METHODOLOGY))
        for secret in PRIVATE:
            self.assertNotIn(secret, json.dumps(report))
        # The metrics file and the evidence say the same and no more.
        site = self.base / "hidden-site"
        write_report_site(self.root, self.record(), site, product=product)
        with (site / "metrics.csv").open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[3:5], [["command", "hidden-1", "hidden", "identical", "True", "", "", "", "", "", "", "", "", ""],
                                     ["command", "hidden-2", "hidden", "identical", "False", "", "", "", "", "", "", "", "", ""]])
        self.assertEqual(json.loads((site / "evidence.json").read_text())["product"]["commands"], report["product"]["commands"])
        for name in ("index.html", "data.json", "evidence.json", "metrics.csv"):
            text = (site / name).read_text()
            for word in ("640x360", "PRIVATE_ARGV", DIGEST, "/srv/private"):
                self.assertNotIn(word, text, name)
            # (The counts as numbers of their own: a file's digests are of this run and may hold any digits.)
            self.assertNotRegex(text, r"(?<![0-9a-f])(?:4321|8765)(?![0-9a-f])", name)

    def test_what_a_pass_within_tolerance_was_held_to_is_read_by_name_and_type(self):
        self.assertEqual(PRODUCT_FIGURES, ("mean", "step", "rms", "peak"))
        self.assertEqual(self.report(self.within())["product"]["tolerance"], self.HELD)
        # A measure the comparison did not hold is absent, on the side that lacks it: never None and never zero.
        partly = self.within()
        partly["tolerance"] = {"factor": 2, "commands": 3, "original": {"mean": 0.31, "rms": 0}, "candidate": {"mean": 0.44, "step": 5}}
        self.assertEqual(self.report(partly)["product"]["tolerance"],
                         {"factor": 2, "commands": 3, "original": {"mean": 0.31, "rms": 0}, "candidate": {"mean": 0.44, "step": 5}})
        # Numbers taken by name: a digest, a path or a command line planted anywhere in the record does not reach the report.
        loud = self.within()
        loud["tolerance"].update(digest=DIGEST, reference="/srv/private/reference", argv=["./render.sh", "PRIVATE_ARGV"],
                                 env={"TOKEN": "PRIVATE_ENV_VALUE"}, outputs={"out/film.mp4": {"sha256": DIGEST}}, worst={"frame": 7})
        loud["tolerance"]["original"].update(largest_block_mean=0.8, sha256=DIGEST, path="/srv/private/reference/film/1", frame=7)
        loud["tolerance"]["candidate"].update(argv=["PRIVATE_ARGV"], media="/srv/private/out/film.mp4", times=1.42)
        loud["tolerance"][DIGEST] = {"mean": 1}
        loud["tolerance"]["/srv/private"] = 2
        self.assertEqual(self.report(loud), self.report(self.within()))
        # A value in the place of a number is no number: the figure is absent, the factor and the count are None.
        wrong = self.within()
        wrong["tolerance"] = {"factor": "/srv/private", "commands": DIGEST,
                              "original": {"mean": "PRIVATE_ARGV", "step": [2], "rms": float("nan"), "peak": -0.02},
                              "candidate": {"mean": {"path": "/srv/private"}, "step": True, "rms": float("inf"), "peak": DIGEST}}
        self.assertEqual(self.report(wrong)["product"]["tolerance"], {"factor": None, "commands": None, "original": {}, "candidate": {}})
        for factor in (0, -1.5, True, "1.5", None, float("inf")):
            odd = self.within()
            odd["tolerance"]["factor"] = factor
            self.assertIsNone(self.report(odd)["product"]["tolerance"]["factor"], factor)
        for side in ("/srv/private", [0.31, 0.44], None, 7):
            odd = self.within()
            odd["tolerance"]["original"] = side
            self.assertEqual(self.report(odd)["product"]["tolerance"]["original"], {})
        for record in ("/srv/private", [self.HELD], 1.5, True):
            self.assertIsNone(self.report(self.within(tolerance=record))["product"]["tolerance"], record)
        for report in (self.report(loud), self.report(wrong)):
            for secret in PRIVATE:
                self.assertNotIn(secret, json.dumps(report))
        # No tolerance was used where no command is within tolerance, and none is in exact mode: a report then holds
        # no figure of one, whatever the block says, so that an exact pass is never shown with a tolerance's numbers.
        equal = self.product(match="tolerance", tolerance=copy.deepcopy(self.HELD))
        self.assertIsNone(self.report(equal)["product"]["tolerance"])
        exact = self.product(tolerance=copy.deepcopy(self.HELD))
        self.assertIsNone(self.report(exact)["product"]["tolerance"])
        differing = self.product(tolerance=copy.deepcopy(self.HELD))
        differing["commands"][0]["status"] = "within_tolerance"  # under exact that is no pass, and no tolerance's figure is said
        self.assertIsNone(self.report(differing, status="delivered_with_failures")["product"]["tolerance"])
        # The site's files carry the record as the report does.
        site = self.base / "tolerance-site"
        write_report_site(self.root, self.record(), site, product=loud)
        self.assertEqual(json.loads((site / "data.json").read_text())["product"]["tolerance"], self.HELD)
        self.assertEqual(json.loads((site / "evidence.json").read_text())["product"]["tolerance"], self.HELD)
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"]["product"]["tolerance"], self.HELD)
        for name in ("index.html", "data.json", "evidence.json", "metrics.csv"):
            for secret in PRIVATE:
                self.assertNotIn(secret, (site / name).read_text(), name)

    def test_a_report_knows_every_way_a_film_is_held_that_a_delivery_can_say(self):
        # Before: a report knew the matches exact and tolerance, and refused the delivery of a job that held its film
        # visually. Its lists are the result's own, so a mode or a verdict a delivery can say is one a report shows.
        self.assertEqual(PRODUCT_MATCHES, ("exact", "tolerance", "visual"))
        self.assertEqual((PRODUCT_MATCHES, PRODUCT_RESULTS, PRODUCT_PASSED),
                         (product_result.MATCHES, product_result.STATUSES, product_result.HELD))
        self.assertEqual(PRODUCT_PASSED["visual"], ("identical", "within_bounds"))
        shown = self.report(self.bounded())
        self.assertEqual((shown["product"]["match"], shown["product"]["commands"][0]["status"], shown["summary"]),
                         ("visual", "within_bounds", {"mode": "product", "status": "succeeded", "commands": 2, "units": 2}))
        # A report is held to the rule by which the job accepts, in each mode and for each tier: within the bounds
        # passes in visual mode alone, and within tolerance does not pass there. A delivery that says it succeeded
        # beside a command that did not pass in ITS mode is refused.
        for match in PRODUCT_MATCHES:
            for result in PRODUCT_RESULTS:
                for row, tier in ((0, "full"), (1, "probe"), (2, "hidden")):
                    with self.subTest(match=match, result=result, tier=tier):
                        product = self.product(match=match)
                        product["commands"].append(self.hidden())
                        product["commands"][row]["status"] = result
                        if result in product_result.HELD[match]:
                            self.assertEqual(self.report(product)["summary"]["status"], "succeeded")
                        else:
                            self.refused("cannot have succeeded beside a declared command", product)
                            self.assertEqual(self.report(product, status="completed_with_gaps")["product"]["commands"][row]["status"], result)
        self.refused("cannot have succeeded", self.bounded(match="tolerance", acceptance=dict(EXACT)))
        within = self.bounded()
        within["commands"][1]["status"] = "within_tolerance"
        self.refused("cannot have succeeded", within)

    def test_what_the_film_was_held_to_is_read_by_name_and_type_and_why_is_said_in_the_contracts_words(self):
        # Before: a report had no word of what the owner asked the film to be held to. The record is the sealed
        # contract's, read by the names of its five keys and checked as the freeze seals it; ``said`` is why the mode
        # is not the one that was asked, in the words the contract's own module makes of the record.
        self.assertEqual(PRODUCT_ACCEPTANCE, product_contract._ACCEPTANCE)
        self.assertEqual(self.report()["product"]["acceptance"], {**EXACT, "said": None})
        self.assertEqual(self.report(self.bounded())["product"]["acceptance"], {**SEEN, "said": None})
        self.assertIn("no_pictures", product_contract.WHYS)
        for why, words in product_contract.WHYS.items():
            for match in ("exact", "tolerance"):
                with self.subTest(why=why, match=match):
                    record = {**UNUSED, "why": why}
                    shown = self.report(self.product(match=match, acceptance=dict(record)))["product"]["acceptance"]
                    self.assertEqual(shown, {**record, "said": "visual acceptance was asked and is not used: " + words})
                    self.assertEqual(shown["said"], product_contract.acceptance_words(record))
        # By name: a digest, a path, a command line or a sentence of its own planted in the record does not reach the report.
        loud = self.bounded()
        loud["acceptance"].update(digest=DIGEST, reference="/srv/private/reference", argv=["PRIVATE_ARGV"], said="/srv/private")
        self.assertEqual(self.report(loud), self.report(self.bounded()))
        # A record that lacks a key, says two things, holds a value of another type or does not go with the block's
        # match is no record: None, and never a mode or a reason that no sealed record gave.
        for match, record in (
                ("exact", SEEN), ("tolerance", SEEN), ("visual", EXACT), ("visual", UNUSED),
                ("exact", {**EXACT, "why": "no_pictures"}), ("exact", {**UNUSED, "why": None}),
                ("exact", {**UNUSED, "why": "/srv/private"}), ("exact", {**UNUSED, "why": ["no_pictures"]}),
                ("exact", {**UNUSED, "why": {"code": "no_pictures"}}), ("exact", {**UNUSED, "bounds": 1}),
                ("exact", {**UNUSED, "at": "pictures"}), ("exact", {**EXACT, "asked": "loose"}),
                ("exact", {**EXACT, "mode": ["exact"]}), ("exact", {"asked": "exact", "mode": "exact"}),
                ("exact", {key: UNUSED[key] for key in ("asked", "mode", "why")}),
                ("visual", {**SEEN, "bounds": 0}), ("visual", {**SEEN, "bounds": True}), ("visual", {**SEEN, "bounds": "1"}),
                ("visual", {**SEEN, "bounds": 1.5}), ("visual", {**SEEN, "at": "/srv/private"}),
                ("visual", {**SEEN, "at": None}), ("visual", {**SEEN, "why": "no_pictures"}),
                ("visual", {**SEEN, "asked": "exact"}), ("exact", "exact"), ("exact", ["visual", "exact"]), ("exact", 1),
                ("exact", True), ("exact", None)):
            with self.subTest(match=match, record=record):
                shown = self.report(self.product(match=match, acceptance=record))
                self.assertIsNone(shown["product"]["acceptance"])
                for secret in PRIVATE:
                    self.assertNotIn(secret, json.dumps(shown))
        # A block written before a delivery said it has no such key: the report names no mode but the match.
        older = self.product()
        del older["acceptance"], older["visual"]
        self.assertEqual([self.report(older)["product"][key] for key in ("match", "acceptance", "visual")], ["exact", None, None])
        # The words are made where the record is read: the page that draws the report holds none of them.
        page = (ASSETS / "report.js").read_text(encoding="utf-8")
        for words in (*product_contract.WHYS.values(), "visual acceptance was asked"):
            self.assertNotIn(words, page)
        # The site's files carry the record as the report does.
        site = self.base / "acceptance-site"
        unused = self.product(acceptance={**UNUSED, "digest": DIGEST, "kept": "/srv/private"})
        stated = {**UNUSED, "said": "visual acceptance was asked and is not used: the frames do not reach the encoder as picture files"}
        write_report_site(self.root, self.record(), site, product=unused)
        self.assertEqual(json.loads((site / "data.json").read_text())["product"]["acceptance"], stated)
        self.assertEqual(json.loads((site / "evidence.json").read_text())["product"]["acceptance"], stated)
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"]["product"]["acceptance"], stated)
        for name in ("index.html", "data.json", "evidence.json", "metrics.csv"):
            for secret in PRIVATE:
                self.assertNotIn(secret, (site / name).read_text(), name)

    def test_what_a_pass_within_the_bounds_used_of_them_is_read_by_name_and_type(self):
        self.assertEqual(PRODUCT_VISUAL_NUMBERS, ("reading", "bound", "share"))
        self.assertEqual([name for name, _ in product_result.VISUAL], ["largest_block", "mean_block", "mean_pixel", "far_pixels", "flicker"])
        shown = self.report(self.bounded())["product"]["visual"]
        self.assertEqual(shown, STATED)
        # The figures stand in the order the result names them, each with what it is in the result's words: the page
        # that draws the report holds no words of its own for a figure.
        self.assertEqual([(name, entry["what"]) for name, entry in shown["figures"].items()], list(product_result.VISUAL))
        mixed = self.bounded()
        mixed["visual"]["figures"] = dict(reversed(list(USED["figures"].items())))
        self.assertEqual(list(self.report(mixed)["product"]["visual"]["figures"]), list(STATED["figures"]))
        page = (ASSETS / "report.js").read_text(encoding="utf-8")
        for _, what in product_result.VISUAL:
            self.assertNotIn(what, page)
        # A figure of another name, and one that is not three numbers, is absent: never None and never zero. The figure
        # that used the most is named only where the record keeps it.
        partly = self.bounded()
        partly["visual"] = {"bounds": 2, "commands": 3, "share": 0.4, "worst": "mean_block", "figures": {
            "largest_block": {"reading": 3, "bound": 12, "share": 0.25}, "mean_block": {"reading": 0.8, "bound": 2},
            "mean_pixel": {"reading": "0.5", "bound": 2, "share": 0.25}, "far_pixels": [0, 1.5, 0], "sharpness": {"reading": 1, "bound": 2, "share": 0.5},
            "Flicker": {"reading": 1, "bound": 8, "share": 0.125}}}
        self.assertEqual(self.report(partly)["product"]["visual"], {"bounds": 2, "commands": 3, "share": 0.4, "worst": None, "figures": {
            "largest_block": {"what": product_result.VISUAL[0][1], "reading": 3, "bound": 12, "share": 0.25}}})
        # Numbers taken by name: a digest, a path or a command line planted anywhere in the record does not reach the report.
        loud = self.bounded()
        loud["visual"].update(digest=DIGEST, reference="/srv/private/reference", argv=["./render.sh", "PRIVATE_ARGV"],
                              env={"TOKEN": "PRIVATE_ENV_VALUE"}, outputs={"out/film.mp4": {"sha256": DIGEST}}, frame=7)
        loud["visual"]["figures"]["largest_block"].update(sha256=DIGEST, path="/srv/private/frames/0007.png", frame=7, what="PRIVATE_ARGV")
        loud["visual"]["figures"][DIGEST] = {"reading": 1, "bound": 2, "share": 0.5}
        loud["visual"]["figures"]["/srv/private"] = {"reading": 1, "bound": 2, "share": 0.5}
        self.assertEqual(self.report(loud), self.report(self.bounded()))
        # A value in the place of a number is no number: the figure is absent, the version, the count and the share are None.
        wrong = self.bounded()
        wrong["visual"] = {"bounds": "/srv/private", "commands": DIGEST, "share": "PRIVATE_ARGV", "worst": "/srv/private", "figures": {
            "largest_block": {"reading": "PRIVATE_ARGV", "bound": [12], "share": float("nan")},
            "mean_block": {"reading": -0.8, "bound": 2, "share": 0.4}, "mean_pixel": {"reading": 0.5, "bound": True, "share": 0.25},
            "far_pixels": {"reading": 0, "bound": 1.5, "share": float("inf")}, "flicker": {"reading": {"path": "/srv/private"}, "bound": 8, "share": DIGEST}}}
        self.assertEqual(self.report(wrong)["product"]["visual"], {"bounds": None, "commands": None, "share": None, "worst": None, "figures": {}})
        for version in (0, -1, True, "1", None, 1.5, float("inf"), [1]):
            odd = self.bounded()
            odd["visual"]["bounds"] = version
            self.assertIsNone(self.report(odd)["product"]["visual"]["bounds"], version)
        for worst in ("sharpness", "/srv/private", DIGEST, ["mean_block"], 7, None):
            odd = self.bounded()
            odd["visual"]["worst"] = worst
            self.assertIsNone(self.report(odd)["product"]["visual"]["worst"], worst)
        for figures in ("/srv/private", [USED["figures"]], None, 7):
            odd = self.bounded()
            odd["visual"]["figures"] = figures
            self.assertEqual(self.report(odd)["product"]["visual"]["figures"], {})
        for record in ("/srv/private", [USED], 0.4, True, None):
            self.assertIsNone(self.report(self.bounded(visual=record))["product"]["visual"], record)
        for report in (self.report(loud), self.report(wrong)):
            for secret in PRIVATE:
                self.assertNotIn(secret, json.dumps(report))
        # No bound was used where no command is within the bounds, and none is in another mode: a report then holds no
        # figure of one, whatever the block says, so that an identical film is never shown with a bound's readings.
        equal = self.product(match="visual", acceptance=dict(SEEN), visual=copy.deepcopy(USED))
        self.assertIsNone(self.report(equal)["product"]["visual"])
        for match in ("exact", "tolerance"):
            other = self.product(match=match, visual=copy.deepcopy(USED))
            self.assertIsNone(self.report(other)["product"]["visual"], match)
            other["commands"][0]["status"] = "within_bounds"  # under another match that is no pass, and no bound's figure is said
            self.assertIsNone(self.report(other, status="delivered_with_failures")["product"]["visual"], match)
        # Nor does a tolerance's record reach a report of visual mode.
        self.assertIsNone(self.report(self.bounded(tolerance=copy.deepcopy(self.HELD)))["product"]["tolerance"])
        # The site's files carry the record as the report does.
        site = self.base / "visual-site"
        write_report_site(self.root, self.record(), site, product=loud)
        self.assertEqual(json.loads((site / "data.json").read_text())["product"]["visual"], STATED)
        self.assertEqual(json.loads((site / "evidence.json").read_text())["product"]["visual"], STATED)
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"]["product"]["visual"], STATED)
        for name in ("index.html", "data.json", "evidence.json", "metrics.csv"):
            for secret in PRIVATE:
                self.assertNotIn(secret, (site / name).read_text(), name)

    def test_the_text_beside_the_tables_says_visual_mode_right_after_tolerance_mode(self):
        starts = [text.split(" ", 1)[0] for text in PRODUCT_METHODOLOGY]
        self.assertEqual(starts.index("Visual"), starts.index("Tolerance") + 1)
        said = PRODUCT_METHODOLOGY[starts.index("Visual")]
        for words in ("Visual mode is what a manifest asks for unless it says \"accept\": \"exact\"",
                      "every picture the encoder reads lies within fixed bounds of the original's picture",
                      "the film is what the original's own encoder command makes of those pictures",
                      "The version of the bounds is stated.",
                      "the reading that used the largest share of its bound, that bound and the share",
                      "Where visual acceptance was asked and is not used, the report says why"):
            self.assertIn(words, said)
        # A report of any mode carries it: the text is one list.
        self.assertIn(said, self.report()["methodology"])
        self.assertIn(said, self.report(self.bounded())["methodology"])

    def test_a_product_report_states_no_size_target_and_no_budget_status(self):
        # A product job has no size target, and its size is counted by one ruler on both sides: the need set, the
        # delivered code, the files the delivery added, the whole original. Before, a delivery's result stated a
        # target as advisory, met or unmet, and a split into source and configuration; a record that still does (in
        # the block, in its size, or beside the block) brings none of it into a report.
        self.assertEqual(PRODUCT_SIZE, ("original_tokens", "need_tokens", "delivered_tokens", "new_files", "new_tokens"))
        clean = self.report()
        loud = self.product(budget_status="unmet", size_target_policy="advisory", target_tokens=10000, target_met=False)
        loud["size"].update(target_tokens=10000, target_met=False, target_percent=50, budget_status="unmet", retained_percent=44.4,
                            source_tokens=5900, configuration_tokens=123, baseline_tokens=7777, total_tokens=8888, tokenizer="o200k_base")
        stated = self.report(loud, budget_status="unmet", size_target_policy="advisory",
                             size={"total_tokens": 8888, "source_tokens": 5900, "configuration_tokens": 123, "target_tokens": 10000,
                                   "target_met": False})
        self.assertEqual(stated, clean)
        self.assertEqual(stated["product"]["size"], {"original_tokens": 20000, "need_tokens": 1500, "delivered_tokens": 1410,
                                                    "new_files": 2, "new_tokens": 310})
        self.assertEqual(sorted(stated["summary"]), ["commands", "mode", "status", "units"])
        said = json.dumps(stated)
        for word in ("target", "budget", "unmet", "advisory", "size_acceptance", "source_tokens", "configuration_tokens", "baseline_tokens",
                     "total_tokens", "retained_percent"):
            self.assertNotIn(word, said, word)
        # (Of the block and the summary: the binding's digests are of this run, and the sentences name the tokenizer.)
        for number in ("5900", "7777", "8888", "44.4", "10000", "o200k_base", "tokenizer"):
            self.assertNotIn(number, json.dumps([stated["product"], stated["summary"]]), number)
        self.assertNotRegex(said, r'"met"|\bmet\b')
        # Nor do the sentences beside the tables name a target.
        self.assertNotRegex(" ".join(PRODUCT_METHODOLOGY).lower(), r"target|budget|\bmet\b|unmet|advisory")
        # They say by which ruler the size is counted, and of what the percent is.
        self.assertIn("by one ruler on both sides: the files of the units, every text file counted, and the files the delivery added",
                      " ".join(PRODUCT_METHODOLOGY))
        self.assertIn("the percent is the delivered size as a share of the need set", " ".join(PRODUCT_METHODOLOGY))
        site = self.base / "target-site"
        write_report_site(self.root, self.record(budget_status="unmet", size_target_policy="advisory"), site, product=loud)
        for name in ("data.json", "evidence.json", "metrics.csv"):
            self.assertNotRegex((site / name).read_text(), r"target|budget|unmet|advisory|source_tokens|configuration_tokens|baseline_tokens", name)
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"], json.loads((site / "data.json").read_text()))

    def test_what_is_not_held_is_said_in_sentences_without_a_path_outside_the_tree_or_a_digest(self):
        said = ["Only the declared commands are held, and/or nothing else.", "The files under tools/ and backend/ were never read.",
                "Renders at 24 frames/s on x86 / arm were not compared; ~3 seconds of sound are.", "See docs/render.md (below the tree).",
                "A ratio of 1:2 is not held."]
        self.assertEqual(self.report(self.product(not_held=said))["product"]["not_held"], said)
        for sentence in ("The reference is kept in /srv/private/reference.", "/srv/private", "Kept in ~/renders/film.",
                         "Kept in ~owner/renders.", "See C:\\renders\\film.", "The log is at /tmp/job/render.log.",
                         "(/usr/bin/ffmpeg) rendered it.", "path=/srv/private", "Read ../outside/secret.txt.",
                         "The reference's digest is " + DIGEST + ".", "sha " + "c" * 40, "Two\nlines.", "Tab\there.",
                         "x" * (MAX_NOT_HELD_SENTENCE + 1), "", "   ", None, 7, ["Only the declared commands are held."],
                         {"text": "Only the declared commands are held."}):
            with self.subTest(sentence=sentence):
                self.refused("said in sentences", self.product(not_held=["Only the declared commands are held.", sentence]))
        self.assertEqual(self.report(self.product(not_held=["x" * MAX_NOT_HELD_SENTENCE]))["product"]["not_held"],
                         ["x" * MAX_NOT_HELD_SENTENCE])
        for sentences in ("Only the declared commands are held.", {"0": "Only the declared commands are held."}, 7):
            self.refused("said in sentences", self.product(not_held=sentences))
        # What a delivery itself writes of what it does not hold (product_result.not_held), in each mode, of a job with a
        # space and of one without, with files left out and with none: each is a sentence a report shows as it is.
        for match, accepted in (("exact", EXACT), ("exact", UNUSED), ("tolerance", EXACT), ("visual", SEEN),
                                ("visual", None)):
            for pictures in (None, ["384x192", "64x32"], []):
                for files in (0, 12):
                    with self.subTest(match=match, accepted=accepted, pictures=pictures, files=files):
                        written = product_result.not_held(match, {"files": files}, accepted, pictures)
                        self.assertEqual(self.report(self.product(match=match, acceptance=accepted, not_held=written))
                                         ["product"]["not_held"], written)
        visual = product_result.not_held("visual", {"files": 0}, SEEN)
        self.assertTrue(any("within the bounds of version 1 of the original's pictures" in sentence for sentence in visual), visual)
        self.assertTrue(any("within fixed bounds of the original's pictures" in sentence
                            for sentence in product_result.not_held("visual", {"files": 0}, None)))

    def test_the_files_left_out_are_counted_by_directories_below_the_tree(self):
        counted = {"files": 9, "by_directory": {"tools/old": 4, ".": 2, "backend": 3}}
        self.assertEqual(self.report(self.product(left_out=counted))["product"]["left_out"],
                         {"files": 9, "by_directory": {".": 2, "backend": 3, "tools/old": 4}})
        for name in ("/srv/private/tools", "../tools", "tools/../../etc", "~/tools", "C:\\tools", "tools//old", "", DIGEST, "c" * 40):
            with self.subTest(directory=name):
                self.refused("directories below the tree", self.product(left_out={"files": 1, "by_directory": {name: 1}}))
        for count in ("3", -1, 1.5, None, True, ["tools/x.py"], {"files": 3}):
            with self.subTest(count=count):
                self.refused("directories below the tree", self.product(left_out={"files": 1, "by_directory": {"tools": count}}))
        for record in ("tools", ["tools"], 12, {"files": 12, "by_directory": ["tools"]}, {"files": 12, "by_directory": "tools"}):
            with self.subTest(record=record):
                self.refused("directories below the tree", self.product(left_out=record))

    def test_a_product_report_is_of_the_delivered_commit_and_of_its_jobs_plan(self):
        self.refused("different candidate Git revision", candidate_git_head="0" * 40)
        self.refused("different candidate Git revision", candidate_git_head=None)
        record = self.record()
        del record["candidate_git_head"]
        with self.assertRaisesRegex(ValueError, "different candidate Git revision"):
            build_report_data(self.root, record, product=self.product())
        for plan in (None, {}, {"operation": "capability_verification"}, "plan.json-is-not-read-here", [self.plan]):
            with self.subTest(plan=plan):
                self.refused("capability plan of its job", plan=plan)
        # What the delivery's evidence was bound to, where the delivery says it: it must be this code.
        bound = self.report()["binding"]
        for key in ("candidate_source_sha256", "candidate_contract_sha256"):
            self.assertEqual(self.report(**{key: bound[key]})["binding"], bound)
            self.refused("different candidate code: " + key, **{key: "0" * 64})
            self.refused("different candidate code: " + key, **{key: None})
        self.refused("different candidate code: repository_id", repository_id="another repository")
        # Code that changed after the delivery is not the code that was delivered.
        with tempfile.TemporaryDirectory(prefix="nanolize-product-report-", dir=self.base) as scratch:
            copied = Path(scratch) / "worktree"
            subprocess.run(["git", "clone", "-q", str(self.root), str(copied)], check=True, capture_output=True)
            self.assertEqual(build_report_data(copied, self.record(candidate_source_sha256=bound["candidate_source_sha256"]),
                                               product=self.product())["binding"]["candidate_source_sha256"],
                             bound["candidate_source_sha256"])
            (copied / "score.py").write_text("def notes():\n    return [440]\n")
            with self.assertRaisesRegex(ValueError, "different candidate code: candidate_source_sha256"):
                build_report_data(copied, self.record(candidate_source_sha256=bound["candidate_source_sha256"]), product=self.product())

    def test_the_site_of_a_product_job_has_the_files_and_the_manifest_of_any_report_site(self):
        # The plan of a product job carries the manifest's product block (command lines, an environment) and its
        # own root: neither is a part of what a page is given.
        plan = self.plan
        declared = json.dumps(plan["manifest"]["product"])
        self.assertIn("PRIVATE_ARGV", declared)
        self.assertIn("PRIVATE_ENV_VALUE", declared)
        self.assertIn(str(self.root), json.dumps(plan))
        product = self.product(match="tolerance", argv=["PRIVATE_ARGV"], reference=DIGEST, kept="/srv/private/reference",
                               original_jitter={"renders": 3, "frames": 96, "frames_differing": 4, "largest_block_mean": 0.8,
                                                "largest_pixel_step": 3, "audio_units_differing": 0})
        site = self.base / "site"
        receipt = write_report_site(self.root, self.record(plan=plan), site, product=product)
        self.assertEqual((receipt["status"], receipt["operation"], receipt["public_safe"]), ("generated", "report_site", True))
        manifest = json.loads((site / "nanolize-report-site.json").read_text())
        self.assertEqual({row["path"] for row in manifest["files"]}, {"index.html", "data.json", "evidence.json", "metrics.csv"})
        self.assertEqual((manifest["operation"], manifest["public_safe"], manifest["report_id"]), ("report_site", True, receipt["report_id"]))
        for row in manifest["files"]:
            contents = (site / row["path"]).read_bytes()
            self.assertEqual(row["sha256"], hashlib.sha256(contents).hexdigest())
            for secret in (*PRIVATE, str(self.root), str(self.base)):
                self.assertNotIn(secret.encode(), contents, row["path"])
        # It can be published as any report site is: the snapshot a publication reads accepts it.
        snapshot, files = _snapshot(site)
        self.assertEqual(snapshot["report_id"], receipt["report_id"])
        self.assertEqual(sorted(files), ["data.json", "evidence.json", "index.html", "metrics.csv", "nanolize-report-site.json"])
        data = json.loads((site / "data.json").read_text())
        self.assertEqual(data, build_report_data(self.root, self.record(plan=plan), product=product))
        self.assertEqual(json.loads((site / "evidence.json").read_text()),
                         {"schema_version": 1, "operation": "product_evidence", "report_id": data["report_id"],
                          "status": "succeeded", "product": data["product"]})
        # The page is given the report and the public plan, and no verification: there is none.
        payload = embedded_payload((site / "index.html").read_bytes())
        self.assertEqual(payload["report"], data)
        self.assertIsNone(payload["verification"])
        self.assertEqual(sorted(payload["plan"]["manifest"]), ["capabilities", "checks", "goal", "name", "schema_version"])
        with (site / "metrics.csv").open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows, [
            ["kind", "id", "tier", "result", "bytes_equal", "frames", "audio_units", "seconds", "picture", "outputs",
             "original_tokens", "tokens", "state", "reverted_files"],
            ["command", "film", "full", "identical", "True", "96", "173", "41.2", "384x192", "1", "", "", "", ""],
            ["command", "film-small", "probe", "identical", "False", "24", "44", "3", "64x32", "1", "", "", "", ""],
            ["unit", "unit-scene-a", "", "", "", "", "", "", "", "", "1200", "800", "reduced", "0"],
            ["unit", "unit-driver", "", "", "", "", "", "", "", "", "300", "300", "reverted", "2"]])
        # As for any report: an existing directory is not written over, and nothing is written into the tree.
        with self.assertRaises(FileExistsError):
            write_report_site(self.root, self.record(plan=plan), site, product=product)
        with self.assertRaisesRegex(ValueError, "outside"):
            write_report_site(self.root, self.record(plan=plan), self.root / "public", product=product)
        # A block that is refused leaves no directory behind.
        with self.assertRaisesRegex(ValueError, "said in sentences"):
            write_report_site(self.root, self.record(plan=plan), self.base / "refused", product=self.product(not_held=["/srv/private"]))
        self.assertFalse((self.base / "refused").exists())

    def test_a_delivery_hands_the_block_over_in_its_record_through_the_jobs_own_report_step(self):
        # The step every delivery makes its report site with (execution._deliver_report_site) is given the record
        # in the place of a verification, with the block in it, and no installation: nothing of that step changes.
        config = {"job_dir": str(self.job)}
        record = self.record(product=self.product())
        result = execution._deliver_report_site(config, record, {"status": "not_configured"})
        self.assertEqual(result["status"], "generated", json.loads((self.job / "report-site-error.json").read_text())
                         if (self.job / "report-site-error.json").exists() else result)
        self.assertEqual(result, {"status": "generated", "report_id": self.report()["report_id"], "publication_status": "not_requested"})
        receipt = json.loads((self.job / "report-site.json").read_text())
        site = Path(receipt["site_dir"])
        self.assertEqual((site.parent, site.name[:12]), (self.job, "report-site-"))
        self.assertEqual(json.loads((site / "data.json").read_text()), self.report())
        # The same record again finds the same site; another block is another site.
        self.assertEqual(execution._deliver_report_site(config, record, {"status": "not_configured"}), result)
        other = execution._deliver_report_site(config, self.record(product=self.product(match="tolerance")), {"status": "not_configured"})
        self.assertNotEqual(other["report_id"], result["report_id"])
        self.assertNotEqual(json.loads((self.job / "report-site.json").read_text())["site_dir"], str(site))
        # A block the report refuses is a failed report and no failed delivery, as for any job.
        failed = execution._deliver_report_site(config, self.record(product=self.product(kind="audio")), {"status": "not_configured"})
        self.assertEqual((failed["status"], failed["publication_status"]), ("failed", "not_attempted"))


if __name__ == "__main__":
    unittest.main()
