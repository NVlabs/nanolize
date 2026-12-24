"""Rolling chassis cutaway. Units in metres, +X forward, +Y left, +Z up."""

from math import pi, sin, cos, radians, tau
import bpy
import numpy as np
from mathutils import Vector as V

from paths import CHANNELS as SOURCE

X, Y, R = 2.567 / 2, 1.618 / 2, 0.317


def _object(parent, name, data=None):
    o = bpy.data.objects.new("Running gear | " + name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    if data is None:
        o.empty_display_size = 0.035
    return o


def _mesh(parent, name, vertices, faces, mat, smooth=False, bevel=0):
    m = bpy.data.meshes.new(name)
    m.from_pydata(vertices, [], faces)
    m.materials.append(mat)
    if smooth:
        m.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=np.bool_))
    m.update()
    o = _object(parent, name, m)
    if bevel:
        b = o.modifiers.new("Machined edges", "BEVEL")
        b.width, b.segments, b.harden_normals = bevel, 3, True
        b.limit_method = "ANGLE"
        o.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return o


def _box(parent, name, pos, size, mat, bevel=0.004):
    a, b, h = (v * 0.5 for v in size)
    verts = [(i * a, j * b, k * h) for k in (-1, 1) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
    ob = _mesh(parent, name, verts, faces, mat, bevel=bevel)
    ob.location = pos
    return ob


def _lathe(parent, name, mat, profile, n=96, axis="Y", side=1):
    """Spin a closed radius/axial profile with fillets already in the section."""
    v, f = [], []
    k = len(profile)
    for i in range(n):
        a = tau * i / n
        for j, (r, h) in enumerate(profile):
            v.append((r * cos(a), side * h, r * sin(a)) if axis == "Y" else (r * cos(a), r * sin(a), h))
            p = i * k + j
            q = i * k + (j + 1) % k
            t = ((i + 1) % n) * k
            face = (p, q, t + (j + 1) % k, t + j)
            f.append(face if axis == "Y" and side == 1 else face[::-1])
    return _mesh(parent, name, v, f, mat, True)


def _rod(parent, name, a, b, r, mat, n=24, bevel=0.0015):
    a, b = V(a), V(b)
    length = (b - a).length
    d = min(bevel, r * 0.23, length * 0.22)
    prof = [
        (r - d, 0),
        (r - 0.3 * d, 0.18 * d),
        (r, d),
        (r, length - d),
        (r - 0.3 * d, length - 0.18 * d),
        (r - d, length),
        (0.0002, length),
        (0.0002, 0),
    ]
    ob = _lathe(parent, name, mat, prof, n, axis="Z")
    ob.location = a
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (b - a).to_track_quat("Z", "Y")
    return ob


def _coil(parent, mat):
    # Squared end turns and round wire. Parent maps spring seats to the
    # live distance between the damper's lower eye and its upper mount.
    points = []
    for i in range(265):
        t = i / 264
        a = tau * (6.6 * t + 0.15)
        z = 0.352 * (t - 0.040 * sin(tau * t))
        points.append((0.062 * cos(a), 0.062 * sin(a), z))
    cu = bpy.data.curves.new("Cold wound spring", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.011
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    cu.materials.append(mat)
    s = cu.splines.new("POLY")
    s.points.add(len(points) - 1)
    s.points.foreach_set("co", np.array([(*p, 1.0) for p in points], dtype=np.float32).ravel())
    return _object(parent, "Coil, 6.6 turns", cu)


def _spoke_exposure(rot, s, m):
    """Integrate the 12 spokes over the shutter.  A 20 ms exposure at stage
    speeds covers several spoke intervals.  Integrating the metal coverage
    at each radius retains the stationary vented disc and brake caliper."""
    profile = [
        (0.062, 0.070, 0.74),
        (0.071, 0.073, 0.69),
        (0.080, 0.075, 0.57),
        (0.105, 0.08, 0.46),
        (0.151, 0.09, 0.35),
        (0.183, 0.097, 0.31),
        (0.203, 0.099, 0.35),
        (0.209, 0.098, 0.54),
    ]
    n = 192
    v, faces, mask = [], [], []
    k = len(profile)
    for i in range(n):
        a = tau * i / n
        for j, (r, h, d) in enumerate(profile):
            v.append((r * cos(a), s * h, r * sin(a)))
            mask.append(d * (1 + 0.18 * cos(12 * a - 0.7)))
            if j == k - 1:
                continue
            p = i * k + j
            q = (i + 1) % n * k + j
            face = (p, q, q + 1, p + 1)
            faces.append(face if s == 1 else face[::-1])
    mat = m["wheel"].copy()
    mat.name = "Shutter average | forged alloy"
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "coverage"
    nt.links.new(attr.outputs["Fac"], bs.inputs["Alpha"])
    bs.inputs["Base Color"].default_value = (0.38, 0.448, 0.491, 1)
    bs.inputs["Roughness"].default_value = 0.38
    ob = _mesh(rot, "Integrated spoke exposure", v, faces, mat, True)
    a = ob.data.attributes.new("coverage", "FLOAT", "POINT")
    a.data.foreach_set("value", np.asarray(mask, dtype=np.float32))
    return ob


def _wheel(p, s, m, front):
    rot = _object(p, "Rolling assembly")
    # Continuous rain channels. A smooth sidewall and raised bead keep the
    # design legible at speed without screen-space spoke or tread textures.
    shoulder = [
        (0.216, 0.087),
        (0.217, 0.099),
        (0.221, 0.103),
        (0.228, 0.105),
        (0.236, 0.108),
        (0.24, 0.109),
        (0.242, 0.110),
        (0.244, 0.109),
        (0.258, 0.110),
        (0.28, 0.108),
        (0.29, 0.105),
        (0.297, 0.101),
        (0.305, 0.096),
        (0.311, 0.089),
        (0.314, 0.082),
        (0.315, 0.077),
    ]
    tread = []
    for u in (-0.061, -0.02, 0.02, 0.061):
        hi = R - abs(u) * 0.017
        tread.extend(
            [
                (hi, u - 0.0055),
                (hi - 0.001, u - 0.0042),
                (hi - 0.007, u - 0.0032),
                (hi - 0.008, u + 0.0032),
                (hi - 0.001, u + 0.0042),
                (hi, u + 0.0055),
            ]
        )
    _lathe(
        rot,
        "Wet racing radial",
        m["tyre"],
        [(r, -h) for r, h in shoulder] + tread + shoulder[::-1] + [(0.215, 0.080), (0.215, -0.080)],
        144,
    )
    _lathe(
        rot,
        "Forged barrel",
        m["wheel"],
        [
            (0.222, -0.102),
            (0.225, -0.10),
            (0.225, -0.096),
            (0.221, -0.093),
            (0.218, -0.083),
            (0.218, 0.08),
            (0.222, 0.096),
            (0.226, 0.098),
            (0.226, 0.102),
            (0.224, 0.105),
            (0.212, 0.105),
            (0.208, 0.102),
            (0.208, 0.098),
            (0.209, 0.094),
            (0.205, 0.086),
            (0.205, -0.085),
            (0.211, -0.1),
            (0.215, -0.102),
        ],
        128,
        side=s,
    )
    _lathe(
        rot,
        "Turned lip",
        m["bright"],
        [(0.221, 0.104), (0.221, 0.105), (0.220, 0.106), (0.216, 0.106), (0.215, 0.105), (0.215, 0.104)],
        128,
        side=s,
    )
    _lathe(
        rot,
        "Wheel centre",
        m["wheel"],
        [
            (0.063, 0.040),
            (0.069, 0.047),
            (0.072, 0.060),
            (0.068, 0.070),
            (0.062, 0.075),
            (0.027, 0.075),
            (0.024, 0.068),
            (0.022, 0.04),
        ],
        64,
        side=s,
    )
    # Tapered concave spokes with a small swept angle.
    v, f = [], []
    for i in range(12):
        a = tau * i / 12
        ix = len(v)
        for r, w, y, off in [
            (0.056, 0.013, 0.06, 0),
            (0.1, 0.010, 0.069, 0.006),
            (0.182, 0.008, 0.088, 0.009),
            (0.213, 0.012, 0.09, 0.012),
        ]:
            for h, du in ((-0.015, -w), (0.009, -w), (0.009, w), (-0.015, w)):
                v.append((r * cos(a) - (du + off) * sin(a), s * (y + h), r * sin(a) + (du + off) * cos(a)))
        ff = [(3, 2, 1, 0), (12, 13, 14, 15)]
        for k in (0, 4, 8):
            ff += [(k + j, k + (j + 1) % 4, k + (j + 1) % 4 + 4, k + j + 4) for j in range(4)]
        f.extend([tuple(ix + j for j in (face if s > 0 else face[::-1])) for face in ff])
    spokes = _mesh(rot, "Twelve forged spokes", v, f, m["wheel"], bevel=0.0026)
    # Preserve the full static wheel mesh for inspection, baking the shutter
    # integration into the visible swept area in these two shots at speed.
    spokes.hide_render = True
    _spoke_exposure(rot, s, m)
    for i in range(5):
        a = tau * i / 5
        x = 0.044 * cos(a)
        z = 0.044 * sin(a)
        _rod(rot, "Lug", (x, s * 0.074, z), (x, s * 0.087, z), 0.0096, m["bright"], 6)
    for r, h1, h2, mat in ((0.025, 0.04, 0.082, "dark"), (0.018, 0.082, 0.086, "metal")):
        _rod(rot, "Wheel spindle", (0, s * h1, 0), (0, s * h2, 0), r, m[mat], 36)
    _lathe(
        rot,
        "Vented steel rotor",
        m["disc"],
        [
            (0.173, -0.016),
            (0.175, -0.014),
            (0.175, -0.006),
            (0.167, -0.005),
            (0.167, 0.006),
            (0.175, 0.006),
            (0.175, 0.014),
            (0.173, 0.016),
            (0.091, 0.016),
            (0.091, -0.016),
        ],
        112,
        side=s,
    )
    _lathe(
        rot,
        "Brake hat",
        m["dark"],
        [(0.097, -0.014), (0.098, 0.018), (0.079, 0.020), (0.073, 0.043), (0.022, 0.043), (0.022, -0.014)],
        72,
        side=s,
    )
    for j in range(12):
        a = tau * j / 12
        x = 0.086 * cos(a)
        z = 0.086 * sin(a)
        _rod(rot, "Bobbin", (x, s * 0.019, z), (x, s * 0.024, z), 0.004, m["bright"], 10)
    # Stationary calipers, bolted to the upright instead of the rotating rim.
    arm = _object(p, "Caliper bridge")
    arm.rotation_euler.y = 0.34
    _box(arm, "Four pot caliper", (-0.15, 0, 0), (0.066, 0.082, 0.145), m["caliper"], 0.017)
    _box(arm, "Pad retaining clip", (-0.15, s * 0.042, 0), (0.031, 0.006, 0.074), m["dark"], 0.002)
    _rod(p, "Hub carrier", (0, 0, 0), (0, -s * 0.15, 0), 0.055, m["dark"])
    _box(p, "Upright", (0, -s * 0.139, 0), (0.086, 0.056, 0.241), m["wheel"], 0.012)
    return rot


def _paint_original(c):
    for ob in c.original:
        if ob.type not in ("MESH", "CURVE", "SURFACE", "FONT", "META", "VOLUME"):
            continue
        n = ob.name
        use = True
        mat = "dark"
        if n == "SHELL_cage":
            mat = "tube"
        elif n.startswith("SHELL_seat_driver_"):
            mat = "seat" if any(k in n for k in ("foam", "cushion", "cloth", "bolster", "cover")) else "dark"
        elif n.startswith("DRIVER_driver.") and ".patch." not in n:
            if ".harness" in n:
                mat = "webbing"
            elif ".glove" in n:
                mat = "white"
            elif ".helmet" in n:
                mat = "clay"
            elif ".head" in n:
                mat = "black"
            elif ".suit" in n:
                mat = "suit"
        elif n.startswith("DRIVER_helmet_tether_clip"):
            mat = "amber"
        elif n.startswith("WHEEL_"):
            if "tape_band" in n or "flange" in n:
                mat = "amber"
            elif "bolt" in n or "shaft" in n:
                mat = "metal"
            else:
                mat = "rubber"
        elif n.startswith(
            ("DASH_face", "DASH_column_trim", "DASH_top", "DASH_display", "DASH_panel", "DASH_demister")
        ):
            mat = "dash"
        elif n == "SHELL_footrest_driver":
            mat = "dark"
        else:
            use = False
        c.show(ob, use)
        if not use:
            continue
        c.paint(ob, c.gear_mats[mat])
        if n in ("DRIVER_driver.harness", "DRIVER_driver.helmet", "DRIVER_driver.yoke"):
            for i, key in enumerate(c.slots.get(n, ())):
                if i >= len(ob.material_slots):
                    break
                category = key.rsplit(".", 1)[-1]
                m = {
                    "metal": "metal",
                    "webbing": "webbing",
                    "visor": "shield",
                    "paint": "white",
                    "trim": "dark",
                    "liner": "black",
                    "tether": "amber",
                    "strap": "rubber",
                }.get(category, mat)
                ob.material_slots[i].material = c.gear_mats[m]


def _material(name, rgb, rough, metal):
    m = bpy.data.materials.new("Cutaway | " + name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def _stage(c):
    floor = c.floor(z=0.005)
    nt = floor.active_material.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.019, 0.031, 0.044, 1)
    bs.inputs["Roughness"].default_value = 0.58
    # Fade to the studio world outside the pool of light. This removes the
    # hard horizon of the ground plane while retaining contact and reflection.
    point = nt.nodes.new("ShaderNodeNewGeometry")
    radius = nt.nodes.new("ShaderNodeVectorMath")
    radius.operation = "LENGTH"
    nt.links.new(point.outputs["Position"], radius.inputs[0])
    fade = nt.nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHERSTEP"
    fade.inputs[1].default_value = 2.0
    fade.inputs[2].default_value = 6.5
    nt.links.new(radius.outputs["Value"], fade.inputs[0])
    emission = nt.nodes.new("ShaderNodeEmission")
    bg = c.s.world.node_tree.nodes.get("Background")
    emission.inputs[0].default_value = bg.inputs["Color"].default_value
    emission.inputs[1].default_value = bg.inputs["Strength"].default_value
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fade.outputs[0], mix.inputs[0])
    nt.links.new(bs.outputs[0], mix.inputs[1])
    nt.links.new(emission.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes.get("Material Output").inputs[0])


def setup(c):
    m = c.gear_mats = dict(c.mat)
    for k, col, r, metal in [
        ("tyre", (0.022, 0.026, 0.032), 0.58, 0.02),
        ("wheel", (0.235, 0.282, 0.317), 0.30, 0.75),
        ("tube", (0.125, 0.168, 0.196), 0.35, 0.48),
        ("bright", (0.59, 0.64, 0.67), 0.24, 0.77),
        ("webbing", (0.98, 0.187, 0.012), 0.41, 0.04),
        ("shield", (0.013, 0.028, 0.041), 0.16, 0.54),
        ("disc", (0.265, 0.28, 0.29), 0.43, 0.72),
        ("caliper", (0.63, 0.106, 0.022), 0.36, 0.44),
        ("seat", (0.072, 0.091, 0.115), 0.64, 0),
        ("suit", (0.295, 0.35, 0.38), 0.6, 0),
        ("dash", (0.07, 0.094, 0.108), 0.49, 0.12),
        ("orange", (0.99, 0.272, 0.018), 0.32, 0.17),
        ("turquoise", (0.014, 0.54, 0.55), 0.32, 0.18),
    ]:
        m[k] = _material(k, col, r, metal)
    _paint_original(c)
    _stage(c)
    root = c.car
    c.corners = []
    with np.load(SOURCE) as d:
        c.travel = d["c_susp"]
        c.angle = d["c_steer"] / 9.0
        c.hz = float(d["rate"].item())
        c.sample0 = float(d["t0"].item())
        # Spin from travelled distance. Compensate inner and outer rolling
        # radii on bends using the original simulated yaw rate.
        c.spin = np.cumsum(
            (d["c_speed"][:, None] - d["c_yaw_rate"][:, None] * np.array([Y, -Y, Y, -Y])) / (R * c.hz), axis=0
        )
    # Carrier rails meet the actual four foot plates of the original cage.
    for s in (1, -1):
        _box(root, "Sill extrusion", (0.09, s * 0.69, 0.132), (1.54, 0.074, 0.055), m["tube"], 0.011)
        for a in (1, -1):
            _rod(
                root,
                "Tapered cradle",
                (0.09 + 0.74 * a, s * 0.69, 0.13),
                (a * 1.05, s * 0.36, 0.154),
                0.026,
                m["tube"],
            )
            _rod(
                root,
                "Cradle spar",
                (a * 0.95, s * 0.36, 0.154),
                (a * 1.57, s * 0.36, 0.154),
                0.026,
                m["tube"],
            )
            _rod(root, "Tower post", (a * 1.5, s * 0.36, 0.154), (a * 1.5, s * 0.52, 0.495), 0.022, m["tube"])
        _rod(
            root, "Chassis longitudinal", (-1.05, s * 0.36, 0.154), (0.96, s * 0.36, 0.154), 0.021, m["tube"]
        )
    for x in (-0.62, -0.36, 0.16, 0.80):
        _box(root, "Seat crossmember", (x, 0, 0.137), (0.046, 1.37, 0.046), m["tube"], 0.008)
    _box(root, "Heel plate", (0.55, 0.35, 0.165), (0.59, 0.57, 0.018), m["dash"], 0.007)
    _rod(root, "Prop shaft", (-X, 0, 0.235), (X, 0, 0.235), 0.038, m["wheel"])
    for a in (1, -1):
        x = a * X
        for xx in (a * 0.985, a * 1.53):
            _rod(root, "Axle cross rail", (xx, -0.36, 0.154), (xx, 0.36, 0.154), 0.022, m["tube"])
        _box(root, "Final drive", (x, 0, 0.296), (0.285, 0.30, 0.208), m["dash"], 0.041)
        _box(root, "Oil seal", (x + a * 0.136, 0, 0.296), (0.019, 0.280, 0.191), m["rubber"], 0.009)
        _box(root, "Differential cover", (x + a * 0.148, 0, 0.296), (0.022, 0.279, 0.188), m["wheel"], 0.010)
        for k in range(-3, 4):
            _box(
                root,
                "Cooling fin",
                (x + a * 0.16, k * 0.026, 0.296),
                (0.021, 0.01, 0.15 - 0.013 * abs(k)),
                m["wheel"],
                0.004,
            )
        for j in (-1, 1):
            for h in (-0.06, 0, 0.06):
                _rod(
                    root,
                    "Ring gear bolt",
                    (x + a * 0.158, j * 0.115, 0.296 + h),
                    (x + a * 0.169, j * 0.115, 0.296 + h),
                    0.009,
                    m["bright"],
                    6,
                )
            _rod(root, "Driveshaft seal", (x, j * 0.178, 0.311), (x, j * 0.191, 0.311), 0.096, m["dark"], 48)
        _rod(root, "Differential casing", (x, -0.205, 0.311), (x, 0.205, 0.311), 0.093, m["wheel"], 40)
        tx, ty = (1.18, 0.501) if a > 0 else (-1.12, 0.432)
        _rod(root, "Tower brace", (tx, -ty, 0.817), (tx, ty, 0.817), 0.018, m["tube"])
        rack = x - 0.104
        _rod(root, "Rack casing", (rack, -0.315, 0.283), (rack, 0.315, 0.283), 0.023, m["wheel"])
        if a > 0:
            _rod(root, "Column extension", (0.583, 0.37, 0.657), (0.882, 0.319, 0.541), 0.018, m["wheel"])
            _rod(root, "Steering spindle", (0.882, 0.319, 0.541), (rack, 0.258, 0.283), 0.014, m["wheel"])
            _rod(root, "Universal joint", (0.848, 0.325, 0.555), (0.896, 0.314, 0.528), 0.027, m["dark"])
            _rod(root, "Rack pinion", (rack, 0.258, 0.283), (rack - 0.056, 0.258, 0.339), 0.038, m["dark"])
        for s in (1, -1):
            top = V((tx, s * ty, 0.825))
            edge = top + V((0, -s * 0.066, -0.008))
            _rod(root, "Shock tower", edge, (a * 1.5, s * 0.52, 0.495), 0.022, m["tube"])
            _rod(
                root,
                "Shock tower diagonal",
                top + V((-a * 0.07, 0, -0.005)),
                ((0.777 if a > 0 else -0.62), s * (0.68 if a > 0 else 0.62), (0.70 if a > 0 else 0.86)),
                0.02,
                m["tube"],
            )
            _rod(root, "Rack bracket", (rack, s * 0.305, 0.283), (rack, s * 0.36, 0.154), 0.013, m["tube"])
            _rod(
                root,
                "Suspension pickup",
                (a * 1.471, s * 0.52, 0.495),
                (a * 1.527, s * 0.52, 0.495),
                0.036,
                m["wheel"],
                24,
            )
            _rod(
                root,
                "Socket washer",
                (a * 1.527, s * 0.52, 0.495),
                (a * 1.532, s * 0.52, 0.495),
                0.024,
                m["dark"],
                24,
            )
            _rod(
                root,
                "Through bolt",
                (a * 1.532, s * 0.52, 0.495),
                (a * 1.542, s * 0.52, 0.495),
                0.014,
                m["bright"],
                6,
            )
            _rod(
                root,
                "Tower lower brace",
                (a * 1.5, s * 0.52, 0.495),
                (a * 0.989, s * 0.36, 0.154),
                0.017,
                m["tube"],
            )
            _rod(root, "Top plate", top - V((0, 0, 0.02)), top + V((0, 0, 0.012)), 0.086, m["wheel"], 48)
            _rod(
                root, "Clevis top nut", top + V((0, 0, 0.012)), top + V((0, 0, 0.027)), 0.024, m["bright"], 6
            )
            for j in range(3):
                d = V((0.063 * cos(j * tau / 3), 0.063 * sin(j * tau / 3), 0.012))
                _rod(root, "Stud", top + d, top + d + V((0, 0, 0.009)), 0.008, m["bright"], 6)
            p = _object(root, "Front knuckle" if a > 0 else "Rear knuckle")
            rot = _wheel(p, s, m, a > 0)
            damper = _object(root, "Telescopic strut")
            damper.rotation_mode = "QUATERNION"
            spring = _object(damper, "Variable pitch coil")
            spring.location.z = 0.207
            _coil(spring, m["orange" if a > 0 else "turquoise"])
            shaft = _object(damper, "Piston rod and top mount")
            for lo, hi, r, mat in [
                (-0.385, -0.026, 0.019, "bright"),
                (-0.04, -0.025, 0.076, "wheel"),
                (-0.025, 0.0, 0.052, "dark"),
            ]:
                _rod(shaft, "Top perch", (0, 0, lo), (0, 0, hi), r, m[mat], 36)
            for lo, hi, r, mat in [
                (0, 0.27, 0.037, "wheel"),
                (0.025, 0.083, 0.041, "dark"),
                (0.16, 0.185, 0.049, "dark"),
                (0.182, 0.198, 0.076, "wheel"),
            ]:
                _rod(damper, "Damper", (0, 0, lo), (0, 0, hi), r, m[mat], 36)
            for j in range(6):
                z = 0.096 + j * 0.009
                _rod(damper, "Preload thread", (0, 0, z), (0, 0, z + 0.005), 0.039, m["bright"], 32)
            links = []
            for j, (xx, y, z, dx, dy, dz, r) in enumerate(
                [
                    (x - 0.254, 0.356, 0.177, 0, 0.681, -0.106, 0.017),
                    (x + 0.244, 0.356, 0.177, 0, 0.681, -0.106, 0.017),
                    (x, 0.198, 0.311, 0, 0.701, 0, 0.022),
                    (x - 0.104, 0.318, 0.283, -0.079, 0.681, -0.033, 0.012),
                ]
            ):
                base = V((xx, s * y, z))
                link = _object(root, "Articulated lower link")
                link.rotation_mode = "QUATERNION"
                _rod(
                    link,
                    "Half shaft" if j == 2 else "Wishbone",
                    (0, 0, 0),
                    (0, 0, 1),
                    r,
                    m["wheel"] if j != 2 else m["bright"],
                )
                for w in (0.018, 0.80):
                    _rod(link, "Bush sleeve", (0, 0, w), (0, 0, w + 0.165), r * 1.45, m["dark"])
                if j == 2:
                    for w in (0.015, 0.785):
                        for k in range(6):
                            h = w + k * 0.032
                            _rod(
                                link,
                                "Constant velocity joint gaiter",
                                (0, 0, h),
                                (0, 0, h + 0.027),
                                0.051 - 0.002 * k,
                                m["rubber"],
                            )
                else:
                    _rod(
                        root,
                        "Bearing pin",
                        base - V((0.024, 0, 0)),
                        base + V((0.024, 0, 0)),
                        0.027,
                        m["wheel"],
                    )
                links.append((link, base, V((dx, s * (dy - Y), dz))))
            c.corners.append((p, rot, damper, spring, shaft, top, links, a, s))


def _frame(c, u):
    if c.take == "suspension":
        # Begin on the inboard face of the front spring and sweep outward.
        t = 0.5 - 0.5 * cos(pi * u)
        az = radians(12 + 52 * u + 6 * sin(pi * u))
        elev = radians(13 - 10.5 * u)
        target = V((1.17 * (1 - t), 0.49 * (1 - t), 0.573 + 0.044 * t))
        lens = 51 - 6 * t
        dist = 1.76 + 3.72 * t
    else:
        az = radians(43 + 29 * u)
        elev = radians(6.5 - 8.5 * u + 1.25 * sin(pi * u))
        target = V((0.152 - 0.245 * u, -0.070 + 0.123 * u, 0.537 + 0.082 * u))
        lens = 47 - 4 * u
        dist = 5.68 - 0.56 * u - 0.07 * sin(pi * u)
    eye = target + V((cos(az) * cos(elev), sin(az) * cos(elev), sin(elev))) * dist
    c.aim(eye, target, lens=lens)


def update(c, u, f):
    sample = ((f - 1) / 24.0 - c.sample0) * c.hz
    i = max(0, min(len(c.travel) - 2, int(sample)))
    w = sample - i

    def lerp(data):
        return (1.0 - w) * data[i] + w * data[i + 1]

    q, steer, theta = lerp(c.travel), lerp(c.angle), lerp(c.spin)
    # Remove slope and elevation of the stage for the flat studio. Solve
    # body attitude relative to the four contact patches, retaining heave,
    # pitch and roll and keeping the original independent spring travels.
    pitch = (q[0] + q[1] - q[2] - q[3]) / (4 * X)
    roll = (-q[0] + q[1] - q[2] + q[3]) / (4 * Y)
    c.car.location = (0, 0, -float(np.mean(q)))
    c.car.rotation_mode = "XYZ"
    c.car.rotation_euler = (roll, pitch, 0)
    for j, (p, rot, damper, spring, shaft, top, links, a, s) in enumerate(c.corners):
        p.location = (a * X, s * Y, R + q[j])
        p.rotation_euler.z = steer if a > 0 else 0
        rot.rotation_euler.y = float(theta[j] % tau)
        mat = p.rotation_euler.to_matrix()
        base = p.location + mat @ V((0, -s * 0.164, -0.072))
        axis = top - base
        damper.location = base
        damper.rotation_quaternion = axis.to_track_quat("Z", "Y")
        shaft.location.z = axis.length
        spring.scale.z = (axis.length - 0.255) / 0.352
        for link, b, offset in links:
            dv = p.location + mat @ offset - b
            link.location = b
            link.rotation_quaternion = dv.to_track_quat("Z", "Y")
            link.scale.z = dv.length
    _frame(c, u)
