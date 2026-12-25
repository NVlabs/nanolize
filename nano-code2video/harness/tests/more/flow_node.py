# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An idle device takes the pictures of a live lock, ahead of final frames. An old attempt cannot
buy another worker. Exercise the node's actual choice and command line without starting Blender."""
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ.update(PILOT_FAKE='1', PILOT_TEST_GPUS='8', PILOT_NODE_NAME='helper')
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import lib, root, run, tree, write
import c2vtree  # noqa: E402
import flow
import ahead
import fq

write(run / 'config.json', dict(lib.read_json(run / 'config.json'), lock_queue=True))
agent = tree / 'node' / 'agent.py'
ag = dict(__file__=str(agent), __name__='agent_head')
with patch.object(sys, 'argv', [str(agent), str(run), '60']):
    exec(compile(agent.read_text().split('signal.signal(signal.SIGTERM')[0], str(agent), 'exec'), ag)

name = 'lock_S1a'
d = run / 's' / name
work = d / 'attempt-first'
(work / 'out').mkdir(parents=True)
(d / 'inputs').mkdir()
(d / 'work').symlink_to('inputs')                    # only the successful task will change this link
claim = run / 'q/run' / ('g_' + name + '.json@node')
done = run / 'q/done' / (name + '.json')
now = time.time()
task = dict(name=name, dir=str(d), question='first', kind='cmd', proof='S1', deadline=now + 900, hard=now + 930)
write(run / 'tasks' / (name + '.json'), task)
write(claim, task)
farm = flow.prepare(run, task, work, claim)
assert farm.parent == run and farm.name.startswith('proof-')
queue = farm / 'queue'
final = run / 'farm'
chunk = fq.chunk_name(0, 1, 5)
write(final / 'todo' / chunk, dict(frames=[1001]))
write(final / 'open', now)

pick = ag['farm_with_work']
write(queue / 'todo' / chunk, dict(frames=[1]))
assert pick() == final, 'the plan is not open yet'
write(queue / 'open', now)
assert pick() == farm, 'the lock takes priority over final frames'
with patch.object(time, 'time', return_value=now):
    need = 1.3 * 5 + 60                              # the farm's allowance for one chunk
    assert flow.ready(run, now + need - 1) is None
    assert flow.ready(run, now + need + 1) == farm
with patch.object(time, 'time', return_value=task['deadline'] + 1):
    assert pick() == final, 'the lock clock has ended'
write(done, dict(name=name, rc=-9))
assert pick() == final, 'the scheduler gave up the lock'
done.unlink()
os.link(claim, root / 'first')
write(claim, task)                                   # same node, same name, same question, another claim
assert not claim.samefile(root / 'first') and pick() == final
os.replace(root / 'first', claim)
assert pick() == farm
(final / 'open').unlink()
assert ag['sessions_to_come']()


class Worker:
    def __init__(self, cmd, **kw):
        self.args = list(map(str, cmd))
        self.rc = None
        self.pid = 1234

    def poll(self):
        return self.rc

    def option(self, key):
        return self.args[self.args.index(key) + 1]


# A controller can finish the join when its queue closes. A new owner of this
# very same task has its own attempt, so a returning node stops rendering.
key = (str(run), name)
ag['running'][key] = dict(proc=Worker([]), task=task, proof=farm, run=run, claim_stat=claim.stat(), file=claim.name)
with patch.object(os, 'killpg') as stop:
    write(queue / 'closed', now)
    ag['reap']()
    assert not stop.called
    (queue / 'closed').unlink()
    for flag in ('failed.flag', 'stop.flag', 'blocked.json'):
        write(run / flag, now)
        assert not flow.active(farm)
        (run / flag).unlink()
    os.link(claim, root / 'saved')
    write(claim, task)
    ag['reap']()
    stop.assert_called_once_with(1234, 15)
    os.replace(root / 'saved', claim)
    write(done, {})
    ag['reap']()
    assert stop.call_count == 2
    done.unlink()
del ag['running'][key]

# Eight devices, three reserved for sessions including the one busy device, and one rejected.
ag['on_gpu'][0].add((str(run), 'busy'))
ag['rejected'].add(7)
for i in range(2, 9):
    write(queue / 'todo' / fq.chunk_name(0, i, 5), dict(frames=[i]))
workers = ag['workers']
with patch.object(subprocess, 'Popen', Worker):
    ag['farm_workers']()
    assert len(workers) == 4 and set(workers) <= set(range(1, 7)), workers
    for gpu, row in workers.items():
        p = row['proc']
        assert row['farm'] == farm and str(tree / 'node' / 'pworker.py') in p.args
        assert p.option('CUDA_VISIBLE_DEVICES') == str(gpu) and p.option('-t') == '8'
        assert p.option('--wid') == row['wid'] and Path(p.option('--farm')) == farm
        assert now < float(p.option('--deadline')) <= ag['T_END']
    write(queue / 'closed', now)
    with patch.object(os, 'killpg') as stop:
        ag['farm_workers']()
        assert stop.call_count == 4
    for row in workers.values():
        row['proc'].rc = 3
    assert pick() is None, 'nothing more may start after the join'
    ag['farm_workers']()
    assert not workers and ag['rejected'] == {7}, 'a failed proof must not disqualify a GPU for final frames'
    (queue / 'closed').unlink()
    for g in ag['GPUS']:
        ag['fails'][(farm, g)] = 3
    write(final / 'open', now)
    assert pick() == final, 'a failing proof cannot keep buying helpers on this node'
    (final / 'open').unlink()
    write(queue / 'closed', now)
    early = run / 'ahead-one'
    ahead.directories(early)
    write(final / 'ahead.json', dict(name=early.name))
    write(early / 'plan.json', dict(kind='ahead', look_after=False))
    write(early / 'open', now)
    write(early / 'todo' / chunk, dict(frames=[1001]))
    assert pick() == early
    q = fq.Queue(early, 'early')
    assert not ahead.pause(q, ag['T_END'])
    another = run / 'q/todo/g_session.json'
    write(another, {})
    assert ahead.pause(q, ag['T_END']) and pick() is None
    another.unlink()
    peer = root / 'peer'
    (run.parent / 'runs.txt').write_text(str(peer))
    write(peer / 'q/todo/g_lock.json', {})
    assert ahead.pause(q, ag['T_END']) and pick() is None
    (run.parent / 'runs.txt').unlink()
    cfg = lib.read_json(run / 'config.json')
    for fields in (dict(lock_queue=False), dict(film_look='none')):
        write(run / 'config.json', dict(cfg, **fields))
        assert not ahead.active(early)
    write(run / 'config.json', cfg)
    write(run / 'farm_hold.json', dict(go=False))
    assert not ahead.active(early)
    (run / 'farm_hold.json').unlink()
    ag['farm_workers']()
    assert len(workers) == 1
    gpu, row = next(iter(workers.items()))
    assert row['farm'] == early and row['proc'].option('-t') == '8'
    write(final / 'ahead.json', dict(name='ahead-next'))
    assert ahead.pause(q, ag['T_END']) and pick() is None
    row['proc'].rc = 3
    ag['farm_workers']()
    assert not workers and ag['rejected'] == {7}
print('flow_node ok')
