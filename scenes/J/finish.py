"""Seat the moving debris on the finished slabs and loose paint in S1.

LIFE was animated over z=0. The two SPALL meshes have real surface relief,
and the husk rolls across a PAINT chip just before its first hop. Work in
slab space at build time. Only the existing vertical keys are adjusted.
"""
import bpy
import numpy as np
from mathutils import Euler
from mathutils.bvhtree import BVHTree


def _mesh(name):
    ob = bpy.data.objects.get(name)
    if (ob and ob.type == 'MESH' and not ob.parent and not ob.hide_render
            and ob.data and len(ob.data.polygons)):
        return ob


def _coords(data):
    result = np.empty((len(data), 3), dtype=np.float32)
    data.foreach_get("co", result.ravel())
    return result


def _floor(inverse):
    # Restrict the search to the strip of exposed concrete in front of
    # the line. Keeping the triangles in slab axes avoids grazing long,
    # narrow triangles from the edges of the two 5.6 m pours.
    verts, faces = [], []
    for name in ('SPALL_Pour_west', 'SPALL_Pour_east', 'SPALL_Scatter',
                 'SPALL_Silt', 'SPALL_Tar_grits', 'PAINT_Dislodged chips'):
        obj = _mesh(name)
        if not obj:
            continue
        me = obj.data
        m = inverse @ np.asarray(obj.matrix_basis)
        v = _coords(me.vertices) @ m[:3, :3].T + m[:3, 3]
        me.calc_loop_triangles()
        tri = np.empty((len(me.loop_triangles), 3), dtype=np.int32)
        me.loop_triangles.foreach_get('vertices', tri.ravel())
        near = ((abs(v[:, 0]) < .31) & (v[:, 1] < 0) &
                (v[:, 1] > -.16) & (v[:, 2] > -.002))
        tri = tri[near[tri].any(axis=1)]
        idx, remap = np.unique(tri.ravel(), return_inverse=True)
        faces.extend((remap.reshape(-1, 3) + len(verts)).tolist())
        verts.extend(v[idx].tolist())
    if faces:
        return BVHTree.FromPolygons(verts, faces, all_triangles=True)


def _seat(floor, points):
    """Translation for the first corner to touch. Ignore airborne poses,
    missing support and changes larger than the actual local microrelief."""
    low = points[:, 2].min()
    if low < -.000001 or low > .0009:
        return 0.
    dz = -.001
    for x, y, z in points[points[:, 2] < .0009].tolist():
        hit = floor.ray_cast((x, y, .003), (0, 0, -1), .004)[0]
        if hit:
            dz = max(dz, hit.z - z)
    if low > .000001 and dz < 0:
        return 0.  # Still in flight.
    return dz if .000002 < abs(dz) < .0009 else 0.


def _rolling(obj, inverse, floor):
    ad = obj.animation_data
    if not ad or not ad.action or obj.rotation_mode != 'XYZ':
        return
    fc = {(f.data_path, f.array_index): f for f in ad.action.fcurves}
    paths = ('location', 'rotation_euler')
    if any((p, k) not in fc for p in paths for k in range(3)):
        return
    vertices = _coords(obj.data.vertices) * np.asarray(obj.scale)
    if not len(vertices):
        return
    z = fc['location', 2]
    for key in z.keyframe_points:
        f = key.co.x
        loc, rot = [[fc[p, k].evaluate(f) for k in range(3)] for p in paths]
        m = inverse[:3, :3] @ np.asarray(Euler(rot).to_matrix())
        off = inverse[:3, :3] @ loc + inverse[:3, 3]
        key.co.y += _seat(floor, vertices @ m.T + off)
    z.update()


def _fines(obj, inverse, floor):
    # Each speck is one five-vertex pyramid. Translate the whole speck
    # together while it rests, retaining its spin and loft between poses.
    keys = obj.data.shape_keys
    if not keys or keys.use_relative or keys.name != 'LIFE_Silt':
        return
    blocks = keys.key_blocks
    count, rem = divmod(len(obj.data.vertices), 5)
    if not len(blocks) or rem or len(obj.data.polygons) != count * 4:
        return
    if not np.allclose(inverse @ np.asarray(obj.matrix_basis), np.eye(4)):
        return

    def heights(block):
        return _coords(block.data).reshape(-1, 5, 3)

    first, last = heights(blocks[0]), heights(blocks[-1])
    a, b = (np.array([_seat(floor, p) for p in h]) for h in (first, last))
    for block in blocks:
        h = heights(block)
        # Only identical, stationary poses share a support height.
        start = (h == first).all(axis=(1, 2))
        end = (h == last).all(axis=(1, 2))
        shift = np.where(start, a, np.where(end, b, 0.))
        # Some moving grains skim the top of a loose chip at touchdown.
        close = (~start & ~end) & (h[:, :, 2].min(axis=1) < .0009)
        for i in np.flatnonzero(close):
            shift[i] = _seat(floor, h[i])
        h[:, :, 2] += shift[:, None]
        block.data.foreach_set('co', h.ravel())
    obj.data.update()


def finish():
    west = _mesh('SPALL_Pour_west')
    if not west or not _mesh('SPALL_Pour_east'):
        return
    names = ['LIFE_Husk'] + ['LIFE_Grain %02d' % i for i in range(1, 20)]
    items = [o for name in names if (o := _mesh(name))]
    fines = _mesh('LIFE_Fines')
    if not items and not fines:
        return
    m = np.asarray(west.matrix_basis)
    if not np.allclose(m[2], [0., 0., 1., 0.]) or abs(np.linalg.det(m)) < 1e-8:
        return
    inverse = np.linalg.inv(m)
    floor = _floor(inverse)
    if floor is None:
        return
    for obj in items:
        _rolling(obj, inverse, floor)
    if fines:
        _fines(fines, inverse, floor)
