# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The character of the picture's motion (kit/proofs.py: character, compare_character, camera_track,
reference_tracks, picture_character and the command `character`), on tracks whose answers are known.

    python proof_character.py TREE        exit 0 = pass

  a known swing       a point that swings 4 times a second along a slanted line over a slow sway of half a turn a
                      second: the RMS, the band, the likeness after 0.1 and 0.2 s (the cosine says -0.81 and 0.31),
                      the kurtosis of a sine (1.5), the slant (21.8 degrees off the vertical), the slow range
  steps and rates     the same track given as steps; brought from 24 to 30 pictures a second it keeps its swing
  a single hit        one hit in an even tremble: the kurtosis rises, and only one half of the take has it
  two beside          the same motion twice as large: sizes "2 times", shares "about the same", never a verdict;
                      two rates: steps are left out and the sentence says why
  through the camera  a camera that pitches, slides, or rides with its carrier: where a far and a near point land,
                      against the closed form; Euler angles and a quaternion give the same; and against Blender
                      itself (its Euler matrix and its own projection of points through a camera)
  a measured film     step arrays as a reference pack keeps them (the tracker's sign) come back as the places
  the command         python3 kit/proofs.py character DATA --camera cam --fov 70 --points ... --reference DIR --out DIR
Nothing here is about any film."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import proofs  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
near = lambda a, b, tol: a is not None and abs(a - b) <= tol

# ---------------------------------------------------------------- a known swing
fps, n = 30.0, 600
t = np.arange(n) / fps
swing = 6.0 * np.cos(2 * np.pi * 4.0 * t)                  # up-down, pixels
sway = 10.0 * np.cos(2 * np.pi * 0.5 * t)
track = np.stack([-0.4 * swing + 0.3 * t, swing + sway + 2.0 * t], axis=1)       # with a steady drift that must not count
c = proofs.character(track, fps, height=1080, name='a known swing', keep=False)
u, a = c['updown'], c['across']
# the split and the bands where the caller gives none: once a second, octaves up to half the pictures a second
still = proofs.character(np.zeros_like(track), fps, keep=False)           # a track that does not move, beside itself: nothing differs
assert ', 0 differ' in proofs.compare_character(still, still, keep=False)['says'], proofs.compare_character(still, still, keep=False)['says']
assert c['ok'] is None and c['frames'] == 600 and c['cutoff'] == 1.0 and c['bands'] == ['1 to 2', '2 to 4', '4 to 8', 'above 8'], c['bands']
assert [proofs.band_names(proofs.octaves(1.0, r)) for r in (24, 60)] == [['1 to 2', '2 to 4', '4 to 8', 'above 8'],
                                                                       ['1 to 2', '2 to 4', '4 to 8', '8 to 16', 'above 16']]
assert proofs.band_names(proofs.octaves(2.5, 24)) == ['2.5 to 5', '5 to 10', 'above 10'] and proofs.octaves(8, 24) == ((8.0, None),)
own = proofs.character(track, fps, height=1080, cutoff=2.0, bands=[(2, 3), (3, 5), (5, None)], keep=False)         # a caller's own split and bands
assert own['cutoff'] == 2.0 and own['bands'] == ['2 to 3', '3 to 5', 'above 5'] and near(own['updown']['share'][1], 1.0, 0.01), own['bands']
assert near(u['fast_rms'], 6 / np.sqrt(2), 0.02) and near(a['fast_rms'], 0.4 * 6 / np.sqrt(2), 0.01), (u['fast_rms'], a['fast_rms'])
assert near(u['fast_p99'], 6.0, 0.05) and near(u['share'][1] + u['share'][2], 1.0, 0.01) and near(u['strongest_hz'], 4.0, 0.06), (u['fast_p99'], u['share'], u['strongest_hz'])
assert near(u['autocorr_0p1'], np.cos(0.8 * np.pi), 0.02) and near(u['autocorr_0p2'], np.cos(1.6 * np.pi), 0.02), (u['autocorr_0p1'], u['autocorr_0p2'])
assert near(u['kurtosis'], 1.5, 0.01) and near(u['slow_range'], 20.0, 0.3) and near(a['slow_range'], 0.0, 0.05), (u['kurtosis'], u['slow_range'], a['slow_range'])
assert near(c['direction_deg'], np.degrees(np.arctan(0.4)), 0.1) and near(c['corr_steps'], -1.0, 0.25) and c['slant'] == 'up goes with right', (
    c['direction_deg'], c['corr_steps'], c['slant'])
assert near(c['one_line'], 1.0, 1e-3) and len(c['halves']) == 2 and near(c['halves'][1]['updown']['fast_rms'], 6 / np.sqrt(2), 0.05)
rows = {r['measure']: r for r in c['rows']}
rows_own = {r['measure']: r for r in own['rows']}
assert near(rows['swing, RMS, share of the picture height']['updown'], 100 * 6 / np.sqrt(2) / 1080, 0.002) and 'does not judge by it' in c['says']
assert rows_own['share of the swing\'s power, 3 to 5 a second']['unit'] == '%' and near(rows_own['share of the swing\'s power, 3 to 5 a second']['updown'], 100, 1)
assert 'share of the swing\'s power, 2 to 4 a second' in rows and 'share of the swing\'s power, 3 to 5 a second' not in rows
print('a known swing: %.3f px RMS up-down (4.243), %.1f %% at 3 to 5 a second (a caller\'s band), likeness %.2f and %.2f (-0.81, 0.31), kurtosis %.2f, %.1f degrees off the vertical'
      % (u['fast_rms'], 100 * own['updown']['share'][1], u['autocorr_0p1'], u['autocorr_0p2'], u['kurtosis'], c['direction_deg']))

# ---------------------------------------------------------------- the same as steps; another rate; too short
s = proofs.character(np.diff(track, axis=0), fps, steps=True, keep=False)
assert near(s['updown']['fast_rms'], u['fast_rms'], 1e-9) and s['frames'] == 600
t24 = np.arange(480) / 24.0
tr24 = np.stack([np.zeros(480), 6.0 * np.sin(2 * np.pi * 4.0 * t24)], axis=1)
r30 = proofs.resample_track(tr24, 24, 30)
c30 = proofs.character(r30, 30, keep=False)
assert len(r30) == 599 and near(c30['updown']['fast_rms'], 6 / np.sqrt(2), 0.05) and near(c30['updown']['strongest_hz'], 4.0, 0.06), (len(r30), c30['updown'])
short = proofs.character(track[:30], fps, keep=False)
assert not short['rows'] and 'Nothing is said' in short['says']
try:
    proofs.character(np.zeros((100, 3)), 30, keep=False)
    raise AssertionError('a track of three columns was taken')
except ValueError:
    pass

# ---------------------------------------------------------------- a single hit
rng = np.random.default_rng(3)
even = rng.normal(0, 2.0, (600, 2))
hit = even.copy()
hit[450:453, 1] += (25.0, -30.0, 18.0)
ce, ch = proofs.character(even, fps, keep=False), proofs.character(hit, fps, keep=False)
assert near(ce['updown']['kurtosis'], 3.0, 0.5) and ch['updown']['kurtosis'] > 6.0, (ce['updown']['kurtosis'], ch['updown']['kurtosis'])
assert ch['halves'][1]['updown']['kurtosis'] > 6.0 and near(ch['halves'][0]['updown']['kurtosis'], 3.0, 1.0), [h['updown']['kurtosis'] for h in ch['halves']]
assert near(ch['largest_step']['at_s'], 451 / 30.0, 0.04) and ch['largest_step']['px'] > 40, ch['largest_step']
print('a single hit: kurtosis %.2f against %.2f without it; the halves say %.2f and %.2f; largest step %.1f px at %.2f s' % (
    ch['updown']['kurtosis'], ce['updown']['kurtosis'], ch['halves'][0]['updown']['kurtosis'], ch['halves'][1]['updown']['kurtosis'],
    ch['largest_step']['px'], ch['largest_step']['at_s']))

# ---------------------------------------------------------------- two beside each other
double = proofs.character(2 * track, fps, height=1080, name='twice', keep=False)
cmp_ = proofs.compare_character(double, c, keep=False)
w = {r['measure']: r['words'] for r in cmp_['rows']}
assert cmp_['ok'] is None and w['swing up-down, RMS'] == 'the first is 2 times the second' and w['power up-down, 2 to 4 a second'] == 'about the same', w
assert w['kurtosis, up-down'] == 'about the same' and w['line of the motion, degrees off the vertical'] == 'about the same' and 'not which is right' in cmp_['says']
tall = proofs.character(2 * track, fps, height=2160, name='twice the lines', keep=False)        # the same share of a picture twice as high
assert proofs.compare_character(tall, c, keep=False)['rows'][0]['words'] == 'about the same'
other = proofs.compare_character(proofs.character(tr24, 24, keep=False), c, keep=False)
assert 'pictures a second' in other['says'] and not [r for r in other['rows'] if 'step between' in r['measure']], other['says']
assert all('pass' not in r['words'] and 'fail' not in r['words'] for r in cmp_['rows'])
print('two beside: %s' % cmp_['says'][:150])

# ---------------------------------------------------------------- through the camera: closed forms
W, H, fov = 1920, 1080, 70.0
f = (W / 2) / np.tan(np.radians(fov) / 2)


class Made:
    """A data folder in memory: poses at 240 a second from second 0."""
    rate, t0, names = 240.0, 0.0, ['cam', 'deck']

    def __init__(self, cam, deck=None):
        self.c = dict(cam=cam, deck=deck)
        self.end = (len(cam) - 1) / self.rate

    def at(self, name, seconds):
        import telemetry
        return telemetry.sample(self.c[name], (np.asarray(seconds, float) - self.t0) * self.rate)


tt = np.arange(0, 4 * 240 + 1) / 240.0
pitch = 0.02 * np.sin(2 * np.pi * 3.0 * tt)
slide = 0.05 * np.sin(2 * np.pi * 2.0 * tt)
zero = np.zeros_like(tt)
turning = np.stack([zero, zero, zero, pitch, zero, zero], axis=1)
tr = proofs.camera_track(Made(turning), 'cam', fov, [(W / 2, H / 2, 'far'), (W / 2, H / 2, 2.0)], size=(W, H), fps=24, rest='first')
want = H / 2 + f * np.tan(0.02 * np.sin(2 * np.pi * 3.0 * tr['t']))
assert tr['fps'] == 24 and len(tr['t']) == 97 and np.abs(tr['points'][0]['track'][:, 1] - want).max() < 1e-6, np.abs(tr['points'][0]['track'][:, 1] - want).max()
still = proofs.character(tr['points'][0]['track'], tr['fps'], height=H, keep=False)                    # a coordinate that does not move at all
assert {r['measure']: r['words'] for r in proofs.compare_character(still, c, keep=False)['rows']}['swing across, RMS'] == 'only the second has any' and still['direction_deg'] == 0
assert still['across']['fast_rms'] == 0 and still['across']['kurtosis'] is None and still['across']['share'][0] is None and 'up-down power' in still['says']
assert np.abs(tr['points'][0]['track'][:, 0] - W / 2).max() < 1e-9 and np.abs(tr['points'][1]['track'] - tr['points'][0]['track']).max() < 1e-6      # a pure turn moves near and far alike
sliding = np.stack([slide, zero, zero, zero, zero, zero], axis=1)
ts = proofs.camera_track(Made(sliding), 'cam', fov, [(W / 2, H / 2, 'far'), (W / 2, H / 2, 2.0)], size=(W, H), fps=24, rate=30, rest='first')
sl = 0.05 * np.sin(2 * np.pi * 2.0 * ts['t'])
assert ts['fps'] == 30 and np.abs(ts['points'][0]['track'] - (W / 2, H / 2)).max() < 1e-9                 # a far point does not see the camera slide
assert np.abs(ts['points'][1]['track'][:, 0] - (W / 2 - f * sl / 2.0)).max() < 1e-6                       # a point 2 m away goes the other way
half = pitch / 2
quat = np.stack([zero, zero, zero, np.cos(half), np.sin(half), zero, zero], axis=1)
tq = proofs.camera_track(Made(quat), 'cam', fov, [(700, 300, 1.5)], size=(W, H), fps=24, rest='first')
te = proofs.camera_track(Made(turning), 'cam', fov, [(700, 300, 1.5)], size=(W, H), fps=24, rest='first')
assert np.abs(tq['points'][0]['track'] - te['points'][0]['track']).max() < 1e-6 and np.abs(te['points'][0]['track'][0] - (700, 300)).max() < 1e-6
both = np.stack([slide, 2 * slide, zero, pitch, 0.5 * pitch, 2 * pitch], axis=1)
tc = proofs.camera_track(Made(both, both), 'cam', fov, [(700, 300, 1.5), (1200, 800, 'far')], size=(W, H), fps=24, carrier='deck')
assert all(np.abs(p['track'] - p['track'][0]).max() < 1e-6 for p in tc['points'])                       # what rides with the camera stands still in its picture
cc = proofs.character(tr['points'][0]['track'], tr['fps'], height=H, keep=False)
assert near(cc['updown']['strongest_hz'], 3.0, 0.3) and near(cc['updown']['fast_rms'], f * 0.02 / np.sqrt(2), 0.5) and cc['direction_deg'] < 1.0, cc['updown']
print('through the camera: a pitch of 0.02 rad at 3 a second through %.0f degrees gives %.2f px RMS up-down (%.2f by hand)' % (
    fov, cc['updown']['fast_rms'], f * 0.02 / np.sqrt(2)))

# ---------------------------------------------------------------- against Blender's own Euler angles and projection
exe = proofs.find_blender()
assert exe, 'no blender on this node'
script = root / 'cam.py'
script.write_text(r'''
import json, sys
import bpy
from mathutils import Euler, Vector
from bpy_extras.object_utils import world_to_camera_view
out, poses, points = sys.argv[-3], json.loads(sys.argv[-2]), json.loads(sys.argv[-1])
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
cd = bpy.data.cameras.new('C'); cd.lens = 20.0; cd.sensor_width = 36.0; cd.sensor_fit = 'HORIZONTAL'
ob = bpy.data.objects.new('C', cd); sc.collection.objects.link(ob); sc.camera = ob
ob.rotation_mode = 'XYZ'
res = dict(angle_x=cd.angle_x, matrices=[], pixels=[])
for p in poses:
    ob.location, ob.rotation_euler = p[:3], p[3:6]
    bpy.context.view_layer.update()
    res['matrices'].append([list(r) for r in Euler(p[3:6], 'XYZ').to_matrix()])
    res['pixels'].append([[(v.x * 1920, (1 - v.y) * 1080, v.z) for v in [world_to_camera_view(sc, ob, Vector(q))]][0] for q in points])
json.dump(res, open(out, 'w'))
''')
rng = np.random.default_rng(11)
poses = np.concatenate([rng.uniform(-0.3, 0.3, (12, 3)), rng.uniform(-0.5, 0.5, (12, 3)) + (1.2, 0, 0)], axis=1)      # looking roughly along +Y
points = [[0.4, 6.0, 0.3], [-1.0, 4.0, -0.5], [0.0, 30.0, 2.0]]
t0 = time.time()
p = subprocess.run([exe, '-b', '--factory-startup', '-P', str(script), '--', str(root / 'cam.json'), json.dumps(poses.tolist()), json.dumps(points)],
                   capture_output=True, text=True, timeout=300)
assert p.returncode == 0 and (root / 'cam.json').is_file(), (p.stdout + p.stderr)[-1500:]
got = json.loads((root / 'cam.json').read_text())
assert np.abs(proofs._rotations(poses) - np.array(got['matrices'])).max() < 1e-6, 'the Euler angles are not Blender\'s'


class Still(Made):
    rate = 1.0


mine = proofs.camera_track(Still(poses), 'cam', np.degrees(got['angle_x']), [('at',) + tuple(q) for q in points], size=(W, H), fps=1, rate=1)
theirs = np.array(got['pixels'])                           # (poses, points, 3)
worst = max(np.abs(mine['points'][k]['track'] - theirs[:, k, :2]).max() for k in range(3))
assert len(mine['t']) == 12 and worst < 0.01, worst
print('against Blender: 12 poses, 3 points: the Euler matrices agree, the places in the picture within %.4f px (%.0f s)' % (worst, time.time() - t0))

# ---------------------------------------------------------------- a measured film as a reference pack keeps it
ref = root / 'pack' / 'clip' / 'measure'
ref.mkdir(parents=True)
place = track - track[0]
np.save(ref / 'shift_wall_left.npy', place[:-1] - place[1:])        # the tracker's sign: place(i) - place(i + 1)
np.save(ref / 'shift_bad.npy', np.zeros((5, 3)))
told = []
assert proofs.reference_tracks(root / 'pack', say=told.append) == [] and 'does not state fps and height' in told[0]      # no rate is assumed for footage
(ref / 'measure.json').write_text(json.dumps(dict(fps=30, height=1080)))
back = proofs.reference_tracks(root / 'pack')
assert len(back) == 1 and back[0]['name'] == 'wall left' and back[0]['fps'] == 30 and back[0]['height'] == 1080 and np.abs(back[0]['track'] - place).max() < 1e-9
(ref / 'measure.json').write_text(json.dumps(dict(fps=25, height=720)))
assert proofs.reference_tracks(ref)[0]['fps'] == 25 and proofs.reference_tracks(ref)[0]['height'] == 720 and proofs.reference_tracks(root) == []
(ref / 'measure.json').write_text(json.dumps(dict(fps=30, height=1080)))

# ---------------------------------------------------------------- the picture check's result, described
res = dict(size=[960, 540], step=1, rows=[
    dict(region=1, what='grid a1', corr=0.6, _meas=np.diff(track[:200], axis=0) * 0.5, _pred=np.diff(track[:200], axis=0) * 0.5),
    dict(region=2, what='grid a2', corr=0.99, _meas=np.vstack([np.full((3, 2), np.nan), np.diff(track, axis=0) * 0.5]),
         _pred=np.vstack([np.full((3, 2), np.nan), np.diff(track, axis=0) * 0.5 * 1.5]))])
got = proofs.picture_character(res, 30, shot='S1', reference=back, keep=False)
kinds = [g['kind'] for g in got]
assert kinds == ['character', 'character', 'compare_character', 'character', 'compare_character'], kinds
assert 'region 2' in got[0]['name'] and got[1]['frames'] == 600 and near(got[1]['updown']['fast_rms'], 0.5 * 6 / np.sqrt(2), 0.02) and got[1]['height'] == 540
assert got[2]['rows'][0]['words'] == 'the first is 1.5 times the second' and got[4]['rows'][0]['words'] == 'about the same', (got[2]['rows'][0], got[4]['rows'][0])
rep = proofs.report(root / 'pic', got, title='character')
assert rep['ok'] is None and len([x for x in rep['files'] if x.endswith('.png')]) == 3 and '| measure |' in (root / 'pic' / 'PROOF.md').read_text()

# ---------------------------------------------------------------- the command, on a data folder, with a reference
data = root / 'out' / 'data'
data.mkdir(parents=True)
with open(data / 'channels.npz', 'wb') as fh:
    np.savez(fh, rate=np.float64(240.0), t0=np.float64(-0.1), c_cam=np.stack([slide, zero, zero, pitch + 1.3, zero, zero], axis=1)[:, :6])
(data / 'events.jsonl').write_text('')
(data / 'META.json').write_text(json.dumps(dict(program='simulate.py', rate=240.0, t0=-0.1, channels=dict(cam=dict(shape=[len(tt), 6], unit='m, rad', what='the camera')))))
t0 = time.time()
p = subprocess.run([sys.executable, str(tree / 'kit' / 'proofs.py'), 'character', str(data), '--camera', 'cam', '--fov', '70', '--points', '960,540,far',
                    '700,300,1.5', '--frames', '1:72', '--reference', str(root / 'pack'), '--out', str(root / 'cli')], capture_output=True, text=True, timeout=300)
assert p.returncode == 0, (p.stdout + p.stderr)[-2000:]
made = json.loads((root / 'cli' / 'proof.json').read_text())
titles = [r['title'] for r in made['results']]
assert len(titles) == 5 and 'the point seen at 960, 540, far' in titles[0] and 'the reference film, wall left' in titles[2] and made['ok'] is None, titles
assert made['results'][0]['frames'] == 72 and made['results'][0]['fps'] == 24 and '| measure | across | up-down | unit |' in p.stdout
assert 'in words' in p.stdout and 'does not judge by it' in p.stdout and (root / 'cli' / 'PROOF.md').is_file()
print('the command: 2 points of a 72 frame shot and a reference film beside them in %.1f s' % (time.time() - t0))
print('proof_character ok')
