# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The kit's tremble (kit/tremble.py): irregular by construction, and in the file without Python.

1. The series, measured here with numpy and not with the kit's own measure: for every preset, three lengths of
   shot and five seeds, pitch and yaw have no frequency that carries more than about a third of the fast part's
   power, their strength comes and goes, they do not repeat, they do not follow each other, and most of the
   movement is slow. The same seed gives the same series, another seed another. A sine, and the sum of sines an
   author wrote by hand in a real film, fail the same measure: the test tests something.
2. The kit's own measure (tremble.regularity) agrees with the one here.
3. In Blender, on a CPU: a camera with its own keyed move gets a tremble; the file is saved and opened again with
   scripts off. Its own keys are as they were, the tremble is plain keys at quarter frames on the delta
   transforms, no driver and no handler exists, and at sub-frames the evaluated camera differs from the
   un-trembled move by exactly the keyed amounts, about the camera's own axes. A second bake replaces the first.
   A vehicle that carries the camera (preset mount) turns about the camera's axes and the far world shifts by
   the pixels asked for. A camera aimed by a constraint gets the same shift of the picture by its lens. An
   object whose rotation a constraint sets is refused in words. clear() takes a tremble off again."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import tremble  # noqa: E402

FPS = 24


def measure(x):
    """line, hz, repeat, swell, slow share of a path at whole frames (written apart from the kit's regularity)."""
    x = np.asarray(x, float)
    n, h = len(x), FPS // 2
    ext = np.concatenate([2 * x[0] - x[h:0:-1], x, 2 * x[-1] - x[-2:-h - 2:-1]])     # continued through its end points: a steady travel leaves nothing
    f = x - np.convolve(ext, np.ones(2 * h + 1) / (2 * h + 1), 'valid')
    f = f - f.mean()
    p = np.abs(np.fft.rfft(f))[1:] ** 2
    fq = (np.arange(len(p)) + 1) * FPS / n
    r = [float(np.dot(f[:-k], f[k:]) / math.sqrt(np.dot(f[:-k], f[:-k]) * np.dot(f[k:], f[k:]))) for k in range(1, 13)]
    first = next((k for k, v in enumerate(r) if v < 0), len(r))                      # a repeat is a return after it has turned away
    rep = max(r[first:] + [0.0])
    w = 6
    e = np.array([math.sqrt(np.mean(f[j:j + w] ** 2)) for j in range(0, n - w + 1, 3)])
    q = np.abs(np.fft.rfft(x - x.mean()))[1:] ** 2
    hz = (np.arange(len(q)) + 1) * FPS / n
    quick = np.where(fq >= 2.0, p, 0.0)                                              # 2 Hz and up: what can read as a vibration
    return dict(line=float(quick.max() / p.sum()), hz=float(fq[quick.argmax()]), repeat=rep, swell=float(e.std() / e.mean()),
                slow=float(q[hz < 2.0].sum() / q.sum()), fast=f)


# ---------------------------------------------------------------- 1. the series
worst, count = {}, 0
for preset in tremble.PRESETS:
    for frames in (56, 112, 209):
        for seed in range(1, 6):
            ch = tremble.channels(frames, seed, preset)
            assert set(ch) == set(tremble.CHANNELS) and all(len(v) == frames * tremble.SUB + 1 for v in ch.values()), (preset, frames)
            p, y = ch['pitch'][::tremble.SUB], ch['yaw'][::tremble.SUB]
            mp, my = measure(p), measure(y)
            for name, m in (('pitch', mp), ('yaw', my)):
                tag = (preset, frames, seed, name)
                assert m['line'] <= .34, ('one frequency carries too much', tag, m['line'], m['hz'])
                assert m['repeat'] <= .41, ('it repeats', tag, m['repeat'])
                assert m['swell'] >= .33, ('its strength does not vary', tag, m['swell'])
                if preset != 'shiver':               # a shiver is the fast part alone
                    assert m['slow'] >= .5, ('most of it should be slow', tag, m['slow'])
                for k in ('line', 'repeat'):
                    worst[(preset, k)] = max(worst.get((preset, k), 0), m[k])
                worst[(preset, 'swell')] = min(worst.get((preset, 'swell'), 9), m['swell'])
                count += 1
            r = abs(float(np.corrcoef(p, y)[0, 1]))
            rf = abs(float(np.corrcoef(mp['fast'], my['fast'])[0, 1]))
            assert r <= .52 and rf <= .52, ('pitch and yaw follow each other', preset, frames, seed, r, rf)
            assert tremble.channels(frames, seed, preset) == ch, 'the same seed gives the same movement'
            assert tremble.channels(frames, seed + 100, preset)['pitch'] != ch['pitch'], 'another seed gives another movement'
for preset in tremble.PRESETS:
    print('%-9s worst of 30 channels: line %.2f, repeat %.2f, swell %.2f' % (preset, worst[(preset, 'line')], worst[(preset, 'repeat')], worst[(preset, 'swell')]), flush=True)
m = tremble.PRESETS['mount']
assert tremble.PRESETS['ground']['fast'][0] > 2 * tremble.PRESETS['ground']['fast'][1], 'a rough surface shakes up and down more than sideways'
assert all(sum(tremble.PRESETS[k]['slow']) > sum(tremble.PRESETS[k]['fast']) for k in tremble.PRESETS if k != 'shiver'), 'the slow part carries the size'

t = np.arange(112) / FPS
sine = np.sin(2 * math.pi * 4.69 * t)
hand = .113 * np.sin(2 * math.pi * 4.69 * t + .44 * np.sin(2 * math.pi * .89 * t)) + .031 * np.sin(2 * math.pi * 6.38 * t) + .014 * np.sin(2 * math.pi * 8.82 * t)
for name, x in (('a sine', sine), ('the sum of sines a shot author wrote', hand)):
    m = measure(x)
    assert m['line'] > .6 and m['repeat'] > .7 and m['swell'] < .2, (name, m['line'], m['repeat'], m['swell'])
    k = tremble.regularity(list(x), FPS)
    assert not tremble.irregular(k, 112) and k['line'] > .6, (name, k)
    print('%s: line %.2f at %.2f Hz, repeat %.2f, swell %.2f' % (name, m['line'], m['hz'], m['repeat'], m['swell']), flush=True)

# ---------------------------------------------------------------- 2. the kit's own measure
ch = tremble.channels(112, 3, 'chase')
x = ch['pitch'][::tremble.SUB]
mine, kit = measure(x), tremble.regularity(x, FPS)
assert abs(mine['line'] - kit['line']) < 1e-6 and abs(mine['hz'] - kit['hz']) < 1e-6 and abs(mine['repeat'] - kit['repeat']) < 1e-6, (mine, kit)
assert abs(mine['slow'] - kit['slow_share']) < 1e-6 and abs(mine['swell'] - kit['swell']) < 1e-6 and tremble.irregular(kit, 112), (mine, kit)
assert abs(tremble.pixels(tremble.angle_for(9, 50, 3840), 50, 3840) - 9) < 1e-9 and abs(tremble.pixels(.001, 50, 3840) - .001 * 50 / 36 * 3840) < 1e-9
assert tremble.irregular(tremble.regularity([0.0] * 60), 60), 'no movement is not a regular movement'

# ---------------------------------------------------------------- 2b. what the judges are told
# The whole-shot measure of the motion view (kit/motionview.py) reads the kit's tremble as the screen paths of
# scene points near and far. It must never tell a judge that this tremble is "a regular vibration, as a machine
# makes"; a sine and two fixed sines it must call so.
import motionview as mv  # noqa: E402
import random  # noqa: E402


def track(frames, ax, ay, lx, ly, wide=3840, lens_px=3733.0):
    t, cells = np.arange(frames), []
    for i, d in enumerate([6, 8, 10, 14, 30, 60, 120, 200, 300, 400, 500, 600]):
        x, y = 400 + 3.0 * t * (20 / d) + ax + lens_px * lx / d + 100 * i, 500 + ay + lens_px * ly / d
        cells.append(dict(cell=i, distance=d, path=[[float(u), float(v)] for u, v in zip(x, y)]))
    return dict(fps=FPS, size=[wide, 2160], first=1, cells=cells)


said = {}
for preset in tremble.PRESETS:
    for frames in (48, 56, 72, 84, 112, 209):
        for seed in range(1, 13):
            ch = tremble.channels(frames, seed, preset)
            g = lambda k: np.array(ch[k][::tremble.SUB][:frames])  # noqa: E731
            w = mv.whole(track(frames, 3840 * g('yaw') / 100, 3840 * g('pitch') / 100, g('right'), g('up')))
            assert w['fast'] != 'regular' and 'as a machine makes' not in w['line'], (preset, frames, seed, w['line'])
            said[w['fast']] = said.get(w['fast'], 0) + 1
assert said.get('irregular', 0) >= .85 * sum(said.values()), said
print('the motion view on the kit\'s tremble:', said, flush=True)
reg = 0
for k, least in ((1, 70), (2, 64)):
    reg = 0
    for frames in (48, 56, 72, 84, 112, 209):
        for seed in range(1, 13):
            r, t, z = random.Random(seed), np.arange(frames), np.zeros(frames)
            ax = sum(r.uniform(2, 6) * np.sin(2 * math.pi * r.uniform(2.5, 9) * t / FPS + r.uniform(0, 6)) for _ in range(k))
            ay = sum(r.uniform(1, 4) * np.sin(2 * math.pi * r.uniform(2.5, 9) * t / FPS + r.uniform(0, 6)) for _ in range(k))
            w = mv.whole(track(frames, ax + 8 * np.sin(2 * math.pi * .3 * t / FPS + r.uniform(0, 6)), ay, z, z))
            assert w['fast'] != 'irregular', (k, frames, seed, w['line'])
            reg += w['fast'] == 'regular'
    assert reg >= least, (k, reg)
    print('the motion view on %d fixed sine(s): regular in %d of 72' % (k, reg), flush=True)

# ---------------------------------------------------------------- 3. in Blender
MAKE = root / 'make.py'
MAKE.write_text(r'''
import bpy, sys, json, math
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import tremble
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y, s.render.fps = 3840, 2160, 24


def camera(name, lens):
    d = bpy.data.cameras.new(name)
    d.lens = lens
    o = bpy.data.objects.new(name, d)
    s.collection.objects.link(o)
    return o


def empty(name):
    o = bpy.data.objects.new(name, None)
    s.collection.objects.link(o)
    return o


cam = camera('CAM_S1', 85)                           # a camera with its own keyed move
s.camera = cam
for f, loc, rot in ((1, (0, -10, 2), (math.radians(80), 0, .1)), (48, (3, -9, 2.5), (math.radians(84), .02, .5))):
    cam.location, cam.rotation_euler = loc, rot
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
first = tremble.bake(cam, 48, seed=5, preset='chase', strength=2.0)
got = tremble.bake(cam, 48, seed=3, preset='chase', samples=True)          # the second call replaces the first

aim = empty('AIM')
c2 = camera('CAM_AIMED', 50)                         # a camera that a constraint aims
c2.location = (5, -8, 1)
con = c2.constraints.new('TRACK_TO')
con.target, con.track_axis, con.up_axis = aim, 'TRACK_NEGATIVE_Z', 'UP_Y'
bpy.context.view_layer.update()
g2 = tremble.bake(c2, 24, seed=1, preset='handheld', samples=True)

veh = empty('VEHICLE')                               # a vehicle that carries a camera
veh.location, veh.rotation_euler = (1, 2, 3), (.1, .2, .3)
c3 = camera('CAM_MOUNT', 35)
c3.parent, c3.location, c3.rotation_euler = veh, (.5, 0, 1), (1.2, 0, .4)
bpy.context.view_layer.update()
g3 = tremble.bake(veh, 30, seed=9, preset='mount', peak_px=9, camera=c3, samples=True)

q = camera('CAM_QUAT', 50)                           # a camera that turns by a quaternion
q.rotation_mode = 'QUATERNION'
q.rotation_quaternion = (.9, .3, .2, .1)
g4 = tremble.bake(q, 12, seed=2, preset='shiver', samples=True)

e = empty('AIMED_EMPTY')
e.constraints.new('DAMPED_TRACK').target = aim
try:
    tremble.bake(e, 10)
    err = None
except ValueError as x:
    err = str(x)

c5 = camera('CAM_CLEAR', 50)
c5.delta_location = (0, 0, .25)
tremble.bake(c5, 10, seed=4, preset='handheld')
assert tremble._curves(c5, tremble.PATHS) and 'tremble_rot' in c5
tremble.clear(c5)
assert not tremble._curves(c5, tremble.PATHS) and 'tremble_rot' not in c5
assert abs(c5.delta_location.z - .25) < 1e-7 and max(abs(v) for v in c5.delta_rotation_euler) < 1e-7

json.dump(dict(first=first, got=got, g2=g2, g3=g3, g4=g4, err=err), open(a[1], 'w'))
bpy.ops.wm.save_as_mainfile(filepath=a[2])
''')
CHECK = root / 'check.py'
CHECK.write_text(r'''
import bpy, sys, json, math
from mathutils import Euler, Quaternion, Vector
a = sys.argv[sys.argv.index('--') + 1:]
E = json.load(open(a[0]))
s = bpy.context.scene
assert not bpy.app.autoexec_fail and not any(o.animation_data and o.animation_data.drivers for o in list(bpy.data.objects) + list(bpy.data.cameras)), 'a driver'
for h in ('frame_change_pre', 'frame_change_post', 'render_pre', 'render_post', 'depsgraph_update_pre', 'depsgraph_update_post'):
    assert not [f for f in getattr(bpy.app.handlers, h) if getattr(f, '__module__', '') in ('tremble', '__main__')], h


def curves(owner):
    ad = owner.animation_data
    bag = next(b for layer in ad.action.layers for strip in layer.strips for b in [strip.channelbag(ad.action_slot)] if b is not None)
    return {(fc.data_path, fc.array_index): fc for fc in bag.fcurves}


def world(o, t):
    f = math.floor(t)
    s.frame_set(int(f), subframe=t - f)
    return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()


def close(x, y, tol, what):
    assert abs(x - y) < tol, (what, x, y)


# the camera with its own move
cam, S = bpy.data.objects['CAM_S1'], E['got']['samples']
fc, n = curves(cam), (48 + 2) * 4 + 1
assert E['first']['keys'] == E['got']['keys'] == n == len(S['frame']) and E['got']['how'] == 'delta rotation and location'
for i in range(3):
    for path in ('rotation_euler', 'location'):
        assert len(fc[(path, i)].keyframe_points) == 2, 'the camera\'s own keys changed'
    for path in ('delta_rotation_euler', 'delta_location'):
        k = fc[(path, i)]
        assert len(k.keyframe_points) == n and not k.modifiers and all(p.interpolation == 'LINEAR' for p in k.keyframe_points), (path, i, len(k.keyframe_points))
        assert abs(k.keyframe_points[0].co[0] - 0.0) < 1e-6 and abs(k.keyframe_points[5].co[0] - 1.25) < 1e-6 and abs(k.keyframe_points[-1].co[0] - 50.0) < 1e-6
close(fc[('rotation_euler', 2)].evaluate(48), .5, 1e-6, 'own rotation')
close(fc[('location', 0)].evaluate(48), 3.0, 1e-6, 'own location')
moved = 0.0
for i in (0, 7, 50, 101, 150, 199, 200):
    t = S['frame'][i]
    M = world(cam, t)
    R = Euler([fc[('rotation_euler', k)].evaluate(t) for k in range(3)], 'XYZ').to_matrix()
    e = (R.inverted() @ M.to_3x3()).to_euler('XYZ')
    for got, key in zip(e, ('pitch', 'yaw', 'roll')):
        close(got, S[key][i], 4e-6, (key, t))
    d = R.inverted() @ (M.translation - Vector([fc[('location', k)].evaluate(t) for k in range(3)]))
    for got, key in zip(d, ('right', 'up', 'view')):
        close(got, S[key][i], 6e-5, (key, t))
    moved = max(moved, abs(S['pitch'][i]) + abs(S['yaw'][i]))
assert moved > 1e-4 and E['got']['irregular'] and E['got']['peak_px'] > 3 and E['first']['peak_px'] > E['got']['peak_px'] * .5, E['got']['say']
assert 'irregular' in E['got']['say'] and E['got']['rms_m']['up'] > .02

# the vehicle that carries the camera: it turns about the camera's axes, the camera keeps its place on it
veh, c3, S = bpy.data.objects['VEHICLE'], bpy.data.objects['CAM_MOUNT'], E['g3']['samples']
assert not c3.animation_data and len(curves(veh)[('delta_rotation_euler', 0)].keyframe_points) == (30 + 2) * 4 + 1
C0 = Euler((.1, .2, .3), 'XYZ').to_matrix() @ Euler((1.2, 0, .4), 'XYZ').to_matrix()
for i in (0, 33, 64, 128):
    t = S['frame'][i]
    e = (world(c3, t).to_3x3() @ C0.inverted()).to_euler('XYZ')          # the turn in the world ...
    L = C0 @ Euler((S['pitch'][i], S['yaw'][i], S['roll'][i]), 'XYZ').to_matrix() @ C0.inverted()      # ... is the keyed one about the camera's axes
    for got, want in zip(e, L.to_euler('XYZ')):
        close(got, want, 4e-6, ('mount', t))
peak = max(math.hypot(p, y) for p, y in zip(S['pitch'], S['yaw']))
close(peak * 35 / 36 * 3840, 9.0, 1e-3, 'peak_px')
close(E['g3']['peak_px'], 9.0, .02, 'peak_px as said')
assert all(v == 0 for v in S['right'] + S['up'] + S['view']), 'a mounted camera does not leave its vehicle'

# the camera a constraint aims: the same shift of the picture, by the lens
c2, S = bpy.data.objects['CAM_AIMED'], E['g2']['samples']
assert E['g2']['how'].startswith('lens shift') and 'TRACK_TO' in E['g2']['how'] and E['g2']['peak_deg']['roll'] == 0
assert not [k for k in curves(c2) if k[0].startswith('delta_rotation')] and len(curves(c2)[('delta_location', 2)].keyframe_points) == (24 + 2) * 4 + 1
sh = curves(c2.data)
assert len(sh[('shift_x', 0)].keyframe_points) == (24 + 2) * 4 + 1 == len(sh[('shift_y', 0)].keyframe_points)
for i in (3, 40, 90):
    close(sh[('shift_x', 0)].evaluate(S['frame'][i]), S['yaw'][i] * 50 / 36, 1e-7, 'shift_x')
    close(sh[('shift_y', 0)].evaluate(S['frame'][i]), S['pitch'][i] * 50 / 36, 1e-7, 'shift_y')

# a quaternion camera
q, S = bpy.data.objects['CAM_QUAT'], E['g4']['samples']
R = Quaternion((.9, .3, .2, .1)).normalized().to_matrix()
for i in (0, 20, 41):
    e = (R.inverted() @ world(q, S['frame'][i]).to_3x3()).to_euler('XYZ')
    for got, key in zip(e, ('pitch', 'yaw', 'roll')):
        close(got, S[key][i], 4e-6, ('quaternion', key))
assert E['err'] and 'constraint' in E['err'] and 'DAMPED_TRACK' in E['err'], E['err']
print('TREMBLE CHECK OK', E['got']['say'])
''')
out = blend(MAKE, tree / 'kit', root / 'made.json', root / 'tremble.blend')
assert (root / 'tremble.blend').stat().st_size > 10000, out[-1500:]
out = blend(CHECK, root / 'made.json', src=str(root / 'tremble.blend'))
assert 'TREMBLE CHECK OK' in out, out[-1500:]
print(out.strip().split('TREMBLE CHECK OK')[-1].strip()[:400], flush=True)
print(count, 'channels measured')
print('PASS')
