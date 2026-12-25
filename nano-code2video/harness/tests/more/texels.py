# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A workbench of four boards seen at 64 pixels per metre. Measure their actual image mapping, including one
shaped patch, an override, one unmeasured source, and UVs with an intentional repeat. In Blender on the CPU."""
import json
import os
import sys
from pathlib import Path

if '--' not in sys.argv:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
    from fixture import blend, tree
    log = blend(str(Path(__file__).resolve()), tree / 'kit')
    assert 'texels passed' in log, log[-1800:]
    print('texels ok')
    raise SystemExit

import bpy
import numpy as np
os.environ.update(C2V_ASSETS_ALLOWED='1', C2V_ASSETS=str(Path.cwd()))
sys.path.insert(0, sys.argv[-1])
import assets
import idpass
import texels

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CYCLES', 'CPU', 8, False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 256, 128, 100
sc.world = bpy.data.worlds.new('light')
sc.world.color = (1, 1, 1)
bpy.ops.object.camera_add(location=(0, 0, 5))
sc.camera = bpy.context.object
sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 4

# The little sample image is an oak-coloured checker. Each square is a quarter of a metre on a correct board.
items = []
for name, h in [('tall', 128), ('square', 64)]:
    im = bpy.data.images.new(name, 64, h)
    y, x = np.indices((h, 64))
    pixels = np.ones((h, 64, 4), np.float32)
    pixels[:, :, :3] = np.where(((x // 16 + y // 16) % 2 == 0)[:, :, None], [.7, .4, .2], [.95, .8, .6])
    im.pixels.foreach_set(pixels.ravel())
    im.filepath_raw = str(Path(name + '.png').resolve())
    im.file_format = 'PNG'
    im.save()
    items.append(dict(id=name, kind='pbr', files=dict(color=name + '.png'), size_m=1, size_from='source', extent_m=[1, h / 64]))
Path('unknown.png').write_bytes(Path('square.png').read_bytes())
items.append(dict(id='unknown', kind='pbr', files=dict(color='unknown.png')))
Path('index.json').write_text(json.dumps(dict(items=items)))


def board(x, y, name, source, **opts):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, 0))
    obj = bpy.context.object
    obj.name = name + '_board'
    obj.scale = (2, 1, 1)
    mat = assets.pbr(name, source, break_tiling=0, variation=0, displacement='none', **opts)
    assets.assign(obj, mat)
    return mat


oak = board(-1, .5, 'WOOD', 'tall')
raw = texels._metadata(oak, oak.node_tree.nodes['ASSET_color'], {}, texels.stock.by_file(assets.ROOT, items))
assert raw['declared_patch_m'] == [1, 1] and raw['scale']['extent_m'] == [1, 2]
assert 'declared tile size differs from source' in raw['findings'], raw
assets.shaped(oak)
board(1, .5, 'VENEER', 'square', mapping='object', rotation_deg=30, scale_m=4)
inlay = board(-1, -.5, 'INLAY', 'square', mapping='uv', repeat=8)
# Both coordinates are strictly negative throughout. The EXR measurement must not clamp them.
inlay.node_tree.nodes['ASSET_mapping'].inputs['Location'].default_value = (-9, -9, 0)
panel = board(1, -.5, 'PANEL', 'square')
panel.node_tree.nodes['ASSET_color'].image = assets.image(assets.path('unknown'))
file = str(Path('bench.blend').resolve())
bpy.ops.wm.save_as_mainfile(filepath=file)
sc.render.filepath = str(Path('bench.png').resolve())
bpy.ops.render.render(write_still=True)
idpass.prepare(sc)
names = ['other', 'WOOD', 'VENEER', 'INLAY', 'PANEL']
stats, pmap = idpass.count(sc, 'id.exr', names, lambda o: names.index(o.name.split('_')[0]), 256, 128)
r = texels.report(sc, 'texels.exr', names, pmap)
print('workbench', json.dumps(r, allow_nan=False))
assert r['status'] == 'observed' and r['catalogue'] == 'available' and not Path('texels.exr').exists(), r
for name, density, findings in [('WOOD', [1, 1], []), ('VENEER', [.25, .25], ['declared tile size differs from source', 'magnified']),
                                 ('INLAY', [4, 8], ['minified']), ('PANEL', [1, 1], ['no measured size'])]:
    row, = r['by_package'][name]
    assert row['material'] == name and row['pixels'] == 128 * 64 and row['cells'] == 64 * 32, row
    assert np.allclose(row['texels_per_pixel'], density, atol=.001) and row['findings'] == findings, row
assert 'declared_patch_m' not in r['by_package']['INLAY'][0]  # scale_m never set the UV repeat
assert r['by_package']['PANEL'][0]['asset'] == 'unknown'
assert r['by_package']['PANEL'][0]['scale']['measured'] is False
# A perspective close-up of the very same board. This time the catalogue is mounted but access is off.
bpy.ops.wm.open_mainfile(filepath=file, load_ui=False, use_scripts=False)
sc = bpy.context.scene
cam = sc.camera
cam.data.type, cam.location = 'PERSP', (-1, .5, 1)
cam.data.lens = cam.data.sensor_width  # at 1 m the frame is exactly 1 m across, 256 pixels per metre
os.environ['C2V_ASSETS_ALLOWED'] = '0'


def forbid():
    raise AssertionError('looked up the catalogue without permission')


assets.index = forbid
idpass.prepare(sc)
_, pmap = idpass.count(sc, 'close.exr', names, lambda o: names.index(o.name.split('_')[0]), 256, 128)
close = texels.report(sc, 'texels.exr', names, pmap)
assert close['status'] == 'observed' and close['catalogue'] == 'off', close
wood, = close['by_package']['WOOD']
assert np.allclose(wood['texels_per_pixel'], [.25, .25], atol=.001) and 'magnified' in wood['findings'], wood
assert wood['pixels'] == 256 * 128 and not close['by_package']['INLAY']
assert not wood['scale']['measured']

# Unsupported projection is named and yields no density or verdict.
bpy.ops.wm.open_mainfile(filepath=file, load_ui=False, use_scripts=False)
sc = bpy.context.scene
for m in bpy.data.materials:
    m.node_tree.nodes['ASSET_color'].projection = 'SPHERE'
idpass.prepare(sc)
none = texels.report(sc, 'texels.exr', names, pmap)
assert none['status'] == 'not observed' and len(none['unsupported']) == 4 and none['reason'], none
print('texels passed')
