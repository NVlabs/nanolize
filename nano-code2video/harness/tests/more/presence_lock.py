# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lock reads `must_see` over the shot (kit/shotcheck.py with kit/presence.py), in Blender on a small scene: a
box under a camera that slides out of the picture and back.

- the box is away at the middle frame and there at the first: the rule holds, and the report says that the middle
  frame hid it (`must_see_over`);
- it is there only inside the window the contract names for it: the rule holds, by a look inside the window;
- a second package that no frame shows: the rule fails, and the report names the frames that were looked at;
- the box is a clear thing (`c2v_clear`), which the count looks through and credits by the share of the picture
  the view passes through it: it gets that credit at the other frames too;
- the box is there at the middle frame: nothing more is looked at and the report has no `must_see_over`.

    python presence_lock.py TREE        exit 0 = pass
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

s = module()
scene(s)
(s.SET / 'region_vane.py').write_text("""
import bpy
def build():
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 60, 0))
    bpy.context.object.name = 'VANE_far'
""")
KEYS = """
import bpy
def apply():
    b = bpy.data.objects['BOX_test']
    b['c2v_clear'] = %d
    for f, x in %r:
        b.location.x = x
        b.keyframe_insert('location', frame=f)
    for fc in b.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'CONSTANT'
"""


def lock(name, keys, must, targets=None, clear=0):
    shot = dict(id='S1', frames=9, size='wide', intent='a box slides away and back', subject=[0, 0, 0], must_see=must)
    if targets:
        shot['targets'] = targets
    for d in (s.HAND, s.SET):
        write(d / 'contracts.json', dict(shots=[shot], resolution=[256, 144], fps=24))
        write(d / 'regions.json', [dict(id='BOX'), dict(id='VANE')])
    m = s.SET / 'shot_s1.py'
    m.write_text(KEYS % (clear, keys) if keys else 'def apply(): pass\n')
    out = execute(s.lock(name, 'S1', [m], 'wide'))
    return lib.read_json(out / 'check/check.json')


away_mid = ((1, 0), (4, 100), (7, 0))                      # in the picture at frames 1-3 and 7-9, away at 4-6
c = lock('S1a', away_mid, ['BOX'])
o = c.get('must_see_over')
assert c['rules']['must_see_ok'] is True and c['must_see']['BOX'] >= .001, c['must_see']
assert o and o['frames'] == [5, 1] and o['of'] == [5, 1, 9] and o['hidden'] == dict(BOX=[5]) and o['not_seen'] == [], o
assert o['at']['BOX'][0] == [5, 0.0] and o['at']['BOX'][1][1] == c['must_see']['BOX']
assert 'must_see_ok' not in c['rules_failed'] and not c['errors'], (c['rules_failed'], c['errors'])
print('away at the middle frame, seen at the first: ok', o['at'])

only_3 = ((1, 100), (3, 0), (4, 100))                      # in the picture at frame 3 alone
c = lock('S1b', only_3, ['BOX'], targets=[dict(part='BOX_test', window=[3, 3])])
o = c['must_see_over']
assert c['rules']['must_see_ok'] is True and o['frames'] == [5, 3] and o['hidden'] == dict(BOX=[5]), o
c = lock('S1c', only_3, ['BOX'])                           # without the window nobody looks at frame 3: not seen, and said so
o = c['must_see_over']
assert c['rules']['must_see_ok'] is False and o['frames'] == [5, 1, 9] and o['not_seen'] == ['BOX'] and c['must_see']['BOX'] == 0, o
print('seen inside the window the contract names: ok')

c = lock('S1d', away_mid, ['BOX', 'VANE'])
o = c['must_see_over']
assert c['rules']['must_see_ok'] is False and 'must_see_ok' in c['rules_failed'], c['rules']
assert o['frames'] == [5, 1, 9] and o['not_seen'] == ['VANE'] and o['hidden'] == dict(BOX=[5], VANE=[5, 1, 9]), o
assert c['must_see']['VANE'] == 0 and c['must_see']['BOX'] >= .001
print('a part no frame shows still fails: ok')

c = lock('S1e', away_mid, ['BOX'], clear=1)
o = c['must_see_over']
assert c['rules']['must_see_ok'] is True and o['frames'] == [5, 1] and o['at']['BOX'][1][1] >= .05, o
print('a clear thing is credited at the other frames too: ok', o['at'])

c = lock('S1f', None, ['BOX'])
assert c['rules']['must_see_ok'] is True and 'must_see_over' not in c and c['must_see']['BOX'] >= .001
print('presence_lock: ok')
