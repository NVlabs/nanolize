# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proposed camera follows a shuttle across a loom. It crosses the centre on each of the three ordinary
proofs. Its two turns, where the camera is far outside the box of those three places, are on the long take's
grid. Build the proposal, elect it, then have Blender check the actual saved file. No sessions or GPU."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

s = module()
shots = scene(s)
shots[0].update(frames=12)
con = dict(shots=shots, take={'from': 12}, fps=24, resolution=[256, 144])
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
with (s.SET / 'base.py').open('a') as fp:
    fp.write('    sc.frame_end = 12\n')

d = s.S / 'c1/work/out'
shutil.copytree(s.SET, d)
(d / 'cams.py').write_text("""
import bpy
def apply(shots=None):
    for f, x in [(1, 0), (3, 4), (6, 0), (9, -4), (12, 0)]:
        for name in ('CAM_S1', 'BOX_test'):
            ob = bpy.data.objects[name]
            ob.location.x = x
            ob.keyframe_insert('location', frame=f)
""")
# Before a take is declared, the proposals still use the ordinary three frames.
write(d / 'contracts.json', dict(con, take=None))
blend(d / 'build.py', '--shot', 'S1', '--no-shot')
path = lib.read_json(d / 'preview/build_report.json')['shots'][0]['path']
assert [r['frame'] for r in path] == [1, 6, 12], path

write(d / 'contracts.json', con)
blend(d / 'build.py', '--shot', 'S1', '--no-shot')
rep = lib.read_json(d / 'preview/build_report.json')
assert s.use_cams(dict(S1='c1'), dict(c1=rep)) == ['c1']
blend(s.SET / 'build.py', '--shot', 'S1', '--save')
blend(kit() / 'shotcheck.py', 'S1', 5, 256, 144, 'wide', 2, src=s.SET / 'scene_s1.blend')
chk = lib.read_json(s.SET / 'check/check.json')
path = rep['shots'][0]['path']
sample = [r['frame'] for r in path]
checked = [r['frame'] for r in chk['camera_path']]
assert checked == [1, 3, 6, 9, 12]
assert chk['rules']['camera_zone_ok'] and sample == checked, ('proposal', sample, 'lock', checked, 'in zone', chk['rules']['camera_zone_ok'])
zone = lib.read_json(s.HAND / 'contracts.json')['shots'][0]['camera_zone']
assert zone == [[-5, -1, 4], [5, 1, 6]], zone
# A static subject is a real restriction. It leaves the frame at the turns.
assert not chk['rules']['subject_in_frame_ok']
print('proposal and lock agree at', sample, 'zone', zone)
