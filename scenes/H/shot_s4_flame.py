"""S4 | Cruise flame at the four round exits: a short translucent volume
behind each nozzle, a warm glow in the bore, a broken warm haze behind,
and a weak warm light on the nearest lip. Everything rides on the aircraft.
All values live in the file: node values and plain keyframes, no Python.
"""
import bpy
import numpy as np
from math import cos, sin, tau
from mathutils import Vector
import base

R_EXIT = .573                 # shared._wing_pod, cruise
X_EXIT = 47.61
GAIN = 1.0                    # overall strength of the flame (W m-3 sr-1 scale)
LAMP_W = 18.0                 # warm lamp on the lip, watts


def _exits():
    """Exit centres in aircraft coordinates, from the delivered geometry."""
    out = []
    for sgn in (-1, 1):
        for y in base.PODS:
            zc = -1.494 - .032*(y - base.PODS[0])
            out.append(Vector((X_EXIT, sgn*y, zc)))
    return out


def _measured(root):
    """Check the constants against the pod meshes that were delivered."""
    inv = root.matrix_world.inverted()
    xs = []
    for ob in root.children_recursive:
        if ob.type == 'MESH' and 'OlympusPair' in ob.name:
            n = len(ob.data.vertices)
            co = np.empty(n*3, 'f')
            ob.data.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            m = np.array(inv @ ob.matrix_world)
            co = co @ m[:3, :3].T + m[:3, 3]
            ring = co[co[:, 0] > co[:, 0].max() - .03]
            for y in base.PODS:
                near = ring[np.abs(np.abs(ring[:, 1]) - y) < .68]
                if len(near):
                    xs.append((float(near[:, 0].max()), float(near[:, 1].mean()),
                               float(near[:, 2].mean())))
    return xs


def _material():
    mat = bpy.data.materials.new('S4_Flame')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    col = [0]

    def node(kind, *args, op=None, label=None):
        n = tree.nodes.new('ShaderNode'+kind)
        col[0] += 1
        n.location = col[0]*150, -(col[0] % 5)*120
        if op:
            n.operation = op
        if label:
            n.name = n.label = label
        for i, value in enumerate(args):
            if value is None:
                continue
            if isinstance(value, bpy.types.NodeSocket):
                tree.links.new(value, n.inputs[i])
            else:
                n.inputs[i].default_value = value
        return n

    def math(op, a, b=None, c=None):
        return node('Math', a, b, c, op=op).outputs[0]

    def step(v, a, b, lo=0., hi=1.):
        n = node('MapRange', v, a, b, lo, hi)
        n.interpolation_type = 'SMOOTHERSTEP'
        return n.outputs[0]

    def gauss(rho, sigma):
        q = math('DIVIDE', rho, sigma)
        return math('POWER', 2.718282, math('MULTIPLY', math('MULTIPLY', q, q), -1.))

    co = node('TexCoord').outputs['Object']
    xyz = node('SeparateXYZ', co)
    x = xyz.outputs[0]
    rho = node('VectorMath', node('VectorMath', co, (0., 1., 1.), op='MULTIPLY').outputs[0],
               op='LENGTH').outputs['Value']
    s = math('DIVIDE', x, 2.*R_EXIT)                   # nozzle diameters behind the exit

    flow = node('Value', label='S4_Flame flow')
    for f, v in ((0, 0.), (120, 9.6)):
        flow.outputs[0].default_value = v
        flow.outputs[0].keyframe_insert('default_value', frame=f)
    gain = node('Value', label='S4_Flame gain')
    # In the returning light it weakens a little towards the end.
    for f, v in ((0, GAIN), (44, GAIN), (114, .76*GAIN)):
        gain.outputs[0].default_value = v
        gain.outputs[0].keyframe_insert('default_value', frame=f)
    for fc in base._curves(tree.animation_data.action, tree.animation_data.action_slot):
        flowing = 'flow' in fc.data_path.lower()
        fc.extrapolation = 'LINEAR' if flowing else 'CONSTANT'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR' if flowing else 'BEZIER'
        fc.update()

    # The gas runs aft through the pattern, and the pattern boils.
    # Each of the four flames reads the pattern at a place of its own.
    own = node('ObjectInfo').outputs['Random']
    run = node('VectorMath', co,
               node('CombineXYZ', math('ADD', math('MULTIPLY', flow.outputs[0], -1.9),
                                       math('MULTIPLY', own, 23.)),
                    math('MULTIPLY', own, 7.)).outputs[0], op='ADD')
    slow = node('TexNoise', run.outputs[0])
    slow.noise_dimensions = '4D'
    slow.inputs['W'].default_value = 0.
    tree.links.new(math('MULTIPLY', flow.outputs[0], .55), slow.inputs['W'])
    slow.inputs['Scale'].default_value = 1.7
    slow.inputs['Detail'].default_value = 2.
    breath = step(slow.outputs[0], .3, .7, .92, 1.07)

    fine = node('TexNoise', node('VectorMath', run.outputs[0], (.55, 1.9, 1.9), op='MULTIPLY').outputs[0])
    fine.noise_dimensions = '4D'
    tree.links.new(math('MULTIPLY', flow.outputs[0], .8), fine.inputs['W'])
    fine.inputs['Scale'].default_value = 2.3
    fine.inputs['Detail'].default_value = 3.
    fine.inputs['Roughness'].default_value = .6
    # Soft wall of the domain, so no gaussian is cut by the mesh.
    wall = step(rho, .98, .70, 0., 1.)
    lit = step(s, -.12, .06)

    # Blue-white core: narrows and dies within about 1.2 diameters.
    width = math('MAXIMUM', math('MULTIPLY', math('SUBTRACT', .56, math('MULTIPLY', s, .27)), R_EXIT), .07)
    core = math('MULTIPLY', gauss(rho, width), math('MULTIPLY', step(s, .08, 1.22, 1., 0.), lit))
    core = math('MULTIPLY', core, breath)
    # Fine streaks of the gas inside the core, so it is not one smooth gradient.
    core = math('MULTIPLY', core, step(fine.outputs[0], .3, .7, .84, 1.12))
    # Faint violet coat around and beyond it, gone by 1.6 diameters.
    coat_w = math('MAXIMUM', math('MULTIPLY', math('SUBTRACT', .86, math('MULTIPLY', s, .24)), R_EXIT), .1)
    coat = math('MULTIPLY', gauss(rho, coat_w), math('MULTIPLY', step(s, .0, 1.62, 1., 0.), lit))
    # Warm glow deep in the bore, and a breath of it at the lip.
    bore = math('MULTIPLY', step(rho, .96*R_EXIT, .55*R_EXIT, 0., 1.), step(s, .16, -.25, 0., 1.))
    # Hot gas behind: broken, drifting, almost nothing.
    haze_w = math('MULTIPLY', math('ADD', .62, math('MULTIPLY', s, .06)), R_EXIT)
    haze = math('MULTIPLY', gauss(rho, haze_w),
                math('MULTIPLY', step(s, .45, 1.3), step(s, 1.5, 3.7, 1., 0.)))
    haze = math('MULTIPLY', haze, step(fine.outputs[0], .38, .7))

    def glow(amount, rgb, strength):
        e = node('Emission', (*rgb, 1.))
        tree.links.new(math('MULTIPLY', math('MULTIPLY', amount, wall),
                            math('MULTIPLY', gain.outputs[0], strength)), e.inputs['Strength'])
        return e.outputs[0]

    parts = (glow(core, (.64, .80, 1.), 6.4), glow(coat, (.36, .26, 1.), .9),
             glow(bore, (1., .40, .10), 2.4), glow(haze, (.58, .54, .60), .125))
    total = parts[0]
    for p in parts[1:]:
        total = node('AddShader', total, p).outputs[0]
    out = node('OutputMaterial')
    tree.links.new(total, out.inputs['Volume'])
    mat.cycles.volume_step_rate = .1
    mat.cycles.homogeneous_volume = False
    return mat


def _domain(name, mat):
    """A plain closed cylinder along the pipe; the shader shapes the flame."""
    n, rad, x0, x1 = 32, 1.0, -.45, 5.2
    verts = [(x, rad*cos(tau*j/n), rad*sin(tau*j/n)) for x in (x0, x1) for j in range(n)]
    faces = [(j, (j+1) % n, n+(j+1) % n, n+j) for j in range(n)]
    faces += [tuple(range(n-1, -1, -1)), tuple(range(n, 2*n))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    return mesh


def build(scene):
    root = base.jet()
    exits = _exits()
    got = _measured(root)
    print('S4 flame: exits', [tuple(round(c, 3) for c in e) for e in exits], 'measured', got)
    group = bpy.data.collections.new('S4_Flame')
    scene.collection.children.link(group)
    mat = _material()
    mesh = _domain('S4_Flame', mat)
    for i, e in enumerate(exits):
        ob = bpy.data.objects.new('S4_Flame.%d' % (i+1), mesh)
        group.objects.link(ob)
        ob.parent = root
        ob.location = e
        # Seen by the lens only: the lamps below carry its light.
        ob.visible_diffuse = ob.visible_glossy = False
        ob.visible_shadow = ob.visible_volume_scatter = False

    # Weak warm light from each pair of flames on the nearest lips only.
    lips = bpy.data.collections.new('S4_Flame lips')
    scene.collection.children.link(lips)
    names = []
    for ob in root.children_recursive:
        if ob.type == 'MESH' and ('OlympusPair' in ob.name or 'Lip' in ob.name):
            lips.objects.link(ob)
            names.append(ob.name)
    print('S4 flame: lit', names)
    yc = sum(base.PODS)/2.
    for sgn, side in ((-1, 'Port'), (1, 'Starboard')):
        lamp = bpy.data.lights.new('S4_Flame glow '+side, 'POINT')
        lamp.color = (1., .50, .22)
        lamp.energy = LAMP_W
        lamp.shadow_soft_size = .45
        for f, v in ((0, LAMP_W), (44, LAMP_W), (114, .76*LAMP_W)):
            lamp.energy = v
            lamp.keyframe_insert('energy', frame=f)
        ob = bpy.data.objects.new(lamp.name, lamp)
        group.objects.link(ob)
        ob.parent = root
        ob.location = (X_EXIT + .55, sgn*yc, -1.494 - .032*.7 - .75)
        ob.visible_camera = False
        if names:
            ob.light_linking.receiver_collection = lips
