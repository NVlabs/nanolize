"""Camera animation for G shots S5 in local frames."""
from math import radians, sin, cos, tan
import bpy
from mathutils import Vector, Matrix, Euler
import base


# Full 36 mm gate, aperture and plane of best focus. The two chase views
# keep the same angular scale on the sky. Cut closer to the wing along U.
_OPTICS = {'S1': (135., 8., 620.), 'S2': (135., 8., 224.),
           'S3': (65., 22., .95), 'S4': (44., 8., 12.7),
           'S5': (base.MOUNT_MM, 11., 10.)}
_ROLL = -48.5


def _rotation(basis, u, v, mm, roll=0.):
    """Place the central ray of basis at u,v on screen, origin top left."""
    ray = Vector(((u-.5)*36./mm, (.5-v)*20.25/mm, -1.)).normalized()
    return (basis @ Matrix.Rotation(radians(roll), 3, 'Z')
            @ ray.rotation_difference(Vector((0, 0, -1))).to_matrix())


def _key(cam, f, eye, orientation, focus=None):
    cam.location = eye
    cam.rotation_euler = orientation.to_euler('XYZ', cam.rotation_euler)
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
    if focus is not None:
        cam.data.dof.focus_distance = focus
        cam.data.dof.keyframe_insert('focus_distance', frame=f)


def _wide(cam):
    # Preserve the apparent clearance at the leading edge by placing the
    # entrance pupil along the line between that edge and the 660 m sight.
    y = 5.16
    edge = base.world(base.wing_point(base.LE(y), y))
    # Frame, slant range in metres, dx and dy at 660 m, solar u and v.
    for f, distance, dx, dy, u, v in (
            (1,   314., -.48, -.36, .424, .312),
            (57,  312., -.24, -.27, .427, .313),
            (126, 309.,  .36, .075, .435, .317),
            (196, 307.,  .61,  .30, .440, .319)):
        sight = base.world(base.SUN_GATE) - base.U*base.SLANT + base.Q @ Vector((dx, dy, 0.))
        eye = edge.lerp(sight, distance/base.SLANT)
        _key(cam, f, eye, _rotation(base.Q, u, v, cam.data.lens, _ROLL))


def _knife(cam):
    # Sight along the edge of the lamp's hood at maximum bank. Hold this
    # reference fixed in world axes so the roll carries the lamp through it.
    bank, pitch = next(k[1:] for k in base.ATTITUDE if k[0] == 57)
    pivot = Euler((radians(bank), radians(base.PITCH+pitch), base.TRIM[2]), 'XYZ')
    tip = pivot.to_matrix() @ Vector((base.LAMP_X, base.LAMP_Y, base.LAMP_Z))
    # Frame, range to lamp, corrections to the anti-solar ray (aft, out), solar u, v.
    for f, distance, x, y, u, v in (
            (1,   114.,  -.0212, .01340, .561, .439),
            (43,  113.,  -.0206, .01318, .564, .443),
            (57,  112.5, -.0202, .01294, .567, .446),
            (100, 111.,  -.0185, .01195, .577, .456),
            (140, 110.,  -.0178, .01140, .582, .460)):
        eye = tip + (base.world((x, y, 0.)) - base.U).normalized()*distance
        _key(cam, f, eye, _rotation(base.Q, u, v, cam.data.lens, _ROLL))


def _cover(cam):
    # Keep the calibrated ray through the bright slot. Changing distance
    # along that ray lets the nearer screws open out past the distant ones.
    p = Vector(base.COVER)
    x, y = base.COVER_XY
    normal = (base.wing_point(x+.01, y)-base.wing_point(x-.01, y)).cross(
              base.wing_point(x, y+.01)-base.wing_point(x, y-.01)).normalized()
    tangent = Vector((0, 0, 1)).rotation_difference(normal)
    a, r = radians(base.SLOT_RADIAL), base.COVER_BOLT_R
    slot = p + tangent @ Vector((r*cos(a), r*sin(a), .00446))
    centre = p + .004*normal
    # f, slot sight, scale, centre u and v, fraction of focus pull onto slot
    for f, delta, scale, u, v, pull in (
            (1,  (-.338,   -.556,   .429),   1.279, .582, .4615, .10),
            (29, (-.304,   -.576,   .454),   1.186, .570, .456,  .83),
            (57, (-.26244, -.59648, .48093), 1.066, .547, .453,  .96),
            (84, (-.241,   -.604,   .496),   1.029, .536, .454,  .78)):
        eye = slot.lerp(p+Vector(delta), scale)
        rot = _rotation(base.rider_rot(eye, centre), u, v, cam.data.lens, -15.)
        focus = (rot.transposed() @ (eye-centre.lerp(slot, pull))).z
        _key(cam, f, eye, rot, focus)


def _fin(cam):
    # Fin shoulder. Keep an eroded ridge beyond the lettering in view.
    eye = Vector((49.18, 1.10, 6.06))
    centre = base.wing_point(42.26, 9.10)
    for f, u, v in ((1, .422, .599), (43, .409, .595), (84, .397, .592)):
        rot = _rotation(base.rider_rot(eye, centre), u, v, cam.data.lens, 6.)
        _key(cam, f, eye, rot)


def _rim(cam):
    # Draw inboard and down. Pitch up just slowly enough for the wing
    # reflection to climb as the distant rim descends. Hold for the cut.
    mount = Vector(base.MOUNT)
    for f, travel, aft, down in (
            (1,   1., 26.75, 8.84),
            (51, .47, 24.90, 7.915),
            (92,  0., base.MOUNT_AFT, base.MOUNT_DOWN),
            (111, 0., base.MOUNT_AFT, base.MOUNT_DOWN)):
        eye = mount + travel*Vector((.105, .280, .486))
        ray = Vector((sin(radians(aft)), cos(radians(aft)), -tan(radians(down))))
        _key(cam, f, eye, base.rider_rot(eye, eye+ray*9.))


_POSE = {'S1': _wide, 'S2': _knife, 'S3': _cover, 'S4': _fin, 'S5': _rim}


def apply(shots=None):
    """Set up the specified cameras, all if omitted. Ignore unknown IDs."""
    selected = _POSE if shots is None else ({shots} if isinstance(shots, str) else set(shots))
    for sid, pose in _POSE.items():
        if sid not in selected:
            continue
        cam = bpy.data.objects.get('CAM_'+sid)
        if cam is None:
            continue
        cam.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        cam.parent = base.jet() if sid in ('S3','S4','S5') else None
        cam.matrix_parent_inverse = Matrix.Identity(4)
        data = cam.data
        data.animation_data_clear()
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.shift_x = data.shift_y = 0.
        data.clip_end = 1200000.
        data.clip_start = .008 if cam.parent else 1.
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.lens, data.dof.aperture_fstop, data.dof.focus_distance = _OPTICS[sid]
        data.dof.aperture_blades = 8
        pose(cam)
        for obj in (cam, data):
            if obj.animation_data:
                for fc in obj.animation_data.action.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation = 'BEZIER'
                        key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
