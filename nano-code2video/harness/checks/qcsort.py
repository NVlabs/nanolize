# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the quality check found, set against what the scene planned (config `qc_act`; qcact.py calls this).

The kit (kit/qc) reports whatever leaves the course of a shot: a frame that flashes, a level that steps and stays,
a sound that jumps. Much of that is the film itself: a lamp goes out, a door slams, a signal blinks. This module
holds the rules that tell the two apart and nothing else. It reads no file of a run and asks nobody; the standard
library is all it needs.

    planned(contract, ...)     the planned moments of every shot, from its contract (`events`, the ends of the
                               `window` of its `targets`, `cuts`, `hold`), from the film's timeline and from the
                               events of the scene's data (`events.jsonl`)
    sort(findings, moments)    every finding gets `verdict` "explained" (with `rule` and the `event` that explains
                               it) or "unexplained" (with `near`, the closest planned moment if one is close, for
                               whoever looks next), and `class`: render, content, sound or delivery
    tally(findings)            the counts a result carries
    dark_plan(contract)        `dark` on each shot whose events plan a dark passage: what the lock and the farm read
    mirror(findings, gap)      two flashes that mirror each other across two neighbouring pictures, made the one
                               step they are (for a preview that has every k-th frame: see there)

A planned moment `shows` something, and that decides what it explains:

    switch    something changes and stays changed (the default of every event): a level that steps
    flash     something lights up and is gone again: a flash, a flash of colour, a step
    flicker   something keeps changing for a while (give the event a `span`): flicker and steps at an interval
              inside the span; single flashes and steps too while the span is short (LONG frames at most). In a
              longer one a single flash or step is explained only where the flicker begins or ends: a span over
              a whole take would otherwise explain every pop inside it
    impact    something hits: a flash, a step, one frame that is softer or sharper than its neighbours
    cut       the picture is cut inside the shot: any jump of the picture
    hold      the picture stands still on purpose: repeated frames, a held picture
    silence   the sound stops on purpose: a gap in the sound
    dark      the picture goes black on purpose (read from the words beside whatever else the event shows, or
              said): black frames that begin at the moment, or that lie inside its span

Whoever writes the contract may say it (`"shows": "flash"`, or a list); otherwise it is read from the words of
`what` (WORDS below), and an event whose words say nothing is a switch. Not so an event of the scene's data: a
simulation writes hundreds of them, and a switch at each would explain every level that steps anywhere near one.
Such an event explains a finding only when it says what it shows (`"shows"`) or its words do; one that says
neither is only named as the closest moment beside a finding. A jump of the sound level is explained by any
planned moment (things that happen are heard) unless the event says `"sound": false`, and by a cut; by an event
of the data only when it shows something or says `"sound": true`.

A finding is explained when a moment that fits lies within `margin` frames of it (default 2; an event's own `slack`
is added). One moment explains one place in time for each kind of finding: the closest one. A second finding of the
same kind at other frames beside the same event is not the event (a lamp goes out once), except inside the span of
a moment that lasts. Findings that the render itself explains are never set against a plan: a frame that is
missing, unreadable or of the wrong size (class render; a black frame is set against the moments that show
`dark` and against nothing else); nor is what only the delivery can repair (the master, the length of the sound:
class delivery).

A part does not explain the whole. The check gathers flashes of one place, and steps at an interval, into one finding
that may reach over the whole shot; it says where each of them is (`at`). Each is set against the plan on its own: what
the plan explains leaves the finding, and the rest stays open under its own frames (`planned` lists what left it).
A flicker that is planned at one frame does not say how long it lasts (a moment of the film's timeline cannot): it
explains the passage it lies in, places at most a second (LONG) apart, and no other. Where a gathered finding longer
than a second does not say where all of its members are, a plan has to cover all of its frames, as for a held picture.
And a cut explains that the sound changes there, not that it is gone: a level that falls to
digital silence at a cut asks for a planned `silence`.

A finding is set only against the moments near it (bisect over the shot's moments), so a scene
with twenty thousand events is sorted as fast as one with twenty.

Nothing here knows what any film is about.
"""
import bisect
import math
import re

MARGIN = 2
NEAR = 12                # frames within which the closest planned moment is named beside an unexplained finding
LONG = 24                # frames: a flickering passage longer than this explains a single flash or step only at its ends; flashes
                         # further apart than this are two passages
GATHERED = dict(flicker=('flicker', 'flash', 'colour_flash'), periodic_step=('periodic_step', 'step'))      # what a finding of several places is made of
SILENCE = -70.0          # dBFS: nothing sounds under this (`silence_dbfs` of kit/qc)
SHOWS = ('switch', 'flash', 'flicker', 'impact', 'cut', 'hold', 'silence', 'dark')
FITS = dict(
    switch=('step',),
    flash=('flash', 'colour_flash', 'step'),
    flicker=('flicker', 'periodic_step', 'flash', 'colour_flash', 'step'),
    impact=('flash', 'colour_flash', 'step', 'soft_frame', 'sharp_frame'),
    cut=('step', 'flash', 'colour_flash', 'soft_frame', 'sharp_frame'),
    hold=('hold', 'repeated_frame', 'still_shot'),
    silence=('sound_gap', 'sound_jump'),
    dark=('black_frame',),
)
WORDS = dict(
    flash=r'\b(flash(es)?|blinks?|strobes?|sparks?|lightning|glints?|flares?|pulses?|pops?)\b',
    flicker=r'\b(flicker\w*|strob\w+|blinking|pulsing|flashing|sputter\w*|sparking|repeats|keeps? (flashing|blinking))\b',
    impact=r'\b(impacts?|hits?|strikes?|slams?|lands?|crash\w*|collid\w+|explo\w+|bangs?|shatter\w*|touch(es)? ?down|bounces?|bursts?)\b',
    cut=r'\b((smash|jump|hard|match) cut|cuts? to|whip pan)\b',
    hold=r'\b(freez\w+|frozen|holds? still|stands? still|stops? dead|pauses?)\b',
    silence=r'\b(silence|falls? silent|goes? silent|mutes?|sound (stops|cuts out|drops out))\b',
    dark=r'\b(go(es)? dark|go(es)? black|black ?outs?|fades? to black|cuts? to black|lights? go(es)? out|in (the |total |complete )?darkness)\b',
)
RENDER = ('missing_frame', 'unreadable_frame', 'frame_size', 'black_frame')
SOUND = ('sound_jump', 'sound_gap')
PICTURE = ('flash', 'colour_flash', 'flicker', 'step', 'periodic_step', 'soft_frame', 'sharp_frame', 'repeated_frame', 'hold', 'still_shot')


def shows_of(event, default=('switch',)):
    """What a planned event shows: its own `shows` when it names kinds of SHOWS, else what its words say, else
    `default` (a switch; nothing for an event of the scene's data). Words that say the picture goes black add
    `dark` to that: the lights that go out are a switch and a dark passage."""
    said = event.get('shows')
    said = [said] if isinstance(said, str) else said if isinstance(said, list) else []
    said = [s for s in said if s in SHOWS]
    if said:
        return said
    text = ' '.join(str(event.get(k) or '') for k in ('what', 'kind')).lower()
    return ([k for k in SHOWS if k in WORDS and k != 'dark' and re.search(WORDS[k], text)] or list(default)) + (['dark'] if re.search(WORDS['dark'], text) else [])


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _moment(shot, frame, what, shows, source, last=None, slack=0, sound=True, name=None):
    return dict(shot=shot, frame=int(frame), last=int(last if last is not None else frame), what=' '.join(str(what).split())[:200],
                shows=list(shows), source=source, slack=int(slack), sound=bool(sound), **({'id': str(name)} if name else {}))


def events_of(shot):
    """The readable `events` of one shot of a contract, as moments. An entry that cannot be read is left out."""
    out, n = [], int(shot.get('frames') or 0)
    for e in shot.get('events') if isinstance(shot.get('events'), list) else []:
        if not (isinstance(e, dict) and isinstance(e.get('what'), str) and e['what'].strip() and _whole(e.get('frame')) and 1 <= e['frame'] <= max(n, 1)):
            continue
        a = b = e['frame']
        span = e.get('span')
        if isinstance(span, list) and len(span) == 2 and all(_whole(x) for x in span) and 1 <= span[0] <= span[1]:
            a, b = min(a, span[0]), max(b, span[1])
        out.append(_moment(shot['id'], a, e['what'], shows_of(e), 'event', last=b, slack=e['slack'] if _whole(e.get('slack')) and e['slack'] >= 0 else 0,
                           sound=e.get('sound') is not False, name=e.get('id') if isinstance(e.get('id'), str) else None))
    return out


def planned(contract, timeline=None, letter=None, data=None, fps=None):
    """{shot id: [moment, ...]} for a scene. contract: contracts.json of the scene. timeline: the film's timeline
    (timeline.py) and `letter`, the scene's letter in it. data: the scene's data events ([{"t": seconds on the
    scene's clock, "kind": word, ...}], events.jsonl). A moment: shot, frame and last (frames of the shot, from
    1), what, shows, source (event, target, cut, hold, timeline, data), slack, sound."""
    out, first = {}, 0
    fps = float(fps or (contract or {}).get('fps') or 24)
    for s in (contract or {}).get('shots') or []:
        if not isinstance(s, dict) or not s.get('id'):
            continue
        sid, n = s['id'], int(s.get('frames') or 0)
        ms = events_of(s)
        for t in s.get('targets') if isinstance(s.get('targets'), list) else []:
            w = t.get('window') if isinstance(t, dict) else None
            if isinstance(w, list) and len(w) == 2 and all(_whole(x) for x in w):
                name = t.get('what') or t.get('part') or 'a named thing'
                if w[0] > 1:
                    ms.append(_moment(sid, w[0], '%s comes to matter' % name, ['switch'], 'target', sound=False))
                if w[1] < n:
                    ms.append(_moment(sid, w[1], '%s stops to matter' % name, ['switch'], 'target', sound=False))
        for c in s.get('cuts') if isinstance(s.get('cuts'), list) else []:
            if _whole(c) and 1 < c <= n:
                ms.append(_moment(sid, c - 1, 'a planned cut inside the shot', ['cut'], 'cut', last=c))
        if s.get('hold') is True:
            ms.append(_moment(sid, 1, 'the shot is a planned still moment', ['hold'], 'hold', last=max(n, 1)))
        for m in (timeline or {}).get('moments') or [] if letter else []:
            if isinstance(m, dict) and str(m.get('scene')) == str(letter) and _whole(m.get('frame')) and first < m['frame'] <= first + n:
                ms.append(_moment(sid, m['frame'] - first, m.get('what') or m.get('name') or 'a moment of the timeline', shows_of(m), 'timeline',
                                  slack=m['slack'] if _whole(m.get('slack')) else 0, name=m.get('name')))
        for e in data or []:
            try:
                # A step belongs to the frame interval that contains it. In particular the last
                # sub-frame step must not jump into the next shot or fall off the end of the film.
                f = math.floor(float(e['t']) * fps) + 1
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if first < f <= first + n:
                shows = shows_of(e, default=())       # a program wrote it: it explains what it says it shows, and nothing by default
                ms.append(_moment(sid, f - first, '%s (the scene\'s data)' % (e.get('what') or e.get('kind') or 'an event'), shows, 'data',
                                  sound=e.get('sound') is True or bool(shows) and e.get('sound') is not False))
        out[sid] = sorted(ms, key=lambda m: (m['frame'], m['last']))
        first += n
    return out


def klass(kind):
    """Who can repair a finding of this kind: render (the frame is rendered again), content (the shot's author),
    sound (the scene's sound), delivery (the cut, the mix or the master)."""
    if kind in RENDER:
        return 'render'
    if kind in SOUND:
        return 'sound'
    if kind in PICTURE:
        return 'content'
    return 'delivery'


def span_of(f):
    """The frames of the shot a finding covers, as (first, last); None when it names none."""
    v = f.get('shot_frames')
    if isinstance(v, (list, tuple)) and len(v) == 2:
        try:
            return float(v[0]), float(v[1])
        except (TypeError, ValueError):
            return None
    return None


def distance(span, m):
    return max(0.0, span[0] - m['last'], m['frame'] - span[1])


def places(f, span):
    """The frames of the shot at which the members of a gathered finding are, first to last; [] when it does not say, or
    lists only a part of them. The kit counts them in the pictures of its pass, as it counts `frames`."""
    at, m, pass_ = f.get('at'), f.get('measure') or {}, f.get('frames') or [None]
    try:
        every = int(f.get('every') or 1)            # a preview of every k-th frame: its pictures are k frames apart
        got = sorted(span[0] + (float(t) - float(pass_[0])) * every for t in at)
        return got if len(got) >= int(m.get('events') or m.get('flashes') or 1) else []
    except (TypeError, ValueError):
        return []


def _set_apart(f, at, index, margin, taken):
    """Set each member of a gathered finding against the plan. Returns ([the members nothing explains], [(member,
    moment, how far, rule)]). A moment explains one member, the closest, as it explains one finding of a kind, also when
    it lasts: one door that takes its time to open is no reason for ten flashes. One that shows a flicker explains all
    beside it; planned at a single frame it does so in one finding of a kind, like any other moment. index: (the shot's
    moments, their first frames, the longest reach)."""
    (ms, starts, reach), passages, asks, said = index, [], [], {}
    for t in at:
        if passages and t - passages[-1][-1] <= LONG:
            passages[-1].append(t)
        else:
            passages.append([t])
    for some, whole in [(p, True) for p in passages] + [([t], False) for t in at]:
        for i in range(bisect.bisect_left(starts, some[0] - margin - reach), bisect.bisect_right(starts, some[-1] + margin + reach)):
            m = ms[i]
            d = distance((some[0], some[-1]), m)
            if d <= margin + m['slack']:            # a flicker planned at one frame is asked about a passage, all others about one member
                asks += [(s != 'flicker', d, some[0], i, m, s, some) for s in m['shows'] if set(GATHERED[f['kind']]) & set(FITS[s])
                         and whole == (s == 'flicker' and m['last'] == m['frame'])]
    for other, _, _, i, m, rule, some in sorted(asks, key=lambda x: x[:4]):      # first what is planned as a flicker, also where its words say `flash` too (a strobe)
        new, own = [t for t in some if t not in said], (some[0], some[0]) if other else (at[0], at[-1])
        if new and (not other and m['last'] > m['frame'] or taken.setdefault((f.get('shot'), i, f['kind']), own) == own):
            said.update({t: (t, m, distance((t, t), m), rule) for t in new})
    return [t for t in at if t not in said], [said[t] for t in sorted(said)]


def _keep(f, span, rest, said):
    """The finding with only the members left that nothing explains, under their own frames."""
    first, last = rest[0], rest[-1]
    moved, every = (first - span[0], last - span[1]), int(f.get('every') or 1)

    def shift(name, by):
        return re.sub(r'\d+(?=\D*$)', lambda m: str(int(m.group()) + int(by)).zfill(len(m.group())), str(name))
    f['shot_frames'] = [int(first), int(last)]
    f['planned'] = [dict(_public(m), at=int(t), rule=rule) for t, m, _, rule in said]
    f['why'] = '%s; %d of these %d places are not planned (frames %s)' % (str(f.get('why') or '').rstrip('. '), len(rest), len(rest) + len(said),
                                                                         ', '.join('%d' % t for t in rest[:12]) + (', ...' if len(rest) > 12 else ''))
    if isinstance(f.get('files'), list) and len(f['files']) == 2:
        f['files'] = [shift(n, by) for n, by in zip(f['files'], moved)]
    for k, step in (('frames', every), ('farm', 1), ('film_frames', 1)):
        if isinstance(f.get(k), list) and len(f[k]) == 2:
            f[k] = [int(v + by // step) for v, by in zip(f[k], moved)]
    if isinstance(f.get('pics'), dict):
        f['pics'] = dict(f['pics'], a=int(f['pics']['a'] + moved[0]), b=int(f['pics']['b'] + moved[1]))
    f.pop('at', None)


def sort(findings, moments, margin=MARGIN, near=NEAR, cover=False):
    """Give every finding its verdict. findings: the kit's records with `shot` (an id of `moments`) and
    `shot_frames` in the frames of that shot (a sound finding too: its time as frames); `at_cut` as the kit says
    it. Only findings that ask to be looked at are sorted (severity review, and a held picture). moments: planned().
    Returns the findings (the same dicts, with verdict, rule, event, near, class added)."""
    margin = max(0.0, float(margin))
    todo, taken, index = [], {}, {}
    for sid, ms in (moments or {}).items():
        ms = sorted(ms, key=lambda m: (m['frame'], m['last']))      # as planned() gives them; a list from elsewhere is put in order
        index[sid] = (ms, [m['frame'] for m in ms], max([m['last'] - m['frame'] + m['slack'] for m in ms] or [0]))
    for f in findings:
        kind = f.get('kind')
        f['class'] = klass(kind)
        f.pop('rule', None), f.pop('event', None), f.pop('near', None)
        f['verdict'] = 'unexplained'
        if f['class'] == 'delivery' or f['class'] == 'render' and kind != 'black_frame':
            continue
        m = f.get('measure') or {}
        gone = m.get('db', 0) < 0 and m.get('after_dbfs', 0) < SILENCE       # at a cut or not: the sound stops altogether
        if kind == 'sound_jump' and f.get('at_cut') and not gone:
            f.update(verdict='explained', rule='cut', event=dict(what='a cut', source='cut'))
            continue
        span = span_of(f)
        if span is None:
            continue
        sustained = cover and kind in ('flicker', 'periodic_step')
        if sustained and f.get('frames') and f.get('at'):
            # The scan can report one peak with other occurrences outside that peak's span.
            # Those are scan indices. A sampled reel can have gaps, so leave the whole finding for review.
            a, b = f['frames']
            if any(t < a or t > b for t in f['at']):
                continue
        best = []
        ms, starts, reach = index.get(f.get('shot')) or ([], [], 0)
        at, whole = places(f, span) if kind in GATHERED else [], False
        if at:                                      # each place on its own: a plan for one of them is no plan for the others
            rest, said = _set_apart(f, at, (ms, starts, reach), margin, taken)
            if not rest:
                t, m, d, rule = min(said, key=lambda x: x[2])
                f.update(verdict='explained', rule=rule, event=dict(_public(m), frames_away=round(d, 1)))
                continue
            if said:
                _keep(f, span, rest, said)
            span, whole = (rest[0], rest[-1]), True
        lo = bisect.bisect_left(starts, span[0] - max(near, margin) - reach)
        hi = bisect.bisect_right(starts, span[1] + max(near, margin) + reach)
        for i in range(lo, hi):                     # only the moments near the finding: a moment far from it explains nothing
            m = ms[i]
            d = distance(span, m)
            # A sustained fault needs a plan that covers its duration, not just one nearby frame.
            if sustained or kind in ('hold', 'still_shot', 'sound_gap') or kind in GATHERED and not whole and span[1] - span[0] > LONG or kind == 'black_frame' and m['last'] > m['frame']:
                d = max(d, m['frame'] - span[0], span[1] - m['last'])
            elif kind == 'black_frame':             # a moment without a span says where the dark begins, not how long it lasts
                d = abs(span[0] - m['frame'])
            if d > near and d > margin + m['slack']:
                continue
            fits = [s for s in m['shows'] if kind in FITS[s]]
            if 'flicker' in fits and kind not in ('flicker', 'periodic_step') and m['last'] - m['frame'] > LONG and \
                    min(distance(span, dict(frame=m['frame'], last=m['frame'])), distance(span, dict(frame=m['last'], last=m['last']))) > margin + m['slack']:
                fits.remove('flicker')              # deep inside a long flickering passage: a single flash or step is not the flicker
            if whole:                               # its members were asked one by one: a moment near it is only named
                fits = []
            if kind == 'sound_jump' and m['sound'] and m['source'] != 'hold' and not (gone and f.get('at_cut')):
                fits = fits or ['sound']
            best.append((d, i, m, fits))
        best.sort(key=lambda x: (x[0], x[1]))
        close = [x for x in best if x[0] <= near]
        if close:
            f['near'] = dict(_public(close[0][2]), frames_away=round(close[0][0], 1))
        todo.append((f, span, [x for x in best if x[3] and x[0] <= margin + x[2]['slack']]))
    # the closest pairs first: a moment that does not last explains one place in time for each kind of finding
    todo.sort(key=lambda x: (x[2][0][0] if x[2] else 1e9, x[1][0]))
    for f, span, cands in todo:
        for d, i, m, fits in cands:
            key = (f.get('shot'), i, f['kind'])
            if m['last'] == m['frame'] and taken.get(key, span) != span:      # a moment with a span lasts: it explains all that fits inside it
                continue
            taken.setdefault(key, span)
            f.update(verdict='explained', rule=fits[0], event=dict(_public(m), frames_away=round(d, 1)))
            break
    return findings


def mirror(findings, gap=1):
    """Two flashes that mirror each other are one level that steps and stays. The kit compares a run of one or two
    frames with the frames on both sides of it. Where a level steps and its own step test does not speak (in a
    preview of every k-th frame the picture moves too far from one frame to the next for it), it lists the frames
    before the step as a flash one way and the frames after it as a flash the other way. Such a pair (the same
    shot, the second begins at most `gap` frames after the first ends, opposite directions, the smaller at least a
    third of the larger) becomes one finding of kind `step` between the last frame of the first and the first
    frame of the second, so that a planned switch explains it and an unplanned one is said once, as what it is.
    gap: the frames from one picture to the next (1; the `every` of a reel). Returns a new list."""
    def codes(f):
        try:
            return float((f.get('measure') or {})['codes'])
        except (KeyError, TypeError, ValueError):
            return 0.0
    cand = sorted((f for f in findings if f.get('kind') in ('flash', 'colour_flash') and span_of(f) and codes(f)), key=lambda f: (str(f.get('shot')), span_of(f)))
    made, gone = {}, set()
    for a, b in zip(cand, cand[1:]):
        ca, cb, sa, sb = codes(a), codes(b), span_of(a), span_of(b)
        if id(a) in gone or id(b) in gone or a.get('shot') != b.get('shot') or ca * cb > 0 or not 0 < sb[0] - sa[1] <= gap or min(abs(ca), abs(cb)) * 3 < max(abs(ca), abs(cb)):
            continue
        wa, wb = a.get('where'), b.get('where')
        if wa and wb and any(wa[i+2] <= wb[i] or wb[i+2] <= wa[i] for i in (0, 1)):
            continue        # opposite changes in two different places are not a single step
        gone.update((id(a), id(b)))
        step = dict(a, kind='step', shot_frames=[a['shot_frames'][1], b['shot_frames'][0]], merged=[a.get('id'), b.get('id')],
                    measure=dict(codes=round(cb - ca, 2), z=max((a.get('measure') or {}).get('z', 0), (b.get('measure') or {}).get('z', 0))),
                    why='between these two frames the level here changes by about %.0f codes and stays (the check lists it as two flashes that '
                        'mirror each other, before and after)' % abs(cb - ca))
        for k in ('files', 'farm', 'frames'):
            if isinstance(a.get(k), list) and isinstance(b.get(k), list) and len(a[k]) == 2 and len(b[k]) == 2:
                step[k] = [a[k][1], b[k][0]]
        if isinstance(a.get('where'), list) and isinstance(b.get('where'), list) and len(a['where']) == 4 and len(b['where']) == 4:
            step['where'] = [min(a['where'][0], b['where'][0]), min(a['where'][1], b['where'][1]), max(a['where'][2], b['where'][2]), max(a['where'][3], b['where'][3])]
        if isinstance(a.get('pics'), dict) and isinstance(b.get('pics'), dict):
            step['pics'] = dict(a['pics'], a=a['pics']['b'], b=b['pics']['a'])
        made[id(a)] = step
    return [made.get(id(f), f) for f in findings if id(f) not in gone or id(f) in made]


def _public(m):
    return {k: m[k] for k in ('frame', 'last', 'what', 'shows', 'source', 'id') if k in m}


def tally(findings):
    """explained: how many, by rule and by kind; unexplained: how many, by kind and by class."""
    out = dict(explained=dict(count=0, by_rule={}, by_kind={}), unexplained=dict(count=0, by_kind={}, by_class={}))
    for f in findings:
        if f.get('verdict') == 'explained':
            t = out['explained']
            t['count'] += 1
            t['by_rule'][f.get('rule', '?')] = t['by_rule'].get(f.get('rule', '?'), 0) + 1
        elif f.get('verdict') == 'unexplained':
            t = out['unexplained']
            t['count'] += 1
            t['by_class'][f.get('class', '?')] = t['by_class'].get(f.get('class', '?'), 0) + 1
        else:
            continue
        t['by_kind'][f.get('kind', '?')] = t['by_kind'].get(f.get('kind', '?'), 0) + 1
    return out


def sentence(f, fps=24):
    """One line a person or an author can act on: where, what the check measured, and what is planned nearby."""
    span = span_of(f)
    place = 'shot %s' % f.get('shot', '?')
    if span:
        a, b = span
        if f.get('class') == 'sound' or 'time' in f:
            place += ', about frame %d (%.2f s into the shot)' % (round(a), (a - 1) / float(fps))
        else:
            place += ', frame %d' % a if a == b else ', frames %d to %d' % (a, b)
    text = '%s: %s. %s' % (place, str(f.get('kind', 'finding')).replace('_', ' '), ' '.join(str(f.get('why') or '').split()))
    if f.get('verdict') == 'explained':
        return text.rstrip('. ') + '. Planned: %s (frame %s).' % (f['event'].get('what'), f['event'].get('frame', '?'))
    if f.get('near'):
        return text.rstrip('. ') + '. The closest planned moment is "%s" at frame %s, which does not explain it.' % (f['near']['what'], f['near']['frame'])
    return text.rstrip('. ') + '. Nothing is planned near it.'


def dark_plan(con):
    """`dark` on every shot of the contract whose `events` plan a dark passage: [[first, last], ...] in frames of
    the shot, read by the rule a black frame is explained with (shows_of: said, or the words). A moment with a span
    is dark over its span. One without says where the dark begins, not how long it lasts: its passage ends before
    the shot's next planned moment, or with the shot. The lock (kit/dark.py) and the farm's workers read the
    field: a frame that is black by the plan is no failed render there either. A shot whose events plan no dark
    passage is left as it is."""
    for s in (con or {}).get('shots') or []:
        if not isinstance(s, dict):
            continue
        ms, n, spans = events_of(s), int(s.get('frames') or 0), []
        for m in ms:
            if 'dark' not in m['shows']:
                continue
            last = m['last']
            if last == m['frame']:
                later = [x['frame'] for x in ms if x['frame'] > m['frame']]
                last = min(later) - 1 if later else n
            spans.append([m['frame'], max(m['frame'], min(last, n))])
        if spans:
            s['dark'] = sorted(spans)
    return con


def attach(raw, con):
    """The fields this module reads, copied from the contract as its author wrote it (raw) into the contract the
    run hands on (con), shot by shot (the ids of con): `events` when the handed contract has none (each with its
    `shows`, `sound`, `span`, `slack` when they can be read), `shows` and `sound` on events it has, `cuts`, `hold`.
    Nothing else of con changes."""
    by = {s.get('id'): s for s in (raw or {}).get('shots') or [] if isinstance(s, dict)}
    for s in (con or {}).get('shots') or []:
        r = by.get(s.get('id'))
        if not isinstance(r, dict):
            continue
        n = int(s.get('frames') or 0)
        given = [e for e in r.get('events') if isinstance(e, dict)] if isinstance(r.get('events'), list) else []
        if 'events' not in s and given:
            kept = []
            for e in given:
                if isinstance(e.get('what'), str) and e['what'].strip() and _whole(e.get('frame')) and 1 <= e['frame'] <= n:
                    x = dict(frame=e['frame'], what=' '.join(e['what'].split()))
                    if isinstance(e.get('span'), list) and len(e['span']) == 2 and all(_whole(v) and 1 <= v <= n for v in e['span']) and e['span'][0] <= e['span'][1]:
                        x['span'] = e['span']
                    if _whole(e.get('slack')) and e['slack'] >= 0:
                        x['slack'] = e['slack']
                    kept.append(x)
            if kept:
                s['events'] = kept
        for x in s.get('events') or []:
            e = next((e for e in given if e.get('frame') == x.get('frame') and ' '.join(str(e.get('what') or '').split()) == x.get('what')), None)
            if e is None:
                continue
            said = [e['shows']] if isinstance(e.get('shows'), str) else e.get('shows') if isinstance(e.get('shows'), list) else []
            said = [v for v in said if v in SHOWS]
            if said:
                x['shows'] = said
            if e.get('sound') is False:
                x['sound'] = False
        cuts = sorted({c for c in r.get('cuts') if _whole(c) and 1 < c <= n}) if isinstance(r.get('cuts'), list) else []
        if cuts:
            s['cuts'] = cuts
        if r.get('hold') is True and 'hold' not in s:
            s['hold'] = True
    return con
