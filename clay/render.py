"""Build car rigs or render a range of independent clay or wireframe stills."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

from paths import HERE, OUTPUT, PLATES, SCENE, water_cache
from timing import cuts

LIMITS = {key: (lo, hi - 1) for (lo, key), (hi, _) in zip(cuts[1:], cuts[2:])}
LIMITS["mesh"] = (0, 959)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("take", choices=["extract", *LIMITS])
    p.add_argument("frames", nargs="*", help="Zero-based frames or inclusive ranges, e.g. 846 859-865")
    p.add_argument("--blender", default=os.getenv("BLENDER", "blender"))
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--device", choices=["CPU", "CUDA", "OPTIX"], default="CPU")
    p.add_argument("--width", type=int, help="Width in pixels, divisible by 16")
    p.add_argument("--samples", type=int, help="Cycles samples")
    p.add_argument("--scene", type=Path, default=SCENE / "scene_s1.blend")
    p.add_argument("--out", type=Path, default=OUTPUT)
    p.add_argument("--plates", type=Path, default=PLATES)
    p.add_argument("--water-cache", type=Path)
    p.add_argument("--check", action="store_true", help="Evaluate the camera and geometry without rendering")
    args = p.parse_args()
    args.out = args.out.resolve()
    take = args.take
    if args.threads < 1:
        p.error("--threads must be positive")
    if take == "extract" and (args.frames or args.check):
        p.error("Extraction creates both rigs and does not take frames or --check")
    mesh = take == "mesh"
    scene = args.scene.resolve()
    if take != "extract":
        lo, hi = LIMITS[take]
        indices = set()
        for item in args.frames:
            a, sep, b = item.partition("-")
            if not a.isdigit() or (sep and not b.isdigit()):
                p.error(f"Invalid frame range {item!r}")
            start, end = int(a), int(b or a)
            if not lo <= start <= end <= hi:
                p.error(f"Frames for {take} must be between {lo} and {hi}")
            indices.update(range(start, end + 1))
        if not indices:
            p.error(f"Specify at least one frame between {lo} and {hi}")
        if not mesh:
            scene = args.out / "data" / ("car_wet.blend" if take == "water" else "car.blend")
        width = args.width if args.width is not None else (3840 if mesh else 1920)
        samples = args.samples if args.samples is not None else (32 if mesh else 56)
        if width < 16 or width % 16 or samples < 1:
            p.error("Width must be positive and divisible by 16. Use at least one sample.")
        if not args.check and take in {"mesh", "camera"}:
            import cv2  # noqa: F401
            import numpy  # noqa: F401
        cache = args.water_cache
        if take == "water" and cache is None:
            cache = water_cache()
        if take == "water" and not cache.is_file():
            p.error(f"No windshield cache at {cache}")
    if not scene.is_file():
        p.error(f"Missing {scene}. Build the full shot and run the extraction step first.")
    args.out.mkdir(exist_ok=True, parents=True)
    entry = "extract.py" if take == "extract" else ("mesh.py" if mesh else "stage.py")
    cmd = [
        args.blender,
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        str(args.threads),
        str(scene),
        "--python-exit-code",
        "1",
        "-P",
        str(HERE / entry),
        "--",
        str(args.out),
    ]
    if take != "extract":
        cmd += [
            take,
            str(width),
            str(samples),
            args.device,
            sys.executable,
            str(args.plates.resolve()),
            str(cache.resolve()) if cache else "",
            str(int(args.check)),
            *map(str, sorted(indices)),
        ]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
