# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/motionview.py on made-up bursts: a tremble of a few pixels in part of the picture is measured to a fraction
of a pixel beside a steady pan, the part that only pans is measured as steady, a version without the tremble as
steady everywhere, a flat picture as not measurable; the view is written, and the same fixed scales hold for every
version (the pictures of two versions can be laid side by side)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403

import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import motionview as mv  # noqa: E402

mv.FFMPEG = ff
H, W, N = 216, 384, 9
rng = np.random.default_rng(7)
raw = rng.standard_normal((H, W))
fy, fx = np.fft.fftfreq(H)[:, None], np.fft.fftfreq(W)[None, :]
base = np.fft.ifft2(np.fft.fft2(raw) * np.exp(-(fx * fx + fy * fy) / (2 * 0.06 ** 2))).real          # a soft texture
base = (base - base.min()) / (base.max() - base.min())


def moved(dx, dy):
    return np.fft.ifft2(np.fft.fft2(base) * np.exp(-2j * np.pi * (fx * dx + fy * dy))).real.astype(np.float32)


PAN = 1.5                                            # pixels a frame, everywhere
POS = np.array([0, 1.1, -0.9, 1.0, -1.2, 0.8, -1.0, 1.2, -0.7])        # where the lower part stands beside the pan, frame by frame
STEP = np.diff(POS)                                  # what it jumps from one frame to the next: about 2 px
steady = [moved(PAN * k, 0.0) for k in range(N)]
tremble = []
for k in range(N):
    f = steady[k].copy()
    f[H // 3:] = moved(PAN * k + POS[k], 0.4 * POS[k])[H // 3:]
    tremble.append(f)

SCALE = 4.0                                          # the burst is a quarter of the frame's width
m0, m1 = mv.measure(steady, scale=SCALE, fps=24.0), mv.measure(tremble, scale=SCALE, fps=24.0)
assert m0['measured'] == 12 and m1['measured'] == 12, (m0['measured'], m1['measured'])
assert m0['most']['rms'] < 0.25 * SCALE and abs(m0['most']['travel'] - PAN * SCALE) < 0.1 * SCALE, m0['most']
want = float(np.sqrt(np.mean((STEP - np.polyval(np.polyfit(np.arange(N - 1), STEP, mv.TREND), np.arange(N - 1))) ** 2)) * np.hypot(1, 0.4) * SCALE)
low = [r for r in m1['regions'] if r['region'][0] in 'bc']
top = [r for r in m1['regions'] if r['region'][0] == 'a']
assert all(abs(r['rms'] - want) < 0.15 * want for r in low if r['region'][0] == 'c'), ([r['rms'] for r in low], want)
assert all(r['rms'] < 0.25 * SCALE for r in top), [r['rms'] for r in top]
assert m1['most']['region'][0] in 'bc' and m1['least']['region'][0] == 'a' and m1['most']['rms'] > 5 * m0['most']['rms'], (m1['most'], m1['least'], m0['most'])
assert m1['most']['reversals_per_s'] >= 18 and m0['most']['reversals_per_s'] <= m1['most']['reversals_per_s'], (m1['most'], m0['most'])
assert m1['change'] > m0['change'] > 0

# a picture that speeds up evenly (0 to 2.8 pixels a frame within the burst) is travel, not tremble
speeding = [moved(0.2 * k * k, 0.0) for k in range(N)]
ma = mv.measure(speeding, scale=SCALE, fps=24.0)
assert ma['measured'] == 12 and ma['most']['rms'] < 0.25 * SCALE and ma['most']['rms'] < m1['most']['rms'] / 5, ma['most']

# A region whose content cannot be followed gives no number. Here the left half of the lowest row shows another
# picture in every frame (as a blurred, rushing ground does): its shifts do not add up, and it is left out, so
# that it cannot stand as "the region that jumps most" over a tremble that is really there.
rush = [f.copy() for f in tremble]
for k in range(N):
    rush[k][2 * H // 3:, :W // 2] = moved(37.0 * k * k + 11.0 * k, 23.0 * k)[2 * H // 3:, :W // 2]
mr = mv.measure(rush, scale=SCALE, fps=24.0)
lost = {r['region']: r for r in mr['regions'] if not r['measured']}
assert set(lost) == {'c1', 'c2'} and all(r['why'] == 'no consistent shift' for r in lost.values()), lost
assert mr['measured'] == 10 and mr['of'] == 12 and abs(mr['most']['rms'] - m1['most']['rms']) < 0.05 * m1['most']['rms'], (mr['most'], m1['most'])
assert m1['above_seen'] == 8 and m0['above_seen'] == 0 and m1['seen_px'] == W * SCALE / 1000 and m1['middle']['rms'] > 5 * m0['most']['rms'], (m1['above_seen'], m1['middle'])

flat = [np.full((H, W), 0.5, np.float32) for _ in range(N)]
mf = mv.measure(flat, scale=SCALE)
assert mf['measured'] == 0 and 'most' not in mf and {r['why'] for r in mf['regions']} == {'no texture'}, mf
try:
    mv.measure(steady[:3])
except ValueError:
    pass
else:
    raise AssertionError('a burst of three frames was measured')

# ---- the files: frames in, the view and the numbers out
d = root / 'burst'
d.mkdir()
paths = []
for k, f in enumerate(tremble):
    p = d / ('burst_f%03d.png' % (40 + k))
    mv.write(p, np.repeat((np.clip(f, 0, 1) * 255).astype(np.uint8)[:, :, None], 3, axis=2))
    paths.append(p)
m = mv.make(paths, d / 'motion.png', d / 'motion.json', full_width=W * SCALE, fps=24.0, first=40)
got = json.loads((d / 'motion.json').read_text())
assert got['shot_frames'] == [40, 48] and got['pairs'] == 8 and got['gain'] == mv.GAIN and got['span_px'] == mv.SPAN_PX, got
assert abs(got['most']['rms'] - m1['most']['rms']) < 0.3 * SCALE, (got['most'], m1['most'])        # 8 bit files, nearly the same numbers
view = mv.read(d / 'motion.png')
assert view.shape[1] >= W and view.shape[0] > view.shape[1] // 2, view.shape
ps = mv.picture(steady, m0)
pt = mv.picture(tremble, m1)
assert ps.shape == pt.shape, 'the views of two versions differ in size'
assert float(pt[: 2 * H // 2].mean()) > float(ps[: 2 * H // 2].mean()), 'the difference pictures of the trembling version are not brighter'
print('motion_view ok', m1['most'], m0['most'])
