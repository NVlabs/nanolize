"""Match the port return to its backing sheet and low weather to the dust.

Only patch known material connections on a complete join. The original
materials and all keyed inputs, lights and geometry stay in place.
"""
import bpy
import numpy as np
import base


def _present(*names):
    return all(bpy.data.collections.get(k) and
               not bpy.data.collections.get('PROXY_'+k) for k in names)


def _tree(name):
    mat = bpy.data.materials.get(name)
    if mat and mat.use_nodes and mat.node_tree and not mat.node_tree.nodes.get('E_Join'):
        return mat.node_tree


def _source(node, key):
    if node and key in node.inputs and node.inputs[key].is_linked:
        return node.inputs[key].links[0].from_socket


def _field(tree):
    if tree:
        for node in tree.nodes:
            if node.type == 'GROUP' and node.node_tree and node.node_tree.name == 'E_Field':
                if all(k in node.outputs for k in ('Range', 'Sky', 'Partial')):
                    return node.outputs


class _Join:
    """Place the correction below the recipe it belongs to."""
    def __init__(self, tree, anchor, label):
        self.tree = tree
        self.frame = tree.nodes.new('NodeFrame')
        self.frame.name = 'E_Join'
        self.frame.label = label
        self.frame.location = (anchor.location.x - 1400, anchor.location.y - 1350)
        self.rows = {}

    def node(self, kind, col, label=''):
        n = self.tree.nodes.new('ShaderNode'+kind)
        n.parent = self.frame
        n.location = (col * 215, self.rows.get(col, 0))
        self.rows[col] = n.location.y - 315
        n.label = label
        return n

    def wire(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def calc(self, col, operation, a, b, vector=False):
        n = self.node('VectorMath' if vector else 'Math', col)
        n.operation = operation
        self.wire(a, n.inputs[0])
        self.wire(b, n.inputs[3 if operation == 'SCALE' else 1])
        return n.outputs[0]

    def ramp(self, col, value, start, end, low, high, label):
        n = self.node('MapRange', col, label)
        n.interpolation_type = 'SMOOTHSTEP'
        for i, v in enumerate((value, start, end, low, high)):
            self.wire(v, n.inputs[i])
        return n.outputs[0]


def _return():
    if not _present('EDGE', 'RIB', 'SKIN'):
        return
    shell = bpy.data.objects.get('E_001.Port.Ogive')
    if not shell or shell.type != 'MESH':
        return
    mesh = shell.data
    key = 'E_Return_match'
    if mesh.attributes.get(key) or mesh.materials.find('E_SKIN_Enamel') < 0:
        return
    paints = []
    for name in ('E_EDGE_Enamel', 'E_RIB_Enamel'):
        tree = _tree(name)
        if not tree or mesh.materials.find(name) < 0:
            return
        p = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if any(_source(p, k) is None for k in ('Roughness', 'Coat Weight', 'Coat Roughness')):
            return
        paints.append((tree, p))

    # Distances in the undeformed metal. The lattice carries this mask.
    # Let the polish meet SKIN's .56/.078 coat just before the .575 m seal.
    # Preserve the stronger polish across the lip and out by the tip lamp.
    co = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co', co)
    x, y, _ = co.reshape(-1, 3).T
    u = x - np.array([base.LE(v) for v in y])
    def ease(v):
        a = v.clip(0., 1.)
        return a*a*(3.-2.*a)
    span = ease((-y-2.65)/.99) * ease((9.9+y)/1.7)
    lap = span * ease((u-.225)/.34)
    match = np.column_stack((lap, span*.294, np.zeros_like(lap))).astype('f')
    attr = mesh.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
    attr.data.foreach_set('vector', match.ravel())
    for tree, p in paints:
        g = _Join(tree, p, 'Port return • backing sheet and lacquer')
        a = g.node('Attribute', 0)
        a.attribute_name = key
        layers = g.node('SeparateXYZ', 1)
        g.wire(a.outputs['Vector'], layers.inputs[0])
        lap, minimum, _ = layers.outputs
        # Same satin floor either side of the seal. Exempt exposed metal.
        metal = _source(p, 'Metallic')
        if metal is not None:
            keep = g.ramp(1, metal, .055, .18, 1., 0., 'Paint only')
            minimum = g.calc(2, 'MULTIPLY', minimum, keep)
        r = g.calc(4, 'MAXIMUM', _source(p, 'Roughness'), minimum)
        g.wire(r, p.inputs['Roughness'])
        for k, target in (('Coat Weight', .57), ('Coat Roughness', .074)):
            old = _source(p, k)
            delta = g.calc(2, 'SUBTRACT', target, old)
            g.wire(g.calc(4, 'ADD', old, g.calc(3, 'MULTIPLY', lap, delta)), p.inputs[k])


def _low_banks():
    if not _present('BANKS', 'TOWERS', 'DISTANT', 'LIFE'):
        return
    tree = _tree('BANKS_EMIT_Dusty_altocumulus')
    f = _field(tree)
    if f is None:
        return
    sky = next((n for n in tree.nodes if n.type == 'EMISSION' and
                n.label == 'Skylight in suspension'), None)
    old = _source(sky, 'Strength')
    if old is None:
        return
    # The slant path through dusty air to the 4 km banks exceeds that to
    # the summits. Let the warm scattering recede into haze. Preserve the
    # cold fill, baked optical depths, solar casts and deep twilight.
    g = _Join(tree, sky, 'Aerial perspective below the two high crowns')
    loss = g.ramp(0, f['Range'], 18000., 47000., .15, .55, 'Low slant path')
    dusk = g.ramp(0, f['Partial'], .48, .8, 1., 0., 'Fading sky')
    day = g.ramp(0, f['Partial'], .10, .34, 0., 1., 'Above residual fill')
    weight = g.calc(2, 'MULTIPLY', loss, g.calc(1, 'MULTIPLY', day, dusk))
    g.wire(g.calc(4, 'MULTIPLY', old, g.calc(3, 'SUBTRACT', 1., weight)), sky.inputs['Strength'])


def _shadow_receiver():
    if not _present('BANKS', 'LIFE', 'LAND'):
        return
    tree = _tree('LAND_EMIT_Dusty sandstone')
    f = _field(tree)
    if f is None:
        return
    ground, air = tree.nodes.get('Moving cloud shadows'), tree.nodes.get('Near air')
    if not ground or ground.type != 'BSDF_DIFFUSE' or not air or air.type != 'EMISSION':
        return
    sand, mist = _source(ground, 'Color'), _source(air, 'Color')
    if sand is None or mist is None:
        return
    # Both LIFE and LAND scatter light. Under the banks, let a fraction
    # of LAND's low dust respond to the real casts via its diffuse surface.
    # Keep the long slant paths, shadowed west and contact values intact.
    g = _Join(tree, ground, 'Dust near the ground • bank shadows')
    near = g.ramp(0, f['Range'], 25000., 52000., .56, 0., 'Short path')
    east = g.ramp(0, f['Sky'], .28, .79, 0., 1., 'Clear of the western shadow')
    day = g.ramp(0, f['Partial'], .12, .55, 0., 1., 'Light above twilight')
    part = g.calc(2, 'MULTIPLY', g.calc(1, 'MULTIPLY', near, east), day)
    # Inverse RGB response of the unoccluded diffuse receiver in the east.
    # Keep the sand colour while transferring the same portion out of air.
    dust = g.calc(2, 'MULTIPLY', mist, (4.65, 3.83, 2.75), True)
    low = g.calc(3, 'SCALE', dust, part, True)
    g.wire(g.calc(4, 'ADD', sand, low, True), ground.inputs['Color'])
    keep = g.calc(3, 'SUBTRACT', 1., part)
    g.wire(g.calc(4, 'SCALE', mist, keep, True), air.inputs['Color'])


def finish():
    _return()
    _low_banks()
    _shadow_receiver()
