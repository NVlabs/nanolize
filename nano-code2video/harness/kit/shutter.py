# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""shutter.py: the motion blur of a shot is decided once, when the shot is set up, and the file carries it from then on.

    import shutter
    record = shutter.decide(scene, contract, 'S2')

Called by build.py when it sets up one shot with its shot module (`--shot S2`) and by shotcheck.py at the lock, on
the file the farm will render. The lock's time test runs with it, the saved file has it, and the finish may not
change it afterwards (the shutter is protected): the finish and the farm render it.
The stills are another matter. A still is judged for detail, and a blurred still of a shot that moves loses against
a sharp one of a shot that stands; judged on blurred stills, the harness would select for shots in which nothing
moves. So every still that is shown for judging (the proofs of the lock, the previews of build.py, the views and
strips) is rendered with motion blur switched off for that render only, the record of the lock says so
(`proofs`), and the judges are told. Motion is judged on the strip; the real frame is seen at the finish.

Who decides, in this order (`why` in the record):
  contract   the shot's entry of contracts.json has `"shutter": X`. X > 0: motion blur on, the shutter open for X of
             the frame interval, centred on the frame. X = 0: no motion blur. The contract is the earlier decision,
             so it holds whatever the shot's files set; where it replaces an author's values, `before` in the
             record keeps them.
  author     no such entry, and the file has motion blur switched on: nothing is touched. The values are the
             author's, to the last digit.
  default    no such entry, motion blur is off in the file, and contracts.json has a top-level `"shutter": X` with
             X > 0 (the scheduler writes its config key `shutter` there, 0.5 unless the config says otherwise):
             motion blur on, shutter X, centred on the frame. The default never replaces an author's.
  none       nothing asks for it: the file stays as it was authored.

Only three scene values are ever written: render.use_motion_blur, render.motion_blur_shutter and the shutter
position (render.motion_blur_position; before Blender 4.2 it was Cycles' own, see optics()). The switches of single
objects (cycles.use_motion_blur, use_deform_motion, motion_steps), the shutter curve and the rolling shutter are the
author's and are only counted in the record.

The record is returned and, when the rule changed the scene, kept in the file as the scene property
`c2v_shutter`: a second call on the same file (the lock after the build) finds it and does not take the rule's own
first decision for the author's. It returns the same record, or, where the contract has changed in between, puts
the file back as it was authored and decides again.

What Cycles needs for the blur to be true to the motion, and what the record therefore counts (`notes`):
  - an object with cycles.use_motion_blur off is rendered sharp while it moves (`objects_off`);
  - an object that changes shape (armature, shape keys, Geometry Nodes) is blurred only with use_deform_motion,
    and only while its vertex count stays the same over the shutter time (`deform_off`);
  - the camera is an object too: with its switch off a camera move leaves no blur (`camera_off`);
  - one motion step is a straight line through three moments of the shutter time; a fast turn (a wheel, a
    propeller) needs more steps, which is the author's decision (`steps_max`);
  - centred on the frame, the shutter of frame 1 opens before frame 1: what is keyed from frame 1 on stands still
    for that first half, so the first frame of a shot carries about half the blur of the second.
"""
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
