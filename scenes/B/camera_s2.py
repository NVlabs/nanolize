"""Camera animation for B shots S2 in local frames."""
import bpy
import base


def _pose(sid, f):
    """Return eye, aim, lens (mm), focus distance (m) and f-number."""
    b = base.beat_frame(sid, f)
    ease = base.smooth

    def jet(*xyz):
        return base.aircraft_point(b, *xyz)

    if sid == 'S1':
        # Leave the clover glint in place at the cut. Settle most of the move
        # by the third beat so the tiny slots stay sharp through the shutter.
        u = .795 * ease(-1, 31, f) + .205 * ease(-7, 94, f)
        eye = jet(49.6 + .394*u, 5.995 + .07*u, -.916 - .104*u)
        aim = jet(base.LIP_X, 6.1825 - .216*u, -1.2335 - .066*u)

        # Rack in dioptres to the inboard screws on the outer pipe. Use axial
        # distances because the glint and the screw are both off axis.
        rack = ease(9, 32, f)
        axis = (aim - eye).normalized()
        deep = (jet(*base.CATCH) - eye).dot(axis)
        near = (jet(base.HEAD_X, 5.766, -1.225) - eye).dot(axis)
        focus = 1 / ((1 - rack)/deep + rack/near)
        return eye, aim, 54., focus, 2.8

    if sid == 'S2':
        # A single pan from the apron. Hold the fin across the windsock,
        # then lead towards the nose as the aeroplane begins to rotate.
        eye = base.ground_point(b, -113.5, 1349.5, 10.4)
        u = ease(39, 73, f)
        aim = jet(45.2 - 15.9*u, 0., .95 - .76*u)
        lens = 135. - 25. * ease(35, 63, f)
        return eye, aim, lens, (jet(*base.FIN_REG) - eye).length, 3.5

    if sid == 'S3':
        # Ride with the mains. Settle just above the runway and take up only
        # half the lift in the tilt, preserving the strip beneath the tyres.
        lift = base.clearance(b)
        u = ease(-16, 66, f)
        eye = base.world(9.23 - .27*u, -4.81 + .26*u, .46 - .31*u)
        aim = base.world(3.84, .16, .71 - .042*u + .49*lift)
        focus = (base.world(4.26, -.34, .54 + lift) - eye).length
        return eye, aim, 65., focus, 3.8

    # S4. Low across the field. Let the white fold pass before tightening
    # gently on the receding aircraft. Leave the two wakes in the lower left.
    eye = base.ground_point(b, 198., 1778., 1.40)
    u = ease(24, 84, f)
    lift = base.clearance(b)
    aim = base.world(0., 7.8 - 8.8*u, 7.6 + .66*lift - 2.15*u)
    focus = (base.world(0., 3., 6. + lift) - eye).length
    return eye, aim, 102. + 29. * ease(19, 78, f), focus, 5.6


def apply(shots=None):
    """Set up the requested cameras, or all four when shots is None."""
    if shots is None:
        shots = base.LENGTHS
    elif isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid not in ('S1', 'S2', 'S3', 'S4'):
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None:
            continue
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.dof.use_dof = True
        data.dof.focus_object = None

        # One extra frame either side of each cut for the shutter. Bake in
        # local shot time, matching the linear keys of the moving field.
        for f in range(0, base.LENGTHS[sid] + 2):
            eye, aim, lens, focus, stop = _pose(sid, f)
            cam.location = eye
            rotation = (aim - eye).to_track_quat('-Z', 'Y')
            cam.rotation_euler = rotation.to_euler('XYZ', cam.rotation_euler)
            data.lens = lens
            data.dof.focus_distance = focus
            data.dof.aperture_fstop = stop
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_euler', frame=f)
            if sid in ('S2', 'S4'):
                data.keyframe_insert('lens', frame=f)
            data.dof.keyframe_insert('focus_distance', frame=f)
        for block in (cam, data):
            for curve in block.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'
