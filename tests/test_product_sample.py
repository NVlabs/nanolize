# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sample project of product mode: a film that renders in about a second, the same every time.

Every package of product mode tests with ``docs/examples/product_video/project``. What they rely on is
held here: which files it has, that its render command makes one film of two scenes and a score,
that two renders at two places are the same film, and that the render reads neither the unused
backend nor the unused tool.
"""
import fnmatch
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from nanolize import product_video

import product_sample


def distributed(root):
    """The files below ``root`` that a source distribution takes by the lines of its MANIFEST.in (the two
    kinds the file has: ``include`` with paths, ``recursive-include`` with a directory and name patterns)."""
    taken = set()
    for line in (root / "MANIFEST.in").read_text().splitlines():
        words = line.split()
        if words[:1] == ["include"]:
            taken.update(path.relative_to(root).as_posix() for pattern in words[1:] for path in root.glob(pattern)
                         if path.is_file())
        elif words[:1] == ["recursive-include"]:
            taken.update(path.relative_to(root).as_posix() for path in (root / words[1]).rglob("*")
                         if path.is_file() and any(fnmatch.fnmatch(path.name, pattern) for pattern in words[2:]))
    return taken


class SampleFilesTests(unittest.TestCase):
    def test_the_sample_holds_the_named_files(self):
        # What the repository has of the sample: not what a render in place left beside it (the project's own
        # .gitignore keeps both directories out of a commit).
        left = {"build", "out", "__pycache__"}
        files = sorted(path.relative_to(product_sample.PROJECT).as_posix()
                       for path in product_sample.PROJECT.rglob("*")
                       if path.is_file() and not left & set(path.relative_to(product_sample.PROJECT).parts))
        self.assertEqual(files, sorted(product_sample.USED + product_sample.UNUSED))
        self.assertTrue((product_sample.PROJECT / "render.sh").stat().st_mode & 0o100)
        self.assertEqual((product_sample.PROJECT / ".gitignore").read_text().split(), ["build/", "out/"])

    def test_a_source_distribution_takes_every_file_of_the_sample(self):
        root = Path(__file__).resolve().parents[1]
        taken = distributed(root)
        sample = ["docs/examples/product_video/project/" + name for name in product_sample.USED + product_sample.UNUSED]
        self.assertEqual([name for name in sample + ["docs/examples/product_video/README.md",
                                                     "docs/examples/product_video/product.json"] if name not in taken], [])
        self.assertIn("docs/examples/product_video/project/.gitignore", taken)  # a name without a suffix is one too
        self.assertNotIn("docs/examples/product_video/project/render.sh", distributed_without(root, "*.sh"))

    @unittest.skipIf(product_sample.missing(), product_sample.missing())
    def test_a_render_in_place_leaves_the_sample_what_it_was(self):
        # The README shows a render in the project itself: what it makes is beside the files, not among them.
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "docs" / "examples" / "product_video" / "project"
            shutil.copytree(product_sample.PROJECT, copy, ignore=shutil.ignore_patterns("build", "out"))
            product_sample.render(copy)
            with mock.patch.object(product_sample, "PROJECT", copy):
                self.test_the_sample_holds_the_named_files()
                product_sample.project(Path(directory) / "copy")
            self.assertFalse((Path(directory) / "copy" / "out").exists())

    @unittest.skipIf(shutil.which("git") is None, "needs git")
    def test_a_copy_is_a_repository_with_one_commit_of_the_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            commit = product_sample.project(Path(directory) / "film")
            tracked = subprocess.run(["git", "ls-tree", "-r", "--name-only", commit], cwd=Path(directory) / "film",
                                     capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual(sorted(tracked), sorted(product_sample.USED + product_sample.UNUSED))


def distributed_without(root, pattern):
    """``distributed`` of a copy of MANIFEST.in that lacks one pattern: what the test above would not see."""
    with tempfile.TemporaryDirectory() as directory:
        other = Path(directory)
        (other / "MANIFEST.in").write_text((root / "MANIFEST.in").read_text().replace(" " + pattern, ""))
        shutil.copytree(root / "docs" / "examples" / "product_video", other / "docs" / "examples" / "product_video",
                        ignore=shutil.ignore_patterns("build", "out"))
        return distributed(other)


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class SampleRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        product_sample.project(cls.top / "first")
        cls.film = product_sample.render(cls.top / "first")
        cls.reference = product_video.fingerprint(cls.film)

    def test_the_film_is_two_scenes_and_a_score(self):
        self.assertEqual(self.film.name, "film-64.mp4")
        video, audio = self.reference["streams"]
        self.assertEqual([video[key] for key in ("type", "codec", "width", "height", "pix_fmt", "units")],
                         ["video", "h264", product_sample.WIDTH, product_sample.WIDTH // 2, "yuv420p",
                          product_sample.FRAMES])
        self.assertEqual([audio[key] for key in ("type", "codec", "sample_rate", "channels")],
                         ["audio", "aac", "48000", 2])
        self.assertEqual(self.reference["container"]["duration"], "2.000000")
        # Each scene is a file of its own before the join, with that scene's frames of the film.
        frames = [unit[2] for unit in self.reference["units"]["0"]]
        for name, scene in (("a.mp4", frames[:product_sample.SCENE]), ("b.mp4", frames[product_sample.SCENE:])):
            part = product_video.fingerprint(self.film.parent / name)
            self.assertEqual([unit[2] for unit in part["units"]["0"]], scene, name)
        self.assertEqual(len(set(frames)), product_sample.FRAMES)  # no two frames of the film are the same picture

    def test_two_renders_at_two_places_are_the_same_film(self):
        product_sample.project(self.top / "second" / "elsewhere", commit=False)
        again = product_video.fingerprint(product_sample.render(self.top / "second" / "elsewhere"))
        self.assertEqual(again["digest"], self.reference["digest"])
        self.assertTrue(product_video.compare(self.reference, again)["equal"])

    def test_the_render_reads_neither_the_unused_backend_nor_the_unused_tool(self):
        product_sample.project(self.top / "bare", commit=False)
        for name in product_sample.UNUSED:
            (self.top / "bare" / name).unlink()
        self.assertEqual(product_video.fingerprint(product_sample.render(self.top / "bare"))["digest"],
                         self.reference["digest"])
        # Every other file is needed: without one of them there is no film.
        for name in product_sample.USED:
            with self.subTest(name):
                product_sample.project(self.top / "less" / name, commit=False)
                (self.top / "less" / name / name).unlink()
                self.assertNotEqual(product_sample.run(self.top / "less" / name).returncode, 0)
                self.assertFalse((self.top / "less" / name / "out" / "film-64.mp4").exists())

    def test_the_product_block_names_commands_that_make_their_outputs(self):
        block = json.loads(product_sample.PRODUCT.read_text())
        self.assertEqual([block["kind"], [(command["id"], command["tier"]) for command in block["commands"]]],
                         ["video", [("film-small", "probe"), ("film", "full")]])
        product_sample.project(self.top / "declared", commit=False)
        for command in block["commands"]:
            done = subprocess.run(command["argv"], cwd=self.top / "declared", capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL, timeout=command["timeout"],
                                  env={**os.environ, "FFMPEG": product_video.tools()["ffmpeg"]})
            self.assertEqual(done.returncode, 0, done.stderr)
            for output in command["outputs"]:
                self.assertEqual(product_video.fingerprint(self.top / "declared" / output)["streams"][0]["units"], 48)
        self.assertEqual(product_video.fingerprint(self.top / "declared" / "out" / "film-64.mp4")["digest"],
                         self.reference["digest"])

    def test_a_scene_program_that_fails_fails_the_render(self):
        for scene in ("a", "b"):
            with self.subTest(scene):
                tree = self.top / ("dies-" + scene)
                product_sample.project(tree, commit=False)
                source = (tree / "src" / ("scene_%s.c" % scene)).read_text()
                product_sample.edit(tree, "src/scene_%s.c" % scene, "    double t = f / FPS;\n",
                                    "    double t = f / FPS;\n    if (f == first + 10) exit(3);\n")
                done = product_sample.run(tree)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn("render.sh: scene_%s failed with status 3" % scene, done.stderr)
                self.assertFalse((tree / "out" / "film-64.mp4").exists())
                # The note of that failure does not fail the next render of the tree, once the program is mended.
                (tree / "src" / ("scene_%s.c" % scene)).write_text(source)
                self.assertEqual(product_video.fingerprint(product_sample.render(tree))["digest"],
                                 self.reference["digest"])
                self.assertFalse((tree / "out" / ("%s.failed" % scene)).exists())

    def test_the_film_does_not_depend_on_the_code_path_the_encoder_takes_for_colours(self):
        # ffmpeg converts the scenes' RGB with code written for the processor it runs on, and that code does
        # not round as the plain code does unless it is asked to. Here: the plain code, by ffmpeg's own switch.
        plain = self.top / "plain-ffmpeg"
        plain.write_text("#!/bin/sh\nexec %s -cpuflags 0 \"$@\"\n" % shlex.quote(product_video.tools()["ffmpeg"]))
        plain.chmod(0o755)
        product_sample.project(self.top / "plain", commit=False)
        done = subprocess.run(["sh", "render.sh"], cwd=self.top / "plain", capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=300, env={**os.environ, "FFMPEG": str(plain)})
        self.assertEqual([done.returncode, done.stderr], [0, ""])
        report = product_video.compare(self.reference,
                                       product_video.fingerprint(self.top / "plain" / "out" / "film-64.mp4"))
        self.assertEqual([entry["differs"] for entry in report["streams"] if entry["type"] == "video"], [[]])

    def test_the_encoder_may_stand_at_a_path_with_a_space(self):
        tools = self.top / "tools of the house"
        tools.mkdir()
        (tools / "ffmpeg").symlink_to(product_video.tools()["ffmpeg"])
        product_sample.project(self.top / "spaced", commit=False)
        done = subprocess.run(["sh", "render.sh"], cwd=self.top / "spaced", capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=300, env={**os.environ, "FFMPEG": str(tools / "ffmpeg")})
        self.assertEqual([done.returncode, done.stderr], [0, ""])
        self.assertEqual(product_video.fingerprint(self.top / "spaced" / "out" / "film-64.mp4")["digest"],
                         self.reference["digest"])

    def test_a_width_names_another_picture_and_another_file(self):
        product_sample.project(self.top / "small", commit=False)
        small = product_video.fingerprint(product_sample.render(self.top / "small", width=32))
        self.assertEqual([small["streams"][0][key] for key in ("width", "height", "units")], [32, 16, 48])
        self.assertNotEqual(small["digest"], self.reference["digest"])


def one_number():
    """How a command is started so that it is the first process of a room of its own (its process number is 1,
    as in a sandbox), or None where this machine does not let a test do that."""
    start = ["unshare", "--user", "--map-root-user", "--pid", "--fork"]
    try:
        told = subprocess.run([*start, "sh", "-c", "echo $$"], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return start if told.returncode == 0 and told.stdout.strip() == "1" else None


@unittest.skipIf(product_sample.missing(), product_sample.missing())
class NoisySampleTests(unittest.TestCase):
    """The sample made noisy: a film that does not render the same twice, unless a seed is named."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.top = Path(cls.directory.name)
        product_sample.project(cls.top / "noisy", commit=False)
        product_sample.noisy(cls.top / "noisy", picture=True, score=True)

    def film(self, name, seed=None):
        return product_video.fingerprint(product_sample.render(self.top / "noisy", seed=seed, keep=self.top / name))

    def test_a_seed_makes_a_render_repeatable_and_another_seed_another_film(self):
        first, again, other = self.film("a.mp4", 7), self.film("b.mp4", 7), self.film("c.mp4", 8)
        self.assertEqual(again["digest"], first["digest"])
        report = product_video.compare(first, other)
        self.assertEqual([report["equal"], report["structure"], report["streams"][0]["differs"]],
                         [False, [], [[24, 47]]])  # scene A has no noise
        self.assertNotEqual(report["streams"][1]["differs"], [])  # the score's second half has its own phase

    def test_two_renders_without_a_seed_are_two_films(self):
        first, second = self.film("d.mp4"), self.film("e.mp4")
        report = product_video.compare(first, second)
        self.assertEqual([report["equal"], report["streams"][0]["differs"]], [False, [[24, 47]]])

    def test_the_noise_is_another_one_for_two_runs_with_one_process_number_in_one_second(self):
        # A sandbox numbers its processes from one, and two renders of a job can start seconds apart whose
        # low bits agree: the clock's seconds and the process's number are then the same chance twice. Here the
        # scene program is run as process 1 of a room of its own, several times within one second.
        start = one_number()
        if start is None:
            self.skipTest("needs a process room of its own (unshare)")
        tree = self.top / "noisy"
        product_sample.render(tree)  # builds the scene programs
        program = [*start, str(tree / "build" / "scene_b"), "64", "32", "24", "2"]
        for _ in range(20):
            began = int(time.time())
            frames = [subprocess.run(program, capture_output=True, stdin=subprocess.DEVNULL, timeout=60).stdout
                      for _ in range(3)]
            if int(time.time()) == began:
                break
        else:
            self.skipTest("three runs of the scene program never fell into one second on this machine")
        self.assertEqual([len(picture) for picture in frames], [64 * 32 * 3 * 2] * 3)
        self.assertEqual(len(set(frames)), 3)


if __name__ == "__main__":
    unittest.main()
