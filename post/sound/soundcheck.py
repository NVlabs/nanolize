"""Quantize, meter and mix the rally soundtrack at 48 kHz."""

import json
import math
from pathlib import Path
import re
import wave

import numpy as np

RATE = 48000
PER_FRAME = 2000
FULL = 32768.0
LIMITER = 'follower'


def adb(v):
    """An amplitude in dB (full scale is 0)."""
    return float(20 * np.log10(max(float(v), 1e-9)))


def steps(db):
    """A level in dB as steps of 16 bit (for the limiter's ceiling)."""
    return float(FULL * 10 ** (db / 20.0))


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


def belongs(track, settings):
    """Is a track part of the mix for these values of the scene's settings? Its `when` names, for each setting it
    depends on, the values it belongs to; a track without `when` always belongs. A setting the values do not
    have counts as another value: the track is left out."""
    w = track.get('when')
    if not isinstance(w, dict) or not w:
        return True
    return all(k in (settings or {}) and settings[k] in (v if isinstance(v, list) else [v]) for k, v in w.items())


def slug(name):
    return re.sub(r'[^a-z0-9]+', '_', str(name).lower()).strip('_') or 'track'


def deliver(out, tracks, pic, limiter=None, program='sound.py', settings=None):
    """Write the tracks, their mix and SOUND.json so that the three agree; returns what SOUND.json says.

    tracks: a list of dicts with `name`, `what`, `samples` (an array (n,) or (n, 2) in -1..1), `kind` ("continuous"
    or "events"), `from` (channel names, or kinds of events), and where they apply `gain` (1 if not given), `tail_s`,
    `period_s`, `line` (the pitch a data channel predicts) and `when` (the setting values the track belongs to).
    limiter: None, or {"ceiling_db": -3, "release_s": 0.12} (or "ceiling" in steps). A track that is not the
    picture's length, and a mix that leaves 16 bit, are errors: nothing is cut or clipped silently.
    settings: the values of the scene's settings this mix is for (default: the ones in the picture file). The mix
    is the sum of the tracks that belong to them; every track is written, so that another mix can be made later."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    want = pic.get('frames') * PER_FRAME if isinstance(pic.get('frames'), int) else None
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
                limiter=lim, tracks=rows)
    if tagged:                                      # only a sound with tracks for settings says which values its mix is for
        meta['settings'] = dict(values or {})
    (out / 'SOUND.json').write_text(json.dumps(meta, indent=1) + '\n')
    return meta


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
