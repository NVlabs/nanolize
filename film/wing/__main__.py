"""Render the wing shot from the packed G.S2 scene."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import FIRST, LAST


def frame_list(value):
    try:
        frames = [int(item) for item in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected comma-separated film frame numbers") from exc
    if not all(FIRST <= f <= LAST for f in frames):
        raise argparse.ArgumentTypeError(f"expected film frames {FIRST} through {LAST}")
    return list(dict.fromkeys(frames))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--frames", type=frame_list, default=range(FIRST, LAST + 1),
                        help="comma-separated film frame numbers (default 2798 through 2936)")
    parser.add_argument("--check", action="store_true",
                        help="check the scene and the entire camera path without rendering")
    args = parser.parse_args()
    work = args.work.resolve()
    scene = work / "base" / "build" / "G.S2" / "locked.blend"
    if not scene.is_file():
        parser.error(f"missing {scene}. Run python -m film.native --work {work} --stage build --frames 2798")
    blender = shutil.which(os.environ.get("BLENDER", "blender"))
    if not blender:
        parser.error("set BLENDER to the Blender 4.5 executable")

    if not args.check:
        # Check the host interpreter's dependencies before spending time in Cycles.
        from .finish import finish

        (work / "wing").mkdir(exist_ok=True)
    script = Path(__file__).resolve().with_name("scene.py")
    with TemporaryDirectory(prefix="wing-", dir=work) as scratch:
        subprocess.run(
            [blender, "-b", "--factory-startup", "--disable-autoexec", str(scene),
             "-t", "8", "--python-exit-code", "1", "-P", str(script), "--",
             scratch, sys.executable, "check" if args.check else "render",
             *map(str, args.frames)],
            env=dict(os.environ, C2V_SETUP_ONLY="0"),
            check=True,
        )


if __name__ == "__main__":
    main()
