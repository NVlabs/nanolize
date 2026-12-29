"""Camera animation for B.S3 in local frames."""
import math
from math import radians as rad, sin, cos, atan2, asin, sqrt
import bpy
from mathutils import Vector
import base

SENSOR = 36.
ASPECT = 9. / 16.

def _ease(a, c, f):
    """Mostly linear travel with soft ends (a shot cut from a longer move)."""
    t = max(0., min(1., (f - a) / float(c - a)))
    return .6 * t + .4 * t * t * (3. - 2. * t)


def _mix(p, q, t):
    return tuple(a + (b - a) * t for a, b in zip(p, q))


def _hand(f, ph):
    """An operator following by hand: a slow lag of about half a percent of the frame."""
    return .0045 * sin(f * .19 + ph) + .0025 * sin(f * .43 + 2.3 * ph)


def _aim(eye, target, u, v, lens):
    """Euler XYZ (pitch, 0, yaw) that puts target at frame position (u, v)."""
    cx = (u - .5) * SENSOR / lens
    cy = (.5 - v) * SENSOR * ASPECT / lens
    cz = -1.
    n = sqrt(cx * cx + cy * cy + 1.)
    w = (Vector(target) - Vector(eye)).normalized()
    r0 = sqrt(cy * cy + cz * cz)
    th = asin(max(-1., min(1., w.z * n / r0))) - atan2(cz, cy)
    hx, hy = cx, cy * cos(th) - cz * sin(th)
    ps = atan2(w.y, w.x) - atan2(hy, hx)
    return th, ps


def pose(sid, f):
    n = base.LENGTHS[sid]
    b = base.beat_frame(sid, f)
    k = _ease(1, 70, f)
    _d = .5
    kd = _ease(1, 58, f)
    eye = base.world(12.0, -.4 - _d + _d * kd, .16 - .07 * k)
    tgt = base.world(3.84, 0., .50 + .55 * base.clearance(b))
    uv = (.50, .57)
    lens = 75.
    foc = base.world(4.2, 0., .55)
    stop = 8.
    return Vector(eye), Vector(tgt), uv, lens, Vector(foc), stop


def _clear(idblock):
    if idblock.animation_data:
        idblock.animation_data_clear()


def _one(sid):
    ob = bpy.data.objects.get('CAM_' + sid)
    if ob is None or sid != 'S3' or ob.type != 'CAMERA':
        return False
    cam = ob.data
    _clear(ob)
    _clear(cam)
    for c in list(ob.constraints):
        ob.constraints.remove(c)
    ob.parent = None
    ob.rotation_mode = 'XYZ'
    ob.scale = (1., 1., 1.)
    cam.sensor_fit = 'HORIZONTAL'
    cam.sensor_width = SENSOR
    cam.shift_x = cam.shift_y = 0.
    cam.dof.use_dof = True
    cam.dof.focus_object = None
    cam.clip_start = .02 if sid in ('S1', 'S3') else .1
    cam.clip_end = 65000.
    last = None
    for f in range(0, base.LENGTHS[sid] + 2):
        eye, tgt, uv, lens, foc, stop = pose(sid, f)
        th, ps = _aim(eye, tgt, uv[0], uv[1], lens)
        if last is not None:
            while ps - last > math.pi: ps -= 2 * math.pi
            while ps - last < -math.pi: ps += 2 * math.pi
        last = ps
        ob.location = eye
        ob.rotation_euler = (th, 0., ps)
        cam.lens = lens
        cam.dof.aperture_fstop = stop
        fwd = Vector((-sin(ps) * sin(th), cos(ps) * sin(th), -cos(th)))
        cam.dof.focus_distance = max(.05, (foc - eye).dot(fwd))
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_euler', frame=f)
        cam.dof.keyframe_insert('focus_distance', frame=f)
    for idb in (ob, cam):
        for fc in idb.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    return True


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = ['S3']
    if isinstance(shots, str):
        shots = [shots]
    done = []
    for sid in shots:
        try:
            sid = str(sid).upper()
            if _one(sid):
                done.append(sid)
        except Exception as e:            # never break the build for a camera
            print('Camera: %s skipped (%s)' % (sid, e))
    return done
