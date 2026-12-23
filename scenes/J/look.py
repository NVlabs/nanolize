"""Tranquility Base | J.  Low sunlight, reading light and a blue signal.

There is no exterior fill. The illuminated half of the ground, the foils,
the cabin and the Earth are all in the same light transport calculation.
"""
from math import exp, log2, radians
from random import Random

import bpy
import filmlook
import base


def _sky(scene):
    world = bpy.data.worlds.get('LOOK_Vacuum') or bpy.data.worlds.new('LOOK_Vacuum')
    scene.world = world
    world.color = (0, 0, 0)
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0, 0, 0, 1)
    bg.inputs['Strength'].default_value = 0
    world.cycles.sampling_method = 'NONE'
    scene.render.film_transparent = False
    # Preserve BASE_Sun's direction, name and the I/J photometry.
    sun = scene.objects.get('BASE_Sun')
    if sun:
        sun.data.energy = base.SUN_POWER
        sun.data.angle = radians(base.SUN_ANGLE)
        # The lead supplied 5770 K as an RGB triplet. Avoid applying a
        # second blackbody conversion to the calibrated daylight channel.
        sun.data.temperature = 5770
        sun.data.use_temperature = False
        sun.data.color = (1.0, .965, .918)


def _circuit(package, kind):
    label = kind.lower()
    if any(k in label for k in ('contact', 'stop', 'quantity', 'signal', 'warn',
                                'alarm', 'phosphor', 'indicator', 'red', 'blue')):
        return 'signal'
    if any(k in label for k in ('legend', 'label', 'scale', 'letter', 'panel')):
        return 'panel'
    if package == 'PORT' or 'read' in label or 'tungsten' in label:
        return 'reading'
    if package in ('CHECK', 'BLUE', 'CAB', 'HAND'):
        return 'panel'
    return 'other'


def _shield(lamp):
    """The screen on the control light loses output toward the sleeve.

    Use the direction of light leaving the actual fixture, with a broad
    penumbra. This also shades the cavity behind the engine stop. No
    projection from the camera, second lamp, or change to the hardware.
    """
    lamp.use_nodes = True
    tree = lamp.node_tree
    source = next((n for n in tree.nodes if n.type == 'EMISSION'), None)
    if not source or source.inputs['Strength'].is_linked:
        return
    link = tree.links.new
    def add(kind, label, x):
        n = tree.nodes.new('ShaderNode' + kind)
        n.name = n.label = 'LOOK_' + label
        n.location = (source.location.x + x, source.location.y - 50)
        return n
    geo = add('NewGeometry', 'Ray', -890)
    local = add('VectorTransform', 'Lamp axes', -690)
    local.vector_type = 'VECTOR'
    local.convert_from = 'WORLD'
    local.convert_to = 'OBJECT'
    link(geo.outputs['Incoming'], local.inputs[0])
    direction = add('SeparateXYZ', 'Across screen', -485)
    link(local.outputs[0], direction.inputs[0])
    gate = add('MapRange', 'Screen falloff', -285)
    gate.interpolation_type = 'SMOOTHSTEP'
    gate.clamp = True
    for socket, value in zip(list(gate.inputs)[1:5], (-.226, .053, .060, 1.11)):
        socket.default_value = value
    link(direction.outputs[0], gate.inputs[0])
    link(gate.outputs[0], source.inputs['Strength'])


def _red_glass(tree):
    """The red latch is behind its guard. Keep the reflected red below
    the level of the wrist ring without editing either the cue or its ramp.
    """
    shader = tree.nodes.get('Principled BSDF')
    if not shader:
        return
    color = shader.inputs['Emission Color']
    if not color.is_linked or tree.nodes.get('LOOK_Stop glass'):
        return
    tint = tree.nodes.new('ShaderNodeVectorMath')
    tint.name = tint.label = 'LOOK_Stop glass'
    tint.operation = 'SCALE'
    tint.inputs['Scale'].default_value = .18
    tint.location = (-210, -510)
    tree.links.new(color.links[0].from_socket, tint.inputs[0])
    tree.links.new(tint.outputs[0], color)


def _cabin(scene):
    # Linear RGB transmittance of the reading lamp diffuser and the cooler
    # white screen, applied after the bulb temperature. Existing props and
    # proxies use the same calibration.
    balanced = set()
    for ob in scene.objects:
        if ob.type != 'LIGHT' or ob.data in balanced or ob.name == 'BASE_Sun':
            continue
        pkg, sep, kind = ob.name.partition('_LAMP_')
        if ob.name.startswith('PROXY_'):
            pkg, sep, kind = ob.name[6:].partition('.')
        if not sep:
            continue
        lamp = ob.data
        balanced.add(lamp)
        proxy = ob.name.startswith('PROXY_')
        if pkg == 'PORT' and (proxy or kind == 'Reading'):
            lamp.use_temperature = True
            lamp.temperature = 3200
            lamp.energy = .974
            lamp.color = (.585, .651, .954)
        elif pkg == 'CHECK' and (proxy or kind == 'Panel'):
            lamp.use_temperature = True
            lamp.temperature = 4800
            lamp.energy = .556
            lamp.color = (.509, .715, 1.)
            if lamp.type == 'AREA':
                lamp.spread = base.CHECK_SPREAD
                _shield(lamp)
        else:
            circuit = _circuit(pkg, kind)
            # Additional lamps of a family vary reproducibly. The two
            # documented practicals are singles. Don't vary warning lights.
            if circuit == 'signal' or min(lamp.color) < .35:
                continue
            rng = Random('Eagle/J/' + ob.name)
            t = rng.uniform(-300., 300.)
            lamp.use_temperature = True
            lamp.temperature = (3200 if circuit == 'reading' else 4800) + t
            lamp.color = (.62, .795, 1.) if circuit == 'reading' else (.5, .71, 1.)
            if 'LOOK_watts' not in lamp:
                lamp['LOOK_watts'] = lamp.energy
            lamp.energy = lamp['LOOK_watts'] * rng.uniform(.70, 1.30)
        lamp.cycles.max_bounces = 3

    # Keep each signal's stepped zero and keyed strength intact.
    # Fine legends are visible to the camera and in reflections but don't
    # compete with the light sources in Cycles' sampling distribution.
    for mat in bpy.data.materials:
        pkg, sep, kind = mat.name.partition('_EMIT_')
        if mat.name.startswith(('CAB_Core.', 'ORB_Core.')):
            pkg, sep, kind = mat.name.partition('.')
        if not sep or not mat.use_nodes or not mat.node_tree:
            continue
        circuit = _circuit(pkg, kind)
        if mat.name == base.CONTACT_MAT:
            mat.cycles.emission_sampling = 'FRONT'
            continue
        if mat.name == base.STOP_MAT:
            _red_glass(mat.node_tree)
            continue
        if circuit == 'signal':
            continue
        if pkg in ('CAB_Core', 'ORB_Core') or circuit in ('panel', 'other'):
            mat.cycles.emission_sampling = 'NONE'
        if mat.node_tree.animation_data:
            continue
        rng = Random('Eagle/J/' + mat.name)
        for shader in mat.node_tree.nodes:
            if shader.type == 'BSDF_PRINCIPLED':
                power = shader.inputs['Emission Strength']
                color = shader.inputs['Emission Color']
            elif shader.type == 'EMISSION':
                power, color = shader.inputs['Strength'], shader.inputs['Color']
            else:
                continue
            if power.is_linked or color.is_linked or not power.default_value:
                continue
            if mat.name == 'CAB_Core.Legend':
                power.default_value = .172
                color.default_value = (.77, .84, .87, 1.)
            elif pkg not in ('CAB_Core', 'ORB_Core') and circuit in ('reading', 'panel'):
                rgb = shader.get('LOOK_original_rgb', color.default_value[:3])
                if min(rgb) < .65*max(rgb):
                    continue
                # New white practical covers and lettering. Allow different
                # ages but leave the builder's dimmer and any saturated gels.
                t = rng.uniform(-1., 1.)
                white = ((1., .64+.06*t, .37+.08*t) if circuit == 'reading'
                         else (.83-.075*t, .931-.035*t, 1.))
                if 'LOOK_original_rgb' not in shader:
                    shader['LOOK_original_rgb'] = rgb
                    shader['LOOK_strength'] = power.default_value
                color.default_value = (*(a*b for a,b in zip(rgb, white)), color.default_value[3])
                power.default_value = shader['LOOK_strength'] * rng.uniform(.72, 1.26)


def _paths(scene):
    cycles = scene.cycles
    original = cycles.samples
    filmlook.quality(scene, 'medium', threshold=.032)
    cycles.samples = original
    cycles.max_bounces = 6
    cycles.diffuse_bounces = 3
    cycles.glossy_bounces = 4
    cycles.transmission_bounces = 5
    cycles.transparent_max_bounces = 14
    cycles.sample_clamp_indirect = 3.5
    cycles.sample_clamp_direct = 30.
    cycles.blur_glossy = .55
    cycles.pixel_filter_type = 'BLACKMAN_HARRIS'
    cycles.filter_width = 1.37


def _print(scene):
    # A density-dependent printer balance in linear light, upstream of AgX.
    # Open the faintest reflected light with no pedestal under black.
    # Keep the bright side of gold warm.
    scene.render.compositor_device = 'CPU'
    scene.use_nodes = True
    tree = scene.node_tree
    out = next(n for n in tree.nodes if n.type == 'COMPOSITE')
    if not tree.nodes.get('LOOK_Print'):
        src = out.inputs[0].links[0].from_socket
        def node(kind, label, dx, dy):
            n = tree.nodes.new('CompositorNode' + kind)
            n.location = (out.location.x + dx, out.location.y + dy)
            n.name = n.label = 'LOOK_' + label
            return n
        link = tree.links.new
        bw = node('RGBToBW', 'Density', 0, -230)
        link(src, bw.inputs[0])
        # y/(y+.023) gives fine control near the toe even on HDR lights.
        add = node('Math', 'Pivot', 160, -290)
        add.operation = 'ADD'
        add.inputs[1].default_value = .023
        link(bw.outputs[0], add.inputs[0])
        density = node('Math', 'Latitude', 345, -210)
        density.operation = 'DIVIDE'
        link(bw.outputs[0], density.inputs[0])
        link(add.outputs[0], density.inputs[1])
        scale = node('Math', 'Negative', 520, -210)
        scale.operation = 'POWER'
        scale.inputs[1].default_value = .4
        link(density.outputs[0], scale.inputs[0])
        tone = node('ValToRGB', 'Balance', 700, -210)
        link(scale.outputs[0], tone.inputs[0])
        ramp = tone.color_ramp
        ramp.interpolation = 'LINEAR'

        # Faint bounced light is biased towards silver. Give the sunlit
        # side of a break in the rock a steeper slope and roll hot metal
        # off ahead of the AgX shoulder.
        def gain(y):
            toe = (1 + y/.00017)**-1.06
            mid = y/(y+.019)
            high = y/(y+.4)
            stops = log2(max(y, 1.e-10))
            def band(pivot, width):
                return exp(-.5*((stops-log2(pivot))/width)**2)
            contrast = 1. + .275*band(.104, 1.16) - .044*band(.012, 1.05)
            contrast *= 1. + .181*band(.068, .74)
            contrast *= 1. + .82*(1. + y/.00018)**-1.5
            contrast *= (1 + (y/1.48)**2)**-.39
            # Hold the silt close to its uncorrected value at the splice.
            grey = band(.021, 1.45)
            silt = band(.033, .724)
            rgb = (.977 + 19.2*toe + .074*mid - .36*high,
                   1.06 + 24.1*toe + .026*mid - .347*high,
                   1.21 + 31.6*toe - .064*mid - .347*high)
            return tuple(contrast*c*(1-g*grey)*(1-s*silt)
                         for c,g,s in zip(rgb, (.113,.135,.152), (.087,.106,.122))) + (1.,)

        ramp.elements[0].color = gain(0)
        ramp.elements[1].color = gain(1.e6)
        for y in (.000025, .000055, .00009, .00014, .00021, .00031, .00045,
                  .00065, .00095, .0014, .002, .003, .0045, .007, .01, .016,
                  .022, .031, .045, .062, .086, .11, .16, .22, .3, .48, .75,
                  1.3, 2.8, 7.):
            ramp.elements.new((y/(y+.023))**.4).color = gain(y)
        balance = node('MixRGB', 'Print', 1020, 0)
        balance.blend_type = 'MULTIPLY'
        balance.inputs[0].default_value = 1.
        link(src, balance.inputs[1])
        link(tone.outputs[0], balance.inputs[2])
        link(balance.outputs[0], out.inputs[0])
        out.location.x += 1200
    # No image resampling at the splice. The film-wide lens pass can replace
    # just FILM_lens* without disturbing the lighting or the printer balance.
    filmlook.lens(scene, grain=.016, grain_size=1.26, chroma=.22,
                  halation=.171, softness=0., chromatic=0., distortion=0., vignette=.16)
    glow = tree.nodes['FILM_lens_halation']
    glow.inputs['Threshold'].default_value = .495
    glow.inputs['Size'].default_value = .465
    glow.inputs['Tint'].default_value = (1., .59, .36, 1.)
    glow.inputs['Clamp'].default_value = True
    glow.inputs['Maximum'].default_value = 6.


def apply():
    scene = bpy.context.scene
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 2.2
    _sky(scene)
    _paths(scene)
    _cabin(scene)
    _print(scene)
