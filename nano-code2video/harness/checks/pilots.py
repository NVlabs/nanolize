# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Four pilots that only report. None of them stops, fails or delays a stage beyond a stated, bounded wait.

    card      the facts of a shot (never preferences) shown to shadow judges; the binding vote stays the one made
              without them, and the pilot records whether the facts would have changed it
    motion    how much a viewer sees move in each finished shot (kit/pilots/motion.py); a hold is exempt
    targets   whether a named thing is visible where and when the contract says (kit/pilots/probe.py)
    close     an absolute look at each failure-prone element at the size the audience sees it: an itemised list
              of facts for its kind (judge/close/*.json), asked of judges of both model families; the outcome is
              handed to the fix stage as items, recorded, and vetoes nothing. Every candidate of a shot is looked at
              while the candidates are compared; the look at the one that goes on is the shot's, the looks at the
              others are kept (looks, close_election) and take part in nothing. A candidate that lost before its
              judges were asked (its probe came after the election) is left there: nobody is asked about it

All four read the same optional contract fields, attached in one place (extend). A missing field means "no
information, the old flow": a run whose contract has none of them starts no session and no task for card,
targets and close. Everything found goes to RUN/pilots.json, each item with an id and `confirmed: null`, so that
"flagged / confirmed / wrongly flagged" can be counted later (tally). What becomes of an item is not decided here:
with the config key `closure` (closure.py) each one ends in RUN/findings.json as a note for the author, a dismissal
or left with the reason; `confirmed` in this file stays null.

Config: pilots 'report' (default) or 'off'; pilot_card, pilot_motion, pilot_targets, pilot_close override it for one.
pilot_motion_floor .01, pilot_motion_pairs 8, pilot_motion_min 20; pilot_probe True, pilot_probe_gpu 1,
pilot_probe_min 6, pilot_optical False; pilot_close_auto True, pilot_close_share .05, pilot_close_judges 3,
pilot_close_wait_min 10.
"""
import functools
import hashlib
import os
import json
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import looked
import runnames

HERE = Path(__file__).resolve().parent.parent
TARGET_MODES = ('direct', 'small', 'reflection', 'glass', 'volume')
CARD_KEYS = ('light', 'time', 'subject', 'prev', 'next')
DROPPED = []          # what the last extend() left out, and why


def on(cfg, name):
    cfg = cfg or {}
    return cfg.get('pilot_' + name, cfg.get('pilots', 'report')) != 'off'


from fileio import read_json as read
from fileio import write_json_sorted as write


# ---------------------------------------------------------------- the contract, extended once

def _text(v, limit=600):
    return isinstance(v, str) and bool(v.strip()) and len(v) <= limit


from fileio import is_json_number as _num


def _box(v):
    return (isinstance(v, list) and len(v) == 4 and all(_num(x) for x in v) and 0 <= v[0] < v[2] <= 1 and 0 <= v[1] < v[3] <= 1)


def _window(v, n):
    if type(v) is int:
        v = [v, v]
    if isinstance(v, list) and len(v) == 2 and all(type(x) is int for x in v) and 1 <= v[0] <= v[1] <= n:
        return [v[0], v[1]]
    return None


def _card(c, where, notes):
    out = {}
    if not isinstance(c, dict):
        notes.append('%s card: not an object, left out' % where)
        return out
    for k, v in c.items():
        if k in CARD_KEYS and _text(v):
            out[k] = ' '.join(v.split())
        elif k == 'keep' and isinstance(v, list) and all(_text(x) for x in v):
            out[k] = [' '.join(x.split()) for x in v]
        elif k == 'numbers' and isinstance(v, list):
            rows = [dict((kk, x[kk]) for kk in ('name', 'value', 'tol', 'unit') if kk in x) for x in v
                    if isinstance(x, dict) and _text(x.get('name')) and _num(x.get('value')) and
                    ('tol' not in x or (_num(x['tol']) and x['tol'] >= 0)) and ('unit' not in x or _text(x['unit'], 20))]
            if len(rows) != len(v):
                notes.append('%s card: %d number(s) left out (need name, value; tol and unit optional)' % (where, len(v) - len(rows)))
            if rows:
                out[k] = rows
        else:
            notes.append('%s card: field %r left out' % (where, k))
    return out


def _events(v, n, where, notes):
    out = []
    for e in v:
        if not (isinstance(e, dict) and _text(e.get('what')) and type(e.get('frame')) is int and 1 <= e['frame'] <= n):
            notes.append('%s: an event left out (needs what, and frame within 1..%d)' % (where, n))
            continue
        x = dict(frame=e['frame'], what=' '.join(e['what'].split()))
        for k, ok in (('id', _text), ('where', _text), ('crop', _box), ('span', lambda s: _window(s, n) is not None),
                      ('slack', lambda s: type(s) is int and s >= 0), ('decides', lambda s: isinstance(s, bool)),
                      ('film', lambda s: isinstance(s, bool))):
            if k in e:
                if ok(e[k]):
                    x[k] = e[k]
                else:
                    notes.append('%s event at frame %d: field %r left out' % (where, e['frame'], k))
        out.append(x)
    return out


def _targets(v, n, where, notes):
    out = []
    for t in v:
        if not isinstance(t, dict) or not (_text(t.get('part'), 120) or _box(t.get('box'))):
            notes.append('%s: a target left out (needs part or box)' % where)
            continue
        x = {}
        if _text(t.get('part'), 120):
            x['part'] = t['part'].strip()
        if _box(t.get('box')):
            x['box'] = [float(b) for b in t['box']]
        mode = t.get('mode')
        if mode in TARGET_MODES and 'part' in x and (mode not in ('reflection', 'glass') or _text(t.get('via'), 120)):
            x['mode'] = mode
            if _text(t.get('via'), 120):
                x['via'] = t['via'].strip()
        elif 'mode' in t:
            notes.append('%s target %s: mode left out (one of %s, with a part; reflection and glass need via)' %
                         (where, x.get('part', 'box'), ', '.join(TARGET_MODES)))
        if _text(t.get('risk'), 40):
            x['risk'] = t['risk'].strip().lower()
        if 'mode' not in x and 'risk' not in x:
            notes.append('%s target %s left out: it has neither a mode nor a risk' % (where, x.get('part', 'box')))
            continue
        if 'window' in t:
            w = _window(t['window'], n)
            if w:
                x['window'] = w
            else:
                notes.append('%s target %s: window left out (frames within 1..%d): the whole shot is meant' % (where, x.get('part', 'box'), n))
        for k, ok in (('what', _text), ('says', _text), ('hidden', lambda s: isinstance(s, bool)), ('moving', lambda s: isinstance(s, bool)),
                      ('min_px', lambda s: type(s) is int and 1 <= s <= 3840 * 2160)):
            if k in t:
                if ok(t[k]):
                    x[k] = t[k]
                else:
                    notes.append('%s target %s: field %r left out' % (where, x.get('part', 'box'), k))
        out.append(x)
    return out


def extend(raw, norm, notes=None):
    """Attach the optional contract fields of the pilots to a normalised contract. raw: the contract as the lead
    wrote it; norm: the same after normalisation (lengths final). Only fields that are present and well formed
    are attached; a malformed one is left out with a note and the hand-over goes on. Returns norm.

        shot.hold      true: a deliberate hold, exempt from the motion measure
        shot.events    [{frame, what, id?, where?, crop?, span?, slack?, decides?, film?}]  ([] is kept: "none")
        shot.targets   [{part | box, mode?, via?, window?, hidden?, moving?, min_px?, risk?, what?, says?}]
        shot.card, contract.card   {light, time, subject, prev, next, keep: [...], numbers: [{name, value, tol?, unit?}]}
        shot.protect   passed through untouched (it belongs to the fix stage)
    Frames count from 1 inside the shot; boxes are [x0, y0, x1, y1] as fractions of the frame from the top left.
    """
    if notes is None:
        del DROPPED[:]
        notes = DROPPED
    try:
        if isinstance(raw, dict) and 'card' in raw:
            c = _card(raw['card'], 'scene', notes)
            if c:
                norm['card'] = c
        rshots = raw.get('shots') if isinstance(raw, dict) else None
        rshots = rshots if isinstance(rshots, list) else []
        by_id = {str(r.get('id')): r for r in rshots if isinstance(r, dict)}
        for i, s in enumerate(norm.get('shots') or []):
            r = by_id.get(str(s.get('id'))) or (rshots[i] if i < len(rshots) and isinstance(rshots[i], dict) else {})
            n, where = int(s.get('frames') or 0), 'shot %s' % s.get('id')
            if 'hold' in r:
                if isinstance(r['hold'], bool):
                    s['hold'] = r['hold']
                else:
                    notes.append(where + ': hold left out (true or false)')
            for key, fn in (('events', _events), ('targets', _targets)):
                if key in r:
                    if isinstance(r[key], list):
                        s[key] = fn(r[key], n, where, notes)
                    else:
                        notes.append('%s: %s left out (a list)' % (where, key))
            if 'card' in r:
                c = _card(r['card'], where, notes)
                if c:
                    s['card'] = c
            if 'protect' in r:
                s['protect'] = r['protect']
    except Exception as e:      # an optional field never costs the lead its hand-over
        notes.append('contract extension stopped: ' + repr(e)[:200])
    return norm


# ---------------------------------------------------------------- the record of a run

def load(run):
    d = read(Path(run) / 'pilots.json') or {}
    for k, v in (('version', 1), ('contract_notes', []), ('card', {}), ('motion', {}), ('targets', {}), ('close', {}), ('flagged', []),
                 ('looks', {}), ('chosen', {})):
        d.setdefault(k, v)
    return d


def flag(d, pilot, shot, key, text, level='report', **more):
    fid = '%s:%s:%s' % (pilot, shot, key)
    old = next((f for f in d['flagged'] if f['id'] == fid), None)
    item = dict(id=fid, pilot=pilot, shot=shot, text=text, level=level, confirmed=old.get('confirmed') if old else None, **more)
    d['flagged'] = [f for f in d['flagged'] if f['id'] != fid] + [item]
    return item


def save(run, d):
    d['contract_notes'] = sorted(set(d.get('contract_notes', [])) | set(DROPPED))
    d['tally'] = tally_of(d)
    d['close_election'] = election_of(d)
    write(Path(run) / 'pilots.json', d)


def tally_of(d):
    out = {}
    for f in d.get('flagged', []):
        t = out.setdefault(f['pilot'], dict(flagged=0, confirmed=0, wrongly_flagged=0, open=0))
        t['flagged'] += 1
        t['confirmed' if f.get('confirmed') is True else 'wrongly_flagged' if f.get('confirmed') is False else 'open'] += 1
    return out


def tally(run):
    """Per pilot: flagged, confirmed, wrongly flagged, still open (someone sets `confirmed` true or false in the file)."""
    return tally_of(load(run))


def asker(ask=None):
    """How a pilot asks a judge: through the caller's function (tests), else lib.judge as an advisory seat, which
    leaves the last prepared homes to the seats that count and gets no control twin."""
    if ask:
        return ask
    import lib
    return functools.partial(lib.judge, advisory=True)


def unasked(name):
    """lib.judge asks nobody when the two pictures of a pair are the same picture, and marks the seat. For an
    advisory judge that means there is nothing to ask: no shadow, no judge to wait for, and no mark left behind."""
    import lib
    return getattr(lib.C, 'SAME', {}).pop(name, None) is not None


def majority(values):
    count = {}
    for v in values:
        count[v] = count.get(v, 0) + 1
    top = sorted(count.items(), key=lambda kv: -kv[1])
    return None if not top else 'split' if len(top) > 1 and top[0][1] == top[1][1] else top[0][0]


# ---------------------------------------------------------------- card

SCREEN = re.compile(r'\b(better|best|worse|worst|prefer\w*|should (?:win|lose)|winners?|losers?|candidates?|authors?|scores?|'
                    r'votes?|judges?|codex|claude|gpt|version [ab]|option [ab]|pick|choose|chosen)\b', re.I)
CARD_BLOCK = ('\n\nFacts about this shot, from its plan. They are not preferences and they do not say which picture is '
              'better: they say what the shot is. The pictures you have may show only a part of the frame or one moment '
              'of the shot; the facts are about the whole shot. Numbers are for orientation: do not try to measure them by '
              'eye.\n\n%s\n\nAnswer the same question as above, in the same form.')


def card_text(contract, sid, notes=None):
    """The facts card of a shot as lines of text, or None when the contract gives none. A line that names a
    candidate, an author, a score or a preference is left out: the card states what the shot is, nothing else."""
    shot = next((s for s in contract.get('shots') or [] if str(s.get('id')) == str(sid)), {})
    lines = []
    for c, head in ((contract.get('card') or {}, 'the scene'), (shot.get('card') or {}, 'this shot')):
        for k, label in (('light', 'light'), ('time', 'time'), ('subject', 'subject'), ('prev', 'the shot before'), ('next', 'the shot after')):
            if c.get(k):
                lines.append('- %s, %s: %s' % (head, label, c[k]))
        for x in c.get('keep') or []:
            lines.append('- %s, must stay as it is: %s' % (head, x))
        for x in c.get('numbers') or []:
            lines.append('- %s, %s: %g%s%s' % (head, x['name'], x['value'], ' ' + x['unit'] if x.get('unit') else '',
                                              ' (within %g)' % x['tol'] if 'tol' in x else ''))
    kept = [ln for ln in lines if not SCREEN.search(ln)]
    if notes is not None and len(kept) != len(lines):
        notes.append('shot %s card: %d line(s) left out (they name a candidate, an author, a score or a preference)' % (sid, len(lines) - len(kept)))
    return '\n'.join(kept) or None


def card_shadow(run, sid, tuples, contract, cfg, ask=None, log=print, name=None):
    """Shadow judges for a comparison: the same question and pictures as each binding judge in `tuples` (as
    sched.compare returns them), plus the facts card. Their answers decide nothing. Returns the shadow tuples
    (empty when the contract has no card for the shot: then no session is started). name: the name of the record,
    where a shot has more than one comparison (three candidates are three pairs); card_collect takes the same."""
    out = []
    try:
        if not on(cfg, 'card'):
            return out
        notes = []
        text = card_text(contract, sid, notes)
        if not text:
            return out
        import lib
        for nm, prompt, pics, schema, model, flip, key in tuples:
            try:
                asker(ask)(nm + '_card', prompt + CARD_BLOCK % text, pics, schema, minutes=cfg.get('judge_min', 6), model=model)
                if not unasked(nm + '_card'):
                    out.append((nm + '_card', prompt + CARD_BLOCK % text, pics, schema, model, flip, key))
            except Exception as e:
                log('pilot card: shadow of', nm, 'not asked:', repr(e)[:200])
        d = load(run)
        d['card'][name or sid] = dict(shot=sid, text=text, notes=notes, status='asked',
                                     pairs=[dict(binding=t[0][:-5], shadow=t[0], model=t[4], flip=t[5], view=t[6]) for t in out])
        save(run, d)
    except Exception as e:
        log('pilot card:', repr(e)[:300])
    return out


def _unflip(v, flip):
    return {'L': 'second' if flip else 'first', 'R': 'first' if flip else 'second'}.get(v, v)


def card_collect(run, sid, answers, cfg=None, answer=None, log=print):
    """Compare the binding answers ({name: answer}, as lib.judged returns them) with the shadow answers that are in.
    Flags the shot when, on any choice of the form, the majority with the card differs from the majority without.
    The binding choices are kept, so that a later call without them (answers=None) can finish the comparison."""
    try:
        d = load(run)
        rec = d['card'].get(sid)
        if not rec:
            return None
        import lib
        if answers is None:
            answers = rec.get('binding') or {}
        else:
            rec['binding'] = {p['binding']: {k: v for k, v in (answers.get(p['binding']) or {}).items() if isinstance(v, str) and len(v) <= 12}
                              for p in rec['pairs']}
        got = {p['shadow']: (answer or lib.answer)(p['shadow']) for p in rec['pairs']}
        fields = {}
        for p in rec['pairs']:
            for who, a in (('binding', (answers or {}).get(p['binding'])), ('shadow', got[p['shadow']])):
                for k, v in (a or {}).items():
                    if isinstance(v, str) and len(v) <= 12:      # a choice, not a text
                        fields.setdefault(k, dict(binding=[], shadow=[]))[who].append(_unflip(v, p['flip']))
        rec['answered'] = sum(1 for a in got.values() if a)
        rec['status'] = 'compared' if rec['answered'] else 'pending'
        rec['fields'] = {k: dict(binding=majority(v['binding']), shadow=majority(v['shadow']), n=[len(v['binding']), len(v['shadow'])])
                         for k, v in fields.items()}
        rec['changed'] = sorted(k for k, v in rec['fields'].items() if v['shadow'] is not None and v['binding'] is not None and
                                v['shadow'] != v['binding'])
        if rec['changed']:
            shot = rec.get('shot', sid)              # sid is the record's name: the shot, or the shot and one of its pairs
            flag(d, 'card', shot, 'vote' + (sid[len(shot):] if sid.startswith(shot) else ''), 'with the facts card the majority differs on: ' + ', '.join(
                '%s (%s without, %s with)' % (k, rec['fields'][k]['binding'], rec['fields'][k]['shadow']) for k in rec['changed']))
        save(run, d)
        return rec
    except Exception as e:
        log('pilot card:', repr(e)[:300])
        return None


# ---------------------------------------------------------------- motion

def motion_begin(run, frames, plan, contract, cfg, task=None, log=print):
    """After the farm has closed: one CPU task measures every shot of the finished render. Returns its name."""
    try:
        if not on(cfg, 'motion'):
            return None
        import lib
        cmd = ('cd ~/work && mkdir -p out && %s ~/kit/pilots/motion.py frames plan.json contracts.json out/motion.json '
               '--floor %g --pairs %d > out/motion.log 2>&1' % (runnames.SANDBOX_PY, cfg.get('pilot_motion_floor', .01), cfg.get('pilot_motion_pairs', 8)))
        (task or lib.code_task)('pilot_motion', [(Path(plan), 'plan.json'), (Path(contract), 'contracts.json')], cmd, ngpu=0,
                                minutes=cfg.get('pilot_motion_min', 20), ro=['%s:frames' % frames])
        return 'pilot_motion'
    except Exception as e:
        log('pilot motion: not started:', repr(e)[:300])
        return None


def motion_collect(run, cfg, result=None, log=print):
    """Read the measure when it is there (never waits). Returns the per-shot record, or None while it is not."""
    try:
        if not on(cfg, 'motion'):
            return None
        if result is None:
            import lib
            result = lib.C.S / 'pilot_motion' / 'work' / 'out' / 'motion.json'
        m = read(result)
        if not m:
            return None
        d = load(run)
        d['motion'] = dict(floor=m['floor'], width=m['width'], pairs=m['pairs'], shots={
            sid: dict((k, s.get(k)) for k in ('status', 'error', 'frames', 'hold', 'median', 'p10', 'p90', 'peak', 'median_local',
                                               'median_shift', 'low', 'flag') if k in s) for sid, s in m['shots'].items()})
        for sid, s in m['shots'].items():
            if s.get('flag'):
                flag(d, 'motion', sid, 'low', 'little visible motion: a median of %.1f %% of the picture changes between neighbouring '
                     'frames (floor %.1f %%), and the shot is not marked as a hold' % (100 * s['median'], 100 * m['floor']), value=s['median'])
        save(run, d)
        return d['motion']
    except Exception as e:
        log('pilot motion:', repr(e)[:300])
        return None


# ---------------------------------------------------------------- targets and the close look

def cards(medium=False):
    cs = {p.stem: json.loads(p.read_text()) for p in sorted((HERE / 'judge' / 'close').glob('*.json'))}
    if medium:  # Without the switch even a tag of that name still gets the general checklist.
        cs['medium'] = json.loads((HERE / 'judge' / 'medium_close.json').read_text())
    return cs


def tokens(s):
    return set(re.findall(r'[a-z]+(?:-[a-z]+)*', str(s).lower()))      # 'hand-made' is one word, and not a hand


def elements(shot, regions, check, cfg):
    """What gets a close look in a shot: every target the lead tagged with a `risk`; and, untagged, a package of
    a taggable kind (a word of a card in its id or title) that covers at least pilot_close_share of the frame
    in the ID pass of the lock. When medium is on, a volume of that share also gets a look. An empty list starts nothing."""
    cs, out = cards(cfg.get('medium', False)), []
    for i, t in enumerate(shot.get('targets') or []):
        if t.get('risk'):
            kind = t['risk'] if t['risk'] in cs else 'other'
            if 'medium' in cs and t.get('mode') == 'volume':
                kind = 'medium'
            out.append(dict(k='t%d' % i, kind=kind, named=t['risk'], source='tag',
                            what=t.get('what') or t.get('part') or t['risk'], says=t.get('says'), part=t.get('part'),
                            box=t.get('box'), frames=t.get('window')))
    if not cfg.get('pilot_close_auto', True):
        return out
    shares = ((check or {}).get('visible') or {}).get('by_package') or {}
    for r in regions or []:
        pid = str(r.get('id', '')).upper()
        info = shares.get(pid) or {}
        share = info.get('pixel_share') or 0.0
        if not pid or share < cfg.get('pilot_close_share', .05):
            continue
        if 'medium' in cs:
            # A tag on the vessel does not cover its vapour and vice versa.
            tagged = [e['kind'] for e in out if (e.get('part') or '').upper().startswith(pid + '_')]
            volume = info.get('volume_share', 0)
            if volume and volume >= cfg.get('pilot_close_share', .05) and 'medium' not in tagged:
                out.append(dict(k='v' + pid.lower(), kind='medium', named='medium', source='share', share=round(volume, 4),
                                what=str(r.get('title') or pid), says=None, part=pid + '_', box=None, frames=None))
            share = info.get('surface_share', share)
            if share < cfg.get('pilot_close_share', .05) or any(k != 'medium' for k in tagged):
                continue
        elif any((e.get('part') or '').upper().startswith(pid) for e in out):
            continue
        words = tokens(pid + ' ' + str(r.get('title') or ''))
        for kind, c in cs.items():
            if words & set(c['words']):
                out.append(dict(k='p' + pid.lower(), kind=kind, named=kind, source='share', share=round(share, 4),
                                what=' '.join(str(r.get('title') or pid).split()), says=None, part=pid + '_', words=c['words'],
                                box=None, frames=None))
                break
    return out


def chosen(run, sid):
    """The version of a shot that went on (the name of its lock, S1a), or None while no version has been chosen."""
    return (read(Path(run) / 'pilots' / str(sid) / 'chosen.json') or {}).get('tag')


def state_file(run, sid, tag=None):
    """The state of the close look at one version of a shot. Every version has a folder of its own (state, probe
    spec, crops, the text for the fix stage), so that the candidates of a shot can be looked at at the same time,
    while they are compared. Without a tag: the chosen version."""
    return Path(run) / 'pilots' / str(sid) / str(tag or chosen(run, sid) or '-') / 'state.json'


def went_on(run, sid, tag, since=0.0):
    """The version a shot went on with when that is another one than `tag`, else None. From then on the look at
    `tag` decides and hands on nothing: what it has asked for is taken in, and it asks for nothing new. since: when
    the look at `tag` began. A choice made before that is of an earlier election: this candidate has not lost yet."""
    rec = read(Path(run) / 'pilots' / str(sid) / 'chosen.json') or {}
    win = rec.get('tag')
    try:
        return win if win and win != tag and float(rec.get('at') or 0) >= float(since or 0) else None
    except (TypeError, ValueError):
        return None


def publish(d, sid, tag):
    """Make the look at one version the look of its shot: its records under targets[sid] and close[sid] (what the
    fix stage is handed) and its findings as the shot's flags. The looks at the other versions stay in looks."""
    look = d['looks'].get(tag) or {}
    d['chosen'][sid] = tag
    mine = lambda f: f['pilot'] in ('targets', 'close') and f['shot'] == sid
    d['flagged'] = [f for f in d['flagged'] if not (mine(f) and f.get('version') != tag)]      # of a version that was chosen before
    raised = set()
    for key in ('targets', 'close'):
        if key in look:
            d[key][sid] = look[key]
        else:
            d[key].pop(sid, None)
    for i, r in sorted((look.get('targets') or {}).items()):
        if r.get('status') == 'measured' and r.get('seen') is False:
            raised.add(flag(d, 'targets', sid, i, '%s (%s) is not visible where and when the contract says' % (r['part'], r['mode']), version=tag)['id'])
    for k, rec in sorted((look.get('close') or {}).items()):
        if rec['level'] != 'none':
            raised.add(flag(d, 'close', sid, k, '%s: %s' % (rec['what'], '; '.join(rec['findings']) or 'not accepted'), level=rec['level'], version=tag)['id'])
    d['flagged'] = [f for f in d['flagged'] if not mine(f) or f['id'] in raised]                # a late answer can take a finding back


def forget(run, sid):
    """Take out of the record (RUN/pilots.json) what it holds about looks at this shot that are no longer in
    RUN/pilots: a look that was put aside because its version was locked again, or looks that were moved away with a
    redo of the shot stage, which keeps the record. The record speaks of the looks that are there."""
    d = load(run)
    gone = [t for t, look in d['looks'].items() if look.get('shot') == sid and not state_file(run, sid, t).is_file()]
    stale = sid in d['chosen'] and d['chosen'][sid] != chosen(run, sid)       # what the shot was handed came from a look that is gone
    if not gone and not stale:
        return
    for t in gone:
        d['looks'].pop(t)
    if stale:
        d['chosen'].pop(sid)
        for key in ('targets', 'close'):
            d[key].pop(sid, None)
        d['flagged'] = [f for f in d['flagged'] if not (f['pilot'] in ('targets', 'close') and f['shot'] == sid)]
    save(run, d)


def choose(run, sid, tag):
    """This version of the shot goes on: from here its look is the shot's."""
    if chosen(run, sid) != tag:
        write(Path(run) / 'pilots' / str(sid) / 'chosen.json', dict(tag=tag, at=time.time()))
    d = load(run)
    publish(d, sid, tag)
    save(run, d)


LEVELS = ('none', 'advise', 'address')


def election_of(d):
    """For every shot with a chosen version: the worst level of the close look at each of its versions, and the
    versions whose look came out milder than the chosen one's. It took part in no election; it is kept so that it can
    be counted later whether the look would have chosen otherwise."""
    out = {}
    for sid, tag in sorted((d.get('chosen') or {}).items()):
        worst = {t: max([LEVELS.index(r['level']) for r in look['close'].values()] or [0])
                 for t, look in (d.get('looks') or {}).items() if look.get('shot') == sid and 'close' in look
                 and all(r['status'] == 'examined' for r in look['close'].values())}
        if tag in worst:
            out[sid] = dict(elected=tag, worst={t: LEVELS[v] for t, v in sorted(worst.items())},
                            milder=sorted(t for t, v in worst.items() if v < worst[tag]))
    return out


def close_begin(run, sid, lock_out, shot, regions, cfg, task=None, log=print, chosen_version=True, strict=False, attempt=None):
    """A version of a shot is locked (lock_out: the folder that holds check/ and the scene file). When the shot has an
    element to look at or a named target, one probe task finds where they are; otherwise nothing is started and None
    is returned. chosen_version: this is the version that goes on, so the look at it is the shot's (flagged, handed
    to the fix stage); False for a candidate whose election is still open: its look is recorded and nothing more."""
    import lib
    try:
        want_close, want_targets = on(cfg, 'close'), on(cfg, 'targets')
        if not (want_close or want_targets):
            return None
        lock_out = Path(lock_out)
        tag = lock_out.parents[1].name[5:] if lock_out.parents[1].name.startswith('lock_') else lock_out.parents[1].name
        check = read(lock_out / 'check' / 'check.json') or {}
        old = read(state_file(run, sid, tag))
        # The early look at a repair reads a private attempt before it is published.
        # Its eventual work link must lead here. A retry gets new probes and seats even
        # for identical bytes. An unfinished early look is repeated after a winning vote.
        other = old and old.get('attempt') and (Path(old['lock']).resolve() != lock_out.resolve()
                                                or (chosen_version and old['stage'] != 'done'))
        if old and (other or (attempt and attempt != old.get('attempt')) or old.get('file') != check.get('blend_sha256')):
            # the look at another file under the same name (the version was locked again): put aside, not used
            folder = state_file(run, sid, tag).parent
            kept = folder.parent / '.old' / ('%s.%d' % (folder.name, int(time.time())))
            while kept.exists():                    # put aside twice within a second
                kept = kept.with_name(kept.name + 'x')
            kept.parent.mkdir(exist_ok=True)
            folder.rename(kept)
            if chosen(run, sid) == tag:             # and it is no longer the shot's look
                (folder.parent / 'chosen.json').rename(kept.parent / ('chosen.%s.json' % kept.name))
            old = None
        if not old:
            forget(run, sid)
        if old:
            if strict:
                check_saved_look(run, old)
            if chosen_version:
                choose(run, sid, tag)
            return old
        els = elements(shot, regions, check, cfg) if want_close else []
        if strict and want_close:
            # Re-evaluate every previously chosen package even if its share fell below
            # the automatic inclusion threshold. Never reuse the old box or frame.
            previous = read(state_file(run, sid)) or {}
            keys = {e['k'] for e in els}
            for old_element in previous.get('elements', []):
                if old_element.get('source') == 'share' and old_element['k'] not in keys:
                    els.append({k: old_element.get(k) for k in ('k', 'kind', 'named', 'source', 'what', 'says',
                                                               'part', 'words', 'frames')})
        tgs = [dict(t, i=i) for i, t in enumerate(shot.get('targets') or []) if t.get('mode')] if want_targets else []
        if not els and not tgs:
            before = chosen(run, sid) or any((Path(run) / 'pilots' / str(sid)).glob('*/state.json'))
            if chosen_version and before and chosen(run, sid) != tag:
                choose(run, sid, tag)               # another version was chosen before, or is being looked at: its look is not the shot's
            return None
        n = int(shot.get('frames') or 1)
        st = dict(sid=sid, tag=tag, lock=str(lock_out), file=check.get('blend_sha256'), frames=n, elements=els, targets=tgs, stage='asking',
                  probe=None, at=time.time())
        if attempt:
            st['attempt'] = attempt
            st['task_tag'] = tag + '_' + attempt
        blend = lock_out / ('scene_%s.blend' % sid.lower())
        if cfg.get('pilot_probe', True) and blend.exists() and (tgs or any(e.get('part') for e in els)):
            more = (check.get('take') or {}).get('more') or []       # a long take: its lock has full stills inside the windows of the targets (kit/reel.py)
            spec = dict(width=960, proofs=sorted({1, (1 + n) // 2, n} | set(more)), optical=bool(cfg.get('pilot_optical', False)),
                        elements=[dict(k=e['k'], part=e['part'], words=e.get('words'), frames=e.get('frames')) for e in els if e.get('part')],
                        targets=[dict(i=t['i'], part=t['part'], mode=t['mode'], via=t.get('via'), window=t.get('window'),
                                      min_px=t.get('min_px')) for t in tgs])
            minutes = cfg.get('pilot_probe_min', 6)
            if cfg.get('medium', False):
                spec['medium'] = dict(gpu=bool(cfg.get('pilot_probe_gpu', 1)),
                                      bursts={e['k']: burst_frames(e, n) for e in els if e['kind'] == 'medium'},
                                      packages=[e['k'] for e in els if e['kind'] == 'medium' and e['source'] == 'share'])
            if cfg.get('pilot_close_render', False) and spec['elements']:
                # The lock has three proof frames (first, middle, last) and only the middle one at full size. In a long
                # shot most elements are not on them when they matter. With this key the probe looks for each element
                # inside its own frames and renders its place there at full size (kit/pilots/probe.py, crops), so that
                # the judges see every element where the film shows it. `full`: the frames the lock has at full size (the
                # middle one; the lock of a long take names more of them in its check, `take.more`): where one of them
                # shows the element about as large, it is used and nothing is rendered.
                spec.update(render=True, full=sorted({(1 + n) // 2} | set(more)), render_s=60 * cfg.get('pilot_render_min', 15))
                minutes += cfg.get('pilot_render_min', 15)
                st['render'] = True
            if strict:
                spec['bind_probe'] = True
            write(state_file(run, sid, tag).with_name('spec.json'), spec)
            name = 'pilot_probe_' + st.get('task_tag', tag)
            cmd = ('cd ~/work && mkdir -p out && blender -b --disable-autoexec lock/%s -t 8 --python-exit-code 1 -P ~/kit/pilots/probe.py -- spec.json '
                   'out/probe > out/probe.log 2>&1' % blend.name)
            (task or lib.code_task)(name, [(state_file(run, sid, tag).with_name('spec.json'), 'spec.json')], cmd,
                                    ngpu=cfg.get('pilot_probe_gpu', 1), minutes=minutes, ro=['%s:lock' % lock_out])
            st.update(stage='probing', probe=name)
        write(state_file(run, sid, tag), st)
        if chosen_version:
            choose(run, sid, tag)
        return st
    except Exception as e:
        if strict and isinstance(e, lib.QuestionChanged):
            raise
        log('pilot close: nothing started for', sid, repr(e)[:300])
        return None


def crop(ff, src, dst, box, pad=.25, least=.12):
    """Cut a box (fractions of the frame), padded and never smaller than `least` of the frame, at the full size
    of the source picture. Returns the box in pixels."""
    head = Path(src).read_bytes()[:24]
    if head[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG: ' + Path(src).name)
    W, H = struct.unpack('>II', head[16:24])
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    w, h = max((box[2] - box[0]) * (1 + 2 * pad), least), max((box[3] - box[1]) * (1 + 2 * pad), least)
    x0, y0 = max(0.0, min(1 - min(w, 1), cx - w / 2)), max(0.0, min(1 - min(h, 1), cy - h / 2))
    px = [int(x0 * W), int(y0 * H), int(min(w, 1) * W) // 2 * 2, int(min(h, 1) * H) // 2 * 2]
    p = subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-i', str(src), '-vf', 'crop=%d:%d:%d:%d' % (px[2], px[3], px[0], px[1]),
                        '-frames:v', '1', str(dst)], capture_output=True, text=True, timeout=120)
    if p.returncode or not Path(dst).is_file():
        raise ValueError('crop failed: ' + p.stderr[-200:])
    return px


def burst_frames(e, n):
    """Centre a 2-by-2 sheet on the event and keep its consecutive frames inside the window."""
    a, b = _window(e.get('frames'), n) or (1, n)
    first = max(a, (a + b) // 2 - 1)
    return list(range(first, min(b + 1, first + 4)))


def burst(ff, sources, dst, box):
    """One place across consecutive frames, shared by the look at a lock and both looks at a finish."""
    import tempfile
    from ask import MAX_PX
    from take import reel
    frames = sorted(sources)
    if len(frames) < 2 or frames != list(range(frames[0], frames[-1] + 1)):
        raise ValueError('a burst needs consecutive frames')
    with tempfile.TemporaryDirectory(dir=Path(dst).parent) as tmp:
        files = [Path(tmp) / ('%d.png' % f) for f in frames]
        pixels = [crop(ff, sources[f], p, box) for f, p in zip(frames, files)]
        if any(px != pixels[0] for px in pixels):
            raise ValueError('size changed inside the burst')
        w, h = pixels[0][2:]
        cols = 2 if len(files) == 4 else len(files)
        scale = min(1, MAX_PX / max(w * cols, h * -(-len(files) // cols)))
        reel.make_sheet(dst, files, frames, (round(w * scale), round(h * scale)), cols, ff)
        return pixels[0]


def medium_picture(ff, folder, dst, e, n, found):
    """No still or subject crop can stand in for missing motion. Only use the named and bound frames."""
    import lib
    frames = burst_frames(e, n)
    if (found.get('status') != 'measured' or found.get('burst_frames') != frames or
            found.get('frame') not in frames or not _box(found.get('box'))):
        raise ValueError(found.get('error') or 'no medium burst in its window')
    paths = {f: folder / ('medium_f%04d.png' % f) for f in frames}
    for path in paths.values():
        if (not path.is_file() or path.is_symlink() or
                lib.release.file_id(path) != (found.get('sha256') or {}).get(path.name)):
            raise lib.QuestionChanged('missing or changed frame of medium burst: ' + path.name)
    e['pixels'] = burst(ff, paths, dst, found['box'])
    e['burst_frames'] = frames


def question(e):
    c = cards(e['kind'] == 'medium')[e['kind']]
    text = (HERE / 'judge' / 'CLOSE.md').read_text()
    if e['kind'] == 'medium':
        text = c['view'].replace('@FRAMES@', ', '.join(map(str, e['burst_frames']))) + '\n\n' + text.split('\n\n', 1)[1]
    what = '%s (kind: %s).' % (' '.join(str(e['what']).split()), e['named'])
    says = ' The plan says it is: %s.' % ' '.join(e['says'].split()).rstrip('.') if e.get('says') else ''
    return (text.replace('@WHAT@', what).replace('@SAYS@', says)
            .replace('@ITEMS@', '\n'.join('%s: %s' % (i['id'], i['text']) for i in c['items'])))


def families(cfg):
    return ['codex'] + (['claude'] if cfg.get('fable') else [])


def sat(cfg):
    """{family of families(cfg): the kind of session that sat on its seats}. With `no_codex` the seats that are
    named `codex` are Claude sessions (lib.seat): two names, one family, and outcome() counts it as one."""
    import lib
    return {f: lib.seat(f, film_cfg=cfg) for f in families(cfg)}


def checked_task(run, name):
    """Rehydrate a saved task after a restart. A changed question is not an absent answer."""
    import lib
    run = Path(run)
    task = read(run / 'tasks' / (name + '.json'))
    done = run / 'q' / 'done' / (name + '.json')
    try:
        if (not task or task['name'] != name or Path(task['dir']) != run / 's' / name or
                lib.task_question(run / 's' / name, task['kind'], task) != task['question']):
            raise lib.QuestionChanged('journal mismatch: ' + name)
        if done.exists() and (read(done) or {}).get('question') != task['question']:
            raise lib.QuestionChanged('completion mismatch: ' + name)
    except (KeyError, AttributeError, TypeError, ValueError, OSError) as exc:
        raise lib.QuestionChanged('invalid saved question: ' + name) from exc
    lib.C.SUB[name] = task


def checked_probe(run, name):
    """Check the published probe before counting its target or choosing the judges' crop."""
    import evidence
    import lib
    checked_task(run, name)
    rec = read(Path(run) / 'q/done' / (name + '.json')) or {}
    raw = evidence.admit(lib.C.S / name, lambda out: (out / 'probe/probe.json').read_bytes())
    if raw is None and rec.get('probe_sha256') is None:
        return None
    if raw is None or hashlib.sha256(raw).hexdigest() != rec.get('probe_sha256'):
        raise lib.QuestionChanged('probe result changed: ' + name)
    return json.loads(raw)


def checked_ballot(run, name, prompt, pictures, schema, model):
    """Use the same input and picture delivery checks as a binding vote."""
    import lib
    checked_task(run, name)
    try:
        return lib.ballot(name, prompt, pictures, schema, model)
    except OSError as e:
        raise lib.QuestionChanged('missing ballot source: ' + name) from e


def check_saved_look(run, state):
    # Check inputs already used by this decision on stage replay. Never count late votes here.
    import lib
    if state.get('probe') and state.get('probe_result') is not None:
        if checked_probe(run, state['probe']) != state['probe_result']:
            raise lib.QuestionChanged('saved probe result changed: ' + state['probe'])
    if state.get('stage') != 'done':
        return
    got = {}
    for e in state.get('elements', []):
        for j in e.get('judges', []):
            strip = Path(state['strip']) if 'strip' in state else Path(state['lock']) / 'check/strip.png'
            pics = [(Path(e['picture']), 'CROP.png')] + ([(strip, 'SHOT.png')] if strip.is_file() else [])
            a = checked_ballot(run, j['name'], question(e), pics, 'close_schema.json', j['family'])
            if a is not None:
                got[j['name']] = a
    if state.get('attempt'):
        look = load(run)['looks'].get(state['tag'])
        if state.get('decision') != lib.fingerprint([got, look]):
            raise lib.QuestionChanged('early look changed: ' + state['tag'])


def close_step(run, sid, cfg, ask=None, answer=None, finished=None, final=False, log=print, tag=None, strict=False):
    """Move the close look at one version of a shot (tag; without it the chosen version) one step on, without
    waiting. 'none': there is none; 'probing': the probe still runs; 'asked': judges are out; 'done': recorded. With
    final=True what is in is counted now; judges still out then are counted when finish() comes by.
    'closed': the shot went on with another version before the judges of this look were asked (its probe came after
    the election). Nobody is asked about it any more, final or not: the answers would reach no one. Its state stays
    where it is, with the reason (`closed`), and goes on from there if this version becomes the shot's after all."""
    import lib
    try:
        tag = tag or chosen(run, sid)
        st = read(state_file(run, sid, tag)) if tag else None
        if not st:
            return 'none'
        ff = getattr(lib, 'FF', 'ffmpeg')
        folder, lock = state_file(run, sid, tag).parent, Path(st['lock'])
        is_done = finished or (lambda n: (lib.C.Q / 'done' / (n + '.json')).exists())
        over = went_on(run, sid, tag, st.get('at')) if st['stage'] in ('probing', 'asking') else None
        if over and not (st['stage'] == 'probing' and is_done(st['probe'])):
            return close_closed(run, sid, tag, st, over, log)
        if st['stage'] == 'probing':
            if not is_done(st['probe']) and not final:
                return 'probing'
            if strict and is_done(st['probe']):
                st['probe_result'] = checked_probe(run, st['probe'])
            else:
                st['probe_result'] = read(lib.C.S / st['probe'] / 'work' / 'out' / 'probe' / 'probe.json') if is_done(st['probe']) else None
            st['stage'] = 'asking'
        if st['stage'] == 'asking':
            probe = st.get('probe_result') or {}
            d = load(run)
            look = d['looks'].setdefault(tag, dict(shot=sid))
            if st['targets']:
                look['targets'] = {}
                for t in st['targets']:
                    r = (probe.get('targets') or {}).get(str(t['i'])) or dict(status='failed', error='no probe result')
                    look['targets'][str(t['i'])] = dict(part=t['part'], mode=t['mode'], window=t.get('window'), **{
                        k: r[k] for k in ('status', 'error', 'seen', 'samples', 'threshold') if k in r})
            if chosen(run, sid) == tag:
                publish(d, sid, tag)
            save(run, d)
            if over:                                # its probe is in and on record (the named targets); no judge is asked
                return close_closed(run, sid, tag, st, over, log)
            st.pop('closed', None)                  # (a look that was left and whose version is the shot's now goes on)
            n, strip = st['frames'], lock / 'check' / 'strip.png'
            for e in st['elements']:
                found = (probe.get('elements') or {}).get(e['k']) or {}
                # The finish can only be checked on the middle frame. On an exact
                # tie use its own in-window box, without changing an advisory look.
                mid = (1 + n) // 2
                if (cfg.get('closure') == 'act' and not cfg.get('adopt') and found.get('box') and not found.get('picture')
                        and e['kind'] != 'medium'
                        and (lock / 'check' / ('proof_f%03d.png' % mid)).is_file()):
                    for sample in found.get('samples') or []:
                        if sample.get('frame') == mid and sample.get('box') and sample.get('share') == found.get('share'):
                            found = dict(found, **sample)
                            break
                box = found.get('box') or e.get('box')
                frame = found.get('frame') or (1 + n) // 2
                src = lock / 'check' / ('proof_f%03d.png' % frame)
                if found.get('picture'):            # config pilot_close_render: the probe rendered the element's place on this frame, at full size
                    src = lib.C.S / st['probe'] / 'work' / 'out' / 'probe' / Path(found['picture']).name
                e['judges'] = []
                try:
                    if strict and found.get('status') == 'failed' and found.get('error') == 'no object is named ' + str(e.get('part')):
                        raise ValueError(found['error'])
                    if found.get('status') == 'measured' and not found.get('box'):
                        raise ValueError('the element covers no pixel of the proof frames in its window')
                    pic = folder / ('crop_%s.png' % e['k'])
                    if e['kind'] == 'medium':
                        if not st.get('probe'):
                            raise ValueError('a medium close look needs a probe of a named part')
                        medium_picture(ff, lib.C.S / st['probe'] / 'work/out/probe', pic, e, n, found)
                    elif box and src.is_file():
                        e['pixels'] = crop(ff, src, pic, box)
                    elif strict and e.get('part') and not found:
                        # The look at a fix whose probe gave nothing (it was late, or failed): the place of a named part is
                        # not known, and the lock's crop of the subject is another picture. Nobody is asked about it.
                        raise ValueError('the probe gave no place for the element: it is not looked at')
                    elif (lock / 'check' / 'crop_s.png').is_file():      # no place known: the lock's crop of the subject
                        pic, frame = lock / 'check' / 'crop_s.png', (1 + n) // 2
                    else:
                        raise ValueError('no picture to cut the element from')
                    e.update(frame=frame, box=box, picture=str(pic), share=found.get('share', e.get('share')))
                    pics = [(pic, 'CROP.png')] + ([(strip, 'SHOT.png')] if strip.is_file() else [])
                    for model in families(cfg):
                        for j in range(int(cfg.get('pilot_close_judges', 3))):
                            name = 'close_%s_%s_%s%d' % (st.get('task_tag', st['tag']), e['k'], model, j)
                            asker(ask)(name, question(e), pics, 'close_schema.json', minutes=cfg.get('judge_min', 6), model=model)
                            if not unasked(name):
                                e['judges'].append(dict(name=name, family=model))
                except Exception as x:
                    if strict and isinstance(x, lib.QuestionChanged):
                        raise
                    e['error'] = repr(x)[:300]
            st['stage'] = 'asked'
            write(state_file(run, sid, tag), st)
        if st['stage'] == 'asked':
            schema = json.loads((HERE / 'judge' / 'close_schema.json').read_text())
            got, waiting = {}, 0
            for e in st['elements']:
                for j in e.get('judges', []):
                    if strict and answer is None:
                        strip = lock / 'check' / 'strip.png'
                        pics = [(Path(e['picture']), 'CROP.png')] + ([(strip, 'SHOT.png')] if strip.is_file() else [])
                        a = checked_ballot(run, j['name'], question(e), pics, 'close_schema.json', j['family'])
                    else:
                        a = (answer or lib.answer)(j['name'])
                    if isinstance(a, dict) and lib.valid_answer(a, schema):
                        got[j['name']] = a
                    elif not is_done(j['name']):
                        waiting += 1
            if waiting and not final:
                return 'asked'
            d = load(run)
            d['looks'].setdefault(tag, dict(shot=sid))['close'] = {e['k']: outcome(e, got, families(cfg), sat(cfg)) for e in st['elements']}
            if chosen(run, sid) == tag:
                publish(d, sid, tag)
            save(run, d)
            if st.get('attempt'):
                st['decision'] = lib.fingerprint([got, d['looks'][tag]])
            st['stage'], st['open'] = 'done', waiting   # open: judges that were still out when it was counted
            write(state_file(run, sid, tag), st)
        return 'done'
    except Exception as e:
        if strict and isinstance(e, lib.QuestionChanged):
            raise
        log('pilot close:', sid, repr(e)[:300])
        return 'none'


def close_closed(run, sid, tag, st, over, log=print):
    """A look that had not asked its judges when its shot went on with another version (`over`): it is left as far
    as it has come and says why, once. The stage is kept, so that close_step asks the judges after all when this
    version is chosen later (a fix that is not kept gives the shot back to the version before)."""
    why = 'shot %s went on with %s before judges were asked about %s: nobody is asked' % (sid, over, tag)
    if read(state_file(run, sid, tag)) != dict(st, closed=why):      # (a probe that came in since is kept with it)
        write(state_file(run, sid, tag), dict(st, closed=why))
    if st.get('closed') != why:
        log('pilot close:', why)
    return 'closed'


def outcome(e, got, fams, sat=None):
    """Votes on one element, by model family and by item of the card, and the level of what is handed on:
    'address'  judges of every family asked (at least two) reject it by a majority
    'advise'   one family rejects it by a majority, or the same item fails with two or more judges
    'none'     otherwise (also when nobody answered: recorded as not examined, never as passed).
    A family is the kind of session that answered, not the name of its seats (sat: sat(cfg)): where two names of
    `fams` were one kind of session, their judges are one family, which can advise and cannot make `address` alone;
    the record then says so in `one_family`. The votes stay written down by the names of the seats.
    A judge who says "cannot tell" on every item of the card did not see the element (looked.void): the answer is
    counted as `unseen`, for neither side, and an element that only such judges answered about is `not observed`."""
    card = cards(e['kind'] == 'medium')[e['kind']]
    votes, items = {}, {i['id']: dict(text=i['text'], fail=0, cannot_tell=0, by_family={}, notes=[]) for i in card['items']}
    for f in fams:
        names = [j['name'] for j in e.get('judges', []) if j['family'] == f]
        said = [got[n] for n in names if n in got]
        ans = [a for a in said if not looked.void(a)]      # "cannot tell" on every item: the judge did not see it, and is no pass and no fail
        fail = sum(1 for a in ans if a['accept'] == 'fail')
        votes[f] = dict(asked=len(names), answered=len(ans), fail=fail, majority_fail=bool(ans) and fail * 2 > len(ans),
                        reasons=[' '.join(a['reason'].split()) for a in ans if a['accept'] == 'fail'], **({'unseen': len(said) - len(ans)} if len(said) > len(ans) else {}))
        for a in said:
            for c in a['checks']:
                it = items.get(c['id'].strip().rstrip(':'))
                if it and c['verdict'] == 'fail':
                    it['fail'] += 1
                    it['by_family'][f] = it['by_family'].get(f, 0) + 1
                    it['notes'].append(' '.join(c['note'].split()))
                elif it and c['verdict'] == 'cannot tell':
                    it['cannot_tell'] += 1
    answered, unseen = sum(v['answered'] for v in votes.values()), sum(v.get('unseen', 0) for v in votes.values())
    real = sorted({(sat or {}).get(f, f) for f in fams})

    def rejects(kind):                              # a majority of the judges of one kind of session that saw the element
        vs = [votes[f] for f in fams if (sat or {}).get(f, f) == kind]
        return 2 * sum(v['fail'] for v in vs) > sum(v['answered'] for v in vs)
    rejecting = [k for k in real if rejects(k)]
    repeated = [k for k, it in items.items() if it['fail'] >= 2]
    level = 'address' if len(real) >= 2 and len(rejecting) == len(real) else 'advise' if rejecting or repeated else 'none'
    findings = ['%s (%d of %d judges): %s' % (k, items[k]['fail'], answered, items[k]['text']) for k in items if items[k]['fail'] >= 2 or
                (rejecting and items[k]['fail'])]
    return dict(kind=e['kind'], named=e.get('named'), what=e['what'], says=e.get('says'), source=e['source'], share=e.get('share'),
                frame=e.get('frame'), box=e.get('box'), picture=e.get('picture'), error=e.get('error'),
                **({'burst_frames': e['burst_frames']} if e.get('burst_frames') else {}),
                status='examined' if answered else 'not observed' if unseen else 'not examined', votes=votes, items=items, level=level, findings=findings,
                **({'one_family': real[0]} if len(real) == 1 < len(fams) else {}))


ADDRESS = 'To address in this fix'


def fix_items(run, sid):
    """The close look of a shot as items for its fix session ('' when there is nothing to hand on). Two levels:
    items to address (every family rejected the element), and remarks for whoever made it."""
    recs = (load(run)['close'].get(sid) or {})
    out = {'address': [], 'advise': []}
    for k, r in sorted(recs.items()):
        if r['level'] in out:
            when = ', frame %s' % r['frame'] if r.get('frame') else ''
            if r.get('burst_frames'):
                when = ', frames %s to %s' % (r['burst_frames'][0], r['burst_frames'][-1])
            head = '- %s (%s%s)' % (r['what'], r['named'] or r['kind'], when)
            lines = ['  - %s Judges wrote: %s' % (f, ' / '.join(dict.fromkeys(r['items'][f.split(' ')[0]]['notes']))[:400])
                     for f in r['findings']]
            out[r['level']].append('\n'.join([head] + (lines or ['  - not accepted; no single item was named twice'])))
    if not out['address'] and not out['advise']:
        return ''
    about = ('Each element below was looked at on its own, cut out at the size the audience sees it, against a list of facts '
             'for its kind, by judges of both model families. This is a report: it took part in no vote.')
    if any(r.get('burst_frames') for r in recs.values()):
        about = ('Each element was judged against the checklist for its kind. A range means the judges saw '
                 'consecutive crops of the same place, reduced where needed to fit one sheet. These findings took part in no vote.')
    text = ['', '## Close look at elements that easily go wrong', '', about, '']
    if out['address']:
        text += [ADDRESS + ' (the judges of every family rejected the element):', ''] + out['address'] + ['']
    if out['advise']:
        text += ['Remarks for whoever made the element (one family rejected it, or the same fault was named more than once):', ''] + out['advise'] + ['']
    return '\n'.join(text)


def must_address(run, sid):
    """True when the close look of this shot found something every family rejected (the first level). Once the text
    for the fix stage is written, that text says it: an answer that comes later changes the record, not what the fix
    stage was handed, so that a fix stage that is run again decides the same."""
    frozen = state_file(run, sid).with_name('fix.md')
    if frozen.is_file():
        return ADDRESS in frozen.read_text()
    return any(r['level'] == 'address' for r in (load(run)['close'].get(sid) or {}).values())


def close_poll(run, cfg, log=print, **kw):
    """Move every close look of a run that is not recorded yet one step on. Never waits. Returns how many are left."""
    left = 0
    try:
        for f in sorted((Path(run) / 'pilots').glob('*/*/state.json')):
            if (read(f) or {}).get('stage') != 'done':
                left += close_step(run, f.parent.parent.name, cfg, log=log, tag=f.parent.name, **kw) not in ('done', 'none', 'closed')
    except Exception as e:
        log('pilot close:', repr(e)[:300])
    return left


def close_look(run, shots, regions, cfg, task=None, log=print, sleep=time.sleep, strict=False, **kw):
    """The whole close look before a fix stage. shots: [(shot of the contract, lock_out folder of its chosen
    version)]. Starts what there is to start, then waits until every look is recorded or pilot_close_wait_min
    minutes have passed since the first was started (no wait at all when no shot has anything to look at). A look
    that was started while the version was still a candidate (close_begin with chosen_version=False, and
    close_poll while its election ran) is taken as far as it has come: the minutes count from its start.
    Returns {sid: text for the shot's review}; the text of a shot is written once and repeated on a restart."""
    import lib
    out = {}
    try:
        live = []
        for shot, lock_out in shots:
            sid = str(shot['id'])
            st = close_begin(run, sid, lock_out, shot, regions, cfg, task=task, log=log, strict=strict)
            if st:
                live.append((sid, st['tag']))
        if not live:
            return out
        # A completed look from before a repair's reel and vote cannot spend
        # the wait of another winner whose probe could only start now.
        clocks = [read(state_file(run, s, t)) for s, t in live]
        t0 = min((st['at'] for st in clocks if not st.get('attempt')), default=time.time())
        limit = t0 + 60 * cfg.get('pilot_close_wait_min', 10)
        frozen = lambda s, t: state_file(run, s, t).with_name('fix.md')
        while True:
            late = time.time() >= limit
            states = {s: 'done' if frozen(s, t).exists() else close_step(run, s, cfg, final=late, log=log, tag=t, strict=strict, **kw) for s, t in live}
            if late or all(v in ('done', 'none', 'closed') for v in states.values()):
                break
            sleep(10)
        for s, t in live:
            if not frozen(s, t).exists():
                path = frozen(s, t)
                tmp = path.with_name('.fix.%d.tmp' % os.getpid())
                tmp.write_text(fix_items(run, s))
                os.replace(tmp, path)
            out[s] = frozen(s, t).read_text()
    except Exception as e:
        if strict and isinstance(e, lib.QuestionChanged):
            raise
        log('pilot close:', repr(e)[:300])
    return out


def finish(run, cfg, log=print, **kw):
    """At the end of a run: take in whatever arrived late and write the tally. Returns it for the stage report.
    The looks at versions that lost are only collected here: what they asked for while the election was open is
    counted, and no judge is started for them (close_step, 'closed')."""
    try:
        motion_collect(run, cfg, log=log)
        for sid, rec in sorted(load(run)['card'].items()):
            if rec.get('status') != 'compared' or rec.get('answered', 0) < len(rec.get('pairs') or []):      # shadows were still out
                card_collect(run, sid, None, cfg, log=log, **{k: v for k, v in kw.items() if k == 'answer'})
        for f in sorted((Path(run) / 'pilots').glob('*/*/state.json')):
            st = read(f) or {}
            if st.get('stage') == 'done' and st.get('open'):      # judges were still out when it was counted: count again
                write(f, dict(st, stage='asked'))
            close_step(run, f.parent.parent.name, cfg, final=True, log=log, tag=f.parent.name, **kw)
        d = load(run)
        save(run, d)
        return dict(tally=d['tally'], contract_notes=len(d['contract_notes']))
    except Exception as e:
        log('pilots:', repr(e)[:300])
        return dict(error=repr(e)[:300])


if __name__ == '__main__':
    # python3 checks/pilots.py RUN : take in what arrived after the scene ended (late judges, the motion measure) and print
    # the tally. It asks nobody and starts nothing.
    import sys
    import lib
    RUN = Path(sys.argv[1]).resolve()
    lib.C.RUN, lib.C.S, lib.C.Q = RUN, RUN / 's', RUN / 'q'

    def nobody(name, *a, **kw):
        raise RuntimeError('the scene has ended: %s is not asked' % name)
    out = finish(RUN, read(RUN / 'config.json') or {}, ask=nobody)
    import closure
    found = closure.late(RUN, read(RUN / 'config.json') or {})      # config closure: what arrived late settles its items; None without it
    if found is not None:
        out['findings'] = found
    print(json.dumps(out, indent=1, sort_keys=True))
