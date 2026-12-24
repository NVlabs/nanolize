"""Shared scene units, camera mounts, simulation controls and weather."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import numpy as np
import course
import settings
import world as W

SHOTS = {"S1": 960}
S_SPLIT = W.S_SPLIT
PACKAGES = ("ROADA", "ROADB", "VERGEL", "VERGER", "TREES", "FOREST", "FURNI", "SHELL", "DASH", "WHEEL", "DRIVER", "GLASS",
            "RAIN", "LIFE")
CAM_LENS_MM = 16.0
CAM_ROT = (math.pi / 2 + W.CAM_PITCH, 0.0, -math.pi / 2 + W.CAM_YAW)      # CAM_S1 on RIG_mount: looks along the car's +X

_C = None


def course_of():
    """The one ground of the film (kit/course.py), loaded once."""
    global _C
    if _C is None:
        p = os.path.join(HERE, "course.json")
        _C = course.load(p) if os.path.isfile(p) else course.Course(W.COURSE)
    return _C


def wet():
    """True in the film (weather = rain); False for the dry variant. The one switch: settings.get('weather')."""
    return settings.get('weather', 'rain') == 'rain'


def car_rest(s=None):
    """The 4x4 pose of the car frame standing on the route at s (default: where the film begins)."""
    C = course_of()
    a = C.at(W.S_START if s is None else s)
    t, l = Vector(np.asarray(a.tan, float).tolist()), Vector(np.asarray(a.left, float).tolist())
    u = t.cross(l).normalized()
    l = u.cross(t).normalized()
    m = Matrix((t, l, u)).transposed().to_4x4()
    m.translation = Vector(np.asarray(a.pos, float).tolist())
    return m


def _coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in (parent or bpy.context.scene.collection).children:
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def _mat(name, rgb, rough=0.7, emit=0.0):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = rough
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1.0)
            b.inputs["Emission Strength"].default_value = emit
    return m


def _empty(name, coll, parent=None, loc=(0, 0, 0), matrix=None, size=0.05):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = size
    o.rotation_mode = 'XYZ'
    coll.objects.link(o)
    if parent is not None:
        o.parent = parent
    if matrix is not None:
        o.matrix_local = matrix
    else:
        o.location = loc
    return o


def _mesh(name, verts, faces, coll, mat, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    me.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def _box(name, size, loc, coll, mat, parent=None, rot=(0, 0, 0)):
    x, y, z = (s / 2 for s in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = _mesh(name, v, f, coll, mat, parent)
    o.location = loc
    o.rotation_euler = rot
    return o


def _ball(name, size, coll, mat, parent=None, nu=24, nv=12):
    """a rounded stand-in (a helmet seen from 20 cm must not be a box: its flat side reads as a wall)"""
    V = [(0.0, 0.0, 0.5 * size[2])]
    for i in range(1, nv):
        th = math.pi * i / nv
        for k in range(nu):
            ph = 2 * math.pi * k / nu
            V.append((0.5 * size[0] * math.sin(th) * math.cos(ph), 0.5 * size[1] * math.sin(th) * math.sin(ph), 0.5 * size[2] * math.cos(th)))
    V.append((0.0, 0.0, -0.5 * size[2]))
    F = [(0, 1 + k, 1 + (k + 1) % nu) for k in range(nu)]
    for i in range(nv - 2):
        for k in range(nu):
            p, q = 1 + i * nu + k, 1 + i * nu + (k + 1) % nu
            F.append((p, p + nu, q + nu, q))
    last = len(V) - 1
    F += [(last, 1 + (nv - 2) * nu + (k + 1) % nu, 1 + (nv - 2) * nu + k) for k in range(nu)]
    _mesh(name, V, F, coll, mat, parent)
    o = bpy.data.objects[name]
    for f in o.data.polygons:
        f.use_smooth = True
    return o


def _bar(name, a, b, r, coll, mat, parent=None):
    """A square bar from a to b (a tube, a pillar, an arm)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = _box(name, (r * 2, r * 2, d.length), (a + b) / 2, coll, mat, parent)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    return o


def _ribbon(name, C, s, ds_cols, coll, mat, zoff=0.0):
    """A strip of ground along the route: rows at s, columns at the offsets d (left positive), on the ground."""
    a = C.at(s)
    pos, left = np.asarray(a.pos, float), np.asarray(a.left, float)
    cols = []
    for d in ds_cols:
        xy = pos[:, :2] + left[:, :2] * d
        z = np.asarray(C.height(xy), float)
        z = np.where(np.isfinite(z), z, pos[:, 2]) + zoff
        cols.append(np.column_stack([xy, z]))
    n, k = len(s), len(ds_cols)
    verts = np.stack(cols, 1).reshape(-1, 3)
    faces = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(n - 1) for j in range(k - 1)]
    return _mesh(name, verts, faces, coll, mat)


def _trees(name, C, coll, mat_dark, mat_light, seed=11):
    """Stand-in trees along the rooms of world.ROOMS: cones, dense and tall where the room says dark."""
    rng = np.random.default_rng(seed)
    out = {0: ([], []), 1: ([], [])}
    for s0, s1, left, right in W.ROOMS:
        for side, words in ((1.0, left), (-1.0, right)):
            w = words.lower()
            if any(k in w for k in ("dark", "tall", "tunnel", "wall", "plantation")):
                dens, h0, h1, d0, kind = 1.0, 14.0, 24.0, 3.6, 0
            elif any(k in w for k in ("birch", "bush", "mixed", "broadlea", "alder")):
                dens, h0, h1, d0, kind = 0.55, 6.0, 14.0, 4.0, 1
            else:
                dens, h0, h1, d0, kind = 0.12, 2.0, 7.0, 7.0, 0
            n = int((s1 - s0) * dens * 0.9)
            ss = rng.uniform(s0, min(s1, C.length - 2), n)
            dd = side * (W.ROAD_WIDTH / 2 + d0 + rng.uniform(0, 1, n) ** 1.5 * 38.0)
            hh = rng.uniform(h0, h1, n)
            a = C.at(ss)
            xy = np.asarray(a.pos, float)[:, :2] + np.asarray(a.left, float)[:, :2] * dd[:, None]
            z = np.asarray(C.height(xy), float)
            z = np.where(np.isfinite(z), z, np.asarray(a.pos, float)[:, 2])
            near = np.abs(np.nan_to_num(np.asarray(C.locate(xy)[1], float), nan=99.0))      # inside a bend: not on the road's other arm
            V, F = out[kind]
            for (x, y), zz, h, dn in zip(xy, z, hh, near):
                if dn < W.ROAD_WIDTH / 2 + 2.5:
                    continue
                r, b = h * (0.09 if kind == 0 else 0.17), len(V)
                V += [(x + r * math.cos(k * math.pi / 3), y + r * math.sin(k * math.pi / 3), zz + h * 0.12) for k in range(6)] + [(x, y, zz + h)]
                F += [(b + k, b + (k + 1) % 6, b + 6) for k in range(6)]
                t = len(V)
                V += [(x - .12, y - .12, zz - .3), (x + .12, y - .12, zz - .3), (x + .12, y + .12, zz - .3), (x - .12, y + .12, zz - .3),
                      (x - .12, y - .12, zz + h * .3), (x + .12, y - .12, zz + h * .3), (x + .12, y + .12, zz + h * .3), (x - .12, y + .12, zz + h * .3)]
                F += [(t, t + 1, t + 5, t + 4), (t + 1, t + 2, t + 6, t + 5), (t + 2, t + 3, t + 7, t + 6), (t + 3, t, t + 4, t + 7)]
    for kind, m in ((0, mat_dark), (1, mat_light)):
        V, F = out[kind]
        if V:
            _mesh("%s_%d" % (name, kind), V, F, coll, m)


def build_base():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    C = course_of()
    rain = wet()
    # ---- render ---------------------------------------------------------------------------------------------
    r = sc.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
    r.fps = W.FPS
    sc.frame_start, sc.frame_end = 1, W.FRAMES
    sc.cycles.samples = 128
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 8
    r.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'None'
    sc.unit_settings.system = 'METRIC'
    sc["weather"] = 'rain' if rain else 'dry'

    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.62, 0.68, 0.74, 1.0) if rain else (0.80, 0.82, 0.84, 1.0)
    bg.inputs[1].default_value = 1.4 if rain else 2.2
    # ---- the rig ------------------------------------------------------------------------------------------------
    rig = _coll("RIG")
    car = _empty("RIG_car", rig, matrix=car_rest(), size=1.0)
    mount = _empty("RIG_mount", rig, car, W.CAM_POS)
    _empty("RIG_head", rig, car, W.HELMET_C, size=0.14)
    z = Vector(W.WHEEL_AXIS).normalized()
    x = Vector((0, -1, 0))
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(W.WHEEL_C)
    col = _empty("RIG_column", rig, car, matrix=m)
    steer = _empty("RIG_steer", rig, col, size=W.WHEEL_R)
    lever = _empty("RIG_lever", rig, car, W.LEVER_PIVOT)
    z, y = Vector(W.GLASS_NORMAL).normalized(), Vector(W.GLASS_UP).normalized()
    x = y.cross(z).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(W.WIPER_PIVOT)
    wax = _empty("RIG_wiper_axis", rig, car, matrix=m)
    wiper = _empty("RIG_wiper", rig, wax, size=0.3)
    park = _empty("RIG_wiper_park", rig, wax)
    park.rotation_euler = (0.0, 0.0, W.WIPER_HALF + 0.12)
    strap = _empty("RIG_strap", rig, car, W.STRAP_PIVOT)
    cable = _empty("RIG_cable", rig, car, W.CABLE_PIVOT)
    disp = _empty("RIG_display", rig, car, W.DISPLAY_C)
    disp["gear"] = float(W.GEAR_START)
    disp["revs"] = 4500.0
    # ---- the camera: rides RIG_mount, no keys of its own ---------------------------------------------------------
    cd = bpy.data.cameras.new("CAM_S1")
    cd.lens, cd.sensor_width, cd.clip_start, cd.clip_end = CAM_LENS_MM, 36.0, 0.02, 4000.0
    cam = bpy.data.objects.new("CAM_S1", cd)
    rig.objects.link(cam)
    cam.parent = mount
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = CAM_ROT
    sc.camera = cam
    # ---- the blockout --------------------------------------------------------------------------------------------
    P = {k: _coll("PROXY_" + k) for k in PACKAGES}
    asph = _mat("BASE_asphalt", (0.05, 0.055, 0.06), 0.25 if rain else 0.8)
    grass = _mat("BASE_grass", (0.10, 0.16, 0.05), 0.9)
    land = _mat("BASE_land", (0.07, 0.10, 0.05), 0.95)
    dark = _mat("BASE_spruce", (0.02, 0.05, 0.03), 0.9)
    light = _mat("BASE_birch", (0.12, 0.115, 0.05), 0.9)   # dull olive-brown (birch, bracken): not the most saturated thing in the frame
    hill = _mat("BASE_hill", (0.20, 0.26, 0.28), 1.0)
    black = _mat("BASE_cabin", (0.015, 0.015, 0.017), 0.6)
    grey = _mat("BASE_metal", (0.25, 0.25, 0.26), 0.5)
    cage = _mat("BASE_cage", (0.03, 0.03, 0.033), 0.4)   # satin black tubes, as the SHELL brief says: a dark frame round the glass
    white = _mat("BASE_white", (0.8, 0.8, 0.78), 0.6)
    red = _mat("BASE_red", (0.6, 0.03, 0.02), 0.6)
    suit = _mat("BASE_suit", (0.03, 0.03, 0.035), 0.8)
    hw = W.ROAD_WIDTH / 2
    for pid, s0, s1 in (("ROADA", 0.0, S_SPLIT), ("ROADB", S_SPLIT, C.length - 1.0)):
        _ribbon("PROXY_%s_road" % pid, C, np.arange(s0, s1 + 1.0, 2.0), [hw, hw / 2, 0.0, -hw / 2, -hw], P[pid], asph, zoff=0.01)
    s = np.arange(0.0, C.length - 1.0, 3.0)
    _ribbon("PROXY_VERGEL_strip", C, s, [hw + W.VERGE_REACH, hw + 4.0, hw + 2.4, hw + 1.2, hw], P["VERGEL"], grass)
    _ribbon("PROXY_VERGER_strip", C, s, [-hw, -hw - 1.0, -hw - 2.5, -hw - 4.0, -hw - W.VERGE_REACH], P["VERGER"], grass)
    s = np.arange(0.0, C.length - 1.0, 10.0)
    _ribbon("PROXY_TREES_floor_L", C, s, [hw + W.NEAR_REACH, hw + 25.0, hw + W.VERGE_REACH], P["TREES"], land)
    _ribbon("PROXY_TREES_floor_R", C, s, [-hw - W.VERGE_REACH, -hw - 25.0, -hw - W.NEAR_REACH], P["TREES"], land)
    _ribbon("PROXY_FOREST_land_L", C, s, [hw + 420.0, hw + 220.0, hw + 110.0, hw + W.NEAR_REACH], P["FOREST"], land)
    _ribbon("PROXY_FOREST_land_R", C, s, [-hw - W.NEAR_REACH, -hw - 110.0, -hw - 220.0, -hw - 420.0], P["FOREST"], land)
    _trees("PROXY_TREES_stand", C, P["TREES"], dark, light)
    a0 = C.at(W.S_START)
    p0, t0, l0 = (np.asarray(v, float) for v in (a0.pos, a0.tan, a0.left))
    for k, (f, sd, hgt) in enumerate(((900.0, 500.0, 150.0), (1300.0, -300.0, 110.0), (700.0, 900.0, 190.0), (1500.0, 300.0, 230.0))):
        c = p0 + t0 * f + l0 * sd                                              # the far hills, in mist
        _box("PROXY_FOREST_hill_%d" % k, (700.0, 500.0, hgt), (c[0], c[1], p0[2] + hgt / 2 - 20), P["FOREST"], hill, rot=(0, 0, 0.5 * k))
    for name, ms, md, pk in W.MARKS:                                           # roadside furniture at its marks
        if pk != "FURNI":
            continue
        M = Matrix(np.asarray(C.frame(ms, md), float).tolist())
        if "block" in name:
            o = _box("PROXY_FURNI_" + name, (1.0, 0.5, 0.7), (0, 0, 0.35), P["FURNI"], white)
        elif "post" in name or "sign" in name or "board" in name:
            o = _box("PROXY_FURNI_" + name, (0.08, 0.08, 1.1), (0, 0, 0.55), P["FURNI"], red)
        elif "junction" in name or "gate" in name:
            o = _box("PROXY_FURNI_" + name, (0.06, 7.0, 0.08), (0, 0, 0.9), P["FURNI"], red)
        elif "log" in name:
            o = _box("PROXY_FURNI_" + name, (8.0, 2.4, 1.6), (0, 0, 0.8), P["FURNI"], light)
        elif "culvert" in name:
            o = _box("PROXY_FURNI_" + name, (6.0, 0.4, 0.8), (0, 2.6, 0.4), P["FURNI"], grey)
        else:
            o = _box("PROXY_FURNI_" + name, (30.0, 0.05, 1.1), (0, 0, 0.55), P["FURNI"], grey)
        o.matrix_world = M @ o.matrix_world
    # the cabin, in the car frame (children of the rig)
    gb, gt, (wb, wt) = W.GLASS_BASE, W.GLASS_TOP, W.GLASS_HALF_W
    sh = P["SHELL"]
    _box("PROXY_SHELL_floor", (2.6, 2 * W.CABIN_HALF_W, 0.04), (-0.3, 0, W.FLOOR_Z - 0.02), sh, black, car)
    _box("PROXY_SHELL_roof", (2.0, 2 * W.CABIN_HALF_W, 0.04), (gt[0] - 1.0, 0, W.ROOF_Z + 0.02), sh, black, car)
    _box("PROXY_SHELL_header", (0.10, 2 * wt + 0.1, 0.07), (gt[0] - 0.03, 0, gt[1] + 0.03), sh, black, car)
    for sgn, nm in ((1, "L"), (-1, "R")):
        _bar("PROXY_SHELL_pillar_" + nm, (gb[0], sgn * (wb + 0.04), gb[1]), (gt[0], sgn * (wt + 0.04), gt[1]), 0.045, sh, black, car)
        _bar("PROXY_SHELL_cage_a_" + nm, (gb[0] - 0.12, sgn * (wb - 0.03), W.FLOOR_Z), (gt[0] - 0.08, sgn * (wt - 0.02), gt[1] + 0.01), W.CAGE_TUBE_R, sh, cage, car)
        _box("PROXY_SHELL_door_" + nm, (1.6, 0.05, 0.75), (-0.1, sgn * (W.CABIN_HALF_W + 0.03), 0.55), sh, black, car)
        _bar("PROXY_SHELL_hoop_" + nm, (W.CAGE_MAIN_HOOP_X, sgn * 0.66, W.FLOOR_Z), (W.CAGE_MAIN_HOOP_X, sgn * 0.58, W.ROOF_Z - 0.03), W.CAGE_TUBE_R, sh, cage, car)
    _box("PROXY_SHELL_seat", (0.14, 0.52, 0.80), (W.SEAT_H[0] - 0.20, W.SEAT_H[1], 0.72), sh, black, car, rot=(0, -0.3, 0))
    _box("PROXY_SHELL_bonnet", (1.0, 1.5, 0.04), (gb[0] + 0.55, 0, gb[1] - 0.08), sh, _mat("BASE_bonnet", (0.035, 0.037, 0.04), 0.5), car, rot=(0, 0.08, 0))   # matt anti-glare black: the road, not the bonnet, is the bright thing
    _box("PROXY_SHELL_tunnel", (1.6, 2 * W.TUNNEL_HALF_W, W.TUNNEL_TOP_Z - W.FLOOR_Z), (0.0, 0, (W.TUNNEL_TOP_Z + W.FLOOR_Z) / 2), sh, black, car)
    da = P["DASH"]
    (dx0, dz0), (dx1, dz1) = W.DASH_TOP
    _box("PROXY_DASH_top", (dx0 - dx1, 2 * wb, 0.05), ((dx0 + dx1) / 2, 0, (dz0 + dz1) / 2 - 0.025), da, black, car, rot=(0, -math.atan2(dz0 - dz1, dx0 - dx1), 0))
    _box("PROXY_DASH_face", (0.06, 2 * wb, dz1 - W.DASH_FACE_Z), (dx1 + 0.02, 0, (dz1 + W.DASH_FACE_Z) / 2), da, black, car)
    _box("PROXY_DASH_panel", (0.03, 0.20, 0.16), (W.PANEL_C[0] - 0.03, W.PANEL_C[1], W.PANEL_C[2]), da, grey, car)
    _box("PROXY_DASH_display", (0.02, 0.13, 0.08), (0, 0, 0), da, _mat("BASE_EMIT_display", (0.5, 0.8, 1.0), 0.5, 0.35), disp, rot=(0, -0.35, 0))
    wh = P["WHEEL"]
    n = 24
    V = [(W.WHEEL_R * math.cos(2 * math.pi * k / n) + dx, W.WHEEL_R * math.sin(2 * math.pi * k / n) + dy, dz)
         for k in range(n) for dx, dy, dz in ((0.016, 0, 0), (0, 0, 0.016), (-0.016, 0, 0), (0, 0, -0.016))]
    V = [((W.WHEEL_R + (0.016 if j == 0 else -0.016 if j == 2 else 0)) * math.cos(2 * math.pi * k / n),
          (W.WHEEL_R + (0.016 if j == 0 else -0.016 if j == 2 else 0)) * math.sin(2 * math.pi * k / n),
          0.016 if j == 1 else -0.016 if j == 3 else 0.0) for k in range(n) for j in range(4)]
    F = [(k * 4 + j, ((k + 1) % n) * 4 + j, ((k + 1) % n) * 4 + (j + 1) % 4, k * 4 + (j + 1) % 4) for k in range(n) for j in range(4)]
    _mesh("PROXY_WHEEL_rim", V, F, wh, suit, steer)
    _box("PROXY_WHEEL_spokes", (2 * W.WHEEL_R, 0.05, 0.01), (0, 0, 0), wh, grey, steer)
    _box("PROXY_WHEEL_mark", (0.02, 0.03, 0.036), (0, W.WHEEL_R, 0), wh, _mat("BASE_yellow", (0.8, 0.6, 0.02)), steer)
    _bar("PROXY_WHEEL_column", (0.02, 0.02, -0.02), (0, 0, -0.45), 0.025, wh, grey, col)
    lk = Vector(W.LEVER_KNOB) - Vector(W.LEVER_PIVOT)
    _bar("PROXY_WHEEL_lever", (0, 0, 0), lk, 0.008, wh, grey, lever)
    _box("PROXY_WHEEL_knob", (0.045, 0.045, 0.045), lk, wh, black, lever)
    dr = P["DRIVER"]
    _ball("PROXY_DRIVER_helmet", (0.27, 0.24, 0.26), dr, _mat("BASE_helmet", (0.16, 0.16, 0.17), 0.15), bpy.data.objects["RIG_head"])
    _box("PROXY_DRIVER_torso", (0.24, 0.44, 0.50), (W.SEAT_H[0] - 0.02, W.SEAT_H[1], 0.62), dr, suit, car, rot=(0, -0.25, 0))
    for sgn, nm in ((1, "L"), (-1, "R")):
        sho = (W.SEAT_H[0] - 0.02, W.SEAT_H[1] + sgn * 0.21, W.SHOULDER_Z)
        elb = (W.SEAT_H[0] + 0.20, W.SEAT_H[1] + sgn * 0.27, 0.62)
        hand = (W.WHEEL_C[0] - 0.02, W.WHEEL_C[1] + sgn * W.WHEEL_R, W.WHEEL_C[2])
        _bar("PROXY_DRIVER_upper_" + nm, sho, elb, 0.05, dr, suit, car)
        _bar("PROXY_DRIVER_fore_" + nm, elb, hand, 0.04, dr, suit, car)
        _box("PROXY_DRIVER_glove_" + nm, (0.09, 0.07, 0.10), hand, dr, grey, car)
    gl = P["GLASS"]
    _bar("PROXY_GLASS_wiper", (0, 0.02, 0.012), (0, W.WIPER_ARM + W.WIPER_BLADE / 2, 0.012), 0.012, gl, black, wiper if rain else park)
    _bar("PROXY_GLASS_scuttle", (gb[0] + 0.02, -wb, gb[1]), (gb[0] + 0.02, wb, gb[1]), 0.02, gl, black, car)
    _bar("PROXY_LIFE_strap", (0, 0, 0), (0, 0, -W.STRAP_LEN), 0.008, P["LIFE"], grey, strap)
    _bar("PROXY_LIFE_cable", (0, 0, 0), (0, 0, -W.CABLE_LEN), 0.005, P["LIFE"], grey, cable)
    _empty("PROXY_RAIN_anchor", P["RAIN"], car, (2.0, 0, 1.0))
    return sc


def setup_shot(shot_id):
    sc = bpy.context.scene
    sid = str(shot_id).upper()
    sc.camera = bpy.data.objects["CAM_" + sid]
    sc.frame_start, sc.frame_end = 1, SHOTS[sid]
    sc.frame_set(1)
    return sc.camera
