# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The comparison of a candidate's renders with the reference of a product job (compare_product).

A sealed job of the sample film has candidates saved by hand. The sealed original renders
identically; a candidate that changes one scene is different from that scene's first frame on, in
that scene's segment alone, and the tool says so in counts and frame numbers; a candidate whose
build fails is not built and keeps the compiler's place; one whose render fails has failed; a
render of which nothing can be said (another kind of node, the batch's time, another decoder) is
not compared and is no failure of the candidate. In a job whose original does not render one film
a candidate is held within the original's own differences. The tests that render skip themselves
where the sample cannot be rendered.
"""
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import product_sample as sample
import test_product_reference as reference
from nanolize import check_sandbox, execution, job_tools, product_runs as runs
from nanolize.job_tools import invoke, ledger, product, read_state, tool

FILM, SMALL = reference.FILM, reference.SMALL
SCENE_B = ("sin(40.0 * r - 3.0 * t)", "sin(41.0 * r - 3.0 * t)")  # frames 24 to 47 of the film, and no other
BROKEN = ("double r = sqrt(u * u + v * v), a = atan2(v, u);", "double r = sqrt(u * u + v * v) +; double a = atan2(v, u);")


def save_candidate(ctx, files=None, removed=()):
    """What a saved candidate leaves behind, without an author: ``files`` ({path: text}) written into the
    job's worktree and ``removed`` taken out of it, committed, archived as the next candidate and sealed."""
    config, job_dir, checkpoint = ctx.config, ctx.job_dir, ctx.checkpoint
    for name, text in (files or {}).items():
        (ctx.worktree / name).parent.mkdir(parents=True, exist_ok=True)
        (ctx.worktree / name).write_text(text)
    for name in removed:
        (ctx.worktree / name).unlink()
    execution._commit(ctx.worktree)
    progress, attempt = execution._progress(config), checkpoint["attempt"] + 1
    record = ledger.archive(job_dir, progress, attempt, {"by": "author", "mode": "initial"},
                            execution._text_git(ctx.worktree, "rev-parse", "HEAD"))
    execution._checkpoint(config, "edited", checkpoint["frozen_hashes"], attempt, progress=progress)
    ctx.save("candidate", record)
    return {"outcome": "done", "candidate_id": record["id"]}


class Sealed(reference.ProductJob):
    def setUp(self):
        super().setUp()
        restore = patch.dict(job_tools.TOOLS)
        restore.start()
        self.addCleanup(restore.stop)
        tool("test_product_candidate", "rewrite", "Save files as the next candidate.",
             params={"files": {"type": "object"}, "removed": {"type": "array"}})(save_candidate)

    def sealed(self, block=None):
        config, directory, captured = self.frozen(block)
        self.assertEqual(captured["outcome"], "captured", (captured, product.contract(directory).get("found")))
        self.assertEqual(invoke(config, "seal_contract")["outcome"], "done")
        return config, directory

    def changed(self, name, old, new):
        text = (self.root / name).read_text()
        self.assertEqual(text.count(old), 1)
        return {name: text.replace(old, new)}

    def observation(self, config, artifact):
        state = read_state(config)
        return ledger.get(state.job_dir, state.history, artifact)


class IdenticalTests(Sealed):
    def test_the_sealed_original_renders_the_reference_and_the_observation_is_bound_to_the_candidate(self):
        config, directory = self.job()
        self.assertEqual(invoke(config, "compare_product"), {
            "outcome": "blocked", "reason": "A product is compared with the sealed reference (seal_contract first)"})
        invoke(config, "create_workspace")
        invoke(config, "capture_product_reference")
        invoke(config, "seal_contract")
        found = invoke(config, "compare_product")  # the probe, unless asked
        self.assertEqual({key: found[key] for key in ("outcome", "tier", "match")}, {"outcome": "identical", "tier": "probe", "match": "exact"})
        row, = found["commands"]
        self.assertEqual({key: row[key] for key in ("id", "tier", "status", "bytes_equal")},
                         {"id": "film-small", "tier": "probe", "status": "identical", "bytes_equal": True})
        self.assertGreater(row["seconds"], 0)
        # The observation: what acceptance reads of each command, and where it was rendered.
        observed = self.observation(config, found["artifact"])
        contract = product.contract(directory)
        self.assertEqual((observed["kind"], observed["tier"], observed["match"], observed["outcome"], observed["candidate"]),
                         ("product", "probe", "exact", "identical", None))
        self.assertEqual({key: observed["commands"][0][key] for key in ("id", "status", "frames", "audio_units", "picture")},
                         {"id": "film-small", "status": "identical", "frames": 2 * sample.SCENE,
                          "audio_units": contract["commands"]["film-small"]["reference"]["audio_units"], "picture": "32x16"})
        self.assertEqual((observed["node"], observed["tools"]), (contract["node"], contract["tools"]))
        self.assertEqual(execution._read(directory / "attempts" / "0" / "product.json"), observed)
        self.assertEqual([(event["phase"], event.get("codes")) for event in
                          json.loads((directory / "public.json").read_text())["events"]][-1], ("product_compare", ["product_identical"]))
        # The tier full renders every command that is delivered; named commands are rendered in the block's order.
        full = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["id"], row["status"]) for row in full["commands"]], [("film", "identical")])
        both = invoke(config, "compare_product", {"commands": ["film", "film-small"]})
        self.assertEqual([(row["id"], row["status"]) for row in both["commands"]], [("film-small", "identical"), ("film", "identical")])
        self.assertEqual(invoke(config, "compare_product", {"commands": ["trailer"]})["reason"], "The product has no command trailer")
        # Nothing was written into the candidate's worktree, and the three observations are the candidate's.
        self.assertEqual(execution._text_git(directory / "worktree", "status", "--porcelain"), "")
        kinds = [item["kind"] for item in ledger.index(read_state(config).history)]
        self.assertEqual(kinds.count("product"), 3)
        self.assertEqual(ledger.latest(read_state(config), "product")[0]["id"], both["artifact"])
        # A new candidate has no comparison yet: the observations stay with the code they were made of.
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *SCENE_B)})
        self.assertIsNone(ledger.latest(read_state(config), "product")[0])


class DifferentTests(Sealed):
    def test_a_candidate_that_changes_a_scene_is_different_from_that_scenes_first_frame_in_its_segment_alone(self):
        config, directory = self.sealed()
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *SCENE_B)})
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], found["match"]), ("different", "exact"))
        row, = found["commands"]
        segments = json.loads((directory / "product" / "reference" / "film" / "segments.json").read_text())
        scene_b = [segment["id"] for segment in segments if segment["path"] == "out/b.mp4"]
        self.assertEqual({key: row[key] for key in ("id", "status", "bytes_equal", "first", "frames_differing")},
                         {"id": "film", "status": "different", "bytes_equal": False, "first": sample.SCENE,
                          "frames_differing": sample.SCENE})
        if segments:  # a traced reference knows the film's segments
            self.assertEqual(row["segments"], scene_b)
        # What the tool answers holds counts, frame numbers and ids: no digest of anything.
        self.assertIsNone(re.search(r"[0-9a-f]{64}", json.dumps(found)))
        observed = self.observation(config, found["artifact"])
        difference = observed["commands"][0]["difference"]
        picture = next(entry for entry in difference["streams"] if entry["type"] == "video")
        self.assertEqual((difference["equal"], difference["structure"], difference["outputs"], picture["output"], picture["first"],
                          picture["units"], picture["equal"], picture["differs"]),
                         (False, [], [FILM], FILM, sample.SCENE, [2 * sample.SCENE, 2 * sample.SCENE], sample.SCENE,
                          [[sample.SCENE, 2 * sample.SCENE - 1]]))
        self.assertEqual({key: difference["magnitude"][key] for key in ("frames", "frames_differing", "first")},
                         {"frames": 2 * sample.SCENE, "frames_differing": sample.SCENE, "first": sample.SCENE})
        self.assertGreater(difference["magnitude"]["largest_step"], 0)
        self.assertIsNone(re.search(r"[0-9a-f]{64}", json.dumps(difference)))
        self.assertEqual(observed["candidate"], ledger.candidate(read_state(config)))
        # The probe of the same candidate is another film too, and its row stands beside the full one's.
        self.assertEqual(invoke(config, "compare_product")["commands"][0]["status"], "different")

    def test_a_candidate_whose_build_fails_is_not_built_and_one_whose_render_fails_has_failed(self):
        block = json.loads(sample.PRODUCT.read_text())
        block["build"] = [{"argv": ["sh", "-c", "mkdir -p build && cc -O2 -c -o build/check_b.o src/scene_b.c"], "timeout": 120}]
        config, directory = self.sealed(block)
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *BROKEN)})
        found = invoke(config, "compare_product")
        self.assertEqual((found["outcome"], [(row["id"], row["status"], row["bytes_equal"]) for row in found["commands"]]),
                         ("not_built", [("film-small", "not_built", None)]))
        observed = self.observation(config, found["artifact"])
        build = observed["commands"][0]["difference"]["build"]
        self.assertEqual((build["status"], [(place["file"], place["word"]) for place in build["where"]]),
                         ("failed", [("src/scene_b.c", "error")]))
        self.assertEqual(observed["build"]["status"], "failed")  # the owner's: the whole record of the build
        # A candidate that builds and whose render command fails: the run failed, which is the candidate's failure.
        invoke(config, "test_product_candidate", {"files": {"src/scene_b.c": (self.root / "src" / "scene_b.c").read_text(),
                                                            "render.sh": "#!/bin/sh\necho no film >&2\nexit 7\n"}})
        failed = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((failed["outcome"], [(row["status"], row["reason"]) for row in failed["commands"]]),
                         ("different", [("failed", "failed")]))
        self.assertEqual(self.observation(config, failed["artifact"])["tails"]["film"]["stderr"], "no film\n")
        # And one whose render leaves the film unmade.
        invoke(config, "test_product_candidate", {"files": {"render.sh": "#!/bin/sh\nexit 0\n"}})
        unmade = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["status"], row["reason"]) for row in unmade["commands"]], [("failed", "output_missing")])
        self.assertEqual(self.observation(config, unmade["artifact"])["commands"][0]["missing"], ["not_made"])
        self.assertEqual(self.observation(config, unmade["artifact"])["said"], {})
        # And one whose render leaves a picture where the film is to be: made, and no film a fingerprint holds.
        # The row says that it is no film; the decoder's own sentence is the owner's to read.
        invoke(config, "test_product_candidate", {"files": {"render.sh": (
            "#!/bin/sh\nmkdir -p out && ${FFMPEG:-ffmpeg} -nostdin -v error -y -f lavfi -i color=c=red:s=64x32 "
            "-frames:v 1 -c:v png -f image2 out/film-64.mp4\n")}})
        picture = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["status"], row["reason"]) for row in picture["commands"]], [("failed", "output_missing")])
        observed = self.observation(config, picture["artifact"])
        self.assertEqual(observed["commands"][0]["missing"], ["not_decodable"])
        self.assertRegex(observed["said"]["film"][0], "film-64.mp4 is a still picture")


class NotComparedTests(Sealed):
    def test_a_render_of_which_nothing_can_be_said_is_not_compared_and_no_failure_of_the_candidate(self):
        config, directory = self.sealed()
        real = runs.send
        sent = []

        def other_kind(root, block, renders, deadline, **more):
            sent.append((renders, more))
            return {"node": {**runs.here(), "cpu": "another CPU model"}, "tools": None, "seconds": 0.0, "reason": "other_node_kind",
                    "renders": {}}

        def out_of_time(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            answer["renders"]["candidate"]["commands"]["film-small"].update(status="timed_out", reason="budget_exhausted")
            return answer

        def other_decoder(root, block, renders, deadline, **more):
            return {**real(root, block, renders, deadline, **more), "tools": {"version": "0.0.1"}}

        def other_build(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            return {**answer, "tools": {**answer["tools"], "build": "0" * 64}}  # the same release, built of other libraries

        def no_export(root, block, renders, deadline, **more):
            return {**real(root, block, [], deadline, **more), "renders": {"candidate": {"reason": why}}}

        def no_sandbox(root, block, renders, deadline, **more):
            return {"node": runs.here(), "tools": None, "seconds": 0.0, "reason": "sandbox_missing", "detail": "none", "renders": {}}

        def not_started(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            answer["renders"]["candidate"]["commands"]["film-small"].update(status="failed", reason="verifier_failed")
            return answer

        def not_read(root, block, renders, deadline, **more):  # the film was made; the decoder did not read it in its time
            answer = real(root, block, renders, deadline, **more)
            answer["renders"]["candidate"]["commands"]["film-small"].update(
                status="output_missing", outputs={}, missing=[{"path": SMALL, "why": "not_read_in_time"}])
            return answer

        def other_print(root, block, renders, deadline, **more):  # the sealed decoder's name, another decoder's fingerprint
            answer = real(root, block, renders, deadline, **more)
            found = answer["renders"]["candidate"]["commands"]["film-small"]["outputs"][SMALL]
            found["decoder"] = "ffmpeg 0.0.1 build 000000000000"
            found["digest"] = reference.product_video.digest(found)
            return answer

        why = "export_unavailable"
        for send, reason in ((other_kind, "other_node_kind"), (out_of_time, "budget_exhausted"), (other_print, "decoder_changed"),
                             (other_decoder, "decoder_changed"), (other_build, "decoder_changed"),
                             (no_export, "export_unavailable"), (no_sandbox, "sandbox_missing"), (not_started, "verifier_failed"),
                             (not_read, "verifier_failed")):
            with self.subTest(reason=reason), patch.object(runs, "send", side_effect=send):
                found = invoke(config, "compare_product")
                self.assertEqual((found["outcome"], [(row["status"], row["reason"], row["bytes_equal"]) for row in found["commands"]]),
                                 ("not_compared", [("not_compared", reason, None)]))
                self.assertIn(reason, product.NOT_COMPARED)
        # A tree that cannot be exported for what the candidate holds (a link that leaves it) is the candidate's failure.
        why = "symlink_escapes_export"
        with patch.object(runs, "send", side_effect=no_export):
            found = invoke(config, "compare_product")
        self.assertEqual((found["outcome"], [(row["status"], row["reason"]) for row in found["commands"]]),
                         ("different", [("failed", "symlink_escapes_export")]))
        # The batch was held to the kind of node of the reference, told what to look at and what to hold it against.
        (entry,), more = sent[0]
        contract = product.contract(directory)
        self.assertEqual((more["kind"], entry["commands"], entry["original"], sorted(entry["look"]["film-small"])),
                         (contract["node"], ["film-small"], json.loads((directory / "product" / "reference" / "tree.json").read_text()),
                          sorted(contract["commands"]["film-small"]["reference"]["intermediates"])))
        held = entry["against"]["film-small"][SMALL]
        self.assertEqual((held["digests"], held["envelope"], held["media"]),
                         ([contract["commands"]["film-small"]["reference"]["outputs"][SMALL]["digest"]], None,
                          [str(product.render_directory(directory, "film-small", number) / SMALL) for number in (1, 2)]))
        self.assertEqual(entry["commit"], execution._text_git(directory / "worktree", "rev-parse", "HEAD"))

    def test_only_a_product_job_compares_a_product(self):
        self.assertEqual(product._comparable(type("State", (), {"config": {}, "checkpoint": {"phase": "frozen"}})()),
                         "Only a product job compares a product")
        spec = job_tools.lookup("compare_product")
        self.assertEqual((spec.stage, job_tools.offered(spec, {}), job_tools.offered(spec, {"product": {"kind": "video"}})),
                         ("verify", False, True))


class BoundTests(Sealed):
    """What a candidate is held to is what the job sealed, and nothing that was put in its place."""

    def test_a_comparison_reads_the_contract_and_the_references_records_only_as_the_checkpoint_bound_them(self):
        config, directory = self.sealed()
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *SCENE_B)})
        self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "different")
        observations = lambda: [item["kind"] for item in ledger.index(read_state(config).history)].count("product")
        before = observations()
        contract, record = directory / "product" / "contract.json", product.render_directory(directory, "film", 1) / product.FINGERPRINTS
        for path, change in ((contract, lambda found: found["commands"]["film"]["reference"]["outputs"][FILM].update(digest="0" * 64)),
                             (record, lambda found: found["outputs"][FILM].update(digest="0" * 64))):
            with self.subTest(path=path.name):
                kept = path.read_bytes()
                found = json.loads(kept)
                change(found)
                path.write_text(json.dumps(found))
                with patch.object(runs, "send", side_effect=AssertionError("rendered")):
                    answer = invoke(config, "compare_product", {"tier": "full"})
                # The call ends: no render, no row, no observation that would stay after the file is put back.
                self.assertRegex(answer["reason"], "not the one this job sealed, so nothing is compared with it")
                self.assertEqual(observations(), before)
                path.write_bytes(kept)
                self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "different")
                before = observations()

    def test_a_contract_without_a_usable_reference_is_compared_with_nothing_and_a_command_without_one_is_not_rendered(self):
        config, directory = self.sealed()
        sealed, real = product.contract(directory), runs.send
        # (The checkpoint binds the contract, so one that was changed ends the call before this rule is asked: here
        # the binding stands aside, and the rule is asked of a contract as a capture without a reference leaves it.)
        unusable = {**sealed, "match": None, "problems": ["render_failed"]}
        with patch.object(product, "validate"), patch.object(product, "contract", return_value=unusable), \
                patch.object(runs, "send", side_effect=AssertionError("rendered")):
            self.assertRegex(invoke(config, "compare_product")["reason"], "has no reference to compare with")
        # A command that has no reference (the quick one, which a job can do without) is neither rendered nor a row.
        lacking = json.loads(json.dumps(sealed))
        lacking["commands"]["film-small"]["reference"] = {}
        sent = []

        def send(root, block, renders, deadline, **more):
            sent.append(renders)
            return real(root, block, renders, deadline, **more)

        with patch.object(product, "validate"), patch.object(product, "contract", return_value=lacking), \
                patch.object(runs, "send", side_effect=send):
            found = invoke(config, "compare_product", {"commands": ["film-small", "film"]})
        self.assertEqual(([row["id"] for row in found["commands"]], sent[0][0]["commands"]), (["film"], ["film"]))

    def test_a_kept_film_that_is_not_the_recorded_bytes_is_not_measured_against(self):
        config, directory = self.sealed()
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *SCENE_B)})
        kept = product.render_directory(directory, "film", 1) / FILM
        real = kept.read_bytes()
        kept.write_bytes((product.render_directory(directory, "film-small", 1) / SMALL).read_bytes())  # another film
        found = invoke(config, "compare_product", {"tier": "full"})
        # The fingerprints decide the row; how far the candidate is from the reference is not said, and why is.
        self.assertEqual([(row["id"], row["status"]) for row in found["commands"]], [("film", "different")])
        difference = self.observation(config, found["artifact"])["commands"][0]["difference"]
        self.assertEqual((difference["magnitude"], list(difference["unmeasured"])), ({}, [FILM]))
        self.assertRegex(difference["unmeasured"][FILM], "not the bytes the reference recorded")
        kept.write_bytes(real)
        found = invoke(config, "compare_product", {"tier": "full"})
        difference = self.observation(config, found["artifact"])["commands"][0]["difference"]
        self.assertEqual((difference["magnitude"]["first"], "unmeasured" in difference), (sample.SCENE, False))


class DecoderTests(Sealed):
    """A job whose decoder was replaced after its seal: another build of it, whose fingerprints are its own."""

    def other(self):
        """The verifier's decoder as another build of the same release (the same programs: what they decode is
        the same, and a fingerprint names the build that made it)."""
        from nanolize import product_video
        real = product_video.tools
        return patch.object(product_video, "tools", side_effect=lambda env=None: {**real(env), "build": "0" * 64})

    def test_the_kept_reference_is_read_again_by_the_decoder_that_compares(self):
        config, directory = self.sealed()
        sealed = product.contract(directory)
        real, sent = runs.send, []

        def send(root, block, renders, deadline, **more):
            sent.append(renders)
            return real(root, block, renders, deadline, **more)

        with self.other(), patch.object(runs, "send", side_effect=send):
            found = invoke(config, "compare_product", {"tier": "full"})
        # The unchanged original is its own reference for the other build too: the candidate is compared, not put off.
        self.assertEqual((found["outcome"], [(row["id"], row["status"], row["bytes_equal"]) for row in found["commands"]]),
                         ("identical", [("film", "identical", True)]))
        observed = self.observation(config, found["artifact"])
        # The observation names the decoder that compared, and the one the reference was sealed with.
        self.assertEqual((observed["tools"]["build"], observed["reference_tools"]), ("0" * 64, sealed["tools"]))
        self.assertNotEqual(observed["tools"], sealed["tools"])
        # The batch was told the sealed decoder, the kept files and the bytes each output's has to be, and that
        # reading them again is to be given time.
        (entry,), = sent
        self.assertEqual((entry["decoder"], entry["reread"], entry["kept"]["film"][FILM]["sha256"]),
                         (sealed["tools"], True, [product.fingerprints(directory, "film", number)["files"][FILM]["sha256"]
                                                  for number in (1, 2)]))
        self.assertEqual(sorted(entry["kept"]["film"]), sorted([FILM, *reference.SEGMENTS]))
        # With the sealed decoder nothing is read again, and the observation names one decoder.
        sent.clear()
        with patch.object(runs, "send", side_effect=send):
            same = self.observation(config, invoke(config, "compare_product", {"tier": "full"})["artifact"])
        self.assertEqual((sent[0][0]["reread"], "reference_tools" in same, same["tools"]), (False, False, sealed["tools"]))
        # A candidate that changes a scene is different for the other build as for the sealed one: from the same
        # frame, in the same segment.
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *SCENE_B)})
        expected = invoke(config, "compare_product", {"tier": "full"})
        with self.other():
            changed = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual(changed["outcome"], "different")
        self.assertEqual([(row["status"], row["first"], row["segments"]) for row in changed["commands"]],
                         [(row["status"], row["first"], row["segments"]) for row in expected["commands"]])
        self.assertEqual(changed["commands"][0]["first"], sample.SCENE)

    def test_a_kept_film_that_is_not_the_sealed_bytes_or_cannot_be_read_again_is_not_compared(self):
        config, directory = self.sealed()
        kept = product.render_directory(directory, "film", 2) / FILM
        real = kept.read_bytes()
        kept.write_bytes(real + b"\0")  # another file than the reference recorded
        with self.other():
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [(row["status"], row["reason"]) for row in found["commands"]]),
                         ("not_compared", [("not_compared", "decoder_changed")]))
        kept.write_bytes(real)
        # A batch of another decoder that read nothing again (an earlier version's answer): not compared either.
        send = runs.send

        def unread(root, block, renders, deadline, **more):
            answer = send(root, block, renders, deadline, **more)
            for record in answer["renders"]["candidate"]["commands"].values():
                record.pop("reference", None)
            return answer

        with self.other(), patch.object(runs, "send", side_effect=unread):
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["status"], row["reason"]) for row in found["commands"]], [("not_compared", "decoder_changed")])
        # In a job that compares exactly the two renders of the original have to be one film for this decoder too.
        def apart(root, block, renders, deadline, **more):
            answer = send(root, block, renders, deadline, **more)
            read = answer["renders"]["candidate"]["commands"]["film"]["reference"][FILM]
            read[1] = {**read[1], "digest": "0" * 64}
            return answer

        with self.other(), patch.object(runs, "send", side_effect=apart):
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["status"], row["reason"]) for row in found["commands"]], [("not_compared", "decoder_changed")])
        with self.other():
            self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "identical")


class HiddenTests(Sealed):
    """A candidate's render finds nothing of the job where the kept reference lies, however the tool is called."""

    def test_the_comparison_names_the_jobs_state_and_the_original_repository_to_the_render_itself(self):
        config, directory = self.sealed()
        real, told = runs.send, []

        def send(root, block, renders, deadline, **more):
            told.append(more)
            return real(root, block, renders, deadline, **more)

        # The tool is called by hand here: nothing in this process names a path as private, as a job's worker would.
        with patch.object(runs, "send", side_effect=send):
            self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        self.assertTrue({str(self.state), str(self.root)} <= set(told[0]["hide"]), told[0]["hide"])
        self.assertTrue(all(Path(path).is_absolute() and Path(path).resolve() == Path(path) for path in told[0]["hide"]))

    @unittest.skipIf(reference.render_tests.SANDBOX, reference.render_tests.SANDBOX)
    def test_an_empty_directory_stands_where_the_jobs_state_and_the_original_are_in_a_candidates_sandbox(self):
        config, directory = self.sealed()
        real, started = check_sandbox.confine, []

        def confine(root, check, env, writable=(), borrowed=None):
            made = real(root, check, env, writable, borrowed)
            started.append(made[0])
            return made

        with patch.object(check_sandbox, "confine", side_effect=confine):
            self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        run = next(command for command in started if command[-2:] == ["./render.sh", "32"])  # the probe's own sandbox
        covered = {run[index + 1] for index, word in enumerate(run) if word == "--tmpfs"}
        # (The test's own files lie in the temporary directory, which a sandbox replaces whole: what is asked is
        # what the sandbox was told to cover, wherever it lies.)
        self.assertTrue(any(Path(path) == self.state or Path(path) in self.state.parents for path in covered), covered)
        self.assertTrue(any(Path(path) == self.root or Path(path) in self.root.parents for path in covered), covered)


class ReuseTests(Sealed):
    """An original whose render keeps what is already in its tree: a scene that is rendered is not rendered again."""

    def test_a_commands_reference_is_what_the_command_alone_renders_and_a_candidate_is_rendered_the_same_way(self):
        for line in ("scene a 0\n", "scene b 24\n"):
            self.edit("render.sh", "\n" + line, "\n[ -f out/%s.mp4 ] || %s" % (line.split()[1], line))
        config, directory = self.sealed()
        contract = product.contract(directory)
        # The block's probe stands before its film. Each one's reference is its own film: the full film is not made
        # of the scenes the probe left in the tree, the same way in both renders.
        self.assertEqual((contract["match"], {name: contract["commands"][name]["reference"]["outputs"][path]["picture"]
                                              for name, path in (("film-small", SMALL), ("film", FILM))}),
                         ("exact", {"film-small": "32x16", "film": "64x32"}))
        # The unchanged original is its own reference, whichever commands are asked for together.
        full = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["id"], row["status"]) for row in full["commands"]], [("film", "identical")])
        both = invoke(config, "compare_product", {"commands": ["film-small", "film"]})
        self.assertEqual([(row["id"], row["status"], row["picture"]) for row in self.observation(config, both["artifact"])["commands"]],
                         [("film-small", "identical", "32x16"), ("film", "identical", "64x32")])
        # A candidate that renders every film small is another film than the original's, at the tier full too.
        text = (self.root / "render.sh").read_text()
        for old, new in (("W=${1:-64}; H=$((W / 2))", "O=${1:-64}; W=32; H=16"), ('"out/film-$W.mp4"', '"out/film-$O.mp4"')):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        invoke(config, "test_product_candidate", {"files": {"render.sh": text}})
        small = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["id"], row["status"]) for row in small["commands"]], [("film", "different")])


class ToleranceTests(Sealed):
    def test_only_a_film_that_differs_in_content_alone_is_held_to_the_tolerance_and_only_a_verdict_of_within_passes(self):
        self.noisy()
        tolerance = reference.product_tolerance
        config, directory = self.sealed()
        real = runs.send

        def changing(change):
            def send(root, block, renders, deadline, **more):
                answer = real(root, block, renders, deadline, **more)
                found = answer["renders"]["candidate"]["commands"]["film"]["outputs"][FILM]
                change(found, next(stream for stream in found["streams"] if stream.get("type") == "video"))
                found["digest"] = reference.product_video.digest(found)
                return answer
            return send

        def late(found, stream):  # the same frames, one of them at another time
            found["units"][str(stream["index"])][3][0] += 1

        def wider(found, stream):  # another fact of the stream
            stream["width"] *= 2

        within = {"within": True, "frames_outside": [], "worst": {}, "exact_frames_differ": []}
        for change in (late, wider):
            with self.subTest(change=change.__name__), patch.object(tolerance, "judge", return_value=dict(within)), \
                    patch.object(runs, "send", side_effect=changing(change)):
                found = invoke(config, "compare_product", {"tier": "full"})
                # Whatever the measurement of the pictures says: other times or another structure is another film.
                self.assertEqual((found["outcome"], [row["status"] for row in found["commands"]]), ("different", ["different"]))
        # A verdict that does not say "within" is no pass.
        with patch.object(tolerance, "judge", return_value={key: value for key, value in within.items() if key != "within"}):
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([row["status"] for row in found["commands"]], ["different"])

    def test_a_render_outside_by_what_was_measured_alone_is_rendered_once_more_and_is_different_only_where_both_are(self):
        self.noisy()
        tolerance = reference.product_tolerance
        config, directory = self.sealed()
        self.assertEqual(product.contract(directory)["match"], "tolerance")
        # A verdict as the tolerance gives it: frames that lie too far, and nothing firmer.
        outside = {"within": False, "structure": [], "timing": {}, "exact_frames_differ": [], "frames_outside": [[24, 27]],
                   "exact_sound_differs": [], "sound_outside": [], "other_streams_differ": [], "worst": {"frame": 25}}
        inside = {**outside, "within": True, "frames_outside": []}
        farther = {**outside, "frames_outside": [[30, 31]]}
        one = runs.budget(product.contract(directory)["block"], ["film"])

        def compared(*verdicts, renders=None, ended=False, change=None):
            """A full comparison whose renders are judged ``verdicts``, one after another: (the tool's answer,
            the command's row in the observation, how many exports were made, the batch's time, its answer)."""
            left, answers, real, real_render = list(verdicts), [], runs.send, runs.render

            def send(*arguments, **more):
                answers.append(real(*arguments, **more))
                if change is not None:
                    change(answers[-1]["renders"]["candidate"]["commands"]["film"])
                return answers[-1]

            def render(*arguments, **more):
                found = real_render(*arguments, **more)
                if renders:
                    renders.pop(0)(found)
                return found
            with patch.object(tolerance, "judge", side_effect=lambda *arguments, **more: left.pop(0)), \
                    patch.object(runs, "side", wraps=runs.side) as exported, patch.object(runs, "render", side_effect=render), \
                    patch.object(runs, "product", wraps=runs.product) as batch, patch.object(runs, "send", side_effect=send), \
                    patch.object(runs, "_ended", return_value=True if ended else False):
                found = invoke(config, "compare_product", {"tier": "full"})
            self.assertEqual(left, [])  # every verdict was asked for, and none beyond them
            return (found, self.observation(config, found["artifact"])["commands"][0], exported.call_count,
                    batch.call_args.kwargs["budget"], answers[-1])

        # Outside, then within: the command is rendered once more, in a second fresh export, within the one batch
        # whose time is two renders'. The row is the second render's and says that it took two.
        found, row, exports, seconds, answer = compared(outside, inside)
        self.assertEqual((found["outcome"], [(told["status"], told["renders"]) for told in found["commands"]], exports, seconds),
                         ("within_tolerance", [("within_tolerance", 2)], 2, 2 * one))
        self.assertEqual((row["status"], row["renders"], row["difference"]["tolerance"][FILM], row["first"]["tolerance"][FILM]),
                         ("within_tolerance", 2, inside, outside))
        self.assertNotIn("second", row)
        def said():
            return json.loads((directory / "public.json").read_text())["events"][-1]["message"]
        self.assertEqual(said(), "The candidate's renders against the reference: 1 within tolerance (1 rendered twice).")
        # Outside both times: different, by what the FIRST render differed by, and the row says how the second ended.
        stamps = [lambda found: found.update(seconds=100.0), lambda found: found.update(seconds=7.0)]
        found, row, exports, seconds, answer = compared(outside, farther, renders=stamps)
        self.assertEqual((found["outcome"], [(told["status"], told["renders"]) for told in found["commands"]], exports),
                         ("different", [("different", 2)], 2))
        self.assertEqual((row["status"], row["renders"], row["difference"]["tolerance"][FILM], row["second"]["status"],
                          row["second"]["difference"]["tolerance"][FILM]), ("different", 2, outside, "different", farther))
        self.assertNotIn("first", row)
        self.assertEqual(said(), "The candidate's renders against the reference: 1 different (1 rendered twice).")
        # The batch's answer holds the second render's record beside the first's, and the time of both.
        record = answer["renders"]["candidate"]["commands"]["film"]
        self.assertEqual((record["status"], record["second"]["status"], "second" in record["second"],
                          answer["renders"]["candidate"]["seconds"]), ("rendered", "rendered", False, 107.0))
        # A second render that is the reference's own film: within, never "identical" (the first one was not).
        kept = product.fingerprints(directory, "film", 1)["outputs"][FILM]
        found, row, exports, seconds, answer = compared(outside, farther, change=lambda record: record["second"]["outputs"].update({FILM: kept}))
        self.assertEqual((found["outcome"], row["status"], row["renders"], "difference" in row, row["first"]["tolerance"][FILM]),
                         ("within_tolerance", "within_tolerance", 2, False, outside))
        # A second render that did not render: the first verdict stands.
        failed = [lambda found: None, lambda found: found["commands"]["film"].update(status="failed", outputs={})]
        found, row, exports, seconds, answer = compared(outside, renders=failed)
        self.assertEqual((found["outcome"], row["status"], row["renders"], row["second"], exports),
                         ("different", "different", 2, {"status": "failed", "reason": "failed"}, 2))
        # Anything firmer than a measure is never rendered again: a frame every render of the original draws the
        # same, another structure, other times, another stream.
        for firm in ({"exact_frames_differ": [[3, 3]]}, {"structure": ["another codec"]}, {"timing": {"0": [[5, 5]]}},
                     {"exact_sound_differs": [[0, 1]]}, {"other_streams_differ": [2]}):
            with self.subTest(firm=sorted(firm)):
                found, row, exports, seconds, answer = compared({**outside, **firm})
                self.assertEqual((found["outcome"], row["status"], "renders" in row, "renders" in found["commands"][0], exports,
                                  "second" in answer["renders"]["candidate"]["commands"]["film"]),
                                 ("different", "different", False, False, 1, False))
        # ... also where a batch's answer held a second render for it: the row is decided by its own rule of
        # what one more render may confirm, not by what the batch chose to render.
        def planted(record):
            record["second"] = {**{key: value for key, value in record.items() if key != "judged"}, "outputs": {FILM: kept}}
        found, row, exports, seconds, answer = compared({**outside, "exact_frames_differ": [[3, 3]]}, change=planted)
        self.assertEqual((found["outcome"], row["status"], "renders" in row), ("different", "different", False))
        # A command that did not end as rendered is not rendered again for what was measured of its files.
        unmade = [lambda found: found["commands"]["film"].update(status="output_missing")]
        found, row, exports, seconds, answer = compared(outside, renders=unmade)
        self.assertEqual((row["status"], "renders" in row, exports), ("failed", False, 1))
        # A render that is within is not rendered again; and where the batch's time has ended no second render
        # is started: the first verdict stands.
        found, row, exports, seconds, answer = compared(inside)
        self.assertEqual((row["status"], "renders" in row, exports), ("within_tolerance", False, 1))
        self.assertEqual(said(), "The candidate's renders against the reference: 1 within tolerance.")
        found, row, exports, seconds, answer = compared(outside, ended=True)
        self.assertEqual((found["outcome"], row["status"], "renders" in row, exports), ("different", "different", False, 1))
        # A hidden command's row says how many renders it took, and nothing of what the first one differed by.
        from nanolize import product_space
        hidden = product_space.row({"id": "film@1", "tier": product_space.TIER, "status": "within_tolerance", "renders": 2,
                                    "first": row["difference"], "second": {"status": "different"}})
        self.assertEqual(hidden, {"id": "film@1", "tier": product_space.TIER, "status": "within_tolerance", "renders": 2})

    def test_a_job_that_compares_exactly_renders_a_command_once_whatever_was_measured(self):
        config, directory = self.sealed()
        self.assertEqual(product.contract(directory)["match"], "exact")
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *SCENE_B)})
        with patch.object(runs, "outside", return_value=True), patch.object(runs, "side", wraps=runs.side) as exported, \
                patch.object(runs, "product", wraps=runs.product) as batch:
            found = invoke(config, "compare_product", {"tier": "full"})
        row = self.observation(config, found["artifact"])["commands"][0]
        self.assertEqual((found["outcome"], row["status"], "renders" in row, "renders" in found["commands"][0], exported.call_count),
                         ("different", "different", False, False, 1))
        # ... and its batch has the time of one render, and is not asked to confirm anything.
        self.assertEqual((batch.call_args.kwargs["budget"], [entry["confirm"] for entry in batch.call_args.kwargs["renders"]]),
                         (runs.budget(product.contract(directory)["block"], ["film"]), [False]))

    def test_the_real_measurement_holds_the_noisy_original_within_its_own_differences_and_a_changed_scene_outside(self):
        self.noisy()
        config, directory = self.sealed()
        self.assertEqual(product.contract(directory)["match"], "tolerance")
        # No stand-in: the kept renders under their final paths, the sealed envelope, the real judge. The sealed
        # original is rendered anew for each comparison; a render can lie a little further from the three kept
        # ones than they lie from each other, so it is asked up to three times that one is within.
        outcomes = []
        while len(outcomes) < 3 and "within_tolerance" not in outcomes:
            found = invoke(config, "compare_product", {"tier": "full"})
            outcomes.append(found["outcome"])
        self.assertEqual(outcomes[-1], "within_tolerance", outcomes)
        verdict = self.observation(config, found["artifact"])["commands"][0]["difference"]["tolerance"][FILM]
        self.assertEqual((verdict["within"], verdict["frames_outside"], verdict["exact_frames_differ"]), (True, [], []))
        # A candidate that changes scene a, which every render of the original draws the same: outside, in the
        # frames that are exact, whatever its noise in scene b does.
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_a.c", "to8(u * v + 0.2 * sin(t))",
                                                                         "to8(u * v + 0.3 * sin(t))")})
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [row["status"] for row in found["commands"]]), ("different", ["different"]))
        verdict = self.observation(config, found["artifact"])["commands"][0]["difference"]["tolerance"][FILM]
        # (Its first frame is drawn at the time 0, where the changed term is nothing: from the second frame on.)
        self.assertEqual((verdict["within"], verdict["exact_frames_differ"][0][0]), (False, 1))
        self.assertLess(verdict["exact_frames_differ"][-1][1], sample.SCENE)  # scene a's frames, and none of scene b's

    def test_in_a_job_whose_original_does_not_render_one_film_a_candidate_is_held_within_its_own_differences(self):
        self.noisy()
        tolerance = reference.product_tolerance
        asked = []

        def judge(envelope, reference_paths, candidate, tools=None, timeout=None):
            asked.append((envelope, list(reference_paths)))
            if verdict is None:
                raise ValueError("the kept reference is not what the envelope was made of")
            return {"within": verdict, "frames_outside": [] if verdict else [[24, 27]], "worst": {"frame": 25}, "exact_frames_differ": []}

        config, directory = self.sealed()
        self.assertEqual(product.contract(directory)["match"], "tolerance")
        with patch.object(tolerance, "judge", side_effect=judge):
            verdict = True
            within = invoke(config, "compare_product", {"tier": "full"})
            verdict = False
            outside = invoke(config, "compare_product", {"tier": "full"})
        # The same candidate (the noisy original itself): within the original's own differences, or not.
        self.assertEqual((within["outcome"], within["match"], [row["status"] for row in within["commands"]]),
                         ("within_tolerance", "tolerance", ["within_tolerance"]))
        self.assertEqual((outside["outcome"], [row["status"] for row in outside["commands"]]), ("different", ["different"]))
        envelope, media = asked[0]
        kept = json.loads((directory / "product" / "reference" / "envelopes.json").read_text())["film:" + FILM]
        self.assertEqual((envelope, media), (kept, [str(product.render_directory(directory, "film", number) / FILM)
                                                    for number in (1, 2, 3)]))
        observed = self.observation(config, outside["artifact"])
        difference = observed["commands"][0]["difference"]
        self.assertEqual(difference["tolerance"], {FILM: {"within": False, "frames_outside": [[24, 27]], "worst": {"frame": 25},
                                                          "exact_frames_differ": []}})
        # A verdict that could not be reached says nothing of the candidate.
        with patch.object(tolerance, "judge", side_effect=judge):
            verdict = None
            unknown = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((unknown["outcome"], [(row["status"], row["reason"]) for row in unknown["commands"]]),
                         ("not_compared", [("not_compared", "tolerance_unavailable")]))
        self.assertEqual(difference["structure"], [])
        self.assertGreater(difference["magnitude"]["frames_differing"], 0)
        # A candidate whose film has another number of frames is different whatever the tolerance says.
        real = runs.send

        def shorter(root, block, renders, deadline, **more):
            answer = real(root, block, renders, deadline, **more)
            found = answer["renders"]["candidate"]["commands"]["film"]["outputs"][FILM]
            stream = next(stream for stream in found["streams"] if stream.get("type") == "video")
            found["units"][str(stream["index"])].pop()
            stream["units"] -= 1
            found["digest"] = reference.product_video.digest(found)
            return answer

        with patch.object(tolerance, "judge", side_effect=judge), patch.object(runs, "send", side_effect=shorter):
            verdict = True
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [row["status"] for row in found["commands"]]), ("different", ["different"]))
        self.assertNotIn("tolerance", self.observation(config, found["artifact"])["commands"][0]["difference"])


if __name__ == "__main__":
    unittest.main()
