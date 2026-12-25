# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the supply orders for sessions, and the limit on the short queue. On the stand-in cluster, with a clock that the
test moves. The pool of a choir's concert: one node, four sessions.

  1. tasks that run on a node that ends soon order no other node: nothing is there to start on it. While tasks are
     being handed out the look ahead is as it was, a task that finds no place orders its node, and so does a start
  2. --short-cap N: no more than N jobs of the kinds that may land in the short queue, alive or on order; the shapes of
     the other queues take over. Without it (0) the orders are those of before"""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ.update(SUPPLY_DRY='1', PILOT_NODE_NAME='nodeS-77')
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import supply

supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
OPTS = ['--no-cpu', '--no-notify', '--poll', '30']


def mkpool(name):
    p = root / name
    r = p / name
    for d in ('q/todo', 'q/run', 'q/done', 'stage', 'farm/out'):
        (r / d).mkdir(parents=True)
    write(r / 'stage/1-lead.json', {})              # not a run that is just starting
    write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'))
    (p / 'runs.txt').write_text(str(r) + '\n')
    pool = supply.Pool(p)
    pool.beats = {}
    beat(pool, '11', 0, 600)                        # a node without GPUs that can host the scheduler
    return pool, r


def beat(pool, jid, gpus, minutes, **more):
    pool.beats[jid] = dict(gpus=gpus, end=clock[0] + minutes * 60, farm_only=False, workers=[], sessions={}, **more)
    tick(pool, 0)


def tick(pool, seconds):
    clock[0] += seconds
    for jid, n in pool.beats.items():
        write(pool.dir / 'nodes' / ('h-%s.json' % jid), dict(n, t=clock[0]))


def task(r, name, minutes, node=None):
    """A session on a quarter of a GPU: waiting, or running on a node."""
    rec = dict(task=name, kind='codex', ngpu=1, minutes=minutes, hard=clock[0] + minutes * 60, clock='start', made=clock[0])
    write(r / 'q' / ('run' if node else 'todo') / ('g_%s.json%s' % (name, '@h-%s' % node if node else '')), rec)


orders = lambda pool: [j['kind'] for j in pool.jobs if not j.get('gone') and not j.get('cancel')]      # noqa: E731

# ---------------------------------------------------------------- 1. running work alone
a = supply.options(OPTS)
pool, r = mkpool('choir')
beat(pool, '20', 8, 35)                             # under FRESH: a node that does not count for what comes next
for i in range(4):
    task(r, 'sing%d' % i, 30, node='20')
st = {}
supply.step(pool, a, st)
assert orders(pool) == [], ('four sessions run where they are and nothing waits: a node is ordered for them', [j['why'] for j in pool.jobs])
task(r, 'hall', 20)                                 # one more, which finds its place on the node
supply.step(pool, a, st)
assert len(orders(pool)) == 1 and '5 GPU tasks waiting or running' in pool.jobs[-1]['why'], ('while tasks are handed out the look ahead is as it was', pool.jobs)
pool, r = mkpool('choir2')
beat(pool, '20', 8, 35)
task(r, 'sing', 30, node='20')
task(r, 'light', 60)
supply.step(pool, a, {})
assert len(orders(pool)) == 1 and '1 GPU tasks find no node' in pool.jobs[-1]['why'], ('the node ends before the session would: another one', pool.jobs)
pool, r = mkpool('choir3')
(r / 'stage/1-lead.json').unlink()                  # a run that starts: its first session is not queued yet
supply.step(pool, a, {})
assert len(orders(pool)) == 1 and pool.jobs[-1]['why'].startswith('a run is starting'), pool.jobs


# ---------------------------------------------------------------- 2. the short queue
def farm(name, *opts):
    """The orders for a farm of 16 GPU hours, every order up at the next look."""
    a = supply.options(OPTS + ['--farm-gpus', '48'] + list(opts))
    pool, r = mkpool(name)
    write(r / 'farm/plan.json', dict(groups=[dict(sid='S1', frames=960, expect_s=60)]))
    write(r / 'farm/open', {})
    st = {}
    for _ in range(9):
        supply.step(pool, a, st)
        tick(pool, 30)
        for j in pool.jobs:
            if j['job'] not in pool.beats:
                supply.SIM.jobs[j['job']]['state'] = 'RUNNING'
                beat(pool, j['job'], j['gpus'], 60, farm=True)
                pool.beats[j['job']]['farm_only'] = True
    return [j['kind'] for j in pool.jobs]


free = farm('plain')
short = lambda kinds: sum(k in supply.SHORT for k in kinds)                                             # noqa: E731
gpus = lambda kinds: sum(supply.KINDS[k][2] for k in kinds)                                             # noqa: E731
assert free == ['farmA8', 'farmL8', 'farmA4', 'farmL4', 'farmA8', 'farmL4', 'farmA2', 'farmL2', 'farmL8'], free
assert short(free) == 4 and gpus(free) == 48
for n in (1, 2, 3):
    got = farm('cap%d' % n, '--short-cap', str(n))
    assert short(got) == n and gpus(got) == 48, ('%d jobs in the short queue, --short-cap %d' % (short(got), n), got)
assert farm('cap0', '--short-cap', '0') == free and farm('cap9', '--short-cap', '9') == free
print('fit_orders ok')
