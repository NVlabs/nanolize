# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Session starts are paced on the account's side. The slots of two pools that work on the same account come from
one folder (PILOT_STARTS, hold.starts_dir), so together they start no faster than one pool; without the variable
each pool paces alone, as before. Both sides are tried: the nodes' starts (agent.start_slot) and what the
schedulers hand out (lib.pace, two processes). Then the way the variable travels: tools/launch.sh sets it for a
real start and not for a dry run or a test, the supply hands its whole environment to the nodes, and a node starts
a scheduler with the environment it has."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ.update(PILOT_FAKE='1', PILOT_TEST_GPUS='2', PILOT_NODE_NAME='gpuA-901', PILOT_START_GAP='0.2', PILOT_SUBMIT_GAP='0.2')
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import hold

GAP = 0.2
shared = root / 'account' / 'starts'


def mkpool(name):
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    return p


def mkrun(pool, name):
    r = pool / name
    for d in ('q/todo', 'q/run', 'q/done', 'q/agents', 'stage', 'lease'):
        (r / d).mkdir(parents=True)
    write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'))
    with open(pool / 'runs.txt', 'a') as f:
        f.write(str(r) + '\n')
    return r


def head(pool):
    old = sys.argv
    sys.argv = ['agent.py', str(pool), '20']
    ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
    exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
    sys.argv = old
    ag['log'] = lambda *a: None
    return ag


def slots(d, letter):
    return {int(p.name[1:]) for p in Path(d).glob(letter + '[0-9]*')} if Path(d).is_dir() else set()


pa, pb = mkpool('pa'), mkpool('pb')
ra, rb = mkrun(pa, 'scene'), mkrun(pb, 'scene')

# ---------------------------------------------------------------- 1. where the slots are
assert hold.starts_dir(pa) == pa / 'starts' and hold.starts_dir(pb) == pb / 'starts', 'without the variable: the pool\'s own folder'
os.environ['PILOT_STARTS'] = str(shared)
assert hold.starts_dir(pa) == shared == hold.starts_dir(pb) and shared.is_dir(), 'one folder for every pool, made when it is first asked for'
(root / 'file').write_text('')
os.environ['PILOT_STARTS'] = str(root / 'file' / 'starts')
assert hold.starts_dir(pa) == pa / 'starts', 'a folder that cannot be made: the pool paces alone rather than not at all'
os.environ['PILOT_STARTS'] = str(shared)

# ---------------------------------------------------------------- 2. the nodes of two pools
A, B = head(pa), head(pb)
assert A['POOL'] == pa and B['POOL'] == pb and A['START_GAP'] == GAP


def burst(seconds):
    """A node of each pool asks for a start as fast as it can, in turn. -> starts of a, of b, slots that passed."""
    while time.time() % GAP > 0.2 * GAP:
        time.sleep(0.002)
    t0, got, i = time.time(), [0, 0], 0
    while time.time() - t0 < seconds:
        for k in ((0, 1) if i % 2 == 0 else (1, 0)):
            got[k] += bool((A, B)[k]['start_slot']())
        i += 1
        time.sleep(0.004)
    return got[0], got[1], int(time.time() / GAP) - int(t0 / GAP) + 1


na, nb, passed = burst(3.0)
assert na + nb <= passed, 'two pools that share the folder start one session a slot between them: %d + %d in %d slots' % (na, nb, passed)
assert na >= 1 and nb >= 1 and na + nb >= passed - 3, (na, nb, passed)
assert len(slots(shared, 'a')) == na + nb and not (pa / 'starts').exists() and not (pb / 'starts').exists()
del os.environ['PILOT_STARTS']
na, nb, passed = burst(3.0)
assert na <= passed and nb <= passed, 'each pool keeps its own gap'
assert na + nb > passed + 3, 'without the variable each pool paces alone: %d + %d starts in %d slots' % (na, nb, passed)
assert len(slots(pa / 'starts', 'a')) == na and len(slots(pb / 'starts', 'a')) == nb and slots(pa / 'starts', 'a') & slots(pb / 'starts', 'a')

# ---------------------------------------------------------------- 3. the schedulers of two pools (lib.pace)
import subprocess

pacer = root / 'pacer.py'
pacer.write_text('''import json, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import c2vtree
import lib
lib.C.RUN = Path(sys.argv[2])
while time.time() < float(sys.argv[3]):
    time.sleep(0.005)
ts = []
for _ in range(int(sys.argv[4])):
    lib.pace()
    ts.append(time.time())
Path(sys.argv[5]).write_text(json.dumps(ts))
''')
N = 8


def paced(tag, more):
    env = dict({k: v for k, v in os.environ.items() if k != 'PILOT_STARTS'}, **more)
    start = time.time() + 8                                    # both begin at the same moment, whatever their imports took
    ps = [subprocess.Popen([sys.executable, '-B', str(pacer), str(tree), str(r), str(start), str(N), str(root / ('%s-%s.json' % (tag, r.parent.name)))],
                           env=env, stdin=subprocess.DEVNULL) for r in (ra, rb)]
    assert [p.wait(timeout=120) for p in ps] == [0, 0]
    ts = [json.loads((root / ('%s-%s.json' % (tag, p.name))).read_text()) for p in (pa, pb)]
    assert all(t[0] < start + 4 for t in ts), 'a process began too late for this test to say anything'
    return ts


before = (slots(pa / 'starts', 's'), slots(pb / 'starts', 's'))
ta, tb = paced('one', dict(PILOT_STARTS=str(shared)))
both = sorted(ta + tb)
assert len(slots(shared, 's')) == 2 * N, 'every hand-out of both pools has a slot of its own: %d slots for %d' % (len(slots(shared, 's')), 2 * N)
assert both[-1] - both[0] >= (2 * N - 2) * GAP, 'sixteen hand-outs of two pools take as long as sixteen of one: %.2f s' % (both[-1] - both[0])
assert (slots(pa / 'starts', 's'), slots(pb / 'starts', 's')) == before, 'the pools\' own folders are not used'
ta, tb = paced('two', {})
sa, sb = slots(pa / 'starts', 's'), slots(pb / 'starts', 's')
assert len(sa) == N and len(sb) == N and len(sa & sb) >= 3, 'alone, both pools take the same slots: %s %s' % (sorted(sa), sorted(sb))
assert max(ta + tb) - min(ta + tb) < (2 * N - 2) * GAP, 'and are done in about half the time: %.2f s' % (max(ta + tb) - min(ta + tb))

# ---------------------------------------------------------------- 4. how the variable gets from the start to a scheduler
# the supply hands its whole environment to every job, the job's script puts the agent in its place, and the agent
# starts a scheduler without naming an environment: the scheduler has the node's
assert (tree / 'pool' / 'supply.py').read_text().count("exp = 'ALL,PILOT_HOME=%s' % V2") == 1 and "'--export=' + exp" in (tree / 'pool' / 'supply.py').read_text()
assert (tree / 'node' / 'head.sh').read_text().rstrip().endswith('exec "$PY" -u "$P/node/agent.py" "$POOL" "$MIN"')
standin = root / 'standin.py'
standin.write_text('''import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import c2vtree
import hold
run = Path(sys.argv[2])
(run / 'standin.json').write_text(json.dumps(dict(env=os.environ.get('PILOT_STARTS'), slots=str(hold.starts_dir(run.parent)), args=sys.argv[3:])))
''')
os.environ['PILOT_STARTS'] = str(shared)
H = head(pa)
assert not H['NO_HOST'] and not H['FARM_ONLY']
real, calls = subprocess.Popen, []


def spy(cmd, **kw):                                 # the node's own call, with a stand-in for the scheduler's program
    calls.append((cmd, kw))
    return real([sys.executable, '-B', str(standin), str(tree)] + [str(c) for c in cmd[3:]], **kw)


subprocess.Popen = spy
try:
    H['host']()
finally:
    subprocess.Popen = real
assert len(calls) == 1 and calls[0][0][2] == str(tree / 'sched.py') and 'env' not in calls[0][1], calls
assert H['scheds'][str(ra)].wait(timeout=60) == 0
seen = json.loads((ra / 'standin.json').read_text())
assert seen == dict(env=str(shared), slots=str(shared), args=['--term', '1']), seen
del os.environ['PILOT_STARTS']

# ---------------------------------------------------------------- 5. the launcher: a real start, a dry run, a test
# (an install that stands in for the supply and writes down what it was started with: nothing is ordered anywhere)
clock = root / 'clock' / '.last_slurm_request'
out = subprocess.run([sys.executable, '-B', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import c2vtree, supply; print(supply.STAMP.parent / ".starts")', str(tree)],
                     capture_output=True, text=True, env=dict(os.environ, SUPPLY_DRY='1', SUPPLY_STAMP=str(clock)))
assert out.stdout.strip() == str(clock.parent / '.starts'), 'the launcher asks the supply where its request clock is: ' + out.stdout + out.stderr
inst = root / 'inst'
inst.mkdir()
(inst / 'node').mkdir()
(inst / 'pool').mkdir()
(inst / 'c2vtree.py').write_text((tree / 'c2vtree.py').read_text())       # laid out like the install: the launcher finds the supply through it
(inst / 'node' / 'agent.py').write_text('')
(inst / 'pool' / 'supply.py').write_text('''import json, os, sys
from pathlib import Path
STAMP = Path(os.environ.get('SUPPLY_STAMP') or '/nowhere/.last_slurm_request')
if __name__ == '__main__':
    Path(sys.argv[1], 'seen.tmp').write_text(json.dumps({k: v for k, v in os.environ.items() if k.startswith('PILOT_')}))
    os.replace(Path(sys.argv[1], 'seen.tmp'), Path(sys.argv[1], 'seen.json'))
''')
(root / 'bin').mkdir()
os.symlink(sys.executable, root / 'bin' / 'python3')
base = {k: v for k, v in os.environ.items() if not k.startswith('PILOT_') and k != 'SUPPLY_DRY'}
base.update(PATH='%s:%s' % (root / 'bin', base.get('PATH', '/usr/bin:/bin')), SUPPLY_STAMP=str(clock), PYTHONDONTWRITEBYTECODE='1')
count = [0]


def launch(more, started=True):
    count[0] += 1
    pool = root / ('lp%d' % count[0])
    pool.mkdir()
    os.symlink(inst, pool / 'install')
    p = subprocess.run(['bash', str(tree / 'tools' / 'launch.sh'), str(pool), 'supply'], capture_output=True, text=True, env=dict(base, **more), timeout=120)
    said = p.stdout + p.stderr
    if not started:
        time.sleep(1)
        assert p.returncode != 0 and not (pool / 'seen.json').exists(), said
        return said, None
    assert p.returncode == 0 and 'supply started' in said, said
    t0 = time.time()
    while not (pool / 'seen.json').exists() and time.time() - t0 < 30:
        time.sleep(0.1)
    return said, json.loads((pool / 'seen.json').read_text())


want = str(clock.parent / '.starts')
said, seen = launch({})                             # a real start
assert seen == dict(PILOT_STARTS=want), seen
assert 'session starts are paced together with every pool that shares ' + want in said and 'PILOT_STARTS=' + want in said.split('go to every node')[1], said
said, seen = launch(dict(SUPPLY_DRY='1'))           # a dry run
assert seen == {} and 'PILOT_STARTS' not in said and 'paced together' not in said, (seen, said)
said, seen = launch(dict(SUPPLY_DRY='1', PILOT_FAKE='1', PILOT_TEST_GPUS='2', PILOT_MAXPG='6'))     # a test with stand-in sessions
assert seen == dict(PILOT_FAKE='1', PILOT_TEST_GPUS='2', PILOT_MAXPG='6'), seen
said, seen = launch(dict(PILOT_FAKE='1'), started=False)            # stand-in sessions without a dry run: refused as before
assert 'unset them before a real start' in said and 'paced together' not in said, said
said, seen = launch(dict(PILOT_TEST_RETRY='1'))     # any variable of a test keeps the pool to itself
assert seen == dict(PILOT_TEST_RETRY='1'), seen
said, seen = launch(dict(PILOT_STARTS=str(root / 'mine')))          # a folder that was chosen by hand stays
assert seen == dict(PILOT_STARTS=str(root / 'mine')) and 'paced together' not in said, (seen, said)
assert not clock.parent.exists() or not (clock.parent / '.starts').exists(), 'the launcher names the folder; the first start makes it'
print('idle_starts ok')
