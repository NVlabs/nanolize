"""F — One man in Columbia.  One source, one exposure, one print across the cut."""
import random

import bpy
from mathutils import Vector
import base
import filmlook

EXPOSURE = 2.00
DISTANT = .254             # relative print exposure of the distant ground
FLASH = 1.42               # multiplier on the keyed lamp through its diffuser
CHECK = 1.48               # scales the faint attitude jets, before lamp tolerances


def _sun(sc):
    world = sc.world
    world.name = 'LOOK_Vacuum'
    world.use_nodes = True
    world.color = (0., 0., 0.)
    world.cycles.sampling_method = 'NONE'
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0., 0., 0., 1.)
    bg.inputs['Strength'].default_value = 0.
    sun = sc.objects.get('BASE_LAMP_Sun') or sc.objects.get('LOOK_Sun')
    if sun is None:
        sun = bpy.data.objects.new('LOOK_Sun', bpy.data.lights.new('LOOK_Sun', 'SUN'))
        sc.collection.objects.link(sun)
    sun.name = sun.data.name = 'LOOK_Sun'
    sun.rotation_euler = (-Vector(base.SUN_DIR)).to_track_quat('-Z', 'Y').to_euler()
    d = sun.data
    d.color = (1., 1., 1.)
    d.use_temperature = True
    d.temperature = 5770
    d.angle = base.SUN_ANGLE
    d.energy = base.SUN_W
    d.use_shadow = True


def _bulb(name, kind=''):
    """Independent tolerances, stable if a later package adds another lamp."""
    # A bulb mesh and its matching light share a calibration.
    rng = random.Random('July 20 / ' + name.replace('_LAMP_', '_EMIT_'))
    tag = name.lower()
    if 'track' in tag or 'flash' in tag:
        # One calibrated xenon source. base.setup_shot keys its energy.
        return 5900, FLASH, (1., .98, .944)
    if name.startswith(('LIFE_', 'JETS_')) or 'jet' in tag:
        t, level, tint = 7600, CHECK, (.824, .891, 1.)
    elif 'legend' in tag or kind == 'AREA':
        t, level, tint = 4800, 1., (1., .774, .586)
    else:
        t, level, tint = 3200, 1., (1., .50, .22)
    dt = rng.uniform(-1, 1)
    r, g, b = tint
    return t + 300*dt, level*rng.uniform(.72, 1.28), (r, g+.032*dt, b+.045*dt)


def _practicals(sc):
    # Normally only the beacon and the nearly transparent jets. Respect any
    # later lamps' positions, relative powers and coloured indicator lenses.
    seen = set()
    for ob in sc.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in seen:
            continue
        d = ob.data
        seen.add(d)
        temp, gain, _ = _bulb(ob.name, d.type)
        if min(d.color) >= .7*max(d.color):
            d.use_temperature = True
            d.temperature = temp
        # Retain the source values when balancing a refreshed package.
        if not d.animation_data:
            if 'LOOK_Watts' not in d:
                d['LOOK_Watts'] = d.energy
            d.energy = d['LOOK_Watts'] * gain
        else:
            if 'LOOK_RGB' not in d:
                d['LOOK_RGB'] = d.color[:]
            d.color = tuple(x*gain for x in d['LOOK_RGB'])

    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.use_nodes:
            continue
        _, gain, tint = _bulb(mat.name)
        if mat.name.startswith('LIFE_'):
            mat.cycles.emission_sampling = 'NONE'
        tree = mat.node_tree
        for n in list(tree.nodes):
            if n.type not in {'EMISSION', 'BSDF_PRINCIPLED'}:
                continue
            # Balance the colour, leaving the keyed strength, shape of the
            # optical diffuser and pressure ramps intact.
            s = n.inputs['Color' if n.type == 'EMISSION' else 'Emission Color']
            if s.is_linked:
                src = s.links[0].from_socket
                if src.node.name.startswith('LOOK_Trim'):
                    src.node.inputs['Scale'].default_value = gain
                    continue
                scale = tree.nodes.new('ShaderNodeVectorMath')
                scale.operation = 'SCALE'
                scale.name = 'LOOK_Trim'
                scale.inputs['Scale'].default_value = gain
                scale.location = (n.location.x-190, n.location.y-250)
                tree.links.new(src, scale.inputs[0])
                tree.links.new(scale.outputs[0], s)
            else:
                if 'LOOK_RGB' not in n:
                    n['LOOK_RGB'] = s.default_value[:3]
                c = n['LOOK_RGB']
                if min(c) >= .70*max(c):
                    c = tuple(x*max(c)/max(tint) for x in tint)
                s.default_value = (*(x*gain for x in c), 1.)


def _sampling(sc):
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 3, 4
    c.transmission_bounces, c.transparent_max_bounces = 5, 12
    c.volume_bounces = 0
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct, c.sample_clamp_indirect = 84., 6.
    c.blur_glossy = .62
    c.pixel_filter_type = 'BLACKMAN_HARRIS'
    c.filter_width = 1.4
    c.use_light_tree = True
    c.use_adaptive_sampling = True
    c.adaptive_threshold, c.adaptive_min_samples = .032, 24
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_use_gpu = True
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'


def _print(sc):
    layer = bpy.context.view_layer
    layer.use_pass_mist = True
    layer.use_pass_emit = True
    mist = sc.world.mist_settings
    mist.start, mist.depth = 500., 80000.
    mist.falloff = 'LINEAR'
    layer.update_render_passes()

    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = EXPOSURE
    sc.view_settings.gamma = 1.
    filmlook.grade(sc, saturation=1.004, look='AgX - Medium High Contrast')
    nt = sc.node_tree
    output = next(n for n in nt.nodes if n.type == 'COMPOSITE')
    rl = next(n for n in nt.nodes if n.type == 'R_LAYERS')
    src = output.inputs[0].links[0].from_socket
    x0 = output.location.x + 80

    def arithmetic(x, y, title, op, *args):
        return filmlook._math(nt, 'LOOK_' + title, op, *args, x=x0+x*200, y=y*230)

    def scale(x, y, title, colour, rgb, amount=None):
        result = filmlook._mix(nt, 'LOOK_' + title, 'MULTIPLY',
                               colour, (*rgb, 1.), x=x0+x*200, y=y*230)
        if amount is not None:
            nt.links.new(amount, result.node.inputs[0])
        return result

    balanced = scale(0, 0, 'Daylight', src, (.908, 1.023, 1.08))
    bw = filmlook._new(nt, 'RGBToBW', 'LOOK_Density', x0+200, -230)
    nt.links.new(balanced, bw.inputs[0])
    luma = bw.outputs[0]

    # Cooler lunar return, a gentle shoulder in the highlights. Divide by
    # a function of luminance to keep the hue of the foil and black glass.
    den = arithmetic(2, 0, 'Toe', 'MULTIPLY_ADD', luma, 2.4, 1.)
    weight = arithmetic(3, 0, 'Shoulder', 'DIVIDE', 1., den)
    knee = arithmetic(4, -2, 'Highlight gain', 'MULTIPLY_ADD', luma, .336, 1.)
    clear = scale(2, 1.4, 'Overload', balanced, (.85,)*3)
    fill = scale(4, 1.4, 'Return', clear, (1.362, 1.526, 1.755), weight)
    silver = filmlook._mix(nt, 'LOOK_Silver', 'DIVIDE', fill, knee,
                            x=x0+1000, y=230)

    # Lift midtones on the two vehicles, leaving black and overloads alone.
    u = arithmetic(3, -3, 'Midrange', 'MULTIPLY', luma, 10.)
    rise = arithmetic(4, -2.65, 'Darks', 'POWER', u, 1.75)
    fall = arithmetic(4, -3.6, 'Lights', 'POWER', u, 2.85)
    t = arithmetic(5, -3.6, 'Falloff', 'ADD', fall, 1.)
    gain = arithmetic(6, -3.1, 'Brilliance', 'DIVIDE', rise, t)
    # Keep the brightest reflections distinct from the white enamel.
    # Give only the faintest reflected light a longer toe. Zero stays zero.
    density = arithmetic(5, 3, 'Reflected light', 'MULTIPLY_ADD', luma, 530., 1.)
    low = arithmetic(6, 3, 'Recesses', 'DIVIDE', 1., density)
    shadow = scale(7, 2., 'Rim shadow', silver, (5.02,)*3, low)
    body = scale(8, 1., 'White level', shadow, (.564,)*3)
    near = scale(9, 1., 'Cabin', body, (3.87,)*3, gain)
    far = scale(7, -1., 'Highlands', silver, (DISTANT*1.128, DISTANT, DISTANT*.842))

    # The ground is more than 100 km away. Use the filtered coverage
    # matte from Mist. At an edge, print down only the fraction
    # of the light that came from the Moon. Estimate it from nearby pure
    # background pixels. This avoids silver halos on thin black probes.
    d = rl.outputs['Mist']
    mask = arithmetic(2, -5, 'Far pixels', 'GREATER_THAN', d, .999)
    bg = arithmetic(3, -5, 'Distant light', 'MULTIPLY', mask, luma)
    norm = filmlook._blur(nt, 'LOOK_Count', mask, 4, x0+800, -1540)
    acc = filmlook._blur(nt, 'LOOK_Neighbours', bg, 4, x0+800, -1150)
    mean = arithmetic(5, -5, 'Ground', 'DIVIDE', acc, norm)
    flux = arithmetic(6, -5, 'Lunar light', 'MULTIPLY', d, mean)
    fraction = arithmetic(7, -5, 'Fraction', 'DIVIDE', flux, luma)
    amount = arithmetic(8, -5, 'Distance', 'MAXIMUM', mask, fraction)
    amount.node.use_clamp = True
    result = filmlook._mix(nt, 'LOOK_Print', 'MIX', near, far, x=x0+2040, y=0)
    nt.links.new(amount, result.node.inputs[0])
    output.location.x = x0+2260
    nt.links.new(result, output.inputs[0])


def _lens(sc):
    filmlook.lens(sc, grain=.03, grain_size=1.38, chroma=.26,
                  halation=0., chromatic=.00135, distortion=-.0005, vignette=.33)


def _glints(sc):
    # Keep the whole optical pass inside the removable filmlook layer.
    # The aperture sees the light before highlight compression. Bound
    # reflections independently so a moving glint stays below the flash.
    nt = sc.node_tree
    rl = next(n for n in nt.nodes if n.type == 'R_LAYERS')
    src = nt.nodes['FILM_lens_in'].outputs[0]
    dest = src.links[0].to_socket
    x = src.node.location.x
    spec = filmlook._mix(nt, 'FILM_lens_specular', 'DARKEN',
                         rl.outputs['Image'], 41., x=x-680, y=820)
    lamp = filmlook._mix(nt, 'FILM_lens_xenon', 'MULTIPLY',
                         rl.outputs['Emit'], 22., x=x-680, y=475)
    high = filmlook._mix(nt, 'FILM_lens_radiance', 'ADD', spec, lamp, x=x-460, y=550)
    g = filmlook._new(nt, 'Glare', 'FILM_lens_aperture', x-250, 550)
    g.glare_type = 'STREAKS'
    g.quality = 'MEDIUM'
    for key, value in {
        'Threshold': 13., 'Smoothness': 1., 'Strength': .0135,
        'Tint': (1., .89, .76, 1.), 'Clamp': True, 'Maximum': 348.,
        'Streaks': 6, 'Streaks Angle': .284, 'Iterations': 4,
        'Fade': .892, 'Color Modulation': .02,
    }.items():
        g.inputs[key].default_value = value
    nt.links.new(high, g.inputs[0])
    mix = filmlook._mix(nt, 'FILM_lens_sparks', 'ADD', src, g.outputs['Glare'], x=x, y=550)
    # The same incident flux feeds the short warm halo. The specular
    # peaks would be gone by the time the light reached the print.
    glow = filmlook._new(nt, 'Glare', 'FILM_lens_halation', x-250, 1100)
    glow.glare_type = 'BLOOM'
    glow.quality = 'MEDIUM'
    for key, value in {
        'Threshold': 2.6, 'Smoothness': .8, 'Strength': .025,
        'Tint': (1., .58, .38, 1.), 'Clamp': True, 'Maximum': 310.,
        'Size': .46,
    }.items():
        glow.inputs[key].default_value = value
    nt.links.new(high, glow.inputs[0])
    image = filmlook._mix(nt, 'FILM_lens_scatter', 'ADD', mix, glow.outputs['Glare'], x=x+210, y=550)
    nt.links.new(image, dest)


def apply():
    sc = bpy.context.scene
    _sun(sc)
    _practicals(sc)
    _sampling(sc)
    sc.render.compositor_device = 'CPU'
    filmlook.motion_blur(sc, shutter=.5)
    if sc.use_nodes and sc.node_tree.nodes.get('LOOK_Print'):
        return  # Lamp rebalance in an existing scene. Keep one print.
    _print(sc)
    _lens(sc)
    _glints(sc)
