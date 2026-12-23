"""The height of the tower · morning in July. One clock and one sun."""
import math
import random
import bpy
import base
import shared as s
import filmlook

# Fixed exposures. Distances are the optical paths in the low air.
# Exposure / metres / engineering camera / flare gain
METERS = {
    "S1": (-.105, 0, True, 1.),
    "S2": (1.11, 750, False, .92),
    "S3": (.84, 0, True, .91),
    "S4": (1.10, 1000, False, 1.),
    "S5": (1.075, 2600, False, .94),
}

# The six keyed engine returns already have the spectrum of the fire.
# The mired shift here is a filter on that light. More soot in the north
# mouth, steam on the apron, and reflections off the hot refractory brick.
# Values are filter kelvin, gain on red. The two mouth lamps are distant.
WASH = {
    'ridge':  (4650, 1.04),
    'lips':   (4260, .93),
    'south':  (5890, 1.04),
    'north':  (5770, .94),
    'impact': (4780, 1.10),
    'column': (4590, .86),
}
RADIANCE = {'FIRE': 1., 'SPRAY': 1., 'NORTH': 1., 'SOUTH': 1.}
OFF = ('SITE','DECK','STEEL','CROWN','ARMS','STACK','BELLS','FIN','LIFE')


def _return(package, name, kind):
    # Keep a fixture and its luminous glass consistent across every rebuild,
    # even if another package adds a lamp earlier in the scene.
    key = name.lower().split('.')[0]
    if package in RADIANCE:
        kelvin, gain = WASH.get(key.split('_')[0], WASH.get(package.lower(), (4900, .88)))
    elif package in OFF:
        kelvin, gain = 3000, 0.   # The pole lights are switched off at launch
    elif 'tube' in key or kind == 'AREA':
        kelvin, gain = 4100, .79
    elif 'spot' in key or kind == 'SPOT':
        kelvin, gain = 3350, .85
    else:
        kelvin, gain = 3000, .75
    rng = random.Random('506/' + package + '/' + name)
    return kelvin + rng.uniform(-300.,300.), gain * rng.uniform(.69,1.31)


def _lights(scene):
    seen = set()
    for o in scene.objects:
        if o.type != 'LIGHT' or '_LAMP_' not in o.name or o.data in seen:
            continue
        lamp = o.data
        seen.add(lamp)
        pkg, key = o.name.removeprefix('PROXY_').split('_LAMP_',1)
        if o.name == 'BASE_LAMP_East':
            lamp.energy = 2.75
            lamp.color = (1.,.877,.735)
            lamp.angle = math.radians(.525)
            continue
        if lamp.type == 'SUN':
            continue
        temperature, gain = _return(pkg, key, lamp.type)
        if 'LOOK_base_ev' not in lamp:
            lamp['LOOK_base_ev'] = lamp.exposure
        # Exposure in 4.5 multiplies the keyed power and temperature
        # multiplies the keyed colour. Leave both F-curves intact.
        lamp.use_temperature = True
        lamp.temperature = temperature
        if gain:
            lamp.exposure = lamp['LOOK_base_ev'] + math.log2(gain/lamp.temperature_color[0])
        else:
            lamp.exposure = -32.
            lamp.energy = 0.
        if pkg not in RADIANCE and lamp.energy < 4.:
            lamp.cycles.max_bounces = 1


def _emission_gain(nt, pin, gain):
    """Scale the linked (potentially time-varying) combustion field."""
    if pin.is_linked:
        feed = pin.links[0].from_socket
        if feed.node.name.startswith('LOOK_Radiance'):
            feed.node.inputs[1].default_value = gain
        elif abs(gain - 1.) > 1.e-5:
            mult = nt.nodes.new('ShaderNodeMath')
            mult.name = 'LOOK_Radiance'
            mult.label = 'LOOK • emission balance'
            mult.operation = 'MULTIPLY'
            mult.location = (pin.node.location.x - 200., pin.node.location.y + 110.)
            nt.links.new(feed, mult.inputs[0])
            mult.inputs[1].default_value = gain
            nt.links.new(mult.outputs[0], pin)
    elif abs(gain - 1.) > 1.e-5 or 'LOOK_base_strength' in pin.node:
        if 'LOOK_base_strength' not in pin.node:
            pin.node['LOOK_base_strength'] = pin.default_value
        pin.default_value = pin.node['LOOK_base_strength'] * gain


def _emissions():
    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes:
            continue
        pkg, key = m.name.split('_EMIT_',1)
        kelvin, gain = _return(pkg, key, '')
        # Do not vary five jets as if they were independent light bulbs.
        # Their differences already live in the simulation and throttles.
        gain = RADIANCE.get(pkg, gain)
        if pkg == 'FIRE' and key.startswith('Mantle'):
            # The incandescent soot in the mantle sits ahead of the core.
            # Meter it separately to keep the streaks beneath the rims.
            gain = .55
        nt = m.node_tree
        for n in list(nt.nodes):
            if n.type not in ('EMISSION','BSDF_PRINCIPLED','PRINCIPLED_VOLUME'):
                continue
            direct = n.type == 'EMISSION'
            luminous = n.inputs['Strength' if direct else 'Emission Strength']
            _emission_gain(nt, luminous, gain)
            color = n.inputs['Color' if direct else 'Emission Color']
            if pkg not in RADIANCE and gain and not color.is_linked:
                blackbody = nt.nodes.new('ShaderNodeBlackbody')
                blackbody.name = 'LOOK_Filament'
                blackbody.inputs[0].default_value = kelvin
                nt.links.new(blackbody.outputs[0], color)
        if not gain:
            m.cycles.emission_sampling = 'NONE'


def _morning(scene):
    # Retain shared.morning's direction, packed map, mapping and separate
    # reflection path. The hemispheric integral of this HDRI gives 52% fill.
    sky = scene.world.node_tree
    if sky.nodes.get('LOOK_Horizon'):
        return
    bg = sky.nodes.get('Background')
    if bg is not None:
        bg.inputs['Strength'].default_value = .403
    lookup = next((n for n in sky.nodes if n.type == 'TEX_ENVIRONMENT'), None)
    if lookup:
        lookup.interpolation = 'Cubic'
    # Print the thin high overcast through the extra thickness of air in
    # the last few degrees down to the horizon. All lenses see the same sky.
    photo = next((n for n in sky.nodes if n.type == 'BACKGROUND' and n != bg), None)
    sep = next((n for n in sky.nodes if n.type == 'SEPXYZ'), None)
    tint = next((n for n in sky.nodes if n.type == 'MIX_RGB'), None)
    if not (photo and sep and tint and photo.inputs[0].is_linked):
        return
    tint.inputs[1].default_value = (.129, .226, .384, 1.)
    tint.inputs[2].default_value = (.042, .099, .189, 1.)
    nt = sky.nodes
    trans = nt.new('ShaderNodeMath')
    trans.operation = 'MULTIPLY'
    trans.location = (-100,-570)
    trans.inputs[1].default_value = -25.3
    sky.links.new(sep.outputs['Z'], trans.inputs[0])
    mie = nt.new('ShaderNodeMath')
    mie.name = 'LOOK_Horizon'
    mie.operation = 'EXPONENT'
    mie.use_clamp = True
    mie.location = (70,-570)
    sky.links.new(trans.outputs[0],mie.inputs[0])
    scatter = nt.new('ShaderNodeMixRGB')
    scatter.name = 'LOOK_Lagoon air'
    scatter.location = (410,-400)
    scatter.inputs[2].default_value = (.227,.316,.424,1.)
    sky.links.new(mie.outputs[0], scatter.inputs[0])
    sky.links.new(photo.inputs[0].links[0].from_socket, scatter.inputs[1])
    sky.links.new(scatter.outputs[0], photo.inputs[0])
    photo.location = (885,-310)
    if lookup:
        _veil(sky, sep.outputs['Z'], lookup.outputs[0], mie.outputs[0], photo)


def _veil(sky, height, radiance, air, photo):
    """Lift the pale detail in the photographed cirrostratus. Compare the
    sky's measured luminance to a fit of its mean at each elevation. Fade
    that contrast through the same air that obscures the far horizon."""
    N, L = sky.nodes.new, sky.links.new

    def remap(name, signal, bounds, x):
        n = N('ShaderNodeMapRange')
        n.name, n.location = 'LOOK_' + name, (x,-862.)
        n.interpolation_type = 'SMOOTHSTEP'
        L(signal,n.inputs[0])
        for pin, val in zip(list(n.inputs)[1:],bounds):
            pin.default_value = val
        return n.outputs[0]

    def difference(a, b, x):
        n = N('ShaderNodeMath')
        n.operation = 'SUBTRACT'
        n.location = (x,-712.)
        if a is None:
            n.inputs[0].default_value = 1.
        else:
            L(a,n.inputs[0])
        L(b,n.inputs[1])
        return n.outputs[0]

    baseline = remap('Veil mean', height, (-.03,.293,.539,.774), -430)
    excess = difference(radiance, baseline, -238)
    density = remap('High overcast', excess, (-.043,.102,0.,.215), -50)
    transmission = difference(None, air, 152)
    amount = N('ShaderNodeMath')
    amount.operation = 'MULTIPLY'
    amount.location = (370.,-821.)
    L(transmission,amount.inputs[0])
    L(density,amount.inputs[1])
    light = N('ShaderNodeMixRGB')
    light.name = 'LOOK_High cirrus'
    light.blend_type = 'ADD'
    light.location = (630.,-450.)
    light.inputs[2].default_value = (.323,.343,.373,1.)
    L(amount.outputs[0],light.inputs[0])
    L(photo.inputs[0].links[0].from_socket,light.inputs[1])
    L(light.outputs[0],photo.inputs[0])


def _print(scene):
    ev, metres, engineering, gain = METERS[base.SID]
    scene.view_settings.exposure = ev
    if scene.node_tree and scene.node_tree.nodes.get('LOOK.Veil'):
        return
    # The fixed cameras look through additional protective glass. A little
    # residual light from the well keeps the heel of the negative open.
    if engineering:
        nt,out,src = filmlook._tree(scene)
        v = .0078 * 2.**(-ev)
        base_fog = filmlook._mix(nt,'LOOK_Gate','ADD',src,(v,.944*v,.965*v,1.),
                                 x=out.location.x,y=218.)
        nt.links.new(base_fog, out.inputs[0])
        out.location.x += 230
    flare = s.film_print('LOOK', scene=scene, engineering=engineering, glare=gain, air_m=metres)
    flare.inputs['Tint'].default_value = (1.,.78,.32,1.)
    flare.inputs['Strength'].default_value *= .86 if engineering else .50
    flare.inputs['Size'].default_value = .323
    for n in scene.node_tree.nodes:
        if n.label == 'Low altitude scattering':
            n.inputs[2].default_value = (.023,.041,.069,1.)
        elif n.type == 'GLARE' and n != flare:
            n.inputs['Strength'].default_value = (.033 if engineering else .050) * gain
            n.inputs['Size'].default_value = .90
            n.inputs['Tint'].default_value = (1.,.618,.234,1.)
        elif n.label == 'FILM_lens_fall':
            n.inputs[1].default_value = -.201
    filmlook.grade(scene, saturation=1.031, look=None)


def _sensitometry(scene):
    c = scene.cycles
    c.max_bounces = 10
    c.volume_bounces = 8
    # Shorter strides at the lips. The wide shot integrates both banks.
    c.volume_step_rate = 1.6 if base.SID == "S4" else 1.
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 6
    c.transparent_max_bounces = 16
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct = 135.
    c.sample_clamp_indirect = 4.5
    c.use_light_tree = True
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .03
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'


def apply():
    scene = bpy.context.scene
    _sensitometry(scene)
    _morning(scene)
    _lights(scene)
    _emissions()
    _print(scene)
