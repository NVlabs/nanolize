# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Render one frame of a locked shot file with other sampling and denoise settings, as the farm would render it.

    blender -b --disable-autoexec SHOT.blend -P dnexp_job.py -- '{"time_x": 4, "denoise": false}' OUTDIR NAME '{"crop_c.png": [x0, y0, x1, y1]}'

time_x     factor on the file's time limit per frame (0: no time limit, the file's sample count or noise threshold ends it)
denoise    true or false (absent: as the file has it)
adapt      the noise threshold of adaptive sampling (absent: as the file has it); adaptive: false gives every pixel
           the file's full sample count
prefilter  NONE, FAST or ACCURATE; quality: HIGH, BALANCED or FAST (denoiser settings; absent: as the file has them)
frame      the frame to render (absent: the middle of the file's range)
Writes OUTDIR/NAME.png, NAME_small.jpg, NAME_crop_*.png and NAME.json (settings before and after, seconds)."""
import json
import sys
import time
from pathlib import Path

import bpy


def seek(frame):
    camera = sc.camera
    sc.frame_set(frame)
    if not camera or sc.camera != camera:
        raise RuntimeError('camera changed at frame %d' % frame)


sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402
import idpass  # noqa: E402

a = sys.argv[sys.argv.index('--') + 1:]
SPEC, OUT, NAME = json.loads(a[0]), Path(a[1]), a[2]
BOXES = json.loads(a[3]) if len(a) > 3 else {}
sc = bpy.context.scene
c, r = sc.cycles, sc.render
KEYS = ('samples', 'time_limit', 'use_adaptive_sampling', 'adaptive_threshold', 'adaptive_min_samples', 'use_denoising',
        'denoiser', 'denoising_input_passes', 'denoising_prefilter', 'denoising_quality', 'denoising_use_gpu', 'use_auto_tile')


def settings():
    out = {}
    for k in KEYS:
        if hasattr(c, k):
            v = getattr(c, k)
            out[k] = v if isinstance(v, (int, float, bool, str)) else str(v)
    return out


rep = dict(spec=SPEC, name=NAME, before=settings(), errors=[], blender=bpy.app.version_string,
           motion_blur=bool(r.use_motion_blur), compositor=bool(sc.use_nodes))
if 'time_x' in SPEC:
    c.time_limit = float(c.time_limit) * float(SPEC['time_x'])
if 'denoise' in SPEC:
    c.use_denoising = bool(SPEC['denoise'])
if 'adaptive' in SPEC:
    c.use_adaptive_sampling = bool(SPEC['adaptive'])
if 'adapt' in SPEC:
    c.adaptive_threshold = float(SPEC['adapt'])
for k, prop in (('prefilter', 'denoising_prefilter'), ('quality', 'denoising_quality')):
    if k in SPEC and hasattr(c, prop):
        try:
            setattr(c, prop, SPEC[k])
        except Exception as e:
            rep['errors'].append('%s: %r' % (k, e))
rep['gpu'] = cuda_setup.enable_cuda(sc)
if hasattr(c, 'denoising_use_gpu'):
    c.denoising_use_gpu = True
rep['after'] = settings()
r.compositor_device = 'CPU'
r.use_border = False
r.resolution_percentage = 100
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
r.use_file_extension = True
frame = int(SPEC.get('frame') or (sc.frame_start + sc.frame_end) // 2)
rep.update(frame=frame, resolution=[r.resolution_x, r.resolution_y])
OUT.mkdir(parents=True, exist_ok=True)
seek(frame)
png = OUT / (NAME + '.png')
r.filepath = str(png)
t = time.time()
bpy.ops.render.render(write_still=True)
rep['render_s'] = round(time.time() - t, 1)
Path(OUT / (NAME + '.json')).write_text(json.dumps(rep, indent=1))
try:
    idpass.scale_file(png, OUT / (NAME + '_small.jpg'), min(1600, r.resolution_x))
    for n, box in BOXES.items():
        idpass.crop_file(png, OUT / ('%s_%s' % (NAME, n)), box)
except Exception as e:
    rep['errors'].append('pictures: ' + repr(e))
Path(OUT / (NAME + '.json')).write_text(json.dumps(rep, indent=1))
print('DNEXP DONE', NAME, 'frame', frame, 'in', rep['render_s'], 's', 'errors', rep['errors'], flush=True)
