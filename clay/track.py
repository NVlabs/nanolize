"""The measured S1 road in a car-following studio coordinate system."""

import bpy
import numpy as np
from mathutils import Vector, Matrix
from math import sin, cos, pi
from chassis import SOURCE


def _material(c, name, col, grain=False):
    mat = bpy.data.materials.new("Stage | " + name)
    mat.use_nodes = True
    mat.diffuse_color = (*col, 1)
    nt = mat.node_tree
    new = nt.nodes.new
    link = nt.links.new
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*col, 1)
    bs.inputs["Roughness"].default_value = 0.84
    bs.inputs["Specular IOR Level"].default_value = 0.25
    if grain:
        # Shading samples station and offset coordinates on the moving mesh.
        pos = new("ShaderNodeAttribute")
        pos.attribute_name = "route"
        noise = new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.55
        noise.inputs["Detail"].default_value = 4.0
        link(pos.outputs["Vector"], noise.inputs["Vector"])
        tint = new("ShaderNodeMixRGB")
        tint.inputs[1].default_value = (*(v * 0.39 for v in col), 1)
        tint.inputs[2].default_value = (*(v * 1.31 for v in col), 1)
        link(noise.outputs["Fac"], tint.inputs[0])
        # Ground pigment follows the measured pair of tyre paths. Soft bands
        # at the shoulders trace the grade without repetitive transverse lines.
        wash = new("ShaderNodeAttribute")
        wash.attribute_name = "wear"
        patina = new("ShaderNodeMixRGB")
        patina.blend_type = "MULTIPLY"
        patina.inputs[0].default_value = 1.0
        link(tint.outputs[0], patina.inputs[1])
        link(wash.outputs["Color"], patina.inputs[2])
        # Short-range occlusion from the live tyres and undertray. Nothing is
        # projected on the road: a lifting wheel releases its shadow naturally.
        ao = new("ShaderNodeAmbientOcclusion")
        ao.samples = 5
        ao.inputs["Distance"].default_value = 0.255
        link(patina.outputs[0], ao.inputs["Color"])
        link(ao.outputs["Color"], bs.inputs["Base Color"])
        fine = new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 5.2
        fine.inputs["Detail"].default_value = 2.0
        link(pos.outputs["Vector"], fine.inputs["Vector"])
        bump = new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.36
        bump.inputs["Distance"].default_value = 0.0037
        link(fine.outputs["Fac"], bump.inputs["Height"])
        link(bump.outputs[0], bs.inputs["Normal"])
    # Full contrast near the wheels. Blend into the surrounding midnight
    # studio beyond the physical light pool, with no visible end to the strip.
    p = new("ShaderNodeNewGeometry")
    r = new("ShaderNodeVectorMath")
    r.operation = "LENGTH"
    link(p.outputs["Position"], r.inputs[0])
    ramp = new("ShaderNodeMapRange")
    ramp.interpolation_type = "SMOOTHERSTEP"
    ramp.inputs[1].default_value = 3.4
    ramp.inputs[2].default_value = 29.0
    link(r.outputs["Value"], ramp.inputs[0])
    em = new("ShaderNodeEmission")
    bg = c.s.world.node_tree.nodes.get("Background")
    em.inputs[0].default_value = bg.inputs["Color"].default_value
    em.inputs[1].default_value = bg.inputs["Strength"].default_value
    mix = new("ShaderNodeMixShader")
    link(ramp.outputs[0], mix.inputs[0])
    link(bs.outputs[0], mix.inputs[1])
    link(em.outputs[0], mix.inputs[2])
    link(mix.outputs[0], nt.nodes.get("Material Output").inputs[0])
    return mat


def _mesh(root, name, verts, faces, mats, indices):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for mat in mats:
        me.materials.append(mat)
    me.polygons.foreach_set("material_index", np.asarray(indices, dtype=np.int32))
    me.update()
    ob = bpy.data.objects.new("Route | " + name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = root
    return me


def setup(c):
    for ob in list(c.s.objects):
        if ob.name.startswith("Stage | floor"):
            ob.hide_render = True
            ob.hide_viewport = True
    root = bpy.data.objects.new("Route | S1 measured road", None)
    c.s.collection.objects.link(root)
    c.route_root = root
    with np.load(SOURCE) as d:
        c.road_load = d["c_load"]
        car = c.route_car = d["c_car"]
        path = d["c_path"]
        slip = d["c_slip"]
        h = d["c_tyre_z"]
    # Radial travel is measured from the statically loaded tyre in the
    # original dynamics. Move only the carcass and tread, keeping its bead
    # seated on the rim. The unloaded radius is bounded even when airborne.
    c.road_tyres = []
    for k, corner in enumerate(c.corners):
        tyre = next(ob for ob in corner[1].children if "Wet racing radial" in ob.name)
        tyre.shape_key_add(name="Static radius", from_mix=False)
        key = tyre.shape_key_add(name="Radial compliance", from_mix=False)
        key.slider_min = -1.0
        co = np.empty(len(key.data) * 3, np.float32)
        key.data.foreach_get("co", co)
        co = co.reshape(-1, 3)
        radius = np.hypot(co[:, 0], co[:, 2])
        weight = np.clip((radius - 0.229) / 0.081, 0, 1)
        scale = 1 + 0.020 * weight * weight * (3.0 - 2 * weight) / radius
        co[:, 0] *= scale
        co[:, 2] *= scale
        key.data.foreach_set("co", co.ravel())
        static = 1350.0 * 9.81 * (0.55 if k < 2 else 0.45) * 0.5
        c.road_tyres.append((key, static))
    S, off = path.T
    az = car[:, 5] - slip
    # Undo the recorded sprung-body origin offset to recover route centre.
    lx, ly = -np.sin(az), np.cos(az)
    cx = car[:, 0] + 0.48 * (car[:, 4] * np.cos(car[:, 5]) + car[:, 3] * np.sin(car[:, 5])) - lx * off
    cy = car[:, 1] + 0.48 * (car[:, 4] * np.sin(car[:, 5]) - car[:, 3] * np.cos(car[:, 5])) - ly * off
    sf, sl = (481, 570) if c.take == "chassis" else (685, 831)
    ds = 0.085
    st = np.arange(S[sf * 20] - 34, S[sl * 20] + 34, ds)
    c.route_origin = np.array([cx[sf * 20], cy[sf * 20], 0.0])

    def at(arr):
        return np.interp(st, S, arr)

    xy = np.stack((at(cx) - c.route_origin[0], at(cy) - c.route_origin[1]), axis=1)
    normal = np.stack((at(lx), at(ly)), axis=1)
    # Re-sample each actual contact patch at its own station. The paired
    # front and rear traces establish crown height and lateral crossfall.
    heights = []
    offsets = []
    for k in range(4):
        x = 1.2835 if k < 2 else -1.2835
        y = 0.809 if k % 2 == 0 else -0.809
        station = S + x * np.cos(slip) - y * np.sin(slip)
        lateral = off + x * np.sin(slip) + y * np.cos(slip)
        heights.append(np.interp(st, station, h[:, k]))
        offsets.append(np.interp(st, station, lateral))
    zl, zr = (heights[0] + heights[2]) * 0.5, (heights[1] + heights[3]) * 0.5
    dl, dr = (offsets[0] + offsets[2]) * 0.5, (offsets[1] + offsets[3]) * 0.5
    bank = (zl - zr) / np.maximum(dl - dr, 0.8)
    z0 = zl - dl * bank
    # Follow grade on a long enough baseline to leave the crest and the
    # suspension impulse visible. Absolute and relative elevations share datum.
    kernel = np.hanning(65)
    kernel /= kernel.sum()
    c.route_z = np.interp(S, st, np.convolve(z0, kernel, mode="same")) + off * np.interp(
        S, st, np.convolve(bank, kernel, mode="same")
    )
    rng = np.random.default_rng(44517)
    # Non-uniform lateral samples: crown, two compressed wheel paths,
    # feathered broken shoulders, shallow drainage channels, raised banks.
    cols = np.r_[
        np.arange(0.0, 2.101, 0.055),
        2.14,
        2.19,
        2.24,
        2.31,
        2.38,
        2.46,
        2.54,
        2.64,
        2.74,
        2.86,
        2.99,
        3.13,
        3.30,
        3.48,
        3.69,
        4.03,
        4.38,
        4.78,
        5.22,
        5.8,
        6.5,
        7.4,
        8.6,
        10.0,
        12.5,
        16.0,
        21.0,
        28.0,
        38.0,
    ]
    lat = np.r_[-cols[:0:-1], cols]
    nr, nc = len(st), len(lat)
    road = st[:, None]
    sign = np.sign(lat)[None, :]
    ad = abs(lat)[None, :]
    rim = np.clip((ad - 1.65) / 0.75, 0, 1)
    phase = road * 0.74 + sign * 2.7
    dd = lat[None, :] + rim * (
        0.074 * np.sin(phase) + 0.049 * np.sin(road * 2.3 + sign) + 0.018 * np.sin(road * 4.4 - sign * 0.7)
    )
    dd += rim * rng.uniform(-0.019, 0.019, (nr, nc))
    surface = z0[:, None] + dd * bank[:, None] + 0.004
    # Far shoulders use a smoother crossfall than the measured grooves.
    avg = np.convolve(bank, np.ones(31) / 31, mode="same")[:, None]
    surface += (avg - bank[:, None]) * sign * np.maximum(ad - 1.4, 0)
    # Keep a 4 mm contact allowance along both measured wheel paths.
    # A compacted bed meets a slightly raised, irregular crown on both edges.
    dist = np.minimum(abs(dd - dl[:, None]), abs(dd - dr[:, None]))
    edge = dist / (0.169 + 0.016 * np.sin(1.73 * road + dd * 3.3) + 0.008 * np.cos(5 * road))
    rut = np.exp(-(edge**3))
    lip = np.exp(-(((edge - 1.32) / 0.37) ** 2))
    stone = np.sin(road * 4.7 + dd * 13) * np.sin(road * 1.68 + dd)
    crown = 0.0115 + 0.0029 * np.sin(road * 1.95 + dd * 3) + 0.0027 * stone
    groove = (1.0 - rut) * crown + 0.0042 * lip + 0.0009 * stone
    # A broken visual boundary at the hard-packed edge, before the ditch.
    edge_distance = ad - 2.115 - 0.023 * np.sin(road * 2.83 + sign)
    ridge = np.exp(-((edge_distance / 0.084) ** 2))
    groove += ridge * (0.014 + 0.005 * np.sin(road * 3.21 + sign))
    cut = -0.075 * np.exp(-(((ad - 2.63) / 0.218) ** 2))
    relief = np.clip((ad - 2.71) / 1.27, 0, 1)
    relief = relief * relief * (3 - 2 * relief)
    rise = (
        0.218
        + 0.129 * np.sin(road * 0.37 + sign * 2)
        + 0.098 * np.sin(road * 0.83 + sign * 1.1)
        + 0.047 * np.sin(road * 1.51 + dd * 4.1)
    ) * relief
    wave = (
        0.017 * np.sin(road * 3.36 + dd * 6)
        + 0.009 * np.sin(road * 7.63 - dd * 9)
        + 0.012 * rng.standard_normal((nr, nc))
    ) * np.clip((ad - 2.2) / 0.65, 0, 1)
    tail = 0.29 * np.clip((ad - 5.0) / 3, 0, 1) * (0.7 + 0.3 * np.sin(road * 0.21 + dd))
    zz = surface + groove + cut + rise + wave + tail
    pts = np.empty((nr, nc, 3))
    pts[:, :, :2] = xy[:, None, :] + normal[:, None, :] * dd[:, :, None]
    pts[:, :, 2] = zz
    idx = (np.arange(nr - 1)[:, None] * nc + np.arange(nc - 1)[None, :]).ravel()
    flip = rng.random(len(idx)) > 0.5
    face = np.empty((len(idx), 2, 3), dtype=np.int32)
    face[:, 0, 0] = idx
    face[:, 0, 1] = idx + nc
    face[:, 0, 2] = np.where(flip, idx + nc + 1, idx + 1)
    face[:, 1, 0] = np.where(flip, idx, idx + nc)
    face[:, 1, 1] = idx + nc + 1
    face[:, 1, 2] = idx + 1
    palette = [
        ("Cold pressed clay", (0.169, 0.205, 0.223)),
        ("Wheel polish", (0.132, 0.168, 0.188)),
        ("Broken edge", (0.131, 0.16, 0.174)),
        ("Slate gravel", (0.155, 0.18, 0.197)),
        ("Bank", (0.196, 0.223, 0.235)),
        ("Slate", (0.109, 0.142, 0.155)),
        ("Chalk", (0.276, 0.312, 0.33)),
    ]
    mats = [_material(c, name, rgb, i < 5) for i, (name, rgb) in enumerate(palette)]
    mid = abs(0.25 * (dd[1:, 1:] + dd[1:, :-1] + dd[:-1, 1:] + dd[:-1, :-1]))
    mi = np.where(mid < 2.24, 0, np.where(mid < 2.53, 2, np.where(mid < 2.88, 3, 4)))
    me = _mesh(
        root,
        "Measured special stage",
        pts.reshape(-1, 3).tolist(),
        face.reshape(-1, 3).tolist(),
        mats,
        np.repeat(mi.ravel(), 2),
    )
    me.polygons.foreach_set("use_smooth", np.repeat((mid < 2.34).ravel(), 2))
    field = np.zeros((nr, nc, 3), dtype=np.float32)
    field[:, :, 0] = road * 4.15
    field[:, :, 1] = dd * 6.0
    field[:, :, 2] = zz * 2
    me.attributes.new("route", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", field.ravel())
    # Local grade changes remain visible under the broad studio softboxes.
    # Use a bounded directional tint based on the actual mesh's slope.
    slope = np.gradient(zz, ds, axis=0)
    slope = np.clip(slope, -0.088, 0.088)
    pigment = (1.0 - 0.34 * rut + 0.135 * lip + 0.27 * ridge) * (1.0 + 2.65 * slope)
    pigment *= 1.0 - 0.16 * np.exp(-(((ad - 2.58) / 0.173) ** 2))
    shades = np.stack([pigment * (1.0 - 0.065 * rut), pigment, pigment * (1.0 + 0.048 * rut)], axis=-1)
    me.attributes.new("wear", "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", np.asarray(shades, np.float32).ravel()
    )

    def root_point(i, j):
        # A barycentric point inside the actual rendered triangle. Free xy
        # jitter at a fixed height leaves pebbles suspended over steep banks.
        q = face[i * (nc - 1) + j, int(rng.integers(2))]
        return rng.dirichlet([1.5, 1.5, 1.5]) @ pts.reshape(-1, 3)[q]

    v = []
    faces = []
    ids = []

    def tri(a, b, d, material):
        faces.append((a, b, d))
        ids.append(material)

    for side in (-1, 1):
        # Small outcrops cast their own contact shadows. Clustered scatter
        # leaves long clear stretches in between the erosion channels.
        for i in range(2, nr - 2):
            if rng.random() > 0.27:
                continue
            d = rng.uniform(2.26, 4.4)
            for _ in range(rng.integers(1, 5)):
                j = np.argmin(abs(lat - side * (d + rng.uniform(-0.16, 0.16))))
                p = root_point(i, j)
                sr = rng.uniform(0.019, 0.071) * (1.24 if d > 2.85 else 0.69)
                z = sr * rng.uniform(0.5, 1.22)
                k = len(v)
                mat = 5 if rng.random() < 0.65 else 6
                angle = rng.random() * pi
                for n in range(6):
                    ang = angle + n * pi / 3
                    r = sr * rng.uniform(0.68, 1.26)
                    v.append((p[0] + r * cos(ang), p[1] + 0.77 * r * sin(ang), p[2] - z * 0.55))
                v.append((p[0] + 0.28 * sr, p[1], p[2] + z * 0.66))
                v.append((p[0] - 0.34 * sr, p[1], p[2] + z * 0.77))
                for n in range(6):
                    tri(k + n, k + (n + 1) % 6, k + (6 if n < 3 else 7), mat)
                tri(k, k + 6, k + 7, mat)
                tri(k + 3, k + 7, k + 6, mat)
        for i in range(2, nr - 2, 2):
            if rng.random() > 0.35:
                continue
            j = np.argmin(abs(lat - side * rng.uniform(2.78, 4.86)))
            for _ in range(rng.integers(5, 11)):
                k = len(v)
                t = rng.random() * pi * 2
                hgt = rng.uniform(0.035, 0.137)
                x, y, z = root_point(i, j)
                z -= 0.014
                v.extend(
                    [
                        (x - 0.009 * cos(t), y - 0.009 * sin(t), z),
                        (x + 0.009 * cos(t), y + 0.009 * sin(t), z),
                        (x - 0.026 + hgt * sin(t) * 0.36, y + hgt * cos(t) * 0.48, z + hgt),
                    ]
                )
                tri(k, k + 1, k + 2, 5 if rng.random() < 0.64 else 6)
    _mesh(root, "Shoulder scree and rushes", v, faces, mats, ids)


def update(c, u, f):
    j = ((f - 1) / 24.0 - c.sample0) * c.hz
    i = max(0, min(int(j), len(c.route_car) - 2))
    w = j - i
    car = (1 - w) * c.route_car[i] + w * c.route_car[i + 1]
    datum = (1 - w) * c.route_z[i] + w * c.route_z[i + 1]
    loads = (1 - w) * c.road_load[i] + w * c.road_load[i + 1]
    for load, (key, static) in zip(loads, c.road_tyres):
        key.value = max(-0.81, min(0.88, float(static - load) / (225000.0 * 0.020)))
    x, y, z, roll, pitch, yaw = car
    c.car.location = (0, 0, z - datum)
    c.car.rotation_mode = "XYZ"
    c.car.rotation_euler = (roll, pitch, 0.0)
    c.route_root.matrix_world = Matrix.Rotation(-yaw, 4, "Z") @ Matrix.Translation(
        Vector(c.route_origin) - Vector((x, y, datum))
    )
