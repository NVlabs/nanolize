"""Camera proposal c3 (bold) for C, The height of the tower.

apply(shots=None) re-mounts CAM_<id>: fixed position, lens, and a keyed head
(no roll, horizon level). S1 and S3 are hard mounts and get the shared
pad_shiver again on their delta rotation. Needs only base (and its shared).
"""
import bpy
from mathutils import Vector

# loc, lens (mm, 36 mm gate), aims [(frame, x, y, z)], optional shiver site
# and seed. Aim points are pad coordinates; the head has no roll.
SETUPS = {
    # one jacket between the casting and the hooded mast, from the deck socket
    'S1': dict(loc=(-12.55, 13.9, 5.05), lens=42.,
               aims=[(1, -1.6, 1.9, 5.85), (61, -1.6, 1.9, 5.85)],
               shiver='deck', seed=506),
    # from the east edge of the hardstand, looking up the gap
    'S2': dict(loc=(85., -14., -10.3), lens=40.,
               aims=[(1, 0., 11.5, 87.5), (62, 0., 11.5, 87.5)]),
    # the port, wider and pitched down: the letter, the bells, the fall below
    'S3': dict(loc=(-1.62, 14.08, 41.35), lens=24.,
               aims=[(1, -2.35, 5.28, 39.9), (62, -2.35, 5.28, 39.9)],
               shiver='tower', seed=508),
    # across the lagoon, wider: both banks whole, sky above the point
    'S4': dict(loc=(906.3078, -422.6183, -20.5), lens=56.,
               aims=[(1, 0., 8., 102.), (61, 0., 8., 102.)]),
    # 330 m out on the same bearing as the lead's tracker, looking up
    'S5': dict(loc=(318.8, -84.9, -22.6), lens=135., run_out=True,
               aims=[(1, 0., 14., 116.), (24, 0., 14., 117.5), (36, 0., 14., 121.5),
                     (56, 0., 13., 139.5), (80, 0., 8., 165.), (105, 0., 4., 207.)]),
}


def _aim(loc, target):
    return (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def _one(sid, cfg):
    import base
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None:
        return
    n = base.FRAMES.get(sid)
    if n is None:
        return
    cam.animation_data_clear()
    for c in list(cam.constraints):
        cam.constraints.remove(c)
    cam.parent = None
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.delta_location = (0., 0., 0.)
    cam.rotation_mode = 'XYZ'
    d = cam.data
    d.animation_data_clear()
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = cfg['lens']
    d.shift_x = cfg.get('shift_x', 0.)
    d.shift_y = cfg.get('shift_y', 0.)
    loc = Vector(cfg['loc'])
    prev = None
    for f, x, y, z in cfg['aims']:
        cam.location = loc
        e = _aim(loc, (x, y, z))
        if prev is not None:
            e.make_compatible(prev)
        prev = e.copy()
        cam.rotation_euler = e
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    act = cam.animation_data.action if cam.animation_data else None
    if act:
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            if fc.data_path == 'rotation_euler' and cfg.get('run_out'):
                # the head is still climbing at the out cut
                fc.keyframe_points[-1].handle_left_type = 'VECTOR'
            fc.update()
    if cfg.get('shiver'):
        try:
            base.s.pad_shiver(cam, n, base.time_at(1, sid), slow=base.CLOCK[sid][3] / 24,
                              seed=cfg.get('seed', 506), site=cfg['shiver'])
        except Exception as ex:      # a still mount is better than no camera
            print('C3 cams: shiver skipped on', sid, ex)
    cam['c3'] = 1


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        cfg = SETUPS.get(str(sid).upper())
        if cfg:
            _one(str(sid).upper(), cfg)
