# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Things with real type, controls, and read-outs that follow data. Blender 4.5; numpy at import, `bpy` only
inside the functions that make something in a scene. Read `CARD_panels.md` beside this file first.

    import sys; sys.path.insert(0, "/home/c2v/kit"); from fitout import panels

Type (every maker returns one object; sizes in millimetres, places in metres):
    panels.label('FEED PUMP 2', cap_mm=2.5)                      a silk-screened legend (a decal of ink)
    panels.label('VALVE 3', kind='embossed')                     embossed plastic tape; kind='strip': a printed label strip
    panels.engrave('MAIN ISOL', cap_mm=3)                        an engraved legend, filled with paint
    panels.placard(['MOTOR UNIT', ...], stamped={'SER': '004417'})   a riveted metal plate with stamped numbers
    panels.sticker(['ISOLATE BEFORE', 'OPENING'], header='CAUTION', symbol='voltage', code='bar')
    panels.stencil('BAY 4', cap_mm=45)                           sprayed through a stencil: bridges, soft edges, overspray
    panels.handwriting('PUMP 2 U/S', tape_mm=(70, 19))           marker on a strip of tape, a stroke running off its edge
    panels.legends(['pump', 'pressure', 'valve'], 12, seed=3)    plausible legends for a trade: nothing reads LOREM
    panels.ppmm(cap_mm, seen_m)                                  the rule for the resolution of every picture made here

Controls (each a root empty with real parts under it; `state` can be keyed with panels.set_state):
    panels.toggle(...)  .rocker  .push  .guarded  .rotary  .breaker  .key  .lamp  .knob  .slider  .socket
    panels.panel(layout)                                         a plate with cut-outs, controls, legends, screws, wiring behind

Read-outs that follow data (keys in the file; the farm needs no Python):
    d = panels.display('seg7', (values, rate), fmt='{:5.1f}', digits=5)       also 'matrix', 'lcd', 'bar', 'screen',
    panels.read_back(d, frame)                                                'gauge', 'counter', 'clock'
    panels.drive(lamp_or_control, (values, rate), ...)           a lamp or a control that follows a channel

What a display shows at frame f is the channel at the scene's clock (kit/channels.py): t = (frames_before + f - 1) / fps.
Everything made here is ordinary objects, materials, packed pictures and keyframes: it survives saving, and a
file that was saved needs no Python and no file outside itself.
"""
import hashlib
import importlib.util
import json
import math
import os
import sys

import numpy as np

_warn = sys.modules['compose_warn'].printer('panels') if 'compose_warn' in sys.modules else print
HERE = os.path.dirname(os.path.abspath(__file__))
PARTS_PY = os.path.join(HERE, 'parts.py')       # the fasteners of `parts`, where that package is in the kit
ASSETS = os.environ.get('C2V_ASSETS') or '/home/c2v/assets'
# The faces of the library (SIL Open Font License). A face may also be given as the path of any .ttf / .otf file.
FACES = {'sans': 'fonts/Inter/Inter-Medium.ttf', 'sans-regular': 'fonts/Inter/Inter-Regular.ttf',
         'sans-semibold': 'fonts/Inter/Inter-SemiBold.ttf', 'sans-bold': 'fonts/Inter/Inter-Bold.ttf',
         'mono': 'fonts/JetBrainsMono/JetBrainsMono-Medium.ttf', 'mono-regular': 'fonts/JetBrainsMono/JetBrainsMono-Regular.ttf',
         'mono-bold': 'fonts/JetBrainsMono/JetBrainsMono-Bold.ttf'}
# The camera the resolution rule assumes where the caller says nothing: the frame the farm renders, a moderate wide lens.
CAMERA = dict(frame_px=3840, lens_mm=35.0, sensor_mm=36.0)
MIN_CAP_PX = 24          # a capital letter is never fewer texels high than this, however far away the label is
MAX_SIDE = 8192          # the longest side of a picture made here, in texels
# What the scene's value 1.0 stands for, in cd/m2: the luminance of a white card in the light the shot is exposed
# for. 300 is a dim interior exposed for itself (a window in it then burns out, as in a photograph); about 5000
# for a scene exposed for an overcast day, 50 for a lamp-lit room at night. Displays and lamps are given in cd/m2
# (`nits`) and come out as nits / PAPER_NITS.
PAPER_NITS = 300.0

_faces = {}
# The library's fonts as this kit was made with them (sha256 of the files under ASSETS). A file that differs would
# set other letters under the same name, and a rebuild would no longer be the same film: it is refused.
FONT_SHA256 = {'fonts/Inter/Inter-Medium.ttf': '97ad806f526e41546d46365bb3a393145f75b7b1568913db74549ad8b8dba872',
               'fonts/Inter/Inter-Regular.ttf': '40d692fce188e4471e2b3cba937be967878f631ad3ebbbdcd587687c7ebe0c82',
               'fonts/Inter/Inter-SemiBold.ttf': '78a843fade9d4612a5567302fb595b56976eb5fcebf4fea5a5912d638bafcde3',
               'fonts/Inter/Inter-Bold.ttf': '288316099b1e0a47a4716d159098005eef7c0066921f34e3200393dbdb01947f',
               'fonts/JetBrainsMono/JetBrainsMono-Medium.ttf': '31c92d01a8a08528b718a43addf0ad3df0af2ca4b7b3290a452f70f358e14d3d',
               'fonts/JetBrainsMono/JetBrainsMono-Regular.ttf': 'a0bf60ef0f83c5ed4d7a75d45838548b1f6873372dfac88f71804491898d138f',
               'fonts/JetBrainsMono/JetBrainsMono-Bold.ttf': '5590990c82e097397517f275f430af4546e1c45cff408bde4255dad142479dcb'}


# ====================================================================== pictures made with numpy
def ppmm(cap_mm, seen_m=0.3, camera=None):
    """The rule: texels per millimetre of a label whose capitals are cap_mm high and which a camera comes as near
    as seen_m metres to. Two texels for every pixel of the frame at that distance (lens and frame: CAMERA, or the
    dict given), and never fewer than MIN_CAP_PX texels in the height of a capital."""
    c = dict(CAMERA, **(camera or {}))
    frame = 2.0 * c['frame_px'] * c['lens_mm'] / (c['sensor_mm'] * max(1e-3, float(seen_m)) * 1000.0)
    return max(frame, MIN_CAP_PX / float(cap_mm))


def _size_px(w_mm, h_mm, pp):
    """The size of a sheet in texels; pp is lowered where a side would pass MAX_SIDE."""
    pp = min(pp, MAX_SIDE / max(w_mm, h_mm))
    return max(4, int(math.ceil(w_mm * pp))), max(4, int(math.ceil(h_mm * pp))), pp


def _fill(edges, w, h, ss=4):
    """Coverage 0..1, shape (h, w), of the region bounded by line pieces (n, 4: x0 y0 x1 y1 in texels, y up from
    row 0). Even-odd rule, ss x ss samples per texel. The pieces need no order and no direction."""
    out = np.zeros((h, w), np.float32)
    if len(edges) == 0 or w <= 0 or h <= 0:
        return out
    e = np.array(edges, np.float64) * ss
    swap = e[:, 1] > e[:, 3]
    e[swap] = e[swap][:, [2, 3, 0, 1]]               # every piece runs upwards: two equal pieces then cross a row at the same place
    x0, y0, x1, y1 = e[:, 0], e[:, 1], e[:, 2], e[:, 3]
    W, H = w * ss, h * ss
    r0 = np.clip(np.ceil(y0 - 0.5), 0, H).astype(np.int64)
    r1 = np.clip(np.ceil(y1 - 0.5), 0, H).astype(np.int64)
    cnt = r1 - r0
    tot = int(cnt.sum())
    if tot == 0:
        return out
    idx = np.repeat(np.arange(len(cnt)), cnt)
    rows = np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt) + r0[idx]
    t = (rows + 0.5 - y0[idx]) / (y1[idx] - y0[idx])
    cols = np.clip(np.ceil(x0[idx] + t * (x1[idx] - x0[idx]) - 0.5), 0, W).astype(np.int64)
    # Each scan line is independent. The full sample grid of an 8192 square sheet
    # takes over 8 GiB per int64 temporary, even for a simple rectangle.
    batch = max(1, (1 << 20) // ((W + 1) * ss))
    for y in range(0, h, batch):
        n = min(batch, h - y)
        use = (rows >= y * ss) & (rows < (y + n) * ss)
        flat = (rows[use] - y * ss) * (W + 1) + cols[use]
        acc = np.bincount(flat, minlength=n * ss * (W + 1)).reshape(n * ss, W + 1)[:, :W]
        np.cumsum(acc, axis=1, out=acc)
        acc &= 1
        inside = acc.astype(np.float32)
        out[y:y + n] = inside.reshape(n, ss, w, ss).mean(axis=(1, 3))
    return out


def _put(dst, src, x, y, mode='max'):
    """Lay src (its row 0 at row y, column 0 at column x of dst) onto dst, cut at dst's edges."""
    H, W = dst.shape[:2]
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    part = src[y0 - y:y1 - y, x0 - x:x1 - x]
    view = dst[y0:y1, x0:x1]
    if mode == 'max':
        np.maximum(view, part, out=view)
    elif mode == 'add':
        view += part
    else:
        view[...] = part


def _draw(dst, edges, ss=4, mode='max', gain=1.0):
    """Fill a region given by its line pieces into dst."""
    e = np.asarray(edges, np.float64)
    if len(e) == 0:
        return
    x0 = int(math.floor(min(e[:, 0].min(), e[:, 2].min()))) - 1
    y0 = int(math.floor(min(e[:, 1].min(), e[:, 3].min()))) - 1
    x1 = int(math.ceil(max(e[:, 0].max(), e[:, 2].max()))) + 1
    y1 = int(math.ceil(max(e[:, 1].max(), e[:, 3].max()))) + 1
    x0, y0, x1, y1 = max(x0, -2), max(y0, -2), min(x1, dst.shape[1] + 2), min(y1, dst.shape[0] + 2)
    if x1 <= x0 or y1 <= y0:
        return
    _put(dst, _fill(e - [x0, y0, x0, y0], x1 - x0, y1 - y0, ss) * gain, x0, y0, mode)


def _loop(pts):
    """The line pieces of a closed outline through the points (n, 2)."""
    p = np.asarray(pts, np.float64)
    return np.hstack([p, np.roll(p, -1, axis=0)])


def _circle(cx, cy, r, n=None, a0=0.0, a1=360.0):
    n = n or max(16, int(r * 1.5))
    a = np.radians(np.linspace(a0, a1, n, endpoint=(a1 - a0) % 360 != 0))
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], axis=1)


def _rrect(x0, y0, x1, y1, r, n=7):
    """A rectangle with round corners, as points."""
    r = max(0.0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))        # r = 0 gives the same number of points, so outlines pair up
    out = []
    for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        t = np.radians(a + np.linspace(0, 90, n))
        out.append(np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], axis=1))
    return np.vstack(out)


def _stroke(dst, pts, rad, soft=1.0, gain=1.0):
    """A line of round cross-section through the points (n, 2), radius rad (a number, or one per point), laid
    onto dst with `max`. The edge is a ramp `soft` texels wide."""
    p = np.asarray(pts, np.float64).reshape(-1, 2)
    if len(p) == 1:
        p = np.vstack([p, p])
    r = np.broadcast_to(np.asarray(rad, np.float64), (len(p),))
    H, W = dst.shape
    for i in range(len(p) - 1):
        ax, ay, bx, by = p[i, 0], p[i, 1], p[i + 1, 0], p[i + 1, 1]
        m = max(r[i], r[i + 1]) + soft + 1
        x0, x1 = max(0, int(min(ax, bx) - m)), min(W, int(max(ax, bx) + m) + 2)
        y0, y1 = max(0, int(min(ay, by) - m)), min(H, int(max(ay, by) + m) + 2)
        if x0 >= x1 or y0 >= y1:
            continue
        X = np.arange(x0, x1) + 0.5
        Y = (np.arange(y0, y1) + 0.5)[:, None]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1) if L2 > 1e-12 else np.zeros((y1 - y0, x1 - x0))
        d = np.hypot(X - (ax + t * dx), Y - (ay + t * dy))
        c = np.clip((r[i] + (r[i + 1] - r[i]) * t - d) / soft + 0.5, 0, 1) * gain
        view = dst[y0:y1, x0:x1]
        np.maximum(view, c.astype(np.float32), out=view)


def _resize(a, h, w):
    """a at another size, straight lines between its values."""
    H, W = a.shape
    ys = np.clip((np.arange(h) + 0.5) * H / h - 0.5, 0, H - 1)
    xs = np.clip((np.arange(w) + 0.5) * W / w - 0.5, 0, W - 1)
    ya, xa = np.minimum(ys.astype(np.int64), max(0, H - 2)), np.minimum(xs.astype(np.int64), max(0, W - 2))
    yb, xb = np.minimum(ya + 1, H - 1), np.minimum(xa + 1, W - 1)
    fy, fx = (ys - ya)[:, None], (xs - xa)[None, :]
    rows = a[ya] * (1 - fy) + a[yb] * fy
    return (rows[:, xa] * (1 - fx) + rows[:, xb] * fx).astype(np.float32)


def _blur(a, sigma):
    """Gaussian blur of a 2D array, edges repeated. A wide blur is done on a smaller copy."""
    if sigma <= 0.05:
        return a
    if sigma > 10:
        k = int(sigma / 5)
        small = _resize(a, max(2, a.shape[0] // k), max(2, a.shape[1] // k))
        return _resize(_blur(small, sigma / k), a.shape[0], a.shape[1])
    r = max(1, int(3 * sigma + 0.5))
    kern = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    kern /= kern.sum()
    for axis in (0, 1):
        p = np.pad(a, [(r, r) if i == axis else (0, 0) for i in (0, 1)], mode='edge')
        acc = np.zeros(a.shape, np.float32)
        n = a.shape[axis]
        for i, kv in enumerate(kern):
            acc += np.float32(kv) * (p[i:i + n] if axis == 0 else p[:, i:i + n])
        a = acc
    return a


def _noise(h, w, cell, rng, octaves=1, stretch=1.0):
    """Smooth noise 0..1 of shape (h, w): random values `cell` texels apart (stretch > 1: longer along x), with
    finer octaves of half the size and half the weight."""
    out, amp, total = np.zeros((h, w), np.float32), 1.0, 0.0
    for _ in range(max(1, int(octaves))):
        gh, gw = max(2, int(h / max(1.0, cell)) + 2), max(2, int(w / max(1.0, cell * stretch)) + 2)
        out += amp * _resize(rng.random((gh, gw)).astype(np.float32), h, w)
        total += amp
        amp, cell = amp * 0.5, cell * 0.5
    return out / total


def _round(cov, r):
    """Round the corners of a shape by r texels (what a cutter, a spreading ink or a punch does), keeping a sharp edge."""
    if r <= 0.3:
        return cov
    return np.clip((_blur(cov, r) - 0.5) * (r * 2.5) + 0.5, 0, 1).astype(np.float32)


def _grow(cov, r):
    """The shape grown by about r texels (r < 0: shrunk), with a soft edge."""
    if abs(r) <= 0.2:
        return cov
    s = abs(r)
    b = _blur(cov, s)
    level = 0.5 - 0.42 * np.sign(r)                  # the blurred edge crosses 0.08 about one sigma outside the shape
    return np.clip((b - level) * (s * 1.5) + 0.5, 0, 1).astype(np.float32)


def _srgb(c):
    """A colour (linear values 0..1) as the numbers an 8-bit colour picture stores."""
    c = np.clip(np.asarray(c, np.float32), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055).astype(np.float32)


# ====================================================================== type
def _fontlib():
    """kit/graphic/fonts.py (what characters a font file has, how wide a line is), loaded under a name of its own."""
    if 'lib' not in _faces:
        p = os.path.join(os.path.dirname(HERE), 'graphic', 'fonts.py')
        spec = importlib.util.spec_from_file_location('pn_fontlib', p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _faces['lib'] = mod
    return _faces['lib']


class _Face:
    """One font file: its measures, and the outlines of the characters asked for so far (in em, baseline at 0)."""
    BAND = 3.0                                       # the characters are set one per line, this far apart, and cut apart again

    def __init__(self, path):
        self.path = path
        self.m = _fontlib().Font(path)
        self.cap_em = self.m.cap / float(self.m.units)
        self.out = {}

    def adv(self, ch):
        return self.m.width(ch, 1.0)

    def need(self, chars):
        new = [c for c in sorted(set(chars)) if c not in self.out and not c.isspace()]
        if not new:
            return
        miss = self.m.missing(''.join(new))
        if miss:
            raise ValueError('panels: the font %s has no %s: it would be set as empty boxes; give another face or other words' % (
                os.path.basename(self.path), ' '.join('%s (U+%04X)' % (c, ord(c)) for c in miss[:8])))
        import bpy
        had = {f.as_pointer() for f in bpy.data.fonts}
        vf = bpy.data.fonts.load(self.path, check_existing=True)
        # A letter far down a stack loses precision in Blender's float coordinates.
        # Keep every outline at the same baseline regardless of earlier labels.
        try:
            for ch in new:
                self._trace(vf, ch)
        finally:
            if vf.as_pointer() not in had:
                bpy.data.fonts.remove(vf)

    def _trace(self, vf, ch):
        import bpy
        cu = bpy.data.curves.new('PN_tmp_type', 'FONT')
        cu.font, cu.size, cu.space_line, cu.resolution_u = vf, 1.0, self.BAND, 8
        cu.body = 'H\n' + ch
        ob = bpy.data.objects.new('PN_tmp_type', cu)
        me = bpy.data.meshes.new_from_object(ob)     # the filled outlines, with no scene and no evaluation
        nv, nl, npoly = len(me.vertices), len(me.loops), len(me.polygons)
        co = np.empty(nv * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)[:, :2].astype(np.float64)
        lv, ls, lt = np.empty(nl, np.int32), np.empty(npoly, np.int32), np.empty(npoly, np.int32)
        me.loops.foreach_get('vertex_index', lv)
        me.polygons.foreach_get('loop_start', ls)
        me.polygons.foreach_get('loop_total', lt)
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        nxt = np.arange(nl) + 1
        nxt[ls + lt - 1] = ls
        a, b = lv.astype(np.int64), lv[nxt].astype(np.int64)
        key = np.minimum(a, b) * nv + np.maximum(a, b)
        _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
        rim = cnt[inv] == 1                           # a side that only one face has lies on the outline
        E = np.hstack([co[a[rim]], co[b[rim]]])
        band = np.floor((-(E[:, 1] + E[:, 3]) / 2 + self.BAND / 2) / self.BAND).astype(np.int64)
        first = E[band == 0]
        scale = max(first[:, 1].max(), first[:, 3].max()) / self.cap_em        # mesh units per em, from the height of the H
        e = E[band == 1].copy()
        e[:, [1, 3]] += self.BAND
        self.out[ch] = e / scale


def face_of(face):
    """The _Face of a name of FACES or of a font file's path."""
    rel = None if os.path.isabs(str(face)) else FACES.get(face, face)
    path = face if rel is None else os.path.join(ASSETS, rel)
    if path not in _faces:
        if not os.path.isfile(path):
            raise FileNotFoundError('panels: no font file %s (faces: %s, or the path of a .ttf / .otf)' % (path, ', '.join(sorted(FACES))))
        with open(path, 'rb') as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        if rel in FONT_SHA256 and FONT_SHA256[rel] != sha:
            raise ValueError('panels: the font file %s is not the one this kit was made with (sha256 %s..., expected %s...): its letters '
                             'would differ from an earlier build. Restore the library file, or give the path of the font you mean' % (
                                 path, sha[:12], FONT_SHA256[rel][:12]))
        _faces[path] = _Face(path)
        _faces[path].sha = sha
    return _faces[path]


def _font_digests():
    """The font files read so far and the first 16 digits of their sha256, for the note of what was made with them."""
    return {os.path.basename(p): f.sha[:16] for p, f in sorted(_faces.items(), key=lambda kv: str(kv[0])) if isinstance(f, _Face)}


def _text_edges(text, face, cap, tracking=0.0, squeeze=1.0, rng=None, wobble=(0.0, 0.0, 0.0), pitch=None):
    """The outlines of one line of type: (line pieces (n, 4), width). cap: the height of a capital, in the unit
    the result is wanted in. tracking: extra space after every character, in em. squeeze: width factor. pitch: a
    fixed distance from character to character (each centred in its cell) instead of the font's own widths.
    rng and wobble (dx, dy as shares of cap; degrees): every character a little out of place, as hand-set or
    hand-struck characters are."""
    F = face_of(face)
    F.need(text)
    em = cap / F.cap_em
    x, parts = 0.0, []
    for ch in str(text):
        adv = F.adv(ch) * em * squeeze
        step = pitch if pitch is not None else adv + tracking * em * squeeze
        if not ch.isspace():
            e = F.out[ch] * em * np.array([squeeze, 1, squeeze, 1])
            ox = (pitch - adv) / 2 if pitch is not None else 0.0
            if rng is not None:
                a = math.radians(rng.normal(0, 1) * wobble[2])
                cx, cy = adv / 2, cap / 2
                ca, sa = math.cos(a), math.sin(a)
                px, py = e[:, [0, 2]] - cx, e[:, [1, 3]] - cy
                e[:, [0, 2]], e[:, [1, 3]] = cx + px * ca - py * sa, cy + px * sa + py * ca
                e = e + np.array([rng.normal(0, 1) * wobble[0] * cap, rng.normal(0, 1) * wobble[1] * cap] * 2)
            parts.append(e + np.array([x + ox, 0, x + ox, 0]))
        x += step
    width = x - (0.0 if pitch is not None else tracking * em * squeeze) if text else 0.0
    return (np.vstack(parts) if parts else np.zeros((0, 4))), width


def measure(text, face='sans', cap_mm=2.5, tracking=0.0, squeeze=1.0, leading=1.7):
    """(width, height) in millimetres of a text set at this size; lines are `leading` capital heights apart."""
    lines = str(text).split('\n')
    F = face_of(face)
    em = cap_mm / F.cap_em
    w = max((sum(F.adv(c) for c in line) + tracking * max(0, len(line) - 1)) * em * squeeze for line in lines)
    return w, cap_mm * (1 + leading * (len(lines) - 1))


def _text(dst, text, face, cap, x, y, align='center', ss=4, mode='max', gain=1.0, **kw):
    """Set one line into dst: baseline at row y, at column x by `align`. Returns its width in texels."""
    e, width = _text_edges(text, face, cap, **kw)
    x0 = x - (width / 2 if align == 'center' else width if align == 'right' else 0.0)
    if len(e):
        _draw(dst, e + np.array([x0, y, x0, y]), ss, mode, gain)
    return width


def _block(text, face, cap_mm, pp, tracking=0.0, squeeze=1.0, leading=1.7, margin=0.6, align='center', min_mm=(0, 0), **kw):
    """Lines of type as one coverage sheet with a margin (in capital heights) around: (coverage, width mm, height mm)."""
    lines = str(text).split('\n')
    tw, th = measure(text, face, cap_mm, tracking, squeeze, leading)
    w_mm, h_mm = max(min_mm[0], tw + 2 * margin * cap_mm), max(min_mm[1], th + 2 * margin * cap_mm)
    w, h, pp = _size_px(w_mm, h_mm, pp)
    cov = np.zeros((h, w), np.float32)
    top = h / 2 + th * pp / 2
    for i, line in enumerate(lines):
        y = top - cap_mm * pp - i * leading * cap_mm * pp
        x = w / 2 if align == 'center' else (w - tw * pp) / 2 if align == 'left' else (w + tw * pp) / 2
        _text(cov, line, face, cap_mm * pp, x, y, align, tracking=tracking, squeeze=squeeze, **kw)
    return cov, w_mm, h_mm, pp


# ---------------------------------------------------------------------- a hand that writes
def _arc(cx, cy, rx, ry, a0, a1, n=None):
    n = n or max(4, int(abs(a1 - a0) / 18) + 1)
    a = np.radians(np.linspace(a0, a1, n))
    return [(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in a]


def _hand_glyphs():
    """Capital letters, figures and signs as pen strokes: {character: (width, [stroke, ...])}, heights 0..1."""
    A = _arc
    g = {
        'A': (.70, [[(0, 0), (.35, 1), (.70, 0)], [(.14, .36), (.56, .36)]]),
        'B': (.62, [[(0, 0), (0, 1)], [(0, 1), (.30, 1)] + A(.30, .76, .26, .24, 90, -90) + [(0, .52)],
                    [(0, .52), (.32, .52)] + A(.32, .26, .30, .26, 90, -90) + [(0, 0)]]),
        'C': (.66, [A(.36, .5, .36, .5, 50, 310)]),
        'D': (.66, [[(0, 0), (0, 1)], [(0, 1), (.26, 1)] + A(.26, .5, .40, .5, 90, -90) + [(0, 0)]]),
        'E': (.56, [[(.56, 1), (0, 1), (0, 0), (.56, 0)], [(0, .52), (.44, .52)]]),
        'F': (.54, [[(.54, 1), (0, 1), (0, 0)], [(0, .52), (.42, .52)]]),
        'G': (.70, [A(.36, .5, .36, .5, 50, 340) + [(.70, .46), (.42, .46)]]),
        'H': (.68, [[(0, 0), (0, 1)], [(.68, 0), (.68, 1)], [(0, .52), (.68, .52)]]),
        'I': (.10, [[(.05, 0), (.05, 1)]]),
        'J': (.50, [[(.50, 1), (.50, .25)] + A(.25, .25, .25, .25, 0, -180)]),
        'K': (.64, [[(0, 0), (0, 1)], [(.60, 1), (0, .42)], [(.20, .60), (.64, 0)]]),
        'L': (.52, [[(0, 1), (0, 0), (.52, 0)]]),
        'M': (.82, [[(0, 0), (0, 1), (.41, .30), (.82, 1), (.82, 0)]]),
        'N': (.70, [[(0, 0), (0, 1), (.70, 0), (.70, 1)]]),
        'O': (.76, [A(.38, .5, .38, .5, 100, 460)]),
        'P': (.60, [[(0, 0), (0, 1)], [(0, 1), (.30, 1)] + A(.30, .74, .30, .26, 90, -90) + [(0, .48)]]),
        'Q': (.76, [A(.38, .5, .38, .5, 100, 460), [(.48, .22), (.78, -.06)]]),
        'R': (.62, [[(0, 0), (0, 1)], [(0, 1), (.30, 1)] + A(.30, .74, .30, .26, 90, -90) + [(0, .48)], [(.26, .48), (.62, 0)]]),
        'S': (.60, [A(.30, .75, .28, .25, 30, 270) + A(.30, .25, .30, .25, 90, -150)[1:]]),
        'T': (.66, [[(0, 1), (.66, 1)], [(.33, 1), (.33, 0)]]),
        'U': (.68, [[(0, 1), (0, .32)] + A(.34, .32, .34, .32, 180, 360) + [(.68, 1)]]),
        'V': (.70, [[(0, 1), (.35, 0), (.70, 1)]]),
        'W': (.96, [[(0, 1), (.24, 0), (.48, .75), (.72, 0), (.96, 1)]]),
        'X': (.66, [[(0, 1), (.66, 0)], [(.66, 1), (0, 0)]]),
        'Y': (.66, [[(0, 1), (.33, .5), (.66, 1)], [(.33, .5), (.33, 0)]]),
        'Z': (.64, [[(0, 1), (.64, 1), (0, 0), (.64, 0)]]),
        '0': (.60, [A(.30, .5, .30, .5, 100, 460)]),
        '1': (.36, [[(.04, .76), (.26, 1), (.26, 0)]]),
        '2': (.60, [A(.30, .72, .28, .28, 160, -40) + [(0, 0), (.60, 0)]]),
        '3': (.58, [A(.28, .75, .27, .25, 150, -90) + A(.28, .26, .30, .26, 90, -150)[1:]]),
        '4': (.64, [[(.48, 0), (.48, 1), (0, .30), (.64, .30)]]),
        '5': (.60, [[(.54, 1), (.08, 1), (.05, .56)] + A(.28, .30, .30, .30, 125, -150)]),
        '6': (.60, [[(.50, 1), (.26, .80), (.08, .50), (.02, .30)] + A(.30, .28, .28, .28, 180, 540)]),
        '7': (.60, [[(0, 1), (.60, 1), (.20, 0)]]),
        '8': (.60, [A(.30, .76, .24, .24, 270, 630), A(.30, .27, .29, .27, 90, 450)]),
        '9': (.60, [A(.30, .70, .28, .30, 0, 360) + [(.57, .50), (.44, .14), (.14, 0)]]),
        '-': (.40, [[(.04, .42), (.36, .42)]]),
        '_': (.56, [[(0, -.06), (.56, -.06)]]),
        '.': (.12, [[(.06, .0), (.06, .03)]]),
        ',': (.14, [[(.09, .05), (.03, -.13)]]),
        ':': (.12, [[(.06, .60), (.06, .63)], [(.06, .08), (.06, .11)]]),
        "'": (.10, [[(.06, 1), (.03, .78)]]),
        '/': (.46, [[(0, -.05), (.46, 1.05)]]),
        '+': (.50, [[(0, .45), (.50, .45)], [(.25, .20), (.25, .70)]]),
        '=': (.48, [[(0, .58), (.48, .58)], [(0, .32), (.48, .32)]]),
        '#': (.64, [[(.22, 0), (.34, 1)], [(.46, 0), (.58, 1)], [(.04, .34), (.62, .34)], [(.06, .68), (.64, .68)]]),
        '!': (.12, [[(.06, 1), (.06, .28)], [(.06, 0), (.06, .03)]]),
        '?': (.52, [A(.26, .74, .26, .26, 160, -90) + [(.26, .26)], [(.26, 0), (.26, .03)]]),
        '(': (.26, [A(.36, .5, .32, .62, 125, 235)]),
        ')': (.26, [A(-.10, .5, .32, .62, 55, -55)]),
        '>': (.46, [[(0, .76), (.46, .45), (0, .14)]]),
        '<': (.46, [[(.46, .76), (0, .45), (.46, .14)]]),
        '%': (.70, [A(.15, .80, .14, .18, 0, 360), [(.62, 1), (.08, 0)], A(.55, .20, .14, .18, 0, 360)]),
        '&': (.70, [[(.68, 0), (.20, .72)] + A(.32, .80, .15, .19, 200, -20) + [(.06, .30)] + A(.30, .26, .26, .26, 170, 380)]),
        '\u00b0': (.30, [A(.15, .84, .12, .14, 0, 360)]),
        '*': (.44, [[(.22, .92), (.22, .48)], [(.03, .80), (.41, .60)], [(.41, .80), (.03, .60)]]),
    }
    return g


def _hand_strokes(text, cap, rng, slant=0.14, loose=1.0):
    """The pen strokes of one line of block capitals as a person writes them: [(points (n, 2), pressure (n,))],
    and the width of the line. Small letters are written as smaller capitals. Every stroke is a little off its
    model: size, lean, height on the line, spacing, and a slow wander of the hand along the line."""
    G = _faces.setdefault('hand', _hand_glyphs())
    out, x = [], 0.0
    base = 0.0
    lean = slant + rng.normal(0, 0.02)
    for ch in str(text):
        if ch.isspace():
            x += cap * (0.42 + rng.normal(0, .05) * loose)
            continue
        small = ch.islower()
        c = ch.upper()
        if c not in G:
            raise ValueError('panels: the hand cannot write %r (it has %s)' % (ch, ''.join(sorted(G))))
        w, strokes = G[c]
        size = cap * (0.74 if small else 1.0) * (1 + rng.normal(0, .045) * loose)
        base += rng.normal(0, .012) * cap * loose                    # the line wanders
        base *= 0.9
        gy = base + rng.normal(0, .02) * cap * loose
        gl = lean + rng.normal(0, .03) * loose
        sx = 1 + rng.normal(0, .06) * loose
        for s in strokes:
            p = np.array(s, np.float64)
            # cut the corners once (a fast hand rounds them) and put points along the stroke
            q = [p[0]]
            for i in range(1, len(p) - 1):
                q += [p[i] + (p[i - 1] - p[i]) * .12, p[i] + (p[i + 1] - p[i]) * .12]
            q.append(p[-1])
            q = np.array(q)
            seg = np.hypot(*np.diff(q, axis=0).T) if len(q) > 1 else np.zeros(0)
            n = max(2, int(seg.sum() * 14) + 2)
            d = np.concatenate([[0], np.cumsum(seg)])
            u = np.linspace(0, d[-1], n) if d[-1] > 0 else np.zeros(2)
            q = np.stack([np.interp(u, d, q[:, 0]), np.interp(u, d, q[:, 1])], axis=1) if d[-1] > 0 else np.vstack([q[0], q[0]])
            # a slow wobble along the stroke, and the ends overshoot or fall short a little
            wob = np.cumsum(rng.normal(0, .010 * loose, (len(q), 2)), axis=0)
            wob -= np.linspace(0, 1, len(q))[:, None] * wob[-1] * 0.6
            q = q + wob
            q[:, 0] = q[:, 0] * sx
            pts = np.stack([x + (q[:, 0] + q[:, 1] * gl) * size, gy + q[:, 1] * size], axis=1)
            t = np.linspace(0, 1, len(q))
            press = 0.88 + 0.22 * np.exp(-t * 9) + 0.10 * np.exp(-(1 - t) * 12) + rng.normal(0, .03, len(q))   # the pen lands, runs, lifts
            out.append((pts, press))
        x += (w * sx + 0.20 + rng.normal(0, .035) * loose) * size
    return out, x


# ====================================================================== words for any trade
_ABBR = {'pressure': 'PRESS', 'temperature': 'TEMP', 'valve': 'VLV', 'voltage': 'VOLT', 'battery': 'BATT', 'generator': 'GEN',
         'light': 'LT', 'lights': 'LTS', 'level': 'LVL', 'control': 'CTRL', 'power': 'PWR', 'system': 'SYS', 'speed': 'SPD',
         'emergency': 'EMER', 'channel': 'CH', 'master': 'MSTR', 'frequency': 'FREQ', 'volume': 'VOL', 'input': 'IN',
         'output': 'OUT', 'heater': 'HTR', 'motor': 'MTR', 'water': 'WTR', 'hydraulic': 'HYD', 'engine': 'ENG', 'supply': 'SUP',
         'return': 'RTN', 'transfer': 'XFER', 'receiver': 'RCVR', 'transmit': 'XMIT', 'antenna': 'ANT', 'auxiliary': 'AUX',
         'standby': 'STBY', 'automatic': 'AUTO', 'manual': 'MAN', 'position': 'POSN', 'pump': 'PUMP', 'current': 'CUR',
         'amplifier': 'AMP', 'compressor': 'COMP', 'ventilation': 'VENT', 'isolation': 'ISOL', 'circuit': 'CCT',
         'discharge': 'DISCH', 'suction': 'SUCT', 'cooling': 'COOL', 'ignition': 'IGN', 'reverse': 'REV', 'forward': 'FWD',
         'brake': 'BRK', 'signal': 'SIG', 'monitor': 'MON', 'balance': 'BAL', 'dimmer': 'DIM', 'needle': 'NDL', 'thread': 'THD'}
_GENERAL = ['MAIN', 'AUX', 'STBY', 'RESET', 'TEST', 'ARM', 'ISOL', 'FEED', 'RTN', 'MODE', 'SEL', 'TRIM', 'GAIN', 'BUS A', 'BUS B',
            'MSTR', 'LOCAL', 'REMOTE', 'ALARM', 'ACK', 'RUN', 'HOLD', 'START', 'STOP', 'BYPASS', 'ENABLE']
_STATES = ['OFF/ON', 'AUTO/MAN', 'OPEN/SHUT', 'LO/HI', '0/I', 'STBY/RUN', 'NORM/TEST', 'A/B', 'OUT/IN', 'SAFE/ARM', 'LOCAL/REMOTE', '1/2']
_UNITS = {'press': [('kPa', (100, 250, 400, 600, 1000)), ('bar', (4, 6, 10, 16, 25))], 'temp': [('\u00b0C', (40, 60, 85, 120, 150))],
          'volt': [('V', (12, 24, 28, 48, 110, 230))], 'cur': [('A', (2, 5, 10, 16, 25))], 'freq': [('Hz', (50, 60, 400)), ('kHz', (10, 20, 100))],
          'spd': [('rpm', (1500, 3000, 6000)), ('m/s', (2, 5, 10))], 'flow': [('L/min', (20, 60, 150, 400))], 'lvl': [('%', (100,))],
          'load': [('kg', (250, 500, 1000, 2000)), ('kN', (5, 10, 25, 50))], 'time': [('s', (10, 30, 60)), ('min', (5, 15, 30))]}


def abbreviate(word):
    """A word as a legend writes it: a known abbreviation, the word itself when it is short, else its consonants."""
    w = ''.join(c for c in str(word).strip() if c.isalnum() or c in ' -/')
    if w.lower() in _ABBR:
        return _ABBR[w.lower()]
    if len(w) <= 5 or ' ' in w:
        return w.upper()
    body = w[0] + ''.join(c for c in w[1:] if c.lower() not in 'aeiou')
    return (body if len(body) >= 3 else w)[:4].upper()


def legends(domain_words, n, seed=0, kind='mixed'):
    """n plausible legends for the trade the words come from (['pump', 'pressure', 'valve'], ['fader', 'cue',
    'dimmer'], ['needle', 'thread', 'stitch'] ...). kind: 'control' (what stands over a switch: FEED PUMP 2, VLV B,
    MSTR), 'state' (pairs for the two ends of a switch, as 'OFF/ON'), 'range' (0-250 kPa, MAX 85 degrees C, 24 V DC 5 A),
    'part' (P/N 4471-203-B), 'serial' (S/N 0031847), 'date' (INSP 03/26), or 'mixed': some of each. The same
    words, n and seed give the same legends. Numbers are random: nothing here is a real maker's mark or number."""
    rng = np.random.default_rng([int(seed), 7717])
    words = [abbreviate(w) for w in domain_words if str(w).strip()] or ['UNIT']
    year = 26

    def pick(seq):
        return seq[int(rng.integers(len(seq)))]

    def control():
        r = rng.random()
        w = pick(words)
        if r < 0.30:
            return '%s %d' % (w, rng.integers(1, 5))
        if r < 0.45:
            return '%s %s' % (w, pick('ABCD'))
        if r < 0.70 and len(words) > 1:
            v = pick([x for x in words if x != w] or words)
            return '%s %s' % (w, v) if len(w) + len(v) <= 11 else w
        if r < 0.85:
            return '%s %s' % (pick(['MAIN', 'AUX', 'STBY', 'EMER', 'FWD', 'AFT', 'UPR', 'LWR', 'L', 'R']), w)
        return pick(_GENERAL)

    def rng_range():
        keys = [k for k in _UNITS if any(k.upper() in w or w in k.upper() for w in words)] or list(_UNITS)
        unit, tops = pick(_UNITS[pick(keys)])
        top = pick(tops)
        r = rng.random()
        if unit == 'V':
            return '%d V %s  %d A' % (top, pick(['DC', 'AC']), pick((2, 5, 10, 16)))
        if r < 0.45:
            return '0\u2013%d %s' % (top, unit)
        if r < 0.75:
            return 'MAX %d %s' % (top, unit)
        return '%d %s' % (top, unit)

    def part():
        r = rng.random()
        if r < 0.5:
            return 'P/N %04d-%03d-%s' % (rng.integers(1000, 9999), rng.integers(100, 999), pick('ABCDEFG'))
        if r < 0.8:
            return 'TYPE %s%s-%d' % (pick('KRTMVHD'), pick('ABCRSX'), rng.integers(2, 99))
        return 'MOD %d' % rng.integers(1, 9)

    def serial():
        return 'S/N %07d' % rng.integers(1000, 99999) if rng.random() < 0.6 else 'SER %02d-%04d' % (year - rng.integers(1, 9), rng.integers(1, 9999))

    def date():
        m, y = int(rng.integers(1, 13)), year - int(rng.integers(0, 3))
        return pick(['INSP %02d/%02d', 'TESTED %02d-20%02d', 'DUE %02d/%02d', 'CAL %02d/%02d']) % (m, y)

    makers = dict(control=control, state=lambda: pick(_STATES), range=rng_range, part=part, serial=serial, date=date)
    if kind != 'mixed' and kind not in makers:
        raise ValueError('panels.legends: kind is one of mixed, %s; got %r' % (', '.join(makers), kind))
    order = ['control', 'control', 'range', 'control', 'part', 'serial', 'control', 'date', 'range', 'state']
    out, tries = [], 0
    while len(out) < int(n) and tries < 60 * int(n) + 60:
        tries += 1
        s = makers[order[len(out) % len(order)] if kind == 'mixed' else kind]()
        if s not in out or kind == 'state' or tries > 40 * int(n):
            out.append(s)
    return out


# ====================================================================== Blender: pictures, meshes, materials
def _image(kind, arr, srgb=False):
    """A packed 8-bit picture from an array (h, w, 4) of 0..1, row 0 at the bottom. It is named by its content, so
    the same label made twice is one picture, and the same build gives the same names. Channels are kept apart
    (no alpha is multiplied in): a sheet stores four separate masks."""
    import bpy
    q = np.round(np.clip(arr, 0, 1) * 255).astype(np.uint8)
    h, w = q.shape[:2]
    name = 'PN_%s_%s' % (kind, hashlib.sha1(q.tobytes() + ('%d,%d,%d' % (w, h, srgb)).encode()).hexdigest()[:12])
    img = bpy.data.images.get(name)
    if img is not None and tuple(img.size) == (w, h):
        return img
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    img.alpha_mode = 'CHANNEL_PACKED'
    img.pixels.foreach_set((q.astype(np.float32) / 255.0).ravel())
    img.pack()                                       # into the file: the farm has no other place to find it
    return img


def _sheet(*ch):
    """Up to four masks (h, w) as one picture array; a missing one is 1."""
    h, w = ch[0].shape
    out = np.ones((h, w, 4), np.float32)
    for i, c in enumerate(ch):
        if c is not None:
            out[..., i] = c
    return out


def _mesh(name, verts, faces, uvs=None, smooth=False, sharp_deg=None, mats=()):
    """A mesh from points and faces; uvs: one (u, v) per point."""
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(float(c) for c in v) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.update()
    if uvs is not None:
        lv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get('vertex_index', lv)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uvs, np.float32)[lv].ravel())
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        if sharp_deg:
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    for m in mats:
        me.materials.append(m)
    return me


def _frame(at=(0, 0, 0), normal=(0, 0, 1), up=(0, 1, 0), lift=0.0, turn_deg=0.0):
    """The 4x4 matrix of a thing that lies on a surface: its z along the normal, its y along `up` (as nearly as
    the normal allows), its origin at `at` plus `lift` metres along the normal, turned by turn_deg about the normal."""
    from mathutils import Matrix, Vector
    z = Vector(normal).normalized()
    y = Vector(up) - z * Vector(up).dot(z)
    if y.length < 1e-6:
        y = Vector((0, 1, 0)) if abs(z.y) < 0.9 else Vector((0, 0, 1))
        y = y - z * y.dot(z)
    y.normalize()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(at) + z * lift
    return m @ Matrix.Rotation(math.radians(turn_deg), 4, 'Z') if turn_deg else m


def _object(name, data, at=(0, 0, 0), normal=(0, 0, 1), up=(0, 1, 0), parent=None, collection=None, lift=0.0, turn_deg=0.0):
    """An object in the scene. With a parent, `at`, `normal` and `up` are in the parent's own axes."""
    import bpy
    from mathutils import Matrix
    ob = bpy.data.objects.new(name, data)
    (collection or (parent.users_collection[0] if parent is not None and parent.users_collection else bpy.context.scene.collection)).objects.link(ob)
    if parent is not None:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = _frame(at, normal, up, lift, turn_deg)
    return ob


def _quad(name, w_mm, h_mm, mat, u=(0.0, 1.0)):
    """A rectangle that shows its picture once (u: the part of the picture's width it shows)."""
    w, h = w_mm / 2000.0, h_mm / 2000.0
    return _mesh(name, [(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [(0, 1, 2, 3)], [(u[0], 0), (u[1], 0), (u[1], 1), (u[0], 1)], mats=[mat])


def _slab(name, w_mm, h_mm, t_mm, r_mm, mat, chamfer_mm=0.1):
    """A thin plate with round corners and a small chamfer round its top (an edge that catches the light). Its
    top face carries the picture: UV 0..1 over the rectangle."""
    w, h, t, c = w_mm / 1000.0, h_mm / 1000.0, t_mm / 1000.0, min(chamfer_mm, t_mm * 0.45) / 1000.0
    a = _rrect(-w / 2, -h / 2, w / 2, h / 2, r_mm / 1000.0)
    b = _rrect(-w / 2 + c, -h / 2 + c, w / 2 - c, h / 2 - c, max(0.0, r_mm / 1000.0 - c))
    n = len(a)
    verts = [(x, y, 0.0) for x, y in a] + [(x, y, t - c) for x, y in a] + [(x, y, t) for x, y in b]
    faces = []
    for k in (0, 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    faces += [tuple(range(2 * n, 3 * n)), tuple(range(n - 1, -1, -1))]
    uv = [(x / w + 0.5, y / h + 0.5) for x, y, _ in verts]
    return _mesh(name, verts, faces, uv, smooth=True, sharp_deg=50, mats=[mat])


def _grid(name, w_mm, h_mm, nx, ny, zfun, mat):
    """A sheet of nx x ny faces; zfun(u, v) gives the height in millimetres over the surface."""
    w, h = w_mm / 1000.0, h_mm / 1000.0
    verts, uv, faces = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            verts.append(((u - 0.5) * w, (v - 0.5) * h, zfun(u, v) / 1000.0))
            uv.append((u, v))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    return _mesh(name, verts, faces, uv, smooth=True, mats=[mat])


class _T:
    """A material and its node tree, written tersely. A value is a number, a tuple, or a socket to link."""

    def __init__(self, name):
        import bpy
        self.bpy = bpy
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.k = 0

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, self.bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif isinstance(v, (tuple, list)):
            sock.default_value = tuple(v) + (1.0,) * (len(sock.default_value) - len(v))
        else:
            sock.default_value = v

    def node(self, kind, ins=None, **props):
        n = self.nt.nodes.new(kind)
        n.location = (180 * (self.k % 12), -240 * (self.k // 12))
        self.k += 1
        for key, v in props.items():
            setattr(n, key, v)
        for key, v in (ins or {}).items():
            self.put(n.inputs[key], v)
        return n

    def math(self, op, a, b=None, c=None, clamp=False):
        return self.node('ShaderNodeMath', {0: a, 1: b, 2: c}, operation=op, use_clamp=clamp).outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        return self.node('ShaderNodeMix', {0: fac, 6: a, 7: b}, data_type='RGBA', blend_type=blend, clamp_factor=True).outputs[2]

    def lerp(self, fac, a, b):
        return self.node('ShaderNodeMix', {0: fac, 2: a, 3: b}, data_type='FLOAT', clamp_factor=True).outputs[0]

    def tex(self, img, uv=None, interp='Linear', ext='CLIP'):
        n = self.node('ShaderNodeTexImage', {'Vector': uv}, interpolation=interp, extension=ext)
        n.image = img
        return n

    def sep(self, color):
        return self.node('ShaderNodeSeparateColor', {0: color}).outputs

    def bump(self, height, dist_mm, strength=1.0, normal=None, invert=False):
        return self.node('ShaderNodeBump', {'Height': height, 'Distance': dist_mm / 1000.0, 'Strength': strength, 'Normal': normal},
                         invert=invert).outputs[0]

    def front(self):
        """1 on the side the label faces, 0 from behind: type is never seen mirrored through its own back."""
        return self.math('SUBTRACT', 1.0, self.node('ShaderNodeNewGeometry').outputs['Backfacing'])

    def pbr(self, **ins):
        e = ins.get('Emission Strength')
        if e is not None and not (isinstance(e, (int, float)) and e == 0):
            # Every light made here can be turned up or down per object without a new material: by the alpha of
            # the object's colour, which is 1.0 unless panels.light sets it for the film's exposure.
            ins['Emission Strength'] = self.math('MULTIPLY', e, self.node('ShaderNodeObjectInfo').outputs['Alpha'])
        return self.node('ShaderNodeBsdfPrincipled', ins).outputs[0]

    def out(self, shader):
        self.node('ShaderNodeOutputMaterial', {'Surface': shader})
        return self.mat


_WEAR_CLEAR = ('lens', 'cover', 'crystal', 'lamps', 'page', 'dial')      # materials that are lit from behind or looked through


def _mat(key, make):
    """One material per key: the same label made twice shares it."""
    import bpy
    name = 'PN_' + hashlib.sha1(repr(key).encode()).hexdigest()[:14]
    m = bpy.data.materials.get(name)
    if m is None:
        m = make(_T(name))
        m['pn_of'] = str(key[0])                     # what it is (ink, plate, plain, lens, cover ...): a handle for whoever ages it
        lit = key[0] == 'plain' and any(k == 'Emission Strength' and v for k, v in key[-1])
        if key[0] in _WEAR_CLEAR or lit:             # kit/fitout/wear.py reads this: no age on what gives light or is seen through
            m['wear_class'] = 'clear'
    return m


def _mat_ink(img, ink, rough=0.5, relief_mm=0.008):
    """A decal of ink or paint: the sheet's red channel says how much lies there; nothing else is covered."""
    def make(t):
        s = t.sep(t.tex(img).outputs['Color'])
        return t.out(t.pbr(**{'Base Color': ink, 'Roughness': rough, 'Alpha': t.math('MULTIPLY', s[0], t.front()),
                              'Normal': t.bump(s[0], relief_mm)}))
    return _mat(('ink', img.name, tuple(ink), rough, relief_mm), make)


def _mat_groove(img, fill, groove, depth_mm, metallic=False):
    """A legend cut into a surface: red is the paint in the groove, green the height (1 the surface, 0 the bottom),
    alpha where the decal covers at all (the groove, and the haze of paint wiped around it)."""
    def make(t):
        tx = t.tex(img)
        s = t.sep(tx.outputs['Color'])
        col = t.mix(s[0], groove, fill)
        return t.out(t.pbr(**{'Base Color': col, 'Roughness': t.lerp(s[0], 0.32, 0.62), 'Metallic': t.math('SUBTRACT', 1.0, s[0]) if metallic else 0.0,
                              'Alpha': t.math('MULTIPLY', tx.outputs['Alpha'], t.front()), 'Normal': t.bump(s[1], depth_mm)}))
    return _mat(('groove', img.name, tuple(fill), tuple(groove), depth_mm, metallic), make)


def _mat_emboss(img, tape, white, relief_mm, rough=0.22):
    """Plastic tape with raised characters: red is where the plastic went white under the punch, green the height."""
    def make(t):
        s = t.sep(t.tex(img, ext='EXTEND').outputs['Color'])
        return t.out(t.pbr(**{'Base Color': t.mix(s[0], tape, white), 'Roughness': t.lerp(s[0], rough, 0.5), 'Coat Weight': 0.3,
                              'Coat Roughness': 0.15, 'Normal': t.bump(s[1], relief_mm)}))
    return _mat(('emboss', img.name, tuple(tape), tuple(white), relief_mm, rough), make)


def _mat_plate(img, metal, paint, relief_mm, rough=0.3):
    """A metal plate: red is paint on it, green the height (0.5 the surface), blue the streaks of its brushing."""
    def make(t):
        s = t.sep(t.tex(img, ext='EXTEND').outputs['Color'])
        streak = t.math('MULTIPLY', t.math('SUBTRACT', s[2], 0.5), 0.36)
        n = t.bump(s[2], 0.004, normal=t.bump(s[1], relief_mm))
        return t.out(t.pbr(**{'Base Color': t.mix(s[0], metal, paint), 'Metallic': t.math('SUBTRACT', 1.0, s[0]),
                              'Roughness': t.lerp(s[0], t.math('ADD', rough, streak), 0.55), 'Normal': n}))
    return _mat(('plate', img.name, tuple(metal), tuple(paint), relief_mm, rough), make)


def _mat_print(img, rough=0.4, film=False, back=None, coat=0.0, crepe_mm=0.0, aspect=1.0):
    """Something printed in colour: the picture's colour, and its alpha as how much is there. film: a clear glossy
    film is there wherever alpha is not zero (the clear rim of a sticker shines although it covers nothing).
    back: the colour of the other side (a lifted corner shows it); None: nothing is seen from behind.
    crepe_mm: the cross ridges of paper tape, as relief."""
    def make(t):
        tx = t.tex(img)
        a = tx.outputs['Alpha']
        geo = t.node('ShaderNodeNewGeometry')
        col = tx.outputs['Color'] if back is None else t.mix(geo.outputs['Backfacing'], tx.outputs['Color'], back)
        alpha = t.math('MULTIPLY', a, t.front()) if back is None else t.lerp(geo.outputs['Backfacing'], a, t.math('GREATER_THAN', a, 0.02))
        ins = {'Base Color': col, 'Roughness': rough, 'Alpha': alpha, 'Coat Weight': coat, 'Coat Roughness': 0.08}
        if crepe_mm:
            uv = t.node('ShaderNodeTexCoord').outputs['UV']
            mp = t.node('ShaderNodeMapping', {'Vector': uv, 'Scale': (aspect * 26.0, 2.2, 1.0)})
            ridges = t.node('ShaderNodeTexNoise', {'Vector': mp.outputs[0], 'Scale': 6.0, 'Detail': 3.0, 'Roughness': 0.6}).outputs['Fac']
            ins['Normal'] = t.bump(ridges, crepe_mm)
        sh = t.pbr(**ins)
        if film:
            fres = t.node('ShaderNodeFresnel', {'IOR': 1.45}).outputs[0]
            there = t.math('MULTIPLY', t.math('MULTIPLY', a, 40.0, clamp=True), t.math('SUBTRACT', 1.0, a))
            gloss = t.node('ShaderNodeBsdfGlossy', {'Roughness': 0.07}).outputs[0]
            sh = t.node('ShaderNodeMixShader', {0: t.math('MULTIPLY', t.math('MULTIPLY', fres, there), t.front()), 1: sh, 2: gloss}).outputs[0]
        return t.out(sh)
    return _mat(('print', img.name, rough, film, back, coat, crepe_mm, round(aspect, 3)), make)


def _mat_plain(name, color, rough=0.4, metallic=0.0, **more):
    """A plain material by name (made once): for rivets, tape edges and other small parts."""
    def make(t):
        return t.out(t.pbr(**dict({'Base Color': color, 'Roughness': rough, 'Metallic': metallic}, **more)))
    return _mat(('plain', name, tuple(color), rough, metallic, tuple(sorted(more.items()))), make)


def _lathe(profile, seg=32, wave=None):
    """Points and faces of a turned part: profile [(radius, height), ...] in metres from the bottom up (the solid
    on the axis side), turned about z. A radius of 0 closes the part with a fan. wave(angle, k) scales the radius
    of profile point k (knurls, flats)."""
    verts, rings, faces = [], [], []
    for k, (r, z) in enumerate(profile):
        if r <= 1e-9:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
            continue
        ring = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            rr = r * (wave(a, k) if wave else 1.0)
            ring.append(len(verts))
            verts.append((rr * math.cos(a), rr * math.sin(a), z))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(seg):
            j2 = (j + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                faces.append((a[0], b[j2], b[j]))
            elif len(b) == 1:
                faces.append((a[j], a[j2], b[0]))
            else:
                faces.append((a[j], a[j2], b[j2], b[j]))
    return verts, faces


def _name(name, kind, text=''):
    """The name of a thing made here: the caller's, or PN_<kind>_<its first letters>."""
    if name:
        return name
    tail = ''.join(c if c.isalnum() else '_' for c in str(text)[:16]).strip('_')
    return 'PN_%s_%s' % (kind, tail) if tail else 'PN_%s' % kind


def _note(ob, **facts):
    """What a thing made here is, written on the object as JSON (read_back and set_state read it from the file)."""
    ob['pn'] = json.dumps(facts, sort_keys=True)
    return ob


def note_of(ob):
    """The facts panels wrote on an object ({} where it wrote none)."""
    try:
        return json.loads(ob.get('pn', '{}'))
    except (TypeError, ValueError):
        return {}


# ====================================================================== type on things
def label(text, cap_mm=2.5, kind='silk', face=None, ink=None, ground=None, tracking=None, wear=0.15, seed=0, seen_m=0.3,
          name=None, **place):
    """A legend. kind:
      'silk'      silk-screened or pad-printed straight onto the surface: a decal of ink, nothing around the letters
                  (ink: its colour, default an off-white; wear 0..1: rubbed thin in patches, pinholes)
      'embossed'  embossed plastic tape, 9 or 12 mm wide by the size of the type: raised characters at a fixed
                  pitch, gone white where the punch stretched the plastic (ground: the tape's colour)
      'strip'     a printed label strip: dark type on a light laminated tape with round corners
    cap_mm: the height of a capital letter. Lines are split at \\n. The picture's resolution follows ppmm(cap_mm,
    seen_m). place: at=(x, y, z) metres, normal=, up=, parent=, collection=, turn_deg=. Returns the object."""
    rng = np.random.default_rng([int(seed), 11])
    pp = ppmm(cap_mm, seen_m)
    if kind == 'silk':
        cov, w_mm, h_mm, pp = _block(text, face or 'sans', cap_mm, pp, tracking=0.04 if tracking is None else tracking, margin=0.5)
        h, w = cov.shape
        cov = np.clip(cov + (rng.random((h, w)).astype(np.float32) - 0.5) * 1.2 * cov * (1 - cov), 0, 1)   # the weave of the screen at the edge
        if wear > 0:
            thin = _noise(h, w, cap_mm * pp * 1.6, rng, 3)
            cov = cov * (1 - 0.9 * wear * np.clip((thin - 0.5) * 5, 0, 1))
            cov = cov * (1 - _blur((rng.random((h, w)) < 0.004 * wear).astype(np.float32), 0.7) * 3).clip(0, 1)
        cov = cov * (0.90 + 0.10 * _noise(h, w, 3, rng))
        ob = _object(_name(name, 'label', text), _quad('PN_label', w_mm, h_mm, _mat_ink(_image('silk', _sheet(cov)), ink or (0.80, 0.80, 0.78))),
                     lift=3e-5, **place)
    elif kind == 'embossed':
        tape_mm = 9.0 if cap_mm <= 3.6 else 12.0
        pitch = cap_mm * 1.08
        lines = str(text).split('\n')
        w_mm = max(len(s) for s in lines) * pitch + 2.2 * cap_mm
        h_mm = tape_mm * len(lines)
        w, h, pp = _size_px(w_mm, h_mm, pp)
        cov = np.zeros((h, w), np.float32)
        for i, line in enumerate(lines):
            y = h - (i + 0.5) * tape_mm * pp - cap_mm * pp / 2
            _text(cov, line, face or 'sans-bold', cap_mm * pp, (w - len(line) * pitch * pp) / 2, y, 'left', pitch=pitch * pp,
                  rng=rng, wobble=(0.012, 0.02, 0.6))
        cov = _round(cov, 0.05 * cap_mm * pp)
        height = _blur(cov, 0.045 * cap_mm * pp)
        white = np.clip(_grow(cov, -0.02 * cap_mm * pp) * (0.72 + 0.28 * _noise(h, w, 0.2 * cap_mm * pp, rng, 2)) + 0.35 * height * (1 - cov), 0, 1)
        wavy = 0.5 + 0.1 * (_noise(h, w, 4 * cap_mm * pp, rng) - 0.5)
        img = _image('emboss', _sheet(white, np.clip(wavy * (1 - height) + height, 0, 1)))
        mat = _mat_emboss(img, ground or (0.42, 0.025, 0.03), (0.86, 0.84, 0.80), 0.35)
        ob = _object(_name(name, 'label', text), _slab('PN_label', w_mm, h_mm, 0.3, 0.5, mat, 0.08), **place)
    elif kind == 'strip':
        cov, w_mm, h_mm, pp = _block(text, face or 'sans-bold', cap_mm, pp, tracking=0.02 if tracking is None else tracking, margin=0.75)
        h, w = cov.shape
        g = _srgb(ground or (0.80, 0.80, 0.76))
        k = _srgb(ink or (0.02, 0.02, 0.02))
        tone = (0.97 + 0.03 * _noise(h, w, 1.5 * cap_mm * pp, rng, 2))[..., None]
        cov = (cov * (0.93 + 0.07 * _noise(h, w, 2.5, rng)))[..., None]
        rgb = (g[None, None, :] * tone) * (1 - cov) + k[None, None, :] * cov
        img = _image('strip', np.dstack([rgb, np.ones((h, w), np.float32)]), srgb=True)
        ob = _object(_name(name, 'label', text), _slab('PN_label', w_mm, h_mm, 0.16, min(1.2, h_mm / 4), _mat_print(img, 0.28, coat=0.4), 0.05), **place)
    else:
        raise ValueError("panels.label: kind is 'silk', 'embossed' or 'strip'; got %r" % (kind,))
    return _note(ob, kind='label', style=kind, text=str(text), cap_mm=cap_mm, size_mm=[round(w_mm, 3), round(h_mm, 3)], ppmm=round(pp, 3))


def engrave(text, cap_mm=3.0, fill=(0.82, 0.82, 0.80), groove=(0.03, 0.03, 0.03), depth_mm=0.15, face='sans', tracking=0.08,
            wear=0.2, seed=0, seen_m=0.3, name=None, **place):
    """A legend cut with a round cutter and filled with paint: round stroke ends, paint missing in places, a faint
    haze where the paint was wiped off around the letters. fill=None: a bare cut in metal (groove: its colour).
    A decal: it lies on the surface it is given a place on."""
    rng = np.random.default_rng([int(seed), 13])
    cov, w_mm, h_mm, pp = _block(text, face, cap_mm, ppmm(cap_mm, seen_m), tracking=tracking, margin=0.9)
    h, w = cov.shape
    cov = _round(cov, 0.045 * cap_mm * pp)
    height = 1 - _blur(cov, max(0.6, 0.035 * pp))
    if fill is None:
        img = _image('groove', _sheet(np.zeros_like(cov), height, None, cov))
        mat = _mat_groove(img, groove, groove, depth_mm, metallic=True)
    else:
        gone = np.clip((_noise(h, w, 0.5 * cap_mm * pp, rng, 3) - (0.78 - 0.3 * wear)) * 9, 0, 1) * (wear > 0)
        paint = np.clip(0.94 + 0.06 * _noise(h, w, 2, rng) - gone, 0, 1)
        haze = _blur(cov, 0.45 * cap_mm * pp) * np.clip(_noise(h, w, 0.7 * cap_mm * pp, rng, 2, stretch=6) * 1.7 - 0.5, 0, 1) * 0.22 * min(1.0, wear * 3)
        img = _image('groove', _sheet(cov * paint + (1 - cov), height, None, np.maximum(cov, haze * (1 - cov))))
        mat = _mat_groove(img, fill, groove, depth_mm)
    ob = _object(_name(name, 'engrave', text), _quad('PN_engrave', w_mm, h_mm, mat), lift=3e-5, **place)
    return _note(ob, kind='engrave', text=str(text), cap_mm=cap_mm, size_mm=[round(w_mm, 3), round(h_mm, 3)], ppmm=round(pp, 3))


_METALS = {'aluminium': ((0.78, 0.78, 0.80), 0.30), 'brass': ((0.72, 0.52, 0.20), 0.26), 'steel': ((0.52, 0.52, 0.54), 0.28)}


def placard(lines, stamped=None, size_mm=None, metal='aluminium', paint=(0.025, 0.025, 0.028), reverse=False, rivets=4, cap_mm=2.2,
            face='sans-semibold', wear=0.3, seed=0, seen_m=0.3, name=None, **place):
    """A riveted metal plate. lines: the fixed text, etched and filled with paint (the first is the title, set
    larger). stamped: {caption: value}: boxes with a small caption each, the value struck into the metal with
    hand punches (every character a little out of line, turned and of its own depth, with a raised rim).
    reverse=True: a painted plate with the text left bare. Returns the plate; its rivets are its children."""
    rng = np.random.default_rng([int(seed), 17])
    stamped = dict(stamped or {})
    lines = [str(s) for s in lines]
    m, title, small, stamp = 3.2, cap_mm * 1.45, cap_mm * 0.62, cap_mm * 1.25
    rows = (len(stamped) + 1) // 2
    if not lines:
        raise ValueError('panels.placard needs a title line')
    widths = [measure(lines[0], face, title, 0.05)[0]] + [measure(s, face, cap_mm, 0.04)[0] for s in lines[1:]]
    if stamped:
        widths.append(2 * (max(len(str(v)) for v in stamped.values()) * stamp * 0.95 + 4))
    need_w = max(widths) + 2 * m + 5
    need_h = 2 * m + title + (len(lines) - 1) * cap_mm * 1.9 + rows * (small + stamp * 2.1 + 2.4) + 2.0
    w_mm, h_mm = size_mm or (max(40.0, math.ceil(need_w)), max(20.0, math.ceil(need_h)))
    w, h, pp = _size_px(w_mm, h_mm, ppmm(small, seen_m))
    ink, struck = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    y = h_mm - m - title
    _text(ink, lines[0], face, title * pp, w / 2, y * pp, tracking=0.05)
    for s in lines[1:]:
        y -= cap_mm * 1.9
        _text(ink, s, face, cap_mm * pp, w / 2, y * pp, tracking=0.04)
    line = max(1.0, 0.18 * pp)
    _draw(ink, np.vstack([_loop(_rrect(1.4 * pp, 1.4 * pp, w - 1.4 * pp, h - 1.4 * pp, 1.2 * pp)),
                          _loop(_rrect(1.4 * pp + line, 1.4 * pp + line, w - 1.4 * pp - line, h - 1.4 * pp - line, 1.2 * pp - line))]))
    bw, bh = (w_mm - 2 * m - 6 - 2.5) / 2, stamp * 2.1
    for k, (cap, val) in enumerate(stamped.items()):
        col, row = k % 2, k // 2
        if k == len(stamped) - 1 and col == 0:       # a last box alone takes the whole width
            x0, x1 = m + 3, w_mm - m - 3
        else:
            x0 = m + 3 + col * (bw + 2.5)
            x1 = x0 + bw
        y1 = y - 2.2 - row * (small + bh + 2.4) - small - 0.9
        y0 = y1 - bh
        _text(ink, str(cap), face, small * pp, x0 * pp, (y1 + 0.8) * pp, 'left', tracking=0.06)
        box = _rrect(x0 * pp, y0 * pp, x1 * pp, y1 * pp, 0.5 * pp)
        _draw(ink, np.vstack([_loop(box), _loop(_rrect(x0 * pp + line, y0 * pp + line, x1 * pp - line, y1 * pp - line, 0.5 * pp))]))
        tw = len(str(val)) * stamp * 0.95
        cx = x0 + 1.5 + rng.random() * max(0.0, (x1 - x0) - tw - 3)
        for i, ch in enumerate(str(val)):
            one = np.zeros((h, w), np.float32)
            _text(one, ch, 'sans-regular', stamp * pp, (cx + i * stamp * 0.95) * pp, (y0 + (bh - stamp) / 2) * pp, 'left',
                  pitch=stamp * 0.95 * pp, rng=rng, wobble=(0.05, 0.05, 2.6))
            struck = np.maximum(struck, _round(one, 0.05 * stamp * pp) * (0.55 + 0.45 * rng.random()))
    if reverse:
        ink = 1 - ink
    dent = _blur(struck, max(0.7, 0.035 * stamp * pp))            # a punch cuts a V: no flat bottom
    rim = np.clip(_blur(struck, 0.10 * stamp * pp) * 1.5 - dent, 0, 1)
    paint_cov = ink * (1 - np.clip(dent * 1.8, 0, 1))
    if not reverse:
        paint_cov = np.maximum(paint_cov, 0.6 * np.clip(dent * 1.5, 0, 1))      # dirt and oxide settle in the cut
    if wear > 0:                                     # scratches that go through the paint, and worn patches at the edges
        scr = np.zeros((h, w), np.float32)
        for _ in range(int(3 + 14 * wear)):
            a, L = rng.random() * math.pi, (0.05 + 0.3 * rng.random()) * w
            x0, y0 = rng.random() * w, rng.random() * h
            _stroke(scr, [(x0, y0), (x0 + L * math.cos(a), y0 + L * math.sin(a))], 0.35 + 0.4 * rng.random(), gain=0.3 + 0.6 * rng.random())
        edge = np.minimum.outer(np.minimum(np.arange(h), h - 1 - np.arange(h)), np.minimum(np.arange(w), w - 1 - np.arange(w))) / (1.5 * pp)
        rub = np.clip((_noise(h, w, 2.5 * pp, rng, 3) - 0.45 - 0.5 * np.clip(edge, 0, 1) + 0.35 * wear) * 5, 0, 1) * wear
        paint_cov = paint_cov * (1 - scr) * (1 - 0.8 * rub)
    else:
        scr = 0.0
    streaks = np.clip(_noise(h, w, 0.12 * pp, rng, 2, stretch=70) * 0.8 + 0.25 * rng.random((h, w)).astype(np.float32) * 0.4 + 0.5 * np.asarray(scr), 0, 1)
    color, rough = _METALS[metal] if isinstance(metal, str) else (tuple(metal), 0.3)
    img = _image('plate', _sheet(paint_cov, np.clip(0.5 - 0.5 * dent + 0.4 * rim, 0, 1), streaks))
    plate = _object(_name(name, 'placard', lines[0]), _slab('PN_placard', w_mm, h_mm, 0.9, 1.6, _mat_plate(img, color, paint, 0.22, rough), 0.14), **place)
    if rivets:
        prof = [(0.0, 0.0), (1.55e-3, 0.0), (1.5e-3, 0.25e-3), (1.2e-3, 0.62e-3), (0.7e-3, 0.86e-3), (0.0, 0.94e-3)]
        v, f = _lathe(prof, 20)
        rm = _mesh('PN_rivet', v, f, smooth=True, mats=[_mat_plain('rivet', (0.62, 0.62, 0.64), 0.35, 1.0)])
        spots = [(-1, -1), (1, -1), (1, 1), (-1, 1)] if rivets >= 4 else [(-1, 0), (1, 0)]
        for i, (sx, sy) in enumerate(spots):
            _object('%s.rivet%d' % (plate.name, i), rm, at=(sx * (w_mm / 2 - 3.0) / 1000, sy * (h_mm / 2 - 3.0) / 1000 if sy else 0.0, 0.0009), parent=plate)
    return _note(plate, kind='placard', text=lines, stamped=stamped, cap_mm=small, size_mm=[w_mm, h_mm], ppmm=round(pp, 3))


def _paint(rgb, cov, color):
    """Lay a colour (as stored: sRGB numbers) over a colour picture (h, w, 3) where cov says."""
    c = cov[..., None]
    rgb *= 1 - c
    rgb += c * np.asarray(color, np.float32)[None, None, :]


def _symbol(rgb, kind, x0, y0, s):
    """Paint a warning or information sign of size s texels with its lower left corner at (x0, y0). Kinds: 'warning'
    (a triangle with !), 'voltage' (a triangle with a flash), 'hot' (a triangle with rising heat), 'mandatory' (a
    blue disc with !), 'no' (a red ring with a bar), 'earth', 'power', 'arrow'. Drawn here: nobody's artwork."""
    h, w = rgb.shape[:2]
    black, yellow, white = _srgb((0.02, 0.02, 0.02)), _srgb((0.95, 0.62, 0.02)), _srgb((0.9, 0.9, 0.88))

    def region(pts_list, rnd=0.0):
        cov = np.zeros((h, w), np.float32)
        _draw(cov, np.vstack([_loop(np.asarray(p) * s + [x0, y0]) for p in pts_list]))
        return _round(cov, rnd * s) if rnd else cov

    def lines(strokes, rad):
        cov = np.zeros((h, w), np.float32)
        for p in strokes:
            _stroke(cov, np.asarray(p) * s + [x0, y0], rad * s)
        return cov

    def bang(cy0, cy1, cd, col):
        _paint(rgb, region([[(0.5 - 0.058, cy1), (0.5 + 0.058, cy1), (0.5 + 0.036, cy0), (0.5 - 0.036, cy0)], _circle(0.5, cd, 0.052, 24)], 0.012), col)

    if kind in ('warning', 'voltage', 'hot'):
        tri = [(0.02, 0.07), (0.98, 0.07), (0.5, 0.90)]
        c = np.mean(tri, axis=0)
        _paint(rgb, region([tri], 0.045), black)
        _paint(rgb, region([[tuple(c + (np.array(p) - c) * 0.80) for p in tri]], 0.02), yellow)
        if kind == 'warning':
            bang(0.30, 0.64, 0.205, black)
        elif kind == 'voltage':
            _paint(rgb, region([[(0.56, 0.66), (0.40, 0.40), (0.49, 0.40), (0.42, 0.15), (0.62, 0.45), (0.52, 0.45), (0.62, 0.66)]]), black)
        else:
            waves = [[(0.5 + dx + 0.028 * math.sin(t * 9), 0.27 + 0.30 * t) for t in np.linspace(0, 1, 14)] for dx in (-0.12, 0.0, 0.12)]
            _paint(rgb, np.maximum(lines(waves, 0.018), lines([[(0.30, 0.20), (0.70, 0.20)]], 0.024)), black)
    elif kind == 'mandatory':
        _paint(rgb, region([_circle(0.5, 0.5, 0.48, 64)]), _srgb((0.0, 0.16, 0.55)))
        bang(0.36, 0.80, 0.24, white)
    elif kind == 'no':
        _paint(rgb, region([_circle(0.5, 0.5, 0.48, 64)]), white)
        _paint(rgb, region([_circle(0.5, 0.5, 0.48, 64), _circle(0.5, 0.5, 0.385, 64)]), _srgb((0.62, 0.03, 0.03)))
        _paint(rgb, lines([[(0.215, 0.785), (0.785, 0.215)]], 0.046), _srgb((0.62, 0.03, 0.03)))
    elif kind == 'earth':
        _paint(rgb, lines([[(0.5, 0.92), (0.5, 0.50)], [(0.14, 0.50), (0.86, 0.50)], [(0.27, 0.32), (0.73, 0.32)], [(0.40, 0.14), (0.60, 0.14)]], 0.035), black)
    elif kind == 'power':
        _paint(rgb, lines([_circle(0.5, 0.46, 0.34, 40, 125, 415), [(0.5, 0.95), (0.5, 0.50)]], 0.04), black)
    elif kind == 'arrow':
        _paint(rgb, region([[(0.05, 0.38), (0.55, 0.38), (0.55, 0.18), (0.95, 0.5), (0.55, 0.82), (0.55, 0.62), (0.05, 0.62)]]), black)
    else:
        raise ValueError('panels: no sign %r (warning, voltage, hot, mandatory, no, earth, power, arrow)' % (kind,))


def _barcode(rng, symbols=9):
    """The modules of a bar pattern with the rhythm of a real one (groups of three bars and three gaps, eleven
    modules a group, a start and a stop group) and random widths: 1 where a bar is. It decodes to nothing."""
    groups = [[2, 1, 1, 2, 3, 2]]
    for _ in range(symbols):
        g = [1] * 6
        left = 5
        while left:
            i = int(rng.integers(6))
            if g[i] < 4:
                g[i] += 1
                left -= 1
        groups.append(g)
    groups.append([2, 3, 3, 1, 1, 1, 2])
    out = []
    for g in groups:
        for i, n in enumerate(g):
            out += [1 - i % 2] * n
    return np.array(out, np.float32)


def _qr(rng, n=25):
    """A square pattern that looks like a matrix code (three corner marks, timing rows, one small mark) with random
    modules where the data would be: (n, n) of 0 / 1, row 0 at the top. It decodes to nothing."""
    g = (rng.random((n, n)) < 0.5).astype(np.float32)
    mark = np.ones((7, 7), np.float32)
    mark[1:6, 1:6] = 0
    mark[2:5, 2:5] = 1
    for r, c in ((0, 0), (0, n - 7), (n - 7, 0)):
        g[max(0, r - 1):r + 8, max(0, c - 1):c + 8] = 0
        g[r:r + 7, c:c + 7] = mark
    g[6, 8:n - 8] = g[8:n - 8, 6] = (np.arange(n - 16) % 2 == 0)
    small = np.ones((5, 5), np.float32)
    small[1:4, 1:4] = 0
    small[2, 2] = 1
    g[n - 9:n - 4, n - 9:n - 4] = small
    return g


def _blocks(a, h, w):
    """A small pattern (rows, cols) blown up to (h, w) with hard edges, its row 0 at the top."""
    r = np.minimum((np.arange(h) * a.shape[0] // h), a.shape[0] - 1)
    c = np.minimum((np.arange(w) * a.shape[1] // w), a.shape[1] - 1)
    return a[::-1][r][:, c]


def sticker(lines, size_mm=(60.0, 40.0), header=None, header_color=(0.95, 0.42, 0.02), ground=(0.86, 0.86, 0.83), ink=(0.02, 0.02, 0.02),
            symbol=None, code=None, round_=False, clear_mm=1.4, lift_mm=1.6, face='sans-bold', cap_mm=None, wear=0.25, seed=0,
            seen_m=0.3, name=None, **place):
    """A printed vinyl sticker: the print stops short of the cut, so a clear glossy rim runs round it; dust lies
    along the rim; one corner has come up a little and shows its back. lines: the words. header: a word on a
    coloured band across the top (CAUTION, NOTICE ...). symbol: a sign at the left (see _symbol). code: 'bar' or
    'qr': a pattern that looks like a code and encodes nothing, with a number under the bars. round_=True: a
    round sticker (size_mm[0] is its diameter). cap_mm: the size of the words (default: what fits)."""
    rng = np.random.default_rng([int(seed), 19])
    lines = [str(s) for s in lines]
    W, H = (size_mm[0], size_mm[0]) if round_ else size_mm
    px, py = clear_mm, clear_mm                                  # the print's margin inside the film
    body_w, body_h = W - 2 * px, H - 2 * py
    head_h = 0.27 * body_h if header else 0.0
    code_h = 0.24 * body_h if code == 'bar' else 0.0
    text_h = body_h - head_h - code_h
    sym = min(text_h * 0.82, body_w * 0.34) if symbol else 0.0
    qr = min(text_h * 0.86, body_w * 0.36) if code == 'qr' else 0.0
    text_w = body_w - (sym + 2.0 if sym else 0.0) - (qr + 2.0 if qr else 0.0) - 3.0
    if round_:
        text_w, text_h = body_w * 0.72, body_h * 0.62
    if cap_mm is None:                                           # the largest size at which every line fits
        cap_mm = min(text_h / (1.0 + 1.75 * (len(lines) - 1) + 1.0), 6.0)
        widest = max(measure(s, face, 1.0, 0.03)[0] for s in lines)
        cap_mm = max(0.9, min(cap_mm, text_w / widest))
    w, h, pp = _size_px(W, H, ppmm(cap_mm, seen_m))
    g, k = _srgb(ground), _srgb(ink)
    rgb = np.empty((h, w, 3), np.float32)
    rgb[...] = g[None, None, :] * (0.975 + 0.025 * _noise(h, w, 3 * pp, rng, 2))[..., None]
    film = np.zeros((h, w), np.float32)
    printed = np.zeros((h, w), np.float32)
    if round_:
        _draw(film, _loop(_circle(w / 2, h / 2, w / 2 - 1, 96)))
        _draw(printed, _loop(_circle(w / 2, h / 2, w / 2 - px * pp, 96)))
        ring = np.zeros((h, w), np.float32)
        _draw(ring, np.vstack([_loop(_circle(w / 2, h / 2, w / 2 - (px + 0.8) * pp, 96)), _loop(_circle(w / 2, h / 2, w / 2 - (px + 1.25) * pp, 96))]))
        _paint(rgb, ring, k)
    else:
        _draw(film, _loop(_rrect(1, 1, w - 1, h - 1, 2.2 * pp)))
        _draw(printed, _loop(_rrect(px * pp, py * pp, w - px * pp, h - py * pp, 1.2 * pp)))
    words = np.zeros((h, w), np.float32)
    top = h - py * pp
    if header:
        band = np.zeros((h, w), np.float32)
        band[int(top - head_h * pp):int(top) + 1, :] = 1
        _paint(rgb, band * printed, _srgb(header_color))
        hc = np.zeros((h, w), np.float32)
        hcap = min(head_h * 0.52, body_w * 0.9 / max(1e-6, measure(header, face, 1.0, 0.08)[0]))
        _text(hc, str(header), face, hcap * pp, w / 2, top - (head_h + hcap) / 2 * pp, tracking=0.08)
        _paint(rgb, hc, k)
    x_text = px * pp + (sym + 2.0) * pp if sym else px * pp + 1.5 * pp
    area_w = text_w * pp
    y_mid = (py + code_h + text_h / 2) * pp if not round_ else h / 2
    if round_:
        x_text, area_w = (w - text_w * pp) / 2, text_w * pp
    block_h = cap_mm * (1 + 1.75 * (len(lines) - 1)) * pp
    for i, s in enumerate(lines):
        _text(words, s, face, cap_mm * pp, x_text + area_w / 2, y_mid + block_h / 2 - cap_mm * pp - i * 1.75 * cap_mm * pp, tracking=0.03)
    if sym:
        _symbol(rgb, symbol, px * pp + 1.4 * pp, y_mid - sym * pp / 2, sym * pp)
    if code == 'bar':
        bars = _barcode(rng)
        bw_px = min(body_w * 0.7 * pp, len(bars) * max(1.0, round(0.33 * pp)))
        bh_px = code_h * 0.58 * pp
        bx, by = int((w - bw_px) / 2), int((py + code_h * 0.36) * pp)
        patch = _blocks(bars[None, :], int(bh_px), int(bw_px))
        _put(words, patch, bx, by)
        _text(words, '%012d' % rng.integers(10 ** 11, 10 ** 12 - 1), 'mono', code_h * 0.2 * pp, w / 2, (py + code_h * 0.08) * pp, tracking=0.25)
    if code == 'qr':
        side = int(qr * pp)
        _put(words, _blocks(_qr(rng), side, side), int(w - px * pp - (qr + 1.6) * pp), int(y_mid - side / 2))
    _paint(rgb, words * (0.94 + 0.06 * _noise(h, w, 2, rng)), k)
    if wear > 0:                                                 # sun and hands: the print fades in patches, fine scratches
        fade = np.clip((_noise(h, w, 6 * pp, rng, 3) - 0.5) * 2.2, 0, 1) * wear * 0.5
        rgb += (1 - rgb) * fade[..., None] * 0.6
        scr = np.zeros((h, w), np.float32)
        for _ in range(int(10 * wear)):
            a, L = rng.random() * math.pi, (0.05 + 0.25 * rng.random()) * w
            x0, y0 = rng.random() * w, rng.random() * h
            _stroke(scr, [(x0, y0), (x0 + L * math.cos(a), y0 + L * math.sin(a))], 0.3 + 0.3 * rng.random(), gain=0.25 + 0.3 * rng.random())
        rgb += (1 - rgb) * scr[..., None] * 0.5
    rim = film * (1 - _grow(film, -0.1 * pp))                    # dust that gathers along the cut edge
    dust = np.clip(rim * (0.1 + 0.5 * _noise(h, w, 1.5 * pp, rng, 2)), 0, 1) * min(1.0, 0.3 + wear)
    alpha = np.maximum(printed, 0.06 * film)
    _paint(rgb, dust * (1 - printed), _srgb((0.12, 0.11, 0.10)))
    alpha = np.clip(np.maximum(alpha, dust * 0.8) * film, 0, 1)
    img = _image('sticker', np.dstack([rgb, alpha]), srgb=True)
    corner = int(rng.integers(4))
    cu, cv = corner % 2, corner // 2
    reach = 0.33 * min(W, H)

    def z(u, v):                                                 # one corner peeled up along a diagonal fold
        d = (abs(u - cu) * W + abs(v - cv) * H) / reach
        t = max(0.0, 1.0 - d)
        return 0.07 + lift_mm * t * t * (3 - 2 * t)
    mesh = _grid('PN_sticker', W, H, max(8, int(W / 2.5)), max(8, int(H / 2.5)), z, _mat_print(img, 0.22, film=True, back=(0.70, 0.70, 0.66), coat=0.6))
    ob = _object(_name(name, 'sticker', header or lines[0]), mesh, **place)
    return _note(ob, kind='sticker', text=lines, header=header, cap_mm=round(cap_mm, 3), size_mm=[W, H], ppmm=round(pp, 3))


_BRIDGED = set('ABDOPQR0469@&%#8abdegopq')


def stencil(text, cap_mm=40.0, paint=(0.80, 0.78, 0.72), face='sans-bold', overspray=0.5, bridge=0.085, wear=0.2, seed=0,
            seen_m=1.0, name=None, **place):
    """Letters sprayed through a stencil card: bridges that hold the islands of A, B, O, 4 ... in the card, edges
    that are soft where the card stood off the surface, paint of uneven thickness, a mist of droplets round the
    letters and a faint frame of it outside the card's edge. A decal."""
    rng = np.random.default_rng([int(seed), 23])
    text = str(text)
    pp0 = ppmm(cap_mm, seen_m)
    tw, th = measure(text, face, cap_mm, 0.10)
    card_m, out_m = 0.55 * cap_mm, 0.6 * cap_mm
    w_mm, h_mm = tw + 2 * (card_m + out_m), th + 2 * (card_m + out_m)
    w, h, pp = _size_px(w_mm, h_mm, pp0)
    cap = cap_mm * pp
    cov = np.zeros((h, w), np.float32)
    F = face_of(face)
    em = cap / F.cap_em
    x = (card_m + out_m) * pp
    y = x + (th - cap_mm) * pp
    for ch in text:
        if ch == '\n':
            x = (card_m + out_m) * pp
            y -= 1.7 * cap
            continue
        adv = F.adv(ch) * em
        if not ch.isspace():
            one = np.zeros((h, w), np.float32)
            e, _ = _text_edges(ch, face, cap)
            _draw(one, e + np.array([x, y, x, y]))
            if ch in _BRIDGED:                                   # a bridge through the middle of the letter keeps its island in the card
                cx = x + (e[:, [0, 2]].min() + e[:, [0, 2]].max()) / 2
                b = bridge * cap / 2
                one[:, max(0, int(cx - b)):int(cx + b) + 1] = 0
            cov = np.maximum(cov, one)
        x += adv + 0.10 * em
    soft = 0.006 * cap
    loose = np.clip((_noise(h, w, 1.2 * cap, rng, 2) - 0.55) * 4, 0, 1)        # where the card lifted: the spray crept under it
    edge = _blur(cov, soft) * (1 - loose) + _blur(cov, soft * 5) * loose
    thick = 0.72 + 0.28 * _noise(h, w, 0.8 * cap, rng, 3)
    fine = rng.random((h, w)).astype(np.float32)
    body = np.clip(edge * thick * 1.25 - 0.18 * fine * (1 - edge), 0, 1)
    card = np.zeros((h, w), np.float32)
    _draw(card, _loop(_rrect(out_m * pp, out_m * pp, w - out_m * pp, h - out_m * pp, 0.05 * cap)))
    mist_in = _blur(cov, 0.05 * cap) * 0.5 * overspray * card * loose
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.maximum(np.maximum(out_m * pp - xx, xx - (w - out_m * pp)), np.maximum(out_m * pp - yy, yy - (h - out_m * pp)))
    mist_out = np.where(dist > 0, np.exp(-np.maximum(dist, 0) / (0.16 * cap)), 0) * 0.11 * overspray * np.clip(_noise(h, w, 1.5 * cap, rng, 2) * 2.2 - 0.6, 0, 1)
    drops = (fine < (mist_in * (1 - cov) + mist_out)).astype(np.float32)
    drops = np.clip(_blur(drops, max(0.5, 0.0025 * cap)) * 2.0, 0, 1)
    out = np.maximum(body, drops * 0.8)
    if wear > 0:
        out = out * (1 - wear * 0.8 * np.clip((_noise(h, w, 0.5 * cap, rng, 4) - 0.55) * 5, 0, 1))
    ob = _object(_name(name, 'stencil', text), _quad('PN_stencil', w_mm, h_mm, _mat_ink(_image('stencil', _sheet(out)), paint, 0.62, 0.02)),
                 lift=3e-5, **place)
    return _note(ob, kind='stencil', text=text, cap_mm=cap_mm, size_mm=[round(w_mm, 3), round(h_mm, 3)], ppmm=round(pp, 3))


_TAPES = {'masking': (0.78, 0.66, 0.42), 'white': (0.82, 0.82, 0.78), 'blue': (0.10, 0.22, 0.52), 'yellow': (0.85, 0.66, 0.05), 'grey': (0.42, 0.43, 0.44)}


def handwriting(text, tape_mm=(70.0, 19.0), tape='masking', ink=(0.015, 0.015, 0.02), cap_mm=None, pen_mm=1.1, overrun=True,
                loose=1.0, seed=0, seen_m=0.3, name=None, **place):
    """Words written with a marker on a strip of tape torn off a roll: block capitals from a stroke model (each
    letter a little different in size, lean and height, the line wandering, the pen pressing harder where a
    stroke starts). overrun=True: the words were a little too long and the last stroke runs off the tape onto
    the surface. tape: 'masking', 'white', 'blue', 'yellow', 'grey', a colour, or None (written straight on the
    surface). Returns the tape (the ink beside it is its child), or the ink decal when there is no tape."""
    rng = np.random.default_rng([int(seed), 29])
    text = str(text)
    L, Wd = tape_mm
    cap_mm = cap_mm or 0.48 * Wd
    _, natural = _hand_strokes(text, 1.0, np.random.default_rng([int(seed), 31]), loose=loose)
    room = L - 0.9 * cap_mm + (0.35 * cap_mm if overrun else -0.6 * cap_mm)
    cap_mm = min(cap_mm, room / max(natural, 1e-6))
    m = 1.0 * cap_mm + 2.0                                       # the sheet reaches beyond the tape, for ink that left it
    w_mm, h_mm = L + 2 * m, Wd + 2 * m
    w, h, pp = _size_px(w_mm, h_mm, ppmm(cap_mm, seen_m))
    strokes, width = _hand_strokes(text, cap_mm * pp, np.random.default_rng([int(seed), 31]), loose=loose)
    inkm = np.zeros((h, w), np.float32)
    x0 = (m + 0.6 * cap_mm) * pp
    if overrun and tape is not None and strokes:
        # Align the ink, not the advance (which includes trailing space), to the torn end.
        last = max(pts[:, 0].max() for pts, _ in strokes)
        x0 = (m + L + 0.15 * cap_mm) * pp - last
    y0 = (m + (Wd - cap_mm) / 2 + rng.normal(0, 0.03) * Wd) * pp
    tilt = rng.normal(0, 0.012)
    for pts, press in strokes:
        p = pts.copy()
        p[:, 1] += y0 + p[:, 0] * tilt
        p[:, 0] += x0
        one = np.zeros((h, w), np.float32)
        _stroke(one, p, pen_mm * pp / 2 * press, soft=1.2)
        inkm = 1 - (1 - inkm) * (1 - one * (0.80 + 0.2 * rng.random()))      # strokes that cross lie darker
    inkm = np.clip(inkm * (0.88 + 0.12 * _noise(h, w, 2, rng)), 0, 1)
    tape_mask = np.zeros((h, w), np.float32)
    if tape is not None:
        col = np.arange(w)
        row = np.arange(h)[:, None]
        tear = lambda: (np.cumsum(rng.normal(0, 0.35, h)) * 0.5 + rng.normal(0, 0.4, h) + 2.2 * np.sin(np.arange(h) / (0.9 * pp) + rng.random() * 6)) * 0.12 * pp  # noqa: E731
        left, right = m * pp + tear() - tear().mean(), (m + L) * pp + tear()
        tape_mask = (np.clip(col[None, :] - left[:, None] + 0.5, 0, 1) * np.clip(right[:, None] - col[None, :] + 0.5, 0, 1) *
                     np.clip(row - m * pp + 0.5, 0, 1) * np.clip((m + Wd) * pp - row + 0.5, 0, 1)).astype(np.float32)
    decal = None
    off = inkm * (1 - tape_mask) * (0.72 + 0.28 * _noise(h, w, 0.3 * pp + 2, rng, 2))        # on the bare surface the ink takes less well
    if float(off.max()) > 0.05:
        decal = _quad('PN_hand_ink', w_mm, h_mm, _mat_ink(_image('hand', _sheet(off)), ink, 0.45, 0.003))
    if tape is None:
        if decal is None:
            raise ValueError('panels.handwriting: nothing was written')
        ob = _object(_name(name, 'hand', text), decal, lift=3e-5, **place)
    else:
        base = _srgb(_TAPES[tape] if isinstance(tape, str) else tape)
        fibre = 0.94 + 0.06 * _noise(h, w, 0.25 * pp, rng, 3, stretch=5) - 0.05 * np.clip((_noise(h, w, 4 * pp, rng, 2) - 0.6) * 4, 0, 1)
        rgb = base[None, None, :] * fibre[..., None]
        edge_dark = 1 - 0.18 * (tape_mask * (1 - _grow(tape_mask, -0.25 * pp)))            # the cut edges pick up dirt
        rgb = rgb * edge_dark[..., None]
        _paint(rgb, inkm * 0.96, _srgb(ink))
        img = _image('tape', np.dstack([rgb, tape_mask]), srgb=True)
        ob = _object(_name(name, 'hand', text), _quad('PN_hand_tape', w_mm, h_mm, _mat_print(img, 0.7, crepe_mm=0.05, aspect=w_mm / h_mm)), lift=1.2e-4, **place)
        if decal is not None:
            _object(ob.name + '.ink', decal, at=(0, 0, -9e-5), parent=ob)
    return _note(ob, kind='handwriting', text=text, cap_mm=round(cap_mm, 3), size_mm=[round(w_mm, 3), round(h_mm, 3)], ppmm=round(pp, 3))


# ====================================================================== read-outs: data, time, keys
def _is_pair(x):
    return (isinstance(x, (tuple, list)) and len(x) in (2, 3) and isinstance(x[1], (int, float, np.integer, np.floating))
            and hasattr(x[0], '__len__') and not isinstance(x[0], str))


def _source(src, data=None):
    """One channel as (values (N,), steps per second or None for a constant, second of step 0). src: (values, rate),
    (values, rate, t0), {'values':, 'rate':, 't0':}, a number, or the name of a channel of `data` (what
    kit/channels.load returns)."""
    data = _folder(data)
    if isinstance(src, str):
        if data is None:
            raise ValueError('panels: the channel %r is a name: give data=channels.load(folder) with it' % src)
        name, col = (src[:src.rindex('[')], int(src[src.rindex('[') + 1:-1])) if src.endswith(']') and '[' in src else (src, None)
        v, rate, t0 = np.asarray(data[name], np.float64), float(data.rate), float(data.t0)
        if col is not None:                          # one column of a channel with several (a pose, a vector)
            if v.ndim != 2 or not 0 <= col < v.shape[1]:
                raise ValueError('panels: the channel %r has the shape %s: there is no %s' % (name, v.shape, src))
            v = v[:, col]
    elif isinstance(src, dict):
        v, rate, t0 = src['values'], float(src['rate']), float(src.get('t0', 0.0))
    elif isinstance(src, (int, float, np.integer, np.floating)):
        if not math.isfinite(src):
            raise ValueError('panels needs a finite reading')
        return np.array([float(src)]), None, 0.0
    elif _is_pair(src):
        v, rate, t0 = src[0], float(src[1]), float(src[2]) if len(src) == 3 else 0.0
    else:
        raise ValueError('panels: a channel is (values, rate), (values, rate, t0), a dict of those, a number, or a name with data=; got %r' % (type(src),))
    v = np.asarray(v, np.float64)
    if v.ndim != 1 or len(v) < 2 or not rate > 0:
        raise ValueError('panels: a channel for a read-out is one number per step, (N,) with N of 2 or more and a rate; got shape %s, rate %r' % (v.shape, rate))
    if not math.isfinite(rate) or not math.isfinite(t0) or not np.isfinite(v).all():
        raise ValueError('panels needs a finite rate, start time and readings')
    return v, rate, t0


def _sources(channels, data=None):
    """The channels a read-out was given, as (those in order, those by name)."""
    if channels is None:
        return [], {}
    if isinstance(channels, dict) and not ('values' in channels and 'rate' in channels):
        named = {str(k): _source(v, data) for k, v in channels.items()}
        return list(named.values()), named
    if isinstance(channels, (list, tuple)) and not _is_pair(channels):
        pos = [_source(c, data) for c in channels]
        return pos, {c: s for c, s in zip(channels, pos) if isinstance(c, str)}
    one = _source(channels, data)
    return [one], ({channels: one} if isinstance(channels, str) else {})


def _steps(src, t):
    """How many steps into a channel the seconds t are. A moment that only round-off separates from a step is
    that step: (frames_before + f - 1) / fps is seldom exact, and a threshold must not flip on its last bit."""
    v, rate, t0 = src
    t = np.asarray(t, np.float64)
    x = (t - t0) * rate
    near = np.rint(x)
    eps = 8 * np.finfo(np.float64).eps * np.maximum(1, (np.abs(t) + abs(t0)) * rate)
    return np.where(np.abs(x - near) <= eps, near, x)


def _sample(src, t, hold=False):
    """The channel at seconds t (an array) on the scene's clock. hold: the last step at or before t, as an
    instrument that takes readings shows it (a stepped channel never shows a value it did not hold); else a
    straight line between two steps, as kit/channels.at. Outside the data it is an error, never a guess."""
    v, rate, t0 = src
    t = np.asarray(t, np.float64)
    if rate is None:
        return np.full(t.shape, v[0])
    x = _steps(src, t)
    if x.size and (not np.isfinite(x).all() or x.min() < 0 or x.max() > len(v) - 1):
        raise ValueError('panels: the read-out needs the channel from %.4f s to %.4f s; the data covers %.4f s to %.4f s' % (
            t.min(), t.max(), t0, t0 + (len(v) - 1) / rate))
    if hold:
        return v[np.floor(x).astype(np.int64)]
    i = np.minimum(x.astype(np.int64), len(v) - 2)
    f = x - i
    return v[i] * (1 - f) + v[i + 1] * f


SHOT_MAX, HANDLE_MAX = 999, 48        # the longest shot and the longest handle the harness takes
_SHUTTER = {'CENTER': (-0.5, 0.5), 'START': (0.0, 1.0), 'END': (-1.0, 0.0)}      # when it is open, in shutters, round a frame's moment


class _Clock(tuple):
    """What a bake must know about time. It unpacks as (the frames to key, their seconds on the scene's clock,
    frames per second) and carries: shutter (the share of a frame it is open), position (CENTER, START or END),
    before and first (frame `first` of this shot is second before / fps), need (the frames the caller said must
    be right, or None) and cover (the seconds all the channels cover, or None when none of them changes)."""

    def __new__(cls, frames, t, fps, **more):
        self = super().__new__(cls, (frames, t, fps))
        self.__dict__.update(more)
        return self

    def note(self, shutter=True):
        """What goes into the file about the bake (read_back, stale and settle read it there)."""
        f = self[0]
        return dict(frames=[int(f[0]), int(f[-1])] if self.cover else None, need=list(self.need) if self.need else None, fps=self[2],
                    before=self.before, first=self.first, shutter=round(self.shutter, 6) if shutter else None,
                    position=self.position if shutter else None)

    def seconds(self, f):
        return (self.before + np.asarray(f, np.float64) - self.first) / self[2]


def _cover(srcs):
    """The seconds every one of these channels covers, (from, to); None when none of them changes."""
    live = [(t0, t0 + (len(v) - 1) / rate) for v, rate, t0 in srcs if rate is not None]
    return (max(a for a, _ in live), min(b for _, b in live)) if live else None


def _clock(srcs, frames=None, fps=None, frames_before=0, first_frame=1, shot=None, handle=None, shutter=None, position=None):
    """The time of a bake (a _Clock) for these channels. shot: what kit/channels.shot(out, sid) gives (frames,
    before, fps, handle): the shot's frames and its handles must then be covered. frames=(first, last): these
    must be covered. Neither: every frame the data covers, as far as a shot with handles can reach from
    first_frame; so a thing made before its shot is known is right on whatever frames the shot then has, and
    the scene's own range when it was made plays no part. A frame the data does not cover is never baked."""
    import bpy
    sc = bpy.context.scene
    need = None
    if shot is not None:
        h = int(shot.get('handle', 0) if handle is None else handle)
        frames_before, first_frame, fps = shot['before'], 1, shot.get('fps', fps)
        need = (1 - h, int(shot['frames']) + h)
    if frames is not None:
        need = tuple(frames)
        if len(need) != 2 or need[0] > need[1] or int(need[0]) != need[0] or int(need[1]) != need[1]:
            raise ValueError('panels: frames=(first, last), whole frames; got %r' % (frames,))
        need = (int(need[0]), int(need[1]))
    fps = float(sc.render.fps / sc.render.fps_base if fps is None else fps)
    if not math.isfinite(fps) or fps <= 0 or int(frames_before) != frames_before or int(first_frame) != first_frame:
        raise ValueError('panels needs a positive frame rate and whole numbers of frames; got fps %r, frames_before %r, first_frame %r' % (
            fps, frames_before, first_frame))
    before, first = int(frames_before), int(first_frame)
    sh = float(shutter) if shutter is not None else (float(sc.render.motion_blur_shutter) if sc.render.use_motion_blur else 0.0)
    position = position or sc.render.motion_blur_position
    if not math.isfinite(sh) or sh < 0 or position not in _SHUTTER:
        raise ValueError('panels: shutter is a share of a frame, 0 or more, and position CENTER, START or END; got %r, %r' % (sh, position))
    cover = _cover(srcs)
    lo, hi = need or (first - HANDLE_MAX - 1, first + SHOT_MAX + HANDLE_MAX)
    f = np.arange(lo, hi + 1)
    t = (before + f - first) / fps
    if cover is not None:
        ok = np.ones(len(f), bool)
        for s in srcs:
            if s[1] is not None:
                x = _steps(s, t)
                ok &= (x >= 0) & (x <= len(s[0]) - 1)
        if need is not None and not ok.all():
            bad = f[~ok]
            raise ValueError('panels: frames %d to %d must be right, but the data covers %.4f s to %.4f s and frame %d is second %.4f '
                             '(frame f of a shot with %d frames before it is second (%d + f - %d) / %g)' % (
                                 need[0], need[1], cover[0], cover[1], bad[0], t[~ok][0], before, before, first, fps))
        if not ok.any():
            raise ValueError('panels: the data covers %.4f s to %.4f s, which is no frame of a shot with %d frames before it at %g frames '
                             'a second (frames %d to %d are seconds %.4f to %.4f)' % (cover[0], cover[1], before, fps, lo, hi, t[0], t[-1]))
        f, t = f[ok], t[ok]
    return _Clock(f, t, fps, shutter=sh, position=position, before=before, first=first, need=need, cover=cover)


def _latch(src, t, refresh_hz, hold=True):
    """The channel as a read-out sees it at seconds t. refresh_hz: it takes a reading at whole multiples of
    1 / refresh_hz of the scene's clock and shows it until the next; where the data begins after that moment its
    first reading is the first step of the data (it was switched on then). 0: the reading of the moment itself."""
    if not refresh_hz or src[1] is None:
        return _sample(src, t, hold)
    if not math.isfinite(refresh_hz) or refresh_hz < 0:
        raise ValueError('panels needs a finite nonnegative refresh rate')
    t = np.asarray(t, np.float64)
    _sample(src, t, hold)                            # holding a reading must not hide a channel that ends before the moment
    return _sample(src, np.maximum(np.floor(t * refresh_hz + 1e-6) / refresh_hz, src[2]), hold)


def _open(clock):
    """When the shutter is open for each frame: (from, to) in seconds, cut to what the data covers."""
    frames, t, fps = clock
    a, b = _SHUTTER[clock.position]
    e0, e1 = t + a * clock.shutter / fps, t + b * clock.shutter / fps
    if clock.cover is not None:
        e0, e1 = np.clip(e0, *clock.cover), np.clip(e1, *clock.cover)
    return e0, e1


def _pieces(clock, cuts):
    """Each frame's open time cut where something can change. cuts: [(rate, phase)]: at (k + phase) / rate
    seconds. Returns (the frame's place, a moment inside the piece, its share of the open time), one row a piece."""
    frames, t, fps = clock
    e0, e1 = _open(clock)
    fi, mid, share = [], [], []
    for i in range(len(t)):
        a, b = float(e0[i]), float(e1[i])
        if b - a < 1e-12:
            continue
        edges = {a, b}
        for rate, phase in cuts:
            for k in range(int(math.floor(a * rate - phase + 1e-9)) + 1, int(math.ceil(b * rate - phase - 1e-9))):
                edges.add((k + phase) / rate)
        edges = sorted(edges)
        for u, v in zip(edges[:-1], edges[1:]):
            fi.append(i), mid.append((u + v) / 2), share.append((v - u) / (b - a))
    return np.array(fi, np.int64), np.array(mid, np.float64), np.array(share, np.float64)


def _cuts(clock, refresh_hz, *srcs):
    """Where a read-out's cells can change: at its refreshes; with none of its own, half-way between two frames
    (it shows each frame's own reading from half a frame before to half a frame after)."""
    return [(float(refresh_hz), 0.0)] if refresh_hz else [(clock[2], 0.5)]


def _moment(clock, refresh_hz, t):
    """The moment whose reading a read-out shows at seconds t (see _cuts); _latch then takes it."""
    if refresh_hz:
        return t
    fps = clock[2]
    m = np.floor(np.asarray(t, np.float64) * fps + 0.5 + 1e-6) / fps
    return m if clock.cover is None else np.clip(m, *clock.cover)


def _over_shutter(clock, cuts, codes_at):
    """What cells that change at once show while the shutter is open. codes_at(seconds) gives the glyph of every
    cell at those moments, (len, cells) whole numbers. Per frame and cell: the glyph at the frame's own moment,
    the other glyph that stood longest in the open time, and the first one's share of the time the two had
    (1.0 where nothing else stood). Also returns the largest share of an open time that fell to a third glyph,
    which the picture cannot show."""
    frames, t, fps = clock
    now = np.asarray(codes_at(t))
    was, mix, lost = now.astype(np.float32), np.ones(now.shape, np.float32), 0.0
    now = was.copy()
    if clock.shutter <= 0:
        return now, was, mix, lost
    fi, mid, share = _pieces(clock, cuts)
    if not len(fi):
        return now, was, mix, lost
    pc = np.asarray(codes_at(mid)).astype(np.float32)
    for i in np.unique(fi[(pc != now[fi]).any(1)]):
        rows = np.nonzero(fi == i)[0]
        for j in range(now.shape[1]):
            d = {}
            for r in rows:
                d[float(pc[r, j])] = d.get(float(pc[r, j]), 0.0) + float(share[r])
            g = float(now[i, j])
            if d.get(g, 0.0) < 1e-9:                 # the frame's own moment is the very end of its open time: show what stood
                g = max(d, key=d.get)
                now[i, j] = was[i, j] = g
            rest = {k: s for k, s in d.items() if k != g}
            if rest:
                o = max(rest, key=rest.get)
                was[i, j], mix[i, j] = o, d[g] / (d[g] + rest[o])
                lost = max(lost, sum(rest.values()) - rest[o])
    return now, was, mix, lost


def _history(clock, seconds, per=4):
    """Sub-frames from `seconds` before the first frame (as far as the data reaches) to half a frame after the
    last, on a grid that is the same for every shot of a scene (whole multiples of 1 / (fps * per) of its clock):
    a thing with a past (a needle on a spring, a filament, a crystal) is then the same on a frame whichever shot
    baked it. Returns (the sub-frames, their seconds held inside the data, how many of them lie before the first
    frame's half-frame lead)."""
    frames, t, fps = clock
    lead = int(math.ceil(seconds * fps * per))
    if clock.cover is not None:
        lead = max(0, min(lead, int(math.floor((t[0] - 0.5 / fps - clock.cover[0]) * fps * per + 1e-9))))
    f = frames[0] - 0.5 + (np.arange(per * len(frames) + 1 + lead) - lead) / float(per)
    ts = t[0] + (f - frames[0]) / fps
    return f, (ts if clock.cover is None else np.clip(ts, *clock.cover)), lead


class _Reading(float):
    """Round only the field asking for integer presentation, even when a value is used twice."""

    def __format__(self, spec):
        if spec and spec[-1] in 'bcdoxX':
            return format(math.floor(self + 0.5), spec)
        return super().__format__(spec)


def _format(fmt, a, kw):
    """What a read-out says for these values. fmt: a format string ('{:5.1f}', '{:d}', 'P {p:4.0f} kPa') or a
    function of the values. A whole-number format gets the value rounded to the nearest whole number."""
    if callable(fmt):
        if kw:
            # Each named input appears in both collections. Bind once before
            # invoking the formatter so an exception in the formatter propagates.
            import inspect
            try:
                sig = inspect.signature(fmt)
            except (TypeError, ValueError):
                return str(fmt(*a))
            for args, names in [(a, kw), ([], kw), (a, {})]:
                if len(args) + len(names) < len(a):
                    continue
                try:
                    sig.bind(*args, **names)
                except TypeError:
                    continue
                return str(fmt(*args, **names))
        return str(fmt(*a, **kw))
    return fmt.format(*map(_Reading, a), **{k: _Reading(v) for k, v in kw.items()})


def _find_curve(owner, path, index=0):
    """The F-curve of owner.path[index] in the owner's own slot of its action, or None."""
    idb = owner.id_data
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return None
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return ad.action.fcurves.find(path, index=index)
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            fc = bag.fcurves.find(path, index=index) if bag is not None else None
            if fc is not None:
                return fc
    return None


def _keys(owner, path, index, frames, values, interp='CONSTANT', compact=True):
    """Write a curve in bulk: one key per frame given, keys that say nothing new left out. CONSTANT: a value holds
    until the next key (a read-out changes on a frame, not between two). LINEAR: straight lines (hands, drums).
    Returns the number of keys. A curve that never changes is not made: the property just holds the value."""
    import bpy
    f, v = np.asarray(frames, np.float32), np.asarray(values, np.float32)
    keep = np.ones(len(v), bool)
    if interp == 'CONSTANT':
        keep[1:] = v[1:] != v[:-1]
    elif compact and len(v) > 2:
        keep[1:-1] = (v[1:-1] != v[:-2]) | (v[1:-1] != v[2:])
    f, v = f[keep], v[keep]
    fc = _find_curve(owner, path, max(0, index))
    if len(f) < 2 and fc is None:
        return 0
    if fc is None:
        owner.keyframe_insert(path, index=index, frame=float(f[0]))
        fc = _find_curve(owner, path, max(0, index))
    pts = fc.keyframe_points
    pts.clear()
    pts.add(len(f))
    co = np.empty(2 * len(f), np.float32)
    co[0::2], co[1::2] = f, v
    pts.foreach_set('co', co)
    pts.foreach_set('interpolation', np.full(len(f), bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items[interp].value, np.int32))
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    fc.extrapolation = 'CONSTANT'
    fc.update()
    return len(f)


def _value(owner, path, index, frame):
    """What the file holds for owner.path[index] at a frame: its curve there, or the property where it has no curve."""
    fc = _find_curve(owner, path, max(0, index))
    if fc is not None and not fc.mute:
        return float(fc.evaluate(frame))
    v = owner.path_resolve(path)
    return float(v[index]) if index >= 0 and hasattr(v, '__len__') else float(v)


def _cell_keys(ob, frames, now, was=None, mix=None, level=None):
    """Key one cell of a read-out: its property pnv = (glyph now, glyph before, how far the change has gone, brightness)."""
    cols = [np.asarray(now, np.float32), np.asarray(now if was is None else was, np.float32),
            np.ones(len(now), np.float32) if mix is None else np.asarray(mix, np.float32),
            np.ones(len(now), np.float32) if level is None else np.asarray(level, np.float32)]
    ob['pnv'] = [float(c[0]) for c in cols]
    return sum(_keys(ob, '["pnv"]', i, frames, c, 'CONSTANT') for i, c in enumerate(cols))


def _fade(codes, tau_frames):
    """For a cell whose glyph changes slowly (liquid crystal): (glyph before, how far the change has gone) per frame.
    The change starts on the frame the glyph changes and follows 1 - exp(-frames / tau)."""
    n = len(codes)
    was, mix = np.array(codes, np.float32), np.ones(n, np.float32)
    if tau_frames <= 0:
        return was, mix
    steps = max(1, int(math.ceil(tau_frames * 4)))
    ramp = 1 - np.exp(-(np.arange(steps) + 1) / tau_frames)
    for i in np.nonzero(codes[1:] != codes[:-1])[0] + 1:
        j = min(n, i + steps)
        nxt = np.nonzero(codes[i + 1:j] != codes[i])[0]
        if len(nxt):
            j = i + 1 + int(nxt[0])
        was[i:j] = codes[i - 1]
        mix[i:j] = ramp[:j - i]
    return was, mix


# ---------------------------------------------------------------------- glyph atlases
_SEG = {' ': '', '0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg', '5': 'acdfg', '6': 'acdefg', '7': 'abc', '8': 'abcdefg',
        '9': 'abcdfg', '-': 'g', '_': 'd', '=': 'dg', 'A': 'abcefg', 'b': 'cdefg', 'C': 'adef', 'c': 'deg', 'd': 'bcdeg', 'E': 'adefg',
        'F': 'aefg', 'G': 'acdef', 'H': 'bcefg', 'h': 'cefg', 'I': 'ef', 'J': 'bcde', 'L': 'def', 'n': 'ceg', 'o': 'cdeg', 'P': 'abefg',
        'r': 'eg', 't': 'defg', 'U': 'bcdef', 'u': 'cde', 'y': 'bcdfg', '\u00b0': 'abfg', ':': '::'}
SEG_CHARS = ''.join(_SEG)                     # the place of a character in this string is its glyph number; + 64: with the point lit
_SEG_ALIAS = {'O': '0', 'S': '5', 'B': 'b', 'D': 'd', 'N': 'n', 'R': 'r', 'T': 't', 'Y': 'y', 'a': 'A', 'e': 'E', 'f': 'F', 'g': '9',
              'i': 'I', 'j': 'J', 'l': 'L', 'p': 'P', 's': '5', 'Z': '2', 'z': '2', 'O'.lower(): 'o'}
_FONT57 = ('000000000000005F00000007000700147F147F14242A7F2A12231308646236495522500005030000001C2241000041221C00'
           '14083E081408083E080800503000000808080808006060000020100804023E5149453E00427F400042615149462141454B31'
           '1814127F1027454545393C4A49493001710905033649494936064949291E0036360000005636000008142241001414141414'
           '00412214080201510906324979413E7E1111117E7F494949363E414141227F4141221C7F494949417F090909013E4149497A'
           '7F0808087F00417F41002040413F017F081422417F404040407F020C027F7F0408107F3E4141413E7F090909063E4151215E'
           '7F09192946464949493101017F01013F4040403F1F2040201F3F4038403F631408146307087008076151494543007F414100'
           '02040810200041417F0004020102044040404040000102040020545454787F484444383844444420384444487F3854545418'
           '087E0901020C5252523E7F0804047800447D40002040443D007F1028440000417F40007C041804787C080404783844444438'
           '7C14141408081414187C7C080404084854545420043F4440203C4040207C1C2040201C3C4030403C44281028440C5050503C'
           '4464544C44000836410000007F00000041360800080408100800060909067F7F7F7F7F08082A1C0804027F020410207F2010')
MATRIX_EXTRA = '\u00b0\u2588\u2192\u2191\u2193'       # after the 95 printable ASCII characters: degree, full block, arrows


def _font57():
    """The 5 x 7 dot patterns: (100, 7, 5) of 0 / 1, row 0 at the top. The classic dot-matrix letter shapes."""
    if 'f57' not in _faces:
        raw = bytes.fromhex(_FONT57.replace(' ', ''))
        if len(raw) != 500:
            raise AssertionError('the 5 x 7 table has %d bytes' % len(raw))
        cols = np.frombuffer(raw, np.uint8).reshape(100, 5)
        _faces['f57'] = ((cols[:, None, :] >> np.arange(7)[None, :, None]) & 1).astype(np.float32)
    return _faces['f57']


def _matrix_code(ch):
    o = ord(ch)
    if 32 <= o < 127:
        return o - 32
    if ch in MATRIX_EXTRA:
        return 95 + MATRIX_EXTRA.index(ch)
    raise ValueError('panels: a dot-matrix read-out has no %r (it has ASCII 32 to 126 and %s)' % (ch, MATRIX_EXTRA))


def _matrix_char(code):
    return chr(code + 32) if code < 95 else MATRIX_EXTRA[code - 95]


def _seg_code(ch):
    c = ch if ch in _SEG else _SEG_ALIAS.get(ch)
    if c is None:
        raise ValueError('panels: seven segments cannot show %r (they can show %s)' % (ch, SEG_CHARS))
    return SEG_CHARS.index(c)


def _seg_cells(s):
    """A string as the cells of a seven-segment read-out: a point lights in the cell of the character before it."""
    cells = []
    for ch in s:
        if ch == '.':
            if cells and cells[-1] < 64:
                cells[-1] += 64
            else:
                cells.append(64)
        else:
            cells.append(_seg_code(ch))
    return cells


def _seg_text(codes):
    return ''.join(SEG_CHARS[c % 64] + ('.' if c >= 64 else '') for c in codes)


def _seg_atlas(tile_h, slant_deg=8.0):
    """The glyphs of a seven-segment digit as one picture, 16 x 8 tiles: red the lit segments of the glyph, green
    all segments (what is seen of an unlit digit), blue the lit ones softened (light spreading in the plastic).
    Returns (picture array, tile width, tile height, columns, rows)."""
    th = int(tile_h) // 8 * 8
    tw = int(round(th * 0.664 / 8)) * 8
    hd = th / 1.34
    wd, t, g = 0.50 * hd, 0.118 * hd, 0.018 * hd
    ox, oy = (tw - wd) / 2 - 0.045 * hd, (th - hd) / 2
    k = math.tan(math.radians(slant_deg))

    def bar(x0, y0, x1, y1):
        """A segment from tip to tip, with pointed ends."""
        if y0 == y1:
            pts = [(x0 + g, y0), (x0 + g + t / 2, y0 + t / 2), (x1 - g - t / 2, y0 + t / 2), (x1 - g, y0), (x1 - g - t / 2, y0 - t / 2), (x0 + g + t / 2, y0 - t / 2)]
        else:
            pts = [(x0, y0 + g), (x0 + t / 2, y0 + g + t / 2), (x0 + t / 2, y1 - g - t / 2), (x0, y1 - g), (x0 - t / 2, y1 - g - t / 2), (x0 - t / 2, y0 + g + t / 2)]
        return [(ox + x + (y - hd / 2) * k, oy + y) for x, y in pts]
    L, R, B, M, T = t / 2, wd - t / 2, t / 2, hd / 2, hd - t / 2
    shapes = dict(a=bar(L, T, R, T), b=bar(R, M, R, T), c=bar(R, B, R, M), d=bar(L, B, R, B), e=bar(L, B, L, M), f=bar(L, M, L, T), g=bar(L, M, R, M))
    tiles = {}
    for name, pts in shapes.items():
        cov = np.zeros((th, tw), np.float32)
        _draw(cov, _loop(pts))
        tiles[name] = _round(cov, 0.012 * hd)
    dot = np.zeros((th, tw), np.float32)
    _draw(dot, _loop(_circle(ox + wd + 0.115 * hd - hd / 2 * k, oy + t / 2, 0.062 * hd, 24)))
    colon = np.zeros((th, tw), np.float32)
    for y in (0.32, 0.68):
        _draw(colon, _loop(_circle(ox + wd / 2 + (y - 0.5) * hd * k, oy + y * hd, 0.062 * hd, 24)))
    every = np.maximum.reduce(list(tiles.values()) + [dot])
    tiles['.'], tiles['::'] = dot, colon
    soft = {k: _blur(v, 0.028 * hd) for k, v in tiles.items()}      # each shape softened once: a glyph's glow is their sum
    atlas = np.zeros((8 * th, 16 * tw, 4), np.float32)
    atlas[..., 3] = 1
    for code in range(128):
        idx = code % 64
        pat = _SEG[SEG_CHARS[idx]] if idx < len(SEG_CHARS) else ''
        parts = (['::'] if pat == '::' else list(pat)) + (['.'] if code >= 64 else [])
        row, col = code // 16, code % 16
        y0 = (7 - row) * th
        atlas[y0:y0 + th, col * tw:(col + 1) * tw, 1] = every
        if parts:
            atlas[y0:y0 + th, col * tw:(col + 1) * tw, 0] = np.maximum.reduce([tiles[c] for c in parts])
            atlas[y0:y0 + th, col * tw:(col + 1) * tw, 2] = np.clip(sum(soft[c] for c in parts), 0, 1)
    return atlas, tw, th, 16, 8


def _matrix_atlas(dot_px=14, shape='round', rows=7):
    """The 5 x 7 glyphs as one picture, 16 x 7 tiles; a tile is 6 x 9 dot pitches (five dots and a gap; seven rows,
    a cursor row and a gap). shape: 'round' dots (lamps) or 'square' ones (liquid crystal). Channels as _seg_atlas;
    green shows every dot of the cell (rows: 7, or 8 with the cursor row)."""
    F = _font57()
    p = int(dot_px)
    tw, th = 6 * p, 9 * p
    one = np.zeros((p, p), np.float32)
    if shape == 'round':
        _draw(one, _loop(_circle(p / 2, p / 2, p * 0.40, 24)))
    else:
        _draw(one, _loop(_rrect(p * 0.06, p * 0.06, p * 0.94, p * 0.94, p * 0.08)))
    grid = np.zeros((9, 6), np.float32)
    grid[:rows, :5] = 1

    def tile(bits):                                  # bits (9, 6), row 0 at the top
        big = np.kron(bits[::-1], one)
        return np.roll(np.roll(big, p // 2, axis=1), -(p // 2), axis=0)      # half a gap all round
    every = tile(grid)
    atlas = np.zeros((7 * th, 16 * tw, 4), np.float32)
    atlas[..., 3] = 1
    for code in range(112):
        bits = np.zeros((9, 6), np.float32)
        if code < 100:
            bits[:7, :5] = F[code]
        lit = tile(bits)
        row, col = code // 16, code % 16
        y0 = (6 - row) * th
        atlas[y0:y0 + th, col * tw:(col + 1) * tw, 0] = lit
        atlas[y0:y0 + th, col * tw:(col + 1) * tw, 1] = every
        atlas[y0:y0 + th, col * tw:(col + 1) * tw, 2] = _blur(lit, 0.22 * p)
    return atlas, tw, th, 16, 7


# ---------------------------------------------------------------------- the parts every read-out has
_GLOW = {'red': (1.0, 0.035, 0.012), 'amber': (1.0, 0.36, 0.012), 'green': (0.10, 1.0, 0.06), 'blue': (0.03, 0.22, 1.0), 'white': (1.0, 0.93, 0.86),
         'vfd': (0.16, 1.0, 0.72), 'yellow': (1.0, 0.72, 0.03), 'cyan': (0.05, 0.75, 1.0), 'orange': (1.0, 0.22, 0.01)}


def _rgb(c):
    return tuple(_GLOW[c]) if isinstance(c, str) else tuple(c)


def _tile_uv(t, idx, cols, rows, uv):
    """Where tile number idx (a socket) of an atlas lies, for a cell's own uv."""
    row = t.math('FLOOR', t.math('DIVIDE', t.math('ADD', idx, 0.5), float(cols)))
    col = t.math('SUBTRACT', idx, t.math('MULTIPLY', row, float(cols)))
    s = t.node('ShaderNodeSeparateXYZ', {0: uv}).outputs
    u = t.math('DIVIDE', t.math('ADD', col, s[0]), float(cols))
    v = t.math('DIVIDE', t.math('ADD', t.math('SUBTRACT', float(rows - 1), row), s[1]), float(rows))
    return t.node('ShaderNodeCombineXYZ', {0: u, 1: v}).outputs[0]


def _cell_lit(t, img, cols, rows, interp='Linear'):
    """Nodes that read a cell's keyed property and its atlas: (lit 0..1, all-segments mask, glow 0..1)."""
    uv = t.node('ShaderNodeTexCoord').outputs['UV']
    at = t.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='pnv')
    v = t.node('ShaderNodeSeparateXYZ', {0: at.outputs['Vector']}).outputs
    now = t.sep(t.tex(img, _tile_uv(t, v[0], cols, rows, uv), interp, 'EXTEND').outputs['Color'])
    was = t.sep(t.tex(img, _tile_uv(t, v[1], cols, rows, uv), interp, 'EXTEND').outputs['Color'])
    lit = t.math('MULTIPLY', t.lerp(v[2], was[0], now[0]), at.outputs['Alpha'])
    glow = t.math('MULTIPLY', t.lerp(v[2], was[2], now[2]), at.outputs['Alpha'])
    return lit, now[1], glow


def _tft_structure(t, pitch_mm, cam=None):
    """What the picture elements of a colour screen do to its light: a black line between rows, and three stripes
    (red, green, blue) in every element. Seen only from near: it fades out where an element covers too few pixels
    of the frame (CAMERA, or the dict given), so nothing shimmers from far. Reads the cell's property pno = (x, y
    of its corner in screen pixels, its width and height in them)."""
    c = dict(CAMERA, **(cam or {}))
    uv = t.node('ShaderNodeSeparateXYZ', {0: t.node('ShaderNodeTexCoord').outputs['UV']}).outputs
    at = t.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='pno')
    o = t.node('ShaderNodeSeparateXYZ', {0: at.outputs['Vector']}).outputs
    px = t.math('ADD', o[0], t.math('MULTIPLY', uv[0], o[2]))
    py = t.math('ADD', o[1], t.math('MULTIPLY', uv[1], at.outputs['Alpha']))
    fx, fy = t.math('FRACT', px), t.math('FRACT', py)

    def band(v, a, b):
        return t.math('MULTIPLY', t.math('GREATER_THAN', v, a), t.math('LESS_THAN', v, b))
    row = band(fy, 0.08, 0.92)
    sub = t.math('MULTIPLY', fx, 3.0)
    k, fs = t.math('FLOOR', sub), t.math('FRACT', sub)
    col = t.math('MULTIPLY', t.math('MULTIPLY', band(fs, 0.14, 0.86), row), 3.0 / (0.72 * 0.84))
    stripes = t.node('ShaderNodeCombineXYZ', {0: t.math('MULTIPLY', t.math('LESS_THAN', k, 0.5), col), 1: t.math('MULTIPLY', band(k, 0.5, 1.5), col),
                                              2: t.math('MULTIPLY', t.math('GREATER_THAN', k, 1.5), col)}).outputs[0]
    grid = t.math('MULTIPLY', t.math('MULTIPLY', row, band(fx, 0.05, 0.95)), 1.0 / (0.84 * 0.90))
    dist = t.node('ShaderNodeCameraData').outputs['View Distance']
    cover = t.math('DIVIDE', c['frame_px'] * c['lens_mm'] / c['sensor_mm'] / 1000.0 * pitch_mm, dist)      # frame pixels across one element
    w_grid = t.math('MULTIPLY', t.math('SUBTRACT', cover, 1.6), 1 / 1.4, clamp=True)
    w_str = t.math('MULTIPLY', t.math('SUBTRACT', cover, 3.6), 1 / 2.4, clamp=True)
    g3 = t.node('ShaderNodeCombineXYZ', {0: grid, 1: grid, 2: grid}).outputs[0]
    m = t.node('ShaderNodeMix', {0: w_grid, 4: (1.0, 1.0, 1.0), 5: g3}, data_type='VECTOR', clamp_factor=True).outputs[1]
    return t.node('ShaderNodeMix', {0: w_str, 4: m, 5: stripes}, data_type='VECTOR', clamp_factor=True).outputs[1]


def _mat_lamps(img, cols, rows, color, strength, face=(0.012, 0.012, 0.014), off=(0.06, 0.06, 0.06), leak=(0.0, 0.0, 0.0),
               interp='Linear', alpha=False, tft=None):
    """Cells that give light (LED segments and dots, a fluorescent tube, the elements of a screen): the lit shape
    glows, brightest along its middle, a little light spreads round it; unlit segments stay faintly visible in the
    face. color None: every cell has its own, in its property pnc. leak: light the face gives everywhere (a
    backlight). alpha: the cell covers only where it is lit (it lies over a page). tft: (element pitch mm, camera)."""
    def make(t):
        lit, every, glow = _cell_lit(t, img, cols, rows, interp)
        col = t.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='pnc').outputs['Color'] if color is None else tuple(color)
        if tft is None:
            mott = t.node('ShaderNodeTexNoise', {'Vector': t.node('ShaderNodeTexCoord').outputs['Object'], 'Scale': 2600.0, 'Detail': 1.0}).outputs['Fac']
            em = t.math('ADD', t.math('MULTIPLY', lit, t.math('ADD', 0.45, t.math('MULTIPLY', glow, 0.55))), t.math('MULTIPLY', glow, 0.07))
            em = t.math('MULTIPLY', em, t.math('ADD', 0.86, t.math('MULTIPLY', mott, 0.28)))
        else:
            em = lit
        vec = t.node('ShaderNodeVectorMath', {0: col, 3: t.math('MULTIPLY', em, strength)}, operation='SCALE').outputs[0]
        if tft is not None:
            vec = t.node('ShaderNodeVectorMath', {0: vec, 1: _tft_structure(t, *tft)}, operation='MULTIPLY').outputs[0]
        if any(leak):
            vec = t.node('ShaderNodeVectorMath', {0: vec, 1: tuple(leak)}, operation='ADD').outputs[0]
        ins = {'Base Color': t.mix(every, face, off), 'Roughness': 0.6, 'Emission Color': vec, 'Emission Strength': 1.0}
        if alpha:
            ins['Alpha'] = t.math('MINIMUM', lit, 1.0)
        return t.out(t.pbr(**ins))
    return _mat(('lamps', img.name, cols, rows, None if color is None else tuple(color), round(strength, 5), tuple(face), tuple(off), tuple(leak),
                 interp, alpha, None if tft is None else (round(tft[0], 5), tuple(sorted((tft[1] or {}).items())))), make)


def _mat_crystal(img, cols, rows, dark=(0.012, 0.014, 0.016), ghost=0.05):
    """The liquid-crystal layer: dark where a segment is on, almost clear elsewhere (an unlit segment shows as a
    faint ghost). It lies a little above its reflector, so the segments throw a shadow on it as the real ones do."""
    def make(t):
        lit, every, _ = _cell_lit(t, img, cols, rows)
        a = t.math('ADD', t.math('MULTIPLY', lit, 0.93), t.math('MULTIPLY', every, ghost), clamp=True)
        return t.out(t.pbr(**{'Base Color': dark, 'Roughness': 0.35, 'Alpha': a}))
    return _mat(('crystal', img.name, cols, rows, tuple(dark), ghost), make)


def _mat_cover(tint=(1.0, 1.0, 1.0), rough=0.035, smear=0.5, seed=0):
    """What lies in front of a read-out: a clear or tinted window that shows the room in it, with the smears of
    fingers and of a cloth (duller patches and streaks) and a little dust. No refraction: it costs one transparent
    bounce and no noise, and the light of the read-out and the light on it pass straight through."""
    def make(t):
        co = t.node('ShaderNodeTexCoord').outputs['Object']
        mp = t.node('ShaderNodeMapping', {'Vector': co, 'Location': (seed * 0.37 + 0.1, seed * 0.11, 0.0)}).outputs[0]
        blot = t.node('ShaderNodeTexNoise', {'Vector': mp, 'Scale': 60.0, 'Detail': 4.0, 'Roughness': 0.62, 'Distortion': 1.3}).outputs['Fac']
        blot = t.node('ShaderNodeMapRange', {'Value': blot, 'From Min': 0.50, 'From Max': 0.78}).outputs[0]
        mp2 = t.node('ShaderNodeMapping', {'Vector': co, 'Rotation': (0.0, 0.0, 0.6 + seed), 'Scale': (22.0, 700.0, 1.0)}).outputs[0]
        wipe = t.node('ShaderNodeTexNoise', {'Vector': mp2, 'Scale': 1.0, 'Detail': 2.0}).outputs['Fac']
        wipe = t.node('ShaderNodeMapRange', {'Value': wipe, 'From Min': 0.52, 'From Max': 0.80}).outputs[0]
        grease = t.math('MULTIPLY', t.math('MAXIMUM', blot, t.math('MULTIPLY', wipe, 0.55)), smear)
        fres = t.node('ShaderNodeFresnel', {'IOR': 1.5}).outputs[0]
        gloss = t.node('ShaderNodeBsdfGlossy', {'Roughness': t.math('ADD', rough, t.math('MULTIPLY', grease, 0.24))}).outputs[0]
        clear = t.node('ShaderNodeBsdfTransparent', {'Color': tint}).outputs[0]
        sh = t.node('ShaderNodeMixShader', {0: t.math('ADD', fres, t.math('MULTIPLY', grease, 0.035)), 1: clear, 2: gloss}).outputs[0]
        vor = t.node('ShaderNodeTexVoronoi', {'Vector': co, 'Scale': 1900.0}).outputs['Distance']
        clump = t.node('ShaderNodeTexNoise', {'Vector': mp, 'Scale': 28.0, 'Detail': 2.0}).outputs['Fac']
        clump = t.node('ShaderNodeMapRange', {'Value': clump, 'From Min': 0.5, 'From Max': 0.72}).outputs[0]
        speck = t.math('MULTIPLY', t.math('MULTIPLY', t.math('LESS_THAN', vor, 0.06), clump), 0.35 * smear)
        dust = t.node('ShaderNodeBsdfDiffuse', {'Color': (0.42, 0.40, 0.37, 1.0)}).outputs[0]
        return t.out(t.node('ShaderNodeMixShader', {0: speck, 1: sh, 2: dust}).outputs[0])
    return _mat(('cover', tuple(tint), rough, smear, seed), make)


def _frame_mesh(name, w_mm, h_mm, border_mm, proud_mm, recess_mm, mat, r_mm=1.6, floor=True, lift_mm=0.0):
    """A bezel round a window w x h: a frame that stands proud of the panel, with a chamfer, the walls of the
    window going down behind it, and the floor of the window. The panel's face is z = 0. lift_mm: all of it but
    the foot of the outer wall stands this much higher (a housing on a surface, where there is no hole to sink into)."""
    w, h, b, p, d, c = (v / 1000.0 for v in (w_mm, h_mm, border_mm, proud_mm, recess_mm, min(0.35, proud_mm * 0.4)))
    r = r_mm / 1000.0
    rings = [(_rrect(-w / 2 - b, -h / 2 - b, w / 2 + b, h / 2 + b, r + b * 0.4), 0.0),
             (_rrect(-w / 2 - b, -h / 2 - b, w / 2 + b, h / 2 + b, r + b * 0.4), p - c),
             (_rrect(-w / 2 - b + c, -h / 2 - b + c, w / 2 + b - c, h / 2 + b - c, r + b * 0.4 - c), p),
             (_rrect(-w / 2 - c, -h / 2 - c, w / 2 + c, h / 2 + c, r * 0.4 + c), p),
             (_rrect(-w / 2, -h / 2, w / 2, h / 2, r * 0.4), p - c),
             (_rrect(-w / 2, -h / 2, w / 2, h / 2, r * 0.4), -d)]
    n = len(rings[0][0])
    verts = [(x, y, z + (lift_mm / 1000.0 if k else 0.0)) for k, (pts, z) in enumerate(rings) for x, y in pts]
    faces = []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    if floor:
        faces.append(tuple(range(5 * n, 6 * n)))
    return _mesh(name, verts, faces, smooth=True, sharp_deg=40, mats=[mat])


def _root(name, place):
    """The empty every part of a made thing hangs on. Its x is right, y up, z out of the panel towards the viewer."""
    ob = _object(name, None, **place)
    ob.empty_display_size = 0.01
    return ob


def _part(root, suffix, data, at=(0, 0, 0), **kw):
    ob = _object('%s.%s' % (root.name, suffix), data, at=at, parent=root, **kw)
    ob['pn_part'] = suffix
    return ob


def _child(root, part):
    """The part of a made thing by the name it was given when it was made (found in the file, not remembered)."""
    for ob in root.children_recursive:
        if ob.get('pn_part') == part:
            return ob
    raise KeyError('panels: %s has no part %r' % (root.name, part))


def _between(o, default):
    """How a read-out reads its channel between two steps of the data, taken out of its options. 'hold': the
    last step (digits, bars and lamps: a stepped channel, a counter or a mode number, never shows a value it did
    not hold); 'line': a straight line (needles, drums and hands, which move). Returns True for 'hold'."""
    how = o.pop('between', default)
    if how not in ('hold', 'line'):
        raise ValueError("panels: between is 'hold' or 'line'; got %r" % (how,))
    return how == 'hold'


def _text_cells(kind, pos, named, t, fmt, cells, rows, refresh_hz, overflow, hold=True):
    """What a text read-out shows at the seconds t: codes (moments, rows * cells) and the strings (per moment, per
    row). A text longer than its field shows `overflow` in every cell."""
    vals = [_latch(s, t, refresh_hz, hold) for s in pos]
    kvals = {k: _latch(s, t, refresh_hz, hold) for k, s in named.items()}
    fmts = list(fmt) if isinstance(fmt, (list, tuple)) else [fmt]
    codes = np.zeros((len(t), rows * cells), np.int64)
    said = []
    for i in range(len(t)):
        a, kw = [float(v[i]) for v in vals], {k: float(v[i]) for k, v in kvals.items()}
        lines = []
        for f in fmts:
            lines += _format(f, a, kw).split('\n')
        lines = (lines + [''] * rows)[:rows]
        row_said = []
        for r, s in enumerate(lines):
            if kind == 'seg7':
                c = _seg_cells(s)
                if len(c) > cells:
                    c = _seg_cells(overflow * cells)
                c = [0] * (cells - len(c)) + c            # numbers stand at the right of their field
                row_said.append(_seg_text(c))
            else:
                if len(s) > cells:
                    s = overflow * cells
                s = s.rjust(cells) if len(fmts) == 1 and rows == 1 else s.ljust(cells)
                c = [_matrix_code(ch) for ch in s]
                row_said.append(s)
            codes[i, r * cells:(r + 1) * cells] = c
        said.append(row_said)
    return codes, said


# ====================================================================== read-outs: the kinds
_atlases = {}
_WINDOWS = {'smoke': (0.34, 0.34, 0.36), 'red': (0.82, 0.05, 0.035), 'green': (0.12, 0.72, 0.22), 'amber': (0.85, 0.42, 0.05),
            'clear': (0.93, 0.93, 0.93)}
_UI = {'white': (0.90, 0.90, 0.90), 'grey': (0.30, 0.31, 0.33), 'dim': (0.07, 0.075, 0.08), 'black': (0.0, 0.0, 0.0), 'red': (0.90, 0.05, 0.03),
       'amber': (1.0, 0.50, 0.03), 'green': (0.08, 0.80, 0.14), 'cyan': (0.08, 0.70, 0.90), 'blue': (0.08, 0.25, 0.95), 'yellow': (0.95, 0.85, 0.06)}


def _ui(c):
    return np.array(_UI[c] if isinstance(c, str) else c, np.float32)[:3]


def _atlas(key, build):
    """One glyph picture per key in the open file: (image, tile width, tile height, columns, rows)."""
    import bpy
    got = _atlases.get(key)
    if got is None or bpy.data.images.get(got[0]) is None:
        arr, tw, th, cols, rows = build()
        got = _atlases[key] = (_image('atlas', arr).name, tw, th, cols, rows)
    return (bpy.data.images[got[0]],) + got[1:]


def _place(opt):
    """Take the words that say where a thing goes out of a maker's options."""
    return {k: opt.pop(k) for k in ('at', 'normal', 'up', 'parent', 'collection', 'turn_deg', 'lift') if k in opt}


def _level(o, default, through=1.0):
    """The strength of a read-out's light. level: the scene value of its lit parts; or nits: cd/m2, against
    PAPER_NITS. With neither, the default is a value on film: the thing is turned down or up by the film's
    exposure (see panels.light), as people set a display to the light they sit in, so it neither glows in a dark
    place nor goes out in a bright one. Returns (the strength behind a window that passes `through`, the level)."""
    nits, level = o.pop('nits', None), o.pop('level', None)
    lv = float(nits) / PAPER_NITS if nits is not None else float(default if level is None else level)
    return lv / max(0.05, through), lv


def _sink(root, o, depth_mm, cut):
    """How a thing with parts behind its face is mounted. sunk=True: its face is flush and what is behind it goes
    into the surface, which must have the hole (panels.panel cuts it). Default: it stands on the surface in a
    housing as deep as what is behind its face, so it shows on any surface. Returns the lift in millimetres and
    writes on the root what a panel must know: the hole and the depth behind."""
    root['pn_cut'], root['pn_recess'], root['pn_depth'] = [float(v) for v in cut], float(depth_mm), float(depth_mm) + 16.0
    return 0.0 if o.pop('sunk', False) else depth_mm + 0.2


def _housing(root, w_mm, h_mm, o, color, window='smoke', border=2.5, proud=1.2, recess=1.2, floor=True, seed=0, below=0.0):
    """The bezel of a read-out with an opening w x h and the window in it. below: what the read-out needs under
    the floor of its opening, in millimetres. Returns (the height of the opening's floor, in metres, and the
    share of the read-out's own light the window lets out)."""
    border, proud, recess = (float(o.pop(k, v)) for k, v in (('border_mm', border), ('proud_mm', proud), ('recess_mm', recess)))
    lift = _sink(root, o, recess + below, (w_mm + border, h_mm + border))
    bez = _mat_plain('bezel', tuple(o.pop('bezel', (0.022, 0.022, 0.024))), 0.42)
    _part(root, 'bezel', _frame_mesh('PN_bezel', w_mm, h_mm, border, proud, recess, bez, floor=floor, lift_mm=lift))
    win, smear, through = o.pop('window', window), float(o.pop('smear', 0.5)), 1.0
    if win is not None:
        tint = _WINDOWS[win] if isinstance(win, str) else tuple(win)
        c = np.asarray(color, np.float64)[:3]
        through = float((c * np.asarray(tint)[:3]).max() / max(1e-6, c.max()))
        _part(root, 'window', _quad('PN_window', w_mm, h_mm, _mat_cover(tint, 0.035, smear, seed)),
              at=(0, 0, (lift + proud - min(0.35, proud * 0.4)) / 1000.0 - 3e-4))
    return (lift - recess) / 1000.0, through


def _cells(root, item=None):
    """The cells of a read-out in reading order, found in the file."""
    obs = [ob for ob in root.children if 'pn_cell' in ob.keys() and (item is None or ob.get('pn_item') == item)]
    return sorted(obs, key=lambda ob: int(ob['pn_cell']))


def _text_parts(kind, tech, root, o, cells, rows, seed):
    """The housing, the face and the cells of a read-out of characters. Returns the cells in reading order."""
    seen = float(o.pop('seen_m', 0.3))
    color = _rgb(o.pop('color', 'vfd' if tech == 'vfd' else 'red'))
    if kind == 'seg7':
        dm, slant = float(o.pop('digit_mm', 14.2)), float(o.pop('slant_deg', 8.0))
        px = int(min(320, max(96, dm * 1.34 * ppmm(dm, seen))))
        img, tw, th, ac, ar = _atlas(('seg', px, slant), lambda: _seg_atlas(px, slant))
        th_mm = dm * 1.34
        tw_mm = th_mm * tw / th
        mx, my, rgap, off = 0.10 * dm, 0.02 * dm, 0.15 * dm, (0.075, 0.075, 0.075)
    else:
        p = float(o.pop('dot_mm', 0.6 if kind == 'lcd' else 1.0))
        shape = 'square' if tech == 'lcd' else 'round'
        dpx = int(min(24, max(8, p * ppmm(7 * p, seen))))
        img, tw, th, ac, ar = _atlas(('dots', dpx, shape), lambda: _matrix_atlas(dpx, shape))
        tw_mm, th_mm = 6 * p, 9 * p
        (mx, my), rgap, off = ((5 * p, 4 * p) if tech == 'lcd' else (1.5 * p, 1.0 * p)), 0.0, (0.05, 0.05, 0.05)
    W, H = cells * tw_mm + 2 * mx, rows * th_mm + (rows - 1) * rgap + 2 * my
    if tech == 'lcd':
        back = o.pop('backlight', 'green' if kind == 'lcd' else None)
        zf, through = _housing(root, W, H, o, (1, 1, 1), window='clear', recess=1.8, border=3.0, seed=seed)
        if back == 'blue':                           # white characters on blue: the light comes through the dots
            s, _ = _level(o, 0.9, through)
            leak = (0.004 * s, 0.014 * s, 0.17 * s)
            mat = _mat_lamps(img, ac, ar, (0.82, 0.92, 1.0), s, (0.003, 0.006, 0.03), (0.003, 0.006, 0.03), leak)
            fmat = _mat_plain('lcd_blue', (0.003, 0.006, 0.03), 0.4, **{'Emission Color': (0.004, 0.014, 0.17, 1.0), 'Emission Strength': s})
            lift = 2e-4
        else:                                        # dark characters over a reflector, lit from behind or not at all
            s, _ = _level(o, 0.45 if back else 0.0, through)
            ground = {'green': (0.42, 0.56, 0.10), 'amber': (0.62, 0.38, 0.06), 'white': (0.60, 0.62, 0.60), None: (0.42, 0.45, 0.38)}[back]
            more = {'Emission Color': ground + (1.0,), 'Emission Strength': s} if back else {}
            fmat = _mat_plain('lcd_back', ground, 0.55, **more)
            mat = _mat_crystal(img, ac, ar)
            lift = 7e-4                              # the crystal lies above its reflector and throws a shadow on it
    else:
        zf, through = _housing(root, W, H, o, color, window='smoke', seed=seed)
        s, _ = _level(o, 1.15 if tech == 'led' else 1.0, through)
        face = tuple(o.pop('face', (0.012, 0.012, 0.014)))
        mat, fmat, lift = _mat_lamps(img, ac, ar, color, s, face, off), _mat_plain('face', face, 0.6), 2e-4
    _part(root, 'face', _quad('PN_face', W, H, fmat), at=(0, 0, zf + 1e-4))
    quad, obs = _quad('PN_cell', tw_mm, th_mm, mat), []
    for r in range(rows):
        y = (H / 2 - my - th_mm / 2 - r * (th_mm + rgap)) / 1000.0
        for c in range(cells):
            ob = _part(root, 'c%02d' % (r * cells + c), quad, at=((-W / 2 + mx + (c + 0.5) * tw_mm) / 1000.0, y, zf + lift))
            ob['pn_cell'] = r * cells + c
            obs.append(ob)
    return obs


def _display_text(kind, root, pos, named, clock, o, seed, data):
    """Seven segments, a dot matrix, a character LCD: one cell per character, its glyph keyed where it changes."""
    frames, t, fps = clock
    tech = o.pop('tech', 'lcd' if kind == 'lcd' else 'led')
    if tech not in ('led', 'vfd', 'lcd'):
        raise ValueError("panels.display: tech is 'led', 'vfd' or 'lcd'; got %r" % (tech,))
    rows = int(o.pop('rows', 2 if kind == 'lcd' else 1))
    digits, cells = o.pop('digits', None), o.pop('cells', None)
    cells = int(digits or cells or (16 if kind == 'lcd' else 4 if kind == 'seg7' else 8))
    args = (o.pop('fmt', '{:.0f}'), cells, rows, o.pop('refresh_hz'), o.pop('overflow', '-'))
    hold = _between(o, 'hold')
    o.pop('shutter')

    def at(m):
        return _text_cells(kind, pos, named, _moment(clock, args[3], m), *args, hold=hold)[0]
    lost = 0.0
    if tech == 'lcd':                                # a liquid crystal turns slowly: the old glyph fades into the new
        tau = float(o.pop('response_s', 0.10)) * fps
        past = frames[0] - 1 - np.arange(int(math.ceil(tau * 4)) + 1)[::-1]      # the frames before the first that it still remembers
        if clock.cover is not None:
            past = past[clock.seconds(past) >= clock.cover[0]]
        codes = at(np.concatenate([clock.seconds(past), t]))
        pairs = [_fade(codes[:, j], tau) for j in range(codes.shape[1])]
        was, mix = np.stack([p[0] for p in pairs], 1)[len(past):], np.stack([p[1] for p in pairs], 1)[len(past):]
        codes = codes[len(past):]
    else:
        codes, was, mix, lost = _over_shutter(clock, _cuts(clock, args[3]), at)
    on = o.pop('on', None)
    level = None if on is None else (_sample(_source(on, data), t, True) > 0.5).astype(np.float32)
    obs = _text_parts(kind, tech, root, o, cells, rows, seed)
    keys = sum(_cell_keys(ob, frames, codes[:, j], was[:, j], mix[:, j], level) for j, ob in enumerate(obs))
    return dict(tech=tech, cells=cells, rows=rows, refresh_hz=args[3], keys=keys, lost=round(float(lost), 4), fmt=args[0] if isinstance(args[0], str) else None)


def _display_bar(root, pos, named, clock, o, seed, data):
    """A row of LED bars that fills with the channel between lo and hi."""
    frames, t, fps = clock
    n, lo, hi = int(o.pop('segments', 10)), float(o.pop('lo', 0.0)), float(o.pop('hi', 1.0))
    zones = o.pop('zones', ((0.0, 'green'), (0.7, 'amber'), (0.9, 'red')))
    (sw, sh), pitch = o.pop('segment_mm', (1.6, 5.0)), float(o.pop('pitch_mm', 2.54))
    o.pop('shutter')
    refresh, hold = o.pop('refresh_hz'), _between(o, 'hold')

    def lit_at(m):
        x = _latch(pos[0], _moment(clock, refresh, m), refresh, hold)
        return (np.arange(n)[None, :] < np.floor(np.clip((x - lo) / (hi - lo), 0, 1) * n + 0.5)[:, None]).astype(np.int64)
    now, was, mix, _ = _over_shutter(clock, _cuts(clock, refresh), lit_at)
    pp = min(ppmm(sh, float(o.pop('seen_m', 0.3))), 40.0)
    pw, ph = int(round(pitch * pp)), int(round((sh + 1.0) * pp))

    def build():
        a = np.zeros((ph, 2 * pw, 4), np.float32)
        a[..., 3] = 1
        seg = np.zeros((ph, pw), np.float32)
        _draw(seg, _loop(_rrect((pw - sw * pp) / 2, (ph - sh * pp) / 2, (pw + sw * pp) / 2, (ph + sh * pp) / 2, 0.25 * pp)))
        a[:, pw:, 0], a[:, :pw, 1], a[:, pw:, 1], a[:, pw:, 2] = seg, seg, seg, _blur(seg, 0.3 * pp)
        return a, pw, ph, 2, 1
    img, _, _, ac, ar = _atlas(('bar', pw, ph, round(sw * pp), round(sh * pp)), build)
    W, H = n * pitch + 0.8, sh + 1.4
    zf, through = _housing(root, W, H, o, (1, 1, 1), window='smoke', recess=1.0, seed=seed)
    s, _ = _level(o, 1.5, through)
    face = (0.012, 0.012, 0.014)
    _part(root, 'face', _quad('PN_face', W, H, _mat_plain('face', face, 0.6)), at=(0, 0, zf + 1e-4))
    quad, keys = _quad('PN_cell', pitch, sh + 1.0, _mat_lamps(img, ac, ar, None, s, face, (0.07, 0.07, 0.07))), 0
    for i in range(n):
        ob = _part(root, 'c%02d' % i, quad, at=((-W / 2 + 0.4 + (i + 0.5) * pitch) / 1000.0, 0, zf + 2e-4))
        ob['pn_cell'] = i
        ob['pnc'] = [float(v) for v in _rgb([c for a, c in zones if (i + 0.5) / n >= a][-1])]
        keys += _cell_keys(ob, frames, now[:, i], was[:, i], mix[:, i])
    return dict(segments=n, lo=lo, hi=hi, keys=keys, refresh_hz=refresh)


# ---------------------------------------------------------------------- hands, dials and drums
def _spring(x, dt, hz, zeta):
    """Where a hand with mass on a spring stands when it is asked to show x (one value every dt seconds): it lags,
    and with little damping it swings past and back."""
    w, y, v, out = 2 * math.pi * hz, float(x[0]), 0.0, np.empty(len(x))
    for i, xi in enumerate(x):
        v += (w * w * (xi - y) - 2 * zeta * w * v) * dt
        y += v * dt
        out[i] = y
    return out


def _prism(name, pts, z0, z1, mat):
    """A flat shape (points (n, 2) in metres, anticlockwise) made thick from z0 to z1."""
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(range(n, 2 * n)), tuple(range(n - 1, -1, -1))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return _mesh(name, verts, faces, mats=[mat])


def _disc(name, r_mm, mat, seg=72):
    r = r_mm / 1000.0
    v, f = _lathe([(r, 0.0), (0.0, 0.0)], seg)
    return _mesh(name, v, f, [(x / (2 * r) + 0.5, y / (2 * r) + 0.5) for x, y, _ in v], mats=[mat])


def _hand(name, R, length, tail, w0, w1, mat, t=0.0004):
    """A hand that points along +x from its pivot: `length` out, `tail` back, in dial radii."""
    return _prism(name, [(-tail * R, -0.8 * w0 * R), (0, -w0 * R), (length * R, -w1 * R), (length * R, w1 * R), (0, w0 * R), (-tail * R, 0.8 * w0 * R)],
                  0.0, t, mat)


def _mat_dial(img, glow=0.0):
    """A printed dial; glow: lit from behind, so its markings give light in a dark place."""
    def make(t):
        col = t.tex(img, ext='EXTEND').outputs['Color']
        return t.out(t.pbr(**{'Base Color': col, 'Roughness': 0.55, 'Emission Color': col, 'Emission Strength': glow}))
    return _mat(('dial', img.name, round(glow, 4)), make)


def _dial(d_mm, seen, dark, ticks, texts, zones=(), seed=0):
    """The face of a dial as a colour picture. ticks: [(degrees, from radius, to radius, half width)], texts:
    [(string, x, y, capital height, face)], zones: [(degrees from, to, radius from, to, colour)]; lengths in dial
    radii, places from the centre, angles anticlockwise from 3 o'clock."""
    R_mm = d_mm / 2.0
    pp = min(ppmm(min([tx[3] for tx in texts] + [0.2]) * R_mm, seen), MAX_SIDE / d_mm)
    n = int(math.ceil(d_mm * pp))
    c = R = n / 2.0
    rng = np.random.default_rng([int(seed), 31])
    g = np.array((0.016, 0.016, 0.018) if dark else (0.78, 0.77, 0.72), np.float32)
    k = np.array((0.84, 0.84, 0.80) if dark else (0.02, 0.02, 0.022), np.float32)
    rgb = g[None, None, :] * (0.97 + 0.03 * _noise(n, n, n / 6.0, rng, 2))[..., None]
    for a0, a1, r0, r1, col in zones:
        cov = np.zeros((n, n), np.float32)
        a = np.radians(np.linspace(a0, a1, max(4, int(abs(a1 - a0) / 3) + 2)))
        pts = [(c + r1 * R * math.cos(v), c + r1 * R * math.sin(v)) for v in a] + [(c + r0 * R * math.cos(v), c + r0 * R * math.sin(v)) for v in a[::-1]]
        _draw(cov, _loop(pts))
        rgb = rgb * (1 - cov[..., None]) + _ui(col)[None, None, :] * 0.8 * cov[..., None]
    ink = np.zeros((n, n), np.float32)
    for deg, r0, r1, hw in ticks:
        a = math.radians(deg)
        ux, uy = math.cos(a), math.sin(a)
        px, py = -uy * hw * R, ux * hw * R
        _draw(ink, _loop([(c + ux * r0 * R - px, c + uy * r0 * R - py), (c + ux * r1 * R - px, c + uy * r1 * R - py),
                          (c + ux * r1 * R + px, c + uy * r1 * R + py), (c + ux * r0 * R + px, c + uy * r0 * R + py)]))
    for s, x, y, cap, face in texts:
        _text(ink, s, face, cap * R, c + x * R, c + y * R - cap * R / 2, 'center', tracking=0.03)
    ink = ink * (0.93 + 0.07 * _noise(n, n, 3, rng))
    rgb = rgb * (1 - ink[..., None]) + k[None, None, :] * ink[..., None]
    return _image('dial', np.dstack([_srgb(rgb), np.ones((n, n), np.float32)]), srgb=True), pp


def _round_housing(root, d_mm, img, o, dark, glow, seed, depth_mm=7.0):
    """The rim, the wall, the dial and the glass of a round instrument. Returns the height of the dial in metres."""
    R, b, p, depth = d_mm / 2000.0, float(o.pop('border_mm', 4.0)) / 1000.0, float(o.pop('proud_mm', 3.0)) / 1000.0, depth_mm / 1000.0
    L = _sink(root, o, depth_mm, (d_mm + b * 1000.0,)) / 1000.0
    rim = o.pop('rim', 'black')
    rmat = _mat_plain('rim_chrome', (0.78, 0.78, 0.80), 0.10, 1.0) if rim == 'chrome' else _mat_plain('rim_black', (0.02, 0.02, 0.022), 0.32)
    v, f = _lathe([(R + b, 0.0)] + [(r, L + z) for r, z in ((R + b, p * 0.45), (R + b * 0.86, p * 0.82), (R + b * 0.58, p), (R + b * 0.25, p * 0.94), (R, p * 0.72))], 72)
    _part(root, 'rim', _mesh('PN_rim', v, f, smooth=True, sharp_deg=60, mats=[rmat]))
    v, f = _lathe([(R, L + p * 0.72), (R, L - depth)], 72)
    wall = _mat_plain('dial_wall', (0.02, 0.02, 0.022) if dark else (0.70, 0.69, 0.65), 0.6)
    _part(root, 'wall', _mesh('PN_wall', v, f, smooth=True, mats=[wall]))
    _part(root, 'dial', _disc('PN_dial', d_mm / 2.0, _mat_dial(img, glow)), at=(0, 0, L - depth))
    _part(root, 'glass', _disc('PN_glass', d_mm / 2.0, _mat_cover((0.95, 0.95, 0.95), 0.03, float(o.pop('smear', 0.5)), seed)), at=(0, 0, L + p * 0.72 - 6e-4))
    return L - depth


def _hub(root, R, z, mat):
    v, f = _lathe([(0.11 * R, 0.0), (0.11 * R, 0.0018), (0.085 * R, 0.0028), (0.0, 0.0028)], 32)
    _part(root, 'hub', _mesh('PN_hub', v, f, smooth=True, sharp_deg=50, mats=[mat]), at=(0, 0, z))


def _turn_keys(ob, axis, fsub, ang):
    """Key a turning part on the sub-frames with straight lines between: it is where the data says on every
    frame, and it moves while the shutter is open."""
    ob.rotation_euler[axis] = float(ang[2])
    return _keys(ob, 'rotation_euler', axis, fsub, ang, 'LINEAR')


def _display_gauge(root, pos, named, clock, o, seed, data):
    """A needle over a printed dial. response_hz: how fast the needle's movement is (None: it stands where the
    data says at every instant); zeta: its damping (below 0.7 it swings past)."""
    frames, t, fps = clock
    lo, hi, d = float(o.pop('lo', 0.0)), float(o.pop('hi', 10.0)), float(o.pop('size_mm', 52.0))
    start, sweep = float(o.pop('start_deg', 225.0)), float(o.pop('sweep_deg', 270.0))
    major, minor = int(o.pop('major', 5)), int(o.pop('minor', 5))
    hz, zeta = o.pop('response_hz', 4.0), float(o.pop('zeta', 0.7))
    dark, glow = o.pop('face', 'dark') == 'dark', float(o.pop('glow', 0.0))
    unit, title, zones, seen = o.pop('unit', ''), o.pop('title', ''), o.pop('zones', ()), float(o.pop('seen_m', 0.3))
    o.pop('shutter')
    refresh, hold = o.pop('refresh_hz'), _between(o, 'line')
    fsub, tsub, lead = _history(clock, max(2.0, 8.0 / float(hz)) if hz else 0.0)      # a needle's past: until its swing has died
    x = _latch(pos[0], tsub, refresh, hold)
    if hz:
        m = max(1, int(math.ceil(float(hz) * 40 / (fps * 4))))
        fine = np.interp(np.arange((len(x) - 1) * m + 1) / m, np.arange(len(x)), x)
        x = _spring(fine, 1.0 / (fps * 4 * m), float(hz), zeta)[::m]
    fsub, x = fsub[lead:], x[lead:]
    ang = np.radians(start - np.clip((x - lo) / (hi - lo), -0.03, 1.03) * sweep)
    ticks, texts = [], []
    for i in range(major * minor + 1):
        big = i % minor == 0
        deg = start - sweep * i / (major * minor)
        ticks.append((deg, 0.78 if big else 0.84, 0.93, 0.014 if big else 0.006))
        if big:
            a = math.radians(deg)
            texts.append(('%g' % round(lo + (hi - lo) * i / (major * minor), 6), 0.60 * math.cos(a), 0.60 * math.sin(a), 0.13, 'sans'))
    texts += [(s, 0.0, y, cap, 'sans') for s, y, cap in ((unit, -0.34, 0.10), (title, 0.30, 0.075), ('CL 1.6', -0.72, 0.05)) if s]
    zs = [(start - sweep * (a - lo) / (hi - lo), start - sweep * (b - lo) / (hi - lo), 0.945, 0.985, col) for a, b, col in zones]
    img, pp = _dial(d, seen, dark, ticks, texts, zs, seed)
    z = _round_housing(root, d, img, o, dark, glow, seed)
    R = d / 2000.0
    ncol = (0.85, 0.16, 0.02) if dark else (0.02, 0.02, 0.022)
    nmat = _mat_plain('needle', ncol, 0.45, **({'Emission Color': ncol + (1.0,), 'Emission Strength': glow} if glow else {}))
    needle = _part(root, 'needle', _hand('PN_needle', R, 0.86, 0.24, 0.035, 0.008, nmat), at=(0, 0, z + 0.002))
    _hub(root, R, z + 0.0016, _mat_plain('hub', (0.02, 0.02, 0.022), 0.35))
    keys = _turn_keys(needle, 2, fsub, ang)
    return dict(lo=lo, hi=hi, start_deg=start, sweep_deg=sweep, response_hz=hz, keys=keys, ppmm=round(pp, 3), refresh_hz=refresh)


def _drum_mesh(name, r_mm, w_mm, mat, seg=72):
    """A number drum: a wheel about x; its picture runs once round it, upright where it faces the viewer."""
    r, w, c = r_mm / 1000.0, w_mm / 1000.0, 0.0003
    verts, uvs, faces = [], [], []
    for j in range(seg + 1):
        a = 2 * math.pi * j / seg
        for x, rr, u in ((-w / 2, r - c, 0.0), (-w / 2 + c, r, c / w), (w / 2 - c, r, 1 - c / w), (w / 2, r - c, 1.0)):
            verts.append((x, rr * math.sin(a), rr * math.cos(a)))
            uvs.append((u, j / float(seg)))
    for j in range(seg):
        for k in range(3):
            a = j * 4 + k
            faces.append((a, a + 1, a + 5, a + 4))
    return _mesh(name, verts, faces, uvs, smooth=True, sharp_deg=20, mats=[mat])


def _drum_picture(dm, w_mm, seen, invert, seed):
    """The ten digits round a drum: digit d sits d tenths of a turn below the 0, so a growing count rolls upwards."""
    circ = 15.0 * dm
    pp = min(ppmm(dm, seen), MAX_SIDE / circ)
    w, h = int(math.ceil(w_mm * pp)), int(math.ceil(circ * pp))
    cov = np.zeros((h, w), np.float32)
    for d in range(10):
        for yc in ([0.0, float(h)] if d == 0 else [(1 - d / 10.0) * h]):
            _text(cov, str(d), 'sans-bold', dm * pp, w / 2.0, yc - dm * pp / 2, 'center', squeeze=0.88)
    rng = np.random.default_rng([int(seed), 37])
    g, k = ((0.74, 0.73, 0.68), (0.03, 0.03, 0.03)) if invert else ((0.018, 0.018, 0.02), (0.80, 0.80, 0.76))
    cov = (cov * (0.92 + 0.08 * _noise(h, w, 3, rng)))[..., None]
    rgb = np.array(g, np.float32)[None, None, :] * (1 - cov) + np.array(k, np.float32)[None, None, :] * cov
    return _image('drum', np.dstack([_srgb(rgb), np.ones((h, w), np.float32)]), srgb=True), pp


def _display_counter(root, pos, named, clock, o, seed, data):
    """Number drums behind a window. Each drum above the first turns only while the one below it goes from 9 to 0,
    as the drums of a mechanical counter do. roll 'smooth': the first drum turns with the value; 'step': it stands
    on a whole number and goes on in the last part of each count."""
    frames, t, fps = clock
    n, dec, dm = int(o.pop('digits', 5)), int(o.pop('decimals', 0)), float(o.pop('digit_mm', 5.0))
    roll, seen = o.pop('roll', 'smooth'), float(o.pop('seen_m', 0.3))
    o.pop('shutter')
    refresh, hold = o.pop('refresh_hz'), _between(o, 'line')
    fsub, tsub, _ = _history(clock, 0.0)
    y = _latch(pos[0], tsub, refresh, hold) * 10.0 ** dec
    if roll == 'step':
        fl = np.floor(y)
        y = fl + np.clip((y - fl - 0.85) / 0.15, 0, 1)
    r_mm, w_mm, gap = 15.0 * dm / (2 * math.pi), 0.95 * dm, 0.5
    W, H = n * (w_mm + gap) + 0.6, 1.35 * dm
    if not o.get('sunk'):                            # on a surface its housing must hold the whole drums
        o.setdefault('border_mm', r_mm - H / 2 + 2.5)
    zf, _ = _housing(root, W, H, o, (1, 1, 1), window='clear', border=2.0, proud=0.8, recess=1.5, floor=False, seed=seed, below=2 * r_mm + 1.0)
    _part(root, 'dark', _quad('PN_dark', W, 2.0 * r_mm, _mat_plain('dark', (0.004, 0.004, 0.004), 0.9)), at=(0, 0, zf - r_mm / 1000.0 - 4e-4))
    meshes, keys, pp = {}, 0, 0.0
    for i in range(n):                               # from the left: the highest place first
        k = n - 1 - i
        rem = y - 10.0 ** k * np.floor(y / 10.0 ** k)
        P = y if k == 0 else np.floor(y / 10.0 ** k) + np.maximum(0.0, rem - (10.0 ** k - 1))
        phi = -2 * math.pi * (P - 10 * math.floor(P[2] / 10.0)) / 10.0
        inv = k < dec
        if inv not in meshes:
            img, pp = _drum_picture(dm, w_mm, seen, inv, seed)
            meshes[inv] = _drum_mesh('PN_drum', r_mm, w_mm, _mat_print(img, 0.38))
        ob = _part(root, 'd%02d' % i, meshes[inv], at=((-W / 2 + 0.3 + gap / 2 + w_mm / 2 + i * (w_mm + gap)) / 1000.0, 0, zf - r_mm / 1000.0 - 4e-4))
        ob['pn_cell'] = i
        keys += _turn_keys(ob, 0, fsub, phi)
    return dict(digits=n, decimals=dec, roll=roll, keys=keys, ppmm=round(pp, 3), refresh_hz=refresh)


def _hms(sec):
    s = int(math.floor(sec + 1e-6)) % 86400
    return '%02d:%02d:%02d' % (s // 3600, s // 60 % 60, s % 60)


def _display_clock(root, pos, named, clock, o, seed, data):
    """A clock. With no channel it runs on the scene's clock from `start` ('HH:MM:SS'); a channel gives the second
    of the day. style 'hands' (tick: the second hand jumps once a second, as a quartz movement's does) or 'digits'."""
    frames, t, fps = clock
    style, start = o.pop('style', 'hands'), o.pop('start', '10:08:00')
    if not pos:
        h, m, s = (float(v) for v in str(start).split(':'))
        a, b = float(t[0]) - 30.0, float(t[-1]) + 30.0       # the scene's own clock, with room for a refresh and an open shutter before the shot
        pos = [(h * 3600 + m * 60 + s + np.array([a, b]), 1.0 / (b - a), a)]
    o['between'] = 'line'                            # the second of the day runs between two steps
    if style == 'digits':
        o.setdefault('digits', 8), o.setdefault('fmt', _hms), o.setdefault('digit_mm', 10.0)
        if not o.get('refresh_hz'):
            o['refresh_hz'] = 0
        return dict(_display_text('seg7', root, pos[:1], {}, clock, o, seed, data), style=style)
    d, tick, seen = float(o.pop('size_mm', 120.0)), bool(o.pop('tick', True)), float(o.pop('seen_m', 0.5))
    dark, glow = o.pop('face', 'light') == 'dark', float(o.pop('glow', 0.0))
    o.pop('shutter')
    refresh = o.pop('refresh_hz')
    fsub, tsub, _ = _history(clock, 0.0)
    p = _latch(pos[0], tsub, refresh, _between(o, 'line'))
    if tick:                                         # the hand goes to second n in the 60 ms before it, and settles
        u = p + 0.06
        fl = np.floor(u)
        fr = u - fl
        p = fl - 1 + np.clip(fr / 0.06, 0, 1) + 0.1 * np.sin(math.pi * np.clip((fr - 0.06) / 0.05, 0, 1))
    ticks = [(90 - 6 * i, 0.86 if i % 5 == 0 else 0.905, 0.95, 0.016 if i % 5 == 0 else 0.005) for i in range(60)]
    texts = [(str(i or 12), 0.70 * math.sin(math.radians(30 * i)), 0.70 * math.cos(math.radians(30 * i)), 0.15, 'sans') for i in range(12)]
    img, pp = _dial(d, seen, dark, ticks, texts, (), seed)
    z = _round_housing(root, d, img, o, dark, glow, seed, depth_mm=12.0)
    R, keys = d / 2000.0, 0
    hmat = _mat_plain('hand', (0.02, 0.02, 0.022) if not dark else (0.84, 0.84, 0.80), 0.4)
    for part, turn, length, tail, w0, w1, lift, mat in (('hour', 43200.0, 0.50, 0.12, 0.045, 0.028, 0.002, hmat), ('minute', 3600.0, 0.80, 0.14, 0.035, 0.018, 0.0032, hmat),
                                                        ('second', 60.0, 0.86, 0.26, 0.012, 0.005, 0.0044, _mat_plain('second', (0.72, 0.03, 0.02), 0.4))):
        ob = _part(root, part, _hand('PN_hand_' + part, R, length, tail, w0, w1, mat), at=(0, 0, z + lift))
        keys += _turn_keys(ob, 2, fsub, math.pi / 2 - 2 * math.pi * (p - turn * math.floor(p[2] / turn)) / turn)
    _hub(root, R * 0.5, z + 0.0046, _mat_plain('hub', (0.02, 0.02, 0.022), 0.35))
    return dict(style=style, tick=tick, keys=keys, ppmm=round(pp, 3))


# ---------------------------------------------------------------------- a small colour screen
def _digit_pitch(face):
    F = face_of(face)
    return max(F.adv(c) for c in '0123456789') / F.cap_em + 0.04


def _type_atlas(face, size):
    """The characters of a face at one size in whole screen pixels, each in a cell of the digits' width (figures
    stand in columns on a read-out). Returns (image, tile width, tile height, columns, rows, rows under the baseline)."""
    F = face_of(face)
    tw = int(math.ceil(size * _digit_pitch(face)))
    base = int(round(0.28 * size))
    th = base + int(math.ceil(1.12 * size))

    def build():
        a = np.zeros((7 * th, 16 * tw, 4), np.float32)
        a[..., 3] = 1
        for code in range(100):
            ch = _matrix_char(code)
            if ch.isspace() or F.m.missing(ch):
                continue
            cov = np.zeros((th, tw), np.float32)
            _text(cov, ch, face, size, 0, base, 'left', pitch=tw)
            row, col = code // 16, code % 16
            a[(6 - row) * th:(7 - row) * th, col * tw:(col + 1) * tw, 0] = cov
        return a, tw, th, 16, 7
    return _atlas(('type', F.path, size), build) + (base,)


def _shape_atlas(shape, w, h, cut=None):
    """Two tiles of w x h screen pixels: nothing, and a block or a disc (cut: coverage taken out of it, for words
    that stand dark in a lit band)."""
    def build():
        a = np.zeros((h, 2 * w, 4), np.float32)
        a[..., 3] = 1
        s = np.ones((h, w), np.float32)
        if shape == 'disc':
            s[...] = 0
            _draw(s, _loop(_circle(w / 2.0, h / 2.0, min(w, h) / 2.0 - 0.5, 40)))
        a[:, w:, 0] = s if cut is None else s * (1 - cut)
        return a, w, h, 2, 1
    return _atlas(('shape', shape, w, h, None if cut is None else hashlib.sha1(np.ascontiguousarray(cut).tobytes()).hexdigest()), build)


def _mat_page(img, strength, leak, pitch_mm, cam):
    """The standing picture of a screen: it gives the picture's colours as light, and a little light where it is black."""
    def make(t):
        col = t.tex(img, None, 'Closest', 'EXTEND').outputs['Color']
        vec = t.node('ShaderNodeVectorMath', {0: col, 3: strength}, operation='SCALE').outputs[0]
        vec = t.node('ShaderNodeVectorMath', {0: vec, 1: tuple(leak)}, operation='ADD').outputs[0]
        vec = t.node('ShaderNodeVectorMath', {0: vec, 1: _tft_structure(t, pitch_mm, cam)}, operation='MULTIPLY').outputs[0]
        return t.out(t.pbr(**{'Base Color': (0.004, 0.004, 0.005), 'Roughness': 0.3, 'Emission Color': vec, 'Emission Strength': 1.0}))
    return _mat(('page', img.name, round(strength, 5), tuple(leak), round(pitch_mm, 5), tuple(sorted((cam or {}).items()))), make)


def _auto_page(names, srcs, W, H):
    """A page for the channels given, where the caller lays none out: the first large, a bar under it, the others small."""
    if len(srcs) > 5:
        raise ValueError('panels: more than five channels need an explicit page')
    u = H / 240.0
    px = lambda v: int(round(v * u))

    def fitted(face, wanted, width, available):
        # Reserve the full width even when the point or sign changes column.
        size = min(px(wanted), int((available // width) / _digit_pitch(face)))
        if size < 1:
            raise ValueError('panels: the automatic page cannot fit this reading')
        return size

    page = [dict(kind='text', text='STATUS', at=(px(8), px(7)), size=px(9), color='grey'), dict(kind='box', box=(0, px(22), W, 1), color='dim')]
    for i, (name, src) in enumerate(zip(names, srcs)):
        lo, hi = float(src[0].min()), float(src[0].max())
        hi = hi if hi > lo else lo + 1.0
        fmt = '{:.0f}' if hi - lo >= 20 else '{:.1f}' if hi - lo >= 2 else '{:.2f}'
        wide = max(len(fmt.format(lo)), len(fmt.format(hi)))
        if i == 0:
            page += [dict(kind='text', text=str(name).upper(), at=(px(8), px(32)), size=px(10), color='grey'),
                     dict(kind='digits', ch=i, name=str(name), fmt=fmt, width=wide, at=(W - px(10), px(40)),
                          size=fitted('sans-bold', 60, wide, W - px(20)), align='right'),
                     dict(kind='bar', ch=i, name=str(name) + '.bar', lo=lo, hi=hi, box=(px(8), px(128), W - px(16), px(12)), n=24,
                          zones=((0.0, 'green'), (0.75, 'amber'), (0.9, 'red')))]
        elif i <= 4:
            slot = (W - px(8)) // 4
            page.append(dict(kind='value', ch=i, name=str(name), label=str(name).upper(), fmt=fmt, width=wide,
                             at=(px(8) + (i - 1) * slot, px(160)), size=fitted('sans-semibold', 20, wide, slot)))
    return page


def _display_screen(root, pos, named, clock, o, seed, data):
    """A small colour screen with a page. px: its picture elements, size_mm: the lit area. page: a list of items,
    places in screen pixels from the top left:
      dict(kind='text', text=, at=(x, top), size=, color=, align=)                        standing words
      dict(kind='box', box=(x, top, w, h), color=)                                        a standing block or rule
      dict(kind='digits', ch=, fmt=, at=, size=, color=, align=, width=)                  large figures that follow a channel
      dict(kind='value', ch=, fmt=, label=, unit=, at=, size=)                            a small labelled value
      dict(kind='bar', ch=, lo=, hi=, box=, n=, zones=)                                   a bar of n blocks
      dict(kind='lamps', ch=, lo=, hi=, box=, n=, colors=)                                a row of n round lamps
      dict(kind='lamp', ch=, above= | below=, at=, size=, color=, label=)                 one lamp with a word
      dict(kind='band', ch=, above= | below=, text=, box=, color=, blink_hz=)             a warning band with dark words
    ch: a channel's name, its place in the list given, or (values, rate). Every item may have name= (read_back's key).
    The page is painted in the order it is written: an item lies in front of every item written before it."""
    frames, t, fps = clock
    W, H = (int(v) for v in o.pop('px', (320, 240)))
    o.pop('seen_m', None)                            # a screen is its own pixels: a nearer camera sees them, not finer type
    w_mm, h_mm = (float(v) for v in o.pop('size_mm', (70.08, 52.56)))
    # Dynamic tiles must use the same pixel-to-surface transform as the page
    # behind them, including when the caller specifies non-square pixels.
    pitch, pitch_y = w_mm / W, h_mm / H
    cam, refresh, shutter = o.pop('camera', None), o.pop('refresh_hz'), o.pop('shutter')
    page, cuts, hold_all = o.pop('page', None), _cuts(clock, refresh), _between(o, 'hold')
    if not page:
        # _sources retains each named tuple in its original slot. Unnamed inputs
        # also need a label or the next channel's name moves onto the wrong value.
        names = [next((k for k, v in named.items() if v is src), 'CH %d' % (i + 1)) for i, src in enumerate(pos)]
        page = _auto_page(names, pos, W, H)
    rgb = np.empty((H, W, 3), np.float32)
    rgb[...] = _ui(o.pop('ground', 'black'))
    zf, through = _housing(root, w_mm + 3.0, h_mm + 3.0, o, (1, 1, 1), window='clear', border=4.0, proud=1.5, recess=1.0, seed=seed)
    s, lv = _level(o, 1.0, through)
    items, keys, count = [], 0, [0]

    def chan(it):
        ch = it['ch']
        return named[ch] if isinstance(ch, str) and ch in named else pos[ch] if isinstance(ch, (int, np.integer)) else _source(ch, data)

    def lay(cov, color, gain=1.0):
        rgb[...] = rgb * (1 - cov[..., None]) + _ui(color)[None, None, :] * gain * cov[..., None]

    def words(text, x, top, size, color='white', align='left', face='sans-semibold'):
        cov = np.zeros((H, W), np.float32)
        _text(cov, str(text), face, size, x, H - top - size, align)
        lay(cov, color)

    def block(x, top, w, h, shape='block'):
        cov = np.zeros((H, W), np.float32)
        if shape == 'disc':
            _draw(cov, _loop(_circle(x + w / 2.0, H - top - h / 2.0, min(w, h) / 2.0 - 0.5, 40)))
        else:
            cov[max(0, H - top - h):max(0, H - top), max(0, x):max(0, x + w)] = 1
        return cov

    def cell(item, i, quad, tw, th, x0, top, color, code, was=None, mix=None, span=None):
        if x0 < 0 or x0 + tw > W or top < 0 or top + th > H:
            raise ValueError('panels: field %r extends outside the %d x %d screen' % (item, W, H))
        ob = _part(root, 'i%02d_%02d' % (len(items), i), quad, at=((-w_mm / 2 + (x0 + tw / 2.0) * pitch) / 1000.0,
                                                                   (h_mm / 2 - (top + th / 2.0) * pitch_y) / 1000.0, zf + 1.3e-4 + 4.0e-6 * len(items)))
        ob['pn_cell'], ob['pn_item'] = i, item
        px0, pw = (x0, tw) if span is None else (x0 - span[0], span[1])       # a cell that shows part of a tile
        ob['pnc'], ob['pno'] = [float(v) for v in _ui(color)], [float(px0), float(H - top - th), float(pw), float(th)]
        count[0] += _cell_keys(ob, frames, code, was, mix)

    def cmat(img, ac, ar):
        return _mat_lamps(img, ac, ar, None, s, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), interp='Closest', alpha=True, tft=(pitch, cam))

    def held(it):
        return it['between'] == 'hold' if 'between' in it else hold_all

    def share(it, src, m):
        x = _latch(src, _moment(clock, refresh, m), refresh, held(it))
        lo, hi = float(it.get('lo', src[0].min())), float(it.get('hi', src[0].max()))
        return np.clip((x - lo) / ((hi - lo) or 1.0), 0, 1)

    def active(it, src, m):
        x = _latch(src, _moment(clock, refresh, m), refresh, held(it))
        on = (x > it['above']) if 'above' in it else (x < it['below']) if 'below' in it else (x > 0.5)
        hz = it.get('blink_hz')
        return (on & ((np.floor(np.asarray(m) * hz * 2 + 1e-6) % 2 == 0) if hz else True)).astype(np.int64)[:, None]

    for it in page:
        kind = it['kind']
        name = str(it.get('name') or it.get('ch') if isinstance(it.get('ch'), str) else it.get('name') or '%s%d' % (kind, len(items)))
        used = {n for n, _ in items}
        if name in used:
            prefix = name = '%s.%s' % (name, kind)
            suffix = 2
            while name in used:
                name = '%s.%d' % (prefix, suffix)
                suffix += 1
        color = it.get('color', 'white')
        if kind == 'text':
            words(it['text'], it['at'][0], it['at'][1], int(it.get('size', 10)), color, it.get('align', 'left'), it.get('face', 'sans-semibold'))
            continue
        if kind == 'box':
            lay(block(*it['box']), color)
            continue
        src = chan(it)
        if kind in ('digits', 'value'):
            size = int(it.get('size', 48 if kind == 'digits' else 16))
            face, fmt = it.get('face', 'sans-bold' if kind == 'digits' else 'sans-semibold'), it.get('fmt', '{:.0f}')
            (x, top), small = it['at'], max(7, int(round(size * 0.5)))
            img, tw, th, ac, ar, base = _type_atlas(face, size)
            n = int(it.get('width') or len(_format(fmt, [float(_latch(src, t[:1], refresh, held(it))[0])], {})))
            if it.get('label'):
                words(it['label'], x, top, small, 'grey')
                top += small + max(3, small // 2)
            args = (fmt, n, 1, refresh, it.get('overflow', '-'))
            codes, was, mix, _ = _over_shutter(clock, cuts, lambda m, src=src, args=args, it=it: _text_cells(
                'matrix', [src], {}, _moment(clock, refresh, m), *args, hold=held(it))[0])
            # The matrix alphabet can contain characters absent from the chosen face.
            face_of(face).need(''.join(_matrix_char(int(c)) for c in np.union1d(codes, was)))
            # a point or a colon that never leaves its place gets half a cell, as figures are set
            slim = [bool(np.isin(codes[:, i], [_matrix_code(c) for c in '.:,']).all()) for i in range(n)]
            half = (tw + 1) // 2
            widths = [half if sl else tw for sl in slim]
            align = it.get('align', 'left')
            x0 = x - sum(widths) if align == 'right' else x - sum(widths) // 2 if align == 'center' else x
            if it.get('unit'):
                words(it['unit'], x0 + sum(widths) + max(2, size // 6), top + size - small, small, 'grey')
            mat = cmat(img, ac, ar)
            quad = _quad('PN_cell', tw * pitch, th * pitch_y, mat)
            quad_slim = _quad('PN_cell', half * pitch, th * pitch_y, mat, ((tw - half) / 2.0 / tw, (tw + half) / 2.0 / tw))
            for i in range(n):
                cell(name, i, quad_slim if slim[i] else quad, widths[i], th, x0 + sum(widths[:i]), top + size + base - th, color, codes[:, i], was[:, i], mix[:, i],
                     span=((tw - half) / 2.0, tw) if slim[i] else None)
        elif kind in ('bar', 'lamps'):
            (x, top, w, h), n = it['box'], int(it.get('n', 20 if kind == 'bar' else 8))
            gap = int(it.get('gap', 1 if kind == 'bar' else max(2, h // 3)))
            sw = h if kind == 'lamps' else (w - (n - 1) * gap) // n
            shape = 'disc' if kind == 'lamps' else 'block'
            now, was, mix, _ = _over_shutter(clock, cuts, lambda m, src=src, it=it, n=n: (
                np.arange(n)[None, :] < np.floor(share(it, src, m) * n + 0.5)[:, None]).astype(np.int64))
            img, _, _, ac, ar = _shape_atlas(shape, sw, h)
            quad = _quad('PN_cell', sw * pitch, h * pitch_y, cmat(img, ac, ar))
            zones = it.get('zones') or ((0.0, color if 'color' in it else 'green'),)
            for i in range(n):
                col = it['colors'][i % len(it['colors'])] if it.get('colors') else [c for a, c in zones if (i + 0.5) / n >= a][-1]
                lay(block(x + i * (sw + gap), top, sw, h, shape), col, 0.10)
                cell(name, i, quad, sw, h, x + i * (sw + gap), top, col, now[:, i], was[:, i], mix[:, i])
        elif kind == 'lamp':
            (x, top), size = it['at'], int(it.get('size', 10))
            lay(block(x, top, size, size, 'disc'), color, 0.10)
            if it.get('label'):
                words(it['label'], x + size + max(3, size // 3), top + (size - int(size * 0.8)) // 2, int(size * 0.8), 'grey')
            img, _, _, ac, ar = _shape_atlas('disc', size, size)
            now, was, mix, _ = _over_shutter(clock, cuts + ([(2.0 * it['blink_hz'], 0.0)] if it.get('blink_hz') else []), lambda m, src=src, it=it: active(it, src, m))
            cell(name, 0, _quad('PN_cell', size * pitch, size * pitch_y, cmat(img, ac, ar)), size, size, x, top, color, now[:, 0], was[:, 0], mix[:, 0])
        elif kind == 'band':
            x, top, w, h = it['box']
            cut = np.zeros((h, w), np.float32)
            cap = int(it.get('size', round(h * 0.5)))
            _text(cut, str(it.get('text', '')), 'sans-bold', cap, w / 2.0, (h - cap) / 2.0, 'center')
            img, _, _, ac, ar = _shape_atlas('block', w, h, cut)
            now, was, mix, _ = _over_shutter(clock, cuts + ([(2.0 * it['blink_hz'], 0.0)] if it.get('blink_hz') else []), lambda m, src=src, it=it: active(it, src, m))
            cell(name, 0, _quad('PN_cell', w * pitch, h * pitch_y, cmat(img, ac, ar)), w, h, x, top, it.get('color', 'red'), now[:, 0], was[:, 0], mix[:, 0])
        else:
            raise ValueError('panels.display: a page item is text, box, digits, value, bar, lamps, lamp or band; got %r' % (kind,))
        items.append([name, kind])
    leak = (0.0016 * s, 0.0018 * s, 0.0022 * s)        # the backlight is never quite shut off: black is a dark grey in the dark
    img = _image('page', np.dstack([_srgb(rgb), np.ones((H, W), np.float32)]), srgb=True)
    _part(root, 'face', _quad('PN_face', w_mm + 3.0, h_mm + 3.0, _mat_plain('screen_edge', (0.006, 0.006, 0.007), 0.25)), at=(0, 0, zf + 5e-5))
    pg = _part(root, 'page', _quad('PN_page', w_mm, h_mm, _mat_page(img, s, leak, pitch, cam)), at=(0, 0, zf + 1e-4))
    pg['pno'] = [0.0, 0.0, float(W), float(H)]
    return dict(px=[W, H], size_mm=[w_mm, h_mm], items=items, refresh_hz=refresh, keys=count[0], level=lv)


# ---------------------------------------------------------------------- the two calls
_KINDS = {'seg7': (lambda *a: _display_text('seg7', *a), 5.0), 'matrix': (lambda *a: _display_text('matrix', *a), 5.0),
          'lcd': (lambda *a: _display_text('lcd', *a), 4.0), 'bar': (_display_bar, 0.0), 'screen': (_display_screen, 0.0),
          'gauge': (_display_gauge, 0.0), 'counter': (_display_counter, 0.0), 'clock': (_display_clock, 0.0)}


def display(kind, channels=None, data=None, name=None, frames=None, fps=None, frames_before=0, first_frame=1, refresh_hz=None,
            shutter=None, seed=0, shot=None, handle=None, position=None, **opt):
    """A read-out that shows channels of data, frame by frame, from keys in the file. kind:
      'seg7'     seven-segment digits: fmt='{:5.1f}', digits=, digit_mm=14.2, tech='led'|'lcd'|'vfd', color=
      'matrix'   5 x 7 dot characters: fmt=, cells=, rows=, dot_mm=, tech='led'|'vfd', color=
      'lcd'      a character LCD: fmt=[one per row] or one with \\n, cells=16, rows=2, backlight='green'|'blue'|'amber'|None
      'bar'      a row of LED bars: lo=, hi=, segments=10, zones=((share, colour), ...)
      'screen'   a small colour screen with a page (see _display_screen): px=(320, 240), size_mm=, page=[...]
      'gauge'    a needle over a dial: lo=, hi=, unit=, title=, size_mm=52, major=, minor=, zones=[(from, to, colour)],
                 response_hz=4 (None: no lag), zeta=0.7, face='dark'|'light', glow= (lit from behind), rim='black'|'chrome'
      'counter'  number drums: digits=5, decimals=0, digit_mm=5, roll='smooth'|'step'
      'clock'    style='hands'|'digits', start='10:08:00' (with no channel it runs on the scene's clock)
    channels: (values, rate), (values, rate, t0), a name with data= (what kit/channels.load gives, or the data
    folder's path; 'name[2]' is one column of a channel with several), or a list or dict of those (a format
    then names them: 'P {p:4.1f}').
    Time. Frame f of a shot with frames_before frames of earlier shots is second (frames_before + f -
    first_frame) / fps of the scene's clock, as kit/channels.py says. shot=channels.shot(out, sid) gives
    frames_before, fps and the frames that must be right (the shot's and its handles'); or frames=(first, last).
    With neither, every frame the data covers is baked (see _clock): a read-out made before its shot is known is
    right on the shot's frames and handles as long as the data reaches. A frame the data does not cover is never
    baked: it is dark there and read_back refuses it. refresh_hz: how often the read-out takes a new reading
    (seg7 and matrix 5, lcd 4 a second, so they run up to a refresh behind the channel, as real ones do; 0, the
    default of the others: every frame shows its own moment). between='hold'|'line': how the channel is read
    between two steps (see _between). shutter, position: the camera's (default: the scene's); a change while
    the shutter is open leaves both glyphs in the frame, each by its share of the open time. Whatever of this
    differs from the scene when the file is saved is baked again then (see settle).
    level= or nits=: how bright. window='smoke'|'red'|'clear'|None, smear=0..1, bezel=colour, border_mm,
    proud_mm, recess_mm, seen_m. at=, normal=, up=, parent=, collection=, turn_deg=: where it goes. Returns the
    root object; read_back(root, frame) says what it shows."""
    if kind not in _KINDS:
        raise ValueError('panels.display: kind is one of %s; got %r' % (', '.join(_KINDS), kind))
    make, habit = _KINDS[kind]
    recipe = dict(kind=kind, channels=channels, data=data, refresh_hz=refresh_hz, seed=seed, opt=dict(opt))
    auto = opt.get('level') is None and opt.get('nits') is None
    data = _folder(data)
    pos, named = _sources(channels, data)
    if not pos and kind != 'clock':
        raise ValueError('panels.display(%r): give the channel it shows' % kind)
    more = [_source(opt['on'], data)] if opt.get('on') is not None else []
    for it in opt.get('page') or ():                 # channels a page's items bring themselves
        ch = it.get('ch')
        if ch is not None and not isinstance(ch, (int, np.integer)) and not (isinstance(ch, str) and ch in named):
            more.append(_source(ch, data))
    clock = _clock(pos + list(named.values()) + more, frames, fps, frames_before, first_frame, shot, handle, shutter, position)
    opt['refresh_hz'] = habit if refresh_hz is None else float(refresh_hz)
    opt['shutter'] = clock.shutter
    root = _root(_name(name, kind), _place(opt))
    facts = make(root, pos, named, clock, opt, seed, data)
    if opt:
        raise TypeError('panels.display(%r) has no option %s' % (kind, ', '.join(sorted(opt))))
    lit = kind in ('seg7', 'matrix', 'lcd', 'bar', 'screen') or facts.get('style') == 'digits'
    if lit and clock.cover is not None:
        for ob in root.children:
            if 'pn_cell' in ob.keys():
                _dark_outside(ob, int(clock[0][0]), int(clock[0][-1]))
    given = channels if isinstance(channels, (list, tuple)) and not _is_pair(channels) else [channels]
    if isinstance(channels, dict) and not ('values' in channels and 'rate' in channels):
        given = list(channels.values())
    names = [c for c in given if isinstance(c, str)]         # the channels it was given by name, for whoever holds the file to the data
    bake = clock.note(shutter=lit)
    _note(root, kind='display', show=kind, frames=bake['frames'] or [int(clock[0][0]), int(clock[0][-1])], fps=clock[2], bake=bake,
          channels=names, fonts=_font_digests(), light='film' if auto else 'scene', **facts)
    if auto:
        _lit(root)
    _remember(root, bake, lambda old, time: _again(old, lambda nm: display(
        recipe['kind'], recipe['channels'], data=recipe['data'], name=nm, refresh_hz=recipe['refresh_hz'], seed=recipe['seed'],
        **time, **dict(recipe['opt']))))
    return root


def _folder(data):
    """data= as a read-out takes it: what kit/channels.load gives, or the path of a data folder (its
    data/channels.npz is then read here with numpy alone: rate, t0 and one array c_<name> for every channel)."""
    if not isinstance(data, (str, os.PathLike)):
        return data
    path = os.path.join(str(data), 'data', 'channels.npz')
    if not os.path.isfile(path):
        path = os.path.join(str(data), 'channels.npz')
    if not os.path.isfile(path):
        raise FileNotFoundError('panels: no data/channels.npz in %s' % (data,))
    return _Folder(path)


class _Folder:
    """The channels of a data folder by name, read from its channels.npz."""

    def __init__(self, path):
        z = np.load(path)
        self.rate, self.t0 = float(z['rate']), float(z['t0'])
        self.c = {k[2:]: np.asarray(z[k], np.float64) for k in z.files if k.startswith('c_')}

    def __getitem__(self, name):
        if name not in self.c:
            raise KeyError('panels: the data has no channel %r (it has: %s)' % (name, ', '.join(sorted(self.c))))
        return self.c[name]


def _dark_outside(ob, lo, hi):
    """A cell that gives light is dark on the frames nobody gave it data for, so that nothing made up is shown
    there: its brightness pnv[3] is keyed to 0 just before the first baked frame and just after the last."""
    fc = _find_curve(ob, '["pnv"]', 3)
    pts = [] if fc is None else [(k.co.x, k.co.y) for k in fc.keyframe_points if lo < k.co.x <= hi]
    first = float(ob['pnv'][3]) if fc is None else float(fc.evaluate(lo))
    pts = [(lo - 1, 0.0), (lo, first)] + pts + [(hi + 1, 0.0)]
    _keys(ob, '["pnv"]', 3, [p[0] for p in pts], [p[1] for p in pts], 'CONSTANT')
    _poke(ob, '["pnv"]', 3, first)


# ---------------------------------------------------------------------- the time a thing was baked for
_recipes = {}                # in this process only: how each read-out and each driven thing was made, to bake it again


def _remember(ob, bake, again):
    _recipes[ob.name] = (bake, again)
    _hook()


def _hook():
    """Have Blender call panels before it writes a file, and before it renders or changes the frame (once; the
    handlers stay when another file is opened). They run in the process that builds; the farm has Python off."""
    import bpy
    H = bpy.app.handlers
    for where, fn in ((H.save_pre, _pn_before_save), (H.render_init, _pn_before_render), (H.frame_change_pre, _pn_before_render)):
        if not any(getattr(h, '__name__', '') == fn.__name__ for h in where):
            where.append(H.persistent(fn))


_lit_for = [None]        # the gain every light at its default level was last set for; None: something was made since


def _film_gain(scene=None):
    """What a light must be multiplied by to sit at a fixed value on film: the film's exposure taken out."""
    import bpy
    return float(2.0 ** -(scene or bpy.context.scene).view_settings.exposure)


def _lit(root, gain=None):
    """Turn the lights of one made thing to the film's exposure: the colour alpha of its objects (see _T.pbr)."""
    gain = _film_gain() if gain is None else gain
    for ob in [root] + list(root.children_recursive):
        ob.color[3] = gain
    _lit_for[0] = None                               # not every thing is known to stand at one gain any more
    _hook()


def light(scene=None):
    """Set every read-out, lamp and lit switch that was made without level= or nits= for the scene's exposure
    (scene.view_settings.exposure): its light then sits at its default value on film, 1.0 for a screen or a
    lamp, whatever the place is exposed for. Panels calls it before every save, and at a frame change or the
    start of a render when the exposure is another than last time (the look is decided after the set is made);
    a thing made with level= or nits= keeps that scene value. Returns the number of things set."""
    import bpy
    gain, n = _film_gain(scene), 0
    for ob in bpy.data.objects:
        if 'pn' in ob.keys() and note_of(ob).get('light') == 'film':
            _lit(ob, gain)
            n += 1
    _lit_for[0] = gain
    return n


def _pn_before_render(scene=None, *_):
    """At a frame change and at the start of a render in the process that builds: the lights at their default
    level are set for the film's exposure if it is not the one they were last set for. The build renders its
    check pictures before it saves; without this they would show the light of the moment the set was made,
    and the farm another."""
    try:
        import bpy
        scene = scene if isinstance(scene, bpy.types.Scene) else bpy.context.scene
        if _lit_for[0] != _film_gain(scene):
            light(scene)
    except Exception as e:                           # a frame change must not die here; the sentence says what happened
        _warn('PANELS: the lights could not be set for the exposure: %s: %s' % (type(e).__name__, e), flush=True)


def _pn_before_save(*_):
    """Before a file is written: what was baked for another time than the scene now has (a set made before the
    build decided the shot's frames and shutter) is baked again, and what cannot be is said in the log and
    written on the scene as scene['pn_stale'], which a later step can read without this module. The lights at
    their default level are set for the film's exposure."""
    import bpy
    sc = bpy.context.scene
    light(sc)
    if not _baked():
        return
    try:
        left = settle(sc)
    except Exception as e:                           # a save must not die here; the sentence says what happened
        left = ['panels could not check its read-outs before the save: %s: %s' % (type(e).__name__, e)]
    for line in left:
        _warn('PANELS: ' + line, flush=True)
    if left:
        sc['pn_stale'] = '\n'.join(left)
    elif 'pn_stale' in sc.keys():
        del sc['pn_stale']


def _baked():
    """Every thing in the open file that panels baked for a time: (the object, its bake note)."""
    import bpy
    out = []
    for ob in bpy.data.objects:
        if 'pn' in ob.keys():
            bake = note_of(ob).get('bake')
            if bake:
                out.append((ob, bake))
    return out


def _wanted(scene, handle, frames_before, shot):
    """What the scene (or a shot of kit/channels.shot) asks of a bake: fps, shutter, position, the frames that
    are rendered with their handles, and the frames before the shot if that is known."""
    r = scene.render
    want = dict(fps=float(r.fps / r.fps_base), shutter=round(float(r.motion_blur_shutter), 6) if r.use_motion_blur else 0.0,
                position=r.motion_blur_position, need=(scene.frame_start - int(handle), scene.frame_end + int(handle)), before=frames_before)
    if shot is not None:
        h = int(shot.get('handle', handle))
        want.update(fps=float(shot.get('fps', want['fps'])), need=(1 - h, int(shot['frames']) + h), before=int(shot['before']))
    return want


def _why_stale(ob, b, want):
    out, name = [], ob.name
    if abs(b['fps'] - want['fps']) > 1e-6:
        out.append('%s is baked for %g frames a second; the scene has %g' % (name, b['fps'], want['fps']))
    if b.get('shutter') is not None:
        if abs(b['shutter'] - want['shutter']) > 1e-4:
            out.append('%s is baked for a shutter open %g of a frame; the scene has %g' % (name, b['shutter'], want['shutter']))
        elif want['shutter'] > 0 and b.get('position') != want['position']:
            out.append('%s is baked for a shutter at %s of the frame; the scene has %s' % (name, b.get('position'), want['position']))
    fixable = bool(out)                              # what a new bake from the same data can put right
    if b.get('frames') and (want['need'][0] < b['frames'][0] or want['need'][1] > b['frames'][1]):
        miss = want['need'][0] if want['need'][0] < b['frames'][0] else b['frames'][1] + 1
        fixable = fixable or bool(b.get('need'))
        out.append('%s is baked for frames %d to %d, as far as its data reaches; the shot is rendered from %d to %d, and frame %d has no data' % (
            name, b['frames'][0], b['frames'][1], want['need'][0], want['need'][1], miss))
    if want['before'] is not None and b['before'] != want['before']:
        fixable = True
        out.append('%s is baked with %d frames before the shot; the shot has %d' % (name, b['before'], want['before']))
    return out, fixable


def stale(scene=None, handle=0, frames_before=None, shot=None):
    """What in the open file was baked for another time than the scene's: a list of sentences, empty when every
    read-out and driven thing fits. It reads only the file (the notes panels wrote), so it also works on a saved
    file with scripts off. handle: the frames rendered before the first and after the last (the contract's).
    frames_before or shot=channels.shot(out, sid): also hold the bake to the shot's place on the scene's clock."""
    import bpy
    want = _wanted(scene or bpy.context.scene, handle, frames_before, shot)
    return [line for ob, b in _baked() for line in _why_stale(ob, b, want)[0]]


def check(scene=None, handle=0, frames_before=None, shot=None):
    """Raise ValueError with what `stale` says, if it says anything."""
    lines = stale(scene, handle, frames_before, shot)
    if lines:
        raise ValueError('panels: ' + '; '.join(lines))


def settle(scene=None, handle=0, frames_before=None, shot=None):
    """Bake again what `stale` names, for the scene as it is now (or for the shot given): in the process that
    made the things, each is made again from what it was made of, with the scene's frames a second, shutter and
    shutter position, and with the shot's frames before it and frames to cover where a shot is given. A shot's
    module calls panels.settle(shot=channels.shot(out, sid)) once; panels also calls settle(scene) itself before
    every save. Lit cells are rekeyed in place. Other read-outs can be replaced by a new object in the same
    place. Look them up by name afterwards. Returns the sentences for what is still stale (made in another
    process, or the data does not reach), and never guesses."""
    import bpy
    scene = scene or bpy.context.scene
    want, said = _wanted(scene, handle, frames_before, shot), []
    for ob, b in _baked():
        why, fixable = _why_stale(ob, b, want)
        rec = _recipes.get(ob.name)
        if not why or not fixable or rec is None or rec[0] != b:
            continue                                 # nothing to do, or not made in this process: stale() below says it
        need = None                                  # the frames that must be right: the shot's; else what the maker asked, and the scene's
        if shot is not None:
            need = want['need']
        elif b.get('need'):
            need = (min(b['need'][0], want['need'][0]), max(b['need'][1], want['need'][1]))
        time = dict(fps=want['fps'], shutter=want['shutter'], position=want['position'], first_frame=b['first'],
                    frames_before=b['before'] if want['before'] is None else want['before'], frames=need)
        try:
            rec[1](ob, time)
        except ValueError as e:
            said.append('%s could not be baked again: %s' % (ob.name, e))
    return said + stale(scene, handle, frames_before, shot)


def _discard(old):
    """Take a read-out out of the file with its parts, and the meshes and actions nothing else uses."""
    import bpy
    obs = [old] + list(old.children_recursive)
    meshes = {o.data for o in obs if isinstance(o.data, bpy.types.Mesh)}
    acts = {o.animation_data.action for o in obs if o.animation_data is not None and o.animation_data.action is not None}
    for o in obs:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in meshes:
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for a in acts:
        if a.users == 0:
            bpy.data.actions.remove(a)


def _retime_cells(old, make):
    """A read-out of lit cells baked again where it stands: only what its cells are keyed to changes (their pnv),
    taken from one made again and thrown away. The objects stay, with the motion steps a build raised on them,
    what wear wrote on them and what an author hung on them or on their parts."""
    new = make(old.name)
    recipe = _recipes.pop(new.name)
    try:
        cells = {c['pn_part']: c for c in _cells(old)}
        fresh = {c['pn_part']: c for c in _cells(new)}
        if cells.keys() != fresh.keys():
            raise ValueError('the cells of the display changed')
        path = '["pnv"]'
        for part, src in fresh.items():
            dst = cells[part]
            dst['pnv'] = list(src['pnv'])
            for i, v in enumerate(src['pnv']):
                fc = _find_curve(src, path, i)
                if fc is None:
                    _keys(dst, path, i, [0], [v])
                else:
                    xy = [k.co[:] for k in fc.keyframe_points]
                    _keys(dst, path, i, *zip(*xy))
        old['pn'] = new['pn']
        _recipes[old.name] = recipe
    finally:
        _discard(new)
    return old


def _again(old, make):
    """Replace a read-out by one made again: same name, same place, same parent, same collections; what an author
    hung on the old one hangs on the new one (also a mark or a label of this module: only the read-out's own parts
    are made again). A read-out of lit cells is keyed again in place instead (_retime_cells). Returns the root."""
    if note_of(old)['bake'].get('shutter') is not None:
        return _retime_cells(old, make)
    name, parent, basis, inverse = old.name, old.parent, old.matrix_basis.copy(), old.matrix_parent_inverse.copy()
    cols = list(old.users_collection)
    props = {k: (old[k].to_list() if hasattr(old[k], 'to_list') else old[k]) for k in old.keys()}
    hung = [(c, c.matrix_parent_inverse.copy()) for c in old.children if 'pn_part' not in c.keys()]
    for c, _ in hung:
        c.parent = None
    old.name = name + '.old'                          # the name is free for the new one; the old one goes when the new one stands
    for c in old.children_recursive:
        c.name = c.name + '.old'
    try:
        new = make(name)
    except Exception:
        old.name = name
        for c in old.children_recursive:
            c.name = c.name[:-4] if c.name.endswith('.old') else c.name
        for c, inv in hung:
            c.parent, c.matrix_parent_inverse = old, inv
        raise
    steps = max(o.cycles.motion_steps for o in [old] + list(old.children_recursive))   # what a build raised for a fast carrier (channels.bind_shot) holds for the new one
    _discard(old)
    new.parent, new.matrix_parent_inverse, new.matrix_basis = parent, inverse, basis
    for o in [new] + list(new.children_recursive):       # in the collections the old one was in (a build may sort things after making them)
        o.cycles.motion_steps = max(o.cycles.motion_steps, steps)
        for col in cols:
            if o.name not in col.objects:
                col.objects.link(o)
        for col in list(o.users_collection):
            if cols and col not in cols:
                col.objects.unlink(o)
    for k, v in props.items():                       # what others wrote on it; what panels writes is already new
        if k not in new.keys():
            new[k] = v
    for c, inv in hung:
        c.parent, c.matrix_parent_inverse = new, inv
    return new


def _nearest_mark(angle, start, units):
    """Nearest tick, rounding a half tick forward even after float32 key storage."""
    x = (start - angle) * units / math.tau
    midway = math.floor(x) + 0.5
    if float(np.float32(start - math.tau * midway / units)) == angle:
        x = midway
    return math.floor(x + 0.5) % units


def read_back(display, frame, blend=False):
    """What a read-out shows at a frame, read from the keys in the file (not from what was asked for): the text of
    'seg7', 'matrix' and 'lcd' (rows joined by \\n; blank when it is off), the number of lit bars of 'bar', a dict
    {item: text, count or True / False} of 'screen', the value under the needle of 'gauge', the digits nearest the
    window of 'counter' ('00412', '0041.2'), 'HH:MM:SS' of 'clock' (hands: the hour 00 to 11). A lamp or a control
    made here: its level 0..1 or its state. A frame that was never baked (the data did not reach it) is refused
    with ValueError: the file shows nothing true there. Where a cell holds two glyphs in a frame (a change while
    the shutter was open, a liquid crystal that is turning) the answer is the one with the larger share of the
    picture, which for a slow crystal is the old one on the frame of the change. blend=True, for 'seg7',
    'matrix' and 'lcd': (that text, the other text, the smallest share the first has in any cell; 1.0: no other).
    It reads the keys, not the picture: what covers a read-out in the scene it cannot know."""
    n = note_of(display)
    show = n.get('show', n.get('kind'))
    span = (n.get('bake') or {}).get('frames')
    if span and not span[0] <= frame <= span[1]:
        raise ValueError('panels.read_back: %s is baked for frames %d to %d, as far as its data reaches; frame %s has no data' % (
            display.name, span[0], span[1], frame))
    raw = lambda ob, i=0: _value(ob, '["pnv"]', i, frame)
    # A cell holds two glyphs and the first one's share. What it shows is the one with the larger share: a liquid
    # crystal that has only begun to turn still shows the old glyph, and so must the answer.
    val = lambda ob, i=0: raw(ob, i) if i else raw(ob, 0 if raw(ob, 2) >= 0.5 else 1)
    turn = lambda ob, axis: _value(ob, 'rotation_euler', axis, frame)
    if show in ('seg7', 'matrix', 'lcd') or (show == 'clock' and n.get('style') == 'digits'):
        cells = _cells(display)
        codes = [int(round(val(c))) if val(c, 3) > 0.5 else 0 for c in cells]
        per = n['cells']

        def text(codes):
            rows = [codes[i:i + per] for i in range(0, len(codes), per)]
            return '\n'.join(_seg_text(r) if show in ('seg7', 'clock') else ''.join(_matrix_char(c) for c in r) for r in rows)
        if not blend:
            return text(codes)
        other = [int(round(raw(c, 1 if raw(c, 2) >= 0.5 else 0))) if val(c, 3) > 0.5 else 0 for c in cells]
        return text(codes), text(other), min([max(raw(c, 2), 1 - raw(c, 2)) for c, a, b in zip(cells, codes, other) if a != b] or [1.0])
    if show == 'bar':
        return sum(1 for c in _cells(display) if val(c) > 0.5)
    if show == 'screen':
        out = {}
        for name, kind in n['items']:
            cells = _cells(display, name)
            if kind in ('digits', 'value'):
                out[name] = ''.join(_matrix_char(int(round(val(c)))) for c in cells)
            elif kind in ('bar', 'lamps'):
                out[name] = sum(1 for c in cells if val(c) > 0.5)
            else:
                out[name] = val(cells[0]) > 0.5
        return out
    if show == 'gauge':
        return n['lo'] + (n['start_deg'] - math.degrees(turn(_child(display, 'needle'), 2))) / n['sweep_deg'] * (n['hi'] - n['lo'])
    if show == 'counter':
        d = ''.join(str(_nearest_mark(turn(c, 0), 0, 10)) for c in _cells(display))
        return d[:len(d) - n['decimals']] + '.' + d[len(d) - n['decimals']:] if n['decimals'] else d
    if show == 'clock':
        part = lambda name, turn_s: ((math.pi / 2 - turn(_child(display, name), 2)) / (2 * math.pi) * turn_s) % turn_s
        # Read a single carry. The longer hands specify the nearest minute and
        # hour consistent with the smaller units already read.
        sec = _nearest_mark(turn(_child(display, 'second'), 2), math.pi / 2, 60)
        minute = round((part('minute', 3600.0) - sec) / 60) % 60
        hour = round((part('hour', 43200.0) - 60 * minute - sec) / 3600) % 12
        return '%02d:%02d:%02d' % (hour, minute, sec)
    if show == 'lamp':
        return _value(_child(display, 'glow'), '["pnv"]', 3, frame)
    if 'states' in n:
        return _state_at(display, frame)
    raise ValueError('panels.read_back: %s is not a read-out, a lamp or a control made by panels' % display.name)


# ====================================================================== controls
# Real sizes, in millimetres. A miniature toggle has a 1/4 inch (6.35) bushing, an 8 mm nut and a lever that
# stands 10 to 11 mm out; the standard one a 15/32 inch (11.9) bushing and a 17 mm lever. Pilot lamps and push
# buttons go in 8, 12, 16 or 22 mm holes. A knob for a 6 mm shaft is 12 to 25 mm across.
_METAL = {'chrome': ((0.80, 0.80, 0.82), 0.10), 'nickel': ((0.62, 0.61, 0.58), 0.26), 'zinc': ((0.55, 0.56, 0.58), 0.36),
          'brass': ((0.72, 0.52, 0.20), 0.24), 'black': ((0.03, 0.03, 0.032), 0.34), 'gold': ((0.83, 0.62, 0.22), 0.2)}
_PLASTIC = {'black': (0.018, 0.018, 0.02), 'red': (0.50, 0.02, 0.015), 'green': (0.02, 0.30, 0.06), 'yellow': (0.70, 0.52, 0.02),
            'blue': (0.02, 0.08, 0.45), 'white': (0.78, 0.78, 0.74), 'grey': (0.30, 0.31, 0.32), 'orange': (0.75, 0.22, 0.02),
            'amber': (0.75, 0.38, 0.02)}


def _metal(kind):
    c, r = _METAL[kind]
    return _mat_plain('ctl_' + kind, c, r, 1.0)


def _plastic(color, rough=0.32):
    c = _PLASTIC[color] if isinstance(color, str) else tuple(color)
    return _mat_plain('ctl_plastic', c, rough, 0.0, **{'Coat Weight': 0.15, 'Coat Roughness': 0.2})


def _turned(root, part, profile_mm, mat, seg=40, at=(0, 0, 0), wave=None, smooth=True, sharp=38, **kw):
    """A turned part under a root: profile [(radius, height)] in millimetres, from the bottom up."""
    v, f = _lathe([(r / 1000.0, z / 1000.0) for r, z in profile_mm], seg, wave)
    return _part(root, part, _mesh('PN_' + part, v, f, smooth=smooth, sharp_deg=sharp if smooth else None, mats=[mat]), at=at, **kw)


def _hexnut(root, part, af_mm, t_mm, hole_mm, mat, z_mm=0.0, turn_deg=0.0):
    """A hexagon nut on the panel: across flats af, thickness t; its corners are broken as a real nut's are."""
    rc = af_mm / math.sqrt(3.0)

    def wave(a, k):                                  # the upper rings are round where the corners are turned off
        flat = math.cos(math.pi / 6) / math.cos((a % (math.pi / 3)) - math.pi / 6)
        return flat if k < 2 else min(flat, 0.94) if k == 2 else 1.0
    prof = [(rc, z_mm), (rc, z_mm + t_mm * 0.72), (rc, z_mm + t_mm), (hole_mm / 2.0 + 0.15, z_mm + t_mm)]
    return _turned(root, part, prof, mat, seg=48, wave=wave, sharp=25, turn_deg=turn_deg)


def _pad_mesh(name, w_mm, l_mm, ztop, zbot_mm, mat, c_mm=0.35, ny=10):
    """A moulded cap w x l whose top follows ztop(y) (millimetres), with a broken edge and walls down to zbot."""
    xs = [-w_mm / 2, -w_mm / 2 + c_mm, 0.0, w_mm / 2 - c_mm, w_mm / 2]
    ys = [-l_mm / 2] + list(np.linspace(-l_mm / 2 + c_mm, l_mm / 2 - c_mm, ny)) + [l_mm / 2]
    nx, n = len(xs), len(ys)
    verts, faces = [], []
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            edge = i in (0, nx - 1) or j in (0, n - 1)
            verts.append((x / 1000.0, y / 1000.0, (ztop(min(max(y, ys[1]), ys[-2])) - (c_mm if edge else 0.0)) / 1000.0))
    for j in range(n - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    rim = [i for i in range(nx)] + [j * nx + nx - 1 for j in range(1, n)] + [(n - 1) * nx + i for i in range(nx - 2, -1, -1)] + [j * nx for j in range(n - 2, 0, -1)]
    base = len(verts)
    verts += [(verts[i][0], verts[i][1], zbot_mm / 1000.0) for i in rim]
    m = len(rim)
    faces += [(rim[(k + 1) % m], rim[k], base + k, base + (k + 1) % m) for k in range(m)]
    return _mesh(name, verts, faces, smooth=True, sharp_deg=35, mats=[mat])


def _mat_lens(color, strength, rings=True):
    """The lens of a lamp. Off, it is dark coloured plastic with a shine. On, the source behind it shows as a
    bright core where the lens faces the eye (it moves over the dome as the eye moves, as a lamp behind a lens
    does), the rest of the lens glows evenly, and the moulded rings of the lens show in both. The light is the
    object's property pnv[3] (0..1), so it can be keyed."""
    def make(t):
        col = _rgb(color)
        gain = strength * min(1.0, 1.3 / max(1e-3, sum(col)))      # a white lamp gives three colours' worth of light: turned down
        lvl = t.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='pnv').outputs['Alpha']
        face = t.node('ShaderNodeLayerWeight', {'Blend': 0.5}).outputs['Facing']
        core = t.math('POWER', t.math('SUBTRACT', 1.0, face, clamp=True), 7.0)
        co = t.node('ShaderNodeSeparateXYZ', {0: t.node('ShaderNodeTexCoord').outputs['Object']}).outputs
        rad = t.math('SQRT', t.math('ADD', t.math('MULTIPLY', co[0], co[0]), t.math('MULTIPLY', co[1], co[1])))
        ridge = t.math('SINE', t.math('MULTIPLY', rad, 9000.0 if rings else 0.0))
        # The lens glows in its own colour and the source behind it is a hotter spot of the same colour: a core
        # several times the lens, turned towards white, renders as a pastel disc (green goes mint, red pink).
        em = t.math('MULTIPLY', t.math('ADD', t.math('MULTIPLY', t.math('ADD', 1.0, t.math('MULTIPLY', ridge, 0.22)), 0.55 if rings else 0.6),
                                       t.math('MULTIPLY', core, 0.9 if rings else 0.4)), lvl)
        hot = t.mix(t.math('MULTIPLY', core, 0.12, clamp=True), col, (1.0, 0.95, 0.85))
        ins = {'Base Color': tuple(0.22 * v + 0.004 for v in col), 'Roughness': 0.12, 'Coat Weight': 0.5, 'Coat Roughness': 0.05,
               'Emission Color': hot, 'Emission Strength': t.math('MULTIPLY', em, gain)}
        if rings:
            ins['Normal'] = t.bump(ridge, 0.06)
        return t.out(t.pbr(**ins))
    return _mat(('lens', tuple(_rgb(color)), round(strength, 4), rings), make)


def _made(root, kind, states=None, state=None, ranges=None, cut=(6.5,), depth=12.0, **facts):
    """Write on a control what it is, how its states are set, and what a panel must cut for it."""
    root['pn_cut'], root['pn_depth'] = [float(v) for v in cut], float(depth)
    lens = any(m is not None and m.get('pn_of') == 'lens' for o in root.children_recursive if o.data is not None for m in o.data.materials)
    if lens:
        facts.setdefault('light', 'film')            # a lamp in it, at the default level: it follows the film's exposure
    _note(root, kind=kind, states=states or {}, order=list(states or {}), ranges=ranges or [], state=state, **facts)
    if facts.get('light') == 'film':
        _lit(root)
    if state is not None:
        set_state(root, state)
    return root


def _toggle_parts(root, k, metal='nickel'):
    d = 6.35 * k
    _hexnut(root, 'nut', 8.0 * k, 2.0 * k, d, _metal(metal))
    _turned(root, 'bush', [(d / 2, 2.0 * k), (d / 2, 3.9 * k), (d / 2 - 0.3 * k, 4.3 * k), (1.9 * k, 4.3 * k), (1.7 * k, 3.4 * k), (0.0, 3.4 * k)], _metal(metal))
    lever = _turned(root, 'lever', [(1.15 * k, 0.0), (1.15 * k, 3.0 * k), (1.45 * k, 8.6 * k), (1.55 * k, 10.4 * k), (1.35 * k, 11.3 * k), (0.8 * k, 11.8 * k), (0.0, 11.95 * k)],
                    _metal('chrome'), seg=24, at=(0, 0, 0.0026 * k))
    return lever, d


def toggle(state='down', size='mini', positions=2, name=None, **place):
    """A toggle switch: nut, bushing and a bat lever. size 'mini' (6.35 mm bushing) or 'standard' (12 mm).
    States 'up', 'down' and, with positions=3, 'mid'."""
    root = _root(_name(name, 'toggle'), place)
    k = {'mini': 1.0, 'standard': 1.85}[size]
    _, d = _toggle_parts(root, k)
    a = math.radians(14.0)
    states = {'up': [['lever', 'rotation_euler', 0, -a]], 'down': [['lever', 'rotation_euler', 0, a]]}
    if positions == 3:
        states['mid'] = [['lever', 'rotation_euler', 0, 0.0]]
    return _made(root, 'toggle', states, state, cut=(d + 0.3,), depth=13.0 * k, size=size)


def rocker(state='off', color='black', lit=None, marks=('I', 'O'), size_mm=(12.0, 18.0), name=None, **place):
    """A rocker switch in its snap-in frame. marks: what is printed on its two ends (top, bottom). lit: a colour
    name: the rocker is clear plastic of that colour with a lamp in it that is on in state 'on'."""
    root = _root(_name(name, 'rocker'), place)
    w, l = size_mm
    _part(root, 'frame', _frame_mesh('PN_rocker_frame', w + 0.6, l + 0.6, 1.5, 1.6, -0.2, _plastic('black'), r_mm=1.0))
    slope = 2.2 / l
    mat = _mat_lens(lit, _level({}, 1.0)[0], rings=False) if lit else _plastic(color)
    pad = _part(root, 'paddle', _pad_mesh('PN_rocker', w, l, lambda y: 1.3 + abs(y) * slope * 2, -0.8, mat), at=(0, 0, 0.0011))
    pad['pnv'] = [0.0, 0.0, 0.0, 0.0]
    for txt, sgn in zip(marks, (1, -1)):
        if txt:
            label(txt, cap_mm=min(2.4, w * 0.2), ink=(0.02, 0.02, 0.02) if lit else (0.85, 0.85, 0.82), parent=pad, at=(0, sgn * l * 0.27 / 1000.0, (1.3 + l * 0.27 * slope * 2 + 0.03) / 1000.0),
                  normal=(0, -sgn * slope * 2, 1.0), wear=0.0, name=root.name + '.mark_' + ('top' if sgn > 0 else 'bottom'))
    a = math.radians(7.0)
    states = {'on': [['paddle', 'rotation_euler', 0, -a], ['paddle', '["pnv"]', 3, 1.0]], 'off': [['paddle', 'rotation_euler', 0, a], ['paddle', '["pnv"]', 3, 0.0]]}
    return _made(root, 'rocker', states, state, cut=(w + 1.0, l + 1.0), depth=18.0)


def push(state='out', color='red', bezel='chrome', size_mm=16.0, lit=False, text=None, name=None, **place):
    """A push button in a round bezel for a size_mm hole. States 'out' and 'in'. lit: the cap is a lens with a
    lamp behind it, on while the button is in. text: a word printed on the cap."""
    root = _root(_name(name, 'push'), place)
    R, r = size_mm * 0.62, size_mm * 0.40
    _turned(root, 'bezel', [(R, 0.0), (R, 1.6), (R - 0.7, 2.6), (r + 0.9, 2.6), (r + 0.25, 2.0), (r + 0.25, 0.3)], _metal(bezel))
    mat = _mat_lens(color, _level({}, 1.0)[0], rings=False) if lit else _plastic(color)
    surface = [(0.0, 3.45), (r * 0.5, 3.55), (r - 0.9, 3.75), (r - 0.35, 3.6), (r, 3.0)]
    cap = _turned(root, 'cap', [(r, -2.0)] + surface[::-1], mat, at=(0, 0, 0.0008))
    cap['pnv'] = [0.0, 0.0, 0.0, 0.0]
    if text:
        ink = label(text, cap_mm=min(2.2, r * 0.36), ink=(0.86, 0.86, 0.84), parent=cap, wear=0.0, name=root.name + '.text')
        # The cap is concave. A flat label at its centre sinks through both edges.
        w, h = note_of(ink)['size_mm']
        radii, heights = zip(*surface)

        def height(u, v):
            return np.interp(math.hypot((u - .5) * w, (v - .5) * h), radii, heights)

        old = ink.data
        ink.data = _grid('PN_cap_ink', w, h, 32, 16, height, ink.active_material)
        import bpy
        bpy.data.meshes.remove(old)
    states = {'in': [['cap', 'location', 2, -0.0010], ['cap', '["pnv"]', 3, 1.0]], 'out': [['cap', 'location', 2, 0.0008], ['cap', '["pnv"]', 3, 0.0]]}
    return _made(root, 'push', states, state, cut=(size_mm,), depth=24.0)


def guarded(state='safe', color='red', name=None, **place):
    """A toggle under a hinged guard that must be lifted before the switch can be thrown. States: 'safe' (guard
    down, switch down), 'open' (guard up, switch down), 'armed' (guard up, switch up)."""
    root = _root(_name(name, 'guarded'), place)
    _toggle_parts(root, 1.0)
    paint = _mat_plain('guard_paint', _PLASTIC[color] if isinstance(color, str) else tuple(color), 0.38, 0.0, **{'Coat Weight': 0.3})
    _part(root, 'plate', _slab('PN_guard_plate', 15.0, 40.0, 0.9, 1.5, paint, 0.15), at=(0, 0.002, 0))
    hinge = _root(root.name + '.guard', dict(parent=root, at=(0, 0.019, 0.0035)))
    hinge['pn_part'] = 'guard'
    _turned(hinge, 'barrel', [(1.5, -7.5), (1.5, 7.5)], _metal('zinc'), seg=16, normal=(1, 0, 0))
    for sx in (-1, 1):                               # the sides: plates that stand on edge, lower towards the free end
        pts = [(0.0, -0.0025), (-0.031, -0.0020), (-0.033, 0.0045), (-0.020, 0.0125), (0.0, 0.0125)][::1 if sx < 0 else -1]
        me = _prism('PN_guard_side', [(-y, z) for y, z in pts] if sx < 0 else [(y, z) for y, z in pts], 0.0, 0.0009, paint)
        _part(hinge, 'side' + 'lr'[sx > 0], me, at=(sx * 0.0072, 0, 0), normal=(sx, 0, 0), up=(0, 0, 1))
    _part(hinge, 'roof', _slab('PN_guard_roof', 15.3, 21.0, 0.9, 1.2, paint, 0.15), at=(0, -0.0102, 0.0122))
    a = math.radians(14.0)
    lv, gd = ['lever', 'rotation_euler', 0], ['guard', 'rotation_euler', 0]
    states = {'armed': [lv + [-a], gd + [math.radians(-105.0)]], 'safe': [lv + [a], gd + [0.0]], 'open': [lv + [a], gd + [math.radians(-105.0)]]}
    return _made(root, 'guarded', states, state, cut=(6.65,), depth=13.0)


def rotary(state=None, positions=('OFF', '1', '2', '3'), step_deg=30.0, color='black', name=None, **place):
    """A rotary selector with a pointer knob. positions: the names of its stops, clockwise; the middle of them
    points up. State: one of the names."""
    root = _root(_name(name, 'rotary'), place)
    names = [str(p) for p in positions]
    _hexnut(root, 'nut', 12.7, 2.2, 9.5, _metal('nickel'), turn_deg=17.0)
    knob = _root(root.name + '.knob', dict(parent=root, at=(0, 0, 0.0026)))
    knob['pn_part'] = 'knob'
    body = _plastic(color)
    _turned(knob, 'skirt', [(11.0, 0.0), (11.0, 1.6), (10.2, 2.4), (5.0, 2.4)], body)
    bar = [(x / 1000.0, y / 1000.0) for x, y in _rrect(-3.4, -11.5, 3.4, 12.5, 3.2)]
    _part(knob, 'bar', _prism('PN_rotary_bar', bar, 0.0022, 0.0125, body))
    _part(knob, 'line', _quad('PN_rotary_line', 1.1, 9.0, _mat_plain('mark_white', (0.85, 0.85, 0.82), 0.5)), at=(0, 0.0075, 0.01255))
    angles = [(-(len(names) - 1) / 2.0 + i) * step_deg for i in range(len(names))]
    states = {n: [['knob', 'rotation_euler', 2, -math.radians(a)]] for n, a in zip(names, angles)}
    return _made(root, 'rotary', states, state or names[0], cut=(9.8,), depth=22.0, angles=angles, positions=names)


def breaker(state='in', rating='5', name=None, **place):
    """A push-pull circuit breaker: the button stands out and shows a white band when it has tripped. rating: the
    amperes printed on the button. States 'in' and 'tripped'."""
    root = _root(_name(name, 'breaker'), place)
    _hexnut(root, 'nut', 14.0, 2.4, 11.1, _metal('nickel'), turn_deg=9.0)
    _turned(root, 'bush', [(5.55, 2.4), (5.55, 4.6), (5.2, 5.0), (4.5, 5.0), (4.4, 3.0), (0.0, 3.0)], _metal('nickel'))
    cap = _turned(root, 'cap', [(4.3, 0.0), (4.3, 3.6), (3.9, 4.2), (0.0, 4.3)], _plastic('black', 0.4))
    _turned(cap, 'band', [(3.9, -7.0), (3.9, 0.0)], _mat_plain('breaker_band', (0.80, 0.80, 0.76), 0.45))
    label(str(rating), cap_mm=3.2, face='sans-bold', ink=(0.85, 0.85, 0.82), parent=cap, at=(0, 0, 0.00432), wear=0.1, name=root.name + '.rating')
    states = {'tripped': [['cap', 'location', 2, 0.0112]], 'in': [['cap', 'location', 2, 0.0052]]}
    return _made(root, 'breaker', states, state, cut=(11.4,), depth=38.0, rating=str(rating))


def key(state='off', with_key=True, travel_deg=90.0, name=None, **place):
    """A key switch: a round lock in a bezel, with its key in it or not. States 'off' and 'on' (turned clockwise)."""
    root = _root(_name(name, 'key'), place)
    _turned(root, 'bezel', [(11.0, 0.0), (11.0, 1.4), (10.0, 2.6), (8.2, 2.6), (8.0, 2.2)], _metal('chrome'))
    lock = _root(root.name + '.lock', dict(parent=root, at=(0, 0, 0)))
    lock['pn_part'] = 'lock'
    _turned(lock, 'plug', [(7.9, 0.5), (7.9, 2.9), (7.4, 3.3), (0.0, 3.3)], _metal('nickel'))
    _part(lock, 'slot', _quad('PN_keyway', 1.5, 8.6, _mat_plain('keyway', (0.004, 0.004, 0.004), 0.8)), at=(0, 0, 0.00332))
    if with_key:
        brass = _metal('nickel')
        _part(lock, 'blade', _slab('PN_key_blade', 8.0, 1.6, 9.0, 0.2, brass, 0.15), at=(0, 0, 0.0033), turn_deg=90.0)
        bow = [(x / 1000.0, z / 1000.0) for x, z in _rrect(-11.0, 0.0, 11.0, 20.0, 5.0)]
        _part(lock, 'bow', _prism('PN_key_bow', bow, -0.0011, 0.0011, brass), at=(0, 0, 0.0115), normal=(1, 0, 0), up=(0, 0, 1))
    states = {'on': [['lock', 'rotation_euler', 2, -math.radians(travel_deg)]], 'off': [['lock', 'rotation_euler', 2, 0.0]]}
    return _made(root, 'key', states, state, cut=(19.0,), depth=30.0)


def lamp(color='green', state='off', size_mm=12.0, lens='dome', bezel='chrome', level=None, nits=None, name=None, **place):
    """A pilot lamp: a coloured lens in a bezel with the lamp behind it. States 'off' and 'on'; panels.drive makes
    it follow a channel. level: the scene value of its glow when on (default 1.0, with a spot up to 1.4 where the
    source shows: brighter than that a film's highlight roll-off takes the colour out); nits: the same in cd/m2
    against PAPER_NITS. lens: 'dome' or 'flat'."""
    root = _root(_name(name, 'lamp'), place)
    R, r = size_mm * 0.58, size_mm * 0.40
    _turned(root, 'bezel', [(R, 0.0), (R, 1.8), (R - 0.8, 2.8), (r + 0.5, 2.8), (r, 2.2), (r, 0.4)], _metal(bezel))
    s = _level(dict(level=level, nits=nits), 1.0)[0]
    prof = ([(r, 0.6), (r, 2.8), (r * 0.93, 3.9), (r * 0.72, 4.9), (r * 0.40, 5.5), (0.0, 5.7)] if lens == 'dome'
            else [(r, 0.6), (r, 2.9), (r - 0.45, 3.3), (0.0, 3.35)])
    glow = _turned(root, 'glow', prof, _mat_lens(color, s))
    glow['pnv'] = [0.0, 0.0, 0.0, 0.0]
    states = {'on': [['glow', '["pnv"]', 3, 1.0]], 'off': [['glow', '["pnv"]', 3, 0.0]]}
    return _made(root, 'lamp', states, state, cut=(size_mm,), depth=20.0, show='lamp', color=color if isinstance(color, str) else list(color),
                 light='film' if level is None and nits is None else 'scene')


def knob(state=0.5, size_mm=19.0, color='black', cap='grey', sweep_deg=300.0, name=None, **place):
    """A knob on a shaft: a fluted body with a skirt, a coloured cap and a pointer line. State: 0..1 over its
    sweep (0 fully anticlockwise)."""
    root = _root(_name(name, 'knob'), place)
    _hexnut(root, 'nut', 10.0, 1.8, 7.0, _metal('nickel'), turn_deg=23.0)
    kn = _root(root.name + '.knob', dict(parent=root, at=(0, 0, 0.0022)))
    kn['pn_part'] = 'knob'
    R, H = size_mm / 2.0, size_mm * 0.72
    flutes = max(12, int(round(size_mm * 1.1)))
    wave = lambda a, k: 1.0 + (0.035 * math.cos(flutes * a) if 3 <= k <= 5 else 0.0)
    prof = [(R + 2.0, 0.0), (R + 2.0, 1.2), (R + 0.8, 2.6), (R, 3.2), (R * 0.98, H * 0.6), (R * 0.95, H - 1.0), (R * 0.88, H), (R * 0.80, H)]
    _turned(kn, 'body', prof, _plastic(color), seg=flutes * 6, wave=wave, sharp=30)
    _turned(kn, 'cap', [(R * 0.62, H - 0.3), (R * 0.62, H + 0.25), (R * 0.56, H + 0.5), (0.0, H + 0.6)], _plastic(cap, 0.36))
    white = _mat_plain('mark_white', (0.85, 0.85, 0.82), 0.5)
    _part(kn, 'line', _quad('PN_knob_line', 0.9, R * 0.50, white), at=(0, R * 0.33 / 1000.0, (H + 0.63) / 1000.0))
    _part(kn, 'line2', _quad('PN_knob_line2', 0.9, R * 0.2, white), at=(0, R * 0.76 / 1000.0, (H + 0.02) / 1000.0))
    _part(kn, 'mark', _quad('PN_knob_mark', 0.9, 2.2, white), at=(0, (R + 1.5) / 1000.0, 0.00185), normal=(0, 0.55, 1))
    a = math.radians(sweep_deg / 2.0)
    return _made(root, 'knob', None, float(state), ranges=[['knob', 'rotation_euler', 2, a, -a]], cut=(7.3,), depth=20.0, sweep_deg=sweep_deg)


def slider(state=0.5, travel_mm=60.0, color='black', line='white', name=None, **place):
    """A fader: a slot with a scale beside it and a cap that slides along it. State: 0 (bottom) .. 1 (top)."""
    root = _root(_name(name, 'slider'), place)
    _part(root, 'slot', _quad('PN_slot', 2.0, travel_mm + 6.0, _mat_plain('slot', (0.004, 0.004, 0.004), 0.9)), at=(0, 0, 4e-5))
    pp = ppmm(1.5, 0.3)
    w, h = int(round(9.0 * pp)), int(round((travel_mm + 2.0) * pp))
    cov = np.zeros((h, w), np.float32)
    for i in range(11):
        y = (1.0 + travel_mm * i / 10.0) * pp
        x1 = (4.0 if i % 5 == 0 else 2.6) * pp
        cov[int(round(y - 0.12 * pp)):int(round(y + 0.12 * pp)) + 1, 0:int(x1)] = 1
    _part(root, 'scale', _quad('PN_scale', 9.0, travel_mm + 2.0, _mat_ink(_image('silk', _sheet(cov)), (0.80, 0.80, 0.78))), at=(0.0108, 0, 3e-5))
    cap = _part(root, 'cap', _pad_mesh('PN_fader', 11.0, 22.0, lambda y: 8.2 + 0.016 * y * y, 0.8, _plastic(color, 0.4), c_mm=0.6, ny=14))
    _part(cap, 'line', _quad('PN_fader_line', 11.0, 0.9, _mat_plain('mark_' + str(line), _PLASTIC.get(line, (0.85, 0.85, 0.82)), 0.5)), at=(0, 0, 0.00822))
    t = travel_mm / 2000.0
    return _made(root, 'slider', None, float(state), ranges=[['cap', 'location', 1, -t, t]], cut=(2.4, travel_mm + 8.0), depth=12.0, travel_mm=travel_mm)


def socket(style='banana', color='red', name=None, **place):
    """A connector in the panel. style: 'banana' (a 4 mm socket in a coloured collar), 'bnc' (a bayonet socket),
    'jack' (a 6.35 mm jack socket), 'circular' (a round multi-pin socket with its cap chain left off)."""
    root = _root(_name(name, 'socket'), place)
    if style == 'banana':
        _turned(root, 'collar', [(5.6, 0.0), (5.6, 3.6), (5.0, 4.4), (3.0, 4.4), (2.8, 4.1)], _plastic(color, 0.3))
        _turned(root, 'contact', [(2.8, 0.3), (2.8, 4.1), (2.05, 4.1), (2.0, 0.3), (0.0, 0.3)], _metal('brass'))
        cut, depth = (8.0,), 18.0
    elif style == 'bnc':
        _hexnut(root, 'nut', 14.0, 2.2, 9.6, _metal('nickel'), turn_deg=11.0)
        _turned(root, 'barrel', [(4.8, 2.2), (4.8, 11.4), (4.5, 11.8), (3.6, 11.8), (3.5, 5.0), (2.2, 5.0), (2.2, 9.5), (1.1, 9.5), (1.0, 5.0), (0.0, 5.0)], _metal('nickel'))
        for sx in (-1, 1):
            _turned(root, 'lug' + 'lr'[sx > 0], [(1.0, 0.0), (1.0, 1.3), (0.8, 1.5), (0.0, 1.5)], _metal('nickel'), seg=12, at=(sx * 0.0047, 0, 0.0088), normal=(sx, 0, 0))
        cut, depth = (9.8,), 22.0
    elif style == 'jack':
        _hexnut(root, 'nut', 12.0, 2.0, 9.0, _metal('nickel'), turn_deg=4.0)
        _turned(root, 'sleeve', [(4.5, 2.0), (4.5, 3.4), (4.2, 3.7), (3.3, 3.7), (3.2, 0.2), (0.0, 0.2)], _metal('nickel'))
        cut, depth = (9.3,), 25.0
    elif style == 'circular':
        _turned(root, 'shell', [(9.5, 0.0), (9.5, 1.4), (8.2, 1.6), (8.2, 7.6), (7.9, 8.0), (7.0, 8.0), (6.9, 3.0), (0.0, 3.0)], _metal('zinc'))
        _turned(root, 'insert', [(6.9, 3.0), (6.9, 5.2), (0.0, 5.2)], _plastic('black', 0.5))
        for i in range(7):
            a = 2 * math.pi * i / 6
            x, y = (0.0, 0.0) if i == 6 else (0.0042 * math.cos(a), 0.0042 * math.sin(a))
            _turned(root, 'pin%d' % i, [(0.95, 0.0), (0.95, 0.15), (0.55, 0.15), (0.5, -1.0), (0.0, -1.0)], _metal('gold'), seg=12, at=(x, y, 0.0052))
        cut, depth = (16.2,), 28.0
    else:
        raise ValueError("panels.socket: style is 'banana', 'bnc', 'jack' or 'circular'; got %r" % (style,))
    return _made(root, 'socket', None, None, cut=cut, depth=depth, style=style)


# ---------------------------------------------------------------------- states, and things that follow a channel
def _targets(n, state):
    """What must be set for a state: [(part, path, index, value)]."""
    if n.get('ranges'):
        f = min(1.0, max(0.0, float(state)))
        return [(p, path, i, a + (b - a) * f) for p, path, i, a, b in n['ranges']]
    if state not in n.get('states', {}):
        raise ValueError('panels: a %s has the states %s; got %r' % (n.get('kind'), ', '.join(n.get('states', {})) or 'none', state))
    return [tuple(e) for e in n['states'][state]]


def _poke(ob, path, index, value):
    if path.startswith('["'):
        v = list(ob[path[2:-2]])
        v[index] = float(value)
        ob[path[2:-2]] = v
    else:
        getattr(ob, path)[index] = float(value)


def set_state(control, state, frame=None, move_frames=2.0):
    """Put a control in a state: one of its names ('up', 'on', 'tripped', a rotary's position ...), or 0..1 for a
    knob or a slider. With frame=: keyed, so that it arrives in the state on that frame after moving for
    move_frames (a hand throws a switch in about a tenth of a second). Add throws in time order,
    without overlap. A zero duration switches instantly. Returns the control."""
    targets = _targets(note_of(control), state)
    if frame is not None:
        if move_frames < 0:
            raise ValueError('panels.set_state needs a nonnegative duration')
        for part, path, index, _ in targets:
            fc = _find_curve(_child(control, part), path, index)
            if fc and fc.keyframe_points and fc.keyframe_points[-1].co.x > frame - move_frames:
                raise ValueError('panels.set_state needs throws in time order without overlap')
    for part, path, index, value in targets:
        ob = _child(control, part)
        if frame is None:
            _poke(ob, path, index, value)
            continue
        old = _value(ob, path, index, frame - move_frames)
        fc = _find_curve(ob, path, index)
        keep = [] if fc is None else [(k.co.x, k.co.y, k.interpolation) for k in fc.keyframe_points if k.co.x < frame - move_frames]
        pts = [(x, y) for x, y, _ in keep]
        if move_frames:
            pts.append((frame - move_frames, old))
        elif not pts:
            pts.append((frame - 1, old))
        pts.append((frame, value))
        _poke(ob, path, index, old)
        # Keep earlier step keys when adding a later smooth throw.
        _keys(ob, path, index, [p[0] for p in pts], [p[1] for p in pts], 'LINEAR', compact=False)
        fc = _find_curve(ob, path, index)
        for key, (_, _, interp) in zip(fc.keyframe_points, keep):
            key.interpolation = interp
        if not move_frames or path.startswith('["'):
            fc.keyframe_points[-2].interpolation = 'CONSTANT'
        fc.update()
        _poke(ob, path, index, value)
    return control


def _state_at(control, frame):
    """The state a control is in at a frame, from the file: the name whose settings are nearest, or 0..1."""
    n = note_of(control)
    if n.get('ranges'):
        p, path, i, a, b = n['ranges'][0]
        return (_value(_child(control, p), path, i, frame) - a) / (b - a)
    best = None
    for name, entries in n.get('states', {}).items():
        d = sum(abs(_value(_child(control, p), path, i, frame) - v) / (abs(v) + 1e-3) for p, path, i, v in entries)
        if best is None or d < best[0]:
            best = (d, name)
    return best[1] if best else None


def drive(thing, source, data=None, frames=None, fps=None, frames_before=0, first_frame=1, above=None, below=None, lo=None, hi=None,
          blink_hz=None, response_s=None, states=None, move_s=0.08, shutter=None, shot=None, handle=None, position=None, between=None):
    """Make a lamp or a control follow a channel, with keys in the file.
      a lamp      on where the channel is above= (or below=); or its brightness follows lo..hi; blink_hz: it blinks
                  while on. response_s=(rise, fall): how slowly it lights and dies (a filament about (0.03, 0.09);
                  default: at once, a light-emitting diode). The key of a frame is the lamp's mean over the time
                  the shutter is open, so a blink faster than the frames still shows as it would to a camera.
      a knob or slider   its place follows the channel between lo and hi.
      a switch    states=[(threshold, name), ...]: the state whose threshold the channel has passed last; or
                  above= / below=: its first state while the channel is past that, its second otherwise (toggle:
                  up, down; rocker and key: on, off; push: in, out; breaker: tripped, in; guarded: armed, safe).
                  It moves for move_s seconds.
    Time (shot=, frames=, frames_before, fps, shutter, position) is as panels.display takes it: every frame the
    data covers is baked, none that it does not. between: 'hold' (default with a threshold) or 'line' (default
    where the thing follows lo..hi). Returns the number of keys."""
    n = note_of(thing)
    made = dict(above=above, below=below, lo=lo, hi=hi, blink_hz=blink_hz, response_s=response_s, states=states, move_s=move_s, between=between)
    src = _source(source, _folder(data))
    clock = _clock([src], frames, fps, frames_before, first_frame, shot, handle, shutter, position)
    fr, t, fps = clock
    follow = lo is not None and hi is not None and above is None and below is None
    hold = _between(dict(between=between) if between else {}, 'line' if follow else 'hold')

    def on_at(m):
        x = _sample(src, m, hold)
        if follow:
            return np.clip((x - lo) / ((hi - lo) or 1.0), 0, 1)
        return ((x > above) if above is not None else (x < below) if below is not None else (x > 0.5)).astype(np.float64)
    is_lamp = n.get('kind') == 'lamp'
    bake = clock.note(shutter=is_lamp)

    def done(keys):
        _note(thing, **dict(n, bake=bake, driven=source if isinstance(source, str) else None))
        _remember(thing, bake, lambda old, time: drive(old, source, data=data, **made, **time))
        return keys
    if is_lamp:
        if blink_hz and (not math.isfinite(blink_hz) or blink_hz < 0):
            raise ValueError('panels: give a positive blink rate in Hz')

        def lit_at(m):                               # what drives the lamp: on, and in the lit half of a blink
            m = np.asarray(m, np.float64)
            return on_at(m) * ((np.floor(m * blink_hz * 2 + 1e-6) % 2 == 0) if blink_hz else 1.0)
        lvl = lit_at(t)
        if response_s:
            rise, fall = (response_s, response_s) if isinstance(response_s, (int, float)) else response_s
            per = 16 if not blink_hz else max(16, 2 * int(math.ceil(16.0 * blink_hz / fps)))      # sixteen steps to a blink's half
            fsub, tsub, lead = _history(clock, max(1.0, 12.0 * max(rise, fall)), per)
            dq = 1.0 / (fps * per * 4)                # a step in four parts, each with the drive of its own middle: a blink's edge
            inner = tsub[:-1, None] + (np.arange(4)[None, :] + 0.5) * dq       # then costs a quarter step at most, to either side
            if clock.cover is not None:
                inner = np.clip(inner, *clock.cover)
            u = lit_at(inner.ravel())
            ka, kb = (1 - math.exp(-dq / rise)) if rise > 0 else 1.0, (1 - math.exp(-dq / fall)) if fall > 0 else 1.0
            y, yi = np.empty(len(tsub)), float(lit_at(tsub[:1])[0])
            y[0] = yi
            for i, ui in enumerate(u.tolist()):
                yi += (ui - yi) * (ka if ui > yi else kb)
                if i % 4 == 3:
                    y[i // 4 + 1] = yi
            y = y[lead:]
            mid = per // 2 + np.arange(len(fr)) * per                   # a frame's own moment, in steps
            lvl = y[mid]
            if clock.shutter > 0:                    # the mean of the glow over the open time, between the steps too
                F = np.concatenate([[0.0], np.cumsum((y[1:] + y[:-1]) / 2)])

                def upto(p):
                    k = np.minimum(np.floor(p).astype(np.int64), len(y) - 2)
                    r = p - k
                    return F[k] + (2 * y[k] + (y[k + 1] - y[k]) * r) / 2 * r
                a, b = _SHUTTER[clock.position]
                p0 = np.clip(mid + a * clock.shutter * per, 0, len(y) - 1)
                p1 = np.clip(mid + b * clock.shutter * per, 0, len(y) - 1)
                wide = p1 - p0 > 1e-9
                lvl = np.where(wide, (upto(p1) - upto(p0)) / np.where(wide, p1 - p0, 1.0), lvl)
        elif clock.shutter > 0:                      # at once: its share of the open time, cut at every step of the data and of the blink
            cuts = [(src[1], src[2] * src[1])] if src[1] else []
            fi, m, share = _pieces(clock, cuts + ([(2.0 * blink_hz, 0.0)] if blink_hz else []))
            if len(fi):
                got = np.bincount(fi, weights=share * lit_at(m), minlength=len(t))
                lvl = np.where(np.bincount(fi, minlength=len(t)) > 0, got, lvl)
        glow = _child(thing, 'glow')
        _poke(glow, '["pnv"]', 3, lvl[0])
        keys = _keys(glow, '["pnv"]', 3, fr, np.round(lvl, 4), 'CONSTANT')
        if clock.cover is not None:
            _dark_outside(glow, int(fr[0]), int(fr[-1]))
        return done(keys)
    per, keys = 4, 0
    fsub, tsub, lead = _history(clock, 0.0 if n.get('ranges') else move_s + 0.25, per)
    if n.get('ranges'):
        on = on_at(tsub)
        for p, path, i, a, b in n['ranges']:
            ob = _child(thing, p)
            vals = a + (b - a) * on
            _poke(ob, path, i, vals[per // 2])
            keys += _keys(ob, path, i, fsub, vals, 'LINEAR')
        return done(keys)
    names = n.get('order') or list(n.get('states', {}))
    if states:
        x = _sample(src, tsub, hold)
        which = np.zeros(len(x), np.int64)
        for k, (th, name) in enumerate(states):
            which[x >= th] = k
        seq = [states[k][1] for k in which]
    else:
        seq = [names[0] if v > 0.5 else names[1] for v in on_at(tsub)]
    w = max(1, int(round(move_s * fps * per)))
    kern = np.ones(w) / w
    for p, path, i, _ in _targets(n, seq[0]):
        vals = np.array([[v for q, pa, j, v in _targets(n, s) if (q, pa, j) == (p, path, i)][0] for s in seq])
        if not path.startswith('["'):
            vals = np.convolve(np.pad(vals, (w - 1, 0), mode='edge'), kern, mode='valid')      # it moves, it does not jump
        vals = vals[lead:]
        ob = _child(thing, p)
        _poke(ob, path, i, vals[per // 2])
        keys += _keys(ob, path, i, fsub[lead:], vals, 'LINEAR' if not path.startswith('["') else 'CONSTANT')
    return done(keys)


# ====================================================================== a panel
def _parts_lib():
    """kit/fitout/parts.py (fasteners in real sizes) where it is there; None where it is not."""
    import sys
    for name in ('fitout.parts', 'parts'):
        if name in sys.modules and hasattr(sys.modules[name], 'screw'):
            return sys.modules[name]
    if 'partslib' not in _faces:
        if os.path.isfile(PARTS_PY):
            spec = importlib.util.spec_from_file_location('pn_partslib', PARTS_PY)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _faces['partslib'] = mod
        else:
            # Said once, so that a build whose screws are the simple ones made here does not pass for one with real parts.
            _warn('PANELS: no parts.py beside panels.py (%s): the screws of a panel are the simple pan heads made here' % PARTS_PY, flush=True)
            _faces['partslib'] = None
    return _faces['partslib']


def _screw(root, i, x_mm, y_mm, rng, head_mm=7.6):
    """A screw in the panel: from `parts` where that is there, else a pan head with a cross of our own. Each is
    turned its own way: screws that all point alike are a give-away."""
    turn = float(rng.uniform(0, 180))
    lib = _parts_lib()
    if lib is not None:
        ob = lib.screw(size='M4', length=0.008, head='pan', drive='cross', material='black_oxide', name='%s.screw%d' % (root.name, i))
        from mathutils import Matrix
        ob.parent, ob.matrix_parent_inverse = root, Matrix.Identity(4)
        ob.matrix_basis = _frame((x_mm / 1000.0, y_mm / 1000.0, 0.0), turn_deg=turn)
        ob['pn_part'] = 'screw%d' % i
        return ob
    R = head_mm / 2.0
    ob = _turned(root, 'screw%d' % i, [(R, 0.0), (R, 0.9), (R * 0.9, 1.9), (R * 0.62, 2.6), (R * 0.3, 2.85), (0.0, 2.9)], _metal('black'), seg=28,
                 at=(x_mm / 1000.0, y_mm / 1000.0, 0.0), turn_deg=turn)
    n = 48
    cov = np.zeros((n, n), np.float32)
    for a, b in ((0.44, 0.08), (0.08, 0.44)):
        _draw(cov, _loop(_rrect(n * (0.5 - a), n * (0.5 - b), n * (0.5 + a), n * (0.5 + b), n * 0.05)))
    img = _image('groove', _sheet(np.zeros_like(cov), 1 - _blur(cov, 2.0), None, cov))
    _part(ob, 'cross', _quad('PN_cross', R * 1.15, R * 1.15, _mat_groove(img, (0.01, 0.01, 0.01), (0.01, 0.01, 0.01), 0.6, metallic=True)), at=(0, 0, 0.00291))
    return ob


def _plate_mesh(name, w_mm, h_mm, t_mm, r_mm, holes, mat, c_mm=0.3):
    """A plate w x h with round corners, broken edges and holes cut through it (each a list of points, in
    millimetres). Its face is z = 0."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    inner = _rrect(-w_mm / 2 + c_mm, -h_mm / 2 + c_mm, w_mm / 2 - c_mm, h_mm / 2 - c_mm, max(0.0, r_mm - c_mm))
    outer = _rrect(-w_mm / 2, -h_mm / 2, w_mm / 2, h_mm / 2, r_mm)
    pts, faces = [Vector((x, y)) for x, y in inner], [list(range(len(inner)))]
    for h in holes:
        h = list(h)[::-1] if _area(h) > 0 else list(h)       # a hole runs clockwise
        faces.append(list(range(len(pts), len(pts) + len(h))))
        pts += [Vector((x, y)) for x, y in h]
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(pts, [], faces, 2, 1e-6)
    n, no, t, c = len(vo), len(outer), t_mm / 1000.0, c_mm / 1000.0
    verts = [(v.x / 1000.0, v.y / 1000.0, 0.0) for v in vo] + [(v.x / 1000.0, v.y / 1000.0, -t) for v in vo]
    verts += [(x / 1000.0, y / 1000.0, -c) for x, y in outer] + [(x / 1000.0, y / 1000.0, -t + c) for x, y in outer]
    out_of = {}
    for i, src in enumerate(ov):
        for j in src:
            out_of[j] = i
    tris = [tuple(f) for f in fo]
    used = {}
    for f in tris:
        for a, b in zip(f, f[1:] + f[:1]):
            used[(a, b)] = used.get((a, b), 0) + 1
    rim = {out_of[j] for j in range(len(inner)) if j in out_of}
    fc = list(tris) + [tuple(i + n for i in f[::-1]) for f in tris]
    for (a, b) in used:
        if (b, a) not in used and not (a in rim and b in rim):         # the wall of a hole
            fc.append((b, a, a + n, b + n))
    for j in range(no):                              # the broken edge and the wall round the outside
        k = (j + 1) % no
        a, b = out_of[j], out_of[k]
        fc += [(a, 2 * n + j, 2 * n + k, b), (2 * n + j, 2 * n + no + j, 2 * n + no + k, 2 * n + k), (2 * n + no + j, a + n, b + n, 2 * n + no + k)]
    return _mesh(name, verts, fc, smooth=True, sharp_deg=30, mats=[mat])


def _area(pts):
    p = np.asarray(pts, np.float64)
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def _mat_finish(finish):
    """The finish of a panel: 'black' or 'grey' powder coat with its fine orange peel, 'alu' brushed aluminium,
    or a colour (paint). Returns (material, whether legends on it should be dark)."""
    if not isinstance(finish, str):
        finish = tuple(finish)
    color = {'black': (0.02, 0.021, 0.023), 'grey': (0.42, 0.44, 0.43), 'cream': (0.62, 0.58, 0.46), 'green': (0.10, 0.20, 0.14),
             'alu': (0.66, 0.66, 0.67)}.get(finish, finish)
    color = tuple(color)

    def make(t):
        co = t.node('ShaderNodeTexCoord').outputs['Object']
        if finish == 'alu':
            mp = t.node('ShaderNodeMapping', {'Vector': co, 'Scale': (3.0, 900.0, 900.0)}).outputs[0]
            streak = t.node('ShaderNodeTexNoise', {'Vector': mp, 'Scale': 1.0, 'Detail': 3.0}).outputs['Fac']
            return t.out(t.pbr(**{'Base Color': color, 'Metallic': 1.0, 'Roughness': t.math('ADD', 0.22, t.math('MULTIPLY', streak, 0.22)),
                                  'Anisotropic': 0.6, 'Normal': t.bump(streak, 0.004)}))
        peel = t.node('ShaderNodeTexNoise', {'Vector': co, 'Scale': 1100.0, 'Detail': 2.0}).outputs['Fac']
        patch = t.node('ShaderNodeTexNoise', {'Vector': co, 'Scale': 14.0, 'Detail': 5.0}).outputs['Fac']
        return t.out(t.pbr(**{'Base Color': color, 'Roughness': t.math('ADD', 0.30, t.math('MULTIPLY', patch, 0.24)), 'Normal': t.bump(peel, 0.035, 0.35)}))
    mat = _mat(('finish', finish if isinstance(finish, str) else color), make)
    if finish != 'alu':
        mat['wear_class'] = 'paint'                  # for kit/fitout/wear.py: a coat that chips to the metal, not a plastic
    return mat, sum(color) / 3.0 > 0.25


def _silk(root, part, cov, w_mm, h_mm, ink, at):
    return _part(root, part, _quad('PN_silk', w_mm, h_mm, _mat_ink(_image('silk', _sheet(cov)), ink)), at=at)


def _wire(root, i, pts, d_mm, color):
    """A wire through points (metres): a round curve with a coloured cover."""
    import bpy
    cu = bpy.data.curves.new('PN_wire', 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = '3D', d_mm / 2000.0, 3, 10
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co, bp.handle_left_type, bp.handle_right_type = p, 'AUTO', 'AUTO'
    cu.materials.append(_mat_plain('wire', color, 0.38, 0.0, **{'Coat Weight': 0.2}))
    return _part(root, 'wire%03d' % i, cu)


def _behind(root, made, t_mm, rng):
    """What is behind the panel: the body of every control, its terminals, and wires from them to a loom that
    runs along under the lowest row and out at one side."""
    bodies = [(ob, ob.location.x, ob.location.y, list(ob['pn_cut']), float(ob['pn_depth']), float(ob.get('pn_recess', 0.0)))
              for ob in made if 'pn_cut' in ob.keys()]
    if not bodies:
        return
    plastic, brass = _mat_plain('body', (0.03, 0.03, 0.032), 0.5), _metal('brass')
    deep = max(b[4] for b in bodies) / 1000.0
    y_loom = min(b[2] for b in bodies) - 0.022
    x0, x1 = min(b[1] for b in bodies) - 0.02, max(b[1] for b in bodies) + 0.05
    bodies = [b[:6] for b in bodies]
    z_loom = -deep - 0.014
    colors = [(0.55, 0.02, 0.02), (0.02, 0.02, 0.02), (0.03, 0.10, 0.45), (0.60, 0.48, 0.03), (0.03, 0.30, 0.08), (0.65, 0.65, 0.62), (0.45, 0.16, 0.02), (0.30, 0.05, 0.35)]
    k = 0
    for ob, x, y, cut, depth, recess in bodies:
        z1, top = -depth / 1000.0, -max(t_mm + 0.2, recess + 0.4)      # the body starts behind the plate, and behind what is seen in the opening
        if len(cut) == 1:
            r = cut[0] / 2.0 + 1.6
            _turned(root, 'body%02d' % k, [(0.0, z1 * 1000.0), (r, z1 * 1000.0), (r, top)], plastic, seg=24, at=(x, y, 0))
            spots = [(-r * 0.45, 0.0), (r * 0.45, 0.0)] + ([(0.0, r * 0.5)] if cut[0] > 9 else [])
        else:
            w, h = cut[0] + 3.0, cut[1] + 3.0
            _part(root, 'body%02d' % k, _slab('PN_body', w, h, depth + top, 1.0, plastic, 0.3), at=(x, y, z1),
                  turn_deg=math.degrees(ob.rotation_euler.z))
            spots = [(-w * 0.3, -h * 0.3), (w * 0.3, -h * 0.3), (0.0, h * 0.3)] if max(w, h) < 60 else [(-w * 0.3, 0.0), (-w * 0.1, 0.0), (w * 0.1, 0.0), (w * 0.3, 0.0)]
        a = ob.rotation_euler.z
        ca, sa = math.cos(a), math.sin(a)
        for sx, sy in spots:
            px, py = x + (ca * sx - sa * sy) / 1000.0, y + (sa * sx + ca * sy) / 1000.0
            _part(root, 'tab%03d' % k, _slab('PN_tab', 2.8, 0.5, 6.0, 0.1, brass, 0.1), at=(px, py, z1 - 0.006),
                  turn_deg=math.degrees(a))
            col = colors[int(rng.integers(0, len(colors)))]
            sag = float(rng.uniform(0.004, 0.012))
            jx = px + float(rng.uniform(-0.004, 0.004))
            pts = [(px, py, z1 - 0.004), (px, py - 0.002, z1 - 0.012 - sag), (jx, (py + y_loom) / 2, z_loom + float(rng.uniform(-0.003, 0.004))),
                   (jx + 0.006, y_loom + float(rng.uniform(-0.002, 0.002)), z_loom), (jx + 0.03, y_loom, z_loom)]
            _wire(root, k, pts, float(rng.choice([1.6, 1.9, 2.3])), col)
            k += 1
    loom = _wire(root, 900, [(x0, y_loom, z_loom), ((x0 + x1) / 2, y_loom - 0.003, z_loom - 0.002), (x1, y_loom, z_loom), (x1 + 0.03, y_loom - 0.01, z_loom - 0.02)],
                 min(16.0, 5.0 + 0.45 * k), (0.02, 0.02, 0.022))
    loom['pn_part'] = 'loom'
    tie = _mat_plain('tie', (0.75, 0.75, 0.72), 0.45)
    for i in range(max(2, int((x1 - x0) / 0.045))):
        x = x0 + (i + 0.5) * (x1 - x0) / max(2, int((x1 - x0) / 0.045))
        r = min(16.0, 5.0 + 0.45 * k) / 2.0 + 0.5
        _turned(root, 'tie%02d' % i, [(r, -1.3), (r, 1.3)], tie, seg=20, at=(x, y_loom - 0.0015, z_loom - 0.001), normal=(1, 0, 0))


_MAKERS = {}


def _footprint(root):
    """The box (millimetres, in the thing's own frame: x0, y0, x1, y1) of all of a thing that stands in front of
    its surface. A bezel, a guard or a housing is wider than its hole, and a legend must stay clear of it."""
    from mathutils import Matrix
    box = [0.0, 0.0, 0.0, 0.0]

    def walk(ob, M):
        for ch in ob.children:
            m = M @ ch.matrix_parent_inverse @ ch.matrix_basis
            if ch.type == 'MESH' and len(ch.data.vertices):
                co = np.empty(len(ch.data.vertices) * 3, np.float32)
                ch.data.vertices.foreach_get('co', co)
                co = co.reshape(-1, 3) @ np.array(m.to_3x3()).T + np.array(m.translation)
                co = co[co[:, 2] > 2e-4]
                if len(co):
                    box[0], box[1] = min(box[0], float(co[:, 0].min()) * 1000.0), min(box[1], float(co[:, 1].min()) * 1000.0)
                    box[2], box[3] = max(box[2], float(co[:, 0].max()) * 1000.0), max(box[3], float(co[:, 1].max()) * 1000.0)
            walk(ch, m)
    walk(root, Matrix.Identity(4))
    return box


def panel(layout, size_mm=None, finish='black', thickness_mm=2.0, corner_mm=3.0, legends='silk', cap_mm=2.5, title=None, groups=(),
          screws=True, wiring=True, margin_mm=16.0, seed=0, name=None, seen_m=0.3, **place):
    """A panel: a plate with a hole for everything on it, the controls and read-outs in the holes, their legends,
    screws, and behind it the bodies and the wiring. layout: a list of dicts, places in millimetres from the
    middle of the plate (x right, y up):
      dict(kind='toggle', at=(x, y), legend='FEED PUMP', ends=('ON', 'OFF'), ...)     any control; the other keys go to its maker
      dict(kind='rotary', at=, legend=, positions=('OFF', 'LO', 'HI'))               its positions are printed round it
      dict(kind='knob', at=, legend='GAIN', scale=True)                              dots round the knob's sweep
      dict(kind='display', show='seg7', channels=..., at=, legend=, ...)             a read-out, sunk into the plate
      dict(kind='label' | 'engrave' | 'placard' | 'sticker' | 'handwriting', at=, text= | lines=, ...)   type on the plate
    legend: printed under the thing (legend_at='above': over it). ends: two words, over and under a switch.
    groups: [dict(text='PUMPS', items=[0, 1, 2])]: a line over those items with the word in its middle.
    legends: 'silk' or 'engrave'. cap_mm: the height of the legends' capitals (2.5 mm reads at arm's length; see
    the card). finish: 'black', 'grey', 'cream', 'green', 'alu' or a colour. Returns the root; root['pn_items']
    lists the names of what was made, in the order of the layout. seen_m sets the resolution of the
    panel's legends, group lines and scales. Give each display or separate label its own seen_m."""
    rng = np.random.default_rng([int(seed), 41])
    root = _root(_name(name, 'panel'), place)
    plate_mat, dark_ink = _mat_finish(finish)
    ink = (0.03, 0.03, 0.032) if dark_ink else (0.82, 0.82, 0.80)

    letter_boxes = []

    def legend(text, x, y, cap, part):
        kw = dict(parent=root, at=(x / 1000.0, y / 1000.0, 0.0), seed=int(rng.integers(0, 1 << 30)), name='%s.%s' % (root.name, part))
        kw['seen_m'] = seen_m
        ob = engrave(text, cap_mm=cap, fill=ink, **kw) if legends == 'engrave' else label(text, cap_mm=cap, ink=ink, wear=0.12, **kw)
        ob['pn_part'] = part
        w, h = note_of(ob)['size_mm']
        letter_boxes.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        return ob
    made, boxes, holes = [], [], []
    for i, item in enumerate(layout):
        it = dict(item)
        kind, (x, y) = it.pop('kind'), it.pop('at')
        leg, leg_at, ends, scale = it.pop('legend', None), it.pop('legend_at', 'below'), it.pop('ends', None), it.pop('scale', False)
        cap = float(it.pop('legend_mm', cap_mm))
        kw = dict(parent=root, at=(x / 1000.0, y / 1000.0, 0.0), name=it.pop('name', '%s.%02d_%s' % (root.name, i, kind)))
        if kind == 'display':
            ob = display(it.pop('show'), it.pop('channels', None), sunk=True, seed=seed + i, **dict(it, **kw))
        elif kind in ('label', 'engrave', 'stencil', 'handwriting'):
            ob = _MAKERS[kind](it.pop('text'), **dict(it, **kw))
        elif kind in ('placard', 'sticker'):
            ob = _MAKERS[kind](it.pop('lines'), **dict(it, **kw))
        elif kind in _MAKERS:
            ob = _MAKERS[kind](**dict(it, **kw))
        else:
            raise ValueError('panels.panel: no kind %r (kinds: display, %s)' % (kind, ', '.join(sorted(_MAKERS))))
        made.append(ob)
        cut = list(ob['pn_cut']) if 'pn_cut' in ob.keys() else None
        if cut is None:
            sz = note_of(ob).get('size_mm', [10, 5])
            boxes.append((x - sz[0] / 2, y - sz[1] / 2, x + sz[0] / 2, y + sz[1] / 2))
            continue
        turn = ob.rotation_euler.z
        if len(cut) == 1:
            holes.append([(x + cut[0] / 2 * math.cos(a), y + cut[0] / 2 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)])
            ex, ey = cut[0] / 2 + 3.0, cut[0] / 2 + 3.0
        else:
            ca, sa = math.cos(turn), math.sin(turn)
            holes.append([(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in _rrect(-cut[0] / 2, -cut[1] / 2, cut[0] / 2, cut[1] / 2, 0.8, 3)])
            ex, ey = cut[0] / 2 + 2.5, cut[1] / 2 + 2.5
        n = note_of(ob)
        if n.get('kind') == 'rotary':                # its positions, each with a tick, round the knob
            for pname, a in zip(n['positions'], n['angles']):
                ar = math.radians(90 - a) + turn
                tw, _ = measure(pname, 'sans', cap * 0.8)
                rr = 15.5 + cap * 0.6 + abs(math.cos(ar)) * tw / 2
                legend(pname, x + rr * math.cos(ar), y + rr * math.sin(ar), cap * 0.8, 'pos%02d_%s' % (i, pname))
                cov = np.ones((6, 40), np.float32)
                tk = _silk(root, 'tick%02d_%s' % (i, pname), cov, 0.35, 2.0, ink, (0, 0, 3e-5))
                tk.matrix_basis = _frame(((x + 13.0 * math.cos(ar)) / 1000.0, (y + 13.0 * math.sin(ar)) / 1000.0, 3e-5), turn_deg=math.degrees(ar) - 90)
            ex = ey = 15.5 + 2.2 * cap
        elif n.get('kind') == 'knob' and scale:      # dots round its sweep, the first and the last larger
            R = n.get('sweep_deg', 300.0)
            rad = max(v.co.x for v in _child(ob, 'body').data.vertices) * 1000.0 + 2.6
            pp = ppmm(1.0, seen_m)
            m = int(math.ceil((2 * rad + 2) * pp))
            cov = np.zeros((m, m), np.float32)
            for j in range(11):
                a = math.radians(90 + R / 2 - R * j / 10.0) + turn
                _draw(cov, _loop(_circle(m / 2 + rad * pp * math.cos(a), m / 2 + rad * pp * math.sin(a), (0.55 if j in (0, 10) else 0.33) * pp, 16)))
            _silk(root, 'scale%02d' % i, cov, m / pp, m / pp, ink, (x / 1000.0, y / 1000.0, 3e-5))
            ex = ey = rad + 1.5
        elif n.get('kind') == 'slider':
            ex += 14.0
        fx0, fy0, fx1, fy1 = _footprint(ob)
        # the same room over and under, whatever the state: a row of switches keeps its legends in one line
        ex, ey = max(ex, fx1 + 1.0, -fx0 + 1.0), max(ey, fy1 + 1.0, -fy0 + 1.0)
        ca, sa = math.cos(turn), math.sin(turn)
        local_y = ey
        ex, ey = abs(ca) * ex + abs(sa) * ey, abs(sa) * ex + abs(ca) * ey
        top, bottom = y + ey, y - ey
        if ends:
            for txt, sgn in zip(ends, (1, -1)):
                if txt:
                    offset = sgn * (local_y + cap * 0.4 + 0.6)
                    legend(txt, x - sa * offset, y + ca * offset, cap * 0.8, 'end%02d_%s' % (i, 'top' if sgn > 0 else 'bottom'))
            top, bottom = top + cap * 0.8 + 1.4, bottom - cap * 0.8 - 1.4
        if leg:
            lines = str(leg).count('\n') + 1
            hgt = cap * (1 + 1.7 * (lines - 1))
            ly = top + 1.2 + hgt / 2 if leg_at == 'above' else bottom - 1.2 - hgt / 2
            legend(leg, x, ly, cap, 'legend%02d' % i)
            top, bottom = (ly + hgt / 2, bottom) if leg_at == 'above' else (top, ly - hgt / 2)
        boxes.append((x - max(ex, 4.0), bottom, x + max(ex, 4.0), top))
    for g, grp in enumerate(groups):                 # a line over a group, broken by its name
        bx = [boxes[j] for j in grp['items']]
        gx0, gx1, gy = min(b[0] for b in bx) - 1.0, max(b[2] for b in bx) + 1.0, max(b[3] for b in bx) + 2.4 + cap_mm / 2
        tw, _ = measure(grp['text'], 'sans', cap_mm, 0.04)
        pp = ppmm(cap_mm, seen_m)
        w, h = int(math.ceil((gx1 - gx0) * pp)), int(math.ceil((cap_mm + 1.0) * pp))
        cov = np.zeros((h, w), np.float32)
        lw = max(1, int(round(0.3 * pp)))
        gap = (tw + 2.4 * cap_mm * 0.6) * pp
        for xa, xb in ((0, int(w / 2 - gap / 2)), (int(w / 2 + gap / 2), w)):
            cov[h // 2 - lw // 2:h // 2 - lw // 2 + lw, max(0, xa):max(0, xb)] = 1
        for xe in (0, w - lw):
            cov[0:h // 2, xe:xe + lw] = 1
        _silk(root, 'groupline%02d' % g, cov, w / pp, h / pp, ink, ((gx0 + gx1) / 2000.0, gy / 1000.0, 3e-5))
        legend(grp['text'], (gx0 + gx1) / 2, gy, cap_mm, 'group%02d' % g)
        boxes.append((gx0, gy - cap_mm, gx1, gy + cap_mm))
    if size_mm is None:
        boxes.extend(letter_boxes)
        bx0, by0, bx1, by1 = (f(b[k] for b in boxes) for k, f in ((0, min), (1, min), (2, max), (3, max)))
        half = (max(abs(bx0), abs(bx1)) + margin_mm, max(abs(by0), abs(by1)) + margin_mm + (cap_mm * 2.2 if title else 0.0))
        size_mm = (2 * half[0], 2 * half[1])
        if title:
            width = measure(title, 'sans', cap_mm * 1.3, 0.08 if legends == 'engrave' else 0.04)[0]
            size_mm = (max(size_mm[0], width + 24.0 + 2 * cap_mm), size_mm[1])
    W, H = (float(v) for v in size_mm)
    if title:
        tw, _ = measure(title, 'sans', cap_mm * 1.3, 0.08 if legends == 'engrave' else 0.04)
        legend(title, -W / 2 + 12.0 + tw / 2, H / 2 - 7.0 - cap_mm * 0.65, cap_mm * 1.3, 'title')
    spots = []
    if screws:
        inset = 6.0
        spots = [(sx * (W / 2 - inset), sy * (H / 2 - inset)) for sx in (-1, 1) for sy in (-1, 1)]
        if W > 220:
            spots += [(0.0, sy * (H / 2 - inset)) for sy in (-1, 1)]
        for j, (sx, sy) in enumerate(spots):
            _screw(root, j, sx, sy, rng)
            holes.append([(sx + 2.1 * math.cos(a), sy + 2.1 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)])
    plate = _part(root, 'plate', _plate_mesh('PN_plate', W, H, thickness_mm, corner_mm, holes, plate_mat))
    if wiring:
        _behind(root, made, thickness_mm, rng)
    root['pn_items'] = [ob.name for ob in made]
    return _note(root, kind='panel', size_mm=[W, H], finish=finish if isinstance(finish, str) else list(finish), items=len(made), screws=len(spots),
                 screws_from=('parts' if _parts_lib() is not None else 'panels') if spots else None, holes=len(holes), tris=len(plate.data.polygons))


_MAKERS.update(toggle=toggle, rocker=rocker, push=push, guarded=guarded, rotary=rotary, breaker=breaker, key=key, lamp=lamp, knob=knob,
               slider=slider, socket=socket, label=label, engrave=engrave, placard=placard, sticker=sticker, stencil=stencil, handwriting=handwriting)
