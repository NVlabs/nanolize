# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A small flame beside a falling drop. Move the cache after the lock and render the saved file out of order."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import blend, root, tree, write

sys.path.insert(0, str(tree / 'kit'))
from medium import entry, reel, verify

cache = root / 'cache'
cache.mkdir()
items = []
for kind, x, z in [('gas', -.5, .25), ('liquid', .5, .75)]:
    spec = dict(shot='S1', part='TEST_' + kind, regime=kind, what='Ignition beside a falling drop', window=[1, 4],
                box=[[x - .5, -.4, 0], [x + .5, .4, 1]], source=[x, 0, z], radius=.125, resolution=24,
                emit=[1, 1], strikes=[], velocity=[0, 0, 0], color=[.8, .9, 1],
                expect=dict(reach_m=[0, 2], peak_m_s=[0, 20], loss=[0, 1]))
    if kind == 'gas':
        spec.update(density=10, temperature=.5, fuel=.2, emission=[12, 4, 1], lifetime_s=.5)
    item = entry(spec, dict(id='S1', frames=6), 2, ['TEST'])
    job = root / kind
    job.mkdir()
    write(job / 'request.json', dict(spec=item['spec'], preview=item if kind == 'gas' else None))
    blend(tree / 'kit/medium/bake.py', 'request.json', cwd=job)
    out = job / 'out/check'
    item['pin'] = pin = reel.digest(out / 'manifest.json')
    doc = verify(out, pin, item['spec'])
    rows = doc['frames']
    assert [r['frame'] for r in rows] == list(range(-1, 9))
    assert all((r['amount'] > 0) == (r['frame'] >= 1) for r in rows)
    if kind == 'gas':
        assert doc['strip']['sha256'] == reel.digest(out / 'strip.png')
        assert {1, 4, 6} <= set(doc['strip']['frames'])
    else:
        # On the first step the drop acquires a frame of gravitational speed.
        assert round(rows[2]['peak_m_s'], 1) == round(9.81 / 24, 1), rows[2]
    out.rename(cache / pin)
    items.append(item)
write(root / 'contracts.json', dict(medium=items))

script = root / 'test.py'
head = '''
import bpy, json, math, sys
from pathlib import Path
sys.path.insert(0, sys.argv[-1])
from medium import play
contract = json.load(open('contracts.json'))
'''
script.write_text(head + '''
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_end = 6
play.store = lambda: Path('cache').resolve()
load = play.around(lambda *args: True, Path.cwd())
assert load({'shots': [{}]}, None, 'S1', False)
assert not any(m.type == 'FLUID' for o in sc.objects for m in o.modifiers)
bpy.ops.object.camera_add(location=(0, -3, .5), rotation=(math.pi / 2, 0, 0))
sc.camera = bpy.context.object
sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 2
sc.world = bpy.data.worlds.new('sky')
sc.world.color = (.4, .4, .4)
sc.render.engine = 'CYCLES'
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CPU', 4, False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 192, 96, 100
sc.render.film_transparent, sc.render.image_settings.color_mode = True, 'RGBA'
bpy.ops.file.pack_all()
p = str(Path('test.blend').resolve())
bpy.ops.wm.save_as_mainfile(filepath=p, relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=p, use_scripts=False)
sc = bpy.context.scene
assert play.check(sc, contract, 'S1') == {e['part']: e['pin'] for e in contract['medium']}
sc.objects['TEST_gas'].data.frame_offset = 1
try:
    play.check(sc, contract, 'S1')
    raise AssertionError('accepted a shifted sequence')
except ValueError as e:
    assert 'clock' in str(e)
sc.objects['TEST_gas'].data.frame_offset = 0
import idpass
drop = next(o for o in sc.objects if o.get('c2v_frame') == 4)
curve, = idpass.control_curves(drop, 'hide_render')
curve.mute = True
try:
    play.check(sc, contract, 'S1')
    raise AssertionError('accepted a broken liquid clock')
except ValueError as e:
    assert 'clock' in str(e)
''')
blend(script, tree / 'kit')
cache.rename(root / 'farm')
script.write_text(head + '''
import idpass, numpy as np
assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
sc = bpy.context.scene
store = Path('farm').resolve()
experiment = Path('experiment')
experiment.mkdir()
(experiment / 'config.json').write_text(json.dumps({'src': str(store.parent)}))
for script in ('variant.py', 'relook.py', 'sched.py'):
    (experiment / 'sched.json').write_text(json.dumps({'script': script}))
    expect = experiment if script == 'sched.py' else store.parent
    assert play.worker_store(experiment) == expect / 'medium'
seq = play.farm(sc, store)
(folder, doc, ob), = seq
assert ob.data.velocity_unit == 'SECOND'
pictures = {}
for f in (8, 1, -1, 5, 0, 1):
    sc.frame_set(f)
    play.frame(seq, f)
    liquid = [o['c2v_frame'] for o in sc.objects if 'c2v_frame' in o and not o.hide_render]
    assert liquid == ([f] if f >= 1 else []), (f, liquid)
    sc.render.filepath = 'frame%d.png' % f
    bpy.ops.render.render(write_still=True)
    rgba = idpass.load(sc.render.filepath)
    left, right = np.split(rgba[:, :, 3], 2, axis=1)
    assert left.any() == right.any() == (f >= 1)
    if f == 1:
        # Blue smoke under neutral light. Only the flame can turn it orange.
        gas = rgba[:, :left.shape[1]]
        assert gas[:, :, 0].sum() > gas[:, :, 2].sum()
    if f in pictures:
        assert np.array_equal(left, pictures[f][0]) and np.array_equal(right, pictures[f][1])
    pictures[f] = left, right
assert not np.array_equal(pictures[1][0], pictures[5][0])
assert np.nonzero(pictures[8][1])[0].mean() > np.nonzero(pictures[1][1])[0].mean()

# Another frame's valid VDB at the correct name must fail, even if the grid is already loaded.
p = folder / 'f0003.vdb'
p.unlink()
try:
    play.farm(sc, store)
    raise AssertionError('accepted a missing frame')
except ValueError as e:
    assert p.name in str(e)
p.write_bytes((folder / 'f0004.vdb').read_bytes())
try:
    play.frame(seq, 1)
    raise AssertionError('accepted a substituted frame')
except ValueError as e:
    assert 'frame 1' in str(e)
''')
blend(script, tree / 'kit', src=root / 'test.blend')
print('medium_play passed for fire, liquid, handles, moved cache, shuffled renders, wrong clock, missing and substituted frames')
