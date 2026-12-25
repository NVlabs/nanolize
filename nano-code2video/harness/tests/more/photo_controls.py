# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Known stills first. Stand-ins test the question and error accounting, not model accuracy."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
import ask
import lib
import photofloor as floor

from _photo import examples

tmp = Path(tempfile.mkdtemp(prefix='photo-controls-'))
sheet = tmp / 'controls.json'
sheet.write_text(json.dumps(examples))
cfg = dict(res=[3840, 2160], photo_floor=str(sheet), judge_min=6, fable=True)
prompt = (tree / 'judge/FLOOR.md').read_text()
schema = json.loads((tree / 'judge/floor_schema.json').read_text())
fault = dict(kind='structure', element='branch', where='left', evidence='a gap at the fork', outcome='a continuous join')
yes = dict(impression='photo', why='overlapping leaves in shade', faults=[])
no = dict(impression='render', why='detached branch', faults=[fault])
unsure = dict(impression='unseen', why='the join is hidden', faults=[])
assert all(lib.valid_answer(a, schema) for a in (yes, no, unsure))
assert floor.response(dict(no, faults=[])) == floor.response(dict(yes, faults=[fault])) == 'unseen'
assert not lib.valid_answer(dict(no, faults=[dict(fault, evidence='')]), schema)

seen = {}
def seat(name, text, pictures, form, minutes, model, advisory):
    assert advisory and text == prompt and form == floor.SCHEMA
    (path, attach), = pictures
    assert attach == 'picture.jpg' and not any(r['source'] in text or r['file'] in text for r in examples)
    raw = path.read_bytes()
    assert b'Blender' not in raw and b'Exif' not in raw and len(raw) <= ask.MAX_BYTES
    seen[name] = (model, ask.size_of(raw), ask.sha(raw))
    # Scripted answers about the fixture. Refuse every picture in one family.
    return model

def answer(seats, again):
    assert not again
    return {n: no if m == 'claude' or examples[int(p[0][0].stem[7:])]['truth'] == 'render' else yes
            for n, _, p, _, m in seats}

with patch.object(lib, 'judge', seat), patch.object(lib, 'judged', answer):
    c = floor.calibrate(cfg, tmp)
    assert len(seen) == 12 and {s for _, s, _ in seen.values()} == {tuple(c['size'])}
    assert len({h for _, _, h in seen.values()}) == 6
    assert c['families']['codex']['usable'] and c['families']['codex']['false_refusal_rate'] == 0
    assert not c['families']['claude']['usable'] and c['families']['claude']['false_refusal_rate'] == 1
    seen.clear()
    assert list(floor.calibrate(dict(cfg, no_codex=True), tmp)['families']) == ['claude'] and len(seen) == 6

tests = c['controls']
for t in tests:
    t['answers']['codex'] = None if t['truth'] == 'photo' else yes
g = floor.grade(tests, 'codex')
assert not g['usable'] and g['false_refusal_rate'] is None and g['unseen']['photo'] == 3 and g['miss_rate'] == 1
for t in tests:
    t['answers']['codex'] = yes if t['truth'] == 'photo' else no
tests[0]['answers']['codex'] = unsure
assert not floor.grade(tests, 'codex')['usable']
for bad in (examples[:-1], examples + examples[:1], examples + [dict(examples[1], truth='render')], [{}], None):
    sheet.write_text(json.dumps(bad))
    try:
        floor.controls(sheet, tmp, cfg['res'], ask.MAX_PX)
    except ValueError:
        continue
    raise AssertionError(bad)
print('Controlled pictures in', tmp)
print('Scripted seats', c['families'])

both = ['claude', 'codex']
for a, b, v in [(no, no, 'render'), (yes, yes, 'photo'), (no, yes, 'unseen'), (None, yes, 'unseen'), (unsure, no, 'unseen')]:
    assert floor.verdict(dict(answers=dict(zip(both, (a, b)))), both) == v
assert floor.verdict(dict(answers={}), both) == 'unseen'
