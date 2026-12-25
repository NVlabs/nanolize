# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Inside Blender, for cam_helpers.py: the kit's helpers that say where a thing is in the picture, with a straight
lens (as before, without the camera kit) and with a bent one (where the render has it). CPU, one small picture.

    blender -b --factory-startup -P _cam_helpers_blend.py -- TREE WORKDIR
Every check is an assert; the last line printed is `CAM HELPERS OK`."""
import ast
import importlib.util
import json
import math
import os
import sys
import types
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

tree, work = sys.argv[sys.argv.index('--') + 1:][:2]
KIT = os.path.join(tree, 'kit')
sys.path.insert(0, KIT)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


tracker = load('kit_track', os.path.join(KIT, 'track.py'))
onpic = load('kit_onpicture_track', os.path.join(KIT, 'onpicture', 'track.py'))
sys.path.insert(0, os.path.join(KIT, 'people'))
import figures  # noqa: E402

src = Path(KIT, 'closeup', 'look.py').read_text()               # the program runs when imported: take the one function
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'hand_box')
space = {'np': np}
exec(compile(ast.Module([fn], []), 'closeup/look.py', 'exec'), space)
hand_box = space['hand_box']

W, H = 320, 180
U, V = (3 + 2.5 / 3) / 4, (0.5 / 3) / 3              # the outermost of the nine rays of region a4 of kit/track.py: 4 % and 6 % from the corner
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
r, c = sc.render, sc.cycles
r.engine = 'CYCLES'
c.device = 'CPU'
c.samples = 4
c.use_denoising = False
r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
r.fps, r.fps_base = 24, 1.0
sc.frame_start, sc.frame_end = 1, 3
world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[1].default_value = 0.0
sc.world = world
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens, cam.data.sensor_width = 16.0, 36.0
cam.location = (0.0, 0.0, 1.5)
cam.rotation_euler = (math.radians(90), 0.0, 0.0)                 # looks along +Y, up is +Z
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, segments=24, ring_count=12)
target = bpy.context.object
target.name = 'TARGET'
glow = bpy.data.materials.new('glow')
glow.use_nodes = True
glow.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (1, 1, 1, 1)
glow.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 50.0
target.data.materials.append(glow)
ad = bpy.data.armatures.new('FIG')
arm = bpy.data.objects.new('FIG', ad)
sc.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for name, head, tail in (('hips', (0, 0, 0.9), (0, 0, 1.1)), ('head', (0, 0, 1.5), (0, 0, 1.7)), ('forearm', (0.2, 0, 1.2), (0.45, 0, 1.2)),
                         ('palm', (0.45, 0, 1.2), (0.55, 0, 1.25)), ('index', (0.55, 0, 1.25), (0.63, 0, 1.3))):
    b = ad.edit_bones.new(name)
    b.head, b.tail = head, tail
bpy.ops.object.mode_set(mode='OBJECT')
arm.location = (4.9, 4.0, 0.0)                                    # 51 to 54 degrees to the right of the axis: inside a 110 degree lens, outside a straight 16 mm
rig = types.SimpleNamespace(arm=arm)


def update():
    sc.frame_set(1)
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def bones(view):
    """The places of the figure's bone ends in the picture, by a projection."""
    return np.array([tuple(view(sc, cam, arm.matrix_world @ p))[:2] for pb in arm.pose.bones if pb.name != 'forearm' for p in (pb.head, pb.tail)])


def tight(view):
    """What hand_box(margin=0, least=0.02) must give for a projection: its own lines, written out."""
    pts = bones(view)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    side = min(1.0, max(0.02, float((hi - lo).max())))
    cc = 0.5 * (lo + hi)
    x0 = min(1 - side, max(0.0, cc[0] - side / 2))
    y0 = min(1 - side, max(0.0, cc[1] - side / 2))
    return x0, y0, x0 + side, y0 + side


def height(view):
    top = arm.matrix_world @ arm.pose.bones['head'].tail
    hips = arm.matrix_world @ arm.pose.bones['hips'].head
    a, b = view(sc, cam, top), view(sc, cam, Vector((hips.x, hips.y, arm.matrix_world.translation.z)))
    return round(abs(a.y - b.y) * H, 1), bool(a.z > 0 and b.z > 0 and 0 <= a.x <= 1 and 0 <= b.x <= 1 and a.y >= 0 and b.y <= 1)


def cells(t):
    return {(x['cell'], x['pick']): x for x in t['cells']}


def grid_checks(t, what):
    """Region a4 follows the target on the ray it was put on; every other region met nothing and follows a point far
    away along its first ray: each comes back to the place in the picture its ray was sent through."""
    got = cells(t)
    assert got[('a4', 'near')]['thing'] == 'TARGET', '%s: the corner region follows %r, not the target that the picture shows there' % (what, got[('a4', 'near')]['thing'])
    assert abs(got[('a4', 'near')]['distance'] - (6.0 - 0.07)) < 0.01
    assert sorted(got) == sorted([('abc'[i] + str(j + 1), 'near') for i in range(3) for j in range(4)] + [('a4', 'far')]), sorted(got)
    for (cell, pick), x in got.items():
        i, j = 'abc'.index(cell[0]), int(cell[1]) - 1
        u, v = ((U, V) if pick == 'near' else (U, (2.5 / 3) / 3)) if cell == 'a4' else ((j + 0.5 / 3) / 4, (i + 0.5 / 3) / 3)      # a4 has depth: its last ray too
        assert len(x['path']) == 3
        for p in x['path']:
            assert p is not None and abs(p[0] - u * W) < 0.03 and abs(p[1] - v * H) < 0.03, '%s: region %s is followed at %s, its ray went through %s' % (what, cell, p, (u * W, v * H))


# ---------------------------------------------------------------- a straight lens: as before, and the camera kit is not even loaded
dg = update()
tr, br, bl, tl = [Vector(v) for v in cam.data.view_frame(scene=sc)]
pc = tl + (tr - tl) * U + (bl - tl) * V
way = ((cam.matrix_world @ pc) - cam.matrix_world.translation).normalized()
target.location = cam.matrix_world.translation + way * 6.0
dg = update()
grid_checks(tracker.track(sc, log=lambda *a: None), 'straight lens')
got = onpic.project(sc, dg, cam.evaluated_get(dg), target, dict(ray=False), 1, W, H, None)
u, v, depth = world_to_camera_view(sc, cam.evaluated_get(dg), target.evaluated_get(dg).matrix_world @ Vector((0, 0, 0)))
assert (got['x'], got['y'], got['depth'], got['pinhole']) == (round(u * W, 3), round((1 - v) * H, 3), round(depth, 5), [round(u * W, 3), round((1 - v) * H, 3)]), got
assert got['reason'] == 'outside' or got['visible']
assert hand_box(sc, cam, rig, margin=0.0, least=0.02) == tight(world_to_camera_view), 'the box of a hand through a straight lens changed'
assert hand_box(sc, cam, rig) == hand_box(sc, cam, rig, 0.22, 0.45)
assert figures.pixel_height(arm, sc, [1]) == {1: height(world_to_camera_view)}, 'the height of a figure through a straight lens changed'
assert height(world_to_camera_view)[1] is False, 'the figure stands outside a straight 16 mm frame'
assert 'camlike' not in sys.modules, 'a file without a camera kind loaded the camera kit'
print('straight lens: track, onpicture, the close box and the figure height are the straight formula, the camera kit is not loaded ok')

# ---------------------------------------------------------------- a bent lens: where the render has it
import camlike as cl  # noqa: E402

rec = cl.apply(sc, cam, 'action', light='overcast')
assert cam.data.type == 'PANO' and rec['lens']['hfov_deg'] > 105
dg = update()
for x, y in ((0.5, 0.5), (0.02, 0.03), (0.98, 0.97), (0.97, 0.04), (0.25, 0.9), (U, 1 - V)):
    o, d = cl.ray(sc, cam, x, y)
    back = cl.to_view(sc, cam, o + d * 7.0)
    assert abs(back.x - x) < 2e-4 and abs(back.y - y) < 2e-4 and back.z > 0, ('ray and to_view disagree', x, y, tuple(back))
o, d = cl.ray(sc, cam, U, 1 - V)
target.location = o + d * 6.0
dg = update()
keep = r.use_motion_blur, r.use_compositing
r.use_motion_blur = r.use_compositing = False                    # the target as the lens alone puts it
r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
r.filepath = os.path.join(work, 'corner.png')
bpy.ops.render.render(write_still=True)
r.use_motion_blur, r.use_compositing = keep
img = bpy.data.images.load(r.filepath, check_existing=False)
buf = np.empty(W * H * 4, np.float32)
img.pixels.foreach_get(buf)
lum = buf.reshape(H, W, 4)[::-1, :, :3].sum(axis=2)
assert lum.max() > 1.5, 'the target is not in the picture'
ys, xs = np.nonzero(lum > 0.5 * lum.max())
cx, cy = float(xs.mean()) + 0.5, float(ys.mean()) + 0.5         # where the render has the target, pixels from the upper left
assert abs(cx - U * W) < 1.0 and abs(cy - V * H) < 1.0, ('the render has the target at', cx, cy, 'the ray was sent through', U * W, V * H)
flat = world_to_camera_view(sc, cam, target.location)
off = math.hypot(flat.x * W - cx, (1 - flat.y) * H - cy)
assert off > 10, 'the straight formula is only %.1f px off here: not a case that tells the two apart' % off
print('bent lens: the render has the target at %.1f, %.1f of %d x %d; the straight formula says %.1f, %.1f (%.0f px off) ok' % (cx, cy, W, H, flat.x * W, (1 - flat.y) * H, off))

t = tracker.track(sc, log=lambda *a: None)
grid_checks(t, 'bent lens')
p = cells(t)[('a4', 'near')]['path'][0]
assert math.hypot(p[0] - cx, p[1] - cy) < 1.0
got = onpic.project(sc, dg, cam.evaluated_get(dg), target, dict(ray=False), 1, W, H, None)
assert got['visible'] and math.hypot(got['x'] - cx, got['y'] - cy) < 1.0 and got['pinhole'] == [got['x'], got['y']], got
front = onpic.project(sc, dg, cam.evaluated_get(dg), target, dict(local=list(target.matrix_world.inverted() @ (o + d * 5.93))), 1, W, H, None)
assert front['visible'], front                                   # a point on the target's near side: nothing stands in front of it
hidden = onpic.project(sc, dg, cam.evaluated_get(dg), target, dict(), 1, W, H, None)
assert hidden['reason'] == 'occluded by TARGET', hidden          # its centre: behind its own surface, as with any lens
spec = dict(shot='S1', size=[W, H], frames=2, anchors=dict(t=dict(object='TARGET', ray=False)))
onpic.main(spec, Path(work) / 'track.json')                      # the program no longer refuses the camera
out = json.loads((Path(work) / 'track.json').read_text())
assert all(math.hypot(f['anchors']['t']['x'] - cx, f['anchors']['t']['y'] - cy) < 1.0 for f in out['frames'].values()) and len(out['frames']) == 2
box = hand_box(sc, cam, rig, margin=0.0, least=0.02)
assert box == tight(cl.to_view) and box != tight(world_to_camera_view), 'the box of a hand is not where the bent lens has the hand'
pts = bones(cl.to_view)
assert box[0] <= pts[:, 0].min() + 1e-9 and pts[:, 0].max() <= box[2] + 1e-9 and 0 < pts[:, 0].min() and pts[:, 0].max() < 1
tall = figures.pixel_height(arm, sc, [1])
assert tall == {1: height(cl.to_view)} and tall[1][1] is True and tall[1][0] != height(world_to_camera_view)[0], tall
print('bent lens: track follows the target in the corner region, onpicture has it within a pixel of the render, the close box and the figure height (%s px, inside) are the lens\'s ok' % tall[1][0])
print('CAM HELPERS OK')
