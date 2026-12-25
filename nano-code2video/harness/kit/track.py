# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The screen path of points of the scene over every frame of a shot, without a render.

  blender -b --disable-autoexec out/scene_s2.blend -P ~/kit/track.py -- S2 [OUT.json]

A burst (kit/burst.py) shows a few frames; what a movement is over the whole shot (a tremble of air, or a vibration
of one fixed frequency) is only seen over all of them. At the middle frame nine rays are sent from the camera through each region of the 4 x 3 grid of kit/motionview.py.
Of what they meet, the nearest point is kept on its thing (in the thing's own coordinates), and the farthest too
where the region has depth; a ray that meets nothing gives a point far away along it, kept in the world (the sky,
the horizon). Then every frame of the shot is set and each point is brought to the screen through the camera of that
frame. Nothing is rendered and no GPU is used: it costs what stepping through the frames costs.
Writes OUT.json (default out/check/track.json): frames, first, size, fps and per point its region, the thing, its
distance at the middle frame and the path [[x, y], ...] in pixels of the frame (null where the point is behind the camera).
Called alone it also prints the whole-shot numbers and the sentence of kit/motionview.py (whole(), say()): how large
the fast part of the movement is, and whether it is irregular or a regular vibration. kit/burst.py calls track()
for the view the judges of a movement get. A point on a thing that is an instance of another, or that is deformed
(a bending wing), follows the thing's own placement only."""
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

def bent(camera):
    """kit/camlike.py where the camera has one of its bent lenses, else None: view_frame and world_to_camera_view are
    the straight lens's, and near the frame's edge a bent lens has the thing elsewhere."""
    if camera.data.type != 'PANO' or not camera.data.get('camlike_lens'):
        return None
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import camlike
    return camlike


ROWS, COLS = 3, 4          # the regions of kit/motionview.py
SUB = 3                    # rays a side in each region: the nearest thing they meet is followed, and the farthest where the region has depth
FAR = 1.0e5                # metres along the ray for a region in which the ray meets nothing
MAX_S = 240.0              # stepping through the frames stops after this many seconds; the path is then that much of the shot


def track(sc, max_s=MAX_S, log=print):
    """The paths of the grid's points over the frames of the scene as it is loaded. Returns the dict that is written."""
    r = sc.render
    rx, ry = r.resolution_x, r.resolution_y           # pixels of the full frame, whatever percentage is set
    f0, f1 = int(sc.frame_start), int(sc.frame_end)
    mid = (f0 + f1) // 2
    was = sc.frame_current
    sc.frame_set(mid)
    dg = bpy.context.evaluated_depsgraph_get()
    cam = sc.camera
    if cam is None:
        raise RuntimeError('the scene has no camera')
    ce = cam.evaluated_get(dg)
    mw = ce.matrix_world.copy()
    tr, br, bl, tl = [Vector(v) for v in ce.data.view_frame(scene=sc)]
    origin = mw.translation.copy()
    ortho = ce.data.type == 'ORTHO'
    lens = bent(ce)
    def meet(u, v):
        """What the ray through the place (u, v) of the frame meets: (distance, a point as it is followed)."""
        pc = tl + (tr - tl) * u + (bl - tl) * v
        if lens:
            start, d = lens.ray(sc, ce, u, 1.0 - v)
        elif ortho:
            start = mw @ Vector((pc.x, pc.y, 0.0))
            d = (mw.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        else:
            start, d = origin, ((mw @ pc) - origin).normalized()
        hit, loc, _n, _i, ob, mat = sc.ray_cast(dg, start, d)
        if not hit or ob is None:
            return FAR, dict(thing=None, ob=None, world=start + d * FAR)
        own = ob.evaluated_get(dg).matrix_world
        if all(abs(own[a][b] - mat[a][b]) < 1e-4 * max(1.0, abs(own[a][b])) for a in range(4) for b in range(4)):
            return (loc - start).length, dict(thing=ob.name, ob=ob, local=own.inverted() @ loc)      # the thing itself: the point rides on it
        return (loc - start).length, dict(thing=ob.name + ' (instance)', ob=None, world=loc.copy())  # an instance: the point stays where it is in the world

    cells = []
    for i in range(ROWS):
        for j in range(COLS):
            got = sorted((meet((j + (a + 0.5) / SUB) / COLS, (i + (b + 0.5) / SUB) / ROWS) for a in range(SUB) for b in range(SUB)), key=lambda x: x[0])
            name = '%s%d' % ('abcdefgh'[i], j + 1)
            picks = [('near', got[0])] + ([('far', got[-1])] if got[-1][0] > 1.5 * got[0][0] else [])      # two points where the region has depth
            for which, (dist, pt) in picks:
                cells.append(dict(pt, cell=name, pick=which, distance=dist, path=[]))
    t0, last = time.time(), f0 - 1
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        c = sc.camera.evaluated_get(dg)
        for cell in cells:
            p = cell['ob'].evaluated_get(dg).matrix_world @ cell['local'] if cell['ob'] is not None else cell['world']
            q = lens.to_view(sc, c, p) if lens else world_to_camera_view(sc, c, p)
            cell['path'].append([round(q.x * rx, 3), round((1.0 - q.y) * ry, 3)] if q.z > 0 else None)
        last = f
        if time.time() - t0 > max_s:
            log('TRACK stopped at frame %d of %d after %.0f s' % (f, f1, time.time() - t0))
            break
    sc.frame_set(was)
    return dict(frames=last - f0 + 1, first=f0, of=f1 - f0 + 1, size=[rx, ry], fps=r.fps / r.fps_base, seconds=round(time.time() - t0, 1),
                cells=[dict(cell=c['cell'], pick=c['pick'], thing=c['thing'], distance=round(float(c['distance']), 3), path=c['path']) for c in cells])


if __name__ == '__main__':
    rc = 1
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import motionview
        args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
        sid = args[0].upper() if args else ''
        out = Path(args[1]) if len(args) > 1 else Path.home() / 'work' / 'out' / 'check' / 'track.json'
        out.parent.mkdir(parents=True, exist_ok=True)
        t = track(bpy.context.scene)
        t['shot'] = sid
        out.write_text(json.dumps(t))
        w = motionview.whole(t)
        if w:
            print('TRACK', sid, json.dumps({k: w[k] for k in ('frames', 'kind', 'near', 'far', 'between')}), flush=True)
            print('TRACK SAYS', sid + ':', w['line'], flush=True)
        else:
            print('TRACK', sid, 'too few frames or regions could be followed', flush=True)
        rc = 0
    except Exception:
        traceback.print_exc()
    os._exit(rc)
