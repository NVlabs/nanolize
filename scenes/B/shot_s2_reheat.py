"""S2 • Reheat in daylight. Four thin luminous volumes on the jet axes.

Each plume is an emission-only volume carried by the aircraft, from just
inside a lip to about four and a half exit diameters aft. It absorbs and
scatters nothing, so sky, scrub and soot are seen through it, and it throws
no light on the asphalt or the skin. Local x is aft of the lip, in metres.
Motion lives in the file: two linear clocks and a per-frame pressure track.
"""
import math
import random

import bpy

import base

D = 2*base.LIP_R
LENGTH, WIDTH = 4.9*D, 1.12       # bounds aft of the lip, and radius
HALF = .36                        # half length of a shock cell, in exit diameters
# No two pipes run at quite the same pressure: where the cells begin and
# how far apart they stand, per pipe, in exit diameters.
CELLS = ((.52, .93), (.78, .93), (.73, .95), (.60, .95))
# Radiance per metre of path, scene linear. The core is short and pale,
# the cells warm, the body orange, the mixing layer violet.
CORE = (.72, .60, .47)
CELL = (3.2, 2.15, 1.05)
BODY = (.37, .145, .040)
RIM = (.019, .013, .058)


class _Graph:
    def __init__(self, nt):
        self.nt = nt

    def node(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, socket, value):
        if value is None:
            return
        if isinstance(value, bpy.types.NodeSocket):
            self.nt.links.new(value, socket)
        else:
            socket.default_value = value

    def m(self, op, a, b=None, c=None):
        n = self.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def v(self, op, a, b=None, c=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        self.put(n.inputs[3], scale)
        return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT') else 'Vector']

    def step(self, x, lo, hi, a=0., b=1.):
        n = self.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        for i, v in enumerate((x, lo, hi, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def decay(self, x, length):
        return self.m('EXPONENT', self.m('MULTIPLY', x, -1./length))

    def noise(self, co, w, detail=2., rough=.55):
        n = self.node('ShaderNodeTexNoise', noise_dimensions='4D')
        self.put(n.inputs['Vector'], co)
        self.put(n.inputs['W'], w)
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return self.m('SUBTRACT', n.outputs[0], .5)

    def track(self, label, keys, linear=False):
        n = self.node('ShaderNodeValue', label=label)
        n.name = label
        for f, value in keys:
            n.outputs[0].default_value = value
            n.outputs[0].keyframe_insert('default_value', frame=f)
        return n.outputs[0]


def _pressure(k):
    """Slow breathing with quick, unequal steps. Seeded, never periodic."""
    rng = random.Random(5931 + 17*k)
    slow = [rng.uniform(-1, 1) for _ in range(16)]
    keys, quick = [], 0.
    for f in range(-3, 76):
        u = (f + 3)/6.
        i = int(u)
        a = u - i
        a = a*a*(3 - 2*a)
        quick = .45*quick + .55*rng.uniform(-1, 1)
        keys.append((f, 1. + .075*(slow[i]*(1 - a) + slow[i + 1]*a) + .085*quick))
    return keys


def _material(k):
    mat = bpy.data.materials.new('S2_EMIT_Reheat plume.%d' % (k + 1))
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    g = _Graph(nt)
    co = g.node('ShaderNodeTexCoord').outputs['Object']
    part = g.node('ShaderNodeSeparateXYZ')
    g.put(part.inputs[0], co)
    r = g.v('LENGTH', g.v('MULTIPLY', co, (0., 1., 1.)))
    s = g.m('DIVIDE', part.outputs['X'], D)
    aft = g.m('MAXIMUM', s, 0.)
    clock = g.track('S2_Clock', ((-4, -4/24. + 3.7*k), (76, 76/24. + 3.7*k)))
    load = g.track('S2_Pressure', _pressure(k))

    # Eddies are carried aft and change as they go. Two scales, the
    # larger one drawn out along the stream.
    drift = g.node('ShaderNodeCombineXYZ')
    g.put(drift.inputs[0], g.m('MULTIPLY', clock, -5.3))
    large = g.noise(g.v('MULTIPLY_ADD', co, (.55, 1.5, 1.5), drift.outputs[0]),
                    g.m('MULTIPLY', clock, 2.3))
    fine = g.noise(g.v('MULTIPLY_ADD', co, (1.7, 4.6, 4.6), g.v('SCALE', drift.outputs[0], scale=2.3)),
                   g.m('MULTIPLY', clock, 5.1), 1.5)
    ragged = g.m('MULTIPLY_ADD', large, .36, g.m('MULTIPLY', fine, .17))
    # Clean at the lip, torn further back where the outer air mixes in.
    torn = g.m('MULTIPLY', ragged, g.step(s, 0., 1.6, .12, 1.3))
    stream = g.m('MULTIPLY', g.m('MULTIPLY_ADD', aft, -.068, .98), base.LIP_R)
    rho = g.m('MULTIPLY', g.m('DIVIDE', r, stream), g.m('ADD', torn, 1.))

    # The pale core narrows to a point within one diameter.
    core = g.m('MULTIPLY', g.decay(aft, .36), g.step(g.m('MULTIPLY', rho, g.m('MULTIPLY_ADD', aft, 1.1, 1.)), .36, .95, 1., 0.))
    body = g.m('MULTIPLY', g.decay(aft, 2.5), g.step(rho, .18, 1.08, 1., 0.))
    body = g.m('MULTIPLY', body, g.m('MULTIPLY_ADD', ragged, 2.1, 1.))
    # The cells stretch a little as the pressure in the pipe rises.
    first, spacing = CELLS[k]
    cell = g.m('ADD', g.m('DIVIDE', g.m('SUBTRACT', s, first),
                          g.m('MULTIPLY_ADD', g.m('SUBTRACT', load, 1.), .30, spacing)), 8.)
    along = g.m('MULTIPLY', g.m('PINGPONG', cell, .5), spacing/HALF)
    # The cells keep to the axis, where the stream is still orderly.
    axial = g.m('MULTIPLY', g.m('DIVIDE', r, stream), g.m('MULTIPLY_ADD', torn, .45, 1.))
    lozenge = g.step(g.m('ADD', along, g.m('DIVIDE', axial, .42)), .28, .96, 1., 0.)
    # A thinner luminous thread joins one cell to the next.
    thread = g.m('MULTIPLY', g.step(axial, .08, .42, 1., 0.), .24)
    cells = g.m('MULTIPLY', g.m('MAXIMUM', lozenge, thread),
                g.decay(g.m('MAXIMUM', g.m('SUBTRACT', s, first), 0.), 1.75))
    cells = g.m('MULTIPLY', cells, g.step(s, .12, .42))
    cells = g.m('MULTIPLY', cells, g.m('MULTIPLY_ADD', ragged, 1.1, 1.))
    rim = g.m('MULTIPLY', g.step(rho, .6, .88), g.step(rho, .88, 1.22, 1., 0.))
    # The violet belongs to the open mixing layer, not to the bore.
    rim = g.m('MULTIPLY', g.m('MULTIPLY', rim, g.decay(aft, 1.9)), g.step(s, .02, .55))

    light = g.v('SCALE', CORE, scale=core)
    for colour, amount in ((CELL, cells), (BODY, body), (RIM, rim)):
        light = g.v('ADD', light, g.v('SCALE', colour, scale=amount))
    # A torn, unsteady end rather than a cut. Nothing forward of the lip
    # plane except a short reach into the bore.
    gate = g.m('MULTIPLY', g.step(g.m('MULTIPLY_ADD', ragged, 3.2, s), 3.1, 4.7, 1., 0.),
               g.step(s, -.24, -.10))
    light = g.v('SCALE', light, scale=g.m('MULTIPLY', gate, load))

    gas = g.node('ShaderNodeEmission')
    g.put(gas.inputs['Color'], light)
    gas.inputs['Strength'].default_value = 1.
    out = g.node('ShaderNodeOutputMaterial')
    nt.links.new(gas.outputs[0], out.inputs['Volume'])
    for curve in nt.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = 'LINEAR'
        if 'S2_Clock' in curve.data_path:
            curve.extrapolation = 'LINEAR'
    for holder in (mat, getattr(mat, 'cycles', None)):
        if holder is not None and hasattr(holder, 'volume_step_rate'):
            holder.volume_step_rate = .08
    return mat


def _shell():
    """A closed 20-sided tube along +x, tapered towards its end."""
    n, verts, faces = 20, [], []
    stations = ((-.3, .70), (0., .70), (.5*LENGTH, WIDTH), (LENGTH, WIDTH))
    for x, radius in stations:
        for i in range(n):
            a = 2*math.pi*i/n
            verts.append((x, radius*math.cos(a), radius*math.sin(a)))
    for j in range(len(stations) - 1):
        for i in range(n):
            a, b = j*n + i, j*n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    faces.append(tuple(range(n - 1, -1, -1)))
    faces.append(tuple(range((len(stations) - 1)*n, len(stations)*n)))
    mesh = bpy.data.meshes.new('S2_Reheat plume')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh


def build(scene):
    jet = base.jet()
    mesh = _shell()
    for k, (x, y, z) in enumerate(base.PIPES):
        ob = bpy.data.objects.new('S2_Reheat plume.%d' % (k + 1), mesh.copy() if k else mesh)
        ob.data.materials.append(_material(k))
        scene.collection.objects.link(ob)
        ob.parent = jet
        ob.location = (x, y, z)
        # Seen by the lens and through the hot air only. No light is
        # thrown from it, and nothing is shadowed by it.
        ob.visible_diffuse = False
        ob.visible_glossy = False
        ob.visible_shadow = False
