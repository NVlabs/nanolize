# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""In Blender, on a CPU, small pictures: kit/assets.py `shaped` lays a material of pbr() out at the physical shape of
its patch, and pbr() alone gives what it gave. The library is made up here: one picture of 64 x 128 pixels with a square pattern that repeats every 32
pixels both ways, so that on a patch of 1 x 2 m the pattern must repeat every 0.5 m along both sides. The period
is read from the rendered picture (64 pixels to the metre) along both of its sides.

    blender -b --factory-startup -P _surface_patch_blend.py -- TREE OUT
"""
import json
import math
import os
import sys

import bpy
import numpy as np

tree, out = sys.argv[sys.argv.index('--') + 1:][:2]
os.environ['C2V_ASSETS'] = out
sys.path.insert(0, os.path.join(tree, 'kit'))
import assets  # noqa: E402

PX = 256                # the picture is 4 m wide and high: 64 pixels to the metre


def library():
    """Three records of one picture: `tall` has only its pixels, `source` has the two sides the source gave,
    `square` is a patch its source calls square in a picture that is not; `even` is a square picture."""
    u, v = np.meshgrid(np.arange(64), np.arange(128))
    a = 0.5 + 0.2 * np.where(u % 32 < 16, 1, -1) + 0.2 * np.where(v % 32 < 16, 1, -1)
    for name, pix in (('tall', a), ('even', a[:64])):
        h, w = pix.shape
        im = bpy.data.images.new(name, w, h)
        rgba = np.ones((h, w, 4), np.float32)
        rgba[:, :, :3] = pix[::-1, :, None]
        im.pixels.foreach_set(rgba.ravel())
        im.filepath_raw, im.file_format = os.path.join(out, 'pbr', name + '.png'), 'PNG'
        os.makedirs(os.path.dirname(im.filepath_raw), exist_ok=True)
        im.save()
    rec = dict(kind='pbr', group='test', tags=[], desc='', files=dict(color='pbr/tall.png'), resolution=[64, 128], size_m=1.0)
    items = [dict(rec, id='tall'), dict(rec, id='source', resolution=[64, 64], extent_m=[1.0, 2.0]), dict(rec, id='square', extent_m=[1.0, 1.0]),
             dict(rec, id='even', files=dict(color='pbr/even.png'), resolution=[64, 64])]
    json.dump(dict(items=items), open(os.path.join(out, 'index.json'), 'w'))


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CYCLES', 'CPU', 8, False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = PX, PX, 100
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    sc.world = w
    cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 4.0
    sc.collection.objects.link(cam)
    sc.camera = cam
    bpy.ops.mesh.primitive_cube_add(size=1)
    block = bpy.context.object
    block.scale = (6, 6, 6)                 # larger than the picture: a face fills it; the kit's coordinates are metres all the same
    return sc, cam, block


VIEWS = dict(top=((0, 0, 20), (0, 0, 0)), front=((0, -20, 0), (math.radians(90), 0, 0)), side=((20, 0, 0), (math.radians(90), 0, math.radians(90))))


def periods(sc, cam, view, name):
    """The period of the pattern in metres along the picture's width and along its height."""
    cam.location, cam.rotation_euler = VIEWS[view]
    sc.render.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False)
    a = np.empty(PX * PX * 4, np.float32)
    im.pixels.foreach_get(a)
    y = a.reshape(PX, PX, 4)[:, :, :3].mean(2)
    got = []
    for axis in (0, 1):                     # mean over the rows leaves the pattern across; over the columns, the one up
        prof = y.mean(axis) - y.mean()
        k = int(np.abs(np.fft.rfft(prof))[1:].argmax()) + 1
        got.append(PX / k / 64.0)
    return got


def surface(block, set_name, shape=True, aspect=None, **more):
    opts = dict(displacement='none', break_tiling=0.0, variation=0.0, per_object=False, ao=0.0)
    opts.update(more)
    m = assets.pbr('TEST_' + set_name, set_name, **opts)
    if shape:
        assert assets.shaped(m, aspect) is m
    block.data.materials.clear()
    block.data.materials.append(m)
    return m


def patched(m):
    return sorted(n.name for n in m.node_tree.nodes if 'patch' in n.name)


library()
assert [assets.patch_aspect(k) for k in ('tall', 'source', 'square', 'even')] == [2.0, 2.0, 1.0, 1.0]
sc, cam, block = scene()
near = lambda got, want: all(abs(g - w) < 0.03 for g, w in zip(got, want))        # noqa: E731  (half a pixel is 0.008 m)

# ---- a floor (one flat projection): the pattern is square, 0.5 m both ways; a patch its source calls 1 x 2 m as well
for set_name in ('tall', 'source'):
    surface(block, set_name, mapping='object', axis='z')
    got = periods(sc, cam, 'top', 'floor_' + set_name)
    print('FLOOR', set_name, got)
    assert near(got, (0.5, 0.5)), (set_name, got)
surface(block, 'tall', mapping='object', axis='z', scale_m=0.5)
assert near(periods(sc, cam, 'top', 'floor_half'), (0.25, 0.25)), 'scale_m is the width, the height follows'
surface(block, 'tall', mapping='object', axis='z', rotation_deg=90)
assert near(periods(sc, cam, 'top', 'floor_turned'), (0.5, 0.5)), 'turned in metres, before the picture has its shape'
print('a flat projection lays the patch out at its two sides ok')

# ---- a block (the box projection): every side shows the pattern square
for view in ('top', 'front', 'side'):
    surface(block, 'tall', mapping='box')
    got = periods(sc, cam, view, 'box_' + view)
    print('BOX', view, got)
    assert near(got, (0.5, 0.5)), (view, got)
print('the box projection lays the patch out at its two sides on all three sides ok')

# ---- what stays as it was: pbr() alone, a square patch, a patch the source calls square, the UV mapping, a second call
m = surface(block, 'tall', shape=False, mapping='object', axis='z')
old = periods(sc, cam, 'top', 'floor_old')
assert not patched(m) and 'asset_aspect' not in m and near(sorted(old), (0.25, 0.5)), ('pbr() alone is the square layout of before', old, patched(m))
count = len(m.node_tree.nodes)
assert assets.shaped(m, 1.0) is m and not patched(m), 'aspect 1 is the square'
for set_name, mapping in (('even', 'object'), ('square', 'object'), ('even', 'box'), ('square', 'box'), ('tall', 'uv')):
    m = surface(block, set_name, mapping=mapping)
    assert not patched(m), (set_name, mapping, patched(m))
    assert mapping != 'object' or len(m.node_tree.nodes) == count, (set_name, len(m.node_tree.nodes), count)
for set_name, mapping in (('tall', 'box'), ('source', 'object')):
    m = surface(block, set_name, mapping=mapping)
    n = len(m.node_tree.nodes)
    assert patched(m) and m['asset_aspect'] == 2.0 and len(assets.shaped(m).node_tree.nodes) == n, (set_name, mapping, patched(m))
print('pbr() alone, a square patch and the UV mapping get the material they always got ok')
print('SURFACE PATCH OK')
