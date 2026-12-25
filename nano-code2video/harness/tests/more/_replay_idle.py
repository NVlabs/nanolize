# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The rule by which a node leaves early (idle.py), tried on the pools that were recorded.

    python3 _replay_idle.py TREE collect OUT.json POOL [POOL ...]     read the records of pools (needs the archive; run it in a job)
    python3 _replay_idle.py TREE replay DATA.json [--grace 45] [--stay 12] [--csv FILE]

collect  writes what the rule needs to know about each pool over time, and nothing else: for every node its GPUs,
         its kind, when it came and went and when it hosted a scheduler, ran a task or a farm worker (from its log);
         for every run its driver, when it started, ended and was taken back, when its farm opened and closed, when
         its forecast changed, and when its GPU tasks waited (from its log, stage files and task records); the holds;
         the orders of the supply. Before writing, replace identifiers and free text and shift each pool's clock
         to the same synthetic date. Times in a replay are comparable within a pool only.
replay   walks every stretch in which a node ran nothing, builds the view of the pool as idle.view() would have read
         it at that moment and asks idle.keep(), the function the node agent calls. The node would have left at the
         first moment at which the answer had been "nothing left" for the whole grace. Counted: the GPU hours between
         that moment and the node's real end when it did nothing afterwards; and every case in which it did do
         something afterwards (a task, a farm worker, a scheduler), with how much later. A case within ten minutes is a
         false release. The orders the supply made for GPUs within ten minutes of each release are listed as well.
What the recording cannot say is left out on the safe side or said in the output: no CPU task is counted as waiting,
the supply's own view is not there (it can only keep a node longer), and a scheduler counts as answering from its
first line after a start. The forecasts are the ones of that install (written at the start from the time limits and
after the shots from the plan): later than the real opening by 2 to 11 minutes, which is the hard case for this rule.
Standard library only."""
import bisect
import calendar
import json
import os
import re
import sys
import time
from pathlib import Path

TZ = 8 * 3600                                         # the logs are in local time (PST)
LINE = re.compile(r'^(\d\d):(\d\d):(\d\d) ')
MIN = re.compile(r'^(\d\d):(\d\d):(\d\d) \[\s*([\d.]+) min\] (.*)$')


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def stamp(p):
    """A time that a program wrote into a file, else the file's own time, else None."""
    try:
        return float(Path(p).read_text().strip())
    except Exception:
        pass
    try:
        return os.path.getmtime(p)
    except OSError:
        return None


def clock(lines, day0):
    """Epoch seconds of log lines that carry HH:MM:SS only; day0: the epoch of the day's midnight at the first line."""
    out, day, last = [], day0, -1
    for ln in lines:
        m = LINE.match(ln)
        if not m:
            out.append(None)
            continue
        s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        if s < last - 3600:                           # past midnight
            day += 86400
        last = s
        out.append(day + s)
    return out


def node_log(path):
    """One node from its log: dict(name, job, gpus, farm_only, t0, t1, busy=[(start, end, what)])."""
    text = Path(path).read_text(errors='replace').split('\n')
    m = re.match(r'node: job (\d+) on (\S+), (\d+) GPUs, \d+ CPUs, start (\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d)', text[0])
    if not m:
        return None
    day0 = calendar.timegm(time.strptime(m.group(4), '%Y-%m-%d')) + TZ
    ts = clock(text, day0)
    n = dict(job=m.group(1), host=m.group(2), gpus=int(m.group(3)), farm_only=False, name=None, t0=None, t1=None, busy=[], left=None)
    open_ = {}
    for ln, t in zip(text, ts):
        if t is None:
            continue
        body = ln[9:]
        if not body.startswith('agent '):
            continue
        body = body[6:]
        if body.startswith('agent ') and ' GPUs [' in body and n['t0'] is None:
            n['name'], n['t0'], n['farm_only'] = body.split()[1], t, ' farm only ' in body
            continue
        n['t1'] = t
        m = re.match(r'start (\S+) (\S+) gpus (\[[^\]]*\])', body)
        if m:
            open_[('task', m.group(1))] = (t, '%s%s %s' % (m.group(2), '' if m.group(3) == '[]' else ' on a GPU', m.group(1)))
            continue
        m = re.match(r'(?:end|lost|killed|requeued?) (\S+)', body)
        if m and ('task', m.group(1)) in open_:
            s, what = open_.pop(('task', m.group(1)))
            n['busy'].append((s, t, what))
            continue
        m = re.match(r'farm worker (\S+) started for (\S+)', body)
        if m:
            g = re.search(r'g(\d+)$', m.group(1))
            open_[('worker', g.group(1) if g else m.group(1))] = (t, 'frames ' + m.group(2))
            continue
        m = re.match(r'farm worker on GPU (\d+) ended', body)
        if m and ('worker', m.group(1)) in open_:
            s, what = open_.pop(('worker', m.group(1)))
            n['busy'].append((s, t, what))
            continue
        m = re.match(r'scheduler of (\S+) started here', body)
        if m:
            open_[('sched', m.group(1))] = (t, 'scheduler ' + m.group(1))
            continue
        m = re.match(r'scheduler of (\S+) (?:ended|stopped)', body)
        if m and ('sched', m.group(1)) in open_:
            s, what = open_.pop(('sched', m.group(1)))
            n['busy'].append((s, t, what))
            continue
        if 'leaving' in body or 'gives its' in body:
            n['left'] = body[:80]
    if n['t0'] is None or n['t1'] is None:
        return None
    for (kind, key), (s, what) in open_.items():      # still open when the log ends
        n['busy'].append((s, n['t1'], what))
    # kept: the stretches in which the node carried something, each with what began it, what ended last in it, and
    # whether it was more than hosting a scheduler
    spans = []
    for s, e, what in sorted(n['busy']):
        work = not what.startswith('scheduler')
        if spans and s <= spans[-1][1]:
            sp = spans[-1]
            if e >= sp[1]:
                sp[1], sp[3] = e, what
            sp[4] = sp[4] or work
        else:
            spans.append([s, e, what, what, work])
    n['busy'] = spans
    return n


def cfg_of(run, script):
    """The settings of the run that its forecast was made from (the defaults of the install that made the records)."""
    c = dict(mode='team', lead_min=17, light_min=34, integ_min=8, shot_min=22, fix_min=10, solo_min=110, ref_min=12, research=False, ref=None,
             look_pass=False, time_scale=1.0)
    c.update(rj(run / 'config.json', {}) or {})
    if float(c.get('time_scale') or 1.0) != 1.0:
        for k in ('lead_min', 'light_min', 'integ_min', 'shot_min', 'fix_min', 'solo_min', 'ref_min'):
            if c.get(k):
                c[k] = int(round(c[k] * float(c['time_scale'])))
    return c


def run_record(run):
    """One run over time. Times are epoch seconds; the scheduler's log gives minutes since T0 with every line."""
    run = Path(run)
    spec = rj(run / 'sched.json')
    script = spec.get('script', 'sched.py') if isinstance(spec, dict) else 'sched.py'
    t0 = stamp(run / 'T0')
    r = dict(name=run.name, script=script, hosted=isinstance(spec, dict), t0=t0, starts=[], ends=[], redo=[], stage=[], farm=[], forecast=[], wait=[],
             solo=(rj(run / 'config.json', {}) or {}).get('mode', 'team') == 'solo')
    if t0 is None:
        return r
    try:
        lines = (run / 'sched.log').read_text(errors='replace').split('\n')
    except OSError:
        lines = []
    c = cfg_of(run, script)
    pre = c['ref_min'] + 3 if c['research'] and not c.get('ref') else 0
    late = 8 if c['look_pass'] else 0
    parts = [('1-lead', pre + c['lead_min']), ('3-look', c['light_min'] + c['integ_min'] + 8), ('4-shots', c['shot_min'] + 10), ('5-fix', c['fix_min'] + 8 + late)]
    done = set()
    for p in sorted(run.glob('redo-*')) + sorted(run.glob('requeue-*')):
        m = re.match(r'(?:redo|requeue)-(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)$', p.name)
        if m:
            y = time.gmtime(t0 - TZ).tm_year
            t = calendar.timegm((y, int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))) + TZ
            if p.name.startswith('redo-'):
                r['redo'].append(t)
            r['wait'].append(t)                       # the run was let go on at this moment
    rows = []
    for ln in lines:
        m = MIN.match(ln)
        if not m:
            continue
        t, body = t0 + float(m.group(4)) * 60, m.group(5)
        sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        t += ((sec - (t - TZ) % 86400 + 43200) % 86400) - 43200        # to the second: the minutes are rounded to six seconds
        rows.append((t, body))
    done = set()
    for i, (t, body) in enumerate(rows):
        if re.match(r'scheduler \S+, term \d+', body):  # the first line of every scheduler, of whichever driver
            r['starts'].append(t)
            continue
        if body.startswith('scheduler starts'):
            done = set()                              # what this start found done already, in its own words
            for _, b in rows[i + 1:]:
                m2 = re.match(r'stage (\S+) already done', b)
                if m2:
                    done.add(m2.group(1))
                elif b.startswith('===') or b.startswith('scheduler starts'):
                    break
            if script == 'sched.py':
                if c['mode'] == 'solo':
                    todo = 0 if '1-solo' in done else c['solo_min'] + 8
                    r['forecast'].append((t, max(t0 + 60 * (pre + c['solo_min'] + 8), t + 60 * todo)))
                else:
                    todo = sum(mn for st, mn in parts if st not in done)
                    r['forecast'].append((t, max(t0 + 60 * sum(mn for _, mn in parts), t + 60 * todo)))
            continue
        m2 = re.match(r'=== stage (\S+) done', body)
        if m2:
            name = m2.group(1)
            done.add(name)
            r['stage'].append((t, name))
            if name == '4-shots' and script == 'sched.py' and c['mode'] != 'solo':
                r['forecast'].append((t, t + 60 * (c['fix_min'] + 8 + late)))
            continue
        if re.match(r'home free space: .* at the start', body):      # the last line of a run that ended, well or not
            r['ends'].append(t)
    for flag in ('stop.flag', 'failed.flag'):
        if (run / flag).exists() and not r['ends']:
            r['ends'].append(os.path.getmtime(run / flag))
    farms = [run / 'farm'] + sorted(run.glob('redo-*/farm'))
    for f in farms:
        o = stamp(f / 'open') if (f / 'open').exists() else None
        cl = stamp(f / 'closed') if (f / 'closed').exists() else None
        if o is not None:
            r['farm'].append((o, cl))
    r['farm'].sort()
    tasks = []
    for td, dd in [(run / 'tasks', run / 'q' / 'done')] + [(p / 'tasks', p / 'done') for p in sorted(run.glob('redo-*')) + sorted(run.glob('requeue-*'))]:
        try:
            names = os.listdir(td)
        except OSError:
            continue
        for n in names:
            task = rj(td / n)
            if not isinstance(task, dict) or not task.get('ngpu'):
                continue
            d = rj(dd / n)
            born = task.get('born') or (float(task.get('hard') or 0) - float(task.get('minutes') or 0) * 60 - float(task.get('grace') or 0))
            start = float(d['start']) if isinstance(d, dict) and d.get('start') else None
            if born and start and start > born:
                tasks.append((round(float(born), 1), round(start, 1), task.get('kind') == 'cmd'))
    r['todo'] = sorted(tasks)
    return r


def steps(todo, only_cmd):
    """(times, how many GPU tasks wait from each time on) for the tasks that waited."""
    ev = []
    for b, s, cmd in todo:
        if cmd or not only_cmd:
            ev += [(b, 1), (s, -1)]
    ev.sort()
    ts, ns, n = [], [], 0
    for t, d in ev:
        n += d
        ts.append(t)
        ns.append(n)
    return ts, ns


def count(st, t):
    i = bisect.bisect_right(st[0], t)
    return st[1][i - 1] if i else 0


def collect(pool):
    pool = Path(pool)
    out = dict(name=pool.name, nodes=[], runs=[], holds=[], orders=[])
    for p in sorted((pool / 'log').glob('node-*.log')):
        n = node_log(p)
        if n:
            out['nodes'].append(n)
    seen = []
    for f in [pool / 'runs.txt'] + sorted(pool.glob('runs.txt.*')):
        try:
            for line in f.read_text().split('\n'):
                p = Path(line.strip())
                if line.strip() and p.name not in seen and (pool / p.name / 'q').is_dir():
                    seen.append(p.name)
        except OSError:
            pass
    out['runs'] = [run_record(pool / n) for n in seen]
    for r in out['runs']:                             # rounded: a tenth of a second is enough
        for k in ('starts', 'ends', 'redo', 'wait'):
            r[k] = [round(x, 1) for x in r[k]]
        r['stage'] = [(round(t, 1), name) for t, name in r['stage']]
        r['forecast'] = [(round(w, 1), round(at, 1)) for w, at in r['forecast']]
        r['farm'] = [(round(o, 1), None if c is None else round(c, 1)) for o, c in r['farm']]
    try:
        for n in os.listdir(pool / 'holds'):
            m = re.match(r'(codex|claude)-(\d+)-(\d+)\.json$', n)
            if m:
                out['holds'].append((m.group(1), float(m.group(2)), float(m.group(3))))
    except OSError:
        pass
    for j in rj(pool / 'supply.json', []) or []:
        if isinstance(j, dict) and j.get('gpus'):
            out['orders'].append((j.get('t'), j.get('kind'), j.get('gpus'), (j.get('why') or '')[:90], j.get('seen')))
    return out


# ---------------------------------------------------------------- replay

def last(pairs, t):
    """The value of the last (time, value) at or before t, else None."""
    i = bisect.bisect_right([p[0] for p in pairs], t)
    return pairs[i - 1][1] if i else None


def view_at(pool, t, idle):
    """The pool as idle.view() would have read it at the moment t."""
    v = dict(now=t, ok=True, runs=[], holds=[k for k, s, e in pool['holds'] if s <= t < e], cpu_nodes=1, supply=None,
             hold_end=max([e for k, s, e in pool['holds'] if e <= t] or [0.0]))
    for r in pool['runs']:
        if r['t0'] is None or t < r['t0'] - 30:
            continue                                  # not registered yet
        ended = [e for e in r['ends'] if e <= t]
        back = [x for x in r['redo'] if x <= t]
        if ended and not (back and back[-1] >= ended[-1]):
            v['runs'].append(dict(name=r['name'], ok=True, state='ended'))
            continue
        rel = max([x for x in r['wait'] if x <= t] or [0.0])
        started = [s for s in r['starts'] if s <= t]
        farm = 'none'
        for o, c in r['farm']:
            if o <= t and not (back and back[-1] > o):
                farm = 'closed' if c is not None and c <= t else 'open'
        fc = [(w, at) for w, at in r['forecast'] if w <= t]
        at = None
        if fc and farm == 'none':
            w, at = fc[-1]
            for k, s, e in pool['holds']:             # the time of holds since it was written is added, as the supply does
                at += max(0.0, min(e, t) - max(s, w))
        stages = set()
        for ts, name in r['stage']:
            if ts <= t and not (back and back[-1] > ts and name >= '4-shots'):
                stages.add(name)
        if '_g' not in r:
            r['_g'], r['_c'] = steps(r.get('todo') or [], False), steps(r.get('todo') or [], True)
        g, cmd = count(r['_g'], t), count(r['_c'], t)
        v['runs'].append(dict(name=r['name'], ok=True, state='live', hosted=r['hosted'], script=r['script'], grace=idle.GRACE, stages=sorted(stages), solo=r.get('solo', False),
                              released=rel, sched=t if started and started[-1] >= rel else 0.0, farm=farm, forecast=at,
                              todo_gpu=g, todo_cmd=cmd, todo_cpu=0, todo_cpu_old=0))
    return v


def film_of(name):
    m = re.match(r'(.+?)_(\d+|[a-z])$', name)
    return m.group(1) if m else name


REPLAY_START = calendar.timegm((2000, 1, 1, 0, 0, 0))


def public_pools(pools):
    """Project the records onto the replay schema. Do not copy arbitrary log messages or site-specific names."""
    from runnames import DRIVERS, STAGE_ORDER

    drivers = dict(DRIVERS)
    stages = set(STAGE_ORDER) | {'1-blends', '3-edit', '1-views', '1-show', '2-vote', '3-arms', '2-farm',
                                 '2-scenes', '0-music', '1-render', '3-judge', '1-build', '2-lock', '2-judge', '3-cut'}
    aliases = {}

    def alias(kind, key):
        ids = aliases.setdefault(kind, {})
        return ids.setdefault(key, '%s%03d' % (kind, len(ids) + 1))

    def run_name(name):
        # Keep the parent and scene relationship used by film_of(), without publishing either name.
        film = film_of(name)
        base = alias('run', film)
        return base if film == name else base + '_' + alias('', name)

    def activity(text):
        label, _, task = text.rpartition(' ')
        kind = label.split(' ', 1)[0]
        if kind not in ('scheduler', 'frames', 'codex', 'claude', 'cmd'):
            kind = 'task'
        run, sep, part = task.partition('/')
        target = run_name(run) + (sep + alias('task', part) if sep else '')
        return kind + (' on a GPU ' if label.endswith(' on a GPU') else ' ') + target

    result = []
    for pool in pools:
        starts = [n['t0'] for n in pool['nodes']] + [r['t0'] for r in pool['runs']]
        starts += [o[0] for o in pool['orders']] + [h[1] for h in pool['holds']]
        shift = REPLAY_START - int(min((t for t in starts if t is not None), default=0))

        def at(t):
            return None if t is None else t + shift

        runs, nodes = [], []
        for r in pool['runs']:
            run = dict(name=run_name(r['name']), script=r['script'] if r['script'] in drivers else 'other.py',
                       hosted=r['hosted'], t0=at(r['t0']), solo=r['solo'])
            for k in ('starts', 'ends', 'redo', 'wait'):
                run[k] = [at(t) for t in r[k]]
            for k in ('farm', 'forecast'):
                run[k] = [[at(a), at(b)] for a, b in r[k]]
            run['stage'] = [[at(t), s if s in stages else 'other'] for t, s in r['stage']]
            run['todo'] = [[at(a), at(b), cmd] for a, b, cmd in r.get('todo', [])]
            runs.append(run)
        for n in pool['nodes']:
            host, job = alias('host', n['host']), alias('job', n['job'])
            busy = [[at(a), at(b), activity(first), activity(last), work] for a, b, first, last, work in n['busy']]
            nodes.append(dict(job=job, host=host, name=host + '-' + job, gpus=n['gpus'], farm_only=n['farm_only'],
                              t0=at(n['t0']), t1=at(n['t1']), busy=busy, left='left' if n['left'] else None))
        holds = [[k, at(a), at(b)] for k, a, b in pool['holds']]  # collect accepts only codex/claude here
        orders = [[at(t), alias('kind', k), gpus, 'GPU demand' if why else '', at(seen)]
                  for t, k, gpus, why, seen in pool['orders']]
        result.append(dict(name=alias('pool', pool['name']), nodes=nodes, runs=runs, holds=holds, orders=orders))
    return result


def replay(data, idle, grace=45.0, stay=12.0, step=5.0, strict=False):
    rows = []
    for pool in data:
        for n in pool['nodes']:
            if not n['gpus']:
                continue
            gaps, upto, worked, lastwork = [], n['t0'], False, None
            for s, e, first, lastw, work in n['busy']:
                if s > upto:
                    gaps.append((upto, s, worked, lastwork, first))
                upto, lastwork, worked = e, lastw, worked or work
            if n['t1'] > upto:
                gaps.append((upto, n['t1'], worked, lastwork, None))
            for a, b, worked, lastwork, nxt in gaps:
                since, t, r, why = None, a, None, None
                while t <= b:
                    why = idle.keep(view_at(pool, t, idle), frames_only=n['farm_only'] and not strict, stay_s=stay * 60, worked=worked)
                    since = None if why else (since if since is not None else t)
                    if since is not None and t - max(since, a) > grace:
                        r = t
                        break
                    t += step
                if r is None:
                    continue
                orders = [o for o in pool['orders'] if o[0] and r < o[0] <= r + 600]
                rows.append(dict(pool=pool['name'], node=n['name'], gpus=n['gpus'], farm_only=n['farm_only'], idle_from=a, release=r, end=n['t1'],
                                 next=nxt, next_in=(b - r) if nxt else None, last=lastwork, film=film_of((lastwork or '?').split()[-1].split('/')[0]),
                                 hours=(n['t1'] - r) * n['gpus'] / 3600 if not nxt else 0.0, worked=worked, left=n['left'],
                                 orders=[(round((o[0] - r) / 60, 1), o[1], o[3]) for o in orders]))
                if not nxt:
                    break
    return rows


def hhmm(t):
    return time.strftime('%m-%d %H:%M:%S', time.gmtime(t - TZ))


def main():
    tree, cmd = Path(sys.argv[1]).resolve(), sys.argv[2]
    sys.path.insert(0, str(tree))
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    import idle
    if cmd == 'collect':
        data = public_pools(collect(p) for p in sys.argv[4:])
        Path(sys.argv[3]).write_text(json.dumps(data, separators=(',', ':')))
        for d in data:
            print('%s: %d nodes, %d runs, %d holds, %d GPU orders, %d GPU tasks that waited' % (
                d['name'], len(d['nodes']), len(d['runs']), len(d['holds']), len(d['orders']), sum(len(r.get('todo') or []) for r in d['runs'])))
        return 0
    data = rj(sys.argv[3])
    rest = sys.argv[4:]
    opt = lambda name, default: type(default)(rest[rest.index(name) + 1]) if name in rest else default     # noqa: E731
    rows = replay(data, idle, grace=opt('--grace', 45.0), stay=opt('--stay', 12.0), strict='--strict' in rest)
    false = [r for r in rows if r['next'] and r['next_in'] <= 600]
    later = [r for r in rows if r['next'] and r['next_in'] > 600]
    clean = [r for r in rows if not r['next']]
    by = {}
    for r in clean:
        k = (r['pool'], r['film'], 'frames-only' if r['farm_only'] else 'sessions')
        by.setdefault(k, [0, 0.0])
        by[k][0] += 1
        by[k][1] += r['hours']
    print('grace %g s, another node takes %g min%s' % (opt('--grace', 45.0), opt('--stay', 12.0), ', frames-only nodes held to the rule of session nodes' if '--strict' in rest else ''))
    print('%-6s %-18s %-12s %5s %9s' % ('pool', 'last work for', 'node kind', 'nodes', 'GPU hours'))
    for k in sorted(by):
        print('%-6s %-18s %-12s %5d %9.2f' % (k + tuple(by[k])))
    print('returned earlier: %.2f GPU hours by %d nodes; false releases (work within 10 min): %d; work later than 10 min: %d' % (
        sum(r['hours'] for r in clean), len(clean), len(false), len(later)))
    for tag, rs in (('FALSE', false), ('LATER', later)):
        for r in rs:
            print('%s %s %s (%d GPUs%s) free from %s, would leave %s, then %s after %.1f min; last work: %s' % (
                tag, r['pool'], r['node'], r['gpus'], ', frames only' if r['farm_only'] else '', hhmm(r['idle_from']), hhmm(r['release']), r['next'],
                r['next_in'] / 60, r['last']))
    n_ord = [r for r in clean if r['orders']]
    print('releases after which the supply ordered GPUs within 10 min: %d of %d' % (len(n_ord), len(clean)))
    for r in n_ord:
        print('  %s %s left %s: %s' % (r['pool'], r['node'], hhmm(r['release']), '; '.join('+%g min %s (%s)' % o for o in r['orders'][:3])))
    if '--csv' in rest:
        with open(rest[rest.index('--csv') + 1], 'w') as f:
            f.write('pool,node,gpus,frames_only,idle_from,release,end,hours,next,next_in_s,last\n')
            for r in rows:
                f.write('%s,%s,%d,%d,%s,%s,%s,%.3f,%s,%s,%s\n' % (r['pool'], r['node'], r['gpus'], r['farm_only'], hhmm(r['idle_from']), hhmm(r['release']),
                                                               hhmm(r['end']), r['hours'], r['next'] or '', '' if r['next_in'] is None else int(r['next_in']), r['last'] or ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
