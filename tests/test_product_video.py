# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The fingerprint of a rendered video and its comparison (nanolize.product_video).

A fingerprint says what a file decodes to, not what its bytes are: the same film in another
wrapping is equal, one changed line of one scene is found at that scene's frames, and a file that
is another kind of film (frame count, codec, picture size) differs in its structure. What cannot be
decoded is refused with a sentence.
"""
import contextlib
import copy
import hashlib
import io
import json
import math
import os
import re
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import tracemalloc
import unittest
import wave
from pathlib import Path
from unittest import mock

from nanolize import cli, product_video, records

import product_sample

SHA = ["%064x" % number for number in range(64)]


def unit_list(hashes, step=1):
    return [[number * step, step, digest] for number, digest in enumerate(hashes)]


DECODER = "ffmpeg 7.0.2 build 0123456789ab"


def sealed(value):
    """A fingerprint with the digest of what it now holds."""
    for stream in value["streams"]:
        stream.update(units=len(value["units"][str(stream["index"])]),
                      sha256=records.digest(value["units"][str(stream["index"])]))
    value["digest"] = product_video.digest(value)
    return value


def made(video, audio=None, **facts):
    """A fingerprint as ``fingerprint`` makes one, of the given frame hashes (and packet hashes)."""
    streams = [{"index": 0, "type": "video", "codec": "h264", "width": 64, "height": 32, "pix_fmt": "yuv420p",
                "r_frame_rate": "24/1", "time_base": "1/24", "disposition": ["default"], "frame_facts": SHA[60],
                **facts}]
    units = {"0": unit_list(video)}
    if audio is not None:
        streams.append({"index": 1, "type": "audio", "codec": "aac", "sample_rate": "48000", "channels": 2,
                        "time_base": "1/48000", "language": "und", "disposition": ["default"],
                        "frame_facts": SHA[61]})
        units["1"] = unit_list(audio, 1024)
    return sealed({"schema": 2, "kind": "video", "decoder": DECODER,
                   "container": {"format": "mov,mp4,m4a,3gp,3g2,mj2", "start_time": "0.000000",
                                 "duration": "%.6f" % (len(video) / 24), "streams": len(streams), "chapters": []},
                   "streams": streams, "units": units})


def program(directory, name, script):
    """An executable shell script: a stand-in for ffmpeg or ffprobe."""
    path = Path(directory) / name
    path.write_text("#!/bin/sh\n" + script)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


class CompareTests(unittest.TestCase):
    """The comparison reads two fingerprints and runs nothing."""

    def test_equal_fingerprints_have_nothing_listed(self):
        ref = made(SHA[:6], SHA[10:14])
        report = product_video.compare(ref, json.loads(json.dumps(ref)))  # as read back from a saved file
        self.assertEqual(report, {"equal": True, "structure": [], "streams": [
            {"stream": 0, "type": "video", "units": [6, 6], "equal": 6, "differs": [], "first": None, "timing": []},
            {"stream": 1, "type": "audio", "units": [4, 4], "equal": 4, "differs": [], "first": None, "timing": []}]})

    def test_changed_frames_are_ranges_of_frame_numbers_and_no_hash_is_told(self):
        frames = SHA[:12]
        changed = frames[:3] + SHA[40:43] + frames[6:9] + SHA[50:51] + frames[10:]
        report = product_video.compare(made(frames, SHA[20:24]), made(changed, SHA[20:24]))
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [])
        self.assertEqual(report["streams"][0], {"stream": 0, "type": "video", "units": [12, 12], "equal": 8,
                                                "differs": [[3, 5], [9, 9]], "first": 3, "timing": []})
        self.assertEqual(report["streams"][1]["differs"], [])
        told = json.dumps(report)
        self.assertFalse([digest for digest in SHA if digest in told])

    def test_a_frame_at_another_time_is_a_timing_finding(self):
        ref, cand = made(SHA[:5]), made(SHA[:5])
        cand["units"]["0"][3][0] += 1
        cand["units"]["0"][4][1] = 2
        report = product_video.compare(ref, sealed(cand))
        self.assertFalse(report["equal"])
        self.assertEqual([report["streams"][0][key] for key in ("equal", "differs", "first", "timing")],
                         [5, [], None, [[3, 4]]])

    def test_another_number_of_frames_is_a_structure_finding_and_the_first_missing_frame_is_named(self):
        report = product_video.compare(made(SHA[:8]), made(SHA[:6]))
        self.assertFalse(report["equal"])
        self.assertIn({"stream": 0, "fields": {"units": [8, 6]}}, report["structure"])
        self.assertIn({"container": {"duration": ["0.333333", "0.250000"]}}, report["structure"])
        self.assertEqual(report["streams"], [{"stream": 0, "type": "video", "units": [8, 6], "equal": 6, "differs": [],
                                              "first": 6, "timing": []}])

    def test_another_codec_or_picture_is_a_structure_finding_of_that_stream(self):
        report = product_video.compare(made(SHA[:4], SHA[9:11]), made(SHA[:4], SHA[9:11], codec="hevc", width=128))
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [{"stream": 0, "fields": {"codec": ["h264", "hevc"], "width": [64, 128]}}])
        self.assertEqual([entry["first"] for entry in report["streams"]], [None, None])

    def test_a_stream_one_side_lacks_is_a_structure_finding(self):
        with_sound, silent = made(SHA[:4], SHA[9:11]), made(SHA[:4])
        report = product_video.compare(with_sound, silent)
        self.assertFalse(report["equal"])
        self.assertIn({"stream": 1, "missing": "candidate"}, report["structure"])
        self.assertEqual(report["streams"][1], {"stream": 1, "type": "audio", "units": [2, 0], "equal": 0, "differs": [],
                                                "first": 0, "timing": []})
        other = product_video.compare(silent, with_sound)
        self.assertFalse(other["equal"])
        self.assertIn({"stream": 1, "missing": "reference"}, other["structure"])

    def test_every_fact_of_a_stream_and_of_the_container_is_compared(self):
        ref = made(SHA[:4], SHA[9:11])
        for index, changed in ((0, {"pix_fmt": "yuv444p"}), (0, {"r_frame_rate": "25/1"}), (0, {"time_base": "1/25"}),
                               (0, {"disposition": []}), (0, {"frame_facts": SHA[50]}),
                               (0, {"side_data": [{"side_data_type": "Display Matrix", "rotation": 90}]}),
                               (1, {"sample_rate": "44100"}), (1, {"channels": 1}), (1, {"language": "fra"}),
                               (1, {"disposition": ["default", "forced"]})):
            with self.subTest(changed):
                cand = made(SHA[:4], SHA[9:11])
                cand["streams"][index].update(changed)
                report = product_video.compare(ref, sealed(cand))
                [key] = changed
                self.assertEqual([report["equal"], report["structure"]],
                                 [False, [{"stream": index, "fields": {key: [ref["streams"][index].get(key),
                                                                             changed[key]]}}]])
                self.assertEqual([entry["first"] for entry in report["streams"]], [None, None])
        for key, value in (("format", "matroska,webm"), ("start_time", "0.500000"), ("streams", 3),
                           ("chapters", [["1/1000", 0, 1000, "One"]])):
            with self.subTest(key):
                cand = made(SHA[:4], SHA[9:11])
                cand["container"][key] = value
                report = product_video.compare(ref, sealed(cand))
                self.assertEqual([report["equal"], report["structure"]],
                                 [False, [{"container": {key: [ref["container"][key], value]}}]])

    def test_two_fingerprints_that_differ_where_no_comparison_looks_are_never_equal(self):
        ref = made(SHA[:4], SHA[9:11])
        cand = sealed({**made(SHA[:4], SHA[9:11]), "more": "what a later version may hold"})
        report = product_video.compare(ref, cand)
        self.assertEqual([report["equal"], report["structure"]], [False, [{"digest": "differs"}]])
        self.assertEqual([entry["first"] for entry in report["streams"]], [None, None])
        self.assertTrue(product_video.compare(cand, cand)["equal"])

    def test_the_digest_is_the_canonical_one_taken_in_pieces(self):
        # More units than one piece holds, a stream without any, and streams whose numbers sort as words do.
        value = made(SHA[:6])
        value["units"] = {"0": unit_list([SHA[number % 64] for number in range(9000)]), "2": [], "10": unit_list(SHA[:3]),
                          "1": [[-5, 0, "caf\u00e9"]]}
        self.assertEqual(product_video.digest(value), records.digest({key: value[key] for key in value if key != "digest"}))
        for units in value["units"].values():
            self.assertEqual(product_video.units_digest(units), records.digest(units))
        self.assertEqual(product_video.digest({"units": 7, "digest": "left out"}), records.digest({"units": 7}))

    def test_fingerprints_of_two_decoders_are_not_compared(self):
        # Another version, and the same version in another build: neither is compared with this one.
        ref = made(SHA[:4], SHA[9:11])
        for decoder in ("ffmpeg 4.4.2 build 0123456789ab", "ffmpeg 7.0.2 build ba9876543210"):
            other = sealed({**made(SHA[:4], SHA[9:11]), "decoder": decoder})
            for sides in ((ref, other), (other, ref)):
                with self.assertRaisesRegex(product_video.Incomparable, r"made by ffmpeg [\d.]+ build \w+ and the "
                                                                        r"candidate's by ffmpeg [\d.]+ build \w+"):
                    product_video.compare(*sides)
        self.assertTrue(issubclass(product_video.Incomparable, ValueError))
        self.assertTrue(product_video.compare(other, copy.deepcopy(other))["equal"])

    def test_what_is_no_fingerprint_is_refused(self):
        ref = made(SHA[:4])
        for value, words in (({}, "no video fingerprint"), (None, "no video fingerprint"),
                             ({**ref, "schema": 1}, "no video fingerprint"),
                             ({key: value for key, value in ref.items() if key != "decoder"}, "no video fingerprint"),
                             ({**ref, "units": {"0": [[0, 1]]}}, "no video fingerprint"),
                             ({**ref, "units": {"0": unit_list(SHA[30:34])}}, "digest is not that of its content"),
                             ({**ref, "digest": SHA[0]}, "digest is not that of its content")):
            for sides in ((value, ref), (ref, value)):
                with self.assertRaisesRegex(ValueError, words):
                    product_video.compare(*sides)

    def test_a_saved_fingerprint_is_read_back_and_a_changed_one_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reference.json"
            ref = made(SHA[:4], SHA[9:11])
            path.write_text(json.dumps(ref))
            self.assertEqual(product_video.load(path), ref)
            changed = copy.deepcopy(ref)
            changed["units"]["0"][2][2] = SHA[33]
            path.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "digest is not that of its content"):
                product_video.load(path)
            path.write_text("not json")
            with self.assertRaisesRegex(ValueError, "is no fingerprint file"):
                product_video.load(path)
            # What is saved is a fingerprint: one that would not be read back is not written.
            product_video.save(ref, Path(directory) / "saved.json")
            self.assertEqual(product_video.load(Path(directory) / "saved.json"), ref)
            with self.assertRaisesRegex(ValueError, "digest is not that of its content"):
                product_video.save(changed, Path(directory) / "changed.json")
            self.assertFalse((Path(directory) / "changed.json").exists())
            with self.assertRaisesRegex(ValueError, "is no fingerprint file"):
                product_video.load(Path(directory) / "absent.json")

    def test_ranges(self):
        self.assertEqual(product_video.ranges([]), [])
        self.assertEqual(product_video.ranges([0, 1, 2, 5, 7, 8]), [[0, 2], [5, 5], [7, 8]])


def stand_in(directory, name, version, configuration="--enable-gpl", knows=""):
    """A program that answers what ffmpeg (or ffprobe, by its name) says of itself: its version and
    configuration, then the lines ``knows`` (what its help and its list of sections name)."""
    kind = "ffprobe" if "probe" in name else "ffmpeg"
    lines = ["%s version %s Copyright (c) the developers" % (kind, version), "configuration: " + configuration,
             *knows.split("\n")]
    # (No here-document: a shell may write one into a file, and these programs may write none.)
    return program(directory, name, "printf '%%s\\n' %s\n" % " ".join(shlex.quote(line) for line in lines))


@unittest.skipIf(shutil.which("sh") is None, "needs sh")
class ToolsTests(unittest.TestCase):
    OLD, NEW = "4.4.2-0ubuntu0.22.04.1", "7.0.2-static"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.top = Path(directory.name)
        for name in ("bin", "named", "empty", "other"):
            (self.top / name).mkdir()
        self.on_path = [stand_in(self.top / "bin", name, self.OLD) for name in ("ffmpeg", "ffprobe")]
        self.named = [stand_in(self.top / "named", name, self.NEW,
                               knows="-fps_mode  set framerate mode\n.A.. side_data/frame_side_data")
                      for name in ("my-ffmpeg", "my-ffprobe")]
        self.path = {"PATH": str(self.top / "bin")}

    def test_the_programs_on_the_path_are_found_with_what_the_build_says_of_itself(self):
        found = product_video.tools(self.path)
        self.assertEqual({key: found[key] for key in ("ffmpeg", "ffprobe", "version", "passthrough", "side_data")},
                         {"ffmpeg": self.on_path[0], "ffprobe": self.on_path[1], "version": "4.4.2",
                          "passthrough": ["-vsync", "0"], "side_data": "side_data"})
        self.assertEqual(sorted(found), ["build", "ffmpeg", "ffprobe", "passthrough", "side_data", "version"])
        self.assertRegex(found["build"], r"\A[0-9a-f]{12}\Z")
        self.assertEqual(product_video.tools(self.path), found)

    def test_a_named_program_goes_before_the_path(self):
        env = {**self.path, "NANOLIZE_FFMPEG": self.named[0], "NANOLIZE_FFPROBE": self.named[1]}
        found = product_video.tools(env)
        self.assertEqual([found["ffmpeg"], found["ffprobe"], found["version"]], [*self.named, "7.0.2"])
        # What a build knows is asked of it: this one's help names -fps_mode and its sections the frame's own.
        self.assertEqual([found["passthrough"], found["side_data"]], [["-fps_mode", "passthrough"], "frame_side_data"])

    def test_the_process_environment_is_read_when_none_is_given(self):
        with mock.patch.dict(os.environ, {**self.path, "NANOLIZE_FFMPEG": self.on_path[0]}):
            os.environ.pop("NANOLIZE_FFPROBE", None)
            self.assertEqual(product_video.tools(), product_video.tools(self.path))

    def test_the_two_programs_must_be_of_one_version(self):
        for env in ({**self.path, "NANOLIZE_FFPROBE": self.named[1]}, {**self.path, "NANOLIZE_FFMPEG": self.named[0]}):
            with self.assertRaisesRegex(product_video.ToolMissing, r"is version \S+ and \S+ is version \S+: the two "
                                                                   "must be of one build"):
                product_video.tools(env)

    def test_the_build_is_more_than_the_version(self):
        usual = product_video.tools(self.path)["build"]
        # The same release configured otherwise, and the same ffmpeg beside an ffprobe that says something else.
        for which in (0, 1):
            pair = list(self.on_path)
            pair[which] = stand_in(self.top / "other", ("ffmpeg", "ffprobe")[which], self.OLD,
                                   configuration="--enable-gpl --disable-asm")
            other = product_video.tools({"PATH": "", "NANOLIZE_FFMPEG": pair[0], "NANOLIZE_FFPROBE": pair[1]})
            self.assertEqual(other["version"], "4.4.2")
            self.assertNotEqual(other["build"], usual)

    def test_a_missing_program_is_said_with_the_way_to_name_it(self):
        with self.assertRaisesRegex(product_video.ToolMissing, "ffmpeg was not found: put it on PATH or name it with "
                                                               "NANOLIZE_FFMPEG"):
            product_video.tools({"PATH": str(self.top / "empty")})
        with self.assertRaisesRegex(product_video.ToolMissing, "ffprobe was not found.*NANOLIZE_FFPROBE"):
            product_video.tools({"PATH": str(self.top / "empty"), "NANOLIZE_FFMPEG": self.named[0]})
        with self.assertRaisesRegex(product_video.ToolMissing, "ffmpeg was not found"):
            product_video.tools({})  # no PATH at all: nothing of this process's is searched in its place
        self.assertTrue(issubclass(product_video.ToolMissing, ValueError))

    def test_no_program_is_taken_from_the_working_directory(self):
        # An empty entry of PATH and a relative one stand for the directory the verifier happens to be in.
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.top / "bin")
        for path in ("", ":", ".", ":/nonexistent", "/nonexistent:", "/nonexistent::/nowhere", "../bin"):
            with self.subTest(path):
                with self.assertRaisesRegex(product_video.ToolMissing, "ffmpeg was not found"):
                    product_video.tools({"PATH": path})
        found = product_video.tools({"PATH": ":.:/nonexistent:" + str(self.top / "bin")})
        self.assertEqual([found["ffmpeg"], found["ffprobe"]], self.on_path)
        with self.assertRaisesRegex(product_video.ToolMissing, "NANOLIZE_FFMPEG names no program that can be run by an "
                                                               "absolute path: ./ffmpeg"):
            product_video.tools({**self.path, "NANOLIZE_FFMPEG": "./ffmpeg"})

    def test_a_name_that_is_no_program_is_refused_and_the_path_is_not_tried_in_its_place(self):
        plain = self.top / "named" / "notes.txt"
        plain.write_text("no program")
        for named in (str(self.top / "named" / "absent"), str(plain), str(self.top / "named")):
            with self.assertRaisesRegex(product_video.ToolMissing, "NANOLIZE_FFMPEG names no program that can be run"):
                product_video.tools({**self.path, "NANOLIZE_FFMPEG": named})

    def test_a_program_that_is_no_ffmpeg_is_refused(self):
        other = program(self.top / "named", "other", "echo 'convert 1.0'\n")
        with self.assertRaisesRegex(product_video.ToolMissing, "does not answer -version as ffmpeg does"):
            product_video.tools({**self.path, "NANOLIZE_FFMPEG": other})
        failing = program(self.top / "named", "failing", "echo 'ffmpeg version 4.4.2'; exit 3\n")
        with self.assertRaisesRegex(product_video.ToolMissing, "does not answer -version as ffmpeg does"):
            product_video.tools({**self.path, "NANOLIZE_FFMPEG": failing})
        # An ffprobe is no ffmpeg, and the reverse.
        with self.assertRaisesRegex(product_video.ToolMissing, "does not answer -version as ffmpeg does"):
            product_video.tools({"PATH": "", "NANOLIZE_FFMPEG": self.on_path[1], "NANOLIZE_FFPROBE": self.on_path[1]})

    def test_a_build_without_a_release_number_is_named_by_its_whole_word_and_asked_what_it_knows(self):
        # A build of a day says nothing by its number: it is asked. This one knows neither newer name.
        word = "N-71064-gd5e603ddc0-static"
        pair = [stand_in(self.top / "other", name, word) for name in ("ffmpeg", "ffprobe")]
        found = product_video.tools({"PATH": "", "NANOLIZE_FFMPEG": pair[0], "NANOLIZE_FFPROBE": pair[1]})
        self.assertEqual([found["version"], found["passthrough"], found["side_data"]], [word, ["-vsync", "0"], "side_data"])
        pair = [stand_in(self.top / "named", name, "n6.1.1-3-g1a2b3c", knows="-fps_mode set framerate mode")
                for name in ("tagged-ffmpeg", "tagged-ffprobe")]
        found = product_video.tools({"PATH": "", "NANOLIZE_FFMPEG": pair[0], "NANOLIZE_FFPROBE": pair[1]})
        self.assertEqual([found["version"], found["passthrough"]], ["6.1.1", ["-fps_mode", "passthrough"]])


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class FingerprintTests(unittest.TestCase):
    """Fingerprints of real files: the sample's film and what ffmpeg makes of it."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        product_sample.project(cls.top / "original", commit=False)
        cls.film = product_sample.render(cls.top / "original")
        cls.reference = product_video.fingerprint(cls.film)

    def ffmpeg(self, *arguments):
        """Make a file from the film with the verifier's ffmpeg."""
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", *map(str, arguments)],
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)

    def recording(self, name):
        """Stand-ins for both programs that write down how they were started and then are the real ones:
        (tools, the file of ffmpeg's arguments, the file of ffprobe's)."""
        found, records = dict(self.tools), []
        for kind in ("ffmpeg", "ffprobe"):
            records.append(self.top / ("%s-%s.txt" % (name, kind)))
            found[kind] = program(self.top, "%s-%s" % (name, kind), "printf '%%s\\n' \"$@\" >> %s\nexec %s \"$@\"\n"
                                  % (shlex.quote(str(records[-1])), shlex.quote(self.tools[kind])))
        return found, records

    def test_the_fingerprint_holds_the_facts_and_one_unit_for_each_frame_and_packet(self):
        value = self.reference
        self.assertEqual(sorted(value), ["container", "decoder", "digest", "kind", "schema", "streams", "units"])
        self.assertEqual([value["schema"], value["kind"], value["decoder"]],
                         [2, "video", "ffmpeg %s build %s" % (self.tools["version"], self.tools["build"])])
        self.assertEqual(value["container"], {"format": "mov,mp4,m4a,3gp,3g2,mj2", "start_time": "0.000000",
                                              "duration": "2.000000", "streams": 2, "chapters": []})
        video, audio = value["streams"]
        self.assertEqual({key: video[key] for key in ("index", "type", "codec", "profile", "width", "height", "pix_fmt",
                                                      "r_frame_rate", "time_base", "nb_frames", "disposition",
                                                      "units")},
                         {"index": 0, "type": "video", "codec": "h264", "profile": "High", "width": 64, "height": 32,
                          "pix_fmt": "yuv420p", "r_frame_rate": "24/1", "time_base": "1/12288", "nb_frames": "48",
                          "disposition": ["default"], "units": 48})
        self.assertEqual({key: audio[key] for key in ("index", "type", "codec", "sample_fmt", "sample_rate",
                                                      "channels", "time_base", "disposition")},
                         {"index": 1, "type": "audio", "codec": "aac", "sample_fmt": "fltp", "sample_rate": "48000",
                          "channels": 2, "time_base": "1/48000", "disposition": ["default"]})
        # No fact of a stream that is not one of the named ones: a bit rate or a title changes with a re-mux.
        allowed = {"index", "language", "disposition", "side_data", "frame_facts", "units", "sha256"} | {
            product_video.RENAMED.get(key, key) for key in product_video.STREAM_KEYS}
        self.assertEqual([sorted(set(stream) - allowed) for stream in value["streams"]], [[], []])
        self.assertTrue(all(product_video._SHA256.match(stream["frame_facts"]) for stream in value["streams"]))
        self.assertEqual(sorted(value["units"]), ["0", "1"])
        # A unit's time and duration are the file's, in the stream's own time base: a frame of a 24th of a
        # second is 512 of 1/12288, a packet of 1024 samples 1024 of 1/48000.
        self.assertEqual([unit[:2] for unit in value["units"]["0"]], [[number * 512, 512] for number in range(48)])
        self.assertEqual([unit[0] for unit in value["units"]["1"]], [number * 1024 for number in range(audio["units"])])
        self.assertEqual([unit[1] for unit in value["units"]["1"]][:-1], [1024] * (audio["units"] - 1))
        self.assertTrue(all(product_video._SHA256.match(unit[2]) for units in value["units"].values() for unit in units))
        for stream in value["streams"]:
            self.assertEqual(stream["units"], len(value["units"][str(stream["index"])]))
            self.assertEqual(stream["sha256"], records.digest(value["units"][str(stream["index"])]))
        self.assertEqual(value["digest"], product_video.digest(value))
        self.assertEqual(value["digest"], records.digest({key: value[key] for key in value if key != "digest"}))
        self.assertEqual(product_video.check(json.loads(json.dumps(value))), value)

    def test_a_fingerprint_names_its_decoder_by_its_build_and_another_decoders_is_not_compared(self):
        for changed in ({"version": self.tools["version"] + ".1"}, {"build": "0123456789ab"}):
            found = {**self.tools, **changed}
            other = product_video.fingerprint(self.film, tools=found)
            self.assertEqual(other["decoder"], "ffmpeg %s build %s" % (found["version"], found["build"]))
            self.assertNotEqual(other["digest"], self.reference["digest"])
            with self.assertRaisesRegex(product_video.Incomparable, "only fingerprints of one decoder are compared"):
                product_video.compare(self.reference, other)
        # Two paths alone are enough to name the programs: what else is needed is asked of them.
        named = {"ffmpeg": self.tools["ffmpeg"], "ffprobe": self.tools["ffprobe"]}
        self.assertEqual(product_video.fingerprint(self.film, tools=named), self.reference)

    def test_a_frame_hash_is_the_hash_of_the_raw_decoded_picture_and_a_packets_of_its_samples(self):
        # Independent of the framehash muxer: the frames written out raw, cut by the picture's size and hashed here.
        raw = self.top / "frames.yuv"
        self.ffmpeg("-i", self.film, "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "yuv420p", raw)
        data, size = raw.read_bytes(), 64 * 32 * 3 // 2
        self.assertEqual(len(data), 48 * size)
        self.assertEqual([unit[2] for unit in self.reference["units"]["0"]],
                         [hashlib.sha256(data[number * size:(number + 1) * size]).hexdigest() for number in range(48)])
        # The sound as 32-bit floats, two channels: 1024 samples a packet.
        raw = self.top / "samples.f32"
        self.ffmpeg("-i", self.film, "-map", "0:a:0", "-f", "f32le", "-c:a", "pcm_f32le", raw)
        data, size = raw.read_bytes(), 1024 * 2 * 4
        self.assertEqual([unit[2] for unit in self.reference["units"]["1"]],
                         [hashlib.sha256(data[start:start + size]).hexdigest() for start in range(0, len(data), size)])

    def test_the_same_film_in_another_wrapping_is_equal_though_its_bytes_differ(self):
        wrapped = self.top / "wrapped.mp4"
        self.ffmpeg("-i", self.film, "-c", "copy", "-metadata", "title=Another title", "-metadata",
                    "comment=wrapped again", "-movflags", "+faststart", wrapped)
        self.assertNotEqual(wrapped.read_bytes(), self.film.read_bytes())
        again = product_video.fingerprint(wrapped)
        self.assertEqual(again["digest"], self.reference["digest"])
        self.assertEqual(again, self.reference)
        self.assertTrue(product_video.compare(self.reference, again)["equal"])

    def test_one_changed_line_of_a_scene_differs_at_exactly_that_scenes_frames(self):
        for scene, old, new, frames in (
                ("src/scene_b.c", "sin(40.0 * r - 3.0 * t)", "sin(41.0 * r - 3.0 * t)", [24, 47]),
                ("src/scene_a.c", "to8(u * v + 0.2 * sin(t))", "to8(u * v * 0.9 + 0.2 * sin(t))", [0, 23])):
            with self.subTest(scene):
                tree = self.top / ("changed-" + Path(scene).stem)
                product_sample.project(tree, commit=False)
                product_sample.edit(tree, scene, old, new)
                report = product_video.compare(self.reference, product_video.fingerprint(product_sample.render(tree)))
                self.assertFalse(report["equal"])
                self.assertEqual(report["structure"], [])
                video, audio = report["streams"]
                self.assertEqual(video, {"stream": 0, "type": "video", "units": [48, 48], "equal": 24,
                                         "differs": [frames], "first": frames[0], "timing": []})
                self.assertEqual([audio["differs"], audio["first"], audio["timing"]], [[], None, []])

    def test_a_changed_score_differs_in_the_sound_alone(self):
        tree = self.top / "score"
        product_sample.project(tree, commit=False)
        product_sample.edit(tree, "tools/score.py", "2 * math.pi * 330 * t", "2 * math.pi * 331 * t")
        report = product_video.compare(self.reference, product_video.fingerprint(product_sample.render(tree)))
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [])
        video, audio = report["streams"]
        self.assertEqual([video["equal"], video["differs"], video["first"]], [48, [], None])
        self.assertEqual(audio["units"][0], audio["units"][1])
        self.assertEqual(audio["first"], 0)
        self.assertLess(audio["equal"], audio["units"][0])

    def test_another_number_of_frames_codec_or_picture_size_is_a_structure_finding(self):
        shorter = self.top / "shorter.mp4"
        self.ffmpeg("-i", self.film, "-c", "copy", "-frames:v", 40, shorter)
        report = product_video.compare(self.reference, product_video.fingerprint(shorter))
        self.assertFalse(report["equal"])
        [fields] = [entry["fields"] for entry in report["structure"] if entry.get("stream") == 0]
        self.assertEqual([fields["units"], fields["nb_frames"]], [[48, 40], ["48", "40"]])
        self.assertEqual([report["streams"][0][key] for key in ("units", "equal", "differs", "first")],
                         [[48, 40], 40, [], 40])

        recoded = self.top / "recoded.mp4"
        self.ffmpeg("-i", self.film, "-c:v", "mpeg4", "-q:v", 2, "-c:a", "copy", recoded)
        report = product_video.compare(self.reference, product_video.fingerprint(recoded))
        self.assertFalse(report["equal"])
        [fields] = [entry["fields"] for entry in report["structure"] if entry.get("stream") == 0]
        self.assertEqual(fields["codec"], ["h264", "mpeg4"])

        product_sample.project(self.top / "small", commit=False)
        small = product_video.fingerprint(product_sample.render(self.top / "small", width=32))
        report = product_video.compare(self.reference, small)
        self.assertFalse(report["equal"])
        [fields] = [entry["fields"] for entry in report["structure"] if entry.get("stream") == 0]
        self.assertEqual([fields["width"], fields["height"]], [[64, 32], [32, 16]])

        silent = self.top / "silent.mp4"
        self.ffmpeg("-i", self.film, "-c", "copy", "-an", silent)
        report = product_video.compare(self.reference, product_video.fingerprint(silent))
        self.assertFalse(report["equal"])
        self.assertIn({"stream": 1, "missing": "candidate"}, report["structure"])
        self.assertEqual(report["streams"][0]["first"], None)

    def test_another_container_and_a_later_start_are_structure_findings(self):
        # The same packets in Matroska: another format, another time base, and so other numbers for the same times.
        other = self.top / "film.mkv"
        self.ffmpeg("-i", self.film, "-c", "copy", other)
        report = product_video.compare(self.reference, product_video.fingerprint(other))
        self.assertFalse(report["equal"])
        [container] = [entry["container"] for entry in report["structure"] if "container" in entry]
        self.assertEqual(container["format"], ["mov,mp4,m4a,3gp,3g2,mj2", "matroska,webm"])
        [fields] = [entry["fields"] for entry in report["structure"] if entry.get("stream") == 0]
        self.assertEqual(fields["time_base"], ["1/12288", "1/1000"])
        self.assertEqual(report["streams"][0]["differs"], [])  # the pictures are the same ones
        # The film half a second later: every frame's time is another, and the container says where it starts.
        late = self.top / "late.mp4"
        self.ffmpeg("-itsoffset", "0.5", "-i", self.film, "-c", "copy", "-an", late)
        report = product_video.compare(self.reference, product_video.fingerprint(late))
        self.assertFalse(report["equal"])
        [container] = [entry["container"] for entry in report["structure"] if "container" in entry]
        self.assertEqual(container["start_time"], ["0.000000", "0.500000"])
        self.assertEqual([report["streams"][0]["differs"], report["streams"][0]["timing"]], [[], [[0, 47]]])
        self.assertEqual(product_video.fingerprint(late)["units"]["0"][0][0], 6144)

    def test_a_file_that_is_cut_off_is_refused_with_a_sentence(self):
        data = self.film.read_bytes()
        cut = self.top / "cut.mp4"
        cut.write_bytes(data[:len(data) // 2])
        with self.assertRaisesRegex(product_video.MediaError, r"cut\.mp4 is not a media file ffprobe can read: "):
            product_video.fingerprint(cut)
        # A file whose index is whole and whose frames are not: it opens, and it does not decode to the end.
        front = self.top / "front.mp4"
        self.ffmpeg("-i", self.film, "-c", "copy", "-movflags", "+faststart", front)
        data = front.read_bytes()
        front.write_bytes(data[:len(data) * 2 // 3])
        with self.assertRaisesRegex(product_video.MediaError, r"front\.mp4 does not decode without an error: "):
            product_video.fingerprint(front)
        self.assertTrue(issubclass(product_video.MediaError, ValueError))

    def test_what_is_no_media_file_is_refused_with_a_sentence(self):
        text = self.top / "notes.txt"
        text.write_text("a film in words\n" * 40)
        empty = self.top / "empty.mp4"
        empty.write_bytes(b"")
        noise = self.top / "noise.mp4"
        noise.write_bytes(os.urandom(20000))
        for path, words in ((text, r"notes\.txt is text, not a media file"),
                            (empty, r"empty\.mp4 is not a media file ffprobe can read"),
                            (noise, r"noise\.mp4 is not a media file ffprobe can read"),
                            (self.top / "absent.mp4", r"No file to read: absent\.mp4"),
                            (self.top, "No file to read: ")):
            with self.subTest(path.name):
                with self.assertRaisesRegex(product_video.MediaError, words):
                    product_video.fingerprint(path)

    def test_a_file_that_only_names_other_files_is_refused(self):
        # Such a file decodes to whatever the named file holds: a candidate's output could name the original's film.
        scripts = {"list.ffconcat": "ffconcat version 1.0\n%sfile '%s'\n",
                   "list.m3u8": "#EXTM3U\n%s#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\n%s\n#EXT-X-ENDLIST\n"}
        for name, text in scripts.items():
            with self.subTest(name):
                listing = self.film.parent / name
                listing.write_text(text % ("", self.film.name))
                with self.assertRaisesRegex(product_video.MediaError, "%s is text, not a media file" % name):
                    product_video.fingerprint(listing)
                # The same script with a byte in a comment that makes it no text: ffprobe is asked, and it may
                # open no format that reads other files.
                listing.write_bytes((text % ("# \xff\xfe\n", self.film.name)).encode("latin-1"))
                with self.assertRaisesRegex(product_video.MediaError,
                                            r"%s is no file that is read here: its format \((concat|hls)" % name):
                    product_video.fingerprint(listing)

    def test_a_still_picture_and_an_animation_are_refused_for_what_they_say_about_their_display(self):
        self.ffmpeg("-i", self.film, "-frames:v", 1, self.top / "still.png")
        self.ffmpeg("-i", self.film, "-an", self.top / "moving.gif")
        for name, kind in (("still.png", "png_pipe"), ("moving.gif", "gif")):
            with self.assertRaisesRegex(product_video.MediaError, r"%s is a still picture or an animation \(%s\): a "
                                                                  "fingerprint does not hold what such a file says "
                                                                  "about its display" % (name, kind)):
                product_video.fingerprint(self.top / name)

    def test_a_file_without_a_stream_to_decode_is_refused(self):
        with mock.patch.object(product_video, "_probe", return_value=({"format_name": "mov"}, [], [])):
            with self.assertRaisesRegex(product_video.MediaError, "film-64.mp4 has no stream"):
                product_video.fingerprint(self.film)
        subtitles = [{"index": 0, "codec_type": "subtitle", "codec_name": "mov_text"}]
        with mock.patch.object(product_video, "_probe", return_value=({"format_name": "mov"}, subtitles, [])):
            with self.assertRaisesRegex(product_video.MediaError, "has no video and no audio stream"):
                product_video.fingerprint(self.film)

    def test_more_units_than_a_fingerprint_holds_is_refused(self):
        units = self.reference["streams"][0]["units"] + self.reference["streams"][1]["units"]
        for limit in (100, units - 1):
            with mock.patch.object(product_video, "MAX_UNITS", limit):
                with self.assertRaisesRegex(product_video.MediaError, "more than %d frames and packets" % limit):
                    product_video.fingerprint(self.film)
        with mock.patch.object(product_video, "MAX_UNITS", units):
            self.assertEqual(product_video.fingerprint(self.film), self.reference)
        self.assertEqual(product_video.MAX_UNITS, 600_000)
        # The count is known from ffprobe's frames: a file beyond it is refused before ffmpeg is started.
        started = self.top / "started.txt"
        marking = program(self.top, "marking-ffmpeg", "echo started >> %s\nexec %s \"$@\"\n"
                          % (shlex.quote(str(started)), shlex.quote(self.tools["ffmpeg"])))
        with mock.patch.object(product_video, "WRITES", 1 << 20):
            with mock.patch.object(product_video, "MAX_UNITS", units - 1):
                with self.assertRaisesRegex(product_video.MediaError, "more than %d frames and packets" % (units - 1)):
                    product_video.fingerprint(self.film, tools={**self.tools, "ffmpeg": marking})
            self.assertFalse(started.exists())
            self.assertEqual(product_video.fingerprint(self.film, tools={**self.tools, "ffmpeg": marking}),
                             self.reference)
            self.assertTrue(started.exists())
        # The decoder's own count is held to the same: here ffprobe is let through and ffmpeg is not.
        with mock.patch.object(product_video, "_frames", side_effect=self.unbounded(units)), \
                mock.patch.object(product_video, "MAX_UNITS", units - 1):
            with self.assertRaisesRegex(product_video.MediaError, "more than %d frames and packets" % (units - 1)):
                product_video.fingerprint(self.film)

    def unbounded(self, units):
        """_frames as it is, with the limit lifted while it runs."""
        real = product_video._frames

        def run(*arguments):
            limit = product_video.MAX_UNITS
            product_video.MAX_UNITS = units
            try:
                return real(*arguments)
            finally:
                product_video.MAX_UNITS = limit
        return run

    def test_a_program_that_does_not_end_is_stopped_at_the_time_limit(self):
        for kind, words in (("ffmpeg", "was not decoded within 1 seconds"), ("ffprobe", "was not read within 1 seconds")):
            with self.subTest(kind), mock.patch.object(product_video, "WRITES", 1 << 20):
                note = self.top / ("slow-%s.pid" % kind)
                slow = program(self.top, "slow-" + kind, "echo $$ > %s\nexec sleep 300\n" % shlex.quote(str(note)))
                started = time.monotonic()
                with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 " + words):
                    product_video.fingerprint(self.film, tools={**self.tools, kind: slow}, timeout=1)
                self.assertLess(time.monotonic() - started, 60)
                with self.assertRaises(ProcessLookupError):  # the stopped program is gone and was waited for
                    os.kill(int(note.read_text()), 0)

    def test_what_the_decoder_writes_that_is_no_frame_hash_is_refused(self):
        line = "0, 0, 0, 1, 3072, %s" % SHA[1]
        for script, words in (("echo '0, 0, 0, 1, 3072, nothash'\n", "wrote a line that is no frame hash"),
                              ("echo '7, 0, 0, 1, 3072, %s'\n" % SHA[1], "wrote a line that is no frame hash"),
                              ("echo '-1, 0, 0, 1, 3072, %s'\n" % SHA[1], "wrote a line that is no frame hash"),
                              ("echo '%s, 9'\n" % line, "wrote a line that is no frame hash"),
                              ("echo '0, 0, 0, 1, %s'\n" % SHA[1], "wrote a line that is no frame hash"),
                              ("echo 'Conversion failed' >&2; exit 1\n", "does not decode without an error: Conversion"),
                              ("exit 3\n", "does not decode without an error: ended with status 3 and no message"),
                              ("echo '%s'; echo 'concealing errors' >&2\n" % line,
                               "does not decode without an error: concealing errors"),
                              ("echo '%s'\n" % line, "ffmpeg decodes 1 frames of stream 0 and ffprobe 48"),
                              ("echo '%s'; echo '0, 1, 1, 1, 6144, %s'\n" % (line, SHA[2]),
                               "frames of more than one size or format in stream 0")):
            with self.subTest(script):
                stand_in = program(self.top, "stand-in", script)
                with self.assertRaisesRegex(product_video.MediaError, words):
                    product_video.fingerprint(self.film, tools={**self.tools, "ffmpeg": stand_in})

    def test_each_program_is_given_the_one_file_and_told_to_open_nothing_else(self):
        with mock.patch.object(product_video, "WRITES", 1 << 20):
            found, (ffmpeg, ffprobe) = self.recording("given")
            self.assertEqual(product_video.fingerprint(self.film, tools=found), self.reference)
        named = "file:" + os.path.abspath(self.film)
        arguments = ffmpeg.read_text().split("\n")
        self.assertEqual(arguments[arguments.index("-i") + 1], named)
        for option, value in (("-format_whitelist", ",".join(product_video.FILMS)), ("-protocol_whitelist", "file"),
                              ("-threads", "8")):
            self.assertEqual(arguments[arguments.index(option) + 1], value)
            self.assertLess(arguments.index(option), arguments.index("-i"))
        for option in ("-nostdin", "-noautorotate", *self.tools["passthrough"]):
            self.assertIn(option, arguments)
        self.assertLess(arguments.index("-noautorotate"), arguments.index("-i"))
        # ffprobe is started twice: for the header, and for every frame of the whole file.
        runs = [run.split("\n") for run in ffprobe.read_text().split(named + "\n") if run.strip()]
        self.assertEqual(len(runs), 2)
        for run in runs:
            self.assertEqual([run[run.index("-format_whitelist") + 1], run[run.index("-protocol_whitelist") + 1]],
                             [",".join(product_video.FILMS), "file"])
        self.assertEqual([runs[0][runs[0].index("-threads") + 1], runs[1][runs[1].index("-threads") + 1]], ["1", "8"])

    def test_no_program_reads_what_stands_at_the_callers_input(self):
        # Each stand-in fails if it can read a line; the caller's own input holds lines for the length of the test.
        found = dict(self.tools)
        for kind in ("ffmpeg", "ffprobe"):
            found[kind] = program(self.top, "listening-" + kind,
                                  "if read line; then echo \"input: $line\" >&2; exit 1; fi\nexec %s \"$@\"\n"
                                  % shlex.quote(self.tools[kind]))
        kept, (reading, writing) = os.dup(0), os.pipe()
        try:
            os.write(writing, b"a line that is not theirs\n" * 8)
            os.close(writing)
            os.dup2(reading, 0)
            self.assertEqual(product_video.fingerprint(self.film, tools=found), self.reference)
        finally:
            os.dup2(kept, 0)
            os.close(kept)
            os.close(reading)


def box(data, kind, after=0):
    """Where the content of the first box of that type begins in an MP4 file's bytes, from ``after`` on."""
    return data.index(kind, after) + 4


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class HeldTests(unittest.TestCase):
    """What a player shows or plays beyond the frames is a fact of the fingerprint, or the file is refused."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        product_sample.project(cls.top / "original", commit=False)
        cls.film = product_sample.render(cls.top / "original")
        cls.reference = product_video.fingerprint(cls.film)

    def ffmpeg(self, *arguments):
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", *map(str, arguments)],
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)

    def compare(self, first, second):
        return product_video.compare(product_video.fingerprint(first), product_video.fingerprint(second))

    def slides(self, name, moved):
        """Thirty pictures, one a second, in a file whose time base is a thousandth: frame N at N seconds, the
        frames 22 to 28 moved by ``moved`` thousandths, to and fro."""
        times = "settb=1/1000,setpts=N*1000+gte(N\\,22)*lt(N\\,29)*(1-2*mod(N\\,2))*%d" % moved
        self.ffmpeg("-f", "lavfi", "-i", "testsrc=size=64x32:rate=1:duration=30", "-vf", times,
                    *self.tools["passthrough"], "-enc_time_base", "1:1000", "-c:v", "ffv1", self.top / name)
        return self.top / name

    def test_a_frame_shown_at_another_time_is_a_timing_finding_however_small_the_move(self):
        steady = product_video.fingerprint(self.slides("steady.mkv", 0))
        self.assertEqual([stream["time_base"] for stream in steady["streams"]], ["1/1000"])
        self.assertEqual([unit[0] for unit in steady["units"]["0"]], [number * 1000 for number in range(30)])
        # Nearly half a second, which a rate of one frame a second would round away, and one thousandth.
        for moved, times in ((450, [22450, 22550, 24450, 24550, 26450, 26550, 28450]),
                             (1, [22001, 22999, 24001, 24999, 26001, 26999, 28001])):
            with self.subTest(moved):
                other = product_video.fingerprint(self.slides("moved-%d.mkv" % moved, moved))
                self.assertEqual([unit[0] for unit in other["units"]["0"]][22:29], times)
                report = product_video.compare(steady, other)
                self.assertFalse(report["equal"])
                # (The rates ffprobe guesses from the times may be others too: no other fact is.)
                self.assertTrue(all(set(finding.get("fields", {"other": 0})) <= {"avg_frame_rate", "r_frame_rate"}
                                    for finding in report["structure"]), report["structure"])
                self.assertEqual(report["streams"], [{"stream": 0, "type": "video", "units": [30, 30], "equal": 30,
                                                      "differs": [], "first": None, "timing": [[22, 28]]}])

    def test_every_frame_of_a_burst_is_a_unit_at_its_own_time(self):
        # Four frames within one second of a film that says it has one frame a second: none is dropped to hold
        # that rate. (The times are set on the encoded packets where this ffmpeg can, on the frames where not: either
        # way the file's own rate stays one a second.)
        burst = self.top / "burst.mkv"
        times = "if(lt(N\\,25)\\,N*1000\\,if(lt(N\\,28)\\,24000+(N-24)*100\\,N*1000))"
        source = ("-f", "lavfi", "-i", "testsrc=size=64x32:rate=1:duration=30")
        packets = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", *source, "-enc_time_base",
                                  "1:1000", "-c:v", "ffv1", "-bsf:v", "setts=ts='%s'" % times, str(burst)],
                                 capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
        if packets.returncode:  # an ffmpeg that has no such filter for packets, or does not read this expression
            self.ffmpeg(*source, "-vf", "settb=1/1000,setpts=" + times, *self.tools["passthrough"], "-enc_time_base",
                        "1:1000", "-c:v", "ffv1", burst)
        value = product_video.fingerprint(burst)
        self.assertEqual([unit[0] for unit in value["units"]["0"]],
                         [number * 1000 for number in range(25)] + [24100, 24200, 24300, 28000, 29000])
        self.assertEqual([value["streams"][0]["units"], value["streams"][0]["r_frame_rate"]], [30, "1/1"])

    def test_what_a_subtitle_says_and_what_an_attachment_holds_are_compared(self):
        films = []
        for words in ("The hero lives", "The hero falls"):
            (self.top / "words.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\n%s\n" % words)
            for kind, codec in (("mp4", "mov_text"), ("mkv", "srt")):
                films.append(self.top / ("%s.%s" % (words[-5:], kind)))
                self.ffmpeg("-i", self.film, "-i", self.top / "words.srt", "-map", "0", "-map", "1", "-c", "copy",
                            "-c:s", codec, films[-1])
        for first, second in ((films[0], films[2]), (films[1], films[3])):
            with self.subTest(first.suffix):
                report = self.compare(first, second)
                self.assertEqual([report["equal"], report["structure"]], [False, []])
                self.assertEqual([entry["type"] for entry in report["streams"]], ["video", "audio", "subtitle"])
                self.assertEqual(report["streams"][2], {"stream": 2, "type": "subtitle", "units": [1, 1], "equal": 0,
                                                        "differs": [[0, 0]], "first": 0, "timing": []})
                self.assertTrue(self.compare(first, first)["equal"])
        # A subtitle shown at another time.
        (self.top / "words.srt").write_text("1\n00:00:00,500 --> 00:00:01,500\nThe hero lives\n")
        self.ffmpeg("-i", self.film, "-i", self.top / "words.srt", "-map", "0", "-map", "1", "-c", "copy", "-c:s",
                    "srt", self.top / "later.mkv")
        [early], [late] = (product_video.fingerprint(path)["units"]["2"] for path in (films[1], self.top / "later.mkv"))
        self.assertEqual(late, [early[0] + 500, early[1], early[2]])  # the same words for as long, half a second later
        report = self.compare(films[1], self.top / "later.mkv")
        self.assertEqual([report["equal"], report["streams"][2]["differs"], report["streams"][2]["timing"]],
                         [False, [], [[0, 0]]])
        # Two fonts of other bytes under one name.
        for number in (1, 2):
            (self.top / "font.ttf").write_bytes(bytes([number]) * 2000)
            self.ffmpeg("-i", self.film, "-attach", self.top / "font.ttf", "-metadata:s:t",
                        "mimetype=application/x-truetype-font", "-c", "copy", self.top / ("font-%d.mkv" % number))
        value = product_video.fingerprint(self.top / "font-1.mkv")
        self.assertEqual([value["streams"][2][key] for key in ("type", "units", "attachment")],
                         ["attachment", 0, ["font.ttf", "application/x-truetype-font"]])
        self.assertEqual(value["streams"][2]["extradata"], hashlib.sha256(b"\1" * 2000).hexdigest())
        report = self.compare(self.top / "font-1.mkv", self.top / "font-2.mkv")
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [{"stream": 2, "fields": {"extradata": [
            hashlib.sha256(b"\1" * 2000).hexdigest(), hashlib.sha256(b"\2" * 2000).hexdigest()]}}])

    def test_a_stream_that_is_not_decoded_has_its_packets_as_units_and_the_others_keep_their_numbers(self):
        # Subtitles first, then the picture, then the sound: the units are numbered as the file's streams are.
        (self.top / "words.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nA film\n")
        titled = self.top / "titled.mp4"
        self.ffmpeg("-i", self.film, "-i", self.top / "words.srt", "-map", "1:0", "-map", "0:v", "-map", "0:a",
                    "-c:v", "copy", "-c:a", "copy", "-c:s", "mov_text", titled)
        value = product_video.fingerprint(titled)
        self.assertEqual([(stream["index"], stream["type"], stream["units"]) for stream in value["streams"]],
                         [(0, "subtitle", 1), (1, "video", 48), (2, "audio", self.reference["streams"][1]["units"])])
        self.assertEqual(sorted(value["units"]), ["0", "1", "2"])
        self.assertEqual(value["units"]["1"], self.reference["units"]["0"])
        self.assertEqual(value["units"]["2"], self.reference["units"]["1"])
        self.assertEqual([value["streams"][0]["time_base"], value["units"]["0"][0][:2]], ["1/1000000", [0, 1000000]])
        subtitle = value["streams"][0]
        self.assertTrue(product_video._SHA256.match(subtitle["extradata"]) and "frame_facts" not in subtitle)
        report = product_video.compare(self.reference, value)
        self.assertFalse(report["equal"])
        self.assertIn({"stream": 2, "missing": "reference"}, report["structure"])
        self.assertEqual([entry["stream"] for entry in report["streams"]], [0, 1])

    def test_a_stream_that_begins_after_the_files_start_is_refused(self):
        # A transport stream whose table of streams names a sound only from its seventh megabyte on: ffprobe's
        # look at the header finds one stream, and the file holds two.
        picture = ("-f", "lavfi", "-i", "testsrc2=size=64x32:rate=25", "-c:v", "mpeg2video", "-f", "mpegts")
        self.ffmpeg(*picture[:4], "-t", 8, *picture[4:], "-muxrate", "7M", self.top / "first.ts")
        self.ffmpeg(*picture[:4], "-f", "lavfi", "-i", "sine=frequency=440", "-t", 1, *picture[4:6], "-c:a", "mp2",
                    *picture[6:], self.top / "second.ts")
        self.ffmpeg(*picture[:4], "-t", 4, *picture[4:], "-muxrate", "7M", self.top / "third.ts")
        late = self.top / "late.ts"  # the sound in the middle: neither the file's start nor its end names it
        late.write_bytes(b"".join((self.top / name).read_bytes() for name in ("first.ts", "second.ts", "third.ts")))
        self.assertEqual(len(product_video._probe(late, self.tools, 60)[1]), 1)
        with self.assertRaisesRegex(product_video.MediaError, r"late\.ts (holds a stream that begins after its start, "
                                                              r"which a fingerprint does not hold|does not decode)"):
            product_video.fingerprint(late)
        self.assertEqual(product_video.fingerprint(self.top / "first.ts")["container"]["streams"], 1)
        # The rule itself, with an ffprobe that counts one stream more at the file's end than its header listed.
        counting = program(self.top, "counting-ffprobe", "%s \"$@\" | sed 's/^nb_streams=2$/nb_streams=3/'\n"
                           % shlex.quote(self.tools["ffprobe"]))
        with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 holds a stream that begins after its "
                                                              "start, which a fingerprint does not hold"):
            product_video.fingerprint(self.film, tools={**self.tools, "ffprobe": counting})
        # And an ffprobe that does not say how many streams there were at the end has not read the file to its end.
        silent = program(self.top, "silent-ffprobe", "%s \"$@\" | sed '/^nb_streams=/d'\n"
                         % shlex.quote(self.tools["ffprobe"]))
        with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4: ffprobe did not come to the file's end"):
            product_video.fingerprint(self.film, tools={**self.tools, "ffprobe": silent})

    def test_a_cover_picture_is_one_unit_at_no_time_and_a_frame_without_a_time_is_refused(self):
        covers = []
        for number, colour in enumerate(("red", "blue")):
            self.ffmpeg("-f", "lavfi", "-i", "color=%s:size=32x32:duration=1:rate=1" % colour, "-frames:v", 1,
                        self.top / ("cover-%d.png" % number))
            covers.append(self.top / ("cover-%d.mp4" % number))
            self.ffmpeg("-i", self.film, "-i", self.top / ("cover-%d.png" % number), "-map", "0", "-map", "1", "-c",
                        "copy", "-c:v:1", "png", "-disposition:v:1", "attached_pic", covers[-1])
        value = product_video.fingerprint(covers[0])
        self.assertEqual([value["streams"][2]["disposition"], value["streams"][2]["units"], value["units"]["2"][0][0]],
                         [["attached_pic"], 1, 0])
        report = self.compare(*covers)
        self.assertFalse(report["equal"])
        self.assertEqual([entry["differs"] for entry in report["streams"]], [[], [], [[0, 0]]])
        # Any other frame that ffprobe has no time for: the file is refused, no time is made up for it.
        blank = program(self.top, "blank-ffprobe", "%s \"$@\" | sed 's/^best_effort_timestamp=1024$/best_effort_timestamp=N\\/A/'\n"
                        % shlex.quote(self.tools["ffprobe"]))
        with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 holds a frame without a time in stream "
                                                              r"[01], which a fingerprint does not hold"):
            product_video.fingerprint(self.film, tools={**self.tools, "ffprobe": blank})

    def test_a_link_is_not_read_for_the_file_it_leads_to(self):
        link = self.top / "link.mp4"
        link.symlink_to(self.film)
        for measure in (product_video.fingerprint, lambda path: product_video.magnitude(self.film, path),
                        lambda path: product_video.sound(path, self.film), product_video.of):
            with self.assertRaisesRegex(product_video.MediaError, r"link\.mp4 is a link, not a file"):
                measure(link)
        self.assertIsNone(product_video.is_media(link))
        # Below the tree a render left, no directory on the way may be a link either.
        tree = self.top / "original"
        self.assertEqual(product_video.fingerprint(self.film, root=tree), self.reference)
        (tree / "linked").symlink_to(tree / "out")
        with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 is reached through a link below the tree"):
            product_video.fingerprint(tree / "linked" / "film-64.mp4", root=tree)
        self.assertEqual(product_video.fingerprint(tree / "linked" / "film-64.mp4"), self.reference)
        with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 does not lie below the tree"):
            product_video.fingerprint(self.film, root=tree / "src")
        with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 does not lie below the tree"):
            product_video.fingerprint(tree / "out" / ".." / "out" / "film-64.mp4", root=tree / "ou")

    def test_transparency_the_decoder_drops_is_refused(self):
        encoders = subprocess.run([self.tools["ffmpeg"], "-hide_banner", "-encoders"], capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL).stdout
        if " libvpx-vp9 " in encoders:
            clear = self.top / "clear.webm"
            self.ffmpeg("-i", self.film, "-an", "-vf", "format=yuva420p,geq=lum='lum(X,Y)':a='if(lt(X,32),0,255)'",
                        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", clear)
            with self.assertRaisesRegex(product_video.MediaError, r"clear\.webm holds transparency in stream 0 that "
                                                                  "the decoder does not give"):
                product_video.fingerprint(clear)
        # The rule itself: a stream that says it has transparency and is decoded to a format without it.
        described = product_video._probe(self.film, self.tools, 60)
        for mode, format_, refused in (("1", "yuv420p", True), ("1", "yuva420p", False), ("0", "yuv420p", False)):
            streams = copy.deepcopy(described[1])
            streams[0].setdefault("tags", {})["ALPHA_MODE"] = mode
            streams[0]["pix_fmt"] = format_
            with mock.patch.object(product_video, "_probe", return_value=(described[0], streams, [])):
                if refused:
                    with self.assertRaisesRegex(product_video.MediaError, "holds transparency in stream 0"):
                        product_video.fingerprint(self.film)
                else:
                    self.assertEqual(product_video.fingerprint(self.film)["units"], self.reference["units"])

    def test_a_flip_a_flag_a_language_and_a_chapter_are_facts(self):
        data = self.film.read_bytes()
        # The picture's track is told to be shown upside down: the frames are hashed as they are decoded.
        matrix = box(data, b"tkhd") + 40
        self.assertEqual(data[matrix:matrix + 36], struct.pack(">9i", 65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30))
        flipped = self.top / "flipped.mp4"
        flipped.write_bytes(data[:matrix] + struct.pack(">9i", 65536, 0, 0, 0, -65536, 0, 0, 32 << 16, 1 << 30)
                            + data[matrix + 36:])
        value = product_video.fingerprint(flipped)
        self.assertEqual(value["units"], self.reference["units"])
        self.assertEqual([entry["side_data_type"] for entry in value["streams"][0]["side_data"]], ["Display Matrix"])
        report = product_video.compare(self.reference, value)
        self.assertFalse(report["equal"])
        [fields] = [entry["fields"] for entry in report["structure"] if entry.get("stream") == 0]
        self.assertIn("side_data", fields)
        self.assertEqual([entry["differs"] for entry in report["streams"]], [[], []])
        # Two sound tracks, and which of them a player takes.
        for name, flags in (("first.mp4", ("default", "0")), ("second.mp4", ("0", "default"))):
            self.ffmpeg("-i", self.film, "-map", "0:v", "-map", "0:a", "-map", "0:a", "-c", "copy", "-disposition:a:0",
                        flags[0], "-disposition:a:1", flags[1], self.top / name)
        report = self.compare(self.top / "first.mp4", self.top / "second.mp4")
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [{"stream": 1, "fields": {"disposition": [["default"], []]}},
                                               {"stream": 2, "fields": {"disposition": [[], ["default"]]}}])
        # The sound's language.
        self.ffmpeg("-i", self.film, "-c", "copy", "-metadata:s:a:0", "language=fra", self.top / "french.mp4")
        report = self.compare(self.film, self.top / "french.mp4")
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [{"stream": 1, "fields": {"language": ["und", "fra"]}}])
        # A chapter, and where it begins.
        for name, start in (("one.mkv", 0), ("other.mkv", 500)):
            (self.top / "chapters.txt").write_text(";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=%d\nEND=2000\n"
                                                   "title=The whole\n" % start)
            self.ffmpeg("-i", self.film, "-i", self.top / "chapters.txt", "-map", "0", "-map_metadata", "1", "-c",
                        "copy", self.top / name)
        whole, later = ["1/1000000000", 0, 2000000000, "The whole"], ["1/1000000000", 500000000, 2000000000, "The whole"]
        self.assertEqual(product_video.fingerprint(self.top / "one.mkv")["container"]["chapters"], [whole])
        report = self.compare(self.top / "one.mkv", self.top / "other.mkv")
        self.assertFalse(report["equal"])
        self.assertEqual(report["structure"], [{"container": {"chapters": [[whole], [later]]}}])

    def test_a_movie_or_an_edit_that_plays_at_another_speed_is_refused(self):
        data = self.film.read_bytes()
        edit = box(data, b"elst")
        self.assertEqual(data[edit:edit + 8], struct.pack(">II", 0, 1))  # one edit, in the short form
        self.assertEqual(data[edit + 16:edit + 20], b"\0\1\0\0")
        fast = self.top / "fast.mp4"
        fast.write_bytes(data[:edit + 16] + b"\0\2\0\0" + data[edit + 20:])
        with self.assertRaisesRegex(product_video.MediaError, r"fast\.mp4 holds an edit that plays at another speed "
                                                              "than 1, which a fingerprint does not hold"):
            product_video.fingerprint(fast)
        # The second track's edit, the same way.
        edit = box(data, b"elst", edit)
        fast.write_bytes(data[:edit + 16] + b"\0\0\x80\0" + data[edit + 20:])
        with self.assertRaisesRegex(product_video.MediaError, "holds an edit that plays at another speed"):
            product_video.fingerprint(fast)
        movie = box(data, b"mvhd") + 20
        self.assertEqual(data[movie:movie + 4], b"\0\1\0\0")
        fast.write_bytes(data[:movie] + b"\0\2\0\0" + data[movie + 4:])
        with self.assertRaisesRegex(product_video.MediaError, r"fast\.mp4 holds a movie that plays at another speed"):
            product_video.fingerprint(fast)
        fast.write_bytes(data)
        self.assertEqual(product_video.fingerprint(fast), self.reference)

    def test_frames_that_change_their_size_within_a_stream_are_refused(self):
        parts = []
        for size in ("64x32", "128x64"):
            parts.append(self.top / ("part-%s.ts" % size))
            self.ffmpeg("-f", "lavfi", "-i", "testsrc2=size=%s:rate=24:duration=1" % size, "-c:v", "mpeg2video",
                        "-f", "mpegts", parts[-1])
        switching = self.top / "switching.ts"
        switching.write_bytes(parts[0].read_bytes() + parts[1].read_bytes())
        with self.assertRaisesRegex(product_video.MediaError, r"switching\.ts holds frames of more than one size or "
                                                              "format in stream 0, which a fingerprint does not hold"):
            product_video.fingerprint(switching)
        self.assertEqual(product_video.fingerprint(parts[1])["streams"][0]["units"], 24)

    def test_wide_samples_are_hashed_as_they_are(self):
        # Samples of 64 and of 32 bits that differ in their lowest bit, and doubles that differ in their last place.
        count = 4096
        for name, option, pack, low, tag in (("s64", "pcm_s64le", "<q", 1 << 40, 1), ("s32", "pcm_s32le", "<i", 1 << 20, 1),
                                             ("f64", "pcm_f64le", "<d", 0.25, 3)):
            with self.subTest(name):
                films = []
                for step in (0, 1):
                    raw = self.top / ("%s-%d.raw" % (name, step))
                    values = [low * (number % 100) + (step if name != "f64" else step * 2.0 ** -40)
                              for number in range(count)]
                    raw.write_bytes(b"".join(struct.pack(pack, value) for value in values))
                    width = struct.calcsize(pack)  # a WAV file by hand: one channel of that many bytes a sample
                    films.append(self.top / ("%s-%d.wav" % (name, step)))
                    films[-1].write_bytes(
                        b"RIFF" + struct.pack("<I", 36 + count * width) + b"WAVEfmt "
                        + struct.pack("<IHHIIHH", 16, tag, 1, 48000, 48000 * width, width, 8 * width)
                        + b"data" + struct.pack("<I", count * width) + raw.read_bytes())
                self.assertEqual(product_video.fingerprint(films[0])["streams"][0]["codec"], option)
                report = self.compare(films[0], films[1])
                self.assertEqual([report["equal"], report["structure"]], [False, []])
                self.assertEqual(report["streams"][0]["equal"], 0)
                self.assertTrue(self.compare(films[0], films[0])["equal"])
                # The hash is that of the samples as the file has them.
                units = product_video.fingerprint(films[0])["units"]["0"]
                samples, width = (self.top / ("%s-0.raw" % name)).read_bytes(), struct.calcsize(pack)
                sizes = [unit[1] * width for unit in units]
                starts = [sum(sizes[:number]) for number in range(len(sizes))]
                self.assertEqual([unit[2] for unit in units],
                                 [hashlib.sha256(samples[start:start + size]).hexdigest()
                                  for start, size in zip(starts, sizes)])


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class BoundsTests(unittest.TestCase):
    """What a file a candidate wrote can make the verifier's programs do, and what a refusal says."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        product_sample.project(cls.top / "original", commit=False)
        cls.film = product_sample.render(cls.top / "original")
        cls.reference = product_video.fingerprint(cls.film)

    def lines(self, script):
        """What a program started as the two are prints."""
        return [line.rstrip("\n") for line in product_video._lines([program(self.top, "asked", script)], 30,
                                                                   [self.film])]

    def test_the_error_of_a_program_s_end_says_whether_the_program_wrote_a_message_at_all(self):
        for script, said in (("exit 3\n", False), ("kill -9 $$\n", False), ("echo 'a word' >&2; exit 3\n", True),
                             ("echo 'a word' >&2\n", True)):
            with self.subTest(script=script):
                with self.assertRaises(product_video.MediaError) as caught:
                    self.lines(script)
                self.assertIs(caught.exception.said, said)
        # A run that took longer than its time is no such end: nothing is said of what the program wrote.
        with self.assertRaisesRegex(product_video.MediaError, "was not decoded within 0.3 seconds") as caught:
            list(product_video._lines([program(self.top, "slow", "exec sleep 30\n")], 0.3, [self.film]))
        self.assertFalse(hasattr(caught.exception, "said"))

    def test_a_program_is_held_in_what_it_may_use_and_is_given_nothing_of_the_caller(self):
        with mock.patch.dict(os.environ, {"FFREPORT": "file=report.log", "NANOLIZE_SECRET": "of the caller"}):
            answers = self.lines("pwd\nenv | sort\necho limits\nulimit -v\nulimit -f\nulimit -c\nulimit -t\n")
        split = answers.index("limits")
        self.assertEqual(answers[0], "/")
        told = dict(line.split("=", 1) for line in answers[1:split])
        self.assertEqual({key: told[key] for key in told if key not in ("PWD", "OLDPWD", "SHLVL", "_")},
                         {"LC_ALL": "C", "PATH": os.defpath})
        self.assertEqual(answers[split + 1:], [str(product_video.MEMORY // 1024), "0", "0",
                                               str(30 * product_video.THREADS + 60)])
        self.assertEqual([product_video.MEMORY, product_video.THREADS, product_video.WRITES], [8 << 30, 8, 0])
        # It cannot write a file, and it cannot have more memory than that.
        note = self.top / "written.txt"
        with self.assertRaisesRegex(product_video.MediaError, "does not decode without an error"):
            self.lines("echo words > %s\n" % shlex.quote(str(note)))
        self.assertFalse(note.exists() and note.stat().st_size)
        with mock.patch.object(product_video, "MEMORY", 64 << 20):
            self.assertEqual(self.lines("ulimit -v\n"), [str(64 * 1024)])
            with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 "):  # neither program runs in so little
                product_video.fingerprint(self.film)
        self.assertEqual(product_video.fingerprint(self.film), self.reference)

    def test_a_file_beyond_the_stated_size_is_refused_from_its_header_before_anything_is_decoded(self):
        started = self.top / "started.txt"
        marking = program(self.top, "marking-ffmpeg", "echo started >> %s\nexec %s \"$@\"\n"
                          % (shlex.quote(str(started)), shlex.quote(self.tools["ffmpeg"])))
        found = {**self.tools, "ffmpeg": marking}
        with mock.patch.object(product_video, "WRITES", 1 << 20):
            with mock.patch.object(product_video, "MAX_PIXELS", 64 * 32 - 1):
                with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 has a picture of 64 by 32: more "
                                                                      "than the 2047 pixels"):
                    product_video.fingerprint(self.film, tools=found)
                with self.assertRaisesRegex(product_video.MediaError, "has a picture of 64 by 32"):
                    product_video.magnitude(self.film, self.film, tools=found)
                # What kind of file it is can still be said: nothing of it is decoded for that.
                self.assertEqual(product_video.is_media(self.film, tools=found), "video")
            with mock.patch.object(product_video, "MAX_STREAMS", 1):
                with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 has 2 streams: more than the 1 "):
                    product_video.fingerprint(self.film, tools=found)
            self.assertFalse(started.exists())
            with mock.patch.object(product_video, "MAX_PIXELS", 64 * 32), mock.patch.object(product_video,
                                                                                            "MAX_STREAMS", 2):
                self.assertEqual(product_video.fingerprint(self.film, tools=found), self.reference)
            self.assertTrue(started.exists())
        self.assertEqual([product_video.MAX_STREAMS, product_video.MAX_PIXELS], [16, 8192 * 4320])
        # A header that describes itself at more length than is read.
        with mock.patch.object(product_video, "ANSWER", 1000):
            with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 describes itself in more than 1000 "):
                product_video.fingerprint(self.film)

    def test_the_first_message_ends_a_program_and_no_more_than_a_stated_amount_of_them_is_kept(self):
        # A program that writes one message and then would go on for five minutes, and one that never stops writing.
        for name, script in (("waiting", "echo 'first trouble' >&2\nexec sleep 300\n"),
                             ("flooding", "while :; do echo 'trouble, and more of it, without an end' >&2; done\n")):
            with self.subTest(name), mock.patch.object(product_video, "WRITES", 1 << 20):
                note = self.top / (name + ".pid")
                stand_in = program(self.top, name, "echo $$ > %s\n%s" % (shlex.quote(str(note)), script))
                started = time.monotonic()
                with self.assertRaisesRegex(product_video.MediaError, r"film-64\.mp4 does not decode without an "
                                                                      "error: (first )?trouble"):
                    product_video.fingerprint(self.film, tools={**self.tools, "ffmpeg": stand_in})
                self.assertLess(time.monotonic() - started, 60)
                with self.assertRaises(ProcessLookupError):
                    os.kill(int(note.read_text()), 0)
        # What is kept of the messages: a first line far longer than the bound comes back cut.
        long = program(self.top, "long", "head -c 300000 /dev/zero | tr '\\0' 'x' >&2\n")
        with mock.patch.object(product_video, "_said", wraps=product_video._said) as said:
            with self.assertRaises(product_video.MediaError):
                product_video.fingerprint(self.film, tools={**self.tools, "ffmpeg": long})
        self.assertEqual(len(said.call_args[0][0]), product_video.MESSAGES)

    def test_a_file_that_changes_while_it_is_read_is_refused(self):
        film = self.top / "growing.mp4"
        shutil.copyfile(self.film, film)
        growing = program(self.top, "growing-ffmpeg", "printf x >> %s\nexec %s \"$@\"\n"
                          % (shlex.quote(str(film)), shlex.quote(self.tools["ffmpeg"])))
        with mock.patch.object(product_video, "WRITES", 1 << 20):
            with self.assertRaisesRegex(product_video.MediaError, r"growing\.mp4 changed while it was read"):
                product_video.fingerprint(film, tools={**self.tools, "ffmpeg": growing})

    def test_a_refusal_names_the_file_and_never_its_directory(self):
        secret = self.top / "job 7 of a secret owner" / "out"
        secret.mkdir(parents=True)
        shutil.copyfile(self.film, secret / "film.mp4")
        (secret / "empty.bin").write_bytes(b"")
        (secret / "noise.bin").write_bytes(os.urandom(5000))
        (secret / "notes.txt").write_text("words\n")
        data = self.film.read_bytes()
        (secret / "cut.mp4").write_bytes(data[:len(data) // 2])
        (secret / "link.mp4").symlink_to(secret / "film.mp4")
        (secret / "still.png").write_bytes(b"\x89PNG\r\n\x1a\n" + os.urandom(64))
        (secret / "list.m3u8").write_bytes(b"#EXTM3U\n# \xff\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nfilm.mp4\n")
        sentences = []
        for name in ("absent.mp4", "empty.bin", "noise.bin", "notes.txt", "cut.mp4", "link.mp4", "still.png",
                     "list.m3u8", "."):
            for measure in (product_video.fingerprint, lambda path: product_video.magnitude(secret / "film.mp4", path),
                            lambda path: product_video.sound(path, secret / "film.mp4")):
                with self.assertRaises(product_video.MediaError) as refused:
                    measure(secret / name)
                sentences.append(str(refused.exception))
        with mock.patch.object(product_video, "MAX_UNITS", 10):
            for measure in (product_video.fingerprint, lambda path: product_video.magnitude(path, path)):
                with self.assertRaises(product_video.MediaError) as refused:
                    measure(secret / "film.mp4")
                sentences.append(str(refused.exception))
        with self.assertRaises(ValueError) as refused:
            product_video.load(secret / "notes.txt")
        sentences.append(str(refused.exception))
        for sentence in sentences:
            self.assertNotRegex(sentence, "secret|job 7|" + re.escape(str(self.top)))
        self.assertEqual(len(sentences), 30)
        # A name is one word of the sentence, whatever characters it has.
        odd = secret / "bad\nname \x1b[31m.mp4"
        odd.write_bytes(b"")
        with self.assertRaises(product_video.MediaError) as refused:
            product_video.fingerprint(odd)
        self.assertEqual(str(refused.exception).splitlines(), [str(refused.exception)])
        self.assertIn("bad\\nname \\x1b[31m.mp4 is not a media file", str(refused.exception))
        # What a program wrote is told whole, with the file's name where its path stood: a stroke in a
        # message is no directory.
        self.assertEqual(product_video._said("[mov @ 0x55d0] file:%s/film.mp4: 1/2 of it is missing\nmore\n" % secret,
                                             1, [secret / "film.mp4"]), "[mov] film.mp4: 1/2 of it is missing")

    def test_the_verifier_holds_a_small_amount_for_each_unit(self):
        # Sound in packets of 32 samples: twenty thousand units from a file of a megabyte.
        many = self.top / "many.mkv"
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i",
                               "sine=frequency=440:sample_rate=32000:duration=20", "-af", "asetnsamples=n=32",
                               "-c:a", "pcm_u8", str(many)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 0, done.stderr)
        tracemalloc.start()
        try:
            value = product_video.fingerprint(many)
            report = product_video.compare(value, value)
            held = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        units = value["streams"][0]["units"]
        self.assertEqual([units, report["equal"]], [20000, True])
        self.assertLess(held / units, 400)  # bytes a unit at the most: 600,000 units are under 240 MB


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class MediaKindTests(unittest.TestCase):
    """is_media: which files of a tree are a picture or a sound."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        product_sample.project(cls.top / "film", commit=False)
        cls.film = product_sample.render(cls.top / "film")
        cls.out = cls.film.parent

    def ffmpeg(self, *arguments):
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", *map(str, arguments)],
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_film_a_scene_a_score_and_a_still_are_told_apart(self):
        self.ffmpeg("-i", self.film, "-frames:v", 1, self.top / "still.png")
        self.ffmpeg("-i", self.film, "-frames:v", 1, self.top / "still.jpg")
        self.ffmpeg("-i", self.film, "-an", self.top / "moving.gif")
        self.ffmpeg("-i", self.film, "-c", "copy", self.top / "film.mkv")
        self.ffmpeg("-i", self.film, "-vn", "-c:a", "copy", self.top / "sound.m4a")
        (self.top / "frame.ppm").write_bytes(b"P6\n2 2\n255\n" + bytes(range(12)))
        for path, kind in ((self.film, "video"), (self.out / "a.mp4", "video"), (self.top / "film.mkv", "video"),
                           (self.top / "moving.gif", "video"), (self.out / "score.wav", "audio"),
                           (self.top / "sound.m4a", "audio"), (self.top / "still.png", "image"),
                           (self.top / "still.jpg", "image"), (self.top / "frame.ppm", "image")):
            with self.subTest(path.name):
                self.assertEqual(product_video.is_media(path), kind)
                self.assertEqual(product_video.is_media(str(path), tools=self.tools), kind)

    def test_a_cover_picture_does_not_make_a_sound_file_a_video(self):
        self.ffmpeg("-i", self.film, "-frames:v", 1, self.top / "cover.png")
        self.ffmpeg("-i", self.film, "-i", self.top / "cover.png", "-map", "0:a", "-map", "1:v", "-c:a", "copy",
                    "-c:v", "png", "-disposition:v:0", "attached_pic", self.top / "album.m4a")
        self.assertEqual(product_video.is_media(self.top / "album.m4a"), "audio")

    def test_nothing_of_the_project_but_what_the_render_made_is_media(self):
        tree = self.top / "film"
        kinds = {path.relative_to(tree).as_posix(): product_video.is_media(path)
                 for path in tree.rglob("*") if path.is_file()}
        self.assertEqual({name: kind for name, kind in kinds.items() if kind},
                         {"out/a.mp4": "video", "out/b.mp4": "video", "out/film-64.mp4": "video",
                          "out/score.wav": "audio"})
        self.assertEqual(sorted(name for name, kind in kinds.items() if not kind),
                         sorted(product_sample.USED + product_sample.UNUSED
                                + ("build/scene_a", "build/scene_b", "out/list.txt")))

    def test_what_is_no_media_file_has_no_kind(self):
        os.makedirs(self.top / "other", exist_ok=True)
        cases = {"empty.mp4": b"", "noise.bin": os.urandom(20000), "noise.mp3": os.urandom(20000),
                 "noise.mp4": os.urandom(20000), "words.txt": ("caf\u00e9 \u6f22\u5b57 " * 2000).encode(),
                 "table.json": b'{"frames": 48}', "picture.svg": b'<svg xmlns="http://www.w3.org/2000/svg"/>',
                 "list.ffconcat": ("ffconcat version 1.0\nfile '%s'\n" % self.film).encode(),
                 "list.m3u8": ("#EXTM3U\n#EXTINF:2.0,\n%s\n#EXT-X-ENDLIST\n" % self.film).encode(),
                 "cut.mp4": self.film.read_bytes()[:2000]}
        for name, data in cases.items():
            with self.subTest(name):
                (self.top / "other" / name).write_bytes(data)
                self.assertIsNone(product_video.is_media(self.top / "other" / name))
        self.assertIsNone(product_video.is_media(self.top / "other"))
        self.assertIsNone(product_video.is_media(self.top / "other" / "absent.mp4"))

    def test_text_is_not_shown_to_ffprobe_and_everything_else_is(self):
        mark = self.top / "probed.txt"
        counting = program(self.top, "counting-ffprobe", "echo probed >> %s\nexec %s \"$@\"\n"
                           % (mark, self.tools["ffprobe"]))
        found = {**self.tools, "ffprobe": counting}
        text = self.top / "long.c"
        text.write_text("int frame(void) { return 48; } /* \u00e9 */\n" * 400)  # longer than what is looked at
        cut = []  # texts whose 8192nd byte stands inside a character of two and of four bytes
        for name, text_bytes in (("two.txt", b"a" * 8191 + "\u00e9 and more\n".encode()),
                                 ("four.txt", b"a" * 8189 + "\U0001f3ac and more\n".encode())):
            (self.top / name).write_bytes(text_bytes)
            cut.append(self.top / name)
        with mock.patch.object(product_video, "WRITES", 1 << 20):  # the stand-in writes its mark
            for path in (text, *cut, self.top / "film" / "render.sh", self.top / "film" / "tools" / "score.py"):
                self.assertIsNone(product_video.is_media(path, tools=found))
            self.assertFalse(mark.exists())
            self.assertEqual(product_video.is_media(self.film, tools=found), "video")
            self.assertIsNone(product_video.is_media(self.top / "film" / "build" / "scene_a", tools=found))
        self.assertEqual(mark.read_text().split(), ["probed", "probed"])

    def test_a_guess_of_ffprobe_is_not_believed(self):
        answer = {"format": {"format_name": "mp3", "probe_score": 25},
                  "streams": [{"index": 0, "codec_type": "audio", "codec_name": "mp3"}]}
        for score, kind in ((25, None), (26, "audio"), (1, None), (100, "audio")):
            answer["format"]["probe_score"] = score
            guessing = program(self.top, "guessing-ffprobe", "printf '%%s\\n' %s\n" % shlex.quote(json.dumps(answer)))
            self.assertEqual(product_video.is_media(self.film, tools={**self.tools, "ffprobe": guessing}), kind, score)

    def test_a_missing_ffprobe_is_an_error_and_no_answer_about_the_file(self):
        with self.assertRaises(product_video.ToolMissing):
            product_video.is_media(self.film, tools={**self.tools, "ffprobe": str(self.top / "no-ffprobe")})
        with mock.patch.dict(os.environ, {"PATH": str(self.top / "nowhere")}):
            for variable in product_video.ENVIRONMENT.values():
                os.environ.pop(variable, None)
            with self.assertRaises(product_video.ToolMissing):
                product_video.is_media(self.film)


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class MagnitudeTests(unittest.TestCase):
    """magnitude: how far two films' pictures are apart, frame by frame."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        product_sample.project(cls.top / "film", commit=False)
        cls.film = product_sample.render(cls.top / "film")

    def ffmpeg(self, *arguments):
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", *map(str, arguments)],
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_the_same_pictures_are_nothing_apart_whatever_the_wrapping(self):
        self.assertEqual(product_video.magnitude(self.film, self.film), [[0.0, 0]] * 48)
        # Another container gives the frames other times: they are still paired by their order.
        self.ffmpeg("-i", self.film, "-c", "copy", self.top / "film.mkv")
        for block in (1, 16):
            self.assertEqual(product_video.magnitude(self.film, self.top / "film.mkv", block=block), [[0.0, 0]] * 48)

    def test_a_level_added_everywhere_is_that_level_in_every_frame_and_in_every_block(self):
        exact = ("-c:v", "libx264", "-qp", 0, "-an")  # without loss: what is decoded is what was encoded
        self.ffmpeg("-i", self.film, *exact, self.top / "same.mkv")
        self.ffmpeg("-i", self.film, "-vf", "lutyuv=y=val+3", *exact, self.top / "brighter.mkv")
        self.assertEqual(product_video.magnitude(self.top / "same.mkv", self.top / "brighter.mkv"), [[3.0, 3]] * 48)
        blocks = product_video.magnitude(self.top / "same.mkv", self.top / "brighter.mkv", block=16)
        self.assertEqual(len(blocks), 48)
        for mean, largest in blocks:  # the means of blocks are fractions of a level, here whole ones
            self.assertAlmostEqual(mean, 3.0, delta=0.01)
            self.assertAlmostEqual(largest, 3.0, delta=0.01)
        # Half a level in every block's mean is half a level: it is not rounded to none or to one.
        stripes = "geq=lum='lum(X,Y)+mod(X,2)':cb='cb(X,Y)':cr='cr(X,Y)':interpolation=nearest"
        self.ffmpeg("-i", self.film, "-vf", stripes, "-c:v", "libx264", "-qp", 0, "-an",
                    self.top / "striped.mkv")  # every second column a level brighter
        halves = product_video.magnitude(self.top / "same.mkv", self.top / "striped.mkv", block=16)
        self.assertTrue(all(abs(mean - 0.5) < 0.02 and abs(largest - 0.5) < 0.02 for mean, largest in halves), halves[:2])
        self.assertEqual(product_video.magnitude(self.top / "same.mkv", self.top / "striped.mkv")[0][1], 1)

    def test_a_changed_scene_is_apart_in_its_frames_alone(self):
        product_sample.project(self.top / "changed", commit=False)
        product_sample.edit(self.top / "changed", "src/scene_b.c", "to8(1.0 - r * 1.6)", "to8(1.0 - r * 1.5)")
        changed = product_sample.render(self.top / "changed")
        frames = product_video.magnitude(self.film, changed)
        self.assertEqual(frames[:24], [[0.0, 0]] * 24)
        self.assertTrue(all(mean > 0 and largest >= 1 for mean, largest in frames[24:]), frames[24:])
        self.assertTrue(all(type(mean) is float and type(largest) is int for mean, largest in frames))
        self.assertTrue(all(type(mean) is float and type(largest) is float
                            for mean, largest in product_video.magnitude(self.film, changed, block=16)))
        blocks = product_video.magnitude(self.film, changed, block=16)
        self.assertEqual(blocks[:24], [[0.0, 0]] * 24)
        self.assertTrue(all(largest >= 0.5 for _, largest in blocks[24:]))  # a region's brightness moved: it stays
        # A single differing pixel is the largest step of its frame and nearly nothing of a block's mean.
        self.ffmpeg("-i", self.film, "-c:v", "libx264", "-qp", 0, "-an", self.top / "same.mkv")
        self.ffmpeg("-i", self.film, "-vf", "drawbox=x=10:y=10:w=1:h=1:color=white:t=fill", "-c:v", "libx264", "-qp", 0,
                    "-an", self.top / "dot.mkv")
        dotted = product_video.magnitude(self.top / "same.mkv", self.top / "dot.mkv")
        self.assertTrue(all(largest >= 16 and mean < 1 for mean, largest in dotted), dotted[:3])
        in_blocks = product_video.magnitude(self.top / "same.mkv", self.top / "dot.mkv", block=16)
        self.assertTrue(all(largest <= 1 for _, largest in in_blocks), in_blocks[:3])

    def test_only_the_frames_both_have_are_measured(self):
        self.ffmpeg("-i", self.film, "-c", "copy", "-an", "-frames:v", 40, self.top / "shorter.mp4")
        self.assertEqual(product_video.magnitude(self.film, self.top / "shorter.mp4"), [[0.0, 0]] * 40)
        self.assertEqual(product_video.magnitude(self.top / "shorter.mp4", self.film), [[0.0, 0]] * 40)

    def test_what_cannot_be_laid_over_each_other_is_refused_with_a_sentence(self):
        product_sample.project(self.top / "small", commit=False)
        small = product_sample.render(self.top / "small", width=32)
        with self.assertRaisesRegex(product_video.MediaError, r"The pictures of film-64\.mp4 \(64x32\) and "
                                                              r"film-32\.mp4 \(32x16\) are not one size"):
            product_video.magnitude(self.film, small)
        score = self.film.parent / "score.wav"
        for sides in ((self.film, score), (score, self.film)):
            with self.assertRaisesRegex(product_video.MediaError, r"score\.wav has no video stream"):
                product_video.magnitude(*sides)
        with self.assertRaisesRegex(product_video.MediaError, "No file to read"):
            product_video.magnitude(self.film, self.top / "absent.mp4")
        with self.assertRaisesRegex(product_video.MediaError, r"render\.sh is not a media file"):
            product_video.magnitude(self.film, self.top / "film" / "render.sh")
        for block in (0, -1, 1.5, "16"):
            with self.assertRaisesRegex(ValueError, "block is a whole number of pixels"):
                product_video.magnitude(self.film, self.film, block=block)
        with mock.patch.object(product_video, "MAX_UNITS", 10):
            with self.assertRaisesRegex(product_video.MediaError, "more than 10 frames"):
                product_video.magnitude(self.film, self.film)


def tone(path, samples, rate=48000, channels=2):
    """A WAV file of 16-bit samples: ``samples`` is one list of whole numbers a channel."""
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"".join(struct.pack("<" + "h" * channels, *frame) for frame in zip(*samples)))
    return path


@unittest.skipIf(shutil.which("sh") is None, "needs sh")
class SoundTests(unittest.TestCase):
    """sound: how far the samples of two files are apart, stretch by stretch."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.tools = product_video.tools()
        except product_video.ToolMissing as error:
            raise unittest.SkipTest(str(error))
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        count = 4 * 1024 + 300  # four whole stretches and a part of one
        cls.left = [int(8000 * math.sin(number / 9)) for number in range(count)]
        cls.right = [int(5000 * math.sin(number / 14)) for number in range(count)]
        cls.film = tone(cls.top / "tone.wav", [cls.left, cls.right])

    def test_the_same_samples_are_nothing_apart(self):
        self.assertEqual(product_video.sound(self.film, self.film), [[0.0, 0.0]] * 5)
        self.assertEqual(product_video.sound(self.film, shutil.copyfile(self.film, self.top / "copy.wav"),
                                             tools=self.tools), [[0.0, 0.0]] * 5)

    def test_a_known_difference_is_its_root_mean_square_and_its_peak_in_each_stretch(self):
        # From the third stretch on the left channel is 328 of 32768 higher (0.01 of full scale), the right one not.
        higher = [sample + (328 if number >= 2048 else 0) for number, sample in enumerate(self.left)]
        other = tone(self.top / "higher.wav", [higher, self.right])
        figures = product_video.sound(self.film, other)
        self.assertEqual([len(figures), figures[:2]], [5, [[0.0, 0.0]] * 2])
        for rms, peak in figures[2:]:
            self.assertAlmostEqual(rms, 328 / 32768 / math.sqrt(2), delta=2e-6)  # both channels together
            self.assertAlmostEqual(peak, 328 / 32768, delta=2e-6)
        self.assertEqual(product_video.sound(other, self.film), figures)
        # Another length of a stretch: the same difference, counted in other pieces.
        halves = product_video.sound(self.film, other, window=512)
        self.assertEqual([len(halves), halves[:4]], [9, [[0.0, 0.0]] * 4])
        # Only the samples both have.
        shorter = tone(self.top / "shorter.wav", [higher[:3000], self.right[:3000]])
        self.assertEqual(len(product_video.sound(self.film, shorter)), 3)

    def test_what_cannot_be_taken_from_each_other_is_refused_with_a_sentence(self):
        mono = tone(self.top / "mono.wav", [self.left], channels=1)
        slow = tone(self.top / "slow.wav", [self.left, self.right], rate=44100)
        for other, words in ((mono, r"\(48000 Hz, 2 channels\) and of mono\.wav \(48000 Hz, 1 channels\) cannot"),
                             (slow, r"slow\.wav \(44100 Hz, 2 channels\) cannot be taken from each other")):
            with self.assertRaisesRegex(product_video.MediaError, words):
                product_video.sound(self.film, other)
        self.assertEqual(product_video.sound(mono, mono), [[0.0, 0.0]] * 5)
        text = self.top / "notes.txt"
        text.write_text("no sound\n")
        with self.assertRaisesRegex(product_video.MediaError, "notes.txt is not a media file"):
            product_video.sound(self.film, text)
        with self.assertRaisesRegex(product_video.MediaError, "No file to read"):
            product_video.sound(self.top / "absent.wav", self.film)
        for window in (0, -4, 2.5, "1024"):
            with self.assertRaisesRegex(ValueError, "window is a whole number of samples"):
                product_video.sound(self.film, self.film, window=window)
        with mock.patch.object(product_video, "MAX_UNITS", 3):
            with self.assertRaisesRegex(product_video.MediaError, "more than 3 frames"):
                product_video.sound(self.film, self.film)


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class CommandTests(unittest.TestCase):
    """``nanolize product-fingerprint`` and ``nanolize product-compare``."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        product_sample.project(cls.top / "film", commit=False)
        cls.film = product_sample.render(cls.top / "film")
        cls.reference = product_video.fingerprint(cls.film)
        product_sample.project(cls.top / "changed", commit=False)
        product_sample.edit(cls.top / "changed", "src/scene_b.c", "to8(1.0 - r * 1.6)", "to8(1.0 - r * 1.5)")
        cls.changed = product_sample.render(cls.top / "changed")
        cls.wrapped = cls.top / "wrapped.mp4"
        subprocess.run([product_video.tools()["ffmpeg"], "-nostdin", "-v", "error", "-y", "-i", str(cls.film), "-c",
                        "copy", "-metadata", "title=Another title", str(cls.wrapped)], check=True, timeout=120)

    def command(self, *arguments):
        """A command in this process: (exit status, what it printed, what it wrote as errors)."""
        printed, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors):
            code = cli.main([*map(str, arguments)])
        return code, printed.getvalue(), errors.getvalue()

    def test_a_fingerprint_is_printed_as_a_summary_or_whole_and_saved_as_it_is_read(self):
        code, printed, errors = self.command("product-fingerprint", self.film)
        self.assertEqual([code, errors], [0, ""])
        self.assertEqual(printed.splitlines(), [
            "digest %s (%s)" % (self.reference["digest"], self.reference["decoder"]),
            "container mov,mp4,m4a,3gp,3g2,mj2: 2 stream(s), 2.000000 seconds from 0.000000",
            "stream 0: video, h264, High, 64x32, yuv420p, 48 frames",
            "stream 1: audio, aac, LC, 48000 Hz, 2 channel(s), %d packets" % self.reference["streams"][1]["units"]])
        code, printed, errors = self.command("product-fingerprint", self.film, "--json")
        self.assertEqual([code, errors], [0, ""])
        self.assertEqual(product_video.check(json.loads(printed)), self.reference)
        saved = self.top / "saved" / "reference.json"
        code, summary, errors = self.command("product-fingerprint", self.film, "--output", saved)
        self.assertEqual([code, errors], [0, ""])
        self.assertIn("digest " + self.reference["digest"], summary)
        self.assertEqual(product_video.load(saved), self.reference)
        self.assertEqual(product_video.of(saved), self.reference)
        self.assertEqual(product_video.of(self.film), self.reference)

    def test_a_stream_that_is_not_decoded_is_a_line_with_its_packets(self):
        (self.top / "words.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nA film\n")
        subprocess.run([product_video.tools()["ffmpeg"], "-nostdin", "-v", "error", "-y", "-i", str(self.film), "-i",
                        str(self.top / "words.srt"), "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text",
                        str(self.top / "titled.mp4")], check=True, timeout=120)
        code, printed, errors = self.command("product-fingerprint", self.top / "titled.mp4")
        self.assertEqual([code, errors], [0, ""])
        self.assertEqual(printed.splitlines()[-1], "stream 2: subtitle, mov_text, 1 packets")

    def test_equal_films_end_with_0_and_different_ones_with_1(self):
        saved = self.top / "reference.json"
        product_video.save(self.reference, saved)
        for sides in ((self.film, self.film), (self.film, self.wrapped), (saved, self.wrapped), (self.wrapped, saved),
                      (saved, saved)):
            with self.subTest(sides):
                code, printed, errors = self.command("product-compare", *sides)
                self.assertEqual([code, errors], [0, ""])
                self.assertEqual(printed, "identical: %s and %s decode to the same pictures and sound at the same "
                                          "times\n" % sides)
        for sides in ((self.film, self.changed), (saved, self.changed)):
            with self.subTest(sides):
                code, printed, errors = self.command("product-compare", *sides)
                self.assertEqual([code, errors], [1, ""])
                self.assertEqual(printed.splitlines(), [
                    "different: %s does not decode to what %s decodes to" % (sides[1], sides[0]),
                    "- stream 0 (video): 24 of 48 units differ: 24-47"])

    def test_every_finding_is_a_line(self):
        ffmpeg = product_video.tools()["ffmpeg"]
        subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(self.film), "-c", "copy", "-an",
                        "-frames:v", "40", str(self.top / "shorter.mp4")], check=True, timeout=120)
        code, printed, errors = self.command("product-compare", self.film, self.top / "shorter.mp4")
        self.assertEqual([code, errors], [1, ""])
        lines = printed.splitlines()
        shorter = product_video.fingerprint(self.top / "shorter.mp4")["container"]["duration"]  # as this ffmpeg writes it
        for line in ("- container duration: 2.000000, candidate " + shorter, "- container streams: 2, candidate 1",
                     "- stream 0 nb_frames: 48, candidate 40", "- stream 0 units: 48, candidate 40",
                     "- stream 1: the candidate has none"):
            self.assertIn(line, lines)
        other = made(SHA[:6])
        late = copy.deepcopy(other)
        late["units"]["0"][2][0] = 9
        late["units"]["0"][3][2] = SHA[40]
        late["units"]["0"][5][2] = SHA[41]
        product_video.save(other, self.top / "other.json")
        product_video.save(sealed(late), self.top / "late.json")
        code, printed, errors = self.command("product-compare", self.top / "other.json", self.top / "late.json")
        self.assertEqual([code, errors], [1, ""])
        self.assertEqual(printed.splitlines()[1:], ["- stream 0 (video): 2 of 6 units differ: 3, 5",
                                                    "- stream 0 (video): another time or duration at units 2"])

    def test_json_holds_the_comparison_and_both_digests(self):
        code, printed, errors = self.command("product-compare", self.film, self.changed, "--json")
        self.assertEqual([code, errors], [1, ""])
        answer = json.loads(printed)
        changed = product_video.fingerprint(self.changed)
        self.assertEqual(answer, {"schema_version": 1, "operation": "product_compare",
                                  **product_video.compare(self.reference, changed),
                                  "reference": {"path": str(self.film), "digest": self.reference["digest"]},
                                  "candidate": {"path": str(self.changed), "digest": changed["digest"]}})
        self.assertEqual([answer["equal"], answer["streams"][0]["differs"]], [False, [[24, 47]]])
        code, printed, errors = self.command("product-compare", self.film, self.wrapped, "--json")
        self.assertEqual([code, errors, json.loads(printed)["equal"]], [0, "", True])

    def test_what_cannot_be_compared_ends_with_2_and_a_sentence(self):
        text = self.top / "notes.txt"
        text.write_text("no film\n")
        broken = self.top / "broken.json"
        broken.write_text(json.dumps({**self.reference, "digest": SHA[3]}))
        older = self.top / "older.json"  # the same film as another build of ffmpeg decoded it
        product_video.save(sealed({**copy.deepcopy(self.reference), "decoder": self.reference["decoder"][:-1] + "x"}),
                           older)
        for command, words in ((("product-compare", self.film, text), "notes.txt is text, not a media file"),
                               (("product-compare", self.film, self.top / "absent.mp4"), "No file to read"),
                               (("product-compare", broken, self.film), "digest is not that of its content"),
                               (("product-compare", older, self.film), "only fingerprints of one decoder are compared"),
                               (("product-fingerprint", text), "notes.txt is text, not a media file"),
                               (("product-fingerprint", self.top / "absent.mp4"), "No file to read")):
            with self.subTest(command[1:]):
                code, printed, errors = self.command(*command)
                self.assertEqual([code, printed], [2, ""])
                self.assertRegex(errors, r"\Ananolize: .*" + words)
                self.assertNotIn("Traceback", errors)
                code, printed, errors = self.command(*command, "--json")
                self.assertEqual([code, errors], [2, ""])
                answer = json.loads(printed)
                self.assertRegex(answer["message"], words)
                self.assertIn(answer["error"], ("MediaError", "ValueError", "Incomparable"))

    def test_the_commands_run_as_a_program(self):
        done = subprocess.run([sys.executable, "-m", "nanolize", "product-compare", str(self.film), str(self.changed)],
                              capture_output=True, text=True, timeout=120)
        self.assertEqual([done.returncode, done.stderr], [1, ""])
        self.assertIn("24 of 48 units differ: 24-47", done.stdout)


if __name__ == "__main__":
    unittest.main()
