"""True Cycles mesh pass in the locked cockpit camera. Frame i always maps to Blender time i+1."""

import os, sys, time, collections
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from options import directory, w, spp, set_device, frames, check, python
import mesh_helpers as m
import subprocess
from shading import make_group

s = bpy.context.scene
assert s.camera.name == "CAM_S1" and s.camera.data.type == "PANO"
s.render.engine = "CYCLES"
s.render.resolution_percentage = 100
s.render.resolution_x = w
s.render.resolution_y = w * 9 // 16
s.render.use_compositing = False
s.render.use_sequencer = False
s.render.film_transparent = False
s.render.use_persistent_data = True
s.render.use_border = False
s.render.use_motion_blur = False
s.render.motion_blur_shutter = 0.18
s.camera.data.dof.use_dof = False
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.color_depth = "8"
s.render.image_settings.compression = 10
s.view_settings.view_transform = "Standard"
s.view_settings.look = "None"
s.view_settings.gamma = 1.0
s.view_settings.exposure = 0.0
s.cycles.samples = spp
s.cycles.time_limit = 0
s.cycles.use_adaptive_sampling = False
s.cycles.use_light_tree = False
s.cycles.max_bounces = 0
s.cycles.transparent_max_bounces = 8
s.cycles.use_denoising = False
s.cycles.use_auto_tile = False
s.cycles.use_animated_seed = False
set_device(s)
# Suppress transparent rain geometry rather than drawing the panes as pale solid grids.
excluded = []
special = set()
for ob in bpy.data.objects:
    n = ob.name
    if (
        (n.startswith("GLASS_") and n not in ("GLASS_wiper", "GLASS_scuttle", "GLASS_seal", "GLASS_sealant"))
        or n.startswith(
            (
                "SHELL_side_pane_",
                "SHELL_vent_pane_",
                "SHELL_rear_pane",
                "RAIN_",
                "WATER_",
                "LOOK_",
                "DRIVER_helmet_sticker",
                "DRIVER_driver.patch",
                "DRIVER_helmet_scuff",
                "DRIVER_helmet_mud",
                "DRIVER_helmet_tape",
                "DASH_grit",
                "WHEEL_lint",
                "WHEEL_grime",
            )
        )
        or ob.type == "LIGHT"
    ):
        ob.hide_render = True
        ob.visible_camera = False
        excluded.append(ob)
    if (
        n.startswith("DASH_panel.")
        and any(t in n for t in ("push.cap", "toggle.lever", "knob.line"))
        or n.startswith(("WHEEL_paddle_", "WHEEL_tape_band"))
    ):
        special.update(sl.name for sl in ob.material_slots if sl.name.startswith("PN_"))
# Render the base control meshes. Skinning and contact constraints remain live.
for ob in bpy.data.objects:
    if ob.name in (
        "DRIVER_driver.helmet",
        "DRIVER_driver.glove.R",
        "DRIVER_driver.glove.L",
        "DRIVER_driver.suit",
    ):
        for m in ob.modifiers:
            if m.type == "SUBSURF":
                m.show_render = False
    if ob.name in ("DASH_top", "DASH_face", "WHEEL_rim"):
        m = ob.modifiers.new("Display control net", "DECIMATE")
        m.decimate_type = "UNSUBDIV"
        m.iterations = 2
assert bpy.data.objects["GLASS_pane"] in excluded
assert bpy.data.objects["GLASS_wiper"] not in excluded


def role(n):
    if n.startswith(("FURNI_", "LIFE_")):
        return "barrier"
    if n in ("ROADA_road", "ROADB_road_a", "ROADB_road_b", "COURSE_asphalt", "COURSE_patch") or n.startswith(
        ("ROADA_road.", "ROADB_road")
    ):
        return "road"
    if n.startswith(("UNDER_", "FLORA_", "TREES_", "FOREST_", "VERGEL_", "VERGER_")):
        return "forest"
    if n.startswith(("COURSE_", "PAVE_", "ROADA_", "ROADB_")):
        return "ground"
    if n in special or n.startswith(
        (
            "WHEEL_tape_yellow",
            "WHEEL_tape_thread",
            "WHEEL_paddle",
            "WHEEL_button",
            "DRIVER_driver.harness.webbing",
            "SHELL_webbing_blue",
            "DASH_EMIT_lamp",
            "DASH_EMIT_shift",
            "DASH_tape_yellow",
            "DRIVER_driver.helmet.metal",
            "DRIVER_driver.helmet.strap",
            "DRIVER_belt_fuzz",
        )
    ):
        return "amber"
    if n.startswith(("SHELL_", "CAGE_", "CAR_", "ROLL_")):
        return "shell"
    if n.startswith("DASH_cable_"):
        return "cable"
    if n.startswith(
        ("DASH_alu", "DASH_zinc", "DASH_plate", "WHEEL_alu", "WHEEL_bolt", "WHEEL_paddle", "WHEEL_carbon")
    ):
        return "metal"
    if n.startswith("GLASS_"):
        return "blade"
    if n.startswith(("DRIVER_driver.glove", "DRIVER_glove")):
        return "glove"
    if n.startswith(("DRIVER_driver.helmet.paint", "DRIVER_driver.cloth", "DRIVER_driver.head.knit")):
        return "helmet"
    if n.startswith("WHEEL_"):
        return "wheel"
    return "cabin"


# Install the final shader directly on the original scene materials.
# Keep displacement, suppress volume-only shaders and leave glazing transparent.
plain = bpy.data.materials.new("Bare surfaces")
m.fill_bare(plain)
groups = {}
counts = collections.Counter()
for mat in list(bpy.data.materials):
    if hasattr(mat, "cycles") and hasattr(mat.cycles, "emission_sampling"):
        mat.cycles.emission_sampling = "NONE"
    hide = mat.name == "SHELL_polycarbonate" or m.kind_of(mat, dict(clear=[], hide=[], solid=[])) == "hide"
    k = "hide" if hide else role(mat.name)
    if k not in groups:
        if hide:
            g = bpy.data.node_groups.new("Transparent glass", "ShaderNodeTree")
            g.interface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
            ray = g.nodes.new("ShaderNodeBsdfTransparent")
            g.links.new(ray.outputs[0], g.nodes.new("NodeGroupOutput").inputs[0])
            groups[k] = g
        else:
            groups[k] = make_group(k, w)
    m.convert(mat, groups[k])
    counts[k] += 1
print("GROUPS", counts, "excluded", len(excluded), flush=True)
assert counts["road"] > 0 and counts["cabin"] > 0 and counts["forest"] > 0
world = bpy.data.worlds.new("Alpine haze")
world.use_nodes = True
s.world = world
t = world.node_tree
bg = t.nodes.get("Background")
bg.inputs[0].default_value = (0.17, 0.328, 0.498, 1)
bg.inputs[1].default_value = 1.0
out = directory


def render(i):
    p = out / f"{i:04d}.png"
    if not check and p.is_file():
        return
    t = time.time()
    s.frame_set(i + 1)
    for ob in excluded:
        if not ob.hide_render:
            ob.hide_render = True
    s.view_settings.exposure = 0.0
    s.render.motion_blur_shutter = 0.18
    s.camera.data.dof.use_dof = False
    bpy.context.view_layer.update()
    assert not bpy.data.objects["GLASS_pane"].visible_camera
    assert s.camera.name == "CAM_S1"
    tmp = p.parent / f".{p.stem}-{os.getpid()}.png"
    s.render.filepath = str(tmp)
    print(
        "BEGIN",
        i,
        w,
        spp,
        s.camera.data.panorama_type,
        s.camera.data.lens,
        s.render.motion_blur_shutter,
        flush=True,
    )
    if check:
        return
    bpy.ops.render.render(write_still=True)
    subprocess.run([python, str(Path(__file__).with_name("composite.py")), "mesh", str(tmp)], check=True)
    tmp.replace(p)


for i in frames:
    render(i)
