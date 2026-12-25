# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Farm worker of the pilot: one Blender process on one GPU that pulls chunks of frames from the queue.

  blender -b --factory-startup -t 12 -P node/pworker.py -- --farm DIR --wid ID --deadline EPOCH

FARM/plan.json lists the shots: {"groups": [{"sid": "S1", "blend": PATH, "expect_s": seconds per frame}, ...]}.
A chunk is a list of frame ids; id = (group index + 1) * 1000 + frame number of the shot. The worker opens the
shot's saved file (Python in the file is not run), renders each frame with the file's own settings, checks the
picture and publishes it to FARM/out/ID.png; ID.json is written last and means "done".

A group with "handle": H also has extra frames before frame 1 and after the last (frame numbers 1-H .. 0 and
N+1 .. N+H, same id rule). They are for the cut of a film, wait in FARM/late/ and are rendered only when no frame of
a shot waits in this farm or in another farm of the pool. An extra frame is published only if the picture goes on
there as it does at that end of the shot (fq.handle_verdict); the first one that does not ends the shot's extra
frames, and that is written to FARM/handles/. Nothing about extra frames is a failure of this GPU or of the run.

Exit codes: 0 nothing left to do or time is up, 3 this GPU produced a rejected frame, 4 unexpected error."""
import argparse
import hashlib
import json
import os
import shutil
import socket
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
import time
import traceback
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'kit'))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import release
from fq import Queue, handle_verdict, MIN_MEAN, MIN_STD  # noqa: E402
import farmfit  # noqa: E402
import farmprice  # noqa: E402
import cuda_setup  # noqa: E402
import lookfarm  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('--farm', type=Path, required=True)
p.add_argument('--wid', required=True)
p.add_argument('--deadline', type=float, required=True)
p.add_argument('--idle', type=float, default=25, help='seconds without work before the process ends')
A = p.parse_args(sys.argv[sys.argv.index('--') + 1:])

NODE, GPU, JOB = socket.gethostname(), os.environ.get('CUDA_VISIBLE_DEVICES', '?'), os.environ.get('SLURM_JOB_ID', '0')
release.verify(A.farm.parent)
Q = Queue(A.farm, A.wid)
Q.lease = A.deadline                               # it claims only a chunk that fits the time this node has left (farmfit.py)
PLAN = json.loads((A.farm / 'plan.json').read_text())
if PLAN.get('kind') == 'proof':
    import lockqueue
    lockqueue.worker(A, PLAN)
    os._exit(0)
EARLY = PLAN.get('kind') == 'ahead'
if EARLY:
    import ahead
OWN = farmprice.own_handles(PLAN['groups'])       # per group: the pictures that are its extra frames and nobody else's
LOCAL = Path('/tmp/pworker')
LOCAL.mkdir(parents=True, exist_ok=True)
REC = open(A.farm / 'records' / f'{A.wid}.jsonl', 'a')
STATE = dict(group=None, frames=0)
LOOK = PLAN.get('look_after', False) if EARLY else lookfarm.worker_on(A.farm)


def log(*a):
    print(time.strftime('%H:%M:%S'), 'FARM', A.wid, *a, flush=True)


def record(**kw):
    kw.update(wid=A.wid, node=NODE, gpu=GPU, job=JOB)
    REC.write(json.dumps(kw) + '\n')
    REC.flush()


def stats(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = im.size
        buf = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(buf)
    finally:
        bpy.data.images.remove(im)
    a = buf.reshape(h, w, 4)[::-1, :, :3]
    y = a @ np.array([.2126, .7152, .0722], np.float32)
    th, tw = 18, 32
    t = y[:h // th * th, :w // tw * tw].reshape(th, h // th, tw, w // tw).mean(axis=(1, 3))
    return dict(mean=float(y.mean()), std=float(y.std()), black=float((y < .01).mean()), white=float((y > .99).mean()),
                finite=bool(np.isfinite(y).all()), size=[w, h], thumb=[round(float(v), 4) for v in t.ravel()])


def open_group(gi):
    g = PLAN['groups'][gi]
    t = time.time()
    if 'sha256' in g:
        with open(g['blend'], 'rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != g['sha256']:
                raise RuntimeError('farm file changed: ' + g['sid'])
    bpy.ops.wm.open_mainfile(filepath=g['blend'], use_scripts=False)
    sc = bpy.context.scene
    STATE.pop('medium', None)
    if sc.get('c2v_medium'):
        from medium import play
        STATE['medium'] = play.farm(sc, play.worker_store(A.farm.parent))
    dev = cuda_setup.enable_cuda(sc)
    r = sc.render
    r.compositor_device = 'CPU'
    r.use_persistent_data = True
    r.use_border = False
    r.resolution_percentage = 100
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 15
    r.use_file_extension = True
    if LOOK:                               # the scene's lens layer stays out of the render; farm/exr/SID.json says how the shot is shown
        # Preserve the saved exposure for the worker PNG only. The pass meters the linear EXR.
        STATE['preview'] = []
        if sc.get('c2v_camlike'):
            import camlike
            STATE['preview'] = camlike.keyed(sc)
        view = lookfarm.open_shot(sc, A.farm, g['sid'])
        if EARLY:
            data = (A.farm / 'exr' / (g['sid'] + '.json')).read_bytes()
            if json.loads(data) != view:
                raise RuntimeError('changed view for ' + g['sid'])
            STATE['view_sha256'] = hashlib.sha256(data).hexdigest()
        if not view['lens_nodes_removed']:
            STATE['preview'] = []
    STATE.update(camera=sc.camera, size=[r.resolution_x, r.resolution_y])
    STATE['group'] = gi
    log('opened', g['sid'], 'in %.1fs' % (time.time() - t), 'devices', dev, 'samples', sc.cycles.samples,
        'res', r.resolution_x, r.resolution_y)
    return time.time() - t


def fault(s, size, group, f):
    """Why a rendered picture is not accepted, or None. A frame the plan made black (`dark` of the shot's contract,
    which the farm's plan carries: qcsort.dark_plan; an extra frame beside the shot belongs to the passage that
    touches that end) is not taken for a failed render: it may be as dark and as flat as it is."""
    if s['size'] != size:
        return 'wrong size'
    if not s['finite']:
        return 'not finite'
    if any(a <= min(max(f, 1), group['length']) <= b for a, b in group.get('dark') or ()):
        return None
    if s['mean'] < MIN_MEAN:
        return 'black (mean %.5f)' % s['mean']
    if s['std'] < MIN_STD:
        return 'flat (std %.5f)' % s['std']
    return None


def render_frame(fid, load_s, gi=None, extra=None):
    """Render, check and publish one picture. Returns None, or why the picture was not accepted. gi: the group of the
    chunk (an extra frame before frame 1 has an id below its group's thousand). extra: for an extra frame, a dict with
    `edge` (the step between the two frames at that end of the shot), `inner` (thumbnail of the frame next to this
    one, towards the shot) and `thumbs` (where this frame's thumbnail goes)."""
    if gi is None:
        gi = fid // 1000 - 1
    f = fid - (gi + 1) * 1000
    sc = bpy.context.scene
    t0 = time.time()
    sc.frame_set(f)
    if STATE.get('medium'):
        from medium import play
        play.frame(STATE['medium'], f)
    if not sc.camera or sc.camera != STATE['camera']:
        raise RuntimeError('camera changed after frame_set')
    tmp = LOCAL / f'{fid:04d}.{A.wid}.png'
    tmp.unlink(missing_ok=True)
    sc.render.filepath = str(tmp)
    keys = STATE.get('preview')
    if keys:
        frames, stops = zip(*keys)
        exposure = sc.view_settings.exposure
        sc.view_settings.exposure = exposure + float(np.interp(f, frames, stops))
    try:
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError('frame not rendered')
    finally:
        if keys:
            sc.view_settings.exposure = exposure
    t1 = time.time()
    s = stats(tmp)
    bad = fault(s, STATE['size'], PLAN['groups'][gi], f)
    rec = dict(kind='frame', frame=fid, shot=PLAN['groups'][gi]['sid'], f=f, begin=t0, render_s=t1 - t0, load_s=load_s,
               samples=sc.cycles.samples, **s)
    if extra is not None:
        rec['handle'] = True
        if not bad:
            step = float(np.abs(np.array(s['thumb'], np.float32) - extra['inner']).mean())
            rec.update(step=step, edge=extra['edge'])
            bad = handle_verdict(extra['edge'], step)
            extra['thumbs'][f] = np.array(s['thumb'], np.float32)
        if bad:                                    # not shown, and nobody is blamed for it
            record(refused=bad, **rec)
            tmp.unlink(missing_ok=True)
            return bad
    if bad:
        record(rejected=bad, **rec)
        tmp.unlink(missing_ok=True)
        return bad
    if Q.published(fid):                       # another worker was faster (a copy of a slow chunk)
        record(published=False, **rec)
        tmp.unlink(missing_ok=True)
        return None
    release.verify(A.farm.parent)
    if LOOK:                               # the same render, scene-linear, published before the picture and its receipt
        if EARLY:
            rec['exr_bytes'], rec['exr_sha256'] = lookfarm.save_exr(sc, A.farm, fid, A.wid, LOCAL, digest=True)
            rec['view_sha256'] = STATE['view_sha256']
        else:
            rec['exr_bytes'] = lookfarm.save_exr(sc, A.farm, fid, A.wid, LOCAL)
    with tmp.open('rb') as fp:
        rec['sha256'] = hashlib.file_digest(fp, 'sha256').hexdigest()
    rec['blend_sha256'] = PLAN['groups'][gi].get('sha256')
    out = A.farm / 'out'
    shutil.copyfile(tmp, out / f'.{fid:04d}.{A.wid}.png')
    os.replace(out / f'.{fid:04d}.{A.wid}.png', out / f'{fid:04d}.png')
    tmp.unlink(missing_ok=True)
    rec.update(published=True, publish_at=time.time(), total_s=time.time() - t0 + load_s)
    # `begin` lets the scheduler tell which frames were begun together (the quick ones come back first: farmprice.cohort)
    keys = ('frame', 'shot', 'f', 'render_s', 'mean', 'std', 'size', 'sha256', 'blend_sha256', 'begin') + (('handle',) if extra is not None else ())
    if PLAN.get('time') and not LOOK:
        import camlike
        rec['camera_ev'] = camlike.camera_ev(sc)
        keys += ('camera_ev',)
    (out / f'.{fid:04d}.{A.wid}.json').write_text(json.dumps({k: rec[k] for k in keys}))
    os.replace(out / f'.{fid:04d}.{A.wid}.json', out / f'{fid:04d}.json')
    record(**rec)
    STATE['frames'] += 1
    return None


def ends_there(gi):
    """The shot's own two frames at each end are published: its extra frames can be judged against them."""
    g = PLAN['groups'][gi]
    n, base = int(g['frames']), (gi + 1) * 1000
    return bool(OWN[gi]) and n >= 2 and all(Q.published(base + f) for f in (1, 2, n - 1, n))


def pose(f):
    """Where everything stands at frame f: the place of every object and the lens of the camera."""
    sc = bpy.context.scene
    sc.frame_set(f)
    cam = sc.camera
    return (np.array([[v for row in o.matrix_world for v in row] for o in sc.objects], np.float64).reshape(-1, 16),
            float(cam.data.lens) if cam is not None and cam.type == 'CAMERA' else 0.0)


def moved(a, b):
    """How many objects stand elsewhere in pose b than in pose a (the lens counts as one)."""
    if a[0].shape != b[0].shape:
        return 1
    return (int((np.abs(a[0] - b[0]).max(axis=1) > 1e-6).sum()) if len(a[0]) else 0) + int(abs(a[1] - b[1]) > 1e-6)


def extra_frames(chunk, load_s):
    """The extra frames of one shot, from the shot outwards and the two ends in turn. Stops at the first frame
    that does not go on as the shot does (only as many extra frames count as are there on both sides), and gives
    the chunk back when frames of a shot wait again, here ('body') or in another farm ('elsewhere'), or when time
    runs short ('time'). Returns one of those words, or 'done'.

    A frame is first asked where things stand, which costs no render: when objects or the camera move at that end of
    the shot and nothing at all moves into the extra frame, the animation ends with the shot (its keys hold their
    last value) and the frame is not rendered ('held'). What moves in other ways (a material, a shape) is judged on
    the rendered picture (fq.handle_verdict)."""
    gi = chunk.group
    g = PLAN['groups'][gi]
    n, base, out = int(g['frames']), (gi + 1) * 1000, A.farm / 'out'
    thumbs, poses = {}, {}

    def at(f):
        if f not in poses:
            poses[f] = pose(f)
        return poses[f]
    moves = {-1: moved(at(2), at(1)), 1: moved(at(n - 1), at(n))}

    def thumb(f):
        if f not in thumbs:
            name = f'{base + f:04d}.png'                # with config `film_look`: the farm's own picture, not the finished one
            thumbs[f] = np.array(stats(lookfarm.farm_picture(A.farm, name) if LOOK else out / name)['thumb'], np.float32)
        return thumbs[f]
    edge = {-1: float(np.abs(thumb(1) - thumb(2)).mean()), 1: float(np.abs(thumb(n - 1) - thumb(n)).mean())}
    per_frame = chunk.expect_s / max(1, len(chunk.frames))
    why = None
    for fid in chunk.frames:
        f = fid - base
        side = -1 if f < 1 else 1
        if fid not in OWN[gi]:                     # not an extra frame of this shot (a chunk or a plan written by hand):
            log('picture', fid, 'is not an extra frame of', g['sid'], ': left out')    # it could be another shot's picture
            continue
        if Q.published(fid):
            continue
        back = ('time' if not farmfit.fits(per_frame, A.deadline, time.time()) else 'body' if Q.body_waiting()
                else 'elsewhere' if Q.waiting_elsewhere() else None)
        if back:
            Q.release(chunk)
            log('extra frames of', g['sid'], 'given back at frame', f, ':', back)
            return back
        if moves[side] and not moved(at(f - side), at(f)):
            bad = 'held'
            record(kind='handle', frame=fid, shot=g['sid'], f=f, handle=True, refused=bad, moves_at_end=moves[side])
        else:
            bad = render_frame(fid, load_s, gi, extra=dict(edge=edge[side], inner=thumb(f - side), thumbs=thumbs))
            load_s = 0.0
        if bad:
            why = '%s at frame %d' % (bad, f)
            break
    Q.finish(chunk)
    Q.handle_note(gi, sid=g['sid'], asked=int(g.get('handle') or 0), why=why, edge=edge, moves=moves)
    log('extra frames of', g['sid'], 'ended:', why or 'all there')
    return 'done'


def main():
    Q.requeue_own()
    idle_since = None
    while True:
        if time.time() > A.deadline:
            log('time is up'); return 0
        if EARLY and ahead.pause(Q, A.deadline):
            return 0
        release.verify(A.farm.parent)
        chunk = Q.claim(prefer_group=STATE['group'])
        if chunk is None:                          # no frame of a shot to take: the extra frames, if this is their turn
            chunk = Q.claim_late(prefer_group=STATE['group'], ready=ends_there)
        if chunk is None:
            if (A.farm / 'closed').exists():
                log('queue closed'); return 0
            if Q.nofit:                            # frames wait and no chunk fits the time this node has left (the queue
                log('not enough time left for any chunk that waits'); return 0     # asked farmfit.py); the node starts no worker for them
            idle_since = idle_since or time.time()
            if time.time() - idle_since > A.idle:
                log('nothing to do'); return 0
            time.sleep(3)
            continue
        idle_since = None
        load_s = 0.0
        if STATE['group'] != chunk.group:
            load_s = open_group(chunk.group)
        log('chunk', chunk.base, 'frames', chunk.frames[0], '-', chunk.frames[-1], 'copy' if chunk.dup else '')
        if chunk.late:
            try:
                how = extra_frames(chunk, load_s)
            except Exception as e:                 # extra frames cost no GPU its place and no run a frame
                traceback.print_exc()
                Q.finish(chunk)
                Q.handle_note(chunk.group, sid=PLAN['groups'][chunk.group]['sid'], asked=int(PLAN['groups'][chunk.group].get('handle') or 0),
                              why='error: ' + repr(e)[:200])
                how = 'done'
            if how in ('elsewhere', 'time'):       # another farm's frames wait, or this node ends: leave
                return 0
            continue
        per_frame = chunk.expect_s / max(1, len(chunk.frames))
        for fid in chunk.frames:
            if Q.published(fid):
                continue
            if EARLY and ahead.pause(Q, A.deadline):
                Q.release(chunk)
                return 0
            if not farmfit.fits(per_frame, A.deadline, time.time()):      # this node ends before the frame would: the frames
                Q.release(chunk)                                          # that are done stay, the rest goes back to the queue
                log('not enough time left for frame', fid, ':', chunk.base, 'given back'); return 0
            bad = render_frame(fid, load_s, chunk.group)
            load_s = 0.0
            if bad:
                Q.release(chunk)
                (A.farm / 'bad' / f'{NODE}-gpu{GPU}-{JOB}.json').write_text(json.dumps(dict(frame=fid, reason=bad, wid=A.wid)))
                log('frame', fid, 'rejected:', bad)
                return 3
        Q.finish(chunk)


try:
    rc = main()
except Exception:
    traceback.print_exc()
    rc = 4
log('exit', rc, 'frames', STATE['frames'])
REC.close()
sys.stdout.flush()
os._exit(rc)
