"""The first mark | camera proposal c1. Distances in metres.

Each pose is an optical centre, compass heading and elevation in degrees.
A fixed 36 mm horizontal gate. The world stays level, even near the zenith.
"""
import math
import bpy

# Last frame, focal length, focus distance, iris, first and last poses.
_SETUPS = {
    # The fork catches daylight above the still-dark quay.
    'S1': (88, 54, 910, 5.6,
           ((-762, -501.4, 46.6), 52.55, 1.15),
           ((-761, -503.6, 46.6), 52.40, 1.15)),
    # The sealed load and its small, illuminated departure row.
    'S2': (68, 26, 18.4, 4,
           ((11.58, -20.50, 8.31), -21.94, 9.68),
           ((11.36, -20.26, 8.31), -21.65, 9.87)),
    # The nicked zero lifts past the fixed proof windows.
    'S3': (88, 39, 12.1, 4,
           ((-1.54, -15.26, 14.73), 0, 0),
           ((-1.54, -15.26, 14.73), 0, 0)),
    # A handrail steadies the eye as the car dwindles to a mark.
    'S4': (140, 27, 8, 14,
           ((0, -11.91, 176.756), 0, 71.67),
           ((0, -11.91, 176.756), 0, 75.98)),
}


def apply(shots=None):
    """Set up only the requested cameras, or the whole sequence by default."""
    if shots is None:
        shots = _SETUPS
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in _SETUPS:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is None or camera.type != 'CAMERA':
            continue
        end, mm, focus, fstop, first, last = _SETUPS[sid]
        camera.animation_data_clear()
        camera.constraints.clear()
        camera.rotation_mode = 'XYZ'
        gate = camera.data
        gate.animation_data_clear()
        gate.type = 'PERSP'
        gate.sensor_fit = 'HORIZONTAL'
        gate.sensor_width = 36
        gate.shift_x = gate.shift_y = 0
        gate.lens = mm
        gate.clip_start = .04
        gate.clip_end = 1e7
        dof = gate.dof
        dof.use_dof = True
        dof.focus_object = None
        dof.focus_distance = focus
        dof.aperture_fstop = fstop
        dof.aperture_blades = 9
        keys = [(1, first), (end, last)]
        # Take up most of the tilt while the car is close. Ease off as
        # it recedes, leaving upward screen travel through the splice.
        if sid == 'S4':
            keys.insert(1, (64, (first[0], 0, 74.32)))
        for frame, (pos, bearing, elevation) in keys:
            camera.location = pos
            camera.rotation_euler = (math.radians(90 + elevation),
                                     0, -math.radians(bearing))
            camera.keyframe_insert(data_path='location', frame=frame)
            camera.keyframe_insert(data_path='rotation_euler', frame=frame)
        for curve in camera.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
            curve.update()
