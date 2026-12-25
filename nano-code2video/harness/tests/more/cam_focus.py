# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A fixed lens cannot pull focus between lock samples. Counting gain keys misses muted curves."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *

p = root / 'focus.py'
p.write_text("""
import bpy, sys
sys.path.insert(0, %r)
import camlike as cl
sc = bpy.context.scene
sc.frame_end = 9
cam = sc.camera
shot = dict(camera_kind='action')
cl.apply(sc, cam, 'action')
cl.expose(sc, wanted={1: 2., 2: -2.})
assert cl.check(sc, cam, shot)['ok']
d = cam.data.dof
keep = d.focus_distance
for f in range(1, 10):
    d.focus_distance = keep if f in (1, 5, 9) else .025
    d.keyframe_insert('focus_distance', frame=f)
sc.frame_set(9)
assert abs(d.focus_distance - keep) < 1e-5
assert not cl.check(sc, cam, shot)['ok'], 'unseen focus pull'
cam.data.animation_data_clear()
assert cl.check(sc, cam, shot)['ok']
for curve in cl._fcurves(sc.node_tree):
    if 'lens_cam_gain' in curve.data_path:
        curve.mute = True
assert len(cl.keyed(sc)) == 9
assert not cl.check(sc, cam, shot)['ok'], 'muted gain curve'
""" % str(kit()))
blend(p)
print('fixed focus and active gain passed')
