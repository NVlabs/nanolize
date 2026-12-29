"""Render the sea exterior and write one full-range RGB48 PNG per film frame."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from film.color import grade
from . import FIRST, LAST, layers
from .composite import combine


def selection(text):
    try:
        frames = sorted({int(token) for token in text.split(",")})
    except ValueError:
        raise argparse.ArgumentTypeError("Expected a comma-separated list of film frames") from None
    if frames[0] < FIRST or frames[-1] > LAST:
        raise argparse.ArgumentTypeError(f"Sea frames must lie within {FIRST}–{LAST}")
    return frames


def render(blend, scratch, frames):
    # Reload the locked scene for each volume so each exposure sees just one cloud.
    worker = Path(__file__).with_name("render.py").resolve()
    for layer in ("bell", "sheet", "fringe"):
        ids = [str(f) for f in frames if layer in layers(f)]
        if ids:
            subprocess.run([
                os.environ.get("BLENDER") or "blender", "-b", "-t", "8", "--factory-startup",
                "--disable-autoexec", str(blend), "--python-exit-code", "1", "-P", str(worker),
                "--", layer, str(scratch), *ids,
            ], check=True, env={**os.environ, "C2V_SETUP_ONLY": "0"})


def exposure(path, frame):
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None or image.shape != (2160, 3840, 3) or image.dtype != np.uint8:
        raise ValueError(f"Expected a 3840 x 2160 RGB8 exposure at {path}")
    rgb = grade(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), frame)
    if rgb.dtype != np.uint16 or rgb.shape != image.shape:
        raise ValueError(f"Expected an RGB48 grade at F{frame}")
    return rgb


def compose(frame, seq, scratch):
    filename = f"{frame:06d}.png"
    passes = layers(frame)
    if not passes:
        return exposure(seq / filename, frame)
    sheet = exposure(scratch / f"{passes[0]}-{filename}", frame)
    if len(passes) == 1:
        return sheet
    fringe = exposure(scratch / f"{passes[1]}-{filename}", frame)
    clear = exposure(seq / filename, frame)
    return combine(frame, sheet, fringe, clear)


def run(work, frames):
    base = work / "base"
    seq = base / "seq"
    blend = base / "build" / "C.S1" / "locked.blend"
    if any(layers(f) for f in frames) and not blend.is_file():
        raise FileNotFoundError(f"Build and lock C.S1 first: {blend}")
    for frame in frames:
        plate = seq / f"{frame:06d}.png"
        if len(layers(frame)) != 1 and not plate.is_file():
            raise FileNotFoundError(plate)

    # The exterior continues through the entire shot with the same ocean look.
    ramp = np.arange(256, dtype=np.uint8)[None, :, None].repeat(3, axis=2)
    ocean = grade(ramp, FIRST - 1)
    if any(not np.array_equal(grade(ramp, f), ocean) for f in frames):
        raise ValueError("The sea exterior requires the ocean grade throughout C.S1")

    output = work / "sea"
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=work, prefix=".sea-") as folder:
        scratch = Path(folder)
        render(blend, scratch, frames)
        for frame in frames:
            rgb = compose(frame, seq, scratch)
            png = scratch / f"{frame:06d}.png"
            if not cv2.imwrite(str(png), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR),
                               [cv2.IMWRITE_PNG_COMPRESSION, 1]):
                raise OSError(f"Could not write F{frame}")
            png.replace(output / png.name)
            print(f"Sea F{frame} written", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="Directory containing base/")
    parser.add_argument("--frames", type=selection, default=range(FIRST, LAST + 1),
                        help=f"Comma-separated film frames (default {FIRST} through {LAST})")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    run(args.work.resolve(), args.frames)


if __name__ == "__main__":
    main()
