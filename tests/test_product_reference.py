# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The freeze of a product job: the reference of its product and the seal (job_tools.product).

A job of the sample film (docs/examples/product_video) is taken through its three freeze steps by
hand: the product is rendered on the original twice and the fingerprints are the reference; the
seal binds them and exports the contract as a bundle. A command that does not render leaves no
reference and the seal is refused; an original whose own renders differ in content is rendered a
third time and compared within those differences; renders that differ in their structure are no
reference. The tools of the ordinary freeze and verification are no tools of such a job, and a
job of any other manifest has none of the product's. The tests that render skip themselves where
the sample cannot be rendered.
"""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import product_sample as sample
import test_job_tools as tools
import test_product_runs as render_tests
from nanolize import (check_executor, execution, job_tools, product_contract, product_runs as runs, product_tolerance,
                      product_trace, product_video, records, verification_bundle)
from nanolize.job_tools import freeze, invoke, ledger, product, read_state

MISSING = sample.missing()
FILM, SMALL = "out/film-64.mp4", "out/film-32.mp4"
SEGMENTS = ["out/a.mp4", "out/b.mp4", "out/score.wav"]


def manifest(block=None, **more):
    """A product manifest of the sample: every source file is a unit's, the block is the sample's own."""
    return {"schema_version": 1, "name": "Sample film", "goal": "Render the film",
            "capabilities": [{"id": "product", "label": "The film", "parent": None, "required": True},
                             {"id": "unit-scenes", "label": "Scenes", "parent": "product",
                              "paths": ["src/scene_a.c", "src/scene_b.c", "src/common.h"]},
                             {"id": "unit-score", "label": "Score", "parent": "product", "paths": ["tools/score.py"]},
                             {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["render.sh"]},
                             {"id": "unit-other", "label": "Other", "parent": "product",
                              "paths": ["src/unused_backend.c", "tools/preview.py"]}],
            "checks": [], "product": block or json.loads(sample.PRODUCT.read_text()), **more}


@unittest.skipIf(MISSING, MISSING)
class ProductJob(unittest.TestCase):
    """A product job of the sample film, submitted and not started: its tools are called by hand."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root, self.state, self.jobs = self.base / "original", self.base / "state", 0
        self.head = sample.project(self.root)
        job_tools._load()
        render_tests.unconfined_where_no_sandbox(self)

    def git(self, *arguments):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                               "-c", "commit.gpgsign=false", *arguments], check=True, capture_output=True, text=True).stdout.strip()

    def edit(self, name, old, new):
        sample.edit(self.root, name, old, new)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "changed " + name)
        self.head = self.git("rev-parse", "HEAD")

    def job(self, block=None, **options):
        controller = execution.ExecutionController(self.root, manifest(block), self.state, runner_argv=[sys.executable, "-c", "pass"],
                                                   allow_execution=True, **options)
        selection = {"schema_version": 3, "manifest_sha256": controller.plan["manifest_sha256"], "retain_percent": 50,
                     "locked": [], "excluded": []}
        self.jobs += 1
        with patch.object(controller, "_launch"):
            job = controller.submit(selection, "product-%d" % self.jobs)
        directory = self.state / "jobs" / job["job_id"]
        return json.loads((directory / "config.json").read_text()), directory

    def events(self, directory):
        return [(event.get("phase"), event.get("codes")) for event in json.loads((directory / "public.json").read_text())["events"]]

    def noisy(self):
        """Make the original a film that does not render the same twice: noise in the picture of scene b
        (product_sample.noisy), the frames 24 to 47 of the film."""
        sample.noisy(self.root)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a noisy scene")
        self.head = self.git("rev-parse", "HEAD")

    def frozen(self, block=None):
        """A job whose reference is captured: (config, directory, the capture's result)."""
        config, directory = self.job(block)
        self.assertEqual(invoke(config, "create_workspace")["outcome"], "created")
        return config, directory, invoke(config, "capture_product_reference")


class ReferenceTests(ProductJob):
    def test_the_freeze_of_a_product_job_is_three_steps_and_the_reference_is_two_renders_of_the_original(self):
        config, directory = self.job()
        self.assertEqual(freeze.order(config), ("create_workspace", "capture_product_reference", "seal_contract"))
        for early in ("capture_product_reference", "seal_contract"):
            self.assertEqual(invoke(config, early), {"outcome": "blocked", "reason": "Run create_workspace first"})
        created = invoke(config, "create_workspace")
        self.assertEqual(created["freeze_steps"], ["create_workspace", "capture_product_reference", "seal_contract"])
        self.assertEqual(invoke(config, "seal_contract"), {"outcome": "blocked", "reason": "Run capture_product_reference first"})
        captured = invoke(config, "capture_product_reference")
        traced = product_trace.usable()[0]
        self.assertEqual({key: captured[key] for key in ("outcome", "match", "commands", "renders", "trace", "need_from")},
                         {"outcome": "captured", "match": "exact", "commands": 2, "renders": 2,
                          "trace": "strace" if traced else "none", "need_from": "trace" if traced else "tracked"})
        sealed = product.contract(directory)
        self.assertEqual((sealed["match"], sealed["block"], sealed["block_sha256"], sealed["original"]),
                         ("exact", config["product"], records.digest(config["product"]), {"commit": self.head}))
        # Each command has its reference: the digest of each output's fingerprint, its frames, sound and picture.
        film, small = sealed["commands"]["film"], sealed["commands"]["film-small"]
        self.assertEqual((film["tier"], small["tier"]), ("full", "probe"))
        first = product.fingerprints(directory, "film", 1)
        # ... and the bytes of each render's file: what a kept film is held to and a candidate's bytes are compared with.
        sums = [product.fingerprints(directory, "film", number)["files"][FILM]["sha256"] for number in (1, 2)]
        self.assertEqual(film["reference"]["outputs"], {FILM: {
            "digest": first["outputs"][FILM]["digest"], "frames": 2 * sample.SCENE, "audio_units": film["reference"]["audio_units"],
            "picture": "64x32", "bytes": first["files"][FILM]["bytes"], "sha256": sums, "bytes_equal": True}})
        self.assertEqual(product._sums(directory, "film", film["reference"]), [{FILM: digest} for digest in sums])
        # (A contract that was sealed without them: the renders' records say the same.)
        older = {**film["reference"], "outputs": {FILM: {key: value for key, value in film["reference"]["outputs"][FILM].items()
                                                         if key != "sha256"}}}
        self.assertEqual(product._sums(directory, "film", older), [{FILM: digest} for digest in sums])
        self.assertEqual((film["reference"]["renders"], film["reference"]["frames"], film["reference"]["picture"],
                          small["reference"]["picture"], film["reference"]["cpus"]), (2, 2 * sample.SCENE, "64x32", "32x16", 1))
        self.assertGreater(film["reference"]["audio_units"], 0)
        self.assertGreater(film["reference"]["seconds"], 0)
        self.assertEqual(product_video.check(first["outputs"][FILM])["digest"],
                         product.fingerprints(directory, "film", 2)["outputs"][FILM]["digest"])
        # Where it was rendered, with the instruction sets of its processor, and what decoded it.
        # ... the decoder by its release and by what it was built of: another one's fingerprints are not compared.
        self.assertEqual((sealed["node"], sealed["tools"]),
                         (runs.here(), {key: product_video.tools()[key] for key in ("version", "build")}))
        self.assertEqual(sealed["node"]["flags"], check_executor.cpu_flags())
        # The media of both renders is kept with the job, and nothing of a batch's own directory is left.
        kept = directory / "product" / "reference"
        for number in (1, 2):
            self.assertTrue((product.render_directory(directory, "film", number) / FILM).is_file())
            self.assertTrue((product.render_directory(directory, "film-small", number) / SMALL).is_file())
        self.assertEqual([path.name for path in kept.iterdir() if path.name.startswith(".")], [])
        self.assertEqual(sorted(json.loads((kept / "tree.json").read_text())), ["compiled", "products"])
        # The job's ledger has the capture, and its events say what was found.
        self.assertEqual([item["kind"] for item in ledger.index(read_state(config).history)], ["product_reference"])
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_kept", "product_match_exact"]))
        if not traced:
            self.assertEqual(sealed["need"], sorted([*sample.USED, *sample.UNUSED]))  # nothing was traced: every tracked file
            self.assertEqual(sealed["need_wide"], sealed["need"])
            self.assertFalse((directory / "product" / "graph.json").exists())
            return
        # A traced reference: the files the renders read, the probe's graph, its segments and the units.
        self.assertEqual(sealed["need"], sorted(sample.USED))
        # The wide set holds the narrow one, and what else stands in a directory a step of the render listed.
        self.assertTrue(set(sealed["need"]) <= set(sealed["need_wide"]) <= {*sample.USED, *sample.UNUSED}, sealed["need_wide"])
        self.assertEqual(captured["need"], len(sample.USED))
        graph = json.loads((directory / "product" / "graph.json").read_text())
        self.assertEqual((graph["command"], bool(graph["steps"])), ("film-small", True))
        segments = json.loads((directory / "product" / "segments.json").read_text())
        self.assertEqual({row["path"]: (row["output"], row["frames"]) for row in segments if row["frames"]},
                         {"out/a.mp4": (SMALL, [0, sample.SCENE - 1]), "out/b.mp4": (SMALL, [sample.SCENE, 2 * sample.SCENE - 1])})
        self.assertEqual(sorted(film["reference"]["intermediates"]), SEGMENTS)
        self.assertEqual((film["reference"]["segments"], captured["segments"]), (len(segments), 2 * len(segments)))
        # The units are cut of the wide set, each file in one of them, and a unit names those of its files that
        # the narrow set does not hold: a first candidate tried again with the wide set has its units already.
        units = json.loads((directory / "product" / "units.json").read_text())
        self.assertEqual(sorted(name for unit in units for name in unit["files"]), sealed["need_wide"])
        self.assertEqual(sorted(name for unit in units for name in unit["wide"]),
                         sorted(set(sealed["need_wide"]) - set(sealed["need"])))
        self.assertGreater(len(sealed["need_wide"]), len(sealed["need"]))  # the sample: a script's neighbour, never read
        # A unit's size is by the one ruler a product job's size is said by: every text file of it, a launcher and
        # a script as a source (the plan's measure counts some kinds of files as nothing). Both the whole and what
        # only the wide set holds, so that a job that started from the narrow set finds its own figure.
        from nanolize import product_result
        counted = product_result.counted(self.root, sealed["need_wide"])
        self.assertTrue(all(type(tokens) is int and tokens > 0 for tokens in counted.values()), counted)
        self.assertEqual([(unit["tokens"], unit["wide_tokens"]) for unit in units],
                         [(sum(counted[name] for name in unit["files"]), sum(counted[name] for name in unit["wide"])) for unit in units])
        self.assertEqual(sum(unit["tokens"] - unit["wide_tokens"] for unit in units), sum(counted[name] for name in sealed["need"]))
        # A file that was not counted: the unit's size is not known, and is not said as less.
        # The units are cut from the graphs of both declared commands together (the graph on record is the probe's).
        self.assertEqual(json.loads((directory / "product" / "graph.json").read_text()),
                         {**json.loads((directory / "product" / "reference" / "film-small" / "graph.json").read_text()),
                          "command": "film-small"})
        graph = product_trace.combine([json.loads((directory / "product" / "reference" / name / "graph.json").read_text())
                                       for name in ("film-small", "film")])
        plan = execution._read(directory / "plan.json")
        with patch.object(product_result, "counted", side_effect=lambda root, files: {
                name: None if name == "render.sh" else 7 for name in files}):
            unknown = product._units(graph, sealed["need"], sealed["need_wide"], self.root, plan)
        self.assertEqual({unit["tokens"] for unit in unknown if "render.sh" in unit["files"]}, {None})
        self.assertTrue(all(unit["tokens"] == 7 * len(unit["files"]) for unit in unknown if "render.sh" not in unit["files"]))
        # A unit over what one author's scope holds is split into parts, as the generated manifest splits it: by
        # the plan's count of a file (the cut), and each part sized by the product's ruler like every unit.
        from nanolize import product_manifest, scopes
        real, asked = product_manifest.units, []

        def cut(graph, need, tokens=None, narrow=None, limit=None, root=None):
            asked.append((tokens, limit, root))
            return real(graph, need, tokens, narrow, limit, root)

        with patch.object(product_manifest, "units", side_effect=cut):
            self.assertEqual(product._units(graph, sealed["need"], sealed["need_wide"], self.root, plan), units)
        inventory = {name: entry["tokens"] for name, entry in plan["size_measurement"]["inventory"].items()}
        self.assertEqual(asked, [(inventory, scopes.MAX_TOKENS, self.root)])
        self.assertFalse([unit for unit in units if "part_of" in unit])  # the sample: no unit is that large
        with patch.object(scopes, "MAX_TOKENS", 100):  # the unit of the score's two files is over that
            parts = product._units(graph, sealed["need"], sealed["need_wide"], self.root, plan)
        self.assertTrue([unit for unit in parts if "part_of" in unit], parts)
        self.assertEqual(sorted(name for unit in parts for name in unit["files"]), sealed["need_wide"])
        self.assertEqual([unit["tokens"] for unit in parts], [sum(counted[name] for name in unit["files"]) for unit in parts])
        self.assertEqual(sorted(first["intermediates"]), SEGMENTS)
        self.assertTrue((product.render_directory(directory, "film", 2) / "out" / "a.mp4").is_file())

    def test_what_the_film_is_held_to_is_sealed_with_the_contract(self):
        # A block that names no accept asks for a visual acceptance; the record says what was asked and the mode the
        # job holds its film in, and it goes with the contract's match (product_contract.acceptance reads it or raises).
        _, directory, captured = self.frozen()
        sealed = product.contract(directory)
        self.assertEqual(captured["outcome"], "captured")
        self.assertEqual(sorted(sealed["acceptance"]), ["asked", "at", "bounds", "mode", "why"])
        self.assertEqual(sealed["acceptance"]["asked"], "visual")
        self.assertEqual(product_contract.acceptance(sealed), sealed["acceptance"])
        self.assertEqual(product_contract.mode(sealed) == "visual", sealed["match"] == "visual")
        # One that asks for equal frames is held to them, and nothing says why: it is what was asked.
        exact = {**json.loads(sample.PRODUCT.read_text()), "accept": "exact"}
        config, directory, captured = self.frozen(exact)
        sealed = product.contract(directory)
        self.assertEqual((captured["match"], config["product"]["accept"], sealed["block"]["accept"]), ("exact", "exact", "exact"))
        self.assertEqual(sealed["acceptance"], {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None})
        # The record is bound by the seal with the rest of the contract.
        self.assertEqual(invoke(config, "seal_contract")["outcome"], "done")
        self.assertEqual(product_contract.acceptance(product.contract(directory)), sealed["acceptance"])

    def test_the_contract_keeps_a_narrow_and_a_wide_need_set(self):
        tracked = sorted([*sample.USED, *sample.UNUSED])
        graph = {"steps": [], "read": ["render.sh"]}

        def ladder(graph, tracked, listings=True):
            return ["render.sh", "tools/score.py", *(["tools/preview.py"] if listings else [])]

        with patch.object(product_trace, "need", ladder):
            self.assertEqual(product._need([graph, graph], self.root),
                             (["render.sh", "tools/score.py"], ["render.sh", "tools/preview.py", "tools/score.py"], "trace"))
        # A command that was not traced: nothing says what it used, and both sets are every tracked file.
        with patch.object(product_trace, "need", ladder):
            self.assertEqual(product._need([graph, None], self.root), (tracked, tracked, "tracked"))
            self.assertEqual(product._need([], self.root), (tracked, tracked, "tracked"))

    def test_the_seal_binds_the_reference_and_exports_the_contract_without_the_media(self):
        config, directory, captured = self.frozen()
        self.assertEqual(captured["outcome"], "captured", (captured, product.contract(directory).get("found")))
        sealed = invoke(config, "seal_contract")
        self.assertEqual({key: sealed[key] for key in ("outcome", "bundle", "match", "commands", "protected_files")},
                         {"outcome": "done", "bundle": "exported", "match": "exact", "commands": 2, "protected_files": 0})
        checkpoint = execution._read(directory / "checkpoint.json")
        bound = {str(Path(name).relative_to(directory)) for name in checkpoint["frozen_hashes"]}
        self.assertTrue({"plan.json", "execution-readiness.json", "rewrite-state.json", "bundle-receipt.json",
                         "verification-bundle.json", "product/contract.json", "product/reference/tree.json",
                         "product/reference/film/1/fingerprints.json", "product/reference/film/2/fingerprints.json",
                         "product/reference/film-small/1/fingerprints.json"} <= bound, sorted(bound))
        self.assertFalse([name for name in bound if name.endswith((".mp4", ".wav"))])
        self.assertTrue((directory / "authoring" / ".nanolize-rewrite" / "contract.json").is_file())
        self.assertEqual(execution._read(directory / "rewrite-state.json")["protected_files"], [])
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["contract_sealed"]))
        # The checkpoint of a product job is validated by what the seal froze: no baseline of checks is read.
        self.assertEqual(execution._validate_checkpoint(config)["phase"], "frozen")
        self.assertFalse((directory / "baseline-result.json").exists())
        # The bundle: the contract's digests and its environment; no frame of a fingerprint, no path of this machine.
        receipt = execution._read(directory / "bundle-receipt.json")
        self.assertEqual((receipt["status"], receipt["baseline_id"], receipt["verifier_revision"]),
                         ("exported", None, verification_bundle.PRODUCT_REVISION))
        bundle = execution._read(directory / "verification-bundle.json")
        self.assertEqual((bundle["operation"], bundle["integrity"]["digest"], bundle["original_commit"]),
                         ("product_bundle", receipt["bundle_sha256"], self.head))
        contract = product.contract(directory)
        self.assertEqual(bundle["product"]["commands"]["film"]["outputs"][FILM]["digest"],
                         contract["commands"]["film"]["reference"]["outputs"][FILM]["digest"])
        self.assertEqual((bundle["product"]["match"], bundle["product"]["environment"]["node"], bundle["product"]["need"]["files"]),
                         ("exact", contract["node"], len(contract["need"])))
        text = json.dumps(bundle)
        self.assertNotIn(str(self.base), text)
        self.assertNotIn('"units"', text)
        # Nothing of the freeze runs again, and the reference cannot be changed under the seal.
        for name in ("capture_product_reference", "seal_contract", "create_workspace"):
            self.assertEqual(invoke(config, name)["reason"], "The job's contract is already frozen")
        changed = product.render_directory(directory, "film", 1) / product.FINGERPRINTS
        kept = changed.read_bytes()
        changed.write_text("{}")
        with self.assertRaisesRegex(execution.CheckpointInvalid, "Frozen evidence or checkpoint artifacts changed"):
            execution._validate_checkpoint(config)
        with self.assertRaisesRegex(execution.CheckpointInvalid, "Frozen evidence or checkpoint artifacts changed"):
            product.validate(directory, checkpoint)  # by itself too, whoever looked at the checkpoint's files before it
        changed.write_bytes(kept)
        execution._validate_checkpoint(config)
        product.validate(directory, checkpoint)
        # ... nor replaced by a contract the checkpoint did not bind, nor joined by a record it did not seal.
        with self.assertRaisesRegex(execution.CheckpointInvalid, "does not bind its product contract"):
            product.validate(directory, {**checkpoint, "frozen_hashes": {
                name: digest for name, digest in checkpoint["frozen_hashes"].items() if not name.endswith("product/contract.json")}})
        extra = product.render_directory(directory, "film", 3) / product.FINGERPRINTS
        extra.parent.mkdir()
        extra.write_text("{}")
        with self.assertRaisesRegex(execution.CheckpointInvalid, "is not the one the checkpoint sealed: product/reference/film/3/"):
            execution._validate_checkpoint(config)

    def test_the_tools_of_the_ordinary_freeze_and_verification_are_no_tools_of_a_product_job(self):
        config, directory = self.job()
        invoke(config, "create_workspace")
        tools_of_checks = sorted(product_contract.NOT_OF_PRODUCT)
        self.assertIn("capture_baseline", tools_of_checks)
        for name in tools_of_checks:
            self.assertEqual(invoke(config, name), {"outcome": "blocked", "reason": product_contract.tool_refusal(config, name)})
        invoke(config, "capture_product_reference")
        invoke(config, "seal_contract")
        for name in tools_of_checks:  # after the seal as before it
            self.assertEqual(invoke(config, name)["outcome"], "blocked")
        self.assertFalse((directory / "baseline-result.json").exists())

    def test_a_command_that_does_not_render_on_the_original_leaves_no_reference_and_the_seal_is_refused(self):
        block = json.loads(sample.PRODUCT.read_text())
        block["commands"][1]["argv"] = ["sh", "-c", "echo broken >&2; exit 3"]
        config, directory, captured = self.frozen(block)
        # It is the original's own failure: asking again gives the same (``again``).
        self.assertEqual({key: captured[key] for key in ("outcome", "problems", "commands", "referenced", "again")},
                         {"outcome": "failed", "problems": ["render_failed"], "commands": 2, "referenced": 0, "again": False})
        self.assertNotIn("said", captured)
        sealed = product.contract(directory)
        self.assertEqual((sealed["match"], sealed["problems"], [entry["reference"] for entry in sealed["commands"].values()]),
                         (None, ["render_failed"], [{}, {}]))
        # The owner's record has the last lines of the run that did not pass.
        self.assertIn({"render": "1", "command": "film", "status": "failed", "output": {"stderr": "broken\n"}}, sealed["found"])
        self.assertEqual(list((directory / "product" / "reference").iterdir()), [])  # no media of a render that is no reference
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_unusable"]))
        refused = invoke(config, "seal_contract")
        self.assertEqual(refused["outcome"], "blocked")
        self.assertRegex(refused["reason"], "^The product has no reference a candidate can be held to: .*film.*render_failed.*"
                                            "capture_product_reference again before the seal$")
        self.assertFalse(execution._has_checkpoint(directory))
        self.assertIsNotNone(product.usable(sealed))
        self.assertEqual(product.usable(None), "the product was not rendered on the original yet")
        # Every command that is delivered needs its reference; the quick one alone may lack it.
        some = {"match": "exact", "commands": {"film": {"tier": "full", "reference": {}},
                                               "film-small": {"tier": "probe", "reference": {"renders": 2}}}}
        self.assertRegex(product.usable(some), "no reference for film ")
        some["commands"]["film"], some["commands"]["film-small"] = some["commands"]["film-small"], some["commands"]["film"]
        self.assertRegex(product.usable(some), "no reference for film-small ")  # the full one is now ``film-small``'s entry
        self.assertIsNone(product.usable({"match": "exact", "commands": {"film": {"tier": "full", "reference": {"renders": 2}},
                                                                         "film-small": {"tier": "probe", "reference": {}}}}))

    def test_a_batch_that_could_not_decode_what_it_rendered_or_had_no_sandbox_leaves_no_reference(self):
        for reason, detail in (("product_tool_missing", "ffprobe was not found: put it on PATH or name it with NANOLIZE_FFPROBE"),
                               ("sandbox_missing", "No usable sandbox program (bwrap) is on the PATH of the process that renders")):
            def nothing(root, block, entries, deadline, **more):
                return {"node": runs.here(), "tools": None, "seconds": 0.0, "reason": reason, "detail": detail, "renders": {}}

            with self.subTest(reason=reason), patch.object(runs, "send", side_effect=nothing) as sent:
                config, directory, captured = self.frozen()
                self.assertEqual((captured["outcome"], captured["problems"], captured["referenced"], sent.call_count),
                                 ("failed", [reason], 0, 1))  # no second batch after a first that rendered nothing
                sealed = product.contract(directory)
                self.assertEqual((sealed["match"], sealed["found"], sealed["tools"]),
                                 (None, [{"status": reason, "detail": detail}], None))
                self.assertEqual(invoke(config, "seal_contract")["outcome"], "blocked")

    def test_of_a_hidden_commands_run_the_owners_record_and_the_answer_keep_no_word(self):
        # At every width but the declared ones the render says its command line and fails; the block's space
        # draws its hidden values among those widths.
        self.edit("render.sh", "W=${1:-64}; H=$((W / 2))\n",
                  'W=${1:-64}; H=$((W / 2))\nif [ "$W" != 32 ] && [ "$W" != 64 ]; then '
                  'echo "render.sh: no film of width $W" >&2; exit 3; fi\n')
        block = {**json.loads(sample.PRODUCT.read_text()),
                 "space": {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                           "range": {"from": 16, "to": 256, "step": 16}, "cpus": 1, "timeout": 120}}
        config, directory, captured = self.frozen(block)
        self.assertEqual((captured["outcome"], captured["problems"]), ("failed", ["render_failed"]))
        found = product.contract(directory)["found"]
        hidden = [entry for entry in found if str(entry.get("command", "")).startswith("hidden-")]
        self.assertTrue(hidden and all(entry["status"] == "failed" for entry in hidden), found)
        # What such a run printed holds the drawn value (its command line): it is kept in no record and no answer.
        self.assertFalse([entry for entry in hidden if "output" in entry or "said" in entry], hidden)
        self.assertNotIn("no film of width", json.dumps([found, captured]))
        # A declared command's last lines are the owner's, as before.
        self.edit("render.sh", '"$W" != 32 ] && [ "$W" != 64 ]', '"$W" != 32 ]')
        config, directory, captured = self.frozen(block)
        declared = [entry for entry in product.contract(directory)["found"] if entry.get("command") == "film"]
        self.assertEqual({entry["output"]["stderr"] for entry in declared}, {"render.sh: no film of width 64\n"})

    def test_a_capture_removes_what_an_earlier_capture_of_the_job_left_before_it_writes(self):
        config, directory, captured = self.frozen()
        self.assertEqual(captured["outcome"], "captured")
        home = directory / "product"
        # As an earlier capture in tolerance mode would have left them: a third render and the envelopes.
        stale = [home / "reference" / "film" / "3" / "fingerprints.json", home / "reference" / "envelopes.json",
                 home / "reference" / "trailer" / "1" / "out" / "trailer.mp4"]
        for path in stale:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}")
        self.assertEqual(invoke(config, "capture_product_reference")["outcome"], "captured")
        self.assertFalse([path for path in stale if path.exists()])
        self.assertEqual(sorted(path.name for path in (home / "reference").iterdir()), ["film", "film-small", "tree.json"])
        self.assertEqual(sorted(path.name for path in (home / "reference" / "film").iterdir()), ["1", "2", "graph.json", "segments.json"])
        self.assertTrue(all((home / name).is_file() for name in ("graph.json", "segments.json", "units.json")) or
                        product.contract(directory)["trace"] != "strace")
        # A capture that gives no reference after one that gave one leaves nothing of the first beside its contract.
        def nothing(root, block, entries, deadline, **more):
            return {"node": runs.here(), "tools": None, "seconds": 0.0, "reason": "product_tool_missing", "detail": "no decoder",
                    "renders": {}}

        with patch.object(runs, "send", side_effect=nothing):
            self.assertEqual(invoke(config, "capture_product_reference")["outcome"], "failed")
        self.assertEqual(sorted(path.relative_to(home).as_posix() for path in home.rglob("*") if path.is_file()), ["contract.json"])
        self.assertIsNone(product.contract(directory)["match"])

    def test_a_film_the_fingerprint_does_not_hold_is_named_as_that_with_the_decoders_sentence(self):
        block = json.loads(sample.PRODUCT.read_text())
        # The film's command writes one picture at the film's path: it was made, and it is no film a fingerprint holds.
        block["commands"][1]["argv"] = ["sh", "-c", "mkdir -p out && ${FFMPEG:-ffmpeg} -nostdin -v error -y -f lavfi "
                                        "-i color=c=red:s=64x32 -frames:v 1 -c:v png -f image2 out/film-64.mp4"]
        config, directory, captured = self.frozen(block)
        self.assertEqual((captured["outcome"], captured["problems"], captured["again"]), ("failed", ["product_not_decodable"], False))
        (sentence,) = captured["said"]
        self.assertRegex(sentence, "film-64.mp4 is a still picture")
        entry = next(entry for entry in product.contract(directory)["found"] if entry["command"] == "film")
        self.assertEqual((entry["status"], entry["missing"], entry["said"]), ("output_missing", ["not_decodable"], [sentence]))
        self.assertRegex(invoke(config, "seal_contract")["reason"], "product_not_decodable")

    def test_a_capture_that_the_machine_did_not_finish_says_that_and_not_that_the_original_failed(self):
        real = runs.send

        def later(change):
            """A sending whose second batch is answered by ``change`` (the real answer, or None for none at all)."""
            def send(root, block, renders, deadline, **more):
                answer = real(root, block, renders, deadline, **more)
                return change(answer) if renders[0]["name"] == "2" else answer
            return send

        def timed_out(answer):
            answer["renders"]["2"]["commands"]["film"].update(status="timed_out", reason="budget_exhausted", outputs={})
            return answer

        def not_started(answer):
            answer["renders"]["2"]["commands"]["film"].update(status="failed", reason="verifier_failed", outputs={})
            return answer

        def not_read(answer):
            answer["renders"]["2"]["commands"]["film"].update(status="output_missing", outputs={},
                                                              missing=[{"path": FILM, "why": "not_read_in_time"}])
            return answer

        for change, problem in (
                (lambda answer: {**answer, "reason": "other_node_kind", "renders": {}}, "other_node_kind"),
                (lambda answer: {**answer, "tools": {**answer["tools"], "build": "0" * 64}}, "decoder_changed"),
                (lambda answer: {**answer, "renders": {"2": {"reason": "export_unavailable", "export_error": "OSError: gone"}}},
                 "export_unavailable"),
                (timed_out, "budget_exhausted"), (not_started, "verifier_failed"), (not_read, "verifier_failed")):
            with self.subTest(problem=problem), patch.object(runs, "send", side_effect=later(change)):
                config, directory, captured = self.frozen()
                # Nothing is said of the original: the capture is to be asked again, and the seal's refusal names why.
                self.assertEqual((captured["outcome"], captured["problems"], captured["again"]), ("failed", [problem], True))
                self.assertIn(problem, product.MACHINE)
                self.assertRegex(invoke(config, "seal_contract")["reason"], r"\(%s\)" % problem)
        self.assertTrue(set(product.MACHINE) < set(product.PROBLEMS))
        # A build step that did not pass is the original's, and its last lines are the owner's to read.
        def no_build(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            build = {"status": "failed", "step": 1, "exit_code": 2, "seconds": 0.1, "steps": [], "where": [],
                     "output_tail": {"stdout": "", "stderr": "cc: fatal error: no input files\n"}}
            answer["renders"]["1"]["build"] = build
            for record in answer["renders"]["1"]["commands"].values():
                record.update(status="build_failed", outputs={}, build={"status": "failed", "where": []})
            return answer

        with patch.object(runs, "send", side_effect=no_build):
            config, directory, captured = self.frozen()
        self.assertEqual((captured["problems"], captured["again"]), (["render_failed"], False))
        entry = product.contract(directory)["found"][0]
        self.assertEqual((entry["status"], entry["build"]), ("build_failed", {
            "status": "failed", "step": 1, "exit_code": 2, "output": {"stderr": "cc: fatal error: no input files\n"}}))

    def test_a_reference_of_another_block_or_commit_than_the_jobs_is_not_sealed(self):
        config, directory, _ = self.frozen()
        path = directory / "product" / "contract.json"
        sealed = execution._read(path)
        for changed in ({"block_sha256": "0" * 64}, {"original": {"commit": "0" * 40}}):
            execution._save(path, {**sealed, **changed})
            self.assertRegex(invoke(config, "seal_contract")["reason"], "of another block or of another commit")
        execution._save(path, sealed)
        self.assertEqual(invoke(config, "seal_contract")["outcome"], "done")


class BuildStepTests(ProductJob):
    """A block whose build is a step of its own: the command only starts what the build compiled."""

    def test_the_sources_a_build_step_read_are_needed_and_are_cut_into_the_units_of_the_programs_it_made(self):
        files, step, _ = render_tests.separate_build()
        for name, text in files.items():
            (self.root / name).write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a build of its own")
        self.head = self.git("rev-parse", "HEAD")
        block = {**json.loads(sample.PRODUCT.read_text()), "build": [step]}
        real = manifest

        def with_the_build_script(block=None, **more):
            made = real(block, **more)
            next(entry for entry in made["capabilities"] if entry["id"] == "unit-driver")["paths"].append("build.sh")
            return made

        with patch(__name__ + ".manifest", side_effect=with_the_build_script):
            config, directory, captured = self.frozen(block)
        self.assertEqual(captured["outcome"], "captured", (captured, product.contract(directory).get("found")))
        sealed = product.contract(directory)
        if sealed["trace"] != "strace":
            self.skipTest("no trace of a build step where this test runs (no tracer, or a trace module that reads one log alone)")
        # What the build read is needed as what the commands read is: the sources of the programs, which no
        # command reads; what neither read is not.
        self.assertTrue({"src/scene_a.c", "src/scene_b.c", "src/common.h", "tools/score.py", "render.sh"} <= set(sealed["need"]),
                        sealed["need"])
        self.assertFalse({"src/unused_backend.c", "docs/README.md"} & set(sealed["need"]), sealed["need"])
        # The units are the programs': a scene's source is the unit's whose program the build made of it, and
        # not the driver's with everything else.
        units = json.loads((directory / "product" / "units.json").read_text())
        of = {name: unit for unit in units for name in unit["files"]}
        self.assertIn("build/scene_a", of["src/scene_a.c"]["programs"], units)
        self.assertIn("build/scene_b", of["src/scene_b.c"]["programs"], units)
        self.assertNotEqual(of["src/scene_a.c"]["id"], of["render.sh"]["id"])
        self.assertNotEqual(of["src/scene_a.c"]["id"], of["src/scene_b.c"]["id"])
        # The graph on record is one graph of the build and the probe, and the segments are found as before.
        graph = json.loads((directory / "product" / "graph.json").read_text())
        self.assertTrue({"build/scene_a", "build/scene_b"} <= set(graph["made"]), sorted(graph["made"]))
        self.assertEqual(sorted(sealed["commands"]["film"]["reference"]["intermediates"]), SEGMENTS)


class SeveralFilmsTests(ProductJob):
    """A block whose commands are different films: the second has a script and a scene program of its own."""

    def test_the_units_on_record_are_cut_from_the_graphs_of_every_declared_command_together(self):
        scene = (self.root / "src" / "scene_a.c").read_text()
        self.assertEqual(scene.count("0.2 * sin(t)"), 1)
        (self.root / "src" / "scene_c.c").write_text(scene.replace("0.2 * sin(t)", "0.4 * sin(t)"))
        (self.root / "other.sh").write_text(
            '#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nFFMPEG=${FFMPEG:-ffmpeg}\nmkdir -p build out\n'
            'cc -O2 -o build/scene_c src/scene_c.c -lm\n'
            './build/scene_c 64 32 0 24 | "$FFMPEG" -nostdin -v error -y -f rawvideo -pix_fmt rgb24 -s 64x32 -framerate 24 '
            '-i pipe:0 -sws_flags accurate_rnd+bitexact -c:v libx264 -preset medium -threads 1 -crf 15 -pix_fmt yuv420p '
            'out/other-64.mp4\n')
        (self.root / "other.sh").chmod(0o755)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a second film")
        self.head = self.git("rev-parse", "HEAD")
        sampled = json.loads(sample.PRODUCT.read_text())
        block = {**sampled, "commands": [*sampled["commands"], {"id": "other", "tier": "full", "argv": ["./other.sh"],
                                                                "outputs": ["out/other-64.mp4"], "cpus": 1, "gpus": 0,
                                                                "timeout": 120}]}
        real = manifest

        def with_the_second_film(block=None, **more):
            made = real(block, **more)
            next(entry for entry in made["capabilities"] if entry["id"] == "unit-driver")["paths"].append("other.sh")
            next(entry for entry in made["capabilities"] if entry["id"] == "unit-scenes")["paths"].append("src/scene_c.c")
            return made

        with patch(__name__ + ".manifest", side_effect=with_the_second_film):
            config, directory, captured = self.frozen(block)
        self.assertEqual(captured["outcome"], "captured", (captured, product.contract(directory).get("found")))
        sealed = product.contract(directory)
        if sealed["trace"] != "strace":
            self.skipTest("no trace where this test runs")
        # What the second film's render read is needed, as the need set is of every command's graph ...
        self.assertTrue({"other.sh", "src/scene_c.c", "render.sh", "src/scene_a.c"} <= set(sealed["need"]), sealed["need"])
        # ... and the units are cut from all the graphs together: the second film's scene is the unit's whose
        # program its own command built, and no file of the launcher's or of another scene's unit. By the graph of
        # the command that is compared while the job works, which never read it, it would be nobody's program.
        units = json.loads((directory / "product" / "units.json").read_text())
        of = {name: unit for unit in units for name in unit["files"]}
        self.assertIn("build/scene_c", of["src/scene_c.c"]["programs"], units)
        self.assertEqual(len({of[name]["id"] for name in ("src/scene_a.c", "src/scene_b.c", "src/scene_c.c")}), 3, units)
        self.assertNotEqual(of["src/scene_c.c"]["id"], of["other.sh"]["id"])
        self.assertEqual(sorted(name for unit in units for name in unit["files"]), sorted(sealed["need_wide"]))
        # The graph and the segments on record stay the probe's own (a replay is a command's): nothing of the
        # second film is in them.
        graph = json.loads((directory / "product" / "graph.json").read_text())
        self.assertEqual((graph["command"], "build/scene_c" in graph["made"], "offsets" in graph), ("film-small", False, False))
        self.assertEqual(json.loads((directory / "product" / "segments.json").read_text()),
                         json.loads((directory / "product" / "reference" / "film-small" / "segments.json").read_text()))


class ToleranceTests(ProductJob):
    def test_an_original_whose_own_renders_differ_in_content_is_rendered_a_third_time_and_compared_within_them(self):
        self.noisy()
        sent = []
        real = runs.send

        def send(root, block, renders, deadline, **more):
            sent.append((renders, more))
            return real(root, block, renders, deadline, **more)

        with patch.object(runs, "send", side_effect=send):
            config, directory, captured = self.frozen()
        self.assertEqual({key: captured[key] for key in ("outcome", "match", "renders")},
                         {"outcome": "captured", "match": "tolerance", "renders": 3})
        # Each render is a batch of its own; the second and the third are held to the kind of node of the first,
        # and told the intermediate files the first one's trace found; the third measures the three.
        (first, none), (second, held), (third, more) = sent
        # Every batch is told what no command of a render may read, by the paths' real names: the job's state,
        # with the kept renders in it, and the original repository.
        for told in (none, held, more):
            self.assertTrue({str(self.state), str(self.root)} <= set(told["hide"]), told["hide"])
        self.assertEqual([[entry["name"] for entry in renders] for renders in (first, second, third)], [["1"], ["2"], ["3"]])
        sealed = product.contract(directory)
        self.assertEqual((none.get("kind"), held["kind"], more["kind"]), (None, sealed["node"], sealed["node"]))
        self.assertEqual((first[0].get("trace"), second[0].get("trace"), second[0]["look"], third[0]["look"]),
                         (True, None, second[0]["look"], second[0]["look"]))
        if sealed["trace"] == "strace":
            self.assertEqual(second[0]["look"]["film"], SEGMENTS)
        self.assertEqual([Path(path).relative_to(Path(path).parents[3]).as_posix() for path in more["envelopes"]["film:" + FILM]],
                         ["%d/film/%s" % (number, FILM) for number in (1, 2, 3)])  # the three renders' films, as the batches kept them
        self.assertEqual(sorted(more["envelopes"]), sorted([*("film:" + name for name in (FILM, *SEGMENTS)),
                                                            *("film-small:" + name for name in (SMALL, *SEGMENTS))]))
        film = sealed["commands"]["film"]["reference"]
        self.assertEqual((sealed["match"], film["renders"], len(film["outputs"][FILM]["digests"])), ("tolerance", 3, 3))
        self.assertGreater(len(set(film["outputs"][FILM]["digests"])), 1)
        self.assertEqual(film["outputs"][FILM]["digest"], film["outputs"][FILM]["digests"][0])
        self.assertFalse(film["outputs"][FILM]["bytes_equal"])
        envelopes = json.loads((directory / "product" / "reference" / "envelopes.json").read_text())
        self.assertEqual(film["outputs"][FILM]["envelope_sha256"], records.digest(envelopes["film:" + FILM]))
        self.assertEqual((envelopes["film:" + FILM]["kind"], envelopes["film:" + FILM]["renders"]), ("video-tolerance", 3))
        for number in (1, 2, 3):
            self.assertTrue((product.render_directory(directory, "film", number) / FILM).is_file())
        # How much the original's own renders differ, as numbers: the noisy scene's frames, and no sound.
        jitter = sealed["jitter"]
        self.assertEqual((jitter["renders"], jitter["audio_units_differing"]), (3, 0))
        self.assertGreaterEqual(jitter["frames_differing"], sample.SCENE)  # scene b, in a film and in its segment
        self.assertLess(jitter["frames_differing"], jitter["frames"])  # scene a is the same in every render
        self.assertGreater(jitter["largest_pixel_step"], 0)
        self.assertGreater(jitter["largest_block_mean"], 0)
        self.assertTrue(all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in jitter.values()), jitter)
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_kept", "product_match_tolerance"]))
        self.assertEqual(invoke(config, "seal_contract")["match"], "tolerance")
        bundle = execution._read(directory / "verification-bundle.json")["product"]
        self.assertEqual((bundle["jitter"], len(bundle["commands"]["film"]["outputs"][FILM]["digests"])), (jitter, 3))

    def test_an_envelope_that_cannot_be_measured_leaves_no_reference(self):
        self.noisy()
        for error, problem in ((ValueError("no envelope of these"), "envelope_unavailable"),
                               (product_tolerance.Unstable("the renders differ in a third stream"), "product_not_reproducible")):
            with self.subTest(problem=problem), patch.object(product_tolerance, "envelope", side_effect=error):
                config, directory, captured = self.frozen()
                self.assertEqual((captured["outcome"], captured["problems"]), ("failed", [problem]))
                self.assertEqual(invoke(config, "seal_contract")["outcome"], "blocked")

    def test_a_third_render_of_another_length_and_a_segment_the_second_render_lacks_give_no_reference(self):
        real = runs.send

        def segment_lost(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            if "2" in answer["renders"]:
                answer["renders"]["2"]["commands"]["film"]["intermediates"].pop("out/b.mp4", None)
            return answer

        # An original that renders one film, and whose second render leaves one segment less: the two are not the
        # same render of it, whatever the films are.
        with patch.object(runs, "send", side_effect=segment_lost):
            config, directory, captured = self.frozen()
        if product.contract(directory)["trace"] == "strace":  # segments are what a traced render found
            self.assertEqual((captured["outcome"], captured["problems"]), ("failed", ["product_not_reproducible"]))
            self.assertIn(("film", "out/b.mp4"), [(found["command"], found["path"]) for found in product.contract(directory)["found"]])

        def third_shorter(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            if "3" in answer["renders"]:
                found = answer["renders"]["3"]["commands"]["film"]["outputs"][FILM]
                stream = next(stream for stream in found["streams"] if stream.get("type") == "video")
                found["units"][str(stream["index"])].pop()  # the third render's film is one frame shorter
                stream["units"] -= 1
                found["digest"] = product_video.digest(found)
            return answer

        self.noisy()
        with patch.object(runs, "send", side_effect=third_shorter) as sent:
            config, directory, captured = self.frozen()
        # The three renders of an original that is held within a tolerance are of one structure: the third's too.
        self.assertEqual((captured["outcome"], captured["problems"], sent.call_count), ("failed", ["product_not_reproducible"], 3))
        self.assertIn(("film", FILM), [(found["command"], found["path"]) for found in product.contract(directory)["found"]])

    def test_renders_that_differ_in_structure_or_in_their_number_of_frames_cannot_be_held_within_a_tolerance(self):
        real = runs.send

        def shorter(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            if "2" in answer["renders"]:
                found = answer["renders"]["2"]["commands"]["film"]["outputs"][FILM]
                stream = next(stream for stream in found["streams"] if stream.get("type") == "video")
                found["units"][str(stream["index"])].pop()  # the second render's film is one frame shorter
                stream["units"] -= 1
                found["digest"] = product_video.digest(found)
            return answer

        with patch.object(runs, "send", side_effect=shorter) as sent:
            config, directory, captured = self.frozen()
        # Two batches, one a render, and no third: nothing measures what cannot be held within a tolerance.
        self.assertEqual((captured["outcome"], captured["problems"], sent.call_count), ("failed", ["product_not_reproducible"], 2))
        self.assertEqual([(found["command"], found["path"]) for found in product.contract(directory)["found"]], [("film", FILM)])
        # What can and what cannot: content alone, against other times and another container.
        config, directory, _ = self.frozen()
        film = product.fingerprints(directory, "film", 1)["outputs"][FILM]
        index = str(next(stream["index"] for stream in film["streams"] if stream.get("type") == "video"))

        def changed(change):
            other = copy.deepcopy(film)
            change(other)
            other["digest"] = product_video.digest(other)
            return other
        self.assertTrue(product._tolerable(film, changed(lambda other: other["units"][index][3].__setitem__(2, "0" * 64))))
        self.assertFalse(product._tolerable(film, changed(lambda other: other["units"][index][3].__setitem__(0, 999999))))
        self.assertFalse(product._tolerable(film, changed(lambda other: other["container"].__setitem__("duration", "9.000000"))))
        self.assertTrue(product._tolerable(film, film))
        # Two decoders' fingerprints are not compared: they are not "the same but for what was decoded".
        self.assertFalse(product._tolerable(film, changed(lambda other: other.__setitem__("decoder", "ffmpeg 0.0.1 build " + "0" * 12))))


class OrdinaryJobTests(unittest.TestCase):
    """Nothing changes for a job without a product."""
    git, write_runner, controller, selection, private, direct_job = (
        tools.JobToolTests.git, tools.JobToolTests.write_runner, tools.JobToolTests.controller, tools.JobToolTests.selection,
        tools.JobToolTests.private, tools.JobToolTests.direct_job)

    def setUp(self):
        tools.JobToolTests.setUp(self)

    def test_an_ordinary_job_has_its_own_freeze_and_none_of_the_products_tools(self):
        job_tools._load()
        controller = self.controller(strategy="controller", controller_policy={"runner_argv": [sys.executable, "-c", "pass"]})
        job, config = self.direct_job(controller, key="controller")
        self.assertFalse(product_contract.enabled(config))
        self.assertEqual((freeze.NEXT_ORDER, freeze._layout_order(config), freeze.order(config)[0], freeze.order(config)[-1]),
                         (("create_workspace", "capture_baseline", "design_leaf_tests", "seal_contract"), freeze.NEXT_ORDER,
                          "create_workspace", "seal_contract"))
        self.assertEqual(invoke(config, "capture_product_reference"),
                         {"outcome": "blocked", "reason": "Only a product job renders a product reference"})
        # A step of another kind of job's freeze is no step of this job's order, and says so.
        self.assertEqual(freeze._in_order("capture_product_reference")(read_state(config)),
                         "capture_product_reference is no step of this job's freeze (" + ", ".join(freeze.NEXT_ORDER) + ")")
        spec = job_tools.lookup("capture_product_reference")
        self.assertEqual((spec.stage, job_tools.offered(spec, config), job_tools.offered(spec, {"product": {"kind": "video"}})),
                         ("freeze", False, True))
        self.assertEqual(invoke(config, "create_workspace")["freeze_steps"][:2], ["create_workspace", "capture_baseline"])
        self.assertNotIn(invoke(config, "capture_baseline")["outcome"], ("blocked",))  # as it always ran


class BundleTests(unittest.TestCase):
    CONTRACT = {"block": {"kind": "video", "env": {"MODEL": "/data/models/film.bin"},
                          "build": [{"argv": ["make"], "timeout": 900, "env": {"CC": "gcc"}}],
                          "commands": [{"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], "gpus": 0,
                                        "timeout": 600, "env": {"SIZE": "384"}}]},
                "match": "exact", "original": {"commit": "a" * 40}, "node": {"machine": "x86_64", "flags": "f" * 64},
                "tools": {"version": "7.0.2"}, "trace": "strace", "need": ["render.sh", "src/a.c"], "need_from": "trace",
                "need_wide": ["render.sh", "src/a.c", "src/b.c"],
                "commands": {"film": {"tier": "full", "reference": {
                    "renders": 2, "segments": 3, "seconds": 9.5, "intermediates": {"out/a.mp4": "c" * 64},
                    "outputs": {"out/film.mp4": {"digest": "d" * 64, "frames": 48, "audio_units": 94, "picture": "64x32",
                                                 "bytes": 1000, "bytes_equal": True}}}},
                             "broken": {"tier": "probe", "reference": {}}}}

    def export(self, contract=None):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "bundle.json"
            receipt = verification_bundle.export_product_bundle({"root": directory, "manifest_sha256": "1" * 64},
                                                                contract or self.CONTRACT, output)
            return receipt, json.loads(output.read_text())

    def test_the_bundle_states_the_contract_and_of_an_environment_the_names_and_the_digests_of_the_values(self):
        receipt, bundle = self.export()
        self.assertEqual((receipt["status"], receipt["baseline_id"], receipt["withheld"], receipt["bundle_sha256"]),
                         ("exported", None, ["product.env values"], bundle["integrity"]["digest"]))
        stated = bundle["product"]
        self.assertEqual(stated["commands"], {"film": {"tier": "full", "renders": 2, "segments": 3, "outputs": {
            "out/film.mp4": {"digest": "d" * 64, "frames": 48, "audio_units": 94, "picture": "64x32", "bytes": 1000,
                             "bytes_equal": True}}}})  # a command without a reference is not in it
        self.assertEqual(stated["block"]["env"], {"MODEL": {"sha256": hashlib.sha256(b"/data/models/film.bin").hexdigest()}})
        self.assertEqual((sorted(stated["block"]["build"][0]["env"]), sorted(stated["block"]["commands"][0]["env"])), (["CC"], ["SIZE"]))
        self.assertEqual((stated["need"], stated["environment"]),
                         ({"files": 2, "sha256": records.digest(["render.sh", "src/a.c"]), "from": "trace", "wide_files": 3,
                           "wide_sha256": records.digest(["render.sh", "src/a.c", "src/b.c"])},
                          {"node": self.CONTRACT["node"], "tools": {"version": "7.0.2"}, "trace": "strace"}))
        self.assertNotIn("/data/models", json.dumps(bundle))
        self.assertNotIn("intermediates", json.dumps(bundle))

    def test_the_bundle_states_what_the_film_is_held_to(self):
        # A contract that was sealed without the record states none.
        self.assertNotIn("acceptance", self.export()[1]["product"])
        fallen = {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "no_pictures"}
        visual = {"asked": "visual", "mode": "visual", "bounds": 1, "at": "pictures", "why": None}
        for match, record in (("exact", fallen), ("visual", visual)):
            contract = {**copy.deepcopy(self.CONTRACT), "match": match, "acceptance": dict(record)}
            contract["block"]["accept"] = "visual"
            stated = self.export(contract)[1]["product"]
            self.assertEqual((stated["match"], stated["acceptance"], stated["block"]["accept"]), (match, record, "visual"))
        # A record that does not go with the contract's match, or that is none, is never stated: no bundle.
        for odd in ({**copy.deepcopy(self.CONTRACT), "acceptance": visual},
                    {**copy.deepcopy(self.CONTRACT), "acceptance": {**fallen, "why": None}},
                    {**copy.deepcopy(self.CONTRACT), "acceptance": "visual"}):
            with self.assertRaisesRegex(ValueError, "^acceptance: "):
                self.export(odd)

    def test_a_block_that_names_a_path_of_this_machine_in_a_command_has_no_bundle(self):
        contract = copy.deepcopy(self.CONTRACT)
        contract["block"]["commands"][0]["argv"] = ["/opt/render/render.sh"]
        with self.assertRaisesRegex(ValueError, "absolute path"):
            self.export(contract)

    def test_a_verification_of_checks_does_not_read_a_products_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "bundle.json"
            receipt = verification_bundle.export_product_bundle({"root": directory}, self.CONTRACT, output)
            with self.assertRaisesRegex(ValueError, "Unsupported verification bundle"):
                verification_bundle.verify_verification_bundle(directory, output, receipt["bundle_sha256"], allow_execution=True)


if __name__ == "__main__":
    unittest.main()
