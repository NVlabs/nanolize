# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A visible instance of a hidden pattern changes in one version. Compare the sweep to all pairs."""
from _body_util import blender

print(blender(r'''
from compose_scan import Part, compare, neighbours
from fitout import parts
from types import SimpleNamespace
from itertools import combinations

rng = np.random.default_rng(890)
for n in [0, 1, 2, 10, 100]:
    low = rng.uniform(-1, 1, (n, 3))
    high = low + rng.uniform(0, 1, (n, 3))
    bounds, objects = {}, {}
    corners = np.array([[x, y, z, 1] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
    for i, (a, b) in enumerate(zip(low, high)):
        # Rotations, shears, reflections and nonuniform scales. Compare to all eight transformed corners.
        mat = Matrix.Identity(4)
        mat.translation = a
        for j in range(3):
            mat[j][:3] = rng.uniform(-1, 1, 3) * (b - a)
        shape = SimpleNamespace(centre=np.zeros(3), extent=np.ones(3), shape=b'pattern')
        objects[str(i)] = Part(shape, mat, .001)
        xyz = corners @ np.asarray(mat).T[:, :3] * .001
        bounds[str(i)] = SimpleNamespace(lo=xyz.min(0), hi=xyz.max(0))
    for k in [0, 1, n // 2, n]:
        changed = set(list(objects)[:k])
        expected = {tuple(sorted((i, j))) for (i, a), (j, b) in combinations(bounds.items(), 2)
                    if (i in changed or j in changed) and (a.lo <= b.hi).all() and (a.hi >= b.lo).all()}
        got = list(neighbours(objects, changed))
        assert len(got) == len(expected) and set(got) == expected

sc = bpy.context.scene
sc.frame_end = 2
ob = bpy.data.objects['Cube']
ob.name = 'ARM_pattern'
pins = parts._instancer('ARM_pins', [(0,0,2), (0,4,2)], [(0,0,0)]*2, parts._source(ob))
hidden = pins.copy()
sc.collection.objects.link(hidden)
hidden.name = 'ARM_hidden'
hidden.hide_render = True
bpy.ops.mesh.primitive_cube_add()
bpy.context.object.name = 'JIG_base'
origin = Vector((18, 0, 0))
normal = Vector((-1, 1, 0)).normalized()
for name in ('JIG_guide', 'ARM_slide'):
    bpy.ops.mesh.primitive_cube_add(location=origin, rotation=(0, 0, np.pi/4))
    slide = bpy.context.object
    slide.name = name
    slide.scale.y = .1
slide.location += normal * .23
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('before.blend'))
pins.location.z = -.001
slide.location = origin + normal * .202
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('after.blend'))
con = dict(shots=[dict(id='S', frames=2)], compose={})
r = compare('S', 1, 2, 'after.blend', 'before.blend', con)
assert len(r['changed']) == 3 and len(r['fingerprints']) == 5, r
for m in r['rows']:
    assert m['objects'] == 5 and m['measured'] == 2 and not m['unobserved'], m
    crossing, = m['crossings']
    assert crossing['pair'][0].startswith('ARM_pins/ARM_pattern[')
    assert crossing['kind'] == 'new_crossing' and abs(crossing['depth_mm'] - 1) < .001, crossing
    nearest = m['nearest']
    assert nearest['pair'] == ('ARM_slide', 'JIG_guide') and not nearest['crossed']
    assert abs(nearest['gap_mm'] - 2) < .01 and abs(nearest['before']['gap_mm'] - 30) < .01
print('All bounds match. One copy crosses. A rotated neighbour comes from 30 to 2 mm without crossing.')
'''))
