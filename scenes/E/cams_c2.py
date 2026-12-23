"""Columbia, bars 31–35. Four mounting points for one spherical prime."""
import bpy
from mathutils import Vector
import base


# Mount xyz and sightline xz at the middle pane in mm, stop, focus in m,
# first and last frame of the focus pull. The mount stays put on beat three.
_SETUPS = {
    # The little white index stays the same size as Earth falls away.
    'S1': ((69, -398, -71), (60, -79), 30, .304, 2, 19),
    # One bright world between the curl of paper and the loose end.
    'S2': ((-57, -602, 3), (-32, -26), 27, None, 0, 0),
    # The two sides of one dark body, revealed by the hidden Sun.
    'S3': ((-7.5, -335, 24), (-24, 2), 29, None, 0, 0),
    # A cut edge of rock against the cut edge of the port.
    'S4': ((76, -225, -62), (44, -56), 28, .148, 3, 20),
}


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = _SETUPS
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in _SETUPS:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None or cam.type != 'CAMERA':
            continue
        cam.animation_data_clear()
        cam.constraints.clear()
        data = cam.data
        data.animation_data_clear()
        eye, sight, stop, near, start, end = _SETUPS[sid]
        cam.location = .001 * Vector(eye)
        target = .001 * Vector((sight[0], 0., sight[1]))
        cam.rotation_mode = 'XYZ'
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = base.GATE
        data.lens = base.LENS
        data.clip_start, data.clip_end = .004, 1e9
        last = base.TAKES[sid]
        for frame in (1, last):
            cam.keyframe_insert('location', frame=frame)
            cam.keyframe_insert('rotation_euler', frame=frame)
            data.keyframe_insert('lens', frame=frame)

        dof = data.dof
        dof.focus_object = None
        dof.use_dof = True
        dof.aperture_fstop = stop
        dof.aperture_blades = 8
        far = 16.
        frames = [1, last] if near is None else [1, *range(start, end+1), last]
        for frame in frames:
            # Ease in reciprocal distance, to change the diameter of the
            # defocus circle smoothly all the way out to the sky.
            power = 1. / far
            if near is not None:
                t = min(1., max(0., (frame-start) / (end-start)))
                power += (1./near - power) * (1. - t*t*(3.-2.*t))
            dof.focus_distance = 1. / power
            dof.keyframe_insert('focus_distance', frame=frame)
        for curve in data.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = 'LINEAR'
