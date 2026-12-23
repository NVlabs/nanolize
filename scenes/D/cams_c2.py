"""Nose to nose / C2. Camera moves in the travelling S-IVB frame."""
from math import cos, radians, sin

import bpy
from mathutils import Quaternion, Vector
from base import BELL_Z, CAPTURE, CONTACT_SPEED, FPS, FRAMES, LOCK, STROKE


def _ease(x):
    x = max(0., min(1., x))
    return x*x*(3 - 2*x)


def _polar(radius, degrees, z):
    az = radians(degrees)
    return Vector((radius*cos(az), radius*sin(az), z))


def _take(sid, frame):
    """Return eye, aim, lens, projected +Z angle, f-stop and focus mark."""
    # Sample inside a longer move, keeping a little speed across the cuts.
    u = (frame - 1) / (FRAMES[sid] - 1)
    t = .36*u + .64*_ease(u)

    if sid == 'S1':
        # The J-2 lip is the last illuminated ring. Keep its near edge
        # sharp while the dark thrust frame grows behind it.
        az = 90.55 - 3.57*t
        p = _polar(4.085 - .28*t, az, BELL_Z - 4.05 + .21*t)
        a = _polar(-.018, az + 90, BELL_Z + .87 - .185*t)
        return p, a, 39, 18, 9, _polar(.23, az, BELL_Z)

    if sid == 'S2':
        # Look over Columbia's shoulder. Sight between the panels as
        # they part, then come down far enough to silhouette the dishes.
        az = -25.0 + 1.2*t + 7.8*t*t
        p = _polar(22.2 + 1.6*t, az, 24.62 - 4.12*t)
        a = _polar(.13 + .1*t, az + 90, .94 + .42*t)
        return p, a, 35, 22, 8, Vector((0, 0, 3.5))

    if sid == 'S3':
        # Look down past the returning nose, towards the roof far below.
        p = Vector((2.02 - 1.61*t, -10.62 + .90*t, 52.23 + .77*t))
        a = Vector((-.295 + .08*t, -2.38 + .48*t, 28.6 + .48*t))
        return p, a, 55, 14, 8, Vector((0, -1, 34.9))

    if sid == 'S4':
        # Sink to the plane of the lip for the crossover. The foil chip
        # intercepts this line of sight on the way down.
        az = -22.8 - 8.15*t
        p = _polar(5.36 - .368*t, az, .254 - .249*_ease((u + .075)/.97))
        a = _polar(-.043 - .012*t, az + 90, .365 + .01474*t)
        return p, a, 64, 22, 10, Vector((.137, -.052, .09))

    if sid == 'S5':
        # Follow the midpoint between mating faces, using the same stroke
        # and arrest timing as the vehicle. Shed the extra height by f144.
        travel = _ease((frame - CAPTURE)/(LOCK - CAPTURE))
        h = .5*(STROKE*(1 - travel) + max(CAPTURE - frame, 0)*CONTACT_SPEED/FPS)
        az = -42.0 - 3.8*t
        p = _polar(1.767 - .15*t, az, h + .004 + .088*(1 - _ease((frame - 72)/72)))
        dip = _ease((frame - 28)/55) * (1 - _ease((frame - 97)/71))
        a = _polar(.265 + .21*travel, az, h - .008 - .028*dip)
        # Follow the moving clevis, then transfer to the machined lips.
        focus = _polar(.317 + .174*_ease((frame - 83)/64), az, a.z)
        return p, a, 62, 63, 14, focus

    if sid == 'S6':
        # Draw back from the cold assembly. The collar falls away left.
        az = -31.55 - .55*t
        p = _polar(20.35 + .51*t, az, 9.76 - .25*t)
        a = _polar(.19, az + 90, 6.41 + .32*t)
        return p, a, 31, 17, 8, Vector((0, 0, 7.55))


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = FRAMES
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in FRAMES:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None:
            continue
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'QUATERNION'
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.shift_x = data.shift_y = 0
        data.clip_start = .005
        data.clip_end = 1.e9
        data.dof.use_dof = True
        data.dof.focus_object = None
        prev = None
        for f in range(1, FRAMES[sid] + 1):
            p, aim, lens, angle, stop, focus = _take(sid, f)
            direction = aim - p
            roll = Quaternion((0, 0, 1), radians(90 - angle))
            q = direction.to_track_quat('-Z', 'Y') @ roll
            if prev is not None and prev.dot(q) < 0:
                q.negate()
            prev = q
            cam.location = p
            cam.rotation_quaternion = q
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
            data.lens = lens
            data.dof.aperture_fstop = stop
            data.dof.focus_distance = (focus - p).dot(direction.normalized())
            data.keyframe_insert('dof.focus_distance', frame=f)
        # Short linear segments keep the sampled motion through the shutter.
        for obj in (cam, data):
            for fc in obj.animation_data.action.fcurves:
                for point in fc.keyframe_points:
                    point.interpolation = 'LINEAR'
