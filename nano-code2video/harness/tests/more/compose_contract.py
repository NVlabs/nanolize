# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A contract must keep the relations it asks for or explain precisely what was unusable."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import module, root, run, write  # noqa: E402
import c2vtree  # noqa: E402
import configref
import lib

assert 'compose' in configref.known()
write(run / 'config.json', dict(compose=True, frames=9, pilots='off'))
scene = module()
scene.COMPOSE.startup()
assert 'compose.md' in scene.cards_list()
plan = root / 'plan'
plan.mkdir()
(plan / 'base.py').write_text('def build_base(): pass\n')
write(plan / 'regions.json', [dict(id='A', brief='jaw'), dict(id='B', brief='stock')])
contact = dict(id='press', a='A_jaw', b='B_cube', kind='touch', shot='S1', event='close',
               gap_mm=0, depth_mm=0, source='hard faces', move_by=[['A', 'motion'], []])
shot = dict(id='S1', events=[dict(what='close', frame=5)])


def check(relations, shots=None, **kw):
    write(plan / 'contracts.json', dict(shots=shots or [shot], compose=dict(relations=deepcopy(relations), **kw)))
    return scene.hand_over(plan, {})


assert not check([contact], fatal=['dropped', 'lost_contact'])
con = lib.read_json(scene.HAND / 'contracts.json')
arm = lib.read_json(scene.HAND / 'regions.json')[0]
assert 'LIMITS.md' in scene.role('BUILDER.md', BUILD_MIN=5, **scene.builder_fill(arm, con))
hand = con['compose']
resolved = dict(contact, window=[5, 5])
del resolved['event']
assert hand['relations'] == [resolved] and hand['fatal'] == ['dropped', 'lost_contact']
assert not check([resolved])
for edit in (dict(shot='S9'), dict(kind='slide'), dict(gap_mm=-1), dict(depth_mm=True), dict(depth_mm=float('inf')),
             dict(kind='clear'), dict(slide=1), dict(source=' '), dict(move_by=[['bad'], []]), dict(window=[2, 3]),
             dict(event='open'), dict(a='B_cube')):
    why = check([dict(contact, **edit)])
    assert 'compose.relations[0]' in why['compose'], why
assert check([contact, contact])
assert check([contact], [dict(shot, events=shot['events'] * 2)])
assert check([contact], [dict(shot, events=[dict(what='close', frame=10)])])
assert check([contact], fatal='dropped')
assert check([contact], fatal=['an unknown kind'])
assert check([contact], misprint=[])
assert check([dict(contact, kind='slide', vertices=[3, 0], slide_mm=0)])
assert not check([dict(resolved, window=[1, 5], kind='slide', vertices=[3, 0], slide_mm=0)])
print('Named event resolved without pilots. Bad shot, frame, tolerance, movement, topology and source rejected.')
