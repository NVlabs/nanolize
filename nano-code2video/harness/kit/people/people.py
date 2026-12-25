# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""people.py: place the people a scene's contract asks for, and check them in the saved shot. Runs in Blender.

In a scene's own code (a region module or setup_shot), after the set and the lamps exist:

    import sys; sys.path.insert(0, "/home/c2v/kit/people"); import people
    rep = people.add(contract["people"], shot="S2")       # builds, animates, links lights; all or nothing

From the command line, on the saved shot file (the camera and frame range of that shot are what is checked):

    blender -b SHOT.blend --disable-autoexec --python-exit-code 1 -P ~/kit/people/people.py -- check CONTRACTS.json [--shot S2] [--out REPORT.json]
    blender -b SET.blend  --disable-autoexec --python-exit-code 1 -P ~/kit/people/people.py -- add CONTRACTS.json [--shot S2] [--save OUT.blend]

The "people" block of a contract (everything about who, where and how comes from here; nothing is built in):
  {"library": "~/assets/mocap", "seed": 5, "ground": 0.0, "collection": "PEOPLE",
   "outfits": [{"shirt": [0.3, 0.3, 0.32], "trousers": [0.1, 0.1, 0.11], "long": true, "cap": null}, ...],
   "roles": [{"id": "passer", "count": 3, "tags": ["walk"], "paths": [[[x, y], [x, y], ...], ...], "shots": ["S1", "S2"],
              "speed": [0.9, 1.12], "height": [1.62, 1.86]},
             {"id": "keeper", "count": 1, "tags": ["stand"], "spots": [[x, y, face_x, face_y]]}]}
  roles with "paths" walk (a cyclic action with all the tags, each figure another clip while there are any,
  its own phase, speed, height, outline and clothes); roles with "spots" stand and do a one-shot action.
  A path's corners are rounded to arcs of 6 m radius ("corner_radius" of a role changes it): tighter bends drag
  planted feet, see figures.walk.
  "shots": the shots a role appears in (default: all). "outfits": colours from the film's bible; without them
  neutral greys and earth colours are used. "ground": the z of the floor, or "auto" to find it under each figure.

check reports, and fails on: a driver or a constraint on a figure (motion must be keyframes only); a figure that
is not in the receiver sets of the lamps that light the ground it stands on (it would get bounced light only and render far too dark); a
glowing prop that is not camera-only; a figure taller in the picture than the kit's limit (250 px on a
2160-line frame: closer than that, the tube limbs, mitt hands and missing face show); two figures that would
read as copies; a walker whose planted feet slide more than 3 px of a 2160-line frame at his size in the picture
(never less than 20 mm: wrong path speed, or a bend that is too tight); a sole more than 15 mm under the figure's own
ground level; a figure more than 30 mm above or under the floor found beneath him (at the shot's first frame).
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures  # noqa: E402

SLIDE_MM = 20.0        # travel of a planted sole of a walker that is allowed at any size
SLIDE_PX_2160 = 3.0    # ... and what is allowed beyond that: this many pixels of a 2160-line frame at the figure's size
SINK_MM = 15.0         # a sole below the figure's own ground level
FLOOR_MM = 30.0        # the figure's ground level against the floor found under him


def people_of(scene=None):
    return sorted((o for o in (scene or bpy.context.scene).objects if o.type == 'ARMATURE' and o.get('people_id')), key=lambda o: o.name)


def _floor(block, x, y):
    g = block.get('ground', 0.0)
    if g != 'auto':
        return float(g)
    from mathutils import Vector
    sc = bpy.context.scene
    hit, p, _n, _i, _o, _m = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((x, y, 1000.0)), Vector((0, 0, -1)))
    if not hit:
        raise ValueError('"ground": "auto" found no floor under (%.2f, %.2f)' % (x, y))
    return float(p.z)


def _planned(role, name, plan, col, f0, outfit, seed):
    import routing
    q = role['figure']
    first = f0 - q.get('at', 1) + 1
    if plan['stack'] == 'dressed':
        if os.environ.get('C2V_ASSETS_ALLOWED') != '1':
            raise ValueError('the dressed figure needs assets for the CC0 body and hands')
        import dressed
        arm = dressed.figure(name, q['action'], frame_start=first, collection=col,
                             **{k: q[k] for k in routing.BODY if k in q})
    else:
        arm = figures.figure(name, q['action'], frame_start=first, collection=col, seed=seed, outfit=outfit)
    arm['figure_request'] = json.dumps(q)
    return arm


def add(block, shot=None, frame_start=None, frame_end=None):
    """Build every figure the block asks for (for this shot). All or nothing: when one cannot be built, the ones
    already made are taken out again and the error is raised. Returns a report dict."""
    sc = bpy.context.scene
    f0 = int(frame_start if frame_start is not None else sc.frame_start)
    f1 = int(frame_end if frame_end is not None else sc.frame_end)
    if block.get('library'):
        figures.use_library(block['library'])
    seed = int(block.get('seed', 0))
    rnd = np.random.RandomState(seed)
    col = bpy.data.collections.get(block.get('collection', 'PEOPLE'))
    if col is None:
        col = bpy.data.collections.new(block.get('collection', 'PEOPLE'))
        sc.collection.children.link(col)
    outfits = block.get('outfits') or figures.OUTFITS
    there = people_of(sc)                                  # people already in the file: the new ones must differ from them too
    made, rows, k = [], [], len(there)
    try:
        for role in block.get('roles') or []:
            if shot and role.get('shots') and shot not in role['shots']:
                continue
            walking = bool(role.get('paths'))
            if not walking and not role.get('spots'):
                raise ValueError('role %s needs "paths" (walkers) or "spots" (standing figures)' % role.get('id'))
            plan = None
            if 'figure' in role:
                import routing
                plan = routing.cast(role, library=figures.LIBRARY, frames=f1 - f0 + 1, fps=figures.scene_fps(),
                                    hand=os.environ.get('C2V_CLOSEUP_HAND') or '~/assets/closeup/hand_hm08_L.npz')
                # Probe the place before spawning this actor. Its head would catch the ray.
                point = role['paths'][0][0] if walking else role['spots'][0]
                floor = _floor(block, *point[:2])
            else:
                names = figures.action_names(role.get('tags'), 'walk' if walking else 'clip')
            if not plan and not names:
                raise KeyError('role %s: the library has no %s action with the tags %s' % (role.get('id'), 'walking' if walking else 'one-shot', role.get('tags')))
            lo_h, hi_h = role.get('height') or [1.62, 1.86]
            lo_s, hi_s = role.get('speed') or ([0.9, 1.12] if walking else [0.85, 1.0])
            for i in range(int(role.get('count', 1))):
                name = 'PEOPLE_%s_%02d' % (role['id'], i)
                for attempt in range(1 if plan else 12):                 # draw again while he would read as a copy of someone
                    if plan:
                        arm = _planned(role, name, plan, col, f0, outfits[k % len(outfits)], seed * 1000 + k * 13)
                    else:
                        arm = figures.figure(name, names[(k + attempt // 4) % len(names)], outfit=outfits[(k + attempt) % len(outfits)],
                                             height=float(rnd.uniform(lo_h, hi_h)), seed=seed * 1000 + k * 13 + attempt, collection=col,
                                             frame_start=f0 - (0 if walking else int(rnd.randint(0, 24))), speed=float(rnd.uniform(lo_s, hi_s)),
                                             phase=float(rnd.rand()) if walking else 0.0)
                    if not any(figures.alike(arm, other) for other in made + there):
                        break
                    figures.remove([arm])
                else:
                    raise ValueError('role %s: no figure %d that differs from the others could be drawn: add clips or outfits' % (role['id'], i))
                made.append(arm)
                arm['people_id'] = name
                arm['people_role'] = str(role['id'])
                if walking:
                    pts = role['paths'][i % len(role['paths'])]
                    length = float(np.sum(np.linalg.norm(np.diff(np.array([p[:2] for p in pts], float), axis=0), axis=1)))
                    start = 0.0 if plan else float(rnd.uniform(0, 0.5)) * length
                    figures.walk(arm, pts, f0, f1, floor if plan else _floor(block, *pts[0][:2]), start=start,
                                 corner_radius=float(role.get('corner_radius', 6.0)))
                else:
                    sp = role['spots'][i % len(role['spots'])]
                    figures.place(arm, sp[:2], ground=floor if plan else _floor(block, *sp[:2]), face=sp[2:4] if len(sp) >= 4 else None,
                                  heading_deg=float(sp[2]) if len(sp) == 3 else 0.0)
                sc.frame_set(f0)                           # lamps are taken from the ground under him at the first frame
                link = figures.link_lights(figures.parts(arm))
                rows.append(dict(name=name, role=role['id'], action=arm['people_action'], height=round(arm['people_height'], 3),
                                 lit_like=link['like'], receiver_sets=link['collections']))
                k += 1
    except Exception:
        figures.remove(made)
        raise
    return dict(figures=rows, frames=[f0, f1], library=figures.LIBRARY, linked_lamps=len(figures.linked_lights()))


def check(shot=None):
    """(report, problems) of the figures in the open file, with its camera and frame range."""
    sc = bpy.context.scene
    arms = people_of(sc)
    f0, f1 = sc.frame_start, sc.frame_end
    H = sc.render.resolution_y * sc.render.resolution_percentage / 100.0
    top, low = figures.MAX_PX_2160 * H / 2160.0, figures.MIN_PX_2160 * H / 2160.0
    bad, rows = [], []
    if not arms:
        return dict(figures=[], camera=sc.camera.name if sc.camera else None, frames=[f0, f1]), bad
    if sc.camera is None:
        bad.append('the file has no active camera: sizes in the picture cannot be checked')
    linked = figures.linked_lights()
    planned = [arm for arm in arms if arm.get('figure_request')]
    pixels = {}
    if planned:
        import measure
        import routing
        slide, pixels, motion = measure.shot(arms, planned, f0, f1)
    else:
        slide = figures.measure_slide(arms, f0, f1)
    sc.frame_set(f0)
    for arm in arms:
        ps = figures.parts(arm)
        row = dict(name=arm.name, role=arm.get('people_role'), action=arm.get('people_action'))
        for d in figures.drivers(ps):
            bad.append('%s: %s (motion must be keyframes only)' % (arm.name, d))
        meshes = [o for o in ps if o.type == 'MESH']
        ground, floor = figures.floor_under(arm)
        row['ground'] = ground.name if ground is not None else None
        if floor is not None:
            gap = 1000.0 * (arm.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation.z - floor)
            row['above_floor_mm'] = round(gap, 1)
            if abs(gap) > FLOOR_MM:
                bad.append('%s stands %.0f mm %s the floor (%s) at frame %d: wrong "ground" in the contract, or a floor that is not level'
                           % (arm.name, abs(gap), 'above' if gap > 0 else 'under', ground.name, f0))
        if linked:
            want = (figures.receivers_of(ground), figures.blockers_of(ground)) if ground is not None else None
            for o in meshes:
                got = (figures.receivers_of(o), figures.blockers_of(o))
                if want is not None and got != want:
                    missing = sorted(set(want[0]) - set(got[0]))
                    bad.append('%s: %s is lit by other lamps than %s, the ground it stands on%s: call figures.link_lights'
                               % (arm.name, o.name, ground.name, ' (not a receiver of %s: it would get bounced light only and render far too dark)' % ', '.join(missing) if missing else ''))
        for o in meshes:
            if o.parent is not None and o.parent_type == 'BONE' and figures.emissive(o) and not figures.is_camera_only(o):
                bad.append('%s: the glowing prop %s lights the set: figures.camera_only(prop), and a small lamp for its light' % (arm.name, o.name))
        limit = SLIDE_MM
        ceiling = top
        if arm.name in pixels:
            stack = 'dressed' if arm.get('people_body') == 'hm08' else 'crowd'
            if stack == 'dressed':
                ceiling = routing.DRESSED_PX * H / 2160.
            row.update(stack=stack, figure=json.loads(arm['figure_request']), motion=motion[arm.name], max_px=round(ceiling, 1))
            if row['action'] != row['figure']['action']:
                bad.append('%s changed its planned action' % arm.name)
            act = arm.animation_data and arm.animation_data.action
            if not act or not any(fc.data_path.startswith('pose.bones[') and not fc.mute and len(fc.keyframe_points) > 1
                                  for fc in act.fcurves):
                bad.append('%s has no keyed performance' % arm.name)
        if sc.camera is not None:
            px = pixels[arm.name] if arm.name in pixels else figures.pixel_height(arm, sc, [f0, (f0 + f1) // 2, f1])
            seen = [v[0] for v in px.values() if v[1]]
            if seen and max(seen) > 0:                     # a slide is seen in pixels: a small figure may slide more millimetres
                limit = max(SLIDE_MM, 1000.0 * SLIDE_PX_2160 * (H / 2160.0) * float(arm.get('people_height', 1.76)) / max(seen))
            row['pixels'] = {str(f): v[0] for f, v in px.items()}
            row['in_frame'] = bool(seen)
            if arm.name in pixels and not seen:
                bad.append('%s has no visible body bounds in frame' % arm.name)
            if arm.name in pixels and seen and max(seen) > ceiling + 0.5:
                bad.append('%s reaches %.1f px of full stature, above %.1f for %s at this frame size'
                           % (arm.name, max(seen), ceiling, row['stack']))
            elif arm.name not in pixels and seen and max(seen) > top + 0.5:
                bad.append('%s is %.0f px tall in the picture; this kit is for figures up to %.0f px at this frame size (distant and '
                           'middle-distance only)' % (arm.name, max(seen), top))
            if seen and max(seen) < low:
                row['note'] = 'under %.0f px: a few pixels of colour, hardly worth a figure' % low
        s = slide[arm.name]
        row['slide'] = s
        row['slide_limit_mm'] = round(limit, 1)
        if arm.get('people_cyclic') and s['max_mm'] > limit:
            turn = float(arm.get('people_turn_radius', 0.0))
            why = ('his path turns on a radius of %.1f m, and a planted foot is dragged in a bend: give the corner more room, or keep him '
                   'smaller in the picture' % turn) if 0 < turn < 12 else 'the path speed does not match the clip'
            bad.append('%s: planted feet slide %.0f mm (limit %.0f mm at his size in the picture): %s' % (arm.name, s['max_mm'], limit, why))
        if s['lowest_sole_mm'] < -SINK_MM:
            bad.append('%s: a sole goes %.0f mm under his own ground level: the feet of the action %s are not level (bake it again, or take another clip)'
                       % (arm.name, -s['lowest_sole_mm'], arm.get('people_action')))
        rows.append(row)
    for i, a in enumerate(arms):
        for b in arms[i + 1:]:
            if figures.alike(a, b):
                bad.append('%s and %s would read as copies of one person (same clip in step, or same outline and clothes)' % (a.name, b.name))
    if planned:
        top = max(r.get('max_px', top) for r in rows)
    return dict(figures=rows, camera=sc.camera.name if sc.camera else None, frames=[f0, f1], shot=shot, limit_px=[round(low, 1), round(top, 1)],
                linked_lamps=[o.name for o in linked], problems=bad), bad


def main(argv):
    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    cmd = argv[0] if argv else ''
    block = {}
    if len(argv) > 1 and not argv[1].startswith('--'):
        con = json.load(open(argv[1]))
        block = con.get('people') or {}
    shot = opt('--shot')
    if cmd == 'add':
        rep = add(block, shot)
        print('PEOPLE ADD OK: %d figures' % len(rep['figures']))
        if opt('--save'):
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opt('--save')))
    elif cmd == 'check':
        if block.get('library') and any('figure' in r for r in block.get('roles', [])):
            figures.use_library(block['library'])
        rep, bad = check(shot)
        for b in bad:
            print('PROBLEM', b)
        print('PEOPLE CHECK %s: %d figures, camera %s, frames %s, %d problems' % ('FAIL' if bad else 'OK', len(rep['figures']), rep['camera'], rep['frames'], len(bad)))
        if opt('--out'):
            with open(opt('--out'), 'w') as f:
                json.dump(rep, f, indent=1)
        if bad:
            sys.exit(1)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
