"""Apply the 40-second camera exposure history to any subset of the linear EXRs."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import optics

SETTINGS = json.loads((HERE / "camera.json").read_text(encoding="utf-8"))
if any(len(profile["ticks"]) != 960 for profile in SETTINGS.values()):
    raise ValueError("Expected 960 exposure values in camera.json")


def frames(spec):
    selected = set()
    for item in spec.replace(",", " ").split():
        lo, _, hi = item.partition("-")
        first, last = int(lo), int(hi or lo)
        if not 1 <= first <= last <= 960:
            raise argparse.ArgumentTypeError("Use animation frames 1 through 960")
        selected.update(range(first, last + 1))
    if not selected:
        raise argparse.ArgumentTypeError("Choose at least one frame")
    return sorted(selected)


def grade(job):
    output, frame, force, weather = job
    profile = SETTINGS[weather]
    number = 1000 + frame
    source = output / "exr" / f"{number}.exr"
    dest = output / "graded" / f"{number}.png"
    if dest.exists() and not force:
        raise FileExistsError(f"{dest} exists. Use --force to replace it.")
    linear = optics.read_exr(source)
    if linear.shape != (2160, 3840, 3):
        raise ValueError(f"Expected a 3840 x 2160 RGB frame at {source}, got {linear.shape}")
    # Exposure follows animation time. The original grain seed follows the EXR number.
    stops = profile["ticks"][frame - 1] / 32
    picture = optics.finish(linear, profile["camera"], stops, profile["view"],
                            profile["seed"], number)
    with TemporaryDirectory(dir=dest.parent) as folder:
        temp = Path(folder) / dest.name
        optics.write_png(temp, picture)
        temp.replace(dest)
    return f"Frame {frame} at {stops:+.5f} EV -> {dest}"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="Directory containing exr/")
    cli.add_argument("--frames", type=frames, default="1-960", help="For example, 1,37-51,960")
    cli.add_argument("--weather", choices=tuple(SETTINGS), default="rainy")
    cli.add_argument("--jobs", type=int, default=1, help="Number of concurrent frames")
    cli.add_argument("--force", action="store_true", help="Replace existing graded frames")
    args = cli.parse_args()
    if args.jobs < 1:
        cli.error("--jobs must be positive")
    output = args.output.resolve()
    jobs = [(output, frame, args.force, args.weather) for frame in args.frames]
    for _, frame, _, _ in jobs:
        source = output / "exr" / f"{1000 + frame}.exr"
        if not source.is_file():
            cli.error(f"Missing frame {source}")
    (output / "graded").mkdir(parents=True, exist_ok=True)
    if args.jobs == 1:
        for job in jobs:
            print(grade(job), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=min(args.jobs, len(jobs))) as pool:
            for message in pool.map(grade, jobs):
                print(message, flush=True)


if __name__ == "__main__":
    main()
