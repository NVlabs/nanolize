# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The exposure of a small camera (kit/camlike.py) answers a change of the picture as the kit says: with the stated
time constants (quicker when the picture gets brighter), inside its range of stops, without hunting after a
flicker, in steps no larger than a real camera shows; the meter rests where it says; the shutter rule keeps the
exposure time inside the kind's limits; the fitted lens is the projection asked for.

    python cam_response.py TREE        exit 0 = pass          (numpy only)
"""
import math
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import camlike as cl  # noqa: E402

FPS = 24.0


def t63(series, at, a, b, fps=FPS):
    """Seconds after sample AT until the series has covered 63.2 % of the way from A to B (between samples: a line)."""
    goal = a + (b - a) * (1 - math.exp(-1))
    s = np.asarray(series[at:], float)
    done = (s <= goal) if b < a else (s >= goal)
    i = int(np.argmax(done))
    assert done[i] and i > 0, 'the response never covered 63 % of the step'
    return (i - 1 + (goal - s[i - 1]) / (s[i] - s[i - 1])) / fps


# ---- a step: the stated time constant on each side, and the brighter side is the quicker one
ex = dict(tau_bright=0.35, tau_dark=0.9, stops=(-3.0, 3.0), dead=0.08, step=0)
down = cl.respond([2.0] * 24 + [0.0] * 120, FPS, **ex)            # the picture got brighter: the exposure comes down
up = cl.respond([0.0] * 24 + [2.0] * 120, FPS, **ex)              # the picture got darker
assert np.allclose(down[:24], 2.0) and np.allclose(up[:24], 0.0), 'the camera is at rest before the step'
assert down[24] == 2.0 and up[24] == 0.0, 'the first frame after the change still has the old exposure'
td, tu = t63(down, 24, 2.0, 0.0), t63(up, 24, 0.0, 2.0)
assert abs(td - 0.35) < 0.03, ('time constant, brighter', td)
assert abs(tu - 0.9) < 0.03, ('time constant, darker', tu)
assert td < tu
assert abs(down[-1]) < 0.08 and abs(up[-1] - 2.0) < 0.08, 'the response ends within the dead band of the wish'
assert np.all(np.diff(down) <= 1e-12) and np.all(np.diff(up) >= -1e-12), 'no overshoot'

# ---- every kind: its own constants, no step a camera would not show, at rest in the end
for kind, k in cl.KINDS.items():
    e = k['exposure']
    assert 0.3 <= e['tau_bright'] <= e['tau_dark'] <= 1.5, (kind, 'time constants between 0.3 and 1.5 s, the brighter side not slower')
    lo, hi = e['stops']
    r = cl.respond([hi] * 12 + [lo] * 240 + [hi] * 480, FPS, **e)
    assert abs(t63(r, 12, hi, lo) - e['tau_bright']) < 0.06 and abs(t63(r, 252, lo, hi) - e['tau_dark']) < 0.06, kind
    most = (hi - lo) * (1 - math.exp(-1 / (FPS * e['tau_bright']))) + e['step']
    assert np.abs(np.diff(r)).max() <= most + 1e-9, (kind, 'a larger step than the response allows', np.abs(np.diff(r)).max(), most)
    assert np.abs(np.diff(r)).max() < 0.25 * (hi - lo), (kind, 'the jump is spread over frames')
    assert np.allclose(r / e['step'], np.round(r / e['step'])), (kind, 'steps of the stated size')
    assert abs(r[251] - lo) <= e['dead'] and abs(r[-1] - hi) <= e['dead'], (kind, 'rests at the wish', r[251], r[-1])

# ---- the range of stops
r = cl.respond([0.0] * 5 + [10.0] * 200 + [-10.0] * 200, FPS, **ex)
assert 2.9 < r.max() <= 3.0 and -3.0 <= r.min() < -2.9 and r[204] > 2.9 and r[-1] < -2.9, 'a wish beyond the range is followed to its end and no further'
assert cl.respond([9.0, 9.0], FPS, **ex)[0] == 3.0, 'a shot that starts beyond the range starts at its end'
assert cl.respond([0.0, 0.0], FPS, start=7.0, **ex)[0] == 3.0

# ---- flicker: under the dead band nothing moves; a strong fast flicker is smoothed and never hunted frame by frame
t = np.arange(240) / FPS
still = cl.respond(0.06 * np.sin(2 * np.pi * 3 * t), FPS, **ex)
assert np.ptp(still) == 0.0, 'the camera hunts after a change under its dead band'
flick = np.where(np.arange(240) % 2 == 0, 0.5, -0.5)              # 12 Hz, one stop peak to peak
r = cl.respond(flick, FPS, **ex)
assert np.ptp(r[48:]) < 0.25 * np.ptp(flick), ('a fast flicker comes through', np.ptp(r[48:]))
assert -0.5 < r[48:].mean() < 0.1, 'it rests nearer the bright side of a flicker: brightening is answered faster'
slow = cl.respond(1.0 * np.sin(2 * np.pi * 0.2 * t), FPS, **ex)            # a change over seconds is followed
assert np.ptp(slow[48:]) > 1.2, np.ptp(slow[48:])

# ---- the times of the values are used, not their count
gaps = cl.respond([2.0, 0.0, 0.0, 0.0], FPS, times=[0.0, 0.35, 0.7, 1.05], **ex)
assert gaps[1] == 2.0 and abs(gaps[2] - 2.0 * math.exp(-1)) < 1e-9, gaps

# ---- the shot's own frames come out the same with and without extra frames around it; the extra frames join on
wanted = {f: (2.0 if f < 20 else -1.0) for f in range(-5, 61)}
e = dict(cl.KINDS['action']['exposure'])
own = cl.follow(range(1, 49), [wanted[f] for f in range(1, 49)], e, FPS, anchor=1)
more = cl.follow(range(-5, 61), [wanted[f] for f in range(-5, 61)], e, FPS, anchor=1)
assert all(own[f] == more[f] for f in range(1, 49)), 'extra frames changed the exposure of the shot'
assert own[1] == 2.0 and abs(more[0] - more[1]) <= 0.05 and abs(more[49] - more[48]) <= 0.05
part = cl.follow(range(1, 49, 4), [wanted[f] for f in range(1, 49, 4)], dict(e, step=0), FPS, anchor=1)      # every fourth frame
full = cl.follow(range(1, 49), [wanted[f] for f in range(1, 49)], dict(e, step=0), FPS, anchor=1)
assert max(abs(part[f] - full[f]) for f in part) < 0.6 and abs(part[45] - full[45]) < 0.05, 'frames with gaps are followed by their times'
assert cl.follow([1, 2, 3], [0.0, 0.0, 0.0], e, FPS, anchor=1, start=2.0)[1] == 2.0

# ---- the meter
flat = np.full((36, 64), 0.18, np.float32)
assert abs(cl.settle(flat)) < 1e-6 and abs(cl.settle(flat * 2) + 1) < 1e-6 and abs(cl.settle(flat / 4) - 2) < 1e-6
assert abs(cl.settle(flat, bias=0.5) - 0.5) < 1e-6 and abs(cl.settle(flat, target=0.36) - 1) < 1e-6
assert cl.settle(np.zeros((36, 64))) == 16.0, 'a black picture asks for everything; the range of the response bounds it'
room = np.full((36, 64), 0.02, np.float32)
room[8:20, 24:40] = 60.0                                          # a window that is white anyway
plain = math.log2(0.18 / float((cl.weights(36, 64, 'average') / (36 * 64) * room).sum()))
assert cl.settle(room, 'average') > plain + 2, 'the meter darkens the room for a window that clips anyway'
low = np.full((40, 64), 0.05, np.float32)
low[:16] = 4.0                                                    # a bright sky over dark ground
assert cl.settle(low, 'lower') > cl.settle(low, 'average') + 0.5, 'the lower meter looks at the ground'
spot = np.full((40, 64), 0.05, np.float32)
spot[14:26, 22:42] = 0.8
assert cl.settle(spot, 'centre') < cl.settle(spot, 'average') - 0.3, 'the centre counts most'
assert cl.settle(spot, [0.0, 0.0, 0.2, 0.2]) > cl.settle(spot, [0.4, 0.4, 0.6, 0.6]) + 2, 'a box meters its own part'
# the guard for the highlights: a bright outside that fills much of a dark frame is held just under white; a small
# window many stops over is given up after `guard` stops; a picture without much light over white is metered as before
hall = np.full((36, 64), 0.004, np.float32)
hall[4:22, 8:56] = 0.1                                           # the outside: three eighths of the frame,
hall[4:8, 8:56] = 0.6                                            # the sky over it
free, held = cl.settle(hall, 'average'), cl.settle(hall, 'average', burn=0.04)
assert free > 1.0 and abs(held - math.log2(1 / 0.6)) < 1e-6 and free - held < 1.5, (free, held)
assert abs(cl.settle(room, 'average', burn=0.04) - (cl.settle(room, 'average') - 1.5)) < 1e-9, 'a window 60 times over white costs the room the guard\'s stops, no more'
assert abs(cl.settle(room, 'average', burn=0.04, guard=0.5) - (cl.settle(room, 'average') - 0.5)) < 1e-9
assert cl.settle(room, 'average', burn=0.2) == cl.settle(room, 'average'), 'a window smaller than the share that may burn changes nothing'
assert cl.settle(flat, burn=0.04) == cl.settle(flat) and cl.settle(np.zeros((36, 64)), burn=0.04) == 16.0
assert all('burn' in k['exposure'] and 'guard' in k['exposure'] and 'lift' in k['process'] for k in cl.KINDS.values())
for bad in ('spot', 3):
    try:
        cl.weights(4, 4, bad)
        raise SystemExit('an unknown meter was taken')
    except ValueError:
        pass
rgb = np.zeros((4, 4, 3), np.float32)
rgb[..., 1] = 1.0
assert abs(float(cl.small(rgb).mean()) - 0.7152) < 1e-5 and cl.small(np.ones((90, 160, 3), np.float32)).shape == (30, 53)

# ---- the shutter follows the light, inside the kind's limits; what the time cannot give is gain
for kind, k in cl.KINDS.items():
    short, long_ = k['shutter_s']
    for light in cl.LIGHT:
        s = cl.shutter_rule(kind, light, FPS)
        assert short - 1e-12 <= s['time_s'] <= long_ + 1e-12 and long_ <= 1 / 50.0 + 1e-12, (kind, light, s)
        assert abs(s['shutter'] - s['time_s'] * FPS) < 1e-4 and s['gain'] >= 1.0
        assert abs(s['time_s'] * s['gain'] - max(s['need_s'], s['time_s'])) < 1e-3 * max(s['need_s'], s['time_s']), 'time and gain together give the exposure'
    if kind != 'broadcast':                                       # an operator's camera stays near 1/100 s
        for light in ('sun', 'day', 'cloud', 'overcast'):
            assert 1 / 2000.0 - 1e-12 <= cl.shutter_rule(kind, light, FPS)['time_s'] <= 1 / 120.0, (kind, light)
    assert cl.shutter_rule(kind, 'night', FPS)['time_s'] == long_ and cl.shutter_rule(kind, 'night', FPS)['limit'] == 'long'
    assert cl.shutter_rule(kind, 'night', FPS)['gain'] > cl.shutter_rule(kind, 'interior', FPS)['gain'] >= cl.shutter_rule(kind, 'day', FPS)['gain'] == 1.0
a = cl.shutter_rule('action', 'overcast', FPS)
assert abs(a['time_s'] - 2.5 ** 2 / 2 ** 12) < 1e-9 and a['limit'] is None and a['gain'] == 1.0
assert cl.shutter_rule('action', 'sun', FPS)['limit'] == 'short' and cl.shutter_rule('action', 'sun', FPS)['time_s'] == 1 / 2000.0
assert abs(cl.shutter_rule('action', 'sun', FPS, nd=3)['time_s'] - a['time_s']) < 1e-9, 'three stops of filter in the sun are an overcast day'
assert abs(cl.shutter_rule('action', 7.0, FPS)['gain'] - (2.5 ** 2 / 2 ** 7) * 50) < 0.01
assert cl.shutter_rule('action', 'interior', 60.0)['time_s'] == 1 / 60.0, 'never longer than the frame'

# ---- the lens: the fitted polynomial is the projection asked for, to the corner
W, H = 36.0, 20.25
for kind, k in cl.KINDS.items():
    if k['correct'] >= 0.999:
        continue
    fit = cl.lens_fit(k['lens_mm'], k['bend'], k['correct'], W, H)
    corner = math.hypot(W, H) / 2
    assert fit['fit_error_deg'] < 0.05, (kind, fit['fit_error_deg'])
    th = np.linspace(0.0, math.radians(fit['dfov_deg']) / 2, 200)
    assert np.abs(cl.poly_radius(th, fit['k'], corner) - cl.radius(th, k['lens_mm'], k['bend'], k['correct'])).max() < 0.03, kind
    assert abs(cl.lens_for(fit['hfov_deg'], k['bend'], k['correct']) - k['lens_mm']) < 0.02 * k['lens_mm'], kind
    assert fit['hfov_deg'] > 100 and fit['vfov_deg'] < fit['hfov_deg'] < fit['dfov_deg'] and fit['fov'] >= math.radians(fit['dfov_deg'])
    assert fit['k'][0] == 0.0 and fit['k'][1] < 0, 'Cycles wants the angle as minus the polynomial'
    straight = 2 * math.degrees(math.atan(W / 2 / k['lens_mm']))
    assert fit['hfov_deg'] > straight + 8, (kind, 'a bent lens shows more than a straight one of the same focal length')
plain = cl.lens_fit(16.0, 'equidistant', 0.0, W, H)
assert abs(plain['k'][1] + 1 / 16.0) < 1e-4 and abs(plain['hfov_deg'] - math.degrees(W / 16.0)) < 0.05
assert abs(cl.radius(0.5, 10.0, 'equisolid') - 20 * math.sin(0.25)) < 1e-12 and abs(cl.radius(0.5, 10.0, 'stereographic') - 20 * math.tan(0.25)) < 1e-12
assert abs(cl.radius(0.5, 10.0, 'equidistant', 1.0) - 10 * math.tan(0.5)) < 1e-12
try:
    cl.lens_fit(4.0, 'equisolid', 0.0, W, H)
    raise SystemExit('a lens that does not fill the frame was fitted')
except ValueError:
    pass

# ---- the kinds are complete, and what is given takes the place of what a kind has
names = None
for kind in cl.KINDS:
    p = cl.preset(kind)
    assert p['kind'] == kind and p['bend'] in cl.BENDS and 0 <= p['correct'] <= 1
    names = names or (set(p), set(p['exposure']), set(p['process']))
    assert names == (set(p), set(p['exposure']), set(p['process'])), (kind, 'the kinds do not have the same values')
p = cl.preset('dash', lens_mm=20, exposure=dict(tau_dark=1.0), process=dict(noise=0.5))
assert p['lens_mm'] == 20 and p['exposure']['tau_dark'] == 1.0 and p['exposure']['tau_bright'] == cl.KINDS['dash']['exposure']['tau_bright']
assert p['process']['noise'] == 0.5 and cl.KINDS['dash']['process']['noise'] != 0.5 and cl.KINDS['dash']['lens_mm'] == 17.0, 'a preset was changed in place'
off = cl.preset('action', process=False)['process']
assert off['contrast'] == 1 and off['saturation'] == 1 and all(v == 0 for k, v in off.items() if k not in ('contrast', 'saturation', 'grain_px'))
for bad in (dict(kind='film'), dict(kind='action', exposure=dict(speed=1)), dict(kind='action', process=dict(glow=1)), dict(kind='action', zoom=2),
            dict(kind='action', bend='straight')):
    try:
        cl.preset(**bad)
        raise SystemExit('a wrong value was taken: %r' % bad)
    except ValueError:
        pass

# ---- which camera a shot is finished as after the farm
rec = dict(kind='dash', fps=24.0, exposure=dict(cl.KINDS['dash']['exposure'], tau_dark=1.1), process=dict(cl.KINDS['dash']['process']), shutter=dict(gain=2.5))
assert cl.after(None, None) is None and cl.after('shot', None) is None and cl.after('off', rec) is None and cl.after(False, rec) is None
own = cl.after(None, rec)
assert own['kind'] == 'dash' and own['by'] == 'shot' and own['exposure']['tau_dark'] == 1.1 and own['gain'] == 2.5 and own['fps'] == 24.0
named = cl.after('action', rec)
assert named['kind'] == 'action' and named['by'] == 'look' and named['exposure'] == cl.KINDS['action']['exposure'] and named['gain'] == 1.0
mixed = cl.after(dict(exposure=dict(stops=[-1, 1]), gain=4), rec)
assert mixed['kind'] == 'dash' and mixed['by'] == 'shot' and mixed['exposure']['stops'] == [-1, 1] and mixed['exposure']['tau_dark'] == 1.1 and mixed['gain'] == 4.0
assert cl.after(dict(exposure=dict(stops=[-1, 1])), None) is None, 'an object without a kind is the shot\'s own camera, and this shot has none'
try:
    cl.after(7, rec)
    raise SystemExit('a number was taken as a camera')
except ValueError:
    pass
print('cam_response: ok')
