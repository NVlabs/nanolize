# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Frames of a saved shot file, rendered as the farm will render them (the way kit/lookpass.py renders its middle
frame: the file's own settings, the film's size, CUDA).

    blender -b --disable-autoexec FILE.blend -t 8 -P ~/kit/closure_frames.py -- OUT_DIR RES_X RES_Y F,F,F

Writes OUT_DIR/f%04d.png for every frame named and OUT_DIR/frames.json (the frames, the seconds each took, the GPU).
For the look at a finish (closure.py): the same frames of the file as it was and of the finished file are rendered
by this one program, so that what differs between two pictures of a frame is the finish and nothing else."""
import json
import sys
import time
from pathlib import Path

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True

import bpy

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402

a = sys.argv[sys.argv.index('--') + 1:]
OUT, RX, RY, FRAMES = Path(a[0]).resolve(), int(a[1]), int(a[2]), [int(x) for x in a[3].split(',')]
sc = bpy.context.scene
cam = sc.camera
OUT.mkdir(parents=True, exist_ok=True)
r = sc.render
rep = dict(frames=FRAMES, gpu=cuda_setup.enable_cuda(sc), seconds={})
r.resolution_x, r.resolution_y, r.resolution_percentage = RX, RY, 100
r.use_border = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
for f in FRAMES:
    sc.frame_set(f)
    if not cam or sc.camera != cam:                 # as in the look pass: one camera through the shot
        raise RuntimeError('camera changed at frame %d' % f)
    r.filepath = str(OUT / ('f%04d.png' % f))
    t = time.time()
    bpy.ops.render.render(write_still=True)
    if sc.camera != cam:                            # a marker that binds another camera can take effect only as the frame is rendered
        raise RuntimeError('camera changed at frame %d' % f)
    rep['seconds'][str(f)] = round(time.time() - t, 2)
(OUT / 'frames.json').write_text(json.dumps(rep, indent=1))
if '--bind' in a[4:]:
    # A finish can be turned down on its burst. The node signs the two maps in out/check on publication.
    import reel
    check = OUT.parent / 'check'
    check.mkdir(exist_ok=True)
    paths = [OUT / ('f%04d.png' % f) for f in FRAMES]
    (check / (OUT.name + '.json')).write_text(json.dumps({p.name: reel.digest(p) for p in paths}))
print('CLOSURE FRAMES DONE', OUT.name, FRAMES, flush=True)
