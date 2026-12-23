"""Seat Columbia's folded nose skin against its own docking collar."""
import bpy
from mathutils import Vector


def finish():
    hem = bpy.data.objects.get("CONE_Nose return")
    collar = bpy.data.objects.get("SEAL_CSM_Docking collar")
    if not hem or not collar or hem.type != 'MESH' or collar.type != 'MESH':
        return
    if hem.data.users != 1 or hem.modifiers or bpy.data.collections.get("PROXY_SEAL"):
        return
    if not collar.data.polygons or collar.modifiers or collar.hide_render:
        return

    # The open end of the carbon return stops 0.9 mm outside the barrel.
    # Check the whole circumference before moving any of it. Leave a
    # replacement profile, a partial build or an already seated hem alone.
    edge = [v for v in hem.data.vertices if abs(v.co.xy.length - .5189) < .00001
            and abs(v.co.z - 6.85493) < .00002]
    if len(edge) != 336:
        return
    graph = bpy.context.evaluated_depsgraph_get()
    wall = collar.evaluated_get(graph)
    if not wall.data or not wall.data.polygons:
        return
    to_wall = wall.matrix_world.inverted_safe() @ hem.matrix_world
    to_skin = to_wall.inverted_safe()
    seats = []
    for v in edge:
        p = to_wall @ v.co
        inward = Vector((-p.x, -p.y, 0)).normalized()
        hit, q, normal, _ = wall.ray_cast(p, inward, distance=.0011)
        if not hit or normal.dot(inward) > -.99 or (p - q).length < .0008:
            return
        # Allow for the two different chord lengths at the buried edge.
        seats.append(to_skin @ (q + inward * .00008))
    for v, p in zip(edge, seats):
        v.co = p
    hem.data.update()
