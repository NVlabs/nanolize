"""Build and print the native 4K edit, stopping before grading, fades and encoding."""
import argparse
from collections import defaultdict
from itertools import groupby
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from .offline import prepare_inputs, read, stage, tool


def frame_numbers(value):
    try:
        numbers = [int(f) for f in value.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("Expected comma-separated frame numbers") from None
    if any(f < 1 or f > 4486 for f in numbers):
        raise argparse.ArgumentTypeError("Native frame numbers run from 1 to 4486")
    return sorted(set(numbers))


def timeline():
    edit = read("reference/edit.json")
    shots = read("reference/shots.json")
    captions = read("captions/index.json")
    rows = {}
    for cut in edit["clips"]:
        key = cut["clip"]
        first, last = cut["from"], cut["to"]
        if not (1 <= first <= last <= shots[key]["frames"] and last - first + 1 == cut["frames"]):
            raise ValueError(f"Bad trim for {key}")
        for f in range(first, last + 1):
            rows[len(rows) + 1] = (key, f, str(f) in captions.get(key, {}))
    if (edit["fps"], edit["frames"], len(rows), sum(r[2] for r in rows.values())) != (24, 4486, 4486, 622):
        raise ValueError("Unexpected edit duration or caption count")
    return rows


def render_order():
    """Preserve the recorded shot order and the process boundaries within each shot."""
    batches = read("reference/batches.json")
    order = [shot for shot, _ in groupby(batches, key=lambda row: row["shot"])]
    if len(order) != len(set(order)) or set(order) != set(read("reference/shots.json")):
        raise ValueError("Expected one consecutive block of batches per shot")
    return order


def picture(out, key, frame, printed):
    if printed:
        return out / "printed" / key / f"{frame:04d}.png"
    scene, shot = key.split(".")
    return out / "frames" / scene / f"{int(shot[1:]) * 1000 + frame:04d}.png"


def conform(out, rows, check_only=False):
    png_info = tool("gfxlib").png_info
    seq = out / "seq"
    if not check_only:
        seq.mkdir(parents=True, exist_ok=True)
    for number, row in rows.items():
        source = picture(out, *row)
        link = seq / f"{number:06d}.png"
        if png_info(source) != {"size": [3840, 2160], "depth": 8, "alpha": False}:
            raise ValueError(f"Missing or invalid native PNG {source}")
        with source.open("rb") as stream:
            if stream.read(26)[25] != 2:
                raise ValueError(f"Expected RGB color type for {source}")
        if not check_only:
            if link.is_symlink():
                link.unlink()
            link.symlink_to(os.path.relpath(source, seq))
        if not link.is_file() or not link.samefile(source):
            raise ValueError(f"Incorrect edit at frame {number}")
    if len(rows) == 4486 and set(seq.glob("*.png")) != {seq / f"{i:06d}.png" for i in rows}:
        raise ValueError(f"Unexpected PNG files in {seq}")
    print(f"Verified {len(rows)} native frames in {seq}", flush=True)


def main():
    parser = argparse.ArgumentParser(prog="python -m film.native", description=__doc__)
    parser.add_argument("--work", required=True, type=Path, help="parent directory of base/")
    parser.add_argument("--inputs", type=Path, default=os.getenv("C2V_INPUTS"),
                        help="offline ZIP or directory containing assets/ (defaults to installed assets)")
    parser.add_argument("--frames", type=frame_numbers, help="one-based edit frames, e.g. 320,1994,2206")
    parser.add_argument("--stage", choices=("all", "inputs", "prepare", "build", "render", "check"),
                        default="all", help="stop after preparing or building, render packed scenes, or check output")
    parser.add_argument("--force", action="store_true", help="render completed frames again")
    parser.add_argument("--threads", type=int, default=12, help="render threads per Blender process")
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    out = (args.work / "base").resolve()
    rows = timeline()
    if args.frames:
        rows = {f: rows[f] for f in args.frames}
    if args.stage == "check":
        conform(out, rows, check_only=True)
        return

    selected = defaultdict(list)
    labels = defaultdict(list)
    for key, f, printed in rows.values():
        selected[key].append(f)
        if printed:
            labels[key].append(f)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
               C2V_ASSETS=str(out / "assets"))
    for var in ("BLENDER", "FFMPEG", "C2V_PYTHON"):
        if env.get(var) and os.sep in env[var]:
            env[var] = str(Path(env[var]).absolute())
    blender = shutil.which(env.get("BLENDER", "blender"))
    if args.stage != "inputs" and not blender and not (args.stage == "prepare" and env.get("C2V_PYTHON")):
        parser.error("Set BLENDER to the Blender 4.5 executable")
    if blender:
        blender = Path(blender).resolve()
        env["BLENDER"] = str(blender)
        if not env.get("C2V_PYTHON"):
            env["C2V_PYTHON"] = str(blender.parent / "4.5/python/bin/python3.11")

    def run(step, *params):
        subprocess.run([sys.executable, "-B", "tools/run.py", step, "--out", out, *params],
                       cwd=out, env=env, check=True)

    stage(out)
    if args.stage != "render":
        prepare_inputs(out, args.inputs.resolve() if args.inputs else None, run)
        if args.stage in ("inputs", "prepare"):
            run(args.stage)
            return
        groups = [("--shot", key) for key in selected] if args.frames else [()]
        for params in groups:
            run("build", *params)
            run("lock", *params)
        if args.stage == "build":
            return

    force = ["--force"] if args.force else []
    if not args.frames:
        # Keep the full source handles and render batches in shot order.
        for key in render_order():
            run("render", "--shot", key, "--threads", str(args.threads), *force)
        run("post")
    else:
        shots = read("reference/shots.json")
        for key, frames in selected.items():
            scene, shot = key.split(".")
            blend = out / "build" / key / ("graded.blend" if shots[key]["look"] else "locked.blend")
            subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", "-t", str(args.threads),
                            "--python-exit-code", "1", "-P", "tools/render.py", "--", "--scene", scene,
                            "--shot", shot, "--blend", blend, "--out", out / "frames" / scene,
                            "--frames", ",".join(map(str, frames)), *force],
                           cwd=out, env=dict(env, C2V_SETUP_ONLY="0"), check=True)
            if key in labels:
                subprocess.run([env["C2V_PYTHON"], "-B", "tools/captions.py", "print", out, key,
                                *map(str, labels[key])], cwd=out, env=env, check=True)
    conform(out, rows)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
