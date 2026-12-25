# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A short-lived wisp crosses the frame before the middle proof. Inspect the saved shot with scripts
off and a CPU. Neither a named target nor a close look can use the middle still in its place."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import blend, execute, ff, kit, lib, root, run, write
import c2vtree  # noqa: E402

import closure
import pilots
from take import reel

lock = run / 's/lock_S1a/work/out'
scene = lock / 'scene_s1.blend'
(lock / 'check').mkdir(parents=True)
make = root / 'make.py'
make.write_text("""
import bpy, sys
from pathlib import Path

assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
sc = bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
sc.render.engine = 'CYCLES'
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CPU', 4, False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 400, 224, 100
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .25
sc.render.use_persistent_data = True
sc.view_settings.view_transform = 'Standard'
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.66, .59, .47, 1)
sc.frame_end = 30
bpy.ops.object.camera_add(location=(0, 0, 6))
sc.camera = bpy.context.object
sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 5

for name, y in [('WISP_puff', .45), ('DROP_bead', -.5)]:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.32)
    o = bpy.context.object
    o.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    if y > 0:
        nodes.remove(nodes['Principled BSDF'])
        v = nodes.new('ShaderNodeVolumeAbsorption')
        v.inputs['Color'].default_value = (.1, .05, .01, 1)
        v.inputs['Density'].default_value = 8
        m.node_tree.links.new(v.outputs[0], nodes['Material Output'].inputs['Volume'])
        for f, hide in [(1, True), (3, False), (9, True)]:
            o.hide_render = hide
            o.keyframe_insert('hide_render', frame=f)
    else:
        nodes['Principled BSDF'].inputs['Base Color'].default_value = (.03, .15, .35, 1)
    o.data.materials.append(m)
    for f in (3, 8):
        o.location = ((f - 5.5) * .38, y, 0)
        o.keyframe_insert('location', frame=f)

path = Path(sys.argv[-1])
sc.frame_set(15)
bpy.ops.wm.save_as_mainfile(filepath=str(path))
sc.render.filepath = str(path.parent / 'check/crop_s.png')
bpy.ops.render.render(write_still=True)
""")
blend(make, scene)
write(lock / 'check/check.json', dict(blend_sha256=lib.release.file_id(scene)))
shot = dict(id='S1', frames=30, targets=[
    dict(part='WISP_', mode='volume', risk='medium', window=[3, 8], what='a dark puff'),
    dict(part='WISP_', mode='volume', window=[1, 8]),
    dict(part='WISP_', risk='medium', window=[10, 13]),
    dict(part='GONE_', mode='volume', risk='medium'),
    dict(part='DROP_', risk='medium', mode='direct', window=[4, 7]),
    dict(part='DROP_', mode='glass', via='a pane'),
    dict(part='WISP_', risk='medium', window=[4, 4])])

cfg = dict(medium=True, pilot_probe_gpu=0, pilot_close_judges=1)
assert 'medium' not in pilots.cards()
assert pilots.elements(shot, [], {}, {})[0]['kind'] == 'other'
assert pilots.elements(shot, [], {}, cfg)[0]['kind'] == 'medium'
optics = dict(targets=[dict(part='WISP_', risk='optics', mode='volume')])
assert pilots.elements(optics, [], {}, {})[0]['kind'] == 'optics'
assert pilots.elements(optics, [], {}, cfg)[0]['kind'] == 'medium'
assert not pilots.elements({}, [dict(id='WISP')], {}, dict(cfg, pilot_close_share=0))
check = dict(visible=dict(by_package=dict(WISP=dict(pixel_share=.25, volume_share=.09))))
assert pilots.elements({}, [dict(id='WISP')], check, cfg)[0]['kind'] == 'medium'
assert not pilots.elements({}, [dict(id='WISP')], check, {})
other = dict(targets=[dict(part='WISP_handle', risk='contact')])
assert [e['kind'] for e in pilots.elements(other, [dict(id='WISP')], check, cfg)] == ['contact', 'medium']
tasks = []
def task(name, files, cmd, **kw):
    assert '--disable-autoexec' in cmd and kw['ngpu'] == 0
    tasks.append((name, files[0][0]))

assert pilots.close_begin(run, 'S1', lock, shot, [], dict(cfg, pilots='off'), task=task) is None
pilots.close_begin(run, 'S1', lock, shot, [], cfg, task=task)
(name, spec), = tasks
out = lib.C.S / name / 'work/out/probe'
blend(kit() / 'pilots/probe.py', spec, out, src=scene)
rec = lib.read_json(out / 'probe.json')
assert not rec['errors'], rec
t = rec['targets']
assert t['0']['seen'] and [s['frame'] for s in t['0']['samples']] == [3, 5, 8], t['0']
assert not t['1']['seen'] and [s['seen'] for s in t['1']['samples']] == [False, True, True]
assert 'seen' not in t['3'] and t['3']['status'] == 'failed' and 'GONE' in t['3']['error']
assert t['4']['seen'] and t['5']['status'] == 'not measured'
e = rec['elements']['t0']
assert e['blur'] and e['burst_frames'] == [4, 5, 6, 7] and len(list(out.glob('medium_f*.png'))) == 4
assert e['box'][0] < .35 and e['box'][2] > .65, e
assert rec['elements']['t2']['status'] == 'measured' and rec['elements']['t2']['share'] == 0
asked = []
def ask(name, prompt, pics, schema, **kw):
    assert 'consecutive frames 4, 5, 6, 7' in prompt and 'travel:' in prompt and 'one\nframe' not in prompt
    assert pics[0][1] == 'CROP.png' and pics[0][0].name.startswith('crop_t')
    asked.append(name)

answer = dict(accept='pass', reason='none', checks=[dict(id=c['id'], verdict='pass', note='none')
                                                   for c in pilots.cards(True)['medium']['items']])
assert pilots.close_step(run, 'S1', cfg, ask=ask, answer=lambda n: answer, finished=lambda n: True) == 'done'
look = pilots.load(run)['close']['S1']
assert asked == ['close_S1a_t0_codex0', 'close_S1a_t4_codex0'], (asked, look)
assert look['t0']['burst_frames'] == [4, 5, 6, 7] and look['t4']['status'] == 'examined'
assert all(look[k]['status'] == 'not examined' and look[k]['error'] for k in ('t2', 't3', 't6')), look
assert closure.regression(look['t0'], look['t2'], 2)
# Inspect the actual sheet in reading order. The dark puff moves rightward across the same crop.
st = lib.read_json(pilots.state_file(run, 'S1'))['elements'][0]
_, _, w, h = st['pixels']
sheet = Path(st['picture'])
rgb = reel.read_rgb(sheet, (w * 2, h * 2), ff)
centres = [float(np.where(rgb[y + h // 4:y + h, x:x + w, 0] < 100)[1].mean()) for y in (0, h) for x in (0, w)]
assert np.all(np.diff(centres) > 0), centres
# A finish must be judged over exactly the same burst on each side, even if the best still is elsewhere.
write(run / 'hand/contracts.json', dict(shots=[shot]))


def render(name, files, cmd, **kw):
    execute(lib.code_task(name, files, cmd.replace('-t 8', '-t 2'), **kw))


review = closure.Closure(dict(CFG=cfg, RUN=run, HAND=run / 'hand', read_json=lib.read_json, RX=400, RY=224,
                              code_task=render))
state = review.finish_begin('S1', dict(dir=str(lock), blend=str(scene)), 'copy', str(scene))
assert state['render_frames'] == [4, 5, 6, 7] and len(state['elements']) == 2, state
with patch.object(pilots, 'asker', return_value=lambda *args, **kw: None), patch.object(pilots, 'checked_ballot', return_value=answer):
    assert not review.finish_step('S1', 'copy')
    assert review.finish_step('S1', 'copy')
state = lib.read_json(review.finish_file('S1', 'copy'))
for side in ('after', 'control'):
    assert state[side]['t0']['burst_frames'] == [4, 5, 6, 7] and state[side]['t0']['status'] == 'examined', state
for item in state['elements']:
    assert Path(item['picture']).read_bytes() == Path(item['control']).read_bytes()

(out / 'medium_f0006.png').unlink()
try:
    pilots.medium_picture(ff, out, sheet, st, 30, e)
except lib.QuestionChanged:
    pass
else:
    raise AssertionError('used a partial burst')
print('medium_probe: sampled 3, 5, 8. Burst 4..7 in order, cropped centres', [round(x) for x in centres])
