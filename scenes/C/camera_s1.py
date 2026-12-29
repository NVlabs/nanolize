"""Camera animation for C shots S1 in local frames."""
import math
import bpy
from mathutils import Vector, Matrix

# Per shot: lens (mm), f-stop, focus point (world), keys = (time fraction, eye, aim, roll in degrees).
# Two keys: a straight, constant-speed move. Three keys: one smooth arc through all three (no stop inside).
S1F = (-1.4, 25.9, -2.4)
S2F = (9.4, 44.46, -5.6)
HERO = (-.394, 5.716, .028)
SETUPS = {
    'S1': dict(lens=35, fstop=6.3, focus=S1F, keys=(
        (0, (-72, 84, 30), (4, 18, 0), 0),
        (1, (-68, 76, 38), (7.5, 15.5, 1.5), 0))),
    'S2': dict(lens=28, fstop=8, focus=S2F, keys=(
        (0, (7.0, 50.5, -5.0), (12.5, 43.0, -5.9), 0),
        (1, (7.6, 50.0, -4.9), (12.9, 43.4, -5.9), 0))),
    'S3': dict(lens=35, fstop=5.6, focus=HERO, keys=(
        (0, (-3.76, 7.35, 14.17), (-.35, 2.9, -.4), 0),
        (1, (-3.48, 9.07, 12.81), (-.45, 4.5, -.3), 0))),
    'S4': dict(lens=24, fstop=7.1, focus=HERO, keys=(
        (0, (-1.248, 4.175, 1.573), (.10, 5.78, -.05), -12),
        (1, (-.919, 4.543, 1.142), (-.179, 5.697, -.192), -9))),
}

# Slow drift of the aim (radians) so that no camera is mathematically still: a chase aircraft's mount.
SWAY = dict(S1=.0010, S2=.0007, S3=.0008, S4=.0005)


def _lagrange(keys, t):
    """Interpolate the flat key vectors at time fraction t (linear for 2 keys, one parabola for 3)."""
    ts = [k[0] for k in keys]
    out = None
    for i, k in enumerate(keys):
        w = 1.0
        for j, tj in enumerate(ts):
            if j != i:
                w *= (t - tj) / (ts[i] - tj)
        v = [w * x for x in k[1]]
        out = v if out is None else [a + b for a, b in zip(out, v)]
    return out


def _optic(eye, aim, roll):
    return (aim - eye).to_track_quat('-Z', 'Y').to_matrix() @ Matrix.Rotation(math.radians(roll), 3, 'Z')


def _strip(idb):
    if idb.animation_data is not None:
        idb.animation_data_clear()


def _linear(idb):
    ad = idb.animation_data
    if ad is None or ad.action is None:
        return
    act = ad.action
    curves = []
    if getattr(act, 'is_action_layered', False):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves.extend(bag.fcurves)
    else:
        curves = list(act.fcurves)
    for fc in curves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'


def set_camera(sid, spec, frames):
    ob = bpy.data.objects.get('CAM_' + sid)
    if ob is None or ob.type != 'CAMERA':
        return False
    cam = ob.data
    _strip(ob)
    _strip(cam)
    for c in list(ob.constraints):
        ob.constraints.remove(c)
    ob.parent = None
    ob.rotation_mode = 'XYZ'
    ob.scale = (1, 1, 1)
    cam.type = 'PERSP'
    cam.sensor_width = 36
    cam.sensor_fit = 'HORIZONTAL'
    cam.shift_x = cam.shift_y = 0
    cam.lens = spec['lens']
    cam.clip_start = spec.get('clip_start', .035)
    cam.clip_end = max(cam.clip_end, 1.1e6)
    cam.dof.use_dof = True
    cam.dof.focus_object = None
    cam.dof.aperture_fstop = spec['fstop']
    flat = [(k[0], (*k[1], *k[2], k[3])) for k in spec['keys']]
    focus = Vector(spec['focus'])
    amp = SWAY.get(sid, 0.)
    seed = sum(map(ord, sid))
    n = max(2, int(frames))
    for f in range(1, n + 1):
        t = (f - 1) / (n - 1)
        v = _lagrange(flat, t)
        eye, aim, roll = Vector(v[:3]), Vector(v[3:6]), v[6]
        d = (aim - eye).length
        # two slow incommensurate swings, well under one cycle per second
        sx = amp * (math.sin(f * .071 + seed) + .5 * math.sin(f * .173 + 1.3 * seed))
        sy = amp * (math.sin(f * .059 + 2.1 * seed) + .5 * math.sin(f * .197 + .7 * seed))
        rot = _optic(eye, aim, roll)
        aim2 = aim + rot @ Vector((sx * d, sy * d, 0))
        rot = _optic(eye, aim2, roll)
        ob.location = eye
        ob.rotation_euler = rot.to_euler('XYZ', ob.rotation_euler)
        cam.dof.focus_distance = max(.05, (focus - eye).dot((aim2 - eye).normalized()))
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_euler', frame=f)
        cam.dof.keyframe_insert('focus_distance', frame=f)
    _linear(ob)
    _linear(cam)
    return True


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    try:
        import base
        frames = dict(base.FRAMES)
    except Exception:
        frames = dict(S1=112, S2=84, S3=84, S4=111)
    if shots is None:
        shots = list(SETUPS)
    elif isinstance(shots, str):
        shots = [shots]
    done = []
    for sid in shots:
        sid = str(sid).upper()
        spec = SETUPS.get(sid)
        if spec is None or sid not in frames:
            continue
        if set_camera(sid, spec, frames[sid]):
            done.append(sid)
    return done
