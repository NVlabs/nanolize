"""Render the navigator's chart from the ungraded film sequence."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np

from film.color import grade

from . import FIRST, HEIGHT, LAST, WIDTH
from .composite import check_composite, draw
from .lettering import build_artwork


def frame_list(value):
    try:
        frames = [int(part) for part in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected comma-separated frame numbers") from exc
    if any(f < FIRST or f > LAST for f in frames):
        raise argparse.ArgumentTypeError(f"Frame numbers must be in {FIRST}–{LAST}")
    return list(dict.fromkeys(frames))


def read_graded(path, frame):
    raw = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_UNCHANGED)
    if raw is None or raw.shape != (HEIGHT, WIDTH, 3) or raw.dtype != np.uint8:
        raise ValueError(f"Expected a 3840 x 2160 RGB8 image at {path}")
    rgb = grade(cv2.cvtColor(raw, cv2.COLOR_BGR2RGB), frame)
    if rgb.shape != raw.shape or rgb.dtype != np.uint16:
        raise ValueError(f"Expected an RGB48 grade for frame {frame}")
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def write_frame(path, image):
    ok, data = cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    if not ok or not np.array_equal(image, cv2.imdecode(data, cv2.IMREAD_UNCHANGED)):
        raise OSError(f"Lossless PNG encoding failed for {path}")
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="Directory containing base/seq")
    parser.add_argument(
        "--frames",
        type=frame_list,
        default=range(FIRST, LAST + 1),
        help=f"Comma-separated film frames (default {FIRST}–{LAST})",
    )
    parser.add_argument("--workers", type=int, default=1, help="Concurrent frames (default 1)")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")

    cv2.setNumThreads(1)
    source = args.work / "base" / "seq"
    out = args.work / "map"
    if source.resolve() == out.resolve():
        parser.error("Input and output directories must be different")
    for frame in args.frames:
        path = source / f"{frame:06d}.png"
        if not path.is_file():
            parser.error(f"Missing ungraded frame {path}")
    art = build_artwork()
    out.mkdir(parents=True, exist_ok=True)

    def render(frame):
        name = f"{frame:06d}.png"
        before = read_graded(source / name, frame)
        after = draw(frame, before, art)
        check_composite(frame, before, after)
        write_frame(out / name, after)
        return out / name

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for path in pool.map(render, args.frames):
            print(path, flush=True)


if __name__ == "__main__":
    main()
