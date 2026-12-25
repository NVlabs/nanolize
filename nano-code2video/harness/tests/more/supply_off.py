# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""No new switch, or the switches off even with the library present. Compare through round two's first task."""
import os
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, snapshot, beyond, leaves
from _sound import scene

# The lanes are optional (gfx_off runs a tree without lanerun.py). With the switches off, none of the
# modules the scheduler now imports may need that file. Ask a fresh interpreter in which it cannot be found.
probe = """
import sys
from pathlib import Path
sys.modules['lanerun'] = None
sys.path.insert(0, sys.argv[1])
import c2vtree
import assetledger, materialbank, scout, surfaceview
run = Path(sys.argv[2])
assert scout.prepare(run, [dict(id='AA')], {}) == {} and scout.collect({}, {}, {}) == {}
assert materialbank.mount(run, {}, {}) == {} and materialbank.Requests(run, {}, [dict(id='AA')]).poll({}, final=True) == {}
assert assetledger.keys({}) == {} and surfaceview.keys({}) == {}
"""
found = subprocess.run([sys.executable, '-B', '-c', probe, str(tree), str(root('supply_bare'))], capture_output=True, text=True)
assert found.returncode == 0, 'a switch that is off needs the lanes: ' + found.stderr[-600:]

base = root('supply_off')
off = dict(asset_scout=False, asset_supply=False, asset_ledger=False, texture_check=False, texel_check=False)


def start(name, keys, src=tree):
    run = base / name
    scene(src, run, dict(assets=True, **keys), kill='r2_aa', driver=False)
    assert not (run / 'supply').exists()
    assert not (run / 'scout').exists() and not list(run.glob('s/*/inputs/scout'))
    snap = snapshot(run, src)
    assert 'asset_ledger' not in snap['files']['hand/contracts.json']
    assert 'asset_scout' not in snap['stage']['2-build']
    snap['files']['farm_forecast.json'].pop('written')
    for key in keys:
        snap['files']['config'].pop(key)
    return snap


a, b = start('plain', {}), start('off', off)
assert a['prompts'] == b['prompts'] and 'w01' in a['prompts'] and 'r2_aa' in a['prompts']
assert not any('scout/list' in s for s in a['prompts'].values())
# Session ids, clock readings and the question digests that contain the run path vary by run.
skip = {'born', 'start', 'end', 'deadline', 'hard', 'generation', 'question'}
changes = [k for k in beyond(a, b, set()) if k[-1] not in skip]
assert not changes, changes[:10]
if os.environ.get('SUPPLY_BASE'):             # also compare with a git archive of base-int
    old = start('base-int', {}, Path(os.environ['SUPPLY_BASE']).resolve())
    assert a['prompts'] == old['prompts']
    changes = [k for k in beyond(a, old, set()) if k[-1] not in skip]
    assert not changes, changes[:10]
print('%d tasks, byte-equal prompts and inputs, %d values compared through the first round-two handout' %
      (len(a['tasks']), len(dict(leaves(a)))))
