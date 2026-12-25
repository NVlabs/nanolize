# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where the data puts the picture: the screen path of regions of a saved shot, once as the file moves them and once
as the data alone moves them. No render is needed for the paths.

  blender -b --disable-autoexec out/scene_s1.blend -P ~/kit/prooftrack.py -- --data out/data --contract out/contracts.json
          --shot S1 --out track.json [--frames 1:240 | 1,2,3] [--frames-before N] [--boxes '[[x0,y0,x1,y1], ...]']
          [--channels cam,arm] [--seconds 600]
          [--burst DIR --burst-frames A:B --burst-width 640 --burst-samples 16 --burst-seconds 600]

kit/proofs.py compares what this writes with the shifts it measures in rendered frames (`proofs.py frames`). A
picture can move for two reasons: the channels of the data, bound to things by the contract (block `data`), or
anything else in the file (a shake keyed afterwards, a curve with a noise modifier, an animation made by hand). So
two paths are written for every region of the frame:

  file   the saved file as it is: every frame is set and the region's points are brought to the screen
  data   every action and every NLA track in the file is taken off (things stay where the middle frame has them;
         parents, constraints and drivers stay), and at each frame only the bound channels are set, with the numbers
         read from the data folder at that frame's moment. Nothing of the file's own curves is in this path.

A region is a box of the frame: the ones given, else the shot's `targets` of the contract (a `box`, or the screen
box of the things a `part` names) and a 4 x 3 grid of the whole frame. In each box 25 rays leave the camera at the
middle frame; what a ray meets is followed on its thing (where it meets nothing: a point far away in the world).
The region's move from frame to frame is the median move of its points. A point follows its thing's placement,
not a deformation (a mesh bent by bones or by a modifier is followed as if it were rigid).

The clock is the scene's: frame f of a shot with N frames of earlier shots before it is the moment (N + f - 1) /
fps (--frames-before; default: counted from the contract). Where the shutter is open after the frame's moment
(motion blur that starts on the frame), the middle of the exposure is used, since that is where a blurred picture
sits. A frame the data does not cover gets no `data` place: nothing is guessed beyond the data's ends.

The camera is followed by itself as well (`camera` in what is written): 25 points that stand still in the world, far
away, and the camera's place, once as the file has them and once as the data alone has them. Where the two differ
from frame to frame, something that is not a bound channel turns or carries the camera. This needs no picture and
no region: it is exact, and a pane in front of the lens does not hide it.

--burst renders consecutive frames of the file as it is (before anything is taken off), small and with few samples
on the CPU, for a shot of which no consecutive rendered frames exist: a sampled reel cannot show a fast movement.
Nothing is saved to the scene file. Prints lines that begin with PROOFTRACK."""
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import telemetry  # noqa: E402  (the reader of the data folder; numpy only)
import idpass  # noqa: E402  (its `clear`: the marks of a thing the count of what a camera sees looks through)

SUB = 5                    # rays a side in each region
FAR = 1.0e5                # metres along a ray that meets nothing
ROWS, COLS = 3, 4          # the grid of the whole frame, as kit/motionview.py has it
SMALL = 0.06               # a region is at least this share of the frame on each side: less cannot be measured in a picture


def to_view(sc, cam, point):
    """Where a world point lands in the picture. The bent lens of a small camera (kit/camlike.py, a shot with
    `camera_kind`) has a projection of its own, which world_to_camera_view does not know."""
    if cam.data.type == 'PANO' and cam.data.get('camlike_lens'):
        import camlike
        return camlike.to_view(sc, cam, point)
    return world_to_camera_view(sc, cam, point)


def options(argv):
    import argparse
    ap = argparse.ArgumentParser(prog='prooftrack.py')
    ap.add_argument('--data', required=True)
    ap.add_argument('--contract', required=True)
    ap.add_argument('--shot', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--frames')
    ap.add_argument('--frames-before', type=int)
    ap.add_argument('--boxes')
    ap.add_argument('--channels')
    ap.add_argument('--seconds', type=float, default=600.0)
    ap.add_argument('--burst')
    ap.add_argument('--burst-frames')
    ap.add_argument('--burst-width', type=int, default=640)
    ap.add_argument('--burst-samples', type=int, default=16)
    ap.add_argument('--burst-seconds', type=float, default=600.0)
    return ap.parse_args(argv)


def frame_list(text, n):
    """'3:40' or '1,2,3' as a list of frames inside the shot; nothing: every frame."""
    if not text:
        return list(range(1, n + 1))
    if ':' in text:
        a, b = (int(x) for x in text.split(':'))
        return list(range(max(1, a), min(n, b) + 1))
    return sorted({int(x) for x in text.split(',') if x.strip() and 1 <= int(x) <= n})


def shot_of(con, sid):
    """(the shot of the contract, the frames of the shots before it)."""
    before = 0
    for s in con.get('shots') or []:
        if str(s.get('id')).upper() == str(sid).upper():
            return s, before
        before += int(s.get('frames') or 0)
    return None, 0


def exposure_middle(sc):
    """How many frames after a frame's own moment the middle of its exposure lies (0 without motion blur)."""
    r = sc.render
    if not getattr(r, 'use_motion_blur', False):
        return 0.0
    pos = getattr(r, 'motion_blur_position', None) or getattr(getattr(sc, 'cycles', None), 'motion_blur_position', 'CENTER')
    return {'START': 0.5, 'END': -0.5}.get(pos, 0.0) * float(r.motion_blur_shutter)


def set_frame(sc, x):
    f = int(np.floor(x))
    sc.frame_set(f, subframe=float(x - f))


# ---------------------------------------------------------------- what a channel drives (the contract's words)
def _split(path):
    """A path from an object as (path of the thing that owns the property, the property, a component or None)."""
    m = re.fullmatch(r'(.*[^\]"\'])\[(\d+)\]', path)
    index = None
    if m:                                            # "location[2]": a component written into the path
        path, index = m.group(1), int(m.group(2))
    if path.endswith(('"]', "']")):                  # a custom property: modifiers["Nodes"]["Socket_2"]
        i = path.rfind('[')
        return path[:i].rstrip('.'), path[i:], index
    i = path.rfind('.')
    if i > path.rfind(']'):
        return path[:i], path[i + 1:], index
    return '', path, index


def resolve(ch):
    """The thing in the open file that a channel of the contract drives: (owner, property or None for a pose,
    components or None). `to` names an object, or "materials:Glass" another datablock; `bone` a pose bone of it.
    A LookupError says what is not there. Where the kit has its module for data (kit/channels.py), that module's
    own answer is taken, so that the check sets what a build keys."""
    mod = telemetry.reader()
    if mod is not None and hasattr(mod, 'target') and ch.get('to') and ch.get('kind'):
        return mod.target(ch)
    to = str(ch.get('to') or '')
    if ':' in to:
        kind, name = to.split(':', 1)
        coll = getattr(bpy.data, kind, None)
        idb = coll.get(name) if hasattr(coll, 'get') else None
    else:
        idb = bpy.data.objects.get(to)
    if idb is None:
        raise LookupError('%s: nothing of that name in the file' % (to or '(no `to`)'))
    owner = idb
    if ch.get('bone'):
        owner = idb.pose.bones.get(ch['bone']) if getattr(idb, 'pose', None) else None
        if owner is None:
            raise LookupError('%s has no pose bone %s' % (to, ch['bone']))
    if ch.get('kind') == 'pose':
        return owner, None, None
    head, prop, index = _split(str(ch.get('path') or ''))
    try:
        owner = owner.path_resolve(head) if head else owner
        owner.path_resolve(prop)
    except (ValueError, AttributeError, TypeError) as e:
        raise LookupError('%s has no %s (%s)' % (to, ch.get('path'), str(e)[:80]))
    return owner, prop, ch.get('index', index)


def _continuous(q):
    """Quaternions w x y z of length one, each on the side of the one before it (q and -q are the same turn)."""
    q = np.array(q, np.float64)
    q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-300)
    q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(axis=1) < 0, -1.0, 1.0))[:, None]
    return q


def bound(con, D, only=None):
    """The channels the contract binds, each ready to be set: [{name, owner, parts: [(property, components, values)]}],
    and what was left out, with the reason."""
    use, out = [], dict(applied=[], held=[], free=[], not_found={})
    for ch in (con.get('data') or {}).get('channels') or []:
        name = ch.get('name')
        if ch.get('kind') == 'free' or not ch.get('to'):
            out['free'].append(name)
            continue
        if only and name not in only:
            out['held'].append(name)
            continue
        try:
            if name not in D:
                raise LookupError('the data has no channel of that name')
            owner, prop, index = resolve(ch)
            v = np.asarray(D[name], np.float64)
            if ch.get('kind') == 'pose':
                if v.ndim != 2 or v.shape[1] not in (6, 7):
                    raise LookupError('a pose channel is (N, 6) or (N, 7); this one is %s' % (v.shape,))
                if v.shape[1] == 7:
                    owner.rotation_mode = 'QUATERNION'
                    parts = [('location', None, v[:, :3]), ('rotation_quaternion', None, _continuous(v[:, 3:]))]
                else:
                    if owner.rotation_mode in ('QUATERNION', 'AXIS_ANGLE'):
                        owner.rotation_mode = 'XYZ'
                    parts = [('location', None, v[:, :3]), ('rotation_euler', None, np.unwrap(v[:, 3:], axis=0))]
            else:
                parts = [(prop, index, v)]
            use.append(dict(name=name, owner=owner, parts=parts))
            out['applied'].append(name)
        except LookupError as e:
            out['not_found'][str(name)] = str(e)
    return use, out


def put(owner, prop, index, v):
    """Write one sampled value into a property: a number, the first components, or the components `index` names."""
    v = np.atleast_1d(np.asarray(v, np.float64))
    if prop.startswith('['):                         # a custom property
        key = prop[1:-1].strip('"\'')
        cur = owner[key]
        if hasattr(cur, '__len__') and not isinstance(cur, str):
            for k, x in zip(index if isinstance(index, (list, tuple)) else range(len(v)) if index is None else [int(index)], v):
                cur[k] = float(x)
            owner[key] = cur
        else:
            owner[key] = float(v[0])
        return
    cur = getattr(owner, prop)
    if hasattr(cur, '__len__') and not isinstance(cur, str):
        for k, x in zip(index if isinstance(index, (list, tuple)) else range(len(v)) if index is None else [int(index)], v):
            cur[k] = float(x)
    else:
        setattr(owner, prop, float(v[0]))


def hold(sc):
    """Take every action and every NLA track off every datablock of the file: things stay where the frame that is
    set has them. Returns how many datablocks had some."""
    n = 0
    seen = set()

    def off(idb):
        nonlocal n
        if idb is None or idb.as_pointer() in seen:
            return
        seen.add(idb.as_pointer())
        ad = getattr(idb, 'animation_data', None)
        if ad is not None and (ad.action is not None or len(ad.nla_tracks)):
            n += 1
            ad.action = None
            for tr in list(ad.nla_tracks):
                ad.nla_tracks.remove(tr)
        off(getattr(idb, 'node_tree', None))         # the nodes inside a material, a world, a light, a scene
        off(getattr(idb, 'shape_keys', None))
    for attr in dir(bpy.data):
        coll = getattr(bpy.data, attr, None)
        if isinstance(coll, bpy.types.bpy_prop_collection):
            for idb in coll:
                if isinstance(idb, bpy.types.ID):
                    off(idb)
    return n


# ---------------------------------------------------------------- regions and their points
def regions_of(sc, dg, shot, given):
    """The boxes to follow: [{box, what, part}]."""
    out = []
    if given:
        return [dict(box=[float(v) for v in b], what='given', part=None) for b in given]
    cam = sc.camera.evaluated_get(dg)
    for t in (shot or {}).get('targets') or []:
        if not isinstance(t, dict):
            continue
        if isinstance(t.get('box'), (list, tuple)) and len(t['box']) == 4:
            out.append(dict(box=[float(v) for v in t['box']], what='target box', part=None))
        elif t.get('part'):
            xs, ys = [], []
            for ob in sc.objects:
                if ob.name.startswith(str(t['part'])) and not ob.hide_render:
                    mw = ob.evaluated_get(dg).matrix_world
                    for c in ob.bound_box:
                        q = to_view(sc, cam, mw @ Vector(c))
                        if q.z > 0:
                            xs.append(q.x)
                            ys.append(1.0 - q.y)
            if xs:
                x0, x1, y0, y1 = max(0.0, min(xs)), min(1.0, max(xs)), max(0.0, min(ys)), min(1.0, max(ys))
                if x1 - x0 < SMALL:
                    x0, x1 = max(0.0, (x0 + x1 - SMALL) / 2), min(1.0, (x0 + x1 + SMALL) / 2)
                if y1 - y0 < SMALL:
                    y0, y1 = max(0.0, (y0 + y1 - SMALL) / 2), min(1.0, (y0 + y1 + SMALL) / 2)
                if x1 > x0 and y1 > y0:
                    out.append(dict(box=[x0, y0, x1, y1], what='target %s' % t['part'], part=str(t['part'])))
    for i in range(ROWS):
        for j in range(COLS):
            out.append(dict(box=[j / COLS, i / ROWS, (j + 1) / COLS, (i + 1) / ROWS], what='grid %s%d' % ('abc'[i], j + 1), part=None))
    return out


def _clear(mat):
    """Does this material let the picture behind it through? The shader at its output is a Glass, Refraction or
    Transparent one, or a Principled one whose transmission is set over a half or whose alpha under a half."""
    nt = mat.node_tree if mat is not None and mat.use_nodes else None
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) if nt is not None else None
    if out is None or not out.inputs['Surface'].is_linked:
        return False
    n = out.inputs['Surface'].links[0].from_node
    if n.type in ('BSDF_GLASS', 'BSDF_TRANSPARENT', 'BSDF_REFRACTION'):
        return True
    if n.type == 'BSDF_PRINCIPLED':
        t, a = n.inputs.get('Transmission Weight') or n.inputs.get('Transmission'), n.inputs.get('Alpha')
        return bool((t is not None and not t.is_linked and t.default_value >= 0.5) or (a is not None and not a.is_linked and a.default_value < 0.5))
    return False


def through(ob):
    """Is this thing looked through and not at? A thing that belongs to the camera (a pane or a filter before the
    lens: the camera's kit marks it `c2v_before_lens`; it stands still in the frame whatever the camera does), and a
    thing of clear glass (a window: the picture shows what is behind it, and that moves otherwise than the glass):
    one its maker marked `c2v_clear`, water on or before a pane (`wet_layer` of kit/wet.py), as the count of what
    a camera sees looks through them (kit/idpass.py, CLEAR and WET), or one whose materials are clear."""
    if ob.get('c2v_before_lens') or idpass.clear(ob):
        return True
    mats = [m.material for m in ob.material_slots]
    return bool(mats) and all(_clear(m) for m in mats)


def points_of(sc, dg, reg, looked=None):
    """What 25 rays through a box meet at the frame that is set: points that ride on their things. A ray goes on
    through what is looked through (through(); their names are added to the set `looked`)."""
    ce = sc.camera.evaluated_get(dg)
    mw = ce.matrix_world.copy()
    tr, br, bl, tl = [Vector(v) for v in ce.data.view_frame(scene=sc)]
    origin, ortho = mw.translation.copy(), ce.data.type == 'ORTHO'
    x0, y0, x1, y1 = reg['box']
    pts = []
    for a in range(SUB):
        for b in range(SUB):
            u, v = x0 + (x1 - x0) * (a + 0.5) / SUB, y0 + (y1 - y0) * (b + 0.5) / SUB
            pc = tl + (tr - tl) * u + (bl - tl) * v
            if ortho:
                start = mw @ Vector((pc.x, pc.y, 0.0))
                d = (mw.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
            else:
                start, d = origin, ((mw @ pc) - origin).normalized()
            hit, loc, _n, _i, ob, mat = sc.ray_cast(dg, start, d)
            for _ in range(8):                       # a pane before the lens, a window: on to what the picture shows
                if not hit or ob is None or not through(ob):
                    break
                if looked is not None:
                    looked.add(ob.name)
                hit, loc, _n, _i, ob, mat = sc.ray_cast(dg, loc + d * 1e-4, d)
            if not hit or ob is None:
                pts.append(dict(thing='(nothing: far away)', ob=None, world=start + d * FAR))
                continue
            own = ob.evaluated_get(dg).matrix_world
            if all(abs(own[i][j] - mat[i][j]) < 1e-4 * max(1.0, abs(own[i][j])) for i in range(4) for j in range(4)):
                pts.append(dict(thing=ob.name, ob=ob, local=own.inverted() @ loc))
            else:                                    # an instance: the point stays where it is in the world
                pts.append(dict(thing=ob.name + ' (instance)', ob=None, world=loc.copy()))
    if reg.get('part'):                              # a named thing: follow it, not what stands behind it
        mine = [p for p in pts if p['thing'].startswith(reg['part'])]
        pts = mine or pts
    return pts


def far_points(sc, dg, box=(0.3, 0.3, 0.7, 0.7)):
    """Points that stand still in the world, far away, along 25 rays through the middle of the frame as the frame
    that is set has it. Nothing is looked for along the rays: a pane in front of the lens, a window or a wall
    is passed through. On the screen such a point moves only when the camera turns or its lens changes."""
    ce = sc.camera.evaluated_get(dg)
    mw = ce.matrix_world.copy()
    tr, br, bl, tl = [Vector(v) for v in ce.data.view_frame(scene=sc)]
    origin, ortho = mw.translation.copy(), ce.data.type == 'ORTHO'
    x0, y0, x1, y1 = box
    pts = []
    for a in range(SUB):
        for b in range(SUB):
            u, v = x0 + (x1 - x0) * (a + 0.5) / SUB, y0 + (y1 - y0) * (b + 0.5) / SUB
            pc = tl + (tr - tl) * u + (bl - tl) * v
            if ortho:
                start, d = mw @ Vector((pc.x, pc.y, 0.0)), (mw.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
            else:
                start, d = origin, ((mw @ pc) - origin).normalized()
            pts.append(dict(thing='(a point far away)', ob=None, world=start + d * FAR))
    return pts


def places(sc, dg, pts, rx, ry):
    """Where the points are on the screen now: (P, 2) in pixels of the frame from the top left, nan behind the camera."""
    cam = sc.camera.evaluated_get(dg)
    out = np.full((len(pts), 2), np.nan)
    for k, p in enumerate(pts):
        w = p['ob'].evaluated_get(dg).matrix_world @ p['local'] if p['ob'] is not None else p['world']
        q = to_view(sc, cam, w)
        if q.z > 0:
            out[k] = (q.x * rx, (1.0 - q.y) * ry)
    return out


def path_of(pos):
    """The path of a region from the places of its points over the frames, (F, P, 2): it starts at the median place
    and moves by the median move of the points that are seen at both frames. None where no point is seen."""
    out, cur = [], None
    for i in range(len(pos)):
        ok = np.isfinite(pos[i]).all(axis=1)
        if not ok.any():
            out.append(None)
            cur = None
            continue
        if cur is None or i == 0:
            cur = np.median(pos[i][ok], axis=0)
        else:
            both = ok & np.isfinite(pos[i - 1]).all(axis=1)
            cur = cur + np.median(pos[i][both] - pos[i - 1][both], axis=0) if both.any() else np.median(pos[i][ok], axis=0)
        out.append([round(float(cur[0]), 4), round(float(cur[1]), 4)])
    return out


# ---------------------------------------------------------------- a burst of consecutive frames
def burst(sc, folder, a, b, width, samples, seconds, log=print):
    """Render the frames a..b of the file as it is: small, few samples, on the CPU, the file's own motion blur. The
    noise of every frame is drawn anew (a pattern that stood still would read as a picture that does not move)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    r = sc.render
    r.resolution_percentage = max(1, min(100, int(round(100.0 * width / max(r.resolution_x, 1)))))
    r.use_border = False
    r.use_persistent_data = True
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 15
    if hasattr(r, 'compositor_device'):
        r.compositor_device = 'CPU'
    if r.engine == 'CYCLES':
        c = sc.cycles
        c.device = 'CPU'
        c.samples = int(samples)
        c.use_adaptive_sampling = False
        c.time_limit = 0
        c.use_denoising = False
        c.use_animated_seed = True
    t0, made = time.time(), {}
    for f in range(int(a), int(b) + 1):
        sc.frame_set(f)
        r.filepath = str(folder / ('%04d.png' % f))
        bpy.ops.render.render(write_still=True)
        if os.path.isfile(r.filepath):
            made[f] = r.filepath
        if time.time() - t0 > seconds:
            log('PROOFTRACK burst stopped at frame %d of %d..%d after %.0f s' % (f, a, b, time.time() - t0))
            break
    return dict(dir=str(folder), frames=sorted(made), engine=r.engine, samples=int(samples), percent=int(r.resolution_percentage),
                size=[int(r.resolution_x * r.resolution_percentage / 100), int(r.resolution_y * r.resolution_percentage / 100)],
                seconds=round(time.time() - t0, 1))


# ---------------------------------------------------------------- the two passes
def main(argv, log=print):
    o = options(argv)
    t0 = time.time()
    sc = bpy.context.scene
    r = sc.render
    rx, ry = r.resolution_x, r.resolution_y
    fps = r.fps / r.fps_base
    con = json.loads(Path(o.contract).read_text())
    shot, before = shot_of(con, o.shot)
    if o.frames_before is not None:
        before = int(o.frames_before)
    n = int((shot or {}).get('frames') or sc.frame_end)
    frames = frame_list(o.frames, n)
    notes = []
    if sc.camera is None:
        raise RuntimeError('the scene has no camera')
    if sc.camera.data.type == 'PANO':
        notes.append('the lens of this camera bends lines (a panoramic camera): the regions are predicted through a plain lens, so the picture part is '
                     'not checked; the camera is compared by itself')
    D = telemetry.load(o.data)
    off = exposure_middle(sc)
    mid = frames[len(frames) // 2] if frames else (1 + n) // 2
    set_frame(sc, mid + off)
    dg = bpy.context.evaluated_depsgraph_get()
    regs = regions_of(sc, dg, shot, json.loads(o.boxes) if o.boxes else None)
    looked = set()
    for reg in regs:
        reg['pts'] = points_of(sc, dg, reg, looked)
        things = {}
        for p in reg['pts']:
            things[p['thing']] = things.get(p['thing'], 0) + 1
        reg['things'] = things
    if looked:
        notes.append('looked through and not at: %s' % ', '.join(sorted(looked)))
    # the camera by itself: what something that is not a bound channel does to it shows on these points and in its place
    cam = {key: dict(far=np.full((len(frames), 2), np.nan), place=np.full((len(frames), 3), np.nan), turn=np.full((len(frames), 9), np.nan),
                     pts=None, home=None) for key in ('file', 'data')}

    def camera_now(key, i, dg):
        """The far points are picked anew at every frame, along the rays of the camera as it stands then; where the
        points of the frame before are now is how the camera has turned since, whichever way it looks by now (points
        picked once would be behind a camera that has turned a quarter). `far` adds those steps up from the middle."""
        c = cam[key]
        if c['pts'] is not None and i > 0 and np.isfinite(c['far'][i - 1]).all():
            now = places(sc, dg, c['pts'], rx, ry)
            ok = np.isfinite(now).all(axis=1)
            if ok.any():
                c['far'][i] = c['far'][i - 1] + np.median(now[ok] - c['home'][ok], axis=0)
        if not np.isfinite(c['far'][i]).all():       # the first frame, a frame after one the data does not cover, a turn of more than a quarter
            c['far'][i] = (rx / 2.0, ry / 2.0)
        c['pts'] = far_points(sc, dg)
        c['home'] = places(sc, dg, c['pts'], rx, ry)
        world = sc.camera.evaluated_get(dg).matrix_world
        c['place'][i] = world.translation
        # how it is turned, as the nine numbers of a rotation: a roll about the line of sight moves the far points to
        # opposite sides by the same amount, so their middle stays where it is and `far` does not see it
        c['turn'][i] = [v for row in world.to_quaternion().to_matrix() for v in row]
    # the file as it is
    pos = {key: [np.full((len(frames), len(reg['pts']), 2), np.nan) for reg in regs] for key in ('file', 'data')}
    done = 0
    for i, f in enumerate(frames):
        set_frame(sc, f + off)
        dg = bpy.context.evaluated_depsgraph_get()
        for k, reg in enumerate(regs):
            pos['file'][k][i] = places(sc, dg, reg['pts'], rx, ry)
        camera_now('file', i, dg)
        done = i + 1
        if time.time() - t0 > 0.45 * o.seconds:
            notes.append('the file was followed for %d of %d frames: the time ran out' % (done, len(frames)))
            break
    log('PROOFTRACK file: %d frames, %d regions, %.1f s' % (done, len(regs), time.time() - t0))
    made = None
    if o.burst:
        try:
            a, b = (int(x) for x in (o.burst_frames or '%d:%d' % (max(1, mid - 24), min(n, mid + 23))).split(':'))
            made = burst(sc, o.burst, a, b, o.burst_width, o.burst_samples, o.burst_seconds, log)
            log('PROOFTRACK burst: %d frames %s in %.0f s' % (len(made['frames']), 'x'.join(str(v) for v in made['size']), made['seconds']))
        except Exception as e:
            traceback.print_exc()
            made = dict(dir=str(o.burst), frames=[], error=repr(e)[:300])
    # the data alone
    set_frame(sc, mid + off)
    held = hold(sc)
    only = [x.strip() for x in o.channels.split(',') if x.strip()] if o.channels else None
    use, chans = bound(con, D, only)
    outside, t1 = 0, time.time()
    for i, f in enumerate(frames[:done]):
        t = float(telemetry.moment(f + off, fps, before))
        if not telemetry.holds(D, t):
            outside += 1
            continue
        x = (t - D.t0) * D.rate
        for ch in use:
            for prop, index, values in ch['parts']:
                put(ch['owner'], prop, index, telemetry.sample(values, x))
            ch['owner'].id_data.update_tag()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for k, reg in enumerate(regs):
            pos['data'][k][i] = places(sc, dg, reg['pts'], rx, ry)
        camera_now('data', i, dg)
        if time.time() - t1 > 0.45 * o.seconds:
            notes.append('the data was followed for %d of %d frames: the time ran out' % (i + 1, done))
            break
    if outside:
        notes.append('the data (%.3f s to %.3f s) does not cover %d of the %d frames asked for: those have no place from the data' % (
            D.t0, D.end, outside, done))
    if not use:
        notes.append('no channel of the contract is bound to a thing in this file: the data moves nothing here')
    for name, why in sorted(chans['not_found'].items()):
        notes.append('channel %s is not bound here: %s' % (name, why))
    res = dict(shot=str(o.shot), frames=frames[:done], size=[rx, ry], fps=fps, frames_before=before, exposure_middle=off, middle=mid,
               data=dict(rate=D.rate, t0=D.t0, end=D.end), channels=chans, held=held, notes=notes, burst=made, seconds=round(time.time() - t0, 1),
               no_noise=(con.get('data') or {}).get('no_noise', True),
               lens='bent' if sc.camera.data.type == 'PANO' else 'plain',      # a lens that bends lines: the regions below are those of a plain lens
               camera={key: dict(far=[None if not np.isfinite(p).all() else [round(float(v), 4) for v in p] for p in cam[key]['far'][:done]],
                                 place=[None if not np.isfinite(p).all() else [round(float(v), 6) for v in p] for p in cam[key]['place'][:done]],
                                 turn=[None if not np.isfinite(p).all() else [round(float(v), 7) for v in p] for p in cam[key]['turn'][:done]])
                       for key in ('file', 'data')},
               regions=[dict(box=[round(float(v), 4) for v in reg['box']], what=reg['what'], things=reg['things'],
                             file=path_of(pos['file'][k][:done]), data=path_of(pos['data'][k][:done])) for k, reg in enumerate(regs)])
    tmp = '%s.tmp%d' % (o.out, os.getpid())
    Path(tmp).write_text(json.dumps(res))
    os.replace(tmp, o.out)
    log('PROOFTRACK data: %d channel(s) set (%s), %d datablock(s) had their curves taken off, %.1f s in all' % (
        len(use), ', '.join(chans['applied']) or 'none', held, time.time() - t0))
    for line in notes:
        log('PROOFTRACK note: ' + line)
    return 0


if __name__ == '__main__':
    rc = 1
    try:
        rc = main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    except Exception:
        traceback.print_exc()
    sys.stdout.flush()
    os._exit(rc)
