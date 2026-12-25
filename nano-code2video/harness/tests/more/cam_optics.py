# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A mounted pane must affect visible pixels. An ordinary panoramic camera keeps its existing tremble path."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *

p = root / 'optics.py'
p.write_text("""
import bpy, numpy as np, os, sys
sys.path.insert(0, %r)
import camlike, tremble
sc = bpy.context.scene
cam = sc.camera
cam.data.type = 'PANO'
cam.data.panorama_type = 'EQUIRECTANGULAR'
constraint = cam.constraints.new('TRACK_TO')
constraint.target = bpy.data.objects['Cube']
assert 'lens shift' in tremble.bake(cam, 24, 1)['how']
tremble.clear(cam)
cam.constraints.remove(constraint)
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 128, 72, 100
sc.cycles.samples = 4
sc.cycles.use_denoising = False
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.5, .5, .5, 1)
sc.render.dither_intensity = 0
camlike.apply(sc, cam, 'phone')
sc.render.use_compositing = False
sc.render.filepath = os.path.join(bpy.app.tempdir, 'pane.png')


def image():
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False)
    a = np.array(im.pixels[:])
    bpy.data.images.remove(im)
    return a


before = image()
r = camlike.pane(sc, dust=.9, smear=.9, film=.8)
assert r['distance_m'] > cam.data.clip_start
assert np.abs(image() - before).mean() > .001
try:
    camlike.pane(sc, name='Cube')
except ValueError:
    assert 'Cube' in bpy.data.objects
else:
    raise AssertionError('pane deleted an unrelated object')
""" % str(kit()))
blend(p)
print('camera pane and existing panorama passed')
