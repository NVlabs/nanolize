# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A tolerance for a film whose original does not render the same twice (nanolize.product_tolerance).

The sample film is made noisy (tests/product_sample.noisy): every render of scene B has its own
noise of one level a pixel, or the score's second half its own phase. Three renders of that
original make the envelope. An honest fourth render and an equivalent rewrite of a formula are
within it; a channel one level brighter, a small shift of the pattern, a spot that is far off and a
louder or retuned tone are outside; and what every render of the original has the same (scene A,
the score's first second) must be the same in a candidate, whatever its noise.

Every render has a seed, so the verdicts are the same in every run: the originals are the seeds 1,
2 and 3, candidates have others. The further classes hold what a review of the first rule found
(W/review/video2 of the feature's record): a patch one block wide, lines of a pixel, a click in the
sound, chance of high contrast, pictures of more than 8 bits, and twenty honest renders at three sizes.
"""
import copy
import json
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from nanolize import product_tolerance, product_video

import product_sample

WIDTH = 384  # the picture the constants were measured at: 24 by 12 blocks
SCENE, SCORE, RENDER = "src/scene_b.c", "tools/score.py", "render.sh"
ROW = "      fwrite(row, 1, 3 * w, stdout);"
NO_NOISE = (SCENE, "static double jitter(void) { return (rand() % 3 - 1) / 255.0; }",
            "static double jitter(void) { return 0.0; }")


def drawn(code):
    """An edit of scene B that runs ``code`` on each row of pixels before it is written."""
    return (SCENE, ROW, code + "\n" + ROW)


def patch(side, levels):
    """A square of ``side`` pixels, ``levels`` brighter in every channel, at a third of the picture."""
    return drawn("      if (y >= h / 3 && y < h / 3 + %d) for (int x = 3 * (w / 3); x < 3 * (w / 3 + %d); x++) "
                 "{ int c = row[x] + (%d); row[x] = c > 255 ? 255 : c < 0 ? 0 : c; }" % (side, side, levels))


def stripes(levels):
    """Every second line ``levels`` up and the others down: a pair of lines keeps its mean."""
    return [(SCENE, "#include <time.h>\n", "#include <time.h>\n\nstatic unsigned char st(unsigned char c, int y) { int a = %d; "
             "if (c < a) a = c; if (c > 255 - a) a = 255 - c; return (y & 1) ? c + a : c - a; }\n" % levels),
            drawn("      for (int x = 0; x < 3 * w; x++) row[x] = st(row[x], y);")]


def particles(count, logo):
    """No noise of a level: ``count`` white dots of 3 by 3 pixels at places drawn anew for every frame, and a white
    square of ``logo`` pixels at a fixed place, the film's own."""
    return [NO_NOISE,
            (SCENE, "    double t = f / FPS;\n", "    double t = f / FPS;\n    int px[%d], py[%d];\n    for (int i = 0; i < %d; i++) "
             "{ px[i] = rand() %% w; py[i] = rand() %% h; }\n" % (count + 1, count + 1, count)),
            drawn("      for (int i = 0; i < %d; i++) if (y >= py[i] - 1 && y <= py[i] + 1) for (int x = px[i] - 1; x <= px[i] + 1; x++) "
                  "if (x >= 0 && x < w) row[3 * x] = row[3 * x + 1] = row[3 * x + 2] = 255;\n"
                  "      if (y >= h / 8 && y < h / 8 + %d) for (int x = w / 8; x < w / 8 + %d; x++) "
                  "row[3 * x] = row[3 * x + 1] = row[3 * x + 2] = 255;" % (count, logo, logo))]


def scored(code):
    """Edits of the score: a chance of its own for each render (JITTER_SEED) and ``code`` before a sample is packed."""
    pack = '    return struct.pack("<hh", int(left * 32767), int(right * 32767))'
    return [(SCORE, "import math\n", "import math\nimport os\nimport random\n"),
            (SCORE, "RATE, SECONDS = 48000, 2\n", 'RATE, SECONDS = 48000, 2\nrandom.seed(os.environ.get("JITTER_SEED"))\n'),
            (SCORE, pack, code + "\n" + pack)]


HISS = "    left += random.gauss(0, 0.01)\n    right += random.gauss(0, 0.01)"


class Renders:
    """Three renders of a noisy original and their envelope, made once for a class of tests."""
    picture, score, width = True, False, None
    base = ()  # edits every film of the class has: what makes the original of the class

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        cls.tools = product_video.tools()
        cls.originals = [cls.film("original", seed) for seed in (1, 2, 3)]
        cls.envelope = product_tolerance.envelope(cls.originals)
        cls.envelope_of_two = product_tolerance.envelope(cls.originals[:2])

    @classmethod
    def film(cls, name, seed, *edits, base=None):
        """A render with ``seed`` of the noisy original, or of that original with ``edits`` (each a
        file, the text that is there once, and the text in its place); ``base``: other edits than
        the class's own under them."""
        tree, kept = cls.top / name, cls.top / "films" / ("%s-%d.mp4" % (name, seed))
        if not tree.exists():
            product_sample.project(tree, commit=False)
            product_sample.noisy(tree, picture=cls.picture, score=cls.score)
            for edit in (*(cls.base if base is None else base), *edits):
                product_sample.edit(tree, *edit)
        return kept if kept.is_file() else product_sample.render(tree, width=cls.width, seed=seed, keep=kept)

    def judge(self, film, **changed):
        return product_tolerance.judge({**self.envelope, **changed}, self.originals, film)

    def honest(self, seeds, **changed):
        """The verdicts of renders of the original itself with other seeds, four judged at a time."""
        films = [self.film("original", seed) for seed in seeds]
        with ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(lambda film: self.judge(film, **changed), films))

    def own(self, frame, column, whole=False):
        """The originals' own figure a frame is held to: the largest of a column of the envelope's rows among the
        frames within REACH of it, or among all of them."""
        rows = self.envelope["video"]["frames"]
        near = rows if whole else rows[max(0, frame - product_tolerance.REACH):frame + product_tolerance.REACH + 1]
        return max(row[column] for row in near)

    def ffmpeg(self, *arguments):
        done = subprocess.run([self.tools["ffmpeg"], "-nostdin", "-v", "error", "-y", *map(str, arguments)],
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class PictureToleranceTests(Renders, unittest.TestCase):
    width = WIDTH

    def test_the_originals_differ_in_scene_b_alone_and_the_envelope_says_how_far(self):
        first, second = (product_video.fingerprint(film) for film in self.originals[:2])
        report = product_video.compare(first, second)
        self.assertEqual([report["equal"], report["structure"], report["streams"][0]["differs"],
                          report["streams"][1]["differs"]], [False, [], [[24, 47]], []])
        envelope = self.envelope
        self.assertEqual({key: envelope[key] for key in ("schema", "kind", "decoder", "renders", "block", "factor", "step",
                                                         "reach", "small", "window", "sound_reach", "quiet", "crest")},
                         {"schema": 2, "kind": "video-tolerance", "decoder": first["decoder"], "renders": 3,
                          "block": 16, "factor": 1.5, "step": 16, "reach": 8, "small": 256, "window": 1024,
                          "sound_reach": 4, "quiet": 0.001, "crest": 4})
        self.assertEqual([product_tolerance.RENDERS, product_tolerance.BLOCK, product_tolerance.FACTOR], [3, 16, 1.5])
        self.assertEqual([reference["digest"] for reference in envelope["references"][:2]],
                         [first["digest"], second["digest"]])
        self.assertEqual([envelope["container"], envelope["streams"][0]["units"]], [first["container"], 48])
        self.assertNotIn("sha256", envelope["streams"][0])
        # Scene A's frames and every audio packet are the same in the three renders: they keep their hash.
        self.assertEqual(envelope["units"]["0"][:24], first["units"]["0"][:24])
        self.assertEqual(envelope["units"]["0"][24:], [unit[:2] + [None] for unit in first["units"]["0"][24:]])
        self.assertEqual(envelope["units"]["1"], first["units"]["1"])
        self.assertIsNone(envelope["audio"])
        frames = envelope["video"]["frames"]
        self.assertEqual([envelope["video"]["stream"], envelope["video"]["depth"], envelope["video"]["blocks"], len(frames),
                          frames[:24]], [0, 8, 24 * 12, 48, [[0.0, 0.0, 0.0, 0]] * 24])
        # The noise is a level a pixel: steps of several levels after the encoder, a fraction of one in the mean over
        # the blocks' means, more in the block that is farthest off, about a level in the mean of the pixels.
        self.assertTrue(all(0 < mean < 1 and mean < block < 4 and 0.3 < pixels < 2 and 2 <= step <= 40
                            for mean, block, pixels, step in frames[24:]), frames[24:])
        # The first line of a result gives the largest BLOCK: how far one block's mean lies from another render's.
        self.assertEqual(envelope["largest"], {"mean": max(row[1] for row in frames), "rms": 0.0, "peak": 0.0,
                                               "step": max(row[3] for row in frames)})
        # Each frame's figures are the largest between two of the renders: three renders are never closer than two.
        pair = self.envelope_of_two["video"]["frames"]
        self.assertEqual(pair[:24], [[0.0, 0.0, 0.0, 0]] * 24)
        self.assertTrue(all(all(more >= less > 0 for more, less in zip(whole, two)) for whole, two in zip(frames[24:], pair[24:])))
        self.assertTrue(any(whole[0] > two[0] for whole, two in zip(frames[24:], pair[24:])))
        self.assertEqual(pair, [[mean, block, pixels, step] for (mean, block), (pixels, step) in zip(
            product_video.magnitude(*self.originals[:2], block=16), product_video.magnitude(*self.originals[:2]))])
        # Every pair of the three is measured, the first with the third too.
        pairs = [(self.originals[a], self.originals[b]) for a, b in ((0, 1), (0, 2), (1, 2))]
        means = [product_video.magnitude(*pair, block=16) for pair in pairs]
        steps = [product_video.magnitude(*pair) for pair in pairs]
        self.assertEqual(frames, [[max(measured[frame][0] for measured in means), max(measured[frame][1] for measured in means),
                                   max(measured[frame][0] for measured in steps),
                                   max(measured[frame][1] for measured in steps)] for frame in range(48)])
        outer = [frame for frame in range(24, 48) if means[1][frame][0] > max(means[0][frame][0], means[2][frame][0])]
        self.assertTrue(outer)  # in some frame the first and the third are the two farthest apart
        json.dumps(envelope, allow_nan=False)  # a record of the job: plain data

    def test_an_honest_render_and_each_original_are_within(self):
        answer = self.judge(self.film("original", 4))
        self.assertEqual({key: answer[key] for key in ("within", "structure", "timing", "exact_frames_differ",
                                                       "frames_outside", "exact_sound_differs", "sound_outside",
                                                       "other_streams_differ", "worst_sound")},
                         {"within": True, "structure": [], "timing": {}, "exact_frames_differ": [],
                          "frames_outside": [], "exact_sound_differs": [], "sound_outside": [],
                          "other_streams_differ": [], "worst_sound": None})
        worst = answer["worst"]
        self.assertTrue(24 <= worst["frame"] <= 47 and 0.5 < worst["times"] <= 1.5, worst)
        # A frame is held to the originals' own figures of the frames around it (a picture of 288 blocks).
        column = product_tolerance.FIGURES.index(worst["figure"])
        self.assertAlmostEqual(worst["allowed"], 1.5 * self.own(worst["frame"], column))
        self.assertAlmostEqual(worst["times"], worst["difference"] / self.own(worst["frame"], column))
        self.assertLessEqual(answer["worst_step"]["step"], answer["worst_step"]["allowed"])
        nearest = answer["nearest"]["picture"]
        self.assertEqual([nearest in (1, 2, 3), answer["nearest"]["sound"]], [True, None])
        # The first line of a result: the originals' own largest differences and the candidate's from its nearest
        # original, over all its frames: the block that is farthest off and the largest step of a pixel.
        self.assertEqual(answer["largest"]["original"], self.envelope["largest"])
        theirs = answer["largest"]["candidate"]
        blocks = product_video.magnitude(self.originals[nearest - 1], self.film("original", 4), block=16)
        pixels = product_video.magnitude(self.originals[nearest - 1], self.film("original", 4))
        self.assertEqual(theirs, {"mean": max(row[1] for row in blocks), "step": max(row[1] for row in pixels),
                                  "rms": 0.0, "peak": 0.0})
        self.assertTrue(0 < theirs["mean"] < 4 and 2 <= theirs["step"] <= 40, theirs)
        # The frame whose step lies the most above what it may: of the nearest original's steps.
        over = {frame: pixels[frame][1] - (1.5 * self.own(frame, 3) + 16) for frame in range(24, 48)}
        self.assertEqual(answer["worst_step"], {"frame": max(over, key=over.get), "step": pixels[max(over, key=over.get)][1],
                                                "allowed": 1.5 * self.own(max(over, key=over.get), 3) + 16})
        json.dumps(answer, allow_nan=False)
        self.assertNotRegex(json.dumps(answer), "[0-9a-f]{64}")  # numbers only: no hash of a reference
        for number, original in enumerate(self.originals, 1):
            answer = self.judge(original)
            self.assertEqual([answer["within"], answer["frames_outside"], answer["worst"]["times"],
                              answer["largest"]["candidate"]["mean"], answer["nearest"]["picture"]], [True, [], 0.0, 0.0, number])
        # The envelope's own block decides what a block is.
        wider = self.judge(self.film("original", 4), block=32)
        blocks = product_video.magnitude(self.originals[wider["nearest"]["picture"] - 1], self.film("original", 4), block=32)
        self.assertEqual(wider["largest"]["candidate"]["mean"], max(row[1] for row in blocks))
        self.assertNotEqual(wider["largest"]["candidate"]["mean"], theirs["mean"])

    def test_an_equivalent_rewrite_of_a_formula_is_within(self):
        rewrite = ("src/scene_b.c", "double u = (double)x / w - 0.5;", "double u = ((double)x - 0.5 * w) / w;")
        answer = self.judge(self.film("rewrite", 5, rewrite))
        self.assertEqual([answer["within"], answer["frames_outside"], answer["exact_frames_differ"]], [True, [], []])

    def test_a_channel_two_levels_brighter_is_outside_and_one_level_is_not_told_from_the_noise(self):
        brighter = ("src/scene_b.c", "to8(1.0 - r * 1.6 + jitter())", "to8(1.0 - r * 1.6 + jitter() + 2.0 / 255.0)")
        answer = self.judge(self.film("brighter", 5, brighter))
        self.assertFalse(answer["within"])
        self.assertEqual([answer["structure"], answer["timing"], answer["exact_frames_differ"]], [[], {}, []])
        outside = [frame for first, last in answer["frames_outside"] for frame in range(first, last + 1)]
        self.assertEqual(outside, list(range(24, 48)))
        self.assertTrue(answer["worst"]["figure"] == "mean" and answer["worst"]["times"] > 2, answer["worst"])
        # A limit, held here so that it is seen when it moves: ONE level in one channel of a scene whose noise is a
        # level a pixel lies 1.35 times the originals' own apart, inside the 1.5 an honest render may lie.
        slight = self.judge(self.film("slightly", 5, ("src/scene_b.c", "to8(1.0 - r * 1.6 + jitter())",
                                                      "to8(1.0 - r * 1.6 + jitter() + 1.0 / 255.0)")))
        self.assertTrue(slight["within"] and 1.2 < slight["worst"]["times"] < 1.5, slight["worst"])
        self.assertIn(answer["worst"]["frame"], outside)
        self.assertGreater(answer["worst"]["difference"], answer["worst"]["allowed"])
        # Nothing a pixel-by-pixel bound would have seen: the brighter channel's largest step is the noise's own.
        self.assertLessEqual(answer["worst_step"]["step"], answer["worst_step"]["allowed"])
        # The envelope's own constants decide, not the module's.
        self.assertTrue(self.judge(self.film("brighter", 5), factor=4.0)["within"])

    def test_a_small_shift_of_the_pattern_is_outside(self):
        shifted = ("src/scene_b.c", "sin(40.0 * r - 3.0 * t)", "sin(40.0 * r - 3.0 * t + 0.02)")
        answer = self.judge(self.film("shifted", 5, shifted))
        self.assertEqual([answer["within"], answer["exact_frames_differ"]], [False, []])
        outside = [frame for first, last in answer["frames_outside"] for frame in range(first, last + 1)]
        self.assertTrue(len(outside) >= 8 and 24 <= min(outside) and max(outside) <= 47, answer["frames_outside"])
        self.assertGreater(answer["worst"]["times"], 1.55)

    def test_what_every_render_of_the_original_has_the_same_must_be_the_same(self):
        # Scene A has no noise: a level more in one of its channels is no matter of tolerance.
        changed = ("src/scene_a.c", "to8(u * v + 0.2 * sin(t))", "to8(u * v + 0.2 * sin(t) + 1.0 / 255.0)")
        answer = self.judge(self.film("scene-a", 4, changed))
        self.assertEqual([answer["within"], answer["exact_frames_differ"], answer["frames_outside"]],
                         [False, [[0, 23]], []])
        # Whatever is allowed elsewhere: the frames the originals agree on are not measured, they are equal or not.
        self.assertFalse(self.judge(self.film("scene-a", 4), factor=100.0, step=255)["within"])

    def test_a_small_spot_that_is_far_off_is_outside_by_its_step_alone(self):
        dot = ("src/scene_b.c", "      fwrite(row, 1, 3 * w, stdout);",
               "      if (y == h / 3) row[3 * (w / 3)] = row[3 * (w / 3) + 1] = row[3 * (w / 3) + 2] = 255;\n"
               "      fwrite(row, 1, 3 * w, stdout);")
        answer = self.judge(self.film("dot", 5, dot))
        self.assertEqual([answer["within"], answer["frames_outside"]], [False, [[24, 47]]])
        self.assertLess(answer["worst"]["times"], 1.5)  # one white pixel moves no block's mean far
        self.assertGreater(answer["worst_step"]["step"], answer["worst_step"]["allowed"] + 20)
        self.assertEqual(answer["worst_step"]["allowed"], 1.5 * self.own(answer["worst_step"]["frame"], 3) + 16)
        self.assertTrue(self.judge(self.film("dot", 5), step=255)["within"])

    def test_another_structure_or_other_times_are_never_within_and_nothing_is_measured(self):
        shorter = self.top / "shorter.mp4"
        self.ffmpeg("-i", self.originals[0], "-c", "copy", "-frames:v", 40, shorter)
        answer = self.judge(shorter, factor=100.0, step=255)
        self.assertFalse(answer["within"])
        [fields] = [finding["fields"] for finding in answer["structure"] if finding.get("stream") == 0]
        self.assertEqual(fields["units"], [48, 40])
        self.assertEqual([answer["worst"], answer["frames_outside"], answer["largest"]["candidate"]["mean"]],
                         [None, [], 0.0])
        slower = self.top / "slower.mp4"  # the same frames, each shown twice as long
        self.ffmpeg("-itsscale", 2, "-i", self.originals[0], "-c", "copy", "-an", slower)
        answer = self.judge(slower, factor=100.0, step=255)
        self.assertEqual([answer["within"], answer["worst"]], [False, None])
        self.assertTrue(answer["structure"] or answer["timing"])

    def test_an_envelope_is_plain_data_and_is_judged_with_the_files_it_was_made_of(self):
        saved = json.loads(json.dumps(self.envelope))
        self.assertEqual(saved, self.envelope)
        honest = self.film("original", 4)
        self.assertEqual(product_tolerance.judge(saved, [str(path) for path in self.originals], str(honest)),
                         self.judge(honest))
        for references in (self.originals[:2], self.originals[::-1], [honest] + self.originals[1:]):
            with self.assertRaisesRegex(ValueError, "The references are not the renders this envelope was made of"):
                product_tolerance.judge(self.envelope, references, honest)
        video = self.envelope["video"]
        for broken in ({}, None, {**self.envelope, "schema": 1}, {**self.envelope, "kind": "video"},
                       {**self.envelope, "factor": 0}, {**self.envelope, "references": self.envelope["references"][:1]},
                       {key: value for key, value in self.envelope.items() if key != "units"},
                       # An envelope of one render; constants that are no numbers, or below 0.
                       {**self.envelope, "renders": 1, "references": self.envelope["references"][:1]},
                       {**self.envelope, "step": -1}, {**self.envelope, "quiet": "0.001"}, {**self.envelope, "crest": None},
                       {**self.envelope, "reach": 1.5}, {**self.envelope, "small": -1}, {**self.envelope, "sound_reach": True},
                       # What judge reads of the picture and the sound, not in its place: fewer rows than the stream
                       # has frames, a row of two figures, no depth, a stream that has no units, windows that are no pairs.
                       {**self.envelope, "video": {**video, "frames": video["frames"][:40]}},
                       {**self.envelope, "video": {**video, "frames": [row[:2] for row in video["frames"]]}},
                       {**self.envelope, "video": {key: value for key, value in video.items() if key != "depth"}},
                       {**self.envelope, "video": {**video, "blocks": 0}}, {**self.envelope, "video": {**video, "stream": 7}},
                       {**self.envelope, "video": video["frames"]}, {**self.envelope, "audio": {"stream": 1, "windows": [[0.1]]}},
                       {**self.envelope, "audio": {"stream": 9, "windows": []}}, {**self.envelope, "audio": []},
                       {**self.envelope, "units": {**self.envelope["units"], "0": [[0, 512]] * 48}},
                       {**self.envelope, "largest": {"mean": 1.0}}):
            with self.assertRaisesRegex(ValueError, "no tolerance envelope"):
                product_tolerance.judge(broken, self.originals, honest)
        with self.assertRaisesRegex(product_video.Incomparable, "only what one decoder made is compared"):
            self.judge(honest, decoder="ffmpeg 0.1")

    def test_renders_that_differ_in_more_than_content_make_no_envelope(self):
        shorter = self.top / "fewer.mp4"
        self.ffmpeg("-i", self.originals[0], "-c", "copy", "-frames:v", 40, shorter)
        with self.assertRaisesRegex(product_tolerance.Unstable, "Render 2 of the original differs from the first in "
                                                               "more than content \\(a fact of the container"):
            product_tolerance.envelope([self.originals[0], shorter])
        slower = self.top / "late.mp4"
        self.ffmpeg("-itsscale", 2, "-i", self.originals[1], "-c", "copy", slower)
        with self.assertRaises(product_tolerance.Unstable):
            product_tolerance.envelope([self.originals[0], self.originals[1], slower])
        self.assertTrue(issubclass(product_tolerance.Unstable, ValueError))
        for paths in ([], self.originals[:1]):
            with self.assertRaisesRegex(ValueError, "two or more renders"):
                product_tolerance.envelope(paths)
        # Two renders are enough for an envelope, and equal renders give one that allows nothing.
        same = product_tolerance.envelope([self.originals[0], shutil.copyfile(self.originals[0], self.top / "copy.mp4")])
        self.assertEqual([same["renders"], same["video"], same["audio"], same["largest"]["mean"]], [2, None, None, 0.0])
        references = [self.originals[0], self.top / "copy.mp4"]
        self.assertTrue(product_tolerance.judge(same, references, self.originals[0])["within"])
        answer = product_tolerance.judge(same, references, self.originals[1])
        self.assertEqual([answer["within"], answer["exact_frames_differ"]], [False, [[24, 47]]])
        # A unit is exact when every render has it the same, not when the first two have.
        third = product_tolerance.envelope(references + [self.originals[1]])
        self.assertEqual([[unit[2] is None for unit in third["units"]["0"]], third["video"]["frames"]],
                         [[False] * 24 + [True] * 24, self.envelope_of_two["video"]["frames"]])

    def test_only_the_first_picture_and_the_first_sound_are_measured_and_any_other_stream_must_be_the_same(self):
        # A film with a second picture stream: scene B once more, of the first, the second or the third render.
        films = []
        for number, original in enumerate(self.originals):
            films.append(self.top / ("two-%d.mp4" % number))
            self.ffmpeg("-i", self.originals[0], "-i", original, "-map", "0:v", "-map", "0:a", "-map", "1:v", "-c",
                        "copy", films[-1])
        with self.assertRaisesRegex(product_tolerance.Unstable, "Stream 2 differs between the renders of the original, "
                                                               "and only the first video stream and the first audio"):
            product_tolerance.envelope(films[:2])
        twice = [films[0], shutil.copyfile(films[0], self.top / "two-again.mp4")]
        envelope = product_tolerance.envelope(twice)
        self.assertTrue(product_tolerance.judge(envelope, twice, films[0])["within"])
        answer = product_tolerance.judge(envelope, twice, films[2])
        self.assertEqual([answer["within"], answer["other_streams_differ"], answer["exact_frames_differ"],
                          answer["worst"]], [False, [2], [], None])

    def test_a_patch_one_block_wide_is_outside_by_its_largest_block_alone(self):
        film = self.film("patch", 5, patch(32, 10))  # 1.4 % of the picture, ten levels brighter
        answer = self.judge(film)
        self.assertEqual([answer["within"], answer["exact_frames_differ"], answer["frames_outside"]], [False, [], [[24, 47]]])
        self.assertTrue(answer["worst"]["figure"] == "block" and answer["worst"]["times"] > 3, answer["worst"])
        # The mean over all blocks of a frame dilutes it and no pixel is far off: the largest block alone says it.
        nearest = self.originals[answer["nearest"]["picture"] - 1]
        blocks, pixels = product_video.magnitude(nearest, film, block=16), product_video.magnitude(nearest, film)
        for frame in range(24, 48):
            self.assertLessEqual(blocks[frame][0], 1.5 * self.own(frame, 0))
            self.assertLessEqual(pixels[frame][0], 1.5 * self.own(frame, 2))
            self.assertGreater(blocks[frame][1], 1.5 * self.own(frame, 1))
        self.assertLessEqual(answer["worst_step"]["step"], answer["worst_step"]["allowed"])
        # And the first line's figure is that block: "at most" so far is one block's mean off.
        self.assertGreater(answer["largest"]["candidate"]["mean"], 3 * self.envelope["largest"]["mean"])

    def test_lines_of_a_pixel_are_outside_by_the_mean_of_the_pixels_alone(self):
        film = self.film("stripes", 5, *stripes(8))  # every second line 8 levels up, the others 8 down
        answer = self.judge(film)
        self.assertEqual([answer["within"], answer["exact_frames_differ"], answer["frames_outside"]], [False, [], [[24, 47]]])
        self.assertTrue(answer["worst"]["figure"] == "pixels" and answer["worst"]["times"] > 4, answer["worst"])
        nearest = self.originals[answer["nearest"]["picture"] - 1]
        blocks = product_video.magnitude(nearest, film, block=16)
        for frame in range(24, 48):  # no block's mean moved, and no pixel is farther off than a pixel may be
            self.assertLessEqual(blocks[frame][0], 1.5 * self.own(frame, 0))
            self.assertLessEqual(blocks[frame][1], 1.5 * self.own(frame, 1))
        self.assertLessEqual(answer["worst_step"]["step"], answer["worst_step"]["allowed"])

    def test_the_picture_is_held_to_one_render_of_the_original_for_the_whole_film(self):
        far = 3 * self.envelope["largest"]["mean"]

        def measurements(near):
            def measured(reference, candidate, tools=None, block=1, timeout=None):
                number = self.originals.index(Path(reference))
                rows = []
                for frame in range(48):
                    value = 0.0 if frame < 24 or near(number, frame) else far
                    rows.append([value, value] if block > 1 else [value, 200 if number == 1 and frame >= 24 else 3])
                return rows
            return measured

        # The first render is near in the even frames, the second in the odd ones, the third in none: in every frame
        # one of them is near, and no ONE of them is near in all.
        with mock.patch.object(product_video, "magnitude", side_effect=measurements(lambda number, frame: number == frame % 2)):
            answer = self.judge(self.originals[0], step=255)
        self.assertEqual([answer["within"], answer["nearest"]["picture"], answer["frames_outside"]],
                         [False, 1, [[frame, frame] for frame in range(25, 48, 2)]])
        # The nearest is the one with the smallest sum over the film, and the step is that render's too.
        with mock.patch.object(product_video, "magnitude",
                               side_effect=measurements(lambda number, frame: (number == 1) != (frame == 24))):
            answer = self.judge(self.originals[0], step=255)
        self.assertEqual([answer["within"], answer["nearest"]["picture"], answer["frames_outside"], answer["worst_step"]["step"]],
                         [False, 2, [[24, 24]], 200])
        # A measurement of fewer frames than the film has is no verdict.
        with mock.patch.object(product_video, "magnitude", side_effect=lambda *a, **k: [[0.0, 0]] * 40):
            with self.assertRaisesRegex(product_video.MediaError, "was measured for fewer frames than it has"):
                self.judge(self.originals[0])

    def test_the_pixel_steps_allowance_follows_the_originals_own_step_and_the_pictures_depth(self):
        honest = self.film("original", 4)
        answer = self.judge(honest)
        self.assertEqual(answer["worst_step"]["allowed"], 1.5 * self.own(answer["worst_step"]["frame"], 3) + 16)
        deeper = self.judge(honest, video={**self.envelope["video"], "depth": 10})
        self.assertEqual(deeper["worst_step"]["allowed"], 1.5 * self.own(deeper["worst_step"]["frame"], 3) + 64)
        self.assertEqual([product_tolerance.depth(name) for name in (
            "yuv420p", "yuv420p10le", "yuv444p16le", "gray", "gray12be", "rgb24", "rgb48le", "bgra64be", "p010le", None)],
            [8, 10, 16, 8, 12, 8, 16, 16, 10, 8])
        # The same films without loss at 16 bits: a step of 4,000 levels of 65,536 is the 8-bit film's 15.
        deep = []
        for number, film in enumerate(self.originals + [honest]):
            deep.append(self.top / ("deep-%d.mkv" % number))
            self.ffmpeg("-i", film, "-c:v", "ffv1", "-pix_fmt", "yuv444p16le", "-c:a", "copy", deep[-1])
        envelope = product_tolerance.envelope(deep[:3])
        self.assertEqual(envelope["video"]["depth"], 16)
        self.assertGreater(envelope["largest"]["step"], 1000)
        answer = product_tolerance.judge(envelope, deep[:3], deep[3])
        self.assertEqual([answer["within"], answer["frames_outside"]], [True, []])
        self.assertGreater(answer["worst_step"]["allowed"], 16 * 256)

    def test_a_unit_at_another_time_is_never_within_and_makes_no_envelope(self):
        real = product_video.fingerprint
        def moved(path, *rest, **more):
            found = copy.deepcopy(real(path, *rest, **more))
            if Path(path) == self.originals[1]:
                found["units"]["0"][30][0] += 1  # the facts of the container and the streams stay what they were
            return found
        with mock.patch.object(product_video, "fingerprint", side_effect=moved):
            answer = self.judge(self.originals[1], factor=100.0, step=255)
            self.assertEqual([answer["within"], answer["structure"], answer["timing"], answer["worst"], answer["frames_outside"]],
                             [False, [], {"0": [[30, 30]]}, None, []])
            with self.assertRaisesRegex(product_tolerance.Unstable, "more than content \\(the time of a unit\\)"):
                product_tolerance.envelope(self.originals)

    def test_twenty_further_renders_of_the_original_are_within(self):
        found = self.honest(range(4, 24))
        self.assertEqual([answer["within"] for answer in found], [True] * 20, [answer["worst"] for answer in found])
        self.assertLess(max(answer["worst"]["times"] for answer in found), 1.3)

    def test_other_sound_is_never_within_where_only_the_picture_of_the_originals_differs(self):
        answer = self.judge(self.film("louder", 4, (SCORE, "left = 0.3 * math.sin", "left = 0.31 * math.sin")))
        packets = len(self.envelope["units"]["1"])
        self.assertEqual([answer["within"], answer["exact_sound_differs"], answer["other_streams_differ"],
                          answer["frames_outside"], answer["sound_outside"], answer["exact_frames_differ"]],
                         [False, [[0, packets - 1]], [], [], [], []])


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class SoundToleranceTests(Renders, unittest.TestCase):
    picture, score = False, True

    def test_the_originals_differ_in_the_scores_second_half_alone(self):
        first, second = (product_video.fingerprint(film) for film in self.originals[:2])
        report = product_video.compare(first, second)
        self.assertEqual([report["equal"], report["structure"], report["streams"][0]["differs"]], [False, [], []])
        apart = report["streams"][1]["differs"]
        self.assertTrue(len(apart) == 1 and 40 <= apart[0][0] <= 47 and apart[0][1] == first["streams"][1]["units"] - 1)
        envelope = self.envelope
        self.assertIsNone(envelope["video"])
        self.assertEqual(envelope["units"]["0"], first["units"]["0"])  # every frame is the same in the three renders
        exact = [unit[2] is not None for unit in envelope["units"]["1"]]
        self.assertEqual(exact, [True] * exact.index(False) + [False] * (len(exact) - exact.index(False)))
        windows = envelope["audio"]["windows"]
        self.assertEqual([envelope["audio"]["stream"], len(windows)], [1, first["streams"][1]["units"]])
        quiet = [number for number, (rms, peak) in enumerate(windows) if rms == 0 and peak == 0]
        self.assertEqual(quiet, list(range(len(quiet))))
        self.assertTrue(40 <= len(quiet) <= 47, len(quiet))
        self.assertTrue(all(0 < rms <= peak < 0.2 for rms, peak in windows[len(quiet):]))
        self.assertEqual(envelope["largest"], {"mean": 0.0, "step": 0, "rms": max(rms for rms, _ in windows),
                                               "peak": max(peak for _, peak in windows)})

    def test_an_honest_render_and_each_original_are_within(self):
        for seed in (4, 5):
            answer = self.judge(self.film("original", seed))
            self.assertEqual([answer["within"], answer["sound_outside"], answer["exact_sound_differs"],
                              answer["exact_frames_differ"], answer["frames_outside"], answer["worst"]],
                             [True, [], [], [], [], None], seed)
            self.assertTrue(0 < answer["largest"]["candidate"]["rms"] <= 1.5 * self.envelope["largest"]["rms"])
        for original in self.originals:
            answer = self.judge(original)
            self.assertEqual([answer["within"], answer["worst_sound"]["times"], answer["largest"]["candidate"]["rms"]],
                             [True, 0.0, 0.0])

    def test_a_louder_a_retuned_and_a_moved_tone_are_outside_where_the_originals_differ(self):
        for name, edit in (("louder", ("right = 0.3 * math.sin", "right = (0.3 if t < 1 else 0.6) * math.sin")),
                           ("retuned", ("2 * math.pi * 330 * t + (PHASE",
                                        "2 * math.pi * (330 if t < 1 else 335) * t + (PHASE")),
                           ("moved", ("(PHASE if t >= 1 else 0.0)", "(PHASE + 2.0 if t >= 1 else 0.0)")),
                           ("other-channel", ("left = 0.3 * math.sin(2 * math.pi * 220 * t)",
                                              "left = 0.3 * math.sin(2 * math.pi * (220 if t < 1 else 221) * t)"))):
            with self.subTest(name):
                answer = self.judge(self.film(name, 5, ("tools/score.py", *edit)))
                self.assertEqual([answer["within"], answer["exact_sound_differs"], answer["exact_frames_differ"]],
                                 [False, [], []])
                outside = [window for first, last in answer["sound_outside"] for window in range(first, last + 1)]
                self.assertTrue(len(outside) >= 30 and min(outside) >= 40, answer["sound_outside"])
                worst = answer["worst_sound"]
                self.assertTrue(worst["times"] > 3 and worst[worst["figure"]] > worst["allowed"] and worst["window"] in outside)
                self.assertGreater(answer["largest"]["candidate"]["rms"], 3 * self.envelope["largest"]["rms"])
                self.assertTrue(self.judge(self.film(name, 5), factor=1000.0)["within"])

    def test_sound_every_render_of_the_original_has_the_same_must_be_the_same(self):
        answer = self.judge(self.film("early", 4, ("tools/score.py", "left = 0.3 * math.sin", "left = 0.31 * math.sin")))
        self.assertFalse(answer["within"])
        packets = answer["exact_sound_differs"]
        self.assertTrue(len(packets) == 1 and packets[0][0] == 0 and packets[0][1] >= 40, packets)
        self.assertEqual(answer["sound_outside"][0][0], 0)
        self.assertEqual([answer["worst_sound"]["times"], answer["worst_sound"]["allowed"]], [None, 0.0])
        self.assertFalse(self.judge(self.film("early", 4), factor=1000.0, quiet=1.0)["within"])

    def test_a_picture_every_render_has_the_same_must_be_the_same_though_the_sound_may_differ(self):
        changed = ("src/scene_b.c", "to8(1.0 - r * 1.6)", "to8(1.0 - r * 1.6 + 1.0 / 255.0)")
        answer = self.judge(self.film("picture", 4, changed))
        self.assertEqual([answer["within"], answer["exact_frames_differ"], answer["sound_outside"],
                          answer["exact_sound_differs"]], [False, [[24, 47]], [], []])

    def test_the_sound_is_held_to_one_render_of_the_original_for_the_whole_film(self):
        windows = self.envelope["audio"]["windows"]
        loose = [number for number, (rms, _) in enumerate(windows) if rms]
        far = 3 * self.envelope["largest"]["peak"]

        def measured(reference, candidate, tools=None, window=1024, timeout=None):
            number = self.originals.index(Path(reference))  # of the stretches the originals differ in, the second is
            return [[0.0, 0.0] if at not in loose or loose.index(at) % 2 == 1 - number else [far, far]  # near in every
                    for at in range(len(windows))]                         # second one, the first in the others, the third in none

        with mock.patch.object(product_video, "sound", side_effect=measured):
            answer = self.judge(self.originals[0])
        self.assertEqual([answer["within"], answer["nearest"]["sound"], answer["sound_outside"]],
                         [False, 2, [[at, at] for at in loose[1::2]]])
        self.assertEqual(len(loose) % 2, 1)  # the second is far in one stretch fewer than the first: the nearest of the film

    def test_a_difference_below_quiet_is_not_counted_where_the_originals_differ(self):
        # Where the originals begin to differ they differ by very little, and an honest render by a little more
        # or less. Here: one stretch whose envelope is a tenth of what the honest render differs by.
        honest = self.film("original", 4)
        worst = self.judge(honest)["worst_sound"]
        audio = copy.deepcopy(self.envelope["audio"])
        audio["windows"][worst["window"]][0] = worst["rms"] / 10
        # A stretch by itself (no stretch around it counts): outside, by ten times what the originals differ by there.
        strict = self.judge(honest, audio=audio, quiet=0.0, sound_reach=0)
        self.assertEqual([strict["within"], strict["sound_outside"]], [False, [[worst["window"], worst["window"]]]])
        self.assertEqual(strict["worst_sound"]["figure"], "rms")
        self.assertAlmostEqual(strict["worst_sound"]["times"], 10)
        lenient = self.judge(honest, audio=audio, quiet=worst["rms"] * 2, sound_reach=0)
        self.assertEqual([lenient["within"], lenient["sound_outside"]], [True, []])
        self.assertEqual(lenient["worst_sound"]["allowed"], worst["rms"] * 2)
        # With the stretches around it, the originals' own figure there is what they differ by nearby.
        around = self.judge(honest, audio=audio, quiet=0.0)
        self.assertEqual([around["within"], around["sound_outside"]], [True, []])
        # A stretch the originals have the same allows nothing, however large quiet is and whatever is around it.
        audio["windows"][worst["window"]] = [0.0, 0.0]
        exact = self.judge(honest, audio=audio, quiet=1.0)
        self.assertEqual([exact["within"], exact["sound_outside"]], [False, [[worst["window"], worst["window"]]]])
        # The envelope's own stretch decides what is measured as one: with another, the measurement does not fit.
        with self.assertRaisesRegex(product_video.MediaError, "was measured for less sound than it has"):
            self.judge(honest, window=2048)
        with mock.patch.object(product_video, "sound", side_effect=lambda *a, **k: [[0.0, 0.0]] * 10):
            with self.assertRaisesRegex(product_video.MediaError, "was measured for less sound than it has"):
                self.judge(honest)


class Small(Renders):
    """A picture of fewer blocks than SMALL: every frame is held to the film's largest figures."""
    refused = 1  # of the twenty honest renders, how many at least are outside where each frame is held to itself

    def test_twenty_further_renders_are_within_and_are_not_where_each_frame_is_held_to_itself(self):
        self.assertLess(self.envelope["video"]["blocks"], product_tolerance.SMALL)
        found = self.honest(range(4, 24))
        self.assertEqual([answer["within"] for answer in found], [True] * 20, [answer["worst"] for answer in found])
        for answer in found[:4]:
            worst = answer["worst"]
            self.assertAlmostEqual(worst["allowed"], 1.5 * self.own(
                worst["frame"], product_tolerance.FIGURES.index(worst["figure"]), whole=True))
            self.assertEqual(answer["worst_step"]["allowed"], 1.5 * self.own(answer["worst_step"]["frame"], 3, whole=True) + 16)
        # What the rule was: three renders do not know a frame by itself, least of all one of a few blocks.
        alone = self.honest(range(4, 24), reach=0, small=0)
        self.assertGreaterEqual(sum(not answer["within"] for answer in alone), self.refused)
        self.assertTrue(all(answer["exact_frames_differ"] == [] for answer in alone))


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class SmallPictureTests(Small, unittest.TestCase):
    width = 64  # 4 by 2 blocks: the sample's own film


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class TinyPictureTests(Small, unittest.TestCase):
    width, refused = 32, 5  # 2 blocks: the sample's probe


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class HighContrastTests(Renders, unittest.TestCase):
    """Chance of high contrast: twelve white dots at places drawn anew for every frame, on a picture that is not
    flat, and a white square of the film's own."""
    width, base = WIDTH, tuple(particles(12, 10))

    def test_twenty_further_renders_are_within_whatever_their_largest_step(self):
        self.assertGreater(self.envelope["largest"]["step"], 150)  # a white dot on a dark place
        found = self.honest(range(4, 24))
        self.assertEqual([answer["within"] for answer in found], [True] * 20, [answer["worst_step"] for answer in found])
        # Sixteen levels above the originals' own step refused honest renders here: the step moves with where a dot falls.
        rows = self.envelope["video"]["frames"]
        self.assertTrue(any(answer["worst_step"]["step"] > rows[answer["worst_step"]["frame"]][3] + 16 for answer in found))

    def test_the_films_own_object_left_out_is_outside_and_the_dots_left_out_are_not(self):
        answer = self.judge(self.film("no-square", 5, base=particles(12, 0)))
        self.assertFalse(answer["within"])
        self.assertTrue(answer["worst"]["figure"] == "block" and answer["worst"]["times"] > 2.5, answer["worst"])
        # A limit, held here so that it is seen when it moves: what the original draws by chance may be left out.
        # A film without any dot is as near to an original as two originals are to each other.
        answer = self.judge(self.film("no-dots", 5, base=particles(0, 10)))
        self.assertTrue(answer["within"] and answer["worst"]["times"] < 1.2, answer["worst"])


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class TenBitTests(Renders, unittest.TestCase):
    width, base = WIDTH, ((RENDER, "-pix_fmt yuv420p -x264-params", "-pix_fmt yuv420p10le -x264-params"),)

    def test_twelve_further_renders_of_a_film_of_ten_bits_are_within(self):
        self.assertEqual([self.envelope["video"]["depth"], self.envelope["streams"][0]["pix_fmt"]], [10, "yuv420p10le"])
        self.assertGreater(self.envelope["largest"]["step"], 40)  # levels of 1,024
        found = self.honest(range(4, 16))
        self.assertEqual([answer["within"] for answer in found], [True] * 12, [answer["worst"] for answer in found])
        self.assertEqual(found[0]["worst_step"]["allowed"], 1.5 * self.own(found[0]["worst_step"]["frame"], 3) + 64)


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class HissTests(Renders, unittest.TestCase):
    """A hiss through the whole score, drawn anew for every render."""
    picture, base = False, tuple(scored(HISS))

    def test_twenty_further_renders_are_within_and_are_not_where_each_stretch_is_held_to_itself(self):
        self.assertIsNone(self.envelope["video"])
        found = self.honest(range(4, 24))
        self.assertEqual([answer["within"] for answer in found], [True] * 20, [answer["worst_sound"] for answer in found])
        alone = self.honest(range(4, 24), sound_reach=0)
        self.assertGreaterEqual(sum(not answer["within"] for answer in alone), 1)

    def test_a_click_is_outside_by_the_largest_sample_alone(self):
        clicks = scored(HISS + "\n    if i % 1024 == 512:\n        left += 0.25\n        right += 0.25")
        film = self.film("clicks", 5, base=clicks)  # 47 times a second, a quarter of full scale
        answer = self.judge(film)
        self.assertEqual([answer["within"], answer["exact_sound_differs"]], [False, []])
        outside = [window for first, last in answer["sound_outside"] for window in range(first, last + 1)]
        self.assertGreaterEqual(len(outside), 80)
        worst = answer["worst_sound"]
        self.assertTrue(worst["figure"] == "peak" and worst["times"] > 2.5 and worst["peak"] > worst["allowed"], worst)
        self.assertGreater(answer["largest"]["candidate"]["peak"], 2 * self.envelope["largest"]["peak"])
        # The root mean square of a stretch does not say it: without a bound for the largest sample the film is within.
        self.assertTrue(self.judge(film, crest=10 ** 6)["within"])
        self.assertFalse(self.judge(film, crest=0)["within"])


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class NearlySilentTests(Renders, unittest.TestCase):
    """A second half that is silent but for a last bit by chance."""
    DITHER = ("    if t >= 1:\n        left = random.choice((-1, 0, 1)) / 32767\n"
              "        right = random.choice((-1, 0, 1)) / 32767")
    picture, base = False, tuple(scored(DITHER))

    def test_a_click_above_crest_times_quiet_is_outside_and_a_tone_below_quiet_is_not(self):
        found = self.honest(range(4, 14))
        self.assertEqual([answer["within"] for answer in found], [True] * 10, [answer["worst_sound"] for answer in found])
        clicks = self.judge(self.film("clicks", 5, base=scored(
            self.DITHER + "\n        if i % 1024 == 512:\n            left += 0.02\n            right += 0.02")))
        worst = clicks["worst_sound"]
        self.assertTrue(not clicks["within"] and worst["figure"] == "peak" and worst["peak"] > 0.004 == worst["allowed"], worst)
        self.assertLess(worst["rms"], 0.001)  # below QUIET: its root mean square is not counted
        # A limit (QUIET), held here so that it is seen when it moves: a tone at -63 dB in that passage is within.
        tone = self.judge(self.film("tone", 5, base=scored(
            self.DITHER + "\n        left += 0.001 * math.sin(2 * math.pi * 440 * t)\n"
                          "        right += 0.001 * math.sin(2 * math.pi * 440 * t)")))
        self.assertTrue(tone["within"] and tone["worst_sound"]["times"] > 5, tone["worst_sound"])


if __name__ == "__main__":
    unittest.main()
