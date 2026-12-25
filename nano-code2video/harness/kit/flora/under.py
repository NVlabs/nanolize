# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What grows and lies on a ground, and the ground's own surface. Blender 4.5, bpy + numpy.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import under

A real outdoor ground is layers: soil or rock, a mat of litter, moss, low plants, taller plants in clumps, dead
wood, stones, and another mix every metre. A textured plane with an even sprinkle of plants is what gives a
render away, first of all from a camera that is low. This module makes the layers and puts them down by rules.

    under.kinds()                               -> {kind: one line}
    a = under.make('tussock', seed=3)           -> {'name', 'kind', 'lods': [near, middle, far], 'size_m': (w, d, h), 'tris': [..]}
    under.floor(ground, 'conifer', wet=0.6)     the ground's own material (library sets blended by slope, hollows,
                                                distance from where things pass, noise) and its loose litter
    under.cover(ground, 'conifer')              a community of plants, dead wood and stones from a recipe (mix)
    under.mix('verge')                          the recipe as plain data for cover
    under.climb(trunk)                          ivy up a trunk or a wall
    under.cost(fields)                          instances and triangles per square metre and level of detail

`make` gives objects that are not linked to any scene: instance them (their mesh data is shared; `cover` and
`flora.scatter` do that), never copy them a thousand times. Every plant is rooted 3 cm below its origin, so that
a ground with relief does not show it floating. Colours live in a colour attribute of the meshes (`col`; its
alpha is how much light a leaf lets through), so a whole community shares three materials.

What these functions make is ordinary meshes, node trees and Geometry Nodes instancing: it is stored in the scene
and renders on the farm with Python off. Standard library, bpy and numpy only. See CARD_under.md beside this file.
"""
import copy
import math
import os
import sys
import time
import zlib

import bpy
import numpy as np

try:
    import assets
except ImportError:                      # the kit folder is one above this one
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import assets

PREFIX = 'UNDER_'
ROOT_M = 0.03                            # every plant starts this far below its origin
TOLERANCE_M = 0.03                       # how far an instance's origin may be from the ground it was placed on
_cache = {}


def _say(what, t0, **kw):
    print('UNDER %s: %s (%.1f s)' % (what, ', '.join('%s %s' % (k, v) for k, v in kw.items()), time.time() - t0), flush=True)


# ------------------------------------------------------------------ numbers
def _rng(*parts):
    """A random stream that depends only on the given words and numbers (never on Python's own hash)."""
    return np.random.default_rng([zlib.crc32(str(p).encode()) for p in parts])


def _lin(c):
    """sRGB (as painted) to the linear values a shader works with."""
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _c(r, g, b, a=1.0):
    return np.append(_lin((r, g, b)), a)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _hash01(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + int(seed) * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / 16777216.0


def _vnoise(x, y, seed=0):
    """Smooth noise in 0..1 on a lattice of unit cells; the same everywhere for the same seed."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = x - x0, y - y0
    ix, iy = x0.astype(np.int64), y0.astype(np.int64)
    u, v = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash01(ix, iy, seed), _hash01(ix + 1, iy, seed)
    c, d = _hash01(ix, iy + 1, seed), _hash01(ix + 1, iy + 1, seed)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def _fbm(x, y, seed=0, octaves=4, gain=0.5):
    """Several octaves of _vnoise, 0..1, mean 0.5: clearings and thickets, lumps on a stone."""
    s, amp, tot, f = 0.0, 1.0, 0.0, 1.0
    for o in range(octaves):
        s = s + amp * _vnoise(x * f + 17.3 * o, y * f - 9.1 * o, seed + 101 * o)
        tot += amp
        amp *= gain
        f *= 2.03
    return s / tot


def _fbm3(p, seed=0, octaves=3):
    """Noise on points in space, from three planes of _fbm (enough for the lumps of a stone)."""
    return (_fbm(p[:, 0] + 0.37 * p[:, 2], p[:, 1] - 0.21 * p[:, 2], seed, octaves)
            + _fbm(p[:, 1] + 5.2, p[:, 2] + 0.33 * p[:, 0], seed + 7, octaves)
            + _fbm(p[:, 2] - 3.1, p[:, 0] + 0.29 * p[:, 1], seed + 13, octaves)) / 3.0


def _smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / max(b - a, 1e-9), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _shades(rng, n, cols, weights=None, value=0.12, hue=0.05):
    """n colours drawn from a list of (r, g, b, a) with weights, each a little lighter, darker, warmer or cooler."""
    cols = np.asarray(cols, float).reshape(-1, 4)
    w = np.ones(len(cols)) if weights is None else np.asarray(weights, float)
    c = cols[rng.choice(len(cols), n, p=w / w.sum())].copy()
    c[:, :3] *= np.exp(rng.normal(0, value, (n, 1)))
    c[:, 0] *= np.exp(rng.normal(0, hue, n))
    c[:, 2] *= np.exp(rng.normal(0, hue, n))
    return c


# ------------------------------------------------------------------ geometry is collected, then made in one go
def _press(v, amount, seed=0):
    """Lay the points v (n, 3) over towards +X and press them down, in place."""
    z = np.maximum(v[:, 2], 0.0)
    k = 1.0 - 0.92 * amount * (0.75 + 0.5 * _vnoise(v[:, 0] * 9.0, v[:, 1] * 9.0, seed))
    k = np.clip(k, 0.05, 1.0)
    v[:, 0] += z * np.sqrt(1.0 - k * k) * 0.9
    v[:, 1] += z * np.sqrt(1.0 - k * k) * 0.35 * (_vnoise(v[:, 0] * 5.0 + 3.0, v[:, 1] * 5.0, seed + 5) - 0.5)
    v[:, 2] = np.where(v[:, 2] > 0, z * k + 0.004, v[:, 2])


class _Geo:
    """Vertices, faces, UVs and colours of one mesh, collected as arrays."""

    def __init__(self):
        self.v, self.q, self.t, self.uv, self.c, self.a, self.qm, self.tm = [], [], [], [], [], [], [], []
        self.n = 0

    def add(self, v, quads=None, tris=None, uv=None, col=(1, 1, 1, 1), vein=0.0, mat=0):
        v = np.asarray(v, np.float32).reshape(-1, 3)
        k = len(v)
        if k == 0:
            return
        self.v.append(v)
        self.uv.append(np.zeros((k, 2), np.float32) if uv is None else np.asarray(uv, np.float32).reshape(-1, 2))
        self.c.append(np.broadcast_to(np.asarray(col, np.float32), (k, 4)) if np.ndim(col) == 1 else np.asarray(col, np.float32).reshape(-1, 4))
        self.a.append(np.broadcast_to(np.asarray(vein, np.float32), (k,)))
        if quads is not None and len(quads):
            self.q.append(np.asarray(quads, np.int64).reshape(-1, 4) + self.n)
            self.qm.append(np.full(len(self.q[-1]), mat, np.int32))
        if tris is not None and len(tris):
            self.t.append(np.asarray(tris, np.int64).reshape(-1, 3) + self.n)
            self.tm.append(np.full(len(self.t[-1]), mat, np.int32))
        self.n += k

    def arrays(self):
        V = np.concatenate(self.v) if self.v else np.zeros((0, 3), np.float32)
        Q = np.concatenate(self.q) if self.q else np.zeros((0, 4), np.int64)
        T = np.concatenate(self.t) if self.t else np.zeros((0, 3), np.int64)
        return V, Q, T

    def tris(self):
        return 2 * sum(len(q) for q in self.q) + sum(len(t) for t in self.t)

    def press(self, amount, seed=0):
        """Flatten what stands (driven or walked on): everything above the ground is laid over towards +X and
        pressed down, keeping its length, a little unevenly so that it is not combed."""
        if amount <= 0:
            return
        for v in self.v:
            _press(v, amount, seed)

    def mesh(self, name, mats):
        V, Q, T = self.arrays()
        nq, nt = len(Q), len(T)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V))
        me.vertices.foreach_set('co', V.ravel())
        me.loops.add(nq * 4 + nt * 3)
        me.polygons.add(nq + nt)
        idx = np.concatenate([Q.ravel(), T.ravel()]).astype(np.int32)
        me.polygons.foreach_set('loop_start', np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32))
        me.loops.foreach_set('vertex_index', idx)
        if self.qm or self.tm:
            me.polygons.foreach_set('material_index', np.concatenate(self.qm + self.tm).astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(nq + nt, bool))
        me.update(calc_edges=True)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate(self.uv)[idx].ravel())
        me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.concatenate(self.c).ravel())
        me.attributes.new('vein', 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate(self.a))
        for m in mats:
            me.materials.append(m)
        return me


def _strips(g, p0, az, tilt, bend, length, width, segs, cb, cm, cx=None, power=1.6, tip=0.12, twist=None,
            crease=0.0, vein=0.0, mat=0, lie=None, tipfrac=0.3, wave=None):
    """Blades: each a tapering strip that starts at p0, leans by `tilt` from the vertical towards the compass
    angle `az` and bends over by `bend` more towards its tip. cb, cm, cx: colour at the base, along it, at the
    tip. crease > 0 folds it along the middle (three vertices across). lie: the lowest height a station may
    reach, per blade (a blade that droops lies on the ground and does not go through it)."""
    p0 = np.asarray(p0, float).reshape(-1, 3)
    B = len(p0)
    if B == 0:
        return
    f = lambda a: np.broadcast_to(np.asarray(a, float), (B,))                      # noqa: E731
    az, tilt, bend, length, width = f(az), f(tilt), f(bend), f(length), f(width)
    t = np.linspace(0.0, 1.0, segs + 1)
    th = tilt[:, None] + bend[:, None] * t[None, :] ** power
    if wave is not None:                                                           # a blade is never one clean arc
        th = th + f(wave)[:, None] * np.sin(t[None, :] * 7.0 + az[:, None] * 5.0)
    tm = 0.5 * (th[:, 1:] + th[:, :-1])
    step = (length / segs)[:, None]
    r = np.concatenate([np.zeros((B, 1)), np.cumsum(np.sin(tm) * step, 1)], 1)
    z = np.concatenate([np.zeros((B, 1)), np.cumsum(np.cos(tm) * step, 1)], 1)
    ca, sa = np.cos(az)[:, None], np.sin(az)[:, None]
    P = np.stack([p0[:, :1] + r * ca, p0[:, 1:2] + r * sa, p0[:, 2:3] + z], -1)
    if lie is not None:
        P[:, 1:, 2] = np.maximum(P[:, 1:, 2], f(lie)[:, None])
    side = np.stack([-sa, ca, np.zeros_like(ca)], -1) * np.ones((1, segs + 1, 1))
    nrm = np.stack([np.cos(th) * ca, np.cos(th) * sa, -np.sin(th)], -1)
    if twist is not None:
        tw = f(twist)[:, None] * t[None, :]
        side, nrm = (np.cos(tw)[..., None] * side + np.sin(tw)[..., None] * nrm,
                     np.cos(tw)[..., None] * nrm - np.sin(tw)[..., None] * side)
    w = 0.5 * width[:, None] * np.maximum(tip, 1.0 - t[None, :] ** 2.2) * (0.55 + 0.45 * np.minimum(1.0, t[None, :] * 5.0))
    w = w[..., None]
    if crease:
        rows = [P - side * w + nrm * (crease * w), P, P + side * w + nrm * (crease * w)]
        us = (0.0, 0.5, 1.0)
    else:
        rows = [P - side * w, P + side * w]
        us = (0.0, 1.0)
    c = len(rows)
    V = np.stack(rows, 2)                                                          # (B, S + 1, c, 3)
    uv = np.zeros((B, segs + 1, c, 2))
    uv[..., 0] = np.asarray(us)[None, None, :]
    uv[..., 1] = t[None, :, None]
    cb, cm = np.asarray(cb, float), np.asarray(cm, float)
    cx = cm if cx is None else np.asarray(cx, float)
    cb, cm, cx = (np.broadcast_to(a, (B, 4)) for a in (cb, cm, cx))
    wa = np.clip(1.0 - t / 0.3, 0, 1)[None, :, None]
    wx = np.clip((t - (1.0 - tipfrac)) / max(tipfrac, 1e-6), 0, 1)[None, :, None]
    col = cm[:, None, :] + (cb - cm)[:, None, :] * wa + (cx - cm)[:, None, :] * wx
    col = np.repeat(col[:, :, None, :], c, 2)
    b = np.arange(B)[:, None, None] * (segs + 1) * c
    j = np.arange(segs)[None, :, None] * c
    i = np.arange(c - 1)[None, None, :]
    a0 = b + j + i
    quads = np.stack([a0, a0 + 1, a0 + 1 + c, a0 + c], -1).reshape(-1, 4)
    g.add(V.reshape(-1, 3), quads=quads, uv=uv.reshape(-1, 2), col=col.reshape(-1, 4), vein=vein, mat=mat)


def _tubes(g, P, R, sides=4, col=(0.2, 0.15, 0.1, 1), mat=1):
    """Stems: P (B, k, 3) are the points of B lines, R (B, k) the radius at each point, col (4,), (B, 4) or (B, k, 4)."""
    P = np.asarray(P, float)
    if P.ndim == 2:
        P = P[None]
    B, k = P.shape[:2]
    if B == 0:
        return
    R = np.broadcast_to(np.asarray(R, float), (B, k))
    T = np.empty_like(P)
    T[:, 1:-1] = P[:, 2:] - P[:, :-2]
    T[:, 0], T[:, -1] = P[:, 1] - P[:, 0], P[:, -1] - P[:, -2]
    T = _unit(T)
    ref = np.cross(T[:, 0], T[:, -1])                       # a line that arches lies in a plane: its normal is never along it
    bad = np.linalg.norm(ref, axis=-1) < 0.08
    alt = np.cross(T[:, 0], np.array([0.0, 0.0, 1.0]))
    alt = np.where((np.linalg.norm(alt, axis=-1) < 0.08)[:, None], np.array([1.0, 0.0, 0.0]), alt)
    ref = _unit(np.where(bad[:, None], alt, ref))
    a = _unit(np.cross(T, ref[:, None, :]))
    b = np.cross(T, a)
    ang = np.arange(sides) * (2 * math.pi / sides)
    V = (P[:, :, None, :] + R[:, :, None, None] * (np.cos(ang)[None, None, :, None] * a[:, :, None, :]
                                                   + np.sin(ang)[None, None, :, None] * b[:, :, None, :]))
    uv = np.zeros((B, k, sides, 2))
    uv[..., 0] = (np.arange(sides) / sides)[None, None, :]
    uv[..., 1] = np.linspace(0, 1, k)[None, :, None]
    col = np.asarray(col, float)
    if col.ndim == 1:
        col = np.broadcast_to(col, (B, k, sides, 4))
    elif col.ndim == 2:
        col = np.broadcast_to(col[:, None, None, :], (B, k, sides, 4))
    else:
        col = np.broadcast_to(col[:, :, None, :], (B, k, sides, 4))
    bb = np.arange(B)[:, None, None] * k * sides
    jj = np.arange(k - 1)[None, :, None] * sides
    ii = np.arange(sides)[None, None, :]
    i2 = (ii + 1) % sides
    quads = np.stack([bb + jj + ii, bb + jj + i2, bb + jj + sides + i2, bb + jj + sides + ii], -1).reshape(-1, 4)
    g.add(V.reshape(-1, 3), quads=quads, uv=uv.reshape(-1, 2), col=col.reshape(-1, 4), mat=mat)


def _arch(p0, az, tilt, bend, length, k, power=1.5, sway=None):
    """Points of lines that rise from p0 and bend over: the middle line of a stem. Returns (B, k, 3)."""
    p0 = np.asarray(p0, float).reshape(-1, 3)
    B = len(p0)
    f = lambda a: np.broadcast_to(np.asarray(a, float), (B,))                      # noqa: E731
    az, tilt, bend, length = f(az), f(tilt), f(bend), f(length)
    t = np.linspace(0, 1, k)
    th = tilt[:, None] + bend[:, None] * t[None, :] ** power
    tm = 0.5 * (th[:, 1:] + th[:, :-1])
    step = (length / (k - 1))[:, None]
    r = np.concatenate([np.zeros((B, 1)), np.cumsum(np.sin(tm) * step, 1)], 1)
    z = np.concatenate([np.zeros((B, 1)), np.cumsum(np.cos(tm) * step, 1)], 1)
    P = np.stack([p0[:, :1] + r * np.cos(az)[:, None], p0[:, 1:2] + r * np.sin(az)[:, None], p0[:, 2:3] + z], -1)
    if sway is not None:                                                            # (B, k) sideways wander, so no stem is a clean arc
        P[..., 0] += -np.sin(az)[:, None] * sway
        P[..., 1] += np.cos(az)[:, None] * sway
    return P


class _Leaf:
    """One leaf as a strip two quads wide: base at the origin, tip along +Y, upper face +Z, length 1."""

    def __init__(self, shape='ovate', k=6, aspect=0.5, serr=0.0, fold=0.12, curl=0.0, cup=0.0, lobes=0, lobe=0.35, stalk=0.08, twist=0.0):
        k = max(2, int(k))
        t = np.linspace(0.0, 1.0, k + 1)
        if shape == 'ovate':
            w = t ** 0.55 * (1 - t) ** 0.9
        elif shape == 'heart':
            w = t ** 0.3 * (1 - t) ** 0.85
        elif shape == 'lance':
            w = np.sin(math.pi * t) ** 0.8
        elif shape == 'pinna':                               # widest at the base, long taper: a fern's pinna
            w = (1 - t) ** 0.7 * np.minimum(1.0, t * 12 + 0.25)
        else:                                                # 'oval'
            w = np.sqrt(np.maximum(4 * t * (1 - t), 0)) ** 1.15
        w = w / w.max()
        if lobes:
            w = w * (1 - lobe + lobe * np.cos(2 * math.pi * lobes * t + 0.6) ** 2)
        if serr:
            w = w * (1 + serr * np.where(np.arange(k + 1) % 2 == 0, -1.0, 1.0))
        w = np.maximum(w, 0.0) * aspect * 0.5
        w[0], w[-1] = 0.012, 0.0 if not serr else 0.004
        y = stalk + (1 - stalk) * t
        if curl:                                             # rolled along its length, as a dry leaf is
            yy, zz = np.sin(curl * y) / curl, (1 - np.cos(curl * y)) / curl
        else:
            yy, zz = y, np.zeros_like(y)
        e = w / max(w.max(), 1e-9)
        up = fold * w + cup * w * e
        tw = twist * t
        L = np.stack([-w * np.cos(tw), yy, zz + up - w * np.sin(tw)], -1)
        M = np.stack([np.zeros_like(y), yy, zz], -1)
        Rr = np.stack([w * np.cos(tw), yy, zz + up + w * np.sin(tw)], -1)
        base = np.array([[0.0, 0.0, 0.0]])
        self.v = np.concatenate([base, np.stack([L, M, Rr], 1).reshape(-1, 3)])
        j = np.arange(k)[:, None] * 3 + 1
        i = np.arange(2)[None, :]
        a0 = j + i
        self.q = np.stack([a0, a0 + 1, a0 + 4, a0 + 3], -1).reshape(-1, 4)
        self.t = np.array([[0, 1, 2], [0, 2, 3]])
        uu = np.stack([np.zeros(k + 1), np.full(k + 1, 0.5), np.ones(k + 1)], 1).reshape(-1)
        vv = np.repeat(t, 3)
        self.uv = np.concatenate([[[0.5, 0.0]], np.stack([uu, vv], -1)])
        self.edge = np.concatenate([[0.0], np.stack([e, np.zeros(k + 1), e], 1).reshape(-1)])
        self.along = np.concatenate([[0.0], vv])
        self.tris = 4 * k + 2


def _place(g, leaf, pos, Y, N, scale, col, edge_col=None, edge=0.0, vein=1.0, mat=0, tip_col=None):
    """Put copies of a leaf at `pos`, their length along Y, their upper face towards N (both (L, 3)), `scale` long.
    edge_col with edge (L,) browns the margins, tip_col the far end."""
    pos = np.asarray(pos, float).reshape(-1, 3)
    n = len(pos)
    if n == 0:
        return
    Y = _unit(np.broadcast_to(np.asarray(Y, float), (n, 3)))
    X = np.cross(Y, np.broadcast_to(np.asarray(N, float), (n, 3)))
    X = _unit(np.where(np.linalg.norm(X, axis=-1, keepdims=True) < 1e-6, np.array([1.0, 0, 0]), X))
    Z = np.cross(X, Y)
    s = np.broadcast_to(np.asarray(scale, float), (n,))[:, None, None]
    lv = leaf.v[None]
    V = pos[:, None, :] + s * (lv[..., 0:1] * X[:, None, :] + lv[..., 1:2] * Y[:, None, :] + lv[..., 2:3] * Z[:, None, :])
    m = len(leaf.v)
    C = np.repeat(np.broadcast_to(np.asarray(col, float), (n, 4))[:, None, :], m, 1).copy()
    if edge_col is not None:
        k = (np.broadcast_to(np.asarray(edge, float), (n,))[:, None] * leaf.edge[None, :] ** 2)[..., None]
        C = C + (np.broadcast_to(np.asarray(edge_col, float), (n, 4))[:, None, :] - C) * np.clip(k, 0, 1)
    if tip_col is not None:
        k = (leaf.along[None, :] ** 2)[..., None] * 0.8
        C = C + (np.broadcast_to(np.asarray(tip_col, float), (n, 4))[:, None, :] - C) * k
    off = (np.arange(n) * m)[:, None, None]
    g.add(V.reshape(-1, 3), quads=(leaf.q[None] + off).reshape(-1, 4), tris=(leaf.t[None] + off).reshape(-1, 3),
          uv=np.tile(leaf.uv, (n, 1)), col=C.reshape(-1, 4), vein=vein, mat=mat)


def _fuzz(g, rng, pos, nor, size, tip, base, mat=0):
    """Tiny upright slivers on a surface (moss): what makes it catch light at its edge instead of being a smooth lump."""
    n = len(pos)
    if n == 0:
        return
    d = _unit(nor + rng.normal(0, 0.45, (n, 3)))
    a = _unit(np.cross(d, rng.normal(0, 1, (n, 3))))
    s = np.broadcast_to(np.asarray(size, float), (n,))[:, None] * rng.uniform(0.6, 1.4, (n, 1))
    V = np.stack([pos - a * s * 0.2, pos + a * s * 0.2, pos + d * s], 1)
    C = np.stack([np.broadcast_to(base, (n, 4))] * 2 + [np.broadcast_to(tip, (n, 4))], 1)
    T = np.arange(n * 3).reshape(-1, 3)
    g.add(V.reshape(-1, 3), tris=T, col=C.reshape(-1, 4), mat=mat)


_ICO = {}


def _icosphere(level):
    """A unit sphere of 20 * 4**level triangles (vertices, faces)."""
    if level in _ICO:
        return _ICO[level]
    if level == 0:
        p = (1 + 5 ** 0.5) / 2
        V = _unit(np.array([[-1, p, 0], [1, p, 0], [-1, -p, 0], [1, -p, 0], [0, -1, p], [0, 1, p], [0, -1, -p], [0, 1, -p],
                            [p, 0, -1], [p, 0, 1], [-p, 0, -1], [-p, 0, 1]], float))
        F = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                      [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    else:
        V0, F0 = _icosphere(level - 1)
        e = np.sort(np.concatenate([F0[:, [0, 1]], F0[:, [1, 2]], F0[:, [2, 0]]]), 1)
        ue, inv = np.unique(e, axis=0, return_inverse=True)
        inv = np.asarray(inv).reshape(-1)
        mid = _unit(V0[ue[:, 0]] + V0[ue[:, 1]])
        V = np.concatenate([V0, mid])
        n, m = len(V0), len(F0)
        ab, bc, ca = n + inv[:m], n + inv[m:2 * m], n + inv[2 * m:]
        F = np.concatenate([np.stack([F0[:, 0], ab, ca], 1), np.stack([F0[:, 1], bc, ab], 1),
                            np.stack([F0[:, 2], ca, bc], 1), np.stack([ab, bc, ca], 1)])
    _ICO[level] = (V, F)
    return V, F


# ------------------------------------------------------------------ materials (three for everything that grows)
def _new(nt, kind, x=0.0, y=0.0, name=None):
    n = nt.nodes.new(kind)
    n.location = (x, y)
    if name:
        n.name = n.label = name
    return n


def _math(nt, op, a, b=None, c=None, clamp=False, x=0.0, y=0.0):
    n = _new(nt, 'ShaderNodeMath', x, y)
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _mixc(nt, fac, a, b, blend='MIX', x=0.0, y=0.0):
    n = _new(nt, 'ShaderNodeMix', x, y)
    n.data_type = 'RGBA'
    n.blend_type = blend
    n.clamp_factor = True
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = float(v)
        elif isinstance(v, (tuple, list, np.ndarray)):
            sock.default_value = tuple(float(q) for q in v)[:3] + (1.0,)
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def _mixf(nt, fac, a, b, x=0.0, y=0.0):
    n = _new(nt, 'ShaderNodeMix', x, y)
    n.data_type = 'FLOAT'
    n.clamp_factor = True
    for sock, v in ((n.inputs[0], fac), (n.inputs[2], a), (n.inputs[3], b)):
        if isinstance(v, (int, float)):
            sock.default_value = float(v)
        else:
            nt.links.new(v, sock)
    return n.outputs[0]


def _ramp(nt, v, lo, hi, x=0.0, y=0.0, smooth=True):
    n = _new(nt, 'ShaderNodeMapRange', x, y)
    n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
    n.clamp = True
    for sock, q in ((n.inputs['Value'], v), (n.inputs['From Min'], lo), (n.inputs['From Max'], hi)):
        if isinstance(q, (int, float)):
            sock.default_value = float(q)
        else:
            nt.links.new(q, sock)
    return n.outputs[0]


def _noise(nt, vec, scale, detail=2.0, rough=0.55, x=0.0, y=0.0, w=None):
    n = _new(nt, 'ShaderNodeTexNoise', x, y)
    n.noise_dimensions = '3D' if w is None else '4D'
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if w is not None:
        n.inputs['W'].default_value = float(w)
    if vec is not None:
        nt.links.new(vec, n.inputs['Vector'])
    return n


def _wet_value(nt, wet, x, y):
    """The named input a wet treatment (or the caller) turns: 0 dry .. 1 soaked."""
    v = _new(nt, 'ShaderNodeValue', x, y, PREFIX + 'wet')
    v.outputs[0].default_value = float(wet)
    return v.outputs[0]


def _wet_mark(mat, wet, kind):
    """Say on a material how wet it was made. `wet` is the word the wet package leaves on what it has wetted and
    looks for before it wets anything: a ground made wet here is not wetted a second time by it."""
    mat['under_wet'] = float(wet)
    if wet > 0:
        mat['wet'] = kind


def _wet_tag(wet):
    if not wet:
        return ''
    # Keep the common names without rounding different inputs to the same key.
    n = round(wet * 10)
    return '_wet%02d' % n if wet == n / 10 else '_wet' + repr(float(wet))


def _material(key, wet=0.0):
    """'foliage' (blades, leaves, fronds, moss: colour and translucency from the mesh), 'wood' (stems, twigs, cones)."""
    name = PREFIX + key + _wet_tag(wet)
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _new(nt, 'ShaderNodeOutputMaterial', 900, 0)
    bsdf = _new(nt, 'ShaderNodeBsdfPrincipled', 400, 0)
    att = _new(nt, 'ShaderNodeAttribute', -1100, 200)
    att.attribute_name = 'col'
    oi = _new(nt, 'ShaderNodeObjectInfo', -1100, -300)
    rnd = oi.outputs['Random']
    dry = _new(nt, 'ShaderNodeAttribute', -1100, -550)          # set per instance by cover(): -1 lush .. +1 dry, 0 when absent
    dry.attribute_type = 'INSTANCER'
    dry.attribute_name = 'under_dry'
    wetv = _wet_value(nt, wet, -1100, -800)
    tc = _new(nt, 'ShaderNodeTexCoord', -1500, 500)
    col = att.outputs['Color']
    if key == 'foliage':
        vn = _new(nt, 'ShaderNodeAttribute', -1100, 600)
        vn.attribute_name = 'vein'
        uv = _new(nt, 'ShaderNodeSeparateXYZ', -1300, 500)
        nt.links.new(tc.outputs['UV'], uv.inputs[0])
        du = _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', uv.outputs[0], 0.5, x=-1100, y=450), x=-950, y=450)
        rib = _ramp(nt, du, 0.05, 0.0, -800, 450)                                               # the midrib
        side = _math(nt, 'FRACT', _math(nt, 'SUBTRACT', _math(nt, 'MULTIPLY', uv.outputs[1], 7.0, x=-1100, y=350),
                                         _math(nt, 'MULTIPLY', du, 5.0, x=-950, y=350), x=-800, y=350), x=-650, y=350)
        sidev = _math(nt, 'MULTIPLY', _ramp(nt, side, 0.16, 0.0, -500, 350), 0.5, x=-350, y=350)  # the side veins, fainter
        veins = _math(nt, 'MULTIPLY', _math(nt, 'MAXIMUM', rib, sidev, x=-200, y=400), vn.outputs['Fac'], x=-50, y=400)
        col = _mixc(nt, _math(nt, 'MULTIPLY', veins, 0.55, x=100, y=400), col, (0.42, 0.50, 0.22), x=250, y=300)
    else:
        streak = _noise(nt, tc.outputs['Object'], 60.0, 3.0, x=-900, y=500)                       # bark of a twig: fine, lengthwise
        col = _mixc(nt, _ramp(nt, streak.outputs[0], 0.3, 0.75, -700, 500), col, (0.02, 0.016, 0.012), 'MULTIPLY', x=-500, y=300)
        veins = None
    hsv = _new(nt, 'ShaderNodeHueSaturation', -100, 100)
    hue = _math(nt, 'MULTIPLY_ADD', rnd, 0.03, 0.485, x=-600, y=-200)                              # each plant its own shade
    hue = _math(nt, 'MULTIPLY_ADD', dry.outputs['Fac'], -0.035, hue, x=-450, y=-200)               # dry: towards yellow
    val = _math(nt, 'MULTIPLY_ADD', _math(nt, 'FRACT', _math(nt, 'MULTIPLY', rnd, 7.13, x=-750, y=-350), x=-600, y=-350), 0.28, 0.86, x=-450, y=-350)
    val = _math(nt, 'MULTIPLY', val, _math(nt, 'MULTIPLY_ADD', wetv, -0.22 if key == 'foliage' else -0.45, 1.0, x=-600, y=-500), x=-300, y=-350)
    sat = _math(nt, 'MULTIPLY_ADD', dry.outputs['Fac'], -0.3, 1.0, x=-450, y=-650)
    sat = _math(nt, 'MULTIPLY', sat, _math(nt, 'MULTIPLY_ADD', wetv, 0.22, 1.0, x=-600, y=-750), x=-300, y=-650)   # wet colours are deeper
    geo = _new(nt, 'ShaderNodeNewGeometry', -900, -900)
    if key == 'foliage':                                                                           # the under side of a leaf is paler
        val = _math(nt, 'MULTIPLY', val, _math(nt, 'MULTIPLY_ADD', geo.outputs['Backfacing'], 0.18, 1.0, x=-450, y=-900), x=-150, y=-500)
        sat = _math(nt, 'MULTIPLY', sat, _math(nt, 'MULTIPLY_ADD', geo.outputs['Backfacing'], -0.2, 1.0, x=-450, y=-1050), x=-150, y=-650)
    nt.links.new(hue, hsv.inputs['Hue'])
    nt.links.new(sat, hsv.inputs['Saturation'])
    nt.links.new(val, hsv.inputs['Value'])
    nt.links.new(col, hsv.inputs['Color'])
    nt.links.new(hsv.outputs[0], bsdf.inputs['Base Color'])
    rn = _noise(nt, tc.outputs['Object'], 23.0, 2.0, x=-300, y=-1200)
    rough0 = 0.42 if key == 'foliage' else 0.72
    rough = _math(nt, 'MULTIPLY_ADD', rn.outputs[0], 0.22, rough0 - 0.11, x=-100, y=-1200)
    # a wet leaf shines, but a film that mirrors the whole sky at a low angle turns a ground of leaves grey
    rough = _math(nt, 'MULTIPLY', rough, _math(nt, 'MULTIPLY_ADD', wetv, -0.3, 1.0, x=-300, y=-1400), x=100, y=-1200)
    nt.links.new(rough, bsdf.inputs['Roughness'])
    if key == 'foliage' and 'Specular IOR Level' in bsdf.inputs:  # a field of blades seen low must not mirror the sky into white
        bsdf.inputs['Specular IOR Level'].default_value = 0.3
    if 'Coat Weight' in bsdf.inputs:                             # rain: a film of water over the leaf's own dull shine
        nt.links.new(_math(nt, 'MULTIPLY', wetv, 0.2, x=100, y=-1400), bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.1
        bsdf.inputs['Coat IOR'].default_value = 1.33
    bp = _new(nt, 'ShaderNodeBump', 150, -400)
    bp.inputs['Strength'].default_value = 0.35 if key == 'foliage' else 0.8
    bp.inputs['Distance'].default_value = 0.0015
    h = rn.outputs[0] if veins is None else _math(nt, 'MULTIPLY_ADD', veins, -0.6, rn.outputs[0], x=0, y=-600)
    nt.links.new(h, bp.inputs['Height'])
    nt.links.new(bp.outputs[0], bsdf.inputs['Normal'])
    if key == 'foliage':                                                                           # light through a blade or a leaf
        tr = _new(nt, 'ShaderNodeBsdfTranslucent', 400, -500)
        nt.links.new(_mixc(nt, 1.0, hsv.outputs[0], (1.0, 0.95, 0.42), 'MULTIPLY', x=200, y=-600), tr.inputs['Color'])
        nt.links.new(bp.outputs[0], tr.inputs['Normal'])
        mx = _new(nt, 'ShaderNodeMixShader', 700, 0)
        nt.links.new(_math(nt, 'MULTIPLY', att.outputs['Alpha'], 0.5, x=450, y=250), mx.inputs[0])
        nt.links.new(bsdf.outputs[0], mx.inputs[1])
        nt.links.new(tr.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs['Surface'])
    else:
        nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    _wet_mark(mat, wet, 'leaf' if key == 'foliage' else 'wood')
    return mat


def _pick(*names):
    """The first of these library sets that the library has (it grows; older libraries have fewer)."""
    have = assets.index() and assets._cache['by_id']
    for n in names:
        if n in have:
            return n
    raise KeyError('the library has none of %s' % (names,))


def _overlay_material(key, set_name, scale_m, wet=0.0, mapping='box', **kw):
    """A library surface (rock, bark) with what grows on it laid over from the mesh's `col` (its alpha is how
    much), the edge of each patch broken by noise so that moss does not end on a triangle's edge."""
    name = PREFIX + key + '_' + set_name + _wet_tag(wet)
    if key == 'rock':
        name += '_' + repr(float(scale_m))
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = assets.pbr(name, set_name, scale_m=scale_m, mapping=mapping, variation=0.18, **kw)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    att = _new(nt, 'ShaderNodeAttribute', 1300, 900)
    att.attribute_name = 'col'
    tc = _new(nt, 'ShaderNodeTexCoord', 1100, 1100)
    nz = _noise(nt, tc.outputs['Object'], 9.0, 4.0, 0.65, 1300, 1150)
    fac = _ramp(nt, _math(nt, 'MULTIPLY_ADD', nz.outputs[0], 0.9, _math(nt, 'SUBTRACT', att.outputs['Alpha'], 0.45, x=1500, y=1000), x=1650, y=1000), 0.38, 0.62, 1800, 1000)
    wetv = _wet_value(nt, wet, 1300, 700)
    cs, rs = bsdf.inputs['Base Color'], bsdf.inputs['Roughness']
    base = cs.links[0].from_socket
    nt.links.remove(cs.links[0])
    if key == 'rock':                                            # no two stones of a ground are the same tone
        oi = _new(nt, 'ShaderNodeObjectInfo', 1300, 1400)
        tone = _mixc(nt, oi.outputs['Random'], (0.36, 0.31, 0.27), (1.0, 0.98, 0.95), x=1500, y=1400)
        base = _mixc(nt, 1.0, base, tone, 'MULTIPLY', x=1700, y=1300)
    c = _mixc(nt, fac, base, att.outputs['Color'], x=1950, y=900)
    c = _mixc(nt, _math(nt, 'MULTIPLY', wetv, 0.45, x=1950, y=700), c, (0.0, 0.0, 0.0), x=2100, y=900)
    nt.links.new(c, cs)
    r = rs.links[0].from_socket if rs.is_linked else None
    if r is not None:
        nt.links.remove(rs.links[0])
        r = _math(nt, 'MULTIPLY', _mixf(nt, fac, r, 0.9, x=1950, y=500), _math(nt, 'MULTIPLY_ADD', wetv, -0.55, 1.0, x=1950, y=350), x=2100, y=500)
        nt.links.new(r, rs)
    bsdf.location.x, bsdf.location.y = 2300, 600
    for n in nt.nodes:
        if n.type == 'OUTPUT_MATERIAL':
            n.location.x, n.location.y = 2600, 600
    _wet_mark(mat, wet, 'stone' if key == 'rock' else 'bark')
    return mat


def _cutwood_material(wet=0.0):
    """The sawn face of a log or a stump: year rings bent a little, darker heartwood, cracks from the middle,
    grey where the mesh's `col` alpha says it has weathered."""
    name = PREFIX + 'cutwood' + _wet_tag(wet)
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _new(nt, 'ShaderNodeOutputMaterial', 1500, 0)
    bsdf = _new(nt, 'ShaderNodeBsdfPrincipled', 1200, 0)
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    tc = _new(nt, 'ShaderNodeTexCoord', -1500, 0)
    cen = _new(nt, 'ShaderNodeVectorMath', -1300, 0)
    cen.operation = 'SUBTRACT'
    cen.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(tc.outputs['UV'], cen.inputs[0])
    ln = _new(nt, 'ShaderNodeVectorMath', -1100, 0)
    ln.operation = 'LENGTH'
    nt.links.new(cen.outputs[0], ln.inputs[0])
    warp = _noise(nt, tc.outputs['Object'], 5.0, 2.0, x=-1300, y=-300).outputs[0]
    r = _math(nt, 'MULTIPLY_ADD', warp, 0.14, _math(nt, 'MULTIPLY', ln.outputs['Value'], 2.0, x=-900, y=0), x=-750, y=0)
    ring = _ramp(nt, _math(nt, 'SINE', _math(nt, 'MULTIPLY', r, 120.0, x=-600, y=0), x=-450, y=0), -0.3, 0.9, -300, 0)
    c = _mixc(nt, _math(nt, 'MULTIPLY', ring, 0.6, x=-150, y=0), tuple(_lin((0.52, 0.42, 0.29))), tuple(_lin((0.38, 0.29, 0.19))), x=0, y=200)
    c = _mixc(nt, _math(nt, 'MULTIPLY', _ramp(nt, r, 0.6, 0.2, -300, -200), 0.55, x=-150, y=-200), c, tuple(_lin((0.27, 0.19, 0.13))), x=150, y=200)
    nrm = _new(nt, 'ShaderNodeVectorMath', -1100, -500)
    nrm.operation = 'NORMALIZE'
    nt.links.new(cen.outputs[0], nrm.inputs[0])
    cr = _noise(nt, nrm.outputs[0], 2.6, 1.0, x=-900, y=-500).outputs[0]
    crack = _math(nt, 'MULTIPLY', _ramp(nt, _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT', cr, 0.5, x=-700, y=-500), x=-550, y=-500), 0.022, 0.0, -400, -500),
                  _ramp(nt, r, 1.0, 0.25, -400, -700), x=-200, y=-500)
    c = _mixc(nt, _math(nt, 'MULTIPLY', crack, 0.85, x=0, y=-500), c, (0.02, 0.014, 0.01), x=300, y=200)
    att = _new(nt, 'ShaderNodeAttribute', 0, 500)
    att.attribute_name = 'col'
    blot = _noise(nt, tc.outputs['Object'], 14.0, 3.0, x=0, y=750).outputs[0]
    grey = _math(nt, 'MULTIPLY', att.outputs['Alpha'], _math(nt, 'MULTIPLY_ADD', blot, 0.8, 0.6, x=200, y=750), clamp=True, x=350, y=600)
    c = _mixc(nt, _math(nt, 'MULTIPLY', grey, 0.85, x=500, y=600), c, att.outputs['Color'], x=650, y=200)
    wetv = _wet_value(nt, wet, 500, -300)
    c = _mixc(nt, _math(nt, 'MULTIPLY', wetv, 0.45, x=650, y=-300), c, (0.0, 0.0, 0.0), x=850, y=200)
    nt.links.new(c, bsdf.inputs['Base Color'])
    nt.links.new(_math(nt, 'MULTIPLY_ADD', wetv, -0.4, 0.78, x=850, y=-300), bsdf.inputs['Roughness'])
    sep = _new(nt, 'ShaderNodeSeparateXYZ', -1300, -800)
    nt.links.new(tc.outputs['UV'], sep.inputs[0])
    saw = _math(nt, 'SINE', _math(nt, 'MULTIPLY', sep.outputs[0], 240.0, x=-1100, y=-800), x=-950, y=-800)
    bp = _new(nt, 'ShaderNodeBump', 950, -500)
    bp.inputs['Strength'].default_value = 0.6
    bp.inputs['Distance'].default_value = 0.002
    nt.links.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', saw, 0.15, x=-800, y=-800), _math(nt, 'SUBTRACT', ring, crack, x=200, y=-700), x=700, y=-700), bp.inputs['Height'])
    nt.links.new(bp.outputs[0], bsdf.inputs['Normal'])
    _wet_mark(mat, wet, 'wood')
    return mat


# ------------------------------------------------------------------ the kinds: grasses
GREEN = dict(fresh=_c(0.30, 0.44, 0.13, 0.9), mid=_c(0.25, 0.36, 0.12, 0.85), deep=_c(0.16, 0.27, 0.09, 0.7),
             yellow=_c(0.52, 0.52, 0.20, 0.8), straw=_c(0.62, 0.53, 0.33, 0.5), tan=_c(0.48, 0.38, 0.22, 0.4),
             brown=_c(0.30, 0.21, 0.12, 0.2), dark=_c(0.10, 0.09, 0.05, 0.0), pale=_c(0.50, 0.55, 0.30, 0.7))
LODF = (1.0, 0.42, 0.14)                 # the share of a plant's pieces that the three levels of detail keep
LODW = (1.0, 1.5, 2.6)                   # ... and how much wider each piece is, so that the cover stays


def _g_turf(g, rng, lod, P):
    """Short worn turf: a patch of low blades, some yellow, a few dead and flat, bare between."""
    s = P['size'] / 0.07
    n = int(110 * LODF[lod])
    r = 0.085 * np.sqrt(rng.uniform(0, 1, 110))[:n]
    a = rng.uniform(0, 2 * math.pi, 110)[:n]
    p0 = np.stack([r * np.cos(a), r * np.sin(a), np.full(n, -ROOT_M)], 1)
    dead = (rng.uniform(0, 1, 110) < 0.16 + 0.5 * P['dry'])[:n]
    length = (ROOT_M + s * rng.lognormal(math.log(0.055), 0.35, 110))[:n]
    tilt = np.where(dead, rng.uniform(0.7, 1.35, 110)[:n], np.abs(rng.normal(0, 0.33, 110))[:n])
    cm = _shades(rng, 110, [GREEN['fresh'], GREEN['mid'], GREEN['deep'], GREEN['yellow']], [3, 4, 2, 1.2])[:n]
    cx = np.where((rng.uniform(0, 1, (110, 1)) < 0.3)[:n], GREEN['yellow'], cm)
    cd = _shades(rng, 110, [GREEN['straw'], GREEN['tan']])[:n]
    cm, cx = np.where(dead[:, None], cd, cm), np.where(dead[:, None], cd, cx)
    _strips(g, p0, rng.uniform(0, 2 * math.pi, 110)[:n], tilt, rng.uniform(0.1, 1.1, 110)[:n], length,
            rng.uniform(0.0022, 0.0038, 110)[:n] * LODW[lod], (3, 2, 1)[lod], GREEN['tan'] * 0.6, cm, cx, lie=0.004)


def _g_seedgrass(g, rng, lod, P):
    """Long grass in seed: arching leaves, thin stalks that bend over under their heads."""
    h = P['size']
    nl = int(46 * LODF[lod])
    r = 0.05 * np.sqrt(rng.uniform(0, 1, 46))[:nl]
    a = rng.uniform(0, 2 * math.pi, 46)[:nl]
    p0 = np.stack([r * np.cos(a), r * np.sin(a), np.full(nl, -ROOT_M)], 1)
    dead = (rng.uniform(0, 1, 46) < 0.22 + 0.5 * P['dry'])[:nl]
    cm = _shades(rng, 46, [GREEN['fresh'], GREEN['mid'], GREEN['yellow']], [3, 3, 1])[:nl]
    cd = _shades(rng, 46, [GREEN['straw'], GREEN['tan']])[:nl]
    cm = np.where(dead[:, None], cd, cm)
    _strips(g, p0, a + rng.normal(0, 0.6, 46)[:nl], rng.uniform(0.05, 0.5, 46)[:nl], np.where(dead, 2.4, 1.0) * rng.uniform(0.7, 1.9, 46)[:nl],
            ROOT_M + h * rng.uniform(0.3, 0.62, 46)[:nl], rng.uniform(0.004, 0.0065, 46)[:nl] * LODW[lod], (6, 4, 2)[lod],
            GREEN['straw'] * 0.7, cm, np.where((rng.uniform(0, 1, (46, 1)) < 0.4)[:nl], GREEN['straw'], cm),
            crease=0.25 if lod == 0 else 0.0, lie=rng.uniform(0.004, 0.03, 46)[:nl], wave=rng.uniform(0, 0.12, 46)[:nl], power=1.3)
    ns = max(2, int(rng.integers(4, 10) * (1.0, 0.7, 0.45)[lod]))
    az = rng.uniform(0, 2 * math.pi, 12)[:ns]
    hh = h * rng.uniform(0.7, 1.0, 12)[:ns]
    k = (9, 6, 4)[lod]
    P0 = np.stack([0.03 * np.cos(az), 0.03 * np.sin(az), np.full(ns, -ROOT_M)], 1)
    st = _arch(P0, az, rng.uniform(0.02, 0.22, 12)[:ns], rng.uniform(0.5, 1.5, 12)[:ns], hh + ROOT_M, k, power=3.0)
    scol = _shades(rng, 12, [GREEN['straw'], GREEN['yellow'], GREEN['pale']], [2, 1, 1])[:ns]
    rad = (0.0011 * LODW[lod]) * np.linspace(1.0, 0.45, k)[None, :] * np.ones((ns, 1))
    _tubes(g, st, rad, 3, scol, mat=0)
    hcol = _shades(rng, 12, [_c(0.62, 0.52, 0.34, 0.6), _c(0.55, 0.42, 0.33, 0.6), _c(0.66, 0.60, 0.42, 0.6)])[:ns]
    for i in range(ns):                                         # the head: fine branches with spikelets, hanging to one side
        top = st[i, -1]
        d = _unit(st[i, -1] - st[i, -2])
        nb = (16, 7, 3)[lod]
        u = rng.uniform(0.0, 1.0, 16)[:nb]
        base = top - d[None, :] * (u * 0.16 * hh[i] / 0.8)[:, None]
        ba = rng.uniform(0, 2 * math.pi, 16)[:nb]
        bl = (0.02 + 0.05 * u) * hh[i] / 0.8
        if lod == 0:
            _strips(g, base, ba, rng.uniform(0.5, 1.2, 16)[:nb], rng.uniform(0.6, 1.6, 16)[:nb], bl, 0.0007, 3, hcol[i], hcol[i])
            sp = np.repeat(base, 4, 0) + rng.normal(0, 1, (nb * 4, 3)) * (np.repeat(bl, 4) * 0.45)[:, None]
            _strips(g, sp, rng.uniform(0, 6.28, nb * 4), rng.uniform(1.2, 2.6, nb * 4), 0.3, rng.uniform(0.004, 0.007, nb * 4), 0.0016, 1, hcol[i], hcol[i] * 1.15, tip=0.5)
        else:
            _strips(g, base, ba, rng.uniform(0.5, 1.4, 16)[:nb], rng.uniform(0.6, 1.6, 16)[:nb], bl, 0.004 * LODW[lod], 1, hcol[i], hcol[i] * 1.1, tip=0.4)


def _g_tussock(g, rng, lod, P):
    """A tussock: a dense tuft of fine blades that arch out and hang, the dead ones straw and low, on its own thatch."""
    h = P['size']
    N = 360
    n = int(N * LODF[lod])
    rr = 0.3 * h * rng.uniform(0.75, 1.15)
    rad = rr * 0.55 * np.sqrt(rng.uniform(0, 1, N))
    a = rng.uniform(0, 2 * math.pi, N)
    mound = 0.12 * h
    p0 = np.stack([rad * np.cos(a), rad * np.sin(a), mound * (1 - (rad / (rr * 0.55)) ** 2) - ROOT_M], 1)
    dead = rng.uniform(0, 1, N) < 0.3 + 0.5 * P['dry']
    out = rad / (rr * 0.55)
    tilt = 0.12 + 0.55 * out + np.abs(rng.normal(0, 0.15, N)) + np.where(dead, 0.5, 0.0)
    bend = rng.uniform(0.8, 2.3, N) * np.where(dead, 1.35, 1.0)
    length = (ROOT_M + h * rng.uniform(0.75, 1.3, N)) * np.where(dead, 0.8, 1.0)
    cm = _shades(rng, N, [GREEN['fresh'], GREEN['mid'], GREEN['deep'], GREEN['pale']], [3, 3, 1, 1])
    cd = _shades(rng, N, [GREEN['straw'], GREEN['tan'], GREEN['brown']], [3, 2, 0.6])
    cm = np.where(dead[:, None], cd, cm)
    cx = np.where(rng.uniform(0, 1, (N, 1)) < 0.35, GREEN['straw'], cm)
    _strips(g, p0[:n], a[:n] + rng.normal(0, 0.45, N)[:n], tilt[:n], bend[:n], length[:n], rng.uniform(0.0016, 0.0028, N)[:n] * LODW[lod],
            (7, 4, 3)[lod], GREEN['tan'] * 0.55, cm[:n], cx[:n], lie=rng.uniform(0.003, 0.05, N)[:n], wave=rng.uniform(0, 0.15, N)[:n], power=1.4)
    k, m = (10, 6, 4)[lod], (5, 3, 2)[lod]                      # the thatch it stands on
    th = np.linspace(0, 2 * math.pi, k, endpoint=False)
    rho = np.linspace(1.0, 0.0, m + 1)[:-1]
    R = rr * 0.62 * rho[:, None] * (1 + 0.2 * np.sin(th * 3 + 1.0))[None, :]
    V = np.stack([R * np.cos(th), R * np.sin(th), (mound * (1 - rho ** 2) - 0.01)[:, None] * np.ones((1, k))], -1).reshape(-1, 3)
    V = np.concatenate([V, [[0, 0, mound - 0.01]]])
    i, j = np.meshgrid(np.arange(m - 1), np.arange(k), indexing='ij')
    q = np.stack([i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j], -1).reshape(-1, 4)
    t = np.stack([(m - 1) * k + np.arange(k), (m - 1) * k + (np.arange(k) + 1) % k, np.full(k, m * k)], -1)
    g.add(V, quads=q, tris=t, col=GREEN['tan'] * np.array([0.55, 0.5, 0.45, 0.0]) + np.array([0, 0, 0, 0.0]))


def _g_rush(g, rng, lod, P):
    """Rushes for wet ground: a tuft of stiff round stems, dark green, some straw, brown flower clusters near the tips."""
    h = P['size']
    N = 150
    n = int(N * LODF[lod])
    rad = 0.09 * h * np.sqrt(rng.uniform(0, 1, N))
    a = rng.uniform(0, 2 * math.pi, N)
    p0 = np.stack([rad * np.cos(a), rad * np.sin(a), np.full(N, -ROOT_M)], 1)[:n]
    dead = (rng.uniform(0, 1, N) < 0.25 + 0.4 * P['dry'])[:n]
    k = (6, 4, 3)[lod]
    hh = (h * rng.uniform(0.55, 1.0, N))[:n]
    st = _arch(p0, a[:n] + rng.normal(0, 0.3, N)[:n], rng.uniform(0.02, 0.42, N)[:n] + np.where(dead, 0.3, 0), rng.uniform(0.0, 0.35, N)[:n] + np.where(dead, 0.9, 0), hh + ROOT_M, k, power=2.2)
    col = np.where(dead[:, None], _shades(rng, N, [GREEN['straw'], GREEN['tan']])[:n], _shades(rng, N, [GREEN['deep'], GREEN['mid']], value=0.1)[:n])
    colk = np.repeat(col[:, None, :], k, 1)
    colk[:, 0] = GREEN['tan'] * 0.5
    colk[:, -1] = np.where(rng.uniform(0, 1, (n, 1)) < 0.6, GREEN['straw'], col)   # the tips die back first
    _tubes(g, st, (0.0016 * LODW[lod]) * np.linspace(1.0, 0.15, k)[None, :] * np.ones((n, 1)), 3, colk, mat=0)
    if lod < 2:                                                  # flowers: a small brown tuft to one side, below the tip
        m = np.flatnonzero(rng.uniform(0, 1, n) < 0.3)
        nf = 6 if lod == 0 else 2
        m = m[:(P['budget'][lod] - g.tris()) // (2 * nf)]  # one quad per flower
        at = st[m, k - 2] * 0.5 + st[m, k - 3] * 0.5
        fp = np.repeat(at, nf, 0)
        _strips(g, fp, rng.uniform(0, 6.28, len(fp)), rng.uniform(0.4, 1.4, len(fp)), 0.4, rng.uniform(0.006, 0.014, len(fp)) * LODW[lod],
                0.002 * LODW[lod], 1, _c(0.30, 0.20, 0.10, 0.2), _c(0.42, 0.30, 0.16, 0.2), tip=0.6)


# ------------------------------------------------------------------ moss, stones
def _g_moss(g, rng, lod, P):
    """A moss cushion: a low lumpy dome covered in fine upright shoots that catch the light."""
    d = P['size']
    k, m = (28, 16, 10)[lod], (9, 5, 3)[lod]
    th = np.linspace(0, 2 * math.pi, k, endpoint=False)
    rho = np.linspace(1.0, 0.0, m + 1)[:-1]
    o = rng.uniform(0, 50, 2)
    lump = 1 + 0.9 * (_fbm(np.cos(th) * 1.3 + o[0], np.sin(th) * 1.3 + o[1], 3, 3) - 0.5)
    hgt = d * rng.uniform(0.07, 0.2)
    R = 0.5 * d * rho[:, None] * lump[None, :]
    X, Y = R * np.cos(th), R * np.sin(th)
    bump = 0.25 * (_fbm(X / d * 5 + o[0], Y / d * 5 + o[1], 5, 3) - 0.5)
    Z = hgt * ((1 - rho[:, None] ** 2.4) * (1 + bump)) - 0.012
    V = np.concatenate([np.stack([X, Y, Z], -1).reshape(-1, 3), [[0, 0, hgt * 1.0 - 0.012]]])
    i, j = np.meshgrid(np.arange(m - 1), np.arange(k), indexing='ij')
    q = np.stack([i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j], -1).reshape(-1, 4)
    t = np.stack([(m - 1) * k + np.arange(k), (m - 1) * k + (np.arange(k) + 1) % k, np.full(k, m * k)], -1)
    tone = _fbm(V[:, 0] / d * 3 + o[1], V[:, 1] / d * 3 + o[0], 9, 3)[:, None]
    deep, lit = _c(0.14, 0.20, 0.05, 0.2), _c(0.40, 0.48, 0.12, 0.6)
    gold = _c(0.52, 0.50, 0.14, 0.6)
    body = deep + (np.where(tone > 0.6, gold, lit) - deep) * (0.45 if lod < 2 else 0.75)
    edge = (np.concatenate([np.repeat(rho, k), [0.0]]) ** 3)[:, None]
    g.add(V, quads=q, tris=t, col=body + (_c(0.12, 0.10, 0.05, 0.0) - body) * edge * 0.8)
    if lod < 2:
        n = int((4600, 1100)[lod] * min(1.0, (d / 0.3) ** 1.5 + 0.25))
        rr = np.sqrt(rng.uniform(0, 1, n)) * 0.97
        aa = rng.uniform(0, 2 * math.pi, n)
        lumpa = 1 + 0.9 * (_fbm(np.cos(aa) * 1.3 + o[0], np.sin(aa) * 1.3 + o[1], 3, 3) - 0.5)
        x, y = 0.5 * d * rr * lumpa * np.cos(aa), 0.5 * d * rr * lumpa * np.sin(aa)
        z = hgt * (1 - rr ** 2.4) * (1 + 0.25 * (_fbm(x / d * 5 + o[0], y / d * 5 + o[1], 5, 3) - 0.5)) - 0.012
        nor = _unit(np.stack([x * hgt * 4 / d ** 2 * 2.4 * rr ** 0.4, y * hgt * 4 / d ** 2 * 2.4 * rr ** 0.4, np.ones(n)], -1))
        tn = _fbm(x / d * 3 + o[1], y / d * 3 + o[0], 9, 3)[:, None]
        tip = _shades(rng, n, [lit, gold, _c(0.30, 0.42, 0.10, 0.6)], [3, 1, 2], value=0.18)
        tip = np.where(tn > 0.62, _shades(rng, n, [gold, _c(0.42, 0.33, 0.14, 0.3)]), tip)
        _fuzz(g, rng, np.stack([x, y, z], -1), nor, (0.009, 0.017)[lod], tip, deep)


def _g_stone(g, rng, lod, P):
    """A stone: cut by a few planes and worn, lumpy, sunk into the ground, moss on top and lichen where it is dry."""
    size, rounded = P['size'], P.get('rounded', 0.4)
    lvl = max(0, (2 if size < 0.07 else 3 if size < 0.35 else 4) - lod)
    while lvl > 0 and 20 * 4**lvl > P['budget'][lod]:
        lvl -= 1
    V, F = _icosphere(lvl)
    ax = np.array([1.0, rng.uniform(0.6, 0.95), rng.uniform(0.5, 0.9) if size > 0.35 else rng.uniform(0.35, 0.75)])
    o = rng.uniform(0, 80, 3)
    inv = np.zeros(len(V))
    for i in range(int(rng.integers(5, 12))):                   # planes that cut it: a soft minimum keeps the edges worn
        nrm = _unit(rng.normal(0, 1, 3))
        dist = rng.uniform(0.62 + 0.3 * rounded, 0.98)
        inv = inv + np.maximum(V @ nrm, 0.02) ** 14 / dist ** 14
    r = (1.0 + inv) ** (-1.0 / 14)
    r = r * (1 + (0.34 - 0.2 * rounded) * (_fbm3(V * 1.4 + o, 3) - 0.5) + 0.07 * (_fbm3(V * 5.0 + o, 11) - 0.5))
    X = V * r[:, None] * ax * (size * 0.5)
    sink = rng.uniform(0.1, 0.3)
    z0, z1 = X[:, 2].min(), X[:, 2].max()
    X[:, 2] -= z0 + sink * (z1 - z0)
    nor = _unit(V / ax)
    moss = P.get('moss', 0.5) * rng.uniform(0.3, 1.25)
    hz = np.clip(X[:, 2] / max(z1 - z0, 1e-6), 0, 1)
    n1 = _fbm3(X / max(size, 0.05) * 2.2 + o, 21)
    n2 = _fbm3(X / max(size, 0.05) * 7.0 + o, 31)
    m = _smooth(nor[:, 2] + (n1 - 0.5) * 1.3 + moss - 1.0, 0.0, 0.5) * (0.4 + 0.6 * _smooth(size, 0.03, 0.25))
    col = np.zeros((len(X), 4))
    mosscol = _c(0.16, 0.22, 0.06) + (_c(0.30, 0.34, 0.10) - _c(0.16, 0.22, 0.06)) * n2[:, None]
    col[:] = mosscol
    col[:, 3] = m
    lich = _smooth(n2 + 0.35 * (1 - hz) - 0.25 * m, 0.62, 0.72) * (1 - m) * P.get('lichen', 0.6)   # pale crusts where no moss is
    lc = np.where((n1 > 0.52)[:, None], _c(0.62, 0.64, 0.56), _c(0.50, 0.52, 0.42))
    col[:, :3] = col[:, :3] * (1 - lich[:, None]) + lc[:, :3] * lich[:, None]
    col[:, 3] = np.maximum(col[:, 3], lich * 0.8)
    soil = _smooth(0.07 - X[:, 2] / max(size, 0.02) * 0.6 + (n2 - 0.5) * 0.05, 0.0, 0.07)          # earth up its foot
    col[:, :3] = col[:, :3] * (1 - soil[:, None]) + _c(0.13, 0.10, 0.07)[:3] * soil[:, None]
    col[:, 3] = np.maximum(col[:, 3], soil * 0.85)
    g.add(X, tris=F, col=col, mat=2)
    if lod == 0 and size > 0.12 and moss > 0:
        idx = np.flatnonzero(m > 0.55)
        if len(idx):
            shoots = min(2500, P['budget'][lod] - g.tris(), int(len(idx) * 14 * min(1.0, size)))
            pick = rng.choice(idx, shoots, replace=True)
            jit = rng.normal(0, size * 0.012, (len(pick), 3))
            _fuzz(g, rng, X[pick] + jit, nor[pick], 0.011, _shades(rng, len(pick), [_c(0.30, 0.40, 0.09, 0.6), _c(0.40, 0.42, 0.12, 0.6)]), _c(0.10, 0.15, 0.04, 0.2))


# ------------------------------------------------------------------ litter and dead wood
LEAVES = {  # shape of a fallen leaf and its colours, newest first; fallen leaves are brown long before they are gone
    'birch': dict(shape='ovate', aspect=0.72, serr=0.10, k=8, size=(0.035, 0.06), cols=[_c(0.62, 0.50, 0.20, 0.3), _c(0.50, 0.37, 0.17, 0.25), _c(0.36, 0.26, 0.14, 0.15), _c(0.24, 0.18, 0.12, 0.1)], w=[2, 3, 3, 3]),
    'oak': dict(shape='oval', aspect=0.55, lobes=4, lobe=0.42, k=16, size=(0.06, 0.10), cols=[_c(0.52, 0.39, 0.22, 0.25), _c(0.43, 0.30, 0.17, 0.2), _c(0.34, 0.24, 0.14, 0.15), _c(0.24, 0.17, 0.11, 0.1)], w=[2, 4, 3, 2]),
    'beech': dict(shape='oval', aspect=0.6, serr=0.04, k=8, size=(0.045, 0.075), cols=[_c(0.55, 0.33, 0.16, 0.25), _c(0.46, 0.27, 0.14, 0.2), _c(0.37, 0.22, 0.12, 0.15), _c(0.26, 0.17, 0.10, 0.1)], w=[3, 4, 3, 2]),
    'maple': dict(shape='heart', aspect=1.05, lobes=2, lobe=0.5, k=14, size=(0.06, 0.11), cols=[_c(0.66, 0.52, 0.20, 0.3), _c(0.58, 0.36, 0.15, 0.25), _c(0.44, 0.24, 0.12, 0.2), _c(0.32, 0.21, 0.12, 0.1)], w=[2, 3, 3, 3]),
}


def _g_litter(g, rng, lod, P):
    """Fallen leaves of one tree: a patch that lies in layers, some flat and matted, some dry and curled."""
    spec = LEAVES[P['leaf']]
    N = int(P.get('count', 26))
    n = max(1, int(round(N * (1.0, 0.7, 0.4)[lod])))
    rad = P['size'] * 0.5
    k = max(2, spec['k'] // (1, 2, 4)[lod])
    rr = rad * np.sqrt(rng.uniform(0, 1, N))[:n] * (0 if N == 1 else 1)
    a = rng.uniform(0, 2 * math.pi, N)[:n]
    curl = rng.uniform(0, 1, N)[:n] ** 2.6 * (1 - 0.8 * P['wet'])               # most lie flat; wet leaves all do
    ln = rng.uniform(spec['size'][0], spec['size'][1], N)[:n] * (1.0, 1.15, 1.5)[lod]
    yaw = rng.uniform(0, 2 * math.pi, N)[:n]
    col = _shades(rng, N, spec['cols'], spec['w'], value=0.16, hue=0.025)[:n]
    col[:, :3] *= (1 - 0.35 * P['wet'])
    order = rng.permutation(N)[:n] if N > 1 else np.zeros(1, int)
    for c in range(3 if lod < 2 else 1):                        # three states of curl share three leaf shapes
        sel = np.flatnonzero((np.minimum((curl * 3).astype(int), 2) == c) if lod < 2 else np.ones(n, bool))
        if not len(sel):
            continue
        cc = (0.2, 0.6, 1.25)[c] * (1 - 0.7 * P['wet'])
        leaf = _Leaf(spec['shape'], k, spec['aspect'], spec.get('serr', 0.0) if lod == 0 else 0.0, fold=(0.05, 0.2, 0.4)[c], curl=cc,
                     cup=(0.05, 0.25, 0.5)[c] * (1 - 0.7 * P['wet']), lobes=spec.get('lobes', 0), lobe=spec.get('lobe', 0.35), stalk=0.12,
                     twist=(0.0, 0.2, 0.5)[c] * (1 - 0.8 * P['wet']))
        lift = (0.05 + 0.04 * c) * (1 - 0.8 * P['wet'])            # a wet leaf is stuck down: it does not stand on its edge
        Y = np.stack([np.cos(yaw[sel]), np.sin(yaw[sel]), rng.normal(0, lift, len(sel))], -1)
        Nn = _unit(np.stack([rng.normal(0, 2 * lift, len(sel)), rng.normal(0, 2 * lift, len(sel)), np.ones(len(sel))], -1))
        pos = np.stack([rr[sel] * np.cos(a[sel]), rr[sel] * np.sin(a[sel]), 0.002 + 0.0012 * order[sel] * (1 if N > 1 else 0) + 0.004 * c], -1)
        _place(g, leaf, pos, Y, Nn, ln[sel], col[sel], edge_col=_c(0.20, 0.13, 0.08, 0.05), edge=rng.uniform(0.0, 0.5, len(sel)), vein=0.3)


def _g_needles(g, rng, lod, P):
    """Fallen needles: a patch of them lying every way, a few lifted, orange brown to grey, a few still green."""
    N = int(P.get('count', 170))
    n = max(4, int(N * LODF[lod]))
    rad = P['size'] * 0.5
    ln = P.get('needle', 0.05)
    r = rad * np.sqrt(rng.uniform(0, 1, N))[:n]
    a = rng.uniform(0, 2 * math.pi, N)[:n]
    p0 = np.stack([r * np.cos(a), r * np.sin(a), rng.uniform(0.001, 0.008, N)[:n]], 1)
    col = _shades(rng, N, [_c(0.46, 0.27, 0.12, 0.2), _c(0.52, 0.37, 0.20, 0.2), _c(0.34, 0.27, 0.20, 0.1), _c(0.25, 0.16, 0.09, 0.1), GREEN['mid']],
                  [4, 2, 3, 3, 0.2], value=0.15)[:n]
    col[:, :3] *= (1 - 0.3 * P['wet'])
    lift = np.where(rng.uniform(0, 1, N)[:n] < 0.12, rng.uniform(0.2, 0.9, N)[:n], rng.uniform(0.0, 0.08, N)[:n])
    _strips(g, p0, rng.uniform(0, 2 * math.pi, N)[:n], math.pi / 2 - lift, rng.uniform(-0.1, 0.3, N)[:n], ln * rng.uniform(0.6, 1.2, N)[:n],
            0.0013 * LODW[lod], 1 if lod else 2, col, col, tip=0.35, lie=0.0008)


def _g_cone(g, rng, lod, P):
    """A fallen cone lying on its side: scales in spirals, long and closed (spruce) or short and open (pine)."""
    L = P['size']
    pine = P.get('pine', False)
    R = L * (0.36 if pine else 0.16)
    n = int((46 if pine else 96) * (1.0, 0.5, 0.0)[lod])
    k = (9, 6, 4)[lod]
    t = np.linspace(0, 1, k)
    prof = (np.sin(math.pi * t ** (0.7 if pine else 0.8)) ** 0.7) * (0.55 if lod < 2 else 1.0) + 0.04
    axis = np.stack([(t - 0.5) * L, np.zeros(k), np.full(k, R)], -1)
    c0, c1 = _c(0.25, 0.17, 0.11), _c(0.42, 0.31, 0.20)
    _tubes(g, axis[None], (prof * R)[None], (7, 5, 4)[lod], c0 if lod < 2 else (c0 + c1) / 2, mat=1)
    if n:
        u = (np.arange(n) + 0.5) / n
        phi = np.arange(n) * 2.39996
        pr = np.sin(math.pi * u ** (0.7 if pine else 0.8)) ** 0.7 * R * 0.6
        cen = np.stack([(u - 0.5) * L, pr * np.cos(phi), R + pr * np.sin(phi)], -1)
        radial = np.stack([np.zeros(n), np.cos(phi), np.sin(phi)], -1)
        open_ = (1.1 if pine else 0.45) * rng.uniform(0.7, 1.3, n)
        Y = _unit(np.stack([np.full(n, 1.0), np.zeros(n), np.zeros(n)], -1) * np.cos(open_)[:, None] + radial * np.sin(open_)[:, None])
        leaf = _Leaf('oval', 2 if lod else 3, 1.05, fold=-0.25, stalk=0.02)
        sc = L * (0.2 if pine else 0.115) * (0.6 + 0.4 * np.sin(math.pi * u)) * (1.0, 1.5, 1)[lod]
        _place(g, leaf, cen, Y, radial, sc, _shades(rng, n, [c0, c1], value=0.1), tip_col=_c(0.52, 0.42, 0.29), vein=0.0, mat=1)


def _g_twig(g, rng, lod, P):
    """A fallen twig with a fork or two, grey brown, pale where the bark is off, lying on the ground."""
    L = P['size']
    k = (7, 5, 3)[lod]
    sides = (5, 4, 3)[lod]
    r0 = L * rng.uniform(0.012, 0.022)
    t = np.linspace(0, 1, k)
    bend = rng.normal(0, 0.25, 2)
    main = np.stack([(t - 0.5) * L, L * (bend[0] * (t - 0.5) ** 2 + 0.05 * np.sin(t * 9 + bend[1] * 9)), r0 + 0.01 * L * np.abs(np.sin(t * 5 + bend[0] * 7))], -1)
    c0 = _shades(rng, 1, [_c(0.26, 0.21, 0.16), _c(0.34, 0.27, 0.20), _c(0.20, 0.16, 0.12)], value=0.15)[0]
    colk = np.repeat(c0[None, :], k, 0)
    bare = rng.uniform(0, 1, k) < 0.2
    colk[bare] = _c(0.62, 0.52, 0.38)
    _tubes(g, main[None], (r0 * np.linspace(1.0, 0.45, k))[None], sides, colk[None], mat=1)
    for i in range(int(rng.integers(1, 4)) if lod < 2 else 1):
        j = int(rng.integers(1, k - 1))
        ang = rng.choice([-1, 1]) * rng.uniform(0.5, 1.1)
        d = main[min(j + 1, k - 1)] - main[j - 1]
        d = _unit(np.array([d[0] * math.cos(ang) - d[1] * math.sin(ang), d[0] * math.sin(ang) + d[1] * math.cos(ang), 0.0]))
        bl = L * rng.uniform(0.2, 0.5)
        kk = max(2, k - 2)
        tt = np.linspace(0, 1, kk)
        br = main[j][None, :] + d[None, :] * (tt * bl)[:, None]
        br[:, 2] = main[j, 2] * (1 - tt) + (r0 * 0.4 + rng.uniform(0, 0.03) * bl) * tt
        _tubes(g, br[None], (r0 * 0.6 * np.linspace(1.0, 0.3, kk))[None], sides, c0, mat=1)


# ------------------------------------------------------------------ leaves on stems
def _along(P, u):
    """Points and directions at shares u of the length of one line P (k, 3)."""
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    x = np.asarray(u, float) * s[-1]
    pos = np.stack([np.interp(x, s, P[:, i]) for i in range(3)], -1)
    j = np.clip(np.searchsorted(s, x, side='right') - 1, 0, len(P) - 2)
    return pos, _unit(P[j + 1] - P[j])


def _on(st, idx, u):
    """Points and directions on many lines st (n, k, 3): on line idx[i] at the share u[i] of its points."""
    k = st.shape[1]
    t = np.clip(np.asarray(u, float), 0, 1) * (k - 1)
    j = np.minimum(t.astype(int), k - 2)
    f = (t - j)[:, None]
    a, b = st[idx, j], st[idx, j + 1]
    return a * (1 - f) + b * f, _unit(b - a)


def _frames(pos, tan, phi, elev, droop):
    """For leaves that leave a stem at pos (direction tan) around it at the angle phi: which way each points (Y),
    where its upper face looks (N), and the way out from the stem. elev: how far it points along the stem."""
    ref = np.where(np.abs(tan[:, 2:3]) > 0.92, np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]))
    a = _unit(np.cross(tan, ref))
    b = np.cross(tan, a)
    rad = np.cos(phi)[:, None] * a + np.sin(phi)[:, None] * b
    e = np.broadcast_to(np.asarray(elev, float), (len(pos),))[:, None]
    dr = np.broadcast_to(np.asarray(droop, float), (len(pos),))[:, None]
    Y = _unit(rad * np.cos(e) + tan * np.sin(e) + np.array([0.0, 0.0, -1.0]) * dr)
    N = _unit(tan * np.cos(e) - rad * np.sin(e) + np.array([0.0, 0.0, 0.4]))
    return Y, N, rad


def _clamp_from(g, start, rng, lo=0.004, hi=0.03):
    """Lay everything added since `start` on the ground: nothing of it may be lower than a few millimetres."""
    for v in g.v[start:]:
        v[:, 2] = np.maximum(v[:, 2], lo + (hi - lo) * _vnoise(v[:, 0] * 14.0, v[:, 1] * 14.0, 4))
    low = min(float(v[:, 2].min()) for v in g.v[start:])         # ... and its lowest point touches it
    for v in g.v[start:]:
        v[:, 2] -= low - lo


GOLD, RUSSET = _c(0.70, 0.52, 0.16, 0.5), _c(0.52, 0.28, 0.11, 0.3)
DEADBROWN, GREYBROWN = _c(0.36, 0.23, 0.12, 0.15), _c(0.40, 0.33, 0.26, 0.1)
BARK = [_c(0.27, 0.22, 0.17), _c(0.33, 0.27, 0.21), _c(0.20, 0.17, 0.14)]


def _season_cols(rng, n, season, dry=0.0, greens=None):
    """Colours of n leaves by the time of year: 'summer' green with a few brown, 'autumn' gold to russet with some
    green left, 'winter' dead."""
    greens = greens or [GREEN['fresh'], GREEN['mid'], GREEN['deep']]
    if season == 'winter':
        return _shades(rng, n, [RUSSET, DEADBROWN, GREYBROWN], [2, 3, 2])
    if season == 'autumn':
        return _shades(rng, n, [GOLD, RUSSET, DEADBROWN, GREEN['yellow'], GREEN['mid']], [3, 3, 1.5, 1.5, 0.7])
    c = _shades(rng, n, greens, value=0.14)
    brown = rng.uniform(0, 1, n) < 0.05 + 0.4 * dry
    return np.where(brown[:, None], _shades(rng, n, [GOLD, RUSSET, GREEN['yellow']]), c)


# ------------------------------------------------------------------ ferns
def _bracken_frond(g, rng, lod, base, az, h, season, flat=False, budget=None):
    """One frond of bracken: a bare stalk, then a three-cornered blade held nearly level, pinnae in pairs, each
    with its own pairs of toothed pinnules (level 0), or as one toothed leaflet (levels 1 and 2)."""
    k = 14
    aut = {'summer': 0.0, 'autumn': 0.5, 'winter': 1.0}[season]
    tilt, bend = rng.uniform(0.03, 0.2), rng.uniform(1.0, 1.4) + 0.3 * aut
    if flat:
        tilt, bend = rng.uniform(1.2, 1.5), rng.uniform(0.0, 0.25)
    R = _arch(np.asarray(base, float)[None], az, tilt, bend, h * 1.3 + ROOT_M, k, power=2.0 if flat else 0.9)[0]
    stem = _shades(rng, 1, [GREEN['pale'], GREEN['straw']] if season == 'summer' else [GREEN['straw'], RUSSET, DEADBROWN])[0]
    stem[3] = 0.0
    _tubes(g, R[None], (0.0042 * h * np.linspace(1.0, 0.22, k) * LODW[lod] ** 0.5)[None], (5, 4, 3)[lod], stem, mat=0)
    npair = (12, 9, 6)[lod]
    u = 0.36 + 0.62 * (np.arange(npair) + 0.5) / npair
    v = (u - 0.36) / 0.64
    Lp = h * 0.44 * (1 - v) ** 0.9 + 0.02
    pos, T = _along(R, u)
    S = np.array([-math.sin(az), math.cos(az), 0.0])
    Nf = _unit(np.cross(T, S))
    narrow = 1.0 - 0.4 * aut                                     # dead pinnules curl and look thinner
    droop = 0.18 + 0.3 * aut
    for sgn in (-1.0, 1.0):
        d = _unit(sgn * S[None, :] * math.cos(0.3) + T * math.sin(0.3) + np.array([0.0, 0.0, -droop]) + rng.normal(0, 0.12, (npair, 3)))
        # no two pinnae lie in one plane: a frond that is flat reads as a grid when it is seen from its edge
        roll = rng.normal(0, 0.45, npair)
        Np = _unit(Nf * np.cos(roll)[:, None] + _unit(np.cross(Nf, d)) * np.sin(roll)[:, None])
        if lod > 0:
            # as wide as the gap to the next pair and no wider: toothed leaflets that lie over each other read as a net
            leaf = _Leaf('pinna', (14, 5)[lod - 1], (0.4, 0.56)[lod - 1] * narrow, serr=(0.2, 0.0)[lod - 1], fold=0.08, curl=0.5 + aut, stalk=0.02)
            _place(g, leaf, pos, d, Np + rng.normal(0, 0.1, (npair, 3)), Lp * rng.uniform(0.9, 1.1, npair), _season_cols(rng, npair, season))
            continue
        cnt = np.clip((Lp / 0.024).astype(int), 3, 15)
        leaf = _Leaf('pinna', 6, 0.5 * narrow, serr=0.24, fold=0.06 + 0.3 * aut, curl=0.6 + 1.2 * aut, stalk=0.02)
        # Reserve the stalk and both rows of ribs. Each position adds two
        # pinnules on each side of the frond. Thin the fullest pairs first.
        ribs = 2 * npair * 2 * 3 * 2
        allowed = (budget - (k - 1) * 5 * 2 - ribs) // (4 * leaf.tris) if budget else int(cnt.sum())
        while cnt.sum() > allowed:
            cnt[cnt.argmax()] -= 1
        idx = np.repeat(np.arange(npair), cnt)
        w = np.concatenate([(np.arange(c) + 0.7) / (c + 0.2) for c in cnt])
        w = np.clip(w + rng.normal(0, 0.012, len(w)), 0.02, 1.0)
        p = pos[idx] + d[idx] * (w * Lp[idx])[:, None]
        p[:, 2] -= (0.14 + 0.2 * aut) * Lp[idx] * w ** 2
        q = np.cross(Np[idx], d[idx])
        ll = 0.3 * Lp[idx] * (1 - w) ** 0.6 * (0.6 + 0.4 * np.minimum(1.0, w * 5))
        # pinnules wide enough to close the blade: with gaps between them a frond reads as a net from two metres
        cols = _season_cols(rng, len(idx), season)
        frond_tone = _season_cols(rng, 1, season)[0]             # a frond turns as a whole, its pinnules a little apart
        cols = 0.55 * cols + 0.45 * frond_tone
        for s2 in (-1.0, 1.0):
            Y = _unit(s2 * q * math.cos(0.35) + d[idx] * math.sin(0.35) + rng.normal(0, 0.09, (len(idx), 3)) + np.array([0, 0, -0.1 - 0.3 * aut]))
            _place(g, leaf, p, Y, Np[idx] + rng.normal(0, 0.4, (len(idx), 3)), ll * rng.uniform(0.85, 1.15, len(idx)), cols,
                   edge_col=RUSSET, edge=rng.uniform(0, 0.5 + 0.5 * aut, len(idx)))
        mid = np.stack([pos, pos + d * (Lp * 0.5)[:, None], pos + d * Lp[:, None]], 1)
        mid[:, 1, 2] -= (0.14 + 0.2 * aut) * Lp * 0.25
        mid[:, 2, 2] -= (0.14 + 0.2 * aut) * Lp
        _tubes(g, mid, 0.0011 * h * np.array([1.0, 0.7, 0.3])[None, :] * np.ones((npair, 1)), 3, stem, mat=0)


def _g_bracken(g, rng, lod, P):
    """Bracken: one or two tall fronds from the ground. season='autumn' turns it gold and russet, 'winter' dead brown."""
    h, season = P['size'], P.get('season', 'summer')
    fronds = 1 + int(rng.uniform(0, 1) < 0.5)
    for i in range(fronds):
        az = rng.uniform(0, 2 * math.pi)
        _bracken_frond(g, rng, lod, (0.1 * i * math.cos(az), 0.1 * i * math.sin(az), -ROOT_M), az,
                       h * rng.uniform(0.75, 1.0) * (1.0, 0.8)[i], season, budget=P['budget'][lod] // fronds)


def _g_deadbracken(g, rng, lod, P):
    """Last year's bracken: brown fronds collapsed on each other and on the ground."""
    h = P['size']
    start = len(g.v)
    for i in range((int(rng.integers(3, 6)), 3, 2)[lod]):       # dead pinnules have curled up: toothed leaflets are enough
        az = rng.uniform(0, 2 * math.pi)
        _bracken_frond(g, rng, (1, 2, 2)[lod], (rng.normal(0, 0.12), rng.normal(0, 0.12), 0.01 + 0.012 * i), az, h * rng.uniform(0.7, 1.0), 'winter', flat=True)
    _clamp_from(g, start, rng, 0.004, 0.05)


def _g_fern(g, rng, lod, P):
    """A low fern: a rosette of arching fronds from one crown, each a long blade of toothed pinnae."""
    h, season = P['size'], P.get('season', 'summer')
    nf = max(3, int(rng.integers(6, 11) * (1.0, 0.8, 0.6)[lod]))
    az0 = rng.uniform(0, 2 * math.pi)
    for i in range(nf):
        az = az0 + i * 2.39996 + rng.normal(0, 0.2)
        fl = h * rng.uniform(0.95, 1.5)
        k = (10, 7, 5)[lod]
        R = _arch(np.array([[0.02 * math.cos(az), 0.02 * math.sin(az), -ROOT_M]]), az, rng.uniform(0.3, 0.7), rng.uniform(0.8, 1.5), fl + ROOT_M, k, power=1.6)[0]
        stem = _shades(rng, 1, [GREEN['pale'], GREEN['tan']])[0]
        stem[3] = 0.0
        _tubes(g, R[None], (0.0028 * np.linspace(1.0, 0.25, k) * LODW[lod] ** 0.5)[None], (4, 3, 3)[lod], stem, mat=0)
        if lod == 2:
            leaf = _Leaf('lance', 8, 0.3, serr=0.5, fold=0.05, stalk=0.12)
            d = _unit(R[-1] - R[0])
            S = np.array([-math.sin(az), math.cos(az), 0.0])
            _place(g, leaf, R[0][None], d[None], np.cross(d, S)[None], fl * 0.93, _season_cols(rng, 1, season))
            continue
        npair = (27, 12)[lod]
        u = 0.14 + 0.84 * (np.arange(npair) + 0.5) / npair
        v = (u - 0.14) / 0.86
        Lp = fl * 0.17 * np.sin(math.pi * (0.1 + 0.88 * v)) ** 0.75 + 0.008
        leaf = _Leaf('pinna', (5, 3)[lod], 0.26 * (1.0, 2.0)[lod], serr=(0.28, 0.2)[lod], fold=0.1, curl=0.7, stalk=0.02)
        pos, T = _along(R, u)
        S = np.array([-math.sin(az), math.cos(az), 0.0])
        Nf = _unit(np.cross(T, S))
        tone = _season_cols(rng, 1, season)[0]
        for sgn in (-1.0, 1.0):
            d = _unit(sgn * S[None, :] * math.cos(0.25) + T * math.sin(0.25) + np.array([0.0, 0.0, -0.12]) + rng.normal(0, 0.05, (npair, 3)))
            _place(g, leaf, pos, d, Nf + rng.normal(0, 0.1, (npair, 3)), Lp * rng.uniform(0.9, 1.1, npair), 0.5 * _season_cols(rng, npair, season) + 0.5 * tone,
                   edge_col=RUSSET, edge=rng.uniform(0, 0.4, npair))


# ------------------------------------------------------------------ low woody shrubs
def _g_heather(g, rng, lod, P):
    """Heather: many wiry stems from one root, each with upright side shoots; tiny leaves make every shoot a
    green spike, flowers along the tops (flower= 0..1)."""
    h = P['size']
    N = 80
    n = max(8, int(N * LODF[lod]))
    az = rng.uniform(0, 2 * math.pi, N)
    rad = 0.12 * h * np.sqrt(rng.uniform(0, 1, N))
    p0 = np.stack([rad * np.cos(az), rad * np.sin(az), np.full(N, -ROOT_M)], 1)
    k = (6, 4, 3)[lod]
    tilt = rng.uniform(0.1, 1.15, N) ** 1.3
    st = _arch(p0[:n], (az + rng.normal(0, 0.5, N))[:n], tilt[:n], (-0.7 * tilt * rng.uniform(0.3, 1.0, N))[:n], (h * rng.uniform(0.7, 1.1, N) + ROOT_M)[:n], k, power=1.2)
    st[:, 1:, 2] = np.maximum(st[:, 1:, 2], 0.01)
    barkc = _shades(rng, N, [_c(0.36, 0.29, 0.22), _c(0.30, 0.25, 0.19)])[:n]
    _tubes(g, st, 0.0021 * LODW[lod] * np.linspace(1.0, 0.4, k)[None, :] * np.ones((n, 1)), 3, barkc, mat=1)
    # out of flower a heath is dark green and brown; in flower only the upper ends of some shoots are pink, and
    # last year's flowers stay on as rust-brown spikes
    flower = P.get('flower', 0.5) * rng.uniform(0.3, 1.3)
    leafc, tipc = _c(0.15, 0.22, 0.09, 0.4), _c(0.27, 0.36, 0.13, 0.6)
    pink = [_c(0.62, 0.36, 0.56, 0.7), _c(0.52, 0.28, 0.46, 0.7), _c(0.70, 0.48, 0.62, 0.7), _c(0.40, 0.26, 0.17, 0.3)]
    if lod == 2:
        idx = np.arange(n)
        pos, tan = _on(st, idx, np.full(n, 0.4))
        top = np.where((rng.uniform(0, 1, (n, 1)) < flower), _shades(rng, n, pink), tipc)
        _strips(g, pos, az[:n], tilt[:n] * 0.6, 0.0, h * 0.6, 0.05, 1, leafc, tipc, top, tip=0.5)
        return
    ns = n * (4, 2)[lod]                                         # side shoots: short, upright, from the upper half
    si = rng.integers(0, n, ns)
    sp, stan = _on(st, si, rng.uniform(0.3, 0.92, ns))
    sh = _arch(sp, rng.uniform(0, 6.28, ns), rng.uniform(0.1, 0.7, ns), rng.uniform(-0.5, 0.0, ns), h * rng.uniform(0.15, 0.38, ns), 3, power=1.0)
    # a shoot clothed in its tiny leaves is a green cord, thicker than the twig inside it
    cord = np.where(rng.uniform(0, 1, (ns, 1)) < flower * 0.7, _shades(rng, ns, pink), _shades(rng, ns, [leafc, tipc], value=0.15))
    _tubes(g, sh, 0.0026 * LODW[lod] * np.array([0.7, 1.0, 0.5])[None, :] * np.ones((ns, 1)), 3, cord, mat=0)
    for lines, per, lo in ((st, (26, 12)[lod], 0.45), (sh, (14, 10)[lod], 0.1)):
        m = len(lines)
        idx = np.repeat(np.arange(m), per)
        uu = rng.uniform(lo, 1.0, len(idx))
        pos, tan = _on(lines, idx, uu)
        pos = pos + rng.normal(0, 0.004 + 0.004 * lod, pos.shape)
        fl = (uu > 0.62) & (rng.uniform(0, 1, len(idx)) < flower * 1.3)
        tips = np.where(fl[:, None], _shades(rng, len(idx), pink), _shades(rng, len(idx), [tipc, leafc], value=0.15))
        _fuzz(g, rng, pos, tan * 1.6 + rng.normal(0, 0.4, pos.shape), (0.011, 0.022)[lod], tips, leafc)


def _g_bilberry(g, rng, lod, P):
    """Bilberry: a low bush of thin green angled stems with small oval leaves; red in autumn."""
    h, season = P['size'], P.get('season', 'summer')
    N = 24
    n = max(5, int(N * (1.0, 0.6, 0.35)[lod]))
    az = rng.uniform(0, 2 * math.pi, N)
    rad = 0.1 * h * np.sqrt(rng.uniform(0, 1, N))
    p0 = np.stack([rad * np.cos(az), rad * np.sin(az), np.full(N, -ROOT_M)], 1)
    k = (6, 4, 3)[lod]
    sway = np.cumsum(rng.normal(0, 0.012, (N, k)), 1)[:n] * h / 0.3
    st = _arch(p0[:n], (az + rng.normal(0, 0.5, N))[:n], rng.uniform(0.1, 0.8, N)[:n], rng.uniform(-0.3, 0.3, N)[:n], (h * rng.uniform(0.6, 1.1, N) + ROOT_M)[:n], k, sway=sway)
    stc = _c(0.30, 0.40, 0.17, 0.0)
    _tubes(g, st, 0.0016 * LODW[lod] * np.linspace(1.0, 0.5, k)[None, :] * np.ones((n, 1)), 3, stc, mat=0)
    per = (18, 9, 5)[lod]
    idx = np.repeat(np.arange(n), per)
    uu = rng.uniform(0.25, 1.0, len(idx))
    pos, tan = _on(st, idx, uu)
    Y, Nn, radv = _frames(pos, tan, rng.uniform(0, 2 * math.pi, len(idx)), rng.uniform(0.2, 0.8, len(idx)), 0.1)
    greens = [_c(0.28, 0.42, 0.14, 0.85), _c(0.22, 0.36, 0.13, 0.8), _c(0.36, 0.48, 0.18, 0.9)]
    cols = _season_cols(rng, len(idx), season, P['dry'], greens)
    if season == 'autumn':
        cols = _shades(rng, len(idx), [_c(0.62, 0.16, 0.10, 0.6), _c(0.72, 0.36, 0.12, 0.6), _c(0.40, 0.42, 0.15, 0.7)], [3, 2, 1])
    leaf = _Leaf('ovate', (3, 2, 1)[lod], 0.62, fold=0.1, stalk=0.06)
    _place(g, leaf, pos, Y, Nn, rng.uniform(0.014, 0.024, len(idx)) * (h / 0.3) ** 0.4 * (1.0, 1.5, 2.3)[lod], cols)


# ------------------------------------------------------------------ herbs
def _g_nettle(g, rng, lod, P):
    """Nettles: a clump of upright square stems, toothed heart-shaped leaves in facing pairs that droop, tassels of flowers."""
    h = P['size']
    N = 11
    n = max(2, int(rng.integers(5, N + 1) * (1.0, 0.6, 0.35)[lod]))
    az = rng.uniform(0, 2 * math.pi, N)[:n]
    rad = 0.14 * h * np.sqrt(rng.uniform(0, 1, N))[:n]
    p0 = np.stack([rad * np.cos(az), rad * np.sin(az), np.full(n, -ROOT_M)], 1)
    k = (8, 5, 3)[lod]
    hh = h * rng.uniform(0.6, 1.0, N)[:n]
    st = _arch(p0, az + rng.normal(0, 0.8, N)[:n], rng.uniform(0.02, 0.22, N)[:n], rng.uniform(0.0, 0.45, N)[:n], hh + ROOT_M, k, power=2.0)
    stc = _shades(rng, N, [_c(0.26, 0.36, 0.14, 0.0), _c(0.33, 0.26, 0.20, 0.0)], value=0.08)[:n]
    stc[:, 3] = 0.0
    _tubes(g, st, 0.0032 * LODW[lod] ** 0.6 * np.linspace(1.0, 0.4, k)[None, :] * np.ones((n, 1)), 4, stc, mat=0)
    m = (11, 6, 3)[lod]
    idx = np.repeat(np.arange(n), m * 2)
    j = np.tile(np.repeat(np.arange(m), 2), n)
    uu = 0.14 + 0.85 * j / (m - 1) + np.repeat(rng.uniform(-0.02, 0.0, n * m), 2)
    phi = np.repeat(rng.uniform(0, 6.28, n), m * 2) + j * (math.pi / 2) + np.tile([0.0, math.pi], n * m)
    pos, tan = _on(st, idx, uu)
    Y, Nn, radv = _frames(pos, tan, phi, rng.uniform(-0.15, 0.25, len(idx)), rng.uniform(0.35, 0.75, len(idx)))
    size = (0.035 + 0.075 * np.sin(math.pi * np.clip(uu * 0.9, 0, 1) ** 0.8)) * (h / 0.9) ** 0.5 * (1.0, 1.25, 1.8)[lod]
    cols = _season_cols(rng, len(idx), P.get('season', 'summer'), P['dry'], [_c(0.20, 0.33, 0.11, 0.8), _c(0.25, 0.38, 0.13, 0.85), _c(0.16, 0.27, 0.10, 0.7)])
    cols = np.where(((uu < 0.3) & (rng.uniform(0, 1, len(idx)) < 0.4))[:, None], _shades(rng, len(idx), [GREEN['yellow'], GOLD]), cols)
    leaf = _Leaf('heart', (6, 3, 1)[lod], 0.66, serr=(0.16, 0.1, 0.0)[lod], fold=0.14, curl=0.5, stalk=0.14)
    _place(g, leaf, pos + radv * 0.004, Y, Nn, size, cols)
    if lod == 0:                                                 # strings of small green flowers hanging from the upper leaf joints
        top = uu > 0.55
        fp = np.repeat(pos[top], 3, 0) + rng.normal(0, 0.006, (int(top.sum()) * 3, 3))
        _strips(g, fp, rng.uniform(0, 6.28, len(fp)), rng.uniform(1.7, 2.7, len(fp)), 0.5, rng.uniform(0.025, 0.055, len(fp)), 0.0022, 2,
                _c(0.42, 0.50, 0.26, 0.5), _c(0.50, 0.55, 0.32, 0.5))


def _g_dock(g, rng, lod, P):
    """Dock: a rosette of long wavy leaves on the ground and one to three stalks of rust-brown seed."""
    h = P['size']
    nl = max(3, int(rng.integers(6, 11) * (1.0, 0.7, 0.5)[lod]))
    phi = rng.uniform(0, 2 * math.pi) + np.arange(nl) * 2.39996
    e = rng.uniform(0.15, 0.95, nl)
    Y = np.stack([np.cos(phi) * np.cos(e), np.sin(phi) * np.cos(e), np.sin(e)], -1)
    Nn = np.stack([-np.cos(phi) * np.sin(e), -np.sin(phi) * np.sin(e), np.cos(e)], -1)
    leaf = _Leaf('lance', (10, 5, 3)[lod], 0.3, serr=(0.07, 0.0, 0.0)[lod], fold=0.2, curl=1.0, stalk=0.22)
    cols = _season_cols(rng, nl, 'summer', P['dry'], [_c(0.22, 0.36, 0.12, 0.8), _c(0.28, 0.40, 0.14, 0.85)])
    _place(g, leaf, np.tile([0.0, 0.0, -0.01], (nl, 1)), Y, Nn, rng.uniform(0.2, 0.38, nl) * (h / 0.9) ** 0.5, cols,
           edge_col=_c(0.42, 0.16, 0.10, 0.3), edge=rng.uniform(0, 0.8, nl))
    ns = int(rng.integers(1, 4))
    az = rng.uniform(0, 2 * math.pi, ns)
    k = (8, 5, 3)[lod]
    st = _arch(np.tile([0.0, 0.0, -ROOT_M], (ns, 1)), az, rng.uniform(0.03, 0.3, ns), rng.uniform(0.0, 0.3, ns), h * rng.uniform(0.7, 1.0, ns) + ROOT_M, k, power=2.0)
    rust = [_c(0.45, 0.22, 0.10, 0.1), _c(0.36, 0.16, 0.08, 0.1), _c(0.55, 0.30, 0.13, 0.1)]
    stc = _shades(rng, ns, [_c(0.45, 0.30, 0.16, 0.0), _c(0.36, 0.38, 0.18, 0.0)])
    stc[:, 3] = 0.0
    _tubes(g, st, 0.004 * LODW[lod] ** 0.6 * np.linspace(1.0, 0.35, k)[None, :] * np.ones((ns, 1)), 4, stc, mat=0)
    nb = 7
    idx = np.repeat(np.arange(ns), nb)
    ub = rng.uniform(0.45, 0.95, len(idx))
    bp, bt = _on(st, idx, ub)
    bl = h * rng.uniform(0.1, 0.26, len(idx)) * (1.2 - ub)
    br = _arch(bp, rng.uniform(0, 6.28, len(idx)), rng.uniform(0.35, 0.8, len(idx)), rng.uniform(-0.4, 0.0, len(idx)), bl, 4)
    if lod < 2:
        _tubes(g, br, 0.0016 * LODW[lod] * np.ones((len(idx), 4)), 3, np.repeat(stc, nb, 0), mat=0)
        per = (90, 26)[lod]
        allst = np.concatenate([br, st[:, -4:, :] if k >= 4 else br[:ns]])
        si = np.repeat(np.arange(len(allst)), per)
        sp, stn = _on(allst, si, rng.uniform(0.1, 1.0, len(si)))
        _fuzz(g, rng, sp + rng.normal(0, 0.006, sp.shape), rng.normal(0, 1, sp.shape), (0.008, 0.015)[lod], _shades(rng, len(si), rust), _c(0.25, 0.12, 0.06, 0.0))
    else:
        _strips(g, bp, rng.uniform(0, 6.28, len(idx)), rng.uniform(0.3, 0.7, len(idx)), -0.2, bl, 0.022, 1, rust[1], rust[0], tip=0.5)


def _g_umbel(g, rng, lod, P):
    """A tall weed in flower or seed: ribbed hollow stalks that fork, each fork ending in an umbrella of rays with a
    small umbrella of seeds on every ray. By default it is green with cream flowers."""
    h, season = P['size'], P.get('season', 'summer')
    green = season == 'summer'
    ns = int(rng.integers(1, 4))
    az = rng.uniform(0, 2 * math.pi, ns)
    k = (8, 5, 3)[lod]
    st = _arch(np.stack([0.03 * np.cos(az), 0.03 * np.sin(az), np.full(ns, -ROOT_M)], 1), az, rng.uniform(0.02, 0.2, ns), rng.uniform(0.0, 0.3, ns),
               h * rng.uniform(0.75, 1.0, ns) + ROOT_M, k, power=2.0)
    stc = _shades(rng, ns, [_c(0.30, 0.42, 0.16, 0.0), _c(0.40, 0.30, 0.30, 0.0)] if green else [_c(0.52, 0.42, 0.26, 0.0), _c(0.40, 0.30, 0.18, 0.0), _c(0.60, 0.52, 0.36, 0.0)])
    stc[:, 3] = 0.0
    _tubes(g, st, 0.0065 * (h / 1.3) * LODW[lod] ** 0.5 * np.linspace(1.0, 0.4, k)[None, :] * np.ones((ns, 1)), (6, 4, 3)[lod], stc, mat=0)
    nb = 3
    idx = np.repeat(np.arange(ns), nb)
    bp, bt = _on(st, idx, rng.uniform(0.45, 0.85, len(idx)))
    br = _arch(bp, rng.uniform(0, 6.28, len(idx)), rng.uniform(0.4, 0.9, len(idx)), rng.uniform(-0.6, -0.2, len(idx)), h * rng.uniform(0.15, 0.32, len(idx)), 4)
    _tubes(g, br, 0.003 * (h / 1.3) * LODW[lod] ** 0.5 * np.linspace(1.0, 0.5, 4)[None, :] * np.ones((len(idx), 1)), (4, 3, 3)[lod], np.repeat(stc, nb, 0), mat=0)
    tips = np.concatenate([st[:, -1], br[:, -1]])
    tcol = np.concatenate([stc, np.repeat(stc, nb, 0)])
    big = np.concatenate([np.ones(ns), 0.7 * np.ones(len(idx))]) * (h / 1.3)
    seedc = [_c(0.86, 0.85, 0.74, 0.6), _c(0.78, 0.80, 0.66, 0.6)] if green else [_c(0.33, 0.24, 0.14, 0.1), _c(0.45, 0.35, 0.22, 0.1), _c(0.24, 0.18, 0.11, 0.1)]
    nr = (15, 8, 0)[lod]
    if nr:
        ti = np.repeat(np.arange(len(tips)), nr)
        raz = rng.uniform(0, 2 * math.pi, len(ti))
        rt = rng.uniform(0.15, 1.2 if green else 0.9, len(ti))
        rl = rng.uniform(0.05, 0.1, len(ti)) * big[ti]
        rays = _arch(tips[ti], raz, rt, rng.uniform(-0.4, 0.0, len(ti)), rl, 3)
        _tubes(g, rays, 0.0009 * LODW[lod] * np.ones((len(ti), 3)), 3, tcol[ti], mat=0)
        ne = (9, 3)[lod]
        ep = np.repeat(rays[:, -1], ne, 0)
        ea, et = rng.uniform(0, 2 * math.pi, len(ep)), rng.uniform(0.1, 1.25, len(ep))
        el = rng.uniform(0.012, 0.024, len(ep)) * np.repeat(big[ti], ne) * (1.0, 1.5)[lod]
        if lod == 0:
            _strips(g, ep, ea, et, 0.0, el, 0.0008, 1, np.repeat(tcol[ti], ne, 0), np.repeat(tcol[ti], ne, 0), tip=0.8)
        end = ep + el[:, None] * np.stack([np.sin(et) * np.cos(ea), np.sin(et) * np.sin(ea), np.cos(et)], -1)
        _fuzz(g, rng, end, np.stack([np.sin(et) * np.cos(ea), np.sin(et) * np.sin(ea), np.cos(et)], -1), (0.006, 0.012)[lod] * (1.6 if green else 1.0),
              _shades(rng, len(end), seedc), _shades(rng, len(end), seedc))
    else:                                                        # far: each umbrella a few flat slivers
        ti = np.repeat(np.arange(len(tips)), 5)
        _strips(g, tips[ti], rng.uniform(0, 6.28, len(ti)), rng.uniform(0.9, 1.4, len(ti)), -0.3, 0.09 * big[ti], 0.05 * big[ti], 1,
                tcol[ti], _shades(rng, len(ti), seedc), tip=0.7)
    if green and lod < 2:                                        # its leaves, cut like a fern's
        for i in range(ns * 2):
            a2 = rng.uniform(0, 6.28)
            R = _arch(np.array([[0.0, 0.0, 0.0]]), a2, rng.uniform(0.7, 1.1), 0.5, h * 0.35, 6)[0]
            u = 0.3 + 0.65 * (np.arange(6) + 0.5) / 6
            pos, T = _along(R, u)
            S = np.array([-math.sin(a2), math.cos(a2), 0.0])
            leaf = _Leaf('pinna', 6 if lod == 0 else 3, 0.5, serr=0.5, fold=0.1, stalk=0.02)
            for sgn in (-1.0, 1.0):
                d = _unit(sgn * S[None, :] * 0.9 + T * 0.45)
                _place(g, leaf, pos, d, _unit(np.cross(T, S)), h * 0.12 * (1.1 - u), _season_cols(rng, 6, 'summer'))


# ------------------------------------------------------------------ shrubs
def _g_bramble(g, rng, lod, P):
    """Bramble: long canes that rise, arch over and come down again, leaves of three or five toothed leaflets,
    some gone red and brown, small hooked prickles."""
    s, season = P['size'], P.get('season', 'summer')
    N = 10
    n = max(3, int(rng.integers(6, N + 1) * (1.0, 0.8, 0.6)[lod]))
    az = rng.uniform(0, 2 * math.pi, N)[:n]
    k = (16, 9, 5)[lod]
    ln = s * rng.uniform(1.3, 2.6, N)[:n]
    sway = np.cumsum(rng.normal(0, 0.02, (N, k)), 1)[:n] * s
    st = _arch(np.stack([0.05 * np.cos(az), 0.05 * np.sin(az), np.full(n, -ROOT_M)], 1), az, rng.uniform(0.2, 0.75, N)[:n], rng.uniform(1.5, 2.3, N)[:n], ln, k, power=1.25, sway=sway)
    st[:, 1:, 2] = np.maximum(st[:, 1:, 2], 0.015)
    canec = _shades(rng, N, [_c(0.33, 0.20, 0.17), _c(0.26, 0.33, 0.15), _c(0.40, 0.22, 0.20)], value=0.1)[:n]
    _tubes(g, st, 0.0042 * LODW[lod] ** 0.6 * np.linspace(1.0, 0.45, k)[None, :] * np.ones((n, 1)), (5, 4, 3)[lod], canec, mat=1)
    leaf = _Leaf('ovate', (4, 2, 1)[lod], 0.64, serr=(0.15, 0.0, 0.0)[lod], fold=0.14, curl=0.4, stalk=0.06)
    m = (36, 16, 7)[lod]
    if lod == 2:
        m = min(m, (P['budget'][lod] - g.tris()) // (n * leaf.tris))
    idx = np.repeat(np.arange(n), m)
    j = np.tile(np.arange(m), n)
    uu = 0.1 + 0.88 * (j + rng.uniform(0, 0.8, len(idx))) / m
    pos, tan = _on(st, idx, uu)
    Y0, N0, radv = _frames(pos, tan, j * 2.39996 + np.repeat(rng.uniform(0, 6.28, n), m), rng.uniform(0.2, 0.7, len(idx)), rng.uniform(0.1, 0.5, len(idx)))
    X0 = np.cross(Y0, N0)
    pet = rng.uniform(0.03, 0.11, len(idx)) * s ** 0.3
    hub = pos + Y0 * pet[:, None]
    if lod < 2:
        _tubes(g, np.stack([pos, hub], 1), 0.0011 * LODW[lod] * np.ones((len(idx), 2)), 3, canec[idx], mat=1)
    aut = {'summer': 0.07, 'autumn': 0.5, 'winter': 0.9}[season]
    base = _season_cols(rng, len(idx), 'summer', P['dry'], [_c(0.17, 0.30, 0.10, 0.75), _c(0.22, 0.35, 0.12, 0.8), _c(0.14, 0.24, 0.09, 0.7)])
    turned = rng.uniform(0, 1, len(idx)) < aut
    base = np.where(turned[:, None], _shades(rng, len(idx), [_c(0.45, 0.17, 0.11, 0.4), _c(0.52, 0.38, 0.15, 0.4), DEADBROWN, _c(0.34, 0.14, 0.12, 0.3)]), base)
    score = rng.uniform(0, 1, len(idx))
    five = score < 0.45
    if lod < 2:
        # Keep the three main leaflets and all prickles. Spend the rest on pairs.
        spare = P['budget'][lod] - g.tris() - 3 * len(idx) * leaf.tris - (46 * n if lod == 0 else 0)
        five[np.argsort(score)[max(0, spare // (2 * leaf.tris)):]] = False
    lsz = rng.uniform(0.05, 0.085, len(idx)) * s ** 0.3 * (1.0, 1.5, 3.0)[lod]
    for ang, sz, need5 in ((0.0, 1.0, False), (0.95, 0.82, False), (-0.95, 0.82, False), (1.9, 0.6, True), (-1.9, 0.6, True)):
        if lod == 2 and ang != 0.0:
            continue
        sel = five if need5 else np.ones(len(idx), bool)
        Y = Y0[sel] * math.cos(ang) + X0[sel] * math.sin(ang)
        _place(g, leaf, hub[sel], Y, N0[sel] + rng.normal(0, 0.12, (int(sel.sum()), 3)), lsz[sel] * sz, base[sel],
               edge_col=_c(0.40, 0.12, 0.10, 0.3), edge=rng.uniform(0, 0.7, int(sel.sum())))
    if lod == 0:                                                 # prickles
        pi = np.repeat(np.arange(n), 46)
        pp, pt = _on(st, pi, rng.uniform(0.02, 1.0, len(pi)))
        _fuzz(g, rng, pp, rng.normal(0, 1, pp.shape) - pt * 0.5, 0.006, _c(0.50, 0.24, 0.18, 0.0), canec[pi], mat=1)


def _g_bush(g, rng, lod, P):
    """A leafy shrub: several stems from one root that fan upwards, twigs on their upper parts, leaves along the twigs.
    season='autumn' yellows and thins it, 'winter' leaves it bare."""
    h, season = P['size'], P.get('season', 'summer')
    N = 9
    n = max(3, int(rng.integers(5, N + 1) * (1.0, 0.8, 0.55)[lod]))
    az = rng.uniform(0, 2 * math.pi, N)[:n]
    k = (9, 6, 4)[lod]
    sway = np.cumsum(rng.normal(0, 0.015, (N, k)), 1)[:n] * h
    st = _arch(np.stack([0.06 * np.cos(az), 0.06 * np.sin(az), np.full(n, -ROOT_M)], 1), az, rng.uniform(0.08, 0.6, N)[:n], rng.uniform(-0.2, 0.5, N)[:n],
               h * rng.uniform(0.6, 1.05, N)[:n] + ROOT_M, k, power=1.4, sway=sway)
    barkc = _shades(rng, N, BARK + [_c(0.36, 0.30, 0.20)], value=0.1)[:n]
    _tubes(g, st, 0.011 * (h / 1.5) * LODW[lod] ** 0.5 * np.linspace(1.0, 0.25, k)[None, :] * np.ones((n, 1)), (6, 4, 3)[lod], barkc, mat=1)
    nt = (13, 7, 4)[lod]
    idx = np.repeat(np.arange(n), nt)
    ut = rng.uniform(0.25, 0.98, len(idx))
    tp, tt = _on(st, idx, ut)
    kk = (5, 3, 2)[lod]
    tw = _arch(tp, rng.uniform(0, 6.28, len(idx)), rng.uniform(0.5, 1.3, len(idx)), rng.uniform(-0.5, 0.3, len(idx)), h * rng.uniform(0.14, 0.4, len(idx)) * (1.25 - ut), kk)
    _tubes(g, tw, 0.0035 * (h / 1.5) * LODW[lod] ** 0.5 * np.linspace(1.0, 0.3, kk)[None, :] * np.ones((len(idx), 1)), 3, barkc[idx], mat=1)
    if season == 'winter':
        return
    per = (13, 8, 5)[lod]
    if season == 'autumn':
        per = max(1, int(per * 0.6))
    li = np.repeat(np.arange(len(idx)), per)
    jl = np.tile(np.arange(per), len(idx))
    pos, tan = _on(tw, li, 0.12 + 0.88 * (jl + rng.uniform(0, 0.7, len(li))) / per)
    Y, Nn, radv = _frames(pos, tan, jl * 2.39996 + rng.uniform(0, 0.6, len(li)), rng.uniform(0.2, 0.8, len(li)), rng.uniform(0.1, 0.45, len(li)))
    lance = rng.uniform(0, 1) < 0.5
    leaf = _Leaf('lance' if lance else 'ovate', (3, 2, 1)[lod], 0.34 if lance else 0.6, serr=(0.07, 0.0, 0.0)[lod], fold=0.12, curl=0.4, stalk=0.1)
    cols = _season_cols(rng, len(li), season, P['dry'], [_c(0.26, 0.40, 0.13, 0.9), _c(0.21, 0.34, 0.12, 0.85), _c(0.33, 0.46, 0.17, 0.9)])
    _place(g, leaf, pos, Y, Nn, rng.uniform(0.05, 0.09, len(li)) * (1.3 if lance else 1.0) * (h / 1.5) ** 0.3 * (1.0, 1.55, 2.5)[lod], cols,
           edge_col=RUSSET, edge=rng.uniform(0, 0.35, len(li)))


# ------------------------------------------------------------------ seedlings of the trees
def _g_seedling_conifer(g, rng, lod, P):
    """A young spruce: a straight leader, whorls of short branches that shorten upwards, needles all round them."""
    h = P['size']
    k = (6, 4, 3)[lod]
    az = rng.uniform(0, 2 * math.pi)
    st = _arch(np.array([[0.0, 0.0, -ROOT_M]]), az, rng.uniform(0.0, 0.1), rng.uniform(0.0, 0.12), h + ROOT_M, k)
    barkc = _shades(rng, 1, [_c(0.33, 0.24, 0.16), _c(0.28, 0.22, 0.17)])[0]
    _tubes(g, st, (0.0045 * (h / 0.5) ** 0.7 * LODW[lod] ** 0.5 * np.linspace(1.0, 0.3, k))[None], (5, 4, 3)[lod], barkc, mat=1)
    nw = int(np.clip(h / 0.11, 3, 8))
    per = (5, 4, 3)[lod]
    uw = np.repeat(0.2 + 0.72 * (np.arange(nw) + rng.uniform(0, 0.4, nw)) / nw, per)
    bp, bt = _on(st, np.zeros(len(uw), int), uw)
    baz = np.tile(np.arange(per) * 2 * math.pi / per, nw) + np.repeat(rng.uniform(0, 6.28, nw), per) + rng.normal(0, 0.2, len(uw))
    bl = (0.5 * h * (1.02 - uw) + 0.02) * rng.uniform(0.8, 1.1, len(uw))
    kk = (4, 3, 2)[lod]
    br = _arch(bp, baz, rng.uniform(1.0, 1.4, len(uw)), rng.uniform(-0.2, 0.35, len(uw)), bl, kk)
    _tubes(g, br, 0.002 * LODW[lod] * np.linspace(1.0, 0.4, kk)[None, :] * np.ones((len(uw), 1)), 3, barkc, mat=1)
    lines = np.concatenate([br, np.repeat(st[:, -kk:, :], 1, 0)]) if k >= kk else br
    dens = (300.0, 90.0, 28.0)[lod]
    ll = np.concatenate([bl, [h * 0.5]])[:len(lines)]
    cnt = np.maximum(3, (ll * dens).astype(int))
    li = np.repeat(np.arange(len(lines)), cnt)
    uu = rng.uniform(0.08, 1.0, len(li))
    pos, tan = _on(lines, li, uu)
    dark, new = _c(0.10, 0.19, 0.09, 0.3), _c(0.27, 0.42, 0.14, 0.6)
    tipc = np.where((uu > 0.75)[:, None], _shades(rng, len(li), [new], value=0.15), _shades(rng, len(li), [_c(0.14, 0.25, 0.11, 0.4)], value=0.15))
    side = _unit(np.cross(tan, rng.normal(0, 1, pos.shape)))
    _fuzz(g, rng, pos, side * 0.8 + tan * 0.55, (0.016, 0.026, 0.045)[lod] * (h / 0.5) ** 0.25, tipc, dark)


def _g_seedling_broadleaf(g, rng, lod, P):
    """A seedling of a broadleaf tree: one thin stem with leaves in turn up it and a tuft at the top."""
    h, season = P['size'], P.get('season', 'summer')
    k = (6, 4, 3)[lod]
    az = rng.uniform(0, 2 * math.pi)
    st = _arch(np.array([[0.0, 0.0, -ROOT_M]]), az, rng.uniform(0.0, 0.25), rng.uniform(0.0, 0.5), h + ROOT_M, k, sway=np.cumsum(rng.normal(0, 0.008, (1, k)), 1))
    _tubes(g, st, (0.0022 * (h / 0.3) ** 0.6 * LODW[lod] ** 0.5 * np.linspace(1.0, 0.4, k))[None], (4, 3, 3)[lod], _shades(rng, 1, BARK)[0], mat=1)
    if season == 'winter':
        return
    nl = max(2, int((5 + h / 0.05) * (1.0, 0.7, 0.4)[lod]))
    uu = np.concatenate([0.3 + 0.65 * (np.arange(nl - 3) + 0.5) / max(nl - 3, 1), [0.97, 0.98, 0.99]])[-nl:]
    pos, tan = _on(st, np.zeros(nl, int), uu)
    Y, Nn, radv = _frames(pos, tan, np.arange(nl) * 2.39996 + az, rng.uniform(0.1, 0.7, nl), rng.uniform(0.1, 0.4, nl))
    oak = rng.uniform(0, 1) < 0.4
    leaf = _Leaf('oval' if oak else 'ovate', (8 if oak else 5, 3, 1)[lod], 0.55 if oak else 0.7, serr=0.0 if oak else (0.12, 0.0, 0.0)[lod],
                 lobes=3 if oak and lod == 0 else 0, fold=0.12, curl=0.3, stalk=0.12)
    _place(g, leaf, pos, Y, Nn, rng.uniform(0.035, 0.06, nl) * (1.5 if oak else 1.0) * (1.0, 1.3, 1.8)[lod], _season_cols(rng, nl, season, P['dry']),
           edge_col=RUSSET, edge=rng.uniform(0, 0.4, nl))


# ------------------------------------------------------------------ dead wood
def _lichen(rng, col, share=0.25):
    """Pale and grey-green crusts on some stations of a branch's colours (k, 4)."""
    m = rng.uniform(0, 1, len(col)) < share
    col = col.copy()
    col[m] = _shades(rng, int(m.sum()), [_c(0.52, 0.56, 0.48), _c(0.42, 0.47, 0.36), _c(0.60, 0.60, 0.54)])
    return col


def _g_branch(g, rng, lod, P):
    """A fallen branch: a main limb lying on the ground with side branches and twigs, some standing up from it,
    its bark grey with lichen, the broken end pale."""
    L = P['size']
    k = (12, 7, 4)[lod]
    sides = (6, 5, 3)[lod]
    r0 = float(np.clip(L * rng.uniform(0.012, 0.02), 0.008, 0.06))
    t = np.linspace(0, 1, k)
    bend = rng.normal(0, 0.2, 3)
    main = np.stack([(t - 0.5) * L, L * (bend[0] * (t - 0.5) ** 2 + 0.03 * np.sin(t * 7 + bend[1] * 9)),
                     r0 * (1 - 0.5 * t) + 0.04 * L * t ** 2 * abs(bend[2]) * 2], -1)
    c0 = _shades(rng, 1, BARK, value=0.12)[0]
    colk = _lichen(rng, np.repeat(c0[None, :], k, 0))
    colk[0] = _c(0.44, 0.37, 0.28)                              # the broken end: weathered, not fresh wood
    _tubes(g, main[None], (r0 * np.linspace(1.0, 0.3, k))[None], sides, colk[None], mat=1)
    nb = (int(rng.integers(3, 7)), 3, 2)[lod]
    for i in range(nb):
        j = int(rng.integers(1, k - 1))
        ang = rng.choice([-1, 1]) * rng.uniform(0.45, 1.1)
        d0 = main[min(j + 1, k - 1)] - main[j - 1]
        d = _unit(np.array([d0[0] * math.cos(ang) - d0[1] * math.sin(ang), d0[0] * math.sin(ang) + d0[1] * math.cos(ang), 0.0]))
        bl = L * rng.uniform(0.18, 0.45) * (1.1 - j / k)
        kk = (6, 4, 3)[lod]
        tt = np.linspace(0, 1, kk)
        rise = rng.uniform(0.0, 0.5) * bl
        br = main[j][None, :] + d[None, :] * (tt * bl)[:, None] + np.array([0.0, 0.0, 1.0])[None, :] * (rise * tt ** 1.5)[:, None]
        br[:, :2] += np.cumsum(rng.normal(0, 0.02 * bl, (kk, 2)), 0)
        rb = r0 * (1 - 0.6 * j / k) * 0.6
        _tubes(g, br[None], (rb * np.linspace(1.0, 0.25, kk))[None], max(3, sides - 1), _lichen(rng, np.repeat(c0[None, :], kk, 0))[None], mat=1)
        if lod < 2:
            for q in range(int(rng.integers(1, 4))):
                jj = int(rng.integers(1, kk))
                a2 = rng.uniform(0, 6.28)
                dd = _unit(np.array([math.cos(a2), math.sin(a2), rng.uniform(-0.1, 0.8)]))
                tl = bl * rng.uniform(0.15, 0.4)
                tw = br[jj][None, :] + dd[None, :] * (np.linspace(0, 1, 3) * tl)[:, None]
                tw[:, 2] = np.maximum(tw[:, 2], 0.003)
                _tubes(g, tw[None], (rb * 0.35 * np.array([1.0, 0.6, 0.25]))[None], 3, c0, mat=1)


def _moss_overlay(rng, X, nor, size, moss, o, base_z=None):
    """Colours for a bark or a stone (alpha: how much lies over it): moss where the surface looks up, earth at its foot."""
    n1 = _fbm3(X / max(size, 0.05) * 2.0 + o, 21)
    n2 = _fbm3(X / max(size, 0.05) * 7.0 + o, 31)
    m = _smooth(nor[:, 2] * 0.8 + (n1 - 0.5) * 2.6 + moss - 1.2, 0.0, 0.4)
    col = np.zeros((len(X), 4))
    col[:, :3] = (_c(0.10, 0.14, 0.05) + (_c(0.24, 0.27, 0.09) - _c(0.10, 0.14, 0.05)) * n2[:, None])[:, :3]
    n3 = _fbm3(X / max(size, 0.05) * 4.0 + o, 41)                # old moss is brown in places
    col[:, :3] += (_c(0.20, 0.16, 0.09)[:3] - col[:, :3]) * _smooth(n3, 0.55, 0.75)[:, None] * 0.7
    col[:, 3] = m
    if base_z is not None:
        soil = _smooth(base_z - X[:, 2] + (n2 - 0.5) * 0.04, 0.0, base_z)
        col[:, :3] = col[:, :3] * (1 - soil[:, None]) + _c(0.12, 0.09, 0.06)[:3] * soil[:, None]
        col[:, 3] = np.maximum(col[:, 3], soil * 0.8)
    return col, m


def _moss_shoots(g, rng, X, nor, m, size, n):
    idx = np.flatnonzero(m > 0.55)
    if len(idx) and n > 0:
        pick = rng.choice(idx, n, replace=True)
        _fuzz(g, rng, X[pick] + rng.normal(0, size * 0.01, (n, 3)), nor[pick], 0.011,
              _shades(rng, n, [_c(0.30, 0.40, 0.09, 0.6), _c(0.40, 0.42, 0.12, 0.6)]), _c(0.10, 0.15, 0.04, 0.2))


def _cap(g, rng, centre, ring, axis, grey, mat=3):
    """The cut face of a log or a stump: the end ring closed to its centre, its UVs centred for the rings of the wood."""
    n = len(ring)
    rel = ring - centre[None, :]
    a = _unit(rel[0][None])[0]
    b = np.cross(axis, a)
    rmax = np.linalg.norm(rel, axis=1).max()
    V = np.concatenate([ring, centre[None, :] + rel * 0.5, centre[None, :]])
    uv = np.stack([0.5 + 0.5 * (V - centre[None, :]) @ a / rmax, 0.5 + 0.5 * (V - centre[None, :]) @ b / rmax], -1)
    i = np.arange(n - 1)
    q = np.stack([i, i + 1, n + i + 1, n + i], -1)
    t = np.stack([n + i, n + i + 1, np.full(n - 1, 2 * n)], -1)
    if np.dot(np.cross(V[1] - V[0], V[n] - V[0]), axis) < 0:
        q, t = q[:, ::-1], t[:, ::-1]
    col = np.zeros((len(V), 4))
    col[:, :3] = _c(0.40, 0.38, 0.34)[:3]
    col[:, 3] = np.clip(grey + rng.normal(0, 0.12, len(V)), 0, 1)
    g.add(V, quads=q, tris=t, uv=uv, col=col, mat=mat)


def _g_log(g, rng, lod, P):
    """A log on the ground: bark with lumps and a slight bend, both ends sawn (rings, heartwood, cracks), moss
    along its top, a stub or two where branches were."""
    L = P['size']
    R = float(np.clip(P.get('girth', L * rng.uniform(0.07, 0.12)), 0.06, 0.4))
    ns, nr = (28, 16, 10)[lod], (18, 8, 4)[lod]
    t = np.linspace(0, 1, nr + 1)
    th = np.linspace(0, 2 * math.pi, ns + 1)
    o = rng.uniform(0, 60, 3)
    x = (t - 0.5) * L
    lump = _fbm(np.cos(th)[None, :] * 1.6 + x[:, None] * 0.9 + o[0], np.sin(th)[None, :] * 1.6 + x[:, None] * 0.4 + o[1], 5, 3)
    rad = R * (1 - 0.1 * t)[:, None] * (1 + 0.16 * (lump - 0.5))
    yc = 0.02 * L * np.sin(t * math.pi + o[2])
    zc = R * 0.86
    V = np.stack([x[:, None] * np.ones((1, ns + 1)), yc[:, None] + rad * np.cos(th)[None, :], zc + rad * np.sin(th)[None, :]], -1)
    nor = np.stack([np.zeros_like(rad), np.cos(th)[None, :] * np.ones_like(rad), np.sin(th)[None, :] * np.ones_like(rad)], -1)
    uv = np.stack([(th * R)[None, :] * np.ones((nr + 1, 1)), x[:, None] * np.ones((1, ns + 1))], -1)
    i, j = np.meshgrid(np.arange(nr), np.arange(ns), indexing='ij')
    w = ns + 1
    q = np.stack([i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j], -1).reshape(-1, 4)
    col, m = _moss_overlay(rng, V.reshape(-1, 3), nor.reshape(-1, 3), R * 3, P.get('moss', 0.55), o, base_z=0.05)
    g.add(V.reshape(-1, 3), quads=q, uv=uv.reshape(-1, 2), col=col, mat=2)
    grey = P.get('age', rng.uniform(0.45, 1.0))
    _cap(g, rng, np.array([x[0], yc[0], zc]), V[0], np.array([-1.0, 0.0, 0.0]), grey)
    _cap(g, rng, np.array([x[-1], yc[-1], zc]), V[-1], np.array([1.0, 0.0, 0.0]), grey)
    for s in range(int(rng.integers(0, 4)) if lod < 2 else 0):   # stubs of branches
        tt, a = rng.uniform(0.15, 0.85), rng.uniform(-0.6, 3.7)
        base = np.array([(tt - 0.5) * L, np.interp(tt, t, yc) + R * 0.9 * math.cos(a), zc + R * 0.9 * math.sin(a)])
        d = _unit(np.array([rng.normal(0, 0.4), math.cos(a), math.sin(a)]))
        sl = rng.uniform(0.04, 0.3)
        pts = base[None, :] + d[None, :] * (np.linspace(0, 1, 3) * sl)[:, None]
        cc = np.stack([_shades(rng, 1, BARK)[0]] * 2 + [_c(0.60, 0.48, 0.32)])
        _tubes(g, pts[None], (R * rng.uniform(0.12, 0.25) * np.array([1.2, 0.8, 0.7]))[None], 6, cc[None], mat=1)
    if lod == 0:
        _moss_shoots(g, rng, V.reshape(-1, 3), nor.reshape(-1, 3), m, R * 3, int(1800 * min(1.0, L / 2.0)))


def _g_stump(g, rng, lod, P):
    """A stump: the foot of a felled tree, flaring into root spurs that run into the ground, the cut face stepped
    where the hinge broke and weathered grey, bark breaking away, moss on its foot and its top."""
    D = P['size']
    R = D * 0.5
    H = P.get('height', R * rng.uniform(0.9, 1.9))
    ns, nz = (32, 18, 10)[lod], (12, 6, 4)[lod]
    th = np.linspace(0, 2 * math.pi, ns + 1)
    t = np.linspace(0, 1, nz + 1)
    z = -0.08 + (H + 0.08) * t ** 1.4
    o = rng.uniform(0, 60, 3)
    roots = rng.uniform(0, 2 * math.pi, int(rng.integers(4, 7)))
    lobes = np.clip(sum(np.exp(7.0 * (np.cos(th - a) - 1.0)) for a in roots), 0, 1)
    flare = 1.0 + 1.6 * np.exp(-np.maximum(z, 0.0) / (0.3 * H)) * (z < H * 0.8)
    lump = _fbm(np.cos(th)[None, :] * 1.8 + z[:, None] * 2.0 + o[0], np.sin(th)[None, :] * 1.8 + o[1], 7, 3)
    rad = R * (1 + (flare[:, None] - 1) * (0.3 + 0.7 * lobes[None, :])) * (1 + 0.14 * (lump - 0.5))
    rad[0] = rad[1] * 1.25
    tiltx, tilty = rng.normal(0, 0.06, 2)
    V = np.stack([rad * np.cos(th)[None, :], rad * np.sin(th)[None, :], z[:, None] * np.ones((1, ns + 1))], -1)
    V[-1, :, 2] += tiltx * V[-1, :, 0] + tilty * V[-1, :, 1]
    step = rng.uniform(0.015, 0.05)                              # the hinge: one side of the cut stands higher
    ha = rng.uniform(0, 2 * math.pi)
    high = (V[-1, :, 0] * math.cos(ha) + V[-1, :, 1] * math.sin(ha)) > 0.35 * R
    V[-1, :, 2] += np.where(high, step, 0.0)
    slope = np.gradient(rad, axis=0) / np.maximum(np.gradient(z)[:, None], 1e-6)
    nor = _unit(np.stack([np.cos(th)[None, :] * np.ones_like(rad), np.sin(th)[None, :] * np.ones_like(rad), -slope], -1))
    uv = np.stack([(th * R)[None, :] * np.ones((nz + 1, 1)), z[:, None] * np.ones((1, ns + 1))], -1)
    i, j = np.meshgrid(np.arange(nz), np.arange(ns), indexing='ij')
    w = ns + 1
    q = np.stack([i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j], -1).reshape(-1, 4)
    col, m = _moss_overlay(rng, V.reshape(-1, 3), nor.reshape(-1, 3), D * 1.5, P.get('moss', 0.6), o, base_z=0.06)
    g.add(V.reshape(-1, 3), quads=q, uv=uv.reshape(-1, 2), col=col, mat=2)
    top = V[-1]
    _cap(g, rng, np.array([0.0, 0.0, float(top[:, 2].mean())]), top, np.array([0.0, 0.0, 1.0]), P.get('age', rng.uniform(0.5, 1.0)))
    if lod == 0:
        _moss_shoots(g, rng, V.reshape(-1, 3), nor.reshape(-1, 3), m, D * 1.5, 2200)


def _g_root(g, rng, lod, P):
    """A root at the surface: it comes out of the ground, runs along it and goes in again, worn pale on top."""
    L = P['size']
    k, sides = (16, 9, 5)[lod], (8, 6, 4)[lod]
    r0 = float(np.clip(L * rng.uniform(0.012, 0.024), 0.008, 0.045))
    t = np.linspace(0, 1, k)
    wander = np.cumsum(rng.normal(0, 0.05 * L, k))
    wander -= np.linspace(wander[0], wander[-1], k)
    rad = r0 * (1 - 0.55 * t) * (0.8 + 0.4 * _vnoise(t * 5 + rng.uniform(0, 9), t * 0 + 2.0, 5))
    z = -0.9 * rad + 1.5 * rad * np.sin(math.pi * t) ** 0.5 * (0.55 + 0.45 * _vnoise(t * 4 + rng.uniform(0, 9), t * 0 + 1.0, 3))
    main = np.stack([(t - 0.5) * L, wander, z], -1)
    c0 = _shades(rng, 1, BARK + [_c(0.36, 0.26, 0.17)], value=0.1)[0]
    colk = np.repeat(c0[None, :], k, 0)
    worn = (z > 0.25 * rad) & (rng.uniform(0, 1, k) < 0.6)
    colk[worn] = colk[worn] * 0.7 + _c(0.46, 0.37, 0.27) * 0.3
    _tubes(g, main[None], rad[None], sides, colk[None], mat=1)
    for i in range(int(rng.integers(0, 3)) if lod < 2 else 0):
        j = int(rng.integers(2, k - 3))
        a = rng.choice([-1, 1]) * rng.uniform(0.5, 1.2)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        kk = 6
        tt = np.linspace(0, 1, kk)
        side = main[j][None, :] + d[None, :] * (tt * L * rng.uniform(0.15, 0.35))[:, None]
        side[:, 2] = main[j, 2] - rad[j] * 1.6 * tt
        _tubes(g, side[None], (rad[j] * 0.6 * np.linspace(1.0, 0.4, kk))[None], max(3, sides - 2), c0, mat=1)


# ------------------------------------------------------------------ the table of kinds
# ------------------------------------------------------------------ the kinds: masses for the middle and far ground
#   Beyond a dozen metres nobody sees a blade. What is seen is a broken, fuzzy surface in the colours of the season.
#   These kinds stand in for the small plants there: one instance covers a square metre or more with a few hundred
#   wide pieces. Use the same colours as the individual grasses and fronds seen up close.


def _g_sward(g, rng, lod, P):
    """A stretch of rank grass for the middle and far ground: tufts of wide blades, many of them dead and pale."""
    h = P['size']
    R = 0.5 * P.get('across', 1.8)
    N = int(P.get('blades', 300))
    n = max(12, int(N * (1.0, 0.45, 0.16)[lod]))
    nt = max(5, int(28 * (1.0, 0.7, 0.4)[lod]))                 # the blades stand in tufts, not evenly
    tr = R * np.sqrt(rng.uniform(0, 1, 28))[:nt]
    ta = rng.uniform(0, 2 * math.pi, 28)[:nt]
    th = h * rng.uniform(0.5, 1.1, 28)[:nt]
    of = rng.integers(0, nt, N)[:n]
    a = rng.uniform(0, 2 * math.pi, N)[:n]
    rr = 0.14 * np.sqrt(rng.uniform(0, 1, N))[:n]
    p0 = np.stack([tr[of] * np.cos(ta[of]) + rr * np.cos(a), tr[of] * np.sin(ta[of]) + rr * np.sin(a), np.full(n, -ROOT_M)], 1)
    dead = (rng.uniform(0, 1, N) < 0.3 + 0.65 * P['dry'])[:n]
    green = _shades(rng, N, [GREEN['mid'], GREEN['deep'], GREEN['pale'], GREEN['yellow']], [3, 2, 2, 1])[:n]
    pale = _shades(rng, N, [GREEN['straw'], GREYBROWN, GOLD, GREEN['tan']], [3, 2, 2 + 8 * P.get('tawny', 0.0), 1])[:n]
    cm = np.where(dead[:, None], pale, green)
    cx = np.where((rng.uniform(0, 1, (N, 1)) < 0.5)[:n], pale, cm)
    wide = rng.uniform(0.010, 0.018, N)[:n] * (1.0, 1.5, 2.6)[lod] * P.get('wide', 1.0)
    _strips(g, p0, a + rng.normal(0, 0.5, N)[:n], rng.uniform(0.1, 0.75, N)[:n] + np.where(dead, 0.25, 0.0), rng.uniform(0.5, 1.9, N)[:n],
            ROOT_M + th[of] * rng.uniform(0.6, 1.05, N)[:n], wide, (3, 2, 2)[lod], GREYBROWN * 0.55, cm, cx,
            lie=rng.uniform(0.01, 0.06, N)[:n], power=1.4)


def _g_brackenbed(g, rng, lod, P):
    """A bed of bracken for the middle and far ground. In summer green fronds that stand; season='autumn' or
    'winter' turns them rust and russet, half of them fallen across each other in a mat."""
    h, turned = P['size'], P.get('season', 'summer') != 'summer'
    R = 0.5 * P.get('across', 2.6)
    N = 34
    n = max(6, int(N * (1.0, 0.6, 0.3)[lod]))
    r = R * np.sqrt(rng.uniform(0, 1, N))[:n]
    a = rng.uniform(0, 2 * math.pi, N)[:n]
    p0 = np.stack([r * np.cos(a), r * np.sin(a), np.full(n, -ROOT_M)], 1)
    fallen = (rng.uniform(0, 1, N) < P.get('fallen', 0.5 if turned else 0.12))[:n]
    az = rng.uniform(0, 2 * math.pi, N)[:n]
    k = (6, 4, 3)[lod]
    tilt = np.where(fallen, rng.uniform(0.9, 1.35, N)[:n], rng.uniform(0.1, 0.5, N)[:n])
    bend = np.where(fallen, rng.uniform(0.15, 0.5, N)[:n], rng.uniform(0.6, 1.3, N)[:n])
    L = h * rng.uniform(0.85, 1.35, N)[:n]
    st = _arch(p0, az, tilt, bend, L + ROOT_M, k, power=2.0)
    low = np.where(fallen, rng.uniform(0.03, 0.22, N)[:n], 0.03) * h / 0.8
    st[:, 1:, 2] = np.maximum(st[:, 1:, 2], low[:, None])        # a fallen frond rests on the others, not in the soil
    col = _season_cols(rng, N, P.get('season', 'summer'))[:n]
    _tubes(g, st, 0.0045 * LODW[lod] * np.linspace(1.0, 0.5, k)[None, :] * np.ones((n, 1)), 3, col * np.array([0.8, 0.8, 0.8, 1.0]), mat=0)
    m = (7, 4, 3)[lod]                                          # pinnae: pairs along the upper two thirds, shorter to the tip
    u = np.linspace(0.3, 0.97, m)
    seg = u * (k - 1)
    i0 = np.minimum(seg.astype(int), k - 2)
    f = (seg - i0)[None, :, None]
    base = (st[:, i0] * (1 - f) + st[:, i0 + 1] * f).reshape(-1, 3)
    base = np.repeat(base, 2, 0)
    side = np.tile(np.array([0.5, -0.5]) * math.pi, n * m)
    paz = np.repeat(np.repeat(az, m), 2) + side + rng.normal(0, 0.25, n * m * 2)
    plen = np.repeat(np.repeat(L, m) * np.tile(0.42 * (1.0 - 0.8 * (u - 0.3) / 0.67), n), 2) * rng.uniform(0.7, 1.15, n * m * 2)
    pc = np.repeat(np.repeat(col, m, 0), 2, 0)
    _strips(g, base, paz, rng.uniform(1.0, 1.5, n * m * 2), rng.uniform(0.1, 0.7, n * m * 2), plen, plen * 0.3 * (1.0, 1.25, 1.6)[lod],
            (2, 2, 1)[lod], pc, pc, pc * np.array([0.75, 0.7, 0.7, 1.0]), lie=np.repeat(np.repeat(low, m), 2) * 0.6 + 0.01, power=1.2, tip=0.35)


def _g_stalks(g, rng, lod, P):
    """Dead stems of last summer's tall herbs: straight red-brown stalks, some leaning, shreds of leaf and seed
    fluff still on them."""
    h = P['size']
    N = 14
    n = max(3, int(N * (1.0, 0.7, 0.45)[lod]))
    r = 0.4 * np.sqrt(rng.uniform(0, 1, N))[:n]
    a = rng.uniform(0, 2 * math.pi, N)[:n]
    p0 = np.stack([r * np.cos(a), r * np.sin(a), np.full(n, -ROOT_M)], 1)
    k = (4, 3, 2)[lod]
    hh = h * rng.uniform(0.55, 1.1, N)[:n]
    st = _arch(p0, rng.uniform(0, 2 * math.pi, N)[:n], rng.uniform(0.02, 0.3, N)[:n], rng.uniform(0.0, 0.35, N)[:n], hh + ROOT_M, k, power=2.0)
    col = _shades(rng, N, [_c(0.36, 0.20, 0.16, 0.2), _c(0.42, 0.30, 0.22, 0.2), _c(0.50, 0.45, 0.38, 0.2)], [3, 2, 1])[:n]
    _tubes(g, st, 0.0035 * LODW[lod] * np.linspace(1.0, 0.5, k)[None, :] * np.ones((n, 1)), 3, col, mat=0)
    m = (5, 3, 1)[lod]                                          # what still hangs on the upper half
    u = rng.uniform(0.45, 1.0, (n, m))
    seg = u * (k - 1)
    i0 = np.minimum(seg.astype(int), k - 2)
    f = (seg - i0)[..., None]
    rows = np.arange(n)[:, None]
    base = (st[rows, i0] * (1 - f) + st[rows, i0 + 1] * f).reshape(-1, 3)
    fluff = _shades(rng, n * m, [_c(0.70, 0.66, 0.58, 0.6), _c(0.45, 0.28, 0.20, 0.3)], [1, 2])
    _strips(g, base, rng.uniform(0, 2 * math.pi, n * m), rng.uniform(0.7, 2.0, n * m), rng.uniform(0.2, 1.0, n * m),
            rng.uniform(0.04, 0.11, n * m) * h, 0.007 * LODW[lod], 1, fluff, fluff, tip=0.4)


#   fn, what, size: (smallest, largest) default in metres (height of a plant, length of a thing that lies),
#   budget: the most triangles each level of detail may have, extra: fixed parameters of the generator
KINDS = {
    'turf': dict(fn=_g_turf, what='short worn turf: a 17 cm patch of low blades, some yellow, some dead', size=(0.05, 0.09), budget=(800, 300, 60)),
    'seedgrass': dict(fn=_g_seedgrass, what='long grass in seed, 0.5 to 0.9 m, stalks bending over under their heads', size=(0.5, 0.9), budget=(4200, 900, 160)),
    'tussock': dict(fn=_g_tussock, what='a tussock of fine arching and hanging blades on its own thatch, 0.25 to 0.5 m', size=(0.25, 0.5), budget=(5400, 1400, 420)),
    'sward': dict(fn=_g_sward, what='rank grass seen from afar: 1.8 m of tufts of wide blades, straw and green, 0.25 to 0.6 m high (across=, blades=)',
                  size=(0.25, 0.6), budget=(1900, 620, 230)),
    'brackenbed': dict(fn=_g_brackenbed, what='a bed of bracken seen from afar: 2.6 m of fronds, 0.5 to 1.1 m; green, season= autumn or winter rust and half fallen (fallen= 0..1)',
                       size=(0.5, 1.1), budget=(3200, 1200, 320)),
    'stalks': dict(fn=_g_stalks, what='dead stems of tall herbs, 0.6 to 1.8 m: a group of straight red-brown stalks with shreds on them', size=(0.6, 1.8), budget=(460, 230, 80)),
    'rush': dict(fn=_g_rush, what='rushes for wet ground: a tuft of stiff round dark stems, 0.5 to 1 m', size=(0.5, 1.0), budget=(5200, 1250, 300)),
    'moss': dict(fn=_g_moss, what='a moss cushion, 8 to 45 cm across, with fine shoots that catch light', size=(0.08, 0.45), budget=(5400, 1400, 60)),
    'pebble': dict(fn=_g_stone, what='a pebble, 2 to 6 cm, worn round', size=(0.02, 0.06), budget=(330, 90, 30), extra=dict(rounded=0.9, moss=0.0, lichen=0.2)),
    'stone': dict(fn=_g_stone, what='a stone, 8 to 30 cm, half sunk, some moss and lichen', size=(0.08, 0.3), budget=(1300, 330, 90), extra=dict(rounded=0.45, moss=0.45)),
    'boulder': dict(fn=_g_stone, what='a boulder, 0.4 to 1.6 m, cut faces, moss on top with shoots, lichen', size=(0.4, 1.6), budget=(7700, 1300, 330), extra=dict(rounded=0.3, moss=0.6)),
    'litter_birch': dict(fn=_g_litter, what='fallen birch leaves, a 30 cm patch in layers, flat and curled', size=(0.25, 0.4), budget=(950, 360, 110), extra=dict(leaf='birch')),
    'litter_oak': dict(fn=_g_litter, what='fallen oak leaves, a patch in layers', size=(0.3, 0.5), budget=(1800, 640, 190), extra=dict(leaf='oak')),
    'litter_beech': dict(fn=_g_litter, what='fallen beech leaves, a patch in layers, copper to dark', size=(0.3, 0.45), budget=(950, 360, 110), extra=dict(leaf='beech')),
    'litter_maple': dict(fn=_g_litter, what='fallen maple leaves, a patch, yellow to red brown', size=(0.35, 0.55), budget=(1600, 560, 150), extra=dict(leaf='maple')),
    'needles': dict(fn=_g_needles, what='fallen needles, a 20 cm patch lying every way', size=(0.16, 0.28), budget=(700, 150, 50)),
    'cone_spruce': dict(fn=_g_cone, what='a fallen spruce cone, 9 to 15 cm, closed scales', size=(0.09, 0.15), budget=(1500, 540, 30)),
    'cone_pine': dict(fn=_g_cone, what='a fallen pine cone, 4 to 6 cm, open scales', size=(0.04, 0.065), budget=(780, 290, 30), extra=dict(pine=True)),
    'twig': dict(fn=_g_twig, what='a fallen twig with forks, 10 to 40 cm', size=(0.1, 0.4), budget=(260, 100, 30)),
    'bracken': dict(fn=_g_bracken, what='bracken, 0.8 to 1.6 m: a stalk and a three-cornered blade of pinnae and pinnules; season= summer, autumn (gold and russet), winter',
                    size=(0.8, 1.6), budget=(26000, 2800, 800)),
    'deadbracken': dict(fn=_g_deadbracken, what="last year's bracken: brown fronds collapsed on the ground", size=(0.8, 1.4), budget=(6500, 1900, 800)),
    'fern': dict(fn=_g_fern, what='a low fern, 0.3 to 0.7 m: a rosette of arching fronds from one crown', size=(0.3, 0.7), budget=(15000, 3700, 400)),
    'heather': dict(fn=_g_heather, what='heather, 0.2 to 0.5 m: wiry stems, green spikes, pink flowers along the tops (flower= 0..1)', size=(0.2, 0.5), budget=(14000, 3000, 250)),
    'bilberry': dict(fn=_g_bilberry, what='bilberry, 0.15 to 0.4 m: a low bush of thin green stems and small oval leaves; season=autumn turns it red', size=(0.15, 0.4), budget=(7000, 1700, 520)),
    'nettle': dict(fn=_g_nettle, what='nettles, 0.6 to 1.2 m: a clump of upright stems, toothed leaves in drooping pairs', size=(0.6, 1.2), budget=(8600, 1300, 260)),
    'dock': dict(fn=_g_dock, what='dock, 0.6 to 1.1 m: a rosette of long wavy leaves and stalks of rust-brown seed', size=(0.6, 1.1), budget=(3300, 1400, 200)),
    'umbel': dict(fn=_g_umbel, what='a tall weed, 0.9 to 1.7 m: green with cream flowers by default, umbrellas of seed in autumn and winter',
                  size=(0.9, 1.7), budget=(9800, 2900, 400)),
    'bramble': dict(fn=_g_bramble, what='bramble: canes of 1 to 3 m that arch over and come down, leaves of three or five leaflets, some red', size=(0.7, 1.3), budget=(30000, 5500, 500)),
    'bush': dict(fn=_g_bush, what='a leafy shrub, 1 to 2.4 m: stems that fan up, twigs, leaves; season= summer, autumn, winter (bare)', size=(1.0, 2.4), budget=(30000, 7000, 1200)),
    'seedling_conifer': dict(fn=_g_seedling_conifer, what='a young spruce, 0.2 to 0.9 m: leader, whorls, needles', size=(0.2, 0.9), budget=(4500, 1500, 450)),
    'seedling_broadleaf': dict(fn=_g_seedling_broadleaf, what='a seedling of a broadleaf tree, 0.15 to 0.6 m', size=(0.15, 0.6), budget=(700, 260, 80)),
    'branch': dict(fn=_g_branch, what='a fallen branch, 0.8 to 3 m, with side branches and twigs, lichen on its bark', size=(0.8, 3.0), budget=(800, 300, 60)),
    'log': dict(fn=_g_log, what='a log, 1.2 to 4 m: bark, both ends sawn with rings, moss along the top (girth= radius in m)', size=(1.2, 4.0), budget=(3300, 460, 160), mats='bark'),
    'stump': dict(fn=_g_stump, what='a stump, 0.25 to 0.7 m across: root spurs, a stepped weathered cut face, moss', size=(0.25, 0.7), budget=(3200, 300, 130), mats='bark'),
    'root': dict(fn=_g_root, what='a root at the surface, 0.6 to 2.5 m: out of the ground, along it and in again, worn pale on top', size=(0.6, 2.5), budget=(400, 200, 40)),
}


# Scanned things of the library that beat what is made here. `models`: library models whose things are the
# individuals (the seed picks one); `alt`: the made kind a recipe falls back to where a library has no such model.
SCANS = {
    'scan_fern': dict(models=('fern_02',), alt='fern', what='scanned low ferns, 0.2 to 0.45 m high'),
    'scan_grass': dict(models=('grass_medium_01',), alt='turf', what='scanned tufts of dark grass, 10 to 15 cm'),
    'scan_tallgrass': dict(models=('grass_medium_02',), alt='seedgrass', what='scanned thin tufts of grass with stalks, to 0.4 m'),
    'scan_herb': dict(models=('shrub_01',), alt='nettle', what='scanned leafy herbs, 0.4 m, upright stems with leaves in pairs'),
    'scan_dandelion': dict(models=('dandelion_01',), alt=None, what='scanned dandelions, rosettes with flowers, 15 cm'),
    'scan_celandine': dict(models=('celandine_01',), alt=None, what='scanned celandine, low yellow flowers, 20 cm'),
    'scan_rosette': dict(models=('weed_plant_02',), alt=None, what='scanned flat rosettes of a weed, 25 cm across'),
    'scan_rock': dict(models=('rock_moss_set_01', 'rock_moss_set_02'), alt='stone', what='scanned mossy rocks, 0.3 to 1.2 m'),
    'scan_stone': dict(models=('stone_01', 'rock_07', 'rock_09', 'namaqualand_stones_01'), alt='stone', what='scanned loose stones, 7 to 30 cm'),
    'scan_nettle': dict(models=('nettle_plant',), alt='nettle', what='scanned young nettles, 20 cm'),
    'scan_tuft': dict(models=('grass_bermuda_01',), alt='turf', what='scanned small tufts of grass, 15 cm'),
    'scan_sprig': dict(models=('moss_01',), alt=None, what='scanned sprigs of moss, 4 cm'),
    'scan_shrub': dict(models=('shrub_02',), alt='bush', what='scanned shrubs, to 1.9 m across and 1.1 m high'),
    'scan_broom': dict(models=('wild_rooibos_bush',), alt='heather', what='scanned fine-leaved low bushes, 0.5 m'),
    'scan_roots': dict(models=('root_cluster_02', 'pine_roots', 'single_root'), alt='root', what='scanned plates of root lying on the surface, 1 to 2.4 m: for a fallen tree, not for a floor'),
    'scan_boulder': dict(models=('boulder_01',), alt='boulder', what='a scanned boulder, 1.8 m'),
    'scan_stump': dict(models=('tree_stump_01', 'tree_stump_02'), alt='stump', what='scanned stumps with their roots, 1.5 m across'),
    'scan_trunk': dict(models=('dead_tree_trunk', 'dead_tree_trunk_02'), alt='log', what='a scanned dead trunk lying, 3 m'),
    'scan_branch': dict(models=('dry_branches_medium_01',), alt='branch', what='scanned dry branches, 1.3 m'),
    'scan_bark': dict(models=('bark_debris_01',), alt='twig', what='scanned pieces of fallen bark, 0.3 to 0.6 m'),
    'scan_sapling': dict(models=('fir_sapling', 'pine_sapling_small'), alt='seedling_conifer', what='scanned young firs and pines, 1.3 m'),
}


def _scan_things(kind):
    """The (model, thing) pairs a scan kind can give, or [] where this library (or this kit) has none of them."""
    if not hasattr(assets, 'model'):
        return []
    have = assets.index() and assets._cache['by_id']
    out = []
    for m in SCANS[kind]['models']:
        it = have.get(m)
        if it and it.get('kind') == 'model':
            out += [(m, pc['name']) for pc in it['pieces']]
    return out


def kinds():
    """What make() can make: {kind: one line}; the scan_ kinds only where the library has their models."""
    out = {k: v['what'] for k, v in KINDS.items()}
    out.update({k: v['what'] for k, v in SCANS.items() if _scan_things(k)})
    return out


def _wet_copy(mat, wet):
    """A library material made wet: a copy that is darker and glossier, with the same named value as ours."""
    name = PREFIX + 'scan_' + _letters(zlib.crc32(mat.name_full.encode())) + _wet_tag(wet)
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = mat.copy()
    if 'asset_model' in m:       # assets.model would reuse this wet material after a save and reopen
        del m['asset_model']
    m.name = name
    nt = m.node_tree
    wetv = _wet_value(nt, wet, -400, 900)
    for b in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
        cs, rs = b.inputs['Base Color'], b.inputs['Roughness']
        if cs.is_linked:
            src = cs.links[0].from_socket
            nt.links.remove(cs.links[0])
            nt.links.new(_mixc(nt, _math(nt, 'MULTIPLY', wetv, 0.4, x=-200, y=900), src, (0.0, 0.0, 0.0), x=0, y=900), cs)
        if rs.is_linked:
            src = rs.links[0].from_socket
            nt.links.remove(rs.links[0])
            nt.links.new(_math(nt, 'MULTIPLY', src, _math(nt, 'MULTIPLY_ADD', wetv, -0.55, 1.0, x=-200, y=750), x=0, y=750), rs)
        else:
            rs.default_value *= 1.0 - 0.55 * wet
    _wet_mark(m, wet, 'leaf')
    return m


def _letters(number):
    """A number as eight letters. Blender lists the children of a collection by name and reads a run of digits in a
    name as one number, so the only digits in a source's name are fields of a fixed width: then that order and the
    plain order of the names are the same, and a point's `idx` means the same object in both."""
    return ''.join('abcdefghijklmnop'[int(c, 16)] for c in '%08x' % (number & 0xffffffff))


def _listed(coll):
    """The objects of a collection in the order in which Collection Info hands them out."""
    return sorted(coll.objects, key=lambda o: o.name.lower())


def _cached(key):
    hit = _cache.get(key)
    if hit:
        try:
            if all(bpy.data.objects.get(o.name) == o for o in hit['lods']):
                return hit
        except ReferenceError:
            pass  # build.py removes a failed region's new objects before trying the next region
        del _cache[key]


def _make_scan(kind, seed, trodden, wet):
    things = _scan_things(kind)
    if not things:
        raise KeyError('the library has no model for %r (%s)' % (kind, ', '.join(SCANS[kind]['models'])))
    piece = int(seed) % len(things)
    model, thing = things[piece]
    # The piece can repeat but the seed also controls the shape of a pressed plant.
    key = (kind, model, thing, int(seed) if trodden else None, float(trodden), float(wet))
    hit = _cached(key)
    if hit:
        return dict(hit, seed=int(seed))
    coll = _sources_collection()
    # the piece by its number, not by the name it was scanned under: see _letters for why names are kept plain
    tag = '%s_p%02d_%s' % (kind, piece, _letters(zlib.crc32(repr(key).encode())))
    lods, tris, size_m = [], [], None
    for lod in range(3):
        name = ('%s%s_L%d' % (PREFIX, tag, lod))[:63]
        ob = bpy.data.objects.get(name)
        if ob is None:
            ob = assets.model(model, collection=False, lod=lod, only=thing)[0]
            ob.name = name
            me = ob.data
            if trodden or wet:                                   # the library's mesh is shared by everyone: change a copy
                me = ob.data = me.copy()
                if 'asset_model' in me:    # a variant must never replace the library's shared original
                    del me['asset_model']
                me.name = name
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            if trodden:
                _press(co, trodden, seed)
                me.vertices.foreach_set('co', co.ravel())
                me.update()
            if wet:
                for i, m in enumerate(me.materials):
                    if m is not None and m.node_tree:
                        me.materials[i] = _wet_copy(m, wet)
            me.calc_loop_triangles()
            ob['under_tris'] = len(me.loop_triangles)
            ob['under_box'] = [float(q) for q in (co[:, 0].min(), co[:, 1].min(), co[:, 2].min(), co[:, 0].max(), co[:, 1].max(), co[:, 2].max())]
            ob['under_kind'] = kind
            ob['under_trodden'] = float(trodden)
            ob['under_piece'] = '%s: %s' % (model, thing)
            coll.objects.link(ob)
        lods.append(ob)
        tris.append(int(ob['under_tris']))
        if lod == 0:
            b = ob['under_box']
            size_m = (round(b[3] - b[0], 4), round(b[4] - b[1], 4), round(b[5], 4))
    out = dict(name=PREFIX + tag, kind=kind, seed=int(seed), lods=lods, size_m=size_m, tris=tris)
    _cache[key] = out
    return out


def _sources_collection():
    c = bpy.data.collections.get(PREFIX + 'sources')
    if c is None:
        c = bpy.data.collections.new(PREFIX + 'sources')      # never linked to a scene: these are only ever instanced
        c.use_fake_user = True
    return c


def make(kind, seed=0, size=None, trodden=0.0, wet=0.0, dry=0.0, **more):
    """One individual of a kind, at three levels of detail.

    kind      one of kinds()
    seed      another number, another individual (shape, size within the kind's range, colours)
    size      metres: the height of a plant, the length or width of a thing that lies; default by seed within the range
    trodden   0..1: flattened as if driven or walked on (laid over towards +X of the object and pressed down)
    wet       0..1: darker and glossier (rain); the same material value a wet treatment can turn later
    dry       0..1: more dead and yellow in it (late summer, a dry bank)
    more      what a kind takes beside (season='autumn' for bracken, count= for patches of litter, moss= for stones)

    Returns {'name', 'kind', 'seed', 'lods': [near, middle, far], 'size_m': (w, d, h), 'tris': [n0, n1, n2]}. The
    objects are linked to no scene; the same call again returns the same objects, so every instance shares one
    mesh. Level 0 is for what stands within about 6 m of a camera, level 1 to about 20 m, level 2 beyond."""
    if kind in SCANS:                                            # a scan comes as it was scanned: size and dry do nothing
        return _make_scan(kind, seed, trodden, wet)
    if kind not in KINDS:
        raise KeyError('no kind %r; kinds: %s' % (kind, ', '.join(sorted(kinds()))))
    K = KINDS[kind]
    P = dict(K.get('extra', {}))
    P.update(more)
    rs = _rng('size', kind, seed)
    P['size'] = float(size) if size is not None else float(K['size'][0] + (K['size'][1] - K['size'][0]) * rs.uniform(0, 1))
    P['wet'], P['dry'], P['trodden'] = float(wet), float(dry), float(trodden)
    key = (kind, int(seed)) + tuple(sorted((k, repr(v)) for k, v in P.items()))
    tag = '%s_s%05d_%s' % (kind, int(seed), _letters(zlib.crc32(repr(key).encode())))
    hit = _cached(key)
    if hit:
        return hit
    t0 = time.time()
    P['budget'] = K['budget']
    mats = [_material('foliage', wet), _material('wood', wet)]
    if K['fn'] is _g_stone:
        rock = _pick(*(P.get('rock') and [P['rock']] or ['rock_boulder_dry', 'dry_riverbed_rock', 'mossy_rock']))
        mats.append(_overlay_material('rock', rock, scale_m=max(0.5, min(2.0, P['size'] * 2.5)), wet=wet, value=0.62))
    elif K.get('mats') == 'bark':                                # bark by the mesh's UVs (metres), then the sawn face
        bark = _pick(*(P.get('bark') and [P['bark']] or (['pine_bark', 'bark_brown_02'] if seed % 2 else ['bark_brown_02', 'pine_bark'])))
        mats.append(_overlay_material('bark', bark, scale_m=1.0, wet=wet, mapping='uv', repeat=1.0 if bark == 'bark_brown_02' else 0.6, relief_mm=12.0))
        mats.append(_cutwood_material(wet))
    coll = _sources_collection()
    lods, tris, size_m = [], [], None
    for lod in range(3):
        name = '%s%s_L%d' % (PREFIX, tag, lod)
        ob = bpy.data.objects.get(name)
        if ob is None:
            g = _Geo()
            K['fn'](g, _rng(kind, seed), lod, P)
            g.press(trodden, seed)
            me = g.mesh(name, mats)
            ob = bpy.data.objects.new(name, me)
            coll.objects.link(ob)
            V = g.arrays()[0]
            ob['under_tris'] = g.tris()
            ob['under_box'] = [float(q) for q in (V[:, 0].min(), V[:, 1].min(), V[:, 2].min(), V[:, 0].max(), V[:, 1].max(), V[:, 2].max())]
            ob['under_kind'] = kind
            ob['under_trodden'] = float(trodden)
        lods.append(ob)
        tris.append(int(ob['under_tris']))
        if lod == 0:
            b = ob['under_box']
            size_m = (round(b[3] - b[0], 4), round(b[4] - b[1], 4), round(b[5], 4))
    out = dict(name=PREFIX + tag, kind=kind, seed=int(seed), lods=lods, size_m=size_m, tris=tris)
    _cache[key] = out
    if time.time() - t0 > 0.5:
        _say('make', t0, kind=kind, seed=seed, tris=tris)
    return out


# ------------------------------------------------------------------ the ground as numbers
def _blur(A, r):
    """A box blur of r cells, run twice (the mean over a soft disc), edges held."""
    r = int(max(1, round(r)))
    for axis in (0, 1):
        for _ in range(2):
            pad = [(0, 0), (0, 0)]
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(A, pad, mode='edge'), axis=axis)
            n = A.shape[axis]
            hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
            lo = np.take(c, np.arange(0, n), axis=axis)
            A = (hi - lo) / (2 * r + 1)
    return A


def _polylines(passes):
    """Where things pass, as a list of (k, 2) arrays: from arrays of points, or from anything with .at(s) and .length."""
    out = []
    if passes is None:
        return out
    if (hasattr(passes, 'at') or (isinstance(passes, np.ndarray) and passes.ndim == 2)
            or (isinstance(passes, (list, tuple)) and len(passes) and not hasattr(passes[0], 'at')
                and np.asarray(passes[0]).ndim == 1)):
        passes = [passes]
    for p in passes:
        if hasattr(p, 'at') and hasattr(p, 'length'):
            s = np.linspace(0.0, float(p.length), max(2, int(float(p.length) / 1.0) + 1))
            q = p.at(s)
            q = q[0] if isinstance(q, (tuple, list)) else q
            out.append(np.asarray(q, float)[:, :2])
        else:
            line = np.asarray(p, float)
            if line.ndim != 2 or line.shape[1] < 2 or not len(line):
                raise ValueError('expected a path with at least one XY position')
            # A stationary camera has a single, zero-length segment.
            out.append(np.repeat(line[:, :2], 2, axis=0) if len(line) == 1 else line[:, :2])
    return out


LAND = ('grass', 'forest', 'dirt', 'mud', 'sand')    # the kinds of a course's ground that a floor fills and plants stand on


def _paved(me):
    """The faces that carry a material a paving laid (custom property `paving`), or None if there is none."""
    slots = list(me.materials)
    kept = np.array([m is not None and m.get('paving') is not None for m in slots], bool)
    if not kept.any():
        return None
    idx = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get('material_index', idx)
    return kept[np.clip(idx, 0, len(slots) - 1)]


def _owned(ob, kinds=LAND):
    """Which faces of a ground object are a floor's to fill, to cut and to plant. A plain terrain: all (None). A
    piece of a course that gave every face the slot of its kind (ob['slots']): the faces in the slots of land and
    verge, so that no face is left between the paving's and the floor's. A piece without slots (ob['part'], point
    attribute `kind`, ob['kinds']): the faces whose every corner is land or verge. The road and its shoulder are
    the paving's, and so is every face a paving laid its material on (the first of the land where its edge layer
    says so): those are left as they are."""
    me = ob.data
    att = me.attributes.get('kind')
    names = ob.get('kinds')
    paved = _paved(me)
    slots = list(ob.get('slots') or [])
    if slots and len(me.materials) >= len(slots):
        mine = np.zeros(len(me.materials), bool)                # a slot someone added after the course's is not ours
        mine[:len(slots)] = [nm in kinds for nm in slots]
        idx = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get('material_index', idx)
        own = mine[np.clip(idx, 0, len(mine) - 1)]
        return own if paved is None else own & ~paved
    if att is None or names is None or att.domain != 'POINT':
        if ob.get('part') not in (None, 'land', 'left', 'right'):
            return np.zeros(len(me.polygons), bool)
        return None if paved is None else ~paved
    k = np.empty(len(me.vertices), np.int32)
    att.data.foreach_get('value', k)
    ok = np.isin(k, [i for i, nm in enumerate(names) if nm in kinds])
    start = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_start', start)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    own = np.add.reduceat((~ok[lv]).astype(np.int32), start) == 0
    return own if paved is None else own & ~paved


def _lay(ob, mat, own):
    """Give the floor's material to the faces that are a floor's, and to no other. A slot that only those faces
    use takes it; where they share a slot with other faces they get a slot of their own. A material that a paving
    laid before (custom property `paving`) stays where it is. Returns the number of faces."""
    me = ob.data
    n = len(me.polygons)
    own = np.ones(n, bool) if own is None else own.copy()
    idx = np.zeros(n, np.int32)
    me.polygons.foreach_get('material_index', idx)
    slots = list(me.materials)
    if slots:
        kept = np.array([m is not None and m.get('paving') is not None for m in slots])
        own &= ~kept[np.clip(idx, 0, len(slots) - 1)]
    if not own.any():
        return 0
    if not slots:
        if not own.all():
            me.materials.append(None)                           # what is not a floor's keeps an empty slot
        me.materials.append(mat)
        if not own.all():
            idx[own] = 1
            me.polygons.foreach_set('material_index', idx)
        return int(own.sum())
    others = set(np.unique(idx[~own]).tolist())
    target = None
    for k in sorted(set(np.unique(idx[own]).tolist()) - others):
        if k < len(me.materials):
            me.materials[k] = mat
            target = k if target is None else target
    rest = own & (np.isin(idx, list(others)) | (idx >= len(slots)))
    if rest.any():
        if target is None:
            me.materials.append(mat)
            target = len(me.materials) - 1
        idx[rest] = target
        me.polygons.foreach_set('material_index', idx)
        me.update()
    return int(own.sum())


def _world_tris(objs, evaluated=True):
    """Vertices and triangles of mesh objects in world space, and a tree to cast rays at them. evaluated: with
    their modifiers, as they render."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get() if evaluated else None
    VV, TT, off = [], [], 0
    for source in objs:
        ob = source.evaluated_get(dg) if evaluated else source
        me = ob.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        M = np.array(ob.matrix_world)
        co = co.reshape(-1, 3).astype(float) @ M[:3, :3].T + M[:3, 3]
        me.calc_loop_triangles()
        tri = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', tri)
        VV.append(co)
        TT.append(tri.reshape(-1, 3) + off)
        off += len(co)
    V, T = np.concatenate(VV), np.concatenate(TT)
    return V, T, BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)


def _spread(Z, ok, rounds=64):
    """Heights for the nodes that have none (a hole, the rim beyond a mesh): spread outward from the ground that
    is there, node by node, so that a slope or a hollow beside an edge is measured against its neighbours and not
    against the mean of everything. What lies further than `rounds` nodes from any ground takes the mean."""
    Zf, have = np.where(ok, Z, 0.0), ok.copy()
    for _ in range(rounds):
        if have.all():
            break
        P, H = np.pad(Zf * have, 1), np.pad(have.astype(float), 1)
        c = H[:-2, 1:-1] + H[2:, 1:-1] + H[1:-1, :-2] + H[1:-1, 2:]
        new = ~have & (c > 0)
        Zf[new] = (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:])[new] / c[new]
        have |= new
    Zf[~have] = Zf[ok].mean()
    return Zf


class Ground:
    """The ground as a grid of heights with what follows from it: slope, hollows, where water would stand, how far
    it is to where things pass. Made from mesh objects (their upper side, by rays from above), or from any function
    or object that gives a height: Ground(f, bounds=(x0, y0, x1, y1)) with f(xy) -> z, or an object with .height(xy)."""

    def __init__(self, ground, bounds=None, cell=None, passes=None, pass_width=2.0, near=None, height=None, kinds=LAND):
        t0 = time.time()
        self.objects = []
        self.course = height is not None and hasattr(height, 'kind') and hasattr(height, 'kinds')
        self.kinds = tuple(kinds)
        if isinstance(ground, bpy.types.Object):
            self.objects = [ground]
        elif isinstance(ground, (list, tuple)) and ground and isinstance(ground[0], bpy.types.Object):
            self.objects = list(ground)
        if self.objects and not (height is not None and bounds is not None):
            V, T, bvh = _world_tris(self.objects)
            if bounds is None:
                bounds = (V[:, 0].min(), V[:, 1].min(), V[:, 0].max(), V[:, 1].max())
            top = float(V[:, 2].max()) + 1.0
            self._surface, self._top = bvh, top
        elif bounds is None:
            raise ValueError('a ground that is a function needs bounds=(x0, y0, x1, y1)')
        self.bounds = tuple(float(b) for b in bounds)
        x0, y0, x1, y1 = self.bounds
        area = max((x1 - x0) * (y1 - y0), 1e-6)
        # a function answers a million points at once; rays at a mesh are cast one by one
        self.cell = float(cell) if cell else float(np.clip(math.sqrt(area / (1200000.0 if height is not None else 300000.0)), 0.05, 0.5))
        nx, ny = int(math.ceil((x1 - x0) / self.cell)) + 1, int(math.ceil((y1 - y0) / self.cell)) + 1
        self.nx, self.ny = nx, ny
        gx, gy = x0 + np.arange(nx) * self.cell, y0 + np.arange(ny) * self.cell
        X, Y = np.meshgrid(gx, gy)
        own = None
        self._height_fn = None
        if height is not None:                                   # a course (or any function) gives the heights: the same ground as everyone's
            f = self._height_fn = height.height if hasattr(height, 'height') else height
            P = np.stack([X.ravel(), Y.ravel()], -1)
            Z = np.asarray(f(P), float).reshape(ny, nx)
            if self.course:                                      # ... and says where the road and its shoulder are
                names = list(height.kinds)
                own = np.isin(np.asarray(height.kind(P)).reshape(ny, nx), [i for i, nm in enumerate(names) if nm in self.kinds])
        elif self.objects:
            Z = np.full(nx * ny, np.nan)
            down = (0.0, 0.0, -1.0)
            xs, ys = X.ravel().tolist(), Y.ravel().tolist()
            for i in range(nx * ny):
                hit = bvh.ray_cast((xs[i], ys[i], top), down)
                if hit[0] is not None:
                    Z[i] = hit[0][2]
            Z = Z.reshape(ny, nx)
        else:
            f = self._height_fn = ground.height if hasattr(ground, 'height') else ground
            Z = np.asarray(f(np.stack([X.ravel(), Y.ravel()], -1)), float).reshape(ny, nx)
        self.ok = ~np.isnan(Z)
        if not self.ok.any():
            raise ValueError('no ground under the given bounds')
        Zf = _spread(Z, self.ok)
        self.Z = Zf
        if own is None and self.objects and any(o.data.attributes.get('kind') is not None and o.get('kinds') for o in self.objects):
            own = self._own_from_faces()
        self.own = own                                           # None: all of it is land; else where plants may stand
        if own is not None:
            self.ok = self.ok & own
            if not self.ok.any():
                raise ValueError('no land or verge in this ground: all of it is road')
        gy_, gx_ = np.gradient(Zf, self.cell)
        self.N = _unit(np.stack([-gx_, -gy_, np.ones_like(Zf)], -1))
        self.slope = np.degrees(np.arccos(np.clip(self.N[..., 2], -1, 1)))
        self.hollow = _blur(Zf, 0.5 / self.cell) - Zf                 # metres: + in a hollow or a rut, - on a hump
        self.basin = _blur(Zf, 2.5 / self.cell) - Zf                  # the same over a wider reach: a ditch, a dip
        self.wetpot = np.clip(np.clip(self.basin / 0.3, 0, 1) * 0.6 + np.clip(self.hollow / 0.06, 0, 1) * 0.6, 0, 1)
        self.area = float(self.ok.sum()) * self.cell ** 2
        self.lines, self.cam = [], None
        self._paths(passes if passes is not None else [], pass_width, near)
        _say('ground', t0, cells='%d x %d' % (nx, ny), cell='%.2f m' % self.cell, area='%.0f m2' % self.area, passes=len(self.lines))

    def _paths(self, passes, pass_width, near):
        """What passes and the camera's path, as distances on the grid. floor() and cover() call this again when
        they are given paths for a Ground that exists: a floor's stay with the Ground, a cover's hold for that call."""
        if passes is not None or pass_width is not None:
            lines = _polylines(passes) if passes is not None else self.lines
            width = 2.0 if pass_width is None else pass_width
            w = np.broadcast_to(np.asarray(width, float), (len(lines),)) if lines else np.zeros(0)
            self.edge, self.along = self._distance(lines, w * 0.5)   # metres from the edge of what passes (- inside), its direction
            self.lines = lines
        if near is not None:
            cam = _polylines(near)
            self.cam = self._distance(cam, np.zeros(len(cam)))[0] if cam else None

    def _own_from_faces(self):
        """Where the ground is land or verge, from the faces of a course's pieces (by rays from above)."""
        V, T, bvh = _world_tris(self.objects, evaluated=False)   # the faces as they are stored: `_owned` counts those
        flag, off = np.ones(len(T), bool), 0
        for ob in self.objects:
            me = ob.data
            me.calc_loop_triangles()
            nt_ = len(me.loop_triangles)
            o = _owned(ob, self.kinds)
            if o is not None:
                pi = np.empty(nt_, np.int32)
                me.loop_triangles.foreach_get('polygon_index', pi)
                flag[off:off + nt_] = o[pi]
            off += nt_
        x0, y0 = self.bounds[:2]
        top = float(V[:, 2].max()) + 1.0
        out = np.zeros((self.ny, self.nx), bool)
        for j in range(self.ny):
            y = y0 + j * self.cell
            for i in range(self.nx):
                hit = bvh.ray_cast((x0 + i * self.cell, y, top), (0.0, 0.0, -1.0))
                if hit[0] is not None:
                    out[j, i] = flag[hit[2]]
        return out

    def _distance(self, lines, half):
        """Distance of every grid node from the nearest of the lines (less the line's half width), and the line's
        direction there."""
        n = self.nx * self.ny
        D = np.full(n, 1e9)
        A = np.zeros((n, 2))
        if not lines:
            return D.reshape(self.ny, self.nx), A.reshape(self.ny, self.nx, 2)
        x0, y0 = self.bounds[:2]
        X, Y = np.meshgrid(x0 + np.arange(self.nx) * self.cell, y0 + np.arange(self.ny) * self.cell)
        points = np.stack([X.ravel(), Y.ravel()], -1)
        a = np.concatenate([line[:-1] for line in lines])
        ab = np.concatenate([line[1:] for line in lines]) - a
        l2 = np.maximum((ab ** 2).sum(-1), 1e-12)
        widths = np.repeat(half, [len(line) - 1 for line in lines])
        directions = _unit(ab)

        def distances(p, ids):
            start, v = a[ids], ab[ids]
            t = np.clip(((p[:, None] - start) * v).sum(-1) / l2[ids], 0, 1)
            return np.linalg.norm(p[:, None] - (start + t[..., None] * v), axis=-1) - widths[ids]

        def visit(tile, ids):
            # Within a tile, each distance can change by at most its radius.
            # A segment more than two radii behind the closest at the centre
            # cannot win anywhere inside. Keep the input order to break ties.
            if len(ids) > 16 and tile.size * len(ids) > 4096:
                lo, hi = points[tile[0, 0]], points[tile[-1, -1]]
                d = distances(((lo + hi) * .5)[None], ids)[0]
                ids = ids[d <= d.min() + np.linalg.norm(hi - lo) + 1e-9]
            pairs = tile.size * len(ids)
            if tile.size > 1 and (pairs > 500000 or (pairs > 4096 and len(ids) > 16 and tile.size > 64)):
                axis = int(tile.shape[1] > tile.shape[0])
                for child in np.array_split(tile, 2, axis=axis):
                    visit(child, ids)
                return
            ix = tile.ravel()
            d = distances(points[ix], ids)
            j = d.argmin(1)
            D[ix] = d[np.arange(len(ix)), j]
            A[ix] = directions[ids[j]]

        visit(np.arange(n).reshape(self.ny, self.nx), np.arange(len(a)))
        return D.reshape(self.ny, self.nx), A.reshape(self.ny, self.nx, 2)

    def _at(self, grid, xy, nearest=False):
        x0, y0 = self.bounds[:2]
        fx = np.clip((xy[:, 0] - x0) / self.cell, 0, self.nx - 1.001)
        fy = np.clip((xy[:, 1] - y0) / self.cell, 0, self.ny - 1.001)
        if nearest:
            return grid[np.round(fy).astype(int), np.round(fx).astype(int)]
        ix, iy = fx.astype(int), fy.astype(int)
        u, v = fx - ix, fy - iy
        if grid.ndim == 3:
            u, v = u[:, None], v[:, None]
        return (grid[iy, ix] * (1 - u) * (1 - v) + grid[iy, ix + 1] * u * (1 - v)
                + grid[iy + 1, ix] * (1 - u) * v + grid[iy + 1, ix + 1] * u * v)

    def _contacts(self, xy, planting=False):
        """Height and normal where things stand. The grid is for density and colour: a bilinear sample of it can
        cross a hole or a ridge, so a function (a course) is asked for its own height at the very point and a mesh
        is hit by a ray; a ray that misses gives nan and nothing is put there."""
        if not len(xy):
            return np.zeros(0), np.zeros((0, 3))
        course_landing = planting and hasattr(self, '_plant_course')
        if course_landing and getattr(self, '_surface', None) is None:
            # The course grid is useful for density. Root positions and normals
            # need the actual triangles, including the gaps occupied by roads.
            terrain = [ob for ob in self.objects if ob.get('part') in ('left', 'right', 'land')]
            if not terrain:
                return np.full(len(xy), np.nan), np.zeros((len(xy), 3))
            vertices, _, self._surface = _world_tris(terrain)
            self._top = float(vertices[:, 2].max()) + 1.0
        if self._height_fn is not None and not course_landing:
            return np.asarray(self._height_fn(xy), float).reshape(-1), _unit(self._at(self.N, xy))
        if not self.objects or getattr(self, '_surface', None) is None:
            return self._at(self.Z, xy), _unit(self._at(self.N, xy))

        def hits():
            ray = self._surface.ray_cast
            for i in range(0, len(xy), 16384):
                for x, y in xy[i:i + 16384].tolist():
                    p, n, _, _ = ray((x, y, self._top), (0, 0, -1))
                    if p is None:
                        yield np.nan, 0., 0., 1.
                    elif n.z < 0:
                        yield p.z, -n.x, -n.y, -n.z
                    else:
                        yield p.z, n.x, n.y, n.z

        a = np.fromiter(hits(), dtype=(np.float64, 4), count=len(xy))
        if course_landing:
            C = self._plant_course
            u = C.under(xy)
            ok = np.isin(u.kind, [i for i, name in enumerate(C.kinds) if name in self.kinds])
            a[~ok | (u.water > 0.0), 0] = np.nan
        return a[:, 0], a[:, 1:]

    def height(self, xy):
        return self._contacts(np.asarray(xy, float))[0]

    def normal(self, xy):
        return self._contacts(np.asarray(xy, float))[1]

    def _bounds_test(self, xy):
        x0, y0, x1, y1 = self.bounds
        return (xy[:, 0] >= x0) & (xy[:, 0] <= x1) & (xy[:, 1] >= y0) & (xy[:, 1] <= y1)

    def inside(self, xy):
        xy = np.asarray(xy, float)
        hit = self._bounds_test(xy)
        if self._height_fn is not None or not self.objects or self.own is not None:
            hit &= self._at(self.ok, xy, True)                   # a function, or a ground with parts: the grid says what is land
        if self._height_fn is None and self.objects:
            hit &= np.isfinite(self.height(xy))                  # a mesh: only where a ray from above meets it
        return hit


def _as_ground(ground, passes, pass_width, near, for_cover=False):
    if not isinstance(ground, Ground):
        return Ground(ground, passes=passes, pass_width=pass_width, near=near)
    if passes is None and pass_width is None and near is None:
        return ground
    # A floor sets the paths and masks for later layers. A cover can override
    # distances for that call alone, leaving the floor's material masks intact.
    g = copy.copy(ground) if for_cover else ground
    g._paths(passes, pass_width, near)
    return g


def of_course(C, objects, near=None, width=None, reach=30.0, **kw):
    """The Ground of a course: its own heights and kinds (the same ground the wheels run on), the given pieces of
    course.mesh(C) to carry the floor, the route as what passes and, unless `near` says otherwise, as the camera's
    path. width: the paved width in metres if the road's own is not it; reach: metres to each side of the route."""
    s = np.linspace(0.0, float(C.length), max(2, int(C.length / 2.0) + 1))
    line = np.array([np.asarray(C.at(float(q)).pos, float)[:2] for q in s])
    if width is None:
        w = getattr(C, 'width', None)
        width = float(np.max(w(s))) if callable(w) else (float(w) if isinstance(w, (int, float)) else 4.0)
    b = (line[:, 0].min() - reach, line[:, 1].min() - reach, line[:, 0].max() + reach, line[:, 1].max() + reach)
    g = Ground(objects, bounds=b, passes=[line], pass_width=width, near=line if near is None else near, height=C, **kw)
    if hasattr(C, 'under') and any(ob.get('part') for ob in g.objects):
        g._plant_course = C
    return g


# ------------------------------------------------------------------ recipes: which kinds grow together, where, how thick
#   kinds    (kind, weight) or (kind, weight, {parameters of make})      seeds   individuals per kind
#   per_m2   instances per square metre where the layer is at full strength
#   pattern  'even' | 'clumped' (clump_m: size of thickets and clearings, cover: share of the area) |
#            'edge' (thickest at the edge of what passes, gone after edge_m) | 'away' (thin near it, full after edge_m);
#            two may be joined: 'away+clumped'
#   slope    (lo, hi) degrees      hollow  (lo, hi) metres of hollow (+) or hump (-)     wetland  True: only where water gathers
#   size     (lo, hi) factor per instance      align  how far it stands along the ground's normal      sink  metres into the ground
#   tread    'flatten' (flattened and thin where things pass) | 'none' (absent there) | 'stay'
#   reach    metres from a camera's path beyond which it is left out (thinning from half of that)
#   on, off  the name of a layer of the floor (FLOORS): only where it shows / only where it does not
def _L(name, kinds, per_m2, pattern='even', **kw):
    d = dict(name=name, kinds=kinds, per_m2=per_m2, pattern=pattern, seeds=5, clump_m=2.0, cover=0.5, edge_m=1.5, slope=(0, 50),
             hollow=None, wetland=False, size=(0.8, 1.25), align=0.25, sink=0.0, tread='none', reach=None, lean=0.6, on=None, off=None, ragged=0.35,
             begin=None, band=None, like=None)
    d.update(kw)
    return d


layer = _L       # for a recipe of one's own: cover(G, [under.layer('ferns', [('fern', 1)], 0.8, 'clumped'), ...])


LITTER = {   # what lies loose on each floor; floor() puts it down with the same masks as its material
    'conifer': [
        _L('needles', [('needles', 3), ('needles', 1, dict(needle=0.025, count=260))], 16, 'even', seeds=6, tread='stay', align=1.0, reach=14),
        _L('cones', [('cone_spruce', 3), ('cone_pine', 1)], 1.6, 'clumped', clump_m=3.0, cover=0.6, seeds=5, tread='stay', align=1.0, reach=25),
        _L('twigs', [('twig', 1)], 4.0, 'clumped', clump_m=2.0, cover=0.7, seeds=8, tread='stay', align=1.0, reach=22, size=(0.6, 1.5)),
        _L('pebbles', [('pebble', 1)], 0.8, 'clumped', clump_m=1.5, cover=0.4, seeds=6, tread='stay', align=1.0, reach=12),
    ],
    'broadleaf': [
        _L('leaf mat', [('litter_beech', 3), ('litter_oak', 2), ('litter_maple', 1)], 12, 'even', seeds=6, tread='stay', align=1.0, reach=16),
        _L('loose leaves', [('litter_beech', 2, dict(count=1)), ('litter_oak', 2, dict(count=1)), ('litter_maple', 1, dict(count=1))], 16, 'clumped',
           clump_m=1.2, cover=0.7, seeds=8, tread='stay', align=1.0, reach=9, size=(0.8, 1.2)),
        _L('twigs', [('twig', 1)], 3.0, 'clumped', clump_m=2.0, cover=0.6, seeds=8, tread='stay', align=1.0, reach=22, size=(0.6, 1.6)),
    ],
    'heath': [
        _L('pebbles', [('pebble', 1)], 2.5, 'clumped', clump_m=1.2, cover=0.45, seeds=6, tread='stay', align=1.0, reach=12),
        _L('twigs', [('twig', 1)], 2.5, 'even', seeds=6, tread='stay', align=1.0, reach=20, size=(0.5, 1.3)),
        _L('heather litter', [('needles', 1, dict(needle=0.012, count=200))], 6, 'even', seeds=6, tread='stay', align=1.0, reach=10),
        _L('cones', [('cone_pine', 1)], 0.5, 'clumped', clump_m=3.0, cover=0.4, seeds=5, tread='stay', align=1.0, reach=20),
    ],
    'meadow': [
        _L('pebbles', [('pebble', 1)], 0.3, 'clumped', clump_m=2.0, cover=0.3, seeds=5, tread='stay', align=1.0, reach=10),
    ],
    'verge': [
        _L('gravel', [('pebble', 1)], 14, 'edge', edge_m=0.4, seeds=8, tread='stay', align=1.0, reach=10, size=(0.3, 0.9)),
        _L('leaves', [('litter_birch', 2, dict(count=1)), ('litter_oak', 1, dict(count=1))], 7, 'edge', edge_m=1.2, seeds=8, tread='stay', align=1.0,
           reach=10, size=(0.8, 1.2)),
        _L('twigs', [('twig', 1)], 0.8, 'even', seeds=6, tread='stay', align=1.0, reach=18),
    ],
    'moor': [
        _L('pebbles', [('pebble', 1)], 0.2, 'clumped', clump_m=2.0, cover=0.3, seeds=5, tread='stay', align=1.0, reach=10),
    ],
    'roadside': [
        _L('gravel', [('pebble', 1)], 12, 'even', band=(-0.05, 0.45), ragged=0.2, seeds=8, tread='stay', align=1.0, reach=10, size=(0.3, 0.9)),
        _L('leaves', [('litter_birch', 2, dict(count=1)), ('litter_beech', 1, dict(count=1))], 9, 'edge', edge_m=1.0, seeds=8, tread='stay', align=1.0,
           reach=10, size=(0.8, 1.2)),
        _L('needles', [('needles', 3), ('needles', 1, dict(needle=0.025, count=260))], 14, 'even', seeds=6, tread='stay', align=1.0, reach=14, on='litter'),
        _L('cones', [('cone_spruce', 3), ('cone_pine', 1)], 1.2, 'clumped', clump_m=3.0, cover=0.6, seeds=5, tread='stay', align=1.0, reach=25, on='litter'),
        _L('twigs', [('twig', 1)], 2.0, 'clumped', clump_m=2.0, cover=0.7, seeds=8, tread='stay', align=1.0, reach=22, size=(0.6, 1.5)),
    ],
    'ditch': [
        _L('leaves', [('litter_birch', 1, dict(count=1)), ('litter_beech', 1, dict(count=1))], 9, 'even', seeds=8, tread='stay', align=1.0, reach=10,
           size=(0.8, 1.2), hollow=(0.02, 9)),
        _L('twigs', [('twig', 1)], 1.5, 'even', seeds=6, tread='stay', align=1.0, reach=18),
        _L('pebbles', [('pebble', 1)], 1.0, 'clumped', clump_m=1.5, cover=0.4, seeds=6, tread='stay', align=1.0, reach=12),
    ],
    'bank': [
        _L('pebbles', [('pebble', 1)], 9.0, 'even', seeds=8, tread='stay', align=1.0, slope=(12, 90), reach=14, on='stones', sink=0.012, size=(0.5, 2.2)),
        _L('twigs', [('twig', 1)], 1.2, 'even', seeds=6, tread='stay', align=1.0, reach=18, slope=(0, 90)),
    ],
}


def _R(place, floor_kind, source, layers):
    return dict(place=place, floor=floor_kind, layers=layers, **{'from': source})


WOOD = dict(tread='stay', align=1.0, sink=0.01, seeds=6)
MIXES = {
    'conifer': _R('conifer', 'conifer',
                  'a spruce plantation in mist (reference photograph): fine grass in tussocks between bare needle litter, moss where it is damp, '
                  'bilberry in mats, a few ferns, stumps and heaps of fallen twigs; little else for want of light', [
        _L('moss', [('moss', 1)], 11.0, 'even', seeds=8, align=0.9, size=(0.5, 2.0), reach=30, on='moss', sink=0.005),
        _L('hair grass', [('tussock', 1)], 2.8, 'clumped', clump_m=3.0, cover=0.42, seeds=7, tread='flatten', size=(0.6, 1.2), reach=70, off='bare'),
        _L('bilberry', [('bilberry', 1)], 9.0, 'clumped', clump_m=4.0, cover=0.28, seeds=6, size=(0.7, 1.3), reach=50, off='bare'),
        _L('ferns', [('scan_fern', 2), ('fern', 1)], 0.6, 'clumped', clump_m=3.5, cover=0.3, seeds=6, hollow=(-0.03, 9), size=(0.7, 1.2)),
        _L('seedlings', [('seedling_conifer', 1)], 0.12, 'clumped', clump_m=6.0, cover=0.4, seeds=6),
        _L('branches', [('branch', 1)], 0.14, 'clumped', clump_m=4.0, cover=0.5, **WOOD),
        _L('roots', [('root', 1)], 0.10, 'clumped', clump_m=2.5, cover=0.3, tread='stay', align=1.0, seeds=6),
        _L('stumps and logs', [('stump', 3), ('log', 1), ('scan_stump', 1)], 0.02, 'even', **WOOD),
        _L('stones', [('stone', 3), ('scan_stone', 1.5), ('boulder', 0.3), ('scan_rock', 1.5)], 0.1, 'clumped', clump_m=5.0, cover=0.35, seeds=6, align=1.0, sink=0.02, tread='stay'),
    ]),
    'broadleaf': _R('broadleaf', 'broadleaf',
                    'a beech wood in winter mist (reference photograph): a carpet of copper leaves, bare under the old trees; bramble, fern and '
                    'seedlings where light comes in, bracken at the edge, fallen branches left to rot', [
        _L('bramble', [('bramble', 1)], 0.09, 'clumped', clump_m=5.0, cover=0.3, seeds=6),
        _L('ferns', [('scan_fern', 2), ('fern', 1)], 0.7, 'clumped', clump_m=3.0, cover=0.35, seeds=6, size=(0.7, 1.2)),
        _L('bracken', [('bracken', 1)], 2.5, 'clumped', clump_m=6.0, cover=0.2, seeds=7, tread='flatten', lean=1.0),
        _L('old bracken', [('deadbracken', 1)], 0.5, 'clumped', clump_m=6.0, cover=0.2, seeds=5, tread='stay', align=1.0),
        _L('seedlings', [('seedling_broadleaf', 1)], 0.7, 'clumped', clump_m=2.5, cover=0.45, seeds=8, reach=40),
        _L('wood grass', [('tussock', 1)], 0.5, 'clumped', clump_m=3.0, cover=0.3, seeds=6, tread='flatten', size=(0.5, 0.9), reach=60),
        _L('moss', [('moss', 1)], 10.0, 'even', seeds=8, align=0.9, size=(0.5, 2.0), reach=30, on='moss', sink=0.005),
        _L('branches', [('branch', 1)], 0.16, 'clumped', clump_m=4.0, cover=0.55, **WOOD),
        _L('stumps and logs', [('stump', 1), ('log', 1), ('scan_trunk', 0.5)], 0.02, 'even', **WOOD),
        _L('stones', [('stone', 1)], 0.05, 'clumped', clump_m=5.0, cover=0.3, seeds=6, align=1.0, sink=0.02, tread='stay'),
    ]),
    'heath': _R('heath', 'heath',
                'plain observation of a lowland heath: heather in a broken sheet, bilberry and moss between, pale tussocks, bare sand on '
                'the paths, bracken coming in from the edge, young pines seeding in', [
        _L('heather', [('heather', 3), ('scan_broom', 1)], 9.0, 'clumped', clump_m=3.0, cover=0.68, seeds=8, size=(0.7, 1.3), tread='none', reach=60, off='sand'),
        _L('bilberry', [('bilberry', 1)], 6.0, 'clumped', clump_m=2.5, cover=0.22, seeds=6, size=(0.7, 1.2), reach=45),
        _L('tussocks', [('tussock', 1, dict(dry=0.5))], 1.3, 'clumped', clump_m=2.5, cover=0.45, seeds=6, tread='flatten', reach=70),
        _L('moss', [('moss', 1)], 10.0, 'even', seeds=8, align=0.9, size=(0.5, 2.0), reach=30, on='moss', sink=0.005),
        _L('bracken', [('bracken', 1)], 2.2, 'clumped', clump_m=8.0, cover=0.16, seeds=6, tread='flatten'),
        _L('young pines', [('seedling_conifer', 1)], 0.08, 'clumped', clump_m=7.0, cover=0.4, seeds=6),
        _L('stones', [('stone', 1), ('scan_stone', 1), ('boulder', 0.15)], 0.12, 'clumped', clump_m=4.0, cover=0.4, seeds=6, align=1.0, sink=0.02, tread='stay'),
        _L('dead wood', [('branch', 1)], 0.03, 'even', **WOOD),
    ]),
    'meadow': _R('meadow', 'meadow',
                 'plain observation of an unmown field edge in late summer: short grass everywhere, taller grass in seed in drifts, tussocks '
                 'where it is rough, docks, nettles and tall dead umbels in groups, flattened lines where people and wheels pass', [
        _L('turf', [('turf', 1)], 190, 'even', seeds=8, tread='flatten', size=(0.8, 1.5), reach=12, off='bare'),
        _L('herbs', [('scan_dandelion', 1), ('scan_rosette', 2), ('scan_celandine', 1), ('scan_grass', 2)], 1.6, 'clumped', clump_m=1.8, cover=0.5, seeds=6, tread='flatten', reach=14),
        _L('long grass', [('seedgrass', 1)], 16, 'clumped', clump_m=2.5, cover=0.62, seeds=8, tread='flatten', size=(0.7, 1.2), reach=45),
        _L('tussocks', [('tussock', 1)], 1.2, 'clumped', clump_m=4.0, cover=0.4, seeds=6, tread='flatten', reach=70),
        _L('docks', [('dock', 1)], 0.5, 'clumped', clump_m=3.0, cover=0.3, seeds=6, tread='flatten'),
        _L('umbels', [('umbel', 1)], 0.5, 'clumped', clump_m=4.0, cover=0.25, seeds=6),
        _L('nettles', [('nettle', 2), ('scan_nettle', 1)], 2.5, 'clumped', clump_m=5.0, cover=0.12, seeds=6),
        _L('far grass', [('sward', 1)], 0.5, 'even', seeds=6, size=(0.8, 1.3), align=0.6, begin=12, off='bare'),
    ]),
    'verge': _R('verge', 'verge',
                'a grassy verge beside a well-used way: grass kept short and thin by wheels at the '
                'edge, longer a step away, docks, nettles and dead umbels behind it, rushes where the water stands, bramble and scrub at the back', [
        _L('turf', [('turf', 1)], 230, 'away', edge_m=0.1, ragged=0.16, seeds=8, tread='flatten', size=(0.8, 1.6), reach=12),
        _L('herbs', [('scan_dandelion', 1), ('scan_rosette', 2), ('scan_grass', 2)], 2.0, 'away+clumped', edge_m=0.3, clump_m=1.5, cover=0.5, seeds=6, reach=14),
        _L('long grass', [('seedgrass', 1)], 15, 'away', edge_m=1.5, seeds=8, size=(0.7, 1.2), reach=45, lean=1.0),
        _L('tussocks', [('tussock', 1)], 1.4, 'clumped', clump_m=3.0, cover=0.45, seeds=6, reach=70),
        _L('rushes', [('rush', 1)], 2.0, 'clumped', clump_m=2.0, cover=0.6, seeds=5, wetland=True),
        _L('weeds', [('dock', 2), ('nettle', 2), ('umbel', 1), ('scan_nettle', 1), ('scan_shrub', 1)], 1.8, 'away+clumped', edge_m=2.2, seeds=5, clump_m=3.0, cover=0.5),
        _L('ferns', [('scan_fern', 2), ('fern', 1)], 0.5, 'away', edge_m=3.0, seeds=5),
        _L('scrub', [('bramble', 2), ('bush', 1)], 0.12, 'away', edge_m=4.5, seeds=5),
        _L('stones', [('stone', 1), ('scan_stone', 1)], 0.06, 'even', seeds=6, align=1.0, sink=0.02, tread='stay'),
        _L('far grass', [('sward', 1)], 0.5, 'even', seeds=6, size=(0.8, 1.3), align=0.6, begin=12, band=(0.6, 1e6)),
    ]),
    'ditch': _R('ditch', 'ditch',
                'a drainage ditch: rushes and silt at the bottom, ferns and long grass on its '
                'sides, nettles and bramble along the top, branches fallen across', [
        _L('rushes', [('rush', 1)], 3.0, 'even', seeds=6, wetland=True, size=(0.6, 1.1)),
        _L('ferns', [('scan_fern', 2), ('fern', 1)], 1.2, 'clumped', clump_m=2.0, cover=0.5, seeds=6, slope=(12, 60)),
        _L('long grass', [('seedgrass', 1), ('tussock', 0.3)], 9, 'clumped', clump_m=2.0, cover=0.6, seeds=6, hollow=(-9, 0.12), reach=45),
        _L('turf', [('turf', 1)], 120, 'clumped', clump_m=1.5, cover=0.6, seeds=8, hollow=(-9, 0.1), reach=12),
        _L('nettles', [('nettle', 2), ('dock', 1), ('scan_nettle', 1)], 0.9, 'clumped', clump_m=3.0, cover=0.35, seeds=5, hollow=(-9, 0.05)),
        _L('bramble', [('bramble', 1)], 0.08, 'even', seeds=5, hollow=(-9, 0.03)),
        _L('branches', [('branch', 1)], 0.12, 'even', **WOOD),
        _L('stones', [('stone', 1), ('scan_stone', 1)], 0.2, 'clumped', clump_m=2.0, cover=0.4, seeds=6, align=1.0, sink=0.02, tread='stay'),
        _L('far grass', [('sward', 1)], 0.5, 'even', seeds=6, size=(0.8, 1.3), align=0.6, begin=12, hollow=(-9, 0.1)),
    ]),
    'bank': _R('bank', 'bank',
               'a cut bank beside a forest track (reference photograph): bare earth and stones where it is steep, roots hanging out of it, grass '
               'tussocks drooping over its top edge, ferns and moss where it holds water, bilberry and heather on top', [
        _L('roots', [('root', 1)], 0.3, 'even', seeds=8, tread='stay', align=1.0, slope=(22, 90), size=(0.4, 0.9)),
        _L('stones', [('stone', 3), ('scan_stone', 2), ('boulder', 0.2), ('scan_rock', 1)], 0.5, 'clumped', clump_m=2.0, cover=0.5, seeds=8, align=1.0, sink=0.03, tread='stay', slope=(15, 90), on='stones'),
        _L('ferns', [('scan_fern', 2), ('fern', 1)], 0.9, 'clumped', clump_m=2.0, cover=0.45, seeds=6, slope=(8, 45)),
        _L('tussocks', [('tussock', 1)], 3.0, 'clumped', clump_m=2.5, cover=0.6, seeds=7, slope=(0, 30), reach=70),
        _L('tufts on the face', [('tussock', 2), ('fern', 1), ('seedgrass', 1)], 0.6, 'clumped', clump_m=1.5, cover=0.4, seeds=6, slope=(28, 65), size=(0.3, 0.6), reach=60),
        _L('moss', [('moss', 1)], 10.0, 'even', seeds=8, align=0.95, size=(0.5, 2.0), slope=(0, 50), reach=30, on='moss', sink=0.005),
        _L('bilberry and heather', [('bilberry', 2), ('heather', 1), ('scan_broom', 0.5)], 5.0, 'clumped', clump_m=3.0, cover=0.3, seeds=6, slope=(0, 18), reach=50),
        _L('seedlings', [('seedling_conifer', 1), ('seedling_broadleaf', 1)], 0.2, 'even', seeds=5, slope=(0, 35)),
        _L('branches', [('branch', 1)], 0.08, 'even', slope=(0, 25), **WOOD),
        _L('far grass', [('sward', 1)], 0.5, 'even', seeds=6, size=(0.8, 1.3), align=0.6, begin=12, slope=(0, 30)),
    ]),
    'moor': _R('moor', 'moor',
               'wet open ground with tussocks of moor-grass standing shoulder to shoulder, tawny '
               'and gold, each rush sheaf alone where water stands, dark heather hummocks, short green grass only where feet and wheels keep it', [
        _L('short grass', [('turf', 1)], 200, 'even', band=(-0.1, 1.6), ragged=0.3, seeds=8, tread='flatten', size=(0.8, 1.5), reach=12, lean=-0.4),
        _L('moor-grass', [('tussock', 1, dict(dry=0.85))], 3.0, 'clumped', clump_m=5.0, cover=0.8, band=(0.9, 1e6), seeds=8, size=(1.1, 2.0), reach=24, off='bare'),
        _L('moor-grass mass', [('sward', 1, dict(tawny=1.0, dry=0.9, blades=420, wide=0.6))], 1.3, 'clumped', like='moor-grass', clump_m=5.0, cover=0.8, band=(0.9, 1e6),
           seeds=6, size=(1.0, 1.6), align=0.6, reach=28, off='bare'),
        _L('rushes', [('rush', 1)], 1.6, 'clumped', clump_m=2.5, cover=0.5, seeds=5, wetland=True),
        _L('heather', [('heather', 1)], 5.0, 'clumped', clump_m=2.2, cover=0.18, band=(1.5, 1e6), seeds=6, size=(1.4, 2.4), reach=60),
        _L('dead stalks', [('stalks', 1)], 0.15, 'clumped', clump_m=5.0, cover=0.3, band=(1.2, 1e6), seeds=6),
        _L('young spruce', [('seedling_conifer', 1)], 0.03, 'clumped', clump_m=9.0, cover=0.4, band=(2.0, 1e6), seeds=6, size=(0.6, 2.4)),
        _L('far moor-grass', [('sward', 1, dict(tawny=1.0, dry=0.9))], 1.0, 'clumped', like='moor-grass', clump_m=5.0, cover=0.8, band=(0.9, 1e6), seeds=6,
           size=(1.0, 1.6), align=0.6, begin=14, off='bare'),
    ]),
    'roadside': _R('roadside', 'roadside',
                   'a mown strip along a wood, then rank grass, tall herbs, rushes in wet places, patches of bracken, moss, young spruce, '
                   'bramble, stumps, fallen branches and needle litter', [
        _L('mown strip', [('turf', 1)], 230, 'even', band=(-0.1, 1.3), ragged=0.22, seeds=8, tread='flatten', size=(0.8, 1.6), reach=12, lean=-0.5),
        _L('edge grass', [('tussock', 2), ('seedgrass', 1)], 2.2, 'clumped', clump_m=1.6, cover=0.55, band=(0.03, 0.5), ragged=0.12, seeds=6, size=(0.45, 0.8),
           lean=-1.3, reach=70),
        _L('herbs', [('scan_dandelion', 1), ('scan_rosette', 2), ('scan_grass', 2)], 1.6, 'clumped', band=(0.2, 2.0), clump_m=1.5, cover=0.5, seeds=6, reach=14),
        _L('rank grass', [('seedgrass', 1)], 15, 'even', band=(1.1, 1e6), ragged=0.3, seeds=8, size=(0.7, 1.2), reach=40, off='litter'),
        _L('rank mass', [('sward', 1, dict(blades=420, wide=0.6))], 0.8, 'even', band=(1.2, 1e6), ragged=0.3, seeds=6, size=(0.9, 1.5), align=0.6, reach=24,
           off='litter'),
        _L('tussocks', [('tussock', 1)], 1.7, 'clumped', clump_m=3.0, cover=0.5, band=(0.8, 1e6), seeds=6, reach=70, off='litter'),
        _L('rushes', [('rush', 1)], 2.0, 'clumped', clump_m=2.0, cover=0.6, seeds=5, wetland=True),
        _L('bracken', [('bracken', 1)], 2.4, 'clumped', clump_m=7.0, cover=0.4, band=(1.8, 1e6), seeds=7, tread='flatten', lean=1.0, reach=30),
        _L('old bracken', [('deadbracken', 1)], 0.6, 'clumped', like='bracken', clump_m=7.0, cover=0.4, band=(1.8, 1e6), seeds=5, tread='stay', align=1.0, reach=30),
        _L('bracken beds', [('brackenbed', 1)], 0.24, 'clumped', like='bracken', clump_m=7.0, cover=0.4, band=(1.8, 1e6), seeds=6, size=(0.8, 1.25), align=0.6, begin=20),
        _L('dead stalks', [('stalks', 2), ('umbel', 1)], 0.3, 'clumped', clump_m=4.0, cover=0.3, band=(1.2, 1e6), seeds=6, off='litter'),
        _L('ferns', [('scan_fern', 2), ('fern', 1)], 0.35, 'clumped', clump_m=3.0, cover=0.4, band=(1.5, 1e6), seeds=5),
        _L('young spruce', [('seedling_conifer', 1)], 0.09, 'clumped', clump_m=8.0, cover=0.5, band=(1.4, 1e6), seeds=7, size=(0.5, 2.4)),
        _L('bramble', [('bramble', 1)], 0.05, 'even', band=(2.5, 1e6), seeds=5),
        _L('moss', [('moss', 1)], 10.0, 'even', seeds=8, align=0.9, size=(0.5, 2.0), reach=30, on='moss', sink=0.005),
        _L('stumps and branches', [('branch', 6), ('stump', 1), ('scan_stump', 0.5)], 0.07, 'even', band=(2.5, 1e6), **WOOD),
        _L('stones', [('stone', 1), ('scan_stone', 1)], 0.05, 'even', seeds=6, align=1.0, sink=0.02, tread='stay'),
        _L('far grass', [('sward', 1)], 0.5, 'even', seeds=6, size=(0.8, 1.3), align=0.6, begin=12, band=(0.8, 1e6), off='litter'),
    ]),
}


def mix(place):
    """An editable recipe for cover, with a place, floor, observation and list of layers."""
    if place not in MIXES:
        raise KeyError('no mix %r; places: %s' % (place, ', '.join(sorted(MIXES))))
    return copy.deepcopy(MIXES[place])  # a builder may edit its own recipe


def places():
    return {k: v['from'] for k, v in MIXES.items()}


# ------------------------------------------------------------------ putting things down
def _euler(X, Y, Z):
    """Euler angles (XYZ, as Blender turns) of the frames whose axes are the rows of X, Y, Z."""
    b = -np.arcsin(np.clip(X[:, 2], -1, 1))
    a = np.arctan2(Y[:, 2], Z[:, 2])
    c = np.arctan2(X[:, 1], X[:, 0])
    return np.stack([a, b, c], -1)


def _scatter_tree(name, coll):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    inst, info = N.new('GeometryNodeInstanceOnPoints'), N.new('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value = coll
    info.inputs['Separate Children'].default_value = True
    info.inputs['Reset Children'].default_value = True
    inst.inputs['Pick Instance'].default_value = True
    for key, kind, sock in (('idx', 'INT', 'Instance Index'), ('rot', 'FLOAT_VECTOR', 'Rotation'), ('scl', 'FLOAT', 'Scale')):
        a = N.new('GeometryNodeInputNamedAttribute')
        a.data_type = kind
        a.inputs['Name'].default_value = key
        L.new(a.outputs['Attribute'], inst.inputs[sock])
    L.new(gi.outputs[0], inst.inputs['Points'])
    L.new(info.outputs[0], inst.inputs['Instance'])
    L.new(inst.outputs[0], go.inputs[0])
    return ng


def _scene_collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


SEASONAL = ('bracken', 'fern', 'bilberry', 'bush', 'bramble', 'umbel', 'brackenbed')   # kinds that take season=
RANK = dict(seedgrass=0.85, tussock=0.8, sward=0.8, nettle=0.5, dock=0.5)     # in autumn these are mostly dead and pale


def _reach(ob):
    """How far a made thing reaches sideways from its origin, in metres (the longest of its box's four sides)."""
    b = ob.get('under_box')
    return max(abs(b[0]), abs(b[1]), abs(b[3]), abs(b[4])) if b is not None else 0.0


def _field(G, layer, tag, seed=0, density=1.0, wet=0.0, dry=0.0, lod_m=(6.0, 18.0), collection=None, worn=0.85, zone=None, season=None):
    """One layer of a recipe as one instancing object on the ground G. Returns the object, or None when nothing grows."""
    t0 = time.time()
    rng = _rng('field', tag, layer['name'], seed)
    where = zone if callable(zone) else None                   # a function of points (N, 2) -> share 0..1, e.g. a stretch of a route
    zone = None if where else zone
    x0, y0, x1, y1 = zone or G.bounds
    lam = layer['per_m2'] * density
    if lam <= 0:
        return None
    area = (x1 - x0) * (y1 - y0)
    s = 1.0 / math.sqrt(lam)
    nx, ny = max(1, int(math.ceil((x1 - x0) / s))), max(1, int(math.ceil((y1 - y0) / s)))
    # candidates only where the layer can stand at all: on the ground, within its reach of the camera's path, in its
    # band beside what passes. A dense layer that grows in one narrow strip of a wide ground costs that strip only.
    m = 2.0 * G.cell + s + 0.5
    poss = _blur(G.ok.astype(float), 1.5) > 1e-6
    if G.cam is not None:
        if layer['reach']:
            poss &= G.cam < layer['reach'] + m
        if layer['begin']:
            poss &= G.cam > 0.5 * layer['begin'] - m
    elif layer['begin']:
        return None                                              # no camera's path: all is near, nothing needs a stand-in
    if layer['band']:
        poss &= (G.edge > layer['band'][0] - layer['ragged'] - m) & (G.edge < layer['band'][1] + layer['ragged'] + m)
    if 'edge' in layer['pattern'].split('+'):
        poss &= G.edge < 7.0 * layer['edge_m'] + m
    gi = np.clip(np.round((x0 + (np.arange(nx) + 0.5) * s - G.bounds[0]) / G.cell).astype(int), 0, G.nx - 1)
    gj = np.clip(np.round((y0 + (np.arange(ny) + 0.5) * s - G.bounds[1]) / G.cell).astype(int), 0, G.ny - 1)
    II, JJ = [], []
    rows = max(1, int(4e6 // nx))
    for j0 in range(0, ny, rows):
        aj, bi = np.nonzero(poss[gj[j0:j0 + rows]][:, gi])
        II.append(bi.astype(np.int32))
        JJ.append((aj + j0).astype(np.int32))
    ii, jj = np.concatenate(II), np.concatenate(JJ)
    if len(ii) > 8e6:                                            # more would not fit a build's time; say so and thin
        _say('field', t0, name=layer['name'], warning='%.1f million candidates thinned to 8 million' % (len(ii) / 1e6))
        pick = np.sort(rng.choice(len(ii), 8000000, replace=False))
        ii, jj = ii[pick], jj[pick]
    if not len(ii):
        return None
    u = rng.uniform(0, 1, (len(ii), 2))
    xy = np.stack([x0 + (ii + u[:, 0]) * s, y0 + (jj + u[:, 1]) * s], -1)
    xy = xy[G._bounds_test(xy) & G._at(G.ok, xy, True) & (xy[:, 0] <= x1) & (xy[:, 1] <= y1)]
    if not len(xy):
        return None
    salt = zlib.crc32((tag + (layer['like'] or layer['name'])).encode()) % 9973 + 31 * seed
    w = np.ones(len(xy)) if where is None else np.clip(np.asarray(where(xy), float), 0.0, 1.0)
    pat = layer['pattern'].split('+')
    E = G._at(G.edge, xy)
    if 'clumped' in pat:
        f = _fbm(xy[:, 0] / layer['clump_m'], xy[:, 1] / layer['clump_m'], salt, 3)
        thr = 0.5 + (0.5 - layer['cover']) * 0.62
        w *= _smooth(f, thr - 0.04, thr + 0.07)
    if 'edge' in pat:
        w *= np.where(E < 1e8, np.exp(-np.maximum(E, 0) / max(layer['edge_m'], 1e-3)) * (0.35 + 0.65 * _fbm(xy[:, 0] / 0.8, xy[:, 1] / 0.8, salt, 2) * 1.6), 0.0)
    if 'away' in pat:                                            # the line where it begins is ragged, never ruled
        rag = layer['ragged'] * _fbm(xy[:, 0] / 0.9, xy[:, 1] / 0.9, salt + 3, 3)
        w *= np.where(E < 1e8, _smooth(E - rag, -0.02, layer['edge_m']), 1.0)
    if layer['band']:                                            # a strip beside what passes: from lo to hi metres off its edge
        lo, hi = layer['band']
        Eb = E - layer['ragged'] * 2.0 * (_fbm(xy[:, 0] / 0.9, xy[:, 1] / 0.9, salt + 3, 3) - 0.5)
        w *= np.where(E < 1e8, _smooth(Eb, lo - 0.05, lo + 0.1) * (1.0 - _smooth(Eb, hi - 0.15, hi + 0.25)), 0.0)
    for key, sign in (('on', 1.0), ('off', -1.0)):               # with the floor's own layers (floor() must have run on this Ground)
        grid = getattr(G, 'masks', {}).get(layer[key]) if layer[key] else None
        if grid is not None:
            w *= _smooth(sign * G._at(grid, xy), -0.07, 0.05)
    sl = G._at(G.slope, xy)
    w *= _smooth(sl, layer['slope'][0] - 4, layer['slope'][0] + 1e-3) * (1 - _smooth(sl, layer['slope'][1], layer['slope'][1] + 6))
    if layer['hollow'] is not None:
        hol = G._at(G.hollow, xy)
        w *= _smooth(hol, layer['hollow'][0] - 0.02, layer['hollow'][0] + 0.02) * (1 - _smooth(hol, layer['hollow'][1] - 0.02, layer['hollow'][1] + 0.02))
    if layer['wetland']:
        w *= _smooth(G._at(G.wetpot, xy), 0.25, 0.6)
    # on what passes; and here and there wheels ran up to 0.4 m wide of its edge (the same stretches for every layer)
    on = E < 0.4 * _smooth(_fbm(xy[:, 0] / 7.0, xy[:, 1] / 7.0, 31 * seed + 5, 2), 0.55, 0.66) * (E < 1e8)
    tread = layer['tread']
    if tread == 'none':
        w = np.where(on, 0.0, w)
    elif tread == 'flatten':                                     # thin on the pass itself, pressed but still there beside it
        w = np.where(E < 0, w * (1.0 - worn), w)
    d = None
    if G.cam is not None:
        d = G._at(G.cam, xy)
        if layer['reach']:
            w *= np.clip((layer['reach'] - d) / (0.5 * layer['reach']), 0.0, 1.0) ** 1.5
        if layer['begin']:                                       # a mass that stands in where the small plants thin out
            w *= np.clip((d - 0.5 * layer['begin']) / (0.5 * layer['begin']), 0.0, 1.0)
    elif layer['begin']:
        return None                                              # no camera's path: all is near, nothing needs a stand-in
    keep = rng.uniform(0, 1, len(xy)) < np.clip(w, 0, 1)
    z, nrm = G._contacts(xy[keep], planting=True)
    hit = np.isfinite(z)
    if not hit.all():
        keep[keep] = hit
        z, nrm = z[hit], nrm[hit]
    xy, E, on = xy[keep], E[keep], on[keep]
    n = len(xy)
    if n == 0:
        return None
    d = d[keep] if d is not None else np.zeros(n)
    # ---- the individuals: every kind at several seeds and three levels of detail, flattened ones where things pass
    press = tread == 'flatten' and bool(on.any())
    kinds_, weights, names, lodobjs = [], [], [], []
    missing = []
    for item in layer['kinds']:
        kind, wt, par = item[0], item[1], (item[2] if len(item) > 2 else {})
        if kind in SCANS and not _scan_things(kind):             # this library has no such scan: the made kind instead
            alt = SCANS[kind]['alt']
            missing.append('%s -> %s' % (kind, alt or 'omitted'))
            kind = alt
            if kind is None:
                continue
        for i in range(layer['seeds']):
            for tr in ((0.0, 0.85) if press and i < 2 else (0.0,)):
                more = dict(par)                                 # a recipe may ask for a drier or wetter kind itself
                dk = max(0.0, dry, more.pop('dry', 0.0))
                if season in ('autumn', 'winter'):
                    if kind in SEASONAL:
                        more.setdefault('season', season)
                    dk = max(dk, RANK.get(kind, 0.0))
                a = make(kind, seed=1000 * (seed % 7) + i, wet=more.pop('wet', wet), dry=dk, trodden=tr, **more)
                kinds_.append((a, tr))
                weights.append(wt / layer['seeds'])
    if missing:
        _say('field', t0, name=layer['name'], warning='missing scans: ' + ', '.join(missing))
    if not kinds_:
        return None
    for a, tr in kinds_:
        lodobjs.append(a['lods'])
        names.extend(o.name for o in a['lods'])
    coll = bpy.data.collections.new(PREFIX + 'src_' + tag + '_' + layer['name'].replace(' ', '_'))
    original = {}
    for i, nm in enumerate(sorted(set(names))):
        source = bpy.data.objects[nm]
        if collection is not None:
            # Cycles reads the source pass index, but idpass labels only scene objects.
            # Separate region objects on the same meshes let two regions use the
            # same individual and still get separate crops.
            source = source.copy()
            source.name = collection.name + '_UNDER_src_%05d' % i
            source.hide_viewport = source.hide_render = True
            collection.objects.link(source)
        coll.objects.link(source)
        original[source.name] = nm
    order = {original[o.name]: i for i, o in enumerate(_listed(coll))}
    wts = np.asarray(weights)
    flat = np.array([tr > 0 for a, tr in kinds_])
    pk = np.empty(n, int)
    for mask, sel in ((on & press, flat), (~(on & press), ~flat)):
        m = int(mask.sum())
        if m:
            p = np.where(sel, wts, 0.0)
            pk[mask] = rng.choice(len(wts), m, p=p / p.sum())
    dm = np.asarray(lod_m, float) * float(np.clip(np.mean([a['size_m'][2] + max(a['size_m'][:2]) for a, tr in kinds_]) / 0.45, 0.6, 3.0))
    lod = (d > dm[0]).astype(int) + (d > dm[1]).astype(int)
    table = np.array([[order[o.name] for o in lods] for lods in lodobjs])
    idx = table[pk, lod]
    # ---- where each stands, how it is turned and how large
    z = z - layer['sink']
    up = _unit(np.array([0.0, 0.0, 1.0]) * (1 - layer['align']) + nrm * layer['align'])
    along = G._at(G.along, xy, True)
    if layer['lean'] and tread != 'stay' and (E < 1e8).any():   # what stands beside a pass leans away from it
        away = np.stack([-along[:, 1], along[:, 0]], -1)
        probe = xy + away * 0.2
        sign = np.where(G._at(G.edge, probe) > E, 1.0, -1.0)
        k = layer['lean'] * 0.45 * np.exp(-np.maximum(E, 0) / 0.45) * (E >= 0)
        up = _unit(up + np.concatenate([away * (sign * k)[:, None], np.zeros((n, 1))], 1))
    yaw = rng.uniform(0, 2 * math.pi, n)
    if press:                                                    # flattened along the way of travel, one way or the other
        heading = np.arctan2(along[:, 1], along[:, 0]) + np.where(rng.uniform(0, 1, n) < 0.5, 0.0, math.pi) + rng.normal(0, 0.35, n)
        yaw = np.where(on, heading, yaw)
    x = np.stack([np.cos(yaw), np.sin(yaw), np.zeros(n)], -1)
    X = _unit(x - (x * up).sum(-1, keepdims=True) * up)
    Y = np.cross(up, X)
    rot = _euler(X, Y, up)
    lo, hi = layer['size']
    scl = np.exp(rng.uniform(math.log(lo), math.log(hi), n))
    if G.cam is not None and layer['reach']:                     # what was thinned far away stands in for its neighbours
        scl *= 1.0 + 0.5 * np.clip((d - 0.5 * layer['reach']) / (0.5 * layer['reach']), 0, 1)
    # ---- a thing keeps all of itself off what passes, not only its origin: no branch, cane, log or boulder with
    # an end on a road. Litter under 0.3 m may lie there; a standing plant lower than 0.6 m may hang over the
    # edge by a hand (grass does), a taller one not at all: that is the height a vehicle fills.
    if tread != 'flatten' and (E < 1e8).any():
        r = np.array([_reach(lods[0]) for lods in lodobjs])[pk] * scl
        tall = np.array([(lods[0].get('under_box') or [0.0] * 6)[5] for lods in lodobjs])[pk] * scl >= 0.6
        off = (r >= 0.3) & (E < r - np.where(tall | (tread != 'none'), 0.0, 0.25))
        if off.any():
            xy, z, E, on, d, pk, lod, idx, rot, scl = (q[~off] for q in (xy, z, E, on, d, pk, lod, idx, rot, scl))
            n = len(xy)
            if n == 0:                                           # all of this layer would lie in the way
                for o in list(coll.objects) if collection is not None else []:
                    bpy.data.objects.remove(o)
                bpy.data.collections.remove(coll)
                return None
    dryv = np.clip((_fbm(xy[:, 0] / 6.0, xy[:, 1] / 6.0, salt + 5, 3) - 0.5) * 3.2 - G._at(G.hollow, xy) * 5.0 + dry, -1, 1)
    name = PREFIX + 'field_' + tag + '_' + layer['name'].replace(' ', '_')
    if collection is not None:
        name = collection.name + '_' + name
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set('co', np.concatenate([xy, z[:, None]], 1).astype(np.float32).ravel())
    me.attributes.new('idx', 'INT', 'POINT').data.foreach_set('value', idx.astype(np.int32))
    me.attributes.new('rot', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', rot.astype(np.float32).ravel())
    me.attributes.new('scl', 'FLOAT', 'POINT').data.foreach_set('value', scl.astype(np.float32))
    me.attributes.new('under_dry', 'FLOAT', 'POINT').data.foreach_set('value', dryv.astype(np.float32))
    me.attributes.new('lod', 'INT', 'POINT').data.foreach_set('value', lod.astype(np.int32))
    ob = bpy.data.objects.new(name, me)
    (collection or _scene_collection(PREFIX + 'fields')).objects.link(ob)
    ob.modifiers.new('scatter', 'NODES').node_group = _scatter_tree(name, coll)
    tri = np.array([[o['under_tris'] for o in lods] for lods in lodobjs])[pk, lod]
    ob['under_layer'] = layer['name']
    ob['under_sources'] = [o.name for o in _listed(coll)]       # what `idx` counts through
    ob['under_sink'] = float(layer['sink'])
    ob['under_instances'] = [int((lod == i).sum()) for i in range(3)]
    totals = [int(tri[lod == i].sum(dtype=np.int64)) for i in range(3)]
    ob['under_tris'] = totals if max(totals) < 2 ** 31 else [float(t) for t in totals]   # an ID integer is 32 bit; a double counts exactly
    ob['under_area_m2'] = float(G.area if zone is None else min(G.area, area))
    _say('field', t0, name=layer['name'], instances=n, lods=ob['under_instances'][:], tris=int(tri.sum(dtype=np.int64)))
    return ob


def cover(ground, place, seed=0, density=1.0, passes=None, pass_width=None, near=None, wet=0.0, dry=0.0, lod_m=(6.0, 18.0),
          worn=0.85, collection=None, zone=None, only=None, season=None):
    """Put the community of a place on a ground: one instancing object per layer of the recipe.

    ground       a mesh object, a list of them, or a Ground (make it once and share it between floor and cover)
    place        a name of places(), or a recipe of your own (a dict as mix() returns, or a list of layers)
    density      multiplies every layer (0.5: half as thick)
    passes       where things pass (lines of points, or anything with .at(s) and .length), pass_width metres wide:
                 what stands there is flattened or gone, what stands beside it leans away; `worn` 0..1 is how bare it is
    near         a camera's path (points): things take their level of detail from their distance to it
                 (`lod_m`, scaled by the size of the thing) and are thinned and left out beyond their reach
    wet, dry     0..1 for every plant; dryness also varies over the ground by itself (humps are drier)
    season       'autumn' or 'winter': bracken, fern, bilberry, bramble, bush and tall weeds take the season's look and
                 rank grass goes pale; None leaves every kind as its recipe has it (summer)
    zone         (x0, y0, x1, y1) to cover only a part; only: names of layers to put down
    Returns the list of field objects."""
    G = _as_ground(ground, passes=passes, pass_width=pass_width, near=near, for_cover=True)
    rec = mix(place) if isinstance(place, str) else place
    layers = rec['layers'] if isinstance(rec, dict) else rec
    tag = place if isinstance(place, str) else (rec.get('place', 'own') if isinstance(rec, dict) else 'own')
    out = []
    for layer in layers:
        if only and layer['name'] not in only:
            continue
        ob = _field(G, layer, tag, seed, density, wet, dry, lod_m, collection, worn, zone, season)
        if ob is not None:
            out.append(ob)
    return out


def cost(fields):
    """What fields cost: instances and triangles per level of detail, in all and per square metre of their ground."""
    rows, tot_i, tot_t, area = [], np.zeros(3, int), np.zeros(3, int), 0.0
    for ob in fields:
        i, t = np.array(ob['under_instances'][:]), np.array(ob['under_tris'][:], dtype=np.int64)
        rows.append(dict(layer=ob['under_layer'], instances=i.tolist(), tris=t.tolist()))
        tot_i += i
        tot_t += t
        area = max(area, float(ob['under_area_m2']))
    a = max(area, 1e-9)
    return dict(layers=rows, instances=tot_i.tolist(), tris=tot_t.tolist(), area_m2=area,
                instances_per_m2=round(float(tot_i.sum()) / a, 2), tris_per_m2=round(float(tot_t.sum()) / a, 1),
                gpu_mb=round((float(tot_i.sum()) * 360 + sum(o['under_tris'] for o in _sources_collection().objects) * 66) / 1e6, 1))


# ------------------------------------------------------------------ what climbs
def climb(target, seed=0, height=3.0, cover=0.5, leaf=0.055, foot=None, around=None, wet=0.0, lod=0, collection=None):
    """Ivy on a trunk, a wall, a rock or a post: stems that start at the foot of the target, creep up over its
    surface, wander, fork and thin out, with leaves standing off them, tips hanging.

    target    a mesh object or a list of them (the bark, the wall); it is only looked at, never changed
    height    metres above the foot that the longest stems reach
    cover     0..1: how many stems start and how often they fork (0.2 a few strands, 1 a trunk clothed)
    leaf      metres: the length of a leaf
    foot      the height (world z) where the target meets the ground; default its lowest point
    around    ((x, y), radius): let stems start only there (one side of a wall); default all round the foot
    lod       0 near, 1, 2: fewer and larger leaves, thinner stems left out
    Returns one mesh object, a child of the (first) target so that it goes where the target goes. The same call
    makes the same ivy again (and replaces the one it made before)."""
    t0 = time.time()
    objs = [target] if isinstance(target, bpy.types.Object) else list(target)
    V, T, bvh = _world_tris(objs)
    rng = _rng('climb', objs[0].name, seed)
    foot = float(V[:, 2].min()) if foot is None else float(foot)
    low = V[V[:, 2] < foot + 1.0]
    low = low if len(low) else V
    (x0, y0), (x1, y1) = low[:, :2].min(0) - 0.5, low[:, :2].max(0) + 0.5
    w, d = x1 - x0, y1 - y0
    hits = []
    for u in rng.uniform(0, 2 * (w + d), 240):                   # rays from a rectangle round the foot, inwards
        if u < w:
            o, dr = (x0 + u, y0), (0.0, 1.0)
        elif u < w + d:
            o, dr = (x1, y0 + u - w), (-1.0, 0.0)
        elif u < 2 * w + d:
            o, dr = (x1 - (u - w - d), y1), (0.0, -1.0)
        else:
            o, dr = (x0, y1 - (u - 2 * w - d)), (1.0, 0.0)
        hit = bvh.ray_cast((o[0], o[1], foot + rng.uniform(0.02, 0.3)), (dr[0], dr[1], 0.0), w + d)
        if hit[0] is None:
            continue
        p, n = np.array(hit[0]), np.array(hit[1])
        if around is not None and np.linalg.norm(p[:2] - np.asarray(around[0], float)) > float(around[1]):
            continue
        hits.append((p, n if n[0] * dr[0] + n[1] * dr[1] < 0 else -n))
    if not hits:
        raise ValueError('climb: nothing of the target stands within 30 cm above its foot (z %.2f)' % foot)
    girth = 2 * (w + d) * len(hits) / 240.0                      # metres round the foot (or along a wall), roughly
    n0 = int(np.clip(round(girth * (3.0 + 14.0 * cover)), 2, 80))
    up = np.array([0.0, 0.0, 1.0])
    queue = []
    for i in rng.choice(len(hits), n0, replace=len(hits) < n0):
        p, n = hits[i]
        dd = _unit(up - n * n[2] + rng.normal(0, 0.25, 3))
        queue.append((p, n, _unit(dd - n * (dd @ n)), height * rng.uniform(0.35, 1.0) ** 0.7, 0))
    step, fork = 0.035, 1.2 + 4.5 * cover
    limit = int(cover * 1.7 * max(girth, 0.3) * height / (0.45 * leaf ** 2) / 1.2) + 60   # points of stem: enough for the leaves that cover it
    stems, total = [], 0
    while queue and total < limit:
        p, n, d, top, gen = queue.pop(0)
        P, N = [p], [n]
        left = top * 1.6 * (0.55 ** gen)
        while left > 0 and p[2] < foot + top:
            side = np.cross(n, d)
            d = _unit(d + side * rng.normal(0, 0.3) + (up - n * n[2]) * 0.13)
            hit = bvh.find_nearest(tuple(p + d * step), 0.3)
            if hit[0] is None:
                break
            m = np.array(hit[1])
            if m @ n < -0.2:
                m = -m
            p, n = np.array(hit[0]), _unit(0.5 * n + 0.5 * m)
            d = _unit(d - n * (d @ n))
            P.append(p)
            N.append(n)
            left -= step
            if gen < 3 and rng.uniform() < fork * step:
                a = rng.choice((-1.0, 1.0)) * rng.uniform(0.5, 1.2)
                queue.append((p, n, _unit(d * math.cos(a) + np.cross(n, d) * math.sin(a)), top, gen + 1))
        if len(P) >= 3:
            stems.append((np.array(P), np.array(N), gen))
            total += len(P)
    g = _Geo()
    shape = _Leaf('heart', k=(4, 3, 2)[lod], aspect=0.95, fold=0.1, cup=-0.12, stalk=0.02)
    dark, mid, young = _c(0.09, 0.17, 0.06, 0.35), _c(0.14, 0.25, 0.08, 0.45), _c(0.26, 0.38, 0.12, 0.65)
    nleaf = 0
    for P, N, gen in stems:
        k = len(P)
        t = np.linspace(0, 1, k)
        r0 = max(0.0025, (0.010 - 0.0028 * gen) * rng.uniform(0.7, 1.3))
        R = r0 * (1 - 0.8 * t) + 0.0012
        if lod < 2 or gen == 0:
            keep = slice(None, None, (1, 2, 4)[lod])
            Pk = (P + N * R[:, None])[keep]
            if len(Pk) >= 2:
                _tubes(g, Pk[None], R[keep][None] * (1.0, 1.3, 1.8)[lod], sides=(5, 4, 3)[lod], col=_shades(rng, 1, [_c(0.20, 0.15, 0.10), _c(0.26, 0.21, 0.15)])[0], mat=1)
        # leaves: few on the old wood low down, many towards the growing ends
        share = (0.25 + 0.75 * t ** 0.7) * (0.55 + 0.45 * min(gen, 2) / 2) * LODF[lod] * 1.5 * step / max(leaf * 0.55, 1e-3)
        for rep_ in range(2):
            idx = np.flatnonzero(rng.uniform(0, 1, k) < np.clip(share * 0.5, 0, 1))
            m = len(idx)
            if not m:
                continue
            tan = _unit(np.gradient(P, axis=0))[idx]
            n, sd = N[idx], np.cross(N[idx], tan) * rng.choice((-1.0, 1.0), (m, 1))
            st = _unit(sd * rng.uniform(0.3, 1.0, (m, 1)) + n * rng.uniform(0.5, 1.2, (m, 1)) + up * rng.uniform(-0.2, 0.4, (m, 1)))
            base = P[idx] + n * 0.004 + st * (leaf * rng.uniform(0.35, 1.1, (m, 1)))
            Y = _unit(-up * 0.6 + st * 0.55 + rng.normal(0, 0.25, (m, 3)))
            Nl = _unit(n + up * 0.35 + rng.normal(0, 0.3, (m, 3)))
            w = t[idx][:, None] ** 2
            col = _shades(rng, m, [dark, mid], value=0.14) * (1 - w * 0.6) + young[None] * w * 0.6
            _place(g, shape, base, Y, Nl, leaf * rng.uniform(0.7, 1.3, m) * math.sqrt(LODW[lod]), col, vein=0.7)
            V = g.v[-1].reshape(m, -1, 3)                        # no leaf dips into what it grows on: lift what would
            below = 0.003 - ((V - P[idx][:, None, :]) * n[:, None, :]).sum(-1)
            V += (n[:, None, :] * np.maximum(below, 0.0)[..., None]).astype(np.float32)
            if lod == 0:                                         # the leaf stalks, as slivers
                a, b = P[idx] + n * 0.003, base
                o = np.cross(st, n) * 0.0011
                Vs = np.stack([a - o, a + o, b], 1).reshape(-1, 3)
                g.add(Vs, tris=np.arange(m * 3).reshape(-1, 3), col=_c(0.22, 0.30, 0.12, 0.3))
            nleaf += m
    name = '%sclimb_%s_s%d%s' % (PREFIX, objs[0].name, seed, '_L%d' % lod if lod else '')
    if collection is not None:
        name = collection.name + '_' + name
    old = bpy.data.objects.get(name)
    if old is not None and old.get('under_kind') == 'climb' and old.parent == objs[0]:
        bpy.data.objects.remove(old)
    me = g.mesh(name, [_material('foliage', wet), _material('wood', wet)])
    ob = bpy.data.objects.new(name, me)
    (collection or _scene_collection(PREFIX + 'fields')).objects.link(ob)
    ob.parent = objs[0]
    ob.matrix_parent_inverse = objs[0].matrix_world.inverted()
    ob['under_tris'] = g.tris()
    ob['under_kind'] = 'climb'
    _say('climb', t0, on=objs[0].name, stems=len(stems), leaves=nleaf, tris=g.tris())
    return ob


# ------------------------------------------------------------------ the ground's own surface
#   Each floor is a stack of library surfaces. The first lies everywhere; each later one comes in where its mask says:
#   amount (share of the ground), noise_m (size of its patches), and what pushes it: hollow, path (on what passes),
#   edge (the half metre along its edge), verge (fading over verge_m from it), slope, water (where water gathers); hb: how far it follows the relief of
#   what it lies on (moss in the low parts, gravel on the high ones). The masks are worked out once as numbers on the
#   ground's grid (Ground.masks[name]); the material reads them from the mesh and the recipes read the same numbers
#   (a layer's on= / off=), so that moss cushions stand on the moss and grass keeps off the bare earth.
def _S(name, sets, scale, **kw):
    d = dict(name=name, sets=sets, scale=scale, rot=0.0, tint=(1, 1, 1), value=1.0, sat=1.0, rough=(1.0, 0.0), amount=1.0, noise_m=1.5,
             hollow=0.0, path=0.0, edge=0.0, verge=0.0, slope=0.0, water=0.0, hb=0.6, twice=False, relief=1.0, soft=0.07)
    d.update(kw)
    return d


FLOORS = {
    'conifer': dict(what='under conifers: needle litter, cones, bare roots, moss in the damp', relief_mm=22, layers=[
        _S('litter', ('forrest_ground_01', 'dirt_floor'), 1.9, tint=(1.0, 0.74, 0.54), value=0.5, sat=0.9, twice=True),
        _S('bare', ('brown_mud_dry', 'dirt_floor'), 1.5, rot=31, tint=(1.0, 0.80, 0.60), value=0.4, sat=0.9, amount=0.16, noise_m=1.4, path=1.2, hb=0.5),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.60, 0.74, 0.34), value=0.55, sat=0.85, amount=0.2, noise_m=2.6, hollow=0.5, verge=-1.2, hb=1.0),
    ]),
    'broadleaf': dict(what='under broadleaf trees: leaf litter in layers, matted and dark where wet, soil showing through', relief_mm=20, layers=[
        _S('litter', ('forrest_ground_01', 'dirt_floor'), 1.7, tint=(1.0, 0.70, 0.50), value=0.5, sat=0.9, twice=True),
        _S('bare', ('brown_mud_02', 'dirt_floor'), 1.4, rot=40, tint=(1.0, 0.85, 0.68), value=0.42, sat=0.9, amount=0.2, noise_m=1.5, path=1.2, hollow=0.3, hb=0.5),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.60, 0.74, 0.34), value=0.55, sat=0.85, amount=0.05, noise_m=2.0, verge=-1.2, hb=1.0),
    ]),
    'heath': dict(what='heath: dark peaty sand, pale where it is bare, moss and lichen crust, gravel', relief_mm=18, layers=[
        _S('peat', ('brown_mud_dry', 'dirt_floor'), 2.0, tint=(0.92, 0.86, 0.80), value=0.46, sat=0.7, twice=True),
        _S('sand', ('coast_sand_01', 'sand_01', 'sandy_gravel'), 1.6, rot=25, tint=(1.0, 0.94, 0.84), value=0.85, sat=0.7, amount=0.13, noise_m=1.3, path=1.1, hollow=-0.2, hb=0.8,
           relief=1.4),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.66, 0.74, 0.40), value=0.5, sat=0.7, amount=0.25, noise_m=2.4, verge=-1.2, hb=0.9),
    ]),
    'meadow': dict(what='meadow: thatch and soil under the grass, bare earth where it is worn', relief_mm=18, far=((0.30, 0.36, 0.16), (0.50, 0.48, 0.31), (0.36, 0.30, 0.21)), far_m=(5.0, 11.0), layers=[
        _S('thatch', ('forrest_ground_01', 'acg_ground037'), 1.6, tint=(1.0, 0.9, 0.68), value=0.5, sat=0.85, twice=True),
        _S('bare', ('brown_mud_dry', 'dirt_floor'), 1.3, rot=35, tint=(1.0, 0.85, 0.7), value=0.42, sat=0.8, amount=0.08, noise_m=1.2, path=1.7, hb=0.5),
    ]),
    'verge': dict(what='the verge of a road or path: worn grass soil, gravel washed in at the edge, bare mud, a dark wet strip', relief_mm=20,
                  far=((0.30, 0.36, 0.16), (0.50, 0.48, 0.31), (0.36, 0.30, 0.21)), far_m=(5.0, 11.0), layers=[
        _S('thatch', ('forrest_ground_01', 'acg_ground037'), 1.6, tint=(1.0, 0.9, 0.68), value=0.48, sat=0.85, twice=True),
        _S('mud', ('brown_mud_02', 'dirt_floor'), 1.3, rot=35, value=0.42, sat=0.8, amount=0.2, noise_m=1.3, edge=0.9, water=0.8, hb=0.5),
        _S('gravel', ('gravel_floor_02', 'sandy_gravel'), 1.2, rot=62, value=0.3, sat=0.7, amount=0.1, noise_m=0.8, edge=0.25, hb=1.0, relief=0.8),
    ]),
    'roadside': dict(what="the strip beside a road through a wood, from the surface outward: mud and gravel at the lip, soil and thatch under "
                          "the grass, moss where it is damp or steep, the wood's own litter where the trees begin (verge_m: where that is)",
                     relief_mm=22, far_verge=True, far=((0.30, 0.36, 0.16), (0.50, 0.48, 0.31), (0.36, 0.30, 0.21)), far_m=(5.0, 11.0), layers=[
        _S('thatch', ('forrest_ground_01', 'acg_ground037'), 1.6, tint=(1.0, 0.9, 0.68), value=0.46, sat=0.85, twice=True),
        _S('mud', ('brown_mud_02', 'dirt_floor'), 1.3, rot=35, value=0.40, sat=0.8, amount=0.22, noise_m=1.3, edge=1.1, water=0.9, hb=0.5),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.66, 0.76, 0.30), value=0.62, sat=0.9, amount=0.24, noise_m=2.2, hollow=0.3, slope=1.4,
           verge=-0.5, hb=0.9),
        _S('litter', ('forrest_ground_01', 'dirt_floor'), 1.9, rot=18, tint=(1.0, 0.74, 0.54), value=0.48, sat=0.9, amount=1.25, noise_m=3.0, verge=-2.6, hb=0.4),
    ]),
    'moor': dict(what='wet open ground that was never planted: dark peat under dead grass, bog moss in the hollows, black mud where it is worn',
                 relief_mm=24, heave=1.0, far=((0.42, 0.34, 0.17), (0.33, 0.29, 0.17), (0.24, 0.26, 0.13)), far_m=(5.0, 11.0), layers=[
        _S('peat', ('forrest_ground_01', 'dirt_floor'), 1.7, tint=(1.0, 0.82, 0.58), value=0.34, sat=0.85, twice=True),
        _S('bare', ('brown_mud_02', 'dirt_floor'), 1.3, rot=35, value=0.3, sat=0.7, amount=0.07, noise_m=1.2, path=1.7, water=0.5, hb=0.5),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.70, 0.74, 0.30), value=0.6, sat=0.9, amount=0.22, noise_m=1.8, hollow=0.8, hb=0.9),
    ]),
    'ditch': dict(what='a ditch: silt and mud, wet at the bottom, leaves washed in', relief_mm=18, strata=0.5, layers=[
        _S('silt', ('brown_mud_02', 'dirt_floor'), 1.6, value=0.45, sat=0.75, twice=True),
        _S('litter', ('forrest_ground_01', 'acg_ground037'), 1.8, rot=28, tint=(1.0, 0.8, 0.6), value=0.5, amount=0.5, noise_m=1.4, water=-1.4, hb=0.5),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.60, 0.74, 0.34), value=0.55, sat=0.85, amount=0.14, noise_m=1.6, water=-0.4, slope=0.6, hb=0.9),
    ]),
    'bank': dict(what='a bank or cutting: bare earth, rock and stones where it is steep, beds and runs of water in its face, moss at the top',
                 relief_mm=45, strata=1.0, heave=2.0, layers=[
        _S('earth', ('brown_mud_dry', 'dirt_floor'), 1.5, tint=(1.0, 0.84, 0.64), value=0.6, sat=0.9, twice=True, relief=1.3),
        _S('stones', ('rock_face_03', 'red_laterite_soil_stones', 'gravel_floor_02'), 2.4, rot=35, tint=(1.0, 0.92, 0.80), value=0.55, sat=0.8, amount=0.3, noise_m=1.1,
           slope=1.6, hb=1.0, relief=1.6),
        _S('moss', ('forrest_ground_01', 'acg_ground037'), 1.3, rot=57, tint=(0.60, 0.74, 0.34), value=0.55, sat=0.85, amount=0.3, noise_m=1.7, slope=-2.6, hb=0.9),
    ]),
}


def _layer_masks(G, spec, seed=0, verge_m=2.5):
    """The mask of every upper layer of a floor on the ground's grid: > 0 where the layer shows, < 0 where not."""
    x0, y0 = G.bounds[:2]
    X, Y = np.meshgrid(x0 + np.arange(G.nx) * G.cell, y0 + np.arange(G.ny) * G.cell)
    E = np.maximum(G.edge, 0.0)
    push = dict(hollow=np.clip(G.hollow / 0.1, -1, 1), path=np.clip(1.0 - E / 0.3, 0, 1), edge=np.exp(-E / 0.5) * (G.edge > -0.05),
                verge=np.clip(1.0 - E / max(verge_m, 1e-3), 0, 1), slope=1.0 - G.N[..., 2], water=G.wetpot)
    out = {}
    for k, L in enumerate(spec['layers'][1:], 1):
        m = 0.5 + (_fbm(X / L['noise_m'], Y / L['noise_m'], 977 * seed + 17 * k, 4) - 0.5) * 1.7
        for key, grid in push.items():
            if L[key]:
                m = m + 0.5 * L[key] * grid
        out[L['name']] = m - (0.5 + (0.5 - L['amount']) * 0.6)
    return out


def _mask_attribute(G, verge_m=2.5, far_m=None):
    """Write what the material needs to know about the ground into its meshes (colour attribute `under_mask`):
    R hollow (+) or hump (-), G on what passes (1) fading to 0 over verge_m, B where water gathers, A how far the
    small plants have been left out for distance from the camera's path (0 near .. 1 beyond far_m[1])."""
    for ob in G.objects:
        me = ob.data
        own = _owned(ob, G.kinds)
        if own is not None and not own.any():
            continue                                             # the paving's piece: nothing of a floor's is written on it
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        M = np.array(ob.matrix_world)
        xy = (co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])[:, :2].astype(float)
        col = np.ones((len(xy), 4), np.float32)
        col[:, 0] = np.clip(G._at(G.hollow, xy) / 0.1, -1, 1)
        col[:, 1] = np.clip(1.0 - G._at(G.edge, xy) / max(verge_m, 1e-3), 0, 1)
        col[:, 2] = G._at(G.wetpot, xy)
        col[:, 3] = _smooth(G._at(G.cam, xy), far_m[0], far_m[1]) if (far_m and G.cam is not None) else 0.0
        att = me.color_attributes.get('under_mask') or me.color_attributes.new('under_mask', 'FLOAT_COLOR', 'POINT')
        att.data.foreach_set('color', col.ravel())
        mix = np.ones((len(xy), 4), np.float32)                  # the layers' masks, 0.5 at each layer's edge
        for k, grid in enumerate(list(getattr(G, 'masks', {}).values())[:3]):
            mix[:, k] = np.clip(0.5 + G._at(grid, xy), 0, 1)
        att = me.color_attributes.get('under_mix') or me.color_attributes.new('under_mix', 'FLOAT_COLOR', 'POINT')
        att.data.foreach_set('color', mix.ravel())


def _ground_material(name, spec, seed=0, wet=0.0, relief=True, scale=1.0, pin=0.9):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _new(nt, 'ShaderNodeOutputMaterial', 2600, 0)
    bsdf = _new(nt, 'ShaderNodeBsdfPrincipled', 2200, 0)
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    geo = _new(nt, 'ShaderNodeNewGeometry', -2600, 0)
    pos = geo.outputs['Position']
    att = _new(nt, 'ShaderNodeAttribute', -2600, -400)
    att.attribute_name = 'under_mask'
    sep = _new(nt, 'ShaderNodeSeparateColor', -2400, -400)
    nt.links.new(att.outputs['Color'], sep.inputs[0])
    hollow, path, water = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    att2 = _new(nt, 'ShaderNodeAttribute', -2600, -700)
    att2.attribute_name = 'under_mix'
    sep2 = _new(nt, 'ShaderNodeSeparateColor', -2400, -700)
    nt.links.new(att2.outputs['Color'], sep2.inputs[0])
    s0 = float(seed) * 3.71
    bn = _noise(nt, pos, 0.45, 1.0, x=-2400, y=500, w=s0)                       # bends the pictures so that no repeat lines up
    bv = _new(nt, 'ShaderNodeVectorMath', -2200, 500)
    bv.operation = 'MULTIPLY_ADD'
    bv.inputs[1].default_value = (0.5, 0.5, 0.0)
    bv.inputs[2].default_value = (-0.25, -0.25, 0.0)
    nt.links.new(bn.outputs[1], bv.inputs[0])
    bent = _new(nt, 'ShaderNodeVectorMath', -2000, 500)
    bent.operation = 'ADD'
    nt.links.new(pos, bent.inputs[0])
    nt.links.new(bv.outputs[0], bent.inputs[1])
    macro = _noise(nt, pos, 0.13, 2.0, x=-2400, y=800, w=s0 + 3).outputs[0]     # slow change over many metres
    meso = _noise(nt, pos, 1.1, 3.0, x=-2400, y=1050, w=s0 + 5).outputs[0]      # blotches of half a metre

    def sample(L, set_name, k, twist=0.0, zoom=1.0):
        files = assets.info(set_name)['files']
        mp = _new(nt, 'ShaderNodeMapping', -1700, -700 * k)
        mp.vector_type = 'POINT'
        sc = 1.0 / (L['scale'] * scale * zoom)
        mp.inputs['Scale'].default_value = (sc, sc, sc)
        mp.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(L['rot'] + twist))
        mp.inputs['Location'].default_value = ((s0 * (k + 1) * 0.37) % 1.0, (s0 * (k + 1) * 0.61 + 0.2 * k) % 1.0, 0.0)
        nt.links.new(bent.outputs[0], mp.inputs['Vector'])

        def tex(key, cs, dy):
            if key not in files:
                return None
            n = _new(nt, 'ShaderNodeTexImage', -1450, -700 * k - dy)
            n.image = assets.image(files[key], cs)
            n.projection, n.projection_blend = 'BOX', 0.25
            nt.links.new(mp.outputs[0], n.inputs['Vector'])
            return n.outputs['Color']
        c, r, h = tex('color', 'sRGB', 0), tex('rough', 'Non-Color', 250), tex('disp', 'Non-Color', 500)
        if h is None:
            bw = _new(nt, 'ShaderNodeRGBToBW', -1150, -700 * k - 500)
            nt.links.new(c, bw.inputs[0])
            h = bw.outputs[0]
        return c, r, h

    def adjust(L, c, r, k):
        hsv = _new(nt, 'ShaderNodeHueSaturation', -700, -700 * k)
        hsv.inputs['Saturation'].default_value = L['sat']
        hsv.inputs['Value'].default_value = L['value']
        nt.links.new(c, hsv.inputs['Color'])
        c = hsv.outputs[0]
        if tuple(L['tint']) != (1, 1, 1):
            c = _mixc(nt, 1.0, c, L['tint'], 'MULTIPLY', x=-500, y=-700 * k)
        r = _math(nt, 'MULTIPLY_ADD', r, L['rough'][0], L['rough'][1], x=-700, y=-700 * k - 250) if r is not None else 0.85
        return c, r

    col = rough = height = raw = None
    used = []
    for k, L in enumerate(spec['layers']):
        set_name = _pick(*L['sets'])
        used.append(set_name)
        c, r, h = sample(L, set_name, k)
        if L['twice']:                                           # the same surface again, turned and larger, in blotches
            c2, r2, h2 = sample(L, set_name, k + 0.5, twist=67.0, zoom=1.31)
            f2 = _ramp(nt, _math(nt, 'ADD', _noise(nt, pos, 0.55, 2.0, x=-1150, y=-700 * k + 200, w=s0 + 11 + k).outputs[0],
                                 _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', h2, h, x=-1150, y=-700 * k + 60), 0.25, x=-1000, y=-700 * k + 60), x=-850, y=-700 * k + 200),
                       0.44, 0.56, -700, -700 * k + 200)
            c = _mixc(nt, f2, c, c2, x=-900, y=-700 * k)
            h = _mixf(nt, f2, h, h2, x=-900, y=-700 * k - 500)
            if r is not None and r2 is not None:
                r = _mixf(nt, f2, r, r2, x=-900, y=-700 * k - 250)
        c, r = adjust(L, c, r, k)
        hk = _math(nt, 'MULTIPLY', h, L['relief'], x=-500, y=-700 * k - 500)
        if col is None:
            col, rough, height, raw = c, r, hk, h
            continue
        # the layer's mask comes from the mesh (the same numbers the recipes read); a fine noise and the relief
        # of what lies below break its edge at the size of a hand
        fine = _noise(nt, pos, 7.0, 3.0, x=-300, y=-700 * k + 250, w=s0 + 17 * k).outputs[0]
        m = _math(nt, 'MULTIPLY_ADD', fine, 0.18, _math(nt, 'SUBTRACT', sep2.outputs[min(k - 1, 2)], 0.09, x=-300, y=-700 * k + 100), x=-150, y=-700 * k + 250)
        if L['hb']:
            m = _math(nt, 'MULTIPLY_ADD', _math(nt, 'SUBTRACT', 0.5, raw, x=-150, y=-700 * k + 100), L['hb'] * 0.3, m, x=0, y=-700 * k + 250)
        fac = _ramp(nt, m, 0.5 - L['soft'], 0.5 + L['soft'], 150, -700 * k + 250)
        col = _mixc(nt, fac, col, c, x=350, y=-700 * k)
        rough = _mixf(nt, fac, rough, r, x=350, y=-700 * k - 250)
        height = _mixf(nt, fac, height, hk, x=350, y=-700 * k - 500)
        raw = _mixf(nt, fac, raw, h, x=350, y=-700 * k - 650)
    if spec.get('heave'):                                        # lumps of half a metre, as earth that has slipped and settled
        height = _math(nt, 'MULTIPLY_ADD', _math(nt, 'SUBTRACT', meso, 0.5, x=300, y=1150), spec['heave'], height, x=450, y=1150)
    if spec.get('strata'):                                       # a steep face shows its beds and the runs of water down it
        nz = _new(nt, 'ShaderNodeSeparateXYZ', 300, 1350)
        nt.links.new(geo.outputs['True Normal'], nz.inputs[0])
        steep = _math(nt, 'MULTIPLY', _ramp(nt, nz.outputs[2], 0.97, 0.75, 450, 1350), spec['strata'], x=600, y=1350)

        def squeezed(across, down, size, w, y):
            vm = _new(nt, 'ShaderNodeVectorMath', 300, y)
            vm.operation = 'MULTIPLY'
            vm.inputs[1].default_value = (across, across, down)
            nt.links.new(bent.outputs[0], vm.inputs[0])
            return _noise(nt, vm.outputs[0], size, 3.0, x=450, y=y, w=w).outputs[0]
        beds = squeezed(0.12, 1.0, 9.0, s0 + 23, 1550)           # thin layers, long along the face
        runs = squeezed(1.0, 0.08, 4.0, s0 + 29, 1750)           # narrow grooves, long down the face
        both = _math(nt, 'ADD', _math(nt, 'MULTIPLY_ADD', beds, 0.9, -0.45, x=600, y=1550), _math(nt, 'MULTIPLY_ADD', runs, 0.7, -0.35, x=600, y=1750), x=750, y=1550)
        both = _math(nt, 'MULTIPLY', both, steep, x=900, y=1550)
        height = _math(nt, 'ADD', height, both, x=1050, y=1550)
        shade = _math(nt, 'MULTIPLY_ADD', both, 0.7, 1.0, x=1050, y=1750)
        cs = _new(nt, 'ShaderNodeCombineColor', 1200, 1750)
        for i in range(3):
            nt.links.new(shade, cs.inputs[i])
        col = _mixc(nt, 1.0, col, cs.outputs[0], 'MULTIPLY', x=1350, y=1550)
    if spec.get('far'):                                          # where the small plants are left out for distance, their colour stays
        fa = _math(nt, 'MULTIPLY', att.outputs['Alpha'], _math(nt, 'MULTIPLY_ADD', meso, 0.6, 0.55, x=450, y=900), clamp=True, x=600, y=900)
        fa = _math(nt, 'MULTIPLY', fa, _ramp(nt, path, 1.0, 0.88, 600, 1050), x=750, y=900)
        if spec.get('far_verge'):                                # only on the strip: further out lies the wood's litter
            fa = _math(nt, 'MULTIPLY', fa, _ramp(nt, path, 0.12, 0.4, 600, 1150), x=750, y=1050)
        cols = spec['far'] if isinstance(spec['far'][0], (tuple, list)) else [spec['far']]
        fc = tuple(_lin(cols[0]))
        for i, c in enumerate(cols[1:]):                         # each further colour in its own blotches
            nz = _noise(nt, pos, (0.55, 0.9, 0.33)[i % 3], 3.0, x=450, y=1250 + 200 * i, w=s0 + 41 + 7 * i).outputs[0]
            fc = _mixc(nt, _ramp(nt, nz, 0.46, 0.6, 600, 1250 + 200 * i), fc, tuple(_lin(c)), x=750, y=1250 + 200 * i)
        col = _mixc(nt, fa, col, fc, x=900, y=900)
        rough = _mixf(nt, fa, rough, 0.8, x=900, y=750)
    # ---- slow variation, so that ten metres of it are not one colour
    v = _math(nt, 'ADD', _math(nt, 'MULTIPLY_ADD', macro, 0.5, 0.75, x=600, y=600), _math(nt, 'MULTIPLY_ADD', meso, 0.24, -0.12, x=600, y=450), x=750, y=600)
    comb = _new(nt, 'ShaderNodeCombineColor', 900, 600)
    for i in range(3):
        nt.links.new(v, comb.inputs[i])
    col = _mixc(nt, 1.0, col, comb.outputs[0], 'MULTIPLY', x=1050, y=300)
    # ---- wet: porous ground goes dark first and shines only where water stands in its low parts
    wetv = _wet_value(nt, wet, 600, -900)
    spread = _math(nt, 'ADD', _math(nt, 'MULTIPLY_ADD', water, 0.9, 0.5, x=750, y=-1000), _math(nt, 'MULTIPLY_ADD', meso, 0.7, -0.35, x=750, y=-1150), x=900, y=-1000)
    spread = _math(nt, 'MULTIPLY_ADD', hollow, 0.35, spread, x=1050, y=-1000)
    wm = _math(nt, 'MULTIPLY', wetv, spread, clamp=True, x=1200, y=-1000)
    col = _mixc(nt, _math(nt, 'MULTIPLY', wm, 0.55, x=1350, y=-800), col, (0.0, 0.0, 0.0), x=1500, y=300)
    film = _ramp(nt, _math(nt, 'SUBTRACT', _math(nt, 'MULTIPLY', wm, 1.25, x=1350, y=-1150), _math(nt, 'MULTIPLY_ADD', height, 0.75, 0.56, x=1350, y=-1300), x=1500, y=-1150),
                 0.0, 0.14, 1650, -1150)
    lie = _new(nt, 'ShaderNodeSeparateXYZ', 1500, -1450)        # water stands only where the ground is near level
    nt.links.new(geo.outputs['True Normal'], lie.inputs[0])
    film = _math(nt, 'MULTIPLY', film, _ramp(nt, lie.outputs[2], 0.86, 0.97, 1650, -1450), x=1800, y=-1300)
    rough = _mixf(nt, wm, rough, _math(nt, 'MULTIPLY', rough, 0.78, x=1500, y=-300), x=1650, y=-300)
    rough = _mixf(nt, film, rough, 0.04, x=1800, y=-300)
    nt.links.new(col, bsdf.inputs['Base Color'])
    nt.links.new(rough, bsdf.inputs['Roughness'])
    nt.links.new(_mixf(nt, film, _mixf(nt, wm, 0.2, 0.35, x=1800, y=-150), 0.5, x=1950, y=-150), bsdf.inputs['Specular IOR Level'])
    relief_m = spec['relief_mm'] / 1000.0 * scale
    bp = _new(nt, 'ShaderNodeBump', 1950, -600)
    bp.inputs['Distance'].default_value = relief_m
    nt.links.new(_math(nt, 'SUBTRACT', 1.0, film, x=1800, y=-650), bp.inputs['Strength'])
    nt.links.new(height, bp.inputs['Height'])
    nt.links.new(bp.outputs[0], bsdf.inputs['Normal'])
    if relief:
        dn = _new(nt, 'ShaderNodeDisplacement', 2200, -700)
        dn.inputs['Midlevel'].default_value = 0.5
        # no relief on the line where the ground meets what passes: the paving's edge stays where its maker put it
        nt.links.new(_math(nt, 'MULTIPLY', _ramp(nt, path, 1.0, pin, 2000, -900), relief_m, x=2100, y=-900), dn.inputs['Scale'])
        nt.links.new(height, dn.inputs['Height'])
        nt.links.new(dn.outputs[0], out.inputs['Displacement'])
        for owner in (mat, getattr(mat, 'cycles', None)):
            try:
                owner.displacement_method = 'BOTH'
            except (AttributeError, TypeError):
                pass
    _wet_mark(mat, wet, 'soil')
    mat['under_sets'] = used
    return mat


def _minfilter(A, r):
    """The lowest value within r cells, along both axes."""
    r = int(max(1, round(r)))
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        B = np.pad(A, pad, mode='edge')
        n = A.shape[axis]
        out = A
        for k in range(2 * r + 1):
            out = np.minimum(out, np.take(B, np.arange(k, k + n), axis=axis))
        A = out
    return A


def _water_material():
    """Standing water: clear, a little brown, still; what lies under it is lit through it."""
    name = PREFIX + 'water'
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _new(nt, 'ShaderNodeOutputMaterial', 600, 0)
    bsdf = _new(nt, 'ShaderNodeBsdfPrincipled', 0, 0)
    bsdf.inputs['Base Color'].default_value = (0.62, 0.55, 0.42, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.015
    bsdf.inputs['IOR'].default_value = 1.333
    bsdf.inputs['Transmission Weight'].default_value = 1.0
    tc = _new(nt, 'ShaderNodeTexCoord', -700, -300)
    bp = _new(nt, 'ShaderNodeBump', -250, -300)
    bp.inputs['Strength'].default_value = 0.12
    bp.inputs['Distance'].default_value = 0.002
    nt.links.new(_noise(nt, tc.outputs['Object'], 6.0, 2.0, x=-500, y=-300).outputs[0], bp.inputs['Height'])
    nt.links.new(bp.outputs[0], bsdf.inputs['Normal'])
    clear = _new(nt, 'ShaderNodeBsdfTransparent', 0, -500)       # for shadow rays, or the bed would be black
    clear.inputs['Color'].default_value = (0.72, 0.68, 0.58, 1.0)
    lp = _new(nt, 'ShaderNodeLightPath', 0, 300)
    mx = _new(nt, 'ShaderNodeMixShader', 350, 0)
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0])
    nt.links.new(bsdf.outputs[0], mx.inputs[1])
    nt.links.new(clear.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    mat['wet'] = 'water'                                        # the word a wet treatment looks for: it leaves this alone
    return mat


def _water_sheet(G, fill, name, collection=None):
    """Standing water in the dips of a ground (a ditch, a hollow): one mesh that lies level over the bed of each
    dip and runs into the ground at its edge. Returns the object, or None where nothing would hold water."""
    r = 1.2 / G.cell
    level = _blur(_minfilter(G.Z, r), r) + 0.015 + 0.11 * float(fill)
    depth = np.where(G.ok & (G.basin > 0.10), level - G.Z, -1.0)
    if not (depth > 0.004).any():
        return None
    k = max(1, int(round(0.08 / G.cell)))
    D, L = depth[::k, ::k], level[::k, ::k]
    ny, nx = D.shape
    wet = D > 0.004
    q = wet[:-1, :-1] | wet[1:, :-1] | wet[:-1, 1:] | wet[1:, 1:]
    jj, ii = np.nonzero(q)
    if not len(jj):
        return None
    quads = np.stack([jj * nx + ii, jj * nx + ii + 1, (jj + 1) * nx + ii + 1, (jj + 1) * nx + ii], -1)
    used, inv = np.unique(quads.ravel(), return_inverse=True)
    x0, y0 = G.bounds[:2]
    V = np.stack([x0 + (used % nx) * k * G.cell, y0 + (used // nx) * k * G.cell, L.ravel()[used]], -1).astype(np.float32)
    # A second zone with the same kind and seed must not remove the first one's pool.
    if collection is not None:
        name = collection.name + '_' + name
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    me.loops.add(len(quads) * 4)
    me.polygons.add(len(quads))
    me.polygons.foreach_set('loop_start', (np.arange(len(quads)) * 4).astype(np.int32))
    me.loops.foreach_set('vertex_index', np.asarray(inv).ravel().astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
    me.update(calc_edges=True)
    me.materials.append(_water_material())
    ob = bpy.data.objects.new(name, me)
    (collection or _scene_collection(PREFIX + 'fields')).objects.link(ob)
    ob['under_kind'] = 'water'
    ob['under_area_m2'] = float((D > 0.004).sum()) * (k * G.cell) ** 2
    return ob


def _refine(G, radius, cell, limit=1200000):
    """Cut the faces of the ground finer within `radius` of the camera's path, down to about `cell`, so that the
    material's relief really moves the surface there. Heights do not change. A coarse face is cut in passes (at
    most 12 cuts at a time), each pass taking what the path still overlaps, until the faces are fine or `limit`
    new faces are made; a line in the log says what was reached. Returns the number of faces made."""
    import bmesh
    if G.cam is None or radius <= 0:
        return 0
    done = 0
    for ob in G.objects:
        me = ob.data
        M = np.array(ob.matrix_world)
        unit = float(abs(np.linalg.det(M[:3, :3])) ** (1.0 / 3.0))  # metres of the world per unit of the mesh
        reached = None
        for _ in range(4):
            n = len(me.polygons)
            cen = np.empty(n * 3, np.float32)
            ar = np.empty(n, np.float32)
            me.polygons.foreach_get('center', cen)
            me.polygons.foreach_get('area', ar)
            xy = (cen.reshape(-1, 3).astype(float) @ M[:3, :3].T + M[:3, 3])[:, :2]
            size = np.sqrt(ar) * unit
            own = _owned(ob, G.kinds)
            if own is not None:                                  # only a floor's own faces are cut, and none that touches another's
                if not own.any():
                    break
                lv = np.empty(len(me.loops), np.int32)
                me.loops.foreach_get('vertex_index', lv)
                start = np.empty(n, np.int32)
                me.polygons.foreach_get('loop_start', start)
                total = np.empty(n, np.int32)
                me.polygons.foreach_get('loop_total', total)
                touched = np.zeros(len(me.vertices), bool)
                touched[lv[np.repeat(~own, total)]] = True
                own = own & (np.add.reduceat(touched[lv].astype(np.int32), start) == 0)
            # a face is near the path when any of it is: its middle may lie far from a path that crosses its corner
            near = G._at(G.cam, xy) - 0.71 * size < radius
            sel = np.flatnonzero(near & (size > 1.6 * cell) & (True if own is None else own))
            if not len(sel):
                break
            cuts = int(np.clip(math.ceil(float(np.median(size[sel])) / cell) - 1, 1, 12))
            while cuts > 1 and len(sel) * (cuts + 1) ** 2 > limit - done:
                cuts -= 1
            if len(sel) * (cuts + 1) ** 2 > limit - done:
                _say('refine', time.time(), ground=ob.name, warning='%d faces near the camera are too many to cut finer' % len(sel))
                break
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.faces.ensure_lookup_table()
            edges = set()
            for i in sel.tolist():
                edges.update(bm.faces[i].edges)
            bmesh.ops.subdivide_edges(bm, edges=list(edges), cuts=cuts, use_grid_fill=True)
            bm.to_mesh(me)
            bm.free()
            me.update()
            done += len(sel) * (cuts + 1) ** 2
            reached = float(np.median(size[sel])) / (cuts + 1)
        if reached is not None:
            _say('refine', time.time(), ground=ob.name, faces='about %.3f m near the path' % reached)
    return done


def floors():
    """The kinds of ground floor() knows: {kind: one line}."""
    return {k: v['what'] for k, v in FLOORS.items()}


def floor(ground, kind, seed=0, wet=0.0, passes=None, pass_width=None, near=None, litter=1.0, relief=True, scale=1.0,
          verge_m=2.5, collection=None, lod_m=(6.0, 18.0), water=None, fine_m=None, fine_cell=0.03):
    """Give a ground its own surface and its loose litter.

    ground    a mesh object, a list of them, or a Ground (share one between floor and cover)
    kind      one of floors(): conifer, broadleaf, heath, meadow, verge, ditch, bank, roadside, moor
    wet       0..1: damp ground is darker; from about 0.5 water stands in the low parts and shines; the material
              has a value node named UNDER_wet (and is a plain Principled material) for a wet treatment to turn
    passes    where things pass (lines of points, or a course), pass_width metres wide: the ground is bare and
              packed there, gravel and wet gather along its edge; verge_m is how far that edge reaches
    near      a camera's path: the litter takes its level of detail and its thinning from the distance to it
    litter    multiplies the density of the loose pieces (0: none)
    relief    True: the surface is really moved by its height map where the mesh is fine enough (about 3 cm), and
              bumped everywhere; False: bump only
    scale     stretches the pictures (1.3: everything 30 % larger)
    water     0..1: standing water in the dips that are deep enough to hold it (a ditch, a hollow), fuller with a
              higher number; None: 0.5 for a ditch, none elsewhere
    fine_m    with `near` and relief: within this many metres of the camera's path the ground's faces are cut down
              to fine_cell metres, because relief can only move a surface that has the points for it (0: leave
              the mesh alone; at most 1.2 million new faces, so name only the stretch where the camera is low).
              None: 2.5 on a plain terrain, 0 on a course's ground, whose own detail windows are the close mesh
    Returns {'material', 'fields', 'ground', 'sets', 'water'}. The material is laid by world position, so several
    ground objects (and several builders' zones) carry it without a seam."""
    if kind not in FLOORS:
        raise KeyError('no floor %r; floors: %s' % (kind, ', '.join(sorted(FLOORS))))
    t0 = time.time()
    G = _as_ground(ground, passes=passes, pass_width=pass_width, near=near)
    if not G.objects:
        raise ValueError('floor() needs mesh objects to carry the material')
    for ob in G.objects:
        if ob.data.users > 1:  # the other users need their own topology, materials and world masks
            ob.data = ob.data.copy()
    if fine_m is None:                                           # a course cuts its own close windows
        fine_m = 0.0 if (G.course or any(ob.get('part') for ob in G.objects)) else 2.5
    cut = _refine(G, fine_m, fine_cell) if relief and fine_m else 0
    if cut and hasattr(G, '_plant_course'):
        G._surface = None
    G.masks = _layer_masks(G, FLOORS[kind], seed, verge_m)
    _mask_attribute(G, verge_m, FLOORS[kind].get('far_m'))
    mat = _ground_material('%sfloor_%s_s%d%s' % (PREFIX, kind, seed, _wet_tag(wet)), FLOORS[kind], seed, wet, relief, scale,
                           pin=1.0 - min(0.9, 0.25 / max(verge_m, 1e-3)))
    # The bed under a course's standing water (its kind `water`) lies in the land and the verge: it takes the
    # floor's material too, so that no bare face shows through the water. Nothing is cut or planted there.
    bed = tuple(G.kinds) + (() if 'water' in G.kinds else ('water',))
    laid = sum(_lay(ob, mat, _owned(ob, bed if ob.get('part') in ('left', 'right', 'land') else G.kinds)) for ob in G.objects)
    if not laid:
        raise ValueError('floor(): none of the given objects has land or verge to fill (their parts are the paving\'s)')
    fields = []
    if litter > 0:
        for layer in LITTER.get(kind, []):
            ob = _field(G, layer, 'floor_' + kind, seed, litter, wet, 0.0, lod_m, collection, 0.0, None)
            if ob is not None:
                fields.append(ob)
    water = (0.5 if kind == 'ditch' else 0.0) if water is None else float(water)
    if water > 0 and (G.course or any(ob.get('part') for ob in G.objects)):
        water = 0.0                                              # on a course's land the standing water is the course's (course.water_mesh)
        _say('floor', t0, kind=kind, note="no water sheet made here: this ground is a course's, and so is its water")
    old = getattr(G, '_sheet', None)
    if old is not None and old in bpy.data.objects[:]:
        bpy.data.objects.remove(old)
    sheet = G._sheet = _water_sheet(G, water, '%swater_%s_s%d' % (PREFIX, kind, seed), collection) if water > 0 else None
    _say('floor', t0, kind=kind, sets=list(mat['under_sets']), litter=len(fields), cut=cut, water='%.1f m2' % sheet['under_area_m2'] if sheet else 'none')
    return dict(material=mat, fields=fields, ground=G, sets=list(mat['under_sets']), water=sheet)
