#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Lens and film effects after the farm: scene-linear EXR frames in, finished 8-bit frames out, on the CPU.

    PY=~/blender/4.5/python/bin/python3.11          (Blender's own Python: it has numpy, OpenImageIO, PyOpenColorIO)
    $PY kit/lensfilm/lensfilm.py apply EXR_DIR OUT_DIR --shot SHOT.json [--look LOOK.json|none] [--jobs N]
    $PY kit/lensfilm/lensfilm.py run   RUN [--look LOOK.json|none] [--jobs N]     RUN/farm/exr -> RUN/farm/out (see run();
                                                    the scheduler's pass, lookfarm.py, writes beside and keeps the farm's pictures)
    $PY kit/lensfilm/lensfilm.py params                                          the parameters and their neutral values

The look is a choice of each film and is data: a JSON object written from that film's own bible. This file holds no
look of any period or stock. Without a look, or with the look "none", a frame gets the display transform of its
shot (the view transform, look and exposure the scene was built under, read from SHOT.json, computed with Blender's
own OpenColorIO configuration) and nothing else: no resampling, no blur, no grain, no dither. Each effect is skipped
while its amount is zero, so a look touches only what it names. The same look is applied to every shot of a film;
what differs per shot is its display transform and the seed of the grain.

Order: exposure and balance -> lens (distortion and lateral colour, veiling scatter, softness, fall-off to the
corners) -> film (halation, tone, grain) -> the shot's display transform -> black and white level -> 8 bit.
Lengths are pixels at "reference_width" and scale with the picture. See PARAMS for every parameter.
A shot that is filmed by a small camera (kit/camlike.py; its file says so, or the look names one as "camera") is
finished as that camera instead: its exposure follows the shot's frames, and its lens and sensor take the place of
the look's lens and film (camera_of).

Three safeguards are general and always reported in OUT_DIR/lensfilm.json:
  detail_floor   the contrast that is left at a quarter of the sampling frequency (fine detail at 100 %) after all
                 blurs of the look; softness that would go under the floor is reduced to meet it, and reported
  limit          light above this level is not spread by scatter and halation, so a few very bright small
                 things do not flood their surroundings and run together
  checks         on every Nth frame the finished frame is compared with the plain conversion of the same EXR:
                 detail kept at 100 %, hue moved (by sector, blue named), small bright features that merged
"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENIMAGEIO_THREADS'):
    os.environ.setdefault(_v, '1')
os.environ.setdefault('NUMPY_MADVISE_HUGEPAGE', '0')       # keep_heap() below says why
import argparse  # noqa: E402
import ctypes  # noqa: E402
import functools  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import multiprocessing  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import zlib  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
PARAMS = {
    'name': ('', 'free text: what this look is, for the report'),
    'reference_width': (3840, 'the picture width for which the lengths below are given, in pixels'),
    'exposure': (0.0, 'stops added to every shot, on top of the shot\'s own exposure'),
    'balance': ([1.0, 1.0, 1.0], 'gain of red, green, blue in scene-linear light'),
    'distortion': (0.0, 'radial distortion: displacement at the corner as a part of the half diagonal; negative = barrel'),
    'chromatic': ({'red': 0.0, 'blue': 0.0}, 'lateral colour: how many pixels larger (+) or smaller (-) red and blue are imaged at the corner'),
    'weave': ({'amount': 0.0, 'period': 8.0}, 'gate weave: the whole picture wanders by this many pixels (RMS), slowly, over about PERIOD frames'),
    'scatter': ({'amount': 0.0, 'radius': [12.0, 60.0, 240.0], 'weights': [0.6, 0.3, 0.1], 'limit': 16.0},
                'veiling glare: this part of the light is spread wide (radii in pixels, with their weights); light above LIMIT is not spread (0 = no limit)'),
    'blur': ({'sigma': 0.0, 'edge_sigma': 0.0}, 'softness of the lens: Gaussian sigma in pixels at the centre and at the corner'),
    'vignette': ({'amount': 0.0, 'power': 2.0}, 'fall-off: part of the light lost at the corner, rising with distance^POWER'),
    'halation': ({'amount': 0.0, 'radius': 30.0, 'tint': [1.0, 0.35, 0.12], 'knee': 1.0, 'limit': 16.0},
                 'light above KNEE (scene-linear; 1 = a white card) that returns through the film base: spread over RADIUS pixels, coloured TINT'),
    'tone': ({'contrast': 1.0, 'pivot': 0.18, 'shoulder': 0.0, 'saturation': 1.0, 'hue_keep': 1.0, 'black': 0.0, 'white': 1.0},
             'tone curve before the display transform: CONTRAST around PIVOT (scene-linear), SHOULDER (0 = none; else the level that maps to '
             'white, highlights are compressed toward it), SATURATION; HUE_KEEP 1 applies the curve to luminance and keeps every hue, 0 applies '
             'it to each channel (hues move). After the display transform: BLACK and WHITE are the display levels of black and white (0..1)'),
    'grain': ({'amount': 0.0, 'size': 1.0, 'clump': 0.0, 'clump_size': 4.0, 'chroma': 0.0, 'floor': 0.0},
              'grain: AMOUNT in stops RMS (it multiplies the light), SIZE its sigma in pixels, CLUMP the part that comes in larger clumps of '
              'CLUMP_SIZE pixels, CHROMA 0 = the same grain in all colours, 1 = independent, FLOOR an added grain in scene-linear units that stays in black'),
    'dither': (0.0, 'noise of this many 8-bit steps added before rounding (1 = one step, triangular)'),
    'detail_floor': (0.5, 'least contrast kept at a quarter of the sampling frequency; softness beyond it is reduced'),
}
NEUTRAL = {k: v[0] for k, v in PARAMS.items()}
VIEW = {'display': 'sRGB', 'view_transform': 'Standard', 'look': 'None', 'exposure': 0.0, 'gamma': 1.0}


# ---------------------------------------------------------------- the look
def load_look(arg):
    """ARG: None, "none", a JSON text, a path of a JSON file, or a dict. Returns the complete look (every parameter
    present). Unknown names are an error: a misspelt parameter must not silently do nothing."""
    if arg is None or (isinstance(arg, str) and arg.strip().lower() in ('', 'none')):
        d = {}
    elif isinstance(arg, dict):
        d = arg
    else:
        s = str(arg)
        d = json.loads(s if s.lstrip().startswith('{') else Path(s).read_text())
    if isinstance(d, str):
        if d.strip().lower() != 'none':
            raise SystemExit('lensfilm: a look is an object of parameters or "none", not %r' % d)
        d = {}
    if d.get('look') == 'none' and set(d) <= {'look', 'camera'}:
        d = {k: v for k, v in d.items() if k != 'look'}
    look = json.loads(json.dumps(NEUTRAL))
    for k, v in d.items():
        if k == 'camera':                   # not a parameter of the look: the small camera of the shots (see camera_of); absent from a look without it
            if v is not None:
                look[k] = v
            continue
        if k not in PARAMS:
            raise SystemExit('lensfilm: unknown look parameter %r (known: %s)' % (k, ', '.join(sorted(PARAMS))))
        if isinstance(NEUTRAL[k], dict):
            if not isinstance(v, dict):
                raise SystemExit('lensfilm: %s must be an object with %s' % (k, ', '.join(NEUTRAL[k])))
            for kk, vv in v.items():
                if kk not in NEUTRAL[k]:
                    raise SystemExit('lensfilm: unknown parameter %s.%s (known: %s)' % (k, kk, ', '.join(NEUTRAL[k])))
                look[k][kk] = vv
        else:
            look[k] = v
    return look


def is_neutral(look):
    """True when the look asks for nothing: then a frame gets its display transform and is otherwise untouched."""
    t = look['tone']
    return (look['exposure'] == 0 and list(look['balance']) == [1, 1, 1] and look['distortion'] == 0
            and look['chromatic']['red'] == 0 and look['chromatic']['blue'] == 0 and look['weave']['amount'] == 0
            and look['scatter']['amount'] == 0 and look['blur']['sigma'] == 0 and look['blur']['edge_sigma'] == 0
            and look['vignette']['amount'] == 0 and look['halation']['amount'] == 0
            and t['contrast'] == 1 and t['shoulder'] == 0 and t['saturation'] == 1 and t['black'] == 0 and t['white'] == 1
            and look['grain']['amount'] == 0 and look['grain']['floor'] == 0 and look['dither'] == 0)


def look_id(look):
    return hashlib.sha256(json.dumps(look, sort_keys=True).encode()).hexdigest()[:16]


def camera_of(look, shot):
    """The small camera a shot is finished as (kit/camlike.py), or None for nearly every shot: the look's `camera`
    (a kind's name or an object for every shot, "shot", "off"), else the camera the shot's own file carries
    (`camlike` in SHOT.json, written by the farm from the scene). Such a shot gets that camera's exposure, metered
    over its frames, and that camera's lens and sensor in place of the look's lens and film."""
    if look.get('camera') is None and not shot.get('camlike'):
        return None
    kit = str(Path(__file__).resolve().parent.parent)
    if kit not in sys.path:
        sys.path.insert(0, kit)
    import camlike
    return camlike.after(look.get('camera'), shot.get('camlike'))


# ---------------------------------------------------------------- files
def _oiio():
    try:
        import OpenImageIO as oiio
    except ImportError:
        raise SystemExit('lensfilm: OpenImageIO is not in this Python; run with Blender\'s own (BLENDER/4.5/python/bin/python3.11)')
    oiio.attribute('threads', 1)
    return oiio


def read_exr(path):
    """The R, G, B of an EXR file as float32 (h, w, 3), top row first. Values are scene-linear."""
    oiio = _oiio()
    buf = oiio.ImageBuf(str(path))
    if buf.has_error or buf.spec().width == 0:
        raise RuntimeError('cannot read %s: %s' % (path, buf.geterror()))
    names = list(buf.spec().channelnames)
    px = np.asarray(buf.get_pixels(oiio.FLOAT), np.float32)
    idx = []
    for c in 'RGB':
        hit = [i for i, n in enumerate(names) if n == c] or [i for i, n in enumerate(names) if n.endswith('Combined.' + c)] \
            or [i for i, n in enumerate(names) if n.endswith('.' + c)]
        if not hit:
            raise RuntimeError('%s has no %s channel (channels: %s)' % (path, c, names))
        idx.append(hit[0])
    a = np.ascontiguousarray(px[:, :, idx])
    return np.nan_to_num(a, nan=0.0, posinf=65504.0, neginf=0.0)


def write_png(path, rgb8):
    oiio = _oiio()
    h, w = rgb8.shape[:2]
    spec = oiio.ImageSpec(w, h, 3, oiio.UINT8)
    spec.attribute('png:compressionLevel', 3)
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(0, w, 0, h), np.ascontiguousarray(rgb8))
    if not buf.write(str(path), oiio.UINT8):
        raise RuntimeError('cannot write %s: %s' % (path, buf.geterror()))


def read_png(path):
    oiio = _oiio()
    buf = oiio.ImageBuf(str(path))
    return np.asarray(buf.get_pixels(oiio.UINT8))[:, :, :3]


# ---------------------------------------------------------------- the display transform of a shot
_PROC = {}


def ocio_config(explicit=None):
    """Blender's colour configuration: the one named, $OCIO, or the one beside this Python."""
    cands = [explicit, os.environ.get('OCIO')]
    exe = Path(sys.executable).resolve()
    for up in exe.parents:
        cands.append(up / 'datafiles' / 'colormanagement' / 'config.ocio')
    for base in (Path.home() / 'blender', ):
        cands += sorted(base.glob('*/datafiles/colormanagement/config.ocio'))
    for c in cands:
        if c and Path(c).is_file():
            return str(c)
    return None


def display_processor(view, config=None):
    """The transform from scene-linear to display code values that Blender applies when it saves a rendered frame
    under VIEW = {display, view_transform, look, exposure, gamma}; built the way Blender builds it."""
    key = json.dumps([view, config], sort_keys=True)
    if key in _PROC:
        return _PROC[key]
    v = dict(VIEW, **{k: view[k] for k in view if k in VIEW})
    if view.get('use_curve_mapping') or view.get('use_white_balance'):
        raise SystemExit('lensfilm: the shot uses view curves or view white balance; this tool does not reproduce them')
    plain = v['view_transform'] == 'Standard' and v['look'] in ('None', '', None) and v['display'] == 'sRGB'
    proc = None
    try:
        import PyOpenColorIO as OCIO
        path = ocio_config(config)
        if path:
            cfg = OCIO.Config.CreateFromFile(path)
            group = OCIO.GroupTransform()
            src = OCIO.ROLE_SCENE_LINEAR
            look = v['look'] if v['look'] not in ('None', '', None) else None
            if look:
                found = cfg.getLook(look)                       # after a look the picture is in the look's process space
                dst = found.getProcessSpace() if found is not None else None
                if found is None:
                    raise SystemExit('lensfilm: the colour configuration has no look named %r' % look)
                if dst:
                    lt = OCIO.LookTransform()
                    lt.setSrc(src)
                    lt.setDst(dst)
                    lt.setLooks(look)
                    group.appendTransform(lt)
                    src = dst
                else:
                    look = None
            dv = OCIO.DisplayViewTransform()
            dv.setSrc(src)
            dv.setDisplay(v['display'])
            dv.setView(v['view_transform'])
            dv.setLooksBypass(bool(look))
            group.appendTransform(dv)
            proc = cfg.getProcessor(group).getDefaultCPUProcessor()
    except ImportError:
        proc = None
    if proc is None and not plain:
        raise SystemExit('lensfilm: view %s / look %s needs PyOpenColorIO and Blender\'s config.ocio (give --ocio PATH)' % (v['view_transform'], v['look']))
    _PROC[key] = (proc, v)
    return _PROC[key]


def display(lin, view, config=None):
    """Scene-linear (h, w, 3) float32 -> display values 0..1 (float32), as Blender would save the frame."""
    proc, v = display_processor(view, config)
    a = np.ascontiguousarray(lin, np.float32) * np.float32(2.0 ** float(v['exposure']))
    if proc is not None:
        proc.applyRGB(a)
    else:
        a = np.clip(a, 0.0, None)
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1.0 / 2.4) - 0.055).astype(np.float32)
    g = float(v['gamma'])
    if g != 1.0:
        a = np.power(np.clip(a, 0.0, None), 1.0 / max(g, 1e-6)).astype(np.float32)
    return np.clip(a, 0.0, 1.0)


def to8(disp, rng=None, dither=0.0):
    a = disp * 255.0
    if dither and rng is not None:
        a = a + np.float32(dither) * (rng.random(a.shape, np.float32) - rng.random(a.shape, np.float32))
    return np.clip(np.rint(a), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- image tools (numpy only)
def _taps(sigma):
    r = max(1, int(np.ceil(3.0 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-0.5 * (x / np.float32(sigma)) ** 2)
    return (k / k.sum()).astype(np.float32)


def _conv(a, k, axis):
    r = len(k) // 2
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r, r)
    p = np.pad(a, pad, mode='edge')
    out = np.zeros_like(a)
    n = a.shape[axis]
    for i, w in enumerate(k):
        sl = [slice(None)] * a.ndim
        sl[axis] = slice(i, i + n)
        out += w * p[tuple(sl)]
    return out


def _half(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    if (h, w) != a.shape[:2]:
        a = np.pad(a, [(0, a.shape[0] % 2), (0, a.shape[1] % 2)] + [(0, 0)] * (a.ndim - 2), mode='edge')
        h, w = a.shape[:2]
    return a.reshape((h // 2, 2, w // 2, 2) + a.shape[2:]).mean((1, 3))


def _double(a):
    for axis in (0, 1):
        n = a.shape[axis]
        prev = np.take(a, np.maximum(np.arange(n) - 1, 0), axis=axis)
        nxt = np.take(a, np.minimum(np.arange(n) + 1, n - 1), axis=axis)
        even, odd = 0.75 * a + 0.25 * prev, 0.75 * a + 0.25 * nxt
        shape = list(a.shape)
        shape[axis] = 2 * n
        out = np.empty(shape, a.dtype)
        sl = [slice(None)] * a.ndim
        sl[axis] = slice(0, None, 2)
        out[tuple(sl)] = even
        sl[axis] = slice(1, None, 2)
        out[tuple(sl)] = odd
        a = out
    return a


def gauss(a, sigma):
    """Gaussian blur of (h, w[, c]) float32 with edges repeated. A wide blur is made on a reduced copy and enlarged,
    which is exact enough for glows (the width is right to about a tenth) and cheap."""
    if sigma < 0.2:
        return a
    lev, s = 0, float(sigma)
    while s > 4.0 and min(a.shape[:2]) >> (lev + 1) >= 16:
        lev += 1
        s = sigma / float(1 << lev)
    if lev == 0:
        return _conv(_conv(a, _taps(s), 0), _taps(s), 1)
    small = a
    for _ in range(lev):
        small = _half(small)
    small = _conv(_conv(small, _taps(s), 0), _taps(s), 1)
    for _ in range(lev):
        small = _double(small)
    return np.ascontiguousarray(small[:a.shape[0], :a.shape[1]])


def soft_limit(x, limit):
    """X unchanged up to half of LIMIT, then bent so that it never passes LIMIT (0 = no limit)."""
    if not limit or limit <= 0:
        return x
    h = np.float32(limit / 2.0)
    return np.where(x <= h, x, h + h * (1.0 - np.exp(-(x - h) / h))).astype(np.float32)


def _cubic(t):
    return (((-t + 2) * t - 1) * t / 2, ((3 * t - 5) * t * t + 2) / 2, ((-3 * t + 4) * t + 1) * t / 2, (t - 1) * t * t / 2)


def _squeeze(x):          # resampling is done on bounded values, so that a sharp filter does not ring around lamps
    return x / (1.0 + x)


def _expand(g):
    g = np.clip(g, 0.0, 0.99995)
    return g / (1.0 - g)


def scale_shift(ch, k, dx, dy):
    """One channel imaged K times larger about the centre and moved by (DX, DY) pixels: cubic, one axis at a time."""
    h, w = ch.shape
    g = _squeeze(np.maximum(ch, 0.0))
    for axis, n, d in ((1, w, dx), (0, h, dy)):
        c = (n - 1) / 2.0
        pos = c + (np.arange(n, dtype=np.float64) - c) / k - d
        i = np.floor(pos).astype(np.int64)
        ws = _cubic((pos - i).astype(np.float32))
        out = np.zeros_like(g)
        for j in range(4):
            wj = ws[j].reshape((1, -1) if axis == 1 else (-1, 1))
            out += np.take(g, np.clip(i - 1 + j, 0, n - 1), axis=axis) * wj
        g = out
    return _expand(g)


def warp(ch, k1, k, dx, dy):
    """One channel through radial distortion K1 (plus scale K and shift): cubic in both axes at once (16 samples)."""
    h, w = ch.shape
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    r0 = float(np.hypot(cx, cy))
    yy, xx = np.meshgrid((np.arange(h, dtype=np.float32) - cy) / r0, (np.arange(w, dtype=np.float32) - cx) / r0, indexing='ij')
    f = (1.0 + np.float32(k1) * (xx * xx + yy * yy)) / np.float32(k)
    sx, sy = cx + xx * f * r0 - dx, cy + yy * f * r0 - dy
    ix, iy = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
    wx, wy = _cubic(sx - ix), _cubic(sy - iy)
    g = _squeeze(np.maximum(ch, 0.0))
    out = np.zeros_like(g)
    for j in range(4):
        row = np.clip(iy - 1 + j, 0, h - 1)
        acc = np.zeros_like(g)
        for i in range(4):
            acc += g[row, np.clip(ix - 1 + i, 0, w - 1)] * wx[i]
        out += acc * wy[j]
    return _expand(out)


def noise(rng, shape, sigma):
    """A field of unit variance whose grains are SIGMA pixels wide."""
    if sigma <= 4.0:
        f = rng.standard_normal(shape, np.float32)
        if sigma >= 0.3:
            f = gauss(f, sigma)
            f /= max(float(f.std()), 1e-6)
        return f
    lev = 0
    while sigma / (1 << lev) > 2.0:
        lev += 1
    small = rng.standard_normal(((shape[0] >> lev) + 2, (shape[1] >> lev) + 2), np.float32)
    small = gauss(small, sigma / (1 << lev))
    for _ in range(lev):
        small = _double(small)
    f = np.ascontiguousarray(small[:shape[0], :shape[1]])
    return f / max(float(f.std()), 1e-6)


# ---------------------------------------------------------------- the safeguards
QUARTER = 0.25          # cycles per pixel: the detail of rivets and small type at 100 %


def mtf_gauss(sigma, f=QUARTER):
    return float(np.exp(-2.0 * np.pi ** 2 * sigma ** 2 * f ** 2))


def detail_budget(look, width):
    """How much contrast the look leaves at a quarter of the sampling frequency, and the softness that is allowed.
    Returns a dict for the report with the sigma that is used in place of the one asked."""
    s = width / float(look['reference_width'])
    sc = look['scatter']
    lobes = sum(w * mtf_gauss(r * s) for r, w in zip(sc['radius'], sc['weights'])) / max(sum(sc['weights']), 1e-9)
    m_scatter = 1.0 - sc['amount'] * (1.0 - lobes)
    resampled = look['distortion'] != 0 or look['weave']['amount'] != 0
    m_resample = 0.9 if resampled else (0.97 if (look['chromatic']['red'] or look['chromatic']['blue']) else 1.0)
    asked = look['blur']['sigma'] * s
    other = m_scatter * m_resample
    floor = float(look['detail_floor'])
    used = asked
    if other * mtf_gauss(asked) < floor:
        need = floor / other
        used = 0.0 if need >= 1.0 else float(np.sqrt(-np.log(need) / (2.0 * np.pi ** 2 * QUARTER ** 2)))
        used = min(used, asked)
    k = used / asked if asked > 0 else 1.0
    return dict(floor=floor, asked_sigma_px=round(asked, 3), used_sigma_px=round(used, 3), edge_sigma_px=round(look['blur']['edge_sigma'] * s * k, 3),
                scale=round(k, 4), contrast_at_quarter=round(other * mtf_gauss(used), 4), reduced=bool(used < asked - 1e-9),
                unreachable=bool(other < floor))


def features_count(luma8, code=235, most=64, least=3):
    """How many separate small bright things a frame shows: connected groups of at least LEAST pixels at or above
    CODE that are at most MOST pixels wide and high (a single bright pixel is grain, not a lamp). Returns the
    count, or None when there are too many runs to count quickly."""
    m = luma8 >= code
    if not m.any():
        return 0
    d = np.diff(np.concatenate([np.zeros((m.shape[0], 1), np.int8), m.astype(np.int8), np.zeros((m.shape[0], 1), np.int8)], 1), axis=1)
    ys, xs = np.nonzero(d == 1)
    ye, xe = np.nonzero(d == -1)
    if len(ys) > 150000:
        return None
    parent = list(range(len(ys)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    start = np.searchsorted(ys, np.arange(m.shape[0] + 1))
    for y in range(1, m.shape[0]):
        a0, a1, b0, b1 = start[y - 1], start[y], start[y], start[y + 1]
        i, j = a0, b0
        while i < a1 and j < b1:
            if xs[i] <= xe[j] and xs[j] <= xe[i]:              # runs touch (8-connected: ends are exclusive, so <= joins corners)
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[ri] = rj
            if xe[i] < xe[j]:
                i += 1
            else:
                j += 1
    box = {}
    for i in range(len(ys)):
        r = find(i)
        b = box.get(r)
        if b is None:
            box[r] = [xs[i], xe[i], ys[i], ys[i], xe[i] - xs[i]]
        else:
            b[0], b[1], b[3], b[4] = min(b[0], xs[i]), max(b[1], xe[i]), ys[i], b[4] + xe[i] - xs[i]
    return sum(1 for b in box.values() if b[1] - b[0] <= most and b[3] - b[2] < most and b[4] >= least)


def compare(plain8, done8):
    """What the look did to a frame, against the plain conversion of the same EXR: detail kept at 100 %, hue moved,
    small bright features that ran together."""
    a, b = plain8.astype(np.float32), done8.astype(np.float32)
    ya, yb = a @ LUMA, b @ LUMA

    # contrast of fine edges: differences between pixels two apart answer most to a quarter of the sampling
    # frequency; taken where the plain frame has its strongest ones, so grain does not count as detail
    num = den = 0.0
    for da, db in ((np.abs(ya[:, 2:] - ya[:, :-2]), np.abs(yb[:, 2:] - yb[:, :-2])), (np.abs(ya[2:, :] - ya[:-2, :]), np.abs(yb[2:, :] - yb[:-2, :]))):
        strong = da > max(8.0, float(np.percentile(da[::4, ::4], 97)))
        num, den = num + float(db[strong].sum()), den + float(da[strong].sum())
    detail = num / den if den > 0 else None
    sa, sb = a[::4, ::4].reshape(-1, 3) / 255.0, b[::4, ::4].reshape(-1, 3) / 255.0

    def hue(c):
        p, q = c[:, 0] - 0.5 * (c[:, 1] + c[:, 2]), 0.8660254 * (c[:, 1] - c[:, 2])
        return np.degrees(np.arctan2(q, p)), np.hypot(p, q)

    ha, ca = hue(sa)
    hb, cb = hue(sb)
    ok = (ca > 0.10) & (cb > 0.05)
    dh = (hb - ha + 180.0) % 360.0 - 180.0
    out = dict(detail_kept=round(detail, 3) if detail is not None else None, hue_shift_deg={})
    deg = ha % 360.0
    for name, lo, hi in (('red', 330, 30), ('yellow', 30, 90), ('green', 90, 150), ('cyan', 150, 210), ('blue', 210, 270), ('magenta', 270, 330)):
        sel = ok & (((deg >= lo) & (deg < hi)) if lo < hi else ((deg >= lo) | (deg < hi)))
        if sel.sum() >= 200:
            out['hue_shift_deg'][name] = round(float(np.median(dh[sel])), 2)
    na, nb = features_count(np.rint(ya).astype(np.uint8)), features_count(np.rint(yb).astype(np.uint8))
    out['small_bright_features'] = dict(plain=na, finished=nb)
    return out


# ---------------------------------------------------------------- one frame
def weave_offset(seed, frame, amount, period):
    """Where the gate holds this frame: a slow wander, the same for a given shot seed and frame number."""
    rng = np.random.default_rng([int(seed) & 0xffffffff, 77])
    ph, per = rng.random((2, 3)) * 2 * np.pi, period * (0.6 + rng.random((2, 3)))
    off = (np.sin(2 * np.pi * frame / per + ph) * np.array([1.0, 0.6, 0.35])).sum(1) / 1.22
    return float(off[0] * amount), float(off[1] * amount)


def finish(lin, look, view, seed=0, frame=0, config=None, budget=None):
    """One frame: scene-linear (h, w, 3) -> finished uint8 (h, w, 3)."""
    if is_neutral(look):
        return to8(display(lin, view, config))
    h, w = lin.shape[:2]
    s = w / float(look['reference_width'])
    budget = budget or detail_budget(look, w)
    rng = np.random.default_rng([int(seed) & 0xffffffff, int(frame) & 0xffffffff])
    a = np.maximum(lin, 0.0).astype(np.float32)
    gain = np.array(look['balance'], np.float32) * np.float32(2.0 ** float(look['exposure']))
    if not np.all(gain == 1.0):
        a = a * gain

    # ---- the lens
    ca, k1, wv = look['chromatic'], float(look['distortion']), look['weave']
    dx, dy = weave_offset(seed, frame, wv['amount'] * s, wv['period']) if wv['amount'] else (0.0, 0.0)
    half_diag = float(np.hypot(w, h)) / 2.0
    kr, kb = 1.0 + ca['red'] * s / half_diag, 1.0 + ca['blue'] * s / half_diag
    if k1 != 0.0:
        a = np.stack([warp(a[:, :, c], k1, k, dx, dy) for c, k in ((0, kr), (1, 1.0), (2, kb))], -1)
    elif dx or dy:
        a = np.stack([scale_shift(a[:, :, c], k, dx, dy) for c, k in ((0, kr), (1, 1.0), (2, kb))], -1)
    elif kr != 1.0 or kb != 1.0:
        a = a.copy()
        if kr != 1.0:
            a[:, :, 0] = scale_shift(a[:, :, 0], kr, 0.0, 0.0)          # green, where the detail is, is never resampled
        if kb != 1.0:
            a[:, :, 2] = scale_shift(a[:, :, 2], kb, 0.0, 0.0)
    sc = look['scatter']
    if sc['amount']:
        src = soft_limit(a, sc['limit'])
        wsum = float(sum(sc['weights']))
        veil = sum((wt / wsum) * gauss(src, r * s) for r, wt in zip(sc['radius'], sc['weights']))
        a = a + np.float32(sc['amount']) * (veil - src)
    r2 = None
    if budget['used_sigma_px'] > 0 or budget['edge_sigma_px'] > 0 or look['vignette']['amount']:
        yy = ((np.arange(h, dtype=np.float32) - (h - 1) / 2.0) / half_diag) ** 2
        xx = ((np.arange(w, dtype=np.float32) - (w - 1) / 2.0) / half_diag) ** 2
        r2 = (yy[:, None] + xx[None, :])[:, :, None]
    if budget['used_sigma_px'] > 0 or budget['edge_sigma_px'] > 0:
        centre = gauss(a, budget['used_sigma_px'])
        if budget['edge_sigma_px'] > budget['used_sigma_px']:
            a = centre + (gauss(a, budget['edge_sigma_px']) - centre) * r2
        else:
            a = centre
    vg = look['vignette']
    if vg['amount']:
        a = a * (1.0 - np.float32(vg['amount']) * np.power(r2, np.float32(vg['power'] / 2.0)))

    # ---- the film
    hl = look['halation']
    if hl['amount']:
        src = soft_limit(np.maximum(a - np.float32(hl['knee']), 0.0) @ LUMA, hl['limit'])
        a = a + np.float32(hl['amount']) * gauss(src, hl['radius'] * s)[:, :, None] * np.array(hl['tint'], np.float32)
    t = look['tone']
    if t['contrast'] != 1 or t['shoulder'] or t['saturation'] != 1:
        def curve(x):
            x = np.maximum(x, 0.0)
            y = np.float32(t['pivot']) * np.power(x / np.float32(t['pivot']), np.float32(t['contrast'])) if t['contrast'] != 1 else x
            if t['shoulder']:
                wp = np.float32(max(t['shoulder'], 1.0))
                y = np.where(y <= 0.5, y, 0.5 + (wp - 0.5) * (1.0 - np.exp(-(y - 0.5) / (wp - 0.5))))
            return y.astype(np.float32)
        lum = a @ LUMA
        keep = float(np.clip(t['hue_keep'], 0.0, 1.0))
        by_lum = a * (curve(lum) / np.maximum(lum, 1e-6))[:, :, None]
        a = by_lum if keep >= 1.0 else keep * by_lum + (1.0 - keep) * curve(a)
        if t['saturation'] != 1:
            lum = (a @ LUMA)[:, :, None]
            a = lum + (a - lum) * np.float32(t['saturation'])
        a = np.maximum(a, 0.0)
    g = look['grain']
    if g['amount'] or g['floor']:
        def field():
            f = noise(rng, (h, w), g['size'] * s)
            if g['clump']:
                c = float(np.clip(g['clump'], 0.0, 1.0))
                f = np.sqrt(1.0 - c * c) * f + c * noise(rng, (h, w), g['clump_size'] * s)
            return f
        shared = field()
        ch = float(np.clip(g['chroma'], 0.0, 1.0))
        if ch > 0:
            grain = np.stack([np.sqrt(1.0 - ch * ch) * shared + ch * field() for _ in range(3)], -1)
        else:
            grain = shared[:, :, None]
        if g['amount']:                                            # multiplies the light; the mean level stays where it was
            a = a * (np.exp2(np.float32(g['amount']) * grain) * np.float32(np.exp(-0.5 * (g['amount'] * np.log(2.0)) ** 2)))
        if g['floor']:
            a = np.maximum(a + np.float32(g['floor']) * grain, 0.0)

    # ---- display
    d = display(a, view, config)
    if t['black'] != 0 or t['white'] != 1:
        d = np.float32(t['black']) + d * np.float32(t['white'] - t['black'])
    return to8(d, rng, float(look['dither']))


# ---------------------------------------------------------------- many frames
def frame_no(path, fallback):
    m = re.findall(r'\d+', Path(path).stem)
    return int(m[-1]) if m else fallback


def keep_heap():
    """Every array of a picture's size is a fresh mapping to the C library, and the kernel fills in its pages one by one
    each time: many processes that finish frames at once then stand in the kernel and not in the picture. Such blocks
    are taken from the heap here, and the heap stays as large as it has grown. It is what MALLOC_MMAP_MAX_=0,
    MALLOC_TRIM_THRESHOLD_ and MALLOC_TOP_PAD_ do, which a process must be started with; no pixel depends on it."""
    try:
        tune = ctypes.CDLL(None).mallopt
        for what, value in ((-4, 0), (-1, 2 ** 31 - 1), (-2, 128 << 20)):      # M_MMAP_MAX, M_TRIM_THRESHOLD, M_TOP_PAD (malloc.h)
            tune(what, value)
    except (AttributeError, OSError):
        pass                                                             # another C library: the same pictures, later


def _asked(job):
    """What a finished picture is made of: its EXR, the look, the shot's view, its place in the shot, the colour
    configuration, and this program."""
    h = hashlib.sha256(Path(job[0]).read_bytes())
    h.update(json.dumps(job[2:], sort_keys=True, default=repr).encode())
    here = Path(__file__).resolve()
    for p in (here, here.parent.parent / 'camlike.py', Path(ocio_config(job[4]) or 'none')):
        h.update(p.read_bytes() if p.is_file() else b'')
    return h.hexdigest()


def _earlier(dst, key, before):
    """The record of this picture when an earlier try that did not end finished it from the same inputs (the picture is
    then put where this pass writes), else None."""
    dst = Path(dst)
    for folder in before:
        try:
            was = json.loads((Path(folder) / ('.%s.done' % dst.stem)).read_text())
            data = (Path(folder) / dst.name).read_bytes()
            if was['key'] != key or was['rec']['sha256'] != hashlib.sha256(data).hexdigest():
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        tmp = dst.with_name('.%s.%d.png' % (dst.stem, os.getpid()))
        tmp.write_bytes(data)
        os.replace(tmp, dst)
        return dict(was['rec'], taken=True)
    return None


def _one(job, before=None):
    """Finish one frame. BEFORE (a list of folders, empty for a first try): the finished picture leaves a record beside
    it (.NNNN.done), and one that lies in such a folder already is taken over instead of being made again."""
    if before is None:
        return _finish(job)
    key = _asked(job)
    rec = _earlier(job[1], key, before) or _finish(job)
    mark = Path(job[1]).with_name('.%s.done' % Path(job[1]).stem)
    tmp = mark.with_name('%s.%d' % (mark.name, os.getpid()))
    tmp.write_text(json.dumps(dict(key=key, rec={k: v for k, v in rec.items() if k != 'taken'})))
    os.replace(tmp, mark)
    return rec


def _finish(job):
    src, dst, look, shot, config, check, seed, number = job[:8]
    cam = job[8] if len(job) > 8 else None                              # a shot filmed by a small camera: (camera, stops, motion) of this frame
    t0 = time.time()
    lin = read_exr(src)
    t1 = time.time()
    if cam:
        import camlike
        out = camlike.finish(lin, cam[0], cam[1], shot.get('view', {}), seed, number, config, cam[2], sys.modules[__name__])
    else:
        out = finish(lin, look, shot.get('view', {}), seed, number, config)
    t2 = time.time()
    tmp = Path(dst).with_name('.%s.%d.png' % (Path(dst).stem, os.getpid()))
    write_png(tmp, out)
    os.replace(tmp, dst)
    y = (out.astype(np.float32) @ LUMA) / 255.0
    rec = dict(frame=number, file=Path(dst).name, size=[int(out.shape[1]), int(out.shape[0])], mean=round(float(y.mean()), 6), std=round(float(y.std()), 6),
               sha256=hashlib.sha256(Path(dst).read_bytes()).hexdigest(), read_s=round(t1 - t0, 3), look_s=round(t2 - t1, 3), write_s=round(time.time() - t2, 3))
    if cam:
        rec['stops'] = round(float(cam[1]), 4)
    if check and (cam or not is_neutral(look)):
        rec['check'] = compare(to8(display(lin, shot.get('view', {}), config)), out)
    rec['seconds'] = round(time.time() - t0, 3)
    return rec


def _all(work, jobs, before, name):
    """Finish the frames of a shot and say how far it is: a pass that is stopped leaves a log that tells."""
    t0, recs = time.time(), []

    def told(got):
        for rec in got:
            recs.append(rec)
            if len(recs) * 10 // len(work) > (len(recs) - 1) * 10 // len(work):
                print('lensfilm %s: %d of %d frames after %.0f s' % (name, len(recs), len(work), time.time() - t0), flush=True)
    if jobs <= 1 or len(work) <= 1:
        told(_one(w, before) for w in work)
    else:
        with multiprocessing.get_context('fork').Pool(min(jobs, len(work))) as pool:
            told(pool.imap(functools.partial(_one, before=before), work, 1))
    return recs


def apply(exr_dir, out_dir, shot, look, jobs=1, config=None, check_every=24, only=None, files=None, report=None, series=None, order=None, ledger=None,
          before=None):
    """Finish every EXR of a folder (or the FILES given) into OUT_DIR as NAME.png. Returns the report, which is also
    written to REPORT (default OUT_DIR/lensfilm.json). SERIES: for a shot filmed by a small camera, every frame of the
    shot that is on disk as (frame number in the shot, path), also those not finished now: its exposure follows them.
    ORDER: that shot's own frame numbers as the farm renders them; LEDGER: (file to read, file to write, sha256 of the
    shot's file): what the camera's meter saw of each frame is kept there, so the exposure is one history however
    often and in whatever pieces the shot is finished (camlike.prepare). A frame whose history has a hole is not
    finished: the report lists it under `held`. BEFORE: see run()."""
    exr_dir, out_dir = Path(exr_dir), Path(out_dir)
    if files is None:
        files = sorted(p for p in ([exr_dir] if exr_dir.is_file() else exr_dir.iterdir()) if p.suffix.lower() == '.exr')
    files = whole = [Path(p) for p in files]
    if only:
        files = [p for i, p in enumerate(files) if only[0] <= frame_no(p, i + 1) <= only[1]]
    if not files:
        raise SystemExit('lensfilm: no EXR frames in %s' % exr_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    keep_heap()
    display_processor(shot.get('view', {}), config)                       # fail early on a view that cannot be made
    seed = int(shot['seed']) if shot.get('seed') is not None else zlib.crc32(str(shot.get('shot', '')).encode())
    work = [(str(p), str(out_dir / (p.stem + '.png')), look, shot, config, bool(check_every) and i % max(1, check_every) == 0, seed, frame_no(p, i + 1))
            for i, p in enumerate(files)]
    t0 = time.time()
    cam, follow = camera_of(look, shot), None
    if cam:                                                              # meter the shot, then each frame gets the exposure of its history
        import camlike
        series = [(int(f), str(p)) for f, p in (series or [(frame_no(p, i + 1), p) for i, p in enumerate(whole)])]
        at = {p: f for f, p in series}
        shown = float((shot.get('view') or {}).get('exposure') or 0.0)
        read, write, version = ledger or (None, None, None)
        key = camlike.ledger_key(cam, shown, version)
        book, why = camlike.ledger_read(read, key)
        follow = camlike.prepare(cam, series, shown, jobs, 1 if min(at.values()) <= 1 else min(at.values()), order, book)
        if write:
            camlike.ledger_write(write, key, follow['book'])
        follow['summary']['ledger'] = why or 'read'
        work = [w + ((cam, follow['stops'][at[w[0]]], follow['motion'][at[w[0]]]),) for w in work if at[w[0]] in follow['stops']]
    recs = _all(work, jobs, before, shot.get('shot') or '')
    width = recs[0]['size'][0] if recs else 0
    rep = dict(tool='c2v lens and film after the farm', neutral=is_neutral(look), look=look, look_id=look_id(look), shot=shot.get('shot'), seed=seed,
               view=dict(VIEW, **{k: v for k, v in shot.get('view', {}).items() if k in VIEW}), frames=recs, wall_s=round(time.time() - t0, 2),
               seconds_per_frame=round(float(np.mean([r['seconds'] for r in recs])), 3) if recs else 0.0)
    if cam:
        rep.update(neutral=False, camera=dict(follow['summary'], exposure=cam['exposure'], process=cam['process']),
                   held=sorted(at[str(p)] for p in files if at[str(p)] in follow['held']))
        # the camera takes the place of the whole look, its balance and exposure included: say so where a look was asked for
        rep['advice'] = [] if is_neutral(look) else ['The camera replaces the film look, including its balance and exposure.']
    elif not rep['neutral'] and recs:
        rep['detail'] = detail_budget(look, width)
        checks = [r['check'] for r in recs if 'check' in r]
        advice = []
        if rep['detail']['reduced']:
            advice.append('softness was reduced from sigma %.2f to %.2f px to keep %.0f %% contrast in fine detail (detail_floor)' % (
                rep['detail']['asked_sigma_px'], rep['detail']['used_sigma_px'], 100 * rep['detail']['floor']))
        if rep['detail']['unreachable']:
            advice.append('scatter and resampling alone leave %.0f %% contrast in fine detail, under the floor' % (100 * rep['detail']['contrast_at_quarter']))
        kept = [c['detail_kept'] for c in checks if c.get('detail_kept') is not None]
        if kept and min(kept) < 0.9 * rep['detail']['floor']:
            advice.append('fine edges keep %.0f %% of their contrast in the softest checked frame: look at a 100 %% crop' % (100 * min(kept)))
        blue = [c['hue_shift_deg']['blue'] for c in checks if 'blue' in c.get('hue_shift_deg', {})]
        if blue and max(abs(v) for v in blue) > 4.0:
            advice.append('blues move by up to %.1f degrees of hue: tone.hue_keep 1 keeps them; balance and halation tint also colour them' % max(abs(v) for v in blue))
        lost = [(c['small_bright_features']['plain'], c['small_bright_features']['finished']) for c in checks
                if c['small_bright_features']['plain'] and c['small_bright_features']['finished'] is not None]
        if lost and any(b < 0.8 * a for a, b in lost if a >= 5):
            a, b = min(lost, key=lambda p: p[1] / float(p[0]))
            advice.append('small bright features run together (%d become %d in one checked frame): lower scatter/halation amount or limit' % (a, b))
        rep['advice'] = advice
    Path(report or out_dir / 'lensfilm.json').write_text(json.dumps(rep, indent=1) + '\n')
    return rep


def run(run_dir, look, jobs=1, config=None, check_every=24, plan=None, exr=None, receipts=None, out=None, reports=None, only=None, before=None):
    """The farm layout. Every frame the farm published (its receipt NNNN.json in RECEIPTS, default RUN/farm/out,
    names its shot) is finished from EXR/NNNN.exr with EXR/<shot>.json (default RUN/farm/exr) into OUT/NNNN.png;
    OUT/NNNN.json is the farm's receipt with the measures of the finished picture and the look's id, so OUT is read
    like the farm's own folder. Without receipts the frames are those of the plan. ONLY (a list of file names without
    their ending, as ["1001", "1002"]) keeps the pass to those frames, whatever the farm publishes while it runs: the
    extra frames of a shot (frames before its first and after its last one, under the shot's own numbers) come when
    they come, and are frames like any other here. OUT defaults to RUN/farm/out,
    which replaces the farm's pictures in place: lookfarm.py writes elsewhere and keeps them. REPORTS (default the
    EXR folder) gets <shot>.lensfilm.json and lensfilm_run.json, the summary of the whole pass. BEFORE (the OUT folders
    of earlier tries of this pass, an empty list for a first one): a picture one of them holds, made from the same EXR
    with the same settings by the same program, is taken over, and this pass leaves what a later try needs for that."""
    run_dir = Path(run_dir)
    exr, rdir = Path(exr or run_dir / 'farm' / 'exr'), Path(receipts or run_dir / 'farm' / 'out')
    out, reports = Path(out or run_dir / 'farm' / 'out'), Path(reports or exr)
    plan = json.loads(Path(plan or run_dir / 'farm' / 'plan.json').read_text())
    out.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    order, by, sha = [g['sid'] for g in plan['groups']], {}, {g['sid']: g.get('sha256') for g in plan['groups']}
    lines = {g['sid']: list(g.get('pick') or range(1, int(g['frames']) + 1)) for g in plan['groups']}      # each shot's own frames, in order
    for q in sorted(rdir.glob('*.json')) if rdir.is_dir() else ():
        try:
            r = json.loads(q.read_text())
        except ValueError:
            continue
        if not q.name.startswith('.') and isinstance(r, dict) and 'shot' in r and 'frame' in r:
            by.setdefault(r['shot'], []).append((q.stem, r))
    if not by:                                           # no receipts: the frames the plan names
        for gi, g in enumerate(plan['groups']):
            by[g['sid']] = [('%04d' % ((gi + 1) * 1000 + f), dict(frame=(gi + 1) * 1000 + f, shot=g['sid'], f=f, blend_sha256=g.get('sha256')))
                            for f in (g.get('pick') or range(1, int(g['frames']) + 1))]
    whole = by
    if only is not None:
        # A camera manifest freezes the initial pass. A list alone is a later pass or
        # an explicit subset, for which the full published history is still needed.
        frozen = isinstance(only, dict)
        selected = set(only['stems'] if frozen else only)
        by = {sid: [(st, r) for st, r in v if st in selected] for sid, v in by.items()}
        if frozen:
            whole = by
    t0, done = time.time(), []
    for sid in order + sorted(set(by) - set(order)):
        frames = sorted(by.get(sid) or [], key=lambda x: x[1]['frame'])
        have = [(st, r) for st, r in frames if (exr / (st + '.exr')).is_file()]
        missing = [r['frame'] for st, r in frames if not (exr / (st + '.exr')).is_file()]
        if not have:
            done.append(dict(shot=sid, frames=[], neutral=is_neutral(look), look_id=look_id(look), seconds_per_frame=0.0, missing=missing))
            continue
        shot = json.loads((exr / ('%s.json' % sid)).read_text())
        shot.setdefault('shot', sid)
        rep = apply(exr, out, shot, look, jobs, config, check_every, files=[exr / (st + '.exr') for st, _ in have], report=reports / ('%s.lensfilm.json' % sid),
                    series=[(r.get('f', r['frame']), exr / (st + '.exr')) for st, r in whole.get(sid) or [] if (exr / (st + '.exr')).is_file()],
                    order=lines.get(sid), ledger=(exr / ('%s.meter.npz' % sid), reports / ('%s.meter.npz' % sid), sha.get(sid)), before=before)
        got = {Path(r['file']).stem: r for r in rep['frames']}
        for st, old in have:
            r = got.get(st)
            if r is None:                                # held back (a small camera's frame whose exposure history has a hole)
                missing.append(old['frame'])
                continue
            rec = dict(old, mean=r['mean'], std=r['std'], size=r['size'], sha256=r['sha256'], look_id=rep['look_id'])
            rec.setdefault('blend_sha256', sha.get(sid))
            tmp = out / ('.%s.%d.json' % (st, os.getpid()))
            tmp.write_text(json.dumps(rec))
            os.replace(tmp, out / (st + '.json'))
        rep['missing'] = missing
        (reports / ('%s.lensfilm.json' % sid)).write_text(json.dumps(rep, indent=1) + '\n')
        done.append(rep)
    n = sum(len(r['frames']) for r in done)
    summary = dict(tool='c2v lens and film after the farm', neutral=is_neutral(look) and all(r['neutral'] for r in done), look_id=look_id(look), look=look,
                   jobs=jobs, frames=n,
                   missing=sum(len(r['missing']) for r in done), wall_s=round(time.time() - t0, 2),
                   cpu_s_per_frame=round(sum(f['seconds'] for r in done for f in r['frames']) / max(n, 1), 3),
                   bytes=sum((out / f['file']).stat().st_size for r in done for f in r['frames']),
                   shots=[dict(shot=r['shot'], frames=len(r['frames']), first=min([f['frame'] for f in r['frames']] or [None]),
                               last=max([f['frame'] for f in r['frames']] or [None]), seed=r.get('seed'), seconds_per_frame=r['seconds_per_frame'],
                               missing=r['missing'], advice=r.get('advice', []), **(dict(held=r['held']) if r.get('held') else {})) for r in done])
    taken = sum(1 for r in done for f in r['frames'] if f.get('taken'))
    if taken:
        summary['taken'] = taken                         # pictures an earlier try of this pass had finished
    for entry, rep in zip(summary['shots'], done):       # which shots a camera finished, in the summary the scheduler reads
        if rep.get('camera'):
            entry['camera'] = rep['camera']['kind']
    (reports / 'lensfilm_run.json').write_text(json.dumps(summary, indent=1) + '\n')
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('apply')
    a.add_argument('exr')
    a.add_argument('out')
    a.add_argument('--shot', required=True, help='the JSON the farm wrote for this shot: {"shot", "view": {...}, "seed"}')
    r = sub.add_parser('run')
    r.add_argument('run')
    for name in ('plan', 'exr', 'receipts', 'out', 'reports'):
        r.add_argument('--' + name, help='run: this part of the farm layout by path (see run())')
    r.add_argument('--frames', help='run: a JSON file with the list of the frames to finish (file names without ending); default: every receipt')
    r.add_argument('--before', nargs='*', help='run: OUT folders of earlier tries of this pass; whole pictures in them are taken over (see run())')
    for p in (a, r):
        p.add_argument('--look', default='none', help='a JSON file or text with the look of this film; "none" (the default) applies the display transform only')
        p.add_argument('--jobs', type=int, default=1, help='frames at once; never more than the cores this process may use; 0 = all of them')
        p.add_argument('--ocio', help='config.ocio of the Blender that rendered the frames')
        p.add_argument('--check-every', type=int, default=24)
    a.add_argument('--only', help='frame numbers A-B')
    sub.add_parser('params')
    args = ap.parse_args(argv)
    if args.cmd == 'params':
        print(json.dumps({k: dict(neutral=v[0], meaning=v[1]) for k, v in PARAMS.items()}, indent=1))
        return 0
    look = load_look(args.look)
    try:
        cores = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cores = os.cpu_count() or 1
    args.jobs = max(1, min(args.jobs if args.jobs > 0 else cores, cores))
    if args.cmd == 'apply':
        only = [int(v) for v in args.only.split('-')] if args.only else None
        rep = apply(args.exr, args.out, json.loads(Path(args.shot).read_text()), look, args.jobs, args.ocio, args.check_every, only)
        reps = [rep]
    else:
        reps = run(args.run, look, args.jobs, args.ocio, args.check_every, args.plan, args.exr, args.receipts, args.out, args.reports,
                   json.loads(Path(args.frames).read_text()) if args.frames else None, args.before)
    for rep in reps:
        print('lensfilm %s: %d frames, %s, %.2f s a frame%s' % (rep.get('shot') or '', len(rep['frames']), 'display transform only' if rep['neutral'] else 'look ' + rep['look_id'],
                                                                rep['seconds_per_frame'], ''.join('\n  advice: ' + x for x in rep.get('advice', []))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
