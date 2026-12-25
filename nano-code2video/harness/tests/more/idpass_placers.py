# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sides of a hall put down the same square seat. The left uses collection instances, one nested,
and the right uses Geometry Nodes. Each square is exactly 16 pixels on a side in the overhead view.
Then the source stands in the scene under a third name, is linked from a library, and the copies are
realized or made from a generated mesh: who placed a copy still decides whose it is. A copy placed by
an object of no package counts for its source once that is named for one (kit/idpass.py id_material)."""
import sys
from pathlib import Path

if '--' not in sys.argv:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
    from fixture import blend, tree
    log = blend(str(Path(__file__).resolve()), tree / 'kit')
    assert 'instances passed' in log, log[-1500:]
    print('idpass_placers ok')
    raise SystemExit

import bpy
import numpy as np
sys.path.insert(0, sys.argv[-1])
import idpass

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
sc.render.resolution_x = sc.render.resolution_y = 128
bpy.ops.object.camera_add(location=(0, 0, 10))
sc.camera = bpy.context.object
sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 8

seats = bpy.data.collections.new('seats')
square = bpy.data.meshes.new('seat')
square.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
source = bpy.data.objects.new('seat', square)
source.pass_index = 3               # the source has its own unrelated index and is outside the scene
seats.objects.link(source)


def place(name, row, x, y, dest=sc.collection):
    ob = bpy.data.objects.new(name, None)
    ob.instance_type, ob.instance_collection = 'COLLECTION', row
    ob.location = (x, y, 0)
    dest.objects.link(ob)
    return ob


row = bpy.data.collections.new('row')
place('nested', seats, 0, 0, row)
place('LEFT_front', seats, -2, -2)
place('LEFT_back', row, -2, 2)
place('LEFT_hidden', seats, -2, 0).hide_render = True
place('unassigned', seats, 0, 0)

me = bpy.data.meshes.new('points')
me.from_pydata([(2, y, 0) for y in (-2, 0, 2)], [], [])
me.attributes.new('pass_index', 'INT', 'POINT').data.foreach_set('value', [3, 3, 3])
ob = bpy.data.objects.new('RIGHT_rows', me)
sc.collection.objects.link(ob)
ng = bpy.data.node_groups.new('rows', 'GeometryNodeTree')
for side in ('INPUT', 'OUTPUT'):
    ng.interface.new_socket('Geometry', in_out=side, socket_type='NodeSocketGeometry')
inst = ng.nodes.new('GeometryNodeInstanceOnPoints')
info = ng.nodes.new('GeometryNodeCollectionInfo')
info.inputs['Collection'].default_value = seats
info.inputs['Separate Children'].default_value = True
inst.inputs['Pick Instance'].default_value = True
ng.links.new(ng.nodes.new('NodeGroupInput').outputs[0], inst.inputs['Points'])
ng.links.new(info.outputs[0], inst.inputs['Instance'])
ng.links.new(inst.outputs[0], ng.nodes.new('NodeGroupOutput').inputs[0])
ob.modifiers.new('rows', 'NODES').node_group = ng
roof = bpy.data.objects.new('ROOF_panel', square)
roof.location = (2, 0, 1)            # one regularly parented object covering one instance
roof.parent = ob
sc.collection.objects.link(roof)

names = ['other', 'LEFT', 'RIGHT', 'ROOF']


def label(o):
    return next((i for i, name in enumerate(names) if o.name.startswith(name + '_')), 0)


idpass.prepare(sc)
stats, ids = idpass.count(sc, 'hall.exr', names, label, 128, 128)
assert ids[32::32, 32::32].tolist() == [[1, -1, 2], [-1, 0, 3], [1, -1, 2]], stats
for k, n in zip(names, [1, 2, 2, 1]):
    assert stats['by_package'][k] == dict(pixel_share=n / 64, pieces_ge_64px=n), stats
assert stats['empty_share'] == 1 - 6 / 64 and stats['pieces_ge_64px'] == 6, stats
assert source.pass_index == 3
# The motion mask and the target probe classify the placing objects by different rules.
_, moving = idpass.count(sc, 'moving.exr', ['still', 'moving'], lambda o: int(o == ob), 128, 128)
assert np.array_equal(moving == 1, ids == 2)

# Now the source itself is on screen and belongs to a third package. Its placements stay put.
source.name, source.location.y = 'ROOF_regular', -3
seats.instance_offset = source.location
sc.collection.children.link(seats)
ids[104:120, 56:72] = 3
ids[56:72, 56:72] = 3      # the copy that `unassigned` places: of no package itself, so it counts for its source


def same():
    res, again = idpass.count(sc, 'hall.exr', names, label, 128, 128)
    assert np.array_equal(again, ids) and res['pieces_ge_64px'] == 7, res


same()
path = str(Path('prototype.blend').resolve())
bpy.data.libraries.write(path, {seats})
with bpy.data.libraries.load(path, link=True) as (_, dest):
    dest.collections = [seats.name]
bpy.data.objects['LEFT_front'].instance_collection = dest.collections[0]
same()

# A realized copy and an instance made from a generated primitive have the same owner.
realize = ng.nodes.new('GeometryNodeRealizeInstances')
output = next(n for n in ng.nodes if n.type == 'GROUP_OUTPUT')
ng.links.new(inst.outputs[0], realize.inputs[0])
ng.links.new(realize.outputs[0], output.inputs[0])
same()
grid = ng.nodes.new('GeometryNodeMeshGrid')
grid.inputs['Vertices X'].default_value = grid.inputs['Vertices Y'].default_value = 2
inst.inputs['Pick Instance'].default_value = False
ng.links.new(grid.outputs[0], inst.inputs['Instance'])
ng.links.new(inst.outputs[0], output.inputs[0])
same()
print('instances passed')
