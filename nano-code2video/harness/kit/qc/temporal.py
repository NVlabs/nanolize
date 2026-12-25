# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A shot in order, as rendered. The same measure on a preview and on the farm's pictures.

scan({frame: path}, length, out) returns the timeline, coverage and places to inspect. Numbers count from 1
in the shot. Every finding points to a strip in out/ and says exactly which frames it is about. Neither
a cut nor a gap in the pictures is a pair of neighbours. A finding says nothing about intent.

There are two exposure records. camera_ev is the camera's own setting where supplied, ev is a property of the
picture (mean display luminance in stops relative to white, assuming sRGB). Light, motion and tone mapping
can change the latter without any move of the former. d_ values are differences from the preceding frame.
change is the picture's mean absolute change in 8-bit RGB codes. At black, ev and its differences are null.
"""
from pathlib import Path
import sys

import numpy as np

if __package__:
    from . import qc_media as media, qc_picture as pic, qc_sheet as sheet
    from .qc import DEFAULTS as T
else:
    import qc_media as media
    import qc_picture as pic
    import qc_sheet as sheet
    from qc import DEFAULTS as T

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import camlike
from proofs import spans

WIDTH = 480                   # the raster of the lock's reel, also on large farm frames
STEP = min(k['exposure']['step'] for k in camlike.KINDS.values())
_codes = np.arange(256, dtype=np.float32) / 255
_light = np.where(_codes <= .04045, _codes / 12.92, ((_codes + .055) / 1.055) ** 2.4)


def linear(rgb):
    """sRGB bytes to linear display light (IEC 61966-2-1)."""
    return _light[rgb]


def _regions(x):
    """The QC detail grid. Include the remainder at either edge."""
    h, w = x.shape[:2]
    r, c = (np.linspace(0, n, min(n, k) + 1, dtype=int) for n, k in zip((h, w), pic.REG))
    sums = np.add.reduceat(np.add.reduceat(x, r[:-1], axis=0), c[:-1], axis=1)
    return sums / np.outer(np.diff(r), np.diff(c))[:, :, None]


def _groups(hit):
    """Only join touching regions with exactly the same run of hits. A long flicker nearby cannot swallow
    a brief one, nor can they bridge a quiet frame at either place."""
    runs = {}
    for r, c in zip(*np.nonzero(hit.any(0))):
        for a, b in spans(np.flatnonzero(hit[:, r, c])):
            runs.setdefault((a, b), np.zeros(hit.shape[1:], bool))[r, c] = True
    for (a, b), mask in sorted(runs.items()):
        while mask.any():
            cells, _ = pic.biggest(mask)
            mask &= ~cells
            yield a, b, cells


def _pumps(rows, delta):
    """Reversals of the meter, or of a change visible across most of the picture. An iris may hold a setting
    for a few frames. Look across a hold of at most the settling window of QC's step test."""
    found = {}
    for source in ('ev', 'camera_ev'):
        d = np.array([r['d_' + source] for r in rows], float)
        if source == 'camera_ev':
            # A half-step rejects rounding of a held setting but sees even the finest step of the kit.
            moves = np.flatnonzero(np.abs(d) >= STEP / 2)
        else:
            same = (delta @ camlike.LUMA) * np.sign(d[1:])[:, None, None] >= T['flash_codes']
            moves = 1 + np.flatnonzero(same.mean((1, 2)) >= T['pop_coherent'])
        for a, b in zip(moves, moves[1:]):
            if b - a > T['step_side'] or d[a] * d[b] >= 0 or np.isnan(d[a:b + 1]).any():
                continue
            if min(abs(d[a]), abs(d[b])) >= T['pop_return'] * max(abs(d[a]), abs(d[b])):
                found[int(a)] = (int(b), source, float(d[a]), float(d[b]))
    return found


def _flicker(delta, change, common):
    """A light may hold each level for a few frames. Count reversals of coherent steps in the same
    channel, allowing the same settling time as the exposure check. Keep the next change for the crop."""
    moves = abs(delta) >= np.maximum(T['flicker_codes'], T['pop_coherent'] * change)
    moves[common] = False
    runs = np.zeros_like(common[:-1])
    level = np.zeros(runs.shape)
    back = np.zeros(runs.shape, int)
    for r, c, k in zip(*np.nonzero(moves.sum(axis=0) > T['flicker_frames'])):
        steps = np.flatnonzero(moves[:, r, c, k])
        d = delta[steps, r, c, k]
        turns = (np.diff(steps) <= T['step_side']) & (d[:-1] * d[1:] < 0)
        for a, b in spans(np.flatnonzero(turns)):
            if b - a + 1 < T['flicker_frames']:
                continue
            runs[steps[a]:steps[b + 1], r, c] = True
            for i in range(a, b + 1):
                h = min(abs(d[i]), abs(d[i + 1]))
                j = steps[i]
                if h > level[j, r, c]:
                    level[j, r, c], back[j, r, c] = h, steps[i + 1] + 1
    return runs, level, back


def _analyse(rows, delta, change, across):
    """One continuous run. DELTA and CHANGE are the mean signed and absolute steps per region and RGB channel.
    ACROSS is the absolute change over two frames. All thresholds are the QC kit's own, in 8-bit codes."""
    if len(rows) < 3:
        return []
    start, n = rows[0]['frame'], len(rows)
    out = []

    def add(kind, a, b, cells, peak, measure, why, right=None):
        view = [peak - 1, peak, peak + 1 if right is None else right] if peak < n - 1 else [n - 3, n - 2, n - 1]
        out.append(dict(kind=kind, frames=[start + a, start + b], at=list(range(start + a, start + b + 1)),
                        where=pic.box(cells) if cells is not None else [0., 0., 1., 1.],
                        measure=measure, why=why, peak=start + peak, view=[start + t for t in view]))

    delta, change = np.array(delta), np.array(change)
    pumps = _pumps(rows, delta)
    jump = change.max(-1)
    common = np.zeros(jump.shape, bool)
    for a, b in spans(pumps):
        peak = max(range(a, b + 1), key=lambda i: abs(pumps[i][2]))
        right, source, up, down = pumps[peak]
        add('pump', a, pumps[b][0] - 1, None, peak, dict(source=source, out_ev=round(up, 5), back_ev=round(down, 5)),
            '%s reverses by %+.3f then %+.3f stops' % ('Camera exposure' if source == 'camera_ev' else 'Picture level', up, down), right)
        # Avoid also calling the same pulse a pop in every region. Leave any region with a larger or
        # opposite change to the local tests, even during a measured movement of the camera's exposure.
        for i in range(a, b + 1):
            for j in (i - 1, pumps[i][0] - 1):
                levels = delta[j] @ camlike.LUMA
                common[j] = (levels * np.median(levels) > 0) & (jump[j] * T['pop_return'] <= np.median(jump[j]))

    # At each pixel (|A-B| + |B-C| - |A-C|)/2 is how far B goes past BOTH neighbours. It is zero
    # on a passing monotone edge. Average that excursion per region. Also test a step that stays.
    swing = ((change[:-1] + change[1:] - across) * .5).max(-1)
    # For a travelling feature, a similar change is there in a touching region immediately before or after.
    pad = np.pad(jump, ((1, 1), (1, 1), (1, 1)))
    around = np.lib.stride_tricks.sliding_window_view(pad, (3, 3), axis=(1, 2)).max((-2, -1))

    def peaks(x, kind):
        after = 2 if kind == 'step' else 3
        nearby = np.maximum(around[:len(x)], around[after:])
        floor = T[kind + '_codes']
        if len(rows) >= T['min_frames']:
            floor = np.maximum(floor, T[kind + '_z'] * pic.spread(x, T['noise_floor']))
        return (x >= floor) & (x > T[kind + '_local'] * nearby)

    pop = peaks(swing, 'pop')
    if n == 3:
        # There is no pair outside this triple to show its usual motion or grain. Require a closer match
        # of the two outside pictures to each other than the middle picture's excursion.
        pop &= swing > np.max(across, axis=-1)
    step = peaks(jump, 'step')
    pop[common[:-1] & common[1:]] = False
    step[common] = False
    # A place oscillating throughout the shot sets its own noise floor. Look for the reversals directly.
    turns, height, back = _flicker(delta, change, common)
    for a, b, cells in _groups(turns):
        strength = height[a:b + 1, cells]
        i, cell = np.unravel_index(strength.argmax(), strength.shape)
        peak = a + int(i)
        add('flicker', a + 1, b + 1, cells, peak + 1, dict(codes=round(float(strength.max()), 2)),
            'This region changes direction repeatedly', int(back[peak, cells][cell]))
        pop[a:b + 1, cells] = False
        step[a:b + 2, cells] = False
    for mask, level, why in [(pop, swing, 'This region departs from both neighbours'),
                             (step, jump, 'This region changes abruptly between neighbours')]:
        for a, b, cells in _groups(mask):
            strength = level[a:b + 1, cells].max(1)
            add('pop', a + 1, b + 1, cells, a + 1 + int(strength.argmax()), dict(codes=round(float(strength.max()), 2)), why)
    return sorted(out, key=lambda f: f['frames'])


def _strip(ff, out, name, files, size, f):
    """Get the crop from the original files, including when they are larger than the analysis raster."""
    view = f['view']
    crop = sheet.crop_of(f['where'], size)
    crops = media.read_images(ff, [files[i] for i in view], sheet.CELL, crop=crop)
    flag = view.index(f['peak'])
    whole = crops[flag] if crop == (0, 0, *size) else media.read_images(ff, [files[f['peak']]], sheet.CELL)[0]
    if whole is None or any(c is None for c in crops):
        raise ValueError('cannot read temporal strip at frame %d' % f['peak'])
    row = sheet.picture_row(f['why'], whole, f['where'], crops, ['F%d' % i for i in view], flag)
    title = '%s   F%d - F%d' % (f['kind'], *f['frames'])
    media.write_jpeg(ff, sheet.pages(title, [], [row])[0], out / name)
    f['strip'] = name


def _xt(ff, out, lines, frames, width, cuts):
    """Three horizontal slices through every frame, side by side. Time increases downwards."""
    scale = max(1, 240 // frames)
    stride = width + 12
    image = np.empty((44 + frames * scale, max(480, 54 + 3 * stride), 3), np.uint8)
    image[:] = sheet.BG
    sheet.text(image, 8, 6, 'X-T  TIME DOWN   Y = 25%, 50%, 75%   RED = MISSING   AMBER = CUT', 1)
    for f in range(1, frames + 1):
        y = 36 + (f - 1) * scale
        if f == 1 or (f - 1) % (1 + 12 // scale) == 0:
            sheet.text(image, 8, y - 3, 'F%d' % f, 1)
        if f in cuts:
            image[y:y + scale, 42:50] = sheet.AMBER
        for k in range(3):
            x = 54 + k * stride
            image[y:y + scale, x:x + width] = lines[f][k] if f in lines else sheet.RED
    media.write_jpeg(ff, image, out / 'xt.jpg')
    return 'xt.jpg'


def scan(files, frames, out, *, ff=None, exposure=None, cuts=(), observe=None):
    """FILES maps shot frame to picture path. FRAMES is the length of the shot, CUTS the first frames after
    cuts. EXPOSURE may give a camera setting in stops by frame. OBSERVE(frame, rgb) receives each decoded
    picture once, in order, at the analysis size. Use a separate OUT folder per shot."""
    if not isinstance(frames, int) or frames < 1:
        raise ValueError('expected a positive shot length')
    files = {int(i): Path(p) for i, p in files.items() if 1 <= int(i) <= frames and p}
    cuts = sorted({int(i) for i in cuts if 1 < int(i) <= frames})
    exposure = {int(f): float(v) for f, v in (exposure or {}).items() if v is not None and np.isfinite(v)}
    out, ff = Path(out), media.ffmpeg(ff)
    out.mkdir(parents=True, exist_ok=True)
    size, wh, todo = None, None, []
    for i, p in sorted(files.items()):
        if not p.is_file():
            continue
        if p.suffix.lower() == '.png':
            facts = media.png_facts(p)
            if not facts or not facts[2] or (size and tuple(size) != facts[:2]):
                continue
            size = facts[:2]
        if not size:
            size = (media.probe(ff, p)['video'] or {}).get('size')
        if size and min(size) > 0:
            todo.append(i)

    lines, timeline, findings = {}, [], []
    prev = prev2 = None
    rows, delta, change, across = [], [], [], []
    pairs = triples = 0
    for a in range(0, len(todo), 32):             # same decode batches as qc.scan_files
        batch = todo[a:a + 32]
        wh = media.out_size(*size, WIDTH)
        for f, rgb in zip(batch, media.read_images(ff, [files[i] for i in batch], wh)):
            if rgb is None:
                continue
            if observe:
                observe(f, rgb)
            lines[f] = rgb[[len(rgb) * i // 4 for i in (1, 2, 3)]]
            if rows and (f != rows[-1]['frame'] + 1 or f in cuts):
                findings.extend(_analyse(rows, delta, change, across))
                rows, delta, change, across = [], [], [], []
                prev = prev2 = None
            light = float(camlike.luminance(linear(rgb)).mean())
            row = dict(frame=f, ev=round(float(np.log2(light)), 6) if light else None,
                       camera_ev=exposure.get(f), d_ev=None, d_camera_ev=None, change=None)
            rgb = rgb.astype(np.float32)
            if prev is not None:
                for key in ('ev', 'camera_ev'):
                    if row[key] is not None and rows[-1][key] is not None:
                        row['d_' + key] = round(row[key] - rows[-1][key], 6)
                step = rgb - prev
                delta.append(_regions(step))
                change.append(_regions(abs(step)))
                row['change'] = round(float(np.abs(step).mean()), 5)
                pairs += 1
            if prev2 is not None:
                across.append(_regions(abs(rgb - prev2)))
                triples += 1
            prev2, prev = prev, rgb
            rows.append(row)
            timeline.append(row)
    findings.extend(_analyse(rows, delta, change, across))
    for i, f in enumerate(findings, 1):
        _strip(ff, out, 'strip_%03d.jpg' % i, files, size, f)
    missing = spans(set(range(1, frames + 1)) - set(lines))
    coverage = dict(expected=frames, observed=len(lines), missing=missing, cuts=cuts, pairs=pairs, triples=triples,
                    status='not observed' if not lines else 'partial' if missing else 'complete',
                    unreadable=spans(set(files) - set(lines)), camera_frames=sum(r['camera_ev'] is not None for r in timeline),
                    raster=list(wh) if wh else None, grid=[min(n, k) for n, k in zip(wh[::-1], pic.REG)] if wh else None)
    return dict(coverage=coverage, timeline=timeline, findings=findings,
                xt=_xt(ff, out, lines, frames, wh[0], cuts) if lines else None)
