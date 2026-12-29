"""Camera animation for D shots S1 and S3 in local frames."""

import bpy
from mathutils import Vector
import base


def _setup(sid):
    # Focal length, f-number, then keys (frame, entrance pupil, aim, focus).
    if sid == 'S1':
        # The blue at RADAR_BLUE holds at .420, .460 while the backs part.
        return 26., 4.8, [
            (1,  (8.313, .112, .571), (6.63, .030, -.065), base.RADAR),
            (43, (8.116, .064, .492), (6.63, .005, -.058), base.RADAR),
            (70, (8.073, .053, .475), (6.63, .000, -.056), base.RADAR),
        ]

    if sid == 'S2':
        # Go with the point down the column, leave the focus on the discrepancy.
        p = base.sheet
        return 110., 8.5, [
            (1,  (8.051, .145, .559), p(-.009, .027), p(.022, .051)),
            (29, (8.071, .174, .528), p(-.009, .014), p(.007, .003)),
            (43, (8.077, .182, .519), p(-.009, .013), p(.004, .000)),
            (70, (8.079, .185, .516), p(-.009, .013), base.NOTE),
        ]

    if sid == 'S3':
        # Place the real reflection first. Move on the ray to the stationary
        # 2.05 mark so that only the hand and the pointer travel across it.
        d = base.dial
        eye = base.reflection_camera(.337, d(-.0028, -.0188))
        tick = base.needle_tip(2.05, r=.04050, d=base.SCALE_D)
        axis = (tick - eye).normalized()
        aim = d(.0025, -.014, -.007)
        # One plane through the lower scale and the crowns of the drums.
        focus = d(-.017, -.019, -.008)
        return 96., 32., [
            (frame, eye + axis * travel, aim + axis * travel, focus)
            for frame, travel in [(1, 0.), (35, .008), (57, .0108), (84, .011)]
        ]


def apply(shots=None):
    """Replace only the requested camera moves. With no selection set all three."""
    if shots is None:
        shots = base.FRAMES
    elif isinstance(shots, str):
        shots = (shots,)

    for sid in shots:
        setup = _setup(sid)
        if setup is None:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is None:
            continue

        lens, stop, path = setup
        data = camera.data
        camera.animation_data_clear()
        data.animation_data_clear()
        camera.constraints.clear()
        camera.rotation_mode = 'XYZ'
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.lens = lens
        data.shift_x = data.shift_y = 0.
        data.clip_start = .004
        data.clip_end = 1.2e6
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_fstop = stop
        data.dof.aperture_blades = 8

        for frame, eye, aim, focus in path:
            forward = (Vector(aim) - Vector(eye)).normalized()
            camera.location = eye
            camera.rotation_euler = forward.to_track_quat('-Z', 'Y').to_euler('XYZ', camera.rotation_euler)
            camera.keyframe_insert('location', frame=frame)
            camera.keyframe_insert('rotation_euler', frame=frame)
            # Focus distance is axial, including when the subject is off centre.
            data.dof.focus_distance = (Vector(focus) - Vector(eye)).dot(forward)
            data.keyframe_insert('dof.focus_distance', frame=frame)
