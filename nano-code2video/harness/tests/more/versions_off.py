# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""With hard_versions absent or zero, only the hero gets two sessions, even with another risk.

Use VERSIONS_BASE=/path/to/base-f6 (or show that tree at ~/work/master) to compare both runs with
that scheduler's own stand-ins too. The run path stays the same so even the question hashes agree.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _revise import tree, snapshot, differ


def stable(v):
    """Leave out clock readings and the random names of the attempts. Keep even empty records."""
    if isinstance(v, list):
        return [stable(x) for x in v]
    if isinstance(v, dict):
        skip = ('_start', '_end', 'at', 'created', 'written', 'opened', 'updated', 'wall_min')
        if 'generation' in v and 'question' in v:
            skip += ('generation', 'start', 'end')
        return {k: None if k in skip else stable(x) for k, x in v.items()}
    return v


def scene(src, label, **more):
    run = base / 'run'
    cfg = dict(fable=True, shot_cands=1, surface=0, motion=0, look_pass=False, qc=False,
               plan_review='off', pilots='off', pilot_card='report', **more)
    env = dict(os.environ, CASE='healthy', PLUG=str(plug), CONFIG=json.dumps(cfg))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(src / 'tests/more/_scene.py'), str(src), str(run)],
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0 and (run / 'stop.flag').exists(), (label, p.stdout[-3000:])
    data = snapshot(run, src)
    if 'hard_versions' in more:
        assert data['files']['config'].pop('hard_versions') == 0
    data['prompts'] = {p.parent.name: p.read_bytes() for p in run.glob('s/*/PROMPT.md')}
    for t in data['tasks'].values():
        start = t.pop('born')
        t['deadline'] -= start
        t['hard'] -= start
    run.rename(base / label)
    return stable(data)


def same(a, b, label):
    assert a == b, (label, sorted(differ(a, b))[:10])
    print('%s matched all %d tasks, %d prompt files byte for byte, the inputs, stage records and farm frames' %
          (label, len(a['tasks']), len(a['prompts'])), flush=True)


with tempfile.TemporaryDirectory(prefix='versions-off-') as tmp:
    base = Path(tmp)
    plug = base / 'lead.py'
    plug.write_text('''import c2vtree
import lib


def task_done(name, task, work, role):
    if role[0] == 'lead':
        p = work / 'out/contracts.json'
        con = lib.read_json(p)
        con['shots'][0]['targets'] = [dict(part='AA_thing_00', risk='contact', what='the top box')]
        lib.write_json(p, con)
''')
    ignore = shutil.ignore_patterns('.git', '__pycache__')
    here = shutil.copytree(tree, base / 'here', ignore=ignore)
    plain = scene(here, 'absent')
    sh = plain['stage']['4-shots']
    assert plain['files']['hand/contracts.json']['shots'][0]['targets'][0]['part'] == 'AA_thing_00'
    assert {k: sorted(v) for k, v in sh['round2'].items()} == dict(AA=['only'], BB=['a', 'b'], CC=['only'])
    assert [plain['tasks']['r2_bb_' + tag]['kind'] for tag in 'ab'] == ['codex', 'claude']
    assert sh['hero']['package'] == 'BB' and sh['hero']['outcome'] == 'vote' and sh['hero']['winner'] == 'a'
    assert [x['flip'] for x in sh['hero']['items']] == [False, True, False]
    assert all(b'Two sessions work on this package' in plain['prompts']['r2_bb_' + tag] for tag in 'ab')
    same(plain, scene(here, 'zero', hard_versions=0), 'zero and absent')
    master = Path(os.environ.get('VERSIONS_BASE', Path.home() / 'work/master'))
    if 'VERSIONS_BASE' in os.environ or (master / 'sched.py').exists():
        before = shutil.copytree(master, base / 'before', ignore=ignore)
        same(plain, scene(before, 'reference'), 'both off runs and %s' % master)
