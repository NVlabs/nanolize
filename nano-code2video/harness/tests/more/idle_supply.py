# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The supply's side of "when may capacity be given up" (idle.py). A run that was just released has no scheduler
yet, so none of its tasks waits: the order made for it must stay (it was taken back two minutes after every resume
and made again when the tasks came). And every round says what it wants, for the nodes to read before they leave.
On the stand-in cluster, with a clock that the test moves."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'
os.environ['PILOT_NODE_NAME'] = 'nodeS-78'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import gate
import hold
import supply
import idle                                         # noqa: F401  (the rule the supply writes its view for)

supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
cmds = []
slurm0 = supply.slurm
supply.slurm = lambda cmd, timeout=60: (cmds.append(list(cmd)), slurm0(cmd, timeout))[1]
a = supply.options(['--no-notify', '--poll', '30'])
sent = lambda kind='': [c[c.index('-J') + 1][4:] for c in cmds if c[0] == 'sbatch' and c[c.index('-J') + 1][4:].startswith(kind)]     # noqa: E731
cancelled = lambda: sum(1 for c in cmds if c[0] == 'scancel')                                                                    # noqa: E731
pending = lambda pool: [j for j in pool.jobs if not j.get('seen') and not j.get('gone') and not j.get('cancel')]                 # noqa: E731
logtext = lambda pool: (pool.dir / 'supply.dry.log').read_text() if (pool.dir / 'supply.dry.log').exists() else ''               # noqa: E731


def mkpool(name):
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    pool = supply.Pool(p)
    pool.alive = {}
    return pool


def mkrun(pool, name):
    r = pool.dir / name
    for d in ('q/todo', 'q/run', 'q/done', 'stage', 'lease'):
        (r / d).mkdir(parents=True)
    write(r / 'stage' / '1-lead.json', {})          # not a run that is just starting
    write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'))
    with open(pool.dir / 'runs.txt', 'a') as f:
        f.write(str(r) + '\n')
    return r


def node(pool, jid, gpus, minutes, farm_only=False):
    pool.alive[jid] = dict(gpus=gpus, end=clock[0] + minutes * 60, farm_only=farm_only, workers=[], sessions={})
    write(pool.dir / 'nodes' / ('h-%s.json' % jid), dict(pool.alive[jid], t=clock[0]))


def tick(pool, seconds):
    clock[0] += seconds
    for jid, n in pool.alive.items():
        write(pool.dir / 'nodes' / ('h-%s.json' % jid), dict(n, t=clock[0]))


def rounds(pool, st, n, seconds=30):
    for _ in range(n):
        tick(pool, seconds)
        assert supply.step(pool, a, st)


view = lambda pool: lib.read_json(pool.dir / 'supply.dry.view.json')      # noqa: E731

# ---------------------------------------------------------------- 1. the order made for a run that was released stays
pool = mkpool('p1')
r = mkrun(pool, 'scene')
st = {}
gate.block(r, '4-shots', 'shot S2 has one author', ['add an author'])
assert supply.step(pool, a, st) and not sent(), 'the run waits for a person: nothing is ordered'
assert gate.resume(r)                               # the person lets it go on; no node of the pool is alive
clock[0] = time.time() + 1
assert supply.step(pool, a, st)
assert sent() == ['cpu', 'gpu8'], sent()            # a node for its scheduler, and GPUs: nothing alive can host one
assert 'no node alive that can host a scheduler' in logtext(pool)
rounds(pool, st, 6)                                 # three minutes: no task waits, because no scheduler runs yet
assert cancelled() == 0 and [j['kind'] for j in pending(pool)] == ['cpu', 'gpu8'], (
    'the GPU order for the released run was taken back before its scheduler had a node', cancelled(), pending(pool), logtext(pool)[-600:])
assert 'scene was let go on a moment ago: the session orders that have not started stay' in logtext(pool)
assert view(pool)['let_go'] == ['scene']
# its scheduler has had a node for a while, the ten minutes are over and still nothing waits: the rule that was there
cpu = [j['job'] for j in pool.jobs if j['kind'] == 'cpu'][0]
supply.SIM.jobs[cpu]['state'] = 'RUNNING'
node(pool, cpu, 0, 80)
write(r / 'lease' / 'hb', dict(t=clock[0] + 5, term=2))
rounds(pool, st, 4)
assert cancelled() == 0, 'inside the ten minutes'
rounds(pool, st, 20)                                # ten more minutes
assert cancelled() == 1 and [j['kind'] for j in pending(pool)] == [] and view(pool)['let_go'] == [], (cancelled(), pending(pool))
assert 'the session nodes alive are enough' in logtext(pool)

# a run that goes on without having waited is not "released": the order for it goes back after two minutes, as before
pool = mkpool('p2')
r = mkrun(pool, 'scene')
st, n0 = {}, cancelled()
assert supply.step(pool, a, st) and [j['kind'] for j in pending(pool)] == ['cpu', 'gpu8']
rounds(pool, st, 6)
assert cancelled() == n0 + 1 and [j['kind'] for j in pending(pool)] == ['cpu'], (cancelled(), pending(pool))

# ---------------------------------------------------------------- 2. what the round wants, for the nodes to read
pool = mkpool('p3')
node(pool, '11', 0, 600)                            # a node without GPUs hosts the schedulers
r = mkrun(pool, 'scene')
write(r / 'lease' / 'hb', dict(t=clock[0], term=1))
st = {}
assert supply.step(pool, a, st)
v = view(pool)
assert v['farm_want'] == 0 and v['lead'] == 12.0 and abs(v['t'] - clock[0]) < 1e-6 and not (pool.dir / idle.VIEW).exists(), v
write(r / 'farm_forecast.json', dict(gpu_hours=4.0, at=clock[0] + 8 * 60, measured=True))      # inside the lead
assert supply.step(pool, a, st)
v = view(pool)
assert v['farm_want'] == 20 and sent('farm'), (v, sent())     # 4 GPU hours in 12 minutes
# a node that reads this view stays although nothing waits for it; without the view it goes by the forecast alone
write(pool.dir / idle.VIEW, dict(v, t=time.time()))
write(r / 'farm_forecast.json', dict(gpu_hours=4.0, at=time.time() + 40 * 60, measured=True))  # as if it had moved away since
write(r / 'lease' / 'hb', dict(t=time.time(), term=1))
hold._cache.clear()
see = idle.view(pool.dir, time.time())
assert idle.keep(see, frames_only=True) == 'the supply wants 20 GPUs for frames', idle.keep(see, frames_only=True)
assert idle.keep(dict(see, supply=None), frames_only=True) is None
print('idle_supply ok')
