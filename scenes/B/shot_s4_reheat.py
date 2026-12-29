"""S4 · reheat. A translucent flame behind each pair of nozzles.

One emission-only volume per nacelle, in aircraft coordinates and carried
by the airframe. Nothing here lights the ground or the skin: the boxes are
seen by camera and transmission rays only. Motion is in node values.
"""
import bpy

import base

GAIN = 1.0
LENGTH = 9.6          # m aft of the lip to the end of the box
SPACING = 1.02        # m between shock cells, about 0.8 of the exit diameter
FIRST = .95           # m aft of the lip to the first cell


class _N:
    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes
        self.l = tree.links

    def _set(self, socket, v):
        if hasattr(v, 'links'):
            self.l.new(v, socket)
        elif v is not None:
            socket.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.n.new('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            self._set(n.inputs[i], v)
        return n.outputs[0]

    def mul(self, a, *xs):
        for x in xs:
            a = self.math('MULTIPLY', a, x)
        return a

    def add(self, a, *xs):
        for x in xs:
            a = self.math('ADD', a, x)
        return a

    def sm(self, x, a, b, lo=0., hi=1.):
        n = self.n.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        for i, v in enumerate((x, a, b, lo, hi)):
            self._set(n.inputs[i], v)
        return n.outputs[0]

    def scale(self, colour, k):
        n = self.n.new('ShaderNodeVectorMath')
        n.operation = 'SCALE'
        n.inputs[0].default_value = colour
        self._set(n.inputs['Scale'], k)
        return n.outputs[0]

    def vadd(self, a, b):
        n = self.n.new('ShaderNodeVectorMath')
        n.operation = 'ADD'
        self.l.new(a, n.inputs[0])
        self.l.new(b, n.inputs[1])
        return n.outputs[0]

    def vmix(self, f, a, b):
        n = self.n.new('ShaderNodeMix')
        n.data_type = 'VECTOR'
        self._set(n.inputs['Factor'], f)
        n.inputs['A'].default_value = a
        n.inputs['B'].default_value = b
        return n.outputs['Result']

    def noise(self, vec, w, scale, detail=2., rough=.55):
        n = self.n.new('ShaderNodeTexNoise')
        n.noise_dimensions = '4D'
        self.l.new(vec, n.inputs['Vector'])
        self._set(n.inputs['W'], w)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return n.outputs[0]


def _material(side, pipes):
    mat = bpy.data.materials.new('S4_EMIT_Reheat plume.' + side)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = _N(tree)
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    seed = 0. if side == 'P' else 41.3

    # Time: the gas crosses the whole flame in a small part of one frame,
    # so the fine structure is new on every frame. Linear, never repeating.
    clock = tree.nodes.new('ShaderNodeValue')
    clock.name = clock.label = 'S4_Flame time'
    clock.outputs[0].default_value = seed
    clock.outputs[0].keyframe_insert('default_value', frame=1)
    clock.outputs[0].default_value = seed + 69*.83
    clock.outputs[0].keyframe_insert('default_value', frame=70)
    # Fuel flow wanders a little: an irregular change of the whole flame.
    surge = tree.nodes.new('ShaderNodeValue')
    surge.name = surge.label = 'S4_Flame surge'
    surge.outputs[0].default_value = 1.
    surge.outputs[0].keyframe_insert('default_value', frame=1)
    for fc in tree.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
        if 'S4_Flame surge' in fc.data_path:
            fc.extrapolation = 'CONSTANT'
            for scale, strength, phase in ((2.7, .17, 3.1), (7.9, .12, 18.6)):
                m = fc.modifiers.new('NOISE')
                m.scale, m.strength, m.depth = scale, strength, 1
                m.phase = phase + seed
                m.offset = seed

    co = tree.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(co, sep.inputs[0])
    px, py, pz = sep.outputs
    x = g.math('SUBTRACT', px, base.LIP_X)

    # Streaks drawn out along the jet, finer rolls across it.
    stretch = tree.nodes.new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    tree.links.new(co, stretch.inputs[0])
    stretch.inputs[1].default_value = (.42, 1.9, 1.9)
    w = clock.outputs[0]
    rag = g.noise(stretch.outputs[0], w, 1.0, 2.5, .58)
    rag = g.math('SUBTRACT', rag, .5)
    puff = g.noise(stretch.outputs[0], g.math('MULTIPLY', w, .37), .33, 1., .5)

    onset = g.sm(x, -.04, .16)
    # The outline loosens with distance from the lip.
    loosen = g.sm(x, .15, 4.5, .22, 1.25)
    radius = g.math('MULTIPLY_ADD', x, -.027, base.LIP_R - .015)
    tail = g.sm(x, .9, 8.8, 1., 0.)
    tail = g.mul(tail, tail, g.sm(puff, .2, .8, .72, 1.18))
    late = g.sm(x, 2.5, 7.5, 0., .26)
    hot = g.mul(g.math('EXPONENT', g.math('MULTIPLY', x, -1/.38)), onset)
    # Shock cells stand still on the nozzle. Each is a soft rhombus,
    # smaller and fainter than the one before it. No two engines are
    # trimmed alike: each pipe has its own spacing.
    def shock_cells(first, spacing):
        u = g.math('DIVIDE', g.math('SUBTRACT', x, first), spacing)
        cell = g.math('FLOOR', g.math('ADD', u, .5))
        along = g.math('ABSOLUTE', g.math('SUBTRACT', u, cell))
        order = g.math('MAXIMUM', cell, 0.)
        decay = g.math('EXPONENT', g.math("MULTIPLY", order, -.85))
        girth = g.math('MULTIPLY', g.math('EXPONENT', g.math('MULTIPLY', order, -.22)), .40)
        cells = g.mul(decay, g.sm(u, -.62, -.42), g.sm(x, 2.2, 4.3, 1., 0.),
                      g.sm(puff, .25, .75, .78, 1.2))
        return g.math('DIVIDE', along, .40), girth, cells
    streak = g.sm(rag, -.25, .25, .68, 1.32)
    # Finer striations drawn along the jet, inside the body only.
    fine = g.noise(stretch.outputs[0], g.math('MULTIPLY_ADD', w, 1.3, 7.7), 3.4, 2., .55)
    streak = g.mul(streak, g.sm(fine, .30, .70, .74, 1.26))

    total = None
    for i, (_, y0, z0) in enumerate(pipes):
        along, girth, cells = shock_cells(FIRST+(.07, -.03)[i], SPACING*(.955, 1.04)[i])
        dy = g.math('SUBTRACT', py, y0)
        dz = g.math('SUBTRACT', pz, z0)
        r = g.math('SQRT', g.add(g.mul(dy, dy), g.mul(dz, dz)))
        rw = g.mul(r, g.math('MULTIPLY_ADD', rag, loosen, 1.))
        q = g.math('DIVIDE', rw, radius)
        body = g.mul(g.sm(q, .42, 1., 1., 0.), onset, tail, streak)
        edge = g.math('ADD', g.sm(q, .45, .92, 0., .68), late, clamp=True)
        colour = g.vmix(edge, (1., .33, .05), (.34, .20, .85))
        glow = g.scale((1., 1., 1.), g.mul(body, 1.3))
        mult = tree.nodes.new('ShaderNodeVectorMath')
        mult.operation = 'MULTIPLY'
        tree.links.new(colour, mult.inputs[0])
        tree.links.new(glow, mult.inputs[1])
        part = mult.outputs[0]
        # The mixing layer burns thin and cool: a violet skin.
        skin = g.mul(g.sm(q, .50, .90), g.sm(q, .90, 1.16, 1., 0.), g.sm(x, .05, .9),
                     g.sm(x, 1.5, 5.5, 1., .3), tail)
        part = g.vadd(part, g.scale((.40, .21, .84), g.mul(skin, .32)))
        # Pale core, widest and brightest at the lip.
        k = g.math('DIVIDE', rw, .27)
        core = g.mul(g.math('EXPONENT', g.mul(k, k, -1.)), hot)
        part = g.vadd(part, g.scale((1., .88, .66), g.mul(core, 6.)))
        rs = g.mul(r, g.math('MULTIPLY_ADD', rag, .38, 1.))
        rhombus = g.add(along, g.math('DIVIDE', rs, girth))
        diamond = g.mul(g.sm(rhombus, .30, 1., 1., 0.), cells)
        # A thin luminous thread joins the cells into one jet.
        j = g.math('DIVIDE', rs, .17)
        thread = g.mul(g.math('EXPONENT', g.mul(j, j, -1.)), onset, g.sm(x, 1.2, 5.2, 1., 0.))
        part = g.vadd(part, g.scale((1., .66, .34), g.mul(thread, 2.2)))
        part = g.vadd(part, g.scale((1., .80, .50), g.mul(diamond, 12.5)))
        total = part if total is None else g.vadd(total, part)

    emit = tree.nodes.new('ShaderNodeEmission')
    tree.links.new(total, emit.inputs['Color'])
    tree.links.new(g.mul(surge.outputs[0], GAIN), emit.inputs['Strength'])
    tree.links.new(emit.outputs[0], out.inputs['Volume'])
    # The shock cells are a few decimetres long: march finely in here.
    mat.cycles.volume_step_rate = .09
    return mat


def _box(name, x0, x1, y0, y1, z0, z1):
    v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    f = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i+1) % 4, (i+1) % 4+4, i+4) for i in range(4)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    return me


def build(scene):
    plane = base.jet()
    made = []
    for side, pipes in (('P', base.PIPES[:2]), ('S', base.PIPES[2:])):
        yc = .5*(pipes[0][1]+pipes[1][1])
        zc = .5*(pipes[0][2]+pipes[1][2])
        me = _box('S4_Reheat plume.'+side, base.LIP_X-.05, base.LIP_X+LENGTH,
                  yc-1.75, yc+1.75, zc-1.1, zc+1.1)
        me.materials.append(_material(side, pipes))
        ob = bpy.data.objects.new(me.name, me)
        scene.collection.objects.link(ob)
        ob.parent = plane
        # Seen, and seen through the hot air. It lights nothing.
        ob.visible_diffuse = False
        ob.visible_glossy = False
        ob.visible_shadow = False
        ob.visible_volume_scatter = False
        made.append(ob)
    return made
