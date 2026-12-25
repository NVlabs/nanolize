# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A mist patch, an empty container and an obscured patch. Test the saved file on a CPU through both
setview and the shot lock. The early crop and must_see must agree, including for a keyed hide_render."""
import os
from pathlib import Path
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import blend, kit, lib, root, write

scene = root / 'scene_s1.blend'
p = root / 'make.py'
p.write_text("""
import bpy, sys
import numpy as np
from pathlib import Path

sys.path.insert(0, %r)
import idpass
from medium import visibility

sc = bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 3
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 256, 144, 100
sc.view_settings.view_transform = 'Standard'
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.5, .55, .6, 1)
sc.frame_end = 9
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('lens'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location.z = 6
cam.data.type, cam.data.ortho_scale = 'ORTHO', 6


def block(name, x, density):
    panel = density is None
    bpy.ops.mesh.primitive_cube_add(size=1.2 if panel else .75, location=(x, 0, 1.5 if panel else 0))
    o = bpy.context.object
    o.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    nodes.remove(nodes['Principled BSDF'])
    v = nodes.new('ShaderNodeEmission' if panel else 'ShaderNodeVolumeAbsorption')
    if not panel:
        v.inputs['Density'].default_value = density
    m.node_tree.links.new(v.outputs[0], nodes['Material Output'].inputs['Surface' if panel else 'Volume'])
    o.data.materials.append(m)
    return o


mist = block('MIST_fog', -1.5, 8)
block('EMPTY_air', 1.5, 0)
block('LOST_fog', 0, 8)
block('PANEL_face', 0, None)
# The camera sees the mist only at mid shot. A new frame evaluation can override a simple hide_render.
for f, hide in [(1, True), (4, False), (7, True)]:
    mist.hide_render = hide
    mist.keyframe_insert('hide_render', frame=f)
# Two other things move, but they cover no pixels.
for name in ('handle', 'hook'):
    sc.collection.objects.link(bpy.data.objects.new(name, None))
for o in (mist, sc.objects['handle'], sc.objects['hook']):
    for f, y in [(1, -.2), (9, .2)]:
        o.location.y = y
        o.keyframe_insert('location', frame=f)
sc.frame_set(5)
path = Path(sys.argv[-1])
bpy.ops.wm.save_as_mainfile(filepath=str(path))
# A failed ablation restores both animation and render settings.
render = idpass.render
def fail(scene, out):
    if mist.hide_render:
        raise RuntimeError('off failed')
    return render(scene, out)
idpass.render = fail
try:
    visibility.measure(sc, path.parent, {'patch': [mist]})
except RuntimeError as e:
    assert str(e) == 'off failed', e
else:
    raise AssertionError('missing failure')
assert not mist.hide_render and sc.cycles.samples == 3
sc.frame_set(1)
assert mist.hide_render
# A tile that changes sign between runs or has no neighbours does not pass.
on = np.zeros((2, 9, 9, 3))
off = on.copy()
off[0] = 1
off[1] = -1
off[1, ::3, ::3] = 1
assert not visibility.changed(on, off).any()
""" % str(kit()))
blend(p, scene)
shot = dict(id='S1', frames=9, size='medium', must_see=['MIST'])
write(root / 'contracts.json', dict(shots=[shot], resolution=[256, 144], fps=24, medium=[]))
write(root / 'regions.json', [dict(id=k) for k in ('MIST', 'EMPTY', 'LOST', 'PANEL')])
blend(kit() / 'setview.py', 'S1', 256, 144, 1, src=scene)
v = lib.read_json(root / 'views/S1.json')
blend(kit() / 'shotcheck.py', 'S1', 15, 256, 144, 'medium', 3, src=scene)
ck = lib.read_json(root / 'check/check.json')
for r in (v, ck):
    packs = r['visible']['by_package']
    mist = packs['MIST']
    # A .75 m square in a 6 x 3.375 m view, rounded outward to the 4 px tile grid.
    assert .02 < mist['pixel_share'] < .04 and mist['pixel_share'] == mist['volume_share'], mist
    assert mist['surface_share'] == mist['pieces_ge_64px'] == 0, mist
    assert mist['volume']['frame'] == 5 and mist['volume']['members'] == ['MIST_fog']
    for k in ('EMPTY', 'LOST'):
        assert packs[k]['pixel_share'] == 0 and packs[k]['volume']['box'] is None, packs[k]
    assert packs['PANEL']['pieces_ge_64px'] == 1 and 'volume' not in packs['PANEL']
assert v['packages']['MIST']['pixel_share'] == v['visible']['by_package']['MIST']['pixel_share']
assert (root / 'views' / v['packages']['MIST']['crops'][0]['file']).is_file()
assert not v['packages']['EMPTY']['crops'] and not v['packages']['LOST']['crops']
assert ck['must_see'] == dict(MIST=mist['volume_share']) and ck['rules']['must_see_ok']
assert ck['moving']['volume_share'] == mist['volume_share'] and ck['rules']['motion_ok']
print('medium_visibility: mist %.3f, zero or occluded 0, surface pieces 0, crop and lock agree' % mist['pixel_share'])
