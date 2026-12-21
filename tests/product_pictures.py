# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sample film as a project whose frames reach the encoder as picture files, for tests.

The sample project of product mode (``docs/examples/product_video``, ``product_sample``) pipes each
scene's raw frames into the encoder: no frame is ever a file. The pictures project is the same
film with one difference, in ``render.sh`` alone (``RENDER``): each scene's frames are written as
PNG files, ``out/frames/frame-<n>.png`` (0 to 47, the number without leading zeros, so that the
order of the names as text is not the order of the frames), and a SEPARATE command of the script
then encodes those pictures and the score into ``out/film-<width>.mp4`` with the sample's own
encoder settings. That last command is the encoder step that visual mode finds in a trace, runs
again on a candidate's pictures and holds the candidate's film to.

``project`` copies it into a new Git repository and answers the product block a manifest declares
the film with. ``block`` is that block as a job keeps it. ``render`` runs a copy's render command
as the account (``product_sample.render``), for a test that only wants the pictures.
``VARIANTS`` are what a candidate may have done to the project, each a few replacements of text
(``change`` makes them in a copy; a scripted author can make the same ones):

- ``changed``: a constant of scene A, so that some of its pictures differ by one level in one
  channel: within the bounds of visual mode;
- ``far``: scene A's blue four levels up: outside them;
- ``lower_quality``: the same pictures, encoded with a lower quality;
- ``other_pictures``: the film is encoded from other pictures than the ones left in out/frames;
- ``one_missing``: one picture is removed after the film was encoded.

``threads`` gives the encoder another number of threads (the sample's has one), for what is held
of an encoder that follows the processors it is started on. ``script`` puts the encoder's command
into a script of the tree, ``encode.sh``, which render.sh starts: the encoder step of such a
render reads a file of the tree beside the pictures and the score, as the step of a project does
whose encoder is a script (``SCRIPT_VARIANTS``: what a candidate may have done to that script).
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import product_sample as sample
from nanolize import product_video

FILM = "out/film-%d.mp4" % sample.WIDTH
FRAMES = sample.FRAMES
SOUND = "out/score.wav"
PICTURE = "out/frames/frame-%d.png"
PICTURES = [PICTURE % number for number in range(FRAMES)]  # in the order the encoder reads them
MISSING_PICTURE = PICTURE % 7  # the one the variant ``one_missing`` leaves out
# What the pictures project's render.sh has in the place of the sample's lines, in the file's order.
ENCODE = ('"$FFMPEG" -nostdin -v error -y -framerate 24 -i "out/frames/frame-%d.png" -i out/score.wav $ENC '
          '-c:a aac -b:a 128k -shortest "out/film-$W.mp4"\n')
RENDER = (
    ("mkdir -p build out\n", "mkdir -p build out/frames\n"),
    ("# A scene's frames go to the encoder through a pipe, and the shell answers for the last program of a\n",
     "# A scene's frames are written as pictures, out/frames/frame-<n>.png, and the shell answers for the last program of a\n"),
    ('-i pipe:0 $ENC "out/$1.mp4"\n', '-i pipe:0 -start_number "$2" "out/frames/frame-%d.png"\n'),
    ("printf \"file 'a.mp4'\\nfile 'b.mp4'\\n\" > out/list.txt\n",
     "# A command of its own encodes the pictures and the score into the film.\n"),
    ('"$FFMPEG" -nostdin -v error -y -f concat -safe 0 -i out/list.txt -i out/score.wav -c:v copy -c:a aac -b:a 128k '
     '-shortest "out/film-$W.mp4"\n', ENCODE))
BLUE = "to8(u * v + 0.2 * sin(t))"  # scene A's blue channel
VARIANTS = {
    "changed": (("src/scene_a.c", BLUE, "to8(u * v + 0.201 * sin(t))"),),
    "far": (("src/scene_a.c", BLUE, "to8(u * v + 0.2 * sin(t) + 0.016)"),),
    "lower_quality": (("render.sh", "-crf 15 ", "-crf 30 "),),
    "other_pictures": (("render.sh", ENCODE,
                        'mkdir -p out/other\n'
                        '"$FFMPEG" -nostdin -v error -y -i "out/frames/frame-%d.png" -vf negate -start_number 0 '
                        '"out/other/frame-%d.png"\n' + ENCODE.replace("out/frames/", "out/other/")),),
    "one_missing": (("render.sh", ENCODE, ENCODE + 'rm -f "out/frames/frame-7.png"\n'),),
}
SCRIPT = "encode.sh"  # the encoder's script of a project made with ``script``
STARTS = 'sh ./encode.sh "$W"\n'  # what render.sh has in the place of the encoder's command there
NOTE = "# Encode the pictures and the score into the film of the width that is named.\n"
TOOL = "FFMPEG=${FFMPEG:-ffmpeg}\n"  # (render.sh's own line: the script is given no variable of the shell that starts it)
# What a candidate may have done to the encoder's script, as replacements of its text: the same command without
# its note (the same film), and the same command with a lower quality (another film of the same pictures).
SCRIPT_VARIANTS = {"shorter": ((NOTE, ""),), "lower_quality": (("-crf 15 ", "-crf 30 "),)}
# A candidate's score tool that writes the same sound into a file of other bytes: one more chunk after the data,
# which no decoder reads. (What it has in the place of the tool's last line.)
PADDED_SCORE = ("    out.writeframes(b\"\".join(sample(i) for i in range(RATE * SECONDS)))\n",
                "    out.writeframes(b\"\".join(sample(i) for i in range(RATE * SECONDS)))\n"
                "with open(sys.argv[1], \"r+b\") as out:\n"
                "    out.seek(0, 2)\n"
                "    out.write(b\"note\" + struct.pack(\"<I\", 4) + b\"same\")\n"
                "    size = out.tell() - 8\n"
                "    out.seek(4)\n"
                "    out.write(struct.pack(\"<I\", size))\n")


def missing():
    """What a render of the pictures project needs and this machine does not have, as a sentence;
    None where a render can run: what the sample needs, and ffmpeg's PNG encoder and decoder."""
    lacking = sample.missing()
    if lacking:
        return lacking
    found = product_video.tools()
    try:
        codecs = subprocess.run([found["ffmpeg"], "-hide_banner", "-codecs"], capture_output=True, text=True,
                                stdin=subprocess.DEVNULL, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        return "the pictures project's render needs ffmpeg: " + str(error)
    return None if any(line.split()[:2] == [line.split()[0], "png"] and line.split()[0].startswith("DEV")
                       for line in codecs.splitlines() if line.split()) else \
        "the pictures project's render needs ffmpeg's PNG encoder and decoder"


def product():
    """The product block a manifest declares the pictures project's film with: the sample's own,
    with its full command alone (a job of visual mode renders one size)."""
    declared = json.loads(sample.PRODUCT.read_text(encoding="utf-8"))
    return {**declared, "commands": [command for command in declared["commands"] if command["tier"] == "full"]}


def block(**more):
    """The pictures project's block as a job keeps it (product_contract.normalize), with the
    verifier's ffmpeg as the render's; ``more`` over its one command (``cpus=4``)."""
    return {"kind": "video", "build": [], "env": {"FFMPEG": product_video.tools()["ffmpeg"]},
            "commands": [{"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": [FILM], "cpus": 1, "gpus": 0,
                          "timeout": 120, **more}]}


def project(target, variant=None, commit=True, threads=1, script=False):
    """Copy the pictures project to ``target`` (a path that does not exist), as the candidate
    ``variant`` (one of VARIANTS) where one is named, its encoder on ``threads`` threads (None:
    as many as the encoder itself takes), its encoder's command in a script of its own where
    ``script`` (see the module), and, unless ``commit`` is false, make it a Git repository
    with one commit (``head`` says which). Returns the product block of its manifest (``product``)."""
    sample.project(target, commit=False)
    for old, new in RENDER:
        sample.edit(target, "render.sh", old, new)
    if threads != 1:
        sample.edit(target, "render.sh", "-threads 1 ", "" if threads is None else "-threads %d " % threads)
    if script:
        settings = next(line for line in (Path(target) / "render.sh").read_text(encoding="utf-8").splitlines(True)
                        if line.startswith("ENC="))
        (Path(target) / SCRIPT).write_text("#!/bin/sh\n" + NOTE + "set -eu\n" + TOOL + settings + ENCODE.replace("$W", "$1"),
                                           encoding="utf-8")
        sample.edit(target, "render.sh", ENCODE, STARTS)
    if variant is not None:
        change(target, variant)
    if commit:
        _git(target, "init", "--quiet", "--initial-branch=main")
        _git(target, "add", "--all")
        _git(target, "commit", "--quiet", "--message", "The pictures project")
    return product()


def change(tree, variant):
    """Make the copy at ``tree`` the candidate ``variant`` (one of VARIANTS): its replacements of text."""
    for name, old, new in VARIANTS[variant]:
        sample.edit(tree, name, old, new)


def files(variant):
    """{path: text} of the files the candidate ``variant`` holds otherwise than the pictures
    project: what a test commits over the original."""
    found = {}
    for name, old, new in VARIANTS[variant]:
        text = found.get(name)
        if text is None:
            text = (sample.PROJECT / name).read_text(encoding="utf-8")
            for before, after in RENDER if name == "render.sh" else ():
                text = _replaced(name, text, before, after)
        found[name] = _replaced(name, text, old, new)
    return found


def head(tree):
    """The commit the repository at ``tree`` stands at."""
    return _git(tree, "rev-parse", "HEAD")


def render(tree, timeout=300):
    """Render the copy at ``tree`` as the account (``product_sample.render``) and return the film it
    made; the pictures are then at PICTURES below ``tree``."""
    return sample.render(tree, timeout=timeout)


def _replaced(name, text, old, new):
    if text.count(old) != 1:
        raise AssertionError("%s holds %r %d times" % (name, old, text.count(old)))
    return text.replace(old, new)


def _git(tree, *arguments):
    return subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                           "-c", "commit.gpgsign=false", *arguments], cwd=Path(tree), check=True, capture_output=True,
                          text=True).stdout.strip()
