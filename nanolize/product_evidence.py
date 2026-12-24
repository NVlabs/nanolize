# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the report of a product job shows beside its tables: the worst frames of a render that was
compared at its pictures, with the pictures themselves; the lines of the original that never ran;
the passages its units repeat.

Three records, each read in ONE place here, by name and by type:

- the visual verdict of a command's output (``row["difference"]["visual"][output]``, which a
  comparison in visual mode writes) and the evidence pictures that comparison left in the job's
  directory. ``gathered`` takes the verdicts from the rows a delivery was decided by, ``shown``
  makes of them what a report says and names the pictures it holds, ``place`` writes those
  pictures into the report's site;
- ``coverage`` of a delivery's product block (the lines that never ran): ``coverage``;
- ``passages`` of that block (the passages files of several units repeat): ``passages``.

A report is public wherever its owner publishes it, so each of them is a whitelist: a number is
copied where it is one and is None otherwise, a name where it is an id or a path below the tree,
and nothing else of a record passes. What is malformed is left out, never guessed and never an
error: the verdicts themselves are the table of commands' (report_site._product), which refuses.

The pictures are frames of the film, the one thing here that is no number. A picture reaches a
report only where it is a regular file of the job's own evidence directory, its bytes have the
digest the row recorded, it is plainly one still PNG picture (``picture``: its header names a picture
a report holds, its picture data are exactly the rows of that header, it is no animation), and it
fits the report (MAX_PICTURE_BYTES, MAX_PICTURES_BYTES). The copy holds the chunks that make the
picture and no other, so no text a file carries beside its picture is in a report. A frame is shown
with all three of its pictures or with none; what is left out is counted, by why.

A delivery is often decided by an older comparison than the job's newest: a change that was
compared later and put back is no part of what is delivered. So each comparison keeps its pictures
in a folder of its own, below the folder of the command and of the output, and its verdict names
that folder (AT). The pictures are read where the row the delivery was decided by says they are.
A verdict that names no folder (a job that kept the newest comparison's pictures alone) is read
in the folder of the output itself. The name is the job's own: it is no part of a report, and
the paths of the pictures in a report's site do not hold it.

The pictures are in the report a job keeps on its own machine, and in no report that is published.
A report that holds pictures has a second form for publication (``published``): the same report
made from the same record without reading a picture, which names the frames by their numbers,
says of how many frames the comparison wrote pictures that it does not hold and where they are
shown, and holds no picture file. A site that holds a picture is refused where reports are
published (report_publication).
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import stat
import struct
import zlib
from pathlib import Path

from . import product_result, product_visual
from .public_view import _relative_path

KEY = "product_evidence"   # in the record a delivery hands its report: what ``gathered`` made
VISUAL = "visual"          # in a row's ``difference``: {output path: the visual verdict of that output}
DIRECTORY = "evidence"     # in a job's product directory: the pictures of its comparisons, by command and output
SITE = "evidence"          # in a report's site: the folder of the pictures it shows
# In a visual verdict: the folder of that comparison's pictures, below DIRECTORY / the command / the output's
# folder. One bare name, as _AT has it (a comparison writes the first digits of the commit it compared): no path.
AT = "evidence_at"
_AT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
# In a visual verdict: why the comparison could not write the pictures of its worst frames, a text of the job's
# own that may hold a path of its machine. A report says THAT it stands there (UNWRITTEN of an output), never it.
ERROR = "evidence_error"
UNWRITTEN = "unwritten"
# In a figure of a visual verdict: the code of why the figure was measured and is not held to its bound
# (product_visual.UNHELD: a quick command's flicker). Such a figure decides nothing: the verdict's ``within``,
# ``share`` and ``worst`` are of the figures that are held. A report says the code where it is one of those, and
# OTHER for anything else that stands there, with the words product_visual.UNHELD has for the code (``why``): a
# figure that is not held is never shown as one that is.
UNHELD = "unheld"
OTHER = "other"
# In what ``gathered`` made, as ``published`` hands it on: true where the report made of it is the copy for
# publication, which holds no picture. In that report, of each output: of how many frames the row names pictures
# (the comparison wrote them; the report a job keeps shows them, or counts the ones it leaves out, by why).
PUBLISHED = "published"
NOT_PUBLISHED = "not_published"
# The figures of a visual verdict, in the order a page lists them, and what each is in words: the ONE list a result
# names them by (product_result.VISUAL), so that a report has no name and no words of its own for a figure.
FIGURES = tuple(name for name, _ in product_result.VISUAL)
_WHAT = dict(product_result.VISUAL)
# The three pictures of a frame, in the order a row names their files and their digests.
SIDES = ("original", "candidate", "difference")
NAME = "frame-%d-%s.png"   # a picture's file: the frame's number from 0, and which of SIDES it is
# Why a film is not the encoding of its pictures, as a verdict's ``film.why`` says it.
NOT_HELD = ("re_encode_differs", "encoder_failed", "input_changed")
TIERS = product_result.TIERS[:2]  # the tiers of the commands whose evidence is shown (probe, full): never a hidden command's
MAX_FRAME = 10 ** 9 - 1    # the largest number of a frame a report names: nine digits, as its page and the run page read one
MAX_FRAMES = 5             # the worst frames a report names for one figure
MAX_RANGES = 20            # the ranges of frames outside a bound that a report lists for one figure
MAX_PATHS = 5              # the paths a report names of one list (pictures that are missing, inputs that changed)
MAX_SHOWN = 3              # the frames of one output a report shows pictures of
MAX_PICTURE_BYTES = 16 * 1024 * 1024    # of one picture
MAX_PICTURES_BYTES = 96 * 1024 * 1024   # of all pictures of one report (a site is published up to 128 MiB)
# Why a frame's pictures are not in a report: they are not the ones the row recorded any more (gone, replaced by
# a later comparison, no regular file), they are no pictures a report can hold (a row that names them in another
# way, a file that is no well-formed PNG), or they do not fit.
LEFT_OUT = ("changed", "unreadable", "too_large")
MAX_GROUPS = 200           # the groups of repeated passages a report lists
MAX_NAMES = 50             # the units or files a report names of one group
STATES = ("kept", "reverted", "unchanged")  # how a group of repeated passages ended
_COMMAND = re.compile(r"[a-z0-9][a-z0-9-]{0,39}\Z")
_UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")
_PICTURE = re.compile(r"[1-9][0-9]{0,5}x[1-9][0-9]{0,5}\Z")
_FORMAT = re.compile(r"[a-z][a-z0-9_]{0,31}\Z")  # the name of a pixel format
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_HEX = re.compile(r"[a-fA-F0-9]{40,64}\Z")  # as long as a digest: no name a report shows
_PNG = b"\x89PNG\r\n\x1a\n"
# What the header of a PNG picture may name, as the PNG standard lists it: {colour type: (the samples of a pixel,
# the bit depths a sample may have)}, for grey, RGB, a palette's index, grey with alpha and RGB with alpha.
_COLOURS = {0: (1, (1, 2, 4, 8, 16)), 2: (3, (8, 16)), 3: (1, (1, 2, 4, 8)), 4: (2, (8, 16)), 6: (4, (8, 16))}
# The longest side of a picture a report holds, in pixels: twice the width of an 8K frame. A header may name
# 2^31 - 1 pixels a side; one that names more than this names no frame of a film, only work for its reader.
MAX_SIDE = 16384
_ANIMATION = (b"acTL", b"fcTL", b"fdAT")  # the chunks of an animated PNG: a file that holds one is more than one picture

# What a report with these records says beside its tables (report_site.PRODUCT_METHODOLOGY).
FRAMES_SAID = (
    "Where a render was compared at its pictures, each figure is read frame by frame, and the frames where it read "
    "highest are named by their number in the order the encoder reads the pictures, the first being 0. What is "
    "named and shown of them is evidence for a reader. Nothing on this page confirms or decides anything.")
# Said where a report holds a picture, and where it is the copy for publication that left pictures out.
SHOWN_SAID = (
    "Pictures are shown of the worst frames of one figure of each output file, the figure that used the largest share "
    "of its bound, three frames at most, and a picture is shown only where its bytes are the ones the comparison "
    "recorded. The difference picture is the absolute difference of the two pictures multiplied by the stated number, "
    "so that an eye can find it: it is no measure.")
NOT_PUBLISHED_SAID = (
    "This is the copy of the report that is made for publication. A report that is published holds no picture of the "
    "film: the pictures the comparison wrote of the worst frames are shown only in the report the job keeps on the "
    "machine it ran on.")
PICTURES_SAID = (
    "Only ids of commands and units, counts, statuses, paths below the tree and the pictures of the frames shown are "
    "included. Those pictures are frames of the film itself: of each frame shown, the picture the original's render gave "
    "its encoder, the picture the delivered code's render gave it, and their difference. No reference digest or "
    "fingerprint, command line, environment value, absolute path or other media is. This is the report the job keeps "
    "on the machine it ran on: the copy of it that is made for publication holds none of these pictures.")
COVERAGE_SAID = (
    "The lines that never ran were counted on the original, before any author changed it, while the named commands "
    "rendered it. The lines counted are the lines that hold code (the lines a compiler or an interpreter counts), not "
    "every line of a file, and a file the counts say nothing of is not among them. The share says how much of a unit no "
    "render ran, not how much the job removed.")
# What the record of the passages says (product_result.passages), in its words: nothing of how often or when the
# job's order sends a group back, which the order decides and the record only counts.
PASSAGES_SAID = (
    "Repeated passages are stretches of code that files of two or more units repeat. For each group of them one author "
    "was asked to move the passages into one new shared file. A group is kept where the job holds that change, put back "
    "where the job took the change away again because it altered the product, and unchanged where its files are as they "
    "were found (its author changed nothing, or what it handed in was refused). A group can be sent back to its author, "
    "and it can be put back without having been sent back. A group's tokens are those of its files with its shared "
    "file, which is counted in no unit's row; they were counted when the layer of the groups was settled, while the "
    "units' rows are of the delivered code. Characters are counted outside white space, comments and blank "
    "lines, and what one copy of each passage would take away is an upper estimate, not a result.")


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _frame(value):
    """The number of a frame: a count of MAX_FRAME at most, else None. A number the report's page could not
    name is the number of no frame."""
    return value if _count(value) is not None and value <= MAX_FRAME else None


def _text(value):
    """Whether the text ``value`` can be written as UTF-8. A name that was read from a file system and is
    none cannot: it would keep a report's data from being written."""
    try:
        value.encode("utf-8")
    except UnicodeError:
        return False
    return True


def _measure(value):
    """A number that is no count (a reading, a bound, a share): finite and not below zero, else None."""
    return value if type(value) in (int, float) and 0 <= value < float("inf") else None


def _named(value, pattern):
    """Whether ``value`` is an id of the shape ``pattern`` allows, and no run of digits as long as a digest."""
    return isinstance(value, str) and bool(pattern.fullmatch(value)) and not _HEX.fullmatch(value)


def _below(value):
    """Whether ``value`` is a path below the tree that a report may name."""
    return _relative_path(value) and len(value) <= 240 and not _HEX.fullmatch(value) and _text(value)


def _paths(value, most=MAX_PATHS):
    return [name for name in value if _below(name)][:most] if isinstance(value, list) else []


def _entry(table, name):
    found = table.get(name) if isinstance(table, dict) else None
    return found if isinstance(found, dict) else {}


# What a report reads of the visual verdict of one output (_verdict, _figure, _facts, _entries), as {key: what is
# read of its value}: None for a plain value (_plain), a record of the same kind for the keys read of a record.
# The verdict's ``evidence`` is read entry by entry (_ENTRY_READ, the first MAX_SHOWN), and the folder it names
# (AT) as a name or as none (_handed).
def _yes(value):
    """What is handed over of a value that says yes by standing there (a figure's UNHELD): the text where it
    is one that can be written, True for anything else that is true, None for what says nothing. So what
    stands there is never lost on the way, whatever it is."""
    return value if isinstance(value, str) and value and _text(value) else True if value else None


_READ = {**dict.fromkeys(("within", "pictures", "share", "worst", "nearest", "missing")),
         "figures": dict.fromkeys(FIGURES, {**dict.fromkeys(("reading", "bound", "share", "frames", "outside", "own")), UNHELD: _yes}),
         "film": dict.fromkeys(("held", "why", "paths")),
         "facts": dict.fromkeys(("pictures", "picture", "pix_fmt", "readable")),
         "similarity": dict.fromkeys(("ssim", "vmaf"))}
_ENTRY_READ = dict.fromkeys(("figure", "frame", "files", "sha256", "gain"))


def _plain(value, depth=2):
    """``value`` where it is a plain value of a record: a truth value, a whole number, a number that is
    finite, text that can be written as UTF-8, nothing, or a list of such (``depth`` lists deep at
    most). Everything else is None."""
    if isinstance(value, (list, tuple)):
        return [_plain(item, depth - 1) for item in value] if depth > 0 else None
    if isinstance(value, str):
        return value if _text(value) else None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return value if type(value) in (bool, int) else None


def _picked(value, read):
    """Of the record ``value`` the keys ``read`` names, each as ``read`` says (_READ); None for what is
    no record."""
    if not isinstance(value, dict):
        return None
    return {key: _plain(value[key]) if below is None else below(value[key]) if callable(below) else _picked(value[key], below)
            for key, below in read.items() if key in value}


def _handed(verdict):
    """What a delivery hands over of the visual verdict of one output: the keys a report reads of it
    (_READ), each a plain value, and of its ``evidence`` the entries a report reads. Nothing else of
    the row is handed over, whatever it holds, and a number that is not finite or a text that cannot
    be written is None: a record is made into a report's identity and its data as it is, and nothing
    a row holds may keep the report from being made. The folder the verdict names (AT) is handed
    over where it is the bare name of one; anything else that stands there is handed over as False,
    which is no name either, so that what is no name is never taken for no word at all."""
    found, entries = _picked(verdict, _READ), verdict.get("evidence")
    if isinstance(entries, list):
        found["evidence"] = [_picked(entry, _ENTRY_READ) for entry in entries[:MAX_SHOWN]]
    if verdict.get(AT) is not None:
        found[AT] = verdict[AT] if isinstance(verdict[AT], str) and _AT.fullmatch(verdict[AT]) else False
    if verdict.get(ERROR) is not None:
        found[ERROR] = True  # that the comparison could not write its pictures: never the text that says why
    return found


def gathered(rows, contract, directory, declared):
    """What a delivery hands its report of the renders that were compared at their pictures, under KEY
    of the record the report is made from; None where no row holds a visual verdict (a job in another
    mode, renders that are all identical).

    ``rows``: {command id: the newest row that compared it on the delivered code} (product_result.rows:
    the rows the delivery was decided by); ``contract``: the job's sealed product contract;
    ``directory``: where the job keeps the evidence pictures of its comparisons (DIRECTORY in its
    product directory); ``declared``: the commands the delivery is held to, as [(id, tier)] in the
    order of its table of commands (product_result.declared, of which that table is made).

    The answer is {"directory", "commands": {id: {"tier", "outputs": {output: {"verdict": what a report
    reads of the row's record of that output (_handed), "picture", "pictures": the size and the number
    of the reference's pictures, as the contract sealed them}}}}}. The commands are those of
    ``declared`` whose tier is one a report shows evidence of (TIERS), in that order, each with the
    tier ``declared`` gives it and never the row's own word: so the frames of a report are of the
    commands its own table shows, in its order, and of none the table hides or does not have. An
    output whose path is none a report names is left out.

    It is the job's own record, private as the rows are: ``shown`` makes of it what a report says. The
    verdict of a row says where the pictures of ITS comparison lie (AT), so the pictures a report
    shows are those of the comparison the delivery was decided by, whatever was compared after it."""
    found = {}
    for pair in declared if isinstance(declared, (list, tuple)) else ():
        name, tier = pair if isinstance(pair, (list, tuple)) and len(pair) == 2 else (None, None)
        if tier not in TIERS or not _named(name, _COMMAND) or name in found:
            continue
        verdicts = _entry(_entry(rows, name), "difference").get(VISUAL)
        sealed = _entry(_entry(_entry(_entry(contract, "commands"), name), "reference"), VISUAL)
        outputs = {output: {"verdict": _handed(verdict), **{key: _plain(_entry(sealed, output).get(key)) for key in ("picture", "pictures")}}
                   for output, verdict in (verdicts.items() if isinstance(verdicts, dict) else ()) if _below(output) and isinstance(verdict, dict)}
        if outputs:
            found[name] = {"tier": tier, "outputs": outputs}
    text = str(directory)
    return {"directory": text if _text(text) else None, "commands": found} if found else None


def _figure(value):
    """One figure of a verdict: its largest reading, its bound and the share of the bound that is, the
    frames where it read highest (the worst first, MAX_FRAMES at most), the ranges of frames above the
    bound (MAX_RANGES at most) with how many frames they hold together, and the original's own largest
    reading where the bound was widened by it (else None).

    A figure that was measured and is not held to its bound (the record says so under UNHELD) has its
    reading, its bound, its share and its worst frames as they were measured, and no frame outside
    its bound, whatever the record lists: it decides nothing. It says why it is not held: the code
    where it is one of product_visual.UNHELD, with that module's words for it (``why``), and OTHER
    without words for anything else that stands there."""
    frames, ranges, code = value.get("frames"), value.get("outside"), value.get(UNHELD)
    known = isinstance(code, str) and code in product_visual.UNHELD
    free = {UNHELD: code if known else OTHER, "why": product_visual.UNHELD[code] if known else None} if code else {}
    ranges = [[pair[0], pair[1]] for pair in ranges if isinstance(pair, (list, tuple)) and len(pair) == 2
              and _frame(pair[0]) is not None and _frame(pair[1]) is not None and pair[0] <= pair[1]] if isinstance(ranges, list) and not free else []
    return {**{key: _measure(value.get(key)) for key in ("reading", "bound", "share")},
            "frames": [frame for frame in frames if _frame(frame) is not None][:MAX_FRAMES] if isinstance(frames, list) else [],
            "outside": ranges[:MAX_RANGES], "frames_outside": sum(last - first + 1 for first, last in ranges),
            "own": _measure(value.get("own")), **free}


def _facts(value):
    """Where the delivered code's pictures are of another kind than the original's, each fact as [the
    original's, the delivered code's]: how many pictures, their size, their pixel format, whether they
    can be read. A fact of another shape is left out."""
    readers = {"pictures": lambda item: _count(item) is not None,
               "picture": lambda item: isinstance(item, str) and bool(_PICTURE.fullmatch(item)),
               "pix_fmt": lambda item: isinstance(item, str) and bool(_FORMAT.fullmatch(item)),
               "readable": lambda item: type(item) is bool}
    return {name: list(value[name]) for name, known in readers.items()
            if isinstance(value.get(name), (list, tuple)) and len(value[name]) == 2 and all(known(item) for item in value[name])}


def _verdict(value):
    """What a report says of the visual verdict of one output, by name and type. This is the ONE reader
    of the names a comparison writes there. Every key but ``within`` and ``film`` may be missing: a
    verdict that was not measured (the pictures are of another kind, a picture is missing, an input of
    the encoder changed) has no figures.

    - ``within``: whether every figure that is held is within its bound in every frame, and the film
      is held;
    - ``measured``: how many frames were measured; ``share``: the largest share of a bound a figure
      that is held used; ``worst``: that figure's name (a figure that is not held, _figure, is none
      of the three's);
    - ``figures``: {name: what the figure is in words (``what``: product_result.VISUAL's), then _figure} for the
      names of FIGURES the verdict holds, in that order;
    - ``film``: whether the film is what the original's encoder makes of the delivered code's pictures
      (``held``), where it is not why (one of NOT_HELD) and the inputs of the encoder that changed;
    - ``missing``: pictures the delivered code's render did not write; ``facts``: _facts;
    - ``nearest``: which render of the original (from 1) the delivered code's was nearest to;
    - ``similarity``: two common measures of the two films, which decide nothing (None where not taken)."""
    film, similarity = _entry(value, "film"), value.get("similarity")
    return {"within": value["within"] if type(value.get("within")) is bool else None,
            "measured": _count(value.get("pictures")), "share": _measure(value.get("share")),
            "worst": value["worst"] if value.get("worst") in FIGURES else None,
            "figures": {name: {"what": _WHAT[name], **_figure(found)} for name in FIGURES
                        if isinstance(found := _entry(value, "figures").get(name), dict)},
            "film": {"held": film["held"] if type(film.get("held")) is bool else None,
                     "why": film["why"] if film.get("why") in NOT_HELD else None, "paths": _paths(film.get("paths"))},
            "missing": _paths(value.get("missing")), "facts": _facts(_entry(value, "facts")),
            "nearest": _count(value.get("nearest")) or None,
            "similarity": {key: _measure(similarity.get(key)) for key in ("ssim", "vmaf")} if isinstance(similarity, dict) else None}


def _chunk(kind, data=b""):
    """One chunk of a PNG file: its length, its type, its data and its checksum."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _header(data):
    """(width, height, bit depth, colour type) of the header ``data`` of a PNG picture a report holds, else
    None: 13 bytes, each side from 1 to MAX_SIDE pixels, a colour type with a bit depth the standard
    allows it (_COLOURS), the one compression and the one filter method there are, and no interlacing.
    An interlaced picture is refused: the comparison writes none, and without interlacing the bytes of
    a picture's rows follow from its header alone (_rows)."""
    if len(data) != 13:
        return None
    width, height, depth, colour, compression, filtering, interlace = struct.unpack(">IIBBBBB", data)
    if (not 1 <= width <= MAX_SIDE or not 1 <= height <= MAX_SIDE or depth not in _COLOURS.get(colour, (0, ()))[1]
            or compression or filtering or interlace):
        return None
    return width, height, depth, colour


def _transparency(data, colour, depth, colours):
    """Whether ``data`` is the transparency chunk the standard gives a picture of that colour type: one byte
    for each of at most ``colours`` colours of its palette (colour type 3); else one sample of 16 bits
    that fits the bit depth for grey, three for RGB."""
    if colour == 3:
        return 1 <= len(data) <= colours
    return len(data) == 2 * _COLOURS[colour][0] and all(
        sample < 1 << depth for sample in struct.unpack(">%dH" % (len(data) // 2), data))


def _rows(data, width, height, depth, colour):
    """Whether ``data`` is ONE zlib stream of exactly the rows of a picture with that header, each row one
    byte that names its filter (0 to 4) and then the bytes of ``width`` pixels, with nothing behind the
    stream's end. The stream is inflated a piece at a time, of MAX_PICTURE_BYTES at most, so that no
    more of the rows than that is ever held, and never further than one byte beyond the rows, so that
    no file makes its reader inflate more than its header names."""
    row = 1 + (width * _COLOURS[colour][0] * depth + 7) // 8
    rows, took, inflater = height * row, 0, zlib.decompressobj()
    try:
        while data and not inflater.eof:
            piece = inflater.decompress(data, min(MAX_PICTURE_BYTES, rows + 1 - took))
            if max(piece[-took % row::row], default=0) > 4:  # the first byte of each row that begins in this piece
                return False
            data, took = inflater.unconsumed_tail, took + len(piece)
            if took > rows:
                return False
    except zlib.error:
        return False
    return inflater.eof and took == rows and not inflater.unused_data


def picture(raw):
    """The bytes of the PNG picture ``raw`` as a report holds it, or None for what is not plainly one still
    picture of that format:

    - the signature, then chunks that each have their length, their type and their checksum: the header
      first and once, the end last, empty, and nothing after it;
    - a header a report holds (_header), and no chunk of an animation: a copy of its first picture
      would be another picture than the file shows;
    - picture data in chunks that follow one another and are together exactly the rows the header
      names (_rows);
    - the palette of a palette picture (colour type 3: once, 1 to as many colours of three bytes as the
      bit depth can name) and the transparency of a picture that has no alpha channel (at most once,
      behind the palette, _transparency), both before the picture data.

    The copy is written anew of these and of nothing else: the header, the palette, the transparency,
    the picture data as one chunk, the end. Every other chunk is left out, whatever its type and whatever
    it holds: a gamma, a pixel size or a colour space as much as a text, a time, a camera's record or a
    colour profile with its names. So a file brings nothing into a report beside its picture: no chunk
    the picture does not need, and in the chunks it needs no byte more than the picture has. The picture
    data are the file's own bytes, checked and not compressed again: the copy of a picture the comparison
    wrote (product_visual._picture) is that file, byte for byte."""
    if raw[:len(_PNG)] != _PNG:
        return None
    at, header, palette, clear, data, ended = len(_PNG), None, b"", b"", [], False
    while len(raw) - at >= 12:
        length, kind = struct.unpack_from(">I4s", raw, at)
        end = at + 12 + length
        if end > len(raw) or zlib.crc32(raw[at + 4:end - 4]) != struct.unpack_from(">I", raw, end - 4)[0]:
            return None
        body = raw[at + 8:end - 4]
        if (kind == b"IHDR") != (header is None) or kind in _ANIMATION:
            return None
        if kind == b"IHDR":
            header, named = body, _header(body)
            if named is None:
                return None
            width, height, depth, colour = named
        elif kind == b"IDAT":
            if ended:  # another chunk stands between two chunks of picture data
                return None
            data.append(body)
        elif kind == b"IEND":
            data = b"".join(data)
            if length or end != len(raw) or (colour == 3 and not palette) or not _rows(data, width, height, depth, colour):
                return None
            return b"".join((_PNG, _chunk(b"IHDR", header), palette and _chunk(b"PLTE", palette),
                             clear and _chunk(b"tRNS", clear), _chunk(b"IDAT", data), _chunk(b"IEND")))
        else:
            ended = bool(data)
            if kind == b"PLTE" and colour == 3:
                if palette or data or len(body) % 3 or not 1 <= len(body) // 3 <= 1 << depth:
                    return None
                palette = body
            elif kind == b"tRNS" and colour in (0, 2, 3):
                if clear or data or not _transparency(body, colour, depth, len(palette) // 3):
                    return None
                clear = body
        at = end
    return None


def _copy(path, digest):
    """(the bytes a report holds of the picture at ``path``, None), or (None, why it holds none: one of
    LEFT_OUT). The file is read without following a link, and its bytes must have the SHA-256 ``digest``
    before anything is made of them. ``path`` is None where the job has no such folder of its own."""
    raw = None
    try:
        if path is not None and stat.S_ISREG(path.lstat().st_mode):
            with os.fdopen(os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)), "rb") as stream:
                if stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raw = stream.read(MAX_PICTURE_BYTES + 1)
    except OSError:
        raw = None
    if raw is not None and len(raw) > MAX_PICTURE_BYTES:
        return None, "too_large"
    if raw is None or hashlib.sha256(raw).hexdigest() != digest:
        return None, "changed"
    made = picture(raw)
    return (made, None) if made is not None else (None, "unreadable")


def _entries(entries, at=None):
    """The frames a verdict names pictures of, as [(the entry, the frame's number, the names of its three
    files, their digests)], and how many of its entries name none a report can hold. ``entries``: the
    verdict's ``evidence``, of which the first MAX_SHOWN are read. The files' names are made here from
    the frame's number, never taken from the row, and an entry counts only where the row names exactly
    those, one of FIGURES, three digests, and a frame no earlier entry named. ``at``: what the verdict
    says under AT of the folder its pictures lie in (None: nothing). A value that is no bare name of a
    folder (_AT) names no place a report reads, so none of the verdict's entries names pictures a
    report can hold. No file is read."""
    found, unreadable, taken = [], 0, set()
    if at is not None and not (isinstance(at, str) and _AT.fullmatch(at)):
        return found, len(entries[:MAX_SHOWN]) if isinstance(entries, list) else 0
    for entry in entries[:MAX_SHOWN] if isinstance(entries, list) else ():
        frame = _frame(entry.get("frame")) if isinstance(entry, dict) else None
        names = [NAME % (frame, side) for side in SIDES] if frame is not None else None
        digests = entry.get("sha256") if frame is not None else None
        if (frame is None or frame in taken or entry.get("figure") not in FIGURES or entry.get("files") != names
                or not isinstance(digests, list) or len(digests) != len(SIDES)
                or not all(isinstance(digest, str) and _DIGEST.fullmatch(digest) for digest in digests)):
            unreadable += 1
            continue
        taken.add(frame)
        found.append((entry, frame, names, digests))
    return found, unreadable


def _frames(base, command, output, entries, room, at=None):
    """The frames of one output that a report shows pictures of: (what it says of each, {the path of a
    picture in the report's site: its bytes}, how many frames were left out by why (LEFT_OUT), the room
    that is left). ``entries``: the verdict's ``evidence`` (_entries); ``base``: the job's evidence
    directory; ``room``: the bytes the report still holds; ``at``: what the verdict says under AT.

    In the job the pictures lie in the folder of the command and of the first 16 hexadecimal digits of
    the SHA-256 of the output's path, and there in the folder the verdict names (``at``), which holds
    the pictures of that comparison alone; a verdict that names none is read in the output's folder
    itself. In the site they lie in a folder of the command and of the same digits, whichever
    comparison they are of: a report holds one comparison's pictures of an output, and no name the
    job gave a comparison."""
    folder = hashlib.sha256(output.encode("utf-8")).hexdigest()[:16]
    named, unreadable = _entries(entries, at)
    shown, files, left = [], {}, {**dict.fromkeys(LEFT_OUT, 0), "unreadable": unreadable}
    parts = (command, folder) if at is None else (command, folder, at)
    try:
        # The evidence directory is a directory of the job's own, and no link to one: what lies above it is
        # the machine's business (a job's directory often stands behind a link), what lies in it is the job's.
        home = base.resolve().joinpath(*parts) if base is not None and named and stat.S_ISDIR(base.lstat().st_mode) else None
        if home is not None and base.joinpath(*parts).resolve() != home:
            home = None  # a link on the way: not the folder the job's own directory holds under these names
    except (OSError, RuntimeError, ValueError):
        home = None  # no such directory, a link that leads to itself, a name no file system takes
    for entry, frame, names, digests in named:
        copies = [_copy(home / name if home is not None else None, digest) for name, digest in zip(names, digests)]
        made, why = [copy for copy, _ in copies], next((reason for _, reason in copies if reason), None)
        if why is None and sum(map(len, made)) > room:
            why = "too_large"
        if why is not None:
            left[why] += 1
            continue
        room -= sum(map(len, made))
        placed = ["/".join((SITE, command, folder, name)) for name in names]
        files.update(zip(placed, made))
        gain = _measure(entry.get("gain"))
        shown.append({"figure": entry["figure"], "frame": frame, "gain": gain if gain else None, **dict(zip(SIDES, placed))})
    return shown, files, left, room


def _reduced(record):
    """(what a report says of the record ``gathered`` made, {the path of a picture in the report's site:
    its bytes}); (None, {}) for no record, and for one none of whose commands a report shows.

    The commands stand in the record's order, each with its outputs by path: of an output its path, the
    size and the number of the reference's pictures, its verdict (_verdict), the frames it shows
    pictures of (_frames: ``frames``) and how many it does not, by why (``left_out``). A command that is
    hidden, or whose tier is not known, is not shown at all: nothing of a hidden command is ever told
    but how its comparison ended.

    A record that says it is the published one (PUBLISHED: ``published``) gives the copy of the report
    that is made for publication. No picture is read for it and none is held: each output has no frame
    with pictures, and says under NOT_PUBLISHED how many frames the row names pictures of."""
    listed = record.get("commands") if isinstance(record, dict) else None
    directory = record.get("directory") if isinstance(record, dict) else None
    away = isinstance(record, dict) and record.get(PUBLISHED) is True
    base = Path(directory) if isinstance(directory, str) and directory and not away else None
    commands, files, room = [], {}, MAX_PICTURES_BYTES
    for name, entry in listed.items() if isinstance(listed, dict) else ():
        if not _named(name, _COMMAND) or not isinstance(entry, dict) or entry.get("tier") not in TIERS:
            continue
        outputs, given = [], entry.get("outputs") if isinstance(entry.get("outputs"), dict) else {}
        for output in sorted(path for path in given if isinstance(path, str) and _below(path)):
            said = given[output] if isinstance(given[output], dict) else {}
            verdict = said.get("verdict")
            if not isinstance(verdict, dict):
                continue
            if away:
                named, unreadable = _entries(verdict.get("evidence"), verdict.get(AT))
                frames, left = [], {**dict.fromkeys(LEFT_OUT, 0), "unreadable": unreadable}
            else:
                frames, held, left, room = _frames(base, name, output, verdict.get("evidence"), room, verdict.get(AT))
                files.update(held)
            size = said.get("picture")
            outputs.append({"output": output, "picture": size if isinstance(size, str) and _PICTURE.fullmatch(size) else None,
                            "pictures": _count(said.get("pictures")), **_verdict(verdict), "frames": frames, "left_out": left,
                            **({UNWRITTEN: True} if verdict.get(ERROR) is not None else {}),
                            **({NOT_PUBLISHED: len(named)} if away else {})})
        if outputs:
            commands.append({"id": name, "outputs": outputs})
    return ({"commands": commands}, files) if commands else (None, {})


def published(record):
    """The record a delivery hands its report (``record``), as the copy of that report for publication
    is made from it; None where ``record`` holds nothing ``gathered`` made, whose report holds no
    picture and is published as it is.

    A report that is published holds no picture of the film. In the answer the part ``gathered`` made
    names no directory and says that it is the published one (PUBLISHED), so that the report made from
    it reads no picture and holds none (_reduced); everything else of the record is as it was, and the
    report says what the job's own says, the frames by their numbers."""
    found = record.get(KEY) if isinstance(record, dict) else None
    return {**record, KEY: {**found, "directory": None, PUBLISHED: True}} if isinstance(found, dict) else None


def shown(record):
    """What a report says of the renders that were compared at their pictures (``record``: gathered's,
    or what ``published`` made of it), with the paths in the report's site of the pictures it shows;
    None where there is nothing to show."""
    return _reduced(record)[0]


def place(said, record, destination):
    """Write into the report site at ``destination`` every picture ``said`` names (``said``: shown's
    answer as the report's data holds it; ``record``: the record it was made of), and answer their paths
    in the site. The pictures are read and checked again, as shown read them: one that is not there any
    more as it was refuses the site (ValueError), so no report names a picture it does not hold."""
    wanted = [frame[side] for command in (said or {}).get("commands", []) for output in command["outputs"]
              for frame in output["frames"] for side in SIDES]
    files = _reduced(record)[1] if wanted else {}
    if set(wanted) - set(files):
        raise ValueError("An evidence picture of the report changed while the report was made")
    for name in wanted:
        target = Path(destination) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[name])
    return wanted


def coverage(value):
    """What a report says of the lines of the original that never ran (``coverage`` of a delivery's
    product block), or None for no record: the commands whose render of the original was counted,
    over all units the lines that hold code and those of them that never ran, and for each unit its
    files, how many of them the counts say something of, its lines that hold code and those that
    never ran. A number that is none is None; a unit without an id of its own is left out."""
    if not isinstance(value, dict):
        return None
    named, units = value.get("commands"), value.get("units")
    rows = []
    for name, unit in units.items() if isinstance(units, dict) else ():
        if _named(name, _UNIT) and isinstance(unit, dict):
            rows.append({"id": name, **{key: _count(unit.get(key)) for key in ("files", "spoken", "counted", "never")}})
    return {"commands": [name for name in named if _named(name, _COMMAND)] if isinstance(named, list) else [],
            "counted": _count(value.get("counted")), "never": _count(value.get("never")), "units": rows}


def _tokens(value):
    return {key: _count(value.get(key)) for key in ("before", "after")} if isinstance(value, dict) else None


def passages(value):
    """What a report says of the passages the job's units repeat (``passages`` of a delivery's product
    block), or None for no record (a job that never took the step): how many groups the job found,
    kept, put back and found unchanged, how many it sent back to their author, whether the step was
    settled, the characters it counted, and the first MAX_GROUPS groups, each with its id, its units
    (the host first), its host, its shared file, its files, its characters, how it ended (one of
    STATES, else None), its repairs and its tokens before and after. Ids as a unit's, paths below
    the tree; a group without an id of its own is left out. Of a group's units and of its files the
    first MAX_NAMES are named, and beside each list stands how many the group has (``units_count``,
    ``files_count``), so that a page never takes the length of a list that was cut for the number."""
    if not isinstance(value, dict):
        return None
    groups, seen, listed = [], set(), value.get("groups") if isinstance(value.get("groups"), list) else []
    for group in listed:
        if not isinstance(group, dict) or not _named(group.get("id"), _UNIT) or group["id"] in seen:
            continue
        seen.add(group["id"])
        units = [name for name in group["units"] if _named(name, _UNIT)] if isinstance(group.get("units"), list) else []
        files = _paths(group.get("files"), None)
        groups.append({"id": group["id"], "units": units[:MAX_NAMES], "units_count": len(units),
                       "host": group["host"] if _named(group.get("host"), _UNIT) else None,
                       "file": group["file"] if _below(group.get("file")) else None,
                       "files": files[:MAX_NAMES], "files_count": len(files),
                       "repeated": _count(group.get("repeated")), "saves": _count(group.get("saves")),
                       "state": group["state"] if group.get("state") in STATES else None,
                       "repairs": _count(group.get("repairs")), "tokens": _tokens(group.get("tokens"))})
    return {**{key: _count(value.get(key)) for key in ("found", "kept", "reverted", "unchanged", "sent_back")},
            "settled": value["settled"] if type(value.get("settled")) is bool else None,
            **{key: _count(value.get(key)) for key in ("characters", "repeated", "saves", "left_out")},
            "tokens": _tokens(value.get("tokens")), "groups": groups[:MAX_GROUPS],
            **({"groups_not_listed": len(groups) - MAX_GROUPS} if len(groups) > MAX_GROUPS else {})}


def _listed(said, block):
    """``said`` (shown's answer) held to the report's own table of commands (``commands`` of ``block``,
    which report_site._product shows): the commands that table lists under a tier a report shows
    evidence of (TIERS), in the table's order; None where none is left. A delivery hands over what
    its table lists (gathered), so nothing is taken away from its report here. But whatever a record
    beside a block says, a report shows frames of no command its own table does not have, or hides."""
    table, found = block.get("commands"), {command["id"]: command for command in said["commands"]} if said else {}
    order = [row.get("id") for row in table if isinstance(row, dict) and row.get("tier") in TIERS] if isinstance(table, list) else []
    commands = [found.pop(name) for name in order if isinstance(name, str) and name in found]
    return {"commands": commands} if commands else None


def beside(block, record=None):
    """The keys a product report holds beside what report_site._product passes of a delivery's block,
    each only where it is on record: ``evidence`` (shown, of ``record``: what the delivery handed over
    under KEY, of the commands the block's own table shows: _listed), ``coverage`` and ``passages``
    (of ``block``). A delivery without any of them gives {}, and its report is the one it always was."""
    block = block if isinstance(block, dict) else {}
    found = {"evidence": _listed(shown(record), block), "coverage": coverage(block.get("coverage")), "passages": passages(block.get("passages"))}
    return {key: value for key, value in found.items() if value is not None}


def methodology(sentences, said):
    """What a product report says beside its tables (``sentences``: report_site.PRODUCT_METHODOLOGY),
    for a report that holds ``said`` (beside's answer): a paragraph for each record it shows, and, where
    it holds pictures, what they are and, in place of the last paragraph (that no media is included),
    the one that says that frames of the film are. The copy of a report for publication holds none:
    it keeps the last paragraph, and says where the pictures it left out are. A report without any of
    the records says ``sentences`` as they are."""
    evidence = said.get("evidence")
    outputs = [output for command in evidence["commands"] for output in command["outputs"]] if evidence else []
    pictures, away = any(output["frames"] for output in outputs), any(output.get(NOT_PUBLISHED) for output in outputs)
    return [*sentences[:-1], *([FRAMES_SAID] if evidence else []), *([SHOWN_SAID] if pictures else []),
            *([NOT_PUBLISHED_SAID] if away else []), *([COVERAGE_SAID] if said.get("coverage") else []),
            *([PASSAGES_SAID] if said.get("passages") else []), PICTURES_SAID if pictures else sentences[-1]]
