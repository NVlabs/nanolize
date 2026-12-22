"""Camera proposal c3 (bold). apply(shots=None) sets CAM_<id> for each shot. Needs only base."""
import bpy
from mathutils import Vector
import base

# per shot: keys [(frame_fraction 0..1, pos, aim)], up, lens, fstop, focus point
def _setups():
    S = {}
    S['S1'] = dict(keys=[(0, (-32.6, 0, -33.4), (0, 0, 3.6)), (1, (-31.9, 0, -32.2), (0, 0, 4.2))],
                   up=(0, 0, 1), lens=24, fstop=8, focus=(-3, 0, -3))
    S['S2'] = dict(keys=[(0, (-17.38, -2.42, 100), (-3.9, -5.3, 1.0)), (1, (-17.55, -4.35, 100), (-4.1, -5.6, 1.5))],
                   up=(1, 0, 0), lens=92, fstop=8, focus=(-1.94, .42, 5.65))
    S['S3'] = dict(keys=[(0, (-4.42, -5.32, 4.30), (-2.40, -4.36, 4.50)), (.68, (-4.33, -5.27, 4.33), (-2.40, -4.38, 4.50)),
                         (1, (-4.33, -5.27, 4.33), (-2.40, -4.38, 4.50))],
                   up=(0, 0, 1), lens=35, fstop=8, focus=(-2.3, -4.0, 4.4))
    return S

def apply(shots=None):
    S = _setups()
    for sid in (shots if shots is not None else list(S)):
        cam = bpy.data.objects.get('CAM_' + str(sid))
        if sid not in S or cam is None:
            continue
        c = S[sid]
        n = base.FRAMES.get(sid, 96) if hasattr(base, 'FRAMES') else 96
        cam.animation_data_clear()
        if cam.data.animation_data: cam.data.animation_data_clear()
        for k in list(cam.constraints): cam.constraints.remove(k)
        cam.parent = None
        cam.rotation_mode = 'QUATERNION'
        d = cam.data
        d.lens = c['lens']; d.sensor_width = 36; d.sensor_fit = 'HORIZONTAL'
        d.clip_start = .025; d.clip_end = 1e9
        d.dof.use_dof = True; d.dof.focus_object = None
        d.dof.aperture_fstop = c['fstop']
        d.dof.focus_distance = (Vector(c['keys'][0][1]) - Vector(c['focus'])).length
        prev = None
        for t, p, a in c['keys']:
            f = round(1 + t * (n - 1))
            cam.location = p
            q = base.camera_rotation(p, a, c['up'])
            if prev is not None and prev.dot(q) < 0: q.negate()
            prev = q.copy()
            cam.rotation_quaternion = q
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
        if cam.animation_data and cam.animation_data.action:
            for fc in cam.animation_data.action.fcurves:
                for k in fc.keyframe_points: k.interpolation = 'LINEAR'
