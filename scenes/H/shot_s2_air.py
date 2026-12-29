"""S2 — the cruise flame at the four exits, and smooth air.

flames(): a small emission volume at each round exit (blue-white core that
fades to violet within about 1.3 nozzle diameters, a warm zone in the bore
and at the lip) and a weak warm lamp that reaches the nacelle only. No heat
shimmer: the far world of this set is seen by camera rays only, so a
refracting sheet of hot air shows nothing behind it.
smooth_air(): seeded noise from the kit (tremble.bake) on the camera and,
with another seed, on an empty that carries the aircraft at its centre of
gravity. All of it is keyframes and animated node values: it lives in the
file.
"""
import sys
import bpy
from mathutils import Vector
import base
import shared

import tremble

EXIT_X = 47.61
EXIT_R = .573
PIPES = base.PODS                      # (4.90, 6.30)
K_FLAME = 7.0                          # emission of the core, per metre of flame
K_BORE = 1.0
LAMP_W = 130.
CAM_SEED, CAM_STRENGTH = 33, 1.0
JET_SEED, JET_STRENGTH = 61, .8
FORM_SEED, FORM_STRENGTH = 72, 1.0


def _zc(y):
    return -1.494-.032*(abs(y)-4.90)


def _linear(tree):
    anim = tree.animation_data
    for fc in base._curves(anim.action, anim.action_slot):
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
        fc.update()


class _G:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.n = 0

    def node(self, kind, *args, op=None, out=0, **props):
        n = self.tree.nodes.new('ShaderNode'+kind)
        self.n += 1
        n.location = (self.n % 9*210, -(self.n//9)*260)
        if op:
            n.operation = op
        for k, v in props.items():
            setattr(n, k, v)
        for i, a in enumerate(args):
            if a is None:
                continue
            if isinstance(a, bpy.types.NodeSocket):
                self.tree.links.new(a, n.inputs[i])
            else:
                n.inputs[i].default_value = a
        return n.outputs[out]

    def m(self, op, a, b=None, c=None):
        return self.node('Math', a, b, c, op=op)

    def gauss(self, x, sigma):
        q = self.m('DIVIDE', x, sigma)
        return self.m('EXPONENT', self.m('MULTIPLY', self.m('MULTIPLY', q, q), -1.))

    def clock(self, per_frame, start=0.):
        v = self.node('Value')
        for f in (1, 127):
            v.default_value = start+per_frame*f
            v.keyframe_insert('default_value', frame=f)
        _linear(self.tree)
        return v


def _flame_material():
    g = _G('S2_EMIT_Cruise flame')
    co = g.node('TexCoord', out='Object')
    sep = g.node('SeparateXYZ', co)
    x = sep.node.outputs[0]
    s = g.m('DIVIDE', x, 2.*EXIT_R)
    rr = g.m('DIVIDE', g.node('VectorMath', g.node('VectorMath', co, (0., 1., 1.), op='MULTIPLY'), op='LENGTH', out=1), EXIT_R)
    # A converging core and a wide thin mantle, both without an edge.
    w = g.m('MAXIMUM', g.m('SUBTRACT', .58, g.m('MULTIPLY', s, .25)), .15)
    core = g.gauss(rr, w)
    mantle = g.m('MULTIPLY', g.gauss(rr, g.m('MAXIMUM', g.m('SUBTRACT', .98, g.m('MULTIPLY', s, .30)), .3)), .21)
    body = g.m('ADD', core, mantle)
    # Blue-white at the lip, violet by one diameter, gone at 1.5.
    fac = g.m('DIVIDE', g.m('ADD', s, .12), 1.72)
    ramp = g.node('ValToRGB', fac)
    cr = ramp.node.color_ramp
    stops = ((0., (0., 0., 0.)), (.075, (.80, .88, 1.)), (.20, (.62, .76, 1.)), (.42, (.30, .38, .86)),
             (.68, (.20, .13, .50)), (.86, (.07, .04, .19)), (1., (0., 0., 0.)))
    for i, (p, c) in enumerate(stops):
        e = cr.elements[i] if i < 2 else cr.elements.new(p)
        e.position = p
        e.color = (*c, 1.)
    # Steady: the gas streams aft, the strength changes by a fifth.
    t = g.clock(.11, 3.7)
    flow = g.node('VectorMath', co, (.8, 2.1, 2.1), op='MULTIPLY')
    flow = g.node('VectorMath', flow, g.node('CombineXYZ', g.m('MULTIPLY', t, -4.)), op='ADD')
    noise = g.node('TexNoise', flow, t, 1.6, 2., .55, noise_dimensions='4D')
    live = g.m('ADD', .78, g.m('MULTIPLY', noise, .44))
    blue = g.node('VectorMath', ramp, None, None, g.m('MULTIPLY', g.m('MULTIPLY', body, live), K_FLAME), op='SCALE')
    # The warm point: deep in the bore, and a thin layer of it at the lip.
    deep = g.m('MULTIPLY', g.gauss(g.m('ADD', x, .34), .24), g.gauss(rr, .70))
    lip = g.m('MULTIPLY', g.m('MULTIPLY', g.gauss(g.m('SUBTRACT', x, .05), .14), g.gauss(rr, .80)), .70)
    warm = g.node('VectorMath', (1., .46, .17), None, None,
                  g.m('MULTIPLY', g.m('ADD', deep, lip), K_BORE), op='SCALE')
    total = g.node('VectorMath', blue, warm, op='ADD')
    em = g.node('Emission', total, 1.)
    out = g.tree.nodes.new('ShaderNodeOutputMaterial')
    out.location = (2100, 0)
    g.tree.links.new(em, out.inputs['Volume'])
    g.mat.cycles.volume_step_rate = .25
    return g.mat


def _tube(name, x0, x1, r, n=20):
    from math import sin, cos, tau
    verts = [(x, r*cos(tau*j/n), r*sin(tau*j/n)) for x in (x0, x1) for j in range(n)]
    faces = [(j, (j+1) % n, n+(j+1) % n, n+j) for j in range(n)]
    faces += [tuple(range(n))[::-1], tuple(range(n, 2*n))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    return me


def _child(root, name, data, loc):
    ob = bpy.data.objects.new(name, data)
    (root.users_collection[0] if root.users_collection else bpy.context.scene.collection).objects.link(ob)
    ob.parent = root
    ob.matrix_parent_inverse.identity()
    ob.location = loc
    return ob


def flames(sc):
    root = base.jet()
    mat = _flame_material()
    me = _tube('S2_Cruise flame', -.62, 2.35, .92)
    me.materials.append(mat)
    for i, y in enumerate([sign*p for sign in (-1, 1) for p in PIPES]):
        ob = _child(root, 'S2_Cruise flame.%d' % i, me, (EXIT_X, y, _zc(y)))
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        ob.visible_volume_scatter = False
    y = -.5*(PIPES[0]+PIPES[1])
    # A weak warm light from the port flames, on the nacelle only.
    lamp = bpy.data.lights.new('S2_Flame light', 'POINT')
    lamp.color = (1., .60, .34)
    lamp.shadow_soft_size = .32
    lamp.energy = LAMP_W
    lob = _child(root, 'S2_Flame light', lamp, (EXIT_X+.38, y, _zc(-y)))
    receivers = bpy.data.collections.new('S2_Flame light receivers')
    sc.collection.children.link(receivers)
    for part in root.children_recursive:
        if part.type == 'MESH' and ('Olympus' in part.name or 'Lip' in part.name):
            receivers.objects.link(part)
    lob.light_linking.receiver_collection = receivers
    print('S2 flames: 4 volumes, lamp on', [o.name for o in receivers.objects][:8])


def smooth_air(sc, cam, frames=126):
    """Camera: a long lens on another aircraft (chase). Aircraft: its own
    slow attitude and place (chase, another seed) about its centre of
    gravity, and under that the slow rise and fall of two aircraft flying
    side by side: a purely slow wander of place, four seconds a swing."""
    Matrix = __import__('mathutils').Matrix
    root = base.jet()
    bpy.context.view_layer.update()
    world = root.matrix_world.copy()
    coll = root.users_collection[0] if root.users_collection else sc.collection
    form = bpy.data.objects.new('S2_Formation', None)
    air = bpy.data.objects.new('S2_Smooth air', None)
    for e in (form, air):
        coll.objects.link(e)
        e.empty_display_size = 2.
    if root.parent:
        form.parent = root.parent
    bpy.context.view_layer.update()
    air.parent = form
    air.matrix_parent_inverse = form.matrix_world.inverted()
    air.matrix_world = world @ Matrix.Translation((31.5, 0., -.3))
    bpy.context.view_layer.update()
    root.parent = air
    root.matrix_parent_inverse = air.matrix_world.inverted()
    root.matrix_world = world
    bpy.context.view_layer.update()
    tremble.PRESETS['s2_formation'] = dict(
        slow=(0, 0), fast=(0, 0), bump=(0, 0), roll=(0, 0, 0), loc_slow=(.17, .24, .08), loc_fast=(0, 0, 0),
        slow_hz=.25, fast_hz=(2.0, 6.0), gust_every=1.6, calm=.25, bump_every=0, recentre=0)
    f = tremble.bake(form, frames=frames, seed=FORM_SEED, preset='s2_formation', strength=FORM_STRENGTH,
                     rotation=False, camera=cam)
    print('S2 air, formation:', f['rms_m'])
    a = tremble.bake(air, frames=frames, seed=JET_SEED, preset='chase', strength=JET_STRENGTH, camera=cam)
    print('S2 air, aircraft:', a['say'], a['rms_m'], a['rms_deg'])
    # The long lens: the kit's chase, with a slower wander (a swing takes
    # four to five seconds) and calmer calms between the gusts.
    tremble.PRESETS['s2_chase'] = dict(
        tremble.PRESETS['chase'], slow=(.16, .12), fast=(.021, .017), bump=(.028, .021), roll=(.13, .024, .03), slow_hz=.22, calm=.06,
        gust_every=1.8, bump_every=4.5, recentre=1.2)
    c = tremble.bake(cam, frames=frames, seed=CAM_SEED, preset='s2_chase', strength=CAM_STRENGTH)
    print('S2 air, camera:', c['say'], c['rms_m'], c['rms_deg'])
    return a, c
