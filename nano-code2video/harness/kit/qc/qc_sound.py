# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sound measures of the quality check: is there sound, is it as long as the picture, does it clip, does it drop
out for a moment, does its level jump. As with the picture, a level is judged against the track around it, not
against a fixed loudness: a quiet film and a loud one are treated alike."""
import numpy as np


def db(x):
    return 20.0 * np.log10(np.maximum(x, 1e-9))


def levels(x, rate, ms):
    """RMS level in dBFS of consecutive windows of MS milliseconds, the loudest channel of each window."""
    n = max(1, int(round(rate * ms / 1000.0)))
    m = x.shape[0] // n
    if m == 0:
        return np.zeros(0), n
    e = (x[:m * n].astype(np.float64) ** 2).reshape(m, n, x.shape[1]).mean(1).max(1)
    return db(np.sqrt(e)), n


def true_peak(x, over=4, half=24, beta=8.0):
    """(the largest magnitude of the sound in dB, between its samples too; the sample it lies at). Three more points
    are made between two samples, each by a windowed sinc of 2 * half + 1 taps (a Kaiser window, every set of taps
    divided by its sum); the ends of the sound are included. These are the taps of the harness's own measure of a
    master (masterpeak.py); the kit keeps a copy because it also runs where the harness is not (a session's own
    folder), and a test of the harness holds the two together."""
    best, at = 0.0, 0
    if not x.size:
        return float(db(best)), at
    k = np.arange(-half, half + 1)
    hs = []
    for p in range(1, over):
        t = k + p / float(over)
        h = np.sinc(t) * np.i0(beta * np.sqrt(np.maximum(0.0, 1 - (t / (half + 1)) ** 2))) / np.i0(beta)
        hs.append(h / h.sum())
    for c in range(x.shape[1]):
        col = x[:, c].astype(np.float64)
        m = np.abs(col)
        i = int(m.argmax())
        if m[i] > best:
            best, at = float(m[i]), i
        for h in hs:
            y = np.abs(np.convolve(col, h))
            i = int(y.argmax())
            if y[i] > best:
                best, at = float(y[i]), i - half
    return float(db(best)), int(max(0, min(x.shape[0] - 1, at)))


def running_median(v, half):
    if v.size == 0:
        return v
    pad = np.concatenate([np.full(half, v[0]), v, np.full(half, v[-1])])
    return np.median(np.lib.stride_tricks.sliding_window_view(pad, 2 * half + 1), axis=-1)


def analyse(x, rate, T, frames=None, fps=None, cuts=()):
    """Findings in a sound track X (n x channels float32). FRAMES and FPS give the length of the picture; CUTS are
    the film frames (from 0) at which a new shot begins. Times in the findings are seconds from the start."""
    out = []
    n = x.shape[0]
    secs = n / float(rate) if rate else 0.0
    facts = dict(rate=rate, channels=int(x.shape[1]) if x.ndim == 2 else 0, seconds=round(secs, 4), samples=int(n))
    if n == 0:
        out.append(dict(kind='sound_empty', severity='review', time=[0, 0], measure={}, why='the sound stream holds no samples',
                        advice='check the mix and the encode'))
        return out, facts
    peak = float(np.abs(x).max())
    rms = float(np.sqrt((x.astype(np.float64) ** 2).mean()))
    facts.update(peak_dbfs=round(float(db(peak)), 2), rms_dbfs=round(float(db(rms)), 2))
    if frames and fps:
        want = frames / float(fps)
        facts.update(picture_seconds=round(want, 4), longer_by_s=round(secs - want, 4))
        if abs(secs - want) > T['sound_len_frames'] / float(fps):
            out.append(dict(kind='sound_length', severity='review', time=[min(secs, want), max(secs, want)],
                            measure=dict(sound_s=round(secs, 4), picture_s=round(want, 4), differ_frames=round((secs - want) * fps, 2)),
                            why='the sound is %.3f s %s than the picture' % (abs(secs - want), 'longer' if secs > want else 'shorter'),
                            advice='cut or pad the mix to the frame count times the frame duration'))
    if db(peak) < T['silence_dbfs']:
        out.append(dict(kind='sound_silent', severity='review', time=[0, secs], measure=dict(peak_dbfs=facts['peak_dbfs']),
                        why='the track is silent from start to end (peak %.1f dBFS)' % facts['peak_dbfs'], advice='check that the mix reached the master'))
        return out, facts

    # ---- clipping: several samples in a row at full scale
    full = (np.abs(x) >= T['clip_level']).any(1)
    if full.any():
        idx = np.nonzero(full)[0]
        brk = np.nonzero(np.diff(idx) > 1)[0]
        starts, ends = np.concatenate([[idx[0]], idx[brk + 1]]), np.concatenate([idx[brk], [idx[-1]]])
        runs = [(int(a), int(b)) for a, b in zip(starts, ends) if b - a + 1 >= T['clip_run']]
        if runs:
            longest = max(b - a + 1 for a, b in runs)
            out.append(dict(kind='sound_clipping', severity='review', time=[round(runs[0][0] / rate, 3), round(runs[-1][1] / rate, 3)],
                            measure=dict(runs=len(runs), longest_samples=longest, first_s=round(runs[0][0] / rate, 3)),
                            why='%d places where %d or more samples in a row sit at full scale' % (len(runs), T['clip_run']),
                            advice='lower the mix or limit it before the encode'))

    # ---- a peak between the samples that is over the ceiling (only where a ceiling was set: T['ceiling_dbtp'])
    if T.get('ceiling_dbtp') is not None:
        tp, at = true_peak(x)
        facts['true_peak_dbtp'] = round(tp, 2)
        if tp > T['ceiling_dbtp']:
            out.append(dict(kind='sound_true_peak', severity='review', time=[round(at / float(rate), 3), round(at / float(rate), 3)],
                            measure=dict(true_peak_dbtp=tp, ceiling_dbtp=T['ceiling_dbtp'], over_db=tp - T['ceiling_dbtp'],
                                         sample_peak_dbfs=facts['peak_dbfs']),
                            why='the sound peaks at %+.4f dBTP, %.4f dB over the ceiling of %.1f dBTP' % (tp, tp - T['ceiling_dbtp'], T['ceiling_dbtp']),
                            advice='lower the mix by that much and a little more and encode the sound again '
                                   '(the film driver does it with master_peak "fix")'))

    # ---- a short drop-out: the level falls far under the level around it and comes back
    lv, w = levels(x, rate, 10.0)
    if lv.size >= 20:
        ref = running_median(lv, 100)                                   # the level of the second before and after
        low = lv < ref - T['gap_drop_db']
        i = 0
        while i < lv.size:
            if low[i]:
                j = i
                while j + 1 < lv.size and low[j + 1]:
                    j += 1
                ms = (j - i + 1) * 10.0
                before, after = lv[max(0, i - 5):i], lv[j + 1:j + 6]
                if T['gap_min_ms'] <= ms <= T['gap_max_ms'] and before.size and after.size and float(np.median(ref[i:j + 1])) > T['silence_dbfs'] + T['gap_drop_db'] / 2:
                    inside = float(lv[i:j + 1].max())
                    if min(float(before.max()), float(after.max())) >= inside + T['gap_drop_db'] / 2:
                        t0 = i * w / rate
                        out.append(dict(kind='sound_gap', severity='review', time=[round(t0, 3), round(t0 + ms / 1000.0, 3)],
                                        measure=dict(ms=ms, inside_dbfs=round(inside, 1), around_dbfs=round(float(np.median(ref[i:j + 1])), 1)),
                                        why='the sound drops out for %.0f ms (%.0f dB under the sound around it)' % (ms, float(np.median(ref[i:j + 1])) - inside),
                                        advice='a join in the mix without a cross-fade, or a clip that starts late: check the edit point'))
                i = j + 1
            else:
                i += 1

    # ---- a level that jumps from one moment to the next and stays
    lv100, w100 = levels(x, rate, 100.0)
    k = 3
    gaps = [f['time'] for f in out if f['kind'] == 'sound_gap']
    jumps = []
    if lv100.size >= 4 * k:
        med = np.median(np.lib.stride_tricks.sliding_window_view(lv100, k), axis=-1)          # med[i] = median(lv[i:i+k])
        cnt = lv100.size - 2 * k + 1
        d = med[k:k + cnt] - med[0:cnt]                                                        # the jump sits before window i + k
        s = max(1.4826 * float(np.median(np.abs(d - np.median(d)))), T['jump_floor_db'])
        edge = np.abs(lv100[k:k + cnt] - lv100[k - 1:k - 1 + cnt])
        cand = (np.abs(d) >= T['jump_db']) & (np.abs(d) >= T['jump_z'] * s) & (edge >= T['jump_abrupt'] * np.abs(d))
        cut_s = [c / float(fps) for c in cuts] if fps else []
        i = 0
        while i < cnt:
            if cand[i]:
                j = i
                while j + 1 < cnt and cand[j + 1] and np.sign(d[j + 1]) == np.sign(d[i]):
                    j += 1
                b = i + int(np.argmax(np.abs(d[i:j + 1])))
                t0 = (b + k) * w100 / rate
                # the exact moment, to 10 ms: the largest change between neighbouring 10 ms windows near it
                a0, a1 = max(1, int(t0 * 100) - 10), min(lv.size - 1, int(t0 * 100) + 10)
                if a1 > a0:
                    t0 = (a0 + int(np.argmax(np.abs(np.diff(lv[a0 - 1:a1 + 1]))))) * w / rate
                near = min((abs(t0 - c) for c in cut_s), default=None)
                at_cut = near is not None and near <= T['jump_cut_frames'] / float(fps)
                quiet = float(min(med[b], med[b + k]))
                if any(g[0] - 0.15 <= t0 <= g[1] + 0.15 for g in gaps):         # an edge of a drop-out already listed
                    i = j + 1
                    continue
                jumps.append(dict(kind='sound_jump', severity='review', time=[round(t0, 3), round(t0, 3)], at_cut=bool(at_cut),
                                measure=dict(db=round(float(d[b]), 1), z=round(float(abs(d[b]) / s), 1), before_dbfs=round(float(med[b]), 1),
                                             after_dbfs=round(float(med[b + k]), 1), from_silence=bool(quiet < T['silence_dbfs'])),
                                why='the level %s by %.0f dB within a tenth of a second%s' % ('rises' if d[b] > 0 else 'falls', abs(d[b]), ' at a cut' if at_cut else ''),
                                advice=('a hard join of two sounds at the cut: fade across it, or let one sound run under both shots' if at_cut else
                                        'a sound that starts or stops without a fade; fine if it is an event in the picture')))
                i = j + 1
            else:
                i += 1
    # a fall and the rise that follows it shortly are one event: the level dips and comes back
    i = 0
    while i < len(jumps):
        a = jumps[i]
        b = jumps[i + 1] if i + 1 < len(jumps) else None
        if b is not None and a['measure']['db'] < 0 < b['measure']['db'] and (b['time'][0] - a['time'][0]) * 1000.0 <= T['gap_max_ms']:
            # how long: the 10 ms windows around the lowest one that stay under the middle between it and the sound around
            i0, i1 = max(0, int(a['time'][0] * 100) - 10), min(lv.size, int(b['time'][0] * 100) + 11)
            ms = max(10.0, round((b['time'][0] - a['time'][0]) * 1000.0))
            if i1 > i0:
                lo = i0 + int(np.argmin(lv[i0:i1]))
                mid = 0.5 * (float(lv[lo]) + min(a['measure']['before_dbfs'], b['measure']['after_dbfs']))
                p0, p1 = lo, lo
                while p0 - 1 >= 0 and lv[p0 - 1] < mid:
                    p0 -= 1
                while p1 + 1 < lv.size and lv[p1 + 1] < mid:
                    p1 += 1
                ms = (p1 - p0 + 1) * 10.0
            out.append(dict(kind='sound_gap', severity='review', time=[a['time'][0], b['time'][0]], at_cut=bool(a['at_cut'] or b['at_cut']),
                            measure=dict(ms=ms, fall_db=a['measure']['db'], rise_db=b['measure']['db'], before_dbfs=a['measure']['before_dbfs'],
                                         inside_dbfs=a['measure']['after_dbfs'], after_dbfs=b['measure']['after_dbfs']),
                            why='the level dips by %.0f dB for about %.0f ms and comes back%s' % (
                                abs(a['measure']['db']), ms, ' at a cut' if (a['at_cut'] or b['at_cut']) else ''),
                            advice='a join in the mix without a cross-fade, or a clip that starts late: check the edit point'))
            i += 2
        else:
            out.append(a)
            i += 1
    return out, facts


def curve(x, rate, t0, t1, width, height):
    """A small picture (HEIGHT x WIDTH, values 0..1) of the level between T0 and T1 seconds: one bar per column,
    from -80 dBFS at the bottom to 0 at the top. Columns outside the track stay empty."""
    img = np.zeros((height, width), np.float32)
    a, b = max(0, int(t0 * rate)), min(x.shape[0], int(t1 * rate) + 1)
    if b <= a:
        return img
    mono = np.abs(x[a:b]).max(1).astype(np.float64)
    edges = ((t0 + (t1 - t0) * np.arange(width + 1) / float(width)) * rate).astype(np.int64) - a
    for c in range(width):
        lo, hi = max(0, int(edges[c])), min(mono.size, max(int(edges[c]) + 1, int(edges[c + 1])))
        if hi <= lo:
            continue
        v = float(np.sqrt((mono[lo:hi] ** 2).mean()))
        bar = int(round(float(np.clip((db(v) + 80.0) / 80.0, 0, 1)) * (height - 1)))
        img[height - 1 - bar:, c] = 1.0
    return img
