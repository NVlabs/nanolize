# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A pendulum with one backwards step beats the reproducibility gate but loses the blind review."""
import json
import os
import signal
import subprocess
import sys

from _revise import tree, here, root, rj

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import motionrank
import numpy as np
from kit import motiondraft

# A moving red mark has no green contrast.
clip = np.zeros((6, 24, 240, 3), np.uint8)
clip[np.arange(6), 12, np.arange(6), 0] = 192
t = dict(shot='S1', fps=24, columns=[], events=[])
motiondraft.sheet(clip, t, [])
assert t['slice_row'] == 12

base = root('time_rank')
print(base, flush=True)
row = dict(source='separate measurement 17', shot='S1', channel='arm', unit='rad', first=4,
           values=[.47, .44, .41, .38], tolerance=.01)
config = dict(data=True, motion_review=True, time_preview_min=1, motion_holdout=[row], sim_cands=2, pilots='off', plan_review='off')


def start(name, kill, **opts):
    run = base / name
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_time_scene.py'), CONFIG=json.dumps(config), KILL=kill, **opts)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)],
                       env=env, capture_output=True, text=True, timeout=400)
    assert p.returncode == (2 if opts else -signal.SIGKILL), (p.stdout[-3000:], p.stderr[-3500:])
    return run


run = start('normal', 'rank_motion')
assert not (run / 'data/choice.json').exists()
old = rj(run / 'tasks/rank_motion.json')
start('normal', 'before_3-look')
assert old == rj(run / 'tasks/rank_motion.json')
choice = rj(run / 'data/choice.json')
assert choice == rj(run / 'stage/2-build.json')['data']
assert all(c['ok'] for c in choice['candidates'])
assert choice['chosen'] == 'sim_b' and choice['review']['order'] == ['sim_b', 'sim_a'], choice
assert choice['pin']['simulate.py'] == choice['candidates'][1]['pin']['simulate.py']
for name in ('lead', 'sim_a', 'sim_b', 'simrun_a', 'draft_sim_a_S1'):
    d = run / 's' / name
    assert row['source'] not in (d / 'PROMPT.md').read_text()
    if name != 'lead':
        assert row['source'] not in (d / 'inputs/out/contracts.json').read_text()
assert row['source'] in (run / 's/rank_motion/PROMPT.md').read_text()
for letter, shots in choice['review']['drafts'].items():
    assert set(shots) == {'S1', 'S2'}
    rec = shots['S1']
    assert rec['frames'] == 12 and rec['shown'] == list(range(1, 13))
    assert (run / 's/rank_motion/work' / (letter + '_S1_pair.png')).is_file()
    assert len(rec['delivery']['preview']['pair']) == 5
    assert rec['delivery']['coverage']['observed'] == 5
    test = rec['validation'][0]
    bad = rec['task'] == 'draft_sim_a_S1'
    assert test['reversed_at'] == test['misses'] == ([6] if bad else []), test
    t = rj(run / 's' / rec['task'] / 'work/out/check/timeline.json')
    assert t['before'] == 0 and len(t['columns'][0]['signed_rate']) == 11
    assert rj(run / 's' / shots['S2']['task'] / 'work/out/check/timeline.json')['before'] == 12
    for sources in (None, [row['source']]):
        try:
            motionrank.compare(t, row, sources)
        except ValueError:
            pass
        else:
            raise AssertionError('a calibration signal became its own validation')
print('both reproducible, reverse step f6 found, clean control free of reversals, sim_b frozen after restart', flush=True)

for wrong in (dict(component=-1), dict(tolerance=float('nan')), dict(first=0), dict(first=12)):
    try:
        motionrank.validate(dict(config, motion_holdout=[dict(row, **wrong)]), rj(run / 'hand/contracts.json'))
    except ValueError:
        pass
    else:
        raise AssertionError(wrong)
# The shot stage cannot restart on an altered strip even if the simulation files still reproduce.
(run / 's/draft_sim_b_S1/work/out/check/motion.png').write_bytes(b'changed')
start('normal', 'before_3-look', TAMPER='yes')
assert 'changed motion draft' in rj(run / 'blocked.json')['reason']

run = start('absent', '', NO_RANK='yes')
assert not (run / 'data/choice.json').exists()
assert 'no complete observed ranking' in rj(run / 'blocked.json')['reason']
print('time_rank ok: no observation, no freeze')
