"""S1: the cruise exhaust of the four Olympus exits, seen side-on from below.

Per exit: one volume (a short blue-white core that fades to violet within about
1.5 exit diameters, then a faint hot wake), a warm glow in the bore and a weak
warm return on the nearest lips of the nacelle. Everything is parented to the
aircraft root and keyed; nothing needs Python at render time. Camera, shutter,
aperture and focus are not touched here.
"""
from math import cos, sin, tau

import bpy

import base

EXIT_X = 47.61            # shared._wing_pod, cruise petals
R0 = .573                 # exit radius, m
D = 2. * R0
PIPES = (4.90, 6.30)
X_IN, X_OUT, R_DOM = -.50, 6.4, .98

CORE = .60                # radiance per metre on the axis at the exit
WAKE = .048
VEIL = .17               # extinction per metre in the dark patches of the wake
GLOW = .46                # warm radiance per metre inside the pipe
BORE_W = 28.
LIP_W = 3.8
# The four engines are not trimmed alike: length and strength of each tongue.
TRIM = ((.97, 1.00), (.91, .93), (1.00, 1.03), (.94, .96))


def _zc(y):
    return -1.494 - .032 * (y - 4.90)


class _G:
    def __init__(self, tree):
        self.t = tree
        self.n = 0

    def node(self, kind, **props):
        n = self.t.nodes.new(kind)
        n.location = (-1900 + 190 * (self.n % 12), 500 - 260 * (self.n // 12))
        self.n += 1
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def _set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        else:
            sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self._set(n.inputs[i], v)
        return n.outputs[0]

    def step(self, v, lo, hi, a=0., b=1., kind='SMOOTHSTEP'):
        n = self.node('ShaderNodeMapRange', interpolation_type=kind, clamp=True)
        self._set(n.inputs['Value'], v)
        for key, val in (('From Min', lo), ('From Max', hi), ('To Min', a), ('To Max', b)):
            n.inputs[key].default_value = val
        return n.outputs['Result']

    def noise(self, vec, scale, detail, rough, distortion=0.):
        n = self.node('ShaderNodeTexNoise', noise_dimensions='3D')
        self.t.links.new(vec, n.inputs['Vector'])
        for key, val in (('Scale', scale), ('Detail', detail), ('Roughness', rough), ('Distortion', distortion)):
            n.inputs[key].default_value = val
        return n.outputs['Fac']


def _flow(g, name, per_frame, phase):
    """A value that runs on at a constant rate for the whole shot (two linear keys)."""
    v = g.node('ShaderNodeValue')
    v.name = v.label = name
    out = v.outputs[0]
    for f in (-24, 220):
        out.default_value = phase + per_frame * f
        out.keyframe_insert('default_value', frame=f)
    return out


def _material(key, phase, ln=1., gain=1.):
    mat = bpy.data.materials.new('S1_EMIT_Cruise.' + key)
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    g = _G(t)
    co = g.node('ShaderNodeTexCoord').outputs['Object']
    sep = g.node('ShaderNodeSeparateXYZ')
    t.links.new(co, sep.inputs[0])
    x, y, z = sep.outputs
    r = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', y, y), g.m('MULTIPLY', z, z)))
    s = g.m('DIVIDE', x, D * ln)

    # The streaks ride aft with the gas, slowly enough to read as steady.
    def moving(rate, stretch, lateral, seed):
        f = _flow(g, 'Flow %.2f' % rate, rate, phase + seed)
        c = g.node('ShaderNodeCombineXYZ')
        t.links.new(g.m('MULTIPLY', g.m('SUBTRACT', x, f), stretch), c.inputs[0])
        t.links.new(g.m('MULTIPLY', y, lateral), c.inputs[1])
        t.links.new(g.m('MULTIPLY', z, lateral), c.inputs[2])
        return c.outputs[0]

    # Core: a tongue that narrows and dies within about one and a half diameters.
    rc = g.step(s, .72, 1.95, .70 * R0, .33 * R0)
    q = g.m('DIVIDE', r, rc)
    # A faint sheath with a hotter thread inside it.
    radial = g.m('ADD', g.step(q, .0, 1.42, 1., 0.), g.m('MULTIPLY', g.step(q, .0, .66, 1., 0.), 1.15))
    axial = g.m('MULTIPLY', g.step(s, -.05, .14, 0., 1.),
                g.m('POWER', g.step(s, .30, 1.85, 1., 0.), .95))
    # Two soft pressure cells, as a supersonic jet has; they fade with the flame.
    cell = g.m('MULTIPLY_ADD', g.m('COSINE', g.m('MULTIPLY', g.m('SUBTRACT', s, .16), tau / .56)),
               g.m('MULTIPLY', axial, .19), 1.)
    grain = g.step(g.noise(moving(.085, .55, 5.2, 0.), 1., 2., .55), .28, .72, .80, 1.20, 'LINEAR')
    core = g.m('MULTIPLY', g.m('MULTIPLY', radial, axial), g.m('MULTIPLY', cell, grain))

    hue = g.m('ADD', g.m('MULTIPLY', s, .62), g.m('MULTIPLY', g.m('MULTIPLY', q, q), .34), clamp=True)
    ramp = g.node('ShaderNodeValToRGB')
    cr = ramp.color_ramp
    cr.interpolation = 'EASE'
    cr.elements[0].position, cr.elements[0].color = .04, (.52, .76, 1., 1.)
    cr.elements[1].position, cr.elements[1].color = .92, (.30, .10, .90, 1.)
    mid = cr.elements.new(.46)
    mid.color = (.42, .44, 1., 1.)
    t.links.new(hue, ramp.inputs[0])
    e_core = g.node('ShaderNodeEmission')
    t.links.new(ramp.outputs[0], e_core.inputs['Color'])
    t.links.new(g.m('MULTIPLY', core, CORE * gain), e_core.inputs['Strength'])

    # Wake: hot clear gas. Against plain sky a shimmer is only a faint mottling,
    # a little lighter here and a little darker there, sliding aft.
    rw = g.m('MULTIPLY_ADD', s, .085 * R0, .70 * R0)
    pw = g.step(g.m('DIVIDE', r, rw), .25, 1.05, 1., 0.)
    aw = g.m('MULTIPLY', g.step(s, .55, 1.7, 0., 1.), g.step(s, 2.3, 5.5, 1., 0.))
    env = g.m('MULTIPLY', pw, aw)
    mottle = g.noise(moving(.21, 1.9, 3.9, 3.7), 1., 3., .6, .32)
    light = g.step(mottle, .50, .68, 0., 1.)
    dark = g.step(mottle, .47, .30, 0., 1.)
    e_wake = g.node('ShaderNodeEmission')
    e_wake.inputs['Color'].default_value = (.50, .56, 1., 1.)
    t.links.new(g.m('MULTIPLY', g.m('MULTIPLY', env, light), WAKE), e_wake.inputs['Strength'])
    veil = g.node('ShaderNodeVolumeAbsorption')
    veil.inputs['Color'].default_value = (.0, .0, .0, 1.)
    t.links.new(g.m('MULTIPLY', g.m('MULTIPLY', env, dark), VEIL), veil.inputs['Density'])

    # The hot pipe behind the gas: warm, and only inside the exit.
    e_bore = g.node('ShaderNodeEmission')
    e_bore.inputs['Color'].default_value = (1., .33, .08, 1.)
    inside = g.m('MULTIPLY', g.step(s, .07, -.16, 0., 1.), g.step(r, .58, .40, 0., 1.))
    t.links.new(g.m('MULTIPLY', inside, GLOW), e_bore.inputs['Strength'])
    a0 = g.node('ShaderNodeAddShader')
    t.links.new(e_core.outputs[0], a0.inputs[0])
    t.links.new(e_bore.outputs[0], a0.inputs[1])
    e_core = a0

    a1 = g.node('ShaderNodeAddShader')
    a2 = g.node('ShaderNodeAddShader')
    t.links.new(e_core.outputs[0], a1.inputs[0])
    t.links.new(e_wake.outputs[0], a1.inputs[1])
    t.links.new(a1.outputs[0], a2.inputs[0])
    t.links.new(veil.outputs[0], a2.inputs[1])
    out = g.node('ShaderNodeOutputMaterial')
    t.links.new(a2.outputs[0], out.inputs['Volume'])

    mat.cycles.homogeneous_volume = False
    mat.cycles.volume_step_rate = .11          # about 4 cm; the tongue is 0.5 m across
    if t.animation_data and t.animation_data.action:
        act = t.animation_data.action
        act.name = 'S1_Cruise.' + key + '.flow'
        for fc in act.fcurves:
            fc.extrapolation = 'LINEAR'
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    return mat


def _domain(key, mat, col, root, pos):
    n = 28
    ring = [(xx, R_DOM * cos(tau * j / n), R_DOM * sin(tau * j / n)) for xx in (X_IN, X_OUT) for j in range(n)]
    faces = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
    faces += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    me = bpy.data.meshes.new('S1_Cruise.' + key)
    me.from_pydata(ring, [], faces)
    me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new('S1_Cruise.' + key, me)
    col.objects.link(ob)
    ob.parent = root
    ob.location = pos
    # The lamps below carry its light; the gas itself only has to be seen.
    ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
    ob.visible_volume_scatter = False
    return ob


def _lamp(name, col, root, pos, watts, rgb, radius, link, bounces):
    d = bpy.data.lights.new('S1_LAMP_' + name, 'POINT')
    d.energy, d.color, d.shadow_soft_size = watts, rgb, radius
    d.volume_factor = 0.
    d.cycles.max_bounces = bounces
    ob = bpy.data.objects.new('S1_LAMP_' + name, d)
    col.objects.link(ob)
    ob.parent = root
    ob.location = pos
    ob.visible_camera = False
    ob.light_linking.receiver_collection = link
    return ob


def build(sc):
    root = base.jet()
    col = base.collection('S1_Cruise')
    link = base.collection('S1_Link_Cruise')
    near = [o for o in sc.objects if o.type == 'MESH'
            and ('OlympusPair' in o.name or o.name.startswith('PODS_') or '.Lip.' in o.name)]
    for o in near:
        if o.name not in link.objects:
            link.objects.link(o)
    made = []
    i = 0
    for sgn, side in ((-1, 'Port'), (1, 'Starboard')):
        for y in PIPES:
            key = '%s.%d' % (side, round(y * 10))
            pos = (EXIT_X, sgn * y, _zc(y))
            mat = _material(key, 11.3 * i, *TRIM[i])
            made.append(_domain(key, mat, col, root, pos))
            # Hot metal far up the pipe: seen only as a warm inside to the lip.
            _lamp('Bore.' + key, col, root, (EXIT_X - 1.05, sgn * y, _zc(y)), BORE_W,
                  (1., .47, .20), .16, link, 3)
            # What the tongue itself throws back on the petals next to it.
            # It stands a little under the axis so that it grazes the lower lip.
            _lamp('Lip.' + key, col, root, (EXIT_X + .22, sgn * y, _zc(y) - .68), LIP_W,
                  (1., .64, .38), .07, link, 1)
            i += 1
    return made
