"""Sounding, S5 • Slack. Follow a logbook to the limit of its line."""
from math import pi, radians

import bpy
from mathutils import Quaternion, Vector

import base
import craft
import filmlook


def _ramp(t):
    t = max(0., min(1., t))
    return t * t * (3. - 2. * t)


def _pose(frame):
    # Carry a little of the retreat through each cut. Start panning before
    # the tilt so that the phase cursor enters in time for its last search.
    t = (frame - 1.) / 155.
    slide = .14*t + .86*_ramp((frame - 14.) / 131.)
    pan = .19*t + .81*_ramp((frame + 6.) / 127.)
    tilt = .25*t + .75*_ramp((frame - 25.) / 117.)
    place = Vector((-.014 + .033*slide, -.707 - .293*slide, .143 + .023*slide))
    yaw = radians(-6.67 + 7.83*pan)
    down = radians(10.99 - 3.42*tilt)
    bank = radians(8.45 - 6.45*slide)
    orient = (Quaternion((0, 0, 1), -yaw)
              @ Quaternion((1, 0, 0), pi/2 - down)
              @ Quaternion((0, 0, 1), bank))
    # Start closer, slightly to port and below the previous line of sight.
    # Dolly clear as the tether checks the book. The eye rises to the window.
    close = 1. - _ramp((frame + 2.) / 110.)
    place += Vector((-.034, .116, -.067))*close + Vector((0., 0., -.017))
    orient = (Quaternion((0,0,1), .059*close)
              @ Quaternion((1,0,0), .032) @ orient)
    # Lift past the port lip for clearance between the tab and the disc,
    # then drift low enough to see the rear trace returned by the glass.
    rise = _ramp((frame - 14.) / 60.) * (1. - _ramp((frame - 74.) / 58.))
    place.z += .017 * rise
    settle = _ramp((frame - 44.) / 98.)
    place.z -= .028 * settle
    pitch = .024*settle - .016*rise - .011*close
    orient = Quaternion((1, 0, 0), pitch) @ orient
    return place, orient


def _page_depth(frame, place, orient):
    # Sample the synced prop action once at build time. Use depth along
    # the optical axis since the floating book is well left of centre.
    book = bpy.data.objects.get('LOG_Logbook')
    p = Vector(base.BOOK)
    if book and book.animation_data and book.animation_data.action:
        for fc in book.animation_data.action.fcurves:
            if fc.data_path == 'location':
                p[fc.array_index] = fc.evaluate(frame)
    p.y -= .008
    return (p - place).dot(orient @ Vector((0, 0, -1)))


def _camera(scene):
    camera = scene.camera
    lens = camera.data
    camera.animation_data_clear()
    lens.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'XYZ'
    lens.lens, lens.sensor_width = 25.5, 36.
    lens.sensor_fit = 'HORIZONTAL'
    dof = lens.dof
    dof.focus_object = None
    dof.aperture_blades = 9
    for f in range(1, 157, 5):
        pos, q = _pose(f)
        camera.location, camera.rotation_euler = pos, q.to_euler()
        camera.keyframe_insert('location', frame=f)
        camera.keyframe_insert('rotation_euler', frame=f)
        # Bias 18 mm past the page for the binding and keeper. Pull in
        # dioptres after the catch and settle for the last sixteen frames.
        near = _page_depth(f, pos, q) + .018
        u = _ramp((f - 100.) / 40.)
        dof.focus_distance = 1. / ((1. - u) / near + u / 2.2)
        lens.keyframe_insert('dof.focus_distance', frame=f)
    scene.frame_set(1)
    filmlook.dof(camera, 'close', fstop=11.)
    for f, stop in ((1, 8.0), (32, 8.6), (95, 11.), (156, 11.)):
        dof.aperture_fstop = stop
        lens.keyframe_insert('dof.aperture_fstop', frame=f)
    craft.sway(camera, 'rotation_euler', 0, amplitude=.0012, frames_per_swing=39, seed=63)
    craft.sway(camera, 'rotation_euler', 2, amplitude=.0014, frames_per_swing=53, seed=72)


def _trim(name, stops):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.exposure += stops


def _fixture(scene, tag, pos, target, temp, watts, spread, *, radius=None, size=None):
    name = 'S5_' + tag
    light = bpy.data.lights.new(name, 'AREA' if size else 'SPOT')
    ob = bpy.data.objects.new(name, light)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    if size:
        light.shape = 'RECTANGLE'
        light.size, light.size_y = size
        light.spread = radians(spread)
    else:
        light.spot_size = radians(spread)
        light.spot_blend = .8
        light.shadow_soft_size = radius
    light.use_temperature = True
    light.temperature = temp
    light.energy = watts
    light.cycles.max_bounces = 1
    return ob


def _pouch():
    # Offset the rigid root, so the pinch, foil and liquid stay together.
    # Retain inertial motion through the pullback, below the red wing.
    bulb = bpy.data.objects.get('LOG_Squeeze bulb')
    if not bulb:
        return
    for fc in bulb.animation_data.action.fcurves:
        if fc.data_path != 'location':
            continue
        for k in fc.keyframe_points:
            t = (k.co.x - 1.) / 155.
            k.co.y += (-.098 + .078*t, .026, -.126 + .003*t)[fc.array_index]
        fc.update()


def _gas():
    # Keep the old tightly wound filaments and give the second population
    # a younger shear age. Reuse both noise evaluations at every crossing.
    # The Kepler law, clock, ray tables, temperature law and sky stay shared.
    tree = base.BH['world'].node_tree
    def src(node, i=0):
        return node.inputs[i].links[0].from_node

    filaments = None
    for n in list(tree.nodes):
        if n.type != 'TEX_NOISE' or not n.inputs['Vector'].is_linked:
            continue
        xyz = src(n)
        if (xyz.type != 'COMBXYZ' or not xyz.inputs[2].is_linked
                or getattr(src(xyz, 2), 'operation', '') != 'MULTIPLY_ADD'):
            continue
        if n.inputs['Detail'].default_value > 4:
            filaments = n
            n.inputs['Detail'].default_value = 3.
            continue
        if filaments is None:
            continue
        # c1 = p1 cos A + p2 sin A. Rotate those same disc coordinates
        # through the angle swept by recently formed density clumps.
        c1 = src(src(xyz, 0))
        terms = [src(c1, i) for i in (0, 1)]
        angle = src(src(terms[0], 1))
        xy = tree.nodes.new('ShaderNodeCombineXYZ')
        for i, term in enumerate(terms):
            tree.links.new(term.inputs[0].links[0].from_socket, xy.inputs[i])
        rate = tree.nodes.new('ShaderNodeMath')
        rate.operation = 'MULTIPLY'
        tree.links.new(base.BH['nodes']['spin'].outputs[0], rate.inputs[0])
        tree.links.new(angle.inputs[1].links[0].from_socket, rate.inputs[1])
        phase = tree.nodes.new('ShaderNodeMath')
        phase.operation = 'MULTIPLY_ADD'
        tree.links.new(rate.outputs[0], phase.inputs[0])
        phase.inputs[1].default_value = -44.
        tree.links.new(angle.outputs[0], phase.inputs[2])
        rotate = tree.nodes.new('ShaderNodeVectorRotate')
        rotate.rotation_type = 'Z_AXIS'
        rotate.invert = True
        tree.links.new(xy.outputs[0], rotate.inputs['Vector'])
        tree.links.new(phase.outputs[0], rotate.inputs['Angle'])
        # Reuse Z for radial breakup. Scale after the rotation.
        z = src(xyz, 2)
        z.inputs[1].default_value = .49
        v = tree.nodes.new('ShaderNodeCombineXYZ')
        tree.links.new(z.outputs[0], v.inputs[2])
        add = tree.nodes.new('ShaderNodeVectorMath')
        add.operation = 'ADD'
        tree.links.new(rotate.outputs[0], add.inputs[0])
        tree.links.new(v.outputs[0], add.inputs[1])
        tree.links.new(add.outputs[0], n.inputs['Vector'])
        n.inputs['Scale'].default_value = 10.7
        n.inputs['Detail'].default_value = 3.
        n.inputs['Roughness'].default_value = .63
        layer = n.outputs[0].links[0].to_node
        layer.inputs[1].default_value = .35
        layer.inputs[2].default_value = .66
        layer.inputs[3].default_value = .21
        layer.inputs[4].default_value = 1.15
        # Meanders in the fine filaments ride on that same moving field.
        # Perturb only density samples, never the impact parameter or fade.
        wobble = tree.nodes.new('ShaderNodeMath')
        wobble.operation = 'MULTIPLY_ADD'
        tree.links.new(n.outputs[0], wobble.inputs[0])
        wobble.inputs[1].default_value = 2.05
        wobble.inputs[2].default_value = -1.025
        drift = tree.nodes.new('ShaderNodeVectorMath')
        drift.operation = 'ADD'
        tree.links.new(src(filaments).outputs[0], drift.inputs[0])
        tree.links.new(wobble.outputs[0], drift.inputs[1])
        tree.links.new(drift.outputs[0], filaments.inputs['Vector'])
        filaments = None

    gas = base.BH['nodes']
    gas['streaks'].outputs[0].default_value = .85
    gas['doppler'].outputs[0].default_value = .945
    for frame, gain in ((1, .405), (28, .51), (88, 1.06), (145, 1.30), (156, 1.30)):
        socket = gas['strength'].outputs[0]
        socket.default_value = gain
        socket.keyframe_insert('default_value', frame=frame)


def _light(scene):
    # Keep the broad reading light low. Pick out the top of the sheet and
    # the loose line separately from the port bank and the hood by the grip.
    _trim('RACK_LAMP_Reading', -3.18)
    _trim('LOOK_Correlator', .94)
    # The back display lights the surround. The observer at the eyepiece
    # intercepts its centre, letting the pen and ruled sheet fall into shade.
    rear = bpy.data.objects.get('LOOK_Correlator')
    if rear:
        rear.data.use_nodes = True
        tree = rear.data.node_tree
        normal = tree.nodes.new('ShaderNodeNewGeometry')
        split = tree.nodes.new('ShaderNodeSeparateXYZ')
        tree.links.new(normal.outputs['Incoming'], split.inputs[0])
        hood = tree.nodes.new('ShaderNodeMapRange')
        hood.interpolation_type = 'SMOOTHSTEP'
        tree.links.new(split.outputs[1], hood.inputs[0])
        for i, val in enumerate((.933, .979, 1., .195),1):
            hood.inputs[i].default_value = val
        emission = next(n for n in tree.nodes if n.type == 'EMISSION')
        tree.links.new(hood.outputs[0], emission.inputs['Strength'])
    _trim('LOOK_Fringes', .48)
    reader = _fixture(scene, 'Map reader', (-.430, -.458, .135), (-.192, -.219, -.005),
                      3840, 9., 22., radius=.013)
    for f, watts in ((1, 8.4), (46, 7.6), (88, 6.1), (151, 2.65)):
        reader.data.energy = watts
        reader.data.keyframe_insert('energy', frame=f)
    _fixture(scene, 'Keeper', (-.431, -.432, -.181), (-.366, -.118, -.249),
             4240, 7.45, 46., radius=.046)
    # Folded foil picks up a cool reflection from the starboard rail.
    _fixture(scene, 'Rail strip', (.512, -.405, .18), (.18,-.085,-.075),
             7350, .088, 68., size=(.20, .052))
    # Isolate the warm edge through the filter. Leave the specular image
    # to the actual lensed sky so there is only one hot reflection.
    crown = _fixture(scene, 'Crown', (.165, .343, .173), (-.065,-.16,-.033),
                     3870, 10.5, 64., radius=.029)
    crown.visible_glossy = False
    # The hatch trace is reflected in the lower pane as the camera settles.
    trace = bpy.data.objects.get('PANEL_hatch_cross_power')
    if trace:
        mat = trace.data.materials[0].copy()
        mat.name = 'S5_Hatch return'
        trace.data.materials[0] = mat
        for node in mat.node_tree.nodes:
            if node.type == 'EMISSION':
                node.inputs['Strength'].default_value *= 4.8
    _gas()
    halo = scene.node_tree.nodes.get('FILM_lens_halation') if scene.node_tree else None
    if halo:
        halo.inputs['Threshold'].default_value = .62
        halo.inputs['Strength'].default_value = .46
    for frame, ev in ((1, .135), (88, .16), (140, .314), (156, .32)):
        scene.view_settings.exposure = ev
        scene.view_settings.keyframe_insert('exposure', frame=frame)


def apply():
    scene = bpy.context.scene
    _pouch()
    _camera(scene)
    _light(scene)
    # Keep the production sample cap and the common CPU lens treatment.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'close')
    scene.cycles.samples = samples
    filmlook.motion_blur(scene, shutter=.34)
    scene.frame_set(1)
