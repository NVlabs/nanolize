# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Counts what the set contains, per package:  blender -b --disable-autoexec out/scene.blend -P ~/kit/setstats.py
Writes out/setstats.json. A thing belongs to the package whose id its name starts with."""
import json
import os
from pathlib import Path

import bpy

OUT = Path(bpy.data.filepath).parent
PKG = [str(r['id']).upper() for r in json.loads((OUT / 'regions.json').read_text())]


def owner(name):
    u = name.upper()
    for k in PKG:
        if u.startswith(k + '_'):
            return k
    return 'other'


S = {k: dict(objects=0, mesh_objects=0, lights=0, instances=0, triangles=0, meshes=set(), materials=set(), animated=0)
     for k in PKG + ['other']}
sc = bpy.context.scene
for o in sc.objects:
    if o.hide_render:
        continue
    s = S[owner(o.name)]
    s['objects'] += 1
    s['mesh_objects'] += o.type == 'MESH'
    s['lights'] += o.type == 'LIGHT'
    s['animated'] += bool(o.animation_data and o.animation_data.action)
    for sl in o.material_slots:
        if sl.material:
            s['materials'].add(sl.material.name)
tri = {}
dg = bpy.context.evaluated_depsgraph_get()
for inst in dg.object_instances:
    ob = inst.object
    if ob.type != 'MESH' or ob.data is None:
        continue
    key = ob.data.as_pointer()
    if key not in tri:
        ob.data.calc_loop_triangles()
        tri[key] = len(ob.data.loop_triangles)
    name = inst.parent.name if inst.is_instance and inst.parent else ob.name
    s = S[owner(name)]
    s['instances'] += 1
    s['triangles'] += tri[key]
    s['meshes'].add(key)
res = {}
for k, s in S.items():
    res[k] = dict(objects=s['objects'], mesh_objects=s['mesh_objects'], lights=s['lights'], instances=s['instances'],
                  triangles=s['triangles'], distinct_meshes=len(s['meshes']), materials=len(s['materials']), animated=s['animated'])
tot = {f: sum(v[f] for v in res.values()) for f in ('objects', 'mesh_objects', 'lights', 'instances', 'triangles', 'animated')}
tot['blend_mb'] = round(os.path.getsize(bpy.data.filepath) / 1e6, 1)
(OUT / 'setstats.json').write_text(json.dumps(dict(packages=res, total=tot), indent=1))
print('SETSTATS', tot)
