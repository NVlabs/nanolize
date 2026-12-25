# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Wind in trees and other plants: movement that lives in the file (Geometry Nodes that read the scene's time).

    import sys; sys.path.insert(0, "/home/c2v/kit"); from flora import trees, wind

    wind.sway([placed], strength=0.4, gust=0.5, seed=1)         # placed = trees.place(t)
    wind.sway([field], strength=0.4)                           # an object that instances trees (a scatter)
    wind.still(objects)                                        # takes it off again

What moves, and how: a trunk bends from its foot, barely (about 1 % of its height at strength 1); a branch bobs
and swings slowly about the point where it leaves the trunk, the more the further out; twigs and leaves tremble
fast and small. A gust is a patch of stronger wind that travels with the wind's direction, so a stand answers
as a wave: each object takes its share from where it stands. All of it comes from smooth noise, never from a
sine, so nothing repeats and nothing reads as a machine.

A tree's mesh tells the wind what it needs in two point attributes (trees.py writes them; any other plant may):
`wind_pivot` (the base of the branch a point belongs to) and `wind` (lever: metres out on that branch, squared
over its length; phase: 0..1, one per branch; flutter: 0 for wood .. 1 for the tip of a leaf). A mesh without
them only bends with its height.

An object that instances plants (Instance on Points) cannot bend each copy, so there every copy is tilted about
its own foot by the gust at its place, and the plants it instances get the branch and leaf movement themselves
(sway finds them through the instancing nodes). Copies of one individual then move alike in their branches,
each with its own tilt.

No Python runs at render time: the modifiers are ordinary node groups. Motion blur sees the movement (Cycles
blurs deforming meshes). Tested on Blender 4.5.17.
"""
import math

import bpy

PREFIX = 'FLORA_'
NAME = PREFIX + 'wind'
INPUTS = (('Strength', 0.4), ('Gust', 0.5), ('Direction', 0.0), ('Speed', 6.0), ('Height', 10.0), ('Seed', 0.0), ('Trunk', 1.0))


class _G:
    """Short ways to make nodes in a geometry node group."""

    def __init__(self, ng):
        self.ng, self.x = ng, -2000

    def new(self, kind, **props):
        n = self.ng.nodes.new(kind)
        self.x += 45
        n.location = (self.x, (len(self.ng.nodes) % 8) * -170)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if hasattr(v, 'is_linked'):
            self.ng.links.new(v, sock)
        elif isinstance(v, (tuple, list)):
            sock.default_value = tuple(v)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def vec(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT') else 'Vector']

    def xyz(self, x=0.0, y=0.0, z=0.0):
        n = self.new('ShaderNodeCombineXYZ')
        self.put(n.inputs[0], x), self.put(n.inputs[1], y), self.put(n.inputs[2], z)
        return n.outputs[0]

    def noise(self, vector, w, scale=1.0, detail=1.0, colour=True):
        """Smooth noise in four dimensions (the fourth is time), as a value about 0.5 or as three of them, centred."""
        n = self.new('ShaderNodeTexNoise', noise_dimensions='4D')
        self.put(n.inputs['Vector'], vector), self.put(n.inputs['W'], w)
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, 0.5
        if not colour:
            return n.outputs[0]
        return self.vec('SUBTRACT', n.outputs[1], (0.5, 0.5, 0.5))


def _group(name):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for label, default in INPUTS:
        s = ng.interface.new_socket(label, in_out='INPUT', socket_type='NodeSocketFloat')
        s.default_value = default
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    g = _G(ng)
    gi, go = g.new('NodeGroupInput'), g.new('NodeGroupOutput')
    return ng, g, gi, go


def _gust(g, gi, place, t):
    """The wind's strength at a place: the steady part and a patch of noise that travels downwind. Returns
    (strength there, the wind's direction as a vector)."""
    d = g.xyz(g.math('COSINE', gi.outputs['Direction']), g.math('SINE', gi.outputs['Direction']), 0.0)
    moved = g.vec('SUBTRACT', place, g.vec('SCALE', d, scale=g.math('MULTIPLY', gi.outputs['Speed'], t)))
    patch = g.noise(moved, gi.outputs['Seed'], scale=0.04, detail=1.0, colour=False)
    k = g.math('MAXIMUM', g.math('MULTIPLY_ADD', g.math('SUBTRACT', patch, 0.5), g.math('MULTIPLY', gi.outputs['Gust'], 3.2), 1.0), 0.15)
    return g.math('MULTIPLY', gi.outputs['Strength'], k), d


def _lean(g, gi, place, t, a, d):
    """Which way and how far a trunk at `place` leans: downwind, and a slow wander about that."""
    slow = g.noise(g.vec('ADD', g.vec('SCALE', place, scale=0.13), g.xyz(gi.outputs['Seed'], 0.0, 0.0)), g.math('MULTIPLY', t, 0.35), scale=1.0, detail=1.0)
    flat = g.vec('MULTIPLY', slow, (1.0, 1.0, 0.0))
    return g.vec('SCALE', g.vec('ADD', g.vec('SCALE', d, scale=0.6), g.vec('SCALE', flat, scale=1.6)), scale=a)


def _self(g):
    info = g.new('GeometryNodeObjectInfo', transform_space='ORIGINAL')
    g.put(info.inputs['Object'], g.new('GeometryNodeSelfObject').outputs[0])
    return info


def _local(g, info, vector):
    # Set Position and Rotate Instances both take vectors in the modifier owner's axes.
    inv = g.new('FunctionNodeInvertRotation')
    g.put(inv.inputs[0], info.outputs['Rotation'])
    rotate = g.new('FunctionNodeRotateVector')
    g.put(rotate.inputs['Vector'], vector)
    g.put(rotate.inputs['Rotation'], inv.outputs[0])
    return rotate.outputs[0]


def _bend_group():
    """The group that bends one plant: trunk, branches, twigs and leaves."""
    ng = bpy.data.node_groups.get(NAME)
    if ng is not None:
        return ng
    ng, g, gi, go = _group(NAME)
    t = g.new('GeometryNodeInputSceneTime').outputs['Seconds']
    me = _self(g)
    place = me.outputs['Location']
    a, d = _gust(g, gi, place, t)
    pos = g.new('GeometryNodeInputPosition').outputs[0]
    piv = g.new('GeometryNodeInputNamedAttribute', data_type='FLOAT_VECTOR')
    piv.inputs['Name'].default_value = 'wind_pivot'
    wn = g.new('GeometryNodeInputNamedAttribute', data_type='FLOAT_VECTOR')
    wn.inputs['Name'].default_value = 'wind'
    sep = g.new('ShaderNodeSeparateXYZ')
    g.ng.links.new(wn.outputs[0], sep.inputs[0])
    lever, phase, flutter = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    # the trunk: a bend that grows with the square of the height
    sz = g.new('ShaderNodeSeparateXYZ')
    g.ng.links.new(pos, sz.inputs[0])
    rel = g.math('DIVIDE', g.math('MAXIMUM', sz.outputs[2], 0.0), g.math('MAXIMUM', gi.outputs['Height'], 0.1))
    reach = g.math('MULTIPLY', g.math('MULTIPLY', g.math('MULTIPLY', rel, rel), gi.outputs['Height']), g.math('MULTIPLY', gi.outputs['Trunk'], 0.012))
    off = g.vec('SCALE', _local(g, me, _lean(g, gi, place, t, a, d)), scale=reach)
    # a branch: slow, about its own base, with its own rhythm; up and down more than sideways, and pushed downwind
    where = g.vec('ADD', g.vec('SCALE', piv.outputs[0], scale=0.7), g.xyz(g.math('MULTIPLY', phase, 31.0), gi.outputs['Seed'], 0.0))
    bob = g.vec('MULTIPLY', g.noise(where, g.math('MULTIPLY', t, 0.9), scale=1.0, detail=1.0), (1.0, 1.0, 1.6))
    bob = g.vec('ADD', bob, g.vec('SCALE', _local(g, me, d), scale=0.3))
    off = g.vec('ADD', off, g.vec('SCALE', bob, scale=g.math('MULTIPLY', g.math('MULTIPLY', lever, a), 0.06)))
    # twigs and leaves: a slow swing that neighbours share and a fast tremble of each
    swing = g.noise(g.vec('SCALE', pos, scale=2.0), g.math('MULTIPLY', t, 2.2), scale=1.0, detail=0.0)
    tremble = g.noise(g.vec('SCALE', pos, scale=11.0), g.math('MULTIPLY', t, 6.0), scale=1.0, detail=0.0)
    loose = g.vec('ADD', g.vec('SCALE', swing, scale=0.12), g.vec('SCALE', tremble, scale=0.03))
    off = g.vec('ADD', off, g.vec('SCALE', loose, scale=g.math('MULTIPLY', flutter, g.math('ADD', a, g.math('MULTIPLY', gi.outputs['Strength'], 0.3)))))
    sp = g.new('GeometryNodeSetPosition')
    g.ng.links.new(gi.outputs['Geometry'], sp.inputs['Geometry'])
    g.ng.links.new(off, sp.inputs['Offset'])
    g.ng.links.new(sp.outputs[0], go.inputs[0])
    return ng


def _tilt_group():
    """The group that tilts every instance about its own foot by the wind at its place."""
    ng = bpy.data.node_groups.get(NAME + '_stand')
    if ng is not None:
        return ng
    ng, g, gi, go = _group(NAME + '_stand')
    t = g.new('GeometryNodeInputSceneTime').outputs['Seconds']
    pos = g.new('GeometryNodeInputPosition').outputs[0]
    me = _self(g)
    world = g.new('FunctionNodeTransformPoint')
    g.put(world.inputs['Vector'], pos)
    g.put(world.inputs['Transform'], me.outputs['Transform'])
    place = world.outputs[0]
    a, d = _gust(g, gi, place, t)
    lean = g.vec('SCALE', _lean(g, gi, place, t, a, d), scale=g.math('MULTIPLY', gi.outputs['Trunk'], 0.012))
    rot = g.new('FunctionNodeAxisAngleToRotation')
    axis = g.vec('CROSS_PRODUCT', (0.0, 0.0, 1.0), lean)
    g.ng.links.new(_local(g, me, axis), rot.inputs['Axis'])
    g.ng.links.new(g.vec('LENGTH', lean), rot.inputs['Angle'])
    ri = g.new('GeometryNodeRotateInstances')
    ri.inputs['Local Space'].default_value = False
    g.ng.links.new(gi.outputs['Geometry'], ri.inputs['Instances'])
    g.ng.links.new(rot.outputs[0], ri.inputs['Rotation'])
    g.ng.links.new(pos, ri.inputs['Pivot Point'])
    g.ng.links.new(ri.outputs[0], go.inputs[0])
    return ng


def _set(md, values):
    for it in md.node_group.interface.items_tree:
        if getattr(it, 'item_type', '') == 'SOCKET' and it.in_out == 'INPUT' and it.name in values:
            md[it.identifier] = float(values[it.name])


def _sources(ob):
    """Follow rendered geometry back to the Instance inputs. An Object Info node may
    also be a camera, a position reference or the ground that supplies the points."""
    sources, seen = set(), set()
    instancer = False

    def take(value):
        if isinstance(value, bpy.types.Object):
            sources.add(value)
        elif isinstance(value, bpy.types.Collection):
            sources.update(value.all_objects)

    def matching(sockets, key):
        return next((s for s in sockets if s.identifier == key), None)

    def follow(sock, stack, prototype=False):
        nonlocal instancer
        if sock is None:
            return
        if not sock.is_linked and sock.type in ('OBJECT', 'COLLECTION'):
            take(sock.default_value)
        for link in sock.links:
            if link.is_muted:
                continue
            n, output = link.from_node, link.from_socket
            key = (stack, output, prototype)
            if key in seen:
                continue
            seen.add(key)
            if n.type == 'GROUP_INPUT':
                if len(stack) > 1:
                    follow(matching(stack[-1].inputs, output.identifier), stack[:-1], prototype)
                elif output.type in ('OBJECT', 'COLLECTION'):
                    take(stack[0].get(output.identifier))
            elif n.type == 'GROUP' and n.node_tree:
                for end in n.node_tree.nodes:
                    if end.type == 'GROUP_OUTPUT' and end.is_active_output:
                        follow(matching(end.inputs, output.identifier), stack + (n,), prototype)
            elif n.bl_idname == 'GeometryNodeInstanceOnPoints':
                instancer = True
                follow(n.inputs['Instance'], stack, True)
            elif n.bl_idname in ('GeometryNodeObjectInfo', 'GeometryNodeCollectionInfo'):
                if prototype or n.bl_idname == 'GeometryNodeCollectionInfo' or n.inputs['As Instance'].default_value:
                    instancer = True
                    follow(n.inputs[0], stack, True)
            elif n.bl_idname != 'GeometryNodeRealizeInstances':
                for inp in n.inputs:
                    if inp.type == output.type:
                        follow(inp, stack, prototype)

    for md in ob.modifiers:
        if md.type != 'NODES' or md.node_group is None or md.node_group.name.startswith(NAME):
            continue
        for end in md.node_group.nodes:
            if end.type == 'GROUP_OUTPUT' and end.is_active_output:
                for sock in end.inputs:
                    if sock.type == 'GEOMETRY':
                        follow(sock, (md,))
    return instancer, sorted((o for o in sources if o.type == 'MESH' and o != ob), key=lambda o: o.name)


def _height(ob):
    return max(0.3, max((c[2] for c in ob.bound_box), default=1.0))


def _modifier(ob, group, values):
    md = ob.modifiers.get(NAME)
    if md is None:
        md = ob.modifiers.new(NAME, 'NODES')
    md.node_group = group
    _set(md, values)
    return md


def _in_blur(ob, on):
    """Whether the renderer draws this object's change of shape within a frame (Cycles' deformation motion blur)."""
    try:
        ob.cycles.use_deform_motion = bool(on)
    except AttributeError:                          # a Blender without Cycles
        pass


def sway(objects, strength=0.4, gust=0.5, seed=0, direction_deg=0.0, speed=6.0, blur=True):
    """Let the wind move these objects. Returns the modifiers it made.

    objects        trees (what trees.make returned in 'lods', or copies made by trees.place), any other mesh, or
                   objects that instance plants.
    strength       0 still air .. 0.2 a light air (leaves move) .. 0.4 a breeze (twigs and small branches move) ..
                   0.7 a fresh wind (branches swing, small trees sway) .. 1 a gale.
    gust           0 steady .. 1 very gusty: how much the strength rises and falls as patches of wind pass.
    seed           another number, another wind.
    direction_deg  where the wind blows to, as a compass angle from +X towards +Y.
    speed          metres per second at which the gusts travel.
    blur           False: the wind moves the trees from frame to frame as before but is left out of the motion
                   blur. Where the camera itself travels fast the wind's few centimetres are lost in the blur of
                   its own motion, and a frame of a wood then takes about a fifth less time.

    The numbers stay on the modifier (Strength, Gust, ...), where they can be keyed: a wind that rises during a
    shot is two keys on Strength.
    """
    values = dict(Strength=strength, Gust=gust, Direction=math.radians(direction_deg), Speed=speed, Seed=float(seed) * 7.31)
    made, done = [], set()
    for ob in objects:
        if ob is None or ob.name in done or ob.type != 'MESH':
            continue
        done.add(ob.name)
        instancer, sources = _sources(ob)
        if instancer:
            for src in sources:
                if src.name not in done:
                    done.add(src.name)
                    made.append(_modifier(src, _bend_group(), dict(values, Height=_height(src), Trunk=0.0)))
                    _in_blur(src, blur)
            made.append(_modifier(ob, _tilt_group(), dict(values, Trunk=1.0)))
        else:
            made.append(_modifier(ob, _bend_group(), dict(values, Height=_height(ob), Trunk=1.0)))
        _in_blur(ob, blur)
    return made


def still(objects):
    """Remove wind from these objects. Fields sharing a source also share its branch motion."""
    stand = bpy.data.node_groups.get(NAME + '_stand')
    bend = bpy.data.node_groups.get(NAME)
    sources = set()
    for ob in objects:
        md = ob.modifiers.get(NAME) if ob is not None else None
        if md is None or md.type != 'NODES' or not md.node_group:
            continue
        if md.node_group == stand:
            sources.update(_sources(ob)[1])
        if md.node_group in (stand, bend):
            ob.modifiers.remove(md)
    if not sources:
        return
    # A source may be used by several fields. Remove its bend only after the last one.
    for ob in bpy.data.objects:
        md = ob.modifiers.get(NAME)
        if md and md.type == 'NODES' and md.node_group == stand:
            sources.difference_update(_sources(ob)[1])
    for src in sources:
        md = src.modifiers.get(NAME)
        if md and md.type == 'NODES' and md.node_group == bend:
            trunk = bend.interface.items_tree['Trunk']
            if md.get(trunk.identifier) == 0.0:
                src.modifiers.remove(md)
