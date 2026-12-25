#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure the sound of a scene, because nobody can listen to it. numpy and the standard library only.

    P=~/blender/4.5/python/bin/python3.11
    $P ~/kit/soundcheck.py [out] [--picture in/picture.json | --frames N] [--events FILE] [--data DIR]
                           [--targets JSON] [--window MS] [--hear DB] [--json FILE] [--sheets DIR]
    $P ~/kit/soundcheck.py twice out/sound.py        run the program two times from nothing and compare the bytes

reads   out/ambience.wav          the mix: 48 kHz, stereo, 16 bit, 2000 pairs of samples for each frame of picture
        out/SOUND.json            the track list (below)
        out/stems/NN_<name>.wav   the tracks, each as long as the mix (one channel is heard in the middle)
        in/events.jsonl           what happens in the picture and when, one JSON object a line, on the scene's clock
                                  (t = 0 is the start of the first frame): {"t": seconds, "kind": "<word>",
                                  "side": -1 left .. +1 right, "strength": 0..1, "until": seconds, "id": ...}
        in/data/channels.npz      the data the picture moves by, where the scene has it (`rate`, `t0`, `c_<name>`)
writes  out/check.json and prints it in short: what cannot be used (`failures`) and what is not as it should be
        (`findings`), one plain sentence each.

SOUND.json (version 1), written by the program that makes the sound:

    {"version": 1, "program": "sound.py", "mix": "ambience.wav", "inputs": {"<file>": "<sha256>", ...},
     "limiter": null,                     or {"name": "follower", "ceiling": 23197, "release_s": 0.12}
     "tracks": [{"file": "stems/01_motor.wav", "name": "motor", "what": "the hoist motor, heard from the cab",
                 "kind": "continuous",    or "events": the track answers events with onsets
                 "from": ["speed"],       the data channels its level and tone follow, or the kinds of events,
                                          or the tables of impacts it is made from (kit/soundgrain.py)
                 "gain": 0.8,             its share of the mix
                 "peak_db": -9.1,         optional: the peak of the file, checked when given
                 "tail_s": 0.5,           optional: how long an event of its kinds rings (default 0.5 s)
                 "period_s": 1.5,         optional: a period the source really has (a wheel's turn), not a loop
                 "line": {"channel": "speed", "hz_per_unit": 2.5, "harmonics": 3},
                                          optional: the pitch of this track is the channel's value times the
                                          factor (plus "offset_hz"); the sheets draw that line over the track
                 "when": {"season": ["winter"]}}]}
                                          optional: the track belongs to the mix only for these values of the
                                          scene's settings (absent: always). Then SOUND.json also carries
                                          "settings": {"season": "winter"}, the values this mix was made for

The mix is exactly this and nothing else: rint(sum of gain x track) on the 16 bit integers as stored, the tracks
in the order of the list, in float64. One limiter may sit between that sum and the rint, "follower": both channels
get the gain min(1, ceiling / env), env = max(|L|, |R|, env of the sample before x exp(-1 / (48000 release_s))),
env starting at 0, `ceiling` in steps of 16 bit (`steps(-3)` gives the steps of -3 dB). A sum outside 16 bit is a
failure, never clipped. `deliver` writes tracks, mix and SOUND.json this way; the check builds the mix again from
the tracks and compares every sample. Where tracks carry `when`, the sum is over the tracks that belong to the
`settings` of SOUND.json; `mix_again(folder, settings={...})` gives the mix for other values from the same tracks.

With --sheets DIR the check also draws what it measured, for judges who cannot hear (kit/soundsheet.py).

What cannot be used (failures): a wrong format or length, a listed file that is missing, a sum that is not the
mix, two runs that differ. Everything else is measured and reported, with a sentence where it is plainly not as
it should be (findings):

- peak of the samples and true peak (the points between the samples too, four to a sample, the ends included);
- integrated loudness as ITU-R BS.1770-4 (K weighting, blocks of 400 ms every 100 ms, gates at -70 LUFS and 10 LU
  under what passed) and loudness range as EBU Tech 3342 (blocks of 3 s every 100 ms, gates at -70 LUFS and 20 LU
  under, from the value at rank round((n-1) 0.10) to the one at round((n-1) 0.95)). The filters are this file's
  own (`k_filters`). A value that does not exist (a sound too short, silence) is null;
- the spectrum in six bands, how alike left and right are (overall and per band), the level of every second;
- per track: silent or not, its loudest second against the mix in that second (a track that is `--hear` dB under
  the mix even there cannot be heard), a copy of another track, material that comes again after a lag that is no
  period of its source (a loop), and for a continuous track how its level goes with the channels it names;
- per track made from events and per kind (events before the first frame or after the last are left out and
  counted in `events.outside_count`): each event matched to one onset of the track within the window (20 ms),
  no onset used twice; the lags with their sign, the events without an onset, the onsets without an event, and the
  share of the track's energy that lies outside the times its events allow. An onset is a rise of 6 dB against the
  20 ms before it. Tables with numbers, not a verdict;
- the same grain used twice: exact repeats of the 40 ms after each matched onset, plus shifted comparisons
  over at most 256 grains per track (grains compared and eligible counts are reported).
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

RATE = 48000
PER_FRAME = 2000                  # pairs of samples under one frame of picture, at 24 frames a second
FULL = 32768.0                    # a 16 bit sample divided by this is in -1..1
SILENT_DB = -70.0                 # a file that never reaches this peak is silent
HOP = 48                          # samples in one step of an envelope: 1 ms
BANDS = [('sub', 20, 60), ('low', 60, 250), ('low mid', 250, 1000), ('mid', 1000, 4000), ('high', 4000, 12000),
         ('air', 12000, 24000)]
LIMITER = 'follower'              # the name of the one limiter the check can build again
LRA_HOP = 0.1


def adb(v):
    """An amplitude in dB (full scale is 0)."""
    return float(20 * np.log10(max(float(v), 1e-9)))


def pdb(p):
    """A power (mean square) in dB."""
    return float(10 * np.log10(max(float(p), 1e-18)))


def r2(v, n=2):
    """A number for the report: rounded, and null where there is none."""
    return None if v is None or v != v or abs(v) == float('inf') else round(float(v), n)


def steps(db):
    """A level in dB as steps of 16 bit (for the limiter's ceiling)."""
    return float(FULL * 10 ** (db / 20.0))


def sha(path):
    h = hashlib.sha256()                              # block by block: a data file of some hundred megabytes is not read into memory for its digest
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


# ---------------------------------------------------------------- files
def read_wav(path):
    """(the stored 16 bit integers as an array (pairs, channels), or None when the file is not whole 16 bit sound;
    what the file says of itself)."""
    with wave.open(str(path), 'rb') as w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    info = dict(rate=rate, channels=ch, bits=8 * width, samples=n)
    if width != 2 or not n or len(raw) != n * ch * 2:
        if width == 2 and len(raw) != n * ch * 2:
            info['holds'] = len(raw) // (2 * max(ch, 1))             # the header says more than the file has
        return None, info
    return np.frombuffer(raw, '<i2').reshape(-1, ch), info


def write_ints(path, q):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(q.shape[1])
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.ascontiguousarray(q, '<i2').tobytes())


def save(path, x):
    """Write samples in -1..1 (shape (n,) or (n, channels)) as a 16 bit file and return the integers written:
    1.0 is the step 32767, each sample goes to the nearest step, nothing is added. The same samples always give the
    same bytes. Samples outside -1..1 are an error."""
    x = np.asarray(x, np.float64)
    x = x[:, None] if x.ndim == 1 else x
    if not np.isfinite(x).all():
        raise ValueError('%s: samples must be finite' % Path(path).name)
    if x.size and float(np.abs(x).max()) > 1.0:
        raise ValueError('%s: samples reach %.3f, outside -1..1' % (Path(path).name, float(np.abs(x).max())))
    q = np.rint(x * 32767.0).astype('<i2')
    write_ints(path, q)
    return q


def stereo(q):
    """One channel is heard in the middle: on both sides alike."""
    q = np.asarray(q)
    q = q[:, None] if q.ndim == 1 else q
    return np.repeat(q, 2, axis=1) if q.shape[1] == 1 else q[:, :2]


def limit(total, ceiling, release_s, rate=RATE):
    """The one limiter that may sit between the tracks and the mix ("follower"). total: the sum in steps of 16 bit,
    (pairs, 2). The loop is the rule as it is written down; the check runs these same lines."""
    return total * limiter_gain(total, ceiling, release_s, rate)


def limiter_gain(total, ceiling, release_s, rate=RATE):
    """The common stereo gain, so a contribution can be measured at the level actually heard."""
    a = math.exp(-1.0 / (rate * float(release_s)))
    env, e = [], 0.0
    for p in np.abs(total).max(axis=1).tolist():
        e *= a
        if p > e:
            e = p
        env.append(e)
    env = np.array(env)
    return np.where(env > ceiling, ceiling / np.maximum(env, 1e-300), 1.0)[:, None]


def total_of(tracks, gains, limiter=None):
    """The sum of stored tracks times their gains, in steps of 16 bit and not yet rounded, through the limiter if
    there is one. The tracks are added in the order given."""
    total = np.zeros((len(tracks[0]), 2))
    for q, g in zip(tracks, gains):
        total += float(g) * stereo(q)
    if limiter:
        total = limit(total, float(limiter['ceiling']), float(limiter['release_s']))
    return total


def mix_of(tracks, gains, limiter=None):
    """The mix of stored tracks, before it is written: rint(sum of gain x track), through the limiter if there is one."""
    return np.rint(total_of(tracks, gains, limiter))


def known_limiter(limiter):
    """Is this the one limiter that can be built again (or none at all)?"""
    return not limiter or (isinstance(limiter, dict) and limiter.get('name', LIMITER) == LIMITER and number(limiter.get('ceiling'))
                           and number(limiter.get('release_s')) and limiter['ceiling'] > 0 and limiter['release_s'] > 0)


def belongs(track, settings):
    """Is a track part of the mix for these values of the scene's settings? Its `when` names, for each setting it
    depends on, the values it belongs to; a track without `when` always belongs. A setting the values do not
    have counts as another value: the track is left out."""
    w = track.get('when')
    if not isinstance(w, dict) or not w:
        return True
    return all(k in (settings or {}) and settings[k] in (v if isinstance(v, list) else [v]) for k, v in w.items())


def mix_again(folder, gain_db=0.0, dst=None, settings=None, mute=()):
    """The mix of a delivered sound made again at another level, from its stored tracks: `folder` holds SOUND.json
    and the tracks it lists (RUN/sound, or a folder with the track files beside SOUND.json). The sum is the one of
    the mix (gain x track in the order of the list, through the declared limiter), then times 10 ** (gain_db / 20),
    then rounded once. Returns the integers (pairs, 2) and writes them to `dst` when one is given; nothing in
    `folder` is changed. gain_db 0 gives the samples of the mix itself. A result outside 16 bit, a track that cannot
    be read and a limiter that is not the known one are errors (ValueError).
    settings: other values of the scene's settings than the mix was made for ({"season": "winter"}; they are laid
    over the `settings` of SOUND.json). Then the sum is over the tracks that belong to those values (`when`).
    mute: names of tracks (or of their files) that are left out of the sum whatever their `when` says.
    What comes of fewer tracks is the mix THEY would have got: a declared limiter is applied anew to their sum, so
    with a limiter the result is not the film's mix less the tracks that were left out, and its loudness is its own."""
    folder = Path(folder)
    meta = read_json(folder / 'SOUND.json')
    if not meta or not isinstance(meta.get('tracks'), list) or not meta['tracks']:
        raise ValueError('%s has no SOUND.json that lists tracks' % folder)
    if not known_limiter(meta.get('limiter')):
        raise ValueError('SOUND.json declares a limiter that cannot be built again: %s' % json.dumps(meta.get('limiter'))[:120])
    stored, gains = [], []
    values = dict(meta.get('settings') if isinstance(meta.get('settings'), dict) else {}, **(settings or {}))
    for t in meta['tracks']:
        if not belongs(t, values) or t.get('name') in mute or Path(str(t['file'])).name in mute:
            continue
        f = folder / str(t['file'])
        try:
            q, info = read_wav(f if f.is_file() else folder / Path(str(t['file'])).name)
        except (OSError, EOFError, wave.Error) as e:
            raise ValueError('track %s cannot be read (%s)' % (t['file'], str(e) or type(e).__name__))
        if q is None or info['rate'] != RATE or info['channels'] not in (1, 2) or (stored and len(q) != len(stored[0])):
            raise ValueError('track %s is not 48 kHz, 16 bit and as long as the others' % t['file'])
        stored.append(q)
        gains.append(float(t.get('gain', 1.0)))
    if not stored:
        raise ValueError('no track of SOUND.json belongs to the settings %s' % json.dumps(values, sort_keys=True))
    mix = np.rint(total_of(stored, gains, meta.get('limiter') or None) * 10 ** (float(gain_db) / 20.0))
    if not np.isfinite(mix).all():
        raise ValueError('the mix contains non-finite samples')
    if mix.max() > 32767 or mix.min() < -32768:
        raise ValueError('the mix at %+.2f dB leaves 16 bit (%d steps)' % (gain_db, np.abs(mix).max()))
    q = mix.astype('<i2')
    if dst is not None:
        write_ints(dst, q)
    return q


def remix(folder, dst, settings):
    """A folder like `folder` for other values of the scene's settings: the same tracks (copied), their mix for
    those values and a SOUND.json that says so. The check holds for it as for the film's own: its mix is the sum
    of the tracks that belong. Returns what the new SOUND.json says."""
    folder, dst = Path(folder), Path(dst)
    meta = read_json(folder / 'SOUND.json')
    q = mix_again(folder, 0.0, None, settings)
    for t in meta['tracks']:
        src = folder / str(t['file'])
        (dst / str(t['file'])).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src if src.is_file() else folder / Path(str(t['file'])).name, dst / str(t['file']))
    write_ints(dst / 'ambience.wav', q)
    new = dict(meta, settings=dict(meta.get('settings') if isinstance(meta.get('settings'), dict) else {}, **settings), remix_of=sha(folder / 'SOUND.json'))
    (dst / 'SOUND.json').write_text(json.dumps(new, indent=1) + '\n')
    return new


def slug(name):
    return re.sub(r'[^a-z0-9]+', '_', str(name).lower()).strip('_') or 'track'


def deliver(out, tracks, limiter=None, picture='in/picture.json', inputs='in/inputs.json', program='sound.py', settings=None):
    """Write the tracks, their mix and SOUND.json so that the three agree; returns what SOUND.json says.

    tracks: a list of dicts with `name`, `what`, `samples` (an array (n,) or (n, 2) in -1..1), `kind` ("continuous"
    or "events"), `from` (channel names, or kinds of events), and where they apply `gain` (1 if not given), `tail_s`,
    `period_s`, `line` (the pitch a data channel predicts) and `when` (the setting values the track belongs to).
    limiter: None, or {"ceiling_db": -3, "release_s": 0.12} (or "ceiling" in steps). A track that is not the
    picture's length, and a mix that leaves 16 bit, are errors: nothing is cut or clipped silently.
    settings: the values of the scene's settings this mix is for (default: the ones in the picture file). The mix
    is the sum of the tracks that belong to them; every track is written, so that another mix can be made later."""
    out = Path(out)
    pic = read_json(picture) or {}
    want = pic.get('frames') * PER_FRAME if isinstance(pic.get('frames'), int) else None
    if (out / 'stems').is_dir():
        shutil.rmtree(out / 'stems')                # tracks of an earlier run under other names would be strays
    stored, gains, rows = [], [], []
    for i, t in enumerate(tracks):
        rel = 'stems/%02d_%s.wav' % (i + 1, slug(t['name']))
        q = save(out / rel, t['samples'])
        if want is not None and len(q) != want:
            raise ValueError('track %s has %d pairs of samples, the picture has %d' % (t['name'], len(q), want))
        stored.append(q)
        gains.append(float(t.get('gain', 1.0)))
        row = dict(file=rel, name=str(t['name']), what=str(t.get('what', '')), kind=t.get('kind', 'continuous'),
                   gain=gains[-1], peak_db=round(adb(np.abs(q.astype(np.int32)).max() / FULL), 2))
        row['from'] = list(t.get('from') or [])
        row.update({k: t[k] for k in ('tail_s', 'period_s', 'line', 'when') if t.get(k) is not None})
        if pic.get('foley') and 'foley' in t:
            row['foley'] = t['foley']
        rows.append(row)
    if not stored:
        raise ValueError('no tracks')
    values = settings if settings is not None else pic.get('settings') if isinstance(pic.get('settings'), dict) else None
    tagged = values is not None or any(r.get('when') for r in rows)
    part = [i for i, r in enumerate(rows) if belongs(r, values or {})]
    if not part:
        raise ValueError('no track belongs to the settings %s' % json.dumps(values or {}, sort_keys=True))
    lim = None
    if limiter is not None:
        ceiling = limiter['ceiling'] if limiter.get('ceiling') is not None else steps(limiter.get('ceiling_db', -3.0))
        lim = dict(name=LIMITER, ceiling=float(ceiling), release_s=float(limiter.get('release_s', 0.12)))
    mix = mix_of([stored[i] for i in part], [gains[i] for i in part], lim)
    if not np.isfinite(mix).all():
        raise ValueError('the mix contains non-finite samples')
    if mix.size and (mix.max() > 32767 or mix.min() < -32768):
        at = int(np.abs(mix).max(axis=1).argmax())
        raise ValueError('the mix leaves 16 bit: %d steps at %.3f s. Lower the gains or declare the limiter' % (np.abs(mix).max(), at / RATE))
    write_ints(out / 'ambience.wav', mix.astype('<i2'))
    meta = dict(version=1, program=program, mix='ambience.wav', rate=RATE, samples=len(mix), seconds=len(mix) / RATE,
                inputs=read_json(inputs) or {}, limiter=lim, tracks=rows)
    if tagged:                                      # only a sound with tracks for settings says which values its mix is for
        meta['settings'] = dict(values or {})
    (out / 'SOUND.json').write_text(json.dumps(meta, indent=1) + '\n')
    return meta


# ---------------------------------------------------------------- the meter
def fftlen(n):
    """The next length at or above n whose only factors are 2, 3 and 5: transforms of such lengths are fast."""
    n = int(n)
    best = 1 << max(n - 1, 1).bit_length()
    p5 = 1
    while p5 < best:
        p3 = p5
        while p3 < best:
            m = p3
            while m < n:
                m *= 2
            best = min(best, m)
            p3 *= 3
        p5 *= 5
    return best


def k_filters(rate=RATE):
    """The two filters of the K weighting, each as (b, a): a shelf that lifts the highs by 4 dB and a high-pass at
    38 Hz. BS.1770 prints their coefficients for 48 kHz; these formulas give those numbers at 48 kHz and the same
    curve at any other rate."""
    k = np.tan(np.pi * 1681.974450955533 / rate)
    vh = 10 ** (3.999843853973347 / 20)
    vb = vh ** 0.4996667741545416
    q = 0.7071752369554196
    a0 = 1 + k / q + k * k
    shelf = ([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0],
             [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    k = np.tan(np.pi * 38.13547087602444 / rate)
    q = 0.5003270373238773
    a0 = 1 + k / q + k * k
    return [shelf, ([1.0, -2.0, 1.0], [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])]


def k_curve(m, rate=RATE):
    """What the K weighting does to each bin of a transform of length m."""
    z = np.exp(-2j * np.pi * np.arange(m // 2 + 1) / m)               # one sample of delay, at each bin
    h = np.ones(len(z), complex)
    for b, a in k_filters(rate):
        h *= (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return h


class Sound:
    """The samples of one sound (pairs, channels) in -1..1 with what the measures share: the transform is taken once.
    The transform is longer than the sound by half its length and at least a second, so that a filter's tail and
    the sound laid over itself at a lag both end in the padding, not back at the start."""

    def __init__(self, x, rate=RATE):
        self.x, self.rate, self.n = x, rate, len(x)
        self.m = fftlen(self.n + max(rate, self.n // 2))
        self.X = np.fft.rfft(x, self.m, axis=0)

    def weighted(self):
        """The samples as the ear weighs them (K weighting). The filters are applied to the transform: with the
        padding this is the same as running them over the samples from rest."""
        return np.fft.irfft(self.X * k_curve(self.m, self.rate)[:, None], self.m, axis=0)[:self.n]

    def power(self):
        """Power of each channel at each sample. Plain squares: nothing of a sound shows before it starts, so an
        onset is found at its own sample."""
        return self.x ** 2


def block_power(y, size, hop, weights=None):
    """Mean square of each block of `size` samples, every `hop` samples, the channels added (each times its weight:
    BS.1770 counts the two surround channels of a five-channel sound 1.41 times; left, right and centre once)."""
    if len(y) < size:
        return np.zeros(0)
    p = (y * y).sum(axis=1) if weights is None else (y * y) @ np.asarray(weights, float)
    c = np.concatenate([[0.0], np.cumsum(p)])
    at = np.arange(0, len(y) - size + 1, hop)
    return (c[at + size] - c[at]) / size


def lufs(z):
    return -0.691 + 10 * np.log10(np.maximum(z, 1e-15))


def loudness(y, rate=RATE, weights=None):
    """Integrated loudness in LUFS of K-weighted samples: blocks of 400 ms every 100 ms; blocks under -70 LUFS do
    not count, nor those more than 10 LU under the level of the ones that do. None when nothing passes."""
    z = block_power(y, int(round(.4 * rate)), int(round(.1 * rate)), weights)
    z = z[lufs(z) > -70.0]
    if not len(z):
        return None
    z = z[lufs(z) > lufs(z.mean()) - 10.0]
    return float(lufs(z.mean()))


def loudness_range(y, rate=RATE, weights=None, hop=LRA_HOP):
    """Loudness range in LU (EBU Tech 3342): blocks of 3 s, gates at -70 LUFS and 20 LU under the level of what
    passed, then from the 10th to the 95th hundredth of what is left (the value at rank round((n-1) p)). Tech 3342
    asks that the blocks overlap by two thirds or more and leaves the step open: here a block every 100 ms, because
    a scene is short and a block every second would leave ten values to take hundredths of. hop=1.0 gives the
    coarser reading some meters use; the two differ where the level slides all the time."""
    z = block_power(y, 3 * int(rate), int(round(hop * rate)), weights)
    z = z[lufs(z) > -70.0]
    if not len(z):
        return None
    z = np.sort(z[lufs(z) > lufs(z.mean()) - 20.0])
    pick = lambda p: z[int(np.floor((len(z) - 1) * p + .5))]
    return float(lufs(pick(.95)) - lufs(pick(.10)))


def true_peak(x, over=4, half=24):
    """The largest magnitude the sound reaches, between its samples too: the points between are made with a
    windowed sinc, `over` to a sample, on every channel, the ends of the sound included. An estimate: right to
    about 0.1 dB up to 21 kHz at 48 kHz. Never under the peak of the samples themselves."""
    peak = float(np.abs(x).max()) if x.size else 0.0
    k = np.arange(-half, half + 1)
    for p in range(1, over):
        t = k + p / over
        h = np.sinc(t) * np.i0(8.0 * np.sqrt(np.maximum(0.0, 1 - (t / (half + 1)) ** 2))) / np.i0(8.0)
        h /= h.sum()
        for c in range(x.shape[1]):
            peak = max(peak, float(np.abs(np.convolve(x[:, c], h)).max()))
    return peak


def measure(x, rate=RATE):
    """The level of a sound in one call, for whoever has samples and no folder of this kit's: x in -1..1, shape
    (n,) or (n, channels). Peak of the samples and true peak in dB (0 is full scale), integrated loudness in LUFS,
    loudness range in LU; None where a value does not exist (too short, silence). Not rounded. The same routines
    the check of a scene's sound uses."""
    x = np.asarray(x, np.float64)
    x = x[:, None] if x.ndim == 1 else x
    if not x.size:
        return dict(peak_db=None, true_peak_db=None, lufs=None, lra=None)
    peak = float(np.abs(x).max())
    y = Sound(x, rate).weighted()
    return dict(peak_db=adb(peak) if peak > 0 else None, true_peak_db=adb(true_peak(x)) if peak > 0 else None,
                lufs=loudness(y, rate), lra=loudness_range(y, rate))


def seconds_power(y, rate=RATE):
    """Mean square of every second (the channels added); the last second may be a part of one."""
    n = len(y)
    c = np.concatenate([[0.0], np.cumsum((y * y).sum(axis=1))])
    edge = np.minimum(np.arange(int(np.ceil(n / rate)) + 1) * rate, n)
    return (c[edge[1:]] - c[edge[:-1]]) / np.maximum(edge[1:] - edge[:-1], 1)


def alike(a, b):
    """How alike two rows of samples are: 1 the same, 0 unrelated, -1 the same turned over. None if one is empty."""
    e = float(np.dot(a, a)) * float(np.dot(b, b))
    return float(np.dot(a, b) / np.sqrt(e)) if e > 0 else None


def band_rows(s):
    """Per band: its level (mean square of both channels, dB), its share of the energy above 20 Hz, and how alike
    left and right are in it (null where one side has nothing there)."""
    f = np.fft.rfftfreq(s.m, 1 / s.rate)
    p = np.abs(s.X) ** 2
    cross = (s.X[:, 0] * np.conj(s.X[:, 1])).real
    total = p[f >= 20].sum()
    rows = []
    for name, lo, hi in BANDS:
        w = (f >= lo) & (f < hi)
        e = p[w].sum(axis=0)
        rows.append(dict(band=name, hz=[lo, hi], db=r2(pdb(e.sum() / (s.m * s.n))),
                         share=r2(e.sum() / total, 4) if total > 0 else None,
                         correlation=r2(cross[w].sum() / np.sqrt(e[0] * e[1]), 3) if e[0] > 0 and e[1] > 0 else None))
    return rows


def repeat_of(s, period=None, least=0.25):
    """Does the sound come again after a lag? The lag of `least` seconds or more, up to half the length, at which the
    sound is most like itself, and how alike (1: the same samples again). `near` is the most it is like itself at
    lags from a quarter of `least` up to `least`: a hum or a tone is like itself at every lag and is no loop, so
    `loop` is true only where the far lag stands out. Lags that are multiples of `period` are not looked at."""
    hi = min(s.n // 2, s.m - s.n)
    lo = int(least * s.rate)
    c = np.concatenate([[0.0], np.cumsum((s.x * s.x).sum(axis=1))])
    if hi <= lo + 1 or c[s.n] <= 0:
        return None
    ac = np.fft.irfft((np.abs(s.X) ** 2).sum(axis=1), s.m)[:hi + 1]
    lag = np.arange(hi + 1)
    energy = np.sqrt(c[s.n - lag] * (c[s.n] - c[lag]))                 # of the two parts that lie over each other
    r = np.where(energy > 1e-9 * c[s.n], ac / np.maximum(energy, 1e-30), 0.0)
    near = float(r[lo // 4:lo].max())
    far = r.copy()
    far[:lo] = -1
    if period and period > 0:
        k = np.rint(lag / (period * s.rate))
        far[(k >= 1) & (np.abs(lag - k * period * s.rate) <= np.maximum(0.002 * s.rate, 0.01 * lag))] = -1
    i = int(far.argmax())
    return dict(lag_s=r2(i / s.rate, 4), alike=r2(far[i], 3), near=r2(near, 3), loop=bool(far[i] >= 0.5 and far[i] - near >= 0.3))


# ---------------------------------------------------------------- events
def read_events(path, say=None):
    """The events of a file, sorted by time. A line that is not an object with a time and a kind is left out."""
    out, skipped = [], []
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
            t = float(e['t'])
            if isinstance(e.get('kind'), str) and t == t and abs(t) != float('inf'):
                out.append(dict(e, t=t))
                continue
        except (ValueError, TypeError, KeyError):
            pass
        skipped.append(i)
    if skipped and say:
        say('unreadable entries in events.jsonl (%d), first on line %d' % (len(skipped), skipped[0]))
    return sorted(out, key=lambda e: e['t'])


def find_onsets(p, rise_db=6.0, floor_db=-60.0):
    """The samples at which the sound starts. p: power at each sample (both channels added). In steps of 1 ms: the
    2 ms from a step are `rise_db` over the 20 ms before it, and over the floor; then the first sample around that
    step that is over the same line. One onset per 10 ms at most."""
    if not len(p):
        return np.empty(0, dtype=int)
    env = np.add.reduceat(p, np.arange(0, len(p), HOP)) / HOP
    k = len(env)
    c = np.concatenate([[0.0], np.cumsum(env)])
    i = np.arange(k)
    fast = (c[np.minimum(i + 2, k)] - c[i]) / 2
    slow = (c[i] - c[np.maximum(i - 20, 0)]) / 20
    line = np.maximum(slow * 10 ** (rise_db / 10), 10 ** (floor_db / 10))
    hot = fast >= line
    keep, last = [], -10
    for j in np.flatnonzero(hot & ~np.concatenate([[False], hot[:-1]])):
        if j - last >= 10:
            a = max(0, (int(j) - 1) * HOP)
            over = np.flatnonzero(p[a:a + 3 * HOP] >= line[j])
            keep.append(a + int(over[0]) if len(over) else int(j) * HOP)
            last = j
    return np.array(keep, int)


def side_of(e):
    """Where an event is, -1 left .. +1 right, or None when it does not say."""
    v = e.get('side')
    v = {'left': -1.0, 'centre': 0.0, 'center': 0.0, 'right': 1.0}.get(v, v) if isinstance(v, str) else v
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def ranks(v):
    """Midranks, so ties cannot be ordered by the chronology of events."""
    _, inverse, counts = np.unique(v, return_inverse=True, return_counts=True)
    return (counts.cumsum() - (counts + 1) / 2)[inverse]


def goes_with(a, b):
    """How two rows of numbers go together, -1..1 (None when one of them does not change or there are under three)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def match(times, onsets, window):
    """Each event to one onset and each onset to one event at most: the closest pairs first, none further apart
    than the window. times, onsets: in samples. Returns {index of the event: index of the onset}."""
    pairs = []
    for i, t in enumerate(times):
        lo, hi = np.searchsorted(onsets, t - window), np.searchsorted(onsets, t + window, 'right')
        pairs += [(abs(int(onsets[j]) - t), i, j) for j in range(lo, hi)]
    got, used = {}, set()
    for _, i, j in sorted(pairs):
        if i not in got and j not in used:
            got[i] = j
            used.add(j)
    return got


def event_tables(t, evs, window):
    """One track made from events against the events of its kinds: a table per kind, and what the track does where
    no event of its kinds is. An event allows sound from the window before it to `tail_s` (and the window) after
    its end."""
    mine = [e for e in evs if e['kind'] in t['from']]
    times = [int(round(RATE * e['t'])) for e in mine]
    got = match(times, t['onsets'], int(round(window * RATE)))
    env = t['env']
    rows = []
    for i, e in enumerate(mine):
        row = dict(t=r2(e['t'], 4), kind=e['kind'], onset=None, lag_ms=None)
        for k in ('strength', 'id'):
            if e.get(k) is not None:
                row[k] = e[k]
        if side_of(e) is not None:
            row['side'] = side_of(e)
        if i in got:
            o = int(t['onsets'][got[i]])
            part = env[o // HOP:o // HOP + 30]
            l, r = float(part[:, 0].sum()), float(part[:, 1].sum())
            row.update(onset=r2(o / RATE, 4), lag_ms=r2((o - times[i]) * 1000.0 / RATE, 1), level_db=r2(pdb(part.mean(axis=1).max())),
                       heard_side=r2((r - l) / (r + l), 2) if r + l > 0 else None)
        rows.append(row)
    kinds = {}
    for kind in t['from']:
        kr = [r for r in rows if r['kind'] == kind]
        hit = [r for r in kr if r['onset'] is not None]
        lags = [r['lag_ms'] for r in hit]
        sided = [r for r in hit if abs(r.get('side') or 0) > 0.1 and r.get('heard_side') is not None]
        strong = [r for r in hit if isinstance(r.get('strength'), (int, float)) and not isinstance(r.get('strength'), bool)]
        kinds[kind] = dict(events=len(kr), matched=len(hit), missed=[r['t'] for r in kr if r['onset'] is None][:100],
                           lag_ms=dict(median=r2(np.median(lags), 1), worst=r2(max(lags, key=abs), 1)) if lags else None,
                           side_agrees=[sum(1 for r in sided if r['side'] * r['heard_side'] > 0), len(sided)] if sided else None,
                           level_goes_with_strength=r2(goes_with(ranks([r['strength'] for r in strong]), ranks([r['level_db'] for r in strong])), 2)
                           if len(strong) >= 3 else None, with_strength=len(strong), rows=kr[:1000])
    allowed = np.zeros(len(env), bool)
    for e in mine:
        end = e['until'] if isinstance(e.get('until'), (int, float)) and not isinstance(e.get('until'), bool) else e['t']
        allowed[max(0, int((e['t'] - window) * 1000)):max(0, int((max(end, e['t']) + t['tail'] + window) * 1000) + 1)] = True
    p = env.sum(axis=1)
    used = set(got.values())
    extra = [int(o) for j, o in enumerate(t['onsets']) if j not in used]
    stray = [o for o in extra if not allowed[min(o // HOP, len(allowed) - 1)]]
    away = dict(onsets=len(t['onsets']), extra_onsets=len(extra), extra_outside=len(stray),
                first_outside=[r2(o / RATE, 3) for o in stray[:20]],
                energy_outside=r2(p[~allowed].sum() / p.sum(), 4) if p.sum() > 0 else None,
                seconds_outside=r2((~allowed).sum() / 1000.0, 3))
    matched = [int(t['onsets'][j]) for j in got.values()]
    return kinds, away, matched


def same_grains(mono, picks, length=40 * HOP, most=256):
    """The 40 ms after each of the given onsets of a track, compared pair by pair (each pair laid over each other
    within 2 ms): how many pairs are the same sound again (alike above 0.9), and the pair most alike."""
    picks = sorted(set(int(i) for i in picks if i + length <= len(mono)))
    # Keep the quadratic shifted comparison bounded. Include all exact repeats,
    # even in a dense track where only a subset gets the shifted comparison.
    eligible = len(picks)
    extra, duplicate = 0, None
    if eligible > most:
        subset = {picks[int(i)] for i in np.linspace(0, eligible - 1, most)}
        seen = {}
        for i in picks:
            grain = mono[i:i + length]
            if not grain.any():
                continue
            key = hashlib.sha256(grain.tobytes()).digest()
            first, count, sampled = seen.get(key, (i, 0, 0))
            more = count - (sampled if i in subset else 0)
            if more:
                duplicate = (first, i)
                extra += more
            seen[key] = (first, count + 1, sampled + int(i in subset))
        picks = sorted(subset)
    g = np.stack([mono[i:i + length] for i in picks]).astype(np.float64) if len(picks) >= 2 else np.zeros((0, length))
    norm = np.sqrt((g * g).sum(axis=1))
    g, picks, norm = g[norm > 0], [p for p, k in zip(picks, norm > 0) if k], norm[norm > 0]
    if len(picks) < 2 and not extra:
        return None
    G = np.fft.rfft(g, 2 * length, axis=1)
    lags = np.r_[0:2 * HOP + 1, -2 * HOP:0]
    pairs, worst = extra, (1.0, *duplicate) if duplicate else (0.0, None, None)
    for i in range(len(picks) - 1):
        c = np.fft.irfft(G[i] * np.conj(G[i + 1:]), 2 * length, axis=1)[:, lags].max(axis=1) / (norm[i] * norm[i + 1:])
        pairs += int((c > 0.9).sum())
        j = int(c.argmax())
        if c[j] > worst[0]:
            worst = (float(c[j]), picks[i], picks[i + 1 + j])
    return dict(grains=len(picks), eligible=eligible, pairs_alike=pairs,
                most_alike=dict(alike=r2(worst[0], 3), at=[r2(worst[1] / RATE, 3), r2(worst[2] / RATE, 3)]) if worst[1] is not None else None)


# ---------------------------------------------------------------- tracks against data and against each other
def read_data(folder):
    """The channels of a data folder as {name: array}, with their rate and the time of their first value (on the
    scene's clock), and under `tables` the seconds of every impact of each table of impacts it holds
    (kit/soundgrain.py); None when it has neither."""
    out = None
    try:
        z = np.load(str(Path(folder) / 'channels.npz'), allow_pickle=False)
        rate = float(z['rate'])
        t0 = float(z['t0']) if 't0' in z.files else 0.0
        if rate > 0 and t0 == t0:
            out = dict(rate=rate, t0=t0, channels={k[2:]: np.asarray(z[k], float) for k in z.files if k.startswith('c_')})
    except Exception:
        pass
    tabs = {}
    try:
        import soundgrain
        for name in soundgrain.tables(folder):
            tabs[name] = soundgrain.table(folder, name, columns=['t'])[0]['t']
    except Exception:
        pass
    if tabs:
        out = dict(out or dict(rate=1.0, t0=0.0, channels={}), tables=tabs)
    return out


def table_row(p, name, tt, ring=2):
    """How a track's energy goes with a table of impacts, in steps of 100 ms: its level with the number of impacts
    in each step (the square roots of both, -1..1), and what it does in the steps where the table is empty (no
    impact in the step nor in the `ring` steps before it: a grain rings on): the share of its energy that lies
    there, and its level there against its level in the other steps, in dB. p: the track's power for every ms."""
    k = len(p) // 100
    e = p[:k * 100].reshape(k, 100).sum(axis=1)
    tt = tt[np.isfinite(tt)]
    cnt = np.bincount((tt[(tt >= 0) & (tt < k * .1)] * 10).astype(int), minlength=k)[:k]
    near = cnt > 0
    for j in range(1, ring + 1):
        near[j:] |= cnt[:-j] > 0
    there = None
    if near.any() and not near.all() and e[near].mean() > 0:
        there = r2(max(10 * np.log10(max(e[~near].mean(), 1e-30) / e[near].mean()), -120.0), 1)
    return dict(table=name, found=True, impacts=int(len(tt)), with_rate=r2(goes_with(np.sqrt(e), np.sqrt(cnt)), 2),
                empty_s=r2((~near).sum() * .1, 1), energy_where_empty=r2(e[~near].sum() / e.sum(), 4) if e.sum() > 0 else None,
                level_where_empty_db=there)


def follow_rows(env, names, data):
    """How a track's level goes with each data channel it names, in steps of 100 ms: with the channel's value (a
    channel of several numbers: its length) and with how fast the channel changes. A table, not a verdict: which of
    the two a sound should follow depends on what the channel is."""
    p = env.sum(axis=1)
    k = len(p) // 100
    if k < 3:
        return []
    level = np.sqrt(p[:k * 100].reshape(k, 100).mean(axis=1))
    when = (np.arange(k) + .5) * .1
    rows = []
    for name in names:
        if name in (data.get('tables') or {}):          # a table of impacts, not a channel
            rows.append(table_row(p, name, data['tables'][name]))
            continue
        c = data['channels'].get(name)
        if c is None and name.startswith('c_'):
            c = data['channels'].get(name[2:])          # also accept an unambiguous array key
        if c is None or len(c) < 3:
            rows.append(dict(channel=name, found=False))
            continue
        tc = data['t0'] + np.arange(len(c)) / data['rate']
        flat = c.reshape(len(c), -1)
        value = np.abs(flat[:, 0]) if flat.shape[1] == 1 else np.sqrt((flat ** 2).sum(axis=1))
        change = np.sqrt((np.gradient(flat, axis=0) ** 2).sum(axis=1)) * data['rate']
        inside = (when >= tc[0]) & (when <= tc[-1])
        rows.append(dict(channel=name, found=True, seconds=r2(inside.sum() * .1, 1),
                         with_value=r2(goes_with(level[inside], np.interp(when[inside], tc, value)), 2),
                         with_change=r2(goes_with(level[inside], np.interp(when[inside], tc, change)), 2)))
    return rows


def small(x, by=8):
    """A track made small for comparing with the others: one channel, every `by` samples averaged."""
    mono = x[:, 0] + x[:, 1]
    if float(np.dot(mono, mono)) < 0.01 * float((x * x).sum()):          # left and right cancel: take their difference
        mono = x[:, 0] - x[:, 1]
    k = len(mono) // by
    return mono[:k * by].reshape(k, by).mean(axis=1).astype(np.float32)


def copies(smalls, names, by=8, least=0.8, pcm=None):
    """Pairs of tracks that are the same sound: alike above `least` (in either sense) when one is laid over the
    other at the best lag. Compared on the tracks made small, so a copy moved by a few samples reads a little lower."""
    if len(smalls) < 2:
        return []
    m = fftlen(2 * max(len(v) for v in smalls))
    F = [np.fft.rfft(v, m) for v in smalls]
    e = [float(np.dot(v, v)) for v in smalls]
    out = []
    for i in range(len(smalls)):
        for j in range(i + 1, len(smalls)):
            if pcm is not None and pcm[i] == pcm[j]:    # averaging eight samples can erase even an exact copy
                out.append(dict(a=names[i], b=names[j], alike=1.0, lag_ms=0.0))
                continue
            if e[i] <= 0 or e[j] <= 0:
                continue
            c = np.fft.irfft(F[i] * np.conj(F[j]), m) / np.sqrt(e[i] * e[j])
            k = int(np.abs(c).argmax())
            if abs(c[k]) >= least:
                out.append(dict(a=names[i], b=names[j], alike=r2(c[k], 3), lag_ms=r2((k if k <= m // 2 else k - m) * by * 1000.0 / RATE, 1)))
    return out


# ---------------------------------------------------------------- the whole check
def read_json(path):
    try:
        v = json.loads(Path(path).read_text())
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def mix_numbers(s):
    """What is measured of the mix as a whole, and its K-weighted power second by second."""
    y, x = s.weighted(), s.x
    return dict(peak_db=r2(adb(np.abs(x).max())), true_peak_db=adb(true_peak(x)), rms_db=r2(pdb((x * x).mean())),
                lufs=r2(loudness(y, s.rate)), lra=r2(loudness_range(y, s.rate)),
                lra_how='blocks of 3 s every %g s, gates at -70 LUFS and 20 LU under, rank round((n-1) p) at p 0.10 and 0.95' % LRA_HOP,
                correlation=r2(alike(x[:, 0], x[:, 1]), 3), bands=band_rows(s),
                level_db=[r2(pdb(v / 2), 1) for v in seconds_power(x, s.rate)], repeat=repeat_of(s)), seconds_power(y, s.rate)


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


def against(targets, mix, heard, say):
    """The mix against the targets the scene gave (config `sound_targets`): one row per target that was given."""
    rows = {}
    if number(targets.get('lufs')):
        tol = float(targets['lufs_tol']) if number(targets.get('lufs_tol')) else 1.0
        ok = mix['lufs'] is not None and abs(mix['lufs'] - float(targets['lufs'])) <= tol
        rows['lufs'] = dict(want=targets['lufs'], within=tol, got=mix['lufs'], ok=ok)
        if not ok:
            say('the mix is at %s LUFS; the target is %s within %s' % (mix['lufs'], targets['lufs'], tol))
    if number(targets.get('peak_db')):
        ok = mix['true_peak_db'] <= float(targets['peak_db'])
        rows['peak_db'] = dict(want=targets['peak_db'], got=mix['true_peak_db'], ok=ok)
        if not ok:
            say('the true peak of the mix is %s dB; the target is %s or under' % (mix['true_peak_db'], targets['peak_db']))
    lra = targets.get('lra')
    if isinstance(lra, list) and len(lra) == 2 and all(number(v) for v in lra):
        ok = mix['lra'] is not None and lra[0] <= mix['lra'] <= lra[1]
        rows['lra'] = dict(want=lra, got=mix['lra'], ok=ok)
        if not ok:
            say('the loudness range of the mix is %s LU; the target is %s to %s' % (mix['lra'], lra[0], lra[1]))
    if number(targets.get('tracks_min')):
        ok = heard >= int(targets['tracks_min'])
        rows['tracks_min'] = dict(want=int(targets['tracks_min']), got=heard, ok=ok)
        if not ok:
            say('%d tracks can be heard; the target is %d or more' % (heard, int(targets['tracks_min'])))
    return rows


def sum_check(mix, total, limiter, fail):
    """The mix built again from the tracks (`total`: the sum of gain x track in steps) against the mix as stored:
    every sample has to be the same."""
    row = dict(limiter=limiter)
    if limiter:
        if not known_limiter(limiter):
            fail('SOUND.json declares a limiter the check cannot build again (%s): only "%s" with a ceiling in steps and a '
                 'release_s is known, so the sum of the tracks cannot be compared with the mix' % (json.dumps(limiter)[:120], LIMITER))
            return dict(row, checked=False, ok=False)
        total = limit(total, float(limiter['ceiling']), float(limiter['release_s']))
    want = np.rint(total)
    over = int(((want < -32768) | (want > 32767)).any(axis=1).sum())
    d = np.abs(mix - want)
    bad = np.flatnonzero(d.max(axis=1) > 0)
    row.update(checked=True, ok=not len(bad) and not over, differ=int((d > 0).sum()), overload_pairs=over,
               first_at_s=r2(bad[0] / RATE, 5) if len(bad) else None, worst_steps=int(d.max()) if d.size else 0)
    if over:
        fail('the sum of the tracks times their gains%s leaves 16 bit at %d pairs of samples (it reaches %d steps): '
             'lower the gains or declare the limiter' % (' through the limiter' if limiter else '', over, np.abs(want).max()))
    elif len(bad):
        fail('the mix is not the sum of the tracks times their gains%s: %d samples differ, the first at %.4f s, by up to %d steps'
             % (' through the declared limiter' if limiter else '', row['differ'], bad[0] / RATE, row['worst_steps']))
    return row


def track_numbers(s, row, mixk, hear, own_peak=None):
    """What is measured of one track as it sits in the mix (its gain applied)."""
    peak = float(np.abs(s.x).max())
    if own_peak is None:
        own_peak = peak / max(abs(row['gain']), 1e-9)
    out = dict(file=row['file'], name=row['name'], kind=row['kind'], gain=row['gain'], peak_db=r2(adb(own_peak)), in_mix_peak_db=r2(adb(peak)),
               silent=bool(adb(max(own_peak, peak)) < SILENT_DB or row['gain'] == 0))
    out['from'] = row['from']
    if out['silent']:
        return out
    y = s.weighted()
    own = seconds_power(y, s.rate)
    i = int(own.argmax())
    under = pdb(mixk[i]) - pdb(own[i]) if i < len(mixk) else None
    out.update(lufs=r2(loudness(y, s.rate)), seconds_sounding=int((own > 10 ** (SILENT_DB / 10)).sum()),
               loudest=dict(second=i, db=r2(pdb(own[i])), under_mix_db=r2(under)), heard=bool(under is None or under <= hear),
               repeat=repeat_of(s, row.get('period_s')))
    return out


def track_rows(meta, out, say, fail):
    """The track list of SOUND.json as the check uses it, with sentences for what is wrong with the list itself."""
    rows = []
    for t in meta.get('tracks') if isinstance(meta.get('tracks'), list) else []:
        f = t.get('file') if isinstance(t, dict) else None
        if not isinstance(f, str) or f.startswith('/') or '..' in Path(f).parts or (out / f).is_symlink():
            fail('a track in SOUND.json has no usable "file" (%r)' % (f,))
            continue
        if any(r['file'] == f for r in rows):
            fail('SOUND.json lists %s twice' % f)
            continue
        if (out / 'stems').is_symlink() or not re.fullmatch(r'stems/[0-9]{2}_[A-Za-z0-9_]+\.wav', f):
            fail('the track file %s must be a regular file in stems/ named NN_<name>.wav' % f)
            continue
        gain = float(t['gain']) if number(t.get('gain')) else 1.0
        if 'gain' in t and not number(t.get('gain')):
            fail('the gain of track %s is not a number' % f)
        kind = t.get('kind') if t.get('kind') in ('continuous', 'events') else 'continuous'
        if t.get('kind') not in ('continuous', 'events'):
            say('track %s does not say its kind ("continuous" or "events"); it was taken as continuous' % f)
        src = t.get('from')
        src = [str(x) for x in src] if isinstance(src, list) else [src] if isinstance(src, str) else []
        rows.append(dict(file=f, name=str(t.get('name') or Path(f).stem), what=str(t.get('what') or ''), gain=gain, kind=kind,
                         tail=float(t['tail_s']) if number(t.get('tail_s')) and t['tail_s'] >= 0 else 0.5,
                         period_s=float(t['period_s']) if number(t.get('period_s')) else None,
                         says_peak=float(t['peak_db']) if number(t.get('peak_db')) else None,
                         when=t['when'] if isinstance(t.get('when'), dict) and t['when'] else None,
                         line=t['line'] if isinstance(t.get('line'), dict) else None))
        rows[-1]['from'] = src
        if t.get('when') is not None and rows[-1]['when'] is None:
            say('track %s has a "when" that is no object of setting names and their values: it counts as always there' % f)
        if not rows[-1]['what'].strip():
            say('track %s does not say what it is ("what")' % f)
        if kind == 'events' and not src:
            say('track %s is made from events and names no kind ("from")' % f)
    have = {r['file'] for r in rows}
    for p in sorted((out / 'stems').glob('*.wav')) if (out / 'stems').is_dir() else []:
        if 'stems/' + p.name not in have:
            say('stems/%s is not in SOUND.json: it is not part of the mix' % p.name)
    return rows


def check(out='out', frames=None, events=None, data=None, targets=None, window_ms=20.0, hear_db=30.0):
    """Measure the sound in `out` and return the report (the content of check.json)."""
    out = Path(out)
    rep = dict(tool='soundcheck 1', ok=False, failures=[], findings=[])
    fail, say = rep['failures'].append, rep['findings'].append
    meta = read_json(out / 'SOUND.json')
    mix_path = out / 'ambience.wav'
    want = frames * PER_FRAME if frames else None
    try:
        mq, info = read_wav(mix_path)
    except (wave.Error, EOFError, OSError, ValueError) as e:
        fail('there is no ambience.wav that can be read (%s)' % (str(e) or type(e).__name__))
        return rep
    rep['format'] = fmt = dict(info, seconds=round(info['samples'] / max(info['rate'], 1), 6), want_samples=want)
    if mq is None or info['rate'] != RATE or info['channels'] != 2:
        fail('the mix is %d Hz, %d channels, %d bit%s; it has to be 48000 Hz, 2 channels, 16 bit'
             % (info['rate'], info['channels'], info['bits'], ', and holds %d of the %d pairs its header names' % (info['holds'], info['samples']) if 'holds' in info else ''))
        return rep
    if want is not None and info['samples'] != want:
        fail('the mix has %d pairs of samples; the picture needs %d (%+d)' % (info['samples'], want, info['samples'] - want))
    s = Sound(mq / FULL)
    rep['mix'], mixk = mix_numbers(s)
    mix = rep['mix']
    del s
    mix['digital_silence'] = not bool(mq.any())
    if mix['peak_db'] < SILENT_DB:
        say('the mix is silent')
    if mix['true_peak_db'] > 0:
        say('the mix goes over full scale between its samples: its true peak is %+.2f dB' % mix['true_peak_db'])
    if mix['repeat'] and mix['repeat']['loop']:
        say('the mix comes again after %.3f s (alike %.2f): a loop' % (mix['repeat']['lag_s'], mix['repeat']['alike']))
    evs = read_events(events, say) if events and Path(events).is_file() else []
    # an event before the first frame or after the last one (data starts before the picture and runs past it) can
    # have no sound in the film: it is counted apart and asked of no track
    outside = [e for e in evs if not 0 <= e['t'] < len(mq) / RATE]
    evs = [e for e in evs if 0 <= e['t'] < len(mq) / RATE]
    dat = read_data(data) if data and Path(data).is_dir() else None
    if dat is None and data and Path(data).is_dir():
        say('data/channels.npz is missing or unreadable, so channel following was not checked')
    if meta is None:
        fail('there is no SOUND.json that can be read: the tracks cannot be checked')
    else:
        for key, value in dict(version=1, program='sound.py', mix='ambience.wav', rate=RATE, samples=len(mq)).items():
            if meta.get(key) != value or isinstance(meta.get(key), bool):
                fail('SOUND.json must give %s as %r' % (key, value))
    rows = track_rows(meta, out, say, fail) if meta else []
    if meta is not None and not rows:
        fail('SOUND.json lists no tracks')
    rep['tracks'], rep['events'] = [], dict(window_ms=window_ms, tracks={}, kinds={})
    if outside:
        rep['events'].update(outside=[r2(e['t'], 4) for e in outside][:100], outside_count=len(outside))
    values = meta.get('settings') if meta and isinstance(meta.get('settings'), dict) else {}
    if meta and isinstance(meta.get('settings'), dict):
        rep['settings'] = values
    # With a linked limiter, determine the gain before measuring any one track.
    # Read one stem at a time to keep the memory cost independent of the track count.
    linked = None
    limiter = (meta or {}).get('limiter')
    if limiter and known_limiter(limiter):
        bus = np.zeros(mq.shape)
        for row in rows:
            if not belongs(row, values):
                continue                               # a track of another setting is not in this mix
            try:
                q, info = read_wav(out / row['file'])
            except (wave.Error, EOFError, OSError, ValueError):
                break                                  # diagnosed by the ordinary track pass below
            if q is None or len(q) != len(mq) or info['channels'] not in (1, 2):
                break
            bus += row['gain'] * stereo(q)
        else:
            linked = limiter_gain(bus, limiter['ceiling'], limiter['release_s'])
        del bus
    # Display names may repeat. In that case the unique file names identify rows in keyed tables.
    by_file = len({r['name'] for r in rows}) < len(rows)
    smalls, names, pcm, total, whole = [], [], [], np.zeros(mq.shape), bool(rows)
    told = say
    for row in rows:
        inmix = belongs(row, values)
        say = told if inmix else (lambda sentence: None)       # a track that is not in this mix is measured, not judged
        for k in sorted(set(row['when'] or {}) - set(values)):
            told('track %s is tagged for the setting %r, which this sound says nothing about: it is left out of the mix' % (row['name'], k))
        try:
            q, ti = read_wav(out / row['file'])
        except (wave.Error, EOFError, OSError, ValueError) as e:
            q, ti = None, dict(error=str(e) or type(e).__name__)
        if q is None or ti.get('rate') != RATE or ti.get('channels') not in (1, 2) or len(q) != len(mq):
            fail('track %s %s' % (row['file'], 'is missing or cannot be read (%s)' % ti['error'] if 'error' in ti else
                                  'is %s Hz, %s channels, %s bit, %s pairs of samples; it has to be 48000 Hz, 16 bit and as long as the mix (%d)'
                                  % (ti.get('rate'), ti.get('channels'), ti.get('bits'), ti.get('samples'), len(mq))))
            rep['tracks'].append(dict(file=row['file'], name=row['name'], readable=False))
            whole = False
            continue
        if inmix:
            total += row['gain'] * stereo(q)
        contribution = stereo(q) * (row['gain'] / FULL)
        if linked is not None and inmix:
            contribution *= linked                     # as it is heard: under the gain the limiter gives the whole mix
        ts = Sound(contribution)
        t = track_numbers(ts, row, mixk, hear_db, float(np.abs(q.astype(np.int32)).max()) / FULL)
        del contribution
        t['what'] = row['what']
        if row['when']:
            t.update(when=row['when'], in_mix=inmix)
        if row['line']:
            t['line'] = row['line']
        key = row['file'] if by_file else row['name']
        if by_file:
            t['report_key'] = key
        if row['says_peak'] is not None and abs(row['says_peak'] - t['peak_db']) > 0.5:
            say('SOUND.json says the peak of track %s is %.1f dB; the file\'s is %.1f dB' % (row['name'], row['says_peak'], t['peak_db']))
        if t['silent']:
            say('track %s is silent' % row['name'])
        else:
            if mix['digital_silence']:
                t['heard'] = False
            elif not t['heard']:
                say('nobody can hear track %s: in its loudest second (%d) it is %.0f dB under the mix'
                    % (row['name'], t['loudest']['second'], t['loudest']['under_mix_db']))
            if t['repeat'] and t['repeat']['loop']:
                say('track %s comes again after %.3f s (alike %.2f): a loop' % (row['name'], t['repeat']['lag_s'], t['repeat']['alike']))
            if inmix:                                  # a track that is not in this mix is no copy of one that is
                smalls.append(small(ts.x))
                names.append(key)
                pcm.append(hashlib.sha256(q).digest())
        if (row['kind'] == 'events' and inmix) or (row['kind'] != 'events' and row['from'] and dat):
            p = ts.power()
            env = np.add.reduceat(p, np.arange(0, len(p), HOP), axis=0) / HOP
            if row['kind'] == 'events':                # (only a track of this mix answers an event: one left out gives no hit its sound)
                live = dict(row, name=key, env=env, onsets=find_onsets(p.sum(axis=1)))
                event_report(rep['events'], live, ts.x[:, 0] + ts.x[:, 1], evs, window_ms / 1000.0, say)
            else:
                t['follows'] = follow_rows(env, row['from'], dat)
                for f in t['follows']:
                    if not f['found']:
                        say('track %s says it follows the channel %r, which the data does not have' % (row['name'], f['channel']))
                    elif f.get('table') and f['empty_s'] >= 0.5 and f['level_where_empty_db'] is not None and f['level_where_empty_db'] > -6:
                        # a sound made from the impacts stops where they stop; one that only says so goes on
                        say('track %s goes on where the table %s has no impact: in those %.1f s its level is %+.1f dB against the rest of the scene'
                            % (row['name'], f['table'], f['empty_s'], f['level_where_empty_db']))
            del p
        rep['tracks'].append(t)
        del ts
    say = told
    rep['copies'] = copies(smalls, names, pcm=pcm)
    for c in rep['copies']:
        say('track %s is the same sound as track %s (alike %.2f%s)' % (c['b'], c['a'], c['alike'], ', %.1f ms apart' % c['lag_ms'] if c['lag_ms'] else ''))
    if whole:
        rep['sum'] = sum_check(mq.astype(np.float64), total, (meta or {}).get('limiter') or None, fail)
    for kind in sorted({e['kind'] for e in evs}):
        k = rep['events']['kinds'].setdefault(kind, dict(events=sum(1 for e in evs if e['kind'] == kind), tracks=[]))
        if not k['tracks']:
            say('no track is made from the %d event%s of kind %r' % (k['events'], 's' if k['events'] != 1 else '', kind))
    heard = len([t for t in rep['tracks'] if t.get('heard') and t.get('in_mix', True)])
    rep['counts'] = dict(tracks=len(rows), heard=heard, without_a_named_cause=len([r for r in rows if not r['from']]), events=len(evs))
    rep['faults'] = named_faults(rep)
    rep['targets'] = against(targets, mix, heard, say) if targets else None
    rep['ok'] = not rep['failures']
    return rep


def named_faults(rep):
    """What a listener hears at once, named and counted, for whoever has to choose between two sounds (the number
    of sentences cannot: one of them may be a word missing in the list, another a hit that has no sound):
    `events_unheard`, the events inside the picture that no track answers (no track is made from their kind, or
    none of the tracks made from it has a start at them); `hits_wrong_side`, the hits heard from the other side
    than their event names; `loops`, the mix and the tracks in it that come again."""
    ev = rep.get('events') or {}
    tracks = ev.get('tracks') or {}
    unheard = wrong = 0
    for kind, k in (ev.get('kinds') or {}).items():
        tabs = [t['kinds'][kind] for t in tracks.values() if kind in (t.get('kinds') or {})]
        if not tabs:
            unheard += int(k.get('events') or 0)
        elif all(len(t['rows']) == t['events'] for t in tabs) and len({t['events'] for t in tabs}) == 1:
            unheard += sum(1 for i in range(tabs[0]['events']) if all(t['rows'][i].get('onset') is None for t in tabs))
        else:                                       # more events than a table keeps rows of: the track that answers most
            unheard += min(t['events'] - t['matched'] for t in tabs)
        wrong += sum(t['side_agrees'][1] - t['side_agrees'][0] for t in tabs if t.get('side_agrees'))
    loops = sum(1 for t in [rep.get('mix') or {}] + [t for t in rep.get('tracks') or [] if t.get('in_mix', True)] if (t.get('repeat') or {}).get('loop'))
    return dict(events_unheard=int(unheard), hits_wrong_side=int(wrong), loops=int(loops))


def event_report(table, t, mono, evs, window, say):
    """Add one track made from events to the tables, with sentences for what is plainly missing."""
    kinds, away, matched = event_tables(t, evs, window)
    away['kinds'] = kinds
    away['grains'] = same_grains(mono, matched)
    table['tracks'][t['name']] = away
    for kind, k in kinds.items():
        table['kinds'].setdefault(kind, dict(events=k['events'], tracks=[]))['tracks'].append(t['name'])
        if not k['events']:
            say('track %s says it is made from events of kind %r; there are none' % (t['name'], kind))
        elif k['matched'] < k['events']:
            say('track %s has no onset within %.0f ms of %d of the %d events of kind %r: at %s s%s'
                % (t['name'], window * 1000, k['events'] - k['matched'], k['events'], kind,
                   ', '.join('%.3f' % v for v in k['missed'][:6]), ' and more' if k['events'] - k['matched'] > 6 else ''))
        # what the role asks of a hit and a listener hears at once: its side and its weight. Only where enough events
        # say so that it cannot be chance: three or more with a side, ten or more with a strength
        sa = k.get('side_agrees')
        if sa and sa[1] >= 3 and sa[0] < 0.8 * sa[1]:
            say('track %s: %d of the %d hits of kind %r whose event names a side are not heard from that side'
                % (t['name'], sa[1] - sa[0], sa[1], kind))
        g = k.get('level_goes_with_strength')
        if g is not None and k.get('with_strength', 0) >= 10 and g < 0.3:
            say('track %s: the level of its hits of kind %r does not go with the strength of their events (%.2f, where 1 is together)'
                % (t['name'], kind, g))
    if away['extra_outside']:
        say('track %s starts %d time%s where none of its events is: at %s s' % (
            t['name'], away['extra_outside'], 's' if away['extra_outside'] != 1 else '', ', '.join('%.3f' % v for v in away['first_outside'][:6])))
    if away['grains'] and away['grains']['pairs_alike']:
        m = away['grains']['most_alike']
        say('track %s uses the same grain more than once: %d pairs of its hits are the same sound (alike above 0.9), such as '
            'the ones at %.3f s and %.3f s (%.2f)' % (t['name'], away['grains']['pairs_alike'], m['at'][0], m['at'][1], m['alike']))


# ---------------------------------------------------------------- the sheets
def sheets(out, rep, dst, events=None, data=None, pic=None, ref=None):
    """Draw what was measured (kit/soundsheet.py) into `dst`; returns what its sheets.json says. The pictures are
    for judges and for people; a sound is never unusable because they could not be drawn."""
    import soundsheet
    out = Path(out)
    meta = read_json(out / 'SOUND.json') or {}
    mq, _ = read_wav(out / 'ambience.wav')
    mix = stereo(mq) / FULL
    rows = [t for t in meta.get('tracks') or [] if isinstance(t, dict) and isinstance(t.get('file'), str)]

    def loader(t):
        def load():
            try:
                q, info = read_wav(out / t['file'])
            except (wave.Error, EOFError, OSError, ValueError):
                return None
            return None if q is None or len(q) != len(mq) else stereo(q) * (float(t.get('gain', 1.0)) / FULL)
        return load
    y = Sound(mix).weighted()
    loud = lufs(block_power(y, int(.4 * RATE), int(.1 * RATE)))
    refs = []
    for p in sorted(Path(ref).glob('*.wav'))[:3] if ref and Path(ref).is_dir() else []:
        try:
            q, info = read_wav(p)
            if q is not None:
                refs.append((p.stem, q / FULL, info['rate']))
        except (wave.Error, EOFError, OSError, ValueError):
            pass
    evs = [e for e in read_events(events) if 0 <= e['t'] < len(mq) / RATE] if events and Path(events).is_file() else []     # as the check: the ones inside the picture
    dat = read_data(data) if data and Path(data).is_dir() else None
    return soundsheet.render(dst, mix, [(dict(t, name=str(t.get('name') or Path(t['file']).stem)), loader(t)) for t in rows], rep, evs, dat, pic,
                             [float(v) if v > -200 else float('-inf') for v in loud], refs)


# ---------------------------------------------------------------- the same bytes twice, and receipts
def payload(out):
    """The files the sound program has to write, as {name: sha256}. A link in their place is an error."""
    out = Path(out)
    if (out / 'stems').is_symlink():
        raise ValueError('stems must be a directory, not a link')
    files = [out / 'ambience.wav', out / 'SOUND.json'] + (sorted((out / 'stems').glob('*.wav')) if (out / 'stems').is_dir() else [])
    for p in files:
        if p.is_symlink() or (p.exists() and not p.is_file()):
            raise ValueError('%s is not a plain file' % p.relative_to(out))
    return {str(p.relative_to(out)): sha(p) for p in files if p.exists()}


def clean(out):
    for p in (Path(out) / 'ambience.wav', Path(out) / 'SOUND.json'):
        if p.exists() or p.is_symlink():
            p.unlink()
    if (Path(out) / 'stems').exists():
        shutil.rmtree(Path(out) / 'stems')


def tree_hashes(root):
    return {str(p.relative_to(root)): sha(p) for p in root.rglob('*') if p.is_file()}


def twice(program, limit=600):
    """Run the sound program two times, each time from nothing, and say whether both runs wrote the same bytes.
    The files of the second run stay. The receipt goes to out/check/receipt.json beside the program's folder."""
    program = Path(program).absolute()
    out = program.parent
    rec = dict(tool='soundcheck 1', program={p.name: sha(p) for p in sorted(out.glob('*.py'))}, ran=False, repeatable=False)
    got = []
    inp = out.parent / 'in'
    pic = read_json(inp / 'picture.json') or {}
    try:
        for i in range(2):
            with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
                home = Path(tmp)
                for directory in ('kit', 'blender'):
                    source = Path.home() / directory
                    if source.is_dir():
                        (home / directory).symlink_to(source)
                work = home / 'work'
                fresh = work / 'out'
                fresh.mkdir(parents=True)
                for name, expected in rec['program'].items():
                    shutil.copyfile(out / name, fresh / name)
                    if sha(fresh / name) != expected:
                        raise ValueError('%s changed between runs' % name)
                if pic.get('foley'):
                    # The program asks for effects by id. Only the kit needs the recordings.
                    shutil.copytree(inp, work / 'in', ignore=lambda p, names: ['foley'] if Path(p) == inp else [])
                elif (out.parent / 'in').is_dir():
                    shutil.copytree(out.parent / 'in', work / 'in')
                r = subprocess.run([sys.executable, str(Path('out') / program.name)], cwd=work,
                                   capture_output=True, text=True, timeout=limit,
                                   env=dict(os.environ, HOME=str(home), TMPDIR=tmp, PYTHONHASHSEED=str(i + 1)))
                if r.returncode != 0:
                    rec['error'] = '%s ended with %d: %s' % (program.name, r.returncode, (r.stderr or r.stdout).strip()[-800:])
                    break
                if fresh.is_symlink():
                    raise ValueError('out must be a directory')
                if pic.get('foley'):
                    import foley
                    if tree_hashes(work / 'in') != {k: v for k, v in tree_hashes(inp).items() if not k.startswith('foley/')}:
                        raise ValueError('the program changed its fixed inputs')
                    try:
                        foley.place(fresh, inp, pic)
                    except (EOFError, wave.Error, KeyError, TypeError) as e:
                        raise ValueError('bad foley control or plan: %r' % e) from e
                elif (work / 'in').exists() or (out.parent / 'in').exists():
                    if tree_hashes(work / 'in') != tree_hashes(out.parent / 'in'):
                        raise ValueError('the program changed its fixed inputs')
                got.append(payload(fresh))
                if i == 1:
                    clean(out)
                    for name in got[1]:
                        (out / name).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(fresh / name, out / name)
                    if payload(out) != got[1]:
                        raise ValueError('the second output changed while being copied')
        else:
            rec.update(ran=True, differ=sorted(k for k in set(got[0]) | set(got[1]) if got[0].get(k) != got[1].get(k)), files=got[1])
            rec['repeatable'] = not rec['differ'] and 'ambience.wav' in got[1]
            if 'ambience.wav' not in got[1]:
                rec['error'] = '%s wrote no ambience.wav' % program.name
    except subprocess.TimeoutExpired:
        rec['error'] = '%s did not end within %d s' % (program.name, limit)
    except (OSError, ValueError) as e:
        rec['error'] = str(e)
    (out / 'check').mkdir(exist_ok=True)
    (out / 'check' / 'receipt.json').write_text(json.dumps(rec, indent=1, sort_keys=True) + '\n')
    print('two runs of %s: %s' % (program.name, 'the same bytes, %d files' % len(rec['files']) if rec['repeatable'] else
                                  rec.get('error') or 'different bytes: %s' % ', '.join(rec.get('differ', [])[:8])))
    return rec


def brief(rep):
    """A few lines for the one who reads the terminal."""
    lines = []
    f, m = rep.get('format'), rep.get('mix')
    if f:
        lines.append('mix: %d pairs of samples (%.3f s), %d Hz, %d channels, %d bit' % (f['samples'], f['seconds'], f['rate'], f['channels'], f['bits']))
    if m:
        lines.append('     %s LUFS, range %s LU, peak %s dB, true peak %s dB, left/right alike %s' % (m['lufs'], m['lra'], m['peak_db'], m['true_peak_db'], m['correlation']))
        lines.append('     ' + ', '.join('%s %s dB' % (b['band'], b['db']) for b in m['bands']))
    if rep.get('tracks'):
        lines.append('%d tracks, %d heard; sum against the mix: %s' % (len(rep['tracks']), rep['counts']['heard'], json.dumps(rep.get('sum'))))
    for name, t in ((rep.get('events') or {}).get('tracks') or {}).items():
        for kind, k in t['kinds'].items():
            lines.append('track %s, events %r: %d of %d matched%s; %d onsets without an event, %s of its energy outside its events' % (
                name, kind, k['matched'], k['events'], ', lag %s ms in the middle, %s ms at worst' % (k['lag_ms']['median'], k['lag_ms']['worst']) if k['lag_ms'] else '',
                t['extra_onsets'], t['energy_outside']))
    for title, key in (('cannot be used as it is', 'failures'), ('not as it should be', 'findings')):
        lines.append('%s: %d' % (title, len(rep[key])))
        lines += ['- ' + p for p in rep[key]]
    return lines


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['twice']:
        twice(argv[1] if len(argv) > 1 else 'out/sound.py')
        return 0
    ap = argparse.ArgumentParser(description='Measure the sound of a scene: the mix, its tracks, the events.')
    ap.add_argument('out', nargs='?', default='out')
    ap.add_argument('--picture', help="the picture's lengths and the scene's targets (default: in/picture.json)")
    ap.add_argument('--frames', type=int, help='frames of the picture (24 a second), when there is no picture file')
    ap.add_argument('--events', help='the events file (default: in/events.jsonl)')
    ap.add_argument('--data', help='the data folder (default: in/data)')
    ap.add_argument('--targets', help='JSON, or a file of it: lufs, lufs_tol, peak_db, lra [low, high], tracks_min')
    ap.add_argument('--window', type=float, help='ms an onset may be off its event (default 20)')
    ap.add_argument('--hear', type=float, default=30.0, help='dB a track may be under the mix in its loudest second (default 30)')
    ap.add_argument('--receipt', help='a receipt of `twice`: the files have to be the ones it names')
    ap.add_argument('--seal', help='write a receipt of this check here (sha256 of the report and of every file measured)')
    ap.add_argument('--json', help='where to write the report (default: OUT/check.json)')
    ap.add_argument('--sheets', help='draw the sound into this folder: spectrograms of the mix and of every track, the mix against the frames')
    ap.add_argument('--ref', help='a folder of recorded sound (*.wav) to set beside the mix (default: in/ref)')
    a = ap.parse_args(argv)
    out = Path(a.out)
    pic = read_json(a.picture or 'in/picture.json') or {}
    frames = a.frames or (pic.get('frames') if isinstance(pic.get('frames'), int) else None)
    targets = pic.get('targets') if isinstance(pic.get('targets'), dict) else None
    if a.targets:
        targets = json.loads(a.targets if a.targets.lstrip().startswith('{') else Path(a.targets).read_text())
    window = a.window if a.window is not None else float(pic['window_ms']) if number(pic.get('window_ms')) else 20.0
    try:
        files = payload(out)
        rep = check(out, frames, a.events or 'in/events.jsonl', a.data or 'in/data', targets, window, a.hear)
        if pic.get('foley') and rep.get('ok'):
            import foley
            meta = read_json(out / 'SOUND.json') or {}
            if 'foley' not in meta:
                rep['failures'].append('run soundcheck.py twice to apply and measure the foley plan')
                rep['ok'] = False
            else:
                rep['foley'] = foley.lines(meta, pic['window_ms'])
        if a.receipt:
            meta = read_json(out / 'SOUND.json') or {}
            made, asked = meta.get('settings'), pic.get('settings')
            if isinstance(made, dict) and isinstance(asked, dict):
                # a sound made for other values of the scene's settings than the picture has is the sound of another film
                other = sorted(k for k in made if k in asked and made[k] != asked[k])
                if other:
                    rep['failures'].append('SOUND.json says the mix was made for %s; the picture is made with %s' % (
                        ', '.join('%s=%s' % (k, json.dumps(made[k])) for k in other), ', '.join('%s=%s' % (k, json.dumps(asked[k])) for k in other)))
                    rep['ok'] = False
            if meta.get('inputs') != (read_json('in/inputs.json') or {}):
                rep['failures'].append('SOUND.json gives different inputs from in/inputs.json')
                rep['ok'] = False
            sealed = (read_json(a.receipt) or {}).get('files') or {}
            off = sorted(k for k in set(sealed) | set(files) if sealed.get(k) != files.get(k))
            if off:
                rep['failures'].insert(0, 'the files are not the ones the two runs of the program wrote: %s' % ', '.join(off[:8]))
                rep['ok'] = False
    except Exception as e:                                  # a file nobody foresaw: say so, and still leave a report
        files = {}
        rep = dict(tool='soundcheck 1', ok=False, crashed=True, failures=['the check itself failed: %r' % e], findings=[])
    dst = Path(a.json) if a.json else out / 'check.json'
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(rep, indent=1, allow_nan=False) + '\n')
    drawn = {}
    if a.sheets and rep.get('mix'):
        try:
            sheets(out, rep, a.sheets, a.events or 'in/events.jsonl', a.data or 'in/data', pic, a.ref or 'in/ref')
            drawn = {p.name: sha(p) for p in sorted(Path(a.sheets).iterdir()) if p.is_file()}
        except Exception as e:                              # the pictures are an extra: the report stands without them
            print('the sheets could not be drawn: %r' % e)
    if a.seal:
        seal = dict(tool='soundcheck 1', check=sha(dst), files=files, ok=rep['ok'],
                    gen_receipt=sha(a.receipt) if a.receipt and Path(a.receipt).is_file() else None,
                    inputs=sha('in/inputs.json') if Path('in/inputs.json').is_file() else None)
        if a.sheets:
            seal['sheets'] = drawn
        Path(a.seal).parent.mkdir(parents=True, exist_ok=True)
        Path(a.seal).write_text(json.dumps(seal, indent=1, sort_keys=True) + '\n')
    print('\n'.join(brief(rep)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
