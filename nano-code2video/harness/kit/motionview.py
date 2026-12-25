# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Small fast movement of one version of a shot, made visible and measured from a burst of consecutive frames.

Used where a revision is compared with the delivered version and what the note asks for is movement (revise.py): a
still cannot show a tremble, and the lock's strip of four moments cannot either. kit/burst.py renders the burst and
calls make(); a test or a person can call it on any list of consecutive frames:

    python motionview.py OUT.png OUT.json FULL_WIDTH FPS FRAME FRAME ...      (numpy and ffmpeg; no Blender)

What it makes, per version (the two versions are measured apart, with the same fixed scales, so that their pictures
and numbers can be laid side by side):
  the measurement  The picture is cut into a grid of regions. For every pair of consecutive frames the shift of each
                   region is measured by phase correlation, to a fraction of a pixel. A camera move or a subject that
                   travels gives a shift that changes slowly from pair to pair, also where it speeds up or slows
                   down; what is left when that slow part (a curve of the second degree through the shifts of the
                   burst) is taken away is the tremble. Per region: its rms
                   and its peak, in pixels of the full frame, and how often it turns back in a second. A region
                   without texture (sky) cannot be measured and is left out. So is a region whose shifts do not
                   add up (the shift over two frames is not the sum of the two shifts over one: content that is
                   too fast or blurred to follow, or two movements in one region): a number from it would be
                   noise, and a large one.
  the picture      above, difference pictures of four pairs of consecutive frames, every difference multiplied by
                   the same fixed number: what does not move from one frame to the next is black, an edge that moves
                   is a bright line, the wider the further it moved. Below, a chart of the tremble of the region
                   that trembles most (orange: sideways, blue: up and down), of the one in the middle of the
                   measured regions (thin, white) and of the one that trembles least (grey), one step per pair
                   of frames; the grid lines are GRID_PX full-frame pixels apart and the chart ends at +-SPAN_PX
                   (a larger tremble runs along the edge).
  the whole shot   A burst is a few frames; on those a vibration made of one fixed frequency and the irregular
                   tremble of air look alike. So the movement is also taken over every frame of the shot, from
                   the scene itself and without a render (kit/track.py: the screen path of a point of the scene
                   in each region). whole() takes from each path its own slow travel (at each frame a curve of
                   the third degree through about SLOW_S seconds around it: a pan, a pass, a thing that speeds
                   up are travel) and measures what is left, the fast part (what turns more than about once a
                   second), for the near third of the regions and the
                   far third: its rms and peak and its step from frame to frame, in pixels of the full frame; how
                   regular it is (the share of its power in its strongest frequency and in its three strongest,
                   how evenly strong it is over the shot, how well it returns within 12 frames once it has turned away from itself, how alike
                   the spectra of the shot's two halves are); how much of it lies along one line; and how far
                   near and far move against each other. The slow travel itself is measured too: a steady
                   travel (a curve of the second degree through the whole shot: a camera move) is taken out of
                   it, and what is left is how the picture wanders, peak to peak, for near, for far and for near
                   against far. A movement is seen in two ways: as a fast shiver or as slow wandering of a clear
                   size (CLEAR seen jumps or more peak to peak); a small fast part with a clear slow part is a
                   movement, and only a shot in which neither is there is "none". Real footage from the air has
                   most of its size in the slow part. One sentence says it in plain words (say()). The
                   limits were chosen on made-up series (tests/more/motion_trace.py) and on real shots: a sine
                   has all its power in one frequency (share 1.0) and repeats (0.9 after one period); two or
                   three fixed sines have it in three (0.95 or more), their two halves have the same spectrum
                   (1.0) and they repeat (0.7 or more); a real camera shaken by two sines measured 0.65 to 0.83
                   in one frequency and repeated 0.54 to 0.69. Noise that never repeats, even or in gusts, has
                   0.1 to 0.45 in its strongest frequency and repeats under 0.4. Regular: it repeats (REPEAT or
                   more), the shot shows the rhythm TURNS times or more, and REG_ONE or more of it is one frequency, or
                   REG_FEW or more is three with halves alike (SAME). A rhythm is looked for at LOW_HZ or faster
                   (under that it is what the slow fit let through of the travel), and its share is of the whole
                   fast part. The kit's own tremble (kit/tremble.py, every preset, 48 to 209 frames) is never
                   called regular by these limits (tests/more/motion_tremble.py). Irregular: under IRREG in one frequency and it does not repeat. Whether its
                   strength is even (its variation under EVEN) is said, and decides nothing: steady noise is
                   even too. Each group's fast part is the median of its points', so one point that a passing
                   thing carries away does not speak for it; if one group is a regular vibration, the sentence
                   is about that group.
                   The picture gets a third band: the fast part over the whole shot, near (orange sideways, blue
                   up and down) and far (white, grey), with the frames of the burst marked.
Nothing here judges. The numbers go into the question of the judges of this view and into the record.

    python motionview.py --track TRACK.json        the whole-shot numbers and the sentence for one track (numpy only)"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

FFMPEG = '/home/c2v/bin/ffmpeg'
ROWS, COLS = 3, 4          # the regions
GAIN = 6.0                 # what a difference between two consecutive frames is multiplied by in the picture
SPAN_PX, GRID_PX = 8.0, 2.0  # the chart: its half height and the distance of its grid lines, in pixels of the full frame
MIN_TEXTURE = 0.012        # standard deviation of the luma (0..1) below which a region cannot be measured
CLOSE_PX, CLOSE_SHARE = 1.0, 0.1   # a region is measured only where the shift over two frames is the sum of the two shifts over one, to this many pixels of the burst's pictures or this share of the shift
SEEN = 1000.0              # a jump of the frame's width / SEEN from one frame to the next is about what a viewer begins to see when the film plays
TREND = 2                  # the degree of the curve that is taken out of the shifts of a burst as travel: a steady speed and an even change of it
SLOW_S = 1.0               # the whole shot: the slow travel of a path is a curve of the third degree through about this many seconds around each frame; the rest is the fast part
LOW_HZ = 2.0               # ... rhythms slower than this (turns a second) are not counted in the fast part's shares
QUIET = 0.1                # ... a fast part whose step from frame to frame stays under this share of the seen jump is no fast movement
REG_ONE, REG_FEW, SAME, REPEAT, IRREG, EVEN = 0.6, 0.9, 0.9, 0.5, 0.45, 0.35   # ... the limits of "regular" and "irregular" (see the head of this file)
TURNS = 5.0                # ... a rhythm that the shot shows fewer times than this cannot be told from chance: it is not called regular
AS_ONE = 0.3               # ... near and far move as one when what is between them is under this share of the larger
CLEAR, SLIGHT = 1.5, 0.5   # ... the slow part beyond a steady travel is of a clear size from this many seen jumps peak to peak, and none under this many


def read(path, ffmpeg=None):
    """A picture file as luma, float32 [h, w] in 0..1."""
    p = subprocess.run([ffmpeg or FFMPEG, '-v', 'error', '-i', str(path), '-vf', 'format=gray', '-frames:v', '1', '-f', 'image2pipe',
                        '-c:v', 'pgm', '-'], capture_output=True)
    if p.returncode or not p.stdout.startswith(b'P5'):
        raise RuntimeError('cannot read %s: %s' % (path, p.stderr.decode(errors='replace')[-200:]))
    head = p.stdout.split(b'\n', 3)                 # P5 / W H / 255 / data
    w, h = (int(x) for x in head[1].split())
    return np.frombuffer(head[3][:w * h], np.uint8).reshape(h, w).astype(np.float32) / 255.0


def write(path, rgb, ffmpeg=None):
    """rgb: uint8 [h, w, 3] -> a PNG file."""
    h, w = rgb.shape[:2]
    p = subprocess.run([ffmpeg or FFMPEG, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-i', '-',
                        '-frames:v', '1', str(path)], input=np.ascontiguousarray(rgb).tobytes(), capture_output=True)
    if p.returncode:
        raise RuntimeError('cannot write %s: %s' % (path, p.stderr.decode(errors='replace')[-200:]))


def shift(a, b):
    """How far the content of b lies from where it is in a: (dx, dy) in pixels, positive to the right and down, and
    how sharp the answer is (the peak of the correlation over its mean level; below about 5 it is not to be trusted)."""
    h, w = a.shape
    win = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
    fa, fb = np.fft.rfft2((a - a.mean()) * win), np.fft.rfft2((b - b.mean()) * win)
    r = np.conj(fa) * fb
    r /= np.abs(r) + 1e-6
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
    r *= np.exp(-(fx * fx + fy * fy) / (2 * 0.18 ** 2))          # the finest detail is noise from frame to frame: weigh it down
    c = np.fft.irfft2(r, s=(h, w))
    iy, ix = np.unravel_index(int(np.argmax(c)), c.shape)
    peak = float(c[iy, ix])

    def frac(m, z, p):
        m, z, p = (np.log(max(float(v), 1e-9)) for v in (m, z, p))       # the peak is close to a Gaussian
        d = m - 2 * z + p
        return 0.0 if abs(d) < 1e-12 else float(np.clip(0.5 * (m - p) / d, -0.5, 0.5))
    dy = iy + frac(c[(iy - 1) % h, ix], peak, c[(iy + 1) % h, ix])
    dx = ix + frac(c[iy, (ix - 1) % w], peak, c[iy, (ix + 1) % w])
    dy, dx = (dy - h if dy > h / 2 else dy), (dx - w if dx > w / 2 else dx)
    return dx, dy, peak / (float(np.abs(c).mean()) + 1e-9)


def regions(h, w):
    """The grid: [(name, y0, y1, x0, x1)], rows from the top (a, b, c), columns from the left (1..)."""
    out = []
    for i in range(ROWS):
        for j in range(COLS):
            out.append(('%s%d' % ('abcdefgh'[i], j + 1), i * h // ROWS, (i + 1) * h // ROWS, j * w // COLS, (j + 1) * w // COLS))
    return out


def measure(frames, scale=1.0, fps=24.0):
    """frames: the luma of consecutive frames (each [h, w]). scale: full-frame pixels per pixel of these pictures.
    Returns the measurement (see the head of this file); every length in pixels of the full frame."""
    n = len(frames)
    if n < 4:
        raise ValueError('a burst needs four consecutive frames or more, got %d' % n)
    h, w = frames[0].shape
    rows, t = [], np.arange(n - 1, dtype=np.float64)
    for name, y0, y1, x0, x1 in regions(h, w):
        tiles = [f[y0:y1, x0:x1] for f in frames]
        texture = float(np.mean([x.std() for x in tiles]))
        if texture < MIN_TEXTURE:
            rows.append(dict(region=name, measured=False, why='no texture'))
            continue
        s = np.array([shift(tiles[k], tiles[k + 1]) for k in range(n - 1)], np.float64)       # [pairs, (dx, dy, sharp)]
        if float(np.median(s[:, 2])) < 5.0:
            rows.append(dict(region=name, measured=False, why='no clear shift'))
            continue
        two = np.array([shift(tiles[k], tiles[k + 2])[:2] for k in range(n - 2)], np.float64)
        gap = np.hypot(*(two - s[:-1, :2] - s[1:, :2]).T)
        if bool(np.any(gap > np.maximum(CLOSE_PX, CLOSE_SHARE * np.hypot(*two.T)))):
            rows.append(dict(region=name, measured=False, why='no consistent shift', gap=round(float(gap.max()) * scale, 2)))
            continue
        d = s[:, :2] * scale
        deg = min(TREND, n - 3)
        trend = np.stack([np.polyval(np.polyfit(t, d[:, k], deg), t) for k in (0, 1)], axis=1)  # the slow part: a move, a pan, a thing that speeds up
        e = d - trend
        mag = np.hypot(e[:, 0], e[:, 1])
        main = e[:, int(np.argmax(e.std(axis=0)))]
        turns = int(np.sum(np.diff(np.sign(main[np.abs(main) > 0.05 * max(1e-9, np.abs(main).max())])) != 0))
        rows.append(dict(region=name, measured=True, rms=round(float(np.sqrt(np.mean(mag ** 2))), 3), peak=round(float(mag.max()), 3),
                         reversals_per_s=round(turns * fps / max(1, n - 2), 1),
                         travel=round(float(np.hypot(*trend.mean(axis=0))), 3),                 # the slow part, pixels a frame
                         trace=[[round(float(x), 3), round(float(y), 3)] for x, y in e]))
    got = [r for r in rows if r['measured']]
    seen = w * scale / SEEN
    out = dict(frames=n, pairs=n - 1, size=[w, h], scale=round(float(scale), 4), fps=fps, regions=rows, of=len(rows), measured=len(got),
               seen_px=round(float(seen), 3))
    if got:
        ranked = sorted(got, key=lambda r: r['rms'])
        pick = lambda r: {k: r[k] for k in ('region', 'rms', 'peak', 'reversals_per_s', 'travel')}
        # most, least: the measured regions that jump most and least; middle: the one in the middle of them (a camera
        # that trembles moves all of the picture: the middle region then jumps too; a thing that trembles moves a few)
        out.update(most=pick(ranked[-1]), least=pick(ranked[0]), middle=pick(ranked[(len(ranked) - 1) // 2]),
                   median_rms=round(float(np.median([r['rms'] for r in got])), 3), above_seen=sum(1 for r in got if r['rms'] >= seen))
    # how much of the picture changes from one frame to the next at all (moving things and tremble alike)
    diffs = [np.abs(frames[k + 1] - frames[k]) for k in range(n - 1)]
    out['change'] = round(float(np.mean([d.mean() for d in diffs])), 5)
    return out


def _slow(p, win, deg=3):
    """The slow travel of a series: at each frame the value of a curve of the third degree fitted to the `win` frames
    around it (at the ends: to the first and the last `win` frames). A pan, a pass close by, a thing that speeds up
    are travel; what turns more often than about once in `win` frames is left over."""
    n = len(p)
    win = max(5, min(int(win) | 1, n if n % 2 else n - 1))
    half, deg = win // 2, min(deg, win - 2)
    P = np.linalg.pinv(np.vander(np.arange(win) - half, deg + 1, increasing=True).astype(np.float64))      # [deg + 1, win]
    out = np.empty(n, np.float64)
    out[half:n - half] = np.convolve(p, P[0][::-1], mode='valid')
    for i in list(range(half)) + list(range(n - half, n)):
        lo = 0 if i < half else n - win
        out[i] = np.polyval((P @ p[lo:lo + win])[::-1], i - (lo + half))
    return out


def _parts(path, fps):
    """path: [n, 2] in pixels -> (the slow part beyond a steady travel, the fast part), each [n, 2]. The slow travel of
    the path is _slow(); a steady travel (a curve of the degree TREND through the whole shot: a camera move, a thing
    that passes at an even or evenly changing speed) is taken out of it; what is left of the slow travel is how the
    point wanders. The slow travel is fitted once more for that, because one fit leaves a part of a strong shiver in
    it; its size is read without half a window at each end of the shot (_pp), where the fit sees one side only."""
    win = int(round(SLOW_S * fps)) | 1
    slow = np.stack([_slow(path[:, k], win) for k in (0, 1)], axis=1)
    t = np.arange(len(path), dtype=np.float64)
    calm = np.stack([_slow(slow[:, k], win) for k in (0, 1)], axis=1)       # fitted once more: what a strong shiver leaves in one fit is not slow travel
    steady = np.stack([np.polyval(np.polyfit(t, calm[:, k], min(TREND, len(path) - 2)), t) for k in (0, 1)], axis=1)
    return calm - steady, path - slow


def _pp(e, cut=0):
    """Peak to peak of a series [n, 2] along the line it mostly lies on. cut: frames left out at each end, where the
    slow fit has frames on one side only and takes up part of a strong shiver (not in a shot shorter than four cuts)."""
    if cut and len(e) > 4 * cut:
        e = e[cut:len(e) - cut]
    if float(np.abs(e).max()) < 1e-9:
        return 0.0
    val, vec = np.linalg.eigh(np.cov(e.T))
    m = e @ vec[:, -1]
    return float(m.max() - m.min())


def _numbers(e, fps):
    """The numbers of one fast part e [n, 2]: size, regularity, direction."""
    n = len(e)
    mag = np.hypot(e[:, 0], e[:, 1])
    step = np.hypot(*np.diff(e, axis=0).T)
    out = dict(rms=round(float(np.sqrt(np.mean(mag ** 2))), 3), peak=round(float(mag.max()), 3),
               step_rms=round(float(np.sqrt(np.mean(step ** 2))), 3), step_peak=round(float(step.max()), 3))
    if out['rms'] < 1e-6:
        return dict(out, one=0.0, few=0.0, hz=0.0, even=0.0, repeat=0.0, lag=0, turns=0.0, along=0.0, halves=None)
    val, vec = np.linalg.eigh(np.cov(e.T))
    m = e @ vec[:, -1]
    m = m - m.mean()

    def power(x):
        s = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
        s[0] = 0.0
        return s
    s = power(m)
    # a rhythm is looked for at LOW_HZ or faster: under that it is what the slow fit let through of the travel. Its
    # share is of the whole fast part, so what was let through counts against a rhythm, not for it.
    tot, left, shares, top = float(s.sum()) + 1e-12, np.where(np.fft.rfftfreq(n, 1.0 / fps) >= LOW_HZ, s, 0.0), [], 0
    for i in range(3):                               # the three strongest frequencies, each with its two neighbours (the window spreads a line over three)
        k = int(np.argmax(left))
        lo, hi = max(1, k - 1), min(len(s), k + 2)
        shares.append(float(left[lo:hi].sum()) / tot)
        left[lo:hi] = 0.0
        if i == 0:
            top = k
    L = max(6, int(round(fps / 2)))
    if n > L + 2:
        sq = np.concatenate([[0.0], np.cumsum(mag ** 2)])
        rw = np.sqrt((sq[L:] - sq[:-L]) / L)
        even = float(rw.std() / (rw.mean() + 1e-12))
    else:
        even = 0.0
    den, rep, lag, turned = float(np.dot(m, m)) + 1e-12, 0.0, 0, False
    for k in range(1, min(12, n // 3) + 1):          # a repeat is a return: counted once the series has first turned away from itself
        r = float(np.dot(m[:-k], m[k:])) / den       # (a smooth series is like itself two frames later without repeating)
        turned = turned or r < 0
        if turned and r > rep:
            rep, lag = r, k
    halves = None
    if n >= 32:
        h = n // 2
        a, b = power(m[:h])[1:], power(m[n - h:])[1:]
        if a.std() > 0 and b.std() > 0:
            halves = round(float(np.corrcoef(a, b)[0, 1]), 3)
    if tot < 1e-9:                                   # nothing but what was left of the travel
        shares = [0.0, 0.0, 0.0]
    return dict(out, one=round(shares[0], 3), few=round(min(1.0, sum(shares)), 3), hz=round(top * fps / n, 2), even=round(even, 3),
                repeat=round(rep, 3), lag=lag, turns=round(n / lag, 1) if lag else 0.0, along=round(float(val[-1] / (val.sum() + 1e-12)), 3), halves=halves)


def kind(x, seen):
    """none, regular, irregular or mixed: what the fast part of one group is (the limits at the head of this file)."""
    if x['step_rms'] < QUIET * seen and x['rms'] < 2 * QUIET * seen:
        return 'none'
    if x['repeat'] >= REPEAT and x.get('turns', TURNS) >= TURNS and (
            x['one'] >= REG_ONE or (x['few'] >= REG_FEW and (x['halves'] is None or x['halves'] >= SAME))):
        return 'regular'
    if x['one'] < IRREG and x['repeat'] < REPEAT:
        return 'irregular'
    return 'mixed'


def _lead(w):
    """The group the sentence is about: one that is a regular vibration if there is one, else the one that moves more."""
    near, far, seen = w['near'], w['far'], w['seen_px']
    reg = [x for x in (near, far) if kind(x, seen) == 'regular']
    return max(reg or [near, far], key=lambda x: x['rms'])


def say(w):
    """The whole-shot measurement in one sentence, as a judge or an author reads it."""
    if not w or not w.get('near'):
        return 'the movement over the whole shot could not be measured'
    near, far, seen = w['near'], w['far'], w['seen_px']
    lead = _lead(w)
    small, big = sorted((near['rms'], far['rms']))
    as_one = small >= 2 * QUIET * seen and w['between']['rms'] < AS_ONE * big
    who = 'the picture' if as_one else 'the near part of the scene' if lead is near else 'the far part of the scene'
    k = kind(lead, seen)
    sp, sb = max(near.get('slow_pp', 0.0), far.get('slow_pp', 0.0)), w['between'].get('slow_pp', 0.0)
    slow = ('the near part of the scene wanders slowly by %.1f px peak to peak beyond a steady travel, the far part by %.1f px, and %.1f px lie between '
            'them' % (near.get('slow_pp', 0.0), far.get('slow_pp', 0.0), sb))
    if k == 'none' and sp < SLIGHT * seen:
        return ('over the whole shot (%d frames) nothing moves beyond a steady travel: the slow part stays within %.1f px peak to peak and the fast '
                'part within %.1f px rms' % (w['frames'], sp, lead['rms']))
    if k == 'none':
        return ('over the whole shot (%d frames) %s: %s, which a viewer sees as movement although nothing shivers (the fast part stays within %.1f px rms)'
                % (w['frames'], slow, 'a slow movement of a clear size' if sp >= CLEAR * seen else 'a slight slow movement', lead['rms']))
    size = '%s moves %.1f px rms and %.1f px at its largest beyond its slow travel, %.1f px rms from one frame to the next' % (
        who, lead['rms'], lead['peak'], lead['step_rms'])
    if k == 'regular':
        strength = 'at an even strength' if lead['even'] < EVEN else 'at a strength that swells and fades'
        if lead['one'] >= REG_ONE:
            how = ('%.0f %% of that movement is one frequency (%.1f times a second) %s, and it repeats every %d frames: a regular '
                   'vibration, as a machine makes, not the irregular movement of air or of a hand' % (100 * lead['one'], lead['hz'], strength, lead['lag']))
        else:
            how = ('%.0f %% of that movement lies in three fixed frequencies %s, the same in both halves of the shot, and it repeats every %d frames: a '
                   'regular vibration made of a few steady rhythms, as a machine makes, not the irregular movement of air or of a hand'
                   % (100 * lead['few'], strength, lead['lag']))
    elif k == 'irregular':
        how = ('it is irregular: no frequency carries more than %.0f %% of it, and its strength %s' % (
            100 * lead['one'], 'comes and goes' if lead['even'] >= EVEN else 'stays even'))
    else:
        how = ('it is neither clearly regular nor clearly irregular: %.0f %% of it is one frequency (%.1f times a second), and its strength %s' % (
            100 * lead['one'], lead['hz'], 'comes and goes' if lead['even'] >= EVEN else 'stays even'))
    line = '' if lead['along'] < 0.85 else '; almost all of it (%.0f %%) lies along one line' % (100 * lead['along'])
    if small < 2 * QUIET * seen:
        par = '; %s stays still (%.1f px rms)' % ('the far part' if lead is near else 'the near part', small)
    elif as_one:
        par = '; the whole picture moves as one: near and far shift alike (%.1f px rms between them)' % w['between']['rms']
    else:
        par = '; near and far move against each other by %.1f px rms' % w['between']['rms']
    under = ('; under it %s' % slow) if sp >= SLIGHT * seen else '; there is no slow movement under it (%.1f px peak to peak): all of it is the fast part' % sp
    return 'over the whole shot (%d frames) %s; %s%s%s%s' % (w['frames'], size, how, line, par, under)


def whole(track, burst=None):
    """track: what kit/track.py wrote (the screen path of one scene point in each region over every frame).
    Returns the whole-shot measurement: frames, fps, seen_px, near, far (each the numbers of _numbers, slow_pp and the
    names of its regions), between (near against far: the fast part and slow_pp), fast (what the fast part is: none,
    regular, irregular, mixed), slow_pp, kind (none: nothing moves beyond a steady travel; slow: it wanders slowly
    and does not shiver; else what the fast part is), line (say()), trace and trace_slow (the fast and the slow part
    of near and of far, for the chart) and burst (the frames the burst showed, if given). None when fewer than 12 frames or 2 regions can
    be followed."""
    fps = float(track.get('fps') or 24.0)
    cells = []
    for c in track.get('cells') or []:
        pts = c.get('path') or []
        if len(pts) >= 12 and all(p is not None for p in pts):
            cells.append((float(c.get('distance') or 0.0), c.get('cell'), np.array(pts, np.float64)))
    if len(cells) < 2:
        return None
    cells.sort(key=lambda c: c[0])
    k = max(1, len(cells) // 3)
    n = min(len(c[2]) for c in cells)
    seen = float(track['size'][0]) / SEEN
    out = dict(frames=n, fps=fps, seen_px=round(seen, 3), first=int(track.get('first') or 1))
    paths = {}
    sway = {}
    cut = int(round(SLOW_S * fps)) // 2
    for key, part in (('near', cells[:k]), ('far', cells[-k:])):
        # the parts of a group: at each frame the median of the parts of its points (one point that a wisp of cloud
        # or a passing thing carries away does not speak for the group; a camera that trembles moves them all)
        both = [_parts(c[2][:n], fps) for c in part]
        sway[key], paths[key] = np.median([x[0] for x in both], axis=0), np.median([x[1] for x in both], axis=0)
        e = paths[key]
        out[key] = dict(_numbers(e, fps), slow_pp=round(_pp(sway[key], cut), 3), regions=[c[1] for c in part],
                        distance=round(float(np.median([c[0] for c in part])), 2))
        out.setdefault('trace', {})[key] = [[round(float(x), 2), round(float(y), 2)] for x, y in e]
        out.setdefault('trace_slow', {})[key] = [[round(float(x), 2), round(float(y), 2)] for x, y in sway[key]]
    out['between'] = dict({q: _numbers(paths['near'] - paths['far'], fps)[q] for q in ('rms', 'peak')}, slow_pp=round(_pp(sway['near'] - sway['far'], cut), 3))
    out['fast'] = kind(_lead(out), seen)             # what the fast part is; `kind` says what the movement is as a whole
    out['slow_pp'] = max(out['near']['slow_pp'], out['far']['slow_pp'])
    out['kind'] = out['fast'] if out['fast'] != 'none' else 'slow' if out['slow_pp'] >= SLIGHT * seen else 'none'
    if burst:
        out['burst'] = [int(burst[0]), int(burst[1])]
    out['line'] = say(out)
    return out


def whole_band(w, width, height=200):
    """The third band of a version's picture: the fast part over the whole shot, uint8 [height, width, 3]. The same
    fixed scale as the chart of the burst (grid lines GRID_PX apart, +-SPAN_PX); the frames of the burst lie in the
    lighter column; near: orange (sideways) and blue (up and down); far: white and grey; dim and thin in the colours
    of near: how near wanders slowly beyond a steady travel."""
    img = np.full((height, width, 3), 18, np.uint8)
    n, first = w['frames'], w.get('first', 1)
    px = lambda i: int(round(20 + i * (width - 40) / max(1, n - 1)))
    mid = height // 2
    py = lambda v: int(round(mid - float(np.clip(v, -SPAN_PX, SPAN_PX)) / SPAN_PX * (mid - 6)))
    if w.get('burst'):
        x0, x1 = px(max(0, w['burst'][0] - first)), px(min(n - 1, w['burst'][1] - first))
        img[:, x0:max(x0 + 2, x1 + 1)] = (44, 44, 52)
    g = GRID_PX
    while g <= SPAN_PX + 1e-9:
        for v in (g, -g):
            img[py(v), ::4] = (70, 70, 70)
        g += GRID_PX
    img[mid, :] = (120, 120, 120)
    fps = w.get('fps') or 24.0
    for sec in range(1, int((n - 1) / fps) + 1):     # a tick at every whole second
        img[mid - 8:mid + 9, px(int(round(sec * fps)))] = (150, 150, 150)
    for axis, col in ((0, (150, 95, 40)), (1, (50, 95, 150))):       # the slow part of near, beyond a steady travel: the same colours, dim
        tr = (w.get('trace_slow') or {}).get('near') or []
        for i in range(len(tr) - 1):
            _line(img, px(i), py(tr[i][axis]), px(i + 1), py(tr[i + 1][axis]), col, 1)
    for key, cols, thick in (('far', ((235, 235, 235), (150, 150, 150)), 1), ('near', ((255, 150, 40), (70, 150, 255)), 2)):
        tr = (w.get('trace') or {}).get(key) or []
        for axis in (0, 1):
            for i in range(len(tr) - 1):
                _line(img, px(i), py(tr[i][axis]), px(i + 1), py(tr[i + 1][axis]), cols[axis], thick)
    return img


def _line(img, x0, y0, x1, y1, col, thick=2):
    k = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs, ys = np.linspace(x0, x1, k).round().astype(int), np.linspace(y0, y1, k).round().astype(int)
    h, w = img.shape[:2]
    for dy in range(-(thick // 2), thick - thick // 2):
        for dx in range(-(thick // 2), thick - thick // 2):
            ok = (xs + dx >= 0) & (xs + dx < w) & (ys + dy >= 0) & (ys + dy < h)
            img[ys[ok] + dy, xs[ok] + dx] = col


def picture(frames, m, width=1600):
    """The view of one version: uint8 [H, width, 3]. Above the difference pictures of four pairs, below the chart of
    the burst, and below that the fast part over the whole shot where it was measured (m['whole'])."""
    n = len(frames)
    h, w = frames[0].shape
    step = max(1, int(np.ceil(w / (width // 2))))            # no scaling filter: every `step`-th pixel after a box mean
    def small(d):
        hh, ww = d.shape[0] // step * step, d.shape[1] // step * step
        return d[:hh, :ww].reshape(hh // step, step, ww // step, step).max(axis=(1, 3))      # the brightest: a thin moving edge stays visible
    pairs = sorted({int(round(x)) for x in np.linspace(0, n - 2, 4)})
    tiles = [small(np.clip(np.abs(frames[k + 1] - frames[k]) * GAIN, 0, 1)) for k in pairs]
    while len(tiles) < 4:
        tiles.append(np.zeros_like(tiles[0]))
    th, tw = tiles[0].shape
    gap = 6
    W_ = 2 * tw + gap
    top = np.zeros((2 * th + gap, W_), np.float32)
    for i, t_ in enumerate(tiles):
        y, x = (i // 2) * (th + gap), (i % 2) * (tw + gap)
        top[y:y + th, x:x + tw] = t_
    top = np.repeat((top * 255).astype(np.uint8)[:, :, None], 3, axis=2)
    for i in range(1, ROWS):                                   # the grid of the regions, faint, on every difference picture
        for ty in (0, th + gap):
            top[ty + i * th // ROWS, :, :] = np.maximum(top[ty + i * th // ROWS, :, :], 40)
    for j in range(1, COLS):
        for tx in (0, tw + gap):
            top[:, tx + j * tw // COLS, :] = np.maximum(top[:, tx + j * tw // COLS, :], 40)
    ch = max(200, th // 2)
    chart = np.full((ch, W_, 3), 18, np.uint8)
    mid = ch // 2
    py = lambda v: int(round(mid - float(np.clip(v, -SPAN_PX, SPAN_PX)) / SPAN_PX * (mid - 6)))
    g = GRID_PX
    while g <= SPAN_PX + 1e-9:
        for v in (g, -g):
            chart[py(v), ::4] = (70, 70, 70)
        g += GRID_PX
    chart[mid, :] = (120, 120, 120)
    by = {r['region']: r for r in m['regions'] if r.get('measured')}
    px = lambda k: int(round(20 + k * (W_ - 40) / max(1, m['pairs'] - 1)))
    for key, cols in (('least', ((110, 110, 110), (80, 80, 80))), ('middle', ((235, 235, 235), (170, 170, 170))), ('most', ((255, 150, 40), (70, 150, 255)))):
        r = by.get((m.get(key) or {}).get('region'))
        if not r:
            continue
        for axis in (0, 1):
            tr = [p[axis] for p in r['trace']]
            for k in range(len(tr) - 1):
                _line(chart, px(k), py(tr[k]), px(k + 1), py(tr[k + 1]), cols[axis], 3 if key == 'most' else 1 if key == 'middle' else 2)
            for k in range(len(tr)):
                _line(chart, px(k), py(tr[k]) - 3, px(k), py(tr[k]) + 3, cols[axis], 3)
    parts = [top, np.full((gap, W_, 3), 0, np.uint8), chart]
    if isinstance(m.get('whole'), dict) and m['whole'].get('trace'):
        parts += [np.full((gap, W_, 3), 0, np.uint8), whole_band(m['whole'], W_, ch)]
    return np.concatenate(parts, axis=0)


def make(paths, out_png, out_json, full_width, fps=24.0, first=None, ffmpeg=None, track=None):
    """Measure the consecutive frames in `paths`, write the picture and the numbers. first: the number of the first
    frame in the shot (for the record). track: what kit/track.py found over the whole shot, if it was made: its
    measurement goes into the numbers (`whole`) and into the picture. Returns the measurement."""
    frames = [read(p, ffmpeg) for p in paths]
    if len({f.shape for f in frames}) != 1:
        raise ValueError('the frames of a burst differ in size')
    m = measure(frames, scale=float(full_width) / frames[0].shape[1], fps=float(fps))
    if first is not None:
        m['shot_frames'] = [int(first), int(first) + len(frames) - 1]
    m.update(gain=GAIN, span_px=SPAN_PX, grid_px=GRID_PX)
    if track:
        try:
            w = whole(track, burst=m.get('shot_frames'))
            if w:
                m['whole'] = w
        except Exception as exc:                     # the burst stands without it
            m['whole_error'] = repr(exc)[:200]
    write(out_png, picture(frames, m), ffmpeg)
    Path(out_json).write_text(json.dumps(m, indent=1))
    return m


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--track':                      # the whole-shot numbers of one track (kit/track.py), for an author
        got = whole(json.loads(Path(a[1]).read_text()))
        if not got:
            sys.exit('too few frames or regions could be followed')
        print(json.dumps({k: got[k] for k in ('frames', 'fps', 'seen_px', 'kind', 'fast', 'slow_pp', 'near', 'far', 'between')}, indent=1))
        print(got['line'])
        sys.exit(0)
    got = make(a[4:], a[0], a[1], float(a[2]), float(a[3]), ffmpeg=__import__('os').environ.get('FFMPEG'))
    print(json.dumps({k: got.get(k) for k in ('frames', 'of', 'measured', 'above_seen', 'seen_px', 'most', 'middle', 'least', 'median_rms', 'change')}))
