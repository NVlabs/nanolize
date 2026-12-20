# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A product job that is compared by the pictures its encoder reads (job_tools.product).

The freeze decides whether a job compares so, and seals it. A job of the pictures project
(product_pictures: the sample film, its frames written as picture files that a command of their
own then encodes) is frozen visual: its contract says so, keeps what each output's pictures are
held to, and the checkpoint binds the record of the encoder step. The sample film as it is, whose
frames never are files, is frozen exact and its contract says why; a job that asks to be compared
exactly is frozen as it always was; a block with a space is never compared by pictures; an
original whose own renders do not give the encoder the same files, or the same kind of pictures,
is not either. At a comparison a candidate whose pictures are within the bounds and whose film is
the re-encode of them is ``within_bounds``; one outside a bound, one that lacks a picture and one
whose film is not the re-encode are ``different``; one that could not be measured is not compared,
and its row keeps why for the owner alone. The encoder step that is run again is the original's,
with the original's own files beside the pictures, which the reference keeps: a candidate that
changed such a file (the encoder's script, the tool that writes the sound) is measured as any
other, also when the job kept that change before, and is refused by its film where the change
makes another film (EncoderFilesTests). The
rules themselves are held on records made by hand; the tests that render skip themselves where the project cannot be rendered or traced.
"""
import copy
import hashlib
import json
import re
import shutil
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import product_pictures as pictures
import product_sample as sample
import test_product_compare as compare_tests
import test_product_reference as reference
from nanolize import (execution, product_contract, product_encode, product_result, product_runs as runs, product_trace,
                      product_video, product_visual)
from nanolize.job_tools import invoke, ledger, product, product_steps

MISSING = pictures.missing()
FILM, SMALL, SOUND = pictures.FILM, reference.SMALL, pictures.SOUND
KEPT = product_visual.kept_name(FILM)
COPIES = product_encode.kept(FILM)  # where a kept render has its copies of what the film's encoder step read
EXACT = {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None}
VISUAL = {"asked": "visual", "mode": "visual", "bounds": product_visual.VERSION, "at": "pictures", "why": None}
# What a contract holds whatever it is compared by, as it did before a job could ask (beside ``acceptance``).
CONTRACT = {"schema_version", "kind", "block", "block_sha256", "original", "match", "commands", "node", "tools", "trace",
            "need", "need_wide", "need_from"}
SCORE = ("2 * math.pi * 220 * t", "2 * math.pi * 221 * t")  # the score's left tone: the sound file the encoder reads


def sending(change=None):
    """product_runs.send patched so that every batch is sent as it is and what it was asked and
    what it answered is kept: (the patch, [(the renders' entries, the call's other arguments, the
    answer), ...]). ``change`` is called with each answer before the job reads it: what a render's
    record could also have said."""
    sent, real = [], runs.send

    def send(root, block, renders, deadline, **more):
        answer = real(root, block, renders, deadline, **more)
        sent.append((copy.deepcopy(renders), more, copy.deepcopy(answer)))
        if change is not None:
            change(answer)
        return answer

    return patch.object(runs, "send", side_effect=send), sent


def messages(directory):
    """The sentences of the job's events, in their order."""
    return [event["message"] for event in json.loads((directory / "public.json").read_text())["events"]]


def kept(evidence, verdict):
    """The digests of the pictures that stand where a verdict says its worst frames are kept: in the
    folder it names (``evidence_at``) of the output's directory ``evidence``, frame by frame as the
    verdict's ``evidence`` names the files."""
    return [[hashlib.sha256((evidence / verdict["evidence_at"] / name).read_bytes()).hexdigest() for name in shown["files"]]
            for shown in verdict["evidence"]]


def reserved(directory, command="film"):
    """What stands in the kept renders of a command of the job under the name no output's path begins with (the
    packed pictures, and beside each pack the copies of what its encoder step read), by the render's number."""
    kept, place = directory / "product" / "reference" / command, Path(KEPT).parts[0]
    return {int(path.name): sorted(found.relative_to(path).as_posix() for found in (path / place).rglob("*") if found.is_file())
            for path in kept.iterdir() if path.is_dir() and (path / place).exists()}


def packs(directory, command="film"):
    """The packed pictures that stand in the kept renders of a command of the job, by the render's number."""
    return {number: [name for name in names if name.endswith(".nut")] for number, names in reserved(directory, command).items()}


def copies(directory, command="film"):
    """The copies of what the encoder step read that stand in the kept renders of a command, by the render's number."""
    return {number: [name for name in names if not name.endswith(".nut")] for number, names in reserved(directory, command).items()}


def without_modes(answer):
    """A batch's answer as a version that kept no copies of the encoder step's other files gave it: its
    renders say no modes of them (``sending``'s change)."""
    for found in answer["renders"].values():
        for record in found["commands"].values():
            for said in (record.get("visual") or {}).values():
                said.pop("modes", None)


@unittest.skipIf(MISSING, MISSING)
class Pictured(compare_tests.Sealed):
    """A product job of the pictures project, submitted and not started: its tools are called by hand."""

    def setUp(self):
        super().setUp()
        traced, lacking = product_trace.usable()
        if not traced:
            self.skipTest("no trace where these tests run: " + str(lacking))
        shutil.rmtree(self.root)  # the sample's repository: the pictures project takes its place
        self.block = pictures.project(self.root)
        self.head = pictures.head(self.root)

    def verdict(self, config, found):
        """What the saved observation of a comparison's answer keeps of the film's pictures, and its row."""
        row, = self.observation(config, found["artifact"])["commands"]
        return (row.get("difference") or {}).get("visual", {}).get(FILM), row


class FreezeTests(Pictured):
    def test_a_film_encoded_from_pictures_its_render_wrote_is_frozen_to_be_compared_by_them(self):
        watching, sent = sending()
        with watching:
            config, directory, captured = self.frozen(self.block)
        self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "because", "commands", "renders")},
                         {"outcome": "captured", "match": "visual", "asked": "visual", "why": None, "because": None,
                          "commands": 1, "renders": 2})
        sealed = product.contract(directory)
        self.assertEqual((sealed["match"], sealed["acceptance"]), ("visual", VISUAL))
        self.assertEqual(set(sealed), CONTRACT | {"acceptance"})  # no reason, no figures of a tolerance
        self.assertEqual({key: self.observation(config, captured["artifact"])[key] for key in ("match", "acceptance")},
                         {"match": "visual", "acceptance": VISUAL})  # the capture's own record says it too
        # The traced first render is asked to find the pictures; the second is told the step the first found and
        # where the first kept its pack, which its own pictures are measured against.
        (first, _, one), (second, _, two) = sent
        records = [answer["renders"][number]["commands"]["film"]["visual"][FILM] for number, answer in (("1", one), ("2", two))]
        self.assertEqual((first[0]["visual"], "visual_packs" in first[0]), (True, False))
        self.assertEqual(second[0]["visual"], {"film": {FILM: records[0]["plan"]}})
        self.assertEqual([Path(pack).relative_to(Path(first[0]["keep"]).parent).as_posix()
                          for pack in second[0]["visual_packs"]["film"][FILM]], ["1/film/" + KEPT])
        self.assertEqual([(record["repeatable"], record["plan"]["pictures"], sorted(record["inputs"])) for record in records],
                         [(True, pictures.PICTURES, [SOUND])] * 2)
        # The contract: how many pictures of which size and format, each render's pack by its digest, each
        # figure's bound (the fixed ones: the original's own pictures are the same in both renders).
        film = sealed["commands"]["film"]["reference"]
        kept = [product.render_directory(directory, "film", number) / KEPT for number in (1, 2)]
        stated = film["visual"][FILM]
        self.assertEqual({key: value for key, value in stated.items() if key != "limits"}, {
            "pictures": pictures.FRAMES, "picture": "%dx%d" % (sample.WIDTH, sample.WIDTH // 2),
            "pix_fmt": records[0]["pack"]["pix_fmt"], "bytes": kept[0].stat().st_size,
            "sha256": [hashlib.sha256(pack.read_bytes()).hexdigest() for pack in kept], "inputs": 1})
        self.assertEqual({name: limit["bound"] for name, limit in stated["limits"].items()},
                         product_visual.BOUNDS[product_visual.VERSION])
        self.assertEqual(packs(directory), {1: [KEPT], 2: [KEPT]})
        # Beside the first render's pack, a copy of the one other file the encoder step read (the sound), the recorded
        # bytes; the second render's copy, which its own step was run with, is gone: no comparison is given it.
        self.assertEqual(copies(directory), {1: [COPIES + "/0"], 2: []})
        copy = kept[0].parent.parent / COPIES / "0"
        self.assertEqual(hashlib.sha256(copy.read_bytes()).hexdigest(), records[0]["inputs"][SOUND])
        self.assertEqual(records[0]["modes"], {SOUND: copy.stat().st_mode & 0o7777})
        # The films of the two renders are one film: the rest of the reference is what an exact job's is.
        self.assertEqual((film["renders"], film["outputs"][FILM]["bytes_equal"], "digests" in film["outputs"][FILM]), (2, True, False))
        self.assertFalse((directory / "product" / "reference" / product.ENVELOPES).exists())
        # The encoder step and the digests and modes of what else it read are a record of the reference ...
        path = directory / "product" / "reference" / "film" / product.VISUAL
        self.assertEqual(json.loads(path.read_text()), {FILM: {"plan": records[0]["plan"], "inputs": records[0]["inputs"],
                                                               "modes": records[0]["modes"]}})
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_kept", "product_match_visual"]))
        self.assertIn("the same film each time: candidates are compared by the pictures the encoder reads, within fixed "
                      "bounds (version 1). The renders read", messages(directory)[-1])
        done = invoke(config, "seal_contract")
        self.assertEqual((done["outcome"], done["match"], done["bundle"]), ("done", "visual", "exported"))
        self.assertEqual(execution._read(directory / "verification-bundle.json")["product"]["match"], "visual")
        self.assertIn("1 command with a reference, compared by the pictures the encoder reads, within fixed bounds "
                      "(version 1); ", messages(directory)[-1])
        # ... which the checkpoint binds: a step or a digest that is not the sealed one ends every comparison.
        checkpoint = execution._read(directory / "checkpoint.json")
        self.assertIn(str(path), checkpoint["frozen_hashes"])
        product.validate(directory, checkpoint)
        bound = path.read_text()
        path.write_text(bound.replace(records[0]["inputs"][SOUND], "0" * 64))
        with self.assertRaisesRegex(execution.CheckpointInvalid, "Frozen evidence or checkpoint artifacts changed"):
            product.validate(directory, checkpoint)
        with patch.object(runs, "send", side_effect=AssertionError("rendered")):
            self.assertRegex(invoke(config, "compare_product", {"tier": "full"})["reason"],
                             "not the one this job sealed, so nothing is compared with it")
        path.write_text(bound)
        product.validate(directory, checkpoint)
        path.unlink()  # ... and one that is gone is not the sealed one either
        with self.assertRaises(execution.CheckpointInvalid):
            product.validate(directory, checkpoint)

    def test_an_original_whose_own_pictures_differ_is_held_within_wider_bounds_and_seals_no_tolerance(self):
        self.noisy()  # noise in scene b's pictures: another draw each render

        def unmeasurable(answer):  # the films' own differences are such as a tolerance does not measure
            if "3" in answer["renders"]:
                answer["envelopes"] = {key: {"error": "a stream this does not measure", "unstable": True} for key in answer["envelopes"]}

        watching, sent = sending(unmeasurable)
        with watching:
            config, directory = self.sealed(self.block)
        sealed = product.contract(directory)
        self.assertEqual((sealed["match"], sealed["acceptance"], len(sent)), ("visual", VISUAL, 3))
        # The third render is told the first's step and the packs of both renders before it.
        third = sent[2][0][0]
        self.assertEqual((sorted(third["visual"]["film"]), [Path(pack).parents[2].name for pack in third["visual_packs"]["film"][FILM]]),
                         ([FILM], ["1", "2"]))
        film = sealed["commands"]["film"]["reference"]
        self.assertEqual((film["renders"], len(set(film["outputs"][FILM]["digests"])) > 1, film["outputs"][FILM]["bytes_equal"]),
                         (3, True, False))
        # Nothing of a tolerance is sealed, and nothing of one is needed: no envelope, which here could not even
        # be measured, and no figures of the films' own differences.
        self.assertTrue(sent[2][2]["envelopes"])
        self.assertFalse((directory / "product" / "reference" / product.ENVELOPES).exists())
        self.assertNotIn("jitter", sealed)
        self.assertNotIn("envelope_sha256", film["outputs"][FILM])
        # What the original's own pictures differ by is in each figure's bound: 1.5 times the largest reading
        # between its renders where that is more than the fixed bound.
        readings = [reading for _, _, answer in sent for found in answer["renders"].values()
                    for reading in found["commands"]["film"]["visual"][FILM]["own"]]
        own = {name: max(reading[name] for reading in readings) for name in product_visual.FIGURES}
        stated = film["visual"][FILM]
        self.assertEqual(stated["limits"], product_visual.limits(product_visual.VERSION, own))
        self.assertGreater(own["mean_pixel"], 0)
        self.assertEqual((len(stated["sha256"]), len(set(stated["sha256"]))), (3, 3))
        self.assertEqual(sorted(packs(directory)), [1, 2, 3])
        wider = any(limit["bound"] > limit["fixed"] for limit in stated["limits"].values())
        said = next(message for message in messages(directory) if "The product's reference is kept" in message)
        self.assertIn("3 renders of the original, which differ in content: candidates are compared by the pictures the "
                      "encoder reads, within fixed bounds (version 1)"
                      + (", or 1.5 times the original's own differences where that is more." if wider else "."), said)
        # The original itself, rendered once more, is another draw: held to the nearest of the three renders'
        # pictures, within the bounds, and not rendered a second time (that is a tolerance's way).
        watching, compared = sending()
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        entry = compared[0][0][0]
        self.assertEqual((entry["confirm"], len(entry["against"]["film"][FILM]["visual"]["packs"]),
                          entry["against"]["film"][FILM]["envelope"]), (False, 3, None))
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], row["bytes_equal"], "renders" in row, verdict["film"]),
                         ("within_bounds", "within_bounds", False, False, {"held": True, "why": None}))
        self.assertIn(verdict["nearest"], (1, 2, 3))

        # The bytes of each of the original's renders are the reference's: a film that is the second render's is said so.
        def second(answer):
            answer["renders"]["candidate"]["commands"]["film"]["files"][FILM]["sha256"] = film["outputs"][FILM]["sha256"][1]

        watching, _ = sending(second)
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(told["status"], told["bytes_equal"]) for told in found["commands"]], [("within_bounds", True)])

    def test_renders_that_do_not_give_the_encoder_the_same_files_or_pictures_are_frozen_exact_with_the_reason(self):
        def other_inputs(found):  # the second render's encoder step read another score than the first's
            found["inputs"][SOUND] = "0" * 64

        def other_pictures(found):  # the second render's pictures are of another format than the first's
            found["pack"]["pix_fmt"] = "rgb48be"

        def not_found_out(found):  # the second render's pictures could not be measured where it ran
            for key in list(found):
                del found[key]
            found["error"] = "TimeoutError: the batch's  time\nhas ended"

        def not_repeated(found):  # the second render's encoder step did not write the render's film again
            for key in list(found):
                del found[key]
            found.update(why="encoder_not_repeatable", encoder={"status": "failed", "exit_code": 1, "seconds": 0.1,
                                                                "output_tail": {"stdout": "", "stderr": "one\nno such filter\n"}})

        for change, why, said in (
                (other_inputs, "encoder_not_repeatable", "the step that wrote the film was not given the files an earlier render "
                                                         "gave it: " + SOUND),
                (other_pictures, "pictures_unreadable", "its pictures are not what an earlier render's are: pix_fmt rgb24 and rgb48be"),
                (not_found_out, "not_measured", "TimeoutError: the batch's time has ended"),
                (not_repeated, "encoder_not_repeatable", "the step that wrote the film, run again, ended as failed (exit code 1): "
                                                         "no such filter")):
            def changed(answer, change=change):
                if "2" in answer["renders"]:
                    change(answer["renders"]["2"]["commands"]["film"]["visual"][FILM])

            watching, sent = sending(changed)
            with self.subTest(change=change.__name__), watching:
                config, directory, captured = self.frozen(self.block)
                # The answer says which output of which command it was, by the block's own names.
                because = product.NOT_VISUAL[why] + " (command film, output %s)" % FILM
                self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "because", "from")},
                                 {"outcome": "captured", "match": "exact", "asked": "visual", "why": why,
                                  "because": because, "from": named("film", FILM, "2")})
                sealed = product.contract(directory)
                self.assertEqual((sealed["match"], sealed["acceptance"]),
                                 ("exact", {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": why}))
                # The contract names it too; what the record said beyond the reason's code is the owner's, as a sentence.
                self.assertEqual(sealed["acceptance_from"], named("film", FILM, "2"))
                self.assertEqual(sealed["acceptance_said"], ["film %s, render 2 (%s): %s" % (FILM, why, said)])
                self.assertEqual(set(sealed), CONTRACT | {"acceptance", "acceptance_from", "acceptance_said"})
                # Nothing of the pictures is kept: no record of them in the contract, no step, no pack.
                self.assertNotIn("visual", sealed["commands"]["film"]["reference"])
                self.assertFalse((directory / "product" / "reference" / "film" / product.VISUAL).exists())
                self.assertEqual((packs(directory), copies(directory)), ({}, {}))
                self.assertTrue(sent[0][2]["renders"]["1"]["commands"]["film"]["visual"][FILM]["pack"])  # one was made
                self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_kept", "product_match_exact"]))
                self.assertIn("candidates are compared exactly, not by the pictures the encoder reads as it asked: "
                              + because + ". The renders read", messages(directory)[-1])
                self.assertEqual(invoke(config, "seal_contract")["match"], "exact")
                self.assertIn("compared exactly, not by the pictures the encoder reads as it asked: " + because + "; ",
                              messages(directory)[-1])
                # What the record said stays the owner's: no event says it, and nothing of the answer.
                self.assertNotIn(said, json.dumps(captured) + " ".join(messages(directory)))

    def test_a_block_with_a_space_is_never_compared_by_pictures_and_its_renders_are_not_asked_for_them(self):
        block = {**self.block, "space": {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                                         "range": {"from": 16, "to": 128, "step": 8}, "cpus": 1, "timeout": 120}}
        watching, sent = sending()
        with watching:
            config, directory, captured = self.frozen(block)
        self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why")},
                         {"outcome": "captured", "match": "exact", "asked": "visual", "why": "hidden_values"})
        self.assertGreater(captured["hidden"], 0)
        self.assertEqual([sorted({"visual", "visual_packs"} & set(entry)) for renders, _, _ in sent for entry in renders], [[], []])
        self.assertFalse(any("visual" in record for _, _, answer in sent for found in answer["renders"].values()
                             for record in found["commands"].values()))
        sealed = product.contract(directory)
        self.assertEqual(sealed["acceptance"], {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "hidden_values"})
        # A reason of the whole job: no output is named, in the contract, in the answer or in the event.
        self.assertEqual(({"acceptance_from", "acceptance_said"} & set(sealed), captured["because"], "from" in captured),
                         (set(), product.NOT_VISUAL["hidden_values"], False))
        self.assertIn("candidates are compared exactly, not by the pictures the encoder reads as it asked: "
                      + product.NOT_VISUAL["hidden_values"] + ". The renders read", messages(directory)[-1])
        self.assertNotIn("visual", sealed["commands"]["film"]["reference"])
        self.assertEqual((packs(directory), copies(directory)), ({}, {}))


class CompareTests(Pictured):
    def test_a_candidate_within_the_bounds_whose_film_is_the_re_encode_of_its_pictures_is_within_bounds(self):
        config, directory = self.sealed(self.block)
        sealed = product.contract(directory)
        recorded = json.loads((directory / "product" / "reference" / "film" / product.VISUAL).read_text())[FILM]
        stated = sealed["commands"]["film"]["reference"]["visual"][FILM]
        evidence = directory / "product" / product.EVIDENCE / "film" / hashlib.sha256(FILM.encode()).hexdigest()[:16]
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        watching, sent = sending()
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        # What the batch is told to hold the film's pictures and the film to: the sealed step and the digests of
        # what else it read, each render's kept pack with the digest the contract holds, what a pack has to be,
        # the bounds, and where the worst frames go: the output's directory, and in it the folder of this
        # comparison, named by the commit that is compared. Such a render is not rendered a second time.
        entry = sent[0][0][0]
        compared = entry["commit"][:16]
        self.assertEqual(entry["against"]["film"][FILM]["visual"], {
            "plan": recorded["plan"], "inputs": recorded["inputs"],
            "copies": {SOUND: str(product.render_directory(directory, "film", 1) / COPIES / "0")}, "modes": recorded["modes"],
            "packs": [str(product.render_directory(directory, "film", number) / KEPT) for number in (1, 2)],
            "sha256": stated["sha256"], "limits": stated["limits"],
            "pictures": stated["pictures"], "picture": stated["picture"], "pix_fmt": stated["pix_fmt"], "evidence": str(evidence),
            "evidence_at": compared})
        self.assertIs(entry["confirm"], False)
        self.assertEqual((found["outcome"], found["match"]), ("within_bounds", "visual"))
        told, = found["commands"]
        self.assertEqual({key: told.get(key) for key in ("id", "status", "bytes_equal", "outside", "renders", "reason")},
                         {"id": "film", "status": "within_bounds", "bytes_equal": False, "outside": 0, "renders": None,
                          "reason": None})
        # The caller reads how near a bound the candidate came, and no digest and no path of anything.
        self.assertTrue(0 < told["share"] <= 1, told)
        self.assertIn(told["worst"], product_visual.FIGURES)
        self.assertIsNone(re.search(r"[0-9a-f]{64}", json.dumps(found)))
        self.assertNotIn("out/", json.dumps(found))
        # The row keeps the verdict: every figure's reading within its bound, no picture missing, the film held.
        verdict, row = self.verdict(config, found)
        self.assertEqual({key: verdict[key] for key in ("within", "bounds", "pictures", "missing", "film")},
                         {"within": True, "bounds": product_visual.VERSION, "pictures": pictures.FRAMES, "missing": [],
                          "film": {"held": True, "why": None}})
        self.assertEqual((verdict["share"], verdict["worst"], sorted(verdict["figures"])),
                         (told["share"], told["worst"], sorted(product_visual.FIGURES)))
        self.assertTrue(all(figure["reading"] <= figure["bound"] and not figure["outside"] for figure in verdict["figures"].values()))
        # ... beside where the films differ, as every differing row says it.
        self.assertEqual((row["status"], row["difference"]["outputs"], row["difference"]["structure"]), ("within_bounds", [FILM], []))
        self.assertGreater(row["difference"]["magnitude"]["frames_differing"], 0)
        self.assertEqual(execution._read(directory / "attempts" / "1" / "product.json")["outcome"], "within_bounds")
        self.assertEqual([(event["phase"], event.get("codes"), event["message"]) for event in
                          json.loads((directory / "public.json").read_text())["events"]][-1],
                         ("product_compare", ["product_within_bounds"], "The candidate's renders against the reference: "
                                                                        "1 within bounds."))
        # The pictures of the worst frames stand in the job's own state, in the comparison's own folder, and the
        # verdict names the folder and the files.
        self.assertTrue(verdict["evidence"])
        self.assertEqual((verdict["evidence_at"], [path.name for path in evidence.iterdir()]), (compared, [compared]))
        self.assertEqual(sorted(path.name for path in (evidence / compared).iterdir()),
                         sorted(name for shown in verdict["evidence"] for name in shown["files"]))
        self.assertEqual(kept(evidence, verdict), [shown["sha256"] for shown in verdict["evidence"]])
        first = verdict

        # A verdict that could not be reached says nothing of the candidate: the row keeps no verdict and no
        # difference. It keeps why, for the owner who is told to resume, and the comparison's event says it.
        why = "MediaError: the decoder did not run"

        def unmeasured(answer):
            answer["renders"]["candidate"]["commands"]["film"]["judged"][FILM]["visual"] = {"error": why}

        watching, _ = sending(unmeasured)
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [(told["status"], told["reason"]) for told in found["commands"]]),
                         ("not_compared", [("not_compared", "visual_unavailable")]))
        self.assertIn("visual_unavailable", product.NOT_COMPARED)
        verdict, unknown = self.verdict(config, found)
        self.assertEqual((verdict, unknown["status"], unknown["reason"], "difference" in unknown),
                         (None, "not_compared", "visual_unavailable", False))
        self.assertEqual(unknown["unmeasured"], {FILM: why})  # in the artifact of the comparison ...
        self.assertEqual(execution._read(directory / "attempts" / "1" / "product.json")["commands"], [unknown])  # ... and its record
        self.assertEqual(self.events(directory)[-1], ("product_compare", ["product_not_compared"]))
        self.assertEqual(messages(directory)[-1], "The candidate's renders against the reference: 1 not compared. "
                                                  "Nothing could be said of film: " + why)
        # The tool's caller reads that the command was not compared, and no word of why.
        self.assertEqual(found["commands"], [{key: unknown[key] for key in ("id", "tier", "status", "bytes_equal", "seconds", "reason")}])
        self.assertNotIn("decoder", json.dumps(found))
        # A sentence that may name a place is kept in the row all the same, and the event says only where.
        why = "FileNotFoundError: [Errno 2] No such file or directory: '/state/reference/film/1/pictures.nut'"
        watching, _ = sending(unmeasured)
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual(self.verdict(config, found)[1]["unmeasured"], {FILM: why})
        self.assertEqual(messages(directory)[-1], "The candidate's renders against the reference: 1 not compared. Nothing could "
                                                  "be said of film: why is kept in the comparison's record (the row's unmeasured).")
        self.assertNotIn("/state", json.dumps(found))

        # What the original's encoder step printed where it did not pass is the owner's, with the tails of runs.
        def printed(answer):
            answer["renders"]["candidate"]["commands"]["film"]["encoder_tail"] = {FILM: {"stdout": "", "stderr": "no such filter\n"}}

        watching, _ = sending(printed)
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual(self.observation(config, found["artifact"])["tails"],
                         {"film": {"encoder": {FILM: {"stdout": "", "stderr": "no such filter\n"}}}})
        # The original's own film again: nothing is measured and no picture is written. What the comparisons of
        # the other code showed is still where their row says: three comparisons of that one commit, one folder.
        invoke(config, "test_product_candidate", {"files": {"src/scene_a.c": (sample.PROJECT / "src" / "scene_a.c").read_text()}})
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [told["status"] for told in found["commands"]], "share" in found["commands"][0]),
                         ("identical", ["identical"], False))
        self.assertEqual([path.name for path in evidence.iterdir()], [compared])
        self.assertEqual(kept(evidence, first), [shown["sha256"] for shown in first["evidence"]])

    def test_a_comparison_keeps_its_pictures_where_its_row_says_when_other_code_is_compared_after_it(self):
        config, directory = self.sealed(self.block)
        evidence = directory / "product" / product.EVIDENCE / "film" / hashlib.sha256(FILM.encode()).hexdigest()[:16]
        verdicts, heads, answers = [], [], []
        for variant in ("changed", "far"):  # within the bounds, then outside them: both were measured
            invoke(config, "test_product_candidate", {"files": pictures.files(variant)})
            watching, sent = sending()
            with watching:
                answers.append(invoke(config, "compare_product", {"tier": "full"}))
            heads.append(sent[0][0][0]["commit"])
            verdicts.append(self.verdict(config, answers[-1])[0])
        self.assertEqual([found["outcome"] for found in answers], ["within_bounds", "different"])
        # Each row names its own folder, by the first 16 hex digits of the commit that was compared: a bare
        # name, never a path. The entries of ``evidence`` are what they were.
        self.assertNotEqual(heads[0], heads[1])
        self.assertEqual([verdict["evidence_at"] for verdict in verdicts], [head[:16] for head in heads])
        for verdict in verdicts:
            self.assertRegex(verdict["evidence_at"], r"\A[0-9a-f]{16}\Z")
            self.assertEqual({tuple(sorted(shown)) for shown in verdict["evidence"]}, {("figure", "files", "frame", "gain", "sha256")})
        # The second comparison took nothing of the first away: each folder holds the files its row names, with
        # the digests its row recorded, and the output's directory holds these two folders and nothing else.
        self.assertEqual(sorted(path.name for path in evidence.iterdir()), sorted(head[:16] for head in heads))
        for verdict in verdicts:
            self.assertEqual(sorted(path.name for path in (evidence / verdict["evidence_at"]).iterdir()),
                             sorted(name for shown in verdict["evidence"] for name in shown["files"]))
            self.assertEqual(kept(evidence, verdict), [shown["sha256"] for shown in verdict["evidence"]])
        # The folder's name is the row's: the tool's caller is not told it, nor is the author of a repair.
        self.assertNotIn("evidence", json.dumps(answers))
        row = self.verdict(config, answers[1])[1]
        self.assertNotIn("evidence", json.dumps(product_steps._pictures(row["difference"]["visual"])))

    def test_the_same_code_compared_twice_leaves_one_folder_with_the_second_comparisons_pictures_alone(self):
        config, directory = self.sealed(self.block)
        evidence = directory / "product" / product.EVIDENCE / "film" / hashlib.sha256(FILM.encode()).hexdigest()[:16]
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        first = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))[0]
        folder = evidence / first["evidence_at"]
        # What a comparison left in its folder beside the pictures the next one of the same code writes again,
        # and the folder of a comparison of other code beside it.
        (folder / "frame-99-original.png").write_bytes(b"of the first comparison")
        other = evidence / ("0" * 16)
        other.mkdir()
        (other / "frame-0-original.png").write_bytes(b"of a comparison of other code")
        second = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))[0]
        self.assertEqual((second["evidence_at"], bool(second["evidence"])), (first["evidence_at"], True))
        self.assertEqual(sorted(path.name for path in evidence.iterdir()), sorted(["0" * 16, first["evidence_at"]]))
        self.assertEqual(sorted(path.name for path in folder.iterdir()),
                         sorted(name for shown in second["evidence"] for name in shown["files"]))
        self.assertEqual(kept(evidence, second), [shown["sha256"] for shown in second["evidence"]])
        self.assertEqual((other / "frame-0-original.png").read_bytes(), b"of a comparison of other code")

    def test_a_comparison_that_says_nothing_leaves_the_earlier_pictures_of_the_same_code_where_their_row_says(self):
        config, directory = self.sealed(self.block)
        evidence = directory / "product" / product.EVIDENCE / "film" / hashlib.sha256(FILM.encode()).hexdigest()[:16]
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        first = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))[0]
        folder = evidence / first["evidence_at"]
        stands = lambda: sorted((path.name, path.stat().st_ino, path.stat().st_mtime_ns) for path in folder.iterdir())
        before = stands()
        self.assertEqual(len(before), 3 * len(first["evidence"]))
        # The same code is compared again and the batch renders nothing (no sandbox where it ran): asking for a
        # comparison takes nothing away.
        nothing = {"node": runs.here(), "tools": None, "seconds": 0.0, "reason": "sandbox_missing", "detail": "none", "renders": {}}
        with patch.object(runs, "send", return_value=nothing):
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [told.get("reason") for told in found["commands"]]), ("not_compared", ["sandbox_missing"]))
        self.assertEqual(stands(), before)
        # Again, and the measuring fails: a kept pack of the original is not the bytes the contract recorded, so
        # the verdict is an error and the row keeps none.
        pack = product.render_directory(directory, "film", 1) / KEPT
        pack.write_bytes(pack.read_bytes() + b"\0")
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], verdict, row["status"], row["reason"]),
                         ("not_compared", None, "not_compared", "visual_unavailable"))
        # The first comparison's row is still the one that names pictures of this code, and they are the very
        # files it named, with the digests it recorded.
        self.assertEqual(stands(), before)
        self.assertEqual(kept(evidence, first), [shown["sha256"] for shown in first["evidence"]])

    def test_a_verdict_names_a_folder_exactly_where_it_names_pictures(self):
        config, directory = self.sealed(self.block)
        evidence = directory / "product" / product.EVIDENCE / "film" / hashlib.sha256(FILM.encode()).hexdigest()[:16]
        # Pictures that were measured and written: the verdict names them and the folder that holds them.
        invoke(config, "test_product_candidate", {"files": pictures.files("far")})
        verdict, row = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))
        self.assertEqual((row["status"], bool(verdict["evidence"]), [path.name for path in evidence.iterdir()]),
                         ("different", True, [verdict["evidence_at"]]))
        # Pictures that were measured and could not be written (a file stands where their folder would): the
        # verdict stands, says so, and names no folder.
        folder = evidence / verdict["evidence_at"]
        shutil.rmtree(folder)
        folder.write_bytes(b"no folder")
        verdict, row = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))
        self.assertEqual((row["status"], verdict["within"], verdict["evidence"], "evidence_at" in verdict),
                         ("different", False, [], False))
        self.assertRegex(verdict["evidence_error"], r"\AFileExistsError: ")
        self.assertEqual(folder.read_bytes(), b"no folder")
        folder.unlink()
        # Pictures that were not measured (one is missing) have no worst frames: no picture, and no folder's name.
        invoke(config, "test_product_candidate", {"files": {**pictures.files("changed"), **pictures.files("one_missing")}})
        verdict, row = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))
        self.assertEqual((row["status"], verdict["missing"], verdict["evidence"], "evidence_at" in verdict, "evidence_error" in verdict),
                         ("different", [pictures.MISSING_PICTURE], [], False, False))
        self.assertEqual(list(evidence.iterdir()), [])

    def test_a_comparison_of_what_is_no_commit_keeps_no_pictures_and_touches_no_folder(self):
        config, directory = self.sealed(self.block)
        sealed = product.contract(directory)
        evidence = directory / "product" / product.EVIDENCE / "film" / hashlib.sha256(FILM.encode()).hexdigest()[:16]
        # A commit's id names the folder by its first 16 hex digits; anything else names none.
        self.assertEqual([product._named(head) for head in ("0123456789abcdef" + "a" * 24, "f" * 64)],
                         ["0123456789abcdef", "f" * 16])
        unusable = (None, 7, "", "a" * 16, "a" * 39, "a" * 41, "A" * 40, "g" * 40, "../" + "a" * 37, "a" * 39 + "/",
                    "a" * 40 + "\n", "." * 40, ["a" * 40])
        self.assertEqual([product._named(head) for head in unusable], [None] * len(unusable))
        # What an earlier comparison kept stays where it is, whatever the next one is of.
        (evidence / ("a" * 16)).mkdir(parents=True)
        (evidence / ("a" * 16) / "frame-0-original.png").write_bytes(b"of an earlier comparison")
        for head in ("../" + "a" * 37, None):
            against = {"film": {FILM: {}}}
            product._pictured_against(directory, sealed, against, head)
            visual = against["film"][FILM]["visual"]
            self.assertEqual((visual["evidence"], visual["evidence_at"]), (None, None), head)
            self.assertEqual(runs._kept_at(visual), (None, None))  # the batch writes no picture of it
            # (The copies lie below the first render's packs' directory, and are hidden with it.)
            self.assertEqual(runs._unseen([{"against": against}]),
                             {str((product.render_directory(directory, "film", number) / KEPT).parent) for number in (1, 2)})
            self.assertEqual((product.render_directory(directory, "film", 1) / COPIES).parent,
                             (product.render_directory(directory, "film", 1) / KEPT).parent)
        against = {"film": {FILM: {}}}
        product._pictured_against(directory, sealed, against, "b" * 40)
        visual = against["film"][FILM]["visual"]
        self.assertEqual((visual["evidence"], visual["evidence_at"]), (str(evidence), "b" * 16))
        self.assertIn(str(evidence), runs._unseen([{"against": against}]))  # the whole directory of the output
        self.assertEqual([path.name for path in evidence.iterdir()], ["a" * 16])
        self.assertEqual((evidence / ("a" * 16) / "frame-0-original.png").read_bytes(), b"of an earlier comparison")

    def test_a_candidate_whose_pictures_lie_outside_a_bound_is_different_and_the_caller_reads_how_far(self):
        config, directory = self.sealed(self.block)
        invoke(config, "test_product_candidate", {"files": pictures.files("far")})
        found = invoke(config, "compare_product", {"tier": "full"})
        told, = found["commands"]
        self.assertEqual((found["outcome"], told["status"]), ("different", "different"))
        verdict, row = self.verdict(config, found)
        # The film is what the original's encoder writes of these pictures: it is the pictures that are too far.
        self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]), (False, {"held": True, "why": None}, []))
        outside = [tuple(span) for figure in verdict["figures"].values() for span in figure["outside"]]
        frames = {frame for first, last in outside for frame in range(first, last + 1)}
        # Scene a's frames, and the first one after them: there the difference stops, which is what flicker reads.
        self.assertTrue(set(range(sample.SCENE)) <= frames <= set(range(sample.SCENE + 1)), outside)
        self.assertEqual((told["share"], told["worst"], told["outside"]), (verdict["share"], verdict["worst"], len(frames)))
        self.assertGreater(told["share"], 1)
        self.assertEqual(self.events(directory)[-1], ("product_compare", ["product_different"]))

    def test_a_candidate_that_lacks_a_picture_the_encoder_read_is_different_whatever_its_other_pictures_are(self):
        config, directory = self.sealed(self.block)
        # Pictures within the bounds, and one of them taken away after the film was encoded.
        invoke(config, "test_product_candidate", {"files": {**pictures.files("changed"), **pictures.files("one_missing")}})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["missing"]),
                         ("different", "different", False, [pictures.MISSING_PICTURE]))
        self.assertNotIn("figures", verdict)  # paired by path: nothing is measured of pictures that are not all there
        self.assertIsNone(verdict["film"])  # ... and the encoder step is not run again on those that are left
        self.assertTrue({"share", "worst", "outside"}.isdisjoint(found["commands"][0]))

    def test_a_candidate_whose_film_is_the_originals_and_whose_render_does_not_leave_the_pictures_is_different(self):
        config, directory = self.sealed(self.block)
        # A render that takes a picture away once the film is encoded: the film is the original's, to the byte, and
        # the command is different all the same, by the picture.
        invoke(config, "test_product_candidate", {"files": pictures.files("one_missing")})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], row["bytes_equal"]), ("different", "different", True))
        self.assertEqual(verdict, {"within": False, "film": None, "missing": [pictures.MISSING_PICTURE], "missed": 1,
                                   "nearest": None, "similarity": None, "evidence": []})
        # No film differs: no output, no stream, no number of a distance.
        difference = row["difference"]
        self.assertEqual((difference["outputs"], difference["magnitude"], [entry["differs"] for entry in difference["streams"]
                                                                         if entry["differs"]]), ([], {}, []))
        self.assertTrue({"share", "worst", "outside"}.isdisjoint(found["commands"][0]))
        # What a repair is told of it: which picture its render did not leave.
        self.assertEqual(product_steps._pictures(difference["visual"]),
                         [{"output": FILM, "figures": {}, "missing": [pictures.MISSING_PICTURE], "missed": 1}])
        self.assertEqual(self.events(directory)[-1], ("product_compare", ["product_different"]))
        # What that closes: had the candidate been kept as identical, every later change of it would be different by
        # its pictures alone, unmeasured (the next lines), however near its pictures are.
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        verdict, row = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))
        self.assertEqual((row["status"], verdict["missing"], "figures" in verdict), ("different", [pictures.MISSING_PICTURE], False))
        # With the render that leaves its pictures again, the same change is measured, and is within the bounds.
        invoke(config, "test_product_candidate", {"files": {"render.sh": (self.root / "render.sh").read_text()}})
        verdict, row = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))
        self.assertEqual((row["status"], verdict["within"], verdict["film"]), ("within_bounds", True, {"held": True, "why": None}))
        # And the original's own code is identical, as ever: its render left them.
        invoke(config, "test_product_candidate", {"files": {"src/scene_a.c": (self.root / "src" / "scene_a.c").read_text()}})
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [told["status"] for told in found["commands"]]), ("identical", ["identical"]))
        # A render that leaves every picture, the first in another pixel format (written again once the film is
        # encoded): the film is the original's, and the command is different by that fact of the picture.
        script = (self.root / "render.sh").read_text()
        self.assertEqual(script.count(pictures.ENCODE), 1)
        deeper = ('"$FFMPEG" -nostdin -v error -y -i out/frames/frame-0.png -pix_fmt rgb48be out/frames/deeper.png\n'
                  'mv out/frames/deeper.png out/frames/frame-0.png\n')
        invoke(config, "test_product_candidate", {"files": {"render.sh": script.replace(pictures.ENCODE, pictures.ENCODE + deeper)}})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], row["bytes_equal"], row["difference"]["outputs"]),
                         ("different", "different", True, []))
        self.assertEqual((list(verdict["facts"]), verdict["facts"]["pix_fmt"][1], verdict["missing"], verdict["film"]),
                         (["pix_fmt"], "rgb48be", [], None))
        self.assertEqual(product_steps._pictures(row["difference"]["visual"]),
                         [{"output": FILM, "figures": {}, "facts": verdict["facts"]}])

    def test_a_picture_check_that_could_not_be_made_of_a_film_that_is_the_originals_is_not_compared(self):
        config, directory = self.sealed(self.block)

        def unsure(answer):
            answer["renders"]["candidate"]["commands"]["film"]["judged"] = {FILM: {"visual": {"error": "MediaError: no room"}}}

        watching, _ = sending(unsure)
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        row, = self.observation(config, found["artifact"])["commands"]
        self.assertEqual((found["outcome"], row["status"], row["reason"], row["unmeasured"], "difference" in row),
                         ("not_compared", "not_compared", "visual_unavailable", {FILM: "MediaError: no room"}, False))

    def test_a_candidate_whose_film_is_not_the_re_encode_of_its_pictures_is_different(self):
        config, directory = self.sealed(self.block)
        for variant in ("lower_quality", "other_pictures"):
            with self.subTest(variant=variant):
                invoke(config, "test_product_candidate", {"files": pictures.files(variant)})
                found = invoke(config, "compare_product", {"tier": "full"})
                verdict, row = self.verdict(config, found)
                # The pictures it left are the original's, to the last level: it is the film that is not theirs.
                self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"], verdict["missing"]),
                                 ("different", "different", False, {"held": False, "why": "re_encode_differs"}, []))
                self.assertEqual((verdict["share"], {figure["reading"] for figure in verdict["figures"].values()}), (0, {0}))
                self.assertEqual((found["commands"][0]["share"], found["commands"][0]["outside"]), (0, 0))

    def test_a_candidate_with_another_sound_is_measured_and_refused_by_its_film(self):
        config, directory = self.sealed(self.block)
        invoke(config, "test_product_candidate", {"files": self.changed("tools/score.py", *SCORE)})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        # Its pictures are the original's, to the last level. The original's step, run on them with the ORIGINAL's
        # sound, writes the original's film, and the candidate's is another: it is the film that refuses it, and
        # the candidate's own sound, which is not the original's, is named.
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"], verdict["missing"]),
                         ("different", "different", False, {"held": False, "why": "re_encode_differs", "paths": [SOUND]}, []))
        self.assertEqual((verdict["share"], {figure["reading"] for figure in verdict["figures"].values()}), (0, {0}))

    def test_of_a_reference_that_was_frozen_before_the_copies_were_kept_a_changed_file_the_encoder_reads_is_unmeasured(self):
        # A job that was frozen before the copies were kept: its renders said no modes of them, and its record of
        # the encoder step has none. Its step can only be run with the candidate's own files, and is not where
        # they are not the original's bytes.
        watching, _ = sending(without_modes)
        with watching:
            config, directory = self.sealed(self.block)
        recorded = json.loads((directory / "product" / "reference" / "film" / product.VISUAL).read_text())[FILM]
        self.assertEqual(sorted(recorded), ["inputs", "plan"])
        invoke(config, "test_product_candidate", {"files": self.changed("tools/score.py", *SCORE)})
        watching, sent = sending()
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        visual = sent[0][0][0]["against"]["film"][FILM]["visual"]
        self.assertEqual((visual["copies"], visual["modes"]), (None, None))
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"]),
                         ("different", "different", False, {"held": False, "why": "input_changed", "paths": [SOUND]}))
        self.assertNotIn("figures", verdict)  # the step that would be run again is not the original's: nothing else is done
        self.assertTrue({"share", "worst", "outside"}.isdisjoint(found["commands"][0]))
        # Nor is such a job asked whether a render whose film is the original's left its pictures: a candidate that
        # it kept before that was asked is what its comparisons are held as they were, and it goes on.
        invoke(config, "test_product_candidate", {"files": {"tools/score.py": (self.root / "tools" / "score.py").read_text(),
                                                            **pictures.files("one_missing")}})
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [told["status"] for told in found["commands"]]), ("identical", ["identical"]))

    def test_another_build_of_the_decoder_compares_a_job_that_is_held_by_its_pictures_as_the_sealed_one_does(self):
        config, directory = self.sealed(self.block)
        sealed, real = product.contract(directory), product_video.tools

        def other():
            return patch.object(product_video, "tools", side_effect=lambda env=None: {**real(env), "build": "0" * 64})

        # The original is its own reference for the other build too: the kept films are read again. (The batch of
        # another build cannot know the reference's film by its digest and measures its pictures: a verdict that
        # names no missing picture and no other facts says nothing against a film the job reads as the reference's.)
        with other():
            found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], [(told["status"], told["bytes_equal"]) for told in found["commands"]]),
                         ("identical", [("identical", True)]))
        self.assertEqual(self.observation(config, found["artifact"])["reference_tools"], sealed["tools"])
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        expected = self.verdict(config, invoke(config, "compare_product", {"tier": "full"}))[0]

        # ... and its two renders need not be one film for that build: the job is held by the pictures, not by them.
        def apart(answer):
            read = answer["renders"]["candidate"]["commands"]["film"]["reference"][FILM]
            read[1] = {**read[1], "digest": "0" * 64}

        for change in (None, apart):
            watching, _ = sending(change)
            with self.subTest(change=change), other(), watching:
                found = invoke(config, "compare_product", {"tier": "full"})
                verdict, row = self.verdict(config, found)
                self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"], verdict["figures"]),
                                 ("within_bounds", "within_bounds", True, {"held": True, "why": None}, expected["figures"]))


class EncoderFilesTests(Pictured):
    """What a candidate does to the files the encoder step reads beside the pictures.

    The first two jobs are of the pictures project with its encoder's command in a script of the
    tree (product_pictures' ``script``), as the shot of a real run had it: there the author of the
    script's unit shortened it, the film came out the same, the job kept the change,
    and from then on no candidate whose pictures differed was measured (``input_changed``, naming
    the script) for the rest of the job."""

    def scripted(self):
        shutil.rmtree(self.root)
        self.block = pictures.project(self.root, script=True)
        self.head = pictures.head(self.root)
        return self.sealed(self.block)

    def script(self, variant):
        """{the script's path: its text as the candidate ``variant`` has it}."""
        text = (self.root / pictures.SCRIPT).read_text()
        for old, new in pictures.SCRIPT_VARIANTS[variant]:
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        return {pictures.SCRIPT: text}

    def test_a_kept_change_of_the_encoder_s_script_leaves_the_candidates_after_it_measured(self):
        config, directory = self.scripted()
        recorded = json.loads((directory / "product" / "reference" / "film" / product.VISUAL).read_text())[FILM]
        self.assertEqual(recorded["plan"]["inputs"], [pictures.SCRIPT, SOUND])
        kept = product.render_directory(directory, "film", 1) / COPIES / "0"
        self.assertEqual(kept.read_text(), (self.root / pictures.SCRIPT).read_text())
        # The script is shortened: the same command, the same film. Such a candidate is the
        # reference's film and is never measured; a job keeps it.
        invoke(config, "test_product_candidate", {"files": self.script("shorter")})
        self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "identical")
        # The next candidate stands on that change and differs in a scene, within the bounds. It is measured, and
        # its film is what the ORIGINAL's script writes of its pictures.
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"], verdict["missing"]),
                         ("within_bounds", "within_bounds", True, {"held": True, "why": None}, []), verdict)
        self.assertTrue(0 < verdict["share"] <= 1, verdict)
        # The kept script is the original's still, whatever was run with it.
        self.assertEqual(kept.read_text(), (self.root / pictures.SCRIPT).read_text())
        self.assertNotEqual(kept.read_text(), self.script("shorter")[pictures.SCRIPT])

    def test_a_change_of_the_encoder_s_script_that_makes_another_film_is_refused_by_the_film(self):
        config, directory = self.scripted()
        invoke(config, "test_product_candidate", {"files": self.script("lower_quality")})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        # The pictures are the original's, to the last level: the original's script writes the original's film of
        # them, and the candidate's own, of a lower quality, is another.
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"], verdict["missing"]),
                         ("different", "different", False,
                          {"held": False, "why": "re_encode_differs", "paths": [pictures.SCRIPT]}, []))
        self.assertEqual((verdict["share"], {figure["reading"] for figure in verdict["figures"].values()}), (0, {0}))

    def test_a_file_that_a_step_of_the_candidate_s_render_writes_with_other_bytes_and_the_same_film_is_no_difference(self):
        # The sound is written by a step of the render before the encoder's, and the encoder reads it. A candidate
        # whose score tool writes the same sound into a file of other bytes has the reference's film ...
        config, directory = self.sealed(self.block)
        padded = self.changed("tools/score.py", *pictures.PADDED_SCORE)
        invoke(config, "test_product_candidate", {"files": padded})
        self.assertEqual(invoke(config, "compare_product", {"tier": "full"})["outcome"], "identical")
        # ... and with a scene that differs within the bounds it is measured by its pictures, and held.
        invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], row["status"], verdict["within"], verdict["film"]),
                         ("within_bounds", "within_bounds", True, {"held": True, "why": None}), verdict)

    def test_a_kept_copy_that_is_not_what_was_recorded_of_it_is_an_error_and_no_verdict(self):
        config, directory = self.sealed(self.block)
        kept = product.render_directory(directory, "film", 1) / COPIES / "0"
        data, mode = kept.read_bytes(), kept.stat().st_mode & 0o7777

        def unsaid(note):
            """A candidate that differs within the bounds is compared: nothing is said of it, and the row keeps why."""
            invoke(config, "test_product_candidate", {"files": {**pictures.files("changed"), "notes.txt": note}})
            watching, sent = sending()
            with watching:
                found = invoke(config, "compare_product", {"tier": "full"})
            # The job named the copies (its record says that they were kept): never the rule of a job without them.
            self.assertEqual(sent[0][0][0]["against"]["film"][FILM]["visual"]["copies"], {SOUND: str(kept)}, note)
            verdict, row = self.verdict(config, found)
            self.assertEqual((found["outcome"], verdict, row["status"], row["reason"], "difference" in row),
                             ("not_compared", None, "not_compared", "visual_unavailable", False), (note, row))
            self.assertIn("the kept files of the encoder step are not what the reference recorded of them", row["unmeasured"][FILM])

        # Another mode (a script could not be started any more): an error, where a verdict would fail the candidate.
        kept.chmod(mode ^ 0o100)
        unsaid("the copy has another mode")
        kept.chmod(mode)
        # Other bytes.
        kept.write_bytes(data + b"\0")
        unsaid("the copy has other bytes")
        # The copies' directory is gone as a whole.
        shutil.rmtree(kept.parent)
        unsaid("the copies are gone")
        # With the copy as it was kept, the same candidate is measured and held.
        kept.parent.mkdir()
        kept.write_bytes(data)
        kept.chmod(mode)
        invoke(config, "test_product_candidate", {"files": {"notes.txt": "the copy is what was recorded"}})
        found = invoke(config, "compare_product", {"tier": "full"})
        verdict, row = self.verdict(config, found)
        self.assertEqual((found["outcome"], verdict["within"], verdict["film"]), ("within_bounds", True, {"held": True, "why": None}))


class ExactTests(compare_tests.Sealed):
    """Jobs of the sample film, whose frames reach the encoder through a pipe: never compared by pictures."""

    def stable(self, sealed):
        """A contract without what two captures of one original do not share: the block and what was asked,
        the seconds a render took, and the memory its processes held where a look found them (a render that
        lasts past the launcher's first look says megabytes more or less each time, a shorter one nothing)."""
        kept = {key: value for key, value in copy.deepcopy(sealed).items()
                if key not in ("block", "block_sha256", "acceptance", "acceptance_from", "acceptance_said")}
        for found in kept["commands"].values():
            found["reference"].pop("seconds")
            found["reference"].pop(runs.MEMORY_PEAK, None)
        return kept

    def test_the_sample_film_is_frozen_exact_and_its_contract_says_why_it_is_not_compared_by_pictures(self):
        watching, sent = sending()
        with watching:
            config, directory, captured = self.frozen()
        why = "no_pictures" if product_trace.usable()[0] else "no_trace"
        # Neither command's film is held by pictures. The mode is one for the job, and the reason is the first
        # output's in the block's order, the quick command's: the answer names that command and that output, and
        # not the film's.
        because = product.NOT_VISUAL[why] + " (command film-small, output %s)" % SMALL
        self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "because", "from", "renders")},
                         {"outcome": "captured", "match": "exact", "asked": "visual", "why": why,
                          "because": because, "from": named("film-small", SMALL, "1"), "renders": 2})
        sealed = product.contract(directory)
        self.assertEqual((sealed["match"], sealed["acceptance"]),
                         ("exact", {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": why}))
        self.assertEqual(set(sealed), CONTRACT | {"acceptance", "acceptance_from", "acceptance_said"})
        # The contract names it, and keeps a sentence of every render's record that holds no comparison, the
        # reason's first: a record that is a bare code is said in the reason's own words.
        self.assertEqual((sealed["acceptance_from"], sealed["acceptance_said"]),
                         (named("film-small", SMALL, "1"), [sentence(name, film, number, why) for name, film in (
                             ("film-small", SMALL), ("film", FILM)) for number in ("1", "2")]))
        # The first render was asked for the pictures; the second is told that there are none, and looks for none.
        (first, _, one), (second, _, two) = sent
        self.assertIs(first[0]["visual"], True)
        self.assertEqual((second[0]["visual"], second[0]["visual_packs"]),
                         ({"film-small": {SMALL: {"why": why}}, "film": {FILM: {"why": why}}},
                          {"film-small": {SMALL: []}, "film": {FILM: []}}))
        self.assertEqual([answer["renders"][number]["commands"][name]["visual"] for number, answer in (("1", one), ("2", two))
                          for name in ("film-small", "film")],
                         [{SMALL: {"why": why}}, {FILM: {"why": why}}] * 2)
        for name in ("film", "film-small"):
            self.assertNotIn("visual", sealed["commands"][name]["reference"])
            self.assertFalse((directory / "product" / "reference" / name / product.VISUAL).exists())
            self.assertEqual((packs(directory, name), copies(directory, name)), ({}, {}))
        self.assertEqual(self.events(directory)[-1], ("product_reference", ["product_reference_kept", "product_match_exact"]))
        kept = messages(directory)[-1]
        self.assertIn("the same film each time: candidates are compared exactly, not by the pictures the encoder reads as it "
                      "asked: " + because + ". The renders read", kept)
        self.assertEqual(invoke(config, "seal_contract")["match"], "exact")
        self.assertIn("2 commands with a reference, compared exactly, not by the pictures the encoder reads as it asked: "
                      + because + "; ", messages(directory)[-1])
        # ... and neither event names the film, whose record says the same and came second.
        self.assertFalse([message for message in (kept, messages(directory)[-1]) if "command film," in message or FILM in message])
        self.assertEqual(execution._read(directory / "verification-bundle.json")["product"]["match"], "exact")

    def test_a_job_that_asks_to_be_compared_exactly_is_frozen_and_compared_as_it_always_was(self):
        block = {**json.loads(sample.PRODUCT.read_text()), "accept": "exact"}
        watching, sent = sending()
        with watching:
            config, directory, captured = self.frozen(block)
        self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "because")},
                         {"outcome": "captured", "match": "exact", "asked": "exact", "why": None, "because": None})
        # No render is asked for pictures, and none says anything of them.
        self.assertEqual([sorted({"visual", "visual_packs"} & set(entry)) for renders, _, _ in sent for entry in renders], [[], []])
        self.assertFalse(any("visual" in record for _, _, answer in sent for found in answer["renders"].values()
                             for record in found["commands"].values()))
        sealed = product.contract(directory)
        self.assertEqual((sealed["acceptance"], set(sealed)), (EXACT, CONTRACT | {"acceptance"}))
        self.assertEqual(messages(directory)[-1].partition(": candidates are compared ")[2].partition(" The renders read")[0],
                         "exactly.")
        # The contract is the one of a job that asks for nothing, apart from what was asked.
        _, other, _ = self.frozen()
        self.assertEqual(self.stable(sealed), self.stable(product.contract(other)))
        self.assertEqual(invoke(config, "seal_contract")["match"], "exact")
        self.assertIn("2 commands with a reference, compared exactly; ", messages(directory)[-1])
        # Its rows are what they were: where the films differ and how far, no pictures, no share of a bound.
        invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *compare_tests.SCENE_B)})
        watching, sent = sending()
        with watching:
            found = invoke(config, "compare_product", {"tier": "full"})
        entry = sent[0][0][0]
        self.assertEqual((sorted(entry["against"]["film"][FILM]), entry["confirm"]),
                         (["digests", "envelope", "media", "sha256"], False))
        self.assertEqual((found["outcome"], found["match"]), ("different", "exact"))
        told, = found["commands"]
        self.assertEqual(sorted(told), ["bytes_equal", "first", "frames_differing", "id", "seconds", "segments", "status", "tier"])
        row, = self.observation(config, found["artifact"])["commands"]
        self.assertEqual((row["status"], sorted(row["difference"])),
                         ("different", ["equal", "magnitude", "outputs", "segments", "streams", "structure"]))
        self.assertEqual(self.observation(config, found["artifact"])["tails"], {})

    def test_a_comparison_says_the_first_of_the_outcomes_that_one_of_its_rows_has(self):
        self.assertEqual(product.OUTCOMES, ("not_built", "different", "not_compared", "within_tolerance", "within_bounds", "identical"))
        self.assertTrue(set(product.OUTCOMES) < set(product.STATUSES))
        config, directory = self.sealed({**json.loads(sample.PRODUCT.read_text()), "accept": "exact"})
        tools = product.contract(directory)["tools"]
        for statuses, outcome in ((("within_bounds", "identical"), "within_bounds"), (("within_bounds", "within_bounds"), "within_bounds"),
                                  (("within_tolerance", "within_bounds"), "within_tolerance"),
                                  (("within_bounds", "not_compared"), "not_compared"), (("different", "within_bounds"), "different"),
                                  (("within_bounds", "failed"), "different"), (("not_built", "within_bounds"), "not_built")):
            rows = iter(statuses)
            with self.subTest(statuses=statuses), \
                    patch.object(runs, "send", return_value={"renders": {"candidate": {"commands": {}}}, "tools": tools, "node": None}), \
                    patch.object(product, "_row", side_effect=lambda job, sealed, command, *more: {
                        "id": command["id"], "tier": command["tier"], "status": next(rows)}):
                found = invoke(config, "compare_product", {"commands": ["film-small", "film"]})
            self.assertEqual((found["outcome"], [row["status"] for row in found["commands"]]), (outcome, list(statuses)))
            self.assertEqual(self.events(directory)[-1], ("product_compare", ["product_" + outcome]))


# The rules, on records made by hand: what a render's record of an output's pictures can say, and what a batch
# can say of a candidate's.

PACK = {"pictures": 48, "picture": "64x32", "pix_fmt": "rgb24", "format": "png_pipe", "sha256": "a" * 64, "bytes": 4096}
PLAN = {"step": 7, "cwd": ".", "runs": [{"argv": ["ffmpeg"]}], "channels": {}, "pictures": ["out/frames/frame-0.png"],
        "inputs": [SOUND]}
BLOCK = {"kind": "video", "commands": [{"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": [SMALL]},
                                       {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": [FILM]}]}
ONE = {**BLOCK, "commands": BLOCK["commands"][1:]}
WITHIN = {"within": True, "bounds": 1, "share": 0.4, "worst": "mean_pixel", "pictures": 48,
          "figures": {"mean_pixel": {"reading": 0.4, "bound": 1.0, "share": 0.4, "frames": [3], "outside": []}},
          "film": {"held": True, "why": None}, "missing": [], "nearest": 1, "similarity": None, "evidence": []}
UNMEASURED = {"within": False, "film": {"held": False, "why": "re_encode_differs"}, "missing": [], "nearest": None,
              "similarity": None, "evidence": []}


def pictured(**more):
    """What a render's record says of an output whose film can be held by its pictures, with ``more`` over it."""
    return {"plan": copy.deepcopy(PLAN), "pack": dict(PACK), "inputs": {SOUND: "b" * 64}, "repeatable": True, "own": [], **more}


def rendered(*films, small=None):
    """The renders of a capture by number, from what each one's record says of the film's pictures (None: the
    record says nothing of pictures); ``small``: what every render says of the small film's."""
    return {str(number): {"commands": {
        "film": {"status": "rendered", **({} if found is None else {"visual": {FILM: found}})},
        "film-small": {"status": "rendered", "visual": {SMALL: pictured() if small is None else small}}}}
        for number, found in enumerate(films, 1)}


def report(*streams, structure=()):
    """A comparison of two fingerprints (product._report's): ``streams`` are (the output, the stream's number,
    its type, the ranges of units that differ) or a whole entry."""
    return {"equal": False, "structure": list(structure),
            "streams": [found if isinstance(found, dict) else
                        {"output": found[0], "stream": found[1], "type": found[2], "units": [48, 48], "equal": 48,
                         "differs": [list(span) for span in found[3]], "first": None, "timing": []} for found in streams]}


FRAMES = report((FILM, 0, "video", [(0, 23)]), (FILM, 1, "audio", []))  # the frames of the picture differ, and nothing else


def sentence(command, path, number, why, more=None):
    """One of the owner's sentences of a job that is not compared by its pictures: which output of which command,
    in which render, why, and what the record said of it (of a bare code: the reason's own words)."""
    return "%s %s, render %s (%s): %s" % (command, path, number, why, more or product.NOT_VISUAL[why])


def named(command, path, number):
    """Which output of which command, in which render, gave a job its reason, as the rule and the contract say it."""
    return {"command": command, "output": path, "render": number}


class AcceptanceRuleTests(unittest.TestCase):
    def test_every_reason_has_its_words_and_a_record_says_its_own(self):
        self.assertEqual(set(product.NOT_VISUAL), set(product_contract.WHYS))
        for found, why in ((pictured(), None), ({"why": "no_pictures"}, "no_pictures"),
                           ({"why": "no_encoder_command"}, "no_encoder_command"),
                           ({"why": "encoder_not_repeatable", "encoder": {"status": "failed"}}, "encoder_not_repeatable"),
                           ({"why": "pictures_unreadable", "said": "no picture"}, "pictures_unreadable"),
                           ({"plan": {"why": "no_pictures"}}, "no_pictures"),
                           # What could not be found out where the render ran is nothing of the original's.
                           ({"error": "the decoder did not run"}, "not_measured"),
                           # A record that names no reason is read by what it lacks.
                           (None, "no_trace"), ({}, "no_trace"), ("no record", "no_trace"), ({"why": "a new word"}, "no_trace"),
                           (pictured(why="a new word"), "no_trace"),  # a reason this does not know is no yes
                           (pictured(pack=None), "pictures_unreadable"), (pictured(inputs=None), "pictures_unreadable"),
                           (pictured(repeatable=False), "encoder_not_repeatable"), (pictured(repeatable=1), "encoder_not_repeatable")):
            with self.subTest(found=found):
                self.assertEqual(product._why(found), why)

    def test_a_job_is_compared_by_pictures_where_every_render_of_every_output_holds_them(self):
        names = ["1", "2"]
        self.assertEqual(product._acceptance(BLOCK, rendered(pictured(), pictured()), names, {}, "exact"), VISUAL)
        self.assertEqual(product._not_visual(BLOCK, rendered(pictured(), pictured()), names, {}, "exact"), (None, [], None))
        # A job that asks to be compared exactly is, whatever its renders say, and gives no reason.
        for renders in (rendered(pictured(), pictured()), rendered({"why": "no_pictures"}, None), {}):
            self.assertEqual(product._acceptance({**BLOCK, "accept": "exact"}, renders, names, {}, "exact"), EXACT)

        def exact(renders, block=BLOCK, match="exact", **more):
            why, said, cause = product._not_visual(block, renders, names, {}, match, **more)
            self.assertEqual(product._acceptance(block, renders, names, {}, match, **more),
                             {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": why})
            return why, said, cause

        # One render of one output that does not hold them is enough, the second as the first. The whole job is
        # then exact by that one output, which is named with its command and its render: in the first sentence
        # (of a bare code, with the reason's own words) and as the block's own names.
        self.assertEqual(exact(rendered({"why": "no_pictures"}, {"why": "no_pictures"})),
                         ("no_pictures", [sentence("film", FILM, number, "no_pictures") for number in names],
                          named("film", FILM, "1")))
        # (the second command's output, where the first command's is held by its pictures: the second is named)
        self.assertEqual(exact(rendered(pictured(), {"why": "no_encoder_command"})),
                         ("no_encoder_command", [sentence("film", FILM, "2", "no_encoder_command")], named("film", FILM, "2")))
        # (the quick command's, where the film's is held by its pictures: the quick command is named)
        self.assertEqual(exact(rendered(pictured(), pictured(), small={"why": "no_pictures"})),
                         ("no_pictures", [sentence("film-small", SMALL, number, "no_pictures") for number in names],
                          named("film-small", SMALL, "1")))
        # A render whose record says nothing of pictures was not traced, or not asked.
        self.assertEqual(exact(rendered(pictured(), None)),
                         ("no_trace", [sentence("film", FILM, "2", "no_trace")], named("film", FILM, "2")))
        # A block with a space is not, whatever its renders say: a reason of the whole job, which names no output.
        self.assertEqual(exact(rendered(pictured(), pictured()), {**BLOCK, "space": {"values": [16, 24]}}),
                         ("hidden_values", [], None))
        # The reason is the first one, in the order of the commands and their outputs: the small film's.
        why, said, cause = exact(rendered({"why": "no_encoder_command"}, pictured(), small={"why": "no_pictures"}))
        self.assertEqual((why, said[0], cause, said[-1]),
                         ("no_pictures", sentence("film-small", SMALL, "1", "no_pictures"), named("film-small", SMALL, "1"),
                          sentence("film", FILM, "1", "no_encoder_command")))
        # ... but what could not be found out is the reason only where the original itself gives none: the
        # original's own reason and its output are the first sentence, whatever stands before it in the block.
        unknown = {"error": "TimeoutError: no time left"}
        self.assertEqual(exact(rendered(pictured(), {"why": "no_encoder_command"}, small=unknown)),
                         ("no_encoder_command", [sentence("film", FILM, "2", "no_encoder_command"),
                                                 sentence("film-small", SMALL, "1", "not_measured", "TimeoutError: no time left"),
                                                 sentence("film-small", SMALL, "2", "not_measured", "TimeoutError: no time left")],
                          named("film", FILM, "2")))
        self.assertEqual(exact(rendered(pictured(), unknown)),
                         ("not_measured", [sentence("film", FILM, "2", "not_measured", "TimeoutError: no time left")],
                          named("film", FILM, "2")))

    def test_every_reason_that_one_output_gives_is_said_first_with_its_command_its_output_and_its_render(self):
        for found, why, more in (
                ({"why": "no_pictures"}, "no_pictures", None), ({"why": "no_encoder_command"}, "no_encoder_command", None),
                (None, "no_trace", None), ({"why": "encoder_not_repeatable"}, "encoder_not_repeatable", None),
                (pictured(repeatable=False), "encoder_not_repeatable", None), (pictured(pack=None), "pictures_unreadable", None),
                ({"why": "pictures_unreadable", "said": "no picture"}, "pictures_unreadable", "no picture"),
                ({"error": "the decoder did not run"}, "not_measured", "the decoder did not run")):
            with self.subTest(found=found):
                self.assertEqual(product._not_visual(BLOCK, rendered(pictured(), found), ["1", "2"], {}, "exact"),
                                 (why, [sentence("film", FILM, "2", why, more)], named("film", FILM, "2")))
        # (no_trace is also a render that was traced and did what a trace does not follow: the words say both)
        self.assertEqual(sentence("film", FILM, "2", "no_trace"), "film %s, render 2 (no_trace): the render was not traced, or did "
                         "what a trace does not follow, so the step that wrote the film is not known; a browser's own sandbox "
                         "is such a thing, and can be turned off inside the job's sandbox" % FILM)

    def test_a_reason_the_project_can_do_something_about_says_what_and_a_record_says_what_it_knows_beyond_the_code(self):
        # Every reason of the render's own shape says, after the reason, what a render does that is compared by its
        # pictures: one clause, which the trial's answer and the freeze's events carry with it.
        for why in ("no_pictures", "pictures_removed", "pictures_outside", "film_joined", "film_changed", "input_from_pictures",
                    "no_trace"):
            reason, _, advice = product.NOT_VISUAL[why].partition("; ")
            self.assertTrue(reason and advice, why)
            self.assertRegex(advice, r"^(a render|where those are its frames, a render|a browser's own sandbox) ", why)
            self.assertEqual(product._why({"why": why}), why)
        # What the trace did not follow, where the record names it (the plan's answer does, product_encode.plan), in
        # the owner's sentence; a record without it is said in the reason's own words, as before.
        for unseen, said in (
                (["io_uring"], "the render did what a trace does not follow: it used io_uring"),
                (["chroot", "mount"], "the render did what a trace does not follow: it changed its root directory, it mounted a "
                                      "file system (a browser's own sandbox does this, and it can be turned off inside the job's "
                                      "sandbox)"),
                (["orphans"], "the render did what a trace does not follow: it had processes whose start the trace does not show"),
                (["a new kind"], "the render did what a trace does not follow: a new kind")):
            found = {"why": "no_trace", "unseen": unseen}
            self.assertEqual((product._why(found), product._spoken(found)), ("no_trace", said))
            self.assertEqual(product._not_visual(BLOCK, rendered(pictured(), found), ["1", "2"], {}, "exact"),
                             ("no_trace", [sentence("film", FILM, "2", "no_trace", said)], named("film", FILM, "2")))
        for found in ({"why": "no_trace"}, {"why": "no_trace", "unseen": []}, {"why": "no_trace", "unseen": "mount"}):
            self.assertIsNone(product._spoken(found), found)
        # A film that was changed after its step wrote it: the step repeats, and its film is not the render's.
        changed = {"why": "film_changed", "encoder": {"status": "encoded", "digest": "0" * 64}}
        self.assertEqual((product._why(changed), product._spoken(changed)),
                         ("film_changed", "the step that read the pictures, run again, wrote the same film each time, which is "
                                          "not the film at the declared place"))
        # None of it is in the words an event or the answer says: those are the reason's own.
        contract = {"match": "exact", "commands": {}, "acceptance_from": named("film", FILM, "1"),
                    "acceptance": {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "no_trace"}}
        self.assertEqual(product._because(contract), product.NOT_VISUAL["no_trace"] + " (command film, output %s)" % FILM)

    def test_the_events_and_the_answer_name_the_command_and_the_output_of_the_reason_and_nothing_a_render_printed(self):
        refused = {"asked": "visual", "mode": "exact", "bounds": None, "at": None}
        # The second command's film is the reason, and its record holds what the encoder printed: the owner's
        # sentence keeps that; the words of the events and of the answer name the command and the output alone.
        printed = {"why": "encoder_not_repeatable", "encoder": {"status": "failed", "exit_code": 1, "output_tail": {
            "stdout": "", "stderr": "a line the encoder printed\n"}}}
        why, said, cause = product._not_visual(BLOCK, rendered(pictured(), printed), ["1", "2"], {}, "exact")
        self.assertEqual((why, cause, said), ("encoder_not_repeatable", named("film", FILM, "2"), [sentence(
            "film", FILM, "2", why, "the step that wrote the film, run again, ended as failed (exit code 1): a line the encoder printed")]))
        contract = {"match": "exact", "commands": {}, "acceptance": {**refused, "why": why}, "acceptance_from": cause,
                    "acceptance_said": said}
        because = product._because(contract)
        self.assertEqual(because, product.NOT_VISUAL[why] + " (command film, output %s)" % FILM)
        self.assertEqual(product._how(contract), "exactly, not by the pictures the encoder reads as it asked: " + because)
        self.assertFalse([word for word in ("film-small", SMALL, "printed", "exit code", "ended as") if word in because])
        # The quick command's film is the reason: it is the one named, and the film is not.
        why, said, cause = product._not_visual(BLOCK, rendered(pictured(), pictured(), small={"why": "no_pictures"}),
                                               ["1", "2"], {}, "exact")
        contract = {"match": "exact", "commands": {}, "acceptance": {**refused, "why": why}, "acceptance_from": cause}
        self.assertEqual(product._because(contract), product.NOT_VISUAL["no_pictures"] + " (command film-small, output %s)" % SMALL)
        self.assertFalse([word for word in ("command film,", FILM) if word in product._how(contract)])
        # A reason of the whole job names nothing; a job that is compared as it asked has no reason to say.
        for why in ("hidden_values", "not_measured", "sound_not_repeatable"):
            self.assertEqual(product._because({"match": "exact", "commands": {}, "acceptance": {**refused, "why": why}}),
                             product.NOT_VISUAL[why])
        for contract in ({"match": "exact", "commands": {}, "acceptance": EXACT}, {"match": "exact", "commands": {}},
                         {"match": "visual", "commands": {}, "acceptance": VISUAL}):
            self.assertIsNone(product._because(contract))

    def test_the_renders_of_the_original_have_to_give_the_encoder_the_same_pictures_and_the_same_other_files(self):
        names = ["1", "2", "3"]
        for change, why, said in (
                ({"inputs": {SOUND: "c" * 64}}, "encoder_not_repeatable",
                 "the step that wrote the film was not given the files an earlier render gave it: " + SOUND),
                ({"inputs": {SOUND: "b" * 64, "out/list.txt": "d" * 64}}, "encoder_not_repeatable",
                 "the step that wrote the film was not given the files an earlier render gave it: out/list.txt"),
                ({"inputs": {}}, "encoder_not_repeatable",
                 "the step that wrote the film was not given the files an earlier render gave it: " + SOUND),
                ({"pack": {**PACK, "pictures": 47}}, "pictures_unreadable",
                 "its pictures are not what an earlier render's are: pictures 48 and 47"),
                ({"pack": {**PACK, "picture": "32x16", "pix_fmt": "rgba"}}, "pictures_unreadable",
                 "its pictures are not what an earlier render's are: picture 64x32 and 32x16, pix_fmt rgb24 and rgba")):
            with self.subTest(change=change):
                self.assertEqual(product._not_visual(ONE, rendered(pictured(), pictured(), pictured(**change)), names, {}, "exact"),
                                 (why, ["film %s, render 3 (%s): %s" % (FILM, why, said)], named("film", FILM, "3")))
        # The bytes of a pack and how far its pictures lie from an earlier render's are what a bound is for.
        apart = pictured(pack={**PACK, "sha256": "e" * 64, "bytes": 5000}, own=[{"mean_pixel": 0.9}])
        self.assertEqual(product._not_visual(ONE, rendered(pictured(), apart, apart), names, {}, "exact"), (None, [], None))

    def test_renders_whose_films_differ_in_more_than_the_frames_of_the_picture_are_not_compared_by_pictures(self):
        # (renders of other pictures each: packs of other bytes, as far apart as a bound is for)
        others = [pictured(pack={**PACK, "sha256": letter * 64}) for letter in "ef"]
        names, renders = ["1", "2", "3"], rendered(pictured(), *others)
        files = {"film": {FILM: ["first", "second", "third"]}}
        sound = report((None, 0, "video", [(24, 47)]), (None, 1, "audio", [(0, 9)]))
        frames = report((None, 0, "video", [(24, 47)]), (None, 1, "audio", []))
        # (the render whose film differs from the first's in more is the one named: here the third)
        for reports, found in (([frames, frames], (None, [], None)), ([frames, sound], (
                "sound_not_repeatable", [sentence("film", FILM, "3", "sound_not_repeatable")], named("film", FILM, "3")))):
            with self.subTest(why=found[0]), patch.object(product_video, "compare", side_effect=reports) as compared:
                self.assertEqual(product._not_visual(ONE, renders, names, files, "tolerance"), found)
                self.assertEqual([call.args for call in compared.call_args_list], [("first", "second"), ("first", "third")])
        # The SAME pictures (packs of the same bytes) and another film: the step that wrote the film made two
        # films of them, whatever each render's own step wrote when it was run again. An encoder that repeats
        # most of the time is not sealed, or honest candidates would be refused by chance.
        same = {"equal": True, "structure": [], "streams": []}
        told = ["film %s, render 3 (encoder_not_repeatable): its pictures are the first render's, byte for byte, and its "
                "film is another: the step that wrote the film does not repeat" % FILM]
        for third, reports, found in ((pictured(), [frames, frames], ("encoder_not_repeatable", told, named("film", FILM, "3"))),
                                      (pictured(), [frames, same], (None, [], None)),  # the render of other pictures differs
                                      (pictured(), [same, same], (None, [], None)),
                                      (others[1], [frames, frames], (None, [], None))):
            with self.subTest(third=third["pack"]["sha256"][:1], reports=[report["equal"] for report in reports]), \
                    patch.object(product_video, "compare", side_effect=reports):
                self.assertEqual(product._not_visual(ONE, rendered(pictured(), others[0], third), names, files, "tolerance"), found)
        # EVERY pair, not each render against the first alone: the first render has other pictures, and the second
        # and the third made two films of the same ones. (Their two films are compared with each other only then.)
        pair = [told[0].replace("the first render's", "render 2's")]
        for reports, found in (([frames, frames, frames], ("encoder_not_repeatable", pair, named("film", FILM, "3"))),
                               ([frames, frames, same], (None, [], None))):
            with self.subTest(pair=reports[2]["equal"]), patch.object(product_video, "compare", side_effect=reports) as compared:
                self.assertEqual(product._not_visual(ONE, rendered(pictured(), others[0], others[0]), names, files, "tolerance"), found)
                self.assertEqual([call.args for call in compared.call_args_list],
                                 [("first", "second"), ("first", "third"), ("second", "third")])
        # Where more than one render has the first render's pictures and another film, one sentence is said, and it
        # names the earliest of them: the render an owner finds the two films of the same pictures at first.
        with patch.object(product_video, "compare", side_effect=[frames, frames]):
            self.assertEqual(product._not_visual(ONE, rendered(pictured(), pictured(), pictured()), names, files, "tolerance"),
                             ("encoder_not_repeatable", [told[0].replace("render 3", "render 2")], named("film", FILM, "2")))
        # Packs that name no bytes are not packs of the same bytes: they prove nothing of the step, and the rule
        # ends in no error (a trial's forecast gives it records of one render, made before a pack is kept).
        unnamed = pictured(pack={key: value for key, value in PACK.items() if key != "sha256"})
        with patch.object(product_video, "compare", side_effect=[frames, frames]):
            self.assertEqual(product._not_visual(ONE, rendered(unnamed, unnamed, unnamed), names, files, "tolerance"),
                             (None, [], None))
        with patch.object(product_video, "compare", side_effect=AssertionError("compared")):  # a render without the film
            self.assertEqual(product._not_visual(ONE, renders, names, {"film": {FILM: ["first", None, "third"]}}, "tolerance"),
                             ("sound_not_repeatable", [sentence("film", FILM, "2", "sound_not_repeatable")], named("film", FILM, "2")))
        # Films of more renders than there are records of (a trial's forecast: one render's records, two renders'
        # films): the render is named by its place.
        with patch.object(product_video, "compare", side_effect=[sound]):
            self.assertEqual(product._not_visual(ONE, rendered(pictured()), ["1"], {"film": {FILM: ["first", "second"]}}, "tolerance"),
                             ("sound_not_repeatable", [sentence("film", FILM, "2", "sound_not_repeatable")], named("film", FILM, "2")))
        # Renders that gave no reference: their structure differs, or nothing was found out of the original. The
        # capture itself says which command has none; the reason is of the whole job and names no output.
        for problems, why in (([{"command": "film", "status": "product_not_reproducible", "path": FILM}], "sound_not_repeatable"),
                              ([{"status": "other_node_kind"}], "not_measured"), ([], "not_measured")):
            self.assertEqual(product._not_visual(ONE, renders, names, {}, None, problems), (why, [], None))
        # A render that did not end as one says nothing of the pictures: the capture says why it has no reference.
        failed = rendered(pictured(), pictured())
        failed["2"]["commands"]["film"] = {"status": "failed"}
        self.assertEqual(product._not_visual(ONE, failed, ["1", "2"], {}, None, [{"status": "render_failed"}]),
                         ("not_measured", [], None))
        self.assertEqual(product._not_visual(ONE, {"1": failed["1"]}, ["1", "2"], {}, None, [{"status": "other_node_kind"}]),
                         ("not_measured", [], None))
        # A reason the original's records give stands in such a capture too.
        self.assertEqual(product._not_visual(ONE, rendered({"why": "no_pictures"}, pictured()), ["1", "2"], {}, None, [])[0],
                         "no_pictures")

    def test_what_a_record_says_beyond_its_reason_is_kept_for_the_owner_as_at_most_five_short_sentences(self):
        for found, said in (
                ({"why": "no_pictures"}, None), (pictured(), None), (None, None),
                ({"error": "TimeoutError:  the batch's\ntime has ended"}, "TimeoutError: the batch's time has ended"),
                ({"why": "pictures_unreadable", "said": "x" * 2 * product.SENTENCE}, "x" * product.SENTENCE),
                ({"why": "encoder_not_repeatable", "encoder": {"status": "encoded", "exit_code": 0, "digest": "f" * 64}},
                 "the step that wrote the film, run again, wrote another film than the render's"),
                ({"why": "encoder_not_repeatable", "encoder": {"status": "timed_out", "reason": "budget_exhausted",
                                                               "output_tail": {"stdout": "frame 3\n\n", "stderr": ""}}},
                 "the step that wrote the film, run again, ended as timed_out (reason budget_exhausted): frame 3"),
                ({"why": "encoder_not_repeatable", "encoder": {"status": "output_missing", "exit_code": 0, "why": "not_decodable"}},
                 "the step that wrote the film, run again, ended as output_missing (exit code 0, why not_decodable)")):
            with self.subTest(found=found):
                self.assertEqual(product._spoken(found), said)
        block = {**ONE, "commands": [{**ONE["commands"][0], "outputs": ["out/%d.mp4" % number for number in range(4)]}]}
        unknown = {"error": "the decoder did not run"}
        record = {"status": "rendered", "visual": {path: unknown for path in block["commands"][0]["outputs"]}}
        renders = {number: {"commands": {"film": record}} for number in ("1", "2")}
        why, said, cause = product._not_visual(block, renders, ["1", "2"], {}, "exact")
        self.assertEqual((why, len(said), said[0], said[-1], cause),
                         ("not_measured", product.MAX_TOLD, "film out/0.mp4, render 1 (not_measured): the decoder did not run",
                          "film out/2.mp4, render 1 (not_measured): the decoder did not run", named("film", "out/0.mp4", "1")))

    def test_each_render_of_the_original_is_asked_for_the_pictures_or_told_what_the_first_found(self):
        incoming = Path("/kept")
        for block in ({**BLOCK, "accept": "exact"}, {**BLOCK, "space": {"values": [16, 24]}}):
            for renders in (None, rendered(pictured())):
                self.assertEqual(product._asking(block, incoming, renders), {})
        self.assertEqual(product._asking(BLOCK, incoming), {"visual": True})
        # A later render: the step the first found of each output, or why it found none, and the packs that were made.
        told = product._asking(BLOCK, incoming, rendered(pictured(), {"why": "pictures_unreadable"}, small={"why": "no_pictures"}))
        self.assertEqual(told, {
            "visual": {"film-small": {SMALL: {"why": "no_pictures"}}, "film": {FILM: PLAN}},
            "visual_packs": {"film-small": {SMALL: []}, "film": {FILM: [str(incoming / "1" / "film" / KEPT)]}}})
        both = product._asking(ONE, incoming, rendered(pictured(), pictured()))
        self.assertEqual(both["visual_packs"], {"film": {FILM: [str(incoming / number / "film" / KEPT) for number in ("1", "2")]}})
        for first, why in ((None, "no_trace"), ({"error": "no time left"}, "not_measured"),
                           (pictured(repeatable=False), "encoder_not_repeatable")):
            self.assertEqual(product._asking(ONE, incoming, rendered(first))["visual"], {"film": {FILM: {"why": why}}})

    def test_a_figures_bound_is_the_fixed_one_or_one_and_a_half_times_the_originals_own_largest_reading(self):
        zero = dict.fromkeys(product_visual.FIGURES, 0.0)
        command, names = ONE["commands"][0], ["1", "2", "3"]
        same = rendered(pictured(), pictured(), pictured())
        stated, planned = product._pictured(same, names, command)
        self.assertEqual(stated, {FILM: {"pictures": 48, "picture": "64x32", "pix_fmt": "rgb24", "bytes": 4096, "sha256": ["a" * 64] * 3,
                                         "limits": product_visual.limits(product_visual.VERSION, None), "inputs": 1}})
        self.assertEqual(planned, {FILM: {"plan": PLAN, "inputs": {SOUND: "b" * 64}}})
        apart = rendered(pictured(), pictured(pack={**PACK, "sha256": "c" * 64}, own=[{**zero, "mean_pixel": 0.9}]),
                         pictured(pack={**PACK, "sha256": "d" * 64}, own=[{**zero, "mean_pixel": 0.4, "flicker": 0.5},
                                                                          {**zero, "mean_pixel": 0.7, "largest_block": 0.25}]))
        stated, _ = product._pictured(apart, names, command)
        own = {**zero, "mean_pixel": 0.9, "flicker": 0.5, "largest_block": 0.25}
        self.assertEqual((stated[FILM]["limits"], stated[FILM]["sha256"]),
                         (product_visual.limits(product_visual.VERSION, own), ["a" * 64, "c" * 64, "d" * 64]))
        self.assertEqual({name: limit["bound"] for name, limit in stated[FILM]["limits"].items()},
                         {**product_visual.BOUNDS[product_visual.VERSION], "mean_pixel": product_visual.FACTOR * 0.9})

        # The words of a freeze's events: how the job compares, and why not by the pictures it asked for.
        def sealed(match, accepted, limits=None):
            return {"match": match, "acceptance": accepted,
                    "commands": {"film": {"reference": {"visual": {FILM: {"limits": limits}}} if limits else {}}}}

        refused = {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "no_pictures"}
        for contract, words in (
                (sealed("exact", EXACT), "exactly"), (sealed("tolerance", EXACT), "within the original's own differences"),
                ({"match": "exact", "commands": {}}, "exactly"),  # a contract of before a job could ask
                (sealed("exact", refused), "exactly, not by the pictures the encoder reads as it asked: the film is not encoded "
                                           "from picture files that its render wrote; a render that writes its frames as picture "
                                           "files inside the project and encodes the film from those is compared by them"),
                # ... of which output of which command, where the contract names one
                ({**sealed("exact", refused), "acceptance_from": named("film-small", SMALL, "1")},
                 "exactly, not by the pictures the encoder reads as it asked: the film is not encoded from picture files that "
                 "its render wrote; a render that writes its frames as picture files inside the project and encodes the film "
                 "from those is compared by them (command film-small, output %s)" % SMALL),
                (sealed("tolerance", {**refused, "why": "sound_not_repeatable"}),
                 "within the original's own differences, not by the pictures the encoder reads as it asked: the original's own "
                 "renders differ in more than the frames of the picture"),
                ({**sealed("tolerance", {**refused, "why": "sound_not_repeatable"}), "acceptance_from": named("film", FILM, "3")},
                 "within the original's own differences, not by the pictures the encoder reads as it asked: the original's own "
                 "renders differ in more than the frames of the picture (command film, output %s)" % FILM),
                (sealed("visual", VISUAL, product_visual.limits(1, None)),
                 "by the pictures the encoder reads, within fixed bounds (version 1)"),
                (sealed("visual", VISUAL, product_visual.limits(1, own)),
                 "by the pictures the encoder reads, within fixed bounds (version 1), or 1.5 times the original's own "
                 "differences where that is more"),
                # A bound that is wider and not held (a quick command's flicker) holds nothing: no bound was widened.
                (sealed("visual", VISUAL, product_visual.limits(1, {**zero, "flicker": 3.0}, {"flicker": "probe"})),
                 "by the pictures the encoder reads, within fixed bounds (version 1)"),
                (sealed("visual", VISUAL, product_visual.limits(1, {**zero, "flicker": 3.0, "mean_pixel": 0.9}, {"flicker": "probe"})),
                 "by the pictures the encoder reads, within fixed bounds (version 1), or 1.5 times the original's own "
                 "differences where that is more")):
            self.assertEqual(product._how(contract), words)


class QuickCommandTests(unittest.TestCase):
    """A quick command (tier probe) may render a sample of the film's frames: its pictures are measured
    by flicker and not held to it; every command that is delivered is."""

    def test_the_limits_of_a_quick_command_say_that_flicker_is_not_held_and_a_delivered_command_s_do_not(self):
        zero = dict.fromkeys(product_visual.FIGURES, 0.0)
        quick, full = BLOCK["commands"]
        self.assertEqual((quick["tier"], full["tier"]), ("probe", "full"))
        for small, own in ((pictured(), None), (pictured(own=[{**zero, "flicker": 3.0}]), {**zero, "flicker": 3.0})):
            renders = rendered(pictured(), pictured(), small=small)
            stated = product._pictured(renders, ["1", "2"], quick)[0][SMALL]["limits"]
            self.assertEqual(stated, product_visual.limits(product_visual.VERSION, own, {"flicker": "probe"}))
            # The bound stays what the figure would be held to; the reason stands beside it, at this figure alone.
            self.assertEqual({name: limit.get("unheld") for name, limit in stated.items()},
                             {**dict.fromkeys(product_visual.FIGURES), "flicker": "probe"})
            self.assertEqual(stated["flicker"]["bound"], 4.5 if own else 2.0)
            delivered = product._pictured(renders, ["1", "2"], full)[0][FILM]["limits"]
            self.assertEqual(delivered, product_visual.limits(product_visual.VERSION, None))
            self.assertNotIn("unheld", json.dumps(delivered))
        # A job without a quick command compares its first delivered command while it works: that one is held.
        self.assertEqual(product_contract.probe(ONE)["tier"], "full")

    def test_a_quick_command_whose_flicker_alone_is_above_the_bound_is_within_the_bounds_and_a_delivered_one_is_different(self):
        rows = [[1.0, 0.1, 0.2, 0.0, 0.0], [1.0, 0.1, 0.2, 0.0, 5.0]]
        more = {"film": {"held": True, "why": None}, "missing": [], "nearest": 1, "similarity": None, "evidence": []}
        frames = report((SMALL, 0, "video", [(0, 1)]))
        for unheld, status, told in (({"flicker": "probe"}, "within_bounds", {"share": 0.5, "worst": "largest_block", "outside": 0}),
                                     (None, "different", {"share": 2.5, "worst": "flicker", "outside": 1})):
            verdict = {**product_visual.judge(rows, product_visual.limits(unheld=unheld)), **more}
            row = product._bounded({"id": "film-small", "tier": "probe", "status": "not_compared", "bytes_equal": False},
                                   {**frames, "outputs": [SMALL]}, frames, {SMALL: verdict})
            self.assertEqual((row["status"], row["difference"]["visual"][SMALL]["figures"]["flicker"]["reading"]), (status, 5.0))
            self.assertEqual(product._share({SMALL: verdict}), told)

    def test_the_result_s_largest_share_of_a_bound_leaves_out_a_figure_that_was_not_held(self):
        def row(name, tier, path, rows, unheld=None):
            verdict = product_visual.judge(rows, product_visual.limits(unheld=unheld))
            return {"id": name, "tier": tier, "status": "within_bounds", "difference": {"visual": {path: verdict}}}

        # The quick command's flicker reads 2.5 times its bound and is not held; the delivered command's reads 0.4 of it.
        found = {"film-small": row("film-small", "probe", SMALL, [[1.0, 0.1, 0.2, 0.0, 0.0], [1.0, 0.1, 0.2, 0.0, 5.0]], {"flicker": "probe"}),
                 "film": row("film", "full", FILM, [[0.6, 0.1, 0.2, 0.0, 0.0], [0.6, 0.1, 0.2, 0.0, 0.8]])}
        said = product_result.visual("visual", found, VISUAL)
        # (each figure names the command its share was read in and whether its bound is the wider one: the flicker
        # that counts is the delivered command's, and the largest share is the quick command's largest_block)
        self.assertEqual(said["figures"]["flicker"], {"reading": 0.8, "bound": 2.0, "share": 0.4, "command": "film",
                                                      "widened": False})
        self.assertEqual((said["commands"], said["worst"], said["command"], said["share"]),
                         (2, "largest_block", "film-small", 0.5))
        # Where no command was held to it, the result names no flicker at all.
        alone = product_result.visual("visual", {"film-small": found["film-small"]}, VISUAL)
        self.assertEqual((sorted(alone["figures"]), alone["worst"], alone["share"]),
                         (sorted(set(product_visual.FIGURES) - {"flicker"}), "largest_block", 0.5))


    def test_the_authors_are_told_no_bound_and_no_reading_of_a_figure_a_command_is_not_held_to(self):
        zero = dict.fromkeys(product_visual.FIGURES, 0.0)

        def sealed(quick, film):
            return {"match": "visual", "acceptance": VISUAL, "commands": {
                "film-small": {"tier": "probe", "reference": {"visual": {SMALL: {"limits": quick}}}},
                "film": {"tier": "full", "reference": {"visual": {FILM: {"limits": film}}}}}}

        # The film's flicker is widened to 4.5; the quick command's stands at 2 and is not held: the bound is 4.5.
        quick = product_visual.limits(1, None, {"flicker": "probe"})
        film = product_visual.limits(1, {**zero, "flicker": 3.0})
        self.assertEqual(product_steps.visual_bounds(sealed(quick, film))["figures"],
                         {**product_visual.BOUNDS[1], "flicker": 4.5})
        # ... and held, as every figure of every delivered command is, it is the narrowest that counts.
        self.assertEqual(product_steps.visual_bounds(sealed(product_visual.limits(1, None), film))["figures"], product_visual.BOUNDS[1])
        # A repair of a quick command that is different for another figure is told nothing of its flicker: a
        # reading above that bound is no fault of the candidate's.
        more = {"film": {"held": True, "why": None}, "missing": [], "nearest": 1, "similarity": None, "evidence": []}
        rows = [[3.0, 0.1, 0.2, 0.0, 0.0], [1.0, 0.1, 0.2, 0.0, 5.0]]
        for unheld, figures in (({"flicker": "probe"}, sorted(set(product_visual.FIGURES) - {"flicker"})), (None, sorted(product_visual.FIGURES))):
            verdict = {**product_visual.judge(rows, product_visual.limits(unheld=unheld)), **more}
            told, = product_steps._pictures({SMALL: verdict})
            self.assertEqual((sorted(told["figures"]), told["worst"]), (figures, "flicker" if unheld is None else "largest_block"))
            self.assertNotIn("unheld", json.dumps(told))


class RowRuleTests(unittest.TestCase):
    ROW = {"id": "film", "tier": "full", "status": "not_compared", "bytes_equal": False}

    def bounded(self, verdicts, found=FRAMES):
        return product._bounded(dict(self.ROW), {**found, "outputs": sorted(verdicts)}, found, verdicts)

    def test_only_the_frames_of_the_first_video_stream_of_a_film_can_be_held_by_its_pictures(self):
        late = {"output": FILM, "stream": 0, "type": "video", "units": [48, 48], "equal": 48, "differs": [], "first": None,
                "timing": [[3, 3]]}
        for found, alone in (
                (FRAMES, True), (report((FILM, 0, "video", [])), True),
                (report((FILM, 0, "video", [(0, 0)]), (FILM, 1, "audio", [(5, 9)])), False),  # the sound
                (report((FILM, 0, "video", []), (FILM, 2, "video", [(0, 0)])), False),  # a second picture
                (report((FILM, 1, "audio", []), (FILM, 2, "video", [(0, 0)])), True),  # the first one, whatever its number
                (report((FILM, 0, "video", [(0, 0)]), (FILM, 3, "subtitle", [(1, 1)])), False),
                (report((FILM, 0, "video", [(0, 0)]), structure=[{"output": FILM, "stream": 0, "fields": {"width": [64, 32]}}]), False),
                (report(late), False),  # a frame at another time
                (report({**late, "timing": [], "units": [48, 47], "first": 47}), False),  # a frame less
                # Each output's own first video stream, in a command of two films.
                (report((FILM, 0, "video", [(0, 0)]), (SMALL, 1, "video", [(2, 2)]), (SMALL, 0, "audio", [])), True),
                (report((FILM, 0, "video", [(0, 0)]), (SMALL, 0, "video", []), (SMALL, 1, "video", [(2, 2)])), False)):
            with self.subTest(found=found):
                self.assertIs(product._frames_alone(found), alone)

    def test_a_render_is_within_bounds_only_where_every_differing_output_is_measured_within_and_its_film_held(self):
        row = self.bounded({FILM: WITHIN})
        self.assertEqual((row["status"], row["difference"]["visual"], row["difference"]["outputs"], "reason" in row),
                         ("within_bounds", {FILM: WITHIN}, [FILM], False))
        outside = {**WITHIN, "within": False, "share": 2.5, "figures": {"mean_pixel": {**WITHIN["figures"]["mean_pixel"],
                                                                                         "reading": 2.5, "outside": [[0, 23]]}}}
        for verdict in (outside, {key: value for key, value in WITHIN.items() if key != "within"}, {**WITHIN, "within": 1},
                        {**WITHIN, "film": {"held": False, "why": "re_encode_differs"}}, {**WITHIN, "film": None},
                        {**WITHIN, "film": {"held": False, "why": "input_changed", "paths": [SOUND]}},
                        {**WITHIN, "missing": ["out/frames/frame-7.png"]},
                        {**UNMEASURED, "facts": {"pix_fmt": ["rgb24", "rgba"]}}, {**UNMEASURED, "missing": ["out/frames/frame-7.png"]},
                        # (the encoder step is not run again on such pictures, and nothing is said of the film)
                        {**UNMEASURED, "film": None, "facts": {"pictures": [48, 47]}},
                        {**UNMEASURED, "film": None, "missing": ["out/frames/frame-7.png"]},
                        {**UNMEASURED, "film": {"held": True, "why": None}}):
            with self.subTest(verdict=verdict):
                row = self.bounded({FILM: verdict})
                self.assertEqual((row["status"], row["difference"]["visual"], "reason" in row), ("different", {FILM: verdict}, False))
        # A film that differs in more than the frames of its picture is another film, whatever its pictures are.
        row = self.bounded({FILM: WITHIN}, report((FILM, 0, "video", [(0, 0)]), (FILM, 1, "audio", [(5, 9)])))
        self.assertEqual((row["status"], row["difference"]["visual"]), ("different", {FILM: WITHIN}))
        # Every differing output: one that is within does not carry another.
        row = self.bounded({FILM: WITHIN, SMALL: outside})
        self.assertEqual((row["status"], sorted(row["difference"]["visual"])), ("different", sorted([FILM, SMALL])))
        self.assertEqual(self.bounded({FILM: WITHIN, SMALL: WITHIN})["status"], "within_bounds")

    def test_an_output_that_could_not_be_measured_says_nothing_of_the_candidate_unless_another_one_fails_it(self):
        unknown = {"error": "the kept pictures are not the bytes the reference recorded"}
        for verdicts in ({FILM: None}, {FILM: "no verdict"}, {FILM: WITHIN, SMALL: None}):
            with self.subTest(verdicts=verdicts):
                self.assertEqual(self.bounded(verdicts), {**self.ROW, "reason": "visual_unavailable"})
        # Why an output could not be measured is kept for the owner, who is told to resume: the sentence of each
        # such output, as a key of the row's own. The row has no difference: nothing was compared.
        for verdicts in ({FILM: unknown}, {FILM: WITHIN, SMALL: unknown}, {FILM: unknown, SMALL: None}):
            with self.subTest(verdicts=verdicts):
                self.assertEqual(self.bounded(verdicts), {**self.ROW, "reason": "visual_unavailable", "unmeasured": {
                    path: unknown["error"] for path, verdict in verdicts.items() if verdict is unknown}})
        # What failed the candidate stands, and the row says what was reached of each output.
        row = self.bounded({FILM: {**WITHIN, "within": False}, SMALL: unknown})
        self.assertEqual((row["status"], row["difference"]["visual"][SMALL], "unmeasured" in row), ("different", unknown, False))
        self.assertEqual(self.bounded({FILM: unknown}, report((FILM, 0, "video", []), (FILM, 1, "audio", [(0, 0)])))["status"], "different")

    def test_a_row_that_is_not_compared_keeps_each_sentence_of_why_in_one_bounded_line(self):
        kept = "ValueError: the kept pictures are not the bytes the reference recorded: nothing is measured against them"
        ended = "RuntimeError: the encoder step was not run again to its end (verifier_failed): nothing is said of the film"
        # Two comparisons that could not be measured for two reasons are two rows, each with its own.
        rows = [self.bounded({FILM: {"error": sentence}}) for sentence in (kept, ended)]
        self.assertEqual([(row["status"], row["reason"], row["unmeasured"]) for row in rows],
                         [("not_compared", "visual_unavailable", {FILM: kept}), ("not_compared", "visual_unavailable", {FILM: ended})])
        self.assertNotEqual(*rows)
        # A sentence is one line of at most SENTENCE characters, whatever the batch's answer holds in its place.
        row = self.bounded({FILM: {"error": "the decoder\n fell   over " + "x" * 900}, SMALL: {"error": ["no", "sentence"]}})
        said = row["unmeasured"][FILM]
        self.assertEqual((said[:22], set(said[22:]), len(said)), ("the decoder fell over ", {"x"}, product.SENTENCE))
        self.assertEqual(row["unmeasured"][SMALL], "['no', 'sentence']")

    def test_the_event_of_a_comparison_says_the_first_sentence_and_never_one_that_may_name_a_place(self):
        ended = "RuntimeError: the encoder step was not run again to its end (budget_exhausted): nothing is said of the film"
        first, second = sorted((FILM, SMALL))  # of a row's outputs the first by its path is said
        unknown = self.bounded({second: {"error": "TimeoutError: the batch's time ended"}, first: {"error": ended}})
        same = {"id": "film-small", "tier": "probe", "status": "identical"}
        self.assertEqual(product._unsaid([same, unknown, self.bounded({FILM: {"error": "another"}})]), ("film", ended))
        name, said = product._unsaid([self.bounded({FILM: {"error": "the decoder\n fell   over " + "x" * 900}})])
        self.assertEqual((name, said[:22], set(said[22:]), len(said)), ("film", "the decoder fell over ", {"x"}, product.EVENT_SENTENCE))
        # An event is of the job's public record: what a decoder or the system said of a file stays in the row.
        place = self.bounded({FILM: {"error": "FileNotFoundError: [Errno 2] No such file or directory: '/state/reference/film.nut'"}})
        self.assertIn("/state/reference/film.nut", place["unmeasured"][FILM])
        self.assertEqual(product._unsaid([place]), ("film", None))
        self.assertEqual(product._unsaid([self.bounded({FILM: {"error": " "}})]), ("film", None))  # (nor is no sentence one)
        # Nothing is said for rows that are compared, that are not compared for another reason, or that keep no sentence.
        for rows in ([], [same], [self.bounded({FILM: WITHIN})], [self.bounded({FILM: None})],
                     [{**unknown, "reason": "verifier_failed"}], [{**self.ROW, "reason": "visual_unavailable", "unmeasured": {}}]):
            self.assertIsNone(product._unsaid(rows))

    def test_no_author_is_told_why_an_output_could_not_be_measured(self):
        place = "MediaError: /state/reference/film/1/@pictures/film.nut: Invalid data found when processing input"
        row = self.bounded({FILM: {"error": place}, SMALL: WITHIN})
        self.assertEqual(row["unmeasured"], {FILM: place})
        observed = {"kind": "product", "tier": "full", "candidate": "candidate-1", "match": "visual", "outcome": "not_compared",
                    "commands": [row]}
        with tempfile.TemporaryDirectory() as directory:
            ctx = types.SimpleNamespace(state=None, job_dir=Path(directory))
            with patch.object(ledger, "current", return_value=(None, observed)), patch.object(product_steps, "told", return_value={}):
                # A repair is told of commands that differ, and a call what is used of the bounds: this row is neither.
                self.assertIsNone(product_steps.difference(ctx, {}, {}))
                self.assertEqual(product_steps.used(ctx), [])
                # Were the row different by another output, a repair would read that output's figures and no sentence.
                other = self.bounded({FILM: {"error": place}, SMALL: {**WITHIN, "within": False}})
                observed["commands"] = [other]
                told = product_steps.difference(ctx, {}, {})
        self.assertEqual((other["status"], [entry["output"] for entry in told["commands"][0]["outputs"]]), ("different", [SMALL]))
        self.assertEqual(product_steps._pictures({FILM: {"error": place}}), [])
        for words in ("MediaError", "/state", "Invalid data", "unmeasured"):
            self.assertNotIn(words, json.dumps(told))

    def test_the_caller_reads_the_largest_share_of_a_bound_and_how_many_frames_lie_above_one(self):
        def judged(share, worst, **outside):
            return {"within": not outside, "share": share, "worst": worst,
                    "figures": {name: {"outside": [list(span) for span in spans]} for name, spans in outside.items()}}

        self.assertEqual(product._share({FILM: WITHIN}), {"share": 0.4, "worst": "mean_pixel", "outside": 0})
        # The output that used the most of a bound, and its frames above any figure's bound, each frame once.
        far = judged(2.5, "largest_block", largest_block=[(0, 9), (20, 23)], mean_pixel=[(5, 12)], flicker=[(22, 22)])
        self.assertEqual(product._share({FILM: WITHIN, SMALL: far}), {"share": 2.5, "worst": "largest_block", "outside": 17})
        self.assertEqual(product._share({FILM: far, SMALL: judged(0.1, "flicker")}),
                         {"share": 2.5, "worst": "largest_block", "outside": 17})
        # A verdict without figures (a picture missing, an input changed, one that was not reached) has no share.
        for verdicts in ({FILM: UNMEASURED}, {FILM: {"error": "no time left"}}, {FILM: {**WITHIN, "share": True}}, {}):
            self.assertEqual(product._share(verdicts), {})
        self.assertEqual(product._share({FILM: UNMEASURED, SMALL: WITHIN})["share"], 0.4)


if __name__ == "__main__":
    unittest.main()
