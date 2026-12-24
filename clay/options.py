"""Parse the internal Blender arguments emitted by render.py."""

from pathlib import Path
import sys

import bpy

base, take, width, samples, device, python, source, cache, check, *frames = sys.argv[
    sys.argv.index("--") + 1 :
]
root, plates = Path(base), Path(source)
w, spp = int(width), int(samples)
check = bool(int(check))
frames = [int(f) for f in frames]
directory = root / ("mesh" if take == "mesh" else "frames")
if not check:
    directory.mkdir(exist_ok=True, parents=True)


def set_device(scene):
    if device == "CPU":
        scene.cycles.device = "CPU"
        scene.cycles.denoising_use_gpu = False
        return
    scene.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = device
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type == device
    if not any(dev.use for dev in prefs.devices):
        raise RuntimeError(f"No {device} device found. Use --device CPU for software rendering.")
