# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Checks at the boundaries of a field, a camera path and a saved file (from the review of 3d326f6). CPU only."""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
sys.path.insert(0, str(tree / 'kit'))
from flora import scatter as s

failures = []


def check(name, ok, detail):
    print(name, 'PASS' if ok else 'FAIL', detail)
    if not ok:
        failures.append(name)


box = (0, 0, 60, 40)
G = s.Ground(lambda q: np.zeros(len(q)), bounds=box)
M = s.painted(np.full((2, 2), .1), (0, 0, 10, 10), outside=1)
a = s.Layer('patch', 2*M).points(G, box)['xy']
n = int((a > 10).any(1).sum())
check('map outside', abs(n - 4600) < 230, n)
try:
    one = s.Layer('single', s.painted(np.ones((1, 1)), (0, 0, 20, 20))).points(G, box)['xy']
    check('constant map', 320 < len(one) < 480 and (one <= 20).all(), len(one))
except IndexError as e:
    check('constant map', False, e)


class Straight:
    def locate(self, xy):
        return xy[:, 0], xy[:, 1]


at = s._At(np.array([[1., -.25], [1., .25]]), G, {})
for side, wrong in [('left', 0), ('right', 1)]:
    v = s.band(Straight(), [(0, 6, 1)], side=side, fade=2)(at)
    check(side + ' band', v[wrong] == 0 and v[1 - wrong] > 0, v)
pair = s.band(Straight(), [(0, 6, 1), (0, 6, 1)], fade=0)
check('overlap', pair.hi() >= pair(at).max() == 2, pair.hi())
P = s.plan(dict(layers={'fern': dict(rule=s.away(np.array([[10, 10, 0, 3], [35, 10, 0, 4]]), 1))}))
path = str(root / 'plan.json')
P.save(path)
try:
    a, b = [p._layers()['fern'].points(G, box)['h'] for p in (P, s.plan(path))]
    check('point exclusions in JSON', len(a) > 1000 and np.array_equal(a, b), (len(a), len(b)))
except ValueError as e:
    check('point exclusions in JSON', False, e)

# Low and high cameras on opposite sides of the skyline. Both lists must retain the tree.
hill = s.Ground(lambda xy: np.where((xy[:, 0] >= 60) & (xy[:, 0] <= 140), 20., 0.))
tree_at = dict(xy=np.array([[300., 0.]]), z=np.array([0.]), top=np.array([25.]), wide=np.array([25.]),
               u=np.array([.1]), v=np.array([.5]), lods=np.array([3]))
eyes, _ = s._eyes([np.array([[0., 0., 1.5]]), np.array([[0., 0., 80.]])], hill)
states = [int(s._keep(tree_at, e, None, hill, s._keeping({}))[0][0]) for e in (eyes, eyes[::-1], eyes[:1])]
check('all eyes', states == [0, 0, 3], states)

# The grid misses the gap between y=.1 and y=.9. The whole sightline is at y=.5.
bank = s.Ground(lambda xy: np.where((xy[:, 0] > 12) & (xy[:, 0] < 26) & (abs(xy[:, 1] - .5) > .4), 8., 0.))
small = dict(tree_at, xy=np.array([[40., .5]]), top=np.array([2.5]), wide=np.array([2.5]))
state = s._keep(small, np.array([[0., .5, 1.5]]), None, bank, s._keeping({}))[0]
check('clear sightline through bank', state[0] == 0, state)
# Centre in shadow, edge visible. At x=12..26 the line to y=1.25 is between y=0.375 and y=0.8125 through the gap.
edge = dict(small, xy=np.array([[40., 0.]]))
state = s._keep(edge, np.array([[0., 0., 1.5]]), None, bank, s._keeping({}))[0]
check('visible edge through bank', state[0] == 0, state)

# A wide low plant has no smaller horizontal extent when its height is varied.
A = dict(size=np.array([[1., 1., .94]]), co=np.array([[39., 0., 0.]]), src=np.array([0]),
         thin=np.array([0.]), id=np.array([0]))
info = dict(sources=[dict(height=.1, radius=.5, lods=[1])], size=[1., 1.])
status = s._apply_keep(A, info, np.array([[0., 0., .05]]), None, G, s._keeping(dict(full=1., terrain=False)))[1]
check('one metre wide at 39 m', status[0] == 0, status)

# Dense queries of a long path should not build a list of all pairs. Compare to brute force in small chunks.
r = np.random.default_rng(9)
pts = r.uniform(-5, 5, (1050, 3))
queries = r.uniform(-8, 8, (1200, 3))
for dim in (2, 3):
    x, y = queries[:, :dim], pts[:, :dim]
    want = np.array([np.linalg.norm(y - p, axis=1).min() for p in x])
    want[want >= 2] = np.inf
    check('nearest', np.allclose(s._nearest(x, y, 2), want, atol=1e-12, rtol=0), dim)

make = root / 'make.py'
make.write_text(r'''
import sys, bpy, json, numpy as np
kit, result, saved = sys.argv[-3:]
sys.path.insert(0, kit)
from flora import scatter as s
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
out = {}


def pyramid(name):
    m = bpy.data.meshes.new(name)
    m.from_pydata([(-.3,-.3,0),(.3,-.3,0),(.3,.3,0),(-.3,.3,0),(0,0,1)], [],
                  [(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)])
    ob = bpy.data.objects.new(name, m)
    sc.collection.objects.link(ob)
    return ob


flat = lambda q: np.zeros(len(q))
G = s.Ground(flat, bounds=(0, 0, 60, 40))
t = pyramid('plant')
g = pyramid('bank')
g.location = (15, 20, 6)
ground = s.Ground(g)
out['moved ground'] = bool(ground.sample([[15, 20]])[2][0])
g.location = (20, 20, 0)
g.scale = (10, 10, 1)
rule = s.exclude(g)
a = s.Layer('moss', 5*rule).points(G, G.bounds)['xy']
out['moved exclusion'] = int((np.abs(a - 20) < 3).all(1).sum())

old = pyramid('B_rock')
try:
    s.field('B_rock', [t], G, .03)
except ValueError:
    pass
out['unrelated mesh'] = len(old.data.polygons)

cam = bpy.data.objects.new('CAM_A', bpy.data.cameras.new('CAM_A'))
sc.collection.objects.link(cam)
for f, x in [(1, 0), (479, 0), (480, 50), (481, 0), (960, 0)]:
    cam.location = (x, 0, 1.5)
    cam.keyframe_insert('location', frame=f)
    cam.data.lens = 120 if x else 24
    cam.data.keyframe_insert('lens', frame=f)
sc.frame_set(81, subframe=.25)
for end in (250, 960):
    sc.frame_end = end
    E, l = s._eyes([cam], G)
    out['path %d' % end] = [float(E[:, 0].max()), round(l, 1), sc.frame_current, sc.frame_subframe]

p = s.plan(dict(seed=7, layers=dict(wood=dict(per_m2=.15, spacing=2.4), low=dict(per_m2=3, rule=s.away('wood', .6)))))
F = s.points(p.field('low', 'low', [t], G))
W = s.points(p.field('wood', 'wood', [pyramid('pine%d' % i) for i in range(16)], G))
gap = np.linalg.norm(F['co'][:, None, :2] - W['co'][:, :2], axis=-1) - .12*2.4*W['size'][:, 0]
out['plan clearance'] = float(gap.min())

H = s.Ground(flat, bounds=(-4., 10., 4., 12.))
# Reverse equally frequent references. Counts alone will still match.
other = pyramid('other')
test = s.field('test', [t, other], H, 3, seed=19)
pick = s.points(test)['pick']
assert len(pick) > 10 and 2 * pick.sum() == len(pick)
s._nodes(test, [[other], [t]], None)
try:
    s._verify(test, [[t], [other]], pick)
    out['swapped'] = False
except RuntimeError:
    out['swapped'] = True

def zone(name, z):
    return s.field(name, [t], H, 3, zone=z, layer='two', size=(1,1), turn=0, lean=0)
whole = zone('whole', None)
left = zone('west', ((-4,10),(0,12)))
right = zone('east', ((0,10),(4,12)))
out['twins'] = [s.repeats(fields, poses=[((0,-20,.5),(0,1,0),50)])['twins'] for fields in ([whole], [left,right])]
try:
    s.keep(whole, [])
except ValueError:
    pass
out['empty path retained'] = len(whole.data.vertices)

cam.animation_data_clear()
cam.data.animation_data_clear()
cam.data.type = 'ORTHO'
cam.location = (0, 10, 80)
cam.data.ortho_scale = 10
try:
    s.keep(left, cam)
except ValueError:
    pass
out['orthographic retained'] = len(left.data.vertices)
cam.data.type = 'PERSP'
sample = s._eyes
calls = []
def record(*args, **kw):
    calls.append(True)
    return sample(*args, **kw)
s._eyes = record
s.keep([left, right], [(0., 10., 1.)], terrain=False)
s._eyes = sample
out['samples'] = len(calls)
cam.location, cam.rotation_euler, cam.data.lens = (0, 0, 10), (0, 0, 0), 50
outside = s.field('offscreen', [t], G, 3, zone=((10, 0), (15, 3)))
out['looking straight down'] = s.repeats(outside, cam, frames=[1])['seen']

map_path = saved + '.png'
mask = np.zeros((4, 6, 3), np.uint8)
mask[:, :3] = 255
out['changed map'] = []
for image in [mask, 255 - mask]:
    s._png(map_path, image)
    xy = s.Layer('patch', s.painted(map_path, G.bounds)).points(G, G.bounds)['xy']
    out['changed map'].append(float(xy[:, 0].min()))

raw = s.field('raw', [t], G, 1, layer='diagnostic')
expected = s.keep(raw, [(0, 0, 1)])['raw']
fast = s.field('fast', [t], G, 1, layer='diagnostic', path=[(0, 0, 1)], cull=True, picture=saved + '-check.png')
info = json.loads(fast['scatter'])
out['picture counts'] = expected == {k: info[k] for k in expected}

u = pyramid('subdiv')
m = u.modifiers.new('Subdivide', 'SUBSURF')
m.levels = m.render_levels = 2
plant = s.field('subdivision', [u], G, .05)
u.name = 'renamed'
tri = []
for i in bpy.context.evaluated_depsgraph_get().object_instances:
    if i.is_instance and i.parent.name == plant.name:
        i.object.data.calc_loop_triangles()
        tri.append(len(i.object.data.loop_triangles))
R = s.report(plant, say=False)['total']
out['budget'] = [sum(tri), R['triangles'], tri[0], R['held_triangles']]

s.field('rocks', [dict(of=[t], foot=1.)], G, .025, spacing=3, size=(1,1))
bpy.ops.wm.save_as_mainfile(filepath=saved)
json.dump(out, open(result, 'w'))
''')
later = root / 'later.py'
later.write_text(r'''
import sys, bpy, json, numpy as np
kit, result = sys.argv[-2:]
sys.path.insert(0, kit)
from flora import scatter as s
t, w = bpy.data.objects['plant'], bpy.data.objects['rocks']
G = s.Ground(lambda q: np.zeros(len(q)), bounds=(0,0,60,40))
out = []
for ref in (w, 'rocks'):
    try:
        F = s.field('new', [t], G, 1.5*s.away(ref, .5))
        out.append(float(np.linalg.norm(s.points(F)['co'][:,None,:2] - s.points(w)['co'][:,:2], axis=-1).min()))
    except ValueError:
        out.append(-1)
json.dump(out, open(result, 'w'))
''')
result, saved = root / 'result.json', root / 'field.blend'
blend(str(make), tree / 'kit', result, saved)
a = json.loads(result.read_text())
for key, expected in [('moved ground', True), ('moved exclusion', 0), ('unrelated mesh', 5),
                      ('path 250', [50, 122.7, 81, .25]), ('path 960', [50, 122.7, 81, .25])]:      # 120 mm, judged by the frame's edge
    check(key, a[key] == expected, a[key])
check('plan clearance', a['plan clearance'] >= .6 - 1e-5, a['plan clearance'])
check('swapped references detected', a['swapped'], a['swapped'])
check('twins', a['twins'][0] == a['twins'][1] > 0, a['twins'])
check('empty path', a['empty path retained'] > 0, a['empty path retained'])
check('orthographic', a['orthographic retained'] > 0, a['orthographic retained'])
check('one path per call', a['samples'] == 1, a['samples'])
check('looking straight down', a['looking straight down'] == 0, a['looking straight down'])
check('changed map', a['changed map'][0] < 1 and a['changed map'][1] >= 24, a['changed map'])
check('picture counts', a['picture counts'], a['picture counts'])
u, v, w, z = a['budget']
check('budget', u == v > 0 and w == z > 0, a['budget'])
blend(str(later), tree / 'kit', result, src=str(saved))
gap = json.loads(result.read_text())
check('saved custom foot and field name', min(gap) > 1.49999 and gap[0] == gap[1], gap)
assert not failures, failures
print('PASS')
