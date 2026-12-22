"""Materials, geometry and motion for the film. Blender 4.5 LTS."""
import math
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
