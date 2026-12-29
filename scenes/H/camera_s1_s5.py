"""Camera animation for H shots S1 and S5 in local frames."""
from math import asin, atan, atan2, cos, pi, radians, sin, sqrt, tan

import bpy
from mathutils import Vector

import base


_GATE = 36.0, 20.25
_CUT = (.4371, .6241)  # same valley on the last long frame and first wide frame
_FORWARD = Vector((0, 0, -1))


def _mix(a, b, t):
    return a + (b - a) * t


def _ease(t, amount):
    # Leave some of the tracking velocity in the cut.
    return _mix(t, t*t*(3 - 2*t), amount)


def _level(p, target, uv, mm):
    """Pin a point off centre by pan and tilt alone, with the horizon level."""
    direction = (target - p).normalized()
    x = (uv[0] - .5) * _GATE[0] / mm
    y = (.5 - uv[1]) * _GATE[1] / mm
    tilt = asin(direction.z * sqrt(1 + x*x / (1 + y*y))) - atan(y)
    az = atan2(direction.x, direction.y) - atan2(x, cos(tilt) - y*sin(tilt))
    q = Vector((sin(az), cos(az), tan(tilt))).to_track_quat('-Z', 'Y')
    return p, q, (target - p).dot(q @ _FORWARD)


def _sun(uv, mm):
    # Aim relative to the zenith-up solar basis. Leave the solar constraint
    # to follow camera translation independently of this angular correction.
    ray = Vector(((uv[0] - .5) * _GATE[0], (.5 - uv[1]) * _GATE[1], -mm))
    bead = base.SOLAR_R * base.CONTACT_UNIT + base.SKY_D * _FORWARD
    return base.Q @ ray.rotation_difference(bead)


def _wing(frame, t, mm):
    # G's exact mount, at rest. One beat to lift, one at speed, four to
    # settle. Integrate the cosine ramps so the last beat belongs to the sky.
    beat = (frame - 1) / 14
    if beat < 1:
        s = (beat - sin(pi*beat)/pi) / 7
    elif beat < 2:
        s = (2*beat - 1) / 7
    else:
        u = min(1., (beat - 2) / 4)
        s = (3 + 4*(u + sin(pi*u)/pi)) / 7
    aft = radians(base.MOUNT_AFT + .22*s)
    down = radians(base.MOUNT_DOWN - 3.88*s)
    axis = base.world((sin(aft), cos(aft), -tan(down)))
    return base.world(base.MOUNT), axis.to_track_quat('-Z', 'Y'), 7.64


def _patrol(frame, t, mm):
    # World ENU. Pull straight away to port with little change of bearing.
    # One continuous move across the optional cut to the clock at frame 71.
    s = _ease(t, .16)
    p = Vector((96, 145.3, 28.5)).lerp(Vector((108.9, 166.9, 31.25)), s)
    uv = (_mix(.624, .559, _ease(t, .39)), _mix(.696, .632, s))
    return _level(p, base.world((30, 0, 0)), uv, mm)


def _limb(frame, t, mm):
    # Keep the lip almost still for the first point. After C3 let it travel
    # towards the left at the pace of the following shot.
    contact = base.fshot('S3', base.C3)
    u = max(0., (frame - contact) / (base.FRAMES['S3'] - contact))
    # The last and first four frames either side of the cut each travel
    # about two pixels left and 0.31 pixels up per frame on the 4K gate.
    s = .13*t + .87*u*u*(1.69 - .69*u)
    uv = (_mix(.495, _CUT[0], s), _mix(.640, _CUT[1], s))
    return base.world(base.IAP), _sun(uv, mm), base.SKY_D


def _chase(frame, t, mm):
    # A straight traverse in the plane perpendicular to the solar ray.
    s = _ease(t, .09)
    x = -30.28 - 13.8*s
    y = 10 - s
    p = base.O - base.SLANT*base.U + x*base.X_SKY + y*base.Y_SKY
    uv = (_mix(_CUT[0], .371, _ease(t, .145)), _mix(_CUT[1], .607, s))
    return p, _sun(uv, mm), 5600.


def _sill(frame, t, mm):
    # Open the angle on the ribbon while the bright patch slips towards
    # the nose. A smooth focus pull follows the piecewise FLECK_PATH.
    s = _ease(t, .32)
    local = Vector((1.614, -2.775, .225)).lerp(Vector((.892, -3.12, .28)), s)
    uv = (_mix(.382, base.BRIDGE[0], s), _mix(.581, base.BRIDGE[1], s))
    x = _mix(6.992, base.FLECK.x, .5*t*(1+t))
    return _level(base.world(local), base.world(base.sill(x)), uv, mm)


# Retain the common wing prime and both dedicated telescope optics. LIFE
# also reads the active focal length to select the corresponding pupil.
_PATHS = {
    'S1': (_wing, base.LENS['S1'], 11.),
    'S2': (_patrol, 85., 9.),
    'S3': (_limb, base.LENS['S3'], 14.),
    'S4': (_chase, base.LENS['S4'], 14.),
    'S5': (_sill, 65., 2.8),
}


def _animate(sid, camera):
    path, mm, stop = _PATHS[sid]
    data = camera.data
    camera.animation_data_clear()
    data.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'QUATERNION'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = _GATE[0]
    data.shift_x = data.shift_y = 0.
    data.lens = mm
    data.clip_end = max(data.clip_end, 1200000.)
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = stop

    # Sample at half-beats and key the actual last frame of each shot.
    end = base.FRAMES[sid]
    previous = None
    for frame in (*range(1, end - 3, 7), end):
        p, q, focus = path(frame, (frame - 1) / (end - 1), mm)
        if previous is not None and q.dot(previous) < 0:
            q.negate()
        previous = q
        camera.location = p
        camera.rotation_quaternion = q
        data.dof.focus_distance = focus
        camera.keyframe_insert(data_path='location', frame=frame)
        camera.keyframe_insert(data_path='rotation_quaternion', frame=frame)
        if sid in ('S2', 'S5'):
            data.dof.keyframe_insert(data_path='focus_distance', frame=frame)

    for owner in (camera, data):
        anim = owner.animation_data
        if anim and anim.action:
            for curve in base._curves(anim.action, anim.action_slot):
                curve.extrapolation = 'CONSTANT' if sid == 'S1' else 'LINEAR'
                for key in curve.keyframe_points:
                    key.interpolation = 'BEZIER'
                    key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
                curve.update()


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = _PATHS
    elif isinstance(shots, str):
        shots = (shots,)
    for name in shots:
        sid = str(name).upper()
        if sid in _PATHS:
            camera = bpy.data.objects.get('CAM_' + sid)
            if camera is not None:
                _animate(sid, camera)
