# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Powder meets a thin lip, then lands. The saved file shows the same grains out of order without its cache."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import blend, root, tree, write

sys.path.insert(0, str(tree / 'kit'))
from medium import coarse, grains

table = dict(name='table', box=[[-1, -1, -.1], [1, 1, 0]])
lip = dict(name='lip', box=[[.15, -.1, 0], [.151, .1, .4]])
s = dict(regime='grains', box=[[-1, -1, -.1], [1, 1, 1]], source=[0, 0, .25], radius=.02,
         velocity=[2.4, 0, 0], emit=[-2, -2], strikes=[table, lip], count=64, grain_m=.006,
         spread_m_s=0, seed=19, lifetime_s=.5, gravity=9.81, first=-1, last=11, fps=24)
cache = root / 'grains.npz'
rows = grains.bake(s, root)
assert [r['frame'] for r in rows] == list(range(-1, 12))
assert [r['amount'] for r in rows] == [64] * 11 + [0, 0]
assert np.isclose(rows[0]['peak_m_s'], np.hypot(2.4, 9.81 / 24))
assert rows[-3]['peak_m_s'] == rows[-1]['reach_m'] == 0
with np.load(cache) as data:
    x = data['keys']
    assert np.all(abs(x[0, :, 0] - .1) <= .02)
    assert np.allclose(x[1:, :, 0], .15 - s['grain_m'])     # .1 m in one frame, lip only .001 m
    assert np.allclose(x[-3, :, 2], s['grain_m'])
    assert np.allclose(rows[1]['reach_m'], np.linalg.norm(x[1] - s['source'], axis=1).max())
    assert np.all(np.diff(x[:, :, 2], axis=0) <= 0)

# A launch that leaves the box and comes back down between saved frames must still be gone.
escaped = dict(s, strikes=[], velocity=[0, 0, 4], box=[[-1, -1, -1], [1, 1, .4]],
               emit=[-20, -20], lifetime_s=2)
assert not any(r['amount'] for r in grains.bake(escaped, root))
try:
    grains.bake(dict(s, source=[0, 0, .01]), root)
    raise AssertionError('born inside the table')
except ValueError as exc:
    assert 'table' in str(exc)

# Start and expire at different frames. Save the live instances to compare to a clean reopen.
s.update(emit=[-1, 1], spread_m_s=.15, first=-2, last=13)
grains.bake(coarse(s), root)
with np.load(cache) as data:
    preview = data['keys']
rows = grains.bake(s, root)
first = cache.read_bytes()
assert rows == grains.bake(s, root) and cache.read_bytes() == first
assert 0 < rows[1]['amount'] < s['count'] and rows[3]['amount'] == s['count']
with np.load(cache) as data:
    assert np.array_equal(data['keys'][:, :preview.shape[1]], preview)
    for i, r in enumerate(rows):
        keep = (data['born'] <= r['frame']) & (r['frame'] < data['gone'])
        r['xyz'] = data['keys'][i, keep].tolist()
write(root / 'spec.json', s)
write(root / 'expected.json', rows)
script = root / 'test.py'
script.write_text('''
import bpy, json, sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0, sys.argv[-1])
from medium import grains
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
mat = bpy.data.materials.new('white')
mat.use_nodes = True
nodes = mat.node_tree.nodes
mat.node_tree.links.new(nodes.new('ShaderNodeEmission').outputs[0], nodes['Material Output'].inputs['Surface'])
obs = grains.build(json.load(open('spec.json')), Path('.'), 'TEST_throw', mat)
assert all(o.name.startswith('TEST_throw') and o.name in sc.objects for o in obs)
bpy.ops.object.camera_add(location=(-.55, -1, .48))
sc.camera = bpy.context.object
sc.camera.rotation_euler = (Vector((.08, 0, .14)) - sc.camera.location).to_track_quat('-Z', 'Y').to_euler()
sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', .42
sc.render.engine = 'CYCLES'
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CPU', 2, False
sc.render.film_transparent, sc.render.image_settings.color_mode = True, 'RGBA'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 96, 96, 100
bpy.ops.wm.save_as_mainfile(filepath=str(Path('powder.blend').resolve()))
''')
blend(script, tree / 'kit')
cache.unlink()
script.write_text('''
import bpy, json, sys
import numpy as np
sys.path.insert(0, sys.argv[-1])
import idpass
assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
sc = bpy.context.scene
expected = {r['frame']: r for r in json.load(open('expected.json'))}
for f in (13, 1, -2, 8, -1, 12, 1):
    sc.frame_set(f)
    positions = np.array([list(i.matrix_world.translation) for i in bpy.context.evaluated_depsgraph_get().object_instances
                          if i.is_instance and i.parent.original.name == 'TEST_throw'])
    row = expected[f]
    assert len(positions) == row['amount'], (f, len(positions), row['amount'])
    if len(positions):
        assert np.allclose(positions, row['xyz'], atol=1e-6), (f, positions[:2], row['xyz'][:2])
    sc.render.filepath = 'f%d.png' % f
    bpy.ops.render.render(write_still=True)
    alpha = idpass.load(sc.render.filepath)[:, :, 3]
    assert (alpha.max() > 0) == bool(row['amount']), f
idpass.prepare(sc)
info, _ = idpass.count(sc, 'throw.exr', ['other', 'TEST'], lambda o: int(o.name.startswith('TEST_')), 96, 96)
assert info['by_package']['TEST']['pixel_share'] > 0, info
''')
blend(script, tree / 'kit', src=root / 'powder.blend')
print('medium_grains ok: warm-up, hit, settling, loss, repeated bytes and shuffled renders with Python off')
