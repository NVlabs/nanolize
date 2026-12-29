"""Fort-Lamy assembly adjustments. Run once after the region builders."""
from math import pi

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def _surface(obj, transform):
    return BVHTree.FromPolygons(
        [transform @ vertex.co for vertex in obj.data.vertices],
        [face.vertices[:] for face in obj.data.polygons])


def _present(*objects):
    return all(o and o.type == 'MESH' and not o.hide_render and o.data.polygons
               for o in objects)


def _seat_bridge(post):
    # The relieved flat on the S ferrule leaves daylight under the fixed
    # three-line bridge. Extend only the backs of its two cast feet. The
    # pipes, terminals and animated hose ends keep their original positions.
    supply = bpy.data.objects.get('LINES_S_Supply')
    sleeve = bpy.data.objects.get('OLEO_Stepped_ferrule')
    if not _present(supply, sleeve) or supply.parent != post or sleeve.parent != post:
        return
    mesh = supply.data
    if mesh.users != 1 or mesh.shape_keys:
        return
    cast = {i for i, mat in enumerate(mesh.materials) if mat and mat.name == 'LINES_cast'}
    indices = {i for p in mesh.polygons if p.material_index in cast for i in p.vertices}
    ferrule = _surface(sleeve, supply.matrix_world.inverted_safe() @ sleeve.matrix_world)
    moves = []
    for i in indices:
        x, y, z = mesh.vertices[i].co
        if not (.060 < x < .134 and -2.603 < z < -2.540 and -.163 < y < -.151):
            continue
        # Each foot has a back rim and a parallel bevel ring. Retain their
        # spacing and bed the rim just inside the curved shoulder.
        back, lap = (-.16101, .00045) if y < -.157 else (-.15201, .00065)
        hit = ferrule.ray_cast(Vector((x, y, z)), Vector((0, 1, 0)), .028)[0]
        if hit is None or hit.y <= back or abs(y - back) > .0016:
            return
        moves.append((i, hit.y + lap + y - back))
    if len(moves) == 64:  # two pairs of 16-point rings in this casting
        for i, depth in moves:
            mesh.vertices[i].co.y = depth
        mesh.update()


def _seat_tab(post):
    # The upper ear cuts through the folded end of the starboard lock tab.
    # Both are fixed to Gear.S. Use the adjacent screw between the two ears
    # (OLEO stations 9 -> 8), retaining the washer seat and bend.
    objects = bpy.data.objects
    tab = objects.get('OLEO_Lock_tab')
    ear = objects.get('BOGIE_Clevis.Upper.S')
    seats = objects.get('OLEO_Seating_washers')
    if not _present(tab, ear, seats) or tab.parent != post or seats.parent != post:
        return
    if tab.animation_data or tab.rotation_mode != 'XYZ' or tab.rotation_euler.z != 0:
        return

    local = tab.matrix_world.inverted_safe()
    clevis = _surface(ear, local @ ear.matrix_world)
    if not clevis.overlap(_surface(tab, Matrix.Identity(4))):
        return
    angle = -pi / 2 + .689
    rotated = _surface(tab, Matrix.Rotation(angle, 4, 'Z'))
    if not clevis.overlap(rotated) and rotated.overlap(_surface(seats, local @ seats.matrix_world)):
        tab.rotation_euler.z = angle


def finish():
    post = bpy.data.objects.get('I001.Gear.S')
    if post:
        bpy.context.view_layer.update()
        _seat_bridge(post)
        _seat_tab(post)
