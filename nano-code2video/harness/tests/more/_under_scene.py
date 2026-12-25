# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The Blender side of under_ground.py (CPU, no render).   blender -b ... -P _under_scene.py -- KIT MODE OUT"""
import hashlib
import json
import os
import sys

import bpy
import numpy as np

kit, mode, out = sys.argv[sys.argv.index('--') + 1:][:3]
res = {}


def height(x, y):
    """The test height field: a slope, a hollow and waves, steep enough to show a plant that floats."""
    return 0.12 * x + 0.35 * np.sin(x * 0.9) * np.cos(y * 0.7) - 0.5 * np.exp(-((x - 2.0) ** 2 + (y + 1.0) ** 2) / 3.0)


def digest(a):
    return hashlib.sha256(np.round(np.asarray(a, np.float64), 5).tobytes()).hexdigest()[:16]


def coords(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    return co.reshape(-1, 3)


if mode in ('make', 'place'):
    sys.path.insert(0, kit)
    from flora import under

if mode == 'make':
    for kind, K in under.KINDS.items():
        a, b, c = under.make(kind, seed=1), under.make(kind, seed=1), under.make(kind, seed=2)
        v0 = coords(a['lods'][0].data)
        res[kind] = dict(tris=a['tris'], budget=list(K['budget']), size_m=a['size_m'], low=float(v0[:, 2].min()), range=list(K['size']),
                         same=all(x == y for x, y in zip(a['lods'], b['lods'])), hash=digest(v0), other=digest(coords(c['lods'][0].data)),
                         meshes=len({o.data.name for o in a['lods']}), linked=sum(len(o.users_scene) for o in a['lods']),
                         counted=[len(o.data.loop_triangles) or (o.data.calc_loop_triangles() or len(o.data.loop_triangles)) for o in a['lods']])
    up, flat = under.make('seedgrass', seed=3), under.make('seedgrass', seed=3, trodden=0.9)
    res['_trodden'] = [up['size_m'][2], flat['size_m'][2]]
    wet = under.make('tussock', seed=1, wet=0.7)
    res['_wet'] = [m.node_tree.nodes['UNDER_wet'].outputs[0].default_value for m in wet['lods'][0].data.materials]
    res['_kinds'] = sorted(under.kinds())
    res['_places'] = sorted(under.places())
    res['_floors'] = sorted(under.floors())
    res['_from'] = {k: len(v) for k, v in under.places().items()}
    res['_meshes'] = len(bpy.data.meshes)

if mode == 'place':
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    n = 121
    X, Y = np.meshgrid(np.linspace(-6, 6, n), np.linspace(-6, 6, n))
    V = np.stack([X, Y, height(X, Y)], -1).reshape(-1, 3).astype(np.float32)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1))
    q = np.stack([j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i], -1).reshape(-1, 4)
    me = bpy.data.meshes.new('ground')
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    me.loops.add(len(q) * 4)
    me.polygons.add(len(q))
    me.polygons.foreach_set('loop_start', (np.arange(len(q)) * 4).astype(np.int32))
    me.loops.foreach_set('vertex_index', q.ravel().astype(np.int32))
    me.update(calc_edges=True)
    ground = bpy.data.objects.new('ground', me)
    bpy.context.scene.collection.objects.link(ground)
    line = np.stack([np.linspace(-6, 6, 30), 0.8 * np.sin(np.linspace(-6, 6, 30) / 2.0) - 3.0], -1)
    cam = np.array([[-5.0, 4.0], [0.0, 4.5], [5.0, 4.0]])
    G = under.Ground(ground, passes=[line], pass_width=1.0, near=cam)
    faces0 = len(me.polygons)
    fl = under.floor(G, 'conifer', seed=4, wet=0.6, fine_m=1.0, fine_cell=0.05)
    fields = fl['fields'] + under.cover(G, 'conifer', seed=4, wet=0.6)
    fields += under.cover(G, 'meadow', seed=4, density=0.25, only=['turf', 'long grass', 'herbs'])
    res['faces'] = [faces0, len(me.polygons)]
    res['wet'] = float(fl['material'].node_tree.nodes['UNDER_wet'].outputs[0].default_value)
    res['wet_word'] = [fl['material'].get('wet'), under._material('foliage', 0.0).get('wet'), under._material('foliage', 0.6).get('wet')]
    res['principled'] = sum(1 for nd in fl['material'].node_tree.nodes if nd.type == 'BSDF_PRINCIPLED')
    res['masks'] = sorted(G.masks)
    res['cost'] = under.cost(fields)
    dg = bpy.context.evaluated_depsgraph_get()
    seen = {}
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent is not None:
            m = inst.matrix_world
            seen.setdefault(inst.parent.original.name, {})[(m[0][3], m[1][3])] = (inst.object.original.name, m[2][3])
    rows, allp = [], []
    for ob in fields:
        p = coords(ob.data)
        idx = np.empty(len(p), np.int32)
        ob.data.attributes['idx'].data.foreach_get('value', idx)
        lod = np.empty(len(p), np.int32)
        ob.data.attributes['lod'].data.foreach_get('value', lod)
        names = list(ob['under_sources'])
        dev = np.abs(p[:, 2] + ob['under_sink'] - height(p[:, 0], p[:, 1]))
        d = G._at(G.cam, p[:, :2].astype(float))
        got = seen.get(ob.name, {})
        wrong = missing = 0
        for k in range(len(p)):
            hit = got.get((float(p[k, 0]), float(p[k, 1])))
            if hit is None:
                missing += 1
            elif hit[0] != names[idx[k]] or abs(hit[1] - p[k, 2]) > 1e-4:
                wrong += 1
        on = G._at(G.edge, p[:, :2].astype(float)) < 0
        trod = np.array([bpy.data.objects[q]['under_trodden'] > 0 for q in names])[idx]
        rows.append(dict(layer=ob['under_layer'], n=len(p), dev=float(dev.max()), wrong=wrong, missing=missing, instances=len(got),
                         lod_near=int(lod[d < 2.0].max()) if (d < 2.0).any() else -1, lod_far=int(lod[d > 9.0].min()) if (d > 9.0).any() else -1,
                         on_pass=int(on.sum()), flat_on=int((trod & on).sum()), flat_off=int((trod & ~on).sum()), sources=len(names), per_lod=[int((lod == q).sum()) for q in range(3)], stored=list(ob['under_instances'])))
        allp.append(p)
    res['fields'] = rows
    res['hash'] = digest(np.concatenate(allp))
    # meshes in use: a scanned model's mesh stays in the file once it was taken from the library (assets._model_meshes),
    # also where a wet or trodden source works on a copy of it
    res['meshes'] = sum(1 for m in bpy.data.meshes if m.users)
    res['meshes_all'] = len(bpy.data.meshes)
    res['source_objects'] = len(under._sources_collection().objects)
    res['tolerance'] = under.TOLERANCE_M
    # a recipe of one's own, a scan that this kit may not have, ivy on a post
    own = under.cover(G, [under._L('own', [('scan_fern', 1), ('dock', 1)], 0.5, 'clumped')], seed=2)
    res['own'] = [o['under_instances'][:] for o in own]
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.2, depth=3.0, location=(4.0, 4.0, float(height(4.0, 4.0)) + 1.4))
    post = bpy.context.active_object
    bpy.context.view_layer.update()
    ivy = under.climb(post, seed=1, height=2.0, cover=0.5, foot=float(height(4.0, 4.0)))
    iv = coords(ivy.data)
    r = np.linalg.norm(iv[:, :2] - np.array([4.0, 4.0]), axis=1)
    res['ivy'] = dict(tris=int(ivy['under_tris']), rmin=float(r.min()), rmax=float(r.max()), top=float(iv[:, 2].max() - height(4.0, 4.0)), parent=ivy.parent.name)
    water = under.floor(G, 'ditch', seed=4, litter=0, fine_m=0, water=0.8)['water']
    wv = coords(water.data)
    bed = height(wv[:, 0], wv[:, 1])
    gx, gy = np.meshgrid(np.linspace(-6, 6, 61), np.linspace(-6, 6, 61))
    res['water'] = dict(area=float(water['under_area_m2']), over=float((wv[:, 2] - bed).max()), under=float((wv[:, 2] - bed).min()),
                        bed=float(bed.mean()), ground=float(height(gx, gy).mean()), lowest=float(height(gx, gy).min()), level=float(wv[:, 2].min()))
    # one ground with a course: a piece that names its part and its kinds and has a slot per kind; a paving lies on
    # its road of 4 m and, as its edge layer says, on the first of the land beside it (to 3 m from the middle)
    n = 41
    gx, gy = np.meshgrid(np.linspace(-10, 10, n), np.linspace(-10, 10, n))
    pm = bpy.data.meshes.new('piece')
    pm.from_pydata(np.stack([gx.ravel() + 40.0, gy.ravel(), np.zeros(n * n)], 1).tolist(), [],
                   [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)])
    pm.update()
    pm.attributes.new('kind', 'INT', 'POINT').data.foreach_set('value', np.where(np.abs(gx.ravel()) <= 2.0, 0, 1).astype(np.int32))
    piece = bpy.data.objects.new('piece', pm)
    bpy.context.scene.collection.objects.link(piece)
    piece['part'], piece['kinds'] = 'left', ['asphalt', 'grass']
    paving = bpy.data.materials.new('paving')
    paving['paving'] = '{}'
    pm.materials.append(paving)
    pm.materials.append(None)                                    # the slot of the grass: empty until a floor fills it
    cen = np.empty(len(pm.polygons) * 3, np.float32)
    pm.polygons.foreach_get('center', cen)
    pm.polygons.foreach_set('material_index', np.where(np.abs(cen.reshape(-1, 3)[:, 0] - 40.0) < 3.0, 0, 1).astype(np.int32))
    bpy.context.view_layer.update()
    G2 = under.Ground([piece], passes=[np.array([[40.0, -10.0], [40.0, 10.0]])], pass_width=4.0, near=np.array([[44.0, -10.0], [44.0, 10.0]]))
    f2 = under.floor(G2, 'verge', seed=1, water=0.9, fine_m=1.5, fine_cell=0.1)
    c2 = under.cover(G2, 'verge', seed=1, only=['turf', 'tussocks', 'far grass'])
    idx = np.empty(len(pm.polygons), np.int32)
    pm.polygons.foreach_get('material_index', idx)
    cen = np.empty(len(pm.polygons) * 3, np.float32)
    pm.polygons.foreach_get('center', cen)
    cx = np.abs(cen.reshape(-1, 3)[:, 0] - 40.0)
    names = np.array([m.name if m else '' for m in pm.materials], object)
    pts = np.concatenate([coords(o.data) for o in f2['fields'] + c2])
    res['piece'] = dict(slots=names.tolist(), paving_faces=int((names[idx] == 'paving').sum()), road_keeps=bool((names[idx[cx < 3.0]] == 'paving').all()),
                        land_floor=bool(all(q.startswith('UNDER_floor') for q in names[idx[cx > 3.0]])), water=f2['water'] is None,
                        on_road=int((np.abs(pts[:, 0] - 40.0) < 1.9).sum()), plants=int(len(pts)), polys=int(len(pm.polygons)),
                        far=[o['under_instances'][:] for o in c2 if o['under_layer'] == 'far grass'])
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'under.blend'), compress=False)

if mode == 'open':                                   # the saved file, opened with scripts off and without the kit
    assert 'flora' not in sys.modules and 'assets' not in sys.modules
    dg = bpy.context.evaluated_depsgraph_get()
    count = {}
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent is not None:
            count[inst.parent.original.name] = count.get(inst.parent.original.name, 0) + 1
    res['fields'] = {o.name: [sum(o['under_instances'][:]), count.get(o.name, 0)] for o in bpy.data.objects if 'under_instances' in o}
    res['drivers'] = sum(len(b.animation_data.drivers) for coll in (bpy.data.objects, bpy.data.materials, bpy.data.node_groups, bpy.data.meshes)
                         for b in coll if b.animation_data)
    res['texts'] = len(bpy.data.texts)
    res['handlers'] = sum(len(getattr(bpy.app.handlers, h)) for h in ('frame_change_pre', 'frame_change_post', 'render_pre', 'depsgraph_update_post'))
    res['unpacked'] = [i.name for i in bpy.data.images if i.source == 'FILE' and i.packed_file is None]
    res['images'] = sum(i.source == 'FILE' and i.packed_file is not None for i in bpy.data.images)
    res['script_nodes'] = sum(1 for m in bpy.data.materials if m.node_tree for nd in m.node_tree.nodes if nd.type == 'SCRIPT')
    res['libraries'] = len(bpy.data.libraries)
    res['wet_nodes'] = sum(1 for m in bpy.data.materials if m.node_tree and 'UNDER_wet' in m.node_tree.nodes)
    res['missing_wet'] = [m.name for m in bpy.data.materials if 'under_wet' in m
                          and (not m.node_tree or 'UNDER_wet' not in m.node_tree.nodes)]
    g = bpy.data.objects['ground']
    res['attributes'] = sorted(a.name for a in g.data.color_attributes)
    res['ivy'] = len(bpy.data.objects['UNDER_climb_Cylinder_s1'].data.polygons)

with open(os.path.join(out, mode + '.json'), 'w') as f:
    json.dump(res, f)
print('UNDER_TEST', mode, 'written')
