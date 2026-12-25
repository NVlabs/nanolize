# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Three moments of one shot, small, from the saved set: used to see what moves.

  blender -b --disable-autoexec out/scene_s2.blend -t 8 -P ~/kit/strip.py -- S2 [WIDTH=960] [SAMPLES=48] [SECONDS=20] [FRAME]

Runs on the saved set (no shot package). Writes into out/strips/:
  S2_1.png S2_2.png S2_3.png   the first, the middle and the last frame of the shot, WIDTH wide
  S2.json                      how much the picture changes between them (mean absolute difference, 0..1, and the
                               share of pixels that change by more than 0.04), and how many objects are animated
Join the three with:  ffmpeg -i S2_1.png -i S2_2.png -i S2_3.png -filter_complex hstack=3 S2.jpg
With FRAME, show three consecutive frames around it (a two-frame shot repeats its last frame).
"""
import json
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
SID = args[0].upper()
WIDTH = int(args[1]) if len(args) > 1 else 960
SAMPLES = int(args[2]) if len(args) > 2 else 48
SECONDS = float(args[3]) if len(args) > 3 else 20.0
OUT = Path(bpy.data.filepath).parent
D = OUT / 'strips'
D.mkdir(exist_ok=True)
con = json.loads((OUT / 'contracts.json').read_text())
shot = [s for s in con['shots'] if str(s['id']).upper() == SID][0]
N = int(shot['frames'])
sc = bpy.context.scene
r, c = sc.render, sc.cycles
R = dict(shot=SID, frames=[1, (1 + N) // 2, N], gpu=cuda_setup.enable_cuda(sc))
if len(args) > 4:
    frame = int(args[4])
    if N < 2 or not 1 <= frame <= N:
        raise ValueError('no consecutive frames at %d of %s' % (frame, SID))
    first = max(1, min(frame - 1, N - 2))
    R['frames'] = [first, first + 1, min(N, first + 2)]
cam = bpy.data.objects.get('CAM_' + SID)
if (not cam or sc.camera != cam or (sc.frame_start,sc.frame_end) != (1,N)
        or Path(bpy.data.filepath).name != 'scene_%s.blend' % SID.lower()):
    raise RuntimeError('wrong saved setup for ' + SID)
r.resolution_x, r.resolution_y, r.resolution_percentage = WIDTH, round(WIDTH * r.resolution_y / r.resolution_x), 100
r.compositor_device = 'CPU'
r.use_border = False
r.use_motion_blur = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
c.samples = min(c.samples, SAMPLES)
c.time_limit = SECONDS
t0 = time.time()
pics = []
for k, f in enumerate(R['frames'], 1):
    sc.frame_set(f)
    if sc.camera != cam:
        raise RuntimeError('active camera changed in ' + SID)
    p = D / ('%s_%d.png' % (SID, k))
    r.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    pics.append(p)
R['seconds'] = round(time.time() - t0, 1)


def pixels(p):
    im = bpy.data.images.load(str(p))
    a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(-1, 4)[:, :3]


try:
    a, b, d = pixels(pics[0]), pixels(pics[1]), pixels(pics[2])
    diff = (np.abs(a - b).mean(axis=1) + np.abs(b - d).mean(axis=1)) / 2
    R['change_mean'] = round(float(diff.mean()), 5)
    R['change_share'] = round(float((diff > .04).mean()), 4)
except Exception as e:
    raise RuntimeError('strip statistics failed') from e


def animated(o):
    for owner in (o, o.data, getattr(o.data, 'shape_keys', None) if o.data else None):
        ad = getattr(owner, 'animation_data', None) if owner else None
        if ad and (ad.action or ad.drivers):
            return True
    return False


R['animated_objects'] = sum(1 for o in bpy.data.objects if o.name != cam.name and animated(o))
R['actions'] = len(bpy.data.actions)
R['python_drivers'] = sum(1 for o in bpy.data.objects if o.animation_data
                          for d in o.animation_data.drivers if d.driver.type == 'SCRIPTED' and not d.driver.is_simple_expression)
(D / (SID + '.json')).write_text(json.dumps(R, indent=1))
print('STRIP', SID, json.dumps(R))
