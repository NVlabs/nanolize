# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two expired locks of one stand-in solo session. Give just one more time, then the other."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from _revise import events, here, rj, tree, tree_print
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import failure
import gate
import hold
import lib
import take


def scene(rc, *args, kill=''):
    env = dict(os.environ, CASE='healthy', KILL=kill, PLUG=str(here / '_take_plug.py'),
               CONFIG=json.dumps(dict(mode='solo', take_from=12, look_pass=False, farm_frames=None)))
    p = subprocess.run([sys.executable, '-Bu', here / '_scene.py', tree, run, *args],
                       env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    assert p.returncode == rc, p.stdout[-3000:]


def command(*args, ok=True):
    p = subprocess.run([sys.executable, '-B', c2vtree.find('take.py', tree), run, '--locks', *args], text=True, capture_output=True)
    assert (p.returncode == 0) == ok, p.stdout + p.stderr
    return p.stdout + p.stderr


def expire(name, rc):
    """Plant the node's failed result in place of the stand-in success, before the gate reads it."""
    d = run / 's' / name
    task = rj(run / 'tasks' / (name + '.json'))
    p = run / 'q/done' / (name + '.json')
    rec = rj(p)
    work = d / rec.pop('generation')
    rec.pop('proof_files')
    (work / 'out/check/reel.json').unlink()
    if rc == 3:
        failure.receipt.failed(work / 'out', 'reel', 'clock', 18, 9, 'minutes', 'the reel needs 18 minutes')
    rec.update(rc=rc, **failure.record(work, rc, task))
    (d / 'work').unlink()
    (d / 'work').symlink_to('inputs')
    lib.write_json(p, rec)
    lib.write_json(d / 'log/exit.json', rec)
    return task, rec


with tempfile.TemporaryDirectory() as root:
    run = Path(root) / 'boxes'
    scene(-signal.SIGKILL, kill='lock_S2s')
    old, failed = expire('lock_S1s', 3)
    other, timeout = expire('lock_S2s', 124)
    scene(2)
    assert gate.waiting(run)['kind'] == 'LockClock'
    author = tree_print(run / 's/solo')
    before = tree_print(run)
    # Without a selection, --locks still lists both and changes nothing on a dry run.
    out = command('--dry')
    assert 'lock_S1s: the reel needs 18 minutes' in out and 'lock_S2s: its task was stopped' in out
    assert '2 locks that ended on a machine clock (dry run)' in out
    who = ['--by', 'the editor']
    one = ['--only', 'lock_S1s', '--minutes', '47']
    assert '--by' in command(*one, ok=False)
    for bad in ('nan', str(old['minutes']), str(take.NODE_MIN)):
        command(*one[:-1], bad, *who, ok=False)
    command('--only', 'solo', '--minutes', '47', *who, ok=False)
    out = command(*one, *who, '--dry')
    assert 'lock_S1s' in out and 'lock_S2s' not in out and tree_print(run) == before
    end = run / 'q/done/lock_S1s.json'
    lib.write_json(end, dict(failed, failure=dict(step='check', limit='size')))
    assert 'receipt' in command(*one, *who, ok=False)
    lib.write_json(end, failed)
    module = run / 's/lock_S1s/inputs/out/base.py'
    data = module.read_bytes()
    module.write_bytes(data + b'\n')
    assert 'attachment changed' in command(*one, *who, ok=False)
    module.write_bytes(data)
    assert not list(run.glob('relock-*')) and gate.waiting(run)

    command(*one, *who)
    saved, = run.glob('relock-*')
    assert rj(saved / 'task.json') == old and rj(saved / 'done.json') == failed
    decision = rj(saved / 'decision.json')
    assert decision['by'] == events(run, 'hand')[-1]['who'] == who[-1] and decision['question'] == old['question']
    assert not gate.waiting(run) and not end.exists() and not list((run / 'q/todo').iterdir())
    retry = rj(run / 'tasks/lock_S1s.json')
    assert retry['question'] == old['question'] and retry['minutes'] == decision['minutes'] == 47
    assert hold.claim_clock(run.parent, retry, run, 1000)['deadline'] == 1000 + 47 * 60
    # A changed command after the decision must stop replay before a worker can claim it.
    config = run / 'config.json'
    data = config.read_bytes()
    lib.write_json(config, dict(rj(config), reel_every=8))
    scene(2)
    assert 'journal mismatch: lock_S1s' in gate.waiting(run)['reason'] and not end.exists()
    config.write_bytes(data)
    scene(2, '--resume')
    assert gate.waiting(run)['kind'] == 'LockClock' and 'S2s' in gate.waiting(run)['reason']
    assert rj(end)['rc'] == 0 and rj(end)['generation'] != failed['failed_in']
    assert rj(run / 'tasks/lock_S2s.json') == other and rj(run / 'q/done/lock_S2s.json') == timeout
    assert tree_print(run / 's/solo') == author
    command('--only', 'lock_S1s', '--minutes', '60', *who, ok=False)
    first = tree_print(run / 's/lock_S1s')
    command('--only', 'lock_S2s', '--minutes', '40', *who)
    scene(0)
    assert tree_print(run / 's/solo') == author and tree_print(run / 's/lock_S1s') == first
    assert len(list(run.glob('relock-*'))) == 2 and (run / 'stage/7-film.json').exists()
    assert [s['version'] for s in rj(run / 'farm/plan.json')['groups']] == ['S1s', 'S2s']
    print('relock ok, two clock failures repeated separately, one author, changed command refused, both locks farmed')
