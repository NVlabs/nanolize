# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where the data, a camera that rides it, a read-out and a line meet, on a box that travels (the cab of a hoist):
a save after the shutter changed keeps the read-out's parts and passes the lock; a line asked to move before the
carrier does goes with it, its end clip too, and is not aged while it waits; a ride of a kilometre with fast
turns and a quaternion that changes sign is accepted and a camera moved off its place is not; a camera taken off
its carrier in the shot is refused where the contract names no rides. Blender on the CPU, nothing rendered."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender, work

file = work / 'cab.blend'
(work / 'simulate.py').write_text('# a motion written down for the test\n')
setup = r'''
import channels as ch
from fitout import wear, panels
import camlike
s, obs = bpy.context.scene, bpy.data.objects
s.render.engine = 'CYCLES'
off = [.025, -.12, .025, 1.25, 0., .075]
def contract(n):
    shots = [dict(id='S1', frames=n, camera_kind='action')]
    blk = ch.block(dict(rate=480, channels=[dict(name='root', kind='pose', to='Cube'), dict(name='mode',kind='free')],
                        rides=[dict(object='camera', on='root', offset=off)]), shots)[0]
    return dict(data=blk, shots=shots, fps=24)
def check(n):
    rules = {}
    got = ch.lock(contract(n), 'S1', 'data', rules)
    assert all(rules.values()), (rules, got['why'])
'''
blender(setup + r'''
s.frame_end = 48
s.render.use_motion_blur = False
cab = obs['Cube']
s.camera.parent = cab
s.camera.location, s.camera.rotation_euler = off[:3], off[3:]
top = obs.new('top', None)
s.collection.objects.link(top)
top.parent, top.location = cab, (.4, 0, .30)
s.frame_set(1)
y = np.arange(-20, 981)/480
z = 0*y
path = [(0, 0, .306), parts.via('p', (.4, 0, .30))]
lead = parts.cable(path, name='lead')
lead.parent = cab
parts.swing([lead], later=True, follow={'lead': top})
assert wear._bends(lead), 'a pending swing must not receive sliding dirt'
ch.bake_pose(top, np.column_stack([z+.4, .05*np.sin(np.pi*y), z+.30]), np.column_stack([z,z,z]), 480, t0=-1/24)
s.frame_set(1)
other = parts.cable(path, name='other', follow=top, base=cab)
assert other.parent == cab
pose = np.column_stack([z, 30*24/47*y, .003*np.sin(70*np.pi*y), z, z, .003*np.sin(70*np.pi*y)])
ch.save('data',480,dict(root=pose,mode=3.+(y>=1)), t0=-1/24,frames=48,meta=dict(program='simulate.py'))
d = panels.display('seg7', 'mode', data=ch.load('data'), name='mode', parent=cab, digits=1, refresh_hz=480)
label = parts.mark('legend', 'M', name='legend')
label.parent = d
obs['mode.bezel']['wear_test'] = 1.
con = contract(48)
before = ch.bind_shot(con, 'S1', 'data')
parts.settle((0,49))
camlike.apply(s,s.camera,'action',light='interior')
ch.bind_shot(con, 'S1', 'data', before)
assert obs['mode.bezel'].cycles.motion_steps > 1
check(48)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
''',file)
blender(setup + r'''
check(48)
assert not panels.stale()
assert obs['legend'].parent == obs['mode'] and obs['mode.bezel']['wear_test'] == 1.
n, old, share = panels.read_back(obs['mode'], 25, blend=True)
assert (n,old) == ('4','3') and abs(share-.5)<1e-4, (n,old,share)
s.frame_set(13)
top = obs['top']
clips = [o for o in top.children if o.name.startswith('clip_p')]
assert len(clips) == 2
for o in clips:
    assert (o.matrix_world.translation-top.matrix_world.translation).length < .001
for name in ('lead','other'):
    ob = obs[name]
    n = len(json.loads(ob['fit_path']))
    rings = co(ob)[:9*n].reshape(n,9,3)[:,:8].mean(1)
    assert np.linalg.norm(rings[-2]-np.array(top.matrix_world@Vector((0,0,.006)))) < .001
''',src=file)
blender(setup + r'''
s.frame_end = 960
s.camera.parent = obs['Cube']
s.camera.location, s.camera.rotation_euler = off[:3], off[3:]
camlike.apply(s, s.camera, 'action', light='overcast')
t = np.arange(-20,19221)/480
z = t*0
a = .035*np.sin(8*np.pi*t)
q = np.column_stack([z,25*t,z,np.cos(a/2),np.sin(a/2),z,z])
q[19200:,3:] *= -1
e = np.column_stack([z,25*t,z,z,z,.65*np.sin(1.4*t)+.004*np.sin(36*np.pi*t)])
for sh,pose in ((s.render.motion_blur_shutter,q),(.45,e)):
    s.render.motion_blur_shutter = sh
    ch.save('data',480,dict(root=pose,mode=3.+(t>=1)),t0=-1/24,frames=960,meta=dict(program='simulate.py'))
    con = contract(960)
    first = ch.bind_shot(con,'S1','data')
    ch.bind_shot(con,'S1','data',before=first)
    check(960)
s.camera.location.x += .05
rules = {}
ch.lock(con, 'S1', 'data', rules)
assert not rules['data_match_ok']
# No explicit rides. The lead attaches the active camera in base.setup_shot,
# after the camera proposal hook already recorded the initial empty list.
del con['data']['rides']
s.camera.parent = None
ch.note_rides(con)
s.camera.parent = obs['Cube']
first = ch.bind_shot(con,'S1','data')
s.camera.name = 'newname'
s.camera.parent = None
late = ch.bind_shot(con,'S1','data',before=first)
assert late['rides']
ch.lock(con, 'S1', 'data', rules)
assert not rules['data_match_ok']
''')
print('cabin_join ok')
