# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A whole stand-in scene (_scene.py: the real scheduler from its first stage to its film, with stand-in sessions and
render tasks) with `qc_act: "act"`, and the same scene stopped twice in the middle of the reading and started again.

What the stand-ins play is in _qcact_plug.py: a contract with planned moments, a reel in every lock, the kit's
reports, the one more render, and the judge seat as kit/fake.py plays it. This file reads only what a run leaves
on disk, so that it says the same of any tree: on a tree without the package the scene ends and nobody has read
its quality check (rows 51 and 44 of the list of harness problems), and the first check below fails.

1. To the end. The preview of S1 is checked before the fix stage, and the flash that nothing plans is in the review
   the fix session of S1 gets; the planned one is not. After the farm, stage 6b-qc reads the check before the
   scene's film is made: the planned flash is explained by its event, the step by the seat (one question for the
   shot and kind), frame 1012 is rendered again, comes back as another picture and is exchanged, frame 2006 comes
   back the same and stays, with the seat's answer, in the scene's record and in the ledger. The film stage's
   note carries all of it.
2. Stopped just after the render task was published (KILL=qc_again), started, stopped again just before the record
   of stage 6b-qc is written (the frames are exchanged by then), started: the scene ends, its record of the
   reading and its ledger are the ones of the scene that was never stopped, and no task was handed out twice.
3. Both checks are late (a node took them and does not come back): the fix stage and the scene go on after the
   bounds, the scene ends, and its records say what was left and why. Then the check of the farm's frames comes
   after all and the scheduler is started once more: the report is read, sorted and listed beside the film
   stage's note and in the ledger; nothing is rendered again, nobody is asked, the stage's record stays.
4. Both checks end without a report: the same, with the other reason.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
import lib  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='qcact_run-'))
CONFIG = dict(qc_act='act', qc_wait_min=2, qc_again_min=1)
if c2vtree.has('take.py', tree):                       # a tree with the long take: the shots of twelve frames are long takes, and their locks have a reel
    CONFIG['take_from'] = 12


def scene(tag, kill=None, config=None, **more):
    r = root / tag
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_qcact_plug.py'), CONFIG=json.dumps(dict(CONFIG, **(config or {}))))
    for k in ('KILL', 'QCACT_LATE', 'QCACT_HELD', 'SIZE'):
        env.pop(k, None)
    if kill:
        env['KILL'] = kill
    env.update(more)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(r)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    return r, p.returncode, p.stdout


def clean(obj, r):
    """A record without what differs from run to run: times, attempt names, and the folder of the run."""
    if isinstance(obj, dict):
        return {k: clean(v, r) for k, v in obj.items() if k not in ('_start', '_end', 'start', 'end', 'generation', 'seconds', 'waited_s', 'at')}
    if isinstance(obj, list):
        return [clean(v, r) for v in obj]
    if isinstance(obj, float) and obj > 1e9:
        return 'a time'
    return re.sub(r'attempt-[A-Za-z0-9_]{8}', 'attempt-X', obj.replace(str(r), 'RUN')) if isinstance(obj, str) else obj


def book_of(r):
    return {i['id']: i for i in (lib.read_json(r / 'findings.json') or {}).get('items') or []}


# ---------------------------------------------------------------- 1. to the end
r, rc, out = scene('whole')
stages = sorted(p.stem for p in (r / 'stage').glob('*.json'))
tasks = sorted(p.stem for p in (r / 'tasks').glob('*.json'))
assert rc == 0 and '7-film' in stages, (rc, stages, out[-3000:])
assert '6b-qc' in stages, 'the scene ended and nobody had read its quality check: no stage 6b-qc (%s)' % stages
con = lib.read_json(r / 'hand' / 'contracts.json')
assert con['shots'][0]['events'] == [dict(frame=6, what='the lamp flashes once as it is lit')], con['shots'][0]

# the preview, before the fix stage
early = lib.read_json(r / 'qcact' / 'early.json')
s1 = early['shots']['S1']
assert early['mode'] == 'act' and early['left'] == [] and s1['every'] == 1 and s1['frames'] == 12 and s1['version'].startswith('lock_S1'), early
assert s1['explained'] == dict(count=1, by_rule=dict(flash=1), by_kind=dict(flash=1)) and [(u['frames'], u['kind']) for u in s1['unexplained']] == [([9, 9], 'flash')], s1
assert early['shots']['S2']['unexplained'] == [] and 'qc_early' in tasks, early
t = lib.read_json(r / 'tasks' / 'qc_early.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 0 and 'qc.py shot "reel_$s/f[0-9]*.jpg"' in t['cmd'] and '--set pop_z=' in t['cmd'] and len(t['ro']) == 2, t
review = (r / 'reviews' / 'S1.md').read_text()
assert '## The quality check of the preview' in review and 'shot S1, frame 9: flash' in review and 'frame 6: flash' not in review, review[-1500:]
assert '## The quality check of the preview' not in (r / 'reviews' / 'S2.md').read_text()
given = [p for p in (r / 's' / 'S1fix').rglob('REVIEW.md')]
assert 'S1fix' in tasks and given and all('shot S1, frame 9: flash' in p.read_text() for p in given), 'the fix session of S1 has the note in its review'

# the farm's frames, before the scene's film
q = lib.read_json(r / 'stage' / '6b-qc.json')
film = lib.read_json(r / 'stage' / '7-film.json')
assert q['_end'] <= film['_start'], 'the check is read before the film of the scene is made'
assert q['mode'] == 'act' and q['state'] == 'done' and q['passes'] == 2 and q['report_task'] == 'qc_scene2' and q['left'] == [], q
assert q['explained'] == dict(count=2, by_rule=dict(flash=1, seat=1), by_kind=dict(flash=1, step=1)), q['explained']
a = q['again']
assert a['asked'] == [1012, 2006] and a['exchanged'] == [1012] and a['repaired'] == [1012] and [(x['frame'], x['state']) for x in a['frames']] == [
    (1012, 'exchanged'), (2006, 'the same picture came back')], a
assert q['judge'] == dict(asked=2, planned=1, fault=1, cannot_tell=0, no_answer=0, not_asked=[]) and q['spent']['judge_seats'] == 2 and q['spent']['frames_again'] == 2, q
u, = q['unexplained']
assert (u['shot'], u['frames'], u['kind'], u['class']) == ('S2', [6, 6], 'flash', 'content') and u['seat']['verdict'] == 'fault' and u['seat']['name'] == 'qcj_f_S2_flash', u
assert 'the same picture came back' in u['again'] and Path(u['crop']).stat().st_size > 200 and u['near']['what'] == 'the shutter bangs in the storm', u
for name in ('qc_scene', 'qc_again', 'qc_scene2', 'qcj_f_S2_step', 'qcj_f_S2_flash'):
    assert name in tasks, (name, tasks)
t = lib.read_json(r / 'tasks' / 'qc_again.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 1 and 'kit/qc/again.py' in t['cmd'], t
prompt = (r / 's' / 'qcj_f_S2_step' / 'PROMPT.md').read_text()
assert '(kind: step)' in prompt and 'intent: the keeper steps back as the storm takes the door' in prompt and 'planned, frame 2: the shutter bangs in the storm' in prompt, prompt
assert 'shot S2, frames 6 to 12: step' in prompt, prompt
new, old = lib.read_json(r / 'farm' / 'out' / '1012.json'), lib.read_json(r / 'farm' / 'qc-before' / '1012.json')
assert new.get('qc_again') is True and new['sha256'] != old['sha256'] and not (r / 'farm' / 'qc-before' / '2006.json').exists(), (new, old)
assert not (r / 'qcact' / 'farm' / 'install.json').exists()
n = film['qc']
assert n['task'] == 'qc_scene2' and n['state'] == 'done' and n['review'] == 3 and n['act']['unexplained'] == q['unexplained'] and n['act']['again'] == a, n
assert n['act']['record'] == str(r / 'stage' / '6b-qc.json') and lib.read_json(r / 'qc' / 'scene.json') == n
book = book_of(r)
got = {k: (v['source'], v['level'], v['state'], v['by']) for k, v in book.items()}
assert got == {'qc:S1:reel_flash_9-9': ('qc', 'address', 'note', 'qcsort'), 'qc:S2:farm_step_6-12': ('qc', 'report', 'explained', 'qcj_f_S2_step'),
               'qc:S1:farm_flash_12-12': ('qc', 'address', 'repair', 'qcact'), 'qc:S2:farm_flash_6-6': ('qc', 'address', 'left', 'qcj_f_S2_flash')}, got
assert not (r / 'failed.flag').exists() and not (r / 'blocked.json').exists()
print('whole scene: the preview\'s unplanned flash is in the review of the fix session; stage 6b-qc: %d explained, frame 1012 rendered again and exchanged, '
      '1 finding left with the seat\'s answer; %d tasks' % (q['explained']['count'], len(tasks)))

# ---------------------------------------------------------------- 2. stopped twice in the middle, started again
r2, rc, out = scene('stopped', kill='qc_again')
assert rc == -9 and 'KILL qc_again' in out and not (r2 / 'stage' / '6b-qc.json').exists(), (rc, out[-1500:])
assert not (r2 / 'farm' / 'qc-before').exists(), 'stopped before the exchange'
r2, rc, out = scene('stopped', kill='before_6b-qc')
assert rc == -9 and 'KILL before 6b-qc.json' in out and not (r2 / 'stage' / '6b-qc.json').exists(), (rc, out[-1500:])
assert (r2 / 'farm' / 'qc-before' / '1012.png').exists() and lib.read_json(r2 / 'farm' / 'out' / '1012.json').get('qc_again') is True, 'stopped after the exchange'
r2, rc, out = scene('stopped')
assert rc == 0, (rc, out[-3000:])
q2 = lib.read_json(r2 / 'stage' / '6b-qc.json')
assert clean(q2, r2) == clean(q, r), (clean(q2, r2), clean(q, r))
assert sorted(p.stem for p in (r2 / 'tasks').glob('*.json')) == tasks, sorted(set(tasks) ^ {p.stem for p in (r2 / 'tasks').glob('*.json')})
assert clean(book_of(r2), r2) == clean(book, r), (book_of(r2), book)
f2 = lib.read_json(r2 / 'stage' / '7-film.json')
assert clean(f2['qc'], r2) == clean(n, r) and {k: v for k, v in clean(f2, r2).items() if k != 'qc'} == {k: v for k, v in clean(film, r).items() if k != 'qc'}
assert lib.read_json(r2 / 'farm' / 'out' / '1012.json')['sha256'] == new['sha256'] and lib.read_json(r2 / 'farm' / 'qc-before' / '1012.json')['sha256'] == old['sha256']
print('restart: stopped after the render task and again after the exchange, the scene ends with the same record, ledger and tasks')

# ---------------------------------------------------------------- 3. both checks are late; then one comes after all
OWN = ('qc_again', 'qc_scene2')
quick = dict(qc_wait_min=0.05, qc_early_wait_min=0.05)
r3, rc, out = scene('late', config=quick, QCACT_HELD='qc_early,qc_scene')
st3 = sorted(p.stem for p in (r3 / 'stage').glob('*.json'))
tasks3 = sorted(p.stem for p in (r3 / 'tasks').glob('*.json'))
assert rc == 0 and st3 == stages and not (r3 / 'failed.flag').exists() and not (r3 / 'blocked.json').exists(), (rc, st3, out[-3000:])
e3 = lib.read_json(r3 / 'qcact' / 'early.json')
assert e3['shots'] == {} and [x['why'] for x in e3['left']] == ['it had not ended 3 s after it was handed out (qc_early_wait_min)'] * 2, e3
assert '## The quality check of the preview' not in (r3 / 'reviews' / 'S1.md').read_text()
q3, f3 = lib.read_json(r3 / 'stage' / '6b-qc.json'), lib.read_json(r3 / 'stage' / '7-film.json')
assert q3['state'] == 'left' and q3['passes'] == 0 and 'again' not in q3 and 'unexplained' not in q3, q3
assert [x['why'] for x in q3['left']] == ['it had not ended 3 s after it was handed out (qc_wait_min)'] and q3['_end'] - q3['_start'] < 60, q3
assert f3['qc']['state'] == 'late' and f3['qc']['act']['state'] == 'left' and f3['qc']['act']['left'] == q3['left'] and 'late' not in f3['qc']['act'], f3['qc']
assert not [n for n in tasks3 if n in OWN or n.startswith('qcj_')] and not (r3 / 'findings.json').exists() and not (r3 / 'farm' / 'qc-before').exists(), tasks3
held = r3 / 'q' / 'run' / 'c_qc_scene.json@n9'
assert held.exists() and (r3 / 'q' / 'run' / 'c_qc_early.json@n9').exists() and not (r3 / 'q' / 'done' / 'qc_scene.json').exists()
held.rename(r3 / 'q' / 'todo' / 'c_qc_scene.json')           # the node is gone and the task is in the queue again: the next start of the scheduler finds a node for it
r3, rc, out = scene('late', config=quick)
assert rc == 0, (rc, out[-3000:])
f3b = lib.read_json(r3 / 'stage' / '7-film.json')
la = f3b['qc']['act']['late']
assert lib.read_json(r3 / 'stage' / '6b-qc.json') == q3, 'the record of the stage stays as it was made'
assert f3b['qc']['state'] == 'done' and f3b['qc']['review'] == 4 and f3b['qc']['act']['state'] == 'left' and {k: v for k, v in f3b.items() if k != 'qc'} == {k: v for k, v in f3.items() if k != 'qc'}, f3b['qc']
assert la['explained'] == dict(count=1, by_rule=dict(flash=1), by_kind=dict(flash=1)) and 'after the scene\'s film' in la['why'], la
assert [(u['shot'], u['frames'], u['kind']) for u in la['unexplained']] == [('S1', [12, 12], 'flash'), ('S2', [6, 6], 'flash'), ('S2', [6, 12], 'step')], la['unexplained']
assert all(Path(u['crop']).stat().st_size > 200 for u in la['unexplained']) and lib.read_json(r3 / 'qcact' / 'farm' / 'late.json') == la
got = {k: (v['level'], v['state'], v['by']) for k, v in book_of(r3).items()}
assert got == {k: ('report', 'open', None) for k in ('qc:S1:farm_flash_12-12', 'qc:S2:farm_flash_6-6', 'qc:S2:farm_step_6-12')}, got
assert all('after the scene\'s film' in v['fact'] and Path(v['pictures'][0]).is_file() for v in book_of(r3).values()), book_of(r3)
assert sorted(p.stem for p in (r3 / 'tasks').glob('*.json')) == tasks3 and not (r3 / 'farm' / 'qc-before').exists(), 'nothing is rendered again and nobody is asked'
print('late: both checks late, the scene ends with what was left and why; the report that came after all is read at the next start: %d explained, %d listed'
      % (la['explained']['count'], len(la['unexplained'])))

# ---------------------------------------------------------------- 4. both checks end without a report
r4, rc, out = scene('lost', QCACT_LATE='qc_early,qc_scene')
assert rc == 0 and sorted(p.stem for p in (r4 / 'stage').glob('*.json')) == stages and not (r4 / 'failed.flag').exists() and not (r4 / 'blocked.json').exists(), (rc, out[-3000:])
e4, q4, f4 = lib.read_json(r4 / 'qcact' / 'early.json'), lib.read_json(r4 / 'stage' / '6b-qc.json'), lib.read_json(r4 / 'stage' / '7-film.json')
assert e4['shots'] == {} and [x['why'] for x in e4['left']] == ['it ended without a report (rc 0)'] * 2, e4
assert q4['state'] == 'left' and q4['passes'] == 0 and [x['why'] for x in q4['left']] == ['it ended without a report (rc 0)'], q4
assert f4['qc']['state'] == 'no report' and f4['qc']['act']['state'] == 'left' and 'late' not in f4['qc']['act'] and not (r4 / 'findings.json').exists(), f4['qc']
assert not [n for n in (p.stem for p in (r4 / 'tasks').glob('*.json')) if n in OWN or n.startswith('qcj_')]
print('lost: both checks ended without a report, the scene ends with what was left and why')
print('PASS')
