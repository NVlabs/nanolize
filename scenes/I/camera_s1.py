"""Camera animation for I.S1 in local frames."""
import math
import bpy
from mathutils import Vector, Matrix
import base

rad = math.radians

def sm(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def sm2(t):                      # smootherstep: softer ends for camera moves
    t = min(1., max(0., t))
    return t * t * t * (t * (6 * t - 15) + 10)


def mix(a, b, t):
    return a + (b - a) * t


def ground(F):
    """World z of the runway surface at landing frame F."""
    return base.surface(F)


def _rot(pos, aim, roll=0.):
    q = (aim - pos).to_track_quat('-Z', 'Y')
    m = q.to_matrix()
    if roll:
        m = m @ Matrix.Rotation(roll, 3, 'Z')
    return m


def _project(pos, m, lens, p):
    v = m.inverted() @ (p - pos)
    if v.z >= 0:
        return None
    return (.5 + (v.x / -v.z) * lens / 36., .5 - (v.y / -v.z) * lens / 20.25)


def place(pos, target, lens, u, v, roll=0.):
    """Rotation matrix that puts world point `target` at screen fraction (u,v)."""
    aim = target.copy()
    m = _rot(pos, aim, roll)
    for _ in range(12):
        uv = _project(pos, m, lens, target)
        if uv is None:
            break
        d = (target - pos).length
        ex = (uv[0] - u) * 36. / lens * d
        ey = (uv[1] - v) * 20.25 / lens * d
        aim += m @ Vector((ex, -ey, 0.))
        m = _rot(pos, aim, roll)
    return m


# ---------------------------------------------------------------------------------------
# Each pose returns: pos (world), rotation matrix, lens mm, f-stop, focus point (world)
# ---------------------------------------------------------------------------------------
def pose_S1(f):
    F = base.OFFSET['S1'] + f
    t = (f - 1) / 83.
    glint = base.piston(F, 'S', -.08, -.085, .53)
    # Plumb line: high under the forward wing, steep look down the leg; no horizon,
    # the strip is the whole background.
    lens = 27.
    pos = base.rw(mix(-4.30, -4.05, t), mix(1.95, 2.02, t), mix(4.30, 4.16, sm(t)))
    u, v = mix(.42, .40, sm(t)), mix(.56, .30, sm2(t))
    m = place(pos, glint, lens, u, v)
    return pos, m, lens, 7.1, glint


def wob(f, seed, amp):
    """Small deterministic operator drift (radians) on pan, tilt: never mathematically still."""
    a = seed * 1.7
    return (amp * (math.sin(f * .137 + a) * .6 + math.sin(f * .31 + 2.1 * a) * .3 + math.sin(f * .71 + a * a) * .1),
            amp * (math.sin(f * .113 + 1.3 * a + 1.) * .6 + math.sin(f * .27 + a + 2.) * .3 + math.sin(f * .83 + a) * .1))


WOB = {'S1': (1, .0011)}
POSES = {'S1': pose_S1}


def _clear(idb):
    if idb.animation_data:
        idb.animation_data_clear()


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = list(POSES)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        sid = str(sid).upper()
        fn = POSES.get(sid)
        cam = bpy.data.objects.get('CAM_' + sid)
        if fn is None or cam is None or sid not in base.FRAMES:
            continue
        data = cam.data
        _clear(cam)
        _clear(data)
        for c in list(cam.constraints):
            cam.constraints.remove(c)
        cam.parent = None
        cam.rotation_mode = 'XYZ'
        data.sensor_width = 36.
        data.sensor_fit = 'HORIZONTAL'
        data.dof.use_dof = True
        data.dof.focus_object = None
        prev = None
        for f in range(0, base.FRAMES[sid] + 2):
            pos, m, lens, stop, focus = fn(f)
            wx, wy = wob(f, *WOB[sid])
            m = m @ Matrix.Rotation(wx, 3, 'Y') @ Matrix.Rotation(wy, 3, 'X')
            e = m.to_euler('XYZ', prev) if prev else m.to_euler('XYZ')
            prev = e
            cam.location = pos
            cam.rotation_euler = e
            cam.keyframe_insert(data_path='location', frame=f)
            cam.keyframe_insert(data_path='rotation_euler', frame=f)
            data.lens = lens
            data.keyframe_insert(data_path='lens', frame=f)
            data.dof.aperture_fstop = stop
            fwd = m @ Vector((0, 0, -1))
            data.dof.focus_distance = max(.15, (focus - pos).dot(fwd))
            data.dof.keyframe_insert(data_path='focus_distance', frame=f)
        for idb in (cam, data):
            act = idb.animation_data.action if idb.animation_data else None
            if not act:
                continue
            try:
                curves = act.fcurves
            except Exception:
                curves = []
            for fc in curves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
