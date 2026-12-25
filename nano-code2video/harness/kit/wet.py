# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Water where it lies and where it runs: on a pane seen through it, in the hollows of a ground, in and on
surfaces, in the air in front of a camera that moves. Blender 4.5, bpy + numpy (numpy alone for the simulations).

    import sys; sys.path.insert(0, "/home/c2v/kit"); import wet

Reviewers of earlier films wrote "wet ground shines too evenly" and "rain looks pasted on". Both are what water
looks like when it is a property of a material or a layer over the picture. Here it is a thing with causes: drops
arrive at the rate and from the side the rain and the pane's own speed give, they grow, run, are pushed and are
swept; water stands where the ground is low and nowhere else; a surface is wet by what it is made of and by where
it lies. Everything is worked out once while the scene is built (plain numpy, the same result for the same seed)
and put into the file as plain data: points with attributes, Geometry Nodes that read Scene Time, keyed node
values, packed pictures. No physics, no cache, nothing that needs Python (the one driver, in veil(), reads the
shutter from the render settings and is no script). See cards/wet.md.

On glass:    pane(name, glass_obj, ...)       drops on a pane seen through it: each a small lens; they arrive, stick,
                                              creep, run, merge, leave runs, are swept by an arm; water thrown
                                              over the pane is one sheet with thickness and dirt; returns and
                                              saves the table of every drop that lands during the shot
             glass(name)                      a material for a pane that is one sheet of faces
On ground:   puddles(name, ground, ...)       standing water in the hollows of a ground, with shore, wet margin,
                                              rings from rain and from things that pass through
             pond(objects, depth, ...)        the same water for flat objects that something else laid out
Dry:         dry(value)                       one value for all of the above: 1 makes every call do nothing
On surfaces: wetten(material, amount, ...)    wet asphalt, stone, wood, metal, cloth, leaves, each in its own way and
                                              unevenly: by height, slope, cavities, traffic
In the air:  veil(name, camera, ...)          rain seen from a camera that stands or moves fast: near drops that the
                                              shutter draws out along their way past the camera, far rain as a veil
Numbers:     rain_density, fall_speed, simulate, basins, chart_flat, chart_mesh, table   (no bpy: for programs
                                              that are not Blender, and for tests)

Units are metres, seconds and radians unless a name says otherwise (`_mm`, `_deg`, `_mm_h`). Time 0 is frame 1.
The scene builders print a line starting with `WET` that reports their cost. After calling
one, LOOK at a crop.
"""
from contextlib import contextmanager
import hashlib
import heapq
import json
import math
import os
import sys
import tempfile
import time

import numpy as np

_warn = sys.modules['compose_warn'].printer('wet') if 'compose_warn' in sys.modules else print
G = 9.81
SIGMA, RHO = 0.072, 1000.0                  # water: surface tension N/m, density kg/m3
CAPILLARY = math.sqrt(SIGMA / (RHO * G))    # 2.7 mm: a drop taller than about twice this flattens under its weight
# kinds of water on a pane (the attribute `kind` of the points, `kind` in a segment)
ARRIVED, BEAD, RESIDUE, SHEET, RELEASE, TRACK, SPATTER, BEFORE = 0, 1, 2, 3, 4, 5, 6, 7
KINDS = ('arrived', 'bead', 'residue', 'sheet', 'release', 'track', 'spatter', 'before')
# How water sits on a glass, by name: the angle at a drop's edge, the width at which a drop on an upright pane
# begins to slide, and how much of a film a blade leaves. On a pane that leans 30 degrees from level the largest
# drop that stays is 8.6 mm across on clean wiped glass, 7.4 mm on glass with a thin oily film of dirt on it (most
# glass outdoors), 2.9 mm on a water-repellent coat.
SURFACES = dict(untreated=(30.0, 6.1, 1.3), filmed=(65.0, 5.2, 1.0), repellent=(110.0, 2.05, 0.25))


def _say(what, t0, **kw):
    print('WET %s: %s (%.1f s)' % (what, ', '.join('%s %s' % (k, v) for k, v in kw.items()), time.time() - t0), flush=True)


# ------------------------------------------------------------------ rain: how many drops, how large, how fast
def rain_density(rain_mm_h, d_min_mm=0.0):
    """Raindrops per cubic metre of air whose diameter is d_min_mm or more, in rain of this rate (the size
    distribution of Marshall and Palmer: 8000 exp(-L d) per m3 and mm, L = 4.1 R^-0.21 per mm)."""
    if rain_mm_h <= 0:
        return 0.0
    lam = 4.1 * max(float(rain_mm_h), 1e-3) ** -0.21
    return 8000.0 / lam * math.exp(-lam * d_min_mm)


def fall_speed(d_mm):
    """How fast a raindrop of this diameter falls, in m/s (Atlas, Srivastava and Sekhon): 4 m/s at 1 mm, 6.5 at 2,
    8.8 at 4."""
    return np.maximum(9.65 - 10.3 * np.exp(-0.6 * np.asarray(d_mm, float)), 0.3)


def _diameters(u, rain_mm_h, d_min_mm):
    """Diameters in mm for numbers u in [0, 1): the share of drops above d_min_mm that are smaller."""
    lam = 4.1 * max(float(rain_mm_h), 1e-3) ** -0.21
    return np.minimum(d_min_mm - np.log(1.0 - np.asarray(u, float)) / lam, 6.0)     # larger drops break up in the air


# ------------------------------------------------------------------ numbers that do not depend on the order of drawing
_MASK = (1 << 64) - 1


def _u1(i, salt):
    """A number in [0, 1) for the integer i: the same whatever else was drawn before (splitmix64). Leaving a drop
    out of a simulation therefore changes no number of any other drop."""
    z = (int(i) * 0x9E3779B97F4A7C15 + int(salt) * 0x94D049BB133111EB) & _MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK
    return ((z ^ (z >> 31)) >> 11) / 9007199254740992.0


def _u(ids, salt):
    """The same for an array of integers."""
    with np.errstate(over='ignore'):
        z = np.atleast_1d(np.asarray(ids)).astype(np.int64).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)
        z = z + np.uint64((int(salt) * 0x94D049BB133111EB) & _MASK)
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        z = z ^ (z >> np.uint64(31))
    return (z >> np.uint64(11)).astype(np.float64) / 9007199254740992.0


_DERIVED = 1 << 62


def _key(a, b):
    """A number of its own for the b-th thing that a made (a bead left by a drop, a film left by a blade). It
    never equals the number of a drop that arrived, and it does not depend on what else is on the pane."""
    z = (int(a) * 0x9E3779B97F4A7C15 + (int(b) + 1) * 0xD1B54A32D192ED03) & _MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK
    return ((z ^ (z >> 31)) >> 2) | _DERIVED


# ------------------------------------------------------------------ a pane laid out flat
class Chart:
    """A pane as a chart: x runs to the right and y up, in metres, as someone on the dry side sees it. P and N
    hold the pane's own (local) position and outward normal at the nodes of a grid over the chart; `inside` says
    which nodes lie on the pane (a pane need not be a rectangle)."""

    def __init__(self, width, height, P, N, inside, frame=None):
        self.W, self.H = float(width), float(height)
        self.P, self.N, self.inside = np.asarray(P, float), np.asarray(N, float), np.asarray(inside, bool)
        self.ny, self.nx = self.inside.shape
        self.gx, self.gy = self.W / (self.nx - 1), self.H / (self.ny - 1)
        tx, ty = np.gradient(self.P, self.gx, axis=1), np.gradient(self.P, self.gy, axis=0)
        wx, wy = np.ones(self.nx), np.ones(self.ny)
        wx[[0, -1]], wy[[0, -1]] = 0.5, 0.5                     # a node on the edge stands for half a cell
        self.cell_area = np.linalg.norm(np.cross(tx, ty), axis=2) * self.gx * self.gy * wy[:, None] * wx[None, :]
        self.area = float((self.cell_area * self.inside).sum())
        self.Tx = tx / np.maximum(np.linalg.norm(tx, axis=2, keepdims=True), 1e-12)
        self.Ty = ty / np.maximum(np.linalg.norm(ty, axis=2, keepdims=True), 1e-12)
        self.frame = frame          # (origin, ex, ey): the chart is the projection on this plane; None: a UV chart
        self.made = None            # chart_flat: the numbers it was made from
        self.flat = bool(np.abs(self.N - self.N.reshape(-1, 3).mean(0)).max() < 1e-6)

    def _node(self, x, y):
        i = np.clip(np.rint(np.asarray(x, float) / self.gx).astype(int), 0, self.nx - 1)
        j = np.clip(np.rint(np.asarray(y, float) / self.gy).astype(int), 0, self.ny - 1)
        return j, i

    def on(self, x, y):
        """Is this chart point on the pane?"""
        x, y = np.asarray(x, float), np.asarray(y, float)
        j, i = self._node(x, y)
        return (x >= 0) & (x <= self.W) & (y >= 0) & (y <= self.H) & self.inside[j, i]

    def at(self, x, y):
        """Local position and outward normal at chart points (bilinear between the nodes)."""
        fx = np.clip(np.asarray(x, float) / self.gx, 0, self.nx - 1 - 1e-9)
        fy = np.clip(np.asarray(y, float) / self.gy, 0, self.ny - 1 - 1e-9)
        i, j = fx.astype(int), fy.astype(int)
        a, b = (fx - i)[..., None], (fy - j)[..., None]

        def mix(F):
            return (F[j, i] * (1 - a) + F[j, i + 1] * a) * (1 - b) + (F[j + 1, i] * (1 - a) + F[j + 1, i + 1] * a) * b
        n = mix(self.N)
        return mix(self.P), n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)

    def tangents(self, x, y):
        """The unit directions of x and y on the pane at chart points, in the pane's local space."""
        j, i = self._node(x, y)
        return self.Tx[j, i], self.Ty[j, i]

    def xy(self, p):
        """Chart coordinates of local points near the pane."""
        p = np.asarray(p, float)
        if self.frame is not None:
            o, ex, ey = self.frame
            return np.stack([(p - o) @ ex, (p - o) @ ey], -1)
        sj, si = max(1, self.ny // 24), max(1, self.nx // 24)   # a UV chart: start at the nearest of a few nodes, then step along the tangents
        jj, ii = np.meshgrid(np.arange(0, self.ny, sj), np.arange(0, self.nx, si), indexing='ij')
        P = self.P[jj, ii].reshape(-1, 3)
        pts = p.reshape(-1, 3)
        d = np.concatenate([((pts[c:c + 512, None, :] - P[None]) ** 2).sum(-1).argmin(1) for c in range(0, len(pts), 512)])
        x, y = ii.ravel()[d] * self.gx, jj.ravel()[d] * self.gy
        for _ in range(6):
            q, _n = self.at(x, y)
            q = q.reshape(-1, 3)
            tx, ty = self.tangents(x, y)
            r = pts - q
            x = np.clip(x + (r * tx).sum(1), 0, self.W)
            y = np.clip(y + (r * ty).sum(1), 0, self.H)
        return np.stack([x, y], -1).reshape(p.shape[:-1] + (2,))


def _plain(v):
    """A value as JSON carries it: arrays as lists (a float is written so that it reads back to the bit)."""
    if isinstance(v, dict):
        return dict((str(k), _plain(x)) for k, x in v.items())
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, (np.floating, np.integer, np.bool_)):
        return v.item()
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    raise TypeError('not plain: %r' % type(v))


def chart_flat(width, height, origin=(0.0, 0.0, 0.0), right=(1.0, 0.0, 0.0), up=(0.0, 0.0, 1.0), res=None):
    """The chart of a flat rectangular pane given by numbers: its lower left corner (seen from the dry side), the
    direction to the right and the direction up. The outward normal is up x right."""
    ex, ey = np.asarray(right, float), np.asarray(up, float)
    ex, ey = ex / np.linalg.norm(ex), ey / np.linalg.norm(ey)
    nx = ny = 2 if res is None else int(res)
    X, Y = np.meshgrid(np.linspace(0, width, nx), np.linspace(0, height, ny))
    o = np.asarray(origin, float)
    P = o + X[..., None] * ex + Y[..., None] * ey
    n = np.cross(ey, ex)
    N = np.broadcast_to(n / np.linalg.norm(n), P.shape).copy()
    ch = Chart(width, height, P, N, np.ones((ny, nx), bool), frame=(o, ex, ey))
    ch.made = dict(width=float(width), height=float(height), origin=_plain(origin), right=_plain(right), up=_plain(up),
                   res=None if res is None else int(res))      # the numbers that make it again
    return ch


def _raster(tri_xy, tri_val, nx, ny, gx, gy):
    """Values at the nodes of a grid from triangles given in grid coordinates (barycentric)."""
    out = np.zeros((ny, nx, tri_val.shape[2]))
    hit = np.zeros((ny, nx), bool)
    for t in range(len(tri_xy)):
        (ax, ay), (bx, by), (cx, cy) = tri_xy[t]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-18:
            continue
        i0, i1 = max(0, int(math.floor(min(ax, bx, cx) / gx))), min(nx - 1, int(math.ceil(max(ax, bx, cx) / gx)))
        j0, j1 = max(0, int(math.floor(min(ay, by, cy) / gy))), min(ny - 1, int(math.ceil(max(ay, by, cy) / gy)))
        if i1 < i0 or j1 < j0:
            continue
        X, Y = np.meshgrid(np.arange(i0, i1 + 1) * gx, np.arange(j0, j1 + 1) * gy)
        w0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
        w1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
        w2 = 1.0 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        v = w0[..., None] * tri_val[t, 0] + w1[..., None] * tri_val[t, 1] + w2[..., None] * tri_val[t, 2]
        out[j0:j1 + 1, i0:i1 + 1][m] = v[m]
        hit[j0:j1 + 1, i0:i1 + 1][m] = True
    return out, hit


def _spread(val, hit, times=4):
    """Give the nodes next to the covered ones the mean of their covered neighbours (so that a point at the edge
    of the pane is interpolated from sensible numbers)."""
    val, have = val.copy(), hit.copy()
    for _ in range(times):
        if have.all():
            break
        pv = np.pad(val * have[..., None], ((1, 1), (1, 1), (0, 0)))
        ph = np.pad(have.astype(float), 1)
        s = pv[:-2, 1:-1] + pv[2:, 1:-1] + pv[1:-1, :-2] + pv[1:-1, 2:]
        c = ph[:-2, 1:-1] + ph[2:, 1:-1] + ph[1:-1, :-2] + ph[1:-1, 2:]
        new = (~have) & (c > 0)
        val[new] = s[new] / c[new][:, None]
        have = have | new
    return val, have


def chart_mesh(tri_p, tri_n, tri_uv=None, up=(0.0, 0.0, 1.0), outside=1.0, res=160):
    """The chart of a pane given as triangles in its local space: tri_p (m, 3, 3) corner positions, tri_n (m, 3, 3)
    corner normals. Without tri_uv the chart is the pane seen square on (its projection on the plane that fits it
    best: true to scale for a flat pane, within a few percent for one that curves gently); with tri_uv
    (m, 3, 2), the corners' coordinates in a UV map, the chart is that map scaled to metres (for a pane that
    curves far round, a visor). up: the direction that is up for the pane, in its local space. outside: +1 when
    the normals point to the wet side, -1 when they point to the dry side."""
    tri_p, tri_n = np.asarray(tri_p, float), np.asarray(tri_n, float) * float(outside)
    fn = np.cross(tri_p[:, 1] - tri_p[:, 0], tri_p[:, 2] - tri_p[:, 0])
    frame = None
    if tri_uv is None:
        n = tri_n.reshape(-1, 3).mean(0)
        if np.linalg.norm(n) < 1e-9:
            n = fn.sum(0) * float(outside)
        if np.linalg.norm(n) < 1e-9:
            raise ValueError('wet: supply the outer sheet of the pane, not both sides of a solid')
        n = n / np.linalg.norm(n)
        ey = np.asarray(up, float) - np.dot(up, n) * n
        if np.linalg.norm(ey) < 0.2:                           # a pane that lies flat: its local +Y is "up"
            ey = np.array([0.0, 1.0, 0.0]) - n[1] * n
            if np.linalg.norm(ey) < 0.2:
                ey = np.array([1.0, 0.0, 0.0]) - n[0] * n
        ey = ey / np.linalg.norm(ey)
        ex = np.cross(n, ey)
        o = tri_p.reshape(-1, 3).mean(0)
        xy = np.stack([(tri_p - o) @ ex, (tri_p - o) @ ey], -1)
        lo = xy.reshape(-1, 2).min(0)
        xy = xy - lo
        frame = (o + lo[0] * ex + lo[1] * ey, ex, ey)
    else:
        uv = np.asarray(tri_uv, float)
        du1, du2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        det = du1[:, 0] * du2[:, 1] - du1[:, 1] * du2[:, 0]
        ok = np.abs(det) > 1e-14
        e1, e2 = tri_p[:, 1] - tri_p[:, 0], tri_p[:, 2] - tri_p[:, 0]
        pu = (e1 * du2[:, 1:2] - e2 * du1[:, 1:2])[ok] / det[ok][:, None]         # metres per unit of u, of v
        pv = (e2 * du1[:, 0:1] - e1 * du2[:, 0:1])[ok] / det[ok][:, None]
        w = np.linalg.norm(fn, axis=1)[ok]
        su = float((np.linalg.norm(pu, axis=1) * w).sum() / w.sum())
        sv = float((np.linalg.norm(pv, axis=1) * w).sum() / w.sum())
        lo = uv.reshape(-1, 2).min(0)
        xy = (uv - lo) * np.array([su, sv])
        # seen from the dry side x must run to the right: the chart's x cross y points at the viewer, against the outward normal
        if float((np.cross(pu, pv) * tri_n[ok].mean(1)).sum()) > 0:
            xy[..., 0] = xy[..., 0].max() - xy[..., 0]
    W, H = float(xy[..., 0].max()), float(xy[..., 1].max())
    g = max(W, H) / max(8, int(res))
    nx, ny = max(2, int(math.ceil(W / g)) + 1), max(2, int(math.ceil(H / g)) + 1)
    val, hit = _raster(xy, np.concatenate([tri_p, tri_n], 2), nx, ny, W / (nx - 1), H / (ny - 1))
    val, _have = _spread(val, hit)
    if frame is not None:                                       # nodes off the pane: the plane itself
        X, Y = np.meshgrid(np.linspace(0, W, nx), np.linspace(0, H, ny))
        plane = frame[0] + X[..., None] * frame[1] + Y[..., None] * frame[2]
        val[~_have, :3] = plane[~_have]
        val[~_have, 3:] = np.cross(frame[2], frame[1])
    N = val[..., 3:]
    N = N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
    return Chart(W, H, val[..., :3], N, hit, frame=frame)


# ------------------------------------------------------------------ a blade that sweeps, as a series of positions
def _plain_forms(chart, seconds, fps, sweeps, splashes):
    """What simulate is given as pane() takes it, where no object of a scene is needed: a sweep as dict(pivot=
    (u, v), reach=, angle=) in shares of the chart, a splash with frame= (frame 1 is second 0). A sweep by an
    arm object is in a scene: only pane() can follow it, and a program without a scene is told so."""
    sw, sp = [], []
    for s in sweeps:
        if 't' in s:
            sw.append(s)
        elif 'pivot' in s:
            sw.append(dict(sweep_arc((s['pivot'][0] * chart.W, s['pivot'][1] * chart.H), s['reach'], s['angle'], rate=s.get('rate'),
                                     seconds=seconds + 1.0 / fps), width=s.get('width', 0.008)))
        else:
            raise ValueError('wet.simulate: a sweep is dict(t=, a=, b=) in seconds and chart metres (wet.sweep_arc makes one) or '
                             'dict(pivot=, reach=, angle=); an arm object is followed by wet.pane only')
    for s in splashes:
        if 't' not in s and 'frame' in s:
            s = dict(s, t=(float(s['frame']) - 1.0) / fps)
        if 't' not in s:
            raise ValueError('wet.simulate: a splash needs t= (seconds from the start) or frame= (frame 1 is the start)')
        sp.append(s)
    return sw, sp


def sweep_arc(pivot, reach, angle, rate=None, seconds=None):
    """A blade on an arm that turns about a point of the pane, for simulate(sweeps=[...]).
    pivot    (x, y) of the arm's axis in chart metres (it may lie off the pane)
    reach    (near, far): the blade is the part of the arm between these distances from the axis
    angle    the arm's angle in radians, counted from the chart's x axis towards y: a function of the time in
             seconds, or an array of values `rate` to the second from time 0
    Returns dict(t=, a=, b=): the times and the chart positions of the blade's two ends."""
    if callable(angle):
        t = np.arange(0.0, float(seconds) + 1e-9, 1.0 / 240.0)
        ang = np.array([float(angle(float(s))) for s in t])
    else:
        ang = np.asarray(angle, float)
        t = np.arange(len(ang)) / float(rate)
    d = np.stack([np.cos(ang), np.sin(ang)], 1)
    p = np.asarray(pivot, float)
    return dict(t=t, a=p + d * float(reach[0]), b=p + d * float(reach[1]))


def _series(t_want, t, v):
    """Values of a series at other times (linear, held at both ends)."""
    v = np.asarray(v, float)
    if v.ndim == 1:
        return np.interp(t_want, t, v)
    flat = v.reshape(len(v), -1)
    return np.stack([np.interp(t_want, t, flat[:, k]) for k in range(flat.shape[1])], 1).reshape((len(t_want),) + v.shape[1:])


# ------------------------------------------------------------------ drops on a pane, simulated
class Drops:
    """What simulate() returns: the pieces of the picture and the table that goes with them.
    seg      dict of arrays, one entry per piece (a piece is one drop, or one stretch of a drop's way, between two
             moments): t0, t1, x0, y0, x1, y1 (chart metres), r0, r1 (contact radius), kind, drop (the id of the
             arrival that made it, -1 for water that did not arrive during the shot), key (a number of its own
             for every drop, the same for all its pieces and the same whatever else is on the pane), uid (the
             keys counted through: small numbers), dirty, hx, hy (the way it heads), run, speed, aux (length of
             a track), h0, h1 (height)
    events   the table: a list of dicts sorted by time, kinds `drop`, `wipe`, `splash`
    stats    counts and what was decided (smallest drop, most drops alive at once, ...)
    Times in seg and events count from the simulation's own beginning; table() gives the events on the scene's
    clock."""

    def __init__(self, chart, seg, events, stats, t0=0.0):
        self.chart, self.seg, self.events, self.stats = chart, seg, events, stats
        self.t0 = float(t0)         # the second on the scene's clock at which this simulation's time 0 lies
        self.recipe = None          # simulate(): its own arguments as plain numbers, where they are (see again())
        self.skin = None            # the pane's skin as arrays (see _Skin.pack): thrown water frame by frame, blade passes

    def table(self, pane=None, t0=None, recipe=False, heard_mm=None):
        """The table on the scene's clock, as a list of events that channels.save(events=...) takes: one event
        `wet` that names the simulation (its digest, its length), then every `drop`, `wipe` and `splash` with `t`
        counted from the first frame of the first shot. pane: a name written into every event. t0: the scene
        second at which this simulation began (given, it becomes the simulation's own t0: the digest binds it). recipe=True: the event `wet` also carries the
        numbers this simulation was made from, so that whoever has the events alone can make it again (again()).
        heard_mm: only the drops of this size (mm in the air) and more, the ones that are heard singly; the mass
        of the rain is for hits() and channels()."""
        if t0 is not None:
            self.t0 = float(t0)
        t0 = self.t0
        out = [dict(t=round(t0, 4), kind='wet', digest=self.digest(), drops=int(self.stats.get('arrivals', 0)),
                    seconds=round(float(self.stats.get('length', 0.0)), 4))]
        if recipe:
            if self.recipe is None:
                raise ValueError('wet: no recipe: it takes a chart from chart_flat() and arguments that are plain numbers')
            out[0]['recipe'] = dict(self.recipe, t0=t0)
        for e in self.events:
            e = dict(e, t=round(e['t'] + t0, 4))
            for k in ('until', 'swept'):
                if k in e:
                    e[k] = round(e[k] + t0, 4)
            if heard_mm is not None and e['kind'] == 'drop' and e['size'] < heard_mm:
                continue
            out.append(e)
        if pane is not None:
            for e in out:
                e['pane'] = str(pane)
        return out

    def channels(self, rate, steps, t0=0.0, name='rain'):
        """The mass of the rain as channels for channels.save (thousands of drops a second cannot be events that
        are heard one by one): for `steps` rows at `rate` to the second from scene second t0, `<name>_rate`
        (steps, 2): drops a second that land on the left and on the right half of the pane (as the dry side
        sees it), and `<name>_power` (steps, 2): their strengths summed, a second."""
        ev = [e for e in self.events if e['kind'] == 'drop']
        row = np.floor((np.array([e['t'] for e in ev], float) + self.t0 - float(t0)) * float(rate)).astype(int)
        side = (np.array([e['u'] for e in ev], float) >= 0.5).astype(int)
        ok = (row >= 0) & (row < int(steps))
        cnt, pw = np.zeros((int(steps), 2)), np.zeros((int(steps), 2))
        np.add.at(cnt, (row[ok], side[ok]), 1.0)
        np.add.at(pw, (row[ok], side[ok]), np.array([e['strength'] for e in ev], float)[ok])
        return {name + '_rate': cnt * float(rate), name + '_power': pw * float(rate)}

    def __len__(self):
        return len(self.seg['t0'])

    def without(self, skip):
        """The same simulation with some drops filtered out of the picture and of the table: every piece of
        such a drop is gone (the drop itself, the trail and the beads it left, the droplets it threw), and
        nothing else has changed. skip: ids, or a function of a `drop` event that returns True. What the drop
        took up on its way still ends where it was taken up."""
        if callable(skip):
            ids = [e['id'] for e in self.events if e['kind'] == 'drop' and skip(e)]
        else:
            ids = [int(i) for i in skip]
        ids = np.array(sorted(set(ids)), np.int64)
        if not len(ids):
            return self
        gone = np.isin(self.seg['drop'], ids)
        seg = {k: v[~gone] for k, v in self.seg.items()}
        out = set(ids.tolist())
        events = [e for e in self.events if not (e['kind'] == 'drop' and e['id'] in out)]
        n = len(self.events) - len(events)
        stats = dict(self.stats, pieces=int((~gone).sum()), arrivals=int(self.stats.get('arrivals', 0)) - n,
                     drops_shown=int(self.stats.get('drops_shown', 0)) - n, filtered=n)
        d = Drops(self.chart, seg, events, stats, self.t0)
        d.skin = self.skin
        return d

    def alive(self, t):
        """Indices of the pieces that exist at time t."""
        return np.nonzero((self.seg['t0'] <= t) & (t < self.seg['t1']))[0]

    def state(self, t):
        """(x, y, r, index) of everything on the pane at time t."""
        i = self.alive(t)
        s = self.seg
        f = ((t - s['t0'][i]) / np.maximum(s['t1'][i] - s['t0'][i], 1e-9))
        return s['x0'][i] + (s['x1'][i] - s['x0'][i]) * f, s['y0'][i] + (s['y1'][i] - s['y0'][i]) * f, s['r0'][i] + (s['r1'][i] - s['r0'][i]) * f, i

    def digest(self):
        """One sha256 over everything save() keeps: the pieces, the table, the pane's skin, the chart (where the
        pane is and how large), the clock and what was decided. The same for the same call; the time the
        simulation took is left out, it differs from run to run."""
        h = hashlib.sha256()
        for k, v in sorted(_payload(self, digest=True).items()):
            v = np.asarray(v)
            h.update(json.dumps([k, list(v.shape), v.dtype.str]).encode())
            h.update(np.ascontiguousarray(v).tobytes())
        return h.hexdigest()


_DISCS = {}


def _disc(k):
    """The cells within k cells of a centre, as offsets."""
    if k not in _DISCS:
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        m = yy * yy + xx * xx <= k * k
        _DISCS[k] = (yy[m].astype(np.int64), xx[m].astype(np.int64))
    return _DISCS[k]


def _noise2(ny, nx, pitch, salt):
    """A smooth field of 0..1 over a grid of cells: one random value every `pitch` cells, blended between them."""
    my, mx = int(ny / pitch) + 3, int(nx / pitch) + 3
    g = _u(np.arange(my * mx, dtype=np.int64), salt).reshape(my, mx)
    fy, fx = np.arange(ny) / float(pitch), np.arange(nx) / float(pitch)
    j, i = fy.astype(int), fx.astype(int)
    b, a = (fy - j)[:, None], (fx - i)[None, :]
    b, a = b * b * (3 - 2 * b), a * a * (3 - 2 * a)
    J, I = j[:, None], i[None, :]
    return (g[J, I] * (1 - a) + g[J, I + 1] * a) * (1 - b) + (g[J + 1, I] * (1 - a) + g[J + 1, I + 1] * a) * b


class _Skin:
    """What lies on a pane besides its drops, on a grid of cells a few millimetres wide: thrown water as a sheet
    (how thick it is in every cell, and how much dirt is in it), the film of dirt it leaves on the glass, and the
    moment at which a blade last passed each cell. The sheet is one body of water: it arrives as a front, is
    carried by gravity and by the air the faster the thicker it is, so that it thins from where it comes, tears
    where it has become thin, and pulls back into the thick rims of what is left; a blade takes all of it along
    and leaves it as a line where it turns round."""

    def __init__(self, chart, cell, fps, seed, contact_deg, air_grip, max_tiles):
        self.ch, self.fps, self.seed, self.max_tiles = chart, float(fps), int(seed), int(max_tiles)
        self.nx, self.ny = max(8, int(round(chart.W / cell))), max(8, int(round(chart.H / cell)))
        self.dx, self.dy = chart.W / self.nx, chart.H / self.ny
        self.X, self.Y = np.meshgrid((np.arange(self.nx) + 0.5) * self.dx, (np.arange(self.ny) + 0.5) * self.dy)
        self.on = np.asarray(chart.on(self.X, self.Y), bool)
        self.tx, self.ty = chart.tangents(self.X, self.Y)
        shape = (self.ny, self.nx)
        self.h, self.m, self.D = np.zeros(shape), np.zeros(shape), np.zeros(shape)
        self.push = None                                        # the way thrown water still goes by itself
        self.pending = []                                       # fronts that have not crossed the pane yet
        self.last = np.full(shape, -1e3)                        # when a blade last passed
        self.band = np.zeros(shape, bool)                       # what a blade reaches at all
        self.passes, self.cur, self.ridge, self.line, self.strip = [], {}, {}, {}, {}
        self.active = False
        self.tiles, self.f_first, self.f_next = [], None, None
        # the frames are kept in stretches, [first frame, how many]: one from each throw on, for at most max_tiles
        # frames past the last throw in it; between two throws far apart nothing is kept (idle)
        self.starts, self.until, self.idle = [], 0, False
        self.t_dry, self.last0 = None, None                     # since when nothing is left; `last` at time 0
        self.mob = 0.55 + 0.9 * _noise2(self.ny, self.nx, 0.03 / self.dx, seed * 7 + 1)
        # how thin the water can lie before it tears: on clean glass a film of a few hundredths of a millimetre
        # holds, on a coated pane nothing thinner than a fifth of a millimetre does
        self.hb = 30e-6 * (contact_deg / 30.0) ** 1.5 * (0.4 + 1.4 * _noise2(self.ny, self.nx, 0.012 / self.dx, seed * 7 + 2))
        self.pull = 0.25 * contact_deg / 60.0                   # metres a second at which a torn edge pulls back
        self.ks = 6.0 * air_grip                                # shear of the air on a wavy film: v = ks h U^2

    def thick(self, x, y):
        """Metres of thrown water over chart points."""
        i = np.clip((np.asarray(x) / self.dx).astype(int), 0, self.nx - 1)
        j = np.clip((np.asarray(y) / self.dy).astype(int), 0, self.ny - 1)
        return self.h[j, i]

    def throw(self, s, t):
        """Water is thrown over the pane: a front that crosses it within a few frames, along `way`."""
        ch = self.ch
        x0, y0 = float(s['at'][0]) * ch.W, float(s['at'][1]) * ch.H
        size, strength, dirt = float(s.get('size', 0.4)), float(s.get('strength', 1.0)), float(s.get('dirt', 0.7))
        way = np.asarray(s.get('way', (1.0 if x0 <= 0.5 * ch.W else -1.0, 0.35)), float)
        way = way / max(float(np.linalg.norm(way)), 1e-9)
        dist = np.hypot(self.X - x0, self.Y - y0) / max(0.5 * size, 1e-6)
        env = np.clip((1.15 - dist) / 0.45, 0.0, 1.0)
        env = env * env * (3 - 2 * env)
        base = self.seed * 7 + 31 * (int(s.get('id', 0)) + 1)
        lobes = 0.35 + 1.3 * _noise2(self.ny, self.nx, 0.06 / self.dx, base + 3) ** 1.5
        ropes = 0.6 + 0.8 * _noise2(self.ny, self.nx, 0.015 / self.dx, base + 4)
        h0 = 0.0012 * strength * env * lobes * ropes * self.on
        along = (self.X - x0) * way[0] + (self.Y - y0) * way[1]
        ta = t + (along - float(along[h0 > 0].min()) if (h0 > 0).any() else along) / 9.0 \
            + 0.02 * _noise2(self.ny, self.nx, 0.04 / self.dx, base + 5)
        self.pending.append(dict(ta=ta, h0=h0, dirt=dirt, way=way * 1.2 * strength, left=h0 > 0))
        f = max(0, int(math.floor(t * self.fps)) - 1)
        if self.f_first is None:
            self.f_first = self.f_next = f
        if self.idle or not self.starts:                        # nothing is being kept: a stretch begins with this throw
            self.f_next = max(self.f_next, f)
            if not self.starts or self.f_next > self.starts[-1][0] + self.starts[-1][1]:
                self.starts.append([self.f_next, 0])
            self.idle, self.t_dry = False, None
        self.until = len(self.tiles) + self.max_tiles
        self._keep(t)                                           # up to the throw the pane is kept as it was: none of this water

    def _keep(self, t1):
        """Keep the sheet as it is for every frame whose moment has come."""
        while self.f_next / self.fps <= t1 + 1e-9 and len(self.tiles) < self.until:
            c = np.where(self.h > 0, self.m / np.maximum(self.h, 1e-12), 0.0)
            self.tiles.append(np.stack([self.h * 1000.0, np.clip(c, 0.0, 1.0), self.D], -1).astype(np.float16))
            self.starts[-1][1] += 1
            self.f_next += 1

    def _arrive(self, t1):
        for p in self.pending:
            now = p['left'] & (p['ta'] <= t1)
            if now.any():
                self.h[now] += p['h0'][now]
                self.m[now] += p['h0'][now] * p['dirt']
                if self.push is None:
                    self.push = np.zeros((2,) + self.h.shape)
                self.push[0][now], self.push[1][now] = p['way'][0], p['way'][1]
                p['left'] &= ~now
                self.active = True
        self.pending = [p for p in self.pending if p['left'].any()]

    def step(self, t1, dt, a_loc, air):
        """One step of the sheet. Returns the droplets it left behind in this step: rows of x, y, volume, dirt."""
        self._arrive(t1)
        if not self.active:
            return []
        h, m, dx, dy = self.h, self.m, self.dx, self.dy
        gx, gy = self.tx @ a_loc, self.ty @ a_loc
        ux, uy = self.tx @ air, self.ty @ air
        U = np.hypot(ux, uy)
        # gravity moves a thin film as the square of its thickness, a thick one much less than that (it is
        # no longer smooth inside); the air drags a film in proportion to its thickness, up to the few hundredths
        # of its own speed at which wind drives any water surface
        kg = 3.3e5 * h / (1.0 + (h / 4e-4) ** 1.5)
        cap = np.maximum(0.07 * U, 1e-6)
        ka = np.tanh(self.ks * h * U * U / cap) * cap / np.maximum(U, 1e-6)
        vx = self.mob * (h * kg * gx + ka * ux) * (h > 0)
        vy = self.mob * (h * kg * gy + ka * uy) * (h > 0)
        if self.push is not None:
            wet = h > 0
            vx, vy = vx + self.push[0] * wet, vy + self.push[1] * wet
            self.push *= math.exp(-dt / 0.12)
            if float(np.abs(self.push).max()) < 0.02:
                self.push = None
        for j0, j1, i0, i1, hit in self.strip.values():         # a blade is a wall: nothing flows where it has just been
            vx[j0:j1, i0:i1][hit], vy[j0:j1, i0:i1][hit] = 0.0, 0.0
        vm = float(max(np.abs(vx).max(), np.abs(vy).max()))
        n = int(min(12, max(1, math.ceil(vm * dt / (0.45 * min(dx, dy))))))
        lim = 0.45 * min(dx, dy) * n / dt
        if vm > lim:
            vx, vy = np.clip(vx, -lim, lim), np.clip(vy, -lim, lim)
        ue, un = 0.5 * (vx[:, :-1] + vx[:, 1:]), 0.5 * (vy[:-1] + vy[1:])
        oe0, oe1 = np.maximum(-vx[:, 0], 0.0), np.maximum(vx[:, -1], 0.0)
        on0, on1 = np.maximum(-vy[0], 0.0), np.maximum(vy[-1], 0.0)
        ds = dt / n
        for _ in range(n):                                      # each cell gives to the one the water goes to
            for q in (h, m):
                fe = np.where(ue > 0, q[:, :-1], q[:, 1:]) * ue * (ds / dx)
                fn = np.where(un > 0, q[:-1], q[1:]) * un * (ds / dy)
                out_x0, out_x1 = q[:, 0] * oe0 * (ds / dx), q[:, -1] * oe1 * (ds / dx)
                out_y0, out_y1 = q[0] * on0 * (ds / dy), q[-1] * on1 * (ds / dy)
                q[:, :-1] -= fe
                q[:, 1:] += fe
                q[:-1] -= fn
                q[1:] += fn
                q[:, 0] -= out_x0                               # what is pushed over the edge has left the pane
                q[:, -1] -= out_x1
                q[0] -= out_y0
                q[-1] -= out_y1
                np.maximum(q, 0.0, out=q)
        h[~self.on], m[~self.on] = 0.0, 0.0
        for s_, (j0, j1, i0, i1, hit) in self.strip.items():    # what ran in behind the blade all the same goes with it
            hs, ms = h[j0:j1, i0:i1], m[j0:j1, i0:i1]
            cv, cm = self.ridge.get(s_, (0.0, 0.0))
            cv, cm = cv + float(hs[hit].sum()) * dx * dy, cm + float(ms[hit].sum()) * dx * dy
            self.ridge[s_] = (min(cv, 3e-6), cm * min(1.0, 3e-6 / max(cv, 1e-12)))
            hs[hit], ms[hit] = 0.0, 0.0
        self.strip = {}
        # ---- where it has become thin it tears: the water there is pulled into the thicker water beside it,
        # which is how a rim grows; a thin patch with nothing thicker beside it stays as droplets
        left = []
        thin = (h > 0) & (h < self.hb)
        if thin.any():
            pad = np.pad(h, 1)
            nb = np.stack([pad[1:-1, 2:], pad[1:-1, :-2], pad[2:, 1:-1], pad[:-2, 1:-1]])
            best, hn = nb.argmax(0), nb.max(0)
            # a film tears from its edge and from the spots where it is thinnest, not everywhere at once
            thin &= (nb.min(0) <= 0.0) | (h < 0.35 * self.hb)
            share = min(1.0, self.pull * dt / min(dx, dy))
            jj, ii = np.nonzero(thin & (hn > h))
            if len(jj):
                b = best[jj, ii]
                j2 = np.clip(jj + (b == 2) - (b == 3), 0, self.ny - 1)
                i2 = np.clip(ii + (b == 0) - (b == 1), 0, self.nx - 1)
                dh, dm = h[jj, ii] * share, m[jj, ii] * share
                self.D[jj, ii] = np.minimum(1.0, self.D[jj, ii] + 0.15 * share * m[jj, ii] / np.maximum(h[jj, ii], 1e-12))
                h[jj, ii] -= dh
                m[jj, ii] -= 0.7 * dm                           # some of the dirt stays on the glass
                np.add.at(h, (j2, i2), dh)
                np.add.at(m, (j2, i2), 0.7 * dm)
            jj, ii = np.nonzero(thin & (hn <= h))
            for j, i in zip(jj.tolist(), ii.tolist()):
                c = m[j, i] / max(h[j, i], 1e-12)
                left.append((self.X[j, i], self.Y[j, i], h[j, i] * dx * dy, min(1.0, c), j * self.nx + i))
                self.D[j, i] = min(1.0, self.D[j, i] + 0.3 * c)
                h[j, i] = m[j, i] = 0.0
        dry = (h > 0) & (h < 2e-6)
        if dry.any():
            self.D[dry] = np.minimum(1.0, self.D[dry] + 0.3 * m[dry] / np.maximum(h[dry], 1e-12))
            h[dry], m[dry] = 0.0, 0.0
        self.active = bool(h.max() > 0.0) or bool(self.pending)
        return left

    def sweep(self, s, a0, b0, a1, b1, t, dt, sign):
        """Blade s goes from a0-b0 to a1-b1 in this step: it passes cells, and takes thrown water along."""
        q = np.array([a0, b0, a1, b1])
        lo, hi = q.min(0), q.max(0)
        i0, i1 = max(0, int(lo[0] / self.dx) - 2), min(self.nx, int(hi[0] / self.dx) + 3)
        j0, j1 = max(0, int(lo[1] / self.dy) - 2), min(self.ny, int(hi[1] / self.dy) + 3)
        if i1 <= i0 or j1 <= j0:
            return
        X, Y = self.X[j0:j1, i0:i1], self.Y[j0:j1, i0:i1]
        s0 = (b0[0] - a0[0]) * (Y - a0[1]) - (b0[1] - a0[1]) * (X - a0[0])
        s1 = (b1[0] - a1[0]) * (Y - a1[1]) - (b1[1] - a1[1]) * (X - a1[0])
        cr = (s0 * s1 <= 0) & (s0 != s1)
        f = np.where(cr, s0 / np.where(cr, s0 - s1, 1.0), 0.0)
        afx, afy = a0[0] + f * (a1[0] - a0[0]), a0[1] + f * (a1[1] - a0[1])
        bfx, bfy = b0[0] + f * (b1[0] - b0[0]), b0[1] + f * (b1[1] - b0[1])
        ll = np.maximum((bfx - afx) ** 2 + (bfy - afy) ** 2, 1e-12)
        u = ((X - afx) * (bfx - afx) + (Y - afy) * (bfy - afy)) / ll
        hit = cr & (u >= 0) & (u <= 1) & self.on[j0:j1, i0:i1]
        if not hit.any():
            return
        when = t + f * dt
        self.last[j0:j1, i0:i1][hit] = when[hit]
        if s not in self.cur:
            self.cur[s] = np.full(self.h.shape, np.nan, np.float32)
        self.cur[s][j0:j1, i0:i1][hit] = when[hit]
        self.line[s] = (np.array(a1, float), np.array(b1, float), sign)
        self.strip[s] = (j0, j1, i0, i1, hit)
        self.band[j0:j1, i0:i1] |= hit
        D = self.D[j0:j1, i0:i1]
        D[hit] *= 0.3                                           # each stroke takes most of the film of dirt with it
        if not self.active:
            return
        h, m = self.h[j0:j1, i0:i1], self.m[j0:j1, i0:i1]
        vol, mud = float(h[hit].sum()), float(m[hit].sum())
        h[hit], m[hit] = 0.0, 0.0
        if vol <= 0:
            return
        # the water goes before the blade; it holds a few millilitres, the rest is flung off its end
        cv, cm = self.ridge.get(s, (0.0, 0.0))
        cv, cm = cv + vol * self.dx * self.dy, cm + mud * self.dx * self.dy
        if cv > 3e-6:
            cv, cm = 3e-6, cm * 3e-6 / cv
        self.ridge[s] = (cv, cm)

    def stroke_end(self, s):
        """Blade s turns round or stops: its pass is kept, and the line of water it pushed stays as a line of dirt."""
        self.strip.pop(s, None)
        if s in self.cur:
            self.passes.append(self.cur.pop(s))
        if s in self.ridge and s in self.line:
            cv, cm = self.ridge.pop(s)
            a1, b1, sign = self.line[s]
            L = math.sqrt(max((b1[0] - a1[0]) ** 2 + (b1[1] - a1[1]) ** 2, 1e-12))
            ahead = sign * ((b1[0] - a1[0]) * (self.Y - a1[1]) - (b1[1] - a1[1]) * (self.X - a1[0])) / L
            u1 = ((self.X - a1[0]) * (b1[0] - a1[0]) + (self.Y - a1[1]) * (b1[1] - a1[1])) / (L * L)
            rd = (ahead > 0) & (ahead <= 1.6 * max(self.dx, self.dy)) & (u1 >= 0) & (u1 <= 1) & self.on
            k = int(rd.sum())
            if k and cv > 0:
                self.h[rd] += cv / (k * self.dx * self.dy)
                self.m[rd] += cm / (k * self.dx * self.dy)
                self.D[rd] = np.minimum(1.0, self.D[rd] + 0.6 * cm / cv)
                self.active = True

    def record(self, t1):
        """Keep the sheet as it is at every frame's moment that has come, while there is something to keep."""
        if self.f_first is None or self.idle:
            return
        if self.active:
            self.t_dry = None
        elif self.t_dry is None:
            self.t_dry = t1
        if self.t_dry is not None and t1 > self.t_dry + 2.0:    # two more strokes have cleared what they clear
            self.idle = True                                    # nothing more is kept until water is thrown again
            return
        self._keep(t1)
        if len(self.tiles) >= self.until and self.active:       # kept long enough: what is left of it is gone
            self.h[:], self.m[:] = 0.0, 0.0
            self.pending, self.active = [], False
            self.tiles[-1][..., 0] = 0.0
            self.idle = True

    def pack(self):
        """Everything as plain arrays (or None where the pane has neither a blade nor thrown water)."""
        for s in list(self.cur):
            self.passes.append(self.cur.pop(s))
        if not self.passes and not self.tiles and self.last0 is None:
            return None
        ps = self.passes[-47:]
        if self.last0 is not None:
            ps = [np.where(self.last0 > -100.0, self.last0, np.nan).astype(np.float32)] + ps
        out = dict(grid=np.array([self.nx, self.ny, self.dx, self.dy]), band=self.band.copy(),
                   passes=np.array(ps, np.float32).reshape(-1, self.ny, self.nx))
        if self.tiles:
            T = np.array(self.tiles).astype(np.float32)
            P = np.pad(T, ((0, 0), (1, 1), (1, 1), (0, 0)), mode='edge')
            T = (4 * T + 2 * (P[:, :-2, 1:-1] + P[:, 2:, 1:-1] + P[:, 1:-1, :-2] + P[:, 1:-1, 2:])
                 + P[:, :-2, :-2] + P[:, :-2, 2:] + P[:, 2:, :-2] + P[:, 2:, 2:]) / 16.0
            T[..., 0] = np.where(T[..., 0] < 0.004, 0.0, T[..., 0])
            out.update(tiles=T.astype(np.float16), first=np.array([self.f_first, self.fps]))
            rows = [r for r in self.starts if r[1] > 0]
            if len(rows) > 1:                                   # throws far apart: the frames between them are not kept
                out.update(starts=np.array(rows, float))
        return out


def simulate(chart, seconds, rain_mm_h=8.0, seed=0, rate=120.0, fps=24, min_mm=0.6, max_drops=120000,
             contact_deg=60.0, slide_mm=4.4, wind=(0.0, 0.0, 0.0), wind_rate=None, motion=None, speed=None,
             sweeps=(), splashes=(), never=None, warm=6.0, air_grip=1.0, inertia=1.0, trail=1.0, residue=1.0,
             film=1.0, spatter=1.0, bead_life=(4.0, 12.0), cell_mm=0.75, gain=1.0,
             surface=None, fan=0.0, sheet_mm=5.0, sheet_frames=168):
    """Rain on a pane over `seconds`, in steps of 1 / rate: which drops arrive, where each sits, how it grows, when
    it lets go, where it runs, what sweeps it away. Plain numpy; the same call gives the same result to the bit.

    chart      the pane (chart_flat, chart_mesh), in metres in the pane's own space
    rain_mm_h  2: light rain, 8: steady rain, 25: heavy, 60: a cloudburst. How many drops of which size are in a
               cubic metre of air follows from it (rain_density), and how fast each falls (fall_speed)
    min_mm     the smallest raindrop that is simulated (diameter in the air). If more than max_drops would arrive
               the smallest ones are left out, and stats['min_mm'] says where the line was drawn
    motion     where the pane is: None (it stands as its local space says), one 4 x 4 matrix (local to world), or
               dict(t=(K,), M=(K, 4, 4)) over time. The pane's slope to gravity comes from it, and its own speed:
               a pane that moves into the rain collects more, and collects it from ahead
    speed      a world velocity (3,) added to the pane's own, for a pane that stands in the file while the world
               moves past it
    wind       the air's world velocity: (3,), or an array (N, 3) with wind_rate values to the second. Air that
               streams along the pane pushes the drops (a drop 3 mm across in air of 25 m/s is pushed six times
               as hard as gravity pulls it, one of 6 mm three times: at that speed drops run up a raked pane)
    contact_deg, slide_mm   how the water sits on this glass: the angle at a drop's edge (clean glass 30, a used
               pane 60, a waxed or coated one 90 to 105), and the width at which a drop on an upright pane begins
               to slide (4 to 5 mm on glass; less on a coated pane)
    sweeps     blades that wipe: dicts with t (K,), a (K, 2), b (K, 2), the chart positions of the blade's two
               ends over time (sweep_arc makes one; dict(pivot=(u, v), reach=(near, far), angle=function of
               seconds) is taken as pane() takes it), and `width` (0.008 m: how wide the blade lies on the glass). A drop is gone at the moment the blade reaches it; the water
               gathers at the blade and is let go where the blade turns round; behind the blade a film is left
               that breaks up
    surface    how water sits on this glass, by name, instead of contact_deg and slide_mm: 'untreated' (clean
               wiped glass: flat patches and film), 'filmed' (a used pane: round beads), 'repellent' (a coated
               one: tall beads that leave early)
    fan        how much the air parts over the pane: 0.3 sends what runs at the sides outward as well as along
    splashes   water thrown over the pane: dicts with t (seconds; or frame=, frame 1 being second 0), at (u, v in 0..1: the middle of what it covers), size
               (metres across; twice the pane's width covers all of it), strength (0..1: how thick, 1 is a good
               millimetre), dirt (0..1), way (the chart direction in which it crosses: by default from the nearer
               side edge, a little upward). It is one sheet of water on a grid of sheet_mm cells (see _Skin):
               it arrives as a front, flows, tears and is taken along by the blades; the drops it covers are
               part of it, the drops that fall into it make none of their own; it is kept frame by frame for
               at most sheet_frames frames from each throw on (what is left then is gone); the frames between
               two throws far apart are not kept, so a throw late in a long shot costs what an early one costs
    never      drops that never arrive: a function of the drop's table entry that returns True, or a collection
               of ids. Everything that drop would have done is undone with it: what it would have taken up
               stays, and on a pane where much water runs that reaches far. To take one drop out of the picture
               and change nothing else, use Drops.without() (pane(skip=...))
    warm       seconds of the same rain before the shot begins, so that frame 1 shows a pane that has been out
               in it; where a blade is under way when the shot begins, what it will sweep is taken as swept just
               before (a blade that rests at first finds the pane as the rain left it)
    trail, residue, film   how much a running drop leaves behind, how many beads and how much film a blade leaves
    spatter    how many fine droplets a large drop throws round itself when it lands (1: one to five)
    gain       multiplies the number of drops that arrive (1: as the rain rate says)
    Returns a Drops object. Cost (measured): see cards/wet.md."""
    if any('t' not in s for s in sweeps) or any('t' not in s for s in splashes):
        sweeps, splashes = _plain_forms(chart, seconds, fps, sweeps, splashes)
    try:                                            # the call as plain numbers, before anything is worked on
        given = _plain(dict((k, v) for k, v in locals().items() if k != 'chart')) if chart.made is not None else None
    except TypeError:
        given = None                                # a function among the arguments: this one cannot be made again
    t_begin = time.time()
    if surface is not None:                         # how water sits on this glass, by name
        contact_deg, slide_mm, film_s = SURFACES[surface]
        film = film * film_s
    if seconds <= 0 or rate <= 0:
        raise ValueError('wet: seconds and rate must be positive')
    wind_rate = wind_rate or rate                   # as the caller counts it, before the steps are fitted
    K = max(1, int(math.ceil(seconds * rate - 1e-9)))          # whole steps that cover the shot exactly: none of
    dt = float(seconds) / K                         # its end is left without arrivals
    rate = 1.0 / dt
    KW = int(round(max(0.0, warm) * rate))
    T_END = seconds + 2.0 / fps
    th = math.radians(contact_deg)
    c_th = math.pi * (2 - 3 * math.cos(th) + math.cos(th) ** 3) / (3 * math.sin(th) ** 3)      # volume of a cap = c_th r^3
    tan_h = math.tan(th / 2)
    h_max = 2 * CAPILLARY * math.sin(th / 2)
    r_flat = h_max / tan_h
    c_ret = G * (slide_mm / 2000.0) ** 2            # what holds a drop: an acceleration of c_ret / r^2
    # what the air does (see air_k below). With the plain law k_air U^2 / r: at 25 m/s along the pane a drop
    # of 1.1 mm contact radius and more lets go and runs (a raindrop of 1.4 mm), smaller ones stay where they are
    k_air = 1.0e-4 * air_grip

    def air_k(r):
        """The air's hold on a drop of contact radius r: k U^2 / r for a cap that stands in the stream; a small drop
        lies inside the layer of slow air on the glass and feels less of it, a large one stands out of it and
        feels more. Set so that at 100 km/h beads up to 1.8 mm wide stay where they are, and a drop of 3.5 mm
        climbs a pane raked 30 degrees from about 10 m/s on (before: nothing moved between 13 and 22 m/s)."""
        return k_air * np.minimum(5.0, (r / 0.0009) ** 1.1) / r
    v_gain, v_max = 3e-3 * 1e6, 1.5                 # speed of a sliding drop: v_gain r^2 (drive - hold)
    shed_h = 12e-6 * trail                          # the film a running drop leaves: this thick, as wide as the drop
    salt0 = int(seed) * 1000003 + 17

    def radius(vol):
        r = (vol / c_th) ** (1.0 / 3.0)
        return r if r <= r_flat else math.sqrt(vol / (c_th * r_flat))

    def volume(r):
        return c_th * r ** 3 if r <= r_flat else c_th * r_flat * r * r
    vol_gone = volume(0.0003)                       # a running drop that has less left than this is gone

    # ---- where the pane is, how it moves, what the air does: one row per step
    tk = np.arange(K + 1) * dt
    if motion is None:
        Mt, MM = np.array([0.0]), np.eye(4)[None]
    elif isinstance(motion, dict):
        Mt, MM = np.asarray(motion['t'], float), np.asarray(motion['M'], float)
    else:
        Mt, MM = np.array([0.0]), np.asarray(motion, float)[None]
    Mk = _series(tk, Mt, MM) if len(Mt) > 1 else np.broadcast_to(MM[0], (K + 1, 4, 4))
    scale = float(abs(np.linalg.det(MM[0][:3, :3])) ** (1.0 / 3.0)) or 1.0
    Qk = Mk[:, :3, :3] / scale                                  # world from local, without the scale
    centre = chart.P.reshape(-1, 3).mean(0)
    ck = Qk @ centre + Mk[:, :3, 3]                             # the pane's middle in the world (the chart is in metres)
    vk = np.gradient(ck, dt, axis=0) if K > 1 and len(Mt) > 1 else np.zeros((K + 1, 3))
    if speed is not None:
        vk = vk + np.asarray(speed, float)
    if len(Mt) > 1 and K > 8:                                   # what the drops feel when the pane speeds up, brakes or turns
        n_s = max(3, int(rate * 0.12)) | 1
        ker = np.ones(n_s) / n_s
        vs = np.stack([np.convolve(np.pad(vk[:, i], n_s // 2, mode='edge'), ker, 'valid') for i in range(3)], 1)
        ak = np.gradient(vs, dt, axis=0)
    else:
        ak = np.zeros((K + 1, 3))
    wv = np.asarray(wind, float)
    wk = np.broadcast_to(wv, (K + 1, 3)) if wv.ndim == 1 else _series(tk, np.arange(len(wv)) / float(wind_rate or rate), wv)
    g_world = np.array([0.0, 0.0, -G])
    A_LOC = np.einsum('kji,kj->ki', Qk, g_world - inertia * ak)             # gravity as the pane feels it, in its local space
    AIR_LOC = np.einsum('kji,kj->ki', Qk, wk - vk)                          # the air's velocity past the pane, local
    n_mid = chart.N.reshape(-1, 3).mean(0)
    n_mid = n_mid / max(float(np.linalg.norm(n_mid)), 1e-9)
    AIR_TAN = np.linalg.norm(AIR_LOC - (AIR_LOC @ n_mid)[:, None] * n_mid[None, :], axis=1)        # how fast it goes along the pane

    # ---- arrivals: candidates at the highest rate there can be, each kept with the chance its own moment gives it
    area_cells = (chart.cell_area * chart.inside).ravel()
    cum = np.cumsum(area_cells)
    v_cap = float(fall_speed(6.0) + np.linalg.norm(wk, axis=1).max() + np.linalg.norm(vk, axis=1).max()) + 0.5
    d_min = float(min_mm)
    lam = 4.1 * max(float(rain_mm_h), 1e-3) ** -0.21
    n_c0 = rain_density(rain_mm_h, d_min) * gain * v_cap * chart.area * (seconds + warm)
    # the budget counts by the second: the length of a shot does not decide which drops there are, so a long take
    # shows the rain of its short proof
    budget = max(1.0, float(max_drops) * (seconds + max(0.0, warm)) / 10.0)
    if n_c0 > 40.0 * budget:                                    # far too many to try: begin with larger drops
        d_min += math.log(n_c0 / (40.0 * budget)) / lam
    Q0 = Qk[0] if len(Mt) == 1 else None

    def candidates(d_min):
        n_c = rain_density(rain_mm_h, d_min) * gain * v_cap * chart.area * (seconds + warm)
        r = np.random.default_rng([int(seed), 0x5745, int(d_min * 1000)])
        n = int(r.poisson(n_c)) if n_c < 2e7 else int(n_c)
        t = np.sort(r.uniform(-warm, seconds, n))
        cell = np.minimum(np.searchsorted(cum, r.uniform(0, cum[-1], n)), len(cum) - 1)
        jx, jy = r.uniform(-.5, .5, n), r.uniform(-.5, .5, n)
        d = _diameters(r.uniform(0, 1, n), rain_mm_h, d_min)
        keep = r.uniform(0, 1, n)
        x, y = (cell % chart.nx + jx) * chart.gx, (cell // chart.nx + jy) * chart.gy
        x = np.where(x < 0, -x, np.where(x > chart.W, 2 * chart.W - x, x))        # a node on the edge has half a cell: fold back
        y = np.where(y < 0, -y, np.where(y > chart.H, 2 * chart.H - y, y))
        kk = np.clip(np.rint(np.maximum(t, 0.0) / dt).astype(int), 0, K)
        nrm = chart.N.reshape(-1, 3)[cell]                       # local outward normal where it lands
        vel = wk[kk] - vk[kk]                                    # the drop's velocity as the pane sees it, world
        vel[:, 2] -= fall_speed(d)
        if Q0 is not None:
            vloc = vel @ Q0
        else:
            vloc = np.concatenate([np.einsum('nji,nj->ni', Qk[kk[c:c + 200000]], vel[c:c + 200000]) for c in range(0, n, 200000)]) if n else vel
        into = -(vloc * nrm).sum(1)                              # how fast it comes at the outer face
        ok = (keep < np.maximum(into, 0.0) / v_cap) & chart.on(x, y)
        return t[ok], x[ok], y[ok], d[ok], np.linalg.norm(vel, axis=1)[ok], into[ok]

    arr_t, arr_x, arr_y, arr_d, arr_v, arr_n = candidates(d_min)
    if len(arr_t) > budget:                                      # too many: the smallest are left out
        for _ in range(6):
            d_min += math.log(len(arr_t) / budget) / lam + 0.02
            arr_t, arr_x, arr_y, arr_d, arr_v, arr_n = candidates(d_min)
            if len(arr_t) <= budget:
                break
    if d_min > float(min_mm) + 1e-9:
        _say('simulate', t_begin, left_out='drops under %.2f mm (asked for: from %.2f mm)' % (d_min, float(min_mm)),
             budget='%d in %.1f s (max_drops=%d in ten seconds)' % (budget, seconds + max(0.0, warm), max_drops))
    NA = len(arr_t)
    arr_vol = math.pi / 6.0 * (arr_d * 1e-3) ** 3
    arr_swept = np.full(NA, np.nan)                              # when a blade took the drop (never: nan)
    # how hard a drop hits: by its mass and the speed at which it comes at the glass, on a scale of tenfolds, so
    # that neither a fast pane nor a cloudburst runs into the top: 0.07 for a 1 mm drop at 4 m/s, 0.5 for 2 mm at
    # 19 m/s, 1 for 6 mm at 40 m/s
    e_low, e_top = 1.0 ** 3 * 4.0 ** 2, 6.0 ** 3 * 40.0 ** 2

    def entry(j):
        return dict(t=round(float(arr_t[j]), 4), kind='drop', id=int(j), u=round(float(arr_x[j] / chart.W), 4),
                    v=round(float(arr_y[j] / chart.H), 4), side=round(float(2 * arr_x[j] / chart.W - 1), 3),
                    size=round(float(arr_d[j]), 2), r_mm=round(float(radius(arr_vol[j]) * 1000), 2), speed=round(float(arr_n[j]), 2),
                    strength=round(float(min(1.0, math.log10(1.0 + arr_d[j] ** 3 * arr_n[j] ** 2 / e_low) / math.log10(1.0 + e_top / e_low))), 3))
    left_out = np.zeros(NA, bool)
    if never is not None:
        ids = None if callable(never) else set(int(i) for i in never)
        for j in range(NA):
            left_out[j] = (j in ids) if ids is not None else bool(never(entry(j)))

    # ---- the drops that exist: arrays that grow, a map of which drop covers which cell
    cell = max(cell_mm * 1e-3, max(chart.W, chart.H) / 2600.0)
    OX, OY = int(chart.W / cell) + 2, int(chart.H / cell) + 2
    PAD = 24                                                    # a margin round the map: no footprint needs clipping
    OXP = OX + 2 * PAD
    occ = np.full((OY + 2 * PAD) * OXP, -1, np.int64)
    discs = {}
    cap = 4096
    F = dict((k, np.zeros(cap)) for k in ('x', 'y', 'r', 'vol', 't0', 'x0', 'y0', 'r0', 'dirty', 'hx', 'hy', 'speed', 'life',
                                          'gone', 'bead', 'track', 'jit', 'ph1', 'ph2', 'tau', 'born', 'thick0', 'thick1'))
    I = dict((k, np.zeros(cap, np.int64)) for k in ('kind', 'lab', 'key', 'kids', 'cx', 'cy', 'kq'))
    B = dict((k, np.zeros(cap, bool)) for k in ('alive', 'run', 'sheet'))
    TX, TY = np.zeros((cap, 3)), np.zeros((cap, 3))
    state = dict(hi=0, live=0, live_max=0)
    free, segs, skeys = [], [], []
    flatT = chart.tangents(chart.W / 2, chart.H / 2) if chart.flat else None

    def grow():
        nonlocal cap, TX, TY
        for D in (F, I, B):
            for k in D:
                D[k] = np.concatenate([D[k], np.zeros(cap, D[k].dtype)])
        TX, TY = np.concatenate([TX, np.zeros((cap, 3))]), np.concatenate([TY, np.zeros((cap, 3))])
        cap *= 2

    def disc(kq):
        """The footprint of a drop kq cells wide, as steps in the flat map."""
        kq = min(int(kq), PAD - 1)
        d = discs.get(kq)
        if d is None:
            dy, dx = _disc(kq)
            d = discs[kq] = dy * OXP + dx
        return d

    def cells(i):
        return (I['cy'][i] + PAD) * OXP + I['cx'][i] + PAD + disc(I['kq'][i])

    def stamp(i):
        occ[cells(i)] = i

    def unstamp(i):
        c = cells(i)
        c = c[occ[c] == i]
        if len(c):
            occ[c] = -1

    def touch(x, y, r, me=-1):
        """The drops that a drop of radius r at (x, y) lies on."""
        got = occ[(int(y / cell) + PAD) * OXP + int(x / cell) + PAD + disc(int(round(r / cell)))]
        got = got[(got >= 0) & (got != me)]
        return [int(v) for v in np.unique(got)] if len(got) else []

    ins_b = np.ascontiguousarray(chart.inside, np.uint8).tobytes()
    c_nx, c_ny, c_gx, c_gy, c_w, c_h = int(chart.nx), int(chart.ny), float(chart.gx), float(chart.gy), float(chart.W), float(chart.H)

    def on1(x, y):
        """chart.on for one point, without numpy: it is asked for every drop that moves."""
        if x < 0.0 or x > c_w or y < 0.0 or y > c_h:
            return False
        return ins_b[min(max(int(round(y / c_gy)), 0), c_ny - 1) * c_nx + min(max(int(round(x / c_gx)), 0), c_nx - 1)] != 0

    def drive(k, i):
        """The acceleration that pulls and pushes drop i along the pane at step k: (ax, ay) in chart axes."""
        a, air = A_LOC[k], AIR_LOC[k]
        tx, ty = TX[i], TY[i]
        ux, uy = float(tx @ air), float(ty @ air)
        ux += fan * (2.0 * F['x'][i] / chart.W - 1.0) * math.hypot(ux, uy)
        ka = float(air_k(max(F['r'][i], 1e-5))) * math.hypot(ux, uy)
        return float(tx @ a) + ka * ux, float(ty @ a) + ka * uy

    def close(i, t, r1=None, keep=True):
        """End the piece of drop i at time t (and begin its next one there)."""
        if t > F['t0'][i] + 1e-9:
            segs.append((F['t0'][i], t, F['x0'][i], F['y0'][i], F['x'][i], F['y'][i], F['r0'][i], F['r'][i] if r1 is None else r1,
                         I['kind'][i], I['lab'][i], F['dirty'][i], F['hx'][i], F['hy'][i], float(B['run'][i]), F['speed'][i],
                         0.0, F['thick0'][i], F['thick1'][i]))
            skeys.append(int(I['key'][i]))
        if keep:
            F['thick0'][i] = F['thick1'][i]
            F['t0'][i], F['x0'][i], F['y0'][i], F['r0'][i] = max(t, F['t0'][i]), F['x'][i], F['y'][i], F['r'][i]

    def kill(i, t, r1=None):
        t = max(t, F['t0'][i] + 1e-6)       # what has just landed is seen to land, whatever takes it up in the same step
        if not B['sheet'][i]:
            unstamp(i)
        close(i, t, r1, keep=False)
        B['alive'][i] = False
        free.append(i)
        state['live'] -= 1

    def child(i):
        """The number of the next thing that drop i leaves behind."""
        I['kids'][i] += 1
        return _key(I['key'][i], I['kids'][i])

    def new(x, y, vol, kind, lab, t, dirty=0.0, run=False, k=0, sheet=False, r=None, key=None):
        if free:
            i = free.pop()
        else:
            if state['hi'] >= cap:
                grow()
            i = state['hi']
            state['hi'] += 1
        # numbers of its own: from the arrival for a drop that arrived, else from what made it (never from a count
        # of what exists: leaving one drop out must not change any other)
        key = int(lab) if key is None else int(key)
        F['x'][i], F['y'][i], F['vol'][i] = x, y, vol
        F['r'][i] = radius(vol) if r is None else r
        F['t0'][i], F['x0'][i], F['y0'][i], F['r0'][i] = t, x, y, F['r'][i]
        F['dirty'][i], F['speed'][i], F['gone'][i], F['bead'][i], F['track'][i], F['born'][i] = dirty, 0.0, 0.0, 0.0, 0.0, t
        F['jit'][i] = 0.75 + 0.5 * _u1(key, salt0 + 1)
        F['ph1'][i], F['ph2'][i] = 6.283 * _u1(key, salt0 + 2), 6.283 * _u1(key, salt0 + 3)
        if kind in (BEAD, RESIDUE):                             # fine beads dry away, sooner in air that moves
            F['life'][i] = t + (bead_life[0] + (bead_life[1] - bead_life[0]) * _u1(key, salt0 + 4)) / (1.0 + AIR_TAN[min(max(k, 0), K)] / 10.0)
        else:
            F['life'][i] = 1e30
        I['kind'][i], I['lab'][i], I['key'][i], I['kids'][i] = kind, lab, key, 0
        I['cx'][i], I['cy'][i], I['kq'][i] = int(x / cell), int(y / cell), int(round(F['r'][i] / cell))
        B['alive'][i], B['run'][i], B['sheet'][i] = True, run, sheet
        if flatT is not None:
            TX[i], TY[i] = flatT
        else:
            TX[i], TY[i] = chart.tangents(x, y)
        ax, ay = drive(min(max(k, 0), K), i)
        m = math.hypot(ax, ay)
        if m > 1e-6:
            F['hx'][i], F['hy'][i] = ax / m, ay / m
        else:
            an = 6.283 * _u1(key, salt0 + 5)
            F['hx'][i], F['hy'][i] = math.cos(an), math.sin(an)
        if not sheet:
            stamp(i)
        state['live'] += 1
        state['live_max'] = max(state['live_max'], state['live'])
        return i

    def place(x, y, vol, kind, lab, t, dirty=0.0, k=0, key=None):
        """Put water down at (x, y): it takes up whatever it lands on, and is one drop afterwards."""
        run = False
        hosts = touch(x, y, radius(vol))
        for _ in range(4):
            if not hosts:
                break
            for h in hosts:
                w = F['vol'][h]
                x, y = (x * vol + F['x'][h] * w) / (vol + w), (y * vol + F['y'][h] * w) / (vol + w)
                dirty = (dirty * vol + F['dirty'][h] * w) / (vol + w)
                vol += w
                run = run or bool(B['run'][h])
                kill(h, t)
            hosts = touch(x, y, radius(vol))
        return new(min(max(x, 0.0), chart.W), min(max(y, 0.0), chart.H), vol, kind, lab, t, dirty, run, k, key=key)

    # ---- the blades, one row per step; what each will sweep during the shot
    blades = []
    for s, sw in enumerate(sweeps):
        st = np.asarray(sw['t'], float)
        a, b = _series(tk, st, np.asarray(sw['a'], float)), _series(tk, st, np.asarray(sw['b'], float))
        nq = 12
        blades.append(dict(a=a, b=b, width=float(sw.get('width', 0.008)), vb=0.0, sign=0, cleared=0, start=None, ml=0.0, last=-1e9, idle=0.0, base=(1 << 50) + s * 4096,
                           pos=np.array([0.04 + 0.92 * _u1(s * 131 + q, salt0 + 40) for q in range(nq)]),
                           wgt=np.array([0.3 + 0.7 * _u1(s * 131 + q, salt0 + 41) ** 2 for q in range(nq)]),
                           need=np.array([0.008 + 0.012 * _u1(s * 131 + q, salt0 + 42) for q in range(nq)]),
                           gone=np.zeros(nq)))
    events = []

    def swept(bl, k, t, pre=False):
        """What blade bl does between step k and k + 1."""
        a0, b0, a1, b1 = bl['a'][k], bl['b'][k], bl['a'][k + 1], bl['b'][k + 1]
        mv = 0.5 * ((a1 + b1) - (a0 + b0))
        e = b0 - a0
        L = math.hypot(e[0], e[1])
        if L < 1e-6:
            return
        nrm = np.array([-e[1], e[0]]) / L
        vn = float(mv @ nrm) / dt
        sign = 0 if abs(vn) < 0.01 else (1 if vn > 0 else -1)
        if sign == 0:
            bl['idle'] += dt
            if bl['sign'] != 0 and bl['idle'] > 0.08:
                stroke_end(bl, k, t, a0, b0, nrm)
            return
        bl['idle'] = 0.0
        if bl['sign'] != 0 and sign != bl['sign']:
            stroke_end(bl, k, t, a0, b0, nrm)
        if bl['sign'] == 0:
            bl['start'], bl['cleared'], bl['ml'] = t, 0, 0.0
        bl['sign'] = sign
        lead = nrm * (sign * 0.5 * bl['width'])                 # the edge that goes first takes the drop
        a0, b0, a1, b1 = a0 + lead, b0 + lead, a1 + lead, b1 + lead
        skin.sweep(bl['base'], a0, b0, a1, b1, t, dt, sign)
        live = np.nonzero(B['alive'][:state['hi']])[0]
        if len(live):
            px, py = F['x'][live], F['y'][live]
            s0 = (b0[0] - a0[0]) * (py - a0[1]) - (b0[1] - a0[1]) * (px - a0[0])
            s1 = (b1[0] - a1[0]) * (py - a1[1]) - (b1[1] - a1[1]) * (px - a1[0])
            cr = (s0 * s1 <= 0) & (s0 != s1)
            if cr.any():
                f = np.where(cr, s0 / np.where(cr, s0 - s1, 1.0), 0.0)
                afx, afy = a0[0] + f * (a1[0] - a0[0]), a0[1] + f * (a1[1] - a0[1])
                bfx, bfy = b0[0] + f * (b1[0] - b0[0]), b0[1] + f * (b1[1] - b0[1])
                ll = np.maximum((bfx - afx) ** 2 + (bfy - afy) ** 2, 1e-12)
                u = ((px - afx) * (bfx - afx) + (py - afy) * (bfy - afy)) / ll
                pad = F['r'][live] / np.sqrt(ll)
                hit = cr & (u >= -pad) & (u <= 1 + pad) & (F['t0'][live] <= t + f * dt)      # not what lands behind it
                for n in np.nonzero(hit)[0]:
                    i = int(live[n])
                    bl['vb'] = min(bl['vb'] + F['vol'][i], 6e-7)       # the blade carries at most 0.6 ml: the rest runs off its ends
                    bl['ml'] += F['vol'][i] * 1e6
                    bl['cleared'] += 1
                    bl['last'] = t
                    if I['kind'][i] == ARRIVED and I['lab'][i] >= 0 and not np.isfinite(arr_swept[I['lab'][i]]):
                        arr_swept[I['lab'][i]] = t + float(f[n]) * dt
                    kill(i, t + float(f[n]) * dt)
        if pre or t - bl['last'] > 0.6 or film <= 0:
            return                                              # a blade on a dry pane leaves nothing
        # behind the blade: the film it leaves is too thin to see while it is whole (a sheet with level faces bends
        # nothing); what is seen is its breaking up: fine lines along the blade's way where the blade is worn, which
        # are gone within the second, and a few beads
        t1 = t + dt
        for q in range(len(bl['pos'])):
            uq = bl['pos'][q]
            p0, p1 = a0 + uq * (b0 - a0), a1 + uq * (b1 - a1)
            d = math.hypot(*(p1 - p0))
            bl['gone'][q] += d
            if bl['gone'][q] >= bl['need'][q] and d > 0:
                ln, mid, hd = bl['gone'][q], p1 - (p1 - p0) / d * bl['gone'][q] / 2, (p1 - p0) / d
                bl['gone'][q] = 0.0
                if not on1(mid[0], mid[1]):
                    continue
                ky = _key(bl['base'] + 100 + q, k)
                h1, h2 = _u1(ky, salt0 + 44), _u1(ky, salt0 + 45)
                w = (0.00015 + 0.0005 * h1) * bl['wgt'][q]
                segs.append((t1, t1 + (0.25 + 0.6 * h2) * film, mid[0], mid[1], mid[0], mid[1], w, 0.25 * w, TRACK, -1, 0.0,
                             hd[0], hd[1], 0.0, 0.0, ln, 8e-5, 4e-5))
                skeys.append(ky)
                if _u1(ky, salt0 + 46) < 0.22 * residue * bl['wgt'][q]:
                    rb = 0.00018 + 0.00030 * _u1(ky, salt0 + 47)
                    if not touch(mid[0], mid[1], rb):
                        new(mid[0], mid[1], volume(rb), RESIDUE, -1, t1 + 0.1 + 0.25 * h1, 0.0, False, k, key=_key(bl['base'] + 200 + q, k))

    def stroke_end(bl, k, t, a, b, nrm):
        """The blade turns round or stops: the water it carried is let go along it and runs off."""
        if bl['start'] is not None and t >= 0:
            events.append(dict(t=round(float(max(bl['start'], 0.0)), 4), kind='wipe', until=round(float(t), 4), cleared=int(bl['cleared']),
                               ml=round(float(bl['ml']), 3), blade=[[round(float(a[0] / chart.W), 4), round(float(a[1] / chart.H), 4)],
                                                                    [round(float(b[0] / chart.W), 4), round(float(b[1] / chart.H), 4)]],
                               side=round(float((a[0] + b[0]) / chart.W - 1), 3),
                               strength=round(float(min(1.0, math.log10(1.0 + bl['ml'] / 0.05) / math.log10(1.0 + 100.0 / 0.05))), 3)))
        # the water it carried, in steps of 0.02 ml: one small drop more or less on the pane does not change what
        # is let go here
        vb, bl['vb'] = math.floor(bl['vb'] / 2e-8) * 2e-8, 0.0
        if vb > 2e-9:
            n = int(min(14, max(3, vb / 4e-8)))
            ks = [_key(bl['base'] + 300 + q, k) for q in range(n)]
            wts = np.array([0.4 + _u1(ky, salt0 + 48) for ky in ks])
            wts = wts / wts.sum()
            for q in range(n):
                uq = 0.06 + 0.88 * _u1(ks[q], salt0 + 49)
                p = a + uq * (b - a) + nrm * bl['sign'] * (0.002 + 0.004 * _u1(ks[q], salt0 + 50))
                if on1(p[0], p[1]):
                    place(float(p[0]), float(p[1]), vb * wts[q], RELEASE, -1, t, 0.0, k, key=ks[q])
        bl['sign'], bl['start'], bl['cleared'], bl['ml'] = 0, None, 0, 0.0
        skin.stroke_end(bl['base'])

    # what each blade sweeps during the shot, as a mask over the map
    def reach_of(bl):
        out = np.zeros((OY, OX), bool)
        gy_, gx_ = (np.arange(OY) + 0.5) * cell, (np.arange(OX) + 0.5) * cell
        stp = max(1, int(rate / 60))
        for k in range(0, K, stp):
            k2 = min(K, k + stp)
            q = np.array([bl['a'][k], bl['b'][k], bl['b'][k2], bl['a'][k2]])
            lo, hi_ = q.min(0), q.max(0)
            i0, i1 = max(0, int(lo[0] / cell)), min(OX, int(hi_[0] / cell) + 2)
            j0, j1 = max(0, int(lo[1] / cell)), min(OY, int(hi_[1] / cell) + 2)
            if i1 <= i0 or j1 <= j0:
                continue
            X, Y = np.meshgrid(gx_[i0:i1], gy_[j0:j1])
            m = np.zeros(X.shape, bool)
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                (ax, ay), (bx, by), (cx_, cy_) = tri
                den = (by - cy_) * (ax - cx_) + (cx_ - bx) * (ay - cy_)
                if abs(den) < 1e-15:
                    continue
                w0 = ((by - cy_) * (X - cx_) + (cx_ - bx) * (Y - cy_)) / den
                w1 = ((cy_ - ay) * (X - cx_) + (ax - cx_) * (Y - cy_)) / den
                m |= (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1)
            out[j0:j1, i0:i1] |= m
        return out

    # a blade that rests when the shot begins has not swept: only one that is under way has kept its own band
    # clear, and it says nothing about the band of another blade
    n03 = min(K, int(0.3 * rate))
    reach_mask = np.zeros((OY, OX), bool)                       # what any blade reaches during the shot
    swept_mask = np.zeros((OY, OX), bool)                       # what was swept just before the shot begins
    for bl in blades:
        m = reach_of(bl)
        reach_mask |= m
        if float(np.abs(bl['a'][:n03 + 1] - bl['a'][0]).max() + np.abs(bl['b'][:n03 + 1] - bl['b'][0]).max()) > 0.01:
            swept_mask |= m
    wiping = bool(swept_mask.any())
    # ---- splashes (one of no strength, or outside the shot, throws nothing and is in no table)
    splash_at = sorted([dict(s) for s in splashes if float(s.get('strength', 1.0)) > 0 and 0 <= s['t'] < seconds], key=lambda s: s['t'])
    skin = None
    if blades or splash_at:
        skin = _Skin(chart, sheet_mm / 1000.0, fps, seed, contact_deg, air_grip, sheet_frames)
        sj, si = np.minimum(OY - 1, (skin.Y / cell).astype(int)), np.minimum(OX - 1, (skin.X / cell).astype(int))
        skin.band = reach_mask[sj, si] & skin.on
        skin.last[swept_mask[sj, si] & skin.on] = -1.5          # what the sweep before the shot left, blade by blade
        skin.last0 = skin.last.copy()
    for n, s in enumerate(splash_at):
        s['id'] = n
    sp_i = 0

    def splash(s, k, t):
        x0, y0 = float(s['at'][0]) * chart.W, float(s['at'][1]) * chart.H
        size, strength, dirt = float(s.get('size', 0.4)), float(s.get('strength', 1.0)), float(s.get('dirt', 0.7))
        events.append(dict(t=round(float(s['t']), 4), kind='splash', id=int(s['id']), u=round(x0 / chart.W, 4), v=round(y0 / chart.H, 4),
                           side=round(2 * x0 / chart.W - 1, 3), size=round(size, 3), strength=round(strength, 3)))
        base = 100003 * (s['id'] + 1)
        kb = (1 << 51) + s['id'] * 4096
        skin.throw(s, t)                                        # the sheet itself: one body of water (see _Skin)
        npatch = 0
        for q in range(npatch):                                 # the sheet: many flat patches that overlap
            an, rr = 6.283 * _u1(base + q, salt0 + 60), (0.0 if q == 0 else 0.42 * size * _u1(base + q, salt0 + 61) ** 0.6)
            px, py = x0 + rr * math.cos(an), y0 + rr * math.sin(an)
            rp = size * (0.13 if q == 0 else 0.06 + 0.07 * _u1(base + q, salt0 + 62))
            if not (on1(px, py) and on1(px - 0.7 * rp, py) and on1(px + 0.7 * rp, py)
                    and on1(px, py - 0.7 * rp) and on1(px, py + 0.7 * rp)):
                continue                                        # it would hang over the edge
            live = np.nonzero(B['alive'][:state['hi']] & ~B['sheet'][:state['hi']])[0]
            under = live[((F['x'][live] - px) ** 2 + (F['y'][live] - py) ** 2 < (0.9 * rp) ** 2) & (F['t0'][live] <= t)]
            for i in under:
                kill(int(i), t)                                 # what it covers is part of it now
            hs = (0.0004 + 0.0004 * _u1(base + q, salt0 + 63)) * (0.5 + 0.5 * strength)
            i = new(px, py, math.pi * rp * rp * hs, SHEET, -1, t, dirt, True, k, sheet=True, r=rp, key=_key(kb + q, 0))
            F['thick0'][i] = F['thick1'][i] = hs
            F['tau'][i] = float(s.get('drain', 0.9)) * (0.7 + 0.6 * _u1(base + q, salt0 + 64))
        for q in range(int(160 * strength)):                    # and what flies with it
            an, rr = 6.283 * _u1(base + 1000 + q, salt0 + 65), 0.55 * size * abs(_gauss(base + 1000 + q, salt0 + 66))
            px, py = x0 + rr * math.cos(an), y0 + rr * math.sin(an)
            if on1(px, py):
                rb = 0.0005 + 0.002 * _u1(base + 1000 + q, salt0 + 67) ** 2
                place(px, py, volume(rb), SPATTER, -1, t, dirt, k, key=_key(kb + 1000 + q, 0))

    # ---- the steps
    key_every = max(1, int(round(rate / (2.0 * fps))))
    ai = 0
    hold_dyn = 0.6                                              # a drop that slides is held less than one that sits
    for k in range(-KW, K):
        t, t1 = k * dt, (k + 1) * dt
        kk = min(max(k, 0), K)
        hi = state['hi']
        a_loc, air = A_LOC[kk], AIR_LOC[kk]
        a_mag, air_mag2 = float(np.linalg.norm(a_loc)), float(air @ air)
        key = (k % key_every) == 0
        if hi:
            alive, runm, sheet = B['alive'][:hi], B['run'][:hi], B['sheet'][:hi]
            r = F['r'][:hi]
            # ---- drops that sit: does anything let go? (first the ones that could, then those exactly)
            cand = np.nonzero(alive & ~runm & (r * r * a_mag + air_k(np.maximum(r, 1e-5)) * air_mag2 * r * r > c_ret))[0]
            if len(cand):
                ux, uy = TX[cand] @ air, TY[cand] @ air
                ka = air_k(r[cand]) * np.hypot(ux, uy)
                ax, ay = TX[cand] @ a_loc + ka * ux, TY[cand] @ a_loc + ka * uy
                go = np.hypot(ax, ay) > c_ret / (r[cand] ** 2)
                for i in cand[go]:
                    close(int(i), t)
                    B['run'][i] = True
            # ---- drops that run. Thousands run on a pane in fast air, and this is the cost of the whole
            # simulation: so what is plain arithmetic is done for all of them at once, and a drop that only moves
            # on inside its cell of the map, leaving nothing and meeting nothing, is finished there. The loop below
            # is for the others: those that come to another cell, leave a trail piece or a bead, stop, run off.
            runners = np.nonzero(alive & runm & ~sheet)[0]
            rest = []
            if len(runners):
                rr = np.maximum(r[runners], 1e-5)
                ux, uy = TX[runners] @ air, TY[runners] @ air
                if fan:                                         # the air parts over a pane: outward on either side of its middle
                    ux = ux + fan * (2.0 * F['x'][runners] / chart.W - 1.0) * np.hypot(ux, uy)
                ka = air_k(rr) * np.hypot(ux, uy)
                AX, AY = TX[runners] @ a_loc + ka * ux, TY[runners] @ a_loc + ka * uy
                Mv = np.hypot(AX, AY)
                Ms = np.maximum(Mv, 1e-12)
                HOLD = hold_dyn * c_ret / (rr * rr)
                V = np.minimum(v_max, v_gain * rr * rr * np.minimum(1.0, (rr / 0.002) ** 2) * np.maximum(Mv - HOLD, 0.0)) * F['jit'][runners]
                S0 = F['gone'][runners]
                WOB = (0.30 * np.sin(S0 / (9.0 * rr) + F['ph1'][runners]) + 0.18 * np.sin(S0 / (3.7 * rr) + F['ph2'][runners])) \
                    * np.minimum(1.0, a_mag * 0.6 / Ms + 0.25)
                CW, SW = np.cos(WOB), np.sin(WOB)
                HX, HY = (AX * CW - AY * SW) / Ms, (AX * SW + AY * CW) / Ms
                STEP = V * dt
                NX, NY = F['x'][runners] + HX * STEP, F['y'][runners] + HY * STEP
                VOL1 = F['vol'][runners] - shed_h * 2 * rr * STEP
                TRK1, BEAD1 = F['track'][runners] + STEP, F['bead'][runners] + STEP
                R1 = np.cbrt(np.maximum(VOL1, 0.0) / c_th)
                R1 = np.where(R1 <= r_flat, R1, np.sqrt(np.maximum(VOL1, 0.0) / (c_th * r_flat)))
                leaves = np.zeros(len(runners), bool)
                if trail > 0:
                    GAP = (5.0 + 8.0 * _u(I['key'][runners] + (S0 / rr).astype(np.int64), salt0 + 21)) * rr
                    leaves = (TRK1 > np.maximum(2.5 * rr, 0.004)) | (BEAD1 > GAP)
                due = np.zeros(len(runners), bool)
                if key:                                         # its piece ends when it has gone far enough for a new one
                    due = (t1 - F['t0'][runners] >= 0.25) | (np.hypot(NX - F['x0'][runners], NY - F['y0'][runners]) >= np.maximum(0.006, 4.0 * rr))
                simple = ((Mv > HOLD) & chart.on(NX, NY) & ((NX / cell).astype(np.int64) == I['cx'][runners])
                          & ((NY / cell).astype(np.int64) == I['cy'][runners]) & ~leaves & ~due & (VOL1 > vol_gone)
                          & (np.rint(R1 / cell).astype(np.int64) == I['kq'][runners]))
                si = runners[simple]
                if len(si):
                    F['x'][si], F['y'][si], F['gone'][si] = NX[simple], NY[simple], S0[simple] + STEP[simple]
                    F['hx'][si], F['hy'][si], F['speed'][si] = HX[simple], HY[simple], V[simple]
                    F['vol'][si], F['bead'][si], F['track'][si], F['r'][si] = VOL1[simple], BEAD1[simple], TRK1[simple], R1[simple]
                    if flatT is None:
                        TX[si], TY[si] = chart.tangents(NX[simple], NY[simple])
                rest = np.nonzero(~simple)[0].tolist()
                AXr, AYr = AX.tolist(), AY.tolist()
            for n_ in rest:
                i = int(runners[n_])
                if not B['alive'][i]:
                    continue                                    # taken up by another one in this step
                ri = F['r'][i]
                ax, ay = AXr[n_], AYr[n_]
                m = math.hypot(ax, ay)
                hold = hold_dyn * c_ret / (ri * ri)
                if m <= hold:
                    close(i, t)
                    B['run'][i], F['speed'][i] = False, 0.0
                    continue
                v = min(v_max, v_gain * ri * ri * min(1.0, (ri / 0.002) ** 2) * (m - hold)) * F['jit'][i]
                hx, hy = ax / m, ay / m
                s = F['gone'][i]
                wob = (0.30 * math.sin(s / (9.0 * ri) + F['ph1'][i]) + 0.18 * math.sin(s / (3.7 * ri) + F['ph2'][i])) * min(1.0, a_mag * 0.6 / m + 0.25)
                cw, sw_ = math.cos(wob), math.sin(wob)
                hx, hy = hx * cw - hy * sw_, hx * sw_ + hy * cw
                step = v * dt
                nx_, ny_ = F['x'][i] + hx * step, F['y'][i] + hy * step
                if not on1(nx_, ny_):                      # it runs off the pane
                    lo_, hi2 = 0.0, 1.0
                    for _ in range(8):
                        mid = 0.5 * (lo_ + hi2)
                        if on1(F['x'][i] + hx * step * mid, F['y'][i] + hy * step * mid):
                            lo_ = mid
                        else:
                            hi2 = mid
                    unstamp(i)
                    F['x'][i], F['y'][i] = F['x'][i] + hx * step * lo_, F['y'][i] + hy * step * lo_
                    F['hx'][i], F['hy'][i], F['speed'][i] = hx, hy, v
                    I['cx'][i], I['cy'][i] = int(F['x'][i] / cell), int(F['y'][i] / cell)
                    kill(i, t + lo_ * dt)
                    continue
                # the map of who covers which cell changes only when the drop has come to another cell: a drop
                # that creeps stays in one for many steps, and nothing new can lie under it meanwhile
                ncx, ncy = int(nx_ / cell), int(ny_ / cell)
                moved = ncx != I['cx'][i] or ncy != I['cy'][i]
                if moved:
                    unstamp(i)
                F['x'][i], F['y'][i], F['gone'][i] = nx_, ny_, s + step
                F['hx'][i], F['hy'][i], F['speed'][i] = hx, hy, v
                grew = False
                if moved:
                    I['cx'][i], I['cy'][i] = ncx, ncy
                    for h in touch(nx_, ny_, ri, i):            # what lies in its way becomes part of it
                        if B['sheet'][h]:
                            continue
                        w = F['vol'][h]
                        F['dirty'][i] = (F['dirty'][i] * F['vol'][i] + F['dirty'][h] * w) / (F['vol'][i] + w)
                        F['vol'][i] += w
                        kill(h, t1)
                        grew = True
                F['vol'][i] -= shed_h * 2 * ri * step            # the film it leaves
                F['bead'][i] += step
                F['track'][i] += step
                # what it leaves carries its number (`drop`): a drop that is filtered out takes its trail with it
                if trail > 0 and F['track'][i] > max(2.5 * ri, 0.004):      # a stretch of that film, as a piece of its own
                    ln = F['track'][i]
                    F['track'][i] = 0.0
                    ky = child(i)
                    lf = (0.5 + 0.9 * _u1(ky, salt0 + 20)) * trail
                    mx, my = min(max(nx_ - hx * ln / 2, 0.0), chart.W), min(max(ny_ - hy * ln / 2, 0.0), chart.H)
                    segs.append((t1, t1 + lf, mx, my, mx, my, 0.75 * ri, 0.2 * ri,
                                 TRACK, I['lab'][i], F['dirty'][i], hx, hy, 1.0, 0.0, ln, 1e-4, 5e-5))
                    skeys.append(ky)
                gap = (5.0 + 8.0 * _u1(I['key'][i] + int(s / ri), salt0 + 21)) * ri
                if trail > 0 and F['bead'][i] > gap:            # and a small drop that stays behind
                    F['bead'][i] = 0.0
                    rb = ri * (0.12 + 0.2 * _u1(I['key'][i] + int(s / ri), salt0 + 22))
                    vb = volume(rb)
                    bx, by = nx_ - hx * (ri + rb) * 1.1, ny_ - hy * (ri + rb) * 1.1
                    if F['vol'][i] > 3 * vb and on1(bx, by) and not touch(bx, by, rb, i):
                        F['vol'][i] -= vb
                        new(bx, by, vb, BEAD, I['lab'][i], t1, F['dirty'][i], False, kk, key=child(i))
                if F['vol'][i] <= vol_gone:                     # it has spent itself in its own trail
                    kill(i, t1, r1=0.0)
                    continue
                r_new = radius(F['vol'][i])
                if grew:                                        # it took something up: the piece ends, the next begins larger
                    close(i, t1)
                F['r'][i] = r_new
                kq = int(round(r_new / cell))
                if moved or kq != I['kq'][i]:
                    if not moved:
                        unstamp(i)
                    I['kq'][i] = kq
                    stamp(i)
                if flatT is None:
                    TX[i], TY[i] = chart.tangents(nx_, ny_)
                # the piece ends when the drop has gone far enough, or long enough, for a straight line to be wrong
                if key and not grew and (t1 - F['t0'][i] >= 0.25 or math.hypot(nx_ - F['x0'][i], ny_ - F['y0'][i]) >= max(0.006, 4.0 * ri)):
                    close(i, t1)
            # ---- sheets: they slide the way everything is pushed, thin out, and shed what runs
            for i in np.nonzero(alive & sheet)[0]:
                i = int(i)
                if not B['alive'][i]:
                    continue
                age = t1 - F['born'][i]
                ax, ay = drive(kk, i)
                m = math.hypot(ax, ay)
                hx, hy = (ax / m, ay / m) if m > 1e-6 else (0.0, -1.0)
                v = min(0.8, 0.045 * m)
                nx_, ny_ = F['x'][i] + hx * v * dt, F['y'][i] + hy * v * dt
                if not on1(nx_, ny_):                      # its middle has reached the edge: it runs off
                    kill(i, t1, r1=0.0)
                    continue
                F['x'][i], F['y'][i] = nx_, ny_
                F['hx'][i], F['hy'][i], F['speed'][i] = hx, hy, v
                F['r'][i] *= math.exp(-dt / F['tau'][i])
                F['thick1'][i] *= math.exp(-dt / F['tau'][i])
                q = int(age / 0.25)
                if q != int((age - dt) / 0.25):                 # it sheds a drop that runs ahead of it
                    hh = _u1(I['key'][i] + q, salt0 + 70)
                    px = F['x'][i] + hx * F['r'][i] * 0.9 - hy * F['r'][i] * (hh - 0.5) * 1.4
                    py = F['y'][i] + hy * F['r'][i] * 0.9 + hx * F['r'][i] * (hh - 0.5) * 1.4
                    if on1(px, py):
                        place(px, py, volume(0.0018 + 0.0018 * hh), SPATTER, -1, t1, F['dirty'][i], kk, key=child(i))
                if F['r'][i] < 0.006 or age > 4 * F['tau'][i]:
                    kill(i, t1, r1=0.0)
                elif key:
                    close(i, t1)
            # ---- beads dry away
            if key:
                for i in np.nonzero(B['alive'][:hi] & ~B['sheet'][:hi] & (F['life'][:hi] < t1))[0]:
                    kill(int(i), t1, r1=0.3 * F['r'][i])
        # ---- what arrives in this step
        while ai < NA and arr_t[ai] < t1:
            j = ai
            ai += 1
            if left_out[j]:
                continue
            if skin is not None and skin.active and float(skin.thick(arr_x[j], arr_y[j])) > 6e-5:
                left_out[j] = True                              # it fell into the thrown water: no drop of its own
                continue
            if arr_t[j] >= 0:
                events.append(entry(j))
            place(float(arr_x[j]), float(arr_y[j]), float(arr_vol[j]), ARRIVED if arr_t[j] >= 0 else BEFORE, j, float(arr_t[j]), 0.0, kk)
            if arr_d[j] >= 1.5 and spatter > 0:                 # a large drop breaks on the glass: fine droplets round it
                rj = radius(float(arr_vol[j]))
                for q in range(int((1 + 4 * _u1(j, salt0 + 80)) * min(1.0, arr_v[j] / 8.0) * spatter)):
                    ky = _key(j + (1 << 45), q)
                    an, rr = 6.283 * _u1(ky, salt0 + 81), rj * (1.5 + 6.0 * _u1(ky, salt0 + 82) ** 1.5)
                    sx, sy = float(arr_x[j]) + rr * math.cos(an), float(arr_y[j]) + rr * math.sin(an)
                    rb = 0.00008 + 0.00024 * _u1(ky, salt0 + 83) ** 2
                    if on1(sx, sy) and not touch(sx, sy, rb):
                        new(sx, sy, volume(rb), BEAD, j, float(arr_t[j]), 0.0, False, kk, key=ky)
        if k == -1 and wiping:                                  # the last sweep before the shot
            for i in np.nonzero(B['alive'][:state['hi']])[0]:
                if swept_mask[min(OY - 1, int(F['y'][i] / cell)), min(OX - 1, int(F['x'][i] / cell))]:
                    B['alive'][i] = False                       # it never shows: no piece is written
                    if not B['sheet'][i]:
                        unstamp(int(i))
                    free.append(int(i))
                    state['live'] -= 1
        if k >= 0:
            while sp_i < len(splash_at) and splash_at[sp_i]['t'] < t1:
                splash(splash_at[sp_i], k, max(t, float(splash_at[sp_i]['t'])))
                sp_i += 1
            for bl in blades:
                swept(bl, k, t)
            if skin is not None:
                if skin.active or skin.pending:
                    for x, y, vol, dirt, n in skin.step(t1, dt, a_loc, air):       # droplets the sheet leaves
                        ky = _key((1 << 52) + n, k)
                        if _u1(ky, salt0 + 90) < 0.4:           # most of it is too little to stand as a drop
                            px, py = x + (_u1(ky, salt0 + 91) - 0.5) * 2.4 * skin.dx, y + (_u1(ky, salt0 + 92) - 0.5) * 2.4 * skin.dy
                            if on1(px, py):
                                place(px, py, vol * (0.04 + 0.16 * _u1(ky, salt0 + 93)), RESIDUE, -1, t1, 0.5 * dirt, k, key=_key(ky, 1))
                    live = np.nonzero(B['alive'][:state['hi']])[0]
                    if len(live):                               # a drop that the sheet covers is part of it
                        for i in live[(skin.thick(F['x'][live], F['y'][live]) > 6e-5) & (F['t0'][live] < t1)]:
                            kill(int(i), t1)
                skin.record(t1)
    for bl in blades:                                           # a stroke that the end of the shot cuts off
        if bl['sign'] != 0:
            e = bl['b'][K] - bl['a'][K]
            stroke_end(bl, K, K * dt, bl['a'][K], bl['b'][K], np.array([-e[1], e[0]]) / max(math.hypot(*e), 1e-9))
    for i in np.nonzero(B['alive'][:state['hi']])[0]:
        close(int(i), T_END, keep=False)

    names = ('t0', 't1', 'x0', 'y0', 'x1', 'y1', 'r0', 'r1', 'kind', 'drop', 'dirty', 'hx', 'hy', 'run', 'speed', 'aux', 'h0', 'h1')
    arr = np.array(segs, float).reshape(-1, len(names))
    keys = np.array(skeys, np.int64).reshape(-1)
    trk = np.nonzero(arr[:, 8] == TRACK)[0] if len(arr) else []
    if blades and len(trk):                                     # a blade takes trails and film with it, as it takes drops
        X, Y, T0, T1 = arr[trk, 2], arr[trk, 3], arr[trk, 0], arr[trk, 1].copy()
        for bl in blades:
            a, b = bl['a'], bl['b']
            for k in np.nonzero(np.abs(np.diff(a + b, axis=0)).sum(1) > 1e-5)[0]:
                t = k * dt
                live = np.nonzero((T0 < t) & (T1 > t))[0]
                if not len(live):
                    continue
                a0, b0, a1, b1 = a[k], b[k], a[k + 1], b[k + 1]
                px, py = X[live], Y[live]
                s0 = (b0[0] - a0[0]) * (py - a0[1]) - (b0[1] - a0[1]) * (px - a0[0])
                s1 = (b1[0] - a1[0]) * (py - a1[1]) - (b1[1] - a1[1]) * (px - a1[0])
                cr = (s0 * s1 <= 0) & (s0 != s1)
                if not cr.any():
                    continue
                f = np.where(cr, s0 / np.where(cr, s0 - s1, 1.0), 0.0)
                afx, afy = a0[0] + f * (a1[0] - a0[0]), a0[1] + f * (a1[1] - a0[1])
                bfx, bfy = b0[0] + f * (b1[0] - b0[0]), b0[1] + f * (b1[1] - b0[1])
                u = ((px - afx) * (bfx - afx) + (py - afy) * (bfy - afy)) / np.maximum((bfx - afx) ** 2 + (bfy - afy) ** 2, 1e-12)
                hit = cr & (u >= 0) & (u <= 1)
                T1[live[hit]] = t + f[hit] * dt
        arr[trk, 1] = T1
    keep = (arr[:, 1] > 0.0) & (arr[:, 0] < T_END)              # what ended before the shot began is not part of it
    arr, keys = arr[keep], keys[keep]
    order = np.lexsort((keys, arr[:, 0]))
    arr, keys = arr[order], keys[order]
    seg = {n: arr[:, c].copy() for c, n in enumerate(names)}
    for n in ('kind', 'drop'):
        seg[n] = seg[n].astype(np.int64)
    seg['key'] = keys
    seg['uid'] = np.unique(keys, return_inverse=True)[1].astype(np.int64) if len(keys) else keys.copy()
    track = seg['kind'] == TRACK
    sheet = seg['kind'] == SHEET
    hr = np.minimum(seg['r0'] * tan_h, h_max)
    seg['h0'] = np.where(track | sheet, seg['h0'], hr)
    seg['h1'] = np.where(track | sheet, seg['h1'], np.minimum(seg['r1'] * tan_h, h_max))
    for e in events:                                            # a drop that a blade took says when
        if e['kind'] == 'drop' and np.isfinite(arr_swept[e['id']]):
            e['swept'] = round(float(arr_swept[e['id']]), 4)
    events.sort(key=lambda e: (e['t'], e['kind'], e.get('id', 0)))
    shown = seg['kind'] == ARRIVED
    stats = dict(arrivals=int((arr_t >= 0).sum() - left_out[arr_t >= 0].sum()), before=int((arr_t < 0).sum()), pieces=len(arr),
                 live_max=int(state['live_max']), min_mm=round(d_min, 3), wipes=sum(1 for e in events if e['kind'] == 'wipe'),
                 splashes=len(splash_at), drops_shown=int(len(np.unique(seg['drop'][shown]))), took=round(time.time() - t_begin, 2),
                 length=float(seconds), end=float(T_END), rain_mm_h=float(rain_mm_h), seed=int(seed), contact_deg=float(contact_deg),
                 slide_mm=float(slide_mm), tan_half=tan_h, h_max=h_max)
    air_mid = AIR_LOC[:K + 1].mean(0)
    way = np.array([chart.Tx.reshape(-1, 3).mean(0) @ air_mid, chart.Ty.reshape(-1, 3).mean(0) @ air_mid])
    stats.update(air_tan=round(float(AIR_TAN[:K + 1].mean()), 3), surface=surface, film=float(film),
                 air_way=[round(float(v), 4) for v in way / max(float(np.linalg.norm(way)), 1e-9)])
    d = Drops(chart, seg, events, stats)
    d.skin = skin.pack() if skin is not None else None
    d.recipe = dict(chart=chart.made, args=given) if given is not None else None
    return d


def _gauss(i, salt):
    """A number from the bell curve for the integer i."""
    return math.sqrt(-2.0 * math.log(max(_u1(i, salt), 1e-12))) * math.cos(6.283185307 * _u1(i, salt + 7777))


# ------------------------------------------------------------------ the table, kept beside the scene's data
@contextmanager
def _writing(path, mode):
    """Publish only a complete table or archive. A reader may still be using the previous one."""
    tmp = tempfile.NamedTemporaryFile(mode, dir=os.path.dirname(path) or '.', prefix='.wet-', delete=False)
    try:
        with tmp:
            yield tmp
        os.replace(tmp.name, path)
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)


def _write_npz(f, arrays, squeeze=True):
    """An archive that numpy.load reads, the same bytes for the same arrays: every member has one fixed date
    (numpy.savez writes the time of day into the archive, and a data folder is compared by its bytes)."""
    import zipfile
    with zipfile.ZipFile(f, 'w') as z:
        for key, a in arrays.items():
            a = np.asanyarray(a)
            info = zipfile.ZipInfo(key + '.npy', date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED if squeeze else zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            with z.open(info, 'w', force_zip64=a.nbytes >= 1 << 31) as m:
                np.lib.format.write_array(m, a, allow_pickle=False)


def _about(folder, file, what, clock, columns, units):
    """Where the data's module is at hand (kit/channels.py with about()), say what a file put into a data folder
    holds: a data folder carries and pins only the extra files that are described. A name the folder does not
    take (it wants lower case) is said in a line, not raised: the file may lie in a folder of another kind."""
    try:
        import channels
    except ImportError:
        return None
    if not hasattr(channels, 'about'):
        return None
    try:
        return channels.about(folder, file, what, clock, columns, units)
    except ValueError as e:
        _warn('WET %s: a data folder will not carry it: %s' % (file, e), flush=True)
        return None


HIT_COLUMNS = ('t', 'u', 'v', 'side', 'size_mm', 'speed', 'r_mm', 'strength', 'swept', 'id')
_HIT_UNITS = ('s', '1', '1', '1', 'mm', 'm/s', 'mm', '1', 's', '1')


def hits(drops, pane=None):
    """Every impact on a pane as columns, on the scene's clock: what a microphone behind the glass hears, small
    enough to carry where the kept simulation is not (36 bytes a drop). One row per drop that lands, in order of
    time: t (seconds, float64), u, v (0..1 across and up the pane, seen from the dry side), side (-1..1 across
    the pane), size_mm (in the air), speed (m/s at which it comes at the glass), r_mm (on the glass), strength
    (0..1, by tenfolds of mass x speed squared), swept (the second at which a blade took it; nan: none did), id
    (as in the table and on the points). `wipes`: rows of t, until, cleared, ml, strength and the blade's two
    ends (u, v, u, v) where the stroke ended; `splashes`: rows of t, u, v, size, strength; `head`: the table's
    first event (pane, digest, seconds) as JSON bytes."""
    ev = drops.table(pane=pane)
    dr = [e for e in ev if e['kind'] == 'drop']
    out = dict((k, np.array([e.get(key, np.nan) for e in dr], np.float64 if k == 't' else np.float32))
               for k, key in zip(HIT_COLUMNS[:-1], ('t', 'u', 'v', 'side', 'size', 'speed', 'r_mm', 'strength', 'swept')))
    out['id'] = np.array([e['id'] for e in dr], np.int32)
    out['wipes'] = np.array([[e['t'], e['until'], e['cleared'], e['ml'], e['strength']] + e['blade'][0] + e['blade'][1]
                             for e in ev if e['kind'] == 'wipe'], np.float64).reshape(-1, 9)
    out['splashes'] = np.array([[e['t'], e['u'], e['v'], e['size'], e['strength']] for e in ev if e['kind'] == 'splash'], np.float64).reshape(-1, 5)
    out['head'] = np.frombuffer(json.dumps(dict((k, v) for k, v in ev[0].items() if k != 'recipe'), sort_keys=True).encode(), np.uint8)
    return out


def save_hits(drops, folder, name):
    """Write hits() as `<folder>/wet_<name>_hits.npz` (whole or not at all, the same bytes for the same water)
    and, where the data's module is at hand, its description beside it. Returns the path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'wet_%s_hits.npz' % name)
    with _writing(path, 'wb') as f:
        _write_npz(f, hits(drops, pane=name))
    cols = dict((k, [k]) for k in HIT_COLUMNS)
    cols.update(wipes=['t', 'until', 'cleared', 'ml', 'strength', 'u0', 'v0', 'u1', 'v1'], splashes=['t', 'u', 'v', 'size', 'strength'],
                head=['json'])
    units = dict((k, [u]) for k, u in zip(HIT_COLUMNS, _HIT_UNITS))
    units.update(wipes=['s', 's', '1', 'ml', '1', '1', '1', '1', '1'], splashes=['s', '1', '1', 'm', '1'], head=['bytes'])
    _about(folder, os.path.basename(path), 'Every drop that lands on the pane %s (one row each, in order of time), the passes of its '
           'blades and the water thrown at it: what is heard behind the glass, from the simulation the picture shows.' % name,
           dict(column='t'), cols, units)
    return path


def save_table(folder, name, events):
    """Write a table as `<folder>/wet_<name>.jsonl`: one JSON object per line, sorted by time, in the form of the
    data folder's events (t in seconds from frame 1, kind, and free fields). Returns the path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'wet_%s.jsonl' % name)
    with _writing(path, 'w') as f:
        for e in events:
            f.write(json.dumps(e, sort_keys=True) + '\n')
    return path


def table(folder='out/wet', name=None, kind=None):
    """Read tables back: the events of `wet_<name>.jsonl` (of every wet_*.jsonl when no name is given), sorted by
    time; kind='drop', 'wipe' or 'splash' picks one kind. Each event names its pane."""
    out = []
    for fn in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if fn.startswith('wet_') and fn.endswith('.jsonl') and (name is None or fn == 'wet_%s.jsonl' % name):
            with open(os.path.join(folder, fn)) as f:
                for line in f:
                    if line.strip():
                        e = json.loads(line)
                        e.setdefault('pane', fn[4:-6])
                        if kind is None or e.get('kind') == kind:
                            out.append(e)
    out.sort(key=lambda e: e['t'])
    return out


# ------------------------------------------------------------------ where water lies on a ground
def _flood(Z, outlet=None):
    """Fill every hollow of a height grid to its brim, from the edge inwards (priority flood). Returns the filled
    heights, for each cell the cell its water runs to (-1 at the edge), and the order in which cells were reached.
    outlet: cells where water leaves as it does at the edge (a drain, a place with no ground)."""
    ny, nx = Z.shape
    z = Z.ravel().tolist()
    fill = list(z)
    parent = [-1] * (ny * nx)
    done = bytearray(ny * nx)
    heap, order = [], []
    out_ = None if outlet is None else np.asarray(outlet, bool).ravel().tolist()
    for j in range(ny):
        for i in range(nx):
            if j == 0 or i == 0 or j == ny - 1 or i == nx - 1 or (out_ is not None and out_[j * nx + i]):
                c = j * nx + i
                done[c] = 1
                heap.append((z[c], c))
    heapq.heapify(heap)
    push, pop = heapq.heappush, heapq.heappop
    while heap:
        zc, c = pop(heap)
        order.append(c)
        j, i = divmod(c, nx)
        for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            jj, ii = j + dj, i + di
            if 0 <= jj < ny and 0 <= ii < nx:
                n = jj * nx + ii
                if not done[n]:
                    done[n] = 1
                    parent[n] = c
                    if z[n] < zc:
                        fill[n] = zc
                    push(heap, (fill[n], n))
    return np.array(fill).reshape(ny, nx), np.array(parent), order


def basins(Z, cell, amount=3.0, level_fn=None, min_depth=0.003, min_cells=4, outlet=None):
    """Where water stands on a ground given as a grid of heights Z (ny, nx; `cell` metres between values), and how
    high. Every hollow is found with the height of its brim (the lowest way out) and with the area that drains
    into it; `amount` millimetres of water run together from that area, so a rut under a long slope is full when
    a wide shallow dip has only a film: ruts and the foot of edges fill first. No hollow is filled above its brim.
    level_fn(basin) -> height replaces that rule (it gets brim, floor, area_m2, catch_m2, capacity_m3 and x, y,
    the grid position of the hollow's deepest point, and is held to the brim).
    outlet: a grid of the same shape, True where water leaves (a drain, a place with no ground under it).

    Returns dict(level=(ny, nx) the water level in each wet cell, nan where the ground is dry; label=(ny, nx) the
    number of the basin, 0 where dry; basins=[dict(id, level, brim, floor, depth, area_m2, catch_m2, volume_m3,
    full, x, y)] with x, y the grid position of the deepest point)."""
    Z = np.asarray(Z, float)
    ny, nx = Z.shape
    fill, parent, order = _flood(Z, outlet)
    wet = (fill > Z + 1e-9).ravel()
    # The flood tree can leave a hollow at several points. Count each cell's rain at the
    # first hollow it reaches. This models direct runoff, without spill from other hollows.
    acc, par = [1.0] * (ny * nx), parent.tolist()
    for c in reversed(order):
        p = par[c]
        if p >= 0 and not wet[c]:
            acc[p] += acc[c]
    acc = np.array(acc)
    label = np.zeros(ny * nx, np.int64)
    zr, fr = Z.ravel(), fill.ravel()
    out, level = [], np.full(ny * nx, np.nan)
    nb = 0
    # each hollow is walked once, whether it holds water in the end or not (`seen`, not `label`: a wide hollow
    # that is turned down must not be walked again from each of its cells)
    seen = bytearray(ny * nx)
    wet_l, fr_l = wet.tolist(), fr.tolist()
    for start in np.nonzero(wet)[0].tolist():
        if seen[start]:
            continue
        nb += 1
        stack, cells_ = [start], []
        seen[start] = 1
        f0 = fr_l[start]
        while stack:
            c = stack.pop()
            cells_.append(c)
            j, i = divmod(c, nx)
            for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                jj, ii = j + dj, i + di
                if 0 <= jj < ny and 0 <= ii < nx:
                    n = jj * nx + ii
                    if wet_l[n] and not seen[n] and abs(fr_l[n] - f0) < 1e-9:
                        seen[n] = 1
                        stack.append(n)
        cs = np.array(cells_)
        zs = np.sort(zr[cs])
        brim, floor = float(fr[cs].max()), float(zs[0])
        low = cs[zr[cs].argmin()]
        b = dict(id=nb, brim=brim, floor=floor, area_m2=len(cs) * cell * cell, catch_m2=float(acc[cs].sum()) * cell * cell,
                 capacity_m3=float((brim - zs).sum() * cell * cell), x=int(low % nx), y=int(low // nx))
        if level_fn is not None:
            lv = min(brim, float(level_fn(dict(b))))
        else:
            want = amount * 1e-3 * b['catch_m2']
            if want >= b['capacity_m3']:
                lv = brim
            else:
                lo, hi = floor, brim
                for _ in range(40):
                    mid = 0.5 * (lo + hi)
                    if float(np.maximum(mid - zs, 0).sum()) * cell * cell < want:
                        lo = mid
                    else:
                        hi = mid
                lv = 0.5 * (lo + hi)
        under = cs[zr[cs] < lv]
        if lv - floor < min_depth or len(under) < min_cells:
            continue
        label[under] = nb
        level[under] = lv
        deep = cs[zr[cs].argmin()]
        b.update(level=lv, depth=lv - floor, volume_m3=float((lv - zr[under]).sum() * cell * cell), full=bool(lv >= brim - 1e-9),
                 area_m2=len(under) * cell * cell, x=int(deep % nx), y=int(deep // nx))
        out.append(b)
    return dict(level=level.reshape(ny, nx), label=label.reshape(ny, nx), basins=out, fill=fill)


def _regions(mask):
    """Number the patches of a mask that hang together (eight neighbours): 1, 2, ... and 0 outside."""
    ny, nx = mask.shape
    lab = np.where(mask, np.arange(1, ny * nx + 1).reshape(ny, nx), 0)
    while True:                                                 # every cell takes the largest number round it
        pad = np.pad(lab, 1)
        best = lab
        for a in range(3):
            for b in range(3):
                best = np.maximum(best, pad[a:a + ny, b:b + nx])
        best = np.where(mask, best, 0)
        if (best == lab).all():
            break
        lab = best
    ids = np.unique(lab[lab > 0])
    return np.where(mask, np.searchsorted(ids, lab) + 1, 0)


def standing(Z, depth, cell, min_depth=0.003):
    """The answer of basins() for water whose depth is given: Z (ny, nx) the ground, depth (ny, nx) metres of
    water over each node as its owner says (a course: C.water). Each patch of water gets one level (the middle
    of ground + depth over it); a patch nowhere deeper than min_depth is a film, not standing water."""
    Z, depth = np.asarray(Z, float), np.asarray(depth, float)
    ny, nx = Z.shape
    lab = _regions(depth > 1e-4)
    level, label, out = np.full((ny, nx), np.nan), np.zeros((ny, nx), np.int64), []
    for k in range(1, int(lab.max()) + 1):
        m = lab == k
        if float(depth[m].max()) < min_depth:
            continue
        lv = float(np.median((Z + depth)[m]))
        m &= Z < lv
        if not m.any():
            continue
        level[m], label[m] = lv, len(out) + 1
        jj, ii = np.nonzero(m)
        q = int(Z[m].argmin())
        vol = float((lv - Z[m]).sum() * cell * cell)
        out.append(dict(id=len(out) + 1, level=lv, brim=lv, floor=float(Z[m].min()), depth=lv - float(Z[m].min()), area_m2=float(m.sum()) * cell * cell,
                        catch_m2=float(m.sum()) * cell * cell, capacity_m3=vol, volume_m3=vol, full=True, x=int(ii[q]), y=int(jj[q])))
    return dict(level=level, label=label, basins=out, fill=np.where(np.isfinite(level), level, Z))


# ------------------------------------------------------------------ a simulation kept beside the scene's data
def _payload(drops, digest=False):
    """Everything of a simulation as named arrays: what save() writes and what digest() is taken over."""
    stats = dict(drops.stats)
    stats.pop('took', None)             # seconds of this machine, not of the water: in neither the digest nor the kept file
    ch = drops.chart
    items = {'seg_' + k: v for k, v in drops.seg.items()}
    items.update(chart_wh=np.array([ch.W, ch.H]), chart_P=ch.P, chart_N=ch.N, chart_inside=ch.inside, t0=np.array(drops.t0),
                 chart_frame=np.array(ch.frame) if ch.frame is not None else np.zeros((0, 3)),
                 events=np.frombuffer(json.dumps(drops.events, sort_keys=True).encode(), np.uint8),
                 stats=np.frombuffer(json.dumps(stats, sort_keys=True).encode(), np.uint8))
    items.update({'skin_' + k: v for k, v in (drops.skin or {}).items()})
    return items


def save(drops, folder, name):
    """Keep a simulation as `<folder>/wet_<name>.npz`, for a program that simulates before the scene is built (the
    data program `out/simulate.py`): it gives `drops.table(pane=name)` to channels.save(events=...), calls this,
    and every shot's build shows exactly these drops with pane(name, glass, drops='out/data'). The table's event
    `wet` carries the digest of what is kept here (pieces, skin, chart and clock), so the pinned events pin this
    file too. Beside it the impacts are written as `wet_<name>_hits.npz` (see hits(): the small file that the
    sound is made from). The files appear whole or not at all. Returns the path of the simulation."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'wet_%s.npz' % name)
    load = _payload(drops)
    with _writing(path, 'wb') as f:
        _write_npz(f, load)
    _about(folder, os.path.basename(path), 'The water on the pane %s as simulated (kit/wet.py: pieces over time, the thrown sheet, '
           'the chart and the clock), for wet.pane(%r, glass, drops=folder); seconds inside it count from its own beginning.' % (name, name),
           None, dict((k, [k]) for k in load), dict((k, ['1']) for k in load))
    save_hits(drops, folder, name)
    return path


def _heads(folder, name):
    """The events `wet` that the folder's events.jsonl has for this pane."""
    pe = os.path.join(folder, 'events.jsonl')
    if not os.path.isfile(pe):
        return []
    with open(pe) as f:
        return [e for e in (json.loads(line) for line in f if line.strip()) if e.get('kind') == 'wet' and e.get('pane') == name]


def again(folder, name):
    """Make a pane's simulation again from the recipe that the folder's events.jsonl carries for it (see
    Drops.table(recipe=True)): for a build that is handed the events and nothing else. The result must be the
    simulation the events name, to the bit; a ValueError says so when it is not."""
    heads = _heads(folder, name)
    if len(heads) != 1 or not heads[0].get('recipe'):
        raise FileNotFoundError('wet: %s has neither wet_%s.npz nor one event `wet` with a recipe for the pane %s' % (folder, name, name))
    r = heads[0]['recipe']
    d = simulate(chart_flat(**r['chart']), **r['args'])
    d.t0 = float(r['t0'])
    if d.digest() != heads[0].get('digest'):
        raise ValueError('wet: made again from its recipe, the water of the pane %s is not the water %s names (another numpy, '
                         'another processor, or another wet.py): keep wet_%s.npz beside the events instead' % (name, folder, name))
    return d


def load(folder, name):
    """Read a simulation that save() kept; where there is no such file, make it again from the recipe in the
    folder's events.jsonl. Where events.jsonl names this pane's simulation, the two must be the same one: a
    ValueError says so when they are not."""
    folder = str(folder)
    path = os.path.join(folder, 'wet_%s.npz' % name)
    if not os.path.isfile(path):
        return again(folder, name)
    with np.load(path, allow_pickle=False) as z:
        seg = {k[4:]: np.array(z[k]) for k in z.files if k.startswith('seg_')}
        fr = np.array(z['chart_frame'])
        ch = Chart(float(z['chart_wh'][0]), float(z['chart_wh'][1]), z['chart_P'], z['chart_N'], z['chart_inside'],
                   frame=tuple(fr) if len(fr) else None)
        d = Drops(ch, seg, json.loads(bytes(z['events']).decode()), json.loads(bytes(z['stats']).decode()), t0=float(z['t0']))
        d.skin = {k[5:]: np.array(z[k]) for k in z.files if k.startswith('skin_')} or None
    heads = _heads(folder, name)
    if heads and (len(heads) != 1 or heads[0].get('digest') != d.digest() or heads[0].get('t') != round(d.t0, 4)):
        raise ValueError('wet: %s is not the simulation that %s/events.jsonl names for the pane %s: run the data program again' % (path, folder, name))
    return d


# ------------------------------------------------------------------ Blender from here on (bpy is imported when used)
_DRY = [0.0]


def dry(value=None):
    """One value for everything this kit adds to a scene: 0 (the default) leaves every call as wet as it says, 1
    makes the scene dry (pane: nothing, also with saved drops; wetten: the materials stay as they are; puddles:
    none, or damp patches with damp=True; veil: nothing), values between scale the rain, the wetness and the
    water that is made new (saved drops are shown as they were saved). Call it once, before the other calls,
    with the scene's setting. Returns the value in force."""
    if value is not None:
        _DRY[0] = min(1.0, max(0.0, float(value)))
    return _DRY[0]


def _kit(name):
    """A module of the kit, from this file's own folder: a session's `out/` is ahead of the kit on the path, and
    a file of the same name there must not be taken for it."""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    got = sys.modules.get(name)
    if got is not None and os.path.dirname(os.path.abspath(getattr(got, '__file__', '') or '')) == here:
        return got
    key = '_wet_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(here, name + '.py'))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return sys.modules[key]


def _see_through(sc, what, count):
    """Keep `count` transparent bounces for one thing of this kit, on top of what the scene had before the kit's
    first call. Every sheet of far rain, the pane's skin and each stick of near rain takes one from a ray that only
    passes through it, and a ray that has none left is black: behind twelve sheets, with the eight that Cycles
    gives, the sky came out at a third of its light."""
    kept = json.loads(sc.get('wet_see_through', '{}'))
    kept.setdefault('', int(sc.cycles.transparent_max_bounces))             # what the scene had
    kept[str(what)] = int(count)
    sc['wet_see_through'] = json.dumps(kept, sort_keys=True)
    sc.cycles.transparent_max_bounces = max(int(sc.cycles.transparent_max_bounces), sum(kept.values()))


def _obj(x):
    import bpy
    if isinstance(x, str):
        ob = bpy.data.objects.get(x)
        if ob is None:
            raise ValueError('wet: there is no object named %r' % x)
        return ob
    return x


def _shot(strict=True):
    """The shot that is being built and the frames of the shots before it, from build.py's command line
    (`--shot SID`) and the contract beside it; (None, 0) for any other program. A shot whose place on the scene's
    clock cannot be read is an error (strict), unless the caller knows the frames before it by itself."""
    try:
        a = sys.argv[sys.argv.index('--') + 1:]
        sid = a[a.index('--shot') + 1].strip().upper()
    except (ValueError, IndexError):
        return None, 0
    folder = 'out'
    for flag in ('-P', '--python'):
        if flag in sys.argv[:-1]:
            folder = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index(flag) + 1]))
    before = 0
    try:
        with open(os.path.join(folder, 'contracts.json')) as f:
            shots = json.load(f)['shots']
        for s in shots:
            if str(s['id']).upper() == sid:
                return sid, before
            before += int(s['frames'])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if strict:
            raise ValueError('wet: cannot read the shot clock for %s (contracts.json beside the program): give frames_before' % sid) from exc
        return sid, 0
    if strict:
        raise ValueError('wet: shot %s is not in contracts.json: give frames_before' % sid)
    return sid, 0


def _triangles(ob, uv=None):
    """Corner positions and corner normals (and the corners' UV coordinates) of an object's triangles as it is
    after its modifiers, in its own space."""
    import bpy
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        if n == 0:
            raise ValueError('wet: %s has no faces' % ob.name)
        vi, li = np.zeros(n * 3, np.int32), np.zeros(n * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', vi)
        me.loop_triangles.foreach_get('loops', li)
        co = np.zeros(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        cn = np.zeros(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get('vector', cn)
        tri_p = co.reshape(-1, 3).astype(float)[vi].reshape(n, 3, 3)
        tri_n = cn.reshape(-1, 3).astype(float)[li].reshape(n, 3, 3)
        tri_uv = None
        if uv:
            layer = me.uv_layers.get(uv) if isinstance(uv, str) else me.uv_layers.active
            if layer is None:
                raise ValueError('wet: %s has no UV map %r' % (ob.name, uv))
            uvs = np.zeros(len(me.loops) * 2, np.float32)
            layer.data.foreach_get('uv', uvs)
            tri_uv = uvs.reshape(-1, 2).astype(float)[li].reshape(n, 3, 2)
    finally:
        ev.to_mesh_clear()
    return tri_p, tri_n, tri_uv


def _moves(ob):
    """Does this object, or anything it hangs on, move by keys, drivers or constraints?"""
    while ob is not None:
        ad = ob.animation_data
        if (ad is not None and (ad.action is not None or len(ad.drivers) or len(ad.nla_tracks))) or len(ob.constraints):
            return True
        ob = ob.parent
    return False


def _hush(keep):
    """Before a walk over the frames of a shot: every object of the scene that does not carry one of `keep` (its
    parents, the targets of its constraints and of its drivers, and theirs) is hidden from the viewport, so that a
    step of a frame works out what moves the camera and the pane and not the whole scene. In a joined scene the
    scattered fields of the land alone cost two seconds a step, and a long shot has thousands of steps. Returns
    the objects it hid, for _unhush()."""
    import bpy
    need, todo = set(), [o for o in keep if o is not None]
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


def _unhush(held):
    """Show again what _hush() hid (a keyed hide_viewport takes its own value at the next step of a frame)."""
    for o in held:
        o.hide_viewport = False


def _euler(X, Y, Z):
    """Euler angles (XYZ, as Blender counts them) of the rotations whose columns are the unit vectors X, Y, Z."""
    b = -np.arcsin(np.clip(X[:, 2], -1.0, 1.0))
    a = np.arctan2(Y[:, 2], Z[:, 2])
    c = np.arctan2(X[:, 1], X[:, 0])
    return np.stack([a, b, c], 1)


def _named(ng, name, kind='FLOAT'):
    """A named attribute of the points as a field (the node has one output per type in some versions: the live one)."""
    n = ng.nodes.new('GeometryNodeInputNamedAttribute')
    n.data_type = kind
    n.inputs['Name'].default_value = name
    return [o for o in n.outputs if o.enabled and o.name == 'Attribute'][0]


def _point_attr(me, name, kind, values):
    a = me.attributes.new(name, kind, 'POINT')
    if kind == 'FLOAT_VECTOR':
        a.data.foreach_set('vector', np.ascontiguousarray(values, np.float32).ravel())
    elif kind == 'INT':
        a.data.foreach_set('value', np.ascontiguousarray(values, np.int32))
    else:
        a.data.foreach_set('value', np.ascontiguousarray(values, np.float32))


# ------------------------------------------------------------------ glass
def glass(name='WET_glass', thin=True, tint=(1.0, 1.0, 1.0), ior=1.5):
    """A material for a pane; returns it (the one of that name where it exists).

    thin=True   for a pane that is ONE sheet of faces (the usual window or visor of a scene): it lets
                light through straight and mirrors by the angle, as a sheet with two faces does. A refracting
                material on a single sheet bends every ray as if the glass never ended: the whole view shifts
                and the drops on it show the wrong picture.
    thin=False  for a pane that is a solid with two faces: real refraction, and shadows that let light through."""
    import bpy
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m['c2v_clear'] = 1                                          # a thing one looks through (see pane())
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs['Color'].default_value = (*tint, 1.0)
    mix = nt.nodes.new('ShaderNodeMixShader')
    S = _kit('sim')
    if thin:
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        cos = S._m(nt, 'ABSOLUTE', S._vm(nt, 'DOT_PRODUCT', geo.outputs['Normal'], geo.outputs['Incoming']))
        f0 = ((ior - 1.0) / (ior + 1.0)) ** 2
        one = S._m(nt, 'ADD', S._m(nt, 'MULTIPLY', S._m(nt, 'POWER', S._m(nt, 'SUBTRACT', 1.0, cos, clamp=True), 5.0), 1.0 - f0), f0)
        both = S._m(nt, 'DIVIDE', S._m(nt, 'MULTIPLY', one, 2.0), S._m(nt, 'ADD', one, 1.0))        # two faces: 2F / (1 + F)
        gl = nt.nodes.new('ShaderNodeBsdfGlossy')
        gl.inputs['Roughness'].default_value = 0.0
        nt.links.new(both, mix.inputs[0])
        nt.links.new(clear.outputs[0], mix.inputs[1])
        nt.links.new(gl.outputs[0], mix.inputs[2])
    else:
        p = nt.nodes.new('ShaderNodeBsdfPrincipled')
        p.inputs['Base Color'].default_value = (*tint, 1.0)
        p.inputs['Transmission Weight'].default_value = 1.0
        p.inputs['Roughness'].default_value = 0.0
        p.inputs['IOR'].default_value = ior
        lp = nt.nodes.new('ShaderNodeLightPath')
        clear.inputs['Color'].default_value = (0.92 * tint[0], 0.92 * tint[1], 0.92 * tint[2], 1.0)
        nt.links.new(lp.outputs['Is Shadow Ray'], mix.inputs[0])
        nt.links.new(p.outputs[0], mix.inputs[1])
        nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


# ------------------------------------------------------------------ the shapes water takes on glass
# kind, seed, how far the edge wanders from a circle, how long it is for its width, how far its top leans the way it is pulled
_SHAPES = (('round', 1, 0.03, 1.00, 0.0), ('round', 2, 0.07, 1.00, 0.0), ('round', 3, 0.10, 1.07, 0.0), ('round', 4, 0.06, 1.14, 0.0),
           ('round', 5, 0.13, 1.00, 0.0), ('round', 6, 0.06, 1.05, 0.5), ('round', 7, 0.09, 1.10, 0.9), ('flat', 8, 0.10, 1.05, 0.2),
           ('runner', 9, 0.05, 1.00, 0.8), ('ridge', 10, 0.0, 1.0, 0.0), ('sheet', 11, 0.30, 1.00, 0.0), ('sheet', 12, 0.34, 1.10, 0.0))
_SAG_A, _SAG_B, _FLAT, _RUNNER, _RIDGE, _SHEET = 5, 6, 7, 8, 9, 10


def _ridge(nx=8, ny=10):
    """A stretch of the trail a running drop leaves: a low ridge along y from -1 to 1, widest and highest in the
    middle and running out to nothing at both ends, over a foot. Stretches laid end to end overlap a little, and
    the trail reads as a rivulet that is breaking into long beads, which is what such a trail does. Stretches of
    even width showed every joint as a ring across the trail, with end walls and with open ends alike."""
    ys = np.linspace(-1.0, 1.0, ny + 1)
    wy = np.maximum(1.0 - ys ** 2, 0.0) ** 0.35
    wy[[0, -1]] = 0.04
    xs = np.linspace(-1.0, 1.0, nx + 1)
    top = [[x * w, y, (1.0 - x * x) * w] for y, w in zip(ys, wy) for x in xs]
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
             for j in range(ny) for i in range(nx)]
    # the foot has corners of its own, so that the edge stays sharp: up the left side, down the right one
    rim = [top[j * (nx + 1)] for j in range(ny + 1)] + [top[j * (nx + 1) + nx] for j in range(ny, -1, -1)]
    k = len(top)
    faces.append(tuple(range(k, k + len(rim))))
    return np.array(top + rim), faces, [True] * (nx * ny) + [False], None


def _cap(kind, seed, amp, ell, lean, contact_deg, rings, segs):
    """One shape of water on glass: (vertices, faces, which faces are smooth). Its foot lies in z = 0 with radius
    about 1 and its top at z = 1, so that an instance scaled by (r, r, height) is the drop; +y is the way the
    water is pulled. No drop on used glass has a round foot: the edge wanders."""
    th = math.radians(min(max(contact_deg, 20.0), 140.0))
    a = np.arange(segs) * 2 * math.pi / segs
    g = np.ones(segs)
    for k in (2, 3, 4, 5, 7):
        g += amp * 2.0 * (_u1(seed * 31 + k, 91) - 0.5) / math.sqrt(k - 1) * np.cos(k * a + 6.2832 * _u1(seed * 31 + k, 92))
    g = g / g.mean()
    q = np.arange(1, rings + 1) / rings
    if kind in ('flat', 'sheet'):                               # a flat top and a steep edge
        rho = np.sin(0.5 * math.pi * q)
        z = np.sqrt(np.maximum(1.0 - rho ** 4, 0.0))
    else:                                                       # part of a ball that meets the glass at the contact angle
        R = 1.0 / math.sin(th)
        rho = R * np.sin(th * q)
        z = (R * np.cos(th * q) - R * math.cos(th)) / math.tan(th / 2)
    z[-1] = 0.0
    X = rho[:, None] * (g * np.cos(a))[None, :] / ell
    Y = rho[:, None] * (g * np.sin(a))[None, :] * ell
    Z = np.repeat(z[:, None], segs, 1)
    top = 1.0
    if kind == 'sheet':                                         # thrown water is not level: waves on its top
        p = [6.2832 * _u1(seed * 31 + k, 93) for k in range(4)]
        w = 0.5 + 0.3 * np.sin(5.0 * X + p[0]) * np.sin(4.0 * Y + p[1]) + 0.2 * np.sin(9.0 * X - 7.0 * Y + p[2])
        Z = Z * (0.55 + 0.45 * w)
        top = 0.55 + 0.45 * (0.5 + 0.3 * math.sin(p[0]) * math.sin(p[1]) + 0.2 * math.sin(p[2]))
    if kind == 'runner':
        # A drop that runs keeps a round front and draws its rear out to a corner, the sharper the faster it runs
        # (Podgorski, Flesselles and Limat, Phys. Rev. Lett. 87, 036102, 2001): a short teardrop, never a dart.
        back = np.clip(-Y, 0.0, None)
        X = X * (1.0 - 0.6 * np.minimum(back, 1.0) ** 1.2)
        Z = Z * (1.0 - 0.4 * np.minimum(back, 1.0))
        Y = np.where(Y < 0, Y * 1.5, Y)
    Y = Y + 0.35 * lean * Z
    verts = np.concatenate([[[0.0, 0.35 * lean * top, top]], np.stack([X, Y, Z], 2).reshape(-1, 3),
                            np.stack([X[-1], Y[-1], np.zeros(segs)], 1)])

    def v(k, j):
        return 1 + (k - 1) * segs + j % segs
    faces = [(0, v(1, j), v(1, j + 1)) for j in range(segs)]
    faces += [(v(k, j), v(k + 1, j), v(k + 1, j + 1), v(k, j + 1)) for k in range(1, rings) for j in range(segs)]
    smooth = [True] * len(faces) + [False]
    foot = 1 + rings * segs                                     # the foot has corners of its own: the edge stays sharp
    faces.append(tuple(foot + j for j in range(segs - 1, -1, -1)))
    return verts, faces, smooth, None


def _water_material(name, dirt_color, source='INSTANCER'):
    """Water as the instances carry it: clear and sharp, or brown and murky where the simulation says `dirty`
    (a quarter of the light is thrown back by what is in it, the rest comes through tinted and unsharp)."""
    import bpy
    C = _kit('craft')
    m = bpy.data.materials.new(name)
    p = C.principled(m)
    nt = m.node_tree
    dirty, rough = nt.nodes.new('ShaderNodeAttribute'), nt.nodes.new('ShaderNodeAttribute')
    dirty.attribute_type = rough.attribute_type = source
    dirty.attribute_name, rough.attribute_name = 'wet_dirty', 'wet_rough'
    p.inputs['IOR'].default_value = 1.333
    nt.links.new(C._mix_color(nt, dirty.outputs['Fac'], (1.0, 1.0, 1.0, 1.0), (*dirt_color, 1.0)), p.inputs['Base Color'])
    nt.links.new(rough.outputs['Fac'], p.inputs['Roughness'])
    nt.links.new(C._math(nt, 'SUBTRACT', 1.0, C._math(nt, 'MULTIPLY', dirty.outputs['Fac'], 0.25)), p.inputs['Transmission Weight'])
    return m


def _caps(name, contact_deg, detail, dirt_color, source='INSTANCER'):
    """The collection of shapes that the water of one pane is made of (it is in no scene: only instanced)."""
    import bpy
    col = bpy.data.collections.new(name + '_caps')
    water = _water_material(name + '_water', dirt_color, source)
    for i, (kind, seed, amp, ell, lean) in enumerate(_SHAPES):
        if kind == 'ridge':
            verts, faces, smooth, edge = _ridge()
        else:
            rings, segs = max(3, int((12 if kind == 'sheet' else 8) * detail)), max(10, int((48 if kind == 'sheet' else 28) * detail))
            verts, faces, smooth, edge = _cap(kind, seed, amp, ell, lean, contact_deg, rings, segs)
        me = bpy.data.meshes.new('%s_cap_%02d' % (name, i))
        me.from_pydata(verts.tolist(), [], faces)
        me.update()
        me.polygons.foreach_set('use_smooth', smooth)
        me.materials.append(water)
        col.objects.link(bpy.data.objects.new(me.name, me))
    return col


def _drops_object(name, parent, d, shift, f0, f1, fps, gap, k0, detail, dirt_color, collection, runs=False, realize=False):
    """The simulation as an object: one point per piece with what Geometry Nodes need to show it at any moment."""
    import bpy
    S = _kit('sim')
    s, ch = d.seg, d.chart
    t0p, t1p = s['t0'] + shift, s['t1'] + shift

    def frame_offsets(seconds):
        # The GN Frame output is exactly integral at frame centers. If a float32
        # interval boundary would round back onto the previous center, keep it
        # after that center. Preserve the original seconds as metadata.
        v = (seconds * fps).astype(np.float32)
        near = np.rint(v)
        after = (v == near) & (seconds > near.astype(float) / fps)
        v[after] = np.nextafter(v[after], np.float32(np.inf))
        return v

    still = (s['x0'] == s['x1']) & (s['y0'] == s['y1']) & (s['r0'] == s['r1'])
    last = np.abs(s['t1'] - d.stats.get('end', 1e30)) < 1e-9
    t1p = np.where(last, t1p + 2.0, t1p)                        # what is there at the end stays (a handle after the shot)
    t0p = np.where(still & (t0p <= 0.0), t0p - 2.0, t0p)        # what was there at the beginning was there before
    keep = (t1p > -2.0 / fps) & (t0p < (f1 - f0 + 3) / fps)
    if runs:                                                    # what running drops leave is shown as runs, not as points
        keep &= ~((s['kind'] == TRACK) & (s['run'] > 0.5))
    g = {k: v[keep] for k, v in s.items()}
    t0p, t1p = t0p[keep], t1p[keep]
    n = len(t0p)
    P0, N0 = ch.at(g['x0'], g['y0'])
    P1, N1 = ch.at(g['x1'], g['y1'])
    P0, P1 = (P0 + N0 * gap) / k0, (P1 + N1 * gap) / k0
    Tx, Ty = ch.tangents(g['x0'], g['y0'])
    # which shape: by what it is, how large it is for what the glass holds, whether it runs
    r_slide, tan_h = d.stats.get('slide_mm', 4.4) / 2000.0, d.stats.get('tan_half', 0.577)
    u5 = _u(g['key'], 771)
    rmax = np.maximum(g['r0'], g['r1'])
    shape = np.minimum((u5 * 5).astype(int), 4)
    shape = np.where(rmax > 0.5 * r_slide, _SAG_A, shape)
    shape = np.where(rmax > 0.8 * r_slide, _SAG_B, shape)
    shape = np.where(g['h0'] < 0.8 * g['r0'] * tan_h, _FLAT, shape)
    shape = np.where((g['run'] > 0.5) & (g['speed'] > 0.02), _RUNNER, shape)
    track = g['kind'] == TRACK
    shape = np.where(track, _RIDGE, shape)                       # a line of water
    shape = np.where(g['kind'] == SHEET, _SHEET + (u5 > 0.5), shape)
    ang = 6.2831853 * _u(g['key'], 772)
    free = shape < _SAG_A                                       # a small drop is pulled nowhere: it lies as it fell
    hx, hy = np.where(free, np.cos(ang), g['hx']), np.where(free, np.sin(ang), g['hy'])
    # inside a blade's reach the glass is wiped clean and still wet: a drop that lands there does not stand up as
    # a bead, it lies flat and wide, and at speed it is drawn out the way the air goes
    wide, low, splat = np.ones(n), np.ones(n), np.zeros(n, bool)
    if d.skin is not None and d.skin['band'].any():
        sk = d.skin
        bi = np.clip((g['x0'] / sk['grid'][2]).astype(int), 0, int(sk['grid'][0]) - 1)
        bj = np.clip((g['y0'] / sk['grid'][3]).astype(int), 0, int(sk['grid'][1]) - 1)
        splat = sk['band'][bj, bi] & free & ((g['kind'] == ARRIVED) | (g['kind'] == SPATTER))
        shape = np.where(splat, _FLAT, shape)
        wide, low = np.where(splat, 1.25, 1.0), np.where(splat, 0.5, 1.0)
        way, u_air = d.stats.get('air_way'), d.stats.get('air_tan', 0.0)
        if way is not None and u_air > 5.0:
            hx, hy = np.where(splat, way[0], hx), np.where(splat, way[1], hy)
    Y = hx[:, None] * Tx + hy[:, None] * Ty
    Y = Y - (Y * N0).sum(1, keepdims=True) * N0
    Y = Y / np.maximum(np.linalg.norm(Y, axis=1, keepdims=True), 1e-12)
    X = np.cross(Y, N0)
    rot = _euler(X, Y, N0) if n else np.zeros((0, 3))
    long = np.where(shape == _RUNNER, 1.0 + np.minimum(0.3, 2.0 * g['speed']), 1.0)
    long = np.where(splat, 1.0 + min(1.5, d.stats.get('air_tan', 0.0) / 15.0) * (0.4 + 0.6 * u5), long)
    # a trail is a low ridge, a fourteenth as high as it is wide, whatever the simulation says of its thickness;
    # its stretches are of unequal width and length (some overlap the next, some leave a gap): a rivulet that
    # has broken up, not a string of equal beads
    tw, tl = 0.55 + 0.5 * _u(g['key'], 773), (0.38 + 0.30 * _u(g['key'], 774)) * g['aux']
    s0 = np.stack([np.where(track, tw * g['r0'], g['r0'] * wide), np.where(track, tl, g['r0'] * long * wide), np.where(track, 0.07 * g['r0'], g['h0'] * low)], 1) / k0
    s1 = np.stack([np.where(track, tw * g['r1'], g['r1'] * wide), np.where(track, tl, g['r1'] * long * wide), np.where(track, 0.07 * g['r1'], g['h1'] * low)], 1) / k0
    rough = np.clip(0.35 * g['dirty'], 0.0, 0.35)                 # dirty water is murky: nothing is seen sharp through it
    # The line a blade leaves is a ribbon of water some hundredths of a millimetre thick that lasts under a second
    # (the simulation's own time for it): too short to break into beads. So it is clear: it bends the view a
    # little along its length and whitens nothing. Drawn as a line that scatters it read as a scratch in the glass.

    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    if n:
        me.vertices.foreach_set('co', np.ascontiguousarray(P0, np.float32).ravel())
        for nm, kind, val in (('wet_p1', 'FLOAT_VECTOR', P1), ('wet_s0', 'FLOAT_VECTOR', s0), ('wet_s1', 'FLOAT_VECTOR', s1),
                              ('wet_rot', 'FLOAT_VECTOR', rot), ('wet_t0', 'FLOAT', t0p), ('wet_t1', 'FLOAT', t1p),
                              ('wet_frame0', 'FLOAT', frame_offsets(t0p)), ('wet_frame1', 'FLOAT', frame_offsets(t1p)),
                              ('wet_dirty', 'FLOAT', g['dirty']), ('wet_rough', 'FLOAT', rough), ('wet_shape', 'INT', shape),
                              ('wet_kind', 'INT', g['kind']), ('wet_drop', 'INT', g['drop']), ('id', 'INT', g['uid'])):
            _point_attr(me, nm, kind, val)
    me.update()
    ob = bpy.data.objects.new(name, me)
    cols = [collection] if collection is not None else (list(parent.users_collection)[:1] or [bpy.context.scene.collection])
    cols[0].objects.link(ob)
    ob.parent = parent                                          # the points are in the pane's own space: they go where it goes
    ob.visible_shadow = False                                   # a lens of water throws no shadow worth its noise

    ng, gi, go = S._gn(name + '_nodes')
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    t = S._m(ng, 'SUBTRACT', tm.outputs['Frame'], float(f0))
    t0a, t1a = _named(ng, 'wet_frame0'), _named(ng, 'wet_frame1')
    gone = S._m(ng, 'MAXIMUM', S._m(ng, 'LESS_THAN', t, t0a), S._m(ng, 'SUBTRACT', 1.0, S._m(ng, 'LESS_THAN', t, t1a)))
    cut = ng.nodes.new('GeometryNodeDeleteGeometry')
    cut.domain = 'POINT'
    ng.links.new(gi.outputs[0], cut.inputs['Geometry'])
    ng.links.new(gone, cut.inputs['Selection'])
    f = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', t, t0a), S._m(ng, 'MAXIMUM', S._m(ng, 'SUBTRACT', t1a, t0a), 1e-6), clamp=True)
    pos = ng.nodes.new('GeometryNodeInputPosition')
    move = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(cut.outputs['Geometry'], move.inputs['Geometry'])
    ng.links.new(S._vm(ng, 'SCALE', S._vm(ng, 'SUBTRACT', _named(ng, 'wet_p1', 'FLOAT_VECTOR'), pos.outputs['Position']), scale=f),
                 move.inputs['Offset'])
    s0a, s1a = _named(ng, 'wet_s0', 'FLOAT_VECTOR'), _named(ng, 'wet_s1', 'FLOAT_VECTOR')
    size = S._vm(ng, 'ADD', s0a, S._vm(ng, 'SCALE', S._vm(ng, 'SUBTRACT', s1a, s0a), scale=f))
    turn = ng.nodes.new('FunctionNodeEulerToRotation')
    ng.links.new(_named(ng, 'wet_rot', 'FLOAT_VECTOR'), turn.inputs[0])
    ci = ng.nodes.new('GeometryNodeCollectionInfo')
    ci.transform_space = 'ORIGINAL'
    ci.inputs['Collection'].default_value = _caps(name, d.stats.get('contact_deg', 60.0), detail * (0.5 if realize else 1.0), dirt_color,
                                                  'GEOMETRY' if realize else 'INSTANCER')
    ci.inputs['Separate Children'].default_value = True
    ci.inputs['Reset Children'].default_value = True
    io = ng.nodes.new('GeometryNodeInstanceOnPoints')
    io.inputs['Pick Instance'].default_value = True
    ng.links.new(move.outputs['Geometry'], io.inputs['Points'])
    ng.links.new(ci.outputs[0], io.inputs['Instance'])
    ng.links.new(_named(ng, 'wet_shape', 'INT'), io.inputs['Instance Index'])
    ng.links.new(turn.outputs[0], io.inputs['Rotation'])
    ng.links.new(size, io.inputs['Scale'])
    if realize:
        # one mesh in the pane's own space: the renderer then has one thing that moves with the pane, not tens of
        # thousands of instances whose boxes each stretch over the pane's whole way while the shutter is open
        real = ng.nodes.new('GeometryNodeRealizeInstances')
        ng.links.new(io.outputs['Instances'], real.inputs['Geometry'])
        ng.links.new(real.outputs['Geometry'], go.inputs[0])
        if getattr(ob, 'cycles', None) is not None:
            ob.cycles.use_deform_motion = False                 # it goes with the pane; its own creep inside a frame is not blurred
    else:
        ng.links.new(io.outputs['Instances'], go.inputs[0])
    ob['wet_realized'] = bool(realize)
    ob.modifiers.new('WET_pane', 'NODES').node_group = ng
    return ob


def _flip_if_inward(P, faces, N):
    """Faces (rows of four indices) wound so that their normal agrees with N at their first corner."""
    if not len(faces):
        return faces
    a, b, c = P[faces[:, 0]], P[faces[:, 1]], P[faces[:, 2]]
    wrong = (np.cross(b - a, c - a) * N[faces[:, 0]]).sum(1) < 0
    faces = faces.copy()
    faces[wrong] = faces[wrong][:, ::-1]
    return faces


def _atlas(name, tiles):
    """The frames of a sheet as one picture kept in the file: tile after tile, each with a rim of its own edge."""
    import bpy
    nt, ny, nx, _c = tiles.shape
    px, py = nx + 2, ny + 2
    ncol = int(max(1, round(math.sqrt(nt * py / float(px)))))
    nrow = int(math.ceil(nt / float(ncol)))
    A = np.zeros((nrow * py, ncol * px, 4), np.float32)
    A[..., 3] = 1.0
    for i in range(nt):
        r, c = divmod(i, ncol)
        A[r * py:(r + 1) * py, c * px:(c + 1) * px, :3] = np.pad(tiles[i].astype(np.float32), ((1, 1), (1, 1), (0, 0)), mode='edge')
    img = bpy.data.images.new(name + '_sheet', ncol * px, nrow * py, alpha=True, float_buffer=True, is_data=True)
    img.pixels.foreach_set(A.ravel())
    img.pack()                                                  # it lives in the file: the farm needs no picture beside it
    return img, ncol, px, py


def _sheet_stands(nt, h, uv):
    """Where thrown water of thickness h (millimetres) still stands as a sheet. Water on glass that it does not
    wet fully cannot thin out evenly: a thin sheet tears open in holes that grow, and what is left stands as
    patches and fingers (dewetting: de Gennes, Brochard-Wyart and Quere, Capillarity and Wetting Phenomena,
    2004, chapter 7). Where it tears first is the glass's own matter, so the places stay where they are on the
    pane: at 0.015 mm in some, at half a millimetre in others (the two numbers are estimates)."""
    S = _kit('sim')
    tear = nt.nodes.new('ShaderNodeTexNoise')
    tear.noise_dimensions = '2D'
    tear.inputs['Scale'].default_value, tear.inputs['Detail'].default_value = 70.0, 2.0
    nt.links.new(uv, tear.inputs['Vector'])
    return S._m(nt, 'GREATER_THAN', h, S._m(nt, 'MULTIPLY_ADD', _smooth(nt, tear.outputs['Fac'], 0.35, 0.65), 0.5, 0.015))


def _skin_material(name, dirt_color, small_rate, haze, has_sheet):
    """The skin's upper face. Where thrown water lies: water that bends the view by its slope and hides it by the
    dirt in it, the more the thicker it is, with a rim that stands up at its edge. Elsewhere: the film a blade has
    just left (a faint veil that is gone within the second), the film of dirt, and the drops too small to be
    lenses of their own, as specks that scatter the light: as many as have arrived since a blade last passed."""
    import bpy
    S = _kit('sim')
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')

    def attr(nm, sock='Fac'):
        n = nt.nodes.new('ShaderNodeAttribute')
        n.attribute_name = nm
        return n.outputs[sock]

    def bsdf(kind, color=None, **inputs):
        n = nt.nodes.new(kind)
        if color is not None:
            if isinstance(color, (tuple, list)):
                n.inputs['Color'].default_value = (*color[:3], 1.0)
            else:
                nt.links.new(color, n.inputs['Color'])
        for k, v in inputs.items():
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                nt.links.new(v, n.inputs[k])
        return n.outputs[0]

    def mix(fac, a, b):
        n = nt.nodes.new('ShaderNodeMixShader')
        for i, v in enumerate((fac, a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    C = _kit('craft')
    h, c, D, age, band, tnow = attr('wet_h'), attr('wet_c'), attr('wet_d'), attr('wet_age'), attr('wet_band'), attr('wet_t')
    uv = attr('wet_uv', 'Vector')
    pale = tuple(0.2 + 0.8 * v for v in dirt_color)
    # ---- no thrown water here: veil, film of dirt, specks
    fresh = S._m(nt, 'MULTIPLY', S._m(nt, 'MULTIPLY', band, S._m(nt, 'SUBTRACT', 1.0, _smooth(nt, age, 0.0, 1.2))), 0.012 * haze)
    veil = S._m(nt, 'ADD', fresh, S._m(nt, 'MULTIPLY', D, 0.3), clamp=True)
    vcol = C._mix_color(nt, S._m(nt, 'DIVIDE', D, S._m(nt, 'ADD', D, 0.05)), (0.8, 0.8, 0.8, 1.0), (*pale, 1.0))
    pitch = 0.0015
    vo = nt.nodes.new('ShaderNodeTexVoronoi')
    vo.voronoi_dimensions, vo.feature = '2D', 'F1'
    vo.inputs['Scale'].default_value = 1.0 / pitch
    nt.links.new(uv, vo.inputs['Vector'])
    rgb = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(vo.outputs['Color'], rgb.inputs[0])
    # how many of them lie on a square metre: what has arrived since the last pass (they dry and join, so no more
    # than eight seconds' worth), and for a while after a pass the beads the blade's film broke into
    since = S._m(nt, 'MINIMUM', S._m(nt, 'MAXIMUM', age, 0.0), 8.0)
    broke = S._m(nt, 'MULTIPLY', S._m(nt, 'MULTIPLY', band, _smooth(nt, age, 0.15, 0.8)), S._m(nt, 'SUBTRACT', 1.0, _smooth(nt, age, 1.5, 4.0)))
    count = S._m(nt, 'ADD', S._m(nt, 'MULTIPLY', since, small_rate), S._m(nt, 'MULTIPLY', broke, 25000.0 * haze))
    there = S._m(nt, 'LESS_THAN', rgb.outputs['Red'], S._m(nt, 'MULTIPLY', count, pitch * pitch))
    disc = S._m(nt, 'LESS_THAN', vo.outputs['Distance'], S._m(nt, 'MULTIPLY_ADD', rgb.outputs['Green'], 0.17, 0.08))
    speck = S._m(nt, 'MULTIPLY', there, disc)
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    lean = S._vm(nt, 'NORMALIZE', S._vm(nt, 'ADD', geo.outputs['Normal'],
                                        S._vm(nt, 'SCALE', S._vm(nt, 'SUBTRACT', vo.outputs['Color'], (0.5, 0.5, 0.5)), scale=1.2)))
    bead = bsdf('ShaderNodeBsdfGlass', (1.0, 1.0, 1.0), Roughness=0.15, IOR=1.333, Normal=lean)
    film = mix(S._m(nt, 'MAXIMUM', veil, speck), bsdf('ShaderNodeBsdfTransparent'), mix(speck, bsdf('ShaderNodeBsdfTranslucent', vcol), bead))
    if not has_sheet:
        nt.links.new(film, out.inputs['Surface'])
        return m
    # ---- thrown water (thickness in millimetres)
    rip = nt.nodes.new('ShaderNodeTexNoise')
    rip.noise_dimensions = '4D'
    rip.inputs['Scale'].default_value, rip.inputs['Detail'].default_value = 200.0, 0.5
    nt.links.new(uv, rip.inputs['Vector'])
    nt.links.new(S._m(nt, 'MULTIPLY', tnow, 2.5), rip.inputs['W'])
    rise = S._m(nt, 'ADD', S._m(nt, 'MULTIPLY', _smooth(nt, h, 0.0, 0.08), 0.25),
                S._m(nt, 'MULTIPLY', S._m(nt, 'SUBTRACT', rip.outputs['Fac'], 0.5), S._m(nt, 'MULTIPLY', S._m(nt, 'MINIMUM', h, 1.0), 0.1)))
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 1.0, 1.0
    nt.links.new(S._m(nt, 'MULTIPLY', rise, 0.001), bump.inputs['Height'])
    load = S._m(nt, 'MULTIPLY', c, h)                           # millimetres of dirt on the way through
    # What muddy water carries is grains larger than the light's wave, and such grains turn light only a little:
    # nine tenths of it go on nearly straight (g = 0.9 and more; Mobley, Light and Water, 1994). So a muddy sheet
    # tints and blurs the view long before it hides it. The view is lost when the light has been turned many
    # times: at ten times the depth at which it is first turned (1 - g). Before, a millimetre of muddy water was
    # a wall.
    tau = S._m(nt, 'MULTIPLY', load, 2.5)                       # how often the light is turned on the way through
    clear = bsdf('ShaderNodeBsdfGlass', C._mix_color(nt, _smooth(nt, load, 0.0, 1.5), (1.0, 1.0, 1.0, 1.0), (*pale, 1.0)),
                 Roughness=S._m(nt, 'MULTIPLY', _smooth(nt, tau, 0.0, 3.0), 0.45), IOR=1.333, Normal=bump.outputs['Normal'])
    # the light that comes through muddy water is the dirt's colour, and the less of it the thicker the water
    mud = bsdf('ShaderNodeBsdfTranslucent', C._mix_color(nt, _smooth(nt, load, 0.1, 1.6), (*[0.15 + 0.85 * v for v in dirt_color], 1.0),
                                                         (*[0.45 * v for v in dirt_color], 1.0)), Normal=bump.outputs['Normal'])
    hidden = S._m(nt, 'SUBTRACT', 1.0, S._m(nt, 'POWER', 2.718, S._m(nt, 'MULTIPLY', tau, -0.1)))
    water = mix(hidden, clear, mud)
    nt.links.new(mix(_sheet_stands(nt, h, uv), film, water), out.inputs['Surface'])
    return m


def _under_material(name):
    """The skin's lower face: nothing where no thrown water lies, the water's underside where it does (so that a
    ray enters the water at the glass and leaves it through its upper face, as in a body of water)."""
    import bpy
    S = _kit('sim')
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = 'wet_h'
    g, tr, mx = nt.nodes.new('ShaderNodeBsdfGlass'), nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeMixShader')
    g.inputs['Roughness'].default_value, g.inputs['IOR'].default_value = 0.0, 1.333
    uv = nt.nodes.new('ShaderNodeAttribute')
    uv.attribute_name = 'wet_uv'
    nt.links.new(_sheet_stands(nt, a.outputs['Fac'], uv.outputs['Vector']), mx.inputs[0])     # the same places as its upper face
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(g.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    return m


def _skin_object(name, parent, d, shift, f0, fps, gap, k0, cell, dirt_color, small_rate, haze, collection):
    """The pane's skin as an object: a fine grid just outside the glass. Its upper face rises by the thickness of
    the thrown water, read frame by frame from a picture kept in the file; under the thrown water lies a lower
    face, so that the water is a closed body. Every point knows when each stroke of a blade passed it."""
    import bpy
    S = _kit('sim')
    sk, ch = d.skin, d.chart
    gx_n, gy_n = max(2, int(round(ch.W / cell))), max(2, int(round(ch.H / cell)))
    xs, ys = np.linspace(0.0, ch.W, gx_n + 1), np.linspace(0.0, ch.H, gy_n + 1)
    X, Y = np.meshgrid(xs, ys)
    X, Y = X.ravel(), Y.ravel()
    P, N = ch.at(X, Y)
    on = np.asarray(ch.on(X, Y), bool)
    snx, sny, sdx, sdy = int(sk['grid'][0]), int(sk['grid'][1]), float(sk['grid'][2]), float(sk['grid'][3])
    ci, cj = np.clip((X / sdx).astype(int), 0, snx - 1), np.clip((Y / sdy).astype(int), 0, sny - 1)
    idx = np.arange((gx_n + 1) * (gy_n + 1)).reshape(gy_n + 1, gx_n + 1)
    quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    quads = quads[on[quads].all(1)]
    top = _flip_if_inward(P, quads, N)
    tiles = sk.get('tiles')
    under = np.zeros((0, 4), int)
    if tiles is not None:                                       # the lower face lies only where thrown water ever is
        ever = np.pad(tiles[..., 0].max(0) > 0, 1)
        ever = (ever[1:-1, 1:-1] | ever[:-2, 1:-1] | ever[2:, 1:-1] | ever[1:-1, :-2] | ever[1:-1, 2:])[cj, ci]
        under = _flip_if_inward(P, quads[ever[quads].any(1)], -N)
    used = np.unique(under)
    back = np.zeros(len(P), int)
    back[used] = len(P) + np.arange(len(used))
    co = np.concatenate([P + N * gap, P[used] + N[used] * gap]) / k0
    faces = np.concatenate([top, back[under]]) if len(under) else top
    both = np.concatenate([np.arange(len(P)), used])
    me = bpy.data.meshes.new(name + '_skin')
    me.vertices.add(len(co))
    me.vertices.foreach_set('co', np.ascontiguousarray(co, np.float32).ravel())
    me.loops.add(4 * len(faces))
    me.loops.foreach_set('vertex_index', np.ascontiguousarray(faces, np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, 4 * len(faces), 4, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(faces), 4, np.int32))
    me.polygons.foreach_set('material_index', np.concatenate([np.zeros(len(top), np.int32), np.ones(len(under), np.int32)]))
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    me.update(calc_edges=True)
    _point_attr(me, 'wet_uv', 'FLOAT_VECTOR', np.stack([X, Y, np.zeros(len(X))], 1)[both])
    _point_attr(me, 'wet_top', 'FLOAT', (np.arange(len(co)) < len(P)).astype(np.float32))
    _point_attr(me, 'wet_band', 'FLOAT', sk['band'][cj, ci][both].astype(np.float32))
    passes = sk['passes']
    for q in range(len(passes)):                                # when each stroke passed here (never: long ago)
        _point_attr(me, 'wet_w%02d' % q, 'FLOAT', np.nan_to_num(passes[q][cj, ci][both] + shift, nan=-1e3))
    me.materials.append(_skin_material(name + '_film', dirt_color, small_rate, haze, tiles is not None))
    me.materials.append(_under_material(name + '_under'))
    ob = bpy.data.objects.new(name + '_skin', me)
    cols = [collection] if collection is not None else (list(parent.users_collection)[:1] or [bpy.context.scene.collection])
    cols[0].objects.link(ob)
    ob.parent = parent
    ob.visible_shadow = False

    ng, gi, go = S._gn(name + '_skin_nodes')
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    t = S._m(ng, 'SUBTRACT', tm.outputs['Seconds'], f0 / fps)
    last = coming = None
    for q in range(len(passes)):
        tq = _named(ng, 'wet_w%02d' % q)
        late = S._m(ng, 'GREATER_THAN', tq, t)
        v = S._m(ng, 'MULTIPLY_ADD', late, -1e6, tq)             # a pass that is still to come does not count
        last = v if last is None else S._m(ng, 'MAXIMUM', last, v)
        v = S._m(ng, 'MULTIPLY_ADD', S._m(ng, 'SUBTRACT', 1.0, late), 1e6, tq)
        coming = v if coming is None else S._m(ng, 'MINIMUM', coming, v)
    geom = gi.outputs[0]

    def store(geom, nm, value):
        n = ng.nodes.new('GeometryNodeStoreNamedAttribute')
        n.data_type, n.domain = 'FLOAT', 'POINT'
        n.inputs['Name'].default_value = nm
        ng.links.new(geom, n.inputs['Geometry'])
        if isinstance(value, (int, float)):
            n.inputs['Value'].default_value = value
        else:
            ng.links.new(value, n.inputs['Value'])
        return n.outputs['Geometry']
    geom = store(geom, 'wet_age', S._m(ng, 'SUBTRACT', t, last) if last is not None else 1000.0)
    geom = store(geom, 'wet_t', t)
    if tiles is not None:
        img, ncol, px, py = _atlas(name, tiles)
        nt_ = len(tiles)
        uvs = ng.nodes.new('ShaderNodeSeparateXYZ')
        ng.links.new(_named(ng, 'wet_uv', 'FLOAT_VECTOR'), uvs.inputs[0])
        fc = S._m(ng, 'MULTIPLY', S._m(ng, 'SUBTRACT', t, shift), fps)
        if 'starts' not in sk:                                  # one stretch of kept frames, from `first` on
            tau = S._m(ng, 'MINIMUM', S._m(ng, 'MAXIMUM', S._m(ng, 'SUBTRACT', fc, float(sk['first'][0])), 0.0), nt_ - 1.0)
            i0 = S._m(ng, 'FLOOR', tau)
            i1 = S._m(ng, 'MINIMUM', S._m(ng, 'ADD', i0, 1.0), nt_ - 1.0)
            f_i0 = S._m(ng, 'ADD', i0, float(sk['first'][0]))
        else:
            # several stretches lie one after another in the row of kept frames. The place of a frame in the row is
            # the number of kept frames up to it; after a stretch its last frame is held until the next throw (the
            # frame after it in the row belongs to that throw and must not be mixed in)
            rows = np.asarray(sk['starts'], float).tolist()
            tau = None
            for e, (s_e, n_e) in enumerate(rows):
                part = S._m(ng, 'MINIMUM', S._m(ng, 'MAXIMUM', S._m(ng, 'SUBTRACT', fc, s_e), 0.0), n_e - 1.0)
                tau = part if tau is None else S._m(ng, 'ADD', S._m(ng, 'ADD', tau, part), S._m(ng, 'GREATER_THAN', fc, s_e - 1e-3))
            i0 = S._m(ng, 'FLOOR', tau)
            f_i0, ends, o = S._m(ng, 'ADD', i0, rows[0][0]), None, 0.0
            for e, (s_e, n_e) in enumerate(rows):
                if e > 0:                                       # the frames left out before this stretch
                    f_i0 = S._m(ng, 'MULTIPLY_ADD', S._m(ng, 'GREATER_THAN', i0, o - 0.5), s_e - rows[e - 1][0] - rows[e - 1][1], f_i0)
                o += n_e
                end = S._m(ng, 'COMPARE', i0, o - 1.0, 0.25)
                ends = end if ends is None else S._m(ng, 'ADD', ends, end)
            i1 = S._m(ng, 'SUBTRACT', S._m(ng, 'ADD', i0, 1.0), ends)

        def tile(i):
            col = S._m(ng, 'FLOORED_MODULO', i, float(ncol))
            row = S._m(ng, 'FLOOR', S._m(ng, 'DIVIDE', S._m(ng, 'ADD', i, 0.25), float(ncol)))
            u = S._m(ng, 'DIVIDE', S._m(ng, 'ADD', S._m(ng, 'MULTIPLY_ADD', col, float(px), 1.0), S._m(ng, 'DIVIDE', uvs.outputs[0], sdx)), float(img.size[0]))
            v = S._m(ng, 'DIVIDE', S._m(ng, 'ADD', S._m(ng, 'MULTIPLY_ADD', row, float(py), 1.0), S._m(ng, 'DIVIDE', uvs.outputs[1], sdy)), float(img.size[1]))
            tex = ng.nodes.new('GeometryNodeImageTexture')
            tex.interpolation, tex.extension = 'Linear', 'EXTEND'
            tex.inputs['Image'].default_value = img
            ng.links.new(S._xyz(ng, u, v, 0.0), tex.inputs['Vector'])
            return tex.outputs['Color']
        a, b = tile(i0), tile(i1)
        part = S._m(ng, 'SUBTRACT', tau, i0)
        if last is not None:
            # between two kept frames a blade's passing is exact: a point it has passed since the earlier frame
            # shows the later one, a point it will pass before the later frame still shows the earlier one
            t_i0 = S._m(ng, 'ADD', S._m(ng, 'DIVIDE', f_i0, fps), shift)
            passed = S._m(ng, 'GREATER_THAN', last, t_i0)
            to_come = S._m(ng, 'LESS_THAN', coming, S._m(ng, 'ADD', t_i0, 1.0 / fps))
            part = S._m(ng, 'MAXIMUM', passed, S._m(ng, 'MULTIPLY', part, S._m(ng, 'SUBTRACT', 1.0, to_come)))
        now = S._vm(ng, 'ADD', a, S._vm(ng, 'SCALE', S._vm(ng, 'SUBTRACT', b, a), scale=part))
        hcd = ng.nodes.new('ShaderNodeSeparateXYZ')
        ng.links.new(now, hcd.inputs[0])
        wave = ng.nodes.new('ShaderNodeTexNoise')                # thrown water is not level: slow waves on it
        wave.noise_dimensions = '4D'
        wave.inputs['Scale'].default_value, wave.inputs['Detail'].default_value = 70.0, 1.0
        ng.links.new(_named(ng, 'wet_uv', 'FLOAT_VECTOR'), wave.inputs['Vector'])
        ng.links.new(S._m(ng, 'MULTIPLY', t, 2.0), wave.inputs['W'])
        hmm = S._m(ng, 'MULTIPLY', hcd.outputs[0], S._m(ng, 'MULTIPLY_ADD', wave.outputs['Fac'], 0.7, 0.65))
        up = S._m(ng, 'MULTIPLY', _named(ng, 'wet_top'), S._m(ng, 'MULTIPLY_ADD', hmm, 0.001 / k0, 2e-5 / k0))
        move = ng.nodes.new('GeometryNodeSetPosition')
        ng.links.new(geom, move.inputs['Geometry'])
        ng.links.new(S._vm(ng, 'SCALE', ng.nodes.new('GeometryNodeInputNormal').outputs[0], scale=up), move.inputs['Offset'])
        geom = store(store(store(move.outputs['Geometry'], 'wet_h', hmm), 'wet_c', hcd.outputs[1]), 'wet_d', hcd.outputs[2])
    else:
        geom = store(store(store(geom, 'wet_h', 0.0), 'wet_c', 0.0), 'wet_d', 0.0)
    ng.links.new(geom, go.inputs[0])
    ob.modifiers.new('WET_skin', 'NODES').node_group = ng
    return ob


def _tail_radii(u):
    """How far behind its head the water of a running drop reaches, in radii of the run (three quarters of the
    head's), for u from 0 to 1. On glass that water wets only partly a sliding drop's rear is a corner whose
    half angle closes from 90 to about 30 degrees as it runs faster, and beyond that it sheds small beads
    instead of growing longer (Podgorski, Flesselles and Limat, Phys. Rev. Lett. 87, 036102, 2001): a rear one
    to three head radii long. Tails of five to fourteen radii, as they once were, read as scratches."""
    return 1.3 + 2.7 * u


def _runs_object(name, parent, d, shift, f0, f1, fps, gap, k0, dirt_color, collection):
    """What running drops leave, as water: every run is one body that follows its head, as wide as the head was,
    narrowing as it drains and necking down to nothing where its time is up, so that it breaks where the
    simulation says, into the beads the simulation left there. A closed tube with a flat foot on the glass."""
    import bpy
    S = _kit('sim')
    s, ch = d.seg, d.chart
    t0p, t1p = s['t0'] + shift - 2e-5, s['t1'] + shift - 2e-5
    sel = np.nonzero((s['kind'] == TRACK) & (s['run'] > 0.5) & (t1p > -2.0 / fps) & (t0p < (f1 - f0 + 3) / fps))[0]
    if not len(sel):
        return None
    o = sel[np.lexsort((s['t0'][sel], s['drop'][sel]))]
    n = len(o)
    x, y, hx, hy, ln, drop, r0 = (s[k][o] for k in ('x0', 'y0', 'hx', 'hy', 'aux', 'drop', 'r0'))
    ta, td = t0p[o], t1p[o]
    fx, fy, rx, ry = x + hx * ln / 2, y + hy * ln / 2, x - hx * ln / 2, y - hy * ln / 2
    new = np.ones(n, bool)                                      # where a stretch does not follow the one before: a run begins
    new[1:] = (drop[1:] != drop[:-1]) | (drop[1:] < 0) | (np.hypot(rx[1:] - fx[:-1], ry[1:] - fy[:-1]) > 0.004 + 0.6 * ln[1:]) \
        | (ta[1:] - ta[:-1] > 0.6)
    # one cross-section where every stretch ends (where the head was then), and one more where a run begins
    at = np.arange(n) + np.cumsum(new)                          # the section of stretch i
    m = n + int(new.sum())
    first = np.zeros(m, bool)
    first[at[new] - 1] = True
    src = np.zeros(m, int)
    src[at] = np.arange(n)
    src[at[new] - 1] = np.nonzero(new)[0]
    cx, cy = np.where(first, rx[src], fx[src]), np.where(first, ry[src], fy[src])
    prev = np.where(first, np.arange(m), np.arange(m) - 1)
    t_b = np.where(first, ta[src] - 0.12, ta[src])              # when the head was here
    t_a = np.where(first, t_b, t_b[prev])                       # when it set out for here from the section before
    t_a = np.where(t_b - t_a > 0.5, t_b - 0.5, t_a)
    t_d = td[src].copy()
    inner = ~first & ~np.append(first[1:], True)
    sm = t_d.copy()
    sm[1:-1] = 0.25 * t_d[:-2] + 0.5 * t_d[1:-1] + 0.25 * t_d[2:]
    t_d = np.where(inner, np.minimum(t_d, sm), t_d)             # neighbours break at nearly the same time, none later than it must
    w = np.where(first, 0.0, r0[src])                           # a run ends in a point at its tail
    # A drop that runs draws its rear out to a corner and leaves no water one can see behind it: the film there is
    # too thin, and what the corner sheds are beads (see _tail_radii). A thread of water on glass that it does
    # not wet fully does not last: it necks and breaks into beads, the sooner the thinner it is, and air that
    # streams along the pane hastens it. So only a large head (from 2.4 mm across, more of them the larger) can
    # leave a rivulet, of those one in twenty does, and it is broken within half a second. These three numbers
    # are estimates, not measurements.
    key = s['key'][o]
    begins = np.nonzero(new)[0]
    large = np.clip((r0[begins] / 0.75 - 0.0012) / 0.0010, 0.0, 1.0)       # r0 of a stretch is 0.75 of its head's radius
    stay = (_u(key[begins], 775) < 0.05 * large)[np.cumsum(new) - 1]
    gap_t = np.append(ta[1:] - ta[:-1], 0.1)
    gap_t = np.where(np.append(new[1:], True), np.append(0.1, ta[1:] - ta[:-1]), gap_t)      # the last stretch: as the one before
    v_head = ln / np.clip(gap_t, 1.0 / 240.0, 0.25)
    tail_s = _tail_radii(_u(key, 776)) * r0 / np.maximum(v_head, 1e-3)
    torn = 0.2 + 0.4 * _u(key, 777)
    t_d = np.where(first, t_d, np.minimum(t_d, t_b + np.where(stay[src], torn[src], tail_s[src])))
    keep = np.where(stay[src], 0.4, 0.0)
    th = math.radians(min(d.stats.get('contact_deg', 60.0), 70.0)) * 0.75
    hgt = w * math.tan(th / 2)
    C0, N0 = ch.at(cx, cy)
    Tx, Ty = ch.tangents(cx, cy)
    across = (-hy[src])[:, None] * Tx + hx[src][:, None] * Ty
    ang = np.radians(np.array([180.0, 135.0, 90.0, 45.0, 0.0]))
    off = across[:, None, :] * (np.cos(ang)[None, :, None] * w[:, None, None]) + N0[:, None, :] * (np.sin(ang)[None, :, None] * hgt[:, None, None])
    cen = (C0 + N0 * gap) / k0
    q = len(ang)
    rep = lambda v: np.repeat(v, q, axis=0)
    link = np.nonzero(~first[1:])[0]                            # section k and k + 1 are one run
    k0s, k1s = link * q, (link + 1) * q
    faces = np.concatenate([np.stack([k0s + j, k0s + (j + 1) % q, k1s + (j + 1) % q, k1s + j], 1) for j in range(q)])
    # wound outward: tried on the first face that has a size
    full = cen[:, None, :] + off / k0
    big = np.nonzero(w[link] * w[link + 1] > 0)[0]
    if len(big):
        a = link[big[0]]
        pa, pb, pc = full[a, 0], full[a, 1], full[a + 1, 1]
        if float(np.cross(pb - pa, pc - pa) @ ((pa + pb) / 2 - cen[a])) < 0:
            faces = faces[:, ::-1]
    me = bpy.data.meshes.new(name + '_runs')
    me.vertices.add(m * q)
    me.vertices.foreach_set('co', np.ascontiguousarray(rep(cen), np.float32).ravel())
    me.loops.add(4 * len(faces))
    me.loops.foreach_set('vertex_index', np.ascontiguousarray(faces, np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, 4 * len(faces), 4, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(faces), 4, np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    me.update(calc_edges=True)
    for nm, kind, val in (('wet_off', 'FLOAT_VECTOR', (off / k0).reshape(-1, 3)), ('wet_p0', 'FLOAT_VECTOR', rep(cen[prev])),
                          ('wet_ta', 'FLOAT', rep(t_a)), ('wet_tb', 'FLOAT', rep(t_b)), ('wet_td', 'FLOAT', rep(t_d)),
                          ('wet_dirty', 'FLOAT', rep(s['dirty'][o][src])), ('wet_rough', 'FLOAT', rep(np.clip(0.35 * s['dirty'][o][src], 0.0, 0.35))),
                          ('wet_drop', 'INT', rep(drop[src])), ('wet_keep', 'FLOAT', rep(keep))):
        _point_attr(me, nm, kind, val)
    me.materials.append(_water_material(name + '_run_water', dirt_color, 'GEOMETRY'))
    ob = bpy.data.objects.new(name + '_runs', me)
    cols = [collection] if collection is not None else (list(parent.users_collection)[:1] or [bpy.context.scene.collection])
    cols[0].objects.link(ob)
    ob.parent = parent
    ob.visible_shadow = False
    ng, gi, go = S._gn(name + '_runs_nodes')
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    t = S._m(ng, 'SUBTRACT', tm.outputs['Seconds'], f0 / fps)
    a_, b_, d_ = _named(ng, 'wet_ta'), _named(ng, 'wet_tb'), _named(ng, 'wet_td')
    slide = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', t, a_), S._m(ng, 'MAXIMUM', S._m(ng, 'SUBTRACT', b_, a_), 1e-4), clamp=True)
    grow = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', t, a_), 0.05, clamp=True)
    die = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', d_, t), 0.1, clamp=True)
    age = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', t, b_), S._m(ng, 'MAXIMUM', S._m(ng, 'SUBTRACT', d_, b_), 1e-3), clamp=True)
    keep_ = _named(ng, 'wet_keep')
    size = S._m(ng, 'MULTIPLY', grow, S._m(ng, 'ADD', S._m(ng, 'MULTIPLY', keep_, die),
                                           S._m(ng, 'MULTIPLY', S._m(ng, 'SUBTRACT', 1.0, keep_), S._m(ng, 'SUBTRACT', 1.0, age))))
    pos = ng.nodes.new('GeometryNodeInputPosition')
    back = S._vm(ng, 'SCALE', S._vm(ng, 'SUBTRACT', _named(ng, 'wet_p0', 'FLOAT_VECTOR'), pos.outputs['Position']), scale=S._m(ng, 'SUBTRACT', 1.0, slide))
    move = ng.nodes.new('GeometryNodeSetPosition')
    ng.links.new(gi.outputs[0], move.inputs['Geometry'])
    ng.links.new(S._vm(ng, 'ADD', back, S._vm(ng, 'SCALE', _named(ng, 'wet_off', 'FLOAT_VECTOR'), scale=size)), move.inputs['Offset'])
    ng.links.new(move.outputs['Geometry'], go.inputs[0])
    ob.modifiers.new('WET_runs', 'NODES').node_group = ng
    return ob


def _sides(events, d, clock0, ts, Mg, Mc, frames, perspective, k0):
    """Write into every event that has a place its `side` as the camera sees it: -1 at the left edge of the
    picture, +1 at the right one."""
    rows = [e for e in events if 'u' in e or 'blade' in e]
    if not rows:
        return
    ch = d.chart
    uv = np.array([(e['u'], e['v']) if 'u' in e else (0.5 * (e['blade'][0][0] + e['blade'][1][0]), 0.5 * (e['blade'][0][1] + e['blade'][1][1]))
                   for e in rows])
    P, _n = ch.at(np.clip(uv[:, 0], 0, 1) * ch.W, np.clip(uv[:, 1], 0, 1) * ch.H)
    t = np.array([e['t'] for e in rows]) - clock0
    hi = np.minimum(np.searchsorted(ts, t), len(ts) - 1)
    lo = np.maximum(hi - 1, 0)
    alpha = np.clip((t - ts[lo]) / np.maximum(ts[hi] - ts[lo], 1e-9), 0.0, 1.0)
    # Like world_to_camera_view, ignore camera object scale. view_frame carries the
    # actual aspect, sensor fit, shift and focal length at this sample.
    Mc = Mc.copy()
    Mc[:, :3, :3] /= np.linalg.norm(Mc[:, :3, :3], axis=1, keepdims=True)
    camera_from_pane = np.linalg.inv(Mc) @ Mg
    bounds = np.array(frames)
    x = bounds[:, :, 0]
    if perspective:
        x = x / -bounds[:, :, 2]
    left, right = x.min(1), x.max(1)

    def project(i):
        c = np.einsum('kij,kj->ki', camera_from_pane[i, :3, :3], P / k0) + camera_from_pane[i, :3, 3]
        u = c[:, 0] / np.maximum(-c[:, 2], 1e-6) if perspective else c[:, 0]
        return 2 * (u - left[i]) / (right[i] - left[i]) - 1

    side = np.clip((1 - alpha) * project(lo) + alpha * project(hi), -1.0, 1.0)
    for e, v in zip(rows, side):
        e['side'] = round(float(v), 3)


def pane(name, glass, rain_mm_h=8.0, seed=0, camera=None, sweeps=(), splashes=(), wind=(0.0, 0.0, 0.0), speed=None,
         outside=None, uv=None, frames=None, frames_before=None, drops=None, skip=None, table=None, gap=1e-4,
         detail=1.0, dirt_color=(0.30, 0.22, 0.14), collection=None, amount=1.0, runs=True, skin=True, skin_mm=4.0,
         realize='auto', **sim):
    """Rain on a pane that the camera looks through: a window, a visor, a lens port, a skylight, a greenhouse
    roof. Every drop is a small lens of water on the outer face (it shows the world behind it upside down, bright
    sky at its lower edge); the drops arrive as the rain rate and the pane's own speed and slope say, sit, grow,
    let go and run, leave trails, are swept and are covered by thrown water, and all of it is in the file as
    points that Geometry Nodes show by Scene Time: no cache, no Python on the farm.

    glass      the pane: a mesh object (flat or curved, any outline). Its own motion over the shot is read from the
               file as it is NOW, so call this after the pane has its keys. Give it glass() if it is one sheet
               of faces. One thing of it is changed: it gets the mark `c2v_clear = 1`, by which a pass that
               tells the things of a picture apart looks through it as the view does. A pane that is the
               shot's subject: set glass["c2v_clear"] = 0 (before or after) and the mark stays as you set it
    camera     the camera that looks through it: tells which face is wet (the far one) and gives `side` in the
               table as the picture has it. Without it the face the normals point from is wet; outside=-1 turns it
    rain_mm_h  2 light, 8 steady, 25 heavy, 60 a cloudburst
    wind       the air's world velocity, (3,) or an array (N, 3) with wind_rate=values per second
    speed      a world velocity added to the pane's own: for a pane that stands in the file while the world moves
               past it (the usual way to film from inside something that moves): speed=(0, 25, 0) is 25 m/s along +Y
    sweeps     what wipes: dict(arm=object, a=(x, y, z), b=(x, y, z)), the two ends of the blade in the arm's own
               space, the arm keyed (or parented, or constrained) in the file; or dict(pivot=(u, v), reach=(near,
               far), angle=function of seconds or array, rate=...) without an object; or dict(t=, a=, b=) in
               chart metres (sweep_arc). `width` (0.008): how wide the blade lies on the glass
    splashes   dict(t= seconds from the first frame (or frame=), at=(u, v), size= metres, strength=, dirt=)
    uv         True or the name of a UV map: lay the pane out by it instead of square on (a pane that curves far
               round); u must run to the right and v up as the camera sees it
    skip       filter drops out of the picture: ids from the table, or a function of a `drop` event that returns
               True. The drop, its trail and what it threw are gone from the picture and the table; nothing else
               changes (Drops.without). `never=` instead lets the simulation run without the drop (see simulate())
    drops      show a simulation made before instead of making one: a Drops object, or the folder where
               save() kept it (`out/data`): then every shot of the scene shows the same water, on the scene's clock
    frames, frames_before   the frames to cover (default: the scene's range) and the frames of the shots before
               this one (default: from build.py's --shot and the contract; 0 elsewhere): the table's `t` counts
               from the first frame of the first shot
    table      folder for the table `wet_<name>.jsonl`, in a shot's build `wet_<name>_<shot>.jsonl` (default:
               out/wet where ./out exists, for a simulation made here: a build writes nothing into out/data,
               which is the simulation program's; a simulation given with drops= is written only where a
               folder is named; False: none)
    gap        how far the water's foot is held off the face (0.1 mm): keep panes within a few hundred metres of
               the world's origin, further out single precision cannot tell the two apart
    detail     2 doubles the corners of the drop shapes, for a pane that fills the frame at 4K from 20 cm
    realize    'auto': on a pane that moves (it, or what it hangs on, has keys) the drops are one mesh in the
               pane's own space, blurred by the pane's motion alone, with half the corners; on a pane that
               stands they are instances. Thousands of instances that each move with a fast pane are what makes
               a frame with motion blur slow. True, False: say it yourself
    amount     1: as the other arguments say. Less: that share of the rain and of the thrown water. 0: a dry pane:
               nothing is made, the table is empty, no file is written (see also dry()). With drops= the water
               is as it was saved for any amount above 0, and 0 shows none of it; the saved data is not touched
    runs       True: what a running drop leaves is one body of water that follows it (the object NAME_runs);
               False: stretches of ridge among the points, as before
    skin       True: where a blade sweeps or water is thrown, the pane has a skin (the object NAME_skin, a grid of
               skin_mm millimetres): thrown water as one sheet with thickness and dirt, the film a blade leaves,
               the film of dirt, and the drops too small for a lens of their own as specks. False: none of these
    more       surface ('untreated', 'filmed', 'repellent'), fan, contact_deg, slide_mm, warm, trail, residue,
               film, min_mm, max_drops, gain, rate, sheet_mm ...: see simulate()

    Returns dict(object, drops, table, file, stats, skin, runs). `table` lists every drop that lands on the pane
    during the simulation, at the moment it lands: {t, kind 'drop', id, u, v, side, size (mm in the air), r_mm
    (on the glass), strength}, `wipe` {t, until, cleared, ml, blade, side, strength} and `splash`; the points
    carry the same ids (`wet_drop`). A frame shows what is on the pane at its own moment: a drop that lands and
    is swept between two frames is in the table (it was heard) and in no picture; one that lands where the
    camera does not look is in the table too. A pane must not be scaled unevenly (apply the scale).
    Needs 4 or more transmission bounces (Cycles has 12 by default). Cost (measured): see cards/wet.md."""
    import bpy
    t_begin = time.time()
    amount = float(amount) * (1.0 - _DRY[0])
    sc = bpy.context.scene
    glass_ob = _obj(glass)
    if 'c2v_clear' not in glass_ob:                             # the view looks through this pane; so does whoever
        glass_ob['c2v_clear'] = 1                               # tells the things behind it apart. A scene's own 0 stays
    if amount <= 0.0:                                           # a dry pane, also where the water is given (drops=): a dry
        _say('pane ' + name, t_begin, dry=True)                 # variant of a take reads the take's kept rain and shows none
        return dict(object=None, drops=None, table=[], file=None, stats={}, skin=None, runs=None)
    camera = _obj(camera) if camera is not None else None
    fps = sc.render.fps / sc.render.fps_base
    f0, f1 = (sc.frame_start, sc.frame_end) if frames is None else (int(frames[0]), int(frames[1]))
    sid, before = _shot(strict=frames_before is None)
    B = before if frames_before is None else int(frames_before)
    clock0, seconds = (B + f0 - 1) / fps, (f1 - f0 + 1) / fps
    arms = [_obj(s['arm']) for s in sweeps if 'arm' in s]
    movers = list(dict.fromkeys(o for o in [glass_ob, camera] + arms if o is not None))
    moving = any(_moves(o) for o in movers) or (camera is not None and camera.data.animation_data is not None)
    cur = sc.frame_current
    sc.frame_set(f0)
    M0 = np.array(glass_ob.matrix_world)
    k0 = float(abs(np.linalg.det(M0[:3, :3])) ** (1.0 / 3.0)) or 1.0
    # ---- where everything is over the shot (half frames where a blade sweeps: it is fast)
    fr = np.arange(f0, f1 + 1 + 1e-6, 0.5 if arms else 1.0) if moving else np.array([float(f0)])
    if drops is not None and camera is None:                    # water that is given, and no picture to place it in:
        fr = np.array([float(f0)])                              # nothing over the shot is asked of the scene
    mats = dict((o.name, []) for o in movers)
    views = []
    held = _hush(movers) if moving and len(fr) > 1 else []     # only the pane, the camera and the arms are worked out
    try:
        for f in fr:
            if moving:
                sc.frame_set(int(math.floor(f)), subframe=float(f - math.floor(f)))
            if camera is not None:
                views.append(np.array(camera.data.view_frame(scene=sc)))
            for o in movers:
                mats[o.name].append(np.array(o.matrix_world))
    finally:
        _unhush(held)
    ts = (fr - f0) / fps
    Mg = np.array(mats[glass_ob.name])
    sc.frame_set(f0)
    # far from the world's origin single precision cannot hold a tenth of a millimetre: the water's foot is held
    # further off the glass there, and a line says so
    out_m = float(np.abs(Mg[:, :3, 3]).max())
    step = float(np.spacing(np.float32(out_m)))
    if 3.0 * step > gap:
        _warn('WET pane %s: the pane is up to %.0f m from the world\'s origin, where positions step by %.2f mm: the water is held %.2f mm '
              'off the glass instead of %.2f mm. Keep the pane near the origin (speed= for a pane that stands while the world moves)'
              % (name, out_m, step * 1e3, 3e3 * step, gap * 1e3))
        gap = 3.0 * step
    axes = Mg[:, :3, :3] / k0
    if not np.allclose(axes.transpose(0, 2, 1) @ axes, np.eye(3), atol=1e-5):
        sc.frame_set(cur)
        raise ValueError('wet: apply non-uniform pane scale and keep scale constant through the shot')
    if drops is not None:
        d = load(drops, name) if isinstance(drops, (str, os.PathLike)) else drops
        if d.t0 > clock0 + 1e-7 or d.t0 + d.stats['length'] < clock0 + seconds - 1e-7:
            sc.frame_set(cur)
            raise ValueError('wet: saved simulation does not cover this shot on the scene clock')
        if skip is not None:
            d = d.without(skip)
        events = d.table(pane=name)
    else:
        tri_p, tri_n, tri_uv = _triangles(glass_ob, uv)
        if outside is None:
            outside = 1.0
            if camera is not None:                              # the camera is on the dry side
                c = np.linalg.inv(M0) @ np.append(np.array(camera.matrix_world.translation), 1.0)
                outside = -1.0 if float((c[:3] - tri_p.reshape(-1, 3).mean(0)) @ tri_n.reshape(-1, 3).mean(0)) > 0 else 1.0
        chart = chart_mesh(tri_p * k0, tri_n, tri_uv, up=np.linalg.inv(M0[:3, :3]) @ np.array([0.0, 0.0, 1.0]), outside=outside,
                           res=int(160 * max(detail, 1.0)))

        def to_chart(arm, p):
            Ma = np.array(mats[arm.name])
            w = Ma[:, :3, :3] @ np.asarray(p, float) + Ma[:, :3, 3]
            Gi = np.linalg.inv(Mg)
            return chart.xy((np.einsum('kij,kj->ki', Gi[:, :3, :3], w) + Gi[:, :3, 3]) * k0)
        sw = []
        for s in sweeps:
            if 'arm' in s:
                sw.append(dict(t=ts, a=to_chart(_obj(s['arm']), s['a']), b=to_chart(_obj(s['arm']), s['b']), width=s.get('width', 0.008)))
            elif 'pivot' in s:
                sw.append(dict(sweep_arc((s['pivot'][0] * chart.W, s['pivot'][1] * chart.H), s['reach'], s['angle'], rate=s.get('rate'),
                                         seconds=seconds + 1.0 / fps), width=s.get('width', 0.008)))
            else:
                sw.append(s)
        sp = [dict(s, t=(s['frame'] - f0) / fps) if 'frame' in s else s for s in splashes]
        sp = [dict(s, strength=float(s.get('strength', 1.0)) * amount) for s in sp]
        d = simulate(chart, seconds, rain_mm_h=rain_mm_h * amount, seed=seed, fps=fps, motion=dict(t=ts, M=Mg) if len(ts) > 1 else Mg[0],
                     speed=speed, wind=wind, sweeps=sw, splashes=sp, **sim)
        d.t0 = clock0
        # a shot that makes its own water while the scene's events name another for this pane shows drops that
        # nobody hears: refused
        named = _heads('out/data', name) if os.path.isdir('out/data') else []
        if named and (len(named) != 1 or named[0].get('digest') != d.digest()):
            sc.frame_set(cur)
            raise ValueError("wet: out/data/events.jsonl names the water of the pane %s, and this shot made other water for itself: "
                             "show the named one with wet.pane(%r, ..., drops='out/data')" % (name, name))
        if skip is not None:                                    # a filter on the picture: nothing else changes
            d = d.without(skip)
        events = d.table(pane=name)
    if camera is not None:
        _sides(events, d, clock0, ts, Mg, np.array(mats[camera.name]), views, camera.data.type != 'ORTHO', k0)
    path = None
    folder = ('out/wet' if os.path.isdir('out') else None) if table is None else (table or None)
    if folder and (drops is None or table):
        path = save_table(folder, name if sid is None else '%s_%s' % (name, sid), events)
    one = _moves(glass_ob) if realize == 'auto' else bool(realize)
    ob = _drops_object(name, glass_ob, d, d.t0 - clock0, f0, f1, fps, gap, k0, detail, dirt_color, collection, runs=runs, realize=one)
    st = d.stats
    sk_ob = rn_ob = None
    if runs:
        rn_ob = _runs_object(name, glass_ob, d, d.t0 - clock0, f0, f1, fps, gap, k0, dirt_color, collection)
    if skin and d.skin is not None:
        # the drops too small to simulate, a third of a millimetre and more: so many a square metre a second
        R, dm = st.get('rain_mm_h', 0.0), st.get('min_mm', 0.6)
        per_s = st.get('arrivals', 0) / max(d.chart.area * st.get('length', 1.0), 1e-9)
        small = per_s * max(0.0, rain_density(R, 0.3) / max(rain_density(R, dm), 1e-9) - 1.0) if R > 0 else 0.0
        sk_ob = _skin_object(name, glass_ob, d, d.t0 - clock0, f0, fps, 0.6 * gap, k0, skin_mm / 1000.0 / max(detail, 0.25), dirt_color,
                             small, st.get('film', 1.0) if R > 0 else 0.0, collection)
    for o, what in ((ob, 'drops'), (sk_ob, 'skin'), (rn_ob, 'runs')):
        if o is not None:
            o['wet_layer'] = what                               # for whoever has to tell water from the things behind it
    if sk_ob is not None:
        _see_through(sc, 'skin ' + name, 2)                     # its upper and its lower face
    sc.frame_set(cur)
    _say('pane ' + name, t_begin, drops=st.get('arrivals'), on_it_before=st.get('before'), points=len(ob.data.vertices),
         most_at_once=st.get('live_max'), smallest_mm=st.get('min_mm'), wipes=st.get('wipes'), splashes=st.get('splashes'),
         area_m2=round(d.chart.area, 3), table=path)
    return dict(object=ob, drops=d, table=events, file=path, stats=st, skin=sk_ob, runs=rn_ob)


# ------------------------------------------------------------------ wet surfaces
# How a material takes water. dark, sat: what its colour is multiplied by and how much more saturated it is when its
# pores are full; pores: the wetness at which they are full and water begins to stand on it (0: it has none, the
# water lies on it from the first drop); film: how much of a clear coat standing water gives it; beads: how much
# the water pulls together into beads on it instead of lying as a sheet; rough: its roughness when damp, as a share
# of dry.
_WET_KINDS = {
    'asphalt': dict(dark=0.42, sat=1.10, pores=0.50, film=1.0, beads=0.0, rough=0.75),
    'concrete': dict(dark=0.55, sat=1.12, pores=0.60, film=0.9, beads=0.0, rough=0.80),
    'stone': dict(dark=0.60, sat=1.20, pores=0.35, film=1.0, beads=0.0, rough=0.60),
    'brick': dict(dark=0.55, sat=1.20, pores=0.75, film=0.6, beads=0.0, rough=0.85),
    'soil': dict(dark=0.40, sat=1.15, pores=0.55, film=1.0, beads=0.0, rough=0.70),
    'wood': dict(dark=0.50, sat=1.25, pores=0.70, film=0.6, beads=0.0, rough=0.70),
    'bark': dict(dark=0.45, sat=1.15, pores=0.85, film=0.35, beads=0.0, rough=0.80),
    'cloth': dict(dark=0.50, sat=1.10, pores=0.95, film=0.25, beads=0.0, rough=0.92),
    'leaf': dict(dark=0.90, sat=1.10, pores=0.0, film=1.0, beads=0.75, rough=0.9),
    'metal': dict(dark=0.97, sat=1.00, pores=0.0, film=1.0, beads=0.45, rough=1.0),
    'paint': dict(dark=0.95, sat=1.05, pores=0.0, film=1.0, beads=0.80, rough=1.0),
    'plastic': dict(dark=0.95, sat=1.03, pores=0.0, film=1.0, beads=0.70, rough=1.0),
    'glass': dict(dark=1.00, sat=1.00, pores=0.0, film=1.0, beads=0.60, rough=1.0),
}
_WET_WORDS = (('asphalt', ('asphalt', 'tarmac', 'road', 'bitumen')), ('brick', ('brick',)), ('bark', ('bark', 'trunk')),
              ('concrete', ('concrete', 'cement', 'plaster', 'pavement', 'paving', 'kerb')),
              ('stone', ('stone', 'rock', 'cobble', 'granite', 'marble', 'slate', 'tile')),
              ('soil', ('soil', 'mud', 'dirt', 'ground', 'earth', 'gravel', 'sand', 'shoulder')),
              ('paint', ('paint', 'lacquer', 'enamel')), ('wood', ('wood', 'plank', 'timber', 'ply', 'board')),
              ('cloth', ('cloth', 'fabric', 'denim', 'canvas', 'cotton', 'wool', 'textile', 'tarp', 'felt')),
              ('leaf', ('leaf', 'leaves', 'foliage', 'grass', 'moss', 'plant', 'verge')), ('glass', ('glass',)),
              ('plastic', ('plastic', 'rubber', 'vinyl')),
              ('metal', ('metal', 'steel', 'iron', 'alu', 'chrome', 'copper', 'brass', 'rust', 'zinc')))


def _guess_kind(mat, hint=''):
    """What a material is made of, from what its place on the ground is called (hint), its name and the names of
    its pictures; metal if it is metallic; else stone."""
    # a paving says what it was made as, whatever its material is called (kit/paving.py: mat['paving'], a JSON text)
    if isinstance(mat.get('paving'), str):
        try:
            made = str(json.loads(mat['paving']).get('kind', ''))
        except (ValueError, AttributeError):
            made = ''
        for k in ('asphalt', 'concrete'):
            if made.startswith(k):
                return k
    words = [str(hint).lower(), mat.name.lower()]
    p = None
    if mat.use_nodes and mat.node_tree is not None:
        for n in mat.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image is not None:
                words.append(n.image.name.lower())
            if n.type == 'BSDF_PRINCIPLED':
                p = n
    text = ' '.join(words)
    for kind, keys in _WET_WORDS:
        if any(k in text for k in keys):
            return kind
    if p is not None and not p.inputs['Metallic'].is_linked and p.inputs['Metallic'].default_value > 0.5:
        return 'metal'
    return 'stone'


def _smooth(nt, v, lo, hi):
    """0 below lo, 1 above hi, a soft step between."""
    n = nt.nodes.new('ShaderNodeMapRange')
    n.interpolation_type = 'SMOOTHSTEP'
    n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = lo, max(hi, lo + 1e-4)
    if isinstance(v, (int, float)):
        n.inputs['Value'].default_value = v
    else:
        nt.links.new(v, n.inputs['Value'])
    return n.outputs['Result']


def _puddle_term(nt, pud, world_pos):
    """What standing water does to a point of the ground: (soak, fringe, under). soak: how far the water nearby
    has drawn into it, 1 under the water and at its edge, less with every millimetre the ground rises above the
    water and with every step away; fringe: 1 where the ground is within two millimetres above the water, where
    the water stands in its grain and shines; under: 1 where the water's own surface is the mirror."""
    C = _kit('craft')
    X0, Y0, cell = pud['grid']
    ny, nx = pud['level'].shape
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(world_pos, sep.inputs[0])
    uv = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(C._math(nt, 'DIVIDE', C._math(nt, 'SUBTRACT', sep.outputs[0], X0 - cell / 2), nx * cell), uv.inputs[0])
    nt.links.new(C._math(nt, 'DIVIDE', C._math(nt, 'SUBTRACT', sep.outputs[1], Y0 - cell / 2), ny * cell), uv.inputs[1])
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image, tex.interpolation, tex.extension = pud['image'], 'Linear', 'EXTEND'
    nt.links.new(uv.outputs[0], tex.inputs['Vector'])
    rgb = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tex.outputs['Color'], rgb.inputs[0])
    above = C._math(nt, 'SUBTRACT', sep.outputs[2], C._math(nt, 'ADD', rgb.outputs[0], pud['z_ref']))    # metres above the water
    near = C._math(nt, 'SUBTRACT', 1.0, C._math(nt, 'DIVIDE', above, pud['margin_height']), clamp=True)
    close = _smooth(nt, rgb.outputs[1], 0.0, 0.6)
    soak = C._math(nt, 'MULTIPLY', _smooth(nt, near, 0.0, 1.0), close)
    fringe = C._math(nt, 'MULTIPLY', C._math(nt, 'SUBTRACT', 1.0, _smooth(nt, above, 0.0, 0.002)), _smooth(nt, rgb.outputs[1], 0.85, 1.0))
    shore = max(float(pud.get('shore', 0.002)), 1e-4)
    return soak, fringe, _smooth(nt, rgb.outputs[2], 0.1 * shore, 0.9 * shore)


def _wet_material(mat, kind, amount, uneven, cavity, low, low_height, ground_z, traffic, pud, seed, scale, sheen=1.0):
    C = _kit('craft')
    p = C.principled(mat)
    nt = mat.node_tree
    K = _WET_KINDS[kind]

    def m(op, a, b=None, clamp=False):
        return C._math(nt, op, a, b, clamp)
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    pos, nrm = nt.nodes.new('ShaderNodeSeparateXYZ'), nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Position'], pos.inputs[0])
    nt.links.new(geo.outputs['Normal'], nrm.inputs[0])
    up = m('MAXIMUM', nrm.outputs[2], 0.0)
    # ---- how wet, point by point: never the same everywhere
    big, mid = C._noise(nt, 0.35 / scale, 3.0, seed + 11, rough=0.5), C._noise(nt, 3.1 / scale, 4.0, seed + 12, rough=0.6)
    w = m('ADD', amount, m('MULTIPLY', m('SUBTRACT', big.outputs['Fac'], 0.5), 1.6 * uneven))
    w = m('ADD', w, m('MULTIPLY', m('SUBTRACT', mid.outputs['Fac'], 0.5), 0.8 * uneven))
    height = None
    if p.inputs['Normal'].is_linked and p.inputs['Normal'].links[0].from_node.type == 'BUMP':
        bump = p.inputs['Normal'].links[0].from_node
        if bump.inputs['Height'].is_linked:
            height = bump.inputs['Height'].links[0].from_socket
    # a paving that says where its pits are, where water is held and what is sealed (reroute nodes PAVE_OUT_*)
    hook = dict((h, nt.nodes['PAVE_OUT_' + h].outputs[0]) for h in ('cavity', 'hold', 'seal', 'porous') if 'PAVE_OUT_' + h in nt.nodes)
    pits = hook.get('cavity')
    if pits is not None and cavity:                             # water stays longest in the pits between the stones
        w = m('ADD', w, m('MULTIPLY', m('SUBTRACT', pits, 0.5), 0.6 * cavity))
    elif height is not None and cavity:                         # water stays longest in the low places of its own relief
        w = m('ADD', w, m('MULTIPLY', m('SUBTRACT', 0.5, height), 1.2 * cavity))
    if 'hold' in hook:                                          # wheel tracks, sunk patches, where silt shows that water stood
        w = m('ADD', w, m('MULTIPLY', hook['hold'], 0.35))
    w = m('MULTIPLY', w, m('SUBTRACT', 1.0, m('MULTIPLY', m('SUBTRACT', 1.0, up), 0.35)))      # an upright face sheds it
    w = m('MULTIPLY', w, m('ADD', m('MULTIPLY', nrm.outputs[2], 4.0), 1.2, clamp=True))        # the underside stays dry
    if low:                                                     # near the ground everything is wetter: splash
        w = m('ADD', w, m('MULTIPLY', m('SUBTRACT', 1.0, m('DIVIDE', m('SUBTRACT', pos.outputs[2], ground_z), max(low_height, 1e-3)),
                                        clamp=True), low))
    for band in traffic:                                        # where things roll and walk: wetter and smoother, or drier
        (ax, ay), (bx, by) = band['a'], band['b']
        ln = math.hypot(bx - ax, by - ay) or 1.0
        dx, dy = (bx - ax) / ln, (by - ay) / ln
        dist = m('ABSOLUTE', m('SUBTRACT', m('MULTIPLY', m('SUBTRACT', pos.outputs[0], ax), dy), m('MULTIPLY', m('SUBTRACT', pos.outputs[1], ay), dx)))
        near = m('SUBTRACT', 1.0, m('DIVIDE', dist, band.get('width', 0.4)), clamp=True)
        w = m('ADD', w, m('MULTIPLY', m('MULTIPLY', near, near), band.get('amount', 0.3)))
    w = m('MAXIMUM', m('MINIMUM', w, 1.0), 0.0)
    under = fringe = None
    if pud is not None:
        # beside standing water the ground has drunk all it can, which makes it dark, not shining: it shines only
        # in the fringe where the water stands in its grain
        soak, fringe, under = _puddle_term(nt, pud, geo.outputs['Position'])
        w = m('MAXIMUM', w, m('MULTIPLY', soak, K['pores'] if K['pores'] > 0 else 0.3))
    # ---- what the water does to this material
    if K['pores'] > 0:                                          # porous: it drinks first, and darkens as it drinks
        full = _smooth(nt, w, 0.0, K['pores'])
        film = m('MULTIPLY', _smooth(nt, w, K['pores'], min(1.0, K['pores'] + 0.3)), K['film'])
        if pits is not None:
            # the broken mirror of wet paving: the water stands in the pits between the stones and is a mirror
            # there, the heads of the stones stand out of it dark and dull, until the whole texture is flooded
            fill = _smooth(nt, w, max(0.0, K['pores'] - 0.15), 1.0)                  # how high the water stands in the texture
            stand = m('ADD', m('DIVIDE', m('SUBTRACT', pits, m('SUBTRACT', 1.0, fill)), 0.12), 0.5, clamp=True)
            stand = m('MULTIPLY', stand, _smooth(nt, fill, 0.0, 0.15))
            film = m('MULTIPLY', m('MAXIMUM', stand, _smooth(nt, w, 0.92, 1.0)), K['film'])
        if 'seal' in hook:                                      # tar and paint do not drink: they shine at once and darken little
            film = m('MAXIMUM', film, m('MULTIPLY', m('MULTIPLY', hook['seal'], _smooth(nt, w, 0.15, 0.45)), K['film']))
            full = m('MULTIPLY', full, m('SUBTRACT', 1.0, m('MULTIPLY', hook['seal'], 0.7)))
        if 'porous' in hook:                                    # how much this stuff darkens when it is wet
            full = m('MULTIPLY', full, m('ADD', 0.4, m('MULTIPLY', hook['porous'], 0.6)))
        relief = shade = None
        glaze = None
        if sheen > 0:
            # Between damp and mirror: when the pores are nearly full the water's face lies in the grain. It mirrors
            # as water does, little head-on and much at a grazing angle, but it is as uneven as the grain it lies in:
            # sky and trees are smeared in it. It smooths as the water rises over the grain (the film above).
            glaze = m('MULTIPLY', _smooth(nt, w, 0.7 * K['pores'], min(1.0, K['pores'] + 0.05)), K['film'] * min(sheen, 1.0))
            if 'seal' in hook:                                  # what does not drink carries it first
                glaze = m('MAXIMUM', glaze, m('MULTIPLY', m('MULTIPLY', hook['seal'], _smooth(nt, w, 0.1, 0.3)), min(sheen, 1.0)))
    else:                                                       # hard: the water lies on it, in beads, runs and sheets
        full = _smooth(nt, w, 0.0, 0.3)
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.feature = 'F1'
        vor.inputs['Scale'].default_value = 140.0 / scale
        tc = nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
        col = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(vor.outputs['Color'], col.inputs[0])
        rad = m('MULTIPLY', m('ADD', 0.12, m('MULTIPLY', col.outputs[0], 0.30)), m('ADD', 0.5, w))
        q = m('DIVIDE', vor.outputs['Distance'], rad)
        bead = m('MULTIPLY', m('SUBTRACT', 1.0, m('MULTIPLY', m('SUBTRACT', q, 0.75), 4.0), clamp=True),
                 m('GREATER_THAN', m('ADD', m('MULTIPLY', w, 1.4), 0.1), col.outputs[1]))            # more beads where it is wetter
        dome = m('SQRT', m('SUBTRACT', 1.0, m('MULTIPLY', q, q), clamp=True))
        run_map = nt.nodes.new('ShaderNodeMapping')
        run_map.inputs['Scale'].default_value = (30.0 / scale, 30.0 / scale, 0.5 / scale)             # stretched along Z: runs
        nt.links.new(geo.outputs['Position'], run_map.inputs['Vector'])
        runs = C._noise(nt, 1.0, 3.0, seed + 14, coords=run_map.outputs['Vector'])
        run = m('MULTIPLY', m('MULTIPLY', m('SUBTRACT', m('ADD', runs.outputs['Fac'], m('MULTIPLY', w, 0.35)), 0.72, clamp=True), 7.0, clamp=True),
                m('SUBTRACT', 1.0, up, clamp=True))
        patch = C._noise(nt, 6.0 / scale, 3.0, seed + 15, rough=0.5)
        # where water pulls together into beads it lies as a sheet only when there is much of it
        sheet = m('MULTIPLY', m('SUBTRACT', m('ADD', patch.outputs['Fac'], m('MULTIPLY', w, 1.1)), 1.15 + 0.35 * K['beads'], clamp=True), 6.0, clamp=True)
        some = m('MULTIPLY', w, 20.0, clamp=True)
        lying = m('MAXIMUM', m('MULTIPLY', bead, K['beads']), m('MAXIMUM', sheet, run))
        film = m('MULTIPLY', m('MULTIPLY', lying, some), K['film'])
        glaze = None
        relief = m('ADD', m('MULTIPLY', m('MULTIPLY', bead, dome), 0.0012 * K['beads'] * scale),
                   m('ADD', m('MULTIPLY', sheet, 0.0004), m('MULTIPLY', run, 0.0005)))
        # a bead is a lens: what is under it is seen dark at its edge and gathered light in its middle; a mirror
        # alone does not show it under a sky that is the same all over. The edge of a sheet is dark the same way
        alone = m('MULTIPLY', m('MULTIPLY', bead, m('SUBTRACT', 1.0, sheet)), m('MULTIPLY', some, K['beads']))
        rim = m('MULTIPLY', alone, _smooth(nt, q, 0.5, 0.95))
        lens = m('MULTIPLY', alone, m('SUBTRACT', 1.0, q, clamp=True))
        brink = m('MULTIPLY', m('SUBTRACT', 1.0, m('ABSOLUTE', m('SUBTRACT', m('MULTIPLY', sheet, 2.0), 1.0))), some)
        shade = m('SUBTRACT', m('ADD', 1.0, m('MULTIPLY', lens, 0.35)), m('ADD', m('MULTIPLY', rim, 0.45), m('MULTIPLY', brink, 0.2)))
    if hook:
        # A paving lies: a face of it that slopes is a step of its relief (the edge of a patch, the wall of a hole,
        # the side of a sett). Water neither stands on such a face nor lies in its grain. A step that the mesh
        # draws one cell wide would else mirror the sky above it: a white line where a wet edge is dark.
        tn = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['True Normal'], tn.inputs[0])
        level = _smooth(nt, tn.outputs[2], 0.9563, 0.9877)      # all of it up to 9 degrees of slope, none from 17 on
        film = m('MULTIPLY', film, level)
        if glaze is not None:
            glaze = m('MULTIPLY', glaze, level)
    if under is not None:                                       # under standing water the mirror is the water's, not the ground's
        film = m('MULTIPLY', m('MAXIMUM', film, m('MULTIPLY', fringe, 0.6 * K['film'])), m('SUBTRACT', 1.0, under))
        if glaze is not None:
            glaze = m('MULTIPLY', glaze, m('SUBTRACT', 1.0, under))
    base = C._source(nt, p.inputs['Base Color'])
    hs = nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(base, hs.inputs['Color'])
    nt.links.new(m('ADD', 1.0, m('MULTIPLY', full, K['sat'] - 1.0)), hs.inputs['Saturation'])
    value = m('SUBTRACT', 1.0, m('MULTIPLY', full, 1.0 - K['dark']))
    nt.links.new(value if shade is None else m('MULTIPLY', value, shade), hs.inputs['Value'])
    nt.links.new(hs.outputs['Color'], p.inputs['Base Color'])
    r0 = C._source(nt, p.inputs['Roughness'], 'VALUE')
    nt.links.new(m('MULTIPLY', r0, m('SUBTRACT', 1.0, m('MULTIPLY', full, 1.0 - K['rough']))), p.inputs['Roughness'])
    c0 = C._source(nt, p.inputs['Coat Weight'], 'VALUE')
    cr0 = C._source(nt, p.inputs['Coat Roughness'], 'VALUE')
    if glaze is None:
        nt.links.new(m('MAXIMUM', c0, film), p.inputs['Coat Weight'])
        nt.links.new(m('ADD', m('MULTIPLY', cr0, m('SUBTRACT', 1.0, film)), m('MULTIPLY', film, 0.025)), p.inputs['Coat Roughness'])
    else:
        # the water's face: half as rough as the dry grain where it lies in it, a mirror where it stands over it
        both = m('MAXIMUM', film, glaze)
        grain = m('MAXIMUM', m('MINIMUM', m('MULTIPLY', r0, 0.5), 0.5), 0.12)
        face = m('ADD', m('MULTIPLY', film, 0.025), m('MULTIPLY', m('SUBTRACT', 1.0, film), grain))
        nt.links.new(m('MAXIMUM', c0, both), p.inputs['Coat Weight'])
        nt.links.new(m('ADD', m('MULTIPLY', cr0, m('SUBTRACT', 1.0, both)), m('MULTIPLY', both, face)), p.inputs['Coat Roughness'])
    p.inputs['Coat IOR'].default_value = 1.33
    if relief is not None:                                      # the water's own shape, on the coat only
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Distance'].default_value = 1.0
        nt.links.new(relief, bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], p.inputs['Coat Normal'])
    if p.inputs['Normal'].is_linked and p.inputs['Normal'].links[0].from_node.type == 'BUMP':
        src = p.inputs['Normal'].links[0].from_node             # standing water fills the relief (as craft.wet does)
        s0 = C._source(nt, src.inputs['Strength'], 'VALUE')
        nt.links.new(m('MULTIPLY', s0, m('SUBTRACT', 1.0, m('MULTIPLY', film, 0.6))), src.inputs['Strength'])
    mat['wet'] = kind
    return mat


def wetten(target, amount=0.6, kind=None, uneven=0.35, cavity=0.5, low=0.0, low_height=0.5, ground_z=0.0, traffic=(),
           puddles=None, copy=False, seed=0.0, scale=1.0, sheen=1.0, _damp=False):
    """Make surfaces wet, each in the way of what it is made of, and nowhere evenly.

    target    a material, an object, or a list of them (every material of an object is taken; an empty slot is
              left empty). A material that says how wet it is by itself (a Value node `UNDER_wet`) has that
              node turned and nothing else done to it. A paving material that names its pits, its holds and
              its seals (reroute nodes `PAVE_OUT_cavity`, `_hold`, `_seal`, `_porous`) is wet by them: water
              stands as a mirror in the pits between the stones, the stones' heads stay dull
    amount    0 dry, 0.3 damp (porous things are darker, nothing shines yet), 0.6 wet (pores full, a film begins
              to stand; beads and runs on hard things), 1 running with water
    kind      'asphalt', 'concrete', 'stone', 'brick', 'soil', 'wood', 'bark', 'cloth' drink: they darken and turn
              more saturated, and shine only when their pores are full. 'metal', 'paint', 'plastic', 'glass',
              'leaf' do not drink: they keep their colour and carry the water as beads, runs and sheets with a
              clear coat's mirror. Default: guessed from the names of the material and its pictures (the line
              printed says what was taken)
    uneven    how far the wetness wanders from place to place (0.35: patches of metres and of hand's breadths)
    cavity    how much longer water stays in the low places of the material's own relief (its Bump height)
    low, low_height, ground_z   extra wetness near the ground: `low` at ground_z, fading out low_height above it
    traffic   bands where things roll or walk: dicts with a, b (two world points (x, y) on the line), width and
              amount (+0.3 wetter and smoother: ruts hold water; -0.3: the lane that dries first)
    puddles   the result of puddles(): everything under and beside the standing water is soaked
    copy      True: objects get wet copies of their materials (named `<name>_wet`), other users stay dry
    scale     size of the beads and patches (1: beads of 2 to 6 mm)
    sheen     0 to 1: the rough bright mirror of a thing that drinks when its pores are nearly full and no sheet
              stands on it yet (the water's face lies in the grain: it mirrors little head-on and much at a
              grazing angle, and smears what it mirrors). Sealed places of a paving carry it first. 1 is what
              water does; 0 leaves such ground matt and dark until a film stands on it, as this kit once did
    Upright faces carry a third less, undersides nothing. A material that is wet already is left as it is.
    Beads here are a shape of the coat's mirror, right from a metre away; a close shot of single drops wants
    real ones (craft.beads, sim.drips). Returns the list of (material, kind)."""
    import bpy
    t_begin = time.time()
    if not _damp:
        if _DRY[0] >= 1.0 or (amount <= 0.0 and not low and not traffic and puddles is None):
            _say('wetten', t_begin, dry=True)                   # nothing to wet: the materials stay as they are,
            return []                                           # and can still be wetted later
        amount = float(amount) * (1.0 - _DRY[0])
    items = target if isinstance(target, (list, tuple)) else [target]
    mats, done = [], []
    for it in items:
        it = _obj(it) if isinstance(it, str) and it in bpy.data.objects else it
        if isinstance(it, str):
            it = bpy.data.materials[it]
        if isinstance(it, bpy.types.Material):
            mats.append((it, None, ''))
        else:
            # a ground that names its kinds, one slot each (a course's pieces): the kind's name says what it is
            # (ob['slots']: a course's ground, the kinds of the slots it has; ob['kinds']: one name for every slot)
            names = list(it.get('slots') or [])
            if not names and 'kinds' in it.keys() and len(it['kinds']) == len(it.material_slots):
                names = list(it['kinds'])
            for i, slot in enumerate(it.material_slots):
                if slot.material is not None:
                    mats.append((slot.material, slot, names[i] if i < len(names) else ''))
    copies, said = {}, set()
    for mat, slot, hint in mats:
        if copy and slot is not None:
            if mat.name not in copies:
                copies[mat.name] = mat.copy()
                copies[mat.name].name = mat.name + '_wet'
            slot.link = 'OBJECT'                              # a data slot belongs to all users of a mesh
            slot.material = mat = copies[mat.name]
        if mat.get('wet') or any(mat is d[0] for d in done):
            if not any(mat is d[0] for d in done) and mat.name not in said:
                said.add(mat.name)                              # once a material, however many objects carry it
                _warn('WET wetten: %s is wet already, left as it is%s' % (mat.name, '' if puddles is None else
                      ': the soaked margin of this water is NOT on it (give all grounds that share a material to one puddles call)'))
            continue
        if mat.node_tree is not None and 'UNDER_wet' in mat.node_tree.nodes:        # it knows how to be wet: it is told
            knob = mat.node_tree.nodes['UNDER_wet'].outputs[0]
            knob.default_value = max(float(knob.default_value), float(amount))
            mat['under_wet'], mat['wet'] = float(knob.default_value), 'its own'
            done.append((mat, 'its own'))
            continue
        C = _kit('craft')
        if C.principled(mat) is None:
            _warn('WET wetten: %s has no Principled BSDF, left as it is' % mat.name)
            continue
        k = kind or _guess_kind(mat, hint)
        if k not in _WET_KINDS:
            raise ValueError('wet.wetten: kind %r; one of %s' % (k, ', '.join(sorted(_WET_KINDS))))
        _wet_material(mat, k, float(amount), float(uneven), float(cavity), float(low), low_height, ground_z, traffic, puddles, seed, scale,
                      float(sheen))
        done.append((mat, k))
    _say('wetten', t_begin, amount=amount, materials=', '.join('%s as %s' % (mt.name, k) for mt, k in done) or 'none')
    return done


# ------------------------------------------------------------------ standing water on a ground
def grounds(ground=None, parts=None):
    """The objects of a ground, by what they are and not by their names. An object that says what part of a ground
    it is (`ob["part"]`, as a course's pieces do) stands for every object of the scene of that part: a piece
    that was cut out of it later (a close-up near the camera) is found with it. ground: objects, or None for
    every object with a part; parts: only these parts. Objects without a part are taken as they are given."""
    import bpy
    given = [_obj(o) for o in (ground if isinstance(ground, (list, tuple)) else [ground])] if ground is not None else []
    want = set(parts) if parts is not None else set(str(o['part']) for o in given if 'part' in o.keys())
    out = [o for o in given if 'part' not in o.keys()]
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and 'part' in o.keys() and (str(o['part']) in want or (ground is None and parts is None)) \
                and 'wet_layer' not in o.keys():
            out.append(o)
    return out


def _ground_grid(ground, area, cell):
    """Heights of a ground at the nodes of a grid: (X0, Y0, cell, Z, miss). ground: a function z(x, y) of arrays,
    or objects whose meshes are looked at from above."""
    import bpy
    if callable(ground):
        (x0, y0), (x1, y1) = area
        cell = cell or max(x1 - x0, y1 - y0) / 400.0
        nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
        X, Y = np.meshgrid(x0 + np.arange(nx) * cell, y0 + np.arange(ny) * cell)
        return x0, y0, cell, np.asarray(ground(X, Y), float), np.zeros((ny, nx), bool)
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    obs = grounds(ground)
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for ob in obs:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        M = np.array(ev.matrix_world)
        co = np.zeros(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        w = co.reshape(-1, 3).astype(float) @ M[:3, :3].T + M[:3, 3]
        base = len(verts)
        verts.extend(w.tolist())
        polys.extend([tuple(base + v for v in pl.vertices) for pl in me.polygons])
        ev.to_mesh_clear()
    V = np.array(verts)
    if area is None:
        area = (tuple(V[:, :2].min(0)), tuple(V[:, :2].max(0)))
    (x0, y0), (x1, y1) = area
    cell = cell or min(0.25, max(0.01, max(x1 - x0, y1 - y0) / 400.0))
    nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    bvh = BVHTree.FromPolygons(verts, polys)
    top, down = float(V[:, 2].max()) + 1.0, Vector((0.0, 0.0, -1.0))
    Z, miss = np.zeros((ny, nx)), np.zeros((ny, nx), bool)
    for j in range(ny):
        y = y0 + j * cell
        for i in range(nx):
            hit = bvh.ray_cast(Vector((x0 + i * cell, y, top)), down)
            if hit[0] is None:
                miss[j, i] = True
            else:
                Z[j, i] = hit[0].z
    if miss.all():
        raise ValueError('wet.puddles: no ground under the area %r' % (area,))
    Z[miss] = Z[~miss].min() - 1.0                              # where there is no ground the water leaves
    return x0, y0, cell, Z, miss


def _water_sheet(X0, Y0, cell, Z, level):
    """The water of all basins as one mesh: vertices, quads, depth at each vertex. It is flat at each basin's level
    and its edge is moved to where the ground crosses that level, so the shore follows the ground."""
    ny, nx = Z.shape
    wet = np.isfinite(level)
    lv = np.where(wet, level, -np.inf)
    quad = wet[:-1, :-1] | wet[1:, :-1] | wet[:-1, 1:] | wet[1:, 1:]
    j, i = np.nonzero(quad)
    corners = (j * nx + i)[:, None] + np.array([0, 1, nx + 1, nx])
    # Wet nodes that share a quad are in one eight-connected basin.
    heights = lv.ravel()[corners].max(axis=1)
    nodes = np.flatnonzero(wet)
    vid = np.full(ny * nx, -1, np.int64)
    vid[nodes] = np.arange(len(nodes))
    faces = vid[corners]
    row, col = np.nonzero(faces < 0)
    # A dry ridge may be the shore of two pools at different levels.
    keys = np.stack([corners[row, col], heights[row]], axis=1)
    keys, index = np.unique(keys, axis=0, return_inverse=True)
    faces[row, col] = len(nodes) + index.ravel()
    y, x = np.divmod(keys[:, 0].astype(np.int64), nx)
    h = keys[:, 1]
    z = Z[y, x]
    dx, dy, cnt = np.zeros_like(h), np.zeros_like(h), np.zeros_like(h)
    for ring in (((0, 1), (0, -1), (1, 0), (-1, 0)), ((1, 1), (1, -1), (-1, 1), (-1, -1))):
        first = cnt == 0
        for sj, si in ring:
            yy, xx = np.clip(y + sj, 0, ny - 1), np.clip(x + si, 0, nx - 1)
            use = first & (lv[yy, xx] == h)
            f = np.clip((z - h) / np.maximum(z - Z[yy, xx], 1e-9), 0.0, 1.0)
            dx += np.where(use, f * si, 0.0)
            dy += np.where(use, f * sj, 0.0)
            cnt += use
    X = X0 + cell * np.concatenate([nodes % nx, x + dx / cnt])
    Y = Y0 + cell * np.concatenate([nodes // nx, y + dy / cnt])
    verts = np.stack([X, Y, np.concatenate([lv[wet], h])], 1)
    return verts, faces, np.concatenate([lv[wet] - Z[wet], np.zeros_like(h)])


def _rings(nt, xy, clock, rain_mm_h, seed):
    """The rings of rain on standing water, as a height in metres. Two kinds, as in any rain: the many drops of
    one to two millimetres each make a dimple with a ring that is gone within a quarter of a second and a few
    centimetres; the few of two millimetres and more make the rings one sees, which widen to a hand's breadth
    and take most of a second to die. Each is a packet of two or three crests. A large drop's first crest stands
    a millimetre high one wavelength from where the drop fell (it slopes by a third there, as the wall of the
    hollow a drop makes does) and falls as the ring widens, by the root of its radius: the same wave on a longer
    crest. At half its life such a ring still slopes by a twentieth, which is what shows it from standing
    height some metres off; rings that sloped by a fiftieth there were a clean mirror in every picture. The
    heights are estimates. Returns (height, rings per square metre and second)."""
    C = _kit('craft')

    def m(op, a, b=None, clamp=False):
        return C._math(nt, op, a, b, clamp)
    lam = 4.1 * max(rain_mm_h, 1e-3) ** -0.21

    def flux(d0, d_mean):                                       # drops of d0 mm and more that land on a square metre in a second
        return 8000.0 / lam * math.exp(-lam * d0) * float(fall_speed(d_mean))
    big, small = flux(2.0, 2.6), flux(1.0, 1.5) - flux(2.0, 2.6)
    total = None
    # (drops per m2 s, life s, wavelength m, width of the packet m, height of the first crest m, layers: the more of
    # them, the fewer rings share one and the wider each may grow before it meets its neighbour)
    for n, (rate, life, wave_l, wide, crest, layers) in enumerate(((small, 0.28, 0.010, 0.006, 0.00025, 2), (big, 0.85, 0.020, 0.014, 0.0010, 4))):
        if rate <= 0:
            continue
        for k in range(layers):
            T = life * (0.9 + 0.2 * k)
            ck = math.sqrt(layers / (rate * T))                # one cycle per cell and period in this layer
            reach = 0.42 * ck                                   # a ring stays inside the cell it was born in
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Location'].default_value = (seed * 3.1 + k * 17.3 + n * 5.9, k * 7.7 + 2.9 + n * 11.3, 0.0)
            mp.inputs['Scale'].default_value = (1.0 / ck, 1.0 / ck, 1.0)
            nt.links.new(xy, mp.inputs['Vector'])
            vor = nt.nodes.new('ShaderNodeTexVoronoi')
            vor.voronoi_dimensions, vor.feature = '2D', 'F1'
            vor.inputs['Scale'].default_value = 1.0
            nt.links.new(mp.outputs['Vector'], vor.inputs['Vector'])
            col = nt.nodes.new('ShaderNodeSeparateXYZ')
            nt.links.new(vor.outputs['Color'], col.inputs[0])
            ph = m('FRACT', m('ADD', m('DIVIDE', clock, T), col.outputs[0]))
            d = m('MULTIPLY', vor.outputs['Distance'], ck)
            x = m('SUBTRACT', d, m('MULTIPLY', ph, reach))
            env = m('POWER', math.e, m('MULTIPLY', m('MULTIPLY', x, x), -1.0 / wide ** 2))
            wave = m('SINE', m('MULTIPLY', x, 2 * math.pi / wave_l))
            fade = m('POWER', m('SUBTRACT', 1.0, ph, clamp=True), 0.7)
            edge = m('SUBTRACT', 1.0, m('DIVIDE', d, 0.48 * ck), clamp=True)
            amp = m('ADD', 0.6, m('MULTIPLY', col.outputs[1], 0.4))                 # drops of this kind are not all one size
            spread = m('POWER', m('DIVIDE', wave_l, m('MAXIMUM', d, wave_l)), 0.5)  # the same wave on a longer crest
            h = m('MULTIPLY', m('MULTIPLY', m('MULTIPLY', env, wave), m('MULTIPLY', fade, edge)), m('MULTIPLY', m('MULTIPLY', amp, spread), crest))
            total = h if total is None else m('ADD', total, h)
    return total, small + big


def _event_rings(nt, xy, clock, events):
    """What a thing that passes through the water leaves: rings that start at its place and time, run outwards
    at 0.4 m/s, widen and die away within two seconds."""
    C = _kit('craft')

    def m(op, a, b=None, clamp=False):
        return C._math(nt, op, a, b, clamp)
    total = None
    for e in events:
        at = nt.nodes.new('ShaderNodeVectorMath')
        at.operation = 'DISTANCE'
        at.inputs[1].default_value = (float(e['at'][0]), float(e['at'][1]), 0.0)
        nt.links.new(xy, at.inputs[0])
        d = at.outputs['Value']
        age = m('MAXIMUM', m('SUBTRACT', clock, float(e['t'])), 0.0)
        x = m('SUBTRACT', d, m('MULTIPLY', age, 0.4))
        wide = m('ADD', 0.03, m('MULTIPLY', age, 0.12))
        env = m('POWER', math.e, m('MULTIPLY', m('DIVIDE', m('MULTIPLY', x, x), m('MULTIPLY', wide, wide)), -1.0))
        wave = m('SINE', m('MULTIPLY', x, 2 * math.pi / 0.06))
        die = m('MULTIPLY', m('POWER', math.e, m('MULTIPLY', age, -1.0 / 1.2)), m('DIVIDE', 1.0, m('ADD', 1.0, m('DIVIDE', d, float(e.get('size', 0.3))))))
        h = m('MULTIPLY', m('MULTIPLY', m('MULTIPLY', env, wave), die), m('MULTIPLY', m('GREATER_THAN', clock, float(e['t'])), 0.0025 * float(e.get('strength', 1.0))))
        total = h if total is None else m('ADD', total, h)
    return total


def _clock(nt):
    """Seconds since frame 1, as a node whose value is keyed (two keys and a straight line for ever)."""
    import bpy
    S = _kit('sim')
    n = nt.nodes.new('ShaderNodeValue')
    n.label = 'WET seconds'
    n.outputs[0].default_value = 0.0
    sc = bpy.context.scene
    S._drift(n.outputs[0], 'default_value', None, sc.render.fps_base / sc.render.fps)
    return n.outputs[0]


def _pond_material(name, rain_mm_h, events, clarity, murk, ripple, shore, seed):
    """Standing water by its depth (the point attribute wet_depth, metres): a pond is a clean mirror over what is
    in it, with the rings of the rain and of what passes through; water of a few millimetres mirrors too but
    carries no ring; in the shallows the grain of the ground stands through it. Returns (material, rings per
    square metre and second)."""
    import bpy
    C, S = _kit('craft'), _kit('sim')
    mat = bpy.data.materials.new(name)
    p = C.principled(mat)                                       # clear water: all of the light goes through or is mirrored
    nt = mat.node_tree

    def m(op, a, b=None, clamp=False):
        return C._math(nt, op, a, b, clamp)
    dep = nt.nodes.new('ShaderNodeAttribute')
    dep.attribute_type, dep.attribute_name = 'GEOMETRY', 'wet_depth'
    p.inputs['Base Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    p.inputs['Transmission Weight'].default_value = 1.0
    p.inputs['IOR'].default_value = 1.333
    p.inputs['Roughness'].default_value = 0.0
    mud = nt.nodes.new('ShaderNodeBsdfPrincipled')              # what is in it, seen where it is deep: its colour under the same mirror
    mud.inputs['Base Color'].default_value = (*murk, 1.0)
    mud.inputs['IOR'].default_value = 1.333
    mud.inputs['Roughness'].default_value = 0.0
    thick = m('SUBTRACT', 1.0, m('POWER', math.e, m('MULTIPLY', dep.outputs['Fac'], -3.0 / max(clarity, 1e-3))))    # 0 clear ... 1 opaque
    body = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(m('MULTIPLY', thick, 0.9), body.inputs[0])
    nt.links.new(p.outputs[0], body.inputs[1])
    nt.links.new(mud.outputs[0], body.inputs[2])
    outn = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    nt.links.new(body.outputs[0], outn.inputs['Surface'])
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sep, xy = nt.nodes.new('ShaderNodeSeparateXYZ'), nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(geo.outputs['Position'], sep.inputs[0])
    nt.links.new(sep.outputs[0], xy.inputs[0])
    nt.links.new(sep.outputs[1], xy.inputs[1])
    height, rate = None, 0.0
    if rain_mm_h > 0 or events:
        clock = _clock(nt)
        if rain_mm_h > 0:
            height, rate = _rings(nt, xy.outputs[0], clock, rain_mm_h, seed)
        if events:
            ev = _event_rings(nt, xy.outputs[0], clock, list(events)[:24])
            height = ev if height is None else m('ADD', height, ev)
    if height is not None:                                      # rings need water to run in
        # water carries a wave where it is deeper than about a sixth of the wave's length: from 1 to 3 mm on for
        # these rings (10 and 20 mm). A film in a rut rings too; only what is thinner than a drop is across does not
        height = m('MULTIPLY', height, _smooth(nt, dep.outputs['Fac'], 0.001, 0.003))
    if ripple > 0:                                              # capillary waves, two centimetres long, sloping 0.03 at ripple 1
        air = S._noise4(nt, xy.outputs[0], 55.0, 2.0, 0.5, seed * 1.7, 0.8)
        rp = m('MULTIPLY', air.outputs['Fac'], 0.00016 * ripple)
        height = rp if height is None else m('ADD', height, rp)
    if height is not None:
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Distance'].default_value = 1.0
        nt.links.new(height, bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
        nt.links.new(bp.outputs['Normal'], mud.inputs['Normal'])
    if shore > 0:                                               # in the shallows the grain of the ground breaks the surface
        grain = C._noise(nt, 0.8 / float(shore), 2.0, seed + 5.0, coords=xy.outputs[0], rough=0.6)
        cover = _smooth(nt, m('ADD', m('DIVIDE', dep.outputs['Fac'], float(shore)), m('SUBTRACT', grain.outputs['Fac'], 0.5)), 0.15, 0.85)
        mixs, bare = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
        nt.links.new(cover, mixs.inputs[0])
        nt.links.new(bare.outputs[0], mixs.inputs[1])
        nt.links.new(body.outputs[0], mixs.inputs[2])
        nt.links.new(mixs.outputs[0], outn.inputs['Surface'])
    return mat, rate


def puddles(name, ground, amount=3.0, level_fn=None, area=None, cell=None, rain_mm_h=0.0, events=(), wet=0.6, kind=None,
            margin=0.3, margin_height=0.012, clarity=0.3, murk=(0.20, 0.17, 0.13), ripple=0.15, shore=0.002, min_depth=0.003,
            surface_z=None, collection=None, seed=0, damp=False, table=None, depth_fn=None, water=None):
    """Standing water where the ground is low, and nowhere else. The ground's own shape is measured (a grid of
    heights from above), every hollow is found with its brim and with the ground that drains into it, and
    `amount` millimetres of rain run together: ruts and the foot of edges fill first, a wide dip gets a film, no
    hollow is filled above its brim. The water of each hollow is flat, its shore is where the ground crosses its
    level, it mirrors the sky at a grazing angle and shows the ground from above (it is real water over the real
    ground), and the ground beside it is soaked: dark and shining at the edge, less with every millimetre it
    rises.

    ground     the ground: an object or a list of objects (their meshes, as they are after modifiers), or a
               function z(x, y) of arrays with `area`. The relief must be in the mesh; for a ground whose relief
               is only in its material give the function that made it and surface_z, the height of the flat face.
               Objects that say what part of a ground they are (`ob["part"]`) stand for all objects of that part
               (see grounds()): pieces cut out of them later are found too
    depth_fn   ONE WATER: where something else owns the water (a course), give its depth: a function of (n, 2)
               world x, y that returns metres of standing water (a course: C.water). Then nothing is found here:
               the water stands exactly where and as deep as that function says, and `amount` and `level_fn`
               are not used
    water      with depth_fn: the flat objects that are that water's surface (course.water_mesh(C)). They get the
               water's material and no sheet is made here
    amount     without depth_fn: millimetres of rain that have run together (1: after a shower, 3: after an hour
               of rain, 10: all that the ground holds). level_fn(basin) -> height sets a hollow's level instead
               (it gets brim, floor, area_m2, catch_m2, capacity_m3 and x, y, the world position of its deepest
               point, so that it can ask whoever knows; it is held to the brim)
    area, cell ((x0, y0), (x1, y1)) and the grid's step in metres. Default: the ground's extent in 400 steps, at
               least 1 cm: for a long ground give the part the camera sees, so that the step stays small
    rain_mm_h  rain that falls on it now: rings, as many as drops of a millimetre and more fall at this rate
               (8 mm/h: 1,200 to the square metre and second, of which a hundred are the large rings one sees).
               0: still water
    events     what passes through: dicts with t (seconds from frame 1), at (x, y), size (metres), strength, and
               where known speed (m/s): rings that run out from there (a wake is a row of them along the way, a
               tenth of a second apart); at most 24. Each is a row `wake` of the table, with the water's depth
               at that place
    damp       in a dry scene (dry(1)) the hollows stay as damp patches of the ground (no water object)
    table      where the `wake` rows of `events` are written (as for pane: out/wet by default, False: nowhere)
    wet, kind  the ground's materials are made wet with wetten(amount=wet, kind=kind, puddles=this); wet=None
               leaves them alone (then call wetten(..., puddles=result) yourself). Do not wet them twice
    margin, margin_height   how far from the water (metres) and how high above it the ground is soaked
    clarity    the depth in metres at which the bottom is hardly seen (0.3: rain water on paving; 0.03: a rut in mud)
    murk       the colour of what is in the water
    ripple     how much the air moves the surface (0: a mirror; 0.15: the shiver of a still day; 1: a breeze that
               breaks the picture in it). Seen at a grazing angle a slope of a hundredth is already much
    shore      the depth in metres down to which the ground's grain stands out of the water: there the surface
               is broken into flecks instead of ending at a line (0.002: asphalt; 0.0005: smooth stone; 0.005: gravel)
    Returns dict(object, basins, level, grid, image, area_m2, margin_height, z_ref): `basins` lists every hollow
    that holds water with x, y (world), level, brim, depth, area_m2, catch_m2, volume_m3, full. Cost: cards/wet.md."""
    import bpy
    t_begin = time.time()
    is_dry = _DRY[0] >= 1.0
    if is_dry and not damp:                                     # a dry scene: no water, the ground as it is
        if water is not None:                                   # its owner's surface is not shown
            for o in (water if isinstance(water, (list, tuple)) else [water]):
                _obj(o).hide_render = _obj(o).hide_viewport = True
        _say('puddles ' + name, t_begin, dry=True)
        return dict(object=None, basins=[], level=None, grid=None, image=None, area_m2=0.0, margin_height=float(margin_height),
                    shore=float(shore), z_ref=0.0, rings_per_m2_s=0.0, events=[])
    X0, Y0, cell, Z, miss = _ground_grid(ground, area, cell)
    amount = amount * (1.0 - _DRY[0]) if not is_dry else amount
    if is_dry:                                                  # the hollows are found as if it had rained: they stay as damp patches
        rain_mm_h, events = 0.0, ()
    ny, nx = Z.shape
    if depth_fn is not None:                                    # the water is someone else's: taken, not found
        GX, GY = np.meshgrid(X0 + np.arange(nx) * cell, Y0 + np.arange(ny) * cell)
        deep = np.asarray(depth_fn(np.stack([GX.ravel(), GY.ravel()], 1)), float).reshape(ny, nx)
        res = standing(Z, np.where(miss, 0.0, deep) * (1.0 if is_dry else 1.0 - _DRY[0]), cell, min_depth)
    else:
        ask = None if level_fn is None else (lambda b: level_fn(dict(b, x=X0 + b['x'] * cell, y=Y0 + b['y'] * cell)))
        res = basins(Z, cell, amount=amount, level_fn=ask, min_depth=min_depth, outlet=miss if miss.any() else None)
    level = res['level']
    for b in res['basins']:
        b['x'], b['y'] = X0 + b['x'] * cell, Y0 + b['y'] * cell
    mat, rate = _pond_material(name + '_water', rain_mm_h, events, clarity, murk, ripple, shore, seed)
    if water is not None:                                       # its owner's surface: it gets the look, nothing is laid over it
        surf = _surfaces(water, depth_fn, mat, hide=is_dry)
        ob = surf[0] if surf else None
    else:
        verts, faces, depth = _water_sheet(X0, Y0, cell, Z, level)
        if surface_z is not None:                               # relief that is only painted: the water lies on the flat face
            verts[:, 2] = float(surface_z) + 0.0004
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts.tolist(), [], faces.tolist())
        me.update()
        if len(verts):
            me.attributes.new('wet_depth', 'FLOAT', 'POINT').data.foreach_set('value', np.ascontiguousarray(depth, np.float32))
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        ob = bpy.data.objects.new(name, me)
        ob['wet_layer'] = 'water'
        if not is_dry:
            (collection if collection is not None else bpy.context.scene.collection).objects.link(ob)
        ob.visible_shadow = False                               # light reaches the bottom; the water's own caustics are left out
        me.materials.append(mat)
    # ---- what the ground's material needs to know: the level of the nearest water and how near it is
    wetm = np.isfinite(level)
    lv, dist = np.where(wetm, level, -np.inf), np.where(wetm, 0.0, np.inf)
    steps = max(1, int(round(margin / cell)))
    for k in range(steps):                                      # a step to the four neighbours, then to the eight: nearly a circle
        pl = np.pad(lv, 1, constant_values=-np.inf)
        nb8 = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if k % 2 or a == 0 or b == 0]
        best = np.max([pl[1 + a:ny + 1 + a, 1 + b:nx + 1 + b] for a, b in nb8], axis=0)
        new = (~np.isfinite(lv)) & np.isfinite(best)
        lv, dist = np.where(new, best, lv), np.where(new, k + 1.0, dist)
    z_ref = float(np.nanmin(level)) if wetm.any() else 0.0
    buf = np.zeros((ny, nx, 4), np.float32)
    buf[..., 0] = np.where(np.isfinite(lv), lv - z_ref, -10.0)
    buf[..., 1] = np.where(np.isfinite(dist), 1.0 - dist / (steps + 1.0), 0.0)
    buf[..., 2] = np.where(wetm, level - Z, 0.0)
    buf[..., 3] = 1.0
    img = bpy.data.images.new(name + '_level', nx, ny, alpha=True, float_buffer=True, is_data=True)
    img.pixels.foreach_set(buf.ravel())
    img.pack()                                                  # it lives in the file: the farm needs no picture beside it
    out = dict(object=ob, basins=res['basins'], level=level, grid=(X0, Y0, cell), image=img, margin_height=float(margin_height),
               shore=float(shore), z_ref=z_ref, area_m2=float(wetm.sum() * cell * cell), rings_per_m2_s=round(rate, 1))
    def depth_at(x, y):                                         # the water an event meets, from the same numbers as the picture
        if depth_fn is not None:                                # someone else's water: asked at the place, not at the grid's nearest node
            return float(np.asarray(depth_fn(np.array([[x, y]])), float).ravel()[0]) * (1.0 - _DRY[0])
        j, i = int(round((y - Y0) / cell)), int(round((x - X0) / cell))
        return float(level[j, i] - Z[j, i]) if 0 <= j < ny and 0 <= i < nx and np.isfinite(level[j, i]) else 0.0
    out['events'] = _water_events(name, events, table, depth_at)
    out['objects'] = surf if water is not None else ([] if is_dry else [ob])
    if is_dry:
        out['object'] = None
        if water is None:
            bpy.data.objects.remove(ob)
    if wet is not None and not callable(ground):
        wetten(grounds(ground), amount=0.3 if is_dry else wet, kind=kind, puddles=out, seed=seed, _damp=is_dry)
    _say('puddles ' + name, t_begin, hollows=len(res['basins']), water_m2=round(out['area_m2'], 2), grid='%d x %d at %.3f m' % (nx, ny, cell),
         deepest_mm=round(1000 * max([b['depth'] for b in res['basins']] or [0.0]), 1), rings_per_m2_s=out['rings_per_m2_s'],
         events=len(list(events)[:24]))
    return out


def _water_events(name, events, table, depth_at=None):
    """What passed through standing water, as rows of the scene's table on the scene's clock (kind `wake`, with
    the water's depth where it was met and the speed where the event says it), written as `wet_<name>.jsonl`
    beside the pane tables. Returns the rows."""
    import bpy
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    sid, before = _shot()
    clock0 = (before + sc.frame_start - 1) / fps
    rows = [dict(kind='wake', t=round(clock0 + float(e['t']), 4), id=i, x=round(float(e['at'][0]), 3), y=round(float(e['at'][1]), 3),
                 size=round(float(e.get('size', 0.3)), 3), strength=round(float(e.get('strength', 1.0)), 3), water=str(name))
            for i, e in enumerate(list(events)[:24])]
    for row, e in zip(rows, list(events)[:24]):
        if depth_at is not None:
            row['depth'] = round(float(depth_at(float(e['at'][0]), float(e['at'][1]))), 4)
        if 'speed' in e:
            row['speed'] = round(float(e['speed']), 2)
    folder = ('out/wet' if os.path.isdir('out') else None) if table is None else (table or None)
    if rows and folder:
        save_table(folder, name if sid is None else '%s_%s' % (name, sid), rows)
    return rows


def _fine(me, cell=0.1, most=200000):
    """A sheet of water that someone else laid out has its points on its outline, where the water is nothing
    deep: a depth read only there and carried across the sheet says shallow everywhere, and what goes by the
    depth (the rings of the rain, the bed seen through) is lost. The sheet is flat, so it is divided, its shape
    unchanged, until no edge is longer than `cell` metres (longer for a sheet so large that it would get more
    than `most` faces)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    cell = max(cell, math.sqrt(sum(f.calc_area() for f in bm.faces) / most))
    for _ in range(16):
        if not any(e.calc_length() > 1.01 * cell for e in bm.edges):
            break
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 1.01 * cell], cuts=1)
    bm.to_mesh(me)
    bm.free()
    me.update()


def _surfaces(objects, depth, mat, hide=False):
    """Flat water objects of someone else get the water's material and the depth under each of their points."""
    obs = [_obj(o) for o in (objects if isinstance(objects, (list, tuple)) else [objects])]
    for ob in obs:
        me = ob.data
        if callable(depth):                                     # a depth that differs from place to place needs points to hold it
            _fine(me)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        M = np.array(ob.matrix_world)
        w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        dep = np.asarray(depth(w[:, :2]), float).ravel() if callable(depth) else np.full(len(w), float(depth if depth is not None else 0.05))
        at = me.attributes.get('wet_depth') or me.attributes.new('wet_depth', 'FLOAT', 'POINT')
        at.data.foreach_set('value', np.ascontiguousarray(dep * (1.0 - _DRY[0]), np.float32))
        if len(me.materials):                                   # its one slot is filled; nothing else of it is touched
            me.materials[0] = mat
        else:
            me.materials.append(mat)
        ob.visible_shadow = False
        ob['wet_layer'] = 'water'
        if hide:
            ob.hide_render = ob.hide_viewport = True
    return obs


def pond(objects, depth=0.05, name='WET_pond', rain_mm_h=0.0, events=(), clarity=0.3, murk=(0.20, 0.17, 0.13), ripple=0.15,
         shore=0.002, seed=0, table=None):
    """Give flat water objects that something else has laid out (a course's ponds and fords, a basin, a trough)
    the water of puddles(): a mirror by its depth, with the rings of the rain and of what passes through.
    objects   mesh objects that lie at the water's level (the ground cuts them where the water ends)
    depth     metres of water under each point: a number, or a function of (n, 2) world x, y (a course: C.water)
    events    what passes through (see puddles); they go into the table as `wake` rows
    In a dry scene (dry(1)) the objects are hidden from the render. Returns dict(objects, material, events)."""
    import bpy
    t_begin = time.time()
    obs = [_obj(o) for o in (objects if isinstance(objects, (list, tuple)) else [objects])]
    if _DRY[0] >= 1.0:
        for ob in obs:
            ob.hide_render = ob.hide_viewport = True
        _say('pond ' + name, t_begin, dry=True, objects=len(obs))
        return dict(objects=obs, material=None, events=[])
    mat, rate = _pond_material(name + '_water', rain_mm_h, events, clarity, murk, ripple, shore, seed)
    _surfaces(obs, depth, mat)

    def depth_at(x, y):
        return float(np.asarray(depth(np.array([[x, y]])), float).ravel()[0]) * (1.0 - _DRY[0]) if callable(depth) else float(depth)
    rows = _water_events(name, events, table, depth_at)
    _say('pond ' + name, t_begin, objects=len(obs), rings_per_m2_s=round(rate, 1), events=len(rows))
    return dict(objects=obs, material=mat, events=rows)


# ------------------------------------------------------------------ rain in the air, seen from a camera
def _camera_path(camera, f0, f1, fps, also=()):
    """The camera's world position at every frame of the shot and one beyond (N, 3), its mean matrix, and the
    world matrices of the objects in `also` at the same frames (len(also), N, 4, 4)."""
    import bpy
    sc = bpy.context.scene
    n = f1 - f0 + 2
    if not _moves(camera) and not any(_moves(o) for o in also):
        M = np.array(camera.matrix_world)
        there = np.array([np.repeat(np.array(o.matrix_world)[None], n, 0) for o in also]).reshape(len(also), n, 4, 4)
        return np.repeat(M[None, :3, 3], n, 0), M, there
    cur, pos, M, there = sc.frame_current, [], None, [[] for _ in also]
    held = _hush([camera] + list(also))                        # only what carries the camera and these is worked out at each frame
    try:
        for f in range(f0, f1 + 2):
            sc.frame_set(f)
            pos.append(np.array(camera.matrix_world.translation))
            for k, o in enumerate(also):
                there[k].append(np.array(o.matrix_world))
            if f == (f0 + f1) // 2:
                M = np.array(camera.matrix_world)
    finally:
        _unhush(held)
    sc.frame_set(cur)
    return np.array(pos), M, np.array(there).reshape(len(also), n, 4, 4)


def _held(ng, label, values, f0):
    """A vector that is a frame's own value at every moment of that frame's exposure. `values` (N, 3) belong to
    the frames f0, f0 + 1, ...; each is keyed half a frame early and held until the next (_hold), so that the
    moments at which a renderer asks for the shutter's motion all get the same one, whatever the thing itself
    does between its keys. Without keys where nothing changes."""
    node = ng.nodes.new('ShaderNodeCombineXYZ')
    node.label = label
    values = np.asarray(values, float)
    still = len(values) < 2 or float(np.abs(values - values[0]).max()) < 1e-9
    for k in range(1 if still else len(values)):
        for i in range(3):
            node.inputs[i].default_value = float(values[k, i])
            if not still:
                node.inputs[i].keyframe_insert('default_value', frame=f0 + k - 0.5)
    return node.outputs[0]


def _hold(ng):
    """Every key of this node tree holds its value until the next key. Returns how many curves it has."""
    ad = ng.animation_data
    act = ad.action if ad is not None else None
    curves = []
    if act is not None:
        for layer in getattr(act, 'layers', ()):
            for strip in layer.strips:
                for bag in getattr(strip, 'channelbags', ()):
                    curves += list(bag.fcurves)
        if not curves:
            curves = list(getattr(act, 'fcurves', ()))
        if not curves:
            raise RuntimeError('wet: the keys of %s cannot be reached to hold them' % ng.name)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
        fc.update()
    return len(curves)


def _veil_material(name, backlight=0.0, color=(0.9, 0.93, 1.0), lens=False):
    """Water in the air: a drop that the shutter draws out is itself; a stick that stands for a streak lets through
    what the drop would have let through while it passed (`veil_a`: the share of the streak the drop fills)."""
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out, mix = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeMixShader')
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    if lens:                                                    # a drop drawn out by the shutter itself: a lens of water
        water = nt.nodes.new('ShaderNodeBsdfPrincipled')
        water.inputs['Transmission Weight'].default_value = 1.0
        water.inputs['Roughness'].default_value = 0.0
        water.inputs['IOR'].default_value = 1.333
    else:
        # A streak is the drop's picture spread over its way. What a drop shows is the light round it, most of all
        # the sky's, whatever lies behind it: so the streak is lit by the sky and the lamps like a thing that lets
        # light through from all sides, and shows a hundredth of that. It is bright against the dark and darker
        # than the sky; the renderer takes the light for it directly, so it needs no more samples than the rest.
        water = nt.nodes.new('ShaderNodeMixShader')
        thru, lit = nt.nodes.new('ShaderNodeBsdfTranslucent'), nt.nodes.new('ShaderNodeBsdfDiffuse')
        thru.inputs['Color'].default_value = lit.inputs['Color'].default_value = (*color, 1.0)
        water.inputs[0].default_value = 0.35
        nt.links.new(thru.outputs[0], water.inputs[1])
        nt.links.new(lit.outputs[0], water.inputs[2])
    if backlight > 0:                                           # rain that a lamp behind it lights: the drop itself shines
        glow, both = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeAddShader')
        glow.inputs['Color'].default_value = (*color, 1.0)
        glow.inputs['Strength'].default_value = float(backlight)
        nt.links.new(water.outputs[0], both.inputs[0])
        nt.links.new(glow.outputs[0], both.inputs[1])
        water = both
        m.cycles.emission_sampling = 'NONE'                     # it is seen; it is no lamp (60,000 lamps double the render time)
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_type, a.attribute_name = 'INSTANCER', 'veil_a'
    nt.links.new(a.outputs['Fac'], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(water.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


def _sky_light(sc):
    """The light of the sky near the horizon, as the world of the scene has it: (r, g, b), or None where it cannot
    be read off (a world that is neither one colour nor one picture of the sky)."""
    w = sc.world
    if w is None or not w.use_nodes:
        return tuple(w.color) if w is not None else None
    bg = [n for n in w.node_tree.nodes if n.type == 'BACKGROUND' and n.outputs[0].is_linked]
    if len(bg) != 1:
        return None
    k = float(bg[0].inputs['Strength'].default_value)
    col = bg[0].inputs['Color']
    if not col.is_linked:
        return tuple(k * v for v in col.default_value[:3])
    src = col.links[0].from_node
    if src.type != 'TEX_ENVIRONMENT' or src.image is None or src.image.size[0] == 0:
        return None
    img = src.image
    wd, hg = img.size
    px = np.empty(wd * hg * 4, np.float32)
    img.pixels.foreach_get(px)
    band = px.reshape(hg, wd, 4)[int(hg * 0.52):int(hg * 0.70), :, :3]      # from just above the horizon to a third of the way up
    return tuple(float(k * v) for v in band.reshape(-1, 3).mean(0))


def _shell_material(name, alpha, lean, speed, color, texture, seed, glow=None):
    """One sheet of far rain: it lets most light through and adds what the rain in that depth of air scatters
    towards the camera, which is the light of the sky above it; in it, faint streaks that fall."""
    import bpy
    C, S = _kit('craft'), _kit('sim')
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out, mix = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeMixShader')
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    if glow is not None:
        # the rain in that depth of air sends on the light of the sky: the sheet shines with it, as much as it
        # hides. Nothing is asked of the lamps, so a sheet costs little more than looking through it
        air = nt.nodes.new('ShaderNodeEmission')
        air.inputs['Color'].default_value = (*[c * g for c, g in zip(color, glow)], 1.0)
        m.cycles.emission_sampling = 'NONE'
    else:
        air = nt.nodes.new('ShaderNodeBsdfDiffuse')
        air.inputs['Color'].default_value = (*color, 1.0)
        up = nt.nodes.new('ShaderNodeNormal')                   # lit as a level surface is: by the whole sky
        up.outputs[0].default_value = (0.0, 0.0, 1.0)
        nt.links.new(up.outputs[0], air.inputs['Normal'])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value = (0.0, 0.0, lean)
    mp.inputs['Scale'].default_value = (90.0, 2.2, 1.0)         # long along the fall, thin across it
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    S._drift(mp.inputs['Location'], 'default_value', 1, speed / bpy.context.scene.render.fps)
    n = C._noise(nt, 1.0, 2.0, seed, coords=mp.outputs['Vector'], rough=0.6)
    streak = C._math(nt, 'ADD', 1.0, C._math(nt, 'MULTIPLY', C._math(nt, 'SUBTRACT', n.outputs['Fac'], 0.5), 2.0 * texture))
    nt.links.new(C._math(nt, 'MULTIPLY', streak, alpha, clamp=True), mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(air.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


def veil(name, camera, rain_mm_h=8.0, wind=(0.0, 0.0, 0.0), speed=None, reach=6.0, max_count=60000, size=1.0,
         streaks='auto', exposure=None, clear=0.5, shelter=(), far=True, visibility=None, far_reach=450.0, shells=5,
         color=(0.9, 0.93, 1.0), texture=0.5, backlight=0.0, frames=None, collection=None, seed=0):
    """Rain in the air as a camera sees it, standing or going fast. Near the camera every drop is a drop: it
    falls at the speed of its size, the wind carries it, and the camera's own motion does the rest, so from a
    camera at 25 m/s the rain comes at the lens almost level, and the shutter draws each drop out along its way
    past the camera. The drops live in a box of air that goes with the camera (a drop that leaves on one side
    comes in on the other), so their number does not grow with the length of the way. Far rain is a veil: sheets
    that stand at growing distances in front of the camera, each adding the sky's light that the rain in its
    depth of air scatters, so contrast falls with distance and the veil shows against the dark and not against
    the sky.

    camera     the camera object (with its keys: call this after the camera has its motion)
    rain_mm_h  2 light, 8 steady, 25 heavy, 60 a cloudburst
    wind       the air's world velocity (3,)
    speed      a world velocity added to the camera's own: for a camera that stands in the file while the world
               moves past it
    reach      half the side of the box of near drops, metres. Beyond it a drop is under a pixel wide
    max_count  the most drops in the box; if the rain has more, the smallest are left to the veil (the line printed
               says from which size on they are drops)
    size       makes the drops this much larger than they are (1.5 to 2 is what a rain tower on a film set does:
               real rain is hard to see)
    streaks    'auto' or 'sticks': every near drop is a stick as long as its way past the camera while the
               shutter is open, whether the scene's motion blur is on or off (with blur on the stick goes with
               the camera during the exposure, so it is not drawn out twice). It lets through all but the share
               of its length that the drop fills, and that share is lit by the sky like a thing that light passes
               through: bright against the dark, darker than the sky. 'blur': balls that the renderer's shutter
               draws out (for a drop close to the lens or slow motion; it needs many samples)
    exposure   seconds a stick stands for (default: the scene's shutter / fps)
    clear      no drop nearer to the camera than this (metres), at any moment of the exposure
    shelter    objects in whose boxes no rain is: the closed volume a camera sits in (a room, a cabin), not a
               sheet of its roof. The box is the object's own bounding box and goes with the object as its keys
               move it (read at every frame when this is called: call it after the shelter has its motion). A
               drop is left out when any part of the streak it draws while the shutter is open would lie in
               the box, or nearer than `clear`
    far        True: add the sheets of far rain. They shine with the light of the sky near the horizon, read off
               the scene's world when this is called (a sky picture or one colour), as much as they hide; where the
               world cannot be read, or with far='lit', they are lit by the sky at render time, which costs
               several times more. visibility: the distance in metres at which the far rain has
               taken two thirds of the contrast (default by the rate: 8 mm/h 1,700 m, 25 mm/h 800 m; set 200 to
               400 for rain with mist and spray); far_reach, shells: how far out and how many sheets
    color, texture   what the veil scatters (white with a little blue) and how strongly streaks show in it
    backlight  0: the near drops are water and nothing else, and under an even sky they are as faint as real rain is
               (a 2 mm drop fills a hundredth of its streak). 5 to 20: they shine as rain does that a lamp lights
               from behind, which is how a film set makes rain seen; they then show against the dark and not
               against the sky
    Returns dict(object, sheets, count, min_mm, visibility). The drops are seen against the dark with light
    behind or beside them, as real rain is. Cost: cards/wet.md."""
    import bpy
    S = _kit('sim')
    t_begin = time.time()
    rain_mm_h = float(rain_mm_h) * (1.0 - _DRY[0])
    if rain_mm_h <= 0.0:                                        # a dry scene: no rain in the air
        _say('veil ' + name, t_begin, dry=True)
        return dict(object=None, sheets=[], count=0, min_mm=None, visibility=None)
    sc = bpy.context.scene
    camera = _obj(camera)
    fps = sc.render.fps / sc.render.fps_base
    f0, f1 = (sc.frame_start, sc.frame_end) if frames is None else (int(frames[0]), int(frames[1]))
    shelters = [_obj(sh) for sh in shelter]
    pos, Mc, sh_M = _camera_path(camera, f0, f1, fps, shelters)
    vel = np.gradient(pos, 1.0 / fps, axis=0) if len(pos) > 1 else np.zeros_like(pos)
    air = np.asarray(wind, float) - (np.asarray(speed, float) if speed is not None else 0.0)       # the rain's drift in the file
    L = 2.0 * float(reach)
    margin = 0.02                                               # at the very face of the box a drop is not shown
    # ---- the drops: how many, how large, how fast
    lam = 4.1 * max(float(rain_mm_h), 1e-3) ** -0.21
    d_min = 1.0
    n = rain_density(rain_mm_h, d_min) * L ** 3
    if n > max_count:
        d_min += math.log(n / max_count) / lam
        n = max_count
    n = int(n)
    rnd = np.random.default_rng([int(seed), 0x7665])
    p0 = rnd.uniform(0.0, L, (n, 3))
    dia = _diameters(rnd.uniform(0, 1, n), rain_mm_h, d_min)
    fall = fall_speed(dia)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    if n:
        me.vertices.foreach_set('co', p0.astype(np.float32).ravel())
        _point_attr(me, 'veil_fall', 'FLOAT', fall)
        _point_attr(me, 'veil_d', 'FLOAT', dia * 1e-3 * size)
        _point_attr(me, 'id', 'INT', np.arange(n))
    me.update()
    ob = bpy.data.objects.new(name, me)
    col = collection if collection is not None else sc.collection
    col.objects.link(ob)
    ob.visible_shadow = False
    ball = S._ico(name + '_ball', 0.5, col)
    ball.data.materials.append(_veil_material(name + '_drop', backlight, color, lens=True))
    stick = S._streak(name + '_stick', (0.0, 0.0, 1.0), 1.0, 0.5, col, sides=6)
    stick.data.materials.append(_veil_material(name + '_water', backlight, color))

    ng, gi, go = S._gn(name + '_nodes')
    blur_in = ng.interface.new_socket(name='Blur', in_out='INPUT', socket_type='NodeSocketBool')
    tm = ng.nodes.new('GeometryNodeInputSceneTime')
    cam = ng.nodes.new('GeometryNodeObjectInfo')
    cam.transform_space = 'ORIGINAL'
    cam.inputs['Object'].default_value = camera
    posn = ng.nodes.new('GeometryNodeInputPosition')
    # The renderer asks for the drops three times a frame while the shutter is open (as it opens, at the frame's
    # moment, as it closes). Which drops there are, and which copy of each is in the box, is decided for the
    # frame's moment and must hold for all three. So nothing that decides it is read at the moment of asking: the
    # camera's place and velocity and each shelter's place and axes are the frame's own, keyed and held (_held).
    # Read at the moment of asking, a shelter that travels has gone on by half an exposure's way and a camera
    # that data moves is not where its velocity says: a drop was then there at one of the three moments and not
    # at another, stood still for half the exposure and was drawn as a dash through the shelter.
    fref = S._m(ng, 'ROUND', tm.outputs['Frame'])
    dts = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', tm.outputs['Frame'], fref), fps)      # seconds from the frame's moment
    tref = S._m(ng, 'SUBTRACT', tm.outputs['Seconds'], dts)
    cv = _held(ng, 'WET camera velocity', vel, f0)              # the sticks need it too
    cam0 = _held(ng, 'WET camera place', pos, f0)
    # at frames the camera was not read at (a shot made longer afterwards) its place is its own, less its way
    live = S._vm(ng, 'SUBTRACT', cam.outputs['Location'], S._vm(ng, 'SCALE', cv, scale=dts))
    known = S._m(ng, 'MULTIPLY', S._m(ng, 'GREATER_THAN', tm.outputs['Frame'], f0 - 0.51), S._m(ng, 'LESS_THAN', tm.outputs['Frame'], f1 + 1.49))
    at = ng.nodes.new('GeometryNodeSwitch')
    at.input_type = 'VECTOR'
    ng.links.new(known, at.inputs[0])
    ng.links.new(live, at.inputs[1])
    ng.links.new(cam0, at.inputs[2])
    # a camera that stood when this was called is taken where it is (one that is given its motion afterwards
    # still has its rain round it, as before)
    cam_ref = at.outputs[0] if float(np.abs(pos - pos[0]).max()) > 1e-9 else live
    v_drop = S._xyz(ng, float(air[0]), float(air[1]), S._m(ng, 'SUBTRACT', float(air[2]), _named(ng, 'veil_fall')))
    free = S._vm(ng, 'ADD', posn.outputs['Position'], S._vm(ng, 'SCALE', v_drop, scale=tref))      # in a world without end
    wrap = ng.nodes.new('ShaderNodeVectorMath')                 # the copy of it that is in the box round the camera
    wrap.operation = 'WRAP'
    ng.links.new(S._vm(ng, 'SUBTRACT', free, cam_ref), wrap.inputs[0])
    wrap.inputs[1].default_value, wrap.inputs[2].default_value = (L / 2,) * 3, (-L / 2,) * 3
    local = wrap.outputs['Vector']
    sep = ng.nodes.new('ShaderNodeSeparateXYZ')
    ng.links.new(local, sep.inputs[0])
    far_face = S._m(ng, 'MAXIMUM', S._m(ng, 'MAXIMUM', S._m(ng, 'ABSOLUTE', sep.outputs[0]), S._m(ng, 'ABSOLUTE', sep.outputs[1])),
                    S._m(ng, 'ABSOLUTE', sep.outputs[2]))
    # ---- the way each drop goes past the camera while the shutter is open: the rain's velocity less the camera's
    past = S._vm(ng, 'SUBTRACT', v_drop, cv)
    if exposure is None:
        # The build resolves the contract shutter after shot.apply(). Stills turn
        # blur off but retain that shutter. A non-scripted driver follows it.
        value = ng.nodes.new('ShaderNodeValue').outputs[0]
        value.default_value = sc.render.motion_blur_shutter
        driver = value.driver_add('default_value').driver
        driver.type = 'AVERAGE'
        var = driver.variables.new()
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'SCENE'
        var.targets[0].id = sc
        var.targets[0].data_path = 'render.motion_blur_shutter'
        expo = S._m(ng, 'DIVIDE', value, fps)
        expo_now = max(float(sc.render.motion_blur_shutter), 0.5) / fps
    else:
        expo = expo_now = float(exposure)
    # What is drawn of a drop is its whole way in the exposure: a stick from its place along that way, or a ball
    # that the shutter draws out half of it before and half after its place. No part of that may lie nearer than
    # `clear` or in a shelter: a stick at 35 m/s is 0.7 m long, and one that begins outside ends inside.
    way = S._vm(ng, 'SCALE', past, scale=expo)
    begin = ng.nodes.new('GeometryNodeSwitch')
    begin.input_type = 'FLOAT'
    ng.links.new(gi.outputs['Blur'], begin.inputs[0])
    begin.inputs[1].default_value, begin.inputs[2].default_value = 0.0, -0.5
    a_end = S._vm(ng, 'ADD', local, S._vm(ng, 'SCALE', way, scale=begin.outputs[0]))
    t_near = S._m(ng, 'DIVIDE', S._m(ng, 'MULTIPLY', S._vm(ng, 'DOT_PRODUCT', a_end, way), -1.0),
                  S._m(ng, 'MAXIMUM', S._vm(ng, 'DOT_PRODUCT', way, way), 1e-12), clamp=True)
    nearest = S._vm(ng, 'ADD', a_end, S._vm(ng, 'SCALE', way, scale=t_near))
    gone = S._m(ng, 'MAXIMUM', S._m(ng, 'GREATER_THAN', far_face, L / 2 - margin), S._m(ng, 'LESS_THAN', S._vm(ng, 'LENGTH', nearest), float(clear)))
    world_ref = S._vm(ng, 'ADD', local, cam_ref)
    go_on = ng.nodes.new('GeometryNodeSwitch')                  # a stick is the whole streak already: it keeps its place
    go_on.input_type = 'VECTOR'                                 # from the camera while the shutter is open, whatever
    ng.links.new(gi.outputs['Blur'], go_on.inputs[0])           # the camera does between its keys; a ball goes its own way
    ng.links.new(S._vm(ng, 'ADD', local, cam.outputs['Location']), go_on.inputs[1])
    ng.links.new(S._vm(ng, 'ADD', world_ref, S._vm(ng, 'SCALE', v_drop, scale=dts)), go_on.inputs[2])
    world = go_on.outputs[0]
    pads = []
    for k, sh in enumerate(shelters):                           # no rain inside what shelters
        rel = sh_M[k][:, :3, 3] - pos                           # the shelter's origin from the camera, at each frame
        inv = np.linalg.inv(sh_M[k][:, :3, :3])                 # from the world's axes to the shelter's own
        o = _held(ng, 'WET shelter %d place' % k, rel, f0)
        own = [_held(ng, 'WET shelter %d axis %d' % (k, i), inv[:, i, :], f0) for i in range(3)]
        bb = np.array([list(c) for c in sh.bound_box])
        mid, half = (bb.min(0) + bb.max(0)) / 2, (bb.max(0) - bb.min(0)) / 2
        # The box is made larger by what the shelter moves against the camera in half an exposure (nothing where
        # both ride on one carrier) and by a hand's breadth for what turns and shakes between the keys.
        v_rel = np.gradient(rel, 1.0 / fps, axis=0) if len(rel) > 1 else np.zeros_like(rel)
        pad = 0.05 + float(np.linalg.norm(v_rel, axis=1).max()) * expo_now / 2
        pads.append(pad)
        grow = pad * np.linalg.norm(inv[0], axis=1)             # in the shelter's own units
        from_o = S._vm(ng, 'SUBTRACT', a_end, o)
        enter = leave = None
        for i in range(3):                                      # the stick against the three pairs of faces
            q = S._m(ng, 'SUBTRACT', S._vm(ng, 'DOT_PRODUCT', own[i], from_o), float(mid[i]))
            dd = S._vm(ng, 'DOT_PRODUCT', own[i], way)
            dd = S._m(ng, 'ADD', dd, S._m(ng, 'MULTIPLY', S._m(ng, 'LESS_THAN', S._m(ng, 'ABSOLUTE', dd), 1e-9), 2e-9))     # never nothing
            h = float(half[i] + grow[i])
            t1 = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', -h, q), dd)
            t2 = S._m(ng, 'DIVIDE', S._m(ng, 'SUBTRACT', h, q), dd)
            lo, hi = S._m(ng, 'MINIMUM', t1, t2), S._m(ng, 'MAXIMUM', t1, t2)
            enter = lo if enter is None else S._m(ng, 'MAXIMUM', enter, lo)
            leave = hi if leave is None else S._m(ng, 'MINIMUM', leave, hi)
        inside = S._m(ng, 'MULTIPLY', S._m(ng, 'MULTIPLY', S._m(ng, 'LESS_THAN', enter, leave), S._m(ng, 'GREATER_THAN', leave, 0.0)),
                      S._m(ng, 'LESS_THAN', enter, 1.0))
        gone = S._m(ng, 'MAXIMUM', gone, inside)
    put = ng.nodes.new('GeometryNodeSetPosition')
    # Both fields read the original Position. Culling after movement would advance
    # the rain a second time for the shelter, camera clearance and wrap tests.
    cut = ng.nodes.new('GeometryNodeDeleteGeometry')
    cut.domain = 'POINT'
    ng.links.new(gi.outputs[0], cut.inputs['Geometry'])
    ng.links.new(gone, cut.inputs['Selection'])
    ng.links.new(cut.outputs['Geometry'], put.inputs['Geometry'])
    ng.links.new(world, put.inputs['Position'])
    length = S._m(ng, 'MULTIPLY', S._vm(ng, 'LENGTH', past), expo)
    d = _named(ng, 'veil_d')
    share = ng.nodes.new('GeometryNodeStoreNamedAttribute')     # how much of its streak a drop fills: 1 for a ball
    share.data_type, share.domain = 'FLOAT', 'POINT'
    share.inputs['Name'].default_value = 'veil_a'
    ng.links.new(put.outputs['Geometry'], share.inputs['Geometry'])
    sw_a = ng.nodes.new('GeometryNodeSwitch')
    sw_a.input_type = 'FLOAT'
    ng.links.new(gi.outputs['Blur'], sw_a.inputs[0])
    ng.links.new(S._m(ng, 'DIVIDE', S._m(ng, 'MULTIPLY', d, 0.785), S._m(ng, 'MAXIMUM', length, 1e-4), clamp=True), sw_a.inputs[1])
    sw_a.inputs[2].default_value = 1.0
    ng.links.new(sw_a.outputs[0], share.inputs['Value'])
    balls = ng.nodes.new('GeometryNodeInstanceOnPoints')
    ball_info = ng.nodes.new('GeometryNodeObjectInfo')
    ball_info.inputs['Object'].default_value = ball
    ball_info.inputs['As Instance'].default_value = True
    ng.links.new(share.outputs['Geometry'], balls.inputs['Points'])
    ng.links.new(ball_info.outputs['Geometry'], balls.inputs['Instance'])
    ng.links.new(S._xyz(ng, d, d, S._m(ng, 'MULTIPLY', d, 0.85)), balls.inputs['Scale'])            # a falling drop is a little flat
    sticks = ng.nodes.new('GeometryNodeInstanceOnPoints')
    stick_info = ng.nodes.new('GeometryNodeObjectInfo')
    stick_info.inputs['Object'].default_value = stick
    stick_info.inputs['As Instance'].default_value = True
    along = ng.nodes.new('FunctionNodeAlignRotationToVector')
    along.axis = 'Z'
    ng.links.new(past, along.inputs['Vector'])
    ng.links.new(share.outputs['Geometry'], sticks.inputs['Points'])
    ng.links.new(stick_info.outputs['Geometry'], sticks.inputs['Instance'])
    ng.links.new(along.outputs[0], sticks.inputs['Rotation'])
    ng.links.new(S._xyz(ng, d, d, length), sticks.inputs['Scale'])
    pick = ng.nodes.new('GeometryNodeSwitch')
    pick.input_type = 'GEOMETRY'
    ng.links.new(gi.outputs['Blur'], pick.inputs[0])
    ng.links.new(sticks.outputs['Instances'], pick.inputs[1])
    ng.links.new(balls.outputs['Instances'], pick.inputs[2])
    ng.links.new(pick.outputs[0], go.inputs[0])
    mod = ob.modifiers.new('WET_veil', 'NODES')
    mod.node_group = ng
    # sticks, whether the renderer blurs motion or not: a streak drawn as one thing takes the sky's light at every
    # sample, a small ball that the shutter draws out is hit by one sample in a hundred and is lost in the noise.
    # 'blur' asks for the balls all the same (a drop close to the lens, slow motion)
    mod[blur_in.identifier] = streaks == 'blur'
    held = _hold(ng)
    ob['wet_layer'] = 'rain'
    _see_through(sc, 'rain ' + name, 4)                         # a ray seldom goes through more than two sticks

    # ---- far rain: sheets that go with the camera
    sheets, vis = [], None
    glow = _sky_light(sc) if far and far != 'lit' else None
    if far:
        _see_through(sc, 'far ' + name, shells)                 # each sheet takes one, also from a ray straight to the sky
        vis = float(visibility) if visibility else 1.1 / (0.00018 * max(float(rain_mm_h), 0.1) ** 0.63)       # two thirds gone: beta d = 1.1
        beta = 1.1 / vis
        edges = float(reach) * (far_reach / float(reach)) ** (np.arange(shells + 1) / float(shells))
        tx, ty = math.tan(camera.data.angle_x / 2) * 1.6, math.tan(camera.data.angle_y / 2) * 1.6
        R = Mc[:3, :3] / np.linalg.norm(Mc[:3, 0])
        mean_past = air + np.array([0.0, 0.0, -6.5]) - vel.mean(0)                  # how the rain goes past the camera, on the whole
        sx, sy = float(mean_past @ R[:, 0]), float(mean_past @ R[:, 1])
        lean = math.atan2(sx, -sy) if abs(sx) + abs(sy) > 1e-6 else 0.0             # the streaks' slope in the picture
        for i in range(shells):
            dist = math.sqrt(edges[i] * edges[i + 1])
            a = 1.0 - math.exp(-beta * (edges[i + 1] - edges[i]))
            sm = bpy.data.meshes.new('%s_far_%02d' % (name, i))
            sm.from_pydata([(-tx * dist, -ty * dist, -dist), (tx * dist, -ty * dist, -dist), (tx * dist, ty * dist, -dist), (-tx * dist, ty * dist, -dist)],
                           [], [(0, 1, 2, 3)])
            sm.update()
            sm.materials.append(_shell_material('%s_far_%02d' % (name, i), a, lean, 2.2 * math.hypot(sx, sy) / (2.0 * ty * dist), color,
                                                texture * min(1.0, 30.0 / dist + 0.25), seed + i * 3.7, glow))
            so = bpy.data.objects.new(sm.name, sm)
            col.objects.link(so)
            so.parent = camera
            so.visible_shadow = so.visible_diffuse = so.visible_glossy = False      # it is seen, it lights nothing
            so['wet_layer'] = 'far'
            sheets.append(so)
    _say('veil ' + name, t_begin, drops=n, from_mm=round(d_min, 2), box_m=round(L, 1), camera_m_s=round(float(np.linalg.norm(vel, axis=1).max()), 1),
         streaks=streaks, sheets=len(sheets), visibility_m=round(vis) if vis else None, shelters=len(shelters),
         shelter_pad_m=round(max(pads), 3) if pads else None, held_curves=held)
    return dict(object=ob, sheets=sheets, count=n, min_mm=round(d_min, 2), visibility=vis)
