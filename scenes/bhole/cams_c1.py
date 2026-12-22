"""Sounding • c1. Dolly positions in ship metres. All motion is baked here."""
import math

import bpy
from mathutils import Quaternion, Vector


# Frame count, focal length, roll, eyes, and screen marks. The marks specify
# where a single tracked point falls on the 16:9 gate from the top left.
_MOVES = {
    # The missing sky dwarfs Tern.
    'S1': (216, 39.4, -6.25,
           (1523, -8101, 871), (1831, -8069, 469),
           (0.499, 0.529), (0.512, 0.512)),
    # The truss leads to the glowing manifold.
    'S2': (144, 36.0, 4.0,
           (-253, 88.75, 38), (-231.5, 88.9, 41.65),
           (0.542, 0.486), (0.649, 0.513)),
    # The wheel releases the probe.
    'S3': (108, 42.0, 11.0,
           (-36.594, 2.275, 2.17), (-36.39, 2.972, 2.175),
           (0.625, 0.365), (0.705, 0.343)),
    # The reflected wing crosses the log.
    'S4': (96, 67.5, 0.0,
           (-0.313, 4.005, 0.993), (0.366, 3.057, -0.715),
           (0.631, 0.592), (0.514, 0.332)),
    # One corner catches. The coffee keeps going.
    'S5': (156, 22.4, 0.0,
           (-0.017, -0.873, 0.129), (-0.011, -0.808, 0.161),
           (0.573, 0.345), (0.507, 0.302)),
}

_FORWARD = Vector((0, 0, -1))
_MARKS = {'S1': (0, 480000, 0), 'S2': (-147, -7, 0),
          'S4': (0, .72, 0), 'S5': (0, 480000, 0)}


def _pose(sid, frame):
    n, mm, tilt, a, b, u, v = _MOVES[sid]
    t = (frame - 1)/(n - 1)
    # Enter and leave already coasting, at half the speed through the middle.
    s = t * (.6 + .4 * t * (3 - 2*t))
    eye = Vector(a).lerp(Vector(b), s)
    x, y = Vector(u).lerp(Vector(v), s)

    if sid == 'S4':
        # Let the arch clear the correlation trace before dropping under
        # the centre of the pane. Tilt with the descent.
        lag = .49 * s * (1 - s)
        eye.z += lag * (a[2] - b[2])
        y += lag * (u[1] - v[1])

    # The probe itself moves at the constant payout rate. Only the camera eases.
    point = (-39, 15.3 + .4 * (frame - 1) / 24, 0) if sid == 'S3' else _MARKS[sid]
    line = Vector(point) - eye
    look = line.to_track_quat('-Z', 'Y')
    roll = Quaternion((0, 0, 1), math.radians(tilt))
    ray = Vector(((x - .5)*36, (.5 - y)*20.25, -mm))
    rotation = look @ roll @ ray.rotation_difference(_FORWARD)
    return eye, rotation, line.dot(rotation @ _FORWARD)


def _key_tangents(curve):
    # Preserve the coast across the cut. Each shared handle pair uses the
    # derivative of the quadratic through the nearest three samples.
    keys = curve.keyframe_points
    points = [tuple(k.co) for k in keys]
    for i, (k, (x, y)) in enumerate(zip(keys, points)):
        j = min(max(i-1, 0), len(keys)-3)
        (xa, ya), (xb, yb), (xc, yc) = points[j:j+3]
        left = (yb - ya) / (xb - xa)
        right = (yc - yb) / (xc - xb)
        tangent = left + (right - left) * (2*x - xa - xb) / (xc - xa)
        before = (x - points[i-1][0])/3 if i else (xb - xa)/3
        after = (points[i+1][0] - x)/3 if i+1 < len(keys) else (xc - xb)/3
        k.interpolation = 'BEZIER'
        k.handle_left_type = k.handle_right_type = 'FREE'
        k.handle_left = (x - before, y - tangent * before)
        k.handle_right = (x + after, y + tangent * after)
    curve.update()


def apply(shots=None):
    """Set up the requested cameras, or all five when shots is None."""
    if shots is None:
        shots = _MOVES
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid not in _MOVES:
            continue
        ob = bpy.data.objects.get('CAM_' + sid)
        if ob is None or ob.type != 'CAMERA':
            continue
        n, mm = _MOVES[sid][:2]
        ob.animation_data_clear()
        ob.constraints.clear()
        ob.rotation_mode = 'XYZ'
        data = ob.data
        data.animation_data_clear()
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.lens = mm
        data.shift_x = data.shift_y = 0
        data.dof.focus_object = None
        if sid in ('S1', 'S2'):
            data.dof.focus_distance = 8285 if sid == 'S1' else 140
        else:
            data.dof.use_dof = True
            data.dof.aperture_fstop = {'S3': 6.3, 'S4': 10, 'S5': 11}[sid]
        distances = []
        previous = None
        for i in range(13):
            f = 1 + round((n-1)*i/12)
            eye, quat, plane = _pose(sid, f)
            if sid in ('S3', 'S4'):
                # Work just behind the probe socket, or at the virtual image
                # behind the crown. Both are measured along the optical axis.
                distances.append((f, plane + (-.69 if sid == 'S3' else .65)))
            ob.location = eye
            angles = quat.to_euler('XYZ', previous) if previous else quat.to_euler('XYZ')
            ob.rotation_euler = angles
            previous = angles
            for field in ('location', 'rotation_euler'):
                ob.keyframe_insert(field, frame=f)
        # Insert transforms first so Blender's primary action slot contains
        # the six motion curves when the shot team takes over.
        for curve in ob.animation_data.action.fcurves:
            _key_tangents(curve)

        if sid == 'S5':
            # Stay on the book through the catch, then pull toward the sky.
            distances = [(1, .684), (84, .615), (98, .615), (111, .677),
                         (123, .926), (135, 1.586), (146, 2.87), (156, 3.55)]
        for f, distance in distances:
            data.dof.focus_distance = distance
            data.keyframe_insert('dof.focus_distance', frame=f)
