# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sound from a table of very many impacts (kit/soundgrain.py), and what the check says of a track made from one.

    python sound_table.py TREE [KEEP]      exit 0 = pass; KEEP: a folder that gets the pictures of the sound

The table is made up here: hail on a tin roof over twelve seconds. Nothing falls in the first two seconds nor
between 9.5 s and 10.5 s; at 6 s a gutter gives way and its load comes down at once on the right; at 4 s and at 8 s
a brush sweeps the left half of the roof, and for a second after that what falls there falls on bare tin (`swept`).
The sound has to say all of that: its energy over time is the table's.
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np

tree = Path(sys.argv[1]).resolve()
keep = Path(sys.argv[2]) if len(sys.argv) > 2 else None
sys.path.insert(0, str(tree / 'kit'))
sys.path.insert(0, str(tree / 'tests' / 'more'))
import soundcheck as sc  # noqa: E402
import soundgrain as sg  # noqa: E402
from _sound import end, true  # noqa: E402

RATE = 48000
FRAMES = 288
N = FRAMES * sc.PER_FRAME
tmp = Path(tempfile.mkdtemp(prefix='sound_table-'))
(tmp / 'in' / 'data').mkdir(parents=True)
(tmp / 'in' / 'picture.json').write_text(json.dumps(dict(frames=FRAMES)))
os.chdir(tmp)


def made_up(per_second, seed=3):
    """The table: rows of t, u, v, size, speed, swept, in order of time."""
    rng = np.random.default_rng(seed)
    t = rng.uniform(2.0, 12.0, int(per_second * 10))
    t = t[(t < 9.5) | (t >= 10.5)]
    k = len(t)
    u, size, speed = rng.uniform(0, 1, k), np.clip(rng.lognormal(np.log(2.0), 0.35, k), 0.5, 5.0), rng.uniform(4, 9, k)
    j = max(int(per_second / 5), 1)                      # the gutter: a fifth of a second's hail in 0.15 s, large and fast, on the right
    t = np.r_[t, rng.uniform(6.0, 6.15, j)]
    u, size, speed = np.r_[u, rng.uniform(0.7, 0.95, j)], np.r_[size, rng.uniform(3, 6, j)], np.r_[speed, rng.uniform(8, 12, j)]
    swept = ((u < 0.5) & (((t >= 4.0) & (t < 5.0)) | ((t >= 8.0) & (t < 9.0)))).astype(float)
    o = np.argsort(t, kind='stable')
    return np.column_stack([t, u, rng.uniform(0, 1, len(t)), size, speed, swept])[o].astype(np.float32)


def write(folder, name, rows):
    np.save(folder / (name + '.npy'), rows)
    (folder / (name + '.json')).write_text(json.dumps(dict(columns=['t', 'u', 'v', 'size', 'speed', 'swept'], rows=len(rows), what='hail on the tin roof',
                                                           units=dict(t='s', size='mm', speed='m/s'), passes=[dict(t=4.0, until=4.3), dict(t=8.0, until=8.3)])))


def amp_of(col):
    """As an author would: the amplitude from mass and speed, a quarter of it on swept tin."""
    return 0.0006 * col['size'] ** 1.5 * col['speed'] * np.where(col['swept'] > 0, 0.25, 1.0)


def sound_of(col):
    return sg.impacts(N, col['t'], amp_of(col), pitch=5000.0 / col['size'], side=2 * col['u'] - 1, seed=7)


def db(x):
    return 10 * np.log10(max(float(np.mean(np.square(x))), 1e-30))


def part(x, a, b):
    return x[int(a * RATE):int(b * RATE)]


print('--- the table and its reading')
write(tmp / 'in' / 'data', 'roof', made_up(30000))
(tmp / 'in' / 'data' / 'META.json').write_text(json.dumps(dict(program='simulate.py', columns='not a table')))
(tmp / 'in' / 'data' / 'lost.json').write_text(json.dumps(dict(columns=['t'])))          # its array is not there
col, meta = sg.table(tmp / 'in' / 'data', 'roof')
true('a table is <name>.json with its columns and <name>.npy beside it; other JSON files are none', sorted(sg.tables(tmp / 'in' / 'data')) == ['roof']
     and meta['rows'] == len(col['t']) > 250000 and sorted(col) == ['size', 'speed', 'swept', 't', 'u', 'v'] and col['t'].dtype == np.float64
     and bool((np.diff(col['t']) >= 0).all()), (sorted(sg.tables(tmp / 'in' / 'data')), meta))
try:
    sg.table(tmp / 'in' / 'data', 'lost')
    err = None
except ValueError as e:
    err = str(e)
true('a table that is not there is an error that says what a table is', err is not None and 'no table' in err, err)

print('--- the same in the data folder\'s form for extra files (<name>.about.json), as one array and as an archive')
alt = tmp / 'alt'
alt.mkdir()
few_rows = made_up(300)
k = len(few_rows)
np.save(alt / 'roof_hail.npy', few_rows)
(alt / 'roof_hail.about.json').write_text(json.dumps(dict(file='roof_hail.npy', what='hail on the tin roof', clock=dict(column='t'), sha256='-', bytes=0,
                                                          columns=['t', 'u', 'v', 'size', 'speed', 'swept'], units=['s', '1', '1', 'mm', 'm/s', '1'])))
np.savez_compressed(alt / 'yard_w_hits.npz', t=few_rows[:, 0].astype(np.float64), u=few_rows[:, 1], size_mm=few_rows[:, 3], id=np.arange(k, dtype=np.int32),
                    sweeps=np.array([[4.0, 4.3, 120.0], [8.0, 8.3, 90.0]]), head=np.frombuffer(b'{"roof": "w"}', np.uint8))
(alt / 'yard_w_hits.about.json').write_text(json.dumps(dict(file='yard_w_hits.npz', what='every stone that lands', clock=dict(column='t'),
                                                           columns=dict(t=['t'], u=['u'], size_mm=['size_mm'], id=['id'], sweeps=['t', 'until', 'cleared'], head=['json']))))
np.savez_compressed(alt / 'yard_w.npz', pieces=np.zeros((4, 2)))                         # an archive that is no table: no `t`
(alt / 'yard_w.about.json').write_text(json.dumps(dict(file='yard_w.npz', what='the yard as simulated', clock=None, columns=dict(pieces=['x', 'y']))))
(alt / 'gone.about.json').write_text(json.dumps(dict(file='gone.npy', columns=['t'])))  # its file is not there
got = sg.tables(alt)
c1, m1 = sg.table(alt, 'roof_hail')
c2, m2 = sg.table(alt, 'yard_w_hits')
sweeps, _ = sg.table(alt, 'yard_w_hits', 'sweeps')
head, _ = sg.table(alt, 'yard_w_hits', 'head')
only, _ = sg.table(alt, 'yard_w_hits', columns=['t'])
true('an array with <name>.about.json beside it is a table, by the columns that file names', sorted(got) == ['roof_hail', 'yard_w_hits'] and m1['rows'] == k
     and m1['columns'] == ['t', 'u', 'v', 'size', 'speed', 'swept'] and np.array_equal(c1['size'], few_rows[:, 3].astype(float)), (sorted(got), m1))
true('an archive with one array per column is one too: the arrays as long as `t` are its columns, the others its arrays',
     m2['columns'] == ['t', 'u', 'size_mm', 'id'] and m2['rows'] == k and m2['arrays'] == dict(sweeps=['t', 'until', 'cleared'], head=['json'])
     and np.array_equal(c2['size_mm'], few_rows[:, 3].astype(float)) and c2['id'].dtype == np.float64 and np.array_equal(c2['t'], c1['t'])
     and sweeps['until'].tolist() == [4.3, 8.3] and bytes(head['head']) == b'{"roof": "w"}' and sorted(only) == ['t'], m2)
d_alt = sc.read_data(alt)
true('... and the check reads the seconds of both', sorted(d_alt['tables']) == ['roof_hail', 'yard_w_hits'] and np.array_equal(d_alt['tables']['yard_w_hits'], c1['t']),
     sorted(d_alt['tables']))

print('--- the sum of grains: the same as one grain after the other, without a loop over them')
rng = np.random.default_rng(11)
shapes = sg.bank([300.0, 1200.0, 5000.0], variants=2, seed=1)
k, n = 400, 72000
t, g, s, pick = rng.uniform(-0.01, 1.52, k), rng.uniform(0.01, 0.1, k), rng.uniform(-1, 1, k), rng.integers(0, len(shapes), k)
hop = (1 << 15) - shapes.shape[1] - 1                    # as scatter cuts its blocks
t[:3] = [0.0, (hop - 0.3) / RATE, np.nan]                # the first sample, the last sample of a block, and rows that are no impact
g[3] = np.nan
fast = sg.scatter(n, t, g, pick, shapes, s)
slow = np.zeros((n + shapes.shape[1] + 2, 2))
for i in range(k):                                       # the plain way, for 400 of them
    if np.isfinite(t[i]) and np.isfinite(g[i]) and 0 <= t[i] and t[i] * RATE < n - 1:
        a, f = int(np.floor(t[i] * RATE)), t[i] * RATE - np.floor(t[i] * RATE)
        ang = (s[i] + 1) * np.pi / 4
        for c, w in enumerate((np.cos(ang), np.sin(ang))):
            slow[a:a + shapes.shape[1], c] += g[i] * w * (1 - f) * shapes[pick[i]]
            slow[a + 1:a + 1 + shapes.shape[1], c] += g[i] * w * f * shapes[pick[i]]
true('400 grains through three blocks: the block sum is the plain sum to the last digits', fast.shape == (n, 2) and np.abs(fast - slow[:n]).max() < 1e-12,
     np.abs(fast - slow[:n]).max())
true('every shape has energy 1, so a grain of gain g has energy g squared', np.allclose((shapes ** 2).sum(axis=1), 1.0)
     and abs((sg.scatter(n, [0.5], [0.2], [1], shapes, [0.3]) ** 2).sum() - 0.04) < 1e-9)
calls = []
real = np.fft.rfft
with patch.object(np.fft, 'rfft', lambda *a, **kw: calls.append(1) or real(*a, **kw)):
    t0 = time.time()
    x = sound_of(col)
    took, few = time.time() - t0, len(calls)
    big = made_up(100000)
    cb = dict(zip(['t', 'u', 'v', 'size', 'speed', 'swept'], big.T.astype(float)))
    del calls[:]
    t0 = time.time()
    xb = sound_of(cb)
    took_big, many = time.time() - t0, len(calls)
print('    %d impacts: %.1f s, %d transforms; %d impacts: %.1f s, %d transforms' % (len(col['t']), took, few, len(cb['t']), took_big, many))
true('the work goes with shapes and blocks, not with impacts: three times the impacts, the same transforms', len(cb['t']) > 900000 and many <= few * 1.02
     and many < 6000 and took_big < 300, (few, many, took, took_big))
true('the same table gives the same samples every time', np.array_equal(sound_of(col), x))
xm = sound_of({c: np.r_[1.0 if c == 't' else v[0], v] for c, v in col.items()})
true('one impact more (at 1 s) is heard there and changes nothing of the others', np.array_equal(part(xm, 1.7, 12), part(x, 1.7, 12))
     and db(part(xm, 1.0, 1.1)) > -120 > db(part(x, 1.0, 1.1)), (db(part(xm, 1.0, 1.1)), db(part(x, 1.0, 1.1))))
del xm, xb

print('--- the sound says what the table says')
true('silence where nothing falls: before 2 s, and between 9.5 s and 10.5 s once the last grain has rung out',
     db(part(x, 0, 1.99)) < -200 and db(part(x, 9.6, 10.49)) < -200 and db(part(x, 3, 3.9)) > -60, (db(part(x, 0, 1.99)), db(part(x, 9.6, 10.49)), db(part(x, 3, 3.9))))
true('a burst where the gutter gives way: 10 dB and more over the hail around it, and on the right', db(part(x, 6.0, 6.15)) > db(part(x, 5.0, 5.9)) + 10
     and db(part(x, 6.0, 6.15)[:, 1]) > db(part(x, 6.0, 6.15)[:, 0]) + 6, (db(part(x, 6.0, 6.15)), db(part(x, 5.0, 5.9))))
before, after = part(x, 3.0, 3.95), part(x, 4.05, 4.95)
true('the swept half is quieter after the brush: the left falls by 4 dB and more, the right hardly', db(after[:, 0]) < db(before[:, 0]) - 4
     and abs(db(after[:, 1]) - db(before[:, 1])) < 1.5 and db(part(x, 5.05, 5.9)[:, 0]) > db(after[:, 0]) + 4,
     (db(before[:, 0]), db(after[:, 0]), db(before[:, 1]), db(after[:, 1])))
steps = N // 4800
energy = (x[:steps * 4800] ** 2).sum(axis=1).reshape(steps, 4800).sum(axis=1)
want = np.bincount((col['t'] * 10).astype(int), amp_of(col) ** 2, steps)[:steps]
full = want > 0.2 * np.median(want[want > 0])
ratio = energy[full] / want[full]
true('the energy of every tenth of a second is the table\'s (the sum of gain squared of its impacts)', np.corrcoef(energy, want)[0, 1] > 0.99
     and abs(np.median(ratio) - 1) < 0.1 and np.percentile(np.abs(ratio - 1), 90) < 0.25, (np.corrcoef(energy, want)[0, 1], np.median(ratio), np.percentile(np.abs(ratio - 1), 90)))
small, large = col['size'] < 1.4, col['size'] > 3.0


def middle(mask):
    """The middle of the spectrum (by energy) of the sound of some of the impacts, in Hz."""
    y = sg.impacts(N, col['t'][mask], amp_of(col)[mask], pitch=5000.0 / col['size'][mask], seed=7)[:, 0]
    p = np.abs(np.fft.rfft(y[2 * RATE:6 * RATE])) ** 2
    return float(np.fft.rfftfreq(4 * RATE, 1 / RATE)[np.searchsorted(np.cumsum(p), p.sum() / 2)])


high, low = middle(small), middle(large)
true('small stones tick higher than large ones', high > 1.8 * low, (high, low))

print('--- the check, of a track that is made from the table and of one that only says so')
hiss = 0.01 * np.random.default_rng(5).standard_normal((N, 2))
tracks = [dict(name='hail', what='hail on the tin roof', kind='continuous', samples=x, gain=1.0, **{'from': ['roof']}),
          dict(name='wash', what='the wash of the hail', kind='continuous', samples=hiss, gain=1.0, **{'from': ['roof']})]
sc.deliver('out', tracks)
rep = sc.check('out', frames=FRAMES, data='in/data')
rows = {t['name']: t['follows'][0] for t in rep['tracks']}
true('the hail: its level goes with the table, and none of its energy lies where the table is empty', rep['ok'] and rows['hail']['table'] == 'roof'
     and rows['hail']['impacts'] == len(col['t']) and rows['hail']['with_rate'] > 0.7 and rows['hail']['energy_where_empty'] < 1e-6
     and rows['hail']['level_where_empty_db'] < -60 and 2.5 <= rows['hail']['empty_s'] <= 2.9 and not any('track hail' in f for f in rep['findings']), (rows['hail'], rep['findings']))
true('the wash is as loud where nothing falls as elsewhere, and the check says so', abs(rows['wash']['with_rate']) < 0.3 and rows['wash']['energy_where_empty'] > 0.2
     and abs(rows['wash']['level_where_empty_db']) < 1 and any('track wash goes on where the table roof has no impact' in f for f in rep['findings'])
     and not any('which the data does not have' in f for f in rep['findings']), (rows['wash'], rep['findings']))
d = sc.read_data(tmp / 'in' / 'data')
true('a data folder with tables and no channels is read', sorted(d['tables']) == ['roof'] and d['channels'] == {} and len(d['tables']['roof']) == len(col['t']))
got = sc.sheets('out', rep, tmp / 'sheets', None, 'in/data', dict(frames=FRAMES), None)
true('the sheets are drawn, with the table\'s impacts over time under each of the two tracks', (tmp / 'sheets' / 'tracks_01.png').is_file()
     and got['sheets'][0]['panels'] == ['the mix', 'hail', 'wash'], got['sheets'])
if keep:
    keep.mkdir(parents=True, exist_ok=True)
    for f in (tmp / 'sheets').iterdir():
        shutil.copyfile(f, keep / f.name)
    print('kept in', keep)
os.chdir('/')
shutil.rmtree(tmp)
end()
