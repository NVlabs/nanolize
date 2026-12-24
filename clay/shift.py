"""27.34526 s upshift. All lengths in metres in the fixed steering column frame."""

import math
from mathutils import Vector, Matrix
from math import sin, cos, radians


def _grain(base, glove=False):
    mat = base.copy()
    mat.name = "Shift | " + ("ivory race knit" if glove else "suede")
    mat.use_nodes = True
    tree = mat.node_tree
    n, link = tree.nodes.new, tree.links.new
    p = next((b for b in tree.nodes if b.type == "BSDF_PRINCIPLED"), None)
    if not p:
        return mat
    if glove:
        rest = n("ShaderNodeAttribute")
        rest.attribute_name = "rest"
        v = rest.outputs["Vector"]
        tile = n("ShaderNodeVectorMath")
        tile.operation = "MULTIPLY"
        tile.inputs[1].default_value = (0.75, 1.1, 1.0)
        link(v, tile.inputs[0])
        thread = n("ShaderNodeTexVoronoi")
        thread.inputs["Scale"].default_value = 930.0
        thread.inputs["Randomness"].default_value = 0.21
        link(tile.outputs[0], thread.inputs["Vector"])
        h = thread.outputs["Distance"]
        tint = n("ShaderNodeMixRGB")
        tint.inputs[1].default_value = (0.66, 0.72, 0.75, 1)
        tint.inputs[2].default_value = (0.21, 0.32, 0.39, 1)
        link(h, tint.inputs[0])
        pal = n("ShaderNodeAttribute")
        pal.attribute_name = "palm"
        colour = n("ShaderNodeMixRGB")
        link(pal.outputs["Fac"], colour.inputs[0])
        link(tint.outputs[0], colour.inputs[1])
        colour.inputs[2].default_value = (0.23, 0.30, 0.34, 1)
        link(colour.outputs[0], p.inputs["Base Color"])
    else:
        tex = n("ShaderNodeTexCoord")
        suede = n("ShaderNodeTexNoise")
        suede.inputs["Scale"].default_value = 1750
        suede.inputs["Detail"].default_value = 2.0
        link(tex.outputs["Object"], suede.inputs[0])
        h = suede.outputs[0]
    bump = n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.62 if glove else 0.37
    bump.inputs["Distance"].default_value = 0.00030 if glove else 0.00010
    link(h, bump.inputs["Height"])
    link(bump.outputs[0], p.inputs["Normal"])
    p.inputs["Roughness"].default_value = 0.64
    p.inputs["Sheen Weight"].default_value = 0.095 if glove else 0.035
    return mat


def _screen(o):
    # Retain the live UV page atlas and both animated object attributes.
    for i, slot in enumerate(o.material_slots):
        m = slot.material
        if not m or not m.use_nodes:
            continue
        t = m.node_tree
        p = next((b for b in t.nodes if b.type == "BSDF_PRINCIPLED"), None)
        if not p:
            continue
        if i == 0:
            tex = next(
                (b for b in t.nodes if b.type == "TEX_IMAGE" and b.image and "screen_pages" in b.image.name),
                None,
            )
            if tex:
                t.links.new(tex.outputs["Color"], p.inputs["Emission Color"])
                for sock in ("Base Color", "Emission Strength", "Roughness", "Specular IOR Level"):
                    for L in list(p.inputs[sock].links):
                        t.links.remove(L)
                p.inputs["Base Color"].default_value = (0.004, 0.007, 0.011, 1)
                p.inputs["Emission Strength"].default_value = 1.55
                p.inputs["Roughness"].default_value = 0.47
                p.inputs["Specular IOR Level"].default_value = 0.05
        else:
            # Preserve source RPM thresholds, confining the lights to amber.
            for b in t.nodes:
                if b.type == "VALTORGB" and b.outputs["Color"].is_linked and not b.outputs["Alpha"].is_linked:
                    for el in b.color_ramp.elements:
                        el.color = (1.0, 0.32, 0.025, 1.0)
            ei = p.inputs["Emission Strength"]
            if ei.is_linked:
                boost = t.nodes.new("ShaderNodeMath")
                boost.operation = "MULTIPLY"
                boost.inputs[1].default_value = 3.0
                t.links.new(ei.links[0].from_socket, boost.inputs[0])
                t.links.new(boost.outputs[0], ei)


def setup(c):
    for light in c.lights:
        light.data.energy *= 0.62
    knit = _grain(c.mat["white"], True)
    suede = _grain(c.mat["rubber"])
    for o in c.original:
        if o.type not in {"MESH", "FONT", "CURVE", "SURFACE", "VOLUME", "LIGHT", "META", "CURVES"}:
            continue
        name = o.name
        if name == "DASH_display":
            c.show(o)
            _screen(o)
            continue
        if name == "DASH_display_housing":
            mat = "dark"
        elif name == "DASH_display_bracket":
            mat = "metal"
        elif name == "DASH_display_lead":
            mat = "rubber"
        elif name.startswith("DRIVER_driver.glove."):
            mat = knit
        elif name.startswith("WHEEL_"):
            key = name[6:]
            if key in (
                "rim_pills",
                "stitching_frayed",
                "tape_threads",
                "tape_band_old",
                "column_stalk",
                "column_stalk_mark",
            ):
                c.show(o, False)
                continue
            if key in ("paddle_L", "paddle_R", "tape_band"):
                mat = "amber"
            elif key == "rim":
                mat = suede
            elif key.startswith(("cover_joint", "cord", "hub_cap", "keypad_", "column_switch_body")):
                mat = "rubber"
            elif key.startswith(
                ("stitching", "seam", "hub_bolt", "plate_screws", "paddle_pins", "column_clamp_bolts")
            ):
                mat = "dark"
            elif key.startswith(("spokes", "column_tube", "column_shroud", "paddle_bracket", "qr_adapter")):
                mat = "clay"
            elif key.startswith(
                (
                    "recess",
                    "spoke_rivet_grime",
                    "plate_dust",
                    "plate_worn",
                    "plate_scratches",
                    "maker_word",
                    "hub_fleck",
                    "hub_grime",
                    "hub_hairline",
                    "hub_key",
                    "hub_paintpen",
                    "pod_scratches",
                    "shroud_fold",
                )
            ):
                c.show(o, False)
                continue
            else:
                mat = "metal"
        else:
            c.show(o, False)
            continue
        c.show(o)
        c.paint(o, mat)
    c.cam.data.clip_start = 0.003
    c.cam.data.dof.use_dof = True
    c.cam.data.dof.aperture_blades = 9
    c.cam.data.dof.focus_object = None


def update(c, u, f):
    u = max(0.0, min(1.0, u))
    arc = u * 0.52 + u * u * (3 - 2 * u) * 0.48
    peak = sin(math.pi * u) ** 2
    basis = c.obj["RIG_column"].matrix_world
    # Above the wheel, trace the right index from its lifted knuckle to the
    # upshift blade, then rack the focal plane a few centimetres to the LCD.
    pitch = radians(61.0 + 7.0 * peak + 2.0 * arc)
    yaw = radians(20.0 - 35.0 * arc)
    z = Vector((sin(yaw), sin(pitch) * cos(yaw), cos(pitch) * cos(yaw)))
    y = Vector((0.0, cos(pitch), -sin(pitch)))
    x = y.cross(z)
    pivot = Vector((0.071 + 0.009 * peak - 0.019 * arc, 0.114, -0.026 + 0.002 * peak)) + y * (
        0.005 + 0.005 * peak
    )
    length = 0.529 - 0.059 * peak + 0.03 * arc
    eye = basis @ (pivot + z * length)
    c.aim(eye, basis @ pivot, lens=55.0 + 3.0 * peak)
    orient = (
        basis.to_3x3() @ Matrix((x, y, z)).transposed() @ Matrix.Rotation(radians(-5.0 + 9.0 * arc), 3, "Z")
    )
    c.cam.matrix_world = Matrix.Translation(eye) @ orient.to_4x4()
    v = min(1.0, max(0.0, (f - 654.0) / 10.0))
    v = v * v * (3.0 - 2.0 * v)
    pad = c.obj["RIG_steer"].matrix_world @ Vector((0.137, 0.115, -0.044))
    gear = c.obj["DASH_display"].matrix_world @ Vector((-0.012, -0.0035, 0.0004))
    focus = pad.lerp(gear, 0.15 + 0.64 * v)
    c.cam.data.dof.focus_distance = (eye - focus).dot(orient.col[2])
    c.cam.data.dof.aperture_fstop = 11.0 + 3.0 * peak
