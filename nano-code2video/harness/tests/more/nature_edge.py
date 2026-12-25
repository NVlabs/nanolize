# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The edge and the far side of a wood, twins on the ground, and keep for another module's fields (kit/flora/scatter.py).

Without Blender:
- the kinds of `edge` stand where they should (edge individuals up to `within` of the line, the others beyond), every
  edge thing is turned so that its open side looks at the line to within the degrees allowed and leans out towards
  it, the turns come in steps that differ, and a layer without an edge gives the same points as before;
- `depth` gives the metres of wood that close a sight line.
In Blender, on a CPU, nothing rendered:
- `twins` finds the pairs of one individual that stand turned alike and as large: metres apart for one individual
  placed unturned, far apart or none where eight are dealt out;
- `backing` makes walls on the outer sides of a wood only: none near the path, none outside the trees, more
  without a path than with one, and a second call replaces the first;
- `keep` takes an object of points that instances what another module made: what is beyond its reach or behind a
  bank goes, what is near and in sight stays, and Blender then shows exactly what was kept."""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

sys.path.insert(0, str(tree / 'kit'))
from flora import scatter  # noqa: E402


class Way:
    """A stand-in course: a straight line along x at y = 0 over flat ground."""
    length = 200.0

    def at(self, s):
        s = np.atleast_1d(np.asarray(s, np.float64))
        return np.column_stack([s, np.zeros(len(s)), np.zeros(len(s))]), None, None

    def locate(self, xy):
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        return np.clip(xy[:, 0], 0.0, self.length), xy[:, 1]

    def height(self, xy):
        return np.zeros(len(np.asarray(xy).reshape(-1, 2)))


C = Way()
G = scatter.Ground(C, bounds=(0.0, -60.0, 200.0, 60.0))
BOX = (0.0, -60.0, 200.0, 60.0)


def some(n):
    """Stand-ins for n individuals: all a layer needs of them without Blender is how large they are."""
    return [dict(name='t%d' % i, height=16.0, radius=2.0) for i in range(n)]


kinds = scatter.edge(C, 10.0, some(6), some(8), name='birch', spacing=2.0, start=3.0, fade=1.0, jitter=40.0, lean_out=4.0) + [
    dict(name='spruce', of=some(2), weight=1.0, spacing=2.0, where=scatter.band(C, [(8.0, 1e9, 1)]))]
L = scatter.Layer('wood', 0.08, kinds=kinds, seed=2, course=C)
P = L.points(G, BOX)
d = np.abs(P['xy'][:, 1])
e, i, o = P['kind'] == 0, P['kind'] == 1, P['kind'] == 2
assert e.sum() > 60 and i.sum() > 300 and o.sum() > 300, (e.sum(), i.sum(), o.sum())
assert d[e].min() > 2.0 and d[e].max() < 11.0 and d[i].min() > 9.0, (d[e].min(), d[e].max(), d[i].min())
assert np.isnan(P['yaw'][~e]).all() and (P['tip'][~e] == 0).all()
to = np.where(P['xy'][e, 1] > 0, -math.pi / 2, math.pi / 2)             # the way lies to the south of those north of it
off = np.degrees(np.abs((P['yaw'][e] - to + math.pi) % (2 * math.pi) - math.pi))
assert off.max() <= 40.0 + 1e-6 and off.std() > 5.0, (off.max(), off.std())
tip = np.degrees(P['tip'][e])
assert 2.0 - 1e-6 <= tip.min() and tip.max() <= 6.0 + 1e-6, (tip.min(), tip.max())
# as placed: the individual's +X (its open side) looks at the way, and its top hangs out towards it
rot, _ = scatter._turns(P['h'][e], P['normal'][e], 0.0, 360.0, 0.0, P['turn'][e], P['yaw'][e])
rot = scatter._tip(rot, P['out'][e], P['tip'][e])
w, x, y, z = rot.T
open_side_y = 2 * (x * y + w * z)                                        # the y of the turned +X
top_y = 2 * (y * z - w * x)                                              # the y of the turned +Z
south = np.where(P['xy'][e, 1] > 0, -1.0, 1.0)
assert (open_side_y * south > math.cos(math.radians(41.0))).all(), float((open_side_y * south).min())
assert (top_y * south > math.sin(math.radians(1.9))).all(), float((top_y * south).min())
step = np.floor(P['turn'][e] * 2).astype(int)                           # 40 degrees to each side: two steps that differ
assert set(step.tolist()) == {0, 1}, set(step.tolist())
gap = float(np.abs(P['turn'][e][step == 0][:, None] - P['turn'][e][step == 1][None, :]).min()) * 80.0     # degrees
assert gap >= 12.0, gap
plain = scatter.Layer('wood', 0.08, kinds=[dict(name='spruce', of=some(2), weight=1.0, spacing=2.0)], seed=2).points(G, BOX)
assert 'yaw' not in plain and 'tip' not in plain, sorted(plain)
print('edge: %d edge trees within %.1f to %.1f m of the way, %d of the same kind beyond %.1f m; each open side looks at the way to %.0f degrees, '
      'tops hang out %.1f to %.1f degrees; two steps of turn at least %.0f degrees apart' % (e.sum(), d[e].min(), d[e].max(), i.sum(), d[i].min(),
                                                                                      off.max(), tip.min(), tip.max(), gap))

mean, most = scatter.depth(0.048, 0.35, share=1.0 - math.exp(-1.0)), scatter.depth(0.048, 0.35)
assert abs(mean - 59.5) < 0.1 and abs(most - 274.1) < 0.2 and scatter.depth(0.096, 0.35) < 0.51 * most, (mean, most)
print('depth: 480 stems a hectare, 0.35 m wide, stop the mean sight line after %.0f m and 99 of 100 within %.0f m' % (mean, most))

MAKE = root / 'edge.py'
MAKE.write_text(r'''
import bpy, sys, json, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
from flora import scatter
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
out = {}


def f(xy):
    """Flat ground with a bank 5 m high along y = 20 that hides what is behind it from the path at y = 0."""
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    return 5.0 * np.exp(-((xy[:, 1] - 20.0) / 3.0) ** 2)


nx, ny = 121, 141
X, Y = np.meshgrid(np.linspace(0.0, 240.0, nx), np.linspace(-140.0, 140.0, ny))
V = np.column_stack([X.ravel(), Y.ravel(), f(np.column_stack([X.ravel(), Y.ravel()]))])
me = bpy.data.meshes.new('GROUND')
me.from_pydata(V.tolist(), [], [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)])
ground = bpy.data.objects.new('GROUND', me)
sc.collection.objects.link(ground)
src = bpy.data.collections.new('SRC')


def cone(name, r, h, n=8):
    t = np.arange(n) * 2 * math.pi / n
    m = bpy.data.meshes.new(name)
    m.from_pydata([(r * math.cos(v), r * math.sin(v), 0.0) for v in t] + [(0.0, 0.0, h)], [], [(i, (i + 1) % n, n) for i in range(n)])
    ob = bpy.data.objects.new(name, m)
    src.objects.link(ob)
    return ob


trees = [cone('tree%d' % i, 0.25 + 0.01 * i, 14.0 + 0.5 * i) for i in range(8)]
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam)
sc.camera = cam
for frame, x in ((1, 20.0), (48, 220.0)):
    cam.location = (x, 0.0, 1.5)
    cam.keyframe_insert('location', frame=frame)
sc.frame_start, sc.frame_end = 1, 48
G = scatter.Ground(ground)

# ---- twins on the ground
one = scatter.field('T_one', [trees[0]], G, 0.02, spacing=4.0, seed=5, turn=0.0, lean=0.0, size=(1.0, 1.0))
many = scatter.field('T_many', [(trees, 1)], G, 0.02, spacing=4.0, seed=5)
out['twins'] = [scatter.twins(one)['T_one'], scatter.twins(many)['T_many']]

# ---- the backing of a wood: trees from 6 m beside the path to 100 m
wood = scatter.field('T_wood', [(trees, 1)], G, 0.05 * scatter.exclude(((0.0, -6.0), (240.0, 6.0))), spacing=3.0, seed=3,
                     zone=((0.0, -100.0), (240.0, 100.0)))
W = scatter.points(wood)['co']
bk = scatter.backing('T_backing', wood, on=G, path=cam)
n1 = len(bk.data.polygons)
co = np.empty(len(bk.data.vertices) * 3, np.float32)
bk.data.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)
eyes = scatter._eyes(cam, G, 1.5, 2.0)[0]
near = min(float(np.hypot(eyes[:, 0] - x, eyes[:, 1] - y).min()) for x, y in co[::7, :2])
top = co[2::4, 2] - f(co[2::4, :2])
out['backing'] = dict(walls=n1, numbers=json.loads(bk['scatter_backing']), nearest_to_path=near,
                      inside=bool(((co[:, 0] > W[:, 0].min() - 10) & (co[:, 0] < W[:, 0].max() + 10) & (np.abs(co[:, 1]) < 100.0 + 1e-3)).all()),
                      far_side=float(np.abs(co[:, 1]).min()), top=[float(top.min()), float(top.max())], materials=len(bk.data.materials),
                      attributes=sorted(x.name for x in bk.data.attributes if x.name.startswith('back_')))
again = scatter.backing('T_backing', wood, on=G, path=cam)
out['backing']['again'] = [again.name, len(again.data.polygons), sum(1 for o in bpy.data.objects if o.name.startswith('T_backing'))]
allround = scatter.backing('T_backing_all', wood, on=G)
out['backing']['without_path'] = len(allround.data.polygons)
out['backing']['none'] = scatter.backing('T_none', scatter.field('T_low', [cone('low', 0.2, 1.0)], G, 0.05, seed=1), on=G) is None

# ---- keep for a field another module made: its own node tree picking from a collection
theirs = bpy.data.collections.new('THEIRS')
for k, h in enumerate((0.7, 0.8)):
    ob = cone('theirs%d' % k, 0.3, h, 6)
    src.objects.unlink(ob)
    theirs.objects.link(ob)
rows = [(-5.0, 20), (26.0, 20), (-60.0, 20)]                # in sight; behind the bank; beyond the reach of things this small
pts = [(20.0 + 10.0 * k, y, float(f([[20.0 + 10.0 * k, y]])[0])) for y, n in rows for k in range(n)]
fm = bpy.data.meshes.new('FOREIGN')
fm.from_pydata(pts, [], [])
fm.attributes.new('idx', 'INT', 'POINT').data.foreach_set('value', [k % 2 for k in range(len(pts))])
fm.attributes.new('scl', 'FLOAT', 'POINT').data.foreach_set('value', [1.0 + 0.01 * k for k in range(len(pts))])
foreign = bpy.data.objects.new('FOREIGN', fm)
sc.collection.objects.link(foreign)
ng = bpy.data.node_groups.new('FOREIGN', 'GeometryNodeTree')
ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
gi, go, io, ci, na = [ng.nodes.new(t) for t in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeInstanceOnPoints', 'GeometryNodeCollectionInfo',
                                                'GeometryNodeInputNamedAttribute')]
ci.inputs['Collection'].default_value = theirs
ci.inputs['Separate Children'].default_value = True
ci.inputs['Reset Children'].default_value = True
na.data_type = 'INT'
na.inputs['Name'].default_value = 'idx'
io.inputs['Pick Instance'].default_value = True
ng.links.new(gi.outputs[0], io.inputs['Points'])
ng.links.new(ci.outputs[0], io.inputs['Instance'])
ng.links.new(na.outputs['Attribute'], io.inputs['Instance Index'])
ng.links.new(io.outputs[0], go.inputs[0])
foreign.modifiers.new('theirs', 'NODES').node_group = ng
try:
    scatter.keep(foreign, cam)
    out['refused'] = ''
except ValueError as e:
    out['refused'] = str(e)
res = scatter.keep(foreign, cam, on=G)
out['foreign'] = res['FOREIGN']
left = np.empty(len(foreign.data.vertices) * 3, np.float32)
foreign.data.vertices.foreach_get('co', left)
out['foreign_y'] = sorted(set(np.round(left.reshape(-1, 3)[:, 1], 1).tolist()))
scl = np.empty(len(foreign.data.vertices), np.float32)
foreign.data.attributes['scl'].data.foreach_get('value', scl)
out['foreign_scl'] = [float(scl.min()), float(scl.max())]
geo = foreign.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()     # held: its parts go when it goes
pc = geo.instances_pointcloud()
out['foreign_shown'] = len(pc.points) if pc is not None else 0
out['left_behind'] = [len([s for s in bpy.data.scenes]), sum(1 for g in bpy.data.node_groups if g.name.startswith('SCATTER_probe')),
                      sum(1 for o in bpy.data.objects if o.name.startswith('SCATTER_probe'))]

# ---- nothing is deleted: a field is made whole, keep hides for one path and decides again for another
tufts = [cone('tuft%d' % i, 0.2, 0.4 + 0.02 * i, 5) for i in range(3)]
whole = scatter.field('T_whole', [tufts], G, 0.5, seed=4, path=cam, zone=((10.0, -30.0), (230.0, 120.0)))
made = json.loads(whole['scatter'])['made']
ids = lambda: set(scatter.points(whole)['id'].tolist())


def shown_near(x, y, r=8.0):
    co = scatter.points(whole)['co']
    return int((np.hypot(co[:, 0] - x, co[:, 1] - y) < r).sum())


def placed(ob):
    geo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
    pc = geo.instances_pointcloud()
    return len(pc.points) if pc is not None else 0


w = dict(made=made, shown_at_first=len(ids()), culled_at_first=json.loads(whole['scatter'])['culled'], placed_at_first=placed(whole))
sc.frame_end = 10                                           # a region is built while the scene's range is still short
r1 = scatter.keep(whole, cam)['T_whole']
first = ids()
w.update(kept=r1['kept'], placed=placed(whole), far_end=shown_near(215.0, 0.0), held=len(scatter.points(whole, whole=True)['co']),
         aside_before=shown_near(215.0, 95.0), stale0=scatter.check(cam, of=whole, again=False))
cam.location = (220.0, 100.0, 1.5)                          # the shot's author moves the camera's last key
cam.keyframe_insert('location', frame=48)
w['stale1'] = scatter.check(cam, of=whole, again=False)
w['redone'] = scatter.check(cam, of=[whole])
w.update(stale2=scatter.check(cam, of=whole, again=False), aside_after=shown_near(215.0, 95.0), held_after=len(scatter.points(whole, whole=True)['co']),
         placed_after=placed(whole))
cam.location = (220.0, 0.0, 1.5)
cam.keyframe_insert('location', frame=48)
scatter.keep(whole, cam)
w['same_again'] = ids() == first
try:
    scatter.keep(whole, [])
    w['empty'] = ''
except ValueError as e:
    w['empty'] = str(e)
cam.data.lens = 100.0                                       # a long lens sees small things further away
w['long_lens'] = scatter.keep(whole, cam)['T_whole']['kept']
cam.data.lens = 24.0
w['all'] = scatter.check(cam)                               # every field of the scene, another module's too
w['all_after'] = scatter.check(cam, again=False)
cd = bpy.data.cameras.new('LENS')
cd.lens, cd.sensor_width = 24.0, 36.0
w['lens'] = [scatter._lens_of(cd)]
cd.lens = 10.4
w['lens'].append(scatter._lens_of(cd))
try:
    cd.type = 'PANO'
    cd.panorama_type = 'FISHEYE_EQUISOLID'
    cd.fisheye_fov = 2.6
    w['lens'].append(scatter._lens_of(cd))
except Exception as e:                                      # noqa: BLE001
    w['lens'].append(str(e))
cd.type = 'ORTHO'
try:
    scatter._lens_of(cd)
    w['ortho'] = ''
except ValueError as e:
    w['ortho'] = str(e)
out['whole'] = w


# ---- a course's road and standing water are left out without being asked
class Lane:
    kinds = ['asphalt', 'grass', 'forest']

    def height(self, xy):
        return f(xy)

    def kind(self, xy):
        y = np.asarray(xy, np.float64).reshape(-1, 2)[:, 1]
        return np.where(np.abs(y + 80.0) < 2.0, 0, np.where(np.abs(y + 80.0) < 6.0, 1, 2))

    def water(self, xy):
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        return np.where(np.hypot(xy[:, 0] - 100.0, xy[:, 1] + 95.0) < 4.0, 0.05, 0.0)


def lane_counts(ob):
    co = scatter.points(ob)['co']
    return [len(co), int((np.abs(co[:, 1] + 80.0) < 2.0).sum()), int((np.hypot(co[:, 0] - 100.0, co[:, 1] + 95.0) < 4.0).sum())]


box = ((60.0, -110.0), (140.0, -60.0))
out['lane'] = dict(course=lane_counts(scatter.field('T_lane', [tufts], G, 0.5, seed=6, course=Lane(), zone=box)),
                   anywhere=lane_counts(scatter.field('T_lane_all', [tufts], G, 0.5, seed=6, course=Lane(), zone=box, land=False)))
rm = bpy.data.meshes.new('ROAD')
rm.from_pydata([(50.0, -82.0, 0.0), (150.0, -82.0, 0.0), (150.0, -78.0, 0.0), (50.0, -78.0, 0.0)], [], [(0, 1, 2, 3)])
road = bpy.data.objects.new('ROAD', rm)
road['part'] = 'road'
sc.collection.objects.link(road)
G2 = scatter.Ground([ground, road])
out['lane']['by_part'] = lane_counts(scatter.field('T_part', [tufts], G2, 0.5, seed=6, zone=box))

# ---- a field that is taken out again (a region that failed) leaves nothing hidden
pm = bpy.data.meshes.new('PROP')
pm.from_pydata([(-.3, -.3, 0.0), (.3, -.3, 0.0), (0.0, .3, 0.0), (0.0, 0.0, 0.8)], [], [(0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3)])
prop = bpy.data.objects.new('PROP', pm)
sc.collection.objects.link(prop)
small = ((60.0, -110.0), (80.0, -100.0))
gone = scatter.field('T_gone', [prop], G, 0.2, seed=6, zone=small)
stays = scatter.field('T_stays', [prop], G, 0.2, seed=7, zone=small)
hid = [bool(prop.hide_render), bool(prop.hide_viewport)]
stays.name = 'T_renamed'                                        # a builder may rename what it made
bpy.data.objects.remove(gone)
scatter.fields()
held = [bool(prop.hide_render), bool(prop.hide_viewport)]         # another field still instances it
bpy.data.objects.remove(stays)
scatter.fields()
out['prop'] = dict(hid=hid, held=held, shown=[bool(prop.hide_render), bool(prop.hide_viewport)])
json.dump(out, open(a[1], 'w'))
''')

numbers = root / 'edge.json'
blend(str(MAKE), tree / 'kit', numbers)
o = json.loads(numbers.read_text())

one, many = o['twins']
assert one['things'] > 100 and one['pairs'] > 100 and one['nearest_m'] < 8.0, one
assert many['things'] > 100 and (many['nearest_m'] is None or many['nearest_m'] > 3.0 * one['nearest_m']) and many['pairs'] < 0.05 * one['pairs'], many
print('twins on the ground: one individual unturned %d pairs, the nearest %.1f m apart; eight dealt out %d pairs, the nearest %s m apart'
      % (one['pairs'], one['nearest_m'], many['pairs'], many['nearest_m']))

b = o['backing']
n = b['numbers']
assert b['walls'] > 20 and b['materials'] == 1 and b['attributes'] == ['back_far', 'back_v'], b
assert b['nearest_to_path'] > 25.0 and b['far_side'] > 25.0 and b['inside'], b          # no wall near the path, none outside the trees
assert 0.3 * n['height'] < b['top'][0] and b['top'][1] < 1.3 * n['height'] and 5.0 < n['height'] < 12.0, (b['top'], n)
assert b['again'] == ['T_backing', b['walls'], 1] and b['without_path'] > b['walls'] and b['none'], b
assert abs(n['close_m'] - scatter.depth(n['stems_m2'], n['stem_m'])) < 0.005 * n['close_m'] and n['mean_m'] < n['close_m'], n
print('backing: %d walls in %d rows, %.1f m high, none within %.0f m of the path, all inside the wood; %d without a path; the same again on a '
      'second call; the wood itself closes a sight line after %.0f m in the mean' % (b['walls'], n['rows'], n['height'], b['nearest_to_path'],
                                                                                  b['without_path'], n['mean_m']))

k = o['foreign']
assert 'by another module' in o['refused'], o['refused']
assert k['kept'] == 20 and k['hidden'] == 20 and k['beyond'] == 20 and k['thinned'] == 0, k
assert o['foreign_y'] == [-5.0] and o['foreign_shown'] == 20 and o['foreign_scl'][0] == 1.0 and o['foreign_scl'][1] < 1.2, (o['foreign_y'], o['foreign_shown'])
assert o['left_behind'] == [1, 0, 0], o['left_behind']
print('keep on another module\'s field: of 60 instances 20 stay (in sight), 20 behind the bank and 20 beyond their reach go; Blender shows %d, '
      'their other numbers stay with them; nothing of the questions to the ground is left in the file' % o['foreign_shown'])
w = o['whole']
assert w['made'] > 5000 and w['shown_at_first'] == w['made'] == w['placed_at_first'] and not w['culled_at_first'], w     # a region culls nothing
assert 0 < w['kept'] < 0.5 * w['made'] and w['placed'] == w['kept'] and w['held'] == w['made'], w            # keep hides, the file holds all
assert w['far_end'] > 0 and w['stale0'] == [], w                 # the keys beyond the scene's range count: the shot's end is not bare
assert w['aside_before'] == 0 and w['stale1'] == ['T_whole'] and w['redone'] == ['T_whole'] and w['stale2'] == [], w
assert w['aside_after'] > 0 and w['held_after'] == w['made'] and w['same_again'], w     # what the first path hid came back; and the way back
assert 'finite positions' in w['empty'] or 'path' in w['empty'], w['empty']
assert w['long_lens'] > 1.2 * w['kept'] and 'T_whole' in w['all'] and len(w['all']) > 3 and w['all_after'] == [], w
assert abs(w['lens'][0] - 37.5) < 0.1 and 40.0 < w['lens'][1] < 43.0 and 'perspective' in w['ortho'], (w['lens'], w['ortho'])
assert isinstance(w['lens'][2], str) or abs(w['lens'][2] - 36.0 / 2.6) < 0.01, w['lens']
print('nothing deleted: a field of %d things is made whole and places them all; keep for a path of 48 frames in a scene that ends at frame 10 '
      'places %d, the far end not bare; the camera\'s last key moved: check names the field, keeps again, %d things stand where none were, '
      'the file still holds %d; the first path again gives the first set; an empty path is refused; a 100 mm lens keeps %d'
      % (w['made'], w['kept'], w['aside_after'], w['held_after'], w['long_lens']))
l = o['lane']
assert l['course'][0] > 500 and l['course'][1] == 0 and l['course'][2] == 0 and l['anywhere'][1] > 50 and l['anywhere'][2] > 5, l
assert l['by_part'][0] > 500 and l['by_part'][1] == 0, l
print('one ground: on a course %d things, none on its road, none in its water (land=False: %d and %d there); on ground objects with '
      'ob["part"] none on the road part either' % (l['course'][0], l['anywhere'][1], l['anywhere'][2]))
p = o['prop']
assert p['hid'] == [True, True] and p['held'] == [True, True] and p['shown'] == [False, False], p
print('a prop that two fields instance is hidden; one field taken out: still hidden; both gone: it shows again')
print('PASS')
