"""Generate the full windshield simulation and build water geometry for one frame."""

import argparse
import hashlib
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "scene"
sys.path[:0] = [str(ROOT / "water"), str(SCENE), str(SCENE / "kit")]

import region_glass as glass
import wet

# Envelope metadata includes a platform-dependent float64 simulation digest.
# Keep every physical impact column, then verify every trajectory at render precision.
IMPACTS = "6e257d013d94aedf7bec8bb3ae52058519bcf3bfe2547186b87cb15c40d0fac7"
SIMULATION = "d67e5d7d8f6aaf4d51cdfee01faefb87c2740a2ac371420b4e0882203f061301"


def fingerprint(arrays, *, single_precision=False):
    checksum = hashlib.sha256()
    for key in sorted(arrays):
        if key == "head":
            continue
        value = arrays[key]
        if single_precision and value.dtype == np.float64:
            value = value.astype("<f4")
        checksum.update(value.tobytes())
    return checksum.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frame", type=int, default=587, help="One-based scene frame")
    parser.add_argument("--verify", action="store_true", help="Check all impacts and trajectories against the original simulation")
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    frame = options.frame
    if not 1 <= frame <= glass.W.FRAMES:
        parser.error(f"Expected a frame in 1..{glass.W.FRAMES}")
    scene = bpy.context.scene
    scene.render.fps = int(glass.W.FPS)
    scene.render.fps_base = 1.0
    scene.frame_start, scene.frame_end = 1, glass.W.FRAMES
    scene.frame_set(frame)
    car = bpy.data.objects.new("RIG_car", None)
    scene.collection.objects.link(car)
    pane = glass.make_pane()
    bpy.context.view_layer.update()
    drops, _ = glass.water_drops(pane)
    path = Path(wet.save_hits(drops, str(Path(glass.OUT) / "wet"), "glass"))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"{path.name} SHA-256 {digest}", flush=True)
    if options.verify:
        with np.load(path, allow_pickle=False) as impacts:
            if fingerprint(impacts) != IMPACTS:
                raise RuntimeError("Windshield impact, wipe or splash data differ")
        if fingerprint(wet._payload(drops), single_precision=True) != SIMULATION:
            raise RuntimeError("The windshield simulation differs at render precision")
        print("Verified all impact columns and the full simulation at render precision")
    result = wet.pane(
        glass.WATER, pane, drops=drops, frames=(frame, frame), frames_before=0,
        table=False, collection=glass._coll(), realize=True, gap=glass.WATER_GAP,
    )
    glass.soften_water()
    bpy.context.view_layer.update()
    if result["object"] is None:
        raise RuntimeError("The pane has no water geometry")
    print(f"Frame {frame} has {len(result['object'].data.vertices)} water points")


if __name__ == "__main__":
    main()
