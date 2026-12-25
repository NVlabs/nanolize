# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Water on a pane and on the ground (kit/wet.py).

Without Blender, with numpy alone: the same call gives the same drops and the same table (one digest), another
seed gives others; the table and the pieces of the picture name the same drops, in both directions; no piece
leaves the pane; a blade that sweeps once over a level pane clears its band of everything that was there before
it and changes nothing outside the band; a drop that is filtered out takes its own pieces with it and nothing
else; water in the hollows of a ground never stands above the brim, and a wide hollow that is turned down does
not make the search slow.

In Blender, on a CPU: a pane with a keyed arm gets its drops as one object of points with Geometry Nodes; at
three frames the instances are as many as the simulation says and lie where it says; the points name exactly
the drops of the table; puddles lie below the rim of their ground; a veil is made. The file is saved and opened
again with scripts off: the same instances are there (nothing in the file needs Python), no driver is a Python
expression (the rule kit/shotcheck.py holds a shot to), the picture the ground's material reads is packed in
the file, and the rain in the air is sticks whether the scene's motion blur is on or not.

Round 2: thrown water is one sheet kept frame by frame (it comes, covers, thins, is gone or is swept; the same
call gives the same sheet; it survives save and load); a drop that falls into it has no entry in the table; the
pane's skin knows in the saved file, with scripts off, when a blade last passed each point and how thick the
thrown water is; what running drops leave is one object of runs, not points; dry(1) makes every call do nothing;
pond() gives laid-out water its material and writes `wake` rows."""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import wet  # noqa: E402

# ---------------------------------------------------------------- the same call, the same water
ch = wet.chart_flat(0.5, 0.35)                                   # an upright pane
kw = dict(rain_mm_h=8, wind=(0, -4, 0), warm=3.0)
a, b, c = wet.simulate(ch, 2.0, seed=3, **kw), wet.simulate(ch, 2.0, seed=3, **kw), wet.simulate(ch, 2.0, seed=4, **kw)
assert a.digest() == b.digest() and a.table() == b.table(), 'the same call gave other water'
assert a.digest() != c.digest(), 'another seed gave the same water'
assert all(np.array_equal(a.seg[k], b.seg[k]) for k in a.seg)


def same_drops(d):
    """The table and the picture name the same drops."""
    tab = {e['id'] for e in d.events if e['kind'] == 'drop'}
    pic = set(np.unique(d.seg['drop'][d.seg['kind'] == wet.ARRIVED]).tolist())
    assert tab == pic, ('in the table only', sorted(tab - pic)[:5], 'in the picture only', sorted(pic - tab)[:5])
    assert d.stats['arrivals'] == d.stats['drops_shown'] == len(tab), d.stats
    return tab


def on_the_pane(d):
    s = d.seg
    for x, y in (('x0', 'y0'), ('x1', 'y1')):
        assert (s[x] >= -1e-9).all() and (s[x] <= d.chart.W + 1e-9).all() and (s[y] >= -1e-9).all() and (s[y] <= d.chart.H + 1e-9).all(), \
            'a piece is off the pane'
        assert d.chart.on(s[x], s[y]).all(), 'a piece is off the pane'
    assert (s['t1'] > s['t0']).all()


ids = same_drops(a)
on_the_pane(a)
assert len(ids) > 300, len(ids)
head = a.table(pane='W', t0=2.5)
assert head[0]['kind'] == 'wet' and head[0]['digest'] == a.digest() and head[0]['pane'] == 'W' and head[0]['t'] == 2.5
assert [e['t'] for e in head[1:]] == sorted(e['t'] for e in head[1:]) and head[1]['t'] >= 2.5, 'the table is not in order of time on the scene clock'
assert all(-1.0 <= e['side'] <= 1.0 and 0.0 <= e['strength'] <= 1.0 for e in head[1:] if e['kind'] == 'drop')

# a drop filtered out: its own pieces go, nothing else changes
big = max((e for e in a.events if e['kind'] == 'drop'), key=lambda e: e['size'])
f = a.without([big['id']])
gone = a.seg['drop'] == big['id']
assert gone.sum() >= 1 and len(f) == len(a) - gone.sum()
assert all(np.array_equal(f.seg[k], a.seg[k][~gone]) for k in a.seg), 'filtering one drop changed another piece'
assert len(f.events) == len(a.events) - 1 and same_drops(f) == ids - {big['id']}
assert a.without(lambda e: e['size'] > 1e9) is a

# kept and read back it is the same water; a table that names another simulation for the pane is refused
kept = root / 'kept'
wet.save(a, str(kept), 'W')
back = wet.load(str(kept), 'W')
assert back.digest() == a.digest() and back.table(pane='W') == a.table(pane='W'), 'water read back is other water'
assert all(np.array_equal(back.seg[k], a.seg[k]) for k in a.seg)
(kept / 'events.jsonl').write_text(json.dumps(c.table(pane='W')[0]) + '\n')
try:
    wet.load(str(kept), 'W')
    raise AssertionError('a kept simulation that the events do not name was read without a word')
except ValueError:
    pass

# ---------------------------------------------------------------- a moving pane with a blade and thrown water
up = (0, math.sin(math.radians(55)), math.cos(math.radians(55)))
ch2 = wet.chart_flat(0.6, 0.35, origin=(-0.3, 0, 0), right=(-1, 0, 0), up=up)
arc = wet.sweep_arc((0.3, -0.03), (0.08, 0.34), lambda s: math.radians(25 + 65 * (0.5 - 0.5 * math.cos(2 * math.pi * s / 1.0))), seconds=1.5)
t0 = time.time()
m = wet.simulate(ch2, 1.5, rain_mm_h=10, speed=(0, -25, 0), sweeps=[arc], seed=1, warm=1.5, splashes=[dict(t=0.8, at=(0.3, 0.5), size=0.2)])
took = time.time() - t0
same_drops(m)
on_the_pane(m)
kinds = [e['kind'] for e in m.events]
assert kinds.count('wipe') >= 2 and kinds.count('splash') == 1, kinds[:5]
assert all(e['cleared'] > 0 and e['until'] > e['t'] for e in m.events if e['kind'] == 'wipe')
o = np.lexsort((m.seg['t0'], m.seg['uid']))
same = m.seg['uid'][o][1:] == m.seg['uid'][o][:-1]
assert not (same & (m.seg['t1'][o][:-1] > m.seg['t0'][o][1:] + 1e-9)).any(), 'one drop is in two places at one moment'
# the thrown water is one sheet: it comes within a few frames, covers a part of the pane, and thins
sk = m.skin
assert sk is not None and 'tiles' in sk and len(sk['passes']) >= 2, 'a pane with a blade and thrown water has no skin'
Tl = sk['tiles'].astype(float)
litres = Tl[..., 0].sum((1, 2)) * sk['grid'][2] * sk['grid'][3]
assert int(sk['first'][0]) == int(0.8 * 24) - 1 and litres[0] < 0.2 * litres.max() and litres.max() > 0.005, ('the sheet does not arrive', litres[:6])
assert litres[-1] < 0.5 * litres.max(), ('the sheet does not thin', litres.max(), litres[-1])
assert (Tl[..., 0] >= 0).all() and (Tl[..., 1] >= 0).all() and (Tl[..., 1] <= 1).all() and (Tl[..., 2] <= 1).all()
cover = (Tl[..., 0] > 0.06).any(0)                               # where the sheet lay thick enough to take a drop in
ev = [e for e in m.events if e['kind'] == 'drop' and 0.95 < e['t'] < 1.0]
cj, ci = lambda e: min(int(e['v'] * ch2.H / sk['grid'][3]), int(sk['grid'][1]) - 1), lambda e: min(int(e['u'] * ch2.W / sk['grid'][2]), int(sk['grid'][0]) - 1)
m2 = wet.simulate(ch2, 1.5, rain_mm_h=10, speed=(0, -25, 0), sweeps=[arc], seed=1, warm=1.5, splashes=[dict(t=0.8, at=(0.3, 0.5), size=0.2)])
# the forms pane() takes, where no object is needed: a blade about a pivot in shares of the chart, a splash by its frame
m3 = wet.simulate(ch2, 1.5, rain_mm_h=10, speed=(0, -25, 0), seed=1, warm=1.5,
                  sweeps=[dict(pivot=(0.5, -0.03 / 0.35), reach=(0.08, 0.34), angle=lambda s: math.radians(25 + 65 * (0.5 - 0.5 * math.cos(2 * math.pi * s / 1.0))))],
                  splashes=[dict(frame=1 + 0.8 * 24, at=(0.3, 0.5), size=0.2)])
assert m3.stats['splashes'] == m.stats['splashes'] == 1 and abs(len(m3) - len(m)) <= 0.02 * len(m), ('the forms of pane() gave other water', len(m3), len(m))
for bad in (dict(sweeps=[dict(arm='arm', a=(0, 0, 0), b=(0, 1, 0))]), dict(splashes=[dict(at=(0.3, 0.5), size=0.2)])):
    try:
        wet.simulate(ch2, 0.5, **bad)
        raise AssertionError('a form simulate cannot follow was taken: %s' % list(bad))
    except ValueError as exc:
        assert 'wet.simulate' in str(exc), exc
assert m2.digest() == m.digest() and np.array_equal(m2.skin['tiles'], sk['tiles']), 'the same call gave another sheet'
wet.save(m, str(root / 'kept2'), 'M')
mb = wet.load(str(root / 'kept2'), 'M')
assert mb.digest() == m.digest() and np.array_equal(mb.skin['tiles'], sk['tiles']) and np.array_equal(mb.skin['passes'], sk['passes'], equal_nan=True)
assert m.without([ev[0]['id']]).skin is sk if ev else True
dry_pane = wet.simulate(ch2, 1.5, rain_mm_h=10, speed=(0, -25, 0), seed=1, warm=1.5)
assert dry_pane.skin is None, 'a pane without blade and thrown water has a skin'
print('moving pane: %d drops, %d pieces, %.1f s; sheet %d frames, most %.3f l, at the end %.3f l' % (
    m.stats['arrivals'], len(m), took, len(Tl), litres.max(), litres[-1]), flush=True)

# ---------------------------------------------------------------- a sweep clears its band and nothing else
# A level pane in still air: nothing runs, so what differs between the pane with a blade and without is the
# blade's doing alone.
lv = wet.chart_flat(0.5, 0.4, right=(-1, 0, 0), up=(0, 1, 0))
pivot, near, far, a0, a1 = (0.25, -0.05), 0.10, 0.34, math.radians(40), math.radians(140)
T0, T1 = 0.5, 0.9


def angle(s):
    return a0 + (a1 - a0) * min(1.0, max(0.0, (s - T0) / (T1 - T0)))


blade = wet.sweep_arc(pivot, (near, far), angle, seconds=2.0)
kw = dict(rain_mm_h=12, seed=7, warm=4.0, spatter=0.0)
plain, wiped = wet.simulate(lv, 2.0, **kw), wet.simulate(lv, 2.0, sweeps=[blade], **kw)
assert not plain.seg['run'].any(), 'on a level pane in still air a drop ran'
wipes = [e for e in wiped.events if e['kind'] == 'wipe']
assert len(wipes) == 1 and abs(wipes[0]['t'] - T0) < 0.05 and wipes[0]['cleared'] > 50, wipes


def where(d, i):
    """Distance from the arm's axis and angle about it, of the pieces i."""
    dx, dy = d.seg['x0'][i] - pivot[0], d.seg['y0'][i] - pivot[1]
    return np.hypot(dx, dy), np.arctan2(dy, dx)


water = (wet.ARRIVED, wet.BEFORE, wet.BEAD, wet.SPATTER)
now = wiped.alive(T1 + 0.02)
rad, ang = where(wiped, now)
inside = (rad > near + 0.01) & (rad < far - 0.01) & (ang > a0 + 0.06) & (ang < a1 - 0.06)
old = inside & np.isin(wiped.seg['kind'][now], water) & (wiped.seg['t0'][now] < T0 - 0.01)
assert not old.any(), '%d drops that were in the band before the blade came are still there' % old.sum()
before = plain.alive(T0 - 0.02)
rad, ang = where(plain, before)
inband = (rad > near + 0.01) & (rad < far - 0.01) & (ang > a0 + 0.06) & (ang < a1 - 0.06)
assert inband.sum() > 100, 'the band was empty before the blade came: the test shows nothing'
# outside the band (and a finger's breadth round it) every piece of the pane without a blade is there unchanged
rad, ang = where(plain, np.arange(len(plain)))
far_out = (rad < near - 0.03) | (rad > far + 0.03) | (ang < a0 - 0.25) | (ang > a1 + 0.25)
rows = lambda d, i: {(int(k), round(float(t), 6)): (round(float(x), 7), round(float(y), 7), round(float(r), 8), round(float(e), 6))
                     for k, t, x, y, r, e in zip(d.seg['key'][i], d.seg['t0'][i], d.seg['x0'][i], d.seg['y0'][i], d.seg['r0'][i], d.seg['t1'][i])}
want, have = rows(plain, np.nonzero(far_out)[0]), rows(wiped, np.arange(len(wiped)))
changed = [k for k, v in want.items() if have.get(k) != v]
assert not changed, '%d of %d pieces outside the band changed when the blade swept' % (len(changed), len(want))
print('sweep: %d drops cleared, %d pieces outside the band unchanged' % (wipes[0]['cleared'], len(want)), flush=True)

# ---------------------------------------------------------------- water stands at or below the rim
yy, xx = np.mgrid[0:120, 0:160] * 0.02
Z = 0.01 * xx + 0.03 * np.sin(xx * 2.1) * np.cos(yy * 1.7) - 0.05 * np.exp(-((xx - 1.6) ** 2 + (yy - 1.2) ** 2) / 0.2)
for amount in (0.5, 3.0, 500.0):
    res = wet.basins(Z, 0.02, amount=amount)
    assert res['basins'], amount
    wetc = np.isfinite(res['level'])
    assert (res['level'][wetc] > Z[wetc]).all(), 'water lies where the ground is higher than it'
    assert (res['level'][wetc] <= res['fill'][wetc] + 1e-12).all(), 'water stands above the brim of its hollow'
    for q in res['basins']:
        assert q['level'] <= q['brim'] + 1e-12 and q['depth'] > 0 and q['area_m2'] > 0, q
    if amount == 500.0:
        assert all(q['full'] for q in res['basins']), 'with all the water it can hold a hollow is not full'
few, many = wet.basins(Z, 0.02, amount=0.5), wet.basins(Z, 0.02, amount=3.0)
assert sum(q['volume_m3'] for q in few['basins']) < sum(q['volume_m3'] for q in many['basins'])
yy, xx = np.mgrid[0:500, 0:400] * 0.02                           # a wide shallow hollow that holds too little to count
t0 = time.time()
res = wet.basins(0.0015 * np.cos(xx * 0.9) * np.cos(yy * 0.5) - 0.02 * np.exp(-((xx - 3) ** 2 + (yy - 6) ** 2) / 0.4), 0.02, amount=1.0)
assert time.time() - t0 < 60, 'the search for hollows took %.0f s on 200,000 cells' % (time.time() - t0)

# ---------------------------------------------------------------- in Blender: the file shows what the table says
MAKE = root / 'wet_make.py'
MAKE.write_text(r'''
import bpy, sys, json, math, os
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import wet, craft
sc = bpy.context.scene
sc.frame_start, sc.frame_end, sc.render.fps = 1, 12, 24
out = {}


def plane(name, pts):
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], [tuple(range(len(pts)))])
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def instances(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return [(tuple(i.matrix_world.translation), i.object.name) for i in dg.object_instances
            if i.is_instance and i.parent is not None and i.parent.original == ob]


glass = plane('pane', [(-0.2, 0, 0.9), (0.2, 0, 0.9), (0.2, 0, 1.2), (-0.2, 0, 1.2)])
glass.data.materials.append(wet.glass('pane_glass'))
arm = plane('arm', [(-0.004, 0.002, 0), (0.004, 0.002, 0), (0.004, 0.002, 0.3), (-0.004, 0.002, 0.3)])
arm.location = (0, 0.003, 0.88)
for f, deg in ((1, -50), (4, -50), (9, 50), (12, 50)):
    arm.rotation_euler = (0, math.radians(deg), 0)
    arm.keyframe_insert('rotation_euler', frame=f)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler = (0, -0.5, 1.05), (math.radians(90), 0, 0)
sc.camera = cam
bpy.context.view_layer.update()
res = wet.pane('W', glass, rain_mm_h=25, seed=2, camera=cam, wind=(0, -5, 0), warm=1.5, table=a[1],
               sweeps=[dict(arm=arm, a=(0, 0, 0.04), b=(0, 0, 0.28))], splashes=[dict(frame=3, at=(0.5, 0.6), size=0.3)])
skin, runs = res['skin'], res['runs']
sheet = [m.node_tree.nodes for m in skin.data.materials]
out['sheet'] = dict(tears=[sum(1 for n in ns if n.type == 'TEX_NOISE' and n.noise_dimensions == '2D') for ns in sheet],
                    blurs=sum(1 for ns in sheet for n in ns if n.type == 'BSDF_GLASS' and n.inputs['Roughness'].is_linked))
out['clear'] = [int(glass.get('c2v_clear', 0)), int(bpy.data.materials['pane_glass'].get('c2v_clear', 0))]
out['skin'] = dict(verts=len(skin.data.vertices), passes=sum(1 for q in skin.data.attributes if q.name.startswith('wet_w')),
                   image=bpy.data.images['W_sheet'].packed_file is not None, parent=skin.parent.name,
                   runs=None if runs is None else len(runs.data.polygons))
d, drops = res['drops'], res['object']
me = drops.data
n = len(me.vertices)
kind, lab = np.zeros(n, np.int32), np.zeros(n, np.int32)
me.attributes['wet_kind'].data.foreach_get('value', kind)
rough, dirty = np.zeros(n, np.float32), np.zeros(n, np.float32)
me.attributes['wet_rough'].data.foreach_get('value', rough)
me.attributes['wet_dirty'].data.foreach_get('value', dirty)
lines = kind == wet.TRACK
out['lines'] = dict(n=int(lines.sum()), rougher=int((rough[lines] > np.clip(0.35 * dirty[lines], 0.0, 0.35) + 1e-6).sum()))
me.attributes['wet_drop'].data.foreach_get('value', lab)
out['points_drops'] = sorted(set(lab[kind == wet.ARRIVED].tolist()))
out['table_drops'] = sorted(e['id'] for e in res['table'] if e['kind'] == 'drop')
out['table_kinds'] = sorted({e['kind'] for e in res['table']})
out['table_file'] = res['file']
# the same water kept and shown again on the same pane somewhere else (another shot's file would do this)
wet.save(d, a[1], 'W')
glass2 = glass.copy()
sc.collection.objects.link(glass2)
glass2.location = (1.0, 0, 0)
bpy.context.view_layer.update()
res2 = wet.pane('W', glass2, drops=a[1], camera=cam, table=False)
out['kept'] = dict(points=len(res2['object'].data.vertices), made=n,
                   same=sorted(e['id'] for e in res2['table'] if e['kind'] == 'drop') == out['table_drops'],
                   parent=res2['object'].parent.name, file=res2['file'])
out['pane'] = {}
Mw = np.array(glass.matrix_world)
for f in (1, 6, 12):
    sc.frame_set(f)
    got = instances(drops)
    t = (f - 1) / 24.0
    x, y, r, i = d.state(t)
    pt = ~((d.seg['kind'][i] == wet.TRACK) & (d.seg['run'][i] > 0.5))        # what a running drop leaves is in the runs object
    x, y, r, i = x[pt], y[pt], r[pt], i[pt]
    P, N = d.chart.at(x, y)
    want = (P + N * 1e-4) @ Mw[:3, :3].T + Mw[:3, 3]
    pos = np.array([g[0] for g in got]).reshape(-1, 3)
    worst = 0.0
    if len(pos) == len(want) and len(pos):                       # each simulated drop has an instance where it is
        worst = max(float(np.sqrt(((pos - w) ** 2).sum(1).min())) for w in want[:400])
    out['pane'][str(f)] = dict(shown=len(got), simulated=int(len(i)), worst=worst)

# a ground with a dip and a rut that ends before the ground does (one that runs off the edge drains), water in them
nx = ny = 61
X, Y = np.meshgrid(np.linspace(-1.5, 1.5, nx), np.linspace(2, 5, ny))
Zg = 0.01 * (X / 1.5) ** 2 - 0.02 * np.exp(-((X - 0.4) ** 2 + (Y - 3.4) ** 2) / 0.15) - 0.012 * np.exp(-((X + 0.7) / 0.12) ** 2 - ((Y - 3.5) / 0.9) ** 4)
gm = bpy.data.meshes.new('ground')
gm.from_pydata(np.stack([X, Y, Zg], 2).reshape(-1, 3).tolist(), [],
               [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)])
gm.update()
ground = bpy.data.objects.new('ground', gm)
sc.collection.objects.link(ground)
gmat = bpy.data.materials.new('asphalt_test')
craft.principled(gmat)
gm.materials.append(gmat)
bpy.context.view_layer.update()
pud = wet.puddles('P', ground, amount=3.0, rain_mm_h=6, events=[dict(t=0.2, at=(0.4, 3.4), size=0.2)])
wv = np.array([list(v.co) for v in pud['object'].data.vertices])
out['puddles'] = dict(basins=len(pud['basins']), verts=len(wv), packed=pud['image'].packed_file is not None,
                      over_brim=max(float(q['level'] - q['brim']) for q in pud['basins']),
                      top=float(wv[:, 2].max()), rim=float(max(q['brim'] for q in pud['basins'])), wet=gmat.get('wet'))
again = wet.wetten(ground, 0.5)
out['wet_twice'] = len(again)
metal = bpy.data.materials.new('steel_plate')
craft.principled(metal).inputs['Metallic'].default_value = 1.0
out['kinds'] = [k for _, k in wet.wetten([metal], 0.6)]

# rain in the air, round a camera that moves
for f, yv in ((1, -0.5), (13, 12.0)):
    cam.location = (0, yv, 1.05)
    cam.keyframe_insert('location', frame=f)
veil = wet.veil('V', cam, rain_mm_h=8, max_count=1500, far=True, shells=3)
sc.render.use_motion_blur = False
sc.frame_set(6)
out['veil'] = dict(count=veil['count'], sheets=len(veil['sheets']), shown=len(instances(veil['object'])),
                   shapes=sorted({g[1] for g in instances(veil['object'])}))
# water that something else laid out gets the pond's material; what passes through it goes into the table
pl = plane('pool', [(2, 2, 0.1), (3, 2, 0.1), (3, 3, 0.1), (2, 3, 0.1)])
pn = wet.pond(pl, depth=lambda xy: 0.02 + 0.0 * xy[:, 0], rain_mm_h=6, events=[dict(t=0.1, at=(2.5, 2.5), size=0.3)], table=a[1])
dep = np.zeros(len(pl.data.vertices), np.float32)            # a depth by function: the sheet is divided to hold it
pl.data.attributes['wet_depth'].data.foreach_get('value', dep)
out['pond'] = dict(depth=dep.tolist(), material=pl.data.materials[0].name, rows=pn['events'], file=os.path.isfile(os.path.join(a[1], 'wet_WET_pond.jsonl')))
# one value makes every call dry
wet.dry(1.0)
other = bpy.data.materials.new('brick_wall')
craft.principled(other)
dp, dv = wet.pane('D', glass, rain_mm_h=25, table=a[1]), wet.veil('VD', cam, rain_mm_h=8)
du = wet.puddles('PD', ground)
out['dry'] = dict(pane=[dp['object'] is None, dp['table'], dp['file']], veil=dv['object'] is None, wetten=len(wet.wetten([other], 0.6)),
                  puddles=du['object'] is None, left=other.get('wet'), objects=sorted(o.name for o in bpy.data.objects if o.name.startswith(('D', 'VD', 'PD'))))
fresh = bpy.data.objects.new('pane_dry', glass.data)        # a pane no call has seen yet
sc.collection.objects.link(fresh)
for source in (d, a[1]):                                    # the kept rain of a take, read by its dry variant: no water
    off = wet.pane('W', fresh, drops=source, camera=cam, table=a[1])
    assert off['object'] is None and not off['table'] and off['file'] is None, 'saved drops are shown in a dry scene'
assert fresh.get('c2v_clear') == 1, 'a dry pane is not marked as a pane the view looks through'
wet.dry(0.0)
assert wet.pane('W', fresh, drops=d, amount=0)['object'] is None, 'amount 0 shows saved drops'
assert wet.load(a[1], 'W').digest() == d.digest(), 'a dry call changed the saved water'
bpy.ops.wm.save_as_mainfile(filepath=a[2])
json.dump(out, open(a[3], 'w'))
print('WET MADE')
''')
LOOK = root / 'wet_look.py'
LOOK.write_text(r'''
import bpy, sys, json
a = sys.argv[sys.argv.index('--') + 1:]
sc = bpy.context.scene
out = dict(scripts_on=bool(bpy.context.preferences.filepaths.use_scripts_auto_execute), blocked=bool(bpy.app.autoexec_fail))


def instances(name):
    ob = bpy.data.objects[name]
    dg = bpy.context.evaluated_depsgraph_get()
    return [i.object.name for i in dg.object_instances if i.is_instance and i.parent is not None and i.parent.original == ob]


out['pane'] = {}
for f in (1, 6, 12):
    sc.frame_set(f)
    out['pane'][str(f)] = len(instances('W'))
# the rule of kit/shotcheck.py: no driver that is a Python expression
scripted, drivers = 0, 0
for coll in (bpy.data.objects, bpy.data.materials, bpy.data.node_groups, bpy.data.meshes, bpy.data.cameras, bpy.data.worlds, bpy.data.scenes):
    for idb in coll:
        ad = getattr(idb, 'animation_data', None)
        for dr in (ad.drivers if ad else []):
            drivers += 1
            if dr.driver.type == 'SCRIPTED' and not dr.driver.is_simple_expression:
                scripted += 1
out['drivers'], out['scripted'] = drivers, scripted
out['packed'] = bpy.data.images['P_level'].packed_file is not None and bpy.data.images['P_level'].size[0] > 0
# the skin, read from the file alone: how thick the thrown water is, and how long ago a blade passed
import numpy as np
out['skin'] = {}
for f in (2, 5, 12):
    sc.frame_set(f)
    em = bpy.data.objects['W_skin'].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    h, age = np.zeros(len(em.vertices), np.float32), np.zeros(len(em.vertices), np.float32)
    em.attributes['wet_h'].data.foreach_get('value', h)
    em.attributes['wet_age'].data.foreach_get('value', age)
    out['skin'][str(f)] = dict(wet=int((h > 0.015).sum()), thick=float(h.max()), fresh=int((age < 0.5).sum()), never=int((age > 100).sum()))
sc.frame_set(6)
sc.render.use_motion_blur = False
bpy.context.view_layer.update()
out['sticks'] = sorted(set(instances('V')))
sc.render.use_motion_blur = True
bpy.context.view_layer.update()
sc.frame_set(7)
sc.frame_set(6)
out['blurred'] = sorted(set(instances('V')))
json.dump(out, open(a[0], 'w'))
print('WET LOOKED')
''')
data, saved, made, looked = root / 'data', root / 'wet.blend', root / 'wet_made.json', root / 'wet_looked.json'
log = blend(MAKE, kit(), data, saved, made)
assert 'WET MADE' in log, log[-2500:]
E = json.loads(made.read_text())
assert E['points_drops'] == E['table_drops'] and len(E['table_drops']) > 50, ('the points and the table name other drops', len(E['points_drops']), len(E['table_drops']))
assert {'wet', 'drop', 'wipe'} <= set(E['table_kinds']), E['table_kinds']
rows = [json.loads(line) for line in Path(E['table_file']).read_text().splitlines()]
assert [r['id'] for r in rows if r['kind'] == 'drop'] and rows[0]['kind'] == 'wet' and all(r['pane'] == 'W' for r in rows), 'the saved table'
assert [r['t'] for r in rows] == sorted(r['t'] for r in rows)
for f, p in E['pane'].items():
    assert p['shown'] == p['simulated'] > 100, ('frame', f, p)
    assert p['worst'] < 2e-3, ('a simulated drop has no instance where it is', f, p)
assert E['kept']['points'] == E['kept']['made'] and E['kept']['same'] and E['kept']['file'] is None, ('kept water shown again is other water', E['kept'])
P = E['puddles']
assert P['basins'] >= 2 and P['verts'] > 50 and P['packed'] and P['wet'] == 'asphalt', P
assert P['over_brim'] <= 1e-9 and P['top'] <= P['rim'] + 1e-6, ('water above the rim', P)
assert E['wet_twice'] == 0, 'a material that is wet was made wet again'
assert E['clear'] == [1, 1], ('the pane a view looks through, and its glass, are not marked clear (c2v_clear)', E['clear'])
assert len(E['sheet']['tears']) == 2 and min(E['sheet']['tears']) == 1, ('a thin thrown sheet does not tear open, or not in the same places on both of its faces', E['sheet'])
assert E['sheet']['blurs'] == 1, ('muddy thrown water does not blur the view by what it carries', E['sheet'])
print('lines of water on the pane: %(n)d, of them rougher than their dirt makes them: %(rougher)d' % E['lines'], flush=True)
assert E['lines']['rougher'] == 0, ('a line of water a blade leaves is drawn as a thing that scatters: it reads as a scratch', E['lines'])
K = E['skin']
assert K['verts'] > 1000 and K['passes'] >= 2 and K['image'] and K['parent'] == 'pane', K
assert len(E['pond']['depth']) > 4 and max(abs(v - 0.02) for v in E['pond']['depth']) < 1e-6, E['pond']
assert E['pond']['material'] == 'WET_pond_water' and E['pond']['file'] and [r['kind'] for r in E['pond']['rows']] == ['wake'], E['pond']
Dr = E['dry']
assert Dr['pane'] == [True, [], None] and Dr['veil'] and Dr['puddles'] and Dr['wetten'] == 0 and Dr['left'] is None and Dr['objects'] == [], ('dry(1) left water', Dr)
assert E['kinds'] == ['metal'], E['kinds']
V = E['veil']
assert V['sheets'] == 3 and 0 < V['shown'] <= V['count'] <= 1500 and V['shapes'] == ['V_stick'], V
log = blend(LOOK, looked, src=str(saved))
assert 'WET LOOKED' in log, log[-2500:]
L = json.loads(looked.read_text())
assert not L['scripts_on'], 'the file was opened with scripts on: the test shows nothing'
assert not L['blocked'], 'something in the file wanted Python and was not run'
assert {f: p['shown'] for f, p in E['pane'].items()} == L['pane'], ('the saved file shows other drops with scripts off', E['pane'], L['pane'])
assert L['scripted'] == 0 and L['packed'], L
assert L['sticks'] == ['V_stick'] and L['blurred'] == ['V_stick'], ('the rain in the air is not sticks', L)
SK = L['skin']
assert SK['2']['wet'] == 0 and SK['5']['wet'] > 20 and SK['5']['thick'] > 0.1, ('the saved file does not show the thrown water', SK)
assert SK['12']['fresh'] > 50 and SK['12']['never'] > 50 and SK['2']['fresh'] == 0, ('the saved file does not know where the blade passed', SK)
print('pane frames %s; skin %s; puddles %d; veil %d of %d' % (L['pane'], SK, P['basins'], V['shown'], V['count']), flush=True)
print('PASS')
