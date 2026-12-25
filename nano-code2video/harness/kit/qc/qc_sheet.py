# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The contact sheet of the quality check: one row per finding, so that whoever looks decides with their eyes.

A picture row shows the whole flagged frame with the place marked, then that place enlarged in the frame before,
the flagged frame and the frame after, then their difference four times stronger. A sound row shows the level
three seconds around the moment. Text is drawn with a built-in 5x7 letter set: no font file is needed."""
import numpy as np

CELL = (312, 176)            # one picture on the sheet
GAP, EDGE = 4, 8
WIDTH = 5 * CELL[0] + 4 * GAP + 2 * EDGE
BG, INK, DIM, RED, AMBER = (24, 24, 27), (232, 232, 232), (150, 150, 155), (255, 64, 64), (255, 190, 40)

# the classic 5x7 letters for the codes 32..95, five column bytes each (bit 0 is the top row)
_F = ('0000000000' '00005F0000' '0007000700' '147F147F14' '242A7F2A12' '2313086462' '3649552250' '0005030000'
      '001C224100' '0041221C00' '082A1C2A08' '08083E0808' '0050300000' '0808080808' '0060600000' '2010080402'
      '3E5149453E' '00427F4000' '4261514946' '2141454B31' '1814127F10' '2745454539' '3C4A494930' '0171090503'
      '3649494936' '064949291E' '0036360000' '0056360000' '0008142241' '1414141414' '4122140800' '0201510906'
      '324979413E' '7E1111117E' '7F49494936' '3E41414122' '7F4141221C' '7F49494941' '7F09090101' '3E41415132'
      '7F0808087F' '00417F4100' '2040413F01' '7F08142241' '7F40404040' '7F0204027F' '7F0408107F' '3E4141413E'
      '7F09090906' '3E4151215E' '7F09192946' '4649494931' '01017F0101' '3F4040403F' '1F2040201F' '7F2018207F'
      '6314081463' '0304780403' '6151494543' '00007F4141' '0204081020' '41417F0000' '0402010204' '4040404040')
_G = {}
for _i in range(len(_F) // 10):
    _h = _F[10 * _i:10 * _i + 10]
    _cols = [int(_h[j:j + 2], 16) for j in range(0, 10, 2)]
    _G[chr(32 + _i)] = np.array([[(c >> r) & 1 for c in _cols] for r in range(7)], bool)


def text(img, x, y, s, scale=2, color=INK):
    """Write S on IMG with its top left corner at (X, Y); letters are 6*SCALE wide and 7*SCALE high."""
    s = str(s).upper()
    for ch in s:
        g = _G.get(ch, _G['?'])
        if scale > 1:
            g = np.repeat(np.repeat(g, scale, 0), scale, 1)
        h, w = g.shape
        if x + w > img.shape[1] or y + h > img.shape[0] or x < 0 or y < 0:
            break
        img[y:y + h, x:x + w][g] = color
        x += 6 * scale
    return x


def frame(img, l, t, r, b, color, width=2):
    """Draw the outline of a rectangle (pixel coordinates, clipped)."""
    h, w = img.shape[:2]
    l, t, r, b = max(0, l), max(0, t), min(w, r), min(h, b)
    if r - l < 2 or b - t < 2:
        return
    img[t:t + width, l:r] = color
    img[b - width:b, l:r] = color
    img[t:b, l:l + width] = color
    img[t:b, r - width:r] = color


def crop_of(where, size, least=0.22):
    """The part of a picture of SIZE (w, h) to enlarge for a finding at WHERE (fractions l, t, r, b): the place
    with some room around it, of the picture's own shape, at least LEAST of its width. Returns x, y, w, h (even)."""
    W, H = size
    l, t, r, b = where
    cx, cy = (l + r) / 2.0, (t + b) / 2.0
    f = min(1.0, max(least, (r - l) * 1.25, (b - t) * 1.25))
    w, h = int(W * f) // 2 * 2, int(H * f) // 2 * 2
    x = int(min(max(cx * W - w / 2.0, 0), W - w)) // 2 * 2
    y = int(min(max(cy * H - h / 2.0, 0), H - h)) // 2 * 2
    return x, y, max(2, w), max(2, h)


def blank():
    c = np.empty((CELL[1], CELL[0], 3), np.uint8)
    c[:] = (40, 40, 44)
    return c


def tag(cell, s, color=INK):
    """A small label in the top left corner of a cell."""
    w = 6 * len(str(s)) + 4
    cell[0:11, 0:min(w, cell.shape[1])] = (0, 0, 0)
    text(cell, 2, 2, s, 1, color)
    return cell


def picture_row(label, whole, where, crops, names, flagged):
    """A row: WHOLE (a cell-size picture of the entire frame, the place WHERE marked), then CROPS (cell-size
    pictures of the place in the frames NAMES; None where a frame is missing), then the difference between the
    FLAGGED crop and the mean of the others, four times stronger."""
    cells = []
    w = whole.copy() if whole is not None else blank()
    if where:
        frame(w, int(where[0] * CELL[0]) - 2, int(where[1] * CELL[1]) - 2, int(where[2] * CELL[0]) + 2, int(where[3] * CELL[1]) + 2, RED)
    cells.append(tag(w, 'WHOLE ' + str(names[flagged]) if names else 'WHOLE'))
    have = [c for i, c in enumerate(crops) if c is not None and i != flagged]
    for i, c in enumerate(crops[:3]):
        c = c.copy() if c is not None else blank()
        if i == flagged:
            frame(c, 0, 0, CELL[0], CELL[1], AMBER)
        cells.append(tag(c, names[i], AMBER if i == flagged else INK))
    while len(cells) < 4:
        cells.append(blank())
    if crops and flagged < len(crops) and crops[flagged] is not None and have:
        ref = np.mean([c.astype(np.float32) for c in have], 0)
        d = np.clip(np.abs(crops[flagged].astype(np.float32) - ref) * 4.0, 0, 255).astype(np.uint8)
        cells.append(tag(d, 'DIFFERENCE X4'))
    else:
        cells.append(blank())
    return dict(label=label, cells=cells[:5])


def sound_row(label, bars, mark, cuts):
    """A row with a level curve: BARS is the 0..1 picture from qc_sound.curve, MARK the column range of the moment,
    CUTS the columns at which a shot begins."""
    h, w = bars.shape
    img = np.empty((h, w, 3), np.uint8)
    img[:] = (36, 36, 40)
    img[bars > 0] = (110, 170, 120)
    for c in cuts:
        if 0 <= c < w:
            img[:, c] = DIM
    a, b = max(0, mark[0] - 1), min(w, mark[1] + 2)
    img[:3, a:b] = RED
    img[-3:, a:b] = RED
    for y, s in ((2, '0 DB'), (h - 10, '-80')):
        text(img, 2, y + (5 if y == 2 else 0), s, 1, DIM)
    return dict(label=label, strip=img)


def pages(title, lines, rows, max_height=1700):
    """Lay out the header lines and the rows on as many pages as needed; returns a list of RGB arrays."""
    out, cur, y = [], None, 0

    def new():
        nonlocal cur, y
        cur = np.empty((max_height, WIDTH, 3), np.uint8)
        cur[:] = BG
        text(cur, EDGE, 8, title + ('' if not out else '   PAGE %d' % (len(out) + 1)), 2, INK)
        y = 30

    def close():
        nonlocal cur
        if cur is not None:
            out.append(cur[:max(y + 6, 40)])
            cur = None

    new()
    for ln in lines:
        if y + 12 > max_height:
            close()
            new()
        text(cur, EDGE, y, ln[:int((WIDTH - 2 * EDGE) / 6)], 1, DIM)
        y += 11
    y += 6
    for r in rows:
        need = 18 + (CELL[1] if 'cells' in r else r['strip'].shape[0]) + 8
        if y + need > max_height:
            close()
            new()
        text(cur, EDGE, y, r['label'][:int((WIDTH - 2 * EDGE) / 12)], 2, INK)
        y += 18
        if 'cells' in r:
            for i, c in enumerate(r['cells']):
                x = EDGE + i * (CELL[0] + GAP)
                cur[y:y + CELL[1], x:x + CELL[0]] = c[:CELL[1], :CELL[0]]
            y += CELL[1] + 8
        else:
            s = r['strip'][:, :WIDTH - 2 * EDGE]
            cur[y:y + s.shape[0], EDGE:EDGE + s.shape[1]] = s
            y += s.shape[0] + 8
    close()
    return out
