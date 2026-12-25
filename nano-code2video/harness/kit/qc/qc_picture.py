# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Picture measures of the quality check: what is read from every frame, and what is looked for in a shot.

Nothing here knows a film. Every test compares a frame with its own neighbours and scales the difference twice:
by how much that place changes over the whole shot (a robust spread) and by how much it changes in the frames
around (a running median), so a calm shot is judged strictly and a busy one, or a busy moment, loosely. The few
absolute numbers are floors of visibility in 8-bit codes. All of them are in qc.DEFAULTS and are written into
qc.json with every result.
"""
import zlib

import numpy as np

COLS = 48                      # tiles across the analysis raster (the rows follow from the picture's shape)
REG = (6, 8)                   # regions of the detail measure, rows by columns
LAP = (1.0, 2.0, 4.0, 8.0, 16.0)   # the detail measure is kept above each of these edge strengths; the shot picks one


def features(rgb, prev):
    """One frame (HxWx3 uint8, the analysis raster) and what features() returned as second value for the frame
    before it (or None). Returns (measures of this frame, the value to pass with the next frame)."""
    h, w = rgb.shape[:2]
    a = rgb.astype(np.float32)
    y = a[:, :, 0] * 0.2126 + a[:, :, 1] * 0.7152 + a[:, :, 2] * 0.0722
    tw = max(4, w // COLS)
    rows, cols = max(1, h // tw), max(1, w // tw)

    def tiles(x):
        return x[:rows * tw, :cols * tw].reshape(rows, tw, cols, tw).mean((1, 3))

    ty = tiles(y)
    sd = np.sqrt(np.maximum(tiles(y * y) - ty * ty, 0.0))
    f = dict(ty=ty, rg=tiles(a[:, :, 0] - a[:, :, 1]), bg=tiles(a[:, :, 2] - a[:, :, 1]))
    if prev is not None and prev['y'].shape == y.shape:
        cov = tiles(y * prev['y']) - ty * prev['ty']
        # structure kept: 1 when the tile's pattern is the same; a tile that is flat in both frames keeps its (no)
        # structure, a tile that is flat in one and patterned in the other has lost or gained an edge
        both, none = (sd > 1.0) & (prev['sd'] > 1.0), (sd <= 1.0) & (prev['sd'] <= 1.0)
        f['corr'] = np.where(both, cov / (sd * prev['sd'] + 1e-6), np.where(none, 1.0, 0.0)).astype(np.float32)
        # what a change of level cannot explain: the part of the tile's pattern that is neither a gain nor an offset
        # of the pattern one frame earlier (taken both ways, so that a thing that leaves counts like one that
        # arrives). A light that changes leaves next to nothing here; an edge that moves in leaves a lot.
        v0, v1, c2 = prev['sd'] ** 2, sd ** 2, cov * cov
        fwd = v1 - np.where(v0 > 0.25, c2 / np.maximum(v0, 1e-6), 0.0)
        back = v0 - np.where(v1 > 0.25, c2 / np.maximum(v1, 1e-6), 0.0)
        f['res'] = np.sqrt(np.maximum(np.maximum(fwd, back), 0.0)).astype(np.float32)
        f['mad'] = float(np.abs(y - prev['y']).mean())
    else:
        f['corr'] = np.ones_like(ty)
        f['res'] = np.zeros_like(ty)
        f['mad'] = float('nan')
    # detail: how much edge there is above a strength, on 2x2 means so that grain of one pixel does not count as detail
    y2 = y[:h // 2 * 2, :w // 2 * 2].reshape(h // 2, 2, w // 2, 2).mean((1, 3)) if min(h, w) >= 64 else y
    lap = np.abs(4.0 * y2[1:-1, 1:-1] - y2[:-2, 1:-1] - y2[2:, 1:-1] - y2[1:-1, :-2] - y2[1:-1, 2:])
    rh, rw = max(1, lap.shape[0] // REG[0]), max(1, lap.shape[1] // REG[1])
    lap = lap[:rh * REG[0], :rw * REG[1]]
    f['sharp'] = np.stack([np.maximum(lap - k, 0.0).reshape(REG[0], rh, REG[1], rw).mean((1, 3)) for k in LAP]).astype(np.float32)
    f['lapmed'] = float(np.median(lap[::2, ::2]))
    sub = y[::3, ::3]
    f['mean'] = float(y.mean())
    f['p999'] = float(np.percentile(sub, 99.9))
    f['crc'] = zlib.crc32(rgb.tobytes())
    return f, dict(y=y, ty=ty, sd=sd)


def lite(rgb):
    """The cheap measures of a frame, on the same grid of tiles as features(): enough to compare a master with
    the frames it was cut from."""
    h, w = rgb.shape[:2]
    a = rgb.astype(np.float32)
    y = a[:, :, 0] * 0.2126 + a[:, :, 1] * 0.7152 + a[:, :, 2] * 0.0722
    tw = max(4, w // COLS)
    rows, cols = max(1, h // tw), max(1, w // tw)

    def tiles(x):
        return x[:rows * tw, :cols * tw].reshape(rows, tw, cols, tw).mean((1, 3)).astype(np.float32)

    return dict(ty=tiles(y), rg=tiles(a[:, :, 0] - a[:, :, 1]), bg=tiles(a[:, :, 2] - a[:, :, 1]))


def spread(x, floor=0.0):
    """Robust standard deviation along time (1.4826 x the median distance from the median), never under FLOOR."""
    med = np.median(x, axis=0, keepdims=True)
    return np.maximum(1.4826 * np.median(np.abs(x - med), axis=0), floor)


def running(x, half=5):
    """Running median of x along time over 2*HALF+1 frames (edges repeat)."""
    if x.shape[0] < 3:
        return x
    pad = np.concatenate([np.repeat(x[:1], half, 0), x, np.repeat(x[-1:], half, 0)])
    return np.median(np.lib.stride_tricks.sliding_window_view(pad, 2 * half + 1, axis=0), axis=-1)


def around(x, half=5):
    """Running median of |x|: how lively this place is just now."""
    return running(np.abs(x), half)


def calmer_side(x, half=5):
    """For every frame the smaller of two medians of x: over the HALF frames before it and over the HALF frames
    after it. What is usual next to an event, also when the event is the border between a calm and a busy stretch."""
    n = x.shape[0]
    if n < 3:
        return x
    pad = np.concatenate([np.repeat(x[:1], half, 0), x, np.repeat(x[-1:], half, 0)])
    med = np.median(np.lib.stride_tricks.sliding_window_view(pad, half, axis=0), axis=-1)      # med[i]: frames i-half .. i-1
    return np.minimum(med[0:n], med[half + 1:half + 1 + n])


def starts(length, size, stride):
    """Where regions of SIZE tiles begin along an axis of LENGTH tiles: every STRIDE tiles, and the last one flush."""
    last = max(0, length - size)
    return sorted(set(range(0, last + 1, stride)) | {last})


def regions(x, size, stride):
    """Means of X (time x rows x cols of tiles) over regions of SIZE x SIZE tiles that overlap by STRIDE."""
    c = np.zeros((x.shape[0], x.shape[1] + 1, x.shape[2] + 1))
    c[:, 1:, 1:] = np.cumsum(np.cumsum(x, 1, dtype=np.float64), 2)
    r = np.array(starts(x.shape[1], size, stride))[:, None]
    q = np.array(starts(x.shape[2], size, stride))[None, :]
    hr, hq = min(size, x.shape[1]), min(size, x.shape[2])
    return (c[:, r + hr, q + hq] - c[:, r, q + hq] - c[:, r + hr, q] + c[:, r, q]) / float(hr * hq)


def region_mask(shape, cells, size, stride):
    """The tiles covered by the regions CELLS (a boolean array over regions)."""
    m = np.zeros(shape, bool)
    rs, qs = starts(shape[0], size, stride), starts(shape[1], size, stride)
    for a, b in zip(*np.nonzero(cells)):
        m[rs[a]:rs[a] + size, qs[b]:qs[b] + size] = True
    return m


def box(mask):
    """Bounding box of the True cells as fractions of the picture: [left, top, right, bottom]."""
    r, c = np.nonzero(mask)
    return [round(float(c.min()) / mask.shape[1], 4), round(float(r.min()) / mask.shape[0], 4),
            round(float(c.max() + 1) / mask.shape[1], 4), round(float(r.max() + 1) / mask.shape[0], 4)]


def biggest(mask):
    """The largest 8-connected group of True cells (a mask of the same shape) and its size."""
    lab = np.zeros(mask.shape, np.int32)
    best, best_n, k = 0, 0, 0
    for r0, c0 in zip(*np.nonzero(mask)):
        if lab[r0, c0]:
            continue
        k += 1
        stack, n = [(r0, c0)], 0
        lab[r0, c0] = k
        while stack:
            r, c = stack.pop()
            n += 1
            for rr in (r - 1, r, r + 1):
                for cc in (c - 1, c, c + 1):
                    if 0 <= rr < mask.shape[0] and 0 <= cc < mask.shape[1] and mask[rr, cc] and not lab[rr, cc]:
                        lab[rr, cc] = k
                        stack.append((rr, cc))
        if n > best_n:
            best, best_n = k, n
    return (lab == best) & (best > 0), best_n


def grow(mask, reach):
    """Every True cell of the last two axes spreads REACH cells in each direction (a square)."""
    out = mask.copy()
    for _ in range(reach):
        m = out.copy()
        m[..., 1:, :] |= out[..., :-1, :]
        m[..., :-1, :] |= out[..., 1:, :]
        n = m.copy()
        n[..., :, 1:] |= m[..., :, :-1]
        n[..., :, :-1] |= m[..., :, 1:]
        out = n
    return out


def periodic(frames, least):
    """Events (sorted frame numbers) that come at one fixed interval: (period, the frames in step) for the longest
    run of at least LEAST events that also accounts for half of the events in its span, else None."""
    ev = []
    for t in frames:
        if not ev or t - ev[-1] > 1:
            ev.append(int(t))
    best, s = None, set(ev)
    for i, a in enumerate(ev):
        for b in ev[i + 1:]:
            p = b - a
            if p < 2 or (a - p) in s:
                continue
            run = [a, b]
            while run[-1] + p in s:
                run.append(run[-1] + p)
            inside = sum(1 for t in ev if run[0] <= t <= run[-1])
            if len(run) >= least and 2 * len(run) >= inside and (best is None or len(run) > len(best[1])):
                best = (p, run)
    return best


def cuts_auto(feats, T):
    """Frames at which a new shot begins, found from the pictures alone (used only when no cut list is known):
    the structure of most tiles is lost against the frame before, and the change is far above the changes around."""
    n = len(feats)
    mad = np.array([f['mad'] for f in feats])
    cm = np.array([float(np.median(f['corr'])) for f in feats])
    dark = np.array([f['p999'] < T['black_code'] for f in feats])
    cuts = []
    for t in range(1, n):
        if not cm[t] < T['cut_corr'] or np.isnan(mad[t]) or dark[t] or dark[t - 1]:      # a black frame is not a cut
            continue
        sides = [[u for u in rng if not np.isnan(mad[u])] for rng in (range(max(1, t - 5), t), range(t + 1, min(n, t + 6)))]
        if all(not s or (mad[t] > T['cut_ratio'] * max(float(np.median(mad[s])), 0.05) and cm[t] < 0.5 * max(float(np.median(cm[s])), 0.0) + 1e-9)
               for s in sides):
            cuts.append(t)
    return cuts


def is_fade(mean, t, u, n):
    """A black run [t, u] at an edge of the shot that the picture leaves or reaches by steps in one direction."""
    if t == 0 and u + 3 < n:
        return bool(np.all(np.diff(mean[u:u + 4]) > 0))
    if u == n - 1 and t - 3 >= 0:
        return bool(np.all(np.diff(mean[t - 3:t + 1]) < 0))
    return False


def analyse(feats, T):
    """Findings in one shot: FEATS is the list of features() results of its frames in playing order (one take, no
    cut inside). Frame numbers in the findings count from 0 within the shot; qc.py turns them into film numbers."""
    n = len(feats)
    out = []
    if n == 0:
        return out, {}
    ty = np.stack([f['ty'] for f in feats])                      # n x rows x cols
    cells = ty.shape[1] * ty.shape[2]
    mean = np.array([f['mean'] for f in feats])
    top = np.array([f['p999'] for f in feats])
    mad = np.array([f['mad'] for f in feats], dtype=np.float64)
    crc = [f['crc'] for f in feats]
    moving = float(np.nanmedian(mad[1:])) if n > 1 and not np.all(np.isnan(mad[1:])) else 0.0
    stats = dict(frames=n, mean=round(float(np.median(mean)), 2), change=round(moving, 4))

    # ---- black: nothing to see, in a shot that otherwise shows a picture
    dark = top < T['black_code']
    blk = set(int(i) for i in np.nonzero(dark)[0]) if not dark.all() else set()      # nothing else is reported at a black frame
    if dark.all():
        out.append(dict(kind='black_shot', severity='info', frames=[0, n - 1], measure=dict(brightest=round(float(top.max()), 2)),
                        why='no frame of this shot shows a picture (99.9 %% of every frame is under code %g)' % T['black_code'],
                        advice='check lights, visibility and the view layer; fine if the shot is meant to be black'))
    else:
        t = 0
        while t < n:
            if dark[t]:
                u = t
                while u + 1 < n and dark[u + 1]:
                    u += 1
                fade = is_fade(mean, t, u, n)
                out.append(dict(kind='fade' if fade else 'black_frame', severity='info' if fade else 'review', frames=[t, u],
                                measure=dict(brightest=round(float(top[t:u + 1].max()), 2), shot_brightest=round(float(np.median(top)), 2)),
                                why=('black at the edge of the shot, reached by a fade' if fade else 'black frame(s) inside a shot that is not black'),
                                advice=('nothing to do' if fade else 'render these frames again; fine if the black is meant')))
                t = u + 1
            else:
                t += 1

    # ---- the same picture again, with movement before and after
    if n > 1:
        same = np.zeros(n, bool)
        for i in range(1, n):
            same[i] = crc[i] == crc[i - 1] or (moving > 0 and mad[i] <= T['repeat_frac'] * moving)
        if same[1:].all():
            stats['still'] = True
            out.append(dict(kind='still_shot', severity='info', frames=[0, n - 1], measure={},
                            why='every frame of this shot is the same picture', advice='fine if the shot is a hold'))
        else:
            t = 1
            while t < n:
                if same[t]:
                    u = t
                    while u + 1 < n and same[u + 1]:
                        u += 1
                    lively = [float(v) for v in (mad[t - 1] if t - 1 >= 1 else np.nan, mad[u + 1] if u + 1 < n else np.nan) if not np.isnan(v)]
                    run = u - t + 1
                    if any(i in blk for i in range(t - 1, u + 1)):
                        pass
                    elif run <= T['repeat_max_run'] and lively and min(lively) > T['repeat_motion'] * moving and moving > 0:
                        out.append(dict(kind='repeated_frame', severity='review', frames=[t, u],
                                        measure=dict(run=run, change_around=round(min(lively), 4), shot_change=round(moving, 4)),
                                        why='the picture stands still for %d frame(s) in the middle of movement' % run,
                                        advice='a doubled or dropped frame: check the frame numbers that were rendered and cut'))
                    elif run + 1 >= T['hold_min_run']:
                        out.append(dict(kind='hold', severity='info', frames=[t - 1, u], measure=dict(run=run + 1),
                                        why='the same picture for %d frames' % (run + 1), advice='fine if the hold is meant'))
                    t = u + 1
                else:
                    t += 1

    if n < T['min_frames']:
        stats['short'] = True
        return out, stats

    chans = (('brightness', ty), ('colour', np.stack([f['rg'] for f in feats])), ('colour', np.stack([f['bg'] for f in feats])))
    nf = T['noise_floor']
    shape = ty.shape[1:]
    # a tile's picture "moved" at a frame when its pattern changed, beyond what it usually does just then, by more
    # than a part of its change of brightness: something came into it or left it (an edge that covers a part p of
    # a tile changes the pattern by sqrt(p(1-p)) of its contrast and the level by p of it). A light that changes
    # leaves the pattern alone, so its change of level stands.
    res = np.stack([f['res'] for f in feats])
    extra = np.maximum(res - calmer_side(res), 0.0)                  # extra[t]: frame t against frame t-1
    least = T['pop_codes']
    B = max(1, min(int(T['region_tiles']), shape[0], shape[1]))    # a region: B x B tiles, regions overlap by half
    S = max(1, B // 2)
    reach, part = int(T['travel_reach']), T['travel_part']

    def travels(d, frames, mask, amp, reach=reach):
        """Is the same change seen a frame or two earlier or later in the tiles (or regions) next to MASK? Then it
        is something that moves through the picture, not a level that changes in place."""
        ring = grow(mask, reach) & ~mask
        if not ring.any():
            return False
        return any(0 <= u < d.shape[0] and bool((d[u][ring] * np.sign(amp) >= part * abs(amp)).any()) for u in frames)

    # ---- a frame or two that leave and come back (a flash, a dip, a colour that jumps and returns), looked for at
    # three sizes: a few touching tiles that keep their structure, a region that moves as one, the whole picture
    found, flick = {}, None
    for L in range(1, int(T['pop_max_run']) + 1):
        m = n - L - 1
        if m < 3:
            break
        for name, x in chans:
            inside = sum(x[1 + j:1 + j + m] for j in range(L)) / L
            up, dn = inside - x[0:m], inside - x[1 + L:1 + L + m]
            e = 0.5 * (up + dn)
            ae = np.abs(e)
            ret = (up * dn > 0) & (np.minimum(np.abs(up), np.abs(dn)) >= T['pop_return'] * np.maximum(np.abs(up), np.abs(dn)))
            if L > 1:
                ret &= np.abs(x[1:1 + m] - x[L:L + m]) <= 0.5 * ae
            se = spread(e, nf)
            hit = ret & (ae >= T['pop_codes']) & (ae >= T['pop_z'] * se) & (ae >= T['pop_local'] * np.maximum(around(e), nf))
            if name == 'brightness':
                ae_y = ae
            kept = hit & (np.maximum(extra[1:1 + m], extra[1 + L:1 + L + m]) <= T['moved_part'] * np.maximum(ae_y, least))
            eb, ub, db = regions(e, B, S), regions(up, B, S), regions(dn, B, S)
            aeb = np.abs(eb)
            seb = spread(eb, nf / 2)
            hitb = (ub * db > 0) & (np.minimum(np.abs(ub), np.abs(db)) >= T['pop_return'] * np.maximum(np.abs(ub), np.abs(db))) \
                & (aeb >= T['pop_codes']) & (aeb >= T['pop_z'] * seb) & (aeb >= T['pop_local'] * np.maximum(around(eb), nf / 2))
            g = e.reshape(m, -1).mean(1)                           # the whole picture
            gup, gdn = up.reshape(m, -1).mean(1), dn.reshape(m, -1).mean(1)
            gs = max(float(spread(g, nf / 4)), 1e-6)
            ga = np.maximum(around(g), nf / 4)
            if L == 1 and name == 'brightness':
                # a region that goes up and down from frame to frame through the shot, more than a steady change
                # of the region would explain: one finding for the shot (it is the shot's own noise, so the test
                # above cannot see it)
                xb = regions(x, B, S)
                alt, drift = spread(eb), spread(xb[1:] - xb[:-1])
                stats['region_flicker'] = round(float(alt.max()), 2)
                cells_f, size_f = biggest((alt >= T['flicker_codes']) & (alt >= T['flicker_part'] * drift))
                if size_f:
                    r0, c0 = np.unravel_index(np.argmax(np.where(cells_f, alt, 0.0)), alt.shape)
                    worst = np.argsort(-aeb[:, r0, c0])[:5]
                    fm = region_mask(shape, cells_f, B, S)
                    tw = int(worst[0]) + 1
                    if not any(int(w) + 1 in blk for w in worst):
                        flick = fm
                        out.append(dict(kind='flicker', severity='review', frames=[tw, tw], at=sorted(int(w) + 1 for w in worst), where=box(fm),
                                        measure=dict(codes=round(float(alt[r0, c0]), 2), worst_codes=round(float(eb[worst[0], r0, c0]), 2),
                                                     steady_change=round(float(drift[r0, c0]), 2), area_pct=round(100.0 * fm.sum() / cells, 2)),
                                        why='through the shot this part of the picture goes up and down from frame to frame by about %.1f codes' % float(alt[r0, c0]),
                                        advice='play the shot: fine texture that rushes past without motion blur strobes, and a noisy light or shadow '
                                               'pulses; a lamp, a screen or a fire that is meant to flicker is fine'))
            for i in np.nonzero(kept.reshape(m, -1).any(1) | hitb.reshape(m, -1).any(1) | (np.abs(g) >= T['flash_codes']))[0]:
                t = int(i) + 1
                if any(u in found and found[u]['L'] < L for u in range(t - 1, t + L + 1)) or any(u in blk for u in range(t - 1, t + L + 1)):
                    continue                                       # the shorter reading of the same event stands
                cand, scale, zz = None, None, 0.0
                for sign in (1, -1):                               # a region that moves as one
                    cellsb = hitb[i] & (eb[i] * sign > 0)
                    for r0, c0 in zip(*np.nonzero(cellsb)):
                        rs, qs = starts(shape[0], B, S)[r0], starts(shape[1], B, S)[c0]
                        if np.mean(e[i, rs:rs + B, qs:qs + B] * sign >= 0.5 * aeb[i, r0, c0]) < T['pop_coherent']:
                            cellsb[r0, c0] = False
                    if cellsb.any() and not travels(eb, [u for d in range(1, L + 1) for u in (i - d, i + d)], cellsb,
                                                    float(eb[i][cellsb].mean()), 2):
                        # the place: the tiles in and next to those regions that take part in the change
                        level = float(aeb[i][cellsb].mean())
                        near = grow(region_mask(shape, cellsb, B, S), S)
                        part_of, size_p = biggest(near & (e[i] * sign >= 0.5 * level))
                        cand = part_of if size_p else region_mask(shape, cellsb, B, S)
                        scale, zz = 'region', float((aeb[i] / seb)[cellsb].max())
                        break
                if cand is None:
                    for sign in (1, -1):                           # touching tiles that keep their structure
                        small, ns = biggest(kept[i] & (e[i] * sign > 0))
                        if ns >= T['pop_tiles'] and not travels(e, [u for d in range(1, L + 1) for u in (i - d, i + d)], small, float(e[i][small].mean())):
                            cand, scale, zz = small, 'tiles', float((ae[i] / se)[small].max())
                            break
                if cand is None:
                    whole = abs(g[i]) >= T['flash_codes'] and abs(g[i]) >= T['pop_z'] * gs and abs(g[i]) >= T['pop_local'] * ga[i] \
                        and gup[i] * gdn[i] > 0 and min(abs(gup[i]), abs(gdn[i])) >= T['pop_return'] * max(abs(gup[i]), abs(gdn[i]))
                    if not whole:
                        continue
                    cand, scale, zz = np.ones(shape, bool), 'picture', float(abs(g[i]) / gs)
                amp = float(e[i][cand].mean())
                rec = found.get(t)
                if rec is None or abs(amp) * cand.sum() > abs(rec['amp']) * rec['mask'].sum():
                    kinds = (rec['names'] if rec else set()) | {name}
                    found[t] = dict(L=L, amp=amp, mask=cand, names=kinds, name=name, whole=round(float(g[i]), 2), z=zz, scale=scale)
                else:
                    rec['names'].add(name)
    # a true flash stands alone; three or more within a few frames are one passage (a strobe, something crossing
    # close to the lens, a render that flickers): reported once, not frame by frame
    ts = sorted(found)
    wide = {t: grow(found[t]['mask'], reach) for t in ts}
    group = {t: t for t in ts}
    for a, t in enumerate(ts):                                     # one passage: close in time, or at the same place
        for u in ts[:a]:
            here = found[t]['scale'] != 'picture' and found[u]['scale'] != 'picture' and (wide[t] & found[u]['mask']).any()
            if group[u] != group[t] and (t - u <= 2 or here):
                old = group[t]
                for v in ts:
                    if group[v] == old:
                        group[v] = group[u]
    groups = {}
    for t in ts:
        groups.setdefault(group[t], []).append(t)
    through = next((f for f in out if f['kind'] == 'flicker'), None) if flick is not None else None   # the shot's region that flickers
    for grp in groups.values():
        if len(grp) >= T['flicker_frames']:
            m = np.zeros(shape, bool)
            for t in grp:
                m |= found.pop(t)['mask']
            if through is not None and (m & flick).any():
                through['at'] = sorted(set(through['at']) | set(grp))
                through['measure']['flashes'] = through['measure'].get('flashes', 0) + len(grp)
                continue
            out.append(dict(kind='flicker', severity='review', frames=[grp[0], grp[-1]], at=list(grp), where=box(m),
                            measure=dict(events=len(grp), area_pct=round(100.0 * m.sum() / cells, 2)),
                            why='the picture here flashes %d times within %d frames' % (len(grp), grp[-1] - grp[0] + 1),
                            advice='look at the passage as a whole: a lamp that blinks, a strobe or something crossing fast is fine; '
                                   'shadows or noise that flicker are not'))
    for t, r in sorted(found.items()):
        m = r['mask']
        bright = 'brightness' in r['names']
        out.append(dict(kind='flash' if bright else 'colour_flash', severity='review', frames=[t, t + r['L'] - 1], where=box(m),
                        measure=dict(codes=round(r['amp'], 2), z=round(r['z'], 1), size=r['scale'], tiles=int(m.sum()),
                                     area_pct=round(100.0 * m.sum() / cells, 2), whole_picture_codes=r['whole']),
                        why='for %s the %s here goes %s by %.1f codes and comes back' % (
                            'one frame' if r['L'] == 1 else '%d frames' % r['L'], r['name'], 'up' if r['amp'] > 0 else 'down', abs(r['amp'])),
                        advice='look at the frames around: a light or visibility keyed on one frame, or a frame rendered from another state'))

    # ---- a level that jumps between two frames and stays, while the picture keeps its shape; and such jumps in step
    k = int(T['step_side'])
    cnt = n - 2 * k + 1
    if cnt >= 1:
        weak_all = np.zeros((cnt,) + shape, bool)
        weak_amp = np.zeros((cnt,) + shape, np.float32)
        steps = {}
        for name, x in chans:
            med = np.median(np.lib.stride_tricks.sliding_window_view(x, k, axis=0), axis=-1)       # med[i] = median(x[i:i+k])
            step = med[k:k + cnt] - med[0:cnt]                      # index i: the jump is between frames t-1 and t, t = i + k
            ast = np.abs(step)
            d1 = np.zeros_like(x)
            d1[1:] = x[1:] - x[:-1]
            calm = (np.abs(x[k - 1:k - 1 + cnt] - x[0:cnt]) < T['step_calm'] * ast) \
                & (np.abs(x[2 * k - 1:2 * k - 1 + cnt] - x[k:k + cnt]) < T['step_calm'] * ast)
            abrupt = np.abs(d1[k:k + cnt]) >= T['step_abrupt'] * ast
            if name == 'brightness':
                ast_y = ast
            base = calm & abrupt & (extra[k:k + cnt] <= T['moved_part'] * np.maximum(ast_y, least))
            # a step that counts on its own must also hold: the K frames further out on each side (where the shot
            # has them) sit at the same levels. Something that crosses the place does not do that.
            idx = np.arange(cnt)
            far_b, far_a = med[np.maximum(idx - k, 0)], med[np.minimum(idx + 2 * k, n - k)]
            holds = (np.abs(far_b - med[0:cnt]) < T['step_calm'] * ast) & (np.abs(far_a - med[k:k + cnt]) < T['step_calm'] * ast)
            s1 = spread(d1[1:], nf)
            loc = np.maximum(around(d1)[k:k + cnt], nf)
            weak = base & (ast >= T['period_codes']) & (ast >= T['period_z'] * s1)
            strong = base & holds & (ast >= T['step_codes']) & (ast >= T['step_z'] * s1) & (ast >= T['step_local'] * loc)
            for i in np.nonzero(weak.reshape(cnt, -1).any(1))[0]:      # an event is two touching tiles or more
                msk, size = biggest(weak[i])
                if size >= T['period_tiles']:
                    weak_all[i] |= msk
                    weak_amp[i] = np.where(msk & (ast[i] > np.abs(weak_amp[i])), step[i], weak_amp[i])
            for i in np.nonzero(strong.reshape(cnt, -1).any(1))[0]:
                msk, size = biggest(strong[i])
                if size >= T['step_tiles'] and not any(u in blk for u in range(int(i), int(i) + 2 * k)):
                    t = int(i) + k
                    amp = float(step[i][msk].mean())
                    if travels(d1, (t - 2, t - 1, t + 1, t + 2), msk, amp):
                        continue
                    if t not in steps or abs(amp) * size > abs(steps[t]['amp']) * steps[t]['mask'].sum():
                        steps[t] = dict(amp=amp, mask=msk, name=name, z=float((ast[i] / s1)[msk].max()))
        single = []
        last = -9
        for t, r in sorted(steps.items()):
            if t - last <= 1:
                continue
            last = t
            m = r['mask']
            single.append(dict(kind='step', severity='review', frames=[t - 1, t], where=box(m),
                            measure=dict(codes=round(r['amp'], 2), z=round(r['z'], 1), tiles=int(m.sum()), area_pct=round(100.0 * m.sum() / cells, 2)),
                            why='between two frames the %s here changes by %.1f codes and stays, while the picture keeps its shape' % (r['name'], abs(r['amp'])),
                            advice='a stepped key, a light or material that switches, or frames rendered from two states'))
        pr = int(T['period_reach'])
        near = grow(weak_all, pr)
        count = near.sum(0)
        runs = {}
        for r0, c0 in zip(*np.nonzero(count >= T['period_events'])):
            per = periodic(np.nonzero(near[:, r0, c0])[0] + k, int(T['period_events']))
            if not per:
                continue
            # steps that keep time are also alike: all in one direction or strictly up, down, up ..., and of one size
            amps = []
            for t in per[1]:
                a = weak_amp[t - k, max(0, r0 - pr):r0 + pr + 1, max(0, c0 - pr):c0 + pr + 1].ravel()
                amps.append(float(a[np.argmax(np.abs(a))]))
            sg, mag = np.sign(amps), np.abs(amps)
            if not ((sg == sg[0]).all() or (sg[1:] == -sg[:-1]).all()) or mag.min() < T['period_alike'] * np.median(mag):
                continue
            if per[1][-1] - per[1][0] < min(T['period_span'], 0.5 * n):       # a few events close together keep time by chance
                continue
            key = (per[0], per[1][0])
            runs.setdefault(key, dict(run=per[1], mask=np.zeros(shape, bool), codes=float(np.median(mag))))
            if len(per[1]) > len(runs[key]['run']):
                runs[key]['run'] = per[1]
            runs[key]['mask'][r0, c0] = True
        seen = set()
        for (p, _), r in sorted(runs.items(), key=lambda kv: -len(kv[1]['run'])):
            if any(t in seen for t in r['run']):
                continue
            seen.update(r['run'])
            wide = grow(r['mask'], pr)
            single = [f for f in single if not (f['frames'][1] in r['run'] and (steps[f['frames'][1]]['mask'] & wide).any())]
            out.append(dict(kind='periodic_step', severity='review', frames=[r['run'][0] - 1, r['run'][-1]], at=[int(t) for t in r['run']],
                            where=box(r['mask']), measure=dict(period=int(p), events=len(r['run']), codes=round(r['codes'], 2)),
                            why='the level here steps every %d frames (%d times in a row)' % (p, len(r['run'])),
                            advice='look for something evaluated every %d frames: stepped keys, a baked cache, a sampled driver' % p))
        # three or more steps of this kind at one place and at one interval are one finding, too
        left = sorted(single, key=lambda f: f['frames'][1])
        while left:
            f0 = left[0]
            wide = grow(steps[f0['frames'][1]]['mask'], pr)
            here = [f for f in left if (steps[f['frames'][1]]['mask'] & wide).any()]
            ts = [f['frames'][1] for f in here]
            gaps = [b - a for a, b in zip(ts, ts[1:])]
            if len(here) >= 3 and max(gaps) - min(gaps) <= 1:
                m = np.zeros(shape, bool)
                for t in ts:
                    m |= steps[t]['mask']
                p = int(round(float(np.median(gaps))))
                out.append(dict(kind='periodic_step', severity='review', frames=[ts[0] - 1, ts[-1]], at=[int(t) for t in ts], where=box(m),
                                measure=dict(period=p, events=len(ts), codes=round(float(np.median([abs(steps[t]['amp']) for t in ts])), 2)),
                                why='the level here steps every %d frames (%d times in a row)' % (p, len(ts)),
                                advice='look for something evaluated every %d frames: stepped keys, a baked cache, a sampled driver' % p))
            else:
                here = [f0]
                out.append(f0)
            left = [f for f in left if not any(f is g for g in here)]

    # ---- one frame softer or sharper than both neighbours
    floor = 3.0 * float(np.median([f['lapmed'] for f in feats]))
    ki = next((i for i, v in enumerate(LAP) if v >= floor), len(LAP) - 1)
    raw = np.stack([f['sharp'][ki] for f in feats])
    sh = np.log(raw + T['detail_min'])
    q = np.zeros_like(sh)
    q[1:-1] = sh[1:-1] - 0.5 * (sh[:-2] + sh[2:])
    a, b = sh[1:-1] - sh[:-2], sh[1:-1] - sh[2:]
    ret = np.zeros_like(q, bool)
    ret[1:-1] = (a * b > 0) & (np.minimum(np.abs(a), np.abs(b)) >= T['pop_return'] * np.maximum(np.abs(a), np.abs(b)))
    enough = np.zeros_like(q, bool)
    enough[1:-1] = 0.5 * (raw[:-2] + raw[2:]) >= T['detail_enough'] * T['detail_min']
    aq = np.abs(q)
    sq = spread(q[1:-1], T['detail_floor'])
    hit = ret & enough & (aq >= np.log(1.0 + T['detail_change'])) & (aq >= T['detail_z'] * sq) \
        & (aq >= T['detail_local'] * np.maximum(around(q), T['detail_floor']))
    stats['detail_above'] = LAP[ki]
    for t in np.nonzero(hit.reshape(n, -1).any(1))[0]:
        t = int(t)
        m = hit[t]
        if m.sum() < T['detail_regions'] or any(u in blk for u in (t - 1, t, t + 1)):
            continue
        worst = float(q[t][m][np.argmax(np.abs(q[t][m]))])
        out.append(dict(kind='soft_frame' if worst < 0 else 'sharp_frame', severity='review', frames=[t, t], where=box(m),
                        measure=dict(detail_ratio=round(float(np.exp(worst)), 3), regions=int(m.sum()), z=round(float((aq[t] / sq)[m].max()), 1)),
                        why='for one frame this part of the picture has %.0f %% of the detail of the frames around it' % (100 * np.exp(worst)),
                        advice=('a jump in speed under the shutter, or in focus: check keys between frames and the motion blur' if worst < 0 else
                                'one frame without the motion blur or the softness of its neighbours')))
    # one frame, one row on the sheet: when a frame is found both by its level and by its detail, the stronger
    # reading stands and names the other
    single, prev = {}, None
    for f in sorted((f for f in out if f['kind'] in ('soft_frame', 'sharp_frame')), key=lambda f: f['frames'][0]):
        # a soft frame next to a sharp one is one event (the neighbour is what it was measured against)
        key = prev if prev is not None and f['frames'][0] - prev[1] <= 2 else tuple(f['frames'])
        single.setdefault(key, []).append(f)
        prev = (key[0], f['frames'][0])
        if prev != key:
            single[prev] = single.pop(key)
    for f in out:
        if f['kind'] in ('flash', 'colour_flash'):
            key = next((k for k in single if k[0] <= f['frames'][0] <= k[1]), tuple(f['frames']))
            single.setdefault(key, []).append(f)
    for group in single.values():
        if len(group) > 1:
            best = max(group, key=lambda f: f['measure'].get('z', 0.0))
            best['also'] = sorted(f['kind'] for f in group if f is not best)
            for f in group:
                if f is not best:
                    out.remove(f)
    return out, stats
