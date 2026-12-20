# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a product delivery hands its report of the renders that were compared at their pictures
(job_tools.deliver._product_frames, _product_report_site): the visual verdicts of the rows the delivery was decided
by, and nothing where no row holds one.

The verdicts and the pictures are made by hand, in the shapes a comparison writes (test_product_evidence). The last
test is a real job of the sample film, delivered by the job's own tools; its comparison is journaled as
compare_product journals one, with a verdict in its row.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_job_tools as tools
import test_product_acceptance as kernel
import test_product_compare as compare
import test_product_reference as reference
from nanolize import execution, product_evidence, product_result
from nanolize.job_tools import _append, deliver, invoke, ledger, read_state
from test_product_evidence import OUTPUT, measured, pictures, png

FILM = "out/film-64.mp4"  # what the sample's full command renders


class HandedOverTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="nanolize-product-delivery-evidence-")
        self.addCleanup(temporary.cleanup)
        self.job = Path(temporary.name).resolve() / "job"
        (self.job / "product").mkdir(parents=True)
        self.config = {"job_dir": str(self.job), "product": {"kind": "video", "commands": [
            {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": ["out/small.mp4"]},
            {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": [OUTPUT]}]}}

    def seal(self, **reference):
        (self.job / "product" / "contract.json").write_text(json.dumps({"match": "visual", "commands": {"film": {"reference": reference}}}))

    @staticmethod
    def compared(verdict=None, match="visual", status="within_bounds", **fields):
        """One comparison of the full command in visual mode, as the job's journal holds it."""
        return {"kind": "product", "match": match, "commands": [
            {"id": "film", "tier": "full", "status": status,
             **({"difference": {"visual": {OUTPUT: verdict}}} if verdict is not None else {}), **fields}]}

    def test_the_report_is_handed_the_verdicts_of_the_rows_the_delivery_was_decided_by(self):
        self.seal(visual={OUTPUT: {"pictures": 192, "picture": "1920x1080", "pix_fmt": "rgb48be", "sha256": ["ab" * 32]}})
        first, newest = measured(within=False, share=1.4), measured(share=0.4)
        observations = [self.compared(first, status="different"), self.compared(newest),
                        {"kind": "product", "match": "visual", "commands": [{"id": "film-small", "tier": "probe", "status": "identical"}]}]
        bound = {"product": observations, "product_match": "visual", "product_hidden": ()}

        def read(verdict):
            """What a report reads of a row's verdict, which is what is handed over of it: here all of it but the
            number of the bounds (test_product_evidence.GatheredTests holds the rule)."""
            return {key: value for key, value in verdict.items() if key != "bounds"}

        # The newest row of a command decides, and is the one whose verdict the report gets: here the render within the
        # bounds, not the earlier one outside them. The pictures are looked for in the job's own product directory; of
        # the reference the contract's two facts of its pictures are told.
        self.assertEqual(deliver._product_frames(self.config, bound), {
            "directory": str(self.job / "product" / product_evidence.DIRECTORY),
            "commands": {"film": {"tier": "full", "outputs": {OUTPUT: {"verdict": read(newest), "picture": "1920x1080", "pictures": 192}}}}})
        # A render outside the bounds is handed over like one within them: its frames are the ones a reader looks for.
        self.assertEqual(deliver._product_frames(self.config, {**bound, "product": observations[:1]})["commands"]["film"]["outputs"][OUTPUT]["verdict"],
                         read(first))
        # A later comparison that compared nothing leaves the row standing; one made under another match than the
        # sealed one is no evidence, and neither is its verdict.
        later = [*observations, self.compared(status="not_compared", reason="visual_unavailable"),
                 self.compared(measured(share=0.1), match="tolerance"), self.compared(measured(share=0.2), match="exact", status="different")]
        self.assertEqual(deliver._product_frames(self.config, {**bound, "product": later})["commands"]["film"]["outputs"][OUTPUT]["verdict"], read(newest))
        # A later row of the command without a verdict (it rendered identical): nothing is handed over any more.
        self.assertIsNone(deliver._product_frames(self.config, {**bound, "product": [*observations, self.compared(status="identical")]}))
        # No row with a verdict, no comparison at all, no readable sealed match: nothing.
        for name, none in (("identical", {**bound, "product": observations[2:]}), ("nothing compared", {**bound, "product": []}),
                           ("no sealed match", {**bound, "product_match": None})):
            self.assertIsNone(deliver._product_frames(self.config, none), name)
        # A job whose contract cannot be read still hands the verdict over, without the reference's two facts.
        (self.job / "product" / "contract.json").unlink()
        self.assertEqual(deliver._product_frames(self.config, bound)["commands"]["film"]["outputs"][OUTPUT],
                         {"verdict": read(newest), "picture": None, "pictures": None})

    def test_what_is_handed_over_is_of_the_commands_the_deliverys_table_shows_in_its_order_and_with_its_tiers(self):
        """The Frames section of a report is of the commands its own table of commands shows. The table lists the
        commands the job's block declares, then the hidden ones its sealed contract holds (product_result.build);
        what the report is handed is of the declared ones as the table lists them, of no row's own word of its tier,
        and of no hidden command."""
        self.seal(visual={OUTPUT: {"pictures": 192, "picture": "1920x1080"}})
        sealed = json.loads((self.job / "product" / "contract.json").read_text())
        sealed["hidden"] = {"commands": {"hidden-1": {"reference": {}}}}
        (self.job / "product" / "contract.json").write_text(json.dumps(sealed))

        def row(name, tier, output):
            return {"id": name, "tier": tier, "status": "within_bounds", "difference": {"visual": {output: measured()}}}

        # The rows as a journal may hold them: the full command first, each with a tier of its own word.
        observations = [{"kind": "product", "match": "visual", "commands": [
            row("film", "probe", OUTPUT), row("hidden-1", "full", OUTPUT), row("film-small", "full", "out/small.mp4")]}]
        bound = {"product": observations, "product_match": "visual", "product_hidden": ("hidden-1",)}
        block = product_result.build(self.config["product"], observations=observations, contract=sealed)
        table = [(shown["id"], shown["tier"]) for shown in block["commands"]]
        self.assertEqual(table, [("film-small", "probe"), ("film", "full"), ("hidden-1", "hidden")])
        handed = deliver._product_frames(self.config, bound)
        self.assertEqual([(name, entry["tier"]) for name, entry in handed["commands"].items()], table[:2])
        self.assertEqual([sorted(entry["outputs"]) for entry in handed["commands"].values()], [["out/small.mp4"], [OUTPUT]])
        self.assertNotIn("hidden-1", json.dumps(handed))
        # And the report made of the two shows the commands in that order (product_evidence.beside).
        said = product_evidence.beside(block, handed)["evidence"]
        self.assertEqual([command["id"] for command in said["commands"]], ["film-small", "film"])

    def test_the_frames_of_a_pass_within_the_bounds_are_of_the_rows_its_figures_are_read_from(self):
        """What a result says a pass within the bounds used of them (product_result.visual: the report's table of
        visual mode) and what the report says of the same render's frames are read from the same rows: where one
        output passed, the reading, the bound and the share of each figure are the same numbers in both, so a
        page can tell that the table already states them."""
        self.seal(visual={OUTPUT: {"pictures": 192, "picture": "1920x1080"}})
        observations = [self.compared(measured(within=False, share=1.4), status="different"), self.compared(measured()),
                        {"kind": "product", "match": "visual", "commands": [{"id": "film-small", "tier": "probe", "status": "identical"}]}]
        rows = product_result.rows(self.config["product"], observations, "visual", ())[1]
        self.assertEqual({name: row["status"] for name, row in rows.items()}, {"film": "within_bounds", "film-small": "identical"})
        used = product_result.visual("visual", rows, {"bounds": 1})
        handed = deliver._product_frames(self.config, {"product": observations, "product_match": "visual", "product_hidden": ()})
        (command,) = product_evidence.shown(handed)["commands"]
        (output,) = command["outputs"]
        self.assertEqual((command["id"], output["output"], output["within"]), ("film", OUTPUT, True))
        self.assertEqual(list(output["figures"]), list(used["figures"]))
        # (Of each figure the result also says which command it was read in and whether its bound is the wider one.)
        numbers = lambda figures: {name: {key: said[key] for key in ("reading", "bound", "share")} for name, said in figures.items()}
        self.assertEqual(numbers(output["figures"]), numbers(used["figures"]))
        self.assertEqual({said["command"] for said in used["figures"].values()}, {"film"})
        self.assertEqual((output["worst"], output["share"], used["commands"]), (used["worst"], used["share"], 1))

    def test_the_record_of_a_delivery_without_verdicts_is_the_one_it_always_was(self):
        block, plan = {"kind": "video", "match": "exact", "commands": []}, {"operation": "capability_plan"}
        result = {"product": block, "summary": "Exact mode: delivered."}
        handed = {"directory": str(self.job / "product" / "evidence"), "commands": {"film": {"tier": "full", "outputs": {}}}}
        with patch.object(execution, "_deliver_report_site", return_value={"status": "generated"}) as made:
            for frames in ((), (None,), ({},), (handed,)):
                self.assertEqual(deliver._product_report_site(self.config, plan, "1" * 40, "succeeded", result, *frames), {"status": "generated"})
        records = [call.args[1] for call in made.call_args_list]
        plain = {"plan": plan, "status": "succeeded", "candidate_git_head": "1" * 40, "product": block}
        self.assertEqual(records, [plain, plain, plain, {**plain, product_evidence.KEY: handed}])
        self.assertEqual(product_evidence.KEY, "product_evidence")


@unittest.skipIf(reference.MISSING, "The sample film cannot be rendered here: " + str(reference.MISSING))
class RealDeliveryEvidenceTests(compare.Sealed):
    def test_a_delivery_decided_by_a_row_with_a_visual_verdict_shows_its_frames_in_the_report(self):
        config, directory = self.job(None)
        for step in ("create_workspace", "capture_product_reference", "seal_contract", "start_from_original"):
            self.assertIn(invoke(config, step)["outcome"], ("created", "captured", "done"), step)
        # A comparison of the candidate, journaled as compare_product journals one: the full command differs, and
        # its row holds the verdict of its film with the pictures of one frame, which lie in the job's directory.
        state = read_state(config)
        binding = ledger.binding(state)
        entry = pictures(directory / "product" / product_evidence.DIRECTORY, 17, output=FILM)
        verdict = measured(within=False, evidence=[entry])
        value = kernel.observation(kernel.row("film-small"), kernel.row("film", "different", difference={"visual": {FILM: verdict}}),
                                   candidate=binding["candidate"])
        _append(state.job_dir, {**tools.op("compare_product", value["outcome"], status="ok"), "started_at": "t",
                                "candidate": binding["candidate"], "binding": binding,
                                "artifacts": [ledger.put(state.job_dir, "product", value)]})
        delivered = invoke(config, "deliver", {"reason": "For review", "require": "any"})
        self.assertEqual(delivered["outcome"], "delivered_with_failures", delivered)
        public = json.loads((directory / "public.json").read_text())
        self.assertEqual(public["result"]["report_site"]["status"], "generated",
                         json.loads((directory / "report-site-error.json").read_text()) if (directory / "report-site-error.json").exists() else public)
        # The report names the frame and its site holds the three pictures.
        site = Path(json.loads((directory / "report-site.json").read_text())["site_dir"])
        shown = json.loads((site / "data.json").read_text())["product"]["evidence"]
        self.assertEqual([command["id"] for command in shown["commands"]], ["film"])
        (output,) = shown["commands"][0]["outputs"]
        self.assertEqual((output["output"], output["within"], [frame["frame"] for frame in output["frames"]], output["left_out"]),
                         (FILM, False, [17], {"changed": 0, "unreadable": 0, "too_large": 0}))
        self.assertEqual([(site / output["frames"][0][side]).read_bytes() for side in product_evidence.SIDES], [png(10), png(11), png(8)])
        # The delivery's result, which the job's public record holds, says nothing of them: they are the report's.
        told = json.dumps(public)
        for word in ("frame-17", product_evidence.KEY, entry["sha256"][0], "largest_block"):
            self.assertNotIn(word, told)


if __name__ == "__main__":
    unittest.main()
