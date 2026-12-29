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


def fluid(name, color=(.87, .72, .36), depth_tint=10.0, ior=1.335, oil=.3, ripple=.3, cloudy=0.0, drift_mm_s=1.5, seed=0.0):
    """Build a transmitting liquid with depth absorption and optional surface ripples."""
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
