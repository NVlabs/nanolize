# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Worn road surfaces (kit/paving.py). The same seed gives the same history; a layer can be switched off and the
others stay exactly as they were, in the numbers and in the material; everything a wheel can feel is given to a
course in the course's words, and the description that travels in the course's spec makes the same surface again;
the paving takes only its own faces of a ground and cuts nothing out of it; the material loads no picture from
outside the library; the saved file needs no Python.

    python kits_paving.py TREE        exit 0 = pass     (Blender's Python; starts headless Blender twice; no GPU, no render)
"""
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
import paving  # noqa: E402

assert 'bpy' not in sys.modules, 'importing paving must not import Blender'
tmp = tempfile.TemporaryDirectory()
work = Path(tmp.name)
HAND = [dict(kind='patch', s=10.0, d=-1.4, length=2.0, width=1.2, height=0.009),
        dict(kind='patch', s=40.0, d=1.0, length=3.0, width=1.0, height=-0.007, angle=20.0),
        dict(kind='fill', s=55.0, d=0.2, length=0.8, width=0.7, height=0.012),
        dict(kind='pothole', s=20.0, d=1.2, length=0.6, width=0.5, depth=0.05)]
RELIEF_KEYS = {'ruts', 'depth', 'width', 'wander', 'uneven', 'water', 'from', 'to', 'ease'}
COURSE_KEYS = {'kind', 's', 'd', 'to', 'at', 'size', 'rise', 'depth', 'edge', 'turn', 'surface', 'water', 'gauge', 'track', 'name',
               'rough', 'rim', 'floor', 'side', 'ease'}


def history(seed=3, rules=True, length=80.0, cell=0.02):
    """A surface with every layer on: rules with a seed, and things placed by hand."""
    P = paving.Paving('asphalt_old', s=(0.0, length), d=(-5.0, 5.0), width=5.5, seed=seed, cell=cell)
    k = 1.0 if rules else 0.0
    paving.cracks(P, long=0.5 * k, cross=12.0 * k, alligator=0.2 * k, edge=0.4 * k, joint=0.6 * k, block=0.4 * k,
                  at=[dict(pts=[(30.0, -2.0), (32.0, 0.5)], width=0.006)])
    paving.patches(P, per_100m=8.0 * k, potholes=2.0 * k, trenches=[30.0] if rules else (), at=HAND)
    paving.seams(P, share=0.5)
    paving.edges(P, breakup=0.6, bites=2.0 * k, at=[dict(kind='bite', s=12.0, side=-1)])
    paving.paint(P, centre='dashed', edge=True, words=[dict(text='SLOW', s=50.0, d=-1.4)], arrows=[dict(s=60.0, d=-1.4)])
    paving.deposits(P, gravel=[dict(s=15.0, side=-1)], mud=[dict(s=25.0, side=1)], silt=2.0 * k, leaves=0.3, needles=0.2,
                    drag=[(50.0, 70.0, 1)])
    paving.marks(P, skids=3.0 * k, rubber=[(60.0, 75.0, 0.5)], at=[dict(kind='skid', s=44.0, d=-1.4)])
    return P


def table(P):
    h = hashlib.sha256()
    for kind, t in sorted(paving.points(P).items()):
        for k in sorted(t):
            h.update(np.ascontiguousarray(np.round(t[k], 6)).tobytes())
    return h.hexdigest()


# ---- the same seed, the same history; another seed, another
A, B, C = history(3), history(3), history(4)
assert json.dumps(A.features(), sort_keys=True) == json.dumps(B.features(), sort_keys=True), 'features differ between two runs'
assert all(A.digest(n) == B.digest(n) for n in paving.LAYERS), 'maps differ between two runs'
assert table(A) == table(B), 'loose things differ between two runs'
assert all(A.digest(n) != C.digest(n) for n in ('cracks', 'patches', 'seams', 'edges', 'deposits', 'marks')), 'another seed, the same history'
assert set(paving.LAYERS) == set(A.layers), sorted(A.layers)
assert all(len(A.features(n)) > 0 for n in paving.LAYERS)
json.dumps(A.features())                                                   # plain data
assert sorted(paving.kinds()) == sorted(['asphalt_fresh', 'asphalt_aged', 'asphalt_old', 'concrete', 'setts', 'gravel', 'dirt_track', 'loam'])
assert 'block' in {f.get('family') for f in A.features('cracks')}, 'no block cracking'
assert any(f.get('shape') == 'blob' for f in A.features('patches')), 'no patch laid by hand'
mud = A.maps('deposits')['mud']                                            # soil dragged onto the inside of a bend lies at that edge
assert float(A.grid.sample(mud, 60.0, 2.65)) > float(A.grid.sample(mud, 60.0, -2.65)) + 0.3
assert any(f['kind'] == 'drag' and f['side'] == 1 for f in A.features('deposits'))
print('determinism: ok (%d features)' % len(A.features()))

# ---- a layer off: its features are gone, every other layer is exactly as it was; on again: as before
before = {n: (A.digest(n), json.dumps(A.features(n), sort_keys=True)) for n in paving.LAYERS}
for name in paving.LAYERS:
    A.off(name)
    assert A.features(name) == [] and not A.active(name)
    for other in paving.LAYERS:
        if other != name:
            assert (A.digest(other), json.dumps(A.features(other), sort_keys=True)) == before[other], '%s changed when %s went off' % (other, name)
    A.on(name)
    assert (A.digest(name), json.dumps(A.features(name), sort_keys=True)) == before[name], '%s is not the same after off and on' % name
print('layers off and on (numbers): ok')

# ---- paint is off until asked for
Q = paving.Paving('asphalt_aged', s=(0, 40), width=6.0)
paving.cracks(Q), paving.patches(Q)
assert not Q.active('paint') and Q.features('paint') == []

# ---- by hand: a thing placed at (s, d) is there, and a patch changes the height by what it says
H = history(5, rules=False)
feats = {f['kind'] + '@%g' % f['s']: f for f in H.features('patches')}
for h in HAND:
    f = feats['%s@%g' % (h['kind'], h['s'])]
    assert f['by_hand'] and abs(f['d'] - h['d']) < 1e-9
    want = -h['depth'] if h['kind'] == 'pothole' else h['height']
    got = float(H.relief(h['s'], h['d'], lanes=False)[0])
    assert abs(got - want) < 2e-4, (h, got)
    out = float(H.relief(h['s'] + h['length'] / 2 + 0.25, h['d'] + h['width'] / 2 + 0.25, lanes=False)[0])
    assert abs(out) < 1e-6, (h, out)
H.off('patches')
assert float(np.abs(H.relief(np.array([10.0, 20.0, 40.0]), np.array([-1.4, 1.2, 1.0]), lanes=False)).max()) == 0.0
H.on('patches')
print('by hand and relief: ok')

# ---- one ground: everything a wheel can feel goes to a course, in the course's words
assert float(np.abs(H.wander(np.linspace(0.0, 80.0, 40))).max()) > 0.01
given = [{'kind': 'hump', 's': 5.0}]
back = paving.write_back(H, given)
assert back[:1] == given and given == [{'kind': 'hump', 's': 5.0}], back
assert H.written
own, rest = back[1:1 + len(HAND)], back[1 + len(HAND):]
for h, f in zip(HAND, own):
    assert set(f) <= COURSE_KEYS, set(f) - COURSE_KEYS
    assert f['kind'] == ('pothole' if h['kind'] == 'pothole' else 'patch') and f['s'] == h['s'] and f['d'] == h['d']
    assert isinstance(f['size'], list) and len(f['size']) == 2 and min(f['size']) > 0
    assert abs(f['rise'] - (-h['depth'] if h['kind'] == 'pothole' else h['height'])) < 1e-9
    assert abs(f['rise'] - float(H.relief(f['s'], f['d'], lanes=False)[0])) < 2e-4
    assert f['turn'] == h.get('angle', 0.0) and f['name'].startswith('paving ')
assert sorted({f['name'] for f in rest}) == ['paving drag', 'paving edge', 'paving gravel', 'paving mud', 'paving ruts'], rest
assert all(set(f) <= COURSE_KEYS for f in rest)
ruts = [f for f in rest if f['kind'] == 'ruts']
assert len(ruts) == 2 and all(abs(f['rise'] + 0.008) < 1e-9 and f['to'] > f['s'] for f in ruts), ruts
edge = next(f for f in rest if f['kind'] == 'edge')
assert edge['side'] == 'both' and abs(edge['rise'] + 0.03) < 1e-9
assert {f['surface'] for f in rest if f['kind'] == 'patch'} == {'mud', 'gravel'}
json.dumps(back)
# the ground has the shapes now: the paving is no second ground, and its wear follows the mean line of the tracks
assert float(np.abs(H.wander(np.linspace(0.0, 80.0, 40))).max()) == 0.0
assert np.allclose(H.height_fn(base=2.0)(np.array([10.0, 20.0]), np.array([-1.4, 1.2])), 2.0)
# into a course's description: features, the ruts as relief, and the block from which the same surface is made again
S1 = history(7)
spec = {'seed': 1, 'route': [{'straight': 80}], 'width': 5.5, 'features': [{'kind': 'hump', 's': 5.0}]}
assert paving.write_back(S1, spec) is spec and spec['features'][0] == {'kind': 'hump', 's': 5.0}
rel = [e for e in spec['relief'] if 'ruts' in e]
assert len(rel) == 1 and rel[0]['depth'] == 0.008 and len(rel[0]['ruts']) == 4 and set(rel[0]) <= RELIEF_KEYS, rel
assert not any(f['kind'] == 'ruts' for f in spec['features'])
block = json.loads(json.dumps(spec['paving']))                             # plain data: it travels in a file
assert block['written'] and block['kind'] == 'asphalt_old' and block['seed'] == 7
assert [c[0] for c in block['calls']] == ['cracks', 'patches', 'seams', 'edges', 'paint', 'deposits', 'marks'], block['calls']
S2 = paving.from_block(block)
assert S2.written and json.dumps(S1.features(), sort_keys=True) == json.dumps(S2.features(), sort_keys=True), 'the block makes another history'
assert all(S1.digest(n) == S2.digest(n) for n in paving.LAYERS) and table(S1) == table(S2), 'the block makes other maps'
S1.off('paint')
assert not paving.from_block(S1.block()).active('paint')
S1.on('paint')
if (tree / 'kit' / 'course.py').exists():                                  # with the course in the tree: its ground rises by the same
    import course
    flat = course.Course({'seed': 1, 'route': [{'straight': 80}], 'width': 5.5})
    made = course.Course({'seed': 1, 'route': [{'straight': 80}], 'width': 5.5, 'features': [dict(f, surface='asphalt') for f in own]})
    for f in own:
        at = flat.at(f['s'])
        xy = np.asarray(at.pos)[..., :2].reshape(2) + f['d'] * np.asarray(at.left)[..., :2].reshape(2)
        rise = float(np.ravel(made.height(xy))[0] - np.ravel(flat.height(xy))[0])
        assert abs(rise - f['rise']) < 5e-4, (f, rise)
    whole = course.Course({k: v for k, v in spec.items() if k != 'paving' or 'paving' in getattr(course, 'TOP', ())})
    at = whole.at(40.0)
    mid = np.asarray(at.pos)[..., :2].reshape(2)
    rut = mid + rel[0]['ruts'][0] * np.asarray(at.left)[..., :2].reshape(2)
    between = mid + 0.5 * (rel[0]['ruts'][0] + rel[0]['ruts'][1]) * np.asarray(at.left)[..., :2].reshape(2)
    plain = course.Course({'seed': 1, 'route': [{'straight': 80}], 'width': 5.5})
    dip = [float(np.ravel(whole.height(p))[0] - np.ravel(plain.height(p))[0]) for p in (rut, between)]
    assert dip[0] < dip[1] - 0.003, dip                                    # the course has the ruts the paving draws
    print('write-back read by course.py: ok')
print('write-back form: ok')
assert 'bpy' not in sys.modules

# ---- in Blender: the material, layer by layer; the pictures it uses; the saved file
BUILD = r'''
import sys, os, json, hashlib
sys.path.insert(0, %(kit)r)
import bpy, numpy as np
import paving, assets
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
before = set(bpy.data.materials.keys())
g = paving.plane('ground', 30.0, 9.0, cell=0.5)
assert all(g.data.attributes[n].data_type == t for n, t in (('s', 'FLOAT'), ('d', 'FLOAT'), ('kind', 'INT')))
P = paving.surface(g, 'asphalt_old', width=5.5, seed=3, cell=0.04)
# the faces beyond the paving and its margin are not the paving's: they keep an empty slot for whoever owns them
idx = np.zeros(len(g.data.polygons), np.int32)
g.data.polygons.foreach_get('material_index', idx)
assert g.data.materials[0] is None and g.data.materials[1] == P.material and 0 < int((idx == 1).sum()) < len(idx), list(g.data.materials)
paving.cracks(P, at=[dict(pts=[(10.0, -2.0), (12.0, 0.5)], width=0.006)])
paving.patches(P, per_100m=8.0, potholes=3.0, trenches=[20.0], at=[dict(kind='patch', s=10.0, d=-1.4, length=2.0, width=1.2, height=0.009)])
paving.seams(P)
paving.edges(P)
paving.paint(P, edge=True, arrows=[dict(s=15.0, d=-1.4)])
paving.deposits(P, gravel=[dict(s=15.0, side=-1)], mud=[dict(s=5.0, side=1, length=20)], silt=3.0, leaves=0.3)
paving.marks(P, skids=6.0)
mat = P.material
full = paving.signature(mat)
assert set(paving.LAYERS) <= set(full) and 'base' in full and 'out' in full, sorted(full)
loose = lambda: {k: len(bpy.data.objects[v[0]].data.vertices) for k, v in P.scatter.items()}
n_loose = loose()
for name in paving.LAYERS:
    P.off(name)
    sig = paving.signature(mat)
    assert name not in sig, name
    for other, h in full.items():
        if other != name and other in sig:
            assert sig[other] == h, '%%s changed in the material when %%s went off' %% (other, name)
    assert set(paving.LAYERS) - {name} <= set(sig)
    P.on(name)
assert paving.signature(mat) == full, 'off and on does not give the same material'
assert loose() == n_loose
# a second surface with the same arguments is the same material
g2 = paving.plane('ground2', 30.0, 9.0, cell=0.5, origin=(0, 20, 0))
P2 = paving.surface(g2, 'asphalt_old', width=5.5, seed=3, cell=0.04)
paving.cracks(P2, at=[dict(pts=[(10.0, -2.0), (12.0, 0.5)], width=0.006)])
s1 = paving.signature(P2.material)
P.off('patches'), P.off('seams'), P.off('edges'), P.off('paint'), P.off('deposits'), P.off('marks')
s0 = paving.signature(mat)
assert s0['cracks'] == s1['cracks'] and s0['base'] == s1['base'], 'the same seed gave another material'
for n in ('patches', 'seams', 'edges', 'paint', 'deposits', 'marks'):
    P.on(n)
assert paving.signature(mat) == full
# hooks for a wet treatment
hk = paving.hooks(mat)
assert sorted(hk) == sorted(paving.HOOKS) and all(s.is_output for s in hk.values()), sorted(hk)
assert paving.hooks(bpy.data.materials.new('plain')) == {}
# every picture: made here and packed, or a file of the library
root = os.path.realpath(assets.ROOT)
made = lib = 0
trees = [m.node_tree for m in bpy.data.materials if m.node_tree] + list(bpy.data.node_groups)
used = {n.image.name for nt in trees for n in nt.nodes if getattr(n, 'image', None) is not None}
for im in bpy.data.images:
    if im.name not in used:
        continue
    if im.packed_file is not None and not im.filepath:
        made += 1
    else:
        p = os.path.realpath(bpy.path.abspath(im.filepath))
        assert p.startswith(root + os.sep), 'a picture from outside the library: %%s %%r (%%s)' %% (im.name, im.filepath, im.source)
        lib += 1
assert made >= 9 and lib >= 4, (made, lib)
# a ground in parts, as a course makes it: the land is never taken, and on the road only the made surfaces
road, land = paving.plane('road', 30.0, 9.0, cell=0.5, origin=(0, -20, 0)), paving.plane('land', 30.0, 9.0, cell=0.5, origin=(0, -40, 0))
road['part'], road['kinds'], land['part'], land['kinds'] = 'road', ['asphalt', 'grass'], 'land', ['asphalt', 'grass']
dv = np.empty(len(road.data.vertices), np.float32)
road.data.attributes['d'].data.foreach_get('value', dv)
road.data.attributes['kind'].data.foreach_set('value', (dv > 2.0).astype(np.int32))
P3 = paving.surface([road, land], 'asphalt_aged', width=5.5, seed=1, cell=0.08, loose=False)
assert P3.objects == [road] and len(land.data.materials) == 0, 'the land was paved'
i3, cen = np.zeros(len(road.data.polygons), np.int32), np.empty(len(road.data.polygons) * 3, np.float32)
road.data.polygons.foreach_get('material_index', i3), road.data.polygons.foreach_get('center', cen)
took = cen.reshape(-1, 3)[:, 1][i3 == 1]
assert len(took) and took.max() < 2.51 and took.min() > -3.76, (took.min(), took.max())
# once a course has the large shapes, the material draws none of them again; the other layers do not change
paving.cracks(P3)
before3 = paving.signature(P3.material)
paving.write_back(P3, {})
after3 = paving.signature(P3.material)
assert after3['out'] != before3['out'] and after3['cracks'] == before3['cracks'], 'write_back did not change what the material draws'
# real relief: the faces near the camera are divided where they are, nothing is cut out, the material moves the mesh
n_faces = len(g.data.polygons)
parts = paving.close_up(P, grid=0.06, s=(2.0, 8.0))
assert mat.displacement_method == 'BOTH' and [o.name for o, lv, n in parts] == ['ground'], parts
assert not any(o.name.endswith('_close') for o in bpy.data.objects), 'the ground was cut into pieces'
assert any(m.type == 'NODES' and m.name == 'PAVE_close' for m in g.modifiers)
ev = g.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
assert len(g.data.polygons) == n_faces and len(ev.polygons) > 2 * n_faces, (n_faces, len(ev.polygons))
xs = np.empty(len(ev.vertices) * 3, np.float32)
ev.vertices.foreach_get('co', xs)
assert xs[0::3].min() < 0.01 and xs[0::3].max() > 29.99, 'a part of the ground is gone'
assert paving.signature(mat)['cracks'] == full['cracks']
sums = {im.name: float(np.asarray(im.pixels[:], np.float64).sum()) for im in bpy.data.images if im.name in used and im.packed_file is not None}
dg = bpy.context.evaluated_depsgraph_get()
inst = sum(1 for i in dg.object_instances if i.is_instance)
assert inst > 100, inst
bpy.ops.wm.save_as_mainfile(filepath=%(blend)r)
print('STATE ' + json.dumps(dict(mat=mat.name, sums=sums, inst=inst, made=made, lib=lib, loose=n_loose, new=sorted(set(bpy.data.materials.keys()) - before))))
'''
CHECK = r'''
import sys, json
import bpy, numpy as np
st = json.loads(%(state)r)
assert not bpy.app.autoexec_fail, 'the file asked for Python'
assert len(bpy.data.texts) == 0, 'a script travels in the file'
ids = [x for coll in (bpy.data.objects, bpy.data.materials, bpy.data.node_groups, bpy.data.meshes, bpy.data.worlds, bpy.data.scenes) for x in coll]
drivers = [d for x in ids if getattr(x, 'animation_data', None) for d in x.animation_data.drivers]
drivers += [d for x in bpy.data.materials if x.node_tree and x.node_tree.animation_data for d in x.node_tree.animation_data.drivers]
assert not drivers, 'drivers in the file'
mat = bpy.data.materials[st['mat']]
names = {n.name for n in mat.node_tree.nodes}
assert all('PAVE_OUT_' + h in names for h in ('height', 'cavity', 'hold', 'seal', 'porous', 'color', 'rough')), 'the named points are gone'
assert json.loads(mat['paving'])['hooks'][0] == 'PAVE_OUT_height'
for name, total in st['sums'].items():
    im = bpy.data.images[name]
    assert im.packed_file is not None and im.size[0] > 0, name
    now = float(np.asarray(im.pixels[:], np.float64).sum())
    assert abs(now - total) <= 2e-3 * max(1.0, abs(total)), (name, now, total)
dg = bpy.context.evaluated_depsgraph_get()
inst = sum(1 for i in dg.object_instances if i.is_instance)
assert inst == st['inst'], (inst, st['inst'])
print('RELOAD ok %%d instances, %%d pictures' %% (inst, len(st['sums'])))
'''


def blender(body, *args):
    script = work / ('s%d.py' % len(list(work.glob('s*.py'))))
    script.write_text(body)
    p = subprocess.run(['blender', '-b', '--disable-autoexec', '-t', '4', '--python-exit-code', '1', *args, '-P', str(script)],
                       cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    assert p.returncode == 0, p.stdout[-4000:]
    return p.stdout


blend = str(work / 'paving.blend')
out = blender(BUILD % dict(kit=str(tree / 'kit'), blend=blend), '--factory-startup')
state = next(line[6:] for line in out.splitlines() if line.startswith('STATE '))
st = json.loads(state)
assert all(n.startswith('PAVE_') for n in st['new'] if n != 'plain'), st['new']
print('material, layer by layer; parts of a ground; pictures (%d made, %d of the library); close-up in place: ok' % (st['made'], st['lib']))
out = blender(CHECK % dict(state=state), blend)
assert 'RELOAD ok' in out, out[-2000:]
print('saved file without Python: ok')
print('PASS')
