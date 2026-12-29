"""Camera animation for G shots S1 and S4 in local frames."""
from math import radians as rad
import bpy
from mathutils import Vector, Matrix
import base

# ---- formation cameras ---------------------------------------------------------------
# keys: (frame, dx, dy [m, perpendicular to the solar ray], u, v [where the Sun sits], roll deg)
# The slip in formation (frame, dx, dy) is the: it makes the tip drift against the disc
# and S2 starts where S1 ends. uvr = Sun position in the gate at the first and last frame, roll.
SLIP = {'S1': ((1, -.59, -.39), (57, -.24, -.27), (126, .41, .075), (196, .74, .30)),
        'S2': ((1, .74, .30), (43, .52, .22), (100, -.28, -.055), (140, -.49, -.21))}
CHASE = {
 'S1': dict(mm=250., fstop=8., focus=1320., uvr=(.30, .25, .29, .256, -70.)),
 'S2': dict(mm=440., fstop=16., focus=1320., uvr=(.58, .29, .59, .39, -69.75)),
}

def _chase_keys(sid):
    s = CHASE[sid]
    u0, v0, u1, v1, roll = s['uvr']
    n = base.SHOT_FRAMES[sid] - 1.
    out = []
    for f, dx, dy in SLIP[sid]:
        t = (f - 1) / n
        out.append((f, *base.chase_pose(dx, dy, u0 + (u1 - u0) * t, v0 + (v1 - v0) * t,
                                        roll + .25 * t, s['mm'])))
    return out

# ---- skin cameras: (frame, location, aim point) in aircraft coordinates --------------
M = Vector(base.MOUNT)
MR = base.MOUNT_RAY
C = Vector(base.COVER)
RIDE = {
 'S3': dict(mm=48., fstop=22., focus=.60, uv=(.59, .46, .565, .47), keys=(
        (1,  C+Vector((-.238, -.500, .275)), tuple(C)),
        (84, C+Vector((-.200, -.520, .245)), tuple(C)))),
 'S4': dict(mm=48., fstop=8., focus=13., keys=(
        (1,  (50.9, .60, 6.80), (43.30, 9.90, -.80)),
        (84, (50.9, .60, 6.80), (43.00, 9.80, -.80)))),
 'S5': dict(mm=base.MOUNT_MM, fstop=11., focus=10., keys=(
        (1,   M+Vector((0, 0, -.30)), M+Vector((0, 0, -.30))+MR*9+Vector((.25, 0, -.60))),
        (92,  M, M+MR*9),
        (111, M, M+MR*9))),
}
LINEAR = {'S1', 'S2', 'S3', 'S4'}       # cut from a longer move: constant speed


def _off(s, f, sid):
    """Rotation that puts the aim point at gate position uv (u0,v0 -> u1,v1 over the shot)."""
    uv = s.get('uv')
    if not uv:
        return Matrix.Identity(3)
    t = (f - 1) / (base.SHOT_FRAMES[sid] - 1.)
    u, v = uv[0] + (uv[2] - uv[0]) * t, uv[1] + (uv[3] - uv[1]) * t
    local = Vector(((u - .5) * 36 / s['mm'], (.5 - v) * 20.25 / s['mm'], -1)).normalized()
    return local.rotation_difference(Vector((0, 0, -1))).to_matrix()


def _clean(o):
    o.animation_data_clear()
    for c in list(o.constraints):
        o.constraints.remove(c)
    o.rotation_mode = 'XYZ'
    o.delta_location = (0, 0, 0)
    o.delta_rotation_euler = (0, 0, 0)


def _lens(o, mm, fstop, focus):
    d = o.data
    if d.animation_data:
        d.animation_data_clear()
    d.lens, d.sensor_width, d.sensor_fit = mm, 36., 'HORIZONTAL'
    d.shift_x = d.shift_y = 0.
    d.dof.use_dof = True
    d.dof.focus_object = None
    d.dof.aperture_fstop = fstop
    if focus:
        d.dof.focus_distance = focus


def _key(o, poses, linear):
    for f, loc, orient in poses:
        o.location = loc
        o.rotation_euler = orient.to_euler('XYZ', o.rotation_euler)
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_euler', frame=f)
    if linear and o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if isinstance(shots, str):
        shots = [shots]
    for sid in (shots if shots is not None else list(CHASE) + list(RIDE)):
        o = bpy.data.objects.get('CAM_' + str(sid))
        if o is None or (sid not in CHASE and sid not in RIDE):
            continue
        _clean(o)
        if sid in CHASE:
            s = CHASE[sid]
            o.parent = None
            _lens(o, s['mm'], s['fstop'], s['focus'])
            poses = _chase_keys(sid)
        else:
            s = RIDE[sid]
            o.parent = base.jet()
            o.matrix_parent_inverse.identity()
            focus = s['focus'] or (Vector(s['keys'][0][2]) - Vector(s['keys'][0][1])).length
            _lens(o, s['mm'], s['fstop'], focus)
            poses = [(f, Vector(loc), base.rider_rot(tuple(loc), tuple(aim)) @ _off(s, f, sid))
                     for f, loc, aim in s['keys']]
        _key(o, poses, sid in LINEAR)
