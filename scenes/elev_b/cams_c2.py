"""On the frame · c2. World metres, local shot frames, 36 mm horizontal gate."""
import bpy
from mathutils import Vector

import base


# Start and end of the dolly, start and end of the sight line (None holds
# the initial angle), prime, f-number, focus marks, last frame of travel.
_MOVES = {
    'S1': (
        (-34.75, -11.12, -19.50), (-33.25, -10.64, -18.66),
        (0, 0, 3.23), (0, 0, 2.95),
        24, 4, 37.25, 36.90, 84,
    ),
    'S2': (
        (-18.17, -2.00, 101.60), (-17.89, -4.35, 97.50),
        (-2.54, -1.39, 4.0), None,
        135, 8, 99.40, 92.85, 156,
    ),
    'S3': (
        (-4.45, -5.771, 4.974), (-4.37, -5.702, 4.951),
        (-2.177, -4.282, 4.544), (-2.177, -4.282, 4.433),
        40, 8, 2.60, 2.34, 58,
    ),
}


def apply(shots=None):
    """Key the selected existing cameras. With no selection, key all three."""
    if shots is None:
        shots = _MOVES
    elif isinstance(shots, str):
        shots = (shots,)

    for sid in shots:
        if sid not in _MOVES:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None:
            continue
        data = cam.data
        cam.animation_data_clear()
        cam.constraints.clear()
        data.animation_data_clear()
        cam.rotation_mode = 'QUATERNION'

        start, end, mark, finish, mm, stop, start_focus, end_focus, last = _MOVES[sid]
        start, end, mark = Vector(start), Vector(end), Vector(mark)
        if finish is None:
            # S2: east up, north left. Preserve the coast's position. Only
            # translation of the camera uncovers the Sun beside the radiator.
            fixed_angle = base.camera_rotation(start, mark, (1, 0, 0))
        else:
            finish = Vector(finish)

        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.lens = mm
        data.clip_start = 0.025
        data.clip_end = 1e9
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_fstop = stop
        data.dof.aperture_blades = 9

        for frame in range(1, base.FRAMES[sid] + 1):
            u = min(1.0, (frame - 1) / (last - 1))
            if sid == 'S2':
                # Hold the shadow across the disc until about f100.
                u *= 0.65 + 0.35 * u
            travel = u * u * (3 - 2 * u)
            cam.location = start.lerp(end, travel)
            aim = travel
            focus = start_focus + travel * (end_focus - start_focus)
            if sid == 'S3':
                # Leave room above the open jaw through the cushion. Follow
                # the bow down, then shift 15 cm of the pull to the near glass.
                t = min(1.0, max(0.0, (frame - 24) / 34))
                aim = t * t * (3 - 2 * t)
                p = min(1.0, max(0.0, (frame - 46) / 16))
                focus += 0.15 * (travel - p * p * (3 - 2 * p))

            if finish is None:
                cam.rotation_quaternion = fixed_angle
            else:
                # In S1 both marks lie exactly on the vertical splice axis.
                target = mark.lerp(finish, aim)
                cam.rotation_quaternion = base.camera_rotation(cam.location, target, (0, 0, 1))
            data.dof.focus_distance = focus
            cam.keyframe_insert('location', frame=frame)
            cam.keyframe_insert('rotation_quaternion', frame=frame)
            data.keyframe_insert('dof.focus_distance', frame=frame)

        # The ease is already sampled. Interpolate across the shutter interval.
        for owner in (cam, data):
            for curve in owner.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'
