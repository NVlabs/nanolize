"""Morning over the Atlantic, scene E. One keyed Sun, one print per take.

The telescope sees blue through the lower atmosphere. The vehicle sees
daylight returned from the sea and the cloud deck below it. In the aft view
the curved Earth itself supplies that light. All timings use the clock in
base and become native keys here or in the original stage rig.
"""
import math
import random

import bpy

import base as b
import shared as s
import sky
import filmlook

EV_TRACK = 1.74
EV_BRACKET = .97
GLARE = .94
# Colour of light scattered INTO the marine telescope. Part of TRACKING_BLUE
# is in front of the machine. The rest belongs behind the translucent flow.
AIR = (.00195, .00364, .00938)
EARTH = .079
# Extra shadow gain on the bracket negative, tending to unity in sunlight.
TOE = 13.7
KNEE = 1110.

# Ratio to each builder's calibrated light, and spectral trim in linear RGB.
# Power (and the first exposure of a burn) stays entirely on its factory keys.
GAINS = {
    'FAN': (.43, (.90, 1., 1.05)),
    'CORE': (.675, (1., .976, .956)),
    'CORE_Bloom': (.995, (1., .96, 1.02)),
    'BURST': (.90, (1., 1., 1.)),
    'BURST_Retro': (.45, (1., .985, .947)),
    'BURST_Bloom': (.213, (.96, .99, 1.)),
    'BURST_Ullage': (.69, (.94, 1., 1.)),
    'HYDRO': (1., (.96, 1., 1.)),
    'HYDRO_Spindle': (.51, (.95, 1., 1.)),
    'OCEAN': (1., (1., 1., 1.)),
}


def _trim(package, part):
    # Copies take the same calibration, with their own seeded variation.
    stem, dot, suffix = part.rpartition('.')
    family = stem if dot and suffix.isdigit() else part
    name = package + '_' + family.rstrip('0123456789')
    gain, tint = GAINS.get(name, GAINS.get(package, (1., (1., 1., 1.))))
    if package != 'OCEAN' and part[-1:].isdigit():
        r = random.Random('506 emission ' + package + part)
        gain *= r.uniform(.95, 1.05)
        t = r.uniform(-.024, .024)
        tint = (tint[0]*(1.+t), tint[1], tint[2]*(1.-t))
    return gain, tint


def _emissions():
    for material in bpy.data.materials:
        package, tag, part = material.name.partition('_EMIT_')
        if not tag or not material.use_nodes or not material.users:
            continue
        nt = material.node_tree
        gain, tint = _trim(package, part)
        # None of these volumes should be sampled as distant area lights.
        if package in {'CORE', 'FAN', 'HYDRO', 'BURST', 'OCEAN'}:
            material.cycles.emission_sampling = 'NONE'
        if gain == 1. and tint == (1., 1., 1.):
            continue
        for node in list(nt.nodes):
            key = {'EMISSION': 'Color', 'BSDF_PRINCIPLED': 'Emission Color',
                   'PRINCIPLED_VOLUME': 'Emission Color'}.get(node.type)
            if not key or not node.inputs.get(key):
                continue
            colour = node.inputs[key]
            if colour.is_linked:
                mult = nt.nodes.new('ShaderNodeVectorMath')
                mult.name = 'LOOK_Balance'
                mult.operation = 'MULTIPLY'
                mult.inputs[1].default_value = tuple(gain*v for v in tint)
                mult.location = (node.location.x-204, node.location.y+150)
                nt.links.new(colour.links[0].from_socket, mult.inputs[0])
                nt.links.new(mult.outputs[0], colour)
            else:
                rgb = tuple(colour.default_value)
                colour.default_value = (*[v*t*gain for v, t in zip(rgb, tint)], rgb[3])


def _practicals(sc, sun):
    seen = set()
    for ob in sc.objects:
        package, tag, part = ob.name.partition('_LAMP_')
        if not tag or ob.type != 'LIGHT' or ob == sun or ob.data in seen:
            continue
        light = ob.data
        seen.add(light)
        if light.type == 'SUN':
            continue
        r = random.Random('506 light ' + package + part)
        # If another pass adds a source, keep its supplied chromaticity
        # and burn curve. Larger sources have less unit-to-unit scatter.
        variance = {'POINT': .29, 'AREA': .16, 'SPOT': .24}.get(light.type, .2)
        spread, kelvin = r.uniform(-variance, variance), r.uniform(-300., 300.)
        output = {'HYDRO': 1.12, 'CORE': 1., 'BURST': .91}.get(package, 1.)
        light.exposure += math.log2(output*(1.+spread))
        if light.use_temperature:
            light.temperature += kelvin
        else:
            # Keep the blue line emission of H2. Only the amount of white
            # mixed with it varies from one nozzle to the next.
            t = kelvin/300.
            col = tuple(light.color)
            base = (.41, .66, 1.) if package == 'HYDRO' else col
            light.color = tuple(min(1., (.63*x+.37*y)*v)
                                for x, y, v in zip(col, base, (1.-.067*t, 1.-.021*t, 1.+.043*t)))
        if light.type == 'POINT':
            light.cycles.max_bounces = 2
            if package == 'HYDRO' and part.startswith('Return'):
                light.shadow_soft_size = min(1., 1.22*light.shadow_soft_size)
    _emissions()


def _return_curve(material):
    """Read the *installed* power curve, including fractional ignition keys."""
    m = bpy.data.materials.get(material)
    if not m or not m.use_nodes:
        return ()
    tree = m.node_tree
    gate = tree.nodes.get('Thrust')
    ad = tree.animation_data
    if not gate or len(gate.inputs) < 2 or not ad or not ad.action:
        return ()
    chan = gate.inputs[1].path_from_id('default_value')
    curve = next((fc for fc in ad.action.fcurves if fc.data_path == chan), None)
    if not curve:
        return ()
    return [(k.co.x, max(0., k.co.y)) for k in curve.keyframe_points]


def _ullage_curve(index):
    # The last part of the visual fade is inside the volume shader. Cut
    # its light on the same subframe, even with a whole-frame Thrust curve.
    keys = _return_curve('BURST_EMIT_Ullage' + str(index))
    if not keys:
        return ()
    start = b.frame_at(b.ULLAGE)
    end = b.frame_at(b.ULLAGE_OUT)
    values = [(f, v) for f, v in keys if start < f < end]
    if keys[0][0] <= start:
        values.insert(0, (start, 0.))
    if end <= keys[-1][0]:
        values.append((end, 0.))
    return values


def _firelight(sc):
    # The gas shaders draw the plume and selected glossy reflections.
    # Sample its return to nearby metal with broad, short-range sources.
    def source(name, datum, xyz, radius, reach, power, colour, keys):
        if not keys or not any(y for x, y in keys):
            return
        name = 'LOOK_' + name
        data = bpy.data.lights.new(name, 'POINT')
        data.color = colour
        data.use_custom_distance = True
        data.cutoff_distance = reach
        data.shadow_soft_size = radius
        data.cycles.max_bounces = 1
        ob = bpy.data.objects.new(name, data)
        sc.collection.objects.link(ob)
        ob.parent = b.anchor(datum)
        ob.location = xyz
        for f, value in keys:
            data.energy = value * power
            data.keyframe_insert(data_path='energy', frame=f)
        for fc in data.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'

    if b.fx('Plume'):
        source('Base heat', 'SIC', (0., 0., -7.8), 6.5, 36., 1850., (1., .42, .205),
               _return_curve('CORE_EMIT_Bloom'))
    if b.fx('Stage') and not b.AFT:
        joint = _return_curve('BURST_EMIT_Bloom')
        for i, a in enumerate(b.MOTOR_A):
            r = random.Random('506 solids ' + str(i))
            x, y = math.cos(a), math.sin(a)
            source('Joint '+str(i), 'SII', (15.*x, 15.*y, b.CUT-6.), 9.5, 68.,
                   r.uniform(3210., 4360.), (1., .892, r.uniform(.72, .84)), joint)
            source('Ullage '+str(i), 'SII', (6.54*x, 6.54*y, b.SOLID_EXIT_Z-4.9),
                   1.2, 28., r.uniform(78., 107.), (1., r.uniform(.83, .94), .73),
                   _ullage_curve(i))


def _tracking_sky(sc):
    """Earth's angular extent for the three distant views without a globe.
    The camera branch is the path through the air over the sea station.
    """
    nt = sc.world.node_tree
    t = sky._T(nt, 'LOOK_')
    direction = next(n for n in nt.nodes if n.type == 'TEX_COORD').outputs['Generated']
    z = t.sep(direction)[2]
    # At a few tenths of a degree across, the tracker sees only slight
    # changes in air mass, solar phase, and density of the very high veil.
    az, el = map(math.radians, s.HIGH_SUN)
    solar = (math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), math.sin(el))
    sun = t.vec(solar)
    cosine = t.vmath('DOT_PRODUCT', direction, sun)
    phase = t.math('MULTIPLY_ADD', cosine, .36, .88)
    mass = t.ramp(z, .45, .84, 1.19, .85, False)
    density = t.noise(direction, 59., 2., .56).outputs['Fac']
    veil = t.math('MULTIPLY_ADD', density, .31, .845)
    optical = t.math('MULTIPLY', phase, t.math('MULTIPLY', mass, veil))
    high = t.vmath('MULTIPLY', t.vec(s.TRACKING_BLUE), t.vec((.567, .271, .316)))
    sight = nt.nodes['Sightline']
    # Broad tilted streaks in the high veil. A tracker sees only a few arc
    # minutes at once. A little neutral light scatters at the thicker parts.
    field = t.vmath('MULTIPLY', direction, t.vec((1., 1., 3.25)))
    cirrus = t.noise(field, 116., 2.5, .48).outputs['Fac']
    strength = t.ramp(cirrus, .24, .79, -.9, 1.1)
    white = t.vmath('SCALE', t.vec((.00137, .00182, .00261)), scale=strength)
    filtered = t.vmath('ADD', white, high)
    t.link(t.vmath('SCALE', filtered, scale=optical), sight.inputs[2])

    # The existing once-packed photographic cirrostratus supplies cloud
    # structure in the reflected hemisphere only. Bound it to the sunlit
    # Earth, black beyond. Use the keyed strength of shared.flight_sky.
    background = nt.nodes['Background']
    env = next(n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT')
    clouds = t.new('ShaderNodeTexEnvironment')
    clouds.image = env.image
    refl = t.vmath('MULTIPLY', env.inputs[0].links[0].from_socket, t.vec((1., 1., -1.42)))
    t.link(refl, clouds.inputs[0])
    soft = t.vmath('MINIMUM', clouds.outputs[0], t.vec((2.1, 2.18, 2.32)))
    deck = t.vmath('MULTIPLY', soft, t.vec((.55, .764, .948)))
    # From the vehicle the sea horizon sinks as altitude increases.
    horizon = t.new('ShaderNodeValue', label='Horizon sine').outputs[0]
    for f in (0, b.N//2, b.N+1):
        h = s.flight_position(b.T(f)).z
        horizon.default_value = -math.sqrt(1.-(b.EARTH_R/(b.EARTH_R+h))**2)
        horizon.keyframe_insert('default_value', frame=f)
    disk = t.ramp(t.math('SUBTRACT', z, horizon), -.017, .023, 1., 0.)
    # The shared high-altitude radiance multiplier is .037.
    bounce = t.vmath('SCALE', deck, scale=EARTH/.037)
    # Broad solar reflection off water, where a mirror sea would put it.
    cos_r = t.vmath('DOT_PRODUCT', direction, t.vec((solar[0], solar[1], -solar[2])))
    path = t.math('MULTIPLY_ADD', cos_r, 32., -32.)
    intensity = t.math('EXPONENT', path)
    glitter = t.vmath('SCALE', t.vec((13.2, 12.2, 11.)), scale=intensity)
    reflection = t.vmath('SCALE', t.vmath('ADD', bounce, glitter), scale=disk)
    t.link(reflection, background.inputs[0])
    sc.world.cycles.sampling_method = 'MANUAL'
    sc.world.cycles.sample_map_resolution = 256


def _seeing(nt, src, x):
    """Air cells crossing the ground telescope. Refract the rays before the film
    pass. Motion is in keyed texture coordinates, independent of the mount.
    """
    n = filmlook._new(nt, 'Texture', 'LOOK_AirCells', x, -320)
    tex = bpy.data.textures.new('LOOK_MarineAir', 'CLOUDS')
    tex.noise_basis = 'IMPROVED_PERLIN'
    tex.noise_type = 'SOFT_NOISE'
    tex.cloud_type = 'COLOR'
    tex.noise_depth = 2
    tex.noise_scale = .077
    n.texture = tex
    n.inputs['Scale'].default_value = (2., 1.125, 1.)
    offset = n.inputs['Offset']
    for f in (0, b.N+1):
        age = b.T(f)-b.T0
        offset.default_value = (.32*age+.771, .043*age-.81, .663*age+2.3)
        offset.keyframe_insert('default_value', frame=f)
    action = nt.animation_data.action
    for curve in action.fcurves:
        if curve.data_path == offset.path_from_id('default_value'):
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'
    shift = filmlook._mix(nt, 'LOOK_Refraction', 'SUBTRACT', n.outputs['Color'], .5, x=x+190, y=-320)
    # Keep the displacement within the gate, including on a border render.
    xy = filmlook._new(nt, 'ImageCoordinates', 'LOOK_Gate', x, -620)
    nt.links.new(src, xy.inputs[0])
    sep = filmlook._new(nt, 'SeparateXYZ', 'LOOK_Split', x+180, -620)
    nt.links.new(xy.outputs['Normalized'], sep.inputs[0])
    edge = []
    for i in range(2):
        off = filmlook._math(nt, 'LOOK_Offset', 'SUBTRACT', sep.outputs[i], .5, x=x+360, y=-610-i*200)
        edge.append(filmlook._math(nt, 'LOOK_Axis', 'ABSOLUTE', off, x=x+530, y=-610-i*200))
    mx = filmlook._math(nt, 'LOOK_Extent', 'MAXIMUM', *edge, x=x+690, y=-630)
    w = filmlook._math(nt, 'LOOK_Border', 'MULTIPLY_ADD', mx, -70., 35., x=x+860, y=-630)
    w.node.use_clamp = True
    shift = filmlook._mix(nt, 'LOOK_Bounded', 'MULTIPLY', shift, w, x=x+1040, y=-320)
    d = filmlook._new(nt, 'Displace', 'LOOK_Seeing', x+1240, 0)
    d.inputs['X Scale'].default_value = 3.95
    d.inputs['Y Scale'].default_value = 4.45
    nt.links.new(src, d.inputs[0])
    nt.links.new(shift, d.inputs[1])
    return d.outputs['Image']


def _negative(sc):
    nt, out, src = filmlook._tree(sc)
    x = out.location.x
    if b.AFT:
        # Open the very bottom of the negative a little without lifting black
        # space or clipping a colour channel on the glint.
        luma = filmlook._new(nt, 'RGBToBW', 'LOOK_Silver', x, -180)
        nt.links.new(src, luma.inputs[0])
        fall = filmlook._math(nt, 'LOOK_Low', 'MAXIMUM', luma.outputs[0], 0., x=x+170, y=-180)
        fall = filmlook._math(nt, 'LOOK_Toe', 'MULTIPLY_ADD', fall, KNEE, 1., x=x+340, y=-180)
        lift = filmlook._math(nt, 'LOOK_Open', 'DIVIDE', TOE, fall, x=x+510, y=-180)
        gain = filmlook._math(nt, 'LOOK_Print', 'ADD', 1., lift, x=x+680, y=-180)
        src = filmlook._mix(nt, 'LOOK_Return', 'MULTIPLY', src, gain, x=x+870)
        out.location.x = x+1110
    else:
        src = _seeing(nt, src, x)
        x += 1450
        src = filmlook._mix(nt, 'LOOK_Scatter', 'ADD', src, (*AIR, 1.), x=x)
        out.location.x = x+220
    nt.links.new(src, out.inputs[0])
    glass = s.film_print('LOOK', scene=sc, engineering=b.AFT, glare=GLARE, air_m=0.)
    if not b.AFT:
        glass.inputs['Size'].default_value = .63
        glass.inputs['Strength'].default_value = .163*GLARE
        glass.inputs['Tint'].default_value = (.975, .91, .834, 1.)


def _paths(sc):
    c = sc.cycles
    c.max_bounces = 8
    c.diffuse_bounces = 3 if b.AFT else 2
    c.glossy_bounces = 4 if b.AFT else 3
    c.transmission_bounces = 4
    c.transparent_max_bounces = 24
    c.volume_bounces = 8
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 5.
    c.sample_clamp_direct = 72.
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .016
    c.use_light_tree = True
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True


def apply():
    sc = bpy.context.scene
    _paths(sc)
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = EV_BRACKET if b.AFT else EV_TRACK
    # Keep the actual keyed instrument. Never overlay a second sun or sky.
    sun = b.fx('Sky')['sun']
    sun.data.angle = math.radians(.525)
    if b.AFT:
        sc.world.cycles.sampling_method = 'NONE'
    else:
        _tracking_sky(sc)
    _practicals(sc, sun)
    _firelight(sc)
    _negative(sc)
