# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Restart safety of the scene scheduler, on a CPU with stand-in sessions (see _scene.py).

One scene is killed five times, each time just before a stage would write its file (2-build, 3-look, 4-shots, 5-fix,
5b-look), and started again after every kill. It must end well, with the same picks as a scene that was never
interrupted, and without one task more."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='core_restart-'))
KILLS = ['2-build', '3-look', '4-shots', '5-fix', '5b-look']


def scene(run, kill=None):
    env = dict(os.environ, CASE='healthy')
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def picks(run):
    st = lambda n: json.loads((run / 'stage' / (n + '.json')).read_text())
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    plan = json.loads((run / 'farm/plan.json').read_text())
    return dict(look=lk['winner'], cams=lk.get('cams'), accepted=sh['accepted'], hero=[sh['hero'].get('winner'), sh['hero'].get('outcome')],
                layers={k: v.get('winner') for k, v in (sh.get('layers') or {}).items()},
                shots={sid: r['winner'] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in plan['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')),
                tasks=sorted(p.stem for p in (run / 'tasks').glob('*.json')))


control = root / 'control'
rc, out = scene(control)
assert rc == 0 and (control / 'stop.flag').exists() and not (control / 'failed.flag').exists(), out[-3000:]
want = picks(control)
# the scene really has something to pick: two shots, a hero vote, an accepted fix and a finish that won
assert len(want['shots']) == 2 and all(want['shots'].values()) and want['hero'][1] == 'vote', want
assert any(v[1] for v in want['fix'].values()) and any(v != 'asis' for v in want['finish'].values()), want

run = root / 'killed'
for st in KILLS:
    rc, out = scene(run, 'before_' + st)
    assert rc == -signal.SIGKILL and 'KILL before %s.json' % st in out, (st, rc, out[-3000:])
    assert not (run / 'stage' / (st + '.json')).exists() and (run / 'stage' / ('.%s.start' % st)).exists(), st
    assert not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), st
    print('killed before', st, 'with', len(list((run / 'tasks').glob('*.json'))), 'tasks in the journal', flush=True)
rc, out = scene(run)
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
log = (run / 'sched.log').read_text()
for st in KILLS:
    assert 'stage %s continues (scheduler restarted)' % st in log, st
got = picks(run)
for key in want:
    assert got[key] == want[key], (key, got[key], want[key])
print('five kills, six starts: same picks and the same %d tasks as the scene that was not interrupted' % len(want['tasks']))
