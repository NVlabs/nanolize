"""F assembly. Support the removable inserts inside the London cabinet."""

import bpy
from mathutils import Vector


def _seated(obj, xs, ys, z):
    """Check the actual mating face at the ends of both strips."""
    if obj is None or obj.type != 'MESH' or obj.hide_render or not obj.data.polygons:
        return False
    inv = obj.matrix_world.inverted_safe()
    for x in xs:
        for y in ys:
            p = Vector((x, y, z))
            try:
                found, q, _, _ = obj.closest_point_on_mesh(inv @ p)
            except RuntimeError:
                # A modifier stack can leave no evaluated surface.
                return False
            if not found or (obj.matrix_world @ q - p).length > .0001:
                return False
    return True


def _bearers(name, shelf, insert, xs, width, ys, bottom, top):
    # The decorated front lips overhang both cases. Seat on the actual
    # undersides farther back, leaving the narrow service gaps open.
    get = bpy.data.objects.get
    rubber = bpy.data.materials.get('LONDON_Seal')
    if get(name) or not rubber:
        return
    if not (_seated(get(shelf), xs, ys, bottom) and _seated(get(insert), xs, ys, top)):
        return

    verts, faces = [], []
    for x in xs:
        start = len(verts)
        for z in (bottom - .00025, top + .00025):
            for dx, y in ((-1, ys[0]), (1, ys[0]), (1, ys[1]), (-1, ys[1])):
                verts.append((x + dx * width / 2, y, z))
        for face in ((3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)):
            faces.append(tuple(start + i for i in face))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(rubber)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    edge = ob.modifiers.new("Rolled edge", 'BEVEL')
    edge.width = min(.001, (top - bottom) * .19)
    edge.segments = 2


def finish():
    bpy.context.view_layer.update()
    _bearers('SET_TransportMounts', 'LONDON_Shelf', 'TAPE_Drive case',
             (32.746, 33.254), .032, (-.308, .106), -.5626, -.549)
    _bearers('SET_InstrumentMounts', 'LONDON_Worktop', 'PANEL_Rack',
             (33.235, 33.411), .018, (-.315, .150), .0246, .0275)
