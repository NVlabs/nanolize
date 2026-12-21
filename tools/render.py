"""Renders frames of one locked shot file the way the production's render farm did.

    blender -b --factory-startup -t 12 -P tools/render.py -- --shot S1 [--frames 1-120] [--out frames]
            [--blend scene/scene_s1.blend] [--fixed-samples N] [--force]

One Blender process on one GPU (choose it with CUDA_VISIBLE_DEVICES). The shot's saved file is opened with Python
in the file switched off and every frame is rendered with the file's own settings: 3840 x 2160, Cycles on CUDA,
up to 2,048 samples, stopped by the frame's time limit or earlier by the scene's noise threshold, denoised.
A frame is written as OUT/<id>.png with id = (number of the shot) * 1000 + frame, and OUT/<id>.json is written
last and means "done": frames that have it are skipped, so the command can be run again or split over GPUs with
--frames. A frame that is not finite, black or flat is refused, as on the farm.

--fixed-samples N  renders exactly N samples per pixel with no time limit and no noise threshold. This is not what
                   the farm did; it makes the picture independent of how fast the GPU is.
--match DIR        after each frame, compares its record with the film's record of that frame (DIR/<id>.json: the
                   mean and the spread of its brightness). At the first frame that is not the film's frame the
                   process ends with code 4, so that the caller can start the session again (VERIFIED.md, 4)."""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'kit'))
import cuda_setup  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('--shot', required=True)
p.add_argument('--frames', default=None, help='A-B, or a list like 1,60,120; default: the whole shot')
p.add_argument('--out', type=Path, default=ROOT / 'frames')
p.add_argument('--blend', type=Path, default=None)
p.add_argument('--fixed-samples', type=int, default=0)
p.add_argument('--force', action='store_true', help='render frames again that are already there')
p.add_argument('--match', type=Path, default=None, help='folder with the film\'s frame records')
A = p.parse_args(sys.argv[sys.argv.index('--') + 1:])

SID = A.shot.upper()
con = json.loads((ROOT / 'scene' / 'contracts.json').read_text())
ids = [str(s['id']).upper() for s in con['shots']]
GROUP = ids.index(SID) + 1
N = int(con['shots'][GROUP - 1]['frames'])
BLEND = A.blend or ROOT / 'scene' / ('scene_%s.blend' % SID.lower())
MIN_MEAN, MIN_STD = 0.004, 0.002       # a frame darker or flatter than this is refused (fractions of full scale)
# --match: two renders of one frame that agree to the renderer's noise floor differ by less than 5e-6 in the spread
# and 1e-4 in the mean of their brightness; renders that do not agree differ by 9e-5 or more in the spread.
SAME_STD, SAME_MEAN = 3e-5, 2e-4


def film_frame(fid, s):
    """None when the frame agrees with the film's record of it (or there is no record), else what differs."""
    ref = A.match / ('%04d.json' % fid) if A.match else None
    if not ref or not ref.exists():
        return None
    r = json.loads(ref.read_text())
    if abs(s['std'] - r['std']) < SAME_STD and abs(s['mean'] - r['mean']) < SAME_MEAN:
        return None
    return 'spread %.6f (film %.6f), mean %.6f (film %.6f)' % (s['std'], r['std'], s['mean'], r['mean'])


def frame_list():
    if not A.frames:
        return list(range(1, N + 1))
    out = []
    for part in A.frames.split(','):
        if '-' in part:
            a, b = part.split('-')
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return [f for f in out if 1 <= f <= N]


def log(*a):
    print(time.strftime('%H:%M:%S'), 'RENDER', SID, *a, flush=True)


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
    return dict(mean=float(y.mean()), std=float(y.std()), finite=bool(np.isfinite(y).all()), size=[w, h])


A.out.mkdir(parents=True, exist_ok=True)
t = time.time()
bpy.ops.wm.open_mainfile(filepath=str(BLEND), use_scripts=False)
sc = bpy.context.scene
dev = cuda_setup.enable_cuda(sc)
r, c = sc.render, sc.cycles
r.compositor_device = 'CPU'
r.use_persistent_data = True
r.use_border = False
r.resolution_percentage = 100
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
r.use_file_extension = True
if A.fixed_samples:
    c.samples, c.time_limit, c.use_adaptive_sampling = A.fixed_samples, 0, False
    sc.update_tag()
log('opened', BLEND.name, 'in %.1fs' % (time.time() - t), 'devices', dev, 'samples', c.samples,
    'time limit %.1f s' % c.time_limit, 'noise threshold', round(c.adaptive_threshold, 4) if c.use_adaptive_sampling else None,
    'res', r.resolution_x, r.resolution_y)

rc = 0
for f in frame_list():
    fid = GROUP * 1000 + f
    png, done = A.out / ('%04d.png' % fid), A.out / ('%04d.json' % fid)
    if done.exists() and png.exists() and not A.force:
        continue
    tmp = A.out / ('.%04d.%d.png' % (fid, os.getpid()))
    t0 = time.time()
    sc.frame_set(f)
    r.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    secs = time.time() - t0
    s = stats(tmp)
    bad = None
    if not s['finite']:
        bad = 'not finite'
    elif s['mean'] < MIN_MEAN:
        bad = 'black (mean %.5f)' % s['mean']
    elif s['std'] < MIN_STD:
        bad = 'flat (std %.5f)' % s['std']
    if bad:
        tmp.unlink(missing_ok=True)
        log('frame', fid, 'refused:', bad)
        rc = 3
        break
    os.replace(tmp, png)
    done.write_text(json.dumps(dict(frame=fid, shot=SID, f=f, render_s=secs, mean=s['mean'], std=s['std'])))
    log('frame', fid, 'in %.1fs' % secs, 'mean %.4f' % s['mean'])
    other = film_frame(fid, s)
    if other:
        log('frame', fid, 'is not the film\'s frame:', other)
        rc = 4
        break
log('exit', rc)
sys.stdout.flush()
os._exit(rc)
