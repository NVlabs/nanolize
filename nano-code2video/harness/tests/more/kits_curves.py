# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The kit's motion helpers on datablocks that share one action (kit/craft.py, kit/sim.py).

In Blender 4.4 and later an object and its data, or a material and its node tree, can get one action with a slot
each when both are keyed; `action.fcurves` is then the curves of the first slot only. A helper that read curves
that way did not find the curve it had just made on the second datablock: `flicker` on a lamp that moves failed,
`drift` left its curve without the endless extrapolation.

In Blender, on a CPU: a lamp whose object is keyed first gets `flicker` and `drift` on its data; a camera whose
data is keyed first gets `sway` on the object; a material that is keyed first gets `flicker_socket` and `drift`
in its node tree; an object gets the simulation kit's noise and drift on itself after its data was keyed. Every
curve is found, carries what the helper puts on it, and the value moves when the scene is evaluated. The test
says whether the actions were shared in this Blender, so that a pass on a build that keeps them apart is not
read as a pass of the shared case."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'curves.py'
MAKE.write_text(r'''
import bpy, sys, json
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import craft, sim
s = bpy.context.scene
out = {}


def shared(x, y):
    ax, ay = x.animation_data, y.animation_data
    return bool(ax and ay and ax.action is not None and ax.action == ay.action)


def noise(fc):
    return fc is not None and any(m.type == 'NOISE' for m in fc.modifiers)


def values(get, frames=(1, 7, 19, 43, 90, 180)):
    got = []
    for f in frames:
        s.frame_set(f)
        got.append(round(float(get()), 6))
    return got


# a lamp that moves, then flickers and drifts in its data
ld = bpy.data.lights.new('L', 'POINT'); ld.energy = 100.0
lamp = bpy.data.objects.new('L', ld); s.collection.objects.link(lamp)
lamp.keyframe_insert('location', frame=1)
lamp.location.x = 2.0
lamp.keyframe_insert('location', frame=50)
fc = craft.flicker(lamp, amount=.5, frames_per_change=4.0, seed=3)
craft.drift(ld, 'shadow_soft_size', None, 0.01)
dc = craft._fcurve(ld, 'shadow_soft_size', None)
out['lamp'] = dict(shared=shared(lamp, ld), noise=noise(fc), path=fc.data_path if fc else None,
                   drift=bool(dc is not None and dc.extrapolation == 'LINEAR'),
                   own=sorted({c.data_path for c in craft.curves(lamp)}), data=sorted({c.data_path for c in craft.curves(ld)}))

# a camera whose lens is keyed, then the object sways
cd = bpy.data.cameras.new('C')
cam = bpy.data.objects.new('C', cd); s.collection.objects.link(cam)
cd.keyframe_insert('lens', frame=1)
cd.lens = 80.0
cd.keyframe_insert('lens', frame=60)
fc = craft.sway(cam, 'rotation_euler', 0, amplitude=.2, frames_per_swing=9.0, seed=5)
out['cam'] = dict(shared=shared(cam, cd), noise=noise(fc), path=fc.data_path if fc else None,
                  own=sorted({c.data_path for c in craft.curves(cam)}), data=sorted({c.data_path for c in craft.curves(cd)}))

# a material that is keyed, then a socket of its node tree flickers and another drifts
mat = bpy.data.materials.new('M'); mat.use_nodes = True
mat.keyframe_insert('diffuse_color', frame=1)
p = craft.principled(mat)
p.inputs['Emission Strength'].default_value = 2.0
fc = craft.flicker_socket(mat.node_tree, p.inputs['Emission Strength'], .5, frames_per_change=4.0, seed=2)
n0 = len(craft.curves(mat.node_tree))
craft.drift(p.inputs['Roughness'], 'default_value', None, 0.001)
new = craft.curves(mat.node_tree)[n0:]
out['mat'] = dict(shared=shared(mat, mat.node_tree), noise=noise(fc), path=fc.data_path if fc else None,
                  socket=bool(fc is not None and 'Emission Strength' in fc.data_path or (fc is not None and fc.data_path.endswith('default_value'))),
                  drift=bool(len(new) == 1 and new[0].extrapolation == 'LINEAR'))

# the simulation kit's own helpers on an object whose data was keyed first
ld2 = bpy.data.lights.new('L2', 'POINT'); ld2.energy = 50.0
lamp2 = bpy.data.objects.new('L2', ld2); s.collection.objects.link(lamp2)
ld2.keyframe_insert('energy', frame=1)
fc = sim._noise_fc(lamp2, 'rotation_euler', 1, .3, 8.0, 4)
sim._drift(lamp2, 'location', 2, 0.05)
zc = [c for c in sim._fcurves(lamp2) if c.data_path == 'location' and c.array_index == 2]
out['sim'] = dict(shared=shared(lamp2, ld2), noise=noise(fc), path=fc.data_path if fc else None,
                  drift=bool(len(zc) == 1 and zc[0].extrapolation == 'LINEAR'))

bpy.context.view_layer.update()
out['moves'] = dict(energy=values(lambda: lamp.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.energy),
                    soft=values(lambda: lamp.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.shadow_soft_size),
                    sway=values(lambda: cam.evaluated_get(bpy.context.evaluated_depsgraph_get()).rotation_euler[0]),
                    lamp2=values(lambda: lamp2.evaluated_get(bpy.context.evaluated_depsgraph_get()).rotation_euler[1]),
                    rise=values(lambda: lamp2.evaluated_get(bpy.context.evaluated_depsgraph_get()).location[2]))
out['version'] = list(bpy.app.version)
json.dump(out, open(a[1], 'w'))
print('CURVES MADE')
''')
log = blend(MAKE, tree / 'kit', root / 'curves.json')
assert 'CURVES MADE' in log, log[-2000:]
E = json.loads((root / 'curves.json').read_text())
for key, path in (('lamp', 'energy'), ('cam', 'rotation_euler'), ('sim', 'rotation_euler')):
    assert E[key]['noise'] and E[key]['path'] == path, (key, E[key])
assert E['lamp']['drift'] and 'shadow_soft_size' in E['lamp']['data'] and 'location' in E['lamp']['own'], E['lamp']
assert 'energy' not in E['lamp']['own'] and 'location' not in E['lamp']['data'], ('each datablock reads its own curves', E['lamp'])
assert 'lens' in E['cam']['data'] and 'lens' not in E['cam']['own'] and 'rotation_euler' in E['cam']['own'], E['cam']
assert E['mat']['noise'] and E['mat']['socket'] and E['mat']['drift'], E['mat']
assert E['sim']['drift'], E['sim']
m = E['moves']
assert len(set(m['energy'])) >= 5 and len(set(m['sway'])) >= 5 and len(set(m['lamp2'])) >= 5, ('the noise is evaluated', m)
assert m['soft'][-1] > m['soft'][0] + 1.5 and m['rise'][-1] > m['rise'][0] + 8, ('a drift goes on past its two keys', m)
shared = {k: E[k]['shared'] for k in ('lamp', 'cam', 'mat', 'sim')}
print('Blender %s; one action for both datablocks: %s' % ('.'.join(map(str, E['version'])), shared), flush=True)
if E['version'][:2] >= [4, 4]:
    assert shared['lamp'] and shared['cam'] and shared['sim'], ('this Blender was expected to share the action of an object and its data', shared)
print('PASS')
