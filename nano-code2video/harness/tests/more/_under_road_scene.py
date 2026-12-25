# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The Blender side of under_road.py (CPU, no render).   blender -b ... -P _under_road_scene.py -- KIT MODE OUT"""
import hashlib
import json
import os
import sys

import bpy
import numpy as np

kit, mode, out = sys.argv[sys.argv.index('--') + 1:][:3]
sys.path.insert(0, kit)
from flora import under  # noqa: E402

HALF, L, W = 2.0, 40.0, 12.0      # the road's half width, the length of the strip, how far the land reaches to each side
CELL = 0.45                       # the cell a Ground takes by itself for a kilometre by 60 m


def height(x, y):
    """A road that climbs 8 in 100 along a hillside that falls 5 in 100 across it, with a gentle roll."""
    return 0.08 * y + 0.05 * x + 0.04 * np.sin(x / 3.1) * np.cos(y / 4.3)


def strip(name, x0, x1, step=0.25):
    xs, ys = np.arange(x0, x1 + 1e-6, step), np.arange(0.0, L + 1e-6, step)
    X, Y = np.meshgrid(xs, ys)
    V = np.stack([X.ravel(), Y.ravel(), height(X.ravel(), Y.ravel())], -1)
    nx, ny = len(xs), len(ys)
    i = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], np.stack([i, i + 1, i + nx + 1, i + nx], -1).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build():
    """The land to both sides of a road that is not part of it (a hole in the ground), and two layers of grass."""
    grounds = [strip('land_left', -W, -HALF), strip('land_right', HALF, W)]
    bpy.context.view_layer.update()
    line = np.stack([np.zeros(21), np.linspace(-1.0, L + 1.0, 21)], -1)
    G = under.Ground(grounds, passes=[line], pass_width=2 * HALF, cell=CELL)
    fields = under.cover(G, [under.layer('grass', [('turf', 1)], 30.0, 'even'), under.layer('long', [('seedgrass', 1)], 4.0, 'even')], seed=3)
    return G, fields


def points(ob):
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3).astype(float)


def node(G, grid, x, y):
    return float(grid[int(round((y - G.bounds[1]) / G.cell)), int(round((x - G.bounds[0]) / G.cell))])


def measure(G, fields):
    rows, allp = [], []
    for ob in fields:
        p = points(ob)
        dev = np.abs(p[:, 2] + ob['under_sink'] - height(p[:, 0], p[:, 1]))
        beside = np.abs(p[:, 0]) - HALF < 0.45                       # in the cell beside the road
        ends = beside & ((p[:, 1] < 8.0) | (p[:, 1] > L - 8.0))      # where the ground is far from its mean height
        middle = beside & (np.abs(p[:, 1] - L / 2) < 8.0)            # where it is at its mean height
        rows.append(dict(layer=ob['under_layer'], n=len(p), dev=float(dev.max()), dev_beside=float(dev[beside].max()) if beside.any() else -1.0,
                         ends=int(ends.sum()), middle=int(middle.sum()), on_road=int((np.abs(p[:, 0]) < HALF - 0.02).sum())))
        allp.append(p)
    beside = []
    for y in (3.0, L / 2, L - 3.0):                                  # what the ground says of itself 0.3 m off the road's edge
        for x in (-HALF - 0.3, HALF + 0.3):
            n = G.normal(np.array([[x, y]]))[0]
            beside.append(dict(y=y, x=x, slope=float(np.degrees(np.arccos(np.clip(n[2], -1, 1)))), hollow=node(G, G.hollow, x, y),
                               basin=node(G, G.basin, x, y), wetpot=node(G, G.wetpot, x, y),
                               height=float(G.height(np.array([[x, y]]))[0]), true=float(height(x, y))))
    return dict(fields=rows, beside=beside, tolerance=under.TOLERANCE_M, cell=G.cell,
                hash=hashlib.sha256(np.round(np.concatenate(allp), 4).tobytes()).hexdigest()[:16])


res = {}
if mode == 'road':
    res = measure(*build())
elif mode == 'again':
    # one Blender, two scenes: what was made for the first is gone with it and must be made again, not looked up
    first = measure(*build())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    res = dict(first=first, second=measure(*build()))
    a = under.make('turf', seed=1)
    for ob in list(bpy.data.objects):                                # a scene that clears itself and builds anew
        bpy.data.objects.remove(ob)
    b = under.make('turf', seed=1)
    res['made_again'] = [len(b['lods']), all(o.name in bpy.data.objects for o in b['lods']), a['tris'] == b['tris']]

with open(os.path.join(out, mode + '.json'), 'w') as f:
    json.dump(res, f)
