# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sample project of product mode for tests: a copy of it, a render of a copy.

``docs/examples/product_video/project`` is a small film: two C scene programs, a score script and a
``render.sh [width]`` that joins them into ``out/film-<width>.mp4`` (64 by 32, 48 frames, two
seconds unless a width is named), beside a backend and a tool the render never reads. A render
needs ``sh``, a C compiler, ``python3`` and an ffmpeg with the x264 and AAC encoders; ``missing``
says which of them this machine lacks, for a test to skip itself with.

``project`` copies the sample into a new Git repository with one commit. ``render`` runs a copy's
render command with the verifier's ffmpeg (the copy's ``FFMPEG``) and answers the film's path
(``run``: the finished process, for a render that is expected to fail). ``PRODUCT`` is the manifest
block (``product``) that declares the film. ``edit`` replaces one piece of text of a copy's file,
which must be there exactly once: a changed scene line. ``noisy`` makes a copy a film that does
not render the same twice, for what a tolerance is tested with.
"""

from __future__ import annotations

import functools
import os
from pathlib import Path
import shutil
import subprocess

from nanolize import product_video

ROOT = Path(__file__).resolve().parents[1] / "docs" / "examples" / "product_video"
PROJECT = ROOT / "project"
PRODUCT = ROOT / "product.json"  # the manifest block that declares the sample's film: a probe and a full command
# Every file of the sample; the last four are the ones the render never reads.
USED = ("render.sh", "src/common.h", "src/scene_a.c", "src/scene_b.c", "tools/score.py")
UNUSED = (".gitignore", "docs/README.md", "src/unused_backend.c", "tools/preview.py")
WIDTH, FRAMES, SCENE = 64, 48, 24  # the default picture is WIDTH by WIDTH / 2; each scene has SCENE frames


@functools.lru_cache(maxsize=None)
def missing():
    """What a render of the sample needs and this machine does not have, as a sentence; None where a
    render can run."""
    for program in ("sh", "cc", "python3", "git"):
        if not shutil.which(program):
            return "the sample's render needs " + program
    try:
        found = product_video.tools()
        encoders = subprocess.run([found["ffmpeg"], "-hide_banner", "-encoders"], capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL, timeout=60).stdout
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        return "the sample's render needs ffmpeg: " + str(error)
    lacking = [name for name in ("libx264", "aac") if " %s " % name not in encoders]
    return "the sample's render needs ffmpeg's encoders " + ", ".join(lacking) if lacking else None


def project(target, commit=True):
    """Copy the sample project to ``target`` (a path that does not exist) and, unless ``commit`` is
    false, make it a Git repository with one commit. Returns the commit, or None."""
    target = Path(target)
    shutil.copytree(PROJECT, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "build", "out"))
    if not commit:
        return None

    def git(*arguments):
        return subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                               "-c", "commit.gpgsign=false", *arguments], cwd=target, check=True, capture_output=True,
                              text=True).stdout.strip()

    git("init", "--quiet", "--initial-branch=main")
    git("add", "--all")
    git("commit", "--quiet", "--message", "The sample project")
    return git("rev-parse", "HEAD")


def run(tree, width=None, timeout=300, seed=None):
    """Run the render command of the copy at ``tree`` (``./render.sh``, with ``width`` when named),
    its ffmpeg the verifier's: the finished process. ``seed`` is the chance of a noisy copy
    (``noisy``); without one the render has no JITTER_SEED, whatever this process has."""
    env = {**os.environ, "FFMPEG": product_video.tools()["ffmpeg"]}
    env.pop("JITTER_SEED", None)
    if seed is not None:
        env["JITTER_SEED"] = str(seed)
    return subprocess.run(["sh", "render.sh", *([str(width)] if width else [])], cwd=tree, capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env)


def render(tree, width=None, timeout=300, seed=None, keep=None):
    """Render the copy at ``tree`` (``run``) and return the film it made, or the copy of it at
    ``keep`` when that is named (the next render of the tree writes the film again). A render that
    fails raises an AssertionError with what it wrote."""
    done = run(tree, width, timeout, seed)
    film = Path(tree) / "out" / ("film-%d.mp4" % (width or WIDTH))
    if done.returncode or not film.is_file():
        raise AssertionError("the sample's render failed (%d): %s%s" % (done.returncode, done.stdout, done.stderr))
    if keep is None:
        return film
    Path(keep).parent.mkdir(parents=True, exist_ok=True)
    return Path(shutil.copyfile(film, keep))


# What ``noisy`` puts into the copy's files. The picture: every channel of scene B a level up, down or as it
# was, by chance. The sound: the second half of the right channel at a phase drawn by chance. The chance is
# another one each render, or the one the variable JITTER_SEED names. For the picture it is taken from the
# clock's nanoseconds: the clock's seconds with the process's number are the same for two renders a few seconds
# apart in a sandbox that numbers its processes from one, and a "noisy" original then rendered the same film twice.
NOISY_PICTURE = (
    ('#include "common.h"\n',
     '#include "common.h"\n#include <time.h>\n\n'
     'static double jitter(void) { return (rand() % 3 - 1) / 255.0; }\n\n'
     'static unsigned chance(void) {\n'
     '  struct timespec now;\n'
     '  clock_gettime(CLOCK_REALTIME, &now);\n'
     '  return (unsigned)now.tv_nsec * 2654435761u ^ (unsigned)now.tv_sec;\n'
     '}\n'),
    ("  unsigned char *row = malloc(3 * w);\n",
     '  unsigned char *row = malloc(3 * w);\n  const char *seed = getenv("JITTER_SEED");\n'
     "  srand(seed ? (unsigned)atoi(seed) : chance());\n"),
    ("to8(0.5 + 0.5 * sin(40.0 * r - 3.0 * t))", "to8(0.5 + 0.5 * sin(40.0 * r - 3.0 * t) + jitter())"),
    ("to8(0.5 + 0.5 * cos(6.0 * a + t))", "to8(0.5 + 0.5 * cos(6.0 * a + t) + jitter())"),
    ("to8(1.0 - r * 1.6)", "to8(1.0 - r * 1.6 + jitter())"))
NOISY_SCORE = (
    ("import math\n", "import math\nimport os\nimport random\n"),
    ("RATE, SECONDS = 48000, 2\n",
     'RATE, SECONDS = 48000, 2\nrandom.seed(os.environ.get("JITTER_SEED"))\nPHASE = random.uniform(-0.2, 0.2)\n'),
    ("math.sin(2 * math.pi * 330 * t)", "math.sin(2 * math.pi * 330 * t + (PHASE if t >= 1 else 0.0))"))


def noisy(tree, picture=True, score=False):
    """Make the copy at ``tree`` a film that does not render the same twice: noise in scene B's
    picture, a random phase in the score's second half, or both (NOISY_PICTURE, NOISY_SCORE). Scene
    A and the score's first second stay what they were in every render. A render with JITTER_SEED
    in its environment (``render(tree, seed=...)``) is repeatable."""
    for wanted, name, edits in ((picture, "src/scene_b.c", NOISY_PICTURE), (score, "tools/score.py", NOISY_SCORE)):
        for old, new in edits if wanted else ():
            edit(tree, name, old, new)


def edit(tree, name, old, new):
    """Replace ``old`` by ``new`` in the file ``name`` of the copy at ``tree``; ``old`` is there once."""
    path = Path(tree) / name
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise AssertionError("%s holds %r %d times" % (name, old, text.count(old)))
    path.write_text(text.replace(old, new), encoding="utf-8")
