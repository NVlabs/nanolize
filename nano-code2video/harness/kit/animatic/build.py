#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The animatic of a plan: every shot as neutral blocks in its own framing, in order and at its own length.

    python3 build.py CONTRACTS.json REGIONS.json OUT [--no-reel] [--ffmpeg FILE]     one scene
    python3 build.py --piece PIECE.json OUT [--no-reel] [--ffmpeg FILE]              several scenes in order

It reads only the contract (order, lengths, camera zone, subject, lens, what must be seen, what moves and when)
and the boxes of the packages. Nothing is drawn of any subject: a package is its box and its name. It writes
    strips_NN.png   one row a shot: the view from both ends and the middle of the camera zone, and the plan from above
    cuts_NN.png     one row a cut: the last shot beside the next, with what the numbers say about the pair
    reel.mp4        the whole piece at its real rhythm (needs ffmpeg; left out without it)
    measures.json   the numbers and the flags (see measure.py: reported, never enforced)
    table.md        the same as words, for a reader
Plain Python, one thread; about a second a shot.
"""
import json
import math
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import draw      # noqa: E402
import measure   # noqa: E402

BG, PANEL, GRID = (24, 26, 30), (34, 37, 43), (48, 52, 60)
DIM, SEE, SUBJ, ZONE = (96, 104, 118), (240, 196, 60), (255, 96, 72), (80, 190, 220)
TXT, GREY, FLAG = (224, 228, 234), (150, 156, 166), (255, 128, 96)
PW, PH, MW, IW, GAP = 320, 180, 240, 190, 4


def boxes(regions):
    out = []
    for r in regions if isinstance(regions, list) else []:
        b = measure.box_of(r.get('box')) if isinstance(r, dict) else None
        if b:
            out.append((str(r.get('id', '?')), b))
    return out


def view_panel(w, h, view, near, regs, must, label=''):
    """One framing: package boxes as wire frames (those that must be seen in yellow, named), the subject as a cross."""
    cv = draw.Canvas(w, h, PANEL)
    for k in (1, 2):
        cv.line(w * k // 3, 0, w * k // 3, h, GRID)
        cv.line(0, h * k // 3, w, h * k // 3, GRID)
    if view is None:
        cv.rect(w // 4, h // 4, w * 3 // 4, h * 3 // 4, GRID)
        cv.text(w // 4 + 8, h // 2 - 4, label or 'no camera data', GREY)
        cv.frame(0, 0, w, h, DIM)
        return cv
    px = lambda p: ((p[0] + 1) / 2 * w, (1 - p[1]) / 2 * h)
    names = []
    for rid, box in sorted(regs, key=lambda x: x[0] in must):      # the must-see boxes last, on top
        on = rid in must
        lines = measure.box_lines(view, box, near)
        for p, q in lines:
            (x0, y0), (x1, y1) = px(p), px(q)
            cv.line(x0, y0, x1, y1, SEE if on else DIM, t=2 if on and w >= 300 else 1)
        if on and lines:
            f = measure.box_frame(view, box, near)
            cx, cy = px(((max(f['rect'][0], -1) + min(f['rect'][2], 1)) / 2, (max(f['rect'][1], -1) + min(f['rect'][3], 1)) / 2))
            if f['frame_share'] > 0:
                names.append((cx, cy, rid))
    cx, cy = w // 2, h // 2
    cv.line(cx - 7, cy, cx + 8, cy, SUBJ, t=2)
    cv.line(cx, cy - 7, cx, cy + 8, SUBJ, t=2)
    for x, y, rid in names:
        cv.text(max(2, min(w - draw.text_w(rid) - 2, x - draw.text_w(rid) / 2)), max(2, min(h - 10, y - 4)), rid, SEE, bg=PANEL)
    if label:
        cv.text(4, 4, label, GREY, bg=PANEL)
    cv.frame(0, 0, w, h, DIM)
    return cv


def plan_bounds(contract, regs):
    pts = [c for _, b in regs for c in b]
    for s in contract.get('shots', []):
        z, sub = measure.box_of(s.get('camera_zone')), measure.vec(s.get('subject'))
        pts += list(z or []) + ([sub] if sub else [])
    if not pts:
        return None
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    m = max(x1 - x0, y1 - y0, 1e-6) * .06
    return x0 - m, y0 - m, x1 + m, y1 + m


def plan_panel(w, h, bounds, regs, must, g):
    """The scene from above: packages, the camera zone, the field of view from its middle and the subject."""
    cv = draw.Canvas(w, h, PANEL)
    if not bounds:
        cv.text(8, h // 2 - 4, 'no positions', GREY)
        cv.frame(0, 0, w, h, DIM)
        return cv
    x0, y0, x1, y1 = bounds
    s = min((w - 8) / (x1 - x0), (h - 8) / (y1 - y0))
    ox, oy = (w - s * (x1 - x0)) / 2, (h - s * (y1 - y0)) / 2
    px = lambda p: (ox + (p[0] - x0) * s, h - oy - (p[1] - y0) * s)
    for rid, b in sorted(regs, key=lambda x: x[0] in must):
        (ax, ay), (bx, by) = px(b[0]), px(b[1])
        cv.frame(ax, by, max(bx, ax + 2), max(ay, by + 2), SEE if rid in must else DIM)
    if g:
        (ax, ay), (bx, by) = px(g['a']), px(g['b'])
        cv.frame(ax - 1, by - 1, max(bx, ax) + 2, max(ay, by) + 2, ZONE)
        c, t = px(g['cam']), px(g['subject'])
        half = math.atan(g['view'].tx)
        fx, fy = g['forward'][0], g['forward'][1]
        n = math.hypot(fx, fy)
        if n > 1e-6:
            reach = g['distance'] * 1.25 * s
            for a in (-half, half):
                dx = (fx * math.cos(a) - fy * math.sin(a)) / n
                dy = (fx * math.sin(a) + fy * math.cos(a)) / n
                cv.line(c[0], c[1], c[0] + dx * reach, c[1] - dy * reach, ZONE)
        cv.line(t[0] - 4, t[1], t[0] + 5, t[1], SUBJ, t=2)
        cv.line(t[0], t[1] - 4, t[0], t[1] + 5, SUBJ, t=2)
    cv.text(4, h - 11, 'plan, %.3g wide' % (x1 - x0), GREY, bg=PANEL)
    cv.frame(0, 0, w, h, DIM)
    return cv


def shot_views(shot, g, regs, w, h, steps):
    """The framing from `steps` places across the camera zone (its two corners and between), looking at the subject."""
    if not g:
        return [view_panel(w, h, None, 0, regs, set())]
    aspect, must = g['view'].tx / g['view'].ty, set(str(x) for x in shot.get('must_see') or [])
    out = []
    for i in range(steps):
        t = i / (steps - 1) if steps > 1 else .5
        cam = tuple(p + t * (q - p) for p, q in zip(g['a'], g['b']))
        if measure.length(measure.sub(g['subject'], cam)) < 1e-9:
            cam = g['cam']
        v = measure.View(cam, g['subject'], g['lens'], aspect, g['view'].tx * 2 * g['lens'])
        out.append(view_panel(w, h, v, measure.near_of(g['distance']), regs, must))
    return out


def clip(s, n):
    s = draw.plain(' '.join(str(s).split()))
    return s if len(s) <= n else s[:n - 2] + '..'


def info_panel(w, h, row, lines, flags):
    cv = draw.Canvas(w, h, BG)
    cv.text(4, 4, clip(row['name'], w // 12 - 1), TXT, scale=2)
    y = 24
    for ln in lines:
        cv.text(4, y, clip(ln, w // 6 - 1), GREY)
        y += 11
    for fl in flags:
        cv.text(4, y, clip(fl, w // 6 - 1), FLAG)
        y += 11
    return cv


def sheets(rows, width, height, per, path):
    """Stack row pictures into sheets of `per` rows; returns the files."""
    files = []
    for i in range(0, len(rows), per):
        part = rows[i:i + per]
        cv = draw.Canvas(width, len(part) * (height + GAP) + GAP, BG)
        for j, r in enumerate(part):
            cv.paste(r, 0, GAP + j * (height + GAP))
        f = path % (i // per + 1)
        cv.save(f)
        files.append(f)
    return files


def collect(piece, m, steps):
    """Per shot: the measured row, the geometry and the pictures of its framing."""
    out, k = [], 0
    for sec in piece['sections']:
        contract = sec.get('contract')
        if not contract or not contract.get('shots'):
            out.append(dict(row=m['shots'][k], shot=None, g=None, regs=[], bounds=None))
            k += 1
            continue
        regs, aspect = boxes(sec.get('regions')), measure.aspect_of(contract)
        bounds = plan_bounds(contract, regs)
        for shot in contract['shots']:
            g = measure.shot_geometry(shot, aspect, m['thresholds']['sensor_mm'])
            out.append(dict(row=m['shots'][k], shot=shot, g=g, regs=regs, bounds=bounds))
            k += 1
    return out


def shot_lines(row):
    ln = ['t %.1fs  len %.1fs (%d f)' % (row['start'], row['seconds'], row['frames'])]
    if row.get('planned_only'):
        return ln + ['planned only: no contract yet']
    ln.append('size %s  lens %s' % (row['size'] or '?', ('%g' % row['lens']) if row['lens'] else '?'))
    if row['geometry']:
        ln.append('width %.3g  dist %.3g' % (row['width'], row['distance']))
        ln.append('zone sweep %.0f deg' % row['sweep'])
    ln.append('moves %d%s%s' % (row['moves'], '' if row['events'] is None else '  events %d' % row['events'],
                                '  HOLD' if row['hold'] else ''))
    if row['must_see']:
        ln.append('must: ' + ' '.join(row['must_see']))
    return ln


def build(piece, out, reel=True, ff=None, steps=3, thresholds=None, per=6):
    t0 = time.time()
    os.makedirs(out, exist_ok=True)
    m = measure.measure(piece, thresholds)
    items = collect(piece, m, steps)
    flagged = {}
    for f in m['flags']:
        for n in f['where'] if f['kind'] in ('static', 'out_of_frame') else []:
            flagged.setdefault(n, []).append(dict(static='STATIC?', out_of_frame='MUST-SEE OUT?')[f['kind']])
    rows, mids = [], []
    for it in items:
        row = it['row']
        views = shot_views(it['shot'], it['g'], it['regs'], PW, PH, 3) if it['shot'] else \
            [view_panel(PW, PH, None, 0, [], set(), clip(row['title'], 28) or 'planned')]
        it['views'] = views
        mids.append(views[len(views) // 2])
        cv = draw.Canvas(IW + 3 * (PW + GAP) + MW + GAP, PH, BG)
        cv.paste(info_panel(IW, PH, row, [clip(row['title'], 30)] + shot_lines(row), sorted(set(flagged.get(row['name'], [])))), 0, 0)
        for j in range(3):
            v = views[min(j, len(views) - 1)] if len(views) == 3 else views[0]
            cv.paste(v, IW + j * (PW + GAP), 0)
            if len(views) == 3:
                cv.text(IW + j * (PW + GAP) + 4, 4, ('zone corner 1', 'zone middle', 'zone corner 2')[j], GREY, bg=PANEL)
        must = set(row['must_see'])
        cv.paste(plan_panel(MW, PH, it['bounds'], it['regs'], must, it['g']), IW + 3 * (PW + GAP), 0)
        rows.append(cv)
    files = dict(strips=sheets(rows, rows[0].w if rows else 1, PH, per, os.path.join(out, 'strips_%02d.png')))
    crow = []
    for i, c in enumerate(m['cuts']):
        cv = draw.Canvas(300 + 2 * (PW + GAP), PH, BG)
        ln = ['at %.1fs' % c['at']]
        if c['scale'] is not None:
            ln.append('scale x%.2f' % c['scale'])
        if c['angle'] is not None:
            ln += ['view angle %.0f deg' % c['angle'], 'subjects %.2f widths apart' % c['shift'], '(%s)' % c['basis']]
        elif not c['same_section']:
            ln.append('different scenes: no shared positions')
        if c['shared_must_see']:
            ln.append('both show: ' + ' '.join(c['shared_must_see']))
        fl = (['CLOSE FRAMINGS?'] if c['alike'] else []) + (['AXIS CROSSED?'] if c['axis'] and c['axis']['crossed'] else [])
        cv.paste(info_panel(300, PH, dict(name='%s > %s' % tuple(c['names'])), ln, fl), 0, 0)
        cv.paste(mids[i], 300, 0)
        cv.paste(mids[i + 1], 300 + PW + GAP, 0)
        crow.append(cv)
    files['cuts'] = sheets(crow, 300 + 2 * (PW + GAP), PH, 8, os.path.join(out, 'cuts_%02d.png')) if crow else []
    with open(os.path.join(out, 'measures.json'), 'w') as f:
        json.dump(m, f, indent=1, sort_keys=True)
    with open(os.path.join(out, 'table.md'), 'w') as f:
        f.write(table(piece, m, items))
    files.update(measures=os.path.join(out, 'measures.json'), table=os.path.join(out, 'table.md'), reel=None)
    stills = time.time() - t0
    err = None
    if reel:
        try:
            files['reel'] = make_reel(piece, m, items, os.path.join(out, 'reel.mp4'), ff, steps)
        except Exception as e:      # the stills are the review's evidence; the reel is for people
            err = repr(e)[:300]
    return dict(files=files, shots=len(m['shots']), cuts=len(m['cuts']), flags=len(m['flags']), seconds=round(m['piece']['seconds'], 2),
                stills_s=round(stills, 2), build_s=round(time.time() - t0, 2), reel_error=err)


def table(piece, m, items):
    """The plan as words for a reader who sees the strips: what the contract says is in each shot, and the numbers."""
    T, out = m['thresholds'], ['# %s' % (piece.get('title') or 'Untitled'), '',
                               '%d shots, %.1f s. Lengths in seconds; distances in the units of the plan.' %
                               (m['piece']['shots'], m['piece']['seconds']), '', '## Shots in order', '']
    for it in items:
        r, s = it['row'], it['shot']
        if not s:
            out += ['### %s "%s": starts %.1f s, lasts %.1f s. Planned only: no shot list exists yet.' %
                    (r['name'], r['title'], r['start'], r['seconds']), '']
            continue
        head = '### %s "%s": starts %.1f s, lasts %.1f s, %s' % (r['name'], r['title'], r['start'], r['seconds'], r['size'] or 'size not given')
        if r['geometry']:
            head += ', %g mm lens, the frame is %.3g wide at the subject' % (r['lens'], r['width'])
        out.append(head)
        if s.get('intent'):
            out.append('- the author\'s sentence (a viewer never reads it): %s' % ' '.join(str(s['intent']).split()))
        if s.get('moves'):
            out.append('- said to move: %s' % '; '.join(' '.join(str(x).split()) for x in s['moves']))
        if r['must_see']:
            out.append('- must be seen: %s' % ', '.join(r['must_see']))
        for e in s.get('events') or []:
            if isinstance(e, dict):
                out.append('- at frame %s of %d: %s' % (e.get('frame'), r['frames'], ' '.join(str(e.get('what', '')).split())))
        if r['hold']:
            out.append('- marked as a deliberate hold')
        out.append('')
    out += ['## Cuts', '']
    for c in m['cuts']:
        ln = '- %s > %s at %.1f s' % (c['names'][0], c['names'][1], c['at'])
        if c['angle'] is not None:
            ln += ': scale ratio %.2f, view angle %.0f degrees, subjects %.2f framing widths apart (%s)' % (c['scale'], c['angle'], c['shift'], c['basis'])
        elif c['scale'] is not None:
            ln += ': scale ratio %.2f; different scenes, positions cannot be compared' % c['scale']
        if c['alike']:
            ln += '. CLOSE FRAMINGS by the numbers'
        if c['axis'] and c['axis']['crossed']:
            ln += '. The camera changes side of %s' % c['axis']['of']
        out.append(ln)
    out += ['', '## What the numbers flag (to be looked at, not rules)', '']
    out += ['- %s: %s' % (' > '.join(f['where']) if f['kind'] in ('alike', 'axis') else ', '.join(f['where']), f['text'])
            for f in m['flags']] or ['- nothing']
    out += ['', 'Thresholds used: framings count as close when the subjects are under %.2g framing widths apart, the scale '
            'ratio is under %.2g and the view angle under %.0f degrees; a shot may read as a still from %.0f s with at most '
            '%d listed move(s) and a camera zone under %.0f degrees.' % (T['alike_shift'], T['alike_scale'], T['alike_angle'],
                                                                         T['static_seconds'], T['static_moves'], T['static_sweep']), '']
    return '\n'.join(out)


def make_reel(piece, m, items, path, ff, steps, w=640, h=360):
    """The piece at its real rhythm: each shot holds its framing, drifting across its camera zone in a few steps
    (the zone is what the contract allows, not a chosen move); a bar at the bottom shows the place in the piece."""
    fps = float(piece.get('fps') or 24)
    ff = ff or os.environ.get('FFMPEG') or 'ffmpeg'
    total = sum(it['row']['frames'] for it in items) or 1
    cmd = [ff, '-y', '-nostdin', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-r', '%g' % fps,
           '-i', 'pipe:0', '-threads', '1', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '30', '-pix_fmt', 'yuv420p', path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    done = 0
    try:
        for it in items:
            row, shot, n = it['row'], it['shot'], it['row']['frames']
            views = shot_views(shot, it['g'], it['regs'], w, h - 20, steps) if shot else \
                [view_panel(w, h - 20, None, 0, [], set(), clip(row['title'], 60) or 'planned')]
            moves = [clip(x, 96) for x in (shot.get('moves') or [])] if shot else []
            events = [e for e in (shot.get('events') or []) if isinstance(e, dict) and isinstance(e.get('frame'), int)] if shot else []
            base, last = None, None
            for f in range(n):
                key = (min(len(views) - 1, f * len(views) // max(n, 1)), f * len(moves) // max(n, 1) if moves else -1,
                       tuple(i for i, e in enumerate(events) if 0 <= f + 1 - e['frame'] < fps))
                if key != last:
                    last, base = key, draw.Canvas(w, h, BG)
                    base.paste(views[key[0]], 0, 0)
                    base.text(6, 6, '%s  %s' % (row['name'], clip(row['title'], 60)), TXT, scale=2, bg=PANEL)
                    base.text(6, 26, '%s  %s  %.1fs' % (row['size'] or '', ('%gmm' % row['lens']) if row['lens'] else '', row['seconds']),
                              GREY, bg=PANEL)
                    y = h - 20 - 14
                    if key[1] >= 0:
                        base.text(6, y, 'moves: ' + moves[key[1]], TXT, bg=PANEL)
                        y -= 13
                    for i in key[2]:
                        base.text(6, y, 'event: ' + clip(events[i].get('what', ''), 96), SEE, bg=PANEL)
                        y -= 13
                    base.rect(0, h - 20, w, h, BG)
                    for jt in items:      # the cuts as ticks on the bar
                        x = int(jt['row']['start'] * fps / total * w)
                        base.rect(x, h - 16, x + 1, h - 4, GREY)
                fr = base.copy()
                fr.rect(0, h - 12, int((done + f + 1) / total * w), h - 8, SEE)
                p.stdin.write(fr.b)
            done += n
        p.stdin.close()
        err = p.stderr.read().decode('utf-8', 'replace')
        if p.wait() != 0 or not os.path.exists(path):
            raise RuntimeError('ffmpeg: ' + err[-300:])
    finally:
        if p.poll() is None:
            p.kill()
    return path


def scene_piece(contract, regions, sid='scene'):
    return dict(title=contract.get('title', ''), fps=contract.get('fps') or 24,
                sections=[dict(id=sid, title=contract.get('title', ''), contract=contract, regions=regions)])


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    ff = argv[argv.index('--ffmpeg') + 1] if '--ffmpeg' in argv else None
    if ff:
        args.remove(ff)
    if '--piece' in argv:
        piece, out = json.load(open(args[0])), args[1]
    else:
        regions = json.load(open(args[1])) if os.path.exists(args[1]) else []
        piece, out = scene_piece(json.load(open(args[0])), regions), args[2]
    res = build(piece, out, reel='--no-reel' not in argv, ff=ff)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
