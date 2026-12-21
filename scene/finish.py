"""North Spur contact corrections, applied once during assembly."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _east_dish(objects):
    # The fixed reflector's inboard panels cut through the front east chord.
    # Keep the split collars in place and extend the two arms to the new head.
    head = objects.get("RIG_Fixed_dish")
    bracket = objects.get("RIG_East_cradle")
    reflector = objects.get("RIG_Reflector_East")
    chord = objects.get("MAST_bay_face_1")
    if any(obj is None or obj.type != 'MESH' for obj in (bracket, reflector, chord)):
        return
    if head is None or head.parent or reflector.parent != head or bracket.parent:
        return
    if (head.location - Vector((6.58, 2.645, 4.92))).length > .005:
        return
    if bracket.data.shape_keys or bracket.data.users != 1 or not bracket.matrix_world.is_identity:
        return

    def surface(obj):
        matrix = obj.matrix_world
        return BVHTree.FromPolygons([matrix @ v.co for v in obj.data.vertices],
                                    [p.vertices[:] for p in obj.data.polygons])

    if not surface(chord).overlap(surface(reflector)):
        return
    # All seven dish parts, including the receiver and ice, share this pivot.
    reach = .22
    for vertex in bracket.data.vertices:
        weight = min(1., max(0., (3.39 - vertex.co.y) / .30))
        vertex.co.x += reach * weight
    bracket.data.update()
    head.location.x += reach


def _impacts(objects):
    # The provisional shovel was 7–8 cm farther forward. The real step also
    # carries snow above the metalwork. Sample those surfaces at assembly.
    scoop = objects.get('FEED_Scoop')
    drift = objects.get('DOOR_lee drift and boot cavities')
    for drop in objects:
        if not drop.name.startswith(('LIFE_thaw_00_', 'LIFE_thaw_01_', 'LIFE_thaw_02_')):
            continue
        suffix = drop.name[len('LIFE_thaw_'):]
        host = scoop if suffix.startswith('00_') else drift
        if host is None or host.type != 'MESH' or drop.parent or not drop.animation_data:
            continue
        action = drop.animation_data.action
        if not action or action.users != 1 or len(action.slots) != 1:
            continue
        paths = [action.fcurves.find('location', index=i) for i in range(3)]
        if any(fc is None or len(fc.keyframe_points) < 5 for fc in paths):
            continue
        # LIFE keys the release after one collapsed pose and the impact just
        # before the final invisible pose. Keep the original flight duration.
        keys = paths[2].keyframe_points
        start, hit = keys[1].co.x, keys[-2].co.x
        if not 14 < hit - start < 20 or abs(keys[-1].co.x - hit - .29) > .002:
            continue
        end = Vector([fc.evaluate(hit) for fc in paths])
        burst = objects.get('LIFE_spritz_' + suffix[:-2]) if suffix.endswith('_0') else None
        if burst and (burst.parent or (burst.location - end).length > .002):
            continue
        matrix = host.matrix_world
        inv = matrix.inverted_safe()
        if host == scoop:
            # Aim for the rolled top edge, not the foot or the lower face.
            ok, point, _, _ = host.closest_point_on_mesh(inv @ (end + Vector((0, 0, .13))))
        else:
            ok, point, _, _ = host.ray_cast(inv @ (end + Vector((0, 0, .22))),
                                            inv.to_3x3() @ Vector((0, 0, -1)))
        if not ok:
            continue
        target = matrix @ point
        delta = target - end
        if not .001 < delta.length < .11 or (host == drift and delta.z <= 0):
            continue
        if burst:
            burst.location = target
        # Retain LIFE's quadratic fall and lateral wind drift. No handlers.
        for fc, offset in zip(paths, delta):
            exponent = 2.0 if fc.array_index == 2 else 1.85
            for key in fc.keyframe_points:
                age = max(0., (key.co.x - start) / (hit - start))
                key.co.y += offset * age ** exponent
            fc.update()


def _return_track(objects):
    """Cut the shallow track worn in the drift by the swinging cable."""
    lead = objects.get("FEED_Pendulum")
    bank = objects.get("YARD_Wind_cut_apron")
    if any(o is None or o.type != 'MESH' or not o.data.shape_keys
           or not o.matrix_world.is_identity for o in (lead, bank)):
        return
    # Check the deepest pass before adjusting the survey mesh. Round two
    # may have already lowered the snow or changed the cable's travel.
    scene = bpy.context.scene
    frame, subframe = scene.frame_current, scene.frame_subframe
    depth = 0.
    try:
        scene.frame_set(71)
        moving = lead.evaluated_get(bpy.context.evaluated_depsgraph_get())
        for v in moving.data.vertices:
            x, y, z = v.co
            if 3.00 < x < 3.09 and -.25 < y < -.08 and .35 < z < .48:
                hit, surface, _, _ = bank.ray_cast((x, y, .7), (0, 0, -1))
                if hit:
                    depth = max(depth, surface.z - z)
    finally:
        scene.frame_set(frame, subframe=subframe)
    if not .001 < depth < .045:
        return
    # Move the same few vertices in every layer to preserve all four
    # deposition/scour deltas and the apron seam.
    data = bank.data
    layers = [key.data for key in data.shape_keys.key_blocks]
    for vertex in data.vertices:
        x, y, z = vertex.co
        if 2.92 < x < 3.17 and -.36 < y < .05 and z > .25:
            weight = 1 - ((x - 3.045) / .11)**2 - ((y + .155) / .195)**2
            if weight > 0:
                cut = (depth + .011) * weight**2
                vertex.co.z -= cut
                for points in layers:
                    points[vertex.index].co.z -= cut
    data.update()


def finish():
    bpy.context.view_layer.update()
    objects = bpy.context.scene.objects
    _east_dish(objects)
    _impacts(objects)
    _return_track(objects)
