# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the tests of the check against real photographs share (real_*.py): the small pack, a fake scene with the
stand-ins of _real_scene.py, the journal and the picks of a run."""
import json
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
PACK = here.parent / 'data' / 'real' / 'pack'      # twenty-four views of CC0 panoramas, a strip of three of them, a drawing (tests/data/real/README.md)
PHOTOS = sorted(p.name for p in (PACK / 'img').glob('photo_*.jpg'))
BASE = dict(ref=str(PACK), plan_review='off', pilots='off')
# what a judge who sorts the pictures of the small pack would say they show
KINDS = dict(hall=['hall', 'floor', 'window'], hangar=['hall', 'floor'], boiler=['machine room', 'pipe'], carpentry=['workshop', 'workbench'],
             workshop=['workshop', 'machine'], street_night=['street', 'cobblestone'], beach=['beach', 'sky'], forest_slope=['forest floor', 'tree trunk'],
             autumn_ground=['forest floor', 'leaves'], forest=['forest', 'tree trunk'], bridge=['bridge', 'tree'], park=['park', 'tree'],
             harbour=['harbour', 'boat'], field=['field', 'grass'], snow=['snow', 'path'], cliff=['cliff', 'sea'], roof=['roof', 'city'],
             railway=['railway', 'platform'], laboratory=['laboratory', 'instrument'], interior=['interior', 'furniture'], quarry=['quarry', 'rock'],
             lake=['ice', 'shore'], water=['water', 'hill'], grassland=['grassland', 'track'])


def sorted_as(i, name):
    stem = Path(name).stem
    if not stem.startswith('photo_'):
        return dict(name='P%d' % (i + 1), camera='partly' if stem.startswith('strip') else 'no', kinds=['strip' if stem.startswith('strip') else 'drawing'], boxes=[])
    kinds = KINDS.get(stem[6:], ['place'])
    boxes = [dict(kind='floor', x0=0, y0=500, x1=1000, y1=1000)] if stem == 'photo_hall' else []
    return dict(name='P%d' % (i + 1), camera='yes', kinds=kinds, boxes=boxes)


def scene(tree, run, config=None, kill=None, ledger=None):
    """One start of the fake scene with the stand-ins of _real_scene.py. ledger: 'act' gives the check a stand-in
    for a ledger of findings that acts."""
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_real_scene.py'), CONFIG=json.dumps(dict(BASE, **(config or {}))))
    for k in ('KILL', 'REAL_LEDGER'):
        env.pop(k, None)
    if kill:
        env['KILL'] = kill
    if ledger:
        env['REAL_LEDGER'] = ledger
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=800)
    return p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


def tasks(run):
    """The journal of a run by task name."""
    return {p.stem: read(p) for p in (run / 'tasks').glob('*.json')}


def judges(names):
    """The judge seats of the real check among some task names (not its two kinds of measure task)."""
    return sorted(n for n in names if n.startswith('zr_') and n != 'zr_ref' and not n.startswith('zr_m_'))


def stage(run, name):
    return read(run / 'stage' / (name + '.json'))


def picks(run):
    lk, sh, fx, fin = stage(run, '3-look'), stage(run, '4-shots'), stage(run, '5-fix'), stage(run, '5b-look')
    return dict(look=lk['winner'], accepted=sh['accepted'], hero=sh['hero'].get('winner'),
                layers={k: v.get('winner') for k, v in (sh.get('layers') or {}).items()},
                shots={sid: [r['winner'], r['rule'], r['votes']] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix'), f.get('protect')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in read(run / 'farm/plan.json')['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')))


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]


def roles(run):
    """{session: (the first word of its role, its prompt)} for every session that is not a seat of the real check."""
    return {d.name: ((d / 'inputs/ROLE').read_text().split()[0], (d / 'PROMPT.md').read_text())
            for d in sorted((run / 's').iterdir()) if (d / 'inputs/ROLE').is_file() and not d.name.startswith('zr_') and '.old' not in d.name}


def checks(run):
    """{key: (plan, the drawn seats)} of every check of a run."""
    return {p.parent.name: (read(p), read(p.with_name('tasks.json'))) for p in sorted((run / 'real').glob('*/*/plan.json'))}
