# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Water (kit/wet.py): two things a short proof does not show and the long shot does (from the second review of
ab45936, where both fail).

Without Blender: the same pane in the same rain gets drops of the same sizes at the same rate whether the shot
lasts one second or eight, a raked pane that travels and an upright window that stands in the wind alike. The budget of drops (max_drops) counts by the second; a budget for the whole shot
gave the long shot a fifth of the drops of its own proof and left out everything under a millimetre.

In Blender, on a CPU: a picture of an even sky through the far rain as wet.veil() makes it without further
arguments is nearly as bright as the sky without it. Each sheet is one transparent surface on the way of a ray,
and a renderer that ends a ray after eight of them gives a slate sky.

From the round on the look: the rear a running drop draws is one to three radii of its head long, not a scratch
of ten; and a concrete yard and an asphalt lane whose pores are just full, under an even sky, are brighter seen
low along the ground with wetten's sheen than without it, by more than they are from straight above."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

sys.path.insert(0, str(tree / 'kit'))
import wet  # noqa: E402

# ---------------------------------------------------------------- a long shot shows the rain of the short one
c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))


def raked():
    """A pane 30 degrees from level that heads for +Y."""
    return wet.chart_flat(0.3, 0.3, origin=(-0.15, 0.0, 0.0), right=(1, 0, 0), up=(0.0, -c30, s30))


kw = dict(rain_mm_h=8, seed=3, speed=(0, 27.8, 0), warm=1.0, max_drops=3000)
short, long = wet.simulate(raked(), 1.0, **kw), wet.simulate(raked(), 8.0, **kw)
per_s = short.stats['arrivals'] / 1.0, long.stats['arrivals'] / 8.0
print('1 s: %d drops a second from %.2f mm; 8 s: %d a second from %.2f mm' % (per_s[0], short.stats['min_mm'], per_s[1], long.stats['min_mm']), flush=True)
faults = []                                                      # both are looked at before either is called a failure
if abs(short.stats['min_mm'] - long.stats['min_mm']) >= 0.1:
    faults.append(('the smallest drop depends on the length of the shot', short.stats['min_mm'], long.stats['min_mm']))
if not 0.75 < per_s[1] / per_s[0] < 1.33:
    faults.append(('the long shot gets another rain than the short one: drops a second', per_s))


# the same on a pane that goes nowhere: an upright window in heavy rain that the wind drives against it
def window():
    return wet.chart_flat(0.6, 0.6, origin=(-0.3, 0.0, 1.0), right=(1, 0, 0), up=(0.0, 0.0, 1.0))


kw = dict(rain_mm_h=40, seed=3, wind=(0.0, -8.0, 0.0), warm=1.0, max_drops=3000)
short, long = wet.simulate(window(), 1.0, **kw), wet.simulate(window(), 8.0, **kw)
per_s = short.stats['arrivals'] / 1.0, long.stats['arrivals'] / 8.0
print('a window, 1 s: %d drops a second from %.2f mm; 8 s: %d a second from %.2f mm' % (per_s[0], short.stats['min_mm'], per_s[1], long.stats['min_mm']), flush=True)
if abs(short.stats['min_mm'] - long.stats['min_mm']) >= 0.1:
    faults.append(('on a window the smallest drop depends on the length of the shot', short.stats['min_mm'], long.stats['min_mm']))
if not 0.75 < per_s[1] / per_s[0] < 1.33:
    faults.append(('on a window the long shot gets another rain than the short one: drops a second', per_s))

# ---------------------------------------------------------------- the rear of a running drop is short
rear = [0.75 * wet._tail_radii(u) for u in (0.0, 1.0)] if hasattr(wet, '_tail_radii') else [3.75, 10.5]
print('the rear of a running drop: %.2f to %.2f radii of its head' % (min(rear), max(rear)), flush=True)
if min(rear) < 0.9 or max(rear) > 3.1:
    faults.append(('a running drop draws a tail longer than three radii of its head: it reads as a scratch', rear))

# ---------------------------------------------------------------- wet ground shines, the far rain does not darken the sky
MAKE = root / 'wet_review_make.py'
MAKE.write_text(r'''
import bpy, sys, json, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import wet
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
sc.frame_start, sc.frame_end = 1, 3
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 8
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 64, 36, 100
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('sky')
sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.5, 0.5, 0.5, 1)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler = (0, 0, 2), (math.radians(90), 0, 0)
sc.camera = cam
bpy.context.view_layer.update()


def mean(path, low=False):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = np.array(im.pixels[:]).reshape(-1, 4)[:, :3]
    return float(px[:len(px) // 2].mean() if low else px.mean())    # the rows come from the bottom up


def ground(kind, sheen):
    """A level ground of this kind with its pores just full, seen low along it and from straight above."""
    mat = bpy.data.materials.new('%s_%d' % (kind, sheen))
    mat.use_nodes = True
    p = mat.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value, p.inputs['Roughness'].default_value = (0.08, 0.08, 0.08, 1), 0.9
    wet.wetten(mat, amount=wet._WET_KINDS[kind]['pores'] + 0.02, kind=kind, uneven=0.0, cavity=0.0, sheen=sheen)
    me = bpy.data.meshes.new('ground')
    me.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ob = bpy.data.objects.new('ground', me)
    sc.collection.objects.link(ob)
    seen = []
    for name, at, turn in (('low', (0, 0, 0.3), math.radians(90)), ('top', (0, 0, 5), 0.0)):
        cam.location, cam.rotation_euler = at, (turn, 0, 0)
        bpy.context.view_layer.update()
        seen.append(mean('%s_%s_%d_%s.png' % (a[1], kind, sheen, name), low=True))
    bpy.data.objects.remove(ob)
    return seen


out = {}
try:                                                            # a concrete yard and an asphalt lane under an even sky
    out['ground'] = {k: [ground(k, 0), ground(k, 1)] for k in ('asphalt', 'concrete')}
except TypeError as e:
    out['ground'] = str(e)
cam.location, cam.rotation_euler = (0, 0, 2), (math.radians(90), 0, 0)
bpy.context.view_layer.update()
out.update(asked=sc.cycles.transparent_max_bounces, dry=mean(a[1] + '_dry.png'))
veil = wet.veil('V', cam, rain_mm_h=8, max_count=200)            # the far sheets as they come
out.update(sheets=len(veil['sheets']), bounces=sc.cycles.transparent_max_bounces, rain=mean(a[1] + '_rain.png'))
many = wet.veil('V12', cam, rain_mm_h=8, max_count=200, shells=12, far='lit')   # as many as there once were, lit by the sky at render time
out.update(many=len(many['sheets']), bounces_many=sc.cycles.transparent_max_bounces, rain_many=mean(a[1] + '_many.png'))
json.dump(out, open(a[2], 'w'))
print('WET REVIEW MADE')
''')
made = root / 'wet_review.json'
log = blend(MAKE, kit(), root / 'sky', made)
assert 'WET REVIEW MADE' in log, log[-2500:]
E = json.loads(made.read_text())
print('sky %.3f, through %d sheets of far rain %.3f (transparent bounces %d, were %d); through %d more, lit: %.3f (bounces %d)' % (
    E['dry'], E['sheets'], E['rain'], E['bounces'], E['asked'], E['many'], E['rain_many'], E['bounces_many']), flush=True)
assert E['sheets'] >= 3 and E['many'] == 12 and E['dry'] > 0.2, E
if isinstance(E['ground'], str):
    faults.append(('wetten knows no sheen', E['ground']))
else:
    for k, ((low0, top0), (low1, top1)) in E['ground'].items():
        print('%s with its pores full: seen low along it %.3f without the sheen and %.3f with it; from above %.3f and %.3f' % (
            k, low0, low1, top0, top1), flush=True)
        if low1 < 1.25 * low0:
            faults.append(('wet %s is as dark at a grazing angle as it was: no sheen between damp and mirror' % k, low0, low1))
        if low1 - low0 < 2.0 * (top1 - top0):
            faults.append(('the sheen of wet %s does not grow towards a grazing angle' % k, (low0, low1), (top0, top1)))
if E['rain'] <= 0.8 * E['dry'] or E['rain_many'] <= 0.6 * E['dry']:
    faults.append(('the far rain turns an even sky dark: a ray ends before it is through the sheets', E))
assert not faults, faults
print('PASS')
