# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A long session and the node it sits on. The supply on its stand-in cluster, with the default list of session kinds
(gpu8 for two hours, then gpu8L and one gpu8i for four): a session as lib.submit writes it (its clock counts from
the hand-out, grace 75 s, no `clock` field) is ordered a node that lasts for its whole clock.

1. A session of 110 minutes (the solo session of a scene) is ordered a two-hour node, one of 114 too.
2. A session of 115 minutes or more is not ordered two hours (its clock, its grace and the margins of the supply do
   not fit): the order is the four-hour shape, and the log says how long the longest task needs. So with
   `time_scale: 2` a solo session of 220 minutes has its node.
3. A session of 234 minutes (take.NODE_MIN - take.NODE_SPARE: the longest clock a run that can hold a long take is
   started with) has its four-hour node. For one of 238 no four-hour node is ordered, and the log says that no
   session shape of the list lasts that long. Such a clock is refused when the scene starts (take.session_clocks):
   `time_scale: 3` on a solo session of 110 minutes by the names of both keys.
4. A node that is alive takes the long session only when it lives long enough: with 130 minutes left it does not
   count for a session of 150, and a four-hour node is ordered; with 200 left nothing is ordered.
"""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'                      # the supply talks to its stand-in cluster
os.environ['PILOT_NODE_NAME'] = 'nodeT-1'
os.environ['PILOT_CLAUDE_LOGIN'] = '/nonexistent/take_node/login.json'      # no login is looked at: the node is the question
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import time  # noqa: E402
import supply  # noqa: E402

supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
OPTS = ['--no-cpu', '--no-notify', '--poll', '30']
a = supply.options(OPTS)
assert a['sess_kind'] == 'gpu8,gpu8L,gpu8i:1', a['sess_kind']
assert [supply.KINDS[k][1] for k, _ in a['chain']] == [120, 240, 240]


def mkpool(name):
    """A pool with one CPU node alive (the schedulers have a host: no session node is ordered for them)."""
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    pool = supply.Pool(p)
    write(p / 'nodes' / 'h-11.json', dict(gpus=0, end=clock[0] + 36000, farm_only=False, workers=[], sessions={}, t=clock[0]))
    r = p / 'scene'
    for d in ('q/todo', 'q/run', 'q/done', 'stage'):
        (r / d).mkdir(parents=True)
    write(r / 'stage' / '1-lead.json', {})          # not a run that is just starting
    write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'))
    (p / 'runs.txt').write_text(str(r) + '\n')
    return pool, r


def order(name, minutes, alive=None):
    """What the supply orders for one waiting session of this many minutes: ([(kind, minutes of the order)], its log)."""
    pool, r = mkpool(name)
    if alive:
        write(pool.dir / 'nodes' / 'h-22.json', dict(gpus=8, end=clock[0] + alive * 60, farm_only=False, workers=[], sessions={}, t=clock[0]))
    write(r / 'q' / 'todo' / 'g_solo.json', dict(name='solo', kind='codex', ngpu=1, minutes=minutes, grace=75, born=clock[0],
                                                 deadline=clock[0] + minutes * 60, hard=clock[0] + minutes * 60 + 75))
    assert supply.step(pool, a, {})
    log = (pool.dir / 'supply.dry.log').read_text() if (pool.dir / 'supply.dry.log').exists() else ''
    return [(j['kind'], j['minutes']) for j in pool.jobs if not j.get('gone') and not j.get('cancel')], log


# 1. two hours are ordered for a session of up to 114 minutes
for m in (45, 110, 114):
    got, log = order('short%d' % m, m)
    assert got == [('gpu8', 120)], (m, got, log)

# 2. longer: the four-hour shape
for m in (118, 150, 220):
    got, log = order('long%d' % m, m)
    assert got == [('gpu8L', 240)], (m, got, log)
    assert 'the longest needs' in log, log

# 3. the longest session that gets a node, and the first that does not
import take  # noqa: E402

assert take.NODE_MIN == max(supply.KINDS[k][1] for k, _ in a['chain']) == 240 and take.NODE_SPARE == 6
got, log = order('last', take.NODE_MIN - take.NODE_SPARE)
assert got == [('gpu8L', 240)], (got, log)
got, log = order('none', 238)
assert 'g_solo' in log and 'no session shape of the list lasts that long' in log, (got, log)
take.session_clocks(dict(mode='solo', solo_min=take.NODE_MIN - take.NODE_SPARE, time_scale=2.0), True)
try:
    take.session_clocks(dict(mode='solo', solo_min=330, time_scale=3.0), True)
    raise AssertionError('a session of 330 minutes was let through')
except ValueError as e:
    assert '"solo_min" is 330 minutes after "time_scale" 3' in str(e) and '234 minutes or less' in str(e), str(e)
    print(e, flush=True)
assert not [k for k, _ in got if supply.KINDS[k][1] > 120], (got, log)
print('a session of 238 minutes: ordered', got, flush=True)

# 4. a node that is alive counts only when it lives long enough
got, log = order('alive130', 150, alive=130)
assert got == [('gpu8L', 240)] and 'find no node with room that lives long enough' in log, (got, log)
got, log = order('alive200', 150, alive=200)
assert got == [], (got, log)
print('take_node ok')
