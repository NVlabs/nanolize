#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The beat grid of a piece of music, for cutting a film to it. numpy and ffmpeg only.

    python3 filmwork/beats.py MUSIC_FILE OUT_FOLDER [TEMPO]    analyse a file (anything ffmpeg reads); a tempo that is known
                                                      settles whether the beat is counted at half or double speed
    python3 filmwork/beats.py --tempo 96 --seconds 180 OUT     no file: an even grid at that tempo
    --ffmpeg PATH (anywhere on the line) names the ffmpeg to read the file with. Without it: the binary the install
    itself uses (lib.FF) when that file is there, else `ffmpeg` from the PATH. The compute nodes have none in
    their PATH, so a call by hand there used to fail.

Writes OUT/beats.json (tempo, the time of every beat and of every bar, sections with their loudness) and
OUT/BEATS.md (the same for a reader: one line per section, the bars with their times and frame numbers at 24
frames a second). The file itself is never copied by this program.

How: onset strength from the spectral flux of a short-time spectrum; the tempo from its autocorrelation with a
preference for 70 to 180 beats a minute; the beats by dynamic programming (Ellis 2007); the first beat of the
bar as the phase of four whose beats carry the most low-frequency onset; sections where the loudness of the
bars changes, with the loudness, the bass and the treble of every bar and what changes where a section begins.

A film may be planned before its music is there, on an even grid at a tempo. When the file arrives, `conform`
moves a cut from the grid it was planned on to the beats found in the file: every cut keeps its place counted in
beats, and the parts get shorter by frames taken from their ends."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

SR, HOP, NFFT, FPS = 22050, 512, 2048, 24
STEADY = 2.5                                         # frames: beats this near to an even grid are music with one tempo


def own_ffmpeg():
    """The ffmpeg to use when none is named: the one the install uses, else whatever the PATH has."""
    try:
        import lib
        if lib.FF and os.path.exists(lib.FF):
            return str(lib.FF)
    except Exception:
        pass
    return 'ffmpeg'


def decode(path, ff=None):
    ff = ff or own_ffmpeg()
    try:
        p = subprocess.run([ff, '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise RuntimeError('ffmpeg did not finish reading %s in 300 s' % path)
    if p.returncode or len(p.stdout) < SR * 4:
        raise RuntimeError('ffmpeg could not read %s: %s' % (path, p.stderr.decode(errors='replace')[-300:]))
    return np.frombuffer(p.stdout[:len(p.stdout) // 4 * 4], np.float32)


def duration(path, ff=None):
    """The length of a file in seconds, by decoding it (for when the beats cannot be found but the sound plays)."""
    return len(decode(path, ff)) / SR


def spectrum(x):
    n = 1 + (len(x) - NFFT) // HOP
    win = np.hanning(NFFT).astype(np.float32)
    out = np.empty((n, NFFT // 2 + 1), np.float32)
    for i in range(0, n, 4096):                    # in blocks, to keep memory small
        idx = np.arange(i, min(n, i + 4096))[:, None] * HOP + np.arange(NFFT)[None, :]
        out[i:i + idx.shape[0]] = np.abs(np.fft.rfft(x[idx] * win, axis=1))
    return out


def onset(mag):
    """Onset strength per frame, whole spectrum and low band (under 150 Hz)."""
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    edges = np.geomspace(40, SR / 2, 41)
    bands = np.stack([mag[:, (freqs >= a) & (freqs < b)].sum(axis=1) for a, b in zip(edges, edges[1:])], axis=1)
    lg = np.log1p(100 * bands / (bands.max() + 1e-9))
    d = np.maximum(0, np.diff(lg, axis=0, prepend=lg[:1]))
    full = d.mean(axis=1)
    low = d[:, edges[:-1] < 150].mean(axis=1)
    k = max(1, min(int(SR / HOP), len(full)))      # remove the slow trend, one second wide (less for a very short sound)
    def norm(o):
        o = o - np.convolve(o, np.ones(k) / k, mode='same')
        o = np.maximum(o, 0)
        return o / (o.std() + 1e-9)
    return norm(full), norm(low)


def tempo_of(o):
    """Beats a minute, or None when the sound has no pulse to find (silence, one click, under a second or two)."""
    ac = np.correlate(o, o, mode='full')[len(o) - 1:]
    fps = SR / HOP
    lags = np.arange(int(fps * 60 / 200), int(fps * 60 / 55))
    lags = lags[lags < len(ac)]
    if not len(lags):
        return None
    bpm = 60 * fps / lags
    prior = np.exp(-.5 * (np.log2(bpm / 110) / .9) ** 2)
    score = ac[lags] * prior
    for mult in (2, 3):                            # a beat that is right also shows at twice and three times its lag
        ok = lags * mult < len(ac)
        score[ok] += .5 * ac[lags[ok] * mult] * prior[ok]
    if not np.isfinite(score).all() or score.max() <= 1e-9:
        return None
    best = int(lags[int(np.argmax(score))])
    lo, hi = max(1, best - 2), min(len(ac), best + 3)          # refine around the peak
    w = np.maximum(ac[lo:hi], 0)
    lag = float(np.sum(np.arange(lo, hi) * w) / np.sum(w)) if np.sum(w) > 1e-9 else float(best)
    return float(60 * fps / lag)


def interval(b):
    """The time between two beats: the median over spans of eight beats, so that the 23 ms steps of the analysis
    do not show in it (the median of single steps is off by up to two per cent)."""
    b = np.asarray(b, float)
    k = min(8, len(b) - 1)
    return float(np.median(b[k:] - b[:-k]) / k)


def track(o, bpm, tight=100.0):
    fps = SR / HOP
    period = 60 * fps / bpm
    n = len(o)
    back, score = np.full(n, -1), o.copy()
    lo, hi = int(round(period / 2)), int(round(period * 2))
    prange = np.arange(-hi, -lo)
    cost = -tight * np.log(-prange / period) ** 2
    for t in range(hi, n):
        cand = score[t + prange] + cost
        k = int(np.argmax(cand))
        score[t], back[t] = o[t] + cand[k], t + prange[k]
    start = max(0, n - int(period * 2))            # the last beat lies in the last two periods (all of a very short sound)
    t = int(np.argmax(score[start:])) + start
    beats = []
    while t >= 0:
        beats.append(t)
        t = back[t]
    b = (np.array(beats[::-1]) * HOP + NFFT / 2) / SR          # a frame's time is the middle of its window
    step = interval(b) if len(b) > 4 else 60.0 / bpm
    head = np.arange(b[0] - step, 0, -step)[::-1]                # the tracker cannot place the first beats: continue the grid
    tail = np.arange(b[-1] + step, n * HOP / SR, step)
    return np.concatenate([head, b, tail])


def octave(bpm, tempo, near=.12):
    """The estimate moved to the octave of a tempo that is known or was planned: a tracker often counts at half
    or double speed. The known tempo need not be exact (a film planned at 103 whose music has 104): half and
    double lie a factor of two apart, so an estimate is moved only when it is itself far from the known tempo
    and its half or double is near it."""
    if tempo and bpm and abs(bpm / float(tempo) - 1) >= near:
        for mult in (2.0, 0.5):
            if abs(bpm * mult / float(tempo) - 1) < near:
                return bpm * mult
    return bpm


def analyse(path, ff=None, tempo=None):
    """tempo: beats a minute when they are known (from the record's data). It decides between an estimate and its
    half or double, and it is the grid when the sound has no pulse the program can find."""
    x = decode(path, ff)
    dur = len(x) / SR
    mag = spectrum(x)
    full, low = onset(mag)
    found = tempo_of(full)
    if found is None:                              # nothing to track: an even grid over the real length of the file
        g = grid(float(tempo) if tempo else 120.0, dur)
        g.update(file=Path(path).name, note='no beat could be found in the sound: this is an even grid at %s'
                 % ('the tempo that was given' if tempo else '120 beats a minute, a guess'))
        return g
    bpm = octave(found, tempo)
    beats = track(full, bpm)
    beats = beats[(beats >= 0) & (beats < dur)]
    if len(beats) > 8:
        bpm = octave(60 / interval(beats), tempo)
    fr = np.clip(np.rint((beats * SR - NFFT / 2) / HOP).astype(int), 0, len(low) - 1)       # the window whose middle is the beat
    phase = int(np.argmax([low[fr[k::4]].mean() if len(fr[k::4]) else -1 for k in range(4)]))
    bars = beats[phase::4]
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)            # the energy under 150 Hz and over 4 kHz, frame by frame
    bass, treble = np.square(mag[:, freqs < 150]).sum(axis=1), np.square(mag[:, freqs > 4000]).sum(axis=1)
    # loudness per bar and sections
    rms = np.sqrt(np.convolve(x.astype(np.float64) ** 2, np.ones(2048) / 2048, mode='same')[::HOP] + 1e-12)
    edges = np.concatenate([[0.0], bars, [dur]]) if len(bars) and bars[0] > .05 else np.concatenate([bars, [dur]])
    lev = np.array([20 * np.log10(np.mean(rms[int(a * SR / HOP):max(int(a * SR / HOP) + 1, int(b * SR / HOP))]) + 1e-9) for a, b in zip(edges, edges[1:])])
    cuts = [0]
    for i in range(2, len(lev) - 1):                 # two bars after against two bars before
        if abs(np.mean(lev[i:i + 2]) - np.mean(lev[i - 2:i])) > 3.0 and i - cuts[-1] >= 4:
            cuts.append(i)
    cuts.append(len(lev))
    top = float(np.percentile(lev, 95)) if len(lev) else 0.0

    def band(e):                                     # one band, bar by bar, against its own loudest bars
        v = np.array([10 * np.log10(np.mean(e[min(len(e) - 1, int(a * SR / HOP)):max(min(len(e) - 1, int(a * SR / HOP)) + 1, int(b * SR / HOP))]) + 1e-12)
                      for a, b in zip(edges, edges[1:])])
        return v - (float(np.percentile(v, 95)) if len(v) else 0.0)
    lb, lt = band(bass), band(treble)
    sections = []
    for a, b in zip(cuts, cuts[1:]):
        if b <= a:
            continue
        l = float(np.mean(lev[a:b]))
        sec = dict(start=round(float(edges[a]), 3), end=round(float(edges[b]), 3),
                   bars=int(np.count_nonzero((bars >= edges[a]) & (bars < edges[b]))),      # the bars that begin in it
                   level_db=round(l - top, 1), label='loud' if l - top > -3 else 'medium' if l - top > -9 else 'quiet')
        if a >= 2:                                   # what changes where it begins: two bars after against two bars before
            step = [float(np.mean(v[a:a + 2]) - np.mean(v[a - 2:a])) for v in (lev, lb, lt)]
            words = (['louder'] if step[0] >= 3 else ['quieter'] if step[0] <= -3 else []) + \
                    (['the bass comes in'] if step[1] >= 6 else ['the bass drops out'] if step[1] <= -6 else []) + \
                    (['brighter'] if step[2] >= 6 else ['duller'] if step[2] <= -6 else [])
            sec.update(change=', '.join(words), step_db=[round(x, 1) for x in step])
        sections.append(sec)
    if not sections:
        sections = [dict(start=0.0, end=round(dur, 3), bars=int(len(bars)), level_db=0.0, label='medium')]
    lead = len(edges) - 1 - len(bars)                # the stretch before the first bar, when there is one, is no bar
    return dict(file=Path(path).name, seconds=round(dur, 3), tempo_bpm=round(bpm, 2), beats_per_bar=4, analysed=True,
                beats=[round(float(b), 3) for b in beats], bars=[round(float(b), 3) for b in bars], sections=sections, bar_phase=phase,
                bar_levels=[[round(float(lev[i] - top), 1), round(float(lb[i]), 1), round(float(lt[i]), 1)] for i in range(lead, len(lev))])


def grid(tempo, seconds, beats_per_bar=4):
    step = 60.0 / tempo
    beats = [round(i * step, 3) for i in range(int(seconds / step) + 1) if round(i * step, 3) < seconds]     # none at or after the end
    return dict(file=None, seconds=float(seconds), tempo_bpm=float(tempo), beats_per_bar=beats_per_bar, analysed=False, beats=beats,
                bars=beats[::beats_per_bar], sections=[dict(start=0.0, end=float(seconds), bars=len(beats[::beats_per_bar]), level_db=0.0, label='even grid')])


def describe(b):
    f = lambda t: '%d:%04.1f' % (int(t // 60), t % 60)
    L = ['# The music the film is cut to', '',
         ('`%s`: ' % b['file'] if b['file'] else 'No music file is here yet; this is an even grid at the given tempo, a plan: ') +
         '%.1f seconds, %.1f beats a minute, %d beats to the bar; one beat is %.1f frames and one bar %.1f frames at %d frames a second.'
         % (b['seconds'], b['tempo_bpm'], b['beats_per_bar'], 60 / b['tempo_bpm'] * FPS, 60 / b['tempo_bpm'] * FPS * b['beats_per_bar'], FPS), '']
    if b['analysed']:
        L += ['The beats were found by a program from the sound; treat a time as right to about two frames.', '']
    elif not b['file']:
        L += ['Plan in bars and beats, not in seconds. When the music file is there, its beats are found and the cut is moved onto them: '
              'every cut keeps its bar and its beat, and shots get a little shorter or the plan is kept as it is when they would have to '
              'get longer. Nothing is known yet about where the music is loud or quiet.', '']
    if b.get('note'):
        L += [b['note'][:1].upper() + b['note'][1:] + '.', '']
    L += ['## Sections (where the loudness changes)', '', '| from | to | bars | loudness against the loudest part | | what changes where it begins |',
          '|---|---|---|---|---|---|']
    for s in b['sections']:
        L.append('| %s | %s | %d | %+.1f dB | %s | %s |' % (f(s['start']), f(s['end']), s['bars'], s['level_db'], s['label'], s.get('change', '')))
    L += ['', '## Bars (the first beat of each): time and film frame', '']
    row = []
    for i, t in enumerate(b['bars'], 1):
        row.append('%d: %s = frame %d' % (i, f(t), int(round(t * FPS)) + 1))
        if len(row) == 4:
            L.append('- ' + ' | '.join(row)); row = []
    if row:
        L.append('- ' + ' | '.join(row))
    L += ['', 'Every beat is in `beats.json` (`beats`, in seconds). A cut reads as "on the beat" when the first frame of the new shot',
          'is the frame of a beat; cuts on the first beat of a bar are the strongest, and a change of section wants a change of place or of scale.', '']
    if b.get('bar_levels') and len(b['bar_levels']) == len(b['bars']):
        L += ['## Bar by bar: how loud, how much bass, how much treble', '',
              'Each against the loudest bars of its own kind (0 dB): a bar at -12 dB in the bass column has almost no bass.', '',
              '| bar | time | frame | loudness | bass | treble |', '|---|---|---|---|---|---|']
        for i, (t, v) in enumerate(zip(b['bars'], b['bar_levels']), 1):
            L.append('| %d | %s | %d | %+.1f | %+.1f | %+.1f |' % (i, f(t), int(round(t * FPS)) + 1, v[0], v[1], v[2]))
        L.append('')
    return '\n'.join(L)


def even(b):
    """The even grid nearest to the beats: (time of the first beat, seconds per beat, how far the beats lie from
    it at most, in frames). A grid that was made even is itself; in a file the last bars, where a tracker is least
    sure, are left out of the fit."""
    bt = [float(x) for x in b.get('beats') or []]
    step = 60.0 / float(b['tempo_bpm'])
    if not b.get('analysed') or len(bt) < 8:
        return (bt[0] if bt else 0.0), step, 0.0
    use = bt[:-16] if len(bt) > 64 else bt
    n = len(use)
    mx, my = (n - 1) / 2.0, sum(use) / n
    step = sum((i - mx) * (y - my) for i, y in enumerate(use)) / sum((i - mx) ** 2 for i in range(n))
    first = my - step * mx
    return first, step, max(abs(y - (first + step * i)) for i, y in enumerate(use)) * FPS


def lead(b):
    """How many beats lie before the first beat of the list, back to the one nearest to time 0. A tracker does not
    always give the beat at the very start of a file; places are counted from that beat, listed or not, so that
    "beat 0" means the same in every grid."""
    first, step, worst = even(b)
    bt = b.get('beats') or []
    if worst > STEADY and len(bt) > 1:
        first, step = float(bt[0]), float(bt[1]) - float(bt[0])
    return int(round(first / step)) if step > 0 else 0


def mapper(b):
    """Two functions for a grid: the place of a time, counted in beats from the beat nearest to time 0, and the
    time of such a place. Music whose beats lie within STEADY frames of an even grid is read as that grid (the
    single beats carry the 23 ms steps of the analysis); other music beat by beat, continued evenly before and
    after."""
    first, step, worst = even(b)
    bt = np.array(b.get('beats') or [0.0], float)
    n0 = lead(b)
    if worst <= STEADY or len(bt) < 2:
        first = first - n0 * step
        return (lambda t: (t - first) / step), (lambda p: first + p * step), dict(first_beat=first, tempo=60.0 / step, worst_frames=worst, steady=True)
    idx, n = np.arange(len(bt), dtype=float) + n0, len(bt)

    def place(t):
        if t < bt[0]:
            return float(idx[0] + (t - bt[0]) / (bt[1] - bt[0]))
        if t > bt[-1]:
            return float(idx[-1] + (t - bt[-1]) / (bt[-1] - bt[-2]))
        return float(np.interp(t, bt, idx))

    def time(p):
        if p < idx[0]:
            return float(bt[0] + (p - idx[0]) * (bt[1] - bt[0]))
        if p > idx[-1]:
            return float(bt[-1] + (p - idx[-1]) * (bt[-1] - bt[-2]))
        return float(np.interp(p, idx, bt))
    return place, time, dict(first_beat=float(bt[0]), tempo=60.0 / step, worst_frames=worst, steady=False)


def beat_time(b, bar, beat=1):
    """The time of a bar and a beat (both from 1) as BEATS.md gives it: the beat of the list, so that a reader
    who counts frames with that table and a program that checks a pin agree to the frame. Past the end of the
    list the grid is continued."""
    bt, br = b.get('beats') or [], b.get('bars') or []
    phase = min(range(min(len(bt), 8)), key=lambda i: abs(bt[i] - br[0])) if bt and br else 0      # which beat of the list is bar 1
    i = phase + int(b.get('beats_per_bar') or 4) * (bar - 1) + (beat - 1)
    return float(bt[i]) if 0 <= i < len(bt) else mapper(b)[1](i + lead(b))


def on_beat(starts, b):
    """How the cuts sit on a grid. starts: the frame (from 0) at which each new part begins, the film's first left out."""
    if not starts or not b.get('beats') or not b.get('bars'):
        return dict(cuts=len(starts), within_1_frame=0, on_bar=0, median_frames=None)
    bf, br = np.array(b['beats']) * FPS, np.array(b['bars']) * FPS
    d = [float(np.min(np.abs(bf - s))) for s in starts]
    return dict(cuts=len(d), within_1_frame=sum(1 for x in d if x <= 1.01), on_bar=sum(1 for s in starts if np.min(np.abs(br - s)) <= 1.01),
                median_frames=float(np.median(d)))


def starts_of(parts):
    out, k = [], 0
    for p in parts:
        out.append(k)
        k += p['to'] - p['from'] + 1
    return out, k


def conform(parts, planned, real, shift=None, grow=0, room=None, least=12):
    """A cut moved from the grid it was planned on to another. parts: [{clip, from, to}] in film order. Every cut
    keeps its place counted in beats (plus `shift` beats when one is given); a part is shortened at its end and
    never lengthened, unless `grow` frames are allowed and `room` says how many frames its shot still has after
    it; the last part stays whole. All or nothing: when one part would have to grow, or would be left shorter
    than `least` frames, the cut stays as it is and `why` says so. Returns dict(ok, parts, shift, why, rows, ...)."""
    starts, total = starts_of(parts)
    place, _, pinfo = mapper(planned)
    _, time, rinfo = mapper(real)
    res = dict(ok=False, parts=[dict(p) for p in parts], shift=None, why=None, planned=dict(pinfo), real=dict(rinfo), frames_before=total, frames_after=total,
               on_planned_grid=on_beat(starts[1:], planned), before=on_beat(starts[1:], real))
    res['after'] = res['before']

    def attempt(k):
        new = [0] + [int(round(FPS * time(place(s / float(FPS)) + k))) for s in starts[1:]]
        out, rows = [], []
        for i, p in enumerate(parts):
            have = p['to'] - p['from'] + 1
            want = have if i == len(parts) - 1 else new[i + 1] - new[i]
            may = min(int(grow), int(room[i]) if room else 0)
            if want - have > may:
                return None, None, '%s (part %d) would have to grow by %d frames' % (p['clip'], i + 1, want - have)
            if want < least:
                return None, None, '%s (part %d) would be left with %d frames' % (p['clip'], i + 1, want)
            out.append(dict(p, to=p['from'] + want - 1))
            rows.append(dict(clip=p['clip'], start_before=starts[i], start_after=new[i] if i else 0, frames_before=have, frames_after=want,
                             beats=round(place(starts[i] / float(FPS)), 3)))
        return out, rows, None
    why = None
    for k in ([int(shift)] if shift is not None else [0, -1]):       # a first beat that comes a little late: one beat less for the first part
        out, rows, err = attempt(k)
        if out is not None:
            st, n = starts_of(out)
            res.update(ok=True, parts=out, shift=k, rows=rows, frames_after=n, after=on_beat(st[1:], real))
            return res
        why = why or err
    res['why'] = why
    return res


def write(b, out):
    """Both files appear whole or not at all (a reader takes beats.json as the sign that the grid is there)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in (('BEATS.md', describe(b)), ('beats.json', json.dumps(b))):
        tmp = out / ('.%s.%d.tmp' % (name, os.getpid()))
        tmp.write_text(text)
        os.replace(tmp, out / name)
    return b


def main(a):
    a, ff = list(a), None
    if '--ffmpeg' in a:
        i = a.index('--ffmpeg')
        ff = a[i + 1]
        del a[i:i + 2]
    if a and a[0] == '--tempo':
        b = write(grid(float(a[1]), float(a[3])), a[4])
    else:
        b = write(analyse(a[0], ff, tempo=float(a[2]) if len(a) > 2 else None), a[1])
    print('%.1f s, %.1f beats a minute, %d beats, %d bars, %d sections' % (b['seconds'], b['tempo_bpm'], len(b['beats']), len(b['bars']), len(b['sections'])))
    return b


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))      # for own_ffmpeg: the install this file belongs to
    import c2vtree  # noqa: E402,F401
    main(sys.argv[1:])
