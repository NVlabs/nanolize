# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""No compose key and compose false. Compare complete stand-in scenes, including every prompt and
the build script the scheduler actually hands out. Also compare an unpacked base tree when given:

    python compose_off.py TREE [BASE]
"""
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _revise import tree, here, sha, rj, snapshot, differ, beyond


if sys.argv[2:] == ['--build']:
    # One fresh interpreter per tree. Check the file combinations outside the stand-in scene too.
    sys.path.insert(0, str(here.parent / 'core'))
    from fixture import run, write, module
    recipes = []
    for camera, data, settings in itertools.product((False, True), repeat=3):
        cfg = dict(camera_kind='lead' if camera else None, data=data, settings=settings, kit_cards='all')
        pair = []
        for switch in ({}, dict(compose=False)):
            write(run / 'config.json', dict(cfg, **switch))
            s = module()
            with s.build_files() as files:
                given = {rel: sha(src) for src, rel in files}
                text = ''.join(src.read_text() for src, _ in files)
                assert 'compose_warn' not in text and 'BEGIN COMPOSE' not in text
                assert ('out/settings.py' in given) == settings
                assert ('out/build_base.py' in given) == (settings and data)
                assert ('_channels.around(' in text) == data
                if data or not settings:
                    assert ('camlike.from_contract' in text) == camera
            assert 'compose.md' not in s.cards_list()
            pair.append(dict(files=given, team=s.scene(planning=True), solo=s.scene(False)))
        assert pair[0] == pair[1], cfg
        recipes.append(pair[0])
    print(json.dumps(recipes))
    sys.exit(0)


def builds(src):
    p = subprocess.run([sys.executable, '-B', __file__, src, '--build'], capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.splitlines()[-1])


# Neither a contract a lead happened to write nor a limit a builder left may turn a run's switch on.
PLUG = """
import lib


def task_done(name, task, work, role):
    if role[0] == 'lead':
        p = work / 'out/contracts.json'
        lib.write_json(p, dict(lib.read_json(p), compose=dict(layout='invalid', fatal=['dropped'])))
    if role[0] == 'builder':
        (work / 'out/LIMITS.md').write_text('LIMIT dropped * * the latch could not turn')
"""


def scene(src, **switch):
    # Reuse the path so that question hashes that include a mount can be compared.
    if run.exists():
        shutil.rmtree(run)
    cfg = dict(shot_cands=2, same_pairs=False, pilots='off', plan_review='off', qc=False, **switch)
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(cfg), PLUG=str(plug))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-B', here / '_scene.py', src, run], env=env, capture_output=True, text=True, timeout=600)
    assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-3000:] + p.stderr[-1500:]
    assert not (run / 'compose').exists() and not (run / 'findings.json').exists()
    assert 'compose' in rj(run / 's/lead/work/out/contracts.json')
    snap = snapshot(run, src)
    assert not any('compose' in snap['files'][k] for k in ('hand/contracts.json', 'set/contracts.json'))
    assert not any('compose' in r for r in snap['stage'].values())
    assert {'lead', 'integ', 'sf1', 'mo1', 'lock_S1a', 'lock_S1fix'} <= snap['tasks'].keys()
    assert not any('compose' in t for t in snap['tasks'])
    for name, text in snap['prompts'].items():
        assert not any(w in text for w in ('compose.md', 'compose_warn', 'compose_scan', 'out/LIMITS.md')), name
    snap['prompt_bytes'] = {n: sha(run / 's' / n / 'PROMPT.md') for n in snap['prompts']}
    return snap


with tempfile.TemporaryDirectory(prefix='compose-off-') as tmp:
    run, plug = Path(tmp) / 'run', Path(tmp) / 'plug.py'
    plug.write_text(PLUG)
    recipes = builds(tree)
    a, b = scene(tree), scene(tree)
    noise = differ(a, b)                         # clocks, attempts and receipts of the same tree
    assert not [k for k in noise if k[0] in ('prompts', 'prompt_bytes') or k[-1] in ('kind', 'cmd', 'ngpu', 'minutes')]
    checks = [('disabled', scene(tree, compose=False))]
    base = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path.home() / 'work' / 'base-f6'
    if len(sys.argv) > 2 or (base / 'sched.py').is_file():
        assert builds(base) == recipes, 'build files or scene texts differ from the base tree'
        checks.append(('base', scene(base)))
    for label, c in checks:
        assert a['tasks'].keys() == c['tasks'].keys() and a['prompt_bytes'] == c['prompt_bytes']
        extra = [k for k in beyond(a, c, noise) if k != ('files', 'config', 'compose')]
        assert not extra, (label, extra[:10])
        print(label, len(a['tasks']), 'tasks,', len(a['prompt_bytes']), 'prompt files,',
              len(a['stage']), 'stage records and', len(recipes), 'build combinations agree')
