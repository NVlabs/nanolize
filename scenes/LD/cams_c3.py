"""Camera proposal c3 for scene D, "Through the sound barrier".

Same physical mounts as the lead (base.camera_at: fixed ground tracking heads
and the ALOTS aircraft track, so every cloud sightline the builders used still
holds). What changes is what an operator changes: the lens, where in the gate
the ship is held, and how the head trails and recovers. No roll, ever.
Needs only this file and base.
"""
import math
import bpy
from mathutils import Vector
import base as b

GATE = 36.0
# lens mm, f-stop, body station (m along the axis) that the marks refer to
SETUP = {
    'S1': (285., 8., 54.),
    'S2': (116., 8., -144.),
    'S3': (2450., 11., 62.),
    'S4': (2100., 11., 40.),
    'S5': (640., 8., 0.),
}
# (frame, x%, y%) of that station in the gate, from the top left.
# Knots outside 1..N give the tangents; the head never stops dead.
PAN = {
    # ship right of centre, the sunlit cloud edge is the counterweight on the left
    'S1': [(-6, 57.0, 42.0), (1, 57.5, 40.5), (13, 58.0, 36.9), (24, 57.9, 39.1),
           (37, 58.6, 37.7), (47, 59.5, 35.0), (57, 58.9, 38.3), (66, 58.7, 37.3),
           (78, 59.8, 35.3)],
    # the whole measure stands right of centre, air above the tip
    'S2': [(-5, 53.9, 49.6), (1, 54.4, 48.6), (16, 55.5, 45.4), (27, 55.1, 47.3),
           (36, 55.9, 46.9), (50, 56.6, 44.9), (61, 56.3, 47.0), (76, 57.1, 45.5)],
    # ship on the left of the gate, the collar near the middle, open blue ahead of the nose
    'S3': [(-4, 42.6, 51.6), (1, 43.4, 50.2), (14, 45.8, 45.8), (23, 44.9, 47.8),
           (36, 46.2, 46.0), (44, 47.0, 45.2), (57, 45.1, 48.4), (63, 45.3, 48.2),
           (76, 48.0, 43.8)],
    # ship in the upper right third, the spear runs the whole diagonal
    'S4': [(-4, 65.0, 36.1), (1, 65.8, 34.7), (15, 67.9, 30.9), (26, 66.9, 33.3),
           (38, 69.0, 30.9), (46, 70.3, 29.6), (59, 69.4, 31.5), (76, 72.8, 28.8)],
    # a small point low and left, climbing into empty blue; then matched
    'S5': [(-5, 31.4, 64.6), (1, 33.0, 63.2), (15, 37.4, 58.6), (23, 38.2, 58.4),
           (37, 42.0, 54.2), (49, 43.6, 52.6), (62, 47.6, 47.6), (74, 49.2, 45.8)],
}


def _uv(knots, f):
    for i, (a, c) in enumerate(zip(knots, knots[1:])):
        if f <= c[0]:
            p, q = knots[max(0, i - 1)], knots[min(len(knots) - 1, i + 2)]
            dt = c[0] - a[0]
            u = max(0., (f - a[0]) / dt)
            h = u * u * (3 - 2 * u)
            return tuple(.01 * ((1 - h) * a[j] + h * c[j] + u * (1 - u) * dt * (
                (1 - u) * (c[j] - p[j]) / (c[0] - p[0]) - u * (q[j] - a[j]) / (q[0] - a[0])))
                for j in (1, 2))
    return tuple(x * .01 for x in knots[-1][1:])


def _pose(sid, f):
    lens, _, mark = SETUP[sid]
    eye = b.camera_at(sid, f)
    x, y = _uv(PAN[sid], f)
    dx, dy = (x - .5) * GATE / lens, (.5 - y) * GATE * 9 / 16 / lens
    ray = (b.axis(sid, f) * mark - eye).normalized()
    q = ray.to_track_quat('-Z', 'Y')
    for _ in range(4):
        q = (ray - (q @ Vector((dx, dy, 0))) / math.sqrt(1 + dx * dx + dy * dy)
             ).to_track_quat('-Z', 'Y')
    return eye, q


def _one(sid):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or cam.type != 'CAMERA':
        return
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    for c in list(cam.constraints):
        cam.constraints.remove(c)
    lens, fstop, _ = SETUP[sid]
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = GATE
    data.lens = lens
    data.shift_x = data.shift_y = 0.
    data.clip_start = 1.
    data.clip_end = 1.e9
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = fstop
    data.dof.aperture_blades = 9
    cam.rotation_mode = 'QUATERNION'
    prev = None
    for f in range(0, b.N[sid] + 2):
        eye, q = _pose(sid, f)
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        prev = q.copy()
        cam.location, cam.rotation_quaternion = eye, q
        data.dof.focus_distance = (eye - b.axis(sid, f) * 60.).length
        data.keyframe_insert(data_path='dof.focus_distance', frame=f)
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_quaternion', frame=f)
    for owner in (cam, data):
        act = owner.animation_data.action if owner.animation_data else None
        if act:
            for fc in act.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = 'LINEAR'


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUP)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        sid = str(sid).upper()
        if sid in SETUP and sid in b.N:
            try:
                _one(sid)
            except Exception as e:  # never break the build for the others
                print('cams c3: skipped', sid, repr(e))
