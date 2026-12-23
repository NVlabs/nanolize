"""D · Nose to nose. One solar beam for all six cameras.

Do not follow the spacecraft with a light. Earth is a reflector on an orbit,
and both the aperture of that source and the reflections of it change in shot.
"""
import math
import random

import bpy
from mathutils import Vector
import base
import filmlook

EXPOSURE = 1.06
SUN = 4.45
AIR = 1.04
CHAMBER = 1.03
HYDROGEN = .90
RCS = 1.13


def _space(scene):
    # Reuse the base lamp and its transform convention. Blender's temperature
    # colour already has unit luminance. Multiplying in the placeholder's RGB
    # would apply white balance twice.
    key = bpy.data.objects.get('LOOK_Sun') or bpy.data.objects.get('BASE_LAMP_Sun')
    if key is None:
        key = bpy.data.objects.new('LOOK_Sun', bpy.data.lights.new('LOOK_Sun', 'SUN'))
        scene.collection.objects.link(key)
    key.name = key.data.name = 'LOOK_Sun'
    key.rotation_euler = Vector(base.SUN_DIR).to_track_quat('Z','Y').to_euler()
    sun = key.data
    sun.color = (1, 1, 1)
    sun.use_temperature = True
    sun.temperature = 5770.
    sun.angle = math.radians(base.SUN_DIAMETER)
    sun.energy = SUN
    sun.use_shadow = True
    world = scene.world
    world.name = 'LOOK_Vacuum'
    world.use_nodes = True
    world.color = (0, 0, 0)
    world.node_tree.nodes.clear()
    bg = world.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (0., 0., 0., 1.)
    bg.inputs[1].default_value = 0.
    out = world.node_tree.nodes.new('ShaderNodeOutputWorld')
    out.location.x = 280
    world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    world.cycles.sampling_method = 'NONE'
    _disc(world, bg, sun)


def _disc(world, bg, sun):
    """The same Sun at the edge of the field. Analytic Sun lights in
    Cycles give specular highlights but leave the direct line of sight
    empty. Use only camera rays here, so the beam is counted once.
    """
    nt = world.node_tree
    bg.inputs['Color'].default_value = (*sun.temperature_color, 1.)

    def node(kind, x, y=0):
        obj = nt.nodes.new('ShaderNode' + kind)
        obj.location = (x,y)
        return obj

    def op(mode, a, b, x, y):
        m = node('Math',x,y)
        m.operation = mode
        for socket, v in zip(m.inputs, (a,b)):
            if isinstance(v, (int, float)):
                socket.default_value = v
            else:
                nt.links.new(v, socket)
        return m.outputs[0]

    # Measure the chord rather than taking acos near 1.
    tc = node('TexCoord', -2190)
    sep = node('VectorMath', -2010)
    sep.operation = 'DISTANCE'
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    sep.inputs[1].default_value = base.SUN_DIR
    radius = 2 * math.sin(.25 * sun.angle)
    r = op('DIVIDE', sep.outputs['Value'], radius, -1820, 0)
    core = op('LESS_THAN', r, 1., -1610, 100)
    center = op('MULTIPLY', core, 42., -1420, 100)
    # Small-angle scatter through the lens, including a source just
    # clipped by the gate. Black beyond a few degrees.
    rr = op('MULTIPLY', r, r, -1610, -160)
    fall = op('MULTIPLY', rr, .105, -1420, -160)
    shade = op('ADD', fall, 1., -1230, -160)
    tail = op('POWER', shade, -2.67, -1040, -160)
    spill = op('MULTIPLY', 1.61, tail, -850, -160)
    solar = op('ADD', center, spill, -620, 40)
    view = node('LightPath', -620, -200)
    plate = op('MULTIPLY', solar, view.outputs['Is Camera Ray'], -300, 10)
    nt.links.new(plate, bg.inputs['Strength'])


# (emission multiplier, colour correction, companion lamp temperature)
_SOURCES = {
    'air': (AIR, (.93, 1., 1.04), 10000),
    'liner': (CHAMBER, (1., .97, .92), 3050),
    'valve': (RCS, (1., 1., 1.), 6600),
    'main': (HYDROGEN, (.98, 1.015, 1.03), 8700),
    'off': (0., (1., 1., 1.), 4800),
}


def _kind(package, label):
    if package == 'EARTH':
        return 'air'
    if package == 'JET':
        return 'liner'
    if package == 'LIFE':
        if any(t in label.lower() for t in ('rcs', 'quad', 'trim', 'pulse', 'puff')):
            return 'valve'
        return 'main'
    # No other electrical sources on this flight segment.
    return 'off'


def _falloff(nt, feed, target, kind):
    # Keep the print's deep shadow response from making dilute gas look
    # solid. The last few kilometres of the limb fall away into vacuum.
    white = {'air': .009, 'valve': .028, 'main': .0225}[kind]
    level = nt.nodes.new('ShaderNodeRGBToBW')
    level.location = target.location - Vector((650., 0.))
    nt.links.new(feed, level.inputs[0])
    curve = nt.nodes.new('ShaderNodeMapRange')
    curve.location = target.location - Vector((450., 0.))
    curve.name = 'LOOK_Periphery'
    curve.interpolation_type = 'LINEAR' if kind == 'air' else 'SMOOTHSTEP'
    curve.inputs[2].default_value = white
    curve.inputs[3].default_value = .08 if kind == 'air' else 0.
    nt.links.new(level.outputs[0], curve.inputs[0])
    scale = nt.nodes.new('ShaderNodeVectorMath')
    scale.location = target.location - Vector((240., 0.))
    scale.operation = 'SCALE'
    nt.links.new(feed, scale.inputs[0])
    nt.links.new(curve.outputs[0], scale.inputs['Scale'])
    return scale.outputs[0]


def _practicals(scene):
    # There are no practical lamps in the flight contract. Catch variants of
    # the local emitters if a package supplies a companion light later.
    seen = set()
    for ob in scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in seen:
            continue
        light = ob.data
        seen.add(light)
        rid, label = ob.name.split('_LAMP_', 1)
        gain, _, temp = _SOURCES[_kind(rid, label)]
        if light.type == 'SUN' or rid == 'EARTH':
            gain = 0.
        rng = random.Random('Apollo_D/' + ob.name)
        light.use_temperature = True
        light.temperature = temp + rng.uniform(-300., 300.)
        if 'LOOK_original_energy' not in light:
            light['LOOK_original_energy'] = light.energy
        light.energy = light['LOOK_original_energy'] * gain * rng.uniform(2./3., 4./3.)
        light.cycles.max_bounces = 1

    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.use_nodes:
            continue
        rid, label = mat.name.split('_EMIT_', 1)
        kind = _kind(rid, label)
        gain, rgb, temp = _SOURCES[kind]
        if kind == 'valve':
            # The same valve has the same tint in both manoeuvres.
            rng = random.Random('D valve ' + label.rsplit('.',1)[-1])
            relative = 1. + rng.uniform(-300.,300.) / temp
            rgb = (relative**-.55, 1., relative**1.08)
            gain *= rng.uniform(2./3.,4./3.)
        nt = mat.node_tree
        # Keep the entire keyed strength and pulse envelope, including zero.
        # Filter only the emitted colour, never surface albedo or transparency.
        for src in list(nt.nodes):
            if src.type == 'EMISSION':
                col = src.inputs['Color']
            elif src.type == 'BSDF_PRINCIPLED':
                col = src.inputs['Emission Color']
            else:
                continue
            factor = tuple(gain*v for v in rgb)
            feed = col.links[0].from_socket if col.is_linked else None
            if feed and feed.node.name.startswith('LOOK_Emitted colour'):
                feed.node.inputs[1].default_value = factor
                continue
            filt = nt.nodes.new('ShaderNodeVectorMath')
            filt.name = filt.label = 'LOOK_Emitted colour'
            filt.operation = 'MULTIPLY'
            y = max(n.location.y for n in nt.nodes) + 370.
            filt.location = (src.location.x - 200., y)
            filt.inputs[1].default_value = factor
            if feed:
                if kind in {'air', 'valve', 'main'}:
                    feed = _falloff(nt, feed, filt, kind)
                nt.links.new(feed, filt.inputs[0])
            else:
                filt.inputs[0].default_value = col.default_value[:3]
            nt.links.new(filt.outputs[0], col)


def _sampling(scene):
    # Use the kit denoiser and light tree. Its preset also changes the cap,
    # which belongs to the scheduler.
    c = scene.cycles
    cap = c.samples
    filmlook.quality(scene, 'medium', threshold=.030)
    c.samples = cap
    c.max_bounces = 7
    c.diffuse_bounces = 3
    c.glossy_bounces = 5
    c.transmission_bounces = 4
    c.transparent_max_bounces = 16
    c.min_light_bounces = 2
    c.min_transparent_bounces = 8
    c.sample_clamp_direct = 42.
    c.sample_clamp_indirect = 5.
    c.blur_glossy = .38
    c.pixel_filter_type = 'BLACKMAN_HARRIS'
    c.filter_width = 1.45
    filmlook.motion_blur(scene, .5)


def _print(scene):
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = EXPOSURE
    scene.render.compositor_device = 'CPU'
    nt, out, _ = filmlook._tree(scene)
    # Allow a rebuild in an existing file. The stock curve has its own
    # in/out sockets so re-running the kit lens pass cannot dislodge it.
    if 'FILM_stock_in' in nt.nodes:
        out.location.x = nt.nodes['FILM_grade_in'].location.x if 'FILM_grade_in' in nt.nodes else 300.
        filmlook._clear(nt, out, 'lens')
        filmlook._clear(nt, out, 'stock')
    filmlook.grade(scene, saturation=.95, look='AgX - High Contrast')

    # A little more sensitivity at the foot of the print curve. The gain
    # falls continuously to unity in light, and zero incoming stays zero.
    # Green and blue persist a little farther down the scale than red.
    nt, out, src = filmlook._tree(scene)
    x = out.location.x
    y = -120
    entry = filmlook._reroute(nt, 'FILM_stock_in', x, y)
    nt.links.new(src, entry.inputs[0])
    src = entry.outputs[0]
    mono = filmlook._new(nt, 'RGBToBW', 'FILM_stock_Density', x+65, y)
    nt.links.new(src, mono.inputs[0])
    # Prevent signed undershoots near the vacuum edge from being amplified.
    lum = filmlook._math(nt, 'FILM_stock_Base', 'MAXIMUM', mono.outputs[0], 0., x=x+250, y=y)
    d = filmlook._math(nt, 'FILM_stock_Toe', 'ADD', lum, .0000165, x=x+440, y=y)
    weight = filmlook._math(nt, 'FILM_stock_Speed', 'DIVIDE', .01365, d, x=x+630, y=y)
    lift = filmlook._mix(nt, 'FILM_stock_Return', 'MULTIPLY', weight,
                         (.954, 1.013, 1.308, 1.), x=x+820, y=y)
    mid = filmlook._math(nt, 'FILM_stock_Flank', 'ADD', lum, .0105, x=x+440, y=y+330)
    tint = filmlook._math(nt, 'FILM_stock_Correction', 'DIVIDE', .014, mid, x=x+630, y=y+330)
    stain = filmlook._mix(nt, 'FILM_stock_Silver', 'MULTIPLY', tint,
                          (.071, .322, .786, 1.), x=x+820, y=y+330)
    lift = filmlook._mix(nt, 'FILM_stock_Emulsion', 'ADD', lift, stain, x=x+1010, y=y+165)
    mult = filmlook._mix(nt, 'FILM_stock_Print', 'ADD', lift,
                         (.986, 1.039, .979, 1.), x=x+1200, y=y+165)
    pic = filmlook._mix(nt, 'FILM_stock_Expose', 'MULTIPLY', src, mult, x=x+1390, y=y)
    # Compress the long reflection in the drum and the collar faces
    # ahead of the view transform. Scale RGB together to keep their hue.
    shoulder = filmlook._math(nt, 'FILM_stock_Negative', 'MULTIPLY_ADD',
                              lum, lum, 1., x=x+820, y=y-310)
    knee = filmlook._math(nt, 'FILM_stock_Shoulder', 'POWER', shoulder, -.34, x=x+1010, y=y-310)
    pic = filmlook._mix(nt, 'FILM_stock_White', 'MULTIPLY', pic, knee, x=x+1580, y=y)
    end = filmlook._reroute(nt, 'FILM_stock_out', x+1770, y)
    nt.links.new(pic, end.inputs[0])
    out.location.x += 1850
    nt.links.new(end.outputs[0], out.inputs[0])

    filmlook.lens(scene, grain=.027, grain_size=1.35, chroma=.22,
                  halation=.38, softness=0, chromatic=.002,
                  distortion=-.003, vignette=.30)
    glow = nt.nodes['FILM_lens_halation']
    glow.inputs['Threshold'].default_value = 1.03
    glow.inputs['Clamp'].default_value = True
    glow.inputs['Maximum'].default_value = 14.
    glow.inputs['Size'].default_value = .43
    glow.inputs['Tint'].default_value = (1., .49, .28, 1.)


def apply():
    scene = bpy.context.scene
    _space(scene)
    _practicals(scene)
    _sampling(scene)
    _print(scene)
