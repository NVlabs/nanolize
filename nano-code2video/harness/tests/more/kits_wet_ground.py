# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One water on a ground that something else owns: the wet kit takes where water stands and how deep from a depth
function, uses the owner's flat objects as the surface, finds the pieces of a ground by `ob["part"]` (also one
that was cut out of another after the list was made), tells a hollow's level function where the hollow is,
writes the depth and the speed of what passes through into the table, wets a paving by the pits it names, turns
the knob of a material that wets itself, and takes the kind of a course's slot from the course's name for it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
import numpy as np
sys.path.insert(0, str(tree / 'kit'))
import wet

errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


# ---- numbers only: water whose depth is given is taken as it is
cell = 0.05
yy, xx = np.mgrid[0:60, 0:80] * cell
Z = 0.02 * np.minimum(1.0, np.hypot(xx - 1.0, yy - 1.5) / 0.6) + 0.02 * np.minimum(1.0, np.hypot(xx - 3.0, yy - 1.5) / 0.5)
level_a, level_b = 0.02 + 0.012, 0.02 + 0.006          # the water its owner put into the two dips
deep = np.maximum(np.where(xx < 2.0, level_a, level_b) - Z, 0.0)
deep[yy > 2.6] = 0.0005                                 # and a film on the far side: no standing water
got = wet.standing(Z, deep, cell)
check(len(got['basins']) == 2, 'two dips with water gave %d waters' % len(got['basins']))
if len(got['basins']) == 2:
    a, b = sorted(got['basins'], key=lambda q: q['x'])
    check(abs(a['level'] - level_a) < 1e-9 and abs(b['level'] - level_b) < 1e-9, 'the water does not stand as high as its owner says')
    check(abs(a['area_m2'] - float((deep[:53, :40] > 1e-4).sum()) * cell * cell) < 1e-6, 'the water does not lie where its owner says')
    check(a['depth'] > b['depth'] > 0.005, 'depths')
check(not np.isfinite(got['level'][yy > 2.6]).any(), 'a film became standing water')
asked = []
wet.basins(Z, cell, amount=3, level_fn=lambda q: asked.append((q['x'], q['y'])) or q['floor'] + 0.004)
check(len(asked) >= 2 and all(isinstance(v, int) for q in asked for v in q), 'a hollow is not told where it is')

script = root / 'ground.py'
script.write_text(r"""
import bpy, sys, json, os
import numpy as np
path, output = sys.argv[-2:]
sys.path.insert(0, path)
import wet
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
data = {}


def piece(name, x0, x1, part):
    # a strip of ground 3 m long with a round dip in the middle of each piece
    n = 61
    xs, ys = np.meshgrid(np.linspace(x0, x1, int((x1 - x0) / 0.05) + 1), np.linspace(0, 3, n))
    z = 0.02 * np.minimum(1.0, np.hypot(xs - (x0 + x1) / 2, ys - 1.5) / 0.6)
    nx = xs.shape[1]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(n - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.stack([xs.ravel(), ys.ravel(), z.ravel()], 1).tolist(), [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob['part'] = part
    sc.collection.objects.link(ob)
    return ob


def depth(xy):                                  # the owner's water: 12 mm in every dip
    x = np.where(xy[:, 0] < 2.0, 1.0, 3.0)
    return np.maximum(0.012 - 0.02 * np.minimum(1.0, np.hypot(xy[:, 0] - x, xy[:, 1] - 1.5) / 0.6), 0.0)


a = piece('A', 0.0, 2.0, 'road')
b = piece('B', 2.0, 4.0, 'road')                # cut off later, as a close-up is: not in the list the scene holds
land = piece('L', 4.0, 6.0, 'land')
bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=1.2, location=(1.0, 1.5, 0.012))
flat = bpy.context.object                       # the owner's surface over the first dip
slot = bpy.data.materials.new('placeholder')
flat.data.materials.append(slot)
bpy.context.view_layer.update()
before = set(o.name for o in bpy.data.objects)
p = wet.puddles('P', [a], depth_fn=depth, water=[flat], wet=None, table=os.path.dirname(output),
                events=[dict(t=0.1, at=(1.0, 1.5), size=0.3, speed=14.0), dict(t=0.2, at=(1.0, 0.1), size=0.3)])
dep = np.zeros(len(flat.data.vertices), np.float32)
flat.data.attributes['wet_depth'].data.foreach_get('value', dep)
data['one'] = dict(basins=len(p['basins']), area=p['area_m2'], level=[round(q['level'], 5) for q in p['basins']],
                   new=sorted(set(o.name for o in bpy.data.objects) - before), material=flat.data.materials[0].name,
                   slots=len(flat.data.materials), depth=[float(dep.min()), float(dep.max())], rows=p['events'],
                   file=os.path.isfile(os.path.join(os.path.dirname(output), 'wet_P.jsonl')), parts=sorted(o.name for o in wet.grounds([a])),
                   all=sorted(o.name for o in wet.grounds()), land=sorted(o.name for o in wet.grounds(parts=['land'])))
there = (0.883, 1.457)                          # between the nodes of the grid the picture is made from
pe = wet.puddles('PE', [a], depth_fn=depth, water=[flat], wet=None, table=False, events=[dict(t=0.1, at=there, size=0.3)])
data['event_depth'] = [pe['events'][0]['depth'], float(depth(np.array([there]))[0])]
asked = []
q = wet.puddles('Q', [a], amount=3, level_fn=lambda h: asked.append((h['x'], h['y'])) or h['floor'] + 0.01, wet=None, table=False)
data['asked'] = asked
data['found'] = len(q['basins'])

# a paving that names its pits; a material that wets itself; a course's slot that is called by its kind
pave = bpy.data.materials.new('surface_07')
pave.use_nodes = True
for h in ('cavity', 'hold', 'seal'):
    r = pave.node_tree.nodes.new('NodeReroute')
    r.name = 'PAVE_OUT_' + h
    v = pave.node_tree.nodes.new('ShaderNodeValue')
    pave.node_tree.links.new(v.outputs[0], r.inputs[0])
own = bpy.data.materials.new('moss_floor')
own.use_nodes = True
knob = own.node_tree.nodes.new('ShaderNodeValue')
knob.name = 'UNDER_wet'
plain = bpy.data.materials.new('m3')
plain.use_nodes = True
a.data.materials.append(pave)
a.data.materials.append(plain)
a.data.materials.append(None)
a['kinds'] = ['sett', 'gravel', 'verge']
nodes = len(own.node_tree.nodes)
done = wet.wetten([a, own], 0.6, kind=None)
p_in = [n for n in pave.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0].inputs
data['paving'] = dict(used=[len(pave.node_tree.nodes['PAVE_OUT_' + h].outputs[0].links) for h in ('cavity', 'hold', 'seal')],
                      coat=p_in['Coat Weight'].is_linked, kinds=[k for _, k in done],
                      knob=float(knob.outputs[0].default_value), own_nodes=len(own.node_tree.nodes) - nodes,
                      level=[any(l.from_socket.name == 'True Normal' for l in mm.node_tree.links) for mm in (pave, plain)],
                      empty=a.material_slots[2].material is None)
# a paving whose material is named after its place says what it was made as; a ground that names only the slots it has
named = bpy.data.materials.new('B_pave')
named.use_nodes = True
named['paving'] = json.dumps(dict(kind='asphalt_old', seed=1))
slotted = bpy.data.materials.new('m7')
slotted.use_nodes = True
b.data.materials.append(named)
b.data.materials.append(slotted)
b['slots'] = ['way', 'brick']
data['named'] = [k for _, k in wet.wetten([b], 0.6)]
json.dump(data, open(output, 'w'))
""")
file = root / 'ground.json'
blend(script, kit(), file)
data = json.loads(file.read_text())
print(data)
one = data['one']
check(data['paving']['level'] == [True, False],
      'the mirror of a wet paving does not ask how its face slopes (a step of its relief mirrors the sky), or another material does: %s' % data['paving']['level'])
check(data['named'] == ['asphalt', 'brick'],
      'a paving made as asphalt, or a slot its ground calls brick, is taken for something else: %s' % data['named'])
check(abs(data['event_depth'][0] - data['event_depth'][1]) < 6e-5,
      'the water an event meets is not the depth its owner gives at that place: %s' % data['event_depth'])
check(one['basins'] == 2 and abs(one['level'][0] - 0.012) < 5e-4 and abs(one['level'][1] - 0.012) < 5e-4,
      'the water of the owner was not taken, or the piece that was cut off later was not found: %s' % one['level'])
check(abs(one['area'] - 2 * 3.14159 * 0.36 ** 2) < 0.12, 'the water lies elsewhere than its owner says: %.2f m2' % one['area'])
check(one['new'] == [], 'a sheet was laid over the owner\'s surface: %s' % one['new'])
check(one['material'] == 'P_water' and one['slots'] == 1 and one['depth'][1] > 0.009, 'the owner\'s surface did not get the water: %s' % one)
check(one['parts'] == ['A', 'B'] and one['all'] == ['A', 'B', 'L'] and one['land'] == ['L'], 'ground objects are not found by part')
rows = one['rows']
check(one['file'] and [r['kind'] for r in rows] == ['wake', 'wake'] and abs(rows[0]['depth'] - 0.012) < 5e-4 and rows[0]['speed'] == 14.0
      and rows[1]['depth'] == 0.0 and 'speed' not in rows[1], 'what passes through is not in the table with its depth and speed: %s' % rows)
near = lambda q: any(abs(x - q[0]) < 0.06 and abs(y - q[1]) < 0.06 for x, y in data['asked'])
check(data['found'] >= 2 and near((1.0, 1.5)) and near((3.0, 1.5)) and all(0 <= x <= 4 and 0 <= y <= 3 for x, y in data['asked']),
      'a hollow is not told where in the world it is')
pv = data['paving']
check(min(pv['used']) >= 1 and pv['coat'], 'the paving\'s pits, holds and seals are not used: %s' % pv)
check(pv['kinds'] == ['stone', 'soil', 'its own'], 'kinds: %s' % pv['kinds'])
check(abs(pv['knob'] - 0.6) < 1e-6 and pv['own_nodes'] == 0 and pv['empty'], 'a material that wets itself was rebuilt, or an empty slot was filled')
assert not errors, errors
print('PASS')
