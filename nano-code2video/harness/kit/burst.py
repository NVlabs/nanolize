# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A burst of consecutive frames of one locked version of a shot, as the farm will render it, and what moves in it.

  blender -b --disable-autoexec src/scene_s2.blend -t 8 -P ~/kit/burst.py -- S2 RES_X RES_Y [FRAMES] [PERCENT]

The file is the one a lock saved (kit/shotcheck.py): frame range, camera, samples, time limit and motion blur are
the farm's. Nothing is saved. FRAMES consecutive frames around the middle of the shot (default 9) are rendered at
PERCENT of the frame size (default 50), each with the share of the frame's time limit that gives it the same samples
per pixel, and with the motion blur of the file: this is the movement a viewer will see. Then kit/motionview.py
measures the shift of every region between consecutive frames and writes
  out/check/burst_fNNN.png   the frames
  out/check/motion.png       the view (difference pictures of consecutive frames, and the chart of the tremble)
  out/check/motion.json      the numbers, in pixels of the full frame
Before that, and without a render, kit/track.py follows a point of the scene in each region over EVERY frame of the
shot (out/check/track.json): a burst cannot tell the irregular tremble of air from a vibration of one fixed
frequency, the whole shot can. Its numbers (`whole` in motion.json, with one sentence: `whole.line`) and its chart
(the lowest band of motion.png) go to the same judges. If it fails, the burst stands alone and motion.json says so.
A burst is asked for where a revision is compared with the delivered version and its note is about movement
(revise.py). It decides nothing."""
import json
import os
import sys
import time
import traceback
from pathlib import Path

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True

import bpy

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402
import motionview  # noqa: E402
import track as tracker  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
SID, RX, RY = args[0].upper(), int(args[1]), int(args[2])
K = int(args[3]) if len(args) > 3 else 9
PCT = int(args[4]) if len(args) > 4 else 50
OUT = Path.home() / 'work' / 'out'
CK = OUT / 'check'
CK.mkdir(parents=True, exist_ok=True)
rc = 1
try:
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    cuda_setup.enable_cuda(sc)
    n = int(sc.frame_end)
    k = max(4, min(K, n))
    first = max(1, min(n - k + 1, (1 + n) // 2 - k // 2))
    r.resolution_x, r.resolution_y, r.resolution_percentage = RX, RY, PCT
    r.use_border = False
    r.use_persistent_data = True
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 15
    limit = c.time_limit
    c.time_limit = max(limit * (PCT / 100.0) ** 2, 8) if limit else 30      # a file no lock has timed (a session's own): half a minute a frame at most
    cam, paths, t0 = sc.camera, [], time.time()
    for f in range(first, first + k):
        sc.frame_set(f)
        if not cam or sc.camera != cam:
            raise RuntimeError('camera changed at frame %d' % f)
        p = CK / ('burst_f%03d.png' % f)
        r.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    render_s, trk, why = round(time.time() - t0, 1), None, None
    try:                                            # the whole shot, from the scene itself: no render
        trk = tracker.track(sc)
        trk['shot'] = SID
        (CK / 'track.json').write_text(json.dumps(trk))
    except Exception:
        why = traceback.format_exc()[-300:]
        print('TRACK FAILED', why, flush=True)
    m = motionview.make(paths, CK / 'motion.png', CK / 'motion.tmp.json', RX, fps=r.fps / r.fps_base, first=first, track=trk)
    if why:
        m['whole_error'] = why
    m.update(shot=SID, percent=PCT, blur=bool(r.use_motion_blur), render_s=render_s, frame_time_limit_s=c.time_limit)
    if r.use_motion_blur:
        m['shutter'] = round(float(r.motion_blur_shutter), 3)
    (CK / 'motion.tmp.json').unlink()
    (CK / 'motion.json').write_text(json.dumps(m, indent=1))
    print('BURST DONE', SID, 'frames', first, first + k - 1, 'most', m.get('most'), 'least', m.get('least'), flush=True)
    print('WHOLE SHOT', SID + ':', (m.get('whole') or {}).get('line') or 'not measured', flush=True)
    rc = 0
except Exception:
    traceback.print_exc()
os._exit(rc)
