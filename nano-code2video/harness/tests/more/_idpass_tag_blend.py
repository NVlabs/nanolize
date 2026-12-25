# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""In Blender, on a CPU, one small picture: a block with a modifier is counted (kit/idpass.py), then counted again
under another label. The dependency graph says what it made again for the block between the two counts: the object
(its label), not its geometry.

    blender -b --factory-startup -P _idpass_tag_blend.py -- TREE OUT
"""
import math
import os
import sys

import bpy

tree, out = sys.argv[sys.argv.index('--') + 1:][:2]
sys.path.insert(0, os.path.join(tree, 'kit'))
import idpass  # noqa: E402

RX, RY = 64, 36

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam)
cam.rotation_euler = (math.radians(90), 0, 0)
sc.camera = cam
me = bpy.data.meshes.new('BLOCK_body')
me.from_pydata([(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [],
               [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
block = bpy.data.objects.new('BLOCK_body', me)
block.location = (0, 6, 0)
sc.collection.objects.link(block)
block.modifiers.new('round', 'SUBSURF').levels = 2          # geometry that is work to make

made = []                                                  # (geometry, object) of every update of the block in the file's own graph


def note(scene, dg):
    if dg.mode == 'VIEWPORT':                              # the render has a graph of its own, which builds everything once
        made.extend((u.is_updated_geometry, u.is_updated_transform) for u in dg.updates if u.id.original == block)


def count(names):
    idpass.prepare(sc)
    return idpass.count(sc, os.path.join(out, 'block.exr'), names, lambda o: names.index('BLOCK') if o.name.startswith('BLOCK_') else 0, RX, RY)[0]


first = count(['other', 'BLOCK'])
bpy.app.handlers.depsgraph_update_post.append(note)
second = count(['other', 'EMPTY', 'BLOCK'])                # the same block under label 2
print('TAG', first['by_package'], second['by_package'], made)
assert first['by_package']['BLOCK']['pixel_share'] > 0.05, first
assert second['by_package']['BLOCK']['pixel_share'] == first['by_package']['BLOCK']['pixel_share'], ('the new label is counted', first, second)
assert second['by_package']['EMPTY']['pixel_share'] == 0, second
print('a block under a new label is counted under it ok')
assert made, 'the graph says what it made again for the block'
assert not any(geometry for geometry, _ in made), ('the label of a count makes the geometry of the block again', made)
print('a new label does not make the geometry again ok')
print('IDPASS TAG OK')
