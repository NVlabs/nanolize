# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How far two sets of pictures are apart (nanolize.product_visual).

Every picture of these tests is a PNG file written by hand (zlib and the format's chunks, no
library), so a test knows each sample it wrote. The five figures are worked out in plain Python
from those samples (``expected``) and ``measure`` is held to them: 8-bit and 16-bit pictures, with
and without transparency, grey ones, and a size that is no multiple of the block. ``pack`` is held
to the samples too: what it packed decodes to the values that were written, frame by frame, and
its frames have the hashes of the pictures decoded one by one. What a candidate could hand in as
a picture (two pictures in a file, an animation, a picture of another size, a link, text) is
refused with a sentence and nothing is left behind.
"""
import contextlib
import errno
import hashlib
import io
import json
import os
import random
import stat
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from array import array
from pathlib import Path
from unittest import mock

from nanolize import cli, product_video, product_visual
from nanolize.product_visual import BLOCK, FAR, GAIN, LEVEL, Unreadable

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def missing():
    """Why the pictures cannot be packed and measured here, as a sentence; None where they can."""
    try:
        product_video.tools()
    except product_video.ToolMissing as error:
        return "the pictures are packed and measured with ffmpeg: " + str(error)
    return None


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def noted(order, entries, after=0, first=8, more=b"", before=None):
    """The bytes of an eXIf chunk: a TIFF header in the byte order ``order`` ("<" or ">"), ``before`` (without it,
    zeros), one directory at ``first`` with ``entries`` ((tag, type, count, value) each), the place of a directory
    after it, then ``more``."""
    return ((b"II*\0" if order == "<" else b"MM\0*") + struct.pack(order + "I", first)
            + (bytes(max(first - 8, 0)) if before is None else before)
            + struct.pack(order + "H", len(entries)) + b"".join(struct.pack(order + "HHII", *entry) for entry in entries)
            + struct.pack(order + "I", after) + more)


# The eXIf chunk of a frame that Blender 4.5.17 wrote: the resolutions of the two sides, 72 by 72, their numbers
# between the header and the directory.
BLENDER = bytes.fromhex("4d4d002a00000018000000480000000100000048000000010002"
                        "011a00050000000100000008011b0005000000010000001000000000")


def sides(order):
    """The numbers of two resolutions, as an eXIf chunk keeps them behind its directory: 72 by 72."""
    return struct.pack(order + "IIII", 72, 1, 72, 1)


def printed(order):
    """An eXIf chunk that says a print resolution alone, with its unit: 72 by 72 an inch."""
    return noted(order, [(0x011A, 5, 1, 50), (0x011B, 5, 1, 58), (0x0128, 3, 1, 2 if order == "<" else 2 << 16)],
                 more=sides(order))


def png(width, height, lines, colour=2, depth=8, extra=b"", interlace=0):
    """A PNG file written by hand: ``lines`` are its rows, each the row's samples in the file's
    order (red, green, blue of the first pixel, ...); ``colour`` is the format's colour type and
    ``extra`` chunks between the header and the picture."""
    packed = b"".join(b"\0" + (bytes(line) if depth == 8 else struct.pack(">%dH" % len(line), *line)) for line in lines)
    return (SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, interlace)) + extra
            + chunk(b"IDAT", zlib.compress(packed)) + chunk(b"IEND", b""))


COLOURS = {"rgb": 2, "rgba": 6, "y": 0, "ya": 4}  # a picture's channels and the colour type that holds them


def written(picture, depth=8):
    """The PNG file of a picture given as {channel: rows of samples}: "r", "g", "b" and maybe "a",
    or "y" and maybe "a"."""
    channels = "".join(picture)
    height, width = len(picture[channels[0]]), len(picture[channels[0]][0])
    lines = [[picture[channel][y][x] for x in range(width) for channel in channels] for y in range(height)]
    return png(width, height, lines, COLOURS[channels], depth)


def drawn(width, height, seed, depth=8, channels="rgb"):
    """A picture with slopes and noise in every channel, the same for the same seed: {channel: rows}."""
    chance, top = random.Random(seed), (1 << depth) - 1
    return {channel: [[min(top, max(0, int(top * (0.2 + 0.5 * x / width + 0.2 * y / height)) + number * top // 16
                                    + chance.randrange(-top // 32, top // 32)))
                       for x in range(width)] for y in range(height)] for number, channel in enumerate(channels)}


def changed(picture, change):
    """A copy of a picture with ``change(channel, x, y, value)`` in the place of each sample."""
    return {channel: [[change(channel, x, y, value) for x, value in enumerate(row)] for y, row in enumerate(rows)]
            for channel, rows in picture.items()}


def planes(picture, depth=8, clear=False):
    """What is measured of a picture: its green, blue and red values (a grey picture's one value for
    each) and its transparency where ``clear`` (opaque where it has none), in units of 16 bits."""
    lift = LEVEL if depth == 8 else 1
    colours = [picture[channel] for channel in "gbr"] if "r" in picture else [picture["y"]] * 3
    if clear:
        height, width = len(colours[0]), len(colours[0][0])
        colours.append(picture["a"] if "a" in picture else [[(1 << depth) - 1] * width] * height)
    return [[[value * lift for value in row] for row in plane] for plane in colours]


def shares(length, count):
    """For each of ``count`` blocks that cut ``length`` pixels evenly: [(pixel, the part of it in the block), ...]."""
    step = length / count
    return [[(pixel, min((block + 1) * step, pixel + 1) - max(block * step, pixel))
             for pixel in range(length) if min((block + 1) * step, pixel + 1) > max(block * step, pixel)]
            for block in range(count)]


def means(plane):
    """The means of the blocks of a plane: as many blocks of BLOCK pixels as fit each way, of one
    size, a pixel that lies in two of them counted in each by its share."""
    height, width = len(plane), len(plane[0])
    across, down = max(1, width // BLOCK), max(1, height // BLOCK)
    columns, lines = shares(width, across), shares(height, down)
    return [sum(plane[y][x] * part * share for y, part in lines[row] for x, share in columns[column])
            / (width / across * height / down) for row in range(down) for column in range(across)]


def expected(reference, candidate, depth=8, other=None):
    """The five figures of each frame in plain Python, of two lists of pictures: the reference's
    in ``depth`` bits and the candidate's in ``other`` (the same where not given)."""
    clear = any("a" in picture for picture in reference + candidate)
    rows, before = [], None
    for ours, theirs in zip(reference, candidate):
        figures, apart, differences = [], [], []
        for one, two in zip(planes(ours, depth, clear), planes(theirs, other or depth, clear)):
            signed = [b - a for a, b in zip(means(one), means(two))]
            pixels = [abs(b - a) for row, line in zip(one, two) for a, b in zip(row, line)]
            figures.append([max(map(abs, signed)) / LEVEL, sum(map(abs, signed)) / len(signed) / LEVEL,
                            sum(pixels) / len(pixels) / LEVEL,
                            max(abs(now - then) for now, then in zip(signed, before[len(apart)])) / LEVEL
                            if before else 0.0])
            apart.append(signed)
            differences.append(pixels)
        before = apart
        # A pixel is far where any of its channels is, once; the other four are each of the channel where it is greatest.
        far = 100 * sum(1 for pixel in zip(*differences) if max(pixel) >= FAR * LEVEL) / len(differences[0])
        largest = [max(column) for column in zip(*figures)]
        rows.append(largest[:3] + [far] + largest[3:])
    return rows


def program(directory, name, script):
    """An executable shell script: a stand-in for ffmpeg."""
    path = Path(directory) / name
    path.write_text("#!/bin/sh\n" + script)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def flat(rows):
    return [value for row in rows for value in row]


class Pictures:
    """A directory for a class of tests, and what they all do with pictures."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        cls.count = 0

    def folder(self):
        type(self).count += 1
        made = self.top / ("%s-%d" % (type(self).__name__, self.count))
        made.mkdir()
        return made

    def files(self, pictures, depth=8, folder=None):
        """The pictures as PNG files frame-0.png, frame-1.png, ... of a new folder: their paths."""
        folder = folder or self.folder()
        paths = [folder / ("frame-%d.png" % number) for number in range(len(pictures))]
        for path, picture in zip(paths, pictures):
            path.write_bytes(picture if isinstance(picture, bytes) else written(picture, depth))
        return paths

    def packed(self, pictures, depth=8):
        """The pictures packed into one file: its path."""
        paths = self.files(pictures, depth)
        product_visual.pack(paths, paths[0].parent / "pack.nut")
        return paths[0].parent / "pack.nut"

    def ffmpeg(self, *arguments):
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", *map(str, arguments)],
                              capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def hashes(self, path, *options):
        """The hash of each frame a file decodes to, with ``options`` between the file and the hashing."""
        told = self.ffmpeg("-i", path, *options, "-f", "framehash", "-hash", "sha256", "-").decode()
        return [line.split(",")[-1].strip() for line in told.splitlines() if not line.startswith("#")]

    def near(self, rows, wanted, slack=0.012):
        """Hold measured rows to the figures plain Python gave: to a hundredth of a level (a block's mean
        is rounded to a unit of 16 bits on each side), and half a percent where blocks are no whole pixels."""
        self.assertEqual(len(rows), len(wanted))
        for frame, (row, want) in enumerate(zip(rows, wanted)):
            for name, value, figure in zip(product_visual.FIGURES, row, want):
                self.assertAlmostEqual(value, figure, delta=slack + 0.005 * figure, msg="%s of frame %d" % (name, frame))


class ReadingsTests(unittest.TestCase):
    """What is made of readings: an order, the originals' own, the limits and the verdict. Nothing is run."""

    def test_the_constants_are_the_first_version(self):
        self.assertEqual([product_visual.VERSION, product_visual.FIGURES, product_visual.BOUNDS, BLOCK, FAR,
                          product_visual.FACTOR, product_visual.WORST, LEVEL],
                         [1, ("largest_block", "mean_block", "mean_pixel", "far_pixels", "flicker"),
                          {1: {"largest_block": 2.0, "mean_block": 0.5, "mean_pixel": 1.0, "far_pixels": 0.5,
                               "flicker": 2.0}}, 16, 8, 1.5, 5, 257])
        self.assertTrue(type(GAIN) is int and FAR * GAIN >= 255)  # a far colour is at its brightest in a difference picture
        self.assertTrue(issubclass(Unreadable, product_video.MediaError))

    def test_paths_are_ordered_by_their_numbers_not_by_their_text(self):
        names = ["out/frame-%d.png" % number for number in (10, 9, 100, 1, 0, 11)]
        self.assertEqual(product_visual.ordered(names), ["out/frame-%d.png" % number for number in (0, 1, 9, 10, 11, 100)])
        self.assertEqual(sorted(names)[:3], ["out/frame-0.png", "out/frame-1.png", "out/frame-10.png"])  # as text
        # Each run of digits is a number; the rest is text; paths that differ only in zeros keep one order.
        self.assertEqual(product_visual.ordered(["b2/f1", "b10/f2", "b2/f10", "a", "b2/f9", "10", "9", "b"]),
                         ["9", "10", "a", "b", "b2/f1", "b2/f9", "b2/f10", "b10/f2"])
        self.assertEqual(product_visual.ordered(["f01", "f1", "f001"]), product_visual.ordered(["f1", "f001", "f01"]))
        self.assertEqual(product_visual.ordered([Path("s/2.png"), Path("s/10.png"), Path("s/1.png")]),
                         [Path("s/1.png"), Path("s/2.png"), Path("s/10.png")])
        self.assertEqual(product_visual.ordered([]), [])

    def test_a_pack_is_kept_under_a_name_of_the_output_s_path(self):
        name = product_visual.kept_name("out/film.mp4")
        self.assertEqual(name, "@pictures/" + hashlib.sha256(b"out/film.mp4").hexdigest()[:16] + ".nut")
        self.assertRegex(name, r"\A@pictures/[0-9a-f]{16}\.nut\Z")
        self.assertNotEqual(name, product_visual.kept_name("out/film2.mp4"))
        self.assertEqual(product_visual.kept_name("out/影片.mp4"),
                         "@pictures/" + hashlib.sha256("out/影片.mp4".encode("utf-8")).hexdigest()[:16] + ".nut")

    def test_the_originals_own_reading_is_the_largest_of_all_frames_of_all_pairs(self):
        first = [[1.0, 0.1, 0.5, 0.0, 0.0], [0.5, 0.3, 0.2, 0.25, 0.75]]
        second = [[0.25, 0.2, 0.9, 0.0, 0.0]]
        self.assertEqual(product_visual.own([first, second]), {"largest_block": 1.0, "mean_block": 0.3,
                                                               "mean_pixel": 0.9, "far_pixels": 0.25, "flicker": 0.75})
        self.assertEqual(product_visual.own([second]), dict(zip(product_visual.FIGURES, second[0])))
        self.assertEqual([product_visual.own([]), product_visual.own([[], []])], [{}, {}])

    def test_a_bound_is_the_wider_of_the_fixed_one_and_one_and_a_half_times_the_originals_own(self):
        fixed = product_visual.BOUNDS[1]
        self.assertEqual(product_visual.limits(), {name: {"bound": fixed[name], "fixed": fixed[name], "own": None}
                                                   for name in product_visual.FIGURES})
        self.assertEqual(product_visual.limits(1, {}), product_visual.limits())
        own = {"largest_block": 4.0, "mean_block": 0.2, "mean_pixel": 1.0, "far_pixels": 0.0, "flicker": 1.5}
        self.assertEqual(product_visual.limits(own=own), {
            "largest_block": {"bound": 6.0, "fixed": 2.0, "own": 4.0},   # widened: 1.5 times 4
            "mean_block": {"bound": 0.5, "fixed": 0.5, "own": 0.2},      # 1.5 times 0.2 is below the fixed bound
            "mean_pixel": {"bound": 1.5, "fixed": 1.0, "own": 1.0},
            "far_pixels": {"bound": 0.5, "fixed": 0.5, "own": 0.0},
            "flicker": {"bound": 2.25, "fixed": 2.0, "own": 1.5}})
        with self.assertRaises(KeyError):
            product_visual.limits(2)

    def test_a_figure_that_is_not_held_is_measured_and_decides_nothing(self):
        loose = product_visual.limits(unheld={"flicker": "probe"})
        self.assertEqual(loose, {**product_visual.limits(), "flicker": {"bound": 2.0, "fixed": 2.0, "own": None, "unheld": "probe"}})
        self.assertEqual(sorted(product_visual.UNHELD), ["probe"])
        for unheld in ({"flutter": "probe"}, {"flicker": "later"}, {"flicker": None}, {"flicker": ["probe"]}):
            with self.subTest(unheld=unheld), self.assertRaises(ValueError):
                product_visual.limits(unheld=unheld)
        # Frames 1 and 2 jump by 5 and by 3 levels, with every other figure within its bound.
        rows = [[1.0, 0.1, 0.2, 0.0, 0.0], [2.0, 0.2, 0.4, 0.0, 5.0], [1.0, 0.1, 0.2, 0.0, 3.0]]
        held, free = product_visual.judge(rows, product_visual.limits()), product_visual.judge(rows, loose)
        self.assertEqual((held["within"], held["share"], held["worst"], held["figures"]["flicker"]),
                         (False, 2.5, "flicker", {"reading": 5.0, "bound": 2.0, "share": 2.5, "frames": [1, 2], "outside": [[1, 2]]}))
        # Not held: the same reading, bound, share and frames, no frame outside, and why; the verdict is of the others.
        self.assertEqual((free["within"], free["share"], free["worst"], free["figures"]["flicker"]),
                         (True, 1.0, "largest_block", {"reading": 5.0, "bound": 2.0, "share": 2.5, "frames": [1, 2], "outside": [],
                                                       "unheld": "probe"}))
        self.assertEqual({name: figure for name, figure in free["figures"].items() if name != "flicker"},
                         {name: figure for name, figure in held["figures"].items() if name != "flicker"})
        json.dumps(free, allow_nan=False)
        # A figure that is held fails the pictures as before, beside one that is not.
        over = product_visual.judge([[2.5, 0.1, 0.2, 0.0, 5.0]], loose)
        self.assertEqual((over["within"], over["worst"], over["share"]), (False, "largest_block", 1.25))
        # A bound the originals' own reading widened keeps that reading beside the reason.
        wide = product_visual.limits(own={**dict.fromkeys(product_visual.FIGURES, 0.0), "flicker": 2.0}, unheld={"flicker": "probe"})
        self.assertEqual(product_visual.judge(rows, wide)["figures"]["flicker"],
                         {"reading": 5.0, "bound": 3.0, "share": 5.0 / 3.0, "frames": [1, 2], "outside": [], "own": 2.0,
                          "unheld": "probe"})
        # A reason this version does not know leaves the figure held; with no figure held nothing has a share.
        later = {**product_visual.limits(), "flicker": {**product_visual.limits()["flicker"], "unheld": "later"}}
        self.assertEqual(product_visual.judge(rows, later), held)
        none = product_visual.judge(rows, product_visual.limits(unheld=dict.fromkeys(product_visual.FIGURES, "probe")))
        self.assertEqual((none["within"], none["share"], none["worst"]), (True, 0.0, None))

    def test_a_verdict_names_each_figure_s_reading_share_worst_frames_and_frames_outside(self):
        rows = [[0.5, 0.1, 0.2, 0.0, 0.0], [2.0, 0.5, 1.0, 0.5, 2.0], [1.0, 0.25, 0.4, 0.1, 1.5], [1.0, 0.3, 0.4, 0.0, 0.0]]
        answer = product_visual.judge(rows, product_visual.limits())
        # A reading equal to its bound is within: frame 1 stands at every bound.
        self.assertEqual(answer, {"within": True, "bounds": 1, "share": 1.0, "worst": "largest_block", "pictures": 4,
                                  "figures": {
            "largest_block": {"reading": 2.0, "bound": 2.0, "share": 1.0, "frames": [1, 2, 3, 0], "outside": []},
            "mean_block": {"reading": 0.5, "bound": 0.5, "share": 1.0, "frames": [1, 3, 2, 0], "outside": []},
            "mean_pixel": {"reading": 1.0, "bound": 1.0, "share": 1.0, "frames": [1, 2, 3, 0], "outside": []},
            "far_pixels": {"reading": 0.5, "bound": 0.5, "share": 1.0, "frames": [1, 2], "outside": []},
            "flicker": {"reading": 2.0, "bound": 2.0, "share": 1.0, "frames": [1, 2], "outside": []}}})
        json.dumps(answer, allow_nan=False)
        # The least above a bound is outside, at that frame of that figure alone.
        for number, name in enumerate(product_visual.FIGURES):
            over = [list(row) for row in rows]
            over[1][number] += 1e-9
            over[3][number] = 9.0
            answer = product_visual.judge(over, product_visual.limits())
            self.assertEqual([answer["within"], answer["worst"], answer["figures"][name]["outside"],
                              answer["figures"][name]["frames"][:2], answer["figures"][name]["reading"]],
                             [False, name, [[1, 1], [3, 3]], [3, 1], 9.0], name)
            self.assertEqual(answer["share"], 9.0 / product_visual.BOUNDS[1][name])
            self.assertEqual([other for other in product_visual.FIGURES if answer["figures"][other]["outside"]], [name])

    def test_a_figure_names_no_more_than_five_frames_and_none_where_it_reads_nothing(self):
        rows = [[frame % 7 / 10, 0.0, 0.0, 0.0, 0.0] for frame in range(20)]
        figures = product_visual.judge(rows, product_visual.limits())["figures"]
        self.assertEqual(figures["largest_block"]["frames"], [6, 13, 5, 12, 19])  # the worst first, then the earlier
        self.assertEqual([figures["mean_block"]["frames"], figures["mean_block"]["reading"], figures["mean_block"]["share"]],
                         [[], 0.0, 0.0])
        empty = product_visual.judge([], product_visual.limits())
        self.assertEqual([empty["within"], empty["pictures"], empty["share"], empty["worst"]], [True, 0, 0.0, "largest_block"])
        self.assertEqual(empty["figures"]["flicker"], {"reading": 0.0, "bound": 2.0, "share": 0.0, "frames": [], "outside": []})
        outside = product_visual.judge([[3.0, 0, 0, 0, 0]] * 3 + [[0, 0, 0, 0, 0]] + [[2.5, 0, 0, 0, 0]] * 2,
                                       product_visual.limits())
        self.assertEqual(outside["figures"]["largest_block"]["outside"], [[0, 2], [4, 5]])

    def test_a_widened_bound_is_what_a_reading_is_held_to_and_the_verdict_says_whose_it_is(self):
        rows = [[2.9, 0.4, 0.9, 0.0, 0.0]]
        self.assertFalse(product_visual.judge(rows, product_visual.limits())["within"])
        limits = product_visual.limits(own={"largest_block": 2.0, "mean_block": 0.1, "mean_pixel": 0.1,
                                            "far_pixels": 0.0, "flicker": 0.0})
        answer = product_visual.judge(rows, limits)
        self.assertEqual([answer["within"], answer["bounds"], answer["worst"]], [True, 1, "largest_block"])
        self.assertEqual(answer["figures"]["largest_block"], {"reading": 2.9, "bound": 3.0, "share": 2.9 / 3.0,
                                                              "frames": [0], "outside": [], "own": 2.0})
        self.assertNotIn("own", answer["figures"]["mean_block"])  # not widened: the fixed bound holds
        self.assertFalse(product_visual.judge([[3.1, 0.4, 0.9, 0.0, 0.0]], limits)["within"])
        # Limits that are of no version say so.
        loose = {name: {"bound": 10.0, "fixed": 10.0, "own": None} for name in product_visual.FIGURES}
        self.assertEqual([product_visual.judge(rows, loose)[key] for key in ("within", "bounds")], [True, None])

    def test_readings_that_are_no_rows_of_five_numbers_and_limits_that_are_none_are_refused(self):
        limits = product_visual.limits()
        for rows in ([[1, 2, 3, 4]], [[1, 2, 3, 4, 5, 6]], [[1, 2, 3, 4, "5"]], [[1, 2, 3, 4, None]], [[1, 2, 3, 4, True]],
                     [[1, 2, 3, 4, float("nan")]], [[1, 2, 3, 4, float("inf")]], [[1, 2, 3, 4, -1]], [1, 2, 3, 4, 5],
                     "rows", None, [{"largest_block": 1}]):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "rows of 5 numbers"):
                product_visual.judge(rows, limits)
        self.assertTrue(product_visual.judge([(1, 2, 3, 4, 5)], limits)["pictures"])  # whole numbers are numbers
        for broken in ({}, None, {**limits, "flicker": {"bound": 0, "fixed": 2.0}}, {**limits, "flicker": {"fixed": 2.0}},
                       {**limits, "flicker": 2.0}, {name: {"bound": "2", "fixed": 2.0} for name in limits}):
            with self.subTest(limits=broken), self.assertRaisesRegex(ValueError, "a bound above 0 for each"):
                product_visual.judge([[0, 0, 0, 0, 0]], broken)


@unittest.skipIf(missing(), missing())
class PackTests(Pictures, unittest.TestCase):
    """One file of every picture, each sample as it was written."""

    WIDTH, HEIGHT = 40, 24

    def stored(self, path, pix_fmt):
        """{channel: [samples of all frames]} of what a pack decodes to, in the pixel format it is stored in."""
        data = self.ffmpeg("-i", path, "-f", "rawvideo", "-pix_fmt", pix_fmt, "-")
        if pix_fmt in ("bgr0", "bgra"):
            return {channel: list(data[offset::4]) for offset, channel in enumerate("bgra" if pix_fmt == "bgra" else "bgr")}
        if pix_fmt == "ya8":
            return {"y": list(data[0::2]), "a": list(data[1::2])}
        if pix_fmt == "gray":
            return {"y": list(data)}
        values = array("H", data)
        if sys.byteorder == "big":
            values.byteswap()
        if pix_fmt == "gray16le":
            return {"y": list(values)}
        size, count = self.WIDTH * self.HEIGHT, {"gbrp16le": 3, "gbrap16le": 4}[pix_fmt]
        return {channel: [value for frame in range(0, len(values), count * size)
                          for value in values[frame + number * size:frame + (number + 1) * size]]
                for number, channel in enumerate("gbra"[:count])}

    def test_every_kind_of_picture_is_packed_with_each_sample_as_it_was_written(self):
        for channels, depth, own, kept in (("rgb", 8, "rgb24", "bgr0"), ("rgb", 16, "rgb48be", "gbrp16le"),
                                           ("rgba", 8, "rgba", "bgra"), ("rgba", 16, "rgba64be", "gbrap16le"),
                                           ("y", 8, "gray", "gray"), ("y", 16, "gray16be", "gray16le"),
                                           ("ya", 8, "ya8", "ya8"), ("ya", 16, "ya16be", "gbrap16le")):
            with self.subTest(channels=channels, depth=depth):
                pictures = [drawn(self.WIDTH, self.HEIGHT, seed, depth, channels) for seed in (1, 2, 3)]
                paths = self.files(pictures, depth)
                target = paths[0].parent / "pack.nut"
                answer = product_visual.pack(paths, target)
                self.assertEqual(answer, {"pictures": 3, "picture": "40x24", "pix_fmt": own, "format": "png_pipe",
                                          "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                                          "bytes": target.stat().st_size})
                self.assertEqual(product_visual.SAMPLES[own], kept)
                described = product_video._probe(target, self.tools, 60)
                self.assertEqual([described[0]["format_name"], described[1][0]["codec_name"], described[1][0]["pix_fmt"],
                                  len(described[1])], ["nut", "ffv1", kept, 1])
                # The values that were written, frame by frame (a grey picture with transparency of 16 bits is
                # kept as three equal colours and its transparency).
                stored = self.stored(target, kept)
                for channel in stored:
                    source = channel if channel in channels else "y"
                    self.assertEqual(stored[channel], [value for picture in pictures for row in picture[source]
                                                       for value in row], (channels, depth, channel))
                self.assertEqual(set(stored), set("rgba") if kept == "gbrap16le" else set(channels))
                # And the frames' hashes are those of the pictures decoded one by one (bgr0 has a byte a pixel
                # that is no sample: without it).
                shown = "rgb24" if kept == "bgr0" else kept
                self.assertEqual(self.hashes(target, "-pix_fmt", shown),
                                 [self.hashes(path, "-pix_fmt", shown)[0] for path in paths])
                self.assertEqual(len(set(self.hashes(target))), 3)

    def test_pictures_of_every_size_from_one_block_a_side_are_packed_as_written_and_smaller_ones_are_refused(self):
        for depth, channels, shown, wide in ((8, "rgb", "rgb24", 1), (16, "rgba", "rgba64be", 2)):
            for width, height in ((16, 16), (17, 31), (33, 16), (63, 65), (64, 64), (16, 129), (130, 67)):
                with self.subTest(depth=depth, width=width, height=height):
                    pictures = [drawn(width, height, seed, depth, channels) for seed in (1, 2)]
                    paths = self.files(pictures, depth)
                    product_visual.pack(paths, paths[0].parent / "pack.nut")
                    self.assertEqual(self.ffmpeg("-i", paths[0].parent / "pack.nut", "-f", "rawvideo", "-pix_fmt", shown, "-"),
                                     b"".join(picture[channel][y][x].to_bytes(wide, "big") for picture in pictures
                                              for y in range(height) for x in range(width) for channel in channels))
        # The codec keeps nothing of a picture with a side of fewer than 4 pixels and says nothing: no picture
        # that is smaller than one block is packed.
        for width, height in ((15, 40), (40, 15), (3, 3), (1, 1)):
            with self.subTest(width=width, height=height):
                self.refused(self.files([drawn(width, height, 1)]), "frame-0.png is %d by %d: a picture with a side of "
                             "fewer than 16 pixels is not packed" % (width, height))

    def test_a_palette_and_a_picture_of_one_bit_are_packed_as_the_colours_they_show(self):
        palette = [(index, 255 - index, index * 7 % 256) for index in range(256)]
        lines = [[(x + y) % 256 for x in range(self.WIDTH)] for y in range(self.HEIGHT)]
        plte = chunk(b"PLTE", bytes(value for entry in palette for value in entry))
        clear = chunk(b"tRNS", bytes(index * 5 % 256 for index in range(256)))
        for extra, alpha in ((plte, lambda index: 255), (plte + clear, lambda index: index * 5 % 256)):
            paths = self.files([png(self.WIDTH, self.HEIGHT, lines, 3, 8, extra)])
            answer = product_visual.pack(paths, paths[0].parent / "pack.nut")
            self.assertEqual([answer["pix_fmt"], answer["pictures"]], ["pal8", 1])
            stored = self.stored(paths[0].parent / "pack.nut", "bgra")
            shown = [index for line in lines for index in line]
            self.assertEqual([stored[channel] for channel in "rgba"],
                             [[palette[index][0] for index in shown], [palette[index][1] for index in shown],
                              [palette[index][2] for index in shown], [alpha(index) for index in shown]])
        bits = b"".join(b"\0" + bytes([0b10110010] * (self.WIDTH // 8)) for _ in range(self.HEIGHT))
        one = (SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", self.WIDTH, self.HEIGHT, 1, 0, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bits)) + chunk(b"IEND", b""))
        paths = self.files([one])
        self.assertEqual(product_visual.pack(paths, paths[0].parent / "pack.nut")["pix_fmt"], "monob")
        self.assertEqual(self.stored(paths[0].parent / "pack.nut", "gray")["y"],
                         [255 * int(bit) for bit in "10110010" * (self.WIDTH // 8)] * self.HEIGHT)
        # A colour that a picture names as transparent makes it a picture with transparency.
        picture = drawn(self.WIDTH, self.HEIGHT, 4)
        lines = [[picture[channel][y][x] for x in range(self.WIDTH) for channel in "rgb"] for y in range(self.HEIGHT)]
        key = chunk(b"tRNS", struct.pack(">HHH", *lines[3][6:9]))
        paths = self.files([png(self.WIDTH, self.HEIGHT, lines, extra=key)])
        self.assertEqual(product_visual.pack(paths, paths[0].parent / "pack.nut")["pix_fmt"], "rgba")
        stored = self.stored(paths[0].parent / "pack.nut", "bgra")
        self.assertEqual(stored["r"], [value for row in picture["r"] for value in row])
        self.assertEqual(stored["a"][3 * self.WIDTH + 2], 0)
        self.assertEqual(set(stored["a"]), {0, 255})

    def test_the_pictures_are_packed_in_the_order_given_and_the_same_pictures_are_the_same_bytes(self):
        pictures = [drawn(self.WIDTH, self.HEIGHT, seed) for seed in range(12)]
        paths = self.files(pictures)
        folder = paths[0].parent
        first = product_visual.pack(paths, folder / "first.nut")
        again = product_visual.pack(paths, folder / "deep" / "er" / "again.nut")  # the target's directory is made
        # Each frame is kept by itself: none needs the frame before it to be read.
        flags = subprocess.run([self.tools["ffprobe"], "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "packet=flags", "-of", "csv=p=0", str(folder / "first.nut")],
                               capture_output=True, text=True).stdout.split()
        self.assertEqual([flag[:1] for flag in flags], ["K"] * 12)
        self.assertEqual([again, (folder / "first.nut").read_bytes()], [first, (folder / "deep/er/again.nut").read_bytes()])
        turned = product_visual.pack(paths[::-1], folder / "turned.nut")
        self.assertNotEqual(turned["sha256"], first["sha256"])
        self.assertEqual(self.hashes(folder / "turned.nut"), self.hashes(folder / "first.nut")[::-1])
        # The order is the caller's: by name as text, frame-10 comes before frame-2, and ``ordered`` puts it right.
        self.assertEqual([path.name for path in sorted(paths)][:3], ["frame-0.png", "frame-1.png", "frame-10.png"])
        self.assertEqual(product_visual.ordered(sorted(paths)), paths)
        self.assertEqual(product_visual.pack([paths[2], paths[2], paths[5]], folder / "twice.nut")["pictures"], 3)
        self.assertEqual(self.hashes(folder / "twice.nut"), [self.hashes(folder / "first.nut")[n] for n in (2, 2, 5)])

    def test_a_pack_is_written_where_nothing_is(self):
        paths = self.files([drawn(self.WIDTH, self.HEIGHT, 1)])
        target = paths[0].parent / "pack.nut"
        target.write_bytes(b"kept")
        with self.assertRaisesRegex(FileExistsError, "a pack is written where nothing is"):
            product_visual.pack(paths, target)
        self.assertEqual(target.read_bytes(), b"kept")
        target.unlink()
        target.symlink_to(paths[0].parent / "elsewhere.nut")  # a link that leads nowhere is something too
        with self.assertRaises(FileExistsError):
            product_visual.pack(paths, target)
        self.assertFalse((paths[0].parent / "elsewhere.nut").exists())

    def test_a_packing_that_did_not_do_its_work_says_nothing_of_the_pictures(self):
        paths = self.files([drawn(self.WIDTH, self.HEIGHT, seed) for seed in (1, 2, 3)])
        target = paths[0].parent / "pack.nut"

        def ending(error):  # the program that packs ends so
            def pieces(arguments, timeout, paths, failed=None, **options):
                raise failed("the pictures", *error) if isinstance(error, tuple) else error
                yield
            return pieces

        system = [("[out#0/nut] Error writing trailer of pack.nut: " + os.strerror(code), True)
                  for code in (errno.ENOSPC, errno.EFBIG, errno.EDQUOT, errno.ENOMEM, errno.EIO, errno.EROFS)]
        for error, kind in ((("[png] Invalid PNG signature 0x89504E470D0A1A0B", True), Unreadable),  # a decoder's word
                            (("ended with status -25 and no message", False), product_video.MediaError),  # a signal
                            (("ended with status 1 and no message", False), product_video.MediaError),
                            *((error, product_video.MediaError) for error in system),  # no room, no memory
                            (product_video.MediaError("frame-0.png was not packed within 3 seconds"), product_video.MediaError)):
            with self.subTest(error=error), mock.patch.object(product_visual, "_pieces", ending(error)):
                with self.assertRaises(product_video.MediaError) as caught:
                    product_visual.pack(paths, target)
                self.assertIs(type(caught.exception), kind)
                self.assertIn(error[0] if isinstance(error, tuple) else str(error), str(caught.exception))
                self.assertFalse(os.path.lexists(target), "something was left at the target")
        # (The program itself, held to a file smaller than its pack: the test of what it may write.)
        self.assertEqual(product_visual.pack(paths, target)["pictures"], 3)

    def test_a_first_picture_whose_header_the_machine_did_not_read_is_no_unreadable_picture(self):
        paths = self.files([drawn(self.WIDTH, self.HEIGHT, seed) for seed in (1, 2)])
        target = paths[0].parent / "pack.nut"
        for script, kind in (("kill -9 $$\n", product_video.MediaError),  # the program that reads the header: a signal
                             ("exit 1\n", product_video.MediaError),  # a failure without a word
                             ("echo 'frame-0.png: %s' >&2; exit 1\n" % os.strerror(errno.ENOMEM), product_video.MediaError),
                             ("echo 'frame-0.png: Invalid data found when processing input' >&2; exit 1\n", Unreadable)):
            tools = {**product_video.tools(), "ffprobe": program(paths[0].parent, "ffprobe", script)}
            with self.subTest(script=script):
                with self.assertRaises(product_video.MediaError) as caught:
                    product_visual.pack(paths, target, tools)
                # The program's word about the file is the picture's own; its end without one, or with the
                # system's word about its own work, says nothing of the picture.
                self.assertIs(type(caught.exception), kind)
                self.assertEqual("The first picture was not read, which says nothing of it" in str(caught.exception),
                                 kind is not Unreadable)
                self.assertFalse(os.path.lexists(target), "something was left at the target")
        # (A first picture that is not there is no program's end: the pictures' own, as it was.)
        with self.assertRaisesRegex(Unreadable, "No file to read"):
            product_visual.pack([paths[0].parent / "none.png"], target)
        self.assertEqual(product_visual.pack(paths, target)["pictures"], 2)

    def refused(self, paths, words):
        target = Path(paths[0]).parent / "refused" / "pack.nut" if paths else self.folder() / "pack.nut"
        with self.assertRaisesRegex(Unreadable, words):
            product_visual.pack(paths, target)
        self.assertFalse(os.path.lexists(target), "something was left at the target")

    def test_what_is_no_still_picture_is_refused(self):
        self.refused([], "No pictures to pack")
        folder = self.folder()
        good = self.files([drawn(self.WIDTH, self.HEIGHT, seed) for seed in (1, 2)], folder=folder)
        (folder / "notes.txt").write_text("frame-0.png\nframe-1.png\n")
        (folder / "list.m3u8").write_text("#EXTM3U\n#EXTINF:1,\n%s\n" % good[0])
        (folder / "list.ffconcat").write_text("ffconcat version 1.0\nfile '%s'\n" % good[0])
        (folder / "drawing.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="24"/>')
        for name, words in (("notes.txt", "is not a media file"), ("list.m3u8", "is not a media file"),
                            ("list.ffconcat", r"is no file that is read here: its format \(concat\)"),
                            ("drawing.svg", r"is no file that is read here: its format \(svg_pipe\)")):
            with self.subTest(first=name):
                self.refused([folder / name, good[0]], name + " " + words)
            with self.subTest(later=name):
                self.refused([good[0], folder / name], name + " is no PNG picture, as the first picture is")
        self.refused([folder / "absent.png"], "No file to read: absent.png")
        self.refused([good[0], folder / "absent.png"], "No file to read: absent.png")
        (folder / "link.png").symlink_to(good[1])
        self.refused([folder / "link.png"], "link.png is a link, not a file")
        self.refused([good[0], folder / "link.png"], "link.png is a link, not a file")
        self.refused([folder], "No file to read")
        # A picture of another format than the ones that are packed, and a film.
        self.ffmpeg("-i", good[0], folder / "picture.bmp")
        self.refused([folder / "picture.bmp"], r"picture.bmp is no still picture of a format that is packed \(png_pipe\), "
                                                "but bmp_pipe")
        self.refused([good[0], folder / "picture.bmp"], "picture.bmp is no PNG picture")
        self.ffmpeg("-framerate", "24", "-i", folder / "frame-%d.png", "-c:v", "ffv1", folder / "film.mkv")
        self.refused([folder / "film.mkv"], "film.mkv is no file that is read here: its format")
        self.refused([good[0], folder / "film.mkv"], "film.mkv is no PNG picture")

    def test_a_file_that_is_not_exactly_one_picture_is_refused(self):
        folder = self.folder()
        one, two = (written(drawn(self.WIDTH, self.HEIGHT, seed)) for seed in (1, 2))
        good = self.files([one, two], folder=folder)
        header, rest = one[:33], one[33:]
        turned = noted(">", [(0x0112, 3, 1, 6 << 16)])  # an eXIf chunk that says how the picture is turned
        for name, data, words in (
                ("two.png", one + two, "holds more than one picture: bytes follow its end"),
                ("more.png", one + b"\0", "holds more than one picture: bytes follow its end"),
                ("short.png", one[:-1], "ends before its picture does"),
                ("open.png", one[:-12], "ends before its picture does"),  # the chunk that ends a picture is not there
                ("cut.png", one[:len(one) // 2], "ends before its picture does"),
                ("twice.png", header + chunk(b"IHDR", header[16:29]) + rest, "holds more than one picture"),
                ("headless.png", SIGNATURE + rest, "does not begin with a PNG header"),
                ("moving.png", header + chunk(b"acTL", struct.pack(">II", 2, 0)) + rest, "is an animation"),
                ("frames.png", one[:-12] + chunk(b"fcTL", bytes(26)) + chunk(b"fdAT", bytes(8)) + one[-12:], "is an animation"),
                # An eXIf chunk that says more than a print resolution, or that cannot be read as saying that alone:
                # how the picture is turned, without a resolution and before one; a directory after the first, a
                # directory of the camera's own, a resolution of a type that may point at one, numbers before the
                # directory that read as a directory to a program that looks for one there; the bytes a JPEG
                # file puts before the header; a directory that ends after the chunk does; bytes that nothing in
                # the chunk names, before the directory and after the numbers; a directory that begins in the
                # header, one without an entry, one that does not end; a resolution of two values, one said twice,
                # two in falling order, one whose numbers lie behind the chunk's end or in the directory, two that
                # share their numbers; fewer bytes than a header; and such a chunk behind the picture's data, or
                # behind a chunk that says a resolution alone.
                *((name, data, "has an eXIf chunk that is not a print resolution alone, and a program may turn a picture "
                               "by what such a chunk holds")
                  for name, data in (
                      *((name, header + chunk(b"eXIf", data) + rest) for name, data in (
                          ("turned.png", turned),
                          ("turned-too.png", noted("<", [(0x0112, 3, 1, 6), (0x011A, 5, 1, 50), (0x011B, 5, 1, 58)], more=sides("<"))),
                          ("second.png", printed(">")[:46] + struct.pack(">I", 50) + printed(">")[50:]),
                          ("camera.png", noted("<", [(0x8769, 4, 1, 26)], more=noted("<", [(0x0112, 3, 1, 6)])[8:])),
                          ("pointer.png", noted(">", [(0x011A, 13, 1, 38), (0x011B, 5, 1, 38)], more=sides(">")[:8])),
                          ("decoy.png", noted(">", [(0x011A, 5, 1, 8), (0x011B, 5, 1, 16)], first=24,
                                              before=struct.pack(">HHHII", 1, 0x0112, 3, 1, 6 << 16) + bytes(2))),
                          ("jpeg.png", b"Exif\0\0" + printed(">")),
                          ("clipped.png", printed("<")[:40]),
                          ("gap.png", noted(">", [(0x011A, 5, 1, 58), (0x011B, 5, 1, 66), (0x0128, 3, 1, 2 << 16)],
                                            first=16, more=sides(">"))),
                          ("trailing.png", printed(">") + bytes(4)),
                          ("early.png", noted(">", [], first=4)),
                          ("empty.png", noted(">", [])),
                          ("endless.png", b"MM\0\x2a\0\0\0\x08\0\0"),
                          ("pair.png", noted(">", [(0x011A, 5, 2, 38), (0x011B, 5, 1, 46)], more=sides(">"))),
                          ("repeated.png", noted(">", [(0x011A, 5, 1, 38), (0x011A, 5, 1, 46)], more=sides(">"))),
                          ("falling.png", noted(">", [(0x011B, 5, 1, 38), (0x011A, 5, 1, 46)], more=sides(">"))),
                          ("beyond.png", noted(">", [(0x011A, 5, 1, 38), (0x011B, 5, 1, 47)], more=sides(">"))),
                          ("within.png", noted(">", [(0x011A, 5, 1, 10), (0x011B, 5, 1, 46)], more=sides(">"))),
                          ("shared.png", noted(">", [(0x011A, 5, 1, 38), (0x011B, 5, 1, 38)], more=sides(">")[:8])),
                          ("tiny.png", b"MM\0\x2a\0\0"))),
                      ("late.png", one[:-12] + chunk(b"eXIf", turned) + one[-12:]),
                      ("both.png", header + chunk(b"eXIf", printed(">")) + chunk(b"eXIf", turned) + rest)))):
            (folder / name).write_bytes(data)
            with self.subTest(later=name):
                self.refused([good[0], folder / name, good[1]], name + " " + words)
            with self.subTest(first=name):
                with self.assertRaises(Unreadable):
                    product_visual.pack([folder / name, good[1]], folder / "refused.nut")
                self.assertFalse((folder / "refused.nut").exists())
        # What says nothing about how a picture is shown is no reason: a text, a time, a chunk nobody knows.
        told = header + chunk(b"tEXt", b"Software\0by hand") + chunk(b"tIME", bytes(7)) + chunk(b"prVt", b"x") + rest
        (folder / "told.png").write_bytes(told)
        self.assertEqual(product_visual.pack([folder / "told.png", good[1]], folder / "told.nut")["pictures"], 2)
        self.assertEqual(self.hashes(folder / "told.nut", "-pix_fmt", "rgb24")[0], self.hashes(good[0])[0])
        # Nor is an eXIf chunk that says at what resolution the picture is printed and nothing else: with its unit
        # in either byte order, the two sides alone as Blender writes them into every frame (BLENDER: the chunk of
        # a frame of Blender 4.5), the unit alone, and such a chunk behind the picture's data. The picture is
        # packed, sample for sample.
        self.assertEqual(noted(">", [(0x011A, 5, 1, 8), (0x011B, 5, 1, 16)], first=24, before=sides(">")), BLENDER)
        for name, data in (*((name, header + chunk(b"eXIf", data) + rest) for name, data in (
                               ("printed-be.png", printed(">")), ("printed-le.png", printed("<")), ("blender.png", BLENDER),
                               ("unit.png", noted("<", [(0x0128, 3, 1, 2)])))),
                           ("printed-late.png", one[:-12] + chunk(b"eXIf", printed(">")) + one[-12:])):
            with self.subTest(packed=name):
                (folder / name).write_bytes(data)
                packed = folder / (name + ".nut")
                self.assertEqual(product_visual.pack([folder / name, good[1]], packed)["pictures"], 2)
                self.assertEqual(self.hashes(packed, "-pix_fmt", "rgb24")[0], self.hashes(good[0])[0])

    def test_pictures_of_more_than_one_size_or_pixel_format_are_refused(self):
        folder = self.folder()
        base = drawn(self.WIDTH, self.HEIGHT, 1)
        good = self.files([base, drawn(self.WIDTH, self.HEIGHT, 2)], folder=folder)
        lines = [[base[channel][y][x] for x in range(self.WIDTH) for channel in "rgb"] for y in range(self.HEIGHT)]
        others = {"wider.png": written(drawn(self.WIDTH + 8, self.HEIGHT, 1)),
                  "lower.png": written(drawn(self.WIDTH, self.HEIGHT - 8, 1)),
                  "turned.png": written(drawn(self.HEIGHT, self.WIDTH, 1)),
                  "clear.png": written(drawn(self.WIDTH, self.HEIGHT, 1, 8, "rgba")),
                  "deep.png": written(drawn(self.WIDTH, self.HEIGHT, 1, 16), 16),
                  "grey.png": written(drawn(self.WIDTH, self.HEIGHT, 1, 8, "y")),
                  "keyed.png": png(self.WIDTH, self.HEIGHT, lines, extra=chunk(b"tRNS", bytes(6)))}
        for name, data in others.items():
            (folder / name).write_bytes(data)
            with self.subTest(name):
                self.refused([good[0], good[1], folder / name], name + " is not of the size and the pixel format of "
                             "frame-0.png: pictures of one kind are packed")
                self.refused([folder / name, good[0]], "frame-0.png is not of the size and the pixel format of " + name)
        # ffmpeg itself would have packed them without a word, each scaled and converted to the first one's kind.
        mixed = good[0].read_bytes() + others["wider.png"] + others["clear.png"]
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-f", "png_pipe", "-i", "pipe:0", "-c:v",
                               "ffv1", "-pix_fmt", "bgr0", str(folder / "mixed.nut")], input=mixed, capture_output=True)
        self.assertEqual([done.returncode, done.stderr, product_visual._frames(folder / "mixed.nut", self.tools, 60)],
                         [0, b"", 3])

    def test_a_picture_that_does_not_decode_or_is_larger_than_a_picture_can_be_is_refused(self):
        folder = self.folder()
        good = self.files([drawn(self.WIDTH, self.HEIGHT, 1)], folder=folder)
        header = good[0].read_bytes()[:33]
        (folder / "broken.png").write_bytes(header + chunk(b"IDAT", b"no picture at all") + chunk(b"IEND", b""))
        self.refused([good[0], folder / "broken.png"], "The pictures from frame-0.png on cannot be packed: ")
        self.refused([folder / "broken.png"], "broken.png")
        # 40 by 24 pixels are 7,680 bytes at most, and a file of them is not megabytes.
        (folder / "heavy.png").write_bytes(header + chunk(b"tEXt", b"Comment\0" + bytes(1 << 21)) + good[0].read_bytes()[33:])
        self.refused([good[0], folder / "heavy.png"], "heavy.png is larger than a picture of 40 by 24 can be")
        with mock.patch.dict(product_visual.SAMPLES, clear=True, gray="gray"):
            self.refused(good, r"frame-0.png has a pixel format that is not packed \(rgb24\): only gray are")

    def test_what_ffmpeg_cut_the_bytes_into_is_held_to_the_files(self):
        folder = self.folder()
        one, two = (written(drawn(self.WIDTH, self.HEIGHT, seed)) for seed in (1, 2))
        good = self.files([one, two], folder=folder)
        (folder / "both.png").write_bytes(one + two)
        (folder / "more.png").write_bytes(one + b"\0\0\0\0")
        # With a reader that looks at a picture's header alone, a file of two pictures gets as far as ffmpeg,
        # which cuts it into two: the packets are then not the files, and that is seen.
        with mock.patch.dict(product_visual.PACKS, {"png_pipe": lambda data, name: (data[16:29], False)}):
            self.refused([folder / "both.png", good[1]], "are not one picture a file: ffmpeg cut the bytes of 2 files into "
                                                         "3 pictures")
            # Bytes between two pictures: ffmpeg has no picture in them, or cuts them into one of its own.
            self.refused([good[0], folder / "more.png", good[1]], "cannot be packed: |are not one picture a file")
            self.assertEqual(product_visual.pack(good, folder / "good.nut")["pictures"], 2)
        # And a pack with fewer frames than pictures is none.
        with mock.patch.object(product_visual, "_frames", return_value=1):
            self.refused(good, "1 frames were packed of 2 pictures from frame-0.png on")
        self.assertEqual(product_visual._frames(folder / "good.nut", self.tools, 60), 2)

    def test_a_picture_reaches_ffmpeg_as_bytes_on_its_input_and_never_by_its_name(self):
        folder = self.folder()
        names = ["first 'x'.png", "frame-%d.png", "concat:a.png|b.png", "-i.png", "frame\n2.png"]
        for seed, name in enumerate(names):
            (folder / name).write_bytes(written(drawn(self.WIDTH, self.HEIGHT, seed)))
        started, real = [], subprocess.Popen

        def start(arguments, **options):
            started.append((list(arguments), options))
            return real(arguments, **options)

        with mock.patch.object(product_visual.subprocess, "Popen", side_effect=start):
            answer = product_visual.pack([folder / name for name in names], folder / "pack.nut")
        self.assertEqual(answer["pictures"], 5)
        self.assertEqual(self.hashes(folder / "pack.nut", "-pix_fmt", "rgb24"),
                         [hashlib.sha256(bytes(picture[channel][y][x] for y in range(self.HEIGHT) for x in range(self.WIDTH)
                                               for channel in "rgb")).hexdigest()
                          for picture in (drawn(self.WIDTH, self.HEIGHT, seed) for seed in range(5))])
        packing = [arguments for arguments, _ in started if "ffv1" in arguments]
        self.assertEqual(len(packing), 1)
        arguments, options = next(entry for entry in started if "ffv1" in entry[0])
        told = " ".join(arguments)
        for name in names:
            self.assertNotIn(name, told)
        self.assertEqual(arguments[arguments.index("-i") + 1], "pipe:0")
        before = arguments[:arguments.index("-i")]
        self.assertEqual([before[before.index(option) + 1] for option in ("-f", "-format_whitelist", "-protocol_whitelist")],
                         ["png_pipe", "png_pipe", "pipe"])
        self.assertIn("-nostdin", arguments)  # ffmpeg takes no keys from the pictures' bytes
        self.assertEqual([argument for argument in arguments if argument.startswith("file:")],
                         ["file:" + str(folder / "pack.nut")])
        self.assertEqual([options["env"], options["cwd"], options["stdin"]],
                         [product_video.CLEAN, os.path.abspath(os.sep), subprocess.PIPE])
        # Only the first picture is shown to ffprobe, as the one file it is, to learn the kind of all.
        probing = [arguments for arguments, _ in started if arguments[0] == self.tools["ffprobe"]]
        self.assertEqual([arguments[-1] for arguments in probing],
                         ["file:" + str(folder / names[0]), "file:" + str(folder / "pack.nut")])
        self.assertEqual(probing[0][probing[0].index("-format_whitelist") + 1], ",".join(product_video.IMAGES))

    def test_the_program_that_packs_may_write_its_one_file_of_a_bounded_size_and_the_others_none(self):
        paths = self.files([drawn(self.WIDTH, self.HEIGHT, seed) for seed in range(6)])
        folder = paths[0].parent
        asked, real = [], product_visual._held

        def held(seconds, writes):
            asked.append(writes)
            return real(seconds, writes)

        with mock.patch.object(product_visual, "_held", side_effect=held):
            product_visual.pack(paths, folder / "pack.nut")
            rows = product_visual.measure(folder / "pack.nut", folder / "pack.nut")
            product_visual.evidence(folder / "pack.nut", folder / "pack.nut", [0], folder / "seen")
        self.assertEqual(len(rows), 6)
        raw = self.WIDTH * self.HEIGHT * 8
        self.assertEqual(asked, [6 * (raw + raw // 4) + (1 << 20), 0, 0])
        self.assertEqual(product_video.WRITES, 0)
        # The bound is what the system holds the program to: with a lower one the pack is not written.
        self.assertGreater((folder / "pack.nut").stat().st_size, 4000)
        # The program ends without a word then (what a full disk does to it), which says nothing of the pictures:
        # no Unreadable, and nothing is left where the pack was to stand.
        with mock.patch.object(product_visual, "_held", side_effect=lambda seconds, writes: real(seconds, 4000)), \
                self.assertRaises(product_video.MediaError) as caught:
            product_visual.pack(paths, folder / "short.nut")
        self.assertIs(type(caught.exception), product_video.MediaError)
        self.assertRegex(str(caught.exception), r"The pictures from frame-0.png on were not packed, which says nothing of "
                                                r"them: ended with status -\d+ and no message")
        self.assertFalse(os.path.lexists(folder / "short.nut"), "something was left at the target")

    def test_a_picture_that_changes_while_it_is_read_is_refused(self):
        paths = self.files([drawn(self.WIDTH, self.HEIGHT, seed) for seed in range(3)])
        real = product_video._probe

        def probe(path, *rest, **more):
            answer = real(path, *rest, **more)
            Path(path).write_bytes(written(drawn(self.WIDTH, self.HEIGHT, 9, 8, "rgba")))  # another kind, after the look
            return answer

        with mock.patch.object(product_video, "_probe", side_effect=probe):
            self.refused(paths, "frame-0.png changed while it was read")

    def test_the_size_ffprobe_reads_of_the_first_picture_is_the_size_its_header_says(self):
        paths = self.files([drawn(self.WIDTH, self.HEIGHT, seed) for seed in range(2)])
        real = product_video._probe

        def probe(path, *rest, **more):
            described, streams, chapters = real(path, *rest, **more)
            return described, [{**streams[0], "width": self.WIDTH + 8}], chapters  # an ffprobe that reads another size

        with mock.patch.object(product_video, "_probe", side_effect=probe):
            self.refused(paths, "frame-0.png does not say one size: ffprobe reads 48 by 24")


@unittest.skipIf(missing(), missing())
class MeasureTests(Pictures, unittest.TestCase):
    """The five figures of ``measure`` are the ones plain Python works out of the samples."""

    def test_a_channel_three_levels_up_reads_three_levels_and_nothing_else(self):
        for depth, step in ((8, 3), (16, 3 * LEVEL)):
            for channel in "rgb":
                with self.subTest(depth=depth, channel=channel):
                    top = (1 << depth) - 1 - step
                    base = [changed(drawn(64, 48, seed, depth), lambda _, x, y, value: min(value, top)) for seed in (1, 2)]
                    up = [changed(picture, lambda name, x, y, value: value + step * (name == channel)) for picture in base]
                    rows = product_visual.measure(self.packed(base, depth), self.packed(up, depth))
                    self.assertEqual(rows, [[3.0, 3.0, 3.0, 0.0, 0.0], [3.0, 3.0, 3.0, 0.0, 0.0]])
                    self.assertEqual(rows, expected(base, up, depth))

    def test_a_sample_of_a_film_that_drifts_within_its_bounds_reads_a_flicker_that_a_quick_command_is_not_held_to(self):
        # One block of the candidate's film goes from 2 levels above the original's to 2 below over ten frames: a
        # level at most from a frame to the next, which every bound allows. A quick command that renders the first
        # and the last frame alone reads the whole way as one step.
        steps = [2, 2, 1, 1, 0, 0, -1, -1, -2, -2]
        base = [changed(drawn(64, 48, seed), lambda _, x, y, value: min(max(value, 2), 253)) for seed in range(len(steps))]
        film = [changed(picture, lambda _, x, y, value, step=step: value + step * (x < 16 and y < 16))
                for picture, step in zip(base, steps)]
        whole = product_visual.judge(product_visual.measure(self.packed(base), self.packed(film)), product_visual.limits())
        self.assertEqual((whole["within"], whole["figures"]["flicker"]["reading"], whole["figures"]["largest_block"]["reading"]),
                         (True, 1.0, 2.0))
        sample = [0, len(steps) - 1]
        rows = product_visual.measure(self.packed([base[frame] for frame in sample]), self.packed([film[frame] for frame in sample]))
        self.assertEqual([row[4] for row in rows], [0.0, 4.0])
        quick = product_visual.judge(rows, product_visual.limits(unheld={"flicker": "probe"}))
        self.assertEqual((quick["within"], quick["worst"], quick["share"]), (True, "largest_block", 1.0))
        self.assertEqual(quick["figures"]["flicker"],
                         {"reading": 4.0, "bound": 2.0, "share": 2.0, "frames": [1], "outside": [], "unheld": "probe"})
        # The same pictures of a command that is delivered are held to the bound, as they were.
        delivered = product_visual.judge(rows, product_visual.limits())
        self.assertEqual((delivered["within"], delivered["worst"], delivered["figures"]["flicker"]["outside"]),
                         (False, "flicker", [[1, 1]]))

    def test_two_packs_of_the_same_pictures_read_nothing(self):
        for depth, channels in ((8, "rgb"), (16, "rgba"), (8, "y")):
            pictures = [drawn(48, 32, seed, depth, channels) for seed in (1, 2, 3)]
            rows = product_visual.measure(self.packed(pictures, depth), self.packed(pictures, depth))
            self.assertEqual(rows, [[0.0] * 5] * 3)

    def test_the_figures_of_noisy_pictures_are_the_ones_plain_python_works_out(self):
        for depth, channels in ((8, "rgb"), (16, "rgb"), (8, "rgba"), (16, "rgba"), (8, "y"), (16, "y"), (8, "ya"), (16, "ya")):
            with self.subTest(depth=depth, channels=channels):
                unit = 1 if depth == 8 else LEVEL
                top, chance = (1 << depth) - 1, random.Random(depth + len(channels))

                def noisy(name, x, y, value):
                    step = chance.randrange(-2 * unit, 2 * unit + 1)  # noise of two levels at most
                    if 20 <= x < 30 and 5 <= y < 20 and name in "gy":
                        step += 5 * unit  # a patch that is brighter in one channel
                    if x % 13 == 0 and y % 7 == 0:
                        step += 40 * unit  # and single pixels that are far off
                    return min(top, max(0, value + step))

                base = [drawn(64, 48, seed, depth, channels) for seed in (1, 2, 3)]
                other = [changed(picture, noisy) for picture in base]
                rows = product_visual.measure(self.packed(base, depth), self.packed(other, depth))
                wanted = expected(base, other, depth)
                self.near(rows, wanted)
                # Each figure reads something here, and each frame has its own readings.
                self.assertTrue(all(value > 0.05 for row in wanted for value in row[:4]), wanted)
                self.assertTrue(all(row[4] > 0.05 for row in wanted[1:]) and wanted[0][4] == 0.0, wanted)
                self.assertEqual(rows[0][4], 0.0)

    def test_a_picture_that_is_no_whole_blocks_is_cut_into_blocks_of_one_size(self):
        for width, height in ((50, 27), (40, 56), (17, 16), (16, 16), (31, 31), (33, 100), (31, 200), (64, 17)):
            with self.subTest(width=width, height=height):
                chance = random.Random(width)
                base = [drawn(width, height, seed) for seed in (1, 2, 3)]
                other = [changed(picture, lambda name, x, y, value: min(255, max(0, value + chance.randrange(-3, 4)
                                                                                  + 12 * (x % 11 == 0 and y % 5 == 0))))
                         for picture in base]
                rows = product_visual.measure(self.packed(base), self.packed(other))
                self.near(rows, expected(base, other))
        # 50 pixels are three blocks of 16 and two thirds: a column that is 10 levels up reads in the block it lies
        # in, and one that two blocks share reads in both by its share.
        base = [{channel: [[100] * 50 for _ in range(16)] for channel in "rgb"}]
        for column, wanted in ((3, [10 / (50 / 3), 0, 0]), (16, [10 * (2 / 3) / (50 / 3), 10 * (1 / 3) / (50 / 3), 0])):
            other = [changed(base[0], lambda name, x, y, value: value + 10 * (x == column and name == "g"))]
            rows = product_visual.measure(self.packed(base), self.packed(other))
            self.assertAlmostEqual(rows[0][0], max(wanted), delta=0.01)
            self.assertAlmostEqual(rows[0][1], sum(wanted) / 3, delta=0.01)
            self.assertAlmostEqual(rows[0][2], 10 / 50, delta=0.002)
            self.assertAlmostEqual(rows[0][3], 100 / 50, delta=0.02)

    def test_pictures_with_a_side_of_less_than_a_block_are_not_measured(self):
        folder = self.folder()
        for name, (width, height) in (("narrow", (15, 40)), ("low", (40, 15)), ("least", (16, 16))):
            (folder / (name + ".png")).write_bytes(written(drawn(width, height, 1)))
            self.ffmpeg("-f", "png_pipe", "-i", folder / (name + ".png"), "-c:v", "ffv1", "-pix_fmt", "bgr0",
                        folder / (name + ".nut"))
        for name, size in (("narrow", "15 by 40"), ("low", "40 by 15")):
            with self.assertRaisesRegex(product_video.MediaError, "The pictures of %s.nut are %s: pictures with a side of "
                                                                  "fewer than 16 pixels, one block, are not measured" % (name, size)):
                product_visual.measure(folder / (name + ".nut"), folder / (name + ".nut"))
        self.assertEqual(product_visual.measure(folder / "least.nut", folder / "least.nut"), [[0.0] * 5])

    def test_a_pixel_is_far_from_eight_levels_on(self):
        for depth, unit in ((8, 1), (16, LEVEL)):
            deep = [{channel: [[40 * unit] * 32 for _ in range(32)] for channel in "rgb"}]
            ours = self.packed(deep, depth)
            for step, count, wanted in ((8 * unit, 5, 100 * 5 / 1024), (7 * unit, 5, 0.0), (200 * unit, 32, 100 * 32 / 1024),
                                        (8 * unit - 1, 9, 0.0) if depth == 16 else (9, 1, 100 / 1024)):
                with self.subTest(depth=depth, step=step):
                    theirs = [changed(deep[0], lambda name, x, y, value: value + step * (name == "b" and y == 3 and x < count))]
                    rows = product_visual.measure(ours, self.packed(theirs, depth))
                    self.assertAlmostEqual(rows[0][3], wanted, delta=2e-4)
                    self.assertAlmostEqual(rows[0][2], step * count / 1024 / unit, delta=0.003)
                    self.near(rows, expected(deep, theirs, depth), slack=0.004)

    def test_pixels_that_are_far_in_one_channel_each_are_all_far_pixels(self):
        # Three patches of 25 by 10 pixels, apart from each other, each 100 levels off in one channel alone (up and
        # down by turns, so no block's mean moves): 750 far pixels of 51200, 1.465 percent. Counted channel by
        # channel they are 250 in each, 0.488 percent of the channel where it is greatest, which is within the bound.
        base = [{channel: [[128] * 320 for _ in range(160)] for channel in "rgb"}]
        left = {"r": 16, "g": 96, "b": 176}
        theirs = [changed(base[0], lambda name, x, y, value: value + (
            32 <= y < 42 and left[name] <= x < left[name] + 25) * (100 if (x + y) % 2 else -100))]
        rows = product_visual.measure(self.packed(base), self.packed(theirs))
        self.assertEqual(rows[0][:2] + rows[0][4:], [0.0, 0.0, 0.0])
        self.assertAlmostEqual(rows[0][2], 100 * 250 / 51200, delta=0.003)
        self.assertAlmostEqual(rows[0][3], 100 * 750 / 51200, delta=2e-4)
        self.near(rows, expected(base, theirs), slack=0.004)
        verdict = product_visual.judge(rows, product_visual.limits())
        self.assertFalse(verdict["within"])
        self.assertEqual([name for name, figure in verdict["figures"].items() if figure["outside"]], ["far_pixels"])
        self.assertAlmostEqual(verdict["share"], 2 * 100 * 750 / 51200, delta=1e-3)

    def test_a_pixel_that_is_far_in_several_channels_is_one_far_pixel(self):
        for depth, unit in ((8, 1), (16, LEVEL)):
            base = [{channel: [[40 * unit] * 32 for _ in range(32)] for channel in "rgb"}]
            # Row 3: five pixels far in red alone. Row 9: six far in green and in blue. Row 20: three far in all
            # three. Row 27: seven pixels that are 5 levels off in every channel, which is far in none.
            rows_of = {3: ("r", 5), 9: ("gb", 6), 20: ("rgb", 3)}

            def other(name, x, y, value):
                if y == 27:
                    return value + 5 * unit * (x < 7)
                channels, count = rows_of.get(y, ("", 0))
                return value + 30 * unit * (name in channels and x < count)

            theirs = [changed(base[0], other)]
            rows = product_visual.measure(self.packed(base, depth), self.packed(theirs, depth))
            # 14 pixels. Channel by channel they are 8 (red), 9 (green) and 9 (blue): 9 as the largest, 26 as the sum.
            self.assertAlmostEqual(rows[0][3], 100 * 14 / 1024, delta=2e-4, msg=depth)
            self.near(rows, expected(base, theirs, depth), slack=0.004)

    def test_a_pixel_whose_transparency_alone_is_far_is_a_far_pixel(self):
        for depth, unit in ((8, 1), (16, LEVEL)):
            base = [{channel: [[40 * unit] * 32 for _ in range(32)] for channel in "rgba"}]
            # Row 2: four pixels far in the transparency alone. Row 5: six far in the transparency and in green.
            # Row 8: five far in blue alone.
            rows_of = {2: ("a", 4), 5: ("ag", 6), 8: ("b", 5)}

            def other(name, x, y, value):
                channels, count = rows_of.get(y, ("", 0))
                return value + 30 * unit * (name in channels and x < count)

            theirs = [changed(base[0], other)]
            rows = product_visual.measure(self.packed(base, depth), self.packed(theirs, depth))
            self.assertAlmostEqual(rows[0][3], 100 * 15 / 1024, delta=2e-4, msg=depth)
            self.near(rows, expected(base, theirs, depth), slack=0.004)
        # A picture without transparency is opaque beside one that has it: nine pixels that are 20 levels clear
        # there are far, with the three whose green is far too and the two others whose red is.
        solid = [{channel: [[40] * 32 for _ in range(32)] for channel in "rgb"}]
        clear = [{"r": [[40 + 30 * (y == 6 and x < 2) for x in range(32)] for y in range(32)],
                  "g": [[40 + 30 * (y == 4 and x < 3) for x in range(32)] for y in range(32)], "b": solid[0]["b"],
                  "a": [[255 - 20 * (y == 4 and x < 9) for x in range(32)] for y in range(32)]}]
        for ours, theirs in ((solid, clear), (clear, solid)):
            rows = product_visual.measure(self.packed(ours), self.packed(theirs))
            self.assertAlmostEqual(rows[0][3], 100 * 11 / 1024, delta=2e-4)
            self.near(rows, expected(ours, theirs), slack=0.004)
        # A grey picture's one value stands for its three colours: a far pixel of it is one far pixel.
        grey = [{"y": [[40] * 32 for _ in range(32)]}]
        other = [{"y": [[40 + 30 * (y == 4 and x < 9) for x in range(32)] for y in range(32)]}]
        self.assertAlmostEqual(product_visual.measure(self.packed(grey), self.packed(other))[0][3], 100 * 9 / 1024, delta=2e-4)

    def test_each_frame_has_its_own_far_pixels(self):
        base = [{channel: [[40] * 32 for _ in range(32)] for channel in "rgb"}] * 4
        counts = [5, 0, 12, 3]  # far pixels of each frame, each frame's in another channel
        other = [changed(picture, lambda name, x, y, value: value + 30 * (name == "rgb"[number % 3] and y == 3 and x < count))
                 for number, (picture, count) in enumerate(zip(base, counts))]
        rows = product_visual.measure(self.packed(base), self.packed(other))
        self.assertEqual(len(rows), 4)
        for row, count in zip(rows, counts):
            self.assertAlmostEqual(row[3], 100 * count / 1024, delta=2e-4)
        self.near(rows, expected(base, other), slack=0.004)

    def test_a_sixteen_bit_picture_is_measured_at_its_own_depth(self):
        base = [{channel: [[30000] * 32 for _ in range(32)] for channel in "rgb"}]
        for step, wanted in ((LEVEL, 1.0), (128, 128 / LEVEL), (1, 1 / LEVEL), (2 * LEVEL + 64, 2 + 64 / LEVEL)):
            other = [changed(base[0], lambda name, x, y, value: value + step * (name == "r"))]
            rows = product_visual.measure(self.packed(base, 16), self.packed(other, 16))
            self.assertEqual(rows, [[wanted, wanted, wanted, 0.0, 0.0]])
        # The ends of the scale are the ends of the scale: black to white is 255 levels in both depths.
        for depth in (8, 16):
            top = (1 << depth) - 1
            black = [{channel: [[0] * 16 for _ in range(16)] for channel in "rgb"}]
            white = [{channel: [[top] * 16 for _ in range(16)] for channel in "rgb"}]
            self.assertEqual(product_visual.measure(self.packed(black, depth), self.packed(white, depth)),
                             [[255.0, 255.0, 255.0, 100.0, 0.0]])

    def test_an_eight_bit_picture_and_the_same_levels_at_sixteen_bits_read_nothing(self):
        for channels in ("rgb", "rgba", "y"):
            shallow = [drawn(32, 32, seed, 8, channels) for seed in (1, 2)]
            deep = [changed(picture, lambda name, x, y, value: value * LEVEL) for picture in shallow]
            rows = product_visual.measure(self.packed(shallow, 8), self.packed(deep, 16))
            self.assertEqual(rows, [[0.0] * 5] * 2, channels)
        # And what the deeper one has between two levels is read.
        shallow = [changed(drawn(32, 32, seed), lambda name, x, y, value: min(value, 250)) for seed in (1, 2)]
        deep = [changed(picture, lambda name, x, y, value: value * LEVEL + 100 * (name == "g")) for picture in shallow]
        rows = product_visual.measure(self.packed(deep, 16), self.packed(shallow, 8))
        self.assertEqual(rows, [[100 / LEVEL, 100 / LEVEL, 100 / LEVEL, 0.0, 0.0]] * 2)

    def test_a_difference_of_the_transparency_alone_is_read(self):
        for depth, unit in ((8, 1), (16, LEVEL)):
            base = [changed(drawn(32, 32, 1, depth, "rgba"), lambda name, x, y, value: min(value, 200 * unit))]
            other = [changed(base[0], lambda name, x, y, value: value + 3 * unit * (name == "a"))]
            rows = product_visual.measure(self.packed(base, depth), self.packed(other, depth))
            self.assertEqual(rows, [[3.0, 3.0, 3.0, 0.0, 0.0]], depth)
            self.assertEqual(rows, expected(base, other, depth))
        # A picture without transparency is opaque beside one that has it.
        solid = [drawn(32, 32, 1)]
        opaque = [{**solid[0], "a": [[255] * 32 for _ in range(32)]}]
        clear = [{**solid[0], "a": [[250] * 32 for _ in range(32)]}]
        self.assertEqual(product_visual.measure(self.packed(solid), self.packed(opaque)), [[0.0] * 5])
        self.assertEqual(product_visual.measure(self.packed(clear), self.packed(solid)), [[5.0, 5.0, 5.0, 0.0, 0.0]])
        self.assertEqual(expected(clear, solid), [[5.0, 5.0, 5.0, 0.0, 0.0]])

    def test_each_figure_but_the_far_pixels_is_of_the_channel_where_it_is_greatest(self):
        base = [{channel: [[100] * 32 for _ in range(32)] for channel in "rgb"}]

        def other(name, x, y, value):
            if name == "r":  # a block that is 6 levels up, two pixels of it 50 more and 50 less: the largest block
                return value + (x < 16 and y < 16) * (6 + 50 * ((x, y) == (3, 3)) - 50 * ((x, y) == (4, 3)))
            if name == "g":
                return value + 2                         # 2 levels everywhere: the largest means
            return value + 50 * (x == 20 and y == 20)    # one pixel far off

        rows = product_visual.measure(self.packed(base), self.packed([changed(base[0], other)]))
        self.assertEqual(rows[0][:3] + rows[0][4:], [6.0, 2.0, 2.0, 0.0])
        # The far pixels are counted over the pixel and not the channel: red's two and blue's one are three (this
        # test had blue's one alone before, and read the same under either rule; of the channel where it is
        # greatest it would read red's two).
        self.assertAlmostEqual(rows[0][3], 300 / 1024, delta=2e-4)
        self.assertEqual(expected(base, [changed(base[0], other)]), [[6.0, 2.0, 2.0, 300 / 1024, 0.0]])

    def test_flicker_is_the_change_of_a_block_s_signed_difference_from_one_frame_to_the_next(self):
        base = [{channel: [[100] * 32 for _ in range(16)] for channel in "rgb"}] * 5
        # The left block's green: 2 up, 2 up, 2 down, as the reference, 3 down. The absolute difference of the
        # second and the third frame is the same, and the block went from 2 above to 2 below: 4 levels of flicker.
        steps = [2, 2, -2, 0, -3]
        other = [changed(picture, lambda name, x, y, value: value + step * (name == "g" and x < 16))
                 for picture, step in zip(base, steps)]
        rows = product_visual.measure(self.packed(base), self.packed(other))
        self.assertEqual([row[4] for row in rows], [0.0, 0.0, 4.0, 2.0, 3.0])
        self.assertEqual([row[0] for row in rows], [2.0, 2.0, 2.0, 0.0, 3.0])
        self.assertEqual(rows, expected(base, other))
        # A difference that stands still is no flicker, however large; one that moves to the next block is.
        still = [changed(picture, lambda name, x, y, value: value + 9 * (x < 16)) for picture in base]
        self.assertEqual([row[4] for row in product_visual.measure(self.packed(base), self.packed(still))], [0.0] * 5)
        moving = [changed(picture, lambda name, x, y, value: value + 9 * ((x < 16) == (number % 2 == 0)))
                  for number, picture in enumerate(base)]
        self.assertEqual([row[4] for row in product_visual.measure(self.packed(base), self.packed(moving))],
                         [0.0, 9.0, 9.0, 9.0, 9.0])

    def test_one_row_for_each_frame_both_sides_have_and_pictures_of_two_sizes_are_refused(self):
        pictures = [drawn(32, 32, seed) for seed in range(5)]
        long, short = self.packed(pictures), self.packed(pictures[:3])
        self.assertEqual([len(product_visual.measure(long, short)), len(product_visual.measure(short, long))], [3, 3])
        self.assertEqual(product_visual.measure(long, short), [[0.0] * 5] * 3)
        wide = self.packed([drawn(48, 32, 1)])
        for call in (lambda: product_visual.measure(long, wide), lambda: product_visual.evidence(long, wide, [0], self.top / "no"),
                     lambda: product_visual.similarity(long, wide)):
            with self.assertRaisesRegex(product_video.MediaError, r"The pictures of pack.nut \(32x32\) and pack.nut "
                                                                  r"\(48x32\) are not one size"):
                call()
        with self.assertRaisesRegex(product_video.MediaError, "No file to read"):
            product_visual.measure(long, self.top / "absent.nut")
        with mock.patch.object(product_video, "MAX_UNITS", 4), \
                self.assertRaisesRegex(product_video.MediaError, "more than 4 frames: more than is measured"):
            product_visual.measure(long, long)

    def test_a_film_is_measured_against_a_pack_and_against_a_film(self):
        pictures = [drawn(64, 48, seed) for seed in range(4)]
        paths = self.files(pictures)
        folder = paths[0].parent
        product_visual.pack(paths, folder / "pack.nut")
        # A film that holds the pictures' own values, and one that an encoder made of them with a loss.
        self.ffmpeg("-framerate", "24", "-i", folder / "frame-%d.png", "-c:v", "ffv1", "-pix_fmt", "bgr0", folder / "same.mkv")
        self.ffmpeg("-framerate", "24", "-i", folder / "frame-%d.png", "-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p",
                    folder / "film.mkv")
        self.assertEqual(product_visual.measure(folder / "pack.nut", folder / "same.mkv"), [[0.0] * 5] * 4)
        rows = product_visual.measure(folder / "pack.nut", folder / "film.mkv")
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(0.1 < row[2] < 12 and row[0] < 12 for row in rows), rows)
        self.assertEqual(product_visual.measure(folder / "film.mkv", folder / "film.mkv"), [[0.0] * 5] * 4)
        # A single picture is a file of one frame.
        self.assertEqual(product_visual.measure(paths[0], paths[0]), [[0.0] * 5])
        # Two pictures with noise of their own in every channel: 58 percent of the pixels are far in one channel
        # or another, where the channel with the most has 26 percent (what this read before far pixels were
        # counted over the pixel).
        both = product_visual.measure(paths[0], paths[1])
        self.near(both, expected(pictures[:1], pictures[1:2]))
        self.assertGreater(both[0][3], 50)


@unittest.skipIf(missing(), missing())
class EvidenceTests(Pictures, unittest.TestCase):
    """The three pictures a person looks at: each side's frame and their difference, as 8-bit RGB."""

    @staticmethod
    def read(path):
        """(width, height, depth, colour type, {channel: rows}) of a PNG file as ``evidence`` writes one."""
        data, place, packed = Path(path).read_bytes(), 8, b""
        while place < len(data):
            size, kind = struct.unpack_from(">I4s", data, place)
            if kind == b"IHDR":
                width, height, depth, colour, _, _, laced = struct.unpack_from(">IIBBBBB", data, place + 8)
            packed += data[place + 8:place + 8 + size] if kind == b"IDAT" else b""
            place += 12 + size
        lines = zlib.decompress(packed)
        rows = [lines[y * (3 * width + 1) + 1:(y + 1) * (3 * width + 1)] for y in range(height)]
        return width, height, depth, colour + laced, {channel: [list(row[offset::3]) for row in rows]
                                                     for offset, channel in enumerate("rgb")}

    def test_each_frame_is_three_pictures_of_eight_bit_rgb_with_the_difference_made_bright(self):
        base = [drawn(40, 24, seed) for seed in range(4)]
        other = [changed(picture, lambda name, x, y, value: min(255, value + (x + y) % 5 * (name != "b") + 30 * (x == 7)))
                 for picture in base]
        ours, theirs, folder = self.packed(base), self.packed(other), self.folder() / "seen" / "here"
        names = product_visual.evidence(ours, theirs, [3, 1], folder)
        self.assertEqual(names, ["frame-3-original.png", "frame-3-candidate.png", "frame-3-difference.png",
                                 "frame-1-original.png", "frame-1-candidate.png", "frame-1-difference.png"])
        self.assertEqual(sorted(os.listdir(folder)), sorted(names))
        for frame in (3, 1):
            for kind, pictures in (("original", base), ("candidate", other)):
                width, height, depth, colour, shown = self.read(folder / ("frame-%d-%s.png" % (frame, kind)))
                self.assertEqual([width, height, depth, colour, shown], [40, 24, 8, 2, pictures[frame]])
            shown = self.read(folder / ("frame-%d-difference.png" % frame))
            self.assertEqual(shown[:4], (40, 24, 8, 2))
            self.assertEqual(shown[4], {channel: [[min(255, GAIN * abs(b - a)) for a, b in zip(row, line)]
                                                  for row, line in zip(base[frame][channel], other[frame][channel])]
                                        for channel in "rgb"})
            self.assertEqual(shown[4]["b"][0][7], 255)  # a far colour is at its brightest
        # ffmpeg reads them as the pictures they are.
        self.assertEqual(product_video._probe(folder / names[2], self.tools, 60, product_video.IMAGES)[1][0]["pix_fmt"], "rgb24")
        self.assertEqual(product_visual.evidence(ours, theirs, [], folder / "none"), [])
        self.assertEqual(product_visual.evidence(ours, theirs, [2, 2], folder), ["frame-2-%s.png" % kind for kind in
                                                                                 ("original", "candidate", "difference")])

    def test_sixteen_bit_pictures_and_transparency_are_shown_as_eight_bit_rgb(self):
        base = [drawn(32, 16, 1, 16, "rgba")]
        other = [changed(base[0], lambda name, x, y, value: min(65535, value + 128 * (name == "r") + 5 * LEVEL * (name == "a" and x < 4)))]
        folder = self.folder()
        names = product_visual.evidence(self.packed(base, 16), self.packed(other, 16), [0], folder)
        for name, picture in zip(names, (base[0], other[0])):
            width, height, depth, colour, shown = self.read(folder / name)
            self.assertEqual([width, height, depth, colour], [32, 16, 8, 2])
            self.assertEqual(shown, {channel: [[(value + LEVEL // 2) // LEVEL for value in row] for row in picture[channel]]
                                     for channel in "rgb"})  # the nearest level
        shown = self.read(folder / names[2])[4]
        # Half a level of red is half the gain; where the transparency differs, that shows in all three colours.
        self.assertEqual(shown["r"][0][8], round(128 * GAIN / LEVEL))
        self.assertEqual([shown[channel][0][8] for channel in "gb"], [0, 0])
        self.assertEqual([shown[channel][0][2] for channel in "rgb"], [5 * GAIN] * 3)
        self.assertLessEqual(max(os.path.getsize(folder / name) for name in names), 3 * 32 * 16 + 200)

    def test_a_frame_that_is_not_there_and_a_number_that_is_none_are_refused(self):
        pictures = [drawn(32, 16, seed) for seed in range(3)]
        pack, folder = self.packed(pictures), self.folder()
        with self.assertRaisesRegex(product_video.MediaError, "pack.nut and pack.nut do not both have frame 3"):
            product_visual.evidence(pack, pack, [1, 3], folder)
        for frames in ([-1], [1.0], [True], ["1"], [None]):
            with self.subTest(frames=frames), self.assertRaisesRegex(ValueError, "a whole number from 0"):
                product_visual.evidence(pack, pack, frames, folder)


@unittest.skipIf(missing(), missing())
class SimilarityTests(Pictures, unittest.TestCase):
    """Two common measures beside a comparison."""

    def test_the_same_pictures_are_one_and_changed_ones_less(self):
        base = [drawn(64, 48, seed) for seed in range(3)]
        other = [changed(picture, lambda name, x, y, value: min(255, value + (x * y) % 9)) for picture in base]
        ours, theirs = self.packed(base), self.packed(other)
        same, apart = product_visual.similarity(ours, ours), product_visual.similarity(ours, theirs)
        self.assertEqual([same["ssim"], sorted(same)], [1.0, ["ssim", "vmaf"]])
        self.assertTrue(0.5 < apart["ssim"] < 1.0, apart)
        filters = subprocess.run([self.tools["ffmpeg"], "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        if " libvmaf " in filters:
            self.assertTrue(0 <= apart["vmaf"] <= 100 and same["vmaf"] > apart["vmaf"], [same, apart])
        else:
            self.assertEqual([same["vmaf"], apart["vmaf"]], [None, None])  # this ffmpeg has no libvmaf
        # The mean of the frames both have: a frame's own figure is what ffmpeg's filter prints for it.
        frames = [product_visual.similarity(self.packed(base[n:n + 1]), self.packed(other[n:n + 1]))["ssim"] for n in range(3)]
        self.assertAlmostEqual(apart["ssim"], sum(frames) / 3, places=6)
        self.assertEqual(product_visual.similarity(ours, self.packed(base[:1]))["ssim"], 1.0)

    def test_vmaf_is_asked_of_an_ffmpeg_that_lists_it(self):
        pack = self.packed([drawn(32, 32, 1)])
        # A stand-in that answers as an ffmpeg with libvmaf does, where it is asked as the filter wants it: the
        # film that is judged first, the figures as a document on its output.
        script = ('case "$*" in\n'
                  '  *-filters*) echo " ... libvmaf           VV->V      Calculate the VMAF between two video streams.";;\n'
                  '  *"[candidate][reference]libvmaf=shortest=1:log_fmt=json:log_path=/dev/stdout"*)\n'
                  '    echo \'{"frames": [], "pooled_metrics": {"vmaf": {"min": 80.0, "mean": 87.5}}}\';;\n'
                  '  *ssim*) printf "frame:0    pts:0\\nlavfi.ssim.All=0.750000\\nframe:1    pts:1\\nlavfi.ssim.All=0.250000\\n";;\n'
                  'esac\n')
        with tempfile.TemporaryDirectory() as directory:
            stand_in = {**self.tools, "ffmpeg": program(directory, "ffmpeg", script), "build": "with-libvmaf"}
            self.assertEqual(product_visual.similarity(pack, pack, stand_in), {"ssim": 0.5, "vmaf": 87.5})
            silent = {**self.tools, "ffmpeg": program(directory, "other", script.replace("pooled_metrics", "pooled")),
                      "build": "with-another-libvmaf"}
            with self.assertRaisesRegex(product_video.MediaError, "libvmaf did not tell its mean"):
                product_visual.similarity(pack, pack, silent)
            # An ffmpeg that names a frame and no figure of it, and one that names no frame.
            for name, printed in (("blank", 'printf "frame:0    pts:0\\n"'), ("mute", "true")):
                blank = {**self.tools, "ffmpeg": program(directory, name, printed + "\n"), "build": name}
                with self.assertRaisesRegex(product_video.MediaError, "pack.nut against pack.nut: ffmpeg measured no frame, "
                                                                      "or one without its figure"):
                    product_visual.similarity(pack, pack, blank)


class ProgramTests(unittest.TestCase):
    """How a program is started and read: as product_video does it, with an input and one file to write."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.top = Path(self.directory.name)

    def run_script(self, script, **options):
        return list(product_visual._pieces([program(self.top, "tool", script), *options.pop("arguments", ())], 30,
                                           [self.top / "film.nut"], **options))

    def test_a_program_gets_nothing_of_the_caller_s_environment_and_what_it_is_fed(self):
        with mock.patch.dict(os.environ, {"SECRET_OF_THE_CALLER": "1"}):
            lines = self.run_script("pwd; env; cat\n", feed=[b"first\n", b"second\n"])
        self.assertEqual(lines[0], os.path.abspath(os.sep) + "\n")
        self.assertEqual(lines[-2:], ["first\n", "second\n"])
        told = "".join(lines)
        self.assertNotIn("SECRET_OF_THE_CALLER", told)
        self.assertIn("LC_ALL=C\n", lines)
        # Without a feed it has no input at all: a program that reads it to its end has ended.
        self.assertEqual(self.run_script("exec cat\n"), [])

    def test_pieces_are_of_the_size_asked_and_a_rest_is_dropped(self):
        self.assertEqual(self.run_script("printf 'abcdefgh'\n", size=3), [b"abc", b"def"])
        self.assertEqual(self.run_script("cat\n", size=4, feed=[b"0123", b"4567", b"89"]), [b"0123", b"4567"])
        self.assertEqual(self.run_script("cat\n", size=1 << 16, feed=[bytes(1 << 20)]), [bytes(1 << 16)] * 16)

    def test_the_first_message_a_failure_and_a_run_that_takes_too_long_are_errors(self):
        with self.assertRaisesRegex(product_video.MediaError, "film.nut does not decode without an error: it went wrong"):
            self.run_script("echo one; echo 'it went wrong' >&2; exec sleep 30\n")
        with self.assertRaisesRegex(product_video.MediaError, "ended with status 3 and no message"):
            self.run_script("exit 3\n")
        with self.assertRaisesRegex(product_video.MediaError, "film.nut does not decode without an error: a warning"):
            self.run_script("echo 'a warning' >&2\n")  # a message is an error, whatever the status
        with self.assertRaisesRegex(Unreadable, "film.nut: no luck"):
            self.run_script("exit 3\n", failed=lambda name, message, said: Unreadable("%s: no luck" % name))
        # What makes the error is told whether the program wrote a message at all: one that ended without a word
        # says nothing of what it was given.
        for script, said in (("exit 3\n", False), ("echo 'a word' >&2; exit 3\n", True), ("echo 'a word' >&2\n", True)):
            with self.subTest(script=script), self.assertRaisesRegex(Unreadable, "wrote a message: %s" % said):
                self.run_script(script, failed=lambda name, message, said: Unreadable("wrote a message: %s" % said))
        with self.assertRaisesRegex(product_video.MediaError, "film.nut was not packed within 0.3 seconds"):
            list(product_visual._pieces([program(self.top, "slow", "exec sleep 30\n")], 0.3, [self.top / "film.nut"],
                                        doing="packed"))
        with self.assertRaises(product_video.ToolMissing):
            list(product_visual._pieces([str(self.top / "absent")], 30, []))

    def test_an_error_of_what_is_fed_ends_the_program_and_is_the_error(self):
        def feed():
            yield b"one\n"
            raise Unreadable("the second picture is none")

        started = time.monotonic()
        with self.assertRaisesRegex(Unreadable, "the second picture is none"):
            self.run_script("cat; exec sleep 30\n", feed=feed())
        self.assertLess(time.monotonic() - started, 15)  # the program was ended, not waited for
        # A program that ends before it has read everything is its own error, not a broken pipe.
        with self.assertRaisesRegex(product_video.MediaError, "ended with status 4"):
            self.run_script("exit 4\n", feed=(bytes(1 << 16) for _ in range(64)))

    def test_a_program_writes_into_a_file_no_more_than_it_may(self):
        script = 'head -c 5000 /dev/zero > "$1" && echo done\n'
        with self.assertRaises(product_video.MediaError):
            self.run_script(script, arguments=[str(self.top / "none")])  # no file may be written: product_video's rule
        with self.assertRaises(product_video.MediaError):
            self.run_script(script, arguments=[str(self.top / "short")], writes=4999)
        self.assertEqual(self.run_script(script, arguments=[str(self.top / "whole")], writes=5000), ["done\n"])
        self.assertEqual([(self.top / "whole").stat().st_size, (self.top / "none").stat().st_size], [5000, 0])


@unittest.skipIf(missing(), missing())
class CommandTests(Pictures, unittest.TestCase):
    """``nanolize product-measure``: two renders' pictures, or two films, held to the fixed bounds."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.base = [drawn(64, 48, seed) for seed in range(12)]
        cls.sets = {"original": cls.base,
                    # One block of the twelve one level up in every frame: within every bound.
                    "near": [changed(picture, lambda name, x, y, value: value + (x < 16 and y < 16))
                             for picture in cls.base],
                    # That block five levels up in frames 4 to 6.
                    "far": [changed(picture, lambda name, x, y, value: value + 5 * (4 <= number <= 6 and x < 16 and y < 16))
                            for number, picture in enumerate(cls.base)]}
        for name, pictures in cls.sets.items():
            (cls.top / name).mkdir()
            for number, picture in enumerate(pictures):
                (cls.top / name / ("frame-%d.png" % number)).write_bytes(written(picture))
        (cls.top / "original" / "notes.txt").write_text("twelve frames\n")  # what is no picture is not one

    def command(self, *arguments):
        """A command in this process: (exit status, what it printed, what it wrote as errors)."""
        printed, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors):
            code = cli.main([*map(str, arguments)])
        return code, printed.getvalue(), errors.getvalue()

    def test_pictures_within_the_bounds_end_with_0_and_pictures_outside_with_1(self):
        original, near, far = (self.top / name for name in ("original", "near", "far"))
        code, printed, errors = self.command("product-measure", original, original)
        self.assertEqual([code, errors], [0, ""])
        self.assertEqual(printed.splitlines(), [
            "within the bounds: the 12 pictures of %s and of %s are the same in every figure" % (original, original)])
        code, printed, errors = self.command("product-measure", original, near)
        self.assertEqual([code, errors], [0, ""])
        self.assertEqual(printed.splitlines(), [
            "within the bounds: the 12 pictures of %s are no farther from those of %s than version 1 allows; the most "
            "is 0.50 of a bound (largest_block)" % (near, original),
            "- largest_block: 1 at frame 0 (bound 2)", "- mean_block: 0.08333 at frame 0 (bound 0.5)",
            "- mean_pixel: 0.08333 at frame 0 (bound 1)", "- far_pixels: 0 (bound 0.5)", "- flicker: 0 (bound 2)"])
        code, printed, errors = self.command("product-measure", original, far)
        self.assertEqual([code, errors], [1, ""])
        self.assertEqual(printed.splitlines(), [
            "outside the bounds: the 12 pictures of %s are farther from those of %s than version 1 allows; the most "
            "is 2.50 of a bound (largest_block)" % (far, original),
            "- largest_block: 5 at frame 4 (bound 2), above it at frames 4-6",
            "- mean_block: 0.4167 at frame 4 (bound 0.5)", "- mean_pixel: 0.4167 at frame 4 (bound 1)",
            "- far_pixels: 0 (bound 0.5)", "- flicker: 5 at frame 4 (bound 2), above it at frames 4, 7"])

    def test_json_holds_the_verdict_and_what_each_side_is(self):
        original, far = self.top / "original", self.top / "far"
        code, printed, errors = self.command("product-measure", original, far, "--json")
        self.assertEqual([code, errors], [1, ""])
        answer = json.loads(printed)
        packs = [self.packed(self.sets[name]) for name in ("original", "far")]
        self.assertEqual(answer, {"schema_version": 1, "operation": "product_measure",
                                  **product_visual.judge(product_visual.measure(*packs), product_visual.limits()),
                                  "reference": {"path": str(original), "pictures": 12, "picture": "64x48", "pix_fmt": "rgb24"},
                                  "candidate": {"path": str(far), "pictures": 12, "picture": "64x48", "pix_fmt": "rgb24"}})
        self.assertEqual([answer["within"], answer["bounds"], answer["pictures"], answer["worst"],
                          answer["figures"]["largest_block"]["outside"]], [False, 1, 12, "largest_block", [[4, 6]]])
        self.assertEqual(answer, product_visual.report(original, far))

    def test_a_side_is_a_directory_of_pictures_in_their_natural_order_or_a_film(self):
        original = self.top / "original"
        self.ffmpeg("-framerate", "24", "-i", original / "frame-%d.png", "-c:v", "ffv1", "-pix_fmt", "bgr0",
                    self.top / "film.mkv")
        # The film holds the frames in their order: the directory's pictures are read in that order too, not as
        # text orders their names (frame-10 before frame-2).
        answer = product_visual.report(original, self.top / "film.mkv")
        self.assertEqual([answer["within"], answer["share"], answer["pictures"], answer["candidate"]],
                         [True, 0.0, 12, {"path": str(self.top / "film.mkv")}])
        self.assertEqual(self.command("product-measure", self.top / "film.mkv", self.top / "film.mkv")[0], 0)
        self.assertEqual(self.command("product-measure", self.top / "film.mkv", original)[1].splitlines(), [
            "within the bounds: the 12 pictures of %s and of %s are the same in every figure" % (self.top / "film.mkv", original)])
        # A side with more pictures: the ones both have are measured, and the answer says how many each has.
        (self.top / "short").mkdir()
        for number in range(5):
            (self.top / "short" / ("frame-%d.png" % number)).write_bytes((original / ("frame-%d.png" % number)).read_bytes())
        (self.top / "short" / "frame-5.png").symlink_to(original / "frame-5.png")  # a link is none of a directory's pictures
        code, printed, _ = self.command("product-measure", original, self.top / "short")
        self.assertEqual([code, printed.splitlines()], [1, [
            "different: %s has 12 pictures and %s has 5; the first 5 of each were measured and are within the bounds"
            % (original, self.top / "short"),
            "- largest_block: 0 (bound 2)", "- mean_block: 0 (bound 0.5)", "- mean_pixel: 0 (bound 1)",
            "- far_pixels: 0 (bound 0.5)", "- flicker: 0 (bound 2)"]])
        self.assertEqual([product_visual.report(original, self.top / "short")[key] for key in ("within", "pictures")],
                         [True, 5])

    def test_what_cannot_be_measured_ends_with_2_and_a_sentence(self):
        original = self.top / "original"
        (self.top / "empty").mkdir()
        (self.top / "wide").mkdir()
        (self.top / "wide" / "frame-0.png").write_bytes(written(drawn(80, 48, 1)))
        (self.top / "mixed").mkdir()
        (self.top / "mixed" / "frame-0.png").write_bytes(written(drawn(64, 48, 1)))
        (self.top / "mixed" / "frame-1.png").write_bytes(written(drawn(64, 48, 1, 8, "rgba")))
        for sides, words in (((original, self.top / "empty"), r"empty holds no pictures that are packed \(PNG files\)"),
                             ((original, self.top / "absent"), "No file to read: absent"),
                             ((original / "notes.txt", original), "notes.txt is not a media file"),
                             ((original, self.top / "wide"), "are not one size"),
                             ((self.top / "mixed", original), "frame-1.png is not of the size and the pixel format of "
                                                              "frame-0.png")):
            with self.subTest(words):
                code, printed, errors = self.command("product-measure", *sides)
                self.assertEqual([code, printed], [2, ""])
                self.assertRegex(errors, r"\Ananolize: .*" + words)
                self.assertNotIn("Traceback", errors)
                code, printed, errors = self.command("product-measure", *sides, "--json")
                self.assertEqual([code, errors], [2, ""])
                answer = json.loads(printed)
                self.assertRegex(answer["message"], words)
                self.assertIn(answer["error"], ("MediaError", "Unreadable"))

    def test_the_command_runs_as_a_program_and_is_listed(self):
        done = subprocess.run([sys.executable, "-m", "nanolize", "product-measure", str(self.top / "original"),
                               str(self.top / "far")], capture_output=True, text=True, timeout=120)
        self.assertEqual([done.returncode, done.stderr], [1, ""])
        self.assertIn("- largest_block: 5 at frame 4 (bound 2), above it at frames 4-6", done.stdout)
        listed = subprocess.run([sys.executable, "-m", "nanolize", "--help"], capture_output=True, text=True, timeout=120)
        self.assertIn("product-measure", listed.stdout)
        guide = (Path(__file__).resolve().parents[1] / "docs" / "product-mode.md").read_text(encoding="utf-8")
        self.assertIn("    nanolize product-measure REFERENCE CANDIDATE [--json]\n", guide)


if __name__ == "__main__":
    unittest.main()
