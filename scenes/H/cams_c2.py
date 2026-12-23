"""The answer. Three fixed focal lengths, a short track at each position."""
import bpy
from mathutils import Vector
import base

# Lens (mm), f-number, settle frame, two track marks and two look points.
# S3 marks are relative to the laminate directly under the switch.
_SETUPS = {
    # Rise past the end of the rear console as the view tilts down the grid.
    'S1': (112, 2.8, 55,
           (-4.515, -16.270, 1.299), (-4.585, -15.965, 1.524),
           (-1.632, 0, 4.044), (-1.659, 0, 3.807)),
    # Centred high behind the empty seats. Stop before the last clock tick.
    'S2': (35.25, 4, 52,
           (0, -32.130, 9.143), (0, -31.740, 9.057),
           (0, -8.12, 2.026), (0, -8.12, 1.936)),
    # Pass the paddle and come down on the lit legend.
    'S3': (95, 11, 81,
           (.069, -.312, .374), (.032, -.270, .302),
           (-.013, .012, .038), (-.016, .003, .038)),
}


def _ease(x):
    u = max(0., min(x, 1.))
    return u*u*(3-2*u)


def _mark(sid, f):
    """World point for the focus pull, in this shot's local frames."""
    subject = Vector(base.SUBJECT[sid])
    if sid == 'S1':
        return subject.lerp(Vector(base.pen(f, 'S1')), _ease((f-17)/32))
    if sid == 'S3':
        # NOTES places the last mark at PENCIL_TIP on frame six.
        # Follow the writing stroke into the stop and the first 8 mm of lift.
        tip = Vector(base.cue(*base.PENCIL_TIP))
        tip += Vector((-.012, .00329, 0)) * (1-_ease((f-1)/5))
        tip += Vector((.0016, .0018, .008)) * _ease((f-6)/5)
        # Apparent depth of the print through the moulded cover.
        subject.z += base.KEY_THROW*(1-_ease((f-14)/4)) - .0006
        return tip.lerp(subject, _ease((f-6)/9))
    return subject


def _smooth(owner):
    curves = owner.animation_data.action.fcurves
    for curve in curves:
        for k in curve.keyframe_points:
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        curve.update()
    return curves


def _rig(sid, cam):
    lens, stop, settle, p, q, a, b = _SETUPS[sid]
    n = base.FRAMES[sid]
    offset = Vector(base.ORIGIN if sid == 'S3' else (0, 0, 0))
    p, q, a, b = (offset + Vector(point) for point in (p, q, a, b))
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data = cam.data
    data.animation_data_clear()
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.lens = lens
    data.shift_x = data.shift_y = 0
    dof = data.dof
    dof.use_dof = True
    dof.focus_object = None
    dof.aperture_blades = 8
    dof.aperture_fstop = stop

    for f, pos, target in ((1, p, a), (settle, q, b), (n, q, b)):
        cam.location = pos
        cam.rotation_euler = (target-pos).to_track_quat('-Z', 'Y').to_euler()
        for prop in ('location', 'rotation_euler'):
            cam.keyframe_insert(data_path=prop, frame=f)
    # Give every axis the same smooth start and deceleration, then hold.
    curves = _smooth(cam)

    # Follow the actual track and tilt. The focus distance is measured along
    # the optical axis even when the pencil is far out to camera right.
    focus_frames = set(range(1, settle, 6)) | {settle, n}
    if sid == 'S3':
        focus_frames.update(range(1, 23))
    for f in sorted(focus_frames):
        pos = Vector([curves.find('location', index=i).evaluate(f) for i in range(3)])
        rot = cam.rotation_euler.copy()
        for i in range(3):
            rot[i] = curves.find('rotation_euler', index=i).evaluate(f)
        axis = rot.to_matrix() @ Vector((0, 0, -1))
        dof.focus_distance = (_mark(sid, f)-pos).dot(axis)
        dof.keyframe_insert(data_path='focus_distance', frame=f)
    _smooth(data)


def apply(shots=None):
    """Set up the existing cameras for the requested shots, or all three."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (_SETUPS if shots is None else shots):
        if sid not in _SETUPS:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is not None:
            _rig(sid, cam)
