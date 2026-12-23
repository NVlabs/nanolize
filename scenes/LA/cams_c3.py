"""Camera proposal c3 (bold) for scene A, 'The last connections'.

S1: a range camera almost on the water. The lagoon fills the lower third as a
    broken mirror, the pad stands small and whole on the right third, the
    lower left stays plain water for the caption.
S2: the same west bracket, but at the height of the plugs: the three silver
    faces, the three empty sockets on the ship and the coast horizon lie on
    one level line, and the gap opens along it.

Only CAM_<id> objects are touched. Needs nothing but base/shared.
"""
import json
import math
import os

import bpy
from mathutils import Vector

import base

# ---------------------------------------------------------------- setups
SETUPS = {
    'S1': dict(
        loc=(766.05, -642.75, base.SEA + 1.15),      # 1.15 m above the lagoon
        aim=(0., 6., base.SEA + 1.15),               # level: verticals stay vertical
        lens=(78., 79.6),                            # a breath of a creep, first to last
        shift_x=-.161, shift_y=(.1125, .1110),
        fstop=5.6, focus=1002., blades=8,
    ),
    'S2': dict(
        loc=(-11.30, 17.10, 41.20),                  # plug height, NW corner of the free zone
        aim=(-6.65, 14.08, 41.20),                   # level: hull and horizon stay square
        lens=(28., 28.),
        shift_x=-.030, shift_y=(.030, .030),
        fstop=3.5, blades=8,
    ),
}
_env = os.environ.get('C3_CAMS')            # experiments only; never set on the farm
if _env:
    for _k, _v in json.loads(_env).items():
        SETUPS[_k].update(_v)


def _clear(obj):
    for ob in (obj, obj.data):
        if ob.animation_data:
            ob.animation_data_clear()
    for c in list(obj.constraints):
        obj.constraints.remove(c)
    obj.parent = None
    obj.delta_location = (0., 0., 0.)
    obj.delta_rotation_euler = (0., 0., 0.)


def _ease(obj_or_data):
    ad = obj_or_data.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()


def _one(sid):
    cfg = SETUPS[sid]
    obj = bpy.data.objects.get('CAM_' + sid)
    if obj is None or obj.type != 'CAMERA':
        return
    n = base.FRAMES[sid]
    _clear(obj)
    data = obj.data
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = base.GATE
    data.clip_start = .035
    data.clip_end = 50000.
    data.shift_x = cfg['shift_x']
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = cfg['fstop']
    data.dof.aperture_blades = cfg['blades']
    loc = Vector(cfg['loc'])
    aim = Vector(cfg['aim'])
    obj.rotation_mode = 'XYZ'
    obj.location = loc
    obj.rotation_euler = (aim - loc).to_track_quat('-Z', 'Y').to_euler()
    for i, f in enumerate((1, n)):
        obj.keyframe_insert('location', frame=f)
        obj.keyframe_insert('rotation_euler', frame=f)
        data.lens = cfg['lens'][i]
        data.shift_y = cfg['shift_y'][i]
        data.keyframe_insert('lens', frame=f)
        data.keyframe_insert('shift_y', frame=f)
    _ease(data)
    if sid == 'S1':
        data.dof.focus_distance = cfg['focus']
    else:
        # Follow focus on the travelling face, measured along the lens axis.
        forward = (aim - loc).normalized()
        for f in range(0, n + 2):
            nose, _yaw = base.carrier_pose(base.time_at(f, sid))
            d = forward.dot(Vector(nose) - loc) + .078
            data.dof.focus_distance = max(.6, d)
            data.dof.keyframe_insert('focus_distance', frame=f)
        try:
            base.s.pad_shiver(obj, n, base.T0[sid], site='tower')
        except Exception as e:                       # a still camera is still a camera
            print('c3 cams: no shiver on', sid, e)
    data.lens = cfg['lens'][0]
    data.shift_y = cfg['shift_y'][0]


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid in SETUPS and sid in base.FRAMES:
            _one(sid)
