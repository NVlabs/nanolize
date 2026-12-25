# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Keep the supporting glove clear during the 200 degree turn in operator_numbers."""
from _body_util import blender, values

out = blender(r"""
import operate
from operate import look, build
from mathutils.bvhtree import BVHTree

fig = operate.figure('BB_worker', detail=.5)
sc = bpy.context.scene
coll = bpy.data.collections.new('stand')
sc.collection.children.link(coll)
props, _ = look.furniture(fig.body, coll)
p = operate.Plan(fig.body, 240, seconds=10)
a = np.deg2rad(200) * np.sin(np.pi * p.t / 10)**2
rim = operate.rim('rim', look.RIM_C, look.RIM_AX, .175, .016, angle=a)
for sd in 'RL':
    p.hold(sd, rim, beyond='shuffle')
m = p.solve()
fig.bake(m)
build.write_keys(props['rim'], 'rotation_euler', np.stack([0*a, 0*a, a], axis=1),
                 fig.frame_of(np.arange(p.n)).astype(np.float32))
for sd in 'RL':
    fig.press(sd, props['ring'])

def intersections(i):
    f = float(fig.frame_of(i))
    sc.frame_set(int(f), subframe=f-int(f))
    dg = bpy.context.evaluated_depsgraph_get()
    trees = []
    for sd in 'RL':
        obj = fig.parts['glove.' + sd].evaluated_get(dg)
        mesh = obj.data
        pts = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert pts
        trees.append(BVHTree.FromPolygons(pts, build._faces(mesh)))
    return len(trees[0].overlap(trees[1]))

print('PAIRS', *(intersections(i) for i in (0, 420, 425, 430, 500, 600, 680, 730, 900, 1200, 2200)))
""")
pairs = values(out, 'PAIRS')
print('Intersecting glove face pairs', pairs)
assert len(pairs) == 11 and max(pairs) == 0, pairs
