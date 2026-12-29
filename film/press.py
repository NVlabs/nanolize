"""Grade the edit once, encode independent closed GOPs and interleave lossless sound."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from fractions import Fraction
import heapq
import json
import os
from pathlib import Path
import subprocess
import tempfile

import av
import cv2
import numpy as np

from . import color, optical

NAME = "Concorde_Chases_the_Sun_4K24.mp4"
RATE = 48000
TICKS = RATE // 24
TOTAL = 4778
STARTS = (1, 279, 423, 721, 776, 832, 1497, 1713, 1929, 2050, 2122, 2279,
          2798, 2937, 3060, 3103, 3310, 3435, 3740, 3956, 4487)
REELS = dict(zip(STARTS, [s - 1 for s in STARTS[1:]] + [TOTAL]))
GRADED = (
    (776, 831, "sea"), (1773, 1883, "map"), (2798, 2936, "wing"),
    (2937, 3059, "roof"), (3375, 3415, "light"), (3740, 3930, "light"),
)


def check_edit():
    edit = json.loads(Path(__file__).with_name("edit.json").read_text())
    cursor = 1
    for row in edit["clips"]:
        n = row["frames"]
        if n <= 0 or row["first"] != cursor or row["last"] != cursor + n - 1:
            raise ValueError(f"Broken edit at {row}")
        if "from" in row and row["to"] - row["from"] + 1 != n:
            raise ValueError(f"Inconsistent source handles for {row}")
        cursor += n
    if cursor != TOTAL + 1 or edit["fps"] != 24 or edit["frames"] != TOTAL:
        raise ValueError("The film must contain 4,778 frames at 24 fps")
    print(f"{len(edit['clips'])} cuts, {TOTAL} frames, {TOTAL*TICKS} stereo pairs", flush=True)


def source(f):
    for a, b, role in GRADED:
        if a <= f <= b:
            return role, np.uint16
    return ("optical" if optical.in_print(f) else "base/seq"), np.uint8


def picture(work, f):
    folder, kind = source(f)
    file = work / folder / f"{f:06d}.png"
    bgr = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)
    if bgr is None or bgr.shape != (2160, 3840, 3) or bgr.dtype != kind:
        raise ValueError(f"Expected 3840 x 2160 RGB {np.dtype(kind)} at {file}")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    if kind == np.uint16:
        return rgb
    graded = color.grade(rgb, f)
    if f < 12 or 4470 < f <= 4486:
        gain = min(1., (f - 1) / 10., (4487 - f) / 14.)
        graded = cv2.multiply(graded, (1., 1., 1., 1.), scale=gain)
    return graded


def ffmpeg():
    return [os.environ.get("FFMPEG", "ffmpeg"), "-nostdin", "-v", "error", "-xerror"]


def part(work, first):
    return work / "reels" / f"{first:04d}.mp4"


def encode(work, first):
    last = REELS[first]
    cv2.setNumThreads(1)
    target = part(work, first)
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"Printing frames {first}–{last}", flush=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as stage:
        video = Path(stage) / target.name
        cmd = ffmpeg() + [
            "-f", "rawvideo", "-pix_fmt", "rgb48le", "-video_size", "3840x2160",
            "-framerate", "24", "-i", "pipe:0", "-filter_threads", "3", "-vf",
            "scale=3840:2160:in_range=full:out_range=tv:out_color_matrix=bt709:"
            "flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p10le",
            "-c:v", "libx265", "-preset", "medium", "-crf", "14", "-tag:v", "hvc1",
            "-x265-params", "pools=14:frame-threads=3:keyint=72:min-keyint=12:open-gop=0:"
            "aq-mode=3:aq-strength=0.86:log-level=error",
            "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
            "-color_trc", "bt709", "-video_track_timescale", "48000",
            "-movie_timescale", "48000", str(video)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process, ThreadPoolExecutor(3) as pool:
            pending = {}
            for f in range(first, last + 4):
                if f <= last:
                    pending[f] = pool.submit(picture, work, f)
                if f >= first + 3:
                    image = pending.pop(f - 3).result()
                    process.stdin.write(memoryview(image.astype("<u2", copy=False)).cast("B"))
            process.stdin.close()
            if process.wait():
                raise RuntimeError(f"HEVC encoder failed on reel {first}")
        with av.open(str(video)) as movie:
            if movie.streams.video[0].frames != last - first + 1:
                raise ValueError(f"Short reel {first}")
        video.replace(target)


def pictures(work, output, config):
    for first, last in REELS.items():
        with av.open(str(part(work, first))) as movie:
            track = movie.streams.video[0]
            if (track.time_base != Fraction(1, RATE) or track.average_rate != 24
                    or track.codec_context.extradata != config):
                raise ValueError(f"Incompatible HEVC headers at {first}")
            pts = set()
            for packet in movie.demux(track):
                if packet.dts is None:
                    continue
                if not pts and not packet.is_keyframe:
                    raise ValueError(f"Open reel at {first}")
                if packet.dts != (len(pts) - 2) * TICKS or packet.duration != TICKS:
                    raise ValueError(f"Decode timestamp discontinuity in reel {first}")
                pts.add(packet.pts)
                packet.dts += (first - 1) * TICKS
                packet.pts += (first - 1) * TICKS
                packet.stream = output
                yield packet
            if pts != set(range(0, (last - first + 1) * TICKS, TICKS)):
                raise ValueError(f"Missing picture in reel {first}")


def samples(movie, output):
    cursor = 0
    track = movie.streams.audio[0]
    if track.time_base != Fraction(1, RATE) or track.channels != 2:
        raise ValueError("Expected 48 kHz stereo")
    for packet in movie.demux(track):
        if packet.dts is None:
            continue
        if packet.dts != cursor or packet.pts != cursor:
            raise ValueError(f"Discontinuous ALAC audio at {cursor}")
        cursor += packet.duration
        packet.stream = output
        yield packet
    if cursor != TICKS * TOTAL:
        raise ValueError(f"Incorrect sound length {cursor}")


def mux(work):
    target = work / NAME
    with tempfile.TemporaryDirectory(dir=work) as stage:
        audio = Path(stage) / "sound.m4a"
        movie = Path(stage) / NAME
        subprocess.run(ffmpeg() + [
            "-i", str(work / "audio/master.wav"), "-map", "0:a:0", "-map_metadata", "-1",
            "-c:a", "alac", "-sample_fmt", "s32p", "-movie_timescale", "48000",
            "-use_editlist", "1", str(audio)], check=True)
        options = {"movflags": "+faststart", "movie_timescale": "48000",
                   "video_track_timescale": "48000", "use_editlist": "1"}
        with ExitStack() as stack:
            src = stack.enter_context(av.open(str(part(work, 1))))
            sound = stack.enter_context(av.open(str(audio)))
            dest = stack.enter_context(av.open(str(movie), "w", options=options))
            video, music = src.streams.video[0], sound.streams.audio[0]
            vo = dest.add_stream_from_template(video)
            ao = dest.add_stream_from_template(music)
            vo.codec_context.codec_tag = video.codec_context.codec_tag
            ao.codec_context.codec_tag = music.codec_context.codec_tag
            frames = pictures(work, vo, video.codec_context.extradata)
            for packet in heapq.merge(frames, samples(sound, ao), key=lambda p: p.dts):
                dest.mux(packet)
        movie.replace(target)
    print(target)
