#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a camera gives a picture and a render lacks or overdoes, as numbers; and a picture set against photographs.

    ~/blender/4.5/python/bin/python3.11 ~/kit/photostats.py out/check/proof_f060.png --ref ~/work/ref/img
    ... photostats.py PICTURE [PICTURE ...] [--ref FOLDER | REFERENCE.json] [--json OUT.json] [--numbers]
    ... photostats.py --reference FOLDER [--photos INDEX.json] --out REFERENCE.json

The first form measures your picture and the photographs of the folder and prints sentences, the strongest first,
only where your picture lies outside what the photographs span: "More edges are razor sharp (one pixel wide) than in
all 34 photographs: share of strong edges one pixel wide 61 % here, 2 % to 38 % there, mostly in the top left of
the frame." No sentence means that nothing measured here tells the picture from them. It does not mean that it
passes for a photograph: the measure is blind to shapes, to tidiness and to what things are made of.
Which pictures of a folder are photographs: those an index calls so (`--photos`, else `REAL.json` in the folder,
else `~/work/realcheck/REAL.json`; realcheck.py writes that file), every picture where there is no index: then
drawings and charts in the folder widen what "the photographs span" and the measure says less. Without `--ref` it
takes `~/work/realcheck/REFERENCE.json` (the photographs of the film's pack, measured once) or `~/work/ref/img`.
The third form measures a set of photographs once and keeps the numbers (`--ref` takes that file; a folder is
measured anew and kept in /tmp for the next call).

Every picture is measured at the same size: brought down to WORK pixels on its long side by averaging (never
enlarged), so that a 4K frame and a photograph from the web are compared as pictures of the same size; what a frame
holds below that size is not judged. A photograph much smaller than that is left out of a reference. A 1:1 crop of
a frame is measured as it is: that compares the frame at the size the audience sees it with photographs seen whole.

The numbers (measure()), each with a plain name:
  tone      black_level, white_level, clipped, crushed, tone_range, midtone, hist_fill, headroom
  contrast  contrast_fine, contrast_mid, contrast_coarse (local contrast at three scales)
  edges     edge_width, edge_razor, edge_spread (how wide the strong edges are, how many are one pixel wide, how
            much the width differs between them)
  noise     noise_dark, noise_mid, noise_bright (grain in the calmest parts, by brightness), noise_colour (how much
            of it is colour), noise_shadow_ratio, grain_floor, clean_share
  colour    sat_red ... sat_magenta (saturation by hue), sat_top, colourfulness, pure_colour, shadow_warmth,
            highlight_warmth, tint_split (colour of the shadows against the highlights), fringe (colour at
            high-contrast edges)
  lens      corner_falloff (brightness toward the corners), detail_falloff (fine detail by distance from the centre)
  flatness  flat_share (perfectly flat tone), gradient_share (perfectly smooth gradients)

compare(picture, references) answers in sentences, by three rules (findings(), set_findings()):
  outside   one number lies beyond every photograph by more than MARGIN times the photographs' own spread; with
            fewer than FULL photographs the reach is wider (widen()), for a few photographs do not show how far
            photographs go;
  together  the four numbers on which a render usually gives itself away (RENDER_SIDE) lie, taken together, farther
            to the render side than in all but a share ALPHA of the photographs, each photograph scored against the
            others; up to three of those numbers are then named ("than in 31 of the 34 photographs"); it cannot
            speak with fewer than nineteen photographs;
  set       given several pictures of different shots: on one number every one of them lies in the same small tail
            of the photographs, so small that chance does it for a share ALPHA of sets of photographs.
With fewer than MIN_REF photographs nothing is said at all.

How far to trust it (measured on three reference packs of 75 to 96 photographs and the delivered frames of two
earlier films, 48 and 41 shots; the photographs were told from the other pictures of the packs by eye; the table
is in the head of tests/more/real_measure.py). Photographs the rules had not seen, 16 to 64 others being the
reference, 200 draws for each size: a sentence on 2.5 to 8.6 % of them. Frames of the two films, from twenty
photographs on: a sentence on 15 to 25 % of the frames of one and on 43 to 59 % of those of the other. Five shots of
a film measured together: a set sentence for 28 to 44 % and 69 to 88 % of such sets, for 2 to 7 % of sets of three to
five photographs. So a sentence is evidence, and no sentence is not: most single render frames get none. The four
numbers of RENDER_SIDE were chosen among eight candidate lists on those same two films, so the shares of film frames
are flattering; the shares of photographs do not depend on the list. Against the photographs of another subject the
rules speak on 16 to 18 % of photographs: the reference must be the film's own pack.

Needs numpy and ffmpeg (`~/bin/ffmpeg`, or FFMPEG in the environment, or --ffmpeg FILE); one thread.
"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

WORK = 960                 # the long side every picture is measured at
SMALL = 0.6                # a photograph whose long side is under this share of WORK is left out of a reference
MIN_REF = 16               # fewer photographs than this are no reference: nothing is said
MARGIN = 3.0               # how far outside the photographs' range one number must lie, in spreads of the photographs
FULL = 48                  # with fewer photographs than this their range is known less well: the reach of "outside" widens
ALPHA = 0.05               # the share of real photographs that the two other rules may speak on
MOST, WEAK = 6, 3          # sentences at most; of the numbers named under "taken together", at most
PICTURES = ('.jpg', '.jpeg', '.png', '.webp')
HERE = '~/work/realcheck/REFERENCE.json'   # where a session finds the photographs of its film's pack already measured
INDEX = '~/work/realcheck/REAL.json'       # ... and which pictures of the pack are photographs
GRID = (('the top left', 'the top', 'the top right'), ('the left', 'the centre', 'the right'),
        ('the bottom left', 'the bottom', 'the bottom right'))
HUES = ('red', 'yellow', 'green', 'cyan', 'blue', 'magenta')

# name: (what is measured, said when it is lower than in the photographs, said when higher, format, the smallest
# difference that matters)
WORDS = {
    'black_level': ('darkest hundredth at', 'The blacks are deeper', 'The blacks are more lifted (greyer)', '%.3f', .01),
    'white_level': ('brightest hundredth at', 'The brightest parts are duller', 'The brightest parts are brighter', '%.3f', .02),
    'clipped': ('share blown out', 'Less of the picture is blown out to white', 'More of the picture is blown out to pure white', '%.2f %%', .5),
    'crushed': ('share crushed', 'Less of the picture is crushed to black', 'More of the picture is crushed to pure black', '%.2f %%', .5),
    'tone_range': ('range of brightness', 'The picture uses a narrower range of brightness (it is flatter)',
                   'The picture uses a wider range of brightness (it is harder)', '%.3f', .03),
    'midtone': ('median brightness', 'The picture is darker overall', 'The picture is brighter overall', '%.3f', .03),
    'hist_fill': ('share of the brightness scale in use', 'The brightness scale has more empty stretches',
                  'The brightness scale is filled more evenly', '%.0f %%', 5.),
    'contrast_fine': ('contrast at the finest scale', 'There is less contrast at the finest scale (smoother surfaces, less texture)',
                      'There is more contrast at the finest scale (crisper or busier)', '%.2f', .15),
    'contrast_mid': ('contrast at the scale of small things', 'There is less contrast at the scale of small things',
                     'There is more contrast at the scale of small things', '%.2f', .2),
    'contrast_coarse': ('contrast between larger areas', 'There is less contrast between larger areas',
                        'There is more contrast between larger areas', '%.2f', .3),
    'edge_width': ('median width of a strong edge', 'Edges are sharper', 'Edges are softer', '%.2f px', .1),
    'edge_razor': ('share of strong edges one pixel wide', 'Fewer edges are fully sharp', 'More edges are razor sharp (one pixel wide)', '%.0f %%', 4.),
    'edge_spread': ('how much edge width differs (wide against narrow)', 'Edge sharpness differs less across the picture (a lens has one plane of focus)',
                    'Edge sharpness differs more across the picture', '%.2f', .15),
    'noise_dark': ('grain in calm dark areas', 'The dark areas are cleaner (less grain)', 'The dark areas are noisier', '%.2f of 255', .25),
    'noise_mid': ('grain in calm middle tones', 'The middle tones are cleaner (less grain)', 'The middle tones are noisier', '%.2f of 255', .25),
    'noise_bright': ('grain in calm bright areas', 'The bright areas are cleaner (less grain)', 'The bright areas are noisier', '%.2f of 255', .25),
    'noise_colour': ('colour grain against brightness grain', 'The grain has less colour in it (it is grey)', 'The grain is more coloured', '%.2f', .1),
    'noise_shadow_ratio': ('grain of the dark areas against the bright ones', 'Grain grows less toward the shadows',
                           'Grain grows more toward the shadows', '%.2f', .2),
    'sat_top': ('saturation of the most coloured twentieth', 'The strongest colours are duller', 'The strongest colours are more saturated', '%.2f', .04),
    'colourfulness': ('mean saturation', 'The picture has less colour overall', 'The picture has more colour overall', '%.3f', .03),
    'shadow_warmth': ('red against blue in the shadows', 'The shadows are bluer (cooler)', 'The shadows are warmer', '%+.3f', .02),
    'highlight_warmth': ('red against blue in the highlights', 'The highlights are bluer (cooler)', 'The highlights are warmer', '%+.3f', .02),
    'tint_split': ('difference of tint between shadows and highlights', 'Shadows and highlights differ less in tint (a camera\'s shadows take the colour of the sky or the room)',
                   'Shadows and highlights differ more in tint', '%.3f', .015),
    'fringe': ('colour fringe at strong edges', 'High-contrast edges are cleaner of colour fringes', 'High-contrast edges carry stronger colour fringes', '%.2f of 255', .5),
    'corner_falloff': ('corners against centre, in stops', 'The corners are darker against the centre', 'The corners are brighter against the centre', '%+.2f', .15),
    'detail_falloff': ('fine detail at the edges against the centre, in stops', 'Fine detail falls off more toward the edges of the frame',
                       'The edges of the frame carry more fine detail against the centre (a lens is softer there)', '%+.2f', .15),
    'flat_share': ('share that is one flat tone', 'Less of the frame is one flat tone', 'More of the frame is one perfectly flat tone', '%.1f %%', 1.),
    'gradient_share': ('share that is a perfectly smooth gradient', 'Less of the frame is a smooth gradient',
                       'More of the frame is a perfectly smooth gradient (no grain, no texture)', '%.1f %%', 1.),
    'clean_share': ('share of the middle tones without any grain or texture', 'Less of the middle tones is perfectly clean',
                    'More of the middle tones is perfectly clean (no grain, no texture)', '%.1f %%', 1.),
    'grain_floor': ('grain of the calmest middle-tone areas', 'The calmest areas are cleaner (no grain at all)',
                    'Even the calmest areas are grainier', '%.2f of 255', .15),
    'pure_colour': ('share that is pure, fully saturated colour', 'Less of the picture is pure colour',
                    'More of the picture is pure, fully saturated colour', '%.2f %%', .5),
    'headroom': ('distance of the very brightest points from white', 'The brightest points come closer to white',
                 'The brightest points stay farther from white (a camera lets small highlights blow out)', '%.3f', .03),
}
for _h in HUES:
    WORDS['sat_' + _h] = ('saturation of the %ss' % _h, 'The %ss are duller' % _h, 'The %ss are more saturated' % _h, '%.2f', .04)
NAMES = list(WORDS)
# The side on which a render usually lies, from what renderers and cameras do in general: edges one pixel wide and
# gradients without grain (no lens, no sensor), nothing near white (a cautious exposure under a film-like transform),
# purer colour than weathered things have. Only these numbers enter the "taken together" rule. The list was settled
# among eight candidates on the frames of two earlier films (tests/more/real_measure.py): the share of photographs
# the rule speaks on does not depend on the list, the share of renders it finds does.
RENDER_SIDE = dict(edge_razor='high', gradient_share='high', headroom='high', colourfulness='high')


# ---------------------------------------------------------------- reading
def ffmpeg():
    for f in (os.environ.get('FFMPEG'), os.environ.get('C2V_FFMPEG'), '/home/c2v/bin/ffmpeg', os.path.expanduser('~/bin/ffmpeg')):
        if f and os.path.isfile(f):
            return f
    return 'ffmpeg'


def read(path, work=WORK, ff=None):
    """A picture file as float32 [h, w, 3] in 0..1, brought down to `work` pixels on its long side by averaging
    (never enlarged; work=None: as it is). Returns (rgb, (width, height) of the file)."""
    # showinfo writes the size of the file's picture to the log before it is scaled: one read gives both
    vf = 'showinfo,'
    if work:
        vf += "scale=w='if(gte(iw,ih),min(iw,%d),-2)':h='if(gte(iw,ih),-2,min(ih,%d))':flags=area+accurate_rnd+full_chroma_int," % (work, work)
    p = subprocess.run([ff or ffmpeg(), '-nostdin', '-hide_banner', '-v', 'info', '-threads', '1', '-i', str(path), '-frames:v', '1', '-vf', vf + 'format=rgb24',
                        '-c:v', 'ppm', '-f', 'image2pipe', '-'], capture_output=True, timeout=180)
    if p.returncode or not p.stdout.startswith(b'P6'):
        raise ValueError('cannot read %s: %s' % (os.path.basename(str(path)), p.stderr.decode('utf-8', 'replace').strip()[-160:]))
    head = p.stdout.split(b'\n', 3)                 # P6 / W H / 255 / data
    w, h = (int(x) for x in head[1].split())
    rgb = np.frombuffer(head[3][:w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0
    said = re.search(r'Parsed_showinfo.* s:(\d+)x(\d+)', p.stderr.decode('utf-8', 'replace'))
    return rgb, ((int(said.group(1)), int(said.group(2))) if said else (w, h))


# ---------------------------------------------------------------- small tools
def luma(a):
    return a @ np.array([.2126, .7152, .0722], np.float32)


def box(a, k):
    """The mean over k x k pixels around each pixel (k odd; the border repeats its last pixel)."""
    if k <= 1:
        return a
    r = k // 2
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode='edge'), axis=axis, dtype=np.float64)
        n = a.shape[axis]
        hi = np.take(c, range(k, k + n), axis=axis)
        lo = np.take(c, range(0, n), axis=axis)
        a = ((hi - lo) / k).astype(np.float32)
    return a


def blocks(a, n):
    """[rows, cols, n * n] of the n x n blocks of a 2-D array (what does not fill a block at the right and the bottom is left out)."""
    h, w = a.shape[0] // n, a.shape[1] // n
    return a[:h * n, :w * n].reshape(h, n, w, n).swapaxes(1, 2).reshape(h, w, n * n)


def plane_rest(b, n):
    """Blocks with their own tilted plane taken out (the mean and the slope across the block): what is left is
    grain and texture, not a gradient. Returns (rest, the brightness range the plane covers in each block)."""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (x - x.mean()).ravel(), (y - y.mean()).ravel()
    m = b.mean(axis=2, keepdims=True)
    c = b - m
    sx, sy = (c @ x) / (x @ x), (c @ y) / (y @ y)
    rest = c - sx[..., None] * x - sy[..., None] * y
    return rest, (np.abs(sx) + np.abs(sy)) * (n - 1)


def pct(a, q):
    return float(np.percentile(a, q)) if a.size else float('nan')


def radius(h, w):
    """Distance from the centre of the frame: 0 in the middle, 1 in the corners."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return np.sqrt(((x - (w - 1) / 2) / (w / 2)) ** 2 + ((y - (h - 1) / 2) / (h / 2)) ** 2) / math.sqrt(2)


def cell_of(mask):
    """Where in the frame most of a set of pixels lies: one of nine places, or '' when it is spread evenly."""
    h, w = mask.shape
    if not mask.any():
        return ''
    counts = np.array([[mask[i * h // 3:(i + 1) * h // 3, j * w // 3:(j + 1) * w // 3].mean() for j in range(3)] for i in range(3)])
    i, j = np.unravel_index(int(counts.argmax()), counts.shape)
    if counts.max() < 2 * counts.mean():
        return ''
    return GRID[i][j]


# ---------------------------------------------------------------- the measure
def edges(L, rgb, a=3, least=.15, most=20000):
    """Strong edges along rows and columns: a step of at least `least` in brightness within 2a+1 pixels that rises
    or falls in one go. Per edge: its width in pixels (the step divided by its steepest pixel: 1 for a razor edge)
    and its colour fringe (how far red-green and blue-green leave the course of the brightness inside the edge).
    Returns (widths, fringes, a map of where the razor edges are)."""
    widths, fringes = [], []
    razor = np.zeros(L.shape, bool)
    span = 2 * a + 1
    for turned in (False, True):
        A = L.T if turned else L
        C = [(rgb[..., 0] - rgb[..., 1]), (rgb[..., 2] - rgb[..., 1])]
        C = [c.T if turned else c for c in C]
        d = A[:, 1:] - A[:, :-1]
        if d.shape[1] < span + 2:
            continue
        n = d.shape[1] - span + 1                   # windows of `span` neighbouring differences
        win = np.stack([d[:, k:k + n] for k in range(span)], axis=0)
        step = win.sum(axis=0)
        peak = np.abs(win).max(axis=0)
        ok = (np.abs(step) >= least) & (np.abs(win).sum(axis=0) <= 1.15 * np.abs(step)) & (np.abs(win[a]) >= peak)
        ii, xx = np.nonzero(ok)
        if ii.size > most:
            pick = np.random.default_rng(7).choice(ii.size, most, replace=False)
            ii, xx = ii[pick], xx[pick]
        if not ii.size:
            continue
        w = np.abs(step[ii, xx]) / np.maximum(peak[ii, xx], 1e-6)
        widths.append(w)
        cols = xx[:, None] + np.arange(span + 1)[None, :]
        prof = A[ii[:, None], cols]
        t = (prof - prof[:, :1]) / (prof[:, -1:] - prof[:, :1])
        f = np.zeros(ii.size, np.float32)
        for c in C:
            cp = c[ii[:, None], cols]
            f += np.abs(cp - (cp[:, :1] + (cp[:, -1:] - cp[:, :1]) * t)).max(axis=1)
        fringes.append(f / 2)
        sharp = w < 1.25
        if turned:
            razor[xx[sharp] + a, ii[sharp]] = True
        else:
            razor[ii[sharp], xx[sharp] + a] = True
    if not widths:
        return np.zeros(0), np.zeros(0), razor
    return np.concatenate(widths), np.concatenate(fringes), razor


def hsv(rgb):
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    c = mx - mn
    s = c / np.maximum(mx, 1e-4)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    safe = np.maximum(c, 1e-6)
    h = np.where(mx == r, ((g - b) / safe) % 6, np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) * 60.0
    return h, s, mx


def measure(rgb, places=False):
    """The numbers of one picture (float32 [h, w, 3] in 0..1, as read() gives it). A number that the picture does
    not let one measure (no dark area, no red in it, too few edges) is nan. places=True: also, for the numbers
    that have a place, where in the frame it is: returns (numbers, {name: place})."""
    h, w = rgb.shape[:2]
    L = luma(rgb)
    out, where = {}, {}
    # tone
    out['black_level'], out['white_level'] = pct(L, 1), pct(L, 99)
    hot, cold = rgb.max(axis=2) >= 254 / 255.0, L <= 2 / 255.0
    out['clipped'], out['crushed'] = 100.0 * float(hot.mean()), 100.0 * float(cold.mean())
    where['clipped'], where['crushed'] = cell_of(hot), cell_of(cold)
    out['tone_range'], out['midtone'] = out['white_level'] - out['black_level'], pct(L, 50)
    hist = np.histogram(L, bins=64, range=(0, 1))[0] / L.size
    out['hist_fill'] = 100.0 * float((hist >= .002).mean())
    # local contrast at three scales (times 100)
    b5, b21, b85 = box(L, 5), box(L, 21), box(L, 85)
    fine = L - b5
    out['contrast_fine'] = 100.0 * float(np.sqrt((fine ** 2).mean()))
    out['contrast_mid'] = 100.0 * float(np.sqrt(((b5 - b21) ** 2).mean()))
    out['contrast_coarse'] = 100.0 * float(np.sqrt(((b21 - b85) ** 2).mean()))
    # edges
    wd, fr, razor = edges(L, rgb)
    few = wd.size < 80
    out['edge_width'] = float('nan') if few else pct(wd, 50)
    out['edge_razor'] = float('nan') if few else 100.0 * float((wd < 1.25).mean())
    out['edge_spread'] = float('nan') if few else pct(wd, 90) / max(pct(wd, 10), 1e-3)
    out['fringe'] = float('nan') if few else 255.0 * float(fr.mean())
    where['edge_razor'] = where['edge_width'] = cell_of(razor)
    # grain in the calmest parts: 8 x 8 blocks with their plane taken out; the calmest fifth of each brightness
    n = 8
    bl = blocks(L, n)
    rest, _ = plane_rest(bl, n)
    sd = rest.std(axis=2) * 255.0
    mean = bl.mean(axis=2)
    usable = (mean > .012) & (mean < .97)
    for name, lo, hi in (('noise_dark', 0, .2), ('noise_mid', .2, .6), ('noise_bright', .6, 1.01)):
        sel = usable & (mean >= lo) & (mean < hi)
        out[name] = pct(sd[sel], 20) if sel.sum() >= 40 else float('nan')
    out['noise_shadow_ratio'] = out['noise_dark'] / out['noise_bright'] if out['noise_bright'] == out['noise_bright'] and out['noise_bright'] > .15 else float('nan')
    middle = (mean >= .08) & (mean <= .92)
    out['clean_share'] = 100.0 * float((sd[middle] <= .4).mean()) if middle.sum() >= 40 else float('nan')
    out['grain_floor'] = pct(sd[middle], 5) if middle.sum() >= 40 else float('nan')
    where['clean_share'] = cell_of(np.kron(middle & (sd <= .4), np.ones((n, n), bool)))
    calm = usable & (sd <= pct(sd[usable], 20)) if usable.sum() >= 40 else np.zeros(sd.shape, bool)
    lum = float(np.median(sd[calm])) if calm.any() else float('nan')
    if calm.any() and lum > .15:
        chroma = [plane_rest(blocks(rgb[..., k] - L, n), n)[0].std(axis=2)[calm] * 255.0 for k in (0, 2)]
        out['noise_colour'] = float(np.median(np.concatenate(chroma))) / lum
    else:
        out['noise_colour'] = float('nan')
    # colour
    hue, sat, val = hsv(rgb)
    lit = val > .1
    out['sat_top'] = pct(sat[lit], 95) if lit.any() else float('nan')
    out['colourfulness'] = float(sat[lit].mean()) if lit.any() else float('nan')
    pure = (sat >= .85) & (val >= .25)
    out['pure_colour'] = 100.0 * float(pure.mean())
    where['pure_colour'] = cell_of(pure)
    out['headroom'] = 1.0 - pct(rgb.max(axis=2), 99.9)
    coloured = (val > .15) & (sat > .15)
    for k, name in enumerate(HUES):
        centre = 60.0 * k
        sel = coloured & (np.abs((hue - centre + 180.0) % 360.0 - 180.0) < 30.0)
        out['sat_' + name] = pct(sat[sel], 90) if sel.mean() >= .01 else float('nan')
        if sel.mean() >= .01:
            where['sat_' + name] = cell_of(sel & (sat >= pct(sat[sel], 75)))
    total = rgb.sum(axis=2) + 1e-3
    warm = (rgb[..., 0] - rgb[..., 2]) / total
    green = (rgb[..., 1] - (rgb[..., 0] + rgb[..., 2]) / 2) / total
    seen = L > .02
    if seen.sum() > 100:
        lo, hi = seen & (L <= pct(L[seen], 20)), seen & (L >= pct(L[seen], 80)) & (rgb.max(axis=2) < 254 / 255.0)
        if lo.any() and hi.any():
            out['shadow_warmth'], out['highlight_warmth'] = float(warm[lo].mean()), float(warm[hi].mean())
            out['tint_split'] = float(math.hypot(out['highlight_warmth'] - out['shadow_warmth'], float(green[hi].mean()) - float(green[lo].mean())))
    for k in ('shadow_warmth', 'highlight_warmth', 'tint_split'):
        out.setdefault(k, float('nan'))
    # the lens: toward the corners
    rad = radius(h, w)
    mid, rim, corner = rad < .35, rad > .7, rad > .8
    out['corner_falloff'] = float(np.log2((L[corner].mean() + .01) / (L[mid].mean() + .01)))
    out['detail_falloff'] = float(np.log2((np.abs(fine[rim]).mean() + 1e-3) / (np.abs(fine[mid]).mean() + 1e-3)))
    # flat tones and perfect gradients
    ch = [blocks(rgb[..., k], 8) for k in range(3)]
    span = np.max([c.max(axis=2) - c.min(axis=2) for c in ch], axis=0)
    flat = (span <= 1.5 / 255.0) & usable
    out['flat_share'] = 100.0 * float(flat.mean())
    where['flat_share'] = cell_of(np.kron(flat, np.ones((8, 8), bool)))
    b16 = blocks(L, 16)
    rest16, tilt = plane_rest(b16, 16)
    m16 = b16.mean(axis=2)
    grad = (tilt >= 2 / 255.0) & (np.sqrt((rest16 ** 2).mean(axis=2)) <= .5 / 255.0) & (m16 > .012) & (m16 < .97)
    out['gradient_share'] = 100.0 * float(grad.mean())
    where['gradient_share'] = cell_of(np.kron(grad, np.ones((16, 16), bool)))
    out = {k: (float(v) if v == v and abs(v) != float('inf') else float('nan')) for k, v in out.items()}
    return (out, {k: v for k, v in where.items() if v}) if places else out


# ---------------------------------------------------------------- a set of photographs
def photographs(folder, photos=None):
    """The picture files of a folder that count as photographs: those the index calls so (photos: an index file
    as realcheck.py writes it; else the folder's own REAL.json; else the one a session is given), every picture file
    where there is no index."""
    folder = Path(folder)
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in PICTURES and p.is_file())
    for f in (photos, folder / 'REAL.json', os.path.expanduser(INDEX)):
        if not f or not Path(f).is_file():
            continue
        try:
            index = json.loads(Path(f).read_text())['pictures']
            known = [p for p in files if isinstance(index.get(p.name), dict)]
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if known or str(f) != os.path.expanduser(INDEX):      # the index a session is given speaks of its film's pack only
            return [p for p in known if index[p.name].get('photo') is True]
    return files


def reference(files, ff=None, log=None):
    """The numbers of a set of photographs: {version, work, n, names, values: {number: [one per photograph]},
    own: [the "taken together" score of each photograph against the others], left_out}."""
    names, rows, left = [], [], []
    for f in files:
        try:
            rgb, (w, h) = read(f, ff=ff)
        except (ValueError, OSError, subprocess.SubprocessError):
            left.append([Path(f).name, 'cannot be read'])
            continue
        if max(w, h) < SMALL * WORK:
            left.append([Path(f).name, 'smaller than %d pixels' % int(SMALL * WORK)])
            continue
        rows.append(measure(rgb))
        names.append(Path(f).name)
        if log:
            log('measured %s (%d x %d)' % (Path(f).name, w, h))
    return of_rows(rows, names, left)


def of_rows(rows, names=None, left=None):
    """A reference from the numbers of photographs already measured (a list of measure() results)."""
    values = {k: [(None if r.get(k) is None or r[k] != r[k] else round(r[k], 5)) for r in rows] for k in NAMES}
    own = []
    for i in range(len(rows)):                      # each photograph against the others: what "like the photographs" is
        rest = {k: [x for j, x in enumerate(v) if j != i] for k, v in values.items()}
        own.append(round(together_score({k: values[k][i] for k in NAMES}, rest)[0], 4))
    return dict(version=1, work=WORK, n=len(rows), names=list(names or []), left_out=list(left or []), values=values, own=own)


def load_reference(ref, ff=None):
    """A reference from what a caller has: the dictionary itself, the file of one, a list of picture files, or a
    folder of pictures (measured now, and kept in /tmp under the folder's listing so that the next call is quick)."""
    if isinstance(ref, dict):
        return ref
    if isinstance(ref, (list, tuple)):
        return reference(ref, ff)
    ref = Path(ref)
    if ref.is_file():
        return json.loads(ref.read_text())
    files = photographs(ref)
    key = hashlib.sha256(json.dumps([[p.name, p.stat().st_size, int(p.stat().st_mtime)] for p in files] + [WORK, NAMES]).encode()).hexdigest()[:16]
    kept = Path(os.environ.get('TMPDIR') or '/tmp') / ('photostats_%s.json' % key)
    try:
        return json.loads(kept.read_text())
    except (OSError, ValueError):
        pass
    got = reference(files, ff)
    try:
        tmp = kept.with_name(kept.name + '.%d' % os.getpid())
        tmp.write_text(json.dumps(got))
        os.replace(tmp, kept)
    except OSError:
        pass
    return got


# ---------------------------------------------------------------- a picture against the photographs
# The three rules of the head of this file. `outside` is quiet on photographs by measurement (MARGIN was set so),
# `together` and `set` by construction (ALPHA).
def column(ref, name):
    v = (ref.get('values') if 'values' in ref else ref).get(name) or []
    return np.array([x for x in v if x is not None], float)


def tail(x, v, side):
    """The share of the photographs at least as far to one side as x, x itself counted among them."""
    return (float(((v >= x) if side == 'high' else (v <= x)).sum()) + 1.0) / (v.size + 1.0)


def together_score(numbers, values):
    """(score, [(name, tail share)]): minus the sum of the logarithms of the render-side tail shares."""
    total, parts = 0.0, []
    for name, side in RENDER_SIDE.items():
        x, v = numbers.get(name), column(values, name)
        if x is None or x != x or v.size < MIN_REF:
            continue
        p = tail(x, v, side)
        total -= math.log(p)
        parts.append((name, p))
    return total, sorted(parts, key=lambda a: a[1])


def said(name, side, x, v, how, place=None):
    """One sentence about one number. how: the words for the photographs it lies beyond ("all 34", "31 of the 34")."""
    label, low, high, fmt, _ = WORDS[name]
    there = ('%s to %s there' % (fmt % v.min(), fmt % v.max())) if how.startswith('all') else 'median %s there' % (fmt % float(np.median(v)))
    return '%s than in %s photographs: %s %s here, %s%s.' % (high if side == 'high' else low, how, label, fmt % x, there,
                                                               (', mostly in %s of the frame' % place) if place else '')


def widen(n):
    """By how much the reach of the "outside" rule grows for a reference of n photographs: a few photographs span
    less than photographs do, and their spread is a guess. Measured (the head of tests/more/real_measure.py): with
    the plain reach a sentence fell on 18 to 27 % of held-out photographs at n = 12 and on 7 to 10 % at n = 32; with
    this factor on 2 to 7 % and on 1 to 6 %."""
    return max(1.0, FULL / float(max(n, 1))) ** 1.5


def findings(numbers, ref, margin=MARGIN, places=None, alpha=ALPHA):
    """What the first two rules say of one picture: a list of dicts (kind 'outside', 'together' or 'part', name,
    value, side, beyond, n, sentence), the farthest out first. Empty: nothing measured here tells it from them."""
    places = places or {}
    out = []
    for name in NAMES:
        x, v = numbers.get(name), column(ref, name)
        if x is None or x != x or v.size < MIN_REF:
            continue
        least = WORDS[name][4]
        spread = max(float(np.percentile(v, 90) - np.percentile(v, 10)), 1e-9)
        reach = max(margin * widen(v.size) * spread, least)
        side = 'high' if x > v.max() + reach else 'low' if x < v.min() - reach else None
        if side:
            far = ((x - v.max()) if side == 'high' else (v.min() - x)) / max(spread, least)
            out.append(dict(kind='outside', name=name, value=x, side=side, beyond=int(v.size), n=int(v.size), far=round(far, 3),
                            sentence=said(name, side, x, v, 'all %d' % v.size, places.get(name) if side == 'high' else None)))
    out.sort(key=lambda f: -f['far'])
    out = out[:MOST]
    own = ref.get('own') or []
    score, parts = together_score(numbers, ref)
    if own and parts:
        beyond = sum(1 for s in own if s < score)
        if (len(own) - beyond + 1.0) / (len(own) + 1.0) <= alpha:
            out.append(dict(kind='together', name='', value=round(score, 3), side='', beyond=beyond, n=len(own),
                            sentence='Taken together, the numbers on which a render usually gives itself away (%s) lie farther to the render side '
                                     'than in %d of the %d photographs.' % (', '.join(WORDS[k][0] for k in RENDER_SIDE), beyond, len(own))))
            for name, p in parts[:WEAK]:
                v, side = column(ref, name), RENDER_SIDE[name]
                if p > .25 or any(f['name'] == name for f in out):
                    continue
                b = int(((v < numbers[name]) if side == 'high' else (v > numbers[name])).sum())
                out.append(dict(kind='part', name=name, value=numbers[name], side=side, beyond=b, n=int(v.size),
                                sentence=said(name, side, numbers[name], v, '%d of the %d' % (b, v.size), places.get(name) if side == 'high' else None)))
    return out


def set_findings(rows, ref, alpha=ALPHA):
    """What the third rule says of several pictures (a list of measure() results, of different shots or views):
    the numbers on which every picture lies in the same small tail of the photographs."""
    k = len(rows)
    if k < 2:
        return []
    small = (alpha / (2.0 * len(NAMES))) ** (1.0 / k)
    out = []
    for name in NAMES:
        v = column(ref, name)
        xs = [r.get(name) for r in rows]
        if v.size < MIN_REF or any(x is None or x != x for x in xs):
            continue
        label, low, high, fmt, least = WORDS[name]
        for side in ('high', 'low'):
            tails = [tail(x, v, side) for x in xs]
            if max(tails) > small or min(abs(x - float(np.median(v))) for x in xs) < least:
                continue
            b = min(int(((v < x) if side == 'high' else (v > x)).sum()) for x in xs)
            text = 'In all %d pictures %s than in %d of the %d photographs: %s %s to %s here, median %s there.' % (
                k, (high if side == 'high' else low)[0].lower() + (high if side == 'high' else low)[1:], b, v.size, label,
                fmt % min(xs), fmt % max(xs), fmt % float(np.median(v)))
            out.append(dict(kind='set', name=name, side=side, beyond=b, n=int(v.size), far=round(-sum(math.log(t) for t in tails), 3), sentence=text))
    out.sort(key=lambda f: -f['far'])
    return out[:MOST]


def compare(picture, references, margin=MARGIN, ff=None):
    """A picture (a file) against real photographs (a folder, a reference file, a list of files or a reference):
    sentences, the strongest first, only where the picture lies outside what the photographs span. An empty list:
    nothing measured here tells it from them."""
    ref = load_reference(references, ff)
    rgb, _ = read(picture, ff=ff)
    numbers, places = measure(rgb, places=True)
    return [f['sentence'] for f in findings(numbers, ref, margin, places)]


def compare_set(pictures, references, ff=None):
    """Several pictures of different shots or views against the photographs: sentences true of every one of them."""
    ref = load_reference(references, ff)
    return [f['sentence'] for f in set_findings([measure(read(p, ff=ff)[0]) for p in pictures], ref)]


def report(picture, ref, margin=MARGIN, ff=None):
    """One picture with its numbers: dict(picture, size, photographs, numbers, places, findings)."""
    rgb, size = read(picture, ff=ff)
    numbers, places = measure(rgb, places=True)
    return dict(picture=str(picture), size=list(size), photographs=ref.get('n', 0), places=places,
                numbers={k: (None if v != v else round(v, 5)) for k, v in numbers.items()}, findings=findings(numbers, ref, margin, places))


def main(argv):
    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    if '-h' in argv or '--help' in argv or not argv:
        print(__doc__)
        return 0
    ff = opt('--ffmpeg')
    if '--reference' in argv:
        files = photographs(opt('--reference'), opt('--photos'))
        got = reference(files, ff, log=(lambda s: print(s, file=sys.stderr)) if '--verbose' in argv else None)
        out = opt('--out')
        if out:
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_text(json.dumps(got))
        print('%d photographs measured, %d left out%s' % (got['n'], len(got['left_out']), (': ' + out) if out else ''))
        return 0 if got['n'] >= MIN_REF else 3
    given = opt('--ref') or next((f for f in (os.path.expanduser(HERE), os.path.expanduser('~/work/ref/img')) if os.path.exists(f)), None)
    if not given:
        print('give the photographs to compare with: --ref FOLDER or --ref REFERENCE.json', file=sys.stderr)
        return 2
    taking = ('--ref', '--json', '--margin', '--ffmpeg')
    pics = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in taking)]
    ref = load_reference(given, ff)
    if ref.get('n', 0) < MIN_REF:
        print('only %d photographs to compare with (at least %d are needed): nothing is said' % (ref.get('n', 0), MIN_REF))
        return 3
    margin = float(opt('--margin', MARGIN))
    reports = []
    for pic in pics:
        try:
            r = report(pic, ref, margin, ff)
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            print('%s: %s' % (pic, e))
            reports.append(dict(picture=str(pic), error=str(e)))
            continue
        reports.append(r)
        print('%s (%d x %d) against %d photographs:' % (pic, r['size'][0], r['size'][1], r['photographs']))
        for f in r['findings']:
            print('- ' + f['sentence'])
        if not r['findings']:
            print('- nothing measured here tells it from the photographs (%d numbers).' % sum(1 for v in r['numbers'].values() if v is not None))
        if '--numbers' in argv:
            for k in NAMES:
                v, x = column(ref, k), r['numbers'][k]
                print('    %-20s %10s   photographs %s' % (k, '-' if x is None else '%.3f' % x,
                                                         ('%.3f .. %.3f (median %.3f, %d)' % (v.min(), v.max(), float(np.median(v)), v.size)) if v.size else '-'))
    rows = [{k: (float('nan') if v is None else v) for k, v in r['numbers'].items()} for r in reports if 'numbers' in r]
    both = set_findings(rows, ref)
    if len(rows) > 1:
        print('The %d pictures together (this means something only where they are of different shots or views):' % len(rows))
        for f in both:
            print('- ' + f['sentence'])
        if not both:
            print('- no number lies on the same far side of the photographs in all of them.')
    if opt('--json'):
        Path(opt('--json')).parent.mkdir(parents=True, exist_ok=True)
        Path(opt('--json')).write_text(json.dumps(dict(reference=dict(n=ref.get('n'), work=ref.get('work')), margin=margin, pictures=reports, together=both), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
