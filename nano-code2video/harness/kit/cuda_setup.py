# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Switch Cycles to the GPU (CUDA) in headless Blender. Call once the scene exists:

    import sys; sys.path.insert(0, "/home/c2v/kit"); import cuda_setup
    print(cuda_setup.enable_cuda(bpy.context.scene))   # returns the names of the GPU devices in use

With --factory-startup no saved preferences are loaded, so every script that renders has to do this.
If no GPU device is enabled, Cycles renders on the CPU without reporting an error."""
import bpy


def enable_cuda(scene=None):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.refresh_devices()
    names = []
    for d in prefs.devices:
        d.use = d.type == "CUDA"
        if d.use:
            names.append(d.name)
    if not names:
        raise RuntimeError("no CUDA device found")
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    # One tile per frame. With automatic tiling a 3840 x 2160 frame is rendered as four tiles and the scene's time
    # limit then applies to each tile, so a frame may take four times its limit. An 80 GB card holds the frame at once.
    scene.cycles.use_auto_tile = False
    return names
