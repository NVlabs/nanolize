"""Camera animation for A shots S2 and S3 in local frames."""

from math import cos, pi, radians, sin

import bpy
from mathutils import Vector

import base


# Each shot has a fixed focal length (mm), f-stop, roll (degrees) and marks.
# A mark gives the local frame, eye (s, t, h), pan aft of starboard (degrees),
# tilt above horizontal (degrees) and a point in the plane of sharp focus.
_PATHS = {
    # Find the moving tip first. Begin the pull to the cheek at the snap.
    'S1': (49, 2.8, 0, [
        (1,  (11.69, -13.10, 1.38), -39.07, 14.02, base.RIBBONS[0]),
        (15, (12.49, -12.94, 1.48), -36.94, 13.75, base.RIBBONS[0]),
        (29, (13.37, -12.77, 1.58), -34.67, 13.41, (1.30, -0.20, 3.78)),
        (43, (14.02, -12.52, 1.66), -33.41, 13.61, (8.23, -1.10, 5.62)),
        (56, (14.28, -12.18, 1.78), -32.94, 13.95, base.NAME),
        (72, (14.46, -11.58, 1.92), -32.24, 14.57, base.NAME),
        (98, (14.53, -10.59, 2.12), -31.69, 15.23, base.NAME),
    ]),
    # Let the concrete change under a nearly fixed roof line.
    'S2': (33, 4.0, 0, [
        (1,   (-7.93, -45.65, 1.85), 33.77, 4.77, (19, -1.0, 5.6)),
        (71,  (-7.32, -44.77, 2.28), 33.66, 4.23, (32, -0.4, 6.4)),
        (126, (-7.05, -44.26, 2.58), 33.52, 3.84, (35,  0.0, 6.9)),
    ]),
    # Look along the stations from forward of both shoulders.
    'S3': (60, 2.2, 18.3, [
        (1,  (28.4167, -4.9802, 14.3284), 58.80, -38.65, (37.60, 0, 6.81)),
        (42, (28.5910, -4.8304, 14.1436), 58.65, -38.72, (35.78, 0, 6.69)),
        (84, (28.7705, -4.6753, 13.9419), 58.50, -38.79, (35.50, 0, 6.60)),
    ]),
    # Cross the reflection of the mast in the slot at f65. Finish on the glass.
    'S4': (87, 9.5, 6, [
        (1,   (34.917032, -0.521994, 7.628630), 45.8391, -53.1189, (35.407, -0.040, 6.624)),
        (16,  (34.926792, -0.532394, 7.619910), 45.4717, -53.2147, (35.464, -0.098, 6.619)),
        (31,  (34.942872, -0.547154, 7.603710), 44.8198, -52.9626, (35.535, -0.054, 6.622)),
        (52,  (34.975170, -0.570559, 7.566351), 40.8597, -51.6734, (35.481,  0.022, 6.623)),
        (65,  (34.997816, -0.583500, 7.537478), 38.0911, -51.1615, (35.466,  0.014, 6.613)),
        (70,  (35.007066, -0.588163, 7.525203), 37.3561, -50.8825, (35.446,  0.009, 6.612)),
        (84,  (35.034562, -0.600287, 7.487375), 36.2050, -49.9450, (35.414, -0.032, 6.619)),
        (98,  (35.060002, -0.609587, 7.450895), 36.4500, -48.9400, (35.523, -0.054, 6.616)),
        (112, (35.080216, -0.615900, 7.421078), 36.9090, -48.6020, (35.550, -0.046, 6.600)),
        (126, (35.091866, -0.619162, 7.403603), 37.1540, -48.1949, base.CATCH),
        (139, (35.092575, -0.619353, 7.402534), 37.1059, -48.1694, base.CATCH),
    ]),
}


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = _PATHS
    elif isinstance(shots, str):
        shots = [shots]

    for sid in shots:
        if sid not in _PATHS:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None:
            continue

        lens, fstop, roll, rows = _PATHS[sid]
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.lens = lens
        data.shift_x = data.shift_y = 0
        dof = data.dof
        dof.use_dof = True
        dof.focus_object = None
        dof.aperture_fstop = fstop
        dof.aperture_blades = 8

        for frame, eye, pan, tilt, mark in rows:
            y, p = radians(pan), radians(tilt)
            cam.location = base.W(eye)
            cam.rotation_euler = (pi / 2 + p, 0, base.YAW - y)
            if roll:
                cam.rotation_euler.rotate_axis('Z', radians(roll))

            # Measure focus along the optical axis, including for off-centre marks.
            axis = Vector((cos(p) * sin(y), cos(p) * cos(y), sin(p)))
            dof.focus_distance = (Vector(mark) - Vector(eye)).dot(axis)
            cam.keyframe_insert(data_path='location', frame=frame)
            cam.keyframe_insert(data_path='rotation_euler', frame=frame)
            data.keyframe_insert(data_path='dof.focus_distance', frame=frame)

        if sid == 'S1':
            # Enter already moving at 73% of the average speed to the second key.
            for curve in cam.animation_data.action.fcurves:
                a, b = curve.keyframe_points[:2]
                a.handle_right_type = 'FREE'
                a.handle_right = a.co + (b.co - a.co) / 3
                a.handle_right.y = a.co.y + (b.co.y - a.co.y) * 0.242
                curve.update()
