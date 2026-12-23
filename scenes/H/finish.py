"""Contact adjustments for The answer. Measurements use the lead's metre survey."""
from math import radians
import bpy
from mathutils import Matrix, Vector


def _mesh(name, count):
    ob = bpy.data.objects.get(name)
    if (ob and ob.type == 'MESH' and len(ob.data.vertices) == count
            and ob.data.users == 1 and not ob.data.shape_keys and not ob.library
            and not ob.data.library):
        return ob


def _paper(bay, name, count, original, dx):
    # Elbows occupy the old writing positions. Keep these loose units on the
    # same shelf in all shots, preserving their yaw, tucks and paper curls.
    ob = _mesh('DESKS_' + bay + '_D_' + name, count)
    shelf = bpy.data.objects.get('RACKS_' + bay + '_Shelf')
    if (ob and shelf and not ob.parent and not ob.animation_data
            and (ob.location - Vector(original)).length < .0001):
        ob.location.x += dx


def _center(ring):
    return sum((v.co for v in ring), Vector()) / len(ring)


def _fingers(role, side, panel, fingertip, angles):
    # Only the separate bone-parented finger meshes. Change pitch at the
    # proximal knuckles, so the wrist support and captured reach stay fixed.
    ob = _mesh('CREW_' + role + '_Knuckles_' + side, 180)
    if (not ob or ob.parent_type != 'BONE' or ob.parent_bone != 'hand.' + side
            or not bpy.data.objects.get(panel)):
        return
    verts = ob.data.vertices
    # Four fingers with five seven-vertex rings each, then the thumb with
    # five eight-vertex rings. Skip a changed pose or a previously fixed hand.
    last = verts[172:180] if len(angles) == 5 else verts[133:140]
    if (ob.matrix_world @ _center(last) - Vector(fingertip)).length > .0005:
        return
    up = ob.matrix_world.to_3x3().inverted_safe() @ Vector((0, 0, 1))
    for i, angle in enumerate(angles):
        if not angle:
            continue
        n = 8 if i == 4 else 7
        digit = verts[i*35:i*35+5*n]
        joint = _center(digit[:n])
        axis = (_center(digit[-n:]) - joint).cross(up)
        if axis.length < .01:
            continue
        turn = Matrix.Rotation(radians(angle), 3, axis)
        for v in digit:
            v.co = joint + turn @ (v.co - joint)
    ob.data.update()


def _pencil():
    # S2 only. Roll the tip over the buckled edge of the real NOTES pad,
    # pivoting in the grip. The last angle seats the bottom of the lead.
    ob = _mesh('CREW_CAPCOM_Pencil', 40)
    page = bpy.data.objects.get('NOTES_Page')
    if (not ob or not page or page.type != 'MESH' or ob.animation_data
            or ob.parent_bone != 'hand.R' or ob.parent_type != 'BONE'
            or ob.rotation_mode != 'XYZ' or ob.matrix_basis != Matrix.Identity(4)
            or (page.matrix_world.translation - Vector((-2.287,-7.062,.885))).length > .001):
        return
    tip = _center(ob.data.vertices[:7])
    tail = _center(ob.data.vertices[-6:])
    if (ob.matrix_world @ tip - Vector((-2.2818,-7.0334,.89835))).length > .0005:
        return
    pivot = tip.lerp(tail, .32)
    up = ob.matrix_world.to_3x3().inverted_safe() @ Vector((0, 0, 1))
    axis = (tip - pivot).cross(up)
    if axis.length < .04:
        return
    for frame, pitch in ((1,4.8), (3,3.7), (6,1.7), (10,1.4), (14,1.0),
                         (19,.59), (25,.32), (31,.254)):
        rot = Matrix.Rotation(radians(pitch), 3, axis)
        ob.rotation_euler = rot.to_euler()
        ob.location = pivot - rot @ pivot
        for path in ('rotation_euler', 'location'):
            ob.keyframe_insert(data_path=path, frame=frame)
    if ob.animation_data and ob.animation_data.action:
        ob.animation_data.action.name = 'CREW_CAPCOM_Clear_paper'


def finish():
    _paper('R1A3','Printout01',308,(-1.447,-3.299,.75),-.846)
    _paper('R1A7','Pad01',738,(2.707,-3.302,.75),.859)
    _paper('R3C1','Printout10',288,(4.578,-10.445,1.02),-.054)
    if bpy.data.objects.get('CREW_CAPCOM_Rig') is None:
        return
    bpy.context.view_layer.update()
    _fingers('TELMU','L','KEYSETS_Circuits_R2B4',(4.87005,-6.83081,.90691),(20.6,20.5,21.6,26.3))
    _fingers('AFLIGHT','R','KEYSETS_Circuits_R3B2',(-1.30208,-10.20344,1.04863),(0,5.5,8.5,11.5))
    _fingers('PROCED','L','KEYSETS_Circuits_R3A3',(-4.98659,-10.20438,1.05895),(0,0,1.5,2.5))
    _fingers('CAPCOM','R','TALK_Paddle grip',(-2.24381,-7.03637,.91835),(0,0,0,0,2.0))
    _pencil()
