# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A dressed walker, from the licensed test clips through to the saved meshes with scripts off."""
import shutil

from _gfx import blend, data, py, root, run, tree

kit = tree / 'kit' / 'people'
lib = shutil.copytree(data / 'mocap', root / 'mocap')
run([py, kit / 'library.py', 'bake', lib])
path = root / 'actor.blend'
hand = data.parent / 'closeup' / 'hand_hm08_L.npz'
assert hand.is_file()

common = r'''
import bpy
import numpy as np
import sys

def vertices(obj):
    points = np.empty(3 * len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get('co', points)
    return points.reshape(-1, 3)

def world(name):
    obj = bpy.data.objects['PG_guide_' + name].evaluated_get(bpy.context.evaluated_depsgraph_get())
    M = np.array(obj.matrix_world)
    return vertices(obj) @ M[:3, :3].T + M[:3, 3]

def samples():
    result = []
    for f in (1, 9, 17, 25):
        bpy.context.scene.frame_set(f)
        result.append(np.vstack([world(layer) for layer in ('jacket', 'hand.L', 'hand.R', 'shoes')]))
    assert np.isfinite(result).all()
    return np.array(result)
'''
make = common + r'''
import os
folder, library, asset, path = sys.argv[sys.argv.index('--') + 1:]
os.environ['C2V_CLOSEUP_HAND'] = asset
sys.path.insert(0, folder)
import dressed, figures, measure, mocap, people

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 48
figures.use_library(library)
guide = dressed.figure('PG_guide', 'wait', height=1.84, build=.65, wear='jacket', pose={'L': 'open'})
other = dressed.figure('PG_other', 'wait', height=1.62, build=-.65, wear='shirt', pose={'R': 'point'})
for arm, height, wear in [(guide, 1.84, 'jacket'), (other, 1.62, 'shirt')]:
    assert set(arm.pose.bones.keys()) == set(mocap.NAMES)
    assert np.isclose(arm.scale.z * arm.data.bones['head'].tail_local.z, height)
    for side in 'LR':
        for bone in ('upper_arm', 'forearm'):
            ratio = arm.scale.z * arm.data.bones[bone + '.' + side].length / height
            assert np.isclose(ratio, dressed.MEASURES[bone.replace('_', ' ')][0])
    layers = {ob.name[len(arm.name) + 1:]: ob for ob in arm.children}
    assert {wear, 'skin', 'hair', 'eyes', 'brows', 'shoes', 'hand.L', 'hand.R'} <= layers.keys()
    for key, ob in layers.items():
        assert ob.data.uv_layers and any(m.type == 'ARMATURE' and m.object == arm for m in ob.modifiers)
        if key.startswith('hand.'):
            assert 'cu_rest' in ob.data.attributes and key in ob.vertex_groups
        else:
            assert any(n.type == 'TEX_IMAGE' and n.image.packed_file for n in ob.active_material.node_tree.nodes)
    cloth = layers[wear]
    assert 'creases' in cloth.data.attributes and 'gather' in cloth.data.attributes
    assert not figures.drivers(figures.parts(arm))
# Body depth and finger poses change in the bind meshes, independently of armature scale.
def rest(arm, part):
    return vertices(bpy.data.objects[arm.name + '_' + part])
assert np.ptp(rest(guide, 'skin')[:, 1]) > np.ptp(rest(other, 'skin')[:, 1])
for side in 'LR':
    assert not np.allclose(rest(guide, 'hand.' + side), rest(other, 'hand.' + side))
figures.remove([other])

# Reuse the same body with a different recording, leaving the crowd's cached motion alone.
original = figures.action_data('walk_a')['quat'].copy()
figures.set_action(guide, 'walk_a')
np.testing.assert_array_equal(original, figures.action_data('walk_a')['quat'])
figures.walk(guide, [(0, 0), (0, -5)], 1, 48, ground=.5)
assert guide.animation_data.action and not figures.drivers(figures.parts(guide))
report = measure.check(guide)
assert report['action'] == 'walk_a' and not report['unobserved'], report['unobserved']
assert not report['findings'], report['findings']
assert figures.measure_slide(guide, 1, 48)['runs'] >= 2
# Check the evaluated shoe surfaces too. The two sole landmarks alone can miss a toe below the floor.
heights, wrists = [], []
for f in range(1, 49):
    sc.frame_set(f)
    heights.append((world('shoes')[:, 2].min() - .5) * 1000)
    wrists.append(world('hand.L').mean(0) - np.array(guide.matrix_world.translation))
assert min(heights) >= -people.SINK_MM and max(heights) <= people.FLOOR_MM, heights
assert np.ptp(wrists, axis=0).max() > guide.data.bones['hand.L'].length * guide.scale.z
print('Shoe heights in mm', min(heights), max(heights))
np.save(path + '.npy', samples())
bpy.ops.wm.save_as_mainfile(filepath=path)
'''
out = blend(make, kit, lib, hand, path)
print(next(line for line in out.splitlines() if line.startswith('Shoe heights')))

# A fresh Blender reads the file without importing the kit or seeing the clip library.
shutil.rmtree(lib)
reopen = common + r'''
assert not bpy.app.autoexec_fail
maps = [img for img in bpy.data.images if img.source == 'FILE']
assert maps and all(img.packed_file for img in maps)
np.testing.assert_allclose(samples(), np.load(sys.argv[-1] + '.npy'), atol=1e-5)
'''
blend(reopen, path, src=path)
print('figure_body ok')
