# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Restart safety of a scene that continues a delivered one, on a CPU with stand-in sessions (see _revise.py).

The scene is killed six times: before the seed's stage file, after the lock of the delivered version, after a
revise session, after the lock of a revision, before the stage file of the revise stage and before that of the
farm. Started again after every kill it must end with the same choices, the same tasks and the same frames as a
scene that was never interrupted. Then both redos of such a run (redo.py --from 6-farm and --from 5-revise): the
delivered frames go away with the farm and are copied again from the delivered scene, the notes stay."""
import json
import signal
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, frames, tasks

base = root('revise_restart')
src = delivered(base)
before = tree_print(src)
NOTES = dict(S1='candidates: 2\n\nLift the exposure a little.', S2='The box is too plain.')
VOTES = {'S1rva': ['after', 'tie'], 'S1rvb': ['after', 'after'], 'S2rva': ['before', 'tie']}
KILLS = ['before_0-adopt', 'lock_S1dl', 'S1rvb', 'lock_S1rva', 'before_5-revise', 'before_6-farm']


def picks(run):
    st, plan = rj(run / 'stage/5-revise.json'), rj(run / 'farm/plan.json')
    return dict(shots={s: (f['version'], f['revised'], f.get('look')) for s, f in st['shots'].items()},
                revise={s: (r['state'], [(c['name'], c.get('result'), c.get('votes')) for c in r.get('candidates') or []]) for s, r in st['revise'].items()},
                plan=[(g['sid'], g['version'], g.get('adopted') and g['adopted']['frames_sha256'], Path(g['blend']).relative_to(run).as_posix()) for g in plan['groups']],
                chunks=sorted(p.name for p in (run / 'farm/todo').glob('*.json')), frames=frames(run), delivered=frames(run, 'delivered'), tasks=tasks(run),
                film=rj(run / 'stage/7-film.json')['frames'], record=rj(run / 'revise.json')['revised'])


control = base / 'control'
rc, out = scene(control, continued(control, src), notes=NOTES, votes=VOTES)
assert rc == 0 and (control / 'stop.flag').exists(), out[-3000:]
want = picks(control)
assert want['shots']['S1'][:2] == ('S1rvb', True) and want['shots']['S2'][1] is False and want['record'] == ['S1'], want   # the larger margin; S2 not kept

run = base / 'killed'
cfg = continued(run, src)
for k in KILLS:
    rc, out = scene(run, cfg, notes=NOTES, votes=VOTES, kill=k)
    assert rc == -signal.SIGKILL and 'KILL' in out, (k, rc, out[-3000:])
    assert not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), k
    print('killed at', k, 'with', len(tasks(run)), 'tasks in the journal', flush=True)
rc, out = scene(run, cfg, notes=NOTES, votes=VOTES)
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
got = picks(run)
for key in want:
    a, b = got[key], want[key]
    if key == 'plan':                                # the same but for the name of the folder of the delivered scene's copy
        a, b = [x[:3] + (x[3],) for x in a], [x[:3] + (x[3],) for x in b]
    assert a == b, (key, a, b)
assert tree_print(src) == before, 'the delivered run was changed'
print('six kills, seven starts: the same choices, the same %d tasks and the same frames as the scene that was not interrupted' % len(want['tasks']), flush=True)


# ---- the redos of a continued scene
def redo(frm, ok=True):
    p = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run), '--from', frm], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
    assert (p.returncode == 0) == ok, (frm, p.returncode, p.stdout[-1500:])
    return p.stdout


assert '5-revise or 6-farm' in redo('4-shots', ok=False) and (run / 'stage/7-film.json').exists()
redo('6-farm')
assert not (run / 'farm').exists() and (run / 'stage/5-revise.json').exists() and (run / 'notes/S1.md').exists() and not (run / 'stage/6-farm.json').exists()
rc, out = scene(run, cfg, notes=NOTES, votes=VOTES)
assert rc == 0 and (run / 'stop.flag').exists(), out[-3000:]
assert 'they are copied again' in (run / 'sched.log').read_text()
got = picks(run)
assert all(got[k] == want[k] for k in ('shots', 'revise', 'chunks', 'frames', 'delivered', 'film', 'record')), 'the scene differs after a redo from 6-farm'
redo('5-revise')
left = sorted(p.stem for p in (run / 'stage').glob('*.json'))
assert left == ['0-adopt', '1-lead', '2-build', '3-look'] and not (run / 'farm').exists() and not (run / 'revise.json').exists() and (run / 'notes/S2.md').exists(), left
assert not [n for n in tasks(run) if n.startswith(('S1rv', 'lock_', 'rj', 'lk_'))], tasks(run)
rc, out = scene(run, cfg, notes=NOTES, votes=VOTES)
assert rc == 0 and (run / 'stop.flag').exists(), out[-3000:]
got = picks(run)
assert all(got[k] == want[k] for k in ('shots', 'revise', 'chunks', 'frames', 'delivered', 'film', 'record', 'tasks')), 'the scene differs after a redo from 5-revise'
assert len(list(run.glob('redo-*'))) == 2 and tree_print(src) == before
print('revise_restart ok: both redos give the same scene again; the delivered run unchanged')
