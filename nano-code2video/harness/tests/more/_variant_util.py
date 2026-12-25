# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by the tests of the variant package: Blender with room for a small scene, and a look inside a saved file."""
import json
import shutil
import subprocess
from pathlib import Path

INSPECT = r'''
import bpy, json, sys
sc = bpy.context.scene


def curves(owner):
    ad = owner.animation_data if owner else None
    if not ad or not ad.action:
        return []
    act, fcs = ad.action, []
    if hasattr(act, 'layers') and getattr(ad, 'action_slot', None) is not None:
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if bag:
                    fcs += list(bag.fcurves)
    else:
        fcs = list(act.fcurves)
    return sorted([fc.data_path, fc.array_index, [list(k.co) for k in fc.keyframe_points]] for fc in fcs)


def fed_by_view(mat):
    if mat is None or not mat.use_nodes:
        return False
    outs = [n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.target in ('ALL', 'CYCLES')]
    return bool(outs) and all(o.inputs['Surface'].is_linked and o.inputs['Surface'].links[0].from_node.type == 'GROUP'
                              and o.inputs['Surface'].links[0].from_node.node_tree.name.startswith('MV_') for o in outs)


# what the renderer draws, asked of the evaluated scene and not of the scene's own list: a copy made by an instance too
seen = {i.object.original.name: i.object.original for i in bpy.context.evaluated_depsgraph_get().object_instances
        if i.object.type in ('MESH', 'CURVE', 'CURVES', 'SURFACE', 'META', 'FONT')}
seen = [seen[n] for n in sorted(seen)]
out = dict(range=[sc.frame_start, sc.frame_end], camera=sc.camera.name, camera_curves=curves(sc.camera), lens_curves=curves(sc.camera.data),
           curves={ob.name: curves(ob) for ob in bpy.data.objects if ob.animation_data},
           verts={ob.name: len(ob.data.vertices) for ob in bpy.data.objects if ob.type == 'MESH'},
           modifiers={ob.name: [m.type for m in ob.modifiers] for ob in bpy.data.objects if ob.modifiers},
           slots={ob.name: [s.material.name if s.material else None for s in ob.material_slots] for ob in seen},
           bare=sorted(ob.name for ob in sc.objects if ob.type in ('MESH', 'CURVE', 'CURVES', 'SURFACE', 'META', 'FONT')
                       and (len(ob.material_slots) == 0 or any(s.material is None for s in ob.material_slots))),
           view={ob.name: all(fed_by_view(s.material) for s in ob.material_slots) and len(ob.material_slots) > 0 for ob in seen},
           kinds={m.name: m.get('MV_kind') for m in bpy.data.materials}, accent=sorted(ob.name for ob in bpy.data.objects if ob.get('mv_accent')),
           render=dict(engine=sc.render.engine, samples=sc.cycles.samples, blur=sc.render.use_motion_blur, dof=sc.camera.data.dof.use_dof,
                       view=sc.view_settings.view_transform, size=[sc.render.resolution_x, sc.render.resolution_y],
                       bounces=sc.cycles.max_bounces, compositing=sc.render.use_compositing, world=sc.world.name if sc.world else None),
           settings=sc.get('c2v_settings'))
json.dump(out, open(sys.argv[sys.argv.index('--') + 1], 'w'))
'''


def kit_sets(kit):
    """Make kit/sets/ of a test's copy of the kit run that copy: fixture.kit() puts the copy's path into the files
    at its top only. Returns the kit. (A tree without kit/sets/ is left as it is.)"""
    for p in (Path(kit) / 'sets').glob('*.py'):
        text = p.read_text()
        if '/home/c2v/kit' in text:
            p.write_text(text.replace('/home/c2v/kit', str(kit)))
    return kit


def give_settings(out, kit):
    """Put the two given files of a scene with settings into `out`, as the scheduler does (variant.given), from the
    test's copy of the kit: its build script runs that copy's build.py. (A tree without kit/sets/ keeps the build
    script it has.)"""
    kit_sets(kit)
    for name in ('build.py', 'settings.py'):
        if (Path(kit) / 'sets' / name).is_file():
            shutil.copyfile(Path(kit) / 'sets' / name, Path(out) / name)


def blender(*args, ok=True, cwd=None, timeout=600):
    """Run Blender in the background on the CPU; returns its output. `ok`: must it succeed (True), fail (False), either (None)."""
    p = subprocess.run(['blender', '-b', '-t', '4', '--python-exit-code', '1'] + [str(a) for a in args], cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=timeout)
    assert ok is None or (p.returncode == 0) == ok, p.stdout[-3000:]
    return p.stdout


def inspect(blend, folder):
    """What a saved shot file holds, as far as the tests ask."""
    script, out = folder / '_inspect.py', folder / ('_inspect_%s.json' % abs(hash(str(blend))))
    script.write_text(INSPECT)
    blender('--disable-autoexec', blend, '-P', script, '--', out)
    return json.loads(out.read_text())
