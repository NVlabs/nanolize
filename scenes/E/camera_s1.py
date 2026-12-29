"""Camera animation for E shots S1 in local frames."""
import bpy
from mathutils import Vector
import base

# Lens (mm), stop, two ends (mount, aft, down). All moves ride with 001.
_PATHS = {
    # A highlight breaks at one joint.
    'S1': (65., 22.,
           ((31.649, -5.277, -.414), 44.60, 16.30),
           ((31.730, -5.327, -.414), 43.40, 18.13)),
    # The west has gone blue already.
    'S2': (20., 10.,
           ((21.385, -1.435, .755), 39.25, 15.15),
           ((21.385, -1.435, .755), 40.89, 13.63)),
    # A white head passes its grey neighbour.
    'S3': (71., 8.,
           ((24.265, -1.48, .431), 26.32, 13.66),
           ((24.265, -1.48, .431), 27.96, 13.41)),
    # Track just ahead on starboard. The last light makes it to the nose.
    'S4': (35., 5.6,
           ((-10.30, 54.0, 14.10), 30.73, 10.36),
           ((-9.50, 52.2, 13.68), 30.61, 10.25)),
    # The wing gives the frame to the horizon.
    'S5': (44., 8.,
           ((38.94, -8.63, -.230), 52.65, 4.335),
           ((38.94, -8.63, -.230), 52.73, 4.450)),
}

_FOCUS_M = {'S2': 3.65, 'S3': 26600., 'S4': 58., 'S5': 6.2}
_SETTLED = 154  # S4, before the first glint goes out at 157.


def _ease(t):
    return t * t * (3 - 2 * t)


def _focus_joint(cam, frame):
    # Stay with the rub as the reflected stripe crosses it. Follow the
    # surface out to the seam for the cut. Focus is axial at this distance.
    pull = _ease(max(0., min(1., (frame - 40.) / 39.)))
    mark = base.port(5.646, .229).lerp(base.P1, .05 + .91 * pull)
    axis = -cam.rotation_euler.to_matrix().col[2]
    dof = cam.data.dof
    dof.focus_distance = (base.world(mark) - cam.location).dot(axis)
    dof.keyframe_insert(data_path='focus_distance', frame=frame)


def _take(cam, sid, lens, stop, start, end):
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data = cam.data
    data.animation_data_clear()
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = lens
    data.clip_start = .012
    data.clip_end = 1200000.
    data.shift_x = data.shift_y = 0.
    dof = data.dof
    dof.focus_object = None
    dof.use_dof = True
    dof.aperture_fstop = stop
    dof.aperture_blades = 8
    if sid in _FOCUS_M:
        dof.focus_distance = _FOCUS_M[sid]

    total = base.FRAMES[sid]
    p0, a0, d0 = start
    p1, a1, d1 = end
    p0, p1 = Vector(p0), Vector(p1)
    last_move = _SETTLED if sid == 'S4' else total
    # Leave a trace of travel through the cuts. S4 comes to rest completely.
    # Bake the non-linear aim and focus to ordinary Blender keys.
    for frame in sorted(set(range(1, last_move, 3)) | {last_move, total}):
        t = min(1., (frame - 1) / (last_move - 1))
        u = _ease(t)
        if sid != 'S4':
            u = .22 * t + .78 * u
        cam.location = base.world(p0.lerp(p1, u))
        cam.rotation_euler = base.aim(a0 + (a1 - a0)*u, d0 + (d1 - d0)*u)
        cam.keyframe_insert(data_path='location', frame=frame)
        cam.keyframe_insert(data_path='rotation_euler', frame=frame)
        if sid == 'S1':
            _focus_joint(cam, frame)
    for owner in (cam, data):
        if owner.animation_data and owner.animation_data.action:
            for curve in owner.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in _PATHS if shots is None else shots:
        if sid not in _PATHS:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is not None:
            _take(cam, sid, *_PATHS[sid])
