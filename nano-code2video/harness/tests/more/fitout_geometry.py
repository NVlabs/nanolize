# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure the built surfaces and assemblies, including the placement examples on the card."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender, tree

out = blender(r'''
failures = []
def check(ok, message):
    if not ok:
        failures.append(message)

for section in ('round', 'square'):
    for v in [(.3, .1, 0), (.4, .2, 0), (.4, .4, 0), (0, 0, .2)]:
        axis = np.array(v) / np.linalg.norm(v)
        tube = parts.tube_frame([(0, 0, 0), v], [(0, 1)], section=section, caps='open')
        z = co(tube) @ axis
        check(abs(z.max() - np.linalg.norm(v)) < 1e-6 and abs(z.min()) < 1e-6, 'missing tube %s %s' % (section, v))
        check(any(np.ptp(z[list(f.vertices)]) > .9*np.linalg.norm(v) for f in tube.data.polygons), 'missing wall')

tube = parts.tube_frame([(0,0,0), (0,.3,0)], [(0,1)])
tube.location.x = 1
check(np.allclose(parts.on_tube(tube, (1,.1,0))[0], (1,.1,0)), 'on_tube stale matrix')
try:
    side = parts.on_frame(tube, [(1,.1,0)])[0]['normal']
    check(np.linalg.norm(side) > .99 and abs(side[1]) < 1e-6, 'on_frame zero side')
except ValueError:
    pass

for part in (parts.plate((.2, .1), turn=90), parts.stock('handle', turn=90)):
    co(part)
    check((part.matrix_world.to_3x3() @ Vector((1, 0, 0))).y > .99999, 'turn in degrees ' + part.name)
plate = parts.plate((.2, .1), holes=[(0, 0, .0065)])
v = co(plate)
check(np.allclose(np.ptp(v, axis=0), (.2, .1, .003), atol=1e-6), 'plate external size')
check(abs(np.linalg.norm(v[:, :2], axis=1).min() - .00325) < 1e-6, 'hole bore')
clamp = parts.tube_clamp((0, 0, 0), (1, 0, 0), up=(0, 0, 1))
bpy.context.view_layer.update()
for bolt in clamp.children:
    check((bolt.matrix_world.to_3x3() @ Vector((0, 0, 1))).z > .9999, 'tilted clamp bolt')

panel = parts.plate((.4, .3), .005)
kwargs = dict(size='M6', length=.02, head='hex', nut='plain', washers=True, grip=.005, seat_mm=0, tilt_deg=0)
row = parts.fasten(panel, 'corners', **kwargs)
ins = [(len(i.object.data.loop_triangles), i.matrix_world.translation.z)
       for i in bpy.context.evaluated_depsgraph_get().object_instances if i.is_instance and i.parent and i.parent.original == row]
check(sum(n for n, z in ins) == row['fit_tris'] and len(ins) == 16, 'missing nuts and washers on instances')
check(sum(abs(z - .0041) < 1e-6 for n, z in ins) == 4, 'washer spacing on instances')
copies = parts.fasten(panel, 'corners', instances=False, **kwargs)
bpy.context.view_layer.update()
check(len(copies) == 4 and all(len(o.children) == 3 and abs(o.matrix_world.translation.z - .0041) < 1e-6 for o in copies), 'copies lost hardware')
prev = set(bpy.context.scene.objects)
empty = parts.fasten(panel, 'corners', instances=False, missing=1)
check(not empty and not [o for o in set(bpy.context.scene.objects)-prev if not o.hide_render], 'orphan bolt')

def webbing(tail):
    bk = parts.buckle('cam', at=(1, 0, .3))                           # its own buckle each time: a buckle's slot is taken once
    return parts.strap([((.7, 0, 0), (0, 0, 1))], color='blue', ends=('bracket', bk), tail=tail)
a = webbing(.1)
b = webbing(.1)
check(a['fit_path'] == b['fit_path'], 'placement depended on a pending scene update')
try:
    check(webbing(0)['fit_length'] < b['fit_length'], 'tail still present')
except ValueError:
    failures.append('zero tail raised')
a, b = parts.tie((0,0,0)), parts.tie((1,0,0))
check(a.data == b.data, 'identical ties not shared')
h = parts.hose([(0,0,0),(.4,0,0)], cover='braid', ends=('fitting', 'nut'), nut='brass')
check('FIT_brass' in h.data.materials, 'nut material overridden')
# a region's collection and prefix reach everything a call adds, clips, bolts and instance sources too
prev = set(bpy.data.objects)
coll = bpy.data.collections.new('zz')
bpy.context.scene.collection.children.link(coll)
parts.COLLECTION, parts.NAMES = coll, 'zz_'
parts.cable([(0, 3, .006), via('p', (.2, 3, 0)), (.4, 3, .006)], ends=('plug', None), name='lead')
parts.fasten(parts.plate((.2, .1), at=(0, 4, 0)), 'corners', size='M5', nut='plain', washers=True, grip=.003)
parts.strap([((0, 5, 0), (0, 0, 1)), ((.3, 5, 0), (0, 0, 1))], color='red', ends=('sewn', 'cut'))
parts.stock('extinguisher', at=(0, 6, 0))
parts.padding([(0, 7, 0), (0, 7, .3)], .038, ties=3)
new = set(bpy.data.objects) - prev
parts.COLLECTION, parts.NAMES = None, ''
stray = sorted(o.name for o in new if not o.name.startswith('zz_') or tuple(o.users_collection) != (coll,))
check(len(new) > 8 and not stray, 'outside the region\'s collection or prefix: %s' % stray)
assert not failures, failures
print('FIT_GEOMETRY_OK')
''')
assert 'FIT_GEOMETRY_OK' in out
# Bind the card's example as the interpreter does.
import ast
import re
card = (tree / 'kit/cards/fitout.md').read_text()
call = ast.parse(re.search(r'`(parts\.strap\(.*?\))`', card).group(1), mode='eval').body
assert len(call.args) == 2 and 'color' in [k.arg for k in call.keywords]
print('fitout_geometry ok')
