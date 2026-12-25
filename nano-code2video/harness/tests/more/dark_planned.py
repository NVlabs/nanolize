# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A still that is black where the plan says so does not fail the lock, and such a frame does not fail the farm.

The lock's rule `not_black` asked every still it judges to be lit, and a farm worker refuses every frame that is
dark or flat. The film's quality check already knows better: a black frame is explained by a planned moment that
shows `dark` (qcsort.py: said, or read from the words, over the moment's span). So a stage that goes dark between
two scenes, a fade from black, the black gap between two cards could not be locked at all: every version failed a
rule nobody broke. Now the scheduler writes the planned dark passages of a shot into its contract (`dark`, by the
quality check's own rule), and the lock (kit/dark.py) and the worker (pworker.py fault) read them.

1. A real lock (Blender on a CPU, the small scene of the core tests as a long take of 24 frames): the stage lights
   are out at frames 6 and 17, and stills of the lock fall on both. With both passages planned the rule holds and
   the record says which stills were black by the plan. (The same scene without a plan is tests/more/take_dark.py:
   refused, as before.)
2. What is kept, on the rule itself: a dark still outside every passage refuses; a lock whose stills are all dark,
   each inside a passage, has seen no picture and does not pass; without a plan the verdict and the record are
   the lock's old ones.
3. The contract: `dark` from an event that says it shows dark, from one whose words say so, with a span and
   without (then up to the shot's next planned moment, or its end); a contract whose events plan no dark passage,
   or that has no events, comes back unchanged.
4. The farm worker's verdict on a frame (the function's own source): a black frame inside a passage is accepted,
   one outside is refused as before, and a frame of the wrong size is refused wherever it lies.

    python dark_planned.py TREE        exit 0 = pass
"""
import ast
import copy
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
import c2vtree  # noqa: E402

PLAN = [[6, 6], [17, 17]]                           # what dark_plan makes of EVENTS below (checked in 3)
EVENTS = [dict(frame=1, what='the stage in full light'), dict(frame=6, what='the stage goes dark', span=[6, 6]),
          dict(frame=7, what='the second scene, lit'), dict(frame=17, what='a beat between two cues', shows='dark'),
          dict(frame=18, what='the last scene')]

# 1. the lock
s = module()
s.CFG.update(reel_min=3, budget=dict(wide=5, medium=5, close=5))
scene(s)
for path in [s.SET / 'contracts.json', s.HAND / 'contracts.json']:
    c = lib.read_json(path)
    c.update(take={'from': 12})
    c['shots'][0].update(frames=24, targets=[dict(part='BOX_', window=[17, 17])], events=EVENTS, dark=PLAN)
    write(path, c)
base = s.SET / 'base.py'
base.write_text(base.read_text().replace("'S1':9", "'S1':24"))
mod = deliver(s)
mod.write_text('''import bpy
def apply():
    sc=bpy.context.scene
    for f in (1,5,6,7,16,17,18,24):
        sc.view_settings.exposure = -30 if f in (6,17) else 0
        sc.view_settings.keyframe_insert(data_path="exposure",frame=f)
    sc.frame_set(1)
''')
d = capped_lock(s, [mod])
chk = lib.read_json(d / 'work/out/check/check.json')
for name in ('small_f006.png', 'proof_f017.png'):
    assert chk['proofs'][name]['mean'] < .02, chk['proofs'][name]
assert chk['rules']['not_black'] is True and 'not_black' not in chk['rules_failed'], ('the lock refuses a still that is black by the plan', chk['rules_failed'])
note = chk['dark']
assert {k for k, v in note['stills'].items() if v == 'planned dark'} == {'small_f006.png', 'proof_f017.png'}, note
assert note['seen'] == 4 and note['of'] == 6 and 'why' not in note and set(note['stills'].values()) == {'planned dark', 'lit'}, note
assert s.locked('S1a', 'S1')['valid'], 'the evidence check refuses the lock'
print('a lock with two stills in planned dark passages: not_black holds, the record names them ok')

# 2. the rule
sys.path.insert(0, str(tree / 'kit'))
import dark
lit, black = dict(mean=.3, std=.2), dict(mean=0.0, std=0.0)
shot = dict(id='S1', frames=24, dark=PLAN)
assert dark.verdict(shot, [(1, 'a', lit), (6, 'b', black), (12, 'c', black)])[0] is False                # frame 12 is no planned passage
ok, why = dark.verdict(dict(shot, dark=[[1, 24]]), [(1, 'a', black), (12, 'b', black), (24, 'c', black)])
assert ok is False and why['seen'] == 0 and 'saw no picture' in why['why'], why
for plain in (dict(id='S1', frames=24), dict(id='S1', frames=24, dark=[]), dict(id='S1', frames=24, dark='all'), None):
    assert dark.verdict(plain, [(1, 'a', lit), (12, 'b', lit)]) == (True, None)
    assert dark.verdict(plain, [(1, 'a', lit), (6, 'b', black)]) == (False, None)
assert dark.verdict(shot, [(1, 'a', lit), (12, 'b', lit)]) == (True, None)                               # a plan no still fell into: the old record
assert dark.planned(shot, 6) and dark.planned(shot, 17) and not dark.planned(shot, 7) and not dark.planned(shot, 0)
assert dark.planned(dict(frames=24, dark=[[20, 24]]), 26) and dark.planned(dict(frames=24, dark=[[1, 3]]), -1)   # extra frames beside the shot
print('an unplanned dark still refuses, a lock that saw nothing does not pass, no plan: as before ok')

# 3. the contract
import qcsort
con = dict(shots=[dict(id='S1', frames=24, events=copy.deepcopy(EVENTS)),
                  dict(id='S2', frames=48, events=[dict(frame=1, what='a lamp is lit'), dict(frame=30, what='the hall goes black'), dict(frame=40, what='a door opens')]),
                  dict(id='S3', frames=48, events=[dict(frame=36, what='the picture fades to black')]),
                  dict(id='S4', frames=48, events=[dict(frame=1, what='a lamp is lit'), dict(frame=20, what='a door opens')]),
                  dict(id='S5', frames=48)])
before = copy.deepcopy(con)
qcsort.dark_plan(con)
assert con['shots'][0]['dark'] == PLAN and con['shots'][1]['dark'] == [[30, 39]] and con['shots'][2]['dark'] == [[36, 48]], con
assert con['shots'][3] == before['shots'][3] and con['shots'][4] == before['shots'][4]
assert [{k: v for k, v in x.items() if k != 'dark'} for x in con['shots']] == before['shots']
assert 'aside(qcsort.dark_plan, con)' in (tree / 'sched.py').read_text()
print('the contract: dark passages from what is said, from the words, with and without a span; none planned: unchanged ok')

# 4. the farm worker
src = (tree / 'node' / 'pworker.py').read_text()
fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'fault']
assert len(fn) == 1, 'pworker.py has no fault()'
ns = dict(MIN_MEAN=0.004, MIN_STD=0.002)
assert 'MIN_MEAN, MIN_STD = 0.004, 0.002' in (tree / 'common' / 'fq.py').read_text() and 'MIN_MEAN, MIN_STD' in src     # the worker has them from the queue's module
exec(compile(ast.Module(body=fn, type_ignores=[]), 'fault', 'exec'), ns)
fault = ns['fault']
size = [64, 36]
dim, fine = dict(size=size, finite=True, mean=0.0, std=0.0), dict(size=size, finite=True, mean=.3, std=.2)
g, g0 = dict(sid='S1', length=24, dark=PLAN), dict(sid='S1', length=24)
assert fault(dim, size, g, 6) is None and fault(dim, size, g, 17) is None
assert fault(dim, size, g, 7).startswith('black') and fault(dim, size, g0, 6).startswith('black') and fault(dict(dim, mean=.1), size, g0, 6).startswith('flat')
assert fault(dict(dim, size=[32, 18]), size, g, 6) == 'wrong size' and fault(dict(dim, finite=False), size, g, 6) == 'not finite'
assert fault(fine, size, g, 7) is None and fault(fine, size, g0, 7) is None
assert "**({'dark': s['dark']} if s.get('dark') else {})" in c2vtree.find('ahead.py').read_text(), 'the farm plan does not carry the passages'     # where the farm's groups are made
print('the farm worker: a black frame inside a planned passage is accepted, outside refused, a wrong size refused anywhere ok')
print('dark_planned: ok')
