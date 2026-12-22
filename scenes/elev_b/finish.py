"""Mechanical fit between the receiving yoke, the east beam and the work light."""
import bpy
from mathutils import Matrix, Vector


def _fixed_mesh(name):
    obj = bpy.data.objects.get(name)
    if (obj and obj.type == 'MESH' and obj.data and obj.data.vertices
            and obj.matrix_world == Matrix.Identity(4) and not obj.hide_render):
        return obj
    return None


def _seat_frame():
    # The raised pad on each bearing is inboard of both trunnions. Measure the
    # two actual interfaces, leaving the fasteners on the inner edges clear.
    feet = _fixed_mesh('FRAME_Spine_trunnions')
    col = bpy.data.collections.get('FRAME')
    if not feet or not col or bpy.data.objects.get('FRAME_Bearing_shims'):
        return
    verts, faces = [], []
    for end, number in ((-1, 2), (1, 3)):
        seat = _fixed_mesh('SPINE_Capture bearing %d' % number)
        if not seat:
            continue
        for x in (5.567, 7.733):
            y = end * 5.625
            probe = Vector((x, y, 2.794))
            up, top, _, _ = feet.ray_cast(probe, (0, 0, 1), distance=.012)
            down, bot, _, _ = seat.ray_cast(probe, (0, 0, -1), distance=.012)
            if not (up and down and .012 < top.z - bot.z < .014):
                continue
            # A thin shim under the foot, seated 0.5 mm into each plate.
            start = len(verts)
            for z in (bot.z - .0005, top.z + .0005):
                verts.extend((x + dx, y + dy, z) for dx, dy in
                             ((-.195,-.333),(.195,-.333),(.195,.333),(-.195,.333)))
            faces.extend(tuple(start+i for i in f) for f in
                         ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))
    if not verts:
        return
    mesh = bpy.data.meshes.new('FRAME_Bearing_shims')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mat = bpy.data.materials.get('FRAME_aged') or feet.active_material
    if mat:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(mesh.name, mesh)
    col.objects.link(obj)
    bevel = obj.modifiers.new('Shim edge', 'BEVEL')
    bevel.width = .0015
    bevel.segments = 2


def _clear_task_mount():
    bridge = _fixed_mesh('FRAME_Tracker_bridge')
    stalk = _fixed_mesh('OPTICS_Task_stalk')
    if not bridge or not stalk or bridge.data.users != 1 or bridge.data.shape_keys:
        return
    # Match the original junction box on the task stalk and the two rib ends.
    # The mesh is batched. Use the location of the parts, never vertex indices.
    if not any(-5.19 < v.co.x < -5.04 and -5.83 < v.co.y < -5.62
               and 4.66 < v.co.z < 4.80 for v in stalk.data.vertices):
        return
    pts = bridge.data.vertices
    tips = [v for v in pts if -5.041 < v.co.x < -5.023 and
            -5.861 < v.co.y < -5.725 and 4.601 < v.co.z < 4.772]
    bolt = [v for v in pts if -5.129 < v.co.x < -5.045 and
            -5.835 < v.co.y < -5.751 and 4.770 < v.co.z < 4.795]
    cheek = [v for v in pts if -5.065 < v.co.x < -4.655 and
             -5.598 < v.co.y < -5.577 and 4.627 < v.co.z < 4.775]
    if (len(tips), len(bolt), len(cheek)) != (24, 60, 12):
        return
    # End the aft rib 43 mm before the outer envelope of the angled stay.
    # Its cap and end bolt follow. Relieve the front cheek for the round foot.
    for v in tips + bolt:
        v.co.x -= .292
    for v in cheek:
        v.co.y += .022
    bridge.data.update()


def finish():
    bpy.context.view_layer.update()
    _seat_frame()
    _clear_task_mount()
