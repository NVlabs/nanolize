# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a product report shows beside its tables (nanolize.product_evidence): the worst frames of a render that
was compared at its pictures, with the pictures; the lines that never ran; the repeated passages.

The records are made here in the shapes their makers write: a row's visual verdict in its four cases (not
measured at all, pictures of another kind, a picture missing or the film not held, measured), a delivery's
``coverage`` and its ``passages``. The pictures are small PNG files written by hand.
"""
import copy
import hashlib
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from nanolize import product_evidence as evidence
from nanolize import product_result, product_visual, records

OUTPUT = "out/film.mp4"
FOLDER = hashlib.sha256(OUTPUT.encode()).hexdigest()[:16]
DIGEST = "ab" * 32
PRIVATE = ("PRIVATE_ARGV", "PRIVATE_ENV_VALUE", "/srv/private", DIGEST)
DECLARED = [("film", "full")]  # the commands of a delivery's table, as product_result.declared lists them
TABLE = {"commands": [{"id": "film", "tier": "full"}]}  # that table, in the delivery's block
LONE = "out/" + chr(0xDCFF) + ".mp4"  # a path as Python reads a file name that is no UTF-8: it cannot be written as UTF-8


def chunk(kind, data=b""):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(value=0, width=4, height=2, extra=(), after=()):
    """A PNG file of 8-bit RGB whose every sample is ``value``, with the chunks ``extra`` before its picture
    data and ``after`` behind it."""
    rows = b"".join(b"\0" + bytes([value]) * 3 * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + b"".join(chunk(kind, data) for kind, data in extra) + chunk(b"IDAT", zlib.compress(rows))
            + b"".join(chunk(kind, data) for kind, data in after) + chunk(b"IEND"))


def figure(reading, bound, frames=(), outside=(), **more):
    return {"reading": reading, "bound": bound, "share": reading / bound, "frames": list(frames),
            "outside": [list(pair) for pair in outside], **more}


def measured(**changes):
    """The visual verdict of one output whose pictures were measured, as a comparison writes it."""
    return {"within": True, "bounds": 1, "share": 0.61, "worst": "largest_block", "pictures": 192,
            "figures": {"largest_block": figure(1.22, 2.0, (17, 18, 3)), "mean_block": figure(0.1, 0.5, (17, 3, 18, 40, 41)),
                        "mean_pixel": figure(0.25, 1.0, (17,)), "far_pixels": figure(0.0, 0.5),
                        "flicker": figure(0.9, 3.0, (18, 17), own=2.0)},
            "film": {"held": True, "why": None}, "missing": [], "nearest": 2,
            "similarity": {"ssim": 0.9991, "vmaf": None}, "evidence": [], **changes}


def pictures(directory, frame, command="film", output=OUTPUT, values=(10, 11, 8), figure="largest_block", at=None, **changes):
    """Write the three pictures of ``frame`` below the evidence directory ``directory``, as a comparison leaves them,
    and answer the entry of the row's ``evidence`` that names them. ``at``: the folder of that comparison's own
    pictures, below the output's folder, as its verdict names it (``evidence_at``); None for a comparison that
    names none and writes into the output's folder itself."""
    folder = Path(directory) / command / hashlib.sha256(output.encode()).hexdigest()[:16] / (at or "")
    folder.mkdir(parents=True, exist_ok=True)
    names = ["frame-%d-%s.png" % (frame, side) for side in ("original", "candidate", "difference")]
    digests = []
    for name, value in zip(names, values):
        (folder / name).write_bytes(png(value))
        digests.append(hashlib.sha256(png(value)).hexdigest())
    return {"figure": figure, "frame": frame, "files": names, "sha256": digests, "gain": 8, **changes}


def group(number=1, **changes):
    """One group of repeated passages, as a delivery's ``passages`` lists it."""
    return {"id": "passages-%d" % number, "units": ["unit-a", "unit-b"], "host": "unit-a", "file": "src/shared_%d.h" % number,
            "files": ["src/a.c", "src/b.c"], "repeated": 5123, "saves": 2400, "state": "kept", "repairs": 0,
            "tokens": {"before": 4100, "after": 3300}, **changes}


def repeated(**changes):
    """``passages`` of a delivery's product block: three groups, of which one was put back after two repairs."""
    return {"found": 3, "kept": 2, "reverted": 1, "unchanged": 0, "sent_back": 1, "settled": True, "characters": 812345,
            "repeated": 143210, "saves": 70123, "left_out": 4, "tokens": {"before": 120345, "after": 113210},
            "groups": [group(1), group(2, state="reverted", repairs=2, tokens=None), group(3, repairs=1)], **changes}


# ``coverage`` of a delivery's product block: one unit that was counted, and one of which the counts say nothing.
COVERAGE = {"commands": ["film"], "counted": 5120, "never": 840,
            "units": {"unit-scene-a": {"files": 4, "spoken": 3, "counted": 900, "never": 200},
                      "unit-driver": {"files": 2, "spoken": 0, "counted": 0, "never": 0}}}


class Job(unittest.TestCase):
    """A job's evidence directory with the pictures of one comparison, and the row that names them."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="nanolize-product-evidence-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.directory = self.base / "job" / "product" / evidence.DIRECTORY
        self.site = self.base / "site"

    def pictures(self, frame, **changes):
        return pictures(self.directory, frame, **changes)

    def record(self, verdict=None, tier="full", command="film", output=OUTPUT, **facts):
        """What gathered hands over for one command with one output."""
        return {"directory": str(self.directory), "commands": {command: {"tier": tier, "outputs": {
            output: {"verdict": measured() if verdict is None else verdict, "picture": "1920x1080", "pictures": 192, **facts}}}}}

    def only(self, record):
        """The one output a report shows of ``record``."""
        shown = evidence.shown(record)
        self.assertEqual([command["id"] for command in shown["commands"]], ["film"])
        (output,) = shown["commands"][0]["outputs"]
        return output


class GatheredTests(unittest.TestCase):
    def test_a_delivery_hands_over_the_visual_verdicts_of_the_rows_it_was_decided_by(self):
        verdict = measured()
        rows = {"film": {"id": "film", "tier": "full", "status": "within_bounds", "difference": {"visual": {OUTPUT: verdict}}},
                # (An identical render has no difference; one that could not be measured has no visual verdict.)
                "quick": {"id": "quick", "tier": "probe", "status": "identical"},
                "late": {"id": "late", "tier": "full", "status": "not_compared", "reason": "visual_unavailable"},
                "odd": {"id": "odd", "tier": "full", "status": "different", "difference": {"visual": {}, "outputs": [OUTPUT]}}}
        contract = {"match": "visual", "commands": {"film": {"reference": {"frames": 192, "visual": {
            OUTPUT: {"pictures": 192, "picture": "1920x1080", "pix_fmt": "rgb48be", "bytes": 7, "sha256": [DIGEST],
                     "limits": {}, "inputs": 3}}}}}}
        declared = [("film", "full"), ("quick", "probe"), ("late", "full"), ("odd", "full")]
        found = evidence.gathered(rows, contract, Path("/srv/job/product/evidence"), declared)
        # Of the row's record of an output what a report reads is handed over: every key of this one but the number
        # of the bounds, which no report says of an output.
        read = {key: value for key, value in verdict.items() if key != "bounds"}
        self.assertEqual(sorted(set(verdict) - set(read)), ["bounds"])
        self.assertEqual(found, {"directory": "/srv/job/product/evidence", "commands": {"film": {"tier": "full", "outputs": {
            OUTPUT: {"verdict": read, "picture": "1920x1080", "pictures": 192}}}}})
        # A contract that holds no record of the reference's pictures leaves the two facts unsaid.
        bare = evidence.gathered(rows, {"match": "visual", "commands": {}}, "evidence", declared)["commands"]["film"]["outputs"][OUTPUT]
        self.assertEqual((bare["picture"], bare["pictures"]), (None, None))
        # No row with a visual verdict (a job in another mode, renders that are all identical): nothing is handed over.
        for none in ({}, None, {"film": rows["quick"]}, {"film": {"status": "different", "difference": {"tolerance": {OUTPUT: {}}}}},
                     {"film": "within_bounds"}, {"film": {"difference": "visual"}}, {"film": {"difference": {"visual": [verdict]}}},
                     {"film": {"difference": {"visual": {OUTPUT: "within"}}}}, {"film": {"difference": {"visual": {"/srv/private/film.mp4": verdict}}}}):
            self.assertIsNone(evidence.gathered(none, contract, "evidence", declared), none)
        for record in (None, {}, [], "contract"):
            self.assertEqual(sorted(evidence.gathered(rows, record, "evidence", declared)["commands"]), ["film"])

    def test_the_commands_their_tiers_and_their_order_are_those_of_the_deliverys_table_of_commands(self):
        def row(tier):
            return {"tier": tier, "status": "within_bounds", "difference": {"visual": {OUTPUT: measured()}}}
        # The rows as a job's journal may hold them: in another order than the table's, and each with a word of its
        # own on its tier.
        rows = {"zz-last": row("full"), "aa-first": row("probe"), "secret": row("full"), "untiered": row("full"), "ghost": row("full")}
        block = {"commands": [{"id": "aa-first", "tier": "full"}, {"id": "zz-last", "tier": "probe"}, {"id": "untiered", "tier": "nightly"},
                              {"id": "never-compared", "tier": "full"}]}
        declared = product_result.declared(block, ["secret"])
        self.assertEqual(declared, [("aa-first", "full"), ("zz-last", "probe"), ("untiered", None), ("never-compared", "full"), ("secret", "hidden")])
        found = evidence.gathered(rows, {}, "evidence", declared)
        # The table's order and the table's tiers. Nothing of a command the table hides, of one whose tier the block
        # does not say, of one the table does not have.
        self.assertEqual([(name, entry["tier"]) for name, entry in found["commands"].items()], [("aa-first", "full"), ("zz-last", "probe")])
        self.assertEqual(evidence.shown(found)["commands"][0]["id"], "aa-first")
        for name in ("secret", "untiered", "ghost"):
            self.assertIsNone(evidence.gathered({name: rows[name]}, {}, "evidence", declared), name)
        # A command the table lists twice is handed over once, as the table first lists it.
        twice = evidence.gathered(rows, {}, "evidence", [("zz-last", "full"), ("zz-last", "probe")])
        self.assertEqual([(name, entry["tier"]) for name, entry in twice["commands"].items()], [("zz-last", "full")])
        # A list of another shape lists no command.
        for none in (None, "zz-last", [], {"zz-last": "full"}, [("zz-last",)], [["zz-last", "full", 1]], ["zz-last"], [("zz-last", "nightly")],
                     [("zz-last", ["full"])], [(7, "full")], [(["zz-last"], "full")], [("ZZ-last", "full")], [None]):
            self.assertIsNone(evidence.gathered(rows, {}, "evidence", none), none)
        # A name that is no id a report names lists none either, whatever row there is under it.
        for name in ("ZZ-last", "ab" * 20, "a/b", ""):
            self.assertIsNone(evidence.gathered({name: rows["zz-last"]}, {}, "evidence", [(name, "full")]), name)
        self.assertIsNotNone(evidence.gathered({"ab": rows["zz-last"]}, {}, "evidence", [("ab", "full")]))

    def test_only_what_a_report_reads_of_a_row_is_handed_over(self):
        other = "cd" * 32
        entry = {"figure": "largest_block", "frame": 17, "files": ["frame-17-original.png"], "sha256": [other], "gain": 8, "argv": ["PRIVATE_ARGV"]}
        loud = measured(evidence=[entry, "frame-18", None, entry], evidence_at="a1b2c3d4e5f60718", argv=["PRIVATE_ARGV"], packs=["/srv/private/x.nut"],
                        unreadable="/srv/private/x.nut: no such file", evidence_error="/srv/private", limits={"env": "PRIVATE_ENV_VALUE"},
                        facts={"pictures": [192, 190], "command": "PRIVATE_ARGV"})
        loud["figures"]["largest_block"]["limits"] = {"env": "PRIVATE_ENV_VALUE"}
        loud["figures"]["psnr"] = figure(1.0, 2.0)
        loud["film"]["encoder"] = "/srv/private/ffmpeg"
        loud["similarity"]["log"] = "/srv/private/vmaf.json"
        # (A row may also say of an output why nothing was measured, ``unmeasured``, in a sentence that may hold a path.)
        rows = {"film": {"difference": {"visual": {OUTPUT: loud}, "outputs": ["/srv/private"], "unmeasured": {OUTPUT: "/srv/private/x.nut: no such file"}},
                         "argv": ["PRIVATE_ARGV"], "unmeasured": {OUTPUT: "/srv/private/x.nut: no such file"}}}
        found = evidence.gathered(rows, {"commands": {"film": {"reference": {"visual": {OUTPUT: {"picture": "4x2", "sha256": [DIGEST]}}}}}},
                                  "evidence", DECLARED)
        for secret in PRIVATE:
            self.assertNotIn(secret, json.dumps(found))
        handed = found["commands"]["film"]["outputs"][OUTPUT]
        self.assertEqual(sorted(handed), ["picture", "pictures", "verdict"])
        self.assertEqual(sorted(handed["verdict"]), sorted(["within", "share", "worst", "pictures", "figures", "film", "missing", "nearest",
                                                            "similarity", "evidence", "evidence_at", "evidence_error", "facts"]))
        # (Why the comparison could not write its pictures is a text of the job's own: that it stands there is handed over.)
        self.assertIs(handed["verdict"]["evidence_error"], True)
        self.assertEqual(sorted(handed["verdict"]["figures"]), sorted(evidence.FIGURES))
        self.assertEqual(sorted(handed["verdict"]["figures"]["flicker"]), ["bound", "frames", "outside", "own", "reading", "share"])
        self.assertEqual((handed["verdict"]["film"], handed["verdict"]["facts"], handed["verdict"]["similarity"]),
                         ({"held": True, "why": None}, {"pictures": [192, 190]}, {"ssim": 0.9991, "vmaf": None}))
        # Of the frames it names pictures of, the entries a report reads (three), each with what is read of it; one
        # that is no record stays in its place, and is counted as one that names no pictures.
        plain = {key: value for key, value in entry.items() if key != "argv"}
        self.assertEqual(handed["verdict"]["evidence"], [plain, None, None])
        # A record where a report reads a plain value, and anything but a record where it reads one, is not handed
        # over. A plain value of another kind than a report reads there is (a list where it reads a name): the
        # report makes nothing of it.
        odd = measured(figures="PRIVATE_ARGV", film=["/srv/private"], facts=7, similarity="/srv/private", evidence={"frame": 17},
                       missing={"a": "/srv/private"}, worst=["flicker"], share={"x": 1})
        found = evidence.gathered({"film": {"difference": {"visual": {OUTPUT: odd}}}}, {}, "evidence", DECLARED)
        handed = found["commands"]["film"]["outputs"][OUTPUT]
        self.assertEqual({key: handed["verdict"].get(key, "absent") for key in ("figures", "film", "facts", "similarity", "evidence", "missing", "worst", "share")},
                         {"figures": None, "film": None, "facts": None, "similarity": None, "evidence": "absent", "missing": None,
                          "worst": ["flicker"], "share": None})
        for secret in PRIVATE:
            self.assertNotIn(secret, json.dumps(handed))
        said = evidence.shown(found)["commands"][0]["outputs"][0]
        self.assertEqual((said["worst"], said["figures"], said["missing"], said["share"]), (None, {}, [], None))


class HandedOverTests(Job):
    """What a delivery hands over of a row (gathered) is all a report reads of it, and nothing a row holds keeps
    the report from being made."""

    def handed(self, verdict, contract=None, directory=None):
        rows = {"film": {"tier": "full", "difference": {"visual": {OUTPUT: verdict}}}}
        return evidence.gathered(rows, contract or {}, self.directory if directory is None else directory, DECLARED)

    def test_a_report_says_of_what_was_handed_over_what_it_says_of_the_row_itself(self):
        at = "a1b2c3d4e5f60718"
        entries = [self.pictures(17, at=at), self.pictures(18, at=at, gain=4.0), {"frame": "eighteen"}, self.pictures(3, at=at)]
        # A verdict that holds something under every key a report reads.
        full = measured(within=False, share=1.4, worst="flicker", nearest=3, missing=["frames/0007.png"],
                        similarity={"ssim": 0.9991, "vmaf": 93.5}, evidence=entries, evidence_at=at, evidence_error="no room",
                        facts={"pictures": [192, 190], "picture": ["1920x1080", "1280x720"], "pix_fmt": ["rgb48be", "rgb24"], "readable": [True, False]},
                        film={"held": False, "why": "input_changed", "paths": ["frames.txt"]})
        full["figures"]["flicker"] = figure(4.2, 3.0, (18, 17), ((4, 9), (12, 12)), own=2.0)
        said = evidence.shown(self.record(full, picture=None, pictures=None))
        self.assertEqual(evidence.shown(self.handed(full)), said)
        output = said["commands"][0]["outputs"][0]
        self.assertEqual(([frame["frame"] for frame in output["frames"]], [frame["gain"] for frame in output["frames"]], output["left_out"]),
                         ([17, 18], [8, 4.0], {"changed": 0, "unreadable": 1, "too_large": 0}))
        # Each of those keys is read: a report of the row without one of them says something else. So a key that
        # was not handed over would be seen above.
        for key in sorted(set(full) - {"bounds"}):
            less = {name: value for name, value in full.items() if name != key}
            self.assertNotEqual(evidence.shown(self.record(less, picture=None, pictures=None)), said, key)
        for part, key in (("figures", "flicker"), ("film", "held"), ("film", "why"), ("film", "paths"), ("similarity", "ssim"), ("similarity", "vmaf"),
                          ("facts", "pictures"), ("facts", "picture"), ("facts", "pix_fmt"), ("facts", "readable")):
            less = {**full, part: {name: value for name, value in full[part].items() if name != key}}
            self.assertNotEqual(evidence.shown(self.record(less, picture=None, pictures=None)), said, (part, key))
        for key in ("reading", "bound", "share", "frames", "outside", "own"):
            less = copy.deepcopy(full)
            del less["figures"]["flicker"][key]
            self.assertNotEqual(evidence.shown(self.record(less, picture=None, pictures=None)), said, key)
        for key in ("figure", "frame", "files", "sha256", "gain"):
            less = {**full, "evidence": [entries[0], {name: value for name, value in entries[1].items() if name != key}, *entries[2:]]}
            self.assertNotEqual(evidence.shown(self.record(less, picture=None, pictures=None)), said, key)
        # The reference's two facts are the contract's.
        sealed = {"commands": {"film": {"reference": {"visual": {OUTPUT: {"picture": "1920x1080", "pictures": 192}}}}}}
        self.assertEqual(evidence.shown(self.handed(full, sealed)), evidence.shown(self.record(full)))

    def test_a_number_that_is_not_finite_and_a_name_that_cannot_be_written_keep_no_report_from_being_made(self):
        nan, endless = float("nan"), float("inf")
        with self.assertRaises(UnicodeError):
            LONE.encode("utf-8")
        entry = self.pictures(17)
        odd = measured(within=nan, share=nan, nearest=endless, pictures=nan, worst=LONE, missing=[LONE, "frames/0007.png", nan],
                       similarity={"ssim": nan, "vmaf": -endless},
                       evidence=[{**entry, "gain": nan}, {"figure": LONE, "frame": nan, "files": [LONE], "sha256": [nan, LONE], "gain": endless}])
        odd["figures"]["flicker"].update(reading=nan, bound=endless, share=-endless, own=nan, frames=[nan, 3, endless],
                                         outside=[[nan, 4], [5, 6], [7, endless]])
        odd["film"].update(held=nan, why=LONE, paths=[LONE, "frames.txt"])
        odd["facts"] = {"picture": [LONE, "4x2"], "pictures": [nan, 2], "pix_fmt": [LONE, LONE], "readable": [nan, False]}
        rows = {"film": {"difference": {"visual": {OUTPUT: odd, LONE: measured(), "out/second.mp4": measured()}}}}
        contract = {"commands": {"film": {"reference": {"visual": {OUTPUT: {"picture": LONE, "pictures": nan}}}}}}
        found = evidence.gathered(rows, contract, self.directory, DECLARED)
        # What was handed over can be made into a report's identity, and what the report says of it can be written
        # as its data: neither of the two raises.
        self.assertEqual(len(records.digest({"verification": {evidence.KEY: found}})), 64)
        said = evidence.shown(found)
        json.dumps(said, ensure_ascii=False, allow_nan=False).encode("utf-8")
        # An output whose path cannot be written is left out; of the others each value of that kind is None.
        self.assertEqual(sorted(found["commands"]["film"]["outputs"]), [OUTPUT, "out/second.mp4"])
        handed = found["commands"]["film"]["outputs"][OUTPUT]
        self.assertEqual((handed["picture"], handed["pictures"]), (None, None))
        verdict = handed["verdict"]
        self.assertEqual([verdict[key] for key in ("within", "share", "nearest", "pictures", "worst")], [None] * 5)
        self.assertEqual((verdict["missing"], verdict["similarity"]), ([None, "frames/0007.png", None], {"ssim": None, "vmaf": None}))
        self.assertEqual(verdict["figures"]["flicker"], {"reading": None, "bound": None, "share": None, "own": None, "frames": [None, 3, None],
                                                         "outside": [[None, 4], [5, 6], [7, None]]})
        self.assertEqual((verdict["film"], verdict["facts"]),
                         ({"held": None, "why": None, "paths": [None, "frames.txt"]},
                          {"picture": [None, "4x2"], "pictures": [None, 2], "pix_fmt": [None, None], "readable": [None, False]}))
        self.assertEqual(verdict["evidence"], [{**entry, "gain": None},
                                               {"figure": None, "frame": None, "files": [None], "sha256": [None, None], "gain": None}])
        # The report says of the row what can be said of it, and shows the frame whose pictures are the row's.
        output = said["commands"][0]["outputs"][0]
        self.assertEqual(([frame["frame"] for frame in output["frames"]], output["frames"][0]["gain"], output["left_out"]),
                         ([17], None, {"changed": 0, "unreadable": 1, "too_large": 0}))
        flicker = output["figures"]["flicker"]
        self.assertEqual((output["missing"], output["film"]["paths"], flicker["frames"], flicker["outside"], flicker["frames_outside"]),
                         (["frames/0007.png"], ["frames.txt"], [3], [[5, 6]], 2))
        # A list inside a list inside a list is no plain value; a record where a plain value stands is none either.
        deep = self.handed(measured(missing=[[["frames/1.png"]], {"path": "frames/2.png"}, "frames/3.png"]))
        self.assertEqual(deep["commands"]["film"]["outputs"][OUTPUT]["verdict"]["missing"], [[None], None, "frames/3.png"])
        # A directory whose name cannot be written is not handed over: no picture is read, and the frames are counted.
        lost = self.handed(measured(evidence=[entry]), directory=self.base / chr(0xDCFF) / "evidence")
        self.assertIsNone(lost["directory"])
        self.assertEqual(len(records.digest({"verification": {evidence.KEY: lost}})), 64)
        self.assertEqual(self.only(lost)["left_out"], {"changed": 1, "unreadable": 0, "too_large": 0})

    def test_a_folder_that_is_named_by_no_name_is_never_taken_for_a_row_that_names_none(self):
        # The row's pictures lie in the output's own folder, where a row that names no folder is read.
        entry = self.pictures(17)
        self.assertEqual(len(self.only(self.handed(measured(evidence=[entry])))["frames"]), 1)
        self.assertEqual(len(self.only(self.handed(measured(evidence=[entry], evidence_at=None)))["frames"]), 1)
        for name in (chr(0xDCFF), LONE, {"x": 1}, {}, float("nan"), [LONE], [[["a"]]], "../x", ".", "", 7, 0, False, True):
            handed = self.handed(measured(evidence=[entry], evidence_at=name))
            self.assertIs(handed["commands"]["film"]["outputs"][OUTPUT]["verdict"]["evidence_at"], False, repr(name))
            self.assertEqual(len(records.digest({"verification": {evidence.KEY: handed}})), 64)
            shown = self.only(handed)
            self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 0, "unreadable": 1, "too_large": 0}), repr(name))
        # A name that is one is handed over as it is.
        named = self.pictures(18, at="A_b-9")
        handed = self.handed(measured(evidence=[named], evidence_at="A_b-9"))
        self.assertEqual(handed["commands"]["film"]["outputs"][OUTPUT]["verdict"]["evidence_at"], "A_b-9")
        self.assertEqual(len(self.only(handed)["frames"]), 1)

    def test_a_path_that_cannot_be_written_is_no_path_a_report_names(self):
        # Wherever a record that a report reads holds one: it is left out, as every path that is none is, and
        # neither the reading nor the writing of the report's data raises.
        self.assertIsNone(evidence.shown(self.record(output=LONE)))
        said = self.only(self.record(measured(missing=[LONE, "frames/0007.png"], film={"held": False, "why": "input_changed", "paths": [LONE, "frames.txt"]})))
        self.assertEqual((said["missing"], said["film"]["paths"]), (["frames/0007.png"], ["frames.txt"]))
        lone = "src/" + chr(0xDCFF) + ".c"
        groups = evidence.passages(repeated(groups=[group(1, files=["src/a.c", lone], file=lone, units=["unit-a", chr(0xDCFF)], host=chr(0xDCFF))]))["groups"]
        self.assertEqual((groups[0]["files"], groups[0]["file"], groups[0]["units"], groups[0]["host"]), (["src/a.c"], None, ["unit-a"], None))
        lines = evidence.coverage({**COVERAGE, "commands": ["film", chr(0xDCFF)], "units": {**COVERAGE["units"], chr(0xDCFF): COVERAGE["units"]["unit-driver"]}})
        self.assertEqual((lines["commands"], [unit["id"] for unit in lines["units"]]), (["film"], ["unit-scene-a", "unit-driver"]))
        for made in (said, groups, lines):
            json.dumps(made, ensure_ascii=False, allow_nan=False).encode("utf-8")


class VerdictTests(Job):
    def test_a_measured_verdict_is_said_figure_by_figure_with_the_worst_frames_of_each(self):
        shown = self.only(self.record())
        self.assertEqual({key: shown[key] for key in ("output", "picture", "pictures", "within", "measured", "share", "worst")},
                         {"output": OUTPUT, "picture": "1920x1080", "pictures": 192, "within": True, "measured": 192,
                          "share": 0.61, "worst": "largest_block"})
        # The figures are the ones a result names, in its order, each with what it is in the result's own words:
        # a report has no list and no words of its own for a figure.
        self.assertEqual(list(shown["figures"]), list(evidence.FIGURES))
        self.assertEqual(evidence.FIGURES, tuple(name for name, _ in product_result.VISUAL))
        self.assertEqual(evidence.FIGURES, ("largest_block", "mean_block", "mean_pixel", "far_pixels", "flicker"))
        self.assertEqual({name: said["what"] for name, said in shown["figures"].items()}, dict(product_result.VISUAL))
        self.assertEqual(shown["figures"]["largest_block"], {
            "what": "the largest mean difference of a 16 by 16 block of a picture, in levels of 256",
            "reading": 1.22, "bound": 2.0, "share": 0.61, "frames": [17, 18, 3], "outside": [], "frames_outside": 0, "own": None})
        # The worst frames stand worst first, as the verdict has them; a figure that read nothing names none.
        self.assertEqual(shown["figures"]["mean_block"]["frames"], [17, 3, 18, 40, 41])
        self.assertEqual(shown["figures"]["far_pixels"], {
            "what": "the percent of a picture's pixels that differ by 8 levels or more",
            "reading": 0.0, "bound": 0.5, "share": 0.0, "frames": [], "outside": [], "frames_outside": 0, "own": None})
        # Where the original's own renders widened a bound, their largest reading stands beside it.
        self.assertEqual((shown["figures"]["flicker"]["bound"], shown["figures"]["flicker"]["own"]), (3.0, 2.0))
        self.assertEqual((shown["film"], shown["missing"], shown["facts"], shown["nearest"], shown["similarity"]),
                         ({"held": True, "why": None, "paths": []}, [], {}, 2, {"ssim": 0.9991, "vmaf": None}))
        self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 0, "unreadable": 0, "too_large": 0}))
        # A verdict above a bound says which frames, as ranges, and how many frames they are together.
        outside = measured(within=False, share=1.4, figures={"largest_block": figure(2.8, 2.0, (9, 4), ((4, 9), (12, 12)))})
        said = self.only(self.record(outside))
        self.assertEqual((said["within"], said["figures"]), (False, {"largest_block": {
            "what": dict(product_result.VISUAL)["largest_block"],
            "reading": 2.8, "bound": 2.0, "share": 1.4, "frames": [9, 4], "outside": [[4, 9], [12, 12]], "frames_outside": 7, "own": None}}))
        # A report names five worst frames and twenty ranges of a figure at most; the frames outside are all counted.
        long = measured(figures={"flicker": figure(5.0, 2.0, range(9), [(n * 10, n * 10 + 1) for n in range(30)])})
        said = self.only(self.record(long))["figures"]["flicker"]
        self.assertEqual((said["frames"], len(said["outside"]), said["outside"][-1], said["frames_outside"]),
                         ([0, 1, 2, 3, 4], evidence.MAX_RANGES, [190, 191], 60))

    def handed(self, verdict):
        return evidence.gathered({"film": {"difference": {"visual": {OUTPUT: verdict}}}}, {}, self.directory, DECLARED)

    def test_a_figure_that_is_measured_and_not_held_says_so_and_is_never_outside_its_bound(self):
        """A quick command is measured by flicker and not held to it: the figure's entry says why (``unheld``, a code
        of product_visual.UNHELD), and the verdict's within, share and worst are of the figures that are held."""
        code = "probe"
        self.assertIn(code, product_visual.UNHELD)
        verdict = measured()
        verdict["figures"]["flicker"] = figure(7.5, 3.0, (18, 17), ((4, 9),), unheld=code)
        for record in (self.record(verdict), self.handed(verdict)):
            shown = self.only(record)
            # As it was measured: the reading, the bound, a share above the whole, the worst frames. And no frame
            # outside its bound, whatever the record lists: the figure decides nothing.
            self.assertEqual({key: value for key, value in shown["figures"]["flicker"].items() if key != "what"},
                             {"reading": 7.5, "bound": 3.0, "share": 2.5, "frames": [18, 17], "outside": [], "frames_outside": 0, "own": None,
                              "unheld": code, "why": product_visual.UNHELD[code]})
            self.assertEqual((shown["within"], shown["share"], shown["worst"]), (True, 0.61, "largest_block"))
            # A figure that is held says nothing of it.
            self.assertEqual(sorted(shown["figures"]["largest_block"]), ["bound", "frames", "frames_outside", "outside", "own", "reading", "share", "what"])
        # Anything else that stands there is never lost on the way: the figure is not held, for a reason the report
        # has no words for, and what stands there is no part of a report.
        for other in ("nightly", "PRIVATE_ARGV", "/srv/private", chr(0xDCFF), True, 1, ["probe"], {"code": "probe"}, float("nan")):
            verdict["figures"]["flicker"]["unheld"] = other
            for record in (self.record(verdict), self.handed(verdict)):
                flicker = self.only(record)["figures"]["flicker"]
                self.assertEqual((flicker["unheld"], flicker["why"], flicker["outside"], flicker["frames_outside"]), ("other", None, [], 0), repr(other))
                for secret in PRIVATE:
                    self.assertNotIn(secret, json.dumps(evidence.shown(record)))
            self.assertEqual(len(records.digest({"verification": {evidence.KEY: self.handed(verdict)}})), 64)
        # What says nothing leaves the figure held, with the frames the record lists outside its bound.
        for nothing in (None, "", 0, False, [], {}):
            verdict["figures"]["flicker"]["unheld"] = nothing
            for record in (self.record(verdict), self.handed(verdict)):
                flicker = self.only(record)["figures"]["flicker"]
                self.assertEqual((sorted(set(flicker) & {"unheld", "why"}), flicker["outside"], flicker["frames_outside"]), ([], [[4, 9]], 6), repr(nothing))
        # The record the real judge writes of a quick command whose flicker reads far above its bound.
        rows = [[0.0] * len(product_visual.FIGURES) for _ in range(4)]
        rows[2][product_visual.FIGURES.index("flicker")] = 1000.0
        real = product_visual.judge(rows, product_visual.limits(product_visual.VERSION, None, {"flicker": code}))
        self.assertEqual((real["within"], real["figures"]["flicker"]["unheld"], real["figures"]["flicker"]["share"] > 1), (True, code, True))
        for record in (self.record({**measured(), **real}), self.handed({**measured(), **real})):
            shown = self.only(record)
            self.assertEqual((shown["within"], shown["figures"]["flicker"]["unheld"], shown["figures"]["flicker"]["why"], shown["figures"]["flicker"]["frames"]),
                             (True, code, product_visual.UNHELD[code], [2]))

    def test_a_verdict_that_was_not_measured_says_why_and_has_no_figures(self):
        # The pictures are of another kind than the original's: each fact as [the original's, the delivered code's].
        other = {"within": False, "facts": {"pictures": [192, 190], "picture": ["1920x1080", "1280x720"], "pix_fmt": ["rgb48be", "rgb24"]},
                 "film": {"held": True, "why": None}, "missing": [], "nearest": None, "similarity": None, "evidence": []}
        shown = self.only(self.record(other))
        self.assertEqual((shown["within"], shown["facts"], shown["figures"], shown["measured"], shown["share"], shown["worst"]),
                         (False, other["facts"], {}, None, None, None))
        self.assertEqual((shown["nearest"], shown["similarity"], shown["frames"]), (None, None, []))
        # Pictures that cannot be read at all: the fact is said, the decoder's sentence is not.
        unread = {"within": False, "facts": {"readable": [True, False]}, "unreadable": "/srv/private/frames/0001.png: Invalid data",
                  "film": {"held": False, "why": "encoder_failed", "status": "failed"}}
        shown = self.only(self.record(unread))
        self.assertEqual((shown["facts"], shown["film"]), ({"readable": [True, False]}, {"held": False, "why": "encoder_failed", "paths": []}))
        # A picture is missing: which ones (five at most); an input of the encoder changed: which, and nothing was run.
        gone = {"within": False, "missing": ["frames/%04d.png" % n for n in range(7)],
                "film": {"held": False, "why": "re_encode_differs"}, "nearest": None, "similarity": None, "evidence": []}
        shown = self.only(self.record(gone))
        self.assertEqual((shown["missing"], shown["film"]),
                         (["frames/%04d.png" % n for n in range(5)], {"held": False, "why": "re_encode_differs", "paths": []}))
        changed = {"within": False, "film": {"held": False, "why": "input_changed", "paths": ["frames.txt", "score.wav"]}}
        self.assertEqual(self.only(self.record(changed))["film"], {"held": False, "why": "input_changed", "paths": ["frames.txt", "score.wav"]})
        self.assertEqual(evidence.NOT_HELD, ("re_encode_differs", "encoder_failed", "input_changed"))
        # Every key of a verdict may be missing: what is not there is None, empty or absent, never a zero.
        self.assertEqual(self.only(self.record({})), {
            "output": OUTPUT, "picture": "1920x1080", "pictures": 192, "within": None, "measured": None, "share": None, "worst": None,
            "figures": {}, "film": {"held": None, "why": None, "paths": []}, "missing": [], "facts": {}, "nearest": None,
            "similarity": None, "frames": [], "left_out": {"changed": 0, "unreadable": 0, "too_large": 0}})

    def test_nothing_but_the_named_numbers_and_names_of_a_verdict_reaches_a_report(self):
        clean = evidence.shown(self.record())
        loud = measured(argv=["./render.sh", "PRIVATE_ARGV"], env={"TOKEN": "PRIVATE_ENV_VALUE"}, plan={"cwd": "/srv/private"},
                        packs=["/srv/private/reference/film/1/@pictures/x.nut"], sha256=[DIGEST], limits={"largest_block": {"bound": 2}},
                        evidence_error="/srv/private/evidence: No space left on device", error="PRIVATE_ARGV")
        loud["figures"]["largest_block"].update(digest=DIGEST, path="/srv/private", note="PRIVATE_ARGV", what="PRIVATE_ARGV")
        loud["film"].update(status="encoded", encoder={"argv": ["PRIVATE_ARGV"]}, digest=DIGEST)
        loud["similarity"]["log"] = "/srv/private/ssim.log"
        record = self.record(loud, argv=["PRIVATE_ARGV"], pix_fmt="rgb48be", sha256=[DIGEST])
        record["commands"]["film"]["argv"] = ["PRIVATE_ARGV"]
        record["private"] = "/srv/private"
        said = evidence.shown(record)
        # (That the comparison could not write its pictures is said, by a plain yes: never the text that says why.)
        self.assertIs(said["commands"][0]["outputs"][0].pop("unwritten"), True)
        self.assertEqual(said, clean)
        # A value in the place of a number, a name or a path is none of them: it is None or left out.
        wrong = measured(within="yes", pictures="/srv/private", share=float("nan"), worst="/srv/private", nearest=DIGEST,
                         missing=["/srv/private/frames/1.png", "../frames/2.png", DIGEST, 7, "frames/3.png", "C:\\frames\\4.png", "~/5.png"],
                         similarity={"ssim": "PRIVATE_ARGV", "vmaf": float("inf")},
                         facts={"pictures": [192, "/srv/private"], "picture": ["1920x1080", DIGEST], "pix_fmt": ["rgb24", "RGB 24"],
                                "readable": [1, 0], "/srv/private": [1, 2], "note": ["a", "b"]},
                         film={"held": "PRIVATE_ARGV", "why": "/srv/private", "paths": ["/srv/private/frames.txt", "frames.txt"]},
                         figures={"largest_block": {"reading": "PRIVATE_ARGV", "bound": -2, "share": [0.6], "own": True,
                                                    "frames": [17, "18", -3, 4.5, True, DIGEST], "outside": [[9, 4], [4], "4-9", [1, "2"], [5, 6]]},
                                  "mean_block": "/srv/private", "/srv/private": figure(1, 2), "psnr": figure(1, 2)})
        shown = self.only(self.record(wrong, picture="/srv/private", pictures=-1))
        self.assertEqual({key: shown[key] for key in ("picture", "pictures", "within", "measured", "share", "worst", "nearest")},
                         dict.fromkeys(("picture", "pictures", "within", "measured", "share", "worst", "nearest")))
        self.assertEqual(shown["figures"], {"largest_block": {
            "what": dict(product_result.VISUAL)["largest_block"], "reading": None, "bound": None, "share": None, "frames": [17],
            "outside": [[5, 6]], "frames_outside": 2, "own": None}})
        self.assertEqual((shown["missing"], shown["facts"], shown["similarity"]), (["frames/3.png"], {}, {"ssim": None, "vmaf": None}))
        self.assertEqual(shown["film"], {"held": None, "why": None, "paths": ["frames.txt"]})
        for report in (evidence.shown(record), evidence.shown(self.record(wrong))):
            for secret in (*PRIVATE, str(self.base)):
                self.assertNotIn(secret, json.dumps(report))

    def test_only_the_commands_the_manifest_declares_are_shown_and_only_outputs_below_the_tree(self):
        # Nothing of a hidden command is told but how its comparison ended: no figure, no frame, no picture.
        for tier in ("hidden", None, "segment", "Full", 7):
            self.assertIsNone(evidence.shown(self.record(tier=tier)), tier)
        for tier in ("probe", "full"):
            self.assertEqual(self.only(self.record(tier=tier))["output"], OUTPUT)
        for name in (DIGEST, "c" * 40, "/srv/private/film", "film small", "Film", "../film", "", "f" * 41):
            self.assertIsNone(evidence.shown(self.record(command=name)), name)
        for output in ("/srv/private/out/film.mp4", "../out/film.mp4", "out/../../film.mp4", "~/film.mp4", "C:\\out\\film.mp4", DIGEST, ""):
            self.assertIsNone(evidence.shown(self.record(output=output)), output)
        # The commands stand in the record's order, a command's outputs by path; one without a verdict is no row.
        record = self.record()
        record["commands"]["film"]["outputs"].update({"out/b.mp4": {"verdict": measured()}, "out/a.mp4": {"verdict": measured()},
                                                      "out/c.mp4": {"verdict": "within"}, "out/d.mp4": "within", 7: {"verdict": measured()}})
        record["commands"]["a-first"] = {"tier": "probe", "outputs": {OUTPUT: {"verdict": measured()}}}
        record["commands"]["hidden-1"] = {"tier": "hidden", "outputs": {OUTPUT: {"verdict": measured()}}}
        record["commands"]["empty"] = {"tier": "full", "outputs": {}}
        shown = evidence.shown(record)
        self.assertEqual([(command["id"], [output["output"] for output in command["outputs"]]) for command in shown["commands"]],
                         [("film", ["out/a.mp4", "out/b.mp4", OUTPUT]), ("a-first", [OUTPUT])])
        for none in (None, {}, [], "record", {"commands": []}, {"commands": {}}, {"directory": str(self.directory)}):
            self.assertIsNone(evidence.shown(none), none)


class PictureTests(Job):
    def test_a_copy_of_a_picture_holds_the_chunks_that_make_it_and_no_text(self):
        plain = png(7)
        self.assertEqual(evidence.picture(plain), plain)
        text = [(b"tEXt", b"Comment\0/srv/private/render"), (b"iTXt", b"Title\0\0\0\0\0PRIVATE_ARGV"), (b"zTXt", b"Software\0\0" + zlib.compress(b"x")),
                (b"eXIf", b"MM\0*"), (b"tIME", bytes(7)), (b"iCCP", b"profile\0\0" + zlib.compress(b"PRIVATE_ENV_VALUE")), (b"prVt", b"/srv/private")]
        beside = [(b"gAMA", struct.pack(">I", 45455)), (b"pHYs", struct.pack(">IIB", 2835, 2835, 1)), (b"sRGB", b"\0")]
        self.assertEqual(evidence.picture(png(7, extra=text + beside, after=text)), png(7))
        for secret in (b"/srv/private", b"PRIVATE_ARGV", b"Comment", b"tEXt", b"iTXt", b"eXIf"):
            self.assertNotIn(secret, evidence.picture(png(7, extra=text, after=text)))
        # What is no well-formed PNG file is no picture: nothing is made of it.
        header = chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 2, 8, 2, 0, 0, 0))
        data = chunk(b"IDAT", zlib.compress(b"\0" * 26))
        sign = plain[:8]
        broken = bytearray(plain)
        broken[-20] ^= 1  # a byte of the picture data: its checksum does not hold any more
        for name, raw in (("empty", b""), ("no signature", plain[8:]), ("eight other bytes where the signature is", bytes(8) + plain[8:]),
                          ("another file", b"GIF89a" + plain), ("a film", b"\0\0\0 ftypisom" + plain),
                          ("cut short", plain[:-5]), ("no end", plain[:-12]), ("bytes after the end", plain + b"\0"),
                          ("another file after the end", plain + b"PRIVATE_ARGV"), ("a wrong checksum", bytes(broken)),
                          ("no header", sign + data + chunk(b"IEND")), ("the header is not first", sign + chunk(b"gAMA", bytes(4)) + header + data + chunk(b"IEND")),
                          ("two headers", sign + header + header + data + chunk(b"IEND")), ("no picture data", sign + header + chunk(b"IEND")),
                          ("a header of another size", sign + chunk(b"IHDR", bytes(12)) + data + chunk(b"IEND")),
                          ("a length beyond the file", sign + header + struct.pack(">I", 1 << 30) + b"IDAT")):
            self.assertIsNone(evidence.picture(raw), name)

    def test_a_frame_is_shown_with_its_three_pictures_where_their_bytes_are_the_rows(self):
        entries = [self.pictures(17), self.pictures(18, values=(20, 21, 8)), self.pictures(3, values=(30, 31, 8))]
        record = self.record(measured(evidence=entries))
        shown = self.only(record)
        place = "evidence/film/%s/frame-%%d-%%s.png" % FOLDER
        self.assertEqual(shown["frames"], [
            {"figure": "largest_block", "frame": frame, "gain": 8, "original": place % (frame, "original"),
             "candidate": place % (frame, "candidate"), "difference": place % (frame, "difference")} for frame in (17, 18, 3)])
        self.assertEqual(shown["left_out"], {"changed": 0, "unreadable": 0, "too_large": 0})
        # The pictures are written where the report names them, and nothing else is.
        placed = evidence.place(evidence.shown(record), record, self.site)
        self.assertEqual(sorted(placed), sorted(path.relative_to(self.site).as_posix() for path in self.site.rglob("*") if path.is_file()))
        self.assertEqual(len(placed), 9)
        self.assertEqual((self.site / (place % (18, "candidate"))).read_bytes(), png(21))
        # The gain is the row's; one that is no number above zero is not said.
        for gain in (None, 0, -8, "8", True, float("inf")):
            self.assertIsNone(self.only(self.record(measured(evidence=[self.pictures(17, gain=gain)])))["frames"][0]["gain"], gain)
        # A report shows three frames of an output: a row that names more is read to the third.
        four = [self.pictures(frame) for frame in (1, 2, 3, 4)]
        self.assertEqual([frame["frame"] for frame in self.only(self.record(measured(evidence=four)))["frames"]], [1, 2, 3])
        # Nothing to show: nothing is written, and no folder is made.
        empty = self.base / "empty"
        self.assertEqual(evidence.place(evidence.shown(self.record()), self.record(), empty), [])
        self.assertEqual(evidence.place(None, None, empty), [])
        self.assertFalse(empty.exists())

    def test_a_picture_that_is_not_the_rows_any_more_is_not_shown(self):
        # A job whose comparisons name no folder of their own keeps the pictures of its newest comparison alone. A
        # delivery decided by an older comparison finds another's pictures under the same names: they are not the
        # row's, and not shown. (A comparison that names its folder: ComparisonFolderTests.)
        entry = self.pictures(17)
        later = self.pictures(17, values=(90, 91, 8))  # the same frame of a later comparison, written over the first
        self.assertNotEqual(entry["sha256"], later["sha256"])
        shown = self.only(self.record(measured(evidence=[entry])))
        self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 1, "unreadable": 0, "too_large": 0}))
        self.assertEqual(len(self.only(self.record(measured(evidence=[later])))["frames"]), 1)
        # One picture of the three that is another's: the frame is shown with all three or not at all.
        folder = self.directory / "film" / FOLDER
        (folder / "frame-17-difference.png").write_bytes(png(9))
        self.assertEqual(self.only(self.record(measured(evidence=[later])))["left_out"]["changed"], 1)
        # A picture that is gone, a link in its place, a folder that is a link, a job without the directory.
        entry = self.pictures(18)
        (folder / "frame-18-candidate.png").unlink()
        self.assertEqual(self.only(self.record(measured(evidence=[entry])))["left_out"]["changed"], 1)
        elsewhere = self.base / "elsewhere.png"
        elsewhere.write_bytes(png(11))
        (folder / "frame-18-candidate.png").symlink_to(elsewhere)
        self.assertEqual(hashlib.sha256((folder / "frame-18-candidate.png").read_bytes()).hexdigest(), entry["sha256"][1])
        self.assertEqual(self.only(self.record(measured(evidence=[entry])))["left_out"]["changed"], 1)
        entry = self.pictures(19, command="trailer")
        (self.directory / "trailer").rename(self.base / "kept")
        (self.directory / "trailer").symlink_to(self.base / "kept", target_is_directory=True)
        linked = evidence.shown(self.record(measured(evidence=[entry]), command="trailer"))["commands"][0]["outputs"][0]
        self.assertEqual((linked["frames"], linked["left_out"]["changed"]), ([], 1))
        for directory in (str(self.base / "nowhere"), "", None, 7):
            record = self.record(measured(evidence=[self.pictures(20)]))
            record["directory"] = directory
            self.assertEqual(self.only(record)["left_out"]["changed"], 1, directory)

    def test_a_row_that_names_its_pictures_in_another_way_shows_none(self):
        good = self.pictures(17)
        outside = self.base / "job" / "private.png"
        outside.write_bytes(png(1))
        digest = hashlib.sha256(png(1)).hexdigest()
        # The names of the files are made from the frame's number: a row cannot name a file of its own choosing.
        for name, change in (
                ("a file outside the folder", {"files": ["../../../private.png", good["files"][1], good["files"][2]], "sha256": [digest, *good["sha256"][1:]]}),
                ("a file at a root", {"files": [str(outside), *good["files"][1:]], "sha256": [digest, *good["sha256"][1:]]}),
                ("another frame's names", {"files": [name.replace("17", "18") for name in good["files"]]}),
                ("two files", {"files": good["files"][:2]}), ("the names in another order", {"files": good["files"][::-1]}),
                ("no names", {"files": None}), ("no digests", {"sha256": None}), ("two digests", {"sha256": good["sha256"][:2]}),
                ("a digest that is none", {"sha256": [good["sha256"][0], "PRIVATE_ARGV", good["sha256"][2]]}),
                ("a digest in capitals", {"sha256": [value.upper() for value in good["sha256"]]}),
                ("a figure nobody measures", {"figure": "psnr"}), ("no figure", {"figure": None}),
                ("a frame that is no number", {"frame": "17"}), ("a frame below zero", {"frame": -1}), ("no frame", {"frame": None})):
            shown = self.only(self.record(measured(evidence=[{**good, **change}])))
            self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 0, "unreadable": 1, "too_large": 0}), name)
        for entry in ("frame-17", ["frame-17-original.png"], None, 17):
            self.assertEqual(self.only(self.record(measured(evidence=[entry])))["left_out"]["unreadable"], 1, entry)
        # A frame is shown once.
        twice = self.only(self.record(measured(evidence=[good, good])))
        self.assertEqual(([frame["frame"] for frame in twice["frames"]], twice["left_out"]["unreadable"]), ([17], 1))
        # A file that has the row's digest and is no picture is not published.
        folder = self.directory / "film" / FOLDER
        text = b"PRIVATE_ARGV is no picture"
        (folder / "frame-17-candidate.png").write_bytes(text)
        entry = {**good, "sha256": [good["sha256"][0], hashlib.sha256(text).hexdigest(), good["sha256"][2]]}
        shown = self.only(self.record(measured(evidence=[entry])))
        self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 0, "unreadable": 1, "too_large": 0}))
        for none in (None, "evidence", {"frame": 17}, 7):
            self.assertEqual(self.only(self.record(measured(evidence=none)))["left_out"], {"changed": 0, "unreadable": 0, "too_large": 0})

    def test_pictures_that_do_not_fit_a_report_are_left_out_and_counted(self):
        self.assertEqual((evidence.MAX_PICTURE_BYTES, evidence.MAX_PICTURES_BYTES), (16 * 1024 * 1024, 96 * 1024 * 1024))
        entries = [self.pictures(17), self.pictures(18), self.pictures(3)]
        size = len(png(10))
        # One picture over the limit of a picture: its frame is left out, the others stay.
        folder = self.directory / "film" / FOLDER
        with mock.patch.object(evidence, "MAX_PICTURE_BYTES", size + 20):
            large = png(10, extra=[(b"tEXt", b"Comment\0" + b"x" * 64)])
            (folder / "frame-18-original.png").write_bytes(large)
            entries[1]["sha256"][0] = hashlib.sha256(large).hexdigest()
            shown = self.only(self.record(measured(evidence=entries)))
            self.assertEqual(([frame["frame"] for frame in shown["frames"]], shown["left_out"]), ([17, 3], {"changed": 0, "unreadable": 0, "too_large": 1}))
        # (Within the limit that picture is shown: what a copy holds is the picture, and the limit is of the file.)
        self.assertEqual(len(self.only(self.record(measured(evidence=entries)))["frames"]), 3)
        # All pictures of a report together: a frame whose three pictures do not fit any more is left out.
        with mock.patch.object(evidence, "MAX_PICTURES_BYTES", 7 * size):
            record = self.record(measured(evidence=entries))
            shown = self.only(record)
            self.assertEqual(([frame["frame"] for frame in shown["frames"]], shown["left_out"]), ([17, 18], {"changed": 0, "unreadable": 0, "too_large": 1}))
            self.assertEqual(len(evidence.place(evidence.shown(record), record, self.site)), 6)
            # The room is the report's, not an output's: a second command finds what the first left.
            record["commands"]["trailer"] = {"tier": "full", "outputs": {OUTPUT: {"verdict": measured(evidence=[self.pictures(5, command="trailer")])}}}
            second = evidence.shown(record)["commands"][1]["outputs"][0]
            self.assertEqual((second["frames"], second["left_out"]["too_large"]), ([], 1))

    def test_a_picture_that_changed_after_the_report_was_made_refuses_the_site(self):
        record = self.record(measured(evidence=[self.pictures(17)]))
        said = evidence.shown(record)
        (self.directory / "film" / FOLDER / "frame-17-candidate.png").write_bytes(png(99))
        with self.assertRaisesRegex(ValueError, "changed while the report was made"):
            evidence.place(said, record, self.site)
        self.assertFalse(self.site.exists())
        # (And a report that names a picture without the record it was made of holds none of it.)
        with self.assertRaisesRegex(ValueError, "changed while the report was made"):
            evidence.place(said, None, self.site)

    def test_a_comparison_that_could_not_write_its_pictures_is_said_and_never_why(self):
        # The row holds a text of the job's own on why, which may name a path of its machine. A report says that the
        # pictures could not be written, by a plain yes, and never the text: read from the row itself, and from
        # what a delivery hands over of it.
        for why in ("/srv/private/evidence: No space left on device", "", ["PRIVATE_ARGV"], {"error": "/srv/private"}, 7, 0, True, False):
            failed = measured(evidence_error=why)
            handed = evidence.gathered({"film": {"difference": {"visual": {OUTPUT: failed}}}}, {}, self.directory, DECLARED)
            self.assertIs(handed["commands"]["film"]["outputs"][OUTPUT]["verdict"]["evidence_error"], True, repr(why))
            for record in (self.record(failed), handed, evidence.published({evidence.KEY: handed})[evidence.KEY]):
                shown = self.only(record)
                self.assertIs(shown["unwritten"], True, repr(why))
                self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 0, "unreadable": 0, "too_large": 0}))
                for secret in PRIVATE:
                    self.assertNotIn(secret, json.dumps([handed, evidence.shown(record)]))
        # A row that says nothing of it says nothing of it in a report.
        for verdict in (measured(), measured(evidence_error=None)):
            self.assertNotIn("unwritten", self.only(self.record(verdict)))
            handed = evidence.gathered({"film": {"difference": {"visual": {OUTPUT: verdict}}}}, {}, self.directory, DECLARED)
            self.assertNotIn("evidence_error", handed["commands"]["film"]["outputs"][OUTPUT]["verdict"])
            self.assertNotIn("unwritten", self.only(handed))

    def test_a_frame_is_named_by_a_number_of_nine_digits_at_most(self):
        # The report's page and the run page read a frame's number of nine digits at most: a number beyond is the
        # number of no frame, so no picture is copied that a page would never show.
        most = evidence.MAX_FRAME
        self.assertEqual(most, 999999999)
        shown = self.only(self.record(measured(evidence=[self.pictures(most), self.pictures(most + 1), self.pictures(10 ** 30)])))
        self.assertEqual(([frame["frame"] for frame in shown["frames"]], shown["left_out"]), ([most], {"changed": 0, "unreadable": 2, "too_large": 0}))
        self.assertEqual(shown["frames"][0]["original"], "evidence/film/%s/frame-999999999-original.png" % FOLDER)
        # The worst frames of a figure and the ranges of frames above its bound are held to the same.
        verdict = measured()
        verdict["figures"]["largest_block"].update(frames=[most + 1, most, 5], outside=[[0, most + 1], [most - 1, most], [most + 1, most + 2], [7, 7]])
        said = self.only(self.record(verdict))["figures"]["largest_block"]
        self.assertEqual((said["frames"], said["outside"], said["frames_outside"]), ([most, 5], [[most - 1, most], [7, 7]], 3))

    def test_the_evidence_directory_is_a_folder_of_the_jobs_own_and_a_link_that_leads_to_itself_is_no_error(self):
        entry = self.pictures(17)
        verdict = measured(evidence=[entry])
        changed = ([], {"changed": 1, "unreadable": 0, "too_large": 0})

        def said(directory=None):
            record = self.record(verdict)
            record["directory"] = str(self.directory if directory is None else directory)
            shown = self.only(record)
            return shown["frames"] and [frame["frame"] for frame in shown["frames"]], shown["left_out"]

        self.assertEqual(said()[0], [17])
        # A job's directory often stands behind a link: what lies above the evidence directory is not looked at.
        behind = self.base / "behind"
        behind.symlink_to(self.base / "job", target_is_directory=True)
        self.assertEqual(said(behind / "product" / evidence.DIRECTORY)[0], [17])
        # The evidence directory itself is no link: a link in its place, to a folder that holds the row's bytes,
        # shows no picture.
        kept = self.base / "kept"
        self.directory.rename(kept)
        self.directory.symlink_to(kept, target_is_directory=True)
        self.assertEqual(hashlib.sha256((self.directory / "film" / FOLDER / "frame-17-original.png").read_bytes()).hexdigest(), entry["sha256"][0])
        self.assertEqual(said(), changed)
        self.directory.unlink()
        kept.rename(self.directory)
        self.assertEqual(said()[0], [17])
        # A file in its place, and nothing there.
        self.assertEqual(said(self.directory / "film" / FOLDER / "frame-17-original.png"), changed)
        self.assertEqual(said(self.base / "nowhere"), changed)
        # A link that leads to itself, wherever the folder is touched: the frame is left out and counted, and the
        # report is made.
        aside = self.base / "aside"
        for place in (self.directory / "film" / FOLDER, self.directory / "film", self.directory):
            place.rename(aside)
            place.symlink_to(place)
            self.assertEqual(said(), changed, place)
            place.unlink()
            aside.rename(place)
        self.assertEqual(said()[0], [17])
        # (Python says such a link by an error of its own in some versions, and by the file system's in others.)
        with mock.patch.object(Path, "resolve", side_effect=RuntimeError("Symlink loop from 'evidence'")):
            self.assertEqual(said(), changed)
        # A directory whose name no file system takes.
        self.assertEqual(said(str(self.directory) + "\0"), changed)
        # The same of a comparison's own folder.
        named = self.pictures(18, at="a1b2c3d4e5f60718")
        own = self.directory / "film" / FOLDER / "a1b2c3d4e5f60718"
        own.rename(aside)
        own.symlink_to(own)
        shown = self.only(self.record(measured(evidence=[named], evidence_at="a1b2c3d4e5f60718")))
        self.assertEqual((shown["frames"], shown["left_out"]), changed)


class ComparisonFolderTests(Job):
    """Each comparison keeps its pictures in a folder of its own, which its verdict names (``evidence_at``): a
    report shows the pictures of the comparison its delivery was decided by, whatever was compared after it."""
    KEPT, PUT_BACK = "0123456789abcdef", "fedcba9876543210"
    NONE = {"changed": 0, "unreadable": 0, "too_large": 0}

    def test_the_pictures_shown_are_those_of_the_comparison_the_delivery_was_decided_by(self):
        self.assertEqual(evidence.AT, "evidence_at")
        # One change was compared and kept. A second was compared after it and put back, so the first is delivered.
        # Both comparisons left pictures of frame 17 of the same output, under the same names.
        kept = self.pictures(17, at=self.KEPT)
        put_back = self.pictures(17, values=(90, 91, 92), at=self.PUT_BACK)
        record = self.record(measured(evidence=[kept], evidence_at=self.KEPT))
        shown = self.only(record)
        place = "evidence/film/%s/frame-17-%%s.png" % FOLDER
        self.assertEqual(shown["frames"], [{"figure": "largest_block", "frame": 17, "gain": 8, "original": place % "original",
                                            "candidate": place % "candidate", "difference": place % "difference"}])
        self.assertEqual(shown["left_out"], self.NONE)
        placed = evidence.place(evidence.shown(record), record, self.site)
        self.assertEqual(placed, [place % side for side in evidence.SIDES])
        self.assertEqual([(self.site / name).read_bytes() for name in placed], [png(10), png(11), png(8)])
        # The folder's name is the job's own: nothing a report says has it, and no path in its site.
        self.assertEqual(sorted(path.relative_to(self.site).as_posix() for path in self.site.rglob("*") if path.is_file()), sorted(placed))
        for name in (self.KEPT, self.PUT_BACK, "evidence_at"):
            self.assertNotIn(name, json.dumps(evidence.shown(record)))
        # (Had the second been delivered, its row would name its folder, and the report would show its pictures.)
        other = self.record(measured(evidence=[put_back], evidence_at=self.PUT_BACK))
        self.assertEqual(self.only(other)["frames"], shown["frames"])
        self.assertEqual((self.base / "other" / evidence.place(evidence.shown(other), other, self.base / "other")[0]).read_bytes(), png(90))
        # A row whose pictures are another comparison's shows none: the bytes in the folder it names are not its own.
        crossed = self.only(self.record(measured(evidence=[kept], evidence_at=self.PUT_BACK)))
        self.assertEqual((crossed["frames"], crossed["left_out"]), ([], {**self.NONE, "changed": 1}))
        # Every name a comparison may give its folder is read: letters, digits, "_" and "-", 64 characters at most.
        for name in ("a", "A_b-9", "7", "a" * 64):
            entry = self.pictures(21, at=name)
            self.assertEqual(len(self.only(self.record(measured(evidence=[entry], evidence_at=name)))["frames"]), 1, name)

    def test_a_row_that_names_no_folder_is_read_in_the_folder_of_the_output_itself(self):
        # A job whose comparisons name no folder kept the newest comparison's pictures alone, in the output's folder.
        old = self.pictures(17)
        self.pictures(17, values=(90, 91, 92), at=self.KEPT)
        for verdict in (measured(evidence=[old]), measured(evidence=[old], evidence_at=None)):
            shown = self.only(self.record(verdict))
            self.assertEqual(([frame["frame"] for frame in shown["frames"]], shown["left_out"]), ([17], self.NONE))
        record = self.record(measured(evidence=[old]))
        (name, *_) = evidence.place(evidence.shown(record), record, self.site)
        self.assertEqual((self.site / name).read_bytes(), png(10))
        # Such a row finds no picture that lies in a comparison's own folder, and one that names its folder finds none
        # that lies in the output's.
        within = self.pictures(18, at=self.KEPT)
        self.assertEqual(self.only(self.record(measured(evidence=[within])))["left_out"], {**self.NONE, "changed": 1})
        self.assertEqual(self.only(self.record(measured(evidence=[old], evidence_at=self.KEPT)))["left_out"], {**self.NONE, "changed": 1})

    def test_a_folder_named_in_another_way_is_no_place_a_report_reads(self):
        # The pictures lie wherever such a name could lead: in the output's own folder ("" and "."), in a folder of
        # that name where one can be made, in the folder above.
        entries = [self.pictures(17), self.pictures(18)]
        four = [*entries, self.pictures(3), self.pictures(4)]
        above = self.directory / "film"
        for frame in (17, 18):
            for side, value in zip(evidence.SIDES, (10, 11, 8)):
                (above / (evidence.NAME % (frame, side))).write_bytes(png(value))
        names = ("", ".", "..", "../" + FOLDER, "a/b", "/" + self.KEPT, "a b", "a.b", "-a", "_a", ".a", "a" * 65, "a\n", chr(233),
                 7, 0, True, False, [], {}, [self.KEPT], 1.5)
        for name in names:
            if isinstance(name, str) and name not in ("", ".", "..") and "/" not in name and "\n" not in name:
                for frame in (17, 18):
                    self.assertEqual(self.pictures(frame, at=name), entries[frame - 17])
            for verdict in (measured(evidence=entries, evidence_at=name), measured(evidence=[*entries, None], evidence_at=name)):
                shown = self.only(self.record(verdict))
                count = len(verdict["evidence"])
                self.assertEqual((shown["frames"], shown["left_out"]), ([], {**self.NONE, "unreadable": count}), repr(name))
            # The row's four entries are counted to the third, as they are where the folder is named well.
            self.assertEqual(self.only(self.record(measured(evidence=four, evidence_at=name)))["left_out"]["unreadable"], 3, repr(name))
            # Nothing is said of pictures where the row names none, however it names the folder.
            for none in ([], None, "evidence"):
                self.assertEqual(self.only(self.record(measured(evidence=none, evidence_at=name)))["left_out"], self.NONE, repr(name))
        # (The same rows are shown where they name no folder: the pictures are theirs.)
        self.assertEqual(len(self.only(self.record(measured(evidence=entries)))["frames"]), 2)

    def test_a_comparisons_folder_that_is_a_link_or_leads_elsewhere_shows_none(self):
        folder = self.directory / "film" / FOLDER
        entry = self.pictures(17, at=self.KEPT)
        verdict = measured(evidence=[entry], evidence_at=self.KEPT)
        self.assertEqual(len(self.only(self.record(verdict))["frames"]), 1)
        # A link in the folder's place, to a folder outside the job's evidence directory that holds the row's bytes.
        (folder / self.KEPT).rename(self.base / "kept")
        (folder / self.KEPT).symlink_to(self.base / "kept", target_is_directory=True)
        self.assertEqual(hashlib.sha256((folder / self.KEPT / "frame-17-original.png").read_bytes()).hexdigest(), entry["sha256"][0])
        shown = self.only(self.record(verdict))
        self.assertEqual((shown["frames"], shown["left_out"]), ([], {**self.NONE, "changed": 1}))
        # A link to another comparison's folder of the same output, which holds the same bytes: it is not the folder
        # the job's directory holds under that name.
        (folder / self.KEPT).unlink()
        self.assertEqual(self.pictures(17, at=self.PUT_BACK), entry)
        (folder / self.KEPT).symlink_to(self.PUT_BACK, target_is_directory=True)
        self.assertEqual(hashlib.sha256((folder / self.KEPT / "frame-17-original.png").read_bytes()).hexdigest(), entry["sha256"][0])
        self.assertEqual(self.only(self.record(verdict))["left_out"], {**self.NONE, "changed": 1})
        self.assertEqual(len(self.only(self.record(measured(evidence=[entry], evidence_at=self.PUT_BACK)))["frames"]), 1)
        # No folder of that name, a file of that name, a link that leads nowhere.
        for make in (lambda path: None, lambda path: path.write_bytes(png(10)), lambda path: path.symlink_to(self.base / "nowhere")):
            (folder / self.KEPT).unlink(missing_ok=True)
            make(folder / self.KEPT)
            self.assertEqual(self.only(self.record(verdict))["left_out"], {**self.NONE, "changed": 1})

    def test_the_copy_for_publication_counts_the_frames_by_the_same_rule_and_names_no_folder(self):
        entries = [self.pictures(17, at=self.KEPT), self.pictures(18, at=self.KEPT)]
        handed = {"status": "succeeded", evidence.KEY: self.record(measured(evidence=entries, evidence_at=self.KEPT))}
        local = self.only(handed[evidence.KEY])
        away = self.only(evidence.published(handed)[evidence.KEY])
        self.assertEqual([frame["frame"] for frame in local["frames"]], [17, 18])
        self.assertEqual((away["frames"], away["not_published"], away["left_out"]), ([], 2, self.NONE))
        self.assertNotIn(self.KEPT, json.dumps(away))
        # A row that names its folder in another way names no pictures a report can hold, in the copy as in the job's.
        for name in ("..", "a/b", "", 7):
            handed[evidence.KEY] = self.record(measured(evidence=entries, evidence_at=name))
            local = self.only(handed[evidence.KEY])
            away = self.only(evidence.published(handed)[evidence.KEY])
            self.assertEqual((local["frames"], local["left_out"]), ([], {**self.NONE, "unreadable": 2}), repr(name))
            self.assertEqual((away["frames"], away["not_published"], away["left_out"]), ([], 0, {**self.NONE, "unreadable": 2}), repr(name))


class CoverageTests(unittest.TestCase):
    def test_the_lines_that_never_ran_are_said_over_all_units_and_unit_by_unit(self):
        self.assertEqual(evidence.coverage(copy.deepcopy(COVERAGE)), {
            "commands": ["film"], "counted": 5120, "never": 840,
            "units": [{"id": "unit-scene-a", "files": 4, "spoken": 3, "counted": 900, "never": 200},
                      {"id": "unit-driver", "files": 2, "spoken": 0, "counted": 0, "never": 0}]})
        # Not measured is no record, and no record is nothing: never a zero.
        for none in (None, "not measured", [], 0, True):
            self.assertIsNone(evidence.coverage(none), none)
        self.assertEqual(evidence.coverage({}), {"commands": [], "counted": None, "never": None, "units": []})
        # By name and type: a number that is none is None, a unit or a command without an id of its own is left out.
        loud = copy.deepcopy(COVERAGE)
        loud.update(files={"/srv/private/src/a.c": [1, 2]}, argv=["PRIVATE_ARGV"], counted="/srv/private", never=-1,
                    commands=["film", "/srv/private", DIGEST, 7, "Film"])
        loud["units"]["unit-scene-a"].update(lines=["PRIVATE_ARGV"], files="/srv/private", spoken=1.5, counted=True, never=None)
        loud["units"].update({"/srv/private/unit": {"files": 1}, DIGEST: {"files": 1}, "unit-list": [1, 2]})
        said = evidence.coverage(loud)
        self.assertEqual(said, {"commands": ["film"], "counted": None, "never": None,
                                "units": [{"id": "unit-scene-a", "files": None, "spoken": None, "counted": None, "never": None},
                                          {"id": "unit-driver", "files": 2, "spoken": 0, "counted": 0, "never": 0}]})
        for secret in PRIVATE:
            self.assertNotIn(secret, json.dumps(said))


def counted(given):
    """What a report says of the record ``given`` of repeated passages whose every value is one a report says: the
    record, and beside each group's units and files how many they are."""
    return {**given, "groups": [{**row, "units_count": len(row["units"]), "files_count": len(row["files"])} for row in given["groups"]]}


class PassagesTests(unittest.TestCase):

    def test_the_groups_of_repeated_passages_are_said_with_how_each_ended(self):
        given = repeated()
        self.assertEqual(evidence.passages(copy.deepcopy(given)), counted(given))
        self.assertEqual([(row["units_count"], row["files_count"]) for row in evidence.passages(given)["groups"]], [(2, 2)] * 3)
        self.assertEqual(evidence.STATES, ("kept", "reverted", "unchanged"))
        # A job that never took the step has no record, and its report says nothing of passages.
        for none in (None, "none", [], 0):
            self.assertIsNone(evidence.passages(none), none)
        # A job that looked and found none says so; one that ended inside the step has no state of a group.
        nothing = repeated(found=0, kept=0, reverted=0, sent_back=0, groups=[], tokens=None)
        self.assertEqual(evidence.passages(nothing), nothing)
        open_ = repeated(settled=False, tokens=None, groups=[group(1, state=None, tokens=None)])
        self.assertEqual(evidence.passages(open_), counted(open_))
        self.assertEqual(evidence.passages({}), {
            "found": None, "kept": None, "reverted": None, "unchanged": None, "sent_back": None, "settled": None,
            "characters": None, "repeated": None, "saves": None, "left_out": None, "tokens": None, "groups": []})

    def test_nothing_but_the_named_fields_of_the_record_reaches_a_report(self):
        clean = evidence.passages(repeated())
        loud = repeated(argv=["PRIVATE_ARGV"], base="/srv/private/job", ties=[["unit-a", "unit-b"]], information={"sha256": DIGEST})
        loud["groups"][0].update(passages=[{"file": "/srv/private/src/a.c", "first": 1, "last": 9}], digest=DIGEST, reason="PRIVATE_ARGV")
        loud["tokens"]["tokenizer"] = "/srv/private"
        self.assertEqual(evidence.passages(loud), clean)
        wrong = repeated(found="/srv/private", kept=-1, reverted=1.5, unchanged=True, sent_back=[1], settled="yes", characters=DIGEST,
                            repeated=None, saves="PRIVATE_ARGV", left_out={"n": 4}, tokens={"before": "/srv/private", "after": -1})
        wrong["groups"] = [
            group(1, units=["unit-a", "/srv/private/unit", DIGEST, 7, "unit b"], host="/srv/private", file="/srv/private/shared.h",
                       files=["src/a.c", "/srv/private/b.c", "../c.c", DIGEST, "C:\\d.c"], repeated="PRIVATE_ARGV", saves=-1, state="/srv/private",
                       repairs=True, tokens=["/srv/private"]),
            group(2, id="/srv/private/group"), group(3, id=DIGEST), group(4, id=None), "passages-5", group(1, state="reverted")]
        said = evidence.passages(wrong)
        self.assertEqual({key: said[key] for key in said if key != "groups"}, {
            "found": None, "kept": None, "reverted": None, "unchanged": None, "sent_back": None, "settled": None,
            "characters": None, "repeated": None, "saves": None, "left_out": None, "tokens": {"before": None, "after": None}})
        # (A group is listed once, under an id of its own; the second row of an id is left out.)
        # (And how many units and files a group has is how many of them a report could name.)
        self.assertEqual(said["groups"], [{"id": "passages-1", "units": ["unit-a"], "units_count": 1, "host": None, "file": None,
                                           "files": ["src/a.c"], "files_count": 1,
                                           "repeated": None, "saves": None, "state": None, "repairs": None, "tokens": None}])
        for secret in PRIVATE:
            self.assertNotIn(secret, json.dumps([evidence.passages(loud), said]))
        # A report lists two hundred groups and fifty names of a list at most, and says how many groups it does not list.
        many = repeated(groups=[group(n, units=["unit-%d" % u for u in range(60)], files=["src/%d.c" % f for f in range(120)])
                                   for n in range(evidence.MAX_GROUPS + 3)])
        said = evidence.passages(many)
        self.assertEqual((len(said["groups"]), said["groups_not_listed"], len(said["groups"][0]["units"]), len(said["groups"][0]["files"])),
                         (evidence.MAX_GROUPS, 3, evidence.MAX_NAMES, evidence.MAX_NAMES))
        self.assertNotIn("groups_not_listed", clean)
        # Beside each list that was cut stands how many the group has: the number a page says, never the list's length.
        first = said["groups"][0]
        self.assertEqual((first["units_count"], first["files_count"], first["units"], first["files"]),
                         (60, 120, ["unit-%d" % u for u in range(50)], ["src/%d.c" % f for f in range(50)]))
        for none in (None, "src/a.c", {"src/a.c": 1}, 7):
            bare = evidence.passages(repeated(groups=[group(1, units=none, files=none)]))["groups"][0]
            self.assertEqual((bare["units"], bare["units_count"], bare["files"], bare["files_count"]), ([], 0, [], 0), none)
        # A group is listed once however many rows repeat its id, and the groups not listed are counted by their ids.
        # (No test holds the time this takes: the ids are held in one set, so that very many groups are read in one pass.)
        crowd = evidence.passages(repeated(groups=[group(n % 5000) for n in range(20000)]))
        self.assertEqual((len(crowd["groups"]), crowd["groups_not_listed"]), (evidence.MAX_GROUPS, 5000 - evidence.MAX_GROUPS))


class BesideTests(Job):
    SENTENCES = ["How the renders were compared.", "How the size was counted.", "Only ids and counts are included. No media is."]

    def test_a_report_holds_each_record_only_where_it_is_on_record(self):
        # A delivery without any of the three: nothing is added, and what the report says beside its tables is unchanged.
        for block in ({}, {"kind": "video", "match": "exact"}, {"coverage": None, "passages": None}, None, "block"):
            self.assertEqual(evidence.beside(block), {})
            self.assertEqual(evidence.beside(block, None), {})
        self.assertEqual(evidence.methodology(self.SENTENCES, {}), self.SENTENCES)
        block = {**TABLE, "coverage": COVERAGE, "passages": repeated()}
        said = evidence.beside(block, self.record())
        self.assertEqual(sorted(said), ["coverage", "evidence", "passages"])
        self.assertEqual((said["evidence"], said["coverage"], said["passages"]),
                         (evidence.shown(self.record()), evidence.coverage(block["coverage"]), evidence.passages(block["passages"])))
        self.assertEqual(sorted(evidence.beside({"coverage": COVERAGE})), ["coverage"])
        self.assertEqual(sorted(evidence.beside({"passages": block["passages"]})), ["passages"])
        self.assertEqual(sorted(evidence.beside(TABLE, self.record())), ["evidence"])
        # (A record of a hidden command alone shows nothing, so nothing is added for it.)
        self.assertEqual(evidence.beside(TABLE, self.record(tier="hidden")), {})

    def test_a_report_shows_frames_only_of_the_commands_its_own_table_shows_and_in_the_tables_order(self):
        # A record beside a block that says other things than the block's table of commands: its commands in
        # another order, a command the table hides under a tier of its own word, one the table does not have.
        def entry(tier="full"):
            return {"tier": tier, "outputs": {OUTPUT: {"verdict": measured()}}}
        record = {"directory": str(self.directory), "commands": {"zz-last": entry(), "secret": entry(), "ghost": entry(), "aa-first": entry("probe")}}
        self.assertEqual([command["id"] for command in evidence.shown(record)["commands"]], ["zz-last", "secret", "ghost", "aa-first"])
        block = {"commands": [{"id": "aa-first", "tier": "probe", "status": "within_bounds"}, {"id": "secret", "tier": "hidden"},
                              {"id": "never-compared", "tier": "full"}, {"id": "zz-last", "tier": "full"}, {"id": "aa-first", "tier": "full"}]}
        said = evidence.beside(block, record)["evidence"]
        self.assertEqual([command["id"] for command in said["commands"]], ["aa-first", "zz-last"])
        self.assertEqual(said["commands"][1], evidence.shown(record)["commands"][0])
        # What the report then says beside its tables is of what it shows.
        self.assertEqual(evidence.methodology(self.SENTENCES, evidence.beside(block, record)), [*self.SENTENCES[:2], evidence.FRAMES_SAID, self.SENTENCES[2]])
        # A block whose table shows none of the record's commands, or that has no table: no frames at all.
        for none in ({}, {"commands": None}, {"commands": "zz-last"}, {"commands": []}, {"commands": [{"id": "secret", "tier": "hidden"}]},
                     {"commands": [{"id": "zz-last", "tier": "hidden"}, {"id": "ghost"}, {"id": "ghost", "tier": None}, {"id": "ghost", "tier": "nightly"}]},
                     {"commands": [None, "zz-last", ["zz-last", "full"], {"id": 7, "tier": "full"}, {"id": ["zz-last"], "tier": "full"}, {"tier": "full"}]}):
            self.assertEqual(evidence.beside(none, record), {}, none)
            self.assertEqual(evidence.methodology(self.SENTENCES, evidence.beside(none, record)), self.SENTENCES)

    def test_a_report_says_beside_its_tables_what_it_shows_and_that_frames_of_the_film_are_in_it(self):
        # Each record a report shows has its paragraph, before the last one, which says what is included.
        block = {**TABLE, "coverage": COVERAGE, "passages": repeated()}
        figures = evidence.beside(block, self.record())
        self.assertEqual(evidence.methodology(self.SENTENCES, figures),
                         [*self.SENTENCES[:2], evidence.FRAMES_SAID, evidence.COVERAGE_SAID, evidence.PASSAGES_SAID, self.SENTENCES[2]])
        self.assertEqual(evidence.methodology(self.SENTENCES, evidence.beside({"coverage": COVERAGE})),
                         [*self.SENTENCES[:2], evidence.COVERAGE_SAID, self.SENTENCES[2]])
        self.assertEqual(evidence.methodology(self.SENTENCES, evidence.beside({"passages": block["passages"]})),
                         [*self.SENTENCES[:2], evidence.PASSAGES_SAID, self.SENTENCES[2]])
        # A report that holds pictures says that frames of the film are in it, in place of the sentence that no media is.
        # It says what the pictures are in a paragraph of its own, which a report without a picture does not have.
        with_pictures = evidence.beside(TABLE, self.record(measured(evidence=[self.pictures(17)])))
        self.assertEqual(evidence.methodology(self.SENTENCES, with_pictures),
                         [*self.SENTENCES[:2], evidence.FRAMES_SAID, evidence.SHOWN_SAID, evidence.PICTURES_SAID])
        self.assertIn("Those pictures are frames of the film itself", evidence.PICTURES_SAID)
        self.assertIn("or other media is.", evidence.PICTURES_SAID)
        self.assertIn("a picture is shown only where its bytes are the ones the comparison recorded", evidence.SHOWN_SAID)
        self.assertIn("it is no measure", evidence.SHOWN_SAID)
        # One that shows figures and frames' numbers and no picture (they were left out) keeps the sentence, and
        # says of no picture that it is shown.
        entry = self.pictures(17)
        (self.directory / "film" / FOLDER / "frame-17-original.png").write_bytes(png(99))
        without = evidence.beside(TABLE, self.record(measured(evidence=[entry])))
        self.assertEqual(without["evidence"]["commands"][0]["outputs"][0]["left_out"]["changed"], 1)
        self.assertEqual(evidence.methodology(self.SENTENCES, without), [*self.SENTENCES[:2], evidence.FRAMES_SAID, self.SENTENCES[2]])
        self.assertNotIn("Pictures are shown", evidence.FRAMES_SAID)
        self.assertNotIn("picture is shown", evidence.FRAMES_SAID)
        # The paragraphs say what a reader must know of each record.
        self.assertIn("evidence for a reader. Nothing on this page confirms or decides anything", evidence.FRAMES_SAID)
        self.assertIn("the first being 0", evidence.FRAMES_SAID)
        self.assertIn("counted on the original, before any author changed it", evidence.COVERAGE_SAID)
        self.assertIn("the lines that hold code", evidence.COVERAGE_SAID)
        self.assertIn("not how much the job removed", evidence.COVERAGE_SAID)
        self.assertIn("an upper estimate, not a result", evidence.PASSAGES_SAID)


class PublishedTests(Job):
    """A report that is published holds no picture of the film: the copy for publication of a report that does."""
    SENTENCES = BesideTests.SENTENCES

    def handed(self, entries):
        """The record a delivery hands its report, with what ``gathered`` made of one command."""
        return {"plan": {"operation": "capability_plan"}, "status": "succeeded", evidence.KEY: self.record(measured(evidence=entries))}

    def test_the_copy_of_a_report_for_publication_is_made_of_the_same_record_and_reads_no_picture(self):
        handed = self.handed([self.pictures(17), self.pictures(18, values=(20, 21, 8)), {"frame": "seventeen"}])
        kept = copy.deepcopy(handed)
        record = evidence.published(handed)
        # Everything of the record is as it was but the directory, and the part says that it is the published one.
        self.assertEqual(record, {**handed, evidence.KEY: {**handed[evidence.KEY], "directory": None, "published": True}})
        self.assertEqual((evidence.PUBLISHED, evidence.NOT_PUBLISHED), ("published", "not_published"))
        self.assertEqual(handed, kept)  # the delivery's own record is not changed
        local, away = self.only(handed[evidence.KEY]), self.only(record[evidence.KEY])
        self.assertEqual([frame["frame"] for frame in local["frames"]], [17, 18])
        self.assertNotIn("not_published", local)
        # The copy says what the job's own report says, the frames by their numbers, and holds no picture: it says how
        # many frames' pictures it does not hold. An entry that names no pictures is counted as it is in the job's.
        self.assertEqual({**away, "frames": local["frames"]}, {**local, "not_published": 2})
        self.assertEqual((away["frames"], away["left_out"]), ([], {"changed": 0, "unreadable": 1, "too_large": 0}))
        self.assertEqual(away["figures"]["largest_block"]["frames"], [17, 18, 3])
        # No picture is read for it, and none is written.
        with mock.patch.object(evidence, "_copy", side_effect=AssertionError("a picture was read")), \
                mock.patch.object(evidence, "_frames", side_effect=AssertionError("the evidence directory was read")):
            said = evidence.shown(record[evidence.KEY])
            self.assertEqual(evidence.place(said, record[evidence.KEY], self.site), [])
            # (Also where such a record names a directory: the mark decides, not the missing directory.)
            self.assertEqual(self.only({**record[evidence.KEY], "directory": str(self.directory)}), away)
        self.assertFalse(self.site.exists())
        for word in (".png", "evidence/", str(self.base)):
            self.assertNotIn(word, json.dumps(said))
        # The mark is the one ``published`` sets: a record without it is the job's own, which shows its pictures.
        for mark in (None, False, 1, "true"):
            self.assertEqual(len(self.only({**handed[evidence.KEY], "published": mark})["frames"]), 2, mark)
        # The count is of the frames the comparison wrote pictures of, as its row names them: where a picture is no
        # longer the recorded one, the job's own report shows a frame fewer and says why, and the copy counts as before.
        (self.directory / "film" / FOLDER / (evidence.NAME % (18, "candidate"))).write_bytes(png(99))
        later = self.only(handed[evidence.KEY])
        self.assertEqual(([frame["frame"] for frame in later["frames"]], later["left_out"]["changed"]), ([17], 1))
        self.assertEqual(self.only(record[evidence.KEY]), away)
        # A record that holds nothing of a comparison at the pictures has no other form: its report holds no picture
        # and is published as it is.
        for none in ({"plan": {}, "status": "succeeded"}, {evidence.KEY: None}, {evidence.KEY: "evidence"}, {evidence.KEY: []},
                     None, "record", []):
            self.assertIsNone(evidence.published(none), none)

    def test_the_copy_for_publication_says_where_the_pictures_are_and_keeps_the_sentence_that_no_media_is_included(self):
        handed = self.handed([self.pictures(17)])
        local = evidence.beside(TABLE, handed[evidence.KEY])
        away = evidence.beside(TABLE, evidence.published(handed)[evidence.KEY])
        self.assertEqual(evidence.methodology(self.SENTENCES, local),
                         [*self.SENTENCES[:2], evidence.FRAMES_SAID, evidence.SHOWN_SAID, evidence.PICTURES_SAID])
        self.assertEqual(evidence.methodology(self.SENTENCES, away),
                         [*self.SENTENCES[:2], evidence.FRAMES_SAID, evidence.NOT_PUBLISHED_SAID, self.SENTENCES[2]])
        self.assertIn("the copy of it that is made for publication holds none of these pictures", evidence.PICTURES_SAID)
        self.assertIn("A report that is published holds no picture of the film", evidence.NOT_PUBLISHED_SAID)
        self.assertIn("the pictures the comparison wrote of the worst frames are shown only in the report the job keeps on the machine "
                      "it ran on", evidence.NOT_PUBLISHED_SAID)
        # A copy that left no picture out (the row names none) says nothing of pictures.
        none = evidence.beside(TABLE, evidence.published(self.handed([]))[evidence.KEY])
        self.assertEqual(none["evidence"]["commands"][0]["outputs"][0]["not_published"], 0)
        self.assertEqual(evidence.methodology(self.SENTENCES, none), [*self.SENTENCES[:2], evidence.FRAMES_SAID, self.SENTENCES[2]])


if __name__ == "__main__":
    unittest.main()
