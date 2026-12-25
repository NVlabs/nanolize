# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A pendulum behind the piles. A repair and a redo both keep the motion chosen in stage 2."""
import json
import os
import subprocess
import sys

from _revise import SMALL, here, root, tree, rj, sha
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import simlane  # noqa: E402

run = root('owner_data') / 'scene'
cfg = dict(SMALL, data=True, owner_rounds=1, shot_cands=1, fix_min=0, look_pass=False)
env = dict(os.environ, CONFIG=json.dumps(cfg), CASE='healthy', PLUG=str(here / '_data_scene.py'))


def film():
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-1800:]
    pin = simlane.pinned(run)
    assert simlane.whole(pin) and pin != simlane.pinmap(run / 'data/seed')
    assert simlane.pinmap(run / 'stage/.4-owner.input') == simlane.pinmap(run / 'set') == pin
    for task in ('owner1_CC', 'lock_S1a', 'lock_S1aowner1', 'lock_S2a'):
        assert simlane.pinmap(run / 's' / task / 'inputs/out') == pin, task
    assert rj(run / 'stage/5-fix.json')['shots']['S1']['version'] == 'S1aowner1'
    return {p.name: sha(p) for p in (run / 'tasks').glob('sim*.json')}


first = film()
assert 'sim_a.json' in first
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '4-shots'], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
for name in ('owner', 'findings.json', 'stage/.4-owner.input', 'stage/.4-owner.start', 'stage/4-owner.json',
             's/owner1_CC', 's/lock_S1aowner1'):
    assert not (run / name).exists(), name
assert first == film()
print('owner_data the author, both locks and the redo used the chosen pendulum data without rerunning the simulation')
