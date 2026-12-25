# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Placing nature at the scale of a kilometre: where things grow, what a camera's whole path can see, what it costs.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import scatter

A place a film travels through (along a road, a river, a ridge, a flight path) is shown for a few seconds per
hundred metres. Built naively that is tens of millions of plants; built sparsely it looks empty; built by repeating
a piece it is caught at once. This module instances: every plant is a point with a turn, a size and a choice of
individual, and one object per field carries the points. Read `~/kit/cards/nature.md` first.

    wood = 0.07 * scatter.slope(28, 40) * scatter.band(C, [(0, 6, 0), (6, 9, .4), (9, 1e9, 1)]) * scatter.noise(60, 9)
    trees_ob = scatter.field('B_wood', [(spruces, 5), (birches, 2)], on=ground, density=wood, spacing=3.2, path=cam)
    ferns_ob = scatter.field('B_fern', [ferns], on=ground, density=0.9 * scatter.gather(trees_ob, 3.0), path=cam)
    scatter.report()                                                    # instances, triangles, memory, warnings

  field(name, sources, on, density, ...)   one instancing object: `sources` placed on the ground `on` by a rule
  keep(fields, path, ...)                  drop what the path never sees, thin with distance, choose levels of detail
  report(fields)                           instances, triangles, estimated GPU memory, seconds; warnings with numbers
  repeats(fields, camera, ...)             how often one individual shows twice at the same size and turn in a frame
  plan(spec)                               one shared description of the layers, for several builders (one forest)
  slope height hollow band along kind noise painted inside exclude away gather     the parts a density is made of
  source(*lods)  tint(materials)  points(field)  picture(file, fields, path)

What a field makes is a mesh of points with attributes and one Geometry Nodes modifier: it is stored in the file
and needs no Python on the farm. Where a thing stands is decided by numbers hashed from its position in the
world, never by the order of calls, so the same rules give the same forest in every session and on every node, and
two builders who grow the same layer in adjoining zones get the two halves of one forest.

numpy only at import; Blender is needed by `field`, `keep`, `report` on objects, `repeats` and `tint`, and by a
ground that is a mesh. Tested on Blender 4.5.17.
"""
import json
import math
import os
import struct
import sys
import time
import zlib

import numpy as np

# Measured on the GPU the farm uses (cards/density.md, and this module's own runs at the size of a kilometre).
TRI_BYTES = 66.0            # GPU memory per triangle of a mesh that is in the picture at least once
INSTANCE_BYTES = 360.0      # GPU memory per instance
INSTANCE_HOST_BYTES = 1300.0
INSTANCE_FIRST_FRAME_S = 7e-6
FIXED_GPU_GB = 4.8          # what a render held beside the fields in this module's own scenes (4.2 to 5.2 GB measured:
                            # kernels, the buffers and the denoiser of the frame, a sky picture, the ground)
ROUNDS = 5                  # rounds of the spacing rule; fixes how far a decision can reach (see _space)
TURNS, SIZES = 12, 3        # with `mix`, a thing's turn and size come from this many steps, dealt out like its individual
LOD_PX = (170.0, 50.0)      # a thing larger than this on a 4K frame gets its first, its second level of detail

_FIELDS = {}                # name of a field object -> (layer, ground), for rules that refer to another field
_HID = {}                   # (session id, name) of a field object -> the sources it hid, as (session id, name, was hidden in a render, in a view)


def _bpy():
    import bpy
    return bpy


def _current(layer, name):
    """After opening another file a cached name can belong to an entirely different field."""
    try:
        return layer.owner.name == name and layer.owner == _bpy().data.objects.get(name)
    except ReferenceError:
        return False


def _uid(ob):
    return getattr(ob, 'session_uid', None)


def _still(uid, name):
    """The object with this session id (by its name, or under another name if it was renamed since), or None."""
    bpy = _bpy()
    ob = bpy.data.objects.get(name)
    if ob is not None and _uid(ob) == uid:
        return ob
    return next((o for o in bpy.data.objects if _uid(o) == uid), None)


def _show_again():
    """A region that fails is taken out of the scene by the builder. What its fields had hidden as their sources
    (a prop that stood in the scene) must show again, unless a field that still stands instances it."""
    gone = [key for key in _HID if key[0] is not None and _still(*key) is None]
    if not gone:
        return
    rows = [row for key in gone for row in _HID.pop(key)]
    held = {row[0] for hid in _HID.values() for row in hid}
    for uid, name, render, view in rows:
        ob = None if uid in held else _still(uid, name)
        if ob is not None:
            ob.hide_render, ob.hide_viewport = render, view
            print('SCATTER %s shows again: the field that instanced it is gone' % ob.name, flush=True)


# ------------------------------------------------------------------ numbers from a place (the same on every node)
_GOLD = 0x9E3779B97F4A7C15
_MASK = 0xFFFFFFFFFFFFFFFF


def _mix(h):
    """The finaliser of splitmix64 on unsigned 64-bit arrays: whole-number arithmetic, exact on every machine."""
    with np.errstate(over='ignore'):
        h = (h ^ (h >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        h = (h ^ (h >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return h ^ (h >> np.uint64(31))


def _hash(ix, iy, key):
    """One 64-bit number per grid cell (ix, iy) and key."""
    a = np.asarray(ix).astype(np.int64).view(np.uint64)
    b = np.asarray(iy).astype(np.int64).view(np.uint64)
    with np.errstate(over='ignore'):
        return _mix(a * np.uint64(_GOLD) + _mix(b + np.uint64(key & _MASK)))


def _uni(h, k):
    """The k-th number in [0, 1) that belongs to the hash h."""
    with np.errstate(over='ignore'):
        v = _mix(h + np.uint64(((k + 1) * 0xD6E8FEB86659FD93) & _MASK))
    return (v >> np.uint64(11)).astype(np.float64) * (1.0 / 9007199254740992.0)


def _key(text, seed=0):
    """A 64-bit key from a name and a seed (FNV-1a: Python's own hash() differs between processes)."""
    h = 0xCBF29CE484222325
    for ch in ('%s/%s' % (seed, text)).encode():
        h = ((h ^ ch) * 0x100000001B3) & _MASK
    return h


def _value_noise(xy, scale, key):
    """Smooth noise in [0, 1): hashed values on a grid `scale` metres wide, blended between the corners."""
    p = np.asarray(xy, np.float64) / float(scale)
    i = np.floor(p)
    f = p - i
    i = i.astype(np.int64)
    w = f * f * (3.0 - 2.0 * f)

    def corner(dx, dy):
        return _uni(_hash(i[:, 0] + dx, i[:, 1] + dy, key), 0)
    a = corner(0, 0)
    a = a + (corner(1, 0) - a) * w[:, 0]
    b = corner(0, 1)
    b = b + (corner(1, 1) - b) * w[:, 0]
    return a + (b - a) * w[:, 1]


def _fbm(xy, scale, key):
    """Three octaves of value noise, the middle one turned so that the grids do not line up; in [0, 1), mean 0.5."""
    xy = np.asarray(xy, np.float64)
    turned = np.stack([xy[:, 0] * 0.8 - xy[:, 1] * 0.6, xy[:, 0] * 0.6 + xy[:, 1] * 0.8], 1)
    return (4.0 * _value_noise(xy, scale, key) + 2.0 * _value_noise(turned, scale / 2.03, key + 1)
            + _value_noise(xy, scale / 4.1, key + 2)) / 7.0


# Rank of the two-scale noise of `noise()` (0.65 big + 0.35 small): its value at every twentieth of the area,
# measured once over 4 million points, so that "a fifth of the ground is clearing" means a fifth.
_RANK = (0.1078, 0.3298, 0.3649, 0.3897, 0.4098, 0.4274, 0.4434, 0.4584, 0.4727, 0.4866, 0.5003, 0.5140,
         0.5278, 0.5422, 0.5571, 0.5732, 0.5908, 0.6108, 0.6356, 0.6709, 0.9085)


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ------------------------------------------------------------------ the ground
class _Grid:
    """Heights on a square grid: Z[j, i] at (x0 + i * step, y0 + j * step); NaN where there is no ground."""

    def __init__(self, x0, y0, step, Z):
        self.x0, self.y0, self.step, self.Z = float(x0), float(y0), float(step), Z

    def index(self, xy):
        i = np.rint((xy[:, 0] - self.x0) / self.step).astype(np.int64)
        j = np.rint((xy[:, 1] - self.y0) / self.step).astype(np.int64)
        ok = (i >= 0) & (j >= 0) & (i < self.Z.shape[1]) & (j < self.Z.shape[0])
        return np.clip(j, 0, self.Z.shape[0] - 1), np.clip(i, 0, self.Z.shape[1] - 1), ok

    def at(self, xy, Z=None):
        """Bilinear value at points (the nearest edge value outside the grid)."""
        Z = self.Z if Z is None else Z
        u = np.clip((xy[:, 0] - self.x0) / self.step, 0.0, Z.shape[1] - 1.000001)
        v = np.clip((xy[:, 1] - self.y0) / self.step, 0.0, Z.shape[0] - 1.000001)
        i, j = u.astype(np.int64), v.astype(np.int64)
        fu, fv = u - i, v - j
        a = Z[j, i] * (1 - fu) + Z[j, i + 1] * fu
        b = Z[j + 1, i] * (1 - fu) + Z[j + 1, i + 1] * fu
        return a * (1 - fv) + b * fv


def _filter3(Z, fn):
    """The least (fn=np.fmin) or the greatest (np.fmax) of each node and its eight neighbours."""
    P = np.pad(Z, 1, mode='edge')
    out = Z.copy()
    for dj in (0, 1, 2):
        for di in (0, 1, 2):
            out = fn(out, P[dj:dj + Z.shape[0], di:di + Z.shape[1]])
    return out


def _box_mean(Z, r):
    """Mean over a square of (2r+1) nodes, ignoring NaN, by running sums."""
    ok = np.isfinite(Z)
    A = np.where(ok, Z, 0.0)

    def sums(M):
        S = np.pad(M, ((r + 1, r), (r + 1, r)), mode='constant').cumsum(0).cumsum(1)
        n0, n1 = M.shape
        return S[2 * r + 1:2 * r + 1 + n0, 2 * r + 1:2 * r + 1 + n1] - S[:n0, 2 * r + 1:2 * r + 1 + n1] \
            - S[2 * r + 1:2 * r + 1 + n0, :n1] + S[:n0, :n1]
    return sums(A) / np.maximum(sums(ok.astype(np.float64)), 1.0)


class Ground:
    """What things stand on: the height and the normal under any point.

    on   mesh objects (one or a list: the top surface counts), a course or anything else with `height(xy)` (and
         `normal(xy)`), a function f(xy) -> z for arrays of points, or a Ground.
    Give `bounds=(x0, y0, x1, y1)` where the ground has no edge of its own (a course, a function)."""

    def __init__(self, on, bounds=None):
        self.objs, self.fn, self.course = [], None, None
        if isinstance(on, Ground):
            self.objs, self.fn, self.course, bounds = on.objs, on.fn, on.course, bounds or on.bounds
        elif hasattr(on, 'height'):
            self.course = on
            self.fn = on.height
        elif callable(on):
            self.fn = on
        else:
            self.objs = list(on) if isinstance(on, (list, tuple)) else [on]
        own = self._mesh_bounds() if self.objs else None
        self.bounds = tuple(bounds) if bounds is not None else own
        self._grids = {}

    def _mesh_bounds(self):
        from mathutils import Vector
        dg = _bpy().context.evaluated_depsgraph_get()       # include placements made just before this call
        objects = [o.evaluated_get(dg) for o in self.objs]
        c = np.array([tuple(o.matrix_world @ Vector(b)) for o in objects for b in o.bound_box])
        self._top = float(c[:, 2].max())
        return (float(c[:, 0].min()), float(c[:, 1].min()), float(c[:, 0].max()), float(c[:, 1].max()))

    def sample(self, xy):
        """z (n,), unit normal (n, 3) and ok (n,) under the points xy (n, 2)."""
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        if not len(xy):
            return np.zeros(0), np.zeros((0, 3)), np.zeros(0, bool)
        if self.objs:
            return _probe(self.objs, xy, self._top + 1.0)
        z = np.asarray(self.fn(xy), np.float64).reshape(-1)
        if self.course is not None and hasattr(self.course, 'normal'):
            n = np.asarray(self.course.normal(xy), np.float64).reshape(-1, 3)
        else:                                            # by differences over half a metre
            e = 0.25
            dx = (np.asarray(self.fn(xy + (e, 0)), np.float64) - np.asarray(self.fn(xy - (e, 0)), np.float64)).reshape(-1) / (2 * e)
            dy = (np.asarray(self.fn(xy + (0, e)), np.float64) - np.asarray(self.fn(xy - (0, e)), np.float64)).reshape(-1) / (2 * e)
            n = np.stack([-dx, -dy, np.ones(len(xy))], 1)
            n /= np.linalg.norm(n, axis=1)[:, None]
        ok = np.isfinite(z)
        if self.bounds is not None:
            b = self.bounds
            ok &= (xy[:, 0] >= b[0]) & (xy[:, 1] >= b[1]) & (xy[:, 0] <= b[2]) & (xy[:, 1] <= b[3])
        return z, n, ok

    def grid(self, box, step):
        """The heights on a grid over `box` (cut to the ground's own bounds), made once per box and step."""
        if self.bounds is not None:
            b = self.bounds
            box = (max(box[0], b[0]), max(box[1], b[1]), min(box[2], b[2]), min(box[3], b[3]))
        x0, y0 = math.floor(box[0] / step) * step, math.floor(box[1] / step) * step
        nx, ny = max(2, int(math.ceil((box[2] - x0) / step)) + 1), max(2, int(math.ceil((box[3] - y0) / step)) + 1)
        k = (x0, y0, nx, ny, step)
        if k not in self._grids:
            X, Y = np.meshgrid(x0 + np.arange(nx) * step, y0 + np.arange(ny) * step)
            z, _, ok = self.sample(np.stack([X.ravel(), Y.ravel()], 1))
            self._grids[k] = _Grid(x0, y0, step, np.where(ok, z, np.nan).reshape(ny, nx))
        return self._grids[k]


PROBE_OWN_SCENE = True


def _probe(objs, xy, top):
    """Heights and normals of mesh objects under points, by one ray cast in Geometry Nodes evaluated here and now
    (a million points a second). The result is plain numbers; nothing of this stays in the file."""
    bpy = _bpy()
    n = len(xy)
    z, nrm, ok = np.zeros(n), np.zeros((n, 3)), np.zeros(n, bool)
    ng = bpy.data.node_groups.new('SCATTER_probe', 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')
    join = ng.nodes.new('GeometryNodeJoinGeometry')
    for o in objs:
        oi = ng.nodes.new('GeometryNodeObjectInfo')
        oi.inputs['Object'].default_value = o
        oi.transform_space = 'RELATIVE'
        ng.links.new(oi.outputs['Geometry'], join.inputs[0])
    rc = ng.nodes.new('GeometryNodeRaycast')
    rc.inputs['Ray Direction'].default_value = (0.0, 0.0, -1.0)
    rc.inputs['Ray Length'].default_value = 1.0e5
    ng.links.new(join.outputs[0], rc.inputs['Target Geometry'])
    last = gi.outputs[0]
    for name, kind, sock in (('p', 'FLOAT_VECTOR', 'Hit Position'), ('n', 'FLOAT_VECTOR', 'Hit Normal'), ('h', 'FLOAT', 'Is Hit')):
        st = ng.nodes.new('GeometryNodeStoreNamedAttribute')    # the hit as a float: a boolean attribute read back wrong
        st.data_type, st.domain = kind, 'POINT'
        st.inputs['Name'].default_value = name
        ng.links.new(last, st.inputs['Geometry'])
        ng.links.new(rc.outputs[sock], st.inputs['Value'])
        last = st.outputs[0]
    ng.links.new(last, go.inputs[0])
    # A scene of its own for the question: there it costs what the ground costs. In the scene that is being built
    # every question would have Blender go through all that stands in it already (seconds in a large scene).
    own = bpy.data.scenes.new('SCATTER_probe') if PROBE_OWN_SCENE else None
    sc = own or bpy.context.scene
    for a in range(0, n, 2000000):
        part = xy[a:a + 2000000]
        m = len(part)
        me = bpy.data.meshes.new('SCATTER_probe')
        me.vertices.add(m)
        me.vertices.foreach_set('co', np.column_stack([part, np.full(m, top)]).astype(np.float32).ravel())
        ob = bpy.data.objects.new('SCATTER_probe', me)
        sc.collection.objects.link(ob)
        ob.modifiers.new('probe', 'NODES').node_group = ng
        dg = None
        if own is not None:
            own.view_layers[0].update()                         # makes the scene's own evaluation and runs it
            dg = own.view_layers[0].depsgraph
        if dg is None:                                          # no evaluation of its own to be had: in the scene itself
            if own is not None:
                own.collection.objects.unlink(ob)
                bpy.context.scene.collection.objects.link(ob)
            dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg).data
        p, q, h = np.empty(m * 3, np.float32), np.empty(m * 3, np.float32), np.empty(m, np.float32)
        ev.attributes['p'].data.foreach_get('vector', p)
        ev.attributes['n'].data.foreach_get('vector', q)
        ev.attributes['h'].data.foreach_get('value', h)
        z[a:a + m], nrm[a:a + m], ok[a:a + m] = p.reshape(m, 3)[:, 2], q.reshape(m, 3), h > 0.5
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    if own is not None:
        bpy.data.scenes.remove(own)
    bpy.data.node_groups.remove(ng)
    nrm[nrm[:, 2] < 0] *= -1.0                              # a face seen from below still gives the upward normal
    nrm[~ok] = (0.0, 0.0, 1.0)
    return z, nrm, ok


# ------------------------------------------------------------------ shapes on the map
def _shape(s):
    """A box ((x0, y0), (x1, y1)), a circle (x, y, r), a polygon [(x, y), ...] or an object (its footprint), as a
    plain dict."""
    if isinstance(s, dict):
        return s
    if hasattr(s, 'bound_box'):
        from mathutils import Vector
        s = s.evaluated_get(_bpy().context.evaluated_depsgraph_get())
        c = np.array([tuple(s.matrix_world @ Vector(b))[:2] for b in s.bound_box])
        return {'poly': _hull(c).tolist()}
    s = [list(v) if isinstance(v, (list, tuple, np.ndarray)) else v for v in s]
    if len(s) == 2 and isinstance(s[0], list) and len(s[0]) == 2:
        return {'box': [min(s[0][0], s[1][0]), min(s[0][1], s[1][1]), max(s[0][0], s[1][0]), max(s[0][1], s[1][1])]}
    if len(s) == 3 and not isinstance(s[0], list):
        return {'circle': [float(v) for v in s]}
    if len(s) >= 3 and all(isinstance(v, list) and len(v) >= 2 for v in s):
        return {'poly': [[float(v[0]), float(v[1])] for v in s]}
    raise ValueError('scatter: a shape is ((x0, y0), (x1, y1)), (x, y, r), a list of (x, y) or an object, not %r' % (s,))


def _hull(p):
    """The convex outline of 2-D points, counter-clockwise."""
    p = sorted(set(map(tuple, np.round(np.asarray(p, np.float64), 6))))
    if len(p) < 3:
        return np.array(p)

    def half(points):
        out = []
        for q in points:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(q)
        return out[:-1]
    return np.array(half(p) + half(p[::-1]))


def _in_shape(s, xy):
    """Which points lie inside. Borders are half-open, so that two shapes that share an edge share no point."""
    x, y = xy[:, 0], xy[:, 1]
    if 'box' in s:
        b = s['box']
        return (x >= b[0]) & (x < b[2]) & (y >= b[1]) & (y < b[3])
    if 'circle' in s:
        c = s['circle']
        return (x - c[0]) ** 2 + (y - c[1]) ** 2 < c[2] ** 2
    P = np.asarray(s['poly'], np.float64)
    inside = np.zeros(len(xy), bool)
    for k in range(len(P)):
        (x0, y0), (x1, y1) = P[k], P[(k + 1) % len(P)]
        if y0 == y1:
            continue
        cross = ((y0 <= y) != (y1 <= y)) & (x < x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        inside ^= cross
    return inside


def _shape_dist(s, xy):
    """Distance from points to a shape, zero inside it."""
    x, y = xy[:, 0], xy[:, 1]
    if 'box' in s:
        b = s['box']
        return np.hypot(np.maximum(np.maximum(b[0] - x, x - b[2]), 0.0), np.maximum(np.maximum(b[1] - y, y - b[3]), 0.0))
    if 'circle' in s:
        c = s['circle']
        return np.maximum(np.hypot(x - c[0], y - c[1]) - c[2], 0.0)
    P = np.asarray(s['poly'], np.float64)
    d = np.full(len(xy), np.inf)
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / max(1e-12, ab @ ab), 0.0, 1.0)
        d = np.minimum(d, np.hypot(x - a[0] - t * ab[0], y - a[1] - t * ab[1]))
    return np.where(_in_shape(s, xy), 0.0, d)


def _shape_box(s):
    if 'box' in s:
        return tuple(s['box'])
    if 'circle' in s:
        c = s['circle']
        return (c[0] - c[2], c[1] - c[2], c[0] + c[2], c[1] + c[2])
    P = np.asarray(s['poly'], np.float64)
    return (P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max())


# ------------------------------------------------------------------ pairs of points that are near each other
def _pairs(a, b, r):
    """Indices (i, j) of every pair with |a[i] - b[j]| < r, for 2-D points, by a grid of cells r wide."""
    e = np.zeros(0, np.int64)
    if not len(a) or not len(b) or r <= 0:
        return e, e
    cb = np.floor(b / r).astype(np.int64)
    lo, hi = cb.min(0) - 1, cb.max(0) + 1
    W = int(hi[1] - lo[1] + 1)
    kb = (cb[:, 0] - lo[0]) * W + (cb[:, 1] - lo[1])
    order = np.argsort(kb, kind='stable')
    kb = kb[order]
    out_i, out_j = [], []
    for s in range(0, len(a), 400000):
        pa = a[s:s + 400000]
        ca = np.floor(pa / r).astype(np.int64)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cx, cy = ca[:, 0] + dx, ca[:, 1] + dy
                ok = (cx >= lo[0]) & (cx <= hi[0]) & (cy >= lo[1]) & (cy <= hi[1])
                ka = (cx - lo[0]) * W + (cy - lo[1])
                first = np.searchsorted(kb, ka, 'left')
                count = np.where(ok, np.searchsorted(kb, ka, 'right') - first, 0)
                total = int(count.sum())
                if not total:
                    continue
                i = np.repeat(np.arange(len(pa)), count)
                j = order[np.repeat(first, count) + np.arange(total) - np.repeat(np.cumsum(count) - count, count)]
                d2 = ((pa[i] - b[j]) ** 2).sum(1)
                near = d2 < r * r
                out_i.append(i[near] + s)
                out_j.append(j[near])
    if not out_i:
        return e, e
    return np.concatenate(out_i), np.concatenate(out_j)


def _space(xy, rad, pri, rounds=ROUNDS):
    """Which points stay when no two may stand nearer than the mean of their two radii.

    A point stays when its priority is the highest among the neighbours it is in conflict with that are still
    undecided; its losers leave; this is repeated `rounds` times and what is still undecided then leaves too. So a
    decision depends only on points within 2 * rounds * the largest radius, and a zone worked out with that much
    margin gets exactly what the whole would give it."""
    n = len(xy)
    stay = np.zeros(n, bool)
    if not n:
        return stay
    i, j = _pairs(xy, xy, float(rad.max()))
    d = np.sqrt(((xy[i] - xy[j]) ** 2).sum(1))
    m = (i != j) & (d < 0.5 * (rad[i] + rad[j]))
    i, j = i[m], j[m]
    open_ = np.ones(n, bool)
    for _ in range(rounds):
        act = open_[i] & open_[j]
        best = np.full(n, -1.0)
        np.maximum.at(best, i[act], pri[j[act]])
        win = open_ & (pri > best)
        stay |= win
        lost = np.zeros(n, bool)
        lost[i[win[j]]] = True
        open_ &= ~(win | lost)
        if not open_.any():
            break
    return stay


def _nearest(xy, pts, reach):
    """Distance from each point to the nearest of `pts` (2-D or 3-D alike), np.inf beyond `reach`."""
    out = np.full(len(xy), np.inf)
    if len(xy) * len(pts) > 1000000 and reach > 0:
        # A long reach can put an entire film in one grid cell. Keep a minimum per query
        # and search the nearer half of the path first, pruning by each half's bounds.
        def split(p):
            lo, hi = p.min(0), p.max(0)
            if len(p) <= 32:
                return lo, hi, p, None
            axis = int(np.argmax(hi - lo))
            mid = len(p) // 2
            p = p[np.argpartition(p[:, axis], mid)]
            return lo, hi, None, (axis, p[mid, axis], split(p[:mid]), split(p[mid:]))

        def visit(node, idx):
            if not len(idx):
                return
            lo, hi, p, children = node
            q = xy[idx]
            gap = np.maximum(0, np.maximum(lo - q, q - hi))
            idx = idx[(gap ** 2).sum(1) < out[idx]]
            if not len(idx):
                return
            if children is None:
                d2 = ((xy[idx, None, :] - p) ** 2).sum(2)
                out[idx] = np.minimum(out[idx], d2.min(1))
                return
            axis, cut, left, right = children
            mask = xy[idx, axis] < cut
            a, b = idx[mask], idx[~mask]
            visit(left, a)
            visit(right, b)
            visit(left, b)
            visit(right, a)

        root = split(pts)
        out.fill(float(reach) ** 2)
        for start in range(0, len(xy), 8192):
            visit(root, np.arange(start, min(len(xy), start + 8192)))
        np.sqrt(out, out=out)
        out[out >= reach] = np.inf
        return out
    i, j = _pairs(xy[:, :2], pts[:, :2], reach)
    if len(i):
        d = np.sqrt(((xy[i] - pts[j]) ** 2).sum(1))
        np.minimum.at(out, i, d)
        out[out >= reach] = np.inf
    return out


def _tile_dist(TX, TY, T, pts, reach, tile, xy):
    """A lower bound of the distance from each point to the nearest of `pts`, for points that lie in square tiles
    (TX, TY) * T (`tile` says in which): the exact distance at the nodes of a small grid in every tile, and from
    the nearest node the most the distance can have fallen on the way. np.inf beyond `reach`."""
    m = int(min(33, max(3, math.ceil(T / max(0.5, reach / 24.0)) + 1)))
    g = T / (m - 1)
    ar = np.arange(m) * g
    nx = np.broadcast_to(TX[:, None, None] * T + ar[None, None, :], (len(TX), m, m)).ravel()
    ny = np.broadcast_to(TY[:, None, None] * T + ar[None, :, None], (len(TX), m, m)).ravel()
    D = _nearest(np.stack([nx, ny], 1), pts, reach + 2.0 * g).reshape(len(TX), m, m)
    i = np.clip(np.rint((xy[:, 0] - TX[tile] * T) / g).astype(np.int64), 0, m - 1)
    j = np.clip(np.rint((xy[:, 1] - TY[tile] * T) / g).astype(np.int64), 0, m - 1)
    return np.maximum(D[tile, j, i] - 0.7072 * g, 0.0)


# ------------------------------------------------------------------ what is known about the points being judged
class _At:
    """Points being judged, with what the rules ask about them worked out once and shared."""

    def __init__(self, xy, ground, env):
        self.xy, self.ground, self.env, self.c = xy, ground, env, {}

    def take(self, m):
        new = _At(self.xy[m], self.ground, self.env)
        new.c = {k: (tuple(a[m] for a in v) if isinstance(v, tuple) else v[m]) for k, v in self.c.items()}
        return new

    def _ground(self):
        if 'z' not in self.c:
            self.c['z'], self.c['n'], self.c['ok'] = self.ground.sample(self.xy)
        return self.c['z'], self.c['n'], self.c['ok']

    z = property(lambda self: self._ground()[0])
    normal = property(lambda self: self._ground()[1])
    ok = property(lambda self: self._ground()[2])

    def located(self, course):
        k = ('loc', id(course))
        if k not in self.c:
            s, d = course.locate(self.xy)
            self.c[k] = (np.asarray(s, np.float64).reshape(-1), np.asarray(d, np.float64).reshape(-1))
        return self.c[k]

    def hollow(self, radius):
        """How far the ground lies below the mean of its surroundings (metres; negative on a rise)."""
        k = ('hollow', radius)
        if k not in self.c:
            step = max(0.5, radius / 4.0)
            b = self.env['box']
            G = self.ground.grid((b[0] - radius, b[1] - radius, b[2] + radius, b[3] + radius), step)
            key = ('hollowgrid', radius, id(G))
            if key not in self.env:
                self.env[key] = np.nan_to_num(_box_mean(G.Z, max(1, int(round(radius / step)))) - G.Z)
            self.c[k] = G.at(self.xy, self.env[key])
        return self.c[k]


def _course(ref, env):
    """A course from what a rule holds: the object itself, a file name, or nothing (the plan's own course)."""
    if ref is None:
        ref = env.get('course')
        if ref is None:
            raise ValueError('scatter: a rule along a course needs the course (band(course, ...), or plan(spec, course=...))')
    if isinstance(ref, str):
        k = ('course', ref)
        if k not in env:
            import course as _c
            env[k] = _c.load(ref)
        ref = env[k]
    return ref


def _centre_line(C, s0, s1, step=2.0):
    """Points (n, 2) on the centre line of a course from s0 to s1, no more than `step` apart."""
    s0, s1 = max(0.0, s0), min(float(C.length), s1)
    n = max(2, int(math.ceil((s1 - s0) / step)) + 1)
    return _positions(C, np.linspace(s0, s1, n))[:, :2]


def _positions(C, s):
    """The points of a course at arc lengths s, whatever shape its at() answers in."""
    got = C.at(s)
    if isinstance(got, dict):
        got = got['position']
    elif hasattr(got, 'position'):
        got = got.position
    elif isinstance(got, (tuple, list)):
        got = got[0]
    return np.asarray(got, np.float64).reshape(len(s), -1)


def _things(ref, env, margin):
    """Where the things of a rule stand: (xy (m, 2), radius (m,), [outline polygons]).
    ref: a field object or its name, a layer of the plan by name, a Layer, an array of points (x, y[, z[, r]]),
    or objects (their footprints)."""
    k = ('things', ref if isinstance(ref, str) else id(ref), margin)
    if k in env:
        return env[k]
    polys, xy, rad = [], np.zeros((0, 2)), np.zeros(0)
    refs = list(ref) if isinstance(ref, (list, tuple)) and not isinstance(ref, np.ndarray) else [ref]
    for r in refs:
        name = r if isinstance(r, str) else getattr(r, 'name', None)
        layer = r if isinstance(r, Layer) else None
        ground = env['ground']
        if layer is None and isinstance(name, str):
            if name in env.get('layers', {}):
                layer = env['layers'][name]
            elif name in _FIELDS and _current(_FIELDS[name][0], name):
                layer, ground = _FIELDS[name]
            elif isinstance(r, str):
                try:
                    ob = _bpy().data.objects.get(name)
                except ModuleNotFoundError:
                    ob = None
                if ob is not None and 'scatter' in ob.keys():
                    r = ob
        if layer is not None:
            if layer.key in env['busy']:
                raise ValueError('scatter: layers refer to each other in a circle: %s' % ', '.join(sorted(env['busy'])))
            b, m = env['box'], margin + layer.foot                 # a thing counts from its edge: its centre may lie further out
            P = layer.points(ground, (b[0] - m, b[1] - m, b[2] + m, b[3] + m), busy=env['busy'], env=env)
            xy = np.concatenate([xy, P['xy']])
            rad = np.concatenate([rad, P['foot']])
        elif hasattr(r, 'keys') and 'scatter' in r.keys():      # a field of another session: the things it still holds
            A, info = _load(r, everything=True), _info(r)     # culled or not: every builder sees the same things
            foot = np.concatenate([np.full(k['count'], k.get('foot', 0.12 * float(k.get('spacing') or 0.0)))
                                   for k in info['kinds']] + [np.zeros(0)])
            xy = np.concatenate([xy, A['co'][:, :2]])
            rad = np.concatenate([rad, foot[A['src']] * A['size'][:, 0]])
        elif isinstance(r, np.ndarray) or (isinstance(r, dict) and 'points' in r):
            if isinstance(r, dict):
                r = np.asarray(r['points'], np.float64)
            r = r.reshape(-1, r.shape[-1]) if r.ndim > 1 else r.reshape(1, -1)
            xy = np.concatenate([xy, r[:, :2].astype(np.float64)])
            rad = np.concatenate([rad, r[:, 3].astype(np.float64) if r.shape[1] > 3 else np.zeros(len(r))])
        elif hasattr(r, 'bound_box'):
            polys.append(_shape(r))
        elif isinstance(r, str):
            raise ValueError('scatter: no layer and no field is called %r' % r)
        else:
            polys.append(_shape(r))
    env[k] = (xy, rad, polys)
    return env[k]


def _thing_dist(at, ref, reach):
    """Distance from each point to the edge of the nearest thing (0 inside it), np.inf beyond `reach`."""
    xy, rad, polys = _things(ref, at.env, reach)
    out = np.full(len(at.xy), np.inf)
    if len(xy):
        R = reach + (float(rad.max()) if len(rad) else 0.0)
        i, j = _pairs(at.xy, xy, R)
        if len(i):
            d = np.maximum(np.sqrt(((at.xy[i] - xy[j]) ** 2).sum(1)) - rad[j], 0.0)
            np.minimum.at(out, i, d)
    for s in polys:
        out = np.minimum(out, _shape_dist(s, at.xy))
    out[out > reach] = np.inf
    return out


# ------------------------------------------------------------------ rules: the parts a density is made of
class Rule:
    """A factor at every point of the ground, zero or more. Rules combine: a * b (both must allow it), a + b,
    a | b (the larger), 1 - a; a number times a rule is a density in things per square metre."""

    def __init__(self, op, **kw):
        self.op, self.kw = op, kw

    def __mul__(self, other):
        return Rule('mul', parts=[self, _rule(other)])
    __rmul__ = __mul__

    def __add__(self, other):
        return Rule('add', parts=[self, _rule(other)])
    __radd__ = __add__

    def __or__(self, other):
        return Rule('max', parts=[self, _rule(other)])

    def __rsub__(self, other):
        return Rule('less', top=float(other), part=self)

    def parts(self):
        """The factors of a product, flattened."""
        if self.op != 'mul':
            return [self]
        return [q for p in self.kw['parts'] for q in p.parts()]

    def painted_map(self):
        """The map of a painted rule as an array. It is read once and then held: a field asks for it once for
        every tile of ten metres, and a picture of a kilometre is slow to read."""
        if getattr(self, '_map', None) is None:
            data = np.asarray(_painted(self.kw['map']), np.float64)
            if data.ndim != 2 or not data.size or not np.isfinite(data).all():
                raise ValueError('scatter: painted needs a nonempty 2-D map of finite values')
            # A constant row or column still has two ends in world space.
            for axis in (0, 1):
                if data.shape[axis] == 1:
                    data = np.repeat(data, 2, axis=axis)
            self._map = data
        return self._map

    def hi(self):
        """The largest value the rule can take."""
        o, k = self.op, self.kw
        if o == 'const':
            return k['value']
        if o == 'mul':
            return float(np.prod([p.hi() for p in k['parts']]))
        if o == 'add':
            return float(sum(p.hi() for p in k['parts']))
        if o == 'max':
            return max(p.hi() for p in k['parts'])
        if o == 'less':
            return k['top']
        if o == 'band':
            # The factors add where bands overlap. For disjoint bands at least as
            # wide as the fade, the linear blend cannot exceed the highest factor.
            bands = sorted(k['bands'])
            if any(b - a < k['fade'] for a, b, _ in bands) or any(a[1] > b[0] for a, b in zip(bands, bands[1:])):
                return sum(max(0., w) for _, _, w in bands)
            return max([b[2] for b in bands] + [0.0])
        if o == 'kind':
            return max(list(k['weights'].values()) + [k['default']])
        if o == 'hollow':
            return 1.0 + abs(k['gain'])
        if o == 'gather':
            return 1.0 + k['gain']
        if o == 'noise':
            return (k['sharp'] + 1.0) / (1.0 - k['open'])
        if o == 'painted':
            return max(k['outside'], float(np.max(self.painted_map())))
        return 1.0

    def stage(self):
        """When the rule can be judged: 0 from the place alone, 1 with a course, 2 with the ground, 3 with other things."""
        o = self.op
        if o in ('mul', 'add', 'max'):
            return max(p.stage() for p in self.kw['parts'])
        if o == 'less':
            return self.kw['part'].stage()
        return {'band': 1, 'along': 1, 'kind': 1, 'slope': 2, 'height': 2, 'hollow': 2, 'away': 3, 'gather': 3}.get(o, 0)

    def __call__(self, at):
        o, k = self.op, self.kw
        n = len(at.xy)
        if o == 'const':
            return np.full(n, float(k['value']))
        if o == 'mul':
            f = np.ones(n)
            for p in k['parts']:
                f = f * p(at)
            return f
        if o == 'add':
            return sum(p(at) for p in k['parts'])
        if o == 'max':
            f = k['parts'][0](at)
            for p in k['parts'][1:]:
                f = np.maximum(f, p(at))
            return f
        if o == 'less':
            return np.maximum(k['top'] - k['part'](at), 0.0)
        if o == 'slope':
            deg = np.degrees(np.arccos(np.clip(at.normal[:, 2], -1.0, 1.0)))
            a, b = k['full'], k['none']
            return np.clip((b - deg) / (b - a), 0.0, 1.0)
        if o == 'height':
            z, f = at.z, np.ones(n)
            if k['lo'] is not None:
                f = f * np.clip((z - k['lo']) / k['fade'] + 0.5, 0.0, 1.0)
            if k['hi'] is not None:
                f = f * np.clip((k['hi'] - z) / k['fade'] + 0.5, 0.0, 1.0)
            return f
        if o == 'hollow':
            return np.clip(1.0 + k['gain'] * np.clip(at.hollow(k['radius']) / k['depth'], -1.0, 1.0), 0.0, None)
        if o == 'band':
            s, d = at.located(_course(k['course'], at.env))
            a = np.abs(d) if k['side'] is None else d * (1.0 if k['side'] == 'left' else -1.0)
            f, h = np.zeros(n), 0.5 * k['fade']
            for d0, d1, w in k['bands']:
                if h > 0:
                    up = 1.0 if d0 <= 0 and k['side'] is None else np.clip((a - d0) / (2 * h) + 0.5, 0.0, 1.0)
                    dn = np.clip((d1 - a) / (2 * h) + 0.5, 0.0, 1.0)
                else:
                    up, dn = a >= d0, a < d1
                f += w * up * dn
            if k['side'] is not None:
                f[a < 0] = 0.0
            return f
        if o == 'along':
            s, d = at.located(_course(k['course'], at.env))
            m = (s >= k['s0']) & (s < k['s1'])
            if k['d0'] is not None:
                m &= d >= k['d0']
            if k['d1'] is not None:
                m &= d < k['d1']
            return m.astype(np.float64)
        if o == 'kind':
            C = _course(k['course'], at.env)
            idx = np.asarray(C.kind(at.xy)).reshape(-1).astype(np.int64)
            table = np.array([k['weights'].get(name, k['default']) for name in C.kinds], np.float64)
            return table[np.clip(idx, 0, len(table) - 1)]
        if o == 'inside':
            m = np.zeros(n, bool)
            for s in k['shapes']:
                m |= _in_shape(s, at.xy)
            return m.astype(np.float64)
        if o == 'exclude':
            f = np.ones(n)
            for s in k['shapes']:
                d = _shape_dist(s, at.xy)
                f = np.minimum(f, _smooth((d - k['margin']) / k['fade']) if k['fade'] > 0 else (d > k['margin']).astype(float))
            return f
        if o == 'away':
            d = _thing_dist(at, k['things'], k['radius'] + k['fade'] + 1e-6)
            return _smooth((d - k['radius']) / k['fade']) if k['fade'] > 0 else (d > k['radius']).astype(float)
        if o == 'gather':
            d = _thing_dist(at, k['things'], k['reach'])
            return 1.0 + k['gain'] * (1.0 - _smooth(np.where(np.isfinite(d), d, k['reach']) / k['reach']))
        if o == 'noise':
            key = _key('noise', k['seed'])
            v = 0.65 * _fbm(at.xy, k['big'], key) + 0.35 * _fbm(at.xy, k['small'], key + 7)
            rank = np.interp(v, _RANK, np.linspace(0.0, 1.0, len(_RANK)))
            t = np.clip((rank - k['open']) / (1.0 - k['open']), 0.0, 1.0)
            return (k['sharp'] + 1.0) / (1.0 - k['open']) * np.where(t > 0, t ** k['sharp'], 0.0)
        if o == 'painted':
            M = self.painted_map()
            b = k['bounds']
            uv = np.stack([(at.xy[:, 0] - b[0]) / max(1e-9, b[2] - b[0]) * (M.shape[1] - 1),
                           (at.xy[:, 1] - b[1]) / max(1e-9, b[3] - b[1]) * (M.shape[0] - 1)], 1)
            inside = (uv[:, 0] >= 0) & (uv[:, 1] >= 0) & (uv[:, 0] <= M.shape[1] - 1) & (uv[:, 1] <= M.shape[0] - 1)
            return np.where(inside, _Grid(0.0, 0.0, 1.0, M).at(uv), k['outside'])
        raise ValueError('scatter: unknown rule %r' % o)

    def upper(self, centres, half, env):
        """The most the rule can be anywhere within `half` metres of each centre: lets whole tiles be skipped."""
        o, k = self.op, self.kw
        n = len(centres)
        if o == 'mul':
            f = np.ones(n)
            for p in k['parts']:
                f = f * p.upper(centres, half, env)
            return f
        if o == 'add':
            return sum(p.upper(centres, half, env) for p in k['parts'])
        if o == 'max':
            return np.max([p.upper(centres, half, env) for p in k['parts']], 0)
        if o in ('band', 'along'):
            C = _course(k['course'], env)
            s, d = C.locate(centres)
            d = np.asarray(d, np.float64).reshape(-1)
            if o == 'band':
                a = np.abs(d) if k['side'] is None else d * (1.0 if k['side'] == 'left' else -1.0)
                f = np.zeros(n)
                for d0, d1, w in k['bands']:
                    f = np.maximum(f, np.where((a + half >= d0 - 0.5 * k['fade']) & (a - half <= d1 + 0.5 * k['fade']), w, 0.0))
                return f
            m = np.ones(n, bool)
            if k['d0'] is not None:
                m &= d + half >= k['d0']
            if k['d1'] is not None:
                m &= d - half <= k['d1']
            if k['d0'] is not None and k['d1'] is not None:  # and no farther from the stretch itself than it is wide
                line = _centre_line(C, k['s0'], k['s1'])
                m &= np.isfinite(_nearest(centres, line, max(abs(k['d0']), abs(k['d1'])) + half + 2.0))
            return m.astype(np.float64)
        if o == 'inside':
            m = np.zeros(n, bool)
            for s in k['shapes']:
                m |= _shape_dist(s, centres) <= half
            return m.astype(np.float64)
        return np.full(n, self.hi())

    def spec(self):
        """The rule as a plain dict that json can hold (courses and things by name)."""
        def plain(v):
            if isinstance(v, Rule):
                return v.spec()
            if isinstance(v, np.ndarray):
                # Lists in a distance rule are multiple references, not rows of points.
                return {'points': v.tolist()} if self.op in ('away', 'gather') else v.tolist()
            if isinstance(v, (list, tuple)):
                return [plain(x) for x in v]
            if isinstance(v, dict):
                return {a: plain(b) for a, b in v.items()}
            if v is None or isinstance(v, (str, int, float, bool)):
                return v
            if isinstance(v, Layer):
                return v.key
            raise ValueError('scatter: a rule that holds %r cannot be written to a file; name it instead (a course by its '
                             'file, a layer by its name)' % (type(v).__name__,))
        return {self.op: {a: plain(b) for a, b in self.kw.items()}}


def _rule(v):
    """A rule from a rule, a number, or the plain dict a rule writes."""
    if isinstance(v, Rule):
        return v
    if isinstance(v, (int, float)):
        return Rule('const', value=float(v))
    if isinstance(v, dict) and len(v) == 1:
        (op, kw), = v.items()
        kw = dict(kw)
        for a in ('parts',):
            if a in kw:
                kw[a] = [_rule(p) for p in kw[a]]
        if 'part' in kw:
            kw['part'] = _rule(kw['part'])
        return Rule(op, **kw)
    raise ValueError('scatter: not a rule: %r' % (v,))


def _painted(m):
    """A painted map as an array (rows from the south): an array, a .npy file, or a picture Blender can read."""
    if isinstance(m, np.ndarray):
        return m
    if isinstance(m, (list, tuple)):
        return np.asarray(m, np.float64)
    if isinstance(m, str) and m.endswith('.npy'):
        return np.load(m)
    bpy = _bpy()
    # A previous rule may have seen another version of the file at the same path.
    img = bpy.data.images.load(m, check_existing=False) if isinstance(m, str) else m
    try:
        w, h = img.size
        px = np.empty(w * h * img.channels, np.float32)
        img.pixels.foreach_get(px)
        return px.reshape(h, w, img.channels)[:, :, 0].astype(np.float64)
    finally:
        if isinstance(m, str):
            bpy.data.images.remove(img)


def slope(full_below=25.0, none_above=40.0):
    """Grows on ground flatter than `full_below` degrees, not at all on ground steeper than `none_above`. Give them
    the other way round (slope(50, 30)) for what grows on steep ground only."""
    return Rule('slope', full=float(full_below), none=float(none_above))


def height(lo=None, hi=None, fade=2.0):
    """Grows between the heights lo and hi (world z, metres), fading in and out over `fade` metres."""
    return Rule('height', lo=lo, hi=hi, fade=max(1e-6, float(fade)))


def hollow(gain=1.0, radius=6.0, depth=0.5):
    """More where the ground lies lower than its surroundings within `radius` (gain > 0: what likes wet feet), less
    there for gain < 0 (what likes a rise). `depth` metres below the surroundings counts as a full hollow."""
    return Rule('hollow', gain=float(gain), radius=float(radius), depth=float(depth))


def band(course, bands, fade=1.0, side=None):
    """By distance from the centre line of a course. bands: [(from_m, to_m, factor), ...]; outside every band nothing
    grows. Typical for a 5 m path: [(0, 2.5, 0), (2.5, 4.5, 1), (4.5, 7, .3)] gives a verge. `fade` metres blend one
    band into the next. side: None for both sides, 'left' or 'right' for one (distances are then counted on that
    side only). The course is anything with locate(xy) -> s, d."""
    return Rule('band', course=course, bands=[[float(a), float(b), float(w)] for a, b, w in bands], fade=float(fade), side=side)


def along(course, s0, s1, d0=None, d1=None):
    """A stretch of a course: from arc length s0 up to s1 (and between the signed distances d0 and d1 left of the
    centre line, where given). Half-open, so that stretches that follow each other share nothing: a zone."""
    return Rule('along', course=course, s0=float(s0), s1=float(s1), d0=d0, d1=d1)


def kind(course, weights, default=0.0):
    """By what the ground is, as the course names it: kind(C, {'grass': 1, 'gravel': .15}); other kinds get `default`."""
    return Rule('kind', course=course, weights=dict(weights), default=float(default))


def noise(big=40.0, small=6.0, open=0.2, sharp=1.0, seed=0):
    """Clearings and thickets: noise at two sizes (metres). A share `open` of the ground gets nothing; the rest rises
    to thickets, the more sharply the larger `sharp` (0: patches of even density with sharp edges). The mean over a
    large area stays 1, so the density you asked for is still the mean."""
    return Rule('noise', big=float(big), small=float(small), open=min(0.95, max(0.0, float(open))), sharp=float(sharp), seed=int(seed))


def painted(map, bounds, outside=0.0):
    """A painted map: a 2-D array (row 0 in the south), a .npy file or a picture, stretched over
    bounds=(x0, y0, x1, y1). Its values are the factor."""
    return Rule('painted', map=map, bounds=[float(v) for v in bounds], outside=float(outside))


def inside(*shapes):
    """Only inside these shapes: boxes ((x0, y0), (x1, y1)), circles (x, y, r), polygons [(x, y), ...], objects. A zone."""
    return Rule('inside', shapes=[_shape(s) for s in shapes])


def exclude(*shapes, margin=0.0, fade=0.0):
    """Nothing inside these shapes, nor within `margin` metres of them: a building, a parking place, a pond."""
    return Rule('exclude', shapes=[_shape(s) for s in shapes], margin=float(margin), fade=float(fade))


def away(things, radius=0.3, fade=0.0):
    """Nothing within `radius` metres of the things (measured from their edge): nothing grows through a rock.
    For a field supply foot= in the kind (radius in metres, default 0.12 times spacing or zero for unspaced
    kinds). A field of this session counts with everything its layer grows, culled or not, so that every builder and every
    camera path get the same; a field of a file made earlier counts with the things it still holds.
    things: a field (the object or its name), a layer of the plan by name, points as an array (x, y[, z[, r]]),
    objects, or a list of these."""
    return Rule('away', things=things, radius=float(radius), fade=float(fade))


def gather(things, reach=3.0, gain=2.0):
    """More near the things: (1 + gain) times as much at their foot, falling to 1 at `reach` metres. Small things
    gather at the foot of big ones."""
    return Rule('gather', things=things, reach=float(reach), gain=float(gain))


# ------------------------------------------------------------------ sources: what is placed
def source(*lods, name=None, size_m=None, lod_m=None):
    """One individual to place, from objects: source(near, middle, far). Each level is one object or a list of
    objects that together are the thing (the parts of a library model). `lod_m` may say from how many metres each
    further level is good enough (else it follows from the size on the picture)."""
    lods = [list(l) if isinstance(l, (list, tuple)) else [l] for l in lods]
    d = dict(name=name or lods[0][0].name, lods=[l[0] if len(l) == 1 else l for l in lods])
    if size_m is not None:
        d['size_m'] = tuple(size_m)
    if lod_m is not None:
        d['lod_m'] = list(lod_m)
    return d


def library(name, only=None, lods=(0, 1, 2)):
    """The things of a scanned model of the kit's library as individuals with levels of detail: one per thing of
    the model (a set of four ferns gives four). name, only: as assets.model takes them."""
    import assets
    per = [assets.model(name, collection=False, lod=k, only=only) for k in lods]
    return [source(*[p[i] for p in per], name=per[0][i].name) for i in range(len(per[0]))]


def _tris(ob):
    return _mesh_tris(getattr(ob, 'data', None))


def _mesh_tris(me):
    if me is None or not hasattr(me, 'polygons'):
        return 0
    n = len(me.polygons)
    if not n:
        return 0
    tot = np.empty(n, np.int32)
    me.polygons.foreach_get('loop_total', tot)
    return int((tot - 2).sum())


def _individual(s):
    """An individual as this module keeps it: name, lods (each a list of objects), tris per lod, height, radius."""
    if not isinstance(s, dict):
        s = source(s)
    lods = [list(l) if isinstance(l, (list, tuple)) else [l] for l in s['lods']]
    size = s.get('size_m')
    if size is None:                                        # of what is instanced: one object comes as its own data,
        from mathutils import Vector                        # several come as they stand to each other
        one = len(lods[0]) == 1
        c = np.array([tuple(Vector(b) if one else o.matrix_basis @ Vector(b)) for o in lods[0] for b in o.bound_box])
        size = tuple(c.max(0) - c.min(0))
    far = s.get('lod_m')
    if far is None and s.get('reach_m') is not None:        # trees.make says from where each of its levels is meant
        far = list(s['reach_m'])[1:]
    return dict(name=s.get('name') or lods[0][0].name, lods=lods, tris=[sum(_tris(o) for o in l) for l in lods],
                height=float(size[2]), radius=0.5 * float(max(size[0], size[1])), lod_m=list(far) if far else None)


def _kinds(sources):
    """sources as a list of kinds: each entry is an individual, a list of individuals, or (that, weight[, spacing]),
    or a dict(of=..., weight=, spacing=, where=, name=, foot=, face=, face_jitter=, light_deg=, lean_out=): `face` is
    a course or points; the things of that kind are turned so that their open side (light_deg from their +X) looks
    at it, and lean towards it by about lean_out degrees (see edge())."""
    out = []
    if isinstance(sources, dict) and 'lods' not in sources:
        sources = [dict(name=k, of=v) for k, v in sources.items()]
    elif isinstance(sources, dict) or hasattr(sources, 'bound_box'):
        sources = [sources]
    for n, e in enumerate(sources):
        k = dict(weight=1.0, spacing=None, where=None, name='kind%d' % n, foot=None, face=None, face_jitter=40.0, light_deg=0.0, lean_out=0.0)
        if isinstance(e, dict) and 'of' in e:
            k.update(e)
            what = e['of']
        elif isinstance(e, tuple) and len(e) in (2, 3) and isinstance(e[1], (int, float)):
            what, k['weight'] = e[0], float(e[1])
            if len(e) == 3:
                k['spacing'] = e[2]
        else:
            what = e
        many = isinstance(what, (list, tuple)) and not (isinstance(what, dict))
        k['of'] = [_individual(s) for s in (what if many else [what])]
        if not k['of']:
            raise ValueError('scatter: kind %s has no individual' % k['name'])
        out.append(k)
    return out


# ------------------------------------------------------------------ a layer: the whole recipe, without the objects
def _lattice(n):
    """A step q and a factor g so that ((ix + iy * q) mod n) * g mod n gives every cell one of n numbers, cells with
    equal numbers lie as far apart as n allows (about the square root of n cells), and the numbers of neighbouring
    cells have nothing to do with each other."""
    best, arg = -1, 0
    r = int(math.ceil(math.sqrt(n))) + 2
    for q in range(1, n):
        near = n * n                                        # (n, 0) always has the same number as (0, 0)
        for dy in range(1, r + 1):
            dx = (-dy * q) % n
            near = min(near, min(dx, n - dx) ** 2 + dy * dy)
        if near > best:
            best, arg = near, q
    g = max(1, int(round(n * 0.618)))                       # and a factor that sends neighbouring numbers far apart
    while math.gcd(g, n) != 1:
        g += 1
    return arg, g


def _shortest(u, v):
    """The squared length of the shortest vector of the lattice that two whole-number vectors span (Gauss)."""
    while True:
        if u[0] * u[0] + u[1] * u[1] > v[0] * v[0] + v[1] * v[1]:
            u, v = v, u
        uu = u[0] * u[0] + u[1] * u[1]
        n = int(math.floor((u[0] * v[0] + u[1] * v[1]) / uu + 0.5))
        if n == 0:
            return uu
        v = (v[0] - n * u[0], v[1] - n * u[1])


def _sublattice(n, q, count):
    """The cells with one number of _lattice(n) are a lattice themselves, spanned by (n, 0) and (-q, 1). Of its
    sub-lattices that take one cell in `count`, this is the one whose cells lie furthest apart: (a, b, d), spanned
    by a times the first vector and by b times the first plus d times the second."""
    best, arg = -1, (count, 0, 1)
    for d in range(1, count + 1):
        if count % d:
            continue
        a = count // d
        for b in range(a):
            near = _shortest((a * n, 0), (b * n - d * q, d))
            if near > best:
                best, arg = near, (a, b, d)
    return arg


class Layer:
    """Everything that decides where the things of one kind of cover stand, apart from the objects themselves: the
    density rule, the kinds with their weights and spacings, the variation, the seed. Two builders who hold equal
    layers and the same ground get, each in its zone, the two parts of one whole."""

    def __init__(self, key, density, kinds=None, spacing=None, seed=0, oversample=2.0, size=(0.8, 1.25), mix=True, course=None,
                 layers=None):
        self.key, self.rule, self.seed = key, _rule(density), int(seed)
        self.kinds = kinds or [dict(name='kind0', weight=1.0, spacing=None, where=None, foot=None, of=[])]
        for k in self.kinds:
            if k.get('spacing') is None:
                k['spacing'] = spacing
            k['where'] = None if k.get('where') is None else _rule(k['where'])
        self.oversample, self.size, self.mix = float(oversample), (float(size[0]), float(size[1])), bool(mix)
        self.course, self.layers = course, layers if layers is not None else {}
        self.hi = self.rule.hi()
        if not self.hi > 0:
            raise ValueError('scatter: the density of %s is zero everywhere' % key)
        self.cell = 1.0 / math.sqrt(self.hi * self.oversample)
        self.rad = max([float(k['spacing'] or 0.0) for k in self.kinds]) * self.size[1]
        self.halo = 2.0 * ROUNDS * self.rad
        self.foot = max(self._foot()) * self.size[1]            # the widest foot a thing of this layer can have
        self._lat = {}

    def _env(self, ground, box, busy, env=None):
        e = dict(ground=ground, box=box, course=self.course, layers=self.layers, busy=set(busy) | {self.key})
        if env:                                 # heights and courses already worked out are shared; things are not
            e.update({k: v for k, v in env.items() if isinstance(k, tuple) and k[0] in ('course',)})
        return e

    def points(self, ground, box, zone=None, eyes=None, keeping=None, busy=(), env=None, stats=None):
        """The things of this layer inside `box` = (x0, y0, x1, y1) (and inside `zone`, a rule, where given), as
        arrays: xy, z, normal, kind, ix, iy, h (the hash everything else follows from), size, foot. Not culled. With
        `eyes` (and `keeping`, the options of keep) nothing is made that the path could not see anyway."""
        ground = ground if isinstance(ground, Ground) else Ground(ground)
        halo = self.halo
        full = (box[0] - halo, box[1] - halo, box[2] + halo, box[3] + halo)
        env = self._env(ground, full, busy, env)
        c = self.cell
        B = int(min(512, max(4, round(10.0 / c))))              # cells along the side of a tile of about ten metres
        T = B * c
        tx = np.arange(math.floor(full[0] / T), math.floor(full[2] / T) + 1)
        ty = np.arange(math.floor(full[1] / T), math.floor(full[3] / T) + 1)
        TX, TY = [a.ravel() for a in np.meshgrid(tx, ty)]
        centres = np.stack([(TX + 0.5) * T, (TY + 0.5) * T], 1)
        half = T * 0.7072
        live = self.rule.upper(centres, half, env) > 0
        if zone is not None:
            live &= zone.upper(centres, half + halo, env) > 0
        # the largest a thing of this layer can be (it may be 6 % taller than its size says): keep() has the last word
        wide = max([max(i['height'], 2 * i['radius']) for k in self.kinds for i in k['of']] + [0.0]) * self.size[1] * 1.06
        reach = None
        if eyes is not None and keeping is not None:
            reach = float(_reach(np.array([wide]), keeping)[0]) + halo
            live &= np.isfinite(_nearest(centres, eyes[:, :2], reach + half))
        TX, TY = TX[live], TY[live]
        wsum = sum(k['weight'] for k in self.kinds)
        ar = np.arange(B)
        got = []
        per = max(1, 1200000 // (B * B))
        parts = sorted(self.rule.parts(), key=lambda p: p.stage())
        early, late = [p for p in parts if p.stage() < 2], [p for p in parts if p.stage() >= 2]
        scale = self.hi * self.oversample
        key = _key(self.key, self.seed)
        for a in range(0, len(TX), per):
            nt = len(TX[a:a + per])
            ix = np.broadcast_to(TX[a:a + per, None, None] * B + ar[None, None, :], (nt, B, B)).ravel()
            iy = np.broadcast_to(TY[a:a + per, None, None] * B + ar[None, :, None], (nt, B, B)).ravel()
            tile = np.repeat(np.arange(nt), B * B)
            h = _hash(ix, iy, key)
            ua = _uni(h, 0)
            m = ua * self.oversample < 1.0                      # no rule lets more than this through
            ix, iy, h, ua, tile = ix[m], iy[m], h[m], ua[m], tile[m]
            xy = np.stack([(ix + _uni(h, 1)) * c, (iy + _uni(h, 2)) * c], 1)
            m = (xy[:, 0] >= full[0]) & (xy[:, 0] < full[2]) & (xy[:, 1] >= full[1]) & (xy[:, 1] < full[3])
            if reach is not None:                               # a first look at the distance to the path, never too far
                d = _tile_dist(TX[a:a + per], TY[a:a + per], T, eyes[:, :2], reach, tile, xy)
                m &= d < reach
                if not self.rad:                                # thinning can only be done here where nothing keeps a spacing
                    m &= _uni(h, 9) < _share(d, np.full(len(d), wide), keeping) + 1e-6       # keep() has the last word
            at = _At(xy[m], ground, env)
            ix, iy, h, ua = ix[m], iy[m], h[m], ua[m]
            f, rest = np.ones(len(h)), self.hi
            for p in early:                                     # the rules that need no ground: most candidates go here
                f = f * p(at)
                rest = rest / p.hi() if p.hi() > 0 else 0.0
                m = ua * scale < f * rest                       # what the rules still to come cannot save goes now
                at, ix, iy, h, ua, f = at.take(m), ix[m], iy[m], h[m], ua[m], f[m]
            got.append((at.xy, ix, iy, h, ua, f))
        none = (np.zeros((0, 2)), np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.uint64), np.zeros(0), np.zeros(0))
        xy, ix, iy, h, ua, f = [np.concatenate(v) for v in zip(*got)] if got else none
        at = _At(xy, ground, env)                               # one look at the ground for all that is left
        m = at.ok
        at, ix, iy, h, ua, f = at.take(m), ix[m], iy[m], h[m], ua[m], f[m]
        rest = self.hi
        for p in early:
            rest = rest / p.hi() if p.hi() > 0 else 0.0
        for p in late:
            f = f * p(at)
            rest = rest / p.hi() if p.hi() > 0 else 0.0
            m = ua * scale < f * rest
            at, ix, iy, h, ua, f = at.take(m), ix[m], iy[m], h[m], ua[m], f[m]
        # which kind: by weight, each kind where its own rule lets it grow
        W = np.stack([k['weight'] * (k['where'](at) if k['where'] is not None else np.ones(len(h))) for k in self.kinds], 1)
        tot = W.sum(1)
        m = (ua * scale < f * tot / wsum) & (tot > 0)
        at, ix, iy, h, W, tot = at.take(m), ix[m], iy[m], h[m], W[m], tot[m]
        kd = (np.cumsum(W, 1) < (_uni(h, 3) * tot)[:, None]).sum(1).clip(0, len(self.kinds) - 1)
        P = dict(xy=at.xy, z=at.z, normal=at.normal, kind=kd, ix=ix, iy=iy, h=h)
        P['ind'], turn, big = self._deal(P)
        lo, hi = self.size
        # 0..1 of the turn a thing may have; the steps leave a gap (13.5 of 30 degrees), so that things of two steps
        # are never turned alike; and the steps of size leave one of an eighth in size where the range is wide enough
        P['turn'] = (turn + 0.225 + 0.55 * _uni(h, 7)) / self._turn_steps()[kd] if self.mix else _uni(h, 7)
        fill = float(np.clip(1.0 - math.log(1.13) * SIZES / math.log(hi / lo), 0.2, 1.0)) if hi > lo else 1.0
        P['size'] = lo * (hi / lo) ** ((big + 0.5 + fill * (_uni(h, 4) - 0.5)) / SIZES if self.mix else _uni(h, 4))
        if any(k.get('face') is not None for k in self.kinds):
            P['yaw'], P['out'], P['tip'] = self._facing(P, env)
        if stats is not None:
            stats['tiles'], stats['grown'] = int(len(TX)), int(len(P['h']))
        if self.rad and len(P['h']):
            sp = np.array([float(k['spacing'] or 0.0) for k in self.kinds])[P['kind']] * P['size']
            stay = _space(P['xy'], sp, sp / self.rad + _uni(P['h'], 5))        # the larger first, then by its number
            P = {k: v[stay] for k, v in P.items()}
            if stats is not None:
                stats['spaced'] = int(stay.sum())
        m = (P['xy'][:, 0] >= box[0]) & (P['xy'][:, 0] < box[2]) & (P['xy'][:, 1] >= box[1]) & (P['xy'][:, 1] < box[3])
        if zone is not None and m.any():
            m[m] = zone(_At(P['xy'][m], ground, env)) > 0
        P = {k: v[m] for k, v in P.items()}
        P['foot'] = np.array(self._foot())[P['kind']] * P['size']
        return P

    def _facing(self, P, env):
        """For the things whose kind looks at a line with its open side (an edge tree keeps its low branches towards
        the way and leans out over it): the turn about the vertical, the direction on the map to the line and how
        far the thing is tipped that way, all in radians. The turn is NaN and the tip 0 for everything else: those
        keep the turn they were dealt."""
        n = len(P['h'])
        yaw, out, tip = np.full(n, np.nan), np.zeros(n), np.zeros(n)
        for i, k in enumerate(self.kinds):
            m = P['kind'] == i
            if k.get('face') is None or not m.any():
                continue
            to = _toward(k['face'], P['xy'][m], env)
            h = P['h'][m]
            out[m] = np.arctan2(to[:, 1], to[:, 0])
            yaw[m] = out[m] - np.radians(float(k.get('light_deg', 0.0))) + np.radians(float(k.get('face_jitter', 40.0))) * (2.0 * P['turn'][m] - 1.0)
            tip[m] = np.radians(float(k.get('lean_out', 0.0))) * (0.5 + _uni(h, 22))
        return yaw, out, tip

    def _turn_steps(self):
        """Into how many steps the turns of each kind are dealt: TURNS of the full circle, 30 degrees each; a kind
        that looks at a line has only the degrees to both sides of it that it may turn away."""
        return np.array([TURNS if k.get('face') is None else max(1, int(2.0 * float(k.get('face_jitter', 40.0)) // 30.0)) for k in self.kinds])

    def _foot(self):
        """Exclusion radius for away and gather. Defaults to 12 percent of the nominal spacing."""
        return [float(k['foot']) if k.get('foot') is not None else (0.12 * k['spacing'] if k.get('spacing') else 0.0) for k in self.kinds]

    def _deal(self, P):
        """Which individual of its kind each point is, and which step of turn and of size it gets. With `mix` the
        step of turn and of size is dealt over the cells by a lattice that does not know how many individuals there
        are (a plan without sources must give every thing the size the builder gives it); the cells of one step are a
        lattice themselves, and the individuals are dealt within it, so that two things alike in all three stand as
        far apart as the number of individuals allows. Without `mix`: by the hash."""
        ind, turn, big = [np.zeros(len(P['h']), np.int64) for _ in range(3)]
        steps = self._turn_steps()
        for n, k in enumerate(self.kinds):
            m, cnt, turns = P['kind'] == n, max(1, len(k['of'])), int(steps[n])
            if not m.any():
                continue
            if self.mix:
                M, key = turns * SIZES, _key(k['name'], self.seed)
                if M not in self._lat:
                    self._lat[M] = _lattice(M)
                q, g = self._lat[M]
                x, y = P['ix'][m] + key % M, P['iy'][m]
                r = (x + y * q) % M
                turn[m], big[m] = (r * g % M) % turns, (r * g % M) // turns
                if cnt > 1:
                    if (M, cnt) not in self._lat:
                        self._lat[(M, cnt)] = _sublattice(M, q, cnt)
                    a, b, d = self._lat[(M, cnt)]
                    i = (x - r + y * q) // M                        # the cell's place among the cells of its step
                    first = (_uni(_hash(r, np.zeros_like(r), key), 1) * cnt).astype(np.int64)   # each step begins with another individual
                    ind[m] = ((i - (y // d) * b) % a + a * (y % d) + first) % cnt
            else:
                ind[m] = (_uni(P['h'][m], 6) * cnt).astype(np.int64).clip(0, cnt - 1)
        return ind, turn, big

    def individual(self, P):
        """Which individual of its kind each point of points() is."""
        return P['ind']


# ------------------------------------------------------------------ what a path can see
def _hush(ob):
    """Before a walk over the frames: every object of the scene that does not carry `ob` (its parents, the targets
    of its constraints and of its drivers, and theirs) is hidden from the viewport, so that a step of a frame works
    out what moves the camera and not every field of the land (two seconds a step in a joined scene, and a camera
    that rides on something is asked three times a frame). Returns the objects it hid."""
    bpy = _bpy()
    need, todo = set(), [ob]
    while todo:
        o = todo.pop()
        if not isinstance(o, bpy.types.Object) or o in need:
            continue
        need.add(o)
        todo.append(o.parent)
        for c in o.constraints:
            todo.append(getattr(c, 'target', None))
            for t in getattr(c, 'targets', ()):
                todo.append(getattr(t, 'target', None))
        ad = o.animation_data
        for d in (ad.drivers if ad is not None else ()):
            for v in d.driver.variables:
                for t in v.targets:
                    todo.append(t.id)
    held = []
    for o in bpy.context.scene.objects:
        if o in need or o.hide_viewport:
            continue
        try:
            o.hide_viewport = True
        except (AttributeError, RuntimeError):              # an object of a linked file cannot be hidden: it stays
            continue
        held.append(o)
    return held


def _eyes(path, ground, eye=1.5, step=2.0):
    """The places a camera is at, as an array (m, 3) no more than `step` apart, and the longest lens among them.
    path: a camera (or any object) with its motion, a course (its centre line, `eye` metres above the ground), an
    array of positions (x, y, z), or a list of these."""
    if not math.isfinite(step) or step <= 0:
        raise ValueError('scatter: step must be positive and finite')
    lens = None
    if hasattr(path, 'at') and hasattr(path, 'length'):
        n = max(2, int(math.ceil(path.length / step)) + 1)
        pos = _positions(path, np.linspace(0.0, path.length, n))
        z = pos[:, 2] if pos.shape[1] > 2 else np.asarray(path.height(pos[:, :2]), np.float64).reshape(-1)
        E = np.column_stack([pos[:, :2], z + eye])
    elif hasattr(path, 'matrix_world'):
        cam = getattr(path, 'type', '') == 'CAMERA'
        if cam:
            lens = _lens_of(path.data)
        sc = _bpy().context.scene
        a, b = sc.frame_start, sc.frame_end
        owners = [path] + ([path.data] if getattr(path, 'data', None) is not None else [])
        while owners[0].parent is not None:                 # what it rides on moves it too
            owners.insert(0, owners[0].parent)
        for owner in owners:                                # keys beyond the scene's range count: a shot's range is often
            anim = getattr(owner, 'animation_data', None)   # set after the camera has its keys
            if anim is not None and anim.action is not None:
                start, end = anim.action.curve_frame_range
                a, b = min(a, int(math.floor(start))), max(b, int(math.ceil(end)))
        frames = np.arange(a, b + 1, dtype=np.float64)      # every frame: a move of one frame is a move
        if sc.render.use_motion_blur:                       # and where the shutter opens and closes
            half = 0.5 * float(sc.render.motion_blur_shutter)
            frames = np.unique(np.concatenate([frames - half, frames, frames + half]))
        E = None if EYES_BY_FRAMES else _moves(path, frames)
        if E is None:                                       # its place is not its own curves alone: Blender is asked
            f0, sub0 = sc.frame_current, sc.frame_subframe
            E = []
            held = _hush(path)                              # only what carries the camera is worked out at each frame
            try:
                for f in frames:
                    whole = int(math.floor(f))
                    sc.frame_set(whole, subframe=float(f - whole))
                    E.append(tuple(path.matrix_world.translation))
                    if cam:
                        lens = max(lens, _lens_of(path.data))
            finally:
                for o in held:
                    o.hide_viewport = False
                sc.frame_set(f0, subframe=sub0)
            E = np.array(E)
    else:
        try:
            E = np.asarray(path, np.float64)
        except (TypeError, ValueError):
            E = None
        if E is None or E.ndim > 2:
            got = [_eyes(p, ground, eye, step) for p in path]           # a list of paths: all of them
            lenses = [l for _, l in got if l]
            return np.concatenate([e for e, _ in got]), (max(lenses) if lenses else None)
        if E.ndim == 0 or E.size % 3 or (E.ndim == 2 and E.shape[1] != 3):
            raise ValueError('scatter: positions must be triples (x, y, z)')
        E = E.reshape(-1, 3)
    if not len(E) or not np.isfinite(E).all():
        raise ValueError('scatter: the camera path needs finite positions')
    if len(E) > 1:                                          # fill in so that no step is longer than `step`
        d = np.linalg.norm(np.diff(E, axis=0), axis=1)
        n = np.maximum(1, np.ceil(d / step).astype(int))
        t = np.concatenate([np.arange(k) / k + i for i, k in enumerate(n)] + [[len(E) - 1.0]])
        i = np.minimum(t.astype(int), len(E) - 2)
        E = E[i] + (E[i + 1] - E[i]) * (t - i)[:, None]
        E = E[np.concatenate([[True], np.linalg.norm(np.diff(E, axis=0), axis=1) > 1e-6])]
    return E, (lens or None)


def _lens_of(d):
    """The lens a camera is judged by, as a focal length on a 36 mm frame. A lens that keeps lines straight draws a
    thing at the frame's edge larger than in its middle, by 1 / cos**2 of the angle off the axis, so the edge decides
    how far things count and how fine they must be; a lens that bends lines (a small action camera) draws the same
    angle on the same width everywhere."""
    if d.type == 'ORTHO':
        raise ValueError('scatter: a camera without perspective draws a thing as large from any distance, so nothing can be '
                         'culled by distance for it: leave these fields whole')
    if d.type == 'PANO':
        fov = float(getattr(d, 'fisheye_fov', 0.0) or 0.0)
        if fov <= 0.0 or 'FISHEYE' not in str(getattr(d, 'panorama_type', '')):
            fov = 2.0 * math.pi
        return 36.0 / fov
    f = d.lens * 36.0 / d.sensor_width
    return f / math.cos(min(math.atan(18.0 / f), math.radians(65.0))) ** 2


EYES_BY_FRAMES = False       # True: always ask Blender where a camera is, frame by frame (the slow way, for checks)


def _moves(ob, frames):
    """Where an object is at each of the frames, read from its own location curves; None where that is not the
    whole story (a parent, a constraint, a driver, layers of animation, a lens that changes). Asking Blender frame
    by frame runs the whole scene every time: seconds a call in a scene with a million instances."""
    ad = ob.animation_data
    if ob.parent is not None or len(ob.constraints) or any(abs(v) > 0 for v in ob.delta_location):
        return None
    data = getattr(ob, 'data', None)
    if data is not None and getattr(data, 'animation_data', None) is not None:
        return None
    E = np.tile(np.array(ob.location, np.float64), (len(frames), 1))
    if ad is None:
        return E
    if len(ad.drivers) or len(ad.nla_tracks) or ad.action is None:
        return None if (len(ad.drivers) or len(ad.nla_tracks)) else E
    try:
        curves = list(ad.action.fcurves)
    except Exception:                                       # noqa: BLE001 (an action this Blender does not hand out as curves)
        return None
    for fc in curves:
        if fc.data_path == 'location' and 0 <= fc.array_index < 3:
            E[:, fc.array_index] = [np.float32(fc.evaluate(float(f))) for f in frames]
        elif fc.data_path not in ('rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale'):
            return None
    return E


def _keeping(o):
    """The options of keep(), filled in."""
    d = dict(reach=40.0, least=12.0, most=1000.0, full=0.5, lod_px=None, lod_m=None, lens_mm=None, width_px=3840,
             eye=1.5, step=2.0, terrain=True, margin=1.0, swell=1.5, dither=0.15, picture=None, scale=None)
    for k in o:
        if k not in d:
            raise TypeError('scatter: unknown option %r (keep takes %s)' % (k, ', '.join(sorted(d))))
    d.update(o)
    return d


def _reach(size, o):
    """How far away a thing of this size (its largest dimension, metres) still counts."""
    return np.clip(o['reach'] * size, o['least'], o['most'])


def _share(d, size, o):
    """The share of things of this size that is kept at nearest distance d: all of them up to `full` of the reach,
    then fewer and fewer, none beyond the reach."""
    r = _reach(size, o)
    return 1.0 - _smooth((d - o['full'] * r) / np.maximum(1e-9, (1.0 - o['full']) * r))


def _viewshed(G, eyes, R, margin):
    """For every node of the height grid G, the least height above the ground there that some eye within R metres
    sees over the ground between (np.inf where no eye is within R). Sided towards seeing: the ground that hides is
    taken a little lower and narrower than it is, the ground that is looked at a little higher."""
    g = G.step
    ny, nx = G.Z.shape
    low = _filter3(G.Z, np.fmin) - margin
    low = np.where(np.isfinite(low), low, -np.inf)
    high = np.nan_to_num(_filter3(G.Z, np.fmax), nan=-np.inf)
    H = np.full((ny, nx), np.inf)
    n_az = int(np.clip(math.ceil(2 * math.pi * R / (1.5 * g)), 64, 2048))
    dr = 0.7 * g
    n_r = max(2, int(math.ceil(R / dr)))
    az = np.arange(n_az) * (2 * math.pi / n_az)
    rr = (np.arange(n_r) + 1.0) * dr
    DX, DY = np.cos(az)[:, None] * rr[None, :], np.sin(az)[:, None] * rr[None, :]
    w = int(math.ceil(R / g)) + 1
    for ex, ey, ez in eyes:
        i = np.rint((ex + DX - G.x0) / g).astype(np.int64)
        j = np.rint((ey + DY - G.y0) / g).astype(np.int64)
        ok = (i >= 0) & (j >= 0) & (i < nx) & (j < ny)
        s = np.where(ok, (low[np.clip(j, 0, ny - 1), np.clip(i, 0, nx - 1)] - ez) / rr[None, :], -np.inf)
        s = np.maximum.accumulate(s, axis=1)
        s = np.concatenate([np.full((n_az, 2), -np.inf), s[:, :-2]], 1)       # only what lies clearly before a place hides it
        s = np.minimum(s, np.minimum(np.roll(s, 1, 0), np.roll(s, -1, 0)))    # and only what is wider than one direction
        ci, cj = int(round((ex - G.x0) / g)), int(round((ey - G.y0) / g))
        i0, i1, j0, j1 = max(0, ci - w), min(nx, ci + w + 1), max(0, cj - w), min(ny, cj + w + 1)
        if i0 >= i1 or j0 >= j1:
            continue
        dx = G.x0 + np.arange(i0, i1) * g - ex
        dy = G.y0 + np.arange(j0, j1) * g - ey
        d = np.hypot(dx[None, :], dy[:, None])
        ia = np.rint(np.arctan2(dy[:, None], dx[None, :]) / (2 * math.pi) * n_az).astype(np.int64) % n_az
        ir = np.clip(np.floor(d / dr).astype(np.int64) - 1, 0, n_r - 1)
        sv = s[ia, ir]
        clear = ~np.isfinite(sv)                                # nothing in between: seen down to the ground
        rise = np.where(clear, -np.inf, np.where(clear, 0.0, sv) * d)
        with np.errstate(invalid='ignore'):                     # no ground under a place: nothing is hidden there (NaN)
            need = np.where(d <= R, ez + rise - high[j0:j1, i0:i1], np.inf)
        H[j0:j1, i0:i1] = np.minimum(H[j0:j1, i0:i1], need)
    return H


def _check_hidden(P, hidden, eyes, ground, R, margin):
    """A coarse grid can bridge a gap in a ridge. Require evidence of an obstruction on the
    sightlines to the top and both sides from every nearby eye. Missing a narrow obstruction keeps a
    few extra plants. Bound temporary storage even on a path with many samples."""
    ids = np.flatnonzero(hidden)
    width = P.get('width', P['wide'])
    t = np.arange(1, 10)[None, :, None] / 10.0
    for start in range(0, len(ids), 1024):
        group = ids[start:start + 1024]
        tip = np.column_stack([P['xy'][group], P['z'][group] + P['top'][group]])
        for a in range(0, len(eyes), 64):
            E = eyes[a:a + 64]
            dist2 = ((tip[:, None, :2] - E[:, :2]) ** 2).sum(2)
            i, j = np.nonzero(hidden[group, None] & (dist2 <= R * R))
            for side in (0, -1, 1):
                if not len(i):
                    break
                delta = tip[i] - E[j]
                if side:
                    offset = side * 0.5 * width[group[i]] / np.maximum(1.e-9, np.sqrt(dist2[i, j]))
                    delta[:, :2] += np.column_stack((-delta[:, 1], delta[:, 0])) * offset[:, None]
                line = E[j, None, :] + t * delta[:, None, :]
                z, _, ok = ground.sample(line[:, :, :2].reshape(-1, 2))
                blocked = ok & (z > line[:, :, 2].ravel() + margin)
                hidden[group[i[~blocked.reshape(len(i), -1).any(1)]]] = False
                remain = hidden[group[i]]
                i, j = i[remain], j[remain]
    return hidden


def _keep(P, eyes, lens, ground, o):
    """Judge things against a path. P: arrays xy, z, top (height of each thing), wide (its largest dimension), u (its
    number for thinning), v (its number for the level of detail), lods (how many levels its individual has), far
    (optional: metres from which each further level is good, per thing). Returns (state, lod, near, swell): state
    0 kept, 1 beyond its reach, 2 thinned, 3 hidden by the ground."""
    n = len(P['xy'])
    state, lod, grow = np.zeros(n, np.int8), np.zeros(n, np.int64), np.ones(n)
    if not n:
        return state, lod, np.zeros(0), grow
    long_lens = max(1.0, (lens or o['lens_mm'] or 24.0) / 35.0)    # distances are meant for lenses up to 35 mm
    reach = np.minimum(_reach(P['wide'], o) * long_lens, o['most'])
    # how far anything here can count: from the layer where it says so, so that every zone looks at the ground alike
    R = min(float(P['reach_max']) * long_lens, float(o['most'])) if 'reach_max' in P else float(reach.max())
    xyz = np.column_stack([P['xy'], P['z'] + 0.5 * P['top']])
    near = _nearest(xyz, eyes, R)
    state[near > reach] = 1
    share = 1.0 - _smooth((near - o['full'] * reach) / np.maximum(1e-9, (1.0 - o['full']) * reach))
    state[(state == 0) & (P['u'] >= share)] = 2
    if o['terrain'] and (state == 0).any():
        live = state == 0
        g = float(np.clip(R / 150.0, 1.0, 8.0))
        e = 4.0 * g                                             # room around, so that the grid's edge decides nothing
        b = (min(P['xy'][live, 0].min(), eyes[:, 0].min()) - e, min(P['xy'][live, 1].min(), eyes[:, 1].min()) - e,
             max(P['xy'][live, 0].max(), eyes[:, 0].max()) + e, max(P['xy'][live, 1].max(), eyes[:, 1].max()) + e)
        G = ground.grid(b, g)
        # A stride across concatenated paths can eliminate a camera altogether.
        H = _filter3(_viewshed(G, eyes, R, o['margin']), np.fmin)
        j, i, ok = G.index(P['xy'])
        hidden = ok & (P['top'] + o['margin'] < H[j, i])
        state[_check_hidden(P, live & hidden, eyes, ground, R, o['margin'])] = 3
    # the level of detail of the nearest approach: by the height of the thing on the picture, in pixels
    f = (lens or o['lens_mm'] or 24.0) * o['width_px'] / 36.0
    dith = 1.0 + o['dither'] * (2.0 * P['v'] - 1.0)             # the border between two levels is not a line on the ground
    px = P['wide'] * f / np.maximum(near, 1e-3) * dith          # its largest dimension: a tuft is wider than high
    a, b = o['lod_px'] or LOD_PX
    lod = (px < a).astype(np.int64) + (px < b)
    if o['lod_m'] is not None:                                  # the caller's own distances go first
        a, b = [float(v) * long_lens for v in o['lod_m']]
        lod = (near * dith > a).astype(np.int64) + (near * dith > b)
    elif 'far' in P and o['lod_px'] is None:                    # else what the maker of the thing says, where it does
        far = P['far'] * long_lens
        byd = (near * dith > far[:, 0]).astype(np.int64) + (near * dith > far[:, 1])
        lod = np.where(np.isfinite(far[:, 0]), byd, lod)
    lod = np.minimum(lod, P['lods'] - 1)
    if o['swell'] > 1.0:                                        # fewer but larger where it thins: the cover stays
        grow = np.minimum(o['swell'], 1.0 / np.sqrt(np.maximum(share, 1e-6)))
    return state, lod, near, grow


# ------------------------------------------------------------------ the object
def _quat_mul(a, b):
    w1, x1, y1, z1 = a.T
    w2, x2, y2, z2 = b.T
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], 1)


def _turns(h, normal, align, turn, lean, part, fixed=None):
    """The rotation of each thing as a quaternion (w, x, y, z): a turn about its own axis (`part` 0..1 of the
    `turn` degrees allowed; or `fixed`, radians, where that is a number), a small lean, then the axis tipped
    towards the ground's normal by the share `align`."""
    n = len(h)
    yaw = np.radians(turn) * part
    if fixed is not None:
        yaw = np.where(np.isfinite(fixed), fixed, yaw)
    q = np.stack([np.cos(yaw / 2), np.zeros(n), np.zeros(n), np.sin(yaw / 2)], 1)
    tilt, way = np.radians(lean) * _uni(h, 8), 2 * math.pi * _uni(h, 10)
    q = _quat_mul(np.stack([np.cos(tilt / 2), np.sin(tilt / 2) * np.cos(way), np.sin(tilt / 2) * np.sin(way), np.zeros(n)], 1), q)
    up = np.array([0.0, 0.0, 1.0]) * (1.0 - align) + normal * align
    up /= np.linalg.norm(up, axis=1)[:, None]
    axis = np.stack([-up[:, 1], up[:, 0], np.zeros(n)], 1)          # z cross up
    s = np.linalg.norm(axis, axis=1)
    ang = np.arctan2(s, up[:, 2])
    axis = np.where(s[:, None] > 1e-9, axis / np.maximum(s, 1e-9)[:, None], (1.0, 0.0, 0.0))
    q = _quat_mul(np.column_stack([np.cos(ang / 2), axis * np.sin(ang / 2)[:, None]]), q)
    return q, yaw


def _tip(rot, out, tip):
    """Tip things over towards a direction on the map (`out`, radians from +X) by `tip` radians, after all their
    other turns: a tree at an edge leans to the light."""
    q = np.stack([np.cos(tip / 2), -np.sin(out) * np.sin(tip / 2), np.cos(out) * np.sin(tip / 2), np.zeros(len(tip))], 1)
    return _quat_mul(q, rot)


def _attr(me, name, kind, field, values):
    a = me.attributes.new(name, kind, 'POINT')
    a.data.foreach_set(field, np.ascontiguousarray(values).ravel())


def _store(ob, A):
    """Write the points and their numbers into the object's mesh (a new one; the old one goes)."""
    bpy = _bpy()
    old = ob.data
    me = bpy.data.meshes.new(ob.name)
    n = len(A['co'])
    me.vertices.add(n)
    if n:
        me.vertices.foreach_set('co', A['co'].astype(np.float32).ravel())
        _attr(me, 'pick', 'INT', 'value', A['pick'].astype(np.int32))
        _attr(me, 'src', 'INT', 'value', A['src'].astype(np.int32))
        _attr(me, 'lod', 'INT', 'value', A['lod'].astype(np.int32))
        _attr(me, 'scale', 'FLOAT_VECTOR', 'vector', A['scale'].astype(np.float32))
        _attr(me, 'size', 'FLOAT_VECTOR', 'vector', A['size'].astype(np.float32))
        _attr(me, 'rot', 'QUATERNION', 'value', A['rot'].astype(np.float32))
        _attr(me, 'tint', 'FLOAT', 'value', A['tint'].astype(np.float32))
        _attr(me, 'thin', 'FLOAT', 'value', A['thin'].astype(np.float32))
        _attr(me, 'near', 'FLOAT', 'value', A['near'].astype(np.float32))
        _attr(me, 'grow', 'FLOAT', 'value', A['grow'].astype(np.float32))
        _attr(me, 'id', 'INT', 'value', A['id'].astype(np.int32))
        _attr(me, 'show', 'BOOLEAN', 'value', np.asarray(A['show'], bool) if 'show' in A else np.ones(n, bool))
    me.update()
    ob.data = me
    if old is not None and old.users == 0:
        bpy.data.meshes.remove(old)


def _load(ob, everything=False):
    """The arrays of a field object, as _store wrote them: the things it shows, or with `everything` all it holds
    (`show` says which are shown: keep() hides, it deletes nothing)."""
    me = ob.data
    n = len(me.vertices)
    A = dict(co=np.empty(n * 3, np.float32))
    me.vertices.foreach_get('co', A['co'])
    A['co'] = A['co'].reshape(n, 3).astype(np.float64)
    for name, field, w, dt in (('pick', 'value', 1, np.int32), ('src', 'value', 1, np.int32), ('lod', 'value', 1, np.int32),
                               ('scale', 'vector', 3, np.float32), ('rot', 'value', 4, np.float32), ('tint', 'value', 1, np.float32),
                               ('thin', 'value', 1, np.float32), ('near', 'value', 1, np.float32), ('grow', 'value', 1, np.float32),
                               ('id', 'value', 1, np.int32)):
        v = np.empty(n * w, dt)
        if n:
            me.attributes[name].data.foreach_get(field, v)
        A[name] = v.reshape(n, w) if w > 1 else v
    A['size'] = np.empty(n * 3, np.float32)
    if n:
        me.attributes['size'].data.foreach_get('vector', A['size'])
    A['size'] = A['size'].reshape(n, 3)
    A['show'] = np.ones(n, bool)
    if n and 'show' in me.attributes:
        me.attributes['show'].data.foreach_get('value', A['show'])
    if not everything and not A['show'].all():
        A = {k: v[A['show']] for k, v in A.items()}
    return A


def _as_stored(A):
    """The arrays with the numbers a file holds (32 bits), so that keep() decides the same before saving and after."""
    return {k: (v.astype(np.float32).astype(np.float64) if v.dtype.kind == 'f' else v) for k, v in A.items()}


def _nodes(ob, flat, collection):
    """The Geometry Nodes modifier: every point becomes an instance of the object (or the group of objects) that
    its `pick` names, turned by `rot` and sized by `scale`."""
    bpy = _bpy()
    ng = bpy.data.node_groups.new(ob.name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')
    join = ng.nodes.new('GeometryNodeJoinGeometry')
    def one(o, space):
        nd = ng.nodes.new('GeometryNodeObjectInfo')
        nd.inputs['Object'].default_value = o
        nd.inputs['As Instance'].default_value = True
        nd.transform_space = space
        return nd.outputs['Geometry']
    for n, objs in reversed(list(enumerate(flat))):         # the join numbers its inputs from the last link to the first
        if len(objs) == 1:
            out = one(objs[0], 'ORIGINAL')                  # the object's own data, wherever the object stands
        else:                                               # a thing of several objects: as they stand to each other, placed as
            parts = ng.nodes.new('GeometryNodeJoinGeometry')    # one (not a collection: that would drop a hidden object)
            for o in objs:
                ng.links.new(one(o, 'RELATIVE'), parts.inputs[0])
            name = ng.nodes.new('GeometryNodeSetGeometryName')
            name.inputs['Name'].default_value = '%s_src%03d' % (ob.name, n)
            whole = ng.nodes.new('GeometryNodeGeometryToInstance')
            ng.links.new(parts.outputs[0], name.inputs['Geometry'])
            ng.links.new(name.outputs[0], whole.inputs[0])
            out = whole.outputs[0]
        ng.links.new(out, join.inputs[0])
    io = ng.nodes.new('GeometryNodeInstanceOnPoints')
    io.inputs['Pick Instance'].default_value = True

    def named(name, kind):
        nd = ng.nodes.new('GeometryNodeInputNamedAttribute')
        nd.data_type = kind
        nd.inputs['Name'].default_value = name
        return nd.outputs['Attribute']
    ng.links.new(gi.outputs[0], io.inputs['Points'])
    ng.links.new(join.outputs[0], io.inputs['Instance'])
    ng.links.new(named('show', 'BOOLEAN'), io.inputs['Selection'])     # what keep() hid stays a point and is not placed
    ng.links.new(named('pick', 'INT'), io.inputs['Instance Index'])
    ng.links.new(named('rot', 'QUATERNION'), io.inputs['Rotation'])
    ng.links.new(named('scale', 'FLOAT_VECTOR'), io.inputs['Scale'])
    ng.links.new(io.outputs['Instances'], go.inputs[0])
    for m in [m for m in ob.modifiers if m.type == 'NODES' and m.name == 'scatter']:
        ob.modifiers.remove(m)
    ob.modifiers.new('scatter', 'NODES').node_group = ng


def _counts(geo):
    """How often each reference of an instancing geometry is used: [(reference, count), ...]."""
    pc = geo.instances_pointcloud()
    n = len(pc.points) if pc is not None else 0
    if not n:
        return []
    ri = np.empty(n, np.int32)
    pc.attributes['.reference_index'].data.foreach_get('value', ri)
    refs = geo.instance_references()
    counts = np.bincount(ri, minlength=len(refs))
    return [(ref, int(counts[k])) for k, ref in enumerate(refs)]


def _shown(ref, held):
    """The triangles one instance of a reference shows and the objects behind it, whatever the reference is: an
    object, a collection, or a geometry (a mesh of its own, further instances). `held` collects every mesh once."""
    if hasattr(ref, 'all_objects'):
        objs = list(ref.all_objects)
    elif hasattr(ref, 'matrix_world'):
        objs = [ref]
    else:
        tris, objs = _mesh_tris(getattr(ref, 'mesh', None)), []
        if tris:
            held['geometry ' + (getattr(ref, 'name', '') or str(len(held)))] = tris
        for r, c in _counts(ref):
            t, o = _shown(r, held)
            tris, objs = tris + c * t, objs + o
        return tris, objs
    held.update({o.data.name: _tris(o) for o in objs if getattr(o, 'data', None) is not None})
    return sum(_tris(o) for o in objs), objs


def _measure(ob, dg):
    """(instances, triangles in the picture, {source: its instances}, the source objects, {mesh: triangles held once})
    of one instancing object, from the geometry Blender evaluates for it."""
    per, tris, used, held, n = {}, 0, [], {}, 0
    for k, (ref, c) in enumerate(_counts(ob.evaluated_get(dg).evaluated_geometry())):
        if not c:
            continue
        t, objs = _shown(ref, held)
        name = getattr(ref, 'name', '') or 'geometry %d' % k
        per[name] = per.get(name, 0) + c
        n, tris, used = n + c, tris + c * t, used + objs
    return n, tris, per, used, held


def measure(fields):
    """What Blender itself makes of the fields, from their evaluated geometry: per field the instances, the
    triangles in the picture, and per source object the number of its instances; and the totals. This is the
    count report() is checked against, and it holds for any object that instances, whoever made it."""
    bpy = _bpy()
    fields = fields if isinstance(fields, (list, tuple)) else [fields]
    dg = bpy.context.evaluated_depsgraph_get()
    out = dict(fields={}, instances=0, triangles=0)
    for ob in fields:
        n, tris, per = _measure(ob, dg)[:3]
        out['fields'][ob.name] = dict(instances=n, triangles=tris, by_source=per)
        out['instances'] += n
        out['triangles'] += tris
    return out


def _verify(ob, flat, pick):
    """After building: does Blender place the source each `pick` names? (The order of a join's inputs is not
    written down anywhere; this catches a Blender that numbers them differently.)"""
    bpy = _bpy()
    if not len(pick):
        return
    # Update first. A newly linked field can be missing from the view layer until evaluation.
    dg = bpy.context.evaluated_depsgraph_get()
    if ob.name not in bpy.context.view_layer.objects:
        return
    geo = ob.evaluated_get(dg).evaluated_geometry()
    pc = geo.instances_pointcloud()
    if pc is None or len(pc.points) != len(pick):
        raise RuntimeError('scatter.field(%s): expected one instance per point' % ob.name)
    # Equal source counts cannot detect a permutation. Instance on Points preserves point order here.
    wanted = [(True, parts[0].name) if len(parts) == 1 else (False, '%s_src%03d' % (ob.name, k))
              for k, parts in enumerate(flat)]
    got = [(hasattr(ref, 'matrix_world'), getattr(ref, 'name', '')) for ref in geo.instance_references()]
    ids = {key: i for i, key in enumerate(wanted)}
    src = np.array([ids[key] for key in wanted], np.int32)
    ref = np.array([ids.get(key, -1) for key in got], np.int32)
    ri = np.empty(len(pick), np.int32)
    pc.attributes['.reference_index'].data.foreach_get('value', ri)
    wrong = src[pick] != ref[ri]
    if wrong.any():
        i = int(wrong.argmax())
        raise RuntimeError('scatter.field(%s): point %d expected %s, got %s'
                           % (ob.name, i, wanted[pick[i]][1], got[ri[i]][1]))


def _info(ob):
    return json.loads(ob['scatter']) if 'scatter' in ob.keys() else None


def _sources_of(info):
    """Per individual of a field: height, width, number of levels, where its picks start, lod_m."""
    S = info['sources']
    top = np.array([s['height'] for s in S])
    width = np.array([2 * s['radius'] for s in S])
    lods = np.array([len(s['lods']) for s in S])
    first = np.concatenate([[0], np.cumsum(lods)[:-1]])
    far = np.array([(list(s['lod_m']) + [np.inf, np.inf])[:2] if s.get('lod_m') else [np.inf, np.inf] for s in S], np.float64)
    return top, width, lods, first, far


def _apply_keep(A, info, eyes, lens, ground, o):
    """Run _keep on all the things of a field and mark what is kept (`show`); nothing is taken out, so that another
    path can decide again. Returns (A, state, count per state)."""
    top, width, lods, first, far = _sources_of(info)
    made = np.asarray(A['size'], np.float64)                    # the size before any keep made it swell
    s = made[:, 2]
    height = top[A['src']] * s
    diameter = width[A['src']] * made[:, 0]
    P = dict(xy=A['co'][:, :2], z=A['co'][:, 2], top=height, width=diameter, wide=np.maximum(height, diameter),
             u=A['thin'].astype(np.float64),
             v=(A['id'].astype(np.int64) % 9973) / 9973.0, lods=lods[A['src']], far=far[A['src']] * s[:, None],
             reach_max=_reach(np.array([max(top.max(), width.max()) * info['size'][1] * 1.06]), o)[0])
    state, lod, near, grow = _keep(P, eyes, lens, ground, o)
    B = dict(A)
    B['show'] = state == 0
    B['lod'], B['near'] = lod, near
    B['pick'] = first[B['src']] + B['lod']
    grow = grow.astype(np.float32).astype(np.float64)           # as the file will hold it
    B['scale'], B['grow'] = made * grow[:, None], grow
    return B, state, [int((state == v).sum()) for v in range(4)]


def _zone_box(zone, env):
    """The box a zone lies in, where the zone says so: shapes, or a stretch of a course with a width."""
    k = zone.kw
    if zone.op == 'inside':
        b = np.array([_shape_box(s) for s in k['shapes']])
        return (b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max())
    if zone.op == 'along' and k['d0'] is not None and k['d1'] is not None:
        line = _centre_line(_course(k['course'], env), k['s0'], k['s1'])
        w = max(abs(k['d0']), abs(k['d1'])) + 2.0
        return (line[:, 0].min() - w, line[:, 1].min() - w, line[:, 0].max() + w, line[:, 1].max() + w)
    return None


def field(name, sources, on, density, spacing=None, zone=None, seed=0, layer=None, path=None, bounds=None, align=0.3,
          size=(0.8, 1.25), turn=360.0, lean=3.0, tint=0.5, sink=0.0, oversample=2.0, mix=True, collection=None,
          hide=True, course=None, layers=None, cull=False, land=True, **keeping):
    """One instancing object: `sources` placed on the ground `on` where `density` says.

    name        the object's name; start it with your package id.
    sources     what is placed. One entry per kind: an individual, a list of individuals (the more the better: eight
                or more of each kind that is seen large), or (those, weight) or (those, weight, spacing_m), or a dict
                {'spruce': [...], 'birch': [...]}. An individual is an answer of trees.make / under.make, a single
                object, or scatter.source(near, middle, far) for objects of your own or of the library.
    on          the ground: mesh objects, a course, a function, a scatter.Ground. Give every builder the same one.
    density     things per square metre: a number, or a number times rules (see slope, band, noise, away, gather ...).
    spacing     nominal metres between centres. The minimum for a pair is their mean spacing after size variation,
                before swell. A kind's own spacing in `sources` goes first. Use size=(1, 1) for a fixed minimum.
    zone        the part of the ground this call fills: inside(...), along(...), a box, a circle, a polygon. Fields
                of the same `layer` in zones that touch are two parts of one whole: nothing twice, no seam.
    layer       the name the cover has for everyone who grows a part of it (default: `name`); with `seed` it decides
                where every thing stands.
    path, cull  a region is built before its shots have their cameras, so a field is made whole and shows everything;
                scatter.keep(scatter.fields(), cameras, on=ground) at the shot's setup hides what the shot never sees.
                With path= and cull=True that is done at once for this path (its options reach, full, lod_px, swell,
                picture ... can be given too): the field still holds everything, and keep() or check() decide again.
    land        on a course (the ground is one, course= names one, or the ground's objects carry ob["part"]) nothing
                grows on the road or in standing water: only on the kinds of scatter.LAND (or the names given
                here), and not in water deeper than 5 mm. land=False: everywhere.
    align       0..1: how far a thing's axis follows the ground's normal (trees 0, ferns .5, grass and stones 1).
    size        (least, most) factor on the size; turn: degrees a thing may be turned; lean: degrees it may lean.
    tint        0..1: how much of each thing's `tint` number (0..1, for scatter.tint and for shaders) comes from slow
                patches of ground rather than from the thing alone.
    sink        metres every thing is set into the ground (root flares, stones), times its size.
    mix         individuals, turns and sizes are dealt out so that two things alike in all three stand far apart
                (see repeats()); off: each by its own random number.
    Returns the object. Its points carry `pick`, `scale`, `rot`, `tint`, `lod`, `near`; scatter.points(ob) reads them."""
    bpy = _bpy()
    t0 = time.time()
    _show_again()
    ground = on if isinstance(on, Ground) else Ground(on, bounds)
    kinds = _kinds(sources)
    ob = bpy.data.objects.get(name)
    if ob is not None and (ob.type != 'MESH' or 'scatter' not in ob.keys() or _info(ob).get('layer') != (layer or name)):
        raise ValueError('scatter.field: name already in use: ' + name)
    L = Layer(layer or name, density, kinds, spacing=spacing, seed=seed, oversample=oversample, size=size, mix=mix,
              course=course, layers=layers)
    zone = None if zone is None else (zone if isinstance(zone, Rule) else inside(zone))
    box = bounds or ground.bounds
    zb = None if zone is None else _zone_box(zone, dict(course=course))
    if zb is not None:
        box = zb if box is None else (max(box[0], zb[0]), max(box[1], zb[1]), min(box[2], zb[2]), min(box[3], zb[3]))
    if box is None:
        raise ValueError('scatter.field(%s): this ground has no edge; give bounds=(x0, y0, x1, y1) or a zone with one' % name)
    o = _keeping(keeping)
    eyes = lens = None
    if path is not None and cull:
        eyes, lens = _eyes(path, ground, o['eye'], o['step'])
    elif path is not None or keeping:
        print('SCATTER %s: made whole (a region is built before its shots have their cameras): call scatter.keep(fields, '
              'cameras, on=ground) at the shot\'s setup, or give cull=True' % name, flush=True)
    stats = {}
    P = L.points(ground, box, zone=zone, stats=stats)          # the whole field: nothing is left out for a path
    if land:
        off = _off_land(P['xy'], P['z'], ground, course, LAND if land is True else tuple(land))
        if off is not None and off.any():
            n0 = len(off)
            P = {k_: (v[~off] if isinstance(v, np.ndarray) and len(v) == n0 else v) for k_, v in P.items()}
            stats['off_land'] = int(off.sum())
            print('SCATTER %s: %d of %d things would stand on the road or in the water of the course and are left out '
                  '(land=False grows them)' % (name, int(off.sum()), n0), flush=True)
    ind = L.individual(P)
    start = np.concatenate([[0], np.cumsum([len(k['of']) for k in kinds])[:-1]])
    src = start[P['kind']] + ind
    S = [i for k in kinds for i in k['of']]
    info = dict(layer=L.key, seed=seed, kinds=[dict(name=k['name'], weight=k['weight'], spacing=k['spacing'], foot=f, count=len(k['of']))
                                              for k, f in zip(kinds, L._foot())],
                sources=[dict(name=i['name'], height=i['height'], radius=i['radius'], tris=i['tris'], lod_m=i['lod_m'],
                              lods=[[ob_.name for ob_ in l] for l in i['lods']]) for i in S],
                cell=L.cell, size=list(L.size), made=int(len(src)), culled=False,
                ground=[g.name for g in ground.objs] or None)
    info.update(stats)
    h = P['h']
    rot, _ = _turns(h, P['normal'], float(align), float(turn), float(lean), P['turn'], P.get('yaw'))
    if 'tip' in P and np.any(P['tip'] > 0):
        rot = _tip(rot, P['out'], P['tip'])
    sz = P['size']
    tall = sz * (0.94 + 0.12 * _uni(h, 11))                         # a little taller or squatter, each on its own
    patch = _fbm(P['xy'], 35.0, _key('tint', seed))
    lods = np.array([len(i['lods']) for i in S])
    first = np.concatenate([[0], np.cumsum(lods)[:-1]])
    A = dict(co=np.column_stack([P['xy'], P['z'] - sink * sz]), src=src, lod=np.zeros(len(src), np.int64), pick=first[src] if len(src) else src,
             scale=np.column_stack([sz, sz, tall]), rot=rot, tint=np.clip(tint * patch + (1.0 - tint) * _uni(h, 12), 0.0, 1.0),
             thin=_uni(h, 9), near=np.zeros(len(src)), grow=np.ones(len(src)), id=(h & np.uint64(0x7FFFFFFF)).astype(np.int64),
             show=np.ones(len(src), bool))
    A['size'] = A['scale']
    A = _as_stored(A)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        (collection or bpy.context.scene.collection).objects.link(ob)
    counts = None
    if eyes is not None:
        A, state, counts = _apply_keep(A, info, eyes, lens, ground, o)
        info.update(culled=True, kept=counts[0], beyond=counts[1], thinned=counts[2], hidden=counts[3],
                    kept_for=_path_mark(eyes, lens), keeping=_plain(keeping))
        if o['picture']:
            picture(o['picture'], [(P['xy'], state, A['lod'][state == 0], np.array([i['radius'] for i in S])[src])], eyes, ground,
                    scale=o['scale'])
    _store(ob, A)
    flat = [l for i in S for l in i['lods']]
    _nodes(ob, flat, collection)
    _verify(ob, flat, A['pick'][A['show']])
    if hide:                                                # what stands in a scene would be in the picture itself
        hid = _HID.setdefault((_uid(ob), ob.name), [])
        for l in flat:
            for src_ob in l:
                if src_ob.users_scene:
                    who = (_uid(src_ob), src_ob.name)       # as it was before the first field hid it
                    was = next((row[2:] for rows in _HID.values() for row in rows if row[0] == who[0]),
                               (bool(src_ob.hide_render), bool(src_ob.hide_viewport)))
                    hid.append(who + tuple(was))
                    src_ob.hide_render = src_ob.hide_viewport = True
    info['seconds'] = round(time.time() - t0, 2)
    ob['scatter'] = json.dumps(info)
    L.owner = ob
    _FIELDS[ob.name] = (L, ground)
    return ob


def keep(fields, path, on=None, **keeping):
    """Drop from fields what the path never sees, thin what is far, and give every thing the level of detail of its
    nearest approach. Call it once, with every camera path of the scene (a list is the union): it can only take
    away, so a second call with another path does not bring back what the first one dropped.

    fields    field objects (one or a list; scatter.fields() gives all of the scene). An object that instances and is
              not a field of this module (a cover of under.cover, a builder's own node tree over a cloud of points)
              is taken too: what is beyond its reach or hidden by the ground goes; it is not thinned and its levels
              stay as its maker chose them
    path      a camera with its motion (every frame of the scene's range and of its keys, and where the shutter opens
              and closes), a course (its centre line), an array of positions (x, y, z), or a list. A path without a
              place is refused. Call it at the shot's setup, when the camera has its final motion
    on        the ground, for fields that were made in another session or by another module (else the one they
              were made on, or the ground objects a field names)
    reach     a thing counts up to reach times its largest dimension (40: a 0.4 m tuft for 16 m, a 15 m tree for
              600 m), but at least `least` (12 m) and at most `most` (1000 m) metres from the path
    full      up to this share of the reach everything is kept; beyond it the share kept falls smoothly to none
    swell     what is kept where it thins is made larger, up to this factor, so that the cover holds (1 = off)
    lod_m     the metres from which the second and the last level of detail are good enough, for everything in
              these fields: (6, 20) for low plants. Not given: a thing that brings its own distances (a tree of
              trees.make: `reach_m`; source(..., lod_m=)) gets those, times its size; everything else goes by
    lod_px    its size on the picture at its nearest approach: larger than lod_px[0] pixels the first level,
              larger than lod_px[1] the second, else the last (170 and 50: a 0.4 m tuft to 6 m and to 20 m),
              counted for a frame `width_px` wide and the camera's longest lens (or lens_mm, else 24). Given, it
              goes before the things' own distances. The borders between levels are dithered: no line on the ground.
    terrain   estimate obstruction from the ground (margin in metres). Disable for bridges or fine gaps in ridges.
    eye       metres above the ground, for a path that is a course; step: metres between the eyes tried
    picture   a PNG to write (field builds all points for this). The ground from above with what is kept (green, teal, blue by level of detail) and
              what is dropped (grey beyond reach, orange thinned, red hidden by the ground), the path in white
    A level of detail never changes during the shot and nothing appears or goes, so nothing can pop. Returns the
    counts."""
    bpy = _bpy()
    _show_again()
    t0 = time.time()
    o = _keeping(keeping)
    fields = fields if isinstance(fields, (list, tuple)) else [fields]
    res, shown, eyes, lens, mark = {}, [], None, None, None
    supplied = Ground(on) if on is not None else None
    for ob in fields:
        t1 = time.time()
        info = _info(ob)
        cached = _FIELDS.get(ob.name)
        ground = (supplied or (cached[1] if cached and _current(cached[0], ob.name) else None)
                  or _ground_of(info if info is not None else json.loads(ob.get('scatter_keep', '{}'))))
        if ground is None:
            raise ValueError('scatter.keep: %s was made in another session%s; say what it stands on (on=ground)'
                             % (ob.name, '' if info is not None else ' or by another module'))
        if eyes is None:                                    # the path is sampled once, before any field changes
            eyes, lens = _eyes(path, ground, o['eye'], o['step'])
            mark = _path_mark(eyes, lens)
        if info is None:                                    # a cover of under.cover, a builder's own instancing object
            res[ob.name] = _keep_foreign(ob, eyes, lens, ground, o, mark, _plain(keeping))
            continue
        A = _load(ob, everything=True)
        B, state, counts = _apply_keep(A, info, eyes, lens, ground, o)
        _store(ob, B)
        _show_only(ob)
        info.update(culled=True, kept=counts[0], beyond=counts[1], thinned=counts[2], hidden=counts[3], kept_for=mark,
                    keeping=_plain(keeping), seconds=round(info.get('seconds', 0) + time.time() - t1, 2))
        ob['scatter'] = json.dumps(info)
        res[ob.name] = dict(kept=counts[0], beyond=counts[1], thinned=counts[2], hidden=counts[3])
        if o['picture']:
            shown.append((A['co'][:, :2], state, B['lod'][state == 0], np.array([s['radius'] for s in info['sources']])[A['src']]))
    if o['picture'] and shown:
        picture(o['picture'], shown, eyes, ground, scale=o['scale'])
    res['seconds'] = round(time.time() - t0, 2)
    return res


def _show_only(ob):
    """A field of an earlier file places every point it holds: its node tree gets the selection by `show`."""
    for m in ob.modifiers:
        if m.type == 'NODES' and m.name == 'scatter' and m.node_group is not None:
            ng = m.node_group
            for nd in list(ng.nodes):
                if nd.bl_idname == 'GeometryNodeInstanceOnPoints' and not nd.inputs['Selection'].is_linked:
                    at = ng.nodes.new('GeometryNodeInputNamedAttribute')
                    at.data_type = 'BOOLEAN'
                    at.inputs['Name'].default_value = 'show'
                    ng.links.new(at.outputs['Attribute'], nd.inputs['Selection'])


def _plain(keeping):
    """The options a caller gave to keep(), as a file can hold them (check() uses them again)."""
    return {k: (list(v) if isinstance(v, (tuple, list)) else v) for k, v in keeping.items()
            if k != 'picture' and isinstance(v, (int, float, bool, str, tuple, list, type(None)))}


def _path_mark(eyes, lens):
    """A short name for a path as keep() saw it: its places to the centimetre and its lens."""
    import hashlib
    h = hashlib.sha1(np.round(np.asarray(eyes, np.float64), 2).astype(np.float32).tobytes())
    h.update(('%.2f' % (lens or 0.0)).encode())
    return h.hexdigest()[:16]


def _ground_of(info):
    """The ground a field says it was made on, where that was objects that are still in the file."""
    names = (info or {}).get('ground') or []
    objs = [_bpy().data.objects.get(n) for n in names]
    return Ground(objs) if objs and all(g is not None for g in objs) else None


def fields(scene=None):
    """Every field of the scene (and every cloud of points of another module that keep() has taken)."""
    _show_again()
    sc = scene or _bpy().context.scene
    return [ob for ob in sc.objects if 'scatter' in ob.keys() or 'scatter_keep' in ob.keys()]


def check(path, of=None, on=None, again=True):
    """The guard for a shot's lock: were the fields culled for this path as it is now? A camera that was moved, keyed
    further or given another lens after keep() ran would film ground that was cleared for another shot.

    path    the cameras of the shot (as keep takes them)
    of      the fields (default: scatter.fields())
    on      the ground, where a field does not know its own any more
    again   True: keep() runs again for every field that is out of date, with the options it was kept with, and for
            every field that was never culled; False: only say so
    Returns the names of the fields that were out of date (an empty list: all is as the lock expects)."""
    obs = fields() if of is None else (list(of) if isinstance(of, (list, tuple)) else [of])
    if not obs:
        return []
    o = _keeping({})
    eyes, lens = _eyes(path, Ground(on) if on is not None else None, o['eye'], o['step'])
    mark = _path_mark(eyes, lens)
    stale = {}
    for ob in obs:
        info = _info(ob) or json.loads(ob.get('scatter_keep', '{}'))
        if info.get('kept_for') != mark:
            stale.setdefault(json.dumps(info.get('keeping') or {}, sort_keys=True), []).append(ob)
    names = [ob.name for group in stale.values() for ob in group]
    for options, group in stale.items():
        if again:
            keep(group, path, on=on, **json.loads(options))
    if names:
        print('SCATTER check: %d of %d fields were not culled for this path (%s%s): %s' % (
            len(names), len(obs), ', '.join(names[:6]), ' ...' if len(names) > 6 else '',
            'keep() has run again' if again else 'call scatter.keep(fields, path) before the shot is locked'), flush=True)
    return names


LAND = ('grass', 'forest', 'dirt', 'mud', 'sand')    # the kinds of a course's ground that plants stand on (as flora/under.py)
WATER_M = 0.005                                      # standing water deeper than this: nothing grows in it


def _off_land(xy, z, ground, course, land=LAND):
    """Which points lie on a course's road or in its standing water (one ground: the course says what the ground
    is). None where no course and no part of one is known."""
    off = None
    C = course if course is not None else ground.course
    if C is not None and hasattr(C, 'kind') and hasattr(C, 'kinds'):
        idx = np.asarray(C.kind(xy)).reshape(-1).astype(np.int64)
        names = list(C.kinds)
        ok = np.array([n in land for n in names], bool)
        off = ~ok[np.clip(idx, 0, len(names) - 1)]
        if hasattr(C, 'water'):
            off |= np.asarray(C.water(xy), np.float64).reshape(-1) > WATER_M
    paved = [g for g in ground.objs if g.get('part') in ('road', 'water')]
    if paved and len(paved) < len(ground.objs) and len(xy):
        zr, _, hit = Ground(paved).sample(xy)
        on_road = hit & (np.abs(zr - z) < 0.05)
        off = on_road if off is None else (off | on_road)
    return off


def points(field, whole=False):
    """The things of a field as arrays: co (n, 3), src (which individual), lod, scale (n, 3: as shown), size (as
    made, before keep let it swell by `grow`), rot (n, 4: w x y z), tint, near (metres to the path at the nearest; 0
    before keep), and `names` of the individuals. whole=True: also the things keep() has hidden (`show` says which)."""
    A = _load(field, everything=whole)
    A['names'] = [s['name'] for s in _info(field)['sources']]
    return A


# ------------------------------------------------------------------ one forest for several builders
class Plan:
    """The layers of one place, shared: see plan()."""

    def __init__(self, spec, course=None):
        if isinstance(spec, str):
            with open(spec) as f:
                spec = json.load(f)
        self.spec, self.seed, self.course = spec, int(spec.get('seed', 0)), course if course is not None else spec.get('course')
        self.budget = dict(spec.get('budget') or {})
        self.layers = {}
        for name, l in spec['layers'].items():
            kinds = [dict(name=k['name'], weight=float(k.get('weight', 1.0)), spacing=k.get('spacing'), foot=k.get('foot'),
                          where=k.get('where'), of=[]) for k in l.get('kinds', [dict(name=name)])]
            self.layers[name] = dict(l, kinds=kinds, density=float(l.get('per_m2', 1.0)) * _rule(l.get('rule', 1.0)))

    def field(self, name, layer, sources, on, zone=None, path=None, **more):
        """Grow the part of `layer` that lies in `zone`. sources: {kind name: individuals} for a layer with named
        kinds, else as scatter.field takes them. Other arguments as scatter.field (align, lean, sink, tint, and the
        options of keep)."""
        l = self.layers[layer]
        if isinstance(sources, dict) and 'lods' not in sources:
            missing = [k['name'] for k in l['kinds'] if k['name'] not in sources]
            if missing:
                raise ValueError('scatter: layer %s needs individuals for %s' % (layer, ', '.join(missing)))
            src = [dict(k, of=sources[k['name']]) for k in l['kinds']]
        else:
            src = sources if len(l['kinds']) > 1 else [dict(l['kinds'][0], of=sources)]
        for a in ('align', 'size', 'turn', 'lean', 'tint', 'sink', 'oversample', 'mix', 'spacing'):
            if a in l and a not in more:
                more[a] = l[a]
        if 'size' in more:
            more['size'] = tuple(more['size'])
        return field(name, src, on, l['density'], zone=zone, seed=self.seed, layer=layer, path=path, course=self.course,
                     layers=self._layers(), **more)

    def report(self, fields=None, **more):
        """scatter.report against this plan's budget ({'gpu_gb': ..., 'instances': ...}): one account for all builders."""
        return report(fields, **dict({k: v for k, v in self.budget.items() if k in ('gpu_gb', 'instances', 'card_gb', 'share')}, **more))

    def _layers(self):
        """The layers as Layer objects, for rules that name another layer (away('rocks'), gather('wood'))."""
        if not hasattr(self, '_made'):
            self._made = {}
            for name, l in self.layers.items():
                self._made[name] = Layer(name, l['density'], [dict(k) for k in l['kinds']], spacing=l.get('spacing'), seed=self.seed,
                                         oversample=l.get('oversample', 2.0), size=tuple(l.get('size', (0.8, 1.25))),
                                         mix=l.get('mix', True), course=self.course, layers=self._made)
        return self._made

    def save(self, path):
        """Write the plan as json: the shared file every builder reads."""
        out = dict(self.spec, layers={})
        for name, l in self.spec['layers'].items():
            out['layers'][name] = dict(l)
            if 'rule' in l:
                out['layers'][name]['rule'] = _rule(l['rule']).spec()
            for k in out['layers'][name].get('kinds', []):
                if k.get('where') is not None:
                    k['where'] = _rule(k['where']).spec()
        if not isinstance(out.get('course'), (str, type(None))):
            del out['course']
        with open(path, 'w') as f:
            json.dump(out, f, indent=1)


def plan(spec, course=None):
    """One description of the nature of a place for every builder. The lead puts it in base.py or a Python helper.
    Use JSON files only where they are supplied separately. A scene's handover skips loose data files.

        NATURE = scatter.plan({'seed': 7, 'budget': {'gpu_gb': 20, 'instances': 3e6}, 'layers': {
            'wood':  {'per_m2': .07, 'spacing': 3.2, 'align': 0, 'rule': scatter.slope(28, 40) * scatter.band(None, [(8, 1e9, 1)]),
                      'kinds': [{'name': 'spruce', 'weight': 5}, {'name': 'birch', 'weight': 2, 'spacing': 2.2}]},
            'ferns': {'per_m2': .9, 'align': .5, 'rule': scatter.gather('wood', 3.0)}}}, course=C)
        NATURE.field('B_wood', 'wood', {'spruce': spruces, 'birch': birches}, ground, zone=scatter.along(C, 250, 500), path=cam)

    spec: a dict or the name of a json file. Rules inside may name the plan's own course with None and other layers
    by their names. NATURE.report() is scatter.report() against the plan's budget. Zones that touch share no thing and leave no seam, in whatever order the builders run, as long as
    all of them give the same ground."""
    if isinstance(spec, str) and os.path.basename(os.path.dirname(os.path.abspath(spec))) == 'out':
        raise ValueError('scatter.plan: %s lies in a scene\'s out folder, and a hand-over takes only the Python files from '
                         'there: write the plan as a dict in base.py (NATURE = scatter.plan({...}))' % spec)
    return Plan(spec, course)


# ------------------------------------------------------------------ budgets
def _images_bytes(objs):
    """Bytes of the pictures the materials of these objects use, as a GPU holds them."""
    seen, total = set(), 0
    for o in objs:
        for sl in getattr(o, 'material_slots', []):
            m = sl.material
            if m is None or not m.use_nodes:
                continue
            for nd in m.node_tree.nodes:
                img = getattr(nd, 'image', None)
                if nd.type == 'TEX_IMAGE' and img is not None and img.name not in seen:
                    seen.add(img.name)
                    total += img.size[0] * img.size[1] * 4 * (4 if img.is_float else 1)
    return total


def report(fields=None, card_gb=80.0, share=0.5, instances=2.0e6, say=True, gpu_gb=None):
    """What the fields cost: instances, triangles in the picture, triangles held once, estimated GPU memory, the
    seconds their building took and the seconds they add to the first frame of every farm task. Warnings carry the
    numbers. fields: field objects; default: every field in the file, and with them every other object of the
    scene that instances (the covers of under.cover, a builder's own node tree), counted from what Blender makes
    of it, so that the budget is one whoever placed. The set should stay under `share` of the card (the rest of the
    scene and the frame need room), or under `gpu_gb` where the scene has set that aside, and under `instances` in
    all. Returns a dict: fields (rows), total, warnings."""
    bpy = _bpy()
    others = []
    if fields is None:
        fields = [o for o in bpy.data.objects if 'scatter' in o.keys()]
        others = [o for o in bpy.context.scene.objects if 'scatter' not in o.keys() and any(m.type == 'NODES' for m in o.modifiers)]
    fields = fields if isinstance(fields, (list, tuple)) else [fields]
    used, rows, warn, meshes = {}, [], [], {}
    dg = bpy.context.evaluated_depsgraph_get()
    tot = dict(instances=0, triangles=0, seconds=0.0)
    for ob in fields:
        info = _info(ob)
        pick = _load(ob)['pick']                            # the things it shows
        n = len(pick)
        flat = [(l, t) for s in info['sources'] for l, t in zip(s['lods'], s['tris'])]
        cnt = np.bincount(pick, minlength=len(flat)) if n else np.zeros(len(flat), int)
        # The stored counts predate modifiers. Follow the actual references, even after a rename.
        if ob.name in bpy.context.view_layer.objects and ob.visible_get():
            actual, tris, _, objs, held = _measure(ob, dg)
            meshes.update(held)
            used.update({o.name: o for o in objs})
            if actual != n:
                warn.append('%s: %d points but %d evaluated instances' % (ob.name, n, actual))
        else:
            warn.append('%s: outside the visible view layer, using original source counts' % ob.name)
            tris = int(sum(int(c) * t for c, (l, t) in zip(cnt, flat)))
            for c, (l, t) in zip(cnt, flat):
                if c:
                    for nm in l:
                        used[nm] = bpy.data.objects.get(nm)
        per_lod = [0, 0, 0]
        k = 0
        for s in info['sources']:
            for j in range(len(s['lods'])):
                per_lod[min(j, 2)] += int(cnt[k])
                k += 1
        rows.append(dict(name=ob.name, instances=n, triangles=tris, lods=per_lod, seconds=info.get('seconds', 0.0),
                         culled=bool(info.get('culled')), individuals=len(info['sources'])))
        tot['instances'] += n
        tot['triangles'] += tris
        tot['seconds'] += info.get('seconds', 0.0)
        if info.get('spaced') is not None and info['spaced'] < 0.6 * info.get('grown', 0):
            warn.append('%s: the spacing lets %d of the %d things stand that the density asks for; ask for less (the densest a '
                        'spacing of s metres allows is about 0.6 / s**2 per m2) or give a smaller spacing'
                        % (ob.name, info['spaced'], info['grown']))
        if not info.get('culled') and n > 20000:
            warn.append('%s: %d things, none culled to a camera path and all at the nearest level of detail (%.0f million '
                        'triangles to trace); give field() the path, or call keep()' % (ob.name, n, tris / 1e6))
    for ob in others:                                           # placed by someone else: counted, not judged
        n, tris, per, objs, held = _measure(ob, dg)
        if not n:
            continue
        rows.append(dict(name=ob.name, instances=n, triangles=tris, lods=None, seconds=0.0, culled=True, individuals=len(per)))
        tot['instances'] += n
        tot['triangles'] += tris
        used.update({o.name: o for o in objs})
        meshes.update(held)
    for nm, o in used.items():
        if o is not None and getattr(o, 'data', None) is not None:
            meshes[o.data.name] = _tris(o)
    held = int(sum(meshes.values()))
    pictures = _images_bytes([o for o in used.values() if o is not None])
    gpu = FIXED_GPU_GB + (held * TRI_BYTES + tot['instances'] * INSTANCE_BYTES + pictures) / 1e9
    tot.update(held_triangles=held, meshes=len(meshes), picture_gb=round(pictures / 1e9, 2), gpu_gb=round(gpu, 2),
               host_gb=round((tot['instances'] * INSTANCE_HOST_BYTES + held * 200.0) / 1e9, 2),
               first_frame_s=round(tot['instances'] * INSTANCE_FIRST_FRAME_S, 1), seconds=round(tot['seconds'], 1))
    limit = float(gpu_gb) if gpu_gb is not None else share * card_gb
    if gpu > limit:
        warn.append('the fields need about %.1f GB of GPU memory (%d million triangles held once, %.2f million instances, %.1f GB of '
                    'pictures): more than the %.1f GB set aside for them on the %.0f GB card; fewer or lighter individuals, or a '
                    'shorter reach' % (gpu, held // 1000000, tot['instances'] / 1e6, pictures / 1e9, limit, card_gb))
    if tot['instances'] > instances:
        warn.append('%.2f million instances: the first frame of every farm task waits about %.0f s for them (limit asked: %.1f '
                    'million); thin with distance (keep: reach, full) or use fewer, larger things far away'
                    % (tot['instances'] / 1e6, tot['first_frame_s'], instances / 1e6))
    out = dict(fields=rows, total=tot, warnings=warn)
    out['twins'] = twins([f for f in fields if _info(f) is not None])
    for name, t in out['twins'].items():
        if t['nearest_m'] is not None and t['nearest_m'] < 30.0:
            warn.append('%s: two things of one individual, turned and sized alike, stand %.1f m apart (%d such pairs within %d m): '
                        'more individuals of that kind, or mix=True' % (name, t['nearest_m'], t['pairs'], t['within']))
    if 'compose_warn' in sys.modules:                       # say=False silences the log only
        for w in warn:
            sys.modules['compose_warn'].warn('scatter', w)
    if say:
        for r in rows:
            print('SCATTER %-24s %9d instances  %7.1f M triangles  levels %s  %d individuals  %.1f s%s'
                  % (r['name'], r['instances'], r['triangles'] / 1e6, r['lods'] or '(not a field of scatter)', r['individuals'], r['seconds'],
                     '' if r['culled'] else '  (not culled)'))
        print('SCATTER total: %d instances, %.1f M triangles in the picture, %.1f M held once in %d meshes, about %.1f GB on the GPU '
              '(%.1f GB of it a render holds anyway), %.1f s to build, +%.1f s on a first frame'
              % (tot['instances'], tot['triangles'] / 1e6, held / 1e6, len(meshes), gpu, FIXED_GPU_GB, tot['seconds'], tot['first_frame_s']))
        for name, t in out['twins'].items():
            print('SCATTER %-24s nearest two alike (one individual, turned within 12 degrees, sized within 10 %%): %s; %d such pairs '
                  'within %d m among %d things' % (name, 'none' if t['nearest_m'] is None else '%.1f m apart' % t['nearest_m'], t['pairs'],
                                                   t['within'], t['things']))
        for w in warn:
            print('SCATTER warning: ' + w)
    return out


# ------------------------------------------------------------------ repetition
def _outline(objs, radius, height, w=16, h=32):
    """How much of each cell of a thing's side view it covers (0..1; row 0 is its top): the area of its triangles
    as seen from the side, added up per cell, halved because a solid shows a front and a back. A trunk covers its
    cells, a crown of leaves a part of them. Without the objects: four tenths everywhere."""
    if not objs or any(o is None or getattr(o, 'type', '') != 'MESH' for o in objs):
        return np.full((h, w), 0.4)
    tri = []
    for o in objs:
        me = o.data
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(n, 3).astype(np.float64)
        if len(objs) > 1:                                       # several objects make one thing: each where it stands
            M = np.array(o.matrix_basis)
            co = co @ M[:3, :3].T + M[:3, 3]
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', t)
        tri.append(co[t.reshape(-1, 3)][:, :, (0, 2)])          # (triangles, 3 corners, x and z)
    tri = np.concatenate(tri) if tri else np.zeros((0, 3, 2))
    if not len(tri):
        return np.full((h, w), 0.4)
    lo, hi = tri.reshape(-1, 2).min(0), tri.reshape(-1, 2).max(0)
    span = np.maximum(hi - lo, 1e-9)
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    area = 0.5 * np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    S = np.zeros((h, w))
    for q in ((a + b + c) / 3.0, (4.0 * a + b + c) / 6.0, (a + 4.0 * b + c) / 6.0, (a + b + 4.0 * c) / 6.0):
        i = np.clip(np.floor((q[:, 0] - lo[0]) / span[0] * w), 0, w - 1).astype(np.int64)
        j = np.clip(np.floor((q[:, 1] - lo[1]) / span[1] * h), 0, h - 1).astype(np.int64)
        np.add.at(S, (j, i), 0.25 * area)                       # four points per triangle: a large one spreads
    cell = (span[0] / w) * (span[1] / h)
    return np.minimum(1.0, S / (2.0 * cell))[::-1].copy()


def repeats(fields, camera=None, frames=None, poses=None, width_px=1920, min_px=60.0, size_tol=0.10, turn_deg=12.0, side_deg=15.0,
            aspect=9.0 / 16.0, large=0.2):
    """How often the same individual shows twice in one frame at the same size and turn.

    fields     field objects
    camera     the camera; frames: the frames to judge (default: five along the shot); or poses: a list of
               (position, forward, lens_mm) for a 36 mm sensor
    Counted are things inside the frame whose height on the picture is at least `min_px` pixels (of a frame
    `width_px` wide); things behind other things are counted too, so the numbers are upper bounds. Two things are
    twins when they are the same individual at the same level of detail, their heights on the picture differ by
    less than `size_tol`, and their turns as the camera sees them by less than `turn_deg`. Returns a dict: per frame
    (`frames`), per field (`fields`) and as means over the frames: `seen`, `twins` (pairs), `twins_side_by_side`
    (pairs less than `side_deg` degrees apart on the picture), `share` (things that have a twin / things seen), and
    the same for the things taller than `large` of the frame's height (`seen_large`, `twins_large`,
    `large_side_by_side`) and, of those, for the ones an eye can compare (`seen_clear`, `twins_clear`,
    `clear_side_by_side`): the large things of which at least half is in front of everything else placed by these
    fields. That is judged on a coarse picture filled from the nearest thing outwards, each
    thing with the outline of its own first level (a trunk covers, a crown covers in part); what else stands in
    the scene hides nothing here. Among the hundreds of trees of a wood some are twins by chance, most of them
    hidden; keep `clear_side_by_side` near zero, by more individuals of the kind that is seen large (twins fall as
    one over their number)."""
    bpy = _bpy()
    fields = fields if isinstance(fields, (list, tuple)) else [fields]
    if poses is None:
        sc = bpy.context.scene
        camera = camera or sc.camera
        if camera.data.type != 'PERSP':
            raise ValueError('scatter.repeats needs a perspective camera')
        if frames is None:
            frames = np.unique(np.rint(np.linspace(sc.frame_start, sc.frame_end, 5)).astype(int)).tolist()
        f0, sub0 = sc.frame_current, sc.frame_subframe
        poses = []
        try:
            for f in frames:
                sc.frame_set(int(f))
                m = camera.matrix_world
                poses.append((np.array(m.translation), -np.array(m.col[2][:3]), camera.data.lens * 36.0 / camera.data.sensor_width,
                              np.array(m.col[0][:3])))
        finally:
            sc.frame_set(f0, subframe=sub0)
    co, key, top, yaw, owner, rad, which, shapes = [], [], [], [], [], [], [], []
    identities = {}
    for n, ob in enumerate(fields):
        A, info = _load(ob), _info(ob)
        h = np.array([s['height'] for s in info['sources']])
        co.append(A['co'])
        # Pick indices are local. The same source and level in two regions are still twins.
        keys = [identities.setdefault((tuple(parts), level), len(identities))
                for src in info['sources'] for level, parts in enumerate(src['lods'])]
        key.append(np.asarray(keys, np.int64)[A['pick']])
        top.append(h[A['src']] * A['scale'][:, 2])
        rad.append(np.array([s['radius'] for s in info['sources']])[A['src']] * A['scale'][:, 0])
        yaw.append(2.0 * np.arctan2(A['rot'][:, 3], A['rot'][:, 0]))
        owner.append(np.full(len(A['pick']), n))
        which.append(len(shapes) + A['src'])
        shapes += [_outline([bpy.data.objects.get(nm) for nm in s['lods'][0]], s['radius'], s['height']) for s in info['sources']]
    co, key, top, yaw, owner, rad, which = [np.concatenate(v) for v in (co, key, top, yaw, owner, rad, which)]
    out = []
    counted = ('seen', 'twins', 'twins_side_by_side', 'seen_large', 'twins_large', 'large_side_by_side', 'seen_clear', 'twins_clear',
               'clear_side_by_side')
    per = {ob.name: dict({k: 0 for k in counted}, with_twin=0) for ob in fields}
    large_px = large * width_px * aspect
    cw = 480                                                    # the coarse picture: pixels across
    ch, ck = max(2, int(cw * aspect)), cw / float(width_px)
    for pos, fwd, lens, *basis in poses:
        fwd = np.asarray(fwd, np.float64) / np.linalg.norm(fwd)
        v = co + np.column_stack([np.zeros(len(co)), np.zeros(len(co)), 0.5 * top]) - pos
        depth = v @ fwd
        dist = np.linalg.norm(v, axis=1)
        fpx = lens / 36.0 * width_px
        right = basis[0] if basis else np.cross(fwd, (0.0, 0.0, 1.0))
        if np.linalg.norm(right) < 1e-9:
            right = np.array([1., 0., 0.])
        right /= max(1e-9, np.linalg.norm(right))
        upv = np.cross(right, fwd)
        sx, sy = (v @ right) / np.maximum(depth, 1e-6) * fpx, (v @ upv) / np.maximum(depth, 1e-6) * fpx
        px = top * fpx / np.maximum(dist, 1e-6)
        m = (depth > 0.1) & (np.abs(sx) < 0.5 * width_px + 0.5 * px) & (np.abs(sy) < 0.5 * width_px * aspect + 0.5 * px) & (px >= min_px)
        idx = np.nonzero(m)[0]
        cover, front = np.zeros((ch, cw)), np.zeros(len(co))
        for t in idx[np.argsort(dist[idx])]:                    # from the nearest outwards: how much of each is not yet covered
            w = max(0.5, rad[t] * fpx / dist[t] * ck)
            cx, cy = (sx[t] + 0.5 * width_px) * ck, (0.5 * width_px * aspect - sy[t]) * ck
            x0, x1 = int(math.floor(cx - w)), int(math.ceil(cx + w))
            y0, y1 = int(math.floor(cy - 0.5 * px[t] * ck)), int(math.ceil(cy + 0.5 * px[t] * ck))
            xa, xb, ya, yb = max(0, x0), min(cw, x1), max(0, y0), min(ch, y1)
            if xa >= xb or ya >= yb:
                continue
            O = shapes[which[t]]                                # its outline, stretched to where it is on the picture
            cols = np.clip(((np.arange(xa, xb) + 0.5 - x0) / (x1 - x0) * O.shape[1]).astype(np.int64), 0, O.shape[1] - 1)
            rows = np.clip(((np.arange(ya, yb) + 0.5 - y0) / (y1 - y0) * O.shape[0]).astype(np.int64), 0, O.shape[0] - 1)
            op = O[rows][:, cols]
            box, tot = cover[ya:yb, xa:xb], float(op.sum())
            if tot > 0:
                front[t] = float((op * (1.0 - box)).sum()) / tot
                box[:] = 1.0 - (1.0 - box) * (1.0 - op)
        clear = (px >= large_px) & (front >= 0.5)
        seen_turn = yaw[idx] - np.arctan2(v[idx, 1], v[idx, 0])
        order = np.argsort(key[idx], kind='stable')
        idx, seen_turn = idx[order], seen_turn[order]
        k = key[idx]
        fr = dict({k: 0 for k in counted}, seen=int(len(idx)), seen_large=int((px[idx] >= large_px).sum()), seen_clear=int(clear[idx].sum()))
        has = np.zeros(len(idx), bool)
        start = np.concatenate([[0], np.nonzero(np.diff(k))[0] + 1, [len(k)]]) if len(k) else np.zeros(1, int)
        for a, b in zip(start[:-1], start[1:]):
            if b - a < 2:
                continue
            # Only materialize a small block of pairs at a time.
            for i in range(a, b, 384):
                left = slice(i, min(i + 384, b))
                for j in range(i, b, 384):
                    right = slice(j, min(j + 384, b))
                    ratio = np.abs(np.log(px[idx[left], None] / px[idx[right]]))
                    dt = np.abs((seen_turn[left, None] - seen_turn[right] + math.pi) % (2 * math.pi) - math.pi)
                    pair = (ratio < math.log(1.0 + size_tol)) & (dt < math.radians(turn_deg))
                    if i == j:
                        pair = np.triu(pair, 1)
                    if not pair.any():
                        continue
                    l, r = np.nonzero(pair)
                    has[i + l] = has[j + r] = True
                    x, y = idx[i + l], idx[j + r]
                    cosine = (v[x] * v[y]).sum(1) / (dist[x] * dist[y])
                    side = np.degrees(np.arccos(np.clip(cosine, -1., 1.))) < side_deg
                    both = clear[x] & clear[y]
                    big = (px[x] >= large_px) & (px[y] >= large_px)
                    # Count a cross-border pair once overall, and once for each field it affects.
                    for k in [None, *np.union1d(owner[x], owner[y])]:
                        row = fr if k is None else per[fields[k].name]
                        mask = np.ones(len(x), bool) if k is None else (owner[x] == k) | (owner[y] == k)
                        row['twins'] += int(mask.sum())
                        row['twins_side_by_side'] += int((mask & side).sum())
                        row['twins_large'] += int((mask & big).sum())
                        row['large_side_by_side'] += int((mask & big & side).sum())
                        row['twins_clear'] += int((mask & both).sum())
                        row['clear_side_by_side'] += int((mask & both & side).sum())
        for n, ob in enumerate(fields):
            mine = owner[idx] == n
            per[ob.name]['seen'] += int(mine.sum())
            per[ob.name]['seen_large'] += int((px[idx][mine] >= large_px).sum())
            per[ob.name]['seen_clear'] += int(clear[idx][mine].sum())
            per[ob.name]['with_twin'] += int(has[mine].sum())
        fr['share'] = round(float(has.mean()) if len(idx) else 0.0, 4)
        out.append(fr)
    n = max(1, len(out))
    for f in per.values():
        f.update(share=round(f.pop('with_twin') / max(1, f['seen']), 4))
        f.update({k: f[k] / n for k in counted})
    res = {k: sum(f[k] for f in out) / n for k in counted + ('share',)}
    return dict(res, frames=out, fields=per)


# ------------------------------------------------------------------ colour that differs from thing to thing
def tint(materials, hue=0.03, value=0.25, saturation=0.15, attribute='tint'):
    """Let the colour of these materials follow each thing's `tint` number (0..1, slow patches of ground mixed with
    the thing's own): a shift of hue, saturation and brightness in front of the Base Color of every Principled
    node. What is not placed by a field keeps its colour. Costs nothing measurable. Returns the materials."""
    bpy = _bpy()
    materials = materials if isinstance(materials, (list, tuple, set)) else [materials]
    for mat in materials:
        if mat is None or not mat.use_nodes or mat.get('scatter_tint'):
            continue
        nt = mat.node_tree
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_type, at.attribute_name = 'INSTANCER', attribute

        def calc(op, a, b):
            nd = nt.nodes.new('ShaderNodeMath')
            nd.operation = op
            for i, x in enumerate((a, b)):
                if isinstance(x, (int, float)):
                    nd.inputs[i].default_value = x
                else:
                    nt.links.new(x, nd.inputs[i])
            return nd.outputs[0]
        t = calc('MULTIPLY', calc('SUBTRACT', at.outputs['Fac'], 0.5), calc('MULTIPLY', at.outputs['Alpha'], 2.0))   # -1..1; 0 where no field
        for nd in [nd for nd in nt.nodes if nd.type == 'BSDF_PRINCIPLED']:
            sock = nd.inputs['Base Color']
            hsv = nt.nodes.new('ShaderNodeHueSaturation')
            nt.links.new(calc('ADD', calc('MULTIPLY', t, hue), 0.5), hsv.inputs['Hue'])
            nt.links.new(calc('ADD', calc('MULTIPLY', t, saturation), 1.0), hsv.inputs['Saturation'])
            nt.links.new(calc('ADD', calc('MULTIPLY', t, value), 1.0), hsv.inputs['Value'])
            if sock.is_linked:
                nt.links.new(sock.links[0].from_socket, hsv.inputs['Color'])
            else:
                hsv.inputs['Color'].default_value = tuple(sock.default_value)
            nt.links.new(hsv.outputs[0], sock)
        mat['scatter_tint'] = True
    return materials


# ------------------------------------------------------------------ the check picture from above
def _png(path, rgb):
    """Write an 8-bit RGB picture (rows from the top) without any library."""
    h, w, _ = rgb.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgb.reshape(h, w * 3)], 1).tobytes()

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


COLOURS = dict(lod0=(70, 225, 95), lod1=(40, 175, 205), lod2=(85, 115, 240), beyond=(105, 105, 105), thinned=(235, 150, 40),
               hidden=(225, 60, 60), path=(255, 255, 255))


def picture(file, shown, eyes=None, ground=None, scale=None):
    """The check picture from above: what is kept (green, teal, blue: first, second, last level of detail) against
    what is dropped (grey beyond its reach, orange thinned, red hidden by the ground), the path in white, north up.
    shown: field objects (all kept), or what keep() hands over. `scale` in pixels per metre (default: the longer
    side comes to 2400 pixels, at most 8 per metre). Returns (width, height)."""
    items = []
    for s in (shown if isinstance(shown, (list, tuple)) else [shown]):
        if isinstance(s, tuple):
            items.append(s)
        else:
            A, info = _load(s), _info(s)
            items.append((A['co'][:, :2], np.zeros(len(A['src']), np.int8), A['lod'], np.array([i['radius'] for i in info['sources']])[A['src']]))
    pts = [i[0] for i in items if len(i[0])] + ([eyes[:, :2]] if eyes is not None else [])
    if not pts:
        return None
    allp = np.concatenate(pts)
    x0, y0, x1, y1 = allp[:, 0].min() - 5, allp[:, 1].min() - 5, allp[:, 0].max() + 5, allp[:, 1].max() + 5
    s = scale or min(8.0, 2400.0 / max(x1 - x0, y1 - y0))
    W, H = int((x1 - x0) * s) + 1, int((y1 - y0) * s) + 1
    img = np.full((H, W, 3), 38, np.uint8)
    if ground is not None:                                   # the relief as a quiet shading under the dots
        try:
            G = ground.grid((x0, y0, x1, y1), max(2.0, 1.0 / s))
            X, Y = np.meshgrid(x0 + (np.arange(W) + 0.5) / s, y1 - (np.arange(H) + 0.5) / s)
            q = np.stack([X.ravel(), Y.ravel()], 1)
            Z = np.nan_to_num(G.Z, nan=float(np.nanmin(G.Z)) if np.isfinite(G.Z).any() else 0.0)
            shade = (G.at(q + (1.5, 1.5), Z) - G.at(q - (1.5, 1.5), Z)).reshape(H, W)
            on = ((X >= G.x0) & (Y >= G.y0) & (X <= G.x0 + (Z.shape[1] - 1) * G.step) & (Y <= G.y0 + (Z.shape[0] - 1) * G.step))
            img[:] = np.where(on, np.clip(38 + 60 * shade, 12, 80), 24).astype(np.uint8)[:, :, None]
        except Exception as exc:
            print('SCATTER warning: no ground shading in %s: %s' % (file, exc))

    def dots(xy, colour, r):
        px = ((xy[:, 0] - x0) * s).astype(int)
        py = ((y1 - xy[:, 1]) * s).astype(int)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    a, b = np.clip(px + dx, 0, W - 1), np.clip(py + dy, 0, H - 1)
                    img[b, a] = colour
    for xy, state, lod, rad in items:
        r = int(np.clip(np.median(rad) * s if len(rad) else 0, 0, 6))
        for st, name in ((1, 'beyond'), (2, 'thinned'), (3, 'hidden')):
            dots(xy[state == st], COLOURS[name], min(r, 1))
    for xy, state, lod, rad in items:
        r = int(np.clip(np.median(rad) * s if len(rad) else 0, 0, 6))
        kept = xy[state == 0]
        for k in (2, 1, 0):
            dots(kept[lod == k], COLOURS['lod%d' % k], r)
    if eyes is not None:
        dots(eyes[:, :2], COLOURS['path'], 1)
    _png(file, img)
    return W, H


# ------------------------------------------------------------------ the edge of a wood along a way
def _toward(ref, xy, env):
    """Unit vectors (n, 2) from points to the nearest point of a line: a course (its centre line), or points."""
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    if isinstance(ref, np.ndarray) or (isinstance(ref, (list, tuple)) and len(ref) and isinstance(ref[0], (list, tuple, np.ndarray))):
        line = np.asarray(ref, np.float64)
        line = line.reshape(len(line), -1)[:, :2]
        to = np.zeros((len(xy), 2))
        for a in range(0, len(xy), 4000):
            q = xy[a:a + 4000]
            to[a:a + 4000] = line[np.argmin(((q[:, None, :] - line[None, :, :]) ** 2).sum(2), 1)] - q
    else:
        C = _course(ref, env)
        s = np.nan_to_num(np.asarray(C.locate(xy)[0], np.float64).reshape(-1))
        to = _positions(C, s)[:, :2] - xy
    n = np.linalg.norm(to, axis=1)
    return np.where((n > 1e-6)[:, None], to / np.maximum(n, 1e-6)[:, None], (1.0, 0.0))


def edge(course, within, of, inner=None, name='edge', weight=1.0, spacing=None, start=0.0, fade=2.0, jitter=40.0, light_deg=0.0,
         lean_out=3.0):
    """Kinds for the edge of a wood along a way. A tree at an edge is another tree than one inside: it keeps its
    low branches on the open side and leans out (trees.make(kind, light_from=0, crowding=0.3)). The individuals
    `of` stand from `start` to `within` metres from the course's centre line (or from a line of points), each
    turned so that its open side (`light_deg` from its +X) looks at the way, to `jitter` degrees, and leaning out
    over it by about `lean_out` degrees (a tree of 20 m that leans 4 degrees hangs 1.4 m over the way: close woods
    close above a narrow way); `inner`, where given, are the individuals of the same kind beyond `within`.
    Trees that all look one way are told apart by fewer turns than trees turned freely (two steps for 40 degrees
    to each side against twelve): have as many individuals for an edge as for the wood behind it, or more. Returns a list of kinds for the `sources` of
    field(): sources = scatter.edge(C, 9, edge_birches, birches, name='birch', weight=2, spacing=2.2) + [...]."""
    out = [dict(name=name + '_edge', of=of, weight=weight, spacing=spacing, where=band(course, [(start, within, 1)], fade=fade), face=course,
                face_jitter=jitter, light_deg=light_deg, lean_out=lean_out)]
    if inner:
        out.append(dict(name=name, of=inner, weight=weight, spacing=spacing, where=band(course, [(within, 1e9, 1)], fade=fade)))
    return out


# ------------------------------------------------------------------ twins on the ground
def _yaw(rot):
    """The turn about the vertical (radians) of quaternions (w, x, y, z)."""
    w, x, y, z = rot[:, 0], rot[:, 1], rot[:, 2], rot[:, 3]
    return np.arctan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def twins(fields, turn_deg=12.0, size_tol=0.10, within=150.0, least_m=2.0):
    """Twins on the ground, whoever looks from wherever: two things of one individual, turned alike (within
    turn_deg) and as large (within size_tol), less than `within` metres apart. For every field with things at
    least least_m tall: nearest_m (None where there is no such pair), pairs, things, and `kinds`: the nearest
    such pair of each kind. field(mix=True) deals individuals, turns and sizes out so that such pairs stand far
    apart (about the square root of 40 times the number of individuals, in distances between things; a kind
    that looks at a way has fewer turns to deal: a third of that); this says how far they do."""
    fields = fields if isinstance(fields, (list, tuple)) else [fields]
    out = {}
    for ob in fields:
        info = _info(ob)
        if info is None:
            continue
        A = _load(ob)
        if not len(A['src']):
            continue
        tall = _sources_of(info)[0][A['src']] * A['scale'][:, 2]
        m = tall >= least_m
        if m.sum() < 2:
            continue
        xy, src, yaw, sz = A['co'][m, :2], A['src'][m], _yaw(A['rot'][m]), np.asarray(A['size'], np.float64)[m, 0]
        best, pairs = np.inf, 0
        kind_of = np.repeat(np.arange(len(info['kinds'])), [k['count'] for k in info['kinds']])
        by_kind = {}
        for k in np.unique(src):
            g = np.nonzero(src == k)[0]
            if len(g) < 2:
                continue
            i, j = _pairs(xy[g], xy[g], within)
            first = i < j
            i, j = g[i[first]], g[j[first]]
            turned = np.abs((yaw[i] - yaw[j] + np.pi) % (2.0 * np.pi) - np.pi)
            alike = (turned < np.radians(turn_deg)) & (np.abs(np.log(sz[i] / sz[j])) < np.log(1.0 + size_tol))
            if alike.any():
                d = float(np.linalg.norm(xy[i[alike]] - xy[j[alike]], axis=1).min())
                best, pairs = min(best, d), pairs + int(alike.sum())
                name = info['kinds'][int(kind_of[k])]['name']
                by_kind[name] = round(min(by_kind.get(name, np.inf), d), 1)
        out[ob.name] = dict(nearest_m=round(best, 1) if np.isfinite(best) else None, pairs=pairs, things=int(m.sum()), within=float(within),
                            kinds=by_kind)
    return out


# ------------------------------------------------------------------ the far side of a wood
def depth(per_m2, width_m, share=0.99):
    """How many metres of wood close a level sight line. Stems that are `width_m` wide at the eye's height and
    stand `per_m2` to the square metre stop a line after 1 / (per_m2 * width_m) metres in the mean, and `share`
    of all lines within -ln(1 - share) times that: 480 stems a hectare, 0.35 m wide, stop the mean line after
    60 m and 99 of 100 after 275 m. A strip of 100 m lets one line in six through: the daylight between the far
    trunks. Make the wood that deep, or give it a backing()."""
    return -math.log(max(1e-12, 1.0 - share)) / max(1e-12, per_m2 * width_m)


def _eye_width(objs, eye):
    """The metres of a thing that stand in a level line at the eye's height: the width of its mesh there."""
    w = 0.0
    for o in objs:
        if o is None or getattr(o, 'type', '') != 'MESH' or not len(o.data.vertices):
            continue
        n = len(o.data.vertices)
        co = np.empty(n * 3, np.float32)
        o.data.vertices.foreach_get('co', co)
        co = co.reshape(n, 3)
        m = np.abs(co[:, 2] - eye) < 0.75
        if not m.any():                                     # no vertex at that height (a plain shape): all of them
            m = np.ones(n, bool)
        if m.any():                                         # twice the median distance from the middle: a trunk, not its twigs
            r = np.hypot(co[m, 0] - np.median(co[m, 0]), co[m, 1] - np.median(co[m, 1]))
            w = max(w, 2.0 * float(np.median(r)))
    return w


def _beside(m):
    """Cells that have a cell of the mask m to one of their four sides."""
    out = np.zeros_like(m)
    out[1:, :] |= m[:-1, :]
    out[:-1, :] |= m[1:, :]
    out[:, 1:] |= m[:, :-1]
    out[:, :-1] |= m[:, 1:]
    return out


def _backing_material(name, tone):
    """What stands behind the last trunks one can tell apart: dark, upright streaks for stems, torn at the top,
    with holes in the nearer walls so that the farther, darker ones show through."""
    bpy = _bpy()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links

    def math_(op, a, b=None):
        nd = N.new('ShaderNodeMath')
        nd.operation = op
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[k].default_value = float(v)
            else:
                L.new(v, nd.inputs[k])
        return nd.outputs[0]

    def attr(name_):
        nd = N.new('ShaderNodeAttribute')
        nd.attribute_type, nd.attribute_name = 'GEOMETRY', name_
        return nd.outputs['Fac']

    def noise(scale_xyz, detail):
        mp = N.new('ShaderNodeMapping')
        L.new(geo.outputs['Position'], mp.inputs['Vector'])
        mp.inputs['Scale'].default_value = scale_xyz
        nd = N.new('ShaderNodeTexNoise')
        nd.inputs['Scale'].default_value = 1.0
        nd.inputs['Detail'].default_value = detail
        L.new(mp.outputs['Vector'], nd.inputs['Vector'])
        return nd.outputs[0]

    def mix(fac, a, b):
        nd = N.new('ShaderNodeMix')                         # as colours: factor is input 0, A and B are 6 and 7, the result output 2
        nd.data_type = 'RGBA'
        for sock, v in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
            if isinstance(v, tuple):
                sock.default_value = (tuple(v) + (1.0,))[:4]
            elif isinstance(v, (int, float)):
                sock.default_value = float(v)
            else:
                L.new(v, sock)
        return nd.outputs[2]

    geo = N.new('ShaderNodeNewGeometry')
    far, v = attr('back_far'), attr('back_v')
    stems = noise((0.55, 0.55, 0.035), 3.0)                 # streaks about two metres apart that run up the wall
    stem = math_('GREATER_THAN', stems, 0.56)
    holes = noise((0.3, 0.3, 0.05), 2.0)
    dark = tuple(0.2 * c for c in tone)
    light = tuple(min(1.0, 2.2 * c + 0.004) for c in tone)
    base = mix(far, tone, dark)
    col = mix(math_('MULTIPLY', stem, math_('SUBTRACT', 1.0, math_('MULTIPLY', far, 0.8))), base, light)
    solid = math_('MAXIMUM', math_('LESS_THAN', holes, math_('ADD', 0.47, math_('MULTIPLY', far, 0.18))), math_('GREATER_THAN', far, 0.99))
    top = N.new('ShaderNodeMapRange')
    top.interpolation_type = 'SMOOTHSTEP'
    L.new(math_('ADD', v, math_('MULTIPLY', math_('SUBTRACT', stems, 0.5), 0.5)), top.inputs['Value'])
    top.inputs['From Min'].default_value, top.inputs['From Max'].default_value = 0.7, 1.0
    top.inputs['To Min'].default_value, top.inputs['To Max'].default_value = 1.0, 0.0
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    L.new(col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 1.0
    for nm in ('Specular IOR Level', 'Specular'):
        if nm in bsdf.inputs:
            bsdf.inputs[nm].default_value = 0.0
    L.new(math_('MULTIPLY', solid, top.outputs[0]), bsdf.inputs['Alpha'])
    out = N.new('ShaderNodeOutputMaterial')
    L.new(bsdf.outputs[0], out.inputs['Surface'])
    return mat


def backing(name, fields, on=None, path=None, cell=10.0, inset=1, rows=3, gap=2, height=None, away=25.0, reach=900.0, least_m=4.0,
            tone=(0.030, 0.034, 0.022), eye=1.5, collection=None, seed=0):
    """Close the far side of a wood, where daylight would show between the last trunks.

    A wood closes by its own stems only after depth() metres (hundreds). Behind the trees one can still tell apart
    stands this: `rows` walls that follow the outline of the wood on a grid of `cell` metres, the outermost
    `inset` cells inside its edge (so real crowns stand before and behind it) and the others `gap` cells further
    in each; they stand on the ground, rising and falling with it, reach about half the height of the trees and
    are torn at the top; the nearer walls are full of holes and lighter, the farthest is whole and darkest: the
    wood darkens with depth. One mesh of a few thousand faces; nothing instances.

    fields   the fields of trees (things shorter than least_m do not make a wood)
    on       the ground (else the one the fields were made on)
    path     the cameras' paths (as for keep): no wall is made within `away` metres of where a camera is (the way
             itself is no outside, however open it is), and only walls a camera within `reach` metres looks at
             from inside. Without a path every outer side of the wood gets its walls. A camera higher than twice
             the walls above the ground asks for none: it looks over the wood, and may see the tops of walls made
             for another camera between the crowns at the wood's edge (hide the object for its shot).
    height   metres (default: 0.55 of the median height of the trees); tone: the colour of the nearest wall
    Returns the object (None where there is nothing to close). Its property `scatter_backing` holds the numbers:
    walls, stems per m2, their width at the eye's height, mean_m and close_m (see depth())."""
    bpy = _bpy()
    t0 = time.time()
    fields = fields if isinstance(fields, (list, tuple)) else [fields]
    ground = Ground(on) if on is not None else None
    xy, tall, wide = [], [], []
    for ob in fields:
        info = _info(ob)
        if info is None:
            raise ValueError('scatter.backing: %s is not a field' % ob.name)
        if ground is None and ob.name in _FIELDS:
            ground = _FIELDS[ob.name][1]
        A = _load(ob)
        if not len(A['src']):
            continue
        h = _sources_of(info)[0][A['src']] * A['scale'][:, 2]
        we = np.array([_eye_width([bpy.data.objects.get(n) for n in s_['lods'][0]], eye) for s_ in info['sources']])
        m = h >= least_m
        xy.append(A['co'][m, :2])
        tall.append(h[m])
        wide.append(we[A['src'][m]] * A['scale'][m, 0])
    if ground is None:
        raise ValueError('scatter.backing: say what the wood stands on (on=ground)')
    if not xy or not sum(len(v) for v in xy):
        return None
    xy, tall, wide = np.concatenate(xy), np.concatenate(tall), np.concatenate(wide)
    H = float(height) if height is not None else 0.55 * float(np.median(tall))
    eyes = _eyes(path, ground, eye, 4.0)[0] if path is not None else None
    if eyes is not None and len(eyes):                      # an eye high above the ground looks over the wood: no wall for it
        gz, _, gok = ground.sample(eyes[:, :2])
        eyes = eyes[~gok | (eyes[:, 2] - gz < 2.0 * H)]
        if not len(eyes):
            return None
    # the wood on a grid: where trees stand, what is outside, how many cells deep every cell lies
    x0, y0 = int(math.floor(xy[:, 0].min() / cell)) - 2, int(math.floor(xy[:, 1].min() / cell)) - 2
    nx, ny = int(math.floor(xy[:, 0].max() / cell)) - x0 + 3, int(math.floor(xy[:, 1].max() / cell)) - y0 + 3
    ci, cj = np.floor(xy[:, 0] / cell).astype(np.int64) - x0, np.floor(xy[:, 1] / cell).astype(np.int64) - y0
    occ = np.zeros((ny, nx), bool)
    occ[cj, ci] = True
    stems_m2 = len(xy) / (occ.sum() * cell * cell)
    pad = np.pad(occ, 1).astype(np.int64)
    around = sum(pad[1 + dj:1 + dj + ny, 1 + di:1 + di + nx] for dj in (-1, 0, 1) for di in (-1, 0, 1) if (dj, di) != (0, 0))
    occ |= around >= 5                                      # a gap of one cell among trees is still wood
    near = np.zeros((ny, nx), bool)
    if eyes is not None and len(eyes):
        cx, cy = np.meshgrid((np.arange(nx) + x0 + 0.5) * cell, (np.arange(ny) + y0 + 0.5) * cell)
        c = np.stack([cx.ravel(), cy.ravel()], 1)
        d2 = np.full(len(c), np.inf)
        for a in range(0, len(eyes), 256):
            d2 = np.minimum(d2, ((c[:, None, :] - eyes[None, a:a + 256, :2]) ** 2).sum(2).min(1))
        near = (d2 < (away + 0.7 * cell) ** 2).reshape(ny, nx)
    free = ~occ & ~near
    out = np.zeros((ny, nx), bool)
    out[0, :] = out[-1, :] = out[:, 0] = out[:, -1] = True
    out &= free
    while True:
        more = out | (_beside(out) & free)
        if (more == out).all():
            break
        out = more
    last = inset + (rows - 1) * gap + 1
    dep = np.where(out, 0, -1)
    for k in range(1, last + 1):
        ring = _beside(dep == k - 1) & (dep < 0)
        dep[ring] = k
    dep[dep < 0] = last + 1
    # the walls: the borders between the cells no deeper than a row's depth and the deeper ones
    seg = []                                                # (corner i, j, corner i, j, inward x, y, row)
    for r in range(rows):
        deep = dep > inset + r * gap
        a, b = deep[:, :-1], deep[:, 1:]
        ok = (a != b) & ~near[:, :-1] & ~near[:, 1:]
        j, i = np.nonzero(ok)
        seg.append(np.stack([i + 1, j, i + 1, j + 1, np.where(b[j, i], 1, -1), np.zeros(len(i), np.int64), np.full(len(i), r)], 1))
        a, b = deep[:-1, :], deep[1:, :]
        ok = (a != b) & ~near[:-1, :] & ~near[1:, :]
        j, i = np.nonzero(ok)
        seg.append(np.stack([i, j + 1, i + 1, j + 1, np.zeros(len(i), np.int64), np.where(b[j, i], 1, -1), np.full(len(i), r)], 1))
    seg = np.concatenate(seg) if seg else np.zeros((0, 7), np.int64)
    key = _key('backing', seed)

    def corner(i, j):
        h = _hash(i + x0, j + y0, key)
        return np.stack([(i + x0 + 0.6 * (_uni(h, 25) - 0.5)) * cell, (j + y0 + 0.6 * (_uni(h, 26) - 0.5)) * cell], 1), h

    p0, h0 = corner(seg[:, 0], seg[:, 1])
    p1, h1 = corner(seg[:, 2], seg[:, 3])
    if eyes is not None and len(seg):                        # only what a camera looks at from inside the wood
        mid, nrm = 0.5 * (p0 + p1), seg[:, 4:6].astype(np.float64)
        seen = np.zeros(len(seg), bool)
        for a in range(0, len(eyes), 256):
            d = eyes[None, a:a + 256, :2] - mid[:, None, :]
            seen |= (((d ** 2).sum(2) < reach * reach) & ((d * nrm[:, None, :]).sum(2) > 0)).any(1)
        seg, p0, p1, h0, h1 = seg[seen], p0[seen], p1[seen], h0[seen], h1[seen]
    mean_m = 1.0 / max(1e-12, stems_m2 * max(1e-6, float(wide.mean())))
    numbers = dict(walls=int(len(seg)), rows=int(rows), cell=float(cell), stems_m2=round(float(stems_m2), 4), stem_m=round(float(wide.mean()), 3),
                   mean_m=round(mean_m, 1), close_m=round(depth(stems_m2, max(1e-6, float(wide.mean()))), 1))
    if not len(seg):
        print('SCATTER backing %s: nothing to close (a sight line ends after %.0f m in the mean, 99 of 100 within %.0f m)'
              % (name, numbers['mean_m'], numbers['close_m']))
        return None
    z, _, ok = ground.sample(np.concatenate([p0, p1]))
    z = np.where(ok, z, np.nan)
    z0, z1 = z[:len(seg)], z[len(seg):]
    fill = float(np.nanmedian(z)) if np.isfinite(z).any() else 0.0
    z0, z1 = np.where(np.isfinite(z0), z0, np.where(np.isfinite(z1), z1, fill)), np.where(np.isfinite(z1), z1, np.where(np.isfinite(z0), z0, fill))
    t0_, t1_ = z0 + H * (0.8 + 0.4 * _uni(h0, 24)), z1 + H * (0.8 + 0.4 * _uni(h1, 24))
    n = len(seg)
    co = np.zeros((n, 4, 3))
    co[:, 0, :2], co[:, 1, :2], co[:, 2, :2], co[:, 3, :2] = p0, p1, p1, p0
    co[:, 0, 2], co[:, 1, 2], co[:, 2, 2], co[:, 3, 2] = z0 - 2.0, z1 - 2.0, t1_, t0_
    me = bpy.data.meshes.new(name)
    me.vertices.add(4 * n)
    me.vertices.foreach_set('co', co.astype(np.float32).ravel())
    me.loops.add(4 * n)
    me.loops.foreach_set('vertex_index', np.arange(4 * n, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set('loop_start', np.arange(n, dtype=np.int32) * 4)
    me.polygons.foreach_set('loop_total', np.full(n, 4, np.int32))
    me.update(calc_edges=True)
    far = 1.0 - seg[:, 6] / max(1, rows - 1) if rows > 1 else np.ones(n)
    _attr(me, 'back_far', 'FLOAT', 'value', np.repeat(far, 4).astype(np.float32))
    _attr(me, 'back_v', 'FLOAT', 'value', np.tile(np.array([0.0, 0.0, 1.0, 1.0], np.float32), n))
    me.materials.append(_backing_material(name, tone))
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type != 'MESH':
        ob = bpy.data.objects.new(name, me)
        (collection or bpy.context.scene.collection).objects.link(ob)
    else:
        old, ob.data = ob.data, me
        if old.users == 0:
            bpy.data.meshes.remove(old)
    numbers.update(height=round(H, 1), seconds=round(time.time() - t0, 2))
    ob['scatter_backing'] = json.dumps(numbers)
    print('SCATTER backing %s: %d walls in %d rows, %.1f m high; the wood has %.0f stems a hectare, %.2f m wide at the eye: a sight line ends '
          'after %.0f m in the mean, 99 of 100 within %.0f m; %.1f s'
          % (name, n, rows, H, stems_m2 * 1e4, wide.mean(), numbers['mean_m'], numbers['close_m'], numbers['seconds']))
    return ob


# ------------------------------------------------------------------ keep, for an instancing object somebody else made
def _cut_points(ob, stay):
    """Leave an object's cloud of points with those of `stay` only: a new mesh with every point attribute."""
    bpy = _bpy()
    old = ob.data
    n = len(old.vertices)
    me = bpy.data.meshes.new(old.name)
    me.vertices.add(int(stay.sum()))
    co = np.empty(n * 3, np.float32)
    old.vertices.foreach_get('co', co)
    me.vertices.foreach_set('co', np.ascontiguousarray(co.reshape(n, 3)[stay]).ravel())
    kinds = {'FLOAT': ('value', 1, np.float32), 'INT': ('value', 1, np.int32), 'FLOAT_VECTOR': ('vector', 3, np.float32),
             'FLOAT_COLOR': ('color', 4, np.float32), 'BYTE_COLOR': ('color', 4, np.float32), 'BOOLEAN': ('value', 1, bool),
             'FLOAT2': ('vector', 2, np.float32), 'INT8': ('value', 1, np.int8), 'QUATERNION': ('value', 4, np.float32)}
    for a in list(old.attributes):
        if a.domain != 'POINT' or a.name == 'position' or a.name.startswith('.'):
            continue
        if a.data_type not in kinds:
            raise ValueError('scatter.keep: %s has a point attribute %s of a kind (%s) this cannot carry over' % (ob.name, a.name, a.data_type))
        field_, w, dt = kinds[a.data_type]
        buf = np.empty(n * w, dt)
        a.data.foreach_get(field_, buf)
        me.attributes.new(a.name, a.data_type, 'POINT').data.foreach_set(field_, np.ascontiguousarray(buf.reshape(n, w)[stay]).ravel())
    for m in old.materials:
        me.materials.append(m)
    ob.data = me
    if old.users == 0 and not old.use_fake_user:
        bpy.data.meshes.remove(old)


def _keep_foreign(ob, eyes, lens, ground, o, mark=None, keeping=None):
    """keep() for an object that instances and is not a field of this module: a cloud of points with a node tree
    that puts one instance on each. What a point carries is read from what Blender makes of it (where the instance
    stands, how large the thing it shows is). Points beyond their reach or hidden by the ground go; nothing is
    thinned, sized or given another level: how its instances are picked is its maker's business."""
    bpy = _bpy()
    whole = bpy.data.meshes.get(json.loads(ob.get('scatter_keep', '{}')).get('whole') or '')
    if whole is not None and ob.data is not whole:          # kept before: decide again from everything it had
        cut_ = ob.data
        ob.data = whole
        if cut_.users == 0:
            bpy.data.meshes.remove(cut_)
    me = ob.data
    if ob.type != 'MESH' or len(me.polygons) or len(me.edges):
        raise ValueError('scatter.keep: %s is neither a field nor a cloud of points that instances' % ob.name)
    n = len(me.vertices)
    geo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
    pc = geo.instances_pointcloud()
    made = len(pc.points) if pc is not None else 0
    if made != n:
        raise ValueError('scatter.keep: %s makes %d instances from %d points; only one instance a point can be culled' % (ob.name, made, n))
    res = dict(kept=n, beyond=0, thinned=0, hidden=0, foreign=True)
    if not n:
        return res
    T = np.empty(n * 16, np.float32)
    pc.attributes['instance_transform'].data.foreach_get('value', T)
    T = T.reshape(n, 16).astype(np.float64)
    ri = np.empty(n, np.int32)
    pc.attributes['.reference_index'].data.foreach_get('value', ri)
    dims = []
    for ref in geo.instance_references():
        objs = list(ref.all_objects) if hasattr(ref, 'all_objects') else ([ref] if hasattr(ref, 'bound_box') else [])
        if objs:
            bb = np.array([tuple(v) for q in objs for v in q.bound_box])
            dims.append((max(float(bb[:, 2].max()), 0.02), float((bb.max(0) - bb.min(0)).max())))
        else:
            dims.append((0.5, 0.5))                         # a geometry of its own: taken for half a metre
    dims = np.array(dims, np.float64).reshape(-1, 2)[np.clip(ri, 0, max(0, len(dims) - 1))]
    size = np.linalg.norm(T[:, 0:3], axis=1)                # the matrix's first column: how much the thing is enlarged
    M = np.array(ob.matrix_world)
    p = T[:, 12:15] @ M[:3, :3].T + M[:3, 3]
    h = _hash(np.round(p[:, 0] * 100.0).astype(np.int64), np.round(p[:, 1] * 100.0).astype(np.int64), _key(ob.name))
    P = dict(xy=p[:, :2], z=p[:, 2], top=dims[:, 0] * size, wide=np.maximum(dims[:, 1], dims[:, 0]) * size, u=_uni(h, 9), v=_uni(h, 10),
             lods=np.ones(n, np.int64))
    state = _keep(P, eyes, lens, ground, dict(o, full=1.0, swell=1.0))[0]
    stay = state == 0
    if not stay.all():
        me.use_fake_user = True                             # the whole cloud stays in the file
        _cut_points(ob, stay)
    res.update(kept=int(stay.sum()), beyond=int((state == 1).sum()), thinned=int((state == 2).sum()), hidden=int((state == 3).sum()))
    ob['scatter_keep'] = json.dumps(dict(res, kept_for=mark, keeping=keeping or {}, whole=me.name if not stay.all() else None,
                                         ground=[g.name for g in ground.objs] or None))
    return res
