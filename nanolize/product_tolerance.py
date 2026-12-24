# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A tolerance for a film whose original does not render the same twice.

A product job compares a candidate's render with the original's by its fingerprint, exactly
(product_video). An original with a random seed, a sum whose order threads decide or an encoder
that is not deterministic never passes that against itself. For such an original the job renders
it RENDERS times and measures how far those renders are apart, unit by unit: the **envelope**. A
candidate is **within** the tolerance when it is no farther from ONE of the originals, the one
that is nearest to it over the whole film, than FACTOR times what the originals are from each
other:

- What every render of the original has the same stays exact. A frame or an audio packet whose
  hash is the same in all the renders must have that hash in the candidate (whole frames and
  whole packets: where two renders differ anywhere in a frame, the frame is measured). So must
  every fact of the container and the streams, the number of units and each unit's time.
- A frame the originals differ in is measured four ways against the nearest original, and each
  figure is held to FACTOR times the originals' own: the mean, over the frame's blocks of BLOCK by
  BLOCK pixels, of how far each block's mean is off (noise of a level a pixel cancels in a block's
  mean, a change of a region stays); the LARGEST such block (a patch one block wide is diluted in
  the mean over all blocks); the mean difference of the pixels themselves (lines of a pixel leave
  every block's mean where it was); and the largest step of one pixel (a small spot that is far
  off), which may lie STEP levels of 8 bits, in the picture's own depth, above FACTOR times the
  originals' own largest step.
- The originals' own figure of a frame is the largest among the frames within REACH of it, and
  among all frames of a picture of fewer than SMALL blocks. Three renders do not know a frame by
  itself: an encoder decides single frames another way in some renders, so that two groups of
  renders lie apart in that frame alone, and where the three happen to be of one group, an honest
  fourth of the other was refused (measured, see below). The frames around it show both.
- Sound is compared the same way over stretches of WINDOW samples, all channels together: the
  root mean square of the difference of the samples and its largest sample (a click), each held
  to FACTOR times the originals' own, the largest among the stretches within SOUND_REACH. A
  stretch the originals have the same must be the same; where they differ, a root mean square
  below QUIET and a largest sample below CREST times QUIET are not counted.
- Only the first video stream and the first audio stream are measured. Any other stream must be
  the same in all renders of the original, and then in the candidate.

What it does not hold, by its nature (a measure of distance): an element the original itself
draws or sounds by chance can be left out, or replaced by another of like size, and the film is
as near to an original as two originals are to each other; where the originals differ in a frame,
a change elsewhere in that frame is weighed against their difference and is not refused exactly.
Randomness that is one number for a whole render (the phase of a tone, the place of an object) is
measured by three draws of that number alone: where the three lie close, an honest fourth is
refused. Grey pictures and transparency are not measured rightly (product_video.magnitude).

The constants are written into each envelope, and ``judge`` uses the envelope's. What they gave
(the sample film with noise of a level a pixel in one scene; fifteen renders a size, every
envelope three of them make judging the twelve others: 5,460 verdicts a size): with each frame
held to its own three-render figure, 8 to 23 in 100 honest renders were refused at 384 by 192,
256 by 128, 128 by 64 and 64 by 32, and 69 at 32 by 16. With the frames around it (REACH 8) and
the whole film below SMALL blocks: none at 256 by 128, 2 in 10,000 at 384 by 192, and 2 to 5 in
1,000 at the sizes below 256 by 128. The mean difference of the pixels of an honest render never
lay above 1.33 times the originals' own, the largest block at most 1.9 times in a picture of 8
blocks and 1.5 in one of 288. A hiss in the sound: 13 in 100 refused with each stretch by itself,
2 in 1,000 with SOUND_REACH 4.
"""
from __future__ import annotations

import hashlib
import itertools
import re
from pathlib import Path

from . import product_video
from .product_video import TIMEOUT, ranges

SCHEMA = 2
KIND = "video-tolerance"
RENDERS = 3  # renders of the original an envelope is made of
BLOCK = 16  # pixels: the side of the blocks whose means are compared
FACTOR = 1.5  # how many times the originals' own difference a candidate's may be
STEP = 16  # levels of 8 bits: how far above FACTOR times the originals' largest pixel step a candidate's may lie
REACH = 8  # frames: a frame's own figure is the largest among the frames this near to it
SMALL = 256  # blocks a frame: below it the originals' own figure is the largest of the whole film
WINDOW = 1024  # samples: the stretch of sound that is measured as one
SOUND_REACH = 4  # stretches: a stretch's own figure is the largest among the stretches this near to it
QUIET = 0.001  # of full scale (-60 dB): a difference of sound below it is not counted where the originals differ
CREST = 4  # times QUIET: a largest sample below it is not counted where the originals differ

FIGURES = ("mean", "block", "pixels")  # of a frame's figures, those held to FACTOR times the originals' own


class Unstable(ValueError):
    """Renders of the original that differ in more than content: no tolerance is made of them."""


def _bytes(path):
    """The SHA-256 of a file's bytes: which file a reference is, without decoding it."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for piece in iter(lambda: file.read(1 << 20), b""):
            digest.update(piece)
    return digest.hexdigest()


def _timing(ours, theirs):
    """{stream: ranges of units} whose time or duration is not the same in two fingerprints' units."""
    found = {}
    for index in sorted(set(ours) | set(theirs), key=int):
        a, b = ours.get(index, []), theirs.get(index, [])
        apart = [number for number in range(min(len(a), len(b))) if a[number][:2] != b[number][:2]]
        if apart:
            found[index] = ranges(apart)
    return found


def _first(streams, kind):
    """The index of the first stream of a kind in a fingerprint's streams, or None."""
    return next((stream["index"] for stream in streams if stream.get("type") == kind), None)


def _largest(pairs, column):
    """Per unit, the largest figure of a column among measurements of the same units."""
    return [max(pair[number][column] for pair in pairs) for number in range(min(map(len, pairs)))]


def depth(pix_fmt):
    """How many bits a sample of a picture format has: 16 for the packed formats of 48 and 64 bits
    a pixel, the number a name ends with (yuv420p10le: 10), else 8. The levels of a pixel's step
    (product_video.magnitude with block 1) are of this depth."""
    name = str(pix_fmt or "")
    if re.match(r"(rgb|bgr|rgba|bgra|argb|abgr)(48|64)(le|be)?$", name):
        return 16
    found = re.search(r"(9|10|12|14|16)(le|be)$", name)
    return int(found.group(1)) if found else 8


def _bases(figures, reach):
    """Per unit, the largest of each column of ``figures`` among the units within ``reach`` of it
    (None: among all of them): the originals' own figures a unit is held to."""
    if not figures:
        return []
    columns = list(zip(*figures))
    if reach is None:
        return [[max(column) for column in columns]] * len(figures)
    return [[max(column[max(0, number - reach):number + reach + 1]) for column in columns]
            for number in range(len(figures))]


def envelope(paths, tools=None, timeout=TIMEOUT):
    """How far the renders of one original at ``paths`` (two or more, RENDERS for a job) are apart:

        {"schema": 2, "kind": "video-tolerance", "decoder": "ffmpeg <version>",
         "renders": how many, "block", "factor", "step", "reach", "small", "window", "sound_reach", "quiet",
         "crest": the constants it was made with,
         "references": [{"digest": the render's fingerprint, "sha256": of its bytes}, ...],
         "container", "streams": the facts every render has (a fingerprint's, without the units' digest),
         "units": {"<stream>": [[pts, duration, sha256 | None], ...]},   None: the renders differ in that unit
         "video": None | {"stream", "depth": bits a sample, "blocks": blocks a frame,
                          "frames": [[mean, block, pixels, step], ...]},   one row a frame, zeros where exact
         "audio": None | {"stream", "windows": [[rms, peak], ...]},      one pair a stretch of ``window`` samples
         "largest": {"mean", "step", "rms", "peak"}}                     the originals' own largest differences

    A frame's row is the largest among the pairs of renders of: the mean over its blocks of how far
    a block's mean is off, the largest such block, the mean difference of its pixels (all three in
    levels of 8 bits) and the largest step of one pixel (in levels of the picture's depth).
    ``largest.mean`` is the largest BLOCK of the film: how far the mean of one block of one frame
    lies from another render's at most.

    ``video`` is there when frames of the first video stream differ, ``audio`` when packets of the
    first audio stream do. Unstable when the renders differ in a fact of the container or a stream,
    in a number of units or a unit's time, or in a stream that is not measured. ValueError for
    fewer than two renders; MediaError as ``product_video.fingerprint`` has it."""
    found = tools if tools is not None else product_video.tools()
    paths = [Path(path) for path in paths]
    if len(paths) < 2:
        raise ValueError("An envelope is made of two or more renders of the original, not of %d" % len(paths))
    prints = [product_video.fingerprint(path, found, timeout) for path in paths]
    first = prints[0]
    for number, other in enumerate(prints[1:], 2):
        apart = product_video.facts(first, other)
        if apart or _timing(first["units"], other["units"]):
            raise Unstable("Render %d of the original differs from the first in more than content (%s): a tolerance "
                           "is for what the pictures and the sound hold, not for their structure or their times"
                           % (number, "a fact of the container or a stream" if apart else "the time of a unit"))
    units = {index: [[unit[0], unit[1], unit[2] if all(other["units"][index][number][2] == unit[2]
                                                       for other in prints[1:]) else None]
                     for number, unit in enumerate(listed)] for index, listed in first["units"].items()}
    measured = {"video": _first(first["streams"], "video"), "audio": _first(first["streams"], "audio")}
    for index, listed in units.items():
        if any(unit[2] is None for unit in listed) and int(index) not in measured.values():
            raise Unstable("Stream %s differs between the renders of the original, and only the first video stream "
                           "and the first audio stream are measured" % index)
    pairs = list(itertools.combinations(paths, 2))
    video = audio = None
    if measured["video"] is not None and any(unit[2] is None for unit in units[str(measured["video"])]):
        blocks = [product_video.magnitude(a, b, found, BLOCK, timeout) for a, b in pairs]
        pixels = [product_video.magnitude(a, b, found, 1, timeout) for a, b in pairs]
        picture = next(stream for stream in first["streams"] if stream["index"] == measured["video"])
        size = [value if type(value) is int and value > 0 else BLOCK for value in (picture.get("width"), picture.get("height"))]
        video = {"stream": measured["video"], "depth": depth(picture.get("pix_fmt")),
                 "blocks": max(1, size[0] // BLOCK) * max(1, size[1] // BLOCK),
                 "frames": [list(row) for row in zip(_largest(blocks, 0), _largest(blocks, 1),
                                                     _largest(pixels, 0), _largest(pixels, 1))]}
    if measured["audio"] is not None and any(unit[2] is None for unit in units[str(measured["audio"])]):
        sounds = [product_video.sound(a, b, found, WINDOW, timeout) for a, b in pairs]
        audio = {"stream": measured["audio"],
                 "windows": [list(pair) for pair in zip(_largest(sounds, 0), _largest(sounds, 1))]}
    return {"schema": SCHEMA, "kind": KIND, "decoder": first["decoder"], "renders": len(paths), "block": BLOCK,
            "factor": FACTOR, "step": STEP, "reach": REACH, "small": SMALL, "window": WINDOW,
            "sound_reach": SOUND_REACH, "quiet": QUIET, "crest": CREST,
            "references": [{"digest": print_["digest"], "sha256": _bytes(path)} for print_, path in zip(prints, paths)],
            "container": first["container"],
            "streams": [{key: value for key, value in stream.items() if key != "sha256"} for stream in first["streams"]],
            "units": units, "video": video, "audio": audio,
            "largest": {"mean": max((frame[1] for frame in video["frames"]), default=0.0) if video else 0.0,
                        "step": max((frame[3] for frame in video["frames"]), default=0) if video else 0,
                        "rms": max((window[0] for window in audio["windows"]), default=0.0) if audio else 0.0,
                        "peak": max((window[1] for window in audio["windows"]), default=0.0) if audio else 0.0}}


def _number(value, least=0):
    """Whether ``value`` is a number (no truth value) that is not below ``least``."""
    return type(value) in (int, float) and value >= least


def _rows(value, width):
    """Whether ``value`` is a list of rows of ``width`` numbers that are not below 0."""
    return isinstance(value, list) and all(isinstance(row, list) and len(row) == width and all(map(_number, row))
                                           for row in value)


def check(value):
    """``value`` if it is an envelope this version reads, with everything ``judge`` reads of it in
    its place (the units of every stream, a row for each frame of the measured picture, the
    constants as numbers); else a ValueError."""
    try:
        sound = (isinstance(value, dict) and value["schema"] == SCHEMA and value["kind"] == KIND
                 and isinstance(value["references"], list) and len(value["references"]) == value["renders"] >= 2
                 and all(isinstance(reference, dict) and isinstance(reference["sha256"], str)
                         for reference in value["references"])
                 and isinstance(value["units"], dict) and isinstance(value["streams"], list)
                 and all(isinstance(listed, list) and all(isinstance(unit, list) and len(unit) == 3 for unit in listed)
                         for listed in value["units"].values())
                 and all(_number(value[name]) and value[name] > 0 for name in ("block", "factor", "window"))
                 and all(_number(value[name]) for name in ("step", "quiet", "crest"))
                 and all(type(value[name]) is int and value[name] >= 0 for name in ("reach", "sound_reach", "small"))
                 and isinstance(value["largest"], dict)
                 and all(_number(value["largest"][name]) for name in ("mean", "step", "rms", "peak")))
        video, audio = (value["video"], value["audio"]) if sound else (None, None)
        if sound and video is not None:
            sound = (type(video["stream"]) is int and type(video["depth"]) is int and 8 <= video["depth"] <= 16
                     and type(video["blocks"]) is int and video["blocks"] >= 1 and _rows(video["frames"], 4)
                     and len(video["frames"]) == len(value["units"][str(video["stream"])]))
        if sound and audio is not None:
            sound = (type(audio["stream"]) is int and _rows(audio["windows"], 2)
                     and str(audio["stream"]) in value["units"])
    except (KeyError, TypeError, ValueError):
        sound = False
    if not sound:
        raise ValueError("This is no tolerance envelope of schema %d" % SCHEMA)
    return value


def _times(difference, own):
    """A difference as a multiple of the originals' own: (a number to order by, the number to tell).
    Where their own is 0, any difference is above every multiple: ordered last, told as None."""
    if own:
        return difference / own, difference / own
    return (float("inf"), None) if difference else (0.0, 0.0)


def judge(envelope, reference_paths, cand_path, tools=None, timeout=TIMEOUT):
    """Whether the candidate's render at ``cand_path`` is within the tolerance ``envelope`` of the
    original, whose renders are at ``reference_paths`` (the files the envelope was made of, in that
    order):

        {"within": bool,
         "structure": [...], "timing": {"<stream>": [[first, last], ...]},   as product_video.compare lists them
         "exact_frames_differ": [[first, last], ...],   frames every render of the original has the same
         "frames_outside": [[first, last], ...],        frames farther from the nearest original than allowed
         "exact_sound_differs": [[first, last], ...],   audio packets every render has the same
         "sound_outside": [[first, last], ...],         stretches of sound farther than allowed
         "other_streams_differ": [stream, ...],         streams that are not measured and are not the same
         "nearest": {"picture": None | number, "sound": None | number},   which render the candidate is held to (from 1)
         "worst": None | {"frame", "figure", "difference", "allowed", "times"},   the frame the most times above
         "worst_step": None | {"frame", "step", "allowed"},              the frame whose pixel step is the most above
         "worst_sound": None | {"window", "figure", "rms", "peak", "allowed", "times"},
         "largest": {"original": {"mean", "step", "rms", "peak"}, "candidate": {"mean", "step", "rms", "peak"}}}

    ``within`` is true exactly when every list is empty. With a finding in ``structure``, ``timing``
    or ``other_streams_differ`` nothing is measured: such a candidate is another film. The picture
    is held to ONE render of the original, the one with the smallest sum of the frames' mean block
    differences, and the sound to the one with the smallest sum of the stretches' squares. A frame
    the originals differ in is outside when one of its FIGURES (``worst`` names it: the mean over
    its blocks, its largest block, the mean of its pixels) is above ``factor`` times the originals'
    own, or its largest pixel step above ``factor`` times theirs plus ``step`` in the picture's
    depth; the originals' own is the largest among the frames within ``reach``, or among all
    frames where the picture has fewer than ``small`` blocks. A stretch of sound is outside when
    its root mean square is above ``factor`` times the originals' own and above ``quiet``, or its
    largest sample above ``factor`` times theirs and above ``crest`` times ``quiet``; their own is
    the largest among the stretches within ``sound_reach``. ``times`` is a difference as a multiple
    of the originals' own (None where that is 0 and the difference is not). ``largest`` is what
    the first line of a result says: the originals' own largest differences and the candidate's
    from its nearest original, ``mean`` being the largest block. Numbers only: no hash is in the
    answer.

    ValueError when ``envelope`` is none or the references are not the files it was made of;
    Incomparable when another decoder made it; MediaError as ``product_video.fingerprint`` has it."""
    found = tools if tools is not None else product_video.tools()
    check(envelope)
    references = [Path(path) for path in reference_paths]
    if len(references) != len(envelope["references"]) or any(
            _bytes(path) != reference["sha256"] for path, reference in zip(references, envelope["references"])):
        raise ValueError("The references are not the renders this envelope was made of, in their order")
    print_ = product_video.fingerprint(cand_path, found, timeout)
    if print_["decoder"] != envelope["decoder"]:
        raise product_video.Incomparable("The envelope was made by %s and the candidate is decoded by %s: only what "
                                         "one decoder made is compared" % (envelope["decoder"], print_["decoder"]))
    answer = {"within": False, "structure": product_video.facts(envelope, print_),
              "timing": _timing(envelope["units"], print_["units"]), "exact_frames_differ": [], "frames_outside": [],
              "exact_sound_differs": [], "sound_outside": [], "other_streams_differ": [],
              "nearest": {"picture": None, "sound": None}, "worst": None, "worst_step": None, "worst_sound": None,
              "largest": {"original": dict(envelope["largest"]),
                          "candidate": {"mean": 0.0, "step": 0, "rms": 0.0, "peak": 0.0}}}
    if answer["structure"] or answer["timing"]:
        return answer
    video = envelope["video"]["stream"] if envelope["video"] else _first(envelope["streams"], "video")
    audio = envelope["audio"]["stream"] if envelope["audio"] else _first(envelope["streams"], "audio")
    for index, listed in envelope["units"].items():
        theirs = print_["units"][index]
        exact = [number for number, unit in enumerate(listed) if unit[2] is not None and theirs[number][2] != unit[2]]
        if int(index) == video:
            answer["exact_frames_differ"] = ranges(exact)
        elif int(index) == audio:
            answer["exact_sound_differs"] = ranges(exact)
        elif exact:
            answer["other_streams_differ"].append(int(index))
    if answer["other_streams_differ"]:
        return answer
    theirs, factor = answer["largest"]["candidate"], envelope["factor"]
    if envelope["video"]:
        frames = envelope["video"]["frames"]
        loose = [number for number, unit in enumerate(envelope["units"][str(video)]) if unit[2] is None]
        blocks = [product_video.magnitude(path, cand_path, found, envelope["block"], timeout) for path in references]
        pixels = [product_video.magnitude(path, cand_path, found, 1, timeout) for path in references]
        if min(map(len, blocks + pixels)) < len(frames):
            raise product_video.MediaError("%s was measured for fewer frames than it has" % Path(cand_path).name)
        # ONE render of the original for the whole film: the nearest one frame by frame would let a film pass that
        # takes each frame from another render's draw.
        which = min(range(len(references)), key=lambda reference: sum(blocks[reference][number][0] for number in loose))
        answer["nearest"]["picture"] = which + 1
        own = _bases(frames, None if envelope["video"]["blocks"] < envelope["small"] else envelope["reach"])
        deeper = envelope["step"] * 2 ** (envelope["video"]["depth"] - 8)
        outside, most, over = [], -1.0, None
        for number in loose:
            figures = (blocks[which][number][0], blocks[which][number][1], pixels[which][number][0])
            step, allowed_step = pixels[which][number][1], factor * own[number][3] + deeper
            theirs["mean"], theirs["step"] = max(theirs["mean"], figures[1]), max(theirs["step"], step)
            if step > allowed_step or any(figure > factor * base for figure, base in zip(figures, own[number])):
                outside.append(number)
            for name, figure, base in zip(FIGURES, figures, own[number]):
                times = _times(figure, base)
                if times[0] > most:
                    most, answer["worst"] = times[0], {"frame": number, "figure": name, "difference": figure,
                                                       "allowed": factor * base, "times": times[1]}
            if over is None or step - allowed_step > over:
                over, answer["worst_step"] = step - allowed_step, {"frame": number, "step": step, "allowed": allowed_step}
        answer["frames_outside"] = ranges(outside)
    if envelope["audio"]:
        windows = envelope["audio"]["windows"]
        sounds = [product_video.sound(path, cand_path, found, envelope["window"], timeout) for path in references]
        if min(map(len, sounds)) < len(windows):
            raise product_video.MediaError("%s was measured for less sound than it has" % Path(cand_path).name)
        which = min(range(len(references)), key=lambda reference: sum(
            sounds[reference][number][0] ** 2 for number, (rms, _) in enumerate(windows) if rms))
        answer["nearest"]["sound"] = which + 1
        own, low = _bases(windows, envelope["sound_reach"]), (envelope["quiet"], envelope["crest"] * envelope["quiet"])
        outside, most = [], -1.0
        for number, (differs, _) in enumerate(windows):
            rms, peak = sounds[which][number]
            theirs["rms"], theirs["peak"] = max(theirs["rms"], rms), max(theirs["peak"], peak)
            # A stretch the originals have the same allows nothing; one they differ in, what they differ by around it.
            allowed = [max(factor * base, least) for base, least in zip(own[number], low)] if differs else [0.0, 0.0]
            if rms > allowed[0] or peak > allowed[1]:
                outside.append(number)
            for name, figure, base, limit in zip(("rms", "peak"), (rms, peak), own[number] if differs else (0.0, 0.0), allowed):
                times = _times(figure, base)
                if times[0] > most:
                    most, answer["worst_sound"] = times[0], {"window": number, "figure": name, "rms": rms, "peak": peak,
                                                             "allowed": limit, "times": times[1]}
        answer["sound_outside"] = ranges(outside)
    answer["within"] = not any(answer[name] for name in ("exact_frames_differ", "frames_outside",
                                                         "exact_sound_differs", "sound_outside"))
    return answer
