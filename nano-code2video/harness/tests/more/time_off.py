# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""With motion review off, two admissible simulations still go on in declaration order.

Run the full CPU stand-in scene with the switches absent and explicitly off. Set TIME_BASE to an unpacked
`git archive base-f6` to make a third run with that scheduler and kit. Always use the same run path so even
the fingerprints of tasks with read-only mounts can be compared. Compare prompts as bytes, and stage records,
inputs, the plan and delivered frames as in data_off.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, rj, snapshot, differ, leaves

base = root('time_off')
off = dict(motion_review=False, motion_holdout=[], time_preview_min=0)


def records(got):
    """Keep even the empty fields. Take out the readings of clocks and the temporary names of attempts."""
    stage, files = got['stage'], got['files']
    for path, value in leaves(stage):
        k = path[-1]
        if k == 'generation':
            assert value.startswith('attempt-')
        elif k not in ('_start', '_end', 'start', 'end', 'wall_min', 'build_s', 'stills_s') or not isinstance(value, float):
            continue
        row = stage
        for key in path[:-1]:
            row = row[key]
        row[k] = None
    for encoder in stage['7-film']['files'].values():
        encoder.pop('seconds')
    for f in ('farm/plan.json', 'farm/price.json', 'farm_need.json', 'farm_forecast.json'):
        for k in ('created', 'at', 'opened', 'written', 'updated'):
            files[f].pop(k, None)
    return got


def make(t, name, switches):
    run = base / 'run'
    driver = t / 'tests/more'
    config = dict(data=True, sim_cands=2, farm_frames=None, **switches)
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(config), PLUG=str(driver / '_data_scene.py'))
    for k in ('KILL', 'DATA_CASE', 'SIZE'):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(driver / '_scene.py'), str(t), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and (run / 'stage/7-film.json').exists(), (name, p.stdout[-3000:])
    got = snapshot(run, t)
    tasks, stage, files = got['tasks'], got['stage'], got['files']
    assert len(files['frames']) == 24 and (run / 'farm/closed').exists()
    assert {k: files['config'].pop(k) for k in off if k in files['config']} == switches
    assert set(tasks) == set(got['prompts'])
    for n, task in tasks.items():
        got['prompts'][n] = (run / 's' / n / 'PROMPT.md').read_bytes()
        born = task.pop('born')
        for k in ('deadline', 'hard'):
            task[k] -= born
        if n in ('pilot_motion', 'qc_scene'):      # the plan handed to these tasks carries its own creation time
            rel = n + '/inputs/plan.json'
            assert (run / 's' / rel).read_bytes() == (run / 'farm/plan.json').read_bytes()
            files.pop(rel)                         # the plan itself is compared below
            task.pop('question')                   # includes the hash of that plan
    assert not any(n.startswith(('rank_motion', 'draft_sim_', 'time_')) for n in tasks)
    assert 'time' not in stage['7-film'] and 'time' not in stage['5b-look']
    for prefix in ('pj', 'mj', 'ck_', 'fj_', 'lv_'):
        assert any(n.startswith(prefix) for n in tasks), prefix
    choice = stage['2-build']['data']
    assert choice == rj(run / 'data/choice.json') and choice['chosen'] == 'sim_a' and 'review' not in choice
    assert [c['name'] for c in choice['candidates'] if c['ok']] == ['sim_a', 'sim_b']
    for c in choice['candidates']:
        assert len(c.pop('seconds')) == 2            # the two calls of the program have their own run times
    for sid in ('S1', 'S2'):
        assert stage['4-shots']['shots'][sid]['winner'] and stage['5-fix']['shots'][sid]['fixed']
        assert all('time' not in stage[s]['shots'][sid] for s in ('4-shots', '5-fix'))
        assert stage['5b-look']['look'][sid]['winner'] == 'dim'
    run.rename(base / name)
    return records(got)


a = make(tree, 'absent', {})
b = make(tree, 'explicit', off)
assert a == b, sorted(differ(a, b))[:15]
if os.environ.get('TIME_BASE'):
    c = make(Path(os.environ['TIME_BASE']).resolve(), 'base', {})
    assert a == c, sorted(differ(a, c))[:15]
    print('also compared with', os.environ['TIME_BASE'])
print('time_off ok, %d tasks and prompts, %d compared values' % (len(a['tasks']), len(dict(leaves(a)))))
