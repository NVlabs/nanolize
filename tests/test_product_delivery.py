# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The delivery of a real product job: the sample film, frozen, started from the original, compared and
delivered by the job's own tools.

tests/test_product_acceptance.py judges hand-made comparisons; here the job is a product job as a
review makes one, its reference is two real renders, its checkpoint binds the sealed product
contract (no baseline of checks), and the delivery's result and report are made from the records
the freeze wrote. Where a test needs a comparison that says something a render of the sample does
not (another match, a command that was not built), it journals the observation as compare_product
journals one. The tests skip themselves where the sample cannot be rendered."""
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import product_sample as sample
import test_job_tools as tools
import test_product_acceptance as kernel
import test_product_compare as compare
import test_product_reference as reference
from nanolize import execution, report_site, run_dashboard
from nanolize.job_tools import _append, acceptance, deliver, invoke, ledger, lookup, read_journal, read_state

DIFFERS, MISSING = "product_not_identical", "product_not_compared"
# The first words of the sample's deliveries: its block names no accept, so a visual acceptance was asked, and the
# job held the film frame for frame and says why.
MODE = "Exact mode (" + kernel.NOT_USED + ")"


@unittest.skipIf(reference.MISSING, "The sample film cannot be rendered here: " + str(reference.MISSING))
class RealDeliveryTests(compare.Sealed):
    def started(self, block=None, **options):
        """A sealed job of the sample film (of ``block``, where one is given) whose first candidate is the
        original's own files."""
        config, directory = self.job(block, **options)
        for step in ("create_workspace", "capture_product_reference", "seal_contract", "start_from_original"):
            self.assertIn(invoke(config, step)["outcome"], ("created", "captured", "done"), step)
        return config, directory

    def compared(self, config, *rows, status="ok", **fields):
        """Journal a comparison of the current candidate as compare_product journals one."""
        state = read_state(config)
        binding = ledger.binding(state)
        value = kernel.observation(*rows, candidate=binding["candidate"], **fields)
        _append(state.job_dir, {**tools.op("compare_product", value["outcome"], status=status), "started_at": "t",
                                "candidate": binding["candidate"], "binding": binding,
                                "artifacts": [ledger.put(state.job_dir, "product", value)]})

    def held(self, config):
        """Both declared commands of the sample, journaled as identical on the current candidate."""
        self.compared(config, kernel.row("film-small"), kernel.row("film"))

    def public(self, config, directory):
        """The job's public record once it is delivered: its status and result, which the delivery's artifact holds too."""
        public = json.loads((directory / "public.json").read_text())
        self.assertEqual(ledger.latest(read_state(config), "delivery")[1]["result"], public["result"])
        return public

    def last(self, config):
        return read_state(config).history[-1]

    def page(self, config, directory, block=None):
        """What the run page shows of this job (run_dashboard._product_view), made from the records the job's own
        tools wrote: its journal, its sealed contract, its units, and its delivery's block once there is one."""
        run_dashboard._CACHE.clear()
        return run_dashboard._product_view(directory, config, read_journal(directory),
                                           run_dashboard._product_result(block) if block else None)

    def test_a_job_that_asks_for_equal_frames_says_what_a_job_said_before_there_was_another_mode(self):
        config, directory = self.started({**json.loads(sample.PRODUCT.read_text()), "accept": "exact"})
        self.held(config)
        delivered = invoke(config, "deliver", {"reason": "Every render is identical"})
        self.assertEqual((delivered["outcome"], delivered["match"]), ("succeeded", "exact"))
        result = self.public(config, directory)["result"]
        self.assertEqual(result["summary"], (
            "Exact mode: every render of the delivered code is identical to the original's, frame by frame (2 commands). "
            "Code size is reported separately."))
        self.assertEqual(result["product"]["acceptance"],
                         {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None})

    def test_the_original_as_the_first_candidate_is_delivered_when_every_declared_command_renders_identical(self):
        config, directory = self.started()
        # Nothing was compared on the candidate: the tools table refuses the delivery, in the report's words.
        refused = invoke(config, "deliver", {"reason": "Not compared yet"})
        self.assertEqual((refused["outcome"], refused["reason"]), ("blocked", acceptance.UNDELIVERABLE[MISSING]))
        self.assertEqual(lookup("deliver").requires(read_state(config)), acceptance.UNDELIVERABLE[MISSING])
        # Only the probe was compared: the full command is a declared command without a comparison, and a delivery
        # nobody asked for by name is not made of it.
        self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        early = invoke(config, "deliver", {"reason": "Only the quick look"})
        self.assertEqual((early["outcome"], early["status"], early["require"]), ("blocked", "completed_with_gaps", None))
        self.assertIn(deliver.WITHHELD, early["reason"])
        self.assertIn(MISSING, early["reason"])
        self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "identical")
        self.assertEqual(invoke(config, "evaluate_acceptance")["gaps"], ["code_size_not_measured", "candidate_not_selected"])
        self.assertEqual(invoke(config, "evaluate_acceptance", {"profile": "behavior"})["outcome"], "passed")
        delivered = invoke(config, "deliver", {"reason": "Every render is identical"})  # no requirement is needed for it
        self.assertEqual((delivered["outcome"], delivered["gaps"], delivered["failed"], delivered["match"]),
                         ("succeeded", [], False, "exact"))
        public = self.public(config, directory)
        result = public["result"]
        # THE RUN PAGE OF THIS JOB, from what the job's own tools sealed, compared and delivered. The contract card
        # shows each reference's frames, audio units and picture size (the freeze writes them in the reference).
        shown = self.page(config, directory, result["product"])
        rows = {row["id"]: row for row in result["product"]["commands"]}
        self.assertEqual({command["id"]: [command[key] for key in ("frames", "audio_units", "picture")] for command in shown["contract"]["commands"]},
                         {name: [row[key] for key in ("frames", "audio_units", "picture")] for name, row in rows.items()})
        self.assertEqual(sorted(rows), ["film", "film-small"])
        self.assertTrue(all(row["frames"] and row["audio_units"] and row["picture"] for row in rows.values()), rows)
        self.assertEqual((shown["held"], shown["last_good"], shown["differing"], shown["author_calls"]), (True, delivered["candidate"], {}, 0))
        self.assertEqual([[unit[key] for key in ("id", "original_tokens", "tokens", "state")] for unit in shown["units"]],
                         [[unit[key] for key in ("id", "original_tokens", "tokens", "state")] for unit in result["product"]["units"]])
        # Before the delivery the page had the same card and the same word on the candidate, from the journal alone.
        early = self.page(config, directory)
        self.assertEqual((early["contract"], early["held"], early["last_good"]), (shown["contract"], True, delivered["candidate"]))
        # The manifest declares no space: nothing is said of hidden values.
        self.assertIsNone(result["product"]["hidden_values"])
        self.assertNotIn("hidden", result["summary"])
        # Every comparison was made on the candidate that is delivered: no evidence of another one is named.
        self.assertNotIn("reused_evidence", delivered)
        self.assertNotIn("reused_evidence", result)
        self.assertEqual((public["status"], result["mode"], result["candidate"]), ("succeeded", "product", delivered["candidate"]))
        # The sample's block names no accept: a visual acceptance was asked, the job says in its first words that it
        # held the film frame for frame and why, and the result keeps the sealed record.
        self.assertEqual(result["summary"], (
            MODE + ": every render of the delivered code is identical to the original's, frame by frame (2 commands). "
            "Code size is reported separately."))
        self.assertEqual(result["product"]["acceptance"],
                         json.loads((directory / "product" / "contract.json").read_text())["acceptance"])
        self.assertEqual((result["product"]["acceptance"]["asked"], result["product"]["match"], result["product"]["visual"]),
                         ("visual", "exact", None))
        # No space was declared: the result says that the film was rendered by the declared commands alone, with
        # their sizes (two commands may differ in more than their size: the sentence names the commands, not one size).
        self.assertEqual([row["picture"] for row in result["product"]["commands"]], ["32x16", "64x32"])
        self.assertIn("The film was rendered by the 2 declared commands alone (at 32x16 and 64x32): no other size, length "
                      "or argument of the render was held, and the delivered code may not support one.",
                      result["product"]["not_held"])
        commands = {item["id"]: item for item in result["product"]["commands"]}
        self.assertEqual({key: commands["film"][key] for key in ("tier", "status", "bytes_equal", "frames", "picture", "outputs")},
                         {"tier": "full", "status": "identical", "bytes_equal": True, "frames": 2 * sample.SCENE,
                          "picture": "64x32", "outputs": 1})
        self.assertEqual({key: commands["film-small"][key] for key in ("tier", "status", "picture")},
                         {"tier": "probe", "status": "identical", "picture": "32x16"})
        self.assertGreater(commands["film"]["audio_units"], 0)
        self.assertGreater(commands["film"]["seconds"], 0)
        block = result["product"]
        self.assertEqual((block["tolerance"], block["original_jitter"], block["candidate_difference"]), (None, None, None))
        self.assertEqual(result["acceptance"]["outcome"], "passed")
        self.assertNotIn("binding", result["acceptance"])
        # The delivery measured the code itself, kept that measurement and selected the candidate it delivered.
        self.assertEqual(result["size"]["metric"], "tokens")
        self.assertEqual(block["size"]["delivered_tokens"], result["size"]["total_tokens"])
        self.assertEqual([unit["state"] for unit in block["units"] if unit["state"] != "unchanged"], [])
        self.assertEqual([item["kind"] for item in self.last(config)["artifacts"]], ["measurement", "delivery"])
        # The size is the units' by one ruler: the original as it is delivered kept every token of them.
        kept = sum(unit["original_tokens"] for unit in block["units"])
        self.assertGreater(kept, 0)
        self.assertEqual(result["size"], {"metric": "tokens", "tokenizer": result["size"]["tokenizer"], "baseline_tokens": kept,
                                          "total_tokens": kept, "retained_percent": 100.0, "complete": True})
        self.assertEqual(block["size"]["need_tokens"], kept)
        measurement = ledger.latest(read_state(config), "measurement")[1]
        self.assertEqual((measurement["ruler"], measurement["tokenizer"]), ("product", result["size"]["tokenizer"]))
        self.assertGreaterEqual(block["size"]["original_tokens"], kept)
        head = ledger.head(read_state(config).progress)
        self.assertEqual((head["delivered"], head["selected"]["id"], head["selected"]["by"]),
                         (True, delivered["candidate"], "deliver"))
        # A product job has no size target: nothing in its result says that one was met or not.
        self.assertEqual(result["size_target_policy"], "none")
        self.assertNotIn("budget_status", result)
        self.assertFalse({"target_tokens", "target_met", "target_percent"} & set(result["size"]))
        self.assertNotIn("unmet", json.dumps(result))
        # Nothing of a job of checks is in the result of a product job.
        for key in ("verification_status", "obligations_complete", "installation", "repair", "rewrite_progress",
                    "capability_scope"):
            self.assertNotIn(key, result, key)
        # Its report is made, of the product, and the delivered code is exported beside the original.
        self.assertEqual((result["report_site"]["status"], result["report_site"]["publication_status"]),
                         ("generated", "not_requested"))
        receipt = json.loads((directory / "report-site.json").read_text())
        data = json.loads((Path(receipt["site_dir"]) / "data.json").read_text())
        self.assertEqual([item["id"] for item in data["product"]["commands"]], [item["id"] for item in block["commands"]])
        self.assertEqual(json.loads((directory / "export.json").read_text())["status"], "saved")
        # No digest of the reference and no place of this machine is in the public record or in a file of the report.
        contract = json.loads((directory / "product" / "contract.json").read_text())
        digests = [entry["digest"] for command in contract["commands"].values()
                   for entry in command["reference"]["outputs"].values()]
        self.assertTrue(digests)
        site = "".join(path.read_text(errors="replace") for path in Path(receipt["site_dir"]).iterdir() if path.is_file())
        for text in (json.dumps(public), site):
            for hidden in (*digests, str(directory), str(self.base)):
                self.assertNotIn(hidden, text)
        self.assertEqual(invoke(config, "deliver", {"reason": "Again"})["outcome"], "blocked")  # a delivered job is delivered

    def test_a_job_with_a_space_says_how_many_hidden_values_it_was_held_to_and_no_seconds_of_them(self):
        import test_product_space_job as space
        config, directory = self.sealed(space.block())
        self.assertEqual(invoke(config, "start_from_original")["outcome"], "done")
        self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual(found["outcome"], "identical")
        delivered = invoke(config, "deliver", {"reason": "Every render is identical, at the hidden values too"})
        self.assertEqual((delivered["outcome"], delivered["gaps"]), ("succeeded", []))
        result = self.public(config, directory)["result"]
        block = result["product"]
        # The first words say how many hidden values the job was held to: the number of its sealed contract.
        sealed = json.loads((directory / "product" / "contract.json").read_text())
        self.assertEqual((block["hidden_values"], len(sealed["hidden"]["commands"])), (2, 2))
        # A block with a space is not compared by pictures, whatever its film is encoded from: the first words say so.
        self.assertEqual(result["summary"], (
            "Exact mode (visual acceptance was asked and is not used: the product declares a space, and its hidden "
            "values are not compared by pictures): every render of the delivered code is identical to the original's, "
            "frame by frame (2 commands and 2 hidden values no author saw). Code size is reported separately."))
        # A job that was held to hidden values of a space says nothing of sizes that were not rendered.
        self.assertNotIn("no other size", " ".join(block["not_held"]))
        # Of a hidden command the result says its id, its tier, how it ended and whether the bytes were equal: no
        # seconds (the comparison measured them), no counts, no picture, no outputs.
        observed = {row["id"]: row for row in self.observation(config, found["artifact"])["commands"]}
        self.assertTrue(all(observed[name].get("seconds", 0) > 0 for name in ("hidden-1", "hidden-2")), observed)
        unsaid = {"frames": None, "audio_units": None, "seconds": None, "picture": None, "outputs": None}
        self.assertEqual([row for row in block["commands"] if row["tier"] == "hidden"], [
            {"id": "hidden-1", "tier": "hidden", "status": "identical", "bytes_equal": True, **unsaid},
            {"id": "hidden-2", "tier": "hidden", "status": "identical", "bytes_equal": True, **unsaid}])
        self.assertGreater(next(row for row in block["commands"] if row["id"] == "film")["seconds"], 0)
        # The report holds the same: the count for its first sentence, and no seconds of a hidden command.
        receipt = json.loads((directory / "report-site.json").read_text())
        data = json.loads((Path(receipt["site_dir"]) / "data.json").read_text())
        self.assertEqual(data["product"]["hidden_values"], 2)
        self.assertEqual([row["seconds"] for row in data["product"]["commands"] if row["tier"] == "hidden"], [None, None])

    def test_the_pages_of_a_tolerance_job_say_every_number_its_delivery_counted(self):
        # The original renders differently every time (noise in a scene's picture): the job seals a tolerance, and its
        # delivery says what the original's own renders differ by and what the delivered code's differ from them by.
        self.noisy()
        config, directory = self.started()
        for tier in ("probe", "full"):
            self.assertIn(invoke(config, "compare_product", {"tier": tier})["outcome"], ("identical", "within_tolerance", "different"), tier)
        # (On the owner's word, so that a render that fell outside the tolerance by chance is delivered too: what is
        # held here is that the pages say what the record says, whatever it says.)
        delivered = invoke(config, "deliver", {"reason": "As it compared", "require": "any"})
        self.assertIn(delivered["outcome"], ("succeeded", "delivered_with_failures"))
        public = self.public(config, directory)
        block = public["result"]["product"]
        self.assertEqual(block["match"], "tolerance")
        own, differs = block["original_jitter"], block["candidate_difference"]
        self.assertGreater(own["frames_differing"], 0, own)
        self.assertTrue(differs and differs["commands"] >= 1, differs)
        # Every number the result writes of the two sides is under a name the page reads, and reaches the page as it is.
        self.assertLessEqual(set(own) | set(differs), set(run_dashboard._measures()))
        told = run_dashboard._product_result(block)
        self.assertEqual((told["original_jitter"], told["candidate_difference"]), (own, differs))
        # The contract card says the original's own differences as the sealed contract holds them: the same numbers.
        shown = self.page(config, directory, block)
        self.assertEqual((shown["contract"]["jitter"], shown["contract"]["match"]), (own, "tolerance"))
        self.assertEqual(shown["held"], all(row["status"] in ("identical", "within_tolerance") for row in block["commands"]))
        # The report of the same delivery says the same counts.
        reported = report_site._product(block, public["status"])
        self.assertEqual((reported["original_jitter"], reported["candidate_difference"]), (own, differs))
        self.assertEqual([[row[key] for key in ("id", "status", "frames", "audio_units", "picture")] for row in reported["commands"]],
                         [[row[key] for key in ("id", "status", "frames", "audio_units", "picture")] for row in told["commands"]])

    def test_a_candidate_whose_full_comparison_differs_is_not_the_last_good_one_whatever_was_compared_first(self):
        import test_product_space_job as space
        config, directory = self.sealed(space.block())
        self.assertEqual(invoke(config, "start_from_original")["outcome"], "done")
        first = ledger.candidate(read_state(config))
        self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        # A candidate that renders the declared widths as the original does and every other width otherwise: its
        # probe is identical, and its full comparison differs at the hidden values.
        saved = invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *space.ONLY_DECLARED)})
        self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        self.assertEqual(self.page(config, directory)["last_good"], saved["candidate_id"])  # nothing of it failed yet
        self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "different")
        shown = self.page(config, directory)
        self.assertEqual((shown["last_good"], shown["differing"], shown["held"]),
                         (first, {saved["candidate_id"]: {"tier": "full", "outcome": "different"}}, False))
        # A probe compared again after it changes nothing of that.
        self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        self.assertEqual(self.page(config, directory)["last_good"], first)
        # Delivered on its owner's word, with the failure: the page still names no candidate that differs as good.
        delivered = invoke(config, "deliver", {"reason": "For review", "require": "any"})
        self.assertEqual((delivered["outcome"], delivered["candidate"]), ("delivered_with_failures", saved["candidate_id"]))
        after = self.page(config, directory, self.public(config, directory)["result"]["product"])
        self.assertEqual((after["last_good"], after["held"], sorted(after["differing"])), (first, False, [saved["candidate_id"]]))

    def test_a_product_that_differs_is_delivered_only_on_the_owners_explicit_word(self):
        config, directory = self.started()
        saved = invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *compare.SCENE_B)})
        self.assertEqual(saved["outcome"], "done")
        # The probe renders the changed scene too: a declared command of the product that the code renders differently.
        self.assertEqual(invoke(config, "compare_product")["outcome"], "different")
        self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "different")
        report = invoke(config, "evaluate_acceptance")
        self.assertEqual((report["gaps"][0], report["failed"], report["details"][DIFFERS]["commands"]),
                         (DIFFERS, True, {"different": ["film-small", "film"]}))
        sealed = (directory / "checkpoint.json").read_bytes()
        # Without a word: the tool's default delivers no product that differs.
        unasked = invoke(config, "deliver", {"reason": "Whatever there is"})
        self.assertEqual((unasked["outcome"], unasked["status"], unasked["require"]), ("blocked", "delivered_with_failures", None))
        self.assertEqual(unasked["reason"], "Not delivered: " + deliver.WITHHELD + ", and this delivery would be "
                         "delivered_with_failures with " + DIFFERS + " (failed)")
        self.assertEqual(unasked["gaps"], [{"gap": DIFFERS, "failed": True, "closable": True}])
        # Under a requirement it does not reach, as for every job.
        held = invoke(config, "deliver", {"reason": "Not like this", "require": "no_failures"})
        self.assertEqual((held["outcome"], held["status"], held["require"]), ("blocked", "delivered_with_failures", "no_failures"))
        self.assertIn("require no_failures asks for", held["reason"])
        # A delivery that is held back changes nothing and keeps nothing, the measurement it made for its report included.
        self.assertEqual((directory / "checkpoint.json").read_bytes(), sealed)
        self.assertEqual((self.last(config)["status"], self.last(config).get("artifacts") or []), ("blocked", []))
        # Only the owner's explicit word delivers it, and never as a success.
        delivered = invoke(config, "deliver", {"reason": "For review", "require": "any"})
        self.assertEqual((delivered["outcome"], delivered["gaps"], delivered["failed"]),
                         ("delivered_with_failures", [DIFFERS], True))
        public = self.public(config, directory)
        result = public["result"]
        self.assertEqual((public["status"], result["publication_status"]), ("delivered_with_failures", "not_requested"))
        self.assertEqual(result["summary"], MODE + ": delivered for review with failures: product not identical: "
                         "film-small, film (different).")
        film = next(item for item in result["product"]["commands"] if item["id"] == "film")
        self.assertEqual((film["status"], film["bytes_equal"]), ("different", False))
        difference = result["product"]["candidate_difference"]
        self.assertEqual((difference["commands"], difference["frames_differing"]), (2, 2 * sample.SCENE))
        self.assertEqual(result["report_site"]["status"], "generated")  # a delivery with failures has its report too

    def test_a_delivery_reads_the_sealed_match_the_measurement_on_record_and_only_comparisons_of_its_code(self):
        config, directory = self.started()
        both = (kernel.row("film-small"), kernel.row("film"))
        # A comparison made under another match than the sealed one is no evidence: for the report, for the
        # tools table and for the delivery.
        self.compared(config, *both, match="tolerance")
        self.assertEqual(invoke(config, "evaluate_acceptance", {"profile": "behavior"})["gaps"], [MISSING])
        self.assertEqual(lookup("deliver").requires(read_state(config)), acceptance.UNDELIVERABLE[MISSING])
        self.assertEqual(invoke(config, "deliver", {"reason": "Under another match"})["reason"], acceptance.UNDELIVERABLE[MISSING])
        # Nor is what an operation that did not return saved before it stopped: it is not among the comparisons of
        # this code at all, as the one under the other match is.
        self.compared(config, *both, status="stopped")
        self.assertEqual([content["match"] for _, content in acceptance.product_observations(read_state(config))], ["tolerance"])
        self.assertEqual(invoke(config, "deliver", {"reason": "It stopped"})["reason"], acceptance.UNDELIVERABLE[MISSING])
        # A comparison of other code is none for the candidate that is delivered.
        self.compared(config, *both)
        self.assertIsNone(lookup("deliver").requires(read_state(config)))
        first = ledger.candidate(read_state(config))
        saved = invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *compare.SCENE_B)})
        self.assertEqual(saved["outcome"], "done")
        self.assertEqual(invoke(config, "deliver", {"reason": "Not compared"})["reason"], acceptance.UNDELIVERABLE[MISSING])
        # The same files saved again are the same code: the comparison made on the earlier candidate counts, and
        # the result names where it was made.
        original = {"src/scene_b.c": (self.root / "src" / "scene_b.c").read_text()}
        again = invoke(config, "test_product_candidate", {"files": original})
        self.assertEqual(again["outcome"], "done")
        self.assertIsNone(lookup("deliver").requires(read_state(config)))
        # A fixed job's option is refused for a product job, whose report decides.
        adopted = invoke(config, "deliver", {"reason": "As adopted", "adopt": True})
        self.assertEqual((adopted["outcome"], adopted["reason"]), (
            "blocked", "A product job delivers on the comparisons of its renders; no decision is adopted for it"))
        # A measurement by another ruler (a job of checks' one, which leaves kinds of files out of the original)
        # says nothing of a product job's size: with it on record the size is still not measured.
        state = read_state(config)
        _append(state.job_dir, {**tools.op("measure_code", "measured"), "started_at": "t", "candidate": ledger.candidate(state),
                                "binding": ledger.binding(state), "artifacts": [ledger.put(state.job_dir, "measurement", {
                                    "code": {"complete": True, "total_tokens": 1, "inventory": {}, "excluded_files": {}}})]})
        unread = invoke(config, "evaluate_acceptance")
        self.assertIn("code_size_not_measured", unread["gaps"])
        # It is no measurement of this job at all (not one that is incomplete): a delivery would make its own.
        self.assertEqual(unread["details"]["code_size_not_measured"]["reason"], "not_measured")
        # The measurement on record is read: the delivery makes none of its own.
        self.assertEqual(invoke(config, "measure_code")["outcome"], "measured")
        self.assertNotIn("code_size_not_measured", invoke(config, "evaluate_acceptance")["gaps"])
        delivered = invoke(config, "deliver", {"reason": "The comparison on record holds", "require": "succeeded"})
        self.assertEqual((delivered["outcome"], delivered["match"], delivered["candidate"]), ("succeeded", "exact", again["candidate_id"]))
        self.assertEqual([item["kind"] for item in self.last(config)["artifacts"]], ["delivery"])
        result = self.public(config, directory)["result"]
        reused = result["reused_evidence"]["product"]
        self.assertEqual((reused["candidate"], [item["candidate"] for item in reused["comparisons"]]), (first, [first]))
        self.assertEqual(delivered["reused_evidence"], result["reused_evidence"])
        # The reference's counts are read from the sealed contract where the comparison's row has none.
        film = next(item for item in result["product"]["commands"] if item["id"] == "film")
        self.assertEqual((film["frames"], film["picture"]), (2 * sample.SCENE, "64x32"))

    def test_a_measurement_that_cannot_be_made_is_the_gap_of_the_size_and_a_workers_stop_is_no_measurement(self):
        config, directory = self.started()
        self.held(config)
        # The worker's own stop, raised while the code is measured, is the worker's: the delivery does not go on.
        with patch.object(acceptance, "product_measurement", side_effect=execution.JobHeld("The owner held the job")):
            with self.assertRaises(execution.JobHeld):
                invoke(config, "deliver", {"reason": "Held meanwhile"})
        self.assertFalse(ledger.head(read_state(config).progress).get("delivered"))
        # A question the job left blocked is a gap of the delivery, and it is no gap of the product: delivered with it.
        asked = invoke(config, "record_unknown", {"question": "Does the film need the unused backend?", "status": "blocked"})
        self.assertNotEqual(asked["outcome"], "blocked", asked)
        with patch.object(acceptance, "product_measurement", side_effect=RuntimeError("Cannot load the pinned tokenizer")):
            delivered = invoke(config, "deliver", {"reason": "The product is held"})
        self.assertEqual((delivered["outcome"], delivered["gaps"], delivered["failed"]),
                         ("completed_with_gaps", ["code_size_not_measured", "unresolved_unknowns"], False))
        result = self.public(config, directory)["result"]
        self.assertEqual(result["summary"], (
            MODE + ": every render of the delivered code is identical to the original's, frame by frame "
            "(2 commands); delivered with gaps (code size not measured; unresolved unknowns: 1 recorded as blocked and "
            "not settled)."))
        self.assertEqual(result["size"], {})
        self.assertNotIn("budget_status", result)
        self.assertEqual([item["kind"] for item in self.last(config)["artifacts"]], ["delivery"])

    def test_a_document_a_render_reads_is_counted_on_both_sides_and_the_size_is_the_units_sum(self):
        # The render reads a document: a file a job of checks would file by its kind and leave out of the original's
        # size, and count in a candidate once it is changed. Here it is the product's source like every other file.
        # A picture and a link are in the tree too: they hold no text, count nothing and leave the count complete.
        (self.root / "docs" / "logo.bin").write_bytes(b"\x89PNG\x00\x01\x02")
        (self.root / "docs" / "LATEST.md").symlink_to("README.md")
        self.edit("render.sh", "mkdir -p build out\n", "mkdir -p build out\nwc -c < docs/README.md > /dev/null\n")
        config, directory = self.started()
        plan = json.loads((directory / "plan.json").read_text())
        measured = plan["size_measurement"]
        self.assertNotIn("docs/README.md", measured["inventory"])  # the plan's measure does not count it
        document = (self.root / "docs" / "README.md").read_text()
        saved = invoke(config, "test_product_candidate", {"files": {"docs/README.md": document.splitlines()[0] + "\n"}})
        self.assertEqual(saved["outcome"], "done")
        self.held(config)
        counted = invoke(config, "measure_code")
        self.assertEqual((counted["outcome"], counted["files"]["unmeasured"]), ("measured", 0))
        delivered = invoke(config, "deliver", {"reason": "The document is shorter and the film is the same"})
        self.assertEqual((delivered["outcome"], delivered["gaps"]), ("succeeded", []))
        result = self.public(config, directory)["result"]
        block, size = result["product"], result["size"]
        # One ruler: the two sizes of the result are the sizes the product's block states, and where the job has
        # units they are the units' sums, the delivered one with the files the delivery added.
        self.assertEqual((size["baseline_tokens"], size["total_tokens"]),
                         (block["size"]["need_tokens"], block["size"]["delivered_tokens"]))
        units = {unit["id"]: unit for unit in block["units"]}
        self.assertEqual(size["baseline_tokens"], sum(unit["original_tokens"] for unit in units.values()))
        self.assertEqual(size["total_tokens"], sum(unit["tokens"] for unit in units.values()) + block["size"]["new_tokens"])
        # The unit that owns the document is the one that became smaller, and its original size holds the document.
        self.assertEqual([name for name, unit in units.items() if unit["state"] == "reduced"], ["driver"])
        # The document was counted in the original and is counted shorter in the delivery: the code became smaller
        # by exactly what the document lost, and nothing "grew" because a file of another kind was changed.
        record = ledger.latest(read_state(config), "measurement")[1]
        self.assertEqual({name: entry["category"] for name, entry in record["original"]["excluded_files"].items()},
                         {"docs/logo.bin": "not_text", "docs/LATEST.md": "link"})
        self.assertEqual([(record[side]["complete"], record[side]["whole"]) for side in ("original", "code")], [(True, True)] * 2)
        before = record["original"]["inventory"]["docs/README.md"]["tokens"]
        after = record["code"]["inventory"]["docs/README.md"]["tokens"]
        self.assertGreater(before, after)
        self.assertEqual(units["driver"]["original_tokens"] - units["driver"]["tokens"], before - after)
        # What the public count says of a unit's files in the two trees is what the result says of the unit.
        from nanolize import product_result
        from nanolize.job_tools import freeze
        # (This job started from the narrow set: a file a unit names under wide was never in it and counts nothing.)
        listed = {unit["id"]: [name for name in unit["files"] if name not in unit.get("wide", ())]
                  for unit in json.loads((directory / "product" / "units.json").read_text())}
        self.assertEqual(sorted(listed), sorted(units))
        for name, unit in units.items():
            self.assertEqual(sum(product_result.counted(directory / freeze.ORIGINAL, listed[name]).values()),
                             unit["original_tokens"], name)
            self.assertEqual(sum(product_result.counted(directory / "worktree", listed[name]).values()), unit["tokens"], name)
        self.assertEqual(size["baseline_tokens"] - size["total_tokens"], before - after)
        self.assertEqual(counted["tokens"], {"total": record["code"]["total_tokens"], "original": record["original"]["total_tokens"]})
        self.assertLess(size["retained_percent"], 100)
        self.assertEqual((size["complete"], block["size"]["new_files"]), (True, 0))
        self.assertFalse({"source_tokens", "configuration_tokens", "target_tokens", "target_met"} & set(size))
        # The measure of a job of checks, asked of the same tree, counts the changed document on the delivery's
        # side alone: by it the shortened document is code that was added.
        from nanolize.code_size import measure_code_size
        self.assertIn("docs/README.md", measure_code_size(directory / "worktree", original=measured)["inventory"])

    def test_a_delivery_is_made_of_the_sealed_checkpoint_and_a_fork_leaves_nothing_outside_the_job(self):
        config, directory = self.started()
        self.held(config)
        # The sealed contract changed after the seal: the checkpoint no longer binds what the job reads, and nothing
        # is delivered or kept.
        sealed = directory / "product" / "contract.json"
        kept = sealed.read_bytes()
        sealed.write_bytes(kept + b"\n")
        with self.assertRaises(execution.CheckpointInvalid):
            invoke(config, "deliver", {"reason": "On a changed contract"})
        self.assertEqual((self.last(config)["status"], self.last(config).get("artifacts") or []), ("error", []))
        self.assertFalse((directory / "public.json").exists() and json.loads((directory / "public.json").read_text()).get("result"))
        # A contract that holds no JSON object is said as that by the tools table and the report, not as an error.
        sealed.write_text("{not json")
        self.assertEqual(lookup("deliver").requires(read_state(config)), acceptance.PRODUCT_UNREADABLE)
        refused = invoke(config, "evaluate_acceptance")
        self.assertEqual((refused["outcome"], refused["reason"]), ("blocked", acceptance.PRODUCT_UNREADABLE))
        sealed.write_bytes(kept)
        # A fork is a private copy for debugging: it delivers, and nothing leaves the job (no copy beside the original).
        forked = {**config, "fork_of": "another-job"}
        delivered = invoke(forked, "deliver", {"reason": "In a fork"})
        self.assertEqual((delivered["outcome"], delivered["publication_status"]), ("succeeded", "not_requested"))
        self.assertFalse((directory / "export.json").exists())

    def test_only_a_succeeded_delivery_is_pushed_to_the_remote_its_owner_authorized(self):
        remote = self.base / "remote.git"
        subprocess.run(["git", "init", "--quiet", "--bare", str(remote)], check=True)
        self.git("remote", "add", "nanolize", str(remote))

        def pushed(branch):
            found = subprocess.run(["git", "-C", str(remote), "rev-parse", "--verify", "--quiet", "refs/heads/" + branch],
                                   capture_output=True, text=True)
            return found.stdout.strip() or None
        # A product that differs, delivered on its owner's word: nothing is pushed.
        config, directory = self.started(publish_remote="nanolize")
        self.compared(config, kernel.row("film-small"), kernel.row("film", "different"))
        failing = invoke(config, "deliver", {"reason": "For review", "require": "any"})
        self.assertEqual((failing["outcome"], failing["publication_status"]),
                         ("delivered_with_failures", "blocked_unresolved_failures"))
        self.assertIsNone(pushed(config["branch"]))
        # Every declared command identical: the job's branch is pushed, at the delivered commit.
        config, directory = self.started(publish_remote="nanolize")
        self.held(config)
        delivered = invoke(config, "deliver", {"reason": "Every render is identical"})
        self.assertEqual((delivered["outcome"], delivered["publication_status"]), ("succeeded", "published"))
        head = subprocess.run(["git", "-C", str(directory / "worktree"), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
        self.assertEqual(pushed(config["branch"]), head)
        self.assertEqual(self.public(config, directory)["result"]["publication_status"], "published")


if __name__ == "__main__":
    unittest.main()
