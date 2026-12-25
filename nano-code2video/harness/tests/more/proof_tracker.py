# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The picture against the data on made-up frames: a texture moved by known amounts (kit/proofs.py shift, measure,
compare, picture).

    python proof_tracker.py TREE        exit 0 = pass        (numpy, and ffmpeg to read the pictures back)

  shift()     two pictures of one texture moved by a known amount between pixels: found within 0.05 px
  measure()   files on disk, several regions, in parallel
  compare()   a known lag and a known scale are found
  picture()   frames moved exactly as a channel predicts (a 4 Hz wobble of 2 px on a slow travel): every region
              follows the data, lag 0, scale 1; the same frames against a prediction for a frame four times as
              wide: scale 1 again
              frames moved by the data and, more strongly, by something the data does not give: no region
              follows the data, every region is "moved by something else"
              frames that move in a way neither path describes: "does not follow"
              a tremble on top of the data, the data's motion 1.2 times as large, the picture one frame off, a
              shake across the predicted motion: none of them "goes with the data", the first three are "not as
              expected" by name
              every 24th frame only: nothing is measured and the result says why
              a region where nothing is predicted to move and nothing moves: "nothing to compare"
The texture is noise through a soft filter; nothing here is about any film."""
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import proofs  # noqa: E402
import telemetry  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
W, H, N = 480, 270, 61
rng = np.random.default_rng(4)


def texture(seed):
    """A picture that repeats at its edges (so that it can be moved by any amount without a seam): soft blobs and
    finer grain, 0..1."""
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.normal(size=(H, W)))
    ky, kx = np.fft.fftfreq(H)[:, None], np.fft.rfftfreq(W)[None, :]
    k = np.hypot(kx, ky)
    a = np.fft.irfft2(f * (np.exp(-(k / 0.03) ** 2) + 0.25 * np.exp(-(k / 0.12) ** 2)), s=(H, W))
    return (a - a.min()) / (a.max() - a.min())


def moved(a, dx, dy):
    """The picture with its content moved dx to the right and dy down, exactly (a phase ramp)."""
    ky, kx = np.fft.fftfreq(H)[:, None], np.fft.rfftfreq(W)[None, :]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2j * np.pi * (kx * dx + ky * dy)), s=(H, W))


T = texture(1)
for dx, dy in ((3.3, -1.7), (0.25, 0.4), (-12.5, 7.75), (0.0, 0.0), (40.2, -30.6)):
    gx, gy, peak = proofs.shift(T, moved(T, dx, dy))
    assert abs(gx - dx) < 0.05 and abs(gy - dy) < 0.05 and peak > 0.99, (dx, dy, gx, gy, peak)
gx, gy, peak = proofs.shift(T, texture(2))
assert peak < 0.3, peak                                    # another picture: not alike wherever it is put
print('shift: five known moves found within 0.05 px; an unrelated picture is alike by %.2f at best' % peak)


def write(folder, path_px, tex=T, every=1):
    """The frames 1..N of a take in which the texture sits at path_px[f - 1] (x, y): {frame: file}."""
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for f in range(1, N + 1, every):
        img = np.clip(np.rint(255 * moved(tex, *path_px[f - 1])), 0, 255).astype(np.uint8)
        p = folder / ('%04d.png' % f)
        telemetry.write_png(str(p), np.repeat(img[:, :, None], 3, axis=2), level=1)
        out[f] = str(p)
    return out


t = np.arange(N) / 24.0
data = np.stack([2.0 * np.sin(2 * np.pi * 4.0 * t) + 6.0 * t, 1.2 * np.sin(2 * np.pi * 2.5 * t + 1.0)], axis=1)       # what the channel puts on the screen
shake = rng.normal(0, 2.5, (N, 2))                         # what it does not: a jolt at every frame
BOXES = [[0.0, 0.0, 0.5, 0.5], [0.5, 0.0, 1.0, 0.5], [0.0, 0.5, 0.5, 1.0], [0.5, 0.5, 1.0, 1.0], [0.25, 0.25, 0.75, 0.75]]


def track(data_path, file_path, size=(W, H), boxes=BOXES):
    centre = lambda b, p: [[(b[0] + b[2]) / 2 * size[0] + x * size[0] / W, (b[1] + b[3]) / 2 * size[1] + y * size[1] / H] for x, y in p]
    return dict(shot='S1', frames=list(range(1, N + 1)), size=list(size), fps=24.0, channels=dict(applied=['cam']),
                regions=[dict(box=b, what='grid', things={'wall': 25}, data=centre(b, data_path), file=centre(b, file_path)) for b in boxes])


# measure(): files, regions, more than one process
honest = write(root / 'honest', data)
moves, size = proofs.measure([honest[f] for f in range(1, N + 1)], BOXES, width=960, jobs=3)
assert size == (W, H) and moves.shape == (N - 1, len(BOXES), 3)
want = np.diff(data, axis=0)
err = moves[:, :, :2] - want[:, None, :]
assert np.abs(err).max() < 0.25 and np.sqrt((err ** 2).mean()) < 0.06, (np.abs(err).max(), np.sqrt((err ** 2).mean()))
print('measure: %d pairs in %d regions; error %.3f px rms, %.3f px at most' % (N - 1, len(BOXES), np.sqrt((err ** 2).mean()), np.abs(err).max()))
assert moves[:, :, 2].min() > 0.9, moves[:, :, 2].min()   # the same picture moved: alike once the move is taken out

# compare(): lag and scale
c = proofs.compare(want, want)
assert abs(c['corr'] - 1) < 1e-9 and c['lag'] == 0 and abs(c['scale'] - 1) < 1e-9 and c['rms_left'] < 1e-9
late = np.vstack([np.zeros((2, 2)), want[:-2]])            # the picture does two frames later what the data says
c = proofs.compare(late, want)
assert c['lag'] == 2 and c['corr_at_lag'] > 0.99 and c['corr'] < 0.9, c
c = proofs.compare(0.5 * want, want)
assert abs(c['scale'] - 0.5) < 1e-6 and c['corr'] > 0.999
c = proofs.compare(want, np.zeros_like(want))
assert c['corr'] is None and c['scale'] is None             # a prediction that stands still: nothing to compare

# picture(): the frames do what the data says
res = proofs.picture(honest, track(data, data), jobs=2, keep=False)
assert res['ok'] is True and res['pairs'] == N - 1 and len(res['rows']) == len(BOXES), res['says']
for r in res['rows']:
    assert r['verdict'] == 'goes with the data' and r['corr'] > 0.98 and abs(r['lag_frames']) < 0.15 and abs(r['scale'] - 1) < 0.03, r
print('honest frames: correlation %.4f, lag %.3f frames, scale %.4f (the worst of %d regions)' % (
    min(r['corr'] for r in res['rows']), max(abs(r['lag_frames']) for r in res['rows']), max(res['rows'], key=lambda r: abs(r['scale'] - 1))['scale'], len(BOXES)))
# ... and a prediction counted in a frame four times as wide as the pictures that were read
res4 = proofs.picture(honest, track(data, data, size=(4 * W, 4 * H)), jobs=2, keep=False)
assert res4['ok'] is True and all(abs(r['scale'] - 1) < 0.03 and r['verdict'] == 'goes with the data' for r in res4['rows']), res4['says']

# the frames are moved by the data and by something else, more strongly
both = data + shake
shaken = write(root / 'shaken', both)
res = proofs.picture(shaken, track(data, both), jobs=2, keep=False)
assert res['ok'] is False and all(r['verdict'] == 'moved by something else' and r['corr'] < proofs.FOLLOWS and r['corr_file'] > 0.95 for r in res['rows']), res['says']
assert 'moved by something else' in res['says']
print('shaken frames: correlation with the data %.2f, with the file %.3f: %s' % (res['rows'][0]['corr'], res['rows'][0]['corr_file'], res['rows'][0]['verdict']))
# the frames move as neither path says
other = write(root / 'other', rng.normal(0, 2.0, (N, 2)).cumsum(axis=0))
res = proofs.picture(other, track(data, data), jobs=2, keep=False)
assert res['ok'] is None and all(r['verdict'] == 'does not follow' for r in res['rows']), [r['verdict'] for r in res['rows']]
# the data moves a little, the picture mostly with something else that the file has: still not "follows"
res = proofs.picture(shaken, track(0.2 * data, both), jobs=2, keep=False)
assert res['ok'] is False and all(r['verdict'] == 'moved by something else' for r in res['rows'])
# the data moves nothing here and the file does (a camera that no channel leads): said, and not held against the film
res = proofs.picture(shaken, track(np.zeros((N, 2)), both), jobs=2, keep=False)
assert res['ok'] is None and all(r['verdict'] == 'moved, and not by the data' and r['corr'] is None and r['corr_file'] > 0.95 for r in res['rows']), res['says']
assert 'where the data moves nothing' in res['says'] and 'no evidence' not in res['says'], res['says']
print('the data stands still, the file moves the picture: %s (a report)' % res['rows'][0]['verdict'])

# three pictures that are not the data's and that a correlation with leave for lag and size lets through
tremble = np.random.default_rng(9).normal(0, 0.4, (N, 2))  # a tremble on top of the data, small against it: the file has it, the data has not
res = proofs.picture(write(root / 'tremble', data + tremble), track(data, data + tremble), jobs=2, keep=False)
seen = [(r['verdict'], round(r['corr'], 3), round(r['added'] or 0, 3), round(r['shown'] or 0, 3)) for r in res['rows']]
assert res['ok'] is False and all(r['verdict'] == 'moved by something else' for r in res['rows']), seen
assert all(r['corr'] > 0.8 and r['added'] > 0.3 and 0.6 < r['shown'] < 1.4 for r in res['rows']), seen
print('a tremble on top of the data: correlation with the data still %.2f; the file adds %.2f px a step, the picture shows %.0f %% of it: %s' % (
    res['rows'][0]['corr'], res['rows'][0]['added'], 100 * res['rows'][0]['shown'], res['rows'][0]['verdict']))
res = proofs.picture(write(root / 'bigger', 1.2 * data), track(data, data), jobs=2, keep=False)       # the data's motion, 1.2 times as large
seen = [(r['verdict'], round(r['corr'], 3), round(r['gain'], 3)) for r in res['rows']]
assert res['ok'] is False and all(r['verdict'] == "the data's motion at another size" and abs(r['gain'] - 1.2) < 0.04 and r['corr'] > 0.98 for r in res['rows']), seen
print('the motion 1.2 times as large: correlation %.3f, size %.3f: %s' % (res['rows'][0]['corr'], res['rows'][0]['gain'], res['rows'][0]['verdict']))
early = {f: honest[f + 1] for f in range(1, N)}            # the picture of frame f + 1 under the number f
res = proofs.picture(early, track(data, data), jobs=2, keep=False)
seen = [(r['verdict'], round(r['agreement'], 3), round(r['corr_at_lag'], 3), round(r['lag_frames'], 2)) for r in res['rows']]
assert res['ok'] is False and all(r['verdict'] == "the data's motion at another time" and abs(abs(r['lag_frames']) - 1) < 0.2 and r['agreement'] < 0.8
                                  for r in res['rows']), seen
print('the picture one frame off: agreement where it is %.2f, correlation %.3f once moved by %.2f frames: %s' % (
    res['rows'][0]['agreement'], res['rows'][0]['corr_at_lag'], res['rows'][0]['lag_frames'], res['rows'][0]['verdict']))
across = np.stack([data[:, 0], data[:, 1] * 0], axis=1)    # the data moves the picture across only; the frames also jump up and down, and no path says so
res = proofs.picture(write(root / 'across', across + np.stack([0 * t, rng.normal(0, 3.0, N)], axis=1)), track(across, across), jobs=2, keep=False)
seen = [(r['verdict'], round(r['corr'], 3)) for r in res['rows']]
assert res['ok'] is not True and not any(r['ok'] for r in res['rows']), seen
print('a shake across the predicted motion that no path gives: %s (correlation %.2f)' % (res['rows'][0]['verdict'], res['rows'][0]['corr']))
# a tremble that neither path gives (the file does not have it: something outside its objects moved the picture): not
# confirmed, and the report says as loudly as a failure that the shot is owed a verdict
loose = np.random.default_rng(11).normal(0, 0.6, (N, 2))
res = proofs.picture(write(root / 'loose', data + loose), track(data, data), jobs=2, keep=False)
seen = [(r['verdict'], round(r['agreement'], 3)) for r in res['rows']]
assert res['ok'] is None and res['open'] is True and not any(r['ok'] for r in res['rows']) and 'no verdict for the shot' in res['says'], seen
rep = proofs.report(root / 'loose_rep', [res])
assert rep['ok'] is None and rep['open'] == [res['title']] and '| NO VERDICT |' in (root / 'loose_rep' / 'PROOF.md').read_text(), rep
print('a tremble that neither path gives (0.6 px on a motion of 1.5 px a step): agreement %.2f: %s; the shot: NO VERDICT' % (
    res['rows'][0]['agreement'], res['rows'][0]['verdict']))

# every 24th frame: not measured, and the result says why
sparse = {f: honest[f] for f in (1, 25, 49)}
res = proofs.picture(sparse, track(data, data), keep=False)
assert res['ok'] is None and not res['rows'] and 'too few' in res['says'] and 'neighbours' in res['says'], res['says']
# a gap in the frames stays a gap: two blocks of frames, the pair across the gap is not used
blocks = {f: honest[f] for f in list(range(1, 21)) + list(range(40, 61))}
res = proofs.picture(blocks, track(data, data), jobs=1, keep=False)
assert res['ok'] is True and res['pairs'] == 19 + 20 and all(r['corr'] > 0.98 for r in res['rows']), (res['pairs'], res['says'])
# nothing predicted, nothing moves
still = write(root / 'still', np.zeros((N, 2)))
res = proofs.picture(still, track(np.zeros((N, 2)), np.zeros((N, 2))), jobs=1, keep=False)
assert res['ok'] is None and all(r['verdict'] == 'nothing to compare' for r in res['rows']), [r['verdict'] for r in res['rows']]

# the report of a picture check: a table and a plot of predicted against measured
res = proofs.picture(honest, track(data, data), jobs=2, keep=False)
rep = proofs.report(root / 'rep', [res])
md = (root / 'rep' / 'PROOF.md').read_text()
assert rep['ok'] is True and '| region |' in md and 'goes with the data' in md and any(f.startswith('proof/01_picture_r') for f in rep['files']), rep
img = telemetry.read_png(root / 'rep' / [f for f in rep['files'] if f.endswith('.png')][0])
assert img.shape == (380, 720, 3)
# every frame of a shot is read; only a list longer than the most asked for is sampled, in blocks of frames in a row
assert proofs.choose_frames(range(1, 961)) == list(range(1, 961))
few = proofs.choose_frames(range(1, 961), most=360)
assert few == sorted(set(few)) and len(few) == 360 and few[:120] == list(range(1, 121)) and few[-1] == 960, (len(few), few[:3], few[-3:])
assert proofs.choose_frames(range(1, 101)) == list(range(1, 101))
print('proof_tracker ok')
