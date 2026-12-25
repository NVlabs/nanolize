# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""In Blender, on a CPU, small pictures: the count of what a camera sees (kit/idpass.py) counts an instance for
the object of the scene that places it. The subject is a workshop wall seen square on: pegs (collection instances
of a source outside the scene), hooks (Geometry Nodes instances of the same source: one source, two owners), nails
(Geometry Nodes instances of an object outside the scene), a rack (instances of instances), shavings (particles),
a tool of one package that another package places a second time, and a row placed by a helper of no package whose
source is named for one. The known answer is the same wall with every instance made a real object of its owner:
both counts must agree to the pixel. Then a display case: a probe that is asked about a clear pane finds it
(kit/pilots/probe.py), and still finds the thing behind it.

    blender -b --factory-startup -P _idpass_instances_blend.py -- TREE OUT BLENDER
"""
import json
import math
import os
import subprocess
import sys

import bpy

tree, out, blender = sys.argv[sys.argv.index('--') + 1:][:3]
sys.path.insert(0, os.path.join(tree, 'kit'))
import idpass  # noqa: E402

RX, RY = 320, 180
NAMES = ['other', 'BOARD', 'PEGS', 'HOOKS', 'NAILS', 'RACK', 'CHIPS', 'TOOLS', 'LOOSE']
OLD = {'empty_share', 'pieces_any', 'pieces_ge_64px', 'pieces_ge_16px', 'pieces_ge_256px', 'near_lt_3m', 'mid_3_10m', 'far_ge_10m', 'by_package'}


def package(o):
    u = o.name.upper()
    for i, k in enumerate(NAMES[1:], 1):
        if u.startswith(k + '_'):
            return i
    return 0


def box(name, at, size, link=True):
    x, y, z = (v / 2.0 for v in size)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    ob = bpy.data.objects.new(name, me)
    ob.location = at
    if link:
        bpy.context.scene.collection.objects.link(ob)
    return ob


def scene(ortho=None):
    """An empty file with a camera at the origin that looks along +Y."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
    cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
    sc.collection.objects.link(cam)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.clip_end = 500
    if ortho:
        cam.data.type, cam.data.ortho_scale = 'ORTHO', ortho
    sc.camera = cam
    return sc


def empty(name, at, coll, link=True):
    e = bpy.data.objects.new(name, None)
    e.instance_type, e.instance_collection, e.location = 'COLLECTION', coll, at
    if link:
        bpy.context.scene.collection.objects.link(e)
    return e


def scatter(name, at, points, source):
    """An object of single points with a Geometry Nodes modifier that puts `source` (an object or a collection) on each."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(points, [], [])
    ob = bpy.data.objects.new(name, me)
    ob.location = at
    bpy.context.scene.collection.objects.link(ob)
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go, on = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput'), ng.nodes.new('GeometryNodeInstanceOnPoints')
    if isinstance(source, bpy.types.Collection):
        info = ng.nodes.new('GeometryNodeCollectionInfo')
        info.inputs['Collection'].default_value = source
    else:
        info = ng.nodes.new('GeometryNodeObjectInfo')
        info.inputs['Object'].default_value = source
        info.inputs['As Instance'].default_value = True
    ng.links.new(gi.outputs[0], on.inputs['Points'])
    ng.links.new(info.outputs['Geometry' if 'Geometry' in info.outputs else 'Instances'], on.inputs['Instance'])
    ng.links.new(on.outputs[0], go.inputs[0])
    ob.modifiers.new('scatter', 'NODES').node_group = ng
    return ob


def wall():
    """The wall, 12 m wide in the picture, everything 5 m away before a board 8 m away."""
    sc = scene(ortho=12.0)
    box('BOARD_back', (0, 8, 0), (11, 0.2, 6))
    box('crate', (5, 5, -2.5), (0.8, 0.8, 0.8))                               # of no package: `other`
    peg = bpy.data.collections.new('src_peg')                                 # a source outside the scene
    peg.objects.link(box('peg_shape', (0, 0, 0), (0.5, 0.5, 0.5), link=False))
    for i, x in enumerate((-4, -3, -2)):
        empty('PEGS_%d' % i, (x, 5, 2), peg)
    scatter('HOOKS_row', (0, 5, 2), [(0, 0, 0), (1, 0, 0), (2, 0, 0)], peg)   # the same source, another owner
    nail = box('nail_shape', (0, 0, 0), (0.3, 0.3, 0.3), link=False)
    scatter('NAILS_row', (-4, 5, 0), [(0, 0, 0), (1, 0, 0), (2, 0, 0)], nail)
    mid = bpy.data.collections.new('src_rack')                                # instances of instances
    for i, x in enumerate((0, 1)):
        mid.objects.link(empty('rack_part%d' % i, (x, 0, 0), peg, link=False))
    empty('RACK_all', (0, 5, 0), mid)
    plate = box('CHIPS_plate', (-3, 5, -2), (2.0, 0.02, 1.0))                 # particles on a plate that is not rendered
    ps = plate.modifiers.new('chips', 'PARTICLE_SYSTEM').particle_system.settings
    ps.count, ps.frame_start, ps.frame_end, ps.physics_type, ps.emit_from = 6, 1, 1, 'NO', 'VERT'
    ps.render_type, ps.instance_object, ps.particle_size = 'OBJECT', nail, 1.0
    plate.show_instancer_for_render = False
    tools = bpy.data.collections.new('src_tools')                             # a thing of the scene, placed again by another package
    tools.objects.link(box('TOOLS_hammer', (3, 5, 0), (0.6, 0.3, 0.4)))
    empty('LOOSE_copy', (1.2, 0, 0), tools)
    far = bpy.data.collections.new('src_far')                                 # a helper of no package places a source named for one
    far.objects.link(box('NAILS_far', (0, 0, 0), (0.3, 0.3, 0.3), link=False))
    empty('helper', (2, 5, -2), far)
    sc.frame_set(1)
    return sc


def owners(sc):
    """Every instance as the dependency graph gives it: (the name a real copy of it gets, its mesh, where it is). The
    owner is the object of the scene that places it; where that is of no package, the source."""
    got, parents = [], set()
    for i, inst in enumerate(bpy.context.evaluated_depsgraph_get().object_instances):
        if not inst.is_instance or inst.object.type != 'MESH':
            continue
        parent, source = inst.parent.original, inst.object.original
        k = package(parent) or package(source)
        got.append(((NAMES[k] + '_' if k else '') + 'real%03d' % i, source.data.name, inst.matrix_world.copy()))
        parents.add(parent.name)
    return got, parents


def count(sc, name):
    idpass.prepare(sc)
    return idpass.count(sc, os.path.join(out, name), NAMES, package, RX, RY)[0]


def share(res, k):
    return res['by_package'][k]['pixel_share']


# ---- the wall of instances, and the same wall of real things
sc = wall()
real, parents = owners(sc)
assert len(real) == 3 + 3 + 3 + 2 + 6 + 1 + 1 and parents == {'PEGS_0', 'PEGS_1', 'PEGS_2', 'HOOKS_row', 'NAILS_row', 'RACK_all', 'CHIPS_plate',
                                                              'LOOSE_copy', 'helper'}, (len(real), parents)
inst = count(sc, 'inst.exr')
sc = wall()
for n in parents:
    bpy.data.objects.remove(bpy.data.objects[n])
for name, mesh, m in real:
    ob = bpy.data.objects.new(name, bpy.data.meshes[mesh])
    sc.collection.objects.link(ob)
    ob.matrix_world = m
want = count(sc, 'real.exr')
print('WALL instances', json.dumps({k: round(v['pixel_share'], 5) for k, v in inst['by_package'].items()}))
print('WALL real     ', json.dumps({k: round(v['pixel_share'], 5) for k, v in want['by_package'].items()}))
assert set(inst) == OLD and all(set(v) == {'pixel_share', 'pieces_ge_64px'} for v in inst['by_package'].values()), inst
px = 1.0 / (RX * RY)
for k in NAMES:
    assert abs(share(inst, k) - share(want, k)) < px / 2, (k, share(inst, k), share(want, k))
    assert inst['by_package'][k]['pieces_ge_64px'] == want['by_package'][k]['pieces_ge_64px'], (k, inst['by_package'][k], want['by_package'][k])
assert inst['pieces_any'] == want['pieces_any'] and inst['empty_share'] == want['empty_share'], (inst, want)
print('instances are counted as the same wall of real things is ok')
# each kind of instance is there at all, and at the size the picture has of it: a peg is 0.5 m of 12 m across
peg = (0.5 / 12 * RX) ** 2 * px
assert abs(share(inst, 'PEGS') - 3 * peg) < 0.2 * 3 * peg and abs(share(inst, 'HOOKS') - 3 * peg) < 0.2 * 3 * peg, (inst['by_package'], peg)
assert abs(share(inst, 'RACK') - 2 * peg) < 0.2 * 2 * peg, (inst['by_package'], peg)
assert share(inst, 'NAILS') > 3 * 0.3 * peg and share(inst, 'CHIPS') > 0.3 * peg and share(inst, 'LOOSE') > 0.8 * peg and share(inst, 'TOOLS') > 0.8 * peg, inst['by_package']
assert abs(share(inst, 'other') - (0.8 / 12 * RX) ** 2 * px) < 0.2 * 4 * peg, ('only the crate is of no package', inst['by_package'])
print('every owner has its share, and only the crate is other ok')

# ---- a display case: a cover and a pane, both clear, a label stuck on the pane, a stone behind it
sc = scene()
box('CASE_cover', (0, 1.8, 0), (3.0, 0.01, 2.0))[idpass.CLEAR] = 1
box('CASE_pane', (0, 2, 0), (1.0, 0.01, 0.6))[idpass.CLEAR] = 1
box('CASE_label', (0.3, 1.99, 0.15), (0.2, 0.01, 0.1))
box('STONE_gem', (-0.2, 3, 0), (0.3, 0.3, 0.3))
sc.frame_start, sc.frame_end = 1, 3
blend = os.path.join(out, 'case.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend)
spec = dict(width=RX, proofs=[1, 2, 3],
            elements=[dict(k='pane', part='CASE_pane', frames=[1, 3]), dict(k='gem', part='STONE_gem', frames=[1, 3])],
            targets=[dict(i=1, part='CASE_pane', mode='direct', window=[1, 3]), dict(i=2, part='STONE', mode='direct', window=[1, 3]),
                     dict(i=3, part='CASE_cover', mode='direct', window=[2, 2])])
json.dump(spec, open(os.path.join(out, 'spec.json'), 'w'))
p = subprocess.run([blender, '-b', blend, '-t', '4', '--python-exit-code', '1', '-P', os.path.join(tree, 'kit', 'pilots', 'probe.py'), '--',
                    os.path.join(out, 'spec.json'), os.path.join(out, 'probe')], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert p.returncode == 0, p.stdout[-2000:]
R = json.load(open(os.path.join(out, 'probe', 'probe.json')))
assert not R['errors'], R['errors']
t, e = R['targets'], R['elements']
print('CASE', json.dumps({k: (v['status'], v.get('seen'), [round(s['share'], 4) for s in v['samples']]) for k, v in t.items()}))
# 50 mm on 36 mm: the picture is 0.72 of the distance wide; the pane is 1.0 x 0.6 m at 2 m, less the label on it
pane = (1.0 * 0.6 - 0.2 * 0.1 * (2 / 1.99) ** 2) / (0.72 * 2 * 0.405 * 2)
assert t['1']['status'] == 'measured' and t['1']['seen'] is True and all(abs(s['share'] - pane) < 0.1 * pane for s in t['1']['samples']), (t['1'], pane)
assert t['2']['seen'] is True and all(s['share'] > 0.01 for s in t['2']['samples']), ('the stone behind both clear things', t['2'])
assert t['3']['seen'] is True and t['3']['samples'][0]['share'] > 0.9, ('the cover is asked about too, and fills the picture', t['3'])
assert e['pane']['status'] == 'measured' and e['pane']['box'] and abs(e['pane']['share'] - pane) < 0.1 * pane, e['pane']
bx = e['pane']['box']
assert abs((bx[0] + bx[2]) / 2 - 0.5) < 0.02 and abs((bx[2] - bx[0]) - 1.0 / (0.72 * 2)) < 0.03, ('the box around the pane', bx)
assert e['gem']['status'] == 'measured' and e['gem']['share'] > 0.01, e['gem']
print('a clear thing that is asked about is found, and so is what stands behind it ok')
print('IDPASS INSTANCES OK')
