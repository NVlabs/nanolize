# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Delivery strips and an exposure reversal in a stand-in scene, from the locks through fixes to the farm."""
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

from _revise import SMALL, root, tree, here, tasks, sha, rj
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import timejudge
import lib

run = root('time_scene') / 'run'
print(run, flush=True)


def start(kill):
    cfg = dict(SMALL, motion=1, surface=1, dp=1, time_preview_min=2, fable=True, control_share=1, pilots='off', plan_review='off', judge_waves=True)
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_time_plug.py'), CONFIG=json.dumps(cfg), KILL=kill)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)],
                       env=env, capture_output=True, text=True, timeout=500)
    assert p.returncode == (-signal.SIGKILL if kill else 0), (p.stdout[-3000:], p.stderr[-3500:])


start('before_5-fix')
published = {p.name: sha(p) for p in (run / 'q/done').glob('time_*.json')}
assert len(published) >= 5
start('')
assert published.items() <= {p.name: sha(p) for p in (run / 'q/done').glob('time_*.json')}.items()
shots = rj(run / 'stage/4-shots.json')['shots']
for sid, r in shots.items():
    assert len(r['time']) == 2
    for name, rec in r['time'].items():
        assert rec['coverage']['observed'] == 12
        if sid == 'S1':
            assert any(f['kind'] == 'pump' and 7 in f['at'] for f in rec['findings'])
        else:
            assert not rec['findings']
    w = run / 's' / ('ck_' + r['winner']) / 'work'
    assert (w / 'time.png').is_file() and (w / 'xt.jpg').is_file()

a, b = (shots['S1']['time'][n] for n in ('S1a', 'S1b'))
assert [p['program'] for p in a['phases']] == ['within', 'outside']
assert a['phases'][1]['outside'] == [5, 6] and a['phases'][1]['judge']['verdict'] == 'fail'
assert all(p['program'] == 'within' and p['judge']['verdict'] == 'pass' for p in b['phases'])
assert shots['S1']['winner'] == 'S1b' and 'all phases passed' in shots['S1']['rule']
assert not any(n.startswith('phases_S2') for n in tasks(run))
for name in ('S1a', 'S1b', 'S1fix', 'lk_S1_dim', 'farm_S1'):
    assert (run / 's' / ('phases_' + name) / 'work/P1_2.jpg').is_file()
print('late onset at frames 5 and 6 confirmed, both phases passed by S1b')

look = rj(run / 'stage/5b-look.json')['look']
assert look['S1']['winner'] == 'asis' and look['S1']['finishes']['dim']['why'] == 'lost a phase of the process'
assert look['S2']['winner'] == 'dim'

review = run / 's/S1fix/work'
assert 'pump at f7' in (review / 'REVIEW.md').read_text()
assert 'P1_2 f5 to f9. 5 of 5 frames in range' in (review / 'REVIEW.md').read_text()
for f in shots['S1']['time'][shots['S1']['winner']]['findings']:
    assert (review / 'proof/time' / f['strip']).is_file()
assert (review / 'proof/time/audit.json').is_file()
for prefix in ('lj_', 'cj_', 'mv_', 'sj_', 'pj_', 'mj_', 'fj_', 'lv_'):
    names = [n for n in tasks(run) if n.startswith(prefix) and not n.endswith('k')]
    assert names, prefix
    for n in names:
        path = run / 's' / n / 'work'
        assert 'LEFT_TIME' in (path.parent / 'PROMPT.md').read_text()
        assert (path / 'LEFT_TIME.png').is_file() and (path / 'RIGHT_TIME.png').is_file()
        twin = run / 's' / (n + 'k') / 'work'
        assert sha(twin / 'LEFT_TIME.png') == sha(twin / 'RIGHT_TIME.png')
        assert sha(twin / 'LEFT_TIME.png') in [sha(path / (side + '_TIME.png')) for side in ('LEFT', 'RIGHT')]
    print(prefix, len(names), 'pairs and controls')

film = rj(run / 'stage/7-film.json')['time']
assert rj(run / 'farm/plan.json')['time']
for sid in ('S1', 'S2'):
    r = film['shots'][sid]
    assert r['coverage']['status'] == 'complete' and not r['findings']
    assert len(rj(run / film['folder'] / sid / 'audit.json')['timeline']) == 12
assert film['shots']['S1']['phases'][1]['judge']['verdict'] == 'fail'
print('pump reached the fix, 24 steady farm frames and a missed lighting cue reached the report')

# Identical sharp diagnostics cannot tie a contest between different motions.
lib.FF = str(Path.home() / 'bin/ffmpeg')
lib.C.CFG = {}
a, b = (run / 's' / ('time_S1' + k) / 'work/out/time/pair.png' for k in 'ab')
pics = [(a, 'LEFT.png'), (a, 'RIGHT.png'), (a, 'LEFT_TIME.png'), (b, 'RIGHT_TIME.png')]
assert lib._same(pics, 'better_schema.json') is None
pics[-1] = a, 'RIGHT_TIME.png'
assert lib._same(pics, 'better_schema.json')['identical']

handover = dict(HAND=run / 'hand', RUN=run)
try:
    timejudge.Scene(dict(handover, CFG={})).validate()
except ValueError as exc:
    assert 'switched' in str(exc)
else:
    raise AssertionError('review switched off after the contract was made')
reader = timejudge.Scene(dict(handover, CFG=dict(time_preview_min=2)))
reader.gate(dict(shots=shots))
path = run / 'hand/contracts.json'
original = path.read_bytes()
plan = rj(path)
plan['shots'][0]['processes'][0]['phases'][0]['never'] = 'A different plan.'
lib.write_json(path, plan)
try:
    reader.gate(dict(shots=shots))
except lib.QuestionChanged as exc:
    assert 'changed temporal plan' in str(exc)
else:
    raise AssertionError('changed plan accepted')
path.write_bytes(original)
d = run / 's/time_S1a'
(d / 'work/out/time/preview.json').write_text('{}')
try:
    reader.gate(dict(shots=shots))
except lib.QuestionChanged:
    pass
else:
    raise AssertionError('changed evidence accepted')
print('time_scene ok')
