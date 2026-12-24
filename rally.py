"""Build and render the three onboard looks from the repository root."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / "scene"
VARIANTS = ("rainy", "dry", "sunny")


def verify_sources():
    """Run the offline source checks without loading any third-party code."""
    files = (ROOT / "SHA256SUMS").read_text().splitlines()
    for line in files:
        expect, name = line.split("  ", 1)
        path = ROOT / name
        if not path.is_file() or path.is_symlink() or ROOT not in path.resolve().parents:
            raise SystemExit(f"Missing or invalid source: {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expect:
            raise SystemExit(f"Source checksum mismatch: {name}")
        if name.endswith(".py"):
            compile(data, name, "exec")
        elif name.endswith(".json"):
            json.loads(data)
        elif name.endswith(".jsonl"):
            for row in data.splitlines():
                json.loads(row)
    camera = json.loads((ROOT / "post/camera.json").read_bytes())
    if set(camera) != set(VARIANTS) or any(len(v["ticks"]) != 960 for v in camera.values()):
        raise SystemExit("Expected a complete exposure track for each onboard look")
    print(f"OK: {len(files)} source files and three 960-frame exposure tracks")


def executable(value):
    path = shutil.which(value)
    if path is None:
        raise SystemExit(f"Executable not found: {value}")
    return str(Path(path).resolve())


def invoke(*args):
    subprocess.run([str(x) for x in args], cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("check", "assets", "simulate", "build", "inspect",
                                      "render", "grade", "sound", "encode", "verify"))
    p.add_argument("weather", nargs="?", choices=VARIANTS, default="rainy")
    p.add_argument("--blender", default=os.getenv("BLENDER", "blender"))
    p.add_argument("--python", default=os.getenv("BLENDER_PYTHON"),
                   help="Blender's bundled Python, for simulation, grading and sound")
    p.add_argument("--ffmpeg", default=os.getenv("FFMPEG", "ffmpeg"))
    p.add_argument("--frames", help="One-based, inclusive. Example: 1,587-589,960")
    p.add_argument("--threads", type=int, default=8, help="Blender CPU threads")
    p.add_argument("--jobs", type=int, default=1, help="Concurrent grade workers")
    p.add_argument("--device", choices=("CUDA", "OPTIX", "CPU"), default=None)
    p.add_argument("--force", action="store_true", help="Replace rendered or graded frames or the export")
    a = p.parse_args()
    op, look = a.action, a.weather
    if a.frames and op not in ("inspect", "render", "grade"):
        p.error("--frames only applies to inspect, render and grade")
    if min(a.threads, a.jobs) < 1:
        p.error("--threads and --jobs must be positive")
    if op == "check":
        return verify_sources()
    force = ["--force"] if a.force else []
    out = ROOT / "output" / look
    frames = a.frames or ("1,587,960" if op == "inspect" else "1-960")
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    if op in ("encode", "verify"):
        return invoke(sys.executable, "post/encode.py", out, "--weather", look,
                      "--ffmpeg", executable(a.ffmpeg), *(["--verify-only"] if op == "verify" else force))
    if op in ("simulate", "grade", "sound"):
        python = (executable(a.python) if a.python else
                  executable(str(Path(executable(a.blender)).parent / "4.5/python/bin/python3.11")))
        if op == "simulate":
            return invoke(python, "scene/simulate.py")
        if op == "sound":
            return invoke(python, "post/sound/sound.py", SCENE / "data/channels.npz", out, "--weather", look)
        return invoke(python, "post/grade.py", out, "--weather", look, "--frames", frames,
                      "--jobs", a.jobs, *force)
    exe = executable(a.blender)
    if op == "assets":
        return invoke(sys.executable, "scene/prepare_assets.py", "--blender", exe)
    blender = [exe, "-b", "--factory-startup", "--disable-autoexec", "-t", a.threads]
    script = ["--python-exit-code", "1", "-P"]
    source = "rainy" if look == "rainy" else "dry"
    if op == "build":
        if not (SCENE / "data/channels.npz").is_file():
            p.error("Run the simulate step first")
        if a.device:
            if a.device == "OPTIX":
                p.error("Scene metering supports CUDA or CPU. OPTIX is available for rendering.")
            os.environ["RALLY_DEVICE"] = a.device
        return invoke(*blender, *script, "scene/build.py", "--", "--weather", source, "--save")
    blend = SCENE / ("scene_s1.blend" if source == "rainy" else "scene_dry.blend")
    if not blend.is_file():
        p.error(f"Run the build step for {source} first")
    backend = a.device or ("CPU" if op == "inspect" else "CUDA")
    return invoke(*blender, blend, *script, "render/render.py", "--", "--weather", look,
                  "--device", backend, "--frames", frames, "--output", out,
                  *(["--check-only"] if op == "inspect" else force))


if __name__ == "__main__":
    main()
