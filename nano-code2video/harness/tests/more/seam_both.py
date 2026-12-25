# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Both packages on in one stand-in scene: lock_queue (review/J) and owner_rounds (review/O).

The scene of owner_seats (the owner repairs the boxes, the close look of S1 stays a shot fault) with lock_queue: the
owner stage locks S1 again as a queued lock, S1 gets its fix session, and while it works the elected files, now with
the lock of the owner round, are offered to idle devices. The early farm is given the rows of the fix stage with the
record of the owner stage (farm_inputs asks for it): without it the early farm was refused and left out."""
import json
import os
import subprocess
import sys

from _revise import SMALL, frames, here, root, tree, rj, tasks

run = root('seam_both') / 'scene'
cfg = dict(SMALL, owner_rounds=1, fable=True, shot_cands=1, pilots='report', closure='act',
           inject=['tagged'], pilot_close_judges=1, look_pass=False, lock_queue=True)
env = dict(os.environ, CONFIG=json.dumps(cfg), CASE='healthy', PLUG=str(here / '_closure_scene.py'))
p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=700)
assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-1800:]
log = p.stdout + (run / 'sched.log').read_text()
assert 'left out' not in log, [l for l in log.splitlines() if 'left out' in l][:5]
jobs = tasks(run)
locks = {n: rj(run / 'tasks' / (n + '.json')) for n in jobs if n.startswith('lock_')}
assert 'lock_S1aowner1' in locks and all(t.get('proof') for t in locks.values()), {n: t.get('proof') for n, t in locks.items()}
record = rj(run / 'stage/4-owner.json')
assert record['shots']['S1']['name'] == 'S1aowner1' and 'S1fix' in jobs
fix = rj(run / 'stage/5-fix.json')['shots']
assert all(f['owner'] == record['receipt'] for f in fix.values())
early = rj(run / 'farm/ahead.json')['name']
plan = rj(run / early / 'plan.json')
assert early.startswith('ahead-') and plan['kind'] == 'ahead' and (run / early / 'closed').exists()
assert [g['version'] for g in plan['groups']] == [record['shots'][sid]['name'] for sid in ('S1', 'S2')], plan['groups']
assert frames(run)
print('seam_both: owner round kept, %d queued locks, the early farm %s offered %s, %d frames delivered'
      % (len(locks), early, [g['version'] for g in plan['groups']], len(frames(run))))
