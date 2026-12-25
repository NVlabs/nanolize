# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One small preview plus contract shutter and exposure checks on synthetic light."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *

s = module()
row = dict(scene(s)[0], camera_kind='action', lens_mm=16, shutter=.5, protect=['aperture'])
con = dict(shots=[row], fps=24, resolution=[256, 144], preview_children=1)
write(s.SET / 'contracts.json', con)
p = root / 'timing.py'
p.write_text("""
import bpy, sys, numpy as np
sys.path.insert(0, %r)
import camlike as cl
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_end = 960
sys.argv.append('--save')
con = %r
for pulse in (True, False):
    def light(scene, frame, path):
        bright = 10 <= frame <= 35 if pulse else frame >= 41
        return np.full((2, 2, 3), 1.44 if bright else .0225)
    cl._small_render = light
    cl.apply(sc, light='day', roll=True)
    record = cl.from_contract(sc, con, 'S1')
    stops = dict(cl.keyed(sc))
    assert len(stops) == 960 and 1 in stops and 960 in stops
    if pulse:
        assert min(stops.values()) < 0, 'entire light interval missed'
    else:
        assert stops[1] == stops[40] == stops[41] == 3 and stops[960] < -2.8
    line = sc.cycles.rolling_shutter_duration
    assert abs((1-line) * sc.render.motion_blur_shutter * 1000 / 24 - 16) < .01
    assert record['shutter']['shutter'] == sc.render.motion_blur_shutter == .5
    assert record['roll']['readout_ms'] == 16
""" % (str(kit()), con))
blend(p)
blend(s.SET / 'build.py', '--preview', '--width', 128, '--samples', 1, '--save')
p.write_text("import bpy\nc = bpy.context.scene.camera.data\nassert c.type == 'PANO' and c.lens == 16")
blend(p, src=s.SET / 'scene_s1.blend')
print('camera time and preview passed')
