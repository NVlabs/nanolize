# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One finish of a locked shot file: the same picture content with another balance of light and another lens.

    blender -b --disable-autoexec src/scene_s2.blend -t 8 -P ~/kit/lookpass.py -- SPEC_JSON OUT.blend SID RES_X RES_Y

SPEC (all optional):
  ambient    factor on the light that comes from the sky: the world's background strength, sun lamps, and area lamps
             three metres or wider. Lamps that belong to the place keep their strength, so the ratio changes.
  exposure   stops added to the view exposure, to bring the lit parts back after the ambient light went down
  lens       the lens and film layer of filmlook.py (grain, halation, vignette) and motion blur
  dof_stops  open the aperture by this many stops (never wider than the limit of the shot size); a shot without
             depth of field gets it, focused on the shot's subject
  size       wide, medium or close (for the aperture limit)
  protect    what earlier stages decided and this finish may not change. A list of group names (`camera`: position,
             lens and sensor; `shutter`: motion blur and its timing; `aperture`: depth of field on or off, f-stop and
             blades; `focus`: where the focus lies, on the frames where depth of field was on) and of data paths
             (`scene.<path>`, `camera.<path>` from the camera object, `world.<path>`). Without the key, all four
             groups. A change of this finish that would touch a protected group is not made (the report lists it
             under look.skipped); then every protected value is read on every frame of the source and of the saved
             file, from the evaluated scene so that drivers count, and one difference stops the finish.
The file is saved as OUT.blend with a report OUT.blend.json; then the middle frame is rendered exactly as the farm
will render it, to check/mid.png next to OUT.blend, with mid_small.jpg and the crops crop_c.png and crop_s.png cut
at the same places as in the lock step's check, so that the two can be compared view by view.
Whatever is animated (a lamp that flickers) keeps its animation: its key frames are scaled."""
import hashlib
import json
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402
import filmlook  # noqa: E402
import idpass  # noqa: E402

a = sys.argv[sys.argv.index('--') + 1:]
SPEC, OUT, SID, RX, RY = json.loads(a[0]), Path(a[1]).resolve(), a[2].upper(), int(a[3]), int(a[4])
SRC = Path(bpy.data.filepath).parent
sc = bpy.context.scene
cam = sc.camera


def seek(f):
    sc.frame_set(f)
    if not cam or sc.camera != cam:
        raise RuntimeError('camera changed at frame %d' % f)


def digest(path):
    with open(path, 'rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()

rep = dict(source_sha256=digest(bpy.data.filepath), spec=SPEC, world=[], lights=[], look={}, errors=[])
con = json.loads((SRC / 'contracts.json').read_text())
shot = [s for s in con['shots'] if str(s['id']).upper() == SID][0]
N = int(shot['frames'])
MID = (1 + N) // 2


GROUPS = ('camera', 'shutter', 'aperture', 'focus')
ADDED = set()                                             # helper objects this finish adds: no earlier decision is about them
PROTECT = SPEC.get('protect')
if PROTECT is None:
    PROTECT = list(GROUPS)
PATHS = [e for e in PROTECT if isinstance(e, str) and '.' in e] if isinstance(PROTECT, list) else []
if (not isinstance(PROTECT, list) or any(not isinstance(e, str) for e in PROTECT)
        or any(e not in GROUPS and not ('.' in e and e.split('.')[0] in ('scene', 'camera', 'world')) for e in PROTECT)):
    raise ValueError('unknown protected value in %r' % (PROTECT,))
rep['protect'] = PROTECT


def plain(v):
    """A value as plain data, so that two readings can be compared and written down."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, bpy.types.ID):
        return v.name_full
    try:
        return [plain(x) for x in v]
    except TypeError:
        return repr(v)


def optics():
    """Per frame, the evaluated value of everything that can be protected, with no rounding: the four groups and the
    data paths the list names."""
    if (sc.frame_start, sc.frame_end) != (1, N):
        raise ValueError('finish range differs from contract')
    keep = sc.frame_current
    values = []
    try:
        for frame in range(1, N+1):
            seek(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            scene = sc.evaluated_get(graph)
            r, c = scene.render, scene.cycles
            camera = cam.evaluated_get(graph)
            lens = camera.data
            d = lens.dof
            focus = d.focus_object
            target = None if focus is None else [focus.name_full, d.focus_subtarget,
                [list(row) for row in focus.evaluated_get(graph).matrix_world]]
            curve = r.motion_blur_shutter_curve
            shutter = [[list(p.location), p.handle_type] for p in curve.curves[0].points] if curve else []
            objects = sorted((o.name_full, o.cycles.use_motion_blur, o.cycles.use_deform_motion, o.cycles.motion_steps)
                             for o in scene.objects if o.name_full not in ADDED)
            row = dict(camera=[[list(x) for x in camera.matrix_world], lens.lens, lens.shift_x, lens.shift_y, lens.sensor_fit,
                               lens.sensor_width, lens.sensor_height],
                       shutter=[r.use_motion_blur, r.motion_blur_shutter, r.motion_blur_position, shutter, c.rolling_shutter_type,
                                c.rolling_shutter_duration, hashlib.sha256(json.dumps(objects).encode()).hexdigest()],
                       aperture=[d.use_dof, d.aperture_fstop, d.aperture_blades, d.aperture_ratio, d.aperture_rotation],
                       # where the focus lies is a decision only while depth of field is on
                       focus=[d.focus_distance, target] if d.use_dof else None)
            for entry in PATHS:
                root, _, path = entry.partition('.')
                owner = dict(scene=scene, camera=camera, world=scene.world)[root]
                row[entry] = plain(owner.path_resolve(path))
            values.append(row)
    finally:
        seek(keep)
    return values


approved = optics()
skipped = rep['look']['skipped'] = []


def scale_curves(idblock, path, k):
    """Scale the key frames of an animated value; True when there were any."""
    ad = getattr(idblock, 'animation_data', None)
    act = ad.action if ad else None
    n = 0
    try:
        for fc in (act.fcurves if act else []):
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.co[1] *= k
                    kp.handle_left[1] *= k
                    kp.handle_right[1] *= k
                fc.update()
                n += 1
    except Exception as e:                                # a layered action without the old list of curves
        rep['errors'].append(repr(e))
    return n > 0


k = SPEC.get('ambient')
if k is not None:
    w = sc.world
    if w and w.use_nodes:
        nt = w.node_tree
        for n in list(nt.nodes):
            if n.type != 'BACKGROUND':
                continue
            s = n.inputs['Strength']
            if s.is_linked:                               # driven by other nodes: multiply what arrives
                src = s.links[0].from_socket
                m = nt.nodes.new('ShaderNodeMath')
                m.operation = 'MULTIPLY'
                m.inputs[1].default_value = k
                nt.links.new(src, m.inputs[0])
                nt.links.new(m.outputs[0], s)
                rep['world'].append([n.name, 'linked'])
            else:
                rep['world'].append([n.name, round(s.default_value, 4)])
                if not scale_curves(nt, 'nodes["%s"].inputs[1].default_value' % n.name, k):
                    s.default_value *= k
    dimmed = set()                                        # lamps can share one data block: it is dimmed once
    for o in bpy.data.objects:
        if o.type != 'LIGHT':
            continue
        L = o.data
        wide = max(getattr(L, 'size', 0.0), getattr(L, 'size_y', 0.0)) * max(abs(x) for x in o.scale) if L.type == 'AREA' else 0.0
        sky = L.type == 'SUN' or wide >= 3.0
        rep['lights'].append([o.name, L.type, round(L.energy, 2), round(wide, 2), sky])
        if sky and L.name not in dimmed:
            dimmed.add(L.name)
            if not scale_curves(L, 'energy', k):
                L.energy *= k
if SPEC.get('exposure'):
    sc.view_settings.exposure += float(SPEC['exposure'])
    rep['look']['exposure'] = sc.view_settings.exposure
stops = float(SPEC.get('dof_stops') or 0)
if stops and 'aperture' in PROTECT:
    skipped.append('dof_stops: the aperture is protected')
elif stops and cam is not None:
    try:
        d = cam.data.dof
        floor = dict(wide=2.8, medium=2.0, close=1.8).get(SPEC.get('size'), 2.0)
        before = dict(use=bool(d.use_dof), fstop=round(d.aperture_fstop, 2))
        if d.use_dof:
            d.aperture_fstop = max(floor, d.aperture_fstop / 2 ** (stops / 2))
        elif shot.get('subject'):                         # focus follows the subject through the move
            e = bpy.data.objects.new('%s_FOCUS' % SID, None)
            ADDED.add(e.name_full)
            e.location = Vector([float(x) for x in shot['subject']])
            sc.collection.objects.link(e)
            d.use_dof, d.focus_object = True, e
            d.aperture_fstop = max(floor, 4.0 / 2 ** (stops / 2))
        rep['look']['dof'] = dict(before=before, use=bool(d.use_dof), fstop=round(d.aperture_fstop, 2), floor=floor)
    except Exception as e:
        rep['errors'].append('dof: ' + repr(e))
if SPEC.get('lens'):
    try:
        if 'shutter' in PROTECT:                          # the shot keeps the motion blur it was approved with
            skipped.append('motion blur: the shutter is protected')
        else:
            rep['look']['motion_blur'] = str(filmlook.motion_blur(sc, 0.5))[:200]
        if sc.get('c2v_camlike'):                         # a small camera (camlike.py) has its own lens and sensor layer, with the exposure keyed in it
            skipped.append('lens: the shot is filmed by a small camera, whose own layer stays')
        else:
            rep['look']['lens'] = str(filmlook.lens(sc, vignette=float(SPEC.get('vignette', 0.22))))[:200]
        sc.render.compositor_device = 'CPU'
    except Exception as e:
        rep['errors'].append('lens: ' + repr(e))
OUT.parent.mkdir(parents=True, exist_ok=True)
seek(1)
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True, copy=True):
    raise RuntimeError('finish not saved')
rep['blend_sha256'] = digest(OUT)
expected_camera = cam.name
bpy.ops.wm.open_mainfile(filepath=str(OUT), use_scripts=False)
sc = bpy.context.scene
cam = sc.camera
if cam.name != expected_camera:
    raise RuntimeError('saved camera changed')
if con.get('asset_ledger'):
    import assetuse
    rep['asset_ledger'] = assetuse.scan()
actual = optics()
changed = {}
for f, (before, after) in enumerate(zip(approved, actual), 1):
    for key in before:
        if before[key] == after[key] or (key == 'focus' and before[key] is None):
            continue
        if key in PROTECT:
            raise ValueError('finish changed protected %s at frame %d' % (key, f))
        changed.setdefault(key, f)
rep.update(optics_verified=True, optics_frames=len(actual), optics_changed=changed)
_con = json.loads((SRC / 'contracts.json').read_text())
if 'medium' in _con:
    from medium import play
    rep['medium'] = play.check(sc, _con, SID)
if _con.get('data'):  # a data-led shot: the finished file is held to the data as the lock was (kit/channels.py); a finish that fails is not used
    try:
        import channels  # noqa: E402
        _rules = {}
        rep['data'] = dict(channels.lock(_con, SID, SRC / 'data', _rules), rules=_rules)
    except Exception as e:
        rep['errors'].append('data: ' + repr(e))
Path(str(OUT) + '.json').write_text(json.dumps(rep, indent=1))
print('LOOKPASS saved', OUT, 'sky lights', sum(1 for x in rep['lights'] if x[4]), 'of', len(rep['lights']), 'errors', rep['errors'], flush=True)

# the middle frame, as the farm will render it (the file keeps the time limit that the lock step set)
CK = OUT.parent / 'check'
CK.mkdir(exist_ok=True)
r = sc.render
rep['gpu'] = cuda_setup.enable_cuda(sc)
r.resolution_x, r.resolution_y, r.resolution_percentage = RX, RY, 100
r.use_border = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
seek(MID)
mid = CK / 'mid.png'
r.filepath = str(mid)
t = time.time()
bpy.ops.render.render(write_still=True)
rep['mid_frame_s'] = time.time() - t
boxes = {}
try:
    proofs = json.loads((SRC / 'check' / 'check.json').read_text()).get('proofs') or {}
    boxes = {n: proofs[n]['box'] for n in ('crop_c.png', 'crop_s.png') if n in proofs and proofs[n].get('box')}
except Exception as e:
    rep['errors'].append('boxes: ' + repr(e))
size = min(960, RX, RY)
boxes.setdefault('crop_c.png', [RX // 2 - size // 2, RY // 2 - size // 2, RX // 2 + size // 2, RY // 2 + size // 2])
for name, box in boxes.items():
    idpass.crop_file(mid, CK / name, box)
idpass.scale_file(mid, CK / 'mid_small.jpg', min(1600, RX))
Path(str(OUT) + '.json').write_text(json.dumps(rep, indent=1))
print('LOOKPASS DONE', SID, 'frame', MID, 'in', rep['mid_frame_s'], 's', flush=True)
