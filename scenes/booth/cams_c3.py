"""Camera proposal c3 (bold). apply(shots=None) re-keys CAM_<id> for each shot. Needs only base."""
import os
import bpy
from mathutils import Vector

# per shot: variants of (pos_in, pos_out, aim_in, aim_out, lens, fstop, focus or None(=aim distance), roll_deg)
V = {
 'S1': {
  'a': ((1.62,-3.50,1.09),(1.30,-3.34,1.12),(-.55,-1.00,1.30),(-.62,-.95,1.33),21,4.0,None,0),
  'b': ((2.55,-3.50,2.22),(2.30,-3.30,2.20),(-.50,-1.00,1.00),(-.58,-.95,1.05),17,4.0,None,0),
  'c': ((2.30,-3.52,2.20),(2.02,-3.32,2.14),(-.80,-1.35,.95),(-.86,-1.25,1.00),19,4.0,None,0),
 },
 'S2': {
  'a': ((.60,-1.32,.66),(.54,-1.12,.68),(-.76,-.50,1.10),(-.76,-.48,1.12),17,4.0,None,0),
  'b': ((.15,-1.98,1.25),(.12,-1.80,1.25),(-.74,-.45,1.10),(-.75,-.45,1.12),21,4.0,None,0),
  'c': ((.24,-1.92,1.04),(.20,-1.72,1.05),(-.76,-.50,1.03),(-.76,-.50,1.05),18,4.0,None,0),
 },
 'S3': {'a': None},
 'S4': {
  'a': ((.05,-.22,1.61),(.045,-.14,1.60),(-1.9,23.64,-2.0),(-1.7,23.64,-1.85),24,8.0,18.,0),
  'b': ((.02,-1.30,1.55),(.02,-1.05,1.545),(-.03,0,1.475),(-.03,0,1.47),50,8.0,18.,0),
  'c': ((.0,-.42,1.57),(.0,-.30,1.56),(-.6,23.64,-.8),(-.5,23.64,-.75),28,8.0,18.,0),
 },
 'S5': {
  'a': ((.02,-1.02,.20),(-.03,-.93,.21),(-.75,-.46,.56),(-.75,-.46,.58),30,5.6,None,0),
  'b': ((.30,-.52,.19),(.24,-.52,.20),(-.75,-.48,.58),(-.75,-.48,.60),32,5.6,None,0),
  'c': ((.36,-.68,.19),(.30,-.65,.20),(-.75,-.46,.50),(-.75,-.46,.52),35,5.6,None,0),
 },
 'S6': {
  'a': ((2.10,5.00,-1.20),(2.00,4.82,-1.15),(-.35,2.60,1.25),(-.37,2.55,1.27),19,4.0,None,0),
  'b': ((3.20,5.85,-1.02),(3.06,5.67,-.99),(.55,2.0,-.16),(.52,2.0,-.13),19,4.0,None,0),
  'c': ((1.50,5.60,-1.20),(1.42,5.40,-1.16),(-.75,3.20,1.20),(-.75,3.10,1.22),18,4.0,None,0),
 },
}
PICK = {'S1':'c','S2':'c','S3':'a','S4':'a','S5':'c','S6':'b'}
SWAY = {'S1':.0010,'S2':.0010,'S3':0.,'S4':.0006,'S5':.0008,'S6':.0006}

def _pick():
    p = dict(PICK)
    for kv in os.environ.get('CAMVAR','').split(','):
        if '=' in kv:
            k, v = kv.split('=')
            p[k] = v
    return p

def _frames(sid):
    try:
        import base
        return int(base.FRAMES[sid])
    except Exception:
        return int(bpy.context.scene.frame_end)

def _one(sid, spec):
    ob = bpy.data.objects.get('CAM_' + sid)
    if ob is None or ob.type != 'CAMERA' or spec is None:
        return
    n = _frames(sid)
    a, b, c, d, lens, fstop, focus, roll = spec
    ob.animation_data_clear()
    ob.data.animation_data_clear()
    for con in list(ob.constraints):
        ob.constraints.remove(con)
    ob.parent = None
    ob.rotation_mode = 'XYZ'
    cam = ob.data
    cam.lens = lens
    cam.sensor_width = 36
    cam.dof.use_dof = True
    cam.dof.focus_object = None
    cam.dof.aperture_fstop = fstop
    for f, pos, aim in ((1, a, c), (n, b, d)):
        ob.location = pos
        v = Vector(aim) - Vector(pos)
        q = v.to_track_quat('-Z', 'Y')
        ob.rotation_euler = q.to_euler('XYZ', ob.rotation_euler)
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_euler', frame=f)
        cam.dof.focus_distance = focus or v.length
        cam.dof.keyframe_insert('focus_distance', frame=f)
    # constant speed: the shot is cut out of a longer, slow move
    for ad in (ob.animation_data, cam.animation_data):
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = 'LINEAR'
    # a tripod that is not perfectly still (noise modifier: lives in the file, no Python)
    amp = SWAY.get(sid, 0.)
    if amp and ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path == 'rotation_euler' and fc.array_index in (0, 2):
                m = fc.modifiers.new('NOISE')
                m.strength = amp * 2
                m.scale = 35 + 9 * fc.array_index
                m.phase = 3.7 * (fc.array_index + 1) + len(sid)
                m.depth = 1

def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if isinstance(shots, str):
        shots = [shots]
    p = _pick()
    for sid in (shots if shots is not None else list(V)):
        if sid not in V:
            continue
        try:
            _one(sid, V[sid].get(p.get(sid, 'a')))
        except Exception as e:
            print('CAMS c3', sid, 'failed', e)
