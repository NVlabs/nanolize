#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The timeline of a film: named moments that its showrunner declares, and the check of a cut against them.

A moment is one frame of one scene (the frame is counted from the scene's first frame over all its shots, so it
names a rendered picture, whatever the editor does with it). It may be pinned to a place in the film: a bar and
a beat of the music, or a film frame. It may ask for frames around it that play without a cut (`hold`), and it
may withhold other material until it has played (`not_before`). A pin is `hard` (the editor may not move it) or
`soft` (the editor may, and says why). Nothing here knows what any film is about, and nothing here reads a run
folder: the film driver hands in the cut and the rendered shots.

    {"moments": [{"name": "the door opens", "scene": "B", "frame": 96, "pin": "hard", "what": "...",
                  "at": {"bar": 9, "beat": 1}, "slack": 1, "hold": [24, 48], "not_before": ["C"]}],
     "intervals": [{"from": "the door opens", "to": "the lamp goes out", "frames": 240, "pin": "soft"}]}
"""
import math
import os
import re

PINS = ('hard', 'soft')
MOST = 40                                            # more moments than this is a shot list, not a timeline


def letter(k):
    return chr(65 + k)


def whole(x):
    if isinstance(x, bool) or float(x) != int(float(x)):
        raise ValueError('%r is not a whole number' % (x,))
    return int(float(x))


def scene_no(x, n):
    """The place of a scene in the film, from 0: from its letter ("B") or its number (2)."""
    k = ord(x.strip().upper()) - 65 if isinstance(x, str) and len(x.strip()) == 1 and x.strip().isalpha() else whole(x) - 1
    if not 0 <= k < n:
        raise ValueError('scene %r is not one of the %d scenes' % (x, n))
    return k


def place(at, grid):
    """Where a pinned moment plays: {"bar", "beat"} on the music, or {"frame"} of the film (from 1), or {"seconds"}."""
    if not isinstance(at, dict):
        raise ValueError('"at" is not an object')
    if 'bar' in at:
        if not grid or not grid.get('bars'):
            raise ValueError('a bar is named and the film has no music')
        bar, beat = whole(at['bar']), whole(at.get('beat', 1))
        if not (1 <= bar <= len(grid['bars']) and 1 <= beat <= int(grid.get('beats_per_bar') or 4)):
            raise ValueError('bar %d beat %d is not in the music' % (bar, beat))
        return dict(bar=bar, beat=beat)
    if 'frame' in at:
        f = whole(at['frame'])
    else:
        f = int(round(float(at['seconds']) * 24)) + 1
    if f < 1:
        raise ValueError('film frame %d' % f)
    return dict(frame=f)


def load(raw, scene_frames, grid=None):
    """What the showrunner wrote, made valid: (timeline or None, notes). scene_frames: the planned length of each
    scene in frames, in film order. A moment that cannot be read is dropped and named in the notes; the film is
    not stopped for it."""
    notes, moments, names = [], [], set()
    if not isinstance(raw, dict) or not isinstance(raw.get('moments'), list):
        return None, ['timeline.json has no list "moments"']
    n = len(scene_frames)
    if len(raw['moments']) > MOST:
        notes.append('%d moments are listed: only the first %d are read' % (len(raw['moments']), MOST))
    for x in raw['moments'][:MOST]:
        try:
            name = re.sub(r'\s+', ' ', str(x['name'])).strip()[:60]
            k = scene_no(x['scene'], n)
            frame = whole(x['frame']) if 'frame' in x else int(round(float(x['seconds']) * 24)) + 1
            if not name or name in names:
                raise ValueError('no name, or a name that is used twice')
            if not 1 <= frame <= scene_frames[k]:
                raise ValueError('frame %d is outside its scene (1 to %d)' % (frame, scene_frames[k]))
            pin = x.get('pin', 'soft')
            if pin not in PINS:
                raise ValueError('pin is %r, not hard or soft' % (pin,))
            m = dict(name=name, scene=letter(k), frame=frame, pin=pin, what=re.sub(r'\s+', ' ', str(x.get('what', ''))).strip()[:300],
                     slack=min(48, max(0, whole(x.get('slack', 1)))))
            if x.get('at') is not None:
                m['at'] = place(x['at'], grid)
            if x.get('hold') is not None:
                before, after = (whole(v) for v in x['hold'])
                m['hold'] = [min(max(0, before), frame - 1), min(max(0, after), scene_frames[k] - frame)]
            if x.get('not_before') is not None:
                items = [str(v).strip() for v in x['not_before']]
                for v in items:
                    scene_no(v.split('.')[0], n)                 # "C" or "C.S2": the scene must be one of the film's
                m['not_before'] = items[:12]
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as e:
            notes.append('dropped a moment that cannot be read: %s: %s' % (str(e)[:120], str(x)[:160]))
            continue
        names.add(name)
        moments.append(m)
    intervals = []
    for x in (raw.get('intervals') if isinstance(raw.get('intervals'), list) else [])[:MOST]:
        try:
            iv = dict(pin=x.get('pin', 'soft'), slack=min(48, max(0, whole(x.get('slack', 1)))), **{'from': str(x['from']).strip()[:60], 'to': str(x['to']).strip()[:60]})
            if iv['from'] not in names or iv['to'] not in names or iv['pin'] not in PINS:
                raise ValueError('it names a moment that is not declared, or its pin is not hard or soft')
            if 'frames' in x:
                iv['frames'] = whole(x['frames'])
            elif grid and grid.get('beats'):
                iv['beats'] = float(x['beats'])
            else:
                raise ValueError('it is counted in beats and the film has no music')
            if iv.get('frames', 1) < 1 or iv.get('beats', 1) <= 0:
                raise ValueError('its length is not positive')
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as e:
            notes.append('dropped an interval that cannot be read: %s: %s' % (str(e)[:120], str(x)[:160]))
            continue
        intervals.append(iv)
    if not moments:
        return None, notes + ['no moment of the timeline could be read']
    start, k = {}, 0                                 # where each moment plays when the scenes play whole and in order
    for i, f in enumerate(scene_frames):
        start[letter(i)] = k
        k += f
    for m in moments:
        m['planned'] = start[m['scene']] + m['frame']
    if [m['planned'] for m in moments] != sorted(m['planned'] for m in moments):
        notes.append('the moments were not listed in the order of the film: they are read in the order of the scenes')
        moments.sort(key=lambda m: m['planned'])
    return dict(moments=moments, intervals=intervals), notes


def sound_offsets(shots, groups):
    """The frame at which each shot's sound begins in its scene's track. The track was written against the whole
    contract, so a shot that never reached the farm still takes its time: the shots after it keep their place.
    A rendered shot the contract does not name (it should not happen) follows the rendered ones before it."""
    offs, off = {}, 0
    for s in shots:
        offs.setdefault(s['id'], off)
        try:
            off += max(0, int(s.get('frames') or 0))
        except (TypeError, ValueError):
            pass
    seen = 0
    for g in groups:
        offs.setdefault(g['sid'], seen)
        seen = max(seen, offs[g['sid']]) + int(g['frames'])
    return offs


def frame_of(c, f):
    return os.path.join(c['dir'], '%04d.png' % (c['base'] + f))


def scene_of(c):
    return c.get('letter') or str(c['id']).split('.')[0]


def runs_of(parts, clips):
    """Where the pictures play. parts: the cut, [{clip, from, to}] in film order; clips: the rendered shots, each
    with `id`, `frames` and `offset` (the frames of its scene before it). Returns (pieces, runs, frames): a piece
    per part, and runs, in which parts that continue each other in their scene are one stretch. Each is a dict:
    scene, a and b (first and last frame of the scene), at (the film frame, from 1, at which a plays)."""
    by = {c['id']: c for c in clips}
    pieces, runs, k = [], [], 0
    for p in parts:
        c, n = by.get(p['clip']), p['to'] - p['from'] + 1
        if c is not None and n > 0:
            lo, hi = max(p['from'], 1), min(p['to'], c['frames'])      # extra frames before and after a shot show no moment
            if hi >= lo:
                a, at = c.get('offset', 0) + lo, k + 1 + (lo - p['from'])
                piece = dict(scene=scene_of(c), clip=c['id'], a=a, b=a + hi - lo, at=at)
                pieces.append(piece)
                last = runs[-1] if runs else None
                if last and last['scene'] == piece['scene'] and last['b'] + 1 == a and last['at'] + last['b'] - last['a'] + 1 == at:
                    last['b'] = piece['b']
                else:
                    runs.append(dict(piece))
        k += max(0, n)
    return pieces, runs, k


def check(tl, parts, clips, when=None, reasons=None, beat_frames=None):
    """A cut against the timeline. when(at) gives the film frame (from 1) of a pinned place, or None when it cannot
    be told; reasons: what the editor wrote under "moved" ({name: why}). Returns dict(ok, problems, moved, moments,
    intervals): `problems` are what makes the cut invalid (a hard pin broken, or a soft one moved without a
    reason), `moved` the soft pins that moved with one."""
    moments = (tl or {}).get('moments') or []
    pieces, runs, total = runs_of(parts, clips)
    reasons = reasons if isinstance(reasons, dict) else {}
    rows, where, run_of = [], {}, {}
    for m in moments:
        row = dict(name=m['name'], pin=m['pin'], scene=m['scene'], frame=m['frame'], plays=None, expected=None, problems=[])
        got = [(r['at'] + m['frame'] - r['a'], r) for r in runs if r['scene'] == m['scene'] and r['a'] <= m['frame'] <= r['b']]
        if not got:
            row['problems'].append('missing: frame %d of scene %s is not in the cut' % (m['frame'], m['scene']))
        else:
            f, r = got[0]
            row['plays'], where[m['name']], run_of[m['name']] = f, f, r
            if len(got) > 1:
                row['problems'].append('duplicated: it plays %d times (film frames %s)' % (len(got), ', '.join(str(g[0]) for g in got)))
            if m.get('at') and when:
                row['expected'] = when(m['at'])
                if row['expected'] is not None and abs(f - row['expected']) > m['slack']:
                    row['problems'].append('moved: it plays at film frame %d and is pinned to %d (%s)' % (
                        f, row['expected'], ', '.join('%s %s' % kv for kv in m['at'].items())))
            if m.get('hold') and (r['a'] > m['frame'] - m['hold'][0] or r['b'] < m['frame'] + m['hold'][1]):
                row['problems'].append('cut inside its hold: %d frames before it and %d after it must play uncut, the cut gives %d and %d' % (
                    m['hold'][0], m['hold'][1], m['frame'] - r['a'], r['b'] - m['frame']))
        rows.append(row)
    for j, m in enumerate(moments):                  # the order in which the moments were declared is the order they play in
        if m['name'] not in where:
            continue
        for i, o in enumerate(moments):
            if i == j or o['name'] not in where or not (m['pin'] == 'soft' or o['pin'] == 'hard'):
                continue
            if (i < j and where[o['name']] > where[m['name']]) or (i > j and where[o['name']] < where[m['name']]):
                rows[j]['problems'].append('moved: it plays %s "%s"' % ('before' if i < j else 'after', o['name']))
                break
    for j, m in enumerate(moments):                  # material that is withheld until this moment has played
        if not m.get('not_before') or m['name'] not in where:
            continue
        own = run_of[m['name']]
        end = own['at'] + own['b'] - own['a']
        for item in m['not_before']:
            for p in pieces:
                if (p['clip'] == item or p['scene'] == item) and p['at'] < where[m['name']] and not (own['at'] <= p['at'] <= end):
                    rows[j]['problems'].append('early: %s is seen at film frame %d, before this moment (film frame %d)' % (p['clip'], p['at'], where[m['name']]))
                    break
    spans = []
    for iv in (tl or {}).get('intervals') or []:
        want = iv['frames'] if 'frames' in iv else (int(round(iv['beats'] * beat_frames)) if beat_frames else None)
        row = dict(iv, want=want, got=None, problems=[])
        if iv['from'] in where and iv['to'] in where:
            row['got'] = where[iv['to']] - where[iv['from']]
            if want is not None and abs(row['got'] - want) > iv['slack']:
                row['problems'].append('moved: from "%s" to "%s" is %d frames, declared %d' % (iv['from'], iv['to'], row['got'], want))
        else:
            row['problems'].append('missing: one of its two moments is not in the cut')
        spans.append(row)
    problems, moved = [], []
    for row, label in [(r, '"%s"' % r['name']) for r in rows] + [(r, 'the interval "%s" to "%s"' % (r['from'], r['to'])) for r in spans]:
        if not row['problems']:
            continue
        keys = [row['name']] if 'name' in row else [row['to'], row['from']]        # an interval: under either of its moments
        why = re.sub(r'\s+', ' ', str(next((reasons[k] for k in keys if reasons.get(k)), ''))).strip()
        if row['pin'] == 'soft' and len(why) >= 8:
            row['reason'] = why[:300]
            moved.append('%s: %s. The editor: %s' % (label, '; '.join(row['problems']), row['reason']))
        elif row['pin'] == 'soft':
            problems.append('%s (a soft pin, moved without a reason under "moved"): %s' % (label, '; '.join(row['problems'])))
        else:
            problems.append('%s (a hard pin): %s' % (label, '; '.join(row['problems'])))
    return dict(ok=not problems, problems=problems, moved=moved, moments=rows, intervals=spans, frames=total)


def clip_of(m, clips):
    """The rendered shot that holds a moment and the frame in that shot, or (None, None)."""
    for c in clips:
        if scene_of(c) == m['scene'] and c.get('offset', 0) < m['frame'] <= c.get('offset', 0) + c['frames']:
            return c['id'], m['frame'] - c.get('offset', 0)
    return None, None


def said(at):
    return 'bar %d beat %d of the music' % (at['bar'], at['beat']) if 'bar' in at else 'film frame %d' % at['frame']


def for_scene(tl, scene):
    """The moments of one scene, for its team: text to put under the scene's description ('' when it has none)."""
    mine = [m for m in (tl or {}).get('moments') or [] if m['scene'] == scene]
    if not mine:
        return ''
    L = ['', '', 'The film has a timeline, and these moments of it happen in this scene. A frame is counted from the scene\'s first '
         'frame over all its shots in order (frame 1 is the first frame of the first shot; 24 frames are one second). Plan the shots '
         'so that each moment happens at exactly its frame, inside a shot and not on a cut between two of them, and say in the '
         'contract of that shot which frame of the shot it is:', '']
    for m in mine:
        L.append('- frame %d (%.2f s into the scene): "%s"%s%s%s' % (
            m['frame'], (m['frame'] - 1) / 24.0, m['name'], (': ' + m['what']) if m['what'] else '',
            '. The %d frames before it and the %d after it play uncut: keep them in one shot' % tuple(m['hold']) if m.get('hold') else '',
            '. The film pins it to %s: the editor cannot move it, so it cannot be late or early in your shot' % said(m['at'])
            if m.get('at') and m['pin'] == 'hard' else ''))
    return '\n'.join(L)


def for_editor(tl, clips, when=None):
    """TIMELINE.md for the editor: every moment with the shot and frame that holds it and what binds it."""
    L = ['# The timeline of the film', '', 'The showrunner declared these moments. Each is one frame of one rendered shot. `edit.json` is checked against '
         'this table by a program before it is accepted.', '',
         '| moment | pin | shot and frame | must play at | uncut around it | withheld until it has played |', '|---|---|---|---|---|---|']
    for m in (tl or {}).get('moments') or []:
        cid, f = clip_of(m, clips)
        exp = when(m['at']) if (m.get('at') and when) else None
        L.append('| %s%s | %s | %s | %s | %s | %s |' % (
            m['name'], (': ' + m['what'][:120]) if m['what'] else '', m['pin'],
            '`%s` frame %d' % (cid, f) if cid else 'scene %s frame %d (its shot was not rendered)' % (m['scene'], m['frame']),
            ('%s%s, within %d frame%s' % (said(m['at']), (' = film frame %d' % exp) if exp and 'bar' in m['at'] else '', m['slack'], '' if m['slack'] == 1 else 's'))
            if m.get('at') else 'in this order',
            '%d frames before, %d after' % tuple(m['hold']) if m.get('hold') else '', ', '.join('`%s`' % v for v in m.get('not_before', []))))
    for iv in (tl or {}).get('intervals') or []:
        L.append('')
        L.append('From "%s" to "%s": %s (%s, within %d frames).' % (iv['from'], iv['to'], '%d frames' % iv['frames'] if 'frames' in iv else '%g beats' % iv['beats'],
                                                                 iv['pin'], iv['slack']))
    L += ['', 'The moments play in the order of the table. "Film frame" counts from 1: the film frame of a moment is the number of frames '
          'that play before its shot begins, plus its frame in the part of the shot you use (frame minus `from`, plus 1).', '']
    return '\n'.join(L)


# ---------------------------------------------------------------- readings that run
#
# Something a shot shows that only runs one way while the story goes on (a clock, a counter, a level, the height of
# the sun) is a reading of a run. A shot registers what it shows in its contract:
#
#     "readings": [{"run": "wall clock", "from": 2130.0, "to": 2135.0, "shows": "0:35:30"}]
#
# `from` and `to` are the value at the shot's first and last frame, as numbers; between them the value is taken to
# go evenly. A run may be declared (by the showrunner in timeline.json, beside the moments; by a lead in a
# contract; by a config):
#
#     "runs": [{"name": "wall clock", "order": "up", "unit": "s", "what": "...", "slack": 0, "resets": ["C", "D.S2"]}]
#
# `order` is "up" (it never goes back), "down" (it never goes forward) or "any" (free: nothing is checked); a run
# nobody declared goes the way its own readings go. `resets` names where it may start again. A run the film
# declares is one run through all its scenes; a run only a scene's contract names is that scene's own.
# (`runs_of` above is older and means something else: the stretches of a cut that play on without a break.)

ORDERS = ('up', 'down', 'any')


def run_name(x):
    return re.sub(r'\s+', ' ', str(x)).strip().lower()[:40]


def number(x):
    if isinstance(x, (bool, str)) or x is None:
        raise ValueError('%r is not a number' % (x,))
    v = float(x)
    if v != v or v in (float('inf'), float('-inf')):
        raise ValueError('%r is not a number' % (x,))
    return v


def load_runs(raw, n=None):
    """The runs somebody declared, made valid: (list, notes). raw: the list, or an object with a list "runs". n: the
    number of scenes of a film, when the place a run may reset at is a scene ("C") or a shot of one ("C.S2"); in a
    scene (n is None) it is a shot ("S2"). What cannot be read is dropped and named in the notes."""
    items = raw.get('runs') if isinstance(raw, dict) else raw
    out, notes, names = [], [], set()
    if not isinstance(items, list):
        return [], []
    for x in items:
        try:
            name = run_name(x['name'])
            if not name or name in names:
                raise ValueError('no name, or a name that is used twice')
            order = str(x.get('order', 'up')).strip().lower()
            if order not in ORDERS:
                raise ValueError('order is %r, not up, down or any' % (x.get('order'),))
            r = dict(name=name, order=order, unit=re.sub(r'\s+', ' ', str(x.get('unit', ''))).strip()[:20],
                     what=re.sub(r'\s+', ' ', str(x.get('what', ''))).strip()[:200], slack=max(0.0, number(x.get('slack', 0))))
            resets = []
            for v in (x.get('resets') if isinstance(x.get('resets'), list) else []):
                v = str(v).strip().upper()
                if n is not None:
                    scene_no(v.split('.')[0], n)             # "C" or "C.S2": the scene must be one of the film's
                if v:
                    resets.append(v)
            if resets:
                r['resets'] = resets
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as e:
            notes.append('dropped a run that cannot be read: %s: %s' % (str(e)[:120], str(x)[:160]))
            continue
        names.add(name)
        out.append(r)
    return out, notes


def shot_readings(raw):
    """What one shot registers under "readings", made valid: (list, notes). A reading has a run and its value at the
    shot's first frame (`from`); `to`, the value at its last frame, is `from` when it is not given (the thing stands
    still in this shot). A reading that names a `channel` of the scene's data may leave both out: its values are
    read from the data. One reading of a run per shot."""
    out, notes, names = [], [], set()
    if not isinstance(raw, list):
        return [], []
    for x in raw:
        try:
            name = run_name(x['run'])
            if not name or name in names:
                raise ValueError('no run, or a run that this shot registers twice')
            r = dict(run=name)
            if x.get('channel') is not None:
                r['channel'] = str(x['channel']).strip()[:60]
            if x.get('from') is not None or 'channel' not in r:
                r['from'] = number(x['from'])
                r['to'] = number(x['to']) if x.get('to') is not None else r['from']
            if x.get('shows') is not None and str(x['shows']).strip():
                r['shows'] = re.sub(r'\s+', ' ', str(x['shows'])).strip()[:60]
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as e:
            notes.append('dropped a reading that cannot be read: %s: %s' % (str(e)[:120], str(x)[:160]))
            continue
        names.add(name)
        out.append(r)
    return out, notes


def value_at(r, f, frames):
    """What a reading shows at frame f of its shot: `from` at frame 1, `to` at the last frame, evenly between; the
    frames a cut may add before the first and after the last one go on in the same way. A reading bound to
    data uses that frame's sample instead."""
    n = max(1, int(frames))
    if 'samples' in r:
        values = r['samples']
        i = (len(values) - n) // 2 + f - 1
        if not 0 <= i < len(values) or values[i] is None:
            raise ValueError('channel %s has no sample at frame %d' % (r['channel'], f))
        return values[i]
    if n == 1 or r['to'] == r['from']:
        return r['from']
    return r['from'] + (r['to'] - r['from']) * (f - 1) / float(n - 1)


def told(v, unit=''):
    text = '%.10g' % v
    if float(text) != v and abs(v) >= 1e9:
        text = str(v)
    return text + ((' ' + unit) if unit else '')


def carriers(clips, runs=None):
    """The shots that carry each run, in the order of the plan: {(scope, name): [(place in the plan, clip, reading)]}.
    scope is '' for a run the film declares (one run through all scenes), else the scene of the shot. A reading
    without values (bound to data that is not there) carries nothing."""
    film = {r['name'] for r in runs or []}
    out = {}
    for i, c in enumerate(clips):
        for r in c.get('readings') or []:
            if 'from' in r:
                out.setdefault(('' if r['run'] in film else scene_of(c), r['run']), []).append((i, c, r))
    return out


def run_of(scope, name, rows, declared):
    """What is declared of a run: by the film (scope ''), or, for a scene's own run, by its contract, which the
    readings of its shots carry (`order`, `slack`, `unit`). None for a run nobody declared."""
    if not scope:
        return declared.get(name)
    r = next((r for _, _, r in rows if r.get('order') in ORDERS), None)
    return dict(name=name, order=r['order'], slack=float(r.get('slack') or 0.0), unit=str(r.get('unit') or '')) if r else None


def order_of(declared, rows):
    """The way a run goes: as declared, else as its readings show ("up" when they climb inside their shots, else
    by where the last shot stands against the first), None when they do not say."""
    if declared:
        return declared['order']
    inside = sum(r['to'] - r['from'] for _, _, r in rows)
    across = rows[-1][2]['from'] - rows[0][2]['from'] if rows else 0
    d = inside or across
    return 'up' if d > 0 else 'down' if d < 0 else None


def check_readings(parts, clips, runs=None):
    """Does a cut play a run backwards? parts: the cut, [{clip, from, to}] in film order; clips: the rendered shots in
    the order of the plan, each with `id`, `frames` and, where it shows one, `readings`; runs: what the film declares.
    Returns dict(ok, problems, planned, runs).

    Two parts that follow each other among those that show a run are compared: what the first shows at its last
    frame, what the second shows at its first. Where the second stands behind the first (by more than the run's
    slack) the run goes back. The check also covers each part itself. A reset permits a jump into a part.
    The plan review uses the same comparisons on the full shots in plan order. Its warnings never grant an
    exception to an edit, which may have trimmed or extended the shots."""
    by = {c['id']: (i, c) for i, c in enumerate(clips)}
    declared = {r['name']: r for r in runs or []}
    problems, planned, rows = [], [], []
    for (scope, name), plan in sorted(carriers(clips, runs).items()):
        run = run_of(scope, name, plan, declared)
        order = order_of(run, plan)
        rows.append(dict(name=name, scene=scope or None, order=order, shots=[c['id'] for _, c, _ in plan]))
        if order not in ('up', 'down'):
            continue
        sign = 1 if order == 'up' else -1
        slack, unit = (run or {}).get('slack', 0.0), (run or {}).get('unit', '')
        resets = set((run or {}).get('resets') or [])
        reading = {c['id']: r for _, c, r in plan}
        last, begun = None, set()                    # begun: the places at which the run has started again in this cut (each lets it do so once)
        for k, p in enumerate(parts):
            if p['clip'] not in reading or p['clip'] not in by:
                continue
            i, c = by[p['clip']]
            r = reading[p['clip']]
            a, b = p['from'], p['to']
            first = value_at(r, a, c['frames'])
            for f in (range(a + 1, b + 1) if 'samples' in r else (b,)):
                end = value_at(r, f, c['frames'])
                if sign * (end - first) < -slack - 4 * max(math.ulp(first), math.ulp(end)):
                    what = '"%s" runs back inside `%s`: %s at frame %d to %s at frame %d' % (
                        name, c['id'], told(first, unit), a, told(end, unit), f)
                    problems.append(what)
                    planned.append(dict(run=name, part=k + 1, clip=c['id'], frame=f, reads=end, after=c['id'],
                                        after_frame=a, after_reads=first, text=what))
                    break
                if sign * (end - first) > 0:
                    a, first = f, end
            if last is not None:
                j, lc, lr, lp, lk = last
                was, now = value_at(lr, lp['to'], lc['frames']), value_at(r, p['from'], c['frames'])
                place = c['id'] if lc['id'] != c['id'] and (c['id'].upper() in resets or r.get('reset') is True) else \
                    scene_of(c) if scene_of(c).upper() in resets and scene_of(lc) != scene_of(c) else None
                back = sign * (now - was) < -slack - 4 * max(math.ulp(was), math.ulp(now))
                if back and place is not None and place not in begun:
                    begun.add(place)                 # the run starts again here, as declared; a cut that comes back to this place later does not start it again
                elif back:
                    shows = (' ("%s")' % r['shows']) if r.get('shows') and p['from'] == 1 else ''
                    what = '"%s" runs back: `%s` reads %s%s at its frame %d and plays after `%s`, which had reached %s at its frame %d' % (
                        name, c['id'], told(now, unit), shows, p['from'], lc['id'], told(was, unit), lp['to'])
                    row = dict(run=name, part=k + 1, clip=c['id'], frame=p['from'], reads=now, after=lc['id'], after_frame=lp['to'], after_reads=was)
                    if (i, p['from']) < (j, lp['to']):
                        problems.append(what + ('; in the plan `%s` comes before `%s`' % (c['id'], lc['id']) if i != j else '; these are earlier frames of the '
                                                'same shot') + ': a later reading may not play before an earlier one')
                    else:
                        problems.append(what)
                        planned.append(dict(row, text=what))
            last = (i, c, r, p, k)
    return dict(ok=not problems, problems=problems, planned=planned, runs=rows)


def plan_readings(clips, runs=None):
    """The steps back that the plan itself has: the shots whole, in their order. [text]"""
    whole = [{'clip': c['id'], 'from': 1, 'to': c['frames']} for c in clips]
    return [x['text'] for x in check_readings(whole, clips, runs)['planned']]


def readings_for_editor(clips, runs=None):
    """The part of the editor's list of shots on readings that run: lines of text, [] when no shot shows one."""
    plan = carriers(clips, runs)
    if not plan:
        return []
    declared = {r['name']: r for r in runs or []}
    L = ['', '## Readings that run', '',
         'These shots show something that only runs one way. The numbers are what it reads at the first and at the last frame of '
         'the shot. Values follow the named data channel, or move evenly through the shot and its spare frames. A run may not go '
         'back: a part that shows a later reading may not play before a part that shows an earlier one. `edit.json` is '
         'checked for this by a program before it is accepted.', '',
         '| run | goes | clip | first frame | last frame | a viewer reads |', '|---|---|---|---|---|---|']
    for (scope, name), rows in sorted(plan.items()):
        run = run_of(scope, name, rows, declared)
        order = order_of(run, rows)
        unit = (run or {}).get('unit', '')
        goes = {'up': 'up only', 'down': 'down only', 'any': 'either way (free: not checked)', None: 'not told (not checked)'}[order]
        goes += ', through the whole film' if not scope else ', inside scene %s' % scope
        if (run or {}).get('slack'):
            goes += ', slack ' + told(run['slack'], unit)
        if (run or {}).get('resets'):
            goes += '; it may start again at ' + ', '.join('`%s`' % v for v in run['resets'])
        for _, c, r in rows:
            label = name + (' (channel %s)' % r['channel'] if r.get('channel') else '')
            L.append('| %s%s | %s | `%s` | %s | %s | %s |' % (label, (': ' + run['what'][:100]) if run and run.get('what') else '', goes, c['id'],
                                                          told(r['from'], unit), told(r['to'], unit), r.get('shows', '')))
    back = plan_readings(clips, runs)
    if back:
        L += ['', 'In the order of the plan itself:', ''] + ['- ' + b for b in back] + [
            '', 'Trim, reorder or omit material so that these readings never run back in your cut.']
    return L
