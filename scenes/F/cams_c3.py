"""Camera proposal c3 (bold). One function: apply(shots=None).
Needs only base.py. Every camera is keyed every 2 frames, linear (a slice of a longer move)."""
import bpy
from math import radians, cos, sin
from mathutils import Vector as V
import base

Z = V((0, 0, 1))


def _mid(sid):
    return (1 + base.FRAMES[sid]) // 2


def _t(sid, f):
    return (f - 1) / (base.FRAMES[sid] - 1)


# ---------------------------------------------------------------- S1
def _s1(f):
    """Inside the canyon between Eagle's roof and Columbia's nose, 18 mm, a metre from the rims.
    The two rims are the frame; the slit opens toward the lunar limb. Slow push toward the slit."""
    t = _t('S1', f)
    A0 = base.A0
    el = radians(base.DIP + S1['el'])
    s = V((0, cos(el), sin(el)))
    v = (s - A0 * s.dot(A0)).normalized()
    eye = v * (S1['d0'] + (S1['d1'] - S1['d0']) * t) + A0 * (S1['ax0'] + (S1['ax1'] - S1['ax0']) * t)
    aim = V(S1['aim'])
    return eye, aim, -Z, S1['roll'] + S1['droll'] * t, S1['lens'], 11., (eye - aim).length


S1 = dict(el=4., d0=1.22, d1=1.02, ax0=-.06, ax1=-.02, aim=(.12, -.3, -.35), roll=38., droll=-2., lens=18.)


# ---------------------------------------------------------------- S2
def _s2(f):
    """High three-quarter from the south-west: Eagle on the Moon, Columbia in the black,
    the limb running through the twelve metres between the collars."""
    t = _t('S2', f)
    eye = V(S2['eye0']).lerp(V(S2['eye1']), t)
    aim = V(S2['aim'])
    return eye, aim, Z, S2['roll'], S2['lens'], 8., (eye - aim).length


S2 = dict(eye0=(-24.0, -13.0, 6.4), eye1=(-23.0, -14.2, 6.0), aim=(-0.2, 0, -2.6), roll=6., lens=27.)


# ---------------------------------------------------------------- S3
def _s3(f):
    """Low and near with a wide lens: the pads wheel through the near plane, the hull towers,
    the limb slants behind the right-hand feet."""
    t = _t('S3', f)
    l, q, c, r = base.pose('S3', _mid('S3'))
    ctr = base.along(l, q, V(S3['aimoff']))
    d0 = V(S3['dir0']).normalized()
    d1 = V(S3['dir1']).normalized()
    eye = ctr + d0.lerp(d1, t).normalized() * (S3['dist0'] + (S3['dist1'] - S3['dist0']) * t)
    return eye, ctr, Z, S3['roll'] + S3['droll'] * t, S3['lens'], 8., (eye - ctr).length


S3 = dict(dir0=(.33, -.95, .30), dir1=(.37, -.95, .28), dist0=12.9, dist1=12.3, aimoff=(0, 0, 2.0),
          roll=-25., droll=-2., lens=22.)


# ---------------------------------------------------------------- S4
def _s4(f):
    """Under Eagle, 20 mm: bell and pads are the ceiling, two rods hang into the frame and
    Columbia is a small silver thing between them on the moving Moon. Drift back and aside."""
    t = _t('S4', f)
    l, q, c, r = base.pose('S4', _mid('S4'))
    e0, e1 = V(S4['eye0']), V(S4['eye1'])
    eye = base.along(l, q, e0.lerp(e1, t))
    l2, q2, c2, r2 = base.pose('S4', f)
    nose = base.along(c2, r2, (0, 0, 5.5))
    o0, o1 = V(S4['off0']), V(S4['off1'])
    aim = nose + q @ o0.lerp(o1, t)
    return eye, aim, q @ Z, S4['roll'] + S4['droll'] * t, S4['lens'], 9., (eye - nose).length


S4 = dict(eye0=(-1.9, -1.6, -1.3), eye1=(-2.1, -7.2, -2.2), off0=(-.8, .8, 0), off1=(-1.6, 1.6, 0),
          roll=0., droll=0., lens=20.)

PATHS = {'S1': _s1, 'S2': _s2, 'S3': _s3, 'S4': _s4}


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(PATHS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        sid = str(sid).upper()
        fn = PATHS.get(sid)
        cam = bpy.data.objects.get('CAM_' + sid)
        if fn is None or cam is None or sid not in base.FRAMES:
            continue
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        for con in list(cam.constraints):
            cam.constraints.remove(con)
        cam.parent = None
        cam.rotation_mode = 'QUATERNION'
        cam.scale = (1, 1, 1)
        d = cam.data
        d.sensor_fit = 'HORIZONTAL'
        d.sensor_width = 36
        d.shift_x = d.shift_y = 0
        d.dof.use_dof = True
        d.dof.focus_object = None
        n = base.FRAMES[sid]
        prev = None
        for f in sorted({0, 1, n, n + 1, *range(2, n, 2)}):
            eye, aim, up, roll, lens, stop, focus = fn(f)
            rot = base.orientation(eye, aim, up, roll)
            if prev is not None and prev.dot(rot) < 0:
                rot = -rot
            prev = rot
            cam.location = eye
            cam.rotation_quaternion = rot
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
            d.lens = lens
            d.dof.aperture_fstop = stop
            d.dof.focus_distance = focus
            d.keyframe_insert('lens', frame=f)
            d.dof.keyframe_insert('focus_distance', frame=f)
        for blk in (cam, d):
            if blk.animation_data and blk.animation_data.action:
                for fc in blk.animation_data.action.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation = 'LINEAR'
