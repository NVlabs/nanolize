# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pictures of a sound, for whoever has to judge it and cannot hear. numpy, zlib and the standard library only.

kit/soundcheck.py writes them next to its report (`--sheets DIR`):

  tracks_NN.png   one panel for the mix and one for each track, six to a sheet. A panel is a spectrogram: time
                  across (the whole scene), frequency upward on a logarithmic scale from 20 Hz to 20 kHz, level as
                  brightness (black: -90 dB or less, white: full scale; under 400 Hz the windows are four times
                  as long, so that low pitches are lines: a noise is 6 dB darker under that seam, a tone is not).
                  Above it two rows of ticks: the events of
                  the track's kinds at their times (white: the check found the track's start there, red: it found
                  none), and under them the starts of the track that lie where none of its events is (magenta).
                  Where the check found a track to come again after some seconds (a loop), orange marks at the
                  foot of its spectrogram stand that far apart.
                  Where SOUND.json gives a track a `line` ({"channel": name, "hz_per_unit": factor, "harmonics":
                  n}), the pitch that data channel predicts is drawn over the spectrogram in dotted cyan: channel
                  value x factor, and its harmonics. Under the spectrogram a strip with the track's level (white)
                  and the value of every data channel it names in `from` (cyan; for a table of impacts: how
                  many of them fall into each column), each scaled to the strip.
  mix.png         the whole mix against the frames: its loudness over time (400 ms, weighed as BS.1770 does) with
                  the loudness of the whole as a line and the events of every kind as rows of ticks; the level of
                  the left and of the right channel; where the sound sits between left and right, with a dot for
                  every event that names its side, and a red line from that dot to where its hit is heard
                  when the check heard it from the other side.
  ref.png         where the inputs hold a recorded sound (in/ref/*.wav): the mix and that recording as
                  spectrograms on the same scales (seconds per pixel, frequency, brightness).
  sheets.json     the pictures, what each shows, and for every drawn line the share of the track's energy on it.

The PNG writer and the letters are this file's own (a 5 x 7 face for capitals, digits and signs): the kit of this
branch has no other, and a session's sandbox has neither PIL nor matplotlib.
"""
import json
import struct
import textwrap
import zlib
from pathlib import Path

import numpy as np

RATE = 48000
W, LEFT, RIGHT = 1100, 176, 12                    # the plot, the room for words left of it, the margin right of it
ROWS, TICKS, STRIP, GAP = 120, 14, 34, 8          # a panel: spectrogram rows, the rows of ticks above, the strip under it
LO, HI, FLOOR = 20.0, 20000.0, -90.0
WIN, SPLIT = 2048, 400.0                          # samples of a window; under SPLIT Hz the windows are four times as long
PER_SHEET = 6
BACK, WHITE, GREY, DIM = (16, 16, 20), (240, 240, 240), (150, 150, 150), (60, 60, 66)
RED, MAGENTA, CYAN, PALE, YELLOW, BLUE, ORANGE, GREEN = (255, 60, 60), (255, 70, 255), (0, 255, 255), (150, 230, 255), (255, 220, 60), (90, 150, 255), (255, 150, 50), (90, 230, 120)
RAMP = np.array([[0, 0, 0], [22, 12, 78], [92, 22, 124], [182, 54, 92], [240, 122, 34], [250, 212, 70], [255, 255, 255]], float)
# columns of a 5 x 7 face for the characters 32 to 95 (space to underscore), the lowest bit the top row
FONT = bytes.fromhex(
    '000000000000005f00000007000700147f147f14242a7f2a12231308646236495522500005030000'
    '001c2241000041221c0014083e081408083e08080050300000080808080800606000002010080402'
    '3e5149453e00427f400042615149462141454b311814127f1027454545393c4a4949300171090503'
    '3649494936064949291e003636000000563600000814224100141414141400412214080201510906'
    '324979413e7e1111117e7f494949363e414141227f4141221c7f494949417f090909013e4149497a'
    '7f0808087f00417f41002040413f017f081422417f404040407f020c027f7f0408107f3e4141413e'
    '7f090909063e4151215e7f09192946464949493101017f01013f4040403f1f2040201f3f4038403f'
    '631408146307087008076151494543007f41410002040810200041417f0004020102044040404040')


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


def png(path, img):
    """Write an (h, w, 3) picture of bytes as a PNG file. The same picture always gives the same file."""
    img = np.ascontiguousarray(img, np.uint8)
    h, w = img.shape[:2]
    raw = np.zeros((h, 1 + 3 * w), np.uint8)        # every row starts with the byte "no filter"
    raw[:, 1:] = img.reshape(h, 3 * w)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw.tobytes(), 6)) + chunk(b'IEND', b''))


def text(img, x, y, s, color=WHITE):
    """Write capitals, digits and signs into the picture; returns where the next letter would start."""
    x, y = max(int(x), 0), max(int(y), 0)
    for ch in str(s).upper():
        k = ord(ch) - 32 if 32 <= ord(ch) < 96 else 31
        for cx, col in enumerate(FONT[5 * k:5 * k + 5]):
            for ry in range(7):
                if col >> ry & 1:
                    img[y + ry:y + ry + 1, x + cx:x + cx + 1] = color
        x += 6
    return x


def paint(db):
    """Levels in dB as colours: the brighter, the louder."""
    v = np.clip((db - FLOOR) / -FLOOR, 0, 1) * (len(RAMP) - 1)
    i = np.minimum(v.astype(int), len(RAMP) - 2)
    f = (v - i)[..., None]
    return (RAMP[i] * (1 - f) + RAMP[i + 1] * f).astype(np.uint8)


def row_of(hz, rows=ROWS):
    """The row of a frequency in a spectrogram of `rows` rows (0 is the top, the highest)."""
    r = np.floor(np.log(np.asarray(hz, float) / LO) / np.log(HI / LO) * rows)
    return (rows - 1 - np.clip(r, 0, rows - 1)).astype(int)


def bins(mono, cols, win, rate=RATE, top=None):
    """What windows of `win` samples around the time of each column hold, (cols, bins): 1.0 is a tone of full scale.
    Where the sound is long, each column takes the loudest of the windows that fall into it, so that nothing short
    is stepped over. top: keep the bins up to this frequency only."""
    n = max(len(mono), 1)
    hop = n / cols
    sub = max(1, int(np.ceil(hop / (win / 2))))
    w = np.hanning(win)
    keep = win // 2 + 1 if top is None else min(int(top * win / rate) + 2, win // 2 + 1)
    pad = np.concatenate([np.zeros(win // 2), np.asarray(mono, float), np.zeros(win + int(hop) + 2)])
    S = np.zeros((cols, keep))
    for k in range(sub):
        at = ((np.arange(cols) + k / sub) * hop).astype(int)
        for a in range(0, cols, 64):                # some columns at a time: the long windows of all of them are a lot of memory
            S[a:a + 64] = np.maximum(S[a:a + 64], np.abs(np.fft.rfft(pad[at[a:a + 64, None] + np.arange(win)] * w, axis=1))[:, :keep])
    return S * (2.0 / w.sum())


def fine(hz):
    """How far apart two tones have to be for the picture to tell them apart at this frequency, in Hz."""
    return RATE / (4.0 * WIN) if hz < SPLIT else RATE / float(WIN)


def spectrum(mono, cols, rows=ROWS, rate=RATE):
    """Levels in dB, (rows, cols): 0 is a tone of full scale; the top row is the highest frequency, column c is the
    time c / cols of the sound. Windows of 43 ms; under 400 Hz, where a row is narrower than such a window can tell
    apart, windows four times as long (171 ms): a motor's low pitch is a line there and not a smear. A noise is
    6 dB darker under that seam than over it; a tone is as bright."""
    S, L = bins(mono, cols, WIN, rate), bins(mono, cols, 4 * WIN, rate, top=SPLIT * 1.2)
    edges = LO * (HI / LO) ** (np.arange(rows + 1) / rows)
    out = np.empty((rows, cols))
    for r in range(rows):
        src, win = (L, 4 * WIN) if edges[r + 1] <= SPLIT else (S, WIN)
        a, b = int(np.ceil(edges[r] * win / rate)), int(np.ceil(edges[r + 1] * win / rate))
        if b > a:
            out[r] = src[:, a:b].max(axis=1)
        else:                                       # a row between two bins of the transform: read between them
            k = np.sqrt(edges[r] * edges[r + 1]) * win / rate
            i = min(int(k), src.shape[1] - 2)
            out[r] = src[:, i] * (1 - (k - i)) + src[:, i + 1] * (k - i)
    return 20 * np.log10(np.maximum(out[::-1], 1e-6))


def level_of(x, cols, least=2400):
    """The level around each column in dB (mean square of the samples, the channels added): over the column, and
    over 50 ms at least, so that a low tone is drawn as a level and not as its own wave."""
    p = (x * x).sum(axis=1) if x.ndim == 2 else x * x
    c = np.concatenate([[0.0], np.cumsum(p)])
    e = np.linspace(0, len(p), cols + 1)
    mid, half = (e[1:] + e[:-1]) / 2, np.maximum(e[1:] - e[:-1], least) / 2
    lo, hi = np.clip(mid - half, 0, len(p)).astype(int), np.clip(mid + half, 0, len(p)).astype(int)
    return 10 * np.log10(np.maximum((c[hi] - c[lo]) / np.maximum(hi - lo, 1), 1e-12))


def channel_at(dat, name, t):
    """A data channel at the seconds t (a channel of several numbers: its length); nan where it has no value."""
    name = str(name)
    tab = ((dat or {}).get('tables') or {}).get(name)
    if tab is not None:                             # a table of impacts: how many of them fall into each column
        step = t[1] - t[0] if len(t) > 1 else 1.0
        return np.histogram(tab[np.isfinite(tab)], bins=np.r_[t, t[-1] + step])[0].astype(float)
    chans = (dat or {}).get('channels') or {}
    c = chans.get(name)                             # the name as it is said first, as the check reads it
    if c is None and name.startswith('c_'):
        c = chans.get(name[2:])
    if c is None or len(c) < 2:
        return None
    flat = np.asarray(c, float).reshape(len(c), -1)
    v = np.abs(flat[:, 0]) if flat.shape[1] == 1 else np.sqrt((flat ** 2).sum(axis=1))
    return np.interp(t, dat['t0'] + np.arange(len(v)) / dat['rate'], v, left=np.nan, right=np.nan)


def curve(img, x0, y0, h, v, color):
    """Draw one value per column (0 the bottom, 1 the top of a band h high; nan: nothing), joined up."""
    v = np.asarray(v, float)
    ok = np.isfinite(v)
    yy = np.where(ok, np.rint((1 - np.clip(np.where(ok, v, 0), 0, 1)) * (h - 1)), -1).astype(int)
    for i in np.flatnonzero(ok):
        a = yy[i - 1] if i and yy[i - 1] >= 0 else yy[i]
        img[y0 + min(a, yy[i]):y0 + max(a, yy[i]) + 1, x0 + i] = color


def col_of(t, seconds):
    return int(min(max(round(float(t) / seconds * W), 0), W - 1))


def draw_line(img, db, line, dat, tcol, lev):
    """The pitch a data channel predicts, over a spectrogram: value x hz_per_unit (+ offset_hz) and its harmonics.
    Returns what was drawn and the share of the track's energy on those lines, where it sounds."""
    v = channel_at(dat, line.get('channel'), tcol)
    info = dict(channel=str(line.get('channel')), hz_per_unit=line.get('hz_per_unit'), found=False)
    if v is None or not number(line.get('hz_per_unit')):
        return info
    n = int(min(max(line['harmonics'] if number(line.get('harmonics')) else 3, 1), 8))
    f = (float(line['offset_hz']) if number(line.get('offset_hz')) else 0.0) + float(line['hz_per_unit']) * v
    power = 10 ** (db / 10)
    on = np.zeros(W)
    near = np.zeros(db.shape, bool)
    for h in range(1, n + 1):
        ok = np.isfinite(f) & (f * h > LO) & (f * h < HI)
        cols = np.flatnonzero(ok)
        rows = row_of(f[ok] * h)
        for c, r, hz in zip(cols, rows, f[ok] * h):   # on the line: within a row of it, or as near as the picture can tell
            near[max(min(r - 1, int(row_of(hz + fine(hz)))), 0):max(r + 1, int(row_of(max(hz - fine(hz), LO)))) + 1, c] = True
            if c % 6 < 2:                           # dotted, so that what the track does under the line stays visible
                img[TICKS + r, LEFT + c] = CYAN if h == 1 else PALE
    on = (power * near).sum(axis=0)
    sounds = (lev > -60) & np.isfinite(f)
    total = power.sum(axis=0)
    share = float(on[sounds].sum() / total[sounds].sum()) if sounds.any() and total[sounds].sum() > 0 else None
    lo, hi = (float(np.nanmin(f)), float(np.nanmax(f))) if np.isfinite(f).any() else (None, None)
    return dict(info, found=True, harmonics=n, hz=[lo, hi], on_line=None if share is None else round(share, 3))


def panel(name, words, x, seconds, ticks=(), extra=(), line=None, chans=(), dat=None, loop=None):
    """One panel and what was measured while it was drawn. x: the samples in -1..1, (n,) or (n, 2). ticks: (second,
    True | False | None) for found, not found, not looked for. extra: seconds of starts without an event. loop: the
    seconds after which the check found the sound to come again."""
    mono = x.mean(axis=1) if x.ndim == 2 else x
    img = np.zeros((TICKS + ROWS + STRIP, LEFT + W + RIGHT, 3), np.uint8)
    img[:] = BACK
    db = spectrum(mono, W)
    img[TICKS:TICKS + ROWS, LEFT:LEFT + W] = paint(db)
    for t, ok in ticks:
        c = LEFT + col_of(t, seconds)
        img[0:7, c:c + 2] = RED if ok is False else WHITE
    for t in extra:
        c = LEFT + col_of(t, seconds)
        img[8:13, c:c + 2] = MAGENTA
    if number(loop) and loop > 0:                   # marks at the foot, one loop apart: the texture between two of them is the same
        for k in range(1, min(int(seconds / loop + 1e-6), 400) + 1):
            c = LEFT + col_of(k * loop, seconds)
            img[TICKS + ROWS - 5:TICKS + ROWS, c:c + 2] = ORANGE
        words = list(words) + ['ORANGE: A LOOP OF %.3G S' % loop]
    for hz, lab in ((100, '100'), (1000, '1K'), (10000, '10K')):
        r = TICKS + int(row_of(hz))
        img[r, LEFT - 5:LEFT] = GREY
        text(img, LEFT - 8 - 6 * len(lab), r - 3, lab, GREY)
    text(img, 4, 2, name[:24], WHITE)
    for i, wd in enumerate(words[:9]):
        text(img, 4, 16 + 10 * i, str(wd)[:24], GREY)
    lev = level_of(x, W)
    y0 = TICKS + ROWS + 2
    img[y0 - 1, LEFT:LEFT + W] = DIM
    tcol = np.arange(W) * seconds / W
    for ch in chans:
        v = channel_at(dat, ch, tcol)
        if v is not None and np.isfinite(v).any():
            a, b = np.nanmin(v), np.nanmax(v)
            curve(img, LEFT, y0, STRIP - 4, (v - a) / (b - a) if b > a else np.where(np.isfinite(v), .5, np.nan), CYAN)
    curve(img, LEFT, y0, STRIP - 4, (lev + 70) / 70, WHITE)
    info = draw_line(img, db, line, dat, tcol, lev) if isinstance(line, dict) else None
    return img, info


def axis(img, y, seconds, shots=(), frames=None):
    """The line of time under a sheet: seconds, and where each shot starts (yellow, with its name)."""
    step = next((s for s in (.1, .2, .5, 1, 2, 5, 10, 20, 30, 60, 120, 300, 600) if seconds / s <= 14), 1800)
    img[y, LEFT:LEFT + W] = GREY
    for k in range(int(seconds / step + 1e-9) + 1):
        c = LEFT + col_of(k * step, seconds)
        img[y:y + 5, c] = GREY
        text(img, c - 2, y + 7, '%gS' % (k * step) + (' F%d' % (round(k * step * 24) + 1) if frames else ''), GREY)
    for s in shots or ():
        if number(s.get('start_s')):
            c = LEFT + col_of(s['start_s'], seconds)
            img[y - 3:y + 6, c] = YELLOW
            text(img, c + 3, y + 17, str(s.get('id', ''))[:8], YELLOW)


def stack(title, panels, seconds, shots=(), frames=None):
    head, foot = 20, 30
    img = np.zeros((head + sum(p.shape[0] + GAP for p in panels) + foot, LEFT + W + RIGHT, 3), np.uint8)
    img[:] = BACK
    text(img, 4, 6, title, WHITE)
    y = head
    for p in panels:
        img[y:y + p.shape[0]] = p
        y += p.shape[0] + GAP
    axis(img, y, seconds, shots, frames)
    return img


def grid(img, y0, h, lo, hi, marks, unit=''):
    """A band for curves between lo and hi, with lines and numbers at `marks`."""
    img[y0:y0 + h, LEFT:LEFT + W] = (0, 0, 0)
    for m in marks:
        r = y0 + int(round((1 - (m - lo) / (hi - lo)) * (h - 1)))
        img[r, LEFT:LEFT + W] = DIM
        lab = '%g%s' % (m, unit)
        text(img, LEFT - 4 - 6 * len(lab), r - 3, lab, GREY)


def wrong_sides(rep):
    """The hits the check heard from the other side than their event names: [{track, kind, t, side, heard_side}]."""
    out = []
    for name, tab in sorted(((rep.get('events') or {}).get('tracks') or {}).items()):
        for kind, k in sorted((tab.get('kinds') or {}).items()):
            for r in k.get('rows') or []:
                s, h = r.get('side'), r.get('heard_side')
                if number(s) and number(h) and number(r.get('t')) and abs(s) > 0.1 and s * h <= 0:
                    out.append(dict(track=name, kind=kind, t=r['t'], side=s, heard_side=h))
    return out


def mix_sheet(x, seconds, evs, pic, loud, whole, targets=None, wrong=()):
    """The whole mix against the frames. loud: its loudness every 100 ms (LUFS of 400 ms; -inf silent). wrong: the
    hits heard from the other side than their event names (wrong_sides)."""
    kinds = sorted({str(e['kind']) for e in evs})[:10]
    ha, hb, hc = 200, 150, 110
    rows = 10 * len(kinds)
    img = np.zeros((20 + rows + ha + 26 + hb + 26 + hc + 34, LEFT + W + RIGHT, 3), np.uint8)
    img[:] = BACK
    text(img, 4, 6, 'THE WHOLE MIX AGAINST THE FRAMES. TICKS: THE EVENTS OF EACH KIND AT THEIR TIMES', WHITE)
    y = 20
    for i, k in enumerate(kinds):                   # a row of ticks for every kind of event
        text(img, 4, y + 1, k[:26], YELLOW)
        for e in evs:
            if str(e['kind']) == k:
                c = LEFT + col_of(e['t'], seconds)
                img[y:y + 8, c:c + 2] = YELLOW
        y += 10
    grid(img, y, ha, -70, 0, (-60, -50, -40, -30, -20, -10), '')
    text(img, 4, y + 4, 'LOUDNESS, LUFS', WHITE)
    text(img, 4, y + 16, 'WHITE: EVERY 0.1 S', GREY)
    v = np.asarray(loud, float)
    if len(v):
        at = np.minimum(((np.arange(W) + .5) * seconds / W / 0.1 - 2).round().astype(int), len(v) - 1)     # a block of 400 ms is centred 0.2 s after its start
        vv = np.where(at >= 0, v[np.maximum(at, 0)], np.nan)
        curve(img, LEFT, y, ha, np.where(np.isfinite(vv), (vv + 70) / 70, np.nan), WHITE)
    if number(whole):
        r = y + int(round((1 - (whole + 70) / 70) * (ha - 1)))
        img[r, LEFT:LEFT + W:2] = GREEN
        text(img, 4, y + 28, 'GREEN: THE WHOLE %.1f' % whole, GREEN)
    if isinstance(targets, dict) and number(targets.get('lufs')):
        r = y + int(round((1 - (targets['lufs'] + 70) / 70) * (ha - 1)))
        img[r, LEFT:LEFT + W:4] = ORANGE
        text(img, 4, y + 40, 'ORANGE: TARGET %g' % targets['lufs'], ORANGE)
    y += ha + 26
    grid(img, y, hb, -70, 0, (-60, -40, -20), '')
    text(img, 4, y + 4, 'LEVEL, DB', WHITE)
    text(img, 4, y + 16, 'BLUE: LEFT', BLUE)
    text(img, 4, y + 28, 'ORANGE: RIGHT', ORANGE)
    l, r_ = level_of(x[:, 0], W), level_of(x[:, 1], W)
    curve(img, LEFT, y, hb, (l + 70) / 70, BLUE)
    curve(img, LEFT, y, hb, (r_ + 70) / 70, ORANGE)
    y += hb + 26
    grid(img, y, hc, -1, 1, (-1, 0, 1), '')
    text(img, 4, y + 4, 'WHERE IT SITS', WHITE)
    text(img, 4, y + 16, '+1 RIGHT, -1 LEFT', GREY)
    text(img, 4, y + 28, 'DOTS: THE SIDE AN', YELLOW)
    text(img, 4, y + 38, 'EVENT NAMES', YELLOW)
    pl, pr = 10 ** (l / 10), 10 ** (r_ / 10)
    side = np.where(pl + pr > 1e-7, (pr - pl) / np.maximum(pl + pr, 1e-12), np.nan)
    curve(img, LEFT, y, hc, (side + 1) / 2, WHITE)
    at = lambda v: y + int(round((1 - (min(max(float(v), -1.0), 1.0) + 1) / 2) * (hc - 1)))
    for h in wrong:                                 # a line a judge cannot miss: from the side the event names to the side the hit is heard from
        c, a, b = LEFT + col_of(h['t'], seconds), at(h['side']), at(h['heard_side'])
        img[min(a, b):max(a, b) + 1, max(c - 1, LEFT):c + 2] = RED
        img[max(b - 3, y):min(b + 4, y + hc), max(c - 3, LEFT):c + 4] = RED
    if wrong:
        text(img, 4, y + 52, 'RED: A HIT HEARD ON', RED)
        text(img, 4, y + 62, 'THE OTHER SIDE', RED)
    for e in evs:
        s = e.get('side')
        s = {'left': -1.0, 'centre': 0.0, 'center': 0.0, 'right': 1.0}.get(s, s) if isinstance(s, str) else s
        if number(s):
            c, r = LEFT + col_of(e['t'], seconds), y + int(round((1 - (float(s) + 1) / 2) * (hc - 1)))
            img[max(r - 2, y):r + 3, max(c - 2, LEFT):c + 3] = YELLOW
    axis(img, y + hc + 6, seconds, (pic or {}).get('shots'), frames=True)
    return img


def ref_sheet(mix, seconds, refs):
    """The mix and each recording as spectrograms on the same scales. refs: [(name, samples (n,) or (n, 2), rate)]."""
    panels = []
    img, _ = panel('THE MIX', ['OF THIS SCENE'], mix, seconds)
    panels.append(img)
    for name, x, rate in refs[:3]:
        mono = x.mean(axis=1) if x.ndim == 2 else x
        if rate != RATE:                            # read at the mix's rate: the nearest sample
            mono = mono[np.minimum((np.arange(int(len(mono) * RATE / rate)) * rate / RATE).astype(int), len(mono) - 1)]
        mono = mono[:int(seconds * RATE)]
        shown = len(mono) / RATE
        img, _ = panel(name, ['A RECORDING', '%.1f S SHOWN' % shown, 'SAME SCALES'], np.concatenate([mono, np.zeros(max(int(seconds * RATE) - len(mono), 0))]), seconds)
        panels.append(img)
    return stack('THE MIX AND RECORDED SOUND OF THE REAL THING, ON THE SAME SCALES', panels, seconds)


def render(dst, mix, tracks, rep, evs=(), dat=None, pic=None, loud=None, refs=()):
    """Write the sheets into `dst` and return what sheets.json says. mix: the mix in -1..1, (n, 2). tracks: a list
    of (row, load): the track's row of SOUND.json and a function that gives its samples in -1..1 as they sit in
    the mix (gain applied), or None. rep: the report of the check. loud: the mix's loudness every 100 ms."""
    dst = Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    evs = [e for e in evs if number(e.get('t'))]
    seconds = len(mix) / RATE
    shots = (pic or {}).get('shots')
    tables = ((rep.get('events') or {}).get('tracks') or {})
    m = rep.get('mix') or {}
    panels = [panel('THE MIX', ['%s LUFS' % m.get('lufs'), 'RANGE %s LU' % m.get('lra'), 'PEAK %s DB' % m.get('true_peak_db'),
                                '%d TRACKS' % len(tracks), 'TICKS: ALL EVENTS'], mix, seconds, ticks=[(e['t'], None) for e in evs],
                   loop=(m.get('repeat') or {}).get('lag_s') if (m.get('repeat') or {}).get('loop') else None)[0]]
    names, lines = ['the mix'], {}
    loops = {t.get('name'): (t.get('repeat') or {}).get('lag_s') for t in rep.get('tracks') or [] if (t.get('repeat') or {}).get('loop')}
    for row, load in tracks:
        x = load()
        if x is None:
            continue
        tab = tables.get(row['name']) or {}
        ticks = [(r['t'], r.get('onset') is not None) for k in (tab.get('kinds') or {}).values() for r in k.get('rows', [])]
        chans = [c for c in row.get('from') or [] if channel_at(dat, c, np.zeros(1)) is not None] if row.get('kind') != 'events' else []
        words = [row.get('kind', ''), 'GAIN %g' % row.get('gain', 1), 'FROM ' + ','.join(map(str, row.get('from') or ['-']))]
        if row.get('when'):
            words.append('WHEN ' + json.dumps(row['when'], sort_keys=True).replace('"', ''))
        if isinstance(row.get('line'), dict):
            words.append('CYAN: %s X %g HZ' % (row['line'].get('channel'), row['line'].get('hz_per_unit') or 0))
        img, info = panel(row['name'], words + textwrap.wrap(str(row.get('what', '')), 24)[:3], x, seconds, ticks=ticks,
                          extra=tab.get('first_outside') or [], line=row.get('line'), chans=chans, dat=dat, loop=loops.get(row['name']))
        panels.append(img)
        names.append(row['name'])
        if info:
            lines[row['name']] = info
    sheets = []
    for i in range(0, len(panels), PER_SHEET):
        name = 'tracks_%02d.png' % (i // PER_SHEET + 1)
        png(dst / name, stack('SPECTROGRAMS: TIME ACROSS, 20 HZ TO 20 KHZ UPWARD, BRIGHTER IS LOUDER. TICKS: EVENTS (WHITE HEARD, RED NOT), MAGENTA: STARTS WITHOUT AN EVENT, ORANGE AT THE FOOT: A LOOP',
                              panels[i:i + PER_SHEET], seconds, shots))
        sheets.append(dict(file=name, what='spectrograms with events, predicted pitch and level', panels=names[i:i + PER_SHEET]))
    wrong = wrong_sides(rep)
    png(dst / 'mix.png', mix_sheet(mix, seconds, evs, pic, loud if loud is not None else [], m.get('lufs'), (pic or {}).get('targets'), wrong))
    sheets.append(dict(file='mix.png', what='the whole mix against the frames: loudness with the events, left against right'))
    if refs:
        png(dst / 'ref.png', ref_sheet(mix, seconds, list(refs)))
        sheets.append(dict(file='ref.png', what='the mix and recorded sound on the same scales', recordings=[r[0] for r in refs[:3]]))
    out = dict(sheets=sheets, lines=lines, scales=dict(seconds=seconds, pixels=W, hz=[LO, HI], rows=ROWS, floor_db=FLOOR, window_ms=round(1000.0 * WIN / RATE, 1), window_ms_under=[SPLIT, round(4000.0 * WIN / RATE, 1)]))
    if wrong:
        out['wrong_side'] = wrong[:100]             # what the red lines of mix.png stand for
    (dst / 'sheets.json').write_text(json.dumps(out, indent=1, allow_nan=False) + '\n')
    return out
