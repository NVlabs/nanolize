"""Dress the source cockpit for the continuous CAM_S1 to cutaway move.

chassis.setup owns the persistent driver, rig, column, cage and dashboard.
Only the extra liners, glass hardware and trim are retired on the pullback.
"""

from pathlib import Path
import bpy
from mathutils import Matrix

WINDOWS = {
    "lining": (0.012, 0.119),
    "door": (0.040, 0.184),
    "floor": (0.073, 0.208),
    "screen": (0.115, 0.235),
    "surround": (0.131, 0.269),
    "detail": (0.167, 0.302),
}


def _ease(a, b, t):
    t = min(1.0, max(0.0, (t - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _fade_material(mat, label):
    """Independent copies keep the same paint on permanent chassis parts."""
    m = mat.copy()
    m.name = "Pullback | " + label + " | " + mat.name
    nt = m.node_tree
    result = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    source = result.inputs["Surface"].links[0].from_socket
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.0
    nt.links.new(source, mix.inputs[1])
    nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], result.inputs["Surface"])
    return m, mix.inputs[0]


def _clearance(c, obj):
    # The cage is one continuous mesh. Only the near part at the lens can
    # fade. Front tubes, feet, and any distant portions stay fully shaded.
    mat, fade = _fade_material(c.gear_mats["tube"], "Lens clearance")
    nt = mat.node_tree

    def link(a, b):
        nt.links.new(a, b)

    def ramp(a, low, high, reverse=False):
        r = nt.nodes.new("ShaderNodeMapRange")
        r.interpolation_type = "SMOOTHERSTEP"
        r.inputs[1].default_value = low
        r.inputs[2].default_value = high
        if reverse:
            r.inputs[3].default_value = 1.0
            r.inputs[4].default_value = 0.0
        link(a, r.inputs[0])
        return r.outputs[0]

    def calc(op, x, y):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        link(x, n.inputs[0])
        link(y, n.inputs[1])
        return n.outputs[0]

    coord = nt.nodes.new("ShaderNodeTexCoord")
    coord.object = c.car
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(coord.outputs["Object"], xyz.inputs[0])
    rear = ramp(xyz.outputs["X"], -0.48, -0.24, True)
    roof = ramp(xyz.outputs["Z"], 1.14, 1.28)
    close = ramp(nt.nodes.new("ShaderNodeCameraData").outputs["View Distance"], 0.36, 0.93, True)
    gate = nt.nodes.new("ShaderNodeValue")
    gate.outputs[0].default_value = 0.0
    link(calc("MULTIPLY", gate.outputs[0], calc("MULTIPLY", close, calc("MAXIMUM", rear, roof))), fade)
    c.reveal_cage = gate.outputs[0]
    c.paint(obj, mat)


def _windshield(c):
    # car.blend omits GLASS meshes but still has RIG_wiper's full action.
    # Load only the original hardware. Do not pull in the rain simulation.
    names = ("GLASS_wiper", "GLASS_seal", "GLASS_frit", "GLASS_scuttle")
    missing = [name for name in names if not c.obj.get(name)]
    if missing:
        wet = Path(bpy.data.filepath).with_name("car_wet.blend")
        if not wet.is_file():
            raise FileNotFoundError("Run the clay extraction step to build car_wet.blend")
        with bpy.data.libraries.load(str(wet), link=False) as (src, dst):
            dst.objects = missing
        for o in dst.objects:
            # Local poses are authored relative to RIG_car and RIG_wiper.
            # Do not link or use the library's duplicate parent chains.
            local = o.matrix_basis.copy()
            o.parent = c.obj["RIG_wiper"] if o.name == "GLASS_wiper" else c.car
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = local
            c.s.collection.objects.link(o)
    return [c.obj[n] for n in names]


def _trim(n):
    if n.startswith("GLASS_"):
        return "screen"
    if n.startswith(("SHELL_roof_skin", "SHELL_cant_rail", "SHELL_pad_roof", "SHELL_pad_header")):
        return "lining"
    if n.startswith(
        ("SHELL_door_", "SHELL_sill_", "SHELL_hinge_post", "SHELL_pad_door", "SHELL_pane_rubber")
    ):
        return "door"
    if n.startswith(("SHELL_floor_pan", "SHELL_firewall", "SHELL_tunnel_sealer", "SHELL_heel_bar")):
        return "floor"
    if n.startswith(
        (
            "SHELL_a_pillar",
            "SHELL_pad_a_leg",
            "SHELL_header",
            "SHELL_pillar_rivnut",
            "SHELL_pillar_spotwelds",
            "SHELL_loom_a_leg",
            "DASH_seal_strip",
        )
    ):
        return "surround"
    if n.startswith(
        (
            "DASH_loom",
            "DASH_cable_loop",
            "DASH_pigtail",
            "DASH_connectors",
            "DASH_tie_",
            "DASH_trip",
            "DASH_tape_",
            "DRIVER_helmet_tearoff",
        )
    ):
        return "detail"


def _finish(n, original):
    k = original.lower()
    if n == "GLASS_wiper":
        return {"GLASS_steel": "bright", "GLASS_arm_paint": "mid", "GLASS_blade_rubber": "black"}.get(
            original, "rubber"
        )
    if n.startswith("GLASS_"):
        return "rubber"
    if n.startswith(("DASH_panel.", "DASH_panel_")):
        if n.endswith((".lever", ".nut", ".bush", ".bezel", ".pin")) or "screw" in n:
            return "metal"
        if "push.cap" in n or "knob.line" in n:
            return "orange"
        if "label" in n or "legend" in n or "rating" in n or "tick" in n:
            return "clay"
        if n.endswith((".cap", ".knob", ".insert", ".skirt")):
            return "rubber"
        if "plate" in n:
            return "mid"
    if n.startswith("WHEEL_"):
        if "paddle_" in n and "bracket" not in n and "pins" not in n:
            return "orange"
        if "stitch" in n or "seam_" in n:
            return "mid"
        if "spokes" in n or "qr_adapter" in n:
            return "tube"
        if "keypad_button" in n:
            return "orange"
        if "screw" in n or "pin" in n or "rivet" in n:
            return "metal"
        return None
    if n.startswith(("DASH_top_screws", "DASH_face_screws")):
        return "metal"
    if n in ("DASH_top", "DASH_display_housing", "DASH_column_trim", "DASH_demister_slots"):
        return "rubber"
    if n in ("DASH_top_seam", "DASH_face_seams", "DASH_display_lead"):
        return "black"
    if any(word in k for word in ["steel", "nickel", "zinc", "chrome", "stainless", "alum", "bolt"]):
        return "metal"
    if any(word in k for word in ["rubber", "tape_black", "foam", "vinyl", "seal", "pad", "abs"]):
        return "rubber"
    if any(word in k for word in ["void", "nylon", "cable", "black", "sleeve"]):
        return "black"
    if "yellow" in k or "orange" in k:
        return "amber"
    if "composite" in k or "antiglare" in k:
        return "dash"
    return "dark"


def setup(c):
    hardware = _windshield(c)
    c.reveal_layers = {key: ([], []) for key in WINDOWS}
    cache = {}
    _clearance(c, c.obj["SHELL_cage"])
    c.s.cycles.transparent_max_bounces = max(c.s.cycles.transparent_max_bounces, 32)
    for obj in list(c.original) + [o for o in hardware if o not in c.original]:
        if obj.type not in {"MESH", "FONT", "CURVE", "SURFACE"}:
            continue
        n = obj.name
        layer = _trim(n)
        if not layer and not n.startswith(("DASH_", "WHEEL_")):
            continue
        if not layer and obj.hide_render:
            continue
        if layer:
            c.reveal_layers[layer][0].append(obj)
            c.show(obj, True)
        oldslots = c.slots.get(n, [slot.name for slot in obj.material_slots])
        for i, slot in enumerate(obj.material_slots):
            old = oldslots[i] if i < len(oldslots) else ""
            if n == "DASH_display":
                # Keep the native animated gear digit and shift lamps.
                display = bpy.data.materials.get(old)
                if display:
                    slot.material = display
                continue
            key = _finish(n, old)
            if key is None:
                continue
            mat = c.gear_mats[key]
            if layer:
                # Repeated fasteners can share mesh data with fixed parts.
                slot.link = "OBJECT"
                if (layer, key) not in cache:
                    wrapped, fac = _fade_material(mat, layer)
                    cache[layer, key] = wrapped
                    c.reveal_layers[layer][1].append(fac)
                mat = cache[layer, key]
            slot.material = mat


def update(c, u, f):
    t = float(c.reveal)
    # Only gate the camera crossing, and restore the complete cage before
    # the exterior orbit. Distance still determines which tubes are in view.
    c.reveal_cage.default_value = _ease(0.003, 0.057, t) * (1.0 - _ease(0.264, 0.383, t))
    for key, (objects, controls) in c.reveal_layers.items():
        a, b = WINDOWS[key]
        value = _ease(a, b, t)
        for plug in controls:
            plug.default_value = value
        for ob in objects:
            if ob.hide_render != (t >= b):
                c.show(ob, t < b)
