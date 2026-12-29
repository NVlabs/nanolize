"""Build and verify the 4K master of Concorde Chases the Sun."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from . import press, optical
from .verify import verify


def main():
    steps = ("native", "audio", "optical", "sea", "map", "wing", "roof", "light",
             "encode", "mux", "verify")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("all", "check", *steps))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, help="offline input ZIP or its unpacked root")
    parser.add_argument("--part", type=int, choices=press.STARTS, help="first film frame of one reel")
    parser.add_argument("--strict-pcm", action="store_true", help="require the reference PCM digest")
    args = parser.parse_args()
    if args.part and args.step != "encode":
        parser.error("--part is only for encode")
    work = args.work.resolve()
    root = Path(__file__).resolve().parents[1]
    if work == root:
        parser.error("use a dedicated output directory")
    press.check_edit()
    if args.step == "check":
        from .native.__main__ import timeline
        timeline()
        subprocess.run([sys.executable, "-B", "tools/validate.py"], cwd=root, check=True)
        return
    if args.step in ("audio", "all"):
        from .audio.__main__ import score_path
        score_path(args.strict_pcm)
    work.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, C2V_ASSETS=str(work / "base/assets"), PYTHONDONTWRITEBYTECODE="1",
               OPENBLAS_NUM_THREADS="1")
    if args.inputs:
        env["C2V_INPUTS"] = str(args.inputs.resolve())
    for step in (steps if args.step == "all" else [args.step]):
        print(f"Starting {step}", flush=True)
        if step == "optical":
            optical.print_reels(work)
        elif step == "encode":
            for first in ([args.part] if args.part else press.STARTS):
                press.encode(work, first)
        elif step == "mux":
            press.mux(work)
        elif step == "verify":
            verify(work / press.NAME, args.strict_pcm)
        else:
            cmd = [sys.executable, "-B", "-m", "film." + step, "--work", str(work)]
            if step == "audio" and args.strict_pcm:
                cmd.append("--verify")
            subprocess.run(cmd, check=True, cwd=root, env=env)


if __name__ == "__main__":
    main()
