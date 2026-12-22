"""Sounding • C2. Ship coordinates in metres, +Z dorsal. No scene edits on import."""
import math

import bpy
from mathutils import Quaternion, Vector


# Frames, fixed lens in mm, roll in degrees, f-number, focus marks in metres,
# camera positions at both cuts, and world points on the optical axis at both cuts.
_MOVES = {
    # Leave the shadow almost fixed. Find the ship below the approaching wing.
    'S1': (216, 41, -13, 8, (8400, 8400),
           (1525, -8102, 834), (1840, -8069, 434),
           (-4240, 480000, 5620), (-2130, 480000, -1680)),

    # Look down the near chord, through the wheel, towards the tanks.
    'S2': (144, 37, 8, 5.6, (147, 129),
           (-250.5, 88.85, 41.9), (-231.5, 88, 41.6),
           (-138, -7, -0.15), (-126, -7, -3.52)),

    # The hoop slips left while P01 moves right. Only the pickup crosses the gas.
    'S3': (108, 48, 16.5, 8, (10.1, 10.6),
           (-36.29, 2.27, 2.175), (-36.21, 2.88, 2.175),
           (-39, 10.66, 0.052), (-39, 10.5, 0.021)),

    # Match P01 to the reflected shadow at (0.743, 0.358) from top left.
    'S4': (96, 68, -4, 8, (3.895, 3.08),
           (-0.47, 3.835, -0.565), (0.222, 3, -0.747),
           (0.3263, 0.77, -0.2034), (0.0875, 0.77, -0.1815)),

    # Back off with the book so the keeper and the lock trace share the last beat.
    'S5': (156, 25.5, 6.75, 10, (0.69, 3.2),
           (-0.035, -0.815, 0.168), (-0.029, -0.993, 0.129),
           (-0.1934, 0.72, -0.1121), (0.0521, 0.72, 0.0074)),
}


def _ease(block):
    """Cubic track with 45% of mean speed through each cut."""
    for curve in block.animation_data.action.fcurves:
        a, b = curve.keyframe_points
        step = (b.co - a.co) / 3
        step.y *= 0.45
        for key in (a, b):
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'FREE'
            key.handle_left = key.co - step
            key.handle_right = key.co + step
        curve.update()


def _focus(data, sid, stop, marks, end):
    dof = data.dof
    dof.focus_object = None
    dof.aperture_fstop = stop
    dof.aperture_blades = 9
    dof.use_dof = sid in ('S3', 'S4', 'S5')
    dof.focus_distance = marks[0]
    if not dof.use_dof:
        return

    if sid == 'S5':
        # Hold through the catch. Ease in diopters for a gentle transfer of
        # sharpness to the window, then leave ten frames on the far mark.
        for frame in (95, 105, 115, 126, 136, 146):
            u = (frame - 95) / 51
            blend = u * u * (3 - 2 * u)
            dof.focus_distance = 1 / ((1 - blend) / marks[0] + blend / marks[1])
            data.keyframe_insert('dof.focus_distance', frame=frame)
        curve = data.animation_data.action.fcurves[0]
        for key in curve.keyframe_points:
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
        curve.update()
    else:
        for frame, mark in zip((1, end), marks):
            dof.focus_distance = mark
            data.keyframe_insert('dof.focus_distance', frame=frame)
        _ease(data)


def apply(shots=None):
    """Set up the requested shot IDs, or all five when shots is None."""
    if isinstance(shots, str):
        shots = [shots]
    for sid in (_MOVES if shots is None else shots):
        if sid not in _MOVES:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None or cam.type != 'CAMERA':
            continue

        frames, mm, roll, stop, marks, p0, p1, aim0, aim1 = _MOVES[sid]
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        data.lens = mm
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36

        prev = None
        bank = Quaternion((0, 0, 1), math.radians(roll))
        for frame, pos, aim in ((1, p0, aim0), (frames, p1, aim1)):
            cam.location = pos
            rotation = (Vector(aim) - Vector(pos)).to_track_quat('-Z', 'Y') @ bank
            # Keep Euler angles continuous when looking back into the bow.
            prev = rotation.to_euler('XYZ', prev) if prev is not None else rotation.to_euler('XYZ')
            cam.rotation_euler = prev
            cam.keyframe_insert('location', frame=frame)
            cam.keyframe_insert('rotation_euler', frame=frame)
        _ease(cam)
        _focus(data, sid, stop, marks, frames)
