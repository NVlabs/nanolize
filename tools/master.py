"""Audio joins and final picture encoding for Apollo 11."""
import os
from pathlib import Path
import subprocess
import wave
import time
import numpy as np

FPS, RATE = 24, 48000
PER_FRAME = RATE // FPS                              # sample pairs under one picture
AMBIENCE_DB = -14.0                                  # the ambience under music when a film names no level
XFADE_MS = 60.0                                      # the join of two different ambiences at a cut
SILENCE_DB = -70.0                                   # a part whose sound never reaches this peak has no sound (the quality check's line for a silent track)
LOOP_S = 4.0                                         # the least of a track that is repeated when its sound must run on past its end
# RGB pictures become YUV with the BT.709 matrix, and the file says so. Left to itself ffmpeg converts with BT.601
# and writes no tag; a player then reads an HD picture as BT.709 and every colour is a little off. The filter at
# the end names all four properties on the frames themselves (newer ffmpeg takes them from there); the output
# options say the same for older versions.
MATRIX = 'out_color_matrix=bt709:out_range=tv'
PARAMS = 'setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv'
TAGS = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']
WANT_COLOUR = dict(color_range='tv', color_space='bt709', color_primaries='bt709', color_trc='bt709')


def picture_filter(fade=None, width=None):
    """The filter chain of an encode from RGB pictures: an optional resize, the conversion, an optional fade."""
    head = ('scale=%d:-2:flags=lanczos:' % width) if width else 'scale='
    return ','.join([head + MATRIX, 'format=yuv420p'] + ([fade] if fade and fade != 'null' else []) + [PARAMS])


def fades(seconds, fade_in=0.4, fade_out=0.6):
    return 'fade=t=in:st=0:d=%.3f,fade=t=out:st=%.3f:d=%.3f' % (fade_in, max(0.0, seconds - fade_out), fade_out)


def encode(ff, pattern, sound, dest, frames, crf, fade=None, width=None, audio_rate='256k', timeout=None):
    """One master from a numbered sequence of pictures and, when there is one, a sound file that already has the
    length of the picture: nothing is padded and nothing is cut by the muxer."""
    cmd = [ff, '-y', '-nostdin', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(pattern)]
    if sound:
        cmd += ['-i', str(sound)]
    cmd += ['-vf', picture_filter(fade, width), '-c:v', 'libx264', '-preset', 'medium', '-threads:v', '24', '-crf', str(crf), '-pix_fmt', 'yuv420p'] + TAGS
    if sound:
        cmd += ['-c:a', 'aac', '-b:a', audio_rate]
    cmd += ['-movflags', '+faststart', str(dest)]
    t = time.time()
    limit = timeout or 900 + 2 * frames              # generous, but an encoder that hangs must not hold a film for ever
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=limit)
        rc, err = p.returncode, p.stderr[-500:] if p.returncode else None
    except subprocess.TimeoutExpired:
        rc, err = -1, 'the encoder did not end within %d s' % limit
    dest = Path(dest)
    return dict(rc=rc, seconds=round(time.time() - t, 1), mb=round(dest.stat().st_size / 1e6, 1) if dest.exists() else None, error=err)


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


def exact(a, frames):
    """A track cut or filled with silence to the length of `frames` pictures."""
    want = frames * PER_FRAME
    if len(a) >= want:
        return a[:want]
    return np.concatenate([a, np.zeros((want - len(a), 2), np.float32)])


def db(x):
    return float(20 * np.log10(max(float(x), 1e-9) / 32768.0))


def rms(a):
    return float(np.sqrt(np.mean(np.square(a, dtype=np.float64)))) if len(a) else 0.0


def decode_music(path, ff):
    raw = subprocess.run([ff, '-nostdin', '-v', 'error', '-i', str(path), '-vn', '-f', 's16le', '-ac', '2', '-ar', str(RATE), '-'],
                         capture_output=True, timeout=300)
    if raw.returncode or len(raw.stdout) < RATE * 4:
        raise RuntimeError(raw.stderr.decode(errors='replace')[-300:] or 'less than a second of sound')
    return np.frombuffer(raw.stdout[:len(raw.stdout) // 4 * 4], np.int16).astype(np.float32).reshape(-1, 2)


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


def mix(amb, whole, ambience_db=None, tail_s=2.0):
    """Music with the ambience under it, as long as the ambience (the picture). The music fades over the last
    seconds when the film ends inside it. Returns the mix and what was done."""
    level = AMBIENCE_DB if ambience_db is None else float(ambience_db)
    want = len(amb)
    music = np.concatenate([whole[:want], np.zeros((max(0, want - len(whole)), 2), np.float32)])
    faded = want < len(whole) - RATE // 10
    if faded:
        m = min(want, int(tail_s * RATE))
        music[-m:] *= np.linspace(1, 0, m, dtype=np.float32)[:, None]
    out = music + amb * (10 ** (level / 20))
    peak = float(np.abs(out).max()) if len(out) else 0.0
    gain = 1.0
    if peak > 32000:
        gain = 32000 / peak
        out = out * gain
    return out, dict(ambience_db=level, music_seconds=round(len(whole) / RATE, 3), film_ends_inside_music=bool(faded),
                     music_short_by_s=round(max(0, want - len(whole)) / RATE, 3), gain=round(gain, 4), peak_db=round(db(peak * gain), 1))
