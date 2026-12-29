"""S1 · reheat lit for the transonic acceleration.

Behind each of the four nozzles a thin emitting gas: a pale core at the lip, three
shock diamonds that fade within four nozzle diameters, orange going to violet at a
soft ragged edge. It is a volume (no surface, no outline), parented to the aircraft,
in front of the delivered smoke trail; cloud between camera and exits veils it as it
veils the wing. Flicker: 4D noise whose fourth coordinate runs with the frame number
(linear keys, linear extrapolation): no handlers, no drivers, never the same twice.
It lights nothing: seen by the camera only.
"""
import bpy
from mathutils import Vector

import base

LIP_X = 47.56                      # aircraft coordinates: the nozzle lip
PIPES = ((47.56, 6.311, -1.50), (47.56, 4.889, -1.50), (47.56, -4.889, -1.50), (47.56, -6.311, -1.50))
PITCH = 1.15                       # metres between shock diamonds: one nozzle diameter
BOX = (-.30, 8.0, 1.15)             # from, to (along the jet), half width
MANTLE, CORE, KNOT = 1.05, 4.2, 3.3
SHIMMER = True   # radiance per metre of flame looked through


class _G:
    def __init__(self, tree):
        self.N, self.L = tree.nodes, tree.links

    def _set(self, node, i, v):
        if isinstance(v, (int, float)):
            node.inputs[i].default_value = v
        elif v is not None:
            self.L.new(v, node.inputs[i])

    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.N.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b, c)):
            self._set(n, i, v)
        return n.outputs[0]

    def smooth(self, x, lo, hi):
        n = self.N.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        self._set(n, 0, x)
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        n.inputs[3].default_value, n.inputs[4].default_value = 0., 1.
        return n.outputs[0]

    def gauss(self, r, width):
        q = self.m('DIVIDE', r, width)
        return self.m('EXPONENT', self.m('MULTIPLY', self.m('MULTIPLY', q, q), -1.))

    def tint(self, fac, colour):
        n = self.N.new('ShaderNodeVectorMath')
        n.operation = 'SCALE'
        n.inputs[0].default_value = colour
        self._set(n, 3, fac)
        return n.outputs[0]

    def add(self, a, b):
        n = self.N.new('ShaderNodeVectorMath')
        n.operation = 'ADD'
        self.L.new(a, n.inputs[0])
        self.L.new(b, n.inputs[1])
        return n.outputs[0]


def _clock(tree):
    """The frame number as a node value: two linear keys, extrapolated."""
    clock = tree.nodes.new('ShaderNodeValue')
    clock.name = clock.label = 'S1 reheat clock'
    for frame in (0, 113):
        clock.outputs[0].default_value = frame
        clock.outputs[0].keyframe_insert('default_value', frame=frame)
    for fc in base.action_curves(tree.animation_data.action):
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    return clock


def _shimmer_material(index):
    """Hot air: it bends what lies behind it by a few pixels, differently every frame."""
    mat = bpy.data.materials.new('S1_Shimmer_%d' % index)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = _G(tree)
    N, L = g.N, g.L
    clock = _clock(tree)
    co = N.new('ShaderNodeTexCoord').outputs['Object']
    stretch = N.new('ShaderNodeMapping')
    stretch.inputs['Scale'].default_value = (.5, 1., 1.7)
    L.new(co, stretch.inputs[0])
    air = N.new('ShaderNodeTexNoise')
    air.noise_dimensions = '4D'
    air.inputs['Scale'].default_value = 1.5
    air.inputs['Detail'].default_value = 2.
    L.new(stretch.outputs[0], air.inputs['Vector'])
    L.new(g.m('MULTIPLY_ADD', clock.outputs[0], .41, 7.7 * index), air.inputs['W'])
    off = N.new('ShaderNodeVectorMath')
    off.operation = 'SUBTRACT'
    L.new(air.outputs['Color'], off.inputs[0])
    off.inputs[1].default_value = (.5, .5, .5)
    tilt = N.new('ShaderNodeVectorMath')
    tilt.operation = 'MULTIPLY_ADD'
    L.new(off.outputs[0], tilt.inputs[0])
    tilt.inputs[1].default_value = (1.3, 1.3, 1.3)
    L.new(N.new('ShaderNodeNewGeometry').outputs['Normal'], tilt.inputs[2])
    unit = N.new('ShaderNodeVectorMath')
    unit.operation = 'NORMALIZE'
    L.new(tilt.outputs[0], unit.inputs[0])
    bend = N.new('ShaderNodeBsdfRefraction')
    bend.inputs['Roughness'].default_value = 0.
    bend.inputs['IOR'].default_value = 1.011
    L.new(unit.outputs[0], bend.inputs['Normal'])
    fade = N.new('ShaderNodeAttribute')
    fade.attribute_name = 's1_fade'
    mix = N.new('ShaderNodeMixShader')
    L.new(g.m('MULTIPLY', fade.outputs['Fac'], .9), mix.inputs[0])
    L.new(N.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    L.new(bend.outputs[0], mix.inputs[2])
    out = N.new('ShaderNodeOutputMaterial')
    L.new(mix.outputs[0], out.inputs['Surface'])
    return mat


def _shimmer(scene, jet, pipes):
    """One upright sheet of hot air on the far side of each pair of jets, along the wake."""
    from math import pi, sin
    made = []
    for index, pair in enumerate((pipes[:2], pipes[2:])):
        if len(pair) < 2:
            continue
        ys = [p[1] for p in pair]
        inner = min(ys, key=abs)
        y = inner - .95 * (1. if inner > 0 else -1.)
        nx, nz = 48, 8
        verts, faces, fades = [], [], []
        for i in range(nx + 1):
            u = i / nx
            x = 1.2 + 21. * u
            half = 1.25 + 1.3 * u
            for k in range(nz + 1):
                v = k / nz
                verts.append((x, 0., (2. * v - 1.) * half - .25 * u))
                rise = min(1., u / .07)
                fades.append(sin(pi * v) ** 1.5 * rise * rise * (3. - 2. * rise) * (1. - u) ** 1.3)
        for i in range(nx):
            for k in range(nz):
                a = i * (nz + 1) + k
                faces.append((a, a + 1, a + nz + 2, a + nz + 1))
        me = bpy.data.meshes.new('S1_Shimmer_%d' % index)
        me.from_pydata(verts, [], faces)
        at = me.attributes.new('s1_fade', 'FLOAT', 'POINT')
        for i, f in enumerate(fades):
            at.data[i].value = f
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(_shimmer_material(index))
        ob = bpy.data.objects.new('S1_Shimmer_%d' % index, me)
        scene.collection.objects.link(ob)
        ob.parent = jet
        ob.location = (pair[0][0], y, pair[0][2])
        ob.visible_shadow = ob.visible_diffuse = False
        ob.visible_glossy = ob.visible_transmission = False
        ob.visible_volume_scatter = False
        made.append(ob)
    return made


def _material(index):
    mat = bpy.data.materials.new('S1_Reheat_%d' % index)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = _G(tree)
    N, L = g.N, g.L

    co = N.new('ShaderNodeTexCoord').outputs['Object']
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(co, sep.inputs[0])
    x, y, z = sep.outputs
    r = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', y, y), g.m('MULTIPLY', z, z)))
    xp = g.m('MAXIMUM', x, 0.)

    clock = _clock(tree)

    # torn, boiling gas: stretched along the jet, never the same in two frames
    stretch = N.new('ShaderNodeMapping')
    stretch.inputs['Scale'].default_value = (.42, 1.25, 1.25)
    L.new(co, stretch.inputs[0])
    boil = N.new('ShaderNodeTexNoise')
    boil.noise_dimensions = '4D'
    boil.inputs['Scale'].default_value = 1.6
    boil.inputs['Detail'].default_value = 3.5
    boil.inputs['Roughness'].default_value = .62
    boil.inputs['Distortion'].default_value = .45
    L.new(stretch.outputs[0], boil.inputs['Vector'])
    L.new(g.m('MULTIPLY_ADD', clock.outputs[0], .29 + .017 * index, 13.7 * index), boil.inputs['W'])
    torn = g.m('SUBTRACT', boil.outputs['Fac'], .5)

    # the whole flame breathes: one value for the plume, irregular in time
    breath = N.new('ShaderNodeTexNoise')
    breath.noise_dimensions = '1D'
    breath.inputs['Scale'].default_value = 1.
    breath.inputs['Detail'].default_value = 2.5
    breath.inputs['Roughness'].default_value = .7
    L.new(g.m('MULTIPLY_ADD', clock.outputs[0], .131 + .011 * index, 31.3 * index + 5.), breath.inputs['W'])
    live = g.m('MULTIPLY_ADD', breath.outputs['Fac'], .5, .75)          # 0.75 to 1.25

    # length and width
    reach = g.m('MULTIPLY', live, 1.7)
    along = g.m('MULTIPLY', g.smooth(x, -.22, .12),
                g.m('EXPONENT', g.m('MULTIPLY', g.m('DIVIDE', xp, reach), -1.)))
    along = g.m('MULTIPLY', along, g.m('SUBTRACT', 1., g.smooth(x, 4.2, 7.4)))
    ragged = g.m('MULTIPLY', torn, g.m('MULTIPLY_ADD', g.smooth(x, 0., 2.2), .62, .10))
    radius = g.m('MAXIMUM', g.m('ADD', g.m('MULTIPLY_ADD', xp, -.022, .52), ragged), .16)
    rho = g.m('DIVIDE', r, radius)

    # mantle: orange inside, violet at the edge, nothing beyond
    ramp = N.new('ShaderNodeValToRGB')
    L.new(rho, ramp.inputs[0])
    stops = ((0., (1., .50, .17)), (.38, (1., .27, .045)), (.68, (.55, .15, .46)), (.90, (.17, .08, .50)), (1., (.02, .01, .08)))
    el = ramp.color_ramp.elements
    while len(el) < len(stops):
        el.new(.5)
    for e, (p, c) in zip(el, stops):
        e.position, e.color = p, (*c, 1)
    soft = g.m('SUBTRACT', 1., g.smooth(rho, .30, 1.0))
    weight = g.m('MULTIPLY', g.m('MULTIPLY', soft, along), g.m('MULTIPLY_ADD', torn, 1.1, 1.0))
    scale = N.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    L.new(ramp.outputs['Color'], scale.inputs[0])
    L.new(g.m('MULTIPLY', weight, MANTLE), scale.inputs['Scale'])
    colour = scale.outputs[0]

    # pale core at the lip
    core = g.m('MULTIPLY', g.gauss(r, .27),
               g.m('MULTIPLY', g.smooth(x, -.22, .05),
                   g.m('EXPONENT', g.m('MULTIPLY', xp, -1. / .75))))
    colour = g.add(colour, g.tint(g.m('MULTIPLY', core, CORE), (1., .93, .86)))

    # shock diamonds: one nozzle diameter apart, each weaker, shivering a little along the jet
    phase = g.m('MULTIPLY', g.m('ADD', g.m('SUBTRACT', x, .72), g.m('MULTIPLY', torn, .16)), 6.2831853 / PITCH)
    wave = g.m('MULTIPLY_ADD', g.m('COSINE', phase), .5, .5)
    knot = g.m('MULTIPLY_ADD', g.m('POWER', wave, 2.5), .78, .22)     # the core runs on between them
    knot = g.m('MULTIPLY', knot, g.m('MULTIPLY', g.smooth(x, .05, .45),
                                     g.m('EXPONENT', g.m('MULTIPLY', xp, -1. / 1.45))))
    knot = g.m('MULTIPLY', knot, g.m('SUBTRACT', 1., g.smooth(x, 3.1, 4.0)))
    knot = g.m('MULTIPLY', knot, g.gauss(r, g.m('MULTIPLY_ADD', wave, .19, .115)))
    colour = g.add(colour, g.tint(g.m('MULTIPLY', knot, KNOT), (1., .80, .55)))

    em = N.new('ShaderNodeEmission')
    L.new(colour, em.inputs['Color'])
    L.new(live, em.inputs['Strength'])
    out = N.new('ShaderNodeOutputMaterial')
    L.new(em.outputs[0], out.inputs['Volume'])
    mat.cycles.volume_step_rate = .1          # about 5 cm: the diamonds are 30 cm long
    mat.cycles.homogeneous_volume = False
    return mat


def build(scene):
    jet = base.jet()
    pipes = []
    inv = jet.matrix_world.inverted()
    for i in range(4):                       # where the delivered trails begin, if they are there
        ob = bpy.data.objects.get('Air_Exhaust_%d' % i)
        if ob is None or len(ob.data.vertices) < 20:
            pipes = list(PIPES)
            break
        c = sum((ob.matrix_world @ v.co for v in ob.data.vertices[:20]), Vector()) / 20.
        c = inv @ c
        pipes.append((LIP_X, c.y, c.z))
    x0, x1, h = BOX
    made = []
    for i, lip in enumerate(pipes):
        verts = [(x, y, z) for x in (x0, x1) for y in (-h, h) for z in (-h, h)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me = bpy.data.meshes.new('S1_Reheat_%d' % i)
        me.from_pydata(verts, [], faces)
        me.materials.append(_material(i))
        ob = bpy.data.objects.new('S1_Reheat_%d' % i, me)
        scene.collection.objects.link(ob)
        ob.parent = jet
        ob.location = lip
        ob.visible_shadow = ob.visible_diffuse = False
        ob.visible_volume_scatter = False
        made.append(ob)
    if SHIMMER:
        made += _shimmer(scene, jet, pipes)
    return made
