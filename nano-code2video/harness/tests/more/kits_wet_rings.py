# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Standing water in rain (kit/wet.py, pond and puddles share the water): the rings of the rain are seen in it.

A sheet of water lies before a wall of lit upright stripes under a black sky; the camera looks level over the
water, so in a calm mirror every stripe stands upright and each picture row repeats the one above it. One frame
is rendered on a CPU without rain and one in 5 mm/h. Without rain the rows must repeat (a clean mirror); in the
rain the picture of the stripes must be broken up: a share of their contrast is moved from where it was.

Two subjects: the puddle of a flat roof seen from half a metre above it at two to four metres, and a harbour
basin seen from a quay at six to fifteen metres. The roof's puddle is a sheet of four points, all of them on its
outline where the water is nothing deep, and its depth is a function of the place, as a course gives it.

Where this failed, twice. The depth of someone else's sheet was read at its points only, which lie on its
outline: the water was taken for a film everywhere, and rings are not drawn on a film. And where they were drawn
they were a fifteenth of a millimetre high and died within eight centimetres: a clean mirror from where a camera
stands, with a few thin circles in a close-up."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'wet_rings_make.py'
MAKE.write_text(r'''
import bpy, sys, json, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import wet
which = a[3]
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
sc.frame_start, sc.frame_end, sc.render.fps = 1, 24, 24
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 24
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 256, 144, 100
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
sc.render.dither_intensity = 0.0
sc.world = bpy.data.worlds.new('night')
sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0.0

# the two subjects: the water (x half width, y from, y to), its depth, the camera's height, the wall (y, stripe, height)
SUBJECTS = dict(roof=((4.0, 1.4, 4.6), 0.02, 0.5, (6.0, 0.25, 4.0)),
                basin=((40.0, 4.0, 64.0), 3.0, 1.6, (66.0, 2.0, 40.0)))
(half, y0, y1), depth, eye, (wall_y, stripe, tall) = SUBJECTS[which]


def mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


water = mesh('water', [(-half, y0, 0.0), (half, y0, 0.0), (half, y1, 0.0), (-half, y1, 0.0)], [(0, 1, 2, 3)])
verts, faces = [], []
for k in range(-48, 48, 2):                                     # every second stripe is lit
    n = len(verts)
    verts += [(k * stripe, wall_y, 0.0), ((k + 1) * stripe, wall_y, 0.0), ((k + 1) * stripe, wall_y, tall), (k * stripe, wall_y, tall)]
    faces.append((n, n + 1, n + 2, n + 3))
wall = mesh('wall', verts, faces)
lit = bpy.data.materials.new('lit')
lit.use_nodes = True
nt = lit.node_tree
nt.nodes.clear()
out, glow = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeEmission')
nt.links.new(glow.outputs[0], out.inputs['Surface'])
wall.data.materials.append(lit)


def hollow(xy):                                                 # nothing deep at the outline, 20 mm a quarter of a metre in
    xy = np.asarray(xy, float)
    edge = np.minimum(np.minimum(xy[:, 0] + half, half - xy[:, 0]), np.minimum(xy[:, 1] - y0, y1 - xy[:, 1]))
    return depth * np.clip(edge / 0.25, 0.0, 1.0)


cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
cam.data.lens, cam.data.sensor_width, cam.data.clip_start, cam.data.clip_end = 35.0, 36.0, 0.05, 500.0
cam.location, cam.rotation_euler = (0.0, 0.0, eye), (math.radians(90), 0.0, 0.0)      # level: upright stays upright
sc.camera = cam
sc.frame_set(7)


def rows(tag, rain):
    made = wet.pond([water], depth=hollow if which == 'roof' else depth, rain_mm_h=rain, name='W_' + tag)
    path = '%s_%s_%s.png' % (a[1], which, tag)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.array(im.pixels[:]).reshape(h, w, 4)[:, :, :3].mean(2)
    px = px[2:int(0.26 * h), int(0.1 * w):int(0.9 * w)]         # the water before the camera (rows count from the bottom)
    kinds = [n.bl_idname for n in made['material'].node_tree.nodes]
    return px / np.maximum(px.mean(1, keepdims=True), 1e-6), kinds.count('ShaderNodeTexVoronoi')   # a mirror is brighter the flatter one looks


calm, cells0 = rows('calm', 0.0)
rain, cells5 = rows('rain', 5.0)
contrast = float(np.abs(calm.mean(0) - calm.mean()).mean())      # the stripes themselves
json.dump(dict(contrast=contrast, cells=[cells0, cells5],
               calm=float(np.abs(calm - calm.mean(0)).mean() / contrast),          # rows that do not repeat, as a share of the stripes
               rain=float(np.abs(rain - rain.mean(0)).mean() / contrast),
               moved=float(np.abs(rain - calm).mean() / contrast)), open(a[2], 'w'))
print('WET RINGS MADE')
''')

faults = []
for which, what in (('roof', "a flat roof's puddle from half a metre above it"), ('basin', 'a harbour basin from its quay')):
    made = root / ('wet_rings_%s.json' % which)
    log = blend(MAKE, kit(), root / 'rings', made, which)
    assert 'WET RINGS MADE' in log, log[-2500:]
    E = json.loads(made.read_text())
    print('%s: rows that do not repeat, as a share of the stripes: %.3f without rain, %.3f in 5 mm/h; moved by the rain %.3f' % (
        what, E['calm'], E['rain'], E['moved']), flush=True)
    assert E['contrast'] > 0.2, ('no stripes are mirrored: the picture proves nothing', which, E)
    if E['calm'] > 0.1:
        faults.append(('water without rain is not a clean mirror: %s' % what, E))
    # measured: an eighth to a third of the stripes' contrast is moved by this rain, a twentieth by rings too faint to see
    if E['moved'] < 0.12 or E['rain'] < E['calm'] + 0.07:
        faults.append(('5 mm/h of rain leaves no rings to see on %s' % what, E))
assert not faults, faults
print('PASS')
