# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The supply and the node count a waiting session by the same rules. The supply on its stand-in cluster, a made-up
pool, no session.

1. One clock (hold.claim_clock): while the login is held for a long session, a short Claude session that the login
   still covers counts as demand (the node would take it); one the login does not cover does not. After a hold of
   90 minutes on a session of 180, the supply orders for the 181 minutes the node will hold it to, not for the 91
   its unshifted deadline shows: the four-hour shape.
2. Seats: a node takes only so many Claude sessions at once (agent.MAXCLAUDE, in its heartbeat as `max_claude`).
   A node with GPUs to spare and all its seats taken is no place for one more Claude session: a node is ordered.
   With a seat free, with a limit above what the node runs, for a session that is not a Claude session, and for a
   node that does not say its limit (as before), nothing is ordered.
3. A pool whose run gives its writing seats to Claude sessions (`authors`: "claude") is ordered nodes with the
   limit of a pool without Codex (supply.ALL_CLAUDE), as with `no_codex`; `--max-claude` gives another number, also
   to a node ordered by hand; a pool with neither orders nodes with the node's own limit. The order's record says
   the number, and a session is placed on an order only while the order has a seat.
"""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'                      # the supply talks to its stand-in cluster
os.environ['PILOT_NODE_NAME'] = 'nodeT-1'
os.environ['PILOT_CLAUDE_LOGIN'] = '/nonexistent/pool_claims/login.json'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import time  # noqa: E402
from unittest.mock import patch  # noqa: E402
import hold  # noqa: E402
import supply  # noqa: E402

supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
a = supply.options(['--no-cpu', '--no-notify', '--poll', '30'])


def mkpool(name, **config):
    """A pool with one CPU node alive (the schedulers have a host: no session node is ordered for them)."""
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    pool = supply.Pool(p)
    write(p / 'nodes' / 'h-11.json', dict(gpus=0, end=clock[0] + 36000, farm_only=False, workers=[], sessions={}, t=clock[0]))
    r = p / 'scene'
    for d in ('q/todo', 'q/run', 'q/done', 'stage'):
        (r / d).mkdir(parents=True)
    write(r / 'stage' / '1-lead.json', {})          # not a run that is just starting
    write(r / 'config.json', dict(dict(res=[256, 144], frames=9, fable=False, view_s=1), **config))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'))
    (p / 'runs.txt').write_text(str(r) + '\n')
    return pool, r


def orders(pool):
    return [(j['kind'], j['minutes']) for j in pool.jobs if not j.get('gone') and not j.get('cancel')]


# ---- 1. one clock for the node and the supply
pool, r = mkpool('covered')
q = dict(kind='claude', born=clock[0], minutes=25, grace=75, deadline=clock[0] + 1500, hard=clock[0] + 1575)
write(pool.dir / 'hold.claude', dict(start=clock[0], auto='login', need=183.25))
write(r / 'q/todo/g_solo.json', q)
write(r / 'q/todo/c_judge.json', dict(q, ngpu=0))
assert 'claude' in hold.held(pool.dir), 'the made-up hold is not read as one'
with patch.object(hold, 'claude_left', return_value=80):
    tasks, nc, _, _ = supply.demand(pool)
    assert len(tasks) == nc == 1, 'a hold for a long clock hid sessions that the login covers: %r, %r' % (tasks, nc)
with patch.object(hold, 'claude_left', return_value=15):
    assert supply.demand(pool)[:2] == ([], 0), 'sessions the login does not cover count as demand'

pool, r = mkpool('renewed')
born = clock[0] - 90 * 60
write(pool.dir / 'holds' / ('claude-%d-%d.json' % (born, clock[0])), {})
task = dict(kind='claude', minutes=180, grace=75, born=born, deadline=born + 10800, hard=born + 10875)
write(r / 'q/todo/g_solo.json', task)
same = hold.claim_clock(pool.dir, task, r, clock[0])
assert abs(same['hard'] - (clock[0] + 180 * 60 + 75)) < 5 and same.get('restamp'), 'the hold of 90 minutes is not added to the deadline: %r' % (same,)      # its 180 minutes and its grace count from the hold's end
assert supply.step(pool, a, {})
assert [j['minutes'] for j in pool.jobs] == [240], 'ordered against the unshifted deadline: %r' % (orders(pool),)
print('one clock: a session the login covers counts during a hold; after a hold the order is for the shifted deadline', flush=True)


# ---- 2. seats on a node that is alive
def waits(name, kind, node, **config):
    """What is ordered for one waiting session of 45 minutes beside a session node with 8 GPUs and 3 hours left."""
    pool, r = mkpool(name, **config)
    write(pool.dir / 'nodes' / 'h-22.json', dict(dict(gpus=8, end=clock[0] + 180 * 60, farm_only=False, workers=[], sessions={}, t=clock[0]), **node))
    write(r / 'q' / 'todo' / 'g_w05.json', dict(kind=kind, minutes=45, clock='start', grace=30, hard=clock[0] + 45 * 60 + 30))
    assert supply.step(pool, a, {})
    return orders(pool), pool


got, pool = waits('full', 'claude', dict(claude=8, max_claude=8))
assert got == [('gpu8', 120)], 'a node with every Claude seat taken counted as room for one more: %r' % (got,)
assert pool.jobs[-1].get('claude') == 8, pool.jobs[-1]
for name, kind, node in (('seat', 'claude', dict(claude=7, max_claude=8)), ('wide', 'claude', dict(claude=8, max_claude=48)),
                         ('codex', 'codex', dict(claude=8, max_claude=8)), ('silent', 'claude', dict(claude=8)), ('old', 'claude', {})):
    got, _ = waits(name, kind, node)
    assert got == [], 'a node was ordered though the one alive has room (%s): %r' % (name, got)
assert supply.seats(dict(max_claude=8, claude=3)) == 5 and supply.seats(dict(max_claude=8, claude=3), running=6) == 2
assert supply.seats(dict(claude=3)) is None and supply.seats(dict(max_claude='x')) is None and supply.seats(dict(max_claude=2, claude=5)) == 0
print('seats: a node whose Claude seats are taken is no place for one more Claude session; any other case is as it was', flush=True)

# ---- 3. the limit a new node gets, and the seats of an order
for name, config, flag, want in (('plain', {}, 0, 8), ('authors', dict(authors='claude'), 0, supply.ALL_CLAUDE),
                                 ('nocodex', dict(no_codex=True), 0, supply.ALL_CLAUDE), ('flag', dict(authors='claude'), 48, 48)):
    pool, r = mkpool('cap-' + name, **config)
    pool.max_claude = flag
    assert pool.no_codex() == bool(config), (name, pool.no_codex())
    assert pool.add('gpu8', why='test'), name
    assert pool.jobs[-1]['claude'] == want, 'a node of a pool with %r and --max-claude %d is ordered with %r Claude seats, not %d' % (
        config, flag, pool.jobs[-1].get('claude'), want)
# ten Claude sessions wait, no session node alive: one order of a plain pool has 8 seats, so a second node is ordered
pool, r = mkpool('ten')
for i in range(10):
    write(r / 'q' / 'todo' / ('g_w%02d.json' % i), dict(kind='claude', minutes=45, clock='start', grace=30, hard=clock[0] + 45 * 60 + 30))
assert supply.step(pool, a, {})
assert len(orders(pool)) == 2, 'ten Claude sessions and nodes of 8 seats: %r' % (orders(pool),)
pool, r = mkpool('ten-authors', authors='claude')
for i in range(10):
    write(r / 'q' / 'todo' / ('g_w%02d.json' % i), dict(kind='claude', minutes=45, clock='start', grace=30, hard=clock[0] + 45 * 60 + 30))
assert supply.step(pool, a, {})
assert len(orders(pool)) == 1 and pool.jobs[-1]['claude'] == supply.ALL_CLAUDE, orders(pool)
print('pool_claims ok: the limit of a new node follows `authors` and --max-claude, and the supply places sessions by it')
