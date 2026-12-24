"""Select a local Cycles device for camera exposure checks and preview renders."""
import os
import bpy


def enable_cuda(scene=None):
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.use_auto_tile = False
    names = []
    if os.environ.get("RALLY_DEVICE", "AUTO").upper() != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        try:
            prefs.compute_device_type = "CUDA"
            prefs.refresh_devices()
            for device in prefs.devices:
                device.use = device.type == "CUDA"
                if device.use:
                    names.append(device.name)
        except (TypeError, RuntimeError):
            names.clear()
    scene.cycles.device = "GPU" if names else "CPU"
    return names or ["CPU"]
