# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A small raster in plain Python: filled boxes, lines, a 5x7 letter set and a PNG writer.

Nothing but the standard library, so that the animatic builds anywhere (a scheduler node, a sandbox, a laptop)
and the same contract always gives the same bytes.
"""
import struct
import zlib

# 5x7 letters for ASCII 32..126: five column bytes each, bit 0 is the top row
_F = ('0000000000 00005F0000 0007000700 147F147F14 242A7F2A12 2313086462 3649552250 0005030000 001C224100 0041221C00'
      ' 14083E0814 08083E0808 0050300000 0808080808 0060600000 2010080402 3E5149453E 00427F4000 4261514946 2141454B31'
      ' 1814127F10 2745454539 3C4A494930 0171090503 3649494936 064949291E 0036360000 0056360000 0814224100 1414141414'
      ' 0041221408 0201510906 324979413E 7E1111117E 7F49494936 3E41414122 7F4141221C 7F49494941 7F09090901 3E4149497A'
      ' 7F0808087F 00417F4100 2040413F01 7F08142241 7F40404040 7F020C027F 7F0408107F 3E4141413E 7F09090906 3E4151215E'
      ' 7F09192946 4649494931 01017F0101 3F4040403F 1F2040201F 3F4038403F 6314081463 0708700807 6151494543 007F414100'
      ' 0204081020 0041417F00 0402010204 4040404040 0001020400 2054545478 7F48444438 3844444420 384444487F 3854545418'
      ' 087E090102 0C5252523E 7F08040478 00447D4000 2040443D00 7F10284400 00417F4000 7C04180478 7C08040478 3844444438'
      ' 7C14141408 081414187C 7C08040408 4854545420 043F444020 3C4040207C 1C2040201C 3C4030403C 4428102844 0C5050503C'
      ' 4464544C44 0008364100 00007F0000 0041360800 1008081008')
FONT = [bytes.fromhex(g) for g in _F.split()]
assert len(FONT) == 95


def plain(s):
    """Text the letter set can draw: other characters become '?' (the full text goes to readers in words)."""
    return ''.join(ch if 32 <= ord(ch) < 127 else '?' for ch in str(s))


def text_w(s, scale=1):
    return 6 * scale * len(plain(s))


class Canvas:
    def __init__(self, w, h, bg=(24, 26, 30)):
        self.w, self.h = int(w), int(h)
        self.b = bytearray(bytes(bg) * (self.w * self.h))

    def rect(self, x0, y0, x1, y1, c):
        """A filled box; the right and bottom edges are not included."""
        x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(self.w, int(x1)), min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row, w3 = bytes(c) * (x1 - x0), self.w * 3
        for y in range(y0, y1):
            o = y * w3 + x0 * 3
            self.b[o:o + len(row)] = row

    def frame(self, x0, y0, x1, y1, c, t=1):
        self.rect(x0, y0, x1, y0 + t, c)
        self.rect(x0, y1 - t, x1, y1, c)
        self.rect(x0, y0, x0 + t, y1, c)
        self.rect(x1 - t, y0, x1, y1, c)

    def line(self, x0, y0, x1, y1, c, t=1, dash=0):
        """A line between two points that may lie far outside the picture (cut to it first)."""
        seg = _clip(float(x0), float(y0), float(x1), float(y1), -t, -t, self.w + t, self.h + t)
        if not seg:
            return
        x0, y0, x1, y1 = (int(round(v)) for v in seg)
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err, i, b, w, h, c3 = dx + dy, 0, self.b, self.w, self.h, bytes(c)
        while True:
            if not dash or (i // dash) % 2 == 0:
                if t == 1:
                    if 0 <= x0 < w and 0 <= y0 < h:
                        o = (y0 * w + x0) * 3
                        b[o:o + 3] = c3
                else:
                    self.rect(x0, y0, x0 + t, y0 + t, c)
            if x0 == x1 and y0 == y1:
                break
            e2, i = 2 * err, i + 1
            if e2 >= dy:
                err, x0 = err + dy, x0 + sx
            if e2 <= dx:
                err, y0 = err + dx, y0 + sy

    def text(self, x, y, s, c, scale=1, bg=None):
        s = plain(s)
        x, y = int(x), int(y)
        if bg is not None:
            self.rect(x - scale, y - scale, x + 6 * scale * len(s), y + 8 * scale, bg)
        for i, ch in enumerate(s):
            g, gx = FONT[ord(ch) - 32], x + 6 * scale * i
            if gx >= self.w:
                break
            for col in range(5):
                bits = g[col]
                for row in range(7):
                    if bits >> row & 1:
                        self.rect(gx + col * scale, y + row * scale, gx + (col + 1) * scale, y + (row + 1) * scale, c)
        return x + 6 * scale * len(s)

    def paste(self, other, x, y):
        x, y = int(x), int(y)
        x0, x1 = max(0, x), min(self.w, x + other.w)
        if x1 <= x0:
            return
        for r in range(max(0, -y), min(other.h, self.h - y)):
            o, s = ((y + r) * self.w + x0) * 3, (r * other.w + x0 - x) * 3
            self.b[o:o + (x1 - x0) * 3] = other.b[s:s + (x1 - x0) * 3]

    def copy(self):
        c = Canvas.__new__(Canvas)
        c.w, c.h, c.b = self.w, self.h, bytearray(self.b)
        return c

    def png(self):
        stride = self.w * 3
        raw = bytearray()
        for y in range(self.h):
            raw += b'\x00'
            raw += self.b[y * stride:(y + 1) * stride]

        def chunk(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', self.w, self.h, 8, 2, 0, 0, 0)) +
                chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b''))

    def save(self, path):
        with open(path, 'wb') as f:
            f.write(self.png())


def _clip(x0, y0, x1, y1, xa, ya, xb, yb):
    """Liang-Barsky: the part of a segment inside a box, or None."""
    dx, dy, t0, t1 = x1 - x0, y1 - y0, 0.0, 1.0
    for p, q in ((-dx, x0 - xa), (dx, xb - x0), (-dy, y0 - ya), (dy, yb - y0)):
        if p == 0:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            if r > t1:
                return None
            t0 = max(t0, r)
        else:
            if r < t0:
                return None
            t1 = min(t1, r)
    return x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy
