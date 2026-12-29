"""Render the totality captions and the returning sunlight in film frame order."""

import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np

from film.color import grade
from . import lettering, sun


def selection(value):
    try:
        frames = {int(item) for item in value.split(",")}
    except ValueError:
        raise argparse.ArgumentTypeError("use comma-separated film frame numbers") from None
    invalid = frames.difference(lettering.FRAMES, sun.FRAMES)
    if invalid:
        raise argparse.ArgumentTypeError(
            f"frames {sorted(invalid)} outside 3375–3415 and 3740–3930"
        )
    return sorted(frames)


def render(base, frame):
    if frame in lettering.FRAMES:
        # The original caption is already fading on the assembled frames.
        path = base / "frames" / "H" / f"{2000 + frame - 3309:04d}.png"
    else:
        # The base assembly calls this directory 'sequence' before staging.
        directory = base / "seq"
        path = directory / f"{frame:06d}.png"

    if not path.is_file():
        raise FileNotFoundError(f"missing source for frame {frame} at {path}")
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None or image.dtype != np.uint8 or image.shape != (2160, 3840, 3):
        raise ValueError(f"expected a 3840x2160 RGB8 plate at {path}")
    raw = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    if frame in lettering.FRAMES:
        lettering.print_lines(raw, frame)
        return grade(raw, frame)
    result = grade(raw, frame)
    sun.reposition(raw, result, frame)
    return result


def write_png(path, rgb):
    if rgb.dtype != np.uint16 or rgb.shape != (2160, 3840, 3):
        raise ValueError(f"expected 3840x2160 RGB48 for {path}")
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ok, data = cv2.imencode(".png", bgr, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    if not ok:
        raise OSError(f"could not encode {path}")
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="directory containing base/")
    parser.add_argument("--frames", type=selection, help="comma-separated one-based film frames")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    frames = args.frames or [*lettering.FRAMES, *sun.FRAMES]
    out = args.work / "light"
    out.mkdir(parents=True, exist_ok=True)
    for frame in frames:
        path = out / f"{frame:06d}.png"
        write_png(path, render(args.work / "base", frame))
        print(path, flush=True)


if __name__ == "__main__":
    main()
