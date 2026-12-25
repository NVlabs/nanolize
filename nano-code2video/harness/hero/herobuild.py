# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Builds the close shot from hero.py and renders check pictures. Given; do not edit.

    blender -b --factory-startup -t 8 -P out/herobuild.py -- [--preview] [--crop X0 Y0 X1 Y1] [--frame N] [--samples N] [--save]
"""
import os
import sys
import time
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ('/home/c2v/kit', HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
try:
    import samehash  # noqa: E402
except ImportError:                                 # a kit of the run's own, older than this script
    print('BUILD note: the kit has no samehash.py: a build that depends on hash() or on the order of a set differs from run to run')
else:
    samehash.start()                                # hash() of a text is the same in every build (~/kit/samehash.py)
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
o = dict(preview='--preview' in a, save='--save' in a, frame=60, samples=64, crop=None)
if '--frame' in a:
    o['frame'] = int(a[a.index('--frame') + 1])
if '--samples' in a:
    o['samples'] = int(a[a.index('--samples') + 1])
if '--crop' in a:
    i = a.index('--crop')
    o['crop'] = [float(x) for x in a[i + 1:i + 5]]
bpy.ops.wm.read_factory_settings(use_empty=True)
t = time.time()
try:
    import hero
    hero.build()
except Exception:
    print('BUILD hero.build() failed:\n' + traceback.format_exc())
    sys.exit(1)
print('BUILD hero.build() ok in %.1f s' % (time.time() - t))
sc = bpy.context.scene
cam = bpy.data.objects.get('CAM')
if cam is None or cam.type != 'CAMERA':
    print('BUILD there is no camera object named CAM')
    sys.exit(1)
sc.camera = cam
r = sc.render
warn = []
if (sc.frame_start, sc.frame_end) != (1, 120):
    warn.append('frame range was %d..%d: set to 1..120' % (sc.frame_start, sc.frame_end))
if abs(r.fps / r.fps_base - 24) > 1e-3:
    warn.append('frame rate was %g: set to 24' % (r.fps / r.fps_base))
if r.engine != 'CYCLES':
    warn.append('render engine was %s: set to Cycles' % r.engine)
sc.frame_start, sc.frame_end, r.fps, r.fps_base, r.engine = 1, 120, 24, 1.0, 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
r.compositor_device = 'CPU'
for w in warn:
    print('BUILD warning: ' + w)
import cuda_setup  # noqa: E402
cuda_setup.enable_cuda(sc)
print('BUILD totals: %d objects, %d lights, %d polygons' % (len(bpy.data.objects), sum(ob.type == 'LIGHT' for ob in bpy.data.objects),
                                                         sum(len(ob.data.polygons) for ob in bpy.data.objects if ob.type == 'MESH' and ob.data)))
camera = sc.camera
if o['save']:
    sc.frame_set(1)
    if not camera or sc.camera != camera:
        raise RuntimeError('hero camera changed at save')
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print('BUILD pack_all:', e)
    p = os.path.join(HERE, 'hero.blend')
    bpy.ops.wm.save_as_mainfile(filepath=p, compress=True)
    print('BUILD saved', p)
if o['preview'] or o['crop']:
    os.makedirs(os.path.join(HERE, 'preview'), exist_ok=True)
    sc.frame_set(o['frame'])
    if not camera or sc.camera != camera:
        raise RuntimeError('hero camera changed in preview')
    sc.cycles.samples = min(sc.cycles.samples, o['samples'])
    r.image_settings.file_format = 'PNG'
    if o['crop']:
        x0, y0, x1, y1 = o['crop']
        r.use_border, r.use_crop_to_border = True, True
        r.border_min_x, r.border_max_x = min(x0, x1), max(x0, x1)
        r.border_min_y, r.border_max_y = 1 - max(y0, y1), 1 - min(y0, y1)
        name = 'hero_f%03d_crop_%03d_%03d_%03d_%03d.png' % ((o['frame'],) + tuple(round(v * 100) for v in o['crop']))
    else:
        r.resolution_percentage = 33
        name = 'hero_f%03d.png' % o['frame']
    r.filepath = os.path.join(HERE, 'preview', name)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print('BUILD rendered %s in %.1f s' % (r.filepath, time.time() - t))
