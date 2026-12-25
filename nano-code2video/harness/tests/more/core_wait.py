# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stop and wait, on a CPU with stand-in sessions (see _scene.py).

1. A shot with one successful author out of three: the scene stops and waits (exit 2, RUN/blocked.json, one line in
   the pool's alarm.log, one `block` line in the run's record, no failed.flag). A plain start changes nothing.
   `gate.py RUN --resume` takes the marker away (a `resume` line); the cause is still there, so the next start
   waits again. With `min_shot_authors: 1` in the config, `sched.py RUN --resume` goes on to the end.
2. The same refusal, and redo.py takes the scene back to the shot stage: the marker goes with the other end flags
   (a `resume` line that names the redo), exactly the tasks handed out after the look stage go with it (a quick
   stage keeps its last ones), the running records in RUN/reports stay, and a plain start goes on."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import gate

pool = Path(tempfile.mkdtemp(prefix='core_wait-'))
(pool / 'runs.txt').write_text('wait\nredo\n')


def scene(run, case, *args):
    env = dict(os.environ, CASE=case)
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run), *args], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


def alarms():
    return [x for x in (pool / 'alarm.log').read_text().split('\n') if x] if (pool / 'alarm.log').exists() else []


def events(run, ev):
    """The lines of one kind in the run's record (records.py; a run without a film keeps its own events.jsonl)."""
    p = run / 'events.jsonl'
    return [e for e in map(json.loads, p.read_text().splitlines()) if e.get('ev') == ev] if p.exists() else []


def loosen(run):
    cfg = read(run / 'config.json')
    cfg['min_shot_authors'] = 1
    (run / 'config.json').write_text(json.dumps(cfg))


# ---- 1. wait, then --resume
run = pool / 'wait'
rc, out = scene(run, 'oneauthor')
m = gate.waiting(run)
assert rc == gate.EXIT == 2 and m, out[-3000:]
assert m['state'] == 'WAITING' and m['stage'] == '4-shots' and m['kind'] == 'Refused' and m['run'] == 'wait', m
assert 'shot S1 needs 2 successful authors' in m['reason'] and "['S1a']" in m['reason'], m
assert m['since'] == m['at'] and len(m['resume']) >= 2 and 'min_shot_authors' in m['resume'][0] and '--resume' in m['resume'][0], m
assert 'redo.py' in m['resume'][-1] and '--from 4-shots' in m['resume'][-1], m
assert not (run / 'failed.flag').exists() and not (run / 'stop.flag').exists() and not (run / 'stage/4-shots.json').exists()
assert len(alarms()) == 1 and ' wait BLOCKED 4-shots: shot S1 needs 2 successful authors' in alarms()[0] and '| resume: ' in alarms()[0], alarms()
b = events(run, 'block')
assert len(b) == 1 and b[0]['stage'] == '4-shots' and b[0]['kind'] == 'Refused' and 'needs 2 successful authors' in b[0]['reason'] and not events(run, 'resume'), b
tasks = sorted(p.name for p in (run / 'tasks').iterdir())
rc, out = scene(run, 'oneauthor')                  # a plain start while the marker is there: nothing happens
assert rc == 2 and 'scene waits' in out and len(alarms()) == 1 and sorted(p.name for p in (run / 'tasks').iterdir()) == tasks, out[-2000:]
g = [sys.executable, '-B', str(tree / 'gate.py'), str(run)]
shown = subprocess.run(g, stdout=subprocess.PIPE, text=True)
assert shown.returncode == 0 and json.loads(shown.stdout) == m, shown.stdout
moved = subprocess.run(g + ['--resume'], stdout=subprocess.PIPE, text=True)      # the marker goes; the pool would start the scheduler
assert moved.returncode == 0 and not (run / 'blocked.json').exists() and read(run / 'previous-block.json') == m, moved.stdout
r = events(run, 'resume')
assert len(r) == 1 and r[0]['stage'] == '4-shots' and r[0]['waited_s'] >= 0 and len(events(run, 'block')) == 1, r
rc, out = scene(run, 'oneauthor')                  # the cause is still there: the same refusal, and `since` keeps the first time
again = gate.waiting(run)
assert rc == 2 and again['reason'] == m['reason'] and again['since'] == m['at'] < again['at'] and len(alarms()) == 2, (again, out[-2000:])
loosen(run)
rc, out = scene(run, 'oneauthor', '--resume')
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / 'failed.flag').exists(), out[-3000:]
assert read(run / 'previous-block.json')['reason'] == m['reason'] and len(alarms()) == 2
assert len(events(run, 'block')) == 2 and len(events(run, 'resume')) == 2, 'one line in the record for each stop and each going on'
sh = read(run / 'stage/4-shots.json')
assert sh['shots']['S1']['winner'] == 'S1a' and sh['shots']['S2']['winner'], sh['shots']
assert sorted(p.name for p in (run / 'tasks').iterdir())[:len(tasks)] != [] and set(tasks) <= {p.name for p in (run / 'tasks').iterdir()}
print('waited at 4-shots with exit 2, one alarm line per refusal; --resume went on to the end', flush=True)

# ---- 2. wait, then redo.py and a plain start
run = pool / 'redo'
rc, out = scene(run, 'oneauthor')
assert rc == 2 and gate.waiting(run), out[-3000:]
loosen(run)
end3 = read(run / 'stage/3-look.json')['_end']
born = {q.stem: read(q)['born'] for q in (run / 'tasks').glob('*.json')}
done = {q.stem for q in (run / 'q/done').glob('*.json')}
reports = {q.name for q in (run / 'reports').iterdir()}
p = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run), '--from', '4-shots'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert p.returncode == 0 and not (run / 'blocked.json').exists() and len(list(run.glob('redo-*/blocked.json'))) == 1, p.stdout
r = events(run, 'resume')
assert len(events(run, 'block')) == 1 and len(r) == 1 and r[0].get('by') == 'redo' and r[0]['stage'] == '4-shots', r
stay = {n for n, t in born.items() if t <= end3}   # what the stages before handed out stays, however quick they were
left = {q.stem for q in (run / 'tasks').glob('*.json')}
gone = {q.stem for q in run.glob('redo-*/tasks/*.json')}
assert stay and left == stay and gone and gone == set(born) - stay, (sorted(left), sorted(stay), sorted(gone), p.stdout)
assert {q.stem for q in (run / 'q/done').glob('*.json')} == done & stay, p.stdout
early = {n for n in reports if '_r2' not in n and not n.endswith('NOTES.md')}     # the builders' reports; round-2 and layer notes are the shot stage's
records_ = {'identical.json', 'controls.jsonl'}    # running records of the run (lib.judged): they are no stage's product and stay
assert early - records_ and {q.name for q in (run / 'reports').iterdir()} == early, (sorted(reports), p.stdout)
assert not {q.name for q in run.glob('redo-*/reports/*')} & records_ and len(list(run.glob('redo-*/reports/*'))) == len(reports - early), p.stdout
rc, out = scene(run, 'oneauthor')
assert rc == 0 and (run / 'stop.flag').exists() and read(run / 'stage/4-shots.json')['shots']['S1']['winner'] == 'S1a', out[-3000:]
print('redo.py took the waiting scene back to 4-shots and a plain start went on to the end', flush=True)
