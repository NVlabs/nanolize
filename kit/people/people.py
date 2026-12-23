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
            names = figures.action_names(role.get('tags'), 'walk' if walking else 'clip')
            if not names:
                raise KeyError('role %s: the library has no %s action with the tags %s' % (role.get('id'), 'walking' if walking else 'one-shot', role.get('tags')))
            lo_h, hi_h = role.get('height') or [1.62, 1.86]
            lo_s, hi_s = role.get('speed') or ([0.9, 1.12] if walking else [0.85, 1.0])
            for i in range(int(role.get('count', 1))):
                name = 'PEOPLE_%s_%02d' % (role['id'], i)
                for attempt in range(12):                 # draw again while he would read as a copy of someone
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
                    start = float(rnd.uniform(0, 0.5)) * length
                    figures.walk(arm, pts, f0, f1, _floor(block, pts[0][0], pts[0][1]), start=start,
                                 corner_radius=float(role.get('corner_radius', 6.0)))
                else:
                    sp = role['spots'][i % len(role['spots'])]
                    figures.place(arm, sp[:2], ground=_floor(block, sp[0], sp[1]), face=sp[2:4] if len(sp) >= 4 else None,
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
        if sc.camera is not None:
            px = figures.pixel_height(arm, sc, [f0, (f0 + f1) // 2, f1])
            seen = [v[0] for v in px.values() if v[1]]
            if seen and max(seen) > 0:                     # a slide is seen in pixels: a small figure may slide more millimetres
                limit = max(SLIDE_MM, 1000.0 * SLIDE_PX_2160 * (H / 2160.0) * float(arm.get('people_height', 1.76)) / max(seen))
            row['pixels'] = {str(f): v[0] for f, v in px.items()}
            row['in_frame'] = bool(seen)
            if seen and max(seen) > top + 0.5:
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
