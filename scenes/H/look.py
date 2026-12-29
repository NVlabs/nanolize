"""H | Light returning along the edge of the shadow.

The horizon shell is already in the lens and in the lacquer. The world below
is its low frequency counterpart for diffuse illumination. Curves in this
module use H time until base.setup_shot shifts the actions into local time.
"""
import math
import random
import bpy
import base
import filmlook


def _sky(sc):
    w = sc.world = bpy.data.worlds.new("LOOK_Light beyond the umbra")
    w.use_nodes = True
    w.cycles.sampling_method = 'MANUAL'
    w.cycles.sample_map_resolution = 256
    tree = w.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind, label, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.name = n.label = 'LOOK_' + label
        n.location = (x, y)
        return n

    ray = node('TexCoord', 'Bearing', -1200, 300).outputs['Generated']
    split = node('SeparateXYZ', 'Altitude', -950, 540)
    link(ray, split.inputs[0])
    z = split.outputs[2]

    def profile(label, az, el, power, y):
        # A broad patch of visible sky, expressed in geographic bearings.
        n = node('VectorMath', label, -955, y)
        n.operation = 'DOT_PRODUCT'
        link(ray, n.inputs[0])
        n.inputs[1].default_value = base.bearing(az, el)
        p = node('Math', label + ' cosine', -730, y)
        p.operation = 'MAXIMUM'
        link(n.outputs[1], p.inputs[0])
        p.inputs[1].default_value = 0.
        lobe = node('Math', label + ' spread', -540, y)
        lobe.operation = 'POWER'
        link(p.outputs[0], lobe.inputs[0])
        lobe.inputs[1].default_value = power
        return lobe.outputs[0]

    # Dark brown down, cold at the zenith. The broad ridge of scattered
    # light just above horizontal is the largest source for the flanks.
    a = node('Math', 'Height', -730, 550)
    a.operation = 'MULTIPLY_ADD'
    link(z, a.inputs[0])
    a.inputs[1].default_value = a.inputs[2].default_value = .5
    ramp = node('ValToRGB', 'Air column', -520, 600)
    link(a.outputs[0], ramp.inputs[0])
    ramp.color_ramp.interpolation = 'EASE'
    for i, (h, rgb) in enumerate((
            (-1., (.016, .017, .024)), (1., (.014, .026, .053)),
            (-.36, (.017, .018, .026)), (-.17, (.030, .036, .047)),
            (-.048, (.127, .094, .067)), (.025, (.145, .169, .190)),
            (.115, (.076, .102, .148)), (.31, (.017, .029, .059)))):
        el = ramp.color_ramp.elements[i] if i < 2 else ramp.color_ramp.elements.new(.5 + h/2)
        el.color = (*rgb, 1)
    cur = ramp.outputs[0]
    fields = (
        # name, azimuth, elevation, concentration, radiance
        ('Northern spill', 336, 12, 5, (.211, .276, .39)),
        ('Lower dust', 312, -4, 14, (.238, .126, .085)),
        ('Eastern break', 52, -6, 16, (.127, .069, .057)),
        ('Ice return', 199, -6, 31, (.76, 1.16, 1.65)),
        ('Cloud return', 319, -18, 22, (.83, .76, .71)),
        ('High scatter', 302, 71, 23, (4.05, 4.93, 6.47)),
    )
    rises = {
        'High scatter': ((1,.002), (57,.016), (98,.034), (169,.038), (281,.05),
                         (421,.071), (532,.52), (561,1.16), (585,1.60), (615,1.87)),
        'Ice return': ((1,.25), (98,.47), (169,.54), (281,.64), (421,.91),
                       (505,1.14), (615,.44)),
        'Cloud return': ((1,.19),(169,.22),(281,.32),(421,1.90),(502,2.26),
                         (532,.99),(562,.50),(615,.32)),
    }
    for i, (name, az, el, power, rgb) in enumerate(fields):
        y = 120 - 250*i
        weight = profile(name, az, el, power, y)
        add = node('MixRGB', name + ' colour', -170 + 205*i, 450 - 130*i)
        add.blend_type = 'ADD'
        link(weight, add.inputs[0])
        link(cur, add.inputs[1])
        add.inputs[2].default_value = (*rgb, 1.)
        if name in rises:
            # Ring-scattered sky grows into a brighter patch high astern.
            base.hkey(add.inputs[2], 'default_value',
                      [(h, tuple(k*v for v in rgb) + (1.,)) for h,k in rises[name]])
        cur = add.outputs[0]
    bg = node('Background', 'Return', 880, 120)
    link(cur, bg.inputs[0])
    base.hkey(bg.inputs[1], 'default_value',
              ((1,1.),(57,1.112),(113,1.21),(169,1.255),(281,1.245),
               (421,1.05),(505,1.06),(532,1.065),(561,1.074),(615,1.11)))
    link(bg.outputs[0], node('OutputWorld', 'Sky fill', 1100, 120).inputs[0])


def _return(sc, label, target, offset, size, tint, parts, keys):
    # Long, finite patches of sky that the smooth paint and polished
    # metal resolve. The broad diffuse component is already in the world.
    d = bpy.data.lights.new('LOOK_' + label, 'AREA')
    d.shape = 'ELLIPSE'
    d.size, d.size_y = size
    d.color = tint
    o = bpy.data.objects.new(d.name, d)
    sc.collection.objects.link(o)
    receivers = bpy.data.collections.new(d.name + ' receivers')
    sc.collection.children.link(receivers)
    for part in parts:
        if part.type in ('CURVE', 'MESH'):
            receivers.objects.link(part)
    o.light_linking.receiver_collection = receivers
    o.location = base.world(target) + offset
    o.rotation_euler = (-offset).to_track_quat('-Z','Y').to_euler()
    base.hkey(d, 'energy', keys)


def _reflections(sc):
    # Keep the starboard upper surface free to reflect the real rim
    # across the opening cut. The southern bank rakes only the far side.
    prefix = base.JET + '.'
    surfaces = [part for part in base.jet().children_recursive if
                part.name.startswith((prefix, 'FOIL_', 'HULL_', 'GLASS_'))]
    port = {prefix + part for part in
            ('Monocoque', 'Port.Ogive', 'Port.Tip', 'Vertical.stabilizer')}
    _return(sc, 'Southern ice', (32,0,0), 140*base.bearing(231., 4.),
            (93.,10.), (.90,.977,1.),
            (part for part in surfaces if part.name in port),
            ((1,0.), (57,2300.), (99,9000.), (155,19500.),
             (281,24000.), (421,22800.), (532,25000.), (615,24200.)))

    # White light returning to the underside via ice just below horizontal.
    _return(sc, 'Cloud shelf', (36,0,0), 134*base.bearing(212., -5.5),
            (78.,13.), (.63,.81,1.), surfaces,
            ((1,0.), (224,0.), (281,5000.), (421,32000.),
             (532,45000.), (615,48000.)))

    # A narrow warm band below the northern horizon is reflected in
    # the pitot and the alloy around the three panes of the flight deck.
    hardware = tuple(prefix + part for part in
                     ('Probe', 'SlidingLight.rim', 'AftLight.rim', 'HighLight.rim',
                      'SlidingLight.Trim', 'AftLight.Trim', 'HighLight.Trim'))
    _return(sc, 'Northern horizon', (0,0,-.91), base.world((30,-90,-3.09)),
            (31.,5.6), (1.,.81,.665),
            (part for part in surfaces if part.name.startswith(hardware)),
            ((1,9000.), (99,33000.), (161,45000.), (224,51000.),
             (421,29000.), (532,21500.), (615,26500.)))


def _lights(sc):
    # Retain the authored sources, the Monocoque receiver link and filter.
    strips = {
        'Cool': ((.39,.73,1.), ((1,4200),(113,5350),(224,5830),(421,4800),
                                (505,6350),(615,6880))),
        'Warm': ((1.,.71,.51), ((1,2100),(113,3100),(224,2800),(421,2550),
                                (505,2860),(532,1410),(561,978),(615,880))),
    }
    seen = set()
    for ob in sc.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in seen:
            continue
        ld = ob.data
        seen.add(ld)
        region, kind = ob.name.split('_LAMP_', 1)
        if region == 'H' and kind == 'Sun':
            ld.color = (1., .975, .93)
            ld.energy = base.SUN_POWER
            ld.angle = 0.
        elif region == 'H' and kind in strips:
            ld.color, keys = strips[kind]
            base.hkey(ld, 'energy', keys)
        elif ld.type != 'SUN':
            # Keep the flight's colour codes and any keyed power curve.
            # Vary additional practicals within their own family only.
            if 'nav' in kind.lower() or 'position' in kind.lower():
                continue
            rng = random.Random('376/' + ob.name)
            kelvin = dict(AREA=8500., POINT=3000., SPOT=3200.).get(ld.type, 5600.)
            if ld.use_temperature:
                kelvin = ld.temperature
            elif max(ld.color) - min(ld.color) > .025:
                kelvin = 6500.  # The builder already supplied the gel.
            ld.use_temperature = True
            ld.temperature = kelvin + rng.uniform(-300.,300.)
            gain = dict(GLASS=.93, HULL=.94, FOIL=.90).get(region,1.)
            ld.exposure += math.log2(gain * rng.uniform(.70,1.30))


# These multiply the final source output, downstream of the builders'
# own radiance controls. Never replace a driven strength or a contact gate.
GAINS = dict(DUNES=1.05, DUST=1.10, BANK=1.15, SILK=1.21, RIM=1.,
             FOIL=1., GLASS=1.53, HULL=1.36, CORONA=.71, VALLEY=1.37, LIFE=1.25)


def _meter(tree, power, region, gain):
    # Directly keyed sockets already have their own control. A multiplier
    # after a linked socket leaves the source and all upstream keys intact.
    if power.is_linked:
        source = power.links[0].from_socket
        if source.node.name.startswith('LOOK_meter'):
            return
    else:
        source = None
        if not power.default_value:
            return
        anim = tree.animation_data
        if anim and anim.action:
            path = power.path_from_id('default_value')
            if any(c.data_path == path for c in base._curves(anim.action,anim.action_slot)):
                return
    k = tree.nodes.new('ShaderNodeMath')
    k.name = 'LOOK_meter'
    k.label = 'LOOK • ' + region
    k.operation = 'MULTIPLY'
    k.location = (power.node.location.x-190, power.node.location.y-190)
    if source is not None:
        if region == 'VALLEY' and tree.nodes.get('Bead') is not None:
            # Print the faintest opening up, then roll this extra gain off
            # as the neighbouring points open. Read the one existing gate.
            shoulder = tree.nodes.new('ShaderNodeMapRange')
            shoulder.name = shoulder.label = 'LOOK_Flash shoulder'
            shoulder.location = k.location.x-400, k.location.y-140
            shoulder.interpolation_type = 'SMOOTHSTEP'
            for i, value in enumerate((.08, .55, 1.59, 1.), 1):
                shoulder.inputs[i].default_value = value
            tree.links.new(tree.nodes['Bead'].outputs[0], shoulder.inputs[0])
            compress = tree.nodes.new('ShaderNodeMath')
            compress.name = compress.label = 'LOOK_Flash response'
            compress.operation = 'MULTIPLY'
            compress.location = k.location.x-197, k.location.y-25
            tree.links.new(source, compress.inputs[0])
            tree.links.new(shoulder.outputs[0], compress.inputs[1])
            source = compress.outputs[0]
        tree.links.new(source, k.inputs[0])
    else:
        k.inputs[0].default_value = power.default_value
    k.inputs[1].default_value = gain
    tree.links.new(k.outputs[0], power)
    return k


def _balance():
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        if mat.name == base.CONTACT_MAT:
            region, kind = 'VALLEY', 'Point'
        elif mat.name == base.SUN+'.corona':
            region, kind = 'CORONA', 'Rays'
        elif '_EMIT_' in mat.name:
            region, kind = mat.name.split('_EMIT_', 1)
        else:
            continue
        tree = mat.node_tree
        gain = GAINS.get(region, 1.)
        if region == 'GLASS' and 'sill' in kind.lower():
            gain = 3.3
        if region == 'HULL' and 'reflected cloud' in kind.lower():
            # Keep the registration visible through the sweep on port.
            gain = 3.5 if 'port' in kind.lower() else 4.7
        if region == 'HULL' and 'keel' in kind.lower():
            gain = 1.67
        if region == 'HULL' and 'fillet' in kind.lower():
            gain = 2.8
        if region == 'HULL' and 'heat' in kind.lower():
            gain = 1.74
        if region in base.IDS:
            mat.cycles.emission_sampling = 'NONE'
        if mat.name == base.CONTACT_MAT:
            # At S4 magnification the emulsion halo adds to the source
            # mesh's own scattered light. Meter down its far tail by
            # one solar radius, leaving the flash and near halo intact.
            veil = tree.nodes.get('H_FarVeil')
            if veil and veil.type == 'MAP_RANGE':
                veil.inputs['From Max'].default_value = .946
                veil.inputs['To Max'].default_value = .055
        if gain == 1.:
            continue
        for n in list(tree.nodes):
            if n.type == 'EMISSION':
                power = n.inputs['Strength']
                # Cold outer continuum, held slightly under the white flash.
                if mat.name == base.SUN+'.corona' and n.inputs[0].is_linked:
                    tint = tree.nodes.new('ShaderNodeVectorMath')
                    tint.name = tint.label = 'LOOK_White light'
                    tint.operation = 'MULTIPLY'
                    tint.location = (n.location.x-190, n.location.y+145)
                    tint.inputs[1].default_value = (.902,.955,1.02)
                    tree.links.new(n.inputs[0].links[0].from_socket, tint.inputs[0])
                    tree.links.new(tint.outputs[0], n.inputs[0])
            elif n.type == 'BSDF_PRINCIPLED':
                power = n.inputs['Emission Strength']
            else:
                continue
            meter = _meter(tree, power, region, gain)
            if meter and region == 'HULL' and 'keel' in kind.lower():
                # The light arriving via the cloud deck reaches the belly
                # particularly well in S4. Preserve both travelling glints
                # and their handedness within this broad envelope.
                base.hkey(meter.inputs[1], 'default_value',
                          ((1,gain),(375,gain),(421,3.72),(449,4.40),(492,4.16),
                           (509,3.85),(532,gain),(615,gain)), 'BEZIER')


def _negative(sc):
    # Let the camera see the full dynamic range of the point. The faint warm
    # diffusion in the emulsion is limited independently of its white core.
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = 0.
    filmlook.motion_blur(sc, .5)
    filmlook.grade(sc, saturation=1., look='AgX - Medium High Contrast')
    tree = sc.node_tree
    output = next(n for n in tree.nodes if n.type == 'COMPOSITE')
    source = output.inputs[0].links[0].from_socket
    # A little emulsion base in the deepest part of the toe.
    lift = tree.nodes.new('CompositorNodeMixRGB')
    lift.name = lift.label = 'LOOK_Print black'
    lift.blend_type = 'ADD'
    lift.location = (output.location.x, -120)
    lift.inputs[0].default_value = 1.
    base.hkey(lift.inputs[2], 'default_value',
              [(h, (.965*k, k, 1.055*k, 1.)) for h,k in
               ((1,.0015),(224,.0015),(225,.0091),(420,.0091),(421,.0015),(615,.0015))])
    tree.links.new(source, lift.inputs[1])
    glint = tree.nodes.new('CompositorNodeGlare')
    glint.name = glint.label = 'LOOK_Forward scatter'
    glint.glare_type = 'FOG_GLOW'
    glint.quality = 'HIGH'
    glint.location = (output.location.x+220, -120)
    for name, value in (('Threshold',7.),('Smoothness',.45),('Clamp',True),
                        ('Maximum',920.),('Size',.58),('Strength',.28),
                        ('Tint',(1.,.915,.80,1.))):
        glint.inputs[name].default_value = value
    tree.links.new(lift.outputs[0], glint.inputs[0])
    tree.links.new(glint.outputs[0], output.inputs[0])
    output.location.x += 440
    filmlook.lens(sc, grain=.030, grain_size=1.43, chroma=.24, halation=.32,
                  softness=0., chromatic=.0022, distortion=-.0012, vignette=.17)
    glow = tree.nodes['FILM_lens_halation']
    glow.quality = 'HIGH'
    for name, value in (('Threshold',2.65),('Smoothness',.5),('Clamp',True),
                        ('Maximum',250.),('Size',.51),('Tint',(1.,.52,.31,1.))):
        glow.inputs[name].default_value = value
    sc.render.compositor_device = 'CPU'


def _paths(sc):
    c = sc.cycles
    c.use_light_tree = False
    c.max_bounces = 5
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 4
    c.transparent_max_bounces = max(c.transparent_max_bounces, 16)
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct = 0.
    c.sample_clamp_indirect = 6.
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .027
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'


def apply():
    sc = bpy.context.scene
    base.EXPOSURE['S5'] = -.80
    _sky(sc)
    _lights(sc)
    _reflections(sc)
    _balance()
    _paths(sc)
    _negative(sc)
