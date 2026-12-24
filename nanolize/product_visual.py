# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How far two sets of pictures are apart, in figures a person can picture: what visual mode holds.

A product job in visual mode does not ask a candidate for the original's film bit for bit. It
holds the PICTURES the encoder reads to fixed bounds, and the film to those pictures. This module
is the measuring half: it packs a render's picture files into one file, measures two such files
(or two films) frame by frame, and says whether the readings are within their bounds. It knows
nothing of jobs or renders.

**The five figures of a frame** (FIGURES), each in levels of 8 bits (of 255) of the pictures' own
red, green and blue values, and of their transparency where a picture has it. Each figure but
``far_pixels`` is that of the channel where it is greatest:

- ``largest_block``: the picture is cut into blocks of BLOCK by BLOCK pixels and each block's mean
  is taken on both sides; the largest difference of the two means among the frame's blocks. A
  change of a region stays in it, noise of a level a pixel nearly vanishes.
- ``mean_block``: the mean of those differences over the frame's blocks.
- ``mean_pixel``: the mean absolute difference of the pixels.
- ``far_pixels``: the PERCENT of the frame's pixels that differ by FAR levels or more in any of
  their channels. It is counted over the pixels, not the channels: a pixel is one far pixel
  however many of its channels are that far apart, and pixels that are far in different channels
  are all counted.
- ``flicker``: per block, the signed difference (the candidate's mean less the reference's) of this
  frame less that of the frame before; the largest absolute value among the blocks, 0 for the
  first frame. A difference that stands still is not flicker; one that comes and goes is.

BOUNDS has the bound of each figure by version; ``limits`` widens a bound to FACTOR times what the
original's own renders read against each other, and ``judge`` holds every frame to them. A reading
equal to its bound is within. A figure can be measured without being held: its limit then says why
(``unheld``, a code of UNHELD), its reading is recorded as every figure's is, and it decides nothing.

**How they are measured.** One run of ffmpeg decodes both sides and brings each to planes of 16
bits without a colour conversion: the planes of an RGB picture are taken as they are (never
through YUV, which mixes the channels and moves the ends of the scale), 8-bit values times LEVEL,
so that a level of 8 bits is LEVEL units whatever the depth of a picture and a 16-bit picture is
measured at its own depth. A grey picture is its one plane, a picture without transparency is
opaque beside one that has it, and a film that is not RGB is converted by ffmpeg first. The block
means are taken by area scaling at 16 bits, as product_video.magnitude takes them: a picture
whose size is no multiple of BLOCK is cut into as many blocks as fit each way, all of one size
(1920 by 1080 pixels: 120 by 67 blocks of 16 by 16.1 pixels), a pixel that lies in two of them
counted in each by its share. ffmpeg writes the blocks' means of each side, of the absolute
difference and of a picture that is white where a pixel is far (where the largest of the absolute
differences of its channels is FAR levels or more), and the figures are worked out here from
those whole numbers, so the signed differences that ``flicker`` needs are exact. A
reading is right to about 0.004 of a level (each block's mean is rounded to a unit); where a
picture is not whole blocks, ffmpeg's scaler gives the pixels shares that are even to within
half a percent, and ``mean_pixel`` and ``far_pixels`` are right to that. Pictures with a side of
fewer than BLOCK pixels are not measured.

**Packing.** ``pack`` writes a render's picture files, in the order given, into one lossless video
file (FFV1 in NUT) that holds every sample as the picture has it, so that a render's pictures are
kept and measured as one file. A candidate's picture file is hostile input: its bytes are read by
this process and handed to ffmpeg on its standard input, where they are read only as the one
still-picture format the first picture was probed as, never by a name and never by a demuxer that
follows names inside a file. Each file must be exactly one picture, of the first one's size and
kind (ffmpeg would scale a picture of another size to the first one's without a word), and what
ffmpeg cut the bytes into is checked against the files. Version 1 packs PNG files (PACKS) of
BLOCK pixels a side or more (FFV1 keeps nothing of a picture with a side of fewer than 4 pixels).

The programs are started as product_video starts them (its limits, its clean environment); the
one that packs may write one file, the target, of a size that the pictures' own bound.
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import zlib
from array import array
from pathlib import Path

from . import product_video
from .product_video import MediaError, TIMEOUT, ranges

VERSION = 1
FIGURES = ("largest_block", "mean_block", "mean_pixel", "far_pixels", "flicker")
BOUNDS = {1: {"largest_block": 2.0, "mean_block": 0.5, "mean_pixel": 1.0, "far_pixels": 0.5, "flicker": 2.0}}
BLOCK = 16  # pixels: the side of a block
FAR = 8  # levels of 8 bits: a pixel that differs by this much or more is far
FACTOR = 1.5  # times the originals' own reading a bound is widened to
# Why a figure is measured and not held to its bound, by the code its limit carries (``unheld``).
UNHELD = {"probe": "a quick command's pictures may be a sample of the film's frames, and what changes between two "
                   "frames that are not neighbours is no flicker"}
WORST = 5  # frames a figure names as its worst
GAIN = 32  # times a difference is brighter in the difference picture of ``evidence``: a far channel is at its brightest
LEVEL = 257  # units of 16 bits in a level of 8 bits (65535 / 255)
# What ``pack`` writes a picture's samples as, by the picture's own pixel format (ffprobe's names): each
# a conversion that moves or copies samples and changes none (held by the tests, value by value).
SAMPLES = {"rgb24": "bgr0", "rgba": "bgra", "rgb48be": "gbrp16le", "rgba64be": "gbrap16le", "gray": "gray",
           "gray16be": "gray16le", "ya8": "ya8", "ya16be": "gbrap16le", "pal8": "bgra", "monob": "gray"}
# 8-bit RGB pixel formats without and with transparency, whose planes ``measure`` copies out of the pixels.
_PLAIN = ("rgb24", "bgr24", "rgb0", "bgr0", "0rgb", "0bgr", "gbrp")
_CLEAR = ("rgba", "bgra", "argb", "abgr", "gbrap")
_PNG = b"\x89PNG\r\n\x1a\n"
# Chunks of a PNG file that make it more than one still picture, or say how to turn it: a program that
# honours them shows other pictures than the ones measured here.
_REFUSED = {b"acTL": "is an animation", b"fcTL": "is an animation", b"fdAT": "is an animation",
            b"eXIf": "has an eXIf chunk that is not a print resolution alone, and a program may turn a picture "
                     "by what such a chunk holds"}
# A PNG file's eXIf chunk holds what a camera or a program noted of the picture, as a TIFF directory. Some
# of that says how the picture is to be turned, so the chunk is read (``_print_alone``): it may say at what
# resolution the picture is printed (the resolution of each side and its unit, as the file's own pHYs chunk
# may), which changes no sample and turns nothing. A renderer writes exactly that (Blender, in every frame:
# the two resolutions, their numbers before the directory).
# The entries such a chunk may hold, each with the type and the number of its values (TIFF: 5 a rational, 3 a
# short): XResolution, YResolution, ResolutionUnit.
_PRINT = {0x011A: (5, 1), 0x011B: (5, 1), 0x0128: (3, 1)}


class Unreadable(MediaError):
    """Pictures that cannot be packed or measured, with the reason as a sentence: what is wrong
    with the pictures themselves. A program of this module that did not do its work for another
    reason (it ended without a word, it had no room or no memory, it took too long) is a
    MediaError that is no Unreadable: that says nothing of the pictures."""


# What the system says of a program that could not do its own work: no room for its file, no memory, a disk
# that does not answer. Such a word of the program that packs is about the place it packs in, not the pictures.
_SYSTEM = tuple(os.strerror(code) for code in (errno.ENOSPC, errno.EFBIG, errno.EDQUOT, errno.ENOMEM, errno.EIO,
                                               errno.EROFS))


def kept_name(output):
    """The name a render's pack of the pictures of the film at ``output`` (a declared output's path)
    is kept under, beside the render's kept files: no output's path begins with ``@pictures/``."""
    return "@pictures/" + hashlib.sha256(str(output).encode("utf-8")).hexdigest()[:16] + ".nut"


def ordered(paths):
    """The paths in their natural order (runs of digits compared as numbers, the rest as text):
    ``frame-9.png`` before ``frame-10.png``. A trace keeps the set of files an encoder read, not
    the order it read them in; an encoder that reads numbered pictures reads them in this one."""
    def key(path):
        text = os.fspath(path)
        pieces = re.split(r"([0-9]+)", text)  # text, digits, text, ...: a number is always compared with a number
        return [int(piece) if number % 2 else piece for number, piece in enumerate(pieces)], text
    return sorted(paths, key=key)


def _held(seconds, writes):
    """What a program of this module is held to, as product_video holds its own (``_held``), but
    for the bytes it may write into a file: ``writes``, which is more than none for the one
    program that packs. None where the system has no such limits."""
    try:
        import resource
    except ImportError:
        return None
    ceilings = ((resource.RLIMIT_AS, product_video.MEMORY), (resource.RLIMIT_FSIZE, writes), (resource.RLIMIT_CORE, 0),
                (resource.RLIMIT_CPU, int(seconds) * product_video.THREADS + 60))

    def hold():
        for which, ceiling in ceilings:
            hard = resource.getrlimit(which)[1]
            if hard != resource.RLIM_INFINITY:
                ceiling = min(ceiling, hard)
            resource.setrlimit(which, (ceiling, ceiling))

    return hold


def _pieces(arguments, timeout, paths, size=None, feed=None, writes=product_video.WRITES, failed=None,
            doing="measured"):
    """What a program writes to its standard output, as it comes (a generator; close it to stop
    the program): its lines as text, or with ``size`` pieces of that many bytes (a rest that is
    shorter is dropped). ``feed`` is an iterable of the bytes it is to read on its standard input,
    handed over beside the reading, and ``writes`` the bytes it may write into a file.

    Everything else is product_video._lines: no terminal, nothing of the caller's environment, the
    root as directory, the first message ends the program, and when the output ends MediaError for
    a run that took longer than ``timeout`` seconds, failed or wrote a message (``failed`` makes
    the error of (name, message, whether the program wrote a message at all) where the sentence
    is another). An error that ``feed`` raises ends the program and is raised here in the place
    of the program's own."""
    name = " against ".join(product_video._name(path) for path in reversed(paths))
    try:
        process = subprocess.Popen(arguments, stdin=subprocess.DEVNULL if feed is None else subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.path.abspath(os.sep),
                                   env=dict(product_video.CLEAN), preexec_fn=_held(timeout, writes))
    except (OSError, subprocess.SubprocessError) as error:
        raise product_video.ToolMissing("%s does not run: %s" % (arguments[0], type(error).__name__)) from None
    late, wrote, started, refused = threading.Event(), [], [], []

    def stop():
        late.set()
        process.kill()

    def messages():
        kept = 0
        for line in process.stderr:
            if kept < product_video.MESSAGES:
                wrote.append(line[:product_video.MESSAGES - kept])
                kept += len(wrote[-1])
            if line.strip():
                process.kill()  # nothing after the first message is wanted

    def fed():
        try:
            for piece in feed:
                process.stdin.write(piece)
        except MediaError as error:  # what is fed is refused: the program has nothing more to do
            refused.append(error)
            process.kill()
        except OSError:  # the program ended before it read everything: its status and its message say why
            pass
        finally:
            with contextlib.suppress(OSError):
                process.stdin.close()

    timer = threading.Timer(timeout, stop)
    threads = [threading.Thread(target=messages, daemon=True)]
    if feed is not None:
        threads.append(threading.Thread(target=fed, daemon=True))
    try:
        timer.start()
        for thread in threads:
            thread.start()
            started.append(thread)
        if size is None:
            for line in process.stdout:
                yield line.decode("utf-8", "replace")
        else:
            while True:
                piece = process.stdout.read(size)
                if len(piece) < size:
                    break
                yield piece
    finally:
        # Whatever ended the reading, the program is gone before this returns: stopped if it still runs.
        timer.cancel()
        if process.poll() is None and not late.is_set():
            process.kill()
        process.stdout.close()
        process.wait()
        for thread in started:
            thread.join()
        process.stderr.close()
    if refused:
        raise refused[0]
    if late.is_set():
        raise MediaError("%s was not %s within %g seconds" % (name, doing, timeout))
    text = b"".join(wrote).decode("utf-8", "replace")
    if process.returncode or text.strip():
        message = product_video._said(text, process.returncode, paths)
        raise failed(name, message, bool(text.strip())) if failed else MediaError(
            "%s does not decode without an error: %s" % (name, message))


def _print_alone(noted):
    """Whether the bytes of an eXIf chunk say a print resolution and nothing else, in the shape a
    renderer writes it: a TIFF header of either byte order; ONE directory, where the header says
    it is, of one to three entries, each one of _PRINT with that entry's own type and number of
    values, in rising order of their tags (so none twice); no directory after it; and each
    resolution's two numbers where its entry says they are. The header, the directory and those
    numbers are all the chunk holds: they fill it from its first byte to its last and none lies in
    another, so no byte of it is one that nothing here read; and numbers that stand before the
    directory do not begin as a directory of their own would. Anything else is not read further
    and is not this: an entry of another kind (how the picture is turned, a directory of the
    camera's own, a small copy of the picture), an entry of these tags that is of another type
    (which may point at a directory), a second directory, no entry at all, bytes that nothing
    names, or bytes that end before what they name."""
    order = {b"II*\0": "<", b"MM\0*": ">"}.get(bytes(noted[:4]))
    if order is None or len(noted) < 8:
        return False
    first, = struct.unpack_from(order + "I", noted, 4)
    if first < 8 or first + 2 > len(noted):
        return False
    if first != 8 and noted[8:10] != b"\0\0":
        # The numbers stand before the directory. A program that looks for a directory straight behind the header,
        # whatever the header says, would read their first two bytes as the number of its entries: none, here.
        return False
    count, = struct.unpack_from(order + "H", noted, first)
    end = first + 2 + 12 * count  # where the place of the next directory stands
    if not 1 <= count <= len(_PRINT) or end + 4 > len(noted) or struct.unpack_from(order + "I", noted, end)[0]:
        return False
    held, last = [(0, 8), (first, end + 4)], 0  # what the chunk holds, as (from, to): the header, the directory, ...
    for entry in range(first + 2, end, 12):
        tag, kind, values, at = struct.unpack_from(order + "HHII", noted, entry)
        if tag <= last or _PRINT.get(tag) != (kind, values):
            return False
        if kind == 5:  # ... and a rational's two numbers of four bytes each, where the entry points (a short is in the entry)
            held.append((at, at + 8))
        last = tag
    held.sort()
    return held[-1][1] == len(noted) and all(one[1] == next_[0] for one, next_ in zip(held, held[1:]))


def _png(data, name):
    """What kind of picture the bytes of a PNG file are: its header (size, depth, colour type,
    interlacing) and whether it names a transparent colour, which together decide the size and
    the pixel format it decodes to. Unreadable for bytes that are not exactly one still PNG
    picture from the first byte to the last (a second picture or anything else after its end
    would be a frame of its own, or part of the next file's), and for one that is an animation or
    may say how it is to be turned (an eXIf chunk that is not a print resolution alone)."""
    if data[:8] != _PNG:
        raise Unreadable("%s is no PNG picture, as the first picture is" % name)
    place, header, clear = 8, None, False
    while True:
        if place + 12 > len(data):
            raise Unreadable("%s ends before its picture does" % name)
        size, kind = struct.unpack_from(">I4s", data, place)
        if header is None:
            if kind != b"IHDR" or size != 13:
                raise Unreadable("%s does not begin with a PNG header" % name)
            header = bytes(data[place + 8:place + 21])
        elif kind == b"IHDR":
            raise Unreadable("%s holds more than one picture" % name)
        if kind in _REFUSED and not (kind == b"eXIf" and _print_alone(data[place + 8:place + 8 + size])):
            raise Unreadable("%s %s: only one still picture that is shown as it is stored is packed"
                             % (name, _REFUSED[kind]))
        clear = clear or kind == b"tRNS"
        place += 12 + size
        if kind == b"IEND":
            break
    if place != len(data):
        raise Unreadable("%s %s" % (name, "ends before its picture does" if place > len(data) else
                                    "holds more than one picture: bytes follow its end"))
    return header, clear


PACKS = {"png_pipe": _png}  # the still-picture formats ``pack`` reads (ffprobe's names) and what reads a file's kind


def _sha256(path):
    """The SHA-256 of a file's bytes."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for piece in iter(lambda: file.read(1 << 20), b""):
            digest.update(piece)
    return digest.hexdigest()


def pack(pictures, target, tools=None, timeout=TIMEOUT):
    """Pack the picture files ``pictures`` (in this order) losslessly into ONE video file at
    ``target`` (which must not exist; its directory is made):

        {"pictures": how many, "picture": "WxH", "pix_fmt": the pictures' own, "format": ffprobe's name of their
         format, "sha256": of the packed file's bytes, "bytes": its size}

    Every sample of every picture is kept as it is (16-bit pictures stay 16-bit; transparency
    stays), one frame a picture: FFV1 in NUT, each frame decodable by itself. The same pictures
    packed by the same ffmpeg are the same bytes.

    Unreadable: no pictures; a file that is no still picture of a format in PACKS, is a link, or is
    not exactly one picture; pictures of more than one format, size or pixel format; a pixel format
    that is not in SAMPLES; pictures with a side of fewer than BLOCK pixels; pictures the decoder
    has a word against; fewer frames packed than pictures given. MediaError that is no Unreadable
    where the packing itself did not do its work, which says nothing of the pictures: the program
    ended without a word (a signal, a limit on what it may write), the system's word was that it
    had no room or no memory (_SYSTEM), it took longer than ``timeout``, or the file it wrote
    cannot be read back; and where the program that reads the first picture's header ended so
    (without a word, or with the system's). Nothing is left at ``target`` in either case. FileExistsError where
    something is at ``target``."""
    found = product_video._found(tools)
    pictures, target = [Path(path) for path in pictures], Path(os.path.abspath(os.fspath(target)))
    if not pictures:
        raise Unreadable("No pictures to pack")
    if os.path.lexists(target):
        raise FileExistsError("There is a file at %s: a pack is written where nothing is" % target)
    try:
        first, seen = product_video._file(pictures[0])
        described, streams, _ = product_video._probe(first, found, timeout, product_video.IMAGES)
    except Unreadable:
        raise
    except MediaError as error:
        # As at the packing below: a program that ended without a word, or with the system's word about its own
        # work, says nothing of the picture it was given. (``said``: product_video._lines', of a program's end alone.)
        said = getattr(error, "said", None)
        if said is False or said and any(word in str(error) for word in _SYSTEM):
            raise MediaError("The first picture was not read, which says nothing of it: %s" % error) from None
        raise Unreadable(str(error)) from None
    kind = next((name for name in str(described.get("format_name", "")).split(",") if name in PACKS), None)
    name = product_video._name(first)
    if kind is None or len(streams) != 1 or streams[0].get("codec_type") != "video":
        raise Unreadable("%s is no still picture of a format that is packed (%s), but %s"
                         % (name, ", ".join(PACKS), product_video._printable(str(described.get("format_name")))))
    width, height, own = (streams[0].get(key) for key in ("width", "height", "pix_fmt"))
    if type(width) is not int or type(height) is not int or own not in SAMPLES:
        raise Unreadable("%s has a pixel format that is not packed (%s): only %s are"
                         % (name, product_video._printable(str(own)), ", ".join(SAMPLES)))
    if min(width, height) < BLOCK:
        # FFV1 does not keep the samples of a picture with a side of fewer than 4 pixels, and says nothing.
        raise Unreadable("%s is %d by %d: a picture with a side of fewer than %d pixels is not packed"
                         % (name, width, height, BLOCK))
    raw = width * height * 8  # the bytes of the picture's samples at most: four of 16 bits a pixel
    fed, shape = [], []

    def feed():
        for number, path in enumerate(pictures):
            try:
                # The first picture is the file ffprobe was shown: the same bytes say what kind all of them are.
                given, state = product_video._file(path) if number else (first, seen)
                with open(given, "rb") as file:
                    data = file.read(2 * raw + (1 << 20) + 1)
                if len(data) > 2 * raw + (1 << 20):
                    raise Unreadable("%s is larger than a picture of %d by %d can be" % (product_video._name(given),
                                                                                        width, height))
                product_video._unchanged(given, state)
                shape.append(PACKS[kind](data, product_video._name(given)))
            except Unreadable:
                raise
            except MediaError as error:  # a file that is a link, is gone or changed while it was read: the picture's own
                raise Unreadable(str(error)) from None
            if shape[-1] != shape[0]:
                raise Unreadable("%s is not of the size and the pixel format of %s: pictures of one kind are packed"
                                 % (product_video._name(given), name))
            fed.append([len(data), zlib.adler32(data, 0)])
            yield data

    # More slices than a picture has room for are refused by the encoder: a small picture is left to its choice.
    slices = ["-slices", "16"] if min(width, height) >= 64 else []
    arguments = [found["ffmpeg"], "-nostdin", "-v", "error", "-threads", str(product_video.THREADS), "-noautorotate",
                 "-f", kind, "-format_whitelist", kind, "-protocol_whitelist", "pipe", "-i", "pipe:0",
                 "-map", "0:v:0", "-c:v", "ffv1", "-level", "3", "-g", "1", *slices, "-pix_fmt", SAMPLES[own],
                 "-threads", str(product_video.THREADS), *found["passthrough"], "-protocol_whitelist", "file",
                 "-f", "nut", "file:" + str(target),
                 # Beside it, what the pictures' bytes were cut into: each packet's size and checksum.
                 "-map", "0:v:0", "-c:v", "copy", "-f", "framecrc", "-"]

    def failed(_, message, said):
        # A decoder's word about the bytes it was given is the pictures' own. A program that ended without a
        # word, or with the system's word about its own work, says nothing of them.
        if not said or any(word in message for word in _SYSTEM):
            return MediaError("The pictures from %s on were not packed, which says nothing of them: %s" % (name, message))
        return Unreadable("The pictures from %s on cannot be packed: %s" % (name, message))

    try:
        os.makedirs(target.parent, exist_ok=True)
        cut = []
        with contextlib.closing(_pieces(arguments, timeout, [first], feed=feed(), failed=failed, doing="packed",
                                        writes=len(pictures) * (raw + raw // 4) + (1 << 20))) as lines:
            for line in lines:
                fields = [field.strip() for field in line.split(",")]
                if not line.startswith("#") and len(fields) >= 6:
                    cut.append([product_video._whole(fields[4]), product_video._whole(str(int(fields[5], 16)))
                                if re.match(r"0x[0-9a-f]+\Z", fields[5]) else None])
        if int.from_bytes(shape[0][0][:4], "big") != width or int.from_bytes(shape[0][0][4:8], "big") != height:
            raise Unreadable("%s does not say one size: ffprobe reads %d by %d" % (name, width, height))
        if cut != fed:
            raise Unreadable("The pictures from %s on are not one picture a file: ffmpeg cut the bytes of %d files "
                             "into %d pictures" % (name, len(fed), len(cut)))
        packed = _frames(target, found, timeout)
        if packed != len(pictures):
            raise Unreadable("%d frames were packed of %d pictures from %s on" % (packed, len(pictures), name))
        return {"pictures": len(pictures), "picture": "%dx%d" % (width, height), "pix_fmt": own, "format": kind,
                "sha256": _sha256(target), "bytes": os.path.getsize(target)}
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(target)
        raise


def _frames(path, found, timeout):
    """How many frames the first video stream of a packed file has: its packets are counted, none decoded."""
    arguments = [found["ffprobe"], "-v", "error", "-threads", "1", "-count_packets", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_read_packets", "-of", "default=nw=1:nk=1",
                 *product_video._named(path, ("nut",))]
    with contextlib.closing(product_video._lines(arguments, timeout, [path], doing="read")) as lines:
        counts = [product_video._whole(line.strip()) for line in lines if line.strip()]
    if len(counts) != 1 or counts[0] is None:
        raise MediaError("%s: ffprobe did not count its frames" % product_video._name(path))
    return counts[0]


def _planes(source, name, pix_fmt, clear):
    """The filters that bring one side's pictures to planes of 16 bits that hold its green, blue
    and red values (and its transparency where ``clear``: a side that has none is opaque), LEVEL
    units a level of 8 bits, under the label ``name``. The planes are labelled YUV so that no
    filter after them takes them for colours to convert: each is scaled and compared by itself."""
    has = bool(product_video._ALPHA.match(pix_fmt))
    deep = "yuva444p16le" if has else "yuv444p16le"
    whole = "mergeplanes=%s:%s" % ("0x00010203" if has else "0x000102", deep)
    # 8 bits to 16: planes that are labelled limited-range YUV are shifted, not stretched (times 256, the
    # transparency times 257), and a table makes it times 257 for every plane.
    lift = "setrange=tv,format=%s,lut=%s" % (deep, ":".join("c%d=val*257/256" % plane for plane in range(3)))
    every, chains = source + "settb=1,setpts=N", []
    if pix_fmt in _PLAIN + _CLEAR + ("ya8",):  # each plane is copied out of the pixels: no scaler touches a value
        letters = "gbra" if has else "gbr"
        taken = {letter: "[%s%s]" % (name, letter) for letter in letters}
        chains.append("%s,%sextractplanes=%s%s" % (every, "format=bgra," if pix_fmt == "ya8" else "",
                                                 "+".join(sorted(letters, key="rgba".index)),
                                                 "".join(taken[letter] for letter in sorted(letters, key="rgba".index))))
        last = "%smergeplanes=%s:%s,%s" % ("".join(taken[letter] for letter in letters),
                                          "0x00102030" if has else "0x001020", deep[:-4], lift)
    elif pix_fmt == "gray":
        last = "%s,mergeplanes=0x000000:yuv444p,%s" % (every, lift)
    elif pix_fmt in ("gray16le", "gray16be"):
        last = "%s,format=gray16le,mergeplanes=0x000000:yuv444p16le" % every
    else:  # 16-bit RGB as it is; anything else as ffmpeg converts it to that
        last = "%s,format=%s,%s" % (every, "gbrap16le" if has else "gbrp16le", whole)
    chains.append("%s%s[%s]" % (last, ",format=yuva444p16le" if clear and not has else "", name))
    return chains


def measure(reference, candidate, tools=None, timeout=TIMEOUT):
    """How far the pictures of two video files are apart, frame by frame:
    [[largest_block, mean_block, mean_pixel, far_pixels, flicker], ...], one row for each frame
    both have, in order (the n-th of one against the n-th of the other, whatever their times).

    Each side is a packed file of ``pack`` or a film; the first video stream of each is measured.
    The figures are the module's (see there): levels of 8 bits, each of the channel where it is
    greatest, and ``far_pixels`` a percentage of the pixels, a pixel counted once where any of its
    channels is far. Two packs of the same pictures read 0.0 in every figure. MediaError where the
    pictures are not one size, and as product_video.fingerprint has it."""
    found = product_video._found(tools)
    paths = [product_video._file(path)[0] for path in (reference, candidate)]
    sides = [product_video._first(path, "video", found, timeout) for path in paths]
    sizes = [(side.get("width"), side.get("height")) for side in sides]
    if sizes[0] != sizes[1] or not all(type(value) is int and value > 0 for value in sizes[0]):
        raise MediaError("The pictures of %s (%sx%s) and %s (%sx%s) are not one size: they cannot be laid over each "
                         "other" % (product_video._name(paths[0]), *sizes[0], product_video._name(paths[1]), *sizes[1]))
    width, height = sizes[0]
    if min(width, height) < BLOCK:
        raise MediaError("The pictures of %s are %d by %d: pictures with a side of fewer than %d pixels, one block, "
                         "are not measured" % (product_video._name(paths[0]), width, height, BLOCK))
    formats = [str(side.get("pix_fmt")) for side in sides]
    clear = any(product_video._ALPHA.match(pix_fmt) for pix_fmt in formats)
    planes = 4 if clear else 3
    # As many blocks as fit each way, all of one size: the means of each side's blocks, of the blocks of
    # the absolute difference, and of the blocks of a picture that is white where a pixel is far.
    across, down = width // BLOCK, height // BLOCK
    # Where a whole direction becomes one value the scaler leaves the outermost pixels out of it: such a
    # direction is laid out twice (the picture, then its mirror image, whose mean is the same) and reduced
    # to two values, of which one is kept.
    wide, high = width * (2 if across == 1 else 1), height * (2 if down == 1 else 1)
    reduce = "scale=w=%d:h=%d:flags=area" % (across * wide // width, down * high // height)
    if (wide, high) != (width, height):
        reduce = ("pad=w=%d:h=%d:x=0:y=0,fillborders=right=%d:bottom=%d:mode=mirror,%s,crop=w=%d:h=%d:x=0:y=0"
                  % (wide, high, wide - width, high - height, reduce, across, down))
    chains = []
    for number, (name, pix_fmt) in enumerate(zip(("reference", "candidate"), formats)):
        chains += _planes("[%d:v:0]" % number, name, pix_fmt, clear)
        chains.append("[%s]split=2[%s_whole][%s_means]" % (name, name, name))
        chains.append("[%s_means]%s[%s_blocks]" % (name, reduce, name))
    chains += ["[reference_whole][candidate_whole]blend=all_mode=difference:shortest=1,split=2[apart][counted]",
               "[apart]%s[apart_blocks]" % reduce]
    # A pixel is far where any of its channels is, and it is one far pixel however many of them are: the
    # largest of the differences of a pixel's channels is taken first (one plane), and that is held to FAR
    # and reduced to blocks. The one plane stands in the place of every channel's from before it is reduced:
    # the scaler takes a grey picture for one of the full range and would stretch the means to it.
    channels = ["[apart_%d]" % plane for plane in range(planes)]
    chains.append("[counted]extractplanes=%s%s" % ("+".join("yuva"[:planes]), "".join(channels)))
    largest = channels[0]
    for plane in range(1, planes):
        chains.append("%s%sblend=all_mode=lighten:shortest=1[largest_%d]" % (largest, channels[plane], plane))
        largest = "[largest_%d]" % plane
    chains += ["%smergeplanes=0x%s:%s,lut=c0='gte(val,%d)*65535',%s[far_blocks]"
               % (largest, "00" * planes, "yuva444p16le" if clear else "yuv444p16le", FAR * LEVEL, reduce),
               "[reference_blocks][candidate_blocks][apart_blocks][far_blocks]vstack=inputs=4:shortest=1"]
    arguments = [found["ffmpeg"], "-nostdin", "-v", "error"]
    for path in paths:
        named = product_video._named(path, product_video.CONTAINERS)
        arguments += ["-threads", str(product_video.THREADS), "-noautorotate", *named[:-1], "-i", named[-1]]
    arguments += ["-filter_complex_threads", str(product_video.THREADS), "-filter_complex", ";".join(chains),
                  "-an", "-sn", "-dn", "-threads", "1", *found["passthrough"], "-pix_fmt",
                  "yuva444p16le" if clear else "yuv444p16le", "-f", "rawvideo", "-"]
    blocks = across * down
    rows, before = [], None
    with contextlib.closing(_pieces(arguments, timeout, paths, size=4 * planes * blocks * 2)) as frames:
        for frame in frames:
            if len(rows) >= product_video.MAX_UNITS:
                raise MediaError("%s against %s has more than %d frames: more than is measured"
                                 % (product_video._name(paths[1]), product_video._name(paths[0]),
                                    product_video.MAX_UNITS))
            means = array("H")
            means.frombytes(frame)
            if sys.byteorder == "big":
                means.byteswap()
            # The blocks are of one size and every pixel is in them by the same share: the mean of their means
            # is the mean over the pixels. A far pixel was written as 65535, the others as 0, in one plane
            # that stands in every channel's place: it is read once, where the first channel's is.
            far = sum(means[3 * blocks:4 * blocks]) / blocks / 65535 * 100
            figures, apart = [0.0, 0.0, 0.0, far, 0.0], []
            for plane in range(planes):
                ours, theirs, differ = (means[start:start + blocks] for start in range(
                    4 * plane * blocks, (4 * plane + 3) * blocks, blocks))
                signed = [theirs[block] - ours[block] for block in range(blocks)]
                apart.append(signed)
                sizes = [abs(value) for value in signed]
                moved = max(map(abs, map(int.__sub__, signed, before[plane]))) if before else 0
                # The other four are each of the channel where it is greatest.
                read = (max(sizes) / LEVEL, sum(sizes) / blocks / LEVEL, sum(differ) / blocks / LEVEL, far,
                        moved / LEVEL)
                figures = [max(figure, value) for figure, value in zip(figures, read)]
            before = apart
            rows.append(figures)
    return rows


def own(measurements):
    """{figure: the largest reading among all frames of all ``measurements``} (lists of rows of
    ``measure``, one for each pair of the original's own renders): how far the original is from
    itself. {} for no measurement."""
    rows = [row for measured in measurements for row in measured]
    return {name: max(row[number] for row in rows) for number, name in enumerate(FIGURES)} if rows else {}


def limits(version=VERSION, own=None, unheld=None):
    """What each figure is held to: {figure: {"bound": what a reading is held to, "fixed": the
    version's bound, "own": the originals' own reading or None}}. The bound is the wider of the
    fixed one and FACTOR times the originals' own (``own``: what ``own`` answers). ``unheld``:
    {figure: a code of UNHELD} for the figures that are measured and not held; the limit of such a
    figure carries the code as ``unheld`` beside its bound, which stays what it would be held to.
    KeyError for a version this does not know, ValueError for a figure or a code it does not."""
    fixed, read, free = BOUNDS[version], own or {}, dict(unheld or {})
    if not all(name in FIGURES and isinstance(code, str) and code in UNHELD for name, code in free.items()):
        raise ValueError("A figure that is not held is one of %s, for one of the reasons %s" % (", ".join(FIGURES), ", ".join(UNHELD)))
    return {name: {"bound": max(fixed[name], FACTOR * read[name]) if read.get(name) is not None else fixed[name],
                   "fixed": fixed[name], "own": read.get(name), **({"unheld": free[name]} if name in free else {})}
            for name in FIGURES}


def _number(value):
    """Whether ``value`` is a number that can be a reading or a bound: no truth value, not below 0, finite."""
    return type(value) in (int, float) and 0 <= value < float("inf")


def judge(rows, limits):
    """Whether the readings ``rows`` (of ``measure``) are within ``limits`` (of ``limits``):

        {"within": bool, "bounds": the version, "share": the largest share of a bound a figure used,
         "worst": that figure's name, "pictures": len(rows),
         "figures": {name: {"reading": the largest of the frames, "bound", "share": reading / bound,
                            "frames": [up to WORST frame numbers from 0, the worst first; [] where the reading is 0],
                            "outside": [[first, last], ...] ranges of frames above the bound,
                            "own": the originals' own reading, only where it widened the bound,
                            "unheld": the limit's code, only for a figure that is not held}}}

    ``within`` is true exactly when no frame of any figure that is held is above its bound: a
    reading equal to the bound is within. A figure whose limit carries a code of UNHELD as
    ``unheld`` is measured and decides nothing: its reading, bound, share and worst frames are
    recorded as the others', its ``outside`` is always [] and it carries the code; ``share`` and
    ``worst`` are of the figures that are held alone (0.0 and None where none is). A code this
    does not know leaves the figure held. ``bounds`` is the version whose fixed bounds the limits
    carry (None for limits of no version). Numbers only: no path and no hash is in the answer.
    ValueError for rows that are not rows of five numbers, or limits that are not a bound above 0
    for each figure."""
    try:
        sound = all(_number(limits[name]["bound"]) and limits[name]["bound"] > 0 and _number(limits[name]["fixed"])
                    for name in FIGURES)
    except (KeyError, TypeError):
        sound = False
    if not sound:
        raise ValueError("The limits are not a bound above 0 for each of %s" % ", ".join(FIGURES))
    if not (isinstance(rows, (list, tuple)) and all(isinstance(row, (list, tuple)) and len(row) == len(FIGURES)
                                                    and all(map(_number, row)) for row in rows)):
        raise ValueError("The readings are not rows of %d numbers: %s of each frame" % (len(FIGURES), ", ".join(FIGURES)))
    figures = {}
    for number, name in enumerate(FIGURES):
        bound, readings = limits[name]["bound"], [row[number] for row in rows]
        reading = max(readings, default=0.0)
        worst = sorted((frame for frame, value in enumerate(readings) if value > 0),
                       key=lambda frame: (-readings[frame], frame))[:WORST]
        free = limits[name].get("unheld")
        free = free if isinstance(free, str) and free in UNHELD else None
        figures[name] = {"reading": reading, "bound": bound, "share": reading / bound, "frames": worst,
                         "outside": [] if free else ranges([frame for frame, value in enumerate(readings) if value > bound])}
        if bound > limits[name]["fixed"]:
            figures[name]["own"] = limits[name].get("own")
        if free:
            figures[name]["unheld"] = free
    worst = max((name for name in FIGURES if "unheld" not in figures[name]), key=lambda name: figures[name]["share"], default=None)
    version = next((version for version, fixed in sorted(BOUNDS.items())
                    if all(limits[name]["fixed"] == fixed[name] for name in FIGURES)), None)
    return {"within": not any(figure["outside"] for figure in figures.values()), "bounds": version,
            "share": figures[worst]["share"] if worst else 0.0, "worst": worst, "pictures": len(rows), "figures": figures}


def _picture(width, height, green, blue, red):
    """The bytes of a PNG file of 8-bit RGB, of three planes of 16-bit samples that are whole
    levels (LEVEL times a level, low byte first): the level is the high byte of each."""
    pixels = bytearray(3 * width * height)
    pixels[0::3], pixels[1::3], pixels[2::3] = red[1::2], green[1::2], blue[1::2]
    lines = b"".join(b"\0" + pixels[start:start + 3 * width] for start in range(0, len(pixels), 3 * width))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (_PNG + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(lines, 6)) + chunk(b"IEND", b""))


def evidence(reference, candidate, frames, directory, tools=None, timeout=TIMEOUT):
    """Pictures of where two video files differ, for a person to look at. For each frame number of
    ``frames`` (from 0) three PNG files are written into ``directory`` (made if missing):
    ``frame-<n>-original.png`` and ``frame-<n>-candidate.png``, the frame of each side, and
    ``frame-<n>-difference.png``, the absolute difference of the two times GAIN, clipped at white:
    a difference of a level of 8 bits is GAIN levels bright, and a colour that is FAR levels or
    more apart is at its brightest (a pixel that is far in every colour is white). The names
    written, in the order of ``frames``.

    Every file is 8-bit RGB at the pictures' full size, whatever the pictures are: a 16-bit value is
    rounded to the nearest level, and the difference is taken at 16 bits before it is. Transparency
    is not in the two pictures; where it differs, the difference picture is as bright in all three
    colours. The files are written with no row filter: 3 bytes a pixel at most (6.2 MB for 1920 by
    1080). ValueError for a frame number that is no whole number from 0; MediaError for a frame
    that both sides do not have, and as ``measure`` has it."""
    wanted = list(dict.fromkeys(frames))
    if not all(type(frame) is int and frame >= 0 for frame in wanted):
        raise ValueError("A frame is named by its number, a whole number from 0")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if not wanted:
        return []
    found = product_video._found(tools)
    paths = [product_video._file(path)[0] for path in (reference, candidate)]
    sides = [product_video._first(path, "video", found, timeout) for path in paths]
    sizes = [(side.get("width"), side.get("height")) for side in sides]
    if sizes[0] != sizes[1] or not all(type(value) is int and value > 0 for value in sizes[0]):
        raise MediaError("The pictures of %s (%sx%s) and %s (%sx%s) are not one size: they cannot be laid over each "
                         "other" % (product_video._name(paths[0]), *sizes[0], product_video._name(paths[1]), *sizes[1]))
    width, height = sizes[0]
    formats = [str(side.get("pix_fmt")) for side in sides]
    clear = any(product_video._ALPHA.match(pix_fmt) for pix_fmt in formats)
    chosen = "select='%s'," % "+".join("eq(n,%d)" % frame for frame in sorted(wanted))
    levels = ":".join("c%d='floor(val/%d+0.5)*%d'" % (plane, LEVEL, LEVEL) for plane in range(3))
    bright = ":".join("c%d='min(floor(val*%d/%d+0.5),255)*%d'" % (plane, GAIN, LEVEL, LEVEL) for plane in range(3))
    chains = []
    for number, (name, pix_fmt) in enumerate(zip(("reference", "candidate"), formats)):
        chains += _planes("[%d:v:0]%s" % (number, chosen), name, pix_fmt, clear)
        chains.append("[%s]split=2[%s_whole][%s_shown]" % (name, name, name))
        chains.append("[%s_shown]format=yuv444p16le,lut=%s[%s_levels]" % (name, levels, name))
    chains.append("[reference_whole][candidate_whole]blend=all_mode=difference:shortest=1%s"
                  % (",split=2[colours][clearness]" if clear else "[apart]"))
    if clear:  # the difference of the transparency, where it is larger than a colour's, in the place of that colour's
        chains += ["[clearness]extractplanes=a,mergeplanes=0x000000:yuv444p16le[unclear]",
                   "[colours]format=yuv444p16le[coloured]", "[coloured][unclear]blend=all_mode=lighten[apart]"]
    chains += ["[apart]lut=%s[apart_levels]" % bright,
               "[reference_levels][candidate_levels][apart_levels]vstack=inputs=3:shortest=1"]
    arguments = [found["ffmpeg"], "-nostdin", "-v", "error"]
    for path in paths:
        named = product_video._named(path, product_video.CONTAINERS)
        arguments += ["-threads", str(product_video.THREADS), "-noautorotate", *named[:-1], "-i", named[-1]]
    arguments += ["-filter_complex_threads", str(product_video.THREADS), "-filter_complex", ";".join(chains),
                  "-an", "-sn", "-dn", "-threads", "1", *found["passthrough"], "-pix_fmt", "yuv444p16le",
                  "-f", "rawvideo", "-"]
    plane, written = width * height * 2, {}
    with contextlib.closing(_pieces(arguments, timeout, paths, size=9 * plane)) as stacked:
        for frame, three in zip(sorted(wanted), stacked):
            if sys.byteorder == "big":  # ffmpeg wrote the low byte first, whatever this machine does
                raise MediaError("The evidence pictures are not written on a machine of this byte order")
            written[frame] = []
            for row, kind in enumerate(("original", "candidate", "difference")):
                # A stacked frame is three planes (green, blue, red), each the three pictures below each other.
                green, blue, red = (three[colour * 3 * plane + row * plane:colour * 3 * plane + (row + 1) * plane]
                                    for colour in range(3))
                name = "frame-%d-%s.png" % (frame, kind)
                (directory / name).write_bytes(_picture(width, height, green, blue, red))
                written[frame].append(name)
    missing = [frame for frame in wanted if frame not in written]
    if missing:
        raise MediaError("%s and %s do not both have frame %d" % (product_video._name(paths[0]),
                                                                 product_video._name(paths[1]), missing[0]))
    return [name for frame in wanted for name in written[frame]]


_VMAF = {}


def similarity(reference, candidate, tools=None, timeout=TIMEOUT):
    """How alike two films are by two common measures: {"ssim": the mean over the frames both have
    of ffmpeg's SSIM (its ``All``: 1.0 for the same pictures), "vmaf": the mean VMAF, or None where
    this ffmpeg has no libvmaf}. The first video stream of each, the n-th frame against the n-th,
    the candidate in the reference's pixel format. Recorded beside a comparison, never a gate: no
    bound is held to them. MediaError where the pictures are not one size or there is no frame to
    compare, and as product_video.fingerprint has it."""
    found = product_video._found(tools)
    paths = [product_video._file(path)[0] for path in (reference, candidate)]
    sides = [product_video._first(path, "video", found, timeout) for path in paths]
    sizes = ["%sx%s" % (side.get("width"), side.get("height")) for side in sides]
    if sizes[0] != sizes[1]:
        raise MediaError("The pictures of %s (%s) and %s (%s) are not one size: they cannot be laid over each other"
                         % (product_video._name(paths[0]), sizes[0], product_video._name(paths[1]), sizes[1]))
    each = "settb=1,setpts=N"
    same = "" if sides[0].get("pix_fmt") == sides[1].get("pix_fmt") else ",format=%s" % sides[0].get("pix_fmt")
    pair = "[0:v:0]%s[reference];[1:v:0]%s%s[candidate];" % (each, each, same)
    frames = product_video._measured(pair + "[reference][candidate]ssim=shortest=1,metadata=mode=print:file=-",
                                     ["-an", "-sn", "-dn"], paths, found, timeout,
                                     re.compile(r"lavfi\.ssim\.(All)=([0-9.eE+-]+)\s*\Z"))
    if not frames or not all("All" in frame for frame in frames):
        raise MediaError("%s against %s: ffmpeg measured no frame, or one without its figure"
                         % (product_video._name(paths[1]), product_video._name(paths[0])))
    answer = {"ssim": sum(frame["All"] for frame in frames) / len(frames), "vmaf": None}
    if found["build"] not in _VMAF:
        _VMAF[found["build"]] = bool(re.search(r"^\s*\S+\s+libvmaf\s", product_video._asked(
            found["ffmpeg"], "-hide_banner", "-filters"), re.M))
    if _VMAF[found["build"]]:
        # libvmaf tells its figures when the film ends, as a document: it is asked to write that to its output.
        graph = pair + "[candidate][reference]libvmaf=shortest=1:log_fmt=json:log_path=/dev/stdout"
        arguments = [found["ffmpeg"], "-nostdin", "-v", "error"]
        for path in paths:
            named = product_video._named(path, product_video.CONTAINERS)
            arguments += ["-threads", str(product_video.THREADS), "-noautorotate", *named[:-1], "-i", named[-1]]
        arguments += ["-filter_complex_threads", "1", "-filter_complex", graph, "-an", "-sn", "-dn", "-threads", "1",
                      "-f", "null", "-"]
        with contextlib.closing(_pieces(arguments, timeout, paths)) as lines:
            told = "".join(piece for number, piece in enumerate(lines) if number < product_video.MAX_UNITS)
        try:
            answer["vmaf"] = float(json.loads(told)["pooled_metrics"]["vmaf"]["mean"])
        except (ValueError, KeyError, TypeError):
            raise MediaError("%s against %s: libvmaf did not tell its mean" % (
                product_video._name(paths[1]), product_video._name(paths[0]))) from None
    return answer


def _side(path, directory, found, timeout):
    """One side of ``report``: (the video file to measure, what is told of it). A directory is its
    still pictures (the files that begin as a picture ``pack`` reads, by the natural order of their
    names), packed into ``directory``."""
    told = {"path": str(path)}
    if not os.path.isdir(path):
        return path, told
    pictures = []
    for entry in ordered(os.listdir(path)):
        file = os.path.join(path, entry)
        if os.path.isfile(file) and not os.path.islink(file):
            with open(file, "rb") as opened:
                if opened.read(len(_PNG)) == _PNG:
                    pictures.append(file)
    if not pictures:
        raise Unreadable("%s holds no pictures that are packed (PNG files)" % product_video._name(path))
    packed = pack(pictures, os.path.join(directory, "pictures.nut"), found, timeout)
    told.update({key: packed[key] for key in ("pictures", "picture", "pix_fmt")})
    return os.path.join(directory, "pictures.nut"), told


def report(first, second, tools=None, timeout=TIMEOUT):
    """What ``nanolize product-measure <first> <second>`` answers, a person's command: each side a
    film or a directory of pictures (its PNG files in the natural order of their names, packed into
    a temporary directory); ``judge`` of ``measure`` by the fixed bounds of VERSION, with
    {"schema_version": 1, "operation": "product_measure"} and each side's path (for a directory
    also how many pictures it has, their size and pixel format). The frames both sides have are
    measured: ``pictures`` says how many."""
    found = product_video._found(tools)
    with tempfile.TemporaryDirectory() as ours, tempfile.TemporaryDirectory() as theirs:
        (reference, told), (candidate, said) = _side(first, ours, found, timeout), _side(second, theirs, found, timeout)
        rows = measure(reference, candidate, found, timeout)
    return {"schema_version": 1, "operation": "product_measure", **judge(rows, limits(VERSION)),
            "reference": told, "candidate": said}
