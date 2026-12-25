# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two families on the boxes. Their repeated calls ask for a change of method.
A different close look remains a shot fault even after an accepted package repair."""
import json
import os
import subprocess
import sys

from _revise import SMALL, here, root, tree, rj, tasks


run = root('owner_seats') / 'scene'
cfg = dict(SMALL, owner_rounds=1, fable=True, shot_cands=1, pilots='report', closure='act',
           inject=['tagged'], pilot_close_judges=1, look_pass=False)
env = dict(os.environ, CONFIG=json.dumps(cfg), CASE='healthy', PLUG=str(here / '_closure_scene.py'))
p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=700)
assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-1800:]
jobs = tasks(run)
assert 'pilot_probe_S1aowner1' in jobs and 'S1fix' in jobs
assert sum(n.startswith('ownercheck1_') for n in jobs) == 2
found = rj(run / 'findings.json')['items']
assert all(it.get('owner') and it['state'] != 'open' for it in found)
assert all(it['state'] == 'note' for it in found if it['source'] == 'critic')
earlier = {it['id']: it for it in found}
a, b = (earlier['election:S1:' + prefix + '0'] for prefix in ('ck_', 'ckf_'))
assert a['owner_view'] == b['owner_view'] and a['question'] == b['question']
assert a['owner_result'] == b['owner_result'] == 'cured'
for it, family in ((a, 'codex'), (b, 'claude')):
    first, = it['seats']
    seat, = it['owner_checks'][0]['votes']
    assert first == dict(name=seat['seat'], model=family)
    assert rj(run / 'tasks' / (seat['name'] + '.json'))['kind'] == family
    assert it['method_note'] in (run / 's/owner1_CC/work/ORDERS.md').read_text()
assert 'real.md 3' in a['method_note'] and 'real.md 4' in a['method_note']
assert earlier['close:S1:t0']['state'] == 'left' and earlier['close:S1:t0']['owner'] == 'shot'
assert set(j['model'] for j in earlier['close:S1:t0']['seats']) == {'codex', 'claude'}
assert 'region_cc.py' in os.listdir(run / 's/S1fix/inputs/out')
assert (run / 's/S1fix/inputs/out/region_cc.py').read_bytes() == (run / 'set/region_cc.py').read_bytes()
print('owner_seats two rechecks for two witnesses, proposed another method and kept the unrelated close-look finding', run)
