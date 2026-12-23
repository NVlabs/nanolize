"""Tranquility Base | c2. Positions in metres, 36 mm horizontal gate.
The onboard cameras are surveyed in Eagle coordinates, then baked into
the same world reference frame as the landing. No rig required on reload.
"""
from math import radians
import bpy
from mathutils import Vector, Matrix
import base as B


def _view(mm, eye, aim, point=None, fstop=0, *, roll=0, offset=(0., 0.), move=None):
    return mm, Vector(eye), Vector(aim), point, fstop, roll, offset, move


def _plain(eye, az, el, sx=0., sy=0.):
    return _view(14., eye, Vector(eye) + B.direction(az, el), offset=(sx, sy))


def _recipes():
    return {
        # A fixed object reads through the right glass.
        'S1': _view(34.58, B.RIGHT_EYE, B.RIGHT_AIM),
        # The dark contact lens answers the tape.
        'S2': _view(94., (.062, -1.592, 5.261), (.16715, -1.923, 5.1973),
                    (.187, -1.922, 5.195), 14., roll=2.2,
                    move=(1, 36, (.002, -.007, -.0014), (0., 0., 0.))),
        # The last line of light closes.
        'S3': _view(60., (-.62, 9.46, .317), (-1.694, 4.31, .472),
                    (-1.195, 4.49, .117), 12.),
        # Two rock faces, one fixed shadow.
        'S4': _view(89., (-15.695, 2.018, 1.108), (-17.690, 3.229, .117),
                    (-17.50, 3.297, .142), 7.1),
        # The glove lets the grip return.
        'S5': _view(58., (-.275, -1.576, 4.655), (.33, -1.644, 4.59),
                    (.302, -1.686, 4.59), 10.,
                    move=(21, 146, (-.077, .127, .119), (.009, -.030, .032))),
        # The machine in a new stillness.
        'S6': _plain((6.05, -8.60, 1.63), 300., 0., -.024, .274),
    }


def _set(sid, recipe):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or cam.type != 'CAMERA':
        return
    cd = cam.data
    for block in (cam, cd):
        block.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    mm, eye, aim, point, fstop, roll, shift, move = recipe
    cd.type = 'PERSP'
    cd.sensor_fit = 'HORIZONTAL'
    cd.sensor_width = 36.
    cd.lens = mm
    cd.clip_start = .009
    cd.clip_end = 1.e9
    cd.shift_x, cd.shift_y = shift
    if sid == 'S6':
        # A level optical axis keeps the horizon straight. The off-centre
        # gate takes more of the image circle above it to include Earth.
        cd.type = 'PANO'
        cd.panorama_type = 'FISHEYE_EQUISOLID'
        cd.fisheye_lens = mm
        cd.fisheye_fov = radians(210.)
    cd.dof.focus_object = None
    cd.dof.use_dof = bool(fstop)
    if fstop:
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 9
    last = B.FRAMES[sid]
    onboard = sid in {'S1', 'S2', 'S5'}
    # One shutter sample either side for the shots already moving at the cut.
    frames = range(last + 2) if sid in {'S1', 'S2'} else range(1, last+1) if move else (1, last)
    previous = None
    for f in frames:
        pos, target = eye, aim
        if move:
            start, stop, travel, reveal = move
            t = min(1., max(0., (f-start)/(stop-start)))
            u = t*t*t*(10. + t*(-15. + 6.*t))
            pos = eye + u * Vector(travel)
            target = aim + u * Vector(reveal)
        look = (target - pos).to_track_quat('-Z', 'Y')
        M = Matrix.Translation(pos) @ look.to_matrix().to_4x4()
        if roll:
            M = M @ Matrix.Rotation(radians(roll), 4, 'Z')
        if fstop:
            focal_point = Vector(point)
            if sid == 'S5' and move:
                # Ease focus from the fingers onto the grip as the page clears.
                focal_point = focal_point.lerp(Vector(B.ACA_POS), u)
            cd.dof.focus_distance = -(M.inverted() @ focal_point).z
            if move:
                cd.dof.keyframe_insert('focus_distance', frame=f)
        if onboard:
            M = B.lm_matrix(sid, f) @ M
        cam.location = M.translation
        q = M.to_quaternion()
        if previous is not None and q.dot(previous) < 0:
            q.negate()
        previous = q
        cam.rotation_quaternion = q
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
    for block in (cam, cd):
        if block.animation_data and block.animation_data.action:
            for fc in block.animation_data.action.layers[0].strips[0].channelbag(block.animation_data.action_slot).fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = 'LINEAR'


def apply(shots=None):
    """Replace only the requested cameras, or all six on a complete build."""
    recipes = _recipes()
    if isinstance(shots, str):
        shots = (shots,)
    for sid in recipes if shots is None else shots:
        if sid in recipes:
            _set(sid, recipes[sid])
