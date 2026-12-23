"""Camera proposal for Nose to nose. All distances are metres in the stage frame."""
from math import cos, radians, sin

import bpy
from mathutils import Quaternion, Vector
from base import BELL_Z, CAPTURE, FRAMES, LOCK


def _polar(radius, azimuth, z):
    a = radians(azimuth)
    return Vector((radius * cos(a), radius * sin(a), z))


# Each setup records a fixed prime, f-number, projected climb of the stack
# and two tuples of eye, aim and plane of sharpest focus. Z=0 at LM lip.
def _setups():
    p = _polar
    b = BELL_Z
    return {
        # A dark rim suspended over the bright horizon.
        'S1': (38, 7.1, 16,
               (p(4.41, 93.3, b - 3.27), (0, 0, b - .73), 5.31),
               (p(4.16, 90.9, b - 3.19), (0, 0, b - .77), 5.08)),
        # The protective walls open on a second craft.
        'S2': (28, 7.1, 18,
               (p(20.2, -98.2, 6.91), (0, 0, .96), 20.4),
               (p(20.7, -97.5, 6.73), (0, 0, 1.20), 20.7)),
        # The point on Columbia turns toward the hole in the folded roof.
        'S3': (44, 8, 11,
               ((2.32, -10.34, 47.64), (-.52, -1.2, 28.22), 15.75),
               ((.38, -10.12, 48.28), (-.30, -1.13, 28.28), 15.82)),
        # Level with the mouth just as the pilot slips in.
        'S4': (57, 10, 16,
               (p(4.40, -23.12, .207), p(.025, -113.12, .334), 4.24),
               (p(4.26, -25.91, .027), p(.057, -115.91, .300), 4.10)),
        # Bright joint over the rim, then the seam itself.
        'S5': (49, 14, 38,
               (p(1.46, -45.7, .180), p(.210, -52, .143), 1.216),
               (p(1.39, -48, .069), p(.444, -43, .005), .885)),
        # A second, widening gap pays off the lock.
        'S6': (33, 8, 13.5,
               (p(22.65, -33.15, 8.85), p(.38, 56.85, 6.54), 22.65),
               (p(22.71, -32.8, 8.16), p(.38, 57.2, 6.70), 22.65)),
    }


def _smooth(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def _bake(cam, n, first, last, angle, track_lock):
    p0, a0, d0 = first
    p1, a1, d1 = last
    p0, p1, a0, a1 = map(Vector, (p0, p1, a0, a1))
    roll = Quaternion((0, 0, 1), radians(90 - angle))
    cam.rotation_mode = 'QUATERNION'
    for f in range(1, n + 1):
        # Retain a little drift through each cut. In S5 aim and focus ride
        # the two mating faces from first capture until the latches close.
        t = (f - 1) / (n - 1)
        u = .35 * t + .65 * _smooth(t)
        follow = _smooth((f - CAPTURE) / (LOCK - CAPTURE)) if track_lock else u
        eye = p0.lerp(p1, u)
        aim = a0.lerp(a1, follow)
        q = (aim - eye).to_track_quat('-Z', 'Y') @ roll
        if q.dot(cam.rotation_quaternion) < 0:
            q.negate()
        cam.location = eye
        cam.rotation_quaternion = q
        cam.data.dof.focus_distance = d0 + follow * (d1 - d0)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        cam.data.keyframe_insert('dof.focus_distance', frame=f)
    for block in (cam, cam.data):
        for curve in block.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def apply(shots=None):
    """Replace just the requested cameras. Also accepts a single shot name."""
    setups = _setups()
    if shots is None:
        shots = setups
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in setups:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None:
            continue
        lens, stop, angle, first, last = setups[sid]
        cam.constraints.clear()
        cam.animation_data_clear()
        data = cam.data
        data.animation_data_clear()
        data.type = 'PERSP'
        data.sensor_width = 36
        data.sensor_fit = 'HORIZONTAL'
        data.clip_start, data.clip_end = .005, 1.e9
        data.shift_x = data.shift_y = 0
        data.lens = lens
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_fstop = stop
        data.dof.aperture_blades = 8
        _bake(cam, FRAMES[sid], first, last, angle, sid == 'S5')
