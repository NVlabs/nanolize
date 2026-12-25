#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sources that stand still, and readings that run. Called by film.py and sched.py; every call is empty for a
film without spare frames and without readings.

1. The spare frames of a shot (`handle` in its group of the farm's plan) are rendered after the shot's own frames,
   by whichever worker is still on the scene's farm, so they arrive after the scene has ended: minutes later, or
   never. A film that counted them every time it looked had another list of sources before and after its edit.
   Here the film counts them once. settle() waits, for at most `edit_wait_min` minutes, until the work on them is
   over in every scene (each shot's worker has said how it ended, or all its pictures are there, or no worker is
   left on that farm: a closed farm gets no new one). Then settle() fixes the count of every shot in
   RUN/sources/spare.json: pictures that come later are not counted, and nothing is compared against them. The
   record says how long the film waited and which shots were still in work when the time was up. Only settle()
   writes that file: a tool that reads the shots of a film (tools/recut.py) gets the same counts and writes nothing.

2. A stop that names its reason. Every list of sources the film takes is kept under its fingerprint
   (RUN/sources/list-*.json), so that two lists can be compared: `edit sources changed` and `cut sources changed`
   say which scene and shot, which field and both values. When the film starts again, an edit that was made on an
   older list is kept if every range it uses is in the new list unchanged, and is set aside and made again
   otherwise (the stage record, the editor's sessions and the edit folder go to RUN/redo-<time>/, as a redo does
   it). Its replacement is held to the order of the shots that did not change (before(), in_order()). A film
   that was already cut is never made again by itself. A film without `edit_wait_min` keeps only
   the list its edit was made on (RUN/sources/edit-*.json), and only when a shot asks for spare frames: its edit
   stands when all that differs since is spare frames outside what the edit uses (late_spare), and any other
   difference stops it with its name.

3. Readings that run (timeline.py has the rules; here is what reads run folders). With `shot_readings` a scene
   keeps the `readings` of its shots' contracts, tells the sessions that write shots what to show and to state,
   and compares the statement (shot_<sid>_readings.py, one literal) with the contract when a version is locked.
   With `timeline_runs` a film lets its showrunner declare runs, switches `shot_readings` on in every scene,
   lists the readings for the editor and refuses a cut that plays one backwards.

Standard library only (numpy only to read a channel of a scene's data, and only when a reading names one)."""
import ast
import hashlib
import json
import math
import os
import re
import time
from pathlib import Path

import c2vtree
import runnames
import timeline as timelib

HERE = c2vtree.ROOT
FOLDER = 'sources'
DEAD_AFTER = 90.0                                    # as fq.DEAD_AFTER: a farm worker without a heartbeat for so long is gone
LISTS = {}                                           # every list of sources this process has taken, by its fingerprint
HOME = [None]                                        # the film run whose driver is at work in this process (taken() sets it): its lists are written down as they are taken


import fileio
from fileio import read_json_io_p as rj


def saved(path, default=None):
    """An absent record is expected on first use. A damaged one needs attention."""
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        return default


def wj(p, obj):
    fileio.write_json(p, obj, indent=1, ensure_ascii=False)          # whole or not at all


from fileio import fingerprint


def never(default):
    """For a call that must not stop a film or a scene by a fault of its own: any error gives default()."""
    def wrap(fn):
        def inner(*a, **k):
            try:
                return fn(*a, **k)
            except Exception:
                return default()
        inner.__name__, inner.__doc__ = fn.__name__, fn.__doc__
        return inner
    return wrap


# ---------------------------------------------------------------- 1. the spare frames, counted once

def sources_on(cfg):
    """The wait and source records are opt-in. Zero explicitly freezes immediately."""
    return cfg.get('edit_wait_min') is not None


def asked_of(g):
    try:
        return max(0, int(g.get('handle') or 0))
    except (TypeError, ValueError, AttributeError):
        return 0


def groups_of(run):
    plan = rj(Path(run) / 'farm' / 'plan.json', {}) or {}
    return plan.get('groups') if isinstance(plan, dict) and isinstance(plan.get('groups'), list) else []


def scene_key(run):
    """What the fixed counts of a scene hang on: the shots of its farm's plan with the spare frames each asks for,
    and the record of its farm stage. A scene whose farm is made again has another key, and its counts are fixed
    anew. None for a scene that asks for no spare frames: there is nothing to wait for and nothing to fix."""
    rows = [[str(g.get('sid')), g.get('frames'), asked_of(g), g.get('handle_asked')] for g in groups_of(run) if isinstance(g, dict)]
    if not any(r[2] for r in rows):
        return None
    farm = rj(Path(run) / 'stage' / '6-farm.json', {}) or {}
    return fingerprint([rows, farm.get('_start'), farm.get('_end')])


def workers(farm, now):
    """How many workers are on a farm: heartbeats (farm/workers/WID.hb) that are younger than DEAD_AFTER."""
    n = 0
    try:
        for p in (Path(farm) / 'workers').iterdir():
            try:
                if p.name.endswith('.hb') and now - p.stat().st_mtime < DEAD_AFTER:
                    n += 1
            except OSError:
                pass
    except OSError:
        pass
    return n


def there(out, fid):
    p = os.path.join(str(out), '%04d.png' % fid)
    try:
        # pworker publishes the receipt last. Until then even a complete PNG
        # can still be moved out of the cut by lookfarm.aside.
        return os.path.isfile(p) and os.path.getsize(p) > 0 and os.path.isfile(p[:-4] + '.json')
    except OSError:
        return False


def spare_open(run, now=None):
    """The shots of a scene whose spare frames may still come: [sid]. The work on a shot's spare frames is over
    when its worker has said how it ended (farm/handles/gNN.json, written last), or all of them are there, or no
    worker is left on the farm (nobody starts one for a farm whose own frames are complete, so what waits in
    farm/late then waits for ever)."""
    run, now = Path(run), time.time() if now is None else now
    farm, out = run / 'farm', []
    if (rj(farm / 'look.json', {}) or {}).get('state') == 'applied':     # the scene's look pass is over: a picture the farm publishes after it is set aside by the film (lookfarm.aside) and finished by nobody, so there is nothing to wait for
        return []
    alive = None
    for gi, g in enumerate(groups_of(run)):
        h = asked_of(g) if isinstance(g, dict) else 0
        if not h or (farm / 'handles' / ('g%02d.json' % gi)).is_file():
            continue
        try:
            base, n = (gi + 1) * 1000, int(g['frames'])
        except (KeyError, TypeError, ValueError):
            continue
        if all(there(farm / 'out', base + f) for k in range(1, h + 1) for f in (1 - k, n + k)):
            continue
        if alive is None:
            alive = workers(farm, now)
        if alive:
            out.append(str(g.get('sid')))
    return out


def finished(folder, fid, look):
    if not there(folder, fid):
        return False
    rec = rj(folder / ('%04d.json' % fid))
    if not isinstance(rec, dict) or rec.get('frame') != fid:
        return False
    return look.get('state') != 'applied' or rec.get('look_id') == look.get('look_id')


def counted(run):
    """The spare frames each shot of a scene has now: {sid: [there on both sides, asked]}. As film.clips_of counts
    them: one more while the next picture before the shot and the next one after it are both there."""
    out, folder = {}, Path(run) / 'farm' / 'out'
    look = rj(folder.parent / 'look.json', {}) or {}
    for gi, g in enumerate(groups_of(run)):
        h = asked_of(g) if isinstance(g, dict) else 0
        try:
            base, n = (gi + 1) * 1000, int(g['frames'])
        except (KeyError, TypeError, ValueError):
            continue
        if h:
            have = 0
            while have < h and finished(folder, base - have, look) and finished(folder, base + n + have + 1, look):
                have += 1
            out[str(g.get('sid'))] = [have, h]
    return out


def settle(run, pool, names, sc, cfg, log=print):
    """A write failure must be visible before the editor is charged."""
    return wait_and_fix(run, pool, names, sc, cfg, log)


def wait_and_fix(run, pool, names, sc, cfg, log=print):
    """Before the film takes its list of sources: wait until the work on the spare frames is over in every scene
    that asked for some, for at most `edit_wait_min` minutes a scene (counted from the first time the film asked,
    and kept over a restart of the driver). Returns the record, or None for a film without spare frames (nothing
    is written and nothing is said). A scene that is settled has its counts fixed, with whether its work was over
    or the time was up, which shots were still in work then, and how many spare frames each shot asked for."""
    run, pool = Path(run), Path(pool)
    path = run / FOLDER / 'spare.json'
    rec = saved(path, {})
    scenes = rec.setdefault('scenes', {})
    todo = {}
    for name in names:
        row = ((sc or {}).get('scenes') or {}).get(name) or {}
        key = scene_key(pool / name) if row.get('ok') else None
        if key is None:
            continue
        e = scenes.get(name)
        if not isinstance(e, dict) or e.get('key') != key:
            e = scenes[name] = dict(key=key, since=time.time())
            e['seen'] = {sid: v[0] for sid, v in counted(pool / name).items()}      # what is there when the film first asks: on disk with `since`
        if not e.get('ended'):
            todo[name] = e
    if not todo:
        return rec if scenes else None
    try:
        bound = max(0.0, float(cfg.get('edit_wait_min') or 0))
        if not math.isfinite(bound * 60):
            raise ValueError('non-finite wait')
    except (TypeError, ValueError, OverflowError):
        log('sources: invalid edit_wait_min, counting immediately')
        bound = 0.0
    rec['bound_min'] = bound
    wj(path, rec)                                    # `since` is on disk before the wait: a driver that is started again goes on counting
    said, watched = False, set()                     # watched: the scenes this driver has looked at while their time was still running
    while True:
        now = time.time()
        still = {name: spare_open(pool / name, now) for name in todo if not todo[name].get('ended')}
        wait, ended, noted = [], 0, False
        for name, shots in still.items():
            e = todo[name]
            left = e['since'] + bound * 60 - now
            got = counted(pool / name)
            if shots and left > 0:
                seen = {sid: v[0] for sid, v in got.items()}
                if e.get('seen') != seen:            # kept on disk: a driver that is started again after the time is up counts this, not what came since
                    e['seen'], noted = seen, True
                watched.add(name)
                wait.append(left)
                continue
            if left < 0 and name not in watched and isinstance(e.get('seen'), dict):
                # the time ran out while no driver looked (this one was started after it): what the last one saw in
                # time is counted, and a shot of which more has come since is named as still in work then
                more = [sid for sid, v in got.items() if v[0] > int(e['seen'].get(sid) or 0)]
                got = {sid: [min(v[0], int(e['seen'].get(sid) or 0)), v[1]] for sid, v in got.items()}
                shots = sorted(set(shots) | set(more))
            e.update(ended=now, waited_s=round(max(0.0, now - e['since']), 1), state='bound' if shots else 'closed', open=shots,
                     shots={sid: v[0] for sid, v in got.items()}, asked={sid: v[1] for sid, v in got.items()})
            # The farm may have had to reduce the original request to fit the
            # picture numbers. Keep that distinction without waiting for impossible work.
            for group in groups_of(pool / name):
                if group.get('handle_asked'):
                    sid = str(group['sid'])
                    planned = e.setdefault('planned', e['asked'].copy())
                    planned[sid] = asked_of(group)
                    e['asked'][sid] = int(group['handle_asked'])
                    e['shots'].setdefault(sid, 0)
            ended += 1
        if ended or noted:
            wj(path, rec)                            # a scene that is settled stays settled over a restart
        if not wait:
            break
        if not said:
            said = True
            log('sources: spare frames are still being rendered for %s: the film waits for them, at most %g min (edit_wait_min)'
                % (', '.join('%s (%s)' % (n, ' '.join(s)) for n, s in sorted(still.items()) if s and not todo[n].get('ended')), bound))
        time.sleep(min(15.0, min(wait)))
    late = {n: e['open'] for n, e in sorted(todo.items()) if e['state'] == 'bound'}
    log('sources: the spare frames of %d scene(s) are counted now, after %.0f s%s' % (
        len(todo), max(e['waited_s'] for e in todo.values()),
        '; the time was up with these shots still in work, whose later pictures are not counted: %s' % late if late else ''))
    return rec


class Spare:
    """The counts the film has fixed, for one pass over its sources (film.clips_of). Read, never written."""

    def __init__(self, run, pool):
        self.pool = Path(pool)
        self.rec = saved(Path(run) / FOLDER / 'spare.json', {})
        self.keys = {}

    def entry(self, name):
        e = (self.rec.get('scenes') or {}).get(name) if isinstance(self.rec, dict) else None
        if not isinstance(e, dict) or not e.get('ended'):
            return None
        if name not in self.keys:
            self.keys[name] = scene_key(self.pool / name)
        return e if e.get('key') == self.keys[name] else None


def spare(run, pool):
    return Spare(run, pool)


def count(sp, name, sid, have):
    """The spare frames of a shot that count: as many as are there now, and never more than were there when the
    film fixed the count. A scene the film has not settled (a film made before this, a scene whose farm was made
    again since) counts what is there."""
    e = sp.entry(name)
    fixed = (e.get('shots') or {}).get(str(sid)) if e else None
    try:
        return int(have) if fixed is None else min(int(have), int(fixed))
    except (TypeError, ValueError):
        return have


@never(dict)
def report(run):
    """For the record of the cut: what the film did about spare frames ({} for a film without any)."""
    rec = rj(Path(run) / FOLDER / 'spare.json')
    if not isinstance(rec, dict) or not rec.get('scenes'):
        return {}
    out = dict(bound_min=rec.get('bound_min'), scenes={})
    for name, e in sorted(rec['scenes'].items()):
        if isinstance(e, dict) and e.get('ended'):
            out['scenes'][name] = dict(state=e.get('state'), waited_s=e.get('waited_s'), open=e.get('open') or [], counted=e.get('shots') or {},
                                       asked=e.get('asked') or {})
            if 'planned' in e:
                out['scenes'][name]['planned'] = e['planned']
    return dict(spare=out)


# ---------------------------------------------------------------- 2. lists of sources, and a stop that names its reason

def identify(c):
    """Track the files an edit can use. Body receipts have already passed
    evidence.farm or lanerun.clip. Verify handles here, since neither checks them."""
    import evidence
    folder, base, n = Path(c['dir']), c['base'], c['frames']
    hashes = {}
    for f in range(1, n + 1):
        hashes[str(f)] = json.loads((folder / ('%04d.json' % (base + f))).read_text())['sha256']
    for k in range(1, c.get('handle', 0) + 1):
        pair = {}
        for f in (1 - k, n + k):
            path = folder / ('%04d.png' % (base + f))
            rec = rj(path.with_suffix('.json')) or {}
            if (rec.get('frame'), rec.get('f'), rec.get('shot')) != (base + f, f, c['sid']):
                break
            if path.is_symlink() or rec.get('sha256') != evidence.digest(path):
                break
            pair[str(f)] = rec['sha256']
        if len(pair) != 2:
            c['handle'] = k - 1
            break
        hashes.update(pair)
    c['pictures'] = hashes


def remembering(slate, cfg=None):
    """film.slate, which also keeps the list a fingerprint is of: in memory, and on disk once the film's driver is
    at work (taken() below), so that the list an edit was made on is there even when the driver dies right after
    the edit. A tool that only reads a film (tools/recut.py) writes nothing. A film without `edit_wait_min` keeps
    in memory only a list in which a shot asks for spare frames, and writes none here (late_spare() below writes
    the one its edit was made on, under another name)."""
    full = cfg is None or sources_on(cfg)

    def remembered(show, clips):
        fp = slate(show, clips)
        if full or any('handle' in c for c in clips):
            LISTS[fp] = clips
        if full and HOME[0] is not None:
            keep_list(HOME[0], fp)
        return fp
    return remembered


def list_path(run, fp):
    return Path(run) / FOLDER / ('list-%s.json' % str(fp)[:16])


def keep_list(run, fp):
    if fp and fp in LISTS and not list_path(run, fp).exists():
        wj(list_path(run, fp), dict(slate=fp, clips=LISTS[fp]))


def list_of(run, fp):
    """The list of sources with this fingerprint, or None when it was not kept."""
    if fp in LISTS:
        return LISTS[fp]
    rec = saved(list_path(run, fp)) if fp else None
    return rec['clips'] if isinstance(rec, dict) and rec.get('slate') == fp and isinstance(rec.get('clips'), list) else None


WORDS = dict(handle='spare frames', delivery='the fingerprint of the scene\'s rendered frames', frames='length in frames', dir='the folder of its pictures',
             base='the number of its first picture', offset='its place in the scene\'s sound', sound='the scene\'s sound', readings='the readings it shows')


def short(v):
    s = v if isinstance(v, str) else json.dumps(v, sort_keys=True, ensure_ascii=False)
    if isinstance(v, str) and re.fullmatch(r'[0-9a-f]{40,}', v):
        return v[:12] + '...'
    return s if len(s) <= 70 else s[:67] + '...'


def differences(old, new):
    """What differs between two lists of sources: [dict(clip, scene, shot, field, was, now)]. field is None for a
    shot that is in one list only, 'order' for the same shots in another order."""
    out, aggregate = [], {}
    bo, bn = {c['id']: c for c in old}, {c['id']: c for c in new}
    for cid in list(bo) + [k for k in bn if k not in bo]:
        o, n = bo.get(cid), bn.get(cid)
        c = n or o
        row = dict(clip=cid, scene=c.get('scene'), shot=c.get('sid'))
        if o is None or n is None:
            out.append(dict(row, field=None, was='there' if o else 'not there', now='there' if n else 'not there'))
            continue
        for k in sorted(set(o) | set(n)):
            if o.get(k) != n.get(k):
                if k == 'delivery' and 'pictures' in o and 'pictures' in n:
                    # This hash is shared by every shot. Reporting it for each one
                    # can fill the three displayed differences with unchanged shots.
                    aggregate[row['scene']] = dict(row, field=k, was=o.get(k), now=n.get(k))
                elif k == 'pictures' and k in o and k in n:
                    # The count already accounts for outer frames gained or lost.
                    for f in sorted(o[k].keys() & n[k].keys(), key=int):
                        if o[k][f] != n[k][f]:
                            out.append(dict(row, field='frame ' + f, was=o[k][f], now=n[k][f]))
                            break
                else:
                    out.append(dict(row, field=k, was=o.get(k), now=n.get(k)))
    for scene, row in aggregate.items():
        if not any(d['scene'] == scene for d in out):
            out.append(row)
    if not out and [c['id'] for c in old] != [c['id'] for c in new]:
        out.append(dict(clip=None, scene=None, shot=None, field='order', was=[c['id'] for c in old], now=[c['id'] for c in new]))
    return out


def named(diffs, was='before', now='now', most=3):
    """Differences as a sentence: which scene and shot, which field, both values."""
    said = []
    for d in diffs[:most]:
        if d['field'] == 'order':
            said.append('the order of the shots: %s %s, %s %s' % (short(d['was']), was, short(d['now']), now))
        elif d['field'] is None:
            said.append('scene %s shot %s (`%s`): %s %s, %s %s' % (d['scene'], d['shot'], d['clip'], d['was'], was, d['now'], now))
        else:
            word = WORDS.get(d['field'])
            said.append('scene %s shot %s (`%s`): %s %s %s, %s %s' % (d['scene'], d['shot'], d['clip'], ('%s (`%s`)' % (word, d['field'])) if word
                                                                   else '`%s`' % d['field'], short(d['was']), was, short(d['now']), now))
    more = len(diffs) - len(said)
    return '; '.join(said) + (' (and %d more difference%s)' % (more, '' if more == 1 else 's') if more > 0 else '')


def unchanged(ranges, old, new):
    """Is every range in the new list as it was in the old one? ranges: [{clip, from, to}]. The same shots in the
    same order; each shot a range uses the same in every field but the count of its spare frames; and the range
    inside what the shot has now."""
    if [c['id'] for c in old] != [c['id'] for c in new]:
        return False
    bo, bn = {c['id']: c for c in old}, {c['id']: c for c in new}
    for x in ranges:
        o, n = bo.get(x.get('clip')), bn.get(x.get('clip'))
        if o is None or n is None:
            return False
        h = asked_of(n)
        a, b = int(x['from']), int(x['to'])
        if a < 1 - h or b > int(n['frames']) + h or b < a:
            return False
        ignore = {'handle'}
        if 'pictures' in o and 'pictures' in n:
            # Delivery is one hash of the entire scene, including unused shots.
            ignore.update(('delivery', 'pictures'))
            for f in range(a, b + 1):
                old_hash = o['pictures'].get(str(f))
                if not old_hash or old_hash != n['pictures'].get(str(f)):
                    return False
        if {k: v for k, v in o.items() if k not in ignore} != {k: v for k, v in n.items() if k not in ignore}:
            return False
    return True


def set_aside(run, ed, why, log=print, changed=()):
    """Move the edit of a film aside so that its stage runs again: the editor's sessions with their task and result
    records and the edit folder, then the stage's record (last: a driver that is killed in between finds the edit
    still there and moves the rest when it starts again). Where it went, why, and which shots have changed since is
    kept for the editor who replaces it (before()). Returns the folder."""
    run = Path(run)
    stem = 'redo-' + time.strftime('%m%d-%H%M%S')
    dst, k = run / stem, 1
    while dst.exists():
        k += 1
        dst = run / ('%s-%d' % (stem, k))
    names = list(dict.fromkeys([str(t.get('name')) for t in (ed or {}).get('tries') or [] if isinstance(t, dict) and t.get('name')] + ['edit', 'edit2']))
    moves = []
    # A worker can die after publishing done but before unlinking its claim.
    # Leaving that file here would make lib._queued suppress the replacement.
    bases = {pre + name + '.json' for name in names for pre in ('c_', 'g_')}
    for sub in ('todo', 'run'):
        for q in (run / 'q' / sub).glob('*'):
            if q.name.partition('@')[0] in bases or q.name.startswith('.take.') and q.name.endswith(tuple(bases)):
                moves.append((q, dst / 'q' / sub / q.name))
    for n in names:
        moves += [(run / 's' / n, dst / 's' / n), (run / 'tasks' / (n + '.json'), dst / 'tasks' / (n + '.json')),
                  (run / 'q' / 'done' / (n + '.json'), dst / 'done' / (n + '.json'))]
    moves += [(run / 'edit', dst / 'edit'), (run / 'stage' / '.3-edit.start', dst / 'stage' / '.3-edit.start'),
              (run / 'stage' / '3-edit.json', dst / 'stage' / '3-edit.json')]
    marker = run / FOLDER / 'moving.json'
    wj(marker, [[str(s.relative_to(run)), str(d.relative_to(run))] for s, d in moves])
    wj(run / FOLDER / 'again.json', dict(into=dst.name, why=str(why), changed=sorted(set(changed))))
    moved = 0
    for src, d in moves:
        if src.exists() or src.is_symlink():
            d.parent.mkdir(parents=True, exist_ok=True)
            os.rename(src, d)
            moved += 1
    marker.unlink()
    try:
        import records
        records.event(run, 'stage', stage='3-edit', what='again', why=str(why)[:300], into=dst.name)
    except Exception:
        pass
    log('sources: the edit was made on a list of sources that has changed in what it uses (%s): %d things moved into %s, the edit is made again'
        % (why, moved, dst.name))
    return dst


def taken(run, current, log=print):
    """Restore a partially moved edit before comparing it with today's inputs.
    The move of 3-edit.json commits the set-aside. A later restart must never
    find that record with only some of its sessions or journals."""
    run = Path(run)
    marker = run / FOLDER / 'moving.json'
    if marker.exists():
        if (run / 'stage/3-edit.json').exists():
            for src, dst in reversed(json.loads(marker.read_text())):
                saved = run / dst
                if saved.exists() or saved.is_symlink():
                    if (run / src).exists() or (run / src).is_symlink():
                        raise RuntimeError('cannot restore the interrupted edit: ' + src)
                    os.rename(saved, run / src)
        marker.unlink()
    return look_back(run, current, log)


def look_back(run, current, log=print):
    """After the film has taken its list of sources (fingerprint `current`) and before its edit: the list is
    written down, and an edit or a cut that was made on an older list is looked at. Returns the fingerprint the
    film goes on with.

    Nothing made yet, or made on this list: `current`. Made on an older list, and every range the edit and the cut
    use is in the new list unchanged (unchanged() above): the older fingerprint, so that both are kept as they are.
    Otherwise an edit without a cut is set aside, to be made again on the new list; where a cut was made, nothing
    is moved and the checks that follow stop the film with the reason."""
    if current is None:
        return None
    run = HOME[0] = Path(run)
    keep_list(run, current)
    new = LISTS.get(current)
    ed, cut = saved(run / 'stage' / '3-edit.json'), saved(run / 'stage' / '3-cut.json')
    ed = ed if isinstance(ed, dict) and ed.get('ok') and ed.get('slate') else None
    cut = cut if isinstance(cut, dict) else None
    base = ed['slate'] if ed else ((cut or {}).get('source_slate') or
                                    ((rj(run / FOLDER / 'cut.json', {}) or {}).get('slate') if cut else None))
    if not base or base == current or new is None:
        return current
    old = list_of(run, base)
    if old is None:
        if cut is not None:                          # a film that was already cut: the checks that follow stop it with the sentence that says what to move aside by hand
            return current
        raise RuntimeError('the list of sources the edit was made on was not kept (%s), so the film cannot tell whether the edit still holds, and it '
                           'does not pay for another one by itself. To have it made again, move aside by hand, inside the film\'s run folder: '
                           'stage/3-edit.json, stage/.3-edit.start, the folder edit/, and s/NAME with tasks/NAME.json and q/done/NAME.json for '
                           'NAME = edit and edit2; then start the film with --resume' % list_path(run, base))
    what = 'the edit' + (' and the cut' if cut else '') if ed else 'the cut'
    try:
        ranges = list(ed['edl'] if ed else []) + [{'clip': p['clip'], 'from': p['from'], 'to': p['to']} for p in (cut or {}).get('parts') or []]
        same = unchanged(ranges, old, new)
    except (KeyError, TypeError, ValueError):
        same = False
    if same:
        d = differences(old, new)
        log('sources: the list of sources is not the one %s was made on, but nothing it uses has changed (%s): kept as made'
            % (what, named(d, 'then', 'now') if d else 'no difference in the shots'))
        return base
    if cut is None and ed:
        d = differences(old, new)
        changed = [x['clip'] for x in d if x['clip']] or [c['id'] for c in new]        # (no shot named: the film has them in another order now)
        set_aside(run, ed, named(d, 'when the edit was made', 'now'), log, changed)
    return current


def before(run):
    """What the editor gets who replaces an edit that was set aside: dict(files, note, cut, changed). All empty for a
    first edit, whose question stays as it was."""
    rec = rj(Path(run) / FOLDER / 'again.json') or {}
    old = Path(run) / str(rec.get('into') or '-')
    cut = (rj(old / 'stage' / '3-edit.json') or {}).get('edl')
    if not cut or not (old / 'edit' / 'edit.json').is_file():
        return dict(files=[], note='', cut=[], changed=[])
    files = [(old / 'edit' / a, b) for a, b in (('edit.json', 'EARLIER.json'), ('EDIT.md', 'EARLIER.md')) if (old / 'edit' / a).is_file()]
    return dict(files=files, note=section('AGAIN', WHY=rec['why']), cut=cut, changed=rec.get('changed') or [])


def in_order(was, edl, notes, last):
    """A cut that replaces one which was set aside plays the shots that did not change since in the order they had. That
    order can carry what no list of shots tells an editor (a clock on the wall, a light that goes down), and nobody
    asked for another one. The first editor who turns such shots round is refused and the next one is told which;
    the last one's cut is taken, because the film would have none otherwise, and its notes say what it turned.
    Returns (edl, notes) as film.check_edl does."""
    place = {}
    for x in was['cut']:
        place.setdefault(x['clip'], len(place))
    now = [c for c in dict.fromkeys(x['clip'] for x in edl or []) if c in place and c not in was['changed']]
    turned = ['`%s` before `%s`' % (a, b) for a, b in zip(now, now[1:]) if place[a] > place[b]]
    if not turned:
        return edl, notes
    why = 'it plays %s; the accepted cut that it replaces (EARLIER.json) has them the other way round, and these shots have not changed since' % ', '.join(turned[:6])
    return (edl, list(notes) + [why]) if last else (None, why)


RESUME = ('. When the film is started again (--resume) it takes its list anew: an edit whose every range is unchanged in it is kept, '
          'an edit that uses something that changed is made again')
# What has to go aside by hand. A session folder that stays keeps its question (lib.new_session): asked again with other sources it is
# refused ("session inputs changed"), which the film driver takes for a failure. So the sessions are named too, with their two records.
SEATS = 'with its two records (s/NAME with tasks/NAME.json and q/done/NAME.json'
BY_HAND = ('The film was already cut: its edit and its cut are not made again by themselves, and a plain --resume stops here again. To have both '
           'made again, move aside by hand, inside the film\'s run folder: stage/3-edit.json and stage/3-cut.json (and stage/.3-edit.start, '
           'stage/.3-cut.start), the folders edit/ and film/, and every session of the edit and of the cut ' + SEATS + ', for NAME = edit, edit2 '
           'and every cont_*); then start the film with --resume. A session folder that stays is asked its old question, and the film fails with '
           '"session inputs changed"')
BY_HAND_CUT = ('The film was already cut: it is not cut again by itself, and a plain --resume stops here again. To have it cut again, move aside '
               'by hand, inside the film\'s run folder: stage/3-cut.json (and stage/.3-cut.start), the folder film/, and every session of the cut '
               + SEATS + ', for every NAME = cont_*); then start the film with --resume. A session folder that stays is asked its old question, '
               'and the film fails with "session inputs changed"')


def check_live(run, ed, clips, Blocked):
    "The cut just reopened the sources, possibly minutes after the editor."
    if not ed or not ed.get('ok') or not ed.get('slate'):
        return
    old = list_of(run, ed['slate'])
    if old is None:
        raise Blocked('missing list for the accepted edit')
    if not unchanged(ed['edl'], old, clips):
        raise Blocked('edit sources changed: ' + named(differences(old, clips), 'when edited', 'at the cut') + RESUME)


def late_spare(run, cfg, ed, current, look, mark, Blocked, log=print):
    """film.main, between the edit and the cut of a film that does not count its spare frames once (no
    `edit_wait_min`: with it taken() and edit_made() do this and more). Spare frames come after their scene has
    ended, so such a film can take one list of sources and find its edit made on another that differs in nothing
    but how many spare frames some shots have. It used to stop there ("edit sources changed"), and again at every
    resume, with a valid edit in hand. So the list an edit was made on is kept when a shot in it asks for spare
    frames (RUN/sources/edit-*.json; a film without any keeps nothing), and where the film's list is another one
    the edit's list is compared with the shots as they are now (look(); mark(clips) is the film's fingerprint of
    a list).

    True: the shots as they are now, given the counts of spare frames the editor saw, are the list of the edit
    (the same fingerprint, so the same in everything the film's fingerprint holds), and every range the edit uses
    is inside what its shot has now (unchanged() above). The edit stands, and the film goes on with its list.
    Anything else that differs in the shots stops the film as before, and the stop names it. False where there is
    nothing to compare: the lists are one, or the edit's was not kept (an edit made before this: the old stop
    follows)."""
    if sources_on(cfg) or current is None or not isinstance(ed, dict) or not ed.get('ok') or not ed.get('slate'):
        return False
    fp = ed['slate']
    # under a name of its own: a list-*.json is the list of a film with `edit_wait_min`, whose shots carry the hashes of their pictures
    path = Path(run) / FOLDER / ('edit-%s.json' % str(fp)[:16])
    if any('handle' in c for c in LISTS.get(fp) or []) and not path.exists():
        wj(path, dict(slate=fp, clips=LISTS[fp]))    # first of all: a driver that is started again finds it
    if fp == current:
        return False
    old = LISTS.get(fp)
    if old is None:
        rec = rj(path, {}) or {}
        old = rec.get('clips') if rec.get('slate') == fp else None
    if not isinstance(old, list):
        return False
    new = look()                                     # (a stop of its own, a missing frame, is not caught here)
    try:
        then = {c['id']: c.get('handle') for c in old}
        as_seen = [dict(c, handle=then[c['id']]) if 'handle' in c and then.get(c['id']) is not None else c for c in new]
        same = mark(as_seen) == fp and unchanged(ed['edl'], as_seen, new)
        diffs = differences(old, new)
        # for the stop: a count that differs is named only where the edit no longer fits into it (asked of the old
        # list with today's counts, which differs from the old list in nothing else)
        now = {c['id']: c.get('handle') for c in new}
        probe = [dict(c, handle=now[c['id']]) if now.get(c['id']) is not None else c for c in old]
        told = [d for d in diffs if d['field'] != 'handle' or not unchanged([x for x in ed['edl'] if x.get('clip') == d['clip']], old, probe)]
    except (KeyError, TypeError, ValueError):       # a list or an edit that cannot be read: the old stop follows
        return False
    if same:
        log('sources: the list of sources is not the one the edit was made on, but all that has changed is spare frames that came since, '
            'outside what the edit uses (%s): kept as made' % (named(diffs, 'then', 'now') if diffs else 'no difference in the shots since the edit'))
        return True
    if diffs:
        raise Blocked('edit sources changed: ' + named(told or diffs, 'when the edit was made', 'now'))
    return False


def edit_made(run, ed, current, Blocked):
    """After the stage of the edit. An edit that was made on another list than the film took is refused with the
    reason: which scene and shot, which field, both values. (A fault in working out the reason stops nothing
    here: the film's own comparison follows and stops it without one.)"""
    if isinstance(ed, dict) and ed.get('ok'):        # an edit that was set aside has its replacement: nothing is held to it any more
        (Path(run) / FOLDER / 'again.json').unlink(missing_ok=True)
    try:
        why = edit_reason(run, ed, current)
    except Exception:
        return
    if why:
        raise Blocked(why)


def edit_reason(run, ed, current):
    if current is None or not isinstance(ed, dict) or not ed.get('ok'):
        return None
    fp = ed.get('slate')
    keep_list(run, fp)
    if fp == current:
        return None
    a, b = list_of(run, current), list_of(run, fp)
    cut = bool((rj(Path(run) / 'stage' / '3-cut.json') or {}).get('parts'))      # an older edit of which a cut was made: taken() moved nothing, and will move nothing at a resume
    if a is None or b is None:
        return 'edit sources changed (the list the edit was made on was not kept, so what changed cannot be named)' + ('. ' + BY_HAND if cut else RESUME)
    if cut:
        return 'edit sources changed: %s. %s' % (named(differences(b, a), 'when the edit was made', 'now'), BY_HAND)
    return 'edit sources changed: %s' % named(differences(a, b), 'in the list the film took', 'in the list the edit was made on a moment later') + RESUME


def cut_made(run, cut, request, current, ed, Blocked):
    """After the stage of the cut. A cut that is not the cut of these sources and this edit is refused with the
    reason. (As for the edit: a fault in working it out stops nothing here.)"""
    try:
        why = cut_reason(run, cut, request, current, ed)
    except Exception:
        return
    if why:
        raise Blocked(why)


def cut_reason(run, cut, request, current, ed):
    if current is None or not isinstance(cut, dict):
        return None
    path = Path(run) / FOLDER / 'cut.json'
    was = rj(path, {}) or {}
    if cut.get('request') == request:
        if was.get('request') != request:
            wj(path, dict(request=request, slate=current, edit=(ed or {}).get('slate') if isinstance(ed, dict) else None))
        return None
    if cut.get('source_slate'):
        was = dict(request=cut.get('request'), slate=cut['source_slate'])
    why = 'what the cut was made of was not written down, so what changed cannot be named'
    if was.get('request') == cut.get('request') and was.get('slate'):
        a, b = list_of(run, was['slate']), list_of(run, current)
        if was['slate'] == current:
            why = 'the sources are those of the cut, but the edit is not the one it was made from (it was made again after the cut)'
        elif a is not None and b is not None:
            why = named(differences(a, b), 'when the cut was made', 'now')
    return 'cut sources changed: %s. %s' % (why, BY_HAND_CUT)


# ---------------------------------------------------------------- 3. readings that run

def on(cfg):
    """Does this scene register readings (`shot_readings`: true, or the list of the runs that are declared)?"""
    return bool((cfg or {}).get('shot_readings'))


def film_on(cfg):
    return bool((cfg or {}).get('timeline_runs', False))


def declared(cfg):
    v = (cfg or {}).get('shot_readings')
    return timelib.load_runs(v)[0] if isinstance(v, list) else []


@never(dict)
def shot_row(s, cfg):
    """sched.norm_contracts: the readings a shot registers, kept only where the scene registers them ({} otherwise)."""
    if not on(cfg) or not isinstance(s, dict):
        return {}
    got = timelib.shot_readings(s.get('readings'))[0]
    return dict(readings=got) if got else {}


@never(dict)
def contract_runs(c, shots, cfg, log=print):
    """sched.norm_contracts: the runs of the handed contract ({} when there are none): what the film or the config
    declares, then what the lead declared beside "shots". Says what could not be read, and where a reading runs
    back in the order of the plan (the plan review shows it to the sessions that follow)."""
    if not on(cfg):
        return {}
    runs = declared(cfg)
    own, notes = timelib.load_runs(c.get('runs') if isinstance(c, dict) else None)
    runs += [r for r in own if r['name'] not in {x['name'] for x in runs}]
    for s in (c.get('shots') or []) if isinstance(c, dict) else []:
        if isinstance(s, dict):
            notes += timelib.shot_readings(s.get('readings'))[1]
    try:
        back = timelib.plan_readings(scene_clips(dict(shots=shots, runs=runs)))
    except Exception as e:                           # the plan is not stopped for it
        back = ['(not compared: %r)' % e]
    for n in notes + ['in the order of the plan ' + b for b in back]:
        log('readings:', n)
    return dict(runs=runs) if runs else {}


def scene_clips(con, run=None, letter='-', handles=None):
    """The shots of a contract as the timeline's checks read them: id, frames, and the readings with what the
    contract declares of their runs (order, slack, unit; `reset` where the run may start again at this shot). A
    reading that follows a channel of the scene's data gets its values from RUN/set/data, when the data is there."""
    runs = {r['name']: r for r in (con.get('runs') or []) if isinstance(r, dict) and r.get('name')}
    out, before = [], 0
    for s in con.get('shots') or []:
        rows = []
        for r in s.get('readings') or []:
            r = dict(r)
            if 'channel' in r:
                # A name binds to the data even if the file also contains estimates.
                r.pop('from', None)
                r.pop('to', None)
                if run is not None:
                    try:
                        data = Path(run) / 'set' / 'data'
                        n, fps = int(s['frames']), con.get('fps', 24)
                        if handles is None:           # only the endpoints go into the statement
                            r['from'], r['to'] = from_data(data, r['channel'], before, n, fps)
                        else:                         # the film may cut at any displayed frame
                            h = handles.get(s['id'], 0)
                            r['from'], r['to'], r['samples'] = from_data(data, r['channel'], before, n, fps, handle=h)
                    except (OSError, KeyError, ValueError, TypeError, OverflowError):
                        pass  # keep the unresolved name so both lock and cut can refuse it
            d = runs.get(r.get('run'))
            if d:
                r.update(order=d['order'])
                if d.get('slack'):
                    r['slack'] = d['slack']
                if d.get('unit'):
                    r['unit'] = d['unit']
                if s.get('id') in (d.get('resets') or []):
                    r['reset'] = True
            rows.append(r)
        e = dict(id=s.get('id'), letter=letter, frames=int(s.get('frames') or 1))
        if rows:
            e['readings'] = rows
        out.append(e)
        before += e['frames']
    return out


def from_data(folder, channel, frames_before, frames, fps=24.0, *, handle=None):
    """What a channel of a scene's data reads at the first and at the last frame of a shot: (first, last). The data
    is the folder with channels.npz (`rate`, `t0`, `c_<name>`) on the scene's one clock: frame f of a shot with B
    frames of earlier shots before it is at (B + f - 1) / fps seconds. Between two samples the value goes evenly;
    With a handle count, also return the frame samples, padded equally on both sides. A spare outside the
    archive is unavailable. Missing coverage of the body is an error."""
    import numpy as np
    with np.load(os.path.join(str(folder), 'channels.npz'), allow_pickle=False) as z:
        rate, t0 = float(z['rate']), float(z['t0'])
        a = np.asarray(z['c_' + str(channel)], dtype=np.float64)
    if not math.isfinite(rate) or rate <= 0 or not math.isfinite(t0) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('invalid data clock for channel %s' % channel)
    if a.ndim != 1 or not len(a) or not np.isfinite(a).all():
        raise ValueError('channel %s needs a finite scalar at every step' % channel)

    def at(t):
        x = (t - t0) * rate
        margin = 8 * math.ulp(float(len(a)))
        if not math.isfinite(x) or x < -margin or x > len(a) - 1 + margin:
            raise ValueError('%.3f s is outside what the data covers' % t)
        x = min(max(x, 0.0), len(a) - 1.0)
        i = int(x)
        j = min(i + 1, len(a) - 1)
        return float(a[i] * (1 - (x - i)) + a[j] * (x - i))
    endpoints = at(frames_before / float(fps)), at((frames_before + frames - 1) / float(fps))
    if handle is None:
        return endpoints
    samples = []
    for i in range(-handle, frames + handle):
        try:
            samples.append(at((frames_before + i) / float(fps)))
        except ValueError:
            if 0 <= i < frames:
                raise
            samples.append(None)
    return (*endpoints, samples)


def section(tag, **kw):
    """A part of roles/READINGS.md, with its names filled in."""
    m = re.search(r'<!--%s-->\n?(.*?)<!--/%s-->' % (tag, tag), (HERE / 'roles' / 'READINGS.md').read_text(), re.S)
    t = m.group(1).rstrip('\n') if m else ''
    for k, v in kw.items():
        t = t.replace('@%s@' % k, str(v))
    return t


def run_line(r):
    goes = dict(up='it only goes up', down='it only goes down', any='it may go either way')[r['order']]
    return '- `%s`: %s%s%s' % (r['name'], goes, (', counted in %s' % r['unit']) if r.get('unit') else '', (': ' + r['what']) if r.get('what') else '')


def reading_line(r):
    if 'from' not in r:
        return '- `%s`: what channel `%s` of the scene\'s data reads at the shot\'s first frame and at its last' % (r['run'], r.get('channel'))
    unit = r.get('unit') or ''
    return '- `%s`: %s at the first frame, %s at the last%s%s' % (
        r['run'], timelib.told(r['from'], unit), timelib.told(r['to'], unit), (' (a viewer reads "%s" at the first frame)' % r['shows']) if r.get('shows') else '',
        (': what channel `%s` of the scene\'s data reads there' % r['channel']) if r.get('channel') else '')


def note(name, contract, kw, cfg, run=None):
    """sched.role: the text to put after the text of a role ('' for nearly everybody). The session that writes the
    contract is told how to register readings (a lead; the one session of a solo scene, whatever its role file is
    called: sched.py fills that role with SOLO_MIN); a session that writes a shot whose contract has some is told
    the values and the file to state them in. run: the scene's run, for a reading that follows a channel of its
    data."""
    try:
        if not on(cfg):
            return ''
        runs = declared(cfg)
        lead = section('LEAD', DECLARED=section('DECLARED', RUNS='\n'.join(run_line(r) for r in runs)) if runs else '')
        if name == 'LEAD.md':
            return lead
        if name == 'SOLO.md' or 'SOLO_MIN' in (kw or {}):
            return lead + section('SOLO')
        if name in runnames.SHOT_ROLES and (kw or {}).get('SID'):
            con = contract if isinstance(contract, dict) else (rj(contract, {}) or {})
            rows = next((c.get('readings') for c in scene_clips(con, run) if c['id'] == kw['SID']), None) or []
            if rows:
                lit = json.dumps([{k: r[k] for k in (('run', 'from', 'to') if 'from' in r else ('run', 'channel')) if k in r} for r in rows])
                return section('SHOT', READINGS='\n'.join(reading_line(r) for r in rows), LSID=str(kw['SID']).lower(), LITERAL=lit)
    except Exception:
        pass
    return ''


def stated(folder, sid):
    """What a hand-in states in shot_<sid>_readings.py: the literal after `READINGS =`, read without running the
    file. None when the file is not there or holds no such literal."""
    p = Path(folder) / ('shot_%s_readings.py' % str(sid).lower())
    try:
        if p.is_symlink() or p.stat().st_size > 65536:
            return None
        tree = ast.parse(p.read_text())
    except (OSError, SyntaxError, ValueError):
        return None
    body = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
    if len(body) != 1:
        return None
    node = body[0]
    # one statement, in either way of writing it: `READINGS = [...]` or `READINGS: list = [...]`; a tuple is the same list
    target = node.targets[0] if isinstance(node, ast.Assign) and len(node.targets) == 1 else \
        node.target if isinstance(node, ast.AnnAssign) and node.value is not None else None
    if not (isinstance(target, ast.Name) and target.id == 'READINGS'):
        return None
    try:
        raw = ast.literal_eval(node.value)
        raw = list(raw) if isinstance(raw, tuple) else raw
        rows, notes = timelib.shot_readings(raw)
        return rows if isinstance(raw, list) and not notes and len(rows) == len(raw) else None
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return None


def close(a, b):
    return abs(a - b) <= max(1e-9, 4 * math.ulp(a), 4 * math.ulp(b))


def lock_row(e, sid, contract, cfg, run=None, checked=True):
    """sched.locked: a version of a shot whose contract registers readings must state the same ones. {} for a shot
    without readings (and for a version that is no candidate anyway); {'readings': what it states} when they
    agree; {'valid': False, 'why': the sentence} when they differ or the statement is missing."""
    try:
        if not on(cfg) or not checked or not e.get('valid'):
            return {}
        con = contract if isinstance(contract, dict) else json.loads(Path(contract).read_text())
        if not any(s['id'] == sid for s in con['shots']):
            raise ValueError('shot is missing from contract')
        want = next((c.get('readings') for c in scene_clips(con, run) if c['id'] == sid), None)
        if not want:
            return {}
        for r in want:
            if 'from' not in r:
                return dict(valid=False, why='shot %s: cannot read "%s" from data channel `%s`' % (sid, r['run'], r.get('channel')))
        got = stated(e['dir'], sid)
        name = 'shot_%s_readings.py' % str(sid).lower()
        if got is None:
            return dict(valid=False, why='the contract of %s registers a reading (%s) and the hand-in states none (no `READINGS = [...]` in %s): '
                                         'not a candidate' % (sid, ', '.join('%s %s to %s' % (r['run'], timelib.told(r.get('from', 0)), timelib.told(r.get('to', 0)))
                                                                           for r in want if 'from' in r) or want[0]['run'], name))
        have = {r['run']: r for r in got}
        for r in want:
            g = have.get(r['run'])
            if g is None or 'from' not in g:
                return dict(valid=False, why='the contract of %s registers the reading "%s" (%s to %s) and %s does not state it: not a candidate'
                                             % (sid, r['run'], timelib.told(r['from']), timelib.told(r['to']), name))
            if not (close(g['from'], r['from']) and close(g['to'], r['to'])):
                return dict(valid=False, why='the contract of %s registers the reading "%s" as %s to %s%s and %s states %s to %s: a version that '
                                             'shows another reading than its contract is not a candidate'
                                             % (sid, r['run'], timelib.told(r['from']), timelib.told(r['to']),
                                                ' (from channel `%s` of the data)' % r['channel'] if r.get('channel') else '', name,
                                                timelib.told(g['from']), timelib.told(g['to'])))
        if len(got) != len(want):
            return dict(valid=False, why='%s states extra readings for %s' % (name, sid))
        return dict(readings=got)
    except Exception as exc:
        return dict(valid=False, why='cannot verify readings for %s: %r' % (sid, exc))


# ---- the film

def film_runs(cfg, shared):
    """The runs the showrunner declared, as they were published to the film ([] when the film has none)."""
    if not film_on(cfg):
        return []
    t = saved(Path(shared) / 'timeline.json')
    return timelib.load_runs(t)[0] if isinstance(t, dict) else []


def verify_runs(show, ed, cfg, shared):
    if not film_on(cfg):
        return
    declared = film_runs(cfg, shared)
    for key, record in [('show', show.get('runs')), ('edit', (ed or {}).get('readings'))]:
        if record and 'declared' in record and record['declared'] != declared:
            import lib
            raise lib.QuestionChanged('run declarations changed since the ' + key)


@never(str)
def show_tail(cfg):
    """film.stage_show: how the showrunner declares runs ('' unless the film has `timeline_runs`)."""
    return section('SHOWRUNNER') if film_on(cfg) else ''


def show_runs(cfg, out, shared, n, log=print):
    """film.stage_show: the runs the showrunner declared in timeline.json, made valid and kept in the film's
    timeline beside the moments (a film with runs and no moments has a timeline that holds only them). Returns
    what goes into the record of the show ({} unless the film has `timeline_runs`)."""
    if not film_on(cfg):
        return {}
    try:
        runs, notes = timelib.load_runs(saved(Path(out) / 'timeline.json'), n)
    except ValueError as e:                          # a draft, unlike the published record below
        runs, notes = [], ['could not read the showrunner’s timeline.json: %s' % e]
    path = Path(shared) / 'timeline.json'
    t = saved(path)
    t = t if isinstance(t, dict) and t.get('moments') else None       # the moments, when the film has them (film.py wrote them just before)
    if runs:
        wj(path, dict(t or dict(moments=[], intervals=[]), runs=runs))
    elif t is None:
        path.unlink(missing_ok=True)
    log('runs:', dict(runs=[(r['name'], r['order']) for r in runs], notes=notes))
    return dict(runs=dict(declared=runs, notes=notes))


def scene_cfg(cfg, shared, letter=None, scene=None):
    """film.stage_scenes: what a film with `timeline_runs` writes into the config of each of its scenes ({} otherwise).
    A place where a run may start again is named for the film ("C", "C.S2"). The scene with that letter is told the
    shots of its own ("S2"), so that the review of its plan reads a step back there as the film's cut check does;
    a place in another scene, or a whole scene, says nothing about the order inside this one."""
    if not film_on(cfg):
        return {}
    runs = film_runs(cfg, shared)
    if letter:
        head, own = str(letter).upper() + '.', []
        for r in runs:
            r = dict(r)
            at = [v[len(head):] for v in r.pop('resets', None) or [] if str(v).upper().startswith(head) and len(v) > len(head)]
            if at:
                r['resets'] = at
            own.append(r)
        runs = own
    # A film declaration takes precedence for its own run. Other clocks still follow the scene's order.
    known = {r['name'] for r in runs}
    runs = runs + [r for r in declared(scene) if r['name'] not in known]
    return dict(shot_readings=runs or True)


def by_shot(run, cfg, letter):
    """Read once per scene per look, including current channel data. A contract can be
    replaced with another file of the same date. A missing contract is an error."""
    if not film_on(cfg):
        return {}
    con = json.loads((Path(run) / 'hand' / 'contracts.json').read_text())
    handles = {g['sid']: asked_of(g) for g in groups_of(run)}
    return {s['id']: s['readings'] for s in scene_clips(con, run, letter, handles) if s.get('readings')}


def clip(run, sid, cfg, letter, rows=None):
    if rows is None:
        rows = by_shot(run, cfg, letter)
    return dict(readings=rows[sid]) if sid in rows else {}


def unread(clips, declared):
    """The runs a film declares (up or down) of which no shot registers what it reads: [name]. Nothing compares
    them, so a cut that passes the check of its readings says nothing about them. A free run is not checked anyway."""
    read = {name for scope, name in timelib.carriers(clips, declared) if not scope}
    return [r['name'] for r in declared if r['order'] != 'any' and r['name'] not in read]


def editor_lines(clips, cfg, shared):
    """film.stage_edit: the part of CLIPS.md on readings ([] when no shot shows one and every declared run is read).
    A run the film declares and no shot registers is named for the editor, who sees the pictures: the program
    that reads the cut cannot check it."""
    if not film_on(cfg):
        return []
    runs = film_runs(cfg, shared)
    lines = timelib.readings_for_editor(clips, runs)
    blind = unread(clips, runs)
    if blind:
        lines = (lines or ['', '## Readings that run']) + ['', section('UNREAD', RUNS=', '.join('`%s`' % n for n in blind))]
    return lines


@never(str)
def editor_note(clips, cfg):
    """film.stage_edit: what the editor is told about readings ('' when no shot shows one)."""
    return section('EDITOR') if film_on(cfg) and any(c.get('readings') for c in clips) else ''


def cut_runs(parts, clips, cfg, shared, notes=None):
    """Check the readings in actual play order, including any spare frames. notes: the notes of an edit's own
    check, which get a line for every run the film declares and no shot registers (unread() above): the check
    passes without having looked at it."""
    if not film_on(cfg):
        return []
    if notes is not None:
        try:
            notes += ['readings: the film declares "%s" and no shot registers what it reads: this cut is not checked for it' % n
                      for n in unread(clips, film_runs(cfg, shared))]
        except Exception:                            # what is not said here stops nothing
            pass
    if not any(c.get('readings') for c in clips):
        return []
    try:
        used = {p['clip'] for p in parts}
        for c in clips:
            if c['id'] in used:
                for r in c.get('readings') or []:
                    if 'from' not in r:
                        return ['%s: cannot verify "%s" from channel `%s`' % (c['id'], r['run'], r.get('channel'))]
        rep = timelib.check_readings(parts, clips, film_runs(cfg, shared))
    except Exception as e:
        return ['cannot check readings of the cut: %r' % (e,)]
    return [] if rep['ok'] else ['the cut plays a reading backwards: ' + ' | '.join(rep['problems'])]


def edit_record(edl, clips, cfg, shared):
    """film.stage_edit: for the record of the edit, where each run stands in the cut ({} without readings). `ok`
    speaks of the runs some shot reads; a run the film declares and no shot registers is under `unread`, and
    was not looked at (a film whose shots register nothing has a record for these alone)."""
    if not film_on(cfg):
        return {}
    declared = film_runs(cfg, shared)
    blind = unread(clips, declared)
    if not any(c.get('readings') for c in clips):
        return dict(readings=dict(ok=True, runs=[], declared=declared, planned=[], unread=blind)) if blind else {}
    rep = timelib.check_readings(edl, clips, declared)
    return dict(readings=dict(dict(ok=rep['ok'], runs=rep['runs'], declared=declared, planned=rep['planned']), **(dict(unread=blind) if blind else {})))
