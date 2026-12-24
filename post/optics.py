"""Camera response, optical filtering and the Blender display transform."""

import json
import math
import os
from pathlib import Path
import sys

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
VIEW = {'display': 'sRGB', 'view_transform': 'Standard', 'look': 'None', 'exposure': 0.0, 'gamma': 1.0}


def _oiio():
    try:
        import OpenImageIO as oiio
    except ImportError:
        raise SystemExit('Use the Python interpreter included with Blender 4.5 for OpenImageIO')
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


_PROC = {}


def ocio_config(explicit=None):
    """Blender's colour configuration: the one named, $OCIO, or the one beside this Python."""
    cands = [explicit, os.environ.get('OCIO')]
    exe = Path(sys.executable).resolve()
    for up in exe.parents:
        cands.append(up / 'datafiles' / 'colormanagement' / 'config.ocio')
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
        raise SystemExit('the shot uses view curves or view white balance; this tool does not reproduce them')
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
                    raise SystemExit('the colour configuration has no look named %r' % look)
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
        raise SystemExit('view %s / look %s needs PyOpenColorIO and Blender\'s config.ocio (set the OCIO environment variable)' % (v['view_transform'], v['look']))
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


def _dirt(shape, seed):
    """Marks on a lens: a few dozen soft specks and two smears, the same for every frame of a shot."""
    h, w = shape
    rng = np.random.default_rng([int(seed) & 0xffffffff, 0xd127])
    k = max(1, w // 480)
    hs, ws = h // k + 1, w // k + 1
    m = np.zeros((hs, ws), np.float32)
    yy, xx = np.mgrid[0:hs, 0:ws].astype(np.float32)
    for _ in range(40):
        cx, cy, r = rng.random() * ws, rng.random() * hs, (0.004 + 0.02 * rng.random() ** 2) * ws
        m += np.float32(0.3 + 0.7 * rng.random()) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))
    for _ in range(2):
        cx, cy, a = rng.random() * ws, rng.random() * hs, rng.random() * np.pi
        u, v = (xx - cx) * np.cos(a) + (yy - cy) * np.sin(a), -(xx - cx) * np.sin(a) + (yy - cy) * np.cos(a)
        m += 0.5 * np.exp(-(u / (0.2 * ws)) ** 2 - (v / (0.012 * ws)) ** 2)
    m = np.clip(m, 0.0, 1.0)
    return np.ascontiguousarray(np.kron(m, np.ones((k, k), np.float32))[:h, :w])


def finish(lin, cam, stops=0.0, view=None, seed=0, frame=0, config=None, motion=0.0, lf=None):
    """One frame after rendering: scene-linear (h, w, 3) -> the camera's picture, uint8 (h, w, 3).
    Order: the lens (glare, softness, fringes, fall-off) -> the sensor (noise at its own level, then the exposure
    of this frame as gain, so that gain lifts the noise with the picture) -> contrast, the roll-off to white ->
    saturation -> the shot's display transform -> the sharpening halo, softness of a picture that moves -> 8 bit.
    (Between contrast and the roll-off the shadows are raised, where the kind's processing does that.)"""
    lf = lf or sys.modules[__name__]
    view = view or {}
    p = cam['process']
    h, w = lin.shape[:2]
    s = w / 3840.0
    half_diag = float(np.hypot(w, h)) / 2.0
    rng = np.random.default_rng([int(seed) & 0xffffffff, int(frame) & 0xffffffff, 0xca3])
    a = np.maximum(lin, 0.0).astype(np.float32)

    # ---- the lens: everything here is linear in the light, so it does not matter that the gain comes after it
    if p['veil'] or p['bloom'] or p['dirt']:
        src = lf.soft_limit(a, 64.0)
        add = np.zeros_like(a)
        if p['bloom']:
            add += np.float32(p['bloom']) * (0.6 * lf.gauss(src, 9.0 * s) + 0.4 * lf.gauss(src, 36.0 * s) - src)
        wide = lf.gauss(src, 300.0 * s) if (p['veil'] or p['dirt']) else None
        if p['veil']:
            add += np.float32(p['veil']) * (wide - src)
        if p['dirt']:
            add += np.float32(p['dirt']) * _dirt((h, w), seed)[:, :, None] * (0.5 * wide + 0.5 * lf.gauss(src, 80.0 * s))
        a = a + add
    yy = ((np.arange(h, dtype=np.float32) - (h - 1) / 2.0) / half_diag) ** 2
    xx = ((np.arange(w, dtype=np.float32) - (w - 1) / 2.0) / half_diag) ** 2
    r2 = (yy[:, None] + xx[None, :])[:, :, None]
    if p['soft'] or p['corner']:
        centre = lf.gauss(a, p['soft'] * s) if p['soft'] else a
        a = centre + (lf.gauss(a, math.hypot(p['soft'], p['corner']) * s) - centre) * r2 if p['corner'] else centre
    if p['fringe']:
        a = a.copy()
        a[:, :, 0] = lf.scale_shift(a[:, :, 0], 1.0 + p['fringe'] * s / half_diag, 0.0, 0.0)
        a[:, :, 2] = lf.scale_shift(a[:, :, 2], 1.0 - p['fringe'] * s / half_diag, 0.0, 0.0)
    if p['vignette']:
        a = a * (1.0 - np.float32(p['vignette']) * r2)

    # ---- the sensor
    if p['noise'] or p['floor']:
        g = float(cam.get('gain', 1.0))
        sig = np.sqrt(np.float32(p['noise'] ** 2 * 0.18 * g) * (a @ LUMA) + np.float32((p['floor'] * g) ** 2))
        shared = lf.noise(rng, (h, w), p['grain_px'] * s)
        ch = float(np.clip(p['chroma'], 0.0, 1.0))
        if ch > 0:
            grain = np.stack([np.sqrt(1.0 - ch * ch) * shared + ch * lf.noise(rng, (h, w), p['grain_px'] * s) for _ in range(3)], -1)
        else:
            grain = shared[:, :, None]
        a = a + sig[:, :, None] * grain
    a = a * np.float32(2.0 ** float(stops))
    a = np.maximum(a, 0.0)                                  # noise under black is cut off, as a sensor's black level does: shadows lift a little
    if p['contrast'] != 1:
        lum = a @ LUMA
        a = a * (np.float32(0.18) * np.power(np.maximum(lum, 1e-6) / np.float32(0.18), np.float32(p['contrast'])) / np.maximum(lum, 1e-6))[:, :, None]
    if p.get('lift'):                                       # the processing raises the shadows, and the noise in them; mid-grey and above stay
        lum = a @ LUMA
        a = a * np.exp2(np.float32(p['lift']) * np.square(np.clip(1.0 - lum / np.float32(0.18), 0.0, 1.0)))[:, :, None]
    standard = (view.get('view_transform') or 'Standard') == 'Standard'
    if p['shoulder'] and standard:                          # another view transform has a shoulder of its own
        k = np.float32(p['shoulder'])
        lum = (a @ LUMA)[:, :, None]
        near = np.clip((lum - k) / np.float32(1.6 - p['shoulder']), 0.0, 1.0)
        a = lum + (a - lum) * (1.0 - 0.6 * near * near * (3.0 - 2.0 * near))        # a channel that clips alone would turn the sky cyan
        a = np.minimum(a, k + (1.0 - k) * np.tanh((a - k) / (1.0 - k)))
    if p['saturation'] != 1:
        lum = (a @ LUMA)[:, :, None]
        a = np.maximum(lum + (a - lum) * np.float32(p['saturation']), 0.0)

    # ---- the picture the camera writes
    d = lf.display(a, view, config)
    if p['sharpen']:
        y = d @ LUMA
        d = np.clip(d + np.float32(p['sharpen']) * (y - lf.gauss(y, max(1.3 * s, 0.6)))[:, :, None], 0.0, 1.0)
    if p['compress'] and motion > 0:
        d = lf.gauss(d, p['compress'] * float(motion) * 2.0 * s)
    return lf.to8(d, rng, 0.5)
