"""Local clearances between the ground equipment and between the two aft lids and CREW.

Edits are baked at assembly. The shared jet, the grip, and the animated
polishing arm and cloth are left alone. All distances are in apron metres.
"""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def _mesh(name):
    """Only work on the original direct, untransformed apron meshes."""
    ob = bpy.data.objects.get(name)
    if (ob and ob.type == 'MESH' and ob.data and ob.data.users == 1 and len(ob.data.polygons)
            and ob.parent and ob.parent.name == name.split('_')[0] + '_Apron'
            and ob.matrix_basis.is_identity and ob.matrix_parent_inverse.is_identity):
        return ob.data


def _points(vertices):
    p = np.empty((len(vertices), 3), dtype=np.float32)
    vertices.foreach_get('co', p.ravel())
    return p


def _ease(t):
    a = np.clip(t, 0., 1.)
    return a*a*(3.-2.*a)


def _steering():
    # The forward lug of each power socket clamp crosses the port return.
    # Bow the pipe forward between its swivel and upper clip. Keep both
    # terminations, the other line and the hose socket exactly where they are.
    pipe = _mesh('GEAR_Steering')
    socket = _mesh('CART_Nose_socket')
    if pipe is None or socket is None or pipe.shape_keys or socket.shape_keys:
        return
    p = _points(pipe.vertices)
    x, y, z = p.T
    line = (x > 17.77) & (x < 17.85) & (y > -.046) & (y < -.018)
    if not line.any():
        return
    clamp = BVHTree.FromPolygons(_points(socket.vertices), [f.vertices[:] for f in socket.polygons])
    faces = [f.vertices[:] for f in pipe.polygons]
    if not clamp.overlap(BVHTree.FromPolygons(p, faces)):
        return
    x -= line * .041 * _ease((z-1.735)/.134) * _ease((2.265-z)/.222)
    if not clamp.overlap(BVHTree.FromPolygons(p, faces)):
        pipe.vertices.foreach_set('co', p.ravel())
        pipe.update()


def _lid(index, station):
    cap = bpy.data.objects.get('BACK_Lid hardware ' + str(index))
    if (cap and cap.type == 'MESH' and cap.parent and cap.parent.name == 'BACK_Apron'
            and abs(cap.location.x-station) < .001 and abs(cap.location.z-6.593) < .001):
        return True
    return False


def _toe():
    # Compress only the leather that lands on the forward port corner.
    # The loaded welt and outsole are beside it on the cylindrical skin.
    shoe = _mesh('CREW_Oxfords.002')
    if shoe is None or shoe.shape_keys or not _lid(0, 39.13):
        return
    p = _points(shoe.vertices)
    x, y, z = p.T
    if np.any((abs(x-39.13) < .1485) & (abs(y) < .145) & (z < 6.593)):
        z += .0055 * _ease((x-38.957)/.024) * _ease((y+.177)/.026) * _ease((6.627-z)/.03)
        shoe.vertices.foreach_set('co', p.ravel())
        shoe.update()


def _through_hinge(key):
    # Skip the pass if a later version is already seated above the lid.
    x, y, z = _points(key.data).T
    return np.any((abs(x-40.19) < .1485) & (abs(y) < .145) & (z < 6.5947))


def _spare():
    # CREW drapes the muslin on a cylinder. Carry the low part over the
    # flat second lid and its raised hinge, including the sewn tip. Feather
    # the rise in space so airborne poses and the pinch remain unchanged.
    if not _lid(1, 40.19):
        return
    pieces = [_mesh(name) for name in ('CREW_Spare', 'CREW_SpareLip', 'CREW_SpareHem')]
    pieces = [m for m in pieces if m and m.shape_keys and not m.shape_keys.use_relative]
    if not any(_through_hinge(k) for m in pieces for k in m.shape_keys.key_blocks):
        return
    for me in pieces:
        for key in me.shape_keys.key_blocks:
            p = _points(key.data)
            x, y, z = p.T
            w = _ease((.194-abs(x-40.19))/.039) * _ease((.191-abs(y))/.04)
            w *= _ease((6.617-z)/.022)
            if not w.any():
                continue
            floor = 5.1542 + np.sqrt(np.maximum(0., 1.44**2-y*y))
            z += w * np.clip(6.5958-floor, 0., .009)
            key.data.foreach_set('co', p.ravel())
        me.update()


def finish():
    _steering()
    _toe()
    _spare()
