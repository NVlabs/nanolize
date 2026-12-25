# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A calibrated reading beside the election. Keep the evidence across a stop and try again on a new lock."""
import json
import os
import signal
import subprocess
import sys

from _revise import tree, root, here, rj, events
from _photo import examples
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import photofloor as floor
import lib

base = root('photo-scene')
manifest = base / 'controls.json'
manifest.write_text(json.dumps(examples))
tests, size = floor.controls(manifest, base, [128, 72], 1920)
cfg = dict(photo_floor=str(manifest), plan_review='off', pilots='off', shot_cands=2, motion=0, surface=0)


def run(where, kill='', error=False, **more):
    env = dict(os.environ, PLUG=str(here / '_photo_scene.py'), CONFIG=json.dumps(dict(cfg, **more)),
               KILL=kill, PHOTO_KEY=json.dumps({t['digest']: t['truth'] for t in tests}), PHOTO_ERROR='yes' if error else '')
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(where)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == (-signal.SIGKILL if kill else 0), p.stdout[-3000:]
    if not kill:
        assert (where / 'farm/closed').exists() and (where / 'stop.flag').exists(), p.stdout[-3000:]
        return rj(where / 'photofloor/report.json')


where = base / 'reading'
run(where, kill='photo_c1_codex')
run(where, kill='photo_S1fix_codex')
report = run(where)
assert report['families']['codex']['usable'] and report['size'] == [128, 72]
assert len(report['checks']) == 6 and len(report['controls']) == 6
for sid, expected in [('S1', 'render'), ('S2', 'photo')]:
    win = rj(where / 'stage/4-shots.json')['shots'][sid]['winner']
    assert report['selected'][sid] == sid + 'fix_finish'
    for key in (win, sid + 'fix', sid + 'fix_finish'):
        row = report['checks'][key]
        assert row['frame'] == 6 and row['verdict'] == expected, row
        assert row['finish'] == ('dim' if key.endswith('finish') else None)
        assert (where / 'photofloor' / row['image']).is_file()
names = [r['task'] for r in events(where, 'out') if r['task'].startswith('photo_')]
assert len(names) == len(set(names)) == 12
assert len({(where / 's' / n / 'PROMPT.md').read_bytes() for n in names}) == 1
assert len(list((where / 's').glob('photo_*/inputs/picture.jpg'))) == len(names)
assert 'the base rests' not in (where / 'reviews/S1.md').read_text()
edited = rj(where / 'photofloor/report.json')
edited['families']['codex']['usable'] = False
try:
    floor.check_saved(where, where / 'photofloor', edited)
except lib.QuestionChanged:
    pass
else:
    raise AssertionError('a changed calibration was trusted')
subprocess.run([sys.executable, tree / 'redo.py', where, '--from', '6-farm'], check=True)
assert len(list((where / 'tasks').glob('photo_*.json'))) == 12
assert report == run(where)
subprocess.run([sys.executable, tree / 'redo.py', where, '--from', '4-shots'], check=True)
assert not (where / 'photofloor').exists() and not list((where / 'tasks').glob('photo_*.json'))
bad = run(base / 'bad', error=True, fix_min=0, look_pass=False)
assert bad['families']['codex']['false_refusal_rate'] == 1
assert len(bad['checks']) == 2 and all(r['verdict'] == 'unseen' and not r.get('tasks') for r in bad['checks'].values())
print('Restarted twice. Six controls before six observations, each asked once. Bad controls leave both shots unobserved.')
