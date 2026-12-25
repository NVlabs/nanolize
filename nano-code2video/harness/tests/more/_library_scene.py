# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Blender side of tests/more/library_models.py: builds a small scene from library models and cut-outs, saves it,
and in a second run opens the saved file and says what it still has.

    blender -b --factory-startup -P _library_scene.py -- build KIT OUT.blend MODEL ATLAS [PICTURE.jpg]
    blender -b --disable-autoexec OUT.blend -P _library_scene.py -- check KIT OUT.blend [PICTURE.jpg]

Every line that starts with RESULT is a JSON object the test reads."""
import json
import os
import sys

import bpy

args = sys.argv[sys.argv.index('--') + 1:]
mode, kit, out = args[0], args[1], args[2]
sys.path.insert(0, kit)


def tris(me):
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def picture(path, px=480):
    """A small CPU render; returns the mean and the spread of the picture's values."""
    import numpy as np
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = px, px * 9 // 16, 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(-1, 4)[:, :3]
    return dict(mean=float(a.mean()), spread=float(a.std()), green=float((a[:, 1] > a[:, 0] * 1.08).mean()))


def state():
    """What the file holds of the library: meshes by thing and level, materials, pictures and whether they are packed."""
    imgs = [i for i in bpy.data.images if i.source == 'FILE' and i.users]
    return dict(objects=len(bpy.data.objects),
                meshes=sorted(m.name for m in bpy.data.meshes if m.get('asset_model') and m.users),
                materials=sorted(m.name for m in bpy.data.materials if (m.get('asset_model') or m.get('asset_atlas')) and m.users),
                images=sorted(i.name for i in imgs), unpacked=sorted(i.name for i in imgs if i.packed_file is None),
                no_pixels=sorted(i.name for i in imgs if not i.has_data and (i.size[0] == 0 or len(i.pixels) == 0)),
                libraries=len(bpy.data.libraries), texts=len(bpy.data.texts),
                drivers=sum(len(b.animation_data.drivers) for coll in (bpy.data.objects, bpy.data.materials, bpy.data.meshes)
                            for b in coll if b.animation_data))


if mode == 'build':
    import assets
    name, atl = args[3], args[4]
    it = assets.info(name)
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    res = dict(found=name in assets.find('model', it['group'].split()[0]), pieces=len(it['pieces']))
    a = assets.model(name)
    after_first = (len(bpy.data.meshes), len(bpy.data.materials), len(bpy.data.images))
    b = assets.model(name, collection='SECOND')
    res['shared'] = all(x.data == y.data for x, y in zip(a, b)) and len(a) == len(b) == len(it['pieces'])
    res['new_objects'] = not any(x == y for x, y in zip(a, b))
    res['nothing_new'] = after_first == (len(bpy.data.meshes), len(bpy.data.materials), len(bpy.data.images))
    res['in_scene'] = all(o.name in sc.collection.objects for o in a) and all(o.name in bpy.data.collections['SECOND'].objects for o in b)
    res['homes'] = len({tuple(round(v, 3) for v in o.location) for o in a}) == len(a)
    for i, o in enumerate(b):
        o.location.y += 1.3 * max(p['size_m'][1] for p in it['pieces']) * (1 + len(it['pieces']) ** 0.5)
    one = assets.model(name, only=0)
    res['only'] = len(one) == 1 and tuple(one[0].location) == (0.0, 0.0, 0.0) and one[0].data == a[0].data
    bpy.data.objects.remove(one[0])
    mats_before, imgs_before = len(bpy.data.materials), len(bpy.data.images)
    light = assets.model(name, collection=False, lod=9)
    res['lod_tris'] = [[tris(x.data), tris(y.data)] for x, y in zip(a, light)]
    res['lod_levels'] = [int(y['asset_lod']) for y in light]
    res['lod_same_material'] = all([m.name for m in x.data.materials] == [m.name for m in y.data.materials] for x, y in zip(a, light))
    res['lod_nothing_new'] = (mats_before, imgs_before) == (len(bpy.data.materials), len(bpy.data.images))
    res['lod_unlinked'] = all(len(y.users_collection) == 0 for y in light)
    for y in light:
        bpy.data.objects.remove(y)
    # the origin of every thing is where it meets the ground
    res['on_ground'] = [round(min(v.co.z for v in o.data.vertices), 3) for o in a]
    # ---- cut-outs
    mat, cs = assets.atlas(atl)
    mat2, _ = assets.atlas(atl)
    res['atlas_once'] = mat == mat2 and len(cs) == assets.info(atl)['cards']
    m1, m2 = assets.card_mesh(atl, cs[0]['name'], bend=0.6), assets.card_mesh(atl, 0, bend=0.6)
    flat = assets.card_mesh(atl, cs[0])
    res['card_once'] = m1 == m2 and m1 != flat
    res['card_size'] = [round(max(v.co.x for v in flat.vertices) - min(v.co.x for v in flat.vertices), 4),
                        round(max(v.co.y for v in flat.vertices) - min(v.co.y for v in flat.vertices), 4), cs[0]['size_m'], cs[0].get('side', 'bottom')]
    res['card_flat'] = max(abs(v.co.z) for v in flat.vertices) < 1e-6 and min(v.co.y for v in flat.vertices) > -0.05 * max(cs[0]['size_m'])
    res['card_bent'] = min(v.co.z for v in m1.vertices) < -0.05 * max(cs[0]['size_m'])
    res['card_up'] = all(p.normal.z > 0.3 for p in m1.polygons) and all(p.normal.z > 0.99 for p in flat.polygons)
    uv = flat.uv_layers[0].data
    us, vs = [d.uv[0] for d in uv], [d.uv[1] for d in uv]
    res['card_uv'] = [round(min(us), 4), round(min(vs), 4), round(max(us), 4), round(max(vs), 4)] == [round(v, 4) for v in cs[0]['uv']]
    res['card_material'] = flat.materials[0] == mat
    lo = min(o.location.x for o in a) - 0.6
    for i, c in enumerate(cs[:6]):                      # a row of cut-outs standing up beside the model, enlarged to be seen
        ob = bpy.data.objects.new('CARD_%d' % i, assets.card_mesh(atl, c, bend=0.5, fold=0.15))
        k = 0.5 / max(c['size_m'])
        ob.scale = (k, k, k)
        ob.rotation_euler = (1.2, 0, 0.3 * i)
        ob.location = (lo - 0.45 * i, -0.5, 0.05)
        sc.collection.objects.link(ob)
    # ---- a floor, a sun, a camera
    import bmesh
    from mathutils import Vector
    me = bpy.data.meshes.new('floor')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    bm.to_mesh(me)
    bm.free()
    sc.collection.objects.link(bpy.data.objects.new('floor', me))
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (0.8, 0, -1.0)
    sc.collection.objects.link(sun)
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
    sc.world = world
    pts = [o.matrix_basis @ Vector(c) for o in bpy.data.objects if o.type == 'MESH' and o.name != 'floor' for c in o.bound_box]
    lo3, hi3 = Vector(map(min, *pts)), Vector(map(max, *pts))
    mid, rad = (lo3 + hi3) / 2, (hi3 - lo3).length / 2
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = 35
    d = Vector((-0.45, -0.75, 0.48)).normalized()
    cam.location = mid + d * rad * 2.6
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    res['state'] = state()
    if len(args) > 5:
        res['picture'] = picture(args[5])
    bpy.ops.wm.save_as_mainfile(filepath=out)             # no pack_all: what came from the library is packed already
    print('RESULT ' + json.dumps(res))
elif mode == 'check':
    res = dict(state=state(), autoexec=bool(bpy.app.autoexec_fail) or bpy.context.preferences.filepaths.use_scripts_auto_execute)
    shared = {}
    for o in bpy.data.objects:
        if o.get('asset_model'):
            shared.setdefault((o['asset_piece'], int(o['asset_lod'])), set()).add(o.data.name)
    res['one_mesh_per_thing'] = all(len(v) == 1 for v in shared.values()) and len(shared) > 0
    if len(args) > 3:
        res['picture'] = picture(args[3])
    if len(args) > 4:                                    # the kit again, in the opened file: nothing is taken a second time
        import assets
        n = (len(bpy.data.meshes), len(bpy.data.materials), len(bpy.data.images))
        more = assets.model(args[4], collection=False)
        res['again_shared'] = n == (len(bpy.data.meshes), len(bpy.data.materials), len(bpy.data.images)) and \
            all(o.data.name in shared[(o['asset_piece'], 0)] for o in more)
    print('RESULT ' + json.dumps(res))
