# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two copies of one tile. The names come from a 96 by 96 grid on Blender 4.5.17: Object Info Random
gave 0.03534930 and 0.03534933, equal at the six places of the ID count. Each owner has one visible tile."""
import sys
from pathlib import Path

if '--' not in sys.argv:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
    from fixture import blend, tree
    log = blend(str(Path(__file__).resolve()), tree / 'kit')
    assert 'pieces passed' in log, log[-1500:]
    print('idpass_pieces ok')
    raise SystemExit

import bpy
sys.path.insert(0, sys.argv[-1])
import idpass

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
sc.render.resolution_x = sc.render.resolution_y = 64
bpy.ops.object.camera_add(location=(0, 0, 5))
sc.camera = bpy.context.object
sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 4
tile = bpy.data.meshes.new('tile')
tile.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
for name, x in [('WEST_7015', -1), ('EAST_7004', 1)]:
    o = bpy.data.objects.new(name, tile)
    o.location.x = x
    sc.collection.objects.link(o)
idpass.prepare(sc)
names = ['other', 'WEST', 'EAST']
stats, _ = idpass.count(sc, 'tiles.exr', names, lambda o: names.index(o.name.split('_')[0]), 64, 64)
assert stats['pieces_ge_64px'] == 2 and stats['mid_3_10m'] == 2, stats
for side in ('WEST', 'EAST'):
    assert stats['by_package'][side] == dict(pixel_share=1 / 16, pieces_ge_64px=1), stats
print('pieces passed')
