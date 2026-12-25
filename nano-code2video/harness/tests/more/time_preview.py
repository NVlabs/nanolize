# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A swinging bob through the saved shutter, the film stock and an automatic camera, on a CPU."""
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import evidence

sys.path.insert(0, str(tree / 'kit/lensfilm'))
import lensfilm

make = root / 'bob.py'
make.write_text("""
import bpy, math, sys
sys.path.insert(0, %r)
import filmlook
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 9
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y = 192, 108
sc.render.image_settings.color_mode = 'RGB'
sc.cycles.samples = 16
sc.cycles.use_denoising = False
sc.world = bpy.data.worlds.new('plain')
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background'].inputs[0]
for f, v in [(1, .125), (5, .125), (6, .5), (9, .5)]:
    bg.default_value = (v, v, v, 1)
    bg.keyframe_insert('default_value', frame=f)
sc.view_settings.view_transform = 'Standard'
sc.view_settings.exposure = -.5
bpy.ops.object.camera_add(location=(0, 0, 5))
sc.camera = bpy.context.object
sc.camera.name = 'CAM_S1'
bpy.ops.object.empty_add(location=(0, .8, 0))
hook = bpy.context.object
for f in range(1, 10):
    hook.rotation_euler.z = math.sin((f - 5) / 4)
    hook.keyframe_insert(data_path='rotation_euler', frame=f)
mat = bpy.data.materials.new('brass')
mat.use_nodes = True
node = mat.node_tree.nodes['Principled BSDF']
node.inputs['Base Color'].default_value = (.3, .19, .025, 1)
node.inputs['Emission Color'].default_value = (1, .48, .04, 1)
node.inputs['Emission Strength'].default_value = .92
bpy.ops.mesh.primitive_cube_add()
rod = bpy.context.object
rod.scale = (.012, .6, .012)
rod.parent, rod.location.y = hook, -.6
rod.data.materials.append(mat)
bpy.ops.mesh.primitive_uv_sphere_add(radius=.16)
bob = bpy.context.object
bob.parent, bob.location.y = hook, -1.2
bob.data.materials.append(mat)
sc.frame_set(1)
filmlook.motion_blur(sc, 1.)
filmlook.lens(sc, grain=0, chromatic=0, distortion=0, halation=0)
bpy.ops.wm.save_as_mainfile(filepath=%r)
filmlook.motion_blur(sc, 0.)
bpy.ops.wm.save_as_mainfile(filepath=%r)
""" % (str(kit()), str(root / 'bob.blend'), str(root / 'still.blend')))
blend(make)


def preview(name, center, look, short=False, provisional=None):
    work = root / name
    work.mkdir()
    shutil.copyfile(c2vtree.find('lookfarm.py', tree), work / 'lookfarm.py')
    shutil.copyfile(c2vtree.find('fileio.py', tree), work / 'fileio.py')        # as timejudge.py stages it: lookfarm.py imports it since the tidy
    spec = dict(run='pendulum', shot='S1', base=2000, frames=9, minutes=1, center=center, look=look)
    source = root / ('still.blend' if short or provisional is not None else 'bob.blend')
    if provisional is not None:
        spec['provisional'] = True
        write(work / 'contracts.json', dict(fps=25, shutter=.5, shots=[dict(id='S1', frames=9, **provisional)]))
    if short:
        spec['minutes'] = .15          # under the ten seconds reserved for the sheet
    before = evidence.digest(source)
    blend(kit() / 'timepreview.py', json.dumps(spec), src=source, cwd=work)
    out = work / 'out/time'
    report = lib.read_json(out / 'preview.json')
    if provisional is not None:
        assert report['frames'] == report['pair'] == [3, 4, 5, 6, 7]
        assert report['provisional'] and report['fps'] == 25 and report['shutter'] == provisional.get('shutter', .5)
    else:
        assert report['frames'] == ([4, 5, 6] if short else list(range(1, 10)))
        assert report['shutter'] == (0 if short else 1)
    assert report['size'] == [192, 108] and report['samples'] == 16 and report['limitations']
    assert report['source_sha256'] == evidence.digest(source) == before
    assert len(report['sha256']) == len(report['frames']) + 1
    assert all(evidence.digest(out / path) == val for path, val in report['sha256'].items())
    image = lensfilm.read_png(out / 'pair.png')
    assert report['pair_size'] == [192 * len(report['pair']), 216] == list(image.shape[1::-1])
    for i, f in enumerate(report['pair']):
        whole = lensfilm.read_png(out / 'frames' / ('f%04d.png' % f))
        assert np.array_equal(whole[16:], image[124:, i * 192:(i + 1) * 192]), 'the lower row differs from the measured frames'
    return report, image


report, image = preview('plain', 5, None)
assert report['pair'] == [3, 4, 5, 6, 7] and set(report['exposure'].values()) == {-.5}
assert report['look_id'] is None
sharp, moving = np.split(image[:, 384:576, 0], 2)
assert np.sum((moving > 110) & (moving < 200)) > np.sum((sharp > 110) & (sharp < 200)), 'the shutter must spread the bob'

stock = dict(exposure=1., grain=dict(amount=.1))
report, image = preview('stock', 1, stock)
assert report['pair'] == [1, 2, 3, 4, 5] and set(report['exposure'].values()) == {.5}
assert report['lens_nodes_removed'] > 0 and report['look_id'] == lensfilm.look_id(lensfilm.load_look(stock))
# The corner sees a uniform world. Every grain there should match what the farm would put on that light.
expected = lensfilm.finish(np.full((108, 192, 3), .125, np.float32), lensfilm.load_look(stock), dict(exposure=-.5),
                           zlib.crc32(b'pendulum/S1'), 2001)
assert np.array_equal(image[-18:, :18], expected[-18:, :18]), 'wrong stock or grain sequence'

report, image = preview('camera', 9, dict(camera='phone', exposure=3))
assert report['pair'] == [5, 6, 7, 8, 9] and report['camera'] == 'phone'
assert max(report['exposure'].values()) < 2.5, 'small camera replaces the stock exposure'
ex = report['exposure']
assert ex['5'] == ex['6'] > ex['9'], 'the camera adjusts after the light changes'
assert any('meter' in line for line in report['limitations'])

report, image = preview('short', 5, None, short=True)
assert report['pair'] == [4, 5, 6] and any('3 of 9' in line for line in report['limitations'])
assert np.array_equal(image[:108], image[108:]), 'the two strips should agree without a shutter or a post pass'

report, image = preview('set', 5, None, provisional={})
assert not np.array_equal(image[:108], image[108:]), 'the contract shutter should blur the moving bob on the set'
report, image = preview('lead', 5, None, provisional=dict(camera_kind='phone', shutter=.25))
assert report['camera'] == 'phone' and any('no metered exposure keys' in line for line in report['limitations'])
print('A saved shot rendered as sharp stills and at the delivery settings passed')
