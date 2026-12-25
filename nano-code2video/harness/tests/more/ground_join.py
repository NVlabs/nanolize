# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The ground of a course with everything on it that the land's libraries put there, in the order of a build: a
hollow that holds water across a wheel's rut, a small wet pothole, a window of fine road, the paving with its
close-up and its loose pieces, the floor and the cover of the land (the joined review's test of the ground).

The subject: a lane of old asphalt, 20 m, with a camera path that crosses it. Checked in Blender (CPU, no render):
- the hollow holds the depth its description gives, although a rut with water in it runs through it;
- the pothole of 30 by 25 cm, between two rows of the grid of course.ponds, has a sheet of water over it;
- the paving's loose pieces are sampled on the fine copy of a stretch that has a window, never on its far twin;
- every face of the road carries the paving, also the bed under the water, and the paving takes no sheet of water;
- what the cover plants stands on the triangles of the strips beside the road, to a hundredth of a millimetre
  after its sink, and none of it in the lane;
- the wet kit ponds the sheets it is given, takes an event's depth from the ground's owner and knows the paving
  for asphalt; with `wet.dry(1)` a pane with saved drops makes nothing and the standing water is hidden;
- the pieces of ground and water keep the point attribute `kind` as whole numbers;
- a trodden, wet copy of a library model carries no mark of the library (where the library has the model).

    python3 ground_join.py TREE
"""
import sys
from pathlib import Path
if '--' not in sys.argv:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
    from fixture import blend, tree
    log = blend(str(Path(__file__).resolve()), tree / 'kit')
    assert 'ground join passed' in log, log[-1500:]
    print('ok ground_join')
    raise SystemExit

import bpy
sys.path.insert(0, sys.argv[-1])
import channels, course, paving, wet
from flora import under

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_end = 12
spec = dict(route=[dict(straight=20)], seed=3, runout=0, width=4.2,
            features=[dict(kind='hollow', s=11.125, d=-.90, size=[5, 1.6], depth=.075, water=.045)])
P = paving.Paving('asphalt_old', s=(0, 20), width=4.2, seed=3, name='B_lane')
paving.patches(P, per_100m=0, potholes=0, at=[dict(kind='pothole', s=5.125, d=-.78, length=.30, width=.25, depth=.06)])
paving.write_back(P, spec, water=.02)
channels.extra('data', 'course_ground.json', spec, what='The shared ground', clock=None, fixed=True)
C = course.load('data/course_ground.json')
assert channels.extras('data')['course_ground.json']['fixed']
h = C.features('hollow')[0]
assert abs(C.water(h['at']) - h['holds']) < 1e-8, (C.water(h['at']), h['holds'])   # the rut's water went down with the bed
ground = course.mesh(C, near=6, land=False, piece=10, detail=dict(path=[[1, 0], [12, 20]], grid=.05))
water = course.water_mesh(C)
p = [5.125, -.78]
assert any(o.ray_cast((*p, 1), (0, 0, -1))[0] for o in water), 'no sheet over the pothole'
P = paving.surface(ground + water, paving.from_block(C.paving()))    # the sheets are handed in with the ground
assert all(o not in P.objects and P.material.name not in o.data.materials for o in water)   # and are left alone
paving.close_up(P, .04, s=(4, 6))
assert P.scatter
for name, _ in P.scatter.values():
    nodes = bpy.data.objects[name].modifiers[0].node_group.nodes
    inputs = [n.inputs['Object'].default_value for n in nodes if n.type == 'OBJECT_INFO']
    assert any(o.get('window') == 'near' for o in inputs)
    assert all(o.get('window') != 'far' for o in inputs)
G = under.of_course(C, ground, reach=5, cell=.20)
under.floor(G, 'roadside', wet=.7, litter=0, relief=False)
fields = under.cover(G, [under.layer('test', [('turf', 1)], 10, 'even', tread='stay')])
assert fields
side = [o for o in ground if o['part'] in ('left', 'right')]
_, _, bvh = under._world_tris(side)
for ob in fields:
    for v in ob.data.vertices:
        x, y, z = v.co
        assert abs(y) >= 2.1 - 1e-5, y
        hit = bvh.ray_cast((x, y, 5), (0, 0, -1))[0]
        assert hit is not None and abs(hit.z - z - ob['under_sink']) < 1e-5, (x, y, z)
road = [o for o in ground if o['part'] == 'road']
for o in road:
    assert all(o.data.materials[f.material_index] == P.material for f in o.data.polygons), o.name
# the wet kit on the same ground: the sheets it is given are the ones it ponds, an event's depth is the owner's,
# and the paving's material is known for what it is
r = wet.puddles('P', road, depth_fn=C.water, area=((0, -3), (20, 3)), cell=.25, water=water,
                events=[dict(t=.2, at=p)], table=False)
assert list(r['objects']) == water
assert abs(r['events'][0]['depth'] - C.water(p)) <= .00005, (r['events'][0]['depth'], C.water(p))
assert wet._guess_kind(P.material) == 'asphalt', wet._guess_kind(P.material)
for ob in ground + water:
    assert ob.data.attributes['kind'].domain == 'POINT'
    assert ob.data.attributes['kind'].data_type == 'INT'
# one value for dry: a pane with saved drops makes nothing, the standing water is hidden and has no events
d = wet.simulate(wet.chart_flat(.4, .4), .5, rain_mm_h=5, warm=.2)
wet.save(d, 'data', 'w')
bpy.ops.mesh.primitive_plane_add(size=.4)
glass = bpy.context.object
glass.data.materials.append(wet.glass('G'))
wet.dry(1)
assert wet.pane('w', glass, drops='data')['object'] is None
assert not wet.puddles('dry', road, depth_fn=C.water, water=water, table=False)['events']
assert all(o.hide_render for o in water)
wet.dry(0)
assert wet.pane('w', glass, drops='data')['object'] is not None
# After a save, original meshes that nothing uses can disappear. A pressed copy must not be found by the model
# loader as the original of that piece.
if under._scan_things('scan_grass'):
    pressed = under.make('scan_grass', trodden=.85, wet=.7)
    for ob in pressed['lods']:
        assert 'asset_model' not in ob.data
        for mat in ob.data.materials:
            if mat and mat.get('under_wet') is not None:
                assert 'asset_model' not in mat
print('ground join passed')
