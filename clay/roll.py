"""A narrow roll of gathered water and detached splinters for the original S1 blade."""

import bpy
import numpy as np

from paths import CHANNELS as SOURCE

PX, PY, PZ = -0.06, -0.01707044, 0.02517141
N, M = 184, 16


def _material():
    m = bpy.data.materials.new("Ford | reflected strip on gathered water")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Metallic"].default_value = 0.27
    p.inputs["IOR"].default_value = 1.333
    p.inputs["Roughness"].default_value = 0.105
    p.inputs["Coat Weight"].default_value = 0.64
    p.inputs["Coat Roughness"].default_value = 0.063
    p.inputs["Transmission Weight"].default_value = 0.27
    face = nt.nodes.new("ShaderNodeLayerWeight")
    face.inputs["Blend"].default_value = 0.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.016, 0.092, 0.127, 1)
    ramp.color_ramp.elements[1].color = (0.75, 0.965, 1, 1)
    ramp.color_ramp.elements.new(0.46).color = (0.132, 0.52, 0.648, 1)
    nt.links.new(face.outputs["Facing"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], p.inputs["Base Color"])
    return m


def _mesh(parent, name, points, faces, mat):
    me = bpy.data.meshes.new("Ford | " + name)
    me.from_pydata(points.tolist(), [], faces)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), np.bool_))
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    ob.visible_shadow = False
    return ob


def _rings(n, m, axis):
    faces = []
    for i in range(n - 1):
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            faces.append((a, b, b + m, a + m) if axis == "Z" else (a, a + m, b + m, b))
    lo, hi = tuple(range(m)), tuple(range((n - 1) * m, n * m))
    faces.extend([lo[::-1], hi] if axis == "Z" else [lo, hi[::-1]])
    return faces


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def setup(c):
    with np.load(SOURCE) as d:
        rate = float(d["rate"].item())
        q = d["c_wiper"]
        t = np.arange(len(q)) / rate + float(d["t0"].item())
        w = np.gradient(q) * rate
        wash = d["c_wash"]
    c.roll_signal = t, q, w, wash
    mat = _material()
    c.roll_edge = _mesh(c.obj["RIG_wiper"], "meniscus", np.zeros((N * M, 3)), _rings(N, M, "Y"), mat)
    # Droplets use the glass frame, independent of the moving blade after launch.
    a = np.arange(10) * 2 * np.pi / 10
    b = np.linspace(-1.51, 1.51, 8)[:, None]
    unit = np.stack((np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b) + 0 * a), axis=-1).reshape(-1, 3)
    rng = np.random.default_rng(4721)
    shot = (t > 23.3) & (t < 26.6)
    starts = np.where(shot & (rng.random(len(t)) < (0.035 + 0.30 * wash) * _smooth(abs(w) / 2.0)))[0]
    starts = np.repeat(starts, rng.integers(1, 4, len(starts)))
    t0 = t[starts] + rng.uniform(0, 0.0015, len(starts))
    q0 = np.interp(t0, t, q)
    w0 = np.interp(t0, t, w)
    si, co = np.sin(q0), np.cos(q0)
    count = len(t0)
    r = rng.uniform(0.579, 0.601, count)
    dx = -np.sign(w0) * rng.uniform(0.006, 0.013, count)
    x0 = PX + dx * co - r * si
    y0 = PY + dx * si + r * co
    tang = r * w0 * rng.uniform(0.69, 1.06, count) + rng.normal(0, 0.093, count)
    radial = rng.uniform(0.15, 0.61, count)
    vx = -co * tang - si * radial
    vy = -si * tang + co * radial
    lift = rng.uniform(0.093, 0.44, count)
    rad = rng.uniform(0.00055, 0.00265, count) * (1 + 0.44 * np.interp(t0, t, wash))
    c.roll_launch = (
        t0,
        x0,
        y0,
        vx,
        vy,
        lift,
        rad,
        rng.uniform(6.0, 11.0, count),
        rng.uniform(0.078, 0.165, count),
    )
    c.roll_unit = unit
    c.roll_count = max([1] + [int(np.sum((t0 <= v) & (t0 > v - 0.17))) for v in t0])
    faces = _rings(8, 10, "Z")
    faces = [tuple(i * len(unit) + j for j in face) for i in range(c.roll_count) for face in faces]
    c.roll_tip = _mesh(
        c.obj["GLASS_pane"], "shed tip spray", np.zeros((c.roll_count * len(unit), 3)), faces, mat
    )


def _write(ob, pts):
    ob.data.vertices.foreach_set("co", np.ascontiguousarray(pts, np.float32).ravel())
    ob.data.update()


def update(c, u, f):
    now = (float(f) - 1.0) / 24.0
    clock, q, w, load = c.roll_signal
    angle, omega, wet = [np.interp(now, clock, x) for x in (q, w, load)]
    direction = -np.sign(omega)
    gain = _smooth(abs(omega) / 1.35) * (0.28 + 0.72 * _smooth((angle * np.sign(omega) + 1.257) / 1.88))
    y = np.linspace(0.171, 0.600, N)[:, None]
    a = np.arange(M) * 2 * np.pi / M
    # Wave packets move towards the tip, with an interruption at the rubber nick.
    d = y - 0.115 * (now - 24.41)
    height = 0.98 + 0.22 * np.sin(93 * d) + 0.17 * np.sin(176 * d + 1.2) + 0.11 * np.sin(346 * d - 2.8)
    height *= 0.69 + 0.44 * _smooth((y - 0.17) / 0.41)
    height *= 0.06 + 0.94 * _smooth((y - 0.171) / 0.014) * _smooth((0.6 - y) / 0.007)
    height *= 1.0 - 0.73 * np.exp(-(((y - 0.452) / 0.0042) ** 2))
    width = (0.0026 + 0.0061 * wet) * gain * height
    x = direction * (0.0037 + 0.80 * width) + width * 0.76 * np.cos(a)
    xp = PX + x * np.cos(angle) - y * np.sin(angle)
    bow = -0.006 * (np.abs(xp) / 0.71) ** 3
    z = -PZ + bow + 0.00045 + width * (0.51 + 0.49 * np.sin(a))
    pts = np.stack((x, y + width * 0.09 * np.cos(2 * a + 83 * y), z), axis=-1)
    c.roll_edge.hide_render = bool(gain < 0.023)
    _write(c.roll_edge, pts)

    t0, x0, y0, vx, vy, vz, r, drag, life = c.roll_launch
    age = now - t0
    live = (age >= 0) & (age < life)
    out = np.zeros((c.roll_count, len(c.roll_unit), 3))
    if np.any(live):
        dt = age[live]
        k = drag[live]
        e = np.exp(-k * dt)
        travel = (1 - e) / k
        # The moving glass catches the cast water. Air drag slows tangential
        # flight and the residue breaks up as a shallow bead on the pane.
        x = x0[live] + vx[live] * travel
        y = y0[live] + vy[live] * travel + 0.32 * (dt - travel)
        z = np.maximum(0.0, vz[live] * dt - 5.6 * dt**2)
        radius = (
            r[live]
            * _smooth((life[live] - dt) / 0.036)
            * _smooth((0.607 - 0.139 * y - abs(x) + 0.085) / 0.034)
        )
        radius *= _smooth((0.759 - y) / 0.035) * _smooth((y - 0.056) / 0.025)
        angle = np.arctan2(vy[live], vx[live])
        si, co = np.sin(angle)[:, None], np.cos(angle)[:, None]
        a, b, h = c.roll_unit.T
        streak = (1.0 + 1.48 * e)[:, None] * a
        out[: len(dt), :, 0] = x[:, None] + radius[:, None] * (streak * co - b * si)
        out[: len(dt), :, 1] = y[:, None] + radius[:, None] * (streak * si + b * co)
        out[: len(dt), :, 2] = (-0.006 * (abs(x) / 0.71) ** 3 + 0.00048 + z)[:, None] + radius[:, None] * (
            1.0 + h
        ) * (0.55 + 0.39 * _smooth(z / 0.004))[:, None]
    c.roll_tip.hide_render = not bool(np.any(live))
    _write(c.roll_tip, out)
