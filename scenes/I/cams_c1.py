"""A place between rocks. Camera coordinates are in metres in the LM frame.
Key the six existing cameras only. All times here are local editorial frames.
"""
from math import cos, radians, sin

import bpy
from mathutils import Euler, Quaternion, Vector

import base


def _glass(x, z, y=-0.0074):
    """A point relative to panel 4, x across and z up the tilted face."""
    return Vector(base.DSKY_POS) + base.P4_ROT @ Vector((x, y, z))


def _view(frame, eye, left, down, focus, aperture):
    # Local pan and tilt in degrees from straight out of the cabin.
    a, b = radians(left), radians(down)
    axis = Vector((sin(a) * cos(b), -cos(a) * cos(b), -sin(b)))
    return frame, eye, Vector(eye) + axis, focus, aperture


def _plans():
    # Each list uses shot frames. Columns give frame, eye, sight point,
    # focus (axial distance or point), f-number and optional roll in degrees.
    read = _glass(0.040, 0.033)
    pilot = (0.319, -1.673, 4.633)
    west = base.LM_EYE
    near_rule = (0.56, -1.78485, 4.97355)
    panel = Euler(base.PANEL12_ROT).to_matrix()
    warning = Vector(base.PANEL1) + panel @ Vector(base.QUANTITY_TILE)
    return {
        # The red cuff leads the eye to P63. Ease back to reveal the pane.
        'S1': (42, [
            (1, (-0.185, -1.107, 4.96), (0.111, -1.754, 4.568), read, 5.6, -4),
            (56, (-0.14, -1.04, 4.992), (0.119, -1.752, 4.585), read, 5.6, -3.5),
            (123, (-0.08, -0.942, 5.03), (0.129, -1.747, 4.62), read, 6.3, -2.3)
        ]),

        # Square up to the tilted glass and track the two ENTR presses.
        'S2': (63, [
            (1, _glass(0.071, 0.036, -0.56), _glass(0.004, 0.016), _glass(0.028, 0.037), 10),
            (22, _glass(0.067, 0.035, -0.549), _glass(0.004, 0.013), _glass(0.027, 0.033), 10),
            (41, _glass(0.052, 0.027, -0.537), _glass(0.002, 0.006), _glass(0.008, -0.031, -0.009), 11),
            (53, _glass(0.042, 0.022, -0.521), _glass(0.002, 0.005), _glass(0.008, -0.031, -0.009), 11),
            (60, _glass(0.035, 0.021, -0.491), _glass(0.002, 0.008), _glass(0.03, -0.01), 11),
            (66, _glass(0.026, 0.024, -0.45), _glass(0.002, 0.018), _glass(0.033, 0.027), 11),
            (74, _glass(0.015, 0.03, -0.407), _glass(0.002, 0.034), read, 11),
            (89, _glass(0.009, 0.033, -0.4), _glass(0.002, 0.035), read, 11),
            (91, _glass(0.008, 0.033, -0.399), _glass(0.002, 0.035), read, 11),
            (116, _glass(0.005, 0.022, -0.397), _glass(0.002, 0.0028), read, 11),
            (123, _glass(0.004, 0.022, -0.396), _glass(0.002, 0.0028), read, 11),
            (141, _glass(0.002, 0.032, -0.389), _glass(0.002, 0.035), read, 11),
        ]),

        # Come off the near ruling at 18. The very small pupil after the
        # change keeps the hairlines legible with the ground in focus.
        # Keep the eye fixed after alignment. Turn to follow the crater.
        'S3': (60, [
            (1, (0.4, -1.354, 5.037), (0.582, -1.79, 4.99), near_rule, 5.6),
            (7, (0.451, -1.391, 5.077), (0.588, -1.79, 4.982), near_rule, 4),
            (12, (0.523, -1.45, 5.145), (0.597, -1.79, 4.966), near_rule, 2.1),
            (16, (0.554, -1.484, 5.176), (0.604, -1.789, 4.963), near_rule, 1.9),
            (17, west, base.WEST_AIM, near_rule, 1.8),
            (18, west, base.WEST_AIM, 10, 88),
            (23, west, base.WEST_AIM, 10, 88),
            _view(53, west, 8.55, 36.95, 11, 86),
            _view(71, west, 10.0, 37.59, 12, 84),
            _view(106, west, 12.8, 37.68, 14, 80)
        ]),

        # Red hand, blue thumb, then the green confirmation.
        'S4': (43, [
            (1, (-0.066, -1.308, 4.86), (0.309, -1.647, 4.61), pilot, 5, -3.7),
            (21, (-0.074, -1.292, 4.87), (0.324, -1.643, 4.609), pilot, 5, -3.7),
            (32, (-0.09, -1.263, 4.873), (0.38, -1.63, 4.603), pilot, 5, -3.7),
            (45, (-0.105, -1.238, 4.875), (0.548, -1.594, 4.59), base.RATE_TIP, 4.5, -3.5),
            (53, (-0.107, -1.218, 4.881), (0.553, -1.59, 4.594), base.RATE_TIP, 4.5, -3.5),
            (67, (-0.095, -1.154, 4.912), (0.321, -1.657, 4.589), pilot, 5.6, -3),
            (80, (-0.069, -1.084, 4.946), (0.149, -1.721, 4.58), _glass(0.057, 0.073), 7.1, -2),
            (88, (-0.066, -1.078, 4.948), (0.148, -1.722, 4.579), _glass(0.057, 0.073), 7.1, -2)
        ]),

        # A clear patch comes up behind the rocks. The gauges take over.
        'S5': (37, [
            _view(1, (0.567, -1.548, 5.204), 19.8, 40.15, 10, 56),
            _view(6, (0.556, -1.547, 5.204), 21.85, 41.66, 10, 56),
            _view(11, (0.549, -1.545, 5.205), 22.98, 42.28, 10, 56),
            _view(29, (0.566, -1.535, 5.209), 19.7, 37.58, 10, 56),
            _view(51, (0.595, -1.515, 5.216), 15.1, 36, 10, 56),
            _view(70, (0.615, -1.5, 5.22), 9.0, 38.3, 10, 55),
            _view(89, (0.642, -1.513, 5.221), 0.3, 43.85, 10, 54),
            _view(109, (0.657, -1.524, 5.235), -2.1, 49.1, 10, 52),
            _view(116, (0.66, -1.516, 5.238), -2.6, 50.0, 9, 50),
            _view(124, (0.642, -1.463, 5.227), -3.7, 43.95, 5.4, 38),
            _view(133, (0.58, -1.375, 5.183), -8.0, 26.7, 1.22, 20),
            _view(144, (0.516, -1.317, 5.122), -12.8, 2.55, 0.7, 9.5),
            (156, (0.509, -1.32, 5.076), (0.37, -1.916, 5.231), warning, 4.5),
            (175, (0.504, -1.336, 5.064), (0.352, -1.917, 5.235), warning, 4.5)
        ]),

        # The shadow grows against the fixed diagonal. The same gate opens J.
        'S6': (base.SPLICE_LENS, [(f, base.RIGHT_EYE, base.RIGHT_AIM, 20, 32)
                                  for f in (1, 210)])
    }


def _install(camera, sid, lens, path):
    camera.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'QUATERNION'

    data = camera.data
    data.animation_data_clear()
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.shift_x = data.shift_y = 0
    data.lens = lens
    data.clip_start = 0.008
    data.clip_end = 1e9
    dof = data.dof
    dof.focus_object = None
    dof.use_dof = sid != 'S6'
    dof.aperture_blades = 9

    previous = None
    for frame, eye, target, focus, aperture, *roll in path:
        p = Vector(eye)
        q = (Vector(target) - p).to_track_quat('-Z', 'Y')
        if roll:
            q = q @ Quaternion((0, 0, 1), radians(roll[0]))
        if previous is not None and q.dot(previous) < 0:
            q.negate()
        previous = q
        camera.location = p
        camera.rotation_quaternion = q
        camera.keyframe_insert('location', frame=frame)
        camera.keyframe_insert('rotation_quaternion', frame=frame)

        if dof.use_dof:
            # Off-axis focus uses distance to a plane normal to the optical axis.
            if isinstance(focus, (int, float)):
                dof.focus_distance = focus
            else:
                dof.focus_distance = (Vector(focus) - p).dot(q @ Vector((0, 0, -1)))
            dof.aperture_fstop = aperture
            dof.keyframe_insert('focus_distance', frame=frame)
            dof.keyframe_insert('aperture_fstop', frame=frame)

    # Pick up the stone already moving at the cut, then let it run out.
    if sid == 'S5':
        for curve in camera.animation_data.action.fcurves:
            if curve.data_path == 'rotation_quaternion':
                curve.extrapolation = 'LINEAR'
                curve.keyframe_points[0].handle_left_type = 'VECTOR'
                curve.keyframe_points[0].handle_right_type = 'VECTOR'
                curve.update()

    # Step only the two optical curves. Eye motion is continuous at I282.
    if sid == 'S3':
        for curve in data.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                if key.co.x == 17:
                    key.interpolation = 'CONSTANT'


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    plans = _plans()
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (plans if shots is None else shots):
        if sid not in plans:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is not None:
            _install(camera, sid, *plans[sid])
