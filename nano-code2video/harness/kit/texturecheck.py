# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where to look for a repeated pattern or a bare patch in a set view. Advice for round 2.

Take the RGB picture and ID map of the same frame. Count only whole blocks assigned to one package,
from the top left. Each row gives both its surface pixels and how many were measured. Clear layers looked
through in the ID pass, blur and compositing can change what those pixels show in the picture.

bare_px counts 64-pixel squares whose spread in each channel is at most one code. tiled_px counts the
area of squares with a strong repeat under translation, at 1:1 or averaged down. A square can be flat
and part of a larger repeat. Count each area once per measure. Neither measure decides anything. A regular
pattern or a smooth finish can be deliberate. Perspective or a drifting pattern can hide a repeat. The
planted cases in tests/more/texturecheck.py test those limits on noise, edges, ramps, colour and scale.
"""
import numpy as np

import photostats
import telemetry

SIDE = 64                         # setview's block at 4K (960 // 15), measured here at any resolution
FLAT = 1                          # one code of the 8-bit PNG, allowing for quantisation and dither
STEPS = (1, 2, 4, 8)              # powers of two up to the largest block that fits a 960-pixel crop


def shifts():
    """All translations with at least two samples per period and four periods in the window.
    One of each opposite pair, shortest first."""
    r = SIDE // 4
    y, x = np.mgrid[0:r + 1, -r:r + 1]
    use = ((y > 0) | (x > 0)) & (np.maximum(y, abs(x)) >= 2)
    y, x = y[use], x[use]
    order = np.argsort(y*y + x*x, kind='stable')
    return y[order], x[order]


DY, DX = shifts()
# The nearest halfway sample on the same line, where one exists. Rounding across a fine oblique
# line can find a dip simply by missing the line.
DIVISOR = np.gcd(DY, DX)
MY = np.where(DIVISOR > 1, DY // DIVISOR * (DIVISOR // 2), DY // 2)
MX = np.where(DIVISOR > 1, DX // DIVISOR * (DIVISOR // 2), DX // 2)


def repetition(tile):
    """A strong return of the pattern one AND two steps away, with a dip between peaks. The dip
    keeps a single long straight edge (alike at every step along itself) from counting as tiling."""
    # Take out the slope of the light. Use the channel with the most variation, including on a pattern
    # of different colours of the same brightness.
    planes = tile.transpose(2, 0, 1).reshape(3, 1, -1)
    rest, _ = photostats.plane_rest(planes, SIDE)
    rms = np.sqrt((rest ** 2).mean(axis=2))
    if rms.max() <= FLAT:
        return None
    a = rest[rms.argmax()].reshape(SIDE, SIDE)
    # Autocorrelation, padded so no pair ever wraps around an edge, even at twice the longest step.
    n = SIDE + SIDE // 2
    f = np.fft.rfft2(a, s=(n, n))
    product = np.fft.irfft2(abs(f)**2, s=(n, n))
    energy = np.pad(a.astype(np.float64)**2, ((1, 0), (1, 0))).cumsum(0).cumsum(1)

    def power(y, x):
        y0, x0 = np.maximum(0, y), np.maximum(0, x)
        y1, x1 = np.minimum(SIDE, SIDE + y), np.minimum(SIDE, SIDE + x)
        return energy[y1, x1] - energy[y0, x1] - energy[y1, x0] + energy[y0, x0]

    def match(y, x):
        # 1 minus the squared mismatch as a fraction of the two patches' combined energy, over the overlap.
        total = power(y, x) + power(-y, -x)
        # At least a quarter of the window overlaps. Do not call a blank edge a match when
        # nearly all the energy is in a corner outside that overlap.
        return 2 * product[y, x] / np.where(total >= product[0, 0] / 2, total, np.nan)

    score = np.minimum(match(DY, DX), match(2*DY, 2*DX))
    # At most a quarter of the energy in the mismatch on return, at least three quarters halfway there.
    yes = np.flatnonzero((score >= .75) & (match(MY, MX) <= .25))
    if len(yes):
        i = yes[0]
        # With no intermediate pixel on the line, require a repeat in another direction too.
        if DIVISOR[i] == 1 and not np.any(DY[i] * DX[yes] != DX[i] * DY[yes]):
            aligned = yes[DIVISOR[yes] > 1]
            if not len(aligned):
                return None
            i = aligned[0]
        return int(DX[i]), int(DY[i]), min(1.0, float(score[i]))


def measure(rgb, pmap, names):
    """RGB in 0..255, one ID per pixel. 'other' (0) and the sky (-1) have no package."""
    h, w = pmap.shape
    if rgb.shape != (h, w, 3):
        raise ValueError('the picture and ID map differ in size')

    def single(ids, n):
        a = photostats.blocks(ids, n)
        lo = a.min(axis=2)
        return np.where(lo == a.max(axis=2), lo, -1)

    ids = single(pmap, SIDE)
    bare = np.zeros_like(ids, bool)
    tiled = np.zeros_like(ids, bool)
    best = {k: {} for k in names[1:]}
    for step in STEPS:
        n = SIDE * step
        if n > min(h, w):
            break
        groups = single(ids, step)
        for j, i in zip(*np.nonzero(groups > 0)):
            k = names[groups[j, i]]
            y, x = int(j)*n, int(i)*n
            sample = [x, y, x+n, y+n]
            tile = rgb[y:y+n, x:x+n]
            if step == 1:
                rms = float(tile.std(axis=(0, 1)).max())
                if rms <= FLAT:
                    bare[j, i] = True
                    if rms < best[k].get('bare', {}).get('rms', np.inf):
                        best[k]['bare'] = dict(kind='bare', sample=sample, rms=rms)
                    continue
            else:
                tile = tile.reshape(SIDE, step, SIDE, step, 3).mean(axis=(1, 3))
            result = repetition(tile)
            if result is not None:
                dx, dy, score = result
                tiled[j*step:(j+1)*step, i*step:(i+1)*step] = True
                if score > best[k].get('tiling', {}).get('score', 0):
                    best[k]['tiling'] = dict(kind='tiling', sample=sample, shift=[dx*step, dy*step], score=score)

    rows = {}
    for i, k in enumerate(names[1:], 1):
        mine = ids == i
        row = rows[k] = dict(pixels=int((pmap == i).sum()), measured_px=int(mine.sum()) * SIDE**2,
                             bare_px=int((mine & bare).sum()) * SIDE**2, tiled_px=int((mine & tiled).sum()) * SIDE**2,
                             findings=list(best[k].values()))
        if not row['measured_px']:
            row['reason'] = 'no whole %d-pixel square in the ID map' % SIDE if row['pixels'] else 'no surface in the ID map'
    return rows


def report(pmap, names, pic):
    """Keep the area and a 1:1 crop centred on one example per finding, in setview's coordinates."""
    written = []
    try:
        colour, _ = photostats.read(pic, work=None)
        rgb = np.rint(colour * 255).astype(np.uint8)
        rows = measure(rgb, pmap, names)
        h, w = pmap.shape
        size = min(960, w, h)
        for k, row in rows.items():
            for index, f in enumerate(row['findings'], 1):
                x0, y0, x1, y1 = f['sample']
                x = min(w - size, max(0, (x0 + x1 - size) // 2))
                y = min(h - size, max(0, (y0 + y1 - size) // 2))
                path = pic.with_name('%s_%s_texture_%d.png' % (k, pic.stem, index))
                telemetry.write_png(path, rgb[y:y+size, x:x+size])
                written.append(path)
                f.update(file=path.name, box=[x, y, x+size, y+size])
        return rows
    except Exception as exc:
        # The view remains useful without this measurement. Leave no unlisted evidence behind.
        for path in written:
            path.unlink(missing_ok=True)
        return {k: dict(pixels=int((pmap == i).sum()), measured_px=0, bare_px=0, tiled_px=0, findings=[],
                        reason='texture check failed: %s' % exc) for i, k in enumerate(names[1:], 1)}
