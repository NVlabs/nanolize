# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A whole scene with `lock_queue` on, in one process with stand-in sessions (_scene.py, whose stand-in lock hands
in a receipt for each of its stills). No Blender: the queue itself is tested by flow_lock, flow_queue and flow_node.

1. The scheduler's own path runs to the end: every candidate and fix is locked as a queued lock and admitted with
   its receipts, the elected files are offered to idle devices while the fix sessions work, and the final farm
   imports from that queue before it opens. No stand-in worker renders early, so nothing is kept and every frame
   is rendered by the final farm.
2. Killed four times (after a candidate's lock, before the record of the shots, after a fix's lock, before the
   record of the farm) and started again each time: the same tasks, the same picks, one early farm."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='flow_scene-'))
read = lambda path: json.loads(Path(path).read_text())


def scene(run, kill=None):
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(dict(lock_queue=True)))
    for k in ('KILL', 'PLUG'):
        env.pop(k, None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def ended(run, rc, out):
    assert rc == 0 and 'rejecting evidence lock_' not in out, out[-3000:]
    result = json.loads([line for line in out.splitlines() if line.startswith('RESULT ')][-1][7:])
    assert result['rc'] == 0 and result['stages'] == ['1-lead', '2-build', '3-look', '4-shots', '5-fix', '5b-look', '6-farm', '7-film'], result


def picks(run):
    shots, fix = read(run / 'stage/4-shots.json')['shots'], read(run / 'stage/5-fix.json')['shots']
    return {sid: r['winner'] for sid, r in shots.items()}, {sid: [f['version'], f.get('fix')] for sid, f in fix.items()}


def names(run):
    return sorted(p.stem for p in (run / 'tasks').glob('*.json'))


# 1. to the end
run = root / 'run'
ended(run, *scene(run))
locks = {q.stem: read(q) for q in (run / 'tasks').glob('lock_*.json')}
assert locks and all(t.get('proof') == name[5:7] for name, t in locks.items()), {n: t.get('proof') for n, t in locks.items()}
for name in locks:                                  # admitted with a receipt for each still of its check
    out = Path(os.path.realpath(run / 's' / name / 'work')) / 'out'
    ledger, check = read(out / 'lock_receipts.json'), read(out / 'check/check.json')
    stills = sorted(k for k in check['proofs'] if k.startswith(('proof_f', 'small_f')))
    assert len(ledger['receipts']) == len(stills) == ledger['issued'] and ledger['pin']['blend_sha256'] == check['blend_sha256'], name
early = read(run / 'farm/ahead.json')['name']
assert early.startswith('ahead-') and (run / early / 'closed').exists() and read(run / early / 'plan.json')['kind'] == 'ahead'
assert read(run / 'farm/promoted.json') == dict(source=early, frames=[]) and not (run / 'farm/importing').exists()
plan = read(run / 'farm/plan.json')
frames = sum(len(g.get('pick') or range(g['frames'])) for g in plan['groups'])
assert len(list((run / 'farm/out').glob('*.png'))) == frames > 0
print('a whole scene with lock_queue: %d queued locks admitted with receipts, the early farm %s closed, %d frames from the final farm'
      % (len(locks), early, frames))

# 2. killed and started again
again = root / 'again'
kills = ('lock_S1b', 'before_4-shots', 'lock_S2fix', 'before_6-farm')
for kill in kills:
    rc, out = scene(again, kill)
    assert rc == -signal.SIGKILL and 'KILL' in out, (kill, rc, out[-3000:])
ended(again, *scene(again))
assert names(again) == names(run) and picks(again) == picks(run), (picks(again), picks(run))
assert len(list(again.glob('ahead-*'))) == 1 and read(again / 'farm/promoted.json')['frames'] == []
print('%d kills, %d starts: the same %d tasks and the same picks, one early farm' % (len(kills), len(kills) + 1, len(names(again))))
