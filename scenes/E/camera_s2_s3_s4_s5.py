"""Camera animation for E shots S2 and S3 and S4 and S5 in local frames."""
from math import atan, radians, sin, cos, tan
import bpy
from mathutils import Vector, Quaternion
import base

# ---------------------------------------------------------------- the setups
def _skin(s, u, h):
    """A point h metres above the upper port skin, s outboard, u aft of the leading edge."""
    x = base.LE(s) + u
    return (x, -s, base.Z(x, s) + h)


P1 = ('jet', (32.150, -5.710, -.574))      # the joint of S1
NAV = ('jet', (44.50, -12.28, -1.42))      # port lamp
SPEC = {
    'S1': dict(fstop=22., focus=P1, sway=.0004, keys=(
        (0., _skin(5.24, .82, .125), P1, (.40, .50), 55.),
        (1., _skin(5.28, .82, .125), P1, (.46, .52), 55.))),
    'S2': dict(sway=.0004, keys=(
        (0., (25.3, -3.1, .6), ('ang', 36.4, 6.0), (.47, .36), 15.),
        (1., (25.3, -3.1, .6), ('ang', 38.0, 6.0), (.47, .36), 15.))),
    'S3': dict(sway=.0003, keys=(
        (0., (17.5, -1.472, .41), ('ang', 22.4, 13.7), (.42, .57), 70.),
        (1., (17.5, -1.472, .41), ('ang', 24.8, 14.0), (.42, .57), 70.))),
    'S4': dict(sway=.0010, swing=60., keys=(
        (0., (66., 50., 19.), ('jet', (-1., 0., 0.)), (.86, .39), 38.),
        (1., (67., 50., 18.6), ('jet', (-1., 0., 0.)), (.86, .39), 38.))),
    'S5': dict(sway=.0003, keys=(
        (0., (36.8, -7.5, -.20), NAV, (.38, .63), 50.),
        (1., (36.8, -7.5, -.20), NAV, (.38, .66), 50.))),
}

# ---------------------------------------------------------------- mechanics
def _direction(pos, target):
    if target[0] == 'jet':
        return (base.world(target[1]) - base.world(pos)).normalized()
    a, d = radians(target[1]), radians(target[2])
    return base.world((sin(a), -cos(a), -tan(d))).normalized()


def _rotation(pos, target, uv, lens):
    """Level camera rotation that puts the target at frame position uv."""
    q = _direction(pos, target).to_track_quat('-Z', 'Y')
    yaw = atan((uv[0] - .5) * 36. / lens)
    pitch = atan((uv[1] - .5) * 20.25 / lens)
    q = q @ Quaternion((0, 1, 0), yaw) @ Quaternion((1, 0, 0), pitch)
    fwd = q @ Vector((0, 0, -1))
    return fwd.to_track_quat('-Z', 'Y').to_euler()


def _ease(curves, linear):
    for fc in curves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR' if linear else 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        fc.update()


def _sway(curves, amp, swing, seed):
    """A mount that is not mathematically still: noise F-curve modifiers
    (stored in the file, no Python at render time) on pitch and yaw."""
    for fc in curves:
        if fc.data_path != 'rotation_euler' or fc.array_index == 1:
            continue
        for scale, gain in ((swing, 1.), (swing * .23, .3)):
            m = fc.modifiers.new('NOISE')
            m.scale = scale
            m.strength = 2. * amp * gain
            m.phase = seed * 1.7 + fc.array_index * 31. + scale
            m.depth = 1


def _one(sid, spec):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or cam.type != 'CAMERA':
        return
    n = base.FRAMES.get(sid)
    if not n:
        return
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    for c in list(cam.constraints):
        cam.constraints.remove(c)
    cam.parent = None
    cam.rotation_mode = 'XYZ'
    cam.scale = (1, 1, 1)
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.clip_start = spec.get('clip', .012)
    data.clip_end = max(data.clip_end, 1200000.)
    prev = None
    for u, pos, target, uv, lens in spec['keys']:
        f = 1 + round(u * (n - 1))
        cam.location = base.world(pos)
        e = _rotation(pos, target, uv, lens)
        if prev is not None:
            e.make_compatible(prev)
        prev = e.copy()
        cam.rotation_euler = e
        data.lens = lens
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.keyframe_insert('lens', frame=f)
        if 'focus' in spec:
            data.dof.focus_distance = (base.world(spec['focus'][1]) - base.world(pos)).length
            data.dof.keyframe_insert('focus_distance', frame=f)
    for idb in (cam, data):
        if idb.animation_data and idb.animation_data.action:
            try:
                curves = list(idb.animation_data.action.fcurves)
            except Exception:
                curves = []
            _ease(curves, spec.get('linear', True))
            if idb is cam and spec.get('sway'):
                _sway(curves, spec['sway'], spec.get('swing', 28.), sum(map(ord, sid)))
    if 'focus' in spec:
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_fstop = spec.get('fstop', 11.)
        data.dof.aperture_blades = 8
    else:
        data.dof.use_dof = False


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = list(SPEC)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        spec = SPEC.get(sid)
        if spec is None:
            continue
        try:
            _one(sid, spec)
        except Exception as err:  # never stop the build for one camera
            print('Camera: %s failed: %r' % (sid, err))
