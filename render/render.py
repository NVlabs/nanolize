"""Run inside Blender with a fresh onboard scene. Never resave the source file."""

import argparse
from importlib import import_module
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True


def frames(spec):
    selected = set()
    for item in spec.replace(",", " ").split():
        lo, _, hi = item.partition("-")
        first, last = int(lo), int(hi or lo)
        if not 1 <= first <= last <= 960:
            raise argparse.ArgumentTypeError("Use animation frames 1 through 960")
        selected.update(range(first, last + 1))
    if not selected:
        raise argparse.ArgumentTypeError("Choose at least one frame")
    return sorted(selected)


def enable(scene, backend):
    scene.render.engine = "CYCLES"
    scene.cycles.use_auto_tile = False
    if backend == "CPU":
        scene.cycles.device = "CPU"
        return ["CPU"]
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend
    prefs.refresh_devices()
    names = []
    for device in prefs.devices:
        device.use = device.type == backend
        if device.use:
            names.append(device.name)
    if not names:
        raise RuntimeError(f"No {backend} device found. Select --device CPU for a CPU check.")
    scene.cycles.device = "GPU"
    return names


def bypass_lens(scene):
    """Remove only the film layer. The offline grade runs it once on linear EXRs."""
    tree = scene.node_tree if scene.use_nodes else None
    nodes = [n for n in tree.nodes if n.name.startswith("FILM_lens")] if tree else []
    if len(nodes) != 95:
        raise RuntimeError(f"Expected 95 compositor lens nodes, found {len(nodes)}")
    entry = tree.nodes["FILM_lens_in"]
    last = tree.nodes["FILM_lens_out"]
    src = entry.inputs[0].links[0].from_socket
    destinations = [link.to_socket for link in last.outputs[0].links]
    if not destinations:
        raise RuntimeError("Disconnected film layer")
    for node in nodes:
        tree.nodes.remove(node)
    for dst in destinations:
        tree.links.new(src, dst)


def configure(scene, weather, device):
    r = scene.render
    if (r.resolution_x, r.resolution_y, r.fps, r.fps_base) != (3840, 2160, 24, 1):
        raise ValueError("Expected the 3840 x 2160 scene at 24 fps")
    if (scene.frame_start, scene.frame_end) != (1, 960) or scene.camera.name != "CAM_S1":
        raise ValueError("Expected the full onboard camera take")
    devices = enable(scene, device)
    r.compositor_device = "CPU"
    r.use_persistent_data = True
    bypass_lens(scene)
    import_module(weather).apply(scene)
    if scene.cycles.samples != 2048:
        raise ValueError("Expected a 2048 sample ceiling. Rebuild the scene before rendering.")
    r.resolution_percentage = 100
    r.use_border = False
    settings = r.image_settings
    settings.file_format = "OPEN_EXR"
    settings.exr_codec = "ZIP"
    settings.color_mode = "RGB"
    settings.color_depth = "16"
    print("Ready", weather, devices, "transparent bounces", scene.cycles.transparent_max_bounces,
          "samples", scene.cycles.samples, "time limit", scene.cycles.time_limit, flush=True)


def check_exr(path):
    import OpenImageIO as oiio
    source = oiio.ImageInput.open(str(path))
    if not source:
        raise ValueError(f"Cannot open {path}")
    try:
        spec = source.spec()
        if (spec.width, spec.height, spec.nchannels) != (3840, 2160, 3):
            raise ValueError(f"Unexpected EXR size or channel count in {path}")
        if source.read_scanline(2159, 0) is None:
            raise ValueError(f"Incomplete EXR in {path}")
    finally:
        source.close()


def run(args):
    scene = bpy.context.scene
    configure(scene, args.weather, args.device)
    camera = scene.camera
    folder = (args.output or HERE.parent / "output" / args.weather).resolve() / "exr"
    if not args.check_only:
        folder.mkdir(parents=True, exist_ok=True)
    for frame in args.frames:
        scene.frame_set(frame)
        if scene.camera != camera:
            raise RuntimeError(f"Camera changed on frame {frame}")
        if args.check_only:
            print("Checked", frame, "camera", camera.name, flush=True)
            continue
        dest = folder / f"{1000 + frame}.exr"
        if dest.exists() and not args.force:
            check_exr(dest)
            print("Keeping", dest, flush=True)
            continue
        start = time.monotonic()
        with TemporaryDirectory(dir=folder) as tmp:
            image = Path(tmp) / dest.name
            scene.render.filepath = str(image)
            if "FINISHED" not in bpy.ops.render.render(write_still=True):
                raise RuntimeError(f"Cycles stopped at frame {frame}")
            check_exr(image)
            image.replace(dest)
        print("Rendered", dest, round(time.monotonic() - start, 1), "seconds", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weather", choices=("rainy", "dry", "sunny"), default="rainy")
    parser.add_argument("--output", type=Path, help="Output directory for one weather variant")
    parser.add_argument("--frames", type=frames, default="1-960", help="For example 1,584-592,960")
    parser.add_argument("--device", choices=("CUDA", "OPTIX", "CPU"), default="CUDA")
    parser.add_argument("--check-only", action="store_true", help="Configure the scene without rendering")
    parser.add_argument("--force", action="store_true", help="Replace existing EXRs")
    run(parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
