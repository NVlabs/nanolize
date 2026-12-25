# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure a tap on a table. The no-render checks agree with the lock, including a missed subject.
The four rules about rendered frames get no verdict and the lock's evidence stays untouched."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import blend, kit, lib, module, scene, write

s = module()
shots = scene(s)
out = s.SET
(out / 'shot_s1.py').write_text('''
import bpy
def apply():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -.5))
    bpy.context.object.scale = (2, 2, .2)
    block = bpy.data.objects['BOX_test']
    for f, h in ((1, .5), (5, 0), (9, .5)):
        block.location.z = h
        block.keyframe_insert('location', frame=f)
''')
blend(out / 'build.py', '--shot', 'S1', '--save')
saved, ck = out / 'scene_s1.blend', out / 'check'
original = saved.read_bytes()
result = out / 'preview/rules.json'
args = (kit() / 'shotcheck.py', 'S1', 5, 256, 144, 'wide')
blend(*args, '--rules', src=saved)
rep = lib.read_json(result)
assert not rep['rules_failed'] and rep['rules']['something_moves_ok']
assert not ck.exists() and not list((out / 'preview').glob('*.png'))
assert saved.read_bytes() == original
shots[0]['subject'] = [100, 0, 0]
write(out / 'contracts.json', dict(shots=shots, fps=24, resolution=[256, 144]))
blend(*args, '--rules', ok=False, src=saved)
rep = lib.read_json(result)
assert rep['rules_failed'] == ['subject_in_frame_ok'], rep
assert saved.read_bytes() == original
result.unlink()
blend(*args, 2, src=saved)
full = lib.read_json(ck / 'check.json')
assert not result.exists() and 'unmeasured' not in full
assert full['rules'] == {**rep['rules'], **{k: full['rules'][k] for k in rep['unmeasured']}}
assert set(rep['unmeasured']) == {'time_ok', 'not_black', 'must_see_ok', 'motion_ok'}
assert not rep['rules'].keys() & set(rep['unmeasured'])
assert rep['camera_path'] == full['camera_path']
print('handin_rules ok')
