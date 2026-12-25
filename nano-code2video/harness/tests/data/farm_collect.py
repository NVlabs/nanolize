# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Collect what the farm-price replay needs from archived runs, as small JSON without pictures.

    python3 farm_collect.py RUNS_ROOT OUT_DIR            every RUNS_ROOT/POOL/RUN (and RUN/redo-*) with a farm
    python3 farm_collect.py --fixture OUT_DIR FIXTURE    the fixture of tests/more/farm_replay.py from that folder
    python3 farm_collect.py --opening RUNS_ROOT FIXTURE  when the farms opened against when their forecast said: per run
                                                         with real sessions the forecast's time, the real one, and what
                                                         the run had measured by then (tests/data/farm_open.json)

Per farm one file OUT_DIR/POOL.RUN[.redo-...].json: the plan as it was priced, the forecasts, when the stages ended, per
shot the times measured before the farm (the lock check of the file the farm rendered, the finish report when a finish
won, the lock of the winner as it stood when the fix stage began) and one row per rendered frame from the workers'
records (no thumbnails). Reads single files only. The fixture keeps, per shot, the prices and per published frame the
render seconds and the second of publication, in publication order.

Keep OUT_DIR private. Only --fixture and --opening produce files for publication. They replace the archive
labels with ordinals and keep elapsed time without revealing when the jobs ran."""
import json
import os
import sys
from pathlib import Path


REPLAY_OPEN = 946684800  # 2000-01-01 00:00 UTC, independently for each farm


class Labels:
    """Assign pool, run and redo labels in archive order, before selecting runs for each replay."""
    def __init__(self):
        self.pools, self.runs, self.redos = {}, {}, {}

    def label(self, pool, name):
        run, sep, redo = name.partition('.redo-')
        p = self.pools.setdefault(pool, 'pool%03d' % (1 + len(self.pools)))
        r = self.runs.setdefault(run, 'run%03d' % (1 + len(self.runs)))
        if sep:
            r += '.redo-%03d' % self.redos.setdefault(redo, 1 + len(self.redos))
        return p, r


def replay_clock(farm):
    """Shift the whole clock together. Never copy extra fields from a site's forecast."""
    offset = REPLAY_OPEN - farm['opened']
    for key in ('opened', 'fix_start', 'fix_end'):
        if farm[key] is not None:
            farm[key] += offset
    fc = farm['forecast']
    if fc is not None:
        farm['forecast'] = {k: fc[k] for k in ('gpu_hours', 'at', 'measured') if k in fc}
        if fc.get('at') is not None:
            farm['forecast']['at'] += offset


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def stamp(p):
    try:
        return float(Path(p).read_text().strip())
    except (OSError, ValueError):
        return None


def lock_times(folder):
    """The measured times of one lock: {'mid': s, 'est': s, 'first': s, 'last': s, 'limit': s, 'samples': n} or {}."""
    chk = rj(Path(folder) / 'check' / 'check.json')
    if not isinstance(chk, dict):
        return {}
    t = chk.get('timing') or {}
    proofs = sorted((k, v.get('seconds')) for k, v in (chk.get('proofs') or {}).items() if k.startswith('proof_f') and isinstance(v, dict))
    out = dict(mid=chk.get('mid_frame_s'), est=t.get('est_frame_s'), limit=t.get('time_limit_s'), samples=t.get('samples'),
               s16=t.get('s16'), s48=t.get('s48'), fixed=t.get('fixed_s'))
    if len(proofs) == 3:
        out.update(first=proofs[0][1], last=proofs[2][1])
    return {k: v for k, v in out.items() if v is not None}


def one(pool, run, base, name):
    """base: the folder that holds farm/, stage/ and (maybe) s/ of this farm; run: the run it belongs to."""
    farm = base / 'farm'
    plan = rj(farm / 'plan.json')
    if not isinstance(plan, dict) or not plan.get('groups'):
        return None
    cfg = rj(run / 'config.json', {}) or {}
    opened = stamp(farm / 'open')
    stages = {}
    for st in ('3-look', '4-shots', '5-fix', '5b-look', '6-farm', '7-film', '1-solo'):
        rec = rj(base / 'stage' / (st + '.json'))
        if isinstance(rec, dict):
            stages[st] = {k: rec.get(k) for k in ('_start', '_end') if rec.get(k) is not None}
            if st == '6-farm':
                stages[st].update({k: rec.get(k) for k in ('frames', 'chunks', 'wall_min', 'render_gpu_h', 'frame_gpu_h', 'workers', 'nodes',
                                                           'duplicates', 'render_s_by_shot') if k in rec})
                stages[st]['rejected'] = len(rec.get('rejected') or [])
    s4 = rj(base / 'stage' / '4-shots.json', {}) or {}
    s5 = rj(base / 'stage' / '5-fix.json', {}) or {}

    def sdir(task):
        for root in (base, run):
            if (root / 's' / task).is_dir():
                return root / 's' / task / 'work' / 'out'
        return None
    shots = {}
    for g in plan['groups']:
        sid, blend = g['sid'], Path(g['blend'])
        rec = dict(frames=g['frames'], length=g.get('length'), plan_s=g.get('expect_s'), version=g.get('version'), picked=bool(g.get('pick')))
        task = blend.parent.parent.parent.name          # .../s/TASK/work/out/scene_sN.blend
        d = sdir(task)
        if d is not None:
            if task.startswith('lk_'):
                rep = rj(str(d / blend.name) + '.json', {}) or {}
                rec['finish'] = dict(mid=rep.get('mid_frame_s'), tag=task.split('_')[-1])
                src = sdir('lock_' + str(g.get('version')))
                if src is not None:
                    rec['lock'] = lock_times(src)
            else:
                rec['lock'] = lock_times(d)
        win = ((s4.get('shots') or {}).get(sid) or {}).get('winner')
        if win and sdir('lock_' + win) is not None:
            rec['winner4'] = dict(name=win, **lock_times(sdir('lock_' + win)))
        f5 = (s5.get('shots') or {}).get(sid) or {}
        if f5:
            rec['fixed'] = bool(f5.get('fixed'))
        shots[sid] = rec
    rows, wids = [], {}
    try:
        files = sorted(os.listdir(farm / 'records'))
    except OSError:
        files = []
    for fn in files:
        try:
            fh = open(farm / 'records' / fn)
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    x = json.loads(line)
                except ValueError:
                    continue
                if x.get('kind') != 'frame':
                    continue
                w = wids.setdefault(x.get('wid'), len(wids))
                rows.append([x.get('frame'), x.get('shot'), round(float(x.get('begin') or 0), 2), round(float(x.get('render_s') or 0), 2),
                             round(float(x.get('load_s') or 0), 2), round(float(x['total_s']), 2) if x.get('total_s') is not None else None,
                             round(float(x['publish_at']), 2) if x.get('publish_at') is not None else None,
                             x.get('published'), x.get('rejected'), w, x.get('samples')])
    try:
        left = dict(todo=len(os.listdir(farm / 'todo')), claimed=len(os.listdir(farm / 'claimed')), dups=len(os.listdir(farm / 'dups')),
                    done=len(os.listdir(farm / 'done')))
    except OSError:
        left = {}
    return dict(pool=pool, run=run.name, name=name, mode=cfg.get('mode'), look_pass=cfg.get('look_pass'), budget=cfg.get('budget'),
                res=cfg.get('res'), farm_frames=cfg.get('farm_frames'), opened=opened, closed=stamp(farm / 'closed'),
                created=plan.get('created'), chunks=plan.get('chunks'), forecast=rj(base / 'farm_forecast.json'), need=rj(base / 'farm_need.json'),
                stages=stages, shots=shots, order=[g['sid'] for g in plan['groups']], queue=left,
                columns=['frame', 'shot', 'begin', 'render_s', 'load_s', 'total_s', 'publish_at', 'published', 'rejected', 'worker', 'samples'],
                records=rows)


def collect(root, out):
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for pool in sorted(p for p in root.iterdir() if p.is_dir()):
        try:
            runs = sorted(p for p in pool.iterdir() if p.is_dir())
        except OSError:
            continue
        for run in runs:
            bases = [(run, run.name)]
            try:
                bases += [(p, '%s.%s' % (run.name, p.name)) for p in sorted(run.iterdir()) if p.is_dir() and p.name.startswith('redo-')]
            except OSError:
                pass
            for base, name in bases:
                if not (base / 'farm' / 'plan.json').is_file():
                    continue
                try:
                    rec = one(pool.name, run, base, name)
                except Exception as e:                      # one odd run does not stop the scan
                    print('skipped', pool.name, name, repr(e), flush=True)
                    continue
                if rec is None:
                    continue
                (out / ('%s.%s.json' % (pool.name, name))).write_text(json.dumps(rec, separators=(',', ':')))
                n += 1
                print(pool.name, name, len(rec['shots']), 'shots', len(rec['records']), 'records', flush=True)
    print('farms', n)


def fixture(src, dst):
    """Per farm with whole shots and worker records: per shot the prices known before the farm and, in publication
    order, [tenths of a second of render, whole seconds since the farm opened] of every published frame."""
    farms, labels = [], Labels()
    for p in sorted(src.glob('*.json')):
        d = json.loads(p.read_text())
        pool, name = labels.label(d['pool'], d['name'])
        pub = [r for r in d['records'] if r[7] is True and r[6] is not None]
        if not pub or not d.get('opened') or any(s.get('picked') for s in d['shots'].values()):
            continue
        t0 = d['opened']
        shots = {}
        for sid in d['order']:
            s = d['shots'][sid]
            rows = sorted((r for r in pub if r[1] == sid), key=lambda r: r[6])
            lock, fin, w4 = s.get('lock') or {}, s.get('finish') or {}, s.get('winner4') or {}
            shots[sid] = dict(frames=s['frames'], plan=s['plan_s'], lock_mid=lock.get('mid'), lock_est=lock.get('est'), finish_mid=fin.get('mid'),
                              winner_mid=w4.get('mid'), winner_est=w4.get('est'),
                              pub=[[int(round(10 * r[3])), int(r[6] - t0), int(r[0]) % 1000] for r in rows])
        st = d['stages']
        first = {}
        for r in pub:                                # when each worker began its first frame, seconds after the opening
            first[r[9]] = min(first.get(r[9], r[2]), r[2])
        farms.append(dict(pool=pool, name=name, mode=d.get('mode'), budget=d.get('budget'), opened=int(t0),
                          arrive=sorted(max(0, int(b - t0)) for b in first.values()),
                          fix_start=int((st.get('4-shots') or {}).get('_end') or 0) or None,
                          fix_end=int((st.get('5-fix') or {}).get('_end') or 0) or None,
                          forecast=d.get('forecast'), workers=(st.get('6-farm') or {}).get('workers'),
                          wall_min=(st.get('6-farm') or {}).get('wall_min'), duplicates=(st.get('6-farm') or {}).get('duplicates'),
                          rejected=(st.get('6-farm') or {}).get('rejected'), order=d['order'], shots=shots))
        replay_clock(farms[-1])
    dst.write_text(json.dumps(dict(note='made by tests/data/farm_collect.py --fixture; synthetic names and opening times; pub rows are '
                                        '[tenths of a second of render, seconds since the farm opened, frame of the shot]',
                                   farms=farms), separators=(',', ':')))
    print('fixture', dst, len(farms), 'farms', sum(len(s['pub']) for f in farms for s in f['shots'].values()), 'frames', dst.stat().st_size, 'bytes')


def opening(root, dst):
    """Per run that reached its farm through a shot stage and a fix stage with real sessions: seconds, counted from
    the end of the shot stage, at which the forecast written then said the farm would open (`said`) and at which it
    did (`real`), the end of the fix stage (`fix_end`), the limit of a fix session, and what the run had measured by
    the end of the shot stage: how long its lock checks took and which share of their limit its shot authors used."""
    import re
    rows, labels = [], Labels()
    for pool in sorted(p for p in root.iterdir() if p.is_dir()):
        for run in sorted(p for p in pool.iterdir() if p.is_dir()):
            if (run / 'farm' / 'plan.json').is_file():
                labels.label(pool.name, run.name)
            st = {}
            for k in ('4-shots', '5-fix', '5b-look'):
                r = rj(run / 'stage' / (k + '.json'), {}) or {}
                if r.get('_start') and r.get('_end'):
                    st[k] = (r['_start'], r['_end'])
            fc, opened = rj(run / 'farm_forecast.json', {}) or {}, stamp(run / 'farm' / 'open')
            if '4-shots' not in st or '5-fix' not in st or not opened or not fc.get('at'):
                continue
            s4, fx = st['4-shots'], st['5-fix']
            if opened - s4[1] < 240:                 # stand-in sessions that end in seconds: nothing to forecast
                continue
            locks, shares, fixlocks, fix_min = [], [], [], None
            try:
                names = [x[:-5] for x in os.listdir(run / 'q' / 'done') if x.endswith('.json')]
            except OSError:
                continue
            for n in names:
                kind = ('lock' if re.fullmatch(r'lock_S\d+[a-z]', n) else 'fixlock' if re.fullmatch(r'lock_S\d+fix', n)
                        else 'author' if re.fullmatch(r'S\d+[a-z]', n) else 'fix' if re.fullmatch(r'S\d+fix', n) else None)
                if not kind:
                    continue
                d, t = rj(run / 'q' / 'done' / (n + '.json'), {}) or {}, rj(run / 'tasks' / (n + '.json'), {}) or {}
                if not d.get('start') or not d.get('end'):
                    continue
                if kind == 'lock' and s4[0] <= d['start'] <= s4[1]:
                    locks.append(round(d['end'] - (t.get('born') or d['start'])))
                elif kind == 'fixlock' and fx[0] <= d['start'] <= fx[1]:
                    fixlocks.append(round(d['end'] - (t.get('born') or d['start'])))
                elif kind == 'author' and t.get('minutes') and s4[0] <= d['start'] <= s4[1]:
                    shares.append(round((d['end'] - d['start']) / (60 * t['minutes']), 3))
                elif kind == 'fix' and t.get('minutes'):
                    fix_min = t['minutes']
            if not locks or fix_min is None:
                continue
            rows.append(dict(name='%s.%s' % labels.label(pool.name, run.name), finish='5b-look' in st, fix_s=round(60 * fix_min), said=round(fc['at'] - s4[1]),
                             real=round(opened - s4[1]), fix_end=round(fx[1] - s4[1]), locks=sorted(locks), fixlocks=sorted(fixlocks),
                             shares=sorted(shares)))
            print(rows[-1]['name'], rows[-1]['said'], rows[-1]['real'], flush=True)
    Path(dst).write_text(json.dumps(dict(note='made by tests/data/farm_collect.py --opening; synthetic names; seconds from the end of the shot stage', runs=rows),
                                    separators=(',', ':')))
    print('runs', len(rows), 'bytes', Path(dst).stat().st_size)


if __name__ == '__main__':
    if sys.argv[1] == '--opening':
        opening(Path(sys.argv[2]).resolve(), Path(sys.argv[3]))
    elif sys.argv[1] == '--fixture':
        fixture(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        collect(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
