#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Curves, bars and words drawn into numpy pictures, PNG written with zlib, and the telemetry film of a shot.

    python3 telemetry.py film DATA_FOLDER --frames A:B --out DIR [--beside FILM.mp4] [--place under|right]
                         [--frames-before N] [--channels a,b[2],c] [--gauges g,h] [--events kind,kind]
                         [--contract contracts.json] [--size 1920x1080] [--window 8] [--fps 24] [--jobs N]
                         [--title TEXT] [--film-start K]
    python3 telemetry.py sheet OUT.png        every letter of the font and one sample plot, to look at

The nodes have no plotting library and no image library, so this file draws by itself: a 5 x 7 letter font, filled
boxes, lines with soft edges (drawn three times as large and reduced), a line plot, a bar plot. A picture is a
numpy array (height, width, 3) of bytes; write_png() stores it. It needs numpy and the standard library, nothing of
Blender, and runs with the kit's Python on a CPU node.

The telemetry film shows what the data of a shot (the data folder: channels.npz, events.jsonl, META.json) does
at every frame: one row per chosen channel, drawn as a strip that scrolls under a fixed line for the present
moment (what is right of the line has not happened yet), the value at that moment as a number, a gauge for each
value a scene names, and a lane of event ticks with their kinds. A viewer who sees it beside the film can check
with his own eyes that the picture does what the curves do, when they do it. The picture is 1920 x 1080 by
default, or a band (--beside FILM.mp4: under the film, or right of it with --place right; the film's sound is
kept). Each row is drawn once for the whole shot and every frame cuts its window out of it: 960 frames of 1920 x
1080 with four rows were drawn in 4 s and encoded in 9 more on eight cores. The clock is the scene's: second 0 is the start of frame 1 of the first shot, and
frame f of a shot that has N frames of earlier shots before it is the moment (N + f - 1) / fps (--frames-before
N; 0 for a scene of one shot). Where the data does not reach, the strip is empty and the value is a dash: nothing
is drawn beyond what the program wrote.
"""
import json
import os
import re
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np

SERIES = [(86, 180, 233), (230, 159, 0), (0, 158, 115), (204, 121, 167), (240, 228, 66), (213, 94, 0), (0, 114, 178)]
DARK = dict(bg=(14, 16, 20), panel=(25, 28, 34), grid=(48, 53, 62), zero=(84, 91, 103), axis=(120, 128, 140), text=(226, 230, 236),
            dim=(142, 150, 162), now=(255, 255, 255), series=SERIES)
LIGHT = dict(bg=(255, 255, 255), panel=(248, 249, 250), grid=(226, 229, 233), zero=(170, 176, 184), axis=(96, 102, 112), text=(24, 27, 32),
             dim=(108, 114, 124), now=(0, 0, 0), series=[(0, 114, 178), (213, 94, 0), (0, 158, 115), (204, 121, 167), (230, 159, 0), (86, 180, 233)])


# ---------------------------------------------------------------- PNG
def png_bytes(img, level=6):
    """The PNG file of a picture: (H, W) grey, or (H, W, 1|2|3|4) for grey, grey with alpha, RGB, RGBA; 8 bits."""
    a = np.asarray(img)
    if a.dtype != np.uint8:
        a = np.clip(np.rint(a), 0, 255).astype(np.uint8)
    if a.ndim == 2:
        a = a[:, :, None]
    h, w, c = a.shape
    kind = {1: 0, 2: 4, 3: 2, 4: 6}[c]
    raw = np.zeros((h, 1 + w * c), np.uint8)               # every row begins with its filter byte: 0, no filter
    raw[:, 1:] = a.reshape(h, w * c)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, kind, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw.tobytes(), level)) + chunk(b'IEND', b''))


def write_png(path, img, level=6):
    tmp = '%s.tmp%d' % (path, os.getpid())
    with open(tmp, 'wb') as f:
        f.write(png_bytes(img, level))
    os.replace(tmp, path)


def read_png(path):
    """A PNG file as (H, W, channels) bytes. Reads what write_png() writes and any other 8-bit PNG that is not
    interlaced and has no palette. Rows that another writer filtered with the average or the Paeth filter are
    undone byte by byte in Python: fine for a plot, slow for a 4K frame (read those with ffmpeg)."""
    b = Path(path).read_bytes()
    if b[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('%s is not a PNG file' % path)
    pos, head, data = 8, None, []
    while pos + 8 <= len(b):
        n, tag = struct.unpack('>I', b[pos:pos + 4])[0], b[pos + 4:pos + 8]
        body = b[pos + 8:pos + 8 + n]
        if zlib.crc32(tag + body) & 0xffffffff != struct.unpack('>I', b[pos + 8 + n:pos + 12 + n])[0]:
            raise ValueError('%s: a damaged part (%s)' % (path, tag.decode('latin1')))
        if tag == b'IHDR':
            head = struct.unpack('>IIBBBBB', body)
        elif tag == b'IDAT':
            data.append(body)
        elif tag == b'IEND':
            break
        pos += 12 + n
    if head is None:
        raise ValueError('%s has no header' % path)
    w, h, depth, kind, _, _, lace = head
    if depth != 8 or kind not in (0, 2, 4, 6) or lace:
        raise ValueError('%s: only 8-bit pictures without palette and interlace are read here' % path)
    c = {0: 1, 4: 2, 2: 3, 6: 4}[kind]
    raw = np.frombuffer(zlib.decompress(b''.join(data)), np.uint8)
    if raw.size != h * (1 + w * c):
        raise ValueError('%s: %d bytes of picture, %d expected' % (path, raw.size, h * (1 + w * c)))
    raw = raw.reshape(h, 1 + w * c)
    out = np.zeros((h, w * c), np.uint8)
    prev = np.zeros(w * c, np.uint8)
    for y in range(h):
        f, row = int(raw[y, 0]), raw[y, 1:]
        if f == 0:
            cur = row.copy()
        elif f == 1:                                       # each byte was stored less the byte one pixel to the left
            cur = np.cumsum(row.reshape(w, c), axis=0, dtype=np.uint8).reshape(-1)
        elif f == 2:                                       # ... less the byte above
            cur = row + prev
        elif f in (3, 4):
            cur = np.zeros(w * c, np.uint8)
            r, p = row.tolist(), prev.tolist()
            o = [0] * (w * c)
            for i in range(w * c):
                a = o[i - c] if i >= c else 0
                up = p[i]
                if f == 3:
                    o[i] = (r[i] + (a + up) // 2) & 255
                else:
                    ul = p[i - c] if i >= c else 0
                    q = a + up - ul
                    da, db, dc = abs(q - a), abs(q - up), abs(q - ul)
                    o[i] = (r[i] + (a if da <= db and da <= dc else up if db <= dc else ul)) & 255
            cur[:] = o
        else:
            raise ValueError('%s: unknown row filter %d' % (path, f))
        out[y] = cur
        prev = cur
    return out.reshape(h, w, c)


# ---------------------------------------------------------------- the letters
# The usual 5 x 7 dot font, one letter per row from the space to the tilde, five columns each, the top dot the
# lowest bit. A character it does not have is drawn as a question mark.
_FONT = bytes.fromhex(
    '0000000000' '00005f0000' '0007000700' '147f147f14' '242a7f2a12' '2313086462' '3649552250' '0005030000'
    '001c224100' '0041221c00' '14083e0814' '08083e0808' '0050300000' '0808080808' '0060600000' '2010080402'
    '3e5149453e' '00427f4000' '4261514946' '2141454b31' '1814127f10' '2745454539' '3c4a494930' '0171090503'
    '3649494936' '064949291e' '0036360000' '0056360000' '0814224100' '1414141414' '0041221408' '0201510906'
    '324979413e' '7e1111117e' '7f49494936' '3e41414122' '7f4141221c' '7f49494941' '7f09090901' '3e4149497a'
    '7f0808087f' '00417f4100' '2040413f01' '7f08142241' '7f40404040' '7f020c027f' '7f0408107f' '3e4141413e'
    '7f09090906' '3e4151215e' '7f09192946' '4649494931' '01017f0101' '3f4040403f' '1f2040201f' '3f4038403f'
    '6314081463' '0708700807' '6151494543' '007f414100' '0204081020' '0041417f00' '0402010204' '4040404040'
    '0001020400' '2054545478' '7f48444438' '3844444420' '384444487f' '3854545418' '087e090102' '085454543c'
    '7f08040478' '00447d4000' '2040443d00' '7f10284400' '00417f4000' '7c04180478' '7c08040478' '3844444438'
    '7c14141408' '081414187c' '7c08040408' '4854545420' '043f444020' '3c4040207c' '1c2040201c' '3c4030403c'
    '4428102844' '0c5050503c' '4464544c44' '0008364100' '00007f0000' '0041360800' '0804081008')
_GLYPHS = ((np.frombuffer(_FONT, np.uint8).reshape(95, 5)[:, None, :] >> np.arange(7)[None, :, None]) & 1).astype(bool)      # (95, 7 rows, 5 columns)


def text_mask(s, scale=1):
    """The dots of a line of text: a truth array, 7 * scale high and 6 * scale wide per letter."""
    idx = [ord(ch) - 32 if 32 <= ord(ch) < 127 else 31 for ch in str(s)]
    if not idx:
        return np.zeros((7 * scale, 0), bool)
    g = np.concatenate([_GLYPHS[idx], np.zeros((len(idx), 7, 1), bool)], axis=2)       # one empty column after each letter
    m = g.transpose(1, 0, 2).reshape(7, -1)
    if scale > 1:
        m = np.repeat(np.repeat(m, scale, axis=0), scale, axis=1)
    return m


def text_size(s, scale=1):
    return 6 * scale * len(str(s)), 7 * scale


def text(img, x, y, s, color, scale=1, anchor='lt'):
    """Write s into the picture. anchor: l, c or r for x and t, m or b for y. What falls outside is cut. Returns
    the width in pixels."""
    m = text_mask(s, scale)
    h, w = m.shape
    x = int(round(x - (w / 2 if 'c' in anchor else w if 'r' in anchor else 0)))
    y = int(round(y - (h / 2 if 'm' in anchor else h if 'b' in anchor else 0)))
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1][m[y0 - y:y1 - y, x0 - x:x1 - x]] = color
    return w


# ---------------------------------------------------------------- boxes and lines
def canvas(w, h, color=(255, 255, 255)):
    img = np.empty((int(h), int(w), 3), np.uint8)
    img[:] = color
    return img


def rect(img, x0, y0, x1, y1, color):
    """Fill the box from (x0, y0) to (x1, y1), the far edges left out."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(int(round(x0)), 0), max(int(round(y0)), 0), min(int(round(x1)), W), min(int(round(y1)), H)
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = color


def frame(img, x0, y0, x1, y1, color):
    """The outline of a box, one pixel wide."""
    rect(img, x0, y0, x1, y0 + 1, color)
    rect(img, x0, y1 - 1, x1, y1, color)
    rect(img, x0, y0, x0 + 1, y1, color)
    rect(img, x1 - 1, y0, x1, y1, color)


def blend(img, alpha, color):
    """Lay a colour over the picture where alpha (floats 0..1, the picture's height and width) says so."""
    a = alpha[..., None]
    img[...] = (img * (1.0 - a) + np.asarray(color, np.float32) * a + 0.5).astype(np.uint8)


def curve_alpha(h, w, xs, ys, width=1.6, ss=3):
    """How much of each pixel of an h x w picture a line through the points (xs, ys) covers: floats 0..1. The line
    is drawn ss times as large with a square pen and reduced, which gives it soft edges. A point that is not a
    number breaks the line."""
    H, W = h * ss, w * ss
    pen = max(1, int(round(width * ss)))
    mask = np.zeros((H + pen, W + pen), bool)
    xs, ys = np.asarray(xs, np.float64).ravel() * ss, np.asarray(ys, np.float64).ravel() * ss
    ok = np.isfinite(xs) & np.isfinite(ys)
    if ok.any():
        # far outside the picture a line needs no points: hold it at a border a few pens away
        xs, ys = np.clip(np.where(ok, xs, 0), -3 * pen, W + 3 * pen), np.clip(np.where(ok, ys, 0), -3 * pen, H + 3 * pen)
        px, py = [xs[ok]], [ys[ok]]
        seg = ok[:-1] & ok[1:]
        if seg.any():
            x0, y0 = xs[:-1][seg], ys[:-1][seg]
            dx, dy = xs[1:][seg] - x0, ys[1:][seg] - y0
            n = (np.maximum(np.abs(dx), np.abs(dy)) + 1).astype(np.int64)        # points along each piece, one per pixel
            which = np.repeat(np.arange(len(n)), n)
            t = (np.arange(len(which)) - np.repeat(np.cumsum(n) - n, n)) / np.repeat(n, n)
            px.append(x0[which] + dx[which] * t)
            py.append(y0[which] + dy[which] * t)
        ix = np.rint(np.concatenate(px) - (pen - 1) / 2).astype(np.int64)
        iy = np.rint(np.concatenate(py) - (pen - 1) / 2).astype(np.int64)
        for oy in range(pen):
            for ox in range(pen):
                X, Y = ix + ox, iy + oy
                keep = (X >= 0) & (X < W + pen) & (Y >= 0) & (Y < H + pen)
                mask[Y[keep], X[keep]] = True
    return mask[:H, :W].reshape(h, ss, w, ss).mean(axis=(1, 3), dtype=np.float32)


def ticks(lo, hi, n=5):
    """About n round numbers from lo to hi (steps of 1, 2 or 5 times a power of ten)."""
    if not (np.isfinite(lo) and np.isfinite(hi)) or hi <= lo:
        return [lo]
    raw = (hi - lo) / max(n, 1)
    p = 10.0 ** np.floor(np.log10(raw))
    step = min((m * p for m in (1, 2, 5, 10)), key=lambda s: abs(s - raw))
    if step <= 0 or lo + step == lo or hi - step == hi:
        return [float(lo), float(hi)]
    first = np.ceil(lo / step - 1e-9) * step
    out = []
    v = first
    while v <= hi + 1e-9 * step:
        out.append(0.0 if abs(v) < step * 1e-9 else float(v))
        if v + step <= v:
            break
        v += step
    return out


def num(v, digits=4):
    """A number as a short text: four figures, no trailing zeros."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if not np.isfinite(v):
        return 'nan' if np.isnan(v) else ('inf' if v > 0 else '-inf')
    if v == 0:
        return '0'
    s = '%.*g' % (digits, v)
    if 'e' in s:
        m, e = s.split('e')
        return '%se%d' % (m.rstrip('0').rstrip('.') if '.' in m else m, int(e))
    return s


# ---------------------------------------------------------------- plots
def _limits(vals, given, log):
    if given:
        return float(given[0]), float(given[1])
    v = np.concatenate([np.asarray(a, float).ravel() for a in vals] or [np.zeros(1)])
    v = v[np.isfinite(v)]
    if log:
        v = v[v > 0]
    if not len(v):
        return (0.1, 1.0) if log else (0.0, 1.0)
    lo, hi = float(v.min()), float(v.max())
    if log:
        return (lo / 2, hi * 2) if hi <= lo else (lo / 1.12, hi * 1.12)
    if hi <= lo:
        pad = abs(lo) * 0.05 or 0.5
        return lo - pad, hi + pad
    return lo - 0.06 * (hi - lo), hi + 0.06 * (hi - lo)


def _log_ticks(lo, hi):
    out = []
    for e in range(int(np.floor(np.log10(lo))), int(np.ceil(np.log10(hi))) + 1):
        for m in ((1, 2, 5) if np.log10(hi / lo) < 2.5 else (1,)):
            if lo <= m * 10.0 ** e <= hi:
                out.append(m * 10.0 ** e)
    return out or [lo, hi]


def plot(series, size=(720, 380), title='', xlabel='', ylabel='', logx=False, logy=False, vlines=(), hlines=(), xlim=None, ylim=None,
         theme=None):
    """A line plot as a picture. series: [{"y": values, "x": values (else 0, 1, 2 ...), "name": text, "color":
    (r, g, b), "dots": True for marks without a line}, ...]. vlines and hlines: [(value, text), ...] marks across
    the plot. logx, logy: an axis in powers of ten (values that are not positive are left out)."""
    th = theme or LIGHT
    w, h = int(size[0]), int(size[1])
    img = canvas(w, h, th['bg'])
    L, R, T, B = 80, 18, 34 if title else 14, 44 if xlabel else 26
    pw, ph = w - L - R, h - T - B
    rows = []
    for i, s in enumerate(series):
        y = np.asarray(s['y'], float).ravel()
        x = np.asarray(s['x'], float).ravel() if s.get('x') is not None else np.arange(len(y), dtype=float)
        rows.append((x, y, str(s.get('name') or ''), tuple(s.get('color') or th['series'][i % len(th['series'])]), bool(s.get('dots'))))
    x0, x1 = _limits([r[0] for r in rows], xlim, logx)
    y0, y1 = _limits([r[1] for r in rows] + [[v for v, _ in hlines]], ylim, logy)
    fx = (lambda v: np.log10(np.maximum(v, 1e-300))) if logx else (lambda v: np.asarray(v, float))
    fy = (lambda v: np.log10(np.maximum(v, 1e-300))) if logy else (lambda v: np.asarray(v, float))
    X = lambda v: (fx(v) - fx(x0)) / (fx(x1) - fx(x0)) * (pw - 1)
    Y = lambda v: (1.0 - (fy(v) - fy(y0)) / (fy(y1) - fy(y0))) * (ph - 1)
    area = img[T:T + ph, L:L + pw]
    area[:] = th['panel']
    for v in (_log_ticks(x0, x1) if logx else ticks(x0, x1, 6)):
        px = int(round(float(X(v))))
        if 0 <= px < pw:
            area[:, px] = th['grid']
            text(img, L + px, T + ph + 5, num(v, 3), th['dim'], 1, 'ct')
    for v in (_log_ticks(y0, y1) if logy else ticks(y0, y1, 5)):
        py = int(round(float(Y(v))))
        if 0 <= py < ph:
            area[py, :] = th['zero'] if v == 0 and not logy else th['grid']
            text(img, L - 6, T + py, num(v, 3), th['dim'], 1, 'rm')
    for v, label in hlines:
        py = int(round(float(Y(v))))
        if 0 <= py < ph:
            area[py, ::2] = th['axis']
            text(img, L + pw - 4, T + py - 3, label, th['dim'], 1, 'rb')
    for v, label in vlines:
        px = int(round(float(X(v))))
        if 0 <= px < pw:
            area[::2, px] = th['axis']
            text(img, L + px + 4, T + 4, label, th['dim'], 1, 'lt')
    for x, y, _, col, dots in rows:
        good = np.isfinite(x) & np.isfinite(y) & ((x > 0) | (not logx)) & ((y > 0) | (not logy))
        xs, ys = np.where(good, X(np.where(good, x, x1)), np.nan), np.where(good, Y(np.where(good, y, y1)), np.nan)
        if dots:
            for a, b in zip(xs[good], ys[good]):
                rect(area, a - 2, b - 2, a + 3, b + 3, col)
        else:
            blend(area, curve_alpha(ph, pw, xs, ys), col)
    frame(img, L - 1, T - 1, L + pw + 1, T + ph + 1, th['axis'])
    if title:                                              # a long title in small letters, so that its end is not cut off
        text(img, L, 9, title, th['text'], 2 if text_size(title, 2)[0] <= w - L - 8 else 1, 'lt')
    if xlabel:
        text(img, L + pw // 2, h - 6, xlabel, th['text'], 1, 'cb')
    if ylabel:                                              # upright along the left edge: the letters turned a quarter
        m = np.rot90(text_mask(ylabel, 1))
        y_ = T + max(0, (ph - m.shape[0]) // 2)
        m = m[:max(0, h - y_)]
        img[y_:y_ + m.shape[0], 4:4 + m.shape[1]][m] = th['text']
    named = [r for r in rows if r[2]]
    if len(named) > 1 or (named and not title):
        for i, (_, _, name, col, _) in enumerate(named):
            wid = text_size(name)[0]
            rect(img, L + pw - wid - 26, T + 8 + 12 * i, L + pw - wid - 12, T + 13 + 12 * i, col)
            text(img, L + pw - 6, T + 7 + 12 * i, name, th['text'], 1, 'rt')
    return img


def bars(labels, groups, size=(720, 380), title='', unit='', limit=None, theme=None):
    """Bars lying on their side: one line per label, in it one bar per group. groups: {name: [a value per label]}.
    limit: a value marked by a line across the plot (a tolerance), with its text: (value, text)."""
    th = theme or LIGHT
    w = int(size[0])
    names = list(groups)
    per = 9 * len(names) + 7
    h = max(int(size[1]), 62 + per * len(labels))
    img = canvas(w, h, th['bg'])
    L = min(w // 2, 16 + 6 * max([len(str(s)) for s in labels] or [1]))
    T, B, R = 34 if title else 14, 28, 96
    pw = w - L - R
    vals = np.array([[float(v) if v is not None and np.isfinite(v) else 0.0 for v in groups[n]] for n in names] or [[0.0]])
    top = max(float(vals.max()), limit[0] if limit else 0.0, 1e-30) * 1.08
    rect(img, L, T, L + pw, h - B, th['panel'])
    for v in ticks(0, top, 5):
        px = L + int(v / top * (pw - 1))
        img[T:h - B, px] = th['grid']
        text(img, px, h - B + 5, num(v, 3), th['dim'], 1, 'ct')
    for i, lab in enumerate(labels):
        y = T + 4 + per * i
        text(img, L - 6, y + (per - 7) // 2, lab, th['text'], 1, 'rm')
        for k, n in enumerate(names):
            col = th['series'][k % len(th['series'])]
            rect(img, L, y + 9 * k, L + max(1, int(vals[k][i] / top * (pw - 1))), y + 9 * k + 7, col)
            text(img, L + int(vals[k][i] / top * (pw - 1)) + 4, y + 9 * k, num(groups[n][i], 3), th['dim'], 1, 'lt')
    frame(img, L - 1, T - 1, L + pw + 1, h - B + 1, th['axis'])
    if title:
        text(img, 12, 9, title, th['text'], 2 if text_size(title, 2)[0] <= w - 20 else 1, 'lt')
    for k, n in enumerate(names):
        col = th['series'][k % len(th['series'])]
        rect(img, w - R + 8, T + 12 * k + 1, w - R + 18, T + 12 * k + 7, col)
        text(img, w - R + 22, T + 12 * k, n, th['text'], 1, 'lt')
    if limit:                                               # a dotted line across the bars, named under the groups
        px = L + int(limit[0] / top * (pw - 1))
        img[T:h - B:2, px] = th['text']
        img[T + 12 * len(names) + 2:T + 12 * len(names) + 9:2, w - R + 12] = th['text']
        text(img, w - R + 22, T + 12 * len(names) + 2, limit[1], th['text'], 1, 'lt')
    if unit:
        text(img, L + pw, h - 6, unit, th['text'], 1, 'rb')
    return img


# ---------------------------------------------------------------- the data folder
class Data:
    """The data folder of a shot, read as it is laid down (channels.npz with `rate`, `t0` and one array `c_<name>`
    per channel; events.jsonl; META.json): D.rate, D.t0, D.end, D.n, D.t, D.names, D[name], D.events(kind), D.meta,
    D.at(name, seconds), D.frame(name, f, fps, frames_before). The readers here take any object that has these.
    Seconds are the scene's clock (0 at frame 1 of the first shot; t0 may be negative). A moment the data does
    not hold is an error, never a guess beyond its ends."""

    def __init__(self, folder):
        self.folder = Path(folder)
        with np.load(self.folder / 'channels.npz', allow_pickle=False) as z:
            self.rate = float(z['rate'])
            self.t0 = float(z['t0']) if 't0' in z.files else 0.0
            self._c = {k[2:]: np.asarray(z[k], np.float64) for k in z.files if k.startswith('c_')}
        if not np.isfinite(self.rate) or self.rate <= 0 or not np.isfinite(self.t0):
            raise ValueError('invalid channel clock')
        if not self._c or any(v.ndim not in (1, 2) or not v.size or not np.isfinite(v).all() for v in self._c.values()):
            raise ValueError('invalid or missing channel samples')
        if len({len(v) for v in self._c.values()}) != 1:
            raise ValueError('channels have different lengths')
        self.names = sorted(self._c)
        self.meta = json.loads((self.folder / 'META.json').read_text())
        if self.meta.get('rate', self.rate) != self.rate or self.meta.get('t0', self.t0) != self.t0:
            raise ValueError('META.json and channels.npz use different clocks')
        order = [k for k in (self.meta.get('channels') or {}) if k in self._c]       # the order the program gave them in
        self.names = order + [k for k in self.names if k not in order]
        self.n = max([len(v) for v in self._c.values()] or [0])
        self.t = self.t0 + np.arange(self.n) / self.rate
        self.end = self.t0 + max(self.n - 1, 0) / self.rate
        self._ev = []
        for i, line in enumerate((self.folder / 'events.jsonl').read_text().splitlines(), 1):
            if line.strip():
                try:
                    ev = json.loads(line)
                    if not isinstance(ev, dict) or not isinstance(ev.get('kind'), str) or type(ev.get('t')) not in (float, int) or not np.isfinite(ev['t']):
                        raise ValueError('invalid event')
                    if self._ev and ev['t'] < self._ev[-1]['t']:
                        raise ValueError('events out of order')
                    self._ev.append(ev)
                except ValueError as exc:
                    raise ValueError('%s/events.jsonl line %d: %s' % (self.folder, i, exc)) from exc
        if self.meta.get('events', len(self._ev)) != len(self._ev):
            raise ValueError('event count differs from META.json')

    def __getitem__(self, name):
        return self._c[name]

    def __contains__(self, name):
        return name in self._c

    def events(self, kind=None):
        return [e for e in self._ev if kind is None or e.get('kind') == kind]

    def at(self, name, seconds):
        """The value at a moment, between two steps by a straight line. A moment outside the data is an error."""
        if not holds(self, seconds):
            s = np.asarray(seconds, float)
            raise ValueError('the data covers %.4f s to %.4f s; %.4f s to %.4f s was asked for' % (self.t0, self.end, s.min(), s.max()))
        return sample(self._c[name], (np.asarray(seconds, float) - self.t0) * self.rate)

    def frame(self, name, f, fps=24, frames_before=0):
        """The value at frame f (it may be fractional) of a shot with `frames_before` frames of earlier shots."""
        return self.at(name, moment(f, fps, frames_before))


def moment(f, fps=24.0, frames_before=0):
    """The scene's second at which frame f of a shot begins: (frames of the shots before it + f - 1) / fps."""
    return (float(frames_before) + np.asarray(f, float) - 1.0) / float(fps)


def sample(a, pos):
    """Rows of an array at places that need not be whole numbers (a straight line between two rows)."""
    a = np.asarray(a, np.float64)
    pos = np.clip(np.asarray(pos, np.float64), 0, len(a) - 1)
    i = np.minimum(np.floor(pos).astype(np.int64), max(len(a) - 2, 0))
    w = pos - i
    j = np.minimum(i + 1, len(a) - 1)
    if a.ndim > 1:
        w = w[..., None] if np.ndim(w) else w
    return a[i] * (1 - w) + a[j] * w


def holds(D, seconds):
    """Is every one of these moments inside what the data covers? Reading outside is an error, never a value made
    up from the last sample: only the rounding of the clock's own arithmetic is let through at both ends."""
    s = np.asarray(seconds, float)
    eps = 8 * np.spacing(max(1.0, abs(D.t0), abs(D.end)))
    return bool(np.all((s >= D.t0 - eps) & (s <= D.end + eps)))


_READER = []


def reader():
    """The kit's own module for data folders (kit/channels.py, beside this file) where the kit has it, else None.
    One reader of the format is better than two: with it there, everything here reads through its load()."""
    if not _READER:
        mod, p = None, Path(__file__).resolve().parent / 'channels.py'
        if p.is_file():
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location('c2v_kit_channels', p)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                mod = mod if hasattr(mod, 'load') else None
            except Exception:                              # a kit whose module does not load here: the reader below reads the same files
                mod = None
        _READER.append(mod)
    return _READER[0]


def load(folder):
    """The data of a folder: through the kit's channels.load where the kit has that module, else by the class
    Data above (the same files, numpy alone). Both give rate, t0, end, n, t, names, D[name], events(kind), meta,
    at(name, seconds) and frame(name, f, fps, frames_before)."""
    if hasattr(folder, 'rate') and hasattr(folder, 'names'):
        return folder
    mod = reader()
    return mod.load(str(folder)) if mod else Data(folder)


def pick(D, spec):
    """The curves a channel name stands for: 'speed' -> the channel; 'body[2]' -> its third column;
    'body[0,1,2]' -> those columns; a channel of several columns without a choice -> its first three.
    Returns [(label, values), ...]."""
    m = re.fullmatch(r'\s*([^\[\]]+?)\s*(?:\[([\d,\s]+)\])?\s*', str(spec))
    if not m or m[1] not in D:
        raise KeyError('no channel %r in the data (it has: %s)' % (spec, ', '.join(D.names)))
    a = np.asarray(D[m[1]], np.float64)
    if a.ndim == 1:
        return [(m[1], a)]
    cols = [int(x) for x in m[2].replace(' ', '').split(',') if x != ''] if m[2] else list(range(min(3, a.shape[1])))
    return [('%s[%d]' % (m[1], k), a[:, k]) for k in cols if 0 <= k < a.shape[1]]


# ---------------------------------------------------------------- the telemetry film
_FILM = {}                                                 # what every frame is cut from: filled once, then inherited by the worker processes


def _contract_choice(contract):
    """What a contract says about the panel: its own block `proof.telemetry`, and the `value` channels as gauges."""
    out = {}
    try:
        c = json.loads(Path(contract).read_text()) if contract else {}
    except (OSError, ValueError):
        c = {}
    tel = (c.get('proof') or {}).get('telemetry') if isinstance(c.get('proof'), dict) else None
    if isinstance(tel, dict):
        out.update({k: tel[k] for k in ('channels', 'gauges', 'events', 'window', 'title', 'place') if tel.get(k)})
    if 'gauges' not in out and isinstance(c.get('data'), dict):
        g = [x.get('name') for x in c['data'].get('channels') or [] if isinstance(x, dict) and x.get('kind') == 'value' and x.get('name')]
        if g:
            out['gauges'] = g
    return out


STRIP_BYTES = 600 * 1000 * 1000                            # what the strips of one shot may take in memory, all rows together


def _film_setup(D, frames, size, channels, gauges, events, window, fps, title, before=0, now=0.5, theme=None):
    """Draw everything that does not change from frame to frame: the page, and for each row the whole shot as one
    long strip from which a frame cuts its window."""
    th = theme or DARK
    W, H = size
    s = 2 if W >= 1100 or (W >= 600 and H >= 900) else 1   # the size of the letters
    m = 8 * s
    fa, fb = frames[0], frames[-1]
    ta, tb = float(moment(fa, fps, before)), float(moment(fb, fps, before))
    head, lane, gh = 22 * s, 30 * s, (40 * s if gauges else 0)
    LW = 120 * s
    sx, sw = m + LW, W - 2 * m - LW                        # where the strips begin, and their width
    pps = sw / float(window)
    pad = int(round(now * sw))
    long_w = sw + int(np.ceil((tb - ta) * pps)) + 2
    rows, left_out = [], []
    room = H - head - lane - gh - 3 * m
    for spec in channels:
        try:
            got = pick(D, spec)
        except KeyError:
            left_out.append(str(spec))
            continue
        name = re.sub(r'\[.*', '', str(spec)).strip()
        rows.append(dict(spec=str(spec), name=name, curves=got, unit=str(((D.meta.get('channels') or {}).get(name) or {}).get('unit') or '')))
    fit = max(1, int(room // (34 * s)))                    # a row lower than that cannot be read
    left_out += [r['spec'] for r in rows[fit:]]
    rows = rows[:fit]
    rh = int(min(150 * s, (room - (len(rows) - 1) * (m // 2)) // max(len(rows), 1))) if rows else 0
    asked = float(window)
    most = STRIP_BYTES // max(1, 3 * rh * max(len(rows), 1))       # the columns one strip may have: each row is drawn once for the whole shot
    if long_w > most and tb > ta:                          # a window so short that the shot's strips would not fit the memory: widened, and said
        pps = max(most - sw - 2, sw) / (tb - ta)
        window = sw / pps
        pad = int(round(now * sw))
        long_w = sw + int(np.ceil((tb - ta) * pps)) + 2
    # the moments a column of the long strip stands for, and the samples that fall into the strip
    i0 = max(0, int(np.floor((ta - now * window - D.t0) * D.rate)))
    i1 = min(D.n, int(np.ceil((tb + (1 - now) * window - D.t0) * D.rate)) + 1)
    tt = D.t0 + np.arange(i0, i1) / D.rate
    xs = pad + (tt - ta) * pps
    base = canvas(W, H, th['bg'])
    text(base, m, m // 2 + 2, title[:max(0, (W - 2 * m) // (6 * s) - 30)], th['text'], s, 'lt')      # the moment and the frame stand right of it
    y = head + m
    for r in rows:
        lo = min(float(np.nanmin(c[1])) for c in r['curves'])
        hi = max(float(np.nanmax(c[1])) for c in r['curves'])
        if hi <= lo:
            lo, hi = lo - 0.5, hi + 0.5
        lo, hi = lo - 0.08 * (hi - lo), hi + 0.08 * (hi - lo)
        strip = canvas(long_w, rh, th['panel'])
        for sec in range(int(np.floor(ta - window)), int(np.ceil(tb + window)) + 1):     # a line at every whole second
            px = int(round(pad + (sec - ta) * pps))
            if 0 <= px < long_w:
                strip[:, px] = th['grid']
        for v in ticks(lo, hi, 3):
            py = int(round((1 - (v - lo) / (hi - lo)) * (rh - 1)))
            if 0 <= py < rh:
                strip[py, :] = th['zero'] if v == 0 else th['grid']
        for k, (_, vals) in enumerate(r['curves']):
            ys = (1 - (vals[i0:i1] - lo) / (hi - lo)) * (rh - 1)
            blend(strip, curve_alpha(rh, long_w, xs, ys, width=1.0 * s), th['series'][k % len(th['series'])])
        n = len(r['curves'])
        small = 1 if n > 1 and 11 * s + 9 * s * n > rh else s      # several values under each other: smaller letters where the row is low
        r.update(y=y, lo=lo, hi=hi, strip=strip, vs=(s + 1 if n == 1 else small, 9 * small))
        label = (r['curves'][0][0] if n == 1 else r['name'])[:max(4, (LW - 36) // (6 * s))]      # one column of several: "body[2]"
        wd = text(base, m, y + 2, label, th['text'], s, 'lt')
        if r['unit'] and n > 1 and wd + 6 * s * (len(r['unit']) + 1) < LW - 36:
            text(base, m + wd + 4 * s, y + 2, r['unit'], th['dim'], s, 'lt')
        text(base, sx - 4, y + 1, num(hi, 3), th['dim'], 1, 'rt')
        text(base, sx - 4, y + rh - 1, num(lo, 3), th['dim'], 1, 'rb')
        frame(base, sx - 1, y - 1, sx + sw + 1, y + rh + 1, th['grid'])
        y += rh + m // 2
    # the lane of events: a tick at the moment, the kind above it; and the seconds under it
    ly = y + m // 2 if rows else head + m
    ev = [e for e in D.events() if isinstance(e.get('t'), (int, float)) and (not events or e.get('kind') in events)]
    kinds = sorted({str(e.get('kind')) for e in ev})
    lane_img = canvas(long_w, lane, th['panel'])
    free = [-10 ** 9, -10 ** 9]                             # where the last word of each of the two lines of words ends
    for e in ev:
        px = int(round(pad + (float(e['t']) - ta) * pps))
        if not -200 <= px < long_w + 200:
            continue
        col = th['series'][kinds.index(str(e.get('kind'))) % len(th['series'])]
        if isinstance(e.get('until'), (int, float)):       # something that lasts: a bar to its end
            rect(lane_img, px, lane - 9 * s, int(round(pad + (float(e['until']) - ta) * pps)), lane - 7 * s, col)
        rect(lane_img, px, 16 * s, px + s, lane - 6 * s, col)
        word = str(e.get('kind'))[:14]
        for line in (0, 1):
            if px - 2 > free[line]:
                free[line] = px + text(lane_img, px, 1 + 8 * s * line, word, col, s, 'lt') + 2 * s
                break
    for sec in range(int(np.floor(ta - window)), int(np.ceil(tb + window)) + 1):
        px = int(round(pad + (sec - ta) * pps))
        if 0 <= px < long_w and (pps >= 60 * s or sec % 5 == 0):
            text(lane_img, px + 2, lane - 1, '%d s' % sec, th['dim'], 1, 'lb')
            lane_img[lane - 5 * s:, px] = th['axis']
    text(base, m, ly + 2, 'events', th['text'], s, 'lt')
    frame(base, sx - 1, ly - 1, sx + sw + 1, ly + lane + 1, th['grid'])
    # the gauges: a name, a bar over the range the value has in this shot, the value
    gy, gs = ly + lane + m, []
    if gauges:
        # A gauge needs a label and a positive bar width beside its eight-digit value.
        fit = (W - 2 * m) // (96 * s)
        left_out.extend(gauges[fit:])
        gauges = gauges[:fit]
        gw = min(280 * s, (W - 2 * m) // max(len(gauges), 1))
        for k, spec in enumerate(gauges):
            try:
                label, vals = pick(D, spec)[0]
            except KeyError:
                left_out.append(str(spec))
                continue
            lo, hi = float(np.nanmin(vals)), float(np.nanmax(vals))
            if hi <= lo:
                lo, hi = lo - 0.5, hi + 0.5
            x = m + k * gw
            text(base, x, gy, label[:min(20, gw // (6 * s) - 1)], th['dim'], s, 'lt')
            bx0, bx1, by = x, x + gw - 56 * s, gy + 10 * s        # right of the bar: room for the value, eight figures
            rect(base, bx0, by, bx1, by + 8 * s, th['panel'])
            text(base, bx0, by + 9 * s, num(lo, 3), th['dim'], 1, 'lt')
            text(base, bx1, by + 9 * s, num(hi, 3), th['dim'], 1, 'rt')
            gs.append(dict(vals=vals, lo=lo, hi=hi, x0=bx0, x1=bx1, y=by, tx=bx1 + 3 * s))
    _FILM.clear()
    _FILM.update(D=D, base=base, rows=rows, lane=lane_img, ly=ly, sx=sx, sw=sw, pad=pad, pps=pps, ta=ta, fps=fps, s=s, m=m, th=th,
                 gauges=gs, W=W, H=H, head=head, before=before)
    held = [f for f in (fa, fb) if not holds(D, moment(f, fps, before))]
    return dict(rows=[r['spec'] for r in rows], gauges=len(gs), events=len(ev), kinds=kinds, left_out=left_out, row_height=rh, strip=[sx, sw],
                window_used=float(window), window_note=None if window == asked else 'the window was widened from %s s to %s s: at %s s the strips of this shot would not fit %d MB' % (num(asked, 3), num(window, 3), num(asked, 3), STRIP_BYTES // 1000000),
                seconds_of=[round(ta, 6), round(tb, 6)], data_covers=[round(D.t0, 6), round(D.end, 6)], covered=not held)


def film_frame(f):
    """The panel at frame f of the shot, as a picture."""
    F = _FILM
    th, s, m, sx, sw, D = F['th'], F['s'], F['m'], F['sx'], F['sw'], F['D']
    t = float(moment(f, F['fps'], F['before']))
    img = F['base'].copy()
    x0 = int(round((t - F['ta']) * F['pps']))
    pos = (t - D.t0) * D.rate
    there = holds(D, t)                                     # outside the data there is no value to show
    for r in F['rows']:
        part = r['strip'][:, x0:x0 + sw]
        img[r['y']:r['y'] + part.shape[0], sx:sx + part.shape[1]] = part
        size, step = r['vs']
        for k, (_, vals) in enumerate(r['curves']):
            wd = text(img, m, r['y'] + 11 * s + step * k, num(float(sample(vals, pos)), 4) if there else '-', th['series'][k % len(th['series'])], size, 'lt')
            if r['unit'] and len(r['curves']) == 1:           # one value: its unit after it, on the same foot
                text(img, m + wd + 3 * s, r['y'] + 11 * s + 7, r['unit'][:8], th['dim'], s, 'lt')
    part = F['lane'][:, x0:x0 + sw]
    img[F['ly']:F['ly'] + part.shape[0], sx:sx + part.shape[1]] = part
    top = F['rows'][0]['y'] if F['rows'] else F['ly']
    rect(img, sx + F['pad'], top - 3, sx + F['pad'] + max(1, s), F['ly'] + part.shape[0] + 3, th['now'])       # the present moment
    for g in F['gauges'] if there else []:
        v = float(sample(g['vals'], pos))
        zero = min(max(0.0, g['lo']), g['hi'])               # the bar grows from zero where the range holds it
        a, b = sorted(((zero - g['lo']) / (g['hi'] - g['lo']), (v - g['lo']) / (g['hi'] - g['lo'])))
        w = g['x1'] - g['x0']
        rect(img, g['x0'] + a * w, g['y'], g['x0'] + max(b * w, a * w + 2), g['y'] + 8 * s, th['series'][1])
        text(img, g['tx'], g['y'], num(v, 3), th['text'], s, 'lt')
    text(img, F['W'] - m, m // 2 + 2, 't %7.3f s   frame %4d' % (t, f), th['text'], s, 'rt')
    return img


def _film_write(f):
    write_png(os.path.join(_FILM['out'], '%04d.png' % f), film_frame(f), level=2)
    return f


def find_ffmpeg(given=None):
    import shutil
    for p in (given, os.path.expanduser('~/bin/ffmpeg'), shutil.which('ffmpeg')):
        if p and os.path.isfile(p):
            return p
    return None


def probe(ff, path):
    """Width, height and whether there is sound, read from what ffmpeg says about a film file."""
    p = subprocess.run([ff, '-hide_banner', '-nostdin', '-i', str(path)], capture_output=True, text=True, timeout=120)
    v = re.search(r'Stream #\S+.*Video:.*?\b(\d{2,5})x(\d{2,5})\b', p.stderr)
    if not v:
        raise ValueError('cannot read %s: %s' % (path, p.stderr[-200:]))
    return int(v[1]), int(v[2]), bool(re.search(r'Stream #\S+.*Audio:', p.stderr))


def film(data, frames, out, channels=None, gauges=None, events=None, contract=None, size=None, window=None, fps=24.0, beside=None,
         place=None, film_start=None, jobs=None, title=None, ffmpeg=None, encode=True, log=print, frames_before=0):
    """The telemetry film of the frames (first, last) of a shot: OUT/NNNN.png for every frame, OUT/telemetry.mp4,
    and with `beside` OUT/beside.mp4, the film with the panel under it or right of it and the film's sound.
    frames_before: the frames of the shots before this one in the scene (the scene's clock runs through them).
    film_start: the picture of `beside` at which the first of these frames sits, counted from 0 (default:
    frames_before + first frame - 1, as when the film is the scene's shots one after the other without handles).
    Returns what was made."""
    t0 = time.time()
    D = load(data)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    fa, fb = int(frames[0]), int(frames[1])
    if fb < fa:
        raise ValueError('frames %d:%d: the last is before the first' % (fa, fb))
    said = _contract_choice(contract)
    channels = list(channels or said.get('channels') or D.names[:6])
    gauges = list(gauges if gauges is not None else said.get('gauges') or [])
    events = list(events or said.get('events') or [])
    window = float(window or said.get('window') or 8.0)
    place = place if place in ('under', 'right') else said.get('place') if said.get('place') in ('under', 'right') else 'under'
    ff = find_ffmpeg(ffmpeg)
    fw = fh = None
    if beside:
        if not ff:
            raise RuntimeError('no ffmpeg: the film cannot be read')
        fw, fh, has_sound = probe(ff, beside)
    if size is None:
        size = (1920, 1080) if not beside else (1920, 480) if place == 'under' else (720, 1080)
    W, H = [int(v) // 2 * 2 for v in size]
    title = title or said.get('title') or '%s   %g steps a second' % (D.meta.get('program') or 'data', D.rate)
    made = _film_setup(D, list(range(fa, fb + 1)), (W, H), channels, gauges, events, window, float(fps), str(title), before=int(frames_before))
    _FILM['out'] = str(out)
    todo = list(range(fa, fb + 1))
    jobs = max(1, min(int(jobs or len(os.sched_getaffinity(0)) or 1), len(todo)))        # the cores this job may use, not those of the node
    if jobs > 1:
        import multiprocessing
        with multiprocessing.get_context('fork').Pool(jobs) as pool:
            for _ in pool.imap_unordered(_film_write, todo, chunksize=8):
                pass
    else:
        for f in todo:
            _film_write(f)
    res = dict(made, frames=[fa, fb], frames_before=int(frames_before), size=[W, H], dir=str(out), window=window, fps=float(fps), jobs=jobs,
               draw_seconds=round(time.time() - t0, 1))
    if not encode:
        return res
    if not ff:
        res['error'] = 'no ffmpeg: the pictures are there, the film is not'
        return res
    n = len(todo)
    common = ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    seq = ['-framerate', '%g' % fps, '-start_number', str(fa), '-i', str(out / '%04d.png')]
    p = subprocess.run([ff, '-y', '-nostdin', '-loglevel', 'error'] + seq + ['-frames:v', str(n)] + common + [str(out / 'telemetry.mp4')],
                       capture_output=True, text=True, timeout=900 + 2 * n)
    res['file'] = str(out / 'telemetry.mp4') if p.returncode == 0 else None
    if p.returncode:
        res['error'] = p.stderr[-400:]
    if beside and p.returncode == 0:
        k = int(film_start) if film_start is not None else int(frames_before) + fa - 1
        if place == 'under':
            sw_, sh_ = W, int(round(W * fh / fw / 2)) * 2
            lay = 'vstack'
        else:
            sw_, sh_ = int(round(H * fw / fh / 2)) * 2, H
            lay = 'hstack'
        graph = ('[0:v]trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS,scale=%d:%d[f];[f][1:v]%s=inputs=2:shortest=1[v]' % (k, k + n, sw_, sh_, lay))
        maps = ['-map', '[v]']
        if has_sound:
            graph += ';[0:a]atrim=start=%.6f:duration=%.6f,asetpts=PTS-STARTPTS[a]' % (k / fps, n / fps)
            maps += ['-map', '[a]', '-c:a', 'aac', '-b:a', '192k']
        p = subprocess.run([ff, '-y', '-nostdin', '-loglevel', 'error', '-progress', 'pipe:1', '-i', str(beside)] + seq + ['-filter_complex', graph] + maps
                           + ['-frames:v', str(n)] + common + [str(out / 'beside.mp4')], capture_output=True, text=True, timeout=1800 + 4 * n)
        res['beside'] = str(out / 'beside.mp4') if p.returncode == 0 else None
        res['beside_of'] = dict(film=str(beside), size=[fw, fh], start=k, sound=has_sound, place=place)
        if p.returncode:
            res['error'] = p.stderr[-400:] or 'beside encoding failed'
        else:
            counts = re.findall(r'^frame=\s*(\d+)', p.stdout, re.M)
            if not counts or int(counts[-1]) != n:
                res['error'] = 'beside film has %s frames, expected %s' % (counts[-1] if counts else 'unknown', n)
                res['beside'] = None
                (out / 'beside.mp4').unlink(missing_ok=True)
    res['seconds'] = round(time.time() - t0, 1)
    log('telemetry: %d frames %d x %d in %.0f s%s' % (n, W, H, res['seconds'], ', beside the film' if res.get('beside') else ''))
    return res


def sheet(path):
    """Every letter of the font and one of each plot: a picture to look at after a change here."""
    img = canvas(900, 760)
    for i, line in enumerate((' !"#$%&\'()*+,-./0123456789:;<=>?', '@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_', '`abcdefghijklmnopqrstuvwxyz{|}~')):
        text(img, 16, 12 + 20 * i, line, (20, 20, 20), 2)
        text(img, 480, 16 + 20 * i, line, (20, 20, 20), 1)
    t = np.linspace(0, 4, 2000)
    p = plot([dict(x=t, y=np.exp(-0.6 * t) * np.cos(9 * t), name='swing'), dict(x=t, y=np.exp(-0.6 * t), name='envelope')], size=(440, 300),
             title='a decaying swing', xlabel='seconds', ylabel='metres', vlines=[(1.0, 'push')], hlines=[(0.5, 'half')])
    img[80:380, 10:450] = p
    f = np.logspace(-1, 1.3, 60)
    g = 1 / np.sqrt((1 - (f / 2) ** 2) ** 2 + (0.2 * f / 2) ** 2)
    img[80:380, 455:895] = plot([dict(x=f, y=g, name='gain'), dict(x=f[::6], y=g[::6], name='measured', dots=True)], size=(440, 300),
                                title='gain against frequency', xlabel='Hz', logx=True, logy=True)
    b = bars(['x', 'speed', 'angle[2]'], {'240': [0.031, 0.02, 0.011], '480': [0.016, 0.01, 0.005]}, size=(880, 150), title='difference from the finest run',
             unit='share of the range', limit=(0.02, 'tolerance'))
    img[390:390 + b.shape[0], 10:890] = b
    write_png(path, img)
    return img.shape


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog='telemetry.py', description='The telemetry film of a shot, and a sheet to look at the drawing.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('film')
    a.add_argument('data')
    a.add_argument('--frames', required=True, help='A:B, the first and the last frame of the shot')
    a.add_argument('--out', required=True)
    a.add_argument('--beside')
    a.add_argument('--place', choices=('under', 'right'))
    a.add_argument('--channels')
    a.add_argument('--gauges')
    a.add_argument('--events')
    a.add_argument('--contract')
    a.add_argument('--size')
    a.add_argument('--window', type=float)
    a.add_argument('--fps', type=float, default=24.0)
    a.add_argument('--jobs', type=int)
    a.add_argument('--title')
    a.add_argument('--film-start', type=int)
    a.add_argument('--frames-before', type=int, default=0, help='frames of the shots before this one in the scene')
    a.add_argument('--ffmpeg')
    a.add_argument('--no-encode', action='store_true')
    b = sub.add_parser('sheet')
    b.add_argument('out')
    o = ap.parse_args(argv)
    if o.cmd == 'sheet':
        print('sheet', sheet(o.out))
        return 0

    def names(v):                                           # a list of names with commas; the commas inside [0,1,2] stay
        return [x.strip() for x in re.split(r',(?![^\[]*\])', v) if x.strip()] if v else None
    fa, fb = (int(x) for x in o.frames.split(':'))
    res = film(o.data, (fa, fb), o.out, channels=names(o.channels), gauges=names(o.gauges), events=names(o.events), contract=o.contract,
               size=[int(x) for x in o.size.lower().split('x')] if o.size else None, window=o.window, fps=o.fps, beside=o.beside, place=o.place,
               film_start=o.film_start, jobs=o.jobs, title=o.title, ffmpeg=o.ffmpeg, encode=not o.no_encode, frames_before=o.frames_before)
    print(json.dumps(res, indent=1))
    return 1 if res.get('error') else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
