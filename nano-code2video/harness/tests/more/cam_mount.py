# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The measure of a camera on a mount (kit/cammount.py) says what is there: the size of the fast part in degrees
and as a share of the picture, where its power lies, how a mount rings and how fast the ring dies, taken from a
turning camera against its carrier, from a tracker's shifts and from a data folder on the scene's clock; and it
speaks of the same sizes as kit/tremble.py.

    python cam_mount.py TREE        exit 0 = pass          (numpy only)
"""
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import cammount as cm  # noqa: E402
import tremble  # noqa: E402


def ringing(hz, zeta, rate, seconds, seed):
    """A mount that is hit at random all the time: a damped swing driven by noise, sampled at RATE."""
    rng = np.random.default_rng(seed)
    wn = 2 * math.pi * hz
    wd = wn * math.sqrt(1 - zeta * zeta)
    r = math.exp(-zeta * wn / rate)
    a1, a2 = 2 * r * math.cos(wd / rate), -r * r
    n = int(seconds * rate)
    e = rng.standard_normal(n + 400)
    x = np.zeros(n + 400)
    for i in range(2, n + 400):
        x[i] = a1 * x[i - 1] + a2 * x[i - 2] + e[i]
    return x[400:]


RATE, FPS = 96.0, 24.0
per_w, per_h = cm.lens_scale(lens_mm=16.0)
assert abs(per_w - math.degrees(36 / 16.0)) < 1e-9 and abs(per_h - per_w * 9 / 16) < 1e-9
assert abs(cm.lens_scale(hfov_deg=100.0)[0] - math.degrees(2 * math.tan(math.radians(50)))) < 1e-9 and abs(cm.lens_scale(hfov_deg=100.0, bent=True)[0] - 100.0) < 1e-9
assert abs(math.degrees(tremble.frame_angle(16.0)) - per_w) < 1e-9, 'tremble.py and this file size a picture differently'

# ---- a mount that rings: its frequency, its damping, where the power lies, how large it is on screen
got = {}
for zeta in (0.05, 0.15, 0.3):
    y = ringing(8.0, zeta, RATE, 60, 3)
    y *= 0.35 / y.std()
    x = ringing(8.0, zeta, RATE, 60, 4)
    x *= 0.2 / x.std()
    m = cm.measure(np.stack([x, y], 1), RATE, FPS, per_h, per_w, what='the test mount')
    u = m['updown']
    assert abs(u['ring']['hz'] - 8.0 * math.sqrt(1 - zeta * zeta)) < 0.6, (zeta, u['ring'])
    assert abs(u['ring']['damping_ratio'] - zeta) < 0.2 * zeta + 0.02, (zeta, u['ring'])
    assert abs(u['fast_rms_deg'] - 0.35) < 0.03 and abs(m['across']['fast_rms_deg'] - 0.2) < 0.018, (u['fast_rms_deg'], m['across']['fast_rms_deg'])
    assert u['fast_rms_deg'] < u['fast_p99_deg'] <= u['fast_peak_deg'] and 2.0 < u['fast_p99_deg'] / u['fast_rms_deg'] < 3.5
    assert abs(u['fast_rms_height'] - u['fast_rms_deg'] / per_h) < 1e-4 and abs(u['step_rms_height'] - u['step_rms_deg'] / per_h) < 1e-4
    assert abs(u['step_rms_deg'] - float(np.sqrt((np.diff(y[::4]) ** 2).mean()))) < 1e-3, 'the shift from one frame of the picture to the next'
    assert (zeta > 0.2 or max(u['fast_power_share'].items(), key=lambda kv: kv[1])[0] in ('4-8 Hz', '8-16 Hz')) and abs(sum(u['fast_power_share'].values()) - 1) < 0.02, u['fast_power_share']
    assert abs(m['tremble']['fast_pct'][0] - 100 * u['fast_rms_deg'] / per_w) < 1e-3 and m['tremble']['fast_pct'][1] < m['tremble']['fast_pct'][0]
    assert 'degrees RMS' in m['say'] and 'the test mount' in m['say'] and '%.1f Hz' % u['ring']['hz'] in m['say']
    assert abs(m['corr_across_updown_step']) < 0.15 and len(m['hits']) == 5 and all(0 <= h['t'] <= 60 for h in m['hits'])
    got[zeta] = u['ring']
assert got[0.05]['damping_ratio'] < got[0.15]['damping_ratio'] < got[0.3]['damping_ratio'] and got[0.05]['settle_s'] > got[0.3]['settle_s']
print('ring', got)

# a slow lean of the carrier is the slow part, not shake; a movement without any swing has no ring to report
t = np.arange(int(20 * RATE)) / RATE
lean = np.stack([2.0 * np.sin(2 * np.pi * 0.2 * t), 1.0 * np.sin(2 * np.pi * 0.3 * t + 1)], 1)
m = cm.measure(lean, RATE, FPS, per_h, per_w)
assert m['updown']['fast_rms_deg'] < 0.01 and m['across']['fast_rms_deg'] < 0.01, ('a slow lean measured as shake', m['updown']['fast_rms_deg'], m['across']['fast_rms_deg'])
assert abs(m['across']['slow_rms_deg'] - 2.0 / math.sqrt(2)) < 0.06 and m['across']['slow_range_deg'] > 3.5
assert cm.measure(np.zeros((64, 2)), RATE)['updown']['ring']['hz'] is None
for bad in (np.zeros((8, 2)), np.zeros((64, 4)), np.zeros(64)):
    try:
        cm.measure(bad, RATE)
        raise SystemExit('a wrong array was measured')
    except ValueError:
        pass

# ---- a tracker's shifts from frame to frame give the same measure as the angles they came from
ang = np.stack([ringing(5.0, 0.15, 30.0, 40, 5), ringing(5.0, 0.15, 30.0, 40, 6)], 1) * 0.02
pw, ph = cm.lens_scale(hfov_deg=100.0, aspect=1080 / 1920.0)
px = ang * (1920.0 / pw)
a = cm.measure(ang, 30.0, 30.0, ph, pw)
b = cm.of_track(np.diff(px, axis=0), fps=30.0, height=1080, width=1920, hfov_deg=100.0)
for ax in ('across', 'updown'):
    for k in ('fast_rms_deg', 'fast_p99_deg', 'step_rms_deg', 'fast_rms_height'):
        assert abs(a[ax][k] - b[ax][k]) < 0.01 * a[ax][k] + 1e-4, (ax, k, a[ax][k], b[ax][k])
assert b['source']['kind'] == 'track' and b['fps'] == 30.0
assert b['split_hz'] == 1 and list(b['updown']['fast_power_share']) == ['1-2 Hz', '2-4 Hz', '4-8 Hz', '8-15 Hz'], 'octaves from the split, and no band beyond half the frame rate'
bent = cm.of_track(np.diff(px, axis=0), fps=30.0, height=1080, width=1920, hfov_deg=100.0, bent=True)
assert bent['updown']['fast_rms_deg'] < b['updown']['fast_rms_deg'], 'at the centre a bent lens takes fewer degrees per pixel than a straight one of the same width'

# ---- a camera that turns against a carrier that turns much more
n = 960
ts = np.arange(n) / RATE
yaw, pitch, roll = np.radians(0.5 * np.sin(2 * np.pi * 6 * ts)), np.radians(0.3 * np.sin(2 * np.pi * 9 * ts + 1)), np.radians(0.2 * np.sin(2 * np.pi * 4 * ts + 2))


def rot(axis, a):
    c, s, z, o = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    m = dict(x=[[o, z, z], [z, c, -s], [z, s, c]], y=[[c, z, s], [z, o, z], [-s, z, c]], z=[[c, -s, z], [s, c, z], [z, z, o]])[axis]
    return np.array(m).transpose(2, 0, 1)


carrier = rot('z', np.radians(40 * np.sin(2 * np.pi * 0.2 * ts))) @ rot('x', np.radians(10 * np.sin(2 * np.pi * 0.3 * ts)))
for i, (axis, a) in enumerate((('y', yaw), ('x', pitch), ('z', roll))):          # the camera's up, right and view axis
    alone = cm.turns(carrier @ rot(axis, a), carrier)
    want = np.zeros((n, 3))
    want[:, i] = np.degrees(a - a[0])
    assert np.abs(alone - want).max() < 1e-6, (axis, np.abs(alone - want).max())
local = rot('y', yaw) @ rot('x', pitch) @ rot('z', roll)
both = cm.turns(carrier @ local, carrier)
assert np.abs(both - np.degrees(np.stack([yaw - yaw[0], pitch - pitch[0], roll - roll[0]], 1))).max() < 0.02
assert np.abs(cm.turns(carrier @ local, carrier) - cm.turns(local)).max() < 1e-9 and np.ptp(cm.turns(carrier @ local), axis=0).max() > 20, 'without the carrier its turning is in the measure'
m = cm.measure(both, RATE, FPS, per_h, per_w)
assert abs(m['across']['fast_rms_deg'] - 0.5 / math.sqrt(2)) < 0.01 and abs(m['updown']['fast_rms_deg'] - 0.3 / math.sqrt(2)) < 0.01 and abs(m['roll']['fast_rms_deg'] - 0.2 / math.sqrt(2)) < 0.01
assert m['across']['strongest_hz'][0] == 6.0 and m['updown']['strongest_hz'][0] == 9.0 and m['across']['fast_power_share']['4-8 Hz'] > 0.9
e = np.stack([0.3 * np.sin(ts), 0.2 * np.cos(ts), 0.5 * np.sin(2 * ts)], 1)     # Euler angles XYZ and the same turn as a quaternion
qx = np.stack([np.cos(e[:, 0] / 2), np.sin(e[:, 0] / 2), 0 * ts, 0 * ts], 1)
assert np.abs(cm._matrices(np.stack([e[:, 0], 0 * ts, 0 * ts], 1)) - cm._matrices(qx)).max() < 1e-12
assert np.abs(cm._matrices(e) - rot('z', e[:, 2]) @ rot('y', e[:, 1]) @ rot('x', e[:, 0])).max() < 1e-12

# ---- a data folder, on the scene's clock: one shot is a window of it
tmp = tempfile.TemporaryDirectory()
folder = Path(tmp.name)
T0, SEC = -0.5, 6.0
tt = T0 + np.arange(int(SEC * RATE) + 1) / RATE
psi = np.radians(40 * np.sin(2 * np.pi * 0.1 * tt))
loud = np.where((tt >= 1.0) & (tt <= 3.0), 1.0, 0.1)             # the mount shakes during the second shot only
a_, b_ = np.radians(0.4 * np.sin(2 * np.pi * 7 * tt)) * loud, np.radians(0.25 * np.sin(2 * np.pi * 10 * tt)) * loud
body = np.stack([tt, 0 * tt, 0 * tt, 0 * tt, 0 * tt, psi], 1)
cam = np.stack([tt, 0 * tt, 0 * tt + 1.2, np.pi / 2 + b_, 0 * tt, psi + a_], 1)
np.savez(folder / 'channels.npz', rate=np.float64(RATE), t0=np.float64(T0), c_body=body, c_cam=cam, c_speed=np.abs(tt))
shot = cm.of_channels(folder, 'cam', carrier='body', fps=FPS, lens_mm=16.0, frames_before=24, frames=48)
assert shot['source']['span_s'] == [1.0, round(1.0 + 47 / FPS, 4)] and shot['samples'] == 47 * 4 + 1, shot['source']
assert abs(shot['across']['fast_rms_deg'] - 0.4 / math.sqrt(2)) < 0.02 and abs(shot['updown']['fast_rms_deg'] - 0.25 / math.sqrt(2)) < 0.02, (
    shot['across']['fast_rms_deg'], shot['updown']['fast_rms_deg'])
first = cm.of_channels(folder, 'cam', carrier='body', fps=FPS, lens_mm=16.0, frames_before=0, frames=24)
assert first['source']['span_s'][0] == 0.0 and first['across']['fast_rms_deg'] < 0.2 * shot['across']['fast_rms_deg'], 'the window of another shot'
world = cm.of_channels(folder, 'cam', fps=FPS, lens_mm=16.0)
assert world['across']['slow_range_deg'] > 40 and world['source']['span_s'] == [T0, round(T0 + SEC, 4)]
for bad in ('speed', 'nothing'):
    try:
        cm.of_channels(folder, bad)
        raise SystemExit('a channel that is no pose was measured')
    except ValueError:
        pass

# ---- two measures side by side, and the same sizes as tremble.py
double = cm.measure(2 * both, RATE, FPS, per_h, per_w)
c = cm.compare(double, m)
assert abs(c['across']['fast_rms'] - 2) < 0.01 and abs(c['updown']['on_screen'] - 2) < 0.02 and c['across']['strongest_band'] == ['4-8 Hz', '4-8 Hz'], c
assert 'against' in c['say'] and '2.00 times' in c['say']
for preset in ('ground', 'mount'):
    ch = tremble.channels(240, 11, preset)                        # the preset at strength 1, another seed than as_tremble uses
    deg = np.stack([ch['yaw'], ch['pitch']], 1) * per_w / 100.0  # per cent of the frame width, as degrees at this lens
    one = cm.as_tremble(cm.measure(deg, FPS * tremble.SUB, FPS, per_h, per_w), preset)
    three = cm.as_tremble(cm.measure(3 * deg, FPS * tremble.SUB, FPS, per_h, per_w), preset)
    assert 0.6 < one['strength'] < 1.6, (preset, 'a tremble of strength 1 measures as', one)
    assert abs(three['strength'] / one['strength'] - 3) < 0.05 and 'strength=%.2f' % three['strength'] in three['say']
    print(preset, one)
try:
    cm.as_tremble(cm.measure(both, RATE), 'ground')
    raise SystemExit('a measure without a lens was turned into a strength')
except ValueError:
    pass
print('cam_mount: ok')
