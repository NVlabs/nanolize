# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fonts.py: read a font file (.ttf / .otf) well enough to answer two questions before anything is painted:
does it have every character the film puts on screen, and how wide will a line be. Standard library only.

    python3.11 fonts.py info FONT.otf
    python3.11 fonts.py check FONT.otf "text one" "text two"      # exit 1 and the missing characters, if any

Why: the compute nodes have no fonts for Chinese, Japanese or Korean and only a few Latin ones. A character that
the film's own font file lacks is painted as an empty box, on a node where nobody is looking. So every text is
checked against the file that will paint it, and pages load fonts from files only (@font-face), never by a
system name. Widths are sums of the advance widths (no kerning): within about 3 % of the painted width.
"""
import struct
import sys


class Font:
    def __init__(self, path):
        self.path = str(path)
        with open(path, 'rb') as f:
            self.data = f.read()
        tag = self.data[:4]
        if tag not in (b'\x00\x01\x00\x00', b'OTTO', b'true'):
            raise ValueError('%s is not a .ttf or .otf font file (collections and web fonts are not read)' % path)
        n = struct.unpack('>H', self.data[4:6])[0]
        self.tables = {}
        for i in range(n):
            t, _, off, length = struct.unpack('>4sIII', self.data[12 + 16 * i:28 + 16 * i])
            self.tables[t.decode('latin1')] = (off, length)
        for need in ('cmap', 'head', 'hhea', 'hmtx', 'maxp'):
            if need not in self.tables:
                raise ValueError('%s has no %s table' % (path, need))
        self.units = struct.unpack('>H', self._t('head')[18:20])[0]
        hhea = self._t('hhea')
        self.ascent, self.descent = struct.unpack('>hh', hhea[4:8])
        nh = struct.unpack('>H', hhea[34:36])[0]
        hm = self._t('hmtx')
        self.adv = [struct.unpack('>H', hm[4 * i:4 * i + 2])[0] for i in range(nh)]
        self.cap = int(0.7 * self.units)
        if 'OS/2' in self.tables:
            os2 = self._t('OS/2')
            if struct.unpack('>H', os2[:2])[0] >= 2 and len(os2) >= 90:
                c = struct.unpack('>h', os2[88:90])[0]
                if c > 0:
                    self.cap = c
        self.cmap = self._cmap()

    def _t(self, name):
        off, length = self.tables[name]
        return self.data[off:off + length]

    def _cmap(self):
        d = self._t('cmap')
        n = struct.unpack('>H', d[2:4])[0]
        subs = []
        for i in range(n):
            pid, eid, off = struct.unpack('>HHI', d[4 + 8 * i:12 + 8 * i])
            fmt = struct.unpack('>H', d[off:off + 2])[0]
            subs.append((fmt, pid, eid, off))
        out = {}
        for fmt, pid, eid, off in sorted(subs, key=lambda s: s[0]):        # format 4 first, 12 over it
            if pid == 3 and eid == 0:
                continue                                                    # a symbol font's private mapping
            if fmt == 4:
                segx2 = struct.unpack('>H', d[off + 6:off + 8])[0]
                seg = segx2 // 2
                p = off + 14
                end = struct.unpack('>%dH' % seg, d[p:p + segx2])
                start = struct.unpack('>%dH' % seg, d[p + segx2 + 2:p + 2 * segx2 + 2])
                delta = struct.unpack('>%dh' % seg, d[p + 2 * segx2 + 2:p + 3 * segx2 + 2])
                ro_at = p + 3 * segx2 + 2
                ro = struct.unpack('>%dH' % seg, d[ro_at:ro_at + segx2])
                for k in range(seg):
                    for c in range(start[k], end[k] + 1):
                        if c == 0xFFFF:
                            continue
                        if ro[k] == 0:
                            g = (c + delta[k]) & 0xFFFF
                        else:
                            at = ro_at + 2 * k + ro[k] + 2 * (c - start[k])
                            g = struct.unpack('>H', d[at:at + 2])[0]
                            if g:
                                g = (g + delta[k]) & 0xFFFF
                        if g:
                            out[c] = g
            elif fmt == 12:
                ng = struct.unpack('>I', d[off + 12:off + 16])[0]
                for k in range(ng):
                    a, b, g = struct.unpack('>III', d[off + 16 + 12 * k:off + 28 + 12 * k])
                    for c in range(a, b + 1):
                        out[c] = g + c - a
        return out

    def missing(self, text):
        """The characters of a text that this font cannot paint (spaces and line breaks are not characters)."""
        return sorted({ch for ch in str(text) if not ch.isspace() and ord(ch) not in self.cmap})

    def width(self, text, px):
        """Width of one line in pixels at a font size of px."""
        total = 0
        for ch in str(text):
            g = self.cmap.get(ord(ch), 0)
            total += self.adv[g] if g < len(self.adv) else self.adv[-1]
        return total * px / self.units

    def cap_px(self, px):
        """Height of a capital letter in pixels at a font size of px (what the eye reads as the size of type)."""
        return self.cap * px / self.units

    def line_px(self, px):
        return (self.ascent - self.descent) * px / self.units


def main(argv):
    if len(argv) >= 2 and argv[0] == 'info':
        f = Font(argv[1])
        print('%s: %d characters, %d units per em, capital height %.3f em' % (argv[1], len(f.cmap), f.units, f.cap / f.units))
        return 0
    if len(argv) >= 3 and argv[0] == 'check':
        f = Font(argv[1])
        bad = f.missing(' '.join(argv[2:]))
        if bad:
            print('MISSING in %s: %s' % (argv[1], ' '.join('%s (U+%04X)' % (c, ord(c)) for c in bad)))
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
