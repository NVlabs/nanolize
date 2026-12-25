# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""onpic.py: graphics on the picture. Labels that follow a point of the scene and captions, laid over the
finished frames of a shot after the farm. The plain frames are never changed: the printed ones go to another
folder, so that the two versions can be compared and the plain one kept.

    python3.11 onpic.py track  SHOT.blend SPEC.json TRACK.json            # positions from the saved camera (Blender, CPU, no render)
    python3.11 onpic.py layout SPEC.json TRACK.json [--facts FACTS.md]    # where everything sits in every frame; all checks; LAYOUT.json
    python3.11 onpic.py paint  SPEC.json [--frames 1,60] [--jobs 6]       # transparent overlay pictures (browser, CPU)
    python3.11 onpic.py print  SPEC.json --plates DIR --base 1000 --out DIR [--soften 0.8]     # overlay onto the plates
    python3.11 onpic.py verify SPEC.json --plates DIR --base 1000 --out DIR                    # what was printed, and only there
    python3.11 onpic.py all    SPEC.json TRACK.json --plates DIR --base 1000 --out DIR [--facts FACTS.md] [--pairs DIR]
                                                                          # --pairs: small pictures of the same frames with and
                                                                          # without the graphics, for the blind comparison

SPEC.json (one per shot; paths are relative to it):
  {"shot": "S2", "size": [3840, 2160], "frames": 126, "says": "the one piece of information this shot carries",
   "fonts": [{"family": "Label", "file": "fonts/Name.otf", "licence": "fonts/OFL.txt"}],
   "style": {"ink": "#E9E9E1", "line_px": 4, "point_px": 18, "gap_px": 40},
   "timing": {"fade_in": 12, "fade_out": 8, "hold": 36},
   "anchors": {"mast": {"object": "MAST_B", "local": [0, 0, 12.5]}},
   "texts": [{"id": "mast", "text": "Relay mast, 48 m", "basis": "sourced", "names": ["Relay mast"], "quote": "..."}],
   "items": [{"id": "mast", "kind": "label", "anchor": "mast", "text": "mast", "font": "Label", "px": 76,
              "offset": [260, -180], "show": [20, 110]},
             {"id": "place", "kind": "caption", "text": "place", "font": "Label", "px": 76, "at": [0.07, 0.84], "show": [1, 80]}]}
  label    words that stand still beside a point, with a line to it; the end of the line follows the point.
           "offset": from the point to the near edge of the words, in pixels (x > 0: words to the right).
           "follow": true lets the words travel with the point instead.
  caption  words at a fixed place: "at" is the upper left corner as fractions of the frame ("align": "right" /
           "center" make it the upper right corner / the middle of the top edge).
  A text may have several lines ("\\n"). Sizes are pixels of the full frame; Plates are GFFF.png = base + frame.
layout stops (exit 1, one sentence each) what would not be read or would be wrong: a text that fails the fact
check, a character the font lacks, capitals under 36 px on a 2160-line frame, words outside the inner 90 % of
the frame, words over their own point or over other words, words that are shown for less than reading them
needs (fade-in + settled + fade-out; settled is two frames a character without the spaces and never under
"hold": 40 characters stay settled for 80 frames), also when a point is hidden for part of the cue. Files written next to SPEC.json: NAME.layout.json,
NAME.page/ (the page that paints), NAME.overlay/ (transparent pictures), and in --out the printed frames with a
receipt beside each.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE.parent / 'graphic'))
import capture  # noqa: E402
import facts as factlib  # noqa: E402
import fonts as fontlib  # noqa: E402
import gfxlib  # noqa: E402

TIMING = dict(fade_in=12, fade_out=8, hold=36)
READ = 2.0                 # frames a character (spaces not counted) that words stay settled: about 12 characters a second at 24 frames,
                           # for words on a picture that is looked at too (subtitles alone are set for up to 17 to 20)
STYLE = dict(ink='#E9E9E1', line_px=4, point_px=18, gap_px=40)        # sizes for a 2160-line frame, scaled with the frame
SAFE = 0.05
MIN_CAP_2160 = 36


def ease(t):
    t = min(1.0, max(0.0, t))
    return 4 * t * t * t if t < .5 else 1 - (-2 * t + 2) ** 3 / 2


def names(spec_path):
    p = Path(spec_path)
    stem = p.name[:-5] if p.name.endswith('.json') else p.name
    return dict(layout=p.with_name(stem + '.layout.json'), page=p.with_name(stem + '.page'), overlay=p.with_name(stem + '.overlay'))


def runs(flags):
    """Maximal runs of true values: [(first index, last index)]."""
    out, start = [], None
    for i, v in enumerate(flags):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(flags) - 1))
    return out


def layout(spec, track, root, facts=None):
    """(layout, problems). Everything the painter needs, per frame; problems are sentences."""
    W, H = spec['size']
    n = int(spec['frames'])
    k = H / 2160.0
    style = dict(STYLE, **(spec.get('style') or {}))
    for key in ('line_px', 'point_px', 'gap_px'):
        if key not in (spec.get('style') or {}):
            style[key] = STYLE[key] * k
    timing = dict(TIMING, **(spec.get('timing') or {}))
    bad = []
    texts = {str(t.get('id')): t for t in spec.get('texts') or []}
    rows, fbad = factlib.check(list(texts.values()), facts or '')
    bad += fbad
    fam = {}
    for f in spec.get('fonts') or []:
        path, lic = Path(root) / str(f.get('file') or ''), Path(root) / str(f.get('licence') or '')
        if not path.is_file():
            bad.append('font %s: file %s is missing' % (f.get('family'), f.get('file')))
            continue
        if not f.get('licence') or not lic.is_file() or lic.stat().st_size < 200:
            bad.append('font %s: no licence text beside it' % f.get('family'))
        try:
            fam[f['family']] = fontlib.Font(path)
        except (ValueError, IndexError, OSError) as exc:
            bad.append('font %s: %s' % (f.get('family'), exc))
    if track is not None and (track.get('size') != [W, H] or int(track.get('frames_n', 0)) != n):
        bad.append('the track is for %s, %s frames; the spec says %s, %d frames: track again' % (track.get('size'), track.get('frames_n'), [W, H], n))
        track = None
    floor = float(spec.get('min_cap_px') or MIN_CAP_2160 * k)
    sx0, sy0, sx1, sy1 = W * SAFE, H * SAFE, W * (1 - SAFE), H * (1 - SAFE)
    items = []
    for it in spec.get('items') or []:
        iid = str(it.get('id'))
        e = lambda s: bad.append('%s: %s' % (iid, s))                 # noqa: E731
        t = texts.get(str(it.get('text')))
        font = fam.get(it.get('font'))
        px = float(it.get('px') or 0)
        if it.get('kind') not in ('label', 'caption'):
            e('"kind" must be label or caption')
            continue
        if t is None:
            e('"text" must name a row of "texts": every readable text goes through the fact check')
            continue
        if font is None or px <= 0:
            e('"font" must name a family of "fonts", and "px" the size')
            continue
        lines = str(t['text']).split('\n')
        miss = font.missing(t['text'])
        if miss:
            e('the font %s has no %s: it would be painted as empty boxes' % (it['font'], ' '.join('%s (U+%04X)' % (c, ord(c)) for c in miss[:8])))
        if font.cap_px(px) < floor - 1e-6:
            e('capitals are %.0f px high; under %.0f px type is not read at this frame size' % (font.cap_px(px), floor))
        leading = float(it.get('leading') or 1.25 * px)
        asc = font.ascent * px / font.units
        w = max(font.width(line, px) for line in lines)
        h = (len(lines) - 1) * leading + font.line_px(px)
        a, b = [int(v) for v in (it.get('show') or [1, n])]
        a, b = max(1, a), min(n, b)
        row = dict(id=iid, kind=it['kind'], font=it['font'], px=px, lines=lines, w=round(w, 2), h=round(h, 2), ascent=round(asc, 2),
                   leading=leading, ink=it.get('ink') or style['ink'])
        chars = sum(len(''.join(line.split())) for line in lines)
        hold = max(int(timing['hold']), int(-(-READ * chars // 1)))     # settled long enough to be read: more words stay longer
        need = timing['fade_in'] + hold + timing['fade_out']
        tips = None
        if it['kind'] == 'label':
            if track is None:
                e('a label needs a track: run `onpic.py track` on the saved shot file')
                continue
            pts = [((track['frames'].get(str(f)) or {}).get('anchors') or {}).get(it.get('anchor')) for f in range(1, n + 1)]
            if any(p is None for p in pts):
                e('the anchor "%s" is not in the track' % it.get('anchor'))
                continue
            seen = [a <= f <= b and pts[f - 1]['visible'] for f in range(1, n + 1)]
            rr = runs(seen)
            if not rr:
                why = sorted({pts[f - 1]['reason'] for f in range(a, b + 1)})
                e('its point is never visible in frames %d to %d (%s)' % (a, b, ', '.join(why)))
                continue
            r0, r1 = max(rr, key=lambda r: r[1] - r[0])
            if (r0 + 1, r1 + 1) != (a, b):
                hid = [f for f in range(a, b + 1) if not seen[f - 1]]
                row['cut_short'] = 'the point is %s at frame %d: the cue runs %d to %d' % (pts[hid[0] - 1]['reason'], hid[0], r0 + 1, r1 + 1)
            a, b = r0 + 1, r1 + 1
            tips = {f: (pts[f - 1]['x'], pts[f - 1]['y']) for f in range(a, b + 1)}
        if b - a + 1 < need:
            e('can be shown for %d frames (%d to %d); reading its %d characters needs %d (fade in %d, settled %d, fade out %d): give it more '
              'frames or fewer words%s'
              % (b - a + 1, a, b, chars, need, timing['fade_in'], hold, timing['fade_out'], ': ' + row['cut_short'] if row.get('cut_short') else ''))
            continue
        per = {}
        for f in range(a, b + 1):
            o = min(ease((f - a + 1) / max(1, timing['fade_in'])), ease((b - f + 1) / max(1, timing['fade_out'])))
            if it['kind'] == 'caption':
                ax, ay = W * float(it['at'][0]), H * float(it['at'][1])
                x = ax - (w if it.get('align') == 'right' else w / 2 if it.get('align') == 'center' else 0)
                per[f] = dict(o=round(o, 4), x=round(x, 2), y=round(ay, 2))
            else:
                ref = tips[f] if it.get('follow') else tips[(a + b) // 2]
                dx, dy = [float(v) for v in it.get('offset') or [style['gap_px'] * 4, -style['gap_px'] * 3]]
                x = ref[0] + dx if dx >= 0 else ref[0] + dx - w
                y = ref[1] + dy - h / 2
                edge = (x - style['gap_px'] * .5 if dx >= 0 else x + w + style['gap_px'] * .5, y + asc - font.cap_px(px) / 2)
                tx, ty = tips[f]
                vx, vy = tx - edge[0], ty - edge[1]
                length = max(1e-6, (vx * vx + vy * vy) ** .5)
                stop = max(0.0, length - style['gap_px'])                 # the line ends short of the point
                grow = ease((f - a + 1) / max(1, timing['fade_in']))
                end = (edge[0] + vx / length * stop * grow, edge[1] + vy / length * stop * grow)
                per[f] = dict(o=round(o, 4), x=round(x, 2), y=round(y, 2), tip=[tx, ty], edge=[round(edge[0], 2), round(edge[1], 2)],
                              end=[round(end[0], 2), round(end[1], 2)])
                if x - style['gap_px'] * .5 <= tx <= x + w + style['gap_px'] * .5 and y - style['gap_px'] * .5 <= ty <= y + h + style['gap_px'] * .5:
                    row.setdefault('covers', f)
        row.update(a=a, b=b, per={str(f): v for f, v in per.items()})
        if row.get('covers'):
            e('the words lie over their own point at frame %d: move "offset"' % row['covers'])
        out = [f for f, v in per.items() if v['x'] < sx0 or v['y'] < sy0 or v['x'] + w > sx1 or v['y'] + h > sy1]
        if out:
            e('the words leave the inner 90 %% of the frame at frame %d (%d frames)' % (out[0], len(out)))
        items.append(row)
    for i, p in enumerate(items):
        for q in items[i + 1:]:
            for f in range(max(p['a'], q['a']), min(p['b'], q['b']) + 1):
                u, v = p['per'][str(f)], q['per'][str(f)]
                if u['x'] < v['x'] + q['w'] and v['x'] < u['x'] + p['w'] and u['y'] < v['y'] + q['h'] and v['y'] < u['y'] + p['h']:
                    bad.append('%s and %s lie over each other at frame %d' % (p['id'], q['id'], f))
                    break
    lay = dict(shot=spec.get('shot'), size=[W, H], frames=n, says=spec.get('says', ''), style=style, timing=timing,
               fonts=spec.get('fonts') or [], items=items, texts=rows, derived=[r['id'] for r in rows if r['mark'] == 'derived'],
               lens=(track or {}).get('lens'), problems=bad, ok=not bad)
    return lay, bad


def shown(lay):
    """Frames in which anything is painted."""
    return sorted({int(f) for it in lay['items'] for f, v in it['per'].items() if v['o'] > 0})


def boxes(lay, f, pad=None):
    """Rectangles (x0, y0, x1, y1) that the graphics may touch at frame f: words, line and point, with a margin."""
    pad = pad if pad is not None else max(8.0, lay['style']['point_px'] * 1.5 + lay['style']['line_px'])
    W, H = lay['size']
    out = []
    for it in lay['items']:
        v = it['per'].get(str(f))
        if not v or v['o'] <= 0:
            continue
        xs, ys = [v['x'], v['x'] + it['w']], [v['y'], v['y'] + it['h']]
        if 'end' in v:
            xs += [v['edge'][0], v['end'][0]]
            ys += [v['edge'][1], v['end'][1]]
        out.append((max(0, int(min(xs) - pad)), max(0, int(min(ys) - pad)), min(W, int(max(xs) + pad) + 1), min(H, int(max(ys) + pad) + 1)))
    return out


def make_page(spec_path, lay):
    """The folder that paints: the page, the layout as a script, and the font files."""
    root, nm = Path(spec_path).parent, names(spec_path)
    page = nm['page']
    page.mkdir(parents=True, exist_ok=True)
    for f in ('index.html', 'overlay.js'):
        shutil.copyfile(HERE / 'page' / f, page / f)
    fonts = []
    for k, f in enumerate(lay['fonts']):
        dst = 'font_%d%s' % (k, Path(f['file']).suffix)
        shutil.copyfile(root / f['file'], page / dst)
        fonts.append(dict(family=f['family'], file=dst))
    (page / 'layout.js').write_text('window.LAYOUT = %s;\n' % json.dumps(dict(lay, fonts=fonts), ensure_ascii=False))
    return page


def paint(spec_path, frames=None, jobs=6, browser=None, force=True):
    nm = names(spec_path)
    lay = gfxlib.read_json(nm['layout'])
    if not lay or not lay.get('ok'):
        raise ValueError('no layout that passed: run `onpic.py layout` first')
    page = make_page(spec_path, lay)
    todo = [f for f in shown(lay) if frames is None or f in frames]
    bad = capture.capture(str(page / 'index.html'), nm['overlay'], todo, tuple(lay['size']), jobs, 'f_%04d.png', force, browser, transparent=True)
    if bad:
        raise ValueError('%d overlay frames were not painted, first: %s' % (len(bad), sorted(bad.items())[0]))
    return todo


def blur(img, sigma):
    """Gaussian blur of an (h, w, c) array, separable, edges repeated."""
    import numpy as np
    r = max(1, int(3 * sigma + .5))
    kern = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    kern /= kern.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * 3
        pad[axis] = (r, r)
        p = np.pad(img, pad, mode='edge')
        acc = np.zeros_like(img)
        for i, kv in enumerate(kern):
            sl = [slice(None)] * 3
            sl[axis] = slice(i, i + img.shape[axis])
            acc += kv * p[tuple(sl)]
        img = acc
    return img


def print_frame(plate, overlay, dst, box_list, soften=0.0):
    """Lay an overlay (straight alpha) over a plate inside the given rectangles only; everything else keeps the
    plate's exact values. The result has the plate's bit depth."""
    import numpy as np
    info = gfxlib.png_info(plate)
    base = gfxlib.pixels(plate, alpha=False).copy()
    ov = gfxlib.pixels(overlay, alpha=True)
    if list(ov.shape[:2]) != list(base.shape[:2]):
        raise ValueError('overlay %s and plate %s differ in size' % (overlay, plate))
    for x0, y0, x1, y1 in box_list:
        part = ov[y0:y1, x0:x1]
        a = part[..., 3:4]
        pre = part[..., :3] * a
        if soften > 0:
            both = blur(np.concatenate([pre, a], axis=2), soften)
            pre, a = both[..., :3], both[..., 3:4]
        base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - a) + pre
    gfxlib.save_png(dst, base, 16 if info['depth'] == 16 else 8)


def print_all(spec_path, plates, base, out, soften=0.0, jobs=4):
    """Every frame of the shot into out: printed where something is shown, the plate's own bytes elsewhere."""
    nm = names(spec_path)
    lay = gfxlib.read_json(nm['layout'])
    if not lay or not lay.get('ok'):
        raise ValueError('no layout that passed: run `onpic.py layout` first')
    plates, out = Path(plates), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lay_sha = gfxlib.digest(nm['layout'])
    on = set(shown(lay))

    def one(f):
        fid = int(base) + f
        src, dst = plates / ('%04d.png' % fid), out / ('%04d.png' % fid)
        info = gfxlib.png_info(src)
        if not info or info['size'] != lay['size']:
            return 'plate %s is missing, incomplete or not %s' % (src, lay['size'])
        ov = nm['overlay'] / ('f_%04d.png' % f)
        if f in on:
            if not gfxlib.png_info(ov):
                return 'overlay %s is missing: run `onpic.py paint`' % ov
            print_frame(src, ov, dst, boxes(lay, f), soften)
        else:
            shutil.copyfile(src, dst)
        old = gfxlib.read_json(src.with_suffix('.json'), {}) or {}
        rec = dict(frame=fid, shot=lay.get('shot') or old.get('shot'), f=f, size=lay['size'], sha256=gfxlib.digest(dst), kind='onpicture',
                   printed=f in on, plate_sha256=gfxlib.digest(src), overlay_sha256=gfxlib.digest(ov) if f in on else None, layout_sha256=lay_sha)
        if 'blend_sha256' in old:
            rec['blend_sha256'] = old['blend_sha256']
        gfxlib.write_json(dst.with_suffix('.json'), rec)
        return None
    with ThreadPoolExecutor(max(1, int(jobs))) as ex:
        bad = [b for b in ex.map(one, range(1, lay['frames'] + 1)) if b]
    if bad:
        raise ValueError('%d frames were not printed, first: %s' % (len(bad), bad[0]))
    return len(on)


def sampled(lay, sample=5):
    """(the frames whose pixels verify compares, the frames in which everything shown is at full exposure).
    Every frame is checked by size, depth and receipt; the pixels of the first, a middle and the last frame with
    graphics and of some frames at full exposure are compared with the plate."""
    on = shown(lay)
    full = [f for f in on if all(v['o'] >= .999 for it in lay['items'] for g, v in it['per'].items() if int(g) == f)]
    pick = sorted(set(([on[0], on[len(on) // 2], on[-1]] if on else []) + full[::max(1, len(full) // sample)][:sample]))
    return pick, full


def verify(spec_path, plates, base, out, sample=5):
    """Problems of the printed frames: every frame there with the plate's size and depth; outside the graphics'
    rectangles nothing changed; inside them, at full exposure, something did (see sampled)."""
    import numpy as np
    nm = names(spec_path)
    lay = gfxlib.read_json(nm['layout'])
    plates, out = Path(plates), Path(out)
    bad = []
    on = shown(lay)
    for f in range(1, lay['frames'] + 1):
        fid = int(base) + f
        a, b = gfxlib.png_info(plates / ('%04d.png' % fid)), gfxlib.png_info(out / ('%04d.png' % fid))
        rec = gfxlib.read_json(out / ('%04d.json' % fid), {}) or {}
        if not b or not a or b['size'] != a['size'] or b['depth'] != a['depth']:
            bad.append('frame %d: printed picture missing or of another size or depth than the plate' % f)
        elif rec.get('sha256') != gfxlib.digest(out / ('%04d.png' % fid)) or rec.get('plate_sha256') != gfxlib.digest(plates / ('%04d.png' % fid)):
            bad.append('frame %d: the receipt does not match the files' % f)
        elif f not in on and rec.get('sha256') != rec.get('plate_sha256'):
            bad.append('frame %d: nothing is shown but the picture differs from the plate' % f)
    pick, full = sampled(lay, sample)
    for f in pick:
        fid = int(base) + f
        try:
            p, q = gfxlib.pixels(plates / ('%04d.png' % fid), False), gfxlib.pixels(out / ('%04d.png' % fid), False)
        except ValueError as exc:
            bad.append('frame %d: %s' % (f, exc))
            continue
        diff = np.abs(p - q).max(axis=2)
        mask = np.zeros(diff.shape, bool)
        for x0, y0, x1, y1 in boxes(lay, f):
            mask[y0:y1, x0:x1] = True
        if float(diff[~mask].max(initial=0)) > 1.5 / 65535:
            bad.append('frame %d: the picture changed outside the graphics' % f)
        if f in full:
            for it in lay['items']:
                v = it['per'].get(str(f))
                if v:
                    x0, y0 = int(v['x']), int(v['y'])
                    if float(diff[max(0, y0):y0 + int(it['h']) + 1, max(0, x0):x0 + int(it['w']) + 1].max(initial=0)) < 0.02:
                        bad.append('frame %d: nothing was printed where "%s" should stand' % (f, it['id']))
    return bad


def pairs(spec_path, plates, base, out, folder, count=2, width=1600):
    """The pictures of the blind comparison that decides whether the graphics stay: `count` frames in which
    everything shown is at full exposure, each once from the plates and once from the printed frames, at the same
    reduced width. Writes folder/pairs.json and returns its content."""
    nm = names(spec_path)
    lay = gfxlib.read_json(nm['layout'])
    _, full = sampled(lay)
    full = full or shown(lay)
    if not full:
        raise ValueError('nothing is shown in any frame: there is nothing to compare')
    k = max(1, int(count))
    pick = sorted({full[min(len(full) - 1, (2 * i + 1) * len(full) // (2 * k))] for i in range(k)})
    plates, out, folder = Path(plates), Path(out), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    w = min(int(width), lay['size'][0])
    rows = []
    for f in pick:
        row = dict(f=f)
        for tag, src in (('plain', plates), ('gfx', out)):
            dst = folder / ('%s_f%04d.jpg' % (tag, f))
            p = subprocess.run([gfxlib.ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-y', '-i', str(src / ('%04d.png' % (int(base) + f))),
                                '-vf', 'scale=%d:-2:flags=lanczos' % w, '-frames:v', '1', '-q:v', '2', str(dst)], capture_output=True, timeout=300)
            if p.returncode or not dst.is_file() or not dst.stat().st_size:
                raise ValueError('cannot write %s: %s' % (dst, p.stderr.decode(errors='replace')[-200:]))
            row[tag] = dst.name
        rows.append(row)
    rec = dict(shot=lay.get('shot'), says=lay.get('says', ''), width=w, frames=rows, derived=lay.get('derived') or [],
               fonts=[dict(family=f.get('family'), file=f.get('file'), licence=f.get('licence')) for f in lay.get('fonts') or []])
    gfxlib.write_json(folder / 'pairs.json', rec)
    return rec


def main(argv):
    ap = argparse.ArgumentParser(prog='onpic.py')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('track'); a.add_argument('blend'); a.add_argument('spec'); a.add_argument('track'); a.add_argument('--threads', type=int, default=4)
    a = sub.add_parser('layout'); a.add_argument('spec'); a.add_argument('track', nargs='?'); a.add_argument('--facts')
    a = sub.add_parser('paint'); a.add_argument('spec'); a.add_argument('--frames'); a.add_argument('--jobs', type=int, default=6); a.add_argument('--browser')
    for name in ('print', 'verify', 'all'):
        a = sub.add_parser(name); a.add_argument('spec')
        if name == 'all':
            a.add_argument('track', nargs='?'); a.add_argument('--facts'); a.add_argument('--browser')
        a.add_argument('--plates', required=True); a.add_argument('--base', type=int, required=True); a.add_argument('--out', required=True)
        a.add_argument('--soften', type=float, default=0.0); a.add_argument('--jobs', type=int, default=4)
        if name != 'print':
            a.add_argument('--pairs'); a.add_argument('--pairs-n', type=int, default=2)
    o = ap.parse_args(argv)
    spec = gfxlib.read_json(o.spec)
    if spec is None:
        sys.exit('%s is missing or not valid JSON' % o.spec)
    nm = names(o.spec)
    try:
        if o.cmd == 'track':
            p = subprocess.run(['blender', '-b', o.blend, '-t', str(o.threads), '--disable-autoexec', '--python-exit-code', '1',
                                '-P', str(HERE / 'track.py'), '--', o.spec, o.track], capture_output=True, text=True, timeout=3600)
            tail = [line for line in p.stdout.splitlines() if line.startswith('TRACK') or 'Error' in line or 'the shot' in line or 'anchor' in line]
            print('\n'.join(tail[-6:]) or p.stdout[-600:])
            if p.returncode == 0 and Path(o.track).is_file():
                return 0
            # the tracker says why it stops on its error output (a refusal is a SystemExit with a sentence, an error a
            # traceback); that output was caught above and dropped, so a print that failed here left no reason in its log
            print('the tracker ended with exit %s%s; its last words:' % (p.returncode, '' if Path(o.track).is_file() else ' and wrote no track'))
            print('\n'.join([line for line in p.stderr.splitlines() if line.strip()][-8:]) or '(none)')
            return 1
        if o.cmd in ('layout', 'all'):
            track = gfxlib.read_json(o.track) if o.track else None
            facts = Path(o.facts).read_text(errors='replace') if o.facts and Path(o.facts).is_file() else ''
            lay, bad = layout(spec, track, Path(o.spec).parent, facts)
            gfxlib.write_json(nm['layout'], lay)
            for b in bad:
                print('PROBLEM', b)
            for it in lay['items']:
                if it.get('cut_short'):
                    print('NOTE %s: %s' % (it['id'], it['cut_short']))
            if lay.get('lens') and not lay['lens'].get('undone'):
                print('NOTE', lay['lens']['note'])
            print('layout %s: %d items, %d frames with graphics, %d problems' % ('FAIL' if bad else 'OK', len(lay['items']), len(shown(lay)), len(bad)))
            if bad or o.cmd == 'layout':
                return 1 if bad else 0
        if o.cmd in ('paint', 'all'):
            done = paint(o.spec, gfxlib.frame_list(o.frames) if getattr(o, 'frames', None) else None, o.jobs, o.browser)
            print('painted %d overlay frames in %s' % (len(done), nm['overlay']))
            if o.cmd == 'paint':
                return 0
        if o.cmd in ('print', 'all'):
            print('printed %d of %d frames into %s' % (print_all(o.spec, o.plates, o.base, o.out, o.soften, o.jobs), spec['frames'], o.out))
            if o.cmd == 'print':
                return 0
        bad = verify(o.spec, o.plates, o.base, o.out)
        for b in bad:
            print('PROBLEM', b)
        print('verify %s: %d problems' % ('FAIL' if bad else 'OK', len(bad)))
        if not bad and o.pairs:
            got = pairs(o.spec, o.plates, o.base, o.out, o.pairs, o.pairs_n)
            print('pairs: frames %s with and without the graphics in %s' % (', '.join(str(r['f']) for r in got['frames']), o.pairs))
        return 1 if bad else 0
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return gfxlib.NO_BROWSER if 'browser' in str(exc) else 1
    except ValueError as exc:
        print('PROBLEM', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
