# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two shots, two passes, a bad candidate and an election, fixes and finishes through the real scheduler."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from _revise import tree, here, rj
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import compose_report

with tempfile.TemporaryDirectory(prefix='compose-scene-') as tmp:
    run = Path(tmp) / 'run'
    cfg = dict(compose=True, plan_review='off', pilots='off', farm_frames=None, dp=1)
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(cfg), PLUG=str(here / '_compose_plug.py'))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', here / '_scene.py', tree, run], env=env, capture_output=True, text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-3000:] + p.stderr[-1400:]
    assert rj(run / 'stage/1-lead.json')['session'] == 'lead2'
    assert 'CC_stop short by 100 mm' in (run / 's/lead2/PROMPT.md').read_text()
    assert any('Test with a sliding base' in p.read_text() for p in (run / 's').glob('w*/PROMPT.md'))
    assert all(not rj(path)['ngpu'] for path in (run / 'tasks').glob('compose_*.json'))
    shots = rj(run / 'stage/4-shots.json')
    fixes = rj(run / 'stage/5-fix.json')
    looks = rj(run / 'stage/5b-look.json')
    flags = rj(run / 'findings.json')['items']
    assert any(r['source'] == 'session' and r['owner'] == 'AA' and r['kind'] == 'dropped' for r in flags)
    assert any(r['source'] == 'compose' and r['frames'] == [5, 5] and r['version'] == 'motion' for r in flags)
    elected = compose_report.current(run, 'S1', shots['shots']['S1']['winner'], flags)
    assert all(i['kind'] != 'miss' for i in elected)
    assert any(i['kind'] == 'miss' for i in compose_report.current(run, 'S1', 'S1c', flags))
    delivered = compose_report.delivered(run, flags)
    assert all(it['kind'] != 'miss' for it in delivered)
    assert {it['version'] for it in delivered if it['source'] == 'compose'} == {'finish'}
    assert any(it['kind'] == 'chatter' for it in delivered)
    assert all(shots['layers'][k]['winner'] for k in ('surface', 'motion')), shots['layers']
    assert 'miss' in next(v for v in shots['shots']['S1']['candidates'] if v['name'] == 'S1c')['why']
    for sid in ('S1', 'S2'):
        def report(tag):
            area = 'sets' if tag in ('integration', 'look', 'cams') else 'shots'
            r = rj(run / 'compose' / area / tag / (sid + '.json'))
            assert r and r['complete'] and r['coverage']['frames'] == [[1, 12]], (sid, tag, r)
            return r
        assert report('integration')['before_sha256']
        assert report('look')['previous'] == 'integration'
        before = report('round2')['previous']
        assert before == 'look' or before == 'cams' and report('cams')['previous'] == 'look'
        assert report('surface')['previous'] == 'round2'
        assert report('motion')['previous'] == 'surface'
        for v in shots['shots'][sid]['candidates']:
            r = report('lock_' + v['name'])
            assert r['previous'] == 'motion' and r['active'] and r['fatal'] == (['miss'] if v['name'] == 'S1c' else [])
            assert any(f['kind'] == 'chatter' for f in r['limits']) == (sid == 'S1')
            assert any(f['owner'] == 'AA' and f['kind'] == 'dropped' for f in r['limits']) == (sid == 'S1')
        assert report('lock_' + sid + 'fix')['previous'] == 'lock_' + shots['shots'][sid]['winner']
        assert fixes['shots'][sid]['fixed'] and looks['shots'][sid]['look']
        assert report('finish')['previous'] == 'lock_' + sid + 'fix'
    print('Both shots checked on CPU through integration, the set, round 2, two layers, six locks, two fixes and two finishes.')
    p = subprocess.run([sys.executable, '-B', tree / 'redo.py', run, '--from', '4-shots'], capture_output=True, text=True, timeout=40)
    assert p.returncode == 0, p.stderr[-500:]
    assert not (run / 'compose/shots').exists()
    before = rj(run / 'findings.json')['items']
    assert before and all(i in flags for i in before)
    assert any(i['owner'] == 'AA' for i in before) and not any(i['kind'] == 'miss' for i in before)
    print('Redo keeps the earlier set and its warnings, and moves the shot findings with the shots.')

    # A solo author supplies the set and the shot code together. Compare the same build without that code.
    run = Path(tmp) / 'solo'
    env['CONFIG'] = json.dumps(dict(cfg, mode='solo'))
    p = subprocess.run([sys.executable, '-Bu', here / '_scene.py', tree, run], env=env, capture_output=True, text=True, timeout=180)
    assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-1300:] + p.stderr[-800:]
    for sid in ('S1', 'S2'):
        r = rj(run / 'compose/shots' / ('lock_' + sid + 's') / (sid + '.json'))
        assert r['members'] == ['solo'] and r['before_sha256'] and r['complete']
    print('Both solo locks compared to their own sets.')
