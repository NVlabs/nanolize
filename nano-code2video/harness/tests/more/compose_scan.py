# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A clamp in millimetres. Compare the saved assembly with the same assembly after a motion pass."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import blend, root, tree, write  # noqa: E402

out = root / 'out'
out.mkdir()
setup = root / 'clamp.py'
setup.write_text("""
import bpy
from pathlib import Path
from math import radians
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 9
sc.unit_settings.system = 'METRIC'
sc.unit_settings.scale_length = .001
pivot = bpy.data.objects.new('turntable', None)
sc.collection.objects.link(pivot)
pivot.keyframe_insert('rotation_euler', frame=1)
pivot.rotation_euler.z = radians(80)
pivot.keyframe_insert('rotation_euler', frame=9)


def cube(name, x, y=0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=20, location=(x, y, 0))
    ob = bpy.context.object
    ob.name = name
    ob.parent = parent
    return ob


cube('JIG_work', 0, parent=pivot)
jaw = cube('ARM_jaw', 20, parent=pivot)
cube('JIG_stop', 19, 100)
cube('ARM_screw', 0, 100)                       # 1 mm of intended interference
cube('JIG_far', 200, 200)
cube('JIG_hidden', 20, 0).hide_render = True
cube('JIG_old', 2000)
bpy.ops.mesh.primitive_cube_add(size=20, location=(0, 300, 0))
pad = bpy.context.object
pad.name = 'ARM_pad'
cube('JIG_bar', 20, 300)
pad.shape_key_add(name='Basis')
key = pad.shape_key_add(name='pressed')
for p in key.data:
    p.co.x *= 1.5
for f, value in ((1, 0), (5, 0), (6, 1), (7, 0)):
    key.value = value
    key.keyframe_insert('value', frame=f)


def save(name):
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(name + '.blend').resolve()))


save('before')
# The jaw misses only at 4 and penetrates only at 6. A late slip leaves the gap unchanged.
for f in range(1, 10):
    jaw.location.x = {4:23, 6:18}.get(f, 20)
    jaw.location.y = 4 if f == 8 else 0
    jaw.keyframe_insert('location', frame=f)
bpy.data.objects['ARM_screw'].location.x += 2
bpy.data.objects.remove(bpy.data.objects['JIG_old'], do_unlink=True)
cube('JIG_added', 200, 199)
# Move by deformation alone, at a single frame.
pad.data.shape_keys.animation_data_clear()
key.value = 0
for f, value in ((1, 0), (4, 0), (5, 1), (6, 0)):
    key.value = value
    key.keyframe_insert('value', frame=f)
save('after')
bpy.data.objects['JIG_far'].rotation_euler.z = radians(90)
save('spin')
bpy.data.objects['JIG_far'].rotation_euler.z = 0
sc.frame_end = 11
save('longer')
""")
blend(setup)
touch = dict(id='grip', shot='S1', kind='touch', a='ARM_jaw', b='JIG_work', window=[1, 9], gap_mm=0., depth_mm=0.,
             source='rigid flat faces', move_by=[['ARM'], ['JIG']])
slide = dict(touch, id='sliding', kind='slide', slide_mm=3., vertices=[0, 1])
clear = dict(touch, id='stop', a='JIG_stop', b='JIG_far', kind='clear', gap_mm=200., window=[7, 8])
del clear['depth_mm']
lost = dict(touch, id='lost', b='JIG_old', window=[2, 2])
write(out / 'contracts.json', dict(shots=[dict(id='S1', frames=9)], compose=dict(relations=[touch, slide, clear, lost])))


def scan(first, last, after='after', before='before'):
    blend(tree / 'kit/compose_scan.py', 'S1', first, last, after + '.blend', before + '.blend')
    return json.loads((out / 'check/compose.json').read_text())


whole = scan(1, 9)
assert whole['rows'] == scan(1, 5)['rows'] + scan(6, 9)['rows']
assert whole['changed'] == dict(ARM_jaw=['placement'], ARM_pad=['geometry'], ARM_screw=['placement'],
                                JIG_added=['added'], JIG_old=['removed']), whole['changed']
assert set(whole['fingerprints']) == {'JIG_work', 'ARM_jaw', 'JIG_stop', 'ARM_screw', 'JIG_far', 'ARM_pad', 'JIG_bar', 'JIG_added'}
rows = whole['rows']
assert all(r['objects'] == 8 and r['measured'] < 8 and r['skipped']['hidden'] == 1 for r in rows)
assert [r['frame'] for r in rows if r['unobserved']] == [2]
assert rows[3]['relations'][0]['before']['gap_mm'] == rows[5]['relations'][0]['before']['depth_mm'] == 0.
assert abs(rows[3]['relations'][0]['moved']['ARM_jaw'] - 3) < .001
assert not rows[0]['relations'][0]['moved']
failures = [(r['frame'], m['id'], k) for r in rows for m in r['relations'] for k in m['failed']]
assert failures == [(4, 'grip', 'lost_contact'), (4, 'sliding', 'lost_contact'), (6, 'grip', 'penetration'),
                    (6, 'sliding', 'penetration'), (7, 'stop', 'clearance'), (8, 'sliding', 'slide'),
                    (8, 'stop', 'clearance')], failures
crossed = {(r['frame'], *m['pair']): m for r in rows for m in r['crossings']}
new = crossed[6, 'ARM_jaw', 'JIG_work']
deep = crossed[3, 'ARM_screw', 'JIG_stop']
assert new['kind'] == 'new_crossing' and abs(new['depth_mm'] - 2) < .001, new
assert deep['kind'] == 'deeper_crossing' and abs(deep['before_mm'] - 1) < .001 and abs(deep['depth_mm'] - 3) < .001
assert abs(crossed[5, 'ARM_pad', 'JIG_bar']['depth_mm'] - 5) < .001 and (6, 'ARM_pad', 'JIG_bar') not in crossed
assert len(crossed) == 20, crossed
# The centre and occupied volume of a square block need not move when its corners turn.
spin = scan(7, 8, after='spin', before='after')
for frame in spin['rows']:
    measure, = [m for m in frame['relations'] if m['id'] == 'stop']
    assert abs(measure['moved']['JIG_far'] - 20) < .001 and abs(measure['gap_mm'] - measure['before']['gap_mm']) < .001
# Without a further change the report does not charge this merge again. An unresolved finding of
# its parent still has to be heard at lock, even if the shot author changed only the camera.
same = scan(1, 9, before='after')
assert not same['changed'] and not any(r['crossings'] for r in same['rows'])
write(out / 'active.json', [dict(frame=6, pair=new['pair'], baseline_mm=0, deeper_mm=1)])
still = scan(1, 9, before='after')
assert still['rows'][5]['crossings'][0]['worsened'] is False
assert still['rows'][5]['crossings'][0]['deeper_mm'] == 1
cured = scan(1, 9, after='before', before='after')
assert not cured['rows'][5]['crossings'] or all('ARM_jaw' not in c['pair'] for c in cured['rows'][5]['crossings'])
print('9/9 frames, including a lost touch, a single-frame crossing, deformation, relative slip, old interference and a cure')
# A bad reference affects only slip. The same relation must still report its gap and penetration.
write(out / 'contracts.json', dict(shots=[dict(id='S1', frames=9)],
                                   compose=dict(relations=[dict(slide, vertices=[1234, 1])])))
bad = scan(4, 6)
assert all(r['unobserved'][0]['id'] == 'sliding' for r in bad['rows'])
assert [r['relations'][0]['failed'] for r in bad['rows']] == [['lost_contact'], [], ['penetration']]
# A revision can run longer than its source. Measure the new frames without inventing an earlier pose.
write(out / 'contracts.json', dict(shots=[dict(id='S1', frames=11)],
                                   compose=dict(relations=[dict(touch, window=[9, 11])])))
blend(tree / 'kit/compose_scan.py', 'S1', 8, 11, 'longer.blend', 'before.blend', 9)
longer = json.loads((out / 'check/compose.json').read_text())['rows']
assert [r['frame'] for r in longer if r['unobserved']] == [10, 11]
assert [r['frame'] for r in longer if r['relations']] == [9, 10, 11]
assert [r['frame'] for r in longer if r['before_objects']] == [8, 9]
