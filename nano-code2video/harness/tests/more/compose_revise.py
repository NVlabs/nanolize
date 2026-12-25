# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Continue a plain delivered scene with composition checks on. A note extends the second shot."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from _revise import continued, delivered, here, rj, sha, tree


with tempfile.TemporaryDirectory(prefix='compose-revise-') as tmp:
    base = Path(tmp)
    src = delivered(base, config=dict(pilots='off', plan_review='off'))
    assert 'compose' not in rj(src / 'hand/contracts.json')
    run = base / 'longer'
    cfg = continued(run, src, compose=True, pilots='off')
    note = 'stage: shot\nframes: 28\n\nBrighten the box and let the viewer see it longer.'
    play = dict(notes=dict(S2=note), votes=dict(S2rva=['after', 'tie']))
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(cfg), PLUG=str(here / '_compose_revision.py'), REVISE_PLUG=json.dumps(play))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', here / '_scene.py', tree, run], env=env, capture_output=True, text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-3000:] + p.stderr[-1500:]
    assert 'compose_warn' in (run / 'set/build.py').read_text()
    assert 'LIMITS.md' in (run / 's/S2rva/PROMPT.md').read_text()
    kept, revised = rj(run / 'farm/plan.json')['groups']
    assert kept['adopted'] and revised['version'] == 'S2rva' and revised['frames'] == 28, revised
    reports = run / 'compose/shots'
    before, after = [rj(reports / task / 'S2.json') for task in ('lock_S2dl', 'lock_S2rva')]
    for r, n in ((before, 12), (after, 28)):
        assert r and r['coverage']['frames'] == [[1, n]], r
        assert r['sha256'] == sha(run / r['blend'])
        assert all(s['observed'] and not rj(run / 'tasks' / (s['name'] + '.json'))['ngpu'] for s in r['shards'])
    assert before['sha256'] != after['sha256'] and after['before_sha256'] == before['sha256']
    assert after['previous'] == 'lock_S2dl' and not before['limits']
    assert before['complete'] and not after['complete'] and not after['fatal']
    issue, = after['findings']
    assert issue['kind'] == 'unobserved' and issue['frames'] == [13, 28], issue
    limit, = after['limits']
    assert limit['session'] == 'S2rva' and limit['kind'] == 'glare' and limit['frames'] == [25, 27], limit
    assert any(x['version'] == 'S2rva' and x['kind'] == 'glare' for x in rj(run / 'findings.json')['items'])
    finish = reports / 'finish_S2rva/S2.json'
    assert rj(run / 'stage/5-revise.json')['shots']['S2']['compose_finish'] == sha(finish)
    assert rj(finish)['before_sha256'] == after['sha256'] and rj(finish)['sha256'] == revised['sha256']
    print('12 delivered frames, 28 revised. No baseline for 13–28. The revision alone reports glare on 25–27.')
