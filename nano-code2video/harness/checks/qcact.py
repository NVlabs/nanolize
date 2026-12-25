# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Acting on the quality check (config `qc_act`): its findings are read while something can still be done.

Without the key (or with "off") nothing in this file runs: the check is handed out and noted as before (qcheck.py,
film.py) and nobody reads it. With "report" the findings are read and written down; with "act" they also change
what happens next. `qc: false` still means that there is no check at all, and then nothing here runs either.

    what                                                report                         act
    the preview of a long take (the lock's reel),       sorted, RUN/qcact/early.json   and what no plan explains is in
      at the start of the fix stage                                                    the notes of the fix session
    the farm's frames, before the scene's film          waited for, sorted, in the     and a frame that may be a render
      (stage 6b-qc)                                     scene's record                 fault is rendered again once
    the cut film (stage 3-cut)                          sorted lists in the cut's      and a repair order for each scene
                                                        record                         (RUN/repair/), with the command

Sorting is qcsort.py: a finding that a planned moment of fitting kind explains (the shot's `events`, cuts, holds,
the film's timeline, the scene's data events) is `explained` and names the moment. What the rules leave is shown
to one judge seat for each shot and kind (judge/QCREAD.md: three frames, the plan of the shot, the finding; it
answers planned, fault or cannot tell), at most `qc_judge` seats in a run; beyond that, and without the seat
(`qc_judge` 0), it stays `unexplained`.

Bounds, all in the run's config.json (the scene's for a scene, the film's for a film):
    qc_wait_min        minutes the scene waits for a check of its farm frames, counted from the moment the check
                       was handed out (default 10). A check that is later ends as `left` with the reason; it never
                       stops the scene. When its report is there after the scene's film is made (or when the
                       scheduler is next started), it is still read: sorted and listed, nothing more (Scene.late).
    qc_early_wait_min  the same for the check of the previews, in the fix stage (default 3)
    qc_margin          frames a finding may lie from the planned moment that explains it (default 2)
    qc_judge           judge seats at most (default 6; 0: nobody is asked)
    qc_again           frames of the farm rendered again at most (default 8; 0: none), by one GPU task of
                       `qc_again_min` minutes (default 20)
    qc_early_set       thresholds of the kit for the previews, over EARLY below
What was spent and what was left open is in the record (`spent`, `left`).

A frame is rendered again when the check finds it missing, unreadable, black or of the wrong size, or when one
or two frames flash and nothing planned explains it: a tile that went wrong or a burst of fireflies looks like
that, and so does an object that jumps. The task (kit/qc/again.py) renders the frame from the farm's own file
with the farm worker's settings and compares the picture with the farm's. When the same picture comes back
(same_picture below), the fault is in the scene and stays a finding; when another comes back, it takes the
place of the first (which is kept in FARM/qc-before/) and the check looks at the frames once more. Never twice.
Not in a scene that continues a delivered one, with `film_look` applied or with graphics lanes on: there the
frames have been used by something else already (the record says so).

The ledger (RUN/findings.json, DESIGN.md) gets every finding that stays open or was closed by something other than
a rule; ledger() below is the only writer of this package.

A changed question stops replay. An unavailable check is advisory.
"""
import fcntl
import json
import math
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import c2vtree
import lib
import qcheck
import qcsort
import runnames

MODES = ('off', 'report', 'act')
TASK2, AGAIN, EARLY_TASK = 'qc_scene2', 'qc_again', 'qc_early'
SCHEMA = 'qcread_schema.json'
PLAN_MOST = 24         # planned moments a seat is shown at most: the closest to its finding
CROP_S = 600           # seconds all the crops of one reading may take together; what is not cut by then is listed without a picture
NO_SEAT = ('hold', 'still_shot')    # three stills do not show that a picture stands still: no seat is asked about these
AGAIN_KINDS = ('flash', 'colour_flash')
SAME_TILE = 0.75       # codes: a frame rendered again is the same picture when no block of it differs by more than this on average
# Where this comparison may be trusted (the second review of this package, two H100 nodes, Blender 4.5.17, 3840x2160):
# with samples that do not depend on time (a fixed count, or adaptive sampling without a time limit) two renders of a
# frame differ by at most 0.0003 codes in the largest block without the denoiser and 0.085 with OIDN. With adaptive
# sampling under a time limit (3 s in that trial) one render of eight came back at 1.15 with no fault in it: there the
# comparison can call a good frame another picture, which costs an exchange and a second look and no wrong picture.
# The check of a preview (a reel: every k-th frame, 480 wide, a few samples, JPEG). Its noise is not a finding: a
# place must leave its course by more, and over more of the picture, than in a farm frame; the tests that compare
# detail and that look for flicker are off, since noise is detail and flickers. Measured in tests/more/qcact_early.py.
EARLY = dict(noise_floor=1.5, pop_z=10.0, pop_codes=6.0, pop_tiles=6, flash_codes=3.0, step_z=12.0, step_codes=8.0, step_tiles=6,
             flicker_codes=1000.0, period_events=100000, detail_z=1000.0)


def mode(cfg):
    m = (cfg or {}).get('qc_act', 'off')
    return m if m in MODES and qcheck.on(cfg) else 'off'


validate = qcheck.validate      # what the setup and the scheduler's start refuse in these keys (qcheck and fileio need only the standard library)


def _num(v, default, low=0.0):
    try:
        value = float(v)
    except (TypeError, ValueError, OverflowError):
        return default
    return max(low, value) if math.isfinite(60 * value) else default


def settings(cfg):
    cfg = cfg or {}
    return dict(mode=mode(cfg), wait=60 * _num(cfg.get('qc_wait_min', 10), 10), early_wait=60 * _num(cfg.get('qc_early_wait_min', 3), 3),
                margin=_num(cfg.get('qc_margin', 2), 2), judge=int(_num(cfg.get('qc_judge', 6), 6)), again=int(_num(cfg.get('qc_again', 8), 8)),
                again_min=_num(cfg.get('qc_again_min', 20), 20, 1), early_set=cfg.get('qc_early_set') or {})


import fileio
from fileio import read_json_none as _read


def _write(path, obj):
    fileio.write_json(path, obj, tmp='.%s.%d', end='\n', indent=1)


def _copy(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name('.%s.%d' % (dst.name, os.getpid()))
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def _digest(path):
    import hashlib
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


# ---------------------------------------------------------------- the ledger
def ledger(run, items, log=print, sweep=None):
    """The one writer of this package into the ledger of a run (RUN/findings.json, DESIGN.md "the ledger";
    closure.py owns the file). Where closure.py is in the install, its add() and settle() are called, and its
    rules hold: an item that is found again on the same version keeps what became of it. Where it is not, the
    same file is written here, in the same shape, under the same lock (RUN/.findings.json.lock) and by an atomic
    replace; there the latest look of this package says what an item is.

    An item that is there already is brought up to date (a restart writes the same again; a second look writes
    what became of it). sweep = (source, start of the key, shots or None): items of this package from an earlier
    look at the same thing that this look does not find again, and that nobody settled, are settled as `repair`
    (the frames were made again since: after a redo, or a new cut).

    Two findings of one kind at the same frames of one shot (two places in the picture) are two items: the second
    gets `_2` at the end of its key, in the order the check lists them. Returns what could not be written, as
    sentences ([] when all is written): an item closure.py refused is not written past it, and a ledger that
    cannot be read is left as it is."""
    bad = []
    try:
        try:
            import closure as book
        except ImportError:
            book = None
        seen = {}
        for it in items:
            n = seen[it['id']] = seen.get(it['id'], 0) + 1
            if n > 1:
                it.update(id='%s_%d' % (it['id'], n), key='%s_%d' % (it.get('key'), n))
        ids = {it['id'] for it in items}
        path = Path(run) / 'findings.json'
        if sweep:
            source, start, shots = sweep
            for x in (_read(path) or {}).get('items') or []:
                if (isinstance(x, dict) and x.get('source') == source and str(x.get('id', '')).split(':')[-1].startswith(start) and x.get('id') not in ids
                        and x.get('state') in ('open', 'left') and (shots is None or x.get('shot') in shots)):
                    items = items + [dict(x, state='repair', by='qcact', why='it was made again since, and the check no longer finds this', swept=True)]
        if not items:
            return bad
        if book is not None:
            was = {x.get('id'): x for x in book.items(run)} if hasattr(book, 'items') else {}
            for it in items:
                try:
                    if not it.get('swept'):
                        book.add(run, it['source'], it['shot'] if it['shot'] is not None else '-', it['key'], it['text'], level=it['level'], frames=it['frames'],
                                 version=it['version'], **{k: it[k] for k in ('pictures', 'fact') if it.get(k)})
                    if it['state'] != 'open':
                        book.settle(run, it['id'], it['state'], it['by'], it['why'])
                    elif (was.get(it['id']) or {}).get('state') == 'repair' and was[it['id']].get('by') == 'qcact' and was[it['id']].get('version') == it['version']:
                        # closure.add() keeps what became of an item on the same version: one this package called repaired, and finds again, stands
                        book.settle(run, it['id'], 'left', 'qcact', 'the check finds it again after its repair, in frames that were made again since' +
                                    ('; ' + it['fact'] if it.get('fact') else ''))
                except Exception as e:
                    log('quality check: closure.py did not take', it['id'], repr(e)[:200])
                    bad.append('%s is not in the ledger: closure.py did not take it (%s)' % (it['id'], repr(e)[:160]))
            return bad  # only the owner may write a ledger it manages
        with open(Path(run) / '.findings.json.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = _read(path) if path.exists() else dict(version=1, items=[])
            if not isinstance(data, dict) or not isinstance(data.get('items'), list):
                raise ValueError('unreadable findings ledger, preserved: %s' % path)
            at = {x.get('id'): i for i, x in enumerate(data['items']) if isinstance(x, dict)}
            changed = False
            for it in items:
                it = {k: v for k, v in it.items() if k not in ('key', 'swept')}
                if it['id'] in at:
                    old = data['items'][at[it['id']]]
                    if all(old.get(k) == v for k, v in it.items() if k != 'at'):
                        continue
                    data['items'][at[it['id']]] = dict(old, **it)
                else:
                    at[it['id']] = len(data['items'])
                    data['items'].append(it)
                changed = True
            if changed:
                tmp = path.with_name('.%s.%d.tmp' % (path.name, os.getpid()))
                tmp.write_text(json.dumps(data, indent=1, sort_keys=True))
                os.replace(tmp, path)
    except Exception as e:
        log('quality check: the ledger was not written:', repr(e)[:300])
        bad.append('the ledger was not written: %s' % repr(e)[:200])
    return bad


def _told(rec, bad):
    """What ledger() could not write goes under `left` of the record."""
    for why in bad or []:
        rec.setdefault('left', []).append(dict(what='the ledger (RUN/findings.json)', why=why))


def item(source, f, level, state, by, why, version, tag='', picture=None):
    """One finding as an item of the ledger. Its id is source:shot:key, as closure.add() makes it; the key says
    which look found it (farm_, reel_, none for the cut), the kind and the frames of the shot. picture: the crop
    of its place, which a triage seat of closure.py is shown (`pictures`). by, why: who settled it and why; for an
    item that is open, `why` is what is known of it so far and is kept as `fact`."""
    span = qcsort.span_of(f)
    frames = [int(round(span[0])), int(round(span[1]))] if span else None
    key = '%s%s_%s' % (tag, f.get('kind'), '%d-%d' % tuple(frames) if frames else f.get('id', '-'))
    out = dict(id='%s:%s:%s' % (source, f.get('shot') or '-', key), key=key, source=source, shot=f.get('shot'), frames=frames, text=qcsort.sentence(f),
               level=level, state=state, by=by, why=why, version=version, at=time.time(), **({'pictures': [str(picture)]} if picture else {}))
    if state == 'open':                             # nobody has settled it: as closure.add() keeps an open item, with what is known of it as `fact`
        out.update(by=None, why=None, fact=why)
    return out


def same_picture(new, old):
    """Is the frame that was rendered again (its receipt, with `against` of kit/qc/again.py) the picture the farm
    has (its receipt)? Allow small block averages only when no channel swings through its entire range."""
    ag = new.get('against')
    if new.get('sha256') and new.get('sha256') == old.get('sha256'):
        return True
    try:
        return isinstance(ag, dict) and (ag.get('equal') is True or (float(ag['tile']) <= SAME_TILE and float(ag['max']) < 255))
    except (KeyError, TypeError, ValueError):
        return False


# ---------------------------------------------------------------- pictures and waiting
def picture(ff, src, dst, where=None, width=1280, timeout=180):
    """One frame, or the part `where` of it ([x0, y0, x1, y1] in fractions, widened to a sixth of the frame at
    least), as a file at most `width` pixels across. True when it was written."""
    vf = []
    if where and list(where) != [0.0, 0.0, 1.0, 1.0]:
        x0, y0, x1, y1 = (float(v) for v in where)
        cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0 + .06, 1 / 6), max(y1 - y0 + .06, 1 / 6)
        w, h = min(w, 1.0), min(h, 1.0)
        x, y = min(max(cx - w / 2, 0.0), 1.0 - w), min(max(cy - h / 2, 0.0), 1.0 - h)
        vf.append('crop=iw*%.4f:ih*%.4f:iw*%.4f:ih*%.4f' % (w, h, x, y))
    vf.append("scale='min(%d,iw)':-2:flags=lanczos" % width)
    dst = Path(dst)
    tmp = dst.with_name('.%d.%s' % (os.getpid(), dst.name))
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp.unlink(missing_ok=True)
        subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-i', str(src), '-vf', ','.join(vf), '-frames:v', '1', '-threads', '1', str(tmp)],
                       capture_output=True, timeout=max(1.0, float(timeout)), check=True)
        if not tmp.is_file() or not tmp.stat().st_size:
            return False
        os.replace(tmp, dst)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def born(run, name):
    return float((_read(Path(run) / 'tasks' / (name + '.json')) or {}).get('born') or time.time())


def wait_done(name, until=None):
    """The record of a task that has ended, or None when its time is up. With no separate wait use the
    seat's clock as it changes on a claim, a return or a hold. The task is left as it is:
    it is not called lost, and what it writes later is still there for whoever reads it."""
    import lib
    while True:
        rec = _read(lib.C.Q / 'done' / (name + '.json'))
        limit = until if until is not None else lib._hard(name) + 45
        if rec is not None or time.time() >= limit:
            return rec
        time.sleep(min(2.0, max(0.05, limit - time.time())))


def data_events(run):
    """The events of the scene's data (data/events.jsonl of the handed set, interface 1), [] when there are none."""
    for d in ('hand', 'set'):
        p = Path(run) / d / 'data' / 'events.jsonl'
        if p.is_file():
            out = []
            for line in p.read_text(errors='replace').splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and 't' in e:
                    out.append(e)
            return out
    return []


def plan_text(shot, moments, span=None, most=PLAN_MOST):
    """What the contract says of one shot, for the seat: the plain fields and the planned moments. With more than
    `most` moments (a scene whose data logs events densely has thousands) the seat gets the `most` closest to the
    finding (span: its frames), in the order of the shot, and a line that says how many are left out."""
    lines = ['title: %s' % shot.get('title', shot.get('id', '?')), 'length: %s frames' % shot.get('frames', '?')]
    for k in ('intent', 'moves'):
        v = shot.get(k)
        v = '; '.join(str(x) for x in v) if isinstance(v, list) else v
        if v:
            lines.append('%s: %s' % (k, ' '.join(str(v).split())[:900]))
    if not moments:
        lines.append('planned moments: none is written down for a particular frame')
    shown = moments
    if len(moments) > most:
        at = span or (1.0, 1.0)
        shown = sorted(sorted(moments, key=lambda m: (qcsort.distance(at, m), m['frame']))[:most], key=lambda m: (m['frame'], m['last']))
    for m in shown:
        lines.append('planned, frame %d%s: %s' % (m['frame'], ' to %d' % m['last'] if m['last'] != m['frame'] else '', m['what']))
    if len(shown) < len(moments):
        lines.append('(%d more planned moments of this shot are not listed here: they are further from the finding than these, the furthest of which is %d frames from it)'
                     % (len(moments) - len(shown), max(qcsort.distance(span or (1.0, 1.0), m) for m in shown)))
    return '\n'.join(lines)


# ---------------------------------------------------------------- the seat
def _beside(p, k, step):
    """The next frame of the shot before (step -1) or after (1) frame k that there is a picture of (a farm that
    renders only some frames of a shot has no picture of the others); k itself when there is none."""
    j = k + step
    while p['lo'] <= j <= p['hi']:
        if (Path(p['dir']) / (p['fmt'] % j)).is_file():
            return j
        j += step
    return k


def seat(found, shots, moments, st, rec, tag, folder, log=print):
    """One judge for each shot and kind among the findings that no rule explains (content only: a seat sees
    pictures), at most st['judge'] in all. Its answer is the answer for every finding of that shot and kind."""
    import lib
    groups = {}
    for f in found:
        if f.get('verdict') == 'unexplained' and f.get('class') == 'content' and f.get('pics') and f.get('kind') not in NO_SEAT:
            groups.setdefault((f['shot'], f['kind']), []).append(f)
    out = rec.setdefault('judge', dict(asked=0, planned=0, fault=0, cannot_tell=0, no_answer=0, not_asked=[]))
    asked = []
    # A replay can make a previously unavailable crop usable. Reserve the seats already bought first.
    journal = lib.C.RUN / 'tasks' if lib.C.RUN else None
    committed = {p.stem for p in journal.glob('qcj_*.json')} if journal else set()
    schema = _read(lib.JUDGE / SCHEMA)
    text = (lib.JUDGE / 'QCREAD.md').read_text() if (lib.JUDGE / 'QCREAD.md').is_file() else None
    for (sid, kind), fs in sorted(groups.items()):
        name = 'qcj_%s_%s_%s' % (tag, re.sub(r'[^A-Za-z0-9]', '', str(sid)), kind)
        if (name not in committed and len(committed) >= st['judge']) or not text or not schema:
            out['not_asked'].append('%s %s' % (sid, kind))
            for f in fs:
                f['seat'] = dict(verdict='not asked', reason='the bound qc_judge (%d) was reached' % st['judge'] if st['judge'] else 'no seat is asked (qc_judge 0)')
            continue
        f = max(fs, key=lambda x: float((x.get('measure') or {}).get('z') or 0))
        try:
            p = f['pics']
            a, b = p['a'], p['b']
            want = [('BEFORE', _beside(p, a, -1)), ('AT', b if kind in ('step', 'periodic_step') else a), ('AFTER', _beside(p, b, 1))]
            pics = []
            for label, k in want:
                dst = Path(folder) / ('%s_%s.png' % (name, label))
                if not picture(lib.FF, Path(p['dir']) / (p['fmt'] % k), dst):
                    raise OSError('no picture of frame %d' % k)
                pics.append((dst, label + '.png'))
            others = sorted({'%d' % x['shot_frames'][0] if x['shot_frames'][0] == x['shot_frames'][1] else '%d to %d' % tuple(x['shot_frames'])
                             for x in fs if x is not f})
            shot = next((s for s in shots if s.get('id') == sid), {})
            prompt = lib.fill(text, KIND=kind.replace('_', ' '), SENTENCE=qcsort.sentence(f), PLAN=plan_text(shot, moments.get(sid) or [], qcsort.span_of(f)),
                              OTHERS=('The check lists the same kind of thing at these other frames of the shot: %s. Your answer is taken for them too.'
                                      % ', '.join(others)) if others else 'It is the only finding of this kind in the shot.')
            if lib.judge(name, prompt, pics, SCHEMA, minutes=st['judge_min'], model='codex', advisory=True) is None:
                raise OSError('the pictures are the same picture')
            asked.append((name, prompt, pics, fs))
            committed.add(name)
        except lib.QuestionChanged:
            raise
        except Exception as e:
            if journal and (journal / (name + '.json')).exists():
                committed.add(name)
            log('quality check: seat', name, 'not asked:', repr(e)[:200])
            for x in fs:
                x['seat'] = dict(verdict='not asked', reason=repr(e)[:200])
            out['not_asked'].append('%s %s' % (sid, kind))
    for name, prompt, pics, fs in asked:
        out['asked'] += 1
        ans = None
        try:
            if wait_done(name) is not None:
                ans = lib.ballot(name, prompt, pics, SCHEMA, 'codex')
        except lib.QuestionChanged:
            raise
        except Exception as e:
            log('quality check: seat', name, 'not read:', repr(e)[:200])
        v = ans.get('verdict') if isinstance(ans, dict) else None
        out[{'planned': 'planned', 'fault': 'fault', 'cannot tell': 'cannot_tell'}.get(v, 'no_answer')] += 1
        for x in fs:
            x['seat'] = dict(name=name, verdict=v or 'no answer', reason=' '.join(str((ans or {}).get('reason') or '').split())[:400])
            if v == 'planned':
                x.update(verdict='explained', rule='seat', event=dict(what=x['seat']['reason'] or 'the seat reads it as planned', source='seat'))
    if 'spent' in rec:
        rec['spent']['judge_seats'] = len(committed)
    return out


# ---------------------------------------------------------------- what a record lists
def listed(f, crop=None, **more):
    span = qcsort.span_of(f)
    out = dict(id=f.get('id'), shot=f.get('shot'), frames=[int(round(span[0])), int(round(span[1]))] if span else None, kind=f.get('kind'),
               text=qcsort.sentence(f), crop=crop, **{'class': f.get('class')}, **more)
    for k in ('near', 'seat', 'again'):
        if f.get(k):
            out[k] = f[k]
    return out


def explained_by(found, log=None, most=200):
    """Which finding each rule explained, and by which planned moment: [{id, shot, frames, kind, rule, event}], at
    most `most` of them and then one entry that says how many more. A finding a rule explains is in no ledger; this
    is where it can be looked up. A moment that explains more than three findings is named in the log."""
    out, per = [], {}
    for f in found:
        if f.get('verdict') != 'explained' or f.get('rule') == 'seat':
            continue
        span, e = qcsort.span_of(f), f.get('event') or {}
        out.append(dict(id=f.get('id'), shot=f.get('shot'), frames=[int(round(span[0])), int(round(span[1]))] if span else None, kind=f.get('kind'),
                        rule=f.get('rule'), event=e))
        key = (f.get('shot'), e.get('frame'), e.get('last'), e.get('what'))
        per[key] = per.get(key, 0) + 1
    for (sid, a, b, what), n in sorted(per.items(), key=lambda kv: -kv[1])[:5]:
        if n > 3 and log:
            log('quality check: one planned moment explains %d findings: shot %s, frame %s%s, "%s"' % (n, sid, a, ' to %s' % b if b != a else '', what))
    return out[:most] + ([dict(more=len(out) - most)] if len(out) > most else [])


def crops(found, folder, ff, tag='', rec=None, log=None, budget=CROP_S):
    """A picture of the place of every unexplained finding that names frames: {finding id: file}. All of them
    together get `budget` seconds (one that hangs gets what is left of it, 180 s at most); a finding whose picture
    could not be cut, or was not tried because the time was used up, is listed without one, and rec['crops'] and
    the log say which."""
    out, failed, late, end = {}, [], [], time.time() + budget
    for f in found:
        p = f.get('pics')
        if f.get('verdict') != 'unexplained' or not p:
            continue
        k = p['b'] if f.get('kind') in ('step', 'periodic_step') else p['a']
        dst = Path(folder) / ('%s%s.jpg' % (tag, f.get('id', 'Q')))
        if time.time() >= end:
            late.append(f.get('id'))
        elif picture(ff, Path(p['dir']) / (p['fmt'] % k), dst, f.get('where'), 960, timeout=min(180.0, end - time.time())):
            out[f.get('id')] = str(dst)
        else:
            failed.append(f.get('id'))
    if failed or late:
        note = dict(made=len(out), failed=failed[:100], not_tried=late[:100],
                    why='%d could not be cut' % len(failed) + (', %d were not tried: the %d s all crops of one reading may take were used up' % (len(late), budget) if late else ''))
        if isinstance(rec, dict):
            rec['crops'] = note
        if log:
            log('quality check: findings listed without a picture of their place:', note['why'])
    return out


# ---------------------------------------------------------------- a scene
class Scene:
    """The scheduler's side (sched.py). ns: the scheduler's names (RUN, FARM, HAND, S, CFG, RX, RY, code_task,
    stage, log, farm_evidence, REVISE, LANES)."""

    def __init__(self, ns):
        self.ns, self.notes = ns, {}

    def __getattr__(self, k):
        try:
            return self.ns[k]
        except KeyError:
            raise AttributeError(k)

    def sort(self, found, moments, margin):
        return qcsort.sort(found, moments, margin, cover=bool(self.CFG.get('time_preview_min', 0)))

    # ---- the preview of a long take, at the start of the fix stage
    def early(self, shots, elected):
        """Check the reel of every elected version that has one (interface 4: <lock>/check/reel.json and reel/),
        sort what is found, write it down. With "act" what no plan explains becomes part of the review the fix
        session gets (fix_notes). Waits at most qc_early_wait_min minutes. Changed inputs stop replay."""
        self.notes = {}
        if mode(self.CFG) == 'off':
            return
        try:
            self._early(shots, elected, settings(self.CFG))
        except lib.QuestionChanged:
            raise
        except Exception as e:
            self.notes = {}
            self.log('quality check of the previews: left out:', repr(e)[:300])

    def fix_notes(self, sid, text, any_finding):
        """The review of one shot, with what the check of its preview found and no plan explains (config qc_act
        "act"); such a note opens a fix session as a finding of the review does."""
        note = self.notes.get(sid)
        return (text + note, True) if note else (text, any_finding)

    def _early(self, shots, elected, st):
        reels, spec, odd = {}, {}, []
        for s in shots:
            info = elected.get(s['id'])
            chk = Path(info['dir']) / 'check' if info and info.get('dir') else None
            r = _read(chk / 'reel.json') if chk else None
            if isinstance(r, dict) and isinstance(r.get('frames'), list) and len(r['frames']) >= 8 and (chk / 'reel').is_dir():
                if {q.name for q in (chk / 'reel').glob('f[0-9]*.jpg')} != {'f%04d.jpg' % f for f in r['frames'] if isinstance(f, int)}:
                    odd.append(dict(what='the check of the preview of %s' % s['id'], why='the reel\'s folder does not hold exactly the frames its reel.json lists'))
                    continue
                reels[s['id']] = (chk / 'reel', r)
                spec[s['id']] = dict(version=Path(info['dir']).parent.parent.name, every=r.get('every'), frames=len(r['frames']), reel=_digest(chk / 'reel.json'))
        if not reels:
            if (self.RUN / 'tasks' / (EARLY_TASK + '.json')).exists():
                raise lib.QuestionChanged('the preview reels are gone')
            if odd:
                _write(self.RUN / 'qcact' / 'early.json', dict(mode=st['mode'], task=None, shots={}, left=odd))
            return                                  # no long take, or no reel yet (take.py): nothing to look at
        sets = dict(EARLY, **{k: v for k, v in st['early_set'].items() if isinstance(v, (int, float)) and not isinstance(v, bool)})
        flags = ''.join(' --set %s=%r' % (k, float(v)) for k, v in sorted(sets.items()) if str(k).replace('_', '').isalnum())
        cmd = 'cd ~/work && mkdir -p out && for s in %s; do %s ~/kit/qc/qc.py shot "reel_$s/f[0-9]*.jpg" out/qc_$s ' \
              '--name $s --picture-only --no-sheet%s >> out/qc.log 2>&1; done' % (' '.join(sorted(reels)), runnames.SANDBOX_PY, flags)
        for sid, (folder, r) in reels.items():
            spec[sid]['pictures'] = lib.fingerprint([_digest(folder / ('f%04d.jpg' % k)) for k in r['frames']])
        _write(self.RUN / 'qcact' / 'early_spec.json', spec)
        self.code_task(EARLY_TASK, [(self.RUN / 'qcact' / 'early_spec.json', 'spec.json')], cmd, ngpu=0, minutes=self.CFG.get('qc_min', 30),
                       ro=['%s:reel_%s' % (reels[sid][0], sid) for sid in sorted(reels)])
        contract = _read(self.HAND / 'contracts.json') or {}
        moments = qcsort.planned(contract, data=data_events(self.RUN))
        # Freeze the wait decision with the exact review text before stage 5 hands out its first fix.
        # Replay still submits through the task journal above, checking the original reel and command.
        frozen = self.RUN / 'qcact' / 'early.json'
        in_fix = (self.RUN / 'stage' / '.5-fix.start').exists()
        key = lib.fingerprint([spec, moments, st['mode'], st['margin']])
        if in_fix and frozen.exists():
            saved = _read(frozen)
            if not isinstance(saved, dict) or saved.get('key') != key or not isinstance(saved.get('notes'), dict):
                raise lib.QuestionChanged('changed preview decision or plan')
            self.notes = saved['notes']
            return
        done = wait_done(EARLY_TASK, born(self.RUN, EARLY_TASK) + st['early_wait'])
        rec, items = dict(mode=st['mode'], task=EARLY_TASK, shots={}, left=odd), []
        out = qcheck.admitted(self.S / EARLY_TASK, lambda out: out) if done is not None else None
        for sid, (folder, r) in sorted(reels.items()):
            rep = _read(out / ('qc_' + sid) / 'qc.json') if out is not None else None
            if not isinstance(rep, dict) or not isinstance(rep.get('findings'), list) or rep.get('frames') != len(r['frames']):
                rec['left'].append(dict(what='the check of the preview of %s' % sid, why='it had not ended %d s after it was handed out (qc_early_wait_min)' % st['early_wait']
                                        if done is None else 'it ended without a report (rc %s)' % done.get('rc')))
                continue
            every, short = max(1, int(r.get('every') or 1)), set(r.get('cut_short') or [])
            found = []
            for f in rep.get('findings') or []:
                if f.get('severity') != 'review' and f.get('kind') not in ('hold', 'still_shot'):
                    continue
                nums = [int(re.sub(r'\D', '', Path(n).stem) or 0) for n in f.get('files') or []]
                if len(nums) != 2 or not all(nums):
                    continue
                if short and f.get('kind') not in ('black_frame', 'unreadable_frame', 'hold', 'still_shot') and all(k in short for k in range(nums[0], nums[1] + 1, every)):
                    continue                        # the reel says these frames are noisier than the rest: no fault is read there
                found.append(dict(f, shot=sid, shot_frames=nums, **({'every': every} if every > 1 else {})))
            found = qcsort.mirror(found, every)       # a level that steps shows in a reel as two flashes, before and after: one step
            self.sort(found, moments, st['margin'] + every - 1)
            bad = [f for f in found if f['verdict'] == 'unexplained']
            rec['shots'][sid] = dict(spec[sid], explained=qcsort.tally(found)['explained'], unexplained=[listed(f, where=f.get('where')) for f in bad])
            for f in bad:
                items.append(item('qc', f, 'address' if st['mode'] == 'act' else 'report', 'note' if st['mode'] == 'act' else 'open', 'qcsort',
                                  'no planned moment explains it; it is in the review of the shot\'s fix session' if st['mode'] == 'act' else 'no planned moment explains it',
                                  spec[sid]['version'], 'reel_'))
            if bad and st['mode'] == 'act':
                lines = ['', '', '## The quality check of the preview', '',
                         'The preview of the whole shot (every %s frame, small, few samples) was measured frame against frame. At these places the '
                         'picture leaves its own course and nothing in the contract plans it. Render the frames named and look: repair what is a '
                         'fault, and say in your notes what each one was.' % ('' if every == 1 else '%d%s' % (every, {2: 'nd', 3: 'rd'}.get(every, 'th'))), '']
                for f in bad:
                    w = f.get('where')
                    lines.append('- %s%s' % (qcsort.sentence(f), ' Place in the frame: %d to %d %% from the left, %d to %d %% from the top.'
                                             % (100 * w[0], 100 * w[2], 100 * w[1], 100 * w[3]) if w and list(w) != [0.0, 0.0, 1.0, 1.0] else ''))
                self.notes[sid] = '\n'.join(lines) + '\n'
        _told(rec, ledger(self.RUN, items, self.log, sweep=('qc', 'reel_', sorted(rec['shots']))))
        if in_fix:
            rec.update(key=key, notes=self.notes)
        _write(frozen, rec)
        self.log('quality check of the previews:', {sid: '%d explained, %d not' % (v['explained']['count'], len(v['unexplained'])) for sid, v in rec['shots'].items()},
                 *(('left:', rec['left']) if rec['left'] else ()))

    # ---- the farm's frames, before the scene's film
    def farm(self):
        """After qcheck.begin(): stage 6b-qc reads the check of the farm's frames. Returns what qcheck.collect() is
        called with after the film ({} when this is off: then it is called as always)."""
        if mode(self.CFG) == 'off':                 # also a value that is none of the three; validate() refuses that one at the setup and at the scheduler's start
            return {}
        cached = (self.RUN / 'stage' / '6b-qc.json').exists()
        rec = self.stage('6b-qc', self._stage)
        if cached:
            task = rec.get('report_task') or qcheck.TASK
            if task == TASK2 and (self.RUN / 'tasks' / (TASK2 + '.json')).is_file():
                qcheck.begin(self.RUN, self.FARM, self.HAND / 'contracts.json', self.CFG, task=self.code_task, log=self.log, name=TASK2)
            qcheck.admitted(self.S / task, lambda out: True)
        keep = ('mode', 'state', 'passes', 'explained', 'unexplained', 'again', 'judge', 'left', 'spent')
        return dict(task=rec.get('report_task') or qcheck.TASK, more=dict(act=dict({k: rec[k] for k in keep if k in rec}, record=str(self.RUN / 'stage' / '6b-qc.json'))))

    def late(self, read):
        """After the scene's film, and at every later start of the scheduler: a check that had not come when stage
        6b-qc stopped waiting for it, and whose report is there now, is read after all. Its findings are sorted by
        the rules and listed in the note of the film stage (`act.late`) and in RUN/qcact/farm/late.json; what no
        plan explains goes into the ledger. Nothing is rendered again and no seat is asked: the film is made of
        these frames. Returns `read` (what qcheck.collect() is called with), with the listing where there is one."""
        try:
            act = (read.get('more') or {}).get('act') if read else None
            if not act:
                return read
            task = read.get('task') or qcheck.TASK
            if act.get('passes', 0) >= (2 if task == TASK2 else 1):
                return read
            if not (self.S / task / 'work/out/qc/qc.json').is_file():
                if not (lib.C.Q / 'done' / (task + '.json')).exists():
                    self.log('quality check of the scene: the check %s has not come and the scene ends. No node takes a task of a scene that has ended: '
                             'a check that is still waiting is not carried out, and its findings are read only if the scheduler of this scene is started again '
                             'after the check has ended' % task)
                return read
            st, tmp = settings(self.CFG), dict(left=[])
            plan, contract = _read(self.FARM / 'plan.json'), _read(self.HAND / 'contracts.json') or {}
            found = self.report(task, dict(st, wait=0), tmp, plan)
            if found is None:
                return read
            self.sort(found, qcsort.planned(contract, data=data_events(self.RUN)), st['margin'])
            where = crops(found, self.RUN / 'qcact' / 'farm' / 'crops', lib.FF, log=self.log)
            why = 'the check came after stage 6b-qc had stopped waiting for it and was read after the scene\'s film: nothing more was rendered, no seat was asked'
            rec = dict(why=why, report={k: v for k, v in tmp['reports'][0].items() if k != 'waited_s'}, explained=qcsort.tally(found)['explained'],
                       unexplained=[listed(f, where.get(f.get('id'))) for f in found if f['verdict'] == 'unexplained'])
            version = {g['sid']: g.get('version') or 'farm' for g in plan['groups']}
            _told(rec, ledger(self.RUN, [item('qc', f, 'report', 'open', 'qcsort', 'no planned moment explains it; ' + why, version.get(f.get('shot'), 'farm'), 'farm_',
                                          where.get(f.get('id'))) for f in found if f['verdict'] == 'unexplained'], self.log, sweep=('qc', 'farm_', None)))
            if _read(self.RUN / 'qcact' / 'farm' / 'late.json') != rec:
                _write(self.RUN / 'qcact' / 'farm' / 'late.json', rec)
                self.log('quality check of the scene, read late (after the film): %d explained %s, %d not explained' % (
                    rec['explained']['count'], rec['explained']['by_rule'], len(rec['unexplained'])))
            return dict(read, more=dict(read['more'], act=dict(act, late=rec)))
        except lib.QuestionChanged:
            raise
        except Exception as e:
            self.log('quality check of the scene: the late report was not read:', repr(e)[:300])
            return read

    def _stage(self):
        t0, st = time.time(), settings(self.CFG)
        rec = dict(mode=st['mode'], state='left', passes=0, left=[], spent=dict(judge_seats=0, frames_again=0))
        try:
            st['judge_min'] = self.CFG['judge_min']
            self._farm(rec, st)
        except lib.QuestionChanged:
            raise
        except Exception as e:
            rec['left'].append(dict(what='the reading of the quality check', why=repr(e)[:300]))
            self.log('quality check of the scene: reading left out:', repr(e)[:300])
        rec['spent']['seconds'] = round(time.time() - t0, 1)
        return rec

    def report(self, task, st, rec, plan, second=False):
        """The findings of one pass over the farm's frames, each with its place; None when the pass is left."""
        if second and qcheck.begin(self.RUN, self.FARM, self.HAND / 'contracts.json', self.CFG, task=self.code_task, log=self.log, name=task) is None:
            rec['left'].append(dict(what='the second look at the farm\'s frames', why='it could not be handed out'))
            return None
        if not (self.RUN / 'tasks' / (task + '.json')).is_file():
            rec['left'].append(dict(what='the quality check of the farm frames', why='no task was handed out, see the kit and scheduler log'))
            return None
        t = born(self.RUN, task)
        done = wait_done(task, t + st['wait'])
        rep = qcheck.admitted(self.S / task, lambda out: _read(out / 'qc' / 'qc.json')) if done is not None else None
        if rep is not None and not qcheck.covers_farm(rep, plan):
            rec['left'].append(dict(what=task, why='the report is incomplete or does not cover the planned farm frames'))
            return None
        if rep is None:
            rec['left'].append(dict(what='the %s of the farm\'s frames' % ('second check' if second else 'quality check'),
                                    why='it had not ended %d s after it was handed out (qc_wait_min)' % st['wait'] if done is None else
                                    'it ended without a report (rc %s)' % done.get('rc')))
            return None
        rec.setdefault('reports', []).append(dict(task=task, frames=rep.get('frames'), review=rep.get('review'), seconds=rep.get('seconds'),
                                                  waited_s=round(max(0.0, time.time() - t), 1)))
        groups, out = plan['groups'], []
        for f in rep.get('findings') or []:
            if f.get('severity') != 'review' and f.get('kind') not in NO_SEAT:      # a held picture is listed for information by the kit; here, as in a preview, it is read
                continue
            f = dict(f)
            names = f.get('files') or ([f['measure']['file']] * 2 if (f.get('measure') or {}).get('file') else [])
            ids = [int(Path(n).stem) for n in names if Path(n).stem.isdigit()]
            gi = ids[0] // 1000 - 1 if len(ids) == 2 else -1
            if 0 <= gi < len(groups) and ids[1] // 1000 - 1 == gi:
                g = groups[gi]
                base = (gi + 1) * 1000
                f.update(shot=g['sid'], shot_frames=[ids[0] - base, ids[1] - base], farm=ids,
                         pics=dict(dir=str(self.FARM / 'out'), fmt='%04d.png', a=ids[0], b=ids[1], lo=base + 1, hi=base + int(g.get('length') or g['frames'])))
            else:
                f['shot'] = str(f.get('shot') or '').split('#')[0]
            out.append(f)
        return out

    def _farm(self, rec, st):
        plan, contract = _read(self.FARM / 'plan.json'), _read(self.HAND / 'contracts.json') or {}
        moments = qcsort.planned(contract, data=data_events(self.RUN))
        found = self.report(qcheck.TASK, st, rec, plan)
        if found is None:
            return
        rec['passes'] = 1
        self.sort(found, moments, st['margin'])
        first = {f.get('id'): f for f in found}
        if st['mode'] == 'act' and self.again(found, plan, st, rec):
            second = self.report(TASK2, st, rec, plan, second=True)
            if second is not None:
                found = self.sort(second, moments, st['margin'])
                rec.update(passes=2, report_task=TASK2)
                new, still = set(rec['again']['exchanged']), set()
                for f in found:
                    if f.get('farm'):
                        still.update(range(f['farm'][0], f['farm'][1] + 1))
                rec['again']['repaired'] = sorted(k for k in new if k not in still)
                for f in found:
                    if f.get('farm') and any(k in new for k in range(f['farm'][0], f['farm'][1] + 1)):
                        f['again'] = 'rendered again, another picture came back, and the check still finds this'
                        if f['class'] != 'render':
                            f['class'] = 'content'
            else:                                   # the frames were exchanged and nobody has looked at them since
                rec.update(state='left', report_task=TASK2)
                for f in found:
                    if f.get('farm') and any(k in rec['again']['exchanged'] for k in range(f['farm'][0], f['farm'][1] + 1)):
                        f.pop('pics', None)          # a new picture cannot stand in for the reported defect
                        f['again'] = 'rendered again and exchanged; the second look did not come, so this is what the check said of the first render'
        back = {r['frame'] for r in (rec.get('again') or {}).get('frames') or [] if r.get('state') == 'the same picture came back'}
        for f in found:                             # what the one more render said goes with the finding, in whichever pass it was listed
            if f.get('farm') and not f.get('again') and any(k in back for k in range(f['farm'][0], f['farm'][1] + 1)):
                f['again'] = 'rendered again: the same picture came back, so the fault is in the scene'
        seat(found, contract.get('shots') or [], moments, st, rec, 'f', self.RUN / 'qcact' / 'farm' / 'seat', self.log)
        import lib
        where = crops(found, self.RUN / 'qcact' / 'farm' / 'crops', lib.FF, rec=rec, log=self.log)
        rec['explained'] = qcsort.tally(found)['explained']
        rec['explained_by'] = explained_by(found, self.log)
        rec['unexplained'] = [listed(f, where.get(f.get('id'))) for f in found if f['verdict'] == 'unexplained']
        version = {g['sid']: g.get('version') or 'farm' for g in plan['groups']}
        act = st['mode'] == 'act'
        items = []
        for f in found:
            v, judged = version.get(f.get('shot'), 'farm'), (f.get('seat') or {}).get('name')
            if f.get('rule') == 'seat':
                items.append(item('qc', f, 'report', 'explained', judged, f['seat']['reason'], v, 'farm_'))
            elif f['verdict'] == 'unexplained' and judged and f['seat']['verdict'] == 'fault':      # judged, and nothing in this scene follows the farm
                items.append(item('qc', f, 'address' if act else 'report', 'left', judged,
                                  'the seat reads it as a fault (%s); no round of fixing follows the farm in a scene: the cut\'s repair order can carry it' % f['seat']['reason'],
                                  v, 'farm_', where.get(f.get('id'))))
            elif f['verdict'] == 'unexplained':
                items.append(item('qc', f, 'address' if act and f['class'] != 'delivery' else 'report', 'open', 'qcsort', f.get('again') or 'no planned moment explains it',
                                  v, 'farm_', where.get(f.get('id'))))
        gone = set((rec.get('again') or {}).get('repaired') or [])
        items += [item('qc', f, 'address', 'repair', 'qcact', 'rendered again once: another picture came back and the check finds nothing there now',
                       version.get(f.get('shot'), 'farm'), 'farm_')
                  for f in first.values() if f.get('farm') and gone and all(k in gone for k in range(f['farm'][0], f['farm'][1] + 1))]
        _told(rec, ledger(self.RUN, items, self.log, sweep=('qc', 'farm_', None)))
        if rec.get('report_task') != TASK2 or rec['passes'] == 2:
            rec['state'] = 'done'
        self.log('quality check of the scene, read: %d explained %s, %d not explained%s%s' % (
            rec['explained']['count'], rec['explained']['by_rule'], len(rec['unexplained']),
            '; frames rendered again: %s' % rec['again'].get('exchanged') if rec.get('again') else '', '; left: %s' % rec['left'] if rec['left'] else ''))

    # ---- one more render of the frames that may be a render fault
    def again(self, found, plan, st, rec):
        """Render again, once, the frames of the unexplained findings that a render fault could explain. True when
        frames of the farm were exchanged (the check then looks again)."""
        want = {}
        for f in found:
            if f['verdict'] == 'unexplained' and f.get('farm') and (f['class'] == 'render' or (f['kind'] in AGAIN_KINDS and f['farm'][1] - f['farm'][0] < 2)):
                for k in range(f['farm'][0], f['farm'][1] + 1):
                    want.setdefault(k, []).append(f)
        if not want:
            return False
        info = rec['again'] = dict(asked=sorted(want), frames=[], exchanged=[], state='left')

        def leave(why, frames=None):
            frames = sorted(want) if frames is None else sorted(frames)
            rec['left'].append(dict(what='rendering again frames %s' % frames, why=why))
            for k in frames:
                for f in want[k]:
                    f['again'] = 'not rendered again: ' + why
            return False
        look = _read(self.FARM / 'look.json') or {}
        if st['again'] <= 0:
            return leave('qc_again is 0')
        if self.REVISE.on():
            return leave('this scene continues a delivered one: its frames are vouched for by the adoption record')
        if look.get('state') == 'applied' or self.CFG.get('film_look'):
            return leave('the farm\'s pictures carry the film look' if look.get('state') == 'applied' else
                         'film_look is set (%r) and farm/look.json does not say the look was applied (state %r): frames of a farm that may carry the look '
                         'are not rendered again' % (self.CFG.get('film_look'), look.get('state')))
        if self.LANES.on():
            return leave('graphics lanes are on: a frame may carry a printed graphic')
        groups, spec, mounts, ids = plan['groups'], dict(size=[self.RX, self.RY], frames='frames', groups=[]), [], []
        take = set()                                # whole findings, the shortest first: half a passage rendered again proves nothing
        for f in sorted({id(f): f for fs in want.values() for f in fs}.values(), key=lambda f: (f['farm'][1] - f['farm'][0], f['farm'][0])):
            ks = set(range(f['farm'][0], f['farm'][1] + 1))
            if len(take | ks) <= st['again'] and not any(groups[k // 1000 - 1].get('adopted') or 'sha256' not in groups[k // 1000 - 1] for k in ks):
                take |= ks
        for k in sorted(take):
            gi = k // 1000 - 1
            g = groups[gi]
            row = next((x for x in spec['groups'] if x['index'] == gi), None)
            if row is None:
                row = dict(index=gi, sid=g['sid'], blend='blend_%d/%s' % (gi, Path(g['blend']).name), sha256=g['sha256'], frames=[])
                spec['groups'].append(row)
                mounts.append('%s:blend_%d' % (Path(g['blend']).parent, gi))
            row['frames'].append(k - (gi + 1) * 1000)
            ids.append(k)
        if len(ids) < len(want):
            leave('the bound qc_again (%d frames) was reached, or the frames are not this farm\'s own renders' % st['again'], [k for k in want if k not in ids])
        if not ids:
            return False
        _write(self.RUN / 'qcact' / 'farm' / 'again_spec.json', spec)
        cmd = ('cd ~/work && mkdir -p out && blender -b --factory-startup -t 12 --python-exit-code 1 -P ~/kit/qc/again.py -- spec.json out/frames '
               '> out/again.log 2>&1')
        self.code_task(AGAIN, [(self.RUN / 'qcact' / 'farm' / 'again_spec.json', 'spec.json')], cmd, ngpu=1, minutes=st['again_min'],
                       ro=mounts + ['%s:frames' % (self.FARM / 'out')])
        rec['spent']['frames_again'] = len(ids)
        done = wait_done(AGAIN, born(self.RUN, AGAIN) + 60 * st['again_min'] + 90)
        src = qcheck.admitted(self.S / AGAIN, lambda out: out / 'frames') if done is not None else None
        if src is None:
            return leave('the render had not come back %d min after it was handed out (qc_again_min)' % st['again_min'] if done is None else
                         'the render task failed (rc %s)' % done.get('rc'), ids)
        todo = []
        for k in ids:
            gi = k // 1000 - 1
            g, name = groups[gi], '%04d' % k
            new, old = _read(src / (name + '.json')), _read(self.FARM / 'out' / (name + '.json')) or {}
            row = dict(frame=k, shot=g['sid'], f=k - (gi + 1) * 1000)
            ok = (isinstance(new, dict) and (new.get('frame'), new.get('shot'), new.get('f')) == (k, g['sid'], row['f']) and new.get('blend_sha256') == g['sha256']
                  and new.get('size') == [self.RX, self.RY] and (src / (name + '.png')).is_file() and new.get('sha256') == _digest(src / (name + '.png')))
            before = (_read(self.FARM / 'qc-before' / (name + '.json')) or {}).get('sha256')
            if not ok:
                row['state'] = 'no valid picture came back'
                for f in want[k]:
                    f['again'] = 'rendered again, and no valid picture came back'
            elif new['sha256'] == old.get('sha256') and before not in (None, new['sha256']):
                row.update(state='exchanged', was=before, now=new['sha256'], against=new.get('against'))      # in place already: this stage was stopped after the exchange
                info['exchanged'].append(k)
            elif same_picture(new, old):
                row.update(state='the same picture came back', against=new.get('against'))
                for f in want[k]:
                    f['again'] = 'rendered again: the same picture came back, so the fault is in the scene'
                    if f['class'] != 'render':
                        f['class'] = 'content'
            else:
                row.update(state='exchanged', was=old.get('sha256'), now=new['sha256'], against=new.get('against'))
                todo.append(dict(id=k, png=str(src / (name + '.png')), json=str(src / (name + '.json')), sha256=new['sha256'], was=old.get('sha256')))
            info['frames'].append(row)
        info['state'] = 'done'
        if not todo:
            return bool(info['exchanged'])
        _write(self.RUN / 'qcact' / 'farm' / 'install.json', dict(frames=todo))
        why = self.recover()
        if why:
            info['state'] = 'taken back'
            return leave(why, [x['id'] for x in todo])
        info['exchanged'] = sorted(info['exchanged'] + [x['id'] for x in todo])
        self.log('quality check: frames rendered again and exchanged:', info['exchanged'], '(the first renders are in %s)' % (self.FARM / 'qc-before'))
        return True

    def recover(self):
        """Finish an exchange of farm frames that a stop interrupted (RUN/qcact/farm/install.json is its journal): the
        first render of each frame is kept in FARM/qc-before/, then the picture and its receipt take their place.
        Called before the farm's evidence is read, so that a restart never finds a picture beside the receipt of
        another. Without a journal: nothing."""
        j = self.RUN / 'qcact' / 'farm' / 'install.json'
        if mode(self.CFG) != 'act' or not j.is_file():
            return
        try:
            out, keep = self.FARM / 'out', self.FARM / 'qc-before'
            import evidence
            journal = _read(j)
            if not isinstance(journal, dict) or not isinstance(journal.get('frames'), list):
                raise lib.QuestionChanged('unreadable farm exchange journal')
            groups = _read(self.FARM / 'plan.json')['groups']
            def restore():
                for x in journal['frames']:
                    name = '%04d' % x['id']
                    if (_read(keep / (name + '.json')) or {}).get('sha256') != x['was'] or _digest(keep / (name + '.png')) != x['was']:
                        raise lib.QuestionChanged('changed original frame ' + name)
                    for ext in ('.png', '.json'):
                        _copy(keep / (name + ext), out / (name + ext))
                self.farm_evidence(groups)
                j.unlink()
                return journal['rollback']

            if journal.get('rollback'):
                return restore()
            for x in journal['frames']:
                name = '%04d' % x['id']
                cur = (_read(out / (name + '.json')) or {}).get('sha256')
                if cur == x['sha256'] and _digest(out / (name + '.png')) == x['sha256']:
                    continue
                if cur not in (x.get('was'), x['sha256']):
                    raise lib.QuestionChanged('unexpected farm frame ' + name)
                if not (Path(x['png']).is_file() and Path(x['json']).is_file()):
                    if (keep / (name + '.png')).is_file() and (keep / (name + '.json')).is_file():
                        for ext in ('.png', '.json'):
                            _copy(keep / (name + ext), out / (name + ext))
                    continue
                gi, f = divmod(x['id'], 1000)
                if not 1 <= gi <= len(groups):
                    raise lib.QuestionChanged('unknown replacement group ' + name)
                g = groups[gi - 1]
                row = _read(x['json']) or {}
                if (g.get('adopted') or f not in (g.get('pick') or range(1, g['frames'] + 1)) or
                        (row.get('frame'), row.get('shot'), row.get('f'), row.get('size'), row.get('blend_sha256'), row.get('sha256')) !=
                        (x['id'], g['sid'], f, [self.RX, self.RY], g['sha256'], x['sha256']) or row.get('adopted_from') or _digest(x['png']) != x['sha256']):
                    raise lib.QuestionChanged('changed replacement frame ' + name)
                evidence.picture(Path(x['png']), [self.RX, self.RY])
                for ext in ('.png', '.json'):
                    if not (keep / (name + ext)).exists() and (out / (name + ext)).is_file():
                        _copy(out / (name + ext), keep / (name + ext))
                _copy(x['png'], out / (name + '.png'))
                _copy(x['json'], out / (name + '.json'))
            try:
                self.farm_evidence(groups)
            except lib.QuestionChanged:
                raise
            except Exception as e:
                journal['rollback'] = 'farm refused the exchange (%s), original frames restored' % repr(e)[:160]
                _write(j, journal)
                return restore()
            j.unlink()
        except lib.QuestionChanged:
            raise
        except Exception as e:
            raise lib.QuestionChanged('cannot finish the farm exchange: %s' % e) from e


# ---------------------------------------------------------------- a film
def timecode(frame, fps=24):
    minutes, tenths = divmod(round(10 * (frame - 1) / float(fps)), 600)
    return '%d:%04.1f' % (minutes, tenths / 10)


def film(ns, res, by):
    """film.py, stage 3-cut, after the cut is made and its joins are judged: the findings of the cut's check are
    sorted against the plans of the scenes. Returns {} (config qc_act off, or no check) or {"qc_read": {...}} for
    the cut's record."""
    cfg = ns['CFG']
    if mode(cfg) == 'off' or not isinstance(res.get('qc'), dict):
        return {}
    try:
        return dict(qc_read=_film(ns, res, by, settings(cfg)))
    except lib.QuestionChanged:
        raise
    except Exception as e:
        ns['log']('quality check of the cut: reading left out:', repr(e)[:300])
        return dict(qc_read=dict(mode=mode(cfg), state='left', left=[dict(what='the reading of the quality check', why=repr(e)[:300])]))


def _film(ns, res, by, st):
    import lib
    run, pool, log = ns['RUN'], ns['POOL'], ns['log']
    folder = run / 'film'
    rec = dict(mode=st['mode'], state='left', left=[], spent=dict(judge_seats=0))
    current = folder / 'qc' / 'qc.json'
    check = res['qc']
    rep = _read(current) if check.get('rc') == 0 and check.get('report') == str(current) else None
    if not isinstance(rep, dict) or not isinstance(rep.get('findings'), list) or rep.get('frames') != res.get('frames'):
        rec['left'].append(dict(what='the quality check of the cut', why='it left no report (rc %s)' % res['qc'].get('rc')))
        return rec
    parts, at, firsts = res['parts'], 0, []
    for p in parts:
        firsts.append(at + 1)
        at += p['frames']
    tline, moments, shots = ns['film_timeline'](), {}, {}
    for scene in sorted({p['scene'] for p in parts}):
        con = _read(pool / scene / 'hand' / 'contracts.json') or {}
        letter = next(p['clip'] for p in parts if p['scene'] == scene).split('.')[0]
        for sid, ms in qcsort.planned(con, timeline=tline, letter=letter, data=data_events(pool / scene)).items():
            moments['%s.%s' % (letter, sid)] = ms
        for s in con.get('shots') or []:
            shots['%s.%s' % (letter, s.get('id'))] = s
    found = []
    for f in rep.get('findings') or []:
        if f.get('severity') != 'review':
            continue
        f = dict(f)
        span = f.get('frames') if isinstance(f.get('frames'), list) and len(f['frames']) == 2 else None
        if span is None and isinstance(f.get('time'), list):
            span = [f['time'][0] * 24 + 1, f['time'][1] * 24 + 1]
        if span is not None:
            i = max(k for k in range(len(parts)) if firsts[k] <= max(1, min(int(span[0]), at)))
            p = parts[i]
            a, b = (min(max(x, firsts[i]), firsts[i] + p['frames'] - 1) - firsts[i] + p['from'] for x in span)
            f.update(shot=p['clip'], scene=p['clip'].split('.')[0], run=p['scene'], film_frames=[int(span[0]), int(span[1])],
                     shot_frames=[a, b] if 'frames' not in f else [int(a), int(b)], timecode=timecode(span[0]))
            if 'frames' in f:
                f['pics'] = dict(dir=str(folder / 'seq'), fmt='%06d.png', a=int(span[0]), b=int(span[1]), lo=firsts[i], hi=firsts[i] + p['frames'] - 1)
        found.append(f)
    qcsort.sort(found, moments, st['margin'], cover=bool(ns['CFG'].get('time_preview_min', 0)))
    for f in found:
        if f.get('planned') and f.get('film_frames'):       # what is left of a gathered finding begins later in the film
            f['timecode'] = timecode(f['film_frames'][0])
    seat(found, [dict(s, id=k) for k, s in shots.items()], moments, dict(st, judge_min=ns['CFG']['judge_min']), rec, 'c', run / 'qcact' / 'seat', log)
    where = crops(found, folder / 'qc' / 'crops', lib.FF, rec=rec, log=log)
    more = lambda f: {k: f[k] for k in ('timecode', 'scene', 'run', 'film_frames') if k in f}     # noqa: E731
    rec['explained'] = qcsort.tally(found)['explained']
    rec['explained_by'] = explained_by(found, log)
    rec['unexplained'] = [listed(f, where.get(f.get('id')), **more(f)) for f in found if f['verdict'] == 'unexplained']
    act = st['mode'] == 'act'
    items = []
    for f in found:
        judged, mend = (f.get('seat') or {}).get('name'), act and f['class'] in ('content', 'render') and f.get('run')
        if f.get('rule') == 'seat':
            items.append(item('filmqc', f, 'report', 'explained', judged, f['seat']['reason'], f.get('run') or 'the cut'))
        elif f['verdict'] == 'unexplained':
            items.append(item('filmqc', f, 'address' if mend else 'report', 'repair' if mend else 'open', judged or 'qcsort',
                              ('a repair order for scene %s is written (RUN/repair); ' % f['run'] if mend else '') +
                              ((f.get('seat') or {}).get('reason') or 'no planned moment explains it'), f.get('run') or 'the cut', picture=where.get(f.get('id'))))
    if act:
        try:
            rec['repair'] = repair_orders(ns, [f for f in found if f['verdict'] == 'unexplained' and f['class'] in ('content', 'render') and f.get('run')], where, parts)
        except (OSError, ValueError) as e:
            rec['left'].append(dict(what='the repair orders', why=str(e)))
            for it in items:
                if it['state'] == 'repair':
                    it.update(state='left', by='qcact', why='could not write the repair orders: %s' % e)
        rest = [f for f in found if f['verdict'] == 'unexplained' and not (f['class'] in ('content', 'render') and f.get('run'))]
        if rest and isinstance(rec.get('repair'), dict):     # said, so that an order is not read as the repair of everything
            rec['repair']['not_ordered'] = [dict(id=f.get('id'), kind=f.get('kind'), why=(
                'a fault of the sound: no order is written for the sound' if f['class'] == 'sound' else 'only the delivery (the cut, the mix, the master) can repair it'
                if f['class'] == 'delivery' else 'it lies in no scene of the cut')) for f in rest]
    _told(rec, ledger(run, items, log, sweep=('filmqc', '', None)))
    lines = ['# The quality check of the cut, read against the plans of the scenes', '',
             '%d findings are explained by a planned moment: %s.' % (rec['explained']['count'], ', '.join('%s %d' % kv for kv in sorted(rec['explained']['by_rule'].items())) or 'none'),
             '%d are not explained:' % len(rec['unexplained']), '']
    lines += ['- %s  %s: %s%s' % (u.get('timecode', '-'), u['id'], u['text'], ' (`%s`)' % Path(u['crop']).name if u.get('crop') else '') for u in rec['unexplained']]
    if (rec.get('repair') or {}).get('command'):
        lines += ['', 'Repair orders: %s' % ', '.join(Path(o['file']).name for o in rec['repair']['orders']), '', '    ' + rec['repair']['command']]
    (folder / 'qc' / 'READ.md').write_text('\n'.join(lines) + '\n')
    rec['state'] = 'left' if rec['left'] else 'done'
    log('quality check of the cut, read: %d explained %s, %d not explained%s' % (rec['explained']['count'], rec['explained']['by_rule'], len(rec['unexplained']),
                                                                                  '; to repair them: ' + rec['repair']['command'] if (rec.get('repair') or {}).get('command') else ''))
    return rec


def repair_orders(ns, bad, where, parts):
    """RUN/repair/<scene run>.json for every scene with a picture finding that nothing explains: a row of the plan
    of a film revision (revfilm.check_plan: {"scene": letter, "notes": {shot: {"note", "kind", "stage"}}}), whose
    notes the scene level reads as it reads any revision note (revise.parse). Beside them: revision.json (all rows),
    brief.md (the brief of the revision: it asks for exactly these rows) and rev.json (the config of the revision
    run). Returns the files and the one command that starts the repair; nothing is started here."""
    run, here = ns['RUN'], c2vtree.ROOT
    out = run / 'repair'
    for old in (list(out.glob('*.json')) + [out / 'brief.md']) if out.is_dir() else []:
        old.unlink(missing_ok=True)                 # the orders of an earlier reading speak of another cut: none of them stays beside the new ones
    if not bad:
        return dict(orders=[])
    if any(f['run'] in ('rev', 'revision') for f in bad):
        raise ValueError('scene name collides with a revision file')
    out.mkdir(exist_ok=True)
    rows, orders = [], []
    for scene in sorted({f['run'] for f in bad}):
        mine = [f for f in bad if f['run'] == scene]
        notes = {}
        for sid in sorted({f['shot'].split('.', 1)[-1] for f in mine}):
            fs = [f for f in mine if f['shot'].split('.', 1)[-1] == sid]
            intro = ('The quality check of the finished film found %d place%s in this shot where the picture leaves its own course and nothing in the contract '
                     'plans it. Repair each one and change nothing else in the shot.\n' % (len(fs), '' if len(fs) == 1 else 's'))
            lines = ['- %s (film time %s)' % (qcsort.sentence(dict(f, shot=sid)), f.get('timecode', '?')) for f in fs]
            note = intro + '\n'.join(lines)
            if len(note) > 6000:                       # revfilm.check_plan caps each note
                lines = []
                for f in fs:
                    a, b = map(int, f['shot_frames'])
                    span = 'frame %d' % a if a == b else 'frames %d to %d' % (a, b)
                    lines.append('- %s: %s (film time %s)' % (span, f['kind'], f.get('timecode', '?')))
                note = intro + '\n'.join(lines)
            if len(note) > 6000:
                raise ValueError('too many QC locations for one revision note for %s %s' % (scene, sid))
            notes[sid] = dict(kind='qc', stage='fix', note=note)
        row = dict(scene=mine[0]['scene'], notes=notes)
        rows.append(row)
        _write(out / (scene + '.json'), dict(row, run=scene, findings=[dict(id=f.get('id'), timecode=f.get('timecode'), crop=where.get(f.get('id'))) for f in mine]))
        orders.append(dict(scene=mine[0]['scene'], run=scene, shots=sorted(notes), file=str(out / (scene + '.json'))))
    _write(out / 'revision.json', dict(scenes=rows, note='repairs asked by the quality check of the cut; nothing else changes'))
    brief = ['Repair what the quality check of the finished film found and no plan explains. Change nothing else: no insert, no trim, no other note.', '',
             'The plan is written already: `%s`. Take its rows as they are (the same scenes, the same shots, each note word for word, `"stage": "fix"`).' % (out / 'revision.json'), '']
    for r in rows:
        for sid, n in r['notes'].items():
            brief += ['## %s.%s' % (r['scene'], sid), '', n['note'], '']
    (out / 'brief.md').write_text('\n'.join(brief))
    letters = []
    for p in parts:
        if p['clip'].split('.')[0] not in letters:
            letters.append(p['clip'].split('.')[0])
    n = len(ns['CFG']['scene_runs']) or len(letters)
    name = run.name + '_repair'
    _write(out / 'rev.json', dict(adopt=str(run), revise_text=str(out / 'brief.md'), scene_runs=['%s_%d' % (name, i + 1) for i in range(n)]))
    return dict(orders=orders, revision=str(out / 'revision.json'), brief=str(out / 'brief.md'), config=str(out / 'rev.json'),
                command='%s %s film %s %s' % (here / 'tools' / 'launch.sh', ns['POOL'], name, out / 'rev.json'))
