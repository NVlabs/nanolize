# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""track.py: where points of the scene land in the picture, frame by frame, from the saved shot file. No rendering.

    blender -b SHOT.blend --disable-autoexec --python-exit-code 1 -P ~/kit/onpicture/track.py -- SPEC.json TRACK.json

SPEC.json (the same file onpic.py reads; this script uses these keys):
  "size": [3840, 2160]      must equal the size the shot renders at
  "frames": 126, "first": 1 number of frames, and the scene frame of the shot's frame 1 (default: frame_start)
  "anchors": {"mast": {"object": "MAST_B", "local": [0, 0, 12.5]},      a point in the object's own space
              "lamp": {"object": "LAMP", "vertex": 204},                 or a vertex of its evaluated mesh
              ...}
     optional per anchor: "show": [[20, 110]] frames in which it may be used; "through": ["GLASS_pane"] objects
     that do not hide it (glass); "ray": false to skip the occlusion test; "tolerance": metres in front of the
     point within which a hit still counts as the point's own surface (default 0.001)
  "glass": false            do not follow the compositor's lens distortion. By default the track follows it
                            (the film look's FILM_lens_glass node, or the only lens distortion node in use), because
                            the frames that come from the farm are bent by it; the pinhole position is kept beside it.

TRACK.json: for every frame, for every anchor: x, y in pixels from the upper left corner of the full frame,
depth along the camera axis, visible (true / false) and the reason when it is not: outside (of the frame or
the clip range), hidden (the object is not rendered), gated (outside "show"), occluded by NAME.
A camera with a bent lens of kit/camlike.py is followed through that lens (`pinhole` is then the bent place too).
Any other panoramic camera cannot be followed: a spec with anchors is refused on it. A spec without anchors (words
fixed on the screen) asks for no point of the scene and gets its track on every camera, with no anchors in it.
The camera and the objects are evaluated at every frame, with animation, constraints, sensor fit and shift.
"""
import json
import sys
import time
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

LENS_NODE = 'FILM_lens_glass'


def bent(camera):
    """kit/camlike.py where the camera has one of its bent lenses, else None: world_to_camera_view is the straight
    lens's, and near the frame's edge a bent lens has the point elsewhere."""
    if camera.data.type != 'PANO' or not camera.data.get('camlike_lens'):
        return None
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import camlike
    return camlike


def lens_node(scene, wanted=True):
    """The lens distortion the compositor puts on the finished frame: (distortion, dispersion, fit) or None.
    The film look's node (FILM_lens_glass) or, without it, the only lens distortion node that is in use.
    Several such nodes, or one whose amount comes from another node, cannot be undone: that stops the track
    unless the spec says "glass": false. The horizontal mode moves only red and blue: nothing to undo."""
    if not scene.use_nodes or scene.node_tree is None or not scene.render.use_compositing:
        return None
    nodes = [n for n in scene.node_tree.nodes if n.bl_idname == 'CompositorNodeLensdist' and not n.mute and any(o.is_linked for o in n.outputs)]
    nodes = [n for n in nodes if getattr(n, 'distortion_type', 'RADIAL') != 'HORIZONTAL' and not getattr(n, 'use_projector', False)]
    named = [n for n in nodes if n.name == LENS_NODE]
    if not nodes:
        return None
    if len(named) != 1 and len(nodes) != 1:
        if wanted:
            raise SystemExit('the shot bends the picture with %d lens distortion nodes; the track can follow one. Set "glass": false '
                             'in the spec to track the unbent picture, and compare a painted frame with the delivered one' % len(nodes))
        return None
    node = named[0] if len(named) == 1 else nodes[0]

    def val(name, prop, default):
        if name in node.inputs:
            if node.inputs[name].is_linked and wanted:
                raise SystemExit('the lens distortion node %s takes its %s from another node: set "glass": false in the spec' % (node.name, name))
            return node.inputs[name].default_value
        return getattr(node, prop, default)
    k, disp, fit = float(val('Distortion', 'distortion', 0.0)), float(val('Dispersion', 'dispersion', 0.0)), bool(val('Fit', 'use_fit', False))
    k, disp = max(-0.999, min(1.0, k)), max(0.0, min(1.0, disp))
    return (k, disp, fit) if (k or disp) else None


def undo_glass(lens, uv):
    """Where a pinhole position ends up after the lens distortion node (the green channel; red and blue lie a
    little inside and outside it when the node also disperses). The node samples the unbent picture at
    p_in = 2 u / (1 + sqrt(1 - 4 k |u|^2)) with u = p_out / (1 + strongest k); this is its inverse, exact."""
    k, disp, fit = lens
    strongest = min(1.0, k + disp * 0.25)
    x, y = (uv[0] - .5) * 2, (uv[1] - .5) * 2
    scale = (1 + strongest * (2 if fit and strongest > 0 else 1)) / (1 + k * (x * x + y * y))
    return .5 + .5 * x * scale, .5 + .5 * y * scale


def project(sc, dg, camera, obj, spec, f, width, height, lens):
    ev = obj.evaluated_get(dg)
    if 'vertex' in spec:
        local = ev.data.vertices[int(spec['vertex'])].co
    else:
        local = Vector(spec.get('local', [0, 0, 0]))
    point = ev.matrix_world @ local
    lib = bent(camera)
    u, v, depth = lib.to_view(sc, camera, point) if lib else world_to_camera_view(sc, camera, point)
    pin = (u * width, (1 - v) * height)
    if lens:
        u, v = undo_glass(lens, (u, v))
    x, y = u * width, (1 - v) * height
    state = 'visible'
    if not (camera.data.clip_start <= depth <= camera.data.clip_end and 0 <= x < width and 0 <= y < height):
        state = 'outside'
    elif ev.hide_render or not ev.visible_camera:
        state = 'hidden'
    elif 'show' in spec and not any(lo <= f <= hi for lo, hi in spec['show']):
        state = 'gated'
    if state == 'visible' and spec.get('ray', True):
        origin = camera.matrix_world.translation.copy()
        if camera.data.type == 'ORTHO':
            origin = point + camera.matrix_world.to_quaternion() @ Vector((0, 0, depth))
        ray = point - origin
        direction = ray.normalized()
        origin = origin + direction * (camera.data.clip_start * ray.length / max(depth, 1e-9))
        eps = float(spec.get('tolerance', .001))
        for _ in range(64):                               # step through what is allowed to stand in front
            dist = (point - origin).length - eps
            if dist <= 0:
                break
            hit, p, _n, _i, other, _m = sc.ray_cast(dg, origin, direction, distance=dist)
            if not hit:
                break
            if not (other.hide_render or not other.visible_camera or other.name in spec.get('through', [])):
                state = 'occluded by ' + other.name
                break
            origin = p + direction * max(.00001, ray.length * 1e-6)
        else:
            state = 'ray limit'
    return dict(x=round(x, 3), y=round(y, 3), depth=round(depth, 5), visible=state == 'visible', reason=state,
                pinhole=[round(pin[0], 3), round(pin[1], 3)])


def main(spec, out):
    sc = bpy.context.scene
    res = sc.render
    W, H = [round(v * res.resolution_percentage / 100) for v in (res.resolution_x, res.resolution_y)]
    if [W, H] != list(spec['size']):
        raise SystemExit('the shot renders at %dx%d, the spec says %s' % (W, H, spec['size']))
    if res.use_border:
        raise SystemExit('the shot file has a render border: track the full frame')
    if sc.camera is None:
        raise SystemExit('the shot file has no active camera')
    anchors = spec.get('anchors') or {}
    missing = [a['object'] for a in anchors.values() if a['object'] not in sc.objects]
    if missing:
        raise SystemExit('anchor objects that are not in the shot file: %s' % ', '.join(sorted(set(missing))))
    glass = bool(spec.get('glass', True))
    lens = lens_node(sc, glass and bool(anchors))
    start = int(spec.get('first', sc.frame_start))
    n = int(spec['frames'])
    # Words that are fixed on the screen name no point of the scene: nothing is projected, so the kind of camera is
    # not asked and the frames are not stepped through. The track is still written, for the printer's own checks
    # of size and length. Only a point of the scene needs a camera this script can follow.
    frames = {} if anchors else {str(i + 1): dict(camera=sc.camera.name, anchors={}) for i in range(n)}
    t = time.perf_counter()
    for i in range(n if anchors else 0):
        sc.frame_set(start + i)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = sc.camera.evaluated_get(dg)
        if cam.data.type not in ('ORTHO', 'PERSP') and not bent(cam):
            raise SystemExit('camera type %s is not tracked: the anchors of this spec (%s) cannot be placed in this shot. Words fixed on '
                             'the screen need no anchor and can still be printed' % (cam.data.type, ', '.join(sorted(anchors))))
        frames[str(i + 1)] = dict(camera=cam.name, anchors={
            name: project(sc, dg, cam, sc.objects[a['object']], a, i + 1, W, H, lens if glass else None)
            for name, a in anchors.items()})
    data = dict(shot=spec.get('shot'), size=[W, H], fps=sc.render.fps, first=start, frames_n=n,
                source=bpy.path.basename(bpy.data.filepath), origin='upper left', frames=frames)
    if lens:
        data['lens'] = dict(distortion=lens[0], dispersion=lens[1], fit=lens[2], undone=glass,
                            note='the finished frame is bent by a lens distortion node; the positions follow the bent picture' if glass else
                                 'the finished frame is bent by a lens distortion node; with "glass": false the positions are those of '
                                 'the unbent picture and are off by up to about %.0f px' % (abs(lens[0]) * W / 2))
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
    print('TRACK OK: %d frames, %d anchors, %.2f s%s' % (n, len(anchors), time.perf_counter() - t,
                                                        '; no anchors: nothing to follow' if not anchors else
                                                        ('; lens distortion followed' if glass else '; lens distortion NOT followed ("glass": false)') if lens else ''))


if __name__ == '__main__':
    src, dst = sys.argv[sys.argv.index('--') + 1:][:2]
    main(json.loads(Path(src).read_text()), Path(dst))
