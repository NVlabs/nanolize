# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a film keeps of its own making: one event file that a redo does not move, why a stage ended, what was done
by hand, the chunks of the farm, the GPU use of each process."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['PILOT_NODE_NAME'] = 'nodeA-101'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import time
import fq
import records

DATA = tree / 'tests' / 'data' / 'pool'
lib.pace = lambda: None


def session(name, **kw):
    d = lib.new_session(name, 'Build ' + name, 'author', pool=None, warm=False, agents=False)
    lib.submit(name, d, kind='codex', **kw)
    return d


# ---------------------------------------------------------------- 1. whose file
assert records.film_of(run) == run and records.event(run, 'hand', what='before the film knew this run')
assert [e['what'] for e in records.read(run)] == ['before the film knew this run'] and (run / 'events.jsonl').exists()
film = root / 'filmA'
film.mkdir()
write(film / 'config.json', dict(scene_runs=['other', 'run']))
records._film.clear()                               # (a run without a film looks for one again every ten minutes)
assert records.film_of(run) == film and records.path(run) == film / 'events.jsonl' and records.read(run) == []
assert not records.event(Path('/nowhere/run'), 'out', task='x'), 'a record that cannot be written stops nothing'

# ---------------------------------------------------------------- 2. tasks and stages
t = time.time()
d = session('a1', ngpu=1, minutes=12)
lib.submit('a1', d, kind='codex', ngpu=1, minutes=12)       # a scheduler that starts again hands nothing out twice
ev = records.read(run)
assert len(ev) == 1 and (ev[0]['ev'], ev[0]['task'], ev[0]['run'], ev[0]['pass'], ev[0]['kind'], ev[0]['minutes']) == ('out', 'a1', 'run', 1, 'codex', 12), ev
assert ev[0]['asked'] >= t - 0.02 and 0 <= ev[0]['paced'] < 5 and ev[0]['t'] >= ev[0]['asked']


def all_in():
    record(d, kind='codex')
    return dict(n=len(lib.wait(['a1'])))


assert lib.stage('5-fix', all_in)['n'] == 1
d2 = session('a2', ngpu=0, minutes=1)


def by_clock():
    time.sleep(1.2)                                 # (redo.py tells the tasks of later stages by their time)
    record(d2, rc=124, kind='codex')
    lib.wait(['a2'])


lib.stage('5b-look', by_clock)


def broken():
    raise RuntimeError('no ballot')


try:
    lib.stage('6-farm', broken)
    raise AssertionError('the stage went on')
except RuntimeError:
    pass
st = [e for e in records.read(run) if e['ev'] == 'stage']
assert [(e['stage'], e['what']) for e in st] == [('5-fix', 'start'), ('5-fix', 'end'), ('5b-look', 'start'), ('5b-look', 'end'),
                                                 ('6-farm', 'start'), ('6-farm', 'stopped')], st
assert (st[1]['why'], st[1]['tasks'], st[1]['by_clock']) == ('all in', 1, 0) and (st[3]['why'], st[3]['tasks'], st[3]['by_clock']) == ('clock', 1, 1)
assert 'no ballot' in st[5]['why'] and st[1]['minutes'] >= 0
session('a3', ngpu=0, minutes=1)
lib.C.SUB['a3']['hard'] = time.time() - 200         # nobody ran it and its time is long over
assert lib.wait(['a3'])['a3']['lost'] and records.read(run)[-1]['ev'] == 'lost' and records.read(run)[-1]['task'] == 'a3'

# ---------------------------------------------------------------- 3. the chunks of the farm
farm = run / 'farm'
for s in ('todo', 'claimed', 'done', 'dups', 'workers', 'out'):
    (farm / s).mkdir(parents=True)
names = [fq.chunk_name(1, i, 30) for i in (1, 2, 3)]
for i, n in enumerate(names):
    write(farm / 'todo' / n, dict(frames=list(range(1 + 3 * i, 4 + 3 * i))))
since = time.time() - 120
os.utime(farm / 'todo' / names[0], (since, since))
q = fq.Queue(farm, 'w1')
(farm / 'workers/w1.hb').write_text('')
c = q.claim()
q.finish(c)
c = q.claim()
q.release(c)
c = q.claim()
assert fq.Queue(farm, 'w1').requeue_own() == [names[1]]
os.rename(farm / 'todo' / names[2], farm / 'claimed' / (names[2] + '@w9'))
os.utime(farm / 'claimed' / (names[2] + '@w9'), (since, since))
assert fq.Queue(farm, 'w2').requeue_dead() == [names[2] + '@w9']
ch = [e for e in records.read(run) if e['ev'] == 'chunk']
assert [(e['what'], e['chunk'], e['by']) for e in ch] == [('taken', names[0][:-5], 'w1'), ('done', names[0][:-5], 'w1'), ('taken', names[1][:-5], 'w1'),
                                                          ('back', names[1][:-5], 'w1'), ('taken', names[1][:-5], 'w1'), ('back', names[1][:-5], 'w1'),
                                                          ('back', names[2][:-5], 'w2')], ch
assert abs(ch[0]['queued'] - since) < 1 and (ch[0]['frames'], ch[0]['expect']) == (3, 30.0) and 0 <= ch[1]['seconds'] < 30 and ch[1]['copy'] is False
assert ch[2]['queued'] > since + 60, 'the chunk that was written later has waited less'
assert [e['why'] for e in ch if e['what'] == 'back'] == ['given back by its worker', 'its worker started again', 'its worker w9 is gone']
assert all(e['run'] == 'run' for e in ch)

# the farm workers a node has alive, once a minute
old = sys.argv
sys.argv = ['agent.py', str(root), '10']
ag = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ag)
sys.argv = old
ag['workers'][0] = dict(farm=farm, wid='w1')
ag['workers'][1] = dict(farm=farm, wid='w2')
ag['minute']()
ag['workers'].clear()
last = records.read(run)[-1]
assert (last['ev'], last['node'], last['n'], last['run']) == ('workers', 'nodeA-101', 2, 'run'), last

# ---------------------------------------------------------------- 4. a redo moves the stage away, not its record
before = records.read(run)
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '6-farm'], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
moved = [x for x in run.iterdir() if x.name.startswith('redo-')]
assert len(moved) == 1 and (moved[0] / 'farm').is_dir() and not (run / 'farm').exists() and (moved[0] / 'tasks/a3.json').exists()
assert (run / 'stage/5b-look.json').exists() and not (run / 'stage/.6-farm.start').exists() and (run / 'tasks/a1.json').exists()
after = records.read(run)
assert after[:len(before)] == before and len(after) == len(before) + 1, 'every line of the first pass is still there'
assert (after[-1]['ev'], after[-1]['pass']) == ('hand', 2) and after[-1]['what'].startswith('redo from 6-farm: 1 tasks of later stages'), after[-1]
assert all('BY HAND' in (x / 'sched.log').read_text() and 'redo from 6-farm' in (x / 'sched.log').read_text() for x in (run, film))
records._pass.clear()
session('b1', ngpu=0, minutes=1)
assert records.read(run)[-1]['pass'] == 2 and records.read(run)[-1]['task'] == 'b1', 'what happens now belongs to the second pass'

# by hand, from the command line
p = subprocess.run([sys.executable, str(tree / 'records.py'), str(run), 'note', 'stopped', 'the supply   for maintenance'], capture_output=True, text=True)
assert p.stdout.strip() == 'noted', p.stdout + p.stderr
last = records.read(run)[-1]
assert (last['ev'], last['what']) == ('hand', 'stopped the supply for maintenance') and last['who']
p = subprocess.run([sys.executable, str(tree / 'records.py'), str(run), 'summary'], capture_output=True, text=True)
s = json.loads(p.stdout)
assert s['counts']['out'] == 4 and s['counts']['hand'] == 2 and s['by_pass'] == {'1': s['lines'] - 3, '2': 3} and s['pace_wait_s']['n'] == 4, s
assert [x['why'] for x in s['stages']] == ['all in', 'clock', "RuntimeError('no ballot')"] and len(s['hands']) == 2
p = subprocess.run([sys.executable, str(tree / 'records.py'), str(run), 'tail', '3'], capture_output=True, text=True)
assert len(p.stdout.strip().split('\n')) == 3 and 'maintenance' in p.stdout

# ---------------------------------------------------------------- 5. the file cannot grow without end
n = len(records.read(run))
assert records.event(run, 'hand', what='x' * 1000) and len(records.read(run)[-1]['what']) == 300
records.MAX_BYTES = 500
records._size.clear()
assert not records.event(run, 'out', task='one too many') and not records.event(run, 'chunk', what='taken')
assert records.event(run, 'stage', stage='7-film', what='start') and records.event(run, 'hand', what='still told') and records.event(run, 'hold', what='open')
assert len(records.read(run)) == n + 4
records.MAX_BYTES = 200e6
records._size.clear()

# ---------------------------------------------------------------- 6. GPU use per process
rows = records.parse_pmon((DATA / 'pmon.txt').read_text())
assert rows == [(0, 3012345, 87, 41, 21840, 'blender'), (1, 3012399, 3, 1, 1210, 'blender'), (3, 3099001, 55, 20, 9000, 'python3.11')], rows
assert records.parse_pmon('') == [] and records.parse_pmon('no devices were found\n') == []
up = {3012345: 500, 500: 100, 3012399: 600, 600: 1, 3099001: 700, 700: 200}
roots = {100: 'run/a1', 200: 'run/farm:w1'}
assert [records.owner(r[1], roots, lambda pid: up.get(pid, 0)) for r in rows] == ['run/a1', '?', 'run/farm:w1']
assert records.owner(os.getpid(), {os.getppid(): 'mine'}) == 'mine', 'the parents of a process are read from /proc'
out = root / 'usage' / 'procs' / 'nodeA-101.csv'
out.parent.mkdir(parents=True)
smp = records.ProcSampler(out)
smp.CMD = [sys.executable, '-c', 'import sys; sys.stdout.write(open(sys.argv[1]).read())', str(DATA / 'pmon.txt')]


def tick(roots):
    for _ in range(100):
        if smp.proc is None or smp.proc.poll() is not None:
            break
        time.sleep(0.1)
    return smp.tick(roots)


assert tick({3012345: 'run/a1'}) == [] and not out.exists(), 'a tick never waits: it starts the sample the next tick reads'
got = tick({})
assert len(got) == 3 and [x.split(',')[1:] for x in got] == [['0', 'run/a1', '3012345', '87', '41', '21840', 'blender'],
                                                           ['1', '?', '3012399', '3', '1', '1210', 'blender'],
                                                           ['3', '?', '3099001', '55', '20', '9000', 'python3.11']], got
assert out.read_text().count('\n') == 3
records.PROCS_MAX = 10
assert len(tick({})) == 3 and out.read_text().count('\n') == 3 and smp.off and smp.proc is None, 'the file has a size it does not pass'
smp.stop()
none = records.ProcSampler(root / 'usage' / 'procs' / 'x.csv')
none.CMD = [str(root / 'no-such-program')]
assert none.tick({}) == [] and none.off, 'a node without the tool takes no samples'
print('pool_records ok')
