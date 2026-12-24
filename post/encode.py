"""Encode the graded rally shot with the synchronized onboard mix."""

import argparse
import json
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
import wave

FILTER = ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
          "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv")
TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-color_range", "tv"]
FRAMES = 960
FIRST = 1001
AUDIO_SAMPLES = 40 * 48000


def check_inputs(frames, sound):
    for number in range(FIRST, FIRST + FRAMES):
        path = frames / f"{number}.png"
        with path.open("rb") as file:
            header = file.read(26)
        if (len(header) != 26 or header[:8] != b"\x89PNG\r\n\x1a\n"
                or struct.unpack(">IIBB", header[16:]) != (3840, 2160, 8, 2)):
            raise ValueError(f"Expected a 4K, 8-bit RGB PNG at {path}")
    if (frames / f"{FIRST + FRAMES}.png").exists():
        raise ValueError("Unexpected frame after the end of the shot")
    with wave.open(str(sound), "rb") as track:
        if (track.getnchannels(), track.getframerate(), track.getsampwidth(),
                track.getnframes()) != (2, 48000, 2, AUDIO_SAMPLES):
            raise ValueError("Expected 40 seconds of 48 kHz stereo 16-bit PCM")


def encode(ffmpeg, frames, sound, destination):
    # The PNG sequence and WAV end together. Limiting the video packet count
    # at the muxer can truncate the final audio packets.
    subprocess.run([
        ffmpeg, "-nostdin", "-n", "-hide_banner", "-loglevel", "error", "-xerror",
        "-framerate", "24", "-start_number", str(FIRST), "-threads", "8",
        "-i", str(frames / "%04d.png"), "-i", str(sound), "-map", "0:v:0", "-map", "1:a:0",
        "-filter_threads", "4", "-vf", FILTER, "-c:v", "libx264", "-threads", "32",
        "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", *TAGS,
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-video_track_timescale", "12288", str(destination)
    ], check=True)


def verify(ffmpeg, movie):
    report = subprocess.check_output(
        [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(movie),
         "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-f", "framecrc", "-"],
        text=True)
    lines = report.splitlines()
    for tag in ["#tb 0: 1/12288", "#tb 1: 1/48000", "#dimensions 0: 3840x2160",
                "#codec_id 0: h264", "#codec_id 1: aac", "#sample_rate 1: 48000"]:
        if tag not in lines:
            raise ValueError(f"Missing stream property {tag}")
    times = [[], []]
    for line in lines:
        if line and not line.startswith("#"):
            stream, _, pts, duration = map(int, line.split(",")[:4])
            times[stream].append((pts, duration))
    if sorted(times[0]) != [(i * 512, 512) for i in range(FRAMES)]:
        raise ValueError("Video timestamps do not cover all 960 frames at 24 fps")
    # The native AAC encoder inserts one packet of priming before time zero.
    if times[1] != [(i, 1024) for i in range(-1024, AUDIO_SAMPLES, 1024)]:
        raise ValueError("Audio packets do not cover the 40-second timeline")

    probe = shutil.which("ffprobe")
    if probe:
        data = subprocess.check_output(
            [probe, "-v", "error", "-show_streams", "-of", "json", str(movie)])
        video, audio = json.loads(data)["streams"]
        expected = dict(pix_fmt="yuv420p", color_space="bt709", color_primaries="bt709",
                        color_transfer="bt709", color_range="tv", start_pts=0)
        if any(video.get(k) != v for k, v in expected.items()):
            raise ValueError("Unexpected picture format or color tags")
        if audio["channels"] != 2 or audio["start_pts"] != 0:
            raise ValueError("Unexpected channel count or audio offset")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory containing graded/ and sound/")
    parser.add_argument("--weather", choices=("rainy", "dry", "sunny"), default="rainy")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable with libx264 and AAC")
    parser.add_argument("--verify-only", action="store_true", help="Check an existing export")
    parser.add_argument("--force", action="store_true", help="Replace an existing export")
    args = parser.parse_args()
    output = args.output.resolve()
    movie = output / f"rally-{args.weather}-4k.mp4"
    if args.verify_only:
        verify(args.ffmpeg, movie)
    else:
        if movie.exists() and not args.force:
            parser.error(f"{movie} exists. Use --force to replace it.")
        frames, sound = output / "graded", output / "sound" / "ambience.wav"
        check_inputs(frames, sound)
        with TemporaryDirectory(dir=output) as work:
            temp = Path(work) / movie.name
            encode(args.ffmpeg, frames, sound, temp)
            verify(args.ffmpeg, temp)
            temp.replace(movie)
    print(f"Verified {movie} (3840 x 2160, 960 frames, 24 fps, 40 seconds)")


if __name__ == "__main__":
    main()
