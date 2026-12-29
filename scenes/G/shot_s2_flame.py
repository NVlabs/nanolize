"""Cruise flame at the four round exits of 001, for S2.

A short, steady, optically thin flame behind each exit: an emission-only
volume in aircraft coordinates (blue-white core, blue sheath, faint violet
tail gone by about one and a half exit diameters), a warm glow deep in the
bore, a wavering tail, and one weak warm lamp per exit in view (the
starboard pair) that reaches only the rear edge of the nacelle. Everything is parented to the aircraft and
moves by keyed node values and F-curve noise: nothing needs Python on the
farm. Camera, shutter, focus, the set and its light are not touched.
"""
from math import cos, sin, tau

import bpy
import base
import shared
import craft

EXIT_X = 47.61                      # exit plane, aircraft metres (shared._wing_pod)
R_EXIT = .573                       # cruise exit radius; one diameter is 1.146 m
X0, X1, R_DOMAIN = -1.45, 3.40, .92
GAIN = 1.6                          # emissivity of the core, per metre of sightline
BORE_W = 95.                        # lamp inside each jetpipe
EDGE_W = 16.                        # lamp that lays the flame's light on the rear edge


def _pipe_z(y):
    return -1.494 - .032*(y - 4.90)


class _G:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.n = 0

    def node(self, kind, label=None):
        node = self.tree.nodes.new('ShaderNode' + kind)
        node.location = (220*(self.n % 12), -210*(self.n // 12))
        self.n += 1
        if label:
            node.name = node.label = 'S2 flame ' + label
        return node

    def put(self, node, *values):
        for i, v in enumerate(values):
            if v is None:
                continue
            if isinstance(v, (int, float, tuple)):
                node.inputs[i].default_value = v
            else:
                self.tree.links.new(v, node.inputs[i])
        return node.outputs[0]

    def m(self, op, a, b=None, c=None, clamp=False):
        node = self.node('Math')
        node.operation = op
        node.use_clamp = clamp
        return self.put(node, a, b, c)

    def smooth(self, v, lo, hi):
        node = self.node('MapRange')
        node.interpolation_type = 'SMOOTHSTEP'
        return self.put(node, v, lo, hi, 0., 1.)

    def gauss(self, x, length):
        """exp(-(x/length)^2)"""
        q = self.m('DIVIDE', x, length)
        return self.m('POWER', 2.718282, self.m('MULTIPLY', self.m('MULTIPLY', q, q), -1.))

    def scaled(self, value, rgb, gain):
        node = self.node('VectorMath')
        node.operation = 'SCALE'
        node.inputs[0].default_value = tuple(c*gain for c in rgb)
        self.tree.links.new(value, node.inputs['Scale'])
        return node.outputs[0]

    def add(self, a, b):
        node = self.node('VectorMath')
        node.operation = 'ADD'
        return self.put(node, a, b)


def _material(index, seed):
    g = _G('S2_EMIT_Cruise flame %d' % index)
    co = g.node('TexCoord', 'Jetpipe axes').outputs['Object']
    sep = g.node('SeparateXYZ')
    g.put(sep, co)
    x = sep.outputs[0]
    radial = g.node('VectorMath')
    radial.operation = 'MULTIPLY'
    g.put(radial, co, (0., 1., 1.))
    length = g.node('VectorMath')
    length.operation = 'LENGTH'
    g.put(length, radial.outputs[0])
    rho = length.outputs['Value']
    aft = g.m('MAXIMUM', x, 0.)

    # The gas travels aft: one keyed value, linear, any frame in any order.
    flow = g.node('Value', 'Flow')
    for frame in (-4, 160):
        flow.outputs[0].default_value = seed + frame*.13
        flow.outputs[0].keyframe_insert('default_value', frame=frame)
    for fc in g.tree.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'
    g.tree.animation_data.action.name = g.mat.name + '.flow'
    moved = g.node('Mapping')
    moved.vector_type = 'POINT'
    comb = g.node('CombineXYZ')
    g.put(comb, g.m('MULTIPLY', flow.outputs[0], -1.), seed, 0.)
    g.put(moved, co, comb.outputs[0])
    moved.inputs['Scale'].default_value = (.55, 1.9, 1.9)
    noise = g.node('TexNoise', 'Turbulence')
    noise.noise_dimensions = '4D'
    g.put(noise, moved.outputs[0])
    noise.inputs['W'].default_value = 0.
    g.tree.links.new(g.m('MULTIPLY', flow.outputs[0], .31), noise.inputs['W'])
    noise.inputs['Scale'].default_value = 1.7
    noise.inputs['Detail'].default_value = 2.5
    noise.inputs['Roughness'].default_value = .55
    swing = g.m('SUBTRACT', noise.outputs[0], .5)

    # Heat shimmer: the edge of the gas wavers more the further aft it is.
    waver = g.m('MULTIPLY_ADD', g.m('MULTIPLY', swing, g.smooth(x, .15, 1.7)), .95, 1.)
    rho_w = g.m('MULTIPLY', rho, waver)
    breath = g.m('MULTIPLY_ADD', swing, .42, 1.)

    # A slightly converging column, soft to nothing at its edge.
    # Just behind the lip the gas swells a little (it leaves at more than the pressure of the air at 17 km).
    reach = g.m('MULTIPLY_ADD', g.m('DIVIDE', aft, 1.7, clamp=True), -.22, .50)
    reach = g.m('MULTIPLY_ADD', g.smooth(x, 0., .35), .09, reach)
    s = g.m('SUBTRACT', 1., g.m('DIVIDE', rho_w, reach), clamp=True)
    wide = g.m('MULTIPLY_ADD', g.smooth(x, 0., .55), .12, reach)
    s_wide = g.m('SUBTRACT', 1., g.m('DIVIDE', rho_w, wide), clamp=True)
    # Faint standing cells of an under-expanded jet; they die within a diameter.
    cells = g.m('MULTIPLY_ADD',
                g.m('MULTIPLY', g.m('COSINE', g.m('MULTIPLY', g.m('SUBTRACT', x, .30), tau/.66)),
                    g.gauss(aft, 1.25)), .30, 1.)
    inside = g.smooth(x, -.95, -.05)
    lit = g.m('MULTIPLY', g.m('MULTIPLY', inside, breath), cells)

    core = g.m('MULTIPLY', g.m('POWER', s, 4.5), g.gauss(aft, .98))
    sheath = g.m('MULTIPLY', g.m('POWER', s, 1.1), g.gauss(aft, 1.36))
    tail = g.m('MULTIPLY', g.m('POWER', s_wide, 1.3), g.gauss(aft, 1.95))
    col = g.scaled(g.m('MULTIPLY', core, lit), (.58, .81, 1.), 1.9)
    col = g.add(col, g.scaled(g.m('MULTIPLY', sheath, lit), (.09, .27, 1.), .95))
    col = g.add(col, g.scaled(g.m('MULTIPLY', tail, lit), (.36, .13, .90), .30))

    # The hot liner and turbine end, seen only through the opening.
    deep = g.node('MapRange')
    deep.interpolation_type = 'SMOOTHSTEP'
    deep_v = g.put(deep, x, -.20, -1.25, 0., 1.)
    bore = g.m('MULTIPLY', deep_v,
               g.m('POWER', g.m('SUBTRACT', 1., g.m('DIVIDE', rho, .48), clamp=True), .8))
    col = g.add(col, g.scaled(bore, (1., .38, .09), .85))

    em = g.node('Emission', 'Gas')
    g.put(em, col, GAIN)
    out = g.node('OutputMaterial')
    g.tree.links.new(em.outputs[0], out.inputs['Volume'])
    if hasattr(g.mat.cycles, 'volume_step_rate'):
        g.mat.cycles.volume_step_rate = .25
    if hasattr(g.mat.cycles, 'homogeneous_volume'):
        g.mat.cycles.homogeneous_volume = False
    return g.mat


def _domain(name, mat):
    n = 28
    verts = [(x, R_DOMAIN*cos(tau*j/n), R_DOMAIN*sin(tau*j/n)) for x in (X0, X1) for j in range(n)]
    faces = [(j, (j+1) % n, n+(j+1) % n, n+j) for j in range(n)]
    faces += [tuple(range(n-1, -1, -1)), tuple(range(n, 2*n))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    return ob


def _lamp(name, watts, rgb, radius, receiver):
    light = bpy.data.lights.new(name, 'POINT')
    light.energy = watts
    light.color = rgb
    light.shadow_soft_size = radius
    light.cycles.max_bounces = 1
    light.specular_factor = .45
    ob = bpy.data.objects.new(name, light)
    ob.light_linking.receiver_collection = receiver
    ob.visible_camera = False
    return ob


def add(scene):
    jet = base.jet()
    col = bpy.data.collections.new('S2_Cruise flame')
    scene.collection.children.link(col)
    # Only the nacelles take the light of their own exhaust.
    receiver = bpy.data.collections.new('S2_Nacelles')
    pods = bpy.data.collections.get('PODS')
    seen = set()
    for ob in scene.objects:
        if ob.type != 'MESH' or ob.name in seen:
            continue
        if (pods and ob.name in pods.all_objects) or ob.name.startswith('PODS_') \
                or 'Olympus' in ob.name or '.Lip' in ob.name:
            receiver.objects.link(ob)
            seen.add(ob.name)
    k = 0
    for sgn, side in ((1, 'Starboard'), (-1, 'Port')):
        for y in shared._WING_PIPES:
            k += 1
            centre = (EXIT_X, sgn*y, _pipe_z(y))
            flame = _domain('S2_Cruise flame.%s.%d' % (side, k), _material(k, 3.7*k))
            parts = [(flame, (0., 0., 0.))]
            if sgn > 0:
                # The port nacelle never enters this frame: its flames are there, its lamps are not needed.
                bore = _lamp('S2_LAMP_Bore glow.%s.%d' % (side, k), BORE_W, (1., .34, .07), .22, receiver)
                edge = _lamp('S2_LAMP_Exhaust light.%s.%d' % (side, k), EDGE_W, (1., .56, .30), .30, receiver)
                parts += [(bore, (-.80, 0., 0.)), (edge, (.42, 0., -.78))]
                # A steady engine: the light wanders by a few per cent only.
                craft.flicker(bore, amount=.05, frames_per_change=9., seed=40+k)
                craft.flicker(edge, amount=.07, frames_per_change=6., seed=60+k)
            for ob, offset in parts:
                col.objects.link(ob)
                ob.parent = jet
                ob.location = tuple(c + d for c, d in zip(centre, offset))
    return col
