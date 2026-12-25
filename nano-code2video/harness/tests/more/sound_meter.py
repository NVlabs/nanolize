# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The meter of kit/soundcheck.py against known answers: sines, steps of level that the gates must cut, pink noise
against a plain second computation, peaks between the samples, and twenty signals a second, independent meter was
run on (dev/astra/meter: only its formulas and its numbers are here, not its code).

    python sound_meter.py TREE        exit 0 = pass
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import soundcheck as sc  # noqa: E402

bad = []


def want(name, got, exp, tol):
    ok = got is not None and abs(got - exp) <= tol
    print('%-64s %10s  expected %9.3f +-%-5g %s' % (name, 'none' if got is None else '%.4f' % got, exp, tol, 'ok' if ok else 'FAIL'))
    if not ok:
        bad.append(name)


def true(name, cond, note=''):
    print('%-64s %s %s' % (name, 'ok' if cond else 'FAIL', note))
    if not cond:
        bad.append(name)


# ---- the signals of the second meter: formulas as its reference gives them
def s(f, db, sec, phase=0, fs=48000):
    t = np.arange(round(fs * sec)) / fs
    return 10. ** (db / 20) * np.sin(2 * np.pi * f * t + np.deg2rad(phase))


def lr(x):
    return np.column_stack((x, x))


def steps(*parts):
    return lr(np.concatenate([s(1000, db, sec) for db, sec in parts]))


def five(levels):
    return s(1000, 0, 20)[:, None] * 10. ** (np.array(levels) / 20)


def fade(x, n=480):
    w = np.linspace(0., 1., n)
    x[:n] *= w
    x[-n:] *= w[::-1]
    return x


def sweep_level():
    t = np.arange(24 * 48000) / 48000
    return lr(s(997, 0, 24) * 10. ** ((-42 + 1.5 * t) / 20))


# (rate, signal, integrated LUFS, loudness range LU with a block every second, true peak dB) as the second meter read them
REF = [
    (48000, lambda: lr(s(997, -23, 20)), -23.0000, 0.0, -22.9912),
    (48000, lambda: s(997, -23, 20), -26.0103, 0.0, -22.9912),
    (48000, lambda: lr(s(997, -23, 5)) * [1, -1], -23.0000, 0.0, -22.9912),
    (48000, lambda: lr(s(1000, -33, 20)), -32.9933, 0.0, -32.9933),
    (48000, lambda: s(60, -18, 8), -24.6012, 0.0, -17.9863),
    (48000, lambda: lr(s(10000, -30, 8)), -26.6491, 0.0, -29.7039),
    (44100, lambda: lr(s(997, -23, 10, fs=44100)), -22.9972, 0.0, -22.9920),
    (96000, lambda: s(18000, -9, 6, fs=96000), -8.6800, 0.0, -8.6805),
    (48000, lambda: five([-28, -28, -24, -30, -30]), -23.0163, 0.0, -23.9933),
    (48000, lambda: s(997, -23, 5)[:, None] * [0, 0, 0, 1, 0], -24.5181, 0.0, -22.9912),
    (48000, lambda: steps((-36, 10), (-23, 60), (-36, 10)), -23.0139, 13.0, -22.9933),
    (48000, lambda: steps((-75, 10), (-36, 10), (-23, 60), (-36, 10), (-75, 10)), -23.0139, 13.0, -22.9933),
    (48000, lambda: steps((-26, 20), (-20, 20), (-26, 20)), -22.9859, 6.0, -19.9933),
    (48000, lambda: steps((-20, 20), (-30, 20)), -22.5897, 10.0, -19.9933),
    (48000, lambda: steps((-50, 20), (-35, 20), (-20, 20), (-35, 20), (-50, 20)), -24.4919, 15.0, -19.9933),
    (48000, sweep_level, -12.7294, 22.5, -5.9926),
    (48000, lambda: np.column_stack((s(63, -15, 7), s(7000, -26, 7))), -19.9936, 0.005, -14.9862),
    (48000, lambda: fade(s(12000, -6, 5, 45)), -5.6617, 0.0097, -5.9548),
    (48000, lambda: fade(s(12000, 3, 5, 45)), 3.3383, 0.0097, 3.0452),
    (48000, lambda: steps((-68, 5), (-57, 5), (-71, 4), (-65, 8), (-60, 4)), -61.0752, 11.0, -56.9933),
]
# Where the level slides all the time, a block every 100 ms (this meter's step) and a block every second (the second
# meter's) read another range from the same rule: both steps are allowed by Tech 3342 (blocks that overlap by two
# thirds or more). Row 16 rises 1.5 dB a second for 24 s: with 211 blocks of which the top 191 pass the gate, the
# ranks round(190 x 0.10) and round(190 x 0.95) are 162 blocks of 0.15 dB apart: 24.3 LU, against 22.5 LU from 22 blocks.
OWN_STEP = {16: 24.3}

print('--- twenty signals of a second meter: integrated loudness, range (a block a second, then this meter\'s step), true peak')
for i, (rate, make, ref_i, ref_lra, ref_tp) in enumerate(REF, 1):
    x = make()
    x = x[:, None] if x.ndim == 1 else x
    w = [1, 1, 1, 1.41, 1.41] if x.shape[1] == 5 else None
    y = sc.Sound(x, rate).weighted()
    want('%2d integrated' % i, sc.loudness(y, rate, w), ref_i, 0.1)
    want('%2d range, a block every second' % i, sc.loudness_range(y, rate, w, hop=1.0), ref_lra, 0.1)
    want('%2d range, a block every 100 ms' % i, sc.loudness_range(y, rate, w), OWN_STEP.get(i, ref_lra), 0.1)
    want('%2d true peak' % i, sc.adb(sc.true_peak(x)), ref_tp, 0.2)
    del x, y

print('--- the K weighting: the coefficients BS.1770 prints for 48 kHz, and the transform against the plain recurrence')
PRINTED = [([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]),
           ([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])]
for (b, a), (pb, pa) in zip(sc.k_filters(48000), PRINTED):
    true('coefficients as printed', np.allclose(b, pb, atol=1e-9) and np.allclose(a, pa, atol=1e-9), '%s %s' % (b, a))


def recur(x):
    """The two filters run over the samples one by one, with the printed numbers: the slow, plain way."""
    for b, a in PRINTED:
        y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
        for v in x.tolist():
            o = b[0] * v + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
        x = np.array(y)
    return x


rng = np.random.default_rng(7)
noise = rng.standard_normal((24000, 1)) * 0.1
true('transform = recurrence on noise', np.abs(sc.Sound(noise).weighted()[:, 0] - recur(noise[:, 0])).max() < 1e-9)

print('--- pink noise, 12 s, two channels of their own: against blocks cut out and gated one by one')


def pink(n, seed, rms):
    f = np.fft.rfftfreq(n, 1 / 48000)
    spec = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    spec[1:] /= np.sqrt(f[1:])
    spec[0] = 0
    x = np.fft.irfft(spec, n)
    return x * rms / np.sqrt((x * x).mean())


pn = np.column_stack((pink(576000, 7, .05), pink(576000, 8, .05)))
yk = np.column_stack((recur(pn[:, 0]), recur(pn[:, 1])))


def plain(y, size, hop, rel):
    z = np.array([(y[i:i + size] ** 2).mean(axis=0).sum() for i in range(0, len(y) - size + 1, hop)])
    l = -0.691 + 10 * np.log10(z)
    z = z[l > -70]
    return z[-0.691 + 10 * np.log10(z) > -0.691 + 10 * np.log10(z.mean()) - rel]


z = plain(yk, 19200, 4800, 10)
ys = sc.Sound(pn).weighted()
want('pink noise, integrated', sc.loudness(ys), -0.691 + 10 * np.log10(z.mean()), 0.001)
z = np.sort(plain(yk, 144000, 4800, 20))
lra = 10 * np.log10(z[int(np.floor((len(z) - 1) * .95 + .5))] / z[int(np.floor((len(z) - 1) * .10 + .5))])
want('pink noise, range', sc.loudness_range(ys), lra, 0.001)
true('pink noise reads about -24 LUFS', -24.6 < sc.loudness(ys) < -23.7, '%.3f' % sc.loudness(ys))     # two channels of rms .05: -26 dB each, +3 for two, little weight

print('--- peaks between the samples: sines of half full scale whose samples miss the crest')
for f, ph in ((12000, 0), (12000, 45), (8000, 60), (6000, 67.5)):
    x = fade(s(f, 20 * np.log10(.5), .5, ph))[:, None]
    want('true peak %5d Hz at %4.1f deg (samples reach %.2f dB)' % (f, ph, sc.adb(np.abs(x).max())), sc.adb(sc.true_peak(x)), -6.0206, 0.1)
x = np.zeros((4800, 2))
x[-1, 1] = -0.5
want('a lone last sample on the right keeps its peak', sc.adb(sc.true_peak(x)), -6.0206, 0.05)

print('--- the signals of a third hand (the pathfinder\'s recipes): 1 kHz, the level is the peak of each channel')
one = s(1000, -23, 6)
for name, x, exp in (('both channels', lr(one), -22.9936), ('left only', np.column_stack((one, 0 * one)), -26.0039),
                     ('right turned over', np.column_stack((one, -one)), -22.9936)):
    want('6 s at -23, %s: integrated' % name, sc.loudness(sc.Sound(x).weighted()), exp, 0.1)
y = sc.Sound(steps((-90, 4), (-52, 4), (-23, 8), (-52, 4), (-90, 4))).weighted()
want('gated steps -90 -52 -23 -52 -90: integrated', sc.loudness(y), -23.1533, 0.1)
# the recipe takes its hundredths on a straight line between two ranks and reads 6.97 and 4.76 here (ffmpeg: 7.0);
# this meter takes the value at the nearest rank, as the listing in EBU Tech 3342 does: the two differ by less than
# a step between two neighbouring blocks of this signal
want('gated steps: range, a block every 100 ms', sc.loudness_range(y), 6.97, 0.5)
want('gated steps: range, a block a second', sc.loudness_range(y, hop=1.0), 4.76, 1.0)
y = sc.Sound(steps((-30, 10), (-20, 10), (-26, 10), (-30, 10))).weighted()
want('four steps of 10 s: integrated', sc.loudness(y), -24.3732, 0.1)
want('four steps of 10 s: range, a block every 100 ms', sc.loudness_range(y), 10.0011, 0.1)
want('four steps of 10 s: range, a block a second', sc.loudness_range(y, hop=1.0), 10.0011, 0.1)
for f in (12000, 20000):
    x = s(f, 20 * np.log10(.95), 1, 45)[:, None]
    hard = sc.adb(sc.true_peak(x))                       # a sine that starts and ends at once swings out at both ends: more than its crest
    x = fade(x[:, 0])[:, None]
    want('true peak of %d Hz at 0.95, faded in and out (samples reach %.2f dB)' % (f, sc.adb(np.abs(x).max())), sc.adb(sc.true_peak(x)), -0.4455, 0.1)
    true('... and cut off hard at both ends it reads higher, never lower', hard >= sc.adb(sc.true_peak(x)) - 1e-9, '%.4f' % hard)
m = sc.measure(lr(one))
true('measure() gives the same numbers in one call', abs(m['lufs'] - sc.loudness(sc.Sound(lr(one)).weighted())) < 1e-9 and abs(m['peak_db'] + 23) < .01
     and abs(m['true_peak_db'] + 23) < .05 and m['lra'] is not None and abs(m['lra']) < .01, m)

print('--- what does not exist is null')
short = lr(s(1000, -20, .25))
true('a quarter second has no loudness and no range', sc.loudness(sc.Sound(short).weighted()) is None and sc.loudness_range(sc.Sound(short).weighted()) is None)
true('silence has none either', sc.loudness(np.zeros((96000, 2))) is None and sc.loudness_range(np.zeros((192000, 2))) is None)

print('--- through files: 1 kHz at -23 dB on both channels must read -23.0 LUFS')
tmp = Path(tempfile.mkdtemp())
out = tmp / 'out'
sc.save(out / 'ambience.wav', lr(s(1000, -23, 20)))
rep = sc.check(out, frames=480)
want('file, integrated', rep['mix']['lufs'], -23.0, 0.1)
want('file, peak', rep['mix']['peak_db'], -23.0, 0.05)
want('file, true peak', rep['mix']['true_peak_db'], -23.0, 0.1)
want('file, range', rep['mix']['lra'], 0.0, 0.05)
true('file, length to the sample', rep['format']['samples'] == 960000 and not any('pairs of samples' in f for f in rep['failures']), str(rep['failures']))
rep = sc.check(out, frames=481)
true('one frame more is said', any('needs 962000 (-2000)' in f for f in rep['failures']), str(rep['failures']))
sc.save(out / 'ambience.wav', np.zeros((12000, 2)))
rep = sc.check(out, frames=6)
text = json.dumps(rep, allow_nan=False)
true('a silent quarter second: nulls, no NaN, and it is said', rep['mix']['lufs'] is None and rep['mix']['lra'] is None and 'the mix is silent' in rep['findings'], text[:200])

print('--- bands, left against right, second by second')
t = np.arange(96000) / 48000
low, high = .2 * np.sin(2 * np.pi * 100 * t), .1 * np.sin(2 * np.pi * 5000 * t)
x = np.column_stack((low + high, low - high))
x[48000:] = 0
sc.save(out / 'ambience.wav', x)
m = sc.check(out, frames=48)['mix']
band = {b['band']: b for b in m['bands']}
want('100 Hz on both sides alike', band['low']['correlation'], 1.0, 0.01)
want('5 kHz on both sides opposed', band['high']['correlation'], -1.0, 0.01)
want('overall', m['correlation'], 0.6, 0.01)
want('share of the low band', band['low']['share'], 0.8, 0.01)
want('level of the low band (half the time)', band['low']['db'], 10 * np.log10(.02 / 2), 0.1)
want('first second', m['level_db'][0], 10 * np.log10(.025), 0.1)
true('second second is empty', m['level_db'][1] < -150, str(m['level_db']))

print('FAILED: %s' % bad if bad else 'all ok')
sys.exit(1 if bad else 0)
