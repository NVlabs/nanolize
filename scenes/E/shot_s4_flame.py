"""S4 · the four Olympus exits at cruise.

A short translucent flame at each round exit: an emitting volume (no
surface, no sprite) with a blue-white core that thins to violet within
about one and a half nozzle diameters, a warm glow in the bore, and one
small warm lamp per exit that reaches the nacelle alone. Dry cruise: an
engine at work, not reheat. All of it is stored in the file.
"""
from math import cos, sin, tau
import bpy

EXIT_X, R_EXIT = 47.61, .573
PIPES = (4.90, 6.30)
BORE, REACH, R_BOX = 1.25, 2.5, .80


def _centre(y):
    return -1.494 - .032*(abs(y) - 4.90)


def _keys(sock, curve):
    for f, v in curve:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=f)
    path = sock.path_from_id('default_value')
    for fc in sock.id_data.animation_data.action.fcurves:
        if fc.data_path == path:
            for k in fc.keyframe_points:
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'


def _material(gain):
    m = bpy.data.materials.new('S4_Cruise flame')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    col = [0]

    def node(kind, **props):
        n = t.nodes.new('ShaderNode' + kind)
        n.location = 190*col[0], -160*(col[0] % 4)
        col[0] += 1
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def math(op, a, b=None, c=None, clamp=False):
        n = node('Math', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                t.links.new(v, n.inputs[i])
        return n.outputs[0]

    def ramp(x, lo, hi):
        n = node('MapRange', interpolation_type='SMOOTHSTEP')
        t.links.new(x, n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        return n.outputs[0]

    def scaled(rgb, k):
        n = node('VectorMath', operation='SCALE')
        n.inputs[0].default_value = rgb
        t.links.new(k, n.inputs[3])
        return n.outputs[0]

    def add(a, b):
        n = node('VectorMath', operation='ADD')
        t.links.new(a, n.inputs[0])
        t.links.new(b, n.inputs[1])
        return n.outputs[0]

    # Object space of each flame: origin on the exit plane, +X astern, metres.
    co = node('TexCoord')
    sep = node('SeparateXYZ')
    t.links.new(co.outputs['Object'], sep.inputs[0])
    s = sep.outputs['X']
    r2 = math('ADD', math('MULTIPLY', sep.outputs['Y'], sep.outputs['Y']),
              math('MULTIPLY', sep.outputs['Z'], sep.outputs['Z']))
    aft = math('MAXIMUM', s, 0.)

    def bell(width, narrows=0.):
        if not narrows:
            return math('EXPONENT', math('MULTIPLY', r2, -1./(width*width)))
        # A width that closes in astern: each exit keeps a tongue of its own.
        w = math('SUBTRACT', width, math('MULTIPLY', aft, narrows))
        return math('EXPONENT', math('DIVIDE', math('MULTIPLY', r2, -1.), math('MULTIPLY', w, w)))

    # A slow unevenness that travels with the gas. It never repeats.
    grain = node('TexNoise', noise_dimensions='4D')
    grain.inputs['Scale'].default_value = 2.3
    grain.inputs['Detail'].default_value = 2.
    grain.inputs['Roughness'].default_value = .5
    stretch = node('Mapping')
    stretch.inputs['Scale'].default_value = (.42, 1., 1.)
    t.links.new(co.outputs['Object'], stretch.inputs[0])
    t.links.new(stretch.outputs[0], grain.inputs['Vector'])
    w = grain.inputs['W']
    w.default_value = 0.
    w.keyframe_insert('default_value', frame=1)
    w.default_value = 10.
    w.keyframe_insert('default_value', frame=101)
    drift = stretch.inputs['Location']
    drift.default_value = (0., 0., 0.)
    drift.keyframe_insert('default_value', frame=1)
    drift.default_value = (-12., 0., 0.)
    drift.keyframe_insert('default_value', frame=101)
    for fc in t.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    live = math('ADD', math('MULTIPLY', grain.outputs['Fac'], .7), .65)

    # Blue-white core, brightest just off the lip, gone by 1.5 diameters.
    taper = math('SUBTRACT', .34, math('MULTIPLY', aft, .12))
    core_r = math('EXPONENT', math('DIVIDE', math('MULTIPLY', r2, -1.),
                                   math('MULTIPLY', taper, taper)))
    core = math('MULTIPLY', math('MULTIPLY', core_r, ramp(s, -.10, .16)),
                math('EXPONENT', math('MULTIPLY', aft, -1./.44)))
    core = math('MULTIPLY', core, live)
    # A wider violet sheath that outlasts it a little.
    sheath = math('MULTIPLY', math('MULTIPLY', bell(.46, .14), ramp(s, -.05, .35)),
                  math('EXPONENT', math('MULTIPLY', aft, -1./.68)))
    # Nothing is left of it at two diameters.
    sheath = math('MULTIPLY', math('MULTIPLY', sheath, live),
                  math('SUBTRACT', 1., ramp(s, 1.15, 2.3)))
    # Hot metal and gas deep in the pipe.
    # It is hotter the deeper the eye gets into the pipe: the far wall of
    # the bore grades from dull red at the lip to orange at the turbine end.
    inner = math('MULTIPLY', bell(.42), math('MULTIPLY', math('SUBTRACT', 1., ramp(s, -1.15, .08)), 1.5))
    heart = math('MULTIPLY', bell(.21), math('SUBTRACT', 1., ramp(s, -1.25, -.55)))

    violet = ramp(s, .25, 1.45)
    hue = node('MixRGB')
    t.links.new(violet, hue.inputs[0])
    hue.inputs[1].default_value = (.50, .72, 1., 1.)
    hue.inputs[2].default_value = (.34, .22, 1., 1.)
    blue = node('VectorMath', operation='SCALE')
    t.links.new(hue.outputs[0], blue.inputs[0])
    t.links.new(core, blue.inputs[3])
    light = add(add(blue.outputs[0], scaled((.135, .074, .39), sheath)),
                add(scaled((.925, .273, .051), inner), scaled((1.06, .475, .14), heart)))
    em = node('Emission')
    t.links.new(light, em.inputs['Color'])
    # It gains a little on the eye as the light leaves the metal.
    _keys(em.inputs['Strength'], [(f, gain*k) for f, k in
                                  ((-10, .78), (57, .82), (120, .92), (168, 1.), (230, 1.))])
    out = node('OutputMaterial')
    t.links.new(em.outputs[0], out.inputs['Volume'])
    return m


def _shell(name, mat, parent, place):
    """Closed tube around bore and flame. It has no surface of its own."""
    n = 20
    rows = ((-BORE, R_EXIT - .03), (0., R_EXIT - .03), (.02, R_BOX), (REACH, R_BOX))
    verts = [(x, r*cos(tau*j/n), r*sin(tau*j/n)) for x, r in rows for j in range(n)]
    faces = [(i*n + j, i*n + (j + 1) % n, (i + 1)*n + (j + 1) % n, (i + 1)*n + j)
             for i in range(len(rows) - 1) for j in range(n)]
    faces += [tuple(range(n))[::-1], tuple(range((len(rows) - 1)*n, len(rows)*n))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    ob.parent = parent
    ob.location = place
    ob.visible_shadow = False
    return ob


def build(scene, gain=1.7, lamp=5., shimmer=5.):
    craft = bpy.data.objects.get('E_001.F-WTSS')
    if craft is None:
        return []
    made = bpy.data.collections.new('S4_Cruise flame')
    scene.collection.children.link(made)
    mat = _material(gain)
    # Only the nacelle pair and its own hardware take the warm light.
    lit = bpy.data.collections.new('S4_Warm on the nacelle')
    for ob in scene.objects:
        if ob.type == 'MESH' and (ob.name.endswith(('.OlympusPair', '.Lip.Heads', '.Lip.Slots'))
                                  or ob.name in ('NEEDLE_JetpipeReturns', 'NEEDLE_PetalPivots')):
            lit.objects.link(ob)
    # The hot wake of the motion pass refracts behind each exit. Let it be
    # seen against the darkening ground: a slightly larger deflection.
    wake = bpy.data.materials.get('MOTION_HotAir')
    if wake and shimmer != 1.:
        for n in wake.node_tree.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD' and abs(n.inputs[1].default_value - .021) < 1e-4:
                n.inputs[1].default_value = .021*shimmer
    out = []
    for sgn, side in ((1, 'Starboard'), (-1, 'Port')):
        for i, y in enumerate(PIPES):
            at = (EXIT_X, sgn*y, _centre(y))
            flame = _shell('S4_Flame.%s%d' % (side, i + 1), mat, craft, at)
            made.objects.link(flame)
            out.append(flame)
            data = bpy.data.lights.new('S4_Flame glow.%s%d' % (side, i + 1), 'POINT')
            data.color = (1., .47, .19)
            data.shadow_soft_size = .30
            data.energy = 0.
            glow = bpy.data.objects.new(data.name, data)
            glow.parent = craft
            glow.location = (EXIT_X + .30, sgn*y, _centre(y))
            glow.visible_camera = False
            made.objects.link(glow)
            glow.light_linking.receiver_collection = lit
            for f, watts in ((-10, 5.5), (57, 6.), (120, 7.5), (168, 9.), (230, 9.)):
                data.energy = watts*lamp
                data.keyframe_insert('energy', frame=f)
            out.append(glow)
    return out
