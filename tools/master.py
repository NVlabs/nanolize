"""Audio joins and optical print settings for Concorde Chases the Sun."""
import os
from pathlib import Path
import wave
import numpy as np

FPS, RATE = 24, 48000
XFADE_MS = 60.0                                      # the join of two different ambiences at a cut
MATRIX = 'out_color_matrix=bt709:out_range=tv'
PARAMS = 'setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv'
TAGS = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']


def picture_filter():
    return ','.join(['scale=' + MATRIX, 'format=yuv420p', PARAMS])


def read_wav(path):
    with wave.open(str(path)) as w:
        assert w.getframerate() == RATE and w.getnchannels() == 2 and w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, 2)


def save_wav(path, a):
    tmp = Path(str(path) + '.%d.tmp' % os.getpid())
    with wave.open(str(tmp), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.clip(a, -32768, 32767).astype(np.int16).tobytes())
    os.replace(tmp, path)


def db(x):
    return float(20 * np.log10(max(float(x), 1e-9) / 32768.0))


def rms(a):
    return float(np.sqrt(np.mean(np.square(a, dtype=np.float64)))) if len(a) else 0.0


def ambience(segs, tracks, xfade_ms=XFADE_MS, fade_in=0.4, fade_out=0.6):
    """The ambience of a cut. segs: [(track key, first sample pair, pairs)] in film order; tracks: key -> array.
    Two parts that follow each other in the same track are one piece of sound and are left alone. Where the
    sound changes at a cut, the outgoing track runs on past the cut and the incoming one starts before it, and
    the two are crossed over `xfade_ms` centred on the cut: equal power for different sounds, equal gain when
    the two are nearly the same wave (a common bed), so that neither a hole nor a bump is heard. Returns the
    track and one record per cut."""
    total = sum(n for _, _, n in segs)
    out = np.zeros((total, 2), np.float32)
    half = max(0, int(round(xfade_ms / 1000.0 * RATE / 2)))

    def take(key, a, n):                             # n pairs from a, silence where the track has none
        t = tracks.get(key)
        got = np.zeros((n, 2), np.float32)
        if t is None or not len(t):
            return got
        lo, hi = max(0, a), min(len(t), a + n)
        if hi > lo:
            got[lo - a:hi - a] = t[lo:hi]
        return got
    pos, cuts = 0, []
    for i, (key, a, n) in enumerate(segs):
        out[pos:pos + n] = take(key, a, n)
        if i:
            pk, pa, pn = segs[i - 1]
            same = pk == key and pa + pn == a
            h = 0 if same else min(half, pn // 2, n // 2)
            rec = dict(cut=i, at_pair=pos, joined=same, _h=h, _pn=pn, _n=n)
            if not same and h > 0:
                tail = take(pk, pa + pn - h, 2 * h)      # the outgoing sound, through the cut
                head = take(key, a - h, 2 * h)           # the incoming sound, from before the cut
                x = (np.arange(2 * h, dtype=np.float32) + .5) / (2 * h)
                t64, h64 = tail.astype(np.float64), head.astype(np.float64)
                c = float(np.sum(t64 * h64)) / (float(np.sqrt(np.sum(t64 * t64) * np.sum(h64 * h64))) + 1e-9)
                if c > .9:
                    wo, wi = np.cos(x * np.pi / 2) ** 2, np.sin(x * np.pi / 2) ** 2
                else:
                    wo, wi = np.cos(x * np.pi / 2), np.sin(x * np.pi / 2)
                out[pos - h:pos + h] = tail * wo[:, None] + head * wi[:, None]
                rec.update(crossed_ms=round(2 * h * 1000.0 / RATE, 1), alike=round(c, 3))
            cuts.append(rec)
        pos += n
    for rec in cuts:                                 # the step of level a listener hears at each cut: a tenth of a second on each
        p, w, h = rec['at_pair'], RATE // 10, rec.pop('_h')         # side of the crossing, inside the two parts that meet there
        wb, wa = max(1, min(w, rec.pop('_pn') - h)), max(1, min(w, rec.pop('_n') - h))
        before, after = db(rms(out[max(0, p - h - wb):p - h])), db(rms(out[p + h:p + h + wa]))
        lows = [db(rms(out[q:q + RATE // 100])) for q in range(max(0, p - w), min(total, p + w), RATE // 100)]
        rec.update(before_db=round(before, 1), after_db=round(after, 1), step_db=round(after - before, 1),
                   lowest_db=round(min(lows), 1) if lows else None)
    m = min(total, int(fade_in * RATE))
    if m:
        out[:m] *= np.linspace(0, 1, m, dtype=np.float32)[:, None]
    m = min(total, int(fade_out * RATE))
    if m:
        out[-m:] *= np.linspace(1, 0, m, dtype=np.float32)[:, None]
    return out, cuts
