# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proof on a scene of the data lane itself: the stand-in scene of the data package (its lead, its simulation
session and the scheduler's own runs of the program, tests/more/_data_scene.py) with `proof` on, to the end; then
the proof task's own command on that run, and the operator's proofrun.py on it. What is read here was written by
the data package's code, not by a test of this package: channels.npz, events.jsonl, META.json, the program, the
pin in RUN/data/choice.json, the locks' rules.

    python proof_data.py TREE        exit 0 = pass; a tree without the data lane (simlane.py): skipped, exit 0

1. `data` on, `proof` off: no proof task, and every prompt that lists the cards lists proof.md (the card is for
   every scene led by data; the key decides the job only).
2. `data` and `proof` on: the scene ends as it does without `proof`; one CPU task `proof_scene`, read-only; the scene
   does not wait for it: it reads the report when the task has ended by then (the stand-in's, state `done`), else
   notes `late`.
3. The task's own command, carried out: the bytes it read are the pinned ones (the pin as simlane.pinned gives it),
   the program run twice gives the film's data, the telemetry film of every led shot is there; what cannot be
   checked on stand-in shot files says so and takes nothing else with it. `--collect` brings the report in.
4. The operator's tool on the same run gives the same findings."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
if not c2vtree.has('simlane.py') or not (tree / 'tests' / 'more' / '_data_scene.py').is_file():
    print('proof_data: skipped, this tree has no data lane (simlane.py and its stand-in scene)')
    sys.exit(0)

from _revise import here, root, rj  # noqa: E402

import proofrun  # noqa: E402
import simlane  # noqa: E402

base = root('proof_data')
CARD = '  - `proof.md`'


def scene(run, report=False, **config):
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_data_scene.py'), CONFIG=json.dumps(dict(data=True, **config)), DATA_CASE='')
    env.pop('KILL', None)
    if report:                                             # the lane's own stand-ins, and for the proof task the stand-in report of this package
        env.update(PLUG=str(here / '_proof_plug.py'), PROOF_LANE=str(here / '_data_scene.py'))
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=900)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), p.stdout[-4000:]
    return {q.stem: rj(q) for q in (run / 'tasks').glob('*.json')}


def prompts(run):
    return {d.name: (d / 'PROMPT.md').read_text() for d in (run / 's').iterdir() if (d / 'PROMPT.md').exists()}


def summary(folder):
    """{title of a test: its result} of a report."""
    out = {}
    for line in (folder / 'PROOF.md').read_text().splitlines():
        cells = [c.strip() for c in line.split('|')]
        if len(cells) >= 5 and cells[2] in ('as expected', 'not as expected', 'did not run', 'NO VERDICT', 'a report'):
            out[cells[1]] = (cells[2], cells[3])
    return out


# ---------------------------------------------------------------- 1. data without the key: the card, no task
t0 = time.time()
off = base / 'off'
ta = scene(off)
pa = prompts(off)
listed = [n for n, p in pa.items() if '`data.md`' in p]
assert 'proof_scene' not in ta and not (off / 'proof').exists(), 'a proof task without the key'
assert listed and 'lead' in listed and any(n.startswith('sim') for n in listed), listed
assert all(pa[n].count(CARD) == 1 for n in listed), [n for n in listed if pa[n].count(CARD) != 1]
print('data without the key: %d tasks, no proof task; %d prompts list the cards and each lists proof.md (%.0f s)' % (len(ta), len(listed), time.time() - t0), flush=True)

# ---------------------------------------------------------------- 2. with the key: one task more, nothing waits
t0 = time.time()
run = base / 'on'
tb = scene(run, report=True, proof=True, proof_min=4)
assert sorted(tb) == sorted(list(ta) + ['proof_scene']), sorted(set(tb) ^ set(ta))
t = tb['proof_scene']
assert t['kind'] == 'cmd' and t['ngpu'] == 0 and t['minutes'] == 4 and 'kit/proofs.py all SPEC.json out' in t['cmd'], t
pb = prompts(run)
assert all(pb[n] == pa[n].replace(str(off), str(run)) for n in listed if n in pb) or all(pb[n].count(CARD) == 1 for n in listed), 'the prompts with the key'
state = rj(run / 'proof' / 'state.json')      # the stand-in report (2 tests) where the task ended before the scene did; part 3 carries the command out
spec = rj(run / 's' / 'proof_scene' / 'inputs' / 'SPEC.json') or rj(run / 'proof' / 'SPEC.json')
pin = simlane.pinned(run)
assert state and (state['state'] == 'late' or state['state'] == 'done' and state['tests'] == 2) and spec and spec['pinned']['map'] == pin and spec['pinned']['record'] == 'data/choice.json', (state, spec and spec.get('pinned'))
led = [s['id'] for s in spec['shots'] if s.get('led')]
assert led and spec.get('data') and spec.get('program', '').endswith('simulate.py'), spec
print('with the key: the same %d tasks and proof_scene; state %s; %d led shots, the pin is simlane\'s (%.0f s)' % (len(ta), state['state'], len(led), time.time() - t0),
      flush=True)

# ---------------------------------------------------------------- 3. the task's own command, for real
t0 = time.time()
d = run / 's' / 'proof_scene'
home = base / 'home'
home.mkdir(exist_ok=True)
for k, to in (('kit', tree / 'kit'), ('blender', Path.home() / 'blender'), ('work', d / 'work')):
    if not (home / k).is_symlink():
        (home / k).symlink_to(to)
work = d / 'work'
if (d / 'inputs').exists() and (work.is_symlink() or not (work / 'SPEC.json').exists()):     # the task's files, in a folder that may be written
    shutil.rmtree(d / 'gen', ignore_errors=True)
    shutil.copytree(d / 'inputs', d / 'gen')
    if work.is_symlink():
        work.unlink()
    elif work.exists():
        shutil.rmtree(work)
    work.symlink_to('gen')
for ro in t['ro']:
    path, rel = ro.split(':')
    if not (d / 'work' / rel).exists():
        (d / 'work' / rel).symlink_to(path)
shutil.rmtree(d / 'work' / 'out', ignore_errors=True)
(d / 'work' / 'out').mkdir()
p = subprocess.run(['bash', '-c', t['cmd']], env=dict(os.environ, HOME=str(home), PATH=str(Path.home() / 'bin') + ':' + os.environ['PATH']), cwd=str(d / 'work'),
                   capture_output=True, text=True, timeout=900)
log = (d / 'work' / 'out' / 'proof.log').read_text()[-3000:] if (d / 'work' / 'out' / 'proof.log').exists() else ''
assert p.returncode == 0 and (d / 'work' / 'out' / 'done.json').is_file(), (p.stdout + p.stderr)[-1500:] + log
# The answer made here by hand is not the worker's (another attempt): the scene's collection does not take it, and says why.
p = subprocess.run([sys.executable, str(c2vtree.find('proofrun.py', tree)), str(run), '--collect'], capture_output=True, text=True, timeout=120)
got = rj(run / 'proof' / 'state.json')
assert p.returncode != 0 and got['state'] in ('invalid', 'late') and (got['state'] == 'late' or 'no admitted proof generation' in got['error']), (p.stdout + p.stderr, got)
made = d / 'work' / 'out'                                  # so the report is read where the task wrote it
assert rj(made / 'done.json')['bytes'] == pin, rj(made / 'done.json')
s = summary(made)
for k, v in s.items():                                     # every row first, so that one run shows them all
    print('   %-58s %-16s %s' % (k[:58], v[0], v[1][:150]), flush=True)
# the lane pins more than the four standard files (its notes, what other packages keep beside the data): all of them were read
assert s['The bytes this proof read'][0] == 'as expected' and ('all %d files are the pinned bytes' % len(pin)) in s['The bytes this proof read'][1], (
    s['The bytes this proof read'], sorted(pin))
assert s['The program run twice, as the scene runs it'][0] == 'as expected', s['The program run twice, as the scene runs it']
assert s['The data the film was made from against the program'][0] == 'as expected', s['The data the film was made from against the program']
for sid in led:
    assert (made / ('telemetry_%s' % sid) / 'telemetry.mp4').is_file() and s['The telemetry film: %s' % sid][0] == 'a report', (sid, s.get('The telemetry film: %s' % sid))
against = [k for k, v in s.items() if v[0] == 'not as expected']
print('the task: %d tests in %.0f s; not as expected: %s' % (len(s), time.time() - t0, '; '.join(against) or 'none'), flush=True)
assert not against, against
# what the lane's stand-in scene cannot offer (a program without make() has no tests of its own) is said as "did not run"
# and counted against the run: the summary line names it
missing = [k for k, v in s.items() if v[0] in ('did not run', 'NO VERDICT')]
print('   did not run, or no verdict: %s' % ('; '.join(missing) or 'none'), flush=True)

# ---------------------------------------------------------------- 4. the operator's tool on the same run
t0 = time.time()
p = subprocess.run([sys.executable, str(c2vtree.find('proofrun.py', tree)), str(run), '--no-box', '--minutes', '12', '--out', str(base / 'operator')], capture_output=True,
                   text=True, timeout=900)
failed = [k for k, v in s.items() if v[0] == 'did not run']
assert p.returncode == 0 and ('not as expected: %s;' % ('; '.join(failed) or 'none')) in p.stdout, (p.stdout + p.stderr)[-2000:]
so = summary(base / 'operator')
for k, v in so.items():
    if s.get(k, ('',))[0] != v[0]:
        print('   the operator differs: %-50s %-16s %s' % (k[:50], v[0], v[1][:150]), flush=True)
assert {k: v[0] for k, v in so.items()} == {k: v[0] for k, v in s.items()}, sorted(set(so.items()) ^ set(s.items()))[:6]
print('the operator: the same %d findings in %.0f s' % (len(so), time.time() - t0))
print('proof_data ok')
