"""Build the cabin or exterior rig and render the requested shot-local times."""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from settings import args, folder, mode
import cuda_setup


def setup(interior):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("Totality")
    sc.world.use_nodes = True
    r = sc.render
    r.engine = "CYCLES"
    sc.frame_start, sc.frame_end = (1, 120) if interior else (58, 123)
    r.fps, r.fps_base = 24, 1
    r.resolution_percentage = 100
    r.resolution_x, r.resolution_y = 1920, 1080
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"

    # Import after resetting Blender. The rig modules bind the active scene.
    if interior:
        import cabin
    else:
        import flight
    if not sc.camera:
        raise RuntimeError("Missing roof camera")

    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 58
    r.film_transparent = False
    r.dither_intensity = 0.52
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.35 if interior else 0.30

    c = sc.cycles
    c.samples = 96 if interior else 40
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.019
    c.adaptive_min_samples = 12
    c.max_bounces = 6
    c.transparent_max_bounces = 12
    c.transmission_bounces = 5
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 6
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.use_animated_seed = False
    c.seed = 1973
    return sc


def render(sc):
    depth, selection = args
    r = sc.render
    r.resolution_x, r.resolution_y = 3840, 2160
    r.image_settings.color_depth = depth
    sc.cycles.samples = 96
    sc.cycles.denoising_use_gpu = True
    print("Roof render devices", cuda_setup.enable_cuda(sc), flush=True)
    for f in map(int, selection.split(",")):
        sc.frame_set(f)
        # Hold a sharp lunar disc during the sky tilt. Restore the shutter
        # in time for the nose to enter on local frame 85.
        r.use_motion_blur = not 60 <= f <= 84
        r.filepath = str(folder / f"{f}_{depth}.png")
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(f"Render failed at local frame {f}")


if mode == "exterior":
    setup(False)
    bpy.context.preferences.filepaths.save_version = 0
    target = folder / "exterior.blend"
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True):
        raise RuntimeError("Could not save exterior scene")
elif mode == "cabin":
    render(setup(True))
elif mode == "flight":
    render(bpy.context.scene)
else:
    raise ValueError(mode)
