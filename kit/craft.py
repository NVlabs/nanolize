"""Materials, geometry and motion for the film. Blender 4.5 LTS."""
import bpy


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


def _fcurve(owner, path, index):
    ad = owner.animation_data
    if ad is None or ad.action is None:
        return None
    for fc in ad.action.fcurves:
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


def flicker_socket(node_tree, socket, amount=.25, frames_per_change=5.0, seed=0, frame=1):
    """The same for a number in a node tree, for example the Emission Strength of a sign's material:
    flicker_socket(mat.node_tree, craft.principled(mat).inputs['Emission Strength'], 0.5)"""
    socket.keyframe_insert('default_value', frame=frame)
    fc = node_tree.animation_data.action.fcurves[-1]
    _noise_mod(fc, float(socket.default_value) * amount, frames_per_change, seed, depth=2)
    return fc


def drift(owner, path, index, per_frame, frame=1):
    """A value that grows steadily for ever (linear extrapolation): the offset of running water or rain ripples in
    a texture, the W of a 4D noise, the turning of a wheel. owner is whatever keyframe_insert works on: an object
    (path 'rotation_euler', index 1) or a node socket (path 'default_value'; index None for a number)."""
    idb = owner.id_data
    n0 = len(idb.animation_data.action.fcurves) if idb.animation_data and idb.animation_data.action else 0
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
    for fc in list(idb.animation_data.action.fcurves)[n0:]:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    return idb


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
