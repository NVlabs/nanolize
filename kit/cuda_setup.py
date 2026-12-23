"""Switch Cycles to the GPU (CUDA) in headless Blender. Call once the scene exists:

    import sys; sys.path.insert(0, "path/to/kit"); import cuda_setup
    print(cuda_setup.enable_cuda(bpy.context.scene))   # returns the names of the GPU devices in use

With --factory-startup no saved preferences are loaded, so every script that renders has to do this.
This helper checks for CUDA devices before rendering to prevent silent CPU fallback."""
import os
import bpy


def enable_cuda(scene=None):
    if bpy.data.filepath:
        import afteropen
        afteropen.after_open()
    # Build and lock only serialize the GPU settings. They do not render any frames.
    if os.environ.get("C2V_SETUP_ONLY") == "1":
        return configure_scene(scene, [])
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
    return configure_scene(scene, names)


def configure_scene(scene, names):
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    # One tile per frame. With automatic tiling a 3840 x 2160 frame is rendered as four tiles and the scene's time
    # limit then applies to each tile, so a frame may take four times its limit. An 80 GB card holds the frame at once.
    scene.cycles.use_auto_tile = False
    return names
