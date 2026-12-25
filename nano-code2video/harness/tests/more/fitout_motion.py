# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Check the cable and fitting in target coordinates, in the saved file with auto-execution off."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender, work, rows

blend = work / 'moving.blend'
out = blender(r'''
sc = bpy.context.scene
sc.render.fps = 30
sc.frame_start, sc.frame_end = 1, 8
x = (.4, 0, .3)
for name in ('roll', 'slide'):
    o = bpy.data.objects.new(name, None)
    sc.collection.objects.link(o)
    for f, y in ((1,0), (3,.08), (5,0), (7,.05), (8,0)):
        o.location = (.4, y if name == 'slide' else 0, .3)
        o.rotation_euler.x = (f - 1) * math.pi / 14 if name == 'roll' else 0
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_euler', frame=f)
    sc.frame_set(1)
    if name == 'roll':
        parts.cable([(0,0,.3), x], ends=(None,'plug'), slack=.08, follow=o, name='plug')
    else:
        parts.cable([(0,0,.306), via('p', x)], slack=.08, follow=o, name='clipped')
        parts.cable([(0,0,.3), x], slack=.08, follow=o, every=4, name='sparse')
        parts.cable([(0,0,.3), x], slack=.08, follow=o, lag=3, name='lagged')
sc.frame_set(1, subframe=.375)
parts.cable([(0,0,.3), x], slack=.08, follow=o, frames=(1,2), name='time')
print('TIME', sc.frame_current, sc.frame_subframe)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
''', blend)

check = blender(r'''
sc, obs = bpy.context.scene, bpy.data.objects
assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
plug, clipped, sparse = (obs[k] for k in ('plug', 'clipped', 'sparse'))
print('ANCHOR', np.linalg.norm(json.loads(plug['fit_follow'])['end']))
# Inspect the plug body only, excluding all cable vertices.
idx = sorted({i for face in plug.data.polygons if plug.data.materials[face.material_index]['fit_kind']=='plastic' for i in face.vertices})
assert idx
for f in range(1,9):
    sc.frame_set(f)
    inverse = np.array(obs['roll'].matrix_world.inverted())
    box = co(plug)[idx] @ inverse[:3,:3].T + inverse[:3,3]
    if f == 1:
        first = box
    # A round 6 mm cable has eight vertices and a repeated UV seam per ring.
    def rings(line):
        n = len(json.loads(line['fit_path']))
        return co(line)[:9*n].reshape(n,9,3)[:,:8].mean(1)
    clip = clipped.children[0]
    bore = np.array(clip.matrix_world @ Vector((0,0,.006)))
    place = np.array(obs['slide'].matrix_world.translation)
    print('GAPS', f, np.max(np.abs(box-first)), np.linalg.norm(bore-rings(clipped)[-2]), np.linalg.norm(rings(sparse)[-1]-place))
''', src=blend)
gaps = rows(check, 'GAPS ')
assert len(gaps) == 8
worst = [max(float(r[k]) for r in gaps) for k in (1, 2, 3)]
time = rows(out, 'TIME ')[0]
assert time == ['1', '0.375'] and max(worst) < .00001, (time, worst)
assert float(rows(check, 'ANCHOR ')[0][0]) < .00001
assert 'FITOUT WARNING  lagged last span' in out
print('fitout_motion ok', worst)
