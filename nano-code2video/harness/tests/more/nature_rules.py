# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where nature stands (kit/flora/scatter.py), without Blender: the rules, the spacing, the zones, the culling.

A forest must be the same forest in every session and on every node, two builders must get the two halves of
one whole, and what is dropped for a camera's path must be what the path cannot see. On plain numpy:

- the same layer gives the same points in two processes with different hash seeds, to the last bit;
- a layer grown in two zones that touch (boxes, and stretches of a course), by two builders in either order,
  is exactly the layer grown at once: nothing twice, nothing missing, the spacing kept across the border; and
  the same for a layer whose rule refers to another layer (gathers at it, keeps away from it);
- nothing stands inside an exclusion or its margin, nor nearer to a thing than `away` allows;
- no two things of a layer with a spacing stand nearer than the mean of their spacings;
- the density asked for is the density got, a band of a course holds what it should, clearings take the share asked;
- on a ground with a ridge, culling to a path drops nothing that is within its full reach and in sight: every
  thing called hidden is checked against the ground itself, ray by ray, and every thing called beyond is beyond;
- a plan written to json and read back gives the same forest."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
from flora import scatter  # noqa: E402


class Line:
    """A stand-in course: a centre line that swings, over a ground of its own; the calls of a course that scatter uses."""
    kinds = ['path', 'land']

    def __init__(self, length=300.0):
        x = np.linspace(0.0, length, int(length * 4) + 1)
        self.p = np.stack([x, 25.0 * np.sin(x / 55.0)], 1)
        self.s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(self.p, axis=0), axis=1))])
        self.length = float(self.s[-1])

    def at(self, s):
        s = np.atleast_1d(np.asarray(s, np.float64))
        xy = np.stack([np.interp(s, self.s, self.p[:, 0]), np.interp(s, self.s, self.p[:, 1])], 1)
        return np.column_stack([xy, self.height(xy)]), None, None

    def locate(self, xy):
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        s, d = np.zeros(len(xy)), np.zeros(len(xy))
        for a in range(0, len(xy), 20000):
            q = xy[a:a + 20000]
            i = np.argmin(((q[:, None, :] - self.p[None, ::4, :]) ** 2).sum(2), 1) * 4
            best = np.full(len(q), np.inf)
            for off in range(-5, 5):
                j = np.clip(i + off, 0, len(self.p) - 2)
                ab = self.p[j + 1] - self.p[j]
                t = np.clip(((q - self.p[j]) * ab).sum(1) / (ab * ab).sum(1), 0.0, 1.0)
                dist = np.linalg.norm(q - self.p[j] - ab * t[:, None], axis=1)
                m = dist < best
                best[m] = dist[m]
                s[a:a + 20000][m] = (self.s[j] + t * (self.s[j + 1] - self.s[j]))[m]
                d[a:a + 20000][m] = (dist * np.sign(ab[:, 0] * (q[:, 1] - self.p[j][:, 1]) - ab[:, 1] * (q[:, 0] - self.p[j][:, 0])))[m]
        return s, d

    def height(self, xy):
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        return 2.0 * np.sin(xy[:, 0] / 31.0) + 1.5 * np.cos(xy[:, 1] / 17.0)

    def kind(self, xy):
        return (np.abs(self.locate(xy)[1]) > 2.5).astype(int)


def cells(P):
    return set(zip(P['ix'].tolist(), P['iy'].tolist()))


def same(P, Q):
    """Two answers hold the same things in the same places."""
    a, b = np.lexsort((P['iy'], P['ix'])), np.lexsort((Q['iy'], Q['ix']))
    return len(a) == len(b) and all(np.array_equal(P[k][a], Q[k][b]) for k in ('ix', 'iy', 'xy', 'z', 'kind', 'size', 'h'))


def join(*parts):
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


BOX = (0.0, -60.0, 300.0, 60.0)
C = Line()
G = scatter.Ground(C, bounds=BOX)


def wood_layer():
    return scatter.Layer('wood', 0.07 * scatter.slope(30, 45) * scatter.band(C, [(4, 7, .4), (7, 1e9, 1)], fade=1.5) * scatter.noise(40, 7),
                         kinds=[dict(name='spruce', weight=5, spacing=3.2, where=None, foot=0.3, of=[]),
                                dict(name='birch', weight=2, spacing=2.2, where=scatter.band(C, [(4, 20, 1), (20, 1e9, .3)]), foot=0.2, of=[])], seed=11)


def fern_layer(wood):
    return scatter.Layer('ferns', 0.8 * scatter.gather('wood', 3.0, 2.0) * scatter.away('wood', 0.5) * scatter.noise(18, 4, open=.3, seed=2),
                         seed=11, layers={'wood': wood})


# ---- the same in every process
SNIP = r'''
import sys, hashlib, numpy as np
sys.path.insert(0, sys.argv[1])
from flora import scatter
G = scatter.Ground(lambda xy: 2.0 * np.sin(xy[:, 0] / 31.0) + 1.5 * np.cos(xy[:, 1] / 17.0), bounds=(0, 0, 200, 100))
L = scatter.Layer('wood', 0.08 * scatter.slope(30, 45) * scatter.noise(40, 7), spacing=3.0, seed=4)
P = L.points(G, (0, 0, 200, 100))
F = scatter.Layer('fern', 1.5 * scatter.gather(L, 3.0, 2.0) * scatter.hollow(0.5, 6.0), seed=4).points(G, (0, 0, 200, 100))
h = hashlib.sha256()
for A in (P, F):
    for k in sorted(A):
        h.update(np.ascontiguousarray(A[k]).tobytes())
print(len(P['h']), len(F['h']), h.hexdigest())
'''
seen = set()
for hs in ('1', '77'):
    r = subprocess.run([sys.executable, '-B', '-c', SNIP, str(tree / 'kit')], capture_output=True, text=True,
                       env=dict(os.environ, PYTHONHASHSEED=hs))
    assert r.returncode == 0, r.stderr[-2000:]
    seen.add(r.stdout.strip())
assert len(seen) == 1, seen
n_wood, n_fern, digest = seen.pop().split()
n_wood, n_fern = int(n_wood), int(n_fern)
assert n_wood > 400 and n_fern > 15000, (n_wood, n_fern)
# the digest is printed so that the logs of two nodes can be laid side by side: the same line, the same forest
print('the same in two processes: %d trees, %d ferns, digest %s' % (n_wood, n_fern, digest[:16]))

# ---- two builders, one forest: boxes
whole = wood_layer().points(G, BOX)
west, east = scatter.inside(((0, -60), (140, 60))), scatter.inside(((140, -60), (300, 60)))
for order in ((0, 1), (1, 0)):
    got = [None, None]
    for k in order:                                    # each builder has its own layer object, and only its own box
        zone, box = ((west, (0.0, -60.0, 140.0, 60.0)), (east, (140.0, -60.0, 300.0, 60.0)))[k]
        got[k] = wood_layer().points(G, box, zone=zone)
    assert not (cells(got[0]) & cells(got[1])), 'a thing stands in both zones'
    assert same(join(*got), whole), ('the two zones are not the whole', len(got[0]['h']), len(got[1]['h']), len(whole['h']))
assert len(got[0]['h']) > 300 and len(got[1]['h']) > 300, (len(got[0]['h']), len(got[1]['h']))
low = fern_layer(wood_layer()).points(G, BOX)                      # and what keeps away from the trees, each builder in its own box
halves = [fern_layer(wood_layer()).points(G, box, zone=zone) for zone, box in ((east, (140.0, -60.0, 300.0, 60.0)), (west, (0.0, -60.0, 140.0, 60.0)))]
assert same(join(*halves), low), ('the ferns of two boxes are not the ferns of the whole', len(halves[0]['h']), len(halves[1]['h']), len(low['h']))
print('two boxes, either order: %d + %d = %d trees, %d + %d = %d ferns that keep away from them'
      % (len(got[0]['h']), len(got[1]['h']), len(whole['h']), len(halves[1]['h']), len(halves[0]['h']), len(low['h'])))

# ---- and stretches of a course, with a layer that refers to another
zones = [scatter.along(C, 0, 130, -70, 70), scatter.along(C, 130, 1e9, -70, 70)]
for name, make in (('wood', wood_layer), ('ferns', lambda: fern_layer(wood_layer()))):
    whole2 = make().points(G, BOX, zone=scatter.along(C, 0, 1e9, -70, 70))
    parts = [make().points(G, BOX, zone=z) for z in reversed(zones)]
    assert not (cells(parts[0]) & cells(parts[1])), name
    assert same(join(*parts), whole2), (name, len(parts[0]['h']), len(parts[1]['h']), len(whole2['h']))
    assert min(len(p['h']) for p in parts) > 200, name
    print('two stretches of a course: %s %d + %d = %d' % (name, len(parts[1]['h']), len(parts[0]['h']), len(whole2['h'])))

# ---- spacing: no two nearer than the mean of their spacings, across the whole and so across every border
sp = np.array([3.2, 2.2])[whole['kind']] * whole['size']
i, j = scatter._pairs(whole['xy'], whole['xy'], float(sp.max()))
d = np.linalg.norm(whole['xy'][i] - whole['xy'][j], axis=1)
m = i != j
short = d[m] - 0.5 * (sp[i[m]] + sp[j[m]])
assert short.min() >= -1e-9, short.min()
free = scatter.Layer('free', 0.07 * scatter.slope(30, 45), seed=11).points(G, BOX)        # without a spacing they do stand close
i, j = scatter._pairs(free['xy'], free['xy'], 1.0)
assert (i != j).sum() > 20, 'the check of the spacing would pass on anything'
kinds = np.bincount(whole['kind'], minlength=2)
assert kinds[0] > kinds[1] > 50, kinds
# the few rounds of the rule (which keep a decision local) must cost next to nothing against going on to the end
r = np.random.default_rng(5)
pts, rad, pri = r.uniform(0, 300, (9000, 2)), r.uniform(2.4, 4.0, 9000), r.random(9000)
few, long = scatter._space(pts, rad, rad / 4.0 + pri), scatter._space(pts, rad, rad / 4.0 + pri, rounds=60)
assert long.sum() > 2500 and few.sum() > 0.97 * long.sum() and not (few & ~long).any(), (few.sum(), long.sum())
print('spacing kept: least distance minus what is asked %.3f m; %d spruce, %d birch; %d rounds place %d of the %d that endless rounds would'
      % (short.min(), kinds[0], kinds[1], scatter.ROUNDS, few.sum(), long.sum()))

# ---- exclusions and things to keep away from
box, circle, poly = ((40, -20), (70, 5)), (150.0, 10.0, 18.0), [(200, -40), (260, -30), (250, 20), (215, 30)]
rocks = np.array([[90.0, 30.0, 0.0, 2.0], [120.0, -35.0, 0.0, 1.0], [20.0, 40.0, 0.0, 3.0]])
L = scatter.Layer('grass', 3.0 * scatter.exclude(box, circle, poly, margin=1.0) * scatter.away(rocks, 0.75), seed=2)
P = L.points(G, BOX)
x, y = P['xy'][:, 0], P['xy'][:, 1]
assert len(x) > 30000, len(x)
d_box = np.hypot(np.maximum(np.maximum(40 - x, x - 70), 0), np.maximum(np.maximum(-20 - y, y - 5), 0))
assert d_box.min() > 1.0, d_box.min()
assert (np.hypot(x - 150, y - 10) - 18).min() > 1.0
from_poly = scatter._shape_dist(scatter._shape(poly), P['xy'])
inside = np.array([all((bx - ax) * (py - ay) - (by - ay) * (px - ax) > 0 for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]))
                   for px, py in P['xy'][::37]])
assert not inside.any() and from_poly.min() > 1.0, (inside.sum(), from_poly.min())
for rx, ry, _, rr in rocks:
    assert (np.hypot(x - rx, y - ry) - rr).min() > 0.75, (rx, ry)
area = 300 * 120 - 30 * 25 - np.pi * 18 ** 2            # roughly what is left open: the count must be near 3 per m2 of it
assert 0.8 < len(x) / (3.0 * area) < 1.0, len(x) / (3.0 * area)
wood = wood_layer()
ferns = fern_layer(wood).points(G, BOX)
trees = wood.points(G, (BOX[0] - 5, BOX[1] - 5, BOX[2] + 5, BOX[3] + 5))
i, j = scatter._pairs(ferns['xy'], trees['xy'], 4.0)
gap = np.linalg.norm(ferns['xy'][i] - trees['xy'][j], axis=1) - trees['foot'][j]
assert gap.min() > 0.5, gap.min()
near = np.zeros(len(ferns['h']), bool)
near[i[gap < 1.5]] = True
ring = (np.pi * (1.5 + 0.3) ** 2 - np.pi * (0.5 + 0.3) ** 2) * len(trees['h']) / (300 * 120)   # share of the ground that near a tree
assert near.mean() > 1.6 * ring, ('ferns do not gather at the trees', near.mean(), ring)
print('nothing in an exclusion (%d things, nearest %.2f m from the box); ferns keep %.2f m from a trunk and gather: %.1f %% '
      'within 1.5 m of one on %.1f %% of the ground' % (len(x), d_box.min(), gap.min(), 100 * near.mean(), 100 * ring))

# ---- the density asked for, a band, clearings
flat = scatter.Ground(lambda xy: np.zeros(len(xy)), bounds=(0, 0, 400, 400))
n = len(scatter.Layer('even', 0.5, seed=1).points(flat, (0, 0, 400, 400))['h'])
assert abs(n / (0.5 * 160000) - 1) < 0.02, n
P = scatter.Layer('verge', 6.0 * scatter.band(C, [(2.5, 5.0, 1), (5.0, 8.0, .25)], fade=0.0), seed=3).points(G, BOX)
a = np.abs(C.locate(P['xy'])[1])
assert a.min() >= 2.5 and a.max() < 8.0, (a.min(), a.max())
inner, outer = ((a >= 2.5) & (a < 5.0)).sum() / 2.5, (a >= 5.0).sum() / 3.0
assert 0.2 < outer / inner < 0.31, outer / inner
r = np.random.default_rng(0)
f = scatter.noise(40, 6, open=0.25)(scatter._At(r.uniform(0, 20000, (300000, 2)), flat, {}))
assert abs(f.mean() - 1) < 0.05 and abs((f == 0).mean() - 0.25) < 0.03, (f.mean(), (f == 0).mean())
print('density: %.3f of what was asked; band %.2f to %.2f m, outer to inner %.2f; clearings on %.1f %% of the ground, mean %.3f'
      % (n / 80000, a.min(), a.max(), outer / inner, 100 * (f == 0).mean(), f.mean()))

# ---- the rules that read the height, a painted map and the kind of ground a course names
area = (BOX[2] - BOX[0]) * (BOX[3] - BOX[1])
q = r.uniform((BOX[0], BOX[1]), (BOX[2], BOX[3]), (400000, 2))
zq = C.height(q)
P = scatter.Layer('high', 0.3 * scatter.height(0.5, 2.0, fade=0.4), seed=5).points(G, BOX)
z = C.height(P['xy'])                                      # the factor is 0 below 0.3 m and above 2.2 m, 1 from 0.7 to 1.8 m
full = ((z >= 0.7) & (z <= 1.8)).sum() / (0.3 * area * ((zq >= 0.7) & (zq <= 1.8)).mean())
assert len(z) > 1000 and z.min() >= 0.3 - 1e-6 and z.max() <= 2.2 + 1e-6 and abs(full - 1) < 0.05, (len(z), z.min(), z.max(), full)
M = np.zeros((4, 6))
M[:, :3] = 1.0                                             # full to 2/5 of the width, none from 3/5, a ramp between
P = scatter.Layer('map', 0.4 * scatter.painted(M, BOX), seed=6).points(G, BOX)
west = (P['xy'][:, 0] < 120.0).sum() / (0.4 * 120.0 * (BOX[3] - BOX[1]))
assert P['xy'][:, 0].max() <= 180.0 and abs(west - 1) < 0.04, (P['xy'][:, 0].max(), west)
with tempfile.TemporaryDirectory() as tmp:
    np.save(os.path.join(tmp, 'map.npy'), M)
    assert same(P, scatter.Layer('map', 0.4 * scatter.painted(os.path.join(tmp, 'map.npy'), BOX), seed=6).points(G, BOX))
half = scatter.Layer('map', 0.4 * scatter.painted(np.ones((2, 2)), (0.0, -60.0, 150.0, 60.0)), seed=6).points(G, BOX)
assert len(half['h']) > 1000 and half['xy'][:, 0].max() <= 150.0, half['xy'][:, 0].max()
P = scatter.Layer('land', 0.5 * scatter.kind(C, {'land': 1.0}), seed=7).points(G, BOX)
off = np.abs(C.locate(P['xy'])[1])
land = len(off) / (0.5 * area * (np.abs(C.locate(q[:60000])[1]) > 2.5).mean())
assert off.min() > 2.5 and abs(land - 1) < 0.04, (off.min(), land)
both = scatter.Layer('land', 0.5 * scatter.kind(C, {'path': 0.2}, default=1.0), seed=7).points(G, BOX)
on_path = (np.abs(C.locate(both['xy'])[1]) <= 2.5).sum()
whole = len(P['h']) * 5.0 / 115.0                           # what would stand on the 5 m of path at the density of the land
assert same(P, {k: v[np.abs(C.locate(both['xy'])[1]) > 2.5] for k, v in both.items()}) and 0.1 * whole < on_path < 0.3 * whole, (on_path, whole)
print('height: all of %d between %.2f and %.2f m, %.3f of what was asked where it is full; a painted map: none east of %.0f m, %.3f in the '
      'west, the same from a file; kind: none on the path (nearest %.2f m), %.3f on the land, a fifth as dense on the path (%d)'
      % (len(z), z.min(), z.max(), full, 180, west, off.min(), land, on_path))

# ---- culling to a path: nothing in reach and in sight is dropped


def hill(xy):
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    return 9.0 * np.exp(-((xy[:, 0] - 70.0) / 14.0) ** 2) + 4.0 * np.exp(-(((xy[:, 0] - 150.0) / 9.0) ** 2 + ((xy[:, 1] - 20.0) / 30.0) ** 2)) \
        + 0.03 * xy[:, 1]


H = scatter.Ground(hill, bounds=(-20, -80, 260, 80))
path = np.column_stack([np.zeros(81), np.linspace(-60, 60, 81), np.zeros(81)])
path[:, 2] = hill(path[:, :2]) + 1.5
eyes, lens = scatter._eyes(path, H, 1.5, 2.0)
assert len(eyes) >= 61 and lens is None
r = np.random.default_rng(3)
m = 6000
xy = np.column_stack([r.uniform(-20, 260, m), r.uniform(-80, 80, m)])
top = np.where(r.random(m) < 0.5, r.uniform(0.2, 1.5, m), r.uniform(3.0, 22.0, m))
P = dict(xy=xy, z=hill(xy), top=top, wide=top, u=r.random(m), v=r.random(m), lods=np.full(m, 3))
o = scatter._keeping(dict(reach=80.0, full=0.5, most=400.0))            # a long reach, so that all three levels are met
state, lod, near, grow = scatter._keep(P, eyes, lens, H, o)
reach = np.clip(80.0 * top, 12.0, 400.0)
centre = np.column_stack([xy, P['z'] + 0.5 * top])
exact = np.sqrt(((centre[:, None, :] - eyes[None, :, :]) ** 2).sum(2)).min(1)
assert np.allclose(near[np.isfinite(near)], exact[np.isfinite(near)], atol=1e-6)
assert (exact[state == 1] > reach[state == 1] - 1e-6).all(), 'a thing within its reach was called beyond it'
assert (exact[state == 2] > 0.5 * reach[state == 2] - 1e-6).all(), 'a thing within its full reach was thinned'
hidden = np.nonzero(state == 3)[0]
assert len(hidden) > 150, len(hidden)
t = np.linspace(0.02, 0.98, 240)
sees = 0
for k in hidden:                                         # from every eye within the largest reach: is its top in sight?
    tip = np.array([xy[k, 0], xy[k, 1], P['z'][k] + top[k]])
    e = eyes[np.linalg.norm(eyes - tip, axis=1) < 400.0]
    seg = e[:, None, :] + (tip[None, None, :] - e[:, None, :]) * t[None, :, None]
    clear = (seg[:, :, 2] > hill(seg[:, :, :2].reshape(-1, 2)).reshape(len(e), len(t)) + 1e-3).all(1)
    sees += int(clear.any())
assert sees == 0, '%d of %d things called hidden by the ground are in sight of the path' % (sees, len(hidden))
kept = state == 0
assert kept.sum() > 1500 and (lod[kept] <= 2).all() and len(set(lod[kept].tolist())) == 3, (kept.sum(), set(lod[kept].tolist()))
px = top * 24.0 * 3840 / 36.0 / near
a, b = scatter.LOD_PX
assert (lod[kept & (px > a * 1.2)] == 0).all() and (lod[kept & (px < b * 0.8)] == 2).all(), 'levels of detail do not follow the size on the picture'
far = dict(P, far=np.column_stack([1.4 * top, 6.0 * top]))                      # things that bring their own distances
lod_far = scatter._keep(far, eyes, lens, H, o)[1]
assert (lod_far[kept & (near < 1.4 * top * 0.8)] == 0).all() and (lod_far[kept & (near > 6.0 * top * 1.2)] == 2).all()
lod_m = scatter._keep(far, eyes, lens, H, dict(o, lod_m=(6.0, 20.0)))[1]          # and the caller's distances before those
assert (lod_m[kept & (near < 6.0 * 0.8)] == 0).all() and (lod_m[kept & (near > 20.0 * 1.2)] == 2).all() and (lod_m != lod_far).any()
assert grow.min() >= 1.0 and grow.max() <= 1.5 + 1e-9 and (grow[exact < 0.5 * reach] == 1.0).all()
print('culling: of %d things %d kept, %d beyond reach, %d thinned, %d hidden by the ground, none of those in sight; levels %s'
      % (m, kept.sum(), (state == 1).sum(), (state == 2).sum(), len(hidden), np.bincount(lod[kept]).tolist()))

# ---- with the path given at once, the same things are kept as when all are made and then culled
L = scatter.Layer('tufts', 4.0 * scatter.noise(20, 4), kinds=[dict(name='t', weight=1, spacing=None, where=None, foot=None,
                                                                  of=[dict(height=0.4, radius=0.2), dict(height=0.6, radius=0.35)])], seed=6)
o = scatter._keeping(dict(most=400.0))                                  # the reach a field has when nothing is said
allp = L.points(H, (-20, -80, 260, 80))
fast = L.points(H, (-20, -80, 260, 80), eyes=eyes, keeping=o)
assert cells(fast) <= cells(allp) and len(fast['h']) < 0.35 * len(allp['h']), (len(fast['h']), len(allp['h']))


def judged(P):
    ind = L.individual(P)
    hgt = np.array([0.4, 0.6])[ind] * P['size']
    wid = np.array([0.4, 0.7])[ind] * P['size']
    st = scatter._keep(dict(xy=P['xy'], z=P['z'], top=hgt, wide=wid, u=scatter._uni(P['h'], 9), v=scatter._uni(P['h'], 5),
                            lods=np.full(len(hgt), 3)), eyes, lens, H, o)[0]
    return set(zip(P['ix'][st == 0].tolist(), P['iy'][st == 0].tolist()))


assert judged(fast) == judged(allp), 'making only what the path can see kept other things than culling afterwards'
print('made for a path: %d of %d made, the same %d kept' % (len(fast['h']), len(allp['h']), len(judged(allp))))

# ---- a plan in a file
spec = {'seed': 5, 'budget': {'gpu_gb': 20}, 'layers': {
    'wood': {'per_m2': 0.07, 'rule': scatter.slope(30, 45) * scatter.band(None, [(6, 1e9, 1)]) * scatter.noise(40, 7),
             'kinds': [{'name': 'spruce', 'weight': 5, 'spacing': 3.2}, {'name': 'birch', 'weight': 2, 'spacing': 2.2}]},
    'ferns': {'per_m2': 0.8, 'rule': scatter.gather('wood', 3.0, 2.0) * scatter.away('wood', 0.5)}}}
one = scatter.plan(spec, course=C)
with tempfile.TemporaryDirectory() as tmp:
    one.save(os.path.join(tmp, 'nature.json'))
    text = Path(tmp, 'nature.json').read_text()
    two = scatter.plan(os.path.join(tmp, 'nature.json'), course=C)
assert json.loads(text)['layers']['wood']['kinds'][1]['spacing'] == 2.2
for name in ('wood', 'ferns'):
    a, b = one._layers()[name].points(G, BOX), two._layers()[name].points(G, BOX)
    assert len(a['h']) > 300 and same(a, b), name
try:
    scatter.plan({'layers': {'x': {'rule': scatter.band(C, [(0, 9, 1)])}}}).save(os.devnull)
    raise SystemExit('a plan that holds a course object was written to a file')
except ValueError as e:
    assert 'cannot be written' in str(e), e
try:                                                    # a scene's hand-over takes only Python from out/
    scatter.plan(os.path.join(os.sep, 'scene', 'out', 'nature.json'), course=C)
    raise SystemExit('a plan was read from a file in a folder named out')
except ValueError as e:
    assert 'base.py' in str(e), e
print('a plan written to json and read back gives the same forest (%d bytes); a plan file in out/ is refused' % len(text))
print('PASS')
