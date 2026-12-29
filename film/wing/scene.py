"""Blender entry point for the tracking camera and the Cycles pass."""

import json
from math import dist, isclose, radians, sin
from pathlib import Path
import subprocess
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "kit"), str(ROOT)]

import cuda_setup
import shutter
from film.wing import FIRST, LAST, OFFSET


def check_scene(scene):
    """Keep the lighting, lens, exposure and sampling of the packed shot."""
    scene.frame_set(1)
    view = scene.view_settings
    camera = scene.camera
    render = scene.render
    cycles = scene.cycles
    reference = json.loads((ROOT / "reference/shots.json").read_text())["G.S2"]
    if (scene.frame_start, scene.frame_end, render.fps, render.fps_base,
            render.resolution_x, render.resolution_y) != (1, 140, 24, 1, 3840, 2160):
        raise ValueError("expected the 140-frame G.S2 scene at 3840 x 2160 and 24 fps")
    if not camera or camera.name != "CAM_S2":
        raise ValueError("expected the G.S2 chase camera")
    lens = camera.data
    if (lens.lens, lens.sensor_width, lens.dof.use_dof, lens.dof.focus_distance,
            lens.dof.aperture_fstop) != (468, 36, True, 1320, 8):
        raise ValueError("unexpected G.S2 optics")
    if (view.view_transform, view.look, view.gamma, scene.display_settings.display_device) != (
            "AgX", "AgX - Medium High Contrast", 1, "sRGB") or not isclose(
            view.exposure, 0.1, abs_tol=1e-6):
        raise ValueError("unexpected G.S2 color management")
    if (cycles.samples != 2048 or cycles.time_limit != reference["lock"]["time_limit"]
            or not cycles.use_adaptive_sampling or cycles.adaptive_min_samples != 10
            or not isclose(cycles.adaptive_threshold, 0.033, abs_tol=1e-6)
            or not cycles.use_denoising or cycles.seed != 0 or cycles.use_animated_seed):
        raise ValueError("expected G.S2 Cycles sampling from the lock step")
    if any(node.type == "OUTPUT_FILE" for node in scene.node_tree.nodes):
        raise ValueError("unexpected compositor file output")
    for name, settings in reference["lights"].items():
        lamp = bpy.data.lights.get(name)
        if (lamp is None or lamp.type != settings["type"]
                or not isclose(lamp.energy, settings["energy"], rel_tol=1e-5)):
            raise ValueError(f"unexpected G.S2 light at frame 1: {name}")
    corona = scene.objects["CORONA_EMIT_G.totality"]
    follow = corona.constraints[0]
    if follow.target != camera or not follow.use_offset:
        raise ValueError("the solar plane must follow the camera with its original offset")


def ray(u, v):
    """Camera-space ray through a top-down normalized coordinate on the film gate."""
    return Vector(((u - 0.5) * 36 / 468, (0.5 - v) * 20.25 / 468, -1))


def solar_target(f):
    t = (f - 1) / 138
    ease = (t * t * (3 - 2 * t)) ** 2
    u = 0.350 + 0.149 * ease + (2.1 * sin(0.075 * f) + 0.56 * sin(0.214 * f)) / 3840
    v = 0.292 + 0.312 * ease + (1.8 * sin(0.089 * f - 1.2) + 0.36 * sin(0.26 * f)) / 2160
    return u, v


def animate(scene):
    camera = scene.camera
    direction = scene.objects["CORONA_EMIT_G.totality"].location.normalized()
    basis = (-direction).to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(radians(-69.75), 3, "Z")
    # Aim at a fixed wing station in the nominal aircraft attitude. The animated
    # aircraft is free to bank and sway independently of the tracking camera.
    attitude = Euler((0, radians(1.5), radians(-190)), "XYZ")
    anchor = attitude.to_matrix() @ Vector((42, 12, 0))
    camera.animation_data_clear()
    # Two extra keys on either side keep the shutter moving across the cuts.
    for f in range(-1, 142):
        t = (f - 1) / 138
        aim = ray(*solar_target(f)).normalized()
        orient = basis @ aim.rotation_difference(Vector((0, 0, -1))).to_matrix()
        x = 0.2663 + 0.622 * t - 0.175 * t * t
        y = 0.7092 - 0.282 * t + 0.103 * t * t
        camera.location = anchor - (659.39 - 39 * t) * (orient @ ray(x, y))
        camera.rotation_euler = orient.to_euler("XYZ", camera.rotation_euler)
        for channel in ("location", "rotation_euler"):
            camera.keyframe_insert(channel, frame=f)
    for curve in camera.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    motion = shutter.decide(scene, {}, "S2")
    if motion["now"] != {"on": True, "position": "CENTER", "shutter": 0.5}:
        raise ValueError("expected a centered half-frame shutter")


def check_path(scene):
    """Check the projected solar plane and three positions on the moving wing."""
    camera = scene.camera
    corona = scene.objects["CORONA_EMIT_G.totality"]
    jet = scene.objects["G_001.F-WTSS"]
    wing_marks = {1: (1022.780, 1531.937), 70: (2048.223, 1282.781), 139: (2739.465, 1145.297)}

    def project(point):
        u, v, depth = world_to_camera_view(scene, camera, point)
        if depth <= 0:
            raise ValueError("tracking point behind camera")
        return u * 3840, (1 - v) * 2160

    for f in range(1, LAST - OFFSET + 1):
        scene.frame_set(f)
        u, v = solar_target(f)
        sun = project(corona.matrix_world.translation)
        if scene.camera != camera or dist(sun, (u * 3840, v * 2160)) > 0.05:
            raise ValueError(f"solar alignment failed at frame {f + OFFSET}")
        if f in wing_marks:
            wing = project(jet.matrix_world @ Vector((42, 12, 0)))
            if dist(wing, wing_marks[f]) > 0.05:
                raise ValueError(f"wing alignment failed at frame {f + OFFSET}")
    print(f"Checked the G.S2 camera on film frames {FIRST} through {LAST}", flush=True)


def render_frames(scene, scratch, python, frames):
    devices = cuda_setup.enable_cuda(scene)
    if not devices:
        raise RuntimeError("no CUDA device enabled for rendering")
    print("Cycles CUDA", devices, flush=True)
    render = scene.render
    render.resolution_percentage = 100
    render.use_persistent_data = True
    render.use_border = False
    render.compositor_device = "CPU"
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    render.image_settings.compression = 15
    render.filepath = str(scratch / "raw.png")
    for frame in frames:
        if not FIRST <= frame <= LAST:
            raise ValueError(f"frame {frame} is outside the wing shot")
        scene.frame_set(frame - OFFSET)
        print(f"Rendering film frame {frame}", flush=True)
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(f"Cycles failed at frame {frame}")
        subprocess.run([python, "-B", "-m", "film.wing.finish", str(scratch), str(frame)],
                       cwd=ROOT, check=True)


def main():
    scratch, python, mode, *frames = sys.argv[sys.argv.index("--") + 1:]
    scene = bpy.context.scene
    check_scene(scene)
    animate(scene)
    check_path(scene)
    if mode == "render":
        render_frames(scene, Path(scratch), python, map(int, frames))


if __name__ == "__main__":
    main()
