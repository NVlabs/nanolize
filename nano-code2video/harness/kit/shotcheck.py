# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Lock step of one shot version: runs on the saved file, the way the farm will render it.

  blender -b --disable-autoexec out/scene_s2.blend -t 8 -P ~/kit/shotcheck.py -- S2 BUDGET_S RES_X RES_Y [SIZE] [SAMPLES] [--owner]

SIZE is wide, medium or close (used for the depth-of-field rule). The task needs a GPU to itself: it times renders.
1. records what the file says (frame range, fps, resolution) and then forces the contract values; the motion blur
   of the shot is decided here once and for all (shutter.py: the contract, else the author's own, else the default),
   before anything is timed or saved;
2. times a full-size frame, sets the time limit of a frame to the budget (or takes SAMPLES as given), and saves
   the file again: that file is what the farm renders;
3. renders the proof pictures the review looks at: the middle frame at full size with the samples and the time
   limit the farm will have, the first and last frame at half size, two more frames small for a strip that shows
   what moves; five 1:1 crops are cut out of the full-size middle frame. These are stills and are judged for
   detail, so they are rendered without motion blur even where the saved file has it (a blurred still of a shot that
   moves would lose against a sharp one of a shot that stands); `shutter.proofs` in the report says `off` then, and
   `as_file` where the file has none. The frame with its blur is rendered at the finish and on the farm, and once
   here, unseen and unsaved, to be timed: `farm_frame` in the report is what the farm's price starts from;
4. checks the contract (rule checks), lists what moves without Python, and counts what is visible and how much of
   the picture belongs to moving things (ID renders of the middle frame; a `must_see` part that frame does not
   show is looked for at the lock's other frames and in the windows of its targets, kit/presence.py:
   `must_see_over` in the report). A shot whose contract names a small
   camera (`camera_kind`, camlike.py) gets one more rule, `camera_kind_ok`: the saved file is filmed by it. A file
   with read-outs or driven lamps of kit/fitout/panels.py gets `panels_fresh_ok`: they are baked for this shot.
Everything goes to out/check/ ; out/check/check.json is written last.
Append --rules for the author's check. It writes only preview/rules.json, without saving or rendering.
It exits 1 on a failed rule or error. The render rules it could not measure are listed separately."""
import hashlib
import json
import os
import subprocess
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
import time
import traceback
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402
import idpass  # noqa: E402
import shutter  # noqa: E402
import reel  # noqa: E402  (a long take is proved at more places and priced from three frames: kit/reel.py)
import dark  # noqa: E402  (a still that is dark on purpose is not a failed render: kit/dark.py)
import presence  # noqa: E402  (`must_see` over the shot when the middle frame does not show a part)
from idpass import load, luma  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
OWNER = '--owner' in args
if OWNER:
    args.remove('--owner')
SID, BUDGET, RX, RY = args[0].upper(), float(args[1]), int(args[2]), int(args[3])
CHEAP = args[-1] == '--rules'
SIZE = args[4] if len(args) > 4 and args[4] != '--rules' and not args[4].isdigit() else 'medium'
GIVEN = int(args[-1]) if len(args) > 4 and args[-1].isdigit() else 0
FSTOP_FLOOR = dict(wide=2.8, medium=2.0, close=1.8).get(SIZE, 2.0)
OUT = Path(bpy.data.filepath).parent
CK = OUT / ('preview' if CHEAP else 'check')
CK.mkdir(exist_ok=True)
R = dict(shot=SID, size=SIZE, errors=[], rules={}, budget_s=BUDGET)
T0 = time.time()
BATCH = None


def guard(name):
    def deco(fn):
        def run(*a):
            try:
                return fn(*a)
            except Exception:
                R['rules']['check:' + name] = False
                R['errors'].append(name + ': ' + traceback.format_exc().strip().splitlines()[-1])
                traceback.print_exc()
        return run
    return deco


con = json.loads((OUT / 'contracts.json').read_text())
shot = [s for s in con['shots'] if str(s['id']).upper() == SID][0]
N = int(shot['frames'])
TAKE = reel.plan(N, con, SID)                       # None unless the contract makes this shot a long take
regs = json.loads((OUT / 'regions.json').read_text())
PKG = [str(r['id']).upper() for r in regs]
sc = bpy.context.scene
r, c = sc.render, sc.cycles
if not CHEAP:
    R['gpu'] = cuda_setup.enable_cuda(sc)
cam = sc.camera


def to_view(scene, camera, point):
    """Where a world point lands in the picture. A bent lens (camlike.py) has a projection of its own."""
    if camera.data.type == 'PANO' and camera.data.get('camlike_lens'):
        import camlike
        return camlike.to_view(scene, camera, point)
    return world_to_camera_view(scene, camera, point)


def seek(f):
    sc.frame_set(f)
    if not cam or sc.camera != cam:
        raise RuntimeError('camera changed at frame %d' % f)


def digest(path):
    with open(path, 'rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()

R['as_delivered'] = dict(frames=[sc.frame_start, sc.frame_end], fps=r.fps / r.fps_base,
                         resolution=[r.resolution_x, r.resolution_y, r.resolution_percentage], samples=c.samples,
                         camera=cam.name if cam else None, denoise=bool(c.use_denoising),
                         view_transform=sc.view_settings.view_transform, objects=len(sc.objects))
FIRST, MID, LAST = 1, (1 + N) // 2, N
sc.frame_start, sc.frame_end = 1, N
r.fps, r.fps_base = int(con.get('fps', 24)), 1.0
r.resolution_x, r.resolution_y, r.resolution_percentage = RX, RY, 100
r.compositor_device = 'CPU'
r.use_persistent_data = True
r.use_border = False
r.use_crop_to_border = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
if hasattr(c, 'denoising_use_gpu'):
    c.denoising_use_gpu = True
# The motion blur of the shot. Decided before the time test and the save, so that the estimate, the saved file, the
# finish and the farm all have it; the finish may not change it afterwards. (The proof stills are rendered without
# it, see proofs().) A rule that cannot be applied is an error of the lock, not a shot that goes on without it.
try:
    R['shutter'] = shutter.decide(sc, con, SID)
except Exception as exc:
    R['errors'].append('shutter: ' + str(exc)[-300:])
    traceback.print_exc()


# ---------------------------------------------------------------- sample count from a time test
@guard('timing')
def timing():
    if cam is None:
        raise RuntimeError('no camera')
    seek(MID)
    keep_limit, keep_adapt, keep_pers = c.time_limit, c.use_adaptive_sampling, r.use_persistent_data
    c.time_limit = 0

    def one(n):
        # The cost of n samples over the whole frame, in a fresh render session. With a kept session a change of
        # cycles.samples alone is not picked up (an add-on property does not tag the scene), which once made all
        # three renders of this test run at 4 samples.
        c.samples = n
        c.use_adaptive_sampling = False
        r.use_persistent_data = False
        sc.update_tag()
        t = time.time()
        bpy.ops.render.render(write_still=False)
        return time.time() - t
    warm = one(4)                 # first render also builds the scene on the GPU
    t1, t2 = one(16), one(48)
    c.use_adaptive_sampling, r.use_persistent_data = keep_adapt, keep_pers
    per = max((t2 - t1) / 32, 1e-3)
    fixed = max(t1 - 16 * per, 0.0)
    reach = int(max(BUDGET - fixed - 2, 0) / per)        # samples over the whole frame that fit in the budget
    n = GIVEN or 2048
    c.samples = n
    # A frame never costs more than the budget: sampling stops at the limit, and earlier wherever the scene's own
    # noise threshold is met.
    c.time_limit = max(BUDGET - fixed - 2, 5)
    sc.update_tag()
    R['timing'] = dict(first_render_s=round(warm, 1), s16=round(t1, 1), s48=round(t2, 1), per_sample_s=round(per, 4),
                       fixed_s=round(fixed, 1), samples=n, samples_within_budget=reach, time_limit_s=round(c.time_limit, 1),
                       est_frame_s=round(min(BUDGET, fixed + n * per), 1), time_limit_before=keep_limit,
                       motion_blur=bool(r.use_motion_blur))     # the test ran with the shutter the file is saved with
    R['rules']['time_ok'] = reach >= 64
    if TAKE and reel.check_clock(R['timing'], TAKE, OUT.parent, parallel=bool(os.environ.get('BOX_PROOF'))):
        sys.stdout.flush()
        os._exit(3)


@guard('save')
def save():
    seek(1)
    global sc, cam, r, c
    path = bpy.data.filepath
    if 'FINISHED' not in bpy.ops.wm.save_mainfile(compress=True):
        raise RuntimeError('save failed')
    R['blend_sha256'] = digest(path)
    # Render from the actual file that will be opened on the farm.
    bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
    sc = bpy.context.scene
    cam, r, c = sc.camera, sc.render, sc.cycles
    if not cam or cam.name != R['as_delivered']['camera']:
        raise RuntimeError('saved camera changed')
    if 'medium' in con:
        from medium import play
        R['medium'] = play.check(sc, con, SID)
    R['saved_mb'] = round(os.path.getsize(bpy.data.filepath) / 1e6, 1)


# ---------------------------------------------------------------- proof pictures
def picture_stats(p, seconds):
    y = luma(load(p))
    h, w = y.shape
    tiles = max(1, min(32, h, w))                   # (a picture smaller than a tile, the reduced proof of a small lock: one tile of its own size)
    ty = y[:h // tiles * tiles, :w // tiles * tiles].reshape(h // tiles, tiles, w // tiles, tiles).transpose(0, 2, 1, 3).reshape(h // tiles, w // tiles, -1)
    return dict(seconds=round(seconds, 1), size=[w, h], mean=float(y.mean()), std=float(y.std()), black=float((y < .02).mean()),
                white=float((y > .98).mean()), flat_tile_share=float((ty.std(axis=2) < .008).mean()))


@guard('proofs')
def proofs():
    R['proofs'] = {}
    judged = []
    third = [max(FIRST + 1, round(FIRST + (LAST - FIRST) / 3)), min(LAST - 1, round(FIRST + 2 * (LAST - FIRST) / 3))]
    limit = c.time_limit
    blur = bool(r.use_motion_blur)                  # the saved file keeps it; these stills are rendered without
    if isinstance(R.get('shutter'), dict):
        R['shutter']['proofs'] = 'off' if blur else 'as_file'
    small = TAKE['small'] if TAKE else third        # a long take: a small still at every place of its grid
    close = [(f, 100) for f in TAKE['more']] if TAKE else []      # a long take: a full still inside the window of each target that has one
    places = [(FIRST, 50), (MID, 100), (LAST, 50)] + [(f, 25) for f in small] + close
    measured = BATCH.check(places, TAKE, MID, blur) if BATCH else None
    r.use_motion_blur = False
    for f, pct in places:
        p = CK / reel.proof_name(f, pct)
        elapsed = measured[f, pct] if measured is not None else reel.still(sc, cam, f, pct, p, limit)
        st = picture_stats(p, elapsed)
        R['proofs'][p.name] = st
        if TAKE or pct >= 50:
            judged.append((f, p.name, st))
            if TAKE and dark.how(st) == 'dark':
                print('CHECK dark or flat proof', p.name, flush=True)
    c.time_limit = limit
    r.use_motion_blur = blur
    sc.update_tag()
    ok, note = dark.verdict(shot, judged)           # lit, a few bright things on black, or black where the plan says so (kit/dark.py)
    if note:
        R['dark'] = note
    R['rules']['not_black'] = ok
    R['mid_frame_s'] = R['proofs']['proof_f%03d.png' % MID]['seconds']
    r.resolution_percentage = 100
    seek(MID)
    mid = CK / ('proof_f%03d.png' % MID)
    size = min(960, RX, RY)
    centres = {'c': (.5, .5), 'l': (.2, .55), 'r': (.8, .55), 'b': (.5, .82)}
    try:
        v = to_view(sc, cam, Vector(shot['subject']))
        centres['s'] = (min(max(v.x, 0), 1), min(max(1 - v.y, 0), 1))
    except Exception:
        centres['s'] = (.5, .62)
    if abs(centres['s'][0] - .5) * RX < size * .4 and abs(centres['s'][1] - .5) * RY < size * .4:
        centres['s'] = (.5 + (.28 if centres['s'][0] <= .5 else -.28), centres['s'][1])   # too close to the centre crop
    for name, (cx, cy) in centres.items():
        x0 = int(min(max(cx * RX - size / 2, 0), RX - size))
        y0 = int(min(max(cy * RY - size / 2, 0), RY - size))
        idpass.crop_file(mid, CK / ('crop_%s.png' % name), [x0, y0, x0 + size, y0 + size])
        R['proofs']['crop_%s.png' % name] = dict(box=[x0, y0, x0 + size, y0 + size])
    idpass.scale_file(mid, CK / 'mid_small.jpg', min(1600, RX))
    if TAKE:                                        # a long take: its strip is the stills of the whole grid
        R['proofs']['strip.png'] = reel.sharp_strip(CK, TAKE, RX, RY, idpass.FFMPEG)
        return
    # the strip: four moments of the shot side by side, to see what moves
    q = max(2, RX // 4)
    ins = [CK / ('proof_f%03d.png' % FIRST), CK / ('small_f%03d.png' % third[0]), CK / ('small_f%03d.png' % third[1]), CK / ('proof_f%03d.png' % LAST)]
    cmd = [idpass.FFMPEG, '-y', '-loglevel', 'error']
    for p in ins:
        cmd += ['-i', str(p)]
    flt = ''.join('[%d]scale=%d:-2:flags=lanczos[s%d];' % (i, q, i) for i in range(4)) + '[s0][s1]hstack[t];[s2][s3]hstack[b];[t][b]vstack'
    p = subprocess.run(cmd + ['-filter_complex', flt, '-frames:v', '1', str(CK / 'strip.png')], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError('strip: ' + p.stderr[-300:])
    R['proofs']['strip.png'] = dict(frames=[FIRST, third[0], third[1], LAST])


# ---------------------------------------------------------------- the frame as the farm renders it, timed
def farm_frame():
    """What the middle frame costs as the farm will render it. Where the stills were rendered without the motion blur
    of the file their time leaves the blur out, so the frame is rendered once more with it: only to be timed, nothing
    is written and nobody is shown it. It is no rule of the lock: a check that is short of time, or where this render
    fails, goes on without the number (the farm is then priced from the still, as a floor)."""
    try:
        if (R.get('shutter') or {}).get('proofs') != 'off':
            R['farm_frame'] = dict(seconds=R.get('mid_frame_s'), by='still')      # the still was rendered as the file is saved
        elif BATCH and MID in BATCH.timed:
            R['farm_frame'] = dict(seconds=round(BATCH.timed[MID], 2), by='frame')
        elif time.time() - T0 > 2 * BUDGET + 180:   # a lock has three budgets and eight minutes with its build: one budget is kept for this
            R['farm_frame'] = dict(seconds=None, by='no time')
        elif not r.use_motion_blur:                 # the stills did not end as they should: this would not be the farm's frame
            R['farm_frame'] = dict(seconds=None, by='failed')
        else:
            elapsed = BATCH.timing(MID) if BATCH else reel.timed_frame(sc, cam, MID)
            R['farm_frame'] = dict(seconds=round(elapsed, 2), by='frame') if elapsed is not None else dict(seconds=None, by='failed')
    except Exception as e:
        R['farm_frame'] = dict(seconds=None, by='failed', why=repr(e)[:200])


# ---------------------------------------------------------------- the contract
@guard('rules')
def rules():
    d = R['as_delivered']
    R['rules']['frames_ok'] = d['frames'] == [1, N]
    R['rules']['fps_ok'] = abs(d['fps'] - con.get('fps', 24)) < 1e-3
    R['rules']['resolution_ok'] = d['resolution'][:2] == list(con.get('resolution', [3840, 2160]))
    R['rules']['camera_ok'] = cam is not None
    if cam is None:
        return
    zone = shot.get('camera_zone')
    subj = shot.get('subject')
    lens0 = shot.get('lens_mm')
    path = []
    zone_ok = subj_ok = lens_ok = True
    for f in reel.camera_frames(N, con, SID):     # a long take: at every place of its grid; a build reports the camera's path at these same frames
        seek(f)
        loc = cam.matrix_world.translation
        e = dict(frame=f, location=[round(x, 3) for x in loc], lens=round(cam.data.lens, 2))
        if shot.get('camera_kind'):
            import camlike
            cd = cam.data
            e['projection'] = [cd.type, cd.panorama_type, cd.fisheye_fov, cd.sensor_fit, cd.sensor_width, cd.sensor_height,
                               cd.shift_x, cd.shift_y] + [getattr(cd, 'fisheye_polynomial_k%d' % i) for i in range(5)]
            e['readout'] = [sc.cycles.rolling_shutter_type, sc.cycles.rolling_shutter_duration]
            e['equivalent_mm'] = cd.lens * 36 / camlike._frame_mm(cd, sc.render)[0]
        if zone:
            lo, hi = zone
            e['in_zone'] = all(min(lo[i], hi[i]) - .3 <= loc[i] <= max(lo[i], hi[i]) + .3 for i in range(3))
            zone_ok = zone_ok and e['in_zone']
        if subj:
            v = to_view(sc, cam, Vector(subj))
            e['subject_ndc'] = [round(v.x, 3), round(1 - v.y, 3), round(v.z, 2)]
            subj_ok = subj_ok and v.z > 0 and .03 <= v.x <= .97 and .03 <= v.y <= .97
        if lens0:
            lens_ok = lens_ok and abs(e.get('equivalent_mm', cam.data.lens) - lens0) <= .3 * lens0 + 1e-6
        path.append(e)
    R['camera_path'] = path
    R['camera_travel_m'] = round((Vector(path[0]['location']) - Vector(path[-1]['location'])).length, 3)
    R['dof'] = dict(use=bool(cam.data.dof.use_dof), fstop=round(cam.data.dof.aperture_fstop, 2),
                    focus=round(cam.data.dof.focus_distance, 2))
    R['rules']['dof_ok'] = (not cam.data.dof.use_dof) or cam.data.dof.aperture_fstop >= FSTOP_FLOOR - 1e-6
    R['fstop_floor'] = FSTOP_FLOOR
    R['rules']['camera_zone_ok'] = zone_ok
    R['rules']['subject_in_frame_ok'] = subj_ok
    R['rules']['lens_ok'] = lens_ok
    # things that move without Python (the camera does not count)
    if 'medium' in con:
        seek(MID)  # The live member of a keyed mesh sequence must be the one in the visibility sample.
    names, kinds = idpass.moving(sc, cam, TAKE['grid'] if TAKE else [FIRST, MID, LAST], medium='medium' in con)
    MOVING.update(names)
    scripted = 0
    blocks = list(bpy.data.objects) + list(bpy.data.materials) + list(bpy.data.node_groups) + list(bpy.data.lights) + list(bpy.data.worlds)
    for b_ in blocks:
        ad = getattr(b_, 'animation_data', None)
        for dr in (ad.drivers if ad else []):
            if dr.driver.type == 'SCRIPTED' and not dr.driver.is_simple_expression:
                scripted += 1
    R['moving'] = dict(kinds, things=len(names), volumes=sum(1 for n in names if idpass.volume_only(bpy.data.objects[n]) or bpy.data.objects[n].type == 'VOLUME'))
    R['moving_things'] = len(names)
    R['python_drivers'] = scripted
    R['rules']['something_moves_ok'] = len(names) > 0
    R['rules']['no_python_drivers_ok'] = scripted == 0
    R['lights'] = sum(o.type == 'LIGHT' and not o.hide_render for o in sc.objects)
    R['shot_objects'] = sum(o.name.upper().startswith(SID + '_') for o in sc.objects)


@guard('panels')
def panels_fresh():
    """Read-outs and driven lamps of kit/fitout/panels.py are baked for a time, and their notes in the file say for
    which. Nothing can bake them again here (scripts are off), so a saved file in which one of them does not fit this
    shot fails the rule `panels_fresh_ok`: other frames a second, another shutter than the one decided above, frames
    or handles its data does not reach, another place on the scene's clock."""
    from fitout import panels
    handle = shot.get('handle')
    if handle is None:
        handle = (con.get('data') or {}).get('handle') or 0
    before = sum(int(s['frames']) for s in con['shots'][:con['shots'].index(shot)])
    bad = panels.stale(sc, handle=int(handle), frames_before=before)
    bad += [x for x in str(sc.get('pn_stale') or '').split('\n') if x and x not in bad]      # what the build's last save could not put right
    R['panels'] = dict(stale=bad[:40])
    R['rules']['panels_fresh_ok'] = not bad


@guard('camera_kind')
def camera_kind():
    """A shot whose contract names a small camera (`camera_kind`): the saved file must be filmed by it."""
    import camlike
    R['camera_kind'] = camlike.check(sc, cam, shot)
    R['rules']['camera_kind_ok'] = R['camera_kind']['ok'] is True


# ---------------------------------------------------------------- what is visible (ID renders)
MOVING = set()


@guard('visible')
def visible():
    names = ['other'] + PKG + ['shot']

    def package(o):
        u = o.name.upper()
        if u.startswith(SID + '_'):
            return len(names) - 1
        for i, k in enumerate(PKG, 1):
            if u.startswith(k + '_'):
                return i
        return 0
    volumes = {}
    if 'medium' in con:
        from medium import visibility
        seek(MID)
        volumes = visibility.packages(sc, CK, package, MOVING)
    idpass.prepare(sc, medium='medium' in con)
    seek(MID)
    panes = presence.clear_things(sc, idpass)
    res, labels = idpass.count(sc, CK / 'id.exr', names, package, RX, RY)
    for i, k in enumerate(names):
        if i in volumes:
            visibility.include(res['by_package'][k], labels == i, volumes[i])
    R['visible'] = res
    if OWNER:                                       # Which packages were in each crop the reviewer saw?
        res['crops'] = {}
        for file, proof in R['proofs'].items():
            if file.startswith('crop_'):
                x, y, right, bottom = proof['box']
                pixels = labels[y:bottom, x:right]
                counts = np.bincount(pixels[pixels >= 0])
                res['crops'][file] = {names[i]: int(n) for i, n in enumerate(counts) if n}
    need = [str(k).upper() for k in shot.get('must_see', [])]
    # a clear pane the view passes through counts as seen (idpass.count: `clear_share`); without one this is the pixel share
    seen = {k: max(res['by_package'].get(k, {}).get(s, 0.0) for s in ('pixel_share', 'clear_share')) for k in need}
    # a part the middle frame does not show is looked for over the shot before the rule fails (kit/presence.py)
    seen, over = presence.over_shot(seen, MID, lambda miss: presence.frames(TAKE['grid'] if TAKE else (FIRST, MID, LAST), shot, miss, N),
                                    presence.again(panes, seek, lambda: idpass.count(sc, CK / 'id.exr', names, package, RX, RY)[0], need))
    if over:
        R['must_see_over'] = over
        seek(MID)
    R['must_see'] = seen
    R['rules']['must_see_ok'] = all(v >= .001 for v in seen.values())
    # how much of the picture belongs to things that move
    mv, mmap = idpass.count(sc, CK / 'id2.exr', ['still', 'moving'], lambda o: 1 if o.name in MOVING else 0, RX, RY)
    moving = mmap == 1
    if 'moving' in volumes:
        visibility.include(R['moving'], moving, volumes['moving'])
    share = R['moving']['pixel_share'] = float(moving.mean())
    R['moving']['pieces_ge_64px'] = mv['by_package']['moving']['pieces_ge_64px']
    R['rules']['motion_ok'] = R['moving']['things'] >= 3 and (share >= .003 or ('moving' not in volumes and R['moving']['volumes'] > 0))


# A measurement which raises before assigning its verdict has not passed.
for rule in ('time_ok','not_black','frames_ok','fps_ok','resolution_ok','camera_ok','dof_ok','camera_zone_ok',
             'subject_in_frame_ok','lens_ok','something_moves_ok','no_python_drivers_ok','must_see_ok','motion_ok'):
    R['rules'][rule] = False
if os.environ.get('BOX_PROOF') and not CHEAP:      # --rules renders nothing: it has no work for the queue
    import lockqueue
    lockqueue.before(OUT, sc, R, TAKE)
if not CHEAP:
    timing()
    save()
if con.get('asset_ledger') and not CHEAP:          # the ledger is part of the lock's record of the saved file; --rules saves nothing
    import assetuse
    R['asset_ledger'] = assetuse.scan()
if os.environ.get('BOX_PROOF') and not CHEAP:
    if R['errors']:
        raise RuntimeError('cannot start the proof queue: ' + str(R['errors']))
    BATCH = lockqueue.Controller(OUT, SID, R)
if sc.get('pn_stale') or any('pn' in o.keys() for o in bpy.data.objects):      # the file has things of kit/fitout/panels.py (no other file gets this rule)
    R['rules']['panels_fresh_ok'] = False
    panels_fresh()
if not CHEAP:
    proofs()
    farm_frame()
if TAKE and not CHEAP:
    reel.time_take(R, TAKE, sc, cam, BATCH.timed if BATCH else None)  # the first, middle and last frame as the farm renders them: the price of a long take
    reel.walk(R, TAKE, sc, con, SID, batch=BATCH)  # every frame once without a render: a pop or a freeze between the reel's pictures
# Cycles drops a material that is too big for it, renders it black and still says FINISHED. Where aged materials
# of the optional library kit/fitout/wear.py are in the file, ask Cycles itself (wear.too_big) and refuse the
# shot by name. A file without them is not touched; a kit without the library has nothing to ask.
if not CHEAP and any(g.get('wear_v') for g in bpy.data.node_groups):
    try:
        from fitout import wear
    except ImportError:
        wear = None
    try:
        for name in (wear.too_big() if wear is not None else ()):
            R['errors'].append('material %r is too big for Cycles and renders black (out of SVM stack space): take an '
                               'effect off it in the build; wear.too_big() names such materials' % name)
    except Exception as exc:
        R['errors'].append('wear.too_big could not check the materials: ' + str(exc)[-300:])
rules()
if con.get('data'):  # a data-led scene: the saved file is held to the data (kit/channels.py); a lock that fails one of the three is no candidate
    import channels  # noqa: E402
    R['rules'].update(dict.fromkeys(channels.RULES, False))
    guard('data')(lambda: R.update(data=channels.lock(con, SID, OUT / 'data', R['rules'])))()
if shot.get('camera_kind'):
    R['rules']['camera_kind_ok'] = False
    camera_kind()
if CHEAP:
    R['unmeasured'] = ['time_ok', 'not_black', 'must_see_ok', 'motion_ok']
    for key in R['unmeasured']:
        del R['rules'][key]
else:
    visible()        # changes render settings: nothing is saved after this point
R['rules_failed'] = sorted(k for k, v in R['rules'].items() if v is not True)
if BATCH:
    lockqueue.after(R, con.get('data'))
    if TAKE and not R['errors']:
        BATCH.save()
    else:
        BATCH.close()
if CHEAP:
    (CK / 'rules.json').write_text(json.dumps(R, indent=1))
    print('RULES', SID, 'failed', R['rules_failed'], 'errors', R['errors'], 'unmeasured', R['unmeasured'], flush=True)
    os._exit(1 if R['errors'] or R['rules_failed'] else 0)
(CK / 'check.json').write_text(json.dumps(R, indent=1))
if BATCH and TAKE and not R['errors']:
    BATCH.review()
print('CHECK DONE', SID, 'failed rules', R['rules_failed'], 'errors', R['errors'], flush=True)
os._exit(1 if R['errors'] else 0)
