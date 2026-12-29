"""Synthesize the full soundtrack and write a 24-bit stereo WAV."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from .mix import PAIRS, RATE, finish, premix

ROOT = Path(__file__).resolve().parents[2]
SCORE_SHA256 = "d2d02eb2e8293ef997bea4c988f4b08374770bef738f4c902b60d0f3b122a4ef"
# SHA-256 of both interleaved channels decoded to little-endian float32.
REFERENCE = "feec86b696e9b0b2ad5a5f3e0dbec80d46a58460ff2f8b4899f3155c4f54515c"


def _scene_python():
    if os.environ.get("C2V_PYTHON"):
        return os.environ["C2V_PYTHON"]
    blender = shutil.which(os.environ.get("BLENDER", "blender"))
    if blender:
        bundled = Path(blender).resolve().parent / "4.5/python/bin/python3.11"
        if bundled.is_file():
            return bundled
    return sys.executable


def _ffmpeg(*args, data=None):
    cmd = [
        os.environ.get("FFMPEG", "ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        *args,
    ]
    return subprocess.check_output(cmd, input=data)


def _decode(path, data=None):
    raw = _ffmpeg(
        "-i",
        path,
        "-vn",
        "-map",
        "0:a:0",
        "-ar",
        str(RATE),
        "-ac",
        "2",
        "-f",
        "f32le",
        "pipe:1",
        data=data,
    )
    return np.frombuffer(raw, "<f4").reshape(-1, 2)


def _print_wav(x, destination):
    if x.shape != (PAIRS, 2) or not np.isfinite(x).all() or np.abs(x).max() >= 1:
        raise ValueError("Invalid length, non-finite samples or clipping in stereo mix")
    return _ffmpeg(
        "-f",
        "f32le",
        "-ac",
        "2",
        "-ar",
        str(RATE),
        "-i",
        "pipe:0",
        "-c:a",
        "pcm_s24le",
        "-f",
        "wav",
        destination,
        data=x.astype("<f4", copy=False).tobytes(),
    )


def score_path(strict=False):
    """Only mix the reference recording when explicitly supplied by its holder."""
    value = os.environ.get("C2V_SCORE")
    if value is None:
        if strict:
            raise SystemExit("Strict audio comparison requires the licensed C2V_SCORE input.")
        return None
    path = Path(value)
    if not path.is_absolute() or not path.is_file():
        raise SystemExit("Set C2V_SCORE to the absolute path of the licensed recording.")
    if path.stat().st_size != 7481280 or hashlib.sha256(path.read_bytes()).hexdigest() != SCORE_SHA256:
        raise SystemExit("C2V_SCORE does not match the reference recording in docs/SOURCES.md.")
    return path


def build(work, verify=False):
    score = score_path(verify)
    print("Mixing with the supplied score" if score else "Mixing effects only", flush=True)
    output = work.resolve() / "audio"
    output.mkdir(parents=True, exist_ok=True)
    master = output / "master.wav"
    with TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        # Keep the synthesized scene beds separate from the stereo master.
        subprocess.run(
            [_scene_python(), "-B", ROOT / "tools/audio.py", stage],
            check=True,
        )
        music = _decode(score) if score else np.zeros((8974904, 2), dtype=np.float32)
        mix, backing = premix(music, _decode(stage / "ambience.wav"))
        # The credit cue uses samples from the 24-bit print. Keep this
        # quantization step in memory, including FFmpeg's rounding behavior.
        # A seekable WAV lets the encoder finalize both RIFF chunk sizes.
        optical = stage / "premix.wav"
        _print_wav(mix, optical)
        printed = _decode(optical)
        staged = stage / "master.wav"
        _print_wav(finish(printed, backing), staged)
        if verify:
            pcm = _decode(staged)
            digest = hashlib.sha256(pcm).hexdigest()
            if digest != REFERENCE:
                raise ValueError(
                    f"Stereo PCM differs from the reference. Decoded SHA-256 {digest}"
                )
            print(f"Verified {len(pcm):,} stereo pairs at {RATE} Hz")
        staged.replace(master)
    return master


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="Output directory")
    parser.add_argument("--verify", action="store_true", help="Require a bit-exact decoded master")
    args = parser.parse_args()
    print(build(args.work, args.verify))


if __name__ == "__main__":
    main()
