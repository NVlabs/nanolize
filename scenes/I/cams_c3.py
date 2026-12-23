"""Camera proposal c3 (bold). apply(shots=None) re-poses the existing CAM_<id> objects.

Each key is (local frame, eye, sight point, roll deg, focus distance m, f-stop).
Everything is in the co-moving LM frame, as in base.py. Only cameras are touched.
"""
import bpy
from math import radians, sin, cos, tan, atan, atan2, hypot
from mathutils import Vector, Quaternion

# measured constants of the film (same numbers as shared.py / base.py; kept here so the
# file needs nothing else, and overwritten from base when it can be imported)
LM_EYE = (.56, -1.49, 5.18)
WEST_AIM = (LM_EYE[0] + tan(radians(7)), LM_EYE[1] - cos(radians(36)), LM_EYE[2] - sin(radians(36)))
RIGHT_EYE = (-.56, -1.49, 5.18)
RIGHT_AIM = (-.95, -2.58, 4.69)
SPLICE_LENS = 34.58
LENGTHS = dict(S1=123, S2=141, S3=106, S4=88, S5=175, S6=210)
try:
    import base as _b
    LM_EYE, WEST_AIM = tuple(_b.LM_EYE), tuple(_b.WEST_AIM)
    RIGHT_EYE, RIGHT_AIM = tuple(_b.RIGHT_EYE), tuple(_b.RIGHT_AIM)
    SPLICE_LENS = _b.SPLICE_LENS
    LENGTHS = dict(_b.LENGTHS)
except Exception:
    pass


def _aim(eye, left, down):
    a, b = radians(left), radians(down)
    return tuple(Vector(eye) + Vector((sin(a) * cos(b), -cos(a) * cos(b), -sin(b))))


def _smooth(t):
    t = max(0., min(1., t))
    return t * t * (3 - 2 * t)


def _s3():
    """Lead-in on a short lateral slide parallel to the sight line (the paired rulings
    converge by parallax alone), the eye exactly at LM_EYE along WEST_AIM at local 18,
    then a locked eye with a very small follow so that the world moves past fixed ticks."""
    eye = Vector(LM_EYE)
    d = Vector(WEST_AIM) - eye
    left0 = atan2(d.x, -d.y)
    down0 = atan2(-d.z, hypot(d.x, d.y))
    off = Vector((-.085, .0, -.034))            # inboard and low: about 9 cm off axis
    keys = []
    for f in range(1, 18):
        t = (f - 1) / 17.
        k = (1 - t) ** 1.6                       # decelerates onto the axis
        p = eye + off * k
        fst = 2.8 if f < 17 else 4.
        keys.append((f, tuple(p), tuple(p + d), 0, .372, fst))
    keys.append((18, LM_EYE, WEST_AIM, 0, 2.2, 56))
    keys.append((20, LM_EYE, WEST_AIM, 0, 2.4, 80))
    for f in range(24, 107, 4):
        t = _smooth((f - 20) / 86.)
        tg = Vector(_aim(LM_EYE, 0, 0)) - eye    # placeholder, replaced below
        a = left0 + radians(2.6) * t
        b = down0 + radians(2.1) * t
        tg = eye + Vector((sin(a) * cos(b), -cos(a) * cos(b), -sin(b)))
        keys.append((f, LM_EYE, tuple(tg), .35 * t, 2.4 + .5 * t, 80))
    if keys[-1][0] != 106:
        a = left0 + radians(2.6); b = down0 + radians(2.1)
        tg = eye + Vector((sin(a) * cos(b), -cos(a) * cos(b), -sin(b)))
        keys.append((106, LM_EYE, tuple(tg), .35, 2.9, 80))
    return keys


G = (-.035, -1.812, 4.572)                       # centre of the DSKY glass

SETUPS = {
    # low, from the pilot's side: glass near, the waiting wrist beyond, on one diagonal
    'S1': dict(lens=40, interp='BEZIER', dof=True, keys=[
        (1, (-.47, -1.34, 4.76), (.13, -1.76, 4.50), -8, .60, 8),
        (54, (-.485, -1.31, 4.765), (.135, -1.76, 4.505), -8, .62, 8),
        (89, (-.505, -1.26, 4.78), (.14, -1.76, 4.51), -7.5, .65, 8),
        (123, (-.52, -1.23, 4.79), (.14, -1.76, 4.515), -7.2, .68, 8)]),
    # raked across the physical glass from the pilot's side: glass near, lit tile beyond, finger at the lower edge
    'S2': dict(lens=60, interp='BEZIER', dof=True, keys=[
        (1, (-.205, -1.425, 4.755), G, -6, .44, 14),
        (36, (-.19, -1.45, 4.745), G, -6, .41, 14),
        (72, (-.165, -1.49, 4.72), G, -6, .37, 14),
        (141, (-.15, -1.505, 4.71), G, -6, .35, 14)]),
    'S3': dict(lens=54, interp='LINEAR', dof=True, keys=_s3()),
    # over the commander's left wrist, looking inboard: blue hand, red hand, green glass in one line of depth
    'S4': dict(lens=45, interp='BEZIER', dof=True, keys=[
        (1, (.78, -1.14, 4.94), (.36, -1.69, 4.61), 0, .78, 9),
        (28, (.78, -1.14, 4.94), (.37, -1.69, 4.61), 0, .78, 9),
        (42, (.69, -1.15, 4.90), (.815, -1.56, 4.602), 0, .46, 9),
        (58, (.69, -1.155, 4.898), (.815, -1.56, 4.60), 0, .46, 9),
        (76, (.765, -1.16, 4.925), (.30, -1.72, 4.59), 0, .80, 11),
        (88, (.76, -1.165, 4.92), (.295, -1.722, 4.588), 0, .82, 11)]),
    # from above the commander's eye: ground through the triangle and the instruments in one frame
    'S5': dict(lens=32, interp='BEZIER', dof=True, keys=[
        (1, (.525, -1.39, 5.33), (.655, -1.80, 5.00), 0, 1.8, 22),
        (88, (.61, -1.34, 5.36), (.665, -1.82, 5.02), 0, 1.8, 22),
        (124, (.53, -1.30, 5.35), (.52, -1.87, 5.07), 0, 1.6, 22),
        (154, (.45, -1.30, 5.225), (.40, -1.93, 5.24), 0, .8, 16),
        (175, (.447, -1.32, 5.22), (.398, -1.93, 5.243), 0, .75, 16)]),
    # the splice view is fixed by the film: unchanged
    'S6': dict(lens=SPLICE_LENS, interp='LINEAR', dof=False, keys=[
        (1, RIGHT_EYE, RIGHT_AIM, 0, 20, 32), (210, RIGHT_EYE, RIGHT_AIM, 0, 20, 32)]),
}


def _set(sid):
    ob = bpy.data.objects.get('CAM_' + sid)
    spec = SETUPS.get(sid)
    if ob is None or spec is None or ob.type != 'CAMERA':
        return False
    data = ob.data
    ob.animation_data_clear()
    if data.animation_data:
        data.animation_data_clear()
    for c in list(ob.constraints):
        ob.constraints.remove(c)
    ob.parent = None
    ob.scale = (1, 1, 1)
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.lens = spec['lens']
    data.shift_x = data.shift_y = 0
    data.dof.use_dof = spec['dof']
    data.dof.focus_object = None
    data.dof.aperture_blades = 9
    ob.rotation_mode = 'QUATERNION'
    prev = None
    for f, p, t, r, d, a in spec['keys']:
        ob.location = p
        q = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), radians(r))
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        ob.rotation_quaternion = q
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
        if spec['dof']:
            data.dof.focus_distance = d
            data.dof.aperture_fstop = a
            data.dof.keyframe_insert('focus_distance', frame=f)
            data.dof.keyframe_insert('aperture_fstop', frame=f)
    for idb in (ob, data):
        ad = idb.animation_data
        if not ad or not ad.action:
            continue
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = spec['interp']
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()
    return True


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        try:
            _set(str(sid).upper())
        except Exception as e:                   # never stop the build
            print('cams c3: %s skipped: %s' % (sid, e))
