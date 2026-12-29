"""Seat the starboard Machmeter behind the FLIGHT panel's open cutout."""
from math import cos, sin, pi

import bpy
from mathutils import Vector


def finish():
    get = bpy.data.objects.get
    board = get('FLIGHT_R_Structure')
    datum = get('MACH_Datum')
    case = get('MACH_Instrument case')
    flange = get('MACH_Square chassis')
    rubber = bpy.data.materials.get('MACH_Rubber')
    name = 'FINISH_Mach seat'
    if not datum or not rubber or get(name):
        return
    if any(not o or o.type != 'MESH' or o.hide_render or not o.data.polygons
           for o in (board, case, flange)):
        return
    if case.parent != datum or flange.parent != datum:
        return

    # Only fit the original 104 mm case and 107.4 mm shoulder. Check the
    # four walls at the seat in case a later board already has a support.
    bpy.context.view_layer.update()
    for obj, width in ((case, .104), (flange, .1074)):
        if obj.matrix_local.translation.length > .0001:
            return
        if any(abs(d - width) > .0001 for d in obj.dimensions[:2]):
            return
    if abs(flange.bound_box[0][2] + .054) > .0001:
        return
    to_board = board.matrix_world.inverted_safe() @ datum.matrix_world
    centre = to_board @ Vector((0, 0, -.057))
    for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        direction = to_board.to_3x3() @ Vector((x, y, 0))
        if direction.length < 1e-6:
            return
        hit, point, _, _ = board.ray_cast(centre, direction)
        if not hit or abs((point - centre).length - .054) > .0001:
            return

    # A compressed collar against the back of the shoulder. The inner
    # corners follow the 9 mm case radius. Keep the 0.3 mm reveal open
    # at the front, with the original glass, frame and pointer untouched.
    verts, faces = [], []
    for half, radius, z in ((54.25, .4, -60), (54.25, .4, -53.75),
                            (51.75, 8.75, -53.75), (51.75, 8.75, -60)):
        for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(7):
                a = (k + j / 6) * pi / 2
                x = sx * (half - radius) + radius * cos(a)
                y = sy * (half - radius) + radius * sin(a)
                verts.append((x * .001, y * .001, z * .001))
    n = len(verts) // 4
    for i in range(len(verts)):
        j = i + 1 if (i + 1) % n else i + 1 - n
        faces.append((i, j, (j + n) % len(verts), (i + n) % len(verts)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(rubber)
    mesh.update()
    seat = bpy.data.objects.new(name, mesh)
    seat.parent = datum
    bpy.context.scene.collection.objects.link(seat)
