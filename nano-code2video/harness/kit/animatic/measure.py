# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a plan says about its own pictures, in numbers, from the contract alone.

A piece is a list of sections (one scene each; a scene run has one). A section with a contract gives shots with a
camera zone, a subject and a lens; a section without one is a block of planned seconds. Every number here is
reported, with the threshold it was compared to; nothing is enforced. A missing number means "not known from the
contract", never "fine".
"""
import math

# Defaults, all reported next to the numbers they judge. Each has a reason of its own (frames that still overlap,
# the 30 degree rule) and none was fitted to a film. On the 42 archived contracts (143 shots, 99 cuts inside
# scenes) they flag 1 cut as two close framings and 3 as a change of side; on the 10 scene boundaries of the two
# archived films of several scenes, 1 as close framings (2026-12-20).
THRESHOLDS = dict(
    alike_shift=1.0,     # subjects less than one framing width apart: the two frames still overlap
    alike_scale=1.4,     # framing widths within this ratio
    alike_angle=30.0,    # view directions within this many degrees (the 30 degree rule)
    axis_margin=15.0,    # a camera this many degrees off the axis is clearly on one side
    static_seconds=6.0,  # a shot this long ...
    static_moves=1,      # ... with at most this many things said to move ...
    static_sweep=3.0,    # ... and a camera zone this narrow (degrees seen from the subject) may read as a still
    run_same_size=3,     # this many neighbours of one size class in a row
    sensor_mm=36.0)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = length(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else None


def angle(a, b):
    a, b = unit(a), unit(b)
    if not a or not b:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(a, b)))))


def vec(v):
    try:
        if len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v):
            return tuple(float(x) for x in v)
    except TypeError:
        pass
    return None


def box_of(v):
    try:
        a, b = vec(v[0]), vec(v[1])
    except (TypeError, IndexError, KeyError):
        return None
    if not a or not b or len(v) != 2:
        return None
    return tuple(min(p, q) for p, q in zip(a, b)), tuple(max(p, q) for p, q in zip(a, b))


class View:
    """A camera at a point looking at a point, Z up."""

    def __init__(self, cam, target, lens, aspect, sensor=36.0):
        self.cam, self.f = cam, unit(sub(target, cam)) or (0.0, 1.0, 0.0)
        self.r = unit(cross(self.f, (0.0, 0.0, 1.0))) or (1.0, 0.0, 0.0)
        self.u = cross(self.r, self.f)
        self.tx = sensor / 2.0 / lens
        self.ty = self.tx / aspect

    def space(self, p):
        d = sub(p, self.cam)
        return (dot(d, self.r), dot(d, self.u), dot(d, self.f))

    def ndc(self, pc):
        return (pc[0] / pc[2] / self.tx, pc[1] / pc[2] / self.ty)

    def segment(self, p, q, near):
        """A world segment as two points in the frame (-1..1, y up), cut at the near plane; None when behind."""
        a, b = self.space(p), self.space(q)
        if a[2] < near and b[2] < near:
            return None
        if a[2] < near or b[2] < near:
            t = (near - a[2]) / (b[2] - a[2])
            m = tuple(a[i] + t * (b[i] - a[i]) for i in range(3))
            a, b = (m, b) if a[2] < near else (a, m)
        return self.ndc(a), self.ndc(b)


EDGES = [(0, 1), (1, 3), (3, 2), (2, 0), (4, 5), (5, 7), (7, 6), (6, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def corners(box):
    (x0, y0, z0), (x1, y1, z1) = box
    return [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]


def box_lines(view, box, near):
    c = corners(box)
    return [s for s in (view.segment(c[i], c[j], near) for i, j in EDGES) if s]


def box_frame(view, box, near):
    """How a box sits in the frame: its rectangle (frame units), the share of the frame that rectangle covers and
    how much of the rectangle is inside the frame. None when all of it is behind the camera."""
    pts = [p for s in box_lines(view, box, near) for p in s]
    if not pts:
        return None
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    cx0, cx1, cy0, cy1 = max(x0, -1.0), min(x1, 1.0), max(y0, -1.0), min(y1, 1.0)
    inside = max(0.0, cx1 - cx0) * max(0.0, cy1 - cy0)
    full = max((x1 - x0) * (y1 - y0), 1e-9)
    return dict(rect=[x0, y0, x1, y1], frame_share=min(1.0, inside / 4.0), inside=min(1.0, inside / full))


def aspect_of(contract):
    r = contract.get('resolution') or [16, 9]
    try:
        return float(r[0]) / float(r[1])
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return 16 / 9.0


def near_of(d):
    return max(1e-4, d * 1e-3)


def shot_geometry(shot, aspect, sensor):
    """Camera, subject and framing of a shot as far as the contract fixes them, or None."""
    zone, subject = box_of(shot.get('camera_zone')), vec(shot.get('subject'))
    lens = shot.get('lens_mm')
    if not zone or not subject or not isinstance(lens, (int, float)) or isinstance(lens, bool) or not lens > 0:
        return None
    a, b = zone
    cam = tuple((p + q) / 2.0 for p, q in zip(a, b))
    d = length(sub(subject, cam))
    if d < 1e-9:
        return None
    f = unit(sub(subject, cam))
    return dict(cam=cam, a=a, b=b, subject=subject, lens=float(lens), distance=d, forward=f,
                width=d * sensor / float(lens), azimuth=math.degrees(math.atan2(f[1], f[0])),
                elevation=math.degrees(math.asin(max(-1.0, min(1.0, f[2])))),
                sweep=angle(sub(a, subject), sub(b, subject)) or 0.0,
                view=View(cam, subject, float(lens), aspect, sensor))


def hero_axis(contract, regions):
    """The long horizontal axis of the hero package, when the contract names one and it is clearly longer one way."""
    hero = contract.get('hero')
    for r in regions or []:
        if hero and str(r.get('id', '')).upper() == str(hero).upper():
            box = box_of(r.get('box'))
            if box:
                dx, dy = box[1][0] - box[0][0], box[1][1] - box[0][1]
                centre = tuple((p + q) / 2.0 for p, q in zip(*box))
                if max(dx, dy) >= 1.5 * max(min(dx, dy), 1e-9):
                    return dict(origin=centre, dir=(1.0, 0.0, 0.0) if dx > dy else (0.0, 1.0, 0.0), of='hero ' + str(hero),
                                size=max(dx, dy))
                return dict(origin=centre, dir=None, of='hero ' + str(hero), size=max(dx, dy))
    return None


def side(cam, origin, direction):
    """Which side of a horizontal line a camera is on (+1, -1) and how many degrees off the line it stands."""
    v = (cam[0] - origin[0], cam[1] - origin[1], 0.0)
    if length(v) < 1e-9:
        return 0, 0.0
    z = direction[0] * v[1] - direction[1] * v[0]
    off = angle(v, direction)
    off = min(off, 180.0 - off)
    return (1 if z > 0 else -1), off


def shot_row(sec, shot, start, fps, regions, aspect, T):
    n = int(shot.get('frames') or 0)
    row = dict(id=shot.get('id'), section=sec['id'], title=shot.get('title', ''), frames=n, seconds=round(n / fps, 3),
               start=round(start / fps, 3), size=shot.get('size'), lens=shot.get('lens_mm'),
               moves=len(shot.get('moves') or []), must_see=[str(x) for x in shot.get('must_see') or []],
               hold=shot.get('hold') if isinstance(shot.get('hold'), bool) else None,
               events=len(shot['events']) if isinstance(shot.get('events'), list) else None)
    g = shot_geometry(shot, aspect, T['sensor_mm'])
    row['geometry'] = bool(g)
    if g:
        row.update(width=round(g['width'], 4), distance=round(g['distance'], 4), azimuth=round(g['azimuth'], 1),
                   elevation=round(g['elevation'], 1), sweep=round(g['sweep'], 1))
        seen = {}
        for r in regions or []:
            box = box_of(r.get('box'))
            if box and str(r.get('id')) in row['must_see']:
                f = box_frame(g['view'], box, near_of(g['distance']))
                seen[str(r['id'])] = dict(frame_share=round(f['frame_share'], 4), inside=round(f['inside'], 3)) if f else None
        row['must_see_frame'] = seen
    row['static_risk'] = bool(row['seconds'] >= T['static_seconds'] and row['moves'] <= T['static_moves'] and
                              (not g or g['sweep'] < T['static_sweep']) and row['hold'] is not True)
    return row, g


def cut_row(sa, ga, sb, gb, same, axis_a, axis_b, T):
    """Two neighbouring shots. Inside one section the two cameras share coordinates; across sections only what
    numbers are compared as if the coordinates were shared, and the basis says so."""
    c = dict(a=sa['id'], b=sb['id'], sections=[sa['section'], sb['section']], same_section=same,
             same_size=bool(sa['size']) and sa['size'] == sb['size'],
             shared_must_see=sorted(set(sa['must_see']) & set(sb['must_see'])) if same else None,
             scale=None, angle=None, shift=None, alike=None, axis=None, basis=None)
    if not ga or not gb:
        return c
    wmin = min(ga['width'], gb['width'])
    c['scale'] = round(max(ga['width'], gb['width']) / wmin, 3)
    if same:
        c['basis'] = 'same coordinates'
        c['angle'] = round(angle(ga['forward'], gb['forward']), 1)
        c['shift'] = round(length(sub(ga['subject'], gb['subject'])) / wmin, 3)
        # the long axis of the hero counts only when the hero is at least as long as both frames are wide: only
        # then does its direction read on screen and flip when the camera changes side
        ax = axis_a if axis_a and axis_a['dir'] and axis_a['size'] >= max(ga['width'], gb['width']) else None
        if not ax and c['shift'] > T['alike_shift']:
            d = unit((gb['subject'][0] - ga['subject'][0], gb['subject'][1] - ga['subject'][1], 0.0))
            ax = dict(origin=ga['subject'], dir=d, of='the line between the two subjects') if d else None
        if ax:
            s1, o1 = side(ga['cam'], ax['origin'], ax['dir'])
            s2, o2 = side(gb['cam'], ax['origin'], ax['dir'])
            c['axis'] = dict(of=ax['of'], sides=[s1, s2], off=[round(o1, 1), round(o2, 1)],
                             crossed=bool(s1 * s2 < 0 and min(o1, o2) >= T['axis_margin']))
    else:
        # Two scenes. Their numbers are compared as if both used the same coordinates, which holds for whatever
        # both build from a film's shared model and is only a likeness of composition otherwise: said in `basis`.
        c['basis'] = 'across scenes, taken as shared coordinates'
        c['angle'] = round(angle(ga['forward'], gb['forward']), 1)
        c['shift'] = round(length(sub(ga['subject'], gb['subject'])) / wmin, 3)
    c['alike'] = bool(c['shift'] < T['alike_shift'] and c['scale'] < T['alike_scale'] and c['angle'] < T['alike_angle'])
    return c


def measure(piece, thresholds=None):
    """piece: dict(title, fps, sections=[dict(id, title, seconds, contract or None, regions or None)])."""
    T = dict(THRESHOLDS, **(thresholds or {}))
    fps = float(piece.get('fps') or 24)
    shots, geo, cuts, flags, frame = [], [], [], [], 0
    for sec in piece['sections']:
        contract = sec.get('contract')
        if not contract or not contract.get('shots'):
            n = int(round(float(sec.get('seconds') or 0) * fps))
            shots.append(dict(id=sec['id'], section=sec['id'], title=sec.get('title', ''), frames=n, seconds=round(n / fps, 3),
                              start=round(frame / fps, 3), size=None, lens=None, moves=0, must_see=[], hold=None, events=None,
                              geometry=False, static_risk=False, planned_only=True))
            geo.append((None, None))
            frame += n
            continue
        regs = [r for r in sec['regions'] if isinstance(r, dict)] if isinstance(sec.get('regions'), list) else []
        aspect, axis = aspect_of(contract), hero_axis(contract, regs)
        for shot in contract['shots']:
            row, g = shot_row(sec, shot, frame, fps, regs, aspect, T)
            shots.append(row)
            geo.append((g, axis))
            frame += row['frames']
    multi = len(piece['sections']) > 1
    name = (lambda s: '%s.%s' % (s['section'], s['id']) if multi and not s.get('planned_only') else str(s['id']))
    for i in range(len(shots) - 1):
        a, b = shots[i], shots[i + 1]
        c = cut_row(a, geo[i][0], b, geo[i + 1][0], a['section'] == b['section'], geo[i][1], geo[i + 1][1], T)
        c['at'] = b['start']
        c['names'] = [name(a), name(b)]
        cuts.append(c)
        if c['alike']:
            flags.append(dict(kind='alike', where=c['names'], basis=c['basis'],
                              text='cut between two framings that are close (%s): subjects %.2f framing widths apart, '
                                   'scale ratio %.2f, view angle %.0f degrees' % (c['basis'], c['shift'], c['scale'], c['angle'])))
        if c['axis'] and c['axis']['crossed']:
            flags.append(dict(kind='axis', where=c['names'], text='the camera changes side of %s (%.0f and %.0f degrees off it)'
                              % (c['axis']['of'], c['axis']['off'][0], c['axis']['off'][1])))
    for s in shots:
        if s['static_risk']:
            flags.append(dict(kind='static', where=[name(s)], text='%.1f s with %d listed move(s) and a narrow camera zone, not '
                              'marked as a hold' % (s['seconds'], s['moves'])))
        for k, v in (s.get('must_see_frame') or {}).items():
            if v is None or v['frame_share'] <= 0:
                flags.append(dict(kind='out_of_frame', where=[name(s)], text='by its box, must-see %s lies outside the frame seen '
                                  'from the middle of the camera zone (a thing that moves, or a box that is only a rough '
                                  'place, can be in frame all the same)' % k))
    run, best = [], []
    for s in shots:
        if run and s['size'] and s['size'] == run[-1]['size']:
            run.append(s)
        else:
            run = [s]
        if len(run) > len(best):
            best = list(run)
    if len(best) >= T['run_same_size'] and best[0]['size']:
        flags.append(dict(kind='same_size_run', where=[name(s) for s in best], text='%d neighbours in a row are all "%s"'
                          % (len(best), best[0]['size'])))
    if piece.get('check_readings'):
        flags += reading_flags(piece['sections'], multi)
    once = {}
    for s in shots:
        for k in s['must_see']:
            once.setdefault((s['section'], k), []).append(name(s))
    secs = [s['seconds'] for s in shots]
    total = sum(secs)
    sizes = {}
    for s in shots:
        sizes[s['size'] or 'unknown'] = sizes.get(s['size'] or 'unknown', 0) + 1
    for s in shots:
        s['name'] = name(s)
        s['share'] = round(s['seconds'] / total, 4) if total else 0.0
    whole = dict(shots=len(shots), seconds=round(total, 3), sizes=sizes, shortest=min(secs) if secs else None,
                 longest=max(secs) if secs else None, median=sorted(secs)[len(secs) // 2] if secs else None,
                 without_geometry=[s['name'] for s in shots if not s['geometry']],
                 seen_once=sorted('%s (%s)' % (k[1], v[0]) for k, v in once.items() if len(v) == 1))
    return dict(thresholds=T, shots=shots, cuts=cuts, piece=whole, flags=flags)


def reading_flags(sections, multi=False):
    """A contract may register, per shot, what the shot shows of something that only runs one way (a clock, a
    counter, a level): "readings": [{"run": name, "from": value at the first frame, "to": value at the last}].
    Inside a scene such a run must not go back from one shot to the next that shows it. One flag for each step
    back; nothing where no contract registers a reading. A run goes the way the contract declares beside its shots
    ("runs": [{"name", "order": up, down or any, "slack", "resets": [shots at which it may start again]}]), else
    the way its values go inside the shots."""
    flags = []
    for sec in sections:
        con = sec.get('contract') if isinstance(sec.get('contract'), dict) else {}
        runs = {str(r.get('name')): r for r in con.get('runs') or [] if isinstance(r, dict)}
        rows = {}
        for shot in con.get('shots') or []:
            rs = shot.get('readings') if isinstance(shot, dict) else None
            for r in rs if isinstance(rs, list) else []:     # a field of that name that holds something else (a contract written by hand) is not a reading
                if isinstance(r, dict) and all(isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool) for k in ('from', 'to')):
                    rows.setdefault(str(r.get('run')), []).append((shot, r))
        for run, got in sorted(rows.items()):
            d = runs.get(run) or {}
            order = d.get('order')
            if order not in ('up', 'down', 'any'):
                lean = sum(r['to'] - r['from'] for _, r in got) or (got[-1][1]['from'] - got[0][1]['from'])
                order = 'up' if lean > 0 else 'down' if lean < 0 else 'any'
            if order == 'any':
                continue
            sign = 1 if order == 'up' else -1
            try:
                slack = float(d.get('slack') or 0)
            except (TypeError, ValueError):
                slack = 0.0
            for shot, r in got:
                a, b = r['from'], r['to']
                if sign * (b - a) < -slack - 4 * max(math.ulp(a), math.ulp(b)):
                    where = '%s.%s' % (sec['id'], shot['id']) if multi else str(shot['id'])
                    flags.append(dict(kind='reading_back', where=[where], run=run,
                                      text='"%s" runs back inside %s from %s to %s' % (run, where, a, b)))
            for (sa, ra), (sb, rb) in zip(got, got[1:]):
                resets = d.get('resets') if isinstance(d.get('resets'), list) else []
                if sb.get('id') in resets or '%s.%s' % (sec.get('id'), sb.get('id')) in resets:
                    continue
                if sign * (rb['from'] - ra['to']) < -slack - 4 * max(math.ulp(ra['to']), math.ulp(rb['from'])):
                    where = ['%s.%s' % (sec['id'], x['id']) if multi else str(x['id']) for x in (sa, sb)]
                    flags.append(dict(kind='reading_back', where=where, run=run,
                                      text='"%s" runs back: it reads %.10g at the end of %s and %.10g at the start of %s (it only goes %s)'
                                           % (run, ra['to'], where[0], rb['from'], where[1], order)))
    return flags
