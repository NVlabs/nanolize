# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A node that has nothing left to do gives its GPUs back after the short grace (agent.spare, idle.py). First the
agent's own function with a clock the test moves: the grace, what the node itself carries, the last look before
leaving, the two kinds of node, the setting. Then two real agents on two small pools, in real time: one leaves by
itself while its film is still being cut, the other (idle_grace_s off) stays until the film has ended, as before."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_') and k not in ('PILOT_FAKE', 'PILOT_FAKE_SLEEP'):
        del os.environ[k]
os.environ.update(PILOT_FAKE='1', PILOT_TEST_GPUS='2', PILOT_NODE_NAME='gpuA-901', PILOT_NO_HOST='1')
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import idle

T0 = time.time()


def mkpool(name):
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    write(p / 'nodes' / 'cpu-1.json', dict(t=T0 + 3600, gpus=0, end=T0 + 9000))      # a node without GPUs is alive (the test's clock runs ahead)
    return p


def mkrun(pool, name, script='sched.py', stages=(), cfg=None, ended=False):
    r = pool / name
    for d in ('q/todo', 'q/run', 'q/done', 'q/agents', 'stage', 'lease'):
        (r / d).mkdir(parents=True)
    write(r / 'config.json', dict(dict(res=[256, 144], frames=9, fable=False, view_s=1), **(cfg or {})))
    write(r / 'sched.json', dict(script=script))
    for s in stages:
        write(r / 'stage' / (s + '.json'), {})
    lib.release.pin(r, lib.read_json(r / 'config.json'), script)
    if ended:
        (r / 'stop.flag').write_text('')
    with open(pool / 'runs.txt', 'a') as f:
        f.write(str(r) + '\n')
    return r


def beat(t, *runs):
    for r in runs:
        write(r / 'lease' / 'hb', dict(t=t, term=1))


# ---------------------------------------------------------------- 1. the agent's function, with a clock that the test moves
pool = mkpool('pool')
film = mkrun(pool, 'film', script='film.py', stages=['1-show', '2-scenes'])       # the film is being cut: CPU work only
done = mkrun(pool, 's1', stages=['1-lead', '6-farm', '7-film'], ended=True)
old = sys.argv
sys.argv = ['agent.py', str(pool), '10']
ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
sys.argv = old
assert ag['GPUS'] == [0, 1] and not ag['FARM_ONLY'] and ag['HPOOL'] == pool
said = []
ag['log'] = lambda *a: said.append(' '.join(str(x) for x in a))


def fresh():
    ag['_spare'].update(at=0.0, since=None, why='not looked at yet', grace=None, said=0.0)


LIVE = [film]


def spare(dt, busy=-100.0, worked=True):
    """The agent's answer `dt` seconds into the test's clock; the node ran its last task at `busy`. The schedulers
    of the runs in work answer."""
    beat(T0 + dt, *LIVE)
    return ag['spare'](T0 + dt, T0 + busy, worked)


assert spare(0) is None and ag['_spare']['since'] == T0 and ag['_spare']['grace'] == 45.0
assert spare(20) is None and spare(44) is None
q = spare(50)
assert q and abs(q - 50) < 1e-6, q                  # nothing left for 50 s, and the grace is 45
assert spare(50, busy=30) is None, 'its own last task ended 20 s ago'
# what the node itself carries: a task, a farm worker, a scheduler; and a node without GPUs is never asked
for holder, key in (('running', ('r', 't')), ('workers', 0), ('scheds', 'r')):
    ag[holder][key] = {}
    assert spare(60) is None, holder
    del ag[holder][key]
assert spare(60)
gp = list(ag['GPUS'])
del ag['GPUS'][:]
assert spare(60) is None
ag['GPUS'].extend(gp)
# the last look before leaving: a task that was queued a moment ago keeps the node, and the count starts again
fresh()
assert spare(0) is None and spare(41) is None
write(film / 'q' / 'todo' / 'g_lk.json', dict(name='lk', kind='cmd', ngpu=1))
assert spare(47) is None and ag['_spare']['since'] is None and '1 GPU tasks of film wait' in ag['_spare']['why'], ag['_spare']
os.rename(film / 'q' / 'todo' / 'g_lk.json', pool / 'kept-g_lk.json')
assert spare(60) is None and ag['_spare']['since'] == T0 + 60
assert spare(100) is None and spare(106)
assert any('without work, and it stays: 1 GPU tasks of film wait' in x for x in said), said
# a scene that is still to come keeps a node that takes sessions; a frames-only node that has worked goes when the
# farm is forecast further off than another node takes, and stays when it is not, or when it has not worked yet
s2 = mkrun(pool, 's2', stages=['1-lead'])
write(s2 / 'farm_forecast.json', dict(gpu_hours=3.0, at=T0 + 40 * 60, measured=False))
LIVE.append(s2)
fresh()
assert spare(0) is None and spare(60) is None and 'has not opened its farm' in ag['_spare']['why'], ag['_spare']
ag['FARM_ONLY'] = True
fresh()
assert spare(0) is None and spare(50), ag['_spare']
fresh()
assert spare(0, worked=False) is None and spare(50, worked=False) is None and 'has not worked yet' in ag['_spare']['why'], ag['_spare']
ag['FARM_STAY'] = 45.0                              # the lead the supply ordered this node with
fresh()
assert spare(50) is None and 'forecast' in ag['_spare']['why'], ag['_spare']
ag['FARM_STAY'] = 12.0
write(s2 / 'stage' / '4-shots.json', {})            # its shots are chosen: the farm can open at any moment
fresh()
assert spare(0) is None and spare(50) is None and 'can open at any moment' in ag['_spare']['why'], ag['_spare']
ag['FARM_ONLY'] = False
(s2 / 'stop.flag').write_text('')
LIVE.remove(s2)
# the setting: a shorter grace; 360 or off is the rule that was there
write(film / 'config.json', dict(lib.read_json(film / 'config.json'), idle_grace_s=20))
fresh()
assert spare(0) is None and spare(15) is None and spare(25)
for off in (360, 'off'):
    write(film / 'config.json', dict(lib.read_json(film / 'config.json'), idle_grace_s=off))
    fresh()
    assert spare(0) is None and spare(50) is None and spare(1000) is None, off

# ---------------------------------------------------------------- 2. two real agents, in real time
import subprocess

pa, pb = mkpool('pa'), mkpool('pb')
fa = mkrun(pa, 'film', script='film.py', stages=['1-show', '2-scenes'], cfg=dict(idle_grace_s=10))
fb = mkrun(pb, 'film', script='film.py', stages=['1-show', '2-scenes'], cfg=dict(idle_grace_s='off'))
env = dict(os.environ, PILOT_FAKE='1', PILOT_TEST_GPUS='2', PILOT_NO_HOST='1')
logs, procs = {}, {}
beat(time.time(), fa, fb)
for name, p in (('gpuA-11', pa), ('gpuB-12', pb)):
    logs[name] = open(p / 'agent.out', 'w')
    procs[name] = subprocess.Popen([sys.executable, '-B', str(tree / 'node' / 'agent.py'), str(p), '10'], env=dict(env, PILOT_NODE_NAME=name),
                                   stdin=subprocess.DEVNULL, stdout=logs[name], stderr=subprocess.STDOUT)
beat(time.time(), fa, fb)
start = time.time()
while time.time() - start < 75 and procs['gpuA-11'].poll() is None:
    for p, f in ((pa, fa), (pb, fb)):
        write(p / 'nodes' / 'cpu-1.json', dict(t=time.time(), gpus=0, end=time.time() + 3000))
        beat(time.time(), f)
    time.sleep(1)
took = time.time() - start
out_a = (pa / 'agent.out').read_text()
assert procs['gpuA-11'].poll() == 0, 'the node of the film that is being cut should have left by itself\n' + out_a[-1500:]
assert 10 <= took < 60, took
assert 'nothing is left for this node in the pool' in out_a and 'it gives its 2 GPUs back' in out_a and 'agent gpuA-11 ends' in out_a, out_a[-1500:]
assert not (pa / 'nodes' / 'gpuA-11.json').exists(), 'its heartbeat is gone: the supply no longer counts it'
ev = [json.loads(x) for x in (pa / 'events.jsonl').read_text().split('\n') if x.strip()]
assert any(e.get('ev') == 'node' and e.get('node') == 'gpuA-11' and 'nothing left' in e.get('what', '') and e.get('gpus') == 2 for e in ev), ev
# the other pool has the rule switched off: its node is still there, and leaves when the film has ended, as before
assert procs['gpuB-12'].poll() is None, (pb / 'agent.out').read_text()[-1500:]
assert (pb / 'nodes' / 'gpuB-12.json').exists()
(fb / 'stop.flag').write_text('')
procs['gpuB-12'].wait(timeout=30)
out_b = (pb / 'agent.out').read_text()
assert procs['gpuB-12'].returncode == 0 and 'nothing is left for this node' not in out_b and 'agent gpuB-12 ends' in out_b, out_b[-1500:]
for f in logs.values():
    f.close()
print('idle_node ok')
