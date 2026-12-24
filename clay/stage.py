from pathlib import Path
import time, sys, os, math, importlib
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timing
from options import take, directory, w, spp, set_device, frames, cache, check


def material(name, col, metal=0.0, rough=0.44):
    m = bpy.data.materials.new("Studio / " + name)
    m.diffuse_color = (*col, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    for field, val in [("Base Color", (*col, 1)), ("Roughness", rough), ("Metallic", metal)]:
        p.inputs[field].default_value = val
    return m


class Context:
    def __init__(self):
        self.take = take
        self.original = list(bpy.data.objects)
        self.obj = bpy.data.objects
        self.s = s
        self.water_cache = Path(cache)
        self.car = self.obj["RIG_car"]
        self.mat = {
            key: material(key, *arg)
            for key, arg in dict(
                clay=((0.52, 0.621, 0.683), 0.12, 0.39),
                white=((0.74, 0.79, 0.82), 0.04, 0.40),
                mid=((0.176, 0.258, 0.325), 0.22, 0.39),
                dark=((0.055, 0.09, 0.123), 0.22, 0.40),
                black=((0.008, 0.014, 0.021), 0.19, 0.27),
                rubber=((0.019, 0.028, 0.04), 0.02, 0.56),
                metal=((0.35, 0.428, 0.48), 0.77, 0.29),
                amber=((0.98, 0.263, 0.025), 0.26, 0.3),
                cyan=((0.035, 0.62, 0.67), 0.27, 0.3),
                glass=((0.012, 0.025, 0.038), 0.67, 0.15),
            ).items()
        }
        self.slots = {o.name: [sl.name for sl in o.material_slots] for o in self.original}
        for o in self.original:
            n = o.name
            if o.type == "LIGHT" or n.startswith(
                (
                    "LOOK_",
                    "DRIVER_helmet_sticker_",
                    "DRIVER_driver.patch",
                    "DRIVER_helmet_mud_",
                    "DRIVER_helmet_scuff_",
                    "DRIVER_helmet_tape_",
                )
            ):
                self.show(o, False)
            if (
                o.type not in ("MESH", "FONT", "CURVE", "SURFACE")
                or n.startswith(("GLASS_", "RAIN_", "wet_", "_wet", ".wet_"))
                or n == "DASH_display"
            ):
                continue
            for sl, orig in zip(o.material_slots, self.slots[n]):
                k = "dark"
                x = orig.lower()
                if "helmet.paint" in x or "glove" in x or "finger" in x:
                    k = "clay"
                elif "visor" in x:
                    k = "glass"
                elif "harness.webbing" in x or "paddle" in n or "tape_band" in n or "strap" in n.lower():
                    k = "amber"
                elif "suit" in n or "cloth" in x or "cage_paint" in x:
                    k = "mid"
                elif "rubber" in x or "leather" in x or "seat_driver" in n or "knit" in x or "rim" in n:
                    k = "rubber"
                elif any(j in x for j in ("steel", "chrome", "zinc", "metal", "alum", "bolt", "stainless")):
                    k = "metal"
                elif "void" in x or "cable" in x or "foam" in x:
                    k = "black"
                elif "button" in n.lower() and "ring" not in n.lower():
                    k = "amber"
                sl.material = self.mat[k]
        self.cam = bpy.data.objects.new("Studio | Observer", bpy.data.cameras.new("Prime"))
        s.collection.objects.link(self.cam)
        s.camera = self.cam
        self.cam.data.sensor_fit = "HORIZONTAL"
        self.cam.data.sensor_width = 36
        self.cam.data.clip_start = 0.004
        self.cam.data.clip_end = 180
        self.lights = []
        self.light("Softbox", (0.9, 1.55, 4.6), (0, 0, 0.67), 285, 3.45, (0.92, 0.97, 1.0))
        self.light("Cyan edge", (-1.85, -2.2, 2.9), (-0.05, 0.05, 0.68), 388, 2.15, (0.49, 0.76, 1.0))
        self.light("Front strip", (3.4, -0.8, 1.7), (0.2, 0.2, 0.68), 169, 2.7, (0.91, 0.966, 1.0))
        self.light("Wheel well", (-0.25, 3.0, 1.0), (-0.5, 0.4, 0.6), 70, 2.85, (0.54, 0.72, 0.95))
        if take in ("water", "shift", "camera"):
            self.light(
                "Cockpit softbox", (-0.58, -0.39, 1.82), (0.19, 0.26, 0.63), 28, 1.03, (0.85, 0.945, 1.0)
            )

    def show(self, o, visible=True):
        o.hide_render = not visible

    def paint(self, o, m):
        m = self.mat[m] if isinstance(m, str) else m
        if o.material_slots:
            for sl in o.material_slots:
                sl.material = m
        elif hasattr(o.data, "materials"):
            o.data.materials.append(m)

    def aim(self, eye, target, lens=45, roll=0):
        d = Vector(target) - Vector(eye)
        self.cam.matrix_world = (
            Matrix.Translation(Vector(eye))
            @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4()
            @ Matrix.Rotation(roll, 4, "Z")
        )
        self.cam.data.lens = lens

    def light(self, name, pos, target, energy, size, color):
        m = bpy.data.lights.new(name, "AREA")
        m.energy = energy
        m.color = color
        m.shape = "DISK"
        m.size = size
        o = bpy.data.objects.new(name, m)
        s.collection.objects.link(o)
        o.location = pos
        o.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        self.lights.append(o)
        return o

    def floor(self, z=-0.035):
        bpy.ops.mesh.primitive_plane_add(size=96, location=(0, 0, z))
        o = bpy.context.object
        o.name = "Stage | floor"
        self.paint(o, material("Ground", (0.027, 0.042, 0.056), 0.201, 0.47))
        return o


s = bpy.context.scene
s.render.engine = "CYCLES"
s.render.fps = 24
s.render.fps_base = 1.0
s.render.use_border = False
s.render.resolution_x = w
s.render.resolution_y = w * 9 // 16
s.render.resolution_percentage = 100
s.render.use_compositing = False
s.render.use_sequencer = False
s.render.use_motion_blur = False
s.render.film_transparent = False
s.render.use_persistent_data = True
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.color_depth = "8"
s.render.image_settings.compression = 12
s.render.pixel_aspect_x = 1
s.render.pixel_aspect_y = 1
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
s.view_settings.exposure = 0.18
s.view_settings.gamma = 1
s.world = bpy.data.worlds.new("Midnight")
s.world.use_nodes = True
ww = s.world.node_tree
bg = ww.nodes.get("Background")
bg.inputs["Color"].default_value = (0.018, 0.035, 0.052, 1)
bg.inputs["Strength"].default_value = 0.52
s.cycles.samples = spp
s.cycles.time_limit = 0
s.cycles.use_adaptive_sampling = True
s.cycles.adaptive_threshold = 0.031
s.cycles.adaptive_min_samples = min(6, spp)
s.cycles.max_bounces = 4
s.cycles.diffuse_bounces = 2
s.cycles.glossy_bounces = 2
s.cycles.transmission_bounces = 4
s.cycles.transparent_max_bounces = 9
s.cycles.use_denoising = True
s.cycles.denoiser = "OPENIMAGEDENOISE"
s.cycles.denoising_use_gpu = True
s.cycles.use_auto_tile = False
s.cycles.use_animated_seed = False
s.cycles.sample_clamp_indirect = 5.0
set_device(s)
c = Context()
mod = importlib.import_module("dolly" if take in ("chassis", "suspension") else take)
c.t = timing.sample(frames[0])[3]
mod.setup(c)


def render(i):
    key, u, f, c.t = timing.sample(i)
    assert key == take, (key, take, i)
    path = directory / (f"{i:04d}.png")
    if not check and path.is_file():
        return
    tmp = path.with_name("." + path.stem + "." + str(os.getpid()) + ".png")
    tt = time.time()
    s.frame_set(int(f), subframe=f - int(f))
    bpy.context.view_layer.update()
    mod.update(c, u, f)
    bpy.context.view_layer.update()
    s.camera = c.cam
    s.render.filepath = str(tmp)
    print("RENDER START", take, i, f, u, c.cam.matrix_world.translation, c.cam.data.lens, flush=True)
    if check:
        assert math.isfinite(c.cam.data.lens) and c.cam.data.lens > 0
        return
    if hasattr(mod, "layers"):
        mod.layers(c, i, tmp)
    else:
        bpy.ops.render.render(write_still=True)
    if not tmp.is_file():
        raise RuntimeError(f"Renderer did not write {tmp}")
    tmp.replace(path)
    print("FINISHED", i, round(time.time() - tt, 2), flush=True)


for frame in frames:
    render(frame)
