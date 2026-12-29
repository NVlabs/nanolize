"""Close the port shoulder and seat the inset lights at the taxi exits."""
import bmesh
import bpy
from mathutils import Vector


def _shoulder(field):
    # The verge drops 37 mm under the turnouts. The recess overhangs the
    # pavement on each side, leaving daylight under the apron from CLIMB_POST.
    apron = bpy.data.objects.get("APRON_Alluvium")
    verge = bpy.data.objects.get("VERGE_West • civil shoulder")
    if any(o is None or o.type != 'MESH' or o.parent != field or
           not o.matrix_basis.is_identity for o in (apron, verge)):
        return
    if apron.data.users != 1 or apron.data.shape_keys or len(apron.data.polygons) != 2:
        return
    if not any(v.co.x == -110 and -.075 < v.co.z < -.030 for v in verge.data.vertices):
        return

    # Continue the existing soil face down into the shoulder. The sloping
    # return stays below grade everywhere else and clears the vertical skirt.
    bm = bmesh.new()
    try:
        bm.from_mesh(apron.data)
        rim = [v for v in bm.verts if v.co.x == -110 and abs(v.co.z + .021) < .0001]
        if len(rim) != 2:
            return
        edge = bm.edges.get(rim)
        if edge is None or not edge.is_boundary:
            return
        a, b = sorted(rim, key=lambda v: v.co.y)
        drop = Vector((.12, 0, -.09))
        material = edge.link_faces[0].material_index
        face = bm.faces.new((b, a, bm.verts.new(a.co + drop), bm.verts.new(b.co + drop)))
        face.material_index = material
        bm.to_mesh(apron.data)
        apron.data.update()
    finally:
        bm.free()


def finish():
    # SIGNS built the cans at the parallel taxiway datum. APRON slopes up
    # almost 12 mm here, enough to cover even the top of the prism housing.
    objects = bpy.data.objects
    field = objects.get("BASE_FIELD")
    if field is None:
        return
    _shoulder(field)
    bpy.context.view_layer.update()
    for index, station in enumerate((20, 980, 1940, 2720)):
        lamp = objects.get(f"SIGNS_Edge.-{station:04d}")
        ramp = objects.get(f"APRON_Turn.{index:02d}")
        if any(o is None or o.type != 'MESH' or o.parent != field or
               not o.data.polygons for o in (lamp, ramp)):
            continue

        # Work in field coordinates. Only lift fully buried, shallow cans.
        # Leave raised lights and any already corrected fixtures alone.
        top = max((lamp.matrix_local @ Vector(v)).z for v in lamp.bound_box)
        point = lamp.matrix_local.translation.copy()
        point.z = .05
        inv = ramp.matrix_local.inverted_safe()
        hit, p, _, _ = ramp.ray_cast(inv @ point, inv.to_3x3() @ Vector((0, 0, -1)))
        if hit:
            grade = (ramp.matrix_local @ p).z
            if 0 < grade - top < .003:
                lamp.location.z += grade + .011 - top
