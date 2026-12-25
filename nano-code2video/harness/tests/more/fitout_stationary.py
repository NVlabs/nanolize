# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Region construction may run before the shot applies motion. Do not fake animation on a static mesh."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender, rows

out = blender(r'''
import idpass
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 9
o = bpy.data.objects.new('socket',None)
sc.collection.objects.link(o)
o.location=(.2,0,0)
for i,y in enumerate([-.06,0,.06]):
    parts.cable([(-.2,y,0),(.2,y,0)], follow=o, name='early%d'%i)
o.keyframe_insert('location',frame=1)
o.location.y = .08
o.keyframe_insert('location',frame=9)
sc.frame_set(1)
parts.cable([(-.2,0,0),(.2,0,0)],follow=o,name='late')
moving, counts = idpass.moving(sc,sc.camera,[1,5,9])
print('MOTION', counts['shape'], int('late' in moving), sum(n.startswith('early') for n in moving))
''')
assert rows(out,'MOTION ')[0] == ['1','1','0'], rows(out,'MOTION ')
assert sum(s.startswith('FITOUT WARNING  early') for s in out.splitlines()) == 3
print('fitout_stationary ok')
