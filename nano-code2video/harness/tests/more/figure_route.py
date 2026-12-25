# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The same request, from scale and installed motion to the saved shot and its largest frame."""
import json
import shutil

from _gfx import blend, data, py, root, run, tree
from kit.people import routing

lib = root / 'mocap'
kit = tree / 'kit/people'
shutil.copytree(data / 'mocap', lib)
hand = data.parent / 'closeup/hand_hm08_L.npz'
run([py, kit / 'library.py', 'bake', lib])
q = dict(px=187, visible=[], action='wait')


def ask(stack, **kw):
    rep = routing.route(dict(q, **kw), library=lib, hand=hand)
    assert rep['ok'] == bool(stack), rep
    if stack:
        assert rep['stack'] == stack and rep['limits']
    else:
        assert rep['why'].startswith('outside the kit')
    return rep


for px in (40, 250):
    ask('crowd', px=px)
for px in (251, 600):
    ask('dressed', px=px)
for detail in ('hands', 'skin', 'cloth'):
    ask('dressed', visible=[detail])
for bad in (dict(px=39), dict(px=601), dict(px=True), dict(px=float('nan')), dict(action='do_a_flip'),
            dict(action='hand'), dict(visible='hands'), dict(visible=['face']), dict(visible=['grip']),
            dict(visible=['fingers']), dict(tone=[1, 2, 3]), dict(at=0), dict(action='walk_a', at=2),
            dict(unknown=True), dict(build=-2), dict(pose={'L':'fist'}), dict(wear='cloth'),
            dict(visible=['hands'], action='walk_load')):
    ask(None, **bad)
ask('dressed', build=-.8, pose={'R': 'open'})
assert not routing.route(dict(q, px=440), lib, root / 'missing')['ok']
assert not routing.route(q, lib, frames=ask('crowd')['frames'] + 1)['ok']
assert not routing.route({}, lib)['ok']
assert routing.route(dict(q, action='walk_a'), lib, frames=1200)['ok']
op = dict(action='operate', px=1250, visible=['cloth','hands'], view='side',
          layout=dict(side='R', statures=[1.6, 1.8], holds=[dict(name='button', center=[.08, .41, .38], radius=.03)]))
assert len(ask('operate', **op)['samples']) == 2
ask(None, **dict(op, visible=['skin']))
ask(None, **dict(op, view='front'))
for view, px in (('back', 3700), ('side', 10700)):
    ask('operate', **dict(op, view=view, px=px))
    ask(None, **dict(op, view=view, px=px + 1))
op['layout']['holds'][0]['center'][1] = 1.5
assert not ask(None, **op)['ok']

request = dict(q, px=520, visible=['cloth'], wear='jacket', height=1.7, at=3)
block = dict(library=str(lib), ground='auto', roles=[dict(id='observer', figure=request, spots=[[0, 0, 125]])])
for role in (dict(paths=[[[0, 0], [1, 1]]]), dict(count=2), dict(tags=['wait']), dict(spots=[[1]])):
    try:
        routing.cast(dict(block['roles'][0], **role), library=lib, hand=hand)
    except ValueError:
        continue
    assert False, role
make = r"""
import bpy, json, os, sys
folder, spec, asset, save = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, folder)
os.environ['C2V_CLOSEUP_HAND'] = asset
import people, figures
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end, sc.render.fps = 1, 8, 24
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 3840, 2160, 50
bpy.ops.mesh.primitive_plane_add(size=50)
bpy.ops.object.camera_add(location=(0,-9,1))
cam = sc.camera = bpy.context.object
cam.rotation_euler.x = 1.5707963
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 3840 * 1.70 / 520
block = json.loads(spec)
os.environ.pop('C2V_ASSETS_ALLOWED', None)
try:
    people.add(block, shot='S1')
except ValueError as e:
    assert 'needs assets' in str(e)
else:
    assert False
os.environ['C2V_ASSETS_ALLOWED'] = '1'
made = people.add(block, shot='S1')
actor, = people.people_of()
assert actor.location.z == 0. and actor['people_start'] == -1 and actor['people_action'] == 'wait'
# The middle frames cost one evaluation each, including the camera and the older slide test.
visits = []
def watch(scene, graph):
    visits.append(scene.frame_current)
bpy.app.handlers.frame_change_post.append(watch)
rep, errors = people.check()
bpy.app.handlers.frame_change_post.remove(watch)
assert visits.count(4) == 1, visits
assert not errors, errors
assert rep['figures'][0]['slide'] == figures.measure_slide(actor, 1, 8)
who, = rep['figures']
assert who['stack'] == 'dressed' and who['figure'] == block['roles'][0]['figure']
assert who['in_frame'] and who['max_px'] == 300 and list(who['pixels'].values()) == [260.] * 8
assert len(who['motion']['rows']) == 8
# World height follows an elevated parent. One frame gives no velocity.
stand = bpy.data.objects.new('stand', None)
sc.collection.objects.link(stand)
actor.parent = stand
stand.location.z = .5
import measure
slide, _, m = measure.shot([actor], [actor], 1, 1)
assert m[actor.name]['ground_m'] == .5
assert slide[actor.name]['skate_mm_per_frame'] is None
assert abs(slide[actor.name]['lowest_sole_mm']) < 5
json.dumps([slide, m], allow_nan=False)
actor.parent = None
# Reject empty bounds in front of the film, beyond the camera and just off the left edge.
cam.data.clip_end = 5
assert not people.check()[0]['figures'][0]['in_frame']
cam.data.clip_end = 100
cam.location.x = cam.data.ortho_scale / 2 + .74
assert not people.check()[0]['figures'][0]['in_frame']
cam.location.x = cam.data.ortho_scale / 2
assert people.check()[0]['figures'][0]['in_frame']
cam.location.x = 0
for part in actor.children:
    part.hide_render = True
assert not people.check()[0]['figures'][0]['in_frame']
for part in actor.children:
    part.hide_render = False
act = actor.animation_data.action
actor.animation_data.action = None
assert any('no keyed performance' in e for e in people.check()[1])
actor.animation_data.action = act
# A zoom over the limit between all three of the old sample times.
for f, px in [(1,520), (2,630), (3,520)]:
    cam.data.ortho_scale = 3840 * 1.70 / px
    cam.data.keyframe_insert('ortho_scale', frame=f)
bpy.ops.wm.save_as_mainfile(filepath=save)
"""
save = root / 'actor.blend'
blend(make, kit, json.dumps(block), hand, save)
contract = root / 'contract.json'
contract.write_text(json.dumps(dict(people=block)))
path = root / 'report.json'
blend(kit / 'people.py', 'check', contract, '--out', path, src=save, ok=False)
rep = json.loads(path.read_text())
assert len(rep['problems']) == 1 and 'reaches 315.0 px' in rep['problems'][0], rep['problems']
assert rep['figures'][0]['motion']['reference']
print('Two scales, detail, duration, seated reach, the saved role and a one-frame zoom checked.')
