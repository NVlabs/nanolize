# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""In Blender, on a CPU, small pictures: a camera of kit/camlike.py on a mount that moves between the moments at
which the renderer reads a camera by default (shutter open, centre, close). The picture shows that movement.

    blender -b --factory-startup -P _cam_inframe_blend.py -- TREE OUT
"""
import math
import os
import sys

import bpy
import numpy as np

tree, out = sys.argv[sys.argv.index('--') + 1:][:2]
sys.path.insert(0, os.path.join(tree, 'kit'))
import camlike  # noqa: E402

F = 10


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine, c.device = 'CYCLES', 'CPU'
    r.resolution_x, r.resolution_y, r.resolution_percentage = 640, 360, 100
    r.fps, r.fps_base = 24, 1.0
    r.use_compositing = False
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'OPEN_EXR', 'RGB', '32'
    c.samples, c.use_adaptive_sampling, c.use_denoising = 64, False, False
    sc.frame_start, sc.frame_end = 1, 20
    w = bpy.data.worlds.new('black')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
    sc.world = w
    me = bpy.data.meshes.new('WALL')                     # a white wall 60 m away whose left edge is straight ahead
    me.from_pydata([(0, 60, -200), (80, 60, -200), (80, 60, 200), (0, 60, 200)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new('glow')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nt.links.new(nt.nodes.new('ShaderNodeEmission').outputs[0], nt.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    me.materials.append(m)
    sc.collection.objects.link(bpy.data.objects.new('WALL', me))
    mount = bpy.data.objects.new('MOUNT', None)
    cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
    for ob in (mount, cam):
        sc.collection.objects.link(ob)
    cam.parent = mount
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.clip_end = 1000
    sc.camera = cam
    return sc, mount, cam


def yaw(mount, keys):
    """Plain linear keys of the mount's turn about the vertical: [(frames from F, degrees), ...]."""
    mount.animation_data_clear()
    mount.rotation_euler = (0, 0, 0)
    for dt, deg in keys:
        mount.rotation_euler = (0, 0, math.radians(deg))
        mount.keyframe_insert('rotation_euler', index=2, frame=F + dt)
    for fc in camlike._fcurves(mount) or []:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def edge(sc, name):
    """The width in pixels over which the wall's edge goes from 10 to 90 per cent, the middle line of many."""
    sc.frame_set(F)
    sc.render.filepath = os.path.join(out, name + '.exr')
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(sc.render.filepath, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    y = buf.reshape(h, w, 4)[::-1, :, :3].mean(-1)
    half = 60
    win = y[h // 10:h - h // 10, w // 2 - half:w // 2 + half]
    v = np.clip(win / np.maximum(win[:, -10:].mean(1), 1e-6)[:, None], 0.0, 1.0)
    xs = np.arange(2 * half, dtype=np.float64)
    width = [np.interp(0.9, row, xs) - np.interp(0.1, row, xs) for row in np.maximum.accumulate(v, axis=1)]
    return float(np.median(width))


# ---- a swing between the three moments: the mount stands where it stood at shutter open, at the centre and at
#      shutter close, and is 0.4 degrees to either side in between (keys four times as dense as those moments)
SWING = [(-0.5, 0.0), (-0.25, 0.0), (-0.125, 0.4), (0.0, 0.0), (0.125, -0.4), (0.25, 0.0), (0.5, 0.0)]
sc, mount, cam = scene()
rec = camlike.apply(sc, cam, 'action', light='overcast', shutter=0.5, roll=False, layer=False)
assert sc.render.use_motion_blur and abs(sc.render.motion_blur_shutter - 0.5) < 1e-6, rec['shutter']
still = edge(sc, 'still')
yaw(mount, SWING)
swing = edge(sc, 'swing')
per_deg = 640 / math.degrees(36.0 / cam.data.lens)          # pixels a degree at the centre
want = 0.8 * 0.8 * per_deg                                  # the edge is spread evenly over 0.8 degrees: 10 to 90 per cent of that
print('edge still %.2f px, with the swing %.2f px (the swing alone: %.2f px), motion_steps %d' % (still, swing, want, cam.cycles.motion_steps), flush=True)
assert swing > still + 0.5 * want, ('a swing of the mount inside the exposure is not in the picture: the edge is %.2f px wide with it and %.2f px without; '
                                    'the renderer read the camera at %d moments' % (swing, still, 2 ** cam.cycles.motion_steps + 1))
assert swing < still + 1.6 * want, (swing, still, want)
assert rec['shutter'].get('motion_steps') == cam.cycles.motion_steps >= 3, rec['shutter']
print('swing between the moments ok')

# ---- the camera's own rule (rolling shutter): the same promise, and the record says it
sc, mount, cam = scene()
rec = camlike.apply(sc, cam, 'action', light='overcast', roll=True, layer=False)
assert rec['roll']['on'] and rec['shutter'].get('motion_steps') == cam.cycles.motion_steps >= 3, (rec['shutter'], rec['roll'])
print('rolling shutter ok')

# ---- what an earlier decision fixed stays: a protected shutter, a kept shutter, and more steps than the camera asks
sc, mount, cam = scene()
cam.cycles.motion_steps = 1
camlike.apply(sc, cam, 'action', light='overcast', layer=False, protect=('shutter',))
assert cam.cycles.motion_steps == 1, 'a protected shutter was touched'
rec = camlike.apply(sc, cam, 'action', light='overcast', shutter='keep', layer=False)
assert cam.cycles.motion_steps == 1 and 'motion_steps' not in rec['shutter'], 'a kept shutter was touched'
cam.cycles.motion_steps = 5
rec = camlike.apply(sc, cam, 'action', light='overcast', layer=False)
assert cam.cycles.motion_steps == 5 and rec['shutter']['motion_steps'] == 5, 'steps an author set were lowered'
print('left alone ok')
print('CAM INFRAME OK')
