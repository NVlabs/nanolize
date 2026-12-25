# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The two reviews can run independently, including when one session writes the whole scene."""
import json
import os
import subprocess
import sys

from _revise import tree, here, root, rj, tasks

base = root('time_solo')


def make(name, plug, **cfg):
    run = base / name
    env = dict(os.environ, CASE='healthy', PLUG=str(here / plug),
               CONFIG=json.dumps(dict(mode='solo', look_pass=False, pilots='off', plan_review='off', **cfg)))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    assert p.returncode == 0 and (run / 'stage/7-film.json').exists(), (name, p.stdout[-3200:])
    return run, rj(run / 'stage/1-solo.json')


run, record = make('rank', '_time_scene.py', data=True, motion_review=True)
assert record['data']['review']['order'] == ['solo']
assert set(record['data']['review']['drafts']['A']) == {'S1', 'S2'}
assert not any(n.startswith('time_') for n in tasks(run))
print('The sole motion candidate was judged before the lock')

run, record = make('strip', '_time_plug.py', time_preview_min=1, solo_role='GRAPHIC.md')
assert '## Plan events that have a shape in time' in (run / 's/solo/PROMPT.md').read_text()
assert record['shots']['S1']['time']['S1s']['phases'][0]['judge']['verdict'] == 'pass'
assert 'rank_motion' not in tasks(run)
farm = rj(run / 'stage/7-film.json')['time']['shots']['S1']
assert farm['coverage']['status'] == 'partial' and farm['coverage']['observed'] == 3
assert not farm['coverage']['pairs'] and not farm['coverage']['triples']
# The sparse farm has one picture per phase. A measured miss is still a miss, but a pass needs every frame.
for p in farm['phases']:
    assert p['observed'] == 1 < p['duration']
    assert p['program'] == ('outside' if p['outside'] else 'not observed')
print('A custom solo role got the process plan and the sparse farm passed no unobserved duration')
