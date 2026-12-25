# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Small, tested helpers for the three things reviews of earlier runs found weakest: surfaces that look too clean,
frames in which too little moves, and food that looks like plastic. Blender 4.5, bpy only.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import craft

Everything these functions make lives in the file (nodes, modifiers, keyframes with F-curve modifiers), so it
survives saving and the render farm, where Python is switched off. Each function is independent; read the
docstring, call it, then LOOK at a crop: the default numbers suit objects of 0.1 to 3 m seen from 0.5 to 10 m.

Surfaces:  vary(mat)  grime(mat)  wet(mat)  bevel(obj)  jitter(objs)
Motion:    sway(obj)  flicker(lamp)  flicker_socket(tree, socket)  drift(node_tree_or_obj, ...)  steam(...)
           (a camera or a vehicle that trembles: tremble.py, not sway and not sines)
Food:      dough(name)  broth(name)  glaze(mat)  wonton(...)  tuck(objs, vessel)  liquid(name, vessel, level, mat)
           bowl(...)  scallions(...)  flecks(...)  beads(...)  spoon(...)          (see cards/food.md)
"""
import math
import random

import bpy


# ------------------------------------------------------------------ plumbing
def principled(mat):
    """The Principled BSDF node of a material (made with nodes if it has none)."""
    if not mat.use_nodes:
        mat.use_nodes = True
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return None


def _source(nt, socket, kind='RGBA'):
    """The output socket that currently feeds `socket`; if it is not linked, a constant node with its value."""
    if socket.is_linked:
        return socket.links[0].from_socket
    if kind == 'RGBA':
        n = nt.nodes.new('ShaderNodeRGB')
        n.outputs[0].default_value = tuple(socket.default_value)
    else:
        n = nt.nodes.new('ShaderNodeValue')
        n.outputs[0].default_value = float(socket.default_value)
    return n.outputs[0]


def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _mix_color(nt, fac, a, b):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, (tuple, list)):
            sock.default_value = tuple(v) if len(v) == 4 else (*v, 1.0)
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def _noise(nt, scale, detail=3.0, seed=0.0, coords=None, dims='3D', rough=.55):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.noise_dimensions = dims
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if coords is None:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        coords = tc.outputs['Object']
    if seed:
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Location'].default_value = (seed * 13.7, seed * 7.3, seed * 3.1)
        nt.links.new(coords, mp.inputs['Vector'])
        coords = mp.outputs['Vector']
    nt.links.new(coords, n.inputs['Vector'])
    return n


# ------------------------------------------------------------------ surfaces
def vary(mat, hue=.02, value=.12, rough=.10, scale=5.0, seed=0.0):
    """No surface has one colour. Adds to a Principled material: a small hue and brightness shift per object (so
    forty stools of one material stop being forty identical stools), brightness and roughness mottling inside each
    object at two sizes. hue 0.02 = +-7 degrees; value and rough are half-ranges. Costs nothing measurable."""
    p = principled(mat)
    nt = mat.node_tree
    base = _source(nt, p.inputs['Base Color'])
    oi = nt.nodes.new('ShaderNodeObjectInfo')
    big = _noise(nt, scale, 4.0, seed)
    fine = _noise(nt, scale * 9, 2.0, seed + 1)
    hs = nt.nodes.new('ShaderNodeHueSaturation')
    # hue: 0.5 is "no change"
    nt.links.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', oi.outputs['Random'], .5), 2 * hue), .5), hs.inputs['Hue'])
    m = _math(nt, 'ADD', _math(nt, 'MULTIPLY', big.outputs['Fac'], .7), _math(nt, 'MULTIPLY', fine.outputs['Fac'], .3))
    per_obj = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', oi.outputs['Random'], .5), value)
    nt.links.new(_math(nt, 'ADD', _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', m, .5), 2 * value), 1.0), per_obj), hs.inputs['Value'])
    nt.links.new(base, hs.inputs['Color'])
    nt.links.new(hs.outputs['Color'], p.inputs['Base Color'])
    r0 = _source(nt, p.inputs['Roughness'], 'VALUE')
    nt.links.new(_math(nt, 'ADD', r0, _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', fine.outputs['Fac'], .5), 2 * rough), clamp=True), p.inputs['Roughness'])
    return mat


def grime(mat, color=(.035, .03, .026), amount=.6, height=.5, streaks=True, seed=0.0):
    """Dirt where dirt collects: a splash zone that fades out `height` metres above the ground (world Z = 0), blotches
    everywhere, and (streaks=True) thin vertical runs as under window sills. Darkens and dulls the surface."""
    p = principled(mat)
    nt = mat.node_tree
    base = _source(nt, p.inputs['Base Color'])
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    xyz = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Position'], xyz.inputs[0])
    low = _math(nt, 'SUBTRACT', 1.0, _math(nt, 'DIVIDE', xyz.outputs['Z'], max(height, 1e-3)), clamp=True)
    low = _math(nt, 'POWER', low, 1.6)
    blot = _noise(nt, 2.5, 5.0, seed + 2, coords=geo.outputs['Position'])
    mask = _math(nt, 'ADD', _math(nt, 'MULTIPLY', low, .9), _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', blot.outputs['Fac'], .45, clamp=True), .9), clamp=True)
    if streaks:
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (14.0, 14.0, .35)          # stretched along Z: runs
        nt.links.new(geo.outputs['Position'], mp.inputs['Vector'])
        st = _noise(nt, 1.0, 3.0, seed + 3, coords=mp.outputs['Vector'])
        run = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', st.outputs['Fac'], .56, clamp=True), 3.0, clamp=True)
        mask = _math(nt, 'MAXIMUM', mask, _math(nt, 'MULTIPLY', run, .7))
    mask = _math(nt, 'MULTIPLY', mask, amount, clamp=True)
    nt.links.new(_mix_color(nt, mask, base, color), p.inputs['Base Color'])
    r0 = _source(nt, p.inputs['Roughness'], 'VALUE')
    nt.links.new(_math(nt, 'ADD', r0, _math(nt, 'MULTIPLY', mask, .35), clamp=True), p.inputs['Roughness'])
    return mat


def wet(mat, puddles=.45, scale=.9, darken=.55, seed=0.0):
    """Wet ground: surfaces that face up get puddles (mirror-smooth, darker) in patches of about 1/scale metres;
    the rest is damp (darker, a little glossier). puddles 0..1 = share of the area under water, roughly."""
    p = principled(mat)
    nt = mat.node_tree
    base = _source(nt, p.inputs['Base Color'])
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    xyz = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Normal'], xyz.inputs[0])
    up = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', xyz.outputs['Z'], .75, clamp=True), 4.0, clamp=True)
    n = _noise(nt, scale, 3.0, seed + 5, coords=geo.outputs['Position'], rough=.45)
    edge = .5 + (puddles - .5) * .5
    pud = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', _math(nt, 'ADD', n.outputs['Fac'], edge - .5), .5, clamp=True), 14.0, clamp=True)
    pud = _math(nt, 'MULTIPLY', pud, up)
    dark = nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(base, dark.inputs['Color'])
    dark.inputs['Saturation'].default_value = 1.1
    nt.links.new(_math(nt, 'SUBTRACT', .8, _math(nt, 'MULTIPLY', pud, .8 - darken)), dark.inputs['Value'])
    nt.links.new(dark.outputs['Color'], p.inputs['Base Color'])
    r0 = _source(nt, p.inputs['Roughness'], 'VALUE')
    damp_r = _math(nt, 'MULTIPLY', r0, .7)
    mixr = nt.nodes.new('ShaderNodeMix')
    mixr.data_type = 'FLOAT'
    nt.links.new(pud, mixr.inputs[0])
    nt.links.new(damp_r, mixr.inputs[2])
    mixr.inputs[3].default_value = .015
    nt.links.new(mixr.outputs[0], p.inputs['Roughness'])
    # puddles are flat: fade whatever bump the material has
    if p.inputs['Normal'].is_linked:
        src = p.inputs['Normal'].links[0].from_node
        if src.type == 'BUMP':
            s0 = _source(nt, src.inputs['Strength'], 'VALUE')
            nt.links.new(_math(nt, 'MULTIPLY', s0, _math(nt, 'SUBTRACT', 1.0, pud)), src.inputs['Strength'])
    return mat


def bevel(obj, width=.002, segments=2, angle_deg=35.0):
    """Real edges are never sharp: they catch a line of light. Adds a small bevel (width in metres) and weighted
    normals. Use on everything the camera gets close to; +5 % render time measured, against +11 to 28 % for the
    Bevel shader node."""
    if obj.type != 'MESH':
        return obj
    b = obj.modifiers.new('craft_bevel', 'BEVEL')
    b.width, b.segments, b.limit_method, b.angle_limit = width, segments, 'ANGLE', math.radians(angle_deg)
    b.harden_normals = False
    w = obj.modifiers.new('craft_wn', 'WEIGHTED_NORMAL')
    w.keep_sharp = True
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def jitter(objs, seed=0, loc=.01, rot_deg=2.5, scale=.03, upright=True):
    """Nothing in a used place stands exactly in line. Moves each object by up to `loc` metres in the plane, turns it
    by up to `rot_deg` about Z (and a third of that about X and Y unless upright), scales it by +-scale."""
    rnd = random.Random(seed)
    for o in objs:
        o.location.x += rnd.uniform(-loc, loc)
        o.location.y += rnd.uniform(-loc, loc)
        o.rotation_euler.z += math.radians(rnd.uniform(-rot_deg, rot_deg))
        if not upright:
            o.rotation_euler.x += math.radians(rnd.uniform(-rot_deg, rot_deg) / 3)
            o.rotation_euler.y += math.radians(rnd.uniform(-rot_deg, rot_deg) / 3)
        s = 1 + rnd.uniform(-scale, scale)
        o.scale = (o.scale.x * s, o.scale.y * s, o.scale.z * s)
    return objs


# ------------------------------------------------------------------ motion (all of it lives in the file)
def curves(owner):
    """The F-curves of a datablock (an object, its data, a material's node tree; or of the datablock that owns a
    socket or a bone): those of its own slot of the action. An object and its data, or a material and its node
    tree, can share one action with a slot each; `action.fcurves` is then the first slot's curves only, so read
    curves through this."""
    idb = getattr(owner, 'id_data', None) or owner
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return []
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return list(ad.action.fcurves)
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return list(bag.fcurves)
    return []


def _fcurve(owner, path, index):
    for fc in curves(owner):
        if fc.data_path == path and (index is None or fc.array_index == index):
            return fc
    return None


def _noise_mod(fc, strength, scale, seed, depth=1):
    m = fc.modifiers.new('NOISE')
    m.strength, m.scale, m.phase, m.depth = strength, scale, seed * 17.31 + 1.0, depth
    return m


def sway(obj, path='rotation_euler', index=0, amplitude=.06, frames_per_swing=40.0, seed=0, frame=1):
    """Irregular, endless motion of one channel around its present value: a hanging lamp, laundry, a sign, a cable,
    a leaf. amplitude is the full swing (radians for rotations, metres for locations). Uses an F-curve Noise
    modifier, which is evaluated without Python. Call it twice with different index and seed for two axes."""
    obj.keyframe_insert(path, index=index, frame=frame)
    fc = _fcurve(obj, path, index)
    _noise_mod(fc, amplitude, frames_per_swing, seed)
    return fc


def flicker(lamp_obj, amount=.25, frames_per_change=5.0, seed=0, frame=1):
    """A lamp whose strength wanders by +-amount/2 of its value (0.25: a tired tube or a flame; 0.6: a failing
    sign). lamp_obj is a light object."""
    ld = lamp_obj.data
    ld.keyframe_insert('energy', frame=frame)
    fc = _fcurve(ld, 'energy', None)
    _noise_mod(fc, ld.energy * amount, frames_per_change, seed, depth=2)
    return fc


def flicker_socket(node_tree, socket, amount=.25, frames_per_change=5.0, seed=0, frame=1):
    """The same for a number in a node tree, for example the Emission Strength of a sign's material:
    flicker_socket(mat.node_tree, craft.principled(mat).inputs['Emission Strength'], 0.5)"""
    socket.keyframe_insert('default_value', frame=frame)
    fc = curves(node_tree)[-1]
    _noise_mod(fc, float(socket.default_value) * amount, frames_per_change, seed, depth=2)
    return fc


def drift(owner, path, index, per_frame, frame=1):
    """A value that grows steadily for ever (linear extrapolation): the offset of running water or rain ripples in
    a texture, the W of a 4D noise, the turning of a wheel. owner is whatever keyframe_insert works on: an object
    (path 'rotation_euler', index 1) or a node socket (path 'default_value'; index None for a number)."""
    idb = owner.id_data
    n0 = len(curves(idb))
    cur = getattr(owner, path)
    v0 = cur[index] if index is not None else cur
    owner.keyframe_insert(path, index=index if index is not None else -1, frame=frame)
    if index is not None:
        cur[index] = v0 + per_frame * 100
    else:
        setattr(owner, path, v0 + per_frame * 100)
    owner.keyframe_insert(path, index=index if index is not None else -1, frame=frame + 100)
    if index is not None:
        cur[index] = v0
    else:
        setattr(owner, path, v0)
    for fc in curves(idb)[n0:]:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    return idb


def steam(name, location, radius=.18, height=.7, density=2.2, rise_m_per_s=.25, collection=None, seed=0):
    """A column of steam over a pot or a bowl: a box with a volume material whose density is a noise that rises and
    churns, dense at the bottom, thin and wide at the top. Lit by whatever lamp is near (back light makes it read).
    Cost: a volume that covers a few percent of the frame adds a few seconds; one that fills the frame can double
    the frame time, so keep the box tight. Returns the object."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(location[0], location[1], location[2] + height / 2))
    ob = bpy.context.object
    ob.name = name
    ob.scale = (radius * 2.6, radius * 2.6, height)
    if collection is not None:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        collection.objects.link(ob)
    mat = bpy.data.materials.new(name + '_vol')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (.93, .93, .93, 1)
    vol.inputs['Anisotropy'].default_value = .35
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    tc = nt.nodes.new('ShaderNodeTexCoord')                    # object coordinates: -0.5 .. 0.5 in the box
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 1.0, height / (radius * 2.6))
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    noi = nt.nodes.new('ShaderNodeTexNoise')
    noi.noise_dimensions = '4D'
    noi.inputs['Scale'].default_value = 3.2
    noi.inputs['Detail'].default_value = 5.0
    noi.inputs['Roughness'].default_value = .6
    noi.inputs['Distortion'].default_value = .6
    nt.links.new(mp.outputs['Vector'], noi.inputs['Vector'])
    xyz = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], xyz.inputs[0])
    z01 = _math(nt, 'ADD', xyz.outputs['Z'], .5, clamp=True)
    r = _math(nt, 'SQRT', _math(nt, 'ADD', _math(nt, 'POWER', xyz.outputs['X'], 2.0), _math(nt, 'POWER', xyz.outputs['Y'], 2.0)))
    wide = _math(nt, 'ADD', .16, _math(nt, 'MULTIPLY', z01, .30))               # the column widens as it rises
    core = _math(nt, 'SUBTRACT', 1.0, _math(nt, 'DIVIDE', r, wide), clamp=True)
    fade = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, z01, clamp=True), _math(nt, 'MULTIPLY', z01, 12.0, clamp=True))
    wisp = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', noi.outputs['Fac'], .38, clamp=True), 2.6, clamp=True)
    d = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', core, fade), wisp), density * 10)
    nt.links.new(d, vol.inputs['Density'])
    ob.data.materials.append(mat)
    fps = bpy.context.scene.render.fps
    # the noise moves up through the box (location -Z) and churns (W)
    drift(mp.inputs['Location'], 'default_value', 2, -rise_m_per_s / fps / (radius * 2.6))
    noi.inputs['W'].default_value = seed * 3.7
    drift(noi.inputs['W'], 'default_value', None, .35 / fps)
    return ob


# ------------------------------------------------------------------ food
# Materials: dough  broth  glaze.   Things: wonton  tuck  liquid  bowl  scallions  flecks  beads  spoon.
# Sizes are in metres and real: a wonton is 4 to 6 cm long, a scallion ring 4 to 7 mm across. See cards/food.md.
def _mesh_object(name, verts, faces, collection=None, material=None, smooth=True, sharp_deg=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        if sharp_deg and hasattr(me, 'set_sharp_from_angle'):
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if material is not None:
        me.materials.append(material)
    return ob


def _world_tree(ob):
    """A BVH tree of an object as it is after its modifiers, in world coordinates."""
    from mathutils.bvhtree import BVHTree
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    mw = ev.matrix_world.copy()
    tree = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons])
    ev.to_mesh_clear()
    return tree


def _shadow_through(nt, p, color, amount):
    """Let part of the light through this surface for shadow rays (Cycles has no caustics worth using): what lies
    behind or inside a thin or clear thing is then lit, not black."""
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    lp = nt.nodes.new('ShaderNodeLightPath')
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value = (*color, 1)
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(_math(nt, 'MULTIPLY', lp.outputs['Is Shadow Ray'], amount), mix.inputs[0])
    nt.links.new(p.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return out


def dough(name, color=(.94, .82, .52), wet_coat=.6, thickness_mm=1.2, see_through=.3, inside=(.90, .46, .30),
          wrinkles=1.0, seed=0.0, lit_through=True):
    """Boiled wheat dough: wonton and dumpling wrappers, noodles, buns. What makes it read as dough and not as
    porcelain: light enters and comes back out (subsurface), so thin edges and folds glow against a back light; the
    wet coat is ROUGH and lies on a wrinkled surface (three sizes of bump, on the coat too), so the highlight breaks
    into many small ones; the colour is a pale egg yellow that differs from piece to piece; and what is inside
    shows. The inside shows in two ways: part of the light goes through the sheet (see_through, also for shadow
    rays, so the filling is lit), and where the mesh has a float attribute `under` (wonton() writes it: 1 where
    the sheet lies on the filling) the colour moves towards `inside`, in blotches. Use it on a closed mesh with real
    thickness (a sheet with Solidify); for solid things (noodles, buns) set see_through=0. Returns the material."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = principled(m)
    nt = m.node_tree
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'under'
    blot = _noise(nt, 240.0, 2.0, seed + 5)                      # pieces of the filling, about 4 mm
    u = _math(nt, 'MULTIPLY', at.outputs['Fac'], _math(nt, 'ADD', .35, _math(nt, 'MULTIPLY', blot.outputs['Fac'], 1.1)), clamp=True)
    u = _math(nt, 'MULTIPLY', u, min(1.0, see_through * 2.8), clamp=True)
    nt.links.new(_mix_color(nt, u, color, inside), p.inputs['Base Color'])
    p.inputs['Subsurface Weight'].default_value = 1.0
    p.inputs['Subsurface Radius'].default_value = (1.0, .62, .34)
    p.inputs['Subsurface Scale'].default_value = max(thickness_mm, .3) * .003       # metres; a few wall thicknesses
    p.inputs['Subsurface Anisotropy'].default_value = .2
    p.inputs['Roughness'].default_value = .42
    p.inputs['IOR'].default_value = 1.42
    # a loose single sheet (the tail) lets more through than the sheet that lies on the filling
    nt.links.new(_math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.25, _math(nt, 'MULTIPLY', at.outputs['Fac'], .55)), see_through, clamp=True),
                 p.inputs['Transmission Weight'])
    p.inputs['Coat Weight'].default_value = wet_coat
    p.inputs['Coat Roughness'].default_value = .11
    p.inputs['Coat IOR'].default_value = 1.33
    fine = _noise(nt, 1500.0, 2.0, seed)                         # the grain of flour, under a millimetre
    puck = _noise(nt, 430.0, 3.0, seed + 1)                      # puckers of the boiled skin, 2 mm
    fold = _noise(nt, 120.0, 4.0, seed + 2)                      # soft wrinkles, about a centimetre
    h = _math(nt, 'ADD', _math(nt, 'ADD', _math(nt, 'MULTIPLY', fine.outputs['Fac'], .12), _math(nt, 'MULTIPLY', puck.outputs['Fac'], .38)),
              _math(nt, 'MULTIPLY', fold.outputs['Fac'], .50))
    for sock, dist in ((p.inputs['Normal'], .0014), (p.inputs['Coat Normal'], .0006)):
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = .9
        b.inputs['Distance'].default_value = dist * wrinkles
        nt.links.new(h, b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], sock)
    if see_through > 0 and lit_through:
        _shadow_through(nt, p, (min(1.0, color[0] * 1.04), color[1], color[2] * .9), min(1.0, see_through * 1.7))
    vary(m, hue=.012, value=.07, rough=.07, scale=70.0, seed=seed)
    return m


def broth(name, color=(.87, .72, .36), depth_tint=10.0, ior=1.335, oil=.3, ripple=.3, cloudy=0.0, drift_mm_s=1.5, seed=0.0):
    """A clear soup, tea or water: a glass-like surface, colour that deepens with depth (absorption: `color` is the tint,
    depth_tint its strength per metre; the defaults return about 0.88 / 0.76 / 0.53 of the light from the bottom
    of a 5 cm deep bowl, a pale gold; 15 to 25 for a darker stock; depth_tint=0 gives water without colour), and shadows that let the light
    through, so that what lies under the surface is lit (without this you would need caustics). oil > 0 puts "eyes"
    of fat on the surface (share of the surface cells that hold one): flat lenses of 1 to 9 mm with a higher
    refractive index, which is what makes a broth a broth; they drift slowly (drift_mm_s). ripple is a slow swell
    of the surface (0.3 = 0.15 mm, enough to make the highlights live). cloudy adds scattering (3 = a light stock).
    Tea or water: oil=0. Use it on a closed mesh that fills the vessel (liquid() makes one). Measured: it needs
    transparent_max_bounces >= 8 (the Cycles default; with 2 the soup renders black) and 3 transmission bounces.
    Returns the material."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = principled(m)
    p.inputs['Base Color'].default_value = (1, 1, 1, 1)
    p.inputs['Transmission Weight'].default_value = 1.0
    p.inputs['Roughness'].default_value = 0.0
    p.inputs['IOR'].default_value = ior
    fps = bpy.context.scene.render.fps
    heights = []
    if oil > 0 or ripple > 0:
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['True Normal'], sep.inputs[0])
        top = _math(nt, 'GREATER_THAN', sep.outputs['Z'], .9)      # only the surface that faces up
        tc = nt.nodes.new('ShaderNodeTexCoord')
    if oil > 0:
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Location'].default_value = (seed * 1.7 + .31, seed * .9 + .17, 0)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        if drift_mm_s:
            drift(mp.inputs['Location'], 'default_value', 0, drift_mm_s * .001 / fps)
            drift(mp.inputs['Rotation'], 'default_value', 2, .012 / fps)
        domes = []
        for scale, rmin, rvar, share in ((70.0, .15, .22, oil), (210.0, .14, .22, oil * 1.3)):
            v = nt.nodes.new('ShaderNodeTexVoronoi')
            v.voronoi_dimensions = '2D'
            v.inputs['Scale'].default_value = scale
            v.inputs['Randomness'].default_value = .8
            nt.links.new(mp.outputs['Vector'], v.inputs['Vector'])
            rgb = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(v.outputs['Color'], rgb.inputs[0])
            ratio = _math(nt, 'DIVIDE', v.outputs['Distance'], _math(nt, 'ADD', rmin, _math(nt, 'MULTIPLY', rgb.outputs['Red'], rvar)))
            there = _math(nt, 'LESS_THAN', rgb.outputs['Green'], min(1.0, share))
            domes.append(_math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, _math(nt, 'POWER', ratio, 2.0), clamp=True), there))
        dome = _math(nt, 'MULTIPLY', _math(nt, 'MAXIMUM', domes[0], domes[1]), top)   # 0 outside an eye, 1 at its centre
        eye = _math(nt, 'MULTIPLY', dome, 3.0, clamp=True)
        nt.links.new(_math(nt, 'ADD', ior, _math(nt, 'MULTIPLY', eye, 1.47 - ior)), p.inputs['IOR'])
        nt.links.new(_mix_color(nt, _math(nt, 'MULTIPLY', eye, .6), (1, 1, 1), (1.0, .80, .40)), p.inputs['Base Color'])
        heights.append(_math(nt, 'MULTIPLY', dome, .3))            # a lens of less than a tenth of a millimetre
    if ripple > 0:
        rn = _noise(nt, 26.0, 2.0, seed + 3, coords=tc.outputs['Object'], dims='4D')
        drift(rn.inputs['W'], 'default_value', None, .22 / fps)
        heights.append(_math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', rn.outputs['Fac'], top), ripple * 2.0))
    if heights:
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = 1.0
        b.inputs['Distance'].default_value = .00025
        nt.links.new(heights[0] if len(heights) == 1 else _math(nt, 'ADD', heights[0], heights[1]), b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
    out = _shadow_through(nt, p, (.97, .97, .97), 1.0)             # the volume below does the tinting, once
    vol = None
    if depth_tint > 0:
        ab = nt.nodes.new('ShaderNodeVolumeAbsorption')
        ab.inputs['Color'].default_value = (*color, 1)
        ab.inputs['Density'].default_value = depth_tint
        vol = ab.outputs[0]
    if cloudy > 0:
        sc = nt.nodes.new('ShaderNodeVolumeScatter')
        sc.inputs['Color'].default_value = (1.0, .93, .8, 1)
        sc.inputs['Density'].default_value = cloudy
        if vol is None:
            vol = sc.outputs[0]
        else:
            add = nt.nodes.new('ShaderNodeAddShader')
            nt.links.new(vol, add.inputs[0])
            nt.links.new(sc.outputs[0], add.inputs[1])
            vol = add.outputs[0]
    if vol is not None:
        nt.links.new(vol, out.inputs['Volume'])
    return m


def glaze(mat, coat=1.0, crackle=0.0, seed=0.0):
    """Glazed ceramic or enamel over any base colour: a thick clear coat with the slight unevenness of a hand-dipped
    glaze (the highlight wobbles), and optionally a fine dark crackle (0..1)."""
    p = principled(mat)
    nt = mat.node_tree
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = .03
    n = _noise(nt, 14.0, 2.0, seed + 9)
    b = nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value = .06
    b.inputs['Distance'].default_value = .002
    nt.links.new(n.outputs['Fac'], b.inputs['Height'])
    nt.links.new(b.outputs['Normal'], p.inputs['Coat Normal'])
    if crackle > 0:
        v = nt.nodes.new('ShaderNodeTexVoronoi')
        v.feature = 'DISTANCE_TO_EDGE'
        v.inputs['Scale'].default_value = 220.0
        tc = nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(tc.outputs['Object'], v.inputs['Vector'])
        line = _math(nt, 'SUBTRACT', 1.0, _math(nt, 'MULTIPLY', v.outputs['Distance'], 40.0, clamp=True), clamp=True)
        base = _source(nt, p.inputs['Base Color'])
        nt.links.new(_mix_color(nt, _math(nt, 'MULTIPLY', line, crackle * .6), base, (.12, .09, .06)), p.inputs['Base Color'])
    return mat


def _food_mat(key):
    """Default food materials, made once and shared."""
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    if key == 'FOOD_dough':
        return dough(key)
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    p, nt = principled(m), m.node_tree
    if key == 'FOOD_filling':                                    # minced shrimp and pork
        p.inputs['Base Color'].default_value = (.80, .40, .31, 1)
        p.inputs['Roughness'].default_value = .5
        p.inputs['Subsurface Weight'].default_value = .6
        p.inputs['Subsurface Scale'].default_value = .003
        vary(m, hue=.03, value=.2, scale=220.0)
    elif key == 'FOOD_scallion':                                 # white stalk to dark leaf, one shade per ring
        oi = nt.nodes.new('ShaderNodeObjectInfo')
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        e = ramp.color_ramp.elements
        e[0].color, e[1].color = (.78, .82, .55, 1), (.05, .27, .03, 1)
        e.new(.25).color = (.36, .58, .14, 1)
        nt.links.new(oi.outputs['Random'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
        p.inputs['Subsurface Weight'].default_value = .3
        p.inputs['Subsurface Scale'].default_value = .0015
        p.inputs['Subsurface Radius'].default_value = (.5, 1.0, .3)
        p.inputs['Roughness'].default_value = .36
        p.inputs['Coat Weight'].default_value = .4
        p.inputs['Coat Roughness'].default_value = .14
        tc = nt.nodes.new('ShaderNodeTexCoord')                  # the fibres run along the leaf: fine ribs round the ring
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.0, 1.0, .05)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        rib = _noise(nt, 2600.0, 2.0, coords=mp.outputs['Vector'])
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = .6
        b.inputs['Distance'].default_value = .00012
        nt.links.new(rib.outputs['Fac'], b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
        vary(m, hue=.02, value=.16, rough=.08, scale=700.0)
    elif key == 'FOOD_porcelain':
        p.inputs['Base Color'].default_value = (.86, .86, .82, 1)
        p.inputs['Roughness'].default_value = .3
        vary(m, hue=.004, value=.05, scale=30.0)
        glaze(m, crackle=.15)
    return m


def wonton(name, location, size=.08, seed=0, dough_mat=None, filling_mat=None, collection=None, filling=.022,
           sheet_mm=.6, heading=None):
    """One boiled wonton lying on its side: a square sheet (`size` metres a side, sheet_mm thick) gathered round a
    ball of filling (`filling` metres across), pinched into a neck, its four corners left loose as a ruffled tail
    that floats out flat. Every seed gives another one: number and depth of the pleats, twist of the neck, length
    and bend of the tail. `location` is the centre of the filling; in soup put it 3 to 5 mm UNDER the surface so
    that the head breaks it, and call tuck() afterwards so that no tail sticks out through the bowl. `heading` is the direction of the tail (radians about Z; random if None). The skin is
    one object (Subdivision + Solidify), the filling a second one parented to it; the skin carries the attribute
    `under` that dough() uses to let the filling show. Returns the skin. About 40 000 faces at render time."""
    import numpy as np
    rnd = random.Random(seed * 7919 + 13)
    R = filling / 2 + .0007
    NA, NR = 128, 46
    half = size / 2
    phi_b = rnd.uniform(2.0, 2.3)                                # where the sheet leaves the ball
    r_n, z_n = R * rnd.uniform(.26, .36), R * rnd.uniform(1.0, 1.1)
    # the meridian: (distance from the axis, height along it) against the distance from the sheet's centre
    pts = [(R * math.sin(a), -R * math.cos(a)) for a in np.linspace(0, phi_b, 48)]
    pb = pts[-1]
    ctl = (pb[0] + math.cos(phi_b) * R * .45, pb[1] + math.sin(phi_b) * R * .45)
    for t in np.linspace(0, 1, 14)[1:]:
        pts.append(((1 - t) ** 2 * pb[0] + 2 * t * (1 - t) * ctl[0] + t * t * r_n, (1 - t) ** 2 * pb[1] + 2 * t * (1 - t) * ctl[1] + t * t * z_n))
    alpha, r, z = rnd.uniform(.55, .9), r_n, z_n                # the tail opens to this angle from the axis
    for k in range(int(half * 1.5 / .0005) + 10):
        a = .12 + (alpha - .12) * (1 - math.exp(-k * .0005 / .005))
        r, z = r + .0005 * math.sin(a), z + .0005 * math.cos(a)
        pts.append((r, z))
    pts = np.array(pts)
    L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    rho_b, rho_n = R * phi_b, float(L[48 + 12])
    th = np.linspace(0, 2 * math.pi, NA, endpoint=False)
    th0 = rnd.uniform(0, math.pi / 2)
    q = ((th - th0) % (2 * math.pi)) / (math.pi / 2)             # the four corners differ in length
    corner = 1 + (np.array([rnd.uniform(.84, 1.04) for _ in range(4)])[q.astype(int) % 4] - 1) * np.sin(math.pi * (q % 1)) ** 2
    rmax = np.minimum(half / np.maximum(np.abs(np.cos(th - th0)), np.abs(np.sin(th - th0))), half * 1.36) * corner
    rho = np.outer(np.arange(1, NR + 1) / NR, rmax)              # [ring, angle]
    rr, zz = np.interp(rho, L, pts[:, 0]), np.interp(rho, L, pts[:, 1])
    n1 = rnd.choice([9, 10, 11, 12, 13])
    ph = [rnd.uniform(0, 6.28) for _ in range(5)]
    twist = rnd.choice([-1, 1]) * rnd.uniform(.3, .9) * np.clip((rho - .6 * rho_b) / (rho_n - .6 * rho_b), 0, 1) ** 2
    tt = th[None, :] + twist
    w = .62 * np.sin(n1 * tt + ph[0]) + .28 * np.sin((n1 + 4) * tt + ph[1]) + .18 * np.sin(5 * tt + ph[2])
    w = np.sign(w) * np.abs(w) ** .75
    amp = rr / n1 * np.sqrt(2 * np.maximum((rho / np.maximum(rr, 1e-5)) ** 2 - 1, 0))      # what the spare sheet needs
    amp = np.minimum(amp, .8 * rr) * np.interp(rho, [0, .5 * rho_b, rho_b, rho_n, rho_n + .03], [0, .07, .28, .75, .9])
    bias = np.interp(rho, [rho_b, rho_n], [1.0, .15])            # on the ball the pleats stand out, never in
    rr = rr + amp * (w + bias)
    zz = zz + .16 * np.maximum(rho - rho_n, 0) * np.sin((n1 - 3) * tt + ph[3])               # the edge of the tail ruffles
    # lay it on its side (tail along +X), let it sag, and let the tail float out flat and a little to one side
    X, Y, Z = zz, rr * np.cos(th)[None, :], rr * np.sin(th)[None, :]
    xb = pb[1]
    t = np.clip((X - xb) / (X.max() - xb), 0, 1)
    st = t * t * (3 - 2 * t)
    sag, flat, spread, bend = rnd.uniform(.78, .88), rnd.uniform(.3, .45), rnd.uniform(1.15, 1.4), rnd.uniform(-.5, .5)
    Z = Z * (sag + (flat - sag) * st) - R * .22 * st + .0012 * np.sin(X * 420 + ph[4]) * st
    Y = Y * (1 + (spread - 1) * st) + bend * (X - xb) * t
    verts = [(-R, 0, 0)] + list(zip(X.ravel(), Y.ravel(), Z.ravel()))
    faces = [(0, 1 + (i + 1) % NA, 1 + i) for i in range(NA)]
    for j in range(NR - 1):
        a, b = 1 + j * NA, 1 + (j + 1) * NA
        faces += [(a + i, a + (i + 1) % NA, b + (i + 1) % NA, b + i) for i in range(NA)]
    skin = _mesh_object(name, verts, faces, collection, dough_mat or _food_mat('FOOD_dough'))
    under = np.clip(1 - (rho - .7 * rho_b) / (.4 * rho_b), 0, 1) * (1 - .5 * np.clip(w, 0, 1) * np.clip(amp / .0006, 0, 1))
    skin.data.attributes.new('under', 'FLOAT', 'POINT').data.foreach_set('value', [1.0] + list(under.ravel()))
    sub = skin.modifiers.new('smooth', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    so = skin.modifiers.new('sheet', 'SOLIDIFY')
    so.thickness, so.offset = sheet_mm / 1000, 1
    skin.location = location
    skin.rotation_euler = (0, rnd.uniform(-.12, .12), rnd.uniform(0, 6.28) if heading is None else heading)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=filling / 2)
    for v in bm.verts:
        v.co *= 1 + rnd.uniform(-.05, .05)
        v.co.z *= sag
    me = bpy.data.meshes.new(name + '_filling')
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(filling_mat or _food_mat('FOOD_filling'))
    fill = bpy.data.objects.new(name + '_filling', me)
    (collection or bpy.context.scene.collection).objects.link(fill)
    fill.parent = skin
    return skin


def liquid(name, vessel, level, material, touching=(), rise=.0012, reach=.0035, segments=128, rings=40,
           center=None, collection=None):
    """Fill a vessel (a bowl, cup, pot, ladle, wok: any object open at the top) up to the world height `level`: a
    closed mesh whose top is the liquid surface and whose bottom follows the inside of the vessel, found by ray
    casts, so it fits whatever shape the vessel has. The surface climbs by `rise` metres within `reach` of the wall
    and of every object in `touching` (the wontons, a spoon): this MENISCUS is the bright wet line that makes a
    liquid sit in its bowl instead of being a disc; without it the eye reads a render. Call it AFTER the things
    that float in it are in place. `center` = (x, y) of a point inside the opening if the vessel's bounding box
    centre is not one (a ladle). Returns the object; its origin is the centre of the surface."""
    from mathutils import Vector
    bpy.context.view_layer.update()
    tree, others = _world_tree(vessel), [_world_tree(o) for o in touching]
    bb = [vessel.matrix_world @ Vector(c) for c in vessel.bound_box]
    cx, cy = center if center else (sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8)
    far = max(max(abs(v.x - cx), abs(v.y - cy)) for v in bb) * 1.5
    c, down = Vector((cx, cy, level)), Vector((0, 0, -1))
    dirs = [Vector((math.cos(2 * math.pi * i / segments), math.sin(2 * math.pi * i / segments), 0)) for i in range(segments)]
    edge = []
    for d in dirs:
        hit = tree.ray_cast(c, d, far)
        edge.append((hit[3] if hit[0] is not None else far / 3) + .0004)       # a little into the wall: no gap

    def under(p):
        hit = tree.ray_cast(p, down)
        return min(hit[0].z - .0004, level - .0002) - level if hit[0] is not None else -.001

    def lift(p, gap):
        up = math.exp(-gap / reach)
        for t in others:
            n = t.find_nearest(p, reach * 5)
            if n[0] is not None:
                up = max(up, math.exp(-n[3] / reach))
        return rise * up
    top, bot = [(0, 0, lift(c, edge[0]))], [(0, 0, under(c))]
    for j in range(1, rings + 1):
        u = 1 - (1 - j / rings) ** 1.5                            # rings crowd towards the wall
        for i, d in enumerate(dirs):
            p = c + d * (u * edge[i])
            top.append((p.x - cx, p.y - cy, lift(p, (1 - u) * edge[i])))
            if j < rings:
                bot.append((p.x - cx, p.y - cy, under(p)))
    nt_, S = len(top), segments
    tix = lambda j, i: 1 + (j - 1) * S + i % S                    # noqa: E731
    bix = lambda j, i: tix(j, i) if j == rings else nt_ + 1 + (j - 1) * S + i % S   # noqa: E731
    faces = []
    for i in range(S):
        faces += [(0, tix(1, i), tix(1, i + 1)), (nt_, bix(1, i + 1), bix(1, i))]
        for j in range(1, rings):
            faces += [(tix(j, i), tix(j + 1, i), tix(j + 1, i + 1), tix(j, i + 1)),
                      (bix(j, i), bix(j, i + 1), bix(j + 1, i + 1), bix(j + 1, i))]
    ob = _mesh_object(name, top + bot, faces, collection, material, sharp_deg=50)
    ob.location = c
    return ob


def tuck(objs, vessel, margin=.002, center=None):
    """Keep things inside their vessel: every vertex of the mesh objects in `objs` (wontons, noodles, leaves) that
    lies outside the inner wall or under the inner bottom of `vessel` is pushed back in, `margin` metres clear of
    it. Without this the tail of a wonton near the wall sticks out through the porcelain. Call it after placing
    the things and before liquid(). Works for vessels that widen towards the top. Returns the number of vertices
    it moved."""
    from mathutils import Vector
    bpy.context.view_layer.update()
    tree = _world_tree(vessel)
    bb = [vessel.matrix_world @ Vector(c) for c in vessel.bound_box]
    cx, cy = center if center else (sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8)
    top, down = max(v.z for v in bb), Vector((0, 0, -1))
    floor = tree.ray_cast(Vector((cx, cy, top)), down)
    z_min = (floor[0].z if floor[0] is not None else min(v.z for v in bb)) + margin
    moved = 0
    for ob in objs:
        mw = ob.matrix_world.copy()
        inv = mw.inverted()
        for v in ob.data.vertices:
            p = mw @ v.co
            if p.z > top:
                continue
            q = Vector((p.x, p.y, max(p.z, z_min)))
            axis = Vector((cx, cy, q.z))
            d = q - axis
            if d.length > 1e-6:
                hit = tree.ray_cast(axis, d.normalized(), d.length + margin)
                if hit[0] is not None:
                    q = axis + d.normalized() * max(0.0, hit[3] - margin)
            hit = tree.ray_cast(Vector((q.x, q.y, top)), down)
            if hit[0] is not None and q.z < hit[0].z + margin:
                q.z = hit[0].z + margin
            if (q - p).length > 1e-7:
                v.co = inv @ q
                moved += 1
        ob.data.update()
    return moved


def bowl(name, location, radius=.08, height=.062, material=None, collection=None, wall_mm=3.2, segments=96):
    """A deep eating bowl (noodles, wontons, rice) with a foot ring: `radius` is the outer radius at the rim,
    `location` the centre of the foot on the table. Glazed off-white porcelain unless you give a material; call
    grime() or vary() on it for a used one. The inside bottom is at about 0.2 x height: a liquid `level` of
    location z + 0.75 x height is a full bowl. Returns the bowl (the foot is a second object parented to it)."""
    wall, foot = wall_mm / 1000, height * .10
    rin, verts = (radius - wall) / 1.05, [(0, 0, foot + wall)]
    for k in range(1, 29):
        u = k / 28
        r, z = rin * (u + .05 * u ** 9), foot + wall + (height - foot - wall) * u ** 2.8
        verts += [(r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z) for i in range(segments)]
    S = segments
    faces = [(0, 1 + i, 1 + (i + 1) % S) for i in range(S)]
    for j in range(27):
        a, b = 1 + j * S, 1 + (j + 1) * S
        faces += [(a + i, b + i, b + (i + 1) % S, a + (i + 1) % S) for i in range(S)]
    mat = material or _food_mat('FOOD_porcelain')
    ob = _mesh_object(name, verts, faces, collection, mat)
    so = ob.modifiers.new('wall', 'SOLIDIFY')
    so.thickness, so.offset = wall, -1
    sub = ob.modifiers.new('smooth', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    ob.location = location
    ro, ri = radius * .42, radius * .42 - wall * 1.5
    fv, ff = [], []
    for i in range(S):
        ca, sa = math.cos(2 * math.pi * i / S), math.sin(2 * math.pi * i / S)
        fv += [(ro * 1.04 * ca, ro * 1.04 * sa, foot + wall), (ro * ca, ro * sa, 0), (ri * ca, ri * sa, 0), (ri * ca, ri * sa, foot + wall)]
        j = (i + 1) % S
        ff += [(4 * i + q, 4 * i + q + 1, 4 * j + q + 1, 4 * j + q) for q in range(3)]
    ft = _mesh_object(name + '_foot', fv, ff, collection, mat, sharp_deg=60)
    ft.parent = ob
    return ob


def scallions(name, center, radius, count=24, seed=0, material=None, collection=None):
    """Sliced spring onion floating on a liquid: `count` hollow rings (3 to 7 mm across, walls of half a millimetre,
    1 to 2.5 mm thick slices, some squashed, some cut open), each its own object and its own shade between the white
    of the stalk and the dark green of the leaf, tilted, half sunk, scattered over a disc of `radius` around
    `center` = (x, y, level of the liquid). Returns the list of objects (names `name_00` ...)."""
    rnd = random.Random(seed * 131 + 7)
    mat = material or _food_mat('FOOD_scallion')
    out, n = [], 20
    for k in range(count):
        ro, wall, ht, sq = rnd.uniform(.0022, .0042), rnd.uniform(.0007, .0013), rnd.uniform(.0007, .0018), rnd.uniform(.72, 1.0)
        cut = rnd.randint(2, 6) if rnd.random() < .2 else 0
        verts, faces = [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            wob = 1 + .09 * math.sin(3 * a + k) + .05 * math.sin(5 * a + 2.3 * k)
            verts += [(r * wob * math.cos(a), r * wob * sq * math.sin(a), z) for r, z in ((ro, ht / 2), (ro, -ht / 2), (ro - wall, -ht / 2), (ro - wall, ht / 2))]
        for i in range(n - cut):
            j = (i + 1) % n
            faces += [(4 * i + q, 4 * i + (q + 1) % 4, 4 * j + (q + 1) % 4, 4 * j + q) for q in range(4)]
        ob = _mesh_object('%s_%02d' % (name, k), verts, faces, collection, mat, sharp_deg=60)
        a, r = rnd.uniform(0, 6.283), radius * math.sqrt(rnd.random())
        ob.location = (center[0] + r * math.cos(a), center[1] + r * math.sin(a), center[2] + ht * rnd.uniform(-.2, .25))
        ob.rotation_euler = (rnd.uniform(-.35, .35), rnd.uniform(-.35, .35), rnd.uniform(0, 6.283))
        out.append(ob)
    return out


def flecks(name, center, radius, count=80, seed=0, color=(.30, .17, .07), size=.0011, collection=None):
    """Small bits on a surface or on a liquid: fried garlic, pepper, sesame, crumbs, tea dust. `count` irregular
    flat grains of about `size` metres in ONE object, scattered over a disc of `radius` around `center` (x, y, z of
    the surface). Costs nothing; at 100 % it is what tells a used table or a seasoned soup from a clean model."""
    rnd = random.Random(seed * 17 + 3)
    verts, faces = [], []
    for k in range(count):
        a, r, rot = rnd.uniform(0, 6.283), radius * math.sqrt(rnd.random()), rnd.uniform(0, 3.14)
        s = size * rnd.uniform(.4, 1.6)
        sx, sy, sz, dz = s * rnd.uniform(.6, 1.6), s * rnd.uniform(.5, 1.2), s * rnd.uniform(.2, .5), rnd.uniform(-.0003, .0002)
        base = len(verts)
        for x, y, z in ((sx, 0, 0), (-sx, 0, 0), (0, sy, 0), (0, -sy, 0), (0, 0, sz), (0, 0, -sz)):
            x, y = x * rnd.uniform(.5, 1.3) + sx * rnd.uniform(-.3, .3), y * rnd.uniform(.5, 1.3) + sy * rnd.uniform(-.3, .3)   # no two grains alike
            verts.append((r * math.cos(a) + x * math.cos(rot) - y * math.sin(rot), r * math.sin(a) + x * math.sin(rot) + y * math.cos(rot), z + dz))
        faces += [tuple(base + i for i in f) for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5))]
    m = bpy.data.materials.new(name + '_mat')
    m.use_nodes = True
    principled(m).inputs['Base Color'].default_value = (*color, 1)
    principled(m).inputs['Roughness'].default_value = .5
    vary(m, hue=.03, value=.3, scale=900.0)
    ob = _mesh_object(name, verts, faces, collection, m, smooth=False)
    ob.location = center
    return ob


def beads(name, onto, center, radius, count=40, seed=0, size=.0016, material=None, collection=None):
    """Drops of liquid sitting on things: splashes of soup round a bowl and on its rim, condensation, rain on a
    rail. `count` flattened drops of about `size` metres radius are dropped from `center` (x, y, z above the
    things) within `radius` onto the objects in `onto` and sit on whatever they hit, turned to its slope. One
    object. Without a material they are clear water; pass a broth() for drops of soup."""
    from mathutils import Vector
    bpy.context.view_layer.update()
    trees = [_world_tree(o) for o in onto]
    rnd = random.Random(seed * 29 + 11)
    verts, faces, seg = [], [], 10
    for k in range(count):
        a, r = rnd.uniform(0, 6.283), radius * math.sqrt(rnd.random())
        o = Vector((center[0] + r * math.cos(a), center[1] + r * math.sin(a), center[2]))
        hits = [h for h in (t.ray_cast(o, Vector((0, 0, -1))) for t in trees) if h[0] is not None]
        if not hits:
            continue
        loc, nor = min(hits, key=lambda h: h[3])[:2]
        nor = nor if nor.z > 0 else -nor
        t1 = nor.orthogonal().normalized()
        t2 = nor.cross(t1)
        s = size * rnd.uniform(.3, 1.5) ** 1.5
        ex, hgt, base = rnd.uniform(.8, 1.3), s * rnd.uniform(.35, .55), len(verts)
        for ring, (rr, hh) in enumerate(((1.0, -.05), (.92, .35), (.62, .78))):
            for i in range(seg):
                ang = 2 * math.pi * i / seg
                verts.append(tuple(loc + t1 * (s * ex * rr * math.cos(ang)) + t2 * (s * rr * math.sin(ang)) + nor * (hgt * hh)))
        verts.append(tuple(loc + nor * hgt))
        for ring in range(2):
            faces += [(base + ring * seg + i, base + ring * seg + (i + 1) % seg, base + (ring + 1) * seg + (i + 1) % seg, base + (ring + 1) * seg + i) for i in range(seg)]
        faces += [(base + 2 * seg + i, base + 2 * seg + (i + 1) % seg, base + 3 * seg) for i in range(seg)]
        faces.append(tuple(base + i for i in reversed(range(seg))))
    mat = material or bpy.data.materials.get('FOOD_water') or broth('FOOD_water', depth_tint=0, oil=0, ripple=0)
    return _mesh_object(name, verts, faces, collection, mat, sharp_deg=70)


def spoon(name, location, length=.135, material=None, collection=None, heading=0.0):
    """A Chinese soup spoon of glazed porcelain: a flat-bottomed oval bowl of 6 x 4.5 cm and a short grooved handle
    that rises at 20 degrees. `location` is where the bottom of its bowl rests; the handle points along `heading`
    (radians about Z). Lay it on the table, or tilt it (rotation_euler) to lean on the rim of the bowl."""
    NU, NV = 44, 15
    verts, faces = [], []
    for i in range(NU):
        u = i / (NU - 1)
        x = length * u
        if u < .46:                                               # the bowl of the spoon: an oval dish
            sn = math.sin(math.pi * min(1.0, (u + .004) / .5))
            w, d, z0 = .0225 * sn ** .55, .013 * sn ** .5, 0.0
        else:                                                     # the handle: a channel that narrows and rises
            k = (u - .46) / .54
            b = min(1.0, k / .2)
            w, d = .0099 * (1 - b) + (.0074 - .0012 * k) * b, .0061 * (1 - b) + .0045 * b
            z0 = (u - .46) * length * math.tan(math.radians(20))
            if u > .97:
                w *= math.sqrt(max(.05, 1 - ((u - .97) / .03) ** 2))
        for j in range(NV):
            v = -1 + 2 * j / (NV - 1)
            verts.append((x - length * .23, w * v, z0 + d * abs(v) ** 2.4))
    for i in range(NU - 1):
        faces += [(i * NV + j, (i + 1) * NV + j, (i + 1) * NV + j + 1, i * NV + j + 1) for j in range(NV - 1)]
    ob = _mesh_object(name, verts, faces, collection, material or _food_mat('FOOD_porcelain'))
    so = ob.modifiers.new('wall', 'SOLIDIFY')
    so.thickness, so.offset = .0022, -1
    sub = ob.modifiers.new('smooth', 'SUBSURF')
    sub.levels = sub.render_levels = 2
    ob.location = location
    ob.rotation_euler = (0, 0, heading)
    return ob
