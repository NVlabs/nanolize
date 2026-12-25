# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`closure: "act"` and a scheduler that is killed and started again (_scene.py, _closure_scene.py): in the middle of
the triage, in the middle of the look at a fix version (after its probe, after one of its judges), in the middle of
the round of fixing (after its session), with the whole fix stage done and its record not yet written, in the middle
of the look at a finish, with the look pass done and its record not yet written, and in the middle of the scene's
last step. (Nine kills, ten starts: on a busy node each start costs most of a minute.)

D  the play of closure_scene.py to the end, in one go.
E  the same play, killed at each of those points and started again.

E ends as D: the same tasks (no seat, probe, look or session of closure a second time: the journal entry of each is
the one of its first hand-out, and no session folder was put aside), the same versions, reviews and farm, the same
ledger: no answer lost, nothing asked twice."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='closure_restart-'))
CONFIG = dict(fable=True, checks_for='all', election_short=False, inject=['tagged'], closure='act')
PLAY = dict(
    targets=dict(S2=[dict(part='BB_thing_02', mode='direct', what='a cube of the middle pile (stand-in: hide)'),
                     dict(part='AA_thing_01', mode='direct', what='a cube of the left pile (stand-in: no fault)'),
                     dict(box=[.4, .4, .6, .6], risk='contact', what='the cube that lies on its side (stand-in: pass)')]),
    seen=dict(S2={'1': False}),
    close=dict({'S2' + c: dict(t2=[0, 1]) for c in 'abc'}, S2fix=dict(t2=[1, 3])), finish=dict(S2=dict(t2=[1, 3])), asis=dict(S2=dict(t2=[0, 1])),
    card=dict(S1='three piles of boxes', S2='three piles of boxes (stand-in: no fault)'), motion=dict(S1=.002), round='new')
MINE = ('triage_', 'pilot_probe_S1fix', 'pilot_probe_S2fix', 'close_S1fix', 'close_S2fix', 'S1fix2', 'lock_S1fix2', 'fj2_', 'closef_', 'closea_', 'closer_')


def scene(run, kill=None):
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(CONFIG), PLUG=str(here / '_closure_scene.py'), PLAY=json.dumps(PLAY))
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=800)
    return p.returncode, p.stdout


def rd(p):
    return json.loads(Path(p).read_text())


def tasks(run):
    return {p.stem: rd(p) for p in (run / 'tasks').glob('*.json')}


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-5000:]
    log = (run / 'sched.log').read_text()
    assert 'closure:' in log and 'left out' not in log, [ln for ln in log.splitlines() if 'left out' in ln][:5]


def picks(run):
    st = lambda n: rd(run / 'stage' / (n + '.json'))
    sh, fx, fin = st('4-shots'), st('5-fix'), st('5b-look')
    return dict(shots={sid: r['winner'] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix'), f.get('fix_round'), f.get('fix_votes'), f.get('closure_rounds')] for sid, f in fx['shots'].items()},
                finish={sid: [v['winner'], v.get('refused'), v.get('closure')] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in rd(run / 'farm/plan.json')['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')),
                reviews={p.name: p.read_text().replace(str(run), '<RUN>') for p in sorted((run / 'reviews').glob('*.md'))},
                chosen=rd(run / 'pilots.json')['chosen'], spent=rd(run / 'closure/spent.json'),
                notes={p.parent.name: p.read_text() for p in sorted((run / 'closure').glob('*/notes.md'))},
                second={p.parent.name + '/' + p.name: rd(p)['worse'] for p in sorted((run / 'closure').glob('*/second_*.json'))})


def ledger(run):
    """What became of every finding, without the times."""
    keys = ('state', 'by', 'why', 'note', 'level', 'version', 'frames', 'text', 'after', 'after_version', 'after_level', 'after_why', 'after_passes')
    return {x['id']: dict({k: x.get(k) for k in keys}, history=[(h['state'], h['by'], h['why']) for h in x.get('history') or []])
            for x in rd(run / 'findings.json')['items']}


D = root / 'D'
ended(D, *scene(D))
tD, pD, gD = tasks(D), picks(D), ledger(D)
mine = sorted(n for n in tD if n.startswith(MINE))
assert pD['fix']['S1'][:4] == ['S1fix2', True, 'accepted (round 2)', 2] and pD['fix']['S2'][1] is False and 'the close look at the fix' in pD['fix']['S2'][2], pD['fix']
assert not [k for k, x in gD.items() if x['state'] == 'open'] and gD['close:S1:t0']['state'] == 'left' and gD['targets:S1:2']['state'] == 'note', gD
print('in one go: %d tasks, %d of them closure\'s; %d findings, none open' % (len(tD), len(mine), len(gD)), flush=True)

E = root / 'E'
kills = ['triage_S1', 'pilot_probe_S1fix', 'close_S2fix_t2_codex2', 'S1fix2', 'before_5-fix']
kills += [n for n in sorted(tD) if n.startswith('closer_S2')] + [n for n in sorted(tD) if n.startswith('closef_') and n.endswith('_t2_claude0')] + ['before_5b-look', 'triage_S1_end']
assert len(kills) == 9 and all(k.startswith('before_') or k in tD for k in kills), kills
seen = {}
for kill in kills:
    rc, out = scene(E, kill)
    assert rc == -signal.SIGKILL and 'KILL' in out, (kill, rc, out[-3000:])
    assert not (E / 'failed.flag').exists() and not (E / 'blocked.json').exists(), kill
    for n, t in tasks(E).items():
        if n.startswith(MINE):
            assert seen.setdefault(n, t['born']) == t['born'], (kill, n, 'was handed out again')
    opened = [x['id'] for x in rd(E / 'findings.json')['items'] if x['state'] == 'open'] if (E / 'findings.json').exists() else None
    print('killed at', kill, 'with', len(seen), 'tasks of closure in the journal; open findings:', opened, flush=True)
ended(E, *scene(E))
tE, pE, gE = tasks(E), picks(E), ledger(E)
assert sorted(tE) == sorted(tD), (sorted(set(tE) - set(tD)), sorted(set(tD) - set(tE)))
assert sorted(seen) == [n for n in mine if n in seen] and all(tE[n]['born'] == b for n, b in seen.items()), sorted(set(seen) - set(mine))
old = [p.name for p in (E / 's').glob('*.old*') if p.name.split('.old')[0].startswith(MINE)]
assert not old, 'a session of closure was made a second time: %s' % old
for k in pD:
    assert pE[k] == pD[k], 'after the restarts the scene differs in %s:\n  in one go %s\n  restarted %s' % (k, json.dumps(pD[k])[:900], json.dumps(pE[k])[:900])
for k in sorted(set(gD) | set(gE)):
    assert gE.get(k) == gD.get(k), 'after the restarts the finding %s differs:\n  in one go %s\n  restarted %s' % (k, gD.get(k), gE.get(k))
assert len(list((E / 'closure').glob('*/round*.json'))) == len(list((D / 'closure').glob('*/round*.json'))) == 1
print('%d kills, %d starts: the same %d tasks, no task of closure handed out twice, the same versions, reviews and farm, the same %d findings'
      % (len(kills), len(kills) + 1, len(tE), len(gE)))
