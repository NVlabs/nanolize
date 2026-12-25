# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proof pictures of a close shot, from its saved file (Python in the file is not run):

  blender -b --disable-autoexec out/hero.blend -t 8 -P ~/kit/herocheck.py -- BUDGET_SECONDS

Writes out/check/: hero_f060.png (3840 x 2160, time-limited), frame.jpg (the same, 1920 wide), crop_c.png and
crop_s.png (960 x 960 at 1:1: the centre of the frame, and the place half-way to the lower left), strip.png
(frames 1, 60 and 120 side by side, small), check.json."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import bpy


def seek(frame):
    camera = sc.camera
    sc.frame_set(frame)
    if not camera or sc.camera != camera:
        raise RuntimeError('camera changed at frame %d' % frame)

import numpy as np

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402
import idpass  # noqa: E402

BUDGET = float(sys.argv[sys.argv.index('--') + 1])
OUT = Path(bpy.data.filepath).parent
CK = OUT / 'check'
CK.mkdir(exist_ok=True)
sc = bpy.context.scene
r, c = sc.render, sc.cycles
R = dict(errors=[], gpu=cuda_setup.enable_cuda(sc), budget_s=BUDGET)
try:
    r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
    r.use_border = False
    r.compositor_device = 'CPU'
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGB', '8'
    c.samples, c.time_limit = 4096, BUDGET
    c.use_adaptive_sampling = True
    c.use_denoising = True
    if hasattr(c, 'denoising_use_gpu'):
        c.denoising_use_gpu = True
    sc.update_tag()
    seek(60)
    mid = CK / 'hero_f060.png'
    r.filepath = str(mid)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    R['mid_frame_s'] = round(time.time() - t, 1)
    y = idpass.luma(idpass.load(mid))
    R['picture'] = dict(mean=float(y.mean()), std=float(y.std()), black=float((y < .02).mean()), white=float((y > .98).mean()))
    R['not_black'] = bool(y.mean() > .02 and y.std() > .01)
    idpass.scale_file(mid, CK / 'frame.jpg', 1920)
    idpass.crop_file(mid, CK / 'crop_c.png', [1440, 600, 2400, 1560])
    idpass.crop_file(mid, CK / 'crop_s.png', [900, 1000, 1860, 1960])
    r.resolution_percentage = 25
    c.time_limit = 20
    sc.update_tag()
    small = []
    for f in (1, 60, 120):
        seek(f)
        p = CK / ('small_f%03d.png' % f)
        r.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        small.append(p)
    a, b = idpass.luma(idpass.load(small[0])), idpass.luma(idpass.load(small[2]))
    d = np.abs(a - b)
    R['change_first_to_last'] = dict(mean=float(d.mean()), share_of_pixels_changed=float((d > .03).mean()))
    cmd = ['/home/c2v/bin/ffmpeg', '-y', '-loglevel', 'error']
    for p in small:
        cmd += ['-i', str(p)]
    p = subprocess.run(cmd + ['-filter_complex', 'hstack=inputs=3', '-frames:v', '1', str(CK / 'strip.png')], capture_output=True, text=True)
    if p.returncode:
        R['errors'].append('strip: ' + p.stderr[-200:])
    try:
        names, kinds = idpass.moving(sc, sc.camera, [1, 40, 80, 120])
        R['moving'] = dict(kinds, things=len(names))
    except Exception as e:
        R['errors'].append('moving: ' + repr(e))
    R['totals'] = dict(objects=len(sc.objects), lights=sum(o.type == 'LIGHT' for o in sc.objects),
                       polygons=sum(len(o.data.polygons) for o in sc.objects if o.type == 'MESH' and o.data))
except Exception as e:
    import traceback
    R['errors'].append(traceback.format_exc()[-600:])
(CK / 'check.json').write_text(json.dumps(R, indent=1))
print('HEROCHECK DONE', R.get('mid_frame_s'), R['errors'], flush=True)
os._exit(1 if R['errors'] else 0)
