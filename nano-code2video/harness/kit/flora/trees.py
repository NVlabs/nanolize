# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Trees made by code, for where no scanned model fits: any height and age, any number of individuals.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import trees, wind

    trees.kinds()                                  -> {'spruce': 'one line', 'pine': ..., 'birch': ..., ...}
    t = trees.make('spruce', seed=3, height=24, crowding=0.7, light_from=90)
    t['lods']                                      three objects: near, middle, far (kept outside the scene, to be instanced)
    t['tris'], t['size_m'], t['reach_m']           triangles of each, (width, depth, height), from how far each is meant
    o = trees.place(t, (4, 2, 0), turn_deg=40, scale=1.1, lod=0, collection=col)     a copy that shares the mesh
    trees.toward((x, y), line)                     the turn_deg that faces a tree made with light_from=0 to a road or a shore
    wind.sway([o], strength=0.4)                   (wind.py) on the object that stands in the scene; the movement lives in the file

A tree is grown from rules, not from cones: a trunk that tapers, leans and flares into roots; whorls or spirals of
branches by species, which droop with their length and turn up at the tip; dead stubs under the crown of a tree
that grew in a stand (`crowding`), a longer and lower crown on the open side (`light_from`); twigs that carry
the foliage. Bark is painted or, with library=True, photographed (displaced on the lowest metres of the near level),
with moss low on the damp side. Foliage is cut-outs: sprigs of painted leaves or, with library=True, leaves from
the library's atlases, shoots of needles painted by this file; it lets light through,
differs from leaf to leaf and from tree to tree, and turns, browns and falls with `season` and `health`. The
middle and far levels are flat cards, each cut to the box of what grows on its branch and showing the picture
of such a branch. Check young and bare crowns through the shot camera before choosing a level.

The same arguments give the same tree. `make` keeps the meshes: a second call with the same arguments, and every
`place`, shares them, so a forest is instances. Everything is ordinary meshes, node materials and packed
pictures: the saved file needs no Python. Tested on Blender 4.5.17, Cycles; numpy and bpy only.
"""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

PREFIX = 'FLORA_'
BUDGET = (450000, 20000, 2000)            # the most triangles a tree may have at each level of detail
REACH = (0.0, 2.0, 7.0)                   # from how many tree heights away the levels are meant: near, middle, far
_cache = {}
_Z = np.array([0.0, 0.0, 1.0])


# ---------------------------------------------------------------- small numpy helpers
def _unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def _smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _lerp(a, b, t):
    return a + (b - a) * t


def _srgb(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055).astype(np.float32)


def _frame(tan):
    """Two unit vectors across each tangent (N,3): `up` (as near to the world's up as it can be; +X for an upright
    stem) and `side`, so that up x side = tan."""
    ref = np.where(np.abs(tan[:, 2:3]) < 0.92, _Z, np.array([1.0, 0.0, 0.0]))
    side = _unit(np.cross(tan, ref))
    return np.cross(side, tan), side


def _frames(pts, s0=None):
    """Tangent, up and side at every point of the stems (N,P,3); the frame is carried along without twisting.
    s0: the side each stem starts with (the plane its sprays lie in); default: level."""
    d = np.diff(pts, axis=1)
    T = np.concatenate([d, d[:, -1:]], 1)
    T[:, 1:-1] = d[:, :-1] + d[:, 1:]
    T = _unit(T)
    s = _frame(T[:, 0])[1] if s0 is None else np.array(s0, float)
    U, S = np.empty_like(T), np.empty_like(T)
    for k in range(T.shape[1]):
        s = _unit(s - (s * T[:, k]).sum(1, keepdims=True) * T[:, k])
        S[:, k] = s
        U[:, k] = np.cross(s, T[:, k])
    return T, U, S


def _at(pts, t):
    """Points and unit tangents on the stems (N,P,3) at t (N,) in 0..1 of their length."""
    P = pts.shape[1]
    x = np.clip(t, 0.0, 1.0) * (P - 1)
    i = np.minimum(x.astype(int), P - 2)
    n = np.arange(len(pts))
    a, b = pts[n, i], pts[n, i + 1]
    return a + (b - a) * (x - i)[:, None], _unit(b - a)


def _val_at(v, t):
    P = v.shape[1]
    x = np.clip(t, 0.0, 1.0) * (P - 1)
    i = np.minimum(x.astype(int), P - 2)
    n = np.arange(len(v))
    return v[n, i] + (v[n, i + 1] - v[n, i]) * (x - i)


def _along(pts, x, L):
    """Points on the stems (N,P,3) at the distances x (N,R) from their base; before the base and beyond the tip a
    stem goes straight on. Also the index of the stem point each one lies at."""
    P = pts.shape[1]
    f = np.clip(x / L[:, None], 0.0, 1.0) * (P - 1)
    i = np.minimum(f.astype(int), P - 2)
    g = (f - i)[..., None]
    n = np.arange(len(pts))[:, None]
    p = pts[n, i] * (1 - g) + pts[n, i + 1] * g
    t0, t1 = _unit(pts[:, 1] - pts[:, 0]), _unit(pts[:, -1] - pts[:, -2])
    p = p + t0[:, None] * np.minimum(x, 0.0)[..., None] + t1[:, None] * np.maximum(x - L[:, None], 0.0)[..., None]
    return p, np.minimum(np.rint(f).astype(int), P - 1)


# ---------------------------------------------------------------- growth
def _grow(rng, base, d0, L, P, droop=0.0, lift=0.0, wander=0.0, kink=0.0):
    """Stems of P points from `base` (N,3) in the directions d0, each L long. droop: how far (radians, over its
    whole length) weight bends a level stem down; lift: how far its last half turns up again; wander: how
    crooked it is; kink: how many sudden turns it has."""
    N = len(L)
    pts = np.empty((N, P, 3))
    pts[:, 0] = base
    d = _unit(np.asarray(d0, float))
    seg = (np.asarray(L, float) / (P - 1))[:, None]
    droop, lift, wander = (np.broadcast_to(np.asarray(v, float), (N,)) for v in (droop, lift, wander))
    w = rng.normal(size=(N, 3))
    for k in range(1, P):
        s = (k - 0.5) / (P - 1)
        w = 0.6 * w + 0.8 * rng.normal(size=(N, 3))
        bend = w * (wander / math.sqrt(P - 1))[:, None]
        bend[:, 2] += (-droop * (0.4 + 1.2 * s) + lift * 5.5 * max(0.0, (s - 0.45) / 0.55) ** 2) / (P - 1)
        if kink:
            hit = rng.random(N) < kink / (P - 1)
            bend[hit] += rng.normal(size=(int(hit.sum()), 3)) * 0.55
        d = _unit(d + bend)
        pts[:, k] = pts[:, k - 1] + d * seg
    return pts


def _trunk(rng, H, r0, lean=0.02, sweep=0.04, taper=0.85, top=0.006, toward=None, bole=None, seek=0.0):
    """The trunk: one stem from the ground to the height H that leans a little, wanders and rights itself. With
    `bole` (a share of the height) it keeps its girth up to there and then thins fast, as a tree does whose
    limbs take over from the trunk. seek: how hard it grows towards the open side `toward` all the way up (0.004
    ends about ten degrees off upright): the stems at the edge of a wood hang out over the gap."""
    P = int(np.clip(H / 0.4, 10, 80)) + 1
    pull = np.array([math.cos(toward), math.sin(toward), 0.0]) * seek if toward is not None else np.zeros(3)
    az = rng.uniform(0, 2 * np.pi) if toward is None else toward + rng.normal(0, 0.5)
    # no two stems of a stand are alike: some are stout, some overtopped and thin, and about one in ten leans hard,
    # any way it likes
    r0 = r0 * float(np.exp(rng.normal(0.0, 0.17)))
    if rng.random() < 0.1:
        lean, az = lean + rng.uniform(0.06, 0.2), rng.uniform(0, 2 * np.pi)
    d = _unit(np.array([lean * np.cos(az), lean * np.sin(az), 1.0]))
    pts = np.zeros((P, 3))
    w = rng.normal(size=3)
    for k in range(1, P):
        w = 0.75 * w + 0.65 * rng.normal(size=3)
        d = _unit(d + w * sweep / math.sqrt(P) + np.array([0.0, 0.0, 0.02]) + pull)
        pts[k] = pts[k - 1] + d
    pts *= H / pts[-1, 2]
    t = np.linspace(0, 1, P)
    if bole is None:
        rad = top + (r0 - top) * (1 - t) ** taper
    else:
        rad = top + (r0 - top) * np.where(t < bole, 1 - 0.12 * t / bole, 0.88 * ((1 - t) / (1 - bole)) ** taper)
    L = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
    return dict(pts=pts[None], rad=rad[None], L=np.array([L]), alive=np.array([True]), ph=np.zeros(1), rel=np.zeros(1))


def _reach(base, d0, env, want):
    """How long a straight stem from `base` along d0 may be before it leaves the outline of the crown, at most
    `want`. env: (height of the crown's base, of its widest place, of its top, radius at the widest place, radius
    at the base, how boxy the dome is: 1 a cone, 2 round, 3 broad-shouldered, the points of the trunk, about
    which the outline lies)."""
    cb, zc, top, R, R0, dome, axis = env
    s = np.linspace(0.04, 1.0, 26)[None, :] * want[:, None]
    p = base[:, None, :] + d0[:, None, :] * s[..., None]
    z = p[..., 2]
    r = np.hypot(p[..., 0] - np.interp(z, axis[:, 2], axis[:, 0]), p[..., 1] - np.interp(z, axis[:, 2], axis[:, 1]))
    up = np.clip((z - zc) / max(top - zc, 1e-3), 0, 1)
    lim = np.where(z >= zc, R * (1 - up ** dome) ** (1 / dome), R0 + (R - R0) * np.clip((z - cb) / max(zc - cb, 1e-3), 0, 1))
    inside = (r <= lim) & (z <= top)
    out = np.where(inside.all(1), s.shape[1], np.argmax(~inside, axis=1))
    return s[np.arange(len(want)), np.maximum(out - 1, 0)]


def _stems(rng, par, j, t, az, an, L, P, r0, droop=0.0, lift=0.0, wander=0.1, kink=0.0, alive=None, rel=None, taper=0.88,
           curtain=False, env=None, fill=1.0):
    """Stems that grow out of the stems j of the level `par` at t of their length: az is the angle about the
    parent (0 = its upper side, pi/2 = its side), an the angle away from it, L the length, r0 the girth at the
    base, or (a, b) for a * length + b (never more than 0.7 of the parent's there). curtain: what grows on these
    stems lies in the plane of the stem and its parent (the hanging sprays of a spruce); else it lies level.
    env: the outline of the crown, which no stem leaves (see _reach); fill: how much of that room it takes."""
    base, tan = _at(par['pts'][j], t)
    up, side = _frame(tan)
    d0 = _unit(np.cos(an)[:, None] * tan + np.sin(an)[:, None] * (np.cos(az)[:, None] * up + np.sin(az)[:, None] * side))
    flat = _frame(d0)[1]
    if curtain:
        across = tan - (tan * d0).sum(1, keepdims=True) * d0
        far = np.linalg.norm(across, axis=1) > 0.3
        flat[far] = _unit(across[far])
    L = np.asarray(L, float)
    if env is not None:
        L = np.maximum(_reach(base, d0, env, L) * fill, 0.08)
    if isinstance(r0, tuple):
        r0 = r0[0] * L + r0[1]
    pts = _grow(rng, base, d0, L, P, droop, lift, wander, kink)
    r = np.minimum(r0, 0.7 * _val_at(par['rad'][j], t))
    rad = r[:, None] * (1 - taper * np.linspace(0, 1, P) ** 1.15)
    al = par['alive'][j] if alive is None else (np.asarray(alive, bool) & par['alive'][j])
    first = 'prim' not in par
    out = dict(pts=pts, rad=rad, par=j, t=t, L=np.asarray(L, float), alive=al, ph=rng.random(len(j)),
               prim=np.arange(len(j)) if first else par['prim'][j],
               piv=base.copy() if first else par['piv'][j],
               Lp=np.asarray(L, float).copy() if first else par['Lp'][j],
               rel=np.asarray(rel, float) if rel is not None else par['rel'][j], flat=flat)
    return out


def _spread(rng, n, t0, t1):
    """n[i] places on stem i between t0 and t1 of its length: which stem, which number on it, where."""
    n = np.asarray(n, int)
    j = np.repeat(np.arange(len(n)), n)
    k = np.arange(len(j)) - (np.cumsum(n) - n)[j]
    t0, t1 = (np.broadcast_to(np.asarray(v, float), n.shape)[j] for v in (t0, t1))
    t = t0 + (t1 - t0) * (k + rng.uniform(0.2, 0.8, len(j))) / np.maximum(n[j], 1)
    last = k == n[j] - 1                              # the last one carries on from the parent's tip
    return j, k, np.where(last, 0.985, t), last


def _expose(o, az):
    """How each direction about the tree is favoured: (factor on a branch's length, 0..1 how open it is)."""
    cr = o['crowding']
    lit = np.maximum(0.0, np.cos(az - o['light'])) if o['light'] is not None else np.zeros_like(az)
    back = np.maximum(0.0, -np.cos(az - o['light'])) if o['light'] is not None else np.zeros_like(az)
    shade = 0.45 * cr * np.maximum(0.0, np.cos(az - o['neighbour'])) ** 2
    return (1 + 0.35 * lit * (0.4 + cr)) * (1 - shade) * (1 - 0.25 * back), lit


def _alive(rng, o, rel):
    """Which branches of the living crown are alive at this health: the low ones die first, below 0.6 the top too."""
    h = o['health']
    if h >= 0.999:
        return np.ones(len(rel), bool)
    score = 0.55 * rng.random(len(rel)) + 0.45 * np.clip(rel, 0, 1)
    return (score > (1 - h) * 1.05) & (rel < 1 - max(0.0, 0.6 - h) * 0.9)


def _break(rng, o, L, alive):
    """Dead branches lose their ends."""
    cut = (~alive) & (rng.random(len(L)) < 0.35 + 0.4 * (1 - o['health']))
    return np.where(cut, L * rng.uniform(0.15, 0.7, len(L)), L)


# ---------------------------------------------------------------- the species
def _spruce(rng, o, airy=0.0):
    """A conifer of whorls on one straight stem. airy: 0 a spruce; 1 a larch, whose whorls stand further apart on
    longer boughs with fewer branchlets, so that the sky shows through the crown."""
    H, cr, den = o['H'], o['crowding'], o['detail']
    grown = _smooth(3.0, 14.0, H)
    trunk = _trunk(rng, H, H / (2 * _lerp(55, 95, cr)), lean=rng.uniform(0, 0.02), sweep=0.025 + 0.02 * airy, taper=0.85, toward=o['light'],
                   seek=0.001 * (1 + airy) * (0.3 + cr))
    R = H * _lerp(0.30, 0.155, grown) * (1 - 0.35 * cr) * (1 + 0.2 * airy)
    cb = H * _lerp(0.04, _lerp(0.08, 0.62, cr), grown) * _lerp(1.0, o['rise'], cr)
    low = min(cb * 0.3 + 0.1, 2.2 - 1.4 * cr)       # in a dense stand the dead whorls begin a metre up
    if o['light'] is not None:                      # at an edge the lowest live branches sweep the grass
        low = min(low, 0.3)
    gap = float(np.clip(0.14 + H / 55, 0.22, 0.6)) * (1 + 0.35 * airy)
    z, az, size = [], [], []
    zz = low
    while zz < H - 0.35 * gap:
        m = int(rng.integers(4, 7))
        z += [zz] * m
        az += list(rng.uniform(0, 2 * np.pi) + 2 * np.pi * np.arange(m) / m + rng.normal(0, 0.22, m))
        size += [1.0] * m
        m2 = int(rng.integers(2, 5))
        z += list(zz + rng.uniform(0.2, 0.8, m2) * gap)
        az += list(rng.uniform(0, 2 * np.pi, m2))
        size += list(rng.uniform(0.3, 0.6, m2))
        zz += gap * rng.uniform(0.8, 1.2)
    z, az, size = np.array(z), np.array(az), np.array(size)
    keep = z < H - 0.05
    z, az, size = z[keep], az[keep], size[keep]
    f, lit = _expose(o, az)
    cba = cb * (1 - np.minimum(1.0, 1.25 * lit) ** 0.6)        # the lit side is alive from the ground up
    rel = (z - cba) / np.maximum(H - cba, 1e-3) + rng.normal(0, 0.02, len(z))
    live = (rel > 0) & _alive(rng, o, rel)
    u = np.clip((cba - z) / np.maximum(cba - low, 1e-3), 0, 1)                    # how far below the living crown
    keep = live | ((rel > 0) & (rng.random(len(z)) < 0.8)) | ((rel <= 0) & (rng.random(len(z)) < 0.95 * np.exp(-1.3 * u * (1 - 0.6 * cr))))
    z, az, size, rel, live, u, f = (v[keep] for v in (z, az, size, rel, live, u, f))
    rc = np.clip(rel, 0, 1)
    shape = (1 - rc) ** 0.8 * (1 - 0.45 * cr * (1 - _smooth(0, 0.3, rc))) + 0.04
    L = np.where(rel > 0, R * shape * size * rng.uniform(0.8, 1.15, len(z)) * f,
                 R * (0.12 + 0.75 * np.exp(-2.2 * u * (1 - 0.6 * cr)) * rng.random(len(z))) * size)       # in a dense stand the dead whorls stay on, long and thin
    L = np.maximum(_break(rng, o, L, live), 0.06)
    an = np.radians(np.where(rel > 0, _lerp(112, 48, rc ** 0.7), rng.uniform(98, 125, len(z))) + rng.normal(0, 5, len(z)))
    l1 = _stems(rng, trunk, np.zeros(len(z), int), z / H, az, an, L, 10, np.where(live, 0.0045, 0.0038) * L + 0.004,
                droop=np.where(live, _lerp(0.6, 0.05, rc) + 0.05 * L, 0.35), lift=np.where(live, _lerp(0.9, 0.2, rc), 0.0),
                wander=np.where(live, 0.12, 0.3), alive=live, rel=rc)
    # the leader: the last of the trunk, as a branch that goes straight up, so that it carries foliage like one
    top = _stems(rng, trunk, np.zeros(1, int), np.array([0.97]), np.zeros(1), np.zeros(1), np.array([min(gap, 0.03 * H + 0.2)]), 10,
                 np.array([0.012]), wander=0.02, alive=np.array([o['health'] > 0.55]), rel=np.ones(1))
    l1 = _join(l1, top)
    l1['prim'] = np.arange(len(l1['L']))
    # branchlets: to both sides in the plane of the branch, the older ones (near the trunk) hang
    live1 = l1['alive']
    fine = _lerp(0.55, 1.0, grown)                                     # a young tree's shoots are short and stand close
    n = np.where(live1, np.clip(np.rint(l1['L'] / (0.075 * fine * (1 + 0.5 * airy)) * math.sqrt(den)), 2, 60), np.rint(l1['L'] / 0.25)).astype(int)
    j, k, t, last = _spread(rng, n, 0.12, 1.0)
    bare = _lerp(0.3, 0.08, l1['rel'][j]) * (l1['L'][j] > 0.5)
    sgn = np.where(k % 2 == 0, 1.0, -1.0)
    az2 = sgn * (np.pi / 2 + rng.uniform(0.0, 0.5, len(j)) + 0.7 * (1 - t))
    an2 = np.radians(rng.normal(62, 8, len(j))) * np.where(last, 0.15, 1.0)
    prof = np.where(t < 0.35, 0.45 + 0.55 * t / 0.35, ((1 - t) / 0.65) ** 0.75) + 0.06
    L2 = np.maximum(l1['L'][j] * 0.36 * prof * rng.uniform(0.7, 1.2, len(j)), 0.07)
    al2 = live1[j] & ((t > bare) | (rng.random(len(j)) < 0.15))
    keep = al2 | (rng.random(len(j)) < np.where(live1[j], 0.5, 0.8))
    j, t, az2, an2, L2, al2 = (v[keep] for v in (j, t, az2, an2, L2, al2))
    L2 = np.where(al2, L2, L2 * rng.uniform(0.3, 0.9, len(j)))
    l2 = _stems(rng, l1, j, t, az2, an2, L2, 6, 0.0035 * L2 + 0.0015, droop=0.5 + 1.1 * (1 - t), lift=0.15, wander=0.15, alive=al2, curtain=True)
    return dict(levels=[trunk, l1, l2], tubes=[8, 3], twig_tubes=False, flare=0.75, roots=(5, 8), fine=fine)


def _pine(rng, o):
    H, cr, den = o['H'], o['crowding'], o['detail']
    grown = _smooth(4.0, 14.0, H)
    trunk = _trunk(rng, H, H / (2 * _lerp(40, 72, cr)), lean=rng.uniform(0, 0.04), sweep=0.035, taper=0.7, toward=o['light'], seek=0.002 * (0.3 + cr))
    R = H * _lerp(0.30, 0.21, grown) * (1 - 0.3 * cr)
    cb = H * _lerp(0.10, _lerp(0.42, 0.68, cr), grown) * _lerp(1.0, o['rise'], cr)
    env = (cb, cb + _lerp(0.25, 0.5, grown) * (H - cb), H, R, 0.55 * R, _lerp(1.3, 2.4, grown), trunk['pts'][0])
    # a young pine has regular whorls; an old one has kept few limbs, at no regular heights, and its top is round
    n = int(np.clip(round((H - cb) * _lerp(4.0, 2.4, grown)), 6, 30))
    z = cb + (H * 0.97 - cb) * np.sort(rng.random(n)) ** 0.8
    az = np.arange(n) * 2.4 + rng.normal(0, 0.6, n) + rng.uniform(0, 6.28)
    m = int(rng.poisson(1 + 7 * cr * grown))                                      # stubs of the limbs it lost
    low = min(cb, cb * 0.35 + 0.1, 3.0)
    z, az = np.concatenate([rng.uniform(low, cb, m), z]), np.concatenate([rng.uniform(0, 6.28, m), az])
    stub = np.arange(len(z)) < m
    f, lit = _expose(o, az)
    rel = np.clip((z - cb) / np.maximum(H - cb, 1e-3), 0, 1)
    live = ~stub & _alive(rng, o, rel)
    an = np.radians(np.where(stub, rng.uniform(75, 105, len(z)), _lerp(86, 42, rel) + rng.normal(0, 8, len(z))))
    L = np.where(stub, rng.uniform(0.15, 1.2, len(z)), _break(rng, o, 1.5 * R / np.maximum(np.sin(an), 0.4), live))
    fill = np.where(stub, 1.0, rng.uniform(0.7, 0.97, len(z)) * np.minimum(f, 1.2))
    l1 = _stems(rng, trunk, np.zeros(len(z), int), z / H, az, an, L, 12, (0.0095, 0.006), droop=np.where(live, 0.3, 0.3),
                lift=np.where(live, 0.55, 0.0), wander=0.3 * grown + 0.08, kink=0.3 * grown, alive=live, rel=rel, env=env, fill=fill)
    top = _stems(rng, trunk, np.zeros(1, int), np.array([0.97]), np.zeros(1), np.zeros(1), np.array([min(1.2, 0.04 * H + 0.2)]), 12,
                 np.array([0.015]), wander=0.25 * grown, alive=np.array([o['health'] > 0.55]), rel=np.ones(1))
    l1 = _join(l1, top)
    l1['prim'] = np.arange(len(l1['L']))
    lv = [trunk, l1]
    for gap, most, t0, share, lo, hi, girth, P, last in ((0.36, 16, 0.3, 0.3, 0.4, 2.6, (0.007, 0.004), 8, False),
                                                         (0.17, 12, 0.25, 0.4, 0.25, 0.9, (0.006, 0.003), 6, False),
                                                         (0.05, 12, 0.2, 0.0, 0.12, 0.3, (0.0, 0.0045), 4, True)):
        par = lv[-1]
        n = np.where(par['alive'], np.clip(np.rint(par['L'] / gap * (math.sqrt(den) if last else 1.0)), 2, most), np.rint(par['L'] / (4 * gap))).astype(int)
        j, k, t, end = _spread(rng, n, t0, 1.0)
        Lc = np.clip(par['L'][j] * (share + 0.3 * (1 - t)), lo, hi) * rng.uniform(0.7, 1.1, len(j)) if share else rng.uniform(lo, hi, len(j))
        Lc = np.where(par['alive'][j], Lc, Lc * 0.5)
        lv.append(_stems(rng, par, j, t, rng.normal(0, 1.5, len(j)), np.radians(rng.uniform(35, 65, len(j))) * np.where(end, 0.15, 1.0), Lc, P, girth,
                         droop=0.1, lift=0.7 if last else 0.5, wander=0.3, kink=0.0 if last else 0.2, env=None if last else env))
    return dict(levels=lv, tubes=[8, 5, 4, 3], twig_tubes=False, flare=0.35, roots=(4, 7))


_BROAD = dict(
    birch=dict(slender=(62, 100), lean=0.05, sweep=0.06, seek=0.006, taper=0.95, bole=None, grown=(3.0, 10.0),
               base=(0.15, 0.25, 0.60), crown=(0.21, 0.13), widest=0.35, foot=0.6, dome=1.8, per_m=2.8, most=55,
               an=(58, 24, 6), bend=dict(droop=0.6, lift=0.0, wander=0.25, kink=0.1), girth=(0.0085, 0.004), P=12,
               levels=[dict(gap=0.2, most=26, t0=0.2, az='sides', an=(40, 65), length=(0.22, 0.3, 0.25, 1.4), droop=0.9, lift=0.0, wander=0.3,
                            kink=0.1, girth=(0.005, 0.002), P=8),
                       dict(gap=0.115, most=22, t0=0.1, az='any', an=(40, 80), length=(0.0, 0.0, 0.3, 1.1), droop=2.6, lift=0.0, wander=0.25,
                            kink=0.0, girth=(0.0, 0.0018), P=7)],
               tubes=[8, 5, 3], flare=0.3, roots=(3, 6)),
    oak=dict(slender=(28, 55), lean=0.02, sweep=0.09, seek=0.003, taper=0.8, bole=0.45, stem=0.62, stem_closed=0.78, grown=(4.0, 12.0),
             base=(0.2, 0.16, 0.5), crown=(0.5, 0.13), widest=0.3, foot=0.75, dome=2.6, per_m=1.0, most=16, least=7,
             an=(72, 25, 8), bend=dict(droop=0.05, lift=0.1, wander=0.5, kink=0.5), girth=(0.016, 0.012), P=14,
             levels=[dict(gap=0.55, most=18, t0=0.25, az='any', an=(40, 70), length=(0.4, 0.3, 0.8, 6.0), droop=0.15, lift=0.2, wander=0.5, kink=0.4,
                          girth=(0.012, 0.005), P=10),
                     dict(gap=0.36, most=14, t0=0.15, az='any', an=(45, 70), length=(0.35, 0.0, 0.3, 1.4), droop=0.1, lift=0.15, wander=0.5, kink=0.3,
                          girth=(0.008, 0.003), P=7),
                     dict(gap=0.11, most=14, t0=0.1, az='any', an=(40, 70), length=(0.0, 0.0, 0.15, 0.4), droop=0.0, lift=0.2, wander=0.4, kink=0.0,
                          girth=(0.0, 0.0035), P=4)],
             tubes=[12, 8, 5, 3], twig_segs=2, flare=0.55, roots=(5, 8)),
    alder=dict(slender=(60, 90), lean=0.03, sweep=0.035, seek=0.004, taper=0.9, bole=None, grown=(3.0, 10.0),
               base=(0.15, 0.2, 0.55), crown=(0.21, 0.13), widest=0.22, foot=0.7, dome=1.3, per_m=3.0, most=55,
               an=(76, 40, 6), bend=dict(droop=0.15, lift=0.3, wander=0.2, kink=0.1), girth=(0.008, 0.003), P=10,
               levels=[dict(gap=0.2, most=24, t0=0.15, az='sides', an=(45, 65), length=(0.25, 0.3, 0.2, 1.6), droop=0.2, lift=0.2, wander=0.3,
                            kink=0.1, girth=(0.005, 0.002), P=6),
                       dict(gap=0.07, most=22, t0=0.1, az='any', an=(40, 65), length=(0.0, 0.0, 0.12, 0.4), droop=0.1, lift=0.2, wander=0.3,
                            kink=0.0, girth=(0.0, 0.002), P=4)],
               tubes=[8, 5, 3], twig_segs=2, flare=0.4, roots=(4, 7)),
)


def _broad(rng, o, name):
    """A broadleaf tree from the rules of its species: a spiral of limbs on the trunk that fill the outline of
    the crown, then finer levels down to the twigs that carry the leaves."""
    B = _BROAD[name]
    H, cr, den = o['H'], o['crowding'], o['detail']
    grown = _smooth(B['grown'][0], B['grown'][1], H)
    # where the trunk ends and limbs take over: higher in a closed stand, where an oak is a tall pole with a small crown
    Ht = H * _lerp(1.0, _lerp(B.get('stem', 1.0), B.get('stem_closed', B.get('stem', 1.0)), cr), grown)
    drawn = 1.0 - 0.5 * cr                 # stems of a closed stand are drawn straight up; a tree in the open wanders
    trunk = _trunk(rng, Ht, H / (2 * _lerp(B['slender'][0], B['slender'][1], cr)), lean=rng.uniform(0, B['lean']) * drawn,
                   sweep=B['sweep'] * drawn, taper=B['taper'], toward=o['light'], bole=B['bole'], seek=B['seek'] * (0.3 + cr))
    R = H * _lerp(B['crown'][0], B['crown'][1], cr) * _lerp(1.25, 1.0, grown)
    cb = H * _lerp(B['base'][0], _lerp(B['base'][1], B['base'][2], cr), grown) * _lerp(1.0, o['rise'], cr)
    env = (cb, cb + B['widest'] * (H - cb), H, R, R * B['foot'], B['dome'], trunk['pts'][0])
    n = int(np.clip(round((Ht - cb) * B['per_m']), B.get('least', 5), B['most']))
    k = np.arange(n)
    z = cb + (Ht * 0.96 - cb) * ((k + rng.uniform(0.1, 0.9, n)) / n) ** 0.9
    az = k * 2.4 + rng.normal(0, 0.5, n) + rng.uniform(0, 6.28)
    f, lit = _expose(o, az)
    z = np.maximum(z - cb * 0.5 * lit * (z < cb + 0.3 * (H - cb)), 0.6 * cb)       # the open side keeps lower limbs
    rel = np.clip((z - cb) / (Ht - cb), 0, 1)
    live = _alive(rng, o, rel)
    an = np.radians(_lerp(B['an'][0], B['an'][1], rel) + rng.normal(0, B['an'][2], n))
    b = B['bend']
    fill = _break(rng, o, rng.uniform(0.72, 0.98, n) * np.minimum(f, 1.2), live)
    limbs = _stems(rng, trunk, np.zeros(n, int), z / Ht, az, an, 1.5 * R / np.maximum(np.sin(an), 0.35), B['P'], tuple(B['girth']),
                   droop=b['droop'] * _lerp(0.2, 1.0, grown), lift=b['lift'] + 0.3 * (1 - grown), wander=b['wander'] * (0.4 + 0.6 * grown), kink=b['kink'],
                   alive=live, rel=rel, env=env, fill=fill)
    # the leader: the last of the trunk, as a limb that goes straight on, so that the top carries twigs like the rest
    top = _stems(rng, trunk, np.zeros(1, int), np.array([0.97]), np.zeros(1), np.zeros(1), np.array([max(min(1.5, 0.05 * H + 0.2), 0.9 * (H - Ht))]),
                 B['P'], np.array([0.012 if Ht == H else 1.0]), wander=0.1 if Ht == H else b['wander'], alive=np.array([o['health'] > 0.55]),
                 rel=np.ones(1))
    limbs = _join(limbs, top)
    limbs['prim'] = np.arange(len(limbs['L']))
    lv = [trunk, limbs]
    for i, r in enumerate(B['levels']):
        par, twigs = lv[-1], i == len(B['levels']) - 1
        n = np.clip(np.rint(par['L'] / r['gap'] * (math.sqrt(den) if twigs else 1.0)), 2, r['most']).astype(int)
        j, k, t, last = _spread(rng, n, r['t0'], 1.0)
        if r['az'] == 'sides':
            az = np.where(k % 2 == 0, 1.0, -1.0) * (np.pi / 2 + rng.normal(0, 0.5, len(j)))
        else:
            az = k * 2.4 + rng.uniform(0, 6.28, len(par['L']))[j] + rng.normal(0, 0.4, len(j))
        an = np.radians(rng.uniform(r['an'][0], r['an'][1], len(j))) * np.where(last, 0.15, 1.0)
        a, bb, lo, hi = r['length']
        Lc = np.clip(par['L'][j] * (a + bb * (1 - t)), lo, hi) * rng.uniform(0.7, 1.15, len(j)) if a + bb > 0 else rng.uniform(lo, hi, len(j))
        # dead wood loses its fine ends: most twigs of a dead limb are gone, the rest are short
        keep = par['alive'][j] | (rng.random(len(j)) < (0.3 if twigs else 0.6))
        j, t, az, an, Lc = (v[keep] for v in (j, t, az, an, Lc))
        Lc = np.where(par['alive'][j], Lc, Lc * rng.uniform(0.3, 0.8, len(j)))
        lv.append(_stems(rng, par, j, t, az, an, Lc, r['P'], tuple(r['girth']), droop=r['droop'] * _lerp(0.15, 1.0, grown),
                         lift=r['lift'] + 0.3 * (1 - grown), wander=r['wander'], kink=r['kink'], env=None if twigs else env))
    return dict(levels=lv, tubes=B['tubes'], twig_tubes=True, twig_segs=B.get('twig_segs', 3), flare=B['flare'], roots=B['roots'],
                hang=_lerp(0.25, 1.0, grown))


def _join(a, b):
    return {k: np.concatenate([a[k], b[k]]) for k in a}


def _snap(rng, o, sk):
    """A dead tree has lost its top: the trunk ends where it broke and everything above is gone."""
    if o['health'] > 0.2:
        return sk
    lv = sk['levels']
    P = lv[0]['pts'].shape[1]
    m = max(4, int(rng.uniform(0.45, 0.8) * (P - 1)) + 1)
    cut = (m - 1) / (P - 1)
    lv[0] = dict(lv[0], pts=lv[0]['pts'][:, :m].copy(), rad=lv[0]['rad'][:, :m].copy())
    keep = lv[1]['t'] < cut
    for i in range(1, len(lv)):
        new = np.cumsum(keep) - 1                                      # the new number of every stem that stays
        st = {k: v[keep] for k, v in lv[i].items()}
        if i == 1:
            st['t'], st['par'], st['prim'], prim_new = st['t'] / cut, np.zeros(int(keep.sum()), int), np.arange(int(keep.sum())), new
        else:
            st['par'], st['prim'] = prev_new[st['par']], prim_new[st['prim']]
        if i + 1 < len(lv):
            keep = keep[lv[i + 1]['par']]
        lv[i], prev_new = st, new
    return sk


# what a species is: how it grows, what its foliage and bark are. Colours are linear reflectances.
SPECIES = dict(
    spruce=dict(grow=_spruce, family='conifer', tall=34.0, tau=35.0, power=1.6, full=75,
                foliage=dict(kind='spray', piece=0.30, width=0.19, cross=0.7, cell=(192, 320), needle=0.016, pitch=0.0009, needle_w=0.0012, gloss=0.3,
                             card=((0.79, 0.95, 0.69), (0.79, 0.95, 0.69)), swell=(1.0, 1.0),
                             col=((0.020, 0.038, 0.011), (0.058, 0.090, 0.026)), twig=(0.16, 0.085, 0.04), through=0.15,
                             autumn=(0.3, 0.16, 0.05), brown=(0.20, 0.10, 0.04)),
                bark=dict(sets=('pine_bark',), scale=0.8, tint=(0.80, 0.74, 0.70), sat=0.6, value=0.75, relief=0.007, twig=(0.13, 0.07, 0.035),
                          twig_at=0.012, lichen=0.35, rough=1.0)),
    larch=dict(grow=lambda rng, o: _spruce(rng, o, airy=1.0), family='conifer', sheds=True, tall=32.0, tau=28.0, power=1.5, full=70,
               foliage=dict(kind='spray', piece=0.30, width=0.17, cross=0.6, cell=(192, 320), needle=0.024, pitch=0.0017, needle_w=0.0010, gloss=0.3,
                            card=((0.85, 1.04, 0.69), (0.84, 1.07, 0.64)), swell=(1.0, 1.0),
                            col=((0.045, 0.085, 0.016), (0.105, 0.165, 0.038)), twig=(0.20, 0.12, 0.06), through=0.3,
                            autumn=(0.60, 0.38, 0.04), brown=(0.30, 0.17, 0.05)),
               bark=dict(sets=('pine_bark',), scale=1.0, tint=(0.85, 0.74, 0.68), sat=0.7, value=0.8, relief=0.014, twig=(0.20, 0.13, 0.07),
                         twig_at=0.012, lichen=0.3, rough=1.0)),
    pine=dict(grow=_pine, family='conifer', tall=28.0, tau=35.0, power=1.5, full=80,
              foliage=dict(kind='tuft', length=(0.22, 0.27), width=0.125, cell=(160, 352), needle=0.055, pitch=0.0020, gloss=0.3, dark=0.55,
                           card=((0.56, 0.61, 0.50), (0.55, 0.63, 0.51)), swell=(1.0, 1.0),
                           col=((0.028, 0.055, 0.030), (0.060, 0.095, 0.050)), twig=(0.22, 0.11, 0.05), through=0.15,
                           autumn=(0.3, 0.18, 0.05), brown=(0.24, 0.12, 0.04)),
              bark=dict(sets=('pine_bark',), scale=1.3, tint=(0.85, 0.80, 0.78), sat=0.75, value=0.8, relief=0.022, twig=(0.20, 0.11, 0.06),
                        twig_at=0.01, upper=(0.62, 0.30, 0.13), upper_at=(0.36, 0.6), lichen=0.2, rough=1.0)),
    birch=dict(grow=lambda rng, o: _broad(rng, o, 'birch'), family='broadleaf', tall=25.0, tau=18.0, power=1.4, full=50,
               foliage=dict(kind='sprig', shape='birch', atlas=('acg_leafset014',), gap=0.07, size=0.17, aspect=0.9, hang=0.9, sky=0.15, out=50,
                            tip=1.0, cell=(224, 256), leaves=(6, 10), leaf=0.058, layout='alternate', broaden=1.4, gloss=0.35,
                            card=((1.05, 1.31, 0.97), (0.83, 1.02, 0.77)), swell=(1.07, 1.19), young=0.6, young_wide=(0.82, 0.48),
                            col=(0.085, 0.170, 0.035), vein=(0.16, 0.26, 0.07), twig=(0.05, 0.03, 0.025), through=0.42,
                            autumn=(0.62, 0.42, 0.04), brown=(0.26, 0.15, 0.05)),
               bark=dict(sets=('bark_brown_02',), scale=0.9, tint=(0.5, 0.48, 0.47), sat=0.5, value=0.7, relief=0.014, twig=(0.045, 0.025, 0.022),
                         twig_at=0.022, white=(0.74, 0.72, 0.66), lichen=0.25, rough=1.0)),
    oak=dict(grow=lambda rng, o: _broad(rng, o, 'oak'), family='broadleaf', tall=27.0, tau=45.0, power=1.4, full=110,
             foliage=dict(kind='sprig', shape='oak', atlas=('acg_leafset016',), gap=0.10, size=0.34, aspect=1.0, hang=0.25, sky=0.5, out=55,
                          tip=0.5, cell=(256, 256), leaves=(10, 14), leaf=0.115, layout='rosette', gloss=0.4,
                          card=((0.80, 1.21, 0.72), (0.74, 1.10, 0.65)), swell=(1.0, 1.0),
                          col=(0.045, 0.105, 0.025), vein=(0.13, 0.20, 0.06), twig=(0.07, 0.06, 0.05), through=0.36,
                          autumn=(0.42, 0.22, 0.04), brown=(0.24, 0.12, 0.04)),
             bark=dict(sets=('bark_brown_02',), scale=1.1, tint=(0.9, 0.88, 0.86), sat=0.8, value=0.8, relief=0.02, twig=(0.07, 0.06, 0.05),
                       twig_at=0.008, lichen=0.5, rough=1.0)),
    alder=dict(grow=lambda rng, o: _broad(rng, o, 'alder'), family='broadleaf', tall=22.0, tau=16.0, power=1.3, full=45,
               foliage=dict(kind='sprig', shape='alder', atlas=('acg_leafset024', 'acg_leafset009'), gap=0.09, size=0.25, aspect=0.9, hang=0.15,
                            sky=0.6, out=55, tip=0.9, cell=(224, 256), leaves=(6, 9), leaf=0.095, layout='alternate', gloss=0.4,
                            card=((0.81, 1.19, 0.75), (0.62, 0.87, 0.54)), swell=(0.96, 1.01),
                            col=(0.035, 0.085, 0.020), vein=(0.09, 0.16, 0.05), twig=(0.06, 0.045, 0.035), through=0.32,
                            autumn=(0.16, 0.19, 0.04), brown=(0.16, 0.10, 0.04)),
               bark=dict(sets=('bark_brown_02',), scale=0.7, tint=(0.62, 0.6, 0.6), sat=0.6, value=0.6, relief=0.012, twig=(0.06, 0.045, 0.035),
                         twig_at=0.01, lichen=0.45, rough=1.0)),
)

# the kinds a builder asks for: a species and what is fixed for it
KINDS = dict(
    spruce=('spruce', {}, 'Norway spruce, 20 to 32 m: a narrow dark cone, whorls of drooping boughs with hanging sprays, dead stubs below in a stand'),
    pine=('pine', {}, 'Scots pine, 18 to 26 m: a long bare trunk, orange above and plated below, a rounded irregular top of few crooked limbs'),
    birch=('birch', {}, 'silver birch, 15 to 23 m: a slender white trunk with black marks, rising limbs, thin hanging twigs, small leaves'),
    oak=('oak', {}, 'oak, 16 to 26 m: a short thick trunk, heavy crooked limbs, a broad dome of leaves in clumps'),
    alder=('alder', {}, 'alder, 13 to 21 m: a slender straight trunk to the top, short level branches, a narrow crown of round dark leaves'),
    larch=('larch', {}, 'larch, 19 to 30 m: an open cone of long boughs, soft light-green needles that turn gold in autumn and fall'),
    spruce_sapling=('spruce', dict(age=9), 'a young spruce, 2 to 4 m: branches to the ground, a broad cone'),
    birch_sapling=('birch', dict(age=5), 'a young birch, 2 to 4 m: a thin brown stem, few thin branches'),
    spruce_dead=('spruce', dict(health=0.0), 'a dead spruce: the top broken off, bare grey branches and stubs, bark coming off'),
    birch_dying=('birch', dict(health=0.4), 'a half-dead birch: bare dead limbs below and at the top, thin foliage with brown in it'),
)


def kinds():
    """The kinds `make` knows, each with one line. Every kind also takes height=, age=, health=, season=."""
    return {k: v[2] for k, v in KINDS.items()}


# ---------------------------------------------------------------- foliage: what sits on the twigs
def _foliage(rng, sp, sk, o):
    """The leaves or shoots of a tree as flat pieces: where each begins (p), its length vector (ay) and width
    vector (ax), which cut-out it shows, which stem it sits on, and what it is like (a random number, how far it
    has turned, how brown it is)."""
    fo, tw = sp['foliage'], sk['levels'][-1]
    live = tw['alive']
    den = o['detail']
    if fo['kind'] == 'sprig':
        # sprigs (a piece of twig with a few leaves) in a spiral along each twig, more of them towards its end
        n = np.where(live, np.maximum(2, np.rint(tw['L'] / fo['gap'] * math.sqrt(den))), 0).astype(int)
        j = np.repeat(np.arange(len(n)), n)
        k = np.arange(len(j)) - (np.cumsum(n) - n)[j]
        t = 0.05 + 0.95 * ((k + rng.uniform(0.2, 0.8, len(j))) / np.maximum(n[j], 1)) ** fo['tip']
        p, tan = _at(tw['pts'][j], t)
        up, side = _frame(tan)
        az = k * 2.4 + tw['ph'][j] * 6.28
        out = np.cos(az)[:, None] * up + np.sin(az)[:, None] * side
        g = np.radians(fo['out'] + rng.normal(0, 14, len(j)))
        a = _unit(np.cos(g)[:, None] * tan + np.sin(g)[:, None] * out - fo['hang'] * sk.get('hang', 1.0) * _Z * rng.uniform(0.6, 1.3, (len(j), 1)) + rng.normal(0, 0.15, (len(j), 3)))
        nrm = _unit(fo['sky'] * _Z + (1 - fo['sky']) * _unit(rng.normal(size=(len(j), 3))) + 0.3 * out)
        b = _unit(np.cross(a, nrm))
        size = fo['size'] * rng.uniform(0.75, 1.15, len(j))
        F = dict(p=p, ay=a * size[:, None], ax=b * (size * fo['aspect'])[:, None], stem=j, cell=rng.integers(0, 8, len(j)))
    elif fo['kind'] == 'spray':
        # a branchlet is covered end to end by pieces of spray that lie in its plane; some are crossed by a second
        fine = sk.get('fine', 1.0)
        m = np.where(live, np.maximum(1, np.ceil(tw['L'] / (fo['piece'] * fine * 0.85))), 0).astype(int)
        j = np.repeat(np.arange(len(m)), m)
        k = np.arange(len(j)) - (np.cumsum(m) - m)[j]
        p0, _ = _at(tw['pts'][j], k / m[j])
        p1, tan = _at(tw['pts'][j], (k + 1.0) / m[j])
        T, U, S = _frames(tw['pts'], tw['flat'])
        i = np.clip(np.rint((k + 0.5) / m[j] * (T.shape[1] - 1)).astype(int), 0, T.shape[1] - 1)
        roll = rng.normal(0, 0.45, len(j))
        b = np.cos(roll)[:, None] * S[j, i] + np.sin(roll)[:, None] * U[j, i]
        b2 = np.cos(roll + 1.4)[:, None] * S[j, i] + np.sin(roll + 1.4)[:, None] * U[j, i]
        last = k == m[j] - 1
        wd = fo['width'] * fine * rng.uniform(0.85, 1.15, len(j)) * np.minimum(1.0, tw['L'][j] / (0.3 * fine) + 0.3) * np.where(last, 0.9, 1.0)
        cell = np.where(last, rng.integers(6, 8, len(j)), rng.integers(0, 6, len(j)))
        x = rng.random(len(j)) < fo['cross']
        ay = (p1 - p0) * 1.18
        F = dict(p=np.concatenate([p0, p0[x]]), ay=np.concatenate([ay, ay[x]]), stem=np.concatenate([j, j[x]]),
                 ax=np.concatenate([b * wd[:, None], b2[x] * (wd[x] * 0.8)[:, None]]),
                 cell=np.concatenate([cell, np.where(last[x], rng.integers(6, 8, int(x.sum())), rng.integers(0, 6, int(x.sum())))]))
    else:
        # tufts of long needles at the ends of the twigs: four crossed pieces each, a second tuft on a long twig
        idx = np.flatnonzero(live)
        two = idx[tw['L'][idx] > 0.22]
        j = np.concatenate([idx, two])
        t = np.concatenate([np.ones(len(idx)), np.full(len(two), 0.55)])
        tip, tan = _at(tw['pts'][j], t)
        up, side = _frame(tan)
        ln = rng.uniform(fo['length'][0], fo['length'][1], len(j)) * np.where(t < 1, 0.8, 1.0)
        p = tip - tan * (0.8 * ln)[:, None]
        turn = rng.uniform(0, np.pi, len(j))
        P, AX, AY, ST = [], [], [], []
        for q in range(4):
            ang = turn + q * np.pi / 4
            b = np.cos(ang)[:, None] * side + np.sin(ang)[:, None] * up
            P.append(p), AX.append(b * (fo['width'] * rng.uniform(0.85, 1.15, len(j)))[:, None]), AY.append(tan * ln[:, None]), ST.append(j)
        F = dict(p=np.concatenate(P), ay=np.concatenate(AY), ax=np.concatenate(AX), stem=np.concatenate(ST))
        F['cell'] = rng.integers(0, 8, len(F['stem']))
    n = len(F['stem'])
    F['rand'] = rng.random(n)
    # the season and the tree's health: leaves turn (the outer and upper first, whole branches together), go brown, fall
    s, h = o['season'], o['health']
    broad = sp.get('sheds', sp['family'] == 'broadleaf')             # the trees that turn and drop what they carry
    turn_share = _smooth(0.12, 0.7, s) if broad else 0.0
    fall = (_smooth(0.5, 1.0, s) ** 1.5 if broad else 0.0)
    branch = tw['ph'][F['stem']]
    order = 0.45 * F['rand'] + 0.35 * branch + 0.2 * (1 - tw['rel'][F['stem']])
    F['autumn'] = np.clip((turn_share * 1.25 - order) * 3.0, 0, 1)
    sick = (1 - h) * 0.9
    F['brown'] = np.clip(((sick + 0.03) - (0.5 * rng.random(n) + 0.5 * branch)) * 5.0 + (0.6 * _smooth(0.75, 1.0, s) if broad else 0.0), 0, 1)
    gone = (rng.random(n) < fall) | (0.6 * rng.random(n) + 0.4 * branch < (1 - h) * 0.55)
    had = np.bincount(F['stem'], minlength=len(tw['L']))
    F = {k: v[~gone] for k, v in F.items()}
    F['share'] = 1.0 - float(gone.mean()) if n else 0.0          # how much of the foliage is still on the tree
    F['had'] = had                                               # the pieces each twig carried before any fell
    return F


# ---------------------------------------------------------------- cut-outs painted by code
def _blotch(rng, h, w, n=6):
    """Slow random variation in -1..1 over a picture of h x w."""
    g = rng.uniform(-1, 1, (n + 2, n + 2)).astype(np.float32)
    y, x = np.linspace(0, n, h, endpoint=False), np.linspace(0, n, w, endpoint=False)
    yi, xi = y.astype(int), x.astype(int)
    fy, fx = (y - yi)[:, None], (x - xi)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    return (g[yi][:, xi] * (1 - fy) * (1 - fx) + g[yi][:, xi + 1] * (1 - fy) * fx + g[yi + 1][:, xi] * fy * (1 - fx) + g[yi + 1][:, xi + 1] * fy * fx)


def _outline(shape, tb, side, rng):
    """Half the width of a leaf blade (0..1 of half the picture) at tb (0 base .. 1 tip), for each side."""
    if shape == 'birch':
        base = np.where(tb < 0.28, (tb / 0.28) ** 0.5, ((1 - tb) / 0.72) ** 0.95)
        teeth = 1 + 0.07 * ((tb * 9 + 0.3 * side) % 1 - 0.5) + 0.035 * ((tb * 27) % 1 - 0.5)
        return 0.9 * base * teeth
    # At the tip float32 sin(pi) can be negative. Fractional powers would paint NaNs.
    if shape == 'oak':
        env = np.maximum(0, np.sin(np.pi * np.clip(tb, 0, 1) ** 0.85)) ** 0.55 * (0.5 + 0.5 * tb ** 0.7)
        ph = np.where(side > 0, rng.uniform(0, 1), rng.uniform(0, 1))
        lobe = 1 - 0.42 * (0.5 - 0.5 * np.cos(2 * np.pi * (tb * rng.uniform(4.0, 4.8) + ph))) ** 1.3
        return 0.95 * env * lobe
    env = np.maximum(0, np.sin(np.pi * np.clip(tb, 0, 1) ** 0.8)) ** 0.5                         # alder: round, blunt
    return 0.93 * env * (1 + 0.03 * ((tb * 14) % 1 - 0.5))


def _leaf_sprite(rng, fo, size):
    """One leaf with its stalk, veins and small faults: (h, w, 4) in sRGB with straight alpha, the stalk's end in row 0."""
    w, h = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (y + 0.5) / h
    x = ((x + 0.5) / w - 0.5) * 2
    stalk = dict(birch=0.26, oak=0.07, alder=0.17)[fo['shape']]
    tb = (t - stalk) / (1 - stalk - 0.03)
    x = x - rng.uniform(-0.07, 0.07) * np.sin(np.pi * np.clip(tb, 0, 1))          # the midrib is a little bent
    side = np.sign(x)
    f = _outline(fo['shape'], np.clip(tb, 0, 1), side, rng)
    blade = np.clip((f - np.abs(x)) * w / 2 + 0.5, 0, 1) * (tb > 0) * (tb < 1)
    if fo['shape'] == 'alder':                                                    # the notch in the tip
        blade = blade * np.clip((0.975 - 0.07 * np.maximum(0, 1 - np.abs(x) / 0.22) - tb) * h, 0, 1)
    col, vein = _srgb(fo['col']), _srgb(fo['vein'])
    c = col[None, None] * (1 + 0.13 * _blotch(rng, h, w, 5)[..., None]) * (1 + 0.05 * _blotch(rng, h, w, 24)[..., None])
    nv = dict(birch=7, oak=6, alder=8)[fo['shape']]
    q = (tb - np.abs(x) * 0.55) * nv
    lat = np.exp(-((np.minimum(q % 1, 1 - q % 1) / nv) / 0.007) ** 2) * (q > 0.3) * 0.5
    mid = np.exp(-(x / (0.045 * (1.2 - np.clip(tb, 0, 1)))) ** 2)
    v = np.clip(mid * 0.85 + lat, 0, 1)[..., None]
    c = c * (1 - v) + vein[None, None] * v
    c = c * (0.86 + 0.14 * np.clip((f - np.abs(x)) * 6, 0, 1))[..., None]         # a darker rim
    a = blade
    for _ in range(int(rng.integers(0, 3))):                                      # holes eaten into it, with a brown edge
        cy, cx, r = rng.uniform(stalk + 0.15, 0.9), rng.uniform(-0.5, 0.5), rng.uniform(0.03, 0.08)
        d = np.hypot((t - cy) * h / (w / 2), x - cx) / r
        a = a * np.clip((d - 1) * r * w / 2 + 0.5, 0, 1)
        rim = np.clip(1.6 - d, 0, 1)[..., None] * 0.7
        c = c * (1 - rim) + _srgb(fo['brown'])[None, None] * rim
    st = np.clip((0.05 - np.abs(x)) * w / 2 + 0.5, 0, 1) * (tb <= 0.02) * (t > 0.01)
    c = np.where((st > a)[..., None], vein[None, None] * 0.85, c)
    a = np.maximum(a, st)
    return np.concatenate([np.clip(c, 0, 1), a[..., None]], -1).astype(np.float32)


def _lin(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4).astype(np.float32)


def _pixels(path):
    """A picture file as an array (rows from the bottom), without leaving it in the file."""
    import bpy
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def _photo_leaves(fo):
    """Single leaves photographed, from a leaf set of the library, brought to the green of the species: pictures
    (h, w, 4) with the stalk's end in row 0. None where there is no library or no fitting set."""
    try:
        assets = _assets()
        have = set(assets.names('atlas'))
        nm = next((a for a in fo.get('atlas', ()) if a in have), None)
        if nm is None:
            return None
        with open(assets.path(nm, 'cards')) as f:
            cards = json.load(f)
        col, op = _pixels(assets.path(nm, 'color')), _pixels(assets.path(nm, 'opacity'))
    except Exception as e:
        print('trees: leaves painted here, not photographed (%s)' % e)
        return None
    out = []
    for c in cards[:8]:
        u0, v0, u1, v1 = c['uv']
        rgb = col[int(v0 * col.shape[0]):int(v1 * col.shape[0]), int(u0 * col.shape[1]):int(u1 * col.shape[1]), :3]
        a = op[int(v0 * op.shape[0]):int(v1 * op.shape[0]), int(u0 * op.shape[1]):int(u1 * op.shape[1]), :1]
        hh, ww = min(rgb.shape[0], a.shape[0]), min(rgb.shape[1], a.shape[1])
        pic = np.concatenate([rgb[:hh, :ww], a[:hh, :ww]], -1)
        side = c.get('side', 'bottom')
        pic = pic[::-1] if side == 'top' else pic.transpose(1, 0, 2) if side == 'left' else pic.transpose(1, 0, 2)[::-1] if side == 'right' else pic
        # _sprig_sprite anchors the bottom centre. Put the atlas stalk there without
        # stretching the cut-out. Its width in the sprig scales with the padded aspect.
        if 'pivot' in c:
            axis = 1 if side in ('left', 'right') else 0
            lo, hi = (v0, v1) if axis else (u0, u1)
            x = (c['pivot'][axis] - lo) / (hi - lo)
            shift = round((2 * x - 1) * pic.shape[1])
            if shift:
                pic = np.pad(pic, ((0, 0), (max(-shift, 0), max(shift, 0)), (0, 0)))
        out.append(np.ascontiguousarray(pic))
    # a scanned leaf is of another tree and lit for the scanner: keep its veins and blotches, take the species' green
    wsum = sum(float(p[..., 3].sum()) for p in out)
    mean = sum((_lin(p[..., :3]) * p[..., 3:4]).sum((0, 1)) for p in out) / max(wsum, 1e-6)
    gain = np.clip(np.asarray(fo['col'], np.float32) / np.maximum(mean, 1e-4), 0.15, 4.0)
    for p in out:
        p[..., :3] = _srgb(np.clip(_lin(p[..., :3]) * gain, 0, 1))
    return out


def _sprig_sprite(rng, fo, size, leaves):
    """A piece of twig with its leaves, seen flat: (h, w, 4) in sRGB with straight alpha, the twig's base in the
    middle of row 0. leaves: single leaves, each as a list of smaller and smaller pictures."""
    w, h = size
    k = h / fo['size']                                                 # pixels per metre
    pic = np.zeros((h, w, 4), np.float32)
    n = int(rng.integers(fo['leaves'][0], fo['leaves'][1] + 1))
    ll = fo['leaf'] * k
    rosette = fo['layout'] == 'rosette'
    top = h - 1.12 * ll
    bend = rng.normal(0, 0.05) * w

    def twig(s):
        return np.array([w / 2 + bend * s * s, top * s])
    col = _srgb(fo['twig'])
    for a, b in ((0.0, 0.34), (0.34, 0.67), (0.67, 1.0)):
        _line(pic, twig(a), twig(b), 0.0035 * k * (1 - 0.5 * a), 0.0035 * k * (1 - 0.5 * b), col)
    for q in rng.permutation(n):
        if q == n - 1:                                                 # the last leaf carries on from the twig's end
            s, ang = 1.0, rng.normal(0, 0.25)
        elif rosette:                                                  # leaves crowd at the end of the twig and stand all round it
            s, ang = 1 - 0.35 * rng.random() ** 2, (q / max(n - 2, 1) - 0.5) * math.radians(230) + rng.normal(0, 0.2)
        else:
            s, ang = (q + rng.uniform(0.3, 0.7)) / n, (1.0 if q % 2 else -1.0) * math.radians(rng.normal(55, 18))
        d, e = np.array([math.sin(ang), math.cos(ang)]), np.array([math.cos(ang), -math.sin(ang)])
        leaf = leaves[int(rng.integers(len(leaves)))]
        ln = ll * rng.uniform(0.7, 1.1) * rng.uniform(0.8, 1.0)        # its size, and how far it is turned away
        wd = ln * leaf[0].shape[1] / leaf[0].shape[0] * fo.get('broaden', 1.0) * rng.uniform(0.6, 1.0)
        _stamp(pic, leaf, twig(s) - e * wd / 2, e * wd, d * ln, rng.uniform(0.78, 1.08))
    return pic


def _strokes(dst, p0, p1, width, col):
    """Many thin pointed strokes at once (needles): from p0 to p1 (N,2 pixels), `width` pixels wide at the base,
    in the colours col (N,3); painted over dst."""
    h, w = dst.shape[:2]
    ln = np.linalg.norm(p1 - p0, axis=1)
    m = int(np.ceil(ln.max() / 0.5)) + 1
    u = np.linspace(0, 1, m)
    q = p0[:, None] + (p1 - p0)[:, None] * u[None, :, None] - 0.5
    wgt = (ln / (m - 1) * width)[:, None] * (1.15 - 0.7 * u)[None]    # the area each sample stands for
    x0, y0 = np.floor(q[..., 0]).astype(int), np.floor(q[..., 1]).astype(int)
    fx, fy = q[..., 0] - x0, q[..., 1] - y0
    cc = np.broadcast_to(col[:, None], q.shape[:2] + (3,))
    acc = np.zeros((4, h * w))
    for dx, dy, f in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        x, y = x0 + dx, y0 + dy
        ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
        idx, a = (y * w + x)[ok], (wgt * f)[ok]
        acc[3] += np.bincount(idx, a, h * w)
        for c in range(3):
            acc[c] += np.bincount(idx, a * cc[..., c][ok], h * w)
    a = acc[3].reshape(h, w)
    rgb = (acc[:3] / np.maximum(acc[3], 1e-6)).reshape(3, h, w).transpose(1, 2, 0)
    _over(dst, rgb.astype(np.float32), np.clip(a, 0, 1).astype(np.float32))


def _needles(rng, fo, pic, S, k, forward=1.0):
    """Set the shoots S (rows of x0, y0, x1, y1 in pixels) with needles all round: those to the sides are seen
    at full length, those that point at the eye as short dashes over the shoot. k: pixels per metre."""
    L = np.hypot(S[:, 2] - S[:, 0], S[:, 3] - S[:, 1])
    n = np.maximum(3, (L / (fo['pitch'] * k) * 3).astype(int))
    i = np.repeat(np.arange(len(S)), n)
    u = rng.random(len(i))
    d = (S[i, 2:] - S[i, :2]) / np.maximum(L[i, None], 1e-6)
    e = np.stack([d[:, 1], -d[:, 0]], -1)
    kind = rng.integers(0, 3, len(i))
    sg = np.where(kind == 0, 1.0, -1.0)
    th = np.radians(np.where(kind == 2, rng.normal(0, 20, len(i)), np.clip(rng.normal(52, 13, len(i)), 15, 85))) * (1 - 0.5 * u ** 4) * forward
    nl = fo['needle'] * k * rng.uniform(0.75, 1.1, len(i)) * np.where(kind == 2, 0.55, 1.0) * (1 - 0.3 * u ** 3)
    b = S[i, :2] + d * (u * L[i])[:, None]
    tip = b + (d * np.cos(th)[:, None] + e * (sg * np.sin(th))[:, None]) * nl[:, None]
    mixc = rng.random(len(i))[:, None] ** 1.5
    c0, c1 = _srgb(fo['col'][0]), _srgb(fo['col'][1])
    col = (c0[None] * (1 - mixc) + c1[None] * mixc) * (1 + 0.45 * u[:, None] ** 3) * rng.uniform(0.85, 1.12, (len(i), 1))
    _strokes(pic, b, tip, fo.get('needle_w', 0.0011) * k, np.clip(col, 0, 1))


def _spray_sprite(rng, fo, size, tip):
    """A piece of a spruce branchlet seen flat: its axis up the middle, shoots to both sides, every shoot set with
    needles. The piece goes on beyond its lower and upper edge, so pieces laid end to end join; tip: the end
    of a branchlet, which runs out to a point."""
    w, h = size
    k = h / fo['piece']
    pic = np.zeros((h, w, 4), np.float32)
    lean = rng.normal(0, 0.02) * w if tip else 0.0
    S = [(w / 2, -0.3 * h, w / 2 + lean, h * (0.97 if tip else 1.3))]

    def shoot(y, sgn, ln, strong):
        th = math.radians(rng.normal(58, 9))
        x0 = w / 2 + lean * float(np.clip(y / h, 0, 1))
        S.append((x0, y, x0 + sgn * ln * math.sin(th), y + ln * math.cos(th)))
        for _ in range(int(rng.integers(2, 5)) if strong else 0):       # a strong shoot has shoots of its own
            f, l2 = rng.uniform(0.25, 0.7), ln * rng.uniform(0.3, 0.5)
            th2 = th + rng.choice([-1.0, 1.0]) * math.radians(rng.uniform(35, 55))
            xa, ya = x0 + sgn * ln * f * math.sin(th), y + ln * f * math.cos(th)
            S.append((xa, ya, xa + sgn * l2 * math.sin(th2), ya + l2 * math.cos(th2)))

    y = -0.3 * h + rng.random() * 0.07 * k
    while y < h * (0.92 if tip else 1.25):                              # a year's growth: a strong shoot to each side, short ones between
        reach = 0.47 * w * ((1.02 - float(np.clip(y / h, 0, 1))) ** 0.75 if tip else 1.0)
        for sgn in (-1.0, 1.0):
            shoot(y + rng.normal(0, 0.004) * k, sgn, reach * rng.uniform(0.7, 1.05), True)
        step = 0.07 * k * rng.uniform(0.75, 1.3)
        for _ in range(int(rng.integers(2, 5))):
            shoot(y + step * rng.uniform(0.15, 0.85), rng.choice([-1.0, 1.0]), reach * rng.uniform(0.25, 0.6), False)
        y += step
    S = np.array(S)
    for a in S:
        _line(pic, a[:2], a[2:], 0.0026 * k, 0.0012 * k, _srgb(fo['twig']))
    _needles(rng, fo, pic, S, k)
    return pic


def _tuft_sprite(rng, fo, size):
    """The end of a pine twig as one of the crossed pieces that make a tuft: needles that point forward, the older
    ones further back stand wider; each is seen at its own slant, so they are of all lengths. The twig ends at
    0.8 of the picture's height."""
    w, h = size
    k = h / fo['length'][1]
    pic = np.zeros((h, w, 4), np.float32)
    _line(pic, (w / 2, 0), (w / 2, 0.8 * h), 0.006 * k, 0.004 * k, _srgb(fo['twig']))
    n = int(0.8 * h / (fo['pitch'] * k) * 3)
    u = rng.uniform(0.03, 1.0, n) ** 0.8
    sg = rng.choice([-1.0, 1.0], n)
    th = np.radians(np.clip(rng.normal(42, 20, n), 4, 88)) * (1 - 0.6 * u ** 2)
    nl = fo['needle'] * k * rng.uniform(0.35, 1.1, n)
    b = np.stack([np.full(n, w / 2.0), u * 0.8 * h], -1)
    tip = b + np.stack([sg * np.sin(th), np.cos(th)], -1) * nl[:, None]
    mixc = rng.random(n)[:, None] ** 1.5
    c0, c1 = _srgb(fo['col'][0]), _srgb(fo['col'][1])
    col = (c0[None] * (1 - mixc) + c1[None] * mixc) * (0.8 + 0.35 * u[:, None]) * rng.uniform(0.85, 1.12, (n, 1))
    _strokes(pic, b, tip, 0.0017 * k, np.clip(col, 0, 1))
    return pic


def _mips(spr):
    """A cut-out and its smaller versions, each half the one before (averaged, so that thin needles thin out
    instead of dropping out when it is painted small)."""
    out = [spr]
    pm = spr.copy()
    pm[..., :3] *= pm[..., 3:4]
    while min(pm.shape[:2]) >= 8:
        h, w = pm.shape[0] // 2 * 2, pm.shape[1] // 2 * 2
        pm = pm[:h, :w].reshape(h // 2, 2, w // 2, 2, 4).mean((1, 3))
        s = pm.copy()
        s[..., :3] /= np.maximum(s[..., 3:4], 1e-4)
        out.append(s)
    return out


def _stamp(dst, mips, o, ax, ay, shade=1.0):
    """Paint a cut-out on the picture dst: its lower left corner at o, its width along ax and its length along ay
    (pixels; any parallelogram, so a leaf seen at a slant is painted at a slant)."""
    det = ax[0] * ay[1] - ax[1] * ay[0]
    if abs(det) < 0.8:
        return
    per = max(math.hypot(ax[0], ax[1]) / mips[0].shape[1], math.hypot(ay[0], ay[1]) / mips[0].shape[0])
    spr = mips[int(np.clip(round(-math.log2(max(per, 1e-6))), 0, len(mips) - 1))]
    sh, sw = spr.shape[:2]
    cx = (o[0], o[0] + ax[0], o[0] + ay[0], o[0] + ax[0] + ay[0])
    cy = (o[1], o[1] + ax[1], o[1] + ay[1], o[1] + ax[1] + ay[1])
    x0, x1 = max(0, int(math.floor(min(cx)))), min(dst.shape[1], int(math.ceil(max(cx))) + 1)
    y0, y1 = max(0, int(math.floor(min(cy)))), min(dst.shape[0], int(math.ceil(max(cy))) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    X, Y = np.meshgrid(np.arange(x0, x1) + 0.5 - o[0], np.arange(y0, y1) + 0.5 - o[1])
    u, v = (X * ay[1] - Y * ay[0]) / det, (Y * ax[0] - X * ax[1]) / det
    ok = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    s = spr[np.clip((v * sh).astype(int), 0, sh - 1), np.clip((u * sw).astype(int), 0, sw - 1)]
    _over(dst[y0:y1, x0:x1], s[..., :3] * shade, s[..., 3] * ok)


def _over(d, rgb, a):
    oa = a + d[..., 3] * (1 - a)
    d[..., :3] = (rgb * a[..., None] + d[..., :3] * (d[..., 3] * (1 - a))[..., None]) / np.maximum(oa, 1e-6)[..., None]
    d[..., 3] = oa


def _line(dst, p0, p1, w0, w1, col):
    """A twig on the picture: from p0 to p1, w0 to w1 pixels wide; thinner than a pixel, it is painted fainter."""
    pad = max(w0, w1) / 2 + 1.5
    x0, x1 = max(0, int(min(p0[0], p1[0]) - pad)), min(dst.shape[1], int(max(p0[0], p1[0]) + pad) + 1)
    y0, y1 = max(0, int(min(p0[1], p1[1]) - pad)), min(dst.shape[0], int(max(p0[1], p1[1]) + pad) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    X, Y = np.meshgrid(np.arange(x0, x1) + 0.5 - p0[0], np.arange(y0, y1) + 0.5 - p0[1])
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    u = np.clip((X * dx + Y * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
    d = np.hypot(X - u * dx, Y - u * dy)
    wd = w0 + (w1 - w0) * u
    a = np.clip(np.maximum(wd, 1.0) / 2 + 0.5 - d, 0, 1) * np.minimum(wd, 1.0)
    _over(dst[y0:y1, x0:x1], np.broadcast_to(col, a.shape + (3,)), a)


def _ancestors(levels, c):
    """For every level below c: which stem of level c each of its stems grows on."""
    anc = {c: np.arange(len(levels[c]['L']))}
    for i in range(c + 1, len(levels)):
        anc[i] = anc[i - 1][levels[i]['par']]
    return anc


def _chord(st, sel=None):
    """The straight frame of each stem: its base, T from base to tip, U up across it and S level across it (or in
    the plane its sprays lie in). A card is a flat piece in this frame and its picture is drawn in it."""
    pts = st['pts'] if sel is None else st['pts'][sel]
    T = _unit(pts[:, -1] - pts[:, 0])
    side = (st['flat'] if sel is None else st['flat'][sel]) if 'flat' in st else _frame(T)[1]
    S = _unit(side - (side * T).sum(1, keepdims=True) * T)
    return pts[:, 0], T, np.cross(S, T), S


def _cell(levels, F, mips, c, j, plane, share, area, twig, anc, thin=1.0, dark=0.74):
    """The picture of one stem j of level c with all that grows on it, as it is seen square on in the stem's
    straight frame: x runs from its base to its tip; plane 'top' looks down on it (y = to its side), 'side' looks
    from its side (y = up). share: how much of the foliage is painted; area: how many pixels the picture may
    have. Returns the picture and, in metres, the rectangle it shows, the stem's length and the box of what is painted."""
    st = levels[c]
    base, T, U, S = (v[0] for v in _chord(st, np.array([j])))
    A, D = (S, U) if plane == 'top' else (U, S)

    def flat(q):
        r = q - base
        return r @ T, r @ A, r @ D

    segs = []                                                         # twigs: (x0, y0, x1, y1, r0, r1)
    for lv in range(c, len(levels)):
        m = np.flatnonzero(anc[lv] == j)
        if not len(m):
            continue
        pts, rad = levels[lv]['pts'][m], levels[lv]['rad'][m]
        x, y, _ = flat(pts.reshape(-1, 3))
        x, y = x.reshape(pts.shape[:2]), y.reshape(pts.shape[:2])
        segs.append(np.stack([x[:, :-1], y[:, :-1], x[:, 1:], y[:, 1:], rad[:, :-1], rad[:, 1:]], -1).reshape(-1, 6))
    segs = np.concatenate(segs)
    sel = np.flatnonzero((anc[len(levels) - 1][F['stem']] == j) & (F['rand'] < share * thin)) if share > 0 else np.zeros(0, int)
    ox, oy, od = flat(F['p'][sel] - F['ax'][sel] / 2)
    axx, axy = F['ax'][sel] @ T, F['ax'][sel] @ A
    ayx, ayy = F['ay'][sel] @ T, F['ay'][sel] @ A
    xs = np.concatenate([segs[:, 0], segs[:, 2], ox, ox + axx, ox + ayx, ox + axx + ayx])
    ys = np.concatenate([segs[:, 1], segs[:, 3], oy, oy + axy, oy + ayy, oy + axy + ayy])
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), max(ys.max(), ys.min() + 0.06)
    asp = float(np.clip((x1 - x0) / max(y1 - y0, 1e-3), 0.4, 3.2))     # the picture takes the shape of what it shows
    w, h = int(np.clip(round(math.sqrt(area * asp) / 16) * 16, 96, 384)), int(np.clip(round(math.sqrt(area / asp) / 16) * 16, 96, 384))
    k = min((w - 6) / max(x1 - x0, 1e-3), (h - 6) / max(y1 - y0, 1e-3))             # pixels per metre
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    X0, Y0 = xm - w / 2 / k, ym - h / 2 / k
    pic = np.zeros((h, w, 4), np.float32)
    col = _srgb(twig)
    for g in segs:
        _line(pic, ((g[0] - X0) * k, (g[1] - Y0) * k), ((g[2] - X0) * k, (g[3] - Y0) * k), 2 * g[4] * k, 2 * g[5] * k, col)
    order = np.argsort(od)
    shade = np.linspace(dark, 1.0, max(len(order), 1))
    for n, q in enumerate(order):
        _stamp(pic, mips[F['cell'][sel[q]]], ((ox[q] - X0) * k, (oy[q] - Y0) * k), (axx[q] * k, axy[q] * k), (ayx[q] * k, ayy[q] * k), shade[n])
    return pic, (X0, X0 + w / k, Y0, Y0 + h / k, float(st['L'][j]), float(x0), float(x1), float(y0), float(y1))


def _pack(pics, width=2048):
    """Lay pictures side by side in rows; returns the sheet and each picture's (u0, v0, u1, v1) on it."""
    x = y = rowh = 0
    place = []
    for p in pics:
        h, w = p.shape[:2]
        if x + w > width:
            x, y, rowh = 0, y + rowh, 0
        place.append((x, y))
        x, rowh = x + w, max(rowh, h)
    H = y + rowh
    sheet = np.zeros((H, width, 4), np.float32)
    rects = []
    for p, (x, y) in zip(pics, place):
        h, w = p.shape[:2]
        sheet[y:y + h, x:x + w] = p
        rects.append(((x + 0.5) / width, (y + 0.5) / H, (x + w - 0.5) / width, (y + h - 0.5) / H))
    return sheet, rects


SHARES = (1.0, 0.45, 0.0)                # the cards come full, thin and bare


def _atlas_arrays(name, library=False):
    """Everything painted for one species: the sheet (sRGB, straight alpha, first row at the bottom), where each
    cut-out lies on it, and what the cards of the middle and far level show."""
    key = ('atlas', name, library)
    if key in _cache:
        return _cache[key]
    sp = SPECIES[name]
    fo = sp['foliage']
    rng = np.random.default_rng([77, sum(map(ord, name))])
    if fo['kind'] == 'sprig':
        leaves = (_photo_leaves(fo) if library else None) or [_leaf_sprite(rng, fo, (160, 256)) for _ in range(6)]
        leaves = [_mips(l) for l in leaves]
        sprites = [_sprig_sprite(rng, fo, fo['cell'], leaves) for _ in range(8)]
    elif fo['kind'] == 'spray':
        sprites = [_spray_sprite(rng, fo, fo['cell'], q >= 6) for q in range(8)]
    else:
        sprites = [_tuft_sprite(rng, fo, fo['cell']) for _ in range(8)]
    mips = [_mips(s) for s in sprites]
    # a tree of the species, grown once, is the model for the cards
    o = _options(name, 12345, None, None, None, 0.3, 0.0, 1.0, 1.0)
    rs = np.random.default_rng([12345, 5])
    sk = sp['grow'](rs, o)
    F = _foliage(rs, sp, sk, o)
    lv = sk['levels']
    c1, c2 = _card_level(lv, 1600), _card_level(lv, 260)
    pics, meta = list(sprites), dict(sprites=8, l1=[], l2=[], c1=c1, c2=c2)
    for c, tag, quant in ((c1, 'l1', (0.15, 0.4, 0.65, 0.85, 0.97)), (c2, 'l2', (0.3, 0.55, 0.8, 0.97))):
        if tag == 'l2' and c2 == c1:                                    # one level serves both: the same pictures
            meta['l2'] = meta['l1']
            break
        anc = _ancestors(lv, c)
        cand = np.flatnonzero(lv[c]['alive'])
        cand = cand[np.argsort(lv[c]['L'][cand])]
        for share in SHARES:
            for qn in quant:
                j = int(cand[min(len(cand) - 1, int(qn * len(cand)))])
                for plane in ('top', 'side'):
                    pic, rect = _cell(lv, F, mips, c, j, plane, share, 36000, fo['twig'], anc, fo.get('thin', 1.0), fo.get('dark', 0.74))
                    # a flat card is lit unlike the leaves it stands for (no leaf shades another, less light comes
                    # through): its colours are brought to what the near level shows from the same place. The
                    # tints were measured on a tree alone over nothing; oak and alder were then moved half way to
                    # what they show far off in front of a bright sky, where a card stands greener than its leaves
                    tint = fo.get('card', ((1.0, 1.0, 1.0),) * 2)[0 if tag == 'l1' else 1]
                    if share == 0.0:                     # a bare stem is wood alone: it keeps its own colour
                        tint = (1.0, 1.0, 1.0)
                    pic[..., :3] = np.clip(_srgb(_lin(pic[..., :3]) * np.array(tint, np.float32)), 0.0, 1.0)
                    meta[tag].append(dict(n=len(pics), rect=rect, share=share, plane=plane))
                    pics.append(pic)
    sheet, rects = _pack(pics)
    # where nothing is painted the colour is that of the foliage, so that the edge of a cut-out has no dark fringe
    a = sheet[..., 3]
    if a.sum() > 0:
        mean = (sheet[..., :3] * a[..., None]).sum((0, 1)) / a.sum()
        sheet[..., :3] = np.where((a < 0.004)[..., None], mean[None, None], sheet[..., :3])
    meta['rects'] = rects
    _cache[key] = (sheet, meta)
    return sheet, meta


def _fit(n, room, tube, must=False):
    """How the cards of n stems fit into `room` triangles: how many stems (the longest) get a second, crossed
    card, how many get a tube of `tube` triangles as well. None when nothing fits."""
    for both, tubes in ((n, n), (n, n // 3), (n, 0), (n // 2, 0), (0, 0)):
        if 2 * (n + both) + tube * tubes <= room:
            return both, tubes
    return (0, 0) if must else None


def _card_level(lv, most):
    """The level whose stems become cards: the finest above the twigs that has at most `most` live stems."""
    c = 1
    for i in range(1, len(lv) - 1):
        if int(lv[i]['alive'].sum()) <= most:
            c = i
    return c


# ---------------------------------------------------------------- options
def _options(name, seed, height, age, light_from, crowding, season, health, detail):
    sp = SPECIES[name]
    rng = np.random.default_rng([int(seed), 1])
    if height is None:
        if age is None:
            age = sp['full'] * rng.uniform(0.7, 1.15)
        height = sp['tall'] * (1 - math.exp(-age / sp['tau'])) ** sp['power'] * rng.uniform(0.92, 1.08)
    height = float(np.clip(height, 0.6, 60.0))
    light = None
    if light_from is not None:
        if isinstance(light_from, (int, float)):
            light = math.radians(light_from)
        else:
            light = math.atan2(float(light_from[1]), float(light_from[0]))
    if isinstance(season, str):
        season = dict(spring=0.0, summer=0.0, autumn=0.6, fall=0.6, late=0.85, winter=1.0)[season]
    o = dict(H=height, crowding=float(np.clip(crowding, 0, 1)), light=light, neighbour=float(rng.uniform(0, 2 * np.pi)),
             season=float(np.clip(season, 0, 1)), health=float(np.clip(health, 0, 1)), detail=float(np.clip(detail, 0.2, 3.0)))
    # in a stand no two crowns begin at one height: a ruled line under the crowns gives a planted wood away
    o['rise'] = float(rng.uniform(0.85, 1.18))
    return o


# ---------------------------------------------------------------- meshes
class _Parts:
    """Pieces of one mesh, gathered and then written in one go."""

    def __init__(self):
        self.v, self.q, self.uv, self.mat, self.piv, self.w, self.col, self.n = [], [], [], [], [], [], [], 0

    def add(self, verts, quads, uv, mat, piv, w, col):
        verts = verts.reshape(-1, 3)
        n = len(verts)
        self.v.append(verts)
        self.q.append(quads.reshape(-1, 4) + self.n)
        self.uv.append(uv.reshape(-1, 2))
        self.mat.append(np.full(len(quads.reshape(-1, 4)), mat, np.int32))
        for store, a, k in ((self.piv, piv, 3), (self.w, w, 3), (self.col, col, 4)):
            a = np.asarray(a, float)
            store.append(a.reshape(n, k) if a.size == n * k else np.broadcast_to(a, (n, k)))
        self.n += n

    def tris(self):
        return 2 * sum(len(q) for q in self.q)

    def arrays(self):
        cat = np.concatenate
        return (cat(self.v).astype(np.float32), cat(self.q).astype(np.int32), cat(self.uv).astype(np.float32), cat(self.mat),
                cat(self.piv).astype(np.float32), cat(self.w).astype(np.float32), cat(self.col).astype(np.float32))


def _wind_of(st, pts):
    """What the wind needs to know of each point of the stems `st` (pts: (N,P,3) or (N,P,S,3)): the base of the
    branch it belongs to, and (lever, phase, flutter): how far out on that branch it is, the branch's own
    rhythm, how loosely it hangs."""
    shape = pts.shape[:-1]
    ex = (slice(None),) + (None,) * (len(shape) - 1)
    piv = np.broadcast_to(st['piv'][ex], shape + (3,))
    lever = ((pts - piv) ** 2).sum(-1) / np.maximum(st['Lp'], 0.3)[ex]
    phase = np.broadcast_to((st['prim'] * 0.618 % 1.0)[ex], shape)        # one rhythm for all that sits on one branch
    return piv, np.stack([lever, phase, np.zeros(shape)], -1)


def _tubes(B, st, sides, scale, mat=0, segs=None, upper=0.0, dead=0.0, sel=None, flutter=0.0, rep=None, v0=0.0, scar=0.0, marks=None):
    """Round stems as tubes with `sides` sides and, with `segs`, only that many pieces along each. upper and dead
    go into the mesh for the bark material; rep and v0 fix how the bark picture wraps and where it starts."""
    pts, rad = st['pts'], st['rad']
    if sel is not None:
        pts, rad = pts[sel], rad[sel]
        st = {k: (v[sel] if k not in ('pts', 'rad') else v) for k, v in st.items()}
    N, P0 = rad.shape
    if N == 0:
        return
    idx = list(range(P0)) if segs is None or segs >= P0 - 1 else sorted(set(np.rint(np.linspace(0, P0 - 1, segs + 1)).astype(int).tolist()))
    pts, rad = pts[:, idx], rad[:, idx]
    P = len(idx)
    T, U, S = _frames(pts)
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = np.cos(th)[None, None, :, None] * U[:, :, None, :] + np.sin(th)[None, None, :, None] * S[:, :, None, :]
    v = pts[:, :, None, :] + ring * rad[:, :, None, None]
    i = np.arange(N * P * sides).reshape(N, P, sides)
    i2 = np.roll(i, -1, 2)
    quads = np.stack([i[:, :-1], i2[:, :-1], i2[:, 1:], i[:, 1:]], -1)
    arc = np.concatenate([np.zeros((N, 1)), np.cumsum(np.linalg.norm(np.diff(pts, axis=1), axis=2), 1)], 1) / scale + v0
    rep = np.maximum(1.0, np.rint(2 * np.pi * rad[:, 0] / scale)) if rep is None else np.full(N, float(rep))
    off = (st['ph'] * 7.0)[:, None, None] if 'ph' in st else 0.0
    u0 = np.arange(sides)[None, None, :] / sides * rep[:, None, None] + off
    u1 = (np.arange(sides)[None, None, :] + 1) / sides * rep[:, None, None] + off
    va, vb = arc[:, :-1, None], arc[:, 1:, None]
    tw = 0.11                                                           # the picture winds round a little as it climbs
    uv = np.stack([np.stack(np.broadcast_arrays(u0 + tw * va, va), -1), np.stack(np.broadcast_arrays(u1 + tw * va, va), -1),
                   np.stack(np.broadcast_arrays(u1 + tw * vb, vb), -1), np.stack(np.broadcast_arrays(u0 + tw * vb, vb), -1)], -2)
    if 'piv' in st:
        piv, w = _wind_of(st, v)
        w[..., 2] = flutter * np.linspace(0, 1, P)[None, :, None]
    else:
        piv, w = np.zeros(3), np.zeros(3)
    col = np.zeros(v.shape[:-1] + (4,))
    col[..., 0] = rad[:, :, None]
    col[..., 1] = upper if np.isscalar(upper) else np.asarray(upper)[:, idx, None]
    col[..., 2] = dead if np.isscalar(dead) else np.asarray(dead)[:, None, None]
    col[..., 3] = scar
    if marks is not None and len(marks[0]):                             # (where, how big): the scar under each limb
        d = np.linalg.norm(v.reshape(-1, 1, 3) - marks[0][None], axis=-1) / marks[1][None]
        col[..., 3] = np.maximum(col[..., 3], np.clip(1.7 - d, 0, 1).max(1).reshape(col.shape[:-1]))
    B.add(v, quads, uv, mat, piv, w, col)


def _height_map(set_name, size=1024):
    """The height picture of a bark set as an array (v from the bottom), or None without a library."""
    key = ('height', set_name)
    if key not in _cache:
        _cache[key] = None
        try:
            import bpy
            assets = _assets()
            img = assets.image(assets.info(set_name)['files']['disp'], 'Non-Color')
            w, h = img.size
            a = np.empty(w * h * 4, np.float32)
            img.pixels.foreach_get(a)
            a = a.reshape(h, w, 4)[..., 0]
            f = max(1, w // size)
            _cache[key] = a[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).mean((1, 3))
        except Exception as e:                                           # no library: the relief is left to the material
            print('trees: no height picture for %s (%s)' % (set_name, e))
    return _cache[key]


def _sample(img, u, v):
    h, w = img.shape
    x, y = (u % 1.0) * w - 0.5, (v % 1.0) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    a, b = img[y0 % h, x0 % w], img[y0 % h, (x0 + 1) % w]
    c, d = img[(y0 + 1) % h, x0 % w], img[(y0 + 1) % h, (x0 + 1) % w]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


def _trunk_line(trunk, zs, flare=0.0, hf=0.3):
    """The trunk at the heights zs (below 0 it goes straight down), with its girth and the swell at the foot."""
    pts, rad = trunk['pts'][0], trunk['rad'][0]
    z = pts[:, 2]
    d0 = (pts[1] - pts[0]) / max(pts[1, 2] - pts[0, 2], 1e-6)
    p = np.stack([np.interp(zs, z, pts[:, 0]), np.interp(zs, z, pts[:, 1]), zs], -1)
    p[zs < 0] = pts[0] + d0 * zs[zs < 0, None]
    r = np.interp(zs, z, rad) * (1 + flare * np.where(zs >= 0, np.exp(-np.maximum(zs, 0) / hf), 1 + (-zs) / 0.25))
    return p, r


def _foot(B, rng, sp, sk, o, zt, scale, rep, off, library):
    """The lowest metres of the trunk, fine enough to be seen from a metre away: the swell into the roots with its
    ridges, the bark's relief as real shape, and the roots that run out and into the ground."""
    trunk, bk = sk['levels'][0], sp['bark']
    r0 = float(trunk['rad'][0, 0])
    flare, hf = sk['flare'], 0.2 + 1.5 * r0
    zb = -min(0.35, 1.2 * r0 + 0.1)
    circ = 2 * np.pi * r0 * (1 + flare)
    S = int(np.clip(circ / 0.012, 20, 150))
    dz = float(np.clip(circ / S * 1.15, 0.006, 0.03))
    zs = np.arange(zb, zt + dz, dz)
    c, r = _trunk_line(trunk, zs)
    th = np.linspace(0, 2 * np.pi, S, endpoint=False)
    nl = int(rng.integers(sk['roots'][0], sk['roots'][1]))
    la = np.sort(rng.uniform(0, 2 * np.pi) + 2 * np.pi * np.arange(nl) / nl + rng.normal(0, 0.3, nl))
    amp, wide = rng.uniform(0.45, 1.0, nl), rng.uniform(0.22, 0.4, nl)
    d = (th[:, None] - la[None] + np.pi) % (2 * np.pi) - np.pi
    ridge = (amp[None] * np.exp(-(d / wide[None]) ** 2)).max(1)
    # the swell stands out more and more towards the ground, most on the ridges that run on as roots; under the
    # ground it goes on widening, so that a foot on a slope still has something to show
    G = np.where(zs >= 0, np.exp(-np.maximum(zs, 0) / hf), 1 + (-zs) / 0.08)
    rr = r[:, None] * (1 + flare * G[:, None] * (0.22 + 0.9 * ridge[None]))
    v = zs / scale
    u = th[None] / (2 * np.pi) * rep + 0.11 * v[:, None] + off
    hm = _height_map(bk['sets'][0]) if library else _painted_bark()[1][..., 0]
    if hm is not None:
        fade = 1 - _smooth(zt - 0.6, zt - 0.05, zs)
        relief = bk['relief'] * min(1.0, r0 / 0.1)
        if 'white' in bk:                                               # a birch is rough only where it is black: at the foot of a thick one
            fade = fade * (0.12 + 0.88 * (1 - _smooth(0.4, 1.6, zs)) * float(_smooth(0.07, 0.12, r0)))
        rr = rr + relief * (_sample(hm, u, np.broadcast_to(v[:, None], u.shape)) - 0.5) * 2.0 * fade[:, None]
    vert = c[:, None, :] + rr[..., None] * np.stack([np.cos(th), np.sin(th), np.zeros(S)], -1)[None]
    R = len(zs)
    i = np.arange(R * S).reshape(R, S)
    i2 = np.roll(i, -1, 1)
    quads = np.stack([i[:-1], i2[:-1], i2[1:], i[1:]], -1)
    ua, ub = u[:-1], u[1:]
    du = rep / S
    va, vb = np.broadcast_to(v[:-1, None], ua.shape), np.broadcast_to(v[1:, None], ub.shape)
    uv = np.stack([np.stack([ua, va], -1), np.stack([ua + du, va], -1), np.stack([ub + du, vb], -1), np.stack([ub, vb], -1)], -2)
    col = np.zeros((R, S, 4))
    col[..., 0] = rr
    col[..., 1] = (zs / o['H'])[:, None]
    col[..., 2] = 1 - o['health'] if o['health'] < 0.25 else 0.0
    B.add(vert, quads, uv, 0, np.zeros(3), np.zeros(3), col)
    # roots: each ridge of the swell runs on as a root that lies half in the ground, winds a little and sinks
    # It leaves the trunk as a low buttress whose back falls quickly and is under the ground within a hand or two:
    # a root that stays above the ground for longer reads as a fin stuck on the trunk.
    n, P = nl, 12
    t = np.linspace(0, 1, P)[None]
    L = r0 * rng.uniform(2.2, 5.0, n) * (0.6 + 0.8 * flare) + 0.15
    thick = r0 * (0.26 + 0.2 * amp) * (0.6 + 0.6 * flare)
    az = la[:, None] + rng.normal(0, 0.45, (n, 1)) * t ** 1.5 + rng.normal(0, 0.12, (n, 1)) * np.sin(6.0 * t + rng.uniform(0, 6.28, (n, 1)))
    out = 0.5 * r0 + t * L[:, None]
    rad = thick[:, None] * (1 - 0.8 * t ** 0.7)
    back = (r0 * (0.3 + 0.6 * amp) * (0.4 + 0.8 * flare))[:, None] * np.exp(-6.0 * t) + thick[:, None] * (0.2 - 1.6 * t * rng.uniform(0.8, 1.6, (n, 1)))
    pts = np.stack([out * np.cos(az), out * np.sin(az), back - rad], -1)
    _tubes(B, dict(pts=pts, rad=rad, ph=rng.random(n)), 10, scale, dead=(1 - o['health'] if o['health'] < 0.25 else 0.0), scar=1.0)


def _cards(B, F, rects, mat, tw):
    """The leaves or shoots as four-cornered pieces."""
    n = len(F['stem'])
    if not n:
        return
    p, ax, ay = F['p'], F['ax'], F['ay']
    v = np.stack([p - ax / 2, p + ax / 2, p + ax / 2 + ay, p - ax / 2 + ay], 1)
    quads = np.arange(n * 4).reshape(n, 4)
    r = np.array(rects)[F['cell']]
    uv = np.stack([r[:, [0, 1]], r[:, [2, 1]], r[:, [2, 3]], r[:, [0, 3]]], 1)
    st = {k: tw[k][F['stem']] for k in ('piv', 'Lp', 'ph', 'prim')}
    piv, w = _wind_of(st, v)
    w[..., 2] = np.array([0.35, 0.35, 1.0, 1.0])[None]
    col = np.stack([F['rand'], F['autumn'], F['brown'], np.ones(n)], -1)[:, None, :].repeat(4, 1)
    B.add(v, quads, uv, mat, piv, w, col)


def _boxes(lv, F, c):
    """For every stem of level c, the box of all that grows on it, in the stem's straight frame: from where to
    where along it (x0, x1), how far down and up (side), how far to either hand (top). The cards are cut to
    these, so that a card never stands out of the crown the near level has, nor falls short of it."""
    st = lv[c]
    n = len(st['L'])
    base, T, U, S = _chord(st)
    anc = _ancestors(lv, c)
    pts, own = [], []
    for i in range(c, len(lv)):
        p = lv[i]['pts']
        pts.append(p.reshape(-1, 3)), own.append(np.repeat(anc[i], p.shape[1]))
    a = anc[len(lv) - 1][F['stem']]
    for q in (F['p'] - F['ax'] / 2, F['p'] + F['ax'] / 2, F['p'] + F['ay'] - F['ax'] / 2, F['p'] + F['ay'] + F['ax'] / 2):
        pts.append(q), own.append(a)
    pts, own = np.concatenate(pts), np.concatenate(own)
    r = pts - base[own]
    out = []
    for A in (T, U, S):
        y = (r * A[own]).sum(1)
        lo, hi = np.full(n, np.inf), np.full(n, -np.inf)
        np.minimum.at(lo, own, y), np.maximum.at(hi, own, y)
        out.append((lo, np.maximum(hi, lo + 0.06)))
    return dict(x0=out[0][0], x1=out[0][1], side=out[1], top=out[2])


def _ribbons(B, rng, st, sel, cells, rects, mat, turn, box, colour=None, flutter=0.3, wide=1.0):
    """One flat card on each of the stems `sel`: the picture of a model stem of nearly the same length, stretched
    to the box (x0, x1, low, high) of this stem. cells: the pictures to choose from; turn: the angle about the
    stem at which the card lies (0 = level, to its sides)."""
    if not len(sel) or not cells:
        return
    L = st['L'][sel]
    Lc = np.array([c['rect'][4] for c in cells])
    pick = np.abs(np.log(L[:, None] / Lc[None]) + rng.normal(0, 0.12, (len(sel), len(cells)))).argmin(1)
    rect = np.array([c['rect'] for c in cells])[pick]
    x0, x1, lo, hi = (b[sel] for b in box)
    mid, half = (lo + hi) / 2, (hi - lo) / 2 * wide                     # a little wider: what two flat cards lose of a round crown
    base, T, U, S = _chord(st, sel)
    side = np.cos(turn)[:, None] * S + np.sin(turn)[:, None] * U
    a, b = base + T * x0[:, None], base + T * x1[:, None]
    low, high = side * (mid - half)[:, None], side * (mid + half)[:, None]
    v = np.stack([np.stack([a + low, a + high], 1), np.stack([b + low, b + high], 1)], 1)             # (N, along, across, 3)
    idx = np.arange(len(sel) * 4).reshape(len(sel), 2, 2)
    quads = np.stack([idx[:, 0, 0], idx[:, 1, 0], idx[:, 1, 1], idx[:, 0, 1]], -1)
    # of the model's picture only the part that is painted goes on the card
    r = np.array(rects)[[cells[q]['n'] for q in pick]]
    fu = (rect[:, 5:7] - rect[:, 0:1]) / (rect[:, 1:2] - rect[:, 0:1])
    fv = (rect[:, 7:9] - rect[:, 2:3]) / (rect[:, 3:4] - rect[:, 2:3])
    u = r[:, 0:1] + (r[:, 2:3] - r[:, 0:1]) * fu
    w_ = r[:, 1:2] + (r[:, 3:4] - r[:, 1:2]) * fv
    uv = np.stack([np.stack([u[:, 0], w_[:, 0]], -1), np.stack([u[:, 1], w_[:, 0]], -1), np.stack([u[:, 1], w_[:, 1]], -1), np.stack([u[:, 0], w_[:, 1]], -1)], 1)
    sub = {k_: st[k_][sel] for k_ in ('piv', 'Lp', 'ph', 'prim')}
    piv, w = _wind_of(sub, v)
    w[..., 2] = flutter * np.array([0.0, 1.0])[None, :, None]
    col = np.ones((len(sel), 2, 2, 4))
    if colour is not None:
        col[..., :3] = colour[sel][:, None, None, :]
    B.add(v, quads, uv, mat, piv, w, col)


def _stem_colour(lv, F, c):
    """For the cards of level c: the random number, the turning and the browning of the foliage on each stem,
    and how much of the foliage it had is still on it."""
    n = len(lv[c]['L'])
    up = _ancestors(lv, c)[len(lv) - 1]
    anc = up[F['stem']]
    cnt = np.bincount(anc, minlength=n).astype(float)
    had = np.bincount(up, weights=F['had'], minlength=n)
    col = np.zeros((n, 3))
    col[:, 0] = lv[c]['ph']
    for q, key in ((1, 'autumn'), (2, 'brown')):
        col[:, q] = np.bincount(anc, weights=F[key], minlength=n) / np.maximum(cnt, 1)
    return col, cnt / np.maximum(had, 1.0)


def _build(name, o, seed, wet, library=False):
    """The three meshes of one tree as arrays, and its measures."""
    sp = SPECIES[name]
    rng = np.random.default_rng([int(seed), 5])
    sk = _snap(rng, o, sp['grow'](rng, o))
    F = _foliage(rng, sp, sk, o)
    lv = sk['levels']
    last = len(lv) - 1
    sheet, meta = _atlas_arrays(name, library)
    rects = meta['rects']
    bk = sp['bark']
    scale = bk['scale']
    H = o['H']
    dead_all = 1.0 - o['health'] if o['health'] < 0.25 else 0.0
    out = []
    ztop = float(lv[0]['pts'][0, -1, 2])
    zt = float(min(2.4, 0.45 * ztop))

    def dead_of(st):
        return np.where(st['alive'], dead_all, 1.0)

    r0 = float(lv[0]['rad'][0, 0])
    rep, off = max(1.0, round(2 * np.pi * r0 / scale)), float(o['neighbour'])

    def trunk_tube(B, zs, sides, flare, marks=None):
        p, r = _trunk_line(lv[0], zs, flare, 0.22 + 1.3 * r0)
        up = zs / H
        if r[-1] > 0.02:                                                # a broken top ends in a splinter, not in a hole
            p, r, up = np.vstack([p, p[-1] + [0.4 * r[-1], 0.2 * r[-1], 0.1 + 1.5 * r[-1]]]), np.append(r, 0.004), np.append(up, up[-1])
        _tubes(B, dict(pts=p[None], rad=r[None], ph=np.array([off / 7.0])), sides, scale, upper=up[None], dead=dead_all, rep=rep, v0=zs[0] / scale,
               marks=marks)

    # ---- near: real branches down to the twigs, every leaf or shoot a piece of its own
    B = _Parts()
    _foot(B, rng, sp, sk, o, zt, scale, rep, off, library)
    l1 = lv[1]
    way = l1['pts'][:, 1] - l1['pts'][:, 0]
    way = way / (np.linalg.norm(way[:, :2], axis=1, keepdims=True) + 1e-9) * [1.0, 1.0, 0.0]
    girth = np.interp(l1['pts'][:, 0, 2], lv[0]['pts'][0, :, 2], lv[0]['rad'][0])
    marks = (l1['pts'][:, 0] + way * girth[:, None] - _Z * 1.6 * l1['rad'][:, :1], np.maximum(2.6 * l1['rad'][:, 0], 0.03))
    trunk_tube(B, np.unique(np.concatenate([np.arange(zt - 0.04, ztop, min(0.4, max(0.1, 2.5 * r0))), [ztop]])), int(np.clip(2 * np.pi * r0 / 0.045, 8, 28)), 0.0,
               marks)
    for i in range(1, last + 1):
        st = lv[i]
        sides = sk['tubes'][i - 1] if i - 1 < len(sk['tubes']) else 3
        sel = np.flatnonzero(~st['alive']) if i == last and not sk['twig_tubes'] else np.arange(len(st['L']))
        segs = None
        if i == last:
            # the twigs are the bulk of the near mesh: they get as many pieces along as the budget leaves, and when
            # one piece each is still too much only the longest are tubes (a cut-out shows its own piece of twig)
            # Heavy limbs can already exceed 40% of the budget before any twig is built.
            # Keep the season of the original branch when thinning near cards for cost.
            room = BUDGET[0] - B.tris()
            most = min(int(0.3 * BUDGET[0]), max(0, room // 2))
            near = F
            if len(F['stem']) > most:
                keep = np.sort(np.argsort(F['rand'])[:most])
                near = {k: v[keep] for k, v in F.items() if k not in ('share', 'had')}
            room -= 2 * len(near['stem'])
            segs = int(np.clip(room // max(1, 2 * sides * len(sel)), 1, sk.get('twig_segs', 3)))
            if 2 * sides * len(sel) > room:
                sel = sel[np.sort(np.argsort(-st['L'][sel])[:max(0, room // (2 * sides))])]
        _tubes(B, st, sides, scale, sel=sel, segs=segs, upper=1.0, dead=dead_of(st)[sel], flutter=0.5 if i == last else 0.0)
    _cards(B, near, rects[:meta['sprites']], 1, lv[last])
    out.append(B.arrays())

    boxes = {}

    def cards(B, c, tag, both, flutter, count=None):
        """Level c as cards: every stem (or the `count` longest) with what grows on it is one picture, seen from
        its side and (for the first `both` of them, the longest) also from above."""
        col, full = _stem_colour(lv, F, c)
        if c not in boxes:
            boxes[c] = _boxes(lv, F, c)
        st = lv[c]
        order = np.argsort(-st['L'])[:count]
        full = np.where(st['alive'], full, 0.0)
        # a young tree carries less on each stem than the full-grown model the pictures were made of: it takes the
        # thin picture, and its cards are narrower (measured on birches of 3 m and 7 m: far level 2.5 times the near's area)
        fo, i = sp['foliage'], 0 if tag == 'l1' else 1
        full = full * _lerp(fo.get('young', 1.0), 1.0, _smooth(6.0, 14.0, o['H']))
        wide = fo.get('swell', (1.0, 1.0))[i] * _lerp(fo.get('young_wide', (1.0, 1.0))[i], 1.0, _smooth(3.0 + 0.5 * (1 - i), 12.0 - 5.0 * (1 - i), o['H']))
        for share, lo, hi in ((1.0, 0.7, 9.0), (0.45, 0.2, 0.7), (0.0, -1.0, 0.2)):
            for plane, turn, part in (('side', np.pi / 2, order), ('top', 0.0, order[:both])):
                sel = part[(full[part] > lo) & (full[part] <= hi)]
                cells = [q for q in meta[tag] if q['share'] == share and q['plane'] == plane]
                _ribbons(B, rng, st, sel, cells, rects, 1, turn + rng.normal(0, 0.12, len(sel)), (boxes[c]['x0'], boxes[c]['x1']) + boxes[c][plane],
                         colour=col, flutter=flutter, wide=wide)

    # ---- middle: branches are cards of sprays, two to a branch, crossed
    def middle(c, tag, must):
        B = _Parts()
        zs = np.unique(np.concatenate([[-0.3, 0.0, 0.25, 0.7, 1.4], np.arange(2.2, ztop, max(0.9, H / 22)), [ztop]]))
        trunk_tube(B, zs[zs <= ztop], 10, sk['flare'] * 0.55)
        for i in range(1, c):
            _tubes(B, lv[i], (5, 4, 3, 3)[min(i - 1, 3)], scale, segs=4 if i == 1 else 2, upper=1.0, dead=dead_of(lv[i]))
        st, sides, segs = lv[c], (5, 4, 3, 3)[min(c - 1, 3)], 4 if c == 1 else 2
        plan = _fit(len(st['L']), BUDGET[1] - B.tris(), 2 * sides * segs, must)
        if plan is None:
            return None
        both, tubes = plan
        if tubes:
            sel = np.sort(np.argsort(-st['L'])[:tubes])
            _tubes(B, st, sides, scale, sel=sel, segs=segs, upper=1.0, dead=dead_of(st)[sel])
        cards(B, c, tag, both, 0.3)
        return B

    # a tree with more branches than the budget has cards for shows its boughs as cards already here
    B = middle(meta['c1'], 'l1', False) or middle(meta['c2'], 'l2', True)
    out.append(B.arrays())

    # ---- far: whole boughs are cards; the long ones crossed, the rest single
    B = _Parts()
    zs = np.unique(np.concatenate([[-0.3, 0.0, 0.5], np.linspace(1.5, ztop, 6)]))
    zs = zs[zs <= ztop]
    trunk_tube(B, zs, 6, sk['flare'] * 0.55)
    c2 = meta['c2']
    for i in range(1, c2):
        st = lv[i]
        _tubes(B, st, 3, scale, segs=2, upper=1.0, dead=dead_of(st))
    n2 = len(lv[c2]['L'])
    room = BUDGET[2] - B.tris()
    count = int(min(n2, room // 2))
    cards(B, c2, 'l2', int(np.clip((room - 2 * count) // 2, 0, count)), 0.15, count)
    out.append(B.arrays())
    v0 = out[0][0]
    size = (float(v0[:, 0].max() - v0[:, 0].min()), float(v0[:, 1].max() - v0[:, 1].min()), float(v0[:, 2].max()))
    return out, size


# ---------------------------------------------------------------- Blender: pictures, materials, objects
def _assets():
    """The kit's library module, found beside this folder."""
    if 'assets' not in sys.modules:
        kit = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if kit not in sys.path:
            sys.path.append(kit)
    import assets
    return assets


def _image(name, arr, colorspace='sRGB'):
    """A picture made here, kept inside the file (packed), found again by name."""
    import bpy
    img = bpy.data.images.get(name)
    if img is None:
        h, w = arr.shape[:2]
        img = bpy.data.images.new(name, w, h, alpha=True)
        img.colorspace_settings.name = colorspace
        img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).ravel())
        img.alpha_mode = 'STRAIGHT'
        img.pack()
    return img


class _Nodes:
    """Short ways to make shader nodes."""

    def __init__(self, nt):
        self.nt, self.x = nt, -2400

    def new(self, kind, **props):
        n = self.nt.nodes.new(kind)
        self.x += 40
        n.location = (self.x, (len(self.nt.nodes) % 9) * -160)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if hasattr(v, 'is_linked') or hasattr(v, 'links'):
            self.nt.links.new(v, sock)
        elif isinstance(v, (tuple, list, np.ndarray)):
            v = tuple(float(q) for q in v)
            sock.default_value = v + (1.0,) * (len(sock.default_value) - len(v)) if len(sock.default_value) > len(v) else v[:len(sock.default_value)]
        elif hasattr(sock.default_value, '__len__'):
            sock.default_value = (float(v),) * 3 + (1.0,) * (len(sock.default_value) - 3)
        else:
            sock.default_value = float(v)

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        self.put(n.inputs[0], fac), self.put(n.inputs[6], a), self.put(n.inputs[7], b)
        return n.outputs[2]

    def step(self, a, b, x):
        n = self.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        self.put(n.inputs['Value'], x), self.put(n.inputs['From Min'], a), self.put(n.inputs['From Max'], b)
        return n.outputs[0]

    def noise(self, vec, scale, detail=2.0, rough=0.5, colour=False):
        n = self.new('ShaderNodeTexNoise', noise_dimensions='3D')
        self.put(n.inputs['Vector'], vec), self.put(n.inputs['Scale'], scale), self.put(n.inputs['Detail'], detail), self.put(n.inputs['Roughness'], rough)
        return n.outputs[1 if colour else 0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n

    def hsv(self, col, hue=0.5, sat=1.0, val=1.0):
        n = self.new('ShaderNodeHueSaturation')
        self.put(n.inputs['Hue'], hue), self.put(n.inputs['Saturation'], sat), self.put(n.inputs['Value'], val), self.put(n.inputs['Color'], col)
        return n.outputs[0]


def _painted_bark():
    """A bark picture and its height painted here, for a tree that takes nothing from the library: plates between
    furrows that run up the stem and join, finer cracks across the plates, every plate of its own tone."""
    key = ('painted_bark',)
    if key not in _cache:
        rng = np.random.default_rng(4)
        n = 1024

        def noise(f, long):                      # smooth noise that repeats: f cells across, f / long cells up
            g = rng.uniform(-1, 1, (max(2, f // long), f)).astype(np.float32)
            g = np.concatenate([g, g[:1]], 0)
            g = np.concatenate([g, g[:, :1]], 1)
            y, x = np.linspace(0, g.shape[0] - 1, n, endpoint=False), np.linspace(0, g.shape[1] - 1, n, endpoint=False)
            yi, xi = y.astype(int), x.astype(int)
            fy, fx = (y - yi)[:, None], (x - xi)[None]
            fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
            return g[yi][:, xi] * (1 - fy) * (1 - fx) + g[yi][:, xi + 1] * (1 - fy) * fx + g[yi + 1][:, xi] * fy * (1 - fx) + g[yi + 1][:, xi + 1] * fy * fx

        big = noise(8, 4) + 0.6 * noise(16, 4) + 0.35 * noise(32, 4)
        fine = noise(64, 3) + 0.6 * noise(128, 3)
        # a furrow or a crack is where the noise crosses zero: thin dark lines that wander and join, plates between
        furrow = np.clip(np.abs(big) / (0.2 * np.abs(big).max()), 0, 1) ** 0.7
        crack = np.clip(np.abs(fine) / (0.1 * np.abs(fine).max()), 0, 1)
        tone = 0.5 + 0.5 * noise(12, 2)
        h = np.clip(furrow * (0.72 + 0.28 * crack), 0, 1).astype(np.float32)
        col = _srgb((0.05, 0.036, 0.028))[None, None] * (1 - h[..., None]) + _srgb((0.22, 0.17, 0.13))[None, None] * h[..., None]
        col = np.clip(col * (0.78 + 0.4 * tone[..., None]), 0, 1).astype(np.float32)
        rgba = np.concatenate([col, np.ones((n, n, 1), np.float32)], -1)
        hh = np.concatenate([np.repeat(h[..., None], 3, -1), np.ones((n, n, 1), np.float32)], -1)
        _cache[key] = (rgba, hh)
    return _cache[key]


def _key(*args):
    # Name-based reuse must include every input, with the same precision used by the build.
    return hashlib.sha1(repr(args).encode()).hexdigest()[:16]


def _bark_material(name, wet, moss, wet_side, library):
    """The bark of a species: the photographed set on the stems' own coordinates, twigs in their own colour, moss
    low on the damp side, lichen, grey wood where a tree is dead, darker and shinier when wet. The Principled
    node is the only surface shader, so later treatments of the kit find it."""
    import bpy
    bk = SPECIES[name]['bark']
    mname = '%sbark_%s_%s' % (PREFIX, name, _key(wet, moss, wet_side, library))
    mat = bpy.data.materials.get(mname)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = _Nodes(nt)
    out = N.new('ShaderNodeOutputMaterial')
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    tc = N.new('ShaderNodeTexCoord')
    geo = N.new('ShaderNodeNewGeometry')
    at = N.new('ShaderNodeAttribute', attribute_name='flora')
    sep = N.new('ShaderNodeSeparateColor')
    nt.links.new(at.outputs['Color'], sep.inputs[0])
    girth, upper, dead = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    files = None
    if library:
        try:
            assets = _assets()
            for s in bk['sets']:
                if files is None and assets.find('pbr', s):
                    files = {k: assets.image(v, 'sRGB' if k == 'color' else 'Non-Color')
                             for k, v in assets.info(s)['files'].items() if k in ('color', 'rough', 'disp')}
        except Exception as e:
            print('trees: bark without the library (%s)' % e)
        for img in (files or {}).values():
            if not img.packed_file:
                img.pack()
    if files is None:
        rgba, hh = _painted_bark()
        files = dict(color=_image(PREFIX + 'bark_painted', rgba), disp=_image(PREFIX + 'bark_painted_height', hh, 'Non-Color'))

    def tex(key):
        if key not in files:
            return None
        n = N.new('ShaderNodeTexImage')
        n.image = files[key]
        nt.links.new(tc.outputs['UV'], n.inputs['Vector'])
        return n.outputs['Color']
    colour, rough, height = tex('color'), tex('rough'), tex('disp')
    obj = tc.outputs['Object']
    slow = N.noise(obj, 0.9, 2.0)
    one = N.new('ShaderNodeObjectInfo')                                 # every tree, also every instance, has its own tone
    tone = N.math('MULTIPLY_ADD', one.outputs['Random'], 0.44, 0.78)
    c = N.hsv(colour, hue=N.math('MULTIPLY_ADD', one.outputs['Random'], 0.03, 0.485), sat=bk['sat'],
              val=N.math('MULTIPLY', N.math('MULTIPLY_ADD', slow, 0.5 * bk['value'], 0.75 * bk['value']), tone))
    c = N.mix(1.0, c, bk['tint'], 'MULTIPLY')
    c = N.mix(1.0, c, N.mix(N.step(0.15, 0.6, height), (0.5, 0.5, 0.5), (1.0, 1.0, 1.0)), 'MULTIPLY')        # darker in the furrows
    bump_h = height
    relief = bk['relief']
    r = N.math('MULTIPLY', rough, bk['rough']) if rough is not None else 0.85
    if 'upper' in bk:                                                   # a pine is orange and thin-skinned above
        fu = N.step(bk['upper_at'][0], bk['upper_at'][1], N.math('ADD', upper, N.math('MULTIPLY_ADD', slow, 0.2, -0.1)))
        fu = N.math('MULTIPLY', fu, N.step(0.012, 0.03, girth))
        warm = N.mix(1.0, N.hsv(colour, sat=1.25, val=1.5), (1.0, 0.62, 0.36), 'MULTIPLY')
        c = N.mix(fu, c, N.mix(0.5, warm, bk['upper']))
        bump_h = N.math('MULTIPLY', height, N.math('MULTIPLY_ADD', fu, -0.75, 1.0))
    if 'white' in bk:                                                   # a birch: white with dark dashes, black at the foot and under each branch
        uvs = N.vmath('MULTIPLY', tc.outputs['UV'], (5.0, 70.0, 1.0)).outputs[0]
        dash = N.step(0.60, 0.68, N.noise(uvs, 1.0, 2.0, 0.6))
        patch = N.noise(obj, 3.0, 3.0, 0.6)
        band = N.noise(N.vmath('MULTIPLY', tc.outputs['UV'], (1.3, 34.0, 1.0)).outputs[0], 1.0, 3.0, 0.6)       # where the skin peels in rings
        wcol = N.mix(N.step(0.35, 0.75, patch), bk['white'], (0.50, 0.46, 0.41))
        wcol = N.mix(1.0, wcol, N.mix(N.step(0.3, 0.8, band), (0.80, 0.78, 0.76), (1.05, 1.05, 1.05)), 'MULTIPLY')
        wcol = N.mix(N.math('MULTIPLY', dash, 0.9), wcol, (0.035, 0.03, 0.028))
        sz = N.new('ShaderNodeSeparateXYZ')
        nt.links.new(obj, sz.inputs[0])
        # the black, cracked bark: all of it at the foot of a thick tree; higher up it only fills the furrows, fewer and fewer
        rise = N.math('DIVIDE', sz.outputs[2], N.math('MULTIPLY_ADD', girth, 11.0, 0.4))
        rise = N.math('DIVIDE', rise, N.math('MULTIPLY_ADD', one.outputs['Random'], 1.3, 0.35))
        deep = N.math('ADD', N.math('MULTIPLY', N.math('SUBTRACT', 1.0, height), 0.6), N.math('MULTIPLY', patch, 0.3))
        tongue = N.noise(N.vmath('MULTIPLY', obj, (7.0, 7.0, 0.9)).outputs[0], 1.0, 3.0, 0.6)        # it climbs higher in some places than in others
        foot = N.step(-0.12, 0.12, N.math('SUBTRACT', N.math('MULTIPLY_ADD', tongue, 1.8, deep), N.math('MULTIPLY_ADD', rise, 1.5, 0.65)))
        # above the black foot the bark still splits: dark cracks shaped like lenses, fewer and fewer up the trunk,
        # or the foot ends like a sock
        crack = N.step(0.60, 0.68, N.noise(N.vmath('MULTIPLY', obj, (11.0, 11.0, 1.4)).outputs[0], 1.0, 2.0, 0.6))
        foot = N.math('MAXIMUM', foot, N.math('MULTIPLY', crack, N.math('SUBTRACT', 1.0, N.step(0.3, 2.4, rise))))
        thick = N.step(0.07, 0.12, girth)
        black = N.math('MAXIMUM', N.math('MULTIPLY', foot, thick), N.step(0.25, 0.7, at.outputs['Alpha']))
        fw = N.math('MULTIPLY', N.step(bk['twig_at'] * 0.8, bk['twig_at'] * 1.6, girth), N.math('SUBTRACT', 1.0, black))
        c = N.mix(fw, c, wcol)
        bump_h = N.mix(fw, bump_h, N.math('MULTIPLY_ADD', dash, -0.08, N.math('MULTIPLY', band, 0.05)))
        r = N.math('MULTIPLY_ADD', fw, -0.25, r)
    ft = N.math('SUBTRACT', 1.0, N.step(bk['twig_at'] * 0.6, bk['twig_at'] * 1.5, girth))
    c = N.mix(ft, c, bk['twig'])
    # lichen: pale crusts with ragged edges, more of them on old and dead wood
    crust = N.math('MULTIPLY', N.step(0.60, 0.63, N.noise(obj, 17.0, 6.0, 0.75)), N.step(0.45, 0.65, N.noise(obj, 2.3, 3.0)))
    crust = N.math('MULTIPLY', crust, N.math('MULTIPLY_ADD', dead, 0.5, bk['lichen']), clamp=True)
    c = N.mix(N.math('MULTIPLY', crust, N.step(0.01, 0.03, girth)), c, N.mix(N.noise(obj, 40.0, 2.0), (0.30, 0.34, 0.27), (0.50, 0.53, 0.44)))
    # dead wood: the bark is gone in places, grey wood with long streaks
    grain = N.noise(N.vmath('MULTIPLY', obj, (9.0, 9.0, 0.7)).outputs[0], 1.0, 3.0)
    wood = N.mix(grain, (0.09, 0.085, 0.078), (0.26, 0.25, 0.23))
    # only thick wood bleaches: a thin dead twig stays dark, or it shows as a white line against the trunk behind it
    wood = N.mix(1.0, wood, N.mix(N.step(0.008, 0.05, girth), (0.45, 0.45, 0.45), (1.0, 1.0, 1.0)), 'MULTIPLY')
    # the bark comes off in long patches and stays on between them: a dead trunk is not one pale pole
    peel = N.noise(N.vmath('MULTIPLY', obj, (1.0, 1.0, 0.4)).outputs[0], 2.2, 3.0)
    fd = N.math('MULTIPLY', dead, N.step(0.44, 0.58, peel))
    c = N.mix(fd, c, wood)
    bump_h = N.mix(fd, bump_h, N.math('MULTIPLY', grain, 0.3))
    # rain splashes soil on the lowest hand-widths, and the roots are the colour of the ground they lie in
    sx = N.new('ShaderNodeSeparateXYZ')
    nt.links.new(obj, sx.inputs[0])
    splash = N.math('MULTIPLY', N.math('SUBTRACT', 1.0, N.step(0.0, 0.35, sx.outputs[2])), N.math('MULTIPLY_ADD', N.noise(obj, 9.0, 4.0, 0.7), 0.9, 0.25), clamp=True)
    c = N.mix(splash, c, N.mix(1.0, c, (0.50, 0.42, 0.33), 'MULTIPLY'))
    # moss: low on the damp side, thickest on the swell of the roots
    if moss > 0:
        low = N.math('SUBTRACT', 1.0, N.step(0.05, 1.3 + 1.2 * moss, sx.outputs[2]))
        nrm = N.new('ShaderNodeVectorTransform', vector_type='NORMAL', convert_from='WORLD', convert_to='OBJECT')
        nt.links.new(geo.outputs['Normal'], nrm.inputs[0])
        a = math.radians(wet_side)
        facing = N.vmath('DOT_PRODUCT', nrm.outputs[0], (math.cos(a), math.sin(a), 0.35)).outputs['Value']
        sn = N.new('ShaderNodeSeparateXYZ')
        nt.links.new(nrm.outputs[0], sn.inputs[0])
        m = N.math('MULTIPLY', low, N.math('ADD', N.math('MULTIPLY_ADD', facing, 0.4, 0.5), N.math('MULTIPLY', sn.outputs[2], 0.2)))
        m = N.math('ADD', m, N.math('MULTIPLY_ADD', N.noise(obj, 4.0, 6.0, 0.75), 1.5, -0.8))
        m = N.math('ADD', m, N.math('MULTIPLY_ADD', N.noise(obj, 1.1, 3.0, 0.6), 1.2, -0.6))        # in patches, not as a band with a straight edge
        fm = N.math('MULTIPLY', N.step(0.62 - 0.4 * moss, 0.8 - 0.4 * moss, m), N.step(0.02, 0.05, girth))
        if 'white' not in bk:                                           # the mesh marks the roots (and a birch's scars) in the alpha
            fm = N.math('MULTIPLY', fm, N.math('MULTIPLY_ADD', at.outputs['Alpha'], -0.6, 1.0))
        fine = N.noise(obj, 60.0, 3.0, 0.7)
        mcol = N.mix(N.noise(obj, 14.0, 2.0), (0.035, 0.065, 0.012), (0.11, 0.15, 0.025))
        c = N.mix(fm, c, N.mix(1.0, mcol, N.mix(fine, (0.6, 0.6, 0.6), (1.2, 1.2, 1.2)), 'MULTIPLY'))
        bump_h = N.mix(fm, bump_h, N.math('MULTIPLY_ADD', fine, 0.5, 0.4))
        r = N.mix(fm, r, 0.9)
    if wet > 0:
        run = N.noise(N.vmath('MULTIPLY', obj, (3.0, 3.0, 0.25)).outputs[0], 1.0, 2.0)                    # water runs down in streaks
        wn = N.new('ShaderNodeVectorTransform', vector_type='NORMAL', convert_from='WORLD', convert_to='OBJECT')
        nt.links.new(geo.outputs['Normal'], wn.inputs[0])
        aw = math.radians(wet_side)
        side = N.math('MULTIPLY_ADD', N.vmath('DOT_PRODUCT', wn.outputs[0], (math.cos(aw), math.sin(aw), 0.0)).outputs['Value'], 0.3, 0.7)
        # darkest where the water runs: in streaks, in the furrows, and on the side the rain comes from
        fwet = N.math('MULTIPLY', N.math('MULTIPLY', wet, side), N.math('MULTIPLY_ADD', run, 0.6, 0.6), clamp=True)
        c = N.mix(fwet, c, N.mix(1.0, c, (0.5, 0.48, 0.47), 'MULTIPLY'))
        r = N.math('MULTIPLY', r, N.math('MULTIPLY_ADD', fwet, -0.6, 1.0))
    nt.links.new(c, bsdf.inputs['Base Color'])
    N.put(bsdf.inputs['Roughness'], r)
    bp = N.new('ShaderNodeBump')
    N.put(bp.inputs['Strength'], 1.0), N.put(bp.inputs['Distance'], relief * 1.2), N.put(bp.inputs['Height'], bump_h)
    nt.links.new(bp.outputs[0], bsdf.inputs['Normal'])
    mat['flora_wet'] = wet
    if wet > 0:                                     # the mark by which wet.wetten leaves a wet material as it is
        mat['wet'] = 'its own'
    return mat


def _leaf_material(name, wet, library):
    """The foliage of a species: the painted cut-outs, each leaf (and each tree) a little different in colour,
    turned or brown by what the mesh says of it, and light passing through."""
    import bpy
    fo = SPECIES[name]['foliage']
    mname = '%sleaf_%s_%s' % (PREFIX, name, _key(wet, library))
    mat = bpy.data.materials.get(mname)
    if mat is not None:
        return mat
    sheet, meta = _atlas_arrays(name, library)
    img = _image(PREFIX + 'cutouts_' + name + ('_photo' if library else '_paint'), sheet)
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = _Nodes(nt)
    out = N.new('ShaderNodeOutputMaterial')
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    tc = N.new('ShaderNodeTexCoord')
    tx = N.new('ShaderNodeTexImage')
    tx.image = img
    tx.extension = 'CLIP'
    nt.links.new(tc.outputs['UV'], tx.inputs['Vector'])
    at = N.new('ShaderNodeAttribute', attribute_name='flora')
    sep = N.new('ShaderNodeSeparateColor')
    nt.links.new(at.outputs['Color'], sep.inputs[0])
    rnd, autumn, brown = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    oi = N.new('ShaderNodeObjectInfo')
    hue = N.math('ADD', N.math('MULTIPLY_ADD', rnd, 0.05, 0.475), N.math('MULTIPLY_ADD', oi.outputs['Random'], 0.04, -0.02))
    val = N.math('MULTIPLY', N.math('MULTIPLY_ADD', rnd, 0.35, 0.82), N.math('MULTIPLY_ADD', oi.outputs['Random'], 0.24, 0.88))
    c = N.hsv(tx.outputs['Color'], hue=hue, sat=N.math('MULTIPLY_ADD', oi.outputs['Random'], 0.2, 0.9), val=val)
    bw = N.new('ShaderNodeRGBToBW')
    nt.links.new(tx.outputs['Color'], bw.inputs[0])
    lum = N.math('MULTIPLY', bw.outputs[0], 1.0 / max(1e-3, float(np.dot(_mean_colour(fo), (0.2126, 0.7152, 0.0722)))))
    shade = N.mix(1.0, (1.0, 1.0, 1.0), lum, 'MULTIPLY')                 # the cut-out's own light and dark, about 1
    au = fo['autumn']
    turned = N.mix(1.0, N.mix(N.math('MULTIPLY_ADD', rnd, 0.8, 0.1), au, (au[0] * 0.8, au[1] * 0.5, au[2])), shade, 'MULTIPLY')
    c = N.mix(autumn, c, turned)
    c = N.mix(brown, c, N.mix(1.0, fo['brown'], shade, 'MULTIPLY'))
    nt.links.new(c, bsdf.inputs['Base Color'])
    # a wet leaf glints. A wet spray of needles only gains a dull sheen and goes darker: its needles point every
    # way, the flat card that carries them does not, and with a leaf's gloss the whole card would flash white
    needles = fo['kind'] != 'sprig'
    if wet > 0:
        c = N.mix(1.0, c, (1.0 - (0.22 if needles else 0.1) * wet,) * 3, 'MULTIPLY')
        nt.links.new(c, bsdf.inputs['Base Color'])
    N.put(bsdf.inputs['Roughness'], 0.6 - (0.1 if needles else 0.3) * wet)
    N.put(bsdf.inputs['Specular IOR Level'], fo.get('gloss', 0.5) + (0.08 if needles else 0.3) * wet)
    tr = N.new('ShaderNodeBsdfTranslucent')
    nt.links.new(N.mix(1.0, c, (1.5, 1.7, 0.8), 'MULTIPLY'), tr.inputs['Color'])
    mx = N.new('ShaderNodeMixShader')
    N.put(mx.inputs[0], N.math('MULTIPLY', fo['through'], N.math('MULTIPLY_ADD', brown, -0.6, 1.0)))
    nt.links.new(bsdf.outputs[0], mx.inputs[1]), nt.links.new(tr.outputs[0], mx.inputs[2])
    clear = N.new('ShaderNodeBsdfTransparent')
    cut = N.new('ShaderNodeMixShader')
    nt.links.new(tx.outputs['Alpha'], cut.inputs[0]), nt.links.new(clear.outputs[0], cut.inputs[1]), nt.links.new(mx.outputs[0], cut.inputs[2])
    nt.links.new(cut.outputs[0], out.inputs['Surface'])
    mat['flora_wet'] = wet
    if wet > 0:                                     # the mark by which wet.wetten leaves a wet material as it is
        mat['wet'] = 'its own'
    return mat


def toward(xy, line):
    """The turn in degrees about Z that points +X of a tree at the nearest point of a line of (x, y) points. A tree
    made with light_from=0 has its lit side on +X: give this as turn_deg and the trees along a road or a clearing
    face it, with their low branches and their lean on that side."""
    q, pts = np.asarray(xy, float)[:2], np.asarray(line, float)[:, :2]
    a, b = pts[:-1], pts[1:]
    ab = b - a
    t = np.clip(((q - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0.0, 1.0)
    near = a + ab * t[:, None]
    d = near[np.argmin(((near - q) ** 2).sum(1))] - q
    return float(np.degrees(np.arctan2(d[1], d[0])))


def _mean_colour(fo):
    return np.array(fo['col'] if fo['kind'] == 'sprig' else [(a + b) / 2 for a, b in zip(*fo['col'])])


def _mesh(name, arrays, mats):
    import bpy
    v, q, uv, mi, piv, w, col = arrays
    me = bpy.data.meshes.new(name)
    n, m = len(v), len(q)
    me.vertices.add(n)
    me.loops.add(m * 4)
    me.polygons.add(m)
    me.vertices.foreach_set('co', v.ravel())
    me.loops.foreach_set('vertex_index', q.ravel())
    me.polygons.foreach_set('loop_start', np.arange(0, m * 4, 4, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(m, 4, np.int32))
    me.polygons.foreach_set('material_index', mi)
    me.polygons.foreach_set('use_smooth', np.ones(m, bool))
    me.uv_layers.new(name='UVMap').uv.foreach_set('vector', uv.ravel())
    me.attributes.new('flora', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', col.ravel())
    me.attributes.new('wind_pivot', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', piv.ravel())
    me.attributes.new('wind', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', w.ravel())
    for mt in mats:
        me.materials.append(mt)
    me.update(calc_edges=True)
    return me


def _see_through(scene, least=32):
    """A ray that looks through a crown passes many cut-outs; Cycles stops at 8 by default and paints the rest
    black. Raise the scene's limit (never lower it) to the smallest number that keeps the picture: a review found
    32 and 64 the same at 1920 wide (0.05 % of pixels differ) for a fifth less time; with 16 broadleaf crowns darken."""
    try:
        if scene.cycles.transparent_max_bounces < least:
            scene.cycles.transparent_max_bounces = least
    except AttributeError:
        pass


GRANT = 'C2V_ASSETS_ALLOWED'             # the environment variable by which a scene is given leave to use the library


def library_allowed():
    """Whether this process may take pictures from the library of external material. A scene is told in words
    whether it may (the rule on assets in its task); code cannot read that, so the leave is an environment
    variable that only a run whose config has `assets` on hands to its sessions. Without it every tree is painted
    by this file, whatever lies in the library, and a restart cannot meet other artwork than the first try."""
    return os.environ.get(GRANT) == '1'


CLOSED = 4.5                             # crowns that add up to more times their ground than this leave it black


def cover(trees, per_hectare):
    """How many times the crowns of a stand add up to its ground. trees: what make() returned for the stand's
    sources (taken equally often); per_hectare: its stems on a hectare. A crown counts as the ellipse of the
    tree's width and depth. Measured on oaks in a review: at 2 times the floor had 6 % of the open light, a
    closed wood; at 7 times (476 wide oaks on a hectare) 0.4 %, and every view under the crowns rendered black.
    CLOSED lies between the two and is not itself measured. Past it this says so in a printed sentence: thin
    the stand, or make its trees with more `crowding`, which narrows the crown."""
    trees = list(trees) if isinstance(trees, (list, tuple)) else [trees]
    area = sum(math.pi * 0.25 * t['size_m'][0] * t['size_m'][1] for t in trees) / max(len(trees), 1)
    times = area * float(per_hectare) / 10000.0
    if times > CLOSED:
        print('trees.cover: the crowns of this stand add up to %.1f times its ground (mean crown %.0f m2, %d stems a hectare); '
              'past %.1f no light reaches the trunks and the stand renders black. Plant fewer, or make the trees with more '
              'crowding.' % (times, area, per_hectare, CLOSED))
    return times


def make(kind, seed=0, height=None, age=None, light_from=None, crowding=0.0, season=0.0, health=1.0, wet=0.0, moss=0.5,
         wet_side=90.0, detail=1.0, collection=None, name=None, library=False):
    """One tree at three levels of detail. Returns {'name', 'kind', 'lods': [near, middle, far], 'tris': [...],
    'size_m': (width, depth, top above ground), 'reach_m': [0, start middle, start far] in metres}.

    kind        one of kinds().
    seed        another number, another individual. The same arguments give the same tree.
    height      metres; default: what the species reaches at `age`.
    age         years; default: full grown. A young tree has another habit, not a smaller copy of the old one.
    light_from  the open side, as a compass angle in degrees (from +X towards +Y) or a vector: the tree grows out
                that way all the way up and keeps longer and lower branches there (a spruce down to the grass).
                None: light from all round. toward() gives the turn that points this side at a line.
    crowding    0 grown alone .. 1 in a dense stand: a higher and narrower crown, a more slender trunk, dead
                whorls and stubs where the lower branches were shaded out.
    season      0 summer .. 0.6 autumn colour .. 1 bare ('summer', 'autumn', 'late', 'winter'); spruce and pine keep theirs.
    health      1 sound .. 0.5 half dead (dead limbs, thin and browning foliage) .. 0 dead (top broken off, bark going).
    wet         0 dry .. 1 rained on: bark darker and shinier in streaks, most on the side `wet_side`; leaves
                glint, needles go dark. Such materials carry the mark that wet.wetten leaves alone.
    moss        0 none .. 1 much, low on the trunk on the side `wet_side` (compass angle of the weather side).
    detail      scales the number of leaves and twigs of the near level (0.5 for trees that only stand behind).
    library     True: photographed bark and leaves from the library where it has them. Refused with a sentence
                unless the scene has leave to use external material (library_allowed()). Default: painted here.
    collection  where the three objects are linked; default: a collection 'FLORA_sources' outside the scene,
                from which a scatter takes them. Use place() for copies in the scene.
    """
    import bpy
    if kind not in KINDS:
        raise KeyError('no tree kind %r; trees.kinds() lists them: %s' % (kind, ', '.join(KINDS)))
    if library and not library_allowed():
        raise PermissionError('trees.make(library=True) takes photographed bark and leaves from the library of external '
                              'material, and this scene has not been given leave to use it (its config has `assets` off, '
                              'or the leave has not reached this process as %s=1). Leave `library` out: the tree is then '
                              'painted by code.' % GRANT)
    _see_through(bpy.context.scene)
    spn, fixed, _ = KINDS[kind]
    if age is None and height is None:
        age = fixed.get('age')
    health = min(health, fixed.get('health', 1.0))
    t0 = time.time()
    o = _options(spn, seed, height, age, light_from, crowding, season, health, detail)
    wet, moss, wet_side = float(wet), float(moss), float(wet_side)
    key = _key(kind, int(seed), o, wet, moss, wet_side, library)
    base = '%s%s_%s' % (PREFIX, kind, key)
    mats = [_bark_material(spn, wet, moss, wet_side, library), _leaf_material(spn, wet, library)]
    meshes = [bpy.data.meshes.get('%s_L%d' % (base, i)) for i in range(3)]
    if any(m is None for m in meshes):
        arrays, size = _build(spn, o, seed, wet, library)
        meshes = [_mesh('%s_L%d' % (base, i), a, mats) for i, a in enumerate(arrays)]
        for me in meshes:
            me['flora_size'] = size
            me['flora_tris'] = 2 * len(me.polygons)
    size = tuple(meshes[0]['flora_size'])
    col = collection
    if col is None:
        col = bpy.data.collections.get(PREFIX + 'sources')
        if col is None:
            col = bpy.data.collections.new(PREFIX + 'sources')
            col.use_fake_user = True
    objs = []
    for i, me in enumerate(meshes):
        ob = bpy.data.objects.new('%s_L%d' % (name or base, i), me)
        ob['flora_lod'] = i
        col.objects.link(ob)
        objs.append(ob)
    return dict(name=name or base, kind=kind, seed=seed, lods=objs, tris=[int(me['flora_tris']) for me in meshes], size_m=size,
                height=o['H'], reach_m=[round(k * o['H'], 1) for k in REACH], seconds=round(time.time() - t0, 2))


def place(tree, location=(0.0, 0.0, 0.0), turn_deg=0.0, scale=1.0, lod=0, collection=None, name=None, lean_deg=0.0):
    """A copy of one level of a tree at a place: a new object on the same mesh (no new geometry). tree: what
    make() returned, or one of its objects. lean_deg tips the whole tree over its foot towards the side that
    turn_deg points +X at: 20 to 50 for a stem hung up in its neighbours, 86 to 90 for one that lies. Apply
    wind to the placed copy, which starts without modifiers."""
    import bpy
    src = tree['lods'][lod] if isinstance(tree, dict) else tree
    ob = bpy.data.objects.new(name or src.name + '_at', src.data)
    ob.location = location
    ob.rotation_euler = (0.0, math.radians(lean_deg), math.radians(turn_deg))
    ob.scale = (scale, scale, scale)
    for k in src.keys():
        ob[k] = src[k]
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob
