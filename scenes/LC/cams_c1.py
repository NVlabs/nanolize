"""Five fixed sockets, one tracking head. All distances are pad metres."""
from math import atan, atan2, hypot, pi

import bpy
import base as b

# Matching azimuth on the two roof comparisons.
_SLOPE = b.RIDGE[0] / b.RIDGE[1]

# Location, focal length, focus, stop, vertical shift, centre ray target.
# S1  One jacket rises between the jaws.
# S2  First use of the yellow roof as a gauge.
# S3  B flashes past the edge of the port.
# S4  A white column parts the banks.
_MOUNTS = {
    'S1': ((-13.23, 13.60, 4.72), 35., 13.2, 4., 0., (-1.84, -1.45, 5.75)),
    'S2': ((574., 14.5 - 574.*_SLOPE, -20.4),
           135., 605., 5.6, .22, (0., 14.5, 92.6)),
    'S3': ((-1.67, 13.96, 41.26), 28., 9., 6., 0., (-2.59, 5.28, 40.91)),
    'S4': (b.WATER, 76., 1000., 8., .10, (0., 27., 85.)),
}
# S5  Second use of the same roof. Pan and tilt from the east road.
# At the crossing, the horizontal viewing direction is perpendicular to
# the line joining the exit centre to the ridge. Neither gains height by
# being nearer. Hold scale through the cut.
_TRACK = ((457., 12.6 - 457.*_SLOPE, -20.9), 135., 497., 5.6, .28)
# Frame and pad Y,Z intercepted at X=0. Smaller Y centres the rocket.
_MARKS = (
    (1, 13.4, 122.8), (14, 13.8, 123.3), (25, 13.2, 124.7),
    (36, 12.6, 125.8), (46, 12.5, 129.2), (56, 11.3, 135.0),
    (65, 9.8, 144.), (76, 6.6, 158.), (87, 3.4, 174.8),
    (96, 3.7, 186.3), (105, 2.5, 195.5)
)


def _prepare(cam, mount):
    place, lens, focus, stop, shift = mount
    cam.animation_data_clear()
    for constraint in list(cam.constraints):
        cam.constraints.remove(constraint)
    cam.rotation_mode = 'XYZ'
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.delta_location = (0., 0., 0.)
    cam.location = place
    data = cam.data
    data.animation_data_clear()
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = lens
    data.shift_x, data.shift_y = 0., shift
    data.dof.focus_object = None
    data.dof.focus_distance = focus
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 9
    data.dof.use_dof = True


def _aim(cam, target, frame):
    x, y, z = (a - v for a, v in zip(target, cam.location))
    rise = atan(cam.data.shift_y * 36. / cam.data.lens)
    cam.rotation_euler = (pi*.5 + atan2(z, hypot(x, y)) - rise, 0., atan2(-x, y))
    cam.keyframe_insert('rotation_euler', frame=frame)


def apply(shots=None):
    """Set up these shot IDs only. Unknown or absent cameras are harmless."""
    if shots is None:
        shots = b.CLOCK
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in _MOUNTS and sid != 'S5':
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None or cam.type != 'CAMERA':
            continue
        _, n, t0, rate = b.CLOCK[sid]
        _prepare(cam, _TRACK if sid == 'S5' else _MOUNTS[sid][:5])
        for f in (1, n):
            cam.keyframe_insert('location', frame=f)
            cam.data.keyframe_insert('lens', frame=f)
        if sid == 'S5':
            for f, y, z in _MARKS:
                _aim(cam, (0., y, z), f)
            # Cut away with the head still moving.
            for fc in cam.animation_data.action.fcurves:
                if fc.data_path == 'rotation_euler':
                    fc.keyframe_points[-1].handle_left_type = 'VECTOR'
                    fc.update()
        else:
            for f in (1, n):
                _aim(cam, _MOUNTS[sid][-1], f)
            if sid in ('S1', 'S3'):
                b.s.pad_shiver(cam, n, t0, slow=rate/24.,
                               site='deck' if sid == 'S1' else 'tower',
                               seed=506 if sid == 'S1' else 508)
