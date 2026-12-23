"""Camera proposal c3 (bold) for Tranquility Base.

apply(shots=None) re-keys the existing CAM_<id> objects. Needs only this file and base.py.
Each setup: space ('lm' = eye/aim in vehicle coordinates and bolted to it, 'world' = site
coordinates), lens, keys [(local frame, eye, aim)], roll in degrees, f-stop (0 = deep focus)
and the focus point (same space). Between keys the eye and aim ease with a smoothstep.
"""
from math import radians, sin, cos
import bpy
from mathutils import Vector, Matrix
import base as B

def _polar(centre, az, dist, z):
    return (centre[0] + dist * sin(radians(az)), centre[1] + dist * cos(radians(az)), z)


_S6_EYE = _polar((0., 0.), 140., 23., .93)          # 23 m south-east of the machine, lens 0.85 m over the silt
_S4_EYE = _polar(B.STONE_XY, 122., 2.1, .50)        # east-south-east of the stone, between the two dust sheets

SETUPS = {
    # S1: the splice. Identical to the bible's right-eye mount, on purpose (see CAMNOTES.md).
    'S1': dict(space='lm', lens=34.58, roll=0., fstop=0., focus=None,
               keys=[(1, B.RIGHT_EYE, B.RIGHT_AIM)]),
    # S2: from under the lamp, looking up the panel; a 12 mm creep at constant speed.
    'S2': dict(space='lm', lens=76., roll=0., fstop=11., focus=B.LAMP1, linear=True,
               keys=[(0, (.2365, -1.684, 5.052), (.172, -1.925, 5.185)),
                     (68, (.2335, -1.696, 5.058), (.172, -1.925, 5.185))]),
    # S3: on the silt, long lens from north-north-east: right dish, ladder dish behind it, bell above.
    'S3': dict(space='world', lens=62., roll=0., fstop=13., focus=B.RIGHT_LOAD,
               keys=[(1, (0., 9.6, .22), (-1.0, 4.39, .5))]),
    # S4: low, from the machine's side of the stone, the fans running away from the lens.
    'S4': dict(space='world', lens=70., roll=0., fstop=11., focus=B.STONE_FOCUS,
               keys=[(1, _S4_EYE, (-17.80, 3.44, .10))]),
    # S5: long lens across the cabin at grip height: sleeve, hand on the grip, the checklist right behind it.
    'S5': dict(space='lm', lens=54., roll=0., fstop=11., focus=B.ACA_POS,
               keys=[(14, (-.262, -1.452, 4.640), (.327, -1.722, 4.610)),
                     (72, (-.250, -1.450, 4.655), (.327, -1.722, 4.604))]),
    # S6: 14 mm, tilted up 31 degrees: a sliver of plain, the machine low right, the Earth high left.
    'S6': dict(space='world', lens=14., roll=0., fstop=0., focus=None,
               keys=[(1, _S6_EYE, tuple(Vector(_S6_EYE) + B.direction(302., 31.3)))]),
}


def _at(keys, f, linear=False):
    if f <= keys[0][0]:
        return Vector(keys[0][1]), Vector(keys[0][2])
    for (fa, ea, aa), (fb, eb, ab) in zip(keys, keys[1:]):
        if f <= fb:
            t = (f - fa) / float(fb - fa)
            u = t if linear else t * t * (3 - 2 * t)
            return Vector(ea).lerp(Vector(eb), u), Vector(aa).lerp(Vector(ab), u)
    return Vector(keys[-1][1]), Vector(keys[-1][2])


def _matrix(sid, s, f):
    eye, aim = _at(s['keys'], f, s.get('linear'))
    M = Matrix.Translation(eye) @ (aim - eye).to_track_quat('-Z', 'Y').to_matrix().to_4x4()
    if s.get('roll'):
        M = M @ Matrix.Rotation(radians(s['roll']), 4, 'Z')
    if s['space'] == 'lm':
        M = B.lm_matrix(sid, f) @ M
    return M


def _one(sid):
    s = SETUPS[sid]
    o = bpy.data.objects.get('CAM_' + sid)
    if o is None or sid not in B.FRAMES:
        return
    cd = o.data
    o.animation_data_clear()
    cd.animation_data_clear()
    for c in list(o.constraints):
        o.constraints.remove(c)
    o.parent = None
    o.rotation_mode = 'QUATERNION'
    cd.lens = s['lens']
    cd.sensor_width = 36.
    cd.sensor_fit = 'HORIZONTAL'
    cd.shift_x = cd.shift_y = 0.
    cd.clip_start = .009
    cd.clip_end = 1.e9
    ap = s.get('fstop') or 0.
    cd.dof.use_dof = bool(ap)
    cd.dof.focus_object = None
    if ap:
        cd.dof.aperture_fstop = ap
        cd.dof.aperture_blades = 9
    n = B.FRAMES[sid]
    moving = s['space'] == 'lm' or len(s['keys']) > 1
    frames = range(0, n + 2) if moving else (1, n)
    prev = None
    for f in frames:
        M = _matrix(sid, s, f)
        q = M.to_quaternion()
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        o.location = M.translation
        o.rotation_quaternion = q
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_quaternion', frame=f)
        if ap:
            p = Vector(s['focus'])
            if s['space'] == 'lm':
                p = B.world(sid, f, p)
            cd.dof.focus_distance = max(.02, -(M.inverted() @ p).z)
            if moving:
                cd.dof.keyframe_insert('focus_distance', frame=f)
    for ad in (o.animation_data, cd.animation_data):
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for pt in fc.keyframe_points:
                    pt.interpolation = 'LINEAR'
    M = _matrix(sid, s, 1)
    o.location = M.translation
    o.rotation_quaternion = M.to_quaternion()


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid in SETUPS:
            _one(sid)
