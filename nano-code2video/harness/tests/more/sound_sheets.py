# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pictures of a sound, for judges who cannot hear (kit/soundsheet.py, written by kit/soundcheck.py --sheets):
that they are whole and the same every time, and that faults planted in a sound can be seen in them.

    python sound_sheets.py TREE [KEEP]      exit 0 = pass; KEEP: a folder that gets the pictures, to look at

The example is a winch on a quay: a motor whose pitch follows its revolutions, a cable that whines with the speed
of the drum, a ratchet that clicks, the water. Planted: the whine does not follow its channel (it stays at one
pitch), one click has no sound, one comes 60 ms late and one comes where nothing happens, the water is a loop of
1.2 s.
"""
import json
import shutil
import struct
import sys
import tempfile
import wave
import zlib
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
keep = Path(sys.argv[2]) if len(sys.argv) > 2 else None
sys.path.insert(0, str(tree / 'kit'))
sys.path.insert(0, str(tree / 'tests' / 'more'))
import soundcheck as sc  # noqa: E402
import soundsheet as sh  # noqa: E402
from _sound import end, true  # noqa: E402

FRAMES = 288                                             # twelve seconds
N = FRAMES * sc.PER_FRAME
T = np.arange(N) / sc.RATE
SEC = N / sc.RATE
tmp = Path(tempfile.mkdtemp())
(tmp / 'in' / 'data').mkdir(parents=True)
(tmp / 'in' / 'ref').mkdir()
rng = np.random.default_rng(5)


def read_png(path):
    """(h, w, 3) of a PNG as soundsheet writes it: 8 bit RGB, no filter on any row."""
    b = Path(path).read_bytes()
    assert b[:8] == b'\x89PNG\r\n\x1a\n', path
    pos, data, w, h = 8, b'', 0, 0
    while pos < len(b):
        n, tag = struct.unpack('>I', b[pos:pos + 4])[0], b[pos + 4:pos + 8]
        body = b[pos + 8:pos + 8 + n]
        assert zlib.crc32(tag + body) & 0xffffffff == struct.unpack('>I', b[pos + 8 + n:pos + 12 + n])[0], tag
        if tag == b'IHDR':
            w, h, depth, kind = struct.unpack('>IIBB', body[:10])
            assert (depth, kind) == (8, 2)
        if tag == b'IDAT':
            data += body
        pos += 12 + n
    raw = np.frombuffer(zlib.decompress(data), np.uint8).reshape(h, 1 + 3 * w)
    assert not raw[:, 0].any()
    return raw[:, 1:].reshape(h, w, 3)


def col(t):
    return sh.LEFT + sh.col_of(t, SEC)


def top(i):
    """The first row of panel i of a sheet."""
    return 20 + i * (sh.TICKS + sh.ROWS + sh.STRIP + sh.GAP)


def has(img, color):
    return (img == np.array(color, np.uint8)).all(axis=-1)


# ---- the data: revolutions that rise and fall, the speed of the drum
rate = 120.0
td = -0.25 + np.arange(int(12.5 * rate)) / rate
rpm = 1500 + 900 * np.sin(2 * np.pi * td / 9.0)
speed = np.clip(td / 4.0, 0, 1) * (1 + 0.5 * np.sin(2 * np.pi * td / 5.0))
np.savez(tmp / 'in' / 'data' / 'channels.npz', rate=rate, t0=-0.25, c_rpm=rpm, c_speed=speed)
at = lambda v: np.interp(T, td, v)

# ---- the tracks
f0 = at(rpm) / 30.0                                      # two firings a turn
ph = 2 * np.pi * np.cumsum(f0) / sc.RATE
motor = sum(0.3 / h * np.sin(h * ph) for h in (1, 2, 3)) * (0.4 + 0.6 * at(rpm) / 2400)
whine = 0.25 * np.sin(2 * np.pi * 800 * T) * (0.3 + 0.7 * at(speed) / 1.5)          # PLANTED: says it follows speed x 300 Hz, stays at 800 Hz
loop = rng.standard_normal(int(1.2 * sc.RATE))
loop = np.convolve(loop, np.ones(24) / 24, 'same')
water = 0.5 * np.tile(loop, 10)[:N] / np.abs(loop).max()                            # PLANTED: 1.2 s of noise, ten times
events, clicks = [], np.zeros((N, 2))
for i in range(10):
    t = 0.8 + 1.07 * i
    side = round(-0.8 + 1.6 * (i % 5) / 4, 2)
    events.append(dict(t=round(t, 6), kind='click', side=side, strength=0.4 + 0.6 * (i % 3) / 2, id='click-%d' % i))
    if i == 4:
        continue                                         # PLANTED: this click has no sound
    p = int(round(sc.RATE * (t + (0.06 if i == 7 else 0.0))))                       # PLANTED: this one comes 60 ms late
    g = np.random.default_rng(100 + i).standard_normal(9600) * np.exp(-np.arange(9600) / 1500.0) * 0.3
    pan = -side if i == 9 else side                      # PLANTED: the last click is heard from the left, its event says right
    clicks[p:p + 9600, 0] += g[:N - p] * (1 - pan) / 2
    clicks[p:p + 9600, 1] += g[:N - p] * (1 + pan) / 2
STRAY = 11.4                                             # PLANTED: a click where no event is
p = int(STRAY * sc.RATE)
clicks[p:p + 9600] += (np.random.default_rng(99).standard_normal(9600) * np.exp(-np.arange(9600) / 1500.0) * 0.2)[:, None]
(tmp / 'in' / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))
shots = [dict(id='S1', frames=120, start_s=0.0), dict(id='S2', frames=168, start_s=5.0)]
(tmp / 'in' / 'picture.json').write_text(json.dumps(dict(frames=FRAMES, shots=shots, targets=dict(lufs=-18))))
real = 0.4 * np.sin(2 * np.pi * np.cumsum(60 + 20 * np.sin(2 * np.pi * np.arange(6 * 48000) / 48000 / 3)) / 48000)
with wave.open(str(tmp / 'in' / 'ref' / 'winch.wav'), 'wb') as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(48000)
    w.writeframes(np.rint(real * 32767).astype('<i2').tobytes())
tracks = [dict(name='motor', what='the winch motor on the quay', kind='continuous', samples=motor, gain=0.5, line=dict(channel='rpm', hz_per_unit=1 / 30.0, harmonics=3), **{'from': ['rpm']}),
          dict(name='whine', what='the cable on the drum', kind='continuous', samples=whine, gain=0.5, line=dict(channel='speed', hz_per_unit=300.0, harmonics=2), **{'from': ['speed']}),
          dict(name='ratchet', what='the pawl of the ratchet', kind='events', samples=np.clip(clicks, -1, 1), gain=0.5, **{'from': ['click']}),
          dict(name='water', what='the water under the quay', kind='continuous', samples=water, gain=0.2, **{'from': []})]
import os  # noqa: E402
os.chdir(tmp)
sc.deliver('out', tracks)
rep = sc.check('out', frames=FRAMES, events='in/events.jsonl', data='in/data')
pic = json.loads((tmp / 'in' / 'picture.json').read_text())

print('--- the sheets are whole, and the same every time')
got = sc.sheets('out', rep, tmp / 'sheets', 'in/events.jsonl', 'in/data', pic, 'in/ref')
names = sorted(p.name for p in (tmp / 'sheets').iterdir())
true('the sheets: the tracks, the mix against the frames, the recording beside the mix, and their list', names == ['mix.png', 'ref.png', 'sheets.json', 'tracks_01.png'], names)
true('the list names every panel in order', got['sheets'][0]['panels'] == ['the mix', 'motor', 'whine', 'ratchet', 'water'], got['sheets'])
tr, mx, rf = (read_png(tmp / 'sheets' / n) for n in ('tracks_01.png', 'mix.png', 'ref.png'))
true('a sheet of five panels: as wide as its plot and its words, a panel after the other', tr.shape[1] == sh.LEFT + sh.W + sh.RIGHT
     and tr.shape[0] == 20 + 5 * (sh.TICKS + sh.ROWS + sh.STRIP + sh.GAP) + 30, tr.shape)
first = {n: (tmp / 'sheets' / n).read_bytes() for n in names}
sc.sheets('out', rep, tmp / 'again', 'in/events.jsonl', 'in/data', pic, 'in/ref')
true('drawn again: the same bytes', all((tmp / 'again' / n).read_bytes() == first[n] for n in names))
true('letters are written (the names of the panels, in the room left of the plot)', has(tr[top(1):top(1) + 12, :sh.LEFT], sh.WHITE).sum() > 40
     and has(tr[top(1):top(1) + 12, :sh.LEFT], sh.WHITE).sum() < 12 * sh.LEFT // 2)

print('--- what a judge has to be able to see')
y = top(1) + sh.TICKS                                    # the motor's spectrogram
spec = tr[y:y + sh.ROWS, sh.LEFT:sh.LEFT + sh.W].astype(int).sum(axis=2)
c = 400
hz = np.interp(c * SEC / sh.W, td, rpm) / 30.0
r, off = int(sh.row_of(hz)), int(sh.row_of(6 * hz))
true('the motor is bright where its revolutions say its pitch is, and dark an octave over its third harmonic', spec[r - 1:r + 2, c].max() > 380 and spec[off, c] < 150,
     (spec[r - 1:r + 2, c], spec[off, c]))
true('the predicted pitch is drawn over the motor: dotted cyan, three lines', has(tr[y:y + sh.ROWS], sh.CYAN).sum() > 200 and has(tr[y:y + sh.ROWS], sh.PALE).sum() > 300)
lines = got['lines']
true('the motor lies on its line, the whine does not: the planted fault is a number too', lines['motor']['on_line'] > 0.7 and lines['whine']['on_line'] < 0.4, lines)
y = top(2) + sh.TICKS                                    # the whine: a level line of light, and the cyan line elsewhere
spec = tr[y:y + sh.ROWS, sh.LEFT:sh.LEFT + sh.W].astype(int).sum(axis=2)
r8 = int(sh.row_of(800.0))
cy = np.argwhere(has(tr[y:y + sh.ROWS, sh.LEFT:sh.LEFT + sh.W], sh.CYAN))
true('the whine is one level stripe at 800 Hz from end to end', (spec[r8, 60:sh.W - 60] > 300).mean() > 0.95, (spec[r8, 60:sh.W - 60] > 300).mean())
true('its cyan line runs elsewhere: it rises and falls through 20 rows and more, and lies off the stripe', len(cy) > 100 and np.ptp(cy[:, 0]) >= 20
     and (np.abs(cy[:, 0] - r8) > 3).mean() > 0.8, (len(cy), np.ptp(cy[:, 0]) if len(cy) else None))
y = top(3)                                               # the ratchet: ticks
ticks = tr[y:y + 7]
white = [bool(has(ticks[:, col(e['t']):col(e['t']) + 2], sh.WHITE).all()) for e in events]
red = [bool(has(ticks[:, col(e['t']):col(e['t']) + 2], sh.RED).all()) for e in events]
true('eight clicks have a white tick: heard', sum(white) == 8 and not white[4] and not white[7], white)
true('the click without a sound and the click that comes 60 ms late have a red one', red == [i in (4, 7) for i in range(10)], red)
stray = col(STRAY)
true('the click where nothing happens is marked in magenta under the ticks, and nothing else is', has(tr[y + 8:y + 13, stray - 2:stray + 4], sh.MAGENTA).any()
     and has(tr[y + 8:y + 13], sh.MAGENTA).sum() == 10, has(tr[y + 8:y + 13], sh.MAGENTA).sum())
spec = tr[y + sh.TICKS:y + sh.TICKS + 60, sh.LEFT:sh.LEFT + sh.W].astype(int).sum(axis=2)       # the rows over 630 Hz, where time is fine
c0, c4, c7 = (sh.col_of(events[i]['t'], SEC) for i in (0, 4, 7))
true('a click that dies away is a wedge: bright at its start, fainter 100 ms on, dark before; the missing one is dark',
     spec[:, c0 + 3].mean() > spec[:, c0 + 9].mean() + 60 and spec[:, c0 + 9].mean() > spec[:, c0 - 8].mean() + 30 and spec[:, c4 + 3].mean() < 60,
     (spec[:, c0 + 3].mean(), spec[:, c0 + 9].mean(), spec[:, c0 - 8].mean(), spec[:, c4 + 3].mean()))
true('the late click is dark at its red tick and bright 60 ms right of it', spec[:, c7 + 1].mean() < 60 and spec[:, c7 + 8].mean() > 150, (spec[:, c7 + 1].mean(), spec[:, c7 + 8].mean()))
y = top(4) + sh.TICKS                                    # the water: a loop
spec = tr[y:y + sh.ROWS, sh.LEFT:sh.LEFT + sh.W].astype(float).sum(axis=2)
lag = int(round(1.2 / SEC * sh.W))
a, b = spec[:, 100:100 + 4 * lag], spec[:, 100 + lag:100 + 5 * lag]
other = spec[:, 100 + lag // 2:100 + lag // 2 + 4 * lag]
same = lambda u, v: float(np.corrcoef((u - u.mean(axis=1, keepdims=True)).ravel(), (v - v.mean(axis=1, keepdims=True)).ravel())[0, 1])
true('the loop shows: the water\'s texture is the same picture again 1.2 s on, and not at half that distance', same(a, b) > 0.8 and same(a, other) < 0.4, (same(a, b), same(a, other)))
foot = lambda i: has(tr[top(i) + sh.TICKS + sh.ROWS - 5:top(i) + sh.TICKS + sh.ROWS], sh.ORANGE)
true('and it is marked: orange at the foot of the water, one loop apart; no other track has such marks',
     all(foot(4)[:, sh.LEFT + k * lag:sh.LEFT + k * lag + 2].all() for k in range(1, 10)) and foot(4).sum() == 10 * 10 and not any(foot(i).any() for i in (0, 1, 2, 3)), foot(4).sum())
true('the check says the same in a sentence', any('water comes again after 1.2' in f for f in rep['findings']), rep['findings'])

print('--- the mix against the frames, and the recording')
kinds = mx[20:28]
true('a row of ticks for the kind of event, one for each event', sum(bool(has(kinds[:, col(e['t']):col(e['t']) + 2], sh.YELLOW).all()) for e in events) == 10)
true('the loudness of the whole is drawn as a line, and the target', has(mx, sh.GREEN).sum() > 300 and has(mx[30:230, sh.LEFT:], sh.ORANGE).sum() > 100)
y = 20 + 10 + 200 + 26 + 150 + 26                        # the band of left against right
dots = np.argwhere(has(mx[y:y + 110, sh.LEFT:sh.LEFT + sh.W], sh.YELLOW))
true('each event that names its side has its dot: left ones low, right ones high', len(dots) > 150 and dots[dots[:, 1] < sh.col_of(1.0, SEC)][:, 0].mean() > 80
     and dots[(dots[:, 1] > sh.col_of(4.9, SEC)) & (dots[:, 1] < sh.col_of(5.3, SEC))][:, 0].mean() < 30, len(dots))
reds, c9 = has(mx[y:y + 110], sh.RED), col(events[9]['t'])
true('the click that is heard from the left though its event says right: a red line across the band from the one side to the other, and no other click has one',
     reds[:, c9 - 1:c9 + 2].all(axis=1).sum() > 60 and not reds[:, sh.LEFT:c9 - 8].any() and not reds[:, c9 + 8:].any()
     and [(w['track'], w['kind'], w['side']) for w in got.get('wrong_side', [])] == [('ratchet', 'click', 0.8)] and got['wrong_side'][0]['heard_side'] < -0.5,
     (reds[:, c9 - 1:c9 + 2].all(axis=1).sum(), got.get('wrong_side')))
true('the two shots are marked on the line of time, with their names', has(mx[-34:], sh.YELLOW).sum() > 30)
true('the recording stands under the mix on the same scales: six seconds of it fill half the width',
     rf.shape[0] == 20 + 2 * (sh.TICKS + sh.ROWS + sh.STRIP + sh.GAP) + 30
     and rf[top(1) + sh.TICKS:top(1) + sh.TICKS + sh.ROWS, sh.LEFT + 100:sh.LEFT + sh.W // 2 - 20].astype(int).sum(axis=2).max(axis=0).min() > 400
     and rf[top(1) + sh.TICKS:top(1) + sh.TICKS + sh.ROWS, sh.LEFT + sh.W // 2 + 30:sh.LEFT + sh.W].astype(int).sum(axis=2).max() < 60)

print('--- from the command line, as the check task runs it')
import subprocess  # noqa: E402
r = subprocess.run([sys.executable, str(tree / 'kit' / 'soundcheck.py'), 'out', '--json', 'chk/check.json', '--seal', 'chk/check/receipt.json', '--sheets', 'chk/sheets'],
                   cwd=tmp, capture_output=True, text=True)
seal = json.loads((tmp / 'chk/check/receipt.json').read_text())
true('the check draws the sheets next to its report and seals them', r.returncode == 0 and sorted(seal['sheets']) == names
     and all(sc.sha(tmp / 'chk/sheets' / n) == h for n, h in seal['sheets'].items()) and (tmp / 'chk/sheets/tracks_01.png').read_bytes() == first['tracks_01.png'], r.stdout[-600:] + r.stderr[-600:])
(tmp / 'out2').mkdir()
shutil.copytree(tmp / 'out' / 'stems', tmp / 'out2' / 'stems')
shutil.copyfile(tmp / 'out' / 'ambience.wav', tmp / 'out2' / 'ambience.wav')
(tmp / 'out2' / 'SOUND.json').write_text(json.dumps(dict(json.loads((tmp / 'out/SOUND.json').read_text()), tracks=[dict(file='stems/01_motor.wav', gain='loud')])))
r = subprocess.run([sys.executable, str(tree / 'kit' / 'soundcheck.py'), 'out2', '--json', 'chk2/check.json', '--seal', 'chk2/check/receipt.json', '--sheets', 'chk2/sheets'],
                   cwd=tmp, capture_output=True, text=True)
true('a sound whose list is broken still gets its report; pictures are an extra', r.returncode == 0 and (tmp / 'chk2/check.json').is_file()
     and json.loads((tmp / 'chk2/check.json').read_text())['ok'] is False, r.stdout[-400:] + r.stderr[-400:])
t0 = __import__('time').time()
long = rng.standard_normal(960 * 2000) * 0.1
img, _ = sh.panel('LONG', [], np.stack([long, long], 1), 40.0)
true('a panel of a scene of 960 frames is drawn in a few seconds', __import__('time').time() - t0 < 20, __import__('time').time() - t0)
if keep:
    keep.mkdir(parents=True, exist_ok=True)
    for n in names:
        shutil.copyfile(tmp / 'sheets' / n, keep / n)
    print('kept in', keep)
shutil.rmtree(tmp)
end()
