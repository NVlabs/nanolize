# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The time a run waits for a person does not count against its tasks. A task that sat in the queue when the run
stopped to wait kept its deadline: at the release no node took it (its time was over) and the scheduler reported it
lost at once. Now the wait is added to the deadline on both sides, like a hold on an account, and time that is both
a wait and a hold counts once."""
import os
import sys
os.environ['PILOT_NODE_NAME'] = 'nodeA-101'
for k in ('PILOT_NO_HOST', 'PILOT_FARM_ONLY', 'PILOT_FAKE'):
    os.environ.pop(k, None)
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import time
import gate
import hold

lib.pace = lambda: None
(root / 'runs.txt').write_text(str(run) + '\n')
now = float(int(time.time()))
near = lambda a, b: abs(a - b) < 5


def shift(kind, since, **kw):
    hold._cache.clear()
    return hold.shift(root, kind, since, **kw)


# ---- 1. a task with one minute of time sits in the queue; ten seconds later its run stops to wait, for 33 minutes
lib.code_task('probe', [], 'true', ngpu=0, minutes=1)
t = dict(lib.read_json(run / 'tasks/probe.json'), born=now - 2000, deadline=now - 1940, hard=now - 1910)
for p in (run / 'tasks/probe.json', run / 'q/todo/c_probe.json'):
    write(p, t)
lib.C.SUB['probe'] = t
gate.block(run, '4-shots', 'shot S2 needs 2 successful authors', ['-'])
write(run / 'blocked.json', dict(lib.read_json(run / 'blocked.json'), at=now - 1990))
assert gate.resume(run)['stage'] == '4-shots'
hold._cache.clear()
assert near(lib._hard('probe'), now + 80), 'a task that sat in the queue while its run waited has lost its time: %+.0f s' % (lib._hard('probe') - now)

# the node takes it, with the deadline that counts now
old = sys.argv
sys.argv = ['agent.py', str(root), '10']
ag = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ag)
sys.argv = old
ag['T_END'], ag['GPUS'], taken = time.time() + 7200, [], []
ag['launch'] = lambda key, task, fn, mine, r: taken.append(task)
hold._cache.clear()
ag['claim']()
assert [x['name'] for x in taken] == ['probe'], 'no node took the task after the release: %s' % os.listdir(run / 'q/todo')
assert near(taken[0]['hard'], now + 80) and near(taken[0]['shifted'], 1990) and near(taken[0]['deadline'], now + 50), taken[0]
claim = [p for p in (run / 'q/run').iterdir()]
assert len(claim) == 1 and near(lib.read_json(claim[0])['hard'], now + 80), 'the deadline that counts is in the claimed task'

# the scheduler does not report it lost
got = lib.wait(['probe'], tick=lambda: record(run / 's' / 'probe'))
assert got['probe'].get('rc') == 0 and not got['probe'].get('lost'), got

# ---- 2. the waits of a run, and how they add up with the holds
(run / 'waited.jsonl').unlink()
gate.block(run, '4-shots', 'shot S2 needs 2 successful authors', ['-'])
write(run / 'blocked.json', dict(lib.read_json(run / 'blocked.json'), at=now - 1000))
assert gate.waits(run) == [(now - 1000, None)]
assert near(shift('codex', now - 2000, run=run), 1000) and near(shift('cmd', now - 400, run=run), 400) and shift('codex', now - 2000) == 0
assert gate.resume(run)['stage'] == '4-shots'
w = gate.waits(run)
assert len(w) == 1 and w[0][0] == now - 1000 and near(w[0][1], now), 'the wait that is over is written down: %s' % w
assert near(shift('codex', now - 2000, run=run), 1000)
(root / 'holds').mkdir(exist_ok=True)
(root / 'holds' / ('codex-%d-%d.json' % (now - 1500, now - 500))).write_text('{}')
assert near(shift('codex', now - 2000, run=run), 1500), 'a hold from -1500 to -500 and a wait from -1000 to 0 are 1500 s'
assert near(shift('claude', now - 2000, run=run), 1000) and near(shift('codex', now - 2000), 1000)
(root / 'holds' / ('codex-%d-%d.json' % (now - 1500, now - 500))).unlink()
print('review_block_clock ok')
