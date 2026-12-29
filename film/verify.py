"""Check packet timing, a complete UHD decode, the PCM print and the file digest."""
import hashlib
import json
import os
import struct
import subprocess

from .press import RATE, TICKS, TOTAL, ffmpeg

FILE_SHA256 = "d9789223da2f5350be7296ed76f995d2e2e3e86cd9b2e7b40265821d2fc7be68"
# SHA-256 over the concatenated binary digests of the decoded 10-bit pictures.
PICTURES_SHA256 = "ae6f89d74c9dbbcc3fd795e777435aa3b24279d68deea11face245feb568541e"
PCM_SHA256 = "feec86b696e9b0b2ad5a5f3e0dbec80d46a58460ff2f8b4899f3155c4f54515c"


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4194304), b""):
            value.update(block)
    return value.hexdigest()


def faststart(path):
    with path.open("rb") as stream:
        while head := stream.read(8):
            size, tag = struct.unpack(">I4s", head)
            used = 8
            if size == 1:
                size, = struct.unpack(">Q", stream.read(8))
                used = 16
            require(size >= used, "Invalid MP4 box")
            if tag == b"moov":
                return True
            if tag == b"mdat":
                return False
            stream.seek(size - used, 1)
    return False


def verify(path, strict_pcm=False):
    data = json.loads(subprocess.check_output([
        os.environ.get("FFPROBE", "ffprobe"), "-v", "error", "-show_streams",
        "-show_entries", "packet=stream_index,pts,dts,duration", "-of", "json", str(path)]))
    video, audio = data["streams"]
    for stream, expected in (
        (video, dict(codec_name="hevc", codec_tag_string="hvc1", width=3840, height=2160,
                     pix_fmt="yuv420p10le", avg_frame_rate="24/1", nb_frames=str(TOTAL),
                     color_transfer="bt709", color_primaries="bt709", color_space="bt709",
                     color_range="tv")),
        (audio, dict(codec_name="alac", channels=2, sample_rate=str(RATE),
                     bits_per_raw_sample="24")),
    ):
        for name, want in dict(expected, start_pts=0, duration_ts=TOTAL*TICKS,
                               time_base="1/48000").items():
            require(stream.get(name) == want, f"{name}: got {stream.get(name)}, expected {want}")
    require(faststart(path), "MP4 needs fast start")
    pts = []
    samples = 0
    for packet in data["packets"]:
        if packet["stream_index"] == video["index"]:
            require(packet["duration"] == TICKS and packet["dts"] == (len(pts) - 2) * TICKS,
                    f"Bad video decode time at packet {len(pts)}")
            pts.append(packet["pts"])
        else:
            require(packet["pts"] == packet["dts"] == samples, f"Sound gap at {samples}")
            samples += packet["duration"]
    require(sorted(pts) == list(range(0, TOTAL*TICKS, TICKS)), "Bad video presentation times")
    require(samples == TOTAL*TICKS, f"Bad sample count {samples}")
    read = ffmpeg() + ["-threads", "8", "-i", str(path)]
    pcm = subprocess.check_output(read + ["-map", "0:a:0", "-f", "f32le", "-"])
    require(len(pcm) == samples * 8, "Short PCM decode")
    sound = hashlib.sha256(pcm).hexdigest()
    records = subprocess.check_output(read + [
        "-map", "0:v:0", "-pix_fmt", "yuv420p10le", "-fps_mode", "passthrough",
        "-threads", "2", "-f", "framehash", "-hash", "sha256", "-"]).decode()
    rows = [line.split(",") for line in records.splitlines() if not line.startswith("#")]
    require(len(rows) == TOTAL, f"Decoded {len(rows)} video frames")
    for i, row in enumerate(rows):
        require(int(row[2]) == i and int(row[4]) == 3840*2160*3, f"Bad decode at frame {i+1}")
    sha = digest(path)
    report = dict(frames=len(rows), fps=24, stereo_pairs=samples, pcm_sha256=sound,
                  pcm_match=sound == PCM_SHA256, mp4_sha256=sha, byte_match=sha == FILE_SHA256,
                  picture_sequence_sha256=hashlib.sha256(b"".join(
                      bytes.fromhex(row[-1].strip()) for row in rows)).hexdigest())
    report["picture_match"] = report["picture_sequence_sha256"] == PICTURES_SHA256
    print(json.dumps(report, indent=2))
    if strict_pcm:
        require(report["pcm_match"], "PCM differs from the delivery")
    return report
