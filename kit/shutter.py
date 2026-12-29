import json

import bpy

KEY = 'c2v_shutter'
WHY = ('contract', 'author', 'default', 'none')


def number(v):
    """A shutter time as contracts.json may give it: a finite number from 0 to 2, never a truth value."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if 0 <= v <= 2 else None


def wanted(con, sid):
    """What the contract side asks for one shot: ('contract', X), ('default', X) or (None, None)."""
    shot = [s for s in (con or {}).get('shots', []) if isinstance(s, dict) and str(s.get('id', '')).upper() == str(sid).upper()]
    x = number(shot[0].get('shutter')) if shot else None
    if x is not None:
        return 'contract', x
    x = number((con or {}).get('shutter'))
    return ('default', x) if x else (None, None)


def optics(scene):
    """The settings that hold the shutter position: the render settings since Blender 4.2, Cycles' own before.
    Asked of the file, not assumed: a value written to the wrong one is lost without an error."""
    return scene.render if hasattr(scene.render, 'motion_blur_position') else scene.cycles


def state(scene):
    r = scene.render
    return dict(on=bool(r.use_motion_blur), shutter=round(float(r.motion_blur_shutter), 6), position=str(optics(scene).motion_blur_position))


def notes(scene):
    obs = [o for o in scene.objects if not o.hide_render]
    cam = scene.camera
    return dict(objects=len(obs),
                objects_off=sum(1 for o in obs if not o.cycles.use_motion_blur),
                deform_off=sum(1 for o in obs if o.cycles.use_motion_blur and not o.cycles.use_deform_motion),
                steps_max=max([int(o.cycles.motion_steps) for o in obs] or [0]),
                camera_off=bool(cam is not None and not cam.cycles.use_motion_blur))


def put(scene, st):
    r = scene.render
    r.use_motion_blur = st['on']
    r.motion_blur_shutter = st['shutter']
    optics(scene).motion_blur_position = st['position']


def decide(scene, con, sid):
    """Apply the rule to this scene for shot SID and return the record."""
    who, x = wanted(con, sid)
    try:
        prev = json.loads(scene.get(KEY) or 'null')
    except (TypeError, ValueError):
        prev = None
    if isinstance(prev, dict) and prev.get('changed') is True and prev.get('now') == state(scene) and isinstance(prev.get('before'), dict):
        if [prev.get('why'), prev.get('want')] == [who, x]:
            return dict(prev, notes=notes(scene), again=True)   # the decision taken at the build stands
        put(scene, prev['before'])                              # another contract since: back to the file as authored
    if KEY in scene.keys():
        del scene[KEY]
    before = state(scene)
    if who == 'contract':
        why = who
        if x > 0:
            put(scene, dict(on=True, shutter=x, position='CENTER'))
        elif before['on']:
            scene.render.use_motion_blur = False
    elif before['on']:
        why = 'author'
    elif who == 'default':
        why = who
        put(scene, dict(on=True, shutter=x, position='CENTER'))
    else:
        why = 'none'
    now = state(scene)
    if why in ('contract', 'default') and (now['on'] != (x > 0) or (x > 0 and (abs(now['shutter'] - x) > 1e-6 or now['position'] != 'CENTER'))):
        raise RuntimeError('the shutter could not be set to %s: the file gives %s (is the value driven?)' % (x, now))
    rec = dict(why=why, want=x, changed=now != before, before=before, now=now)
    if rec['changed']:
        scene[KEY] = json.dumps(rec, sort_keys=True)
    return dict(rec, notes=notes(scene))
