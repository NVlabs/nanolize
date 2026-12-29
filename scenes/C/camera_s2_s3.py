"""Camera animation for C shots S2 and S3 in local frames."""
import math
import bpy
from mathutils import Matrix, Vector
import base


# (lens in mm, f-stop, start mark, end mark)
_MOVES = {
    'S1': (45, 5.0,
           ((-92.8, 75.91, 15.58), (0.461, 0.608), 0),
           ((-86.45, 73.37, 16.98), (0.501, 0.531), 0)),
    'S2': (33, 2.8,
           ((2.28, 49.36, -2.80), (0.560, 0.645), 0),
           ((2.28, 49.36, -2.80), (0.577, 0.664), 0)),
    'S3': (56, 4.0,
           ((-16.60, 15.18, 16.79), (0.492, 0.451), 0),
           ((-13.86, 14.10, 18.39), (0.472, 0.408), 0)),
    'S4': (50, 10.0,
           ((-1.805, 3.15, 2.355), (0.385, 0.494), 5),
           ((-1.607, 3.32, 2.184), (0.42, 0.46), 5)),
}

# First and last frames of the eased part of the move, fraction of motion
# carried at constant speed. Wait for the control to load before panning.
# The faster part of the close move ends on bar 20, beat 1.
_EASE = {
    'S1': (1, 112, .37),
    'S2': (15, 71, .32),
    'S3': (1, 84, .37),
    'S4': (1, 57, .67),
}


def _compose(eye, point, xy, roll, lens):
    """Solve the attitude for an exact picture mark, keeping world up."""
    x = 36 * (xy[0] - .5) / lens
    y = 20.25 * (.5 - xy[1]) / lens
    r = math.radians(roll)
    c, s = math.cos(r), math.sin(r)
    x, y = x*c - y*s, y*c + x*s
    # Resolve the off-axis ray in the level frame before applying roll.
    # This avoids shifting the lens or tilting the horizon to move a mark.
    line = (point-eye).normalized()
    elev = math.asin(line.z * math.sqrt(1+x*x/(1+y*y))) - math.atan(y)
    az = math.atan2(line.x, line.y) - math.atan2(x, math.cos(elev) - y*math.sin(elev))
    return (Matrix.Rotation(-az, 3, 'Z') @
            Matrix.Rotation(math.pi/2 + elev, 3, 'X') @ Matrix.Rotation(r, 3, 'Z'))


def _sample(sid, frame):
    lens, _, a, b = _MOVES[sid]
    t = (frame - 1) / (base.FRAMES[sid] - 1)
    start, end, carry = _EASE[sid]
    u = min(1., max(0., (frame-start)/(end-start)))
    t = carry*t + (1.-carry)*u*u*(3.-2.*u)
    eye = Vector(a[0]).lerp(Vector(b[0]), t)
    xy = Vector(a[1]).lerp(Vector(b[1]), t)
    roll = a[2] + (b[2]-a[2])*t
    subject = base.SUBJECT[sid]
    rot = _compose(eye, subject, xy, roll, lens)
    depth = (eye-subject).dot(rot.col[2])
    return eye, rot, depth


def _linear(owner):
    """Interpolate baked samples linearly, including the shutter at the cut."""
    anim = owner.animation_data
    for layer in anim.action.layers:
        for strip in layer.strips:
            curves = strip.channelbag(anim.action_slot)
            if curves is None:
                continue
            for curve in curves.fcurves:
                curve.extrapolation = 'LINEAR'
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'


def apply(shots=None):
    """Set up each requested CAM_ shot, or all four if called without arguments."""
    if shots is None:
        shots = _MOVES
    if isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if not isinstance(sid, str) or sid not in _MOVES:
            continue
        ob = bpy.data.objects.get('CAM_' + sid)
        if ob is None or ob.type != 'CAMERA':
            continue
        cam = ob.data
        ob.animation_data_clear()
        cam.animation_data_clear()
        for constraint in list(ob.constraints):
            ob.constraints.remove(constraint)
        ob.rotation_mode = 'XYZ'
        cam.type = 'PERSP'
        cam.sensor_fit = 'HORIZONTAL'
        cam.sensor_width = 36
        cam.shift_x = cam.shift_y = 0
        cam.clip_start = .035
        cam.clip_end = base.FAR_CLIP
        cam.lens = _MOVES[sid][0]
        cam.dof.use_dof = True
        cam.dof.focus_object = None
        cam.dof.aperture_fstop = _MOVES[sid][1]
        cam.dof.aperture_blades = 8
        prev = None
        for f in range(1, base.FRAMES[sid]+1):
            eye, rot, depth = _sample(sid, f)
            prev = rot.to_euler('XYZ', prev) if prev is not None else rot.to_euler('XYZ')
            ob.location = eye
            ob.rotation_euler = prev
            cam.dof.focus_distance = depth
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('rotation_euler', frame=f)
            cam.dof.keyframe_insert('focus_distance', frame=f)
        _linear(ob)
        _linear(cam)
