# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Replay a single two-shot election with a coupled repair, a regression, a late vote and a bad build."""
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

from _revise import SMALL, here, root, tree, tasks, rj, sha


base = root('owner_limits')
run = base / 'scene'
saved = base / 'election'
config = dict(SMALL, shot_cands=1, owner_rounds=1, look_pass=False, fix_min=0, pilots='off')


def play(name, **cfg):
    initial = name == 'start'
    env = dict(os.environ, CONFIG=json.dumps(config), OWNER_PLAY=name, PLUG=str(here / '_owner_scene.py'),
               KILL='ck_S2a' if initial else 'before_4-owner')
    if name == 'elapsed':
        # Lose the last decision after the seats answered and restart after the deadline.
        (run / 'owner/round1.json').unlink()
    elif not initial:
        if run.exists():
            shutil.rmtree(run)
        shutil.copytree(saved, run, symlinks=True)
        (run / 'config.json').write_text(json.dumps(dict(rj(run / 'config.json'), **cfg)))
    cmd = [sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)]
    p = subprocess.run(cmd + ([] if initial else ['--resume']), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=300)
    assert p.returncode == -signal.SIGKILL and 'KILL' in p.stdout, (name, p.returncode, p.stdout[-1800:])
    if initial:
        run.rename(saved)
        return
    found = rj(run / 'findings.json')['items']
    assert all(x.get('owner') and x['state'] != 'open' for x in found)
    print('owner_limits', name, [t for t in tasks(run) if 'owner' in t], flush=True)
    return {x['id']: x for x in found}


def trial(rnd=1):
    return rj(run / 'owner' / ('round%d.json' % rnd))['result']


def unchanged():
    start = run / 'stage/.4-owner.input'
    assert {p.name: sha(p) for p in start.glob('*.py')} == {p.name: sha(p) for p in (run / 'set').glob('*.py')}


play('start')
issue = 'election:S1:ck_0'
left = play('clock', owner_wait_min=0)
assert not [t for t in tasks(run) if 'owner' in t] and left[issue]['state'] == 'left'
unchanged()
left = play('floor', owner_floor='critical')
assert 'ownerroute_S1' in tasks(run) and not list((run / 'owner').glob('round*.json'))
assert left[issue]['owner'] == 'package:CC' and 'floor' in left[issue]['why']
unchanged()
for name, outcome in [('proxy', 'unverified'), ('late', 'unverified'), ('worse', 'worse')]:
    left = play(name, owner_rounds=1 if name == 'worse' else 2)
    unchanged()
    assert not trial()['kept'] and not (run / 'owner/round2.json').exists()
    assert left[issue]['state'] == 'left' and left[issue]['owner_result'] == outcome
    if name == 'proxy':
        assert 'missing mesh' in trial()['locks']['S1']['why'] and not trial()['checks']
    if name == 'late':
        assert trial()['checks'][issue]['votes'][0]['answer'] is None

again = play('again', owner_rounds=3)
assert not trial()['kept'] and trial(2)['kept'] and not (run / 'owner/round3.json').exists()
assert [x['outcome'] for x in again[issue]['owner_checks']] == ['still there', 'cured']
order = (run / 's/owner2_CC/work/ORDERS.md').read_text()
assert 'still there' in order and 'Change the method' in order and 'real.md 3' in order
assert (run / 's/owner2_CC/work/reports/owner1_CC.md').is_file()
for i in (1, 2):
    assert again[issue]['question'] in (run / ('s/ownercheck%d_1_0/PROMPT.md' % i)).read_text()

pair = play('pair')
assert trial()['kept'] and set(trial()['locks']) == {'S1', 'S2'}
assert set(trial()['authors']) == {'owner1_AA_CC'}
assert set(trial()['authors']['owner1_AA_CC']['edits']) == {'region_aa_rim.py', 'region_cc.py'}
assert all((run / 's' / ('lock_%saowner1' % sid) / 'work/out/region_aa_rim.py').is_file() for sid in ('S1', 'S2'))
assert sha(run / 'set/base.py') == sha(run / 'stage/.4-owner.input/base.py')
assert {i['owner'] for i in pair.values()} == {'package:AA+CC', 'simulation', 'shared', 'plan'}
assert all(i['state'] == 'left' for i in pair.values() if i['owner'] in ('simulation', 'shared', 'plan'))
print('owner_limits bounded time, severity and rounds, protected the elected set on failures and relocked both users of a helper')
for who in ('simulation', 'shared', 'plan'):
    assert next(x['id'] for x in pair.values() if x['owner'] == who) in (run / 'owner' / (who + '.md')).read_text()

late = play('new', owner_rounds=3)
assert trial()['kept'] and not (run / 'owner/round2.json').exists()
assert late['relock:S1:ck_0']['owner'] == 'package:AA' and late['relock:S1:ck_0']['state'] == 'left'
assert 'ownerlate_S1' in tasks(run) and not any(t.startswith('owner2') for t in tasks(run))
print('owner_limits named a new owner without adding an order')
receipts = {p.name: sha(p) for p in (run / 'tasks').glob('*.json')}
saved_trial = trial()
play('elapsed')
assert saved_trial == trial() and receipts == {p.name: sha(p) for p in (run / 'tasks').glob('*.json')}
print('owner_limits recovered on-time answers after the deadline')
