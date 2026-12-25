# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""In Blender, on a CPU, small pictures: the share of the picture in which the view meets a package's clear things
(kit/idpass.py, `clear_share`). A fridge: a glass door of one package, three bottles of clear glass of another
behind it, a shelf behind those. A curtain: 40 clear beads of one package before a wall.

    blender -b --factory-startup -P _idpass_layers_blend.py -- TREE OUT
"""
import math
import os
import sys

import bpy

tree, out = sys.argv[sys.argv.index('--') + 1:][:2]
sys.path.insert(0, os.path.join(tree, 'kit'))
import idpass  # noqa: E402

RX, RY = 320, 180
NAMES = ['other', 'DOOR', 'BOTTLES', 'SHELF', 'BEADS', 'WALL']
W, H = 0.72, 0.405              # 50 mm on a 36 mm frame: the picture is 0.72 of the distance wide and 0.405 of it high


def package(o):
    u = o.name.upper()
    for i, k in enumerate(NAMES[1:], 1):
        if u.startswith(k + '_'):
            return i
    return 0


def box(name, at, size, clear=False):
    x, y, z = (v / 2.0 for v in size)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    ob = bpy.data.objects.new(name, me)
    ob.location = at
    bpy.context.scene.collection.objects.link(ob)
    if clear:
        ob[idpass.CLEAR] = 1
    return ob


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
    cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
    sc.collection.objects.link(cam)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.clip_end = 500
    sc.camera = cam
    return sc


def count(sc, name):
    idpass.prepare(sc)
    return idpass.count(sc, os.path.join(out, name), NAMES, package, RX, RY)[0]


# ---- the fridge: the door 2 m away fills the picture, the bottles stand 3 m away, the shelf 4 m away
sc = scene()
box('DOOR_pane', (0, 2, 0), (3.0, 0.01, 2.0), clear=True)
for i, x in enumerate((-0.5, 0.0, 0.5)):
    box('BOTTLES_%d' % i, (x, 3, 0), (0.2, 0.01, 0.5), clear=True)
box('SHELF_back', (0, 4, 0), (6, 0.1, 4))
res = count(sc, 'fridge.exr')
by = res['by_package']
print('FRIDGE', {k: v for k, v in by.items() if 'clear_share' in v}, res['clear'])
bottles = 3 * 0.2 * 0.5 / (W * 3 * H * 3)
assert abs(by['BOTTLES']['clear_share'] - bottles) < 0.1 * bottles, ('the bottles behind the door', by['BOTTLES'], bottles)
assert by['DOOR']['clear_share'] > 0.99 and by['SHELF']['pixel_share'] > 0.99 and 'clear_share' not in by['SHELF'], by
assert res['clear']['things']['DOOR_pane'] > 0.99 and res['clear']['things']['BOTTLES_0'] == 0, ('first surfaces, as they were', res['clear'])
assert max(by['BOTTLES']['pixel_share'], by['BOTTLES']['clear_share']) >= .001, 'must_see reads this'
print('a clear thing behind another package\'s clear thing has its share ok')

# ---- the curtain: 40 beads in a row, 2 m away; more than are reported by name
sc = scene()
n = 40
for i in range(n):
    box('BEADS_%02d' % i, (-0.6 + 1.2 * i / (n - 1), 2, 0), (0.02, 0.01, 0.4), clear=True)
box('WALL_back', (0, 4, 0), (6, 0.1, 4))
res = count(sc, 'curtain.exr')
by, c = res['by_package'], res['clear']
print('CURTAIN', by['BEADS'], c['pixel_share'], len(c['things']))
assert len(c['things']) == idpass.MOST + 1 and '(%d more)' % (n - idpass.MOST) in c['things'], c
assert abs(by['BEADS']['clear_share'] - c['pixel_share']) < 1e-12 and c['pixel_share'] > 0, ('all 40 beads are its own', by['BEADS'], c['pixel_share'])
assert c['things']['(%d more)' % (n - idpass.MOST)] > 0, c
print('clear things beyond those reported by name are credited ok')
print('IDPASS LAYERS OK')
