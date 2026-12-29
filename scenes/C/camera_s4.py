"""Camera animation for C shots S4 in local frames."""
from math import asin, atan2, cos, hypot, pi, radians, sin
import bpy
from mathutils import Matrix, Vector
import base


# Lens, f-stop, incoming and outgoing (eye, subject on screen, roll).
_PATH = {
    'S1': (48., 5.6,
           ((-94.72, 75.34, 11.13), (.470, .583), 0.),
           ((-85.90, 68.60, 14.50), (.506, .511), 0.)),
    'S2': (35., 3.5,
           ((2.29, 49.62, -2.820), (.556, .596), 0.),
           ((2.36, 49.56, -2.845), (.580, .643), 0.)),
    'S3': (54., 5.,
           ((-18.15, 17.00, 14.27), (.531, .483), 0.),
           ((-14.46, 15.41, 16.59), (.475, .440), 0.)),
    'S4': (50., 11.,
           ((-1.78, 3.262, 2.400), (.413, .515), -6.35),
           ((-1.38, 3.340, 2.195), (.420, .460), -4.85)),
}


def _follow(eye, subject, lens, screen, roll):
    """Solve yaw and elevation for the mark, allowing independent roll."""
    x, y = 36.*(screen[0]-.5), 20.25*(.5-screen[1])
    r = radians(roll)
    right = x*cos(r) - y*sin(r)
    up = y*cos(r) + x*sin(r)
    line = (subject-eye).normalized()
    depression = atan2(up, lens) - asin(line.z*hypot(right, up, lens)/hypot(up, lens))
    bearing = atan2(line.x, line.y) - atan2(right, lens*cos(depression) + up*sin(depression))
    return (Matrix.Rotation(-bearing, 3, 'Z') @
            Matrix.Rotation(pi*.5-depression, 3, 'X') @
            Matrix.Rotation(r, 3, 'Z'))


def _pose(sid, f):
    lens, _, start, end = _PATH[sid]
    t = (f-1.)/(base.FRAMES[sid]-1)
    # Retain velocity on both sides of the edit. Approach the nose early
    # in S3. In S4 let the air clear before the closest part of the push.
    u = t + .54*t*(1.-t)*(2.*t-1.)
    if sid == 'S3':
        u += .22*t*(1.-t)
    elif sid == 'S4':
        u -= .15*t*(1.-t)
    eye = Vector(start[0]).lerp(Vector(end[0]), u)
    if sid == 'S2':
        # Let the tip move on its own until the trim has released on beat 3.
        # Then tilt up to the slot of dust by beat 6.
        v = max(0., min(1., (f-29.)/(71.-29.)))
        follow = .23*t + .77*v*v*(3.-2.*v)
    else:
        follow = u
    mark = Vector(start[1]).lerp(Vector(end[1]), follow)
    roll = start[2]+(end[2]-start[2])*u
    subject = base.SUBJECT[sid]
    orient = _follow(eye, subject, lens, mark, roll)
    depth = (eye-subject).dot(orient.col[2])
    return eye, orient, depth


def apply(shots=None):
    """Set up just the selected CAM_ objects, or all four when omitted."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (_PATH if shots is None else shots):
        if not isinstance(sid, str) or sid not in _PATH:
            continue
        cam = bpy.data.objects.get('CAM_'+sid)
        if cam is None:
            continue
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.shift_x = data.shift_y = 0.
        data.lens = _PATH[sid][0]
        data.clip_start = .035
        data.clip_end = base.FAR_CLIP
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_fstop = _PATH[sid][1]
        data.dof.aperture_blades = 8
        for f in range(1, base.FRAMES[sid]+1):
            eye, orient, depth = _pose(sid, f)
            cam.location = eye
            cam.rotation_euler = orient.to_euler('XYZ', cam.rotation_euler)
            data.dof.focus_distance = depth
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_euler', frame=f)
            data.dof.keyframe_insert('focus_distance', frame=f)
        base.linear(cam)
        base.linear(data)
