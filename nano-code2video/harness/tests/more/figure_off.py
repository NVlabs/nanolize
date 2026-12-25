# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The switch off, including a scene that already uses people. Pass a second tree to compare with a baseline."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

probe = r'''
import json, runpy, sys
from pathlib import Path
tree, run = map(Path, sys.argv[1:])
sys.path.insert(0, str(tree))
import c2vtree
sys.argv = [str(tree / 'sched.py'), str(run)]
ns = runpy.run_path(sys.argv[0])
import lanes, lib
lib.C.RUN = run
out = run / 'out'
out.mkdir()
(out / 'base.py').write_text('def build_base(): pass\n')
old = dict(roles=[dict(id='walker', tags=['walk'], paths=[[[0, 0], [1, 1]]])])
(out / 'contracts.json').write_text(json.dumps(dict(shots=[dict(id='S1')], people=old)))
note = {}
assert not ns['hand_over'](out, note, need_regions=False)
role = ns['role']
director = (tree / 'roles' / 'REVDIRECTOR.md').read_text()
director = lib.cut(lib.cut(director, 'FIGPLAN', False), 'FIGPLAIN', True)
results = dict(team=ns['scene'](), solo=ns['scene'](False), build=role('BUILDER.md', ID='BB'),
               lead=role('LEAD.md'), single=role('SOLO.md'), shot=role('SHOT.md', SID='S1'),
               revision=role('REVISE.md', SID='S1', PEOPLE_ASK='passers'),
               show=lanes.show_tail(ns['CFG']), director=director, note=note,
               hand={p.name:p.read_text() for p in ns['HAND'].iterdir() if p.suffix in ('.md','.json')})
(run / 'result.json').write_text(json.dumps(results))
'''


def start(src, cfg):
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        (folder / 'config.json').write_text(json.dumps(cfg))
        subprocess.run([sys.executable, '-Bc', probe, src, folder], cwd=folder, check=True, timeout=60, stdout=subprocess.PIPE,
                       env=dict(os.environ, PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1'))
        return json.loads((folder / 'result.json').read_text())


tree = Path(sys.argv[1]).resolve()
base = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else tree
for cfg in ({}, dict(people=True, assets_dir=str(tree / 'tests/data/gfx'), assets=True, operator_kit=True, kit_cards='all')):
    before = start(base, cfg)
    for switch in [False, 'off', 0] + ([None] if base != tree else []):
        now = start(tree, dict(cfg, figure_kit=switch) if switch is not None else cfg)
        assert now == before, [k for k in before if now[k] != before[k]]
        assert 'figure.md' not in now['team'] and 'Plan each human figure' not in now['lead']
        assert 'Recorded figure for this revision' not in now['revision']
        if cfg:
            assert 'People by motion capture' in now['revision'] and 'People in the distance' in now['team']
            assert 'walker' in now['hand']['contracts.json']
# The revision's gate keeps the same rule as the hand-over: with the switch off a people block that carries a figure
# request does not pass (the kit would build it), and an ordinary block passes as before.
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import figureplan
import revise
plain = dict(asked='two porters cross the yard', state='on')      # what people_of gives without the switch: no plan
asks = revise.people_block(dict(roles=[dict(id='guide', spots=[[2, 5]], figure=dict(action='wait', px=190, visible=[]))]), 'S1')
old = revise.people_block(dict(roles=[dict(id='porter', count=2, tags=['walk'], paths=[[[-4, 2], [4, 2]]])]), 'S1')
assert asks['roles'][0]['figure'] and 'needs figure_kit' in (figureplan.changed(plain, asks, {}) or ''), 'a figure request passed the gate with the switch off'
assert figureplan.changed(plain, old, {}) is None
print('Same prompts and hand-over with people off and with the old people lane on.', base)
