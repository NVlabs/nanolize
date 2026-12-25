# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Manufactured detail for any working interior, as one-line calls that look right at 30 cm. Blender 4.5, bpy + numpy.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from fitout import parts

A place that people work in is held together by fasteners, its wires go somewhere and are tied down, its tubes are
welded to each other, its straps have stitching and a buckle. Leave these out and reviewers say "a clean model, not
a place". Read `~/kit/cards/fitout.md` for how many of them a real place has; then call:

Fasteners   bolt  screw  rivet  nut  washer  quarter_turn  clip        one part, real size ('M6', '1/4', see SIZES)
            fasten(panel, 'edge', size='M5', head='button')            a row, a ring, the corners: as instances
Frames      tube_frame(nodes, members, diameter, feet=, gussets=, tabs=)   coped joints, weld beads, heat tint
            on_tube  tube_clamp  padding  bracket  plate  sheet        what is clamped or sleeved on; folded and pressed sheet
Lines       cable  hose  loom  pipe  (via(kind, at) for a clip)        hang between clips, keep a bend radius, real ends
            on_frame  tie                                               ties along a tube; a cable tie with its tail
Soft goods  strap  buckle  seam  zipper  hook_loop  pad  net  cover    webbing, stitching, hardware, foam, cloth
Stock       stock(kind)                                                 handles, latches, hinges, struts, bottles, knobs ...

Rules that hold for every part: sizes are metres and real; no edge is a razor edge (chamfers are in the mesh, the
normals are weighted, no modifier is needed); a part made twice with the same numbers shares one mesh (a line, a
strap and a frame are each their own); every real material has its own slot and a material with a fixed name (`material(kind)`: FIT_zinc, FIT_rubber ...), so that
`fitout.wear` can age it and you can swap it (`swap('zinc', my_material)`); every object carries `fit_tris`, the
triangles it costs. What a call makes is meshes, node trees and keys: nothing needs Python at render time.
For parts placed with at and normal, turn is in degrees. The turn switch of fasten is a boolean.
The larger calls print one line that starts with `FITOUT`; a line `FITOUT WARNING` says that the places you gave
cannot be fitted as asked. After calling one, LOOK at a crop.
"""
import hashlib
import json
import math
import random
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

_warn = sys.modules['compose_warn'].printer('fitout') if 'compose_warn' in sys.modules else print
PREFIX = 'FIT_'
COLLECTION = None           # where new parts are linked when a call gives no collection (None: the scene's own)
NAMES = ''                  # put before the name of every object a call adds: its own, its clips and bolts, hidden instance sources
QUIET = False
_MM = .001
_IN = .0254

# ------------------------------------------------------------------ sizes
# Millimetres, from the standards a parts catalogue quotes: thread and coarse pitch; hexagon head across flats and
# height (ISO 4017); socket cap head diameter and key (ISO 4762; the head is as high as the thread is thick);
# button head diameter, height and key (ISO 7380); countersunk head diameter (ISO 10642, 90 degrees); nut across
# flats and height (ISO 4032), height of the nylon-insert nut (ISO 7040); plain washer bore, diameter, thickness
# (ISO 7089).
_METRIC = {
    'M3': (3, .5, 5.5, 2.0, 5.5, 2.5, 5.7, 1.65, 2.0, 6.72, 5.5, 2.4, 4.0, (3.2, 7, .5)),
    'M4': (4, .7, 7.0, 2.8, 7.0, 3.0, 7.6, 2.2, 2.5, 8.96, 7.0, 3.2, 5.0, (4.3, 9, .8)),
    'M5': (5, .8, 8.0, 3.5, 8.5, 4.0, 9.5, 2.75, 3.0, 11.2, 8.0, 4.7, 5.0, (5.3, 10, 1.0)),
    'M6': (6, 1.0, 10.0, 4.0, 10.0, 5.0, 10.5, 3.3, 4.0, 13.44, 10.0, 5.2, 6.0, (6.4, 12, 1.6)),
    'M8': (8, 1.25, 13.0, 5.3, 13.0, 6.0, 14.0, 4.4, 5.0, 17.92, 13.0, 6.8, 8.0, (8.4, 16, 1.6)),
    'M10': (10, 1.5, 16.0, 6.4, 16.0, 8.0, 17.5, 5.5, 6.0, 22.4, 16.0, 8.4, 10.0, (10.5, 20, 2.0)),
    'M12': (12, 1.75, 18.0, 7.5, 18.0, 10.0, 21.0, 6.6, 8.0, 26.88, 18.0, 10.8, 12.0, (13.0, 24, 2.5)),
}
# Inches, unified coarse threads (ASME B18.2.1, B18.3, B18.6.3, B18.2.2, SAE washers): the same columns, with
# the pitch given as threads per inch.
_INCH = {
    '#6': (.138, 32, .25, .093, .226, 7 / 64, .262, .073, 5 / 64, .307, 5 / 16, .109, .171, (.156, .375, .049)),
    '#8': (.164, 32, .25, .110, .270, 9 / 64, .312, .087, 3 / 32, .359, 11 / 32, .125, .197, (.188, .438, .049)),
    '#10': (.190, 24, .3125, .120, .312, 5 / 32, .361, .101, 1 / 8, .411, 3 / 8, .125, .236, (.219, .5, .049)),
    '1/4': (.25, 20, .4375, .163, .375, 3 / 16, .437, .132, 5 / 32, .531, 7 / 16, .219, .312, (.281, .625, .065)),
    '5/16': (.3125, 18, .5, .211, .469, 1 / 4, .547, .166, 3 / 16, .656, 1 / 2, .266, .359, (.344, .688, .065)),
    '3/8': (.375, 16, .5625, .243, .5625, 5 / 16, .656, .199, 7 / 32, .781, 9 / 16, .328, .453, (.406, .812, .065)),
    '7/16': (.4375, 14, .625, .291, .656, 3 / 8, .75, .232, 1 / 4, .844, 11 / 16, .375, .5, (.469, .922, .065)),
    '1/2': (.5, 13, .75, .323, .75, 3 / 8, .875, .265, 5 / 16, .937, 3 / 4, .4375, .609, (.531, 1.062, .095)),
}
_COLS = ('d', 'pitch', 'hex_af', 'hex_h', 'cap_d', 'cap_key', 'button_d', 'button_h', 'button_key', 'csk_d', 'nut_af',
         'nut_h', 'nyloc_h')
SIZES = {}
for _k, _r in _METRIC.items():
    SIZES[_k] = dict(zip(_COLS, [x * _MM for x in _r[:13]]), washer=tuple(x * _MM for x in _r[13]))
for _k, _r in _INCH.items():
    SIZES[_k] = dict(zip(_COLS, [x * _IN for x in _r[:13]]), washer=tuple(x * _IN for x in _r[13]))
    SIZES[_k]['pitch'] = _IN / _r[1]
# Blind (pop) rivets: body, head diameter, head height, in metres.
RIVETS = {'2.4': (.0024, .005, .0008), '3.2': (.0032, .0065, .0011), '4.0': (.004, .008, .0014),
          '4.8': (.0048, .0095, .0016), '6.4': (.0064, .013, .0021)}
RIVETS.update({'3/32': RIVETS['2.4'], '1/8': RIVETS['3.2'], '5/32': RIVETS['4.0'], '3/16': RIVETS['4.8'], '1/4': RIVETS['6.4']})

COLORS = {'red': (.42, .018, .014), 'blue': (.02, .07, .36), 'black': (.012, .012, .013), 'white': (.78, .78, .75),
          'grey': (.22, .23, .24), 'yellow': (.72, .46, .02), 'green': (.03, .22, .05), 'orange': (.75, .20, .02),
          'brown': (.17, .08, .035), 'violet': (.16, .04, .30), 'pink': (.70, .25, .30), 'natural': (.74, .71, .60),
          'silver': (.55, .56, .57), 'olive': (.13, .14, .06), 'tan': (.48, .36, .22), 'navy': (.015, .025, .09)}
WIRE_COLORS = ('red', 'black', 'blue', 'yellow', 'green', 'white', 'orange', 'brown', 'violet', 'grey', 'pink')


def size(name):
    """The row of SIZES for 'M6', '1/4', '#10' ...: thread, pitch, head and nut sizes in metres."""
    if name not in SIZES:
        raise KeyError('no fastener size %r; sizes: %s' % (name, ', '.join(SIZES)))
    return SIZES[name]


def _say(what, **kw):
    if not QUIET:
        print('FITOUT %s  %s' % (what, '  '.join('%s=%s' % (k, ('%.4g' % v) if isinstance(v, float) else v) for k, v in kw.items())))


# ------------------------------------------------------------------ small geometry
def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def _perp(t):
    """A unit vector at right angles to t (stable: uses the world axis t is least along)."""
    t = _unit(t)
    a = np.zeros(3)
    a[int(np.argmin(np.abs(t)))] = 1.0
    return _unit(np.cross(t, a))


def _basis(z, x=None):
    """A 3 x 3 matrix whose columns are x, y, z: z as given, x as near to the hint as it can be. Without a hint
    a part keeps the world's X on a floor or ceiling, and stands with its Y upwards on a wall."""
    z = _unit(z)
    if x is None:                                                   # on a floor X stays X; on a wall Y is up
        x = np.cross((0.0, 0.0, 1.0), z) if abs(z[2]) < .99 else np.array([1.0, 0.0, 0.0])
    x = np.asarray(x, float)
    x = x - z * float(np.dot(x, z))
    if np.linalg.norm(x) < 1e-9:
        x = _perp(z)
    x = _unit(x)
    return np.stack([x, np.cross(z, x), z], 1)


def _mat4(R=None, t=(0, 0, 0)):
    M = Matrix.Identity(4)
    if R is not None:
        for i in range(3):
            for j in range(3):
                M[i][j] = float(R[i][j])
    M.translation = Vector([float(c) for c in t])
    return M


def _ring(r, z, n, phase=0.0, angles=None):
    """n points of a ring round the Z axis: r and z are numbers or arrays of n."""
    a = (np.arange(n) * (2 * math.pi / n) + phase) if angles is None else np.asarray(angles, float)
    r, z = np.broadcast_to(np.asarray(r, float), (n,)), np.broadcast_to(np.asarray(z, float), (n,))
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


def _poly_r(n, sides, across_flats, phase=0.0):
    """Radius of a regular polygon at n even angles (corners fall on points when n is a multiple of sides)."""
    a = np.arange(n) * (2 * math.pi / n) + phase
    w = math.pi / sides
    return (across_flats / 2) / np.cos(((a + w) % (2 * w)) - w)


def _arms(n, arms, length, width):
    """Angles and radii of a cross or a slot (`arms` 4 or 2) seen from above: n points, placed on its corners."""
    per = n // arms
    tip = math.atan2(width, length)
    half = math.pi / arms
    inner = (width / 2) / math.sin(half) if arms > 2 else width / 2
    ang, rad = [], []
    for k in range(arms):
        base = k * 2 * half
        local = [(-half, inner), (-tip, math.hypot(length, width) / 2), (0, length / 2), (tip, math.hypot(length, width) / 2)]
        if per < 4:                                                # too few points for the arm's corners
            local = [local[0], local[1], local[3]] if per == 3 else [local[0], local[2]]
        extra = per - len(local)                                   # more points along the two sides of the arm
        pts = [local[0]]
        for e in range(extra // 2):
            f = (e + 1) / (extra // 2 + 1)
            a = -half + (half - tip) * f
            pts.append((a, (width / 2) / abs(math.sin(a))))
        pts += local[1:]
        for e in range(extra - extra // 2):
            f = (e + 1) / (extra - extra // 2 + 1)
            a = tip + (half - tip) * f
            pts.append((a, (width / 2) / abs(math.sin(a))))
        for a, r in pts:
            ang.append(base + a)
            rad.append(r)
    ang, rad = np.array(ang), np.array(rad)
    k0 = int(np.argmin(np.abs(ang)))                                # start where a plain ring starts, so that the
    return np.roll(ang, -k0), np.roll(rad, -k0)                     # faces between the two are not twisted


def _arc(c, r, a0, a1, n):
    """n + 1 points (2D) of an arc about c from angle a0 to a1."""
    a = np.linspace(a0, a1, n + 1)
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)


def _lengths(P):
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])


def _resample(P, n=None, step=None):
    """A polyline at even spacing: n points, or one every `step` metres."""
    P = np.asarray(P, float)
    L = _lengths(P)
    if n is None:
        n = max(2, int(round(L[-1] / max(step, 1e-6))) + 1)
    s = np.linspace(0, L[-1], n)
    return np.stack([np.interp(s, L, P[:, k]) for k in range(P.shape[1])], 1)


def _frames(P, normal=None, closed=False):
    """Tangent, normal and binormal along a polyline, carried along without twist (T = N x B)."""
    P = np.asarray(P, float)
    n = len(P)
    if closed:
        T = _unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = np.empty_like(P)
        T[1:-1] = P[2:] - P[:-2]
        T[0], T[-1] = P[1] - P[0], P[-1] - P[-2]
        T = _unit(T)
    N = np.empty_like(P)
    n0 = _perp(T[0]) if normal is None else np.asarray(normal, float)
    n0 = n0 - T[0] * np.dot(n0, T[0])
    N[0] = _unit(n0) if np.linalg.norm(n0) > 1e-9 else _perp(T[0])
    for i in range(1, n):
        v = N[i - 1] - T[i] * np.dot(N[i - 1], T[i])
        N[i] = _unit(v) if np.linalg.norm(v) > 1e-9 else _perp(T[i])
    if closed and n > 2:                                            # spread the twist left over at the seam
        v = N[-1] - T[0] * np.dot(N[-1], T[0])
        ang = math.atan2(float(np.dot(np.cross(_unit(v), N[0]), T[0])), float(np.dot(_unit(v), N[0])))
        for i in range(n):
            a = ang * i / n
            N[i] = N[i] * math.cos(a) + np.cross(T[i], N[i]) * math.sin(a)
    return T, N, np.cross(T, N)


def _circumradius(P):
    """Radius through each triple. Collinear points can also double back, a zero-radius fold."""
    a, b, c = P[:-2], P[1:-1], P[2:]
    la, lb, lc = np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(c - a, axis=1)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(area > 1e-14, la * lb * lc / (4 * area), np.where(lc < np.maximum(la, lb), 0., np.inf))


# ------------------------------------------------------------------ meshes
class _B:
    """Collects the vertices and faces of one mesh. Faces carry a material kind; vertices may carry UVs (metres
    along, a share or metres across) and float attributes."""

    def __init__(self):
        self.V, self.U, self.F, self.slots, self.n, self.A = [], [], [], [], 0, {}
        self.deg = {}                                                # face group -> its own smoothing angle

    def slot(self, mat):
        if mat not in self.slots:
            self.slots.append(mat)
        return self.slots.index(mat)

    def add(self, verts, faces, mat='zinc', uv=None, flip=False):
        verts = np.asarray(verts, float).reshape(-1, 3)
        base, s = self.n, self.slot(mat)
        self.V.append(verts)
        self.U.append(np.zeros((len(verts), 2)) if uv is None else np.asarray(uv, float).reshape(-1, 2))
        self.n += len(verts)
        if isinstance(faces, np.ndarray):
            groups = [faces] if len(faces) else []
        else:
            by = {}
            for f in faces:
                by.setdefault(len(f), []).append(f)
            groups = [np.array(g) for g in by.values()]
        for g in groups:
            g = g.astype(np.int64) + base
            self.F.append((g[:, ::-1] if flip else g, s))
        return base

    def grid(self, P, mat='zinc', wrap_u=False, wrap_v=False, uv=None, flip=False):
        """Quads between the neighbours of P[i, j]. The face normal is dP/di x dP/dj."""
        nu, nv = P.shape[:2]
        I, J = np.meshgrid(np.arange(nu if wrap_u else nu - 1), np.arange(nv if wrap_v else nv - 1), indexing='ij')
        I, J = I.ravel(), J.ravel()
        I1, J1 = (I + 1) % nu, (J + 1) % nv
        q = np.stack([I * nv + J, I1 * nv + J, I1 * nv + J1, I * nv + J1], 1)
        return self.add(P.reshape(-1, 3), q, mat, None if uv is None else np.asarray(uv).reshape(-1, 2), flip)

    def stack(self, rings, mat='zinc', start='fan', end='fan', flip=False, closed=False):
        """Rings of equal count laid one after another (a turned or pressed shape). Listed from the top centre
        outwards, down the outside and back in underneath, with the angle running counter-clockwise, the faces
        look outwards. start / end: 'fan' closes the ring to its centre, 'open' leaves it. closed joins the last
        ring to the first (a body with a bore)."""
        R = np.stack([np.asarray(r, float) for r in rings])
        base = self.grid(R, mat, wrap_u=closed, wrap_v=True, flip=flip)
        n = R.shape[1]
        if not closed:
            for which, ring in ((start, 0), (end, len(R) - 1)):
                if which != 'fan':
                    continue
                c = self.add(R[ring].mean(0)[None], [], mat)
                j = np.arange(n)
                a, b = base + ring * n + j, base + ring * n + (j + 1) % n
                tri = np.stack([np.full(n, c), a, b], 1) if ring == 0 else np.stack([np.full(n, c), b, a], 1)
                self.F.append((tri[:, ::-1] if flip else tri, self.slot(mat)))
        return base

    def sweep(self, P, sec, mat='zinc', normal=None, closed=False, caps=True, scale=None, frames=None, uv=True, v_m=None,
              sec_open=False, soft=None):
        """A section (k points in the plane across the path: x along the normal, y along the binormal, counter-
        clockwise) carried along the polyline P. scale: one number or (x, y) per point of P. UVs: u is the length
        along P in metres, v the share round the section (or metres across when v_m is given). soft: the angle
        below which the sides shade as one round skin (a wire of five sides must not look like a pencil)."""
        P = np.asarray(P, float)
        sec = np.asarray(sec, float)
        T, N, Bn = frames if frames is not None else _frames(P, normal, closed)
        k, n = len(sec), len(P)
        sc = np.ones((n, 2)) if scale is None else np.broadcast_to(np.asarray(scale, float).reshape(n, -1), (n, 2))
        G = P[:, None, :] + (sec[None, :, 0] * sc[:, 0:1])[:, :, None] * N[:, None, :] + (sec[None, :, 1] * sc[:, 1:2])[:, :, None] * Bn[:, None, :]
        u = _lengths(P)
        vv = np.linspace(0, 1, k + (0 if sec_open else 1)) if v_m is None else np.asarray(v_m, float)
        if not sec_open:                                             # repeat the first column so that v runs 0..1
            G = np.concatenate([G, G[:, :1]], 1)
        if closed:
            G = np.concatenate([G, G[:1]], 0)
            u = np.concatenate([u, [u[-1] + np.linalg.norm(P[0] - P[-1])]])
        UV = np.stack(np.broadcast_arrays(u[:, None], vv[None, :]), 2) if uv else None
        base = self.grid(G, mat, uv=UV, flip=True)
        if soft:
            self.deg[len(self.F) - 1] = soft
        if caps and not closed and not sec_open:
            for ring, rev in ((0, True), (n - 1, False)):
                c = self.add(G[ring, :k].mean(0)[None], [], mat)
                j = np.arange(k)
                a, b = base + ring * (k + 1) + j, base + ring * (k + 1) + j + 1
                self.F.append((np.stack([np.full(k, c), b, a], 1) if rev else np.stack([np.full(k, c), a, b], 1), self.slot(mat)))
        return base

    def join(self, other, M=None):
        """Take over another builder's geometry, moved by the 4 x 4 matrix M."""
        base = self.n
        for V, U in zip(other.V, other.U):
            if M is not None:
                Mn = np.array(M)
                V = V @ Mn[:3, :3].T + Mn[:3, 3]
            self.V.append(V)
            self.U.append(U)
        for i, (g, s) in enumerate(other.F):
            if i in other.deg:
                self.deg[len(self.F)] = other.deg[i]
            self.F.append((g + base, self.slot(other.slots[s])))
        for name, items in other.A.items():
            self.A.setdefault(name, []).extend((b0 + base, arr) for b0, arr in items)
        self.n += other.n
        return base

    def attr(self, name, base, values):
        self.A.setdefault(name, []).append((base, np.asarray(values, float)))

    def mesh(self, name, sharp=50.0):
        me = bpy.data.meshes.new(name)
        try:
            return self._populate(me, sharp)
        except Exception:
            # A following region must never retrieve an unfinished mesh by name.
            bpy.data.meshes.remove(me)
            raise

    def _populate(self, me, sharp):
        co = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        me.vertices.add(len(co))
        me.vertices.foreach_set('co', co.ravel())
        if self.F:
            loops = np.concatenate([g.ravel() for g, _ in self.F])
            totals = np.concatenate([np.full(len(g), g.shape[1]) for g, _ in self.F])
            starts = np.concatenate([[0], np.cumsum(totals)[:-1]])
            me.loops.add(len(loops))
            me.loops.foreach_set('vertex_index', loops.astype(np.int32))
            me.polygons.add(len(totals))
            me.polygons.foreach_set('loop_start', starts.astype(np.int32))
            try:
                me.polygons.foreach_set('loop_total', totals.astype(np.int32))
            except (AttributeError, RuntimeError, TypeError):
                pass                                                 # read-only where the offsets say it all
            me.polygons.foreach_set('material_index', np.concatenate([np.full(len(g), s) for g, s in self.F]).astype(np.int32))
            me.polygons.foreach_set('use_smooth', np.ones(len(totals), bool))
            me.update(calc_edges=True)
            uv = np.concatenate(self.U)
            if np.any(uv):
                me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv[loops].ravel())
            me['fit_tris'] = int((totals - 2).sum())
        for aname, items in self.A.items():
            val = np.zeros(len(co))
            for base, arr in items:
                val[base:base + len(arr)] = arr
            me.attributes.new(aname, 'FLOAT', 'POINT').data.foreach_set('value', val.astype(np.float32))
        for m in self.slots:
            me.materials.append(m if isinstance(m, bpy.types.Material) else material(*((m,) if isinstance(m, str) else m)))
        if self.F:
            soft = np.concatenate([np.full(len(g), self.deg.get(i, sharp)) for i, (g, _) in enumerate(self.F)]) if self.deg else None
            _normals(me, sharp, soft)
        return me


def _normals(me, deg=50.0, soft=None):
    """Corner normals weighted by face area, smoothed only across edges flatter than `deg`: a chamfer then shades
    as a rounded edge and the large face beside it stays flat, with no modifier on any object. soft: an angle
    per face where some faces (the sides of a thin wire) must shade round across steeper edges."""
    nl, npoly, nv = len(me.loops), len(me.polygons), len(me.vertices)
    lv = np.empty(nl, np.int32)
    me.loops.foreach_get('vertex_index', lv)
    lt = np.empty(npoly, np.int32)
    me.polygons.foreach_get('loop_total', lt)
    fn = np.empty(npoly * 3, np.float32)
    me.polygons.foreach_get('normal', fn)
    fn = fn.reshape(-1, 3).astype(float)
    fa = np.empty(npoly, np.float32)
    me.polygons.foreach_get('area', fa)
    fa = fa.astype(float) + 1e-14
    lf = np.repeat(np.arange(npoly), lt)
    order = np.argsort(lv, kind='stable')
    sv = lv[order]
    first = np.searchsorted(sv, np.arange(nv))
    K = int(np.bincount(lv, minlength=nv).max())
    pad = np.full((nv, K), -1, np.int64)
    pad[sv, np.arange(nl) - first[sv]] = lf[order]
    out = np.empty((nl, 3))
    cos_f = np.full(npoly, math.cos(math.radians(deg))) if soft is None else np.cos(np.radians(np.asarray(soft, float)))
    step = max(1000, 4000000 // max(K, 1))
    for a in range(0, nl, step):
        cand = pad[lv[a:a + step]]
        cn = fn[cand]
        w = fa[cand] * (cand >= 0) * (np.einsum('ckj,cj->ck', cn, fn[lf[a:a + step]]) > cos_f[lf[a:a + step]][:, None])
        out[a:a + step] = np.einsum('ck,ckj->cj', w, cn)
    out = _unit(out)
    if hasattr(me, 'set_sharp_from_angle'):
        me.set_sharp_from_angle(angle=math.radians(deg))
    me.normals_split_custom_set(out.tolist())


def _name(kind, *args):
    return PREFIX + kind + '_' + hashlib.md5(repr(args).encode()).hexdigest()[:10]


def _shared(kind, args, make, sharp=50.0):
    """The mesh of a part with these numbers: built once per file, then found by its name."""
    name = _name(kind, *args)
    me = bpy.data.meshes.get(name)
    if me is None:
        me = make().mesh(name, sharp)
    return me


def _nm(name):
    return name if not NAMES or name.startswith(NAMES) else NAMES + name


def _coll(collection=None):
    return collection or COLLECTION or bpy.context.scene.collection


def _obj(name, me, collection=None, location=None, normal=None, turn=0.0, parent=None, matrix=None):
    ob = bpy.data.objects.new(_nm(name), me)
    _coll(collection).objects.link(ob)
    if matrix is not None:
        ob.matrix_world = matrix
    else:
        if normal is not None or turn:
            R = _basis(normal if normal is not None else (0, 0, 1))
            ob.rotation_euler = (_mat4(R) @ Matrix.Rotation(math.radians(turn), 4, 'Z')).to_euler()
        if location is not None:
            ob.location = [float(c) for c in location]
    if parent is not None:
        _child(ob, parent)
    if me is not None and 'fit_tris' in me:
        ob['fit_tris'] = me['fit_tris']
    return ob


def _child(ob, parent):
    """Parent without moving: the child keeps its place in the world."""
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    ob.matrix_world = mw
    return ob


def tris(objs):
    """Triangles of the given parts and of everything parented to them (instances counted once per copy)."""
    total = 0
    for o in (objs if isinstance(objs, (list, tuple, set)) else [objs]):
        total += int(o.get('fit_tris', 0)) + tris(list(o.children))
    return total


def _place(ob, at=None, normal=None, turn=0.0):
    """Common placing arguments of the part functions."""
    if normal is not None or turn:
        ob.rotation_euler = (_mat4(_basis(normal if normal is not None else (0, 0, 1))) @ Matrix.Rotation(math.radians(turn), 4, 'Z')).to_euler()
    if at is not None:
        ob.location = [float(c) for c in at]
    return ob


# ------------------------------------------------------------------ materials
_SWAP = {}


def swap(kind, mat, color=None):
    """Use your own material wherever parts would make `kind` (and that colour of it): call before the parts."""
    _SWAP[_mat_name(kind, color)] = mat
    return mat


def _rgb(color):
    return COLORS[color] if isinstance(color, str) else tuple(float(c) for c in color[:3])


def _mat_name(kind, color=None):
    if color is None:
        return PREFIX + kind
    if isinstance(color, str):
        # A tinted zinc and the zinc_yellow finish are distinct materials.
        sep = '__' if kind + '_' + color in _KINDS else '_'
        return PREFIX + kind + sep + color
    return PREFIX + kind + '_' + ''.join('%02x' % int(max(0, min(1, c)) ** (1 / 2.2) * 255 + .5) for c in color[:3])


class _N:
    """Short hand for writing a node tree on a Principled material."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.p = next(n for n in self.nt.nodes if n.type == 'BSDF_PRINCIPLED')
        self._co = self._uv = None

    def new(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, (tuple, list)):
            n = len(sock.default_value)
            sock.default_value = tuple(v)[:n] + (1.0,) * (n - len(v))
        else:
            self.nt.links.new(v, sock)

    def set(self, **inputs):
        for k, v in inputs.items():
            self.put(self.p.inputs[k.replace('_', ' ')], v)

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            self.put(sock, v)
        return n.outputs[2]

    def coords(self):
        if self._co is None:
            self._co = self.new('ShaderNodeTexCoord').outputs['Object']
        return self._co

    def uv(self):
        """(u, v) of the UV map as two sockets: metres along, share or metres across."""
        if self._uv is None:
            sep = self.new('ShaderNodeSeparateXYZ')
            self.nt.links.new(self.new('ShaderNodeUVMap').outputs['UV'], sep.inputs[0])
            self._uv = (sep.outputs['X'], sep.outputs['Y'])
        return self._uv

    def noise(self, scale, detail=2.0, rough=.5, stretch=None, seed=0.0, coords=None, out='Fac'):
        n = self.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, rough
        vec = self.coords() if coords is None else coords
        if stretch is not None or seed:
            mp = self.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = stretch or (1, 1, 1)
            mp.inputs['Location'].default_value = (seed * 13.7, seed * 7.3, seed * 3.1)
            self.nt.links.new(vec, mp.inputs['Vector'])
            vec = mp.outputs['Vector']
        self.nt.links.new(vec, n.inputs['Vector'])
        return n.outputs[out]

    def random(self):
        return self.new('ShaderNodeObjectInfo').outputs['Random']

    def bump(self, height, dist, strength=1.0, sock='Normal', chain=None):
        b = self.new('ShaderNodeBump')
        b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = strength, dist
        self.put(b.inputs['Height'], height)
        if chain is not None:
            self.nt.links.new(chain, b.inputs['Normal'])
        if sock:
            self.nt.links.new(b.outputs['Normal'], self.p.inputs[sock])
        return b.outputs['Normal']

    def ramp(self, fac, stops):
        r = self.new('ShaderNodeValToRGB')
        el = r.color_ramp.elements
        while len(el) < len(stops):
            el.new(.5)
        for e, (pos, col) in zip(el, stops):
            e.position, e.color = pos, tuple(col) + (1.0,)
        self.put(r.inputs['Fac'], fac)
        return r.outputs['Color']

    def base(self, rgb, value=.10, hue=0.0, mottle=.06, scale=60.0):
        """The colour with a small shift per object and a slow mottling inside it; returns the socket."""
        hs = self.new('ShaderNodeHueSaturation')
        hs.inputs['Color'].default_value = (*rgb, 1.0)
        rnd = self.random()
        v = self.math('ADD', self.math('MULTIPLY', self.math('SUBTRACT', rnd, .5), value), 1.0)
        if mottle:
            v = self.math('ADD', v, self.math('MULTIPLY', self.math('SUBTRACT', self.noise(scale, 3.0), .5), 2 * mottle))
        self.put(hs.inputs['Value'], v)
        if hue:
            self.put(hs.inputs['Hue'], self.math('ADD', self.math('MULTIPLY', self.math('SUBTRACT', self.math('FRACT', self.math('MULTIPLY', rnd, 7.13)), .5), 2 * hue), .5))
        return hs.outputs['Color']

    def rough(self, r, spread=.08, scale=220.0, smudge=.05):
        """Roughness that is never one number: fine grain and slow smudges."""
        v = self.math('ADD', r, self.math('MULTIPLY', self.math('SUBTRACT', self.noise(scale, 2.0, seed=1), .5), 2 * spread))
        if smudge:
            v = self.math('ADD', v, self.math('MULTIPLY', self.math('SUBTRACT', self.noise(scale / 9, 3.0, seed=2), .5), 2 * smudge))
        return self.math('MAXIMUM', self.math('MINIMUM', v, 1.0), .03)


# kind: (recipe, default colour, metallic, roughness). Recipes are the functions below.
_KINDS = {
    'zinc': ('plated', (.66, .68, .70), 1.0, .30), 'zinc_yellow': ('plated', (.74, .62, .30), 1.0, .32),
    'black_oxide': ('metal', (.035, .035, .04), 1.0, .42), 'stainless': ('metal', (.62, .62, .60), 1.0, .26),
    'steel': ('steel', (.33, .33, .34), 1.0, .38), 'weld': ('weld', (.34, .32, .30), 1.0, .42),
    'alu': ('metal', (.80, .81, .82), 1.0, .36), 'anodised': ('metal', (.50, .03, .03), 1.0, .30),
    'brass': ('metal', (.78, .57, .22), 1.0, .28), 'copper': ('metal', (.80, .42, .26), 1.0, .30),
    'chrome': ('metal', (.75, .75, .76), 1.0, .08), 'lead': ('metal', (.30, .31, .33), 1.0, .55),
    'spring_steel': ('metal', (.16, .17, .19), 1.0, .30),
    'paint': ('paint', (.78, .78, .75), 0.0, .38), 'plastic': ('plastic', (.02, .02, .022), 0.0, .42),
    'nylon': ('plastic', (.014, .014, .015), 0.0, .34), 'rubber': ('rubber', (.018, .018, .018), 0.0, .70),
    'pvc': ('plastic', (.42, .018, .014), 0.0, .36), 'heatshrink': ('plastic', (.015, .015, .016), 0.0, .46),
    'conduit': ('plastic', (.016, .016, .017), 0.0, .48), 'silicone': ('rubber', (.02, .07, .36), 0.0, .45),
    'braid': ('braid', (.62, .62, .60), 1.0, .32), 'sleeve': ('braid', (.02, .02, .022), 0.0, .55),
    'webbing': ('webbing', (.42, .018, .014), 0.0, .55), 'thread': ('thread', (.70, .70, .66), 0.0, .7),
    'elastic': ('thread', (.014, .014, .015), 0.0, .65),
    'fabric': ('fabric', (.03, .03, .033), 0.0, .8), 'hook_loop': ('fuzz', (.015, .015, .016), 0.0, .9),
    'foam': ('foam', (.03, .03, .032), 0.0, .9), 'vinyl': ('vinyl', (.02, .02, .022), 0.0, .48),
    'tape_cloth': ('tape', (.36, .37, .38), 0.0, .45), 'tape_pvc': ('plastic', (.012, .012, .013), 0.0, .30),
    'tape_alu': ('metal', (.80, .80, .80), 1.0, .28), 'clear': ('clear', (.92, .92, .86), 0.0, .28),
    'glass': ('clear', (1, 1, 1), 0.0, .02), 'label': ('paint', (.80, .78, .70), 0.0, .55),
    'insert': ('plastic', (.03, .10, .45), 0.0, .40), 'liquid': ('clear', (.55, .30, .05), 0.0, .05),
    'shadow': ('plastic', (.003, .003, .003), 0.0, .9),              # the dark of a hole that is not cut
}


def kinds():
    """The names `material(kind)` knows."""
    return sorted(_KINDS)


def material(kind, color=None):
    """The material of one real material, made once per file and named PREFIX + kind (+ '_' + colour): zinc,
    zinc_yellow, black_oxide, stainless, steel (bare, with heat tint beside welds), weld, alu, anodised, brass,
    copper, chrome, paint, plastic, nylon, rubber, pvc, heatshrink, conduit, braid, sleeve, webbing, thread,
    fabric, foam, vinyl, tape_cloth, tape_pvc, tape_alu, clear, glass, label ... (`kinds()`). color: a name of
    COLORS or (r, g, b) linear; None keeps the kind's own. These are sound new surfaces, each with its own grain,
    mottling and a small shift per object; `fitout.wear` ages them, and `swap()` puts your own in their place."""
    if kind not in _KINDS:
        raise KeyError('no material kind %r; kinds: %s' % (kind, ', '.join(kinds())))
    name = _mat_name(kind, color)
    if name in _SWAP:
        return _SWAP[name]
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    recipe, rgb, metal, rough = _KINDS[kind]
    rgb = _rgb(color) if color is not None else rgb
    m = bpy.data.materials.new(name)
    m['fit_kind'] = kind
    N = _N(m)
    N.set(Metallic=metal)
    globals()['_m_' + recipe](N, rgb, rough, kind)
    return m


def _m_metal(N, rgb, rough, kind):
    N.set(Base_Color=N.base(rgb, value=.10, mottle=.04, scale=90.0), Roughness=N.rough(rough, .07, 260.0, .06))
    N.bump(N.noise(900.0, 2.0), .00002, .6)


def _m_plated(N, rgb, rough, kind):
    """Zinc plate: a bright grey with the passivate's faint yellow and blue clouds, each part a little different."""
    c = N.base(rgb, value=.14, mottle=.05, scale=110.0)
    cloud = N.math('ADD', N.math('MULTIPLY', N.noise(140.0, 2.0, seed=3), .7), N.math('MULTIPLY', N.random(), .5))
    c = N.mix(N.math('MULTIPLY', N.math('SUBTRACT', cloud, .45, clamp=True), .9, clamp=True), c, (.78, .70, .46))
    c = N.mix(N.math('MULTIPLY', N.math('SUBTRACT', N.noise(90.0, 2.0, seed=5), .62, clamp=True), 1.2, clamp=True), c, (.50, .58, .74))
    N.set(Base_Color=c, Roughness=N.rough(rough, .08, 300.0, .07))
    N.bump(N.noise(1200.0, 2.0), .000015, .6)


def _m_steel(N, rgb, rough, kind):
    """Bare drawn steel tube: an even grey with fine draw lines along it (from the UV map: metres along, metres
    round); where the mesh carries `fit_heat` (1 at a weld, 0 about 12 mm away) the bands of temper colour:
    straw, bronze, purple, blue, grey at the bead, never quite even."""
    c = N.base(rgb, value=.08, mottle=.035, scale=25.0)
    u, v = N.uv()
    co = N.new('ShaderNodeCombineXYZ')
    N.put(co.inputs[0], N.math('MULTIPLY', u, 5.0))
    N.put(co.inputs[1], N.math('MULTIPLY', v, 1100.0))
    streak = N.math('SUBTRACT', N.noise(1.0, 3.0, coords=co.outputs[0]), .5)
    c = N.mix(N.math('ABSOLUTE', N.math('MULTIPLY', streak, .35)), c, N.mix(1.0, c, (.55, .55, .56), 'MULTIPLY'))
    at = N.new('ShaderNodeAttribute', attribute_name='fit_heat').outputs['Fac']
    wob = N.math('ADD', N.math('MULTIPLY', N.math('SUBTRACT', N.noise(55.0, 2.0, seed=7), .5), .5),
                 N.math('MULTIPLY', N.math('SUBTRACT', N.noise(400.0, 2.0, seed=8), .5), .2))
    h = N.math('ADD', at, N.math('MULTIPLY', wob, N.math('MULTIPLY', at, N.math('SUBTRACT', 1.3, at))), clamp=True)
    tint = N.ramp(h, [(0.0, (1, 1, 1)), (.20, (.92, .80, .58)), (.38, (.74, .52, .30)), (.52, (.50, .28, .36)),
                      (.66, (.26, .30, .56)), (.82, (.34, .42, .56)), (1.0, (.50, .50, .52))])
    N.set(Base_Color=N.mix(N.math('MULTIPLY', N.math('MULTIPLY', h, 5.0, clamp=True), .85), c, N.mix(1.0, c, tint, 'MULTIPLY')),
          Roughness=N.math('ADD', N.math('ADD', N.rough(rough, .06, 200.0, .07), N.math('MULTIPLY', streak, .16)), N.math('MULTIPLY', h, .10)))
    N.bump(N.noise(1400.0, 2.0), .000015, .5)


def _m_weld(N, rgb, rough, kind):
    """A hand weld: the stacked ripples come from the UV map (u metres along the bead, v across it)."""
    u, v = N.uv()
    bow = N.math('MULTIPLY', N.math('POWER', N.math('ABSOLUTE', N.math('SUBTRACT', N.math('MULTIPLY', v, 2.0), 1.0)), 1.6), .9)
    wob = N.math('MULTIPLY', N.noise(40.0, 2.0, seed=4), .9)
    ph = N.math('ADD', N.math('ADD', N.math('DIVIDE', u, .0024), bow), wob)
    saw = N.math('POWER', N.math('FRACT', ph), .55)                  # each ripple rises slowly and ends in a step
    h = N.math('ADD', N.math('MULTIPLY', saw, .75), N.math('MULTIPLY', N.noise(1500.0, 2.0), .25))
    c = N.base(rgb, value=.10, mottle=.10, scale=300.0)
    edge = N.math('POWER', N.math('ABSOLUTE', N.math('SUBTRACT', N.math('MULTIPLY', v, 2.0), 1.0)), 2.5)
    c = N.mix(N.math('MULTIPLY', edge, .7), c, N.ramp(N.noise(70.0, 2.0, seed=9), [(.3, (.50, .36, .16)), (.5, (.30, .16, .30)), (.7, (.12, .18, .40))]))
    N.set(Base_Color=N.mix(N.math('MULTIPLY', N.math('SUBTRACT', 1.0, saw), .35), c, (.10, .10, .11)),
          Roughness=N.math('ADD', N.rough(rough, .08, 700.0, .05), N.math('MULTIPLY', N.math('SUBTRACT', 1.0, saw), .12)))
    N.bump(h, .00035, 1.0)


def _m_paint(N, rgb, rough, kind):
    """Powder coat or enamel: a thick skin with orange peel."""
    N.set(Base_Color=N.base(rgb, value=.06, mottle=.03, scale=30.0), Roughness=N.rough(rough, .05, 150.0, .06))
    N.p.inputs['Coat Weight'].default_value, N.p.inputs['Coat Roughness'].default_value = .25, .25
    N.bump(N.noise(700.0, 2.0), .00003, .7)


def _m_plastic(N, rgb, rough, kind):
    N.set(Base_Color=N.base(rgb, value=.08, mottle=.03, scale=50.0), Roughness=N.rough(rough, .06, 300.0, .07))
    N.bump(N.noise(2500.0, 1.0), .00001, .5)


def _m_rubber(N, rgb, rough, kind):
    N.set(Base_Color=N.base(rgb, value=.10, mottle=.05, scale=70.0), Roughness=N.rough(rough, .08, 200.0, .08))
    N.p.inputs['Sheen Weight'].default_value, N.p.inputs['Sheen Roughness'].default_value = .25, .5
    N.bump(N.noise(1800.0, 2.0), .00002, .6)


def _weave(N, pu, pv, v_m=True):
    """Height of a plain weave from the UV map: pillows pu metres long and pv wide, every other row shifted."""
    u, v = N.uv()
    a = N.math('DIVIDE', u, pu)
    b = N.math('ADD', N.math('DIVIDE', v, pv), N.math('MULTIPLY', N.math('FLOORED_MODULO', N.math('FLOOR', a), 2.0), .5))
    return N.math('MULTIPLY', N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', a, math.pi))),
                  N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', b, math.pi)))), a, b


def _m_webbing(N, rgb, rough, kind):
    """Woven webbing (UV: metres along, metres across): fine ribs across the strap that lean in chevrons, band
    by band, as harness and seat-belt webbing is woven; a sheen along the yarn, yarns that differ a little in shade."""
    u, v = N.uv()
    zig = N.math('PINGPONG', N.math('DIVIDE', v, .0042), 1.0)        # the ribs lean one way, then the other: bands 4 mm wide
    rib = N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', N.math('ADD', N.math('DIVIDE', u, .0011), N.math('MULTIPLY', zig, 1.5)), math.pi)))
    warp = N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', N.math('DIVIDE', v, .0006), math.pi)))
    h = N.math('MULTIPLY', N.math('POWER', rib, .6), N.math('ADD', .7, N.math('MULTIPLY', warp, .3)))
    co = N.new('ShaderNodeCombineXYZ')                              # a noise drawn out along the strap: yarn by yarn
    N.put(co.inputs[0], N.math('MULTIPLY', u, 14.0))
    N.put(co.inputs[1], N.math('MULTIPLY', v, 900.0))
    yarn = N.noise(1.0, 2.0, coords=co.outputs[0])
    c = N.base(rgb, value=.10, mottle=0.0)
    c = N.mix(N.math('MULTIPLY', N.math('SUBTRACT', 1.0, h), .55), c, N.mix(1.0, c, (.25, .25, .25), 'MULTIPLY'))
    c = N.mix(N.math('MULTIPLY', N.math('SUBTRACT', yarn, .5), .5, clamp=True), c, N.mix(1.0, c, (1.6, 1.6, 1.6), 'MULTIPLY'))
    N.set(Base_Color=c, Roughness=N.math('ADD', rough, N.math('MULTIPLY', N.math('SUBTRACT', .5, h), .25)))
    _sheen(N, rgb, .5, .4)
    N.bump(h, .00028, 1.0)


def _m_braid(N, rgb, rough, kind):
    """A braided cover (UV: metres along, share round): two families of ribbons cross at 45 degrees, each over one
    and under one, each made of fine strands."""
    u, v = N.uv()
    s = N.math('DIVIDE', u, .0042)
    k = N.math('MULTIPLY', v, 10.0)
    a, b = N.math('ADD', s, k), N.math('SUBTRACT', s, k)
    fa, fb = N.math('FRACT', a), N.math('FRACT', b)
    top = N.math('FLOORED_MODULO', N.math('ADD', N.math('FLOOR', a), N.math('FLOOR', b)), 2.0)   # which family lies on top here
    pick = lambda x, y: N.math('ADD', N.math('MULTIPLY', x, N.math('SUBTRACT', 1.0, top)), N.math('MULTIPLY', y, top))  # noqa: E731
    across, along = pick(fa, fb), pick(fb, fa)
    arch = N.math('POWER', N.math('SINE', N.math('MULTIPLY', along, math.pi)), .6)
    strands = N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', across, math.pi * 5)))
    side = N.math('SINE', N.math('MULTIPLY', across, math.pi))
    h = N.math('MULTIPLY', N.math('MULTIPLY', arch, N.math('POWER', side, .35)), N.math('ADD', .78, N.math('MULTIPLY', strands, .22)))
    c = N.base(rgb, value=.06, mottle=0.0)
    c = N.mix(N.math('MULTIPLY', N.math('SUBTRACT', 1.0, h), .8, clamp=True), c, N.mix(1.0, c, (.08, .08, .09), 'MULTIPLY'))
    c = N.mix(N.math('MULTIPLY', top, .22), c, N.mix(1.0, c, (1.5, 1.5, 1.5), 'MULTIPLY'))
    N.set(Base_Color=c, Roughness=N.math('ADD', rough, N.math('MULTIPLY', strands, .12)))
    N.bump(h, .0004, 1.0)


def _sheen(N, rgb, weight, rough):
    """The soft light along the fibres of cloth, in the cloth's own colour (a white sheen turns black cloth grey)."""
    p = N.p.inputs
    p['Sheen Weight'].default_value, p['Sheen Roughness'].default_value = weight, rough
    if 'Sheen Tint' in p:
        p['Sheen Tint'].default_value = tuple(min(1.0, 2.2 * c + .07) for c in rgb[:3]) + (1.0,)


def _m_thread(N, rgb, rough, kind):
    N.set(Base_Color=N.base(rgb, value=.12, mottle=.06, scale=900.0), Roughness=rough)
    _sheen(N, rgb, .4, .5)
    N.bump(N.noise(2500.0, 2.0, stretch=(1, 1, .15)), .00006, .8)


def _m_fabric(N, rgb, rough, kind):
    """Woven cloth without a UV map: a fine weave from object coordinates."""
    sep = N.new('ShaderNodeSeparateXYZ')
    N.nt.links.new(N.coords(), sep.inputs[0])
    wx = N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', N.math('ADD', sep.outputs['X'], sep.outputs['Z']), math.pi / .0007)))
    wy = N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', N.math('SUBTRACT', sep.outputs['Y'], sep.outputs['Z']), math.pi / .0007)))
    h = N.math('MULTIPLY', wx, wy)
    c = N.base(rgb, value=.08, mottle=.07, scale=25.0)
    N.set(Base_Color=N.mix(N.math('MULTIPLY', N.math('SUBTRACT', 1.0, h), .4), c, N.mix(1.0, c, (.35, .35, .35), 'MULTIPLY')), Roughness=N.rough(rough, .06, 400.0, .05))
    _sheen(N, rgb, .6, .5)
    N.bump(h, .00012, 1.0)


def _m_fuzz(N, rgb, rough, kind):
    N.set(Base_Color=N.base(rgb, value=.10, mottle=.10, scale=600.0), Roughness=rough)
    _sheen(N, rgb, 1.0, .7)
    N.bump(N.noise(3500.0, 2.0), .00025, 1.0)


def _m_foam(N, rgb, rough, kind):
    """Closed-cell foam: matt, with pores and the slow unevenness of a cut or moulded block."""
    v = N.new('ShaderNodeTexVoronoi')
    v.inputs['Scale'].default_value = 1400.0
    N.nt.links.new(N.coords(), v.inputs['Vector'])
    pores = N.math('SUBTRACT', 1.0, N.math('MULTIPLY', v.outputs['Distance'], 2.2, clamp=True))
    c = N.base(rgb, value=.10, mottle=.08, scale=45.0)
    N.set(Base_Color=N.mix(N.math('MULTIPLY', pores, .35), c, N.mix(1.0, c, (.4, .4, .4), 'MULTIPLY')), Roughness=N.rough(rough, .05, 300.0, .04))
    N.p.inputs['Sheen Weight'].default_value = .3
    n1 = N.bump(N.noise(35.0, 3.0), .0015, .5, sock=None)
    N.bump(N.math('SUBTRACT', 1.0, pores), .00012, .8, chain=n1)


def _m_vinyl(N, rgb, rough, kind):
    """A moulded or sewn skin: leather grain, a soft gloss."""
    v = N.new('ShaderNodeTexVoronoi')
    v.feature = 'DISTANCE_TO_EDGE'
    v.inputs['Scale'].default_value = 1100.0
    N.nt.links.new(N.coords(), v.inputs['Vector'])
    grain = N.math('MULTIPLY', v.outputs['Distance'], 6.0, clamp=True)
    N.set(Base_Color=N.base(rgb, value=.08, mottle=.05, scale=40.0), Roughness=N.math('ADD', N.rough(rough, .06, 200.0, .08), N.math('MULTIPLY', N.math('SUBTRACT', 1.0, grain), .15)))
    n1 = N.bump(N.noise(60.0, 3.0), .0006, .4, sock=None)
    N.bump(grain, .00010, .9, chain=n1)


def _m_tape(N, rgb, rough, kind):
    """Cloth tape: a plastic face over a square scrim that shows through as a fine grid."""
    sep = N.new('ShaderNodeSeparateXYZ')
    N.nt.links.new(N.coords(), sep.inputs[0])
    g = None
    for ax in ('X', 'Y', 'Z'):
        w = N.math('POWER', N.math('ABSOLUTE', N.math('SINE', N.math('MULTIPLY', sep.outputs[ax], math.pi / .0012))), 6.0)
        g = w if g is None else N.math('MAXIMUM', g, w)
    N.set(Base_Color=N.base(rgb, value=.08, mottle=.05, scale=80.0), Roughness=N.math('ADD', N.rough(rough, .06, 300.0, .08), N.math('MULTIPLY', g, .1)))
    n1 = N.bump(N.noise(90.0, 3.0), .0003, .5, sock=None)
    N.bump(g, .00005, .8, chain=n1)


def _m_clear(N, rgb, rough, kind):
    """Clear or milky plastic, glass, a liquid: lets light through, also for shadows."""
    N.set(Base_Color=(*rgb, 1.0), Roughness=N.rough(rough, .04, 200.0, .05) if rough > .1 else rough, Transmission_Weight=1.0 if kind != 'clear' else .85,
          IOR=1.33 if kind == 'liquid' else 1.5)
    if kind == 'clear':
        N.p.inputs['Subsurface Weight'].default_value = .15
        N.p.inputs['Subsurface Scale'].default_value = .004
    out = next(n for n in N.nt.nodes if n.type == 'OUTPUT_MATERIAL')
    lp, tr, mx = N.new('ShaderNodeLightPath'), N.new('ShaderNodeBsdfTransparent'), N.new('ShaderNodeMixShader')
    tr.inputs['Color'].default_value = (*[min(1.0, .5 + c * .5) for c in rgb], 1.0)
    N.put(mx.inputs[0], N.math('MULTIPLY', lp.outputs['Is Shadow Ray'], .8))
    N.nt.links.new(N.p.outputs[0], mx.inputs[1])
    N.nt.links.new(tr.outputs[0], mx.inputs[2])
    N.nt.links.new(mx.outputs[0], out.inputs['Surface'])


# ------------------------------------------------------------------ fasteners
_LOD_N = (24, 12, 8)          # points round a turned part at level of detail 0, 1, 2
_PROUD = .0003                # a flush head stands this far out: a face lying exactly in another one renders black


def _dims(sz):
    """The row of SIZES for a name, or one made up in proportion for a plain thread diameter in metres."""
    if isinstance(sz, str):
        if sz not in SIZES:
            raise KeyError('no fastener size %r; sizes: %s' % (sz, ', '.join(SIZES)))
        return SIZES[sz]
    d = float(sz)
    return dict(d=d, pitch=.17 * d, hex_af=1.6 * d, hex_h=.67 * d, cap_d=1.5 * d, cap_key=.8 * d, button_d=1.9 * d,
                button_h=.55 * d, button_key=.6 * d, csk_d=2.1 * d, nut_af=1.6 * d, nut_h=.85 * d, nyloc_h=d,
                washer=(1.06 * d, 2.1 * d, .18 * d))


def _head_size(D, head):
    """Diameter and height of a head."""
    d = D['d']
    return {'hex': (D['hex_af'] * 1.1, D['hex_h']), 'flange': (2.2 * d, D['hex_h'] * 1.25), 'cap': (D['cap_d'], d),
            'button': (D['button_d'], D['button_h']), 'pan': (2.0 * d, .77 * d), 'truss': (2.6 * d, .55 * d),
            'csk': (D['csk_d'], (D['csk_d'] - d) / 2)}[head]


def _drive_size(D, head, drive):
    """Width across the recess and its depth."""
    dk, k = _head_size(D, head)
    d = D['d']
    if drive in ('hex', 'lobe'):
        key = D['cap_key'] if head == 'cap' else D['button_key'] if head in ('button', 'csk') else .32 * dk
        return key * (1.3 if drive == 'lobe' else 1.0), min(.55 * d, .72 * k)
    if drive == 'cross':
        key = (.5 if head == 'csk' else .56) * dk
        return key, min(.42 * key, .78 * k)
    return .76 * dk, min(.3 * d, .5 * k)                             # a slot


def _recess(drive, key, depth, n, z):
    """Rings of a drive recess from its floor up to the rim at height z."""
    c = .05 * key
    if drive in ('cross', 'slot'):
        ang, rad = _arms(n, 4 if drive == 'cross' else 2, key, key * (.18 if drive == 'cross' else .15))
        low = .2 if drive == 'cross' else 1.0                        # a cross recess narrows to a point
        return [_ring(rad * low, z - depth, n, angles=ang), _ring(rad, z - c, n, angles=ang), _ring(rad + c, z, n, angles=ang)]
    a = np.arange(n) * (2 * math.pi / n)
    r = _poly_r(n, 6, key) if drive == 'hex' else key / 2 * (.86 + .14 * np.cos(6 * a))
    return [_ring(r, z - depth, n), _ring(r, z - c, n), _ring(r + c, z, n)]


def _head(head, D, drive, n, sunk=False):
    """Rings of a head from its centre outwards and down to where the shank starts; returns them and that height.
    The seat is at z = 0 (a countersunk head has its top there). sunk: the head sits in a real countersink."""
    d = D['d']
    dk, k = _head_size(D, head)
    rec = []
    top = (-.00008 if sunk else _PROUD) if head == 'csk' else k      # in its countersink a head sits a hair under the surface
    if drive and n >= 12:
        key, depth = _drive_size(D, head, drive)
        if head == 'csk' and not sunk:                               # the panel is not cut, so the recess cannot go down
            depth = _PROUD - .00005                                  # into it: it is shallow and its floor is dark
        rec = _recess(drive, key, depth, n, top)
    rim = float(np.linalg.norm(rec[-1][:, :2], axis=1).max()) if rec else 0.0
    if head in ('hex', 'flange'):
        af, hk = D['hex_af'], D['hex_h']
        hr = _poly_r(n, 6, af) if n >= 12 else np.full(n, af * .54)
        rc = .475 * af
        drop = np.maximum(0, hr - rc) * math.tan(math.radians(30))  # the 30 degree chamfer that rounds the corners
        if head == 'flange':
            base, rf = .3 * hk, 1.1 * d
            return rec + [_ring(rc, k, n), _ring(hr, k - drop, n), _ring(hr, base, n), _ring(rf - .3 * base, base * .6, n),
                          _ring(rf, base * .25, n), _ring(rf, 0, n)], 0.0
        return rec + [_ring(rc, k, n), _ring(hr, k - drop, n), _ring(hr, .06 * k, n), _ring(np.minimum(hr, .47 * af), 0, n)], 0.0
    if head == 'cap':
        e = .07 * dk
        return rec + [_ring(dk / 2 - e, k, n), _ring(dk / 2, k - e, n), _ring(dk / 2, .05 * k, n), _ring(dk / 2 - .05 * k, 0, n)], 0.0
    if head in ('button', 'pan', 'truss') and drive == 'slot':     # a cheese head: flat, so that the slot runs across
        e = .09 * dk
        return rec + [_ring(dk / 2 - e, k, n), _ring(dk / 2 - .3 * e, k - .3 * e, n), _ring(dk / 2, k - e, n), _ring(dk / 2, .05 * k, n),
                      _ring(dk / 2 - .05 * k, 0, n)], 0.0
    if head in ('button', 'pan', 'truss'):
        land, p = (.35, 3.0) if head == 'pan' else (.18, 2.0)
        r0 = min(rim * 1.12, .8 * dk / 2) if rec else .12 * dk
        R = list(rec)
        for t in (0, .4, .7, .88, 1.0):
            R.append(_ring(r0 + (dk / 2 - r0) * t, k * (land + (1 - land) * (1 - t ** p) ** (1 / p)), n))
        return R + [_ring(dk / 2, .25 * land * k, n), _ring(dk / 2 - .2 * land * k, 0, n)], 0.0
    if head == 'csk':
        e = .03 * dk
        if sunk:
            return rec + [_ring(dk / 2 - e, top, n), _ring(dk / 2, top - e, n), _ring(d / 2, -k, n)], -k
        return rec + [_ring(dk / 2 - e, _PROUD, n), _ring(dk / 2, min(_PROUD - e, .00003), n), _ring(d / 2, -k, n)], -k
    raise ValueError("head must be 'hex', 'flange', 'cap', 'button', 'pan', 'truss' or 'csk', not %r" % (head,))


def _thread(b, d, pitch, z_top, z_tip, n, mat, point=0.0):
    """A helical thread from z_top down to z_tip (real geometry: a crest that winds, with run-outs at both ends)."""
    rmin = d / 2 - .61 * pitch
    J = max(2, int(round((z_top - z_tip) / pitch * n)))
    j = np.arange(J + 1)
    a = j * (2 * math.pi / n)
    z = z_top - pitch * j / n
    fade = np.clip(np.minimum(j / (n * .5), (J - j) / (n * .5)), 0, 1)
    P = np.empty((J + 1, 3, 3))
    for row, (dz, crest) in enumerate(((0.0, 0.0), (.5, 1.0), (1.0, 0.0))):
        zz = np.maximum(z - dz * pitch, z_tip)
        taper = np.clip((zz - z_tip) / point, .15, 1) if point else 1.0
        r = (rmin + (d / 2 - rmin) * crest * fade) * taper
        P[:, row] = np.stack([r * np.cos(a), r * np.sin(a), zz], 1)
    b.grid(P, mat, flip=True)


def _fastener(D, head, drive, length, thread, n, mat, point=False, sunk=False):
    b = _B()
    rings, z0 = _head(head, D, drive, n, sunk)
    d = D['d']
    nrec = 3 if drive and n >= 12 else 0
    if head == 'csk' and not sunk:                                   # the dark line of the countersink round the head,
        dk = _head_size(D, head)[0]                                  # and the dark of the recess
        b.stack([_ring(dk / 2 - .0002, .00005, n), _ring(dk / 2 + .00022, .00005, n)], 'shadow', start='open', end='open')
        if drive and n >= 12:
            b.stack([rings[0] + np.array([0, 0, .00002])], 'shadow', end='open')
    elif length <= 0:
        rings.append(rings[-1] - np.array([0, 0, .0003]))            # the hidden under side: not in the surface's plane
    if length > 0:
        zt = -length
        th = min(thread, z0 - zt)
        rmin = d / 2 - .61 * D['pitch'] if th > 0 else d / 2
        c = .12 * d
        if z0 == 0.0:
            rings.append(_ring(d / 2, 0, n))
        if z0 - zt - th > 1e-5:
            rings.append(_ring(d / 2, zt + th, n))
        if th > 0:
            rings.append(_ring(rmin, zt + th - .3 * D['pitch'], n))
        if point:
            rings += [_ring(rmin, zt + 1.2 * d, n), _ring(.06 * d, zt, n)]
        else:
            rings += [_ring(rmin, zt + c, n), _ring(rmin - c, zt, n)]
        if th > 0:
            _thread(b, d, D['pitch'] * (1.6 if point else 1.0), zt + th, zt + (0 if point else c), n, mat, 1.2 * d if point else 0.0)
    if nrec:                                                         # the recess is struck or broached: its flanks are flat and
        b.stack(rings[:nrec], mat, end='open')                       # meet in crisp lines, whatever the head round it does
        b.deg[len(b.F) - 2] = b.deg[len(b.F) - 1] = 14.0
        b.stack(rings[nrec - 1:], mat, start='open')
    else:
        b.stack(rings, mat)
    return b


def bolt(size='M6', length=.02, head='hex', drive=None, thread=None, grip=None, nut=None, washers=False, material='zinc',
         lod=0, at=None, normal=None, turn=0.0, name=None, collection=None, sunk=False):
    """A bolt or machine screw in a real size. The origin is the seat under the head and +Z points out of the
    surface, so `at` is the hole and `normal` the surface normal (a countersunk head has its top at the origin).

    size      'M3' .. 'M12', '#6', '#8', '#10', '1/4' .. '1/2' (SIZES), or a thread diameter in metres
    length    under the head, metres; 0 makes the head alone (the cheapest: use it wherever the shank is hidden)
    head      'hex', 'flange', 'cap' (socket cap), 'button', 'csk' (countersunk), 'pan', 'truss'
    drive     None takes the usual one (a hexagon socket in cap, button and countersunk heads); 'hex', 'lobe'
              (six-lobe), 'cross', 'slot'
    thread    length of the thread from the tip (default: the standard short thread); it is real geometry at lod 0
    grip      thickness of what the bolt clamps: with `nut` ('plain', 'nyloc', 'flange', 'dome') a nut is put on
              the far side, with washers=True a washer under head and nut; the thread then shows beyond the nut
    material  kind of `material()`: 'zinc', 'zinc_yellow', 'black_oxide', 'stainless', 'brass', or a material
    sunk      a countersunk head in a real countersink: a plate() hole (x, y, d, 'csk') or a dimple. The head then
              sits a hair under the surface with its recess at full depth. Without it the panel is taken as not
              cut: the head lies on it with a dark line round it, which passes at arm's length and not closer
    lod       0: 24 points round, real recess and thread; 1: 12 points; 2: 8 points, no recess (far away)
    Returns the object (nut and washers are its children). `fit_tris` says what it costs: a hex head 240,
    a button head 530, an M6 x 20 with its thread 2,100 (the thread is most of it: ask for length=0 where
    the shank is hidden, lod=1 where it is small in the frame)."""
    D = _dims(size)
    if drive is None:
        drive = {'cap': 'hex', 'button': 'hex', 'csk': 'hex', 'pan': 'cross', 'truss': 'cross'}.get(head)
    n = _LOD_N[lod]
    th = (min(length, 2 * D['d'] + .006) if thread is None else float(thread)) if lod == 0 else 0.0
    sunk = bool(sunk) and head == 'csk'
    key = (repr(size), head, drive, round(length, 5), round(th, 5), repr(material), lod, sunk)
    me = _shared('bolt', key, lambda: _fastener(D, head, drive, length, th, n, material, sunk=sunk))
    ob = _obj(name or 'bolt_%s' % size, me, collection, at, normal, turn)
    if sunk:
        ob['fit_sunk'] = 1
    if washers or nut:
        tw = D['washer'][2] if washers else 0.0
        if washers:
            if head == 'csk':
                raise ValueError('a countersunk head takes no washer (use washer(kind="cup") under it)')
            w = washer(size, material=material, lod=lod, collection=collection)
            ob['fit_seat_lift'] = tw
            ob.location = Vector(ob.location) + ob.rotation_euler.to_matrix() @ Vector((0, 0, tw))
            w.parent, w.location = ob, (0, 0, -tw)
        if nut:
            g = float(grip if grip is not None else max(0.0, length - 1.6 * D['d']))
            if washers:
                w2 = washer(size, material=material, lod=lod, collection=collection)
                w2.parent, w2.location = ob, (0, 0, -tw - g - tw)
            nu = globals()['nut'](size, kind=nut, material=material, lod=lod, collection=collection)
            nu.parent, nu.location, nu.rotation_euler = ob, (0, 0, -tw - g - tw), (math.pi, 0, 0)
    return ob


def screw(size='M4', length=.012, head='pan', drive='cross', point=False, material='zinc', lod=0, at=None, normal=None,
          turn=0.0, name=None, collection=None, sunk=False):
    """A screw: 'pan', 'csk', 'truss', 'button' or 'hex' head with a 'cross', 'lobe', 'hex' or 'slot' recess.
    point=True gives the coarse thread and the point of a self-tapping screw. size as for bolt(), or a diameter
    in metres (.0042 is a number 8 self-tapper). The origin and the other arguments are those of bolt()."""
    D = _dims(size)
    n = _LOD_N[lod]
    sunk = bool(sunk) and head == 'csk'
    key = (repr(size), head, drive, round(length, 5), point, repr(material), lod, sunk)
    me = _shared('screw', key, lambda: _fastener(D, head, drive, length, length if lod == 0 else 0.0, n, material, point, sunk))
    ob = _obj(name or 'screw_%s' % size, me, collection, at, normal, turn)
    if sunk:
        ob['fit_sunk'] = 1
    return ob


def nut(size='M6', kind='plain', material='zinc', lod=0, at=None, normal=None, turn=0.0, name=None, collection=None):
    """A nut: 'plain', 'nyloc' (with its nylon ring showing in the collar), 'flange' or 'dome'. The origin is the
    face that bears on the part; the body rises along +Z."""
    D = _dims(size)
    n = _LOD_N[lod]
    d, af = D['d'], D['nut_af']
    m = {'plain': D['nut_h'], 'nyloc': D['nyloc_h'], 'flange': D['nut_h'] * 1.15, 'dome': D['nut_h'] * 2.0}[kind]

    def make():
        b = _B()
        rb, c = .43 * d, .05 * d
        hr = _poly_r(n, 6, af) if n >= 12 else np.full(n, af * .54)
        rc = .475 * af
        drop = np.maximum(0, hr - rc) * math.tan(math.radians(30))
        if kind == 'plain':
            b.stack([_ring(rb, c, n), _ring(rb, m - c, n), _ring(rb + c, m, n), _ring(rc, m, n), _ring(hr, m - drop, n),
                     _ring(hr, drop, n), _ring(rc, 0, n), _ring(rb + c, 0, n)], material, closed=True)
        elif kind == 'nyloc':
            ri, e = .5 * d + .0003, .025 * af
            hh, rcol = .62 * m, max(.42 * af, ri + 3 * e)
            b.stack([_ring(rb, c, n), _ring(rb, m * .8, n), _ring(ri + e, m * .8, n), _ring(ri + e, m, n), _ring(rcol - e, m, n),
                     _ring(rcol, m - e, n), _ring(rcol, hh, n), _ring(rc, hh, n), _ring(hr, hh - drop, n), _ring(hr, drop, n),
                     _ring(rc, 0, n), _ring(rb + c, 0, n)], material, closed=True)
            b.stack([_ring(.46 * d, m * .93, n), _ring(ri + e, m * .93, n)], 'insert', start='open', end='open')
        elif kind == 'flange':
            base, rf = .28 * m, 1.1 * d
            b.stack([_ring(rb, c, n), _ring(rb, m - c, n), _ring(rb + c, m, n), _ring(rc, m, n), _ring(hr, m - drop, n),
                     _ring(hr, base, n), _ring(rf - .3 * base, base * .6, n), _ring(rf, base * .25, n), _ring(rf, 0, n),
                     _ring(rb + c, 0, n)], material, closed=True)
        else:                                                        # a dome nut: closed on top
            hh = .45 * m
            R = [_ring(af * .42 * math.sin(t), hh + (m - hh) * math.cos(t), n) for t in np.linspace(.25, math.pi / 2, 5)]
            b.stack(R + [_ring(rc, hh, n), _ring(hr, hh - drop, n), _ring(hr, drop, n), _ring(rc, 0, n)], material)
        return b
    return _obj(name or 'nut_%s' % size, _shared('nut', (repr(size), kind, repr(material), lod), make), collection, at, normal, turn)


def washer(size='M6', kind='plain', material='zinc', lod=0, at=None, normal=None, turn=0.0, name=None, collection=None):
    """A washer lying on z = 0: 'plain', 'penny' (three times the thread across), 'spring' (a split lock washer),
    'cup' (the finishing washer a countersunk screw sits in)."""
    D = _dims(size)
    n = _LOD_N[lod]
    ri, ro, t = D['washer'][0] / 2, D['washer'][1] / 2, D['washer'][2]

    def make():
        b = _B()
        if kind in ('plain', 'penny'):
            r1 = ro if kind == 'plain' else 1.5 * D['d']
            e = .18 * t
            b.stack([_ring(ri, e, n), _ring(ri, t - e, n), _ring(ri + e, t, n), _ring(r1 - e, t, n), _ring(r1, t - e, n),
                     _ring(r1, e, n), _ring(r1 - e, 0, n), _ring(ri + e, 0, n)], material, closed=True)
        elif kind == 'spring':
            w = (ro - ri) * .62
            a = np.linspace(.12, 2 * math.pi - .12, 2 * n)
            rm = ri + w / 2 + .0001
            P = np.stack([rm * np.cos(a), rm * np.sin(a), w * .5 + w * .9 * a / (2 * math.pi)], 1)
            q = w / 2
            b.sweep(P, [(-q, -q), (q, -q), (q, q), (-q, q)], material, normal=(0, 0, 1), uv=False)
        elif kind == 'cup':
            rh, h, tk = D['csk_d'] / 2, (D['csk_d'] - D['d']) / 2 * .8, .0006
            b.stack([_ring(rh - tk, h - tk, n), _ring(rh, h, n), _ring(rh + h * 1.15, tk * 1.2, n), _ring(rh + h * 1.3, 0, n)], material, closed=True)
        else:
            raise ValueError("washer kind must be 'plain', 'penny', 'spring' or 'cup'")
        return b
    return _obj(name or 'washer_%s' % size, _shared('washer', (repr(size), kind, repr(material), lod), make), collection, at, normal, turn)


def rivet(size='4.0', kind='pop', material='alu', lod=0, at=None, normal=None, turn=0.0, name=None, collection=None):
    """A rivet head: 'pop' (a blind rivet: the low dome with the broken steel mandrel in its hole), 'solid' (a
    universal head), 'csk' (flush). size: body in mm or inches as a name ('3.2', '4.0', '4.8', '1/8', '5/32',
    '3/16'). The origin is the surface."""
    if size not in RIVETS:
        raise KeyError('no rivet size %r; sizes: %s' % (size, ', '.join(RIVETS)))
    d, dk, k = RIVETS[size]
    n = _LOD_N[lod]

    def make():
        b = _B()
        R = dk / 2
        if kind == 'pop':
            rs = .29 * d
            dome = lambda r: k * (.15 + .85 * math.cos(math.pi / 2 * r / R) ** .8)      # noqa: E731
            hole = [_ring(rs, dome(rs) - .5 * k, n), _ring(rs, dome(rs) - .04 * k, n), _ring(rs * 1.15, dome(rs * 1.15), n)] if n >= 12 else []
            b.stack(hole + [_ring(R * t, dome(R * t), n) for t in (.45, .7, .88, 1.0)] + [_ring(R, 0, n)], material,
                    start='open' if hole else 'fan')
            if hole:
                b.stack([_ring(rs, dome(rs) - .5 * k, n)], 'zinc', end='open')
        elif kind == 'solid':
            b.stack([_ring(R * t, k * (.12 + .88 * (1 - t * t) ** .5), n) for t in (.3, .6, .82, .95, 1.0)] + [_ring(R, 0, n)], material)
        elif kind == 'csk':
            b.stack([_ring(R * .5, .05 * d, n), _ring(R * .93, .035 * d, n), _ring(R, 0, n)], material, end='open')
        else:
            raise ValueError("rivet kind must be 'pop', 'solid' or 'csk'")
        return b
    return _obj(name or 'rivet_%s' % size, _shared('rivet', (size, kind, repr(material), lod), make), collection, at, normal, turn)


def _slab(b, outline, z0, z1, mat, e=.0003, M=None):
    """A convex outline (k points in the XY plane, counter-clockwise) between two heights, its edges chamfered."""
    o = np.asarray(outline, float)
    c = o.mean(0)
    inner = c + (o - c) * (1 - e / max(1e-9, np.linalg.norm(o - c, axis=1).mean()))
    rings = [np.column_stack([inner, np.full(len(o), z1)]), np.column_stack([o, np.full(len(o), z1 - e)]),
             np.column_stack([o, np.full(len(o), z0 + e)]), np.column_stack([inner, np.full(len(o), z0)])]
    if M is not None:
        Mn = np.array(M)
        rings = [r @ Mn[:3, :3].T + Mn[:3, 3] for r in rings]
    return b.stack(rings, mat)


def _rounded_rect(w, h, r, k=4):
    """Outline of a rectangle w x h with corners of radius r, counter-clockwise, centred."""
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for (cx, cy), a0 in (((w / 2 - r, h / 2 - r), 0), ((-w / 2 + r, h / 2 - r), 90), ((-w / 2 + r, -h / 2 + r), 180), ((w / 2 - r, -h / 2 + r), 270)):
        pts.append(_arc((cx, cy), r, math.radians(a0), math.radians(a0 + 90), k))
    return np.concatenate(pts)


def quarter_turn(size=.014, kind='slot', material='stainless', lod=0, at=None, normal=None, turn=0.0, name=None, collection=None):
    """A quarter-turn panel fastener: the head ('slot': an oval head with one slot; 'wing': a folding wing) in its
    dished retaining ring. size is the head's diameter in metres (.011 to .019). The origin is the panel."""
    n = _LOD_N[lod]
    D = float(size)

    def make():
        b = _B()
        b.stack([_ring(.50 * D, .0003, n), _ring(.52 * D, .0011, n), _ring(.60 * D, .0012, n), _ring(.80 * D, .0004, n),
                 _ring(.83 * D, 0, n), _ring(.50 * D, 0, n)], material, closed=True)
        k = .0012 + .14 * D
        if kind == 'slot':
            rec = _recess('slot', .74 * D, .0011, n, k) if n >= 12 else []
            b.stack(list(rec) + [_ring(.41 * D, k, n), _ring(.47 * D, k - .0004, n), _ring(.5 * D, k - .0012, n), _ring(.5 * D, .0002, n)], material)
        elif kind == 'wing':
            b.stack([_ring(.5 * D * t, .0008 + (k - .0008) * (1 - t * t) ** .5, n) for t in (.2, .5, .8, .95, 1.0)] + [_ring(.5 * D, .0002, n)], material)
            o = np.array([(-.55 * D, 0), (-.53 * D, -.2 * D), (-.3 * D, -.3 * D), (.3 * D, -.3 * D), (.53 * D, -.2 * D), (.55 * D, 0),
                          (.46 * D, .2 * D), (.22 * D, .3 * D), (-.22 * D, .3 * D), (-.46 * D, .2 * D)])
            M = _mat4(np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), (0, 0, k * .7 + .3 * D))
            _slab(b, o, -.0009, .0009, material, .0003, M)
        else:
            raise ValueError("quarter_turn kind must be 'slot' or 'wing'")
        return b
    return _obj(name or 'quarter_turn', _shared('qturn', (round(D, 5), kind, repr(material), lod), make), collection, at, normal, turn)


# ------------------------------------------------------------------ clips and ties
def _hull(points):
    """Convex hull of 2D points, counter-clockwise (monotone chain)."""
    pts = sorted(set(map(tuple, np.round(np.asarray(points, float), 7))))
    if len(pts) < 3:
        return np.array(pts)

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return np.array(half(pts) + half(pts[::-1]))


def _belt(circles, step=.0012):
    """The line a band takes when it is pulled tight round some circles ((x, y, r), ...): a closed 2D polyline,
    counter-clockwise, at even spacing."""
    pts = []
    for x, y, r in circles:
        a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
        pts.append(np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1))
    h = _hull(np.concatenate(pts))
    loop = np.concatenate([h, h[:1]])
    n = max(16, int(_lengths(loop)[-1] / step))
    return _resample(loop, n + 1)[:-1]


def _band(b, loop3, axis, width, thick, mat, lift=0.0, wave=0.0, seed=0):
    """A flat band laid round a closed loop (counter-clockwise about `axis`): its inner face on the loop."""
    P = np.asarray(loop3, float)
    T = _unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    A = np.broadcast_to(_unit(axis), P.shape)
    N = _unit(np.cross(T, A))
    if wave:
        rnd = np.random.default_rng(seed)
        ph = rnd.uniform(0, 6.28, 3)
        s = np.linspace(0, 2 * math.pi, len(P), endpoint=False)
        P = P + N * (wave * (.5 + .5 * np.sin(3 * s + ph[0]) * np.sin(7 * s + ph[1])))[:, None]
    c = min(.25 * thick, .0003)
    w = width / 2
    sec = [(lift, -w + c), (lift + thick - c, -w), (lift + thick, -w + c), (lift + thick, w - c), (lift + thick - c, w), (lift, w - c)]
    b.sweep(P, sec, mat, closed=True, frames=(T, N, -A), uv=False)
    return P, T, N


def _tie_into(b, loop3, axis, width=.0036, thick=.0011, tail=.012, seed=0, mat=('nylon',), head_at=None):
    """A cable tie pulled round a closed loop: the band, the head where it locks, and the tail that sticks out of it
    (tail in metres; 0 is a tie cut flush, as a careful fitter leaves it; 0.01 to 0.04 is how most are left)."""
    rnd = random.Random(seed * 7 + 3)
    P, T, N = _band(b, loop3, axis, width, thick, mat)
    A = _unit(axis)
    i = int((rnd.random() if head_at is None else head_at) * len(P)) % len(P)
    p, t, nrm = P[i], T[i], N[i]
    hl, hw, hh = width * 1.55, width * 1.85, thick * 3.4
    M = _mat4(np.stack([t, A, nrm], 1), p + nrm * (hh / 2 + thick * .3))       # x along the band, z out of the loop
    _slab(b, _rounded_rect(hl, hw, .0006, 2), -hh / 2, hh / 2, mat, .00035, M)
    L = max(float(tail), .0012)
    ang = math.radians(rnd.uniform(25, 70)) if tail > .003 else math.radians(35)
    bend = rnd.uniform(-.25, .35)
    k = 7
    s = np.linspace(0, 1, k)
    a = ang + bend * s
    seg = L / (k - 1)
    Q = [p + nrm * (hh * .55) + t * (hl * .3)]
    for q in range(1, k):
        Q.append(Q[-1] + (t * math.cos(a[q]) + nrm * math.sin(a[q])) * seg)
    Q = np.array(Q)
    w = width / 2 * .96
    # the cut end is seldom square: the last section is skewed by the cutter
    b.sweep(Q, [(-thick / 2, -w), (thick / 2, -w), (thick / 2, w), (-thick / 2, w)], mat, normal=nrm, uv=False)
    return i


def tie(at, axis=(1, 0, 0), radius=.006, around=None, normal=(0, 0, 1), width=.0036, tail=.012, color='black', seed=0,
        name=None, collection=None):
    """A cable tie with its head and its tail, round one thing or round several.

    at       a point on the axis of what it is tied round (world metres);  axis: the direction that thing runs
    radius   radius of the thing, or `around`: circles ((y, z, r), ...) in the plane across the axis, y measured
             along axis x normal and z along `normal`, when the tie holds several things together (a cable on a
             tube: around=((0, 0, .019), (0, .023, .004)))
    width    2.5, 3.6, 4.8 or 7.6 mm are the sizes sold;  tail: metres of strap left beyond the head (0: cut flush)
    color    'black' or 'natural' (the milky white of plain nylon), or any colour
    Returns the object. About 650 triangles."""
    R = _basis(axis, normal)                                         # columns: x = normal side, y, z = axis
    circles = tuple(map(tuple, around or ((0, 0, radius),)))

    def make():
        b = _B()
        loop = _belt(circles)
        _tie_into(b, np.column_stack([loop[:, 1], loop[:, 0], np.zeros(len(loop))]),
                  (0, 0, -1), width, width * .3, tail, seed, ('nylon', color))
        return b
    me = _shared('tie', (circles, width, tail, color, seed), make)
    return _obj(name or 'tie', me, collection, matrix=_mat4(R, at))


def _clip_geo(kind, d):
    """Numbers of a clip for a line of diameter d: height of the line's centre above the mounting surface, half
    the length over which the clip holds it straight, and the clip's solid parts as boxes (lo, hi) in its own
    frame (x along the line, z out of the surface)."""
    r = d / 2
    if kind == 'p':
        tb, tr = .001, .0015
        w = .012 if d < .014 else .015
        zc = r + tr + tb + tb / 2
        R = r + tr + tb / 2
        rho = .0015
        yc = math.sqrt(max(1e-9, (R + rho) ** 2 - (R - tb - rho) ** 2))
        tab = max(.013, .011 + .3 * d)
        return dict(h=zc, hold=w / 2, w=w, tb=tb, tr=tr, R=R, rho=rho, yc=yc, tab=tab,
                    solids=[((-w / 2, yc - .001, 0), (w / 2, yc + tab, 2 * tb + .004))])
    if kind == 'saddle':
        t, w, foot = .0015, .009, .008
        return dict(h=r + .0002, hold=w / 2, w=w, t=t, foot=foot,
                    solids=[((-w / 2, r + t, 0), (w / 2, r + t + foot, t + .003)), ((-w / 2, -r - t - foot, 0), (w / 2, -r - t, t + .003))])
    if kind == 'base':
        return dict(h=r + .0052, hold=.006, w=.019, solids=[((-.0095, -.0095, 0), (.0095, .0095, .0048))])
    if kind in ('tie', 'tape'):
        return dict(h=r, hold=.004 if kind == 'tie' else .012, w=.0036, solids=[])
    if kind == 'grommet':
        return dict(h=0.0, hold=.004, w=.003, solids=[])
    raise ValueError("clip kind must be 'p', 'saddle', 'base', 'tie', 'tape' or 'grommet', not %r" % (kind,))


def _p_clip(b, d, G, band='zinc'):
    """The band of a P-clip in the plane across the line, with its rubber liner."""
    tb, tr, R, rho, yc, tab, w = G['tb'], G['tr'], G['R'], G['rho'], G['yc'], G['tab'], G['w']
    zc = G['h']
    ye = yc + tab
    zf = 1.5 * tb + rho                                              # centre of the reverse bend at the neck
    a_end = math.atan2(zf - zc, yc)                                  # where the loop meets the reverse bend
    k_end = 6
    th = np.linspace(.2, math.pi / 2, k_end)                         # the half round at the end of each tab
    low = np.stack([ye - w / 2 + w / 2 * np.cos(th), np.full(k_end, tb / 2)], 1)
    loop = _arc((0, zc), R, -math.pi / 2, a_end - 2 * math.pi, 40)   # clockwise from the foot round to the neck
    neck = _arc((yc, zf), rho, a_end + math.pi, 1.5 * math.pi, 6)
    up = np.stack([ye - w / 2 + w / 2 * np.cos(th[::-1]), np.full(k_end, 1.5 * tb)], 1)
    path = np.concatenate([low, loop, neck[1:], up])
    P = np.stack([np.zeros(len(path)), path[:, 0], path[:, 1]], 1)
    T = _unit(np.gradient(P, axis=0))
    Bn = np.broadcast_to(np.array([1.0, 0, 0]), P.shape)
    N = _unit(np.cross(Bn, T))
    sc = np.ones((len(P), 2))
    sc[:k_end, 1], sc[-k_end:, 1] = np.sin(th), np.sin(th[::-1])
    c = .0002
    sec = [(-tb / 2, -w / 2 + c), (-tb / 2 + c, -w / 2), (tb / 2 - c, -w / 2), (tb / 2, -w / 2 + c), (tb / 2, w / 2 - c), (tb / 2 - c, w / 2),
           (-tb / 2 + c, w / 2), (-tb / 2, w / 2 - c)]
    b.sweep(P, sec, band, frames=(T, N, Bn), scale=sc, uv=False)
    i0, i1 = k_end, k_end + 40                                       # the liner: a channel pushed over the band
    out = np.sign(np.einsum('ij,ij->i', N[i0:i1 + 1], P[i0:i1 + 1] - np.array([0, 0, zc])))[:, None]
    W, lip, a_in, a_out = w + .0028, w / 2 - .0012, tb / 2 + tr, tb / 2 + .0005
    usec = np.array([(-a_in, -W / 2), (a_out, -W / 2), (a_out, -lip), (tb / 2 - .0001, -lip), (tb / 2 - .0001, lip), (a_out, lip), (a_out, W / 2), (-a_in, W / 2)])
    s = float(out[len(out) // 2, 0])
    if s < 0:                                                        # the frame's normal points at the line here
        usec = usec[::-1] * np.array([-1.0, 1.0])
    b.sweep(P[i0:i1 + 1], usec, 'rubber', frames=(T[i0:i1 + 1], N[i0:i1 + 1], Bn[i0:i1 + 1]), uv=False)
    return ye


def clip(kind='p', d=.008, material=None, fastener='M5', seed=0, at=None, normal=None, turn=0.0, tail=.012, name=None, collection=None):
    """What holds a line to a surface. The origin is the point on the surface under the line; the line runs along
    the clip's X and its centre is `clip_height(kind, d)` above the surface.

    'p'       a rubber-lined P-clip: steel band, liner, one bolt through both tabs
    'saddle'  a nylon saddle with a screw each side
    'base'    an adhesive tie base (a square pad with a bridge) and the cable tie through it
    'tool'    a spring-steel tool clip (two arms that grip a tube, a screw in its back)
    'spring'  a spring-steel U-nut pushed over a sheet's edge (d: the thread it takes; x points off the edge)
    'r'       an R-clip (a hairpin of spring wire) through a pin of diameter d
    d         diameter of the line (or tube, pin, thread) in metres;  fastener: size of its bolt or screw
    The fitting lines of this module (cable, hose, loom, pipe) place their own clips: see via()."""
    b = _B()
    r = d / 2
    kids = []
    if kind == 'p':
        G = _clip_geo('p', d)
        ye = _p_clip(b, d, G, material or 'zinc')
        kids.append(('bolt', dict(size=fastener, length=0, head='hex' if seed % 3 else 'button'), (0, G['yc'] + G['tab'] * .52, 2 * G['tb']), seed * 1.7))
    elif kind == 'saddle':
        G = _clip_geo('saddle', d)
        t, w, foot = G['t'], G['w'], G['foot']
        R = r + t / 2
        zc = max(G['h'], t / 2 + .0016)
        left = np.array([(-R - foot, t / 2), (-R - .0012, t / 2), (-R, t / 2 + .0012)])
        path = np.concatenate([left, _arc((0, zc), R, math.pi, 0, 16), left[::-1] * np.array([-1, 1])])
        P = np.stack([np.zeros(len(path)), path[:, 0], path[:, 1]], 1)
        T = _unit(np.gradient(P, axis=0))
        Bn = np.broadcast_to(np.array([1.0, 0, 0]), P.shape)
        c = .0003
        b.sweep(P, [(-t / 2, -w / 2 + c), (-t / 2 + c, -w / 2), (t / 2 - c, -w / 2), (t / 2, -w / 2 + c), (t / 2, w / 2 - c), (t / 2 - c, w / 2),
                    (-t / 2 + c, w / 2), (-t / 2, w / 2 - c)], material or ('nylon', 'black'), frames=(T, _unit(np.cross(Bn, T)), Bn), uv=False)
        for sgn in (-1, 1):
            kids.append(('screw', dict(size='M4' if d > .008 else 'M3', length=0, head='pan'), (0, sgn * (R + foot * .55), t), seed * 2.3 + sgn))
    elif kind == 'base':
        col = material or ('nylon', 'natural' if seed % 2 else 'black')
        _slab(b, _rounded_rect(.019, .019, .002, 2), 0, .0012, 'label', .0002)
        _slab(b, _rounded_rect(.019, .019, .002, 2), .0012, .0026, col, .0004)
        _slab(b, _rounded_rect(.0105, .0105, .0015, 2), .0026, .0048, col, .0006)
        zc = _clip_geo('base', d)['h']
        loop2 = _belt(((0, zc, r), (0, .0036, .0012)))
        loop3 = np.stack([np.zeros(len(loop2)), loop2[:, 0], loop2[:, 1]], 1)
        _tie_into(b, loop3, (1, 0, 0), .0036, .0011, tail, seed, col, head_at=.18 + .1 * (seed % 3))
    elif kind == 'tool':
        t, w = .0009, .014
        R = r + t / 2
        gap = math.radians(52)
        arc = _arc((0, R + t), R, -math.pi / 2, math.pi / 2 - gap / 2, 14)
        lipr = .003
        e = arc[-1]
        ang_e = math.atan2(e[1] - (R + t), e[0])
        lip = _arc((e[0] + lipr * math.cos(ang_e), e[1] + lipr * math.sin(ang_e)), lipr, ang_e + math.pi, ang_e + math.pi - 1.6, 5)[1:]
        right = np.concatenate([arc, lip])
        path = np.concatenate([right[::-1] * np.array([-1, 1]), right[1:]])
        P = np.stack([np.zeros(len(path)), path[:, 0], path[:, 1]], 1)
        T = _unit(np.gradient(P, axis=0))
        Bn = np.broadcast_to(np.array([1.0, 0, 0]), P.shape)
        b.sweep(P, [(-t / 2, -w / 2), (t / 2, -w / 2), (t / 2, w / 2), (-t / 2, w / 2)], material or 'spring_steel', frames=(T, _unit(np.cross(Bn, T)), Bn), uv=False)
        kids.append(('screw', dict(size='M4', length=0, head='pan'), (0, 0, t * 1.5), seed * 1.3))
    elif kind == 'spring':
        t, w, L = .0006, max(.012, 2.2 * d), max(.016, 3 * d)
        gapz = .0016
        path = np.concatenate([np.array([(L, gapz / 2 + t / 2), (.002, gapz / 2 + t / 2)]), _arc((.0, 0), gapz / 2 + t / 2, math.pi / 2, 1.5 * math.pi, 6),
                               np.array([(.002, -gapz / 2 - t / 2), (L * .92, -gapz / 2 - t / 2)])])
        P = np.stack([path[:, 0], np.zeros(len(path)), path[:, 1]], 1)
        T = _unit(np.gradient(P, axis=0))
        Bn = np.broadcast_to(np.array([0, 1.0, 0]), P.shape)
        b.sweep(P, [(-t / 2, -w / 2), (t / 2, -w / 2), (t / 2, w / 2), (-t / 2, w / 2)], material or 'spring_steel', frames=(T, _unit(np.cross(Bn, T)), Bn), uv=False)
        n = 12
        b.stack([_ring(d * .5, gapz / 2 + t + .0001, n), _ring(d * .62, gapz / 2 + t + .0009, n), _ring(d * .9, gapz / 2 + t, n)],
                material or 'spring_steel', start='open', end='open')
        for ring in b.V[-1:]:
            ring += np.array([L * .55, 0, 0])
    elif kind == 'r':
        wire = max(.0012, d * .18)
        leg = max(.03, d * 3.2)
        path = [(leg, 0)]
        path += [(leg * .08, 0)]
        path += list(_arc((leg * .08, wire * 3.2), wire * 3.2, -math.pi / 2, -1.5 * math.pi, 8)[1:])
        path += [(leg * .35, wire * 6.4 - .0004)]
        path += list(_arc((leg * .35 + r * 1.05, wire * 6.4 + r * .25), r * 1.1, math.pi * 1.05, 2 * math.pi - .1, 8))
        path += [(leg * 1.02, wire * 5.6)]
        path = np.array(path)
        P = np.stack([path[:, 0], np.zeros(len(path)), path[:, 1]], 1)
        P = _resample(P, step=wire)
        a = np.linspace(0, 2 * math.pi, 8, endpoint=False)
        b.sweep(P, np.stack([wire / 2 * np.cos(a), wire / 2 * np.sin(a)], 1), material or 'spring_steel', normal=(0, 1, 0), uv=False)
    else:
        raise ValueError("clip kind must be 'p', 'saddle', 'base', 'tool', 'spring' or 'r', not %r" % (kind,))
    key = (kind, d, repr(material), fastener, seed if kind == 'base' else seed % 6, tail)
    ob = _obj(name or 'clip_' + kind, _shared('clip', key, lambda: b), collection, at, normal, turn)
    for fn, kw, loc, tw in kids:
        k = globals()[fn](collection=collection, **kw)
        k.parent, k.location, k.rotation_euler = ob, loc, (0, 0, tw)
    return ob


def clip_height(kind, d):
    """How far above the mounting surface a clip of this kind holds the centre of a line of diameter d."""
    return _clip_geo(kind, d)['h']


# ------------------------------------------------------------------ rows of fasteners
def _instancer(name, points, eulers, src, collection=None):
    """One object that carries a copy of `src` on each of its points, turned by the point's `fit_rot`."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(points))
    me.vertices.foreach_set('co', np.asarray(points, np.float32).ravel())
    me.attributes.new('fit_rot', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(eulers, np.float32).ravel())
    ob = bpy.data.objects.new(_nm(name), me)
    _coll(collection).objects.link(ob)
    ng = bpy.data.node_groups.new(PREFIX + 'inst_' + name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')
    # Object Info supplies only one mesh. Keep the washers and nut in the
    # pattern too, each with its own transform relative to the bolt.
    join = ng.nodes.new('GeometryNodeJoinGeometry')
    for part in [src, *src.children_recursive]:
        oi = ng.nodes.new('GeometryNodeObjectInfo')
        oi.inputs['Object'].default_value = part
        oi.inputs['As Instance'].default_value = True
        geo = oi.outputs['Geometry']
        if part != src:
            rel = src.matrix_world.inverted() @ part.matrix_world
            move = ng.nodes.new('GeometryNodeTransform')
            move.inputs['Translation'].default_value = rel.translation
            move.inputs['Rotation'].default_value = rel.to_euler()
            move.inputs['Scale'].default_value = rel.to_scale()
            ng.links.new(geo, move.inputs['Geometry'])
            geo = move.outputs['Geometry']
        ng.links.new(geo, join.inputs['Geometry'])
    io = ng.nodes.new('GeometryNodeInstanceOnPoints')
    at = ng.nodes.new('GeometryNodeInputNamedAttribute')
    at.data_type = 'FLOAT_VECTOR'
    at.inputs['Name'].default_value = 'fit_rot'
    ng.links.new(gi.outputs[0], io.inputs['Points'])
    ng.links.new(join.outputs['Geometry'], io.inputs['Instance'])
    ng.links.new(at.outputs['Attribute'], io.inputs['Rotation'])
    ng.links.new(io.outputs['Instances'], go.inputs[0])
    ob.modifiers.new('fit_instances', 'NODES').node_group = ng
    return ob


def _source(ob):
    """Keep a part as the pattern of instances: in the file, out of the picture."""
    ob.hide_render = ob.hide_viewport = True
    for k in ob.children:
        _source(k)
    return ob


def _pattern(pattern, U, V, inset, spacing, count):
    """Places (u, v) in metres from the middle of a U x V rectangle."""
    hu, hv = U / 2 - inset, V / 2 - inset
    if pattern == 'corners':
        return [(-hu, -hv), (hu, -hv), (hu, hv), (-hu, hv)]
    if pattern == 'edge':
        pts = []
        for (a, b_) in (((-hu, -hv), (hu, -hv)), ((hu, -hv), (hu, hv)), ((hu, hv), (-hu, hv)), ((-hu, hv), (-hu, -hv))):
            L = math.hypot(b_[0] - a[0], b_[1] - a[1])
            k = max(1, int(round(L / spacing)))
            pts += [(a[0] + (b_[0] - a[0]) * i / k, a[1] + (b_[1] - a[1]) * i / k) for i in range(k)]
        return pts
    if pattern == 'row':
        k = count or max(2, int(round(2 * hu / spacing)) + 1)
        return [(-hu + 2 * hu * i / (k - 1), 0.0) for i in range(k)] if k > 1 else [(0.0, 0.0)]
    if pattern == 'ring':
        rad = min(hu, hv)
        k = count or max(3, int(round(2 * math.pi * rad / spacing)))
        return [(rad * math.cos(2 * math.pi * i / k), rad * math.sin(2 * math.pi * i / k)) for i in range(k)]
    if pattern == 'grid':
        ku, kv = max(2, int(round(2 * hu / spacing)) + 1), max(2, int(round(2 * hv / spacing)) + 1)
        return [(-hu + 2 * hu * i / (ku - 1), -hv + 2 * hv * j / (kv - 1)) for i in range(ku) for j in range(kv)]
    return [tuple(p) for p in pattern]


def _against(panel, lo, hi, axis, sign, reach=.03):
    """Whether another object lies within `reach` of the middle of a face of the panel's box (a wall behind it)."""
    p = Vector(((lo + hi) / 2).tolist())
    n = Vector((0.0, 0.0, 0.0))
    n[axis] = sign
    way = (panel.matrix_world.to_3x3() @ n).normalized()
    o = panel.matrix_world @ p                                       # from the middle of the sheet outwards
    far = abs(float(hi[axis] - lo[axis])) * abs(float(panel.matrix_world.to_scale()[axis])) / 2 + reach
    dg = bpy.context.evaluated_depsgraph_get()
    gone = 0.0
    for _ in range(6):
        hit, loc, nrm, _, ob, _ = bpy.context.scene.ray_cast(dg, o, way, distance=2.0)
        if not hit:
            return False
        gone += (loc - o).length + 1e-5
        if ob.name != panel.name and not (ob.parent is not None and ob.parent.name == panel.name):
            # near enough, or the ray leaves a thing it was already in: one whose face touches the sheet's
            return gone <= far or float(nrm @ way) > 0
        o = loc + way * 1e-5
    return False


def fasten(panel, pattern='corners', size='M5', head='button', part=None, inset=None, spacing=None, count=None, face=None,
           seed=0, turn=True, tilt_deg=.7, seat_mm=.08, wander_mm=.25, missing=0.0, instances=True, name=None,
           collection=None, **part_args):
    """Fasteners on a panel, as one object of instances: the corners, the whole edge, a row, a ring or a grid, at
    the spacing a fitter would choose, each turned as it happened to stop and seated a hair differently.

    panel     the object they hold. They are put on the face of its bounding box named by `face` ('+Z', '-X' ...
              in the panel's own axes) and dropped onto its real surface there, so a curved lid works too. Default:
              +Z, or for a sheet that stands (its thin way is its own X or Y) the + face of that axis, or the -
              face when something lies against the + one within 30 mm (a wall). The line FITOUT fasten says
              which face was taken: name it yourself when the other side is the one that shows
    pattern   'corners', 'edge' (corners and along every side), 'row' (along the panel's own X through the
              middle), 'ring', 'grid', or a list of (u, v) places in metres from the middle of the face
    part      the fastener: an object made by bolt(), screw(), rivet(), quarter_turn() ...; or leave it out and
              give size, head and any other argument of bolt() (rivets: part=parts.rivet('4.0'))
    inset     distance of the outer ones from the panel's edge (default: about two head widths)
    spacing   target distance between neighbours (default 14 thread diameters, 8 for rivets: 70 mm for M5)
    count     number in a row or a ring instead of a spacing
    turn      True: each head stops at its own angle; False: all in line (only careful builders do that)
    tilt_deg, seat_mm, wander_mm   how unevenly they sit: tilt, height, and position (a hand-drilled row)
    missing   share of the places left empty (0.05: one in twenty)
    instances False gives real objects (linked copies sharing the mesh) instead of one instancing object
    Returns the instancing object (or the list of copies), parented to the panel. `fit_count` and `fit_tris` on
    it say what it holds; the pattern part itself is kept in the file, hidden."""
    rnd = random.Random(seed * 101 + 17)
    if part is None:
        part = bolt(size, length=part_args.pop('length', 0), head=head, collection=collection, **part_args)
        dk = _head_size(_dims(size), head)[0]
        d = _dims(size)['d']
    else:
        xy = np.array([v.co[:2] for v in part.data.vertices])
        dk = float(np.abs(xy).max()) * 2 or .008
        d = dk / 1.9
    is_rivet = part.data.name.startswith(PREFIX + 'rivet')
    inset = float(inset if inset is not None else max(1.25 * dk, .008))
    spacing = float(spacing if spacing is not None else (8 if is_rivet else 14) * d)
    bpy.context.view_layer.update()
    bb = np.array([list(c) for c in panel.bound_box])
    lo, hi = bb.min(0), bb.max(0)
    sc = np.array(panel.matrix_world.to_scale())
    if face is None:
        ext = np.abs((hi - lo) * sc)
        thin = int(np.argmin(ext))
        face = '+' + 'XYZ'[thin] if thin != 2 and ext[thin] < .2 * np.sort(ext)[1] else '+Z'
        if face != '+Z' and _against(panel, lo, hi, thin, 1.0) and not _against(panel, lo, hi, thin, -1.0):
            face = '-' + 'XYZ'[thin]                                 # its + face lies against a wall: the other one shows
    ax = 'XYZ'.index(face[-1].upper())
    sgn = -1.0 if face.startswith('-') else 1.0
    ua, va = [(1, 2), (2, 0), (0, 1)][ax]
    if sgn < 0:
        ua, va = va, ua
    U, V = (hi[ua] - lo[ua]) * sc[ua], (hi[va] - lo[va]) * sc[va]
    mid = (lo + hi) / 2
    places = _pattern(pattern, U, V, inset, spacing, count)
    dg = bpy.context.evaluated_depsgraph_get()
    pe = panel.evaluated_get(dg)
    Mw = np.array(panel.matrix_world)
    Nw = np.linalg.inv(Mw[:3, :3]).T
    nloc = np.zeros(3)
    nloc[ax] = sgn
    pts, eul = [], []
    missed = 0
    for u, v in places:
        if rnd.random() < missing:
            continue
        u, v = u + rnd.uniform(-1, 1) * wander_mm * _MM, v + rnd.uniform(-1, 1) * wander_mm * _MM
        p = mid.copy()
        p[ua], p[va] = mid[ua] + u / sc[ua], mid[va] + v / sc[va]
        p[ax] = (hi[ax] if sgn > 0 else lo[ax])
        nrm = nloc
        if panel.type == 'MESH':
            start = p + nloc * (abs(hi[ax] - lo[ax]) * .05 + 1e-4)
            ok, loc, hn, _ = pe.ray_cast(Vector(start), Vector(-nloc))
            if not ok and not part.get('fit_sunk'):
                missed += 1
                continue                                             # a hole in the panel there: no fastener
            if ok:                                                   # (a sunk head goes into its hole, on the face itself)
                p, nrm = np.array(loc), np.array(hn)
        pw = Mw[:3, :3] @ p + Mw[:3, 3]
        nw = _unit(Nw @ nrm)
        R = _mat4(_basis(nw)) @ Matrix.Rotation(rnd.uniform(0, 2 * math.pi) if turn else 0.0, 4, 'Z')
        R = R @ Matrix.Rotation(math.radians(rnd.gauss(0, tilt_deg)), 4, 'X') @ Matrix.Rotation(math.radians(rnd.gauss(0, tilt_deg)), 4, 'Y')
        lift = np.array(R.col[2][:3]) * part.get('fit_seat_lift', 0.0)
        pts.append(pw + lift + nw * (rnd.uniform(-.3, 1.0) * seat_mm * _MM))
        eul.append(tuple(R.to_euler()))
    if missed and not isinstance(pattern, str):
        _warn('FITOUT WARNING  %s has no surface at %d requested fastener positions. Place bolts over holes explicitly.'
              % (panel.name, missed))
    if not pts:
        _warn('FITOUT WARNING  fasten put nothing on %s: its face %s is %.0f x %.0f mm and the outer fasteners sit %.0f mm in from the '
              'edge; name the face that shows (face=\'+X\', \'-Y\' ... in the panel\'s own axes) or give inset'
              % (panel.name, face, abs(U) * 1000, abs(V) * 1000, inset * 1000))
    nm = name or ('%s_%s' % (panel.name, part.name))
    per = tris(part)
    if instances:
        _source(part)
        ob = _instancer(nm, pts, eul, part, collection)
        ob['fit_count'], ob['fit_tris'] = len(pts), per * len(pts)
        _child(ob, panel)
        out = ob
    else:
        out = []
        def linked_copy(src):
            c = src.copy()
            _coll(collection).objects.link(c)
            for child in src.children:
                linked_copy(child).parent = c
            return c
        if not pts:
            _source(part)
        for i, (p, e) in enumerate(zip(pts, eul)):
            c = linked_copy(part) if i else part
            c.location, c.rotation_euler = [float(x) for x in p], e
            out.append(_child(c, panel))
    _say('fasten', panel=panel.name, part=part.name, face=face, count=len(pts), tris=per * len(pts))
    return out


# ------------------------------------------------------------------ sheet: plates with holes, folded brackets, pressed panels
def _fill(loops):
    """Triangles that fill the flat region between closed 2D loops (the first is the outline, the others holes)."""
    bm = bmesh.new()
    edges, pts = [], []
    for L in loops:
        vs = [bm.verts.new((float(x), float(y), 0.0)) for x, y in L]
        pts += [(float(x), float(y)) for x, y in L]
        edges += [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bm.verts.index_update()
    res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges, normal=(0, 0, 1))
    tris = np.array([[v.index for v in f.verts] for f in res['geom'] if isinstance(f, bmesh.types.BMFace)], np.int64).reshape(-1, 3)
    bm.free()
    pts = np.array(pts, float)
    a, b_, c = pts[tris[:, 0]], pts[tris[:, 1]], pts[tris[:, 2]]
    neg = ((b_[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b_[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) < 0
    tris[neg] = tris[neg][:, ::-1]
    return pts, tris


def _tf(M, P):
    if M is None:
        return np.asarray(P, float)
    Mn = np.array(M)
    return np.asarray(P, float) @ Mn[:3, :3].T + Mn[:3, 3]


def _plate_into(b, outline, holes=(), t=.003, mat='steel', M=None, e=.0003, open_edges=(), hole_n=20, nominal=False):
    """A flat plate in the XY plane, t thick about z = 0: any outline (counter-clockwise), round holes, chamfered
    edges. holes: (x, y, r) plain, or (x, y, r, 'swage', depth) for a lightening hole whose rim is pressed down
    into a flare, or (x, y, r, 'dimple', depth) for the cone a flush rivet sits in, or (x, y, r, 'csk', depth) for
    a hole with a machined countersink. open_edges: indices of
    outline edges that get no wall (where another piece carries on)."""
    outline = np.asarray(outline, float)
    loops, flares, walled = [outline], [], [True]
    for hd in holes:
        if isinstance(hd, np.ndarray):                               # a hole of any shape: its outline, counter-clockwise
            loops.append(hd[::-1])
            walled.append(True)
            continue
        x, y, rr = hd[:3]
        a = np.linspace(0, 2 * math.pi, hole_n, endpoint=False)
        flared = len(hd) > 3 and hd[3] != 'plain'
        if flared:
            depth = hd[4] if len(hd) > 4 else (.35 * rr if hd[3] == 'swage' else min(rr, .85 * t) if hd[3] == 'csk' else .5 * rr)
            fw = depth + .00015 if hd[3] == 'csk' else max(.0025, depth * (1.1 if hd[3] == 'swage' else 1.0))
            flares.append((x, y, rr, fw, depth, hd[3]))
            rr = rr + fw
        loops.append(np.stack([x + rr * np.cos(a), y + rr * np.sin(a)], 1)[::-1])
        walled.append(not flared)
    z = t / 2
    opened = set(open_edges)
    for li, L in enumerate(loops):
        if not walled[li]:
            continue
        k = len(L)
        ed = np.roll(L, -1, 0) - L
        en = _unit(np.stack([ed[:, 1], -ed[:, 0]], 1))               # out of the material, for outline and holes alike
        if li == 0 and opened:
            keep = np.array([j not in opened for j in range(k)], float)[:, None]
            vn = en * keep + np.roll(en * keep, 1, 0)
            vn = np.where(np.linalg.norm(vn, axis=1, keepdims=True) > 1e-9, _unit(vn), 0.0)
        else:
            vn = _unit(en + np.roll(en, 1, 0))
        if nominal:                    # chamfer inside the stock and outside the bore
            off = L
            loops[li] = L = L - vn * e
        else:
            off = L + vn * e
        R = np.stack([np.column_stack([L, np.full(k, z)]), np.column_stack([off, np.full(k, z - e)]),
                      np.column_stack([off, np.full(k, -z + e)]), np.column_stack([L, np.full(k, -z)])])
        base = b.add(_tf(M, R.reshape(-1, 3)), [], mat)
        q = [(i * k + j, (i + 1) * k + j, (i + 1) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(3) for j in range(k)
             if not (li == 0 and j in opened)]
        b.F.append((np.array(q, np.int64) + base, b.slot(mat)))
    pts, tris = _fill(loops)
    b.add(_tf(M, np.column_stack([pts, np.full(len(pts), z)])), tris, mat)
    b.add(_tf(M, np.column_stack([pts, np.full(len(pts), -z)])), tris[:, ::-1], mat)
    for x, y, rr, fw, depth, kind in flares:
        a = np.linspace(0, 2 * math.pi, hole_n, endpoint=False)[::-1]
        top, bot = [], []
        if kind == 'csk':                                            # machined: a 90 degree cone, the bore, the flat under side
            for r_, z_ in ((rr + fw, z), (rr, z - depth), (rr, -z), (rr + fw, -z)):
                top.append(np.stack([x + r_ * np.cos(a), y + r_ * np.sin(a), np.full(hole_n, z_)], 1))
            b.stack([_tf(M, r_) for r_ in top], mat, start='open', end='open')
            b.deg[len(b.F) - 1] = 30.0
            continue
        for ph in np.linspace(0, math.pi / 2, 5 if kind == 'swage' else 2):
            if kind == 'swage':
                r_, z_ = rr + fw * (1 - math.sin(ph)), z - depth * (1 - math.cos(ph))
                o = (t * math.sin(ph), -t * math.cos(ph))
            else:
                r_, z_ = rr + fw * (1 - ph / (math.pi / 2)), z - depth * ph / (math.pi / 2)
                o = (t * .7, -t * .7) if ph > 0 else (0.0, -t)
            top.append(np.stack([x + r_ * np.cos(a), y + r_ * np.sin(a), np.full(hole_n, z_)], 1))
            bot.append(np.stack([x + (r_ + o[0]) * np.cos(a), y + (r_ + o[0]) * np.sin(a), np.full(hole_n, z_ + o[1])], 1))
        b.stack([_tf(M, r_) for r_ in top + bot[::-1]], mat, start='open', end='open')
    return b


def plate(size=(.2, .12), thickness=.003, holes=(), corner=.004, outline=None, material='alu', at=None, normal=None, turn=0.0,
          name=None, collection=None):
    """A flat plate with holes: a footrest, a blanking plate, a lightened bracket, a gusset. It lies in its own XY
    plane, centred, `thickness` thick about z = 0 (so `at` is its middle).

    size      (width, height) of a rectangle with rounded corners (`corner` is the radius), or give `outline`:
              any closed polygon as (x, y) points, counter-clockwise
    holes     (x, y, d) a plain hole of diameter d;  (x, y, d, 'swage') a lightening hole with its rim pressed
              down into a flare (the mark of a made part);  (x, y, d, 'dimple') the cone for a flush rivet;
              (x, y, d, 'csk') a hole with a machined countersink for a countersunk screw of thread d: put the
              screw in with fasten(plate, [(x, y), ...], head='csk', sunk=True). A fifth number is the depth
              of the pressing or the countersink. Holes may sit anywhere, in any pattern
    material  kind of `material()`: 'alu', 'steel', 'stainless', ('paint', 'grey') ...
    Fasten it with fasten(plate, 'corners', ...): the heads cover their holes, so those need not be cut."""
    o = _rounded_rect(size[0], size[1], corner) if outline is None else np.asarray(outline, float)
    hs = [(h[0], h[1], h[2] / 2) + tuple(h[3:]) for h in holes]
    key = (np.round(o, 5).tolist(), round(thickness, 5), [tuple(h) for h in hs], repr(material))
    me = _shared('plate', key, lambda: _plate_into(_B(), o, hs, thickness, material, e=min(.0004, thickness * .2), nominal=True))
    return _obj(name or 'plate', me, collection, at, normal, turn)


def bracket(legs=(.04, .05), angles=(90,), width=.03, thickness=.002, radius=None, holes='auto', hole=.0065, relief=True,
            material='zinc', at=None, normal=None, turn=0.0, name=None, collection=None):
    """A bracket folded from sheet: flat legs joined by bends with a real inside radius.

    legs      lengths of the flat legs along the strip, metres ((.04, .05): an angle bracket; three legs and two
              angles: a Z or a U);  angles: the fold between each two legs in degrees (positive folds up)
    radius    inside radius of the folds (default: the thickness, as a press brake leaves it)
    holes     'auto': one hole of diameter `hole` in the middle of each leg; or (leg index, along, across, d) ...
    relief    the fold is narrower than the legs by a relief cut at each end (what a laser-cut bracket has)
    The first leg lies in the XY plane from the origin along +X, z = 0 in the middle of the sheet."""
    t, w = float(thickness), float(width)
    rin = t if radius is None else float(radius)
    rho = min(1.6 * t, w * .12) if relief else 0.0

    def make():
        b = _B()
        F = Matrix.Identity(4)
        n = len(legs)
        for i, L in enumerate(legs):
            hs = []
            if holes == 'auto':
                if L > 2.4 * hole:
                    hs = [(L / 2, 0.0, hole / 2)]
            else:
                hs = [(h[1], h[2], h[3] / 2) for h in holes if h[0] == i]
            cr = min(.003, w * .15)
            # the outline, counter-clockwise: lower edge, right end, upper edge, left end. A free end of the strip
            # has rounded corners; an end that meets a fold has the shoulder of the relief cut
            left_free, right_free = i == 0, i == n - 1
            pts = []
            if left_free:
                pts += list(_arc((cr, -w / 2 + cr), cr, math.pi, 1.5 * math.pi, 3))
            else:
                pts += [(0, -w / 2 + rho), (rho * .3, -w / 2 + rho * .3), (rho, -w / 2)] if rho else [(0, -w / 2)]
            if right_free:
                pts += list(_arc((L - cr, -w / 2 + cr), cr, 1.5 * math.pi, 2 * math.pi, 3)) + list(_arc((L - cr, w / 2 - cr), cr, 0, math.pi / 2, 3))
            else:
                pts += ([(L - rho, -w / 2), (L - rho * .3, -w / 2 + rho * .3), (L, -w / 2 + rho), (L, w / 2 - rho), (L - rho * .3, w / 2 - rho * .3), (L - rho, w / 2)]
                        if rho else [(L, -w / 2), (L, w / 2)])
            if left_free:
                pts += list(_arc((cr, w / 2 - cr), cr, math.pi / 2, math.pi, 3))
            else:
                pts += [(rho, w / 2), (rho * .3, w / 2 - rho * .3), (0, w / 2 - rho)] if rho else [(0, w / 2)]
            pts = np.array(pts, float)
            opened = []
            for j in range(len(pts)):                                # the edges that lie on a fold line stay open
                p, q = pts[j], pts[(j + 1) % len(pts)]
                if abs(p[0] - q[0]) < 1e-9 and ((abs(p[0]) < 1e-9 and not left_free) or (abs(p[0] - L) < 1e-9 and not right_free)):
                    opened.append(j)
            _plate_into(b, pts, hs, t, material, F, min(.0003, t * .2), opened, 14)
            F = F @ Matrix.Translation((L, 0, 0))
            if i < n - 1:
                th = math.radians(angles[i])
                sg = 1.0 if th >= 0 else -1.0
                R = rin + t / 2
                k = max(3, int(abs(angles[i]) / 12))
                ph = np.linspace(0, abs(th), k + 1)
                loc = np.stack([R * np.sin(ph), np.zeros(k + 1), sg * R * (1 - np.cos(ph))], 1)
                Tn = np.stack([np.cos(ph), np.zeros(k + 1), sg * np.sin(ph)], 1)
                Nn = np.stack([-sg * np.sin(ph), np.zeros(k + 1), np.cos(ph)], 1)
                Fn = np.array(F)
                P, Tw, Nw = loc @ Fn[:3, :3].T + Fn[:3, 3], Tn @ Fn[:3, :3].T, Nn @ Fn[:3, :3].T
                hw, c = w / 2 - rho, min(.0003, t * .2)
                sec = [(-t / 2, -hw + c), (-t / 2 + c, -hw), (t / 2 - c, -hw), (t / 2, -hw + c), (t / 2, hw - c), (t / 2 - c, hw), (-t / 2 + c, hw), (-t / 2, hw - c)]
                b.sweep(P, sec, material, frames=(Tw, Nw, np.cross(Tw, Nw)), caps=False, uv=False)
                F = F @ Matrix.Translation((R * math.sin(abs(th)), 0, sg * R * (1 - math.cos(abs(th))))) @ Matrix.Rotation(-th, 4, 'Y')
        return b
    key = (tuple(legs), tuple(angles), w, t, rin, repr(holes), hole, relief, repr(material))
    return _obj(name or 'bracket', _shared('bracket', key, make), collection, at, normal, turn)


def sheet(size=(.4, .3), thickness=.001, beads=(), dimples=(), ribs=0, cross=False, bead_width=.014, depth=.004, margin=.02,
          material='alu', cell=None, at=None, normal=None, turn=0.0, name=None, collection=None):
    """A pressed panel: thin sheet with stiffening beads and dimples pushed into it (a floor panel, a door lining, a
    firewall, a cover). It lies in its XY plane, centred, the pressings rising along +Z.

    beads     ((x0, y0), (x1, y1)) lines, each a rounded rib `bead_width` wide and `depth` high (give a third and
              fourth number per bead for its own width and depth; a negative depth presses it downwards)
    ribs      instead: this many parallel ribs along the panel's longer side;  cross=True: the X pressed into a
              flat panel to stop it drumming
    dimples   (x, y, diameter[, depth]) round pressings
    margin    how far pressings made by `ribs` and `cross` stay from the edge
    cell      size of the mesh's squares. Default: a fifth of the narrowest pressing where a pressing changes the
              height (across a bead, at its ends, round a dimple) and up to 30 mm where the sheet is flat or runs
              along a straight bead, so a large panel costs what its pressings cost. A number: that square all
              over (the cost goes with the area: 0.4 x 0.3 m at 2.8 mm is 45,000 triangles)
    material  'alu' (bright sheet), or any kind: ('plastic', 'black') is a moulded panel, ('paint', 'white') a
              painted one"""
    W, H = size
    bd = [tuple(b_) + (bead_width, depth)[len(b_) - 2:] for b_ in beads]
    if ribs:
        along_x = W >= H
        for i in range(ribs):
            f = (i + .5) / ribs
            bd.append((((-W / 2 + margin, -H / 2 + H * f), (W / 2 - margin, -H / 2 + H * f)) if along_x else
                       ((-W / 2 + W * f, -H / 2 + margin), (-W / 2 + W * f, H / 2 - margin))) + (bead_width, depth))
    if cross:
        bd += [((-W / 2 + margin, -H / 2 + margin), (W / 2 - margin, H / 2 - margin), bead_width, depth),
               ((-W / 2 + margin, H / 2 - margin), (W / 2 - margin, -H / 2 + margin), bead_width, depth)]
    dm = [tuple(d) + (depth,)[len(d) - 3:] for d in dimples]
    narrow = min([b_[2] for b_ in bd] + [d[2] for d in dm] + [.05])
    cs = cell or max(.0015, narrow / 5)
    fine = cell is None
    sx, sy = [], []                                                  # where along X and along Y the height changes
    for (p0, p1, bw, dp) in bd:
        (x0, y0), (x1, y1), r_ = p0, p1, bw / 2 + cs
        if abs(y1 - y0) < 1e-9:                                      # a bead along X: across it, and at its two ends
            sy.append((y0 - r_, y0 + r_))
            sx += [(min(x0, x1) - r_, min(x0, x1) + cs), (max(x0, x1) - cs, max(x0, x1) + r_)]
        elif abs(x1 - x0) < 1e-9:
            sx.append((x0 - r_, x0 + r_))
            sy += [(min(y0, y1) - r_, min(y0, y1) + cs), (max(y0, y1) - cs, max(y0, y1) + r_)]
        else:                                                        # a slanting one: all over its box
            sx.append((min(x0, x1) - r_, max(x0, x1) + r_))
            sy.append((min(y0, y1) - r_, max(y0, y1) + r_))
    for (x, y, dd, dp) in dm:
        sx.append((x - dd / 2 - cs, x + dd / 2 + cs))
        sy.append((y - dd / 2 - cs, y + dd / 2 + cs))

    def lines(lo, hi, spans):
        """Grid lines from lo to hi: `cs` apart inside the spans, up to 30 mm apart between them."""
        if not fine:
            return np.linspace(lo, hi, max(2, int(round((hi - lo) / cs)) + 1))
        cuts = sorted(set([lo, hi] + [round(min(max(c, lo), hi), 6) for sp in spans for c in sp]))
        out = [lo]
        for a_, b_ in zip(cuts, cuts[1:]):
            mid = (a_ + b_) / 2
            step = cs if any(s0 <= mid <= s1 for s0, s1 in spans) else max(cs, min(10 * cs, .03))
            k = max(1, int(math.ceil((b_ - a_) / step - 1e-9)))
            out += [a_ + (b_ - a_) * q / k for q in range(1, k + 1)]
        return np.array(out)

    def make():
        X, Y = np.meshgrid(lines(-W / 2, W / 2, sx), lines(-H / 2, H / 2, sy), indexing='ij')
        Z = np.zeros_like(X)
        for (p0, p1, bw, dp) in bd:
            p0, p1 = np.array(p0, float), np.array(p1, float)
            dv = p1 - p0
            tt = np.clip(((X - p0[0]) * dv[0] + (Y - p0[1]) * dv[1]) / max(1e-12, float(dv @ dv)), 0, 1)
            dist = np.hypot(X - (p0[0] + tt * dv[0]), Y - (p0[1] + tt * dv[1]))
            prof = np.cos(np.clip(dist / (bw / 2), 0, 1) * math.pi / 2) ** 2 * dp
            Z = np.where(np.abs(prof) > np.abs(Z), prof, Z)
        for (x, y, dd, dp) in dm:
            dist = np.hypot(X - x, Y - y)
            prof = np.cos(np.clip(dist / (dd / 2), 0, 1) * math.pi / 2) ** 2 * dp
            Z = np.where(np.abs(prof) > np.abs(Z), prof, Z)
        b = _B()
        top = np.stack([X, Y, Z + thickness / 2], 2)
        b.grid(top, material)
        b.grid(np.stack([X, Y, Z - thickness / 2], 2), material, flip=True)
        rim = np.concatenate([top[:, 0], top[-1, 1:], top[-2::-1, -1], top[0, -2:0:-1]])   # round the edge, counter-clockwise
        low = rim - np.array([0, 0, thickness])
        b.grid(np.stack([rim, low], 0), material, wrap_v=True)
        return b
    key = (W, H, thickness, repr(bd), repr(dm), cs, fine, repr(material))
    return _obj(name or 'sheet', _shared('sheet', key, make), collection, at, normal, turn)


# ------------------------------------------------------------------ frames of tube
def _fillet_path(pts, radius, step_deg=10.0):
    """A polyline through corner points with every corner rounded to `radius`: the bend a tube bender makes."""
    pts = [np.asarray(p, float) for p in pts]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        u, v = _unit(pts[i] - pts[i - 1]), _unit(pts[i + 1] - pts[i])
        th = math.acos(float(np.clip(np.dot(u, v), -1, 1)))
        if th < math.radians(1.0) or radius <= 0:
            out.append(pts[i])
            continue
        T = min(radius * math.tan(th / 2), .45 * np.linalg.norm(pts[i] - pts[i - 1]), .45 * np.linalg.norm(pts[i + 1] - pts[i]))
        R = T / math.tan(th / 2)
        A = pts[i] - u * T
        C = pts[i] + _unit(v - u) * (R / math.cos(th / 2))
        n_in = _unit(C - A)
        k = max(2, int(math.ceil(math.degrees(th) / step_deg)))
        for q in range(k + 1):
            ph = th * q / k
            out.append(C + R * (-n_in * math.cos(ph) + u * math.sin(ph)))
    out.append(pts[-1])
    return np.array(out)


def _seg_dist(P, C):
    """For points P (m, 3) and a polyline C: the nearest point on it, the index of its segment, and the distance."""
    A, D = C[:-1], C[1:] - C[:-1]
    l2 = np.maximum((D * D).sum(1), 1e-18)
    best, bq, bi = np.full(len(P), np.inf), np.zeros((len(P), 3)), np.zeros(len(P), np.int64)
    for s in range(len(A)):
        t = np.clip(((P - A[s]) @ D[s]) / l2[s], 0, 1)
        q = A[s] + t[:, None] * D[s]
        dist = np.linalg.norm(P - q, axis=1)
        m = dist < best
        best, bq, bi = np.where(m, dist, best), np.where(m[:, None], q, bq), np.where(m, s, bi)
    return bq, bi, best


class _Tube:
    """One member of a frame: its centre line, its frames, its section; and its surface as a distance."""

    def __init__(self, C, r, section, up):
        self.C, self.r, self.section = np.asarray(C, float), r, section
        self.T, self.N, self.B = _frames(self.C, up)
        self.L = _lengths(self.C)

    def sdf(self, P):
        q, i, dist = _seg_dist(P, self.C)
        if self.section == 'round':
            return dist - self.r
        off = P - q
        return np.maximum(np.abs(np.einsum('ij,ij->i', off, self.N[i])), np.abs(np.einsum('ij,ij->i', off, self.B[i]))) - self.r

    def at(self, s):
        """Position and frame at arc length s."""
        P = np.stack([np.interp(s, self.L, self.C[:, k]) for k in range(3)], -1)
        N = _unit(np.stack([np.interp(s, self.L, self.N[:, k]) for k in range(3)], -1))
        T = _unit(np.stack([np.interp(s, self.L, self.T[:, k]) for k in range(3)], -1))
        N = _unit(N - T * np.sum(N * T, -1, keepdims=True))
        return P, T, N, np.cross(T, N)


def _tube_section(section, r, n):
    """Points and outward normals of a tube's section in its own plane (counter-clockwise)."""
    if section == 'round':
        a = np.arange(n) * (2 * math.pi / n)
        nrm = np.stack([np.cos(a), np.sin(a)], 1)
        return nrm * r, nrm
    rc = max(.12 * r, .0025)
    pts = _rounded_rect(2 * r, 2 * r, rc, 3)
    c = np.sign(pts) * (r - rc)
    nrm = _unit(pts - c)
    return pts, nrm


def _dense(pts, nrm, mult):
    """Each edge of a section cut into `mult` parts (the weld needs more points than the tube)."""
    if mult <= 1:
        return pts, nrm
    f = (np.arange(mult) / mult)[None, :, None]
    P = pts[:, None, :] * (1 - f) + np.roll(pts, -1, 0)[:, None, :] * f
    Nn = nrm[:, None, :] * (1 - f) + np.roll(nrm, -1, 0)[:, None, :] * f
    P, Nn = P.reshape(-1, 2), _unit(Nn.reshape(-1, 2))
    if np.allclose(np.linalg.norm(pts, axis=1), np.linalg.norm(pts[0])):        # a circle stays a circle
        P = Nn * np.linalg.norm(pts[0])
    return P, Nn


def _cope(E, d, off, sdf, reach, beyond=0.0):
    """Where each line of a tube's wall (through E + off, along d; d points away from the joint) meets the
    solid it is fitted to: the distance along d (negative: the tube has to run on past E to reach it). This is
    the fish-mouth a tube notcher cuts."""
    ts = np.linspace(reach, -max(.4 * reach, beyond), 120)
    P = E + off[:, None, :] + ts[None, :, None] * d
    val = sdf(P.reshape(-1, 3)).reshape(len(off), len(ts))
    inside = val <= 0
    first = np.where(inside.any(1), np.argmax(inside, 1), np.argmin(val, 1))
    hi, lo = ts[np.maximum(first - 1, 0)], ts[first]                 # hi is still outside, lo is inside
    for _ in range(14):
        mid = (hi + lo) / 2
        ins = sdf(E + off + mid[:, None] * d) <= 0
        lo, hi = np.where(ins, mid, lo), np.where(ins, hi, mid)
    return np.where(inside.any(1), hi, ts[first])


def _bolt_into(b, size, M, head='hex', mat='zinc', n=12, turn=0.0):
    """A bolt head on its washer as part of a larger mesh (M: the seat on the surface, +Z out of it)."""
    D = _dims(size)
    ri, ro, t = D['washer'][0] / 2, D['washer'][1] / 2, D['washer'][2]
    e = .18 * t
    w = _B()
    w.stack([_ring(ri, e, n), _ring(ri, t - e, n), _ring(ri + e, t, n), _ring(ro - e, t, n), _ring(ro, t - e, n),
             _ring(ro, e, n), _ring(ro - e, 0, n), _ring(ri + e, 0, n)], mat, closed=True)
    b.join(w, M)
    b.join(_fastener(D, head, None, 0, 0, n, mat), M @ Matrix.Translation((0, 0, t)) @ Matrix.Rotation(turn, 4, 'Z'))


def _grad(sdf, P, h=.0002):
    g = np.stack([sdf(P + np.eye(3)[k] * h) - sdf(P - np.eye(3)[k] * h) for k in range(3)], 1)
    return _unit(g)


def _bead(b, C, a, h, nb, nh, width, mat, kind='tig', rnd=None, closed=True):
    """A weld bead along the line C where two surfaces meet: `a` and `h` are the directions along the one and the
    other surface away from the joint, nb and nh their normals. The bead is a little uneven and has one place
    where the welder stopped and started; its ripples are in the material (UV: metres along, 0..1 across)."""
    rnd = rnd or np.random.default_rng(0)
    M = len(C)
    u = _lengths(np.concatenate([C, C[:1]]) if closed else C)
    L, uu = max(u[-1], 1e-6), u[:M]
    ph = rnd.uniform(0, 6.28, 3)
    m = 1 + .10 * np.sin(2 * math.pi * uu / L * 3 + ph[0]) + .07 * np.sin(2 * math.pi * uu / L * 7 + ph[1])
    jit = rnd.standard_normal(M + 2)
    m = m + .05 * (jit[:-2] + jit[1:-1] + jit[2:])                  # no two centimetres of a hand weld are the same width
    # the welder stops and starts again every few centimetres: a crater, a swelling where the new run laps the old
    # one, and from there ripples of another pitch
    starts = np.sort(rnd.uniform(0, L, 1 + int(L / rnd.uniform(.035, .07))))
    run = np.searchsorted(starts, uu) % len(starts)
    pitch = rnd.uniform(.75, 1.35, len(starts))[run]
    for u0 in starts:
        du = (uu - u0 + L / 2) % L - L / 2 if closed else uu - u0
        m = m + .30 * np.exp(-((du - .0015) / .0035) ** 2) - .22 * np.exp(-((du + .003) / .002) ** 2)
    m = np.maximum(m, .45)
    side = .16 * np.sin(2 * math.pi * uu / L * 2 + ph[2]) + .10 * rnd.standard_normal(len(starts))[run]   # the torch is not held dead centre
    leg = .55 * width * m
    bulge = (.20 if kind == 'tig' else .32) * width * m
    o = _unit(a + h)
    S = np.linspace(0, 1, 6)
    G = (C[:, None, :] + (leg * (1 - side))[:, None, None] * (1 - S)[None, :, None] * a[:, None, :]
         + (leg * (1 + side))[:, None, None] * S[None, :, None] * h[:, None, :]
         + (bulge[:, None] * np.sin(math.pi * S)[None, :] ** .8)[:, :, None] * o[:, None, :])
    uu_r = np.concatenate([[0.0], np.cumsum(np.diff(uu) * pitch[1:])])   # the ripples' own measure along the bead
    G[:, 0] -= nb * .0003
    G[:, -1] -= nh * .0003
    if closed:
        G = np.concatenate([G, G[:1]], 0)
        uu = np.concatenate([uu, [L]])
        uu_r = np.concatenate([uu_r, [uu_r[-1] + (L - uu[-2]) * pitch[-1]]])
    UV = np.stack(np.broadcast_arrays(uu_r[:, None] + ph[2], S[None, :]), 2)
    nrm = np.cross(G[1, 2] - G[0, 2], G[0, 3] - G[0, 2])
    b.grid(G, mat, uv=UV, flip=bool(np.dot(nrm, o[0]) < 0))
    if kind == 'mig':                                                # spatter: small balls of metal beside the bead
        for _ in range(int(L / .012)):
            i = int(rnd.integers(0, M))
            on_a = rnd.random() < .5
            side, nn = (a[i], nb[i]) if on_a else (h[i], nh[i])
            c = C[i] + side * (leg[i] + rnd.uniform(.001, .008)) + nn * .0001
            rr = rnd.uniform(.0003, .0008)
            t1 = _perp(nn)
            t2 = np.cross(nn, t1)
            ring = np.array([c + rr * (t1 * math.cos(q) + t2 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 6, endpoint=False)])
            base = b.add(np.concatenate([ring, (c + nn * rr * .8)[None]]), [(6, k, (k + 1) % 6) for k in range(6)], mat)
    return L


def tube_frame(nodes, members, diameter=.038, wall=.002, section='round', bend_radius=None, finish='paint', color='white',
               weld='tig', bead=None, caps='plug', feet=(), gussets=(), tabs=(), up=(0, 0, 1), segments=None, lod=0, seed=0,
               name='frame', collection=None):
    """A welded frame of tube: a cage, a stand, a rack, a gantry, a rail. One mesh, built the way a fabricator
    builds it: the first tube through a point runs on, every later one is notched to fit it (a fish-mouth) and
    welded all round; a tube given three or more points is bent, with a real bend radius.

    nodes       {name: (x, y, z)} or a list of points (their indices are the names), world metres
    members     tubes as tuples of node names: ('a', 'b') is straight, ('a', 'b', 'c') is one tube bent at b. A
                last item {'d': .025} gives that tube its own diameter. Order matters: list the main tubes first;
                where a tube's end lands on another tube (at a node or anywhere along it) it is notched and welded
    diameter    outside diameter (round) or side (square);  section: 'round' or 'square';  wall: for open ends
    bend_radius centre-line radius of bends (default 3 diameters, what a bender does without wrinkling)
    finish      'paint' (powder coat in `color`: the beads show as shape under the paint), 'bare' (bare steel:
                the beads are raw weld and the tube beside them carries the temper colours), or any kind of
                `material()` ('stainless', 'alu', 'black_oxide')
    weld        'tig' (a flat, even stack of ripples), 'mig' (a rounder bead and some spatter), None (no beads)
    bead        width of the beads (default a seventh of the diameter, 3.5 to 7 mm)
    caps        free ends: 'plug' (a plastic plug), 'weld' (a welded disc), 'open' (the wall shows)
    feet        node names whose tube end gets a foot plate, bolted down with four bolts: a list, or
                {name: {'size': (.1, .1), 'thick': .005, 'normal': (0, 0, 1), 'bolts': 'M8'}}. The plate lies
                across `normal` (default: the world axis nearest to the tube), and the tube is cut to sit on it
    gussets     (node, towards_a, towards_b[, leg]): a triangular plate welded into the corner at `node` between
                the tubes that run towards those two nodes
    tabs        (point, direction[, {'size': (w, l), 'thick': .003, 'hole': .008, 'across': False}]): a mounting
                tab with a hole, welded to the tube nearest to `point`, standing out along `direction`
    up          for square tube: the direction one pair of its faces looks
    A tube that ends at the corner point of a bent tube is run on until it meets the bend.
    Returns the frame, one mesh. `fit_members` on it holds the centre lines, and on_tube(frame, point) finds
    the tube near a point, for clamps, padding, ties and clips. A painted frame costs about 1,000 triangles per joint, a bare one (ripples in the
    bead, the tinted rings beside it) three to four times that."""
    rnd = np.random.default_rng(seed * 13 + 5)
    Pn = nodes if isinstance(nodes, dict) else dict(enumerate(nodes))
    Pn = {k: np.asarray(v, float) for k, v in Pn.items()}
    D0 = float(diameter)
    Rb = 3.0 * D0 if bend_radius is None else float(bend_radius)
    mat = ('paint', color) if finish == 'paint' else 'steel' if finish == 'bare' else finish
    wmat = mat if finish == 'paint' else 'weld'
    heat = finish == 'bare' and weld
    nseg = segments or ((48, 16, 10) if heat else (24, 16, 10))[lod]   # the temper colours need points to lie on
    b = _B()
    tubes = []
    for m in members:
        opt = m[-1] if isinstance(m[-1], dict) else {}
        keys = list(m[:-1]) if opt else list(m)
        r = opt.get('d', D0) / 2
        tubes.append(_Tube(_fillet_path([Pn[k] for k in keys], opt.get('bend', Rb * (2 * r / D0))), r, section, up))
        tubes[-1].keys = keys
    feet = {k: {} for k in feet} if not isinstance(feet, dict) else feet
    foot_at = {k: Pn[k] for k in feet}
    # ---- what each end meets: tubes that pass by, or that ended here before it
    ends = []
    for i, tb in enumerate(tubes):
        for e in (0, 1):
            E = tb.C[0] if e == 0 else tb.C[-1]
            hosts, later, gap = [], 0.0, 0.0
            for j, o in enumerate(tubes):
                if j == i:
                    continue
                _, _, dist = _seg_dist(E[None], o.C)
                if dist[0] > .6 * o.r:
                    # a bent tube cuts its corner: a tube that ends at that corner point is run on to the bend
                    if any(np.linalg.norm(E - Pn[k]) < 1e-6 for k in o.keys[1:-1]):
                        hosts.append(j)
                        gap = max(gap, float(dist[0]) + o.r)
                    continue
                if min(np.linalg.norm(E - o.C[0]), np.linalg.norm(E - o.C[-1])) < .6 * o.r:
                    if j < i:
                        hosts.append(j)
                    else:
                        later = max(later, o.r)
                else:
                    hosts.append(j)
            foot = next((k for k, p in foot_at.items() if np.linalg.norm(E - p) < 1e-6), None)
            ends.append(dict(tube=i, end=e, hosts=hosts, later=later, foot=foot, gap=gap))
    for en in ends:                                                  # a tube that others will be fitted to runs on past the point
        if not en['hosts'] and en['later'] > 0 and en['foot'] is None:
            tb = tubes[en['tube']]
            ext = en['later'] * 1.15
            if en['end'] == 0:
                tb.C[0] = tb.C[0] - _unit(tb.C[1] - tb.C[0]) * ext
            else:
                tb.C[-1] = tb.C[-1] + _unit(tb.C[-1] - tb.C[-2]) * ext
            tb.L = _lengths(tb.C)
            en['cap'] = 'weld'
    # ---- the tubes, with their ends cut to fit
    welds, plates, bolts = [], [], []
    for i, tb in enumerate(tubes):
        sec, secn = _tube_section(section, tb.r, nseg)
        k = len(sec)
        circ = _lengths(np.concatenate([sec, sec[:1]]))[-1]
        mult = max(1, int(math.ceil(circ / (k * .0013)))) if (weld and lod == 0) else 1
        dsec, dnrm = _dense(sec, secn, mult)
        Ltot = tb.L[-1]
        # A rounded-up end would fail the x <= Ltot test, losing the last span.
        stations = set(tb.L.tolist())
        cut = {}
        for en in (ends[2 * i], ends[2 * i + 1]):
            e = en['end']
            E = tb.C[0] if e == 0 else tb.C[-1]
            dvec = _unit(tb.C[1] - tb.C[0]) if e == 0 else _unit(tb.C[-2] - tb.C[-1])
            N0, B0 = (tb.N[0], tb.B[0]) if e == 0 else (tb.N[-1], tb.B[-1])
            off = dsec[:, 0:1] * N0 + dsec[:, 1:2] * B0
            nb = dnrm[:, 0:1] * N0 + dnrm[:, 1:2] * B0
            seg_len = np.linalg.norm(tb.C[1] - tb.C[0]) if e == 0 else np.linalg.norm(tb.C[-1] - tb.C[-2])
            sdf = None
            if en['foot'] is not None:
                fo = dict(feet[en['foot']])
                fn = np.asarray(fo['normal'], float) if 'normal' in fo else None
                if fn is None:
                    fn = np.zeros(3)
                    ax = int(np.argmax(np.abs(dvec)))
                    fn[ax] = np.sign(dvec[ax])
                fn = _unit(fn) * (1 if np.dot(fn, dvec) > 0 else -1)
                th = fo.get('thick', .005)                           # the node is on the floor: the plate lies on it
                sdf = lambda P, E=E, fn=fn, th=th: (P - E) @ fn - th   # noqa: E731
                plates.append((E, fn, fo, tb.r))
            elif en['hosts']:
                hs = [tubes[j] for j in en['hosts']]
                sdf = lambda P, hs=hs: np.min([h_.sdf(P) for h_ in hs], 0)   # noqa: E731
            if sdf is None:
                cut[e] = None
                continue
            reach = min(8 * (max([tubes[j].r for j in en['hosts']] or [tb.r]) + tb.r), .5 * seg_len if en['hosts'] else seg_len)
            tcut = _cope(E, dvec, off, sdf, reach, en['gap'])
            Cw = E + off + tcut[:, None] * dvec
            gap = float(sdf(Cw).max())
            if gap > .0005:
                _warn('FITOUT WARNING  %s member %d end %d misses its support by up to %.2f mm. Move the joint'
                      % (name, i, e, gap * 1000))
            cut[e] = (Cw[::mult], float(tcut.max()))
            if weld:
                nh = _grad(sdf, Cw)
                tc = _unit(np.roll(Cw, -1, 0) - np.roll(Cw, 1, 0))
                a = _unit(dvec[None] - tc * (tc @ dvec)[:, None])
                h = nb - nh * np.sum(nb * nh, 1, keepdims=True)
                h = h - tc * np.sum(h * tc, 1, keepdims=True)
                # where the two walls run flush into each other the bead lies on the surface they share
                flush = np.linalg.norm(h, axis=1, keepdims=True) < .3
                h = _unit(h + .12 * flush * (-a + nh * np.sum(a * nh, 1, keepdims=True)))
                bw = bead or float(np.clip(.14 * 2 * tb.r, .0035, .007))
                _bead(b, Cw, a, h, nb, nh, bw, wmat, weld, rnd)
                welds.append(Cw)
            extra = tcut.max() + (np.arange(1, 10) * .0016 if heat else np.array([.002]))
            for x in extra:
                if x < seg_len * .9:
                    stations.add(round(float(x if e == 0 else Ltot - x), 6))
        tb.cut = cut
        tb.stations = stations
        tb.sec = sec
    # ---- gussets
    for g in gussets:
        n0, da, db = Pn[g[0]], _unit(Pn[g[1]] - Pn[g[0]]), _unit(Pn[g[2]] - Pn[g[0]])
        r = D0 / 2
        leg = g[3] if len(g) > 3 else 2.4 * D0
        th = .003
        gam = math.acos(float(np.clip(da @ db, -1, 1)))
        s0 = r / math.tan(gam / 2)
        na, nb_ = _unit(db - da * (da @ db)), _unit(da - db * (da @ db))
        rs = r - .0005                                               # the plate's edges stand a hair inside the tubes' skin
        X, A, Bp = n0 + da * s0 + na * rs, n0 + da * (s0 + leg) + na * rs, n0 + db * (s0 + leg) + nb_ * rs
        mid = (A + Bp) / 2
        ctrl = mid + (X - mid) * .45
        tq = np.linspace(0, 1, 9)[1:-1, None]
        edge = (1 - tq) ** 2 * A + 2 * tq * (1 - tq) * ctrl + tq ** 2 * Bp
        outl = np.concatenate([[X - (da + db) * .002], [A], edge, [Bp]])
        mz = _unit(np.cross(da, db))
        R = np.stack([da, np.cross(mz, da), mz], 1)
        o2 = (outl - n0) @ R[:, :2]
        if ((o2[1:-1, 0] - o2[0, 0]) * (o2[2:, 1] - o2[0, 1]) - (o2[1:-1, 1] - o2[0, 1]) * (o2[2:, 0] - o2[0, 0])).sum() < 0:
            o2 = o2[::-1]
        _plate_into(b, o2, (), th, mat, _mat4(R, n0), .0004)
        if weld:
            for dd, nn in ((da, na), (db, nb_)):
                for sgn in (-1, 1):
                    line = n0 + dd * np.linspace(s0 + .004, s0 + leg - .002, max(4, int(leg / .0015)))[:, None] + nn * r + mz * sgn * th / 2
                    ones = np.ones((len(line), 1))
                    _bead(b, line, ones * nn, ones * mz * sgn, ones * mz * sgn, ones * nn, bead or .0045, wmat, weld, rnd, closed=False)
                    welds.append(line)
    # ---- mounting tabs
    for tbd in tabs:
        pt, dr = np.asarray(tbd[0], float), _unit(tbd[1])
        o_ = tbd[2] if len(tbd) > 2 else {}
        j = int(np.argmin([_seg_dist(pt[None], tb.C)[2][0] for tb in tubes]))
        tb = tubes[j]
        q, si, _ = _seg_dist(pt[None], tb.C)
        ax = tb.T[si[0]]
        dr = _unit(dr - ax * (dr @ ax))
        w, l = o_.get('size', (.03, .04))
        th, hole = o_.get('thick', .003), o_.get('hole', .0085)
        if o_.get('across'):
            xdir = np.cross(ax, dr)
            beta = math.asin(min(.95, (w / 2) / tb.r))
            arc = _arc((0, 0), tb.r - .0005, math.pi / 2 + beta, math.pi / 2 - beta, 8)       # the foot of the tab hugs the tube
            outl = np.concatenate([arc, _arc((0, tb.r + l - w / 2), w / 2, 0, math.pi, 10)])
            M = _mat4(np.stack([xdir, dr, np.cross(xdir, dr)], 1), q[0])
            hc = (0, tb.r + l - w / 2)
            base_line = [q[0] + xdir * p_[0] + dr * p_[1]
                         for p_ in _arc((0, 0), tb.r, math.pi / 2 + beta * .92, math.pi / 2 - beta * .92, max(6, int(2 * beta * tb.r / .0015)))]
            wn = ax
        else:
            outl = np.concatenate([[(-w / 2, 0), (w / 2, 0)], _arc((0, l - w / 2), w / 2, 0, math.pi, 10)])
            M = _mat4(np.stack([ax, dr, np.cross(ax, dr)], 1), q[0] + dr * (tb.r - .0006))
            hc = (0, l - w / 2)
            base_line = [q[0] + dr * tb.r + ax * x for x in np.linspace(-w / 2 + .002, w / 2 - .002, max(4, int(w / .0015)))]
            wn = np.cross(ax, dr)
        _plate_into(b, outl, [(hc[0], hc[1], hole / 2)] if hole else (), th, mat, M, .0004)
        if weld:
            line = np.array(base_line)
            for sgn in (-1, 1):
                Pl = line + wn * sgn * th / 2
                rad = _unit(Pl - _seg_dist(Pl, tb.C)[0])
                ones = np.ones((len(Pl), 1))
                _bead(b, Pl, rad, ones * wn * sgn, ones * wn * sgn, rad, bead or .004, wmat, weld, rnd, closed=False)
                welds.append(Pl)
    if heat:                                                         # the tube that was welded onto carries the heat too
        for Cw in welds:
            for tb in tubes:
                q, si, dist = _seg_dist(Cw, tb.C)
                near = dist < tb.r * 1.3
                if not near.any():
                    continue
                s = tb.L[si[near]] + np.linalg.norm(q[near] - tb.C[si[near]], axis=1)
                for x in np.arange(s.min() - .016, s.max() + .0161, .002):
                    if 0 < x < tb.L[-1]:
                        tb.stations.add(round(float(x), 6))
    allw = np.concatenate(welds) if welds else np.zeros((0, 3))
    for i, tb in enumerate(tubes):
        Ltot = tb.L[-1]
        lo = tb.cut[0][1] + .001 if tb.cut.get(0) else -1.0
        hi = Ltot - (tb.cut[1][1] + .001) if tb.cut.get(1) else Ltot + 1.0
        S = np.array(sorted(x for x in tb.stations if lo < x < hi and 0 <= x <= Ltot))
        S = S[np.concatenate([[True], np.diff(S) > .0005])] if len(S) > 1 else S
        P, T, N, Bn = tb.at(S)
        G = P[:, None, :] + tb.sec[None, :, 0:1] * N[:, None, :] + tb.sec[None, :, 1:2] * Bn[:, None, :]
        if tb.cut.get(0):
            G = np.concatenate([tb.cut[0][0][None], G], 0)
        if tb.cut.get(1):
            G = np.concatenate([G, tb.cut[1][0][None]], 0)
        G2 = np.concatenate([G, G[:, :1]], 1)
        su = np.concatenate([[tb.cut[0][1]] if tb.cut.get(0) else [], S, [Ltot - tb.cut[1][1]] if tb.cut.get(1) else []])
        sv = _lengths(np.concatenate([tb.sec, tb.sec[:1]]))
        base = b.grid(G2, mat, flip=True, uv=np.stack(np.broadcast_arrays(su[:, None] + 1.7 * i, sv[None, :]), 2))
        if heat and len(allw):
            V = G2.reshape(-1, 3)
            dmin = np.full(len(V), np.inf)
            for c0 in range(0, len(allw), 256):
                dmin = np.minimum(dmin, np.linalg.norm(V[:, None, :] - allw[None, c0:c0 + 256], axis=2).min(1))
            reach = max(.011, .62 * tb.r) * (1 + .35 * np.sin(V @ rnd.standard_normal(3) * 55.0 + rnd.uniform(0, 6.28))
                                             + .22 * np.sin(V @ rnd.standard_normal(3) * 140.0 + rnd.uniform(0, 6.28)))
            b.attr('fit_heat', base, np.clip(1 - dmin / reach, 0, 1) ** 1.2)   # the heat went further where the welder dwelt
        k = len(tb.sec)
        for e in (0, 1):                                             # free ends
            en = ends[2 * i + e]
            if tb.cut.get(e):
                continue
            ring = G[0] if e == 0 else G[-1]
            c = ring.mean(0)
            out = _unit(tb.C[0] - tb.C[1]) if e == 0 else _unit(tb.C[-1] - tb.C[-2])
            kind = en.get('cap', caps)
            rings = [ring]
            if kind == 'plug':
                rings = [c + (ring - c) * 1.03 + out * .0002, c + (ring - c) * 1.03 + out * .002, c + (ring - c) * .86 + out * .0045, c + (ring - c) * .3 + out * .0055]
                cm = ('nylon', 'black')
            elif kind == 'weld':
                rings = [ring, c + (ring - c) * .93 + out * .0012, c + (ring - c) * .5 + out * .0014]
                cm = mat
            else:
                inner = c + (ring - c) * max(.2, 1 - wall / tb.r)
                rings = [ring, inner, inner - out * 4 * tb.r]
                cm = mat
            if e == 1:
                b.stack(rings[::-1], cm, start='fan' if kind != 'open' else 'open', end='open')
            else:
                b.stack(rings[::-1], cm, start='fan' if kind != 'open' else 'open', end='open', flip=True)
    # ---- foot plates
    for E, fn, fo, r in plates:
        sz = fo.get('size', (max(.08, 5.2 * r),) * 2)
        th = fo.get('thick', .005)
        R = _basis(fn, fo.get('x'))
        _plate_into(b, _rounded_rect(sz[0], sz[1], .006), (), th, mat, _mat4(R, E + fn * (th / 2)), .0005)
        ins = max(.012, .16 * min(sz))
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = E + fn * th + R[:, 0] * sx * (sz[0] / 2 - ins) + R[:, 1] * sy * (sz[1] / 2 - ins)
            _bolt_into(b, fo.get('bolts', 'M8'), _mat4(R, p), 'hex', fo.get('bolt_material', 'zinc'), 12, rnd.uniform(0, 6.28))
            bolts.append(p)
    for i in range(len(tubes)):                                      # two tubes through each other between their ends: nobody notched them
        Ci = np.asarray(tubes[i].C, float)
        Si = np.concatenate([np.linspace(Ci[k], Ci[k + 1], max(2, int(np.linalg.norm(Ci[k + 1] - Ci[k]) / max(tubes[i].r, 1e-4)) + 1))
                             for k in range(len(Ci) - 1)])
        for j in range(i + 1, len(tubes)):
            Cj = np.asarray(tubes[j].C, float)
            q, _, dist = _seg_dist(Si, Cj)
            k = int(np.argmin(dist))
            both = tubes[i].r + tubes[j].r
            if dist[k] < .5 * both and min(np.linalg.norm(Si[k] - Ci[0]), np.linalg.norm(Si[k] - Ci[-1]),
                                           np.linalg.norm(q[k] - Cj[0]), np.linalg.norm(q[k] - Cj[-1])) > 1.5 * both:
                _warn('FITOUT WARNING  %s members %d and %d cross near %s with no node there: they pass through each other. '
                      'Give the crossing a node and end one tube on it' % (name, i, j, np.round(Si[k], 3).tolist()))
    ob = _obj(name, b.mesh(_name('frame', name, seed) + '_%d' % len(bpy.data.meshes)), collection)
    ob['fit_members'] = json.dumps([dict(c=np.round(tb.C, 5).tolist(), r=tb.r) for tb in tubes])
    _say('tube_frame', name=name, tubes=len(tubes), welds=len(welds), bolts=len(bolts), tris=tris(ob))
    return ob


def on_tube(frame, point):
    """The tube of a frame nearest to a point: (point on its centre line, its direction there, its radius)."""
    bpy.context.view_layer.update()
    pt = np.asarray(point, float)
    best = None
    for m in json.loads(frame['fit_members']):
        C = np.array(m['c'])
        Mw = np.array(frame.matrix_world)
        C = C @ Mw[:3, :3].T + Mw[:3, 3]
        q, si, dist = _seg_dist(pt[None], C)
        if best is None or dist[0] < best[0]:
            best = (dist[0], q[0], _unit(C[si[0] + 1] - C[si[0]]), m['r'])
    return best[1], best[2], best[3]


def tube_clamp(at, axis, diameter=.038, width=.022, fastener='M6', material='alu', color=None, up=None, liner=False, name=None,
               collection=None):
    """A split block clamped round a tube with two bolts: what holds a camera arm, a bracket or a second tube to a
    frame without welding. at: a point on the tube's centre line;  axis: the tube's direction (take both from
    on_tube(frame, point));  up: the side the bolt heads are on. width: the block's length along the tube.
    liner=True puts a rubber strip between block and tube. Returns the block; the bolts are its children.
    The block's own axes: Z along the tube, Y towards the bolt heads, X across (a bolt each side)."""
    D = _dims(fastener)
    r = diameter / 2
    rb = r + (.0015 if liner else 0.0)                               # the bore: the tube, or the tube in its liner
    bw = rb + D['d'] * 1.35 + .003                                   # half width: bore, bolt, some metal beside it
    bh = rb + .0055
    gap = .0012                                                      # the slit between the halves
    mt = (material, color) if color is not None else material

    def make():
        b = _B()
        xr = math.sqrt(rb * rb - gap * gap / 4)
        arc = _arc((0, 0), rb, math.pi - math.asin(gap / 2 / rb), math.asin(gap / 2 / rb), 20)
        c = .003
        upper = np.concatenate([[(-bw, gap / 2)], arc, [(bw, gap / 2)], _arc((bw - c, bh - c), c, 0, math.pi / 2, 3),
                                _arc((-bw + c, bh - c), c, math.pi / 2, math.pi, 3)])
        assert abs(arc[0][0] + xr) < 1e-9
        _plate_into(b, upper, (), width, mt, None, .0006)
        _plate_into(b, (upper * np.array([1, -1]))[::-1], (), width, mt, None, .0006)
        if liner:
            n, z = 40, width / 2 + .0015
            b.stack([_ring(rb - .0001, z, n), _ring(rb - .0001, -z, n), _ring(r, -z, n), _ring(r, z, n)], 'rubber', closed=True)
        return b
    z = _unit(axis)
    y = np.asarray(up, float) if up is not None else _perp(z)
    y = _unit(y - z * float(y @ z))
    M = _mat4(np.stack([np.cross(y, z), y, z], 1), at)
    ob = _obj(name or 'tube_clamp', _shared('tclamp', (round(diameter, 5), round(width, 5), fastener, repr(mt), liner), make), collection, matrix=M)
    for sgn in (-1, 1):
        k = bolt(fastener, 0, 'cap', material='black_oxide' if material != 'black_oxide' else 'zinc', collection=collection)
        k.parent, k.location = ob, (sgn * (rb + D['d'] * .75 + .0012), bh, 0)
        k.rotation_euler = (Matrix.Rotation(-math.pi / 2, 3, 'X') @ Matrix.Rotation(sgn * .4, 3, 'Z')).to_euler()
    return ob


def _arch_pad(S, pos, tube, r0, over, side, mt, tail, tie_color, seed, rnd, name, collection):
    """Impact padding of the moulded kind: a block with a flat face, rounded shoulders and straight sides that sits on
    ONE side of the tube, the side a head can reach, in a half-round channel; its legs end just past the tube's
    middle, so the far half of the tube stays bare. It is tied on, and each tie goes round block and tube."""
    from mathutils.geometry import tessellate_polygon
    P, T, N, Bn = tube.at(S)
    L = float(S[-1])
    s = _unit(np.asarray(side if side is not None else (0, 0, -1), float))
    U = s[None] - T * (T @ s)[:, None]
    bad = np.linalg.norm(U, axis=1) < 1e-6
    U[bad] = N[bad]
    U = U / np.linalg.norm(U, axis=1)[:, None]
    V = np.cross(U, T)                                               # (V, U, T) is right-handed, as (N, Bn, T) is
    W, c, leg = max(.072, 2 * r0 + .026) / 2, .013, .004
    top = r0 + over
    sh = [(W - c + c * math.cos(a), top - c + c * math.sin(a)) for a in np.linspace(0, math.pi / 2, 6)]
    outer = np.array([(W, -leg)] + sh + [(-x, y) for x, y in sh[::-1]] + [(-W, -leg)])      # right leg, face, left leg
    chan = np.array([(-r0 - .0003, -leg)] + [((r0 + .0003) * math.cos(a), (r0 + .0003) * math.sin(a)) for a in np.linspace(math.pi, 0, 15)] +
                    [(r0 + .0003, -leg)])
    bite = np.zeros(len(S))
    for p in pos:                                                    # the ties bite into the foam
        bite += np.exp(-((S - p * L) / .0045) ** 2)
    endr = np.clip(1 - np.minimum(S, L - S) / .004, 0, 1) ** 2       # the cut ends are a little rounded over
    mid = np.array([0.0, top * .45])
    f = 1 - .055 * bite - .03 * endr
    O2 = mid[None, None, :] + (outer - mid)[None, :, :] * f[:, None, None]
    O2[:, :, 1] += np.sin(60 * S)[:, None] * .0003 + rnd.uniform(-.0003, .0003)     # moulded foam is not dead straight
    sec = np.concatenate([O2, np.broadcast_to(chan[None], (len(S), len(chan), 2))], 1)
    G = P[:, None, :] + sec[:, :, 0, None] * V[:, None, :] + sec[:, :, 1, None] * U[:, None, :]
    b = _B()
    b.grid(np.concatenate([G, G[:, :1]], 1), mt, flip=True)
    tris = tessellate_polygon([[Vector((float(x), float(y), 0.0)) for x, y in sec[0]]])
    for e, ring, out in ((0, G[0], -T[0]), (1, G[-1], T[-1])):       # the end faces: the foam's section shows
        fs = []
        for t3 in tris:
            a_, b_, c_ = (ring[j] for j in t3)
            fs.append(tuple(t3) if float(np.cross(b_ - a_, c_ - a_) @ out) > 0 else tuple(t3[::-1]))
        b.add(ring, fs, mt)
    under = np.array([((r0 + .0004) * math.cos(a), (r0 + .0004) * math.sin(a)) for a in np.radians(np.linspace(205, 335, 12))])
    for q, p in enumerate(pos):
        i = int(np.argmin(np.abs(S - p * L)))
        loop2 = np.concatenate([O2[i] + (O2[i] - mid) * .004, under])
        loop = P[i] + loop2[:, 0, None] * V[i] + loop2[:, 1, None] * U[i]
        loop = _resample(np.concatenate([loop, loop[:1]]), 65)[:-1]
        _tie_into(b, loop, T[i], .0048, .0013, tail, seed + q * 5, ('nylon', tie_color), head_at=rnd.uniform(.55, .9))
    ob = _obj(name or 'padding', b.mesh(_name('padding_arch', seed, len(S)) + '_%d' % len(bpy.data.meshes)), collection)
    _say('padding', length=L, ties=len(pos), tris=ob['fit_tris'])
    return ob


def padding(path, diameter=.038, thick=.016, ties=2, color='black', seam=True, tail=.006, skin='foam', tie_color='black', seed=0, name=None,
            collection=None, section='round', side=None):
    """Foam padding on a tube, zip-tied: a roll-bar pad, a pipe lagging, a handle grip.

    section   'round' (a slit sleeve all round the tube) or 'arch' (the moulded impact padding of a tube frame: a
              flat-faced block about 72 mm wide and 26 to 30 mm thick over the tube, on the side that `side` looks
              at; the far half of the tube stays bare)
    side      for 'arch': the direction the block faces, towards the head it protects (default: down)

    path      two or more points along the tube's centre line (the sleeve follows them; bends are rounded)
    diameter  of the tube;  thick: of the foam (16 to 22 mm for impact padding, 9 for pipe lagging)
    ties      number of cable ties round it, or a list of positions as shares of its length; each pulls the foam
              in a little;  tail: length of strap left on each tie
    seam      the slit along the sleeve, turned a little away from the viewer's usual side
    skin      material kind of the sleeve: 'foam', 'vinyl', 'rubber';  color: a name or (r, g, b)
    Returns the sleeve (one mesh, the ties are part of it)."""
    rnd = random.Random(seed * 3 + 1)
    C = _fillet_path(path, 3.0 * diameter, 8.0)
    L = _lengths(C)
    r0, r1 = diameter / 2, diameter / 2 + thick
    pos = [(.12 + .76 * (i + .5 + rnd.uniform(-.15, .15)) / ties) for i in range(ties)] if isinstance(ties, int) else list(ties)
    S = set(np.linspace(0, L[-1], max(2, int(L[-1] / .012)) + 1).tolist()) | set(L.tolist())
    for p in pos:
        S |= {p * L[-1] + dx for dx in (-.012, -.007, -.004, -.002, 0, .002, .004, .007, .012)}
    S |= {.0015, .004, L[-1] - .004, L[-1] - .0015}
    S = np.array(sorted(x for x in S if 0 <= x <= L[-1]))
    S = S[np.concatenate([[True], np.diff(S) > .0004])]
    tube = _Tube(C, r0, 'round', None)
    if section == 'arch':
        return _arch_pad(S, pos, tube, r0, max(thick, .026), side, (skin, color), tail, tie_color, seed, rnd, name, collection)
    P, T, N, Bn = tube.at(S)
    n = 28
    a = np.arange(n) * (2 * math.pi / n)
    rad = np.full(len(S), r1)
    for p in pos:                                                    # the ties bite into the foam
        rad -= thick * .22 * np.exp(-((S - p * L[-1]) / .0045) ** 2)
    endr = np.minimum(S, L[-1] - S)
    rad -= thick * .25 * np.clip(1 - endr / .004, 0, 1) ** 2         # the cut ends are rounded over
    Rg = np.broadcast_to(rad[:, None], (len(S), n)).copy()
    Rg += np.sin(3 * a[None, :] + 140 * S[:, None]) * .0004       # foam is never quite round
    if seam:
        j0 = int(n * .68)
        Rg[:, j0] -= .0022
        Rg[:, (j0 + 1) % n] -= .0008
    G = P[:, None, :] + Rg[:, :, None] * (np.cos(a)[None, :, None] * N[:, None, :] + np.sin(a)[None, :, None] * Bn[:, None, :])
    b = _B()
    mt = (skin, color)
    b.grid(np.concatenate([G, G[:, :1]], 1), mt, flip=True)
    for e, ring, out in ((0, G[0], -T[0]), (1, G[-1], T[-1])):       # the end faces: the foam's thickness shows
        c = P[0] if e == 0 else P[-1]
        inner = c + _unit(ring - c) * (r0 + .0003)
        b.stack([inner, ring], mt, start='open', end='open', flip=(e == 0))
    for q, p in enumerate(pos):
        pc, tt, nn, bb = tube.at(np.array([p * L[-1]]))
        rr = float(np.interp(p * L[-1], S, rad)) + .0002
        loop = pc[0] + rr * (np.cos(a)[:, None] * nn[0] + np.sin(a)[:, None] * bb[0])
        loop = _resample(np.concatenate([loop, loop[:1]]), 65)[:-1]
        _tie_into(b, loop, tt[0], .0048, .0013, tail, seed + q * 5, ('nylon', tie_color), head_at=rnd.uniform(.05, .45))
    ob = _obj(name or 'padding', b.mesh(_name('padding', seed, len(S)) + '_%d' % len(bpy.data.meshes)), collection)
    _say('padding', length=float(L[-1]), ties=len(pos), tris=ob['fit_tris'])
    return ob


# ------------------------------------------------------------------ lines: cables, hoses, looms, pipes
_GRAVITY = np.array([0.0, 0.0, -1.0])
# kind of line: slack (extra length as a share of each free span), stiffness 0..1, least bend radius in diameters
_LINES = {'cable': (.03, .25, 4.0), 'hose': (.012, .6, 4.0), 'loom': (.02, .4, 3.5), 'cord': (.02, .1, 1.5)}
_VIAS = ('p', 'saddle', 'base', 'tie', 'tape', 'grommet', 'point')


def via(kind, at, normal=(0, 0, 1), along=None, tube=None, flip=False, **kw):
    """One place where a line is held on its way, for the `path` of cable(), hose(), loom() and pipe().

    kind    'p' (rubber-lined P-clip with its bolt), 'saddle' (nylon saddle, two screws), 'base' (adhesive tie
            base and its tie), 'tie' (a cable tie: round the line alone, or round the line and the tube it lies
            on when `tube` gives that tube's diameter), 'tape' (a wrap of tape, likewise), 'grommet' (a rubber
            grommet where it goes through a panel), 'point' (nothing: the line just passes here)
    at      the point ON THE SURFACE under the line (for 'grommet' and 'point': the point the line's centre
            passes through);  normal: out of that surface (for a grommet: along the hole)
    along   the direction the line runs there (default: towards the next place, along the surface)
    flip    turn a clip half round (its tab or bolt on the other side)
    Further words go to the hardware: tail=.02 (tie), color='natural', fastener='M6' (P-clip)."""
    if kind not in _VIAS:
        raise ValueError('via kind must be one of %s, not %r' % (', '.join(_VIAS), kind))
    return dict(via=kind, at=np.asarray(at, float), normal=_unit(normal), along=None if along is None else _unit(along),
                tube=tube, flip=flip, kw=kw)


def on_frame(frame, points, side=(0, -1, 0), kind='tie', **kw):
    """Places for a line that runs along a frame's tubes: for each point the nearest tube, and on its skin (on the
    side given) a via of this kind. path = [start] + on_frame(frame, pts) + [end]."""
    out = []
    for p in points:
        c, ax, r = on_tube(frame, p)
        s = np.asarray(side, float)
        s = _unit(s - ax * float(s @ ax))
        if np.linalg.norm(s) < .99:
            raise ValueError('on_frame needs a side that is not parallel to the tube at %s' % (p,))
        out.append(via(kind, c + s * r, s, tube=2 * r, **kw))
    return out


def _end_dims(kind, d):
    """Numbers of an end fitting on a line of diameter d: the length over which it holds the line straight, how
    far beyond the line's end its fixing point is, and how high the line's axis is above the surface there."""
    r = d / 2
    if kind == 'eye':
        ds = SIZES['M5' if d <= .0045 else 'M6' if d <= .009 else 'M8']['d']
        return dict(hold=1.3 * d + .004, off=1.05 * ds + .0035 + 1.3 * d, lift=.001 + .85 * r, ds=ds)
    if kind == 'banjo':
        db = float(np.clip(.6 * d, .008, .014))
        Re, he = .5 * db + .0045, 1.25 * db + .002
        return dict(hold=1.6 * d, off=.006 + Re, lift=he / 2 + .001, db=db, Re=Re, he=he)
    rs = max(1.9 * r, .0065)
    hold = {'connector': 3.6 * rs + .0025, 'plug': 4.7 * d, 'fitting': 2.1 * d, 'nut': 1.6 * d, 'clamp': max(1.8 * d, .02),
            'shrink': 3.1 * d, 'boot': 3.1 * d, 'gland': 2.3 * d, 'grommet': .004}.get(kind, 0.0)
    return dict(hold=hold, off=0.0, lift=0.0, rs=rs)


def _lathe(b, M, prof, mat, n=12, start='fan', end='fan', closed=False):
    """A turned shape about the Z axis of M. prof: (z, r) from the far end downwards; r is a number, ('hex', across
    flats) or ('knurl', r)."""
    rings = []
    for z, r in prof:
        if isinstance(r, tuple):
            r = _poly_r(n, 6, r[1]) if r[0] == 'hex' else r[1] * (1 + .045 * (np.arange(n) % 2))
        rings.append(_tf(M, _ring(r, z, n)))
    return b.stack(rings, mat, start=start, end=end, closed=closed)


def _end_into(b, kind, M, d, o):
    """The fitting on the end of a line. M: the line's end, Z along the line outwards, X away from the surface the
    fitting is fixed to. o: the materials asked for."""
    r = d / 2
    G = _end_dims(kind, d)
    body, nutm = o.get('fitting', 'zinc'), o.get('nut', o.get('fitting', 'zinc'))
    T = lambda x, y, z: M @ Matrix.Translation((x, y, z))            # noqa: E731
    if kind == 'connector':                                          # a round multi-pin plug in its panel socket
        rs, zf = G['rs'], -.0025
        _slab(b, _rounded_rect(2.7 * rs, 2.7 * rs, .3 * rs, 2), zf, 0, body, .0004, M)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.join(_fastener(_dims('M3'), 'pan', 'cross', 0, 0, 12, 'zinc'), T(sx * rs, sy * rs, zf) @ Matrix.Rotation(math.pi, 4, 'X'))
        z2 = zf - 1.25 * rs
        _lathe(b, M, [(zf, 1.0 * rs), (zf - .1 * rs, ('knurl', 1.12 * rs)), (z2 + .1 * rs, ('knurl', 1.12 * rs)), (z2, 1.0 * rs)],
               o.get('ring', 'black_oxide'), 24, 'open', 'open')
        z3 = z2 - 1.5 * rs
        _lathe(b, M, [(z2, .97 * rs), (z2 - .15 * rs, .97 * rs), (z3 + .2 * rs, .72 * rs), (z3, .72 * rs)], body, 16, 'open', 'open')
        _slab(b, _rounded_rect(1.9 * rs, 1.15 * rs, .2 * rs, 2), z3 - .75 * rs, z3 + .02 * rs, body, .0004, M)
        for sy in (-1, 1):                                           # the two screws of the cable clamp
            b.join(_fastener(_dims('M3'), 'pan', 'cross', 0, 0, 12, 'zinc'),
                   T(.95 * rs, sy * .3 * rs, z3 - .37 * rs) @ Matrix.Rotation(math.pi / 2, 4, 'Y'))
    elif kind == 'plug':                                             # a moulded plug with its ribbed strain relief
        col = o.get('fitting', ('plastic', 'black'))
        _slab(b, _rounded_rect(3.2 * d, 1.7 * d, .3 * d, 3), -2.6 * d, 0, col, .0006, M)
        prof, z = [], -2.6 * d
        for k in range(5):
            rk = r * (1.55 - .09 * k)
            prof += [(z, rk), (z - .2 * d, rk), (z - .2 * d, rk * .84), (z - .42 * d, rk * .84)]
            z -= .42 * d
        _lathe(b, M, prof + [(z - .02 * d, .98 * r)], col, 12, 'open', 'open')
    elif kind in ('fitting', 'nut'):                                 # a hose end with its swivel nut; a pipe's nut
        if kind == 'fitting':
            _lathe(b, M, [(0, .5 * r), (0, .78 * r), (-.1 * d, 1.0 * r)], body, 12, 'fan', 'open')
            _lathe(b, M, [(-.1 * d, 1.3 * r), (-.17 * d, ('hex', 3.3 * r)), (-.7 * d, ('hex', 3.3 * r)), (-.77 * d, 1.3 * r)], nutm, 12, 'fan', 'fan')
            _lathe(b, M, [(-.8 * d, 1.25 * r), (-.88 * d, ('hex', 3.0 * r)), (-1.33 * d, ('hex', 3.0 * r)), (-1.43 * d, 1.42 * r),
                          (-2.0 * d, 1.42 * r), (-2.06 * d, .98 * r)], body, 12, 'fan', 'open')
        else:
            _lathe(b, M, [(0, .95 * r), (-.05 * d, 1.5 * r), (-.12 * d, ('hex', 3.2 * r)), (-1.0 * d, ('hex', 3.2 * r)), (-1.12 * d, 1.5 * r),
                          (-1.5 * d, 1.22 * r), (-1.55 * d, .98 * r)], nutm, 12, 'fan', 'open')
    elif kind == 'banjo':                                            # a banjo: the eye, its bolt, two copper washers
        db, Re, he = G['db'], G['Re'], G['he']
        Me = T(0, 0, G['off']) @ Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))    # Z of the eye: away from the surface
        e = .0008
        _lathe(b, Me, [(he / 2, .55 * db), (he / 2, Re - e), (he / 2 - e, Re), (-he / 2 + e, Re), (-he / 2, Re - e), (-he / 2, .55 * db)], body, 18, 'open', 'open')
        for sg in (1, -1):
            _lathe(b, Me @ Matrix.Translation((0, 0, sg * (he / 2 + .0005))), [(.0005, .52 * db), (.0005, Re * 1.03), (-.0005, Re * 1.03), (-.0005, .52 * db)],
                   'copper', 18, 'open', 'open')
        b.join(_fastener(_dims(db), 'hex', None, 0, 0, 12, o.get('nut', 'zinc')), Me @ Matrix.Translation((0, 0, he / 2 + .001)))
        _lathe(b, M, [(G['off'] - Re * .9, .8 * r), (0, .8 * r)], body, 12, 'open', 'open')
        _lathe(b, M, [(.02 * d, .8 * r), (0, 1.38 * r), (-.5 * d, 1.38 * r), (-.55 * d, 1.3 * r), (-.6 * d, 1.38 * r), (-1.5 * d, 1.38 * r),
                      (-1.56 * d, .98 * r)], body, 12, 'open', 'open')
    elif kind == 'clamp':                                            # a worm-drive clip on a hose pushed over a spigot
        w = .009 if d < .022 else .012
        zc = -(.004 + w / 2)
        rr = r + .0003
        a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
        loop = _tf(M, np.stack([rr * np.cos(a), rr * np.sin(a), np.full(40, zc)], 1))
        Mn = np.array(M)
        _band(b, loop, Mn[:3, 2], w, .0007, 'stainless')
        Mh = T(rr + .0005, 0, zc) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # x: round the hose, z: out of it
        _slab(b, _rounded_rect(.0115, w * .95, .001, 2), 0, .006, 'stainless', .0004, Mh)
        b.join(_fastener(_dims('M4'), 'hex', None, 0, 0, 12, 'stainless'),
               Mh @ Matrix.Translation((-.00575, 0, .0034)) @ Matrix.Rotation(-math.pi / 2, 4, 'Y'))
        _slab(b, np.array([(.005, -w * .45), (.019, -w * .45), (.0205, 0), (.019, w * .45), (.005, w * .45)]), .0012, .0019, 'stainless', .0002,
              Mh @ Matrix.Rotation(-.22, 4, 'Y'))
        _lathe(b, M, [(.9 * d, .66 * r), (.9 * d, .82 * r), (.45 * d, .82 * r), (.4 * d, .9 * r), (.35 * d, .82 * r), (-.2 * d, .82 * r)],
               o.get('spigot', 'alu'), 14, 'fan', 'open')
    elif kind == 'shrink':                                           # heat-shrink over a crimped pin
        _lathe(b, M, [(0, .55 * r), (0, .92 * r), (-.35 * d, .97 * r), (-.5 * d, 1.22 * r), (-2.9 * d, 1.22 * r), (-3.0 * d, .98 * r)],
               o.get('fitting', 'heatshrink'), 10, 'fan', 'open')
        _lathe(b, M, [(.7 * d, .2 * r), (.62 * d, .4 * r), (0, .4 * r)], 'brass', 8, 'fan', 'open')
    elif kind == 'eye':                                              # a crimped ring terminal on a stud, with its nut
        ds, off, lift = G['ds'], G['off'], G['lift']
        _lathe(b, M, [(.35 * d, .82 * r), (.3 * d, 1.25 * r), (-1.2 * d, 1.25 * r), (-1.3 * d, .98 * r)],
               o.get('fitting', ('heatshrink', 'red')), 10, 'fan', 'open')
        _lathe(b, M, [(1.3 * d, .5 * r), (1.3 * d, .85 * r), (.3 * d, .85 * r)], 'zinc', 10, 'fan', 'open')
        Rt, wn = 1.05 * ds, max(.9 * d, .0035)
        ph = math.asin(min(.95, wn / 2 / Rt))
        outl = np.concatenate([[(1.25 * d, -wn / 2)], _arc((off, 0), Rt, -math.pi + ph, math.pi - ph, 16), [(1.25 * d, wn / 2)]])
        Mt = T(-lift + .0006, 0, 0) @ Matrix(((0, 0, 1, 0), (0, -1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1)))   # x: along the line, z: off the surface
        _plate_into(b, outl, [(off, 0, ds / 2 + .0002)], .001, 'zinc', Mt, .0002, (), 12)
        Ms = Mt @ Matrix.Translation((off, 0, .0005))
        D = _dims(ds)
        tw, af, hn = D['washer'][2], D['nut_af'], D['nut_h']
        _lathe(b, Ms, [(tw, D['washer'][1] / 2 - .0002), (tw - .0002, D['washer'][1] / 2), (0, D['washer'][1] / 2)], 'zinc', 12, 'fan', 'open')
        _lathe(b, Ms, [(tw + hn, .47 * af), (tw + hn - .08 * af, ('hex', af)), (tw + .0003, ('hex', af)), (tw, .47 * af)], 'zinc', 12, 'fan', 'open')
        _lathe(b, Ms, [(tw + hn + .0022, .38 * ds), (tw + hn + .0016, .49 * ds), (tw + hn - .0002, .49 * ds)], 'zinc', 12, 'fan', 'open')
    elif kind == 'boot':                                             # a rubber boot over a terminal
        _lathe(b, M, [(0, 2.2 * r), (-.15 * d, 2.3 * r), (-1.0 * d, 2.0 * r), (-2.2 * d, 1.3 * r), (-3.0 * d, 1.12 * r), (-3.05 * d, .98 * r)],
               o.get('fitting', 'rubber'), 12, 'open', 'open')
    elif kind == 'gland':                                            # a cable gland in a box wall
        col = o.get('fitting', ('nylon', 'grey'))
        _lathe(b, M, [(0, ('hex', 3.7 * r)), (-.45 * d, ('hex', 3.7 * r)), (-.5 * d, 1.6 * r), (-.75 * d, 1.6 * r)], col, 12, 'open', 'fan')
        _lathe(b, M, [(-.75 * d, ('hex', 3.4 * r)), (-1.5 * d, ('hex', 3.4 * r)), (-1.9 * d, 1.45 * r), (-2.2 * d, 1.2 * r), (-2.22 * d, .98 * r)],
               col, 12, 'fan', 'open')
    elif kind == 'grommet':
        _grommet_into(b, M, r)
    elif kind not in (None, 'cut'):
        raise ValueError("end must be None, 'connector', 'plug', 'fitting', 'nut', 'banjo', 'clamp', 'shrink', 'eye', 'boot', 'gland' or "
                         "'grommet', not %r" % (kind,))


def _grommet_into(b, M, r):
    """A rubber grommet in a panel: the ring with the groove the panel sits in."""
    lip = [(.003, r + .0032), (.0026, r + .0042), (.0018, r + .0048), (.001, r + .0048)]     # moulded: no sharp corner outside
    _lathe(b, M, [(.003, 1.12 * r)] + lip + [(.001, r + .0025), (-.001, r + .0025)] + [(-z, x) for z, x in reversed(lip)] + [(-.003, 1.12 * r)],
           'rubber', 28, closed=True)


def _pack(k):
    """Places of k wires in a round bundle, in wire diameters: a hexagonal pack, the nearest to the middle first."""
    pts = [(i + .5 * (j % 2), j * .866) for i in range(-6, 7) for j in range(-6, 7)]
    pts.sort(key=lambda p: (round(math.hypot(p[0], p[1]), 4), math.atan2(p[1], p[0])))
    P = np.array(pts[:k])
    return P - P.mean(0)


def _span_curve(p0, t0, p1, t1, L, sag, stiff, rmin=0.0, fixed=False):
    """One span of a hanging line: from p0 (leaving along t0; None: free to turn) to p1 (arriving along t1). It
    is at least L long: what the straight run between the two does not use hangs along `sag`. Where the two
    directions force a turn, the line swings as wide as its least bend radius asks and becomes longer for it
    (unless `fixed`: then L is the length it has). Returns a dense polyline and the length."""
    ch = p1 - p0
    c = float(np.linalg.norm(ch))
    if c < 1e-7:
        return np.linspace(p0, p1, 8), L
    u = np.linspace(0, 1, 96)[:, None]

    def herm(m):
        a = t0 * m if t0 is not None else ch
        b_ = t1 * m if t1 is not None else ch
        return (2 * u ** 3 - 3 * u ** 2 + 1) * p0 + (u ** 3 - 2 * u ** 2 + u) * a + (-2 * u ** 3 + 3 * u ** 2) * p1 + (u ** 3 - u ** 2) * b_
    m0 = c * (.35 + .5 * stiff)                                      # a stiff line leaves its clip straighter
    best = None
    for f in ((1.0,) if t0 is None and t1 is None else (1.0, 1.4, 1.9, 2.5, 3.2, 4.0)):
        H = herm(m0 * f)
        ln = float(_lengths(H)[-1])
        if fixed and ln > L and best is not None:
            break
        R = float(_circumradius(H).min())
        if best is None or R > best[0]:
            best = (R, H, ln)
        if R >= rmin * 1.1:
            break
    R, H, ln = best
    if not fixed:
        L = max(L, ln)
    if ln < L:
        f = u ** (2 if t0 is not None else 1) * (1 - u) ** (2 if t1 is not None else 1)
        f = f / f.max()
        lo, hi = 0.0, 1.5 * c + L
        for _ in range(32):
            mid = (lo + hi) / 2
            if _lengths(H + sag * (mid * f))[-1] < L:
                lo = mid
            else:
                hi = mid
        H = H + sag * (hi * f)
    return H, L


def _sag_dir(p0, p1, n0, n1, sign):
    """Which way the slack of a span goes: down, but never into the surface the line is clipped to at both ends."""
    ch = _unit(p1 - p0)
    g = _GRAVITY.copy()
    if n0 is not None and n1 is not None:
        for nn in (n0, n1):
            if float(g @ nn) < 0:
                g = g - nn * float(g @ nn)
    g = g - ch * float(g @ ch)
    if np.linalg.norm(g) < .2:                                       # nothing left: it lies on a floor, or hangs straight down
        side = np.cross(ch, n0) if n0 is not None else _perp(ch)
        return (_unit(side) if np.linalg.norm(side) > 1e-6 else _perp(ch)) * sign
    return _unit(g)


def _anchors(path, d, ends, start_dir, end_dir, end_normals):
    """What the solver holds on to: for each place of the path the point the line's centre passes through, the
    direction it runs there and the length it is held straight."""
    A = []
    last = len(path) - 1
    for i, p in enumerate(path):
        if isinstance(p, dict):
            k = p['via']
            G = _clip_geo(k, d) if k != 'point' else dict(h=0.0, hold=0.0)
            A.append(dict(p, c=p['at'] + p['normal'] * G['h'], hold=G['hold'], t=p['along'], n=p['normal'] if k != 'point' else None))
        else:
            A.append(dict(via=None, c=np.asarray(p, float), hold=0.0, t=None, n=None, at=np.asarray(p, float)))
    for i, a in enumerate(A):
        fwd = _unit(A[min(i + 1, last)]['c'] - A[max(i - 1, 0)]['c'])
        if a['via'] in ('p', 'saddle', 'base', 'tie', 'tape'):
            t = a['t'] if a['t'] is not None else fwd - a['n'] * float(fwd @ a['n'])
            t = _unit(t) if np.linalg.norm(t) > 1e-6 else _perp(a['n'])
            a['t'] = t if float(t @ fwd) >= 0 else -t
        elif a['via'] == 'grommet':
            a['t'] = a['n'] * (1.0 if float(fwd @ a['n']) >= 0 else -1.0)
        elif 0 < i < last:                                           # a plain point on the way: the line passes smoothly
            a['t'] = fwd
    for e, i, given in ((0, 0, start_dir), (1, last, end_dir)):
        a, kind = A[i], ends[e]
        G = _end_dims(kind, d)
        sgn = -1.0 if e == 0 else 1.0                                # the way out of the line at this end, along its run
        if a['via'] not in (None, 'point'):                          # an end held by a clip keeps the clip's direction
            a['end'] = (kind, a['c'].copy(), sgn * a['t'], a['n'])
            continue
        nrm = _unit(end_normals[e]) if end_normals[e] is not None else None
        out = None if given is None else sgn * _unit(given)
        if kind in ('eye', 'banjo'):                                 # these lie on a surface: the line comes in along it
            nrm = nrm if nrm is not None else np.array([0.0, 0.0, 1.0])
            out = out if out is not None else _unit(a['c'] - A[1 if e == 0 else last - 1]['c'])
            out = out - nrm * float(out @ nrm)
            out = _unit(out) if np.linalg.norm(out) > 1e-6 else _perp(nrm)
            a['c'], a['n'] = a['c'] + nrm * G['lift'] - out * G['off'], nrm
        elif out is None and G['hold'] > 0:
            out = -nrm if nrm is not None else _unit(a['c'] - A[1 if e == 0 else last - 1]['c'])
        if out is not None:
            a['t'] = sgn * out
            if G['hold'] > 0:                                        # the fitting is rigid: the line is straight inside it
                a['hold'], a['c'] = G['hold'] / 2, a['c'] - out * (G['hold'] / 2)
        a['end'] = (kind, None, out, nrm)
    return A


def _solve(A, d, slack, stiff, seed, rmin=0.0, counts=None, rest=None, first=0):
    """The centre line through the anchors: points, which of them are held, and for each span its first and last
    index and its length at rest. counts and rest repeat an earlier solution's sampling and lengths (for a line
    whose end moves: it keeps its length)."""
    seg = float(np.clip(.6 * d, .003, .008))
    P, pin, spans, pull = [], [], [], []
    for i, a in enumerate(A):
        knots = [a['c'] - a['t'] * a['hold'], a['c'], a['c'] + a['t'] * a['hold']] if a['hold'] > 0 else [a['c']]
        if i:
            q = A[i - 1]
            p0, p1 = P[-1], knots[0]
            tied = q['via'] in ('tie', 'tape') and a['via'] in ('tie', 'tape') and q.get('tube') and a.get('tube')
            sl = slack[min(i - 1, len(slack) - 1)] if isinstance(slack, (list, tuple)) else slack
            L = rest[i - 1] if rest is not None else float(np.linalg.norm(p1 - p0)) * (1 + (.003 if tied else sl))
            side = 1.0 if (seed + i + first) % 2 == 0 else -1.0     # which way a span with nowhere to hang goes
            H, L = _span_curve(p0, q['t'], p1, a['t'], L, _sag_dir(p0, p1, q['n'], a['n'], side), stiff, rmin, rest is not None)
            n = counts[i - 1] if counts is not None else max(5, int(math.ceil(L / seg)) + 1)
            S = _resample(H, n)
            spans.append((len(P) - 1, len(P) + n - 2, L, n))
            P += list(S[1:-1])
            pin += [False] * (n - 2)
            g = _GRAVITY.copy()                                      # what pulls on this span: gravity, but not into
            if q['n'] is not None and a['n'] is not None:            # the surface it is clipped to at both ends
                for nn in (q['n'], a['n']):
                    if float(g @ nn) < 0:
                        g = g - nn * float(g @ nn)
            pull += [g] * (n - 2)
        P += knots
        pin += [True] * len(knots)
        pull += [np.zeros(3)] * len(knots)
    return np.array(P), np.array(pin), spans, np.array(pull)


def _guards(A, end_reach=.30):
    """What a line's own places say about the things it is fixed to: flat patches (point, normal, reach) and tubes
    (point on the axis, direction, radius) that it must not pass through. end_reach: how far the face round an
    end fitting goes (a wall: far; a thing that moves is small, and its face must not rule the whole span)."""
    planes, tubes = [], []
    holes = [a['at'] for a in A if a['via'] == 'grommet']

    def reach(a, far):                                               # a surface ends before the hole the line goes through
        return min([far] + [.6 * float(np.linalg.norm(h - a['at'])) for h in holes])
    for a in A:
        if a['via'] in ('p', 'saddle', 'base', 'tie', 'tape'):
            if a.get('tube'):
                tubes.append((a['at'] - a['n'] * (a['tube'] / 2), a['t'], a['tube'] / 2))
            else:
                planes.append((a['at'], a['n'], reach(a, .12)))
        elif a.get('end') and a['end'][3] is not None and a['via'] is None:
            planes.append((a['at'], a['end'][3], reach(a, end_reach)))
    return planes, tubes


def _inside(tree, pts):
    """Whether any of the points lies inside a closed thing: a ray from it crosses the skin an odd number of times
    whichever way it is sent (three ways are tried, so that a point behind an open sheet does not count)."""
    for p in pts:
        odd = 0
        for d in ((0, 0, 1), (0, 0, -1), (1, 0, 0)):
            o, hits = Vector(p), 0
            for _ in range(24):
                loc = tree.ray_cast(o, Vector(d))[0]
                if loc is None:
                    break
                hits += 1
                o = loc + Vector(d) * 1e-5
            odd += hits % 2
        if odd == 3:
            return True
    return False


def _bvh(objs):
    """Trees of the things a line must stay out of, in world space."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        me = o.evaluated_get(dg).to_mesh()
        Mw = np.array(o.matrix_world)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        V = co.reshape(-1, 3).astype(float) @ Mw[:3, :3].T + Mw[:3, 3]
        out.append(BVHTree.FromPolygons([tuple(v) for v in V], [tuple(p.vertices) for p in me.polygons]))
        o.evaluated_get(dg).to_mesh_clear()
    return out


def _collide(P, pin, r, boxes, trees, floor, planes=(), tubes=()):
    """Push the free points of a line out of clip bodies (boxes), other things (trees), the floor, and the surfaces
    and tubes its own clips sit on."""
    for at, n, reach in planes:
        v = P - at
        h = v @ n
        near = (np.linalg.norm(v - h[:, None] * n, axis=1) < reach) & (h < r) & ~pin
        P[near] += n * (r - h[near])[:, None]
    for c, ax, rt in tubes:
        v = P - c
        sa = v @ ax
        rad = v - sa[:, None] * ax
        dist = np.linalg.norm(rad, axis=1)
        near = (np.abs(sa) < .12) & (dist < rt + r) & ~pin
        P[near] += rad[near] / np.maximum(dist[near], 1e-9)[:, None] * (rt + r - dist[near])[:, None]
    for Mi, Mb, lo, hi in boxes:
        Q = P @ Mi[:3, :3].T + Mi[:3, 3]
        for i in np.where(np.all((Q > lo - r) & (Q < hi + r), axis=1) & ~pin)[0]:
            q = Q[i].copy()
            gaps = np.concatenate([q - (lo - r), (hi + r) - q])
            k = int(np.argmin(gaps))
            q[k % 3] = (lo[k] - r) if k < 3 else (hi[k - 3] + r)
            P[i] = Mb[:3, :3] @ q + Mb[:3, 3]
    for tree in trees:
        for i in np.where(~pin)[0]:
            loc, nrm, _, dist = tree.find_nearest(Vector(P[i]), 4 * r + .01)
            if loc is None:
                continue
            loc, nrm = np.array(loc), np.array(nrm)
            if float((P[i] - loc) @ nrm) < r:
                P[i] = loc + nrm * r
    if floor is not None:
        low = (P[:, 2] < floor + r) & ~pin
        P[low, 2] = floor + r
    return P


def _fair(P, free, eta, only=None):
    """One step that lowers the bending of a polyline (each triple of points pulls itself straight by moving all
    three: so a held point still passes on the direction it holds). only: the triples to work on."""
    b = np.zeros_like(P)
    b[1:-1] = (P[:-2] + P[2:]) / 2 - P[1:-1]
    if only is not None:
        b[1:-1][~only] = 0.0
    D = 2 * b
    D[1:] -= b[:-1]
    D[:-1] -= b[1:]
    return P + eta * D * free[:, None]


def _min_radius(P, pin, rmin, iters=6000, keep=None):
    """Open out every bend tighter than rmin by moving free points only; returns the points and the tightest
    radius left (at least rmin unless the held places themselves force a tighter bend). keep: a function that
    puts the points back outside what is in the line's way; opening a bend may push the line into a floor or a
    clip, so the two are done in turn until neither moves anything, and what is in the way has the last word.
    (A slack cable that drops out of a clip needs some 4,000 turns to swing out: a quarter of a second.)"""
    free = (~pin).astype(float)
    for it in range(iters):
        bad = _circumradius(P) < rmin * 1.04
        if not bad.any():
            if keep is None:
                break
            Q = keep(P.copy())
            if float(np.abs(Q - P).max()) < 5e-5:
                break
            P = Q
            continue
        P = _fair(P, free, .15, bad)
        if keep is not None and it % 8 == 7:
            P = keep(P)
    if keep is not None:
        P = keep(P)
    R = _circumradius(P)
    return P, float(R.min()) if len(R) else float('inf')


def _relax(P, pin, pull, r, rmin, stiff, boxes, trees, floor, planes=(), tubes=(), iters=200):
    """Let a line settle from the shape it was given: it keeps its length, loses its kinks (the stiffer it is, the
    wider its bends become), and stays out of what is in its way; then the least bend radius is enforced.
    Returns the points and the tightest radius."""
    P = P.copy()
    n = len(P)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    free = (~pin).astype(float)
    eta = .04 + .14 * stiff
    hard = bool(boxes or trees or planes or tubes or floor is not None)
    pairs = [np.arange(par, n - 1, 2) for par in (0, 1)]

    def keep_length(P, sweeps):
        for i in pairs * sweeps:
            dv = P[i + 1] - P[i]
            ln = np.linalg.norm(dv, axis=1)
            corr = dv * ((ln - seg[i]) / np.maximum(ln, 1e-12))[:, None]
            w0, w1 = free[i], free[i + 1]
            ws = np.maximum(w0 + w1, 1.0)
            P[i] += corr * (w0 / ws)[:, None]
            P[i + 1] -= corr * (w1 / ws)[:, None]
        return P
    for it in range(iters):
        P = keep_length(_fair(P, free, eta), 2)
        if hard and it % 3 == 2:
            P = _collide(P, pin, r, boxes, trees if it % 12 == 11 else (), floor, planes, tubes)
    P = keep_length(P, 12)
    if hard:
        P = _collide(P, pin, r, boxes, trees, floor, planes, tubes)
    if not (boxes or trees or floor is not None):
        return _min_radius(P, pin, rmin)
    # opening a bend may press the line into a floor, a clip or a thing: both are wanted, so they are done in turn
    Q, worst = _min_radius(P.copy(), pin, rmin, keep=lambda X: _collide(X, pin, r, boxes, trees, floor))
    if worst >= .97 * rmin:
        return Q, worst
    P, worst = _min_radius(P, pin, rmin)                             # they cannot both be had here: the bend comes first,
    if floor is not None:                                            # and only the floor is kept after it
        low = (P[:, 2] < floor + r) & ~pin
        if low.any():
            P[low, 2] = floor + r
            worst = float(_circumradius(P).min())
    return P, worst


def _lay(S, s):
    """Where each wire of a hand-made loom lies across the bundle along its length s: tight under every wrap,
    looser between, each wire with a wave of its own, and every few centimetres one wire of the outside climbs
    over its neighbour and the two change places. Returns the offsets (wires, len(s)) across the bundle."""
    pack = np.asarray(S['pack'], float)
    k, m = len(pack), len(s)
    wd, L = S['wire_d'], max(float(s[-1]), 1e-6)
    ang = np.repeat(np.arctan2(pack[:, 1], pack[:, 0])[:, None], m, 1)
    rad = np.repeat(np.linalg.norm(pack, axis=1)[:, None], m, 1)
    lay = float(S.get('lay', 1.0))
    if lay <= 0 or k < 2:
        return rad * np.cos(ang), rad * np.sin(ang)
    rnd = np.random.default_rng(S['seed'] * 13 + 5)
    held = np.array(sorted({0.0, L} | {float(s[i]) for i in S['tapes']}))
    loose = np.clip(np.abs(s[:, None] - held[None, :]).min(1) / .03, 0, 1) * lay   # 0 at a wrap, 1 from 30 mm away
    outer = np.where(rad[:, 0] > rad[:, 0].max() - .6 * wd)[0]
    order = list(outer[np.argsort(ang[outer, 0])])
    if len(order) >= 3:
        for u0 in np.sort(rnd.uniform(0, 1, int(L / .07 * lay))) * L:
            j = int(rnd.integers(0, len(order)))
            a, b_ = order[j], order[(j + 1) % len(order)]
            t = np.clip((s - u0) / .10 + .5, 0, 1)                  # a wire takes a hand's width to change its place
            t = t * t * (3 - 2 * t)
            i0 = int(np.argmin(np.abs(s - u0)))
            dl = (ang[b_, i0] - ang[a, i0] + math.pi) % (2 * math.pi) - math.pi
            ang[a] += dl * t
            ang[b_] -= dl * t
            rad[a] += wd * np.sin(math.pi * t)                       # the one that goes over
            order[j], order[(j + 1) % len(order)] = b_, a
    for w_ in range(k):
        lam, ph = rnd.uniform(.05, .12, 2), rnd.uniform(0, 6.28, 2)
        rad[w_] = rad[w_] * (1 + .20 * loose * rnd.uniform(.3, 1.0)) + .22 * wd * loose * np.sin(2 * math.pi * s / lam[0] + ph[0])
        ang[w_] += .35 * wd / max(float(rad[w_, 0]), wd) * loose * np.sin(2 * math.pi * s / lam[1] + ph[1])
    return rad * np.cos(ang), rad * np.sin(ang)


def _line_geo(C, S):
    """The mesh of a line along its centre line C. S: what was decided when the line was first built (sizes,
    counts, materials), so that the same line at another moment has the same vertices in the same order."""
    b = _B()
    r, ref, kind = S['d'] / 2, S['ref'], S['section']
    sides = S['sides']
    ang = np.arange(sides) * (2 * math.pi / sides)
    circle = np.stack([np.cos(ang), np.sin(ang)], 1)
    if kind in ('round', 'braid'):
        b.sweep(C, circle * r, S['mat'], normal=ref, soft=80.0)
    elif kind in ('corrugated', 'taped'):
        Cr = _resample(C, S['m'])
        k = np.arange(S['m'])
        sc = np.where(k % 4 < 2, 1.0, .82) if kind == 'corrugated' else 1.0 + .05 * ((k % 6) / 5.0)
        b.sweep(Cr, circle * r, S['mat'], normal=ref, scale=sc)
    elif kind == 'curly':
        Cr = _resample(C, S['m'])
        T, N, Bn = _frames(Cr, ref)
        u = np.linspace(0, 1, S['m'])
        lead = np.clip(np.minimum(u, 1 - u) / S['lead'], 0, 1)      # straight leads at both ends
        lead = lead * lead * (3 - 2 * lead)
        th = 2 * math.pi * S['turns'] * u
        Ph = Cr + (S['coil'] / 2 * lead)[:, None] * (np.cos(th)[:, None] * N + np.sin(th)[:, None] * Bn)
        b.sweep(Ph, circle * r, S['mat'], normal=ref, soft=80.0)
    elif kind in ('wires', 'spiral'):
        Cr = _resample(C, S['m'])
        T, N, Bn = _frames(Cr, ref)
        s = _lengths(Cr)
        tw = S['twist'] * s
        w5 = np.arange(5) * (2 * math.pi / 5)
        wsec = np.stack([np.cos(w5), np.sin(w5)], 1) * (S['wire_d'] / 2)
        OX, OY = _lay(S, s)
        for ox, oy, col in zip(OX, OY, S['colors']):
            Pw = Cr + (ox * np.cos(tw) - oy * np.sin(tw))[:, None] * N + (ox * np.sin(tw) + oy * np.cos(tw))[:, None] * Bn
            b.sweep(Pw, wsec, ('pvc', col), normal=ref, uv=False, soft=80.0)
        if kind == 'spiral':                                         # spiral wrap: a ribbon wound round with gaps
            Ch = _resample(C, S['mh'])
            Th, Nh, Bh = _frames(Ch, ref)
            th = 2 * math.pi * S['turns'] * np.linspace(0, 1, S['mh'])
            rad = np.cos(th)[:, None] * Nh + np.sin(th)[:, None] * Bh
            Ph = Ch + rad * (r + .0002)
            Tt = _unit(np.gradient(Ph, axis=0))
            wr, tr = S['ribbon'], .0008
            b.sweep(Ph, [(0, -wr / 2), (tr, -wr / 2), (tr, wr / 2), (0, wr / 2)], S['mat'], frames=(Tt, rad, np.cross(Tt, rad)), uv=False)
        for q, i in enumerate(S['tapes']):                           # wraps of tape, or ties, every few centimetres
            a24 = np.arange(24) * (2 * math.pi / 24)
            loop = Cr[i] + (r + .0003) * (np.cos(a24)[:, None] * N[i] + np.sin(a24)[:, None] * Bn[i])
            if S.get('tie_wrap'):
                _tie_into(b, loop, T[i], .0036 if S['d'] < .012 else .0048, .0011, S.get('tie_tail', .008), S['seed'] + 40 + q, ('nylon', 'black'),
                          head_at=.07 + .21 * ((S['seed'] + q) % 5))
                continue
            _band(b, loop, T[i], S['tape_w'], .00035, S['tape'], wave=.0004, seed=q)
            lap = (((S['seed'] + q) * 37) % 9 - 4) * .001             # the second turn never lies square on the first
            _band(b, loop + T[i] * lap + (loop - Cr[i]) * (.0005 / (r + .0003)), T[i], S['tape_w'], .00035, S['tape'], wave=.0005, seed=q + 11)
    # A smoother bend can put the line back through an obstacle. Check the actual swept faces here, before adding
    # the clips and fittings; and its centre line against the inside of a closed thing, whose skin it need not touch.
    if S.get('avoid') and not S['reported']:
        surface = BVHTree.FromPolygons(np.concatenate(b.V).tolist(), [f for group, _ in b.F for f in group.tolist()])
        if any(surface.overlap(tree) for tree in S['avoid']) or any(_inside(tree, C[::max(1, len(C) // 60)]) for tree in S['avoid']):
            _warn('FITOUT WARNING  %s intersects an avoid object. Add a waypoint or change the route' % S['name'])
            S['reported'].append(True)
    for i, a in S['hardware']:                                       # ties, tape and grommets at the places of the path
        k = a['via']
        t, nn = a['t'], a['n']
        if k == 'grommet':
            _grommet_into(b, _mat4(_basis(t), C[i]), r)
            continue
        side = np.cross(t, nn)
        rt = (a['tube'] or 0) / 2
        circles = ((0, 0, r + .0002),) + (((0, -(r + rt), rt),) if rt else ())
        loop2 = _belt(circles, .0012 if k == 'tie' else .002)
        loop3 = C[i] + loop2[:, 0:1] * side[None, :] + loop2[:, 1:2] * nn[None, :]
        if k == 'tie':
            kw = a['kw']
            _tie_into(b, loop3, -t, kw.get('width', .0036 if S['d'] < .012 and not rt else .0048), .0011, kw.get('tail', .012), S['seed'] + i,
                      ('nylon', kw.get('color', 'black')), head_at=kw.get('head_at', .08 + .12 * ((S['seed'] + i) % 4)))
        else:
            _band(b, loop3, -t, a['kw'].get('width', .019), .00035, (a['kw'].get('material', 'tape_pvc'), a['kw'].get('color', None)) if a['kw'].get('color') else
                  a['kw'].get('material', 'tape_pvc'), wave=.0004, seed=S['seed'] + i)
    for e, (kind_e, i0, i1) in enumerate(S['ends']):
        if kind_e in (None, 'cut'):
            continue
        out = _unit(C[i1] - C[i0])
        nrm = S['end_n'][e]
        M = _mat4(_basis(out, nrm if nrm is not None else ref), C[i1])
        _end_into(b, kind_e, M, S['d'], S['opts'])
    return b


def _line(path, d, section, mat, ends, slack, stiff, rmin, start_dir, end_dir, end_normals, avoid, floor, follow, frames, every, lag,
          seed, name, collection, extra=None, opts=None, fat=None):
    """What cable(), hose() and loom() share: the path solved, the mesh, the clips, and the baking when one end
    follows an object."""
    base = opts.pop('base', None) if opts else None
    rc = fat or d / 2
    trees = _bvh(avoid) if avoid else []
    deep = 0.0
    for again in (False, True):
        A = _anchors(path, d, ends, start_dir, end_dir, end_normals)
        P, pin, spans, pull = _solve(A, d, slack, stiff, seed, rmin)
        boxes, clips = [], []
        for i, a in enumerate(A):
            if a['via'] in ('p', 'saddle', 'base'):
                R0 = _basis(a['n'])
                turn = math.atan2(float(a['t'] @ R0[:, 1]), float(a['t'] @ R0[:, 0])) + (math.pi if a['flip'] else 0.0)
                Mc = _mat4(R0, a['at']) @ Matrix.Rotation(turn, 4, 'Z')
                clips.append((a, turn))
                for lo, hi in _clip_geo(a['via'], d)['solids']:
                    boxes.append((np.array(Mc.inverted()), np.array(Mc), np.array(lo), np.array(hi)))
        P, worst = _relax(P, pin, pull, rc, rmin, stiff, boxes, trees, floor, *_guards(A, .30 if follow is None else .08))
        deep = _deep(P[~pin], trees) if trees else 0.0
        if again or deep <= .001:
            break
        # the straight way between two of its places goes through a thing: the path is given points that lead it
        # round (a push out of the thing would leave it too short to go round), and it is solved once more
        way = _way_round(path, slack, trees, rc, floor, keep_last=follow is not None)
        if way is None:
            break
        path, slack = way
        _say('led_round', name=name, deep=deep, points=len(path))
    if section == 'curly' and any(a['hold'] > 0 for a in A[1:-1]):
        _warn('FITOUT WARNING  %s coil runs through wire-sized hardware. Use a straight lead through each clip.' % name)
    P = np.round(P, 7)                                               # what is handed on does not carry a sum's last digits
    idx = np.where(pin)[0]
    S = dict(d=d, section=section, mat=mat, seed=seed, opts=opts or {}, ref=_perp(P[1] - P[0]), sides=6 if d < .0045 else 8 if d < .012 else 12,
             hardware=[], ends=[], end_n=[A[0]['end'][3], A[-1]['end'][3]], name=name, avoid=trees, reported=[])
    S['ends'] = [(ends[0], 1, 0), (ends[1], len(P) - 2, len(P) - 1)]
    for i, a in enumerate(A):                                        # the index of each place's own point
        if a['via'] in ('tie', 'tape', 'grommet'):
            S['hardware'].append(((spans[i - 1][1] if i else 0) + (1 if a['hold'] > 0 else 0), a))
    L = float(_lengths(P)[-1])
    S.update(extra(L) if extra else {})
    b = _line_geo(P, S)
    ob = _obj(name, b.mesh(_name('line', name, seed) + '_%d' % len(bpy.data.meshes)), collection)
    terminal = None
    for a, turn in clips:
        c = clip(a['via'], d, seed=seed + len(ob.children), at=a['at'], normal=a['n'], turn=math.degrees(turn), collection=collection,
                 **{k_: v for k_, v in a['kw'].items() if k_ in ('material', 'fastener', 'tail')})
        _child(c, ob)
        if a is A[-1]:
            terminal = c
            c['fit_terminal'] = True
    ob['fit_path'] = json.dumps(np.round(P, 5).tolist())
    ob['fit_pins'], ob['fit_section'], ob['fit_stiff'] = json.dumps(pin.astype(int).tolist()), str(section), float(stiff)
    ob['fit_clips'] = json.dumps([dict(M=np.round(Mb, 6).tolist(), lo=lo.tolist(), hi=hi.tolist()) for _, Mb, lo, hi in boxes])
    ob['fit_d'], ob['fit_rmin'], ob['fit_bend'], ob['fit_length'] = d, rmin, round(min(worst, 1e6), 6), round(L, 6)
    n_frames = 0
    if follow is not None:
        if base is None and follow.parent is not None:               # what the thing it follows hangs on carries the line too
            base = follow.parent
            while base.parent is not None:
                base = base.parent
        if base is not None:                                         # a local control can be keyed before the carrier
            n_frames = _ride(ob, base, follow, frames, every, terminal)
        else:
            n_frames = _bake_follow(ob, A, P, pin, spans, S, follow, frames, every, lag, d, slack, stiff, rmin, boxes, trees, floor, seed, rc)
            if n_frames and terminal is not None:
                fix = terminal.constraints.new('CHILD_OF')
                fix.target = follow
                fix.inverse_matrix = follow.matrix_world.inverted()
    _say('line', name=name, length=L, points=len(P), clips=len(clips), bend=min(worst, 1e6), rmin=rmin, frames=n_frames, tris=tris(ob))
    if worst < rmin * .98:
        _warn('FITOUT WARNING  %s bends to a radius of %.1f mm where its places are; it should not go under %.1f mm: move them apart'
              % (name, worst * 1000, rmin * 1000))
    if deep > rc + .001:
        _warn('FITOUT WARNING  %s runs %.0f mm deep inside a thing it was to avoid and no way round it was found: give the path a '
              'point or a clip that leads it round' % (name, deep * 1000))
    return ob


def _moves(ob, frames):
    """Whether an object's place in the world changes over the frames (default: the scene's range)."""
    sc = bpy.context.scene
    f0, f1 = frames if frames else (sc.frame_start, sc.frame_end)
    W = _motion(ob, np.arange(int(f0), int(f1) + 1, dtype=float))
    return float(np.abs(W - W[0]).max()) > 1e-9


def _ride(ob, base, follow, frames, every, terminal):
    """A line whose end follows a thing in a place that itself moves (a cab that travels and shakes): the line
    becomes a child of `base`, the thing its fixed places belong to, and is solved there by swing(), with the
    base's own motion as the load that swings it. Where nothing moves yet the request is left for settle()."""
    _child(ob, base)
    if terminal is not None:                                         # the clip at the end rides on what the end follows
        _child(terminal, follow)
    bpy.context.view_layer.update()
    ob['fit_follow_m'] = json.dumps(np.round(np.array(follow.matrix_world.inverted() @ ob.matrix_world), 9).tolist())
    res = swing(ob, frames=frames, every=every, follow=follow)[0]
    if res.get('still') or not _moves(base, frames):
        # Keep the immediate result for a stationary base. If the shot later binds a travelling
        # carrier, settle() must also apply its acceleration to this span.
        if res['keys']:
            ob.data.shape_keys['fit_static_base'] = True
        ob['fit_swing_ask'] = json.dumps(dict(every=every, steps=8, loose=None, follow=follow.name, damping=2.5, iters=6, miss=.0015))
        _say('asked', name=ob.name, do='parts.settle(frames) in the shot')
    P = np.array(json.loads(ob['fit_path']))
    end = follow.matrix_world.inverted() @ (ob.matrix_world @ Vector(P[-1]))
    ob['fit_follow'] = json.dumps(dict(frames=res['frames'], every=every, taut=0, bend=res.get('bend', ob['fit_bend']), object=follow.name,
                                       base=base.name, end=[float(x) for x in end]))
    return int(res['keys'])


def _deep(pts, trees):
    """How deep the points of a line lie inside the closed things of `trees` (metres; 0: outside all of them). A
    point is inside when rays from it four ways (no half of space holds them all) each leave through an odd number
    of faces, so that a point behind an open sheet does not count."""
    ways = [Vector((.2857, .4286, .8571)), Vector((-.6, .64, -.48)), Vector((.8, -.36, .48))]
    ways.append(-(ways[0] + ways[1] + ways[2]).normalized())
    deep = 0.0
    for tree in trees:
        for p in pts:
            odd = 0
            for way in ways:
                o, hits = Vector(p), 0
                for _ in range(64):
                    loc = tree.ray_cast(o, way)[0]
                    if loc is None:
                        break
                    hits += 1
                    o = loc + way * 1e-6
                odd += hits % 2
            if odd == 4:
                deep = max(deep, float(tree.find_nearest(Vector(p))[3]))
    return deep


def _way_round(path, slack, trees, r, floor=None, keep_last=False):
    """The path with points added that lead it round the things its straight runs go through, and the slack of
    its spans to match; None when no run goes through a thing or no way round is found within 1.5 m. Beside each
    thing one point (over a corner) or two (where the run would enter and where it would leave), moved sideways
    by the least distance that lets the straight pieces pass clear: of all the ways tried the shortest, downwards
    (the way a line sags) before sideways and up when they are equal. It knows only `avoid` and `floor`: a thing
    that stands on something not named there may be passed underneath."""
    pos = []
    for p in path:
        if isinstance(p, dict):
            lift = 0.0 if p['via'] in ('grommet', 'point') else r + .004
            pos.append(np.asarray(p['at'], float) + np.asarray(p['normal'], float) * lift)
        else:
            pos.append(np.asarray(p, float))

    def clear(a, b):
        v = Vector(b - a)
        L = v.length
        return L < 1e-9 or all(t.ray_cast(Vector(a), v / L, L)[0] is None for t in trees)

    def passes(a, W, b):
        return all(clear(p, q) for p, q in zip([a] + W, W + [b]))
    out, sl, found = [path[0]], [], False
    per_span = list(slack) if isinstance(slack, (list, tuple)) else None
    last = len(path) - 2
    for i in range(len(path) - 1):
        a, b = pos[i], pos[i + 1]
        s_i = per_span[min(i, len(per_span) - 1)] if per_span else slack
        L = float(np.linalg.norm(b - a))
        best = None
        if L > 1e-6 and not (keep_last and i == last) and not clear(a, b):
            dirn = (b - a) / L
            t_in = min(t.ray_cast(Vector(a), Vector(dirn), L)[3] or L for t in trees)
            t_out = L - min(t.ray_cast(Vector(b), Vector(-dirn), L)[3] or L for t in trees)
            if t_out > t_in:
                up = np.array([0.0, 0.0, 1.0])
                e1 = up - dirn * float(up @ dirn)
                e1 = _unit(e1) if np.linalg.norm(e1) > 1e-3 else _perp(dirn)
                e2 = np.cross(dirn, e1)
                m1, m2 = a + dirn * max(t_in - r - .01, .02 * L), a + dirn * min(t_out + r + .01, .98 * L)
                for u in (-e1, e2, -e2, e1, _unit(-e1 + e2), _unit(-e1 - e2), _unit(e1 + e2), _unit(e1 - e2)):
                    for starts in ([(m1 + m2) / 2], [m1, m2]):
                        for h in np.arange(.01, 1.5, .01):
                            W = [m + u * h for m in starts]
                            if floor is not None and min(w[2] for w in W) < floor + r - 1e-6:
                                continue
                            if passes(a, W, b):
                                W = [m + u * (h + r + .012) for m in starts]   # and the line's own thickness clear of the thing
                                if passes(a, W, b):
                                    cost = sum(float(np.linalg.norm(q - p)) for p, q in zip([a] + W, W + [b])) - L
                                    if best is None or cost < best[0] - 1e-9:
                                        best = (cost, W)
                                    break
        if best is not None:
            found = True
            out += [tuple(float(x) for x in w) for w in best[1]]
            sl += [s_i] * len(best[1])
        out.append(path[i + 1])
        sl.append(s_i)
    if not found:
        return None
    return out, (sl if per_span else slack)


def _bake_follow(ob, A, P0, pin, spans, S, follow, frames, every, lag, d, slack, stiff, rmin, boxes, trees, floor, seed, rc):
    """The line's last place rides on `follow`: solve the line for every `every`-th frame with the lengths it has
    now, and store the shapes as absolute shape keys with one keyed time value. Nothing is left to Python."""
    sc = bpy.context.scene
    f0, f1 = frames if frames else (sc.frame_start, sc.frame_end)
    now, sub = sc.frame_current, sc.frame_subframe
    fr = list(range(int(f0), int(f1) + 1, max(1, int(every))))
    if fr[-1] != int(f1):
        fr.append(int(f1))
    bpy.context.view_layer.update()
    initial = follow.matrix_world.copy()
    Mi = initial.inverted()
    last = A[-1]
    loc = {k: Mi @ Vector(last[k]) for k in ('c', 'at')}
    dirs = {k: Mi.to_3x3() @ Vector(last[k]) for k in ('t', 'n') if last.get(k) is not None}
    en = S['end_n'][1]
    en_loc = Mi.to_3x3() @ Vector(en) if en is not None else None
    # A direction alone loses roll, in particular when the surface normal
    # and the connector axis are parallel. Carry a transverse axis as well.
    x = _basis(P0[-1] - P0[-2], en if en is not None else S['ref'])[:, 0]
    xloc = Mi.to_3x3() @ Vector(x)
    moving_boxes = len(_clip_geo(last['via'], d)['solids']) if last['via'] in ('p', 'saddle', 'base') else 0
    poses = {}
    try:
        for f in range(fr[0], fr[-1] + 1):
            sc.frame_set(f)
            poses[f] = follow.matrix_world.copy()
    finally:
        sc.frame_set(now, subframe=sub)
    # A region can run before the shot keys the target. Identical keys
    # would incorrectly qualify a stationary object as moving at lock.
    if len(poses) > 1 and all(m == initial for m in poses.values()):
        _warn('FITOUT WARNING  %s target %s is stationary over frames %d to %d. Bake after keying the shot.'
              % (ob.name, follow.name, fr[0], fr[-1]))
        ob['fit_follow'] = json.dumps(dict(frames=[fr[0], fr[-1]], every=every, taut=0, bend=ob['fit_bend'],
                                           object=follow.name, end=list(loc['at']), stationary=True))
        return 0
    # Keep a sparse interval only when its entire target transform is linear.
    # Otherwise Blender would interpolate past poses the cable must reach.
    if every > 1:
        keys = [fr[0]]
        for left, right in zip(fr, fr[1:]):
            a, b = np.array(poses[left]), np.array(poses[right])
            if any(np.max(np.abs(np.array(poses[f]) - (a + (b - a) * ((f - left) / (right - left))))) > 1e-7
                   for f in range(left + 1, right)):
                keys.extend(range(left + 1, right))
            keys.append(right)
        fr = keys
    counts, rest = [s[3] for s in spans], [s[2] for s in spans]
    i0 = spans[-1][0]                                                # only the last span moves
    shapes, taut = [], 0
    for f in fr:
        Mw = poses[f]
        a = dict(last, c=np.array(Mw @ loc['c']), at=np.array(Mw @ loc['at']))
        for k, v in dirs.items():
            a[k] = _unit(np.array(Mw.to_3x3() @ v))
        if en_loc is not None:                                       # the face the end is plugged into turns with the thing
            a['end'] = tuple(last['end'][:3]) + (_unit(np.array(Mw.to_3x3() @ en_loc)),)
        P, pin2, _, pull = _solve([A[-2], a], d, slack, stiff, seed, rmin, counts[-1:], rest[-1:], len(A) - 2)
        k0 = 3 if A[-2]['hold'] > 0 else 1                           # the points of the place before, already in P0
        if np.linalg.norm(P[k0 - 1 + counts[-1] - 1] - P[k0 - 1]) > rest[-1] * 1.0005:
            taut += 1
        obstacles = boxes
        if moving_boxes:
            obstacles = boxes[:-moving_boxes]
            for _, M, lo, hi in boxes[-moving_boxes:]:
                moved = np.array(Mw @ Mi) @ M
                obstacles.append((np.linalg.inv(moved), moved, lo, hi))
        tail = _relax(P, pin2, pull, rc, rmin, stiff, obstacles, trees, floor, *_guards([A[-2], a], .08))[0][k0:]
        shapes.append((np.concatenate([P0[:i0 + 1], tail]), np.array(Mw.to_3x3() @ xloc), a))
    St = np.stack([s[0] for s in shapes])
    if lag:                                                          # the middle of the span answers late
        n = spans[-1][3]
        w = np.zeros(St.shape[1])
        w[i0:i0 + n] = np.sin(np.linspace(0, math.pi, n))
        tq = np.interp(np.array(fr)[:, None] - lag * w[None, :], fr, np.arange(len(fr)))
        lo = np.floor(tq).astype(int)
        hi = np.minimum(lo + 1, len(fr) - 1)
        fq = (tq - lo)[:, :, None]
        cols = np.arange(St.shape[1])[None, :]
        St = St[lo, cols] * (1 - fq) + St[hi, cols] * fq
        lengths = np.linalg.norm(np.diff(St[:, i0:i0+n], axis=1), axis=2).sum(axis=1)
        if np.max(np.abs(lengths - rest[-1])) > max(.001, .01 * rest[-1]):
            _warn('FITOUT WARNING  %s last span is %.1f to %.1f mm after lag instead of %.1f mm. Check slack and lag.'
                  % (ob.name, lengths.min()*1000, lengths.max()*1000, rest[-1]*1000))
    bend = min(float(_circumradius(shape).min()) for shape in St)
    ob.shape_key_add(name='rest', from_mix=False)
    key = ob.data.shape_keys
    key.use_relative = False
    for j, f in enumerate(fr):
        hardware = [(k, shapes[j][2] if a is last else a) for k, a in S['hardware']]
        S2 = dict(S, end_n=[S['end_n'][0], shapes[j][1]], hardware=hardware)
        V = np.concatenate(_line_geo(St[j], S2).V)
        kb = ob.shape_key_add(name='f%04d' % f, from_mix=False)
        kb.interpolation = 'KEY_LINEAR'
        kb.data.foreach_set('co', V.ravel())
    blocks = key.key_blocks
    for j, f in enumerate(fr):
        key.eval_time = blocks[j + 1].frame
        key.keyframe_insert('eval_time', frame=f)
    for fc in _fcurves(key):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    sc.frame_set(now, subframe=sub)
    ob['fit_follow'] = json.dumps(dict(frames=[fr[0], fr[-1]], every=every, taut=taut, bend=round(min(bend, 1e6), 5), object=follow.name,
                                       end=[float(x) for x in loc['at']]))
    if bend < rmin * .98:
        _warn('FITOUT WARNING  %s bends to a radius of %.1f mm at some frame while its end follows %s; it should not go under %.1f mm: '
              'give its last span more slack or move its last clip' % (ob.name, bend * 1000, follow.name, rmin * 1000))
    if taut:
        _warn('FITOUT WARNING  %s is pulled taut in %d of %d frames: give it more slack or move its last clip' % (ob.name, taut, len(fr)))
    return len(fr)


def _fcurves(idblock):
    """The F-curves of a data block's action (Blender 4.4 and later keep them in slots and layers)."""
    ad = idblock.animation_data
    if ad is None or ad.action is None:
        return []
    act = ad.action
    out = list(getattr(act, 'fcurves', []) or [])
    if not out and hasattr(act, 'layers'):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in getattr(strip, 'channelbags', []):
                    out += list(bag.fcurves)
    return out


# ------------------------------------------------------------------ lines that move with what they are fixed to
def _euler_mats(ang, order):
    """Rotation matrices (n, 3, 3) of Euler angles (n, 3) in Blender's order ('XYZ': X is applied first)."""
    n = len(ang)
    out = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
    for ax in order:
        i = 'XYZ'.index(ax)
        c, s_ = np.cos(ang[:, i]), np.sin(ang[:, i])
        R = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
        j, k = (i + 1) % 3, (i + 2) % 3
        R[:, j, j], R[:, j, k], R[:, k, j], R[:, k, k] = c, -s_, s_, c
        out = R @ out
    return out


def _motion(ob, fs):
    """The world matrices (n, 4, 4) of an object at the frames fs, whole or between frames. Read from the F-curves
    where the object and what it hangs on are plain objects moved by location, rotation and scale keys (what a baked
    data channel leaves); by stepping the scene otherwise."""
    fs = np.asarray(fs, float)
    chain, o = [], ob
    while o is not None:
        chain.append(o)
        o = o.parent
    ok = all(o.parent_type == 'OBJECT' and not o.constraints and not (o.animation_data and o.animation_data.drivers) and
             o.rotation_mode != 'AXIS_ANGLE' and not any('delta' in c.data_path for c in _fcurves(o)) for o in chain)
    n = len(fs)
    if not ok:
        sc, now = bpy.context.scene, bpy.context.scene.frame_current
        W = np.empty((n, 4, 4))
        for i, f in enumerate(fs):
            sc.frame_set(int(math.floor(f)), subframe=float(f - math.floor(f)))
            W[i] = np.array(ob.matrix_world)
        sc.frame_set(now)
        return W
    W = np.broadcast_to(np.eye(4), (n, 4, 4)).copy()
    for o in reversed(chain):                                        # from the root down
        fc = {(c.data_path, c.array_index): c for c in _fcurves(o)}

        def val(path, k, default):
            c = fc.get((path, k))
            return np.full(n, float(default)) if c is None else np.fromiter((c.evaluate(f) for f in fs), float, n)
        if not any(p in ('location', 'rotation_euler', 'rotation_quaternion', 'scale') for p, _ in fc):
            B_ = np.broadcast_to(np.array(o.matrix_basis), (n, 4, 4))
        else:
            loc = np.stack([val('location', k, o.location[k]) for k in range(3)], 1)
            scl = np.stack([val('scale', k, o.scale[k]) for k in range(3)], 1)
            if o.rotation_mode == 'QUATERNION':
                q = np.stack([val('rotation_quaternion', k, o.rotation_quaternion[k]) for k in range(4)], 1)
                q = q / np.linalg.norm(q, axis=1)[:, None]
                w_, x, y, z = q.T
                R = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w_), 2 * (x * z + y * w_)], 1),
                              np.stack([2 * (x * y + z * w_), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w_)], 1),
                              np.stack([2 * (x * z - y * w_), 2 * (y * z + x * w_), 1 - 2 * (x * x + y * y)], 1)], 1)
            else:
                R = _euler_mats(np.stack([val('rotation_euler', k, o.rotation_euler[k]) for k in range(3)], 1), o.rotation_mode)
            B_ = np.broadcast_to(np.eye(4), (n, 4, 4)).copy()
            B_[:, :3, :3] = R * scl[:, None, :]
            B_[:, :3, 3] = loc
        W = W @ (np.array(o.matrix_parent_inverse) @ B_ if o.parent is not None else B_)
    return W


def _frames_along(C, n0):
    """For centre lines C (k, n, 3): at every point its direction and a normal carried along without twist from n0
    (k, 3) at the first point."""
    T = np.gradient(C, axis=1)
    T = T / np.maximum(np.linalg.norm(T, axis=2, keepdims=True), 1e-12)
    N = np.empty_like(C)
    nn = n0 - T[:, 0] * np.sum(n0 * T[:, 0], 1, keepdims=True)
    N[:, 0] = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
    for i in range(1, C.shape[1]):
        a, b_ = T[:, i - 1], T[:, i]
        v = np.cross(a, b_)
        c = np.sum(a * b_, 1, keepdims=True)
        p = N[:, i - 1]                                              # the least turn that takes a to b, applied to the normal
        q = p * c + np.cross(v, p) + v * np.sum(v * p, 1, keepdims=True) / np.maximum(1 + c, 1e-9)
        q = q - b_ * np.sum(q * b_, 1, keepdims=True)
        N[:, i] = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)
    return T, N


def _width_axis(P0, off, si):
    """For a strap: the direction of its width at every point of its centre line, read from where its mesh lies
    (`off`: every vertex's offset from the line, `si`: the piece it is nearest to)."""
    n = len(P0)
    T = np.gradient(P0, axis=0)
    T = T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    o = off - T[si] * np.sum(off * T[si], 1, keepdims=True)
    oo = o[:, :, None] * o[:, None, :]
    cov = np.zeros((n, 3, 3))
    np.add.at(cov, si, oo)
    np.add.at(cov, np.minimum(si + 1, n - 1), oo)
    cov = cov + 1e-14 * np.eye(3)
    for _ in range(2):                                               # neighbours agree: a stitched fold or a fitting does not turn it
        cov[1:-1] = cov[1:-1] + .5 * (cov[:-2] + cov[2:])
    W = np.linalg.eigh(cov)[1][:, :, 2]                              # the direction the mesh is widest in
    for i in range(1, n):
        if float(W[i] @ W[i - 1]) < 0:
            W[i] = -W[i]
    return W


def _across(W, T):
    """The flat side's normal of a strap: square to its width W and its direction T."""
    B = W - T * np.sum(W * T, axis=-1, keepdims=True)
    B = B / np.maximum(np.linalg.norm(B, axis=-1, keepdims=True), 1e-12)
    return np.cross(B, T)


def _ease(shape, P0, pin, r_ok, passes=160):
    """Opens out what a knock has folded: where three points of `shape` bend tighter than r_ok, the line's
    displacement from its rest shape P0 is evened out among their neighbours (what the line's own stiffness does),
    a little wider each turn, until nothing bends tighter. Held points and both ends stay."""
    n = len(shape)
    D = shape - P0
    free = ~np.asarray(pin, bool)
    free[0] = free[-1] = False
    for k in range(passes):
        bad = np.where(_circumradius(P0 + D) < r_ok)[0] + 1
        if not len(bad):
            break
        reach = 3 + k // 5
        m = np.zeros(n, bool)
        for i in bad:
            m[max(0, i - reach):i + reach + 1] = True
        m &= free
        Dn = D.copy()
        Dn[1:-1] = (D[:-2] + 2 * D[1:-1] + D[2:]) / 4
        D[m] = Dn[m]
    return P0 + D


def swing(lines, frames=None, every=2, steps=8, loose=None, follow=None, damping=2.5, iters=6, miss=.0015, later=False):
    """Makes lines move with the thing they are fixed to: a cable hanging from a shaking frame, a coiled lead, the
    free tail of a strap. Call it when the scene's motion is keyed and each line is a child of what carries it.

    lines     one object or a list: what cable(), hose(), loom() and strap() returned. Their held points (ends,
              clips, ties; for a strap everything but a tail that hangs out of a buckle) go with the line's own
              object, that is with its parent; the rest has mass, lags behind and swings back
    frames    (first, last) frame (default: the scene's);  steps: steps of the simulation per frame
    every     a shape is stored every this many frames: 2 stores every second frame, .5 stores two per frame, so
              that the blur inside a frame sees the line's own path. Between two shapes the line goes straight
    miss      metres: where going straight between two stored shapes would leave an end that follows something
              further than this from it at any step between them, or the free run further than four times this
              from where it was (a knock), a shape more is stored there, down to single steps (0: never; `added`
              in the result says how many: on a hard shake they are most of the cost)
    loose     'end' frees the line's last end as well (a lead that hangs with its plug in the air), for a line
              or, as {object name: 'end'}, per line
    follow    an object the line's last end goes with instead (a headset, a door): also a dict per line
    later     True: nothing is made now. The request is written on each line, and `settle()` carries it out: for
              a region that builds its lines before the shot has keyed what carries them
    damping   how fast a swing dies, per second (2.5: it has all but gone after a second and a half; a strap and
              a coiled cord lose theirs twice as fast)
    The length of every piece is kept (a coiled cord may stretch), and no bend goes under the line's least bend
    radius: where a frame does, it is named. The line is solved in the world with its mass, and a swing dies against
    what carries it: a place that travels at a steady speed takes its lines along as one that stands, and only its
    changes of speed, its turning and its shaking are a load on them. The shape a line was built in is where it
    rests. `steps` is also how finely the carrier's motion is read (8 a frame: 192 a second at 24 frames a second;
    give more for motion keyed finer). Call it in the shot, when the range is set and the motion is final (give
    `frames` the handles too): a line fixed to nothing that moves stores no shapes and says so, so that a check for
    motion is not told that still keys move. What is stored: absolute shape keys and one keyed time value, so
    nothing needs Python afterwards and motion blur sees the movement. The cost is the mesh once per stored shape
    (12 bytes a vertex): a metre of 6 mm cable every second frame of 960 is about 25 MB before compression.
    Returns one dict per line: keys, bend (the tightest radius of any stored shape, metres), bend_frame (where),
    rmin, eased (how many stored shapes a knock had folded tighter and that were opened out again), travel (the
    furthest any point went from its place, metres), seconds, megabytes. The same is in fit_swing on the object.
    A bend that stays under the radius is said in a line that starts FITOUT WARNING and names the frame."""
    sc = bpy.context.scene
    obs = [lines] if isinstance(lines, bpy.types.Object) else list(lines)
    if later:
        bpy.context.view_layer.update()
        for ob in obs:
            if 'fit_pins' not in ob:
                raise ValueError('swing: %s was not made by cable(), hose(), loom() or strap() of this version' % ob.name)
            fol = follow.get(ob.name) if isinstance(follow, dict) else follow
            if fol is not None:
                # Remember where it was attached. A shot can start the solve on a shutter
                # guard frame, with the follower already in a different pose.
                ob['fit_follow_m'] = json.dumps(np.round(np.array(fol.matrix_world.inverted() @ ob.matrix_world), 9).tolist())
            ob['fit_swing_ask'] = json.dumps(dict(every=every, steps=steps, loose=loose.get(ob.name) if isinstance(loose, dict) else loose,
                                                  follow=fol.name if fol is not None else None, damping=damping, iters=iters, miss=miss))
        return []
    f0, f1 = frames if frames else (sc.frame_start, sc.frame_end)
    fps = sc.render.fps / sc.render.fps_base
    steps = max(1, int(steps))
    k_every = max(1, int(round(every * steps)))                      # the stored shapes lie on steps of the simulation
    n_steps = int(round((f1 - f0) * steps))
    fs = f0 + np.arange(n_steps + 1) / steps
    keys0 = list(range(0, n_steps + 1, k_every))
    if keys0[-1] != n_steps:
        keys0.append(n_steps)
    dt = 1.0 / (fps * steps)
    out = []
    for ob in obs:
        t_0 = time.time()
        if 'fit_pins' not in ob:
            raise ValueError('swing: %s was not made by cable(), hose(), loom() or strap() of this version' % ob.name)
        if ob.data.shape_keys is not None:
            raise ValueError('swing: %s has shapes already (made with follow=?): make it without and give follow= here' % ob.name)
        P0 = np.array(json.loads(ob['fit_path']), float)
        pin = np.array(json.loads(ob['fit_pins']), bool)
        n = len(P0)
        rmin = float(ob.get('fit_rmin', 0.0))
        lo = loose.get(ob.name) if isinstance(loose, dict) else loose
        fol = follow.get(ob.name) if isinstance(follow, dict) else follow
        sect = ob.get('fit_section')
        s0 = _lengths(P0)
        stiff_end = np.zeros(0, int)
        if n > 3 and sect != 'strap':                                # a plug or a connector does not bend: where an end is held,
            reach = max(.028, 5 * float(ob.get('fit_d', .006)))      # the line is held for the length of its fitting; an end
            if pin[0]:                                               # that hangs free carries that length straight
                pin[s0 <= min(reach, s0[-1] / 3)] = True
            if pin[-1] and lo not in ('end', True):
                pin[s0 >= s0[-1] - min(reach, s0[-1] / 3)] = True
            elif lo in ('end', True):
                stiff_end = np.where(s0 >= s0[-1] - min(reach, s0[-1] / 3))[0]
                stiff_end = stiff_end[stiff_end >= 2]
        j = n - 1
        while j >= 0 and pin[j]:
            j -= 1
        tail = np.arange(j + 1, n)                                   # the held points of the last end
        if lo in ('end', True):
            pin[tail] = False
        Mw = _motion(ob, fs)
        Mi = np.linalg.inv(Mw)
        me = ob.data
        m = len(me.vertices)
        V0 = np.empty(m * 3)
        me.vertices.foreach_get('co', V0)
        V0 = V0.reshape(m, 3)
        q, si, _ = _seg_dist(V0, P0)
        Wd = _width_axis(P0, V0 - q, si) if ob.get('fit_section') == 'strap' else None
        Fw = rest_f = wspan = None
        if fol is not None and len(tail):
            Fw = _motion(fol, fs)
            # the end's points as the followed thing sees them: as they were when the line was made, if that was kept
            Q = np.array(json.loads(ob['fit_follow_m'])) if 'fit_follow_m' in ob else np.linalg.inv(Fw[0]) @ Mw[0]
            for clip in list(ob.children):
                if clip.get('fit_terminal'):                        # cable() made before swing(follow=...)
                    inv = Matrix(Q.tolist()) @ clip.matrix_parent_inverse
                    clip.parent, clip.matrix_parent_inverse = fol, inv
            rest_f = P0[tail] @ Q[:3, :3].T + Q[:3, 3]
            a = j
            while a >= 0 and not pin[a]:
                a -= 1
            wspan = np.zeros(n)                                      # the last free span gives way along its length
            wspan[a + 1:j + 1] = np.linspace(0, 1, j - a + 2)[1:-1]
            wspan[tail] = 1.0
        if float(np.abs(Mw - Mw[0]).max()) < 1e-9 and (Fw is None or float(np.abs(Fw - Fw[0]).max()) < 1e-9):
            # shapes that are all the same would tell a check for motion that this line moves
            _warn('FITOUT WARNING  %s is fixed to nothing that moves over frames %g to %g: no shapes are stored. Call swing '
                  'in the shot, after its motion is keyed' % (ob.name, f0, f1))
            res = dict(keys=0, frames=[float(f0), float(f1)], every=float(k_every) / steps, steps=steps, still=True, megabytes=0.0,
                       follow=fol.name if fol is not None else None)
            ob['fit_swing'] = json.dumps(res)
            out.append(res)
            continue
        seg = np.linalg.norm(np.diff(P0, axis=0), axis=1)
        lm = (seg[:-1] + seg[1:]) / 2
        # the radius each three points may bend to: the line's least, or what they have at rest where that is tighter
        r_tri = np.minimum(max(rmin, 1e-6), _circumradius(P0)) if n >= 3 else np.zeros(0)
        ks = .12 if sect == 'curly' else 1.0                         # a coiled cord gives; everything else keeps its length
        keep = math.exp(-damping * dt * (2.0 if sect in ('strap', 'curly') else 1.0))
        w = (~pin).astype(float)
        # what brings a point back to its place besides its own weight: the line's stiffness (a strap has next to none)
        fb = .5 if sect == 'strap' else .8 + 5.0 * float(ob.get('fit_stiff', .25))
        w2 = min((2 * math.pi * fb) ** 2, (.5 / dt) ** 2)
        # and what shares a bend out along the line (webbing has none, a coiled cord little)
        n_soft = 0 if sect == 'strap' or n < 4 else 1 if sect == 'curly' else 2 + int(round(4 * float(ob.get('fit_stiff', .25))))
        soft = ~pin
        soft[-1] = False
        soft[stiff_end] = False
        ev, od = np.arange(0, n - 1, 2), np.arange(1, n - 1, 2)
        tri = [np.arange(c, n - 2, 3) for c in range(3)]             # threes of points that share none: solved together

        def project(X, iters=iters):
            for _ in range(iters):
                for a in (ev, od):                                   # every piece keeps its length
                    d = X[a + 1] - X[a]
                    L = np.maximum(np.linalg.norm(d, axis=1), 1e-12)
                    ws = np.maximum(w[a] + w[a + 1], 1e-12)
                    c_ = d * ((L - seg[a]) / L * ks / ws)[:, None]
                    X[a] += c_ * w[a][:, None]
                    X[a + 1] -= c_ * w[a + 1][:, None]
                if rmin > 0:
                    for a in tri:                                    # no bend tighter than the least radius (or than it has at rest):
                        ab, ac = X[a + 1] - X[a], X[a + 2] - X[a]    # on a circle of radius r the middle one of three points stands
                        lc = np.maximum(np.linalg.norm(ac, axis=1), 1e-12)   # la * lb / 2r off the line through the other two
                        dc = ac / lc[:, None]
                        tau = np.clip(np.sum(ab * dc, 1) / lc, 0, 1)
                        e = ab - dc * np.sum(ab * dc, 1, keepdims=True)
                        h_ = np.maximum(np.linalg.norm(e, axis=1), 1e-12)
                        la_, lb_ = np.linalg.norm(ab, axis=1), np.linalg.norm(X[a + 2] - X[a + 1], axis=1)
                        over = np.maximum(h_ - la_ * lb_ / (2 * r_tri[a]), 0)
                        e *= (over / np.maximum(w[a + 1] + (1 - tau) ** 2 * w[a] + tau ** 2 * w[a + 2], 1e-12) / h_)[:, None]
                        X[a + 1] -= e * w[a + 1][:, None]
                        X[a] += e * ((1 - tau) * w[a])[:, None]
                        X[a + 2] += e * (tau * w[a + 2])[:, None]

        def rest_at(i_):
            Xr = P0 @ Mw[i_][:3, :3].T + Mw[i_][:3, 3]
            if Fw is not None:
                Xt = rest_f @ Fw[i_][:3, :3].T + Fw[i_][:3, 3]
                Xr = Xr + wspan[:, None] * (Xt - Xr[tail]).mean(0)
                Xr[tail] = Xt
            return Xr
        def finish(X, Xr, i_):
            """What every step does to the line after it has moved: its held points, its stiffness, its lengths and
            bends, its straight end fitting."""
            X[pin] = Xr[pin]
            if n_soft:                                               # its stiffness: it swings as a curve, a wave does not run down it
                D_ = X - Xr
                for _ in range(n_soft):
                    Dn = D_.copy()
                    Dn[1:-1] = (D_[:-2] + 2 * D_[1:-1] + D_[2:]) / 4
                    D_ = np.where(soft[:, None], Dn, D_)             # (held points and the free end keep theirs)
                X = Xr + D_
            if Wd is not None:                                       # webbing does not bend in its own plane: it swings across its width
                Ww = Wd @ Mw[i_][:3, :3].T
                X -= Ww * np.sum((X - Xr) * Ww, 1, keepdims=True)
            project(X)
            if len(stiff_end):
                r0_ = stiff_end[0] - 1
                X[stiff_end] = X[r0_] + _unit(X[r0_] - X[r0_ - 1]) * (s0[stiff_end] - s0[r0_])[:, None]
            if Wd is not None:
                X -= Ww * np.sum((X - Xr) * Ww, 1, keepdims=True)
            return X
        g_step = np.array([0.0, 0.0, -9.81]) * dt * dt
        X = rest_at(0)
        # the line's weight is real, and its own shape is where it rests: find the pull that holds it there (what
        # its stiffness and the things it lies on do), and let that pull turn with what carries the line
        hold = np.zeros((n, 3))
        for _ in range(40):
            Y = X + (g_step + hold) * w[:, None]
            project(Y)
            hold -= (Y - X)
            if float(np.abs(Y - X).max()) < 1e-8:
                break
        hold_l = hold @ Mw[0][:3, :3]
        sc0 = float(np.linalg.norm(Mw[0][:3, 0]))
        hold_l /= max(sc0 * sc0, 1e-12)
        Xp = X - (rest_at(1) - X) if n_steps else X.copy()
        allX = np.empty((n_steps + 1, n, 3), np.float32)             # the line at every step, as its own object sees it
        kset = set(keys0)
        Xr = X.copy()
        for i_ in range(n_steps + 1):
            Xq, Xr = Xr, rest_at(i_)
            if i_:
                # a swing dies against what carries the line, not against the world: a place that travels takes its
                # lines along, and only its changes of speed and its turning are a load on them
                go = Xr - Xq
                # (the spring acts from where the line was against where its place was then: Xq, not Xr)
                Xn = X + go + (X - Xp - go) * keep + (g_step + hold_l @ Mw[i_][:3, :3].T - w2 * (X - Xq) * (dt * dt)) * w[:, None]
                Xp, X = X, Xn
            X = finish(X, Xr, i_)
            if not np.isfinite(X).all():
                raise ValueError('swing: %s flew apart at frame %.2f; give it more steps per frame' % (ob.name, fs[i_]))
            Xs = X
            if i_ in kset:                                           # a stored shape is solved further (it is what is seen), on a copy:
                Xs = X.copy()                                        # the swing itself goes on from the step every step takes
                project(Xs, iters * 2)
            allX[i_] = Xs @ Mi[i_][:3, :3].T + Mi[i_][:3, 3]
        # between two stored shapes the line goes straight: where that would miss where it was, a shape more is stored
        add = []
        tight = np.full(n, .25)
        if Fw is not None:                                           # an end stays on what it follows to .7 mm inside a frame as well
            tight[tail] = max(1.0, miss / .0007) if miss else 1.0
        todo = list(zip(keys0[:-1], keys0[1:])) if miss and miss > 0 else []
        while todo:
            a_, b_ = todo.pop()
            if b_ - a_ < 2:
                continue
            t_ = ((np.arange(a_ + 1, b_) - a_) / float(b_ - a_))[:, None, None]
            dev = (np.linalg.norm(allX[a_ + 1:b_] - (allX[a_] * (1 - t_) + allX[b_] * t_), axis=2) * tight[None, :]).max(1)
            j_ = int(np.argmax(dev))
            if float(dev[j_]) > miss:
                add.append(a_ + 1 + j_)
                todo += [(a_, a_ + 1 + j_), (a_ + 1 + j_, b_)]
        keys = sorted(set(keys0) | set(add))
        shapes = allX[keys].astype(float)
        del allX
        if sect != 'strap' and n > 4 and pin.any():
            # a line leaves a held fitting along the fitting, not at an angle: next to every held stretch what it
            # has moved by is taken up gradually, over four times its least bend radius (a clamped end, not a hinge)
            ell = 4.0 * max(rmin, 2 * float(ob.get('fit_d', .006)))
            idx = np.arange(n)
            pl = np.maximum.accumulate(np.where(pin, idx, -1))       # the held point before each point, and the one after
            pr = np.minimum.accumulate(np.where(pin, idx, n)[::-1])[::-1]
            D_ = shapes - P0[None]
            for near, has in ((np.maximum(pl, 0), pl >= 0), (np.minimum(pr, n - 1), pr < n)):
                x_ = np.clip(np.abs(s0 - s0[near]) / ell, 0, 1)
                ramp = np.where(has, x_ * x_ * (3 - 2 * x_), 1.0)[None, :, None]
                Dn_ = D_[:, near]
                D_ = Dn_ + ramp * (D_ - Dn_)
            shapes = P0[None] + D_
        free = ~pin
        lo_i, hi_i = max(0, int(np.argmax(free)) - 2), n
        rad = np.stack([_circumradius(s_[lo_i:hi_i]) for s_ in shapes]) if n >= 3 else np.full((len(keys), 1), np.inf)
        # a hard knock can still fold a line for a frame or two (the solver above is given a fixed number of turns):
        # those stored shapes are opened out to the radius the line is allowed, or has at rest if that is tighter
        eased = 0
        r_ok = min(rmin, float(_circumradius(P0[lo_i:hi_i]).min())) if rmin > 0 and n >= 3 else 0.0
        for q_ in (np.where(rad.min(1) < .97 * r_ok)[0] if r_ok > 0 else ()):
            shapes[q_][lo_i:hi_i] = _ease(shapes[q_][lo_i:hi_i], P0[lo_i:hi_i], pin[lo_i:hi_i], r_ok * 1.02)
            rad[q_] = _circumradius(shapes[q_][lo_i:hi_i])
            eased += 1
        qworst = int(np.argmin(rad.min(1)))
        bend, bend_frame = float(rad.min()), float(fs[keys[qworst]])
        bend_at = float(s0[min(lo_i + int(np.argmin(rad[qworst])) + 1, n - 1)])   # how far along the line that is
        travel = float(np.linalg.norm(shapes - P0[None], axis=2).max())
        # ---- the mesh goes with its centre line: every vertex keeps its place in the frame of the nearest piece
        tt = np.clip(np.sum((q - P0[si]) * (P0[si + 1] - P0[si]), 1) / np.maximum(seg[si] ** 2, 1e-18), 0, 1)[:, None]
        nref = _perp(_unit(P0[1] - P0[0]))
        T0, N0 = _frames_along(P0[None], nref[None])
        T0, N0 = T0[0], N0[0]
        if Wd is not None:                                           # a strap's frame is its width: it cannot twist
            N0 = _across(Wd, T0)
        B0 = np.cross(T0, N0)
        fT, fN, fB = T0[si] * (1 - tt) + T0[si + 1] * tt, N0[si] * (1 - tt) + N0[si + 1] * tt, B0[si] * (1 - tt) + B0[si + 1] * tt
        off = V0 - (P0[si] * (1 - tt) + P0[si + 1] * tt)
        ca, cb, cc = np.sum(off * fN, 1)[:, None], np.sum(off * fB, 1)[:, None], np.sum(off * fT, 1)[:, None]
        ob.shape_key_add(name='rest', from_mix=False)
        key = me.shape_keys
        key.use_relative = False
        s_arc = np.concatenate([[0], np.cumsum(seg)])[None, :, None] / max(float(seg.sum()), 1e-9)
        for c0 in range(0, len(keys), 32):
            C = shapes[c0:c0 + 32]
            T1, N1 = _frames_along(C, np.broadcast_to(nref, (len(C), 3)))
            if Wd is not None:
                N1 = _across(np.broadcast_to(Wd, T1.shape), T1)
            elif pin[-1] or Fw is not None:                            # a held far end must not be left twisted: undo it along the run
                want = N0[-1][None].repeat(len(C), 0)
                if Fw is not None:
                    for q_, k_ in enumerate(keys[c0:c0 + 32]):
                        Rrel = (Mi[k_] @ Fw[k_] @ Q)[:3, :3]
                        want[q_] = Rrel @ N0[-1]
                Te = T1[:, -1]
                want = want - Te * np.sum(want * Te, 1, keepdims=True)
                want = want / np.maximum(np.linalg.norm(want, axis=1, keepdims=True), 1e-12)
                phi = np.arctan2(np.sum(np.cross(N1[:, -1], want) * Te, 1), np.sum(N1[:, -1] * want, 1))[:, None, None] * s_arc
                N1 = N1 * np.cos(phi) + np.cross(T1, N1) * np.sin(phi)
            B1 = np.cross(T1, N1)
            for q_ in range(len(C)):
                Ck, Tk, Nk, Bk = C[q_], T1[q_], N1[q_], B1[q_]
                V = (Ck[si] * (1 - tt) + Ck[si + 1] * tt + ca * (Nk[si] * (1 - tt) + Nk[si + 1] * tt) + cb * (Bk[si] * (1 - tt) + Bk[si + 1] * tt) +
                     cc * (Tk[si] * (1 - tt) + Tk[si + 1] * tt))
                kb = ob.shape_key_add(name='s%05d' % (c0 + q_), from_mix=False)
                kb.interpolation = 'KEY_LINEAR'
                kb.data.foreach_set('co', V.astype(np.float32).ravel())
        blocks = key.key_blocks
        for q_, k_ in enumerate(keys):
            key.eval_time = blocks[q_ + 1].frame
            key.keyframe_insert('eval_time', frame=float(fs[k_]))
        for fc_ in _fcurves(key):
            for kp in fc_.keyframe_points:
                kp.interpolation = 'LINEAR'
        key.eval_time = blocks[1].frame
        res = dict(keys=len(keys), frames=[float(f0), float(f1)], every=float(k_every) / steps, steps=steps, bend=round(min(bend, 1e6), 5),
                   bend_frame=round(bend_frame, 3), rmin=rmin, travel=round(travel, 5), seconds=round(time.time() - t_0, 2),
                   megabytes=round(len(keys) * m * 12 / 1e6, 2), follow=fol.name if fol is not None else None, eased=eased,
                   added=len(add), bend_at=round(bend_at, 4))
        ob['fit_swing'] = json.dumps(res)
        _say('swing', name=ob.name, **res)
        if r_ok > 0 and bend < r_ok * .95:
            _warn('FITOUT WARNING  %s bends to a radius of %.1f mm at frame %.2f, %.0f mm along it, while it swings; it should not '
                  'go under %.1f mm' % (ob.name, bend * 1000, bend_frame, bend_at * 1000, r_ok * 1000))
        out.append(res)
    return out


def settle(frames=None, scene=None):
    """In the shot, when its range and its motion are final: makes every line of the scene move that was asked
    for with swing(..., later=True) and has no shapes yet. Re-solves a followed line made on a stationary
    carrier if that carrier has since started to move. frames: (first, last), the handles included (default:
    the scene's range). Returns what swing returns, one dict per line; a line whose carrier still does not move
    stores nothing, says so, and is tried again by the next settle()."""
    sc = scene or bpy.context.scene
    out = []
    for ob in list(sc.objects):
        ask = ob.get('fit_swing_ask')
        if not ask or ob.type != 'MESH':
            continue
        a = json.loads(ask)
        name = a.pop('follow', None)
        fol = bpy.data.objects.get(name) if name else None
        keys = ob.data.shape_keys
        if keys is not None:
            if not keys.get('fit_static_base') or fol is None or not _moves(ob, frames):
                continue
            ob.shape_key_clear()
        out += swing(ob, frames=frames, follow=fol, **a)
    _say('settle', lines=len(out), moving=sum(1 for r in out if r.get('keys')))
    return out


def cable(path, d=.006, color='black', ends=(None, None), kind='round', slack=None, stiff=None, rmin=None, start_dir=None, end_dir=None,
          end_normals=(None, None), avoid=(), floor=None, follow=None, frames=None, every=1, lag=0.0, material=None, coil=None,
          seed=0, name='cable', collection=None, **opts):
    """A cable from point to point through the places that hold it, hanging between them as a real one does.

    path      [start, ..., end]: points (x, y, z), and for every clip, tie or grommet on the way a via(kind, at,
              normal) (see via() and on_frame()). The line's centre goes through the points; at a via it is
              held at the height that clip gives it and runs straight through it
    d         outside diameter in metres;  color: of the jacket, a name of COLORS or (r, g, b)
    ends      a fitting at the start and at the end: None (cut), 'connector' (a round plug with backshell and
              knurled locking ring in a panel socket with four screws), 'plug' (moulded, with ribbed strain
              relief), 'eye' (a crimped ring terminal under a nut on a stud: the path's point is the stud),
              'shrink' (heat-shrink over a pin), 'boot', 'gland' (a cable gland in a box wall), 'grommet';
              hoses also take 'fitting', 'banjo', 'clamp', 'nut'. A fitting holds the line straight inside it
    kind      'round', 'curly' (a coiled cord that stretches: coil is the coil's diameter), 'braid' (braided
              sleeve), 'corrugated' (split conduit)
    slack     extra length of every free span as a share of it (default .03): what makes it hang. A heavy
              line hangs more for the same slack only because you give it more. A list gives each span its
              own: slack=(.03, .3) leaves the loop a moving end needs in the last span only;  stiff: 0 (limp)
              .. 1 (it leaves its clips straight and bends wide)
    rmin      the least bend radius it may take (default 4 diameters). The solver opens tighter bends; if the
              places of the path themselves force one, it says so in a line starting FITOUT WARNING
    start_dir, end_dir   the direction the line runs at its two ends (default: free, or square to the surface
              `end_normals` names: end_normals=(None, (0, -1, 0)) plugs the end into a wall that faces -Y)
    avoid     objects that stand still which the line must stay out of: it is pushed off their skin, and where
              the straight way between two of its places goes through one it is led round it by one or two
              points of its own (the shortest way of down, sideways and up: a line `FITOUT led_round` says so).
              It knows only these objects and `floor` (a height it lies on): name the surface a thing stands on
              in one of them, or the way round may pass under the thing. What still ends inside is said in a
              line that starts FITOUT WARNING
    follow    an object the END of the line is fixed to. Bake after its motion is final. In a place that stands
              still (the object has no parent and no `base` is given) the line is solved in the world at most
              `every` frames apart (more keys where the target does not interpolate linearly) over `frames`
              (default: the scene's range) with the length it has now; lag: frames by which the middle of the
              moving span answers late (0: none; 2 to 4 reads as weight). In a place that itself moves
              (base=carrier; default: what the object hangs on) the line becomes a child of that carrier and
              swing() makes it move there, the carrier's own changes of speed and its turning being the load
              that swings it; where nothing moves yet nothing is stored and settle() does it in the shot.
              Either way the shapes are stored in the mesh as shape keys driven by one keyed value: no Python
              at render
    Returns the line; its clips are children. Custom properties: fit_path (the centre line), fit_length,
    fit_bend (the tightest radius), fit_tris, and for a followed line fit_follow (JSON: frames, taut: frames
    at which it was pulled straight, bend: the tightest radius over the frames). About 400 triangles per
    100 mm of 6 mm cable."""
    sl, st, rm = _LINES['cord' if kind == 'curly' else 'cable']
    mat = material or {'round': ('pvc', color), 'curly': ('pvc', color), 'braid': ('sleeve', color), 'corrugated': ('conduit', color)}[kind]

    def extra(L):
        if kind == 'curly':
            cd = coil or 3.2 * d
            turns = max(3, int(L * .75 / (1.15 * d)))
            return dict(m=max(24, turns * 12), turns=turns, coil=cd, lead=min(.2, .03 / max(L, 1e-6)))
        if kind == 'corrugated':
            return dict(m=max(8, 4 * int(L / max(.0025, .3 * d))))
        return {}
    return _line(path, d, kind, mat, ends, sl if slack is None else slack, st if stiff is None else stiff, (rm if rmin is None else rmin / d) * d,
                 start_dir, end_dir, end_normals, avoid, floor, follow, frames, every, lag, seed, name, collection, extra, opts,
                 ((coil or 3.2 * d) + d) / 2 if kind == 'curly' else None)


def hose(path, d=.014, cover='rubber', color=None, ends=('clamp', 'clamp'), slack=None, stiff=None, rmin=None, start_dir=None, end_dir=None,
         end_normals=(None, None), avoid=(), floor=None, follow=None, frames=None, every=1, lag=0.0, seed=0, name='hose', collection=None, **opts):
    """A hose, routed like cable(): stiffer, with wider bends and less slack.

    cover   'rubber' (matt black), 'braid' (stainless braid: the weave is in the material), 'silicone' (blue, or
            `color`), 'corrugated' (convoluted conduit or a breather: real ribs), 'clear' (PVC tube: you see
            through it), 'fabric' (cloth-braided fuel hose)
    ends    'clamp' (pushed over a spigot, with a worm-drive clip: its housing, screw and band tail), 'fitting'
            (a hose end with hexagons and a swivel nut: fitting=('anodised', 'blue'), nut=('anodised', 'red') are
            the classic pair on braided hose), 'banjo' (with its bolt and copper washers: the path's point is
            the bolt, end_normals the face it bolts to), 'nut', None
    About 650 triangles per 100 mm of 16 mm hose; a corrugated one about 3,300."""
    sl, st, rm = _LINES['hose']
    mat = {'rubber': ('rubber', color), 'braid': 'braid' if color is None else ('braid', color), 'silicone': ('silicone', color),
           'corrugated': ('conduit', color), 'clear': ('clear', color), 'fabric': ('sleeve', color)}[cover]
    mat = mat[0] if isinstance(mat, tuple) and mat[1] is None else mat
    section = 'corrugated' if cover == 'corrugated' else 'braid' if cover in ('braid', 'fabric') else 'round'
    if cover == 'braid' and 'fitting' not in opts:
        opts['fitting'] = ('anodised', 'blue')
        opts.setdefault('nut', ('anodised', 'red'))
    extra = (lambda L: dict(m=max(8, 4 * int(L / max(.003, .26 * d))))) if section == 'corrugated' else None
    return _line(path, d, section, mat, ends, sl if slack is None else slack, st if stiff is None else stiff, (rm if rmin is None else rmin / d) * d,
                 start_dir, end_dir, end_normals, avoid, floor, follow, frames, every, lag, seed, name, collection, extra, opts)


def loom(path, wires=7, wire_d=.0022, wrap='spots', colors=None, tape_every=.09, ends=(None, None), slack=None, stiff=None, rmin=None,
         start_dir=None, end_dir=None, end_normals=(None, None), avoid=(), floor=None, follow=None, frames=None, every=1, lag=0.0, seed=0,
         name='loom', collection=None, **opts):
    """A wiring loom: a bundle of coloured wires, routed like cable().

    wires   how many (1 to 40), each wire_d thick, packed round and slowly twisted;  colors: their colours in
            turn (default: WIRE_COLORS shuffled by the seed)
    wrap    'spots' (two turns of black tape every `tape_every` metres: how most hand-made looms are held), 'ties'
            (a cable tie there instead, its tail cut short: tie_tail=.008), 'spiral'
            (spiral wrap: a ribbon wound round with the wires showing between its turns), 'tape' (taped over all
            its length, each turn overlapping the last), 'conduit' (in split corrugated conduit), 'sleeve' (in
            braided sleeve), None (loose wires)
    Between the wraps the wires bunch and now and then one climbs over its neighbour, as in a loom laid by
    hand; lay=0 gives the even machine-made bundle, lay=2 an untidy one.
    The loom's diameter is in fit_d on the object returned: clips and ties of the path are sized by it.
    About 20,000 triangles per metre for seven wires; in conduit or sleeve the wires are not built."""
    rnd = random.Random(seed * 31 + 7)
    pack = _pack(max(1, int(wires))) * wire_d
    d = 2 * (float(np.linalg.norm(pack, axis=1).max()) + wire_d / 2)
    cols = list(colors) if colors else rnd.sample(WIRE_COLORS, len(WIRE_COLORS))
    sl, st, rm = _LINES['loom']
    if wrap in ('conduit', 'sleeve', 'tape'):
        d = d + (.003 if wrap == 'conduit' else .0008)
        section = {'conduit': 'corrugated', 'sleeve': 'braid', 'tape': 'taped'}[wrap]
        mat = {'conduit': 'conduit', 'sleeve': 'sleeve', 'tape': 'tape_cloth' if opts.get('cloth') else 'tape_pvc'}[wrap]
        extra = lambda L: dict(m=max(8, (4 if wrap == 'conduit' else 6) * int(L / (max(.0025, .3 * d) if wrap == 'conduit' else .011))))   # noqa: E731
    else:
        section, mat = ('spiral', ('nylon', opts.get('wrap_color', 'black'))) if wrap == 'spiral' else ('wires', None)

        def extra(L):
            m = max(6, int(L / .006))
            n_t = int(L / tape_every) if wrap in ('spots', 'ties') else 0
            tapes = [int(m * (j + .5 + rnd.uniform(-.2, .2)) / n_t) for j in range(n_t)]
            ribbon = max(.006, .9 * d)
            turns = max(2, int(L / (1.45 * ribbon)))
            return dict(m=m, pack=pack, colors=[cols[i % len(cols)] for i in range(len(pack))], wire_d=wire_d, twist=2 * math.pi / .35, tapes=tapes,
                        tape='tape_pvc', tape_w=.019, mh=turns * 12, turns=turns, ribbon=ribbon, lay=float(opts.get('lay', 1.0)),
                        tie_wrap=wrap == 'ties', tie_tail=float(opts.get('tie_tail', .008)))
    return _line(path, d, section, mat, ends, sl if slack is None else slack, st if stiff is None else stiff, (rm if rmin is None else rmin / d) * d,
                 start_dir, end_dir, end_normals, avoid, floor, follow, frames, every, lag, seed, name, collection, extra, opts)


def pipe(path, d=.008, material='copper', bend_radius=None, ends=('nut', 'nut'), seed=0, name='pipe', collection=None, **opts):
    """A rigid pipe (brake, fuel, coolant, air): straight runs joined by bends of one radius, as a pipe bender
    leaves them. path: the corner points, and via('p' | 'saddle', at, normal) where it is clipped (the clip's place
    is then a point of the run). material: 'copper', 'alu', 'stainless', 'steel', ('paint', 'green') ...;
    bend_radius: of the centre line (default 3 diameters); ends: 'nut' (a tube nut), 'fitting', None."""
    unsupported = set(opts).intersection(('follow', 'frames', 'every', 'lag', 'floor', 'avoid', 'slack', 'stiff', 'rmin'))
    if unsupported:
        raise ValueError('rigid pipe does not support flexible line options %s' % sorted(unsupported))
    A = _anchors(path, d, (None, None), None, None, (None, None))
    for a in A:
        if a['via'] not in (None, 'point', 'p', 'saddle'):
            raise ValueError("pipe accepts 'p' and 'saddle' clips, got %r" % a['via'])
    radius = 3.0 * d if bend_radius is None else bend_radius
    C = _fillet_path([a['c'] for a in A], radius, 9.0)
    bend = float(_circumradius(C).min(initial=np.inf))
    if bend + 1e-6 < radius:
        _warn('FITOUT WARNING  %s bend is %.2f mm instead of %.2f mm. Lengthen the legs' % (name, bend*1000, radius*1000))
    b = _B()
    sides = 8 if d < .012 else 12
    ang = np.arange(sides) * (2 * math.pi / sides)
    b.sweep(C, np.stack([np.cos(ang), np.sin(ang)], 1) * (d / 2), material)
    ref = _perp(C[1] - C[0])
    for kind_e, i0, i1 in ((ends[0], 1, 0), (ends[1], len(C) - 2, len(C) - 1)):
        if kind_e:
            _end_into(b, kind_e, _mat4(_basis(_unit(C[i1] - C[i0]), ref), C[i1]), d, dict({'nut': 'brass', 'fitting': 'brass'}, **opts))
    ob = _obj(name, b.mesh(_name('pipe', name, seed) + '_%d' % len(bpy.data.meshes)), collection)
    boxes = []
    for a in A:
        if a['via'] in ('p', 'saddle'):
            q, si, _ = _seg_dist(a['c'][None], C)
            if np.linalg.norm(q[0] - a['c']) > .0001:
                _warn('FITOUT WARNING  %s misses the clip at %s. Put clips on straight runs' % (name, a['at']))
            t = _unit(C[si[0] + 1] - C[si[0]])
            t = _unit(t - a['n'] * float(t @ a['n']))
            R0 = _basis(a['n'])
            turn = math.atan2(float(t @ R0[:, 1]), float(t @ R0[:, 0])) + (math.pi if a['flip'] else 0.0)
            _child(clip(a['via'], d, seed=seed + len(ob.children), at=a['at'], normal=a['n'], turn=math.degrees(turn), collection=collection,
                        **{k: v for k, v in a['kw'].items() if k in ('material', 'fastener')}), ob)
            Mc = _mat4(R0, a['at']) @ Matrix.Rotation(turn, 4, 'Z')
            boxes += [dict(M=np.round(np.array(Mc), 6).tolist(), lo=list(lo), hi=list(hi)) for lo, hi in _clip_geo(a['via'], d)['solids']]
    ob['fit_path'], ob['fit_clips'] = json.dumps(np.round(C, 5).tolist()), json.dumps(boxes)
    ob['fit_d'], ob['fit_length'] = d, float(_lengths(C)[-1])
    ob['fit_rmin'], ob['fit_bend'] = radius, min(bend, 1e6)
    _say('pipe', name=name, length=ob['fit_length'], clips=len(ob.children), tris=tris(ob))
    return ob


# ------------------------------------------------------------------ soft goods: straps, buckles, seams, pads, nets, covers
def _stitches(b, A, C, N, mat, wid=.0007, rise=.00035, sink=.0002):
    """Stitches as real thread: each runs from A[i] to C[i] on a surface whose normal is N[i], arched in the
    middle, its two ends going into the cloth."""
    A, C, N = np.asarray(A, float), np.asarray(C, float), np.asarray(N, float)
    m = len(A)
    if not m:
        return
    side = np.cross(_unit(C - A), N)
    rings = np.stack([A - N * sink, (A + C) / 2 + N * rise, C - N * sink], 1)
    cor = np.stack([side * wid / 2 + N * wid * .3, -side * wid / 2 + N * wid * .3, -side * wid / 2 - N * wid * .3, side * wid / 2 - N * wid * .3], 1)
    V = rings[:, :, None, :] + cor[:, None, :, :]
    base = np.arange(m) * 12
    q = [np.stack([base + r * 4 + j, base + (r + 1) * 4 + j, base + (r + 1) * 4 + (j + 1) % 4, base + r * 4 + (j + 1) % 4], 1)
         for r in (0, 1) for j in range(4)]
    b.add(V.reshape(-1, 3), np.concatenate(q), mat)


def _stitch_row(b, P, N, mat, pitch=.0035, wid=.0007):
    """A row of stitches along the polyline P, on a surface with normal N (one vector, or one per point)."""
    P = np.asarray(P, float)
    N = np.broadcast_to(np.asarray(N, float), P.shape)
    L = _lengths(P)
    k = max(1, int(round(L[-1] / pitch)))
    s = np.linspace(0, L[-1], k + 1)
    Q = np.stack([np.interp(s, L, P[:, c]) for c in range(3)], 1)
    Nn = _unit(np.stack([np.interp(s, L, N[:, c]) for c in range(3)], 1))
    d = Q[1:] - Q[:-1]
    _stitches(b, Q[:-1] + d * .12, Q[:-1] + d * .88, _unit(Nn[:-1] + Nn[1:]), mat, wid)
    return k


def _rect(x0, x1, hw):
    return np.array([(x0, -hw), (x1, -hw), (x1, hw), (x0, hw)])


def sealer(points, normal=(0, 0, 1), width=.014, spots=.045, color='grey', material=None, seed=0, name='seam_sealer', collection=None):
    """The seam of a sheet-metal shell: a bead of sealer brushed along a lap of two panels, uneven as a hand leaves
    it, and a row of spot welds beside it. Painted with the shell, it is what tells a pressed floor from a slab.

    points    the seam's line on the surface (two or more points);  normal: out of the surface
    width     of the brushed bead (it swells and thins along the run);  spots: pitch of the spot welds beside it
              (None: no spot welds)
    color     of the paint over it, or give material=: a kind of material() or (kind, colour)
    Returns one mesh, about 2,500 triangles per metre."""
    rnd = np.random.default_rng(seed * 17 + 3)
    C = _resample(_fillet_path(points, .03, 12), step=.006)
    n = len(C)
    nrm = _unit(normal)
    T = _unit(np.gradient(C, axis=0))
    Sd = _unit(np.cross(nrm[None], T))
    s = _lengths(C)
    ph = rnd.uniform(0, 6.28, 6)
    wob = .0022 * np.sin(s * 23 + ph[0]) + .0012 * np.sin(s * 61 + ph[1]) + rnd.normal(0, .0004, n)       # the brush wanders
    wid = width / 2 * (1 + .22 * np.sin(s * 17 + ph[2]) + .12 * np.sin(s * 47 + ph[3]) + rnd.normal(0, .04, n))
    hgt = .0016 * (1 + .35 * np.sin(s * 29 + ph[4]) + rnd.normal(0, .08, n))
    wid[[0, -1]] *= .5
    mt = material or ('paint', color)
    b = _B()
    k = 7
    a = np.linspace(0, math.pi, k)
    G = np.stack([C + Sd * (wob + wid * math.cos(a_))[:, None] + nrm[None] * (hgt * math.sin(a_) ** .7 + .00005)[:, None] for a_ in a], 1)
    G[:, 1:-1] += nrm[None, None] * (.00025 * np.sin(s * 310 + ph[5]))[:, None, None]       # brush marks across the bead
    b.grid(G, mt, flip=True)
    step_ = .05                                                      # the lap itself: one panel's edge, a step in the sheet
    lap = np.stack([C + Sd * (.5 * width + .004) + nrm[None] * h_ for h_ in (.00005, .0009)], 1)
    lap2 = np.stack([C + Sd * (.5 * width + .004) + nrm[None] * .0009, C + Sd * (.5 * width + .004 + step_ * 0 + .0005) + nrm[None] * .0009], 1)
    b.grid(lap, mt)
    if spots:
        ss = np.arange(spots / 2, s[-1] - spots / 4, spots) + rnd.normal(0, spots * .08, max(0, len(np.arange(spots / 2, s[-1] - spots / 4, spots))))
        for q in ss:
            c = np.array([np.interp(q, s, C[:, j]) for j in range(3)])
            i = int(np.clip(np.searchsorted(s, q), 0, n - 1))
            M = _mat4(np.stack([T[i], Sd[i], nrm], 1), c - Sd[i] * (.5 * width + .009) + nrm * .00004)
            r_ = .0028 + rnd.uniform(-.0003, .0003)
            _lathe(b, Matrix(M), [(.00012, r_ * 1.35), (.00002, r_ * 1.15), (-.00022, r_ * .8), (-.00030, r_ * .3)], mt, 12, start='open')
    ob = _obj(name, b.mesh(_name('sealer', name, seed) + '_%d' % len(bpy.data.meshes)), collection)
    _say('sealer', length=float(s[-1]), tris=ob['fit_tris'])
    return ob


def buckle(kind='cam', width=.05, material=None, color='black', at=None, normal=None, turn=0.0, name=None, collection=None, points=5):
    """The hardware a strap goes through or is sewn to. It lies on its own XY plane, the webbing running along X.

    'cam'     a cam buckle of pressed steel: base, side walls, pin and a sprung lever with a knurled cam. The
              strap from -X goes under the cam and its tail comes out at +X; a second strap is sewn to the bar
              at +X
    'ladder'  a plastic ladder lock: the strap from -X comes up through the front slot, turns back over the
              front bar and its tail lies on itself; the bar at +X takes a sewn strap
    'slide'   a three-bar slide: the strap weaves under, over, under and goes on
    'side'    a plastic side-release buckle, closed: a sewn strap at each end
    'latch'   a metal lift-lever buckle: a sewn strap at +X; the strap from -X ends in a tongue that is in it
    'rotary'  a rotary quick-release hub: round body, knurled knob, five tongues go into it (two up, two to the
              sides, one down; points=6: two down, for a six-point harness); straps that end at it get their
              tongue, and each strap takes a place of its own
    width     of the webbing it is for;  material, color: of its body (default: what such a buckle is made of)
    Give the object as an end of strap(): strap([...], ends=('bracket', the_buckle)). The strap finds the port on
    the side it comes from. 200 to 1,000 triangles."""
    w, th = float(width), .0016
    mt = material if material is not None else {'cam': 'zinc', 'ladder': ('nylon', color), 'slide': 'black_oxide', 'side': ('nylon', color),
                                                'latch': 'chrome', 'rotary': ('anodised', color)}.get(kind)
    I = Matrix.Identity(4)
    tp = .003 if kind == 'ladder' else .0025                         # thickness of a moulded or pressed plate
    zc = (.004 if kind == 'ladder' else th + .0012) + tp / 2         # its middle: it rides on the webbing under it
    R = max(.034, .72 * w)

    def make():
        b = _B()
        if kind == 'cam':
            hw = w / 2 + .004
            _plate_into(b, _rect(-.030, .034, hw), [_rect(.022, .029, w / 2 + .001)], .0018, mt, Matrix.Translation((0, 0, .0009)), .0003)
            wall = np.array([(-.022, 0), (.016, 0), (.016, .010), (.004, .016), (-.008, .016), (-.022, .006)])
            for sg in (-1, 1):
                _plate_into(b, wall, (), .0018, mt, Matrix(((1, 0, 0, 0), (0, 0, -1, sg * (hw - .0009)), (0, 1, 0, .0016), (0, 0, 0, 1))), .0003)
            My = Matrix(((1, 0, 0, -.002), (0, 0, 1, 0), (0, -1, 0, .0098), (0, 0, 0, 1)))      # the lathe's axis: across the strap
            _lathe(b, My, [(hw + .001, .002), (-hw - .001, .002)], 'stainless', 8)
            _lathe(b, My, [(w / 2 - .001, ('knurl', .0062)), (-w / 2 + .001, ('knurl', .0062))], mt, 24)
            ca, sa = math.cos(math.radians(22)), math.sin(math.radians(22))
            rl = w / 2 - .001
            lever = np.concatenate([[(-.004, -rl), (.030, -rl)], _arc((.030, 0), rl, -math.pi / 2, math.pi / 2, 12)[1:-1], [(.030, rl), (-.004, rl)]])
            _plate_into(b, lever, [(.030 + rl * .55, 0, .005)], .0018, mt, Matrix(((-ca, 0, -sa, -.002), (0, 1, 0, 0), (sa, 0, -ca, .0113), (0, 0, 0, 1))), .0003)
        elif kind == 'ladder':
            hw = w / 2 + .005
            _plate_into(b, _rounded_rect(.058, 2 * hw, .004, 3) + np.array([.005, 0]),
                        [_rect(-.014, -.006, w / 2 + .0008), _rect(.020, .027, w / 2 + .0008)], tp, mt, Matrix.Translation((0, 0, zc)), .0005)
            for x in (0.0, .005, .010):                              # the ladder: ridges that bite the webbing
                _slab(b, _rect(x - .0008, x + .0008, w / 2), zc + tp / 2 - .0003, zc + tp / 2 + .0007, mt, .0003)
            _slab(b, _rect(-.0245, -.021, hw - .003), zc, zc + tp / 2 + .0025, mt, .0006)        # the lip a thumb lifts
        elif kind == 'slide':
            hw = w / 2 + .005
            _plate_into(b, _rounded_rect(.034, 2 * hw, .003, 3), [_rect(-.011, -.003, w / 2 + .0008), _rect(.003, .011, w / 2 + .0008)], tp, mt,
                        Matrix.Translation((0, 0, zc)), .0005)
        elif kind in ('side', 'latch'):
            hw = w / 2 + .006
            if kind == 'side':
                _slab(b, _rounded_rect(.036, 2 * hw, .005, 3) + np.array([.008, 0]), 0, .011, mt, .0012)
                _slab(b, _rounded_rect(.022, 2 * hw - .002, .003, 3) + np.array([-.020, 0]), .001, .010, mt, .001)
                for sg in (-1, 1):
                    _slab(b, _rounded_rect(.014, .004, .0015, 2) + np.array([.005, sg * (hw - .0008)]), .003, .008, mt, .0006)
                ends_x = ((.026, .030, .035), (-.031, -.035, -.040))
            else:
                _slab(b, _rounded_rect(.062, 2 * hw, .006, 3), 0, .013, mt, .0012)
                _slab(b, _rounded_rect(.046, w - .004, .004, 3) + np.array([.004, 0]), .0128, .0152, mt, .0006)
                _slab(b, _rounded_rect(.008, w - .012, .002, 2) + np.array([-.021, 0]), .015, .0185, mt, .0006)
                _slab(b, _rounded_rect(.004, w * .5, .001, 2) + np.array([-.0302, 0]), .004, .009, 'shadow', .0002)      # the mouth
                ends_x = ((.031, .036, .041),)
            for xb, x0, x1 in ends_x:                                # a bar beyond the end, with a slot before it
                _slab(b, _rounded_rect(abs(x1 - x0), 2 * hw - .002, .0012, 2) + np.array([(x0 + x1) / 2, 0]), .003, .0075, mt, .0006)
                for sg in (-1, 1):
                    _slab(b, _rounded_rect(abs(x1 - xb) + .001, .004, .001, 2) + np.array([(xb + x1) / 2, sg * (hw - .003)]), .0032, .0073, mt, .0005)
        elif kind == 'rotary':
            _lathe(b, I, [(.020, R - .004), (.017, R), (.003, R), (0, R - .003)], mt, 32)
            _lathe(b, Matrix.Translation((0, 0, .0198)), [(.010, .36 * R), (.009, ('knurl', .42 * R)), (.001, ('knurl', .42 * R)), (0, .46 * R)],
                   material or 'alu', 24)
        else:
            raise ValueError("buckle kind must be 'cam', 'ladder', 'slide', 'side', 'latch' or 'rotary', not %r" % (kind,))
        return b
    lo = th / 2 + .0002
    if kind == 'cam':
        zs = .0018 + th / 2 + .0001
        ports = [dict(kind='route', out=(-1, 0, 0), route=[(-.034, 0, zs), (-.012, 0, zs), (.010, 0, zs + .0003), (.022, 0, zs + .0022), (.034, 0, .0068)]),
                 dict(kind='bar', out=(1, 0, 0), p=(.0315, 0, .0009), r=.0027)]
    elif kind == 'ladder':
        zt = zc + tp / 2 + th / 2 + .0003
        ports = [dict(kind='route', out=(-1, 0, 0), route=[(-.044, 0, lo), (-.027, 0, lo + .0004), (-.0155, 0, zc - tp / 2 - th / 2 - .0002), (-.0085, 0, zc),
                                                           (-.0125, 0, zt + .0012), (-.020, 0, zt + .0004), (-.030, 0, zt + .0026)]),
                 dict(kind='bar', out=(1, 0, 0), p=(.0305, 0, zc), r=.0038)]
    elif kind == 'slide':
        zt = zc + tp / 2 + th / 2 + .0002
        ports = [dict(kind='route', out=(-1, 0, 0), route=[(-.03, 0, lo), (-.0125, 0, lo), (-.007, 0, zc), (-.0025, 0, zt), (.0025, 0, zt), (.007, 0, zc),
                                                           (.0125, 0, lo), (.03, 0, lo)])]
    elif kind == 'side':
        ports = [dict(kind='bar', out=(1, 0, 0), p=(.0325, 0, .00525), r=.0034), dict(kind='bar', out=(-1, 0, 0), p=(-.0375, 0, .00525), r=.0034)]
    elif kind == 'latch':
        ports = [dict(kind='bar', out=(1, 0, 0), p=(.0385, 0, .00525), r=.0034), dict(kind='mouth', out=(-1, 0, 0), p=(-.031, 0, .0065))]
    else:
        ports = [dict(kind='mouth', out=(math.cos(a), math.sin(a), 0), p=(R * math.cos(a), R * math.sin(a), .010))
                 for a in (math.radians(q) for q in ((55, 125, 180, 0, 252, 288) if points == 6 else (55, 125, 180, 0, 270)))]
    ob = _obj(name or 'buckle_' + kind, _shared('buckle', (kind, round(w, 4), repr(mt)), make), collection, at, normal, turn)
    ob['fit_ports'] = json.dumps(ports)
    return ob


def _port(obj, toward):
    """The place on a buckle for a strap that comes from `toward`: the port whose way out points there, in world
    space."""
    bpy.context.view_layer.update()
    Mw = np.array(obj.matrix_world)
    R, o = Mw[:3, :3], Mw[:3, 3]
    d = _unit(np.asarray(toward, float) - o)
    ports = json.loads(obj['fit_ports'])
    taken = json.loads(obj.get('fit_taken', '[]'))
    free = [i for i in range(len(ports)) if i not in taken] or list(range(len(ports)))
    bi = max(free, key=lambda i: float(_unit(R @ np.array(ports[i]['out'], float)) @ d))
    best = ports[bi]
    obj['fit_taken'] = json.dumps(taken + [bi])
    out = dict(kind=best['kind'], out=_unit(R @ np.array(best['out'], float)), up=_unit(R[:, 2]), r=best.get('r', .0015))
    if best['kind'] == 'route':
        out['route'] = [R @ np.array(q, float) + o for q in best['route']]
    else:
        out['E'] = R @ np.array(best['p'], float) + o
    return out


def _bridge(P, pin, trees, reach=.012, iters=80):
    """A taut strap does not follow the dips of what it lies on (the groove beside a piped edge, the gap between
    two cushions): where it would, it is lifted to span them. Points only ever move away from the surface."""
    N = np.zeros_like(P)
    for i in range(len(P)):
        for tree in trees:
            loc, nrm, _, dist = tree.find_nearest(Vector(P[i]), reach)
            if loc is not None:
                N[i] = np.array(nrm)
    free = (~pin & (np.linalg.norm(N, axis=1) > 0)).astype(float)
    for _ in range(iters):
        d = np.sum(((P[:-2] + P[2:]) / 2 - P[1:-1]) * N[1:-1], 1)
        P[1:-1] += N[1:-1] * (np.clip(d, 0, None) * free[1:-1] * .5)[:, None]
    return P


def _cranked(b, M, hw, ang, t=.003, mat='zinc', back=.016, foot=.013, arm=.030, rb=.005):
    """A bolt-down strap bracket: a flat foot (the bolt is at its origin, M is the middle of its thickness) and an
    arm bent up by `ang` with a slot for the webbing. Returns the centre of the bar beyond the slot, the arm's
    direction and the normal of its upper face, in world space."""
    e, rc, k = min(.0004, t * .2), .006, 3
    o = np.concatenate([[(foot, -hw), (foot, hw)], _arc((-back + rc, hw - rc), rc, math.pi / 2, math.pi, k),
                        _arc((-back + rc, -hw + rc), rc, math.pi, 1.5 * math.pi, k)])
    _plate_into(b, o, (), t, mat, M, e, (0,))
    n = max(3, int(math.ceil(math.degrees(ang) / 12)))
    ph = np.linspace(0, ang, n + 1)
    z = np.zeros(n + 1)
    C = np.stack([foot + rb * np.sin(ph), z, rb * (1 - np.cos(ph))], 1)
    T, N = np.stack([np.cos(ph), z, np.sin(ph)], 1), np.stack([-np.sin(ph), z, np.cos(ph)], 1)
    R = np.array(M)[:3, :3]
    sec = np.array([(t / 2, -hw), (t / 2, hw), (t / 2 - e, hw + e), (-t / 2 + e, hw + e), (-t / 2, hw), (-t / 2, -hw), (-t / 2 + e, -hw - e),
                    (t / 2 - e, -hw - e)])
    b.sweep(_tf(M, C), sec, mat, frames=(T @ R.T, N @ R.T, np.cross(T, N) @ R.T), caps=False, uv=False)
    Ma = M @ Matrix.Translation((foot + rb * math.sin(ang), 0, rb * (1 - math.cos(ang)))) @ Matrix.Rotation(-ang, 4, 'Y')
    o = np.concatenate([[(0, -hw)], _arc((arm - rc, -hw + rc), rc, -math.pi / 2, 0, k), _arc((arm - rc, hw - rc), rc, 0, math.pi / 2, k), [(0, hw)]])
    _plate_into(b, o, [_rect(arm - .0135, arm - .007, hw - .004)], t, mat, Ma, e, (len(o) - 1,))
    Mn = np.array(Ma)
    return Mn[:3, :3] @ np.array([arm - .0035, 0, 0]) + Mn[:3, 3], Mn[:3, 0].copy(), Mn[:3, 2].copy()


def strap(path, width=.05, thickness=.0016, color='red', ends=('sewn', 'sewn'), over=(), slack=.004, twist=0.0, tail=.10, bar=.003,
          stitch='natural', floor=None, seed=0, name='strap', collection=None, keep=None, keep_color='black'):
    """A webbing strap: woven (the weave is in the material, the selvedge in the mesh), led over things, its ends
    folded round a bar and sewn with a box and a cross, or taken through a buckle with a tail left over.

    path      the points it passes, between its two ends: (x, y, z), or ((x, y, z), normal) to say which way its
              face looks there. With a word as an end the first or last point is that end
    ends      for each end: 'sewn' (round a bar of yours of radius `bar`, with box-and-cross stitching), 'cut',
              'bracket' (sewn to a cranked plate bolted down: the point is the bolt, its normal the surface's),
              'tongue' (sewn to a metal tongue), or a buckle made by buckle(): the strap then goes through it
              (cam, ladder, slide: it leaves `tail` metres over, which lie on the strap, on `over` and on the
              floor), is sewn to its bar, or ends in a tongue that sits in it (latch, rotary), whichever the
              buckle has on the side the strap comes from
    over      objects it lies on (a seat, a padded edge, a body, another strap): it is laid on their skin
    slack     extra length as a share (0.004: pulled tight; 0.05: hanging loose);  twist: turns along its length
    width     25, 38, 50 and 75 mm are the widths sold;  color: of the webbing;  stitch: of the thread
    keep      what holds a tail left over from a buckle to its strap: 'tape' (two turns of tape near its end),
              'tie' (a cable tie), None (it lies free and swing() can move it);  keep_color: of the tape or tie
    Returns the strap (one mesh; plates and bolts of its ends are in it). About 7,000 triangles per metre and
    2,500 for each sewn end."""
    w, th = float(width), float(thickness)
    if any(isinstance(end, bpy.types.Object) for end in ends):
        bpy.context.view_layer.update()   # toward() needs both buckle transforms before either end is built
    body = [(np.asarray(p[0], float), _unit(p[1])) if len(p) == 2 else (np.asarray(p, float), None) for p in path]
    specs = []
    for e in (0, 1):
        specs.append(('port', ends[e]) if isinstance(ends[e], bpy.types.Object) else (ends[e], body.pop(0 if e == 0 else -1)))

    def toward(e):
        if body:
            return body[0][0] if e == 0 else body[-1][0]
        o = specs[1 - e]
        return np.array(o[1].matrix_world.translation) if o[0] == 'port' else o[1][0]
    b = _B()
    wm, tm = ('webbing', color), ('thread', stitch)
    sewn, pieces = [], []                                            # where a box and cross is sewn: bar centre, out, up

    def bar_piece(Eb, out, up, rb):
        rho = rb + th / 2 + .0002
        sh = [(.050, th / 2), (.014, th / 2), (.006, rho * .92)] + [(rho * math.cos(a), rho * math.sin(a)) for a in np.linspace(math.pi / 2, 1.5 * math.pi, 9)] + \
             [(.006, -rho * .92), (.014, -th / 2 - .0002), (.048, -th / 2 - .0002)]
        sewn.append((Eb, out, up))
        return [Eb + out * s_ + up * h_ for s_, h_ in sh]
    for e in (0, 1):
        kind, q = specs[e]
        tw, tail_dir = toward(e), None
        if kind == 'port':
            P_ = _port(q, tw)
            kind = P_['kind']
        else:
            out = _unit(tw - q[0])
            up = q[1] if q[1] is not None else _basis(out, (0, 0, 1))[:, 0]
            P_ = dict(E=q[0], out=out, up=_unit(up - out * float(up @ out)), r=bar)
        out, up = P_['out'], P_['up']
        if kind == 'route':
            pts = list(_fillet_path(P_['route'], .002, 15))
            out, tail_dir = -_unit(pts[1] - pts[0]), _unit(pts[-1] - pts[-2])
        elif kind == 'cut':
            pts = [P_['E']]
        elif kind in ('sewn', 'bar'):
            pts = bar_piece(P_['E'], out, up, P_['r'])
        elif kind in ('mouth', 'tongue'):
            hw = w / 2 + .005
            outl = np.array([(-.012, -.011), (.014, -.011), (.022, -hw), (.043, -hw), (.043, hw), (.022, hw), (.014, .011), (-.012, .011)])
            _plate_into(b, outl, [(-.004, 0, .0035), _rect(.030, .036, w / 2 + .001)], .0025, 'chrome',
                        _mat4(np.stack([out, np.cross(up, out), up], 1), P_['E']), .0004)
            pts = bar_piece(P_['E'] + out * .0395, out, up, .0037)
        elif kind == 'bracket':
            nrm = q[1] if q[1] is not None else np.array([0.0, 0.0, 1.0])
            d3 = _unit(tw - q[0])
            f = d3 - nrm * float(d3 @ nrm)
            f = _unit(f) if np.linalg.norm(f) > 1e-6 else _perp(nrm)
            ang = float(np.clip(math.asin(float(np.clip(d3 @ nrm, -1, 1))), math.radians(20), math.radians(75)))
            Rf = np.stack([f, np.cross(nrm, f), nrm], 1)
            Eb, out, up = _cranked(b, _mat4(Rf, q[0] + nrm * .0015), w / 2 + .005, ang)
            _bolt_into(b, 'M8', _mat4(Rf, q[0] + nrm * .003), 'hex', 'zinc', 12, .3 + seed + e)
            pts = bar_piece(Eb, out, up, .0038)
        else:
            raise ValueError("a strap's end must be 'sewn', 'cut', 'bracket', 'tongue' or a buckle, not %r" % (kind,))
        pieces.append((np.array(pts), out, up, tail_dir))
    (p0, out0, up0, tail0), (p1, out1, up1, tail1) = pieces
    A = [dict(via=None, c=p0[0], hold=0.0, t=out0, n=None)] + [dict(via=None, c=q[0], hold=0.0, t=None, n=None) for q in body] + \
        [dict(via=None, c=p1[0], hold=0.0, t=-out1, n=None)]
    for i in range(1, len(A) - 1):
        A[i]['t'] = _unit(A[i + 1]['c'] - A[i - 1]['c'])
    P, pin, spans, pull = _solve(A, th, slack, .3, seed, .004)
    trees = _bvh(over) if over else []
    P, _ = _relax(P, pin, pull, th / 2 + .0002, .004, .3, (), trees, floor)
    if trees:
        P = _bridge(P, pin, trees)
    # ---- which way its face looks along the run: as said at the points, as the things under it say, blended between
    known = {0: up0, len(P) - 1: up1}
    for i, q in enumerate(body):
        if q[1] is not None:
            known[spans[i][1]] = q[1]
    for i in range(1, len(P) - 1):
        for tree in trees:
            loc, nrm, _, dist = tree.find_nearest(Vector(P[i]), .012)
            if loc is not None:
                nrm = np.array(nrm)
                known[i] = nrm if float((P[i] - np.array(loc)) @ nrm) >= 0 else -nrm
    idx = sorted(known)
    Tc = _unit(np.gradient(P, axis=0))
    Nc = np.stack([np.interp(np.arange(len(P)), idx, [known[i][c] for i in idx]) for c in range(3)], 1)
    for _ in range(8):                                               # webbing is stiff across: its face turns slowly
        Nc[1:-1] = (Nc[:-2] + 2 * Nc[1:-1] + Nc[2:]) / 4
    Nc = _unit(Nc - Tc * np.sum(Nc * Tc, 1, keepdims=True))
    if twist:
        ang = 2 * math.pi * twist * np.linspace(0, 1, len(P))[:, None]
        Nc = Nc * np.cos(ang) + np.cross(Tc, Nc) * np.sin(ang)

    def hang(p, dr, side):
        """The tail beyond a buckle: it droops, and lies on the strap itself, on the things under it, on the floor."""
        pts = [p]
        g = _GRAVITY - side * float(_GRAVITY @ side)                 # webbing bends across its width, not along it
        gap = th * 1.15 + .0002
        lie = keep in ('tape', 'tie')                                # held to its own strap, the tail lies flat along it
        for _ in range(int(tail / .003)):
            i = int(np.argmin(np.linalg.norm(P - pts[-1], axis=1)))
            on_run = lie and float(np.linalg.norm(pts[-1] - P[i])) < w * .6 and 0 < i < len(P) - 1
            if on_run:
                dr = _unit(dr + Tc[i] * (.6 * math.copysign(1.0, float(dr @ Tc[i]))))
            else:
                dr = _unit(dr + g * .09)                             # webbing is limp: a free tail turns down within a hand's width
            nxt = pts[-1] + dr * .003
            i = int(np.argmin(np.linalg.norm(P - nxt, axis=1)))      # its own run under it
            v = nxt - P[i]
            h = float(v @ Nc[i])
            if on_run:
                nxt = nxt + Nc[i] * (math.copysign(gap, h if abs(h) > 1e-5 else 1.0) - h)
            elif abs(h) < gap and np.linalg.norm(v - Nc[i] * h) < w / 2:
                nxt = nxt + Nc[i] * (math.copysign(gap, h) - h)
            for tree in trees:
                loc, nrm, _, dist = tree.find_nearest(Vector(nxt), .01)
                if loc is not None and float((nxt - np.array(loc)) @ np.array(nrm)) < th / 2 + .0003:
                    nxt = np.array(loc) + np.array(nrm) * (th / 2 + .0003)
            if floor is not None and nxt[2] < floor + th / 2:
                nxt[2] = floor + th / 2
            nxt = nxt - side * float((nxt - p) @ side)               # pushed up, never aside
            dr = _unit(nxt - pts[-1])
            pts.append(nxt)
        return np.asarray(pts[1:], float).reshape(-1, 3)
    held0 = held1 = 1e9                                              # how much of each end piece is held by its hardware
    if tail0 is not None:
        held0 = float(_lengths(p0)[-1]) if len(p0) > 1 else 0.0
        p0 = np.concatenate([p0, hang(p0[-1], tail0, np.cross(out0, up0))])
    if tail1 is not None:
        held1 = float(_lengths(p1)[-1]) if len(p1) > 1 else 0.0
        p1 = np.concatenate([p1, hang(p1[-1], tail1, np.cross(out1, up1))])
    q0 = _resample(p0[::-1], step=.0012)[:-1] if len(p0) > 1 else p0[:0]
    q1 = _resample(p1, step=.0012)[1:] if len(p1) > 1 else p1[:0]
    C = np.concatenate([q0, P, q1])
    n0, n1 = len(q0), len(q0) + len(P)
    held = np.concatenate([(_lengths(q0)[-1] - _lengths(q0) <= held0 + .004) if len(q0) > 1 else np.ones(len(q0), bool), pin,
                           (_lengths(q1) <= held1 + .004) if len(q1) > 1 else np.ones(len(q1), bool)])
    T = _unit(np.gradient(C, axis=0))
    N = np.zeros_like(C)
    N[:n0] = np.cross(np.cross(out0, up0), T[:n0])
    N[n1:] = np.cross(np.cross(-out1, up1), T[n1:])
    N[n0:n1] = Nc
    N = _unit(N - T * np.sum(N * T, 1, keepdims=True))
    e_, eb = min(.0006, th * .4), .00018
    sec = np.array([(-th / 2, -w / 2 + e_), (0, -w / 2), (th / 2, -w / 2 + e_), (th / 2 + eb, -w / 2 + 2.5 * e_), (th / 2, -w / 2 + 4.5 * e_),
                    (th / 2, w / 2 - 4.5 * e_), (th / 2 + eb, w / 2 - 2.5 * e_), (th / 2, w / 2 - e_), (0, w / 2), (-th / 2, w / 2 - e_)])
    b.sweep(C, sec, wm, frames=(T, N, np.cross(T, N)), v_m=np.concatenate([sec[:, 1], sec[:1, 1]]))
    for qt, at_end in ((q0, False), (q1, True)):                     # a tail taped or tied to its own strap
        if keep not in ('tape', 'tie') or len(qt) < 12 or (tail1 if at_end else tail0) is None:
            continue
        j = int(len(qt) * (.78 if at_end else .22))
        p = qt[j]
        tq = _unit(qt[min(j + 1, len(qt) - 1)] - qt[max(j - 1, 0)])
        i = int(np.argmin(np.linalg.norm(P - p, axis=1)))
        v = P[i] - p
        v = v - tq * float(v @ tq)
        nq = _unit(v) if np.linalg.norm(v) > 1e-5 else Nc[i]
        both = np.linalg.norm(v) < .006                              # round the tail and the run under it, or the tail alone
        c = p + v / 2 if both else p
        hh = (np.linalg.norm(v) / 2 if both else 0.0) + th / 2 + .0003
        sd = np.cross(tq, nq)
        hw = w / 2 + .0008
        loop = np.array([c + sd * (hw * a_) + nq * (hh * b_) for a_, b_ in ((1, -.6), (1, .6), (.96, 1), (-.96, 1), (-1, .6), (-1, -.6), (-.96, -1), (.96, -1))])
        loop = _resample(np.concatenate([loop, loop[:1]]), 49)[:-1]
        if float(np.cross(loop[1] - loop[0], loop[2] - loop[1]) @ tq) < 0:
            loop = loop[::-1]
        if keep == 'tape':
            _band(b, loop, tq, .019, .00016, ('tape_pvc', keep_color), wave=.00012, seed=seed + j)
            _band(b, loop + tq * .006, tq, .019, .00016, ('tape_pvc', keep_color), lift=.00017, wave=.00012, seed=seed + j + 1)
        else:
            _tie_into(b, loop, tq, .0048, .0012, .006, seed + j, ('nylon', keep_color), head_at=.2)
    n_st = 0
    for Eb, out, up in sewn:                                         # the box and the cross
        side = np.cross(up, out)
        y = w / 2 - .005
        cor = {k: Eb + out * s_ + side * y_ + up * (th + .00015) for k, (s_, y_) in enumerate(((.016, -y), (.046, -y), (.046, y), (.016, y)))}
        for a_, c_ in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (3, 1)):
            n_st += _stitch_row(b, np.array([cor[a_], cor[c_]]), up, tm, .0032)
    ob = _obj(name, b.mesh(_name('strap', name, seed) + '_%d' % len(bpy.data.meshes)), collection)
    ob['fit_path'], ob['fit_length'] = json.dumps(np.round(C[::4], 5).tolist()), float(_lengths(C)[-1])
    ob['fit_pins'], ob['fit_section'], ob['fit_d'], ob['fit_rmin'] = json.dumps(held[::4].astype(int).tolist()), 'strap', th, .004
    _say('strap', name=name, length=ob['fit_length'], stitches=n_st, tris=ob['fit_tris'])
    return ob


def seam(points, normal=(0, 0, 1), on=None, rows=1, gap=.006, stitch=.0035, color='natural', piping=None, piping_color='black', closed=False,
         name='seam', collection=None):
    """A sewn seam: real stitches along a line on a surface, in one or two rows, with piping if asked.

    points   the line, world metres;  normal: of the surface there (one vector, or one per point)
    on       instead of normals: the object the seam is on. The points are then moved onto its skin
    rows     1 or 2 rows of stitches `gap` apart;  stitch: length of one stitch (3 to 4.5 mm on upholstery)
    piping   diameter of a cord sewn in along the seam (0.004 to 0.006), or None;  closed: the line is a loop
    A metre of single row costs about 4,600 triangles."""
    P = np.asarray(points, float)
    if closed:
        P = np.concatenate([P, P[:1]])
    P = _resample(P, step=stitch / 2)
    if on is not None:
        tree = _bvh([on])[0]
        hits = [tree.find_nearest(Vector(p)) for p in P]
        P = np.array([np.array(h[0]) for h in hits])
        N = np.array([np.array(h[1]) for h in hits])
    else:
        N = np.broadcast_to(_unit(np.asarray(normal, float)), P.shape) if np.ndim(normal) == 1 else _resample(np.asarray(normal, float), len(P))
    T = _unit(np.gradient(P, axis=0))
    side = _unit(np.cross(T, N))
    b = _B()
    n = 0
    for r in range(rows):
        off = (r - (rows - 1) / 2) * gap
        n += _stitch_row(b, P + side * off + N * .0002, N, ('thread', color), stitch)
    if piping:
        a = np.arange(8) * (2 * math.pi / 8)
        b.sweep(P + N * (piping * .4) + side * (gap * rows / 2 + piping * .5), np.stack([np.cos(a), np.sin(a)], 1) * (piping / 2), ('vinyl', piping_color),
                normal=N[0], uv=False)
    ob = _obj(name, b.mesh(_name('seam', name, len(P)) + '_%d' % len(bpy.data.meshes)), collection)
    _say('seam', name=name, stitches=n, tris=ob['fit_tris'])
    return ob


def _zip_into(b, points, normal, width, slider, color, teeth):
    """The tapes, teeth and slider of a zip, as part of a larger mesh. Returns the number of teeth."""
    P = _resample(np.asarray(points, float), step=.0024)
    N = np.broadcast_to(_unit(np.asarray(normal, float)), P.shape)
    T = _unit(np.gradient(P, axis=0))
    side = _unit(np.cross(T, N))
    tw = width / 2
    for sg in (-1, 1):                                               # the tapes
        sec = np.array([(.0001, sg * .0012), (.0007, sg * .0012), (.0007, sg * tw), (.0001, sg * tw)])
        b.sweep(P, sec[::sg], ('fabric', color), frames=(T, N, np.cross(T, N)), uv=False)
    m = len(P)
    sg = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)[:, None]         # the teeth
    c = P + N * .0016 + side * sg * .0005
    hx, hy, hz = T * .0008, side * .0019, N * .0009
    cor = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    V = np.stack([c + hx * i + hy * j + hz * k for i, j, k in cor], 1)
    base = np.arange(m)[:, None] * 8
    quads = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    b.add(V.reshape(-1, 3), (base[:, :, None] + quads[None]).reshape(-1, 4), teeth, flip=True)   # (T, side, N) is a left hand
    i = int(np.clip(slider, 0, 1) * (m - 1))
    Ms = _mat4(np.stack([T[i], np.cross(N[i], T[i]), N[i]], 1), P[i] + N[i] * .0007)
    _slab(b, _rounded_rect(.011, .009, .002, 2), 0, .0048, teeth, .0006, Ms)
    _slab(b, _rounded_rect(.004, .004, .001, 2) + np.array([-.003, 0]), .0048, .0068, teeth, .0004, Ms)
    pull = np.array([(-.004, -.0032), (-.024, -.0032), (-.027, 0), (-.024, .0032), (-.004, .0032), (-.001, 0)])
    _plate_into(b, pull, [(-.0045, 0, .0016)], .0011, teeth, Ms @ Matrix.Translation((0, 0, .0062)), .0002, (), 8)
    return m


def zipper(points, normal=(0, 0, 1), width=.028, slider=.85, color='black', teeth='brass', name='zip', collection=None):
    """A closed zip along a line on a surface: two tapes, the row of teeth (each one a tooth, alternating from
    the two sides), the slider with its pull. slider: where the slider is, as a share of the length; teeth: a
    material kind ('brass', 'alu', 'nylon'). About 1,200 triangles per 100 mm."""
    b = _B()
    m = _zip_into(b, points, normal, width, slider, color, teeth)
    ob = _obj(name, b.mesh(_name('zip', name, m) + '_%d' % len(bpy.data.meshes)), collection)
    _say('zipper', name=name, teeth=m, tris=ob['fit_tris'])
    return ob


def hook_loop(size=(.05, .025), color='black', sewn=True, stitch='black', at=None, normal=None, turn=0.0, name=None, collection=None):
    """A patch of hook-and-loop tape, sewn on round its edge: (width, height) in metres, lying on its XY plane."""
    def make():
        b = _B()
        o = _rounded_rect(size[0], size[1], .0015, 2)
        _slab(b, o, 0, .0017, ('hook_loop', color), .0004)
        if sewn:
            q = _rounded_rect(size[0] - .005, size[1] - .005, .0006, 1)
            P = np.column_stack([np.concatenate([q, q[:1]]), np.full(len(q) + 1, .0017)])
            _stitch_row(b, P, (0, 0, 1), ('thread', stitch), .003)
        return b
    return _obj(name or 'hook_loop', _shared('hookloop', (tuple(size), repr(color), sewn, stitch), make), collection, at, normal, turn)


def pad(size=(.3, .2), thick=.03, crown=.006, radius=.03, skin='vinyl', color='black', piping=False, seam_color=None, at=None, normal=None,
        turn=0.0, name=None, collection=None):
    """A moulded or upholstered pad: foam under a skin, with rounded edges and a little crown, lying on its XY
    plane (a knee pad, a head rest, a seat squab, a crash pad on a panel).

    size      (width, height) in metres;  thick: at the edge;  crown: how much higher the middle is
    radius    of the corners seen from above;  skin: 'vinyl' (leather grain), 'fabric', 'foam' (bare), 'rubber'
    piping    a piped edge round the top;  seam_color: a row of stitches round the top, inside the edge
    About 600 triangles, 5,900 with piping and a sewn seam."""
    w, h = size

    def make():
        b = _B()
        e = min(.35 * thick, .012)                                   # the roll of the edge
        k = 6
        rings = []
        for s_ in (.12, .38, .62, .80, .92, 1.0):
            o = _rounded_rect(w - 2 * e, h - 2 * e, max(radius - e, .002), k) * s_
            rings.append(np.column_stack([o, np.full(len(o), thick + crown * (1 - s_ * s_))]))
        for ph in (30, 60, 90):
            q = e * (1 - math.sin(math.radians(ph)))
            o = _rounded_rect(w - 2 * q, h - 2 * q, max(radius - q, .002), k)
            rings.append(np.column_stack([o, np.full(len(o), thick - e * (1 - math.cos(math.radians(ph))))]))
        o = _rounded_rect(w, h, radius, k)
        rings += [np.column_stack([o, np.full(len(o), .004)]), np.column_stack([o * .985, np.zeros(len(o))])]
        b.stack(rings, (skin, color))
        top = _rounded_rect(w - 2 * e, h - 2 * e, max(radius - e, .002), 8)
        top = np.column_stack([np.concatenate([top, top[:1]]), np.full(len(top) + 1, thick)])
        if piping:
            a = np.arange(8) * (2 * math.pi / 8)
            b.sweep(_resample(top[:-1], step=.006) + np.array([0, 0, .001]), np.stack([np.cos(a), np.sin(a)], 1) * .0022, (skin, color), normal=(0, 0, 1),
                    closed=True, uv=False)
        if seam_color:
            s_ = 1 - .012 / min(w - 2 * e, h - 2 * e)                # the row lies a little way up the crown
            inner = _rounded_rect(w - 2 * e, h - 2 * e, max(radius - e, .002), 8) * s_
            _stitch_row(b, np.column_stack([np.concatenate([inner, inner[:1]]), np.full(len(inner) + 1, thick + crown * (1 - s_ * s_) + .0003)]),
                        (0, 0, 1), ('thread', seam_color), .004)
        return b
    key = (w, h, thick, crown, radius, skin, repr(color), piping, seam_color)
    return _obj(name or 'pad', _shared('pad', key, make), collection, at, normal, turn)


def _heights(objs, M, xs, ys, top=1.0):
    """How high the given objects stand above the XY plane of M at the points of a grid (0 where there is none)."""
    Mn = np.array(M)
    R, o = Mn[:3, :3], Mn[:3, 3]
    H = np.zeros((len(xs), len(ys)))
    dn = Vector(-R[:, 2])
    for tree in _bvh(objs):
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                hit = tree.ray_cast(Vector(o + R[:, 0] * x + R[:, 1] * y + R[:, 2] * top), dn, top + .002)
                if hit[0] is not None:
                    H[i, j] = max(H[i, j], top - hit[3])
    return H


def _taut(H, iters=300, hold=None):
    """A membrane pulled tight over the heights H and held down round its edge (or where `hold` is true)."""
    Z = H.copy()
    edge = np.zeros(H.shape, bool)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    if hold is not None:
        edge = hold
    for _ in range(iters):
        A = Z.copy()
        A[1:-1, 1:-1] = (Z[:-2, 1:-1] + Z[2:, 1:-1] + Z[1:-1, :-2] + Z[1:-1, 2:]) / 4
        A[0, :], A[-1, :], A[:, 0], A[:, -1] = A[1, :], A[-2, :], A[:, 1], A[:, -2]
        Z = np.where(edge, H, np.maximum(A, H))
    return Z


def net(size=(.4, .3), over=(), at=(0, 0, 0), normal=(0, 0, 1), turn=0.0, mesh=.03, cord=.0025, border=.005, color='black', solid=False,
        hooks=True, name='net', collection=None):
    """An elastic net pulled over things, or a cloth pocket with things in it.

    size     (width, height) of the net on the surface it is hooked to;  at, normal, turn: where that is
    over     the objects under it: the net is pulled tight over them (it bulges where they are)
    mesh     size of the net's squares;  cord: thickness of its cords;  border: of the elastic round it
    solid    True makes a pocket of cloth instead: stitched down on three sides, elastic along the fourth (+Y)
    hooks    the four hooks at the corners of a net
    About 16,000 triangles for 0.4 x 0.3 m of net, 5,000 for a pocket."""
    W, Hh = size
    M = _mat4(_basis(normal), at) @ Matrix.Rotation(math.radians(turn), 4, 'Z')
    res = min(mesh / 4, .006)
    xs, ys = np.linspace(-W / 2, W / 2, int(W / res) + 1), np.linspace(-Hh / 2, Hh / 2, int(Hh / res) + 1)
    H = _heights(over, M, xs, ys) if over else np.zeros((len(xs), len(ys)))
    Hp = np.pad(H, 1)                                                # a thing reaches one cell further than the rays say
    H = np.max([Hp[i:i + H.shape[0], j:j + H.shape[1]] for i in range(3) for j in range(3)], axis=0)
    hold = None
    if solid:                                                        # the top edge of a pocket is free: elastic, not sewn
        hold = np.zeros(H.shape, bool)
        hold[0, :] = hold[-1, :] = hold[:, 0] = True
        H2 = H.copy()
        H2[hold] = 0
        Z = _taut(H2, 500, hold)
    else:
        Z = _taut(np.where(H > 0, H + cord, 0.0), 500)
    b = _B()
    mt = ('elastic', color)

    def lift(x, y):
        i = np.clip((x + W / 2) / W * (len(xs) - 1), 0, len(xs) - 1.001)
        j = np.clip((y + Hh / 2) / Hh * (len(ys) - 1), 0, len(ys) - 1.001)
        i0, j0 = i.astype(int), j.astype(int)
        fi, fj = i - i0, j - j0
        return Z[i0, j0] * (1 - fi) * (1 - fj) + Z[i0 + 1, j0] * fi * (1 - fj) + Z[i0, j0 + 1] * (1 - fi) * fj + Z[i0 + 1, j0 + 1] * fi * fj
    if solid:
        X, Y = np.meshgrid(xs, ys, indexing='ij')
        top = np.stack([X, Y, Z + .0012], 2)
        b.grid(_tf(M, top.reshape(-1, 3)).reshape(top.shape), ('fabric', color))
        b.grid(_tf(M, (top - np.array([0, 0, .001])).reshape(-1, 3)).reshape(top.shape), ('fabric', color), flip=True)
        a = np.arange(6) * (2 * math.pi / 6)
        hem = np.stack([xs, np.full(len(xs), Hh / 2), Z[:, -1] + .002], 1)
        b.sweep(_tf(M, hem), np.stack([np.cos(a), np.sin(a)], 1) * .003, mt, uv=False)
        Mn = np.array(M)
        for line in (np.stack([xs, np.full(len(xs), -Hh / 2 + .004), np.full(len(xs), .0014)], 1),
                     np.stack([np.full(len(ys), -W / 2 + .004), ys, np.full(len(ys), .0014)], 1),
                     np.stack([np.full(len(ys), W / 2 - .004), ys, np.full(len(ys), .0014)], 1)):
            _stitch_row(b, _tf(M, line), Mn[:3, 2], ('thread', color), .0035)
    else:
        a = np.arange(5) * (2 * math.pi / 5)
        sec = np.stack([np.cos(a), np.sin(a)], 1) * (cord / 2)
        step = mesh * math.sqrt(2)
        Mn = np.array(M)
        for sgn in (1, -1):
            for c0 in np.arange(-(W + Hh) / 2 + step / 2, (W + Hh) / 2, step):
                x0, x1 = max(-W / 2, sgn * (c0 - Hh / 2) if sgn > 0 else -Hh / 2 - c0), min(W / 2, sgn * (c0 + Hh / 2) if sgn > 0 else Hh / 2 - c0)
                if x1 - x0 < res:
                    continue
                x = np.linspace(x0, x1, max(2, int((x1 - x0) * 1.414 / res) + 1))
                y = np.clip(c0 - x if sgn > 0 else c0 + x, -Hh / 2, Hh / 2)
                b.sweep(_tf(M, np.stack([x, y, lift(x, y) + cord / 2 + (.0 if sgn > 0 else cord * .6)], 1)), sec, mt, normal=Mn[:3, 2], uv=False, caps=False)
        o = _rounded_rect(W, Hh, .012, 4)
        o = _resample(np.concatenate([o, o[:1]]), step=.008)[:-1]
        a = np.arange(6) * (2 * math.pi / 6)
        b.sweep(_tf(M, np.column_stack([o, np.full(len(o), border / 2)])), np.stack([np.cos(a), np.sin(a)], 1) * (border / 2), mt, normal=Mn[:3, 2],
                closed=True, uv=False)
        if hooks:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    dx, dy = sx * .7071, sy * .7071
                    c = np.array([sx * (W / 2 - .0035), sy * (Hh / 2 - .0035), 0])
                    path = np.array([c + (0, 0, border * 1.15), c + (dx * .006, dy * .006, border * 1.25), c + (dx * .012, dy * .012, border * .8),
                                     c + (dx * .013, dy * .013, .0012), c + (dx * .022, dy * .022, .0012)])
                    b.sweep(_tf(M, _resample(_fillet_path(path, .003, 20), step=.0015)), np.stack([np.cos(a), np.sin(a)], 1) * .00125, 'zinc', uv=False)
    ob = _obj(name, b.mesh(_name('net', name, len(xs)) + '_%d' % len(bpy.data.meshes)), collection)
    _say('net', name=name, solid=solid, bulge=float(Z.max()), tris=ob['fit_tris'])
    return ob


def cover(over, margin=.06, floor=None, drop=1.6, folds=.5, thick=.002, color='grey', cell=.008, seed=0, name='cover', collection=None):
    """A cloth cover thrown over things: it lies on their tops, falls from their edges no steeper than `drop`
    (rise over run), spreads `margin` round them on the floor, and gathers in folds where it falls.

    over     the objects under it;  floor: the height it ends on (default: their lowest point)
    folds    0 (a tight fitted cover) .. 1 (loose cloth);  color: of the cloth;  cell: size of the mesh's squares
    This is a shaped surface, quick and still. For cloth that is dropped and comes to rest by simulation use
    `sim.drape` of the kit. Both skins cost about 4 triangles per cell, or 63,000 for a cover 1 m square at 8 mm."""
    bpy.context.view_layer.update()
    lo = np.array([np.inf] * 3)
    hi = -lo
    for o in over:
        bb = np.array([o.matrix_world @ Vector(c) for c in o.bound_box])
        lo, hi = np.minimum(lo, bb.min(0)), np.maximum(hi, bb.max(0))
    z0 = lo[2] if floor is None else floor
    reach = margin + (hi[2] - z0) / drop
    xs = np.arange(lo[0] - reach, hi[0] + reach + cell, cell)
    ys = np.arange(lo[1] - reach, hi[1] + reach + cell, cell)
    top = hi[2] - z0 + .05
    H = _heights(over, Matrix.Translation((0, 0, z0)), xs, ys, top)
    Z = np.where(H > 0, H + thick, 0.0)
    for _ in range(2):                                               # nowhere steeper than the cloth falls
        for i in range(1, len(xs)):
            Z[i] = np.maximum(Z[i], Z[i - 1] - drop * cell)
        for i in range(len(xs) - 2, -1, -1):
            Z[i] = np.maximum(Z[i], Z[i + 1] - drop * cell)
        for j in range(1, len(ys)):
            Z[:, j] = np.maximum(Z[:, j], Z[:, j - 1] - drop * cell)
        for j in range(len(ys) - 2, -1, -1):
            Z[:, j] = np.maximum(Z[:, j], Z[:, j + 1] - drop * cell)
    for _ in range(3):
        A = Z.copy()
        A[1:-1, 1:-1] = (Z[:-2, 1:-1] + Z[2:, 1:-1] + Z[1:-1, :-2] + Z[1:-1, 2:] + 2 * Z[1:-1, 1:-1]) / 6
        Z = np.maximum(A, np.where(H > 0, H + thick, 0.0))
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    gx, gy = np.gradient(Z, cell)
    slope = np.hypot(gx, gy)
    fall = np.clip(slope / drop, 0, 1)
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    rnd = np.random.default_rng(seed)
    ph = rnd.uniform(0, 6.28, 4)
    ang = np.arctan2(Y - cy, X - cx)
    rad = np.hypot(X - cx, Y - cy)
    wave = np.cos(ang * 9 + ph[0] + 2.0 * np.sin(ang * 3 + ph[1])) * .6 + np.cos(ang * 17 + ph[2] + rad * 9) * .4
    amp = folds * .018 * fall
    dn = np.stack([-gx, -gy], 2) / np.maximum(slope, 1e-6)[:, :, None]
    out = amp * (.5 + .5 * wave)                                     # folds stand out from what is under the cloth, never into it
    Pg = np.stack([X + dn[:, :, 0] * out, Y + dn[:, :, 1] * out, z0 + np.maximum(Z, thick) + folds * .003 * (.5 + .5 * wave) * (1 - fall) * (Z > thick * 1.5)], 2)
    keep = Z > 1e-6
    keep = keep | np.roll(keep, 1, 0) | np.roll(keep, -1, 0) | np.roll(keep, 1, 1) | np.roll(keep, -1, 1)
    Pg[:, :, 2] = np.where(keep, Pg[:, :, 2], z0 + thick)
    b = _B()
    b.grid(Pg, ('fabric', color))
    b.grid(Pg - np.array([0, 0, thick * .8]), ('fabric', color), flip=True)
    ob = _obj(name, b.mesh(_name('cover', name, seed) + '_%d' % len(bpy.data.meshes)), collection)
    _say('cover', name=name, size='%.2f x %.2f' % (xs[-1] - xs[0], ys[-1] - ys[0]), height=float(Z.max()), tris=ob['fit_tris'])
    return ob


# ------------------------------------------------------------------ small bought things
# ------------------------------------------------------------------ printed things
_MARK = {'label': (.084, .044), 'sticker': (.06, .04), 'wrap': (.12, .09), 'marker': (.026, None), 'legend': (None, None)}
_NO_TYPE = [False]


def _panels():
    """The module of this folder that sets type (fitout.panels). parts works without it: then a mark is blank."""
    try:
        from . import panels as pn
        return pn
    except Exception:
        return None


def mark(kind, text, at=(0, 0, 0), normal=(0, 0, 1), turn=0.0, around=None, axis=(0, 1, 0), size=None, color=None, ink=None, header=None,
         cap_mm=None, along=None, seed=0, name=None, collection=None, **opts):
    """Real words on a part: a woven label on a strap, a warning sticker, a marker sleeve on a cable, the paper
    label of a bottle. The type is set by the panels module of this folder (its faces, its rule for sharpness);
    where that module is missing the mark is made blank, and that is said once.

    kind     'label' (a woven or printed label, 84 x 44 mm), 'sticker' (a vinyl sticker; header='CAUTION' puts a
             coloured band across its top), 'wrap' (a paper label wound round a cylinder: give around=), 'marker'
             (a printed sleeve round a cable: give around=, the text runs along the cable), 'legend' (silk-screened
             words straight on a surface: cap_mm is their height)
    text     a string or a list of lines
    at, normal, turn   flat marks: where, and out of which surface.  Wound marks: `at` is a point on the cylinder's
             centre line, `axis` its direction, `around` its diameter, and `normal` the side the mark's middle faces
    size     (width, height) in metres;  color: of its ground;  ink: of the type;  cap_mm: height of a capital
    Further words go to panels.sticker() or panels.label() (code='bar', symbol='voltage', wear=.3 ...).
    Returns the object: a picture on a patch of a few triangles. Parent it to what it sits on."""
    if kind not in _MARK:
        raise ValueError('mark kind must be one of %s, not %r' % (', '.join(_MARK), kind))
    lines = [ln for t_ in ([text] if isinstance(text, str) else list(text)) for ln in str(t_).split('\n')]
    seed = abs(int(seed))
    n = _unit(normal)
    W, H = size if size is not None else _MARK[kind]
    if kind == 'marker':
        if around is None:
            raise ValueError("mark('marker') needs around=: the diameter of the cable")
        H = H or math.pi * (around + .0008)
        along = True if along is None else along
    pn = _panels()
    R = np.array(_mat4(_basis(n)) @ Matrix.Rotation(math.radians(turn), 4, 'Z'))[:3, :3]
    place = dict(collection=_coll(collection)) if around is not None else dict(at=tuple(float(x) for x in at), normal=tuple(n), up=tuple(R[:, 1]),
                                                                              collection=_coll(collection))
    flat = None
    if pn is not None:
        try:
            if kind == 'legend':
                flat = pn.label('\n'.join(lines), cap_mm=cap_mm or 2.5, kind='silk', ink=ink, seed=seed, name=name, **dict(place, **opts))
            else:
                grounds = {'label': (.80, .60, .04), 'sticker': (.86, .86, .83), 'wrap': (.84, .83, .78), 'marker': (.85, .85, .82)}
                kw = dict(size_mm=(W * 1000, H * 1000), header=header, ground=_rgb(color) if color is not None else grounds[kind],
                          ink=_rgb(ink) if ink is not None else (.02, .02, .02), seed=seed, name=name)
                if kind != 'sticker':
                    kw.update(clear_mm=.3, lift_mm=.05, wear=.12)    # sewn or glued flat: no clear rim, no corner come up
                if cap_mm:
                    kw['cap_mm'] = cap_mm
                kw.update(opts)
                flat = pn.sticker(lines, **dict(kw, **place))
        except Exception as e:                                       # a font that is not there, a word the face cannot set
            _warn('FITOUT WARNING  mark %r could not be set in type (%s: %s): it is left blank' % (' / '.join(lines)[:40], type(e).__name__, e))
    if flat is None:
        if pn is None and not _NO_TYPE[0]:
            _warn('FITOUT mark: no panels module beside parts.py, so marks are blank')
            _NO_TYPE[0] = True
        W, H = W or .03, H or .008
        b = _B()
        b.grid(np.array([[(-W / 2, -H / 2, 0), (-W / 2, H / 2, 0)], [(W / 2, -H / 2, 0), (W / 2, H / 2, 0)]]), 'label')
        flat = _obj(name or 'mark', b.mesh(_name('mark', kind, W, H)), collection, None if around is not None else at,
                    None if around is not None else n, 0.0 if around is not None else turn)
        if around is None:
            flat.location = Vector(flat.location) + Vector(n) * .0002
    if around is None:
        flat['fit_tris'] = sum(len(p.vertices) - 2 for p in flat.data.polygons)
        return flat
    # ---- wound round a cylinder: the same picture on a bent patch
    me0 = flat.data
    V = np.array([v.co[:] for v in me0.vertices])
    UV = np.zeros((len(V), 2))
    if me0.uv_layers.active is not None:
        for lp in me0.loops:
            UV[lp.vertex_index] = me0.uv_layers.active.data[lp.index].uv[:]
    A_ = np.linalg.lstsq(np.c_[V[:, :2], np.ones(len(V))], UV, rcond=None)[0]
    x0, x1, y0, y1 = V[:, 0].min(), V[:, 0].max(), V[:, 1].min(), V[:, 1].max()
    r = around / 2 + .0003
    a = _unit(axis)
    nn = _unit(n - a * float(n @ a))
    c = np.asarray(at, float)
    arc = (y1 - y0) if along else (x1 - x0)
    k = max(4, int(math.ceil(arc / (r * math.radians(9))))) + 1
    xs, ys = (np.linspace(x0, x1, 2), np.linspace(y0, y1, k)) if along else (np.linspace(x0, x1, k), np.linspace(y0, y1, 2))
    verts, uvs = [], []
    for x in xs:
        for y in ys:
            if along:
                p = c + a * x + r * (math.sin(y / r) * np.cross(nn, a) + math.cos(y / r) * nn)
            else:
                p = c + a * y + r * (math.sin(x / r) * np.cross(a, nn) + math.cos(x / r) * nn)
            verts.append(p)
            uvs.append(np.array([x, y, 1.0]) @ A_)
    ny = len(ys)
    faces = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(len(xs) - 1) for j in range(ny - 1)]
    p0, p1, p3 = verts[faces[0][0]], verts[faces[0][1]], verts[faces[0][3]]
    if float(np.cross(p1 - p0, p3 - p0) @ (p0 - c - a * float((p0 - c) @ a))) < 0:
        faces = [f[::-1] for f in faces]
    me = bpy.data.meshes.new((name or 'mark') + '_wound')
    me.from_pydata([tuple(p) for p in verts], [], faces)
    uvl = me.uv_layers.new(name='UVMap')
    for lp in me.loops:
        uvl.data[lp.index].uv = tuple(uvs[lp.vertex_index])
    for m_ in me0.materials:
        me.materials.append(m_)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    ob = bpy.data.objects.new(_nm(name or 'mark_' + kind), me)
    _coll(collection).objects.link(ob)
    ob['fit_tris'] = 2 * len(faces)
    bpy.data.objects.remove(flat)
    if me0.users == 0:
        bpy.data.meshes.remove(me0)
    return ob


# ------------------------------------------------------------------ stock: small bought things
_AX_Y = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))      # turns a lathe's axis from Z to Y
_AX_X = Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))      # ... and from Z to X
_SCANS = {'extinguisher': 'korean_fire_extinguisher_01', 'first_aid': 'medical_box', 'torch': 'vintage_flashlight', 'tape_roll': 'medical_tape',
          'bottle': 'plastic_thermos'}


def _T(x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z))


def _screw_into(b, size, M, head='pan', drive='cross', mat='zinc', n=10, turn=0.0):
    b.join(_fastener(_dims(size), head, drive, 0, 0, n, mat), M @ Matrix.Rotation(turn, 4, 'Z'))


def _wire_into(b, pts, r, mat, n=8, fillet=None, closed=False):
    """A round wire or thin tube through the points (corners rounded to `fillet`)."""
    P = np.asarray(pts, float) if fillet is None else _fillet_path(pts, fillet, 15)
    a = np.arange(n) * (2 * math.pi / n)
    b.sweep(P, np.stack([np.cos(a), np.sin(a)], 1) * r, mat, uv=False, closed=closed)


def _strip_into(b, path, w, t, mat, across=(0, 1, 0), c=.0002, closed=False):
    """A flat strip, w wide and t thick, along a path; its width lies along `across`."""
    P = np.asarray(path, float)
    T = _unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else _unit(np.gradient(P, axis=0))
    Bn = np.broadcast_to(_unit(np.asarray(across, float)), P.shape)
    sec = [(-t / 2, -w / 2 + c), (-t / 2 + c, -w / 2), (t / 2 - c, -w / 2), (t / 2, -w / 2 + c), (t / 2, w / 2 - c), (t / 2 - c, w / 2),
           (-t / 2 + c, w / 2), (-t / 2, w / 2 - c)]
    b.sweep(P, sec, mat, frames=(T, _unit(np.cross(Bn, T)), Bn), uv=False, closed=closed)


def _hoop(c, r, axis_y=True, n=40):
    """Points of a circle of radius r about c: in the XZ plane (round a thing that stands along Y) or the YZ plane."""
    a = np.arange(n) * (2 * math.pi / n)
    z = np.zeros(n)
    return np.asarray(c, float) + (np.stack([r * np.cos(a), z, r * np.sin(a)], 1) if axis_y else np.stack([z, r * np.cos(a), r * np.sin(a)], 1))


def _st_handle(b, o, mt, col):
    L, h, d = o.get('length', .12), o.get('height', .04), o.get('d', .010)
    mt = mt or 'stainless'
    _wire_into(b, [(-L / 2, 0, .002), (-L / 2, 0, h), (L / 2, 0, h), (L / 2, 0, .002)], d / 2, mt, 12, fillet=min(.014, h * .45))
    for sx in (-1, 1):
        _lathe(b, _T(sx * L / 2), [(.0045, d * .62), (.003, d * 1.1), (.0003, d * 1.15), (0, d * 1.1)], mt, 16)


def _st_latch(b, o, mt, col):
    mt = mt or 'stainless'
    _plate_into(b, _rounded_rect(.044, .026, .003, 2) + np.array([.016, 0]), (), .0012, mt, _T(z=.0006), .0002)
    _plate_into(b, _rounded_rect(.024, .026, .003, 2) + np.array([-.037, 0]), (), .0012, mt, _T(z=.0006), .0002)
    for x, tw in ((.001, .4), (.031, 1.3), (-.041, 2.1)):
        _screw_into(b, 'M4', _T(x, 0, .0012), 'pan', 'cross', 'zinc', 10, tw)
    _strip_into(b, _resample(_fillet_path([(.011, 0, .0048), (.047, 0, .0048), (.058, 0, .0095)], .005, 15), step=.002), .016, .0012, mt)   # the lever
    _lathe(b, _T(.011, 0, .0048) @ _AX_Y, [(.0105, .0016), (-.0105, .0016)], mt, 8)                                                         # its pivot
    _wire_into(b, [(.022, -.0095, .0058), (-.0215, -.0095, .0058), (-.0215, .0095, .0058), (.022, .0095, .0058)], .0011, mt, 6, fillet=.003)  # the bail
    _slab(b, _rect(-.0268, -.0236, .0075), .0010, .0080, mt, .0004)                                                                         # the hook it pulls on


def _st_hinge(b, o, mt, col):
    L, wl, t, rk = o.get('length', .05), o.get('leaf', .022), .0018, .0034
    mt = mt or 'stainless'
    ys = (-L * .32, 0, L * .32) if L > .045 else (-L * .27, L * .27)
    for sx in (-1, 1):
        _plate_into(b, _rounded_rect(wl, L, .002, 2) + np.array([sx * (wl / 2 + rk * .5), 0]), (), t, mt, _T(z=t / 2), .0002)
        for k, y in enumerate(ys):
            _screw_into(b, 'M4', _T(sx * (wl * .55 + rk * .5), y, t), 'csk', 'cross', 'zinc', 12, k + sx)
    k = 5
    ln = L / k
    for i in range(k):                                               # the knuckles, in turn of the one leaf and the other
        _lathe(b, _T(0, -L / 2 + (i + .5) * ln, rk) @ _AX_Y, [(ln / 2 - .0002, rk * .82), (ln / 2 - .0007, rk), (-ln / 2 + .0007, rk), (-ln / 2 + .0002, rk * .82)],
               mt, 14)
    _lathe(b, _T(0, 0, rk) @ _AX_Y, [(L / 2 + .0012, .0012), (L / 2 + .0008, .0019), (-L / 2 - .0008, .0019), (-L / 2 - .0012, .0012)], mt, 8)   # the pin


def _st_gas_strut(b, o, mt, col):
    L, d, rod = o.get('length', .30), o.get('d', .018), o.get('rod', .008)
    z0, z1 = .017, .017 + (L - .034) * .58
    for z, sg in ((0.0, 1.0), (L, -1.0)):                           # a ball socket at each end, on its stud
        _lathe(b, _T(z=z) @ _AX_X, [(.0065, .0055), (.0055, .0075), (-.0055, .0075), (-.0065, .0055)], ('nylon', 'black'), 12)
        _lathe(b, _T(z=z) @ _AX_X, [(.012, .0028), (.0115, .004), (.0066, .004)], 'zinc', 8, end='open')
        st = sorted([(z + sg * .005, .0042), (z + sg * .017, .0042)], reverse=True)
        _lathe(b, Matrix.Identity(4), st, ('nylon', 'black'), 10)
    _lathe(b, Matrix.Identity(4), [(z1, rod / 2 + .001), (z1 - .0015, d / 2 - .001), (z1 - .004, d / 2), (z0 + .003, d / 2), (z0, d / 2 - .0025)],
           mt or ('paint', col or 'black'), 20)
    _lathe(b, Matrix.Identity(4), [(L - .0165, rod / 2), (z1 - .0005, rod / 2)], 'chrome', 12, start='open', end='open')
    _lathe(b, Matrix.Identity(4), [(z0 + .05, d / 2 + .0002), (z0 + .02, d / 2 + .0002)], 'label', 20, start='open', end='open')


def _st_grommet(b, o, mt, col):
    _grommet_into(b, Matrix.Identity(4), o.get('d', .02) / 2)


def _st_blanking_plug(b, o, mt, col):
    R = o.get('d', .025) / 2 * 1.22
    _lathe(b, Matrix.Identity(4), [(.0004 + .0028 * math.cos(a), R * math.sin(a)) for a in np.linspace(.12, math.pi / 2, 6)] + [(0, R * .97)],
           mt or ('plastic', col or 'black'), 32)


def _st_bulkhead_fitting(b, o, mt, col):
    d = o.get('d', .014)
    mt = mt or ('anodised', col or 'blue')
    hw, hn = .0015, .0015 + .55 * d
    H = hn + 1.5 * d
    prof = [(H, .33 * d), (H - .25 * d, .47 * d)]
    z = H - .25 * d - .0005
    while z > hn + .0012:                                            # the thread
        prof += [(z, d / 2), (z - .0005, d / 2 - .0005)]
        z -= .001
    prof += [(hn + .0006, d / 2 - .0005), (hn + .0005, ('hex', 1.45 * d)), (hn, ('hex', 1.5 * d)), (hw + .0005, ('hex', 1.5 * d)), (hw, ('hex', 1.45 * d))]
    _lathe(b, Matrix.Identity(4), prof, mt, 24, end='open')
    _lathe(b, Matrix.Identity(4), [(hw, 1.05 * d), (hw - .0003, 1.1 * d), (.0003, 1.1 * d), (0, 1.05 * d)], 'alu', 40)    # (a washer's rim shows 24 sides)
    _lathe(b, Matrix.Identity(4), [(H + .00005, .25 * d)], 'shadow', 24, end='open')            # the bore


def _st_breather_filter(b, o, mt, col):
    I, n = Matrix.Identity(4), 48
    _lathe(b, I, [(.026, .011), (.024, .0145), (.002, .0145), (0, .0135)], 'rubber', 20)
    _lathe(b, I, [(.015, .0149), (.0145, .0155), (.0065, .0155), (.006, .0149)], 'stainless', 20, start='open', end='open')
    _slab(b, _rect(-.005, .005, .004) + np.array([0, .0175]), .0065, .0145, 'stainless', .0005)
    _lathe(b, I, [(.0285, .020), (.028, .0265), (.0245, .0265), (.024, .020)], 'chrome', 24)
    pleat = 1 + .09 * (np.arange(n) % 2)
    b.stack([_ring(r * pleat, z, n) for z, r in ((.0745, .0195), (.0285, .0245))], mt or ('fabric', col or 'red'), start='open', end='open')
    _lathe(b, I, [(.079, .008), (.0785, .0215), (.0745, .022), (.074, .019)], 'chrome', 24)


def _st_catch_bottle(b, o, mt, col):
    d, h = o.get('d', .07), o.get('height', .15)
    r = d / 2
    zc = r + .0035
    M = _T(0, -h / 2, zc) @ _AX_Y
    _lathe(b, M, [(h + .008, .0125), (h, .0125), (h - .012, r * .8), (h - .022, r), (.004, r), (0, r - .004)], mt or 'clear', 28, start='open')
    _lathe(b, M, [(h * o.get('fill', .35), r - .0015), (.0045, r - .0015), (.002, r - .005)], 'liquid', 28)
    _lathe(b, M, [(h + .020, .013), (h + .0195, .0155), (h + .006, .0155), (h + .0055, .0135)], ('plastic', col or 'black'), 20, end='open')
    for sx in (-1, 1):                                               # two barbs for the hoses
        _lathe(b, _T(sx * .006) @ M, [(h + .036, .0022), (h + .035, .003), (h + .031, .0024), (h + .030, .003), (h + .026, .0024), (h + .0195, .0024)],
               'brass', 10, end='open')
    _plate_into(b, _rounded_rect(.03, h + .06, .003, 2), (), .0015, 'stainless', _T(z=.00075), .0002)
    for sy in (-1, 1):
        _screw_into(b, 'M5', _T(0, sy * (h / 2 + .019), .0015), 'pan', 'cross', 'zinc', 10, sy)
    _slab(b, _rect(-.02, .02, .002) + np.array([0, -h / 2 - .0025]), .0, r * 1.3, 'stainless', .0004)
    _strip_into(b, _hoop((0, h * .12, zc), r + .0006), .012, .0006, 'stainless', closed=True)
    _slab(b, _rect(-.007, .007, .0045) + np.array([0, h * .12]), zc + r, zc + r + .0065, 'stainless', .0006)


def _st_extinguisher(b, o, mt, col):
    r, hb = o.get('d', .11) / 2, o.get('height', .30)
    zc, H = r + .006, hb + .09
    y0 = -H / 2
    M = _T(0, y0, zc) @ _AX_Y
    dome = [(hb + .032 * math.sin(a), r * math.cos(a)) for a in np.radians((72, 54, 36, 18, 0))]
    zt = dome[0][0]
    _lathe(b, M, dome + [(.012, r), (.004, r - .003), (0, r - .012)], mt or ('paint', col or 'red'), 32, start='open')
    _lathe(b, M, [(zt + .030, .009), (zt + .028, .011), (zt + .012, .011), (zt + .010, .017), (zt - .002, .0175)], 'brass', 16, end='open')
    yv = y0 + zt
    blk = ('paint', 'black')
    _strip_into(b, _resample(_fillet_path([(-.004, yv + .026, zc), (.03, yv + .031, zc), (.09, yv + .043, zc)], .02, 15), step=.004), .018, .002, blk, (0, 0, 1))
    _strip_into(b, _resample(_fillet_path([(-.004, yv + .015, zc), (.03, yv + .013, zc), (.085, yv + .004, zc)], .02, 15), step=.004), .018, .002, blk, (0, 0, 1))
    _lathe(b, _T(0, yv + .019, zc + .0105), [(.007, .0085), (.0064, .0098), (0, .0098)], 'chrome', 16, end='open')        # the gauge
    _lathe(b, _T(0, yv + .019, zc + .0105), [(.0071, .0083)], 'label', 16, end='open')
    _wire_into(b, [(-.010, yv + .019, zc), (-.045, yv + .019, zc), (-.066, yv - .03, zc), (-.066, yv - .13, zc)], .0065, 'rubber', 10, fillet=.022)
    _lathe(b, _T(-.066, yv - .13, zc) @ _AX_Y, [(.012, .0075), (.010, .009), (-.035, .012), (-.037, .010)], ('plastic', 'black'), 12)
    a = np.linspace(-1.05, 1.05, 22)                                 # the label: paper, with blocks of print
    ink = ('paint', 'black')
    for (ya, yb), (a0, a1), lm, lift in () if o.get('typed') else (((.10, .23), (0, 22), 'label', .0004), ((.202, .222), (2, 20), ('paint', 'blue'), .0007),
                                         ((.190, .194), (2, 17), ink, .0007), ((.182, .186), (2, 19), ink, .0007), ((.174, .178), (2, 13), ink, .0007),
                                         ((.166, .170), (2, 18), ink, .0007), ((.158, .162), (2, 15), ink, .0007), ((.150, .154), (2, 9), ink, .0007),
                                         ((.112, .138), (2, 6), ink, .0007), ((.112, .138), (8, 12), ('paint', 'red'), .0007),
                                         ((.112, .138), (14, 18), ink, .0007)):
        aa = a[a0:a1 + 1]
        P = np.stack([np.stack([(r + lift) * np.sin(aa), np.full(len(aa), y0 + y), zc + (r + lift) * np.cos(aa)], 1) for y in (ya * hb / .30, yb * hb / .30)], 1)
        b.grid(P, lm)
    _plate_into(b, _rounded_rect(.035, H + .05, .003, 2) + np.array([0, .012]), (), .002, blk, _T(z=.001), .0003)        # the bracket
    _bolt_into(b, 'M6', _T(0, H / 2 + .024, .002), 'hex', 'zinc', 12, .4)
    _slab(b, _rect(-.03, .03, .002) + np.array([0, y0 - .003]), 0, r * 1.25, blk, .0004)
    _strip_into(b, _hoop((0, y0 + hb * .55, zc), r + .0008), .02, .0008, 'stainless', closed=True)
    _slab(b, _rect(-.011, .011, .008) + np.array([0, y0 + hb * .55]), zc + r, zc + r + .005, 'stainless', .0006)
    _strip_into(b, [(-.008, y0 + hb * .55, zc + r + .0065), (.026, y0 + hb * .55, zc + r + .0075), (.034, y0 + hb * .55, zc + r + .012)], .012, .0012, 'stainless')


def _st_fire_bottle(b, o, mt, col):
    """A plumbed fire bottle lying in two cradles under steel bands: the cylinder, a valve head with gauge, two outlets
    for the pipes and the actuator a pull cable goes to."""
    r, hb = o.get('d', .125) / 2, o.get('height', .34)
    zc = r + .014
    y0 = -hb / 2
    M = _T(0, y0, zc) @ _AX_Y
    dome = [(hb + .036 * math.sin(a), r * math.cos(a)) for a in np.radians((75, 57, 38, 19, 0))]
    zt = dome[0][0]
    _lathe(b, M, dome + [(.014, r), (.005, r - .004), (0, r - .016)], mt or ('paint', col or 'red'), 36, start='open')
    _lathe(b, M, [(zt + .046, .011), (zt + .044, .0135), (zt + .020, .0135), (zt + .018, ('hex', .034)), (zt + .004, ('hex', .034)), (zt + .002, .0125),
                  (zt - .002, .0125)], 'brass', 18, end='open')
    yv = y0 + zt
    for sx in (-1, 1):                                               # the two outlets, each a nut on a nipple
        _lathe(b, _T(sx * .012, yv + .031, zc) @ (_AX_X if sx > 0 else _AX_X.inverted()),
               [(.022, .0038), (.021, .005), (.014, .005), (.013, ('hex', .0125)), (.006, ('hex', .0125)), (.005, .005), (0, .005)], 'brass', 12)
    _lathe(b, _T(0, yv + .011, zc + .016), [(.008, .0105), (.0072, .0122), (0, .0122)], 'chrome', 20, end='open')          # the gauge
    _lathe(b, _T(0, yv + .011, zc + .016), [(.0082, .0102)], 'label', 20, end='open')
    _slab(b, _rounded_rect(.034, .030, .003, 2) + np.array([0, yv + .060]), zc - .014, zc + .014, ('plastic', 'black'), .0012)     # the actuator
    _lathe(b, _T(0, yv + .075, zc) @ _AX_Y, [(.012, .004), (.010, .006), (0, .006)], 'zinc', 12, end='open')
    for fy in (.24, .76):                                            # cradles, bands and their screws
        y = y0 + hb * fy
        n = 26
        a = np.radians(np.linspace(205, 335, n))
        arc = np.stack([(r + .0008) * np.cos(a), zc + (r + .0008) * np.sin(a)], 1)
        prof = np.concatenate([[(-r * .82, 0.0)], [(r * .82, 0.0)], arc[::-1]])
        Mc = _T(0, y, 0) @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        _plate_into(b, prof, (), .022, ('plastic', 'black'), Mc, .0006)
        _strip_into(b, _hoop((0, y, zc), r + .0012), .016, .0008, 'stainless', closed=True)
        _slab(b, _rect(-.010, .010, .008) + np.array([0, y]), zc + r + .001, zc + r + .008, 'stainless', .0006)
        _lathe(b, _T(.006, y, zc + r + .0045) @ _AX_X, [(.016, ('hex', .007)), (.010, ('hex', .007)), (.0095, .0025), (-.014, .0025)], 'zinc', 12)
    _plate_into(b, _rounded_rect(r * 1.9, hb * .78, .004, 2), (), .003, ('paint', 'black'), _T(z=.0015), .0004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            _bolt_into(b, 'M6', _T(sx * (r * .95 - .012), sy * (hb * .39 - .012), .003), 'hex', 'zinc', 12, .3 * sx)
    a = np.linspace(-1.0, 1.0, 22)                                   # the label: paper, with blocks of print (see mark())
    ink = ('paint', 'black')
    for (ya, yb), (a0, a1), lm, lift in () if o.get('typed') else (((.30, .72), (0, 21), 'label', .0004), ((.64, .70), (1, 20), ('paint', 'red'), .0007),
                                         ((.60, .612), (2, 18), ink, .0007), ((.575, .587), (2, 15), ink, .0007), ((.55, .562), (2, 19), ink, .0007),
                                         ((.525, .537), (2, 12), ink, .0007), ((.34, .44), (2, 8), ink, .0007), ((.34, .44), (11, 19), ink, .0007)):
        aa = a[a0:a1 + 1]
        P = np.stack([np.stack([(r + lift) * np.sin(aa), np.full(len(aa), y0 + y * hb), zc + (r + lift) * np.cos(aa)], 1) for y in (ya, yb)], 1)
        b.grid(P, lm)


def _st_pull_handle(b, o, mt, col):
    """A T-handle on a cable, in its threaded bush through a panel."""
    I = Matrix.Identity(4)
    _lathe(b, I, [(.012, .0035), (.0115, .0048), (.006, .0048), (.0055, ('hex', .014)), (.0008, ('hex', .014)), (0, .0065)], 'zinc', 12, start='open')
    _lathe(b, I, [(.040, .0022), (.012, .0022)], 'stainless', 10, start='open', end='open')
    hc = mt or ('plastic', col or 'red')
    _lathe(b, _T(z=.040), [(.012, .0052), (.0105, .0062), (.001, .0062), (0, .0048)], hc, 14)
    _lathe(b, _T(0, -.032, .0465) @ _AX_Y, [(.064, .0048), (.0625, .0062), (.0015, .0062), (0, .0048)], hc, 14)


def _st_nozzle(b, o, mt, col):
    """A discharge nozzle: a nut on a panel, a short body, a spreader cone."""
    I = Matrix.Identity(4)
    _lathe(b, I, [(.0055, ('hex', .019)), (.001, ('hex', .019)), (0, .0085)], 'zinc', 12, start='open')
    _lathe(b, I, [(.034, .0105), (.0335, .0115), (.026, .0115), (.022, .0058), (.0055, .0058)], mt or 'alu', 20, start='open', end='open')
    _lathe(b, I, [(.034, .0102), (.028, .0030), (.020, .0030)], ('paint', 'black'), 20, start='open')


def _st_relay(b, o, mt, col):
    """A plug-in relay in its socket, a fixing tab at its back."""
    s_ = o.get('size', .028)
    _slab(b, _rounded_rect(s_ + .004, s_ + .004, .002, 2), 0, .010, ('plastic', (.012, .012, .012)), .0006)                   # the socket
    _slab(b, _rounded_rect(s_, s_, .0025, 2), .0105, .0105 + s_ * .92, mt or ('plastic', col or 'black'), .0012)
    _slab(b, _rounded_rect(s_ * .7, s_ * .5, .001, 2) + np.array([0, -s_ * .08]), .0105 + s_ * .92, .0105 + s_ * .92 + .00012, 'label', .00004)
    _plate_into(b, _rounded_rect(.012, .016, .003, 2) + np.array([0, s_ / 2 + .008]), [(0, s_ / 2 + .010, .0026)], .0015, 'zinc', _T(z=.00075), .0003)
    for dx in (-.008, 0, .008):                                      # the wires leave the socket below
        _lathe(b, _T(dx, -s_ / 2 - .002, .005) @ _AX_Y.inverted(), [(.012, .0012), (0, .0012)], ('pvc', ('red', 'black', 'yellow')[int(dx > 0) + int(dx >= 0)]), 6,
               start='fan', end='open')


def _st_fuse_block(b, o, mt, col):
    """A block of blade fuses: a base with a rib between each way, the coloured fuses standing in it, two studs."""
    n = int(o.get('ways', 8))
    pitch = .0105
    W = n * pitch + .022
    _slab(b, _rounded_rect(W, .046, .003, 2), 0, .012, mt or ('plastic', (.014, .014, .014)), .0008)
    cols = ('tan', 'red', 'blue', 'yellow', 'green', 'orange', 'red', 'blue', 'natural', 'yellow')
    for i in range(n):
        x = (i - (n - 1) / 2) * pitch
        c = ('plastic', cols[(i * 3 + n) % len(cols)])
        _slab(b, _rounded_rect(.0052, .0192, .0008, 2) + np.array([x, 0]), .012, .0185, c, .0005)
        for sy in (-1, 1):
            _slab(b, _rounded_rect(.0016, .0026, .0003, 1) + np.array([x, sy * .0062]), .0185, .01865, 'zinc', .00005)
        _slab(b, _rounded_rect(.0012, .040, .0003, 1) + np.array([x + pitch / 2, 0]), .012, .0150, mt or ('plastic', (.014, .014, .014)), .0003) if i < n - 1 else None
    for sx in (-1, 1):
        _bolt_into(b, 'M5', _T(sx * (W / 2 - .0065), 0, .012), 'hex', 'brass', 12, .4 * sx)
    _slab(b, _rounded_rect(n * pitch - .004, .0052, .0005, 1) + np.array([0, -.0185]), .012, .01212, 'label', .00004)


_PRINTED = {
    'extinguisher': lambda o: (o.get('d', .11) / 2, o.get('height', .30) * .40, o.get('d', .11) / 2 + .006,
                               -(o.get('height', .30) + .09) / 2 + o.get('height', .30) * .55,
                               ['2 KG  ABC POWDER', 'PULL PIN', 'AIM AT BASE OF FIRE', 'SQUEEZE AND SWEEP', 'CHECK GAUGE MONTHLY'], 'FIRE EXTINGUISHER'),
    'fire_bottle': lambda o: (o.get('d', .125) / 2, o.get('height', .34) * .40, o.get('d', .125) / 2 + .014, o.get('height', .34) * .01,
                              ['4.0 L  AFFF FOAM', 'PLUMBED SYSTEM  2 OUTLETS', 'ARM BEFORE EACH RUN', 'SERVICE DUE 11 / 2028', 'DO NOT DROP'], 'FIRE SYSTEM'),
}


def _st_first_aid(b, o, mt, col):
    (w, h), th = o.get('size', (.20, .14)), o.get('thick', .055)
    skin = mt or ('fabric', col or 'red')
    rings, k, e = [], 5, .012
    for s_ in (.15, .5, .8, 1.0):
        q = _rounded_rect(w - 2 * e, h - 2 * e, .012, k) * s_
        rings.append(np.column_stack([q, np.full(len(q), th + .004 * (1 - s_ * s_))]))
    for ph in (30, 60, 90):
        q = e * (1 - math.sin(math.radians(ph)))
        rings.append(np.column_stack([_rounded_rect(w - 2 * q, h - 2 * q, .012 + e - q, k), np.full(4 * (k + 1), th - e * (1 - math.cos(math.radians(ph))))]))
    q = _rounded_rect(w, h, .012 + e, k)
    rings += [np.column_stack([q, np.full(len(q), .008)]), np.column_stack([q * .97, np.zeros(len(q))])]
    b.stack(rings, skin)
    zt = th + .004 * .75
    _zip_into(b, [(-w / 2 + .02, h * .28, zt - .0006), (w / 2 - .02, h * .28, zt - .0006)], (0, 0, 1), .02, .8, 'black', 'nylon')
    A, c = .028, .009                                                # the cross: one piece (two bars would share a face)
    cross = np.array([(c, -A), (c, -c), (A, -c), (A, c), (c, c), (c, A), (-c, A), (-c, c), (-A, c), (-A, -c), (-c, -c), (-c, -A)])
    _plate_into(b, cross, (), .001, ('paint', 'white'), _T(0, -h * .1, th + .0039), .0002)
    _strip_into(b, _resample(_fillet_path([(-.035, h / 2 - .004, th * .5), (-.035, h / 2 + .022, th * .5), (.035, h / 2 + .022, th * .5), (.035, h / 2 - .004, th * .5)],
                                          .012, 15), step=.003), .022, .0016, ('webbing', 'black'), (0, 0, 1))
    q = _rounded_rect(w - 2 * e - .006, h - 2 * e - .006, .010, 6)
    _stitch_row(b, np.column_stack([np.concatenate([q, q[:1]]), np.full(len(q) + 1, th + .0006)]), (0, 0, 1), ('thread', 'natural'), .0035)


def _st_torch(b, o, mt, col):
    r = o.get('d', .028) / 2
    zc = r + .00135                                                  # where a tool clip holds a tube of this size
    M = _T(z=zc) @ _AX_X
    body = mt or ('anodised', col or 'black')
    _lathe(b, M, [(.095, 1.30 * r), (.0935, 1.43 * r), (.071, 1.43 * r), (.058, r), (-.018, r), (-.019, ('knurl', r * 1.02)), (-.054, ('knurl', r * 1.02)),
                  (-.055, r), (-.070, r), (-.073, r * .86)], body, 24, start='open')
    _lathe(b, M, [(.076, .004), (.0925, 1.26 * r)], 'chrome', 24, start='open', end='open')         # the reflector, seen through the glass
    _lathe(b, M, [(.0795, .004), (.076, .004)], ('paint', 'white'), 8, end='open')
    _lathe(b, M, [(.0938, 1.29 * r), (.0926, 1.29 * r)], 'glass', 24)
    _slab(b, _rounded_rect(.012, .007, .002, 2) + np.array([.03, 0]), zc + r - .0006, zc + r + .0018, 'rubber', .0006)


def _st_bottle(b, o, mt, col):
    r, h = o.get('d', .073) / 2, o.get('height', .19)
    zc = r + .0065
    M = _T(0, -h / 2, zc) @ _AX_Y
    _lathe(b, M, [(h + .012, .018), (h, .018), (h - .02, r * .9), (h - .035, r), (.006, r), (0, r - .006)], mt or ('plastic', col or 'white'), 28, start='open')
    _lathe(b, M, [(h + .034, .009), (h + .033, .011), (h + .024, .011), (h + .022, .0215), (h + .008, .0215), (h + .0075, .019)], ('plastic', 'black'), 20,
           end='open')
    yb = -h / 2 - .003
    for sx in (-1, 1):                                               # the cage: two wires down the back, under and up the front; a hoop
        _wire_into(b, [(sx * .014, .05, .003), (sx * .014, yb, .003), (sx * .014, yb, 2 * zc - .004), (sx * .014, yb + .045, 2 * zc + .001)], .0025, 'alu', 8,
                   fillet=.008)
    _wire_into(b, _hoop((0, .02, zc), r + .0032), .0025, 'alu', 8, closed=True)
    for y in (.035, -.045):
        _plate_into(b, _rounded_rect(.04, .014, .003, 2) + np.array([0, y]), (), .002, 'alu', _T(z=.0045), .0003)
        _bolt_into(b, 'M5', _T(0, y, .0055), 'button', 'stainless', 12, y * 40)


def _st_ballast(b, o, mt, col):
    (L, W), t = o.get('size', (.20, .10)), o.get('thick', .025)
    _slab(b, _rounded_rect(L, W, .006, 3), 0, t, mt or 'lead', .002)
    for sx in (-1, 1):
        _bolt_into(b, o.get('fastener', 'M10'), _T(sx * L * .32, 0, t), 'hex', 'zinc', 12, sx * .7)


def _st_horn(b, o, mt, col):
    rb, zc = .03, .05
    zt = zc - .0024
    M = _T(z=zc) @ _AX_X
    _lathe(b, M, [(-.085 + .042 * math.sin(a), rb * math.cos(a)) for a in np.radians((80, 60, 40, 20, 0, -20, -40, -60, -80))], ('rubber', col), 20)
    brass = mt or 'brass'
    _lathe(b, M, [(-.036, .0075), (-.038, .0105), (-.046, .0105), (-.048, .0085)], brass, 16, start='open', end='open')
    xs = np.linspace(.115, -.040, 14)
    outer = [(x, .007 + .040 * ((x + .040) / .155) ** 2.6) for x in xs]
    inner = [(x, rr - .0009) for x, rr in outer[::-1]]
    _lathe(b, M, [(.117, outer[0][1] + .0012)] + outer + inner + [(.117, outer[0][1] - .0002)], brass, 28, closed=True)
    _lathe(b, M, [(-.020, .0055)], 'shadow', 12, end='open')                                            # the dark down the throat
    _slab(b, _rect(-.019, -.001, .019), 0, zc - .003, ('paint', 'black'), .0008)                        # the block it stands on
    _strip_into(b, np.concatenate([[(-.01, -.018, zt), (-.01, -.0095, zt)], _hoop((-.01, 0, zc), .0087, False, 24)[:13][::-1],
                                   [(-.01, .0095, zt), (-.01, .018, zt)]]), .012, .0012, 'stainless', (1, 0, 0))
    for sy in (-1, 1):
        _screw_into(b, 'M4', _T(-.01, sy * .0142, zt + .0006), 'pan', 'cross', 'zinc', 10, sy * .6)


def _st_tape_roll(b, o, mt, col):
    ro, ri, w = o.get('d', .10) / 2, o.get('core', .076) / 2, o.get('width', .048)
    c = .0006
    tape = mt or ('tape_cloth', col or 'silver')
    _lathe(b, Matrix.Identity(4), [(w, ri + .0016), (w, ro - c), (w - c, ro), (c, ro), (0, ro - c), (0, ri + .0016)], tape, 40, start='open', end='open')
    _lathe(b, Matrix.Identity(4), [(w + .0003, ri), (w + .0003, ri + .0017), (0, ri + .0017), (0, ri)], ('paint', 'tan'), 40, closed=True)   # the core
    _slab(b, np.array([(ro - .0002, -.012), (ro + .0004, -.012), (ro + .0004, .016), (ro - .0002, .016)]), c, w - c, tape, .0001)     # the loose end


def _st_knob(b, o, mt, col):
    d = o.get('d', .022)
    r, I = d / 2, Matrix.Identity(4)
    body = mt or ('plastic', col or 'black')
    zt = .6 * d + .003
    _lathe(b, I, [(.0032, r * 1.18), (.0026, r * 1.25), (.0004, r * 1.25), (0, r * 1.2)], body, 24, start='open')        # the skirt
    _lathe(b, I, [(zt, r * .80), (zt - .0008, ('knurl', r * .93)), (.0032, ('knurl', r))], body, 24, end='open')
    _slab(b, np.array([(r * .15, -.0005), (r * .78, -.0005), (r * .78, .0005), (r * .15, .0005)]), zt - .0002, zt + .0003, ('paint', 'white'), .0001)


def _st_toggle(b, o, mt, col):
    I = Matrix.Identity(4)
    _lathe(b, I, [(.0022, ('hex', .0135)), (.0018, ('hex', .014)), (.0003, ('hex', .014)), (0, ('hex', .0135))], 'zinc', 12, start='open')
    _lathe(b, I, [(.0065, .0042), (.006, .0055), (.0022, .0055)], 'zinc', 12, end='open')
    M = _T(z=.005) @ Matrix.Rotation(math.radians(o.get('angle', 22)), 4, 'Y')
    _lathe(b, M, [(.017, .0012), (.0165, .0021), (.004, .0015), (0, .0015)], mt or 'chrome', 10, end='open')


def _st_meter(b, o, mt, col):
    w, h = o.get('size', (.06, .052))
    body = mt or ('plastic', col or 'black')
    win = _rounded_rect(w - .012, h - .020, .002, 2) + np.array([0, .004])
    _plate_into(b, _rounded_rect(w, h, .004, 3), [win], .008, body, _T(z=.004), .0006)
    _slab(b, _rounded_rect(w - .010, h - .018, .002, 2) + np.array([0, .004]), .0005, .0030, 'label', .0002)             # the dial
    c, R = np.array([0, -h * .30 + .004]), h * .52

    def stroke(a, r0, r1, hw, z0, z1, mat):
        u, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        _slab(b, np.array([c + u * r0 - n * hw, c + u * r1 - n * hw, c + u * r1 + n * hw, c + u * r0 + n * hw]), z0, z1, mat, .00005)
    for k, a in enumerate(np.radians(np.linspace(50, 130, 9))):
        stroke(a, R - (.0045 if k % 4 == 0 else .0025), R, .0003, .0029, .0032, ('paint', 'black'))
    stroke(math.radians(o.get('reading', 105)), .002, R - .003, .00025, .0036, .0040, ('paint', 'red'))
    _slab(b, c[None] + _rounded_rect(.006, .006, .0029, 3), .0030, .0044, ('plastic', 'black'), .0003)
    _slab(b, (win - win.mean(0)) * .995 + win.mean(0), .0060, .0070, 'glass', .0002)
    for sx in (-1, 1):
        _screw_into(b, 'M3', _T(sx * (w / 2 - .006), -h / 2 + .006, .008), 'pan', 'slot', 'black_oxide', 10, sx * .8)


_STOCK = {'knob': _st_knob, 'toggle': _st_toggle, 'meter': _st_meter, 'handle': _st_handle, 'latch': _st_latch, 'hinge': _st_hinge, 'gas_strut': _st_gas_strut, 'grommet': _st_grommet,
          'blanking_plug': _st_blanking_plug, 'bulkhead_fitting': _st_bulkhead_fitting, 'breather_filter': _st_breather_filter,
          'catch_bottle': _st_catch_bottle, 'extinguisher': _st_extinguisher, 'first_aid': _st_first_aid, 'torch': _st_torch, 'bottle': _st_bottle,
          'ballast': _st_ballast, 'horn': _st_horn, 'tape_roll': _st_tape_roll, 'fire_bottle': _st_fire_bottle, 'pull_handle': _st_pull_handle,
          'nozzle': _st_nozzle, 'relay': _st_relay, 'fuse_block': _st_fuse_block}


def stock(kind, at=None, normal=None, turn=0.0, to=None, color=None, material=None, scan=False, name=None, collection=None, **opts):
    """One of the small things that are bought, not made, and bolted into a working place. Each lies on its own
    XY plane with +Z out of the surface it is fixed to; on a wall its +Y is up (see `normal`, `turn`).

    'handle'            a grab handle: bent bar on two feet (length, height, d)
    'latch'             an over-centre draw latch with its keeper, three screws
    'hinge'             a butt hinge laid open: two leaves, knuckles, pin, countersunk screws (length, leaf)
    'gas_strut'         a gas strut along +Z from `at`: give `to` (the other ball stud) or length; (d, rod)
    'grommet'           a rubber grommet in a hole of diameter d
    'blanking_plug'     a domed plug in a hole of diameter d
    'bulkhead_fitting'  a threaded union through a panel, hex and washer (d: the thread)
    'breather_filter'   a pleated cone filter on a rubber neck with its clamp
    'catch_bottle'      a clear bottle with liquid, cap with two hose barbs, in a strap bracket (d, height, fill)
    'extinguisher'      a fire extinguisher in its bracket: valve, levers, gauge, hose, label (d, height)
    'fire_bottle'       a plumbed fire bottle lying in two cradles under steel bands: valve head, gauge, two
                        outlets for pipe(), an actuator for a pull cable (d, height: the cylinder's length)
    'pull_handle'       a T-handle on its cable in a bush through a panel;  'nozzle': a discharge nozzle on a panel
    'relay'             a plug-in relay in its socket (size);  'fuse_block': a block of blade fuses (ways)
    'first_aid'         a soft pouch: zip, cross, carry loop (size, thick)
    'torch'             a torch held in two spring clips (d)
    'bottle'            a drinks bottle in a wire cage (d, height)
    'ballast'           a block of lead bolted down (size, thick, fastener; material='steel' for steel)
    'horn'              a bulb horn: rubber bulb, brass trumpet, saddle strap
    'tape_roll'         a roll of cloth tape lying flat (d, core, width)
    'knob', 'toggle', 'meter'   what a front panel carries: a knurled knob with its pointer (d), a toggle switch
                        (angle), a moving-coil meter with scale, needle and glass (size, reading)
    color, material     of its main part (a name of COLORS, a kind of material())
    scan=True           the library's scanned thing instead, where the library has one (extinguisher, first_aid,
                        torch, bottle, tape_roll) and the kit's `assets.model` is there: it stands on its own
                        base, Z up, without the bracket; otherwise the built one comes
    Returns the object (clips that hold it are its children). 200 to 5,800 triangles."""
    if kind not in _STOCK:
        raise ValueError('stock kind must be one of %s, not %r' % (', '.join(sorted(_STOCK)), kind))
    if scan and kind in _SCANS:
        got = _scan(kind, collection)
        if got is not None:
            return _place(got, at, normal, turn)
    if kind == 'gas_strut' and to is not None:
        d = np.asarray(to, float) - np.asarray(at, float)
        opts['length'], normal = round(float(np.linalg.norm(d)), 4), _unit(d)

    typed = kind in _PRINTED and _panels() is not None                # real type instead of blocks of print
    if typed:
        opts['typed'] = True

    def make():
        b = _B()
        _STOCK[kind](b, opts, material, color)
        return b
    ob = _obj(name or kind, _shared('stock', (kind, repr(color), repr(material), repr(sorted(opts.items()))), make), collection)
    if typed:
        r_, hb_, zc_, fy, lines, head = _PRINTED[kind](opts)
        k = mark('wrap', lines, at=(0, fy, zc_), axis=(0, 1, 0), normal=(0, 0, 1), around=2 * r_, size=(min(2.0 * r_, .16), hb_), header=head,
                 code='bar', seed=len(bpy.data.objects), name=(name or kind) + '_label', collection=collection)
        k.parent = ob
    if kind == 'torch':                                              # the clips that hold it are parts of their own
        for x in (-.040, .032):
            k = clip('tool', opts.get('d', .028), collection=collection)
            k.parent, k.location = ob, (x, 0, 0)
    return _place(ob, at, normal, turn)


def _scan(kind, collection):
    """The library's scan for a kind of stock, as one object (its things parented to the first), or None."""
    try:
        import assets
    except ModuleNotFoundError as e:
        if e.name != 'assets':
            raise
        assets = None
    if getattr(assets, 'model', None) is None:
        _say('stock', scan='none for %s (assets.model unavailable)' % kind)
        return None
    obs = assets.model(_SCANS[kind], collection=collection)
    for o in obs[1:]:
        _child(o, obs[0])
    obs[0]['fit_scan'] = _SCANS[kind]
    return obs[0]


# ------------------------------------------------------------------ END OF PART 6
