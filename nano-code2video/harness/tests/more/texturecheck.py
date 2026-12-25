# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Planted checks for the texture report and a small CPU set view of two notebooks on a desk.

    python texturecheck.py TREE        exit 0 = pass
"""
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

sys.path.insert(0, str(tree / 'kit'))
import texturecheck as tc
import evidence

rng = np.random.default_rng(612)
y, x = np.mgrid[:128, :128]


def inspect(channels):
    rgb = np.stack(channels, axis=2).round().clip(0, 255).astype(np.uint8)
    return tc.measure(rgb, np.ones_like(x), ['other', 'S'])['S']


# Ramp, grain, an isolated edge, a one-pixel oblique rule and a single disc. None should count as a repeated texture.
for p in (x + y, rng.integers(0, 256, x.shape), (x > 2*y + 7)*255, (x == 2*y)*255, ((x-64)**2 + (y-64)**2 < 48**2)*255):
    assert not inspect([p]*3)['tiled_px']
assert not inspect([x+y]*3)['bare_px']
assert inspect([rng.integers(110, 113, x.shape)]*3)['bare_px'] == x.size

# A little noise and sloping light over a tile, an oblique repeat, a pattern in colour alone and a large check.
tile = rng.integers(60, 160, (8, 8))[y % 8, x % 8] + x*.2 + rng.normal(0, 8, x.shape)
stripe = (x//8) % 2
# This lattice returns at (4, 3) and (-3, 4), neither with an interior pixel on the line.
lattice = rng.integers(0, 256, 25)[(4*x + 3*y) % 25]
for channels in ([tile]*3, [lattice]*3, [((x % 7) == 0)*255]*3, [(((x+y)//8 + (x-y)//8) % 2)*255]*3, [stripe*255, (1-stripe)*76, 0*x],
                 [((x//32 + y//32) % 2)*255]*3):
    row = inspect(channels)
    assert row['tiled_px'] == row['measured_px'] == x.size and not row['bare_px'], row
    assert .75 <= row['findings'][0]['score'] <= 1, row

# All the contrast is between packages. Neither has a square to itself. Do not attribute the stripes to either.
image = np.dstack([stripe*255]*3).astype(np.uint8)
rows = tc.measure(image, stripe + 1, ['other', 'A', 'B', 'C'])
assert all(not r['findings'] and not r['measured_px'] and r['reason'] for r in rows.values())
assert rows['A']['pixels'] == rows['B']['pixels'] == x.size // 2 and not rows['C']['pixels']

# A failure to write the second crop cannot leave a loose first crop that would cost the set its proof.
src = root / 'S1.png'
tc.telemetry.write_png(src, image)
real = tc.telemetry.write_png


def broken(path, rgb):
    if path.name.startswith('B_'):
        raise OSError('no space')
    real(path, rgb)


with patch.object(tc.telemetry, 'write_png', broken):
    rows = tc.report(1 + (y >= 64), ['other', 'A', 'B'], src)
assert all('no space' in r.get('reason', '') for r in rows.values()) and not list(root.glob('*texture*.png'))
print('texturecheck crops, coverage and planted positives and negatives ok')

# Actual colours and labels from one orthographic view. A checker on one cover and a bare colour on the other.
out = root / 'out'
out.mkdir()
ids = ['CHECK', 'PLAIN', 'DESK']
write(out / 'regions.json', [dict(id=k) for k in ids])
shots = [dict(id='S1', frames=9, size='close')]
make = root / 'make.py'
make.write_text("""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
sc.cycles.use_denoising = False
sc.view_settings.view_transform = 'Standard'
sc.frame_start, sc.frame_end = 1, 9
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
sc.collection.objects.link(cam)
cam.location.z = 1
cam.data.type, cam.data.ortho_scale = 'ORTHO', .6
sc.camera = cam

def panel(name, x, z, width, height, colour, check=False):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, 0, z))
    ob = bpy.context.object
    ob.name, ob.scale = name, (width, height, 1)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value = (*colour, 1)
    if check:
        tex = nt.nodes.new('ShaderNodeTexChecker')
        tex.inputs['Scale'].default_value = 20
        tex.inputs[1].default_value = (*colour, 1)
        tex.inputs[2].default_value = (.75, .55, .3, 1)
        nt.links.new(tex.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs[0])
    ob.data.materials.append(m)
panel('DESK_top', 0, 0, .61, .31, (.11,.06,.03))
for label, x in [('CHECK', -.15), ('PLAIN', .15)]:
    panel(label+'_pages', x+.004, .01, .25, .251, (.83,.76,.63))
    panel(label+'_cover', x, .02, .25, .25, (.03,.18,.14), label == 'CHECK')
    panel(label+'_binding', x-.11, .03, .03, .25, (.03,.05,.09))
    panel(label+'_elastic', x+.1, .03, .009, .25, (.31,.1,.04))
bpy.ops.wm.save_as_mainfile(filepath=%r)
""" % str(out / 'scene_s1.blend'))
blend(make)
v = out / 'views'


def view(**keys):
    write(out / 'contracts.json', dict(shots=shots, **keys))
    result = blend(kit() / 'setview.py', 'S1', 384, 192, 1, 1, src=out / 'scene_s1.blend')
    assert 'SETVIEW DONE' in result, result[-1000:]
    return lib.read_json(v / 'S1.json')


off = view()
assert 'texture_check' not in off and not list(v.glob('*texture*.png'))
assert 'texels' not in off
on = view(texture_check=True, texel_check=True)
assert on['texels']['status'] == 'not observed' and on['texels']['reason'] == 'no supported image material'
assert off['packages'] == on['packages'] and off['visible'] == on['visible']
rows = on['texture_check']
assert not rows['DESK']['measured_px'] and rows['DESK']['pixels']
frame = tc.telemetry.read_png(v / 'S1.png')
for pid, want in [('CHECK', 'tiling'), ('PLAIN', 'bare')]:
    f, = rows[pid]['findings']
    assert f['kind'] == want and f['file'] == pid + '_S1_texture_1.png', rows
    x, y, r, b = f['box']
    assert np.array_equal(tc.telemetry.read_png(v / f['file']), frame[y:b,x:r]), f
print('texturecheck sees the two notebook covers, keeps the vote crops and adds exact 1:1 crops only when asked')

# A texture crop belongs to the same proof as the view. Its absence or an unlisted extra still rejects that proof.
write(out / 'preview/build_report.json', dict(per_shot=True, base=dict(ok=True), saved='scene_s1.blend',
                                             shots=[dict(id='S1', ok=True, camera='CAM_S1', frames=[1,9])],
                                             renders={'S1_f005.png': {}}, packages=[dict(id=k, status='loaded') for k in ids]))
write(out / 'setstats.json', dict(total=dict(objects=9), packages=dict.fromkeys(ids + ['other'], {})))
shutil.copyfile(v / 'S1.png', out / 'preview/S1_f005.png')


def admitted():
    try:
        return bool(evidence.previews(out, shots, ids, 384, 192, 384, True, False))
    except ValueError:
        return False


crop = v / 'CHECK_S1_texture_1.png'
extra = v / 'CHECK_S1_texture_2.png'
assert admitted()
write(out / 'contracts.json', dict(shots=shots, texture_check=False))
assert not admitted(), 'unrequested texture crops admitted'
write(out / 'contracts.json', dict(shots=shots, texture_check=True))
shutil.copyfile(crop, extra)
assert not admitted()
extra.unlink()
crop.unlink()
assert not admitted()
print('texturecheck admits the view and refuses a missing or extra crop')
