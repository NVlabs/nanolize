"""Orbit, scene F. Positions in metres, 36 mm gate and fixed primes."""
from math import sin, cos, radians
from mathutils import Vector
import bpy
import base


def _frame(eye, anchor, up, bank, mm, x, y):
    """Aim at a gate coordinate, measured from the top left, by rotating the camera."""
    ray = Vector((36 * (x - .5), 20.25 * (.5 - y), -mm)).normalized()
    return base.orientation(eye, anchor, up, bank) @ ray.rotation_difference(-base.Z)


def _path(sid, frame):
    """Eye, orientation, focal length, stop and distance to the plane of sharp focus."""
    X, Y, Z = base.X, base.Y, base.Z
    t = (frame - 1) / (base.FRAMES[sid] - 1)
    u = .40 * t + .60 * base.smooth(t)
    l, q, c, r = base.pose(sid, frame)
    if sid == 'S1':
        # A hard arc through a slit. Stay close to the joint plane during release,
        # then slip towards Eagle so we see into the departing command module.
        mm = 54.
        angle = radians(21.1 + 1.42*u)
        radial = Y*cos(angle) + Z*sin(angle)
        axis = base.A0
        radial = (radial - axis*radial.dot(axis)).normalized()
        eye = radial*(2.439+.267*u) - axis*(.022+.263*u*u)
        # Follow the midpoint of the split, smoothing the onset over ten frames.
        f = frame - base.RELEASE
        moving = max(0., f + 5.)**2 / 20. if f < 5 else f
        joint = axis*(-.07 * moving * base.KICK / base.FPS)
        rot = _frame(eye, joint, -Z, 50.9+.55*u, mm, .609-.043*u, .419-.04*u)
        focus = joint + radial*(.481-.054*u)
        return eye, rot, mm, 10., (eye-focus).dot(rot@Z)

    if sid == 'S2':
        # A jump to twelve metres. Drift in past the spread feet with the
        # brighter, more distant craft falling towards the lower right.
        mm = 38.
        eye = Vector((-23.91+3.25*u, 28.29-1.39*u, 5.56+.91*u))
        pivot = base.along(l, q, (0, 0, base.LM_CG))
        rot = _frame(eye, pivot, -Z, 9.45-1.64*u, mm, .338-.039*u, .449-.012*u)
        return eye, rot, mm, 6.3, (eye-pivot).dot(rot@Z)+2.

    if sid == 'S3':
        # Inspection. Let the rear pad and its needle pass onto the lunar grey.
        mm = 43.
        eye = Vector((4.35-.89*u, -18.62+.99*u, 10.66+1.66*u))
        pivot = base.along(l, q, (0, 0, base.LM_CG))
        rot = _frame(eye, pivot, base.INSPECT_AXIS, 7.35+1.45*u, mm, .528-.034*u, .464-.006*u)
        return eye, rot, mm, 5.6, (eye-pivot).dot(rot@Z)-1.46

    # Collins. Back away below the soles. The two real probe stems supply
    # the near frame and the cold skirt leads the movement to screen left.
    mm = 32.
    fore = (X+Y).normalized()
    side = fore.cross(Z)
    # Start by retreating, then let the cross-track speed build. At f36
    # the right needle crosses the limb. Keep the bell moving left into the cut.
    v = u * (.255 + .745*u*u) + .126*t*(1-t)*(1-2*t)**2
    station = (-fore * (5.38 + u*(1.61 + .72*u))
               + side * (-1.06 + 4.75*v + 1.305*u*(1-u))
               - Z * (.935 + u*(.261 + .60*u)))
    eye = base.along(l, q, station)
    cabin = base.along(c, r, (0, 0, 5.38))
    rot = _frame(eye, cabin, q@Z, -4.75-.5*u, mm, .574+.014*u, .535-.044*u)
    glass = base.along(c, r, (0, -1.172, 5.796))
    return eye, rot, mm, 4.5, (eye-glass).dot(rot@Z)


def apply(shots=None):
    """Set only the requested existing cameras. Bake also the moving plane of focus."""
    if shots is None:
        shots = base.FRAMES
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid not in base.FRAMES:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is None or camera.type != 'CAMERA':
            continue
        camera.animation_data_clear()
        camera.constraints.clear()
        camera.rotation_mode = 'QUATERNION'
        lens = camera.data
        lens.animation_data_clear()
        lens.type = 'PERSP'
        lens.shift_x = lens.shift_y = 0.
        lens.sensor_fit = 'HORIZONTAL'
        lens.sensor_width = 36.
        lens.clip_start = .018
        lens.clip_end = 1.e9
        lens.dof.use_dof = True
        lens.dof.focus_object = None
        lens.dof.aperture_blades = 9
        prev = None
        for f in range(1, base.FRAMES[sid] + 1):
            eye, orientation, mm, stop, distance = _path(sid, f)
            if prev is not None and orientation.dot(prev) < 0:
                orientation = -orientation
            prev = orientation
            camera.location = eye
            camera.rotation_quaternion = orientation
            camera.keyframe_insert(data_path='location', frame=f)
            camera.keyframe_insert(data_path='rotation_quaternion', frame=f)
            if f == 1:
                lens.lens = mm
                lens.dof.aperture_fstop = stop
            lens.dof.focus_distance = distance
            lens.dof.keyframe_insert(data_path='focus_distance', frame=f)
        for owner in (camera, lens):
            for curve in owner.animation_data.action.fcurves:
                for k in curve.keyframe_points:
                    k.interpolation = 'LINEAR'
