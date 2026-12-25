# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A clamp closing on a block. Touch, lost contact and crossing are different."""
from _body_util import blender

print(blender(r'''
from compose_geometry import Surface, measure

cube = bpy.data.objects['Cube'].data
verts = np.array([v.co[:] for v in cube.vertices])
faces = np.array([t.vertices[:] for t in cube.loop_triangles])


def block(c, half=(10, 10, 10), turn=np.eye(3)):
    return Surface(((verts * half + c) @ turn.T) * .001, faces)


def check(a, b, gap, depth):
    for x, y in ((a, b), (b, a)):
        r = measure(x, y)
        assert r['crossed'] == (depth > 0), r
        assert abs(r['gap_mm'] - gap) < 1e-4 and abs(r['depth_mm'] - depth) < 1e-4, (r, gap, depth)


for turn in (np.eye(3), np.array(Matrix.Rotation(.7, 3, Vector((2, -1, 1))))):
    fixed = block((0, 0, 0), turn=turn)
    for height, gap, depth in ((20, 0, 0), (22, 2, 0), (19, 0, 1), (17, 0, 3)):
        check(fixed, block((0, 0, height), turn=turn), gap, depth)
    check(fixed, block((23, 24, 0), turn=turn), 5, 0)
    check(fixed, block((0, 0, 0), (1, 1, 1), turn), 0, 11)
    # Two narrow bars. No vertex is near the middle of the other bar.
    x = block((0, 0, 0), (40, 1, 2), turn)
    check(x, block((0, 0, 3), (1, 40, 2), turn), 0, 1)
    # Disjoint coplanar triangles with overlapping bounds.
    p = np.array([[0, 0, 0], [.01, 0, 0], [0, .01, 0]])
    q = np.array([[.01, .01, 0], [.002, .01, 0], [.01, .002, 0]])
    check(Surface(p @ turn.T, [[0, 1, 2]]), Surface(q @ turn.T, [[0, 1, 2]]), np.sqrt(2), 0)

# Two sheets, the closest two points in the middle of an edge each.
a = Surface([[-.04, 0, 0], [.04, 0, 0], [0, 0, -.05]], [[0, 1, 2]])
for z in (0., .003, -.003):
    b = Surface([[0, -.04, z], [0, .04, z], [0, 0, .05 + z]], [[0, 1, 2]])
    check(a, b, max(z, 0) * 1000, max(-z, 0) * 1000)
    # With a second, distant triangle, the same cut needs the mesh test.
    pieces = Surface(np.vstack([a.xyz, a.xyz + .1]), [[0, 1, 2], [3, 4, 5]])
    check(pieces, b, max(z, 0) * 1000, max(-z, 0) * 1000)

# A cut exactly along the line between two triangles of a plane.
panel = Surface([[-.02, 0, 0], [.02, 0, 0], [0, .02, 0], [0, -.02, 0]], [[0, 1, 2], [1, 0, 3]])
check(panel, Surface(panel.xyz[:, [0, 2, 1]], panel.triangles), 0, 20)
# A sheet has no inside. Reversing it has no effect.
for tri in ([[0, 1, 2]], [[0, 2, 1]]):
    sheet = Surface([[-.04, -.04, 0], [.04, -.04, 0], [0, .04, 0]], tri)
    check(sheet, block((0, 0, -11)), 1, 0)
    check(sheet, block((0, 0, -10)), 0, 0)

# A nonconvex mesh made of two jaws. Its box includes the air between them.
left, right = block((-20, 0, 0)), block((20, 0, 0))
for sign in (1, -1):
    jaws = Surface(np.vstack([left.xyz, right.xyz]) * sign, np.vstack([faces, faces + 8]))
    check(jaws, block((0, 0, 0), (1, 1, 1)), 9, 0)
    check(jaws, block((11, 0, 0), (2, 2, 2)), 0, 3)
    check(jaws, block((20, 0, 0), (1, 1, 1)), 0, 11)
    check(jaws, block((20, 0, 0)), 0, 20)

for bad in ([], [[0, 0, 0]], [[0, 1, -1]], [[0, 1, 20]]):
    try:
        Surface(verts, bad)
    except ValueError:
        continue
    raise AssertionError('accepted unusable mesh')
print('Composed geometry controls passed')
'''))
