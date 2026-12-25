# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""When a node has nothing left to do in its pool, and when capacity that was asked for must not be given up yet.

Until now a node gave its GPUs back in three cases: every run of the pool had ended; an account refused work and the
node had had none for PILOT_HOLD_IDLE_MIN minutes; or it was a frames-only node that had found no work for six
minutes while no farm was forecast within the lead it was ordered with. The first is late in a pool whose last runs
only cut and encode (2026-12-20: two eight-GPU session nodes stood empty for eleven minutes while the film was
edited), and the last is six minutes after the last farm of a batch has closed.

This file adds one case and takes none away. A node with GPUs that hosts no scheduler and runs no task and no farm
worker leaves after `idle_grace_s` seconds (config, default 45) in which, without a break, nothing in the pool could
have been given to it and nothing could come sooner than another node can be had:

    keep(view(POOL, now), frames_only, stay_s, worked)      the reason why the node stays, or None

It stays (the reason names the run) while
  hold       an account refuses work, or a hold ended less than RESUME_KEEP seconds ago: the hold's own rule decides
             (agent.gives_back), and what waited starts at once when the hold ends;
  waits      a run has stopped to wait for a person: when it is released it needs its nodes at once;
  resumed    a run was released, resumed or taken back to a stage (gate.py, redo.py) less than RESUME_KEEP seconds
             ago, or since then no scheduler has answered for it: its tasks are about to be queued;
  scheduler  a run that has not ended has no scheduler that answers: a node is about to start one;
  queued     a GPU task waits that the node could take (a frames-only node takes code tasks only), or a CPU task
             that no node without GPUs has taken for CPU_OLD seconds;
  farm       a farm is open; or a run that will open one has no forecast that can be read, or a forecast within
             `stay_s` (the time another node takes to arrive: the lead the supply ordered this node with, or the
             lead it works with now, whichever is longer), or one that is overdue, or it has chosen its shots (from
             then on the forecast says when the farm opens at the latest; a scene of one author, and a driver
             other than sched.py, count as that from the start); or the supply says that it still wants GPUs for
             frames (POOL/supply.view.json: leaving would only make it order again);
  no run     no run of the pool is in work: a pool that is being set up keeps its nodes (the first run is registered
             minutes after the first node is up), and one whose runs have all ended lets them go by the rule it had;
  to come    for a node that takes sessions: a scene that has not opened its farm (sessions and renders are still
             to come), a film that may still register scenes, any other run that has not ended; for a frames-only
             node that has not worked yet: a run that has not opened its farm (it was ordered for one).
Whatever cannot be read is a reason to stay. The rules that were there go on as they were, so a node never leaves
later than before, and during a hold or a wait never sooner.

The supply uses starting() for the other side of the same question: an order that has not started is not taken
back while a run was just released (its scheduler has no node yet, so no task waits, and the order looked unneeded:
it was cancelled two minutes after every resume and made again when the tasks came).

`idle_grace_s` is read from the config of every run of the pool that has not ended: the longest wins, and `off`
(or 360 and more, the grace that was there) in one of them turns the rule off for the pool.
Standard library only."""
import json
import os
import time
from pathlib import Path

import runnames

GRACE = 45.0            # the default of idle_grace_s
BEFORE = 360.0          # the idle time after which a frames-only node left before: a grace this long changes nothing
RESUME_KEEP = 600.0     # seconds after a release, a resume, a redo or the end of a hold in which nothing is given up
SCHED_STALE = 90.0      # seconds without a scheduler heartbeat before a run counts as without a scheduler
CPU_OLD = 30.0          # a CPU task that has waited this long finds no room on the nodes without GPUs
VIEW_FRESH = 180.0      # the supply's view counts while it is younger than this
VIEW = 'supply.view.json'
NO_FARM = runnames.NO_FARM


from fileio import read_json_none as _json


# The node agent and supply stop offering work even when the run is only waiting for a person. With blocked=False
# such a run has not ended: it is still in work for the records, the notes and a node that asks what to stay for.
def ended(run, blocked=True):
    return (run / 'stop.flag').exists() or (run / 'failed.flag').exists() or (blocked and (run / 'blocked.json').exists())


def listed(pool, own=True, live=False):
    """The run folders of a pool as the node agent finds them: the folder itself when it is one run (own; the supply
    asks without it), and the lines of runs.txt that name a folder with a queue, each once. live: without the runs
    that have stopped or failed (the records ask for the runs that are still in work)."""
    pool, out = Path(pool), []
    if own and (pool / 'q').is_dir():
        out.append(pool)
    try:
        for line in (pool / 'runs.txt').read_text().split('\n'):
            p = Path(line.strip())
            if line.strip() and p not in out and (p / 'q').is_dir() and not (live and ended(p, blocked=False)):
                out.append(p)
    except OSError:
        pass
    return out


def grace_of(cfg):
    """The short grace one run asks for, in seconds; None: off (as before)."""
    v = (cfg or {}).get('idle_grace_s', 45)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return None if v >= BEFORE else max(10.0, float(v))


def released(run):
    """When this run was last let go on: the end of its last wait (gate.py writes RUN/waited.jsonl at a release, a
    resume and a redo of a run that waited) or the last time it was taken back to a stage (redo.py leaves a folder
    redo-*). 0.0 when never."""
    import gate
    run, t = Path(run), 0.0
    for s, e in gate.waits(run):
        if e is not None:
            t = max(t, e)
    try:
        for p in run.glob('redo-*'):
            t = max(t, p.stat().st_mtime)
    except OSError:
        pass
    return t


def sched_seen(run):
    """When the scheduler of this run last answered (RUN/lease/hb), 0.0 when never."""
    try:
        return float((_json(Path(run) / 'lease' / 'hb') or {}).get('t') or 0)
    except (TypeError, ValueError):
        return 0.0


def starting(run, now, keep=None):
    """True while a run that has not ended is about to ask for nodes again without showing it yet: it was released,
    resumed or taken back less than RESUME_KEEP seconds ago, or no scheduler has answered for it since then."""
    keep = RESUME_KEEP if keep is None else keep
    run = Path(run)
    if ended(run):
        return False
    t = released(run)
    return bool(t) and (now - t < keep or sched_seen(run) < t)


def run_view(pool, run, now):
    """What one run of the pool says about the work it still has for nodes with GPUs."""
    import hold
    run = Path(run)
    v = dict(name=run.name, ok=True)
    try:
        if ended(run, blocked=False):
            return dict(v, state='ended')
        if (run / 'blocked.json').exists():
            return dict(v, state='waits')
        v['state'] = 'live'
        spec = _json(run / 'sched.json')
        v['hosted'] = isinstance(spec, dict)                        # a run without sched.json is run by hand: no node starts its scheduler
        v['script'] = spec.get('script', 'sched.py') if v['hosted'] else 'sched.py'
        cfg = _json(run / 'config.json')                            # (a config that is there and cannot be read asks for the rule that was there)
        v['grace'] = grace_of(cfg) if isinstance(cfg, dict) else None if (run / 'config.json').exists() else GRACE
        v['solo'] = (cfg or {}).get('mode', 'team') == 'solo' if isinstance(cfg or {}, dict) else False
        v['stages'] = sorted(n[:-5] for n in os.listdir(run / 'stage') if n.endswith('.json') and not n.startswith('.')) if (run / 'stage').is_dir() else []
        v['released'], v['sched'] = released(run), sched_seen(run)
        f = run / 'farm'
        v['farm'] = 'closed' if (f / 'closed').exists() else 'open' if (f / 'open').exists() else 'none'
        v['forecast'] = None
        if v['farm'] == 'none':
            fc = _json(run / 'farm_forecast.json')
            try:                                                    # as the supply reads it: the time of holds and waits is added
                v['forecast'] = float(fc['at']) + hold.shift(pool, None, os.path.getmtime(run / 'farm_forecast.json'), run=run)
            except (TypeError, ValueError, KeyError, OSError):
                pass
        g = cmd = cpu = cpu_old = 0
        for n in os.listdir(run / 'q' / 'todo'):
            if not n.endswith('.json') or n.startswith('.'):
                continue
            if n.startswith('g_'):
                g += 1
                rec = _json(run / 'q' / 'todo' / n)                 # (taken between the listing and the reading: counted as a code task)
                cmd += not isinstance(rec, dict) or rec.get('kind') == 'cmd'
            else:
                cpu += 1
                try:
                    cpu_old += now - (run / 'q' / 'todo' / n).stat().st_mtime > CPU_OLD
                except OSError:
                    pass
        v.update(todo_gpu=g, todo_cmd=cmd, todo_cpu=cpu, todo_cpu_old=cpu_old)
    except OSError as e:
        return dict(name=run.name, ok=False, why=repr(e)[:120])
    return v


def view(pool, now=None, runs=None):
    """What the files of a pool say now. pool: the folder that holds the holds and the nodes (for a pool of one run,
    the folder above it); runs: its run folders (default: listed(pool))."""
    import hold
    pool = Path(pool)
    now = time.time() if now is None else now
    v = dict(now=now, ok=True, runs=[], holds=[], hold_end=0.0, cpu_nodes=0, supply=None)
    try:
        for k, s, e in hold._load(pool, fresh=True):
            if e is None:
                v['holds'].append(k)
            else:
                v['hold_end'] = max(v['hold_end'], e)
        v['runs'] = [run_view(pool, r, now) for r in (listed(pool) if runs is None else runs)]
        if (pool / 'nodes').is_dir():
            for p in (pool / 'nodes').glob('*.json'):
                n = _json(p) or {}
                v['cpu_nodes'] += bool(not n.get('gpus') and now - float(n.get('t') or 0) < 30 and float(n.get('end') or 0) - now > 120)
        sv = _json(pool / VIEW)
        if isinstance(sv, dict) and now - float(sv.get('t') or 0) < VIEW_FRESH:
            v['supply'] = sv
    except (OSError, TypeError, ValueError) as e:
        v.update(ok=False, why=repr(e)[:120])
    return v


def grace(v):
    """The short grace of a pool, in seconds: the longest that a run which has not ended asks for; None when one of
    them turns the rule off, or when nothing can be read."""
    asked = []
    for r in v.get('runs') or []:
        if not r.get('ok'):
            return None
        if r.get('state') == 'live':
            if r.get('grace', GRACE) is None:
                return None
            asked.append(r.get('grace', GRACE))
    return (max(asked) if asked else GRACE) if v.get('ok') else None


def keep(v, frames_only=False, stay_s=720.0, worked=True, resume_keep=None):
    """Why a node with GPUs that runs nothing stays in the pool (a sentence), or None: nothing is left for it and
    nothing can come sooner than another node can be had. v: view(); frames_only: the node takes frames and code
    tasks only; stay_s: the time another node takes to arrive; worked: the node has had work in this pool."""
    resume_keep = RESUME_KEEP if resume_keep is None else resume_keep
    now = v.get('now') or time.time()
    if not v.get('ok'):
        return 'the pool cannot be read (%s)' % v.get('why')
    if v.get('holds'):
        return 'a hold is open on %s sessions: the hold decides' % ', '.join(sorted(v['holds']))
    if now - (v.get('hold_end') or 0) < resume_keep:
        return 'a hold ended %d s ago' % (now - v['hold_end'])
    sv = v.get('supply') or {}
    try:
        stay_s = max(float(stay_s), 60 * float(sv.get('lead') or 0))
        if float(sv.get('farm_want') or 0) > 0:
            return 'the supply wants %g GPUs for frames' % float(sv['farm_want'])
    except (TypeError, ValueError):
        return 'the supply\'s view cannot be read'
    if not any(r.get('state') != 'ended' for r in v.get('runs') or []):
        return 'no run of the pool is in work: a pool that is being set up keeps its nodes, one that has ended lets them go by its own rule'
    for r in v.get('runs') or []:
        name = r.get('name')
        if not r.get('ok'):
            return '%s cannot be read (%s)' % (name, r.get('why'))
        if r['state'] == 'ended':
            continue
        if r['state'] == 'waits':
            return '%s waits for a person: its nodes are needed at once when it goes on' % name
        if r['released'] and (now - r['released'] < resume_keep or r['sched'] < r['released']):
            return '%s was let go on %d s ago' % (name, now - r['released'])
        if r['hosted'] and now - r['sched'] > SCHED_STALE:
            return 'no scheduler answers for %s' % name
        if r['todo_cmd'] if frames_only else r['todo_gpu']:
            return '%d GPU tasks of %s wait' % (r['todo_cmd'] if frames_only else r['todo_gpu'], name)
        if r['todo_cpu_old'] or (r['todo_cpu'] and not v.get('cpu_nodes')):
            return '%d CPU tasks of %s wait and no node without GPUs takes them' % (r['todo_cpu'], name)
        if r['farm'] == 'open':
            return 'the farm of %s is open' % name
        opens = r['farm'] == 'none' and r['script'] not in NO_FARM      # a run that will open a farm
        if opens and r['forecast'] is None:
            return '%s has no farm forecast that can be read' % name
        if opens and r['forecast'] - now < stay_s:
            return 'the farm of %s is forecast %+.0f min from now (another node takes %.0f)' % (name, (r['forecast'] - now) / 60, stay_s / 60)
        if opens and (r['script'] != 'sched.py' or r.get('solo') or '4-shots' in r['stages'] or '0-adopt' in r['stages']):
            # its forecast says when at the latest: once the shots are chosen the farm opens as soon as the last
            # sessions hand in (2026-12-19: a farm forecast 16 minutes off opened 3 minutes later)
            return 'the farm of %s can open at any moment (%s): its forecast says when at the latest' % (
                name, 'its shots are chosen' if '4-shots' in r['stages'] or '0-adopt' in r['stages'] else 'the work of one author' if r.get('solo') else 'driver %s' % r['script'])
        if frames_only:
            if opens and not worked:
                return 'this node has not worked yet and %s has not opened its farm' % name
        elif r['script'] == 'sched.py':
            if r['farm'] == 'none':
                return '%s has not opened its farm: sessions and renders are to come' % name
        elif r['script'] == 'film.py':
            if '2-scenes' not in r['stages']:
                return 'the film %s may still register scenes' % name
        else:
            return '%s (%s) has not ended' % (name, r['script'])
    return None
