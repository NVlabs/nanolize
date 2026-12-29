"""Camera animation for H shots S2 and S4 in local frames."""
from math import radians, sin, cos, tan, atan2, degrees
import bpy
from mathutils import Vector as V, Quaternion, Matrix
import base


def _level(yaw, pitch):
    """Camera quaternion with zero roll: yaw = true azimuth (rad), pitch up (rad)."""
    d = V((sin(yaw)*cos(pitch), cos(yaw)*cos(pitch), sin(pitch)))
    return d.to_track_quat('-Z', 'Y')

def _aim(p, point, uv, lens):
    """Zero-roll quaternion at p that puts world point at uv (from left, from top)."""
    v = V(point)-V(p)
    yaw, pitch = atan2(v.x, v.y), atan2(v.z, v.xy.length)
    ty, tp = yaw, pitch
    for _ in range(40):
        q = _level(ty, tp)
        c = q.inverted() @ v
        u = .5+(c.x/-c.z)*lens/36.
        w = .5-(c.y/-c.z)*lens/20.25
        ty += (u-uv[0])*36./lens*.9
        tp -= (w-uv[1])*20.25/lens*.9
    return _level(ty, tp)

def _clear(ob):
    for id_ in (ob, ob.data):
        if id_.animation_data:
            id_.animation_data_clear()
    for c in list(ob.constraints):
        ob.constraints.remove(c)
    ob.parent = None
    ob.rotation_mode = 'QUATERNION'
    ob.scale = (1, 1, 1)

def _key(ob, keys, focus=None, linear=False):
    """keys: (frame, location, quaternion[, focus distance])."""
    prev = None
    for k in keys:
        f, p, q = k[:3]
        q = q.copy()
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        prev = q
        ob.location, ob.rotation_quaternion = p, q
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
        if len(k) > 3:
            ob.data.dof.focus_distance = k[3]
            ob.data.dof.keyframe_insert('focus_distance', frame=f)
    for id_ in (ob, ob.data):
        ad = id_.animation_data
        if not ad or not ad.action:
            continue
        for c in base._curves(ad.action, ad.action_slot):
            for kp in c.keyframe_points:
                if linear:
                    kp.interpolation = 'LINEAR'
                else:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            c.extrapolation = 'LINEAR'
            c.update()

def _dof(ob, lens, fstop, focus, clip=None):
    d = ob.data
    d.sensor_fit, d.sensor_width = 'HORIZONTAL', 36.
    d.lens = lens
    d.dof.use_dof = True
    d.dof.focus_object = None
    d.dof.aperture_fstop = fstop
    d.dof.focus_distance = focus
    d.clip_end = max(d.clip_end, 1200000.)
    if clip:
        d.clip_start = clip


S2_P = dict(lens=110., k=((1, 45., 285., 22., (.64, .52)), (126, 40., 365., 27., (.50, .53))))
S4_P = ((1, -27.6, 8., (.437, .624)), (112, -56., 10.5, (.371, .607)))


def _s2(ob):
    P = S2_P
    C = base.world((30., 0, 0))
    lens = P['lens']
    keys = []
    for f, az, r, h, uv in P['k']:
        p = C+r*base.bearing(az)+V((0, 0, h))
        keys.append((f, p, _aim(p, C, uv, lens)))
    _dof(ob, lens, 8., P['k'][0][2], clip=1.)
    _key(ob, keys, linear=True)


def _s4(ob):
    P = S4_P
    lens = base.LENS['S4']
    # contact point in metres at the jet's distance, sky frame
    cu = base.CONTACT_UNIT
    keys = []
    for f, x, y, uv in P:
        p = base.O-base.SLANT*base.U+x*base.X_SKY+y*base.Y_SKY
        # bead direction from the lens: axis + contact offset
        point = V((cu.x, cu.y, 0))*base.SOLAR_R-V((0, 0, base.SKY_D))
        ray = V(((uv[0]-.5)*36, (.5-uv[1])*20.25, -lens))
        keys.append((f, p, base.Q @ ray.rotation_difference(point)))
    _dof(ob, lens, 14., 5600., clip=1.)
    _key(ob, keys, linear=True)


_SHOTS = dict(S2=_s2, S4=_s4)

def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = list(_SHOTS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        sid = str(sid).upper()
        fn = _SHOTS.get(sid)
        ob = bpy.data.objects.get('CAM_'+sid)
        if fn is None or ob is None or ob.type != 'CAMERA':
            continue
        _clear(ob)
        fn(ob)
        ob['H_first'] = base.START[sid]
        ob['H_stop'] = base.START[sid]+base.FRAMES[sid]-1
