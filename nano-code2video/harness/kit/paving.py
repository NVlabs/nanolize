# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Worn paved and unpaved ground: a road, a yard, a runway, a path, a quay, seen from a camera that travels low over it.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import paving

    P = paving.surface(ground, 'asphalt_old', width=3.4, seed=3)      # the material, on the ground object(s)
    paving.cracks(P, long=0.5, cross=14, alligator=0.2, edge=0.4, block=0.4)   # the history, layer by layer: rules
    paving.patches(P, per_100m=8, potholes=1, blobs=0.75)             # with a seed, and `at=[...]` for things placed
    paving.seams(P, share=0.4)                                        # by hand at (s, d)
    paving.edges(P, breakup=0.8, creep=0.8)
    paving.paint(P, centre='dashed', edge=True, wear=0.6)
    paving.deposits(P, gravel=[dict(s=40, side=1)], mud=[dict(s=120, side=-1)], drag=[(200, 230, 1)], leaves=0.3)
    paving.marks(P, skids=1.0)
    paving.close_up(P, grid=0.01, s=(0, 40))                          # real relief where the camera is close

With a course (kit/course.py) there is one ground, the course's. The history is made when the course's description
is written, and everything of it that a wheel can feel becomes part of that description:

    P = paving.Paving('asphalt_old', s=(0, length), width=3.4, seed=3); paving.patches(P); paving.edges(P)
    paving.write_back(P, spec)                   # features, the ruts as relief, and spec['paving'] = P.block()
    ...                                          # the simulation; later a builder, from the description alone:
    P = paving.from_block(spec['paving']); paving.surface(course.mesh(C, detail=...), P)

The ground is any mesh with two float point attributes: `s` (metres along the way) and `d` (metres left of its centre
line); `kit/course.py` writes them, `paving.plane()` makes a flat ground that has them, and a mesh without them gets
them from its own X and Y. Read `~/kit/cards/paving.md` first: what real surfaces look like, the calls, the costs.

How it is made. A surface is never one photograph: every kind mixes two or three texture sets of the library at
different sizes and turns, under slow changes of tone, and is laid in stretches along `s` and in lanes across `d`.
The history is data: each layer's rules (seeded) and the things placed by hand give a list of plain features
(`P.features()`); the features are drawn by numpy into small maps over (s, d) (distances to the nearest crack or patch
edge, amounts of gravel or mud), which are packed into the file; the material reads the maps and adds the detail
below their resolution with procedural noise, so an edge stays sharp at any distance. Loose stones, leaves and grass
are instances placed by Geometry Nodes from a table of points. Nothing needs Python at render time.

numpy only at import (the rules, the maps and `relief` can be used by a simulation or a test without Blender); `bpy`
and `assets` are imported inside the functions that build. Blender 4.5, Cycles.
"""
import hashlib
import json
import math

import numpy as np

PREFIX = 'PAVE_'
# What every stage of the material takes and gives: colour, roughness, the height of the large shapes (ruts, patches,
# holes: metres), the height of the fine relief (metres), open voids, sealed (tar, paint), where water stays, and
# the part of the large height that a course was told about (see write_back).
CHANNELS = ('col', 'rough', 'hm', 'hd', 'void', 'seal', 'hold', 'hw')
LAYERS = ('cracks', 'patches', 'seams', 'paint', 'marks', 'deposits', 'edges')
# Statistics of the library's sets that the recipes use (measured once on the 2k maps): mean colour (linear), and
# the median and the 2nd and 98th percentile of the height map. Other sets are measured when first used.
_STATS = {
    'acg_asphalt031': ((0.1991, 0.1991, 0.199), (0.5608, 0.4196, 0.6549)),
    'asphalt_01': ((0.1015, 0.0808, 0.0626), (0.501, 0.4376, 0.5373)),
    'road_damaged': ((0.0692, 0.0412, 0.0272), (0.5022, 0.3931, 0.5651)),
    'worn_asphalt': ((0.0651, 0.0423, 0.0292), (0.3228, 0.1683, 0.5393)),
    'bitumen': ((0.0435, 0.0378, 0.035), (0.579, 0.5734, 0.5857)),
    'brushed_concrete': ((0.1485, 0.1274, 0.0996), (0.5465, 0.2592, 0.7833)),
    'concrete_floor_worn_001': ((0.0931, 0.0948, 0.0891), (0.4528, 0.3794, 0.5223)),
    'dirty_concrete': ((0.2569, 0.2355, 0.1957), (0.274, 0.0977, 0.4683)),
    'acg_ground037': ((0.3382, 0.3154, 0.1175), (0.5294, 0.4157, 0.6275)),
    'brown_mud_02': ((0.0802, 0.0633, 0.0421), (0.651, 0.3922, 0.8353)),
    'brown_mud_dry': ((0.1983, 0.1243, 0.0595), (0.5222, 0.1874, 0.7864)),
    'coast_sand_01': ((0.2278, 0.1746, 0.1105), (0.5519, 0.2103, 0.7415)),
    'dirt_floor': ((0.4754, 0.2652, 0.1304), (0.496, 0.3801, 0.6048)),
    'forrest_ground_01': ((0.2948, 0.251, 0.1225), (0.3769, 0.1336, 0.5696)),
    'gravel_floor_02': ((0.4289, 0.4075, 0.3519), (0.7015, 0.5608, 0.8054)),
    'sandy_gravel': ((0.423, 0.3682, 0.3057), (0.3338, 0.2244, 0.4664)),
    'dry_riverbed_rock': ((0.1457, 0.0994, 0.0745), (0.6533, 0.3864, 0.7852)),
    'rock_boulder_dry': ((0.4008, 0.3398, 0.2731), (0.5083, 0.2052, 0.822)),
    'granite_tile': ((0.0769, 0.0776, 0.0782), (0.6207, 0.4737, 0.7432)),
}

# ---------------------------------------------------------------- what each kind is made of
# A "matter" is one stuff: two sets (name, metres per copy, turn in degrees) mixed in blobs of `mix` metres, brought
# to the albedo `tone` (linear; the photograph gives the variation, not the level), `contrast` of the photograph kept,
# base roughness, and the depth of its relief in millimetres.
def _m(sets, tone, rough, relief, contrast=1.0, mix=1.3, sat=0.6):
    return dict(sets=sets, tone=tone, rough=rough, relief=relief, contrast=contrast, mix=mix, sat=sat)


MATTERS = {
    'gravel': _m([('gravel_floor_02', 1.7, 0), ('sandy_gravel', 2.1, 33)], (0.15, 0.138, 0.12), 0.85, 9.0, 1.0),
    'soil': _m([('dirt_floor', 2.07, 0), ('brown_mud_dry', 1.3, 41)], (0.115, 0.085, 0.055), 0.85, 7.0, 0.8, sat=0.8),
    'mud': _m([('brown_mud_02', 1.3, 0), ('dirt_floor', 2.07, 57)], (0.075, 0.055, 0.036), 0.5, 10.0, 0.8, sat=0.8),
    'grass': _m([('acg_ground037', 2.1, 0), ('forrest_ground_01', 2.0, 29)], (0.03, 0.036, 0.016), 0.8, 22.0, 1.0, sat=0.8),
    'litter': _m([('forrest_ground_01', 2.0, 0), ('dirt_floor', 2.07, 61)], (0.10, 0.075, 0.04), 0.85, 14.0, 0.9, sat=0.9),
    'base': _m([('gravel_floor_02', 2.6, 15), ('dirt_floor', 2.07, 48)], (0.15, 0.125, 0.10), 0.85, 14.0, 0.9),
}
# A kind: its main matter, an optional second one across the lanes (`alt`: loose gravel between the wheel tracks,
# grass in the middle of a track), how the wheel tracks differ (value, roughness, relief as factors or shifts), the
# slow variation, how long a stretch laid in one go is, what its tracks and ruts are like, and `bleed`: the share of
# the wheel tracks' length where the binder has risen and left a smooth black band.
RECIPES = {
    'asphalt_fresh': dict(
        main=_m([('asphalt_01', 1.3, 0), ('acg_asphalt031', 1.0, 37)], (0.034, 0.035, 0.038), 0.58, 1.6, 0.55, sat=0.3),
        macro=0.05, streak=0.04, wear=(-0.05, -0.10, 0.85), mid=(0.0, 0.0), stretch_m=400.0, stretch_tone=0.06, porous=0.35,
        ruts=0.0, joints=True, bleed=0.0),
    'asphalt_aged': dict(
        main=_m([('asphalt_01', 1.3, 0), ('worn_asphalt', 1.6, 37)], (0.088, 0.087, 0.085), 0.74, 2.6, 0.8, sat=0.35),
        macro=0.10, streak=0.08, wear=(0.10, -0.10, 0.7), mid=(-0.08, 0.03), stretch_m=140.0, stretch_tone=0.14, porous=0.5,
        ruts=0.004, joints=True, bleed=0.12),
    'asphalt_old': dict(
        main=_m([('worn_asphalt', 1.45, 0), ('asphalt_01', 1.3, 53)], (0.118, 0.116, 0.110), 0.84, 3.6, 1.0, sat=0.4),
        macro=0.2, streak=0.12, wear=(0.05, -0.15, 0.6), mid=(-0.11, 0.05), stretch_m=70.0, stretch_tone=0.22, porous=0.6,
        ruts=0.008, joints=True, bleed=0.25),
    'concrete': dict(
        main=_m([('brushed_concrete', 2.5, 0), ('concrete_floor_worn_001', 3.0, 90)], (0.30, 0.285, 0.255), 0.78, 1.2, 0.7, sat=0.5),
        macro=0.10, streak=0.07, wear=(0.04, -0.10, 0.6), mid=(-0.16, 0.02), stretch_m=0.0, stretch_tone=0.0, porous=0.55,
        ruts=0.0, slabs=(5.0, 3.6)),
    'setts': dict(
        main=_m([('rock_boulder_dry', 1.1, 0), ('dry_riverbed_rock', 1.3, 45)], (0.105, 0.10, 0.094), 0.6, 1.4, 0.9, sat=0.5),
        alt='soil', macro=0.08, streak=0.03, wear=(0.05, -0.2, 1.0), mid=(-0.05, 0.05), stretch_m=0.0, stretch_tone=0.0,
        porous=0.3, ruts=0.006, setts=(0.11, 0.17)),
    'gravel': dict(
        main=_m([('sandy_gravel', 2.1, 0), ('coast_sand_01', 2.6, 25)], (0.20, 0.18, 0.148), 0.86, 5.0, 0.9, sat=0.7),
        alt='gravel', macro=0.12, streak=0.10, wear=(0.06, -0.04, 0.45), mid=(-0.04, 0.0), stretch_m=0.0, stretch_tone=0.0,
        porous=0.7, ruts=0.02),
    'dirt_track': dict(
        main=_m([('dirt_floor', 2.07, 0), ('brown_mud_dry', 1.3, 41)], (0.135, 0.10, 0.065), 0.84, 9.0, 0.85, sat=0.8),
        alt='grass', macro=0.12, streak=0.08, wear=(0.08, -0.06, 0.6), mid=(0.0, 0.0), stretch_m=0.0, stretch_tone=0.0,
        porous=0.85, ruts=0.07),
    'loam': dict(
        main=_m([('dirt_floor', 2.07, 0), ('brown_mud_02', 1.3, 47)], (0.062, 0.047, 0.032), 0.8, 9.0, 0.8, sat=0.8),
        alt='litter', macro=0.12, streak=0.05, wear=(-0.06, -0.08, 0.6), mid=(0.0, 0.0), stretch_m=0.0, stretch_tone=0.0,
        porous=0.9, ruts=0.025),
}
PAVED = ('asphalt_fresh', 'asphalt_aged', 'asphalt_old', 'concrete', 'setts')


def _plain(v):
    """A copy as plain data (what JSON holds): tuples become lists, arrays lists of numbers."""
    return json.loads(json.dumps(v, default=lambda a: a.tolist() if hasattr(a, 'tolist') else float(a)))


RULES = ('cracks', 'patches', 'seams', 'edges', 'paint', 'deposits', 'marks')   # the one order of a history
_BODY = {}


def _rule(fn):
    """A layer rule remembers how it was called: `P.calls` and the seed are the whole history, in the module's
    order whatever the caller's. A rule draws from what the rules before it made (repairs lie over fatigue
    cracking, tar runs along the cracks and round the repairs), so when a rule is called the rules after it are made
    again from the arguments they were given: cracks called after patches gives the road of cracks, then patches."""
    names = fn.__code__.co_varnames[1:fn.__code__.co_argcount]
    _BODY[fn.__name__] = fn

    def run(P, *a, **k):
        if P.written:                                                      # the course was told the old history
            raise ValueError('%s: this surface was given to a course by write_back and cannot change after it; '
                             'call the layer rules first, write_back last' % fn.__name__)
        k.update(zip(names, a))
        calls = dict((c[0], c[1]) for c in P.calls)
        calls[fn.__name__] = _plain(k)
        hold, P._hold = P._hold, True                                      # the material is made once, at the end
        try:
            out = fn(P, **k)                                               # a call that is refused leaves the history as it was
            P.calls = [[n, calls[n]] for n in RULES if n in calls]
            for n, kw in P.calls[[c[0] for c in P.calls].index(fn.__name__) + 1:]:
                shown = P.layers[n]['on'] if n in P.layers else True
                _BODY[n](P, **kw)
                P.layers[n]['on'] = shown                                  # a layer that was switched off stays off
        finally:
            P._hold = hold
        if P.material is not None and not P._hold:
            _build(P)
        return out
    run.__name__, run.__doc__, run.__wrapped__ = fn.__name__, fn.__doc__, fn
    return run


def kinds():
    """The kinds `surface` knows."""
    return sorted(RECIPES)


# ---------------------------------------------------------------- numbers from a seed
_SALT = dict(base=1, cracks=2, patches=3, seams=4, paint=5, marks=6, deposits=7, edges=8, scatter=9)


def _rng(seed, what, extra=0):
    return np.random.default_rng([int(seed) % (2 ** 31), _SALT[what], int(extra) % (2 ** 31)])


def _wave(rng, x, wavelength):
    """Smooth random values (about -1..1) along x: random knots every `wavelength`, joined by a smooth step."""
    x = np.asarray(x, float) / max(wavelength, 1e-6)
    x = x - math.floor(x.min()) if x.size else x
    k = rng.uniform(-1.0, 1.0, int(math.ceil(x.max())) + 3 if x.size else 3)
    i = np.floor(x).astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    return k[i] * (1 - f) + k[i + 1] * f


def _wander(rng, a, b, amp=0.05, step=0.04):
    """A crack does not run straight: points from a to b ((s, d) pairs) with a sideways wander of `amp` metres at the
    scale of metres, a third of it at decimetres and a fifth of it from point to point."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ln = float(np.hypot(*(b - a)))
    n = max(2, int(ln / step) + 1)
    t = np.linspace(0.0, 1.0, n)
    x = t * ln
    off = amp * _wave(rng, x, 2.2) + amp * 0.35 * _wave(rng, x, 0.35) + amp * 0.2 * rng.uniform(-1, 1, n)
    off *= np.minimum(1.0, np.minimum(x, ln - x) / 0.15 + 0.2)          # the ends are where they were asked to be
    nrm = np.array([-(b - a)[1], (b - a)[0]]) / max(ln, 1e-9)
    return a[None, :] + (b - a)[None, :] * t[:, None] + nrm[None, :] * off[:, None]


def _poisson(rng, s0, s1, per_100m):
    """Places along s at a mean rate: a Poisson process, sorted."""
    n = rng.poisson(max(0.0, per_100m) * (s1 - s0) / 100.0)
    return np.sort(rng.uniform(s0, s1, n))


# ---------------------------------------------------------------- the maps over (s, d)
class _Grid:
    """The raster of one paving: cell centres at s0 + (i + 0.5) cell, d0 + (j + 0.5) cell; arrays are [j, i]."""

    def __init__(self, s0, s1, d0, d1, cell):
        self.s0, self.d0, self.cell = float(s0), float(d0), float(cell)
        self.nx = max(2, int(math.ceil((s1 - s0) / cell - 1e-9)))
        self.ny = max(2, int(math.ceil((d1 - d0) / cell - 1e-9)))
        self.s1, self.d1 = self.s0 + self.nx * cell, self.d0 + self.ny * cell

    def zeros(self, value=0.0):
        return np.full((self.ny, self.nx), value, np.float32)

    def window(self, smin, smax, dmin, dmax):
        """The cells whose centres can lie in a box: (slices, S as a row, D as a column), or None."""
        c = self.cell
        i0, i1 = max(0, int(math.floor((smin - self.s0) / c))), min(self.nx, int(math.ceil((smax - self.s0) / c)) + 1)
        j0, j1 = max(0, int(math.floor((dmin - self.d0) / c))), min(self.ny, int(math.ceil((dmax - self.d0) / c)) + 1)
        if i0 >= i1 or j0 >= j1:
            return None
        S = self.s0 + (np.arange(i0, i1) + 0.5) * c
        D = self.d0 + (np.arange(j0, j1) + 0.5) * c
        return (slice(j0, j1), slice(i0, i1)), S[None, :], D[:, None]

    def sample(self, a, s, d):
        """Values of a map at points (bilinear), for `relief` and the tests."""
        x = np.clip((np.asarray(s, float) - self.s0) / self.cell - 0.5, 0, self.nx - 1.001)
        y = np.clip((np.asarray(d, float) - self.d0) / self.cell - 0.5, 0, self.ny - 1.001)
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - i, y - j
        return (a[j, i] * (1 - fx) + a[j, i + 1] * fx) * (1 - fy) + (a[j + 1, i] * (1 - fx) + a[j + 1, i + 1] * fx) * fy


def _lines_field(grid, lines, reach):
    """For every cell within `reach` of a line: the vector from the cell's centre to the nearest point of the nearest
    line, and that line's value. lines: [(points (n, 2), value)]. A vector field, not a distance: across a thin line
    the vector changes sign, so the material finds the line between two cells however thin it is (a distance would
    never reach zero there). Returns vx, vy, value, distance as [j, i] arrays; untouched cells have distance inf."""
    n, nx, ny, cell = grid.nx * grid.ny, grid.nx, grid.ny, grid.cell
    best = np.full(n, np.inf, np.float32)
    vx, vy, val = np.zeros(n, np.float32), np.zeros(n, np.float32), np.zeros(n, np.float32)
    C, T, H, V = [], [], [], []
    for pts, value in lines:
        p = np.asarray(pts, float).reshape(-1, 2)
        seg = p[1:] - p[:-1]
        ln = np.hypot(seg[:, 0], seg[:, 1])
        ok = ln > 1e-9
        p0, seg, ln = p[:-1][ok], seg[ok], ln[ok]
        if not len(ln):
            continue
        k = np.maximum(1, np.ceil(ln / cell)).astype(int)                 # pieces no longer than a cell
        idx = np.repeat(np.arange(len(k)), k)
        f = (np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k) + 0.5) / k[idx]
        C.append(p0[idx] + seg[idx] * f[:, None])
        T.append(seg[idx] / ln[idx, None])
        H.append(ln[idx] / (2 * k[idx]))
        V.append(np.full(len(idx), value, np.float32))
    if C:
        c, t, h, v = np.concatenate(C), np.concatenate(T), np.concatenate(H), np.concatenate(V)
        ix = np.floor((c[:, 0] - grid.s0) / cell).astype(np.int64)
        iy = np.floor((c[:, 1] - grid.d0) / cell).astype(np.int64)
        R = int(math.ceil(reach / cell)) + 1
        for oy in range(-R, R + 1):
            py = iy + oy
            oky = (py >= 0) & (py < ny)
            for ox in range(-R, R + 1):
                px = ix + ox
                ok = oky & (px >= 0) & (px < nx)
                if not ok.any():
                    continue
                kk = py[ok] * nx + px[ok]
                rx = grid.s0 + (px[ok] + 0.5) * cell - c[ok, 0]
                ry = grid.d0 + (py[ok] + 0.5) * cell - c[ok, 1]
                al = np.clip(rx * t[ok, 0] + ry * t[ok, 1], -h[ok], h[ok])
                qx, qy = al * t[ok, 0] - rx, al * t[ok, 1] - ry
                dist = np.hypot(qx, qy)
                better = (dist < best[kk]) & (dist <= reach)
                if not better.any():
                    continue
                kk, dist, qx, qy, vv = kk[better], dist[better], qx[better], qy[better], v[ok][better]
                order = np.argsort(-dist, kind='stable')                   # the nearest is written last and stays
                kk = kk[order]
                best[kk], vx[kk], vy[kk], val[kk] = dist[order], qx[order], qy[order], vv[order]
    sh = (ny, nx)
    return vx.reshape(sh), vy.reshape(sh), val.reshape(sh), best.reshape(sh)


def _local(S, D, f):
    """Coordinates along and across a feature that is turned by its angle."""
    a = math.radians(f.get('angle', 0.0))
    ca, sa = math.cos(a), math.sin(a)
    return (S - f['s']) * ca + (D - f['d']) * sa, -(S - f['s']) * sa + (D - f['d']) * ca


def _sd_shape(S, D, f):
    """Signed distance (metres, negative inside) to a patch, a trench, a fill or a hole."""
    x, y = _local(S, D, f)
    hl, hw = f['length'] / 2.0, f['width'] / 2.0
    if f.get('shape') == 'blob':                                          # several rounds run together: no straight edge
        q = None
        for k, (px, py, rx, ry) in enumerate(f['parts']):
            xx, yy = (x - px * hl) / (rx * hl), (y - py * hw) / (ry * hw)
            th, rr = np.arctan2(yy, xx), 1.0
            for j, (a, ph) in enumerate(f.get('lobes', ()), start=2):
                rr = rr + a * np.cos(j * th + ph + 1.7 * k)
            qk = (np.hypot(xx, yy) / rr - 1.0) * min(rx * hl, ry * hw)
            q = qk if q is None else np.minimum(q, qk)
        return q
    if f.get('shape', 'rect') == 'round':
        r = np.hypot(x / hl, y / hw)
        th = np.arctan2(y / hw, x / hl)
        rr = 1.0
        for k, (a, ph) in enumerate(f.get('lobes', ()), start=2):            # an outline made by hand is never an ellipse
            rr = rr + a * np.cos(k * th + ph)
        return (r / rr - 1.0) * min(hl, hw)
    qx, qy = np.abs(x) - hl, np.abs(y) - hw
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)


def _sd_polygon(S, D, pts):
    """Signed distance to a closed polygon (negative inside)."""
    p = np.asarray(pts, float)
    dist = np.full(np.broadcast(S, D).shape, np.inf)
    inside = np.zeros(dist.shape, bool)
    for a, b in zip(p, np.roll(p, -1, 0)):
        e = b - a
        t = np.clip(((S - a[0]) * e[0] + (D - a[1]) * e[1]) / max(float(e @ e), 1e-12), 0, 1)
        dist = np.minimum(dist, np.hypot(S - a[0] - t * e[0], D - a[1] - t * e[1]))
        cross = ((a[1] > D) != (b[1] > D)) & (S < a[0] + (D - a[1]) * e[0] / (e[1] if abs(e[1]) > 1e-12 else 1e-12))
        inside ^= cross
    return np.where(inside, -dist, dist)


# Letters for words on the ground: strokes on a grid 4 wide and 6 tall.
_O = [(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]
_P = [(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]
_GLYPHS = {
    'A': [[(0, 0), (0, 4), (2, 6), (4, 4), (4, 0)], [(0, 2.5), (4, 2.5)]],
    'B': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (0, 0)]],
    'C': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]],
    'D': [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]],
    'E': [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    'F': [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]],
    'G': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2, 3)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)]],
    'J': [[(4, 6), (4, 1), (3, 0), (1, 0), (0, 1)]],
    'K': [[(0, 0), (0, 6)], [(4, 6), (0, 2.5)], [(1.5, 3.6), (4, 0)]],
    'L': [[(0, 6), (0, 0), (4, 0)]],
    'M': [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    'N': [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    'O': [_O],
    'P': [_P],
    'Q': [_O, [(2.5, 1.5), (4, 0)]],
    'R': [_P, [(2, 3), (4, 0)]],
    'S': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    'T': [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    'U': [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]],
    'V': [[(0, 6), (2, 0), (4, 6)]],
    'W': [[(0, 6), (1, 0), (2, 4), (3, 0), (4, 6)]],
    'X': [[(0, 0), (4, 6)], [(0, 6), (4, 0)]],
    'Y': [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    'Z': [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    '0': [_O],
    '1': [[(1, 5), (2, 6), (2, 0)]],
    '2': [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)]],
    '3': [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1.5, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    '4': [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    '5': [[(4, 6), (0, 6), (0, 3.5), (3, 3.5), (4, 2.5), (4, 1), (3, 0), (1, 0), (0, 1)]],
    '6': [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.5), (3, 3.5), (0, 3.5)]],
    '7': [[(0, 6), (4, 6), (1.5, 0)]],
    '8': [[(1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3)]],
    '9': [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 3.5), (1, 2.5), (4, 2.5)]],
}
_ARROWS = {   # outlines in a unit box: x across (-0.5 .. 0.5), y along (0 .. 1), pointing the way of travel
    'ahead': [(-0.08, 0), (0.08, 0), (0.08, 0.55), (0.30, 0.55), (0, 1), (-0.30, 0.55), (-0.08, 0.55)],
    'left': [(0.12, 0), (0.28, 0), (0.28, 0.62), (-0.05, 0.80), (-0.05, 1.0), (-0.5, 0.66), (-0.05, 0.36), (-0.05, 0.62), (0.12, 0.54)],
    'right': [(-0.12, 0), (-0.28, 0), (-0.28, 0.62), (0.05, 0.80), (0.05, 1.0), (0.5, 0.66), (0.05, 0.36), (0.05, 0.62), (-0.12, 0.54)],
}


# ---------------------------------------------------------------- one paved (or trodden) surface and its history
class Paving:
    """What `surface` returns: the description of one surface (kind, extent, lanes, stretches) and of its history
    (the layers with their features). Plain numpy; the Blender side hangs on it (`material`, `objects`).

    P.features(layer=None)   the features as plain dicts (JSON-able), each with its layer, kind and place
    P.relief(s, d)           what the history did to the height, in metres, at any points
    P.off(name), P.on(name)  switch a layer without losing it; the other layers stay exactly as they were
    """

    def __init__(self, kind, s=(0.0, 100.0), d=(-4.0, 4.0), width=None, centre=0.0, seed=0, tracks=None, track_w=0.5,
                 cell=0.02, aggregate='coarse', stretches=None, laid=None, name=None, verge=None, shoulder=0.5,
                 margin=1.0, **changes):
        if kind not in RECIPES:
            raise KeyError('no kind %r; paving.kinds() gives %s' % (kind, ', '.join(kinds())))
        # what was asked for, as plain data: with the calls of the layer rules it makes this surface again (see block)
        self._args = _plain(dict(kind=kind, s=list(s), d=list(d), width=width, centre=centre, seed=seed, tracks=tracks, track_w=track_w, cell=cell,
                                 aggregate=aggregate, stretches=stretches, laid=laid, name=name, verge=verge, shoulder=shoulder, margin=margin, **changes))
        self.calls = []
        self.kind, self.seed, self.name = kind, int(seed), name or PREFIX + kind
        self.recipe = json.loads(json.dumps(RECIPES[kind]))               # a copy the caller may change
        for k, v in changes.items():
            if k not in self.recipe and k not in ('tone', 'sets', 'relief'):
                raise TypeError('surface() has no argument %r' % k)
            if k in ('tone', 'sets', 'relief'):
                self.recipe['main'][k] = v
            else:
                self.recipe[k] = v
        if aggregate not in ('coarse', 'fine'):
            raise ValueError("aggregate is 'coarse' or 'fine'")
        if aggregate == 'fine' and kind.startswith('asphalt'):            # smaller stones: the same sets, laid smaller
            m = self.recipe['main']
            m['sets'] = [(n, sz * 0.55, r) for n, sz, r in m['sets']]
            m['relief'] *= 0.6
        self.aggregate = aggregate
        self.s0, self.s1 = float(min(s)), float(max(s))
        self.centre = float(centre)
        self.width = width                                                # None: no edge (a yard); a number; or [(s, width), ...]
        self.verge, self.shoulder = verge or ('gravel' if kind in PAVED else 'grass'), float(shoulder)
        self.margin = float(margin)
        if width is not None:                                             # the maps cover the paved part and a margin
            hw = (float(width) if np.isscalar(width) else max(w for _, w in width)) / 2
            d = (max(min(d), self.centre - hw - self.margin - 0.5), min(max(d), self.centre + hw + self.margin + 0.5))
        self.d0, self.d1 = float(min(d)), float(max(d))
        long_side = max(self.s1 - self.s0, self.d1 - self.d0)
        self.cell = max(float(cell), long_side / 16384.0)                 # one picture per map: at most 16384 cells long
        self.grid = _Grid(self.s0, self.s1, self.d0, self.d1, self.cell)
        if tracks is None:
            w = self.half(np.array([(self.s0 + self.s1) / 2]))[0] * 2 if width is not None else 0.0
            if width is None:
                tracks = ()
            elif kind == 'loam':
                tracks = (0.0,)
            elif w <= 4.3:
                tracks = (-0.78, 0.78) if w >= 2 * 0.78 + float(track_w) else ()  # both bands must fit
            else:
                tracks = (-w / 4 - 0.8, -w / 4 + 0.8, w / 4 - 0.8, w / 4 + 0.8)
            tracks = tuple(self.centre + t for t in tracks)
        self.tracks = tuple(float(t) for t in tracks)
        self.track_w = float(track_w) * (1.8 if kind == 'loam' else 1.0)
        if laid is None:                                                  # asphalt wider than one paver is laid in two lanes
            laid = 2 if (kind.startswith('asphalt') and width is not None and len(self.tracks) >= 4) else 1
        self.laid = int(laid)
        self.stretches = self._lay(stretches)
        n = max(2, int(math.ceil((self.grid.s1 - self.grid.s0) / 0.5)))      # the lanes along the way, every half metre
        ts = self.grid.s0 + (np.arange(n) + 0.5) * (self.grid.s1 - self.grid.s0) / n
        x = ts - ts[0]
        rng = _rng(self.seed, 'base', 7)                                  # how deep the ruts are: never the same for long
        rut = np.clip(1.0 + 0.45 * _wave(rng, x, 23.0) + 0.25 * _wave(rng, x, 6.0), 0.3, 1.7)
        # wheels do not follow a ruler: the bands wander sideways, are strong for a while and nearly gone for a while
        rng = _rng(self.seed, 'base', 8)
        wander = 0.16 * _wave(rng, x, 55.0) + 0.07 * _wave(rng, x, 13.0)
        strength = np.clip(0.75 + 0.55 * _wave(rng, x, 38.0) + 0.3 * _wave(rng, x, 9.0), 0.12, 1.35)
        self._along = (ts, rut, wander, strength, self._bled(rng, x), self._bled(rng, x))
        self.layers, self._maps, self._hash, self._stamp = {}, {}, {}, {}
        self.material, self.objects, self.scatter = None, [], {}
        self._own = {}                                                    # the data blocks this surface made in the file
        self._window = None                                               # (s, d) of the close-up, once one was asked for
        self.mode, self.far, self.loose = 'bump', (10.0, 45.0), True
        self.written = False                                              # True once write_back gave the heights to a course
        self._hold = False                                                # True while several rules are made in a row: one material at the end

    def block(self):
        """This surface as plain data: kind, extent, seed, and the calls of the layer rules in their order. A course's
        description carries it as spec['paving'], so that a simulation, which runs before any builder, and every
        builder make the same history from it: `paving.from_block(spec['paving'])`."""
        off = [n for n in LAYERS if n in self.layers and not self.layers[n]['on']]
        return dict(self._args, calls=[[n, dict(k)] for n, k in self.calls], off=off, written=bool(self.written))

    # ---- geometry of the surface
    def half(self, s):
        """Half the paved width at s (an array)."""
        s = np.asarray(s, float)
        if self.width is None:
            return np.full(s.shape, 1e6)
        if np.isscalar(self.width):
            return np.full(s.shape, float(self.width) / 2)
        tab = np.asarray(sorted(self.width), float)
        return np.interp(s, tab[:, 0], tab[:, 1]) / 2

    def left(self, s):
        return self.centre + self.half(s)

    def right(self, s):
        return self.centre - self.half(s)

    def wear(self, d):
        """0..1 across the surface: 1 in the middle of a wheel track."""
        d = np.asarray(d, float)
        w = np.zeros(d.shape)
        for t in self.tracks:
            w = np.maximum(w, np.exp(-((d - t) / (self.track_w * 0.55)) ** 2))
        return w

    def between(self, d):
        """0..1 across the surface: 1 midway between the two wheel tracks of one lane (where oil drips, loose gravel
        gathers and grass grows)."""
        d = np.asarray(d, float)
        m = np.zeros(d.shape)
        for a, b in zip(self.tracks[:-1], self.tracks[1:]):
            if b - a < 2.3:
                m = np.maximum(m, np.exp(-((d - (a + b) / 2) / max(0.12, (b - a) / 2 - self.track_w * 0.6)) ** 2))
        return m

    def profile(self, n=1024):
        """The lanes as four curves across d (n samples from d0 to d1): wear, between, macro height in metres (ruts,
        the hump between them), and where the second matter lies."""
        d = self.d0 + (np.arange(n) + 0.5) * (self.d1 - self.d0) / n
        wear, mid = self.wear(d), self.between(d)
        ruts = float(self.recipe.get('ruts', 0.0))
        h = -ruts * wear + (0.35 * ruts * mid if self.kind in ('dirt_track', 'gravel') else 0.0)
        out = np.abs(d - self.centre) - (self.half(np.array([(self.s0 + self.s1) / 2]))[0] if self.width is not None else 1e6)
        if self.kind == 'dirt_track':                                     # grass between the ruts and outside them
            alt = 0.12 + 0.88 * np.clip(1.0 - 1.7 * wear, 0, 1) ** 0.8
        elif self.kind == 'loam':                                         # litter beside the trodden line
            alt = np.clip(1.0 - 1.4 * wear, 0, 1)
        elif self.kind == 'gravel':                                       # loose stones between and beside the tracks
            alt = 0.22 + 0.42 * np.clip(1.0 - 1.6 * wear, 0, 1) if self.tracks else np.full(n, 0.3)
        else:
            alt = np.zeros(n)
        if not self.tracks:
            alt = np.full(n, 0.35 if 'alt' in self.recipe else 0.0)
        return d, wear, mid, h, np.where(out > 0, 0.0, alt) if self.kind not in PAVED else alt

    def _bled(self, rng, x):
        """Where the binder has risen in the wheel tracks of one half of the surface, along the way: 0..1."""
        share, out = float(self.recipe.get('bleed', 0.0)), np.zeros(len(x))
        s = rng.uniform(0, 30.0)
        while share > 0 and s < x[-1]:
            ln = float(np.clip(rng.lognormal(math.log(14.0), 0.7), 3.0, 90.0))
            out = np.maximum(out, rng.uniform(0.55, 1.0) * np.clip(np.minimum(x - s, s + ln - x) / 1.5, 0, 1))
            s += ln + ln * (1 - share) / max(share, 1e-3) * rng.uniform(0.4, 1.6)
        return out

    def _lay(self, given):
        """The stretches the surface was laid in, per paver lane: [(s where it starts, tone -1..1, texture number 0..1)]."""
        rng = _rng(self.seed, 'base')
        mean = float(self.recipe.get('stretch_m', 0.0))
        out = []
        for lane in range(self.laid):
            if given is not None:
                cuts = [float(x) for x in given if self.s0 < x < self.s1]
            elif mean > 0:
                cuts, s = [], self.s0 + rng.uniform(0.2, 1.0) * mean
                while s < self.s1:
                    cuts.append(float(s))
                    s += mean * rng.uniform(0.35, 1.9)
                if lane and rng.random() < 0.5:                           # the second lane often stops where the first did
                    cuts = [c for c, _, _ in out[0][1:]]
            else:
                cuts = []
            out.append([(c, float(rng.uniform(-1, 1)), float(rng.random())) for c in [self.s0] + sorted(cuts)])
        return out

    def joints(self):
        """Where two stretches meet: [(s, lane)] for the joints across, and whether a joint runs along the centre."""
        return [(c, lane) for lane, st in enumerate(self.stretches) for c, _, _ in st[1:]], self.laid > 1

    # ---- layers
    def _set(self, name, params, feats):
        self.layers[name] = dict(params=params, features=feats, on=True)
        self._maps.pop(name, None)
        self._hash.pop(name, None)
        if self.material is not None and not self._hold:
            _build(self)
        return feats

    def off(self, name):
        if name in self.layers and self.layers[name]['on']:
            self.layers[name]['on'] = False
            if self.material is not None:
                _build(self)

    def on(self, name):
        if name in self.layers and not self.layers[name]['on']:
            self.layers[name]['on'] = True
            if self.material is not None:
                _build(self)

    def active(self, name):
        return name in self.layers and self.layers[name]['on']

    def feats(self, name, kind=None, off=False):
        """The features of a layer that is on (the arrays, not copies). off: also of one that is switched off (a rule
        that draws from another layer asks so: the history does not depend on what is shown at the moment)."""
        if name not in self.layers or not (off or self.layers[name]['on']):
            return []
        return [f for f in self.layers[name]['features'] if kind is None or f['kind'] in (kind if isinstance(kind, tuple) else (kind,))]

    def features(self, layer=None):
        """Every feature of the layers that are on, as plain dicts: {'layer', 'kind', 's', 'd', ...}. Lines carry
        'pts' (thinned to one point per 0.25 m), areas 'length' (along s), 'width' (across d) and 'angle'."""
        out = []
        for name in LAYERS:
            if layer not in (None, name):
                continue
            for f in self.feats(name):
                g = dict(layer=name)
                for k, v in f.items():
                    if k == 'pts':
                        p = np.asarray(v, float)
                        step = max(1, int(0.25 / max(1e-6, float(np.hypot(*(p[-1] - p[0])) / max(1, len(p) - 1)))))
                        p = np.concatenate([p[:-1:step], p[-1:]])
                        g['pts'] = [[round(float(a), 3), round(float(b), 3)] for a, b in p]
                        g.setdefault('s', round(float(p[:, 0].mean()), 3))
                        g.setdefault('d', round(float(p[:, 1].mean()), 3))
                    elif isinstance(v, (float, np.floating)):
                        g[k] = round(float(v), 4)
                    elif isinstance(v, (list, tuple)):
                        g[k] = json.loads(json.dumps(v, default=float))
                    else:
                        g[k] = v
                out.append(g)
        return out

    def maps(self, name):
        """The maps of a layer as arrays [j, i] (made once, from the features)."""
        if name not in self._maps:
            was = self.layers[name]['on'] if name in self.layers else True
            try:                                                           # a layer that is off still has its maps: looking
                if not was:                                                # at it then must not leave an empty one behind
                    self.layers[name]['on'] = True
                self._maps[name] = _MAPS[name](self)
            finally:
                if not was:
                    self.layers[name]['on'] = False
        return self._maps[name]

    def digest(self, name):
        """A hash of a layer's maps: the same seed and arguments give the same digest."""
        if name not in self._hash:
            h = hashlib.sha256()
            for k, a in sorted(self.maps(name).items()):
                h.update(k.encode())
                h.update(np.ascontiguousarray(np.round(np.asarray(a, np.float64), 5)).tobytes())
            self._hash[name] = h.hexdigest()
        return self._hash[name]

    def along(self, s):
        """The depth of the ruts at s as a factor of the kind's own (0.3 to 1.7)."""
        return np.interp(np.asarray(s, float), self._along[0], self._along[1])

    def wander(self, s):
        """Metres that the wheel tracks lie to the left of their mean line at s."""
        return np.interp(np.asarray(s, float), self._along[0], self._along[2])

    def wear_at(self, s, d):
        """0..1 at points (s, d): 1 in the middle of a wheel track where it runs there."""
        return self.wear(np.asarray(d, float) - self.wander(s))

    def relief(self, s, d, lanes=True, patches=True):
        """Metres that the history adds to the height at points (s, d) (arrays of one shape): patches standing proud
        or sunk, trenches, potholes (`patches`); with `lanes`, also the ruts of the kind and the drop beside a broken
        edge. A simulation without a course adds this to its ground; the material moves the surface by the same
        amounts where real relief is on. Beside or beyond the surface, and at a place that is nowhere (NaN, as a
        course gives beyond its route), it is 0."""
        s, d = np.broadcast_arrays(np.atleast_1d(np.asarray(s, float)), np.atleast_1d(np.asarray(d, float)))
        on = np.isfinite(s) & np.isfinite(d)
        s, d = np.where(on, s, self.s0), np.where(on, d, self.d0)
        on &= (s >= self.s0) & (s <= self.s1) & (d >= self.d0) & (d <= self.d1)
        h = np.zeros(s.shape)
        if lanes:
            pd_, _, _, ph, _ = self.profile()
            h = h + np.interp(d - self.wander(s), pd_, ph) * self.along(s)
        if patches and self.active('patches'):
            m = self.maps('patches')
            h = h + np.where(self.grid.sample(m['sd'], s, d) < 0, self.grid.sample(m['height'], s, d), 0.0)
            hole = np.clip(-self.grid.sample(m['hole_sd'], s, d) / 0.07, 0, 1) ** 0.7
            h = h - self.grid.sample(m['hole_depth'], s, d) * hole
        if lanes and self.active('edges'):
            m = self.maps('edges')
            x = np.clip((s - self.s0) / (self.s1 - self.s0) * len(m['left']) - 0.5, 0, len(m['left']) - 1)
            k = np.arange(len(m['left']))
            e = np.minimum(np.interp(x, k, m['left']) - d, d - np.interp(x, k, m['right']))
            h = h - float(self.layers['edges']['params']['drop']) * np.clip(-e / 0.05, 0, 1)
        return np.where(on, h, 0.0)

    def height_fn(self, base=0.0, locate=None):
        """For a ground that is not a course's (a plane, a yard): a function z(x, y) of arrays, the relief of this
        surface on top of `base` (metres, or a function of stacked xy), for `wet.puddles(name, P.height_fn(),
        area=..., surface_z=0)`. `locate` turns xy into (s, d) where they are not x and y. On a course there is
        one ground, the course's: after write_back this is `base` alone, and water stands where `C.water` says."""
        def z(x, y):
            x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
            xy = np.stack([x, y], -1)
            s, d = locate(xy) if locate else (x, y)
            return (base(xy) if callable(base) else base) + (0.0 if self.written else self.relief(s, d))
        return z


# ---------------------------------------------------------------- the rules of each layer: features from a seed
def _hand(at, layer_kinds, default):
    """Things placed by hand: dicts as `features()` gives them; a kind that the layer does not know is refused."""
    out = []
    for f in at or ():
        f = dict(f)
        f.setdefault('kind', default)
        if f['kind'] not in layer_kinds:
            raise ValueError('kind %r is not one of %s' % (f['kind'], ', '.join(layer_kinds)))
        f['by_hand'] = True
        out.append(f)
    return out


def _span(P, s):
    """The d of the right and the left edge at s (the extent of the maps where the surface has no edge)."""
    if P.width is None:
        return P.d0, P.d1
    return float(P.right(np.array([s]))[0]), float(P.left(np.array([s]))[0])


@_rule
def cracks(P, long=0.4, cross=15.0, alligator=0.15, edge=0.3, joint=0.6, width_mm=4.0, fill=0.4, grass=0.3, block=0.0, at=(), seed=None):
    """Cracks, by family (each has its cause, see the card):
    long       0..1, the share of every wheel track's length that has a crack along it (fatigue under the wheels)
    cross      metres between cracks across the whole width (shrinkage in the cold; evenly spaced); 0: none
    alligator  0..1, the share of the wheel tracks broken into small pieces (the base has failed)
    edge       0..1, the share of each edge with crescent cracks 0.2 to 0.5 m inside it (no support from the verge)
    joint      0..1, how much of the joints between stretches and along the centre has opened
    block      0..1, the share of the length broken into rectangles of one to two metres over the whole width (old
               binder gone hard and shrinking: not under the wheels, everywhere)
    width_mm   the middle width of a crack; each has its own, from 1.5 to 16 mm
    fill, grass  0..1: how much of the open cracks is filled with soil, and how much of that grows grass
    at         by hand: dict(pts=[(s, d), ...], width=0.006) or dict(kind='alligator', s=, d=, length=, width=)
    Returns the features. Cracks are open and dark; `seams` seals some of them with tar."""
    for key, share in (('long', long), ('alligator', alligator), ('edge', edge), ('joint', joint), ('block', block), ('fill', fill),
                       ('grass', grass)):
        if not 0.0 <= share <= 1.0:
            raise ValueError('cracks: %s is a share between 0 and 1, not %r' % (key, share))
    if cross < 0 or width_mm <= 0:
        raise ValueError('cracks: cross is a number of cracks per 100 m (0 or more) and width_mm is above 0')
    rng = _rng(P.seed if seed is None else seed, 'cracks')
    F = []

    def wid():
        return float(np.clip(rng.lognormal(math.log(width_mm / 1000.0), 0.45), 0.0015, 0.016))
    for t in P.tracks:
        s = P.s0 + rng.uniform(0, 12)
        while long > 0 and s < P.s1:
            ln = float(rng.lognormal(math.log(9.0), 0.6))
            b = min(P.s1, s + ln)
            if b - s > 0.5:
                off = t + rng.uniform(-0.12, 0.12)
                pts = _wander(rng, (s, off), (b, off + rng.uniform(-0.12, 0.12)), amp=0.06)
                F.append(dict(kind='crack', family='long', pts=pts, width=wid()))
                if rng.random() < 0.4 and len(pts) > 20:                  # a branch that runs off towards the edge
                    k = int(rng.integers(5, len(pts) - 5))
                    ang = rng.choice([-1, 1]) * rng.uniform(0.5, 1.2)
                    bl = rng.uniform(0.3, 1.1)
                    end = pts[k] + bl * np.array([math.cos(ang), math.sin(ang)])
                    F.append(dict(kind='crack', family='long', pts=_wander(rng, pts[k], end, amp=0.03), width=wid() * 0.7))
            s = b + ln * (1 - long) / max(long, 1e-3) * rng.uniform(0.4, 1.6)
    if cross and cross > 0:
        s = P.s0 + rng.uniform(0.2, 1.0) * cross
        while s < P.s1:
            lo, hi = _span(P, s)
            r = rng.random()
            a, b = (lo, hi) if r < 0.55 else ((lo, lo + (hi - lo) * rng.uniform(0.3, 0.7)) if r < 0.78 else (hi - (hi - lo) * rng.uniform(0.3, 0.7), hi))
            skew = rng.uniform(-0.25, 0.25)
            F.append(dict(kind='crack', family='cross', pts=_wander(rng, (s - skew / 2, a), (s + skew / 2, b), amp=0.05), width=wid() * 1.2))
            s += cross * rng.uniform(0.6, 1.4)
    if P.width is not None and edge > 0:
        for side in (-1, 1):
            s = P.s0 + rng.uniform(0, 10)
            while s < P.s1:
                ln = float(rng.uniform(2.0, 8.0))
                b = min(P.s1, s + ln)
                u = np.linspace(0, 1, max(8, int((b - s) / 0.04)))
                ss = s + u * (b - s)
                inset = rng.uniform(0.2, 0.5) * np.sin(np.pi * u) ** 0.6
                e = P.left(ss) if side > 0 else P.right(ss)
                wob = 0.03 * _wave(rng, ss - s, 0.8) + 0.012 * rng.uniform(-1, 1, len(u))
                F.append(dict(kind='crack', family='edge', pts=np.stack([ss, e - side * (inset + wob * np.minimum(1, inset / 0.05))], 1), width=wid()))
                s = b + ln * (1 - edge) / max(edge, 1e-3) * rng.uniform(0.4, 1.6)
    if joint > 0:
        across, along = P.joints()
        for c, lane in across:
            if rng.random() < joint:
                lo, hi = _span(P, c)
                a, b = (lo, hi) if P.laid == 1 else ((lo, P.centre) if lane == 0 else (P.centre, hi))
                F.append(dict(kind='crack', family='joint', pts=_wander(rng, (c, a), (c, b), amp=0.008), width=wid() * 0.8))
        s = P.s0
        while along and s < P.s1:
            ln = float(rng.uniform(8, 60))
            if rng.random() < joint:
                F.append(dict(kind='crack', family='joint', pts=_wander(rng, (s, P.centre), (min(P.s1, s + ln), P.centre), amp=0.012), width=wid()))
            s += ln
    for t in P.tracks:
        s = P.s0 + rng.uniform(0, 30)
        while alligator > 0 and s < P.s1:
            ln = float(np.clip(rng.lognormal(math.log(2.5), 0.6), 0.8, 12.0))
            ln = min(ln, max(0.3, P.s1 - s))                               # the last one ends with the surface
            F.append(dict(kind='alligator', s=min(s + ln / 2, P.s1), d=t + rng.uniform(-0.1, 0.1), length=ln, width=float(rng.uniform(0.5, 0.95)),
                          cell=float(rng.uniform(0.08, 0.16)), amount=float(rng.uniform(0.6, 1.0))))
            s += ln + ln * (1 - alligator) / max(alligator, 1e-3) * rng.uniform(0.4, 1.6)
    if block > 0:
        s = P.s0 + rng.uniform(0, 25)
        while s < P.s1:
            ln = float(np.clip(rng.lognormal(math.log(18.0), 0.6), 6.0, 80.0))
            b = min(P.s1, s + ln)
            lo, hi = _span(P, (s + b) / 2)
            size = float(rng.uniform(1.1, 2.6))
            rows = max(2, int(round((hi - lo) / size)))
            along = []                                                    # the lines along the way, then the steps between them
            for y in lo + (hi - lo) * np.arange(1, rows) / rows:
                y += rng.uniform(-0.15, 0.15)
                along.append(_wander(rng, (s, y), (b, y + rng.uniform(-0.3, 0.3)), amp=0.15))
                F.append(dict(kind='crack', family='block', pts=along[-1], width=wid() * 0.7))
            for k in range(rows):
                t = s + rng.uniform(0.2, 1.0) * size
                while t < b - 0.2:
                    t1 = t + rng.uniform(-0.4, 0.4)                       # never square to the road, never all the way everywhere
                    a = np.interp(t, along[k - 1][:, 0], along[k - 1][:, 1]) if k > 0 else _span(P, t)[0]
                    c = np.interp(t1, along[k][:, 0], along[k][:, 1]) if k < rows - 1 else _span(P, t1)[1]
                    if rng.random() < 0.3:
                        c = a + (c - a) * rng.uniform(0.35, 0.8)
                    F.append(dict(kind='crack', family='block', pts=_wander(rng, (t, a), (t1, c), amp=0.07), width=wid() * 0.7))
                    t += size * rng.uniform(0.7, 2.2)
            s = b + ln * (1 - block) / max(block, 1e-3) * rng.uniform(0.4, 1.6)
    for f in _hand(at, ('crack', 'alligator'), 'crack'):
        if f['kind'] == 'crack':
            p = np.asarray(f['pts'], float)
            if not f.get('straight'):
                p = np.concatenate([_wander(rng, a, b, amp=0.03)[:-1] for a, b in zip(p[:-1], p[1:])] + [p[-1:]])
            f['pts'] = p
            f.setdefault('width', wid())
            f.setdefault('family', 'hand')
        else:
            f.setdefault('cell', 0.12)
            f.setdefault('amount', 1.0)
        F.append(f)
    return P._set('cracks', dict(fill=float(fill), grass=float(grass), width_mm=float(width_mm)), F)


@_rule
def patches(P, per_100m=4.0, potholes=0.5, trenches=(), over_alligator=0.4, sealed=0.35, blobs=0.5, at=(), seed=None):
    """Repairs and holes. per_100m: places mended per 100 m (in the wheel tracks and at the edges); blobs: the share
    of them mended by hand, from a shovel or a sprayer: one to four patches of no straight edge that overlap, each
    of its own age, with binder sprayed past their outline (the rest are rectangles with saw-cut edges, and round
    fills tamped by hand); potholes: open holes per 100 m (in the wheel tracks, and in the alligator cracking where
    there is some); trenches: the s of trenches cut across the whole width (or dicts); over_alligator: the share of
    the alligator areas that have been patched; sealed: the share of saw-cut patches whose edge is closed with a
    band of tar. Each patch stands a little proud or has sunk (`height`, metres), and so changes the ground:
    `write_back` gives that to a course. at: by hand, dict(kind='patch'|'fill'|'trench'|'pothole', s=, d=, length=
    (along s), width= (across d), angle=, shape='rect'|'blob'|'round', height= or depth=, tone= 0 new and dark ..
    1 old and pale). Returns the features."""
    rng = _rng(P.seed if seed is None else seed, 'patches')
    F = []

    def rect(s, d, ln, wd, **kw):
        f = dict(kind='patch', shape='rect', s=float(s), d=float(d), length=float(ln), width=float(wd), angle=float(rng.normal(0, 1.2)),
                 height=float(rng.uniform(0.003, 0.010) if rng.random() < 0.6 else -rng.uniform(0.003, 0.012)),
                 tone=float(rng.random() ** 1.7), sealed=float(rng.random() < sealed))
        f.update(kw)
        return f

    def lobes(a):
        return [(float(rng.uniform(0, a)), float(rng.uniform(0, 6.283))) for _ in range(4)]

    def inset(lo, hi, room):
        """Somewhere between lo and hi, `room` metres from either: less on a strip narrower than twice that."""
        room = min(room, (hi - lo) / 2)
        return rng.uniform(lo + room, max(lo + room, hi - room))

    def parts():
        return [(0.0, 0.0, 1.0, 1.0)] + [(float(rng.uniform(-0.6, 0.6)), float(rng.uniform(-0.5, 0.5)), float(rng.uniform(0.35, 0.8)),
                                          float(rng.uniform(0.35, 0.8))) for _ in range(int(rng.integers(1, 4)))]

    def blob(s, d, ln, wd=None):
        return dict(kind='patch', shape='blob', s=float(s), d=float(d), length=float(ln), width=float(wd or ln * rng.uniform(0.45, 0.9)),
                    angle=float(rng.uniform(-30, 30) if wd is None else rng.normal(0, 3.0)), parts=parts(), lobes=lobes(0.13),
                    height=float(rng.uniform(0.003, 0.012)), tone=float(0.75 * rng.random() ** 2.0), sealed=0.0)
    for a in P.feats('cracks', 'alligator', off=True):
        if rng.random() < over_alligator:
            ln, wd = a['length'] + rng.uniform(0.3, 1.0), a['width'] + rng.uniform(0.2, 0.6)
            F.append(blob(a['s'], a['d'], ln, wd) if (rng.random() < blobs and ln < 5.0) else rect(a['s'], a['d'], ln, wd))
    for s in _poisson(rng, P.s0, P.s1, per_100m):
        lo, hi = _span(P, s)
        r = rng.random()
        if r < 0.22:                                                      # a hole filled by hand
            ln = float(rng.uniform(0.35, 0.9))
            d = rng.choice(P.tracks) + rng.uniform(-0.2, 0.2) if P.tracks else inset(lo, hi, 0.5)
            F.append(dict(kind='fill', shape='round', s=float(s), d=float(d), length=ln, width=ln * float(rng.uniform(0.7, 1.0)),
                          angle=float(rng.uniform(0, 180)), lobes=lobes(0.12), height=float(rng.uniform(0.004, 0.014)),
                          tone=float(rng.uniform(0, 0.5)), sealed=0.0))
            continue
        ln = float(np.clip(rng.lognormal(math.log(2.2), 0.6), 0.6, 14.0))
        if r < 0.62 and P.tracks:                                         # in a wheel track
            wd = float(rng.uniform(0.7, 1.4))
            d = rng.choice(P.tracks) + rng.uniform(-0.15, 0.15)
        elif r < 0.85 and P.width is not None:                            # along an edge, out to it
            wd = float(rng.uniform(0.5, 1.6))
            side = rng.choice([-1, 1])
            d = (hi if side > 0 else lo) - side * (wd / 2 - 0.06)
        else:                                                             # half the width
            wd = (hi - lo) / 2 if P.width is not None else float(rng.uniform(1.0, 3.0))
            d = (lo + hi) / 2 + rng.choice([-1, 1]) * wd / 2 if P.width is not None else inset(lo, hi, 1.0)
        if rng.random() < blobs:                                          # the same damage mended by hand, more than once
            for _ in range(int(rng.integers(1, 5))):
                F.append(blob(s + rng.uniform(-0.5, 0.5) * min(ln, 4.0), d + rng.uniform(-0.3, 0.3) * wd,
                              float(np.clip(rng.lognormal(math.log(1.1), 0.5), 0.4, 3.0))))
        else:
            F.append(rect(s, d, ln, wd))
    for t in trenches:
        f = dict(t) if isinstance(t, dict) else dict(s=float(t))
        lo, hi = _span(P, f['s'])
        f = dict(dict(kind='trench', shape='rect', d=(lo + hi) / 2, length=float(rng.uniform(0.45, 0.9)), width=(hi - lo) + 0.4,
                      angle=float(rng.uniform(-8, 8)), height=-float(rng.uniform(0.004, 0.014)), tone=float(rng.uniform(0.15, 0.8)),
                      sealed=float(rng.random() < 0.5)), **f)
        F.append(f)
    spots = [(a['s'] + rng.uniform(-0.3, 0.3) * a['length'], a['d']) for a in P.feats('cracks', 'alligator', off=True)]
    for s in _poisson(rng, P.s0, P.s1, potholes):
        lo, hi = _span(P, s)
        if spots and rng.random() < 0.6:
            s, d = spots[int(rng.integers(len(spots)))]
        else:
            d = rng.choice(P.tracks) + rng.uniform(-0.25, 0.25) if P.tracks else inset(lo, hi, 0.5)
        ln = float(rng.uniform(0.3, 0.9))
        F.append(dict(kind='pothole', shape='round', s=float(s), d=float(d), length=ln, width=ln * float(rng.uniform(0.6, 1.0)),
                      angle=float(rng.uniform(0, 180)), lobes=lobes(0.22), depth=float(rng.uniform(0.03, 0.08))))
    for f in F:                                                           # what a rule placed has its middle on the surface
        f['s'] = float(min(max(f['s'], P.s0), P.s1))
    for f in _hand(at, ('patch', 'fill', 'trench', 'pothole'), 'patch'):
        f.setdefault('shape', 'rect' if f['kind'] in ('patch', 'trench') else 'round')
        f.setdefault('angle', 0.0)
        if f['shape'] == 'blob':
            f.setdefault('parts', parts())
            f.setdefault('lobes', lobes(0.13))
        if f['kind'] == 'pothole':
            f.setdefault('depth', 0.05)
            f.setdefault('lobes', lobes(0.22))
        else:
            f.setdefault('height', 0.006)
            f.setdefault('tone', 0.3)
            f.setdefault('sealed', 0.0)
        F.append(f)
    for f in F:
        if f['kind'] == 'pothole':
            f['height'] = -f['depth']
    return P._set('patches', dict(sealed=float(sealed)), F)


@_rule
def seams(P, share=0.4, width=0.045, patch_edges=0.0, age=0.5, at=(), seed=None):
    """Bands of tar poured along cracks (and round patches): black, smooth, shiny when new. share: the share of the
    cracks longer than a metre that are sealed (of the `cracks` layer, shown or not); width: of the band,
    metres; patch_edges: the share of the rectangular patches that get a band round them as well (besides the
    patches' own `sealed`); age 0..1: old tar is dull, dusty and cracked. at: dict(pts=[(s, d), ...], width=)."""
    rng = _rng(P.seed if seed is None else seed, 'seams')
    F = []
    for c in P.feats('cracks', 'crack', off=True):
        p = np.asarray(c['pts'], float)
        if c.get('family') == 'block' or len(p) < 3 or np.hypot(*(p[-1] - p[0])) < 1.0 or rng.random() >= share:
            continue                                                      # (nobody seals block cracking line by line)
        k = max(1, int(0.15 / max(1e-6, np.hypot(*(p[1] - p[0])))))       # the lance follows the crack loosely
        q = np.stack([np.convolve(np.pad(p[:, i], k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), mode='valid') for i in (0, 1)], 1)
        F.append(dict(kind='seam', pts=q[::max(1, k // 2)], width=float(width * rng.uniform(0.7, 1.4)), over=c.get('family', '')))
    for f in P.feats('patches', ('patch', 'trench'), off=True):
        if rng.random() < patch_edges and f.get('shape') != 'blob':
            hl, hw = f['length'] / 2 + rng.uniform(0.02, 0.08), f['width'] / 2 + rng.uniform(0.0, 0.03)
            a = math.radians(f.get('angle', 0.0))
            c = np.array([[-hl, -hw], [hl, -hw], [hl, hw], [-hl, hw], [-hl, -hw]])
            q = np.stack([f['s'] + c[:, 0] * math.cos(a) - c[:, 1] * math.sin(a), f['d'] + c[:, 0] * math.sin(a) + c[:, 1] * math.cos(a)], 1)
            F.append(dict(kind='seam', pts=q, width=float(width * rng.uniform(0.8, 1.2)), over='patch'))
    for f in _hand(at, ('seam',), 'seam'):
        f['pts'] = np.asarray(f['pts'], float)
        f.setdefault('width', width)
        F.append(f)
    return P._set('seams', dict(age=float(age)), F)


@_rule
def edges(P, breakup=0.5, drop=0.03, bites=2.0, creep=0.5, grass=0.5, stones=0.5, verge=None, shoulder=None, at=(), seed=None):
    """The edge of the paving, broken up into the verge. breakup 0..1: how frayed the line is; drop: metres the
    verge lies below the surface at the edge; bites: places per 100 m and side where a piece has broken out;
    creep 0..1: soil and green washed and grown onto the outer 0.3 m; grass, stones 0..1: tufts leaning over the
    edge and loose pieces lying along it (instances); verge: 'gravel', 'soil' or 'grass' beside the paving (the
    material covers a shoulder of `shoulder` metres and grass beyond; give the faces further out to another
    material). at: dict(kind='bite', s=, side=+1 left | -1 right, length=, depth=)."""
    if P.width is None:
        raise ValueError('this surface has no edge: give surface(..., width=) to have one')
    rng = _rng(P.seed if seed is None else seed, 'edges')
    if verge is not None:
        P.verge = verge
    if shoulder is not None:
        P.shoulder = float(shoulder)
    if P.verge not in ('gravel', 'soil', 'grass'):
        raise ValueError("verge is 'gravel', 'soil' or 'grass'")
    F = []
    for side in (-1, 1):
        for s in _poisson(rng, P.s0, P.s1, bites):
            F.append(dict(kind='bite', s=float(s), side=int(side), length=float(rng.uniform(0.4, 2.5)), depth=float(rng.uniform(0.08, 0.35))))
        for s in _poisson(rng, P.s0, P.s1, bites * 5.0 * breakup):          # and many small ones: an old edge is nibbled all along
            F.append(dict(kind='bite', s=float(s), side=int(side), length=float(rng.uniform(0.12, 0.6)), depth=float(rng.uniform(0.03, 0.11))))
    for f in _hand(at, ('bite',), 'bite'):
        f.setdefault('length', 1.0)
        f.setdefault('depth', 0.2)
        F.append(f)
    for f in F:
        f['d'] = float((P.left if f['side'] > 0 else P.right)(np.array([f['s']]))[0])
    return P._set('edges', dict(breakup=float(breakup), drop=float(drop), creep=float(creep), grass=float(grass), stones=float(stones)), F)


@_rule
def paint(P, centre='dashed', edge=False, colour='white', line_w=0.10, dash=(3.0, 9.0), inset=0.15, wear=0.5, ghost=0.0,
          arrows=(), words=(), bars=(), under_patches=True, at=(), seed=None):
    """Markings (off until called). centre: 'dashed', 'solid', 'double' or None; edge: lines `inset` metres inside
    both edges; colour: 'white' or 'yellow' (per feature: `colour=`); dash: metres on and off; wear 0..1: how far
    the paint is worn away (first where the wheels run, and from the tops of the stones first); ghost 0..1: an
    older set of dashes showing under the new ones; arrows: dict(s=, d=, shape='ahead'|'left'|'right', length=4,
    width=1.2, dir=+1); words: dict(text='SLOW', s=, d=, height=2.8, dir=+1); bars: dict(s=, d0=, d1=, width=0.3)
    (stop lines); under_patches: the patches are newer than the paint and interrupt it. at: any of these as
    dict(kind='line'|'arrow'|'word'|'bar', ...), a line as dict(kind='line', s0=, s1=, d=, width=)."""
    if centre == 'dashed' and not (dash[0] > 0 and dash[1] >= 0):
        raise ValueError('paint: dash is (metres of line above 0, metres of gap 0 or more), not %r' % (dash,))
    if line_w <= 0:
        raise ValueError('paint: line_w is above 0')
    rng = _rng(P.seed if seed is None else seed, 'paint')
    F = []
    if centre in ('dashed', 'solid', 'double'):
        for off in ((-0.09, 0.09) if centre == 'double' else (0.0,)):
            if centre == 'dashed':
                s = P.s0 + rng.uniform(0, dash[0] + dash[1])
                while s < P.s1:
                    F.append(dict(kind='line', s0=float(s), s1=float(min(P.s1, s + dash[0])), d=P.centre + off, width=line_w, colour=colour))
                    if ghost > 0 and s + dash[0] + 1.5 < P.s1:
                        F.append(dict(kind='line', s0=float(s + dash[0] + 1.5), s1=float(min(P.s1, s + 2 * dash[0] + 1.5)), d=P.centre + off + 0.07,
                                      width=line_w, colour=colour, ghost=float(ghost)))
                    s += dash[0] + dash[1]
            else:
                F.append(dict(kind='line', s0=P.s0, s1=P.s1, d=P.centre + off, width=line_w, colour=colour))
    elif centre is not None:
        raise ValueError("centre is 'dashed', 'solid', 'double' or None")
    if edge:
        if P.width is None:
            raise ValueError('edge lines need surface(..., width=)')
        for side in (-1, 1):                                              # an edge line follows the edge, piece by piece
            ss = np.arange(P.s0, P.s1, 2.0)
            e = (P.left(ss) if side > 0 else P.right(ss)) - side * inset
            for a, b in zip(ss, e):
                F.append(dict(kind='line', s0=float(a), s1=float(min(P.s1, a + 2.0)), d=float(b), width=line_w, colour=colour))
    for kind, things in (('arrow', arrows), ('word', words), ('bar', bars)):
        for f in things:
            F.append(dict(dict(f), kind=kind))
    F += _hand(at, ('line', 'arrow', 'word', 'bar'), 'line')
    for f in F:
        f.setdefault('colour', colour)
        if f['kind'] == 'line':
            f.setdefault('width', line_w)
            f.setdefault('d', P.centre)
            f['s'] = (f['s0'] + f['s1']) / 2
        elif f['kind'] == 'arrow':
            f.update(dict(dict(shape='ahead', length=4.0, width=1.2, dir=1), **f))
        elif f['kind'] == 'word':
            f.update(dict(dict(height=2.8, letter=0.45, stroke=0.12, dir=1), **f))
            f['text'] = str(f['text']).upper()
            bad = [ch for ch in f['text'] if ch != ' ' and ch not in _GLYPHS]
            if bad:
                raise ValueError('no letter %r for a word on the ground (capitals and digits only)' % bad[0])
        elif f['kind'] == 'bar':
            f.setdefault('width', 0.3)
            f['d'] = (f['d0'] + f['d1']) / 2
    return P._set('paint', dict(wear=float(wear), under_patches=bool(under_patches)), F)


@_rule
def deposits(P, gravel=(), mud=(), silt=(), leaves=0.0, grit=0.15, stones=True, needles=0.0, drag=(), at=(), seed=None):
    """What lies on the surface now, each where its cause puts it:
    gravel   fans washed across from one side (a track mouth, a bank): dict(s=, side=+1|-1, reach=3.5 (m across),
             spread=3.0 (m along), amount=1, drift=0 (m along per m across: the fall of the road)), or a number:
             fans per 100 m. Coarsest and thickest where it came on, thinning outward, swept thin where wheels run
    mud      brought out of an entrance on tyres: dict(s=, side=, length=40, dir=+1|-1|0 (which way it was driven;
             0: both), gauge=1.7, width=0.42, amount=1), or a number per 100 m. Thick across the whole width at the
             entrance, a film that thins over the length and is cleaner where later wheels run, and the lumps of
             the tread in two lines
    drag     soil pulled out of the verge where wheels cut the inside of a bend: (s0, s1, side) with side +1 for the
             left, or dict(s0=, s1=, side=, reach=0.8 (m in from the edge), amount=1); `bends(course)` gives the list
    silt     pale fine sediment where water stood: dict(s=, d=, length=, width=, amount=1), or a number per 100 m
             (then along the edges and in the wheel tracks)
    leaves   0..1: leaf litter gathered along the edges, between the wheel tracks and in clumps; needles 0..1:
             conifer needles in the same places (finer, in drifts)
    grit     0..1: loose fine stones where no wheel sweeps them away (between the tracks, along the edges)
    stones   the larger pieces as instances with shadows (gravel, clods, leaves), not only as texture
    at       any of them as dict(kind='gravel'|'mud'|'silt', ...)."""
    rng = _rng(P.seed if seed is None else seed, 'deposits')
    F = []

    def sides():
        return int(rng.choice([-1, 1]))
    for kind, given in (('gravel', gravel), ('mud', mud), ('silt', silt)):
        if isinstance(given, (int, float)):
            given = [dict(s=float(s)) for s in _poisson(rng, P.s0, P.s1, given)]
        for f in given:
            F.append(dict(dict(f), kind=kind))
    for f in drag:
        f = dict(f) if isinstance(f, dict) else dict(s0=float(f[0]), s1=float(f[1]), side=int(f[2]))
        F.append(dict(f, kind='drag'))
    F += _hand(at, ('gravel', 'mud', 'silt', 'drag'), 'gravel')
    for f in F:
        if f['kind'] == 'drag':
            f.update(dict(dict(reach=float(rng.uniform(0.6, 1.0)), amount=1.0, s=(f['s0'] + f['s1']) / 2), **f))
        elif f['kind'] == 'gravel':
            f.update(dict(dict(side=sides(), reach=float(rng.uniform(2.0, 4.5)), spread=float(rng.uniform(1.5, 4.0)), amount=1.0,
                               drift=float(rng.uniform(-0.4, 0.4))), **f))
        elif f['kind'] == 'mud':
            f.update(dict(dict(side=sides(), length=float(rng.uniform(25, 60)), dir=sides(), gauge=1.7, width=0.42, amount=1.0), **f))
        else:
            lo, hi = _span(P, f['s'])
            where = [lo + 0.25, hi - 0.25] + list(P.tracks) if P.width is not None else [rng.uniform(lo, hi)]
            f.update(dict(dict(d=float(where[int(rng.integers(len(where)))]), length=float(rng.uniform(1.0, 5.0)), width=float(rng.uniform(0.3, 0.9)),
                               amount=float(rng.uniform(0.6, 1.0))), **f))
        if 'd' not in f:
            lo, hi = _span(P, f['s'])
            f['d'] = hi if f['side'] > 0 else lo
    return P._set('deposits', dict(leaves=float(leaves), grit=float(grit), stones=bool(stones), needles=float(needles)), F)


@_rule
def marks(P, skids=0.5, rubber=(), at=(), seed=None):
    """Tyre marks. skids: braking marks per 100 m (two dark lines a track apart, 6 to 25 m long, heavier towards
    their end, starting on the wheel tracks and often running off them); rubber: [(s0, s1, strength 0..1)]: the
    wheel tracks darkened and polished by rubber over a length (a bend, the approach to a stop). at: dict(kind=
    'skid', s=, d=, length=, gauge=1.5, width=0.19, strength=0.7, veer= (m sideways over its length))."""
    rng = _rng(P.seed if seed is None else seed, 'marks')
    F = []
    for s in _poisson(rng, P.s0, P.s1, skids):
        lo, hi = _span(P, s)
        mids = [(a + b) / 2 for a, b in zip(P.tracks[:-1], P.tracks[1:]) if b - a < 2.3] or [(lo + hi) / 2]
        F.append(dict(kind='skid', s=float(s), d=float(mids[int(rng.integers(len(mids)))] + rng.uniform(-0.2, 0.2)), length=float(rng.uniform(6, 25)),
                      gauge=float(rng.uniform(1.45, 1.65)), width=float(rng.uniform(0.16, 0.24)), strength=float(rng.uniform(0.4, 0.95)),
                      veer=float(rng.normal(0, 0.35)), dir=int(rng.choice([-1, 1])), single=bool(rng.random() < 0.25)))
    for a in rubber:
        F.append(dict(kind='rubber', s0=float(a[0]), s1=float(a[1]), s=float(a[0] + a[1]) / 2, d=P.centre, strength=float(a[2]) if len(a) > 2 else 0.6))
    for f in _hand(at, ('skid', 'rubber'), 'skid'):
        if f['kind'] == 'skid':
            f.update(dict(dict(length=12.0, gauge=1.5, width=0.19, strength=0.7, veer=0.0, dir=1, single=False), **f))
        F.append(f)
    return P._set('marks', dict(), F)


def write_back(P, features=None, mark=True, water=None):
    """Everything of this surface that a wheel can feel (higher or deeper than 3 mm, or wider than 5 cm), given to a
    course (kit/course.py) in the course's own words. There is one ground, the course's: this is run when the
    course's description is written, before the simulation and before the mesh.

    features   a course description (a dict): its 'features' and 'relief' get the entries below and its 'paving'
               gets `P.block()`, from which every later reader makes the same surface (`from_block`). Or a list
               (or None): the features alone are appended to it. What was given is returned.

        patches, fills, trenches   {'kind': 'patch', 's', 'd', 'size': [along, across], 'rise', 'edge': 0.03, 'turn'}
        potholes                   {'kind': 'pothole', 's', 'd', 'size', 'rise': -depth, 'turn', 'surface': 'gravel'}
        the ruts of the kind       relief {'ruts': [d of each wheel track], 'depth', 'width', 'wander': 0.1, 'uneven':
                                   0.45, 'from', 'to'}: the course lets them wander and be deeper here, shallower
                                   there (into a list: {'kind': 'ruts', 's', 'to', 'd', 'track', 'size', 'rise'} per pair)
        the drop at a broken edge  {'kind': 'edge', 's', 'to', 'side': 'both', 'size': [length, bite], 'rise': -drop}
        mud, a gravel fan, soil    {'kind': 'patch', ..., 'surface': 'mud' | 'gravel', 'rise': a few mm}: the grip
        dragged onto a bend        of the place changes with it

    Each has a 'name' that begins with 'paving'. With `mark`, the paving remembers that the ground carries these
    shapes: it draws none of them again (its material shades only what is finer, `close_up` moves the mesh only by
    what the ground does not have), and the wear it paints runs along the mean line of the wheel tracks, within a
    hand's breadth of the ruts that the course lets wander.
    water: for a wet road, the metres of water that may stand in the holes and the ruts that are written (their
    entries get 'water', at most their own depth). Where water stands is the course's to say: it lets it out over
    the lower rim on a slope and refuses water asked for where none can stand, so leave it None (nothing is asked)
    on a steep road and write 'water' on the entries that should hold it.
    Without a course, `P.relief(s, d)` is the same change of height."""
    if water is not None and not 0.0 <= float(water) <= 1.0:
        raise ValueError('write_back: water is a depth in metres between 0 and 1, not %r' % (water,))
    spec = features if isinstance(features, dict) else None
    out = spec.setdefault('features', []) if spec is not None else (list(features) if features is not None else [])
    for f in P.features('patches'):
        size = [round(f['length'], 3), round(f['width'], 3)]
        if f['kind'] == 'pothole':
            out.append(dict(kind='pothole', s=f['s'], d=f['d'], size=size, rise=-f['depth'], turn=f.get('angle', 0.0), surface='gravel',
                            name='paving pothole'))
            if water:
                out[-1]['water'] = round(min(float(water), f['depth']), 4)
            continue
        if f.get('shape') in ('round', 'blob'):                          # a round fill as the rectangle of the same area
            size = [round(0.886 * x, 3) for x in size]
        out.append(dict(kind='patch', s=f['s'], d=f['d'], size=size, rise=f['height'], edge=0.03, turn=f.get('angle', 0.0),
                        name='paving ' + f['kind']))
    ruts, length = float(P.recipe.get('ruts', 0.0)), round(P.s1 - P.s0, 3)
    if ruts >= 0.003 and P.tracks:
        wide = round(1.556 * P.track_w, 3)                                # the course's rut of the same width at half depth
        if spec is not None:
            spec.setdefault('relief', []).append({'ruts': [round(x, 3) for x in P.tracks], 'depth': ruts, 'width': wide, 'wander': 0.1,
                                                  'uneven': 0.45, 'from': P.s0, 'to': P.s1, 'ease': 2.0})
            if water:                                                     # not to the brim: the rut's shoulders stay out of it
                spec['relief'][-1]['water'] = round(min(float(water), 0.75 * ruts), 4)
        else:
            for a, b in zip(P.tracks[0::2], P.tracks[1::2]):              # the two wheel tracks of each lane
                out.append(dict(kind='ruts', s=P.s0, to=P.s1, d=round((a + b) / 2, 3), track=round(b - a, 3), size=[length, wide], rise=-ruts,
                                name='paving ruts'))
    if P.active('edges') and P.width is not None and abs(P.centre) < 1e-6:
        par = P.layers['edges']['params']
        if par['drop'] >= 0.003:
            out.append(dict(kind='edge', s=P.s0, to=P.s1, side='both', size=[length, round(0.05 + 0.2 * par['breakup'], 3)], rise=-par['drop'],
                            edge=0.05, name='paving edge'))
    for f in P.features('deposits'):                                      # what lies thicker than 3 mm, and is slippery
        if f['kind'] == 'mud':
            lo, hi = _span(P, f['s'])
            out.append(dict(kind='patch', s=f['s'], d=round((lo + hi) / 2, 3), size=[6.0, round(hi - lo, 3)], rise=0.008, edge=0.5, surface='mud',
                            name='paving mud'))
        elif f['kind'] == 'gravel':
            out.append(dict(kind='patch', s=f['s'], d=round(f['d'] - f['side'] * f['reach'] / 2, 3), size=[round(2 * f['spread'], 3), f['reach']],
                            rise=0.006, edge=0.5, surface='gravel', name='paving gravel'))
        elif f['kind'] == 'drag':
            out.append(dict(kind='patch', s=f['s'], d=round(f['d'] - f['side'] * f['reach'] / 2, 3), size=[round(f['s1'] - f['s0'], 3), f['reach']],
                            rise=0.004, edge=0.3, surface='mud', name='paving drag'))
    if mark:
        _ground_has(P)
        if spec is not None:
            spec['paving'] = P.block()
    return spec if spec is not None else out


def _ground_has(P):
    """From now on the ground under this paving carries its large shapes: none is drawn a second time, and the wear
    is painted along the mean line of the wheel tracks (the course owns where its ruts wander)."""
    if P.written:
        return
    P.written = True
    a = P._along
    P._along = (a[0], a[1], np.zeros_like(a[2])) + tuple(a[3:])
    for name in ('deposits', 'marks'):                                    # they lie where the wheels run
        P._maps.pop(name, None)
        P._hash.pop(name, None)
    if P.material is not None:
        _build(P)


def from_block(block):
    """The `Paving` of a description (`P.block()`, a course's spec['paving']): the same surface with the same
    history, on any machine and without Blender. A builder then gives it to `surface(ground, P)`."""
    b = dict(block)
    calls, off, written = b.pop('calls', []), b.pop('off', []), b.pop('written', False)
    P = Paving(b.pop('kind'), **b)
    rules = dict(cracks=cracks, patches=patches, seams=seams, edges=edges, paint=paint, deposits=deposits, marks=marks)
    for name, kw in calls:
        rules[name](P, **kw)
    for name in off:
        P.off(name)
    if written:
        _ground_has(P)
    return P


def bends(course, radius=150.0, step=2.0, least=6.0):
    """The bends of a course tighter than `radius` metres, as [(s0, s1, side)] with side +1 where the inside of the
    bend is on the left: what `deposits(P, drag=...)` takes."""
    s = np.arange(0.0, float(course.length), step)
    k = np.asarray(course.at(s).curv, float)
    out, a = [], None
    for i in range(len(s)):
        on = abs(k[i]) > 1.0 / radius
        if a is not None and (not on or k[i] * k[a] < 0 or i == len(s) - 1):
            if s[i] - s[a] >= least:
                out.append((float(s[a]), float(s[i]), 1 if k[a] > 0 else -1))
            a = None
        if on and a is None:
            a = i
    return out


# ---------------------------------------------------------------- the maps of each layer, drawn from its features
def _noise2(rng, g, wavelength):
    """Smooth random values 0..1 over the whole raster, with blobs of about `wavelength` metres."""
    step = max(1, int(round(wavelength / g.cell)))
    ky, kx = g.ny // step + 3, g.nx // step + 3
    k = rng.random((ky, kx)).astype(np.float32)
    y, x = (np.arange(g.ny) + 0.5) / step, (np.arange(g.nx) + 0.5) / step
    j, i = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = (y - j).astype(np.float32), (x - i).astype(np.float32)
    fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None, :]
    a = k[j][:, i] * (1 - fx) + k[j][:, i + 1] * fx
    b = k[j + 1][:, i] * (1 - fx) + k[j + 1][:, i + 1] * fx
    return a * (1 - fy) + b * fy


def _inward(P, g):
    """Metres inside the nearer edge for every cell (negative on the verge); None where the surface has no edge."""
    if P.width is None:
        return None
    S = g.s0 + (np.arange(g.nx) + 0.5) * g.cell
    D = (g.d0 + (np.arange(g.ny) + 0.5) * g.cell)[:, None]
    return np.minimum(P.left(S)[None, :] - D, D - P.right(S)[None, :]).astype(np.float32)


def _maps_cracks(P):
    g = P.grid
    reach = max(0.04, 2.5 * g.cell)
    vx, vy, wid, dist = _lines_field(g, [(f['pts'], f['width']) for f in P.feats('cracks', 'crack')], reach)
    far = ~np.isfinite(dist)
    vx[far], vy[far] = reach, reach
    area = g.zeros()
    for f in P.feats('cracks', 'alligator'):
        w = g.window(f['s'] - f['length'] / 2 - 0.5, f['s'] + f['length'] / 2 + 0.5, f['d'] - f['width'] / 2 - 0.5, f['d'] + f['width'] / 2 + 0.5)
        if w is not None:
            q = _sd_shape(w[1], w[2], dict(f, shape='rect', angle=0.0))
            area[w[0]] = np.maximum(area[w[0]], f['amount'] * np.clip(0.5 - q / 0.3, 0, 1))
    return dict(vx=vx, vy=vy, width=wid, area=area, reach=np.float32(reach))


def _maps_patches(P):
    g = P.grid
    R = max(0.125, 4 * g.cell)
    sd, tone, hgt, seal = g.zeros(R), g.zeros(), g.zeros(), g.zeros()
    hsd, hdep = g.zeros(R), g.zeros()
    for f in P.feats('patches'):
        m = max(f['length'], f['width']) * 0.75 + R + 0.1
        w = g.window(f['s'] - m, f['s'] + m, f['d'] - m, f['d'] + m)
        if w is None:
            continue
        sl = w[0]
        q = _sd_shape(w[1], w[2], f).astype(np.float32)
        if f['kind'] == 'pothole':
            near = q < hsd[sl]
            hsd[sl] = np.where(near, q, hsd[sl])
            hdep[sl] = np.where(near, f['depth'], hdep[sl])
            continue
        cur = sd[sl]
        inside = q < 0
        own = inside | ((cur >= 0) & (q < cur))                           # in the new patch, or nearest to it outside all
        # a newer patch hides the older edge beneath it; beside it, the nearer of the two edges counts
        sd[sl] = np.where(inside, q, np.where(cur < 0, -np.minimum(-cur, q), np.minimum(cur, q)))
        tone[sl] = np.where(own, f['tone'], tone[sl])
        hgt[sl] = np.where(own, f['height'], hgt[sl])
        seal[sl] = np.where(own, 0.5 if f.get('shape') == 'blob' else f.get('sealed', 0.0), seal[sl])   # how its edge was made
    # the pictures hold heights as shares of a range: 30 mm and 120 mm as before, more where a repair or a hole needs it
    return dict(sd=np.clip(sd, -R, R), tone=tone, height=hgt, sealed=seal, hole_sd=np.clip(hsd, -R, R), hole_depth=hdep, reach=np.float32(R),
                rise_range=np.float32(max(0.03, float(np.abs(hgt).max()) if hgt.size else 0.0)),
                depth_range=np.float32(max(0.12, float(hdep.max()) if hdep.size else 0.0)))


def _maps_seams(P):
    g = P.grid
    reach = max(0.10, 2.5 * g.cell)
    vx, vy, wid, dist = _lines_field(g, [(f['pts'], f['width']) for f in P.feats('seams')], reach)
    far = ~np.isfinite(dist)
    vx[far], vy[far] = reach, reach
    return dict(vx=vx, vy=vy, width=wid, reach=np.float32(reach))


def _maps_edges(P):
    """The two edge lines along s (the d of each), with the bites taken out and a slow wander."""
    rng = _rng(P.seed, 'edges', 1)
    n = int(min(8192, max(64, (P.s1 - P.s0) / 0.05)))
    s = P.s0 + (np.arange(n) + 0.5) * (P.s1 - P.s0) / n
    k, x = float(P.layers['edges']['params']['breakup']), s - P.s0

    def wavy():                                                           # laid by eye, then worn back by wheels and frost
        return (0.02 + 0.06 * k) * _wave(rng, x, 9.0) + 0.045 * k * _wave(rng, x, 2.1) + 0.02 * k * _wave(rng, x, 0.55)
    left = P.left(s) + wavy()
    right = P.right(s) + wavy()
    for f in P.feats('edges', 'bite'):
        cut = f['depth'] * np.sqrt(np.clip(1 - ((s - f['s']) / (f['length'] / 2)) ** 2, 0, 1))
        if f['side'] > 0:
            left = left - cut
        else:
            right = right + cut
    return dict(left=left.astype(np.float32), right=right.astype(np.float32))


def _word_strokes(f):
    """The strokes of a word as lines in (s, d): read by someone who travels in `dir` (their left is +d)."""
    out, n = [], len(f['text'])
    gap = f['letter'] * 0.5
    x0 = -(n * f['letter'] + (n - 1) * gap) / 2
    for i, ch in enumerate(f['text']):
        for stroke in _GLYPHS.get(ch, ()):
            p = np.asarray(stroke, float)
            x = x0 + i * (f['letter'] + gap) + p[:, 0] / 4.0 * f['letter']
            y = p[:, 1] / 6.0 * f['height']
            out.append(np.stack([f['s'] + f['dir'] * y, f['d'] - f['dir'] * x], 1))
    return out


def _maps_paint(P):
    g = P.grid
    R = max(0.05, 2.5 * g.cell)
    sd, col, ghost = g.zeros(R), g.zeros(), g.zeros()

    def lay(w, q, f):
        if f.get('ghost'):
            ghost[w[0]] = np.maximum(ghost[w[0]], f['ghost'] * np.clip(0.5 - q / (1.5 * g.cell), 0, 1))
            return
        near = q < sd[w[0]]
        sd[w[0]] = np.where(near, q, sd[w[0]])
        col[w[0]] = np.where(near, 1.0 if f.get('colour') == 'yellow' else 0.0, col[w[0]])
    strokes = []
    for f in P.feats('paint'):
        if f['kind'] in ('line', 'bar'):
            hl = (f['s1'] - f['s0']) / 2 if f['kind'] == 'line' else f['width'] / 2
            hw = f['width'] / 2 if f['kind'] == 'line' else (f['d1'] - f['d0']) / 2
            w = g.window(f['s'] - hl - R, f['s'] + hl + R, f['d'] - hw - R, f['d'] + hw + R)
            if w is not None:
                lay(w, _sd_shape(w[1], w[2], dict(s=f['s'], d=f['d'], length=2 * hl, width=2 * hw)).astype(np.float32), f)
        elif f['kind'] == 'arrow':
            p = np.asarray(_ARROWS[f['shape']], float)
            pts = np.stack([f['s'] + f['dir'] * p[:, 1] * f['length'], f['d'] - f['dir'] * p[:, 0] * f['width']], 1)
            w = g.window(pts[:, 0].min() - R, pts[:, 0].max() + R, pts[:, 1].min() - R, pts[:, 1].max() + R)
            if w is not None:
                lay(w, _sd_polygon(w[1], w[2], pts).astype(np.float32), f)
        elif f['kind'] == 'word':
            strokes += [(p, f['stroke'] / 2) for p in _word_strokes(f)]
    if strokes:
        reach = max(h for _, h in strokes) + R
        _, _, half, dist = _lines_field(g, strokes, reach)
        q = np.where(np.isfinite(dist), dist - half, R).astype(np.float32)
        near = q < sd
        sd = np.where(near, q, sd)
        yel = any(f.get('colour') == 'yellow' for f in P.feats('paint', 'word'))
        col = np.where(near, 1.0 if yel else 0.0, col).astype(np.float32)
    return dict(sd=np.clip(sd, -R, R), colour=col, ghost=ghost, reach=np.float32(R))


def _maps_deposits(P):
    g, par = P.grid, P.layers['deposits']['params']
    rng = _rng(P.seed, 'deposits', 1)
    D = (g.d0 + (np.arange(g.ny) + 0.5) * g.cell)
    S = (g.s0 + (np.arange(g.nx) + 0.5) * g.cell)
    wear, mid = P.wear_at(S[None, :], D[:, None]).astype(np.float32), P.between(D)[:, None].astype(np.float32)
    inw = _inward(P, g)
    gravel, mud, litter, silt = g.zeros(), g.zeros(), g.zeros(), g.zeros()
    lines = []
    for f in P.feats('deposits'):
        if f['kind'] == 'gravel':
            ext = 2.5 * f['spread'] + abs(f['drift']) * f['reach'] * 2
            w = g.window(f['s'] - ext, f['s'] + ext, g.d0, g.d1)
            if w is None:
                continue
            u = (f['d'] - w[2]) * f['side']                               # metres across, from the edge it came over
            up = np.maximum(u, 0)
            a = f['amount'] * np.exp(-up / (0.7 * f['reach'])) * np.exp(-((w[1] - f['s'] - f['drift'] * up) / (0.35 * f['spread'] + 0.25 * up)) ** 2)
            gravel[w[0]] = np.maximum(gravel[w[0]], a * np.clip(1 + u / 1.0, 0, 1))
        elif f['kind'] == 'mud':
            t = np.arange(0.0, f['length'], 0.25)
            side_tracks = sorted(P.tracks, reverse=f['side'] > 0)[:2]
            lane = float(np.mean(side_tracks)) if len(P.tracks) >= 4 else P.centre
            start = f['d'] + f['side'] * 0.8
            dc = lane + (start - lane) * np.exp(-(t / 3.2) ** 2)
            amt = f['amount'] * np.exp(-t / (0.35 * f['length'])) * (0.7 + 0.3 * (np.sin(t * 2 * np.pi / 0.9 + 1.3) > -0.3))
            ways = (1, -1) if f['dir'] == 0 else (f['dir'],)
            for way in ways:                                              # the lumps of the tyres that brought it
                for off in (-f['gauge'] / 2, f['gauge'] / 2):
                    p = np.stack([f['s'] + way * t, dc + off], 1)
                    lines += [(p[k:k + 2], (float(amt[k]), f['width'] / 2)) for k in range(len(t) - 1)]
            w = g.window(f['s'] - (f['length'] if -1 in ways else 6.0), f['s'] + (f['length'] if 1 in ways else 6.0), g.d0, g.d1)
            if w is not None:                                             # a film over the whole width, thinning along the way;
                t = w[1] - f['s']                                         # later wheels have cleaned two lines through it
                t = np.where(t >= 0, t * (1.0 if 1 in ways else 8.0), -t * (1.0 if -1 in ways else 8.0))
                film = 0.6 * f['amount'] * np.exp(-t / (0.3 * f['length']))
                mud[w[0]] = np.maximum(mud[w[0]], film * (1 - 0.7 * P.wear_at(w[1], w[2]) * np.clip(t / 8.0, 0, 1)))
            w = g.window(f['s'] - 6, f['s'] + 6, g.d0, g.d1)
            if w is not None:                                             # the apron at the entrance itself
                mud[w[0]] = np.maximum(mud[w[0]], 0.95 * f['amount'] * np.exp(-((w[1] - f['s']) / 2.6) ** 2 - ((w[2] - start) / 4.0) ** 2))
        elif f['kind'] == 'drag':
            w = g.window(f['s0'] - 1, f['s1'] + 1, g.d0, g.d1)
            if w is not None:                                             # most at the apex, against the inside edge
                edge = P.left(w[1]) if f['side'] > 0 else P.right(w[1])
                inn = (edge - w[2]) * f['side']
                run = np.clip(np.sin(np.pi * np.clip((w[1] - f['s0']) / max(1e-3, f['s1'] - f['s0']), 0, 1)), 0, 1) ** 0.6
                a = f['amount'] * run * np.exp(-np.maximum(inn, 0) / (0.45 * f['reach'])) * (inn > -0.3)
                mud[w[0]] = np.maximum(mud[w[0]], 0.85 * a)
                gravel[w[0]] = np.maximum(gravel[w[0]], 0.45 * a)
        elif f['kind'] == 'silt':
            m = max(f['length'], f['width']) / 2 + 0.4
            w = g.window(f['s'] - m, f['s'] + m, f['d'] - m, f['d'] + m)
            if w is not None:
                q = _sd_shape(w[1], w[2], dict(f, shape='round'))
                silt[w[0]] = np.maximum(silt[w[0]], f['amount'] * np.clip(0.3 - q / 0.5, 0, 1))
    if lines:
        hw = max(h for _, (_, h) in lines)
        _, _, val, dist = _lines_field(g, [(p, v[0]) for p, v in lines], hw + 0.05)
        mud = np.maximum(mud, np.where(np.isfinite(dist), val * np.clip((hw + 0.03 - dist) / 0.06, 0, 1), 0)).astype(np.float32)
    n1 = _noise2(rng, g, 0.6)
    gravel = gravel * (1 - 0.75 * wear) * (0.55 + 0.45 * n1)
    mud = mud * (0.75 + 0.25 * _noise2(rng, g, 0.3))
    band = np.exp(-np.maximum(inw, 0) / 0.3) if inw is not None else g.zeros()
    if par['grit'] > 0:
        gravel = np.maximum(gravel, par['grit'] * np.clip(0.6 * mid + band, 0, 1) * _noise2(rng, g, 1.5) ** 1.5)
    amount = max(par['leaves'], par['needles'])
    if amount > 0:
        n2, n3 = _noise2(rng, g, 2.5), _noise2(rng, g, 0.7)
        wide = np.exp(-np.maximum(inw, 0) / 0.5) if inw is not None else g.zeros()
        lit = wide * (0.3 + 0.7 * n2) + 0.2 * mid * n3 + 0.3 * np.clip((n2 * n3 - 0.45) * 6, 0, 1)
        litter = np.clip(amount * lit * (1 - 0.6 * wear) * 1.3, 0, 1).astype(np.float32)
    return dict(gravel=np.clip(gravel, 0, 1).astype(np.float32), mud=np.clip(mud, 0, 1).astype(np.float32), litter=litter,
                silt=np.clip(silt, 0, 1).astype(np.float32))


def _maps_marks(P):
    g = P.grid
    rub, lines = g.zeros(), []
    for f in P.feats('marks'):
        if f['kind'] == 'skid':
            t = np.arange(0.0, f['length'] + 0.2, 0.2)
            dc = f['d'] + f['veer'] * (t / f['length']) ** 2
            amt = f['strength'] * (0.35 + 0.65 * t / f['length'])
            for off in ((0.0,) if f['single'] else (-f['gauge'] / 2, f['gauge'] / 2)):
                p = np.stack([f['s'] + f['dir'] * t, dc + off], 1)
                lines += [(p[k:k + 2], (float(amt[k]), f['width'] / 2)) for k in range(len(t) - 1)]
        elif f['kind'] == 'rubber':
            w = g.window(f['s0'], f['s1'], g.d0, g.d1)
            if w is not None:
                ends = np.clip(np.minimum(w[1] - f['s0'], f['s1'] - w[1]) / 5.0, 0, 1)
                rub[w[0]] = np.maximum(rub[w[0]], f['strength'] * P.wear_at(w[1], w[2]) * ends)
    if lines:
        hw = max(h for _, (_, h) in lines)
        _, _, val, dist = _lines_field(g, [(p, v[0]) for p, v in lines], hw + 0.04)
        rub = np.maximum(rub, np.where(np.isfinite(dist), val * np.clip((hw + 0.015 - dist) / 0.03, 0, 1), 0)).astype(np.float32)
    return dict(rubber=rub)


_MAPS = dict(cracks=_maps_cracks, patches=_maps_patches, seams=_maps_seams, edges=_maps_edges, paint=_maps_paint,
             deposits=_maps_deposits, marks=_maps_marks)


def _draw(rng, g, amount, per_m2, cap=300000):
    """Points (s, d) drawn where a map says how much: `per_m2` of them where the map is 1."""
    p = np.asarray(amount, np.float64).ravel()
    total = float(p.sum())
    n = int(min(cap, rng.poisson(total * per_m2 * g.cell ** 2))) if total > 0 else 0
    if n == 0:
        return np.zeros(0), np.zeros(0)
    k = rng.choice(p.size, n, p=p / total)
    return (g.s0 + (k % g.nx + rng.random(n)) * g.cell, g.d0 + (k // g.nx + rng.random(n)) * g.cell)


def points(P):
    """The table of loose things that lie or grow on the surface, per kind of thing: {'stones' | 'clods' | 'leaves'
    | 'needles' | 'tufts': dict(s, d, size (metres), spin (radians), var (which shape))}. From the layers that are
    on; the same seed gives the same table. The picture shows exactly these."""
    out = {}

    def add(kind, s, d, size, rng):
        if len(s):
            t = out.setdefault(kind, dict(s=[], d=[], size=[], spin=[], var=[]))
            t['s'].append(s), t['d'].append(d), t['size'].append(size)
            t['spin'].append(rng.uniform(0, 2 * np.pi, len(s))), t['var'].append(rng.integers(0, 8, len(s)))
    g = P.grid
    if P.active('deposits'):
        rng, m, par = _rng(P.seed, 'scatter', 1), P.maps('deposits'), P.layers['deposits']['params']
        if par['stones']:
            s, d = _draw(rng, g, np.clip(m['gravel'] * 1.4 - 0.15, 0, 1), 420.0)
            big = 0.006 + 0.011 * g.sample(m['gravel'], s, d)             # the coarsest lie where it came on
            add('stones', s, d, np.clip(big * rng.lognormal(0.0, 0.45, len(s)), 0.004, 0.06), rng)
            s, d = _draw(rng, g, np.clip(m['mud'] * 1.5 - 0.6, 0, 1), 60.0)
            add('clods', s, d, np.clip(rng.lognormal(math.log(0.02), 0.5, len(s)), 0.008, 0.07), rng)
            s, d = _draw(rng, g, np.clip(m['mud'] * 1.2 - 0.15, 0, 1), 45.0)   # stones came with the mud: wheels throw them aside
            keep = rng.random(len(s)) > P.wear_at(s, d)
            add('stones', s[keep], d[keep], np.clip(rng.lognormal(math.log(0.010), 0.45, int(keep.sum())), 0.005, 0.022), rng)
            if par['leaves'] > 0:
                s, d = _draw(rng, g, m['litter'] * par['leaves'] / max(par['leaves'], par['needles']), 30.0)
                add('leaves', s, d, rng.uniform(0.03, 0.07, len(s)), rng)
            if par['needles'] > 0:
                s, d = _draw(rng, g, m['litter'] * par['needles'] / max(par['leaves'], par['needles']), 140.0)
                add('needles', s, d, rng.uniform(0.05, 0.09, len(s)), rng)
    if P.active('patches'):
        rng = _rng(P.seed, 'scatter', 2)
        for f in P.feats('patches', 'pothole'):                           # broken pieces in and round a hole
            n = int(rng.integers(25, 60))
            r = f['length'] / 2 * rng.uniform(0.2, 1.7, n) ** 0.8
            a = rng.uniform(0, 2 * np.pi, n)
            add('stones', f['s'] + r * np.cos(a), f['d'] + r * np.sin(a) * f['width'] / f['length'], np.clip(rng.lognormal(math.log(0.016), 0.5, n), 0.006, 0.06), rng)
    if P.active('edges'):
        rng, par, m = _rng(P.seed, 'scatter', 3), P.layers['edges']['params'], P.maps('edges')
        L = P.s1 - P.s0
        for side, line in ((1, m['left']), (-1, m['right'])):
            x = np.arange(len(line))
            n = int(rng.poisson(L * 22 * par['grass']))
            s = rng.uniform(P.s0, P.s1, n)
            e = np.interp((s - P.s0) / L * len(line) - 0.5, x, line)
            clump = 0.35 + 0.65 * (_wave(rng, s - P.s0, 2.5) > -0.2)       # grass comes in runs, not evenly
            keep = rng.random(n) < clump
            off = np.abs(rng.normal(0.05, 0.16, n)) - 0.04                 # mostly just outside, a few on the surface
            add('tufts', s[keep], (e + side * off)[keep], rng.uniform(0.05, 0.22, n)[keep] * (0.6 + 0.4 * clump[keep]), rng)
            reach = (P.d1 - line.max() if side > 0 else line.min() - P.d0)  # beyond the shoulder the verge is grown over
            start = 0.05 if P.verge == 'grass' else P.shoulder
            if reach > start:
                n = int(min(400000, rng.poisson(L * (reach - start) * 110 * par['grass'])))
                s = rng.uniform(P.s0, P.s1, n)
                e = np.interp((s - P.s0) / L * len(line) - 0.5, x, line)
                off = start + (reach - start) * rng.random(n) + rng.normal(0, 0.08, n)
                add('tufts', s, e + side * off, rng.uniform(0.08, 0.3, n) * (0.5 + 0.5 * rng.random(n)), rng)
            n = int(rng.poisson(L * 30 * par['stones']))
            s = rng.uniform(P.s0, P.s1, n)
            e = np.interp((s - P.s0) / L * len(line) - 0.5, x, line)
            add('stones', s, e + side * rng.normal(0.02, 0.09, n), np.clip(rng.lognormal(math.log(0.014), 0.55, n), 0.006, 0.07), rng)
    if P.active('cracks') and P.layers['cracks']['params']['grass'] > 0:
        rng, par = _rng(P.seed, 'scatter', 4), P.layers['cracks']['params']
        for f in P.feats('cracks', 'crack'):
            p = np.asarray(f['pts'], float)
            if f['width'] < 0.004 or len(p) < 4:
                continue
            n = int(rng.poisson(len(p) * 0.04 * 9 * par['grass'] * par['fill']))
            k = rng.integers(0, len(p), n)
            run = _wave(rng, k * 0.04, 1.2) > 0.1                          # in runs, where soil has gathered
            add('tufts', p[k, 0][run], p[k, 1][run] + rng.normal(0, 0.004, n)[run], rng.uniform(0.03, 0.10, n)[run], rng)
    if P.kind == 'dirt_track' or (P.kind in ('gravel', 'setts') and P.recipe.get('grass', 0) > 0):
        rng = _rng(P.seed, 'scatter', 5)
        d, _, _, _, alt = P.profile(g.ny)
        dens = np.clip(alt[:, None] * 1.3 - 0.35, 0, 1) * _noise2(rng, g, 0.8)
        s, dd = _draw(rng, g, dens, 160.0 if P.kind == 'dirt_track' else 25.0 * P.recipe.get('grass', 0))
        add('tufts', s, dd, rng.uniform(0.05, 0.2, len(s)), rng)
    if P.kind == 'gravel':                                                # wheels pack the tracks and throw the loose
        rng = _rng(P.seed, 'scatter', 6)                                  # stones between and beside them: a flat
        d, _, _, _, alt = P.profile(g.ny)                                 # picture of them gives the road away
        dens = np.clip((alt[:, None] - 0.22) / 0.42, 0, 1) * _noise2(rng, g, 1.1)
        s, dd = _draw(rng, g, dens, 320.0)
        add('stones', s, dd, np.clip(rng.lognormal(math.log(0.010), 0.55, len(s)), 0.005, 0.045), rng)
    for kind, t in out.items():
        for k in t:
            t[k] = np.concatenate(t[k])
        # a stone lies a little sunk into what it lies on (its shape is 0.35 to 0.7 of its size high, so its middle
        # is still above the surface); everything else stands or lies on the surface
        t['lift'] = 0.12 * t['size'] if kind in ('stones', 'clods') else np.zeros(len(t['s']))
    return out


# ================================================================ Blender: pictures, the material, the instances
def _bpy():
    import bpy
    return bpy


def _assets():
    import os
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import assets
    return assets


def _stats(name):
    """Mean colour (linear) and (median, 2 %, 98 %) of the height map of a set: from the table, or measured once."""
    if name not in _STATS:
        A, bpy = _assets(), _bpy()
        out = []
        for key, space in (('color', 'sRGB'), ('disp', 'Non-Color')):
            im = A.image(A.info(name)['files'][key], space)
            a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(-1, 4)[::7, :3].astype(np.float64)
            if key == 'color':
                lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
                out.append(tuple(float(x) for x in lin.mean(0)))
            else:
                out.append(tuple(float(np.percentile(a[:, 0], q)) for q in (50, 2, 98)))
        _STATS[name] = tuple(out)
    return _STATS[name]


def _mine(P, what, key):
    """The data block this surface made under `key` (None: none, or it is gone). Another builder's block that only
    has the same name is never taken for it: a name being free in one list of the file says nothing about the others."""
    ref = P._own.get((what, key))
    try:
        return ref if ref is not None and ref.name else None
    except ReferenceError:                                                # removed from the file since
        return None


def _picture(name, rgba, is_float=False, stamp=''):
    """A picture made here (not loaded from anywhere), packed so that it travels inside the saved file. Blender
    adds a number to the name when another picture has it."""
    bpy = _bpy()
    h, w = rgba.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=True, float_buffer=is_float, is_data=True)
    im.alpha_mode = 'CHANNEL_PACKED'
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.ascontiguousarray(rgba, np.float32).ravel())
    im.pack()
    if im.packed_file is None:
        raise RuntimeError('paving: the picture %s could not be packed into the file' % name)
    im['paving'] = stamp                                               # what it shows, for `signature`
    return im


_OWNER = dict(profile='base', stretch='base', along='base', edge='edges', cracks='cracks', patches='patches', holes='patches', seams='seams',
              paint='paint', deposits='deposits', marks='marks')


def _mid(P):
    return np.array([(P.s0 + P.s1) / 2])


def _encode(P, key):
    """One map as a picture: (values [j, i, 4], whether it holds real numbers instead of 0..1)."""
    if key == 'profile':
        _, wear, mid, h, alt = P.profile()
        return np.stack([wear, mid, h, alt], 1)[None, :, :], True
    if key == 'along':                                                    # two rows: ruts, wander, strength; bleeding right and left
        a = np.ones((2, len(P._along[0]), 4), np.float32)
        a[0, :, 0], a[0, :, 1], a[0, :, 2] = P._along[1], P._along[2], P._along[3]
        a[1, :, 0], a[1, :, 1] = P._along[4], P._along[5]
        return a, True
    if key == 'stretch':
        n = int(min(16384, max(16, math.ceil((P.s1 - P.s0) / 0.01))))
        s = P.s0 + (np.arange(n) + 0.5) * (P.s1 - P.s0) / n
        a = np.ones((P.laid, n, 4), np.float32)
        for lane, st in enumerate(P.stretches):
            k = np.searchsorted([c for c, _, _ in st], s, side='right') - 1
            a[lane, :, 0] = np.array([t for _, t, _ in st])[k] * 0.5 + 0.5
            a[lane, :, 1] = np.array([x for _, _, x in st])[k]
        return a, False
    m = P.maps(_OWNER[key])
    if key == 'edge':
        a = np.ones((1, len(m['left']), 4), np.float32)                   # small numbers keep their precision in the file
        a[0, :, 0], a[0, :, 1] = m['left'] - P.left(_mid(P))[0], m['right'] - P.right(_mid(P))[0]
        return a, True
    r = float(m['reach']) if 'reach' in m else 1.0
    if key == 'cracks':
        ch = [0.5 + m['vx'] / (2 * r), 0.5 + m['vy'] / (2 * r), m['width'] / 0.02, m['area']]
    elif key == 'seams':
        ch = [0.5 + m['vx'] / (2 * r), 0.5 + m['vy'] / (2 * r), m['width'] / 2 / 0.08, np.ones_like(m['vx'])]
    elif key == 'patches':
        ch = [0.5 - m['sd'] / (2 * r), m['tone'], 0.5 + m['height'] / (2 * float(m['rise_range'])), m['sealed']]
    elif key == 'holes':
        ch = [0.5 - m['hole_sd'] / (2 * r), m['hole_depth'] / float(m['depth_range']), np.zeros_like(m['sd']), np.ones_like(m['sd'])]
    elif key == 'paint':
        ch = [0.5 - m['sd'] / (2 * r), m['colour'], np.zeros_like(m['sd']), m['ghost']]
    elif key == 'deposits':
        ch = [m['gravel'], m['mud'], m['litter'], m['silt']]
    elif key == 'marks':
        ch = [m['rubber'], np.zeros_like(m['rubber']), np.zeros_like(m['rubber']), np.ones_like(m['rubber'])]
    return np.clip(np.stack(ch, -1), 0, 1), False


def _img(P, key):
    """The picture of a map in the file; made again only when its layer changed."""
    bpy = _bpy()
    name = '%s_%s' % (P.name, key)
    owner = _OWNER[key]
    stamp = P.digest(owner) if owner != 'base' else hashlib.sha256(repr((P.kind, P.seed, P.tracks, P.track_w, P.stretches, P.recipe.get('ruts'), P.recipe.get('bleed'), P.d0, P.d1, P.s0, P.s1, P.written)).encode()).hexdigest()
    im = _mine(P, 'image', key)
    if im is not None and P._stamp.get(key) == stamp:
        return im
    rgba, is_float = _encode(P, key)
    if im is not None:                                                    # its own older picture of this map
        bpy.data.images.remove(im)
    P._stamp[key] = stamp
    P._own['image', key] = _picture(name, rgba, is_float, stamp)
    return P._own['image', key]


class _Tree:
    """Writes nodes into a material's tree: every node is named PAVE_<group>_<number>, so that what a layer made
    can be found, compared and counted."""

    def __init__(self, nt):
        self.bpy, self.nt, self.group, self.count, self.cache = _bpy(), nt, 'in', {}, {}

    def use(self, group):
        self.group = group
        self.count.setdefault(group, 0)

    def new(self, kind, **props):
        n = self.nt.nodes.new(kind)
        self.count[self.group] = k = self.count.get(self.group, 0) + 1
        n.name = n.label = '%s%s_%03d' % (PREFIX, self.group, k)
        n.location = (list(self.count).index(self.group) * 420, -k * 34)
        for a, v in props.items():
            setattr(n, a, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, self.bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif isinstance(v, (tuple, list)):
            n = len(sock.default_value)
            sock.default_value = (tuple(float(x) for x in v) + (1.0,) * n)[:n]
        else:
            sock.default_value = float(v)

    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.new('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        self.put(n.inputs[0], fac), self.put(n.inputs[2], a), self.put(n.inputs[3], b)
        return n.outputs[0]

    def mixc(self, fac, a, b, blend='MIX', clamp=True):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=clamp, clamp_result=False)
        self.put(n.inputs[0], fac), self.put(n.inputs[6], a), self.put(n.inputs[7], b)
        return n.outputs[2]

    def step(self, v, e0, e1):
        """0 at e0, 1 at e1, smooth between (e0 may be the larger: then it falls)."""
        n = self.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        self.put(n.inputs['Value'], v)
        n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = min(e0, e1), max(e0, e1)
        n.inputs['To Min'].default_value, n.inputs['To Max'].default_value = (0.0, 1.0) if e0 < e1 else (1.0, 0.0)
        return n.outputs[0]

    def ramp(self, v, centre, width):
        """0..1 across `width` about `centre` (either may be a socket): a sharp but not aliased edge."""
        d = self.m('SUBTRACT', v, centre)
        if isinstance(width, (int, float)):
            return self.m('MULTIPLY_ADD', d, 1.0 / width, 0.5, clamp=True)
        return self.m('ADD', self.m('DIVIDE', d, width), 0.5, clamp=True)

    def noise(self, vec, scale, detail=2.0, rough=0.5, colour=False, dims='2D'):
        n = self.new('ShaderNodeTexNoise', noise_dimensions=dims)
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, rough
        self.put(n.inputs['Vector'], vec)
        return n.outputs[1 if colour else 0]

    def voronoi(self, vec, scale, feature='F1', dims='2D', randomness=1.0, w=None):
        n = self.new('ShaderNodeTexVoronoi', voronoi_dimensions=dims, feature=feature)
        n.inputs['Scale'].default_value, n.inputs['Randomness'].default_value = scale, randomness
        if vec is not None:
            self.put(n.inputs['Vector'], vec)
        if w is not None:
            self.put(n.inputs['W'], w)
        return n

    def image(self, img, vec, interp='Linear', ext='REPEAT'):
        n = self.new('ShaderNodeTexImage', interpolation=interp, extension=ext)
        n.image = img
        self.put(n.inputs['Vector'], vec)
        return n

    def sep(self, vec):
        n = self.new('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], vec)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z=0.0):
        n = self.new('ShaderNodeCombineXYZ')
        self.put(n.inputs[0], x), self.put(n.inputs[1], y), self.put(n.inputs[2], z)
        return n.outputs[0]

    def vm(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a), self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n.outputs[0]

    def mapping(self, vec, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        n = self.new('ShaderNodeMapping', vector_type='POINT')
        n.inputs['Location'].default_value, n.inputs['Rotation'].default_value, n.inputs['Scale'].default_value = loc, rot, scale
        self.put(n.inputs['Vector'], vec)
        return n.outputs[0]

    def const(self, v):
        if isinstance(v, self.bpy.types.NodeSocket):
            return v
        if isinstance(v, (tuple, list)):
            n = self.new('ShaderNodeRGB')
            n.outputs[0].default_value = (tuple(v) + (1.0,))[:4]
        else:
            n = self.new('ShaderNodeValue')
            n.outputs[0].default_value = float(v)
        return n.outputs[0]

    def close(self, ch):
        """The results of a stage pass through named points (PAVE_<stage>_out_<channel>): the next stage links to
        them, so its own nodes and links are the same whichever stage came before."""
        out = {}
        for k in CHANNELS:
            r = self.nt.nodes.new('NodeReroute')
            r.name = r.label = '%s%s_out_%s' % (PREFIX, self.group, k)
            r.location = (list(self.count).index(self.group) * 420 + 300, -CHANNELS.index(k) * 30)
            self.nt.links.new(self.const(ch[k]), r.inputs[0])
            out[k] = r.outputs[0]
        return out


def _matter(T, key, spec, xy, seed=0, group=None, tone=None):
    """One stuff as nodes: its sets mixed, normalised and brought to its tone. Returns {'col', 'h' (about -0.5..0.5:
    the height of the photograph), 'relief' (metres), 'rough'}. Built once per tree and key."""
    ck = group or 'mat_' + key
    if ck in T.cache:
        return T.cache[ck]
    keep, A = T.group, _assets()
    T.use(ck)
    cols, hs = [], []
    for i, (name, size, rot) in enumerate(spec['sets']):
        mean, (med, lo, hi) = _stats(name)
        files = A.info(name)['files']
        k = seed + sum(ord(c) for c in ck)                                # the same stuff, whichever layer asks for it first
        off = ((k * 0.371 + i * 0.613 + 0.13) % 1.0, (k * 0.733 + i * 0.291 + 0.41) % 1.0, 0.0)
        mp = T.mapping(xy, off, (0.0, 0.0, math.radians(rot)), (1.0 / size, 1.0 / size, 1.0))
        c = T.image(A.image(files['color'], 'sRGB'), mp).outputs['Color']
        h = T.image(A.image(files['disp'], 'Non-Color'), mp).outputs['Color']
        cols.append(T.vm('MULTIPLY', c, tuple(1.0 / max(1e-3, x) for x in mean)))
        hs.append(T.m('MULTIPLY', T.m('SUBTRACT', h, med), 1.0 / max(1e-3, hi - lo)))
    col, h = cols[0], hs[0]
    if len(cols) > 1:                                                     # blobs of one in the other; the taller stones come through
        n = T.noise(xy, 1.0 / spec['mix'], 2.0)
        f = T.m('ADD', T.m('MULTIPLY_ADD', T.m('SUBTRACT', n, 0.5), 3.5, 0.5), T.m('MULTIPLY', T.m('SUBTRACT', hs[1], hs[0]), 1.2), clamp=True)
        col, h = T.mixc(f, cols[0], cols[1]), T.mix(f, hs[0], hs[1])
    hsv = T.new('ShaderNodeHueSaturation')
    hsv.inputs['Saturation'].default_value = spec['sat']
    T.put(hsv.inputs['Color'], col)
    col = T.mixc(spec['contrast'], (1.0, 1.0, 1.0), hsv.outputs[0], clamp=False)
    col = T.vm('MULTIPLY', col, tuple(tone or spec['tone']))
    T.cache[ck] = dict(col=col, h=h, relief=spec['relief'] / 1000.0, rough=spec['rough'])
    T.use(keep)
    return T.cache[ck]


def _stage_in(T, P):
    """What every stage reads: s and d, the plan position, the place in the maps, the distance from the camera, two
    small random shifts for ragged edges, and the lanes across d."""
    T.use('in')
    g = P.grid
    s = T.new('ShaderNodeAttribute', attribute_name='s').outputs['Fac']
    d = T.new('ShaderNodeAttribute', attribute_name='d').outputs['Fac']
    sd = T.comb(s, d)
    x, y, _ = T.sep(T.new('ShaderNodeNewGeometry').outputs['Position'])
    xy = T.comb(x, y)
    L, W = g.s1 - g.s0, g.d1 - g.d0
    uv = T.mapping(sd, (-g.s0 / L, -g.d0 / W, 0.0), (0, 0, 0), (1.0 / L, 1.0 / W, 1.0))
    far = T.step(T.new('ShaderNodeCameraData').outputs['View Distance'], P.far[0], P.far[1])
    w1 = T.vm('SUBTRACT', T.noise(xy, 28.0, 2.0, colour=True), (0.5, 0.5, 0.5))
    w2 = T.vm('SUBTRACT', T.noise(xy, 150.0, 1.0, colour=True), (0.5, 0.5, 0.5))
    # the lanes wander along the way and are not equally strong everywhere (the same numbers as P.wander, P.along)
    u = T.sep(uv)[0]
    al = _rgb(T, T.image(_img(P, 'along'), T.comb(u, 0.25), 'Linear', 'EXTEND').outputs['Color'])
    bl = _rgb(T, T.image(_img(P, 'along'), T.comb(u, 0.75), 'Linear', 'EXTEND').outputs['Color'])
    pv = T.m('DIVIDE', T.m('SUBTRACT', T.m('SUBTRACT', d, al[1]), g.d0), P.d1 - P.d0)
    pr = T.image(_img(P, 'profile'), T.comb(pv, 0.5), 'Linear', 'EXTEND')
    cs = T.new('ShaderNodeSeparateColor')
    T.put(cs.inputs[0], pr.outputs['Color'])
    strong = T.m('MULTIPLY', al[2], T.m('MULTIPLY_ADD', T.noise(T.vm('MULTIPLY', sd, (1 / 9.0, 1 / 2.0, 0.0)), 1.0, 2.0), 0.7, 0.65))
    bleed = T.m('MULTIPLY', T.mix(T.m('GREATER_THAN', d, P.centre), bl[0], bl[1]), cs.outputs[0])
    return dict(s=s, d=d, sd=sd, xy=xy, uv=uv, far=far, w1=w1, w2=w2, wear=T.m('MULTIPLY', cs.outputs[0], strong, clamp=True),
                mid=cs.outputs[1], hmac=cs.outputs[2], alt=pr.outputs['Alpha'], L=L, W=W, rut=al[0], bleed=bleed)


def _rgb(T, col):
    n = T.new('ShaderNodeSeparateColor')
    T.put(n.inputs[0], col)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def _warp(T, I, a, b=0.0):
    """The place in the maps, shifted by a metres of the coarse and b metres of the fine random shift."""
    w = T.vm('SCALE', I['w1'], scale=2.0 * a)
    if b:
        w = T.vm('ADD', w, T.vm('SCALE', I['w2'], scale=2.0 * b))
    return T.vm('ADD', I['uv'], T.vm('MULTIPLY', w, (1.0 / I['L'], 1.0 / I['W'], 0.0)))


def _cav(T, P, ch):
    """0..1: 1 in the pits of the surface as it is at this stage, 0 on the tops of its stones."""
    return T.m('MULTIPLY_ADD', ch['hd'], -1.0 / (1.6 * P.recipe['main']['relief'] / 1000.0), 0.5, clamp=True)


def _slabs(T, P, I):
    """Concrete is cast in slabs: the distance to the nearest joint and three random numbers per slab."""
    ln, wd = P.recipe['slabs']
    d0 = P.d0
    if P.width is not None:
        full = float(np.mean(P.half(np.array([P.s0, P.s1]))) * 2)
        wd, d0 = full / max(1, round(full / wd)), P.centre - full / 2
    a, b = T.m('DIVIDE', I['s'], ln), T.m('DIVIDE', T.m('SUBTRACT', I['d'], d0), wd)
    ia, ib = T.m('FLOOR', a), T.m('FLOOR', b)
    ds = T.m('MULTIPLY', T.m('SUBTRACT', 0.5, T.m('ABSOLUTE', T.m('SUBTRACT', T.m('SUBTRACT', a, ia), 0.5))), ln)
    dd = T.m('MULTIPLY', T.m('SUBTRACT', 0.5, T.m('ABSOLUTE', T.m('SUBTRACT', T.m('SUBTRACT', b, ib), 0.5))), wd)
    rnd = T.new('ShaderNodeTexWhiteNoise', noise_dimensions='2D')
    T.put(rnd.inputs['Vector'], T.comb(ia, ib))
    r = _rgb(T, rnd.outputs['Color'])
    return dict(dj=T.m('MINIMUM', ds, dd), r=r, shift=T.comb(T.m('MULTIPLY', r[1], 9.0), T.m('MULTIPLY', r[2], 7.0)),
                tone=T.m('MULTIPLY_ADD', r[0], 0.16, 0.92))


def _setts(T, P, I):
    """Setts are laid in rows across the way, each stone of its own length: the distance to the nearest joint, three
    random numbers per stone and the place within the stone."""
    row, stone = P.recipe['setts']
    sw = T.m('MULTIPLY_ADD', T.noise(T.vm('MULTIPLY', I['sd'], (0.7, 2.0, 0.0)), 1.0, 1.0), 0.03, I['s'])
    a = T.m('DIVIDE', sw, row)
    ia = T.m('FLOOR', a)
    fa = T.m('SUBTRACT', a, ia)
    rr = T.new('ShaderNodeTexWhiteNoise', noise_dimensions='1D')
    T.put(rr.inputs['W'], ia)
    w = T.m('MULTIPLY_ADD', rr.outputs['Value'], 37.0, T.m('DIVIDE', I['d'], stone))
    v1 = T.voronoi(None, 1.0, 'F1', '1D', 0.7, w=w)
    v2 = T.voronoi(None, 1.0, 'DISTANCE_TO_EDGE', '1D', 0.7, w=w)
    dd = T.m('MULTIPLY', v2.outputs['Distance'], stone)
    ds = T.m('MULTIPLY', T.m('SUBTRACT', 0.5, T.m('ABSOLUTE', T.m('SUBTRACT', fa, 0.5))), row)
    r = _rgb(T, v1.outputs['Color'])
    return dict(dj=T.m('MINIMUM', ds, dd), r=r, lx=T.m('MULTIPLY', T.m('SUBTRACT', w, v1.outputs['W']), stone),
                ly=T.m('MULTIPLY', T.m('SUBTRACT', fa, 0.5), row), shift=T.comb(T.m('MULTIPLY', r[0], 5.0), T.m('MULTIPLY', r[1], 5.0)),
                tone=T.m('MULTIPLY_ADD', T.m('POWER', r[2], 1.5), 0.7, 0.7))


def _stage_base(T, P, I):
    """The surface as it was laid and as traffic left it: the kind's stuff under slow changes of tone, in stretches
    along s and lanes across d."""
    T.use('base')
    rc, xy, sd, wear, mid = P.recipe, I['xy'], I['sd'], I['wear'], I['mid']
    u = T.sep(I['uv'])[0]
    lane = T.m('MULTIPLY_ADD', T.m('GREATER_THAN', I['d'], P.centre), 0.5, 0.25) if P.laid > 1 else 0.5
    st = _rgb(T, T.image(_img(P, 'stretch'), T.comb(u, lane), 'Closest', 'EXTEND').outputs['Color'])
    xym = T.vm('ADD', xy, T.vm('SCALE', (37.0, 17.0, 0.0), scale=st[1]))    # every stretch its own piece of the photographs
    unit = _slabs(T, P, I) if 'slabs' in rc else (_setts(T, P, I) if 'setts' in rc else None)
    if unit:
        xym = T.vm('ADD', xym, unit['shift'])
    main = _matter(T, 'main', rc['main'], xym, P.seed)
    n1 = T.noise(T.vm('MULTIPLY', sd, (1 / 45.0, 1 / 2.5, 0.0)), 1.0, 2.0)     # streaks along the way
    n2 = T.noise(xy, 1 / 6.0, 3.0)                                             # blotches
    v = T.m('MULTIPLY_ADD', n1, 2 * rc['streak'], 1.0 - rc['streak'])
    v = T.m('MULTIPLY_ADD', n2, 2 * rc['macro'], T.m('SUBTRACT', v, rc['macro']))
    v = T.m('MULTIPLY_ADD', T.m('SUBTRACT', T.noise(xy, 1 / 1.7, 3.0), 0.5), 1.2 * rc['macro'], v)   # and clouds of a stride or two
    if rc['stretch_tone']:
        v = T.m('MULTIPLY_ADD', st[0], 2 * rc['stretch_tone'], T.m('SUBTRACT', v, rc['stretch_tone']))
    v = T.m('MULTIPLY_ADD', wear, rc['wear'][0], v)
    v = T.m('MULTIPLY_ADD', mid, rc['mid'][0], v)
    if unit:
        v = T.m('MULTIPLY', v, unit['tone'])
    col = T.vm('SCALE', main['col'], scale=v)
    rough = T.m('MULTIPLY_ADD', main['h'], -0.25, main['rough'])               # the tops of the stones are the smoother part
    rough = T.m('MULTIPLY_ADD', wear, rc['wear'][1], rough)
    rough = T.m('MULTIPLY_ADD', mid, rc['mid'][1], rough)
    rough = T.m('MULTIPLY_ADD', T.m('SUBTRACT', n2, 0.5), 0.12, rough)
    hd = T.m('MULTIPLY', T.m('MULTIPLY', main['h'], main['relief']), T.mix(wear, 1.0, rc['wear'][2]))
    hm = lanes = T.m('MULTIPLY', I['hmac'], I['rut'])                         # ruts are not equally deep everywhere
    void, seal = 0.0, 0.0
    if rc.get('bleed'):
        # bleeding: the binder has risen round the stones of a wheel track, first in the pits, then over everything:
        # a black band, smooth and shining, in streaks along the way
        bn = T.noise(T.vm('MULTIPLY', sd, (1 / 1.8, 1 / 0.4, 0.0)), 1.0, 3.0)
        fine = T.noise(T.vm('MULTIPLY', sd, (1 / 0.35, 1 / 0.05, 0.0)), 1.0, 3.0)   # tyres draw it out in thin streaks
        b = T.m('ADD', I['bleed'], T.m('MULTIPLY_ADD', bn, 0.7, -0.35))
        b = T.step(T.m('MULTIPLY_ADD', T.m('SUBTRACT', fine, 0.5), 0.55, b), 0.42, 0.62)
        fill = T.m('MULTIPLY', b, T.m('MULTIPLY_ADD', main['h'], -1.0, 1.0), clamp=True)
        col = T.mixc(fill, col, T.vm('SCALE', (0.034, 0.034, 0.036), scale=T.m('MULTIPLY_ADD', n2, 0.5, 0.75)))
        rough = T.mix(fill, rough, 0.3)
        hd = T.m('MULTIPLY', hd, T.m('MULTIPLY_ADD', fill, -0.85, 1.0))
        seal = T.m('MULTIPLY', fill, 0.9)
    if rc.get('alt') and unit is None:                                         # the second stuff across the lanes
        alt = _matter(T, rc['alt'], MATTERS[rc['alt']], xy, P.seed)
        a = T.m('ADD', T.m('MULTIPLY_ADD', T.m('SUBTRACT', T.noise(xy, 1 / 0.45, 3.0), 0.5), 0.7, I['alt']), T.m('MULTIPLY_ADD', T.noise(xy, 1 / 3.0, 2.0), 0.5, -0.25))
        mask = T.step(T.m('MULTIPLY_ADD', T.m('SUBTRACT', alt['h'], main['h']), 0.5, a), 0.38, 0.62)
        col = T.mixc(mask, col, T.vm('SCALE', alt['col'], scale=T.m('MULTIPLY_ADD', n2, 0.3, 0.85)))
        rough = T.mix(mask, rough, alt['rough'])
        hd = T.mix(mask, hd, T.m('MULTIPLY', alt['h'], alt['relief']))
    if 'slabs' in rc:
        spall = T.m('MULTIPLY', T.step(T.noise(xy, 9.0, 2.0), 0.6, 0.8), 0.025)   # here and there a slab's edge has broken off
        joint = T.step(T.m('SUBTRACT', unit['dj'], spall), 0.007, 0.004)
        stain = T.m('MULTIPLY', T.m('MULTIPLY', T.step(unit['dj'], 0.3, 0.0), T.m('MULTIPLY_ADD', n2, 0.8, 0.2)), 0.38)
        col = T.mixc(joint, T.vm('SCALE', col, scale=T.m('SUBTRACT', 1.0, stain)), (0.022, 0.02, 0.018))
        rough = T.mix(joint, rough, 0.7)
        tine = T.m('MULTIPLY', T.m('SUBTRACT', T.noise(T.vm('MULTIPLY', sd, (160.0, 3.0, 0.0)), 1.0, 1.0), 0.5), T.mix(wear, 0.0007, 0.0002))
        hd = T.m('SUBTRACT', T.m('ADD', hd, tine), T.m('MULTIPLY_ADD', joint, 0.006, T.m('MULTIPLY', T.step(unit['dj'], 0.025, 0.006), 0.0015)))
        hm = T.m('MULTIPLY_ADD', T.m('SUBTRACT', unit['r'][0], 0.5), 0.004, hm)   # slabs settle apart: a step at the joint
        void, seal = joint, T.m('MULTIPLY', joint, 0.6)
    if 'setts' in rc:
        top = T.step(unit['dj'], 0.003, 0.010)                                 # 0 in the joint, 1 on the stone
        dome = T.m('SUBTRACT', 1.0, T.m('POWER', T.m('SUBTRACT', 1.0, T.m('MULTIPLY', unit['dj'], 1 / 0.04, clamp=True)), 2.0))
        soil = _matter(T, rc['alt'], MATTERS[rc['alt']], xy, P.seed)
        moss = T.m('MULTIPLY', T.step(T.noise(xy, 0.8, 2.0), 0.45, 0.7), T.m('SUBTRACT', 1.0, wear, clamp=True))
        warm = T.mixc(T.step(unit['r'][0], 0.72, 0.8), (1.0, 1.0, 1.0), (1.18, 0.93, 0.8))    # one stone in four from another quarry
        col = T.vm('MULTIPLY', col, warm)
        col = T.mixc(top, T.mixc(moss, T.vm('SCALE', soil['col'], scale=0.45), (0.03, 0.045, 0.014)), col)
        rough = T.mix(top, 0.92, T.m('MULTIPLY_ADD', dome, -0.12, T.m('ADD', rough, 0.06)))   # the crown of a stone is the polished part
        tilt = T.m('ADD', T.m('MULTIPLY', unit['lx'], T.m('MULTIPLY_ADD', unit['r'][0], 0.10, -0.05)),
                   T.m('MULTIPLY', unit['ly'], T.m('MULTIPLY_ADD', unit['r'][1], 0.12, -0.06)))
        hm = T.m('ADD', hm, T.m('ADD', T.m('MULTIPLY', dome, T.m('MULTIPLY_ADD', unit['r'][2], 0.008, 0.014)), T.m('MULTIPLY', top, tilt)))
        hd = T.mix(top, T.m('MULTIPLY', soil['h'], soil['relief'] * 0.4), hd)
        void = T.m('SUBTRACT', 1.0, top)
    hold = T.m('MULTIPLY', wear, 0.7 if rc.get('ruts', 0) > 0 else 0.35)
    I['main'], I['tonev'] = main, v
    return dict(col=col, rough=rough, hm=hm, hd=hd, void=void, seal=seal, hold=hold, hw=lanes)


def _vec_lookup(T, tex, reach):
    """From a vector map: the distance to the nearest line, and the blue channel (that line's own number)."""
    r, g, b = _rgb(T, tex.outputs['Color'])
    vx, vy = T.m('MULTIPLY_ADD', r, 2 * reach, -reach), T.m('MULTIPLY_ADD', g, 2 * reach, -reach)
    return T.m('SQRT', T.m('ADD', T.m('MULTIPLY', vx, vx), T.m('MULTIPLY', vy, vy))), b


def _stage_cracks(T, P, I, ch):
    par, reach = P.layers['cracks']['params'], float(P.maps('cracks')['reach'])
    xy = I['xy']
    tex = T.image(_img(P, 'cracks'), _warp(T, I, 0.012, 0.003), 'Linear', 'EXTEND')
    dist, b = _vec_lookup(T, tex, reach)
    half = T.m('MULTIPLY', b, 0.01)                                           # half the crack's width, metres
    core = T.m('MULTIPLY', T.m('SUBTRACT', 1.0, T.ramp(dist, half, 0.0012)), T.m('GREATER_THAN', b, 0.03))
    worn = T.m('MULTIPLY', T.m('MULTIPLY', T.m('SUBTRACT', 1.0, T.ramp(dist, T.m('ADD', half, 0.008), 0.016)), T.m('GREATER_THAN', b, 0.03)),
               T.noise(xy, 40.0, 2.0))                                       # the lips of a crack ravel
    # alligator cracking: small pieces, each a little loose
    wxy = T.vm('ADD', T.vm('MULTIPLY', xy, (1.0, 1.35, 0.0)), T.vm('SCALE', I['w1'], scale=0.05))
    ve = T.voronoi(wxy, 1 / 0.12, 'DISTANCE_TO_EDGE')
    vc = _rgb(T, T.voronoi(wxy, 1 / 0.12, 'F1').outputs['Color'])
    area = T.step(T.m('MULTIPLY_ADD', T.m('SUBTRACT', T.noise(xy, 2.5, 2.0), 0.5), 0.5, tex.outputs['Alpha']), 0.33, 0.5)
    acore = T.m('MULTIPLY', T.step(T.m('MULTIPLY', ve.outputs['Distance'], 0.12), 0.0045, 0.0015), area)
    allc = T.m('MAXIMUM', core, acore)
    soil = T.m('MULTIPLY', T.step(T.noise(xy, 3.0, 2.0), 1.0 - par['fill'] - 0.1, 1.0 - par['fill'] + 0.1), allc)
    dark = T.mixc(soil, (0.010, 0.010, 0.011), (0.075, 0.058, 0.04))
    col = T.vm('SCALE', ch['col'], scale=T.m('SUBTRACT', T.m('MULTIPLY_ADD', T.m('MULTIPLY', area, T.m('SUBTRACT', vc[0], 0.5)), 0.14, 1.0), T.m('MULTIPLY', worn, 0.22)))
    return dict(col=T.mixc(allc, col, dark), rough=T.mix(allc, T.m('MULTIPLY_ADD', worn, 0.06, ch['rough']), 0.95),
                hm=T.m('MULTIPLY_ADD', T.m('MULTIPLY', area, T.m('SUBTRACT', vc[1], 0.5)), 0.004, ch['hm']),
                hd=T.m('SUBTRACT', ch['hd'], T.m('MULTIPLY', allc, T.mix(soil, 0.008, 0.002))),
                void=T.m('MAXIMUM', ch['void'], T.m('MULTIPLY', allc, T.m('MULTIPLY_ADD', soil, -0.7, 1.0))), seal=ch['seal'],
                hold=T.m('MAXIMUM', ch['hold'], T.m('MULTIPLY', area, 0.5)), hw=ch['hw'])


def _tar(T, I, ch, band, age):
    """Tar over the surface where `band` is 1: black, smooth, shiny; dull, dusty and a little paler when old."""
    n = T.noise(I['xy'], 60.0, 2.0)
    col = T.mixc(band, ch['col'], T.vm('SCALE', (0.006 + 0.03 * age, 0.006 + 0.03 * age, 0.007 + 0.029 * age), scale=T.m('MULTIPLY_ADD', n, 0.6, 0.7)))
    rough = T.mix(band, ch['rough'], T.m('MULTIPLY_ADD', n, 0.16, 0.2 + 0.45 * age))
    hd = T.mix(band, ch['hd'], T.m('MULTIPLY_ADD', ch['hd'], 0.15, 0.0015))
    return dict(ch, col=col, rough=rough, hd=hd, void=T.m('MULTIPLY', ch['void'], T.m('SUBTRACT', 1.0, band)), seal=T.m('MAXIMUM', ch['seal'], band))


def _stage_patches(T, P, I, ch):
    R = float(P.maps('patches')['reach'])
    rise, deep = float(P.maps('patches')['rise_range']), float(P.maps('patches')['depth_range'])
    xy, rc = I['xy'], P.recipe
    tex = T.image(_img(P, 'patches'), _warp(T, I, 0.006, 0.0015), 'Linear', 'EXTEND')
    r, g, b = _rgb(T, tex.outputs['Color'])
    style = tex.outputs['Alpha']                                              # 0 saw-cut, 0.5 laid by hand, 1 saw-cut and sealed
    sealm, cutm = T.step(style, 0.7, 0.8), T.step(style, 0.3, 0.2)
    blobm = T.m('SUBTRACT', T.m('SUBTRACT', 1.0, cutm), sealm, clamp=True)
    sd = T.m('MULTIPLY_ADD', r, -2 * R, R)                                    # metres to the patch edge, negative inside
    sd = T.m('ADD', sd, T.m('MULTIPLY', blobm, T.m('MULTIPLY_ADD', T.noise(xy, 24.0, 3.0), 0.06, -0.03)))   # a shovel leaves a ragged outline
    inside = T.m('SUBTRACT', 1.0, T.ramp(sd, 0.0, 0.003))
    batch = g                                                                 # one number per patch: which piece of the photographs
    g = T.m('ADD', g, T.m('MULTIPLY_ADD', T.noise(xy, 1 / 0.9, 3.0), 0.5, -0.25), clamp=True)   # one batch is not one tone
    # the patch is another batch of the same kind of stuff: its own piece of the photographs, its own age
    spec = dict(rc['main'], sets=[(n, sz * 0.8, rot + 71) for n, sz, rot in reversed(rc['main']['sets'])])
    pm = _matter(T, 'patch', spec, T.vm('ADD', xy, T.vm('SCALE', (23.0, 11.0, 0.0), scale=batch)), P.seed, group='patches', tone=(1.0, 1.0, 1.0))
    old = tuple(min(0.3, 1.2 * x) for x in rc['main']['tone'])
    new = (0.03, 0.031, 0.034) if P.kind.startswith('asphalt') else tuple(0.55 * x for x in rc['main']['tone'])
    pcol = T.vm('MULTIPLY', pm['col'], T.mixc(g, new, old))
    col = T.mixc(inside, ch['col'], pcol)
    rough = T.mix(inside, ch['rough'], T.m('MULTIPLY_ADD', pm['h'], -0.25, T.mix(g, 0.6, rc['main']['rough'])))
    hd = T.mix(inside, ch['hd'], T.m('MULTIPLY', pm['h'], pm['relief'] * 0.7))
    feather = T.mix(blobm, 1.0, T.step(sd, 0.0, -0.06))                       # laid by hand, it thins out towards its edge
    ph = T.m('MULTIPLY', T.m('MULTIPLY', inside, feather), T.m('MULTIPLY_ADD', b, 2 * rise, -rise))   # proud or sunk, on top of the lane's shape
    hm, hw = T.m('ADD', ch['hm'], ph), T.m('ADD', ch['hw'], ph)
    cut = T.m('MULTIPLY', T.step(T.m('ABSOLUTE', sd), 0.003, 0.0012), cutm)   # the saw cut, open
    col = T.mixc(T.m('MULTIPLY', cut, 0.85), col, (0.012, 0.012, 0.012))
    void = T.m('MAXIMUM', T.m('MULTIPLY', ch['void'], T.m('SUBTRACT', 1.0, inside)), cut)
    out = dict(col=col, rough=rough, hm=hm, hw=hw, hd=T.m('MULTIPLY_ADD', cut, -0.004, hd), void=void, seal=ch['seal'],
               hold=T.m('MAXIMUM', ch['hold'], T.m('MULTIPLY', inside, T.step(b, 0.5, 0.5 - 0.009 / (2 * rise)))))
    wide = T.m('MULTIPLY_ADD', T.noise(xy, 14.0, 2.0), 0.03, 0.02)
    band = T.m('MULTIPLY', T.m('SUBTRACT', 1.0, T.ramp(T.m('ABSOLUTE', sd), wide, 0.006)), sealm)
    out = _tar(T, I, out, band, 0.4)
    # round a patch laid by hand the binder was sprayed past its outline: a dark, smoother rim on the old surface
    halo = T.m('MULTIPLY', T.m('MULTIPLY', T.m('MULTIPLY', blobm, T.step(sd, 0.11, 0.0)), T.m('SUBTRACT', 1.0, inside)),
               T.m('MULTIPLY_ADD', T.noise(xy, 9.0, 3.0), 1.1, 0.15, clamp=True))
    out.update(col=T.mixc(T.m('MULTIPLY', halo, 0.65), out['col'], (0.016, 0.016, 0.017)), rough=T.m('MULTIPLY_ADD', halo, -0.2, out['rough']),
               seal=T.m('MAXIMUM', out['seal'], T.m('MULTIPLY', halo, 0.6)))
    # potholes: a broken rim, the base course showing, loose pieces
    hx = T.image(_img(P, 'holes'), _warp(T, I, 0.022, 0.006), 'Linear', 'EXTEND')
    hr, hg, _ = _rgb(T, hx.outputs['Color'])
    hs = T.m('MULTIPLY_ADD', hr, -2 * R, R)
    hole = T.m('SUBTRACT', 1.0, T.ramp(hs, 0.0, 0.004))
    bowl = T.m('POWER', T.m('MULTIPLY', hs, -1.0 / 0.07, clamp=True), 0.7)
    base = _matter(T, 'base', MATTERS['base'], xy, P.seed)
    ring = T.m('MULTIPLY', T.step(hs, 0.11, 0.0), T.m('SUBTRACT', 1.0, hole))  # the surface round a hole is cracked
    rc_ = T.m('MULTIPLY', T.step(T.m('MULTIPLY', T.voronoi(T.vm('ADD', xy, T.vm('SCALE', I['w1'], scale=0.03)), 1 / 0.055, 'DISTANCE_TO_EDGE').outputs['Distance'], 0.055), 0.003, 0.001), ring)
    rim = T.m('MULTIPLY', hole, T.step(hs, -0.02, 0.0))
    col = T.mixc(hole, T.mixc(rc_, out['col'], (0.012, 0.012, 0.012)), T.vm('SCALE', base['col'], scale=T.m('MULTIPLY_ADD', bowl, -0.3, 1.0)))
    col = T.mixc(T.m('MULTIPLY', rim, 0.6), col, (0.02, 0.02, 0.02))
    dug = T.m('MULTIPLY', T.m('MULTIPLY', hg, deep), T.m('MULTIPLY', bowl, hole))
    out.update(col=col, rough=T.mix(hole, out['rough'], 0.9), hm=T.m('SUBTRACT', out['hm'], dug), hw=T.m('SUBTRACT', out['hw'], dug),
               hd=T.mix(hole, T.m('MULTIPLY_ADD', rc_, -0.004, out['hd']), T.m('MULTIPLY', base['h'], base['relief'])),
               void=T.m('MAXIMUM', T.m('MULTIPLY', out['void'], T.m('SUBTRACT', 1.0, hole)), rc_),
               seal=T.m('MULTIPLY', out['seal'], T.m('SUBTRACT', 1.0, hole)), hold=T.m('MAXIMUM', out['hold'], hole))
    return out


def _stage_seams(T, P, I, ch):
    reach = float(P.maps('seams')['reach'])
    tex = T.image(_img(P, 'seams'), _warp(T, I, 0.006), 'Linear', 'EXTEND')
    dist, b = _vec_lookup(T, tex, reach)
    half = T.m('MULTIPLY', T.m('MULTIPLY', b, 0.08), T.m('MULTIPLY_ADD', T.noise(I['xy'], 14.0, 2.0), 0.7, 0.65))   # poured by hand: never even
    band = T.m('MULTIPLY', T.m('SUBTRACT', 1.0, T.ramp(dist, half, 0.005)), T.m('GREATER_THAN', b, 0.05))
    return _tar(T, I, ch, band, P.layers['seams']['params']['age'])


def _stage_paint(T, P, I, ch):
    par, R = P.layers['paint']['params'], float(P.maps('paint')['reach'])
    xy = I['xy']
    tex = T.image(_img(P, 'paint'), _warp(T, I, 0.0, 0.002), 'Linear', 'EXTEND')
    r, g, _ = _rgb(T, tex.outputs['Color'])
    inside = T.m('SUBTRACT', 1.0, T.ramp(T.m('MULTIPLY_ADD', r, -2 * R, R), 0.0, 0.003))
    cav = _cav(T, P, ch)
    # worn first where the wheels run, and from the tops of the stones first: paint stays longest in the pits
    local = T.m('MULTIPLY', T.m('MULTIPLY_ADD', I['wear'], 0.45, 0.4), T.m('MULTIPLY_ADD', T.noise(xy, 0.8, 2.0), 0.6, 0.7))
    stay = T.m('ADD', T.m('MULTIPLY', cav, 0.5), T.m('MULTIPLY', T.noise(xy, 55.0, 3.0), 0.5))
    keep = T.ramp(stay, T.m('MULTIPLY_ADD', local, par['wear'] * 1.25, -0.12), 0.3)
    pm = T.m('MULTIPLY', T.m('MULTIPLY', inside, keep), T.m('SUBTRACT', 1.0, ch['void'], clamp=True))
    pcol = T.vm('SCALE', T.mixc(g, (0.60, 0.60, 0.56), (0.55, 0.37, 0.05)), scale=T.m('MULTIPLY_ADD', cav, -0.25, 1.0))
    ghost = T.m('MULTIPLY', T.m('MULTIPLY', tex.outputs['Alpha'], T.m('SUBTRACT', 1.0, pm)), T.m('MULTIPLY_ADD', T.noise(xy, 30.0, 2.0), 0.8, 0.2))
    col = T.mixc(pm, T.vm('SCALE', ch['col'], scale=T.m('MULTIPLY_ADD', ghost, 0.16, 1.0)), pcol)
    return dict(ch, col=col, rough=T.mix(pm, T.m('MULTIPLY_ADD', ghost, -0.05, ch['rough']), 0.46),
                hd=T.mix(pm, ch['hd'], T.m('MULTIPLY_ADD', ch['hd'], 0.5, 0.0012)), seal=T.m('MAXIMUM', ch['seal'], T.m('MULTIPLY', pm, 0.8)))


def _stage_marks(T, P, I, ch):
    amount = _rgb(T, T.image(_img(P, 'marks'), I['uv'], 'Linear', 'EXTEND').outputs['Color'])[0]
    streak = T.m('MULTIPLY_ADD', T.noise(T.vm('MULTIPLY', I['sd'], (1.5, 45.0, 0.0)), 1.0, 2.0), 0.6, 0.45, clamp=True)   # the lines of the tread
    m = T.m('MULTIPLY', T.m('MULTIPLY', amount, streak), T.m('MULTIPLY_ADD', _cav(T, P, ch), -0.5, 1.0))   # rubber sits on the tops
    return dict(ch, col=T.mixc(T.m('MULTIPLY', m, 0.85), ch['col'], (0.012, 0.012, 0.012)), rough=T.m('MULTIPLY_ADD', m, -0.12, ch['rough']))


def _stage_deposits(T, P, I, ch):
    xy = I['xy']
    tex = T.image(_img(P, 'deposits'), _warp(T, I, 0.02), 'Linear', 'EXTEND')
    gravel, mud, litter = _rgb(T, tex.outputs['Color'])
    silt, cav, n = tex.outputs['Alpha'], _cav(T, P, ch), T.noise(xy, 9.0, 3.0)
    col, rough, hd, hold = ch['col'], ch['rough'], ch['hd'], T.m('MAXIMUM', ch['hold'], silt)
    # silt, left where water stood: pale, flat, cracked where it lies thick; a film of it in the pits around
    thick = T.step(T.m('ADD', T.m('MULTIPLY_ADD', T.m('SUBTRACT', cav, 0.5), 0.6, T.m('MULTIPLY', silt, 0.8)), T.m('MULTIPLY_ADD', T.noise(xy, 1.7, 3.0), 0.7, -0.35)), 0.42, 0.62)
    sc = T.vm('SCALE', (0.21, 0.19, 0.155), scale=T.m('MULTIPLY_ADD', n, 0.3, 0.85))
    dry = T.m('MULTIPLY', T.step(T.m('MULTIPLY', T.voronoi(xy, 1 / 0.04, 'DISTANCE_TO_EDGE').outputs['Distance'], 0.04), 0.002, 0.0008), T.step(silt, 0.6, 0.9))
    col = T.mixc(T.m('MAXIMUM', thick, T.m('MULTIPLY', T.m('MULTIPLY', silt, cav), 0.8, clamp=True)), col, T.mixc(dry, sc, (0.09, 0.075, 0.055)))
    rough, hd = T.mix(thick, rough, 0.9), T.mix(thick, hd, T.m('MULTIPLY', dry, -0.001))
    # mud: a film in the pits where it is thin, its own lumps where it is thick
    mu = _matter(T, 'mud', MATTERS['mud'], xy, P.seed)
    mt = T.step(T.m('ADD', T.m('MULTIPLY_ADD', mu['h'], 0.5, mud), T.m('MULTIPLY_ADD', cav, 0.4, -0.2)), 0.45, 0.6)
    col = T.mixc(T.m('MULTIPLY', T.m('MULTIPLY', mud, 2.2, clamp=True), T.m('MULTIPLY_ADD', cav, 0.6, 0.32)), col, (0.115, 0.082, 0.05))
    col, rough = T.mixc(mt, col, mu['col']), T.mix(mt, rough, T.m('MULTIPLY_ADD', mu['h'], -0.2, mu['rough']))
    hd = T.mix(mt, hd, T.m('MULTIPLY_ADD', mu['h'], mu['relief'], 0.004))
    # where tyres brought it, it lies in the print of their tread: bars a hand apart, slanting to both sides
    bars = T.m('FRACT', T.m('MULTIPLY', T.m('ADD', I['s'], T.m('MULTIPLY', T.m('PINGPONG', I['d'], 0.21), 0.9)), 1 / 0.085))
    tread = T.m('MULTIPLY', T.step(mud, 0.6, 0.75), T.step(T.m('ABSOLUTE', T.m('SUBTRACT', bars, 0.5)), 0.3, 0.18))
    col = T.mixc(T.m('MULTIPLY', tread, 0.45), col, (0.05, 0.035, 0.02))
    hd = T.m('MULTIPLY_ADD', tread, 0.004, hd)
    # gravel: the tallest stones of the photograph first, fines in the pits
    gv = _matter(T, 'gravel', MATTERS['gravel'], xy, P.seed)
    gs = T.step(T.m('MULTIPLY_ADD', gv['h'], 0.9, T.m('MULTIPLY', gravel, 1.15)), 0.62, 0.72)
    col = T.mixc(T.m('MULTIPLY', T.m('MULTIPLY_ADD', gravel, 1.6, -0.2, clamp=True), T.m('MULTIPLY_ADD', cav, 0.6, 0.25)), col, (0.22, 0.19, 0.14))
    col, rough = T.mixc(gs, col, T.vm('MULTIPLY', gv['col'], (1.5, 1.38, 1.15))), T.mix(gs, rough, gv['rough'])
    hd = T.mix(gs, hd, T.m('MULTIPLY_ADD', gv['h'], gv['relief'], 0.004))
    # litter: a dark stain in the pits under it, rotted leaves where it lies thick (the leaves themselves are instances)
    lt = _matter(T, 'litter', MATTERS['litter'], xy, P.seed)
    lm = T.step(T.m('ADD', T.m('MULTIPLY_ADD', lt['h'], 0.6, litter), T.m('MULTIPLY_ADD', cav, 0.3, -0.15)), 0.5, 0.62)
    col = T.mixc(T.m('MULTIPLY', T.m('MULTIPLY', litter, 2.0, clamp=True), T.m('MULTIPLY', cav, 0.6)), col, (0.03, 0.022, 0.012))
    col, rough = T.mixc(lm, col, lt['col']), T.mix(lm, rough, lt['rough'])
    hd = T.mix(lm, hd, T.m('MULTIPLY_ADD', lt['h'], lt['relief'], 0.006))
    cover = T.m('MAXIMUM', T.m('MAXIMUM', thick, mt), T.m('MAXIMUM', gs, lm))
    return dict(ch, col=col, rough=rough, hd=hd, hold=hold, seal=T.m('MULTIPLY', ch['seal'], T.m('SUBTRACT', 1.0, cover)),
                void=T.m('MULTIPLY', ch['void'], T.m('SUBTRACT', 1.0, cover)))


def _stage_edges(T, P, I, ch):
    par, xy = P.layers['edges']['params'], I['xy']
    tex = T.image(_img(P, 'edge'), T.comb(T.sep(I['uv'])[0], 0.5), 'Linear', 'EXTEND')
    left, right, _ = _rgb(T, tex.outputs['Color'])
    left, right = T.m('ADD', left, float(P.left(_mid(P))[0])), T.m('ADD', right, float(P.right(_mid(P))[0]))
    e0 = T.m('MINIMUM', T.m('SUBTRACT', left, I['d']), T.m('SUBTRACT', I['d'], right))   # metres inside the edge
    na, nb = T.noise(xy, 1 / 1.6, 2.0), T.noise(xy, 7.0, 3.0)
    fray = T.m('ADD', T.m('MULTIPLY_ADD', na, 0.10, -0.05), T.m('MULTIPLY_ADD', nb, 0.09, -0.03))
    e = T.m('SUBTRACT', T.m('SUBTRACT', e0, T.m('MULTIPLY', fray, par['breakup'])), T.m('MULTIPLY', T.sep(I['w1'])[0], 0.012))
    soft = P.kind not in PAVED
    pave = T.ramp(e, 0.0, 0.004) if not soft else T.step(T.m('MULTIPLY_ADD', T.m('SUBTRACT', nb, 0.5), 0.2, e), -0.1, 0.1)
    cav = _cav(T, P, ch)
    # the outermost surface is broken into pieces, and soil and green have come onto it
    zone = T.m('MULTIPLY', T.step(e, 0.03 + 0.09 * par['breakup'], 0.0), pave if not soft else 0.0)
    pieces = T.m('MULTIPLY', T.step(T.m('MULTIPLY', T.voronoi(T.vm('ADD', xy, T.vm('SCALE', I['w1'], scale=0.03)), 1 / 0.05, 'DISTANCE_TO_EDGE').outputs['Distance'], 0.05), 0.003, 0.001), zone)
    creep = T.m('MULTIPLY', T.m('MULTIPLY', T.step(e, 0.35, 0.0), T.m('MULTIPLY_ADD', na, 0.6, 0.4)), par['creep'])
    sh = _matter(T, P.verge, MATTERS[P.verge], xy, P.seed)
    gr = _matter(T, 'grass', MATTERS['grass'], xy, P.seed)
    col = T.mixc(T.m('MULTIPLY', creep, cav, clamp=True), ch['col'], T.vm('SCALE', MATTERS['soil']['tone'], scale=1.3))
    col = T.mixc(T.m('MULTIPLY', T.m('MULTIPLY', creep, nb), 0.3), col, (0.035, 0.05, 0.015))
    col = T.mixc(pieces, col, (0.012, 0.012, 0.012))
    # dirt lies on the outer third of a metre: a cover against the edge, in the pits further in; moss where it stays damp
    so = _matter(T, 'soil', MATTERS['soil'], xy, P.seed)
    dirt = T.m('MULTIPLY', T.m('MULTIPLY', T.step(e, 0.38, 0.0), T.m('MULTIPLY_ADD', na, 0.8, 0.6)), par['creep'])
    cover = T.m('MULTIPLY', T.step(T.m('ADD', T.m('MULTIPLY', dirt, 1.1), T.m('MULTIPLY_ADD', cav, 0.5, -0.25)), 0.42, 0.68), 0.0 if soft else pave)
    moss = T.m('MULTIPLY', T.m('MULTIPLY', T.step(T.noise(xy, 1 / 0.7, 3.0), 0.5, 0.68), T.step(e, 0.28, 0.02)), par['creep'])
    col = T.mixc(cover, col, T.vm('MULTIPLY', so['col'], (0.5, 0.56, 0.62)))   # damp and grey with road dust, not garden soil
    col = T.mixc(T.m('MULTIPLY', moss, T.m('MULTIPLY_ADD', cav, 0.5, 0.45), clamp=True), col, (0.028, 0.045, 0.012))
    rin = T.mix(cover, ch['rough'], 0.92)
    hin = T.mix(cover, T.m('MULTIPLY_ADD', pieces, -0.004, ch['hd']), T.m('MULTIPLY_ADD', so['h'], so['relief'] * 0.35, 0.0015))
    out_ = T.m('MULTIPLY', e, -1.0)
    gmask = T.step(T.m('ADD', T.m('MULTIPLY_ADD', nb, 0.5, -0.25), T.m('MULTIPLY_ADD', gr['h'], 0.2, out_)),
                   (0.02 if P.verge == 'grass' else P.shoulder - 0.15), (0.12 if P.verge == 'grass' else P.shoulder + 0.15))
    vcol, vrough = T.mixc(gmask, sh['col'], gr['col']), T.mix(gmask, sh['rough'], gr['rough'])
    vh = T.mix(gmask, T.m('MULTIPLY', sh['h'], sh['relief']), T.m('MULTIPLY', gr['h'], gr['relief']))
    keep = T.m('MULTIPLY', pave, T.m('SUBTRACT', 1.0, cover))
    fall = T.m('MULTIPLY', T.step(out_, 0.0, 0.05), -par['drop'])
    return dict(col=T.mixc(pave, vcol, col), rough=T.mix(pave, vrough, rin),
                hm=T.mix(pave, fall, ch['hm']),
                hd=T.mix(pave, vh, hin),
                void=T.m('MULTIPLY', T.m('MAXIMUM', ch['void'], pieces), keep), seal=T.m('MULTIPLY', ch['seal'], keep),
                hold=T.mix(pave, 0.3, ch['hold']), hw=T.mix(pave, fall, ch['hw']))


_STAGES = dict(cracks=_stage_cracks, patches=_stage_patches, seams=_stage_seams, paint=_stage_paint, marks=_stage_marks,
               deposits=_stage_deposits, edges=_stage_edges)
HOOKS = ('height', 'cavity', 'hold', 'seal', 'porous', 'color', 'rough')


def _stage_out(T, P, I, ch):
    """The surface: colour, roughness, relief. And the named points a wet treatment reads (see `hooks`)."""
    T.use('out')
    mat, relief = P.material, P.recipe['main']['relief'] / 1000.0
    dry = T.m('SUBTRACT', 1.0, ch['seal'], clamp=True)
    grain = T.m('MULTIPLY', T.m('MULTIPLY_ADD', T.noise(I['xy'], 650.0, 2.0), 0.0005, -0.00025), dry)   # below the photographs' resolution
    # far from the camera the fine relief is smaller than a pixel: it is faded out and given to the roughness
    hd = T.m('MULTIPLY', T.m('ADD', ch['hd'], grain), T.m('MULTIPLY_ADD', I['far'], -0.85, 1.0))
    height = T.m('ADD', ch['hm'], hd)
    # one ground: what a course was given by write_back (ruts, patches, holes, the drop at the edge) is in its mesh
    # and is neither shaded nor moved here a second time
    own = T.m('SUBTRACT', ch['hm'], ch['hw']) if P.written else ch['hm']
    rough = T.m('MAXIMUM', T.m('MULTIPLY_ADD', I['far'], 0.05, ch['rough'], clamp=True), 0.03)
    bsdf, out = T.new('ShaderNodeBsdfPrincipled'), T.new('ShaderNodeOutputMaterial')
    T.put(bsdf.inputs['Base Color'], ch['col']), T.put(bsdf.inputs['Roughness'], rough)
    T.nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    # The fine relief (stones, cracks, saw cuts) is always shading: a mesh fine enough to hold it would have a face per
    # millimetre. The large shapes (ruts, patches, holes, setts, the drop at the edge) are shading too in 'bump' mode
    # and move the mesh in 'true' mode, except what a course was told about and has in its ground already.
    # Only the faces that `close_up` divided are moved (their points carry `pave_close`, 0 on their border, so no gap
    # opens against the faces beside them); everything that is not moved is shaded.
    moved = None
    if P.mode != 'bump':
        # with a close-up only the divided faces move; without one ('true' alone) the whole surface, as fine as its mesh is
        near = T.new('ShaderNodeAttribute', attribute_name='pave_close').outputs['Fac'] if P._window is not None else 1.0
        moved = T.m('MULTIPLY', own, near)
    shaded = T.m('ADD', own, hd) if moved is None else T.m('SUBTRACT', T.m('ADD', own, hd), moved)
    bump = T.new('ShaderNodeBump')
    # the height goes into the Bump node as 0..1 about 0.5 (0.02 m is the whole range): that is what a wet treatment
    # (wet.wetten) reads there to find the low places
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 1.0, 0.02
    T.put(bump.inputs['Height'], T.m('MULTIPLY_ADD', shaded, 50.0, 0.5))
    T.nt.links.new(bump.outputs[0], bsdf.inputs['Normal'])
    mat.displacement_method = 'BUMP'
    if moved is not None:
        disp = T.new('ShaderNodeDisplacement')
        disp.space = 'WORLD'                                               # metres are metres on a scaled object too
        disp.inputs['Midlevel'].default_value, disp.inputs['Scale'].default_value = 0.0, 1.0
        T.put(disp.inputs['Height'], moved)
        T.nt.links.new(disp.outputs[0], out.inputs['Displacement'])
        mat.displacement_method = 'BOTH'
    cavity = T.m('MAXIMUM', T.m('MULTIPLY_ADD', ch['hd'], -1.0 / (1.6 * relief), 0.5, clamp=True), ch['void'])
    porous = T.m('MULTIPLY', dry, P.recipe['porous'])
    for name, sock in zip(HOOKS, (height, cavity, ch['hold'], ch['seal'], porous, ch['col'], rough)):
        r = T.nt.nodes.new('NodeReroute')
        r.name = r.label = PREFIX + 'OUT_' + name
        r.location = (list(T.count).index('out') * 420 + 300, -HOOKS.index(name) * 30 - 400)
        T.nt.links.new(T.const(sock), r.inputs[0])


def _build(P):
    """The whole material again from the description: the same description gives the same tree."""
    nt = P.material.node_tree
    if P.material.get('wet') is not None:                                   # a wet treatment's nodes go with the old tree: its
        del P.material['wet']                                               # mark must go too, or the next one would skip a dry road
        print('PAVE %s was rebuilt after it was made wet: it is dry again, apply the wet look once more (and last)' % P.material.name)
    nt.nodes.clear()
    T = _Tree(nt)
    I = _stage_in(T, P)
    ch = T.close(_stage_base(T, P, I))
    order = list(LAYERS)                                                     # cracks, patches, seams, paint, marks, deposits, edges
    if P.active('paint') and P.layers['paint']['params']['under_patches']:   # the patches are newer than the paint
        order.remove('paint')
        order.insert(1, 'paint')
    for name in order:
        if P.active(name):
            T.use(name)
            ch = T.close(_STAGES[name](T, P, I, ch))
    _stage_out(T, P, I, ch)
    P.material['paving'] = json.dumps(dict(kind=P.kind, seed=P.seed, s=[P.s0, P.s1], d=[P.d0, P.d1], cell=P.cell, mode=P.mode,
                                           layers=[n for n in LAYERS if P.active(n)], hooks=[PREFIX + 'OUT_' + h for h in HOOKS]))
    _scatter(P)
    return P.material


def hooks(material):
    """For a wet treatment (and anything else that wants to know the surface): the named points of a paving
    material, as output sockets to link from. 'height' (metres: the relief of the surface), 'cavity' (0..1: 1 in the
    pits of the texture, in open cracks and joints: water fills these first), 'hold' (0..1: where a film of water
    stays: wheel tracks and ruts, sunk patches, potholes, where silt shows that water stood), 'seal' (0..1: tar and
    paint: not porous, they shine at once), 'porous' (0..1: how much this stuff darkens when wet), 'color' and
    'rough' (the dry surface as it goes into the BSDF). Empty for a material that `surface` did not make."""
    nodes = material.node_tree.nodes if material is not None and material.node_tree else {}
    return {h: nodes[PREFIX + 'OUT_' + h].outputs[0] for h in HOOKS if PREFIX + 'OUT_' + h in nodes}


def signature(material):
    """A hash per stage of the material ('base', 'cracks', ...; the shared stuffs as 'mat_<name>'): the nodes of that
    stage, their settings, their links and the pictures they read. Two materials whose `cracks` hashes are equal
    have the same cracks, whatever else differs. Links that come from the stage before count by channel only."""
    import re
    nt = material.node_tree
    chain = re.compile(r'^%s\w+_out_(%s)$' % (PREFIX, '|'.join(CHANNELS)))
    skip = {'name', 'label', 'location', 'location_absolute', 'width', 'height', 'select', 'parent', 'rna_type', 'type', 'inputs', 'outputs', 'internal_links',
            'dimensions', 'show_options', 'show_preview', 'hide', 'mute', 'show_texture', 'color', 'use_custom_color', 'bl_idname', 'bl_label',
            'bl_description', 'bl_icon', 'bl_static_type', 'bl_width_default', 'bl_width_min', 'bl_width_max', 'bl_height_default', 'bl_height_min',
            'bl_height_max', 'warning_propagation', 'color_tag', 'image_user', 'color_mapping', 'texture_mapping', 'interface'}
    groups = {}
    for n in nt.nodes:
        if not n.name.startswith(PREFIX):
            continue
        if n.name.startswith(PREFIX + 'OUT_'):
            grp = 'out'
        elif chain.match(n.name):
            grp = n.name[len(PREFIX):].rsplit('_out_', 1)[0]
        else:
            grp = n.name[len(PREFIX):].rsplit('_', 1)[0]
        props = []
        for p in n.bl_rna.properties:
            if p.identifier in skip:
                continue
            v = getattr(n, p.identifier, None)
            if p.identifier == 'image':
                v = None if v is None else (tuple(v.size), v.get('paving', v.filepath))
            props.append((p.identifier, repr(v)))
        ins = []
        for i, sock in enumerate(n.inputs):
            if sock.is_linked:
                src = sock.links[0].from_node.name
                c = chain.match(src)
                ins.append((i, 'CHAIN_' + c.group(1) if c and not src.startswith(PREFIX + grp + '_out_') else src, sock.links[0].from_socket.identifier))
            elif hasattr(sock, 'default_value'):
                v = sock.default_value
                ins.append((i, repr(round(v, 6)) if isinstance(v, float) else repr([round(x, 6) for x in v]) if hasattr(v, '__len__') and not isinstance(v, str) else repr(v)))
        groups.setdefault(grp, []).append((n.name, n.bl_idname, props, ins))
    return {g: hashlib.sha256(repr(sorted(v)).encode()).hexdigest() for g, v in groups.items()}


# ---------------------------------------------------------------- loose things: stones, clods, leaves, needles, grass
def _mesh(name, verts, faces, smooth=False):
    bpy = _bpy()
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(float(x) for x in v) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.update()
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    return me


def _shape_stone(rng, lumpy):
    """A crushed stone (angular, flat faces) or a clod (rounder): a unit across."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2 if lumpy else 1, radius=0.5)
    sc = (rng.uniform(0.75, 1.0), rng.uniform(0.55, 0.95), rng.uniform(0.35, 0.7))
    k, ph = rng.uniform(-1, 1, (2, 3)), rng.uniform(0, 6.283, 2)
    verts = []
    for v in bm.verts:
        p = np.array(v.co)
        r = 1 + 0.2 * math.sin(float(k[0] @ p) * 5 + ph[0]) + 0.13 * math.sin(float(k[1] @ p) * 9 + ph[1]) + rng.uniform(-0.1, 0.1)
        verts.append(p * r * sc)
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def _shape_leaf(rng):
    """A fallen leaf, a unit long, lying in the plane, curled a little."""
    nu, nv = 9, 5
    aspect, curl, arch, twist = rng.uniform(0.7, 1.2), rng.uniform(0.0, 0.5), rng.uniform(-0.12, 0.2), rng.uniform(-0.25, 0.25)
    verts = []
    for i in range(nu):
        u = i / (nu - 1)
        w = 0.36 * aspect * math.sin(math.pi * min(0.97, u + 0.02)) ** 0.75 * (1 - 0.35 * u) * (1 + 0.07 * math.sin(u * 40))
        for j in range(nv):
            y = (j / (nv - 1) * 2 - 1) * w
            verts.append((u - 0.5, y, curl * y * y * 3 + arch * (u - 0.5) ** 2 + twist * (u - 0.5) * y + 0.01))
    faces = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]
    return verts, faces


def _shape_needles(rng):
    """A few conifer needles lying across each other, the longest a unit long."""
    verts, faces = [], []
    for _ in range(int(rng.integers(5, 10))):
        c, a = rng.uniform(-0.3, 0.3, 2), rng.uniform(0, math.pi)
        ln, z = rng.uniform(0.6, 1.0) / 2, rng.uniform(0.004, 0.05)
        dx, dy = math.cos(a), math.sin(a)
        for spread in (-0.06, 0.06):                                         # needles come in pairs from one sheath
            ex, ey = math.cos(a + spread), math.sin(a + spread)
            b = len(verts)
            verts += [(c[0] - dx * ln - ey * 0.008, c[1] - dy * ln + ex * 0.008, z), (c[0] - dx * ln + ey * 0.008, c[1] - dy * ln - ex * 0.008, z),
                      (c[0] - dx * ln + ex * 2 * ln, c[1] - dy * ln + ey * 2 * ln, z + 0.01)]
            faces.append((b, b + 1, b + 2))
    return verts, faces


def _shape_tuft(rng):
    """A tuft of grass, a unit tall and about as wide: fine blades that lean out from a wide root, a few of them dead
    and lying."""
    verts, faces = [], []
    for _ in range(int(rng.integers(45, 80))):
        th, lean, ln = rng.uniform(0, 6.283), math.radians(rng.uniform(3, 60)), rng.uniform(0.35, 1.0) ** 0.8
        r = 0.34 * math.sqrt(rng.random())
        a0 = rng.uniform(0, 6.283)
        base = (r * math.cos(a0), r * math.sin(a0))
        bend, w0 = rng.uniform(0.1, 0.8), rng.uniform(0.008, 0.02)
        dx, dy = math.cos(th), math.sin(th)
        b = len(verts)
        for k in range(4):
            t = k / 3
            out, up = ln * (math.sin(lean) * t + bend * t * t * 0.6), ln * (math.cos(lean) * t - 0.3 * bend * t * t)
            w = w0 * (1 - 0.8 * t)
            p = (base[0] + dx * out, base[1] + dy * out, up)
            if k < 3:
                verts += [(p[0] - dy * w, p[1] + dx * w, p[2]), (p[0] + dy * w, p[1] - dx * w, p[2])]
            else:
                verts.append(p)
        faces += [(b + 2 * k, b + 2 * k + 1, b + 2 * k + 3, b + 2 * k + 2) for k in range(2)] + [(b + 4, b + 5, b + 6)]
    return verts, faces


_SHAPES = dict(stones=(lambda r: _shape_stone(r, False), 8), clods=(lambda r: _shape_stone(r, True), 5), leaves=(_shape_leaf, 6),
               needles=(_shape_needles, 4), tufts=(_shape_tuft, 6))
_TINTS = dict(   # colours an instance may have (one is drawn per instance), roughness
    stones=([(0.22, 0.21, 0.19), (0.11, 0.105, 0.10), (0.30, 0.26, 0.20), (0.07, 0.07, 0.075), (0.17, 0.15, 0.12)], 0.8),
    clods=([(0.075, 0.055, 0.035), (0.10, 0.075, 0.05), (0.055, 0.04, 0.028)], 0.55),
    leaves=([(0.05, 0.033, 0.018), (0.085, 0.05, 0.022), (0.13, 0.075, 0.028), (0.19, 0.115, 0.035), (0.10, 0.06, 0.025), (0.25, 0.17, 0.045), (0.07, 0.045, 0.02)], 0.6),
    needles=([(0.24, 0.12, 0.04), (0.17, 0.085, 0.03), (0.30, 0.17, 0.06)], 0.6),
    tufts=([(0.03, 0.055, 0.012), (0.05, 0.075, 0.018), (0.075, 0.09, 0.028), (0.04, 0.065, 0.014), (0.16, 0.14, 0.06), (0.055, 0.07, 0.02)], 0.5))


def _sources(kind, P):
    """The shapes of one kind of loose thing: one hidden set for each surface, in a collection under its ground's.
    A shot's id pass names what is seen by the names of the scene's objects, and an instance counts as its shape:
    shapes that are in no scene would be counted as nobody's."""
    bpy = _bpy()
    col = _mine(P, 'shapes', kind)
    if col is not None and len(col.objects) == _SHAPES[kind][1]:
        return col
    ground = P.objects[0]
    # they carry the name the builder gave the surface; a surface without one of its own takes its ground's prefix
    prefix = ground.name.rpartition('_')[0] if P.name.startswith(PREFIX) else P.name
    name = (prefix + '_' if prefix else '') + PREFIX + 'src_' + kind
    col = P._own['shapes', kind] = bpy.data.collections.new(name)
    col.hide_render = col.hide_viewport = True                              # the shapes themselves are not in the picture
    (ground.users_collection[0] if ground.users_collection else bpy.context.scene.collection).children.link(col)
    mat = bpy.data.materials.new(PREFIX + kind)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tints, rough = _TINTS[kind]
    ramp = nt.nodes.new('ShaderNodeValToRGB')                                # every instance draws one of the colours
    ramp.color_ramp.interpolation = 'LINEAR'
    el = ramp.color_ramp.elements
    for i, c in enumerate(tints):
        e = el[i] if i < 2 else el.new(0.5)
        e.position, e.color = i / (len(tints) - 1), (*c, 1.0)
    nt.links.new(nt.nodes.new('ShaderNodeObjectInfo').outputs['Random'], ramp.inputs[0])
    colour = ramp.outputs[0]
    if kind == 'tufts':                                                      # a blade is dark at the root and pale at the tip
        z = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'], z.inputs[0])
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
        mx.inputs[0].default_value = 1.0
        up = nt.nodes.new('ShaderNodeMath')
        up.operation = 'MULTIPLY_ADD'
        up.inputs[1].default_value, up.inputs[2].default_value = 1.3, 0.3
        nt.links.new(z.outputs[2], up.inputs[0])
        nt.links.new(colour, mx.inputs[6]), nt.links.new(up.outputs[0], mx.inputs[7])
        colour = mx.outputs[2]
        bsdf.inputs['Subsurface Weight'].default_value = 0.0
    nt.links.new(colour, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = rough
    make, n = _SHAPES[kind]
    rng = np.random.default_rng([_SALT['scatter'], sorted(_SHAPES).index(kind)])
    for i in range(n):
        verts, faces = make(rng)
        me = _mesh('%s_%d' % (name, i), verts, faces, smooth=kind in ('clods', 'leaves'))
        me.materials.append(mat)
        ob = bpy.data.objects.new('%s_%d' % (name, i), me)
        ob.hide_render = True                                                # each by itself too: a count of set pieces looks at objects
        col.objects.link(ob)
    return col


def _scatter_group(P, kind, sources):
    """Geometry Nodes that put the table's points on the ground (found by their s and d) and a shape on each."""
    bpy = _bpy()
    name = '%s_%s' % (P.name, kind)
    old = _mine(P, 'group', kind)
    if old is not None:
        bpy.data.node_groups.remove(old)
    ng = P._own['group', kind] = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')

    def named(attr, typ='FLOAT'):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = typ
        n.inputs['Name'].default_value = attr
        return next(o for o in n.outputs if o.enabled and o.name == 'Attribute')

    def comb(x, y, z=None):
        c = N.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            if v is not None:
                L.new(v, c.inputs[i])
        return c.outputs[0]
    geos = []
    fine = {tuple(ob['span']) for ob in P.objects if ob.get('window') == 'near' and 'span' in ob}
    for ob in P.objects:
        # A moving detail window has two copies of the same UVs. Object Info
        # reads both even when one is hidden. Sample the fine one throughout.
        if ob.get('window') == 'far' and tuple(ob.get('span', ())) in fine:
            continue
        oi = N.new('GeometryNodeObjectInfo')
        oi.transform_space = 'RELATIVE'
        oi.inputs['Object'].default_value = ob
        geos.append(oi.outputs['Geometry'])
    src = geos[0]
    if len(geos) > 1:
        j = N.new('GeometryNodeJoinGeometry')
        for gsock in geos:
            L.new(gsock, j.inputs[0])
        src = j.outputs[0]
    ms = N.new('GeometryNodeMaterialSelection')                             # only the faces that carry the surface: what lies
    ms.inputs[0].default_value = P.material                                 # on the rest of the ground is someone else's
    own = N.new('GeometryNodeSeparateGeometry')
    own.domain = 'FACE'
    L.new(src, own.inputs[0]), L.new(ms.outputs[0], own.inputs[1])
    src = own.outputs[0]

    def unit(sock, lo, span):                                              # the sampler's table grows with the UV range: keep it 0..1
        m = N.new('ShaderNodeMath')
        m.operation = 'MULTIPLY_ADD'
        L.new(sock, m.inputs[0])
        m.inputs[1].default_value, m.inputs[2].default_value = 1.0 / span, -lo / span
        return m.outputs[0]
    # One scale for both directions: the sampler's table has an entry for every row of its square grid that a face
    # touches, and with each direction scaled by its own extent a face of a long narrow road was hundreds of times
    # as tall as wide there (the second review measured 60 GB for 250 m of close-up on a road of a kilometre).
    span = max(P.s1 - P.s0, P.d1 - P.d0) + 2.0
    ext = (P.s0 - 1.0, span, P.d0 - 1.0, span)
    uv_src = comb(unit(named('s'), ext[0], ext[1]), unit(named('d'), ext[2], ext[3]))
    uv_pts = comb(unit(named('ps'), ext[0], ext[1]), unit(named('pd'), ext[2], ext[3]))

    def sample(value):
        sn = N.new('GeometryNodeSampleUVSurface')
        sn.data_type = 'FLOAT_VECTOR'
        L.new(src, sn.inputs['Mesh'])
        L.new(value, next(i for i in sn.inputs if i.enabled and i.name == 'Value'))
        L.new(uv_src, sn.inputs['UV Map']), L.new(uv_pts, sn.inputs['Sample UV'])
        return next(o for o in sn.outputs if o.enabled and o.name == 'Value'), sn.outputs['Is Valid']
    pos, valid = sample(N.new('GeometryNodeInputPosition').outputs[0])
    nrm, _ = sample(N.new('GeometryNodeInputNormal').outputs[0])
    up = N.new('ShaderNodeVectorMath')
    up.operation = 'SCALE'
    L.new(nrm, up.inputs[0]), L.new(named('lift'), up.inputs['Scale'])
    add = N.new('ShaderNodeVectorMath')
    L.new(pos, add.inputs[0]), L.new(up.outputs[0], add.inputs[1])
    setp = N.new('GeometryNodeSetPosition')
    L.new(gi.outputs[0], setp.inputs['Geometry']), L.new(add.outputs[0], setp.inputs['Position'])
    inv = N.new('FunctionNodeBooleanMath')
    inv.operation = 'NOT'
    L.new(valid, inv.inputs[0])
    dele = N.new('GeometryNodeDeleteGeometry')                              # a point that is not over the ground is dropped
    dele.domain = 'POINT'
    L.new(setp.outputs[0], dele.inputs['Geometry']), L.new(inv.outputs[0], dele.inputs['Selection'])
    e2r = N.new('FunctionNodeEulerToRotation')
    L.new(comb(named('tilt'), None, named('spin')), e2r.inputs[0])
    al = N.new('FunctionNodeAlignRotationToVector')
    al.axis = 'Z'
    L.new(e2r.outputs[0], al.inputs['Rotation']), L.new(nrm, al.inputs['Vector'])
    ci = N.new('GeometryNodeCollectionInfo')
    ci.inputs['Collection'].default_value = sources
    ci.inputs['Separate Children'].default_value, ci.inputs['Reset Children'].default_value = True, True
    ip = N.new('GeometryNodeInstanceOnPoints')
    L.new(dele.outputs[0], ip.inputs['Points']), L.new(ci.outputs[0], ip.inputs['Instance'])
    ip.inputs['Pick Instance'].default_value = True
    L.new(named('var', 'INT'), ip.inputs['Instance Index']), L.new(al.outputs[0], ip.inputs['Rotation'])
    size = named('size')
    L.new(comb(size, size, size), ip.inputs['Scale'])
    L.new(ip.outputs[0], go.inputs[0])
    return ng


def _scatter(P):
    """The instances of the loose things, one object per kind of thing; made again only when the table changed."""
    bpy = _bpy()
    table = points(P) if P.loose else {}
    for kind in list(P.scatter):
        if kind not in table:
            P.scatter.pop(kind)
            ob = _mine(P, 'object', kind)
            if ob is not None:
                bpy.data.objects.remove(ob, do_unlink=True)
    for kind, t in table.items():
        lift = np.asarray(t['lift'], float)
        if P.mode != 'bump' and not P.written:                             # where the surface is really moved they move with it:
            moved = np.ones(len(lift), bool)                               # all of it, or inside the close-up's window
            for v, rng_ in zip((t['s'], t['d']), P._window or ()):
                if rng_ is not None:
                    moved &= (v >= min(rng_)) & (v <= max(rng_))
            lift = lift + np.where(moved, P.relief(t['s'], t['d']), 0.0)
        h = hashlib.sha256()
        for k in sorted(t):
            h.update(np.ascontiguousarray(np.round(t[k], 5)).tobytes())
        h.update(np.ascontiguousarray(np.round(lift, 5)).tobytes())
        stamp = h.hexdigest() + ','.join(o.name for o in P.objects) + P.mode
        name = '%s_%s' % (P.name, kind)
        old = _mine(P, 'object', kind)
        if P.scatter.get(kind, (None, None))[1] == stamp and old is not None:
            continue
        if old is not None:
            bpy.data.objects.remove(old, do_unlink=True)
        n = len(t['s'])
        me = bpy.data.meshes.new(name)
        me.vertices.add(n)
        nvar = _SHAPES[kind][1]
        tilt = _rng(P.seed, 'scatter', 9).uniform(-0.25, 0.25, n) if kind in ('leaves', 'needles', 'tufts') else _rng(P.seed, 'scatter', 9).uniform(-3.14, 3.14, n)
        if kind in ('leaves', 'needles'):
            lift = lift + 0.002
        for attr, typ, vals in (('ps', 'FLOAT', t['s']), ('pd', 'FLOAT', t['d']), ('size', 'FLOAT', t['size']), ('spin', 'FLOAT', t['spin']),
                                ('lift', 'FLOAT', lift), ('tilt', 'FLOAT', tilt), ('var', 'INT', t['var'] % nvar)):
            me.attributes.new(attr, typ, 'POINT').data.foreach_set('value', np.ascontiguousarray(vals, np.int32 if typ == 'INT' else np.float32))
        ob = P._own['object', kind] = bpy.data.objects.new(name, me)
        for c in (P.objects[0].users_collection or [bpy.context.scene.collection]):
            c.objects.link(ob)
        md = ob.modifiers.new(PREFIX + 'scatter', 'NODES')
        md.node_group = _scatter_group(P, kind, _sources(kind, P))
        P.scatter[kind] = (ob.name, stamp)                                   # the name Blender gave: another builder may have had it


# ---------------------------------------------------------------- the calls a builder makes
def _values(me, name):
    a = me.attributes.get(name)
    if a is None:
        return None
    v = np.empty(len(a.data), np.int32 if a.data_type == 'INT' else np.float32)
    a.data.foreach_get('value', v)
    return v, a.domain


def _attributes(ob):
    """A ground without s and d gets them from its own X and Y (metres along, metres to the left)."""
    me = ob.data
    if me.attributes.get('s') is not None and me.attributes.get('d') is not None:
        return
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3) * np.array(ob.scale, np.float32)[None, :]
    for name, v in (('s', co[:, 0]), ('d', co[:, 1])):
        if me.attributes.get(name) is None:
            me.attributes.new(name, 'FLOAT', 'POINT').data.foreach_set('value', np.ascontiguousarray(v))


def _faces(me, mask_of_points):
    """Which faces have at least half their corners at chosen points."""
    n = len(me.polygons)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', vi)
    start, total = np.empty(n, np.int32), np.empty(n, np.int32)
    me.polygons.foreach_get('loop_start', start), me.polygons.foreach_get('loop_total', total)
    return np.add.reduceat(mask_of_points[vi].astype(np.float32), start) / np.maximum(total, 1) >= 0.5


def plane(name, length, width, cell=0.25, origin=(0.0, 0.0, 0.0), collection=None):
    """A flat ground with what the kit's grounds have: point attributes `s` (0..length along +X), `d` (metres to the
    left of the centre line, +Y) and `kind` (0), and UVs in metres. For a yard, a quay, a test; a course meshes its own."""
    bpy = _bpy()
    nx, ny = max(1, int(math.ceil(length / cell))), max(1, int(math.ceil(width / cell)))
    x, y = np.linspace(0, length, nx + 1), np.linspace(-width / 2, width / 2, ny + 1)
    co = np.zeros(((ny + 1) * (nx + 1), 3), np.float32)
    co[:, 0], co[:, 1] = np.tile(x, ny + 1), np.repeat(y, nx + 1)
    i, j = np.meshgrid(np.arange(nx), np.arange(ny))
    a = (j * (nx + 1) + i).ravel()
    quads = np.stack([a, a + 1, a + nx + 2, a + nx + 1], 1).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co)), me.loops.add(quads.size), me.polygons.add(len(quads))
    me.vertices.foreach_set('co', co.ravel())
    me.loops.foreach_set('vertex_index', quads.ravel())
    me.polygons.foreach_set('loop_start', np.arange(len(quads), dtype=np.int32) * 4)
    me.polygons.foreach_set('loop_total', np.full(len(quads), 4, np.int32))
    me.update(calc_edges=True)
    me.attributes.new('s', 'FLOAT', 'POINT').data.foreach_set('value', np.ascontiguousarray(co[:, 0]))
    me.attributes.new('d', 'FLOAT', 'POINT').data.foreach_set('value', np.ascontiguousarray(co[:, 1]))
    me.attributes.new('kind', 'INT', 'POINT').data.foreach_set('value', np.zeros(len(co), np.int32))
    uv = me.uv_layers.new(name='UVMap')
    uv.data.foreach_set('uv', (co[quads.ravel(), :2] + np.array([0, width / 2], np.float32)).ravel())
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


ROAD_KINDS = ('asphalt', 'concrete', 'patch', 'paving', 'gravel', 'dirt', 'mud', 'metal',  # a course's kinds that a paving covers,
              'water')                # and the road's bed where over a centimetre of water stands (the course calls that kind water)


def _wanted(ob, where):
    """The numbers of the `kind` attribute that the surface takes on this object, or None for every kind. A
    course's object says what it is (ob['part']) and names its kinds (ob['kinds']): on its road the paving takes
    the made surfaces, beside it whatever lies within its margin (the shoulder and verge it draws)."""
    names = list(ob.get('kinds') or [])
    if where is not None:
        return [names.index(w) if (isinstance(w, str) and w in names) else w for w in where if not isinstance(w, str) or w in names]
    if names and ob.get('part') in (None, 'road'):
        return [i for i, n in enumerate(names) if n in ROAD_KINDS]
    return None


def _chosen(P, ob, where):
    """The faces of a ground object that the surface takes: never the land, never a sheet of standing water (the
    bed under it is the road's); those of the kinds asked for, as far along as the paving goes and as far out as
    it and its margin reach."""
    me, part = ob.data, ob.get('part')
    if part in ('land', 'water') or (part in ('left', 'right') and P.width is None):
        return np.zeros(len(me.polygons), bool)
    sv, dv = _values(me, 's')[0], _values(me, 'd')[0]
    pts = (sv >= P.s0 - 1e-3) & (sv <= P.s1 + 1e-3)
    if P.width is not None:
        pts &= np.abs(dv - P.centre) <= P.half(sv) + P.margin + 1e-4
    faces = _faces(me, pts)
    want = _wanted(ob, where)
    if want is not None and me.attributes.get('kind') is not None:
        kv, dom = _values(me, 'kind')
        faces &= np.isin(kv, want) if dom == 'FACE' else _faces(me, np.isin(kv, want))
    return faces


def surface(ground, kind, name=None, width=None, centre=0.0, seed=0, where=None, relief='bump', far=(10.0, 45.0), loose=True, **more):
    """The material of a surface, put on the ground. Returns the `Paving` that the layers are added to.

    ground    a mesh object or a list of them (the pieces of one way), with float point attributes `s` and `d`. Of a
              course's objects (`course.mesh`) the paving takes the road's made surfaces and, with a width, the
              strip beside it that its margin covers; never the land. Every other face keeps what it has
    kind      one of paving.kinds(): 'asphalt_fresh', 'asphalt_aged', 'asphalt_old' (with aggregate='coarse' or
              'fine'), 'concrete' (slabs with joints), 'setts', 'gravel', 'dirt_track' (two ruts and a grassed
              middle), 'loam' (a forest path); or a `Paving` made before (its history is kept, see write_back)
    width     metres of paving across d, about `centre`; or [(s, width), ...] where it changes; None: the whole
              ground is surface and has no edge (a yard, a runway apron)
    where     only the faces whose `kind` attribute is one of these numbers, or names of a course's kinds
              (default: every kind; on a course's road paving.ROAD_KINDS)
    seed      another number, another road of the same kind
    relief    'bump': the relief is shading only (fast); 'true': the mesh is moved too (see `close_up`)
    far       (near, far) metres from the camera between which the fine relief fades into roughness
    loose     False: no instances (stones, leaves, grass), texture only
    more      margin=1.0: with a width, the material also takes this many metres beside the paving (the shoulder and
              the verge it draws; faces further out keep their own material); tracks=(d, ...) the wheel tracks;
              track_w; stretches=[s, ...] where a new stretch was laid; laid=1|2 paver lanes; cell (metres per cell of
              the history maps, 0.02); verge, shoulder; and any entry of the kind's recipe (paving.RECIPES[kind]):
              tone=(r, g, b), sets=[(set, metres, degrees), ...], ruts=, macro= ...
    """
    bpy = _bpy()
    objs = list(ground) if isinstance(ground, (list, tuple)) else [ground]
    if relief not in ('bump', 'true'):
        raise ValueError("relief is 'bump' or 'true'")
    for ob in objs:
        if ob.data.users > 1:                                                # a mesh shared with another object: that one keeps
            ob.data = ob.data.copy()                                         # its faces and materials, this ground gets its own
        _attributes(ob)
    if isinstance(kind, Paving):
        P = kind
    else:
        lo, hi = [], []
        for ob in objs:                                                      # the extent of the surface: of the faces it could take
            me = ob.data
            if ob.get('part') not in (None, 'road'):
                continue
            sv, dv = _values(me, 's')[0], _values(me, 'd')[0]
            want = _wanted(ob, where)
            if want is not None and me.attributes.get('kind') is not None and _values(me, 'kind')[1] == 'POINT':
                keep = np.isin(_values(me, 'kind')[0], want)
                if not keep.any():
                    continue
                sv, dv = sv[keep], dv[keep]
            lo.append((sv.min(), dv.min())), hi.append((sv.max(), dv.max()))
        if not lo:
            raise ValueError('no face of the ground has a kind in %r' % (where,))
        lo, hi = np.min(lo, 0), np.max(hi, 0)
        P = Paving(kind, s=(float(lo[0]), float(hi[0])), d=(float(lo[1]), float(hi[1])), width=width, centre=centre, seed=seed, name=name, **more)
    P.mode, P.far, P.loose = relief, (float(far[0]), float(far[1])), bool(loose)
    P.material = bpy.data.materials.new(P.name)
    P.name = P.material.name                                                 # Blender may have added a number
    P.material.use_nodes = True
    P.objects = []
    for ob in objs:
        me = ob.data
        chosen = _chosen(P, ob, where)
        if not chosen.any():
            continue
        if len(me.materials) == 0:                                           # the faces that are not the paving's keep an empty
            me.materials.append(None)                                        # slot: whoever owns them fills it
        slot = len(me.materials)
        me.materials.append(P.material)
        idx = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get('material_index', idx)
        idx[chosen] = slot
        me.polygons.foreach_set('material_index', idx)
        me.update()
        P.objects.append(ob)
    if not P.objects:
        raise ValueError('the surface took no face of the ground: check width, centre and where')
    _build(P)
    return P


def _close_group(levels):
    """Geometry nodes that divide the faces marked `pave_win` and leave the others as they are, in one object."""
    bpy = _bpy()
    name = '%sclose_%d' % (PREFIX, levels)
    g = bpy.data.node_groups.get(name)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, link = g.nodes, g.links.new
    gi, go = n.new('NodeGroupInput'), n.new('NodeGroupOutput')
    win = n.new('GeometryNodeInputNamedAttribute')
    win.data_type = 'BOOLEAN'
    win.inputs['Name'].default_value = 'pave_win'
    sep, sub, join = n.new('GeometryNodeSeparateGeometry'), n.new('GeometryNodeSubdivideMesh'), n.new('GeometryNodeJoinGeometry')
    sep.domain = 'FACE'
    sub.inputs['Level'].default_value = levels
    link(gi.outputs[0], sep.inputs['Geometry']), link(win.outputs['Attribute'], sep.inputs['Selection'])
    link(sep.outputs['Selection'], sub.inputs['Mesh']), link(sub.outputs['Mesh'], join.inputs['Geometry'])
    link(sep.outputs['Inverted'], join.inputs['Geometry']), link(join.outputs[0], go.inputs[0])
    return g


def _may_move(me, chosen):
    """1 at the points that a close-up may move, 0 at the others. A point may move where every face round it is
    divided and it is not on the border of its object: no gap opens."""
    import bmesh
    vi, count = np.empty(len(me.loops), np.int32), np.empty(len(me.polygons), np.int32)
    me.loops.foreach_get('vertex_index', vi), me.polygons.foreach_get('loop_total', count)
    n = len(me.vertices)
    held = np.bincount(vi, weights=np.repeat(chosen, count).astype(np.float64), minlength=n) > 0
    beside = np.bincount(vi, weights=np.repeat(~chosen, count).astype(np.float64), minlength=n) > 0
    bm = bmesh.new()
    bm.from_mesh(me)
    border = np.array([v.is_boundary for v in bm.verts], bool)
    bm.free()
    return (held & ~beside & ~border).astype(np.float32)


def _world_cell(ob, chosen):
    """How wide a typical face among the chosen ones is, in world metres: the object may be scaled."""
    me = ob.data
    area, normal = np.empty(len(me.polygons), np.float32), np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get('area', area), me.polygons.foreach_get('normal', normal)
    m = np.array(ob.matrix_world.to_3x3(), np.float64)
    grow = 1.0
    if abs(np.linalg.det(m)) > 1e-12:                                      # an area with normal n grows by |det M| |M^-T n|
        grow = abs(np.linalg.det(m)) * np.linalg.norm(normal.reshape(-1, 3)[chosen].astype(np.float64) @ np.linalg.inv(m), axis=1)
    return max(1e-6, math.sqrt(float(np.median(area[chosen] * grow))))


CLOSE_FACES = 8e6       # what one close-up may divide into: a face costs 2.2 to 2.7 KB of main memory at render (measured by
#                         the second review: 5.9 million faces 15.7 GB, 23.6 million 51.6 GB), and a worker has 60 GB for all


def close_up(P, grid=0.01, s=None, d=None):
    """Real relief where the camera is close: the faces of the surface between s = (s0, s1) and d = (d0, d1) are
    divided until they are about `grid` metres wide, and the material moves them by the large shapes that the ground under
    them does not have: ruts, patches, holes, setts standing out of their joints. On a course's ground, after
    write_back, those are in the course's mesh already (ask it for them with `course.mesh(detail=...)`); what is
    left to move is under 3 mm. The fine relief (stones, cracks, saw cuts) stays shading.

    Nothing is cut out: the objects stay whole and keep their names, the division is a modifier on them (geometry
    nodes, at render time; 1 m2 at 1 cm is 10 000 faces), so whoever looks for the ground afterwards (water,
    undergrowth, a simulation) finds all of it. A call that would make more than 8 million faces (about 20 GB of
    main memory at render) is refused before anything is changed, with the length the window can have at this
    grid: a long take gets windows that follow its camera, or none (at speed the blur hides relief under 3 mm).
    Every call says anew where the close-up is. `grid` is in world metres, also on a scaled
    object. The points on the border of an object do not move (no gap opens), so a repair that lies across the join
    of two pieces is not raised there; and an object that has no point that could move (a ground of one face, a
    window narrower than two faces) stays undivided, a line says so and it is not in what is returned.
    Returns [(object, levels, faces at render time)]."""
    bpy = _bpy()
    bpy.context.view_layer.update()                                        # where the objects are and how they are scaled, also when just placed
    if d is None and P.width is not None:                                  # never the land beside: only what the surface covers
        d = (P.d0, P.d1)
    plan = []                                                              # first what would be done, so that a call that is
    for ob in list(P.objects):                                             # refused has changed nothing
        me = ob.data
        if ob.get('part') in ('left', 'right'):                              # a course's sides carry the paving's edge and its dirt,
            continue                                                         # nothing a camera sees as relief: they stay as they are
        sv, dv = _values(me, 's')[0], _values(me, 'd')[0]
        inside = np.ones(len(sv), bool)
        if s is not None:
            inside &= (sv >= min(s)) & (sv <= max(s))
        if d is not None:
            inside &= (dv >= min(d)) & (dv <= max(d))
        idx = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get('material_index', idx)
        mine = [i for i, m in enumerate(me.materials) if m == P.material]
        chosen = _faces(me, inside) & np.isin(idx, mine)
        levels, mask = 0, None
        if chosen.any():
            mask = _may_move(me, chosen)
            if not mask.any():                                               # dividing it would cost faces and move nothing
                print('PAVE close_up: no point of %s in the window can move (each lies on the border of the object or of the window): '
                      'it stays undivided; give the ground more faces or the window more room' % ob.name)
                chosen = np.zeros(len(chosen), bool)
        if chosen.any():
            cell = _world_cell(ob, chosen)
            want = max(0, int(math.ceil(math.log2(cell / grid) - 0.25)))     # once more only when a fifth too wide: every level is four times the faces
            levels = min(6, want)
            if want > levels:
                print('PAVE close_up: %s is divided to %.3f m, not to %.3f m: its faces are %.2f m wide and a close-up divides six times '
                      'at most' % (ob.name, cell / 64, grid, cell))
        plan.append((ob, chosen, levels, int(chosen.sum()) * 4 ** levels, mask))
    total = sum(p[3] for p in plan)
    if total > CLOSE_FACES:
        reach = ((max(s) - min(s)) if s is not None else (P.s1 - P.s0)) * CLOSE_FACES / total
        raise ValueError('close_up: %.1f million faces at %.3f m is more than a render holds beside the rest of a scene (%.0f million, '
                         'about 20 GB): at this grid the window can be %.0f m long. Give windows that follow the camera, or a coarser '
                         'grid' % (total / 1e6, grid, CLOSE_FACES / 1e6, reach))
    made = []
    for ob, chosen, levels, faces, mask in plan:                           # every call says anew where the close-up is: what an
        me = ob.data                                                       # earlier call divided elsewhere is whole again
        md = ob.modifiers.get(PREFIX + 'close')
        if md is not None and not (levels and chosen.any()):
            ob.modifiers.remove(md)
        if not chosen.any():
            for name in ('pave_win', 'pave_close'):
                if me.attributes.get(name) is not None:
                    me.attributes.remove(me.attributes[name])
            continue
        attr = me.attributes.get('pave_win') or me.attributes.new('pave_win', 'BOOLEAN', 'FACE')
        attr.data.foreach_set('value', chosen)
        attr = me.attributes.get('pave_close') or me.attributes.new('pave_close', 'FLOAT', 'POINT')
        attr.data.foreach_set('value', mask)
        if levels:
            md = ob.modifiers.get(PREFIX + 'close') or ob.modifiers.new(PREFIX + 'close', 'NODES')
            md.node_group = _close_group(levels)
        made.append((ob, levels, faces))
    P.mode, P._window = 'true', (s, d)
    _build(P)
    return made
