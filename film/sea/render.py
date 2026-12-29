"""Blender worker. Each invocation starts with a fresh locked C.S1 scene."""

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "kit")]
import cuda_setup
from film.sea import OFFSET, layers
from film.sea.volume import apply


def pose(scene, plane, frame):
    scene.frame_set(frame - OFFSET)
    matrices = [round(v, 6) for obj in (scene.camera, plane) for row in obj.matrix_world for v in row]
    return matrices + [scene.camera.data.lens]


def prepare(scene, layer, frames):
    render, cycles = scene.render, scene.cycles
    if not frames or any(layer not in layers(frame) for frame in frames):
        raise ValueError(f"Invalid exposure for {layer}: {frames}")
    if (not scene.camera or scene.camera.name != "CAM_S1" or render.fps != 24
            or scene.frame_end != 112 or not render.use_motion_blur or cycles.volume_max_steps < 128):
        raise ValueError("Expected the locked C.S1 camera, timing, shutter and volume settings")
    if scene.node_tree and any(n.type == "OUTPUT_FILE" for n in scene.node_tree.nodes):
        raise ValueError("Unexpected file output in the C.S1 compositor")
    plane = scene.objects["BASE_001.F-WTSS"]
    track = {f: pose(scene, plane, f) for f in frames}
    render.resolution_x = 3840
    render.resolution_y = 2160
    render.resolution_percentage = 100
    render.use_persistent_data = True
    render.compositor_device = "CPU"
    render.image_settings.file_format = "PNG"
    render.image_settings.color_depth = "8"
    render.image_settings.color_mode = "RGB"
    cycles.samples = 256
    cycles.time_limit = 0
    cycles.denoising_use_gpu = True
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = .01
    cycles.adaptive_min_samples = 64
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"

    before = set(scene.objects)
    cloud = apply(scene, plane, layer)
    if cloud.parent != plane or set(scene.objects) != before | {cloud}:
        raise RuntimeError("The condensation must add one volume parented to the aircraft")
    for local in range(90, 107):
        scene.frame_set(local)
        if cloud.hide_render != (local in (90, 106)):
            raise RuntimeError(f"Unexpected condensation visibility at C.S1 frame {local}")
    return plane, track


def main():
    layer, directory, *ids = sys.argv[sys.argv.index("--") + 1:]
    frames = [int(f) for f in ids]
    scene = bpy.context.scene
    plane, track = prepare(scene, layer, frames)
    if not cuda_setup.enable_cuda(scene):
        raise RuntimeError("A CUDA device is required to render condensation")
    for frame in frames:
        if pose(scene, plane, frame) != track[frame]:
            raise RuntimeError(f"Aircraft or camera moved while adding the volume at F{frame}")
        output = Path(directory) / f"{layer}-{frame:06d}.png"
        scene.render.filepath = str(output)
        if "FINISHED" not in bpy.ops.render.render(write_still=True) or not output.is_file():
            raise RuntimeError(f"Failed to render the {layer} pass at F{frame}")


if __name__ == "__main__":
    main()
