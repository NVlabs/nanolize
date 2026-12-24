# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The fingerprint of a rendered video and its comparison: what a product job seals and compares.

A product job's contract is the file its render command makes. Two renders of the same film rarely
have the same bytes where anything of the container changed (a title, the muxer's version), and
equal bytes say nothing about where two films differ. The fingerprint holds what a player shows
and plays of a file:

- the **container's facts** (format, start, duration, number of streams, chapters) and each
  **stream's facts**: codec, picture size and pixel format, colour description, rates, time base,
  number of frames, sample rate and channels (STREAM_KEYS), its language, the flags that say
  whether and when a player picks it (``disposition``), what the container says about showing it
  (``side_data``: a rotation or a flip, a stereo or a spherical layout, mastering figures), and a
  digest over what each decoded frame says of itself (``frame_facts``: size, format, fields, colour);
- one **unit** for every decoded video frame and every decoded audio frame: its presentation time
  and its duration as the file has them, in the stream's own time base, and the SHA-256 of what was
  decoded. A stream that is not decoded (subtitles, data) has one unit for each of its packets,
  with the hash of the packet's bytes, and an attachment the hash of its content;
- a **digest** over all of that.

**What a fingerprint cannot hold it refuses** (MediaError, one sentence), so that two films it
calls equal were held to everything above. Refused are: a still picture or an animation (their
gamma, orientation and loop count are not told by ffprobe); a picture with transparency that the
decoder drops (VP8, VP9); frames that change their size or format within a stream (ffmpeg would
scale them before they are hashed); a frame or packet without a time; a stream that begins after
the file's start (the header does not list it); a movie or an edit that plays at another speed
than 1 (MP4 and QuickTime); a file that is a link, or that is reached through a link below the
tree it is read in; and everything that does not open, has no stream to decode, reports an error
while it is decoded, or is beyond the limits below. Not held, because neither program tells them
(ffmpeg up to 7.0): a crop the container asks for (Matroska's pixel crop, QuickTime's clean
aperture) and Matroska's ordered chapters.

Times are the file's. A frame's time is read from ffprobe's description of the decoded frame, not
from ffmpeg's transcoding path: that path counts time in units of a frame rate it guesses and
rewrites a time that goes backward, so that frames a third of a second off their place came out
equal. Pictures are hashed as they are decoded (no rotation applied, no scaler: ``-noautorotate``,
one size a stream), sound in a sample format that holds every value of the stream's own (32-bit
float; 32-bit and 64-bit integers and doubles as they are).

``compare`` says where two fingerprints differ in counts and unit numbers only (which frames,
never a hash of the other side): what a job may tell an author. A fingerprint agrees with itself
(``check``: its digest is that of its content); the digest has no key, so a fingerprint file says
nothing about who made it. A job fingerprints a candidate's file itself and never reads a
fingerprint a candidate wrote.

The decoder is part of a fingerprint (``decoder``: ffmpeg's version and a digest of the build of
ffmpeg and ffprobe, their configuration and libraries), and two fingerprints are compared only
when one decoder made both (Incomparable). Measured on one film with ffmpeg 4.4.2 and 7.0.2: every
decoded picture is the same, every AAC packet's samples differ in their last bit, the packets of a
WAV file are cut differently, and the newer ffprobe names a field order the older does not. One
build on two processors of one family gave the same fingerprint; a build without assembly code, or
a processor on which ffmpeg takes another code path, decodes lossy sound to other last bits, which
the build's digest does not tell: a job pins the kind of machine beside it.

The two programs are external (``tools``) and are run on a file a candidate wrote, so each run is
held: only the named file is opened (the ``file`` protocol, a demuxer of FILMS, never a playlist
or a script that names other files, which would give a candidate's output the fingerprint of the
original's film), no terminal input, an empty environment, the root as working directory, a time
limit, a ceiling on address space (MEMORY) and on processor time, no file may be written (WRITES),
a fixed number of decoder threads (THREADS), at most MAX_STREAMS streams and MAX_PIXELS pixels a
picture, known from the header before anything is decoded. The first message a program writes ends
it, and at most MESSAGES bytes of messages and ANSWER bytes of a header's description are kept.
This process holds one small list a unit, about 0.3 KB: at most MAX_UNITS units, some 200 MB, and
the digest is taken piece by piece. The limits are not a sandbox: a job that has one runs the
verifier in it.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import stat
import struct
import subprocess
import threading
from array import array
from pathlib import Path

from .records import canonical, write_json

SCHEMA = 2
KIND = "video"
MAX_UNITS = 600_000  # frames and packets of one file (two hours at 24 frames a second with AAC sound have 510,000)
MAX_STREAMS = 16  # streams of one file
MAX_PIXELS = 8192 * 4320  # pixels of one picture (8K)
THREADS = 8  # decoder threads of one program, whatever the machine has
MEMORY = 8 << 30  # bytes of address space one program may have
WRITES = 0  # bytes one program may write into a file: it writes to its pipes alone
MESSAGES = 1 << 16  # bytes kept of what a program writes about errors
ANSWER = 4 << 20  # bytes read of ffprobe's description of a file's header
TIMEOUT = 3600  # seconds one ffmpeg or ffprobe run may take
ENVIRONMENT = {"ffmpeg": "NANOLIZE_FFMPEG", "ffprobe": "NANOLIZE_FFPROBE"}
CLEAN = {"LC_ALL": "C", "PATH": os.defpath}  # the whole environment of a program: nothing of the caller's
# What is kept of ffprobe's description of a stream, by ffprobe's names (the first two are stored as
# ``type`` and ``codec``). A bit rate or a title is not a fact of the film: it changes with a re-mux.
STREAM_KEYS = ("codec_type", "codec_name", "profile", "width", "height", "pix_fmt", "sample_aspect_ratio",
               "field_order", "color_range", "color_space", "color_transfer", "color_primaries",
               "r_frame_rate", "avg_frame_rate", "time_base", "start_pts", "duration_ts", "nb_frames",
               "sample_fmt", "sample_rate", "channels", "channel_layout")
RENAMED = {"codec_type": "type", "codec_name": "codec"}
# What a decoded frame says of itself, by ffprobe's names: all of it goes into a stream's ``frame_facts``,
# and SHAPE is what must be one for a stream (else ffmpeg converts frames before they are hashed).
FRAME_KEYS = ("width", "height", "pix_fmt", "sample_aspect_ratio", "interlaced_frame", "top_field_first",
              "repeat_pict", "color_range", "color_space", "color_primaries", "color_transfer", "chroma_location",
              "sample_fmt", "nb_samples", "channels", "channel_layout")
SHAPE = {"video": ("width", "height", "pix_fmt"), "audio": ("sample_fmt", "channels")}
# The encoder that writes a stream's samples as they are decoded: one that holds every value of the format.
EXACT_SAMPLES = {"s32": "pcm_s32le", "s32p": "pcm_s32le", "s64": "pcm_s64le", "s64p": "pcm_s64le",
                 "dbl": "pcm_f64le", "dblp": "pcm_f64le"}
# Side data of a stream that says nothing about what is shown: what a decoder's input buffer needs.
UNSHOWN = frozenset({"CPB properties"})
# Demuxers whose file holds its streams itself, by ffmpeg's names (one name of a demuxer with several
# is enough). Not here on purpose: hls, dash, concat and every other script or playlist, the pictures
# that are text (svg, xpm, xbm) and the image sequence demuxer, which reads other files by a pattern.
# A fingerprint is made of FILMS; ``is_media`` also knows animations and single still pictures.
FILMS = ("mov", "matroska", "avi", "mpegts", "mpeg", "flv", "ogg", "nut", "mxf", "asf", "ivf", "wav", "w64", "aiff",
         "flac", "mp3", "aac", "ac3", "yuv4mpegpipe", "h264", "hevc", "m4v")
ANIMATIONS = ("gif", "apng")
IMAGES = ("png_pipe", "jpeg_pipe", "jpegls_pipe", "jpegxl_pipe", "j2k_pipe", "bmp_pipe", "tiff_pipe", "webp_pipe",
          "gif_pipe", "ppm_pipe", "pgm_pipe", "pbm_pipe", "pam_pipe", "pfm_pipe", "exr_pipe", "dpx_pipe", "hdr_pipe",
          "qoi_pipe", "sgi_pipe", "pcx_pipe", "psd_pipe", "dds_pipe", "sunrast_pipe", "xwd_pipe")
CONTAINERS = FILMS + ANIMATIONS + IMAGES
SCORE = 25  # ffprobe's own mark of a guess ("misdetection possible"): is_media believes only a better one
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ALPHA = re.compile(r"yuva|gbra|rgba|bgra|argb|abgr|ayuv|ya\d")  # pixel formats that carry transparency
_BUILDS = {}


class ToolMissing(ValueError):
    """ffmpeg or ffprobe is not there, cannot be run, or the two are not one build."""


class MediaError(ValueError):
    """A file that cannot be fingerprinted or measured, with the reason as a sentence."""


class Incomparable(ValueError):
    """Two fingerprints that different decoders made: what differs between them need not be the films."""


def _held(seconds):
    """What a program is held to, set between the fork and its start: a ceiling on its address
    space, on what it may write into files, on its processor time, and no core file. None where
    the system has no such limits."""
    try:
        import resource
    except ImportError:
        return None
    ceilings = ((resource.RLIMIT_AS, MEMORY), (resource.RLIMIT_FSIZE, WRITES), (resource.RLIMIT_CORE, 0),
                (resource.RLIMIT_CPU, int(seconds) * THREADS + 60))

    def hold():
        for which, ceiling in ceilings:
            hard = resource.getrlimit(which)[1]
            if hard != resource.RLIM_INFINITY:
                ceiling = min(ceiling, hard)
            resource.setrlimit(which, (ceiling, ceiling))

    return hold


def _start(arguments, seconds):
    """A program started as every program of this module is: no input, its output and its messages
    on pipes, nothing of the caller's environment, the root as its directory, held (``_held``)."""
    try:
        return subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=os.path.abspath(os.sep), env=dict(CLEAN), preexec_fn=_held(seconds))
    except (OSError, subprocess.SubprocessError) as error:
        raise ToolMissing("%s does not run: %s" % (arguments[0], type(error).__name__)) from None


def _asked(program, *arguments):
    """What a program prints when it is asked about itself (its version, its options)."""
    process = _start([program, *arguments], 60)
    try:
        printed = process.communicate(timeout=60)[0]
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise ToolMissing("%s does not answer %s" % (program, arguments[-1])) from None
    if process.returncode:
        raise ToolMissing("%s does not answer %s as ffmpeg does" % (program, arguments[0]))
    return printed.decode("utf-8", "replace")


def _build(ffmpeg, ffprobe):
    """What the pair of programs is: {"version": ffmpeg's release number where it has one (``4.4.2``
    of ``4.4.2-0ubuntu0.22.04.1``), else its whole version word; "build": a digest of what both say
    of their version, configuration and libraries; "passthrough": the option by which this ffmpeg
    passes every frame on once; "side_data": the name this ffprobe has for the section of a frame's
    side data}. The last two are asked of the build (its help, its list of sections): a version
    number does not say which a build of a day knows."""
    key = tuple((path, status.st_mtime_ns, status.st_size) for path, status in ((ffmpeg, os.stat(ffmpeg)),
                                                                               (ffprobe, os.stat(ffprobe))))
    if key not in _BUILDS:
        said = [_asked(program, "-version") for program in (ffmpeg, ffprobe)]
        words = [re.match(name + r" version (\S+)", text) for name, text in zip(("ffmpeg", "ffprobe"), said)]
        for program, word in zip((ffmpeg, ffprobe), words):
            if not word:
                raise ToolMissing("%s does not answer -version as ffmpeg does" % program)
        if words[0].group(1) != words[1].group(1):
            raise ToolMissing("%s is version %s and %s is version %s: the two must be of one build"
                              % (ffmpeg, words[0].group(1), ffprobe, words[1].group(1)))
        release = re.match(r"n?(\d+(?:\.\d+)+)", words[0].group(1))
        options, sections = _asked(ffmpeg, "-hide_banner", "-h", "long"), _asked(ffprobe, "-hide_banner", "-sections")
        _BUILDS[key] = {"version": release.group(1) if release else words[0].group(1),
                        "build": hashlib.sha256("\0".join(said).encode("utf-8")).hexdigest()[:12],
                        "passthrough": ["-fps_mode", "passthrough"] if re.search(r"^-fps_mode\b", options, re.M)
                        else ["-vsync", "0"],
                        "side_data": "frame_side_data" if re.search(r"/frame_side_data\b", sections) else "side_data"}
    return _BUILDS[key]


def _on_path(name, path):
    """The program of that name in the first absolute directory of a search path that has it. An
    empty entry and a relative one stand for the working directory: no program is taken from there."""
    for directory in (path or "").split(os.pathsep):
        program = os.path.join(directory, name)
        if os.path.isabs(directory) and os.path.isfile(program) and os.access(program, os.X_OK):
            return program
    return None


def tools(env=None):
    """The verifier's ffmpeg and ffprobe: {"ffmpeg": absolute path, "ffprobe": absolute path,
    "version": ffmpeg's release, "build": a digest of the pair's version, configuration and
    libraries, "passthrough" and "side_data": two names this build has (``_build``)}. Each program is the
    one NANOLIZE_FFMPEG / NANOLIZE_FFPROBE names by an absolute path where the variable is set, else
    the one in an absolute directory of PATH (``env``: a mapping in the place of the process's
    environment). ToolMissing says which is not there and how to name it, or that the two are not
    of one version."""
    env = os.environ if env is None else env
    found = {}
    for name, variable in ENVIRONMENT.items():
        named = env.get(variable)
        if named:
            path = os.path.expanduser(named)
            if not os.path.isabs(path) or not os.path.isfile(path) or not os.access(path, os.X_OK):
                raise ToolMissing("%s names no program that can be run by an absolute path: %s" % (variable, named))
        else:
            path = _on_path(name, env.get("PATH", ""))
            if not path:
                raise ToolMissing("%s was not found: put it on PATH or name it with %s (a product job decodes "
                                  "the rendered files with it)" % (name, variable))
        found[name] = os.path.abspath(path)
    found.update(_build(found["ffmpeg"], found["ffprobe"]))
    return found


def _found(given):
    """The programs a function works with: those it was given (what ``tools`` answered, completed
    where a caller named the two paths alone), else the ones ``tools`` finds."""
    if given is None:
        return tools()
    missing = [key for key in ("version", "build", "passthrough", "side_data") if key not in given]
    return {**_build(given["ffmpeg"], given["ffprobe"]), **given} if missing else given


def _printable(text):
    """Words for a sentence: every character that is not printable written as its escape, so that
    nothing breaks a line or hides a part of it."""
    return "".join(character if character.isprintable() else character.encode("unicode_escape").decode("ascii")
                   for character in text)


def _name(path):
    """A file's name for a sentence: without its directory, whatever characters it has."""
    return _printable(os.path.basename(os.fspath(path)))


def _said(text, status, paths=()):
    """The first line of what a program wrote about a failure: without the directory of a file it
    was given, without the address ffmpeg puts before a message, and no longer than a sentence."""
    for path in paths:
        text = text.replace("file:" + str(path), _name(path)).replace(str(path), _name(path))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return "ended with status %s and no message" % status
    return _printable(re.sub(r" @ 0x[0-9a-f]+", "", lines[0]))[:300]


def _file(path, root=None):
    """The file at ``path`` as a program is given it and what its state is now: (absolute path,
    state). It must be a regular file itself, not a link to one: a link in the place of a render's
    output would be read where files exist that its writer could not read. With ``root`` it must
    lie below that tree, and no directory between the two may be a link."""
    given = os.path.abspath(os.fspath(path))
    try:
        status = os.lstat(given)
    except OSError:
        raise MediaError("No file to read: " + _name(given)) from None
    if stat.S_ISLNK(status.st_mode):
        raise MediaError("%s is a link, not a file: only a file's own bytes are read" % _name(given))
    if not stat.S_ISREG(status.st_mode):
        raise MediaError("No file to read: " + _name(given))
    if root is not None:
        top = os.path.abspath(os.fspath(root))
        if os.path.commonpath([top, given]) != top:
            raise MediaError("%s does not lie below the tree it is read in" % _name(given))
        directory = os.path.dirname(given)
        while directory != top and directory != os.path.dirname(directory):
            if os.path.islink(directory):
                raise MediaError("%s is reached through a link below the tree it is read in" % _name(given))
            directory = os.path.dirname(directory)
    return Path(given), (status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns)


def _unchanged(path, state):
    """Refuse a file that is no longer the one that was looked at before it was read."""
    try:
        status = os.lstat(path)
    except OSError:
        status = None
    if status is None or (status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns) != state:
        raise MediaError("%s changed while it was read" % _name(path))


def _text(path):
    """Whether a file is text by its beginning: UTF-8 without a NUL byte in its first 8192 bytes (a
    character that those bytes cut in two does not make it something else)."""
    with open(path, "rb") as file:
        head = file.read(8192)
    if not head or b"\0" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as error:
        return error.start >= len(head) - 3
    return True


def _lines(arguments, timeout, paths, failed=None, doing="decoded"):
    """The lines a program writes to its standard output, as they come (a generator; close it to
    stop the program). Its messages are read beside them, so that neither waits for the other: the
    first message ends the program, and MESSAGES bytes of them are kept. When the lines end,
    MediaError if the run took longer than ``timeout`` seconds, ended with a failure or wrote a
    message: ``paths`` are the files it was given, named in the sentence without their directory,
    and ``failed`` makes the error of (name, message) where the sentence is another. The error of
    a failure or a message says whether the program wrote a message at all (its ``said``): one
    that ended without a word (a signal) says nothing of the file it was given."""
    name = " against ".join(_name(path) for path in reversed(paths))
    process = _start(arguments, timeout)
    late, wrote, started = threading.Event(), [], []

    def stop():
        late.set()
        process.kill()

    def messages():
        kept = 0
        for line in process.stderr:
            if kept < MESSAGES:
                wrote.append(line[:MESSAGES - kept])
                kept += len(wrote[-1])
            if line.strip():
                process.kill()  # nothing after the first message is wanted: not the rest of the file, not more words

    timer, reader = threading.Timer(timeout, stop), threading.Thread(target=messages, daemon=True)
    try:
        timer.start()
        reader.start()
        started.append(reader)
        for line in process.stdout:
            yield line.decode("utf-8", "replace")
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
    if late.is_set():
        raise MediaError("%s was not %s within %g seconds" % (name, doing, timeout))
    text = b"".join(wrote).decode("utf-8", "replace")
    if process.returncode or text.strip():
        message = _said(text, process.returncode, paths)
        error = failed(name, message) if failed else MediaError("%s does not decode without an error: %s" % (name, message))
        error.said = bool(text.strip())
        raise error


def _named(path, formats=FILMS):
    """The arguments that name one input file to either program: only a container that holds its
    streams itself, only the ``file`` protocol, only that file."""
    return ["-format_whitelist", ",".join(formats), "-protocol_whitelist", "file", "file:" + str(path)]


def _unread(formats):
    """The error of a file ffprobe does not open as one of ``formats``."""
    def failed(name, message):
        refused = re.match(r"\[([^\]]+)\] Format not on whitelist", message)
        if refused and set(refused.group(1).split(",")) & set(ANIMATIONS + IMAGES):
            return MediaError("%s is a still picture or an animation (%s): a fingerprint does not hold what such a "
                              "file says about its display (its gamma, its orientation, how often it plays)"
                              % (name, refused.group(1)))
        if refused:
            return MediaError("%s is no file that is read here: its format (%s) does not hold its streams itself "
                              "or is not one of %s" % (name, refused.group(1), ", ".join(formats)))
        return MediaError("%s is not a media file ffprobe can read: %s" % (name, message))
    return failed


def _probe(path, found, timeout, formats=FILMS, bounded=True):
    """ffprobe's description of the header of the file at ``path``: (format, streams, chapters). No
    more than ANSWER bytes of it are read. With ``bounded`` a file with more than MAX_STREAMS streams
    or a picture of more than MAX_PIXELS pixels is refused here, before anything of it is decoded."""
    arguments = [found["ffprobe"], "-v", "error", "-threads", "1", "-show_format", "-show_streams", "-show_chapters",
                 "-show_data_hash", "sha256", "-of", "json", *_named(path, formats)]
    size, pieces = 0, []
    with contextlib.closing(_lines(arguments, timeout, [path], _unread(formats), "read")) as lines:
        for line in lines:
            size += len(line)
            if size > ANSWER:
                raise MediaError("%s describes itself in more than %d bytes: more than is read of a header"
                                 % (_name(path), ANSWER))
            pieces.append(line)
    try:
        probe = json.loads("".join(pieces))
        described, streams, chapters = probe["format"], probe.get("streams", []), probe.get("chapters", [])
        sound = (isinstance(described, dict) and isinstance(streams, list) and isinstance(chapters, list)
                 and all(isinstance(stream, dict) and type(stream.get("index")) is int for stream in streams))
    except (ValueError, KeyError, TypeError):
        sound = False
    if not sound:
        raise MediaError("%s: ffprobe gave no description of it" % _name(path))
    if bounded and len(streams) > MAX_STREAMS:
        raise MediaError("%s has %d streams: more than the %d that are decoded of one file"
                         % (_name(path), len(streams), MAX_STREAMS))
    for stream in streams if bounded else ():
        width, height = stream.get("width"), stream.get("height")
        if type(width) is int and type(height) is int and width * height > MAX_PIXELS:
            raise MediaError("%s has a picture of %d by %d: more than the %d pixels that are decoded of one"
                             % (_name(path), width, height, MAX_PIXELS))
    return described, streams, chapters


def _boxes(file, start, end):
    """(type, where its content begins, where it ends) of each box of an ISO media file between two
    places; it stops at a box that does not fit."""
    while start + 8 <= end:
        file.seek(start)
        size, kind = struct.unpack(">I4s", file.read(8))
        content = start + 8
        if size == 1:
            size, content = struct.unpack(">Q", file.read(8))[0], start + 16
        elif size == 0:
            size = end - start
        if size < content - start or start + size > end:
            return
        yield kind, content, start + size
        start += size


def _plain_speed(path):
    """Refuse an MP4 or QuickTime file whose movie or one of whose edits plays at another speed than
    1: ffmpeg decodes such a file as if it did not say so, and a player that honours it does not.
    The boxes are walked in the file (the movie's header and each track's edit list), at most
    100,000 of them."""
    def refuse(what):
        raise MediaError("%s holds %s that plays at another speed than 1, which a fingerprint does not hold"
                         % (_name(path), what))

    with open(path, "rb") as file:
        walked, end = 0, os.fstat(file.fileno()).st_size

        def inside(start, stop, wanted):
            nonlocal walked
            for kind, content, limit in _boxes(file, start, stop):
                walked += 1
                if walked > 100_000:
                    raise MediaError("%s is laid out in more boxes than are walked of one file" % _name(path))
                if kind == wanted:
                    yield content, limit

        for movie in inside(0, end, b"moov"):
            for content, _ in inside(*movie, b"mvhd"):
                file.seek(content)
                version = file.read(1)
                file.seek(content + (32 if version == b"\1" else 20))
                if file.read(4) != b"\0\1\0\0":
                    refuse("a movie")
            for track in inside(*movie, b"trak"):
                for edits in inside(*track, b"edts"):
                    for content, limit in inside(*edits, b"elst"):
                        file.seek(content)
                        listed = file.read(min(limit - content, 1 << 20))
                        entry = 20 if listed[:1] == b"\1" else 12
                        entries = min(struct.unpack(">I", listed[4:8].ljust(4, b"\0"))[0], len(listed) // entry)
                        for number in range(entries):
                            rate = listed[8 + number * entry + entry - 4:8 + (number + 1) * entry]
                            if len(rate) == 4 and rate != b"\0\1\0\0":
                                refuse("an edit")
            return


def _whole(text):
    """A whole number as ffprobe prints one, or None for what is none (``N/A``)."""
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _frames(path, streams, found, timeout):
    """What ffprobe tells of the whole file at ``path``, frame by frame as it decodes them:
    ({index: (times, durations)} of the video and audio streams, in the stream's own time base;
    {index: digest of what each frame says of itself}; {index: [[pts, duration, hash of the bytes],
    ...]} of the packets of every other stream).

    This is where the file's times come from, and where a file is refused for what ffmpeg would
    not pass on as it is: a frame or packet without a time, frames of more than one size or format
    in a stream, a stream that the header did not list."""
    name = _name(path)
    kinds = {stream["index"]: stream.get("codec_type") for stream in streams}
    decoded = {index for index, kind in kinds.items() if kind in SHAPE}
    # A cover picture is one frame that stands for the whole file: it has no time, and is held at 0.
    covers = {stream["index"] for stream in streams if (stream.get("disposition") or {}).get("attached_pic")}
    entries = "frame=media_type,stream_index,best_effort_timestamp,pkt_duration,duration," + ",".join(FRAME_KEYS)
    entries += ":%s=side_data_type" % found["side_data"]
    arguments = [found["ffprobe"], "-v", "error", "-threads", str(THREADS)]
    if len(decoded) < len(kinds):
        entries += ":packet=stream_index,pts,duration,data_hash"
        arguments += ["-show_data_hash", "sha256"]
    arguments += ["-show_entries", entries + ":format=nb_streams", "-of", "default", *_named(path)]
    times = {index: (array("q"), array("q")) for index in decoded}
    said = {index: hashlib.sha256() for index in decoded}
    shapes, packets, count, total = {}, {index: [] for index in kinds if index not in decoded}, 0, None
    section, record, depth = None, {}, 0
    with contextlib.closing(_lines(arguments, timeout, [path])) as lines:
        for line in lines:
            line = line.rstrip("\r\n")
            if line.startswith("[/"):
                depth -= 1
                if depth:
                    continue
                index = _whole(record.get("stream_index"))
                # (An older ffprobe prints an empty packet section beside each frame's side data: it is no packet.)
                if section in ("FRAME", "PACKET") and index is not None and index not in kinds:
                    raise MediaError("%s holds a stream that begins after its start, which a fingerprint does "
                                     "not hold" % name)
                if section == "FRAME" and index in decoded or section == "PACKET" and index in packets:
                    count += 1
                    if count > MAX_UNITS:
                        raise MediaError("%s has more than %d frames and packets: more than a fingerprint holds"
                                         % (name, MAX_UNITS))
                if section == "FRAME" and index in decoded:
                    pts = _whole(record.get("best_effort_timestamp"))
                    if pts is None and index in covers:
                        pts = 0
                    if pts is None:
                        raise MediaError("%s holds a frame without a time in stream %d, which a fingerprint does "
                                         "not hold" % (name, index))
                    shape = [record.get(key) for key in SHAPE[kinds[index]]]
                    if shapes.setdefault(index, shape) != shape:
                        raise MediaError("%s holds frames of more than one size or format in stream %d, which a "
                                         "fingerprint does not hold" % (name, index))
                    times[index][0].append(pts)
                    times[index][1].append(_whole(record.get("duration")) or _whole(record.get("pkt_duration")) or 0)
                    said[index].update(("|".join("%s=%s" % (key, record.get(key, "")) for key in FRAME_KEYS)
                                        + "|" + ",".join(record.get("side", ())) + "\n").encode("utf-8"))
                elif section == "PACKET" and index in packets:
                    pts, hashed = _whole(record.get("pts")), str(record.get("data_hash", "")).rpartition(":")[2].lower()
                    if pts is None or not _SHA256.match(hashed):
                        raise MediaError("%s holds a packet without a time or without bytes in stream %d, which a "
                                         "fingerprint does not hold" % (name, index))
                    packets[index].append([pts, _whole(record.get("duration")) or 0, hashed])
                elif section == "FORMAT":
                    total = _whole(record.get("nb_streams"))
            elif line.startswith("[") and line.endswith("]"):
                depth += 1
                if depth == 1:
                    section, record = line[1:-1], {}
            elif depth == 1:
                key, _, value = line.partition("=")
                record[key] = value
            elif depth > 1 and line.startswith("side_data_type="):
                record.setdefault("side", []).append(line.partition("=")[2])
    if total is None:
        raise MediaError("%s: ffprobe did not come to the file's end" % name)
    if total > len(kinds):
        raise MediaError("%s holds a stream that begins after its start, which a fingerprint does not hold" % name)
    return times, {index: hasher.hexdigest() for index, hasher in said.items()}, packets


def _decode(path, streams, found, timeout):
    """The hash of every decoded frame of the video and audio streams of the file at ``path``, in
    the order they are decoded: {index: [sha256, ...]}. Pictures are written as they are decoded and
    sound in a format that holds the stream's own, by ffmpeg's ``framehash`` muxer."""
    mapped = [stream for stream in streams if stream.get("codec_type") in SHAPE]
    arguments = [found["ffmpeg"], "-nostdin", "-v", "error", "-threads", str(THREADS), "-noautorotate"]
    arguments += _named(path)[:-1] + ["-i", _named(path)[-1]]
    for position, stream in enumerate(mapped):
        arguments += ["-map", "0:%d" % stream["index"], "-c:%d" % position,
                      "rawvideo" if stream["codec_type"] == "video" else
                      EXACT_SAMPLES.get(stream.get("sample_fmt"), "pcm_f32le")]
    # Every decoded frame once: none dropped or repeated to hold a rate. The writers of raw frames need no threads.
    arguments += ["-threads", "1", *found["passthrough"], "-f", "framehash", "-hash", "sha256", "-"]
    hashes, sizes, count = [[] for _ in mapped], {}, 0
    with contextlib.closing(_lines(arguments, timeout, [path])) as lines:
        for line in lines:
            if line.startswith("#") or not line.strip():
                continue
            fields = [field.strip() for field in line.split(",")]
            count += 1
            if count > MAX_UNITS:
                raise MediaError("%s has more than %d frames and packets: more than a fingerprint holds"
                                 % (_name(path), MAX_UNITS))
            try:
                position, size, sha256 = int(fields[0]), int(fields[4]), fields[5]
                if len(fields) != 6 or position < 0 or not _SHA256.match(sha256):
                    raise ValueError(line)
                hashes[position].append(sha256)
            except (ValueError, IndexError):
                raise MediaError("%s: ffmpeg wrote a line that is no frame hash" % _name(path)) from None
            if mapped[position]["codec_type"] == "video" and sizes.setdefault(position, size) != size:
                raise MediaError("%s holds frames of more than one size or format in stream %d, which a fingerprint "
                                 "does not hold" % (_name(path), mapped[position]["index"]))
    return {stream["index"]: hashes[position] for position, stream in enumerate(mapped)}


def _listed(hasher, units):
    """Put a list of units into a hash as the one JSON form every digest of nanolize uses
    (records.canonical) writes it, a few thousand units at a time: the text is never built whole."""
    hasher.update(b"[")
    for start in range(0, len(units), 4096):
        hasher.update((("," if start else "") + canonical(units[start:start + 4096])[1:-1]).encode("utf-8"))
    hasher.update(b"]")


def units_digest(units):
    """The digest of one stream's units: records.digest of the list, taken in pieces."""
    hasher = hashlib.sha256()
    _listed(hasher, units)
    return hasher.hexdigest()


def digest(fingerprint):
    """The digest of a fingerprint: records.digest of everything in it but the digest itself, taken
    in pieces (the units of a long film are a text of a hundred megabytes)."""
    hasher, comma = hashlib.sha256(b"{"), ""
    for key in sorted(name for name in fingerprint if name != "digest"):
        hasher.update((comma + canonical(key) + ":").encode("utf-8"))
        value, comma = fingerprint[key], ","
        if key != "units" or not isinstance(value, dict) or not all(isinstance(units, list) for units in value.values()):
            hasher.update(canonical(value).encode("utf-8"))
            continue
        hasher.update(b"{")
        for number, index in enumerate(sorted(value)):
            hasher.update(("," if number else "").encode() + canonical(index).encode("utf-8") + b":")
            _listed(hasher, value[index])
        hasher.update(b"}")
    hasher.update(b"}")
    return hasher.hexdigest()


def _facts(stream):
    """What a fingerprint keeps of ffprobe's description of a stream, apart from its units."""
    fact = {"index": stream["index"]}
    fact.update({RENAMED.get(key, key): stream[key] for key in STREAM_KEYS if stream.get(key) is not None})
    tags = {str(key).lower(): value for key, value in (stream.get("tags") or {}).items()}
    if tags.get("language") is not None:
        fact["language"] = tags["language"]
    fact["disposition"] = sorted(flag for flag, value in (stream.get("disposition") or {}).items() if value)
    shown = [entry for entry in stream.get("side_data_list") or ()
             if not (isinstance(entry, dict) and entry.get("side_data_type") in UNSHOWN)]
    if shown:
        fact["side_data"] = shown
    if stream.get("codec_type") not in SHAPE:
        # What is not decoded is held as it is in the file: its private data here (the styles of
        # subtitles, the whole of an attachment), its packets as units.
        fact["extradata"] = str(stream.get("extradata_hash", "")).rpartition(":")[2].lower() or None
        if stream.get("codec_type") == "attachment":
            fact["attachment"] = [tags.get("filename"), tags.get("mimetype")]
    return fact


def fingerprint(path, tools=None, timeout=TIMEOUT, root=None):
    """The fingerprint of the media file at ``path`` (see the module):

        {"schema": 2, "kind": "video", "decoder": "ffmpeg <version> build <digest>",
         "container": {"format", "start_time", "duration", "streams": how many, "chapters": [[time base, start,
                       end, title], ...]},
         "streams": [{"index", "type", "codec", ...STREAM_KEYS..., "language", "disposition": [flags that are set],
                      "side_data": [...], "frame_facts" | "extradata", "units": how many,
                      "sha256": of this stream's units}, ...],
         "units": {"<stream index>": [[pts, duration, sha256], ...]},
         "digest": of everything above}

    Every stream has its units: a decoded frame's time and duration as the file has them, in the
    stream's ``time_base``, with the hash of the decoded picture or samples; for a stream that is
    not decoded, each packet's with the hash of its bytes. ``tools`` is what ``tools()`` answers
    (found when not given), ``timeout`` the seconds each run of a program may take. With ``root``,
    the tree a render left the file in, the file must lie below it and no directory on the way may
    be a link. MediaError for a file that cannot be fingerprinted, which includes every file that
    holds something a fingerprint does not."""
    found = _found(tools)
    path, state = _file(path, root)
    name = _name(path)
    if _text(path):
        raise MediaError("%s is text, not a media file" % name)
    described, streams, chapters = _probe(path, found, timeout)
    if not streams:
        raise MediaError("%s has no stream: nothing of it can be compared" % name)
    if not any(stream.get("codec_type") in SHAPE for stream in streams):
        raise MediaError("%s has no video and no audio stream: nothing of it can be decoded" % name)
    for stream in streams:
        tags = {str(key).lower(): value for key, value in (stream.get("tags") or {}).items()}
        if str(tags.get("alpha_mode", "0")) != "0" and not _ALPHA.match(str(stream.get("pix_fmt"))):
            raise MediaError("%s holds transparency in stream %d that the decoder does not give, which a "
                             "fingerprint does not hold" % (name, stream["index"]))
    if "mov" in str(described.get("format_name", "")).split(","):
        _plain_speed(path)
    times, said, packets = _frames(path, streams, found, timeout)
    hashes = _decode(path, streams, found, timeout)
    units = dict(packets)
    for index, hashed in hashes.items():
        if len(hashed) != len(times[index][0]):
            raise MediaError("%s: ffmpeg decodes %d frames of stream %d and ffprobe %d, so their times are not known"
                             % (name, len(hashed), index, len(times[index][0])))
        units[index] = [list(unit) for unit in zip(times[index][0], times[index][1], hashed)]
    _unchanged(path, state)
    facts = []
    for stream in streams:
        fact, index = _facts(stream), stream["index"]
        if index in said:
            fact["frame_facts"] = said[index]
        fact.update(units=len(units[index]), sha256=units_digest(units[index]))
        facts.append(fact)
    container = {"format": described.get("format_name"), "start_time": described.get("start_time"),
                 "duration": described.get("duration"), "streams": len(streams),
                 "chapters": [[chapter.get("time_base"), chapter.get("start"), chapter.get("end"),
                               (chapter.get("tags") or {}).get("title")] for chapter in chapters]}
    result = {"schema": SCHEMA, "kind": KIND, "decoder": "ffmpeg %s build %s" % (found["version"], found["build"]),
              "container": container, "streams": facts,
              "units": {str(stream["index"]): units[stream["index"]] for stream in streams}}
    result["digest"] = digest(result)
    return result


def check(value, name="fingerprint"):
    """``value`` if it is a fingerprint this version reads and its digest is that of its content;
    else a ValueError that says what is wrong with it. This proves that a fingerprint agrees with
    itself, not who made it: the digest has no key."""
    try:
        sound = (isinstance(value, dict) and value["schema"] == SCHEMA and value["kind"] == KIND
                 and isinstance(value["decoder"], str) and isinstance(value["container"], dict)
                 and isinstance(value["streams"], list)
                 and isinstance(value["units"], dict) and isinstance(value["digest"], str)
                 and all(isinstance(stream, dict) and type(stream["index"]) is int and type(stream["units"]) is int
                         for stream in value["streams"])
                 and all(isinstance(units, list) and all(
                     isinstance(unit, list) and len(unit) == 3 and type(unit[0]) is int
                     and type(unit[1]) is int and isinstance(unit[2], str) for unit in units)
                     for units in value["units"].values()))
    except (KeyError, TypeError):
        sound = False
    if not sound:
        raise ValueError("The %s is no video fingerprint of schema %d" % (name, SCHEMA))
    if digest(value) != value["digest"]:
        raise ValueError("The %s's digest is not that of its content" % name)
    return value


def load(path):
    """The fingerprint saved at ``path`` (``check``ed). ValueError for a file that is none."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError("%s is no fingerprint file: %s" % (_name(path), type(error).__name__)) from None
    return check(value, _name(path))


def ranges(numbers):
    """Ascending numbers as closed ranges: [3, 4, 5, 9] is [[3, 5], [9, 9]]."""
    found = []
    for number in numbers:
        if found and number == found[-1][1] + 1:
            found[-1][1] = number
        else:
            found.append([number, number])
    return found


def facts(ref, cand):
    """The structure findings of ``compare``: every fact of the container or of a stream that two
    fingerprints (or two dictionaries with a fingerprint's ``container`` and ``streams``) do not share.
    A stream's ``sha256`` is no fact: it says what the stream's units hold."""
    structure = []
    container = {key: [ref["container"].get(key), cand["container"].get(key)]
                 for key in sorted(set(ref["container"]) | set(cand["container"]))
                 if ref["container"].get(key) != cand["container"].get(key)}
    if container:
        structure.append({"container": container})
    ours, theirs = ({stream["index"]: stream for stream in side["streams"]} for side in (ref, cand))
    for index in sorted(set(ours) | set(theirs)):
        if index not in ours or index not in theirs:
            structure.append({"stream": index, "missing": "reference" if index not in ours else "candidate"})
            continue
        a, b = ours[index], theirs[index]
        fields = {key: [a.get(key), b.get(key)] for key in sorted(set(a) | set(b))
                  if key != "sha256" and a.get(key) != b.get(key)}
        if fields:
            structure.append({"stream": index, "fields": fields})
    return structure


def compare(ref, cand):
    """Where the fingerprint ``cand`` differs from the reference ``ref``:

        {"equal": bool,
         "structure": [{"container": {field: [ref, cand]}} | {"stream": index, "fields": {field: [ref, cand]}}
                       | {"stream": index, "missing": "candidate" | "reference"}, ...],
         "streams": [{"stream": index, "type", "units": [ref's count, cand's count], "equal": how many,
                      "differs": [[first, last], ...], "first": number | None, "timing": [[first, last], ...]}]}

    ``structure`` lists every fact of the container or of a stream that is not the same: another
    codec, picture size or pixel format, another number of frames (``units``), another flag, a
    stream one side lacks. ``streams`` has one entry for each stream of the reference: of the units
    both sides have, how many hold the same content (``equal``), which do not (``differs``, ranges
    of unit numbers from 0) and which stand at another time or last differently (``timing``).
    ``first`` is the first unit that is not the same content: a differing one, or the first one a
    side lacks where the shorter side is equal as far as it goes. Counts and numbers only, no hash.
    ``equal`` is true exactly when nothing is listed, which is when the two digests are the same.

    ValueError for a side that is no fingerprint; Incomparable for two that different decoders made."""
    ref, cand = check(ref, "reference fingerprint"), check(cand, "candidate fingerprint")
    if ref["decoder"] != cand["decoder"]:
        raise Incomparable("The reference fingerprint was made by %s and the candidate's by %s: decoders differ in "
                           "the last bit of a sample, so only fingerprints of one decoder are compared"
                           % (ref["decoder"], cand["decoder"]))
    structure = facts(ref, cand)
    ours = {stream["index"]: stream for stream in ref["streams"]}
    streams = []
    for index in sorted(ours):
        if str(index) not in ref["units"]:
            continue
        a, b = ref["units"][str(index)], cand["units"].get(str(index), [])
        shared = min(len(a), len(b))
        content = [number for number in range(shared) if a[number][2] != b[number][2]]
        timing = [number for number in range(shared) if a[number][:2] != b[number][:2]]
        streams.append({"stream": index, "type": ours[index].get("type"), "units": [len(a), len(b)],
                        "equal": shared - len(content), "differs": ranges(content),
                        "first": content[0] if content else shared if len(a) != len(b) else None,
                        "timing": ranges(timing)})
    same = not structure and all(entry["first"] is None and not entry["timing"] for entry in streams)
    if same != (ref["digest"] == cand["digest"]):  # a fact this comparison does not look at: never called equal
        structure.append({"digest": "differs"})
        same = False
    return {"equal": same, "structure": structure, "streams": streams}


def save(fingerprint, path):
    """Write a fingerprint to ``path`` as ``load`` and ``of`` read it."""
    write_json(path, check(fingerprint), indent=None)


def of(path, tools=None, timeout=TIMEOUT):
    """The fingerprint a path stands for: the one saved there (a JSON file, ``load``) or the one of
    the media file there (``fingerprint``). For a person's own files: a saved fingerprint says what
    its writer chose to say, so a job never reads a candidate's side this way."""
    given = _file(path)[0]
    with open(given, "rb") as file:
        head = file.read(64).lstrip()
    return load(given) if head.startswith(b"{") else fingerprint(given, tools, timeout)


def is_media(path, tools=None, timeout=60):
    """What kind of media the file at ``path`` is: "video" (a moving picture, with or without sound),
    "audio" (sound alone), "image" (one still picture), or None for everything else.

    A file is media when ffprobe reads its header as one of CONTAINERS, with more than a guess
    (SCORE), and finds a picture or a sound in it; nothing of it is decoded. Text is never media,
    and is not even shown to ffprobe: a source file, a document, a playlist, a picture written as
    text (SVG). Neither is a file that cannot be read, or a link to one. A picture attached to a
    sound file (a cover) does not make it a video. ToolMissing where there is no ffprobe: that is
    not an answer about the file."""
    found = _found(tools)
    try:
        given = _file(path)[0]
        if not os.path.getsize(given) or _text(given):
            return None
        described, streams, _ = _probe(given, found, timeout, CONTAINERS, bounded=False)
    except (OSError, MediaError):
        return None
    if (_whole(described.get("probe_score")) or 0) <= SCORE:
        return None
    kinds = {stream.get("codec_type") for stream in streams
             if not (stream.get("disposition") or {}).get("attached_pic")}
    if "video" in kinds:
        return "image" if set(str(described.get("format_name", "")).split(",")) & set(IMAGES) else "video"
    return "audio" if "audio" in kinds else None


def _first(path, kind, found, timeout):
    """ffprobe's description of the first stream of a kind ("video", "audio") in the file at ``path``."""
    for stream in _probe(path, found, timeout, CONTAINERS)[1]:
        if stream.get("codec_type") == kind:
            return stream
    raise MediaError("%s has no %s stream: there is nothing of it to measure" % (_name(path), kind))


def _measured(graph, kept, paths, found, timeout, wanted):
    """What a measuring filter printed for each frame of two files put through ``graph``:
    [{key: value}, ...], of the keys the pattern ``wanted`` finds (its first group the key, its last
    the value). ``kept`` are the options that leave the other kinds of stream out."""
    arguments = [found["ffmpeg"], "-nostdin", "-v", "error"]
    for path in paths:
        named = _named(path, CONTAINERS)
        arguments += ["-threads", str(THREADS), "-noautorotate", *named[:-1], "-i", named[-1]]
    arguments += ["-filter_complex_threads", "1", "-filter_complex", graph, *kept, "-threads", "1", "-f", "null", "-"]
    frames = []
    with contextlib.closing(_lines(arguments, timeout, paths)) as lines:
        for line in lines:
            if line.startswith("frame:"):
                if len(frames) >= MAX_UNITS:
                    raise MediaError("%s against %s has more than %d frames: more than is measured"
                                     % (_name(paths[1]), _name(paths[0]), MAX_UNITS))
                frames.append({})
                continue
            value = wanted.match(line)
            if value and frames:
                figure = value.group(value.lastindex)
                frames[-1]["".join(value.groups()[:-1])] = float("-inf") if figure == "-inf" else float(figure)
    return frames


def magnitude(ref_path, cand_path, tools=None, block=1, timeout=TIMEOUT):
    """How far the pictures of two videos are apart, frame by frame: [[mean, largest], ...], one pair
    for each frame both have, in order.

    The first video stream of each file is decoded and the two are laid over each other, the n-th
    frame of one over the n-th of the other (their times are ``compare``'s matter). ``mean`` is
    the mean absolute difference of a frame's samples and ``largest`` the largest one, each of the
    plane (luma or a chroma) where it is greatest. The pictures must have one size, and a picture
    that is not YUV is converted to it before it is measured.

    With ``block`` 1 the samples are the picture's own, in the levels of its own depth (0 to 255
    for 8 bits), and ``largest`` is a whole number: the largest step of one pixel.

    With ``block`` above 1 each side is first reduced to the means of ``block`` by ``block`` pixels,
    so that noise which does not move a region's brightness nearly vanishes and a change of a region
    stays. The means are taken at 16 bits with every plane at the picture's full size, and both
    figures are fractions of a level of 8 bits: rounded to whole levels, a mean that lies near a
    half would step by chance (measured on 56 honest renders of a noisy film: the worst one lay 1.62
    times above the original's own differences with rounded means and 1.42 times with these, and
    real changes at least 1.83 times against 2.39).

    MediaError as ``fingerprint`` has it."""
    found = _found(tools)
    ref, cand = _file(ref_path)[0], _file(cand_path)[0]
    if type(block) is not int or block < 1:
        raise ValueError("block is a whole number of pixels, 1 or more")
    sizes = ["%sx%s" % (picture.get("width"), picture.get("height"))
             for picture in (_first(path, "video", found, timeout) for path in (ref, cand))]
    if sizes[0] != sizes[1]:
        raise MediaError("The pictures of %s (%s) and %s (%s) are not one size: they cannot be laid over each other"
                         % (_name(ref), sizes[0], _name(cand), sizes[1]))
    # Frames are paired by their order, whatever time each container gives them: the n-th with the n-th.
    each = "settb=1,setpts=N"
    if block > 1:  # the means of block by block pixels: a picture of a sixteenth the width for 16
        size = "w='max(1,iw/%d)':h='max(1,ih/%d)'" % (block, block)
        each += ",format=yuv444p16le,scale=" + size + ":flags=area"
    graph = ("[0:v:0]%s[reference];[1:v:0]%s[candidate];[reference][candidate]blend=all_mode=difference:shortest=1,"
             "signalstats,metadata=mode=print:file=-" % (each, each))
    frames = _measured(graph, ["-an", "-sn", "-dn"], [ref, cand], found, timeout,
                       re.compile(r"lavfi\.signalstats\.([YUV])(AVG|MAX)=([0-9.eE+-]+)\s*\Z"))
    try:
        figures = [[max(frame["YAVG"], frame["UAVG"], frame["VAVG"]), max(frame["YMAX"], frame["UMAX"], frame["VMAX"])]
                   for frame in frames]
    except KeyError:
        raise MediaError("%s against %s: ffmpeg measured a frame without its figures"
                         % (_name(cand), _name(ref))) from None
    return ([[mean, int(largest)] for mean, largest in figures] if block == 1 else
            [[mean / 256, largest / 256] for mean, largest in figures])


def sound(ref_path, cand_path, tools=None, window=1024, timeout=TIMEOUT):
    """How far the sound of two files is apart, stretch by stretch: [[rms, peak], ...], one pair for
    each ``window`` samples both have, in order (the last stretch may be shorter).

    The first audio stream of each file is decoded and one is taken from the other, sample by sample
    in their order. ``rms`` is the root of the mean square of that difference over the stretch, all
    channels together, and ``peak`` its largest absolute sample, both as fractions of full scale: 0.0
    where the two are the same samples. The two streams must have one sample rate and one number of
    channels. MediaError as ``fingerprint`` has it."""
    found = _found(tools)
    ref, cand = _file(ref_path)[0], _file(cand_path)[0]
    if type(window) is not int or window < 1:
        raise ValueError("window is a whole number of samples, 1 or more")
    shapes = [(stream.get("sample_rate"), stream.get("channels"))
              for stream in (_first(path, "audio", found, timeout) for path in (ref, cand))]
    if shapes[0] != shapes[1] or type(shapes[0][1]) is not int or shapes[0][1] < 1:
        raise MediaError("The sound of %s (%s Hz, %s channels) and of %s (%s Hz, %s channels) cannot be taken from "
                         "each other" % (_name(ref), *shapes[0], _name(cand), *shapes[1]))
    channels = shapes[0][1]
    # Both streams side by side, then each channel of the one less the same channel of the other.
    less = "|".join("c%d=c%d-c%d" % (channel, channel, channel + channels) for channel in range(channels))
    measure = "astats=metadata=1:reset=1:measure_perchannel=none"
    graph = ("[0:a:0][1:a:0]amerge=inputs=2,pan=%dc|%s,asetnsamples=n=%d:p=0,%s:measure_overall=RMS_level+Peak_level,"
             "ametadata=mode=print:file=-" % (channels, less, window, measure))
    frames = _measured(graph, ["-vn", "-sn", "-dn"], [ref, cand], found, timeout,
                       re.compile(r"lavfi\.astats\.Overall\.(RMS|Peak)_level=(-inf|[0-9.eE+-]+)\s*\Z"))
    try:  # levels are decibels of full scale: no difference at all is minus infinity
        return [[10 ** (frame[key] / 20) for key in ("RMS", "Peak")] for frame in frames]
    except KeyError:
        raise MediaError("%s against %s: ffmpeg measured a stretch of sound without its figures"
                         % (_name(cand), _name(ref))) from None


def report(reference, candidate, tools=None, timeout=TIMEOUT):
    """``compare`` of what two paths stand for (``of``: a media file or a saved fingerprint), with
    each side's path and digest: the answer of ``nanolize product-compare``, a person's command."""
    ref, cand = of(reference, tools, timeout), of(candidate, tools, timeout)
    return {"schema_version": 1, "operation": "product_compare", **compare(ref, cand),
            "reference": {"path": str(reference), "digest": ref["digest"]},
            "candidate": {"path": str(candidate), "digest": cand["digest"]}}
