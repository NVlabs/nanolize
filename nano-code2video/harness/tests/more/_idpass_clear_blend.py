# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""In Blender, on a CPU, small pictures: the count of what a camera sees (kit/idpass.py) looks through what its
maker marked as clear, says which clear things the view passes through, and counts a file without a mark as it
always did. Two subjects: a shop window with a shelf behind it and a house across the street; a tank with a
thing inside, seen through its wall.

    blender -b --factory-startup -P _idpass_clear_blend.py -- TREE OUT
"""
import math
import os
import sys

import bpy

tree, out = sys.argv[sys.argv.index('--') + 1:][:2]
sys.path.insert(0, os.path.join(tree, 'kit'))
import idpass  # noqa: E402

RX, RY = 320, 180
NAMES = ['other', 'WINDOW', 'SHELF', 'STREET', 'TANK', 'FISH']
OLD = {'empty_share', 'pieces_any', 'pieces_ge_64px', 'pieces_ge_16px', 'pieces_ge_256px', 'near_lt_3m', 'mid_3_10m', 'far_ge_10m', 'by_package'}


def package(o):
    u = o.name.upper()
    for i, k in enumerate(NAMES[1:], 1):
        if u.startswith(k + '_'):
            return i
    return 0


def box(name, at, size):
    x, y, z = (v / 2.0 for v in size)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    ob = bpy.data.objects.new(name, me)
    ob.location = at
    bpy.context.scene.collection.objects.link(ob)
    return ob


def scene():
    """An empty file with a camera at the origin that looks along +Y (50 mm on a 36 mm frame: the picture is 0.72 of
    the distance wide and 0.405 of it high)."""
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


def shop(mark):
    """A pane 2 m from the camera fills the picture, with a post of its frame before it; three things on a shelf
    6 m away and a house 16 m away stand behind it."""
    sc = scene()
    pane = box('WINDOW_pane', (0, 2, 0), (3.0, 0.01, 2.0))
    box('WINDOW_post', (0.6, 1.95, 0), (0.1, 0.05, 2.0))
    for i, x in enumerate((-0.6, 0.0, 0.6)):
        box('SHELF_thing%d' % i, (x, 6, 0), (0.4, 0.4, 0.4))
    box('STREET_house', (0, 16, 0), (12, 1, 8))
    mark = dict(mark or {})
    made = mark.pop('material', None)
    if made is not None:                             # the mark on the material the pane is made of (kit/wet.py glass)
        m = bpy.data.materials.new('WINDOW_glass')
        m[idpass.CLEAR] = made
        pane.data.materials.append(m)
    for k, v in mark.items():
        pane[k] = v
    idpass.prepare(sc)
    return sc, idpass.count(sc, os.path.join(out, 'shop.exr'), NAMES, package, RX, RY)[0]


def tank(mark):
    """A tank of four walls on a stand, 3 m away, with a thing inside."""
    sc = scene()
    walls = [box('TANK_wall_front', (0, 3.0, 0), (1.2, 0.01, 0.8)), box('TANK_wall_back', (0, 3.6, 0), (1.2, 0.01, 0.8)),
             box('TANK_wall_left', (-0.6, 3.3, 0), (0.01, 0.6, 0.8)), box('TANK_wall_right', (0.6, 3.3, 0), (0.01, 0.6, 0.8))]
    box('TANK_stand', (0, 3.3, -0.55), (1.2, 0.6, 0.3))
    box('FISH_body', (0, 3.3, 0), (0.3, 0.1, 0.15))
    if mark:
        for w in walls:
            w[idpass.CLEAR] = 1
    idpass.prepare(sc)
    return sc, idpass.count(sc, os.path.join(out, 'tank.exr'), NAMES, package, RX, RY)[0]


def plain(res):
    """The result of a file without a clear thing: the fields it always had, and no others."""
    assert set(res) == OLD and all(set(v) == {'pixel_share', 'pieces_ge_64px'} for v in res['by_package'].values()), res


def share(res, k):
    return res['by_package'][k]['pixel_share']


# ---- the shop window without a mark: the pane is a surface like any other, and the count stops at it (as before)
_, res = shop(None)
plain(res)
assert share(res, 'SHELF') == 0 and share(res, 'STREET') == 0 and res['far_ge_10m'] == 0 and share(res, 'WINDOW') > 0.99, res
closed = dict(res)
print('unmarked pane: the count stops at it ok')

# ---- marked as clear: what stands behind gets the pixels, and the pane is still said
for mark in ({'c2v_clear': 1}, {'wet_layer': 'drops'}):
    _, res = shop(mark)
    assert 0.03 < share(res, 'SHELF') < 0.07 and share(res, 'STREET') > 0.8 and res['far_ge_10m'] == 1 and res['mid_3_10m'] == 3, (mark, res)
    assert 0.04 < share(res, 'WINDOW') < 0.10 and res['near_lt_3m'] == 1, ('the post of the frame is opaque and stays', mark, res)
    c = res.get('clear') or {}
    assert set(c.get('things') or {}) == {'WINDOW_pane'} and abs(c['things']['WINDOW_pane'] - c['pixel_share']) < 1e-9 and c['pixel_share'] > 0.88, c
    assert abs(res['by_package']['WINDOW']['clear_share'] - c['pixel_share']) < 1e-9 and 'clear_share' not in res['by_package']['SHELF'], res['by_package']
print('marked pane: looked through, and reported ok')

# ---- a second count in the same file (the lock asks twice) sees the same picture and says nothing new
sc, res = shop({idpass.CLEAR: 1})
again = idpass.count(sc, os.path.join(out, 'shop2.exr'), NAMES, package, RX, RY)[0]
plain(again)
assert share(again, 'SHELF') == share(res, 'SHELF') and again['far_ge_10m'] == 1, again
print('second count ok')

# ---- a layer of standing water is a surface: it is not looked through, and other values of other properties mean nothing
for mark in ({'wet_layer': 'water'}, {'clear': 1}, {idpass.CLEAR: 0}):
    _, res = shop(mark)
    assert res == closed, (mark, res)
print('other marks: nothing changes ok')

# ---- the mark on the material a pane is made of counts where the object says nothing; the object's own 0 stays
_, res = shop({'material': 1})
assert share(res, 'STREET') > 0.8 and res['far_ge_10m'] == 1 and set((res.get('clear') or {}).get('things') or {}) == {'WINDOW_pane'}, res
for mark in ({'material': 1, idpass.CLEAR: 0}, {'material': 0}):
    _, res = shop(mark)
    assert share(res, 'STREET') == 0 and share(res, 'WINDOW') > 0.99 and 'clear' not in res, (mark, res)
print('a pane of a material marked clear: looked through, unless the object says no ok')

# ---- the tank: the thing inside is seen through the wall only when the walls are marked
_, res = tank(False)
plain(res)
assert share(res, 'FISH') == 0 and share(res, 'TANK') > 0.3, res
_, res = tank(True)
assert share(res, 'FISH') > 0.01 and res['by_package']['FISH']['pieces_ge_64px'] == 1, res
c = res['clear']
assert c['things']['TANK_wall_front'] > 0.3 and c['things']['TANK_wall_back'] == 0 and res['by_package']['TANK']['clear_share'] > 0.3, c
assert share(res, 'TANK') > 0.02, ('the stand is opaque and stays', res)
print('tank: the thing inside is seen through the wall ok')
print('IDPASS CLEAR OK')
