# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A small shot for the tests of the mesh view and of the variant driver: a lighthouse on a
cove. It has what a mesh view must cope with: a terrain, a scatter of instanced trees (geometry nodes), grass as
hair, a bank of fog (a volume), panes of glass, water that transmits, a boat the contract would name, and a camera
that travels with motion blur and depth of field.

    blender -b --factory-startup -P _cove.py -- OUT.blend [small|big] [FRAMES] [W H]

small: a few hundred trees, for a CPU; big: thousands, for a look at a real frame on a GPU."""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

a = sys.argv[sys.argv.index('--') + 1:]
OUT, BIG = a[0], len(a) > 1 and a[1] == 'big'
FRAMES = int(a[2]) if len(a) > 2 else 24
W, H = (int(a[3]), int(a[4])) if len(a) > 4 else (3840, 2160)
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
COL = bpy.data.collections.new('AA')
BOAT = bpy.data.collections.new('BB_boat')
for c in (COL, BOAT):
    sc.collection.children.link(c)


def material(name, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    build(nt, nt.nodes.new('ShaderNodeOutputMaterial'))
    return m


def principled(colour, rough=0.6, **more):
    def build(nt, out):
        p = nt.nodes.new('ShaderNodeBsdfPrincipled')
        p.inputs['Base Color'].default_value = colour + (1,)
        p.inputs['Roughness'].default_value = rough
        for k, v in more.items():
            p.inputs[k].default_value = v
        nt.links.new(p.outputs[0], out.inputs['Surface'])
    return build


def glass(nt, out):
    g = nt.nodes.new('ShaderNodeBsdfGlass')
    nt.links.new(g.outputs[0], out.inputs['Surface'])


def fog(nt, out):
    v = nt.nodes.new('ShaderNodeVolumePrincipled')
    v.inputs['Density'].default_value = 0.02
    nt.links.new(v.outputs[0], out.inputs['Volume'])


M = dict(land=material('AA_land', principled((0.20, 0.26, 0.12))), rock=material('AA_rock', principled((0.3, 0.3, 0.32))),
         wall=material('AA_wall', principled((0.85, 0.83, 0.78))), red=material('AA_red', principled((0.6, 0.08, 0.05))),
         pane=material('AA_pane', glass), water=material('AA_water', principled((0.02, 0.1, 0.12), 0.05, **{'Transmission Weight': 1.0})),
         leaf=material('AA_leaf', principled((0.08, 0.22, 0.06))), bark=material('AA_bark', principled((0.2, 0.13, 0.08))),
         fog=material('AA_fog', fog), hull=material('BB_hull', principled((0.1, 0.2, 0.45), 0.3)),
         grass=material('AA_grass', principled((0.25, 0.4, 0.1))))


def obj(name, bm, mats, col=COL, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def height(x, y):
    """Hills behind a bay: below zero is under the water."""
    d = math.hypot(x - 10, y + 25)
    return 5.5 * noise.noise(Vector((x * 0.035, y * 0.035, 0.3))) + 2.2 * noise.noise(Vector((x * 0.11, y * 0.11, 1.7))) + 0.045 * (d - 34)


def terrain(n, size):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size)
    for v in bm.verts:
        v.co.z = height(v.co.x, v.co.y)
    return obj('AA_terrain', bm, [M['land']])


def tree():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.22, radius2=0.12, depth=2.4, matrix=__import__('mathutils').Matrix.Translation((0, 0, 1.2)))
    for f in bm.faces:
        f.material_index = 1
    for k, (z, r) in enumerate(((3.0, 1.5), (4.1, 1.15), (5.0, 0.75))):
        got = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=__import__('mathutils').Matrix.Translation((0.2 * (k - 1), 0.1 * k, z)))
        for v in got['verts']:
            for f in v.link_faces:
                f.material_index = 0
    ob = obj('AA_tree', bm, [M['leaf'], M['bark']])
    ob.hide_render = True                           # only its scattered copies are seen
    return ob


def scatter(land, what, density):
    g = bpy.data.node_groups.new('AA_scatter', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = g.nodes
    gin, gout = n.new('NodeGroupInput'), n.new('NodeGroupOutput')
    pos, sep, above = n.new('GeometryNodeInputPosition'), n.new('ShaderNodeSeparateXYZ'), n.new('ShaderNodeMath')
    above.operation = 'GREATER_THAN'
    above.inputs[1].default_value = 0.8
    dist = n.new('GeometryNodeDistributePointsOnFaces')
    dist.inputs['Density'].default_value = density
    info = n.new('GeometryNodeObjectInfo')
    info.inputs['Object'].default_value = what
    info.inputs['As Instance'].default_value = True
    size = n.new('FunctionNodeRandomValue')
    size.inputs[2].default_value, size.inputs[3].default_value = 0.6, 1.5      # the float pair of the node's Min and Max
    turn = n.new('FunctionNodeRandomValue')
    turn.data_type = 'FLOAT_VECTOR'
    turn.inputs[1].default_value = (0, 0, 6.283)
    inst, join = n.new('GeometryNodeInstanceOnPoints'), n.new('GeometryNodeJoinGeometry')
    for src, dst in ((pos.outputs[0], sep.inputs[0]), (sep.outputs['Z'], above.inputs[0]), (gin.outputs[0], dist.inputs['Mesh']),
                     (above.outputs[0], dist.inputs['Selection']), (dist.outputs['Points'], inst.inputs['Points']),
                     (info.outputs['Geometry'], inst.inputs['Instance']), (size.outputs[1], inst.inputs['Scale']),
                     (turn.outputs[0], inst.inputs['Rotation']), (gin.outputs[0], join.inputs[0]), (inst.outputs[0], join.inputs[0]),
                     (join.outputs[0], gout.inputs[0])):
        g.links.new(src, dst)
    land.modifiers.new('scatter', 'NODES').node_group = g


def lighthouse(at):
    T = __import__('mathutils').Matrix.Translation
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=2.2, radius2=1.4, depth=14, matrix=T((0, 0, 7)))
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1], cuts=9)
    tower = obj('AA_tower', bm, [M['wall']])
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=12, radius1=1.3, radius2=1.3, depth=2.2, matrix=T((0, 0, 15.3)))
    lantern = obj('AA_lantern', bm, [M['pane']], smooth=False)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=1.7, radius2=0.05, depth=1.6, matrix=T((0, 0, 17.2)))
    roof = obj('AA_roof', bm, [M['red']], smooth=False)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=40, radius1=1.9, radius2=1.9, depth=0.9, matrix=T((0, 0, 14.4)))
    rail = obj('AA_rail', bm, [M['red']])
    for ob in (tower, lantern, roof, rail):
        ob.location = at
    return tower


def boat(at):
    T = __import__('mathutils').Matrix
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1.0, matrix=T.Diagonal((2.6, 0.9, 0.7, 1)))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.05], context='VERTS')
    hull = obj('BB_boat_hull', bm, [M['hull']], col=BOAT)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.05, radius2=0.03, depth=3.2, matrix=T.Translation((0.3, 0, 1.6)))
    mast = obj('BB_boat_mast', bm, [M['wall']], col=BOAT)
    mast.parent = hull
    hull.location = at
    hull.keyframe_insert('location', frame=1)
    hull.location = (at[0] + 2.5, at[1] + 0.6, at[2])
    hull.keyframe_insert('location', frame=FRAMES)
    return hull


land = terrain(160 if BIG else 48, 70)
scatter(land, tree(), 0.9 if BIG else 0.05)
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=90 if BIG else 24, y_segments=90 if BIG else 24, size=70)
water = obj('AA_water', bm, [M['water']])
home = (22.0, -6.0, height(22.0, -6.0) - 0.3)
tower = lighthouse(home)
hull = boat((6.0, -24.0, 0.05))
bm = bmesh.new()                                    # grass on the slope under the camera, as hair
bmesh.ops.create_grid(bm, x_segments=12, y_segments=12, size=3.5)
for v in bm.verts:                                  # a low mound that stands out of the water in front of the camera
    v.co.z = 0.75 - 0.06 * (v.co.x ** 2 + v.co.y ** 2)
patch = obj('AA_patch', bm, [M['land'], M['grass']])
patch.location = (0.5, -31.5, 0)
ps = patch.modifiers.new('grass', 'PARTICLE_SYSTEM').particle_system.settings
ps.type, ps.count, ps.hair_length, ps.material = 'HAIR', 30000 if BIG else 1500, 0.7, 2
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0, matrix=__import__('mathutils').Matrix.Diagonal((90, 60, 9, 1)))
bank = obj('AA_fogbank', bm, [M['fog']], smooth=False)
bank.location = (0, 10, 5)
bm = bmesh.new()                                    # a thing with no material at all
bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.8)
buoy = obj('AA_buoy', bm, [])
buoy.location = (-2.0, -30.0, 0.3)
bm = bmesh.new()                                    # and one that comes into the shot later: not rendered at the frame the file is saved at
bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.6)
late = obj('AA_late', bm, [])
late.location = (-4.0, -31.0, 1.5)
late.hide_render = True
late.keyframe_insert('hide_render', frame=1)
late.hide_render = False
late.keyframe_insert('hide_render', frame=3)

sun = bpy.data.objects.new('AA_sun', bpy.data.lights.new('AA_sun', 'SUN'))
sun.rotation_euler = (math.radians(58), 0, math.radians(35))
sun.data.energy = 4
COL.objects.link(sun)
world = bpy.data.worlds.new('AA_sky')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.45, 0.6, 0.8, 1)
sc.world = world

aim = bpy.data.objects.new('AA_aim', None)
aim.location = (home[0], home[1], home[2] + 9)
COL.objects.link(aim)
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
COL.objects.link(cam)
cam.data.lens = 28
cam.data.dof.use_dof, cam.data.dof.focus_object, cam.data.dof.aperture_fstop = True, aim, 5.6
look = cam.constraints.new('TRACK_TO')
look.target, look.track_axis, look.up_axis = aim, 'TRACK_NEGATIVE_Z', 'UP_Y'
for f, p in ((1, (-9.0, -52.0, 5.5)), (FRAMES, (-3.0, -47.0, 4.4))):
    cam.location = p
    cam.keyframe_insert('location', frame=f)
cam.data.keyframe_insert('lens', frame=1)
cam.data.lens = 32
cam.data.keyframe_insert('lens', frame=FRAMES)
sc.camera = cam
sc.frame_start, sc.frame_end = 1, FRAMES
r = sc.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = W, H, 100, 24
r.use_motion_blur, r.motion_blur_shutter = True, 0.5
sc.cycles.samples = 64
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print('COVE saved', OUT, 'objects', len(bpy.data.objects))
