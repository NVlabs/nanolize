# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The figure in Blender: a suit with seams, quilting and folds, gloves or mittens, a helmet (open or with a
visor), a cap or a hood, a harness with its buckle, a yoke under its straps, the places where labels go, the
bones under them, and the keys that move it. Everything is made by code from `body.Body`.

    fig = build.figure("OP_worker", collection=package_collection, stature=1.78, seed=4, head="helmet", hands="gloves")
    fig.root                      the armature object: its frame is the seat's frame; place or parent it
    fig.parts                     {"suit", "glove.R", "glove.L", "head", "helmet" | "cap", "harness", "yoke",
                                  "strap.0" ..}: mesh objects (the last two only with yoke=True and strap=f)
    fig.patches                   {"collar_back", "back", "arm_R", ...}: small grids with a UV map, for labels
    fig.materials, fig.dress(slot, material)      the material slots by name, and how to replace one
    fig.cost()                    triangles as rendered, seconds of building, memory: printed and returned
    fig.press("R", rim_object)    the glove gives where it lies on a mesh of the scene, and swells beside it
    fig.bake(motion, fps=24, first_frame=1, frames_before=0, every=1)       plain keys at the data's rate
    fig.carry(rim_object, ring)   key a thing of the scene with the poses of the target the hands hold
    fig.readback()                the largest difference between the keys in the file and the series
    fig.check(motion, meshes={ring: rim_object})   gap and penetration of the gloves, measured on the scene's own meshes

How it is made. Every soft part is a union of round tubes and lumps, turned into one skin by a voxel remesh
and tied to the bones by weights computed here; folds are raised along the surface's normals, some for good,
some as shape keys that the keys of the bake drive from the elbow's angle, the reach and the closing of each
finger (no cloth simulation, no physics modifier, no expression: the saved file plays without Python). Seams and
stitches are attributes that the materials of `surface.py` read.
"""
import json
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

from . import body as B
from . import forms as Fm
from . import surface as Sf

unit, X, Y, Z, DEG = B.unit, B.X, B.Y, B.Z, B.DEG
step = Fm.step
_T = [time.time()]


def _tick(what):
    """With OPERATE_TIME set: how long each part of the building took, and the most memory the process has held."""
    if os.environ.get("OPERATE_TIME"):
        import resource
        print("OPERATE time %-22s %6.1f s, %.1f GB" % (what, time.time() - _T[0], resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576.0), flush=True)
    _T[0] = time.time()


# ---------------------------------------------------------------------- meshes
_RAYS = [Vector(v).normalized() for v in ((1.0, 2.0, 3.0), (-3.0, 3.0, -1.0), (2.0, -3.0, -2.0))]


def _side(tree, q, near, nrm, dist):
    """The distance of the point q from a closed mesh (its BVH tree, normals out), below zero inside it, given
    what `tree.find_nearest(q)` returned. The nearest face's normal says the side where the point lies straight
    before or behind that face. Where it lies nearest to an edge or a corner (beyond the rim of a flat end, in
    the plane of that end) one face's normal says nothing: there the faces that three rays from the point go
    through are counted, and an odd number is inside."""
    s = (q - near).dot(nrm)
    if dist < 1e-5:
        return -dist if s < 0.0 else dist
    if s > 0.05 * dist:
        return dist
    if s < -0.9 * dist:
        return -dist
    inside = 0
    for dr in _RAYS:
        o, n = q, 0
        while n < 200:
            hit = tree.ray_cast(o, dr)[0]
            if hit is None:
                break
            n += 1
            o = hit + dr * 1e-5
        inside += n % 2
    return -dist if inside >= 2 else dist


def _co(me):
    a = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(np.float64)


def _set_co(me, V):
    me.vertices.foreach_set("co", np.asarray(V, dtype=np.float32).ravel())
    me.update()


def _normals(me):
    a = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertex_normals.foreach_get("vector", a)
    return unit(a.reshape(-1, 3).astype(np.float64))


def _faces(me):
    return [tuple(p.vertices) for p in me.polygons]


def _mesh(name, V, F, smooth=True, turn=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(V, dtype=float).tolist(), [], [tuple(int(i) for i in f) for f in F])
    me.update()
    if turn:
        bm = bmesh.new()                                   # every closed piece with its faces turned outwards
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    return me


def _skin(name, parts, voxel, smooth=3):
    """Closed parts that overlap as one skin: a voxel remesh, then smoothed. Returns a mesh."""
    raw = _mesh(name + ".raw", *Fm.join(parts), smooth=False)
    ob = bpy.data.objects.new(name + ".raw", raw)
    bpy.context.scene.collection.objects.link(ob)
    r = ob.modifiers.new("skin", "REMESH")
    r.mode, r.voxel_size, r.adaptivity, r.use_smooth_shade = "VOXEL", float(voxel), 0.0, True
    if smooth:
        s = ob.modifiers.new("smooth", "SMOOTH")
        s.factor, s.iterations = 0.5, int(smooth)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    me.name = name
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(raw)
    return me


def _attr(me, name, values):
    values = np.asarray(values, dtype=np.float32)
    if values.ndim == 2:
        me.attributes.new(name, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", values.ravel())
    else:
        me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", values)


def _attr_get(me, name):
    a = np.zeros(len(me.vertices), dtype=np.float32)
    me.attributes[name].data.foreach_get("value", a)
    return a.astype(np.float64)


def _attr_set(me, name, values):
    me.attributes[name].data.foreach_set("value", np.asarray(values, dtype=np.float32))


def _seams(me, sd, su, far=0.05, rings=2):
    """Write a mesh's seams: `sd` (metres from the nearest, signed by its side; `far` where there is none),
    `su` (metres along it) and `sm` (1 where a seam may be drawn, 0 on the last rings of points before the
    places without one: between a point of a seam's negative side and a point without a seam the distance
    passes through nought, and a line would be drawn there)."""
    m = (np.abs(sd) < far * 0.98).astype(np.float64)
    e = np.zeros(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    V = _co(me)
    a, b = sd[e[:, 0]], sd[e[:, 1]]
    false = (a * b < 0.0) & (np.abs(a - b) > 1.6 * np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1) + 1e-4)
    m[e[false].ravel()] = 0.0                               # the same where two seams' sides meet: no seam is there
    for _ in range(rings):
        lo = m.copy()
        np.minimum.at(lo, e[:, 0], m[e[:, 1]])
        np.minimum.at(lo, e[:, 1], m[e[:, 0]])
        m = lo
    _attr(me, "sd", sd)
    _attr(me, "su", su)
    _attr(me, "sm", m)


def _patch(name, target, coll, root, centre, upward, size, material, cells=(10, 4), lift=0.0011, trees=None):
    """A flat place where a label or a patch goes: a small grid laid on the surface of `target` (a part of
    the figure) round the point nearest to `centre`, `size` (across, up) metres, its top towards `upward`.
    It has a UV map (0..1 across and up, as its reader sees it), moves with the bones as the surface under
    it does and is kept on that surface by a modifier, so that a fold cannot swallow it."""
    me = target.data
    trees = trees if trees is not None else {}
    if target.name not in trees:
        trees[target.name] = BVHTree.FromPolygons(_co(me).tolist(), _faces(me))
    bvh = trees[target.name]

    def onto(q):
        loc, nrm, fi, _ = bvh.find_nearest(Vector(q))
        return np.array(loc), np.array(nrm), fi

    def walk(q, d, ds, k):
        out = []
        for _ in range(k):
            loc, nn, _ = onto(q)
            q = onto(loc + unit(d - nn * (d @ nn)) * ds)[0]
            out.append(q)
        return out

    nx, ny = cells
    c, n0, _ = onto(np.asarray(centre, dtype=float))
    up_ = unit(np.asarray(upward, dtype=float) - n0 * (np.asarray(upward, dtype=float) @ n0))
    across = unit(np.cross(up_, n0))
    du, dv = size[0] / nx, size[1] / ny
    mid = walk(c, -across, du, nx // 2)[::-1] + [c] + walk(c, across, du, nx // 2)
    grid = np.array([walk(q, -up_, dv, ny // 2)[::-1] + [q] + walk(q, up_, dv, ny // 2) for q in mid]).reshape(-1, 3)
    hit = [onto(q) for q in grid]
    P = grid + np.array([h[1] for h in hit]) * lift
    F = [(i * (ny + 1) + j, (i + 1) * (ny + 1) + j, (i + 1) * (ny + 1) + j + 1, i * (ny + 1) + j + 1) for i in range(nx) for j in range(ny)]
    pm = _mesh(name, P, F, turn=False)
    li = np.zeros(len(pm.loops), dtype=np.int32)
    pm.loops.foreach_get("vertex_index", li)
    uv = np.stack([(li // (ny + 1)) / nx, (li % (ny + 1)) / ny], axis=1)
    pm.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    _attr(pm, "rest", P)
    ob = _object(name, pm, coll, root, [material])
    names = {g.index: g.name for g in target.vertex_groups}
    for i, h in enumerate(hit):                              # each point goes with the surface under it
        for g in me.vertices[me.polygons[h[2]].vertices[0]].groups:
            if g.weight > 0.0 and names[g.group] != "press":
                (ob.vertex_groups.get(names[g.group]) or ob.vertex_groups.new(name=names[g.group])).add([i], g.weight, "REPLACE")
    sw = ob.modifiers.new("on " + target.name, "SHRINKWRAP")
    sw.target, sw.wrap_method, sw.wrap_mode, sw.offset = target, "NEAREST_SURFACEPOINT", "ABOVE_SURFACE", float(lift)
    return ob


def _groups(ob, W, levels=50):
    """Vertex groups from {bone: weight per vertex}, written level by level (a call per vertex would take minutes)."""
    for bone, w in W.items():
        q = np.rint(np.clip(w, 0.0, 1.0) * levels).astype(int)
        if not q.any():
            continue
        vg = ob.vertex_groups.new(name=bone)
        for k in np.unique(q):
            if k:
                vg.add(np.where(q == k)[0].tolist(), float(k) / levels, "REPLACE")


def _key(ob, name, V):
    if ob.data.shape_keys is None:
        ob.shape_key_add(name="Basis", from_mix=False)
    kb = ob.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set("co", np.asarray(V, dtype=np.float32).ravel())
    return kb


def _spread(points, table, n):
    """A path through `points`, rounded, and the half-axes of `table` ((ra, rb) per point) carried along it."""
    P = np.asarray(points, dtype=float)
    d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    path = Fm.along(P, n)
    dn = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    u = dn / dn[-1] * d[-1]
    T = np.asarray(table, dtype=float)
    return path, np.interp(u, d, T[:, 0]), np.interp(u, d, T[:, 1])


def _waves(rng, V, count, lengths, height):
    """The slow unevenness of cloth that hangs on a body: a few crossing waves."""
    h = np.zeros(len(V))
    for _ in range(count):
        d = unit(rng.standard_normal(3))
        h += height * np.sin(V @ d * 2.0 * np.pi / rng.uniform(*lengths) + rng.uniform(0, 6.28))
    return h / np.sqrt(count)


# ---------------------------------------------------------------------- the suit
def _suit_parts(body, bind, ease):
    m, J, s, up = body.m, body.J, body.stature / 1.756, body.up
    sh, nr = m["shoulder height"], 0.5 * m["neck thickness"]
    hb, wb, cb, cd, wd = m["hip breadth"], m["waist breadth"], m["chest breadth"], m["chest depth"], m["waist depth"]
    rows = [(0.004, 0.47 * hb, 0.50 * wd), (0.095 * s, 0.5 * hb + ease, 0.52 * wd + ease), (0.20 * s, 0.5 * wb + ease, 0.5 * wd + ease),
            (0.36 * s, 0.5 * cb + ease, 0.5 * cd + ease), (sh - 0.075 * s, 0.5 * cb + ease + 0.004, 0.48 * cd + ease),
            (sh - 0.012 * s, 0.30 * m["shoulder breadth"], 0.36 * cd)]
    pts = [up([0.0, 0.012 + rb, z]) for z, ra, rb in rows] + [J["neck"]]
    table = [(ra, rb) for z, ra, rb in rows] + [(nr + 0.018, nr + 0.018)]
    path, ra, rb = _spread(pts, table, 26)
    parts = [Fm.tube(path, ra, rb, up=Y, seg=40, power=2.5, caps=("flat", "round"))]      # it sits: flat on the seat
    nd = unit(J["skull"] - J["neck"])
    parts.append(Fm.tube(np.array([J["neck"] - nd * 0.01, J["neck"] + nd * 0.046 * s]), nr + 0.015, up=Y, seg=28, caps=("round", "flat")))
    for sd, sg in (("R", 1.0), ("L", -1.0)):
        a = bind["arms"][sd]
        S, E, W = a.S[0], a.E[0], a.W[0]
        parts.append(Fm.tube(np.array([J["neck"] + np.array([sg * 0.05, -0.005, -0.028]) * s, S + Z * 0.018 * s]), 0.040 * s, 0.047 * s, up=Y, seg=20))
        parts.append(Fm.lump(S, np.array([0.052, 0.056, 0.050]) * s + ease * 0.5, seg=20))
        parts.append(Fm.tube(_loop_path(S, sg, s), 0.013 * s, 0.0042 * s, up=Z, seg=12))        # a loop to lift the wearer by
        arm = Fm.arc(S, E, W - unit(W - E) * 0.050 * s, 0.05 * s, 6)       # the sleeve ends well inside the glove's cuff
        full = body.L1 + body.L2 - 0.050 * s
        d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(arm, axis=0), axis=1))])
        d = d / d[-1] * full
        ut, ft = 0.5 * m["upper arm thickness"], 0.5 * m["forearm thickness"]
        x = [0.0, 0.5 * body.L1, body.L1, body.L1 + 0.3 * body.L2, body.L1 + 0.55 * body.L2, full - 0.055 * s, full]
        r = np.interp(d, x, [ut + 0.8 * ease, ut + 0.8 * ease, ft + 0.9 * ease, ft + 0.8 * ease, 0.5 * (ft + 0.030 * s) + 0.5 * ease, 0.031 * s, 0.024 * s])
        parts.append(Fm.tube(arm, r, seg=24))
        tt = 0.5 * m["thigh thickness"]
        H_, K_, A_ = J["hip." + sd], J["knee." + sd], J["ankle." + sd]
        parts.append(Fm.tube(np.array([H_, 0.5 * (H_ + K_), K_]), [tt + ease, tt + 0.3 * ease, 0.070 * s], seg=24))
        parts.append(Fm.tube(np.array([K_, 0.5 * (K_ + A_), A_]), [0.066 * s, 0.062 * s, 0.050 * s], seg=20))
        parts.append(Fm.lump(A_ + np.array([0.0, 0.075, -0.045]) * s, np.array([0.052, 0.135, 0.046]) * s, seg=16))
    return parts


def _loop_path(S, sg, s):
    """The strap loop that stands on a shoulder, from its front end over the top to its back end."""
    x = S[0] - sg * 0.036 * s
    return Fm.along(np.array([[x, S[1] + 0.054 * s, S[2] + 0.034 * s], [x, S[1] + 0.024 * s, S[2] + 0.063 * s],
                              [x, S[1] - 0.024 * s, S[2] + 0.063 * s], [x, S[1] - 0.054 * s, S[2] + 0.034 * s]]), 9)


def _arm_charts(V, a, body):
    """Where the points are on one arm: per point the segment (0 upper, 1 fore), metres along it, the
    distance from its axis and the angle about it counted from the inside of the bend."""
    S, E, W = a.S[0], a.E[0], a.W[0]
    u, f = unit(E - S), unit(W - E)
    fore = (V - E) @ unit(u + f) > 0.0
    su, ru, au = Fm.chart(V, S, E, f - u * (f @ u))
    sf, rf, af = Fm.chart(V, E, W, -u + f * (u @ f))
    return fore, np.where(fore, sf, su), np.where(fore, rf, ru), np.where(fore, af, au)


def _suit_fields(V, body, bind, W, rng):
    """The folds of the suit (metres along the normal: those that are always there, and what each shape key
    adds) and the attributes of its material: seams (`sd`, `su`), quilting (`qa`: a stitch line at every
    whole number; `qb`: metres along it; `qm`: how much of it is here), panels of the second colour (`panel`), where it rubs (`rub`).
    The cloth has several layers: its folds are few, deep and round."""
    m, J, s = body.m, body.J, body.stature / 1.756
    n = len(V)
    h0 = _waves(rng, V, 7, (0.06, 0.16), 0.0038)
    keys = {}
    sd, su = np.full(n, 0.05), np.zeros(n)
    qa, qb, qm, panel, rub = np.full(n, 0.5), np.full(n, 0.5), np.zeros(n), np.zeros(n), np.zeros(n)

    def seam(d, u, ok):
        nonlocal sd, su
        take = ok & (np.abs(d) < np.abs(sd))
        sd, su = np.where(take, d, sd), np.where(take, u, su)

    lean = B.rot(X, body.recline * DEG)
    Vu = (V - J["pelvis"]) @ lean + J["pelvis"]            # as if the back stood upright
    sh = m["shoulder height"]
    trunk = W["pelvis"] + W["spine"] + W["chest"] + W["clavicle.R"] + W["clavicle.L"]
    for sdn in B.SIDES:
        a = bind["arms"][sdn]
        mine = W["upper_arm." + sdn] + W["forearm." + sdn] + W["wrist." + sdn]
        fore, al, r, ang = _arm_charts(V, a, body)
        L1, L2, r0 = body.L1, body.L2, 0.052 * s
        v, per = ang * r0, 2 * np.pi * r0
        up_, fo_ = (~fore).astype(float), fore.astype(float)
        f_in = np.concatenate([Fm.draw_folds(rng, 3, (L1 - 0.090, L1 - 0.015), (-0.035, 0.035), (0.08, 0.14), (0.009, 0.013), (0.0040, 0.0060))])
        g_in = Fm.draw_folds(rng, 3, (0.015, 0.09), (-0.035, 0.035), (0.08, 0.14), (0.009, 0.013), (0.0040, 0.0060))
        f_any = Fm.draw_folds(rng, 4, (0.05, L1 - 0.03), (-per / 2, per / 2), (0.07, 0.16), (0.010, 0.016), (0.0016, 0.003), 0.7, 0.5)
        g_any = Fm.draw_folds(rng, 4, (0.05, L2 - 0.07), (-per / 2, per / 2), (0.07, 0.15), (0.010, 0.015), (0.0016, 0.003), 0.7, 0.5)
        g_cuff = Fm.draw_folds(rng, 3, (L2 - 0.19, L2 - 0.13), (-per / 2, per / 2), (0.10, 0.20), (0.006, 0.009), (0.003, 0.005), 0.0, 0.12)
        f_top = Fm.draw_folds(rng, 4, (0.03, 0.18), (per * 0.25, per * 0.75), (0.11, 0.20), (0.009, 0.014), (0.0040, 0.0065), 1.2, 0.25)
        inner = up_ * Fm.folds(f_in, al, v, per) + fo_ * Fm.folds(g_in, al, v, per)
        loose = up_ * Fm.folds(f_any, al, v, per) + fo_ * (Fm.folds(g_any, al, v, per) + Fm.folds(g_cuff, al, v, per))
        top = up_ * Fm.folds(f_top, al, v, per)
        f_small = Fm.draw_folds(rng, 9, (0.03, L1 - 0.02), (-per / 2, per / 2), (0.03, 0.06), (0.005, 0.007), (0.0008, 0.0016), 0.6, 0.8)
        g_small = Fm.draw_folds(rng, 8, (0.02, L2 - 0.11), (-per / 2, per / 2), (0.03, 0.06), (0.005, 0.007), (0.0008, 0.0016), 0.6, 0.8)
        loose = 3.6 * loose + 1.5 * (up_ * Fm.folds(f_small, al, v, per) + fo_ * Fm.folds(g_small, al, v, per))
        inner = 2.5 * inner
        end = step((L2 - 0.10 - al) / 0.04) * fo_ + up_      # nothing on the knitted cuff, which goes into the glove
        h0 += mine * end * (inner + loose + 1.5 * top)
        # the elbow bent further: the folds inside it deepen and the cloth is pinched in the bend
        from_elbow = np.where(fore, al, L1 - al)
        pinch = -0.007 * np.exp(-(from_elbow / 0.03) ** 2) * np.exp(-(v / 0.045) ** 2)
        f_more = Fm.draw_folds(rng, 3, (L1 - 0.10, L1 - 0.02), (-0.04, 0.04), (0.08, 0.14), (0.005, 0.008), (0.003, 0.005))
        g_more = Fm.draw_folds(rng, 3, (0.02, 0.10), (-0.04, 0.04), (0.08, 0.14), (0.005, 0.008), (0.003, 0.005))
        keys["bend." + sdn] = mine * end * (1.1 * inner + pinch + up_ * Fm.folds(f_more, al, v, per) + fo_ * Fm.folds(g_more, al, v, per))
        # the arm straighter: those folds go, the cloth hangs in long folds under the arm
        f_long = Fm.draw_folds(rng, 3, (0.08, L1 - 0.05), (per * 0.3, per * 0.7), (0.10, 0.18), (0.007, 0.011), (0.002, 0.0035), 1.45, 0.12)
        g_long = Fm.draw_folds(rng, 3, (0.04, L2 - 0.08), (per * 0.3, per * 0.7), (0.10, 0.16), (0.007, 0.011), (0.002, 0.0035), 1.45, 0.12)
        keys["straight." + sdn] = mine * end * (-0.85 * inner + up_ * Fm.folds(f_long, al, v, per) + fo_ * Fm.folds(g_long, al, v, per))
        # a long reach: the sleeve is drawn tight over the shoulder, folds run along the upper arm
        f_pull = Fm.draw_folds(rng, 4, (0.01, 0.12), (per * 0.2, per * 0.8), (0.10, 0.18), (0.005, 0.008), (0.002, 0.0035), 1.5, 0.1)
        keys["reach." + sdn] = mine * up_ * (-0.7 * (loose + 0.6 * top) + Fm.folds(f_pull, al, v, per))
        arm = mine > 0.5
        count = max(3, int(round(per / 0.062)))            # quilting: long lines down the sleeve
        qa = np.where(arm, v * count / per, qa)
        qb = np.where(arm, al, qb)
        qm = np.where(arm, end * step((al - np.where(fore, -1.0, 0.055)) / 0.01), qm)
        # a second cloth: the knitted gusset round the armhole, a band at the wrist, the loop on the shoulder
        band = mine * (up_ * step((0.050 - al) / 0.008) + fo_ * step((al - (L2 - 0.16)) / 0.008))
        lp = _loop_path(a.S[0], 1.0 if sdn == "R" else -1.0, s)
        d_lp = np.min([Fm.to_segment(V, p0, p1)[0] for p0, p1 in zip(lp[:-1], lp[1:])], axis=0)
        on_loop = step((0.0165 * s - d_lp) / 0.003) * (V[:, 2] > a.S[0][2] + 0.040 * s)
        panel = np.maximum(panel, np.maximum(band, on_loop))
        seam(r * np.sin(ang - np.pi), np.where(fore, L1 + al, al), arm & (np.cos(ang - np.pi) > 0.3) & (al < np.where(fore, L2 - 0.10, 9.0)))
        seam(al - 0.014, v, (W["upper_arm." + sdn] + W["clavicle." + sdn] > 0.5) & ~fore & (r < 0.10 * s))
        seam((L2 - 0.10) - al, v, arm & fore)
    # the trunk: bunched at the waist of someone who sits, hanging from the shoulders above it
    ax_a, ax_b = J["pelvis"], J["neck"]
    al, r, ang = Fm.chart(V, ax_a, ax_b, Y)
    r0 = 0.13 * s
    v, per = ang * r0, 2 * np.pi * r0
    f_waist = Fm.draw_folds(rng, 12, (0.04, 0.21), (-per / 2, per / 2), (0.10, 0.26), (0.006, 0.011), (0.004, 0.008), 0.0, 0.15)
    f_hang = Fm.draw_folds(rng, 12, (0.20, 0.44), (-per / 2, per / 2), (0.08, 0.20), (0.007, 0.012), (0.002, 0.0045), 1.3, 0.35)
    f_hang = np.concatenate([f_hang, Fm.draw_folds(rng, 60, (0.03, 0.45), (-per / 2, per / 2), (0.02, 0.06), (0.003, 0.005), (0.0008, 0.002), 0.7, 0.9)])
    hgt = (V - J["neck"]) @ unit(J["skull"] - J["neck"])
    belt = step((0.021 * s - np.abs(Vu[:, 2] - 0.215 * s)) / 0.004) * (trunk > 0.5)          # a belt of doubled cloth
    h0 += trunk * step((-0.035 - hgt) / 0.05) * 1.4 * (1.0 - 0.75 * belt) * (Fm.folds(f_waist, al, v, per) + Fm.folds(f_hang, al, v, per))
    h0 += 0.0016 * belt
    h0 *= 1.0 - step((hgt + 0.03) / 0.03)                  # the collar stands smooth
    body_ok = trunk > 0.5
    side = step((np.abs(np.abs(ang) - 90 * DEG) - 24 * DEG) / (-5 * DEG)) * step((al - 0.07) / 0.02) * step((0.36 - al) / 0.02)
    small = step((np.abs(ang) - 150 * DEG) / (8 * DEG)) * step((al - 0.03) / 0.015) * step((0.15 - al) / 0.015)
    panel = np.maximum(panel, np.where(body_ok, np.maximum(side, small), 0.0))       # knitted panels at the sides and the small of the back
    qa = np.where(body_ok, Vu[:, 2] / 0.074, qa)           # quilting: lines across the trunk
    qb = np.where(body_ok, v, qb)
    qm = np.where(body_ok, (1.0 - belt) * step((-0.045 - hgt) / 0.02), qm)
    rub = np.maximum(rub, np.where(body_ok, step((np.abs(ang) - 125 * DEG) / (25 * DEG)) * step((al - 0.03) / 0.05), 0.0))   # the back on the seat
    yc = 0.012 + 0.5 * m["chest depth"]
    seam(Vu[:, 1] - yc, Vu[:, 2], body_ok & (np.abs(Vu[:, 0]) > 0.09 * s) & (Vu[:, 2] > 0.12) & (Vu[:, 2] < sh - 0.10 * s))
    seam(Vu[:, 0], Vu[:, 2], body_ok & (Vu[:, 2] < sh + 0.03))
    seam(Vu[:, 2] - (sh - 0.085 * s), Vu[:, 0], body_ok & (np.abs(Vu[:, 0]) < 0.5 * m["shoulder breadth"] - 0.035))
    seam(Vu[:, 2] - 0.236 * s, v, body_ok & (Vu[:, 2] > 0.215 * s))
    seam(0.194 * s - Vu[:, 2], v, body_ok & (Vu[:, 2] <= 0.215 * s))
    seam(hgt - 0.006, v * 0.55, (r < 0.12) & (hgt > -0.03))
    qm = qm * (1.0 - step((panel - 0.2) / 0.3)) * step((np.abs(sd) - 0.010) / 0.006)      # none on the knit, none beside a seam
    line = np.abs((qa + 0.5) % 1.0 - 0.5) * 0.065
    h0 -= qm * np.exp(-(line / 0.0055) ** 2) * (0.0015 + 0.0003 * np.sin(qb * 2 * np.pi / 0.013))     # the stitches draw the layers together
    return h0, keys, dict(sd=sd, su=su, qa=qa, qb=qb, qm=qm, panel=panel, rub=rub)


# ---------------------------------------------------------------------- gloves and mittens
def _turn(a, b):
    """The smallest rotation that takes the direction a to b."""
    a, b = unit(a), unit(b)
    v, c = np.cross(a, b), float(a @ b)
    K = np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])
    return np.eye(3) + K + K @ K / (1.0 + c)


def _glove_parts(hand, k, fore=None):
    segs = hand.segments(hand.rest, hand.mirror)            # in the frame of a right hand
    parts = [Fm.tube(np.array([a, b]), r, seg=16) for (_, _, a, b, r) in segs if np.linalg.norm(b - a) > 1e-6]
    bars = [(a, b, r) for (p, _, a, b, r) in segs if p == "palm"][:4]
    for (a0, b0, r0), (a1, b1, r1) in zip(bars[:-1], bars[1:]):
        parts.append(Fm.tube(np.array([0.5 * (a0 + a1), 0.5 * (b0 + b1)]), r0 - 0.0008, seg=16))
    if hand.cover == "mittens":                             # one bag round the four fingers
        for kk in range(3):
            f = [(a, b, r) for (p, j, a, b, r) in segs if p in B.FINGERS and j == kk]
            for (a0, b0, r0), (a1, b1, r1) in zip(f[:-1], f[1:]):
                parts.append(Fm.tube(np.array([0.5 * (a0 + a1), 0.5 * (b0 + b1)]), 0.5 * (r0 + r1) + 0.0005, seg=16))
    ta, tb = [(a, b) for (p, j, a, b, r) in segs if p == "thumb" and j == 0][0]
    parts.append(Fm.lump(ta + 0.40 * (tb - ta) + np.array([0.004, -0.006, 0.000]) * k, np.array([0.023, 0.017, 0.0135]) * k, seg=16))
    parts.append(Fm.lump(0.5 * (tb + hand.joint["index"]) + np.array([-0.012, 0.0, -0.002]) * k, np.array([0.016, 0.012, 0.0065]) * k, seg=14))
    th = hand.thick
    px = np.array([0.012, -0.008, -0.024, -0.062, -0.105]) * k[0]
    path = np.stack([px, 0 * px, np.array([-0.004, -0.003, -0.0025, -0.0015, -0.001]) * k[2]], axis=1)
    if fore is not None:                                    # the cuff lies along the forearm, not along the hand
        path[1:] = path[1:] @ _turn(-X, fore).T
    ra = np.array([0.031 * k[1] + th, 0.0295 * k[1] + th, 0.0335 * k[1], 0.0410 * k[1], 0.0440 * k[1]])
    rb = np.array([0.019 * k[2] + th, 0.0205 * k[2] + th, 0.0285 * k[2], 0.0365 * k[2], 0.0400 * k[2]])
    parts.append(Fm.tube(path, ra, rb, up=Z, seg=28, caps=("round", "flat")))
    t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    hem = np.stack([np.full(40, px[-1] + 0.0015), ra[-1] * np.cos(t), -0.001 * k[2] + rb[-1] * np.sin(t)], axis=1)
    if fore is not None:
        hem = hem @ _turn(-X, fore).T
    parts.append(Fm.loop(hem, 0.0024, seg=8))
    return parts


def _box(px, py, cx, cy, hx, hy, rr):
    """Metres from the outline of a rounded box (centre, half sizes, corner radius): below zero inside it."""
    qx, qy = np.abs(px - cx) - (hx - rr), np.abs(py - cy) - (hy - rr)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rr


def _glove_fields(P, N, hand, W, order, parts, fore=None):
    """What is raised on a glove (metres along the normal), what each finger's closing adds, and the
    attributes of its material. P, N: its points and normals as a right hand, in the hand's own frame.
    A glove is sewn with its seams outside: two ridges along each side of a finger with the strip that
    joins back and palm between them (`fork`), one from the little finger down to the cuff's edge; the
    padding over the knuckles is stitched panels (`quilt`: metres from the nearest outline, `qu`, `qm`);
    `palm` is the other material of the inside, `wear` where it holds things."""
    n, k = len(P), hand.k
    h0, pad, palm = np.zeros(n), np.zeros(n), np.zeros(n)
    fork, wear, qu, qm = np.zeros(n), np.zeros(n), P[:, 0] + P[:, 1], np.zeros(n)
    sd, su = np.full(n, 0.05), np.zeros(n)
    keys = {}
    mitt = hand.cover == "mittens"

    def seam(d, u, ok, ridge=0.0010):
        nonlocal sd, su, h0
        take = ok & (np.abs(d) < np.abs(sd))
        sd, su = np.where(take, d, sd), np.where(take, u, su)
        if ridge:                                           # sewn outside: the two edges stand up beside the line
            h0 += ok * ridge * np.exp(-((d - 0.0013) / 0.0012) ** 2)

    x, y = P[:, 0], P[:, 1]
    kn = [hand.joint[f] for f in B.FINGERS]
    # the padding over the knuckles: two rows of stitched boxes, one column to a finger
    quilt = np.full(n, 0.05)
    for a in kn:
        hw = 0.0080 * k[1]
        quilt = np.minimum(quilt, _box(x, y, a[0] - 0.0225 * k[0], a[1], 0.0150 * k[0], hw, 0.0034))
    q = hand.rest
    digit = np.zeros(n)
    for i, dg in enumerate(B.DIGITS):
        share = W["%s.1" % dg] + W["%s.2" % dg] + W["%s.3" % dg]
        mine = (order == i) & (share > 0.5)
        digit += share
        G = hand.chain(dg, q[dg])
        back0 = hand.nail if dg == "thumb" else Z
        dist = np.stack([Fm.to_segment(P, a, b)[0] for a, b in parts[dg]])
        seg = np.argmin(dist, axis=0)
        key = np.zeros(n)
        run = 0.0
        for j, (a, b) in enumerate(parts[dg]):
            me = mine & (seg == j)
            if not me.any():
                run += float(np.linalg.norm(b - a))
                continue
            s_, r_, ang = Fm.chart(P, a, b, G[j][:3, :3] @ back0)
            ln = float(np.linalg.norm(b - a))
            dors, palmar = step((60 * DEG - np.abs(ang)) / (15 * DEG)), step((np.abs(ang) - 105 * DEG) / (20 * DEG))
            f = me.astype(float)
            for d_j, joint in ((s_, True), (s_ - ln, j < 2)):          # the joint at the segment's start, and at its end
                if not joint:
                    continue
                crease = np.exp(-(d_j / 0.0020) ** 2)
                beside = np.exp(-((np.abs(d_j) - 0.0048) / 0.0026) ** 2)
                h0 += f * palmar * (-0.00028 * crease)
                key += f * palmar * (-0.0011 * crease + 0.00055 * beside)
                if j > 0 or d_j is not s_:                             # the back of a joint: wrinkled when open, drawn tight when bent
                    wr = 0.00030 * np.cos(2 * np.pi * d_j / 0.0027) * np.exp(-(d_j / 0.0048) ** 2)
                    h0 += f * dors * wr
                    key += f * dors * (-0.9 * wr + 0.0006 * np.exp(-(d_j / 0.006) ** 2))
            if j == 0 and dg != "thumb" and not mitt:                  # a stitched panel of padding on the back of a finger
                across = r_ * np.clip(ang, -1.7, 1.7)
                qd = _box(s_, across, 0.52 * ln, 0.0, 0.27 * ln, 0.0064 * k[1], 0.0022)
                dome = step(-qd / 0.0024)
                h0 += f * 0.0008 * dome * dors
                pad = np.maximum(pad, f * dome * dors)
                quilt = np.where(me, np.minimum(quilt, qd), quilt)
                qu = np.where(me, s_ + across, qu)
                qm = np.maximum(qm, f * dors)
            if dg == "thumb":
                seam(r_ * (np.abs(ang) - 90 * DEG), run + s_, me & (np.abs(ang) > 50 * DEG) & (np.abs(ang) < 130 * DEG))
            elif not mitt:
                seam(r_ * (np.abs(ang) - 58 * DEG), run + s_, me & (np.abs(ang) > 25 * DEG) & (np.abs(ang) <= 88 * DEG))
                seam(r_ * (118 * DEG - np.abs(ang)), run + s_, me & (np.abs(ang) > 88 * DEG) & (np.abs(ang) < 150 * DEG))
                fork = np.maximum(fork, f * step((np.abs(ang) - 58 * DEG) / (5 * DEG)) * step((118 * DEG - np.abs(ang)) / (5 * DEG)))
            elif dg in ("index", "little"):                           # a mitten: one seam round the edge of the bag
                side = 1.0 if dg == "index" else -1.0
                out = (y - (a[1] + (b[1] - a[1]) * np.clip(s_ / ln, 0.0, 1.0))) * side > 0.0
                seam(r_ * (np.abs(ang) - 90 * DEG), run + s_, me & out & (np.abs(ang) > 50 * DEG) & (np.abs(ang) < 130 * DEG))
            palm = np.maximum(palm, f * step((np.abs(ang) - (118 if not mitt and dg != "thumb" else 95) * DEG) / (8 * DEG)))
            tip = step((s_ - 0.25 * ln) / (0.4 * ln)) if j == 2 else 0.0
            wear = np.maximum(wear, f * palmar * (0.5 + 0.5 * tip))
            run += ln
        keys["close." + dg] = key
    body_ = digit < 0.5
    back, front = step((N[:, 2] - 0.25) / 0.3), step((-N[:, 2] - 0.15) / 0.3)
    hand_ = body_ & (x > 0.004 * k[0])
    dome = step(-quilt / 0.0034) * back * hand_
    h0 += 0.0011 * dome
    pad = np.maximum(pad, dome)
    qm = np.maximum(qm, back * hand_ * step((0.0045 - quilt) / 0.002))
    # the back of the hand, drawn over the knuckles when the fingers close: the panels flatten a little
    for i, dg in enumerate(B.FINGERS):
        near = np.exp(-(((x - kn[i][0]) / (0.016 * k[0])) ** 2 + ((y - kn[i][1]) / (0.010 * k[1])) ** 2))
        keys["close." + dg] = keys["close." + dg] - 0.0005 * near * dome
    # the palm: a patch of brushed leather, and the three lines a palm folds along
    palm = np.maximum(palm, front * (x > -0.004 * k[0]) * body_)
    for (pa, pb, bend) in (((0.086, 0.036), (0.070, -0.040), 0.006), ((0.066, 0.038), (0.040, -0.034), 0.008), ((0.070, 0.022), (0.018, 0.004), -0.012)):
        pa, pb = np.array(pa) * k[:2], np.array(pb) * k[:2]
        u = np.clip((P[:, :2] - pa) @ (pb - pa) / ((pb - pa) @ (pb - pa)), 0.0, 1.0)
        nrm = unit(np.array([-(pb - pa)[1], (pb - pa)[0]]))
        c = pa + u[:, None] * (pb - pa) + nrm * (bend * 4 * u * (1 - u))[:, None]
        h0 += -0.00045 * np.exp(-(np.linalg.norm(P[:, :2] - c, axis=1) / 0.0022) ** 2) * front * hand_
    ta, tb = parts["thumb"][0]
    web = 0.5 * (tb + kn[0])
    wear = np.maximum(wear, body_ * (0.5 * front * (x > 0.0) + 0.85 * np.exp(-(np.linalg.norm(P - web, axis=1) / (0.016 * k[0])) ** 2)))
    # the outside seam from the little finger down the edge of the hand to the cuff's hem
    zc = -0.003 * k[2]
    Pc = P @ _turn(-X, fore) if fore is not None else P
    Pm, Nm = np.where((x > 0.0)[:, None], P, Pc), np.where((x > 0.0)[:, None], N, N @ _turn(-X, fore) if fore is not None else N)
    seam(Pm[:, 2] - zc, Pm[:, 0], body_ & (Nm[:, 1] < -0.45) & (np.abs(Pm[:, 2] - zc) < 0.012) & (x < kn[3][0] - 0.004 * k[0]))
    # the wrist: an elastic draws the cuff in (fine gathers), the cloth rucks behind it, then the gauntlet flares
    Pc = P @ _turn(-X, fore) if fore is not None else P     # as if the cuff lay along the hand
    ang_w = np.arctan2(Pc[:, 2], Pc[:, 1])
    xw = Pc[:, 0] / k[0]
    cuff = body_ & (xw < -0.002)
    gather = np.exp(-((xw + 0.016) / 0.0065) ** 2)
    h0 += cuff * (0.00045 * np.sin(ang_w * 30.0) * gather - 0.0006 * np.exp(-((xw + 0.016) / 0.0028) ** 2))
    h0 += cuff * 0.0013 * np.exp(-((xw + 0.033) / 0.0055) ** 2) * (0.55 + 0.45 * np.sin(ang_w * 2.0 + 0.7))
    h0 += cuff * 0.0009 * np.exp(-((xw + 0.049) / 0.0050) ** 2) * (0.5 + 0.5 * np.sin(ang_w * 3.0 + 2.1))
    h0 += cuff * 0.0006 * np.sin(ang_w * 5.0 + 1.3) * step((-xw - 0.055) / 0.03)       # the gauntlet's soft flutes
    seam(-(xw + 0.094) * k[0], ang_w * 0.045, body_ & (xw < -0.07), ridge=0.0)          # its hem, turned and stitched
    return h0, keys, dict(sd=sd, su=su, pad=np.clip(pad, 0, 1), palm=np.clip(palm, 0, 1), fork=fork, wear=np.clip(wear, 0, 1),
                          quilt=quilt, qu=qu, qm=np.clip(qm, 0, 1))


# ---------------------------------------------------------------------- what is on the head
def _head_centre(body):
    m, s = body.m, body.stature / 1.756
    c = body.up([0.0, 0.112 * s, m["sitting height"] - 0.5 * m["head height"]])
    return c, 0.5 * np.array([m["head breadth"], m["head length"], m["head height"]])


def _shell_points(U, r, e_low=0.78, e_up=0.92):
    """Unit directions U as points of a helmet's shell with half-axes r: fuller than an ellipsoid below."""
    lat = np.arcsin(np.clip(U[:, 2], -1, 1))
    lon = np.arctan2(U[:, 1], U[:, 0])
    e = np.where(lat < 0, e_low, e_up)
    c, sn = np.cos(lat) ** e, np.sign(np.sin(lat)) * np.abs(np.sin(lat)) ** e
    return np.stack([r[0] * c * np.cos(lon), r[1] * c * np.sin(lon), r[2] * sn], axis=1), lat, lon


def _slab(top, nrm, thick):
    """A plate as one closed piece: `top` (nu, nv, 3) is its upper face, `nrm` the way that face looks,
    `thick` its thickness in metres."""
    nu, nv = top.shape[:2]
    k = nu * nv
    V = np.concatenate([top.reshape(-1, 3), (top - nrm * thick).reshape(-1, 3)])
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a0, b0, c0, d0 = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
            F += [(a0, b0, c0, d0), (a0 + k, d0 + k, c0 + k, b0 + k)]
    edge = [i * nv for i in range(nu)] + [(nu - 1) * nv + j for j in range(1, nv)] + [i * nv + nv - 1 for i in range(nu - 2, -1, -1)] + list(range(nv - 2, 0, -1))
    for a0, b0 in zip(edge, edge[1:] + edge[:1]):
        F.append((a0, a0 + k, b0 + k, b0))
    return V, F


def _bead(path, nrm, r, seg=10):
    """A closed ring of round section along any closed path (K, 3); nrm: a direction across it at each point."""
    K = len(path)
    t = unit(np.roll(path, -1, axis=0) - np.roll(path, 1, axis=0))
    side = unit(np.cross(nrm, t))
    n2 = np.cross(t, side)
    th = np.linspace(0.0, 2.0 * np.pi, seg, endpoint=False)
    V = (path[:, None, :] + r * (np.cos(th)[None, :, None] * side[:, None, :] + np.sin(th)[None, :, None] * n2[:, None, :])).reshape(-1, 3)
    F = [(i * seg + j, i * seg + (j + 1) % seg, ((i + 1) % K) * seg + (j + 1) % seg, ((i + 1) % K) * seg + j) for i in range(K) for j in range(seg)]
    return V, F


def _helmet(body, coll, root, name, colour, stripe, form="open", peak=True, worn=0.35, visor="clear"):
    """A helmet as a made thing. Its shell is one piece with a thickness: the painted outside, the padded
    inside that lies on the head, and between them the face of the padding all round the edge, under a
    rubber bead. "open": the face is free, the shell comes down over the ears and forward to the cheeks,
    a peak stands over the brow if `peak`. "full": a chin bar closes the front and a curved clear visor
    with its own thickness lies over the opening between the pivots. Vents with a dark mesh in a raised
    frame, pivot covers, a metal post low behind each ear for a tether, a chin strap with its buckle.
    Returns (object, the two posts' places [right, left] in the figure's frame)."""
    c, hr = _head_centre(body)
    s = body.stature / 1.756
    r = hr + np.array([0.045, 0.040, 0.022]) * s
    ri = hr + 0.010
    full = form == "full"
    zb = lambda ln: -r[2] * (0.80 - 0.24 * np.clip(-np.sin(ln), 0.0, 1.0) ** 1.5)       # noqa: E731  the lower edge: higher at the nape

    def kept(P, ln):
        """Above nought on the shell, below it where the shell is cut away (metres from the edge, roughly)."""
        low_ = P[:, 2] - zb(ln)
        h1, h2 = (0.030 * s - 0.12 * P[:, 2]) - P[:, 1], P[:, 2] - 0.040 * s         # the face: before the cheek pieces, under the brow
        R = 0.034
        face = np.minimum(np.maximum(h1, h2), 0.0) + np.hypot(np.maximum(h1 + R, 0.0), np.maximum(h2 + R, 0.0)) - R
        R2 = 0.020
        d1, d2 = R2 - low_, R2 - face
        return -(np.minimum(np.maximum(d1, d2), 0.0) + np.hypot(np.maximum(d1, 0.0), np.maximum(d2, 0.0)) - R2)

    # the shell as a round sheet about a point at the back of the crown: every ray from there ends on the edge
    p0 = unit(np.array([0.0, -0.30, 0.95]))
    e1, e2 = X, np.cross(p0, X)

    def rays(th, ph):
        U = np.cos(th)[:, None] * p0 + np.sin(th)[:, None] * (np.cos(ph)[:, None] * e1 + np.sin(ph)[:, None] * e2)
        return _shell_points(unit(U), r)

    m_ = 720
    pt = np.linspace(0.0, 2 * np.pi, m_, endpoint=False)
    lo, hi, done = np.full(m_, 0.05), np.full(m_, 3.05), np.zeros(m_, dtype=bool)
    for th in np.arange(0.06, 3.05, 0.01):
        P, _, ln = rays(np.full(m_, th), pt)
        out = (kept(P, ln) < 0.0) & ~done
        hi[out], lo[out] = th, th - 0.01
        done |= out
    lo[~done] = 3.04
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        P, _, ln = rays(mid, pt)
        ins = kept(P, ln) > 0.0
        lo, hi = np.where(ins, mid, lo), np.where(ins, hi, mid)
    n = 48
    A, Bq = np.meshgrid(np.linspace(-1.0, 1.0, n + 1), np.linspace(-1.0, 1.0, n + 1), indexing="ij")
    with np.errstate(divide="ignore", invalid="ignore"):
        big = np.abs(A) > np.abs(Bq)
        rho = np.where(big, A, Bq)
        ph = np.nan_to_num(np.where(big, (np.pi / 4) * (Bq / A), np.pi / 2 - (np.pi / 4) * (A / Bq)))
    dx, dy = (rho * np.cos(ph)).ravel(), (rho * np.sin(ph)).ravel()
    rr, phi = np.hypot(dx, dy), np.arctan2(dy, dx) % (2 * np.pi)
    thb = np.interp(phi, pt, lo, period=2 * np.pi)
    P, _, _ = rays(rr * thb, phi)
    Q = P / np.linalg.norm(P / ri, axis=1)[:, None]          # the inside, on the head
    k = (n + 1) ** 2
    idx = lambda i, j: i * (n + 1) + j                       # noqa: E731
    Fo = [(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)) for i in range(n) for j in range(n)]
    ring = [idx(i, 0) for i in range(n + 1)] + [idx(n, j) for j in range(1, n + 1)] + [idx(i, n) for i in range(n - 1, -1, -1)] + [idx(0, j) for j in range(n - 1, 0, -1)]
    Pb, Qb = P[ring], Q[ring]
    nb = unit(Pb / (r * r))
    rows = [Pb + (Qb - Pb) * t + nb * (0.0035 * np.sin(np.pi * t)) for t in (0.10, 0.55)]
    V = np.concatenate([P, Q] + rows)
    F = Fo + [tuple(i + k for i in f[::-1]) for f in Fo]
    mats = [0] * len(Fo) + [5] * len(Fo)
    m4 = len(ring)
    seqs = [np.array(ring), 2 * k + np.arange(m4), 2 * k + m4 + np.arange(m4), np.array(ring) + k]
    for q0, q1 in zip(seqs[:-1], seqs[1:]):
        for i in range(m4):
            F.append((int(q0[i]), int(q0[(i + 1) % m4]), int(q1[(i + 1) % m4]), int(q1[i])))
            mats.append(5)
    parts, mat_of = [(V, F)], [np.array(mats)]
    across = [np.concatenate([P[:, 0], np.ones(len(V) - k)])]
    low = [np.concatenate([(1.0 - rr) * thb * 0.13, np.ones(len(V) - k)])]

    def add(Vp, Fp, mi):
        parts.append((Vp, Fp))
        mat_of.append(np.full(len(Fp), mi, dtype=int))
        across.append(np.full(len(Vp), 1.0))
        low.append(np.full(len(Vp), 1.0))

    def at_(d):
        """A direction's point on the shell, the way the shell looks there, and two directions along it."""
        q = _shell_points(unit(np.asarray(d, dtype=float))[None], r)[0][0]
        nn = unit(q / (r * r))
        t1 = unit(np.cross(Z, nn))
        return q, nn, t1, np.cross(nn, t1)

    def level(z, lons, push=0.0):
        """The shell's points at a height z (from the head's middle) for the longitudes lons."""
        sl = np.sign(z) * (abs(z) / r[2]) ** (1.0 / (0.92 if z > 0 else 0.78))
        cl = np.sqrt(max(0.0, 1.0 - sl * sl))
        q = _shell_points(np.stack([cl * np.cos(lons), cl * np.sin(lons), np.full(len(lons), sl)], axis=1), r)[0]
        q[:, 1] *= 1.0 + push * np.clip(np.sin(lons), 0.0, 1.0) ** 2
        return q

    add(*_bead(Pb - nb * 0.0012, nb, 0.0042, 10), 1)         # the bead on the edge
    for sg in (1.0, -1.0):
        q, nn, t1, t2 = at_([sg, 0.10, 0.10])                # a pivot's cover
        add(*Fm.lump(q + nn * 0.002, (0.016, 0.016, 0.0055), B.axes(t1, t2, nn), seg=20), 1)
        add(*Fm.lump(q + nn * 0.0065, (0.0045, 0.0045, 0.002), B.axes(t1, t2, nn), seg=10), 4)
        q, nn, t1, t2 = at_([sg, -0.50, -0.40])              # a post for a tether, low behind the ear
        add(*Fm.tube(np.array([q - nn * 0.002, q + nn * 0.009]), 0.0050, seg=12, caps=("flat", "flat")), 4)
        add(*Fm.lump(q + nn * 0.0095, (0.0105, 0.0105, 0.0022), B.axes(t1, t2, nn), seg=16), 4)
        for d, long_ in (([sg * 0.30, 0.52, 0.80], 0.024), ([sg * 0.30, -0.58, 0.76], 0.030)):       # vents: before the crown, behind it
            q, nn, t1, t2 = at_(d)
            fwd = unit(Y - nn * (Y @ nn))
            sid = np.cross(nn, fwd)
            tt = np.linspace(0.0, 2 * np.pi, 28, endpoint=False)
            oval = q + nn * 0.0022 + fwd * (long_ * np.cos(tt))[:, None] + sid * (0.0085 * np.sin(tt))[:, None]
            add(*Fm.loop(oval, 0.0030, seg=8), 1)
            add(*Fm.lump(q + nn * 0.0002, (long_ - 0.001, 0.0075, 0.0012), B.axes(fwd, sid, nn), seg=16), 5)
    if peak and not full:                                    # a peak over the brow
        lons = np.linspace(26 * DEG, 154 * DEG, 25)
        root_ = level(0.052 * s, lons)
        nh = unit(root_ * np.array([1.0, 1.0, 0.0]) / (r * r))
        fw = unit(0.5 * nh + 0.65 * Y)
        L = 0.003 + 0.060 * np.sin(np.linspace(0.0, np.pi, 25)) ** 0.8
        vv = np.linspace(0.0, 1.0, 6)
        top = root_[:, None, :] - nh[:, None, :] * 0.001 + fw[:, None, :] * (L[:, None] * vv[None, :])[:, :, None] - Z * (0.16 * L[:, None] * vv[None, :] ** 2)[:, :, None]
        add(*_slab(top, Z, 0.0036), 0)
    if full:
        lons = np.linspace(-4 * DEG, 184 * DEG, 32)
        bar = level(-0.54 * r[2], lons, 0.10)
        bar *= (1.0 - 0.014 / np.linalg.norm(bar, axis=1))[:, None]
        add(*Fm.tube(bar, 0.0150, 0.27 * r[2], up=Z, seg=16, power=3.0), 0)
        # the visor: a clear curved sheet with a thickness, from pivot to pivot
        lons = np.linspace(4 * DEG, 176 * DEG, 56)
        zs_ = np.linspace(-0.34 * r[2] - 0.012, 0.040 * s + 0.014, 9)
        grid = np.stack([level(z, lons, 0.10 * float(np.clip((0.040 * s - z) / (0.040 * s + 0.56 * r[2]), 0.0, 1.0))) for z in zs_], axis=1)
        nv_ = unit(grid / (r * r))
        add(*_slab(grid + nv_ * 0.0046, nv_, 0.0026), 2)
    zs = -0.80 * r[2]
    strap = Fm.along(np.array([[-0.078, 0.02, zs + 0.004], [-0.066, 0.058, zs - 0.040], [0.0, 0.088, zs - 0.058],
                               [0.066, 0.058, zs - 0.040], [0.078, 0.02, zs + 0.004]]) * np.array([s, s, 1.0]), 30)
    sv, sf = Fm.tube(strap, 0.0105, 0.0013, up=X, seg=10, caps=("flat", "flat"))
    if not full:                                             # behind a chin bar the strap is not seen
        add(sv, sf, 3)
        add(*Fm.lump(strap[9], (0.014, 0.010, 0.004), seg=12), 4)
    V, Fj = Fm.join(parts)
    V = (V @ body.lean_matrix.T) + c                         # the head leans with the back
    me = _mesh(name, V, Fj)
    me.polygons.foreach_set("material_index", np.concatenate(mat_of))
    _attr(me, "rest", V)
    _attr(me, "across", np.concatenate(across))
    _attr(me, "low", np.concatenate(low))
    _attr(me, "su", V[:, 0] - V[:, 1])
    _attr(me, "sv", np.zeros(len(V)))
    ob = _object(name, me, coll, root, [Sf.shell(name + ".paint", colour, stripe, worn), Sf.plain(name + ".trim", (0.012, 0.012, 0.013), 0.55, bump=0.00006),
                                        Sf.glass(name + ".visor", **{"smoke": dict(tint=(0.012, 0.013, 0.015), mirror=0.3),
                                                                     "mirror": dict(tint=(0.10, 0.11, 0.13), mirror=0.85)}.get(visor, {})),
                                        Sf.webbing(name + ".strap"),
                                        Sf.plain(name + ".metal", (0.55, 0.55, 0.56), 0.28, metallic=1.0), Sf.knit(name + ".liner", (0.02, 0.02, 0.022))])
    _groups(ob, {"head": np.ones(len(V))})
    sub = ob.modifiers.new("round", "SUBSURF")
    sub.levels = sub.render_levels = 2
    posts = []
    for sg in (1.0, -1.0):
        q, nn, _, _ = at_([sg, -0.50, -0.40])
        posts.append((q + nn * 0.006) @ body.lean_matrix.T + c)
    return ob, posts


def _cap(body, coll, root, name, colour):
    c, hr = _head_centre(body)
    r = hr + 0.007
    U, F = Fm.lump(np.zeros(3), np.ones(3), seg=64)
    P, lat, lon = _shell_points(unit(U), r, 0.9, 0.95)
    zb = -0.02
    t = np.clip((zb - P[:, 2]) / (0.3 * r[2]), 0.0, 1.0)
    P[:, 2] = np.where(P[:, 2] < zb, zb + 0.003 * t, P[:, 2])
    P[:, :2] *= (1.0 - 0.5 * t * t)[:, None]
    rho = np.hypot(P[:, 0], P[:, 1])
    near = (lon + np.pi / 6) % (np.pi / 3) - np.pi / 6
    sd = np.where(P[:, 2] > zb + 0.004, rho * near, 0.05)
    brim = Fm.lump(np.array([0.0, r[1] + 0.035, zb + 0.004]), (0.080, 0.078, 0.0038), B.rot(X, -10 * DEG), seg=32)
    button = Fm.lump(np.array([0.0, 0.0, r[2] + 0.001]), (0.008, 0.008, 0.004), seg=12)
    V, Fj = Fm.join([(P, [tuple(f) for f in F]), brim, button])
    k = len(V) - len(P)
    V = (V @ body.lean_matrix.T) + c
    me = _mesh(name, V, Fj)
    _attr(me, "rest", V)
    _seams(me, np.concatenate([sd, np.full(k, 0.05)]), np.concatenate([P[:, 2], np.zeros(k)]))
    ob = _object(name, me, coll, root, [Sf.cloth(name + ".cloth", colour)])
    _groups(ob, {"head": np.ones(len(V))})
    sub = ob.modifiers.new("round", "SUBSURF")
    sub.levels = sub.render_levels = 2
    return ob


def _under(body, coll, root, name, voxel, hood, colour, rng):
    """The head and the neck in a knitted under-hood; `hood`: a hood of the suit's cloth over it instead."""
    J, s = body.J, body.stature / 1.756
    c, hr = _head_centre(body)
    nr = 0.5 * body.m["neck thickness"]
    grow = 0.016 if hood else 0.003
    parts = [Fm.lump(c, hr + grow, body.lean_matrix, seg=32),
             Fm.tube(np.array([J["neck"] - Z * 0.03, J["skull"], c]), [nr + grow * 2, nr + grow, nr], seg=24)]
    if hood:
        path = np.array([c + np.array([0, -0.012, 0.0]), J["skull"] + np.array([0, -0.02, 0.0]), J["neck"] + np.array([0, -0.012, 0.0]), J["neck"] - Z * 0.05])
        parts.append(Fm.tube(path, [0.085 * s, 0.092 * s, 0.11 * s, 0.14 * s], [0.10 * s, 0.092 * s, 0.10 * s, 0.11 * s], up=Y, seg=28))
    me = _skin(name, parts, voxel, 4)
    V, N = _co(me), _normals(me)
    hgt = (V - J["neck"]) @ unit(J["skull"] - J["neck"])
    top = float((J["skull"] - J["neck"]) @ unit(J["skull"] - J["neck"]))
    if hood:
        al, r, ang = Fm.chart(V, J["neck"] - Z * 0.05, c + Z * 0.1, -Y)
        per = 2 * np.pi * 0.10
        f = Fm.draw_folds(rng, 12, (0.0, 0.20), (-per / 2, per / 2), (0.06, 0.14), (0.007, 0.012), (0.002, 0.0045), 0.4, 0.6)
        V = V + N * (Fm.folds(f, al, ang * 0.10, per) + _waves(rng, V, 5, (0.05, 0.11), 0.0015))[:, None]
        _set_co(me, V)
        _seams(me, np.where(V[:, 2] > J["neck"][2], V[:, 0], 0.05), V[:, 1])
    _attr(me, "rest", V)
    ob = _object(name, me, coll, root, [Sf.cloth(name + ".cloth", colour) if hood else Sf.knit(name + ".knit")])
    wh = step((hgt - top + 0.025) / 0.05)
    wn = (1 - wh) * step((hgt + 0.012) / 0.035)
    _groups(ob, {"head": wh, "neck": wn, "chest": (1 - wh) * (1 - wn)})
    return ob


# ---------------------------------------------------------------------- the harness
def _harness(body, suit, W, coll, root, name, width=0.048, thick=0.0022, yoke=None, strap=None):
    """Two straps over the shoulders and two over the lap that meet in a buckle; they lie on the suit and go
    with it, and their far ends stay with the seat. The suit is pressed in under them and stands in a roll
    beside them. yoke: the places of the helmet's two posts: a collar is made that stands behind the helmet
    and rests on the shoulders, with a leg down the chest under each shoulder strap (the strap lies on the
    leg) and a short slack tether to each post. strap: a function that makes a strap, called once for each of
    the four as strap(path=[((x, y, z), normal), ...], width=, thickness=, ends=("cut", "cut"), name=,
    collection=) and expected to return one mesh object in the figure's frame (`fitout.parts.strap` is one):
    its straps are tied to the bones as the kit's own are and the harness keeps only buckle and adjusters.
    Returns (the harness, [(place, upward)] for a label on each shoulder strap, the yoke or None, the
    straps another kit made)."""
    me = suit.data
    V = _co(me)
    m, s, up = body.m, body.stature / 1.756, body.up
    sh = m["shoulder height"]
    bvh = BVHTree.FromPolygons(V.tolist(), _faces(me))

    def onto(p):
        loc, nrm, _, _ = bvh.find_nearest(Vector(p))
        return np.array(loc), np.array(nrm)

    front = 0.012 + m["chest depth"] + 0.02
    lines = []
    for sg in (1.0, -1.0):
        lines.append((np.array([up(p) for p in ([sg * 0.085 * s, -0.075, sh - 0.11], [sg * 0.090 * s, -0.012, sh + 0.004],
                                                 [sg * 0.094 * s, 0.075 * s, sh + 0.04], [sg * 0.090 * s, 0.20 * s, sh - 0.06],
                                                 [sg * 0.072 * s, front, sh - 0.22 * s], [sg * 0.042 * s, front, 0.215 * s],
                                                 [sg * 0.020 * s, front, 0.150 * s])]), (0.10, 0.24), 70))
        lines.append((np.array([up(p) for p in ([sg * 0.27 * s, 0.03, 0.035], [sg * 0.205 * s, 0.10 * s, 0.135 * s],
                                                 [sg * 0.125 * s, 0.20 * s, 0.175 * s], [sg * 0.032 * s, front, 0.150 * s])]), (0.10, 0.30), 40))
    paths = []
    for pts, (f0, f1), n in lines:
        P = Fm.along(pts, n)
        w = step((np.linspace(0, 1, n) - f0) / (f1 - f0))
        C = np.array([p + w_ * (onto(p)[0] - p) for p, w_ in zip(P, w)])
        paths.append((_even(C), w))
    upv = up([0.0, 0.0, 1.0]) - up([0.0, 0.0, 0.0])
    over, legs = [], []                                      # how far a strap is lifted by what lies under it
    for k_, (C, w) in enumerate(paths):
        run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        if yoke is None or k_ % 2:
            over.append(np.zeros(len(C)))
            legs.append(np.zeros(len(C), dtype=bool))
            continue
        a_ = run[int(np.argmax(C @ upv))] - 0.035
        over.append(0.0115 * step((run - a_ + 0.015) / 0.03) * step((a_ + 0.305 - run) / 0.03))
        legs.append((run >= a_) & (run <= a_ + 0.29))
    # the suit gives under the straps and swells beside them
    Nrm = _normals(me)
    h, under = np.zeros(len(V)), np.zeros(len(V))
    for k_, (C, w) in enumerate(paths):
        on = C[w > 0.9]
        d = Fm.to_path(V, on)
        if legs[k_].any():                                   # a leg of the yoke is wider than the strap on it
            d = np.minimum(d, Fm.to_path(V, C[legs[k_]]) - 0.009)
        lie = step((0.5 * width + 0.004 - d) / 0.008)
        h += -0.0042 * lie + 0.0030 * np.exp(-((d - 0.5 * width - 0.012) / 0.009) ** 2)
        under = np.maximum(under, lie)
    if "rub" in me.attributes:
        _attr_set(me, "rub", np.maximum(_attr_get(me, "rub"), under))
    V2 = V + Nrm * h[:, None]
    keys = me.shape_keys
    if keys is not None:                                     # every shape of the suit moves with its basis
        for kb in keys.key_blocks:
            a = np.empty(len(V) * 3, dtype=np.float32)
            kb.data.foreach_get("co", a)
            kb.data.foreach_set("co", (a.reshape(-1, 3) + (Nrm * h[:, None]).astype(np.float32)).ravel())
    _set_co(me, V2)
    bvh = BVHTree.FromPolygons(V2.tolist(), _faces(me))
    tree = KDTree(len(V2))
    for i, p in enumerate(V2):
        tree.insert(p, i)
    tree.balance()
    SV, SF, su, sv, free = [], [], [], [], []
    across = np.linspace(-1.0, 1.0, 5)
    slabs, made = [], []
    for k_, (C, w) in enumerate(paths):
        t = unit(np.gradient(C, axis=0))
        base = len(SV)
        run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        nrm = []
        for i in range(len(C)):
            n0 = onto(C[i])[1]
            air = unit(np.cross(t[i], np.cross(Z, t[i]) if abs(t[i] @ Z) < 0.9 else X))     # between the seat and the body
            nrm.append(unit(n0 * w[i] + (1 - w[i]) * air))
        nrm = unit(_even(np.array(nrm), 3))
        if legs[k_].any():
            ii = np.where(legs[k_])[0]
            lat_ = unit(np.cross(t[ii], nrm[ii]))
            top = C[ii][:, None, :] + nrm[ii][:, None, :] * 0.0110 + lat_[:, None, :] * (across * 0.033)[None, :, None]
            slabs.append(_slab(top, nrm[ii][:, None, :], 0.0100))
        if strap is not None:                                # another kit's strap along the same line
            pts = [(tuple(C[i] + nrm[i] * (over[k_][i] + 0.0012 + 0.5 * thick)), tuple(nrm[i])) for i in range(0, len(C), 2)]
            so = strap(path=pts, width=width, thickness=thick, ends=("cut", "cut"), name="%s.strap.%d" % (name, k_), collection=coll)
            made.append((so, C, w))
            continue
        for i in range(len(C)):
            n0 = nrm[i]
            lat = unit(np.cross(t[i], n0))
            row = [C[i] + n0 * over[k_][i] + lat * (a * 0.5 * width) for a in across]
            arch = 1.0 - 0.18 * across * across
            for lift in (thick + 0.0016, 0.0012):
                for p, ar in zip(row, arch):
                    SV.append(p + n0 * lift * (ar if lift > 0.002 else 1.0))
                    su.append(run[i])
                    free.append(1.0 - w[i])
            sv += list(across) + list(across)
        for i in range(len(C) - 1):
            a, b = base + i * 10, base + (i + 1) * 10
            for j in range(4):
                SF.append((a + j, a + j + 1, b + j + 1, b + j))
                SF.append((a + 5 + j, b + 5 + j, b + 5 + j + 1, a + 5 + j + 1))
            SF.append((a, b, b + 5, a + 5))
            SF.append((a + 4, a + 9, b + 9, b + 4))
    SV = np.array(SV).reshape(-1, 3)
    mats = [0] * len(SF)
    extra = []
    bc, bn = onto(up([0.0, front, 0.150 * s]))
    e1 = unit(np.cross(Z, bn))
    R = B.axes(e1, np.cross(bn, e1), bn)
    stem = np.array([bc + bn * 0.001, bc + bn * 0.015])
    extra.append(Fm.tube(stem, 0.034, 0.029, up=R[:, 1], seg=28, power=4.0, caps=("flat", "flat")))
    extra.append(Fm.tube(np.array([bc + bn * 0.013, bc + bn * 0.020]), 0.017, seg=24, caps=("flat", "flat")))
    for C, w in paths[::2]:                                  # an adjuster on each shoulder strap
        i = int(0.52 * len(C))
        c0, n0 = onto(C[i])
        t = unit(C[i + 1] - C[i - 1])
        lat = unit(np.cross(t, n0))
        extra.append(Fm.lump(c0 + n0 * (thick + 0.002), (0.5 * width + 0.005, 0.011, 0.0042), B.axes(lat, t, np.cross(lat, t)), seg=16))
    EV, EF = Fm.join(extra)
    k0 = len(SV)
    allV = np.concatenate([SV, EV])
    allF = SF + [tuple(i + k0 for i in f) for f in EF]
    hm = _mesh(name, allV, allF)
    hm.polygons.foreach_set("material_index", np.array(mats + [1] * len(EF)))
    _attr(hm, "rest", allV)
    _attr(hm, "su", np.concatenate([su, np.zeros(len(EV))]))
    _attr(hm, "sv", np.concatenate([sv, np.zeros(len(EV))]))
    ob = _object(name, hm, coll, root, [Sf.webbing(name + ".webbing"), Sf.plain(name + ".metal", (0.50, 0.50, 0.52), 0.30, metallic=1.0, bump=0.00002)])
    near = np.array([tree.find(p)[1] for p in allV])
    near[k0:] = near[k0]                                     # the buckle and the adjusters move as one piece each
    off = k0
    for vp, fp in extra:
        near[off:off + len(vp)] = tree.find(vp.mean(axis=0))[1]
        off += len(vp)
    fr = np.concatenate([np.array(free), np.zeros(len(EV))])
    Wh = {b: w[near] * (1.0 - fr) for b, w in W.items()}
    Wh["pelvis"] = Wh.get("pelvis", np.zeros(len(allV))) + fr
    _groups(ob, Wh)
    spots = []
    for k_, (C, w) in enumerate(paths):                      # a woven label on each shoulder strap, above its adjuster
        if k_ % 2 == 0:
            i = int(0.40 * len(C))
            spots.append((C[i] + onto(C[i])[1] * (0.004 + over[k_][i]), unit(C[i - 2] - C[i + 2])))
    yk = _yoke(body, coll, root, name.rsplit(".", 1)[0] + ".yoke", slabs, yoke) if yoke is not None else None
    others = []
    for so, C, w in made:                                    # tie another kit's straps to the bones as the kit's own are
        P = np.array([so.matrix_world @ v.co for v in so.data.vertices])
        so.matrix_world = root.matrix_world
        _set_co(so.data, P)
        if "rest" not in so.data.attributes:
            _attr(so.data, "rest", P)
        nearest = np.array([tree.find(q)[1] for q in P])
        along = np.argmin(np.linalg.norm(P[:, None, :] - C[None, ::3, :], axis=2), axis=1) * 3
        fr = 1.0 - w[np.minimum(along, len(w) - 1)]
        Ws = {b: wt[nearest] * (1.0 - fr) for b, wt in W.items()}
        Ws["pelvis"] = Ws.get("pelvis", np.zeros(len(P))) + fr
        so.parent = root
        md = so.modifiers.new("bones", "ARMATURE")
        md.object, md.use_deform_preserve_volume = root, True
        _groups(so, Ws)
        others.append(so)
    return ob, spots, yk, others


def _yoke(body, coll, root, name, legs, posts):
    """The collar of a head restraint: a plate that stands behind the helmet up to a third of its height
    and comes round to the shoulders, the two legs under the shoulder straps, a slack tether to each post
    of the helmet. It goes with the chest; the tethers go with the chest at one end and the head at the other."""
    m, s, up = body.m, body.stature / 1.756, body.up
    lean = body.lean_matrix
    sh = m["shoulder height"]
    zc, r2 = m["sitting height"] - 0.5 * m["head height"], 0.5 * m["head height"] + 0.022 * s
    cy, Rc = 0.112 * s - 0.030, 0.120
    z0, z1 = sh + 0.012, zc - 0.56 * r2 + 0.050
    ang = np.linspace(-78 * DEG, 78 * DEG, 27)
    low = z0 + 0.020 * np.cos(ang)
    high = low + 0.022 + (z1 - z0 - 0.042) * np.clip(np.cos(ang), 0.0, 1.0) ** 1.3
    vv = np.linspace(0.0, 1.0, 7)
    top = np.array([[up([Rc * np.sin(a), cy - Rc * np.cos(a), lo_ + (hi_ - lo_) * v]) for v in vv] for a, lo_, hi_ in zip(ang, low, high)])
    out = np.array([lean @ np.array([np.sin(a), -np.cos(a), 0.0]) for a in ang])
    parts = [_slab(top, out[:, None, :], 0.012)] + list(legs)
    mats = [np.zeros(len(parts[0][1]), dtype=int)] + [np.zeros(len(f), dtype=int) for _, f in legs]
    tether = [np.zeros(len(v)) for v, _ in parts]
    for sg, post in zip((1.0, -1.0), posts):
        a = sg * 20 * DEG
        hi_ = float(np.interp(abs(a), ang[13:], high[13:]))
        o = lean @ np.array([np.sin(a), -np.cos(a), 0.0])
        p_a = up([Rc * np.sin(a), cy - Rc * np.cos(a), hi_ - 0.014]) + o * 0.002
        mid = 0.5 * (p_a + post) + unit(o + lean @ np.array([sg, 0.0, 0.0])) * 0.024 - (up([0, 0, 1.0]) - up([0, 0, 0.0])) * 0.012
        path = Fm.along(np.array([p_a, mid, post]), 14)
        v_, f_ = Fm.tube(path, 0.0095, 0.0011, up=unit(o + lean @ np.array([sg, 0.0, 0.0])), seg=10, caps=("flat", "flat"))
        parts.append((v_, f_))
        mats.append(np.ones(len(f_), dtype=int))
        tether.append(np.clip((v_ - p_a) @ (post - p_a) / ((post - p_a) @ (post - p_a)), 0.0, 1.0))
        clip_ = Fm.lump(p_a, (0.012, 0.012, 0.004), B.axes(unit(np.cross(Z, o)), np.cross(o, unit(np.cross(Z, o))), o), seg=12)
        parts.append(clip_)
        mats.append(np.full(len(clip_[1]), 2, dtype=int))
        tether.append(np.zeros(len(clip_[0])))
    V, F = Fm.join(parts)
    me = _mesh(name, V, F)
    me.polygons.foreach_set("material_index", np.concatenate(mats))
    t = np.concatenate(tether)
    _attr(me, "rest", V)
    _attr(me, "su", t * 0.15)
    _attr(me, "sv", np.zeros(len(V)))
    ob = _object(name, me, coll, root, [Sf.plain(name + ".plate", (0.016, 0.016, 0.018), 0.62, bump=0.00010, scale=700.0), Sf.webbing(name + ".tether"),
                                        Sf.plain(name + ".metal", (0.50, 0.50, 0.52), 0.30, metallic=1.0, bump=0.00002)])
    _groups(ob, {"chest": 1.0 - t, "head": t})
    sub = ob.modifiers.new("round", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return ob


def _even(P, times=2):
    """A row of points without its small waves (the ends stay)."""
    P = np.array(P, dtype=float)
    for _ in range(times):
        P[1:-1] = 0.25 * P[:-2] + 0.5 * P[1:-1] + 0.25 * P[2:]
    return P


def _object(name, me, coll, root, mats):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    for mt in mats:
        me.materials.append(mt)
    ob.parent = root
    md = ob.modifiers.new("bones", "ARMATURE")
    md.object, md.use_deform_preserve_volume = root, True
    return ob


# ---------------------------------------------------------------------- keys
def _curves(idb):
    """The F-curves of a datablock's own slot of its action (Blender 4.4 on), or of its action."""
    ad = getattr(idb, "animation_data", None)
    if ad is None or ad.action is None:
        return None
    slot = getattr(ad, "action_slot", None)
    if slot is None or not hasattr(ad.action, "layers"):
        return ad.action.fcurves
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return bag.fcurves
    return None


def _full(owner, path):
    idb = owner.id_data
    if owner == idb:
        return idb, path
    return idb, owner.path_from_id() + "." + path


def _curve(owner, path, index):
    idb, full = _full(owner, path)
    for _ in range(2):
        fcs = _curves(idb)
        fc = fcs.find(full, index=max(0, index)) if fcs is not None else None
        if fc is not None:
            return fc
        if not owner.keyframe_insert(path, index=index, frame=0.0):
            break
    raise RuntimeError("operate: %s.%s cannot be keyed" % (getattr(owner, "name", owner), path))


def write_keys(owner, path, values, x):
    """Key owner.path with one key per row of `values` ((N,) or (N, k)) at the frames x (N,), straight lines
    between, in bulk. The same curves that `channels.bake` writes."""
    v = np.asarray(values, dtype=np.float64)
    cols = v.reshape(len(v), -1)
    wide = v.ndim == 2
    lin = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["LINEAR"].value
    for c in range(cols.shape[1]):
        fc = _curve(owner, path, c if wide else -1)
        pts = fc.keyframe_points
        pts.clear()
        pts.add(len(x))
        co = np.empty(2 * len(x), dtype=np.float32)
        co[0::2], co[1::2] = x, cols[:, c]
        pts.foreach_set("co", co)
        pts.foreach_set("interpolation", np.full(len(x), lin, dtype=np.int32))
        fc.extrapolation = "CONSTANT"
        fc.update()
        if len(fc.keyframe_points) != len(x):
            raise RuntimeError("operate: %d of %d keys were left on %s: steps too near each other; thin with `every`"
                               % (len(fc.keyframe_points), len(x), fc.data_path))


def read_keys(owner, path, x, width):
    """The curves of owner.path read at the frames x: (N, width) (width 0: (N,))."""
    idb, full = _full(owner, path)
    fcs = _curves(idb)
    out = np.empty((len(x), max(1, width)))
    for c in range(max(1, width)):
        fc = fcs.find(full, index=c)
        out[:, c] = [fc.evaluate(float(f)) for f in x]
    return out if width else out[:, 0]


# ---------------------------------------------------------------------- the figure
FIGURES = {}                                             # the figures of this Blender process, by the name of their armature


def attach(name):
    """The `Figure` of that name again. In a later module of the same build (the motion module, a shot's
    module) it is the one that was built, with its last motion: `fig.shot(frames_before=B)` puts that motion
    on the shot's clock. In a file that was saved and opened again it is a new `Figure` round the objects of
    the file, its body made again from the measures kept on the armature: it can be planned and baked again
    (a second bake replaces the first) but has no motion of its own yet."""
    fig = FIGURES.get(name)
    try:
        if fig is not None and bpy.data.objects.get(fig.root.name) == fig.root:
            return fig
    except ReferenceError:                               # its objects are gone (another file was opened)
        pass
    root = bpy.data.objects.get(name)
    if root is None or "operate_figure" not in root:
        raise ValueError("operate: there is no figure %r in this file (`operate.figure` builds one)" % name)
    d = json.loads(root["operate_figure"])
    body = B.Body(**d["body"])
    body.bind({k: np.array(v, dtype=float) for k, v in d["wrists"].items()} if d.get("wrists") else None)
    get = lambda names: {k: bpy.data.objects[v] for k, v in names.items() if v in bpy.data.objects}     # noqa: E731
    fig = Figure(root.name, body, root, get(d["parts"]), root.users_collection[0] if root.users_collection else None, get(d["patches"]))
    if "operate" in root:
        c = json.loads(root["operate"])
        fig.clock = {k: c[k] for k in ("rate", "t0", "fps", "first_frame", "frames_before", "every", "n")}
    for sd in B.SIDES:                                   # what the gloves were pressed on is in their modifiers
        if "glove." + sd in fig.parts:
            fig.pressed[sd] = [md.target for md in fig.parts["glove." + sd].modifiers if md.type == "SHRINKWRAP" and md.target is not None]
    FIGURES[root.name] = fig
    return fig


class Figure:
    def __init__(self, name, body, root, parts, coll, patches=None):
        self.name, self.body, self.root, self.parts, self.collection = name, body, root, parts, coll
        self.patches = patches or {}
        self.seconds = 0.0
        self.keyed, self.lines, self.clock = [], [], None
        self.pressed, self.motion, self.carried = {"R": [], "L": []}, None, []
        self.rest = {b.name: np.array(b.matrix_local) for b in root.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in root.data.bones}

    def say(self, line):
        self.lines.append(line)
        print(line, flush=True)

    @property
    def materials(self):
        """The figure's material slots: {slot: material}. A slot is named after the part and what it is, as
        in "cloth", "glove", "helmet.paint", "harness.webbing", "label"."""
        out = {}
        for ob in list(self.parts.values()) + list(self.patches.values()):
            for mt in ob.data.materials:
                if mt is not None:
                    out[mt.get("operate_slot", mt.name)] = mt
        return out

    def dress(self, slot, material):
        """Put another material in a slot, on every part that has it (a builder's own cloth, a material that
        another kit has worn). The attributes a material may read are listed in the kit's README. Returns
        the material that was there."""
        old = self.materials[slot]
        material["operate_slot"] = slot
        for ob in list(self.parts.values()) + list(self.patches.values()):
            for i, mt in enumerate(ob.data.materials):
                if mt == old:
                    ob.data.materials[i] = material
        return old

    def label(self, name, material=None):
        """Show one of the flat places for labels (`fig.patches`: they are built hidden from the render),
        with your material on it (its UV map runs 0..1 across and up as it is read); without a material it
        shows as a blank woven label. Returns the object."""
        ob = self.patches[name]
        if material is not None:
            material["operate_slot"] = "patch." + name
            ob.data.materials[0] = material
        ob.hide_render = False
        return ob

    def cost(self):
        """What the figure costs whoever renders it: the triangles of every part as it is rendered (after
        its rounding), the seconds its building took and the most memory the process has held (GB)."""
        import resource
        dg = bpy.context.evaluated_depsgraph_get()
        tri = {}
        for k, ob in list(self.parts.items()) + [("patch." + k, o) for k, o in self.patches.items()]:
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            a = np.zeros(len(me.polygons), dtype=np.int32)
            me.polygons.foreach_get("loop_total", a)
            tri[k] = int((a - 2).sum())
            ev.to_mesh_clear()
        out = dict(triangles=sum(tri.values()), parts=tri, seconds=self.seconds,
                   memory=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576.0)
        self.say("OPERATE cost %s: %d triangles as rendered (%s), built in %.0f s, %.1f GB at most in memory"
                 % (self.name, out["triangles"], ", ".join("%s %d" % (k, v) for k, v in sorted(tri.items(), key=lambda kv: -kv[1])[:5]),
                    out["seconds"], out["memory"]))
        return out

    def blur(self, steps=1):
        """The same motion steps on every part and on the bones' object, so that no part loses what another
        shows between two frames."""
        for ob in [self.root] + list(self.parts.values()) + list(self.patches.values()):
            ob.cycles.use_motion_blur = True
            ob.cycles.motion_steps = int(steps)
            if ob.type == "MESH":
                ob.cycles.use_deform_motion = True

    def press(self, side, target, bulge=0.0011, reach=0.007):
        """Let a glove give where it lies on `target` (a mesh object of the scene, closed, its normals out):
        what would be inside it is laid on its surface, and the glove swells by `bulge` near it. `check`
        measures the glove against the meshes given here when it is given none."""
        ob = self.parts["glove." + side]
        if target not in self.pressed[side]:
            self.pressed[side].append(target)
        if "press" not in ob.vertex_groups:
            ob.vertex_groups.new(name="press").add(list(range(len(ob.data.vertices))), 0.0, "REPLACE")
        tag = target.name
        pm = ob.modifiers.new("near " + tag, "VERTEX_WEIGHT_PROXIMITY")
        pm.vertex_group, pm.target, pm.proximity_mode, pm.proximity_geometry = "press", target, "GEOMETRY", {"FACE"}
        pm.min_dist, pm.max_dist, pm.falloff_type = float(reach), 0.0, "SMOOTH"
        dm = ob.modifiers.new("swell " + tag, "DISPLACE")
        dm.direction, dm.vertex_group, dm.strength, dm.mid_level = "NORMAL", "press", float(bulge), 0.0
        sw = ob.modifiers.new("on " + tag, "SHRINKWRAP")
        sw.target, sw.wrap_method, sw.wrap_mode, sw.offset = target, "NEAREST_SURFACEPOINT", "OUTSIDE", 0.0
        names = [md.name for md in ob.modifiers]
        if "round" in names:                                 # the rounding stays last
            ob.modifiers.move(names.index("round"), len(names) - 1)
        return sw

    # ---- keys
    def series(self, motion):
        """What is keyed: [(owner, path, values)] from a Motion."""
        out = []
        pb = self.root.pose.bones
        moved = {owner.name for owner, path, _ in self.keyed if path == "location"}     # keyed by the bake before this one
        for b, (loc, q) in motion.local(self.rest, self.parent).items():
            pb[b].rotation_mode = "QUATERNION"
            out.append((pb[b], "rotation_quaternion", q))
            if b in moved or np.abs(loc).max() > 1e-6:       # a bone that moved before is keyed again, back at rest: no old curve plays on
                out.append((pb[b], "location", loc))
        bind = self.body.bind()
        suit = self.parts["suit"].data.shape_keys
        for sd in B.SIDES:
            e0 = float(bind["arms"][sd].elbow[0])
            e = motion.drive["elbow." + sd]
            reach = motion.arms[sd].reach
            vals = {"bend." + sd: np.clip((e - e0) / (140.0 - e0), 0.0, 1.0), "straight." + sd: np.clip((e0 - e) / (e0 - 12.0), 0.0, 1.0),
                    "reach." + sd: step((reach - 0.80) / 0.2)}
            for k, v in vals.items():
                if suit is not None and k in suit.key_blocks:
                    out.append((suit.key_blocks[k], "value", v))
            gk = self.parts["glove." + sd].data.shape_keys
            hand = self.body.hand(sd)
            for dg in B.DIGITS:
                lim = np.array(B.LIMITS["thumb" if dg == "thumb" else "finger"])[1:, 1] * DEG
                d0 = float(np.clip(np.mean(hand.rest[dg][1:] / lim), 0.0, 1.0))
                v = np.clip((motion.drive["%s.%s" % (dg, sd)] - d0) / (0.85 - d0), 0.0, 1.0)
                if gk is not None and "close." + dg in gk.key_blocks:
                    out.append((gk.key_blocks["close." + dg], "value", v))
        return out

    def bake(self, motion, fps=24, first_frame=1, frames_before=0, every=1, quiet=False):
        """Key the whole figure from a Motion: one key per step of the data, at the step's time, straight
        lines between (`every`: only every n-th step). Step i lands on frame
        first_frame + (motion.t0 + i / rate) * fps - frames_before: the scene's clock, whose zero is frame 1
        of the first shot; frames_before: the frames of the shots before this one. Uses `channels.bake` of the
        kit when it is there (the same curves), its own bulk writer otherwise."""
        n, rate = motion.n, motion.rate
        if isinstance(every, bool) or int(every) != every or every < 1:
            raise ValueError("operate: `every` is a whole number of steps, 1 or more (got %r)" % (every,))
        if not np.isfinite([float(first_frame), float(fps), float(frames_before)]).all() or float(fps) <= 0:
            raise ValueError("operate: fps must be above 0, and first_frame and frames_before must be numbers")
        every = int(every)
        x_all = float(first_frame) + (motion.t0 + np.arange(n) / rate) * float(fps) - float(frames_before)
        idx = np.arange(0, n, every)
        if idx[-1] != n - 1:
            idx = np.append(idx, n - 1)
        try:
            import channels                                  # the data package's writer, when the kit has it
            ch = channels if hasattr(channels, "bake") else None
        except ModuleNotFoundError as e:
            if e.name != "channels":
                raise                                        # the writer is there and something it needs is not: that is said, not passed over
            ch = None
        keyed = [(owner, path, np.asarray(vals, dtype=float)) for owner, path, vals in self.series(motion)]
        for owner, path, v in keyed:                         # nothing is written unless all of it can be
            if not np.isfinite(v).all():
                raise ValueError("operate: %s.%s is not a number at step %d; nothing was keyed"
                                 % (owner.name, path, int(np.argmax(~np.isfinite(v.reshape(len(v), -1)).all(axis=1)))))
        curves = 0
        for owner, path, v in keyed:
            if ch is not None:                               # the agreed call has no frames_before: the first frame carries it
                ch.bake(owner, path, v, rate, first_frame=float(first_frame) - float(frames_before), fps=fps, t0=motion.t0, every=every)
            else:
                write_keys(owner, path, v[idx], x_all[idx].astype(np.float32))
            curves += v.shape[1] if v.ndim == 2 else 1
        self.keyed, self.motion = keyed, motion
        self.clock = dict(rate=rate, t0=motion.t0, fps=float(fps), first_frame=float(first_frame), frames_before=float(frames_before),
                          every=int(every), n=n)
        self.root["operate"] = json.dumps(dict(self.clock, writer="channels" if ch is not None else "operate"))
        for ln in ([] if quiet else motion.lines):
            self.say(ln)
        self.say("OPERATE bake %s: %d curves, %d steps at %g a second (every %d kept), frames %.2f to %.2f, written by %s"
                 % (self.name, curves, n, rate, every, x_all[0], x_all[-1], "kit/channels.bake" if ch is not None else "operate's own writer"))
        return dict(curves=curves, frames=(float(x_all[0]), float(x_all[-1])))

    def shot(self, frames_before, fps=None, first_frame=None):
        """The motion of the last bake again, on the clock of another shot: `frames_before` are the frames of
        the shots before it (fps and first_frame stay as they were unless given). Whatever `carry` keyed is
        keyed again with it. For the module of a shot, which is the first to know `frames_before`; it gets
        the figure from `operate.attach(name)`."""
        if self.motion is None or self.clock is None:
            raise ValueError("operate: %s was not baked in this Blender process: plan it and call "
                             "`fig.bake(motion, frames_before=...)` in this module" % self.name)
        c = self.clock
        out = self.bake(self.motion, fps=c["fps"] if fps is None else fps, first_frame=c["first_frame"] if first_frame is None else first_frame,
                        frames_before=frames_before, every=c["every"], quiet=True)
        for obj, target in list(self.carried):
            self.carry(obj, target)
        return out

    def carry(self, obj, target):
        """Key an object of the scene with the poses of a target, on the clock of the last bake: its location
        and its rotation (a quaternion) at every step that was kept, straight lines between, as the bones
        are keyed. The poses are in the seat's frame: the object must stand in that frame (no parent while
        `fig.root` has none, else the same parent as `fig.root`). For a thing that nothing else moves: one
        that the scene's own data moves already is left to that, and `check(meshes=)` tells whether the two
        agree."""
        c = self.clock
        if c is None:
            raise ValueError("operate: bake the figure first: `carry` keys on the clock of the bake")
        M = np.broadcast_to(np.asarray(target.pose, dtype=float), (c["n"], 4, 4))
        idx = np.arange(0, c["n"], c["every"])
        if idx[-1] != c["n"] - 1:
            idx = np.append(idx, c["n"] - 1)
        x = self.frame_of(idx).astype(np.float32)
        obj.rotation_mode = "QUATERNION"
        write_keys(obj, "location", M[idx, :3, 3], x)
        write_keys(obj, "rotation_quaternion", B.steady(B.quat(M[idx, :3, :3])), x)
        self.carried = [(o, t) for o, t in self.carried if o != obj] + [(obj, target)]
        self.say("OPERATE carry %s: keyed with the %d poses of %s" % (obj.name, len(idx), target.name))
        return obj

    def frame_of(self, i):
        c = self.clock
        return c["first_frame"] + (c["t0"] + np.asarray(i, dtype=float) / c["rate"]) * c["fps"] - c["frames_before"]

    def readback(self, samples=600):
        """The largest difference between the curves in the file and the series they were written from, read
        at the times of `samples` steps spread over the whole length, the first and the last among them. Where
        keys were left out (`every` above 1) the steps between the keys are read too, so the number is then
        what leaving them out costs."""
        c = self.clock
        idx = np.unique(np.linspace(0, c["n"] - 1, min(max(2, int(samples)), c["n"])).astype(int))
        x = self.frame_of(idx)
        worst, curves = 0.0, 0
        for owner, path, v in self.keyed:
            got = read_keys(owner, path, x, v.shape[1] if v.ndim == 2 else 0)
            curves += v.shape[1] if v.ndim == 2 else 1
            if not np.isfinite(got).all():
                raise ValueError("operate: the keys of %s.%s are not numbers" % (owner.name, path))
            worst = max(worst, float(np.abs(got - v[idx]).max()))
        self.say("OPERATE readback %s: %d curves read at %d steps, largest difference %.2e%s"
                 % (self.name, curves, len(idx), worst, " (every %d kept: this is what the keys left out cost)" % c["every"] if c["every"] > 1 else ""))
        return worst

    def check(self, motion, steps=12, meshes=None, rounded=False):
        """Measure the gloves on what they hold, in the file as it stands (bones, shape keys and modifiers
        applied, everything in world space), at steps where a hand is closed on a thing.

        meshes: {target (or its name): the mesh object of the scene that is that thing, or a list of them
        (a lever's knob and its shaft)}. The distances are then measured to those objects' own faces, where
        they are at that frame (closed meshes, their normals out; the nearest face's normal says which side a
        point is on, and where a point lies nearest to an edge or a corner the faces between it and the open
        are counted): a thing that is not where the plan has it, that is thinner than the plan's shape or that
        nobody moves shows as a gap, and the line says so loudly when the meshes and the plan's shapes differ
        by more than half a millimetre. Without `meshes` the gloves are measured against the meshes given to
        `press` (all those of that hand, whichever it holds); where there are none, against the plan's ideal
        shapes with what is fixed to them: that says nothing about the objects of the scene, and the line says so.
        steps: a number (that many steps spread over the length, and besides them the last step before each
        hand leaves a thing and the first after it has closed on the next), or the steps themselves.
        rounded: measure the gloves with their subdivision on (several GB at full detail); off, their own
        points are measured.
        Per hand dict(steps, gap, thumb, inside, against): how many closed steps were measured, the largest
        distance of a finger's pad from the thing, of the thumb's pad (the thumb may lie on a finger instead:
        the grip's line says which), and how deep any point of the glove is inside the thing, in metres (None
        where no closed hold was among the steps). It measures points of the glove, not crossings of faces,
        and only closed holds: what a hand does on its way between two things is not checked here."""
        scene = bpy.context.scene
        keep = (scene.frame_current, scene.frame_subframe)
        paused, res = [], {}

        def find(tg, sd):
            tg = getattr(tg, "slips", tg)                    # a rim that slips through the hand is still that rim
            got = meshes.get(tg, meshes.get(tg.name)) if meshes is not None else (self.pressed[sd] or None)
            return None if got is None else list(got) if isinstance(got, (list, tuple)) else [got]

        def ideal(tg, i, P, root):
            Pl = B.at(B.inv(root), P)
            return np.min([o.shape.sdf(B.at(B.inv(o.M(i)), Pl)) for o in [tg] + list(getattr(tg, "also", ()))], axis=0)
        try:
            for sd in B.SIDES:
                ob = self.parts["glove." + sd]
                hold = np.asarray(motion.drive["hold." + sd])
                if np.isscalar(steps):
                    closed = hold >= 1.0
                    turn = np.where(closed[:-1] != closed[1:])[0]
                    idx = np.unique(np.concatenate([np.linspace(0, motion.n - 1, int(steps)).astype(int),
                                                    np.where(closed[turn], turn, turn + 1)]))
                else:
                    idx = np.asarray(steps, dtype=int)
                if not rounded:
                    for md in ob.modifiers:                  # measured on the glove's own points
                        if md.type == "SUBSURF" and md.show_viewport:
                            paused.append(md)
                            md.show_viewport = False
                digit = {ob.vertex_groups["%s.3.%s" % (dg, sd)].index: dg for dg in B.DIGITS if "%s.3.%s" % (dg, sd) in ob.vertex_groups}
                if len(digit) != len(B.DIGITS):
                    raise ValueError("operate: %s has lost the vertex groups of its finger ends" % ob.name)
                pads, gap, inside, thumb, seen, plain = None, 0.0, 0.0, 0.0, 0, [0.0, 0.0]
                against = ("the scene's meshes" if meshes is not None else "the meshes given to press" if self.pressed[sd] else
                           "the plan's ideal shapes only, not the scene's objects (pass meshes= for those)")
                hs = motion.holds[sd]
                for i in idx:
                    if hold[i] < 1.0:
                        continue                             # on its way between two things
                    # at the step it leaves, the hand is still closed on what it held before
                    tg = next((h for h in reversed(hs) if h["i"] < i), hs[0])["grip"].target
                    f = float(self.frame_of(i))
                    scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
                    dg_ = bpy.context.evaluated_depsgraph_get()
                    ev = ob.evaluated_get(dg_)
                    me = ev.to_mesh()
                    P = B.at(np.array(ev.matrix_world), _co(me))
                    if pads is None or pads[0] != len(P):    # which points are the pads: read once (the groups go through the rounding)
                        got = {dg: [] for dg in B.DIGITS}
                        for v in me.vertices:
                            for g in v.groups:
                                if g.weight > 0.6 and g.group in digit:
                                    got[digit[g.group]].append(v.index)
                        pads = (len(P), {dg: np.array(ix, dtype=int) for dg, ix in got.items()})
                    ev.to_mesh_clear()
                    if any(len(ix) == 0 for ix in pads[1].values()):
                        raise ValueError("operate: %s has no points for the pad of a finger" % ob.name)
                    d0 = ideal(tg, i, P, np.array(self.root.evaluated_get(dg_).matrix_world))
                    things = find(tg, sd)
                    if things is None and meshes is not None:
                        raise ValueError("operate: no mesh was given for %s, which the %s hand holds at step %d; name it in "
                                         "meshes, or leave meshes out" % (tg.name, "right" if sd == "R" else "left", i))
                    if things is None:
                        d = d0
                    else:
                        d = np.full(len(P), np.inf)
                        for thing in things:             # the nearest of them, each with its own inside
                            tev = thing.evaluated_get(dg_)
                            tme = tev.to_mesh()
                            xyz = B.at(np.array(tev.matrix_world), _co(tme))
                            tree = BVHTree.FromPolygons(xyz.tolist(), _faces(tme))
                            tev.to_mesh_clear()
                            for j, pt in enumerate(P.tolist()):
                                q = Vector(pt)
                                near, nrm, _, dist = tree.find_nearest(q)
                                d[j] = min(d[j], _side(tree, q, near, nrm, dist))
                        plain = [max([plain[0]] + [float(d0[ix].min()) for dg, ix in pads[1].items() if dg != "thumb"]),
                                 max(plain[1], float(-d0.min()))]
                    if not np.isfinite(d).all():
                        raise ValueError("operate: the distance to %s is not a number at step %d" % (tg.name, i))
                    gap = max([gap] + [float(d[ix].min()) for dg, ix in pads[1].items() if dg != "thumb"])
                    thumb = max(thumb, float(d[pads[1]["thumb"]].min()))
                    inside = max(inside, float(-d.min()))
                    seen += 1
                who = "right" if sd == "R" else "left"
                if not seen:
                    res[sd] = dict(steps=0, gap=None, thumb=None, inside=None, against=against)
                    self.say("OPERATE check %s hand: it is closed on nothing at the %d steps asked for: nothing was measured" % (who, len(idx)))
                    if "compose_warn" in sys.modules:
                        sys.modules["compose_warn"].warn("operate_check", self.lines[-1], where=ob.name)
                    continue
                res[sd] = dict(steps=seen, gap=gap, thumb=thumb, inside=inside, against=against)
                differ = against != "the plan's ideal shapes only, not the scene's objects (pass meshes= for those)" and (
                    abs(gap - plain[0]) > 0.0005 or abs(inside - plain[1]) > 0.0005)
                self.say("OPERATE check %s hand at %d steps, against %s: a pad at most %.2f mm from what it holds, the thumb's %.2f mm, "
                         "the glove at most %.2f mm inside it%s" % (who, seen, against, gap * 1e3, thumb * 1e3, inside * 1e3,
                         "; THE MESHES ARE NOT THE PLAN'S SHAPES (against those: a pad %.2f mm, inside %.2f mm): what renders is "
                         "what counts, give the plan the meshes' sizes and places" % (plain[0] * 1e3, plain[1] * 1e3) if differ else ""))
                if "compose_warn" in sys.modules and (differ or (meshes is None and not self.pressed[sd])):
                    sys.modules["compose_warn"].warn("operate_check", self.lines[-1], where=ob.name)
        finally:
            for md in paused:
                md.show_viewport = True
            scene.frame_set(keep[0], subframe=keep[1])
        return res


def figure(name="Operator", body=None, head="helmet", hands=None, harness=True, suit=(0.035, 0.05, 0.085), shell=(0.62, 0.63, 0.64),
           stripe=(0.75, 0.09, 0.03), glove=None, thread=None, detail=1.0, seed=0, collection=None,
           wrists=None, second=None, palm=None, leather=False, worn=0.35, patches=True, form="open", peak=True,
           yoke=False, strap=None, visor="clear", **measures):
    """Build the figure in the open file, in the pose it is modelled in (both hands forward, half open).

    body: a `Body`, or its measures as keywords (stature, build, seed, recline, cover, floor). head: "helmet"
    (shell, visor, edge trim, strap), "cap", "hood" or None (the knitted under-hood alone). hands: "gloves"
    or "mittens" (default: the body's cover). harness: straps over the shoulders and the lap with a buckle.
    suit, second (the suit's knitted panels), shell, stripe, glove (its back), palm, thread (the gloves'
    stitching): colours. leather: gloves of smooth leather instead of knit with a leather palm. worn: 0 new,
    1 much used (matted, darker where the gloves hold; shine where the suit rubs on the seat and under the
    straps; scratches and chips on the helmet). patches: the flat places for labels as objects
    (`fig.patches`), or a list of their names, or False. form: the helmet "open" (the face free, with a
    peak if `peak`) or "full" (a chin bar and a curved visor: `visor` "clear", "smoke" (dark: what is behind it
    is not seen) or "mirror"). yoke: a collar on the shoulders, under
    the straps, with two tethers to the helmet. strap: a function of another kit that makes the harness's
    four straps (see `_harness`; `fitout.parts.strap` when the kit has it). detail: 1 for a figure that fills a third of a 4K frame;
    0.5 builds four times faster for a figure further away; or per part, {"suit": 0.5, "gloves": 1.0,
    "head": 0.5} (a part left out: 1), for a camera that sees only some of it closely. wrists: {"R": (x, y, z), "L": ...} to model it
    with the hands nearer to where they will work. Returns a `Figure`."""
    t_start = time.time()
    fine = {k: float(detail.get(k, 1.0) if isinstance(detail, dict) else detail) for k in ("suit", "gloves", "head")}
    if body is None:
        if hands:
            measures.setdefault("cover", hands)
        measures.setdefault("seed", seed if seed else None)
        body = B.Body(**measures)
    bind = body.bind(wrists)
    body.worn = dict(harness=bool(harness), helmet=head == "helmet")      # what plan.accel() answers with unless it is told
    rng = np.random.default_rng(1000 + int(seed))
    coll = collection or bpy.data.collections.new(name)
    if coll.name not in bpy.context.scene.collection.children and collection is None:
        bpy.context.scene.collection.children.link(coll)
    arm = bpy.data.armatures.new(name)
    root = bpy.data.objects.new(name, arm)
    coll.objects.link(root)
    bpy.context.view_layer.objects.active = root
    bpy.ops.object.mode_set(mode="EDIT")
    for nm, parent, hd, tl, zd in body.bones():
        eb = arm.edit_bones.new(nm)
        eb.head, eb.tail = Vector(hd), Vector(tl)
        eb.align_roll(Vector(zd))
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.display_type = "STICK"
    root.hide_render = True
    parts = {}
    _tick("bones")
    # the suit
    me = _skin(name + ".suit", _suit_parts(body, bind, 0.015), 0.0034 / fine["suit"], 4)
    V, N = _co(me), _normals(me)
    _tick("suit skin %d" % len(V))
    W = Fm.suit_weights(V, body, bind)
    _tick("suit weights")
    h0, keys, sattr = _suit_fields(V, body, bind, W, rng)
    _tick("suit folds")
    V0 = V + N * h0[:, None]
    _set_co(me, V0)
    _attr(me, "rest", V0)
    _seams(me, sattr.pop("sd"), sattr.pop("su"))
    for k, v in sattr.items():
        _attr(me, k, v)
    ob = _object(name + ".suit", me, coll, root, [Sf.cloth(name + ".cloth", suit, second=second, worn=worn)])
    _groups(ob, W)
    for k, h in keys.items():
        _key(ob, k, V0 + N * h[:, None])
    parts["suit"] = ob
    _tick("suit groups, keys")
    # the gloves
    for sdn in B.SIDES:
        hand = body.hand(sdn)
        Hr = bind["arms"][sdn].frames["hand"][0] @ hand.mirror
        fore = unit(B.at(B.inv(Hr), bind["arms"][sdn].E[0][None])[0])       # where the forearm comes from, as the hand sees it
        gm = _skin("%s.glove.%s" % (name, sdn), _glove_parts(hand, hand.k, fore), 0.0012 / fine["gloves"], 3)
        P, Nn = _co(gm), _normals(gm)
        _tick("glove skin %d" % len(P))
        Wg, order, gparts = Fm.glove_weights(P, hand)
        g0, gkeys, attrs = _glove_fields(P, Nn, hand, Wg, order, gparts, fore)
        _tick("glove fields")
        P0 = P + Nn * g0[:, None]
        _set_co(gm, B.at(Hr, P0))
        if sdn == "L":
            gm.flip_normals()
        _attr(gm, "rest", P0)
        _seams(gm, attrs.pop("sd"), attrs.pop("su"))
        for k, v in attrs.items():
            _attr(gm, k, v)
        if leather:
            gmat = Sf.leather(name + ".glove", glove or (0.016, 0.016, 0.018), palm=palm, thread=thread or (0.10, 0.085, 0.07))
        else:
            gmat = Sf.glove(name + ".glove", glove or (0.52, 0.51, 0.48), palm or (0.02, 0.02, 0.022), thread or (0.45, 0.04, 0.03), worn=worn)
        gob = _object("%s.glove.%s" % (name, sdn), gm, coll, root, [gmat])
        _groups(gob, {"%s.%s" % (b, sdn): w for b, w in Wg.items()})
        for k, h in gkeys.items():
            _key(gob, k, B.at(Hr, P0 + Nn * h[:, None]))
        sub = gob.modifiers.new("round", "SUBSURF")
        sub.levels = sub.render_levels = 1
        parts["glove." + sdn] = gob
        _tick("glove groups, keys")
    posts = None
    parts["head"] = _under(body, coll, root, name + (".hood" if head == "hood" else ".head"), 0.0042 / fine["head"], head == "hood", suit, rng)
    if head == "helmet":
        parts["helmet"], posts = _helmet(body, coll, root, name + ".helmet", shell, stripe, form, peak, worn, visor)
    elif head == "cap":
        parts["cap"] = _cap(body, coll, root, name + ".cap", suit)
    _tick("head")
    spots = []
    if harness:
        parts["harness"], spots, yk, others = _harness(body, parts["suit"], W, coll, root, name + ".harness",
                                                       yoke=posts if (yoke and head == "helmet") else None, strap=strap)
        if yk is not None:
            parts["yoke"] = yk
        for i, so in enumerate(others):
            parts["strap.%d" % i] = so
        if others:
            spots = []                                       # the labels' places are on the kit's own straps
        _tick("harness")
    # the flat places where labels and patches go
    places, trees = {}, {}
    if patches:
        J, s_, nd = body.J, body.stature / 1.756, unit(body.J["skull"] - body.J["neck"])
        back = body.up([0.0, -1.0, 0.0]) - body.up([0.0, 0.0, 0.0])
        woven = Sf.label(name + ".label")
        tone = Sf.label(name + ".patch", tuple(min(1.0, 1.5 * c + 0.012) for c in suit), tuple(min(1.0, 3.0 * c + 0.05) for c in suit))
        want = [("collar_back", "suit", J["neck"] + nd * 0.021 * s_ + back * 0.2, nd, (0.100, 0.034), woven, (12, 4)),
                ("back", "suit", body.up([0.0, -0.3, body.m["shoulder height"] - 0.150 * s_]), nd, (0.110, 0.070), tone, (10, 6))]
        for sdn, sg in (("R", 1.0), ("L", -1.0)):
            a = bind["arms"][sdn]
            S, E = a.S[0], a.E[0]
            want.append(("arm_" + sdn, "suit", S + (E - S) * 0.42 + X * sg * 0.2, S - E, (0.080, 0.055), tone, (8, 6)))
            Hr = a.frames["hand"][0]
            kx = body.hand(sdn).k[0]
            Wp, Ep = a.W[0], a.E[0]
            fd = unit(Ep - Wp)
            want.append(("cuff_" + sdn, "glove." + sdn, Wp + fd * 0.058 * kx + unit(Hr[:3, 2] - fd * (Hr[:3, 2] @ fd)) * 0.07, Wp - Ep,
                         (0.050, 0.034), woven, (8, 6)))
        for i, (c_, up_) in enumerate(spots):
            want.append(("strap_" + "RL"[i], "harness", c_, up_, (0.040, 0.080), woven, (4, 8)))
        for nm, on, c_, up_, size, mt, cells in want:
            if patches is True or nm in patches:
                places[nm] = _patch("%s.patch.%s" % (name, nm), parts[on], coll, root, c_, up_, size, mt, cells, trees=trees)
                places[nm].hide_render = True                # a blank label reads as a placeholder: shown once it is given its material (fig.label)
        _tick("patches")
    sub = parts["suit"].modifiers.new("round", "SUBSURF")
    sub.levels = sub.render_levels = 1
    fig = Figure(root.name, body, root, parts, coll, places)
    FIGURES[root.name] = fig
    root["operate_figure"] = json.dumps(dict(                # enough to make the Figure again from the file (operate.attach)
        body=dict(stature=body.stature, build=body.build, seed=body.seed, recline=body.recline, cover=body.cover, floor=body.floor),
        wrists={k: [float(x) for x in v] for k, v in wrists.items()} if wrists else None,
        parts={k: o.name for k, o in parts.items()}, patches={k: o.name for k, o in places.items()}))
    for ob in list(parts.values()) + list(places.values()):
        for mt in ob.data.materials:
            asked = mt.get("operate_name", "") if mt is not None else ""
            if asked.startswith(name + "."):
                mt["operate_slot"] = asked[len(name) + 1:]
    fig.blur(1)
    fig.seconds = time.time() - t_start
    faces = sum(len(o.data.polygons) for o in parts.values())
    import resource
    fig.say("OPERATE figure %s: stature %.2f m, %s, %s, %s; %d parts, %d faces before rounding, %d bones; built in %.0f s, the process has held %.1f GB at most"
            % (name, body.stature, head or "under-hood", body.cover, "harness" if harness else "no harness", len(parts), faces, len(arm.bones),
               fig.seconds, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576.0))
    return fig
