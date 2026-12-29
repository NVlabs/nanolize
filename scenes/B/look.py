"""The trade wind · Gando, 10:08 UT. One light rig for the whole run."""
import math
import random
import bpy
import assets
import filmlook
import sky
import base

EXPOSURE = .965
FIRE = 1.42
EDGE = 2.30
AIR = True
LENS = True


def _sun_and_sky(scene):
    # Qwantani has the right solar elevation within a tenth of a degree.
    # Keep only the scattered light. The beam is an analytic Sun, with the
    # position and direct light loss from the flight ephemeris.
    key = sky.daylight(scene, base.SUN_EL, base.SUN_AZ, altitude_m=base.ALTITUDE,
                       sun_scale=base.SUN_SCALE, sun_disc=False, strength=1.064, turbidity=2.1)['sun']
    key.name = key.data.name = 'LOOK_East'
    key.data.color = (1., .873, .739)
    key.data.angle = math.radians(.524 * math.sqrt(.62))
    world = assets.hdri(scene, 'qwantani_noon_puresky', sun_azimuth_deg=90-base.SUN_AZ)
    world.name = 'LOOK_Marine'
    nt = world.node_tree
    t = sky._T(nt, 'LOOK_Dust_')
    dome = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    v = next(n for n in nt.nodes if n.type == 'TEX_COORD').outputs['Generated']
    hdri = dome.inputs[0].links[0].from_socket
    # Suppress the disc and very bright aureole before importance sampling.
    source = t.vmath('MINIMUM', hdri, (.96, 1.08, 1.22))
    source = t.vmath('MULTIPLY', source, (.572, .687, .784))
    h = t.sep(v)[2]
    east = t.ramp(t.vmath('DOT_PRODUCT', v, (1, .061, 0)), -.95, 1.)
    # Salt haze above the horizon. Narrow layers stretched by the wind.
    dust = t.noise(t.vmath('MULTIPLY', v, (3., 3., 24.)), 2.6, detail=3., rough=.5).outputs[0]
    b = t.math('MULTIPLY_ADD', dust, .039, -.0195)
    band = t.ramp(t.math('ADD', h, b), .004, .098, 1., 0.)
    tint = t.mix(east, (.47, .476, .526), (.516, .503, .564))
    sky_low = t.mix(t.math('MULTIPLY', band, .91), source, tint)
    # Hazy sea and low, sunlit apron play long reflections off the enamel.
    lp = t.new('ShaderNodeLightPath')
    gloss = t.math('MULTIPLY', lp.outputs['Is Glossy Ray'], t.ramp(h, .025, .214, 1., 0.))
    gain = t.math('MULTIPLY_ADD', gloss, .32, 1.)
    sky_low = t.vmath('SCALE', sky_low, scale=gain)
    # Warm aureole reflected in polished parts, feathered about the beam.
    sun_vec = key.rotation_euler.to_matrix().col[2].copy()
    mu = t.vmath('DOT_PRODUCT', v, tuple(sun_vec))
    hot = t.math('MULTIPLY', lp.outputs['Is Glossy Ray'], t.ramp(mu, .95, .9999))
    halo = t.vmath('SCALE', (2.4, 2.03, 1.77), scale=hot)
    # A broad patch of glare over the water rolls along the crown.
    along = t.vmath('DOT_PRODUCT', v, (.839, .526, .14))
    face = t.ramp(along, .927, .996)
    thread = t.math('MULTIPLY', t.ramp(h, .047, .135), t.ramp(h, .135, .226, 1., 0.))
    flare = t.math('MULTIPLY', lp.outputs['Is Glossy Ray'], t.math('MULTIPLY', face, thread))
    rim = t.vmath('SCALE', (2.29, 2.16, 2.03), scale=flare)
    t.link(t.vmath('ADD', sky_low, t.vmath('ADD', halo, rim)), dome.inputs[0])
    source.node.label = 'Open sky'
    band.node.label = 'Salt haze'
    tint.node.label = 'Horizon W to E'
    halo.node.label = 'Aureole on metal'
    rim.node.label = 'Atlantic glare'
    _layout(next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD'))
    world.cycles.sampling_method = 'MANUAL'
    world.cycles.sample_map_resolution = 512


def _layout(output):
    """Space out the two shader graphs owned by this module."""
    depth = {}
    def place(n, column):
        if depth.get(n, -1) >= column:
            return
        depth[n] = column
        for socket in n.inputs:
            for link in socket.links:
                place(link.from_node, column+1)
    place(output, 0)
    y = {}
    for n, column in depth.items():
        n.location = (420-255*column, y.get(column, 0))
        y[column] = n.location.y - (560 if n.type in {'TEX_NOISE', 'LIGHT_PATH'} else 360)


def _kelvin(k):
    ref = [(1900, 1, .22, .005), (2700, 1, .39, .10), (3000, 1, .44, .16), (3500, 1, .53, .27),
           (4000, 1, .62, .38), (5000, 1, .78, .62), (5600, 1, .873, .739), (6500, 1, 1., 1.),
           (8500, .67, .79, 1.)]
    for a, b in zip(ref, ref[1:]):
        if k <= b[0]:
            u = max(0., (k-a[0])/(b[0]-a[0]))
            return tuple(x+(y-x)*u for x, y in zip(a[1:], b[1:]))
    return ref[-1][1:]


def _profile(name):
    """Return brightness, colour, and whether colour is a filter or a target."""
    family = name.split('_')[0]
    key = name.lower()
    rng = random.Random('376/Gando/' + name)
    level = rng.uniform(.70, 1.30)
    drift = rng.uniform(-300, 300)
    if family == 'LIFE' and '_emit_' in key:
        # These are scatter terms paired with transmittance. Keep the
        # angular and time dependence of both aerosol populations intact.
        if any(s in key for s in ('soot', 'smoke', 'exhaust', 'wake')):
            return .82, (1., .93, .92), True
        if any(s in key for s in ('shear', 'pearl', 'vapour', 'white')):
            return 1.10, (1., 1., 1.), True
        return 1., (1., 1., 1.), True
    if family == 'RIM' or any(s in key for s in ('fire', 'flame', '.hot', '_hot', 'reheat')):
        # Leave the beam's temporal and spatial variation on the original Flow.
        if '_lamp_' in key:
            return FIRE * level, _kelvin(2350+drift), False
        return FIRE * rng.uniform(.96, 1.04), (1., 1.075, .94), True
    if any(s in key for s in ('_red', 'green', 'threshold', 'stop', '_end', 'vasis',
                              'nearbar', 'farbar', 'signal', 'beacon', 'position', 'nav')):
        return .94 * level, (1., 1., 1.), True
    k = {'SIGNS':3200, 'APRON':3000, 'COAST':3400, 'RIDGE':2900,
         'BASE':3200, 'GEAR':3200, 'DELTA':3200}.get(family, 3300)
    for hint, temp in (('sodium', 2050), ('meter', 2400), ('clock', 2100), ('landing', 3200), ('filament', 3200),
                      ('tired', 2800), ('replacement', 3650), ('tube', 4200), ('fluor', 4200)):
        if hint in key:
            k = temp
            break
    if family == 'SIGNS' and '_emit_' in key:
        # The 4 cm core smears over as much as a metre of pavement. Allow
        # enough energy for a second, weaker image through the mirage.
        is_edge = any(s in key for s in ('filament', 'tired', 'replacement', 'edge'))
        return EDGE if is_edge else 1., _kelvin(k), False
    return level, _kelvin(k+drift), False


def _fixture(nt, colour, socket, gain):
    """Tint the luminous centre, retaining the darker prismatic lobes."""
    t = sky._T(nt, 'LOOK_Glass_')
    info = t.new('ShaderNodeObjectInfo')
    age = info.outputs['Random']
    spectrum = t.mix(age, (1., .885, .71), (1., 1.125, 1.34))
    # A separate shuffle for voltage avoids making every pale lamp bright.
    voltage = t.math('FRACT', t.math('MULTIPLY_ADD', age, 7.35, .376))
    level = t.math('MULTIPLY_ADD', voltage, .55*gain, .75*gain)
    level.node.label = 'Filament gain'
    rgb = t.vmath('SCALE', t.vmath('MULTIPLY', spectrum, colour), scale=level)
    if socket.is_linked:
        old = socket.links[0].from_socket
        # The edge prisms store the bulb tint on the linked socket. Use
        # the ratio to keep the lobes. Other lamps may have a zero default.
        ref = socket.default_value[:3]
        if min(ref) > .08:
            old = t.vmath('MULTIPLY', old, tuple(1/x for x in ref))
        rgb = t.vmath('MULTIPLY', rgb, old)
    t.link(rgb, socket)


def _reflections(scene):
    # Very long strips, representing light off pale hardstand and over the sea.
    air = bpy.data.collections.new('LOOK_Airframe')
    for name in ('BASE_AIR', 'RIM', 'DELTA', 'GEAR'):
        col = bpy.data.collections.get(name)
        if col:
            air.children.link(col)
    def strip(name, at, aim, w, h, energy, color):
        lamp = bpy.data.lights.new('LOOK_'+name, 'AREA')
        lamp.shape = 'RECTANGLE'
        lamp.size, lamp.size_y = w, h
        lamp.energy, lamp.color = energy, color
        lamp.cycles.max_bounces = 1
        ob = bpy.data.objects.new(lamp.name, lamp)
        scene.collection.objects.link(ob)
        ob.location = base.world(*at)
        ob.rotation_euler = (ob.location-base.world(*aim)).to_track_quat('Z', 'Y').to_euler()
        ob.light_linking.receiver_collection = air
        if name == 'Hardstand':
            ob.visible_glossy = False
    strip('Sea', (33, 5, 5.2), (4, -6, 3.5), 52, 2.1, 783, (.54, .756, 1.))
    strip('Hardstand', (-31, -11, 5.1), (0, -10, 7.5), 64, 13., 3060, (1., .946, .927))
    strip('Runway', (9, -23, 1.3), (5, -6, 3.), 16, 1.38, 338, (1., .776, .537))


def _practicals(scene):
    for ob in scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name:
            continue
        # Two independently aged lights can share data when they arrive.
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        lamp = ob.data
        mult, tint, keep = _profile(ob.name)
        if 'LOOK_Rated' not in lamp:
            lamp['LOOK_Rated'] = lamp.energy
        lamp.energy = lamp['LOOK_Rated'] * mult
        if not keep:
            lamp.color = tint
        if lamp.energy < 8:
            lamp.cycles.max_bounces = 1
    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes or not m.users:
            continue
        if m.name.startswith('BLOCK_'):
            continue
        scale, rgb, keep = _profile(m.name)
        nt = m.node_tree
        if m.name.startswith('SIGNS_'):
            m.cycles.emission_sampling = 'NONE'
        for n in list(nt.nodes):
            if n.type == 'BSDF_PRINCIPLED':
                c, s = n.inputs['Emission Color'], n.inputs['Emission Strength']
            elif n.type == 'EMISSION':
                c, s = n.inputs['Color'], n.inputs['Strength']
            else:
                continue
            if n.get('LOOK_Balanced') or (not s.is_linked and not s.default_value):
                continue
            if m.name.startswith('SIGNS_') and not keep:
                _fixture(nt, rgb, c, scale)
            elif c.is_linked:
                tint = nt.nodes.new('ShaderNodeVectorMath')
                tint.name = tint.label = 'LOOK_Filter'
                tint.operation = 'MULTIPLY'
                tint.location = (n.location.x-200, n.location.y-280)
                tint.inputs[1].default_value = tuple(x*scale for x in rgb)
                nt.links.new(c.links[0].from_socket, tint.inputs[0])
                nt.links.new(tint.outputs[0], c)
            else:
                original = tuple(c.default_value)[:3]
                if keep:
                    shade = tuple(x*y for x, y in zip(original, rgb))
                else:
                    shade = tuple(x*max(original) for x in rgb)
                c.default_value = (*[x*scale for x in shade], 1.)
            n['LOOK_Balanced'] = True


def _dust(scene):
    # Restrict aerial perspective to the hills beyond the taxiway.
    # Homogeneous extinction + skylight source per metre gives
    # T * hill + (1 - T) * air, even through the moving refractive sheets.
    haze = filmlook.haze(scene, density=.000291,
          box=((-9150., -6600., -30.), (-239., 7400., 62.)),
          layers=1, bounces=0)
    for slab in haze['slabs']:
        ob = bpy.data.objects[slab['name']]
        ob.rotation_euler.z = base.YAW
        ob.visible_glossy = ob.visible_diffuse = False
        ob.visible_shadow = ob.visible_volume_scatter = False
        ob.data.flip_normals()  # filmlook's box has inward-facing quads
        mat = ob.data.materials[0]
        mat.cycles.emission_sampling = 'NONE'
        nt = mat.node_tree
        t = sky._T(nt, 'LOOK_Calima_')
        seed = next(n for n in nt.nodes if n.type=='VOLUME_SCATTER')
        density = seed.inputs['Density'].default_value
        out = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        extinction = t.new('ShaderNodeVolumeAbsorption')
        extinction.inputs['Color'].default_value = (0., 0., 0., 1.)
        extinction.inputs['Density'].default_value = density
        source = t.new('ShaderNodeEmission')
        source.inputs['Color'].default_value = (.110, .151, .205, 1.)
        source.inputs['Strength'].default_value = density
        air = t.new('ShaderNodeAddShader')
        nt.links.new(extinction.outputs[0], air.inputs[0])
        nt.links.new(source.outputs[0], air.inputs[1])
        nt.links.new(air.outputs[0], out.inputs['Volume'])
        nt.nodes.remove(seed)
        source.label = 'Scattered skylight'
        extinction.label = 'Extinction per metre'
        _layout(out)


def _stock(scene):
    # Put a little density into sunlit earth. Long bright roll-off. The
    # nonzero toe is very slightly violet as on a daylight print in cool shade.
    nt, out, src = filmlook._tree(scene)
    n = filmlook._new(nt, 'CurveRGB', 'LOOK_Print', out.location.x, -120)
    n.mapping.use_clip = False
    n.mapping.extend = 'EXTRAPOLATED'
    n.mapping.tone = 'FILMLIKE'
    rgb = n.mapping.curves[3]
    rgb.points[0].location = (0., .00295)
    for x, y in ((.012, .0138), (.05, .0445), (.16, .115), (.28, .222), (.54, .604), (.83, .94)):
        rgb.points.new(x, y)
    rgb.points[-1].location = (1., 1.12)
    n.mapping.update()
    for c, lo, mid, hi in zip(n.mapping.curves[:3], (0., .00017, .0008), (.118, .12, .124), (1.035, 1., .965)):
        c.points[0].location = (0., lo)
        c.points[1].location = (1., hi)
        c.points.new(.12, mid)
    n.mapping.update()
    nt.links.new(src, n.inputs['Image'])
    out.location.x+=275
    nt.links.new(n.outputs['Image'], out.inputs['Image'])


def _negative(scene):
    scene.render.compositor_device = 'CPU'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = EXPOSURE
    if AIR:
        _dust(scene)
    filmlook.grade(scene, saturation=.994, look='AgX - Medium High Contrast')
    _stock(scene)
    if LENS:
        filmlook.lens(scene, grain=.032, grain_size=1.5, chroma=.26, halation=.28,
                      chromatic=.002, distortion=-.003, vignette=.322)
    filmlook.motion_blur(scene)
    c = scene.cycles
    c.use_light_tree = True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 8, 2, 4
    c.transparent_max_bounces, c.transmission_bounces = 24, 8
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct, c.sample_clamp_indirect = 32., 4.5
    c.use_adaptive_sampling = True
    c.adaptive_threshold, c.adaptive_min_samples = .031, 32
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True


def apply():
    scene = bpy.context.scene
    # A second pass after adding practicals must leave the existing grade,
    # exposure, shutter and motion keys alone.
    if not scene.get('LOOK_Gando'):
        _sun_and_sky(scene)
        _reflections(scene)
        _negative(scene)
        scene['LOOK_Gando'] = True
    _practicals(scene)
