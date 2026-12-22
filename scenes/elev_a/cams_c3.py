"""Camera proposal c3 (bold). Only CAM_<shot> objects are touched.
Needs no file but itself. CAMVAR="S1=b,S4=c" selects test variants (default = chosen)."""
import math, os
import bpy
from mathutils import Vector

FRAMES = dict(S1=88, S2=68, S3=88, S4=140)
SIZE_FSTOP = dict(S1=8., S2=5.6, S3=8., S4=11.)

# variant: lens, focus point, sway amplitude (rad), keys [(frame, location, aim)]
SETUPS = {
 'S1': {
  # low on the breakwater crown at the 240 deg gap axis: wall lip near, water under spans, fork in a big sky
  'a': dict(lens=28., focus=(0, 0, 111), sway=.0006,
            keys=[(1, (-512., -296., 10.6), (-30., 30., 96.)), (88, (-510.6, -297.4, 11.5), (-30., 30., 98.))]),
  'd': dict(lens=32., focus=(0, 0, 111), sway=.0006,
            keys=[(1, (-513., -297., 23.4), (38., -22., 84.)), (88, (-511.4, -298.6, 24.2), (38., -22., 85.5))]),
  'e': dict(lens=50., focus=(0, 0, 111), sway=.0006,
            keys=[(1, (-757., -488.5, 39.6), (60., -45., 104.)), (88, (-754., -491.5, 40.2), (60., -45., 105.5))]),
  'b': dict(lens=45., focus=(0, 0, 111), sway=.0006,
            keys=[(1, (-756.6, -488.2, 46.5), (95., -70., 98.)), (88, (-753., -492., 46.7), (95., -70., 100.))]),
  'c': dict(lens=50., focus=(0, 0, 111), sway=.0006,
            keys=[(1, (-700., -455., 130.), (40., -20., 70.)), (88, (-697., -458., 130.5), (40., -20., 71.))]),
 },
 'S2': {
  # from the wet floor: 07 stands over us, line leaves through the roof, board at right
  'a': dict(lens=18., focus=(0, -3.5, 12.6), sway=.0010,
            keys=[(1, (13.1, -18.6, 6.42), (3.9, -2., 15.0)), (68, (12.75, -18.45, 6.46), (3.8, -2., 15.3))]),
  'e': dict(lens=18., focus=(0, -3.5, 12.6), sway=.0010,
            keys=[(1, (11.9, -15.9, 6.42), (3.7, -2., 15.5)), (68, (11.6, -15.75, 6.46), (3.6, -2., 15.8))]),
  'b': dict(lens=22., focus=(0, -3.5, 12.6), sway=.0010,
            keys=[(1, (13.8, -20.4, 7.6), (3.8, -2., 14.4)), (68, (13.4, -20.25, 7.65), (3.7, -2., 14.7))]),
  'c': dict(lens=16., focus=(0, -3.5, 12.6), sway=.0010,
            keys=[(1, (16.2, -13.2, 6.5), (5.2, -2., 14.)), (68, (15.9, -13.1, 6.55), (5.1, -2., 14.3))]),
 },
 'S3': {
  'a': dict(lens=45., focus=(-1.6, -3.5, 15.2), sway=.0008,
            keys=[(1, (-7.5, -12.3, 13.5), (-2.35, -3.3, 14.62)), (88, (-7.38, -12.2, 13.55), (-2.3, -3.3, 14.97))]),
  'b': dict(lens=35., focus=(-1.6, -3.5, 15.2), sway=.0008,
            keys=[(1, (-7.2, -9.6, 16.5), (-2.4, -3.3, 14.9)), (88, (-7.1, -9.55, 16.5), (-2.4, -3.3, 15.05))]),
  'c': dict(lens=50., focus=(-1.6, -3.5, 15.2), sway=.0008,
            keys=[(1, (-4.6, -12.9, 13.3), (-1.9, -3.3, 15.0)), (88, (-4.5, -12.85, 13.33), (-1.9, -3.3, 15.15))]),
 },
 'S4': {
  # crouched on the gallery, X=0, no roll: line stays at 50 % width; the vanishing point sits well inside the sky
  'a': dict(lens=20., focus=(0, -11., 179.8), sway=0.,
            keys=[(1, (0., -12., 176.98), 75.0), (140, (0., -12., 176.98), 77.5)]),
  'b': dict(lens=16., focus=(0, 0, 226), sway=0.,
            keys=[(1, (0., -12., 176.98), 72.5), (140, (0., -12., 176.98), 74.5)]),
  'c': dict(lens=24., focus=(0, 0, 226), sway=0.,
            keys=[(1, (0., -12.9, 176.8), 76.0), (140, (0., -12.9, 176.8), 78.5)]),
 },
}
CHOSEN = dict(S1='e', S2='e', S3='a', S4='a')


def _variant(sid):
    v = CHOSEN[sid]
    for part in os.environ.get('CAMVAR', '').split(','):
        if part.startswith(sid + '=') and part[3:] in SETUPS[sid]:
            v = part[3:]
    return SETUPS[sid][v]


def _rot(loc, aim):
    if isinstance(aim, (int, float)):            # elevation in degrees, looking due north, zero roll
        return (math.pi / 2 + math.radians(aim), 0., 0.)
    v = Vector(aim) - Vector(loc)
    return (math.pi / 2 + math.atan2(v.z, math.hypot(v.x, v.y)), 0., -math.atan2(v.x, v.y))


def _one(sid):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or cam.type != 'CAMERA':
        return
    s = _variant(sid)
    cam.animation_data_clear()
    if cam.data.animation_data:
        cam.data.animation_data_clear()
    for c in list(cam.constraints):
        cam.constraints.remove(c)
    cam.parent = None
    cam.rotation_mode = 'XYZ'
    cam.scale = (1, 1, 1)
    d = cam.data
    d.type = 'PERSP'
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = s['lens']
    d.shift_x = d.shift_y = 0.
    d.clip_start = .04
    d.clip_end = 1e7
    for f, loc, aim in s['keys']:
        cam.location = loc
        cam.rotation_euler = _rot(loc, aim)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    act = cam.animation_data.action if cam.animation_data else None
    if act:
        for fc in act.fcurves:
            for k in fc.keyframe_points:      # the shot is cut from a longer move: constant speed
                k.interpolation = 'LINEAR'
            fc.extrapolation = 'LINEAR'
            if s['sway'] and fc.data_path == 'rotation_euler' and fc.array_index in (0, 2):
                m = fc.modifiers.new('NOISE')   # heavy tripod, a few pixels, lives in the file
                m.scale = 38. + 9. * fc.array_index
                m.strength = s['sway'] * 2.
                m.phase = 3.7 * (fc.array_index + 1) + len(sid) + ord(sid[1])
                m.depth = 1
            fc.update()
    first = s['keys'][0][1]
    d.dof.use_dof = getattr(d.dof, 'use_dof', False)
    d.dof.focus_object = None
    d.dof.focus_distance = (Vector(s['focus']) - Vector(first)).length
    d.dof.aperture_fstop = SIZE_FSTOP[sid]


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid in SETUPS:
            _one(sid)
