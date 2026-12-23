"""Camera proposal c3 (bold) for scene G, "The yellow square".

apply(shots=None) re-keys the existing CAM_<id> objects, nothing else.
All positions are in the shared LM frame (metres). Cameras use shot-local frames.
"""
import bpy
from math import radians, sin, exp
from mathutils import Vector, Matrix, Quaternion, Euler

FRAMES = {'S1': 71, 'S2': 70, 'S3': 70, 'S4': 123, 'S5': 88}
START = {'S1': 1, 'S2': 72, 'S3': 142, 'S4': 212, 'S5': 335}
DSKY_POS = (0, -1.798, 4.540)
DSKY_ROT = (-.59, 0., 3.141592653589793)


def face(x, y, z):
    """DSKY local (+X screen right, -Y out of the face, +Z up the face) to LM."""
    return Vector(DSKY_POS) + Euler(DSKY_ROT).to_matrix() @ Vector((x, y, z))


def _smooth(t):
    t = max(0., min(1., t))
    return t * t * (3 - 2 * t)


# Each shot: up axis, f-stop, and keys. A key: frame, pos, aim, roll (deg), lens (mm),
# focus (a point in LM, or a distance in metres; None = the aim point).
# Between keys values are blended; 'ease' True = smoothstep, False = constant speed.
# 'shake': (scene frame, width in frames, amplitude in metres at the aim point).
SPECS = {
    'S1': dict(up=(0, 1, 0), fstop=8, ease=False, keys=[
        dict(f=1, pos=(-19.30, 3.55, -10.35), aim=(-2.9, 2.3, -3.2), roll=7.0, lens=28, focus=(0, 0, 2.42)),
        dict(f=71, pos=(-19.05, 3.50, -9.75), aim=(-3.3, 2.2, -2.6), roll=5.5, lens=28, focus=(0, 0, 2.42)),
    ]),
    'S2': dict(up=(0, 0, 1), fstop=5.6, ease=False,
               shake=((90, 4, .0026), (125, 7, .0008)), keys=[
        dict(f=1, pos=(-.13, -.74, 5.30), aim=(.14, -1.90, 4.90), roll=-3.5, lens=20, focus=(.16, -1.92, 5.05)),
        dict(f=70, pos=(-.18, -.86, 5.28), aim=(.16, -1.90, 4.92), roll=-3.5, lens=20, focus=(.16, -1.92, 5.05)),
    ]),
    'S3': dict(up=(0, 0, 1), fstop=8, ease=True, shake=((161, 22, .0003),), keys=[
        dict(f=1, pos=(-.60, -1.20, 5.27), aim=(-.77, -2.20, 4.89), roll=4.0, lens=30, focus=.75),
        dict(f=18, pos=(-.60, -1.20, 5.27), aim=(-.77, -2.20, 4.89), roll=4.0, lens=30, focus=1000.),
        dict(f=70, pos=(-.605, -1.215, 5.268), aim=(-.77, -2.20, 4.89), roll=4.6, lens=30, focus=1000.),
    ]),
    'S4': dict(up=(0, 0, 1), fstop=11, ease=True, keys=[
        dict(f=1, pos=tuple(face(-.275, -.36, .012)), aim=tuple(face(.020, -.008, .030)), roll=3.0, lens=42,
             focus=tuple(face(-.023, -.009, .05))),
        dict(f=24, pos=tuple(face(-.270, -.36, .010)), aim=tuple(face(.020, -.008, .029)), roll=2.8, lens=42,
             focus=tuple(face(-.023, -.009, .05))),
        dict(f=46, pos=tuple(face(-.255, -.36, .004)), aim=tuple(face(.004, -.008, -.008)), roll=2.2, lens=42,
             focus=tuple(face(-.02, -.010, -.05))),
        dict(f=123, pos=tuple(face(-.225, -.36, -.008)), aim=tuple(face(.004, -.008, -.012)), roll=1.4, lens=42,
             focus=tuple(face(.01, -.010, -.05))),
    ]),
    'S5': dict(up=(0, 0, 1), fstop=11, ease=True, keys=[
        dict(f=1, pos=tuple(face(.164, -.475, .034)), aim=tuple(face(.018, -.007, .036)), roll=-1.2, lens=75,
             focus=tuple(face(.0403, -.00738, .0298))),
        dict(f=17, pos=tuple(face(.160, -.470, .034)), aim=tuple(face(.018, -.007, .036)), roll=-.6, lens=75,
             focus=tuple(face(.0403, -.00738, .0298))),
        dict(f=88, pos=tuple(face(.160, -.470, .034)), aim=tuple(face(.018, -.007, .036)), roll=-.6, lens=75,
             focus=tuple(face(.0403, -.00738, .0298))),
    ]),
}

def _blend(a, b, u):
    if isinstance(a, (tuple, list, Vector)):
        return Vector(a).lerp(Vector(b), u)
    return a + (b - a) * u


def _pose(sid, f):
    sp = SPECS[sid]
    keys = sp['keys']
    k0, k1 = keys[0], keys[-1]
    for a, b in zip(keys, keys[1:]):
        if a['f'] <= f <= b['f']:
            k0, k1 = a, b
            break
    else:
        if f < keys[0]['f']:
            k1 = keys[0]
        else:
            k0 = keys[-1]
    span = k1['f'] - k0['f']
    u = (f - k0['f']) / span if span else 0.
    if sp.get('ease'):
        u = _smooth(u)
    pos = _blend(k0['pos'], k1['pos'], u)
    aim = _blend(k0['aim'], k1['aim'], u)
    roll = _blend(k0['roll'], k1['roll'], u)
    lens = _blend(k0['lens'], k1['lens'], u)
    f0, f1 = k0.get('focus'), k1.get('focus')
    view = (aim - pos).normalized()

    def dist(v):
        if v is None:
            return (aim - pos).length
        if isinstance(v, (int, float)):
            return float(v)
        return (Vector(v) - pos).dot(view)
    d0, d1 = dist(f0), dist(f1)
    d = 1. / _blend(1. / d0, 1. / d1, u)          # rack in dioptres
    g = START[sid] + f - 1
    for centre, width, amp in sp.get('shake', ()):
        j = amp * exp(-((g - centre) / width) ** 2)
        aim = aim + j * Vector((sin(2.27 * g), 0, sin(1.865 * g + .41)))
    return pos, aim, roll, lens, d


def _one(sid):
    o = bpy.data.objects.get('CAM_' + sid)
    if o is None or sid not in SPECS or o.type != 'CAMERA':
        return False
    sp = SPECS[sid]
    cam = o.data
    o.animation_data_clear()
    cam.animation_data_clear()
    for c in list(o.constraints):
        o.constraints.remove(c)
    o.parent = None
    o.rotation_mode = 'QUATERNION'
    o.scale = (1, 1, 1)
    cam.sensor_fit = 'HORIZONTAL'
    cam.sensor_width = 36.
    cam.shift_x = cam.shift_y = 0.
    cam.clip_start = .004
    cam.clip_end = 1e9
    cam.dof.use_dof = True
    cam.dof.focus_object = None
    cam.dof.aperture_fstop = sp['fstop']
    up = Vector(sp['up'])
    last = None
    for f in range(1, FRAMES[sid] + 1):
        pos, aim, roll, lens, d = _pose(sid, f)
        back = (pos - aim).normalized()
        right = up.cross(back).normalized()
        q = Matrix((right, back.cross(right), back)).transposed().to_quaternion()
        q = q @ Quaternion((0, 0, 1), radians(roll))
        if last is not None and q.dot(last) < 0:
            q.negate()
        last = q.copy()
        o.location = pos
        o.rotation_quaternion = q
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_quaternion', frame=f)
        cam.lens = lens
        cam.keyframe_insert('lens', frame=f)
        cam.dof.focus_distance = d
        cam.dof.keyframe_insert('focus_distance', frame=f)
    for item in (o, cam):
        ad = item.animation_data
        if ad and ad.action:
            try:
                for fc in ad.action.fcurves:
                    for pt in fc.keyframe_points:
                        pt.interpolation = 'LINEAR'
            except Exception:
                pass
    # leave the camera on frame 1 values
    pos, aim, roll, lens, d = _pose(sid, 1)
    cam.lens = lens
    cam.dof.focus_distance = d
    return True


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SPECS)
    if isinstance(shots, str):
        shots = [shots]
    done = []
    for sid in shots:
        try:
            sid = str(sid).upper()
            if _one(sid):
                done.append(sid)
        except Exception as e:                      # never break the build
            print('cams c3: skipped', sid, e)
    return done
