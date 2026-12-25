# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The bounds, routing and prices of the plan, and votes that may not replace the holder."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
import lib
import versions as v

for bad in (-1, 1, 7, True, False, '3', 3.5, None):
    try:
        v.number(dict(hard_versions=bad))
    except ValueError:
        continue
    raise AssertionError(bad)

with tempfile.TemporaryDirectory() as tmp:
    for n in (3, 7):
        name = 'dry%d' % n
        p = subprocess.run([sys.executable, c2vtree.find('mkrun.py', tree), tmp, name, '--hold', '--no-auth', '--config',
                            json.dumps(dict(scene_cfg=dict(hard_versions=n)))], capture_output=True, text=True)
        assert (p.returncode == 0) == (n == 3) and (n == 3 or 'invalid config: hard_versions' in p.stderr), p.stderr
        assert (Path(tmp) / name / 'config.json').exists() == (n == 3)

cfg = dict(mode='team', hard_versions=6, fable=True, hero_second='claude', judge_min=6, set_min=12, r2_min=16)
for change, expected, judges in [({}, 'cfcfcf', 'cf'), (dict(fable=False), 'cccccc', 'c'),
                                 (dict(hero_second='codex'), 'ccffcf', 'cf'),
                                 (dict(no_codex=True), 'ffffff', 'f'), (dict(authors='claude'), 'ffffff', 'cf')]:
    lib.C.CFG = c = dict(cfg, **change)
    family = {'c': 'codex', 'f': 'claude'}
    assert v.authors(c) == list(zip('abcdef', map(family.get, expected))), change
    assert v.judges(c) == list(map(family.get, judges)), change

lib.C.CFG = cfg
regs = [dict(id=pid, title=pid, moving=[]) for pid in ('NET', 'NETS', 'HALL')]
shots = [dict(id='A', size='wide', frames=12, must_see=['HALL'],
              targets=[dict(part='net_edge', risk='contact', window=[8, 10], moving=True),
                       dict(part='NETS', mode='direct'), dict(box=[0, 0, 1, 1], risk='other')]),
         dict(id='B', size='close', frames=8, must_see=[],
              targets=[dict(part='NET_edge', risk='contact'), dict(part='MISSING_', risk='other')])]
con = dict(hero='HALL', shots=shots)
plan = v.plan(cfg, con, regs)
assert not v.plan({}, con, regs) and not v.on(dict(cfg, mode='solo')) and not v.on(dict(cfg, adopt='earlier'))
assert sorted(plan['packages']) == ['HALL', 'NET'] and plan['unknown'] == [dict(shot='B', part='MISSING_')]
assert plan['packages']['NET']['strip'] == [8, 9, 10] and plan['packages']['HALL']['shot'] == 'A'
assert plan['cost']['pairs_max'] == 30 and plan['cost']['judges_max'] == 124
assert v.failure(dict(lost=True, rc=-9, error='node stopped')) == 'node stopped'
assert v.failure(dict(rc=0, deadline=100, end=102, handed=101)) == 'version arrived after its deadline'
assert not v.failure(dict(rc=0, deadline=100, end=102, handed=91, topup_rc=124))

ns = dict(CFG=cfg, jprompt=lambda *a, **kw: 'question')
pkg = plan['packages']['NET']
rows = {tag: dict(usable=True, boxes=[[1], [2]]) for tag in 'abcdef'}
pics = {('NET', t): [t+'1', t+'2', t+'3'] for t in rows}
seats = []
with patch.object(lib, '_ask') as asked, patch.object(lib, '_same', return_value=None):
    vote = v.ask(ns, 'NET', pkg, rows, pics, seats)
    assert len(vote['pairs']) == 15 and asked.call_count == len(seats) == 62
    assert all(len(s[2]) == 6 for s in seats)
    assert v.ask(ns, 'NET', pkg, rows, {}, seats)['outcome'] == 'no_comparison'
    assert asked.call_count == 62


def ballot(real='tie', detail='tie'):
    return dict(more_real=real, finer_detail=detail, reason='test')


def choose(outcome, winner, first, second, control):
    vote = dict(winner='a', controls=[dict(judge='check')],
                pairs=[dict(a='a', b='b', items=[dict(judge='order', flip=False), dict(judge='reverse', flip=True)])])
    v.decide(vote, dict(order=first, reverse=second, check=control))
    assert (vote['outcome'], vote['winner']) == (outcome, winner), vote


choose('vote', 'b', ballot('R', 'L'), ballot('L', 'R'), ballot())
choose('vote', 'b', ballot(detail='R'), ballot(detail='L'), ballot())
choose('vote', 'a', ballot('L'), ballot('L'), ballot())
choose('noisy_control', 'a', ballot('R'), ballot('L'), ballot(detail='R'))
choose('missing_control', 'a', ballot('R'), ballot('L'), None)
choose('no_ballot', 'a', ballot('R'), None, ballot())
print('Six versions, two families, 15 pairs, 62 judges per package. Missing orders and controls cannot elect a challenger.')
