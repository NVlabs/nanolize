# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Inside Blender (CPU, no render): kit/channels.py keys data into a file and the lock's rules read it back.
Run by data_channels.py:  blender -b --factory-startup --python-exit-code 1 -P _data_blend.py -- KIT TMP
Every check prints one line; the last line is BLEND OK."""
import json
import math
import os
import sys
import time

import bpy
import numpy as np

KIT, TMP = sys.argv[sys.argv.index('--') + 1:][:2]
sys.path.insert(0, KIT)
import channels  # noqa: E402
import tremble  # noqa: E402

RATE, FPS = 480.0, 24


def say(*a):
    print('BLEND', *a, flush=True)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.render.engine = FPS, 'CYCLES'
    return sc


def empty(name, parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


def mesh(name, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


# ------------------------------------------------------------------ 1. 20,000 steps into 60 curves
sc = fresh()
n = 20000
t = np.arange(n) / RATE
obs = [empty('E%02d' % i) for i in range(20)]
vals = [np.stack([np.sin(t * (1 + i)), np.cos(t * (2 + i)), t * 0.1 * (i + 1)], axis=1) for i in range(20)]
t0 = time.time()
for ob, v in zip(obs, vals):
    got = channels.bake(ob, 'location', v, RATE, fps=FPS)
bake_s = time.time() - t0
assert got['keys'] == n and got['every'] == 1 and got['curves'] == 3, got
t0 = time.time()
worst = max(channels.readback(ob, 'location', v, RATE, fps=FPS) for ob, v in zip(obs, vals))
read_s = time.time() - t0
say('bulk: 60 curves x %d steps keyed in %.2f s, read back in %.2f s, largest difference %.3g' % (n, bake_s, read_s, worst))
assert bake_s < 20, bake_s
assert worst < 1e-4, worst
fc = channels._find(obs[3], 'location', 1)
assert len(fc.keyframe_points) == n and all(p.interpolation == 'LINEAR' for p in fc.keyframe_points[:50])
assert abs(fc.keyframe_points[1].co[0] - (1 + FPS / RATE)) < 1e-5, fc.keyframe_points[1].co[0]       # step 1 is a twentieth of a frame on
sc.frame_set(100, subframe=0.25)                     # as the file plays, between two frames
want = channels.at(vals[3], RATE, (100.25 - 1) / FPS)
assert np.abs(np.array(obs[3].location) - want).max() < 1e-4, (list(obs[3].location), want)
say('bulk: frame 100.25 plays the data', [round(x, 5) for x in obs[3].location])

# ------------------------------------------------------------------ 2. every kind of owner, in its own slot
sc = fresh()
n = 960
t = np.arange(n) / RATE
wave = 0.5 + 0.4 * np.sin(2 * math.pi * 1.5 * t)
arm_data = bpy.data.armatures.new('ARM')
arm = bpy.data.objects.new('ARM', arm_data)
sc.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
bone = arm_data.edit_bones.new('lever')
bone.head, bone.tail = (0, 0, 0), (0, 0, 1)
bpy.ops.object.mode_set(mode='OBJECT')
pb = arm.pose.bones['lever']
half = 0.5 * 0.8 * np.sin(2 * math.pi * 0.7 * t)
quat = np.stack([np.cos(half), np.sin(half), 0 * t, 0 * t], axis=1)
quat[n // 2:] *= -1                                  # the same turns, written on the other side: must not spin the bone
pose7 = np.hstack([np.stack([0 * t, 0.1 * t, 0 * t], axis=1), quat])
loc, rot = channels.pose_parts(pose7)
channels.bake_pose(pb, loc, rot, RATE, fps=FPS)
assert pb.rotation_mode == 'QUATERNION'
d = max(channels.readback(pb, 'location', loc, RATE, fps=FPS), channels.readback(pb, 'rotation_quaternion', rot, RATE, fps=FPS))
assert d < 1e-5 and abs(rot[n // 2] - rot[n // 2 - 1]).max() < 0.01, d
say('pose bone: location and quaternion, difference %.3g' % d)

box = mesh('BOX')
box.shape_key_add(name='Basis')
key = box.shape_key_add(name='open')
channels.bake(key, 'value', wave, RATE, fps=FPS)
d = channels.readback(key, 'value', wave, RATE, fps=FPS)
assert d < 1e-5, d
say('shape key value: difference %.3g' % d)

mat = bpy.data.materials.new('GLASS')
mat.use_nodes = True
box.data.materials.append(mat)
sock = mat.node_tree.nodes['Principled BSDF'].inputs['Roughness']
channels.bake(sock, 'default_value', wave, RATE, fps=FPS)
d = channels.readback(sock, 'default_value', wave, RATE, fps=FPS)
assert d < 1e-5, d
say('node input: difference %.3g' % d)

cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam)
lens = 35 + 20 * wave
channels.bake(cam.data, 'lens', lens, RATE, fps=FPS)
channels.bake(cam, 'location', np.stack([t, 0 * t, 2 + 0 * t], axis=1), RATE, fps=FPS)      # the object and its data: a slot each
d = max(channels.readback(cam.data, 'lens', lens, RATE, fps=FPS), channels.readback(cam, 'location', np.stack([t, 0 * t, 2 + 0 * t], axis=1), RATE, fps=FPS))
assert d < 1e-4, d
say('camera data lens beside the camera object\'s location: difference %.3g' % d)

lamp = bpy.data.objects.new('KEY', bpy.data.lights.new('KEY', 'POINT'))
sc.collection.objects.link(lamp)
energy = 100 + 900 * wave
channels.bake(lamp.data, 'energy', energy, RATE, fps=FPS)
d = channels.readback(lamp.data, 'energy', energy, RATE, fps=FPS)
assert d < 1e-2, d
say('light energy: difference %.3g' % d)

box['gauge'] = 0.0
channels.bake(box, '["gauge"]', wave, RATE, fps=FPS)
channels.bake(box, 'rotation_euler', wave, RATE, index=2, fps=FPS)
d = max(channels.readback(box, '["gauge"]', wave, RATE, fps=FPS), channels.readback(box, 'rotation_euler', wave, RATE, index=2, fps=FPS))
assert d < 1e-5 and channels._find(box, 'rotation_euler', 0) is None, d
say('custom property and one component: difference %.3g' % d)

# another shot of the same data: 48 frames of earlier shots before it, keyed for its own frames only
got = channels.bake(lamp, 'location', np.stack([t, t, t], axis=1), RATE, fps=FPS, frames_before=12, frames=(1, 24))
x = channels._key_frames(lamp, 'location')
assert abs(x[0] - 1.0) < 1e-6 and got['steps'][0] == 240 and x[-1] >= 24 and got['keys'] < n, (x[0], x[-1], got)
sc.frame_set(1)
assert abs(lamp.location.x - 0.5) < 1e-6, lamp.location.x      # frame 1 of that shot is second 12 / 24
say('a later shot: frame 1 shows second 0.5, %d keys' % got['keys'])

path = os.path.join(TMP, 'owners.blend')
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
d = max(channels.readback(bpy.data.objects['ARM'].pose.bones['lever'], 'rotation_quaternion', rot, RATE, fps=FPS),
        channels.readback(bpy.data.objects['BOX'].data.shape_keys.key_blocks['open'], 'value', wave, RATE, fps=FPS),
        channels.readback(bpy.data.materials['GLASS'].node_tree.nodes['Principled BSDF'].inputs['Roughness'], 'default_value', wave, RATE, fps=FPS),
        channels.readback(bpy.data.objects['CAM'].data, 'lens', lens, RATE, fps=FPS) / 50)
assert d < 1e-5, d
bpy.context.scene.frame_set(13, subframe=0.5)
got = [bpy.data.objects['BOX'].data.shape_keys.key_blocks['open'].value, bpy.data.objects['CAM'].data.lens]
want = [channels.at(wave, RATE, 12.5 / FPS), channels.at(lens, RATE, 12.5 / FPS)]
assert abs(got[0] - want[0]) < 1e-5 and abs(got[1] - want[1]) < 1e-3, (got, want)
say('saved, opened again: the file is the data (difference %.3g), frame 13.5 plays it' % d)

# ------------------------------------------------------------------ 3. thinning
sc = fresh()
ob = empty('T')
slow = np.stack([0.3 * np.sin(2 * math.pi * 0.2 * t), 0.01 * t, 0 * t], axis=1)
got = channels.bake(ob, 'location', slow, RATE, fps=FPS, every=20)
assert got['every'] == 5 and got['keys'] < n / 4, got       # never fewer than three keys in half a frame: 480 / 24 / 2 / 2
d = channels.readback(ob, 'location', slow, RATE, fps=FPS)
assert d <= channels.tolerance(slow).max(), (d, channels.tolerance(slow))
pulse = slow.copy()
pulse[501, 0] += 0.2                                 # one step that sticks out
got = channels.bake(ob, 'location', pulse, RATE, fps=FPS, every=20)
assert got['every'] == 1 and channels.readback(ob, 'location', pulse, RATE, fps=FPS) < 1e-6, got
say('thinning: smooth data keeps every 5th step (difference %.3g), a pulse of one step keeps every step' % d)
fine = np.sin(2 * math.pi * 2 * np.arange(4800) / 4800.0)
got = channels.bake(ob, 'location', fine, 4800.0, index=1, fps=FPS)
assert got['every'] == 3 and got['keys'] == len(channels._find(ob, 'location', 1).keyframe_points), got
say('thinning: 4800 steps a second are keyed every 3rd step, no key lost')

# ------------------------------------------------------------------ 4. a bound shot and the rules of the lock
def scene_of(noise_rule=True):
    """A pendulum on an empty with a mesh below it, a lamp whose energy follows it, a camera, motion blur on."""
    sc = fresh()
    rig = empty('RIG_bob')
    mesh('PEN_bob', rig)
    lamp = bpy.data.objects.new('PEN_lamp', bpy.data.lights.new('PEN_lamp', 'POINT'))
    sc.collection.objects.link(lamp)
    cam = bpy.data.objects.new('CAM_S2', bpy.data.cameras.new('CAM_S2'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.frame_start, sc.frame_end = 1, 24
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 0.5
    return sc


CON = dict(fps=24, shots=[dict(id='S1', frames=12), dict(id='S2', frames=24, data=True)],
           data=dict(program='simulate.py', rate=RATE, what='a pendulum', no_noise=True, handle=2, channels=[
               dict(name='bob', kind='pose', to='RIG_bob', what=''), dict(name='glow', kind='value', to='PEN_lamp', path='data.energy', what=''),
               dict(name='level', kind='free', what='')]))
OUT = os.path.join(TMP, 'out')
os.makedirs(OUT)
json.dump(CON, open(os.path.join(OUT, 'contracts.json'), 'w'))
open(os.path.join(OUT, 'simulate.py'), 'w').write('# stand-in\n')
P = channels.plan(OUT)
assert P['shots'][1] == dict(id='S2', frames=24, before=12, led=True) and not P['shots'][0]['led'], P
assert abs(P['covers'][0] - (12 - 2 - 1) / 24) < 1e-12 and abs(P['covers'][1] - (36 + 2 + 1) / 24) < 1e-12, P
tt = P['t0'] + np.arange(P['steps']) / RATE
ang = 0.6 * np.exp(-0.3 * tt) * np.cos(7.0 * tt)
bob = np.stack([np.sin(ang), 0 * tt, 2 - np.cos(ang), 0 * tt, -ang, 0 * tt], axis=1)


def data(folder, bob):
    channels.save(folder, RATE, dict(bob=bob, glow=200 + 100 * np.abs(ang), level=np.abs(ang)), [dict(t=0.7, kind='tick')],
                  meta=dict(program='simulate.py', seed=3), fps=24, frames=36, t0=P['t0'])
    return channels.load(folder)


D = data(os.path.join(OUT, 'data'), bob)
assert channels.verify(D, *channels._contract(OUT)[:2]) == [], channels.verify(D, *channels._contract(OUT)[:2])


def locked(change=None, bob=bob, folder='data'):
    scene_of()
    rep = channels.bind_shot(CON, 'S2', os.path.join(OUT, folder))
    if change:
        change()
    rep = channels.bind_shot(CON, 'S2', os.path.join(OUT, folder), before=rep)
    assert not rep['errors'] and not rep['waiting'] and sorted(rep['bound']) == ['bob', 'glow'], rep
    rules = {}
    return rules, channels.lock(CON, 'S2', os.path.join(OUT, folder), rules), rep


rules, rep, bound = locked()
assert rules == dict(data_match_ok=True, data_noise_ok=True, data_sampling_ok=True), (rules, rep['why'])
assert sorted(rep['pin']) == sorted(channels.PINNED) and rep['channels']['bob']['ok'] and rep['frames_before'] == 12, rep
x = channels._key_frames(bpy.data.objects['RIG_bob'], 'location')
assert x[0] <= 1 - 2 - 1 and x[-1] >= 24 + 2 + 1, (x[0], x[-1])           # the handle and one frame more are keyed
bpy.context.scene.frame_set(5)
assert abs(bpy.data.objects['RIG_bob'].location.x - channels.at(bob[:, 0], RATE, (12 + 5 - 1) / 24, P['t0'])) < 1e-5
say('a bound shot obeys the three rules; keys from frame %.2f to %.2f; worst %.3g of the tolerance' % (x[0], x[-1], rep['channels']['bob']['worst_over_tolerance']))


def noise():
    fc = channels._find(bpy.data.objects['RIG_bob'], 'location', 2)
    fc.modifiers.new('NOISE').strength = 0.05


rules, rep, _ = locked(noise)
assert rules['data_noise_ok'] is False and any('noise modifier' in w for w in rep['why']), (rules, rep['why'])
say('a noise modifier on a bound object:', [w for w in rep['why'] if 'noise' in w][0])


def shake():
    tremble.bake(bpy.data.objects['CAM_S2'], frames=24, seed=4, preset='handheld')


rules, rep, _ = locked(shake)
assert rules == dict(data_match_ok=True, data_noise_ok=False, data_sampling_ok=True), (rules, rep['why'])
say('a tremble on the camera:', rep['why'][0])
CON['data']['no_noise'] = 'bound'
rules, rep, _ = locked(shake)
assert rules['data_noise_ok'] is True, rep['why']
CON['data']['no_noise'] = True
say('with no_noise "bound" the camera may tremble')


def edit():
    fc = channels._find(bpy.data.objects['RIG_bob'], 'location', 0)
    fc.keyframe_points[len(fc.keyframe_points) // 2].co[1] += 0.05
    fc.update()


rules, rep, _ = locked(edit)
assert rules['data_match_ok'] is False and rules['data_noise_ok'] is True and 'not the data' in rep['why'][0], (rules, rep['why'])
say('an edited key:', rep['why'][0])


def retime():
    ob = bpy.data.objects['RIG_bob']
    ob.delta_location = (0, 0, 0.1)
    ob.keyframe_insert('delta_location', frame=1)


rules, rep, _ = locked(retime)
assert rules['data_match_ok'] is False and 'delta' in rep['why'][0], (rules, rep['why'])
say('an animated delta transform:', rep['why'][0])


def drive():
    d = bpy.data.objects['PEN_lamp'].data.driver_add('energy')
    d.driver.expression = '5.0'


rules, rep, _ = locked(drive)
assert rules['data_match_ok'] is False and 'glow' in rep['why'][0], (rules, rep['why'])
say('a driver over a bound value:', rep['why'][0])

# a bob that is struck inside an exposure: the renderer needs more motion steps, and the build gives them
struck = bob.copy()
i = int(round(((12 + 10 - 1) / 24 - P['t0']) * RATE))                       # frame 10 of S2
struck[i - 3:i + 4, 0] += 0.3 * np.array([0.2, 0.7, 1.0, 0.4, -0.5, -0.2, 0.1])
data(os.path.join(OUT, 'data_struck'), struck)
open(os.path.join(OUT, 'data_struck', '..', 'simulate.py'), 'a').close()
rules, rep, bound = locked(None, struck, 'data_struck')
assert rules['data_sampling_ok'] is True and bound['steps']['bob']['steps'] > 1 and bound['steps']['bob']['raised'] == ['PEN_bob'], (rules, rep['why'], bound)
need = bound['steps']['bob']['steps']
bpy.data.objects['PEN_bob'].cycles.motion_steps = 1                        # an author lowers it again
rules2 = {}
rep2 = channels.lock(CON, 'S2', os.path.join(OUT, 'data_struck'), rules2)
assert rules2 == dict(data_match_ok=True, data_noise_ok=True, data_sampling_ok=False) and 'motion_steps' in rep2['why'][0], (rules2, rep2['why'])
say('a strike inside the exposure of frame 10: the build set motion_steps %d; lowered to 1:' % need, rep2['why'][0])

# a shot the data does not lead: nothing is bound, nothing is held against it
scene_of()
rep = channels.bind_shot(CON, 'S1', os.path.join(OUT, 'data'))
rules = {}
rep2 = channels.lock(CON, 'S1', os.path.join(OUT, 'data'), rules)
assert rep['led'] is False and not rep['bound'] and all(rules.values()) and rep2['led'] is False and rep2['pin'], (rep, rules)
say('a shot without the flag is left alone')
say('OK')
