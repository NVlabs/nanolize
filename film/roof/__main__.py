"""Render the roof-window passage and the overflight at 3840 by 2160."""

import argparse
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from .composite import composite

FIRST, LAST = 2937, 3059
SCENE = Path(__file__).resolve().parent / "scene"


def frames(value):
    try:
        result = sorted({int(x) for x in value.split(",")})
    except ValueError as err:
        raise argparse.ArgumentTypeError("Expected comma-separated film frame numbers") from err
    if not FIRST <= result[0] <= result[-1] <= LAST:
        raise argparse.ArgumentTypeError(f"Roof frames must lie between {FIRST} and {LAST}")
    return result


def blender(folder, script, stage, *args):
    cmd = [
        os.environ.get("BLENDER") or "blender",
        "-b",
        "-t",
        "8",
        "--factory-startup",
        "--disable-autoexec",
    ]
    if stage == "flight":
        cmd.append(str(folder / "exterior.blend"))
    cmd.extend(
        ["--python-exit-code", "1", "-P", str(SCENE / script), "--", stage, str(folder), *args]
    )
    env = os.environ.copy()
    env.pop("C2V_SETUP_ONLY", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run(cmd, check=True, env=env)


def read(path, dtype):
    data = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if data is None or data.shape != (2160, 3840, 3) or data.dtype != dtype:
        raise ValueError(f"Invalid {np.dtype(dtype)} roof render at {path}")
    return cv2.cvtColor(data, cv2.COLOR_BGR2RGB)


def finish(folder, output, frame):
    index = frame - FIRST + 1
    raw = read(folder / f"{index}_8.png", np.uint8)
    precise = None
    if 2984 <= frame <= 3015:
        precise = read(folder / f"{index}_16.png", np.uint16)
    rgb = composite(raw, precise, frame)
    if rgb.dtype != np.uint16 or rgb.shape != raw.shape:
        raise ValueError(f"Invalid RGB48 result for frame {frame}")
    name = f"{frame:06d}.png"
    staging = folder / name
    if not cv2.imwrite(
        str(staging), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_PNG_COMPRESSION, 2]
    ):
        raise OSError(f"Could not write {name}")
    staging.replace(output / name)
    print(f"Roof frame {frame}", flush=True)


def run(work, selected):
    cv2.setNumThreads(1)
    output = work.resolve() / "roof"
    output.mkdir(parents=True, exist_ok=True)
    # All intermediate scenes and images are local to this invocation.
    with TemporaryDirectory(prefix=".roof-", dir=output) as tmp:
        folder = Path(tmp)
        blender(folder, "build.py", "radiance")
        for rig, first, last in (("cabin", FIRST, 2994), ("flight", 2995, LAST)):
            group = [f for f in selected if first <= f <= last]
            if not group:
                continue
            if rig == "cabin":
                blender(folder, "build.py", "canopy")
                blender(folder, "build.py", "station")
            else:
                blender(folder, "build.py", "exterior")
                blender(folder, "render.py", "exterior")
            for depth, subset in ((8, group), (16, [f for f in group if 2984 <= f <= 3015])):
                if subset:
                    ids = ",".join(str(f - FIRST + 1) for f in subset)
                    blender(folder, "render.py", rig, str(depth), ids)
            for frame in group:
                finish(folder, output, frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="Output root containing roof/")
    parser.add_argument(
        "--frames",
        type=frames,
        default=range(FIRST, LAST + 1),
        help="Comma-separated film frames, default 2937 through 3059",
    )
    opts = parser.parse_args()
    run(opts.work, opts.frames)


if __name__ == "__main__":
    main()
