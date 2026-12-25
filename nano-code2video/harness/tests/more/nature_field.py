# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Fields of nature as Blender holds them (kit/flora/scatter.py), on a CPU, nothing rendered.

A field is one object of points with one Geometry Nodes modifier; what it shows must be what was asked, what the
budget says must be what Blender makes of it, and the saved file must need no Python. In Blender:

- a ground that is a mesh is read as the surface it is, and every thing stands on it;
- nothing stands in an exclusion, things with a spacing keep it, Blender places the sources that were picked;
- the instances and triangles `report` gives are what Blender counts in the evaluated geometry (within 20 %),
  also for a thing made of several objects, and `report()` counts an instancing object that is not scatter's;
- two builders who grow one layer in two zones, in either order, get exactly the layer grown at once;
- `keep` afterwards keeps what a field made with the path at once keeps, and of what it drops within the full
  reach nothing is in sight: every such thing is checked with rays against the ground mesh from every eye;
- levels of detail follow the distances an individual brings, the check picture is written, `repeats` tells one
  individual placed unturned from eight placed turned, `tint` puts its nodes into a material;
- the saved file, opened with Python off, has no text, no driver and no script node, and shows the same counts."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'field.py'
MAKE.write_text(r'''
import bpy, sys, json, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
from flora import scatter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
out = {}


def f(xy):
    """The ground: gentle relief, a slow rise, and a bank 5 m high beside the path that hides what is behind it."""
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    return 0.8 * np.sin(xy[:, 0] / 9.0) * np.cos(xy[:, 1] / 7.0) + 5.0 * np.exp(-((xy[:, 1] - 9.0) / 3.0) ** 2) + 0.02 * xy[:, 0]


nx = ny = 161
X, Y = np.meshgrid(np.linspace(0.0, 80.0, nx), np.linspace(-30.0, 50.0, ny))
V = np.column_stack([X.ravel(), Y.ravel(), f(np.column_stack([X.ravel(), Y.ravel()]))])
me = bpy.data.meshes.new('GROUND')
me.from_pydata(V.tolist(), [], [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)])
ground = bpy.data.objects.new('GROUND', me)
sc.collection.objects.link(ground)
src = bpy.data.collections.new('SRC')                    # linked to no scene, as the makers of plants keep theirs


def cone(name, r, h, n, z0=0.0, into=None):
    t = np.arange(n) * 2 * math.pi / n
    m = bpy.data.meshes.new(name)
    m.from_pydata([(r * math.cos(v), r * math.sin(v), z0) for v in t] + [(0.0, 0.0, z0 + h)], [],
                  [(i, (i + 1) % n, n) for i in range(n)] + [tuple(range(n - 1, -1, -1))])
    ob = bpy.data.objects.new(name, m)
    (into or src).objects.link(ob)
    return ob


def three(name, r, h, into=None):
    return scatter.source(cone(name + '_0', r, h, 48, 0.0, into), cone(name + '_1', r, h, 12, 0.0, into), cone(name + '_2', r, h, 4, 0.0, into))


here = sc.collection                                     # the trees and the thing of two objects stand in the scene itself
trees = [three('tree%d' % i, 1.0 + 0.1 * i, 7.0 + 0.3 * i, here) for i in range(8)]
tufts = [three('tuft%d' % i, 0.25, 0.4 + 0.02 * i) for i in range(6)]
two = scatter.source([cone('trunk_0', 0.2, 3.0, 16, 0.0, here), cone('crown_0', 1.0, 3.0, 16, 3.0, here)],
                     [cone('trunk_1', 0.2, 3.0, 4, 0.0, here), cone('crown_1', 1.0, 3.0, 4, 3.0, here)])
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 24.0
for frame, x in ((1, 5.0), (48, 75.0)):
    cam.location = (x, 0.0, float(f([[x, 0.0]])[0]) + 1.5)
    cam.rotation_euler = (math.radians(90), 0.0, math.radians(-90))
    cam.keyframe_insert('location', frame=frame)
sc.frame_start, sc.frame_end = 1, 48
G = scatter.Ground(ground)

# ---- the ground as it is
r = np.random.default_rng(1)
q = np.column_stack([r.uniform(1, 79, 4000), r.uniform(-29, 49, 4000)])
z, n, ok = G.sample(q)
e = 0.01
slope = np.column_stack([-(f(q + (e, 0)) - f(q - (e, 0))) / (2 * e), -(f(q + (0, e)) - f(q - (0, e))) / (2 * e), np.ones(len(q))])
slope /= np.linalg.norm(slope, axis=1)[:, None]
out['ground'] = dict(err=float(np.abs(z - f(q)).max()), ok=bool(ok.all()), outside=G.sample(np.array([[-5.0, 0.0], [100.0, 0.0]]))[2].tolist(),
                     normal=float(np.median(np.degrees(np.arccos(np.clip((n * slope).sum(1), -1, 1))))))

# ---- fields
box = ((30, -25), (45, -10))
wood_rule = 0.08 * scatter.slope(30, 45) * scatter.exclude(box, margin=1.0)
wood = scatter.field('T_wood', [(trees, 1)], G, wood_rule, spacing=2.5, seed=3, path=cam, cull=True, align=0.0, picture=a[2])
tuft_rule = 3.0 * scatter.gather(wood, 3.0, 1.0) * scatter.away(wood, 0.4) * scatter.noise(12, 3)
grass = scatter.field('T_tufts', [tufts], G, tuft_rule, seed=3, path=cam, cull=True, reach=80.0, align=1.0, sink=0.02)
parts = scatter.field('T_parts', [two], G, 0.01, spacing=4.0, seed=4, path=cam, cull=True)
W, T = scatter.points(wood), scatter.points(grass)
out['on_ground'] = float(np.abs(T['co'][:, 2] + 0.02 * T['scale'][:, 0] / T['grow'] - f(T['co'][:, :2])).max())
x, y = W['co'][:, 0], W['co'][:, 1]
out['in_exclusion'] = int(((x > 29) & (x < 46) & (y > -26) & (y < -9)).sum())
out['beside_exclusion'] = int(((x > 20) & (x < 55) & (y > -30) & (y < 0)).sum())
size = W['scale'][:, 0] / W['grow']
i, j = scatter._pairs(W['co'][:, :2], W['co'][:, :2], 2.5 * 1.25)
m = i != j
out['spacing_short'] = float((np.linalg.norm(W['co'][i[m], :2] - W['co'][j[m], :2], axis=1) - 1.25 * (size[i[m]] + size[j[m]])).min())
i, j = scatter._pairs(T['co'][:, :2], W['co'][:, :2], 3.0)
out['tuft_to_trunk'] = float((np.linalg.norm(T['co'][i, :2] - W['co'][j, :2], axis=1) - 0.12 * 2.5 * size[j]).min())
fields = [wood, grass, parts]
R, M = scatter.report(fields, say=False), scatter.measure(fields)
out['report'] = {row['name']: [row['instances'], row['triangles'], M['fields'][row['name']]['instances'], M['fields'][row['name']]['triangles'], row['lods']]
                 for row in R['fields']}
out['total'] = [R['total']['instances'], R['total']['triangles'], M['instances'], M['triangles'], R['total']['gpu_gb'], R['total']['held_triangles']]
out['parts_sources'] = sorted(M['fields']['T_parts']['by_source'])
out['hidden_sources'] = [all(o.hide_render and o.hide_viewport for o in here.objects if o.name.startswith(('tree', 'trunk', 'crown'))),
                         any(o.hide_render or o.hide_viewport for o in src.objects)]
dg = bpy.context.evaluated_depsgraph_get()
shown = {}
for i in dg.object_instances:
    if i.is_instance and i.parent is not None and i.parent.name in ('T_parts', 'T_wood'):
        shown.setdefault(i.parent.name, set()).add(i.object.name.split('_')[0].rstrip('0123456789'))
out['parts_shown'] = {k: sorted(v) for k, v in shown.items()}

# ---- two builders, one layer, either order
def rows(*obs):
    A = [scatter.points(o) for o in obs]
    K = np.concatenate([np.column_stack([p['co'], p['pick'], p['scale'], p['rot'], p['tint']]) for p in A])
    return K[np.lexsort(K.T[::-1])]


west, east = ((0, -30), (40, 50)), ((40, -30), (80, 50))


def grow(tag, zone, rule=wood_rule, what=None, **kw):
    return scatter.field('Z_' + tag, what or [(trees, 1)], G, rule, zone=zone, layer=kw.pop('layer', 'wood'), seed=9, path=cam, cull=True, align=0.0, **kw)


whole = rows(grow('whole', None, spacing=2.5))
first = rows(grow('w', west, spacing=2.5), grow('e', east, spacing=2.5))
second = rows(grow('e', east, spacing=2.5), grow('w', west, spacing=2.5))
out['zones'] = dict(whole=len(whole), parts=len(first), same=bool(first.shape == whole.shape and np.array_equal(first, whole)),
                    order=bool(np.array_equal(first, second)), west=len(scatter.points(bpy.data.objects['Z_w'])['co']))
under_rule = 2.0 * scatter.gather('Z_whole', 3.0, 1.0) * scatter.away('Z_whole', 0.4)
gw = rows(grow('gw', None, under_rule, [tufts], layer='low', reach=80.0))
g2 = rows(grow('g1', east, under_rule, [tufts], layer='low', reach=80.0), grow('g0', west, under_rule, [tufts], layer='low', reach=80.0))
out['zones_low'] = dict(whole=len(gw), same=bool(gw.shape == g2.shape and np.array_equal(gw, g2)))
if not out['zones_low']['same']:                          # say what differs: which things, or which of their numbers
    ka, kb = [{tuple(np.round(r[:2], 3)): r for r in K} for K in (gw, g2)]
    both = [k for k in ka if k in kb]
    cols = dict(z=[2], pick=[3], scale=[4, 5, 6], rot=[7, 8, 9, 10], tint=[11])
    only_a = [k for k in ka if k not in kb]
    out['zones_low'].update(parts=len(g2), only_whole=len(only_a), only_parts=len(kb) - len(both), where=[list(map(float, k)) for k in only_a[:12]],
                            differ={n: int(sum(1 for k in both if not np.array_equal(ka[k][c], kb[k][c]))) for n, c in cols.items()})

# ---- keep afterwards: the same as with the path at once; what it drops within the full reach is out of sight
raw = scatter.field('T_raw', [tufts], G, tuft_rule, seed=3, layer='T_tufts', align=1.0, sink=0.02)
before = scatter.points(raw)
res = scatter.keep(raw, cam, reach=80.0)
out['keep'] = res['T_raw']
out['keep_same'] = bool(np.array_equal(rows(raw), rows(grass)))
again = rows(raw)
scatter.keep(raw, cam, reach=80.0)
out['keep_twice'] = bool(np.array_equal(rows(raw), again))
kept = set(map(tuple, np.round(scatter.points(raw)['co'], 4).tolist()))
eyes = scatter._eyes(cam, G, 1.5, 2.0)[0]
info = json.loads(raw['scatter'])
hgt = np.array([s['height'] for s in info['sources']])[before['src']] * before['scale'][:, 2]
# Instance scale can stretch height independently of the two horizontal axes.
diameter = np.array([2 * s['radius'] for s in info['sources']])[before['src']] * before['scale'][:, 0]
wide = np.maximum(hgt, diameter)
reach = np.clip(80.0 * wide, 12.0, 1000.0)
bvh = BVHTree.FromObject(ground, bpy.context.evaluated_depsgraph_get())
checked = seen = 0
for k in range(len(hgt)):
    co = before['co'][k]
    if tuple(np.round(co, 4).tolist()) in kept:
        continue
    d = np.linalg.norm(eyes - (co + (0.0, 0.0, 0.5 * hgt[k])), axis=1)
    if d.min() >= 0.5 * reach[k] * 0.999:
        continue                                          # beyond the full reach a thing may be thinned
    checked += 1
    top = Vector(co) + Vector((0.0, 0.0, hgt[k]))
    for E in eyes[d < reach[k]]:
        way = top - Vector(E)
        hit = bvh.ray_cast(Vector(E), way.normalized(), way.length)
        if hit[0] is None or hit[3] > way.length - 0.02:
            seen += 1
            break
out['dropped_in_reach'] = [checked, seen]
out['eyes'] = len(eyes)

# ---- levels by the distances an individual brings
own = [dict(three('own%d' % i, 0.5, 2.0), reach_m=[0.0, 8.0, 20.0]) for i in range(3)]
far = scatter.points(scatter.field('T_own', [own], G, 0.3, seed=2, path=cam, cull=True, size=(0.8, 1.25)))
s = far['scale'][:, 2] / far['grow']
out['own'] = dict(n=len(s), levels=np.bincount(far['lod'], minlength=3).tolist(),
                  near_ok=bool((far['lod'][far['near'] < 8.0 * s * 0.8] == 0).all()), far_ok=bool((far['lod'][far['near'] > 20.0 * s * 1.3] == 2).all()))       # 1 / 0.85 of the dither, 1.07 of the 24 mm lens's edge

# ---- repetition, colour, an instancing object of someone else
one = scatter.field('T_one', [trees[0]], G, 0.05, spacing=2.5, seed=5, turn=0.0, lean=0.0, size=(1.0, 1.0), path=cam, cull=True)
many = scatter.field('T_many', [(trees, 1)], G, 0.05, spacing=2.5, seed=5, path=cam, cull=True)
pose = [((5.0, 0.0, 2.0), (1.0, 0.0, 0.0), 24.0)]
out['repeats'] = [scatter.repeats([o], poses=pose) for o in (one, many)]
mat = bpy.data.materials.new('LEAF')
mat.use_nodes = True
scatter.tint(mat)
tint = scatter.points(grass)['tint']
out['tint'] = dict(nodes=[n.attribute_type + ':' + n.attribute_name for n in mat.node_tree.nodes if n.type == 'ATTRIBUTE'],
                   linked=mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].is_linked, lo=float(tint.min()), hi=float(tint.max()), sd=float(tint.std()))
fm = bpy.data.meshes.new('FOREIGN')
fm.from_pydata([(float(i), 45.0, 0.0) for i in range(10)], [], [])
foreign = bpy.data.objects.new('FOREIGN', fm)
sc.collection.objects.link(foreign)
ng = bpy.data.node_groups.new('FOREIGN', 'GeometryNodeTree')
ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
gi, go, io, oi = [ng.nodes.new(t) for t in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeInstanceOnPoints', 'GeometryNodeObjectInfo')]
oi.inputs['Object'].default_value = cone('theirs', 0.3, 0.5, 6)
ng.links.new(gi.outputs[0], io.inputs['Points'])
ng.links.new(oi.outputs['Geometry'], io.inputs['Instance'])
ng.links.new(io.outputs[0], go.inputs[0])
foreign.modifiers.new('theirs', 'NODES').node_group = ng
every = scatter.report(say=False)
out['every'] = {row['name']: row['instances'] for row in every['fields']}
out['every_total'] = every['total']['instances']
big = scatter.report([raw], instances=100, say=False)
out['warnings'] = big['warnings']
bpy.ops.wm.save_as_mainfile(filepath=a[1])
json.dump(out, open(a[3], 'w'))
''')

LOOK = root / 'look.py'
LOOK.write_text(r'''
import bpy, sys, json
a = sys.argv[sys.argv.index('--') + 1:]
out = dict(texts=len(bpy.data.texts), drivers=0, scripts=0, counts={}, later={})
for o in list(bpy.data.objects) + list(bpy.data.node_groups) + list(bpy.data.meshes) + list(bpy.data.materials):
    if o.animation_data is not None:
        out['drivers'] += len(o.animation_data.drivers)
for g in bpy.data.node_groups:
    out['scripts'] += sum(1 for n in g.nodes if 'Script' in n.bl_idname)


def count(into):
    dg = bpy.context.evaluated_depsgraph_get()
    for name in a[2:]:
        geo = bpy.data.objects[name].evaluated_get(dg).evaluated_geometry()     # held: its parts go when it goes
        pc = geo.instances_pointcloud()
        into[name] = len(pc.points) if pc is not None else 0


count(out['counts'])
bpy.context.scene.frame_set(30)
count(out['later'])
out['use_scripts'] = bool(bpy.app.autoexec_fail) or bool(bpy.context.preferences.filepaths.use_scripts_auto_execute)
# another session works on the file: the budget is read from it, and keep finds the ground the field names
sys.path.insert(0, a[1])
from flora import scatter
out['report'] = scatter.report(say=False)['total']['instances']
raw, cam = bpy.data.objects['T_raw'], bpy.data.objects['CAM']
try:
    scatter.keep(raw, cam, reach=80.0)
    out['refused'] = ''
except ValueError as e:
    out['refused'] = str(e)
before = len(scatter.points(raw)['co'])
scatter.keep(raw, cam, on=bpy.data.objects['GROUND'], reach=80.0)
out['keep_later'] = [before, len(scatter.points(raw)['co']), len(raw.data.vertices)]
# and a new field keeps away from a field the file came with: from its things, not from the box around them
import numpy as np
wood = bpy.data.objects['T_wood']
new = scatter.field('L_new', [bpy.data.objects['tuft0_0']], bpy.data.objects['GROUND'], 0.5 * scatter.away(wood, 1.0), seed=1)
W, P = scatter.points(wood), scatter.points(new)
i, j = scatter._pairs(P['co'][:, :2], W['co'][:, :2], 3.0)
d = np.linalg.norm(P['co'][i, :2] - W['co'][j, :2], axis=1) - 0.12 * 2.5 * W['size'][j, 0]
out['later_field'] = [len(P['co']), float(d.min())]
json.dump(out, open(a[0], 'w'))
''')

blend_file, picture, numbers, looked = root / 'nature.blend', root / 'above.png', root / 'numbers.json', root / 'looked.json'
log = blend(str(MAKE), tree / 'kit', blend_file, picture, numbers)
o = json.loads(numbers.read_text())

g = o['ground']
assert g['ok'] and g['outside'] == [False, False] and g['err'] < 0.06 and g['normal'] < 3.0, g     # the faces of a mesh are flat: the median
assert o['on_ground'] < 0.07, o['on_ground']
print('a mesh ground is read to %.3f m, its normals to %.1f degrees in the median; every thing stands on it (%.3f m)' % (g['err'], g['normal'], o['on_ground']))

assert o['in_exclusion'] == 0 and o['beside_exclusion'] > 20, (o['in_exclusion'], o['beside_exclusion'])
assert o['spacing_short'] >= -1e-4, o['spacing_short']
assert o['tuft_to_trunk'] > 0.4 - 1e-4, o['tuft_to_trunk']
print('nothing in the exclusion (%d trees beside it); spacing kept (%.3f m to spare); tufts keep %.2f m from a trunk'
      % (o['beside_exclusion'], o['spacing_short'], o['tuft_to_trunk']))

for name, (ri, rt, mi, mt, lods) in o['report'].items():
    assert ri > 20 and mi > 0 and abs(ri / mi - 1) < 0.2 and abs(rt / mt - 1) < 0.2, (name, ri, rt, mi, mt)
assert sum(1 for v in o['report']['T_tufts'][4] if v > 0) >= 2, o['report']['T_tufts']
ri, rt, mi, mt, gpu, held = o['total']
assert abs(ri / mi - 1) < 0.2 and abs(rt / mt - 1) < 0.2 and gpu > 1.0 and held > 0, o['total']
assert o['parts_sources'] and all(n.startswith('T_parts_src') for n in o['parts_sources']), o['parts_sources']
assert o['hidden_sources'] == [True, False], o['hidden_sources']        # hidden where they stand in the scene, left alone elsewhere
assert o['parts_shown'] == {'T_parts': ['crown', 'trunk'], 'T_wood': ['tree']}, o['parts_shown']    # hidden sources are still placed
print('report against Blender: %d and %d instances, %d and %d triangles; a thing of two objects is placed as one (%s)'
      % (ri, mi, rt, mt, ', '.join(o['parts_sources'])))

z = o['zones']
assert z['same'] and z['order'] and 40 < z['west'] < z['whole'] - 40 and z['parts'] == z['whole'], z
assert o['zones_low']['same'] and o['zones_low']['whole'] > 300, o['zones_low']
print('two zones in either order are the whole: %d trees (%d in the west), %d low plants that gather at them' % (z['whole'], z['west'], o['zones_low']['whole']))

k = o['keep']
assert o['keep_same'] and o['keep_twice'], (o['keep_same'], o['keep_twice'])
assert k['kept'] > 500 and k['hidden'] > 100 and k['beyond'] + k['thinned'] > 100, k
checked, seen = o['dropped_in_reach']
assert checked > 100 and seen == 0, (checked, seen)
print('keep afterwards keeps what the path at once keeps (%d; %d beyond, %d thinned, %d hidden); of %d dropped within the full reach '
      'none is in sight of the %d eyes' % (k['kept'], k['beyond'], k['thinned'], k['hidden'], checked, o['eyes']))

w = o['own']
assert w['n'] > 300 and all(v > 10 for v in w['levels']) and w['near_ok'] and w['far_ok'], w
one, many = o['repeats']
assert one['seen'] > 20 and many['seen'] > 20 and one['share'] > 0.5 and many['share'] < 0.5 * one['share'], (one, many)
clear = [{k: r[k] for k in ('seen_large', 'seen_clear', 'twins_clear', 'clear_side_by_side')} for r in (one, many)]
assert one['seen_large'] >= one['seen_clear'] >= 3 and one['twins_clear'] > many['twins_clear'], clear      # among those in front too
t = o['tint']
assert t['nodes'] == ['INSTANCER:tint'] and t['linked'] and 0.0 <= t['lo'] < t['hi'] <= 1.0 and t['sd'] > 0.05, t
assert o['every'].get('FOREIGN') == 10 and o['every_total'] == sum(o['every'].values()) and 'T_wood' in o['every'], o['every']
assert any('instances' in x and 'first frame' in x for x in o['warnings']), o['warnings']
print('levels by an individual\'s own distances %s; twins: one unturned individual %.2f of what is seen, eight turned %.2f '
      '(of the large ones in front: %s and %s); another module\'s instances are in the budget'
      % (w['levels'], one['share'], many['share'], clear[0], clear[1]))

png = picture.read_bytes()
assert png[:8] == b'\x89PNG\r\n\x1a\n' and len(png) > 2000, len(png)
blend(str(LOOK), looked, tree / 'kit', 'T_wood', 'T_tufts', 'T_parts', 'T_raw', src=str(blend_file))
v = json.loads(looked.read_text())
assert v['texts'] == 0 and v['drivers'] == 0 and v['scripts'] == 0 and not v['use_scripts'], v
for name in ('T_wood', 'T_tufts', 'T_parts'):
    assert v['counts'][name] == o['report'][name][2] == v['later'][name], (name, v['counts'][name], o['report'][name][2], v['later'][name])
assert v['counts']['T_raw'] == k['kept'], (v['counts']['T_raw'], k['kept'])
assert v['report'] == o['every_total'], (v['report'], o['every_total'])
assert v['refused'] == '' and v['keep_later'][0] == v['keep_later'][1] == k['kept'] < v['keep_later'][2], (v['refused'], v['keep_later'])
assert v['later_field'][0] > 1000 and v['later_field'][1] > 1.0 - 1e-3, v['later_field']
print('the saved file, opened with Python off: no text, no driver, no script node; the same %d instances at frame 1 and 30; '
      'in that session the report counts the same %d, keep, told the ground, keeps the same %d, and %d new things keep '
      '%.2f m from the trunks the file came with' % (sum(v['counts'].values()), v['report'], v['keep_later'][1], v['later_field'][0], v['later_field'][1]))
print('PASS')
