# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The movement of a shot over all its frames (kit/motionview.py whole(), say(); kit/track.py makes the paths).

A burst of nine frames cannot tell a vibration of one fixed frequency from the irregular tremble of air; six such
vibrations were kept by judges who saw nine frames. On made-up paths of a 4 x 3 grid of scene points:
  a sine, a sum of two sines, three sines on one axis      regular ("as a machine makes"), at every length of shot
  noise that never repeats, in gusts or even               never regular; irregular from 84 frames on
  a steady travel alone                                    none: nothing moves beyond it
  slow wandering without a shiver                          slow: a movement, of a clear size or slight, not "none"
  slow wandering with a small irregular shiver on it       irregular, and the sentence names the slow part under it
  the whole picture sliding                                "the whole picture moves as one"
The sentence, the numbers kept in the record (without the series of the chart), the third band of the view, what
the judges of the motion view are told with and without a whole-shot measurement, and the author's command."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403

import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import motionview as mv  # noqa: E402

mv.FFMPEG = ff
FPS, W, H = 24.0, 3840, 2160


def trk(fn, n):
    """The track of a shot of n frames: the lowest row of regions is near, the top row far away; every point also
    travels steadily. fn(t, group, k) -> (sideways, up and down) in pixels, added to the path of a region."""
    t, cells, k = np.arange(n) / FPS, [], 0
    for i in range(3):
        for j in range(4):
            group = 'near' if i == 2 else 'far' if i == 0 else 'mid'
            d = 5.0 + j if i == 2 else 1e5 if i == 0 else 300.0 + j
            x0, y0 = (j + .5) * W / 4, (i + .5) * H / 3
            ex, ey = fn(t, group, k)
            cells.append(dict(cell='abc'[i] + str(j + 1), thing='x', distance=d, path=[[x0 + 48.0 * tt + a, y0 + b] for tt, a, b in zip(t, ex, ey)]))
            k += 1
    return dict(frames=n, first=1, size=[W, H], fps=FPS, cells=cells)


def noise(t, seed, gust=True, amp=4.0):
    """Noise between 1.5 and 11 times a second that never repeats; with gust, its strength comes and goes."""
    rng, n = np.random.default_rng(seed), len(t)
    f = np.fft.rfftfreq(n * 4, 1 / FPS)
    s = np.fft.rfft(rng.standard_normal(n * 4))
    s[(f < 1.5) | (f > 11.0)] = 0
    y = np.fft.irfft(s, n * 4)[n:2 * n]
    y /= y.std() + 1e-9
    if gust:
        sg = np.fft.rfft(rng.standard_normal(n * 4))
        sg[f > 0.7] = 0
        e = np.fft.irfft(sg, n * 4)[n:2 * n]
        e = (e - e.min()) / (e.max() - e.min() + 1e-9)
        y = y * (0.15 + 1.6 * e ** 2)
    return amp * y


near = lambda g: 1.0 if g == 'near' else 0.0
sine = lambda t, g, k: (0.5 * np.sin(2 * np.pi * 4.69 * t) * near(g), 5 * np.sin(2 * np.pi * 4.69 * t) * near(g))
two = lambda t, g, k: (2 * np.sin(2 * np.pi * 5.0 * t + 1) * near(g), (3 * np.sin(2 * np.pi * 2.7 * t) + 2.5 * np.sin(2 * np.pi * 5.0 * t + 1)) * near(g))
three = lambda t, g, k: (0 * t, (3 * np.sin(2 * np.pi * 2.7 * t) + 2.5 * np.sin(2 * np.pi * 5.3 * t + 1) + 2 * np.sin(2 * np.pi * 8.1 * t + 2)) * near(g))
still = lambda t, g, k: (0 * t, 20 * t + 3 * t * t)                       # a steady travel that speeds up evenly
drift = lambda t, g, k: (12 * np.sin(2 * np.pi * 0.45 * t + 0.5) * near(g), 20 * t)      # the near part wanders slowly, nothing shivers
slight = lambda t, g, k: (1.5 * np.sin(2 * np.pi * 0.45 * t + 0.5) * near(g), 0 * t)


def slow_noise(t, seed, amp):
    """Noise slower than 0.8 times a second."""
    rng, n = np.random.default_rng(seed), len(t)
    f = np.fft.rfftfreq(n * 4, 1 / FPS)
    s = np.fft.rfft(rng.standard_normal(n * 4))
    s[(f < 0.15) | (f > 0.8)] = 0
    y = np.fft.irfft(s, n * 4)[n:2 * n]
    return amp * y / (y.std() + 1e-9)


air = lambda t, g, k: ((slow_noise(t, 71, 6.0) + noise(t, 72, True, 1.2)) * near(g), (slow_noise(t, 73, 4.0) + noise(t, 74, True, 1.0)) * near(g))
slide = lambda t, g, k: (3 * np.sin(2 * np.pi * 6 * t), 0 * t)

kinds = {}
for n in (56, 84, 126, 209):
    for name, fn in (('sine', sine), ('two sines', two), ('three sines', three), ('slide', slide)):
        w = mv.whole(trk(fn, n))
        assert w['kind'] == 'regular' and 'as a machine makes' in w['line'], (name, n, w['near'], w['line'])
    w = mv.whole(trk(still, n))
    assert w['kind'] == 'none' and w['fast'] == 'none' and w['slow_pp'] < 1.0 and 'nothing moves beyond a steady travel' in w['line'], (n, w['line'])
    for seed in range(1, 9):
        for gust in (True, False):
            w = mv.whole(trk(lambda t, g, k: (noise(t, 10 * seed + 1, gust) * near(g), noise(t, 10 * seed + 2, gust) * near(g)), n))
            assert w['kind'] != 'regular' and 'machine' not in w['line'], (n, seed, gust, w['near'], w['line'])
            kinds.setdefault(n, []).append(w['kind'])
assert all(k == 'irregular' for n in (84, 126, 209) for k in kinds[n]), kinds
assert sum(k == 'irregular' for k in kinds[56]) >= 12, kinds[56]

w = mv.whole(trk(sine, 56), burst=[24, 32])
x = w['near']
assert x['one'] > 0.9 and abs(x['hz'] - 4.69) < 0.3 and x['even'] < 0.1 and x['repeat'] > 0.8 and x['lag'] == 5 and x['along'] > 0.95, x
assert 3.2 < x['rms'] < 3.8 and w['far']['rms'] < 0.05 and w['seen_px'] == 3.84 and w['burst'] == [24, 32] and w['frames'] == 56, w
assert ('over the whole shot (56 frames) the near part of the scene moves 3.5 px rms' in w['line'] and 'is one frequency (4.7 times a second) at an even '
        'strength, and it repeats every 5 frames: a regular vibration, as a machine makes' in w['line'] and 'the far part stays still' in w['line']), w['line']
assert 'a few steady rhythms' in mv.whole(trk(three, 126))['line']
g = mv.whole(trk(lambda t, g, k: (noise(t, 11) * near(g), noise(t, 12) * near(g)), 126))
assert 'it is irregular: no frequency carries more than' in g['line'] and 'its strength comes and goes' in g['line'], g['line']
d = mv.whole(trk(drift, 126))
assert d['kind'] == 'slow' and d['fast'] == 'none' and d['near']['slow_pp'] > 15 and d['far']['slow_pp'] < 1 and d['between']['slow_pp'] > 15, d
assert ('a slow movement of a clear size, which a viewer sees as movement although nothing shivers' in d['line']
        and 'the near part of the scene wanders slowly by %.1f px peak to peak beyond a steady travel' % d['near']['slow_pp'] in d['line']), d['line']
d = mv.whole(trk(slight, 126))
assert d['kind'] == 'slow' and 'a slight slow movement, which a viewer sees as movement' in d['line'], d['line']
d = mv.whole(trk(air, 209))                          # as footage from the air: most of its size slow, a small shiver in gusts
assert d['kind'] == 'irregular' and d['near']['slow_pp'] > 10 and d['near']['rms'] < 3 and 'it is irregular' in d['line'], (d['near'], d['line'])
assert '; under it the near part of the scene wanders slowly by %.1f px peak to peak' % d['near']['slow_pp'] in d['line'], d['line']
w_sine_line = mv.whole(trk(sine, 126))['line']
assert 'there is no slow movement under it' in w_sine_line, w_sine_line
s = mv.whole(trk(slide, 126))
assert 'the picture moves' in s['line'] and 'the whole picture moves as one: near and far shift alike' in s['line'], s['line']
both = mv.whole(trk(lambda t, g, k: (noise(t, 21 + k) * 1.0, noise(t, 41 + k) * 1.0), 126))        # every region its own movement
assert 'near and far move against each other' in both['line'], both['line']
# too little to follow
assert mv.whole(trk(sine, 9)) is None and mv.whole(dict(size=[W, H], fps=FPS, cells=[])) is None
t = trk(sine, 56)
for c in t['cells'][:11]:
    c['path'][3] = None                              # behind the camera for a frame: the region is left out
assert mv.whole(t) is None
t = trk(sine, 56)
t['cells'][0]['path'][3] = None
assert mv.whole(t)['kind'] == 'regular'

# the view: a third band below the chart of the burst, and the numbers in the file
rng = np.random.default_rng(3)
field = np.kron(rng.random((40, 70)).astype(np.float32), np.ones((4, 4), np.float32))
paths = []
for k in range(9):
    p = root / ('f%d.png' % k)
    mv.write(p, np.repeat((np.roll(field, k, axis=1)[:144, :256] * 255).astype(np.uint8)[:, :, None], 3, axis=2))
    paths.append(p)
plain = mv.make(paths, root / 'plain.png', root / 'plain.json', W, fps=FPS, first=24)
full = mv.make(paths, root / 'full.png', root / 'full.json', W, fps=FPS, first=24, track=trk(sine, 56))
assert 'whole' not in plain and full['whole']['kind'] == 'regular' and full['whole']['burst'] == [24, 32], full.get('whole')
assert json.loads((root / 'full.json').read_text())['whole']['line'] == full['whole']['line']
a, b = mv.read(root / 'plain.png'), mv.read(root / 'full.png')
assert b.shape[1] == a.shape[1] and b.shape[0] >= a.shape[0] + 200, (a.shape, b.shape)
band = mv.whole_band(full['whole'], 800)
assert band.shape == (200, 800, 3) and (band == (255, 150, 40)).all(axis=2).sum() > 50 and (band == (70, 150, 255)).all(axis=2).sum() > 400, 'the near part is drawn'
assert (band == (44, 44, 52)).all(axis=2).sum() > 2000, 'the frames of the burst are marked'
bad = mv.make(paths, root / 'bad.png', root / 'bad.json', W, fps=FPS, first=24, track=dict(cells='x'))
assert 'whole' not in bad and mv.read(root / 'bad.png').shape == a.shape, 'a track that cannot be read leaves the burst as it is'

# the record and the judges
import revise  # noqa: E402
n = revise.motion_numbers(full)
assert 'trace' not in n['whole'] and 'trace_slow' not in n['whole'] and n['whole']['kind'] == 'regular' and n['whole']['near']['one'] > 0.9, n['whole']
assert revise.motion_numbers(dict(plain, whole_error='boom'))['whole'] == dict(error='boom') and 'whole' not in revise.motion_numbers(plain)
old = revise.motion_text(56, plain, plain, W, H)
new = revise.motion_text(56, plain, full, W, H)
assert 'whole shot' not in old and new.startswith(old.split(' For `asked`, judge')[0]) and new.endswith(old.split(' For `asked`, judge')[1]), 'without a track the question is the old one'
assert 'LEFT, not measured over the whole shot. RIGHT, over the whole shot (56 frames) the near part of the scene moves 3.5 px rms' in new, new
assert 'a regular vibration, as a machine makes' in new and 'for `fits` it is a harm' in new and 'The lowest band of each picture' in new
assert revise.whole_line(full) == full['whole']['line'] and revise.whole_line(plain) == 'not measured over the whole shot'
assert 'A movement is seen in two ways: as a fast shiver' in new and 'do not make it "none"' in new and 'lie apart' not in new
wander = mv.make(paths, root / 'wander.png', root / 'wander.json', W, fps=FPS, first=24, track=trk(drift, 56))
two_ = revise.motion_text(56, full, wander, W, H)
near_, far_ = revise.slow_apart(full, wander)
assert near_ > 8 and far_ < 0.5 and 'how far their slow parts lie apart: %.1f px peak to peak in the near part and %.1f px in the far part.' % (near_, far_) in two_, two_[-1500:]
assert revise.slow_apart(full, plain) is None and revise.slow_apart(full, mv.make(paths, root / 'w2.png', root / 'w2.json', W, fps=FPS, track=trk(drift, 84))) is None

# the author's command
(root / 'track.json').write_text(json.dumps(trk(sine, 56)))
p = subprocess.run([sys.executable, '-B', str(tree / 'kit' / 'motionview.py'), '--track', str(root / 'track.json')], capture_output=True, text=True)
assert p.returncode == 0 and '"kind": "regular"' in p.stdout and 'the far part stays still (0.0 px rms)' in p.stdout.strip().split('\n')[-1], p.stdout[-600:] + p.stderr[-600:]
role = (tree / 'roles' / 'REVISE.md').read_text()
assert '~/kit/track.py -- @SID@' in role and 'a regular vibration as a machine makes' in role and 'Hz' not in role.split('<!--RMOVES-->')[1].split('<!--/RMOVES-->')[0]
assert 'A small fast part with a clear slow part is a movement' in role and 'do not make the jumps from frame to frame large' in role
print('motion_trace ok: a sine %.2f in one frequency, gusts %.2f; %s' % (x['one'], g['near']['one'], kinds[56]))
print('PASS')
