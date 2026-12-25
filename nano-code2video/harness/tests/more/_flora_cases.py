# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run by flora_cases.py with scripts disabled."""
import sys
from mathutils import Vector

import bpy
import numpy as np

case, kit, saved = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, kit)
from flora import trees, wind

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def coords(ob):
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    a = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def host(name, src, location, instance=True, collection=False, from_input=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0, 0, 0), (0, 0, 4)], [], [])
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.location = location
    mod = ob.modifiers.new('Geometry', 'NODES')
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    mod.node_group = ng
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    new, link = ng.nodes.new, ng.links.new
    gi, go = new('NodeGroupInput'), new('NodeGroupOutput')
    if collection:
        info = new('GeometryNodeCollectionInfo')
        info.inputs['Collection'].default_value = src
        info.inputs['Separate Children'].default_value = True
    else:
        info = new('GeometryNodeObjectInfo')
        if from_input:
            s = ng.interface.new_socket('Prototype', in_out='INPUT', socket_type='NodeSocketObject')
            mod[s.identifier] = src
            link(gi.outputs['Prototype'], info.inputs['Object'])
        else:
            info.inputs['Object'].default_value = src
    if instance:
        if not collection:
            info.inputs['As Instance'].default_value = True
        node = new('GeometryNodeInstanceOnPoints')
        link(gi.outputs[0], node.inputs['Points'])
        link(info.outputs[0 if collection else 'Geometry'], node.inputs['Instance'])
    else:
        node = new('GeometryNodeSetPosition')
        link(gi.outputs[0], node.inputs['Geometry'])
        link(info.outputs['Location'], node.inputs['Offset'])
    link(node.outputs[0], go.inputs[0])
    return ob


if case == 'pine':
    errors = []
    for kw in (dict(seed=2), dict(seed=6, height=26), dict(height=1), dict(age=2),
               dict(kind='oak', seed=5, height=60)):
        try:
            t = trees.make(**dict({'kind': 'pine'}, **kw))
        except ValueError as e:
            errors.append((kw, str(e)))
            continue
        actual = [len(o.data.loop_triangles) for o in t['lods']]
        if actual != t['tris'] or not all(0 < x <= m for x, m in zip(actual, trees.BUDGET)):
            errors.append((kw, actual))
    assert not errors, errors
elif case == 'paint':
    for kind in ('oak', 'alder'):
        fo = trees.SPECIES[kind]['foliage']
        leaf = trees._leaf_sprite(np.random.default_rng(7), fo, (160, 256))
        assert np.isfinite(leaf).all(), (kind, 'invalid leaf')
        sheet, _ = trees._atlas_arrays(kind)
        assert np.isfinite(sheet).all() and sheet[..., 3].max() > .9
elif case == 'pivot':
    import json
    from pathlib import Path
    from types import SimpleNamespace
    # A marked column and row at .625 on the sheet, three quarters across the crop.
    # Rotating the stalk to the bottom must put the mark on the sprig's centre line.
    pivots = dict(bottom=(.625, .25), top=(.625, .75), left=(.25, .625), right=(.75, .625))
    cards = [dict(uv=[.25, .25, .75, .75], side=side, pivot=pivot) for side, pivot in pivots.items()]
    f = Path(saved).with_suffix('.json')
    f.write_text(json.dumps(cards))
    img = np.zeros((64, 64, 4), np.float32)
    img[39:41, 39:41] = 1.0
    fo = trees.SPECIES['birch']['foliage']
    trees._assets = lambda: SimpleNamespace(names=lambda k: fo['atlas'], path=lambda n, k: f)
    trees._pixels = lambda path: img.copy()
    leaves = trees._photo_leaves(fo)
    assert len(leaves) == 4
    for pic in leaves:
        x = np.where(pic[..., 3] > .5)[1]
        assert len(x) == 4 and abs(x.mean() + .5 - pic.shape[1] / 2) < .51
elif case == 'cache':
    scene.cycles.transparent_max_bounces = 80
    dry = trees.make('spruce', 3, age=20, crowding=.95)
    assert scene.cycles.transparent_max_bounces == 80
    wet = trees.make('spruce', 3, age=20, crowding=.95, wet=.049)
    assert all(abs(m['flora_wet'] - .049) < 1e-6 for m in wet['lods'][0].data.materials)
    by_height = trees.make('spruce', 3, height=dry['height'], crowding=.95)
    assert dry['lods'][0].data != by_height['lods'][0].data
    assert dry['lods'][0].data == trees.make('spruce', 3, age=20, crowding=.95)['lods'][0].data
elif case == 'library':
    plain = trees.make('birch', seed=4, height=4)
    assert not [im.filepath for im in bpy.data.images if im.filepath and im.type == 'IMAGE']
    try:                                             # without leave for external material the library is refused
        trees.make('birch', seed=4, height=4, library=True)
        raise AssertionError('library=True must be refused without leave')
    except PermissionError as e:
        assert trees.GRANT in str(e)
    import os
    os.environ[trees.GRANT] = '1'
    photo = trees.make('birch', seed=4, height=4, library=True)
    assert plain['lods'][0].data != photo['lods'][0].data
    assert plain['lods'][0].data == trees.make('birch', seed=4, height=4)['lods'][0].data
    trees.place(plain)
    trees.place(photo)
    bpy.ops.wm.save_as_mainfile(filepath=saved)
    bpy.ops.wm.open_mainfile(filepath=saved, use_scripts=False)
    images = {n.image for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'}
    assert len(images) >= 4 and all(im.packed_file for im in images), [im.name for im in images if not im.packed_file]
elif case == 'motion':
    t = trees.make('birch', seed=1, height=7)
    a, b = [trees.place(t, turn_deg=angle) for angle in (0, 180)]
    wind.sway([a, b], strength=.6, gust=.6, seed=2)
    lever = np.empty(len(a.data.vertices) * 3, np.float32)
    a.data.attributes['wind'].data.foreach_get('vector', lever)
    top = max((v for v in a.data.vertices if lever[3*v.index] == 0), key=lambda v: v.co.z)
    offsets = []
    for f in (1, 960):
        scene.frame_set(f)
        steps = [o.matrix_world.to_3x3() @ (Vector(coords(o)[top.index])-top.co) for o in (a, b)]
        assert (steps[0]-steps[1]).length < 1e-5, steps
        offsets.append(steps[0])
    assert (offsets[0]-offsets[1]).length > .001
    samples = []
    for fps in (24, 30):
        scene.render.fps = fps
        scene.frame_set(fps)
        samples.append(coords(a)[top.index].copy())
    assert np.allclose(samples[0], samples[1], atol=1e-6, rtol=0)
elif case == 'fields':
    t = trees.make('spruce', seed=4, height=4)
    src, ref, third = t['lods']
    query = host('query', ref, (0, 0, 0), instance=False)
    wind.sway([query])
    assert not ref.modifiers and query.modifiers[-1].node_group.name == wind.NAME
    a = host('field_a', src, (0, 0, 0))
    col = bpy.data.collections.new('trees')
    col.objects.link(src)
    b = host('field_b', col, (15, 0, 0), collection=True)
    c = host('field_c', src, (15, 0, 0), from_input=True)
    c.rotation_euler.z = 1.2
    wind.sway([a, b, c], seed=3)
    assert wind._sources(c)[1] == [src]
    scene.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    roots = {i.parent.name: i.matrix_world.copy() for i in dg.object_instances
             if i.is_instance and abs(i.matrix_world.translation.z) < .001}
    assert (roots[a.name].translation - a.location).length < 1e-6
    assert (roots[b.name].translation - b.location).length < 1e-6
    assert (roots[a.name].col[2] - roots[b.name].col[2]).length > 1e-5
    assert (roots[c.name].col[2] - roots[b.name].col[2]).length < 1e-6
    wind.still([a, c])
    assert src.modifiers.get(wind.NAME)
    wind.still([b])
    assert not src.modifiers.get(wind.NAME)
else:
    raise AssertionError(case)
print('PASS', case)
