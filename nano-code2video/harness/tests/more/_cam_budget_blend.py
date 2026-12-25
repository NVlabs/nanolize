# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Inside Blender, for cam_budget.py: the metering of a build (camlike.expose on small renders) is bounded by time.
A take of 960 frames whose light changes on one frame; first as a light scene, then with a change of frame that is
slow on purpose (a handler that sleeps on every change of frame, as a heavy deforming set does). CPU, small pictures.

    blender -b --factory-startup -P _cam_budget_blend.py -- TREE
Every check is an assert; the last line printed is `CAM BUDGET OK`."""
import os
import sys
import time

import bpy

tree = sys.argv[sys.argv.index('--') + 1]
sys.path.insert(0, os.path.join(tree, 'kit'))
import camlike as cl  # noqa: E402

FPS, N, CHANGE, SLEEP = 24, 960, 501, 0.3
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
r, c = sc.render, sc.cycles
r.engine = 'CYCLES'
c.device = 'CPU'
c.samples = 2
c.use_denoising = False
r.resolution_x, r.resolution_y, r.resolution_percentage = 96, 54, 100
r.fps, r.fps_base = FPS, 1.0
sc.frame_start, sc.frame_end = 1, N
world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[1].default_value = 0.0
sc.world = world
bpy.ops.mesh.primitive_plane_add(size=40.0)
floor = bpy.context.object
mat = bpy.data.materials.new('floor')
mat.use_nodes = True
mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1.0)
floor.data.materials.append(mat)
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0.0, 0.0, 3.0)                                    # looks straight down at the floor
lamp = bpy.data.objects.new('LAMP', bpy.data.lights.new('LAMP', 'SUN'))
sc.collection.objects.link(lamp)
lamp.location = (0.0, 0.0, 5.0)
lamp.data.energy = 0.5                                            # the light of a hall ...
lamp.data.keyframe_insert('energy', frame=1)
lamp.data.energy = 4.0                                            # ... and three stops more from one frame on: a door opens
lamp.data.keyframe_insert('energy', frame=CHANGE)
for fc in cl._fcurves(lamp.data):
    for kp in fc.keyframe_points:
        kp.interpolation = 'CONSTANT'
sc.frame_set(1)
cl.apply(sc, cam, 'action')


def follows(got, name):
    """The readings and the keys change where the light does, to within what the record says."""
    w = dict(got['wanted'])
    at = sorted(w)
    assert at[0] == 1 and at[-1] == N, (name, at[:3], at[-3:])
    assert all(abs(w[f] - w[1]) < 0.15 for f in at if f < CHANGE), (name, 'the readings before the change', [(f, w[f]) for f in at if f < CHANGE][:8])
    assert all(w[f] < w[1] - 1.5 for f in at if f >= CHANGE), (name, 'the readings after the change', w[1], [(f, w[f]) for f in at if f >= CHANGE][:8])
    first = min(f for f in at if f >= CHANGE)
    assert first - CHANGE <= got['late'] <= got['widest'] - 1, (name, first, got['late'], got['widest'])
    assert got['widest'] == max(b - a for a, b in zip(at, at[1:])), (name, got['widest'])
    assert got['unmetered'] == N - len(at) == N - got['metered'], (name, got['unmetered'], len(at))
    k = dict(cl.keyed(sc))
    assert len(k) == N and abs(k[first - 1] - k[1]) < 1e-3, (name, 'the exposure holds until the change is read', k[1], k[first - 1])
    assert k[min(N, first + FPS)] < k[1] - 0.5, (name, 'and follows it', k[1], k[min(N, first + FPS)])
    return first


# 1. a light scene: metered as finely as it always was (four a second, both ends, then the frame of the change)
got = cl.expose(sc, most=N, width=48, samples=1)
old = set(range(1, N + 1, 6)) | {N}
assert got['every'] == got['asked'] == 6 and got['cut'] == [] and got['budget_s'] == cl.BUDGET_S, got
assert {f for f, _ in got['wanted']} == old | {500, 501, 502}, sorted({f for f, _ in got['wanted']} ^ old)
assert got['refined'] == 3 and got['filled'] == 0 and got['late'] == 0, got
assert follows(got, 'light') == CHANGE
assert 'replaces these keys' in got['film'] and 'Metering:' in got['say'], got['say']
rec = cl._record(sc)['keyed']
assert rec['every'] == 6 and rec['unmetered'] == N - 164 and rec['first_s'] > 0 and 'wanted' not in rec, rec
cl._unkey(sc)
filled = cl.expose(sc, most=N, width=48, samples=1, fill_s=2.0)
assert filled['filled'] > 0 and filled['metered'] == 164 + filled['filled'] and filled['cut'] == [], filled
print('light scene: four readings a second, the change keyed on its frame (%d readings in %.1f s) ok' % (got['metered'], got['seconds']))


# 2. the same take with a slow change of frame: the grid is what the time allows, never coarser than one reading in two seconds here
def slow(*_):
    time.sleep(SLEEP)


bpy.app.handlers.frame_change_pre.append(slow)
cl._unkey(sc)
B = 40.0
got = cl.expose(sc, most=N, width=48, samples=1, fill_s=cl.FILL_S, budget_s=B)
assert got['budget_s'] == B and got['seconds'] <= B + 1.0, ('the metering ends inside its budget', got['seconds'], got['each_s'])
assert got['each_s'] >= SLEEP and got['asked'] == 6 and got['every'] in (12, 24, 48) and 'grid' in got['cut'], got
assert got['metered'] < 161 and got['unmetered'] > 0, got
follows(got, 'slow')
assert got['late'] == 0, ('time was kept for the frame of the change', got['late'], got['refined'])
print('slow scene, %.0f s allowed: %d readings in %.1f s (%.2f s each), one in %d frames, the change keyed on its frame ok'
      % (B, got['metered'], got['seconds'], got['each_s'], got['every']))

# 3. the build that saves, with a budget that does not hold one reading in two seconds: it takes what fits and says so
cl._unkey(sc)
cl.BUDGET_S = 6.0
sys.argv.append('--save')
out = cl.from_contract(sc, dict(shots=[dict(id='S1', camera_kind='action')]), 'S1')['keyed']
sys.argv.remove('--save')
assert 'error' not in out and out['budget_s'] == 6.0 and out['seconds'] <= 6.0 + 1.0, out
assert out['every'] > 2 * FPS and 'grid' in out['cut'] and out['metered'] < 21, out
follows(out, 'save')
assert out['late'] < out['every'], out
print('saving build, 6 s allowed: %d readings in %.1f s, one in %d frames, the change keyed at most %d frames late ok'
      % (out['metered'], out['seconds'], out['every'], out['late']))

# 4. a preview has its own, smaller budget
cl._unkey(sc)
sys.argv.append('--preview')
pre = cl.expose(sc, width=48, samples=1, preview_s=3.0)
sys.argv.remove('--preview')
assert pre['budget_s'] == 3.0 and pre['seconds'] <= 3.0 + 1.0 and pre['metered'] <= 8, pre
print('preview, 3 s allowed: %d readings in %.1f s ok' % (pre['metered'], pre['seconds']))
print('CAM BUDGET OK')
