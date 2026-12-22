"""The First Weighing | November dawn. Common lighting for all cameras, in metres."""
import math
import random
import re

import bpy
from mathutils import Vector

import base
import filmlook


def _sky(scene):
    """Low steel cloud over the basin. Texture coordinates are world-space directions."""
    w = scene.world = bpy.data.worlds.new("LOOK_Harbour dawn")
    w.use_nodes = True
    w.cycles.sampling_method = 'MANUAL'
    w.cycles.sample_map_resolution = 512
    nt = w.node_tree
    nt.nodes.clear()

    def node(kind, label, x, y):
        n = nt.nodes.new('ShaderNode' + kind)
        n.name = n.label = label
        n.location = x, y
        return n

    def plug(src, dest):
        if isinstance(src, bpy.types.NodeSocket):
            nt.links.new(src, dest)
        else:
            dest.default_value = src

    def ramp(title, x, y, fac, points):
        n = node('ValToRGB', title, x, y)
        plug(fac, n.inputs[0])
        c = n.color_ramp
        c.interpolation = 'EASE'
        c.elements.remove(c.elements[1])
        for i, (p, color) in enumerate(points):
            e = c.elements.new(p) if i else c.elements[0]
            e.position = p
            e.color = (*color, 1)
        return n.outputs[0]

    def mix(title, x, y, mode, f, a, b):
        n = node('MixRGB', title, x, y)
        n.blend_type = mode
        for v, s in zip((f, a, b), n.inputs):
            plug(v, s)
        return n.outputs[0]

    def vec(title, x, y, op, a, b):
        n = node('VectorMath', title, x, y)
        n.operation = op
        plug(a, n.inputs[0])
        plug(b, n.inputs[1])
        return n.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

    direction = node('TexCoord', 'Compass', -1500, 500).outputs['Generated']
    sep = node('SeparateXYZ', 'Altitude', -1260, 800)
    plug(direction, sep.inputs[0])
    z = sep.outputs['Z']
    glow = vec('East by north', -1230, 520, 'DOT_PRODUCT', direction, (.75, .65, .10))
    slope = ramp('West to east', -960, 530, glow, [
        (0., (.36,.48,.67)), (.742, (.42,.61,.89)), (1., (1.57,1.225,1.036))])
    sky = ramp('Twilight', -960, 840, z, [
        (0., (.82,.82,1.04)), (.155, (1.64,.954,.685)), (.195, (.83,.537,.63)),
        (.265, (.109,.244,.511)), (.39, (.041,.099,.282)), (.68, (.105,.215,.52)), (1., (.075,.148,.33))])
    sky = mix('Pearl', -580, 800, 'MULTIPLY', 1, sky, slope)

    # Project a horizontal sheet onto the hemisphere. Near the horizon the
    # relief compresses into thin streaks and disappears in the sea air.
    alt = node('Math', 'Cloud floor', -1250, 145)
    alt.operation = 'MAXIMUM'
    plug(z, alt.inputs[0])
    alt.inputs[1].default_value = .084
    sheet = vec('Looking through cloud', -1020, 145, 'DIVIDE', direction, alt.outputs[0])
    sheet = vec('Scud', -810, 145, 'MULTIPLY', sheet, (1.04, 1.82, 1.))
    drift = node('VectorMath', 'Onshore wind', -600, 145)
    drift.operation = 'ADD'
    plug(sheet, drift.inputs[0])
    for frame, u in ((1,0.), (120,.048)):
        drift.inputs[1].default_value = (2.43 + u, -7.02 - .48*u, .88)
        drift.inputs[1].keyframe_insert('default_value', frame=frame)
    for f in nt.animation_data.action.fcurves:
        for k in f.keyframe_points:
            k.interpolation = 'LINEAR'
    n = node('TexNoise', 'Stratus', -380, 145)
    plug(drift.outputs[0], n.inputs[0])
    n.inputs['Scale'].default_value = .96
    n.inputs['Detail'].default_value = 7.
    n.inputs['Roughness'].default_value = .57
    n.inputs['Distortion'].default_value = .29
    cloud = ramp('Underbellies and edges', -140, 145, n.outputs[0], [
        (.24, (.115,.19,.27)), (.432, (.26,.38,.53)), (.515, (.63,.74,.87)),
        (.555, (1.24,1.151,1.11)), (.668, (.90,.95,1.01))])
    veil = ramp('Cloud base', -130, 490, z, [
        (.09,(0,)*3), (.177,(.83,)*3), (.31,(.98,)*3), (.6,(.48,)*3)])
    sky = mix('Rain passing', 230, 800, 'MULTIPLY', veil, sky, cloud)
    # A thin lower bank, catching first light from below.
    n = node('TexNoise', 'Trailing edge', -380, -310)
    plug(drift.outputs[0], n.inputs[0])
    n.inputs['Scale'].default_value = 1.85
    n.inputs['Detail'].default_value = 7.
    n.inputs['Roughness'].default_value = .59
    n.inputs['Distortion'].default_value = .23
    ribs = ramp('Rain cloud', -145, -310, n.outputs[0], [
        (.36, (.122,.18,.265)), (.46,(.373,.498,.689)), (.521,(1.15,1.011,.967)),
        (.583,(.953,.98,1.02))])
    under = ramp('Low streaks', 210, -240, z, [
        (.105,(0,)*3), (.19,(.61,)*3), (.305,(.11,)*3), (.5,(0,)*3)])
    sky = mix('Blue shadow', 605, 480, 'MULTIPLY', under, sky, ribs)
    ambient = ramp('Waterline to zenith', 230, 450, z, [
        (0., (.028,.05,.09)), (.11,(1,1,1)), (1., (1,1,1))])
    sky = mix('Below horizon', 865, 785, 'MULTIPLY', 1., sky, ambient)
    bg = node('Background', 'November', 1065, 780)
    plug(sky, bg.inputs[0])
    bg.inputs[1].default_value = 1.
    plug(bg.outputs[0], node('OutputWorld', 'Sky', 1300, 780).inputs[0])


def _area(scene, tag, position, target, size, color, watts):
    """Broad opening or reflecting surface, normal aimed at the spill."""
    ld = bpy.data.lights.new("LOOK_" + tag, 'AREA')
    ld.shape = 'ELLIPSE'
    ld.size, ld.size_y = size
    ld.color, ld.energy = color, watts
    ld.cycles.max_bounces = 1 if watts < 5 else 2
    ob = bpy.data.objects.new(ld.name, ld)
    scene.collection.objects.link(ob)
    ob.location = position
    ob.rotation_euler = (Vector(target)-Vector(position)).to_track_quat('-Z','Y').to_euler()
    return ob


def _seed(text):
    # Independent sequences so a new fixture cannot change the rest of the street.
    return random.Random('November 1976/' + text)


def _filament(k):
    # Warm stock under a mixed-light white balance.
    t = (k-2700)/300.
    return (1., .493 + .079*t, .203 + .084*t)


def _fixture(region, name, pos=None, kind=None):
    """Return linear hue and relative power for both halves of a practical.
    Glass and source share a seed. Spatial matching also works on stand-ins.
    """
    tube = ('tube' in name or 'fluo' in name or (region=='rig' and kind=='AREA'))
    i = None
    if region == 'rig':
        pts = base.TUBES if tube else base.BULBS
        if pos is not None:
            dist, j = min(((pos-Vector(p)).length,j) for j,p in enumerate(pts))
            if dist < .55:
                i = j
        if i is None:
            m = re.search(r'(tube|bulb|pendant|fluoro)[_ .-]*(\d+)', name)
            if m:
                i = int(m.group(2))
    key = (('tube' if tube else 'pearl')+str(i)) if i is not None else name
    rng = _seed(region+key)
    level = rng.uniform(.667,1.333)
    dk = rng.uniform(-300,300)
    if tube:
        # A pair in a yellowing case, one greenish starter, one old pink phosphor.
        palette = {0:((.754,1.,.541),.78), 1:((.47,1.,.84),.65),
                   2:((1.,.542,.647),.43), 3:((.67,.78,1.),.62)}
        (r,g,b), trim = palette.get(i, ((.70,1.,.774), .76))
        return (min(1.,r-dk*.00014),g,min(1.,b+dk*.00017)), trim*level
    if region == 'rig':
        # Nominal lamp types and trims, then the fixed spread for the actual
        # piece of glass. A new lamp elsewhere cannot reshuffle this set.
        kelvin, trim = {0:(2710,.92), 1:(3050,.47), 2:(2500,.87),
                        5:(2900,.53), 8:(2550,.46)}.get(i, (2700,.79))
        return _filament(kelvin+dk), trim*level
    if region == 'bank':
        return _filament(2560+dk), .68*level
    if region == 'fleet':
        if 'rail' in name or 'deck' in name:
            return _filament(3160+dk), 1.42*level
        return _filament(2630+dk), .90*level
    if region == 'life':
        return (.98,1.,.834), 1.
    if 'tv' in name or 'blue' in name:
        return (.385,.597,1.), level
    return _filament(2840 + dk), level


def _reflector(scene, bulb):
    # The bell of the swinging enamel shade sends part of the light back down
    # into the middle of the fish display. Share the actual animated fitting.
    ld = bpy.data.lights.new('LOOK_Enamel return', 'SPOT')
    ld.energy = 42.
    ld.color = (1.,.807,.61)
    ld.shadow_soft_size = .108
    ld.spot_size = math.radians(82.)
    ld.spot_blend = .92
    ld.cycles.max_bounces = 2
    ob = bpy.data.objects.new(ld.name,ld)
    scene.collection.objects.link(ob)
    ob.parent = bulb
    ob.location = (0.,0.,-.024)
    ob.rotation_euler[0] = -.102


def _lamps(scene):
    bpy.context.view_layer.update()
    seen = set()
    hero = west = None
    for ob in scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in seen:
            continue
        ld = ob.data
        seen.add(ld)
        region, name = ob.name.lower().split('_lamp_',1)
        c, gain = _fixture(region, name, ob.matrix_world.translation, ld.type)
        if region == 'fleet' and name.startswith(('port','starboard','nav','red','green')):
            c = tuple(ld.color)
        elif region not in {'rig','bank','fleet','life'}:
            # Keep coloured running lights, neon, etc. in the builder's family.
            c = tuple(.83*x+.17*y for x,y in zip(ld.color,c))
        ld.color = c
        # The starter animates energy. Exposure is a separate, multiplicative trim.
        ld.exposure += math.log2(gain)
        ld.cycles.max_bounces = 3 if region == 'rig' else 2
        if ld.type == 'POINT' and region == 'rig':
            pos = ob.matrix_world.translation
            if (pos - Vector(base.BULBS[0])).length < .51:
                hero = ob
            if (pos - Vector(base.BULBS[5])).length < .51:
                west = ob
            ld.shadow_soft_size = .049
        if ld.type=='POINT' and not ld.use_nodes and region in {'rig','fleet','bank'}:
            # Finite luminous surface inside each fitting. Keep the enamel and
            # brass legible close to the lamp, still inverse square at the table.
            ld.use_nodes = True
            nt = ld.node_tree
            fall = nt.nodes.new('ShaderNodeLightFalloff')
            fall.location = (-480,180)
            fall.inputs['Strength'].default_value = 1.
            fall.inputs['Smooth'].default_value = dict(rig=.123,bank=.152,fleet=.275)[region]
            nt.links.new(fall.outputs['Quadratic'],nt.nodes['Emission'].inputs['Strength'])

    if hero:
        _reflector(scene, hero)
        # The bright strip of wet ice sends a broken reflection down into
        # the puddle. Its centre follows part of the projected lamp travel.
        ice = _area(scene, 'Ice tray return', (-.105,-.529,.92), (.32,-2.25,.07),
                    (1.16,.082), (1.,.584,.282), .84)
        slide = ice.constraints.new('COPY_LOCATION')
        slide.name = 'LOOK_Wandering reflection'
        slide.target = hero
        slide.use_y = slide.use_z = False
        slide.influence = .57
    if west:
        # The second reflector goes with its shade through the gusts.
        other = _area(scene, 'Hatch on silver', (-3.76,-1.86,2.378), (-.07,-.22,.89),
                      (.41,.154), (1.,.57,.289), 24)
        other.parent = west
        other.location = (0.,0.,-.082)


def _trim(region, name, color, linked):
    """Return a linear RGB multiplier. Leave navigation colours and steam intact."""
    rng = _seed(region + ':glass:' + name)
    rgb = None
    gain = 1.
    if 'block_' in name:
        gain = {'bank':.36,'town':.27,'fleet':.87,'rig':1.15}.get(region,1.)
    elif region == 'rig':
        c, ratio = _fixture(region, name)
        if 'coil' in name or 'filament' in name:
            rgb, gain = (1.,.55,.146), .84
        elif 'tube' in name or 'fluor' in name:
            gain = (.41+.19*ratio)*rng.uniform(.88,1.08)
            rgb = c
        else:
            rgb = c
            gain = (.8+.60*ratio)*rng.uniform(.91,1.09)
    elif region == 'bank':
        if color[0] > color[1] > color[2]:
            rgb = _filament(rng.uniform(2250,2820))
            gain = .89
        else:
            gain = 1.04
    elif region == 'fleet':
        if name.startswith(('port','starboard','nav','red','green')):
            gain = rng.uniform(.68,.89)
        elif name == 'lamp':
            # The wheelhouse has a practical inside its lit glass as well.
            rgb, gain = _filament(2610), .51
        elif color[0] > color[1] > color[2]:
            rgb = _filament(rng.uniform(2310,2810))
            gain = .76 if 'saltglass' in name else .92
    elif region == 'town':
        gain = rng.uniform(.70,1.22)
        if 'tv' in name:
            rgb = (.247,.463,1.)
        elif 'street' in name:
            rgb, gain = (1.,.34,.046),.76
        elif 'milk' in name:
            rgb = (.624,1.,.816)
    elif region != 'life':
        gain = rng.uniform(.78,1.19)
    if rgb is None:
        return (gain,)*3
    if linked:
        # Nominal centre of a fluorescent tube / pearl, before the builder's
        # dirt ramp. Leave the variation across the glass.
        color = (1.,1.,1.) if 'tube' in name else (1.,.548,.238)
    return tuple(gain*x / max(.03,y) for x,y in zip(rgb,color))


def _envelopes():
    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.use_nodes or not mat.users:
            continue
        region, name = mat.name.lower().split('_emit_',1)
        mat.cycles.emission_sampling = 'NONE'
        nt = mat.node_tree
        for n in list(nt.nodes):
            if n.type not in {'BSDF_PRINCIPLED','EMISSION'}:
                continue
            a,b = ('Emission Color','Emission Strength') if n.type=='BSDF_PRINCIPLED' else ('Color','Strength')
            tint, power = n.inputs[a], n.inputs[b]
            if not power.is_linked and not power.default_value:
                continue
            gain = _trim(region, name, tint.default_value[:3], tint.is_linked)
            if gain == (1.,)*3:
                continue
            # Keep the starter curve on the original strength socket. Where
            # colour is textured, trim the emitted branch only, after the ramp.
            if tint.is_linked:
                source = tint.links[0].from_socket
                trim = nt.nodes.new('ShaderNodeMixRGB')
                trim.label = 'LOOK_Colour of glass'
                trim.location = n.location.x - 198, n.location.y - 640
                trim.blend_type = 'MULTIPLY'
                trim.inputs[0].default_value = 1.
                trim.inputs[2].default_value = (*gain,1.)
                nt.links.new(source,trim.inputs[1])
                nt.links.new(trim.outputs[0],tint)
            else:
                tint.default_value = (*(x*y for x,y in zip(tint.default_value,gain)),1.)


def _air(scene):
    """The long sight line across the water, integrated by distance, with antialiased edges."""
    scene.view_layers[0].use_pass_mist = True
    m = scene.world.mist_settings
    m.start, m.depth, m.falloff = 4.25, 96., 'LINEAR'
    scene.render.compositor_device = 'CPU'
    scene.use_nodes = True
    nt = scene.node_tree
    rl = next(n for n in nt.nodes if n.type == 'R_LAYERS')
    out = next(n for n in nt.nodes if n.type == 'COMPOSITE')
    rl.location = (-880,80)
    d = nt.nodes.new('CompositorNodeMath')
    d.name = d.label = 'LOOK_Sea fret'
    d.operation = 'MULTIPLY'
    d.inputs[1].default_value = .365
    d.location = (-590, -290)
    nt.links.new(rl.outputs['Mist'], d.inputs[0])
    n = nt.nodes.new('CompositorNodeMixRGB')
    n.name = n.label = 'LOOK_Across the basin'
    n.location = (-320, 40)
    n.inputs[2].default_value = (.156,.218,.322,1.)
    nt.links.new(d.outputs[0], n.inputs[0])
    nt.links.new(rl.outputs['Image'], n.inputs[1])
    nt.links.new(n.outputs[0], out.inputs[0])


def _print(scene):
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = -.02
    scene.view_settings.gamma = 1.152
    scene.view_settings.look = 'AgX - High Contrast'
    filmlook.motion_blur(scene, shutter=.40)
    _air(scene)
    # Low energy forward scatter in the damp air, confined to bright practicals.
    nt = scene.node_tree
    out = next(n for n in nt.nodes if n.type=='COMPOSITE')
    glare = nt.nodes.new('CompositorNodeGlare')
    glare.location = (-70,40)
    out.location = (150,40)
    glare.glare_type = 'FOG_GLOW'
    glare.name = glare.label = "LOOK_Damp glass"
    glare.quality = 'HIGH'
    for name, val in [('Threshold',1.34),('Smoothness',.45),('Size',.70),('Strength',.37)]:
        glare.inputs[name].default_value = val
    nt.links.new(out.inputs[0].links[0].from_socket, glare.inputs[0])
    nt.links.new(glare.outputs[0], out.inputs[0])
    filmlook.grade(scene, saturation=.958, look=scene.view_settings.look)
    filmlook.lens(scene, grain=.024, grain_size=1.24, chroma=.28, halation=.24,
                  chromatic=.0024, distortion=-.004, vignette=.273)


def apply():
    scene = bpy.context.scene
    c = scene.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 3
    c.transmission_bounces, c.transparent_max_bounces = 6, 14
    c.volume_bounces = 0
    c.blur_glossy = .65
    c.filter_width = 1.32
    c.sample_clamp_direct, c.sample_clamp_indirect = 38., 5.
    # Keep the scheduler's sampling budget, using only the quality preset's path,
    # denoising and adaptive sampling settings.
    budget = c.samples
    try:
        filmlook.quality(scene, 'wide')
    finally:
        c.samples = budget
    _sky(scene)
    _area(scene, 'Break in cloud', (6.94,3.24,4.41), (-.12,-1.24,.93),
          (4.93,.88), (.288,.53,1.), 1010)
    _area(scene, 'Silver on the tide', (5.24,-3.95,1.82), (-.36,.08,.85),
          (5.12,2.84), (.39,.59,1.), 111)
    horizon = _area(scene, 'Sea horizon', (2.875,-2.95,1.40), (-.1,-.38,.99),
                    (1.21,.139), (.462,.747,1.), 16.)
    horizon.data.spread = math.radians(105)
    _area(scene, 'Harbour mouth', (8.9,-2.34,5.48), (8.1,9.4,.7),
          (12.4,4.35), (.39,.575,1.), 641)
    _area(scene, 'Reflected sky on iron', (3.6,-.58,1.89), (-3,.74,4.33),
          (7.74,1.22), (.414,.61,1.), 106)
    _area(scene, 'Light off the flags', (.717,-1.66,.086), (-.1,.07,.45),
          (2.10,.83), (1.,.796,.613), 8.75)
    _lamps(scene)
    _envelopes()
    _print(scene)
