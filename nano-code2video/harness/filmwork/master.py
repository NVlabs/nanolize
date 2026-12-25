#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The picture and the sound of a master file: how it is encoded, how its sound is joined, and the check that
what was written is what was meant. Used by the scene scheduler (a scene's own film), the film driver (the cut
of several scenes) and the tools that cut a film again outside the pool. No run folder is read here.

The numbers this module fixes are properties of the delivery, not of any film: 24 pictures a second, 48,000
sample pairs a second (so one picture is 2,000 sample pairs), BT.709 with video range."""
import os
import re
import subprocess
import time
import wave
from pathlib import Path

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
    length of the picture (see exact_wav): nothing is padded and nothing is cut by the muxer."""
    cmd = [ff, '-y', '-nostdin', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(pattern)]
    if sound:
        cmd += ['-i', str(sound)]
    cmd += ['-vf', picture_filter(fade, width), '-c:v', 'libx264', '-preset', 'medium', '-crf', str(crf), '-pix_fmt', 'yuv420p'] + TAGS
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
        data = w.readframes(w.getnframes())
        if len(data) != 4 * w.getnframes():
            raise EOFError('short WAV: %d of %d sample pairs' % (len(data) // 4, w.getnframes()))
        return np.frombuffer(data, np.int16).astype(np.float32).reshape(-1, 2)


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


def exact_wav(src, dst, frames, ff=None):
    """Write `dst` as `src` with exactly the length of the picture; returns how far the source was off and its
    peak. A source that is not 48 kHz stereo 16 bit is read through ffmpeg when `ff` is given."""
    try:
        a = read_wav(src)
    except (AssertionError, wave.Error, EOFError, ValueError):
        if not ff:
            raise
        a = decode_music(src, ff)
    fit = exact(a, frames)
    save_wav(dst, fit)
    return dict(pairs_in=int(len(a)), pairs=frames * PER_FRAME, off=int(len(a) - frames * PER_FRAME), peak=float(np.abs(fit).max()) if len(fit) else 0.0)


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


def steady(t, win_ms=50.0, under_db=2.0, most_s=2.0):
    """The stretch of a track that stands at its own level, as (first pair, end). A scene's track may fade in and
    out by itself at its two ends: the windows at an end that lie more than `under_db` under the middle level of
    the seconds next to that end are such a fade (`most_s` seconds and a quarter of the track at most)."""
    w = max(1, int(RATE * win_ms / 1000.0))
    m = len(t) // w
    if m < 8:
        return 0, len(t)
    lv = 10 * np.log10(np.square(t[:m * w], dtype=np.float64).reshape(m, -1).mean(1) + 1e-9)
    near, most = int((LOOP_S + most_s) * 1000.0 / win_ms), min(int(most_s * 1000.0 / win_ms), m // 4)

    def faded(v):
        ref, k = float(np.median(v[:near])), 0
        while k < most and v[k] < ref - under_db:
            k += 1
        return k
    a, b = faded(lv), faded(lv[::-1])
    return a * w, ((m - b) * w if b else len(t))


def run_on(t, back, need, xfade_ms=XFADE_MS, end=None):
    """Track `t` made to run on past its own end, `need` pairs long: the track as it is up to where it stops
    standing at its level (or up to `end`, when what it holds from there on is no sound), then a stretch of it
    again and again (from `back` on, LOOP_S seconds at least where the track has them, without its own fades),
    every join made by the crossing of the mix: both sounds are real on both sides of each join. None when the
    track holds too little to be repeated."""
    half = max(0, int(round(xfade_ms / 1000.0 * RATE / 2)))
    s0, s1 = steady(t)
    hi = (s1 if end is None else min(s1, int(end))) - half
    lo = max(s0 + half, min(int(back), hi - int(LOOP_S * RATE)))
    if hi - lo < RATE // 4:
        return None
    segs, got = [(0, 0, hi)], hi
    while got < need:
        segs.append((0, lo, hi - lo))
        got += hi - lo
    return ambience(segs, {0: t}, xfade_ms=xfade_ms, fade_in=0, fade_out=0)[0][:need]


def cover(segs, tracks, xfade_ms=XFADE_MS, silence_db=SILENCE_DB):
    """No hole in the ambience under a part of the cut that has no sound of its own (its scene delivered none, or
    a silent track: a drawn sequence, a title card). The sound of the part before runs on under it: the track's
    own continuation where the track has it, otherwise the track made to run on (run_on). At the head of the
    film, or where the sound before cannot be repeated, the sound of the part after starts early in the same
    way. The covered part is then joined to the part that lends its sound as one piece of sound, and meets its
    other neighbour with the crossing of every cut; no level is changed. A track that had to be made longer
    gets a key of its own, so every other part of the film plays what it played before.
    segs, tracks: as for ambience(). Returns (segs, tracks, [what was covered]); with nothing to cover, the
    very objects it was given."""
    def mute(key, a, n):
        t = tracks.get(key)
        lo, hi = max(0, a), (min(len(t), a + n) if t is not None else 0)
        return hi <= lo or db(float(np.abs(t[lo:hi]).max())) < silence_db
    quiet = [mute(*s) for s in segs]
    if not any(quiet) or all(quiet):
        return segs, tracks, []
    half = max(0, int(round(xfade_ms / 1000.0 * RATE / 2)))
    segs, tracks, covered = list(segs), dict(tracks), []

    def joined(p, q):                                # do parts p and q = p + 1 follow each other in one track?
        return segs[p][0] == segs[q][0] and segs[p][1] + segs[p][2] == segs[q][1]

    def lend(i, j, src, after):
        """Parts i..j take the sound of part `src`: the one before them, or (after) the one behind them."""
        key, a, n = segs[src]
        t, total = tracks[key], sum(s[2] for s in segs[i:j + 1])
        first = a - total if after else a + n        # where the covered parts begin in the lender's track
        new, shift, how = key, 0, 'runs on'
        whole = first >= 0 and first + total <= len(t)
        hole = mute(key, first, total)               # what the track holds there is no sound either
        if not whole or hole:                        # the track has no more there: it is made longer
            if after:                                # the same, seen from the end of the track
                ext = run_on(np.ascontiguousarray(t[::-1]), max(0, len(t) - a - n), len(t) - first + half, xfade_ms,
                             end=len(t) - a if hole and first < len(t) else None)
                ext = None if ext is None else np.ascontiguousarray(ext[::-1])
                shift = 0 if ext is None else len(ext) - len(t)     # the longer track begins this many pairs earlier
            else:
                ext = run_on(t, max(0, a), first + total + half, xfade_ms, end=first if hole and first + total > 0 else None)
            if ext is None:
                return False
            new, how = '%s#run-on-%d' % (key, i), 'looped'
            tracks[new] = ext
            q = src                                  # the lender and what is joined to it play the longer track too:
            chain = [q]                              # identical where the track stands at its level, and joined as before
            while (q + 1 < len(segs) and joined(q, q + 1)) if after else (q > 0 and joined(q - 1, q)):
                q += 1 if after else -1
                chain.append(q)
            for q in chain:
                segs[q] = (new, segs[q][1] + shift, segs[q][2])
        at = first + shift
        for q in range(i, j + 1):
            segs[q] = (new, at, segs[q][2])
            at += segs[q][2]
            covered.append(dict(part=q, sound_of=src, side='after' if after else 'before', how=how))
        return True
    i = 0
    while i < len(segs):
        if not quiet[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(segs) and quiet[j + 1]:
            j += 1
        if not (i and lend(i, j, i - 1, False)) and j + 1 < len(segs):
            lend(i, j, j + 1, True)
        i = j + 1
    return segs, tracks, covered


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


def check(ff, path, frames, sound=True, size=None, source_peak=None, timeout=None, decode=True, colour=True):
    """Is this file the master that was meant? Counts the pictures, reads the colour tags and the size from the
    first picture, decodes the whole sound: it must be there, exactly 2,000 sample pairs for every picture,
    and not silent when its source was not; with `decode` every picture is decoded once and must decode.
    `colour=False` is for a picture stream that was copied from a file made before the tags were written.
    Returns dict(ok, problems, ...); never raises for a bad file."""
    path = Path(path)
    out = dict(ok=False, problems=[], frames=None, pairs=None, colour=None, size=None, peak_db=None)
    limit = timeout or 900 + 2 * frames
    if not path.is_file() or path.is_symlink() or path.stat().st_size < 2000:
        out['problems'].append('no file')
        return out
    try:
        p = subprocess.run([ff, '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:v:0', '-c', 'copy', '-f', 'framecrc', '-'],
                           capture_output=True, text=True, timeout=limit)
        out['frames'] = sum(1 for line in p.stdout.split('\n') if line and not line.startswith('#')) if p.returncode == 0 else None
        p = subprocess.run([ff, '-nostdin', '-v', 'info', '-i', str(path), '-map', '0:v:0', '-frames:v', '1', '-vf', 'showinfo', '-f', 'null', '-'],
                           capture_output=True, text=True, timeout=limit)
        m = re.search(r'color_range:(\S+) color_space:(\S+) color_primaries:(\S+) color_trc:(\S+)', p.stderr)
        if m:
            out['colour'] = dict(zip(('color_range', 'color_space', 'color_primaries', 'color_trc'), m.groups()))
        m = re.search(r'\bs:(\d+)x(\d+)', p.stderr)
        if m:
            out['size'] = [int(m.group(1)), int(m.group(2))]
        m = re.search(r'pts_time:(-?[0-9.]+)', p.stderr)
        out['first_picture_s'] = float(m.group(1)) if m else None
        if decode:
            p = subprocess.run([ff, '-nostdin', '-v', 'error', '-xerror', '-i', str(path), '-map', '0:v:0', '-f', 'null', '-'],
                               capture_output=True, text=True, timeout=limit)
            if p.returncode:
                out['problems'].append('the picture does not decode: ' + p.stderr[-200:])
        if sound:
            a = subprocess.run([ff, '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-f', 's16le', '-ac', '2', '-ar', str(RATE), '-'],
                               capture_output=True, timeout=limit)
            if a.returncode == 0 and len(a.stdout) >= 4:
                s = np.frombuffer(a.stdout[:len(a.stdout) // 4 * 4], np.int16)
                out['pairs'] = int(len(s) // 2)
                out['peak_db'] = round(db(float(np.abs(s.astype(np.int32)).max())), 1)
    except (OSError, subprocess.SubprocessError) as e:
        out['problems'].append('could not be read: %r' % e)
        return out
    bad = out['problems']
    if out['frames'] != frames:
        bad.append('%s pictures, %d were meant' % (out['frames'], frames))
    if colour and out['colour'] != WANT_COLOUR:
        bad.append('colour tags %s, meant %s' % (out['colour'], WANT_COLOUR))
    if size and out['size'] != list(size):
        bad.append('size %s, meant %s' % (out['size'], list(size)))
    if out.get('first_picture_s') not in (0.0, None):
        bad.append('the first picture is at %.3f s, not at 0' % out['first_picture_s'])
    if sound:
        if out['pairs'] is None:
            bad.append('no sound stream')
        else:
            if out['pairs'] != frames * PER_FRAME:
                bad.append('sound of %d sample pairs, %d pictures need %d (%+d)' % (out['pairs'], frames, frames * PER_FRAME, out['pairs'] - frames * PER_FRAME))
            if source_peak is not None and source_peak > 0 and out['peak_db'] is not None and out['peak_db'] < -90:
                bad.append('the sound is silent and its source was not')
    out['ok'] = not bad
    return out
