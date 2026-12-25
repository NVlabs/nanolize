# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Water in the air (kit/wet.py, veil): no rain is drawn inside a closed thing that travels with the camera in it.

A cabin is a closed black box on a carrier that data moves: twenty keys in every frame, a way at speed with a
shake of a centimetre and a sway on it. The camera rides in the cabin, the cabin is the veil's shelter, the rain
shines by itself (backlight) and the world is black. One frame is rendered on a CPU with motion blur. Every pixel
of it is the cabin's inside, so every pixel must be black; the same frame without the cabin's walls must show
rain, or the first picture proves nothing.

Two subjects: a cabin that travels level at 35 m/s with the camera looking the way it goes, and the cabin of a
ropeway that climbs at 5 m/s and sways in a side wind, with the camera looking into the wind.

Where this failed: a drop was left out by where its beginning was at the frame's moment, against a shelter read
at the moment the renderer asked. The stick drawn from a drop outside reached inside, and a shelter that had
gone on by half an exposure's way left drops standing in it."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'wet_shelter_make.py'
MAKE.write_text(r'''
import bpy, sys, json, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import wet
which, wide, samples = a[3], int(a[4]) if len(a) > 4 else 128, int(a[5]) if len(a) > 5 else 16
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
sc.frame_start, sc.frame_end, sc.render.fps = 1, 4, 24
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = samples
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = wide, wide * 9 // 16, 100
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
sc.render.dither_intensity = 0.0                                # black stays black in the file
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.5
sc.world = bpy.data.worlds.new('night')
sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0.0

# the two subjects: size of the cabin, its velocity, its sway (radians, about x), the wind, where the camera looks
SUBJECTS = dict(level=((1.56, 2.5, 1.3), (0.0, 35.0, 0.0), 0.004, (0.0, 0.0, 0.0), 0.0),
                cable=((2.0, 2.0, 2.2), (4.0, 0.0, 3.0), 0.05, (0.0, 9.0, 0.0), 180.0))
size, velocity, sway, wind, turn = SUBJECTS[which]

carrier = bpy.data.objects.new('carrier', None)
sc.collection.objects.link(carrier)
STEPS = 20                                                      # keys in a frame: the data's own steps
for k in range(-2 * STEPS, 5 * STEPS + 1):
    t = k / STEPS / 24.0
    carrier.location = (velocity[0] * t + 0.01 * math.sin(k * 2.399), velocity[1] * t, 5.0 + velocity[2] * t + 0.01 * math.cos(k * 1.7))
    carrier.rotation_euler = (sway * math.sin(k * 0.9), 0.0, 0.0)
    carrier.keyframe_insert('location', frame=1 + k / STEPS)
    carrier.keyframe_insert('rotation_euler', frame=1 + k / STEPS)

x, y, z = (0.5 * v for v in size)
me = bpy.data.meshes.new('cabin')
me.from_pydata([(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], [],
               [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
black = bpy.data.materials.new('black')
black.use_nodes = True
nt = black.node_tree
nt.nodes.clear()
out, dark = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeEmission')
dark.inputs['Strength'].default_value = 0.0
nt.links.new(dark.outputs[0], out.inputs['Surface'])
me.materials.append(black)
cabin = bpy.data.objects.new('cabin', me)
sc.collection.objects.link(cabin)
cabin.parent = carrier
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
cam.parent = carrier
cam.data.lens, cam.data.clip_start = 18.0, 0.01
cam.rotation_euler = (math.radians(90), 0.0, math.radians(turn))
cam.location = (0.0, -0.3 * y if turn == 0.0 else 0.3 * y, 0.0)       # in the rear third, looking down the cabin
sc.camera = cam
bpy.context.view_layer.update()

v = wet.veil('V', cam, rain_mm_h=60, wind=wind, reach=3.0, max_count=12000, size=4.0, backlight=50.0, far=False, shelter=[cabin])


def bright(path):
    sc.render.filepath = path
    sc.frame_set(3)
    bpy.ops.render.render(write_still=True)
    px = np.array(bpy.data.images.load(path).pixels[:]).reshape(-1, 4)[:, :3]
    return int((px.max(1) > 0.02).sum()), float(px.max())


seen = dict(inside=bright('%s_%s_inside.png' % (a[1], which)))
cabin.hide_render = True                                        # the walls away: is there rain to see at all?
seen['open'] = bright('%s_%s_open.png' % (a[1], which))
seen['count'] = v['count']
json.dump(seen, open(a[2], 'w'))
print('WET SHELTER MADE')
''')

faults = []
for which, what in (('level', 'a cabin that travels level at 35 m/s'), ('cable', 'the cabin of a ropeway that climbs and sways in a side wind')):
    made = root / ('wet_shelter_%s.json' % which)
    log = blend(MAKE, kit(), root / 'shelter', made, which)
    assert 'WET SHELTER MADE' in log, log[-2500:]
    E = json.loads(made.read_text())
    print('%s: %d drops; bright pixels inside the closed cabin %d (brightest %.3f), without its walls %d' % (
        what, E['count'], E['inside'][0], E['inside'][1], E['open'][0]), flush=True)
    assert E['open'][0] > 50, ('no rain is seen even without the cabin: the picture proves nothing', which, E)
    if E['inside'][0] > 0:
        faults.append(('rain is drawn inside %s' % what, E['inside']))
assert not faults, faults
print('PASS')
