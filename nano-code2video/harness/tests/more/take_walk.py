# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The walk through every frame of a long take (kit/reel.odd_steps, kit/reel.walk): what the reel's pictures cannot
show, because it falls between them. The subject is a pendulum in front of a camera on a dolly, 240 frames.

1. Without Blender: in the positions of a thing at every frame, one frame that is somewhere else is named a `pop`
   at that frame and the next, and a hole of twelve frames without movement between frames that move a `freeze`
   from its first frame. A pendulum, a thing that starts and stops, a thing that turns round at once, a thing that
   never moves and a path shorter than twelve frames have neither.
2. In Blender, on a scene made here: the walk steps through all 240 frames without a render and follows the camera,
   where it looks, and the shot's own objects. The clean scene has nothing to look at. With the bob elsewhere for
   frame 130 alone and a hole in the camera's dolly from frame 60, both are named by their frame and their object,
   and the weight that never moves is not. A walk that is given no time says how far it came.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import take  # noqa: E402

reel = take.reel

# ---------------------------------------------------------------- 1. the positions alone
swing = [(math.sin(i / 40.0), 0.0, 1.0 - math.cos(i / 40.0)) for i in range(960)]
assert reel.odd_steps(swing) == [] and reel.odd_steps([(0.0, 0.0, 0.0)] * 960) == [] and reel.odd_steps(swing[:8]) == []
hop = list(swing)
hop[499] = (hop[499][0] + 0.5, hop[499][1], hop[499][2])                                   # frame 500 alone is somewhere else
assert [(r['frame'], r['what']) for r in reel.odd_steps(hop)] == [(500, 'pop'), (501, 'pop')], reel.odd_steps(hop)
hole = swing[:300] + [swing[300]] * 12 + swing[312:]                                       # frames 301 to 312 stand still
got = [r for r in reel.odd_steps(hole) if r['what'] == 'freeze']
assert [(r['frame'], r['frames']) for r in got] == [(301, 12)], reel.odd_steps(hole)
rest = [(0.0, 0.0, 0.0)] * 100 + [(0.01 * i, 0.0, 0.0) for i in range(200)] + [(2.0, 0.0, 0.0)] * 100      # starts, moves, stops
assert reel.odd_steps(rest) == [], reel.odd_steps(rest)
hit = [(0.02 * i, 0.0, 0.0) for i in range(100)] + [(2.0 - 0.02 * i, 0.0, 0.0) for i in range(100)]          # turns round at once
assert reel.odd_steps(hit) == [], reel.odd_steps(hit)
jump = [(0.0, 0.0, 0.0)] * 50 + [(3.0, 0.0, 0.0)] * 50                                     # at rest, and elsewhere from frame 51 on
assert [(r['frame'], r['what']) for r in reel.odd_steps(jump)] == [(51, 'pop')], reel.odd_steps(jump)
print('odd_steps: a pop and a freeze are named by their frame; a pendulum, a start, a stop and a turn are not', flush=True)

# ---------------------------------------------------------------- 2. in Blender
SCENE = root / 'pendulum.py'
SCENE.write_text("""
import bpy, json, math, sys
sys.path.insert(0, sys.argv[-1])
import reel
sc = bpy.context.scene
N = 240
sc.frame_start, sc.frame_end = 1, N
bpy.ops.object.camera_add(location=(-2, -12, 2), rotation=(math.radians(85), 0, 0))
cam = bpy.context.object
cam.name = 'CAM_S1'
sc.camera = cam
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3)
bob = bpy.context.object
bob.name = 'S1_bob'
bpy.ops.mesh.primitive_cube_add(size=0.5, location=(3, 0, 0))
bpy.context.object.name = 'S1_weight'               # never moves


def key(faults):
    for o in (cam, bob):
        o.animation_data_clear()
    for f in range(1, N + 1):
        a = 0.6 * math.cos(f / 12.0)
        bob.location = (4 * math.sin(a) + (3.0 if 'pop' in faults and f == 130 else 0.0), 0, 4 - 4 * math.cos(a))
        bob.keyframe_insert('location', frame=f)
        g = 60 if 'freeze' in faults and 60 <= f < 72 else f        # the dolly has a hole of twelve frames
        cam.location = (-2 + g / 60.0, -12, 2)
        cam.keyframe_insert('location', frame=f)


con = dict(fps=24, resolution=[256, 144], take={'from': 24},
           shots=[dict(id='S1', frames=N, size='wide', targets=[dict(part='S1_bob', what='the bob', window=[100, 140])])])
for name, faults, seconds in (('clean', (), 90.0), ('faults', ('pop', 'freeze'), 90.0), ('short', (), 0.0)):
    key(faults)
    R = {'take': {}}
    reel.walk(R, reel.plan(N, con, 'S1'), sc, con, 'S1', seconds)
    print('WALK %s %s' % (name, json.dumps(R['take']['walk'])))
""")
said = blend(SCENE, kit())
got = {x.split(' ', 2)[1]: json.loads(x.split(' ', 2)[2]) for x in said.splitlines() if x.startswith('WALK ')}
assert sorted(got) == ['clean', 'faults', 'short'], said[-2500:]
clean, faults, short = got['clean'], got['faults'], got['short']
assert clean['frames'] == clean['of'] == 240 and clean['found'] == [] and clean['more'] == 0 and sorted(clean['things']) == ['S1_bob', 'S1_weight'], clean
found = {(r['thing'], r['frame'], r['what']) for r in faults['found']}
assert {('S1_bob', 130, 'pop'), ('S1_bob', 131, 'pop'), ('the camera', 60, 'freeze'), ("the camera's aim", 60, 'freeze')} <= found, faults
assert not [r for r in faults['found'] if r['thing'] == 'S1_weight'] and faults['frames'] == 240, faults
assert all(r['frame'] in (60, 72, 130, 131) for r in faults['found']), faults['found']
assert short['frames'] < 240 and short['of'] == 240, short
assert 'TAKE WALK: 240 of 240 frames' in said and 'frame 130 S1_bob pop' in said, said[-2500:]
print('the walk of a pendulum shot: clean %.1f s for 240 frames, nothing found; with faults:' % clean['seconds'],
      sorted(found), flush=True)
print('take_walk ok')
