# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The drawing of kit/telemetry.py and the telemetry film, on a CPU node with the kit's Python.

    python proof_plots.py TREE        exit 0 = pass        (numpy; ffmpeg for the films)

  PNG       what write_png() writes is a PNG that another program reads (ffmpeg), and read_png() reads back both
            its own files and one that ffmpeg wrote with its own row filters
  letters   every printable letter of the font has a shape; a text has the size its letters give
  plots     a line plot and a bar plot of the stated size; a curve stands where its numbers put it
  the data  a folder with a start before second 0 and several columns: values between steps, the scene's clock
            (frame f of a shot with N frames before it is the moment (N + f - 1) / fps), and an error, not a
            guess, for a moment the data does not cover
  the film  every frame is drawn at the size asked for; the strip under the mark for the present moment shows the
            value the data has at that frame's moment, for a shot that begins 24 frames into the scene; the film
            alone, as a band under another film and as a panel right of it, with that film's sound kept
  speed     960 frames of 1920 x 1080 with four rows, a gauge and events, drawn and encoded within a few minutes
A spring is the data: nothing here is about any film."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import telemetry as tm  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
ff = tm.find_ffmpeg()
assert ff, 'no ffmpeg on this node'
rng = np.random.default_rng(2)

# ---------------------------------------------------------------- PNG
rgb = rng.integers(0, 256, (37, 53, 3), dtype=np.uint8)
tm.write_png(root / 'a.png', rgb)
assert (root / 'a.png').read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
assert np.array_equal(tm.read_png(root / 'a.png'), rgb)
for shape in ((20, 31), (20, 31, 1), (20, 31, 2), (20, 31, 4)):
    a = rng.integers(0, 256, shape, dtype=np.uint8)
    tm.write_png(root / 'b.png', a)
    assert np.array_equal(tm.read_png(root / 'b.png'), a.reshape(shape[0], shape[1], -1)), shape
raw = subprocess.run([ff, '-v', 'error', '-i', str(root / 'a.png'), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=60).stdout
assert np.array_equal(np.frombuffer(raw, np.uint8).reshape(37, 53, 3), rgb)                    # another program reads what was written
smooth = np.clip(np.add.outer(np.arange(64) * 3.0, np.arange(96) * 2.0)[:, :, None] + rng.integers(0, 3, (64, 96, 3)), 0, 255).astype(np.uint8)
tm.write_png(root / 'c.png', smooth)
subprocess.run([ff, '-v', 'error', '-y', '-i', str(root / 'c.png'), '-pred', 'mixed', str(root / 'd.png')], check=True, timeout=60)
assert np.array_equal(tm.read_png(root / 'd.png'), smooth)                                      # ... and its filtered rows are read back here
try:
    tm.read_png(tree / 'kit' / 'telemetry.py')
    raise AssertionError('a file that is no PNG was read')
except ValueError:
    pass

# ---------------------------------------------------------------- letters and plots
for ch in map(chr, range(33, 127)):
    assert tm.text_mask(ch).any(), ch
assert not tm.text_mask(' ').any() and tm.text_size('abc') == (18, 7) and tm.text_size('abc', 2) == (36, 14)
img = tm.canvas(200, 40)
wd = tm.text(img, 10, 10, 'Hz 0.05', (200, 0, 0), 2)
assert wd == tm.text_size('Hz 0.05', 2)[0] and (img[:, :, 0] == 200).sum() > 60 and (img[:10] == 255).all()
x = np.linspace(0, 4, 400)
p = tm.plot([dict(x=x, y=np.full(400, 0.5), name='level', color=(200, 0, 0))], size=(640, 360), title='a level', xlabel='seconds', ylim=(0.0, 1.0))
assert p.shape == (360, 640, 3) and p.dtype == np.uint8
ys, xs = np.where((p[:, :, 0] > 150) & (p[:, :, 1] < 80) & (p[:, :, 2] < 80))
rows_ = ys[(xs > 120) & (xs < 600)]                         # the legend's mark aside: the red curve is one level row, half way up the plot area
top, bottom = 34, 360 - 44
assert len(rows_) > 400 and abs(np.median(rows_) - (top + bottom) / 2) <= 2 and np.ptp(rows_) <= 3, (np.median(rows_), np.ptp(rows_))
lg = tm.plot([dict(x=np.logspace(-1, 2, 50), y=np.logspace(0, 3, 50))], size=(500, 300), logx=True, logy=True, vlines=[(1.0, 'one')], hlines=[(10.0, 'ten')])
assert lg.shape == (300, 500, 3)
b = tm.bars(['x', 'speed', 'angle[2]'], {'240': [0.031, 0.02, 0.011], '480': [0.016, 0.01, 0.005]}, size=(700, 200), title='difference', unit='share',
            limit=(0.02, 'tolerance'))
assert b.shape == (200, 700, 3)
many = tm.bars(['c%d' % i for i in range(30)], {'a': list(range(30))}, size=(700, 200))
assert many.shape[1] == 700 and many.shape[0] > 200                                             # thirty lines do not fit 200 pixels: the picture grows
assert tm.sheet(root / 'sheet.png') == (760, 900, 3) and tm.read_png(root / 'sheet.png').shape == (760, 900, 3)

# ---------------------------------------------------------------- the data folder
RATE, T0, FPS = 480.0, -0.5, 24.0
n = int(6.5 * RATE)
t = T0 + np.arange(n) / RATE
xs_ = 0.05 * np.exp(-0.5 * np.maximum(t, 0)) * np.cos(2 * np.pi * 2.0 * np.maximum(t, 0))
body = np.stack([np.sin(t), np.cos(2 * t), 0.3 * t], axis=1)
lever = np.clip(np.sin(1.5 * t), 0, None)
data = root / 'data'
data.mkdir()
np.savez(data / 'channels.npz', rate=np.float64(RATE), t0=np.float64(T0), c_x=xs_, c_body=body, c_lever=lever)
(data / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in (dict(t=1.0, kind='push', strength=.4), dict(t=2.5, kind='contact', until=3.0),
                                                                       dict(t=4.0, kind='push'))))
(data / 'META.json').write_text(json.dumps(dict(rate=RATE, t0=T0, covers=[T0, T0 + (n - 1) / RATE], fps=24, program='simulate.py',
                                                channels=dict(x=dict(shape=[n], unit='m', what='the mass'), body=dict(shape=[n, 3], unit='m', what='the frame'),
                                                              lever=dict(shape=[n], unit='', what='a lever')))))
D = tm.load(data)
assert D.rate == RATE and D.t0 == T0 and D.n == n and D.names == ['x', 'body', 'lever'] and abs(D.end - (T0 + (n - 1) / RATE)) < 1e-12
assert [e['kind'] for e in D.events()] == ['push', 'contact', 'push'] and len(D.events('push')) == 2 and D.meta['program'] == 'simulate.py'
assert abs(D.at('x', 0.0) - 0.05) < 1e-12 and abs(D.at('body', 1.00104)[2] - 0.3 * 1.00104) < 1e-9             # between two steps: a straight line
assert tm.moment(1, 24, 0) == 0.0 and tm.moment(25, 24, 0) == 1.0 and tm.moment(1, 24, 24) == 1.0 and tm.moment(1.5, 24, 48) == 2.0 + 0.5 / 24
assert abs(D.frame('body', 1, 24, frames_before=48)[2] - 0.6) < 1e-9 and abs(D.frame('body', 13, 24)[2] - 0.15) < 1e-9
assert tm.holds(D, -0.5) and tm.holds(D, [0.0, 5.9]) and not tm.holds(D, 6.2) and not tm.holds(D, -0.6)
for bad in (6.2, -0.6, [1.0, 7.0]):
    try:
        D.at('x', bad)
        raise AssertionError('a moment outside the data gave a value')
    except ValueError as e:
        assert 'covers' in str(e)
assert [k for k, _ in tm.pick(D, 'body[0,2]')] == ['body[0]', 'body[2]'] and len(tm.pick(D, 'body')) == 3 and tm.pick(D, 'x')[0][0] == 'x'

# ---------------------------------------------------------------- the film: a shot of 48 frames that begins 24 frames into the scene
out = root / 'film'
res = tm.film(data, (1, 48), out, channels=['x', 'body[0,1]'], gauges=['lever'], events=['push', 'contact'], size=(640, 360), window=2.0, fps=FPS,
              frames_before=24, jobs=1, encode=False, title='a spring')
assert res['frames'] == [1, 48] and res['size'] == [640, 360] and res['rows'] == ['x', 'body[0,1]'] and res['gauges'] == 1 and res['events'] == 3
assert res['seconds_of'] == [1.0, round(1.0 + 47 / 24.0, 6)] and res['covered'] is True and res['kinds'] == ['contact', 'push'] and not res['left_out']
pngs = sorted(out.glob('[0-9]*.png'))
assert len(pngs) == 48 and tm.read_png(pngs[0]).shape == (360, 640, 3) and tm.read_png(pngs[-1]).shape == (360, 640, 3)
F = tm._FILM
sx, sw = res['strip']
row = F['rows'][0]                                          # the strip of x: under the mark of the present moment stands x at this frame's moment
col = np.array(F['th']['series'][0])
for f in (1, 7, 20, 33, 48):
    pic = tm.film_frame(f).astype(int)
    px = sx + F['pad'] + 2 + F['s']                         # just right of the mark
    strip = pic[row['y']:row['y'] + res['row_height'], px - 1:px + 2]
    hit = np.where((np.abs(strip - col).sum(axis=2) < 60).any(axis=1))[0]
    want = (1 - (D.at('x', (24 + f - 1) / FPS + (2 + F['s']) / F['pps']) - row['lo']) / (row['hi'] - row['lo'])) * (res['row_height'] - 1)
    assert len(hit) and abs(np.median(hit) - want) <= 2.5, (f, np.median(hit) if len(hit) else None, want)
    now = pic[row['y'] + 2:row['y'] + res['row_height'] - 2, sx + F['pad']]
    assert (np.abs(now - np.array(F['th']['now'])).sum(axis=1) < 30).all()                    # the mark itself: one unbroken line
# the same shot counted from second 0 shows other moments: the clock is in it
res0 = tm.film(data, (1, 48), root / 'film0', channels=['x'], size=(640, 360), window=2.0, fps=FPS, jobs=1, encode=False)
assert res0['seconds_of'] == [0.0, round(47 / 24.0, 6)] and res0['frames_before'] == 0
# a shot the data does not cover to its end: drawn all the same, and said
late = tm.film(data, (1, 48), root / 'late', channels=['x'], size=(640, 360), fps=FPS, frames_before=120, jobs=2, encode=False)
assert late['covered'] is False and late['data_covers'] == [T0, round(T0 + (n - 1) / RATE, 6)] and len(list((root / 'late').glob('*.png'))) == 48
# what a contract says about the panel
(root / 'contracts.json').write_text(json.dumps(dict(shots=[], data=dict(channels=[dict(name='lever', kind='value', to='L', path='rotation_euler', index=0),
                                                                                   dict(name='body', kind='pose', to='B')]),
                                                     proof=dict(telemetry=dict(channels=['body[2]'], events=['push'], window=3, title='from the contract')))))
con = tm.film(data, (1, 12), root / 'con', contract=root / 'contracts.json', size=(640, 360), jobs=1, encode=False)
assert con['rows'] == ['body[2]'] and con['gauges'] == 1 and con['events'] == 2 and con['window'] == 3.0

# ---------------------------------------------------------------- encoded, alone and beside another film with its sound
tone = root / 'film.mp4'
subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=24:d=4', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4',
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(tone)], check=True, timeout=300)
enc = tm.film(data, (1, 48), root / 'under', channels=['x', 'lever'], size=(320, 120), fps=FPS, frames_before=24, beside=tone, film_start=24)
assert enc.get('file') and enc.get('beside') and not enc.get('error'), enc
assert tm.probe(ff, enc['file']) == (320, 120, False) and tm.probe(ff, enc['beside']) == (320, 300, True)
assert enc['beside_of']['start'] == 24 and enc['beside_of']['sound'] is True and enc['beside_of']['place'] == 'under'


def count(path):
    """The pictures of a film, counted by decoding every one of them to 16 x 16 grey."""
    p = subprocess.run([ff, '-v', 'error', '-i', str(path), '-map', '0:v:0', '-vf', 'scale=16:16', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                       capture_output=True, timeout=600)
    assert p.returncode == 0 and len(p.stdout) % 256 == 0, p.stderr[-300:]
    return len(p.stdout) // 256


assert count(enc['file']) == 48 and count(enc['beside']) == 48
# the upper part of the joined film is the other film from its 25th picture on (film_start 24), not from its first
def top_of(path, k):
    raw = subprocess.run([ff, '-v', 'error', '-i', str(path), '-vf', 'select=eq(n\\,%d),crop=320:180:0:0' % k, '-frames:v', '1', '-f', 'rawvideo',
                          '-pix_fmt', 'gray', '-'], capture_output=True, timeout=120).stdout
    return np.frombuffer(raw, np.uint8).astype(float)


first = top_of(enc['beside'], 0)
d24, d0 = np.abs(first - top_of(tone, 24)).mean(), np.abs(first - top_of(tone, 0)).mean()
assert d24 < 6 and d0 > 2 * d24 + 2, (d24, d0)
right = tm.film(data, (1, 24), root / 'right', channels=['x'], size=(200, 180), fps=FPS, beside=tone, place='right')
assert tm.probe(ff, right['beside']) == (520, 180, True) and right['beside_of']['start'] == 0
alone = tm.film(data, (1, 24), root / 'alone', channels=['x'], fps=FPS, jobs=4)
assert tm.probe(ff, alone['file']) == (1920, 1080, False) and count(alone['file']) == 24 and alone['size'] == [1920, 1080]

# ---------------------------------------------------------------- the command line
p = subprocess.run([sys.executable, str(tree / 'kit' / 'telemetry.py'), 'film', str(data), '--frames', '1:24', '--out', str(root / 'cli'), '--size', '640x360',
                    '--frames-before', '24', '--channels', 'x,body[0,1]', '--gauges', 'lever', '--no-encode'], capture_output=True, text=True, timeout=300)
assert p.returncode == 0 and len(list((root / 'cli').glob('*.png'))) == 24 and json.loads(p.stdout)['seconds_of'][0] == 1.0, p.stdout[-600:] + p.stderr[-600:]
p = subprocess.run([sys.executable, str(tree / 'kit' / 'telemetry.py'), 'sheet', str(root / 'sheet2.png')], capture_output=True, text=True, timeout=120)
assert p.returncode == 0 and tm.read_png(root / 'sheet2.png').shape == (760, 900, 3)

# ---------------------------------------------------------------- a long shot at full size
RATE2 = 480.0
n2 = int(41 * RATE2)
t2 = np.arange(n2) / RATE2
big = root / 'big'
big.mkdir()
np.savez(big / 'channels.npz', rate=np.float64(RATE2), t0=np.float64(0.0), c_a=np.sin(2 * np.pi * 1.3 * t2) * np.exp(-0.05 * t2),
         c_b=np.stack([np.cos(3 * t2), np.sin(5 * t2), np.cos(t2)], axis=1), c_c=np.cumsum(rng.normal(0, 0.01, n2)), c_d=np.abs(np.sin(0.7 * t2)))
(big / 'events.jsonl').write_text(''.join(json.dumps(dict(t=float(v), kind='tick' if i % 3 else 'tock')) + '\n' for i, v in enumerate(np.arange(0.5, 40, 0.9))))
(big / 'META.json').write_text(json.dumps(dict(rate=RATE2, program='simulate.py', channels={k: dict(unit='m') for k in 'abcd'})))
t0 = time.time()
long = tm.film(big, (1, 960), root / 'long', channels=['a', 'b', 'c', 'd'], gauges=['d'], fps=FPS)
took = time.time() - t0
assert long.get('file') and not long.get('error') and count(long['file']) == 960 and tm.probe(ff, long['file']) == (1920, 1080, False), long
assert took < 420, took
print('proof_plots ok: 960 frames of 1920 x 1080 drawn in %.0f s on %d processes, drawn and encoded in %.0f s' % (long['draw_seconds'], long['jobs'], took))
