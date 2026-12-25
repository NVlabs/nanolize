# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The Blender side of cam_samples.py: a camera on a rail that winds through a workshop, and what kit/build.py
reports of its path (the functions' own source is run; build.py itself would start a build).

    blender -b --factory-startup -P _cam_samples_blend.py -- TREE OUT
"""
import ast
import importlib
import importlib.util
import inspect
import json
import math
import os
import sys
from pathlib import Path

import bpy

tree, out = Path(sys.argv[-2]), Path(sys.argv[-1])
src = (tree / 'kit' / 'build.py').read_text().replace('/home/c2v/kit', str(tree / 'kit'))
fns = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ('cam_frames', 'cam_path', 'find', 'load_json')]
ns = dict(bpy=bpy, os=os, json=json, importlib=importlib, HERE=str(out), LIVE=str(out / 'live'))
exec(compile(ast.Module(body=fns, type_ignores=[]), 'build.py', 'exec'), ns)

N = 960                                             # forty seconds
sc = bpy.context.scene
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam)
sc.camera = cam


def place(f):
    """30 m along the hall, swinging 8 m to either side three times; at the first, the middle and the last frame
    the rail is on the hall's axis."""
    t = (f - 1) / (N - 1)
    return (30 * t, 8 * math.sin(6 * math.pi * t), 2.0)


for f in range(1, N + 1):
    cam.location = place(f)
    cam.keyframe_insert('location', frame=f)
res, path = {}, ns['cam_path']
two = len(inspect.signature(path).parameters)        # the tree before the repair knew one path, of three frames
for name, n, take in (('long', N, True), ('short', 120, True), ('plain', N, False)):
    sc.frame_start, sc.frame_end = 1, n
    con = dict(shots=[dict(id='S1', frames=n)])
    if take:
        con['take'] = {'from': 240}
    (out / 'contracts.json').write_text(json.dumps(con))
    res[name] = dict(view=path(True) if two else path(), author=path(False) if two else path())
res['every'] = [[round(x, 3) for x in place(f)] for f in range(1, N + 1)]
(out / 'paths.json').write_text(json.dumps(res))
print('CAM SAMPLES BLEND OK')
