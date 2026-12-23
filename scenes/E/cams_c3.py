"""Camera proposal c3 (bold). One fixed mounting per shot: the rim does not move inside a take.
apply(shots=None) re-seats CAM_<id>; needs no file but itself."""
import json
import os
import bpy
from mathutils import Vector, Matrix
from math import radians

# loc, aim (a point the optical axis passes through), roll about the axis (degrees, + = clockwise horizon),
# lens (mm, 36 mm gate), f-stop, focus keys (frame, metres)
SETUPS = {
    'S1': dict(loc=(.120, -.399, -.066), aim=(.062, 0., -.085), roll=0., lens=38., fstop=38.,
               focus=((1, .317), (9, .465), (19, 1.6), (31, 10.), (70, 10.))),
    'S2': dict(loc=(-.085, -.625, .022), aim=(.055, 0., -.013), roll=0., lens=38., fstop=32.,
               focus=((1, 12.), (141, 12.))),
    'S3': dict(loc=(.002, -.356, -.009), aim=(.035, 0., .000), roll=0., lens=38., fstop=38.,
               focus=((1, 10.), (70, 10.))),
    'S4': dict(loc=(.075, -.234, -.070), aim=(.073, 0., -.067), roll=0., lens=38., fstop=42.,
               focus=((1, .166), (6, .179), (13, .39), (22, 3.6), (31, 12.), (70, 12.))),
}
FRAMES = {'S1': 70, 'S2': 141, 'S3': 70, 'S4': 70}

_ov = os.environ.get('C3_OVERRIDE')          # test hook only; unset in production
if _ov:
    try:
        for _k, _v in json.loads(_ov).items():
            SETUPS[_k].update(_v)
    except Exception as _e:
        print('C3_OVERRIDE ignored:', _e)


def _seat(sid, s):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or cam.type != 'CAMERA':
        return
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    for c in list(cam.constraints):
        cam.constraints.remove(c)
    cam.parent = None
    loc = Vector(s['loc'])
    q = (Vector(s['aim']) - loc).to_track_quat('-Z', 'Y')
    m = q.to_matrix() @ Matrix.Rotation(radians(-s.get('roll', 0.)), 3, 'Z')
    cam.rotation_mode = 'XYZ'
    cam.location = loc
    cam.rotation_euler = m.to_euler('XYZ')
    cam.scale = (1., 1., 1.)
    n = FRAMES.get(sid, 70)
    try:
        import base
        n = base.TAKES.get(sid, n)
    except Exception:
        pass
    # pinned: identical keys at both ends, so the rim is registered through the take and its time cut
    for f in (1, n):
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = s['lens']
    data.shift_x = s.get('shift_x', 0.)
    data.shift_y = s.get('shift_y', 0.)
    data.clip_start = .004
    data.clip_end = 1.e9
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = s['fstop']
    data.dof.aperture_blades = 8
    for f, z in s['focus']:
        data.dof.focus_distance = z
        data.dof.keyframe_insert('focus_distance', frame=f)


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        s = SETUPS.get(sid)
        if s is None:
            continue
        _seat(sid, s)
