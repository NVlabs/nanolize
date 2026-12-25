# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The measure of a sound (masterpeak.py) on signals whose answer is known: the true peak, the loudness, the
samples at full scale; and the copies of the true-peak taps (the check of finished films, and the kit's measuring
program for a scene's own sound where the tree has one) say the same.

    python deliver_peak.py TREE        exit 0 = pass      (numpy only: nothing is encoded here; deliver_master.py does that)
"""
import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'kit' / 'qc'))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import masterpeak as mp  # noqa: E402
import qc  # noqa: E402
import qc_sound  # noqa: E402

RATE = 48000
n = RATE
i = np.arange(n)
edge = np.minimum(1.0, np.minimum(i, n - 1 - i) / 4800.0)
fade = .5 - .5 * np.cos(np.pi * edge)                 # the sound comes and goes over a tenth of a second: its middle is the plain signal
rng = np.random.default_rng(11)


def exact(x, over=4):
    """The points between the samples of a sound that repeats, from its transform: what an ideal filter gives."""
    X = np.fft.rfft(x)
    Y = np.zeros(len(x) * over // 2 + 1, complex)
    Y[:len(X)] = X
    return np.fft.irfft(Y, len(x) * over) * over


def sample_peak(x):
    return mp.db(float(np.abs(x).max()))


# ---------------------------------------------------------------- 1. the true peak
# a sine at a quarter of the rate whose samples all fall 45 degrees beside its crests: every sample is 3.01 dB under
# the crest, and the crest is exactly between two samples
sine = np.sin(2 * np.pi * i / 4 + np.pi / 4) * fade
sp, tp = sample_peak(sine), mp.true_peak(sine, RATE)
assert abs(sp + 3.0103) < 1e-3 and abs(tp) < 0.02 and abs(tp - sp - 3.0103) < 0.02, (sp, tp)
print('sine at fs/4, 45 degrees: sample peak %.3f dBFS, true peak %+.3f dBTP (%.3f dB over)' % (sp, tp, tp - sp), flush=True)
assert abs(mp.true_peak(sine * .5, RATE) - tp + 6.0206) < 1e-6 and mp.true_peak(sine, 44100) == tp       # plain arithmetic: level and rate change nothing
# a square at full scale (four samples up, four down): what a hard clip leaves. Its samples say 0 dBFS; the sound
# they stand for goes 2.3 dB over full scale between them
square = np.where(i % 8 < 4, 1.0, -1.0)
want = mp.db(float(np.abs(exact(square)).max()))
tp = mp.true_peak(square * fade, RATE)
assert abs(want - 2.32) < 0.02 and abs(tp - want) < 0.05 and sample_peak(square * fade) == 0.0, (tp, want)
print('square at full scale: true peak %+.3f dBTP (an ideal filter: %+.3f)' % (tp, want), flush=True)
# a loud note clipped at full scale: flat tops with hard corners (their overshoot is small at this pitch); its
# partials reach up to the half rate, where the filter is no longer exact
clipped = np.clip(4 * np.sin(2 * np.pi * 1000 * i / RATE + .1), -1, 1)
want = mp.db(float(np.abs(exact(clipped)).max()))
tp = mp.true_peak(clipped * fade, RATE)
assert tp > 0.1 and abs(tp - want) < 0.1, (tp, want)
full = mp.numbers(clipped, RATE)['full_scale']
assert full['runs'] == 2000 and full['longest'] in (20, 21) and full['samples'] == int((np.abs(clipped) >= .999).sum()), full
print('a note clipped at full scale: true peak %+.3f dBTP (an ideal filter: %+.3f); %d flat tops, %d samples each' % (tp, want, full['runs'], full['longest']), flush=True)
assert mp.full_scale(np.array([0, 1, 1, 1, 0, 1, 1, 0, -1, -1, -1, -1.0])) == dict(samples=9, runs=2, longest=4)
assert mp.full_scale(np.array([0, .5, -.5])) == dict(samples=0, runs=0, longest=0)
# silence, and nothing at all
assert mp.true_peak(np.zeros((1000, 2)), RATE) == float('-inf') and mp.true_peak(np.zeros((0, 2)), RATE) == float('-inf')
z = mp.numbers(np.zeros((RATE, 2)), RATE)
assert z['sample_peak_db'] is None and z['true_peak_db'] is None and z['lufs'] is None and z['pairs'] == RATE and z['channels'] == 2, z
json.dumps(z)                                        # (what it says can be written down: no infinity in it)
# any sound: never under the peak of its samples; one channel as a row of numbers or as a column; the channel and
# the place of the peak; the same whatever the size of the pieces it is worked on in
noise = rng.standard_normal((30000, 2)) * .1
noise[12345, 1] = .9
assert mp.true_peak(noise, RATE) >= sample_peak(noise) and mp.true_peak(noise[:, 0], RATE) == mp.true_peak(noise[:, :1], RATE)
m = mp.numbers(noise, RATE)
assert m['by_channel'][1]['true_peak_db'] == m['true_peak_db'] > m['by_channel'][0]['true_peak_db'] and abs(m['by_channel'][1]['true_peak_at_s'] - 12345 / RATE) < 1e-3, m
whole = mp.peak_at(noise)
big, mp.BLOCK = mp.BLOCK, 1000
try:
    pieces = mp.peak_at(noise)
    loud_pieces = mp.loudness(noise, RATE)
finally:
    mp.BLOCK = big
assert abs(pieces[0] - whole[0]) < 1e-12 and pieces[1] == whole[1], (pieces, whole)
assert abs(loud_pieces - mp.loudness(noise, RATE)) < 1e-6

# ---------------------------------------------------------------- 2. the loudness


def tone(seconds, level_db, hz=1000.0, rate=RATE, channels=(1, 1)):
    k = np.arange(int(seconds * rate))
    a = 10 ** (level_db / 20.0) * np.sin(2 * np.pi * hz * k / rate)
    return np.stack([a * c for c in channels], axis=1)


got = dict(
    stereo=mp.loudness(tone(20, -23), RATE),                                                   # the reference of EBU Tech 3341: -23.0 LUFS
    one_side=mp.loudness(tone(20, -23, channels=(1, 0)), RATE),                                # half the power: 3 LU less
    mono=mp.loudness(tone(20, -23)[:, 0], RATE),
    quiet_ends=mp.loudness(np.concatenate([tone(10, -36), tone(40, -23), tone(10, -36)]), RATE),      # the quiet parts are 13 LU under: gated out
    after_silence=mp.loudness(np.concatenate([np.zeros((10 * RATE, 2)), tone(20, -23)]), RATE),       # silence does not count
    other_rate=mp.loudness(tone(20, -23, rate=44100), 44100),
    low=mp.loudness(tone(20, -23, hz=40.0), RATE),                                             # the ear weighs a low hum less
)
print('loudness:', {k: round(v, 2) for k, v in got.items()}, flush=True)
for k in ('stereo', 'quiet_ends', 'after_silence', 'other_rate'):
    assert abs(got[k] + 23.0) < 0.1, (k, got[k])
assert abs(got['one_side'] + 26.0) < 0.1 and abs(got['mono'] + 26.0) < 0.1 and got['low'] < -28.0, got
assert mp.loudness(tone(.3, -23), RATE) is None and mp.loudness(np.zeros((RATE, 2)), RATE) is None
assert abs(mp.numbers(tone(20, -23), RATE)['lufs'] + 23.0) <= 0.05

# ---------------------------------------------------------------- 3. the copies of the taps say the same
for x in (noise, np.stack([sine, square * fade], axis=1), clipped[:, None] * fade[:, None]):
    a, at = qc_sound.true_peak(x.astype(np.float32))
    b, bt = mp.peak_at(x.astype(np.float32))
    assert abs(a - mp.db(b)) < 1e-9 and at == bt, (a, mp.db(b), at, bt)
kit = tree / 'kit' / 'soundcheck.py'                # the measuring program for a scene's own sound, where the tree has one
if kit.is_file():
    spec = importlib.util.spec_from_file_location('kit_soundcheck', kit)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    assert callable(getattr(sc, 'measure', None)), 'kit/soundcheck.py has no measure(x, rate): masterpeak.py cannot be held against it'
    for x in (noise, tone(20, -23) + .05 * rng.standard_normal((20 * RATE, 2)), np.stack([sine, square * fade], axis=1)):
        theirs, mine = sc.measure(x, RATE), mp.numbers(x, RATE)
        assert abs(theirs['true_peak_db'] - mp.true_peak(x, RATE)) < 0.005, (theirs, mine)       # (they differed by less than 0.000001)
        assert (theirs['lufs'] is None) == (mine['lufs'] is None) and (theirs['lufs'] is None or abs(theirs['lufs'] - mp.loudness(x, RATE)) < 0.005), (theirs, mine)
    print('kit/soundcheck.py reads the same true peak and the same loudness', flush=True)
else:
    print('no kit/soundcheck.py in this tree: nothing to hold against it', flush=True)

# ---------------------------------------------------------------- 4. the check of finished films: a kind of its own, off without a ceiling
T = dict(qc.DEFAULTS)
x = (np.stack([sine, sine], axis=1) * .98).astype(np.float32)        # samples at -3.2 dBFS, the sound at -0.18 dBTP
plain, facts = qc_sound.analyse(x, RATE, T)
assert 'true_peak_dbtp' not in facts and not [f for f in plain if f['kind'] == 'sound_true_peak'], (plain, facts)
found, facts2 = qc_sound.analyse(x, RATE, dict(T, ceiling_dbtp=-1.0))
tp = [f for f in found if f['kind'] == 'sound_true_peak']
assert len(tp) == 1 and tp[0]['severity'] == 'review' and abs(tp[0]['measure']['true_peak_dbtp'] + 0.18) < 0.03 and abs(tp[0]['measure']['over_db'] - 0.82) < 0.03, tp
assert [f for f in found if f['kind'] != 'sound_true_peak'] == plain and {k: v for k, v in facts2.items() if k != 'true_peak_dbtp'} == facts, 'nothing else changes'
under, _ = qc_sound.analyse(x * .5, RATE, dict(T, ceiling_dbtp=-1.0))
assert not [f for f in under if f['kind'] == 'sound_true_peak']
# the threshold: none by default; a run that measures its masters hands its ceiling to the check; --set and qc_set can
tmp = Path(tempfile.mkdtemp(prefix='deliver_peak-'))
(tmp / 'film').mkdir()


def thresholds(cfg, sets=None, config=None):
    (tmp / 'config.json').write_text(json.dumps(cfg))
    return qc.thresholds(argparse.Namespace(config=config, use='film', source=str(tmp / 'film'), set=sets))


assert thresholds({}) == qc.DEFAULTS and thresholds(dict(master_peak='off', master_ceiling_dbtp=-2.0)) == qc.DEFAULTS
assert thresholds(dict(master_peak='report')) == dict(qc.DEFAULTS, ceiling_dbtp=-1.0)
assert thresholds(dict(master_peak='fix', master_ceiling_dbtp=-2)) == dict(qc.DEFAULTS, ceiling_dbtp=-2.0)
assert thresholds(dict(master_peak='fix', qc_set=dict(ceiling_dbtp=-3, clip_run=5))) == dict(qc.DEFAULTS, ceiling_dbtp=-3.0, clip_run=5)
assert thresholds({}, sets=['ceiling_dbtp=-0.5']) == dict(qc.DEFAULTS, ceiling_dbtp=-0.5)
try:
    thresholds({}, sets=['ceiling=-1'])
except SystemExit as e:
    assert 'unknown threshold' in str(e) and 'ceiling_dbtp' in str(e), e
else:
    raise AssertionError('an unknown threshold was taken')
print('deliver_peak ok: true peak of a sine, a square and a clipped note; loudness of seven sounds; the copies agree; the check names a master over its ceiling')
