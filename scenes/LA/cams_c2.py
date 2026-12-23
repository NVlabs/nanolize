"""Two fixed heads. Only the focal plane follows the departing carrier."""

from math import cos, radians, sin

import bpy
from mathutils import Vector
import base


# Mount, yaw (CCW from east), elevation, focal length, film offsets, stop.
# Raise the frame on a level head. Keep the two verticals parallel
# and the foreground quiet across the full run of the title.
_LAGOON = ((765.1, -643.7, -20.95), 140., 0., 92., -.117, .1485, 5.6)
_ARM = ((-11.36, 16.48, 41.69), -28., -3.6, 30., 0., 0., 4.2)


def _head(camera, setup, sid):
    data = camera.data
    camera.animation_data_clear()
    data.animation_data_clear()
    camera.constraints.clear()
    camera.delta_rotation_euler = (0., 0., 0.)
    camera.delta_location = (0., 0., 0.)
    camera.rotation_mode = 'XYZ'
    pos, yaw, elevation, mm, sx, sy, stop = setup
    camera.location = pos
    camera.rotation_euler = (radians(90 + elevation), 0., radians(yaw - 90))
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = mm
    data.shift_x = sx
    data.shift_y = sy
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 8
    for f in (1, base.FRAMES[sid]):
        camera.keyframe_insert('location', frame=f)
        camera.keyframe_insert('rotation_euler', frame=f)
        data.keyframe_insert('lens', frame=f)
    if sid == 'S1':
        data.dof.focus_distance = 1000.
        return
    # Measure the focus in camera Z, accounting for the plate's travel
    # across the lens and the rotation of the three exposed barrels.
    forward = camera.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    for f in range(1, base.FRAMES[sid]+1):
        nose, yaw = base.carrier_pose(base.time_at(f, sid))
        centre = Vector(nose) + Vector((-sin(yaw), cos(yaw), 0.)) * .095
        data.dof.focus_distance = forward.dot(centre - camera.location)
        data.dof.keyframe_insert('focus_distance', frame=f)
    base.s.pad_shiver(camera, base.FRAMES[sid], base.T0[sid], site='tower')


def apply(shots=None):
    """Set up the specified camera IDs, or both if no selection is given."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (base.FRAMES if shots is None else shots):
        if sid not in ('S1', 'S2'):
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is not None:
            _head(camera, _LAGOON if sid == 'S1' else _ARM, sid)
