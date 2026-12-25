# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Is this the same shot through the same camera? Reads, frame by frame, what a view or a version of a shot must
not change, and compares two readings.

As a module (meshview.py: the open file before and after it was changed):

    before = samecam.read(scene, groups, paths)
    ...
    problems = samecam.differ(before, samecam.read(scene, groups, paths))          # [] = the same

As a program (variant.py: a shot built again with another setting, against the file the film was rendered from):

    blender -b --disable-autoexec NEW.blend --python-exit-code 1 -P samecam.py -- LOCKED.blend SPEC REPORT.json

    SPEC  JSON: {"protect": ["camera", "shutter", "focus", "scene.render.fps", ...], "tolerance": 1e-6,
                 "frames": [FIRST, LAST], "resize": [W, H]}

The report says `same` and lists every difference, and names the file it compared with by its digest
(`against_sha256`); the exit code is 1 when the two differ (or cannot be read).
With `resize`, a NEW.blend that is the same shot is saved again in its place at that size (the same shape of
picture): a version asked for smaller than the film is the film's build, rendered smaller. The report then has
`resized`, `was` and the file's new `blend_sha256`.

What is read is what kit/lookpass.py protects: the groups `camera`, `shutter` (motion blur of the scene, and which
objects take part in it, for the objects both files have: another setting may add or remove objects), `aperture`,
`focus`, and data paths `scene.<path>`, `camera.<path>`, `world.<path>`. `camera` is always compared: where it is,
its lens, shift, sensor and clipping, the shape of a pixel, the kind of a panoramic lens with its angles and the
numbers of a bent one. The frame range and the frame rate are part of every reading: a shot of another length is
another shot.

Every frame is read (`frames` in the SPEC, or frames= of read(), names a stretch of them; `most` asks for a sample
and is there for a quick look only). With motion blur on, the camera is also read at the moments within each frame
at which the renderer reads it (the two ends of the exposure and the steps between them): a key between two
frames that moves the camera while the shutter is open changes the picture. Numbers are compared with an absolute
tolerance, also far from the origin.

What a frame costs to read: a scene that moves its whole set every frame (wind in ten thousand trees) is slow to
step through, and a take has a thousand frames. So the camera is read in a scene that holds the camera alone, where
a step costs what the camera's own motion costs; what belongs to the scene and its world is read once when neither
is animated. At a few frames the camera is read both ways, and if the two do not agree to the last bit, or the
scene is animated, or a marker changes the camera, every frame is read in the whole scene. `how` in a reading says
which it was."""
import hashlib
import json
import math
import sys

import bpy

GROUPS = ('camera', 'shutter', 'aperture', 'focus')
MOST = 0                                            # every frame
PROBES = 6                                          # frames at which the camera alone is checked against the whole scene
STEPS_MOST = 3                                      # motion steps of the camera that are followed (2 ** 3 intervals)
TMP = 'SAMECAM_ALONE'


def plain(v):
    """A value as plain numbers and texts."""
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    try:
        return [plain(x) for x in v]
    except TypeError:
        return repr(v)


def split(protect):
    """A protection list as (groups, data paths); `camera` is always among the groups. ValueError for an entry that is
    neither."""
    groups, paths = ['camera'], []
    for e in protect or []:
        if e in GROUPS:
            if e not in groups:
                groups.append(e)
        elif isinstance(e, str) and '.' in e and e.split('.')[0] in ('scene', 'camera', 'world'):
            if e not in paths:
                paths.append(e)
        else:
            raise ValueError('not a protectable value: %r' % (e,))
    return groups, paths


def frames_of(scene, most=MOST, frames=None):
    a, b = scene.frame_start, scene.frame_end
    if frames:                                      # a stretch of the shot: [first, last]
        a, b = max(a, int(frames[0])), min(b, int(frames[-1]))
    n = b - a + 1
    if n <= most or most < 2:
        return list(range(a, b + 1))
    return sorted({a + round(i * (n - 1) / (most - 1)) for i in range(most)})


def animated(block):
    ad = getattr(block, 'animation_data', None) if block is not None else None
    return bool(ad and (ad.action or len(ad.drivers) or len(ad.nla_tracks)))


def exposure(scene, cam):
    """The moments within a frame, as parts of a frame from its own time, at which the renderer reads the camera
    besides the frame itself. [] without motion blur."""
    r = scene.render
    if not r.use_motion_blur or r.motion_blur_shutter <= 0:
        return []
    length = float(r.motion_blur_shutter)
    first = {'CENTER': -length / 2, 'START': 0.0, 'END': -length}.get(r.motion_blur_position, -length / 2)
    parts = 2 ** max(1, min(STEPS_MOST, int(getattr(cam.cycles, 'motion_steps', 1))))
    return [t for t in (first + length * i / parts for i in range(parts + 1)) if abs(t) > 1e-9]


def lens_row(ob):
    lens = ob.data
    return [[list(x) for x in ob.matrix_world], lens.type, lens.lens, lens.ortho_scale, lens.shift_x, lens.shift_y,
            lens.sensor_fit, lens.sensor_width, lens.sensor_height, lens.clip_start, lens.clip_end]


def graph_of(scene):
    layer = bpy.context.view_layer if scene == bpy.context.scene else scene.view_layers[0]
    layer.update()
    return layer.depsgraph


def camera_row(scene, cam, f, groups, paths, times):
    """What is read of the camera at frame f, in SCENE (the shot's own, or one that holds the camera alone). The
    scene is left at frame f when there are no moments within the frame, else at the last of them."""
    scene.frame_set(f)
    graph = graph_of(scene)
    ob = cam.evaluated_get(graph)
    lens, d = ob.data, ob.data.dof
    row = dict(camera=lens_row(ob))
    if lens.type == 'PANO':
        row['panorama'] = [lens.panorama_type, lens.fisheye_fov, lens.fisheye_lens, lens.latitude_min, lens.latitude_max,
                           lens.longitude_min, lens.longitude_max, lens.fisheye_polynomial_k0, lens.fisheye_polynomial_k1,
                           lens.fisheye_polynomial_k2, lens.fisheye_polynomial_k3, lens.fisheye_polynomial_k4]
    if 'aperture' in groups:
        row['aperture'] = [d.use_dof, d.aperture_fstop, d.aperture_blades, d.aperture_ratio, d.aperture_rotation]
    if 'focus' in groups:                           # where the focus lies is a decision only while depth of field is on
        target = d.focus_object
        row['focus'] = [d.focus_distance, None if target is None else
                        [target.name_full, d.focus_subtarget, [list(x) for x in target.evaluated_get(graph).matrix_world]]] if d.use_dof else None
    for entry in paths:
        if entry.startswith('camera.'):
            row[entry] = plain(ob.path_resolve(entry[7:]))
    if times:
        row['exposure'] = []
        for t in times:
            whole = math.floor(f + t)
            scene.frame_set(whole, subframe=f + t - whole)
            row['exposure'].append(lens_row(cam.evaluated_get(graph_of(scene))))
    return {k: plain(v) for k, v in row.items()}


def scene_row(scene, groups, paths):
    """What is read of the scene and its world at the frame the scene is at."""
    sc = scene.evaluated_get(graph_of(scene))
    r, c = sc.render, sc.cycles
    row = dict(pixel=[r.pixel_aspect_x, r.pixel_aspect_y])
    if 'shutter' in groups:
        curve = r.motion_blur_shutter_curve
        row['shutter'] = [r.use_motion_blur, r.motion_blur_shutter, r.motion_blur_position,
                          [[list(p.location), p.handle_type] for p in curve.curves[0].points] if curve else [],
                          c.rolling_shutter_type, c.rolling_shutter_duration]
    for entry in paths:
        root, _, path = entry.partition('.')
        if root in ('scene', 'world'):
            row[entry] = plain((sc if root == 'scene' else sc.world).path_resolve(path))
    return {k: plain(v) for k, v in row.items()}


def alone(scene, cam):
    """A scene that holds the camera and nothing else. What the camera hangs on (parents, the targets of its
    constraints and drivers) is evaluated with it, because it depends on them; the rest of the set is not."""
    tmp = bpy.data.scenes.new(TMP)
    tmp.collection.objects.link(cam)
    target = cam.data.dof.focus_object
    if target is not None and target.name not in tmp.collection.objects:
        tmp.collection.objects.link(target)
    tmp.camera = cam
    tmp.frame_start, tmp.frame_end = scene.frame_start, scene.frame_end
    a, b = scene.render, tmp.render
    b.fps, b.fps_base, b.frame_map_old, b.frame_map_new = a.fps, a.fps_base, a.frame_map_old, a.frame_map_new
    return tmp


def read(scene, groups=GROUPS, paths=(), most=MOST, frames=None, times=None):
    """{'range': [first, last, fps], 'camera': name, 'how': ..., 'frames': {frame: {group or path: value}}} of the
    open file. frames: [first, last] to read a stretch of the shot only. times: the moments within a frame to read
    the camera at (default: those of this file's own exposure); two files are compared at the same moments, so a
    shutter that a shot does not protect may differ without the camera's path being called another."""
    cam = scene.camera
    if cam is None:
        raise ValueError('the scene has no camera')
    keep = scene.frame_current
    todo = frames_of(scene, most, frames)
    out = dict(range=[scene.frame_start, scene.frame_end, scene.render.fps / scene.render.fps_base], camera=cam.name, frames={})
    times = exposure(scene, cam) if times is None else list(times)
    out['times'] = times
    if 'shutter' in groups and scene.render.use_motion_blur:
        out['object_blur'] = {o.name_full: [bool(o.cycles.use_motion_blur), bool(o.cycles.use_deform_motion), int(o.cycles.motion_steps)]
                              for o in scene.objects}
    world = scene.world
    moving = (animated(scene) or animated(world) or animated(getattr(world, 'node_tree', None))
              or any(m.camera is not None for m in scene.timeline_markers) or scene.rigidbody_world is not None)

    def whole(f):
        row = camera_row(scene, cam, f, groups, paths, times)
        if times:
            scene.frame_set(f)
        if scene.camera != cam:
            raise ValueError('the camera changes inside the shot (frame %d)' % f)
        row.update(scene_row(scene, groups, paths))
        return row

    tmp = None
    try:
        if not moving and len(todo) > PROBES:
            try:
                tmp = alone(scene, cam)
                probes = sorted({todo[round(i * (len(todo) - 1) / (PROBES - 1))] for i in range(PROBES)})
                full = {f: whole(f) for f in probes}
                fixed = {k: v for k, v in full[probes[0]].items() if k == 'pixel' or k == 'shutter' or k.startswith(('scene.', 'world.'))}
                if any({k: v for k, v in full[f].items() if k in fixed} != fixed for f in probes):
                    raise ValueError('the scene changes though nothing in it is animated')
                for f in todo:
                    row = camera_row(tmp, cam, f, groups, paths, times)
                    if f in full and dict(row, **fixed) != full[f]:
                        raise ValueError('the camera alone reads otherwise than in its scene (frame %d)' % f)
                    out['frames'][f] = dict(row, **fixed)
                out['how'] = 'the camera alone, checked against the whole scene at %d frames' % len(probes)
            except Exception as e:                  # whatever does not hold there: the slow way, which is the scene itself
                out['frames'], out['quick_refused'] = {}, repr(e)[:200]
        if not out['frames']:
            for f in todo:
                out['frames'][f] = whole(f)
            out['how'] = 'the whole scene at every frame'
    finally:
        if tmp is not None:
            bpy.data.scenes.remove(tmp)
        scene.frame_set(keep)
    return out


def close(a, b, tol):
    if isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str) or a is None or b is None:
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or abs(a - b) <= tol
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return a == b


def differ(a, b, tolerance=0.0, most=12):
    """What differs between two readings, as texts (at most `most`, then a count). [] when they are the same shot."""
    out = []
    if a['range'] != b['range']:
        out.append('frame range or rate: %s against %s' % (a['range'], b['range']))
    if sorted(a['frames']) != sorted(b['frames']):
        out.append('read at other frames')
        return out
    aa, bb = a.get('object_blur') or {}, b.get('object_blur') or {}
    for name in sorted(aa.keys() & bb.keys()):      # an object only one of them has was added or taken away by the setting
        if aa[name] != bb[name] and len(out) < most:
            out.append('object %s takes part in the motion blur otherwise (%s against %s)' % (name, aa[name], bb[name]))
    n = len(out)
    for f in sorted(a['frames']):
        ra, rb = a['frames'][f], b['frames'][f]
        for key in sorted(set(ra) | set(rb)):
            if key not in ra or key not in rb or not close(ra[key], rb[key], tolerance):
                n += 1
                if len(out) < most:
                    out.append('frame %d: %s differs (%s against %s)' % (f, key, json.dumps(ra.get(key))[:160], json.dumps(rb.get(key))[:160]))
    if n > most:
        out.append('... %d differences in all' % n)
    return out


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def resize(path, size):
    """Save the file again at another size of the same shape. Returns what was done."""
    bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
    r = bpy.context.scene.render
    was = [r.resolution_x, r.resolution_y]
    if abs(size[0] * was[1] - size[1] * was[0]) > 0.01 * size[1] * was[0]:
        raise ValueError('%d x %d is another shape of picture than %d x %d' % (size[0], size[1], was[0], was[1]))
    r.resolution_x, r.resolution_y, r.resolution_percentage = size[0], size[1], 100
    bpy.context.preferences.filepaths.save_version = 0           # no copy of the old file beside it
    bpy.ops.wm.save_mainfile(compress=True)
    return dict(resized=size, was=was, blend_sha256=sha(path))


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    other, spec, report = a[0], json.loads(a[1]), a[2]
    rep = dict(same=False, against=other, problems=[])
    mine = bpy.data.filepath
    try:
        groups, paths = split(spec.get('protect'))
        most, tol, part = int(spec.get('most') or MOST), float(spec.get('tolerance', 1e-6)), spec.get('frames')
        rep.update(groups=groups, paths=paths, tolerance=tol, against_sha256=sha(other))     # which file it was compared with
        new = read(bpy.context.scene, groups, paths, most, part)
        bpy.ops.wm.open_mainfile(filepath=other, use_scripts=False)
        old = read(bpy.context.scene, groups, paths, most, part, times=new['times'])     # at the same moments of each frame
        rep['frames'] = len(new['frames'])
        rep['range'] = new['range']
        rep['how'] = [new.get('how'), old.get('how')]
        rep['exposure'] = len(next(iter(new['frames'].values())).get('exposure') or []) if new['frames'] else 0
        rep['problems'] = differ(old, new, tol)
        rep['same'] = not rep['problems']
    except Exception as e:
        rep['problems'].append('could not be compared: %r' % (e,))
    if rep['same'] and spec.get('resize'):
        try:
            rep.update(resize(mine, [int(x) for x in spec['resize']]))
        except Exception as e:
            rep['same'] = False
            rep['problems'].append('could not be saved at another size: %r' % (e,))
    with open(report, 'w') as f:
        json.dump(rep, f, indent=1)
    print('SAMECAM', 'same' if rep['same'] else 'DIFFERENT', '; '.join(rep['problems'][:4]))
    sys.exit(0 if rep['same'] else 1)


if __name__ == '__main__':
    main()
