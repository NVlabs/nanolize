"""F • Totality. One negative and one set of lights, also for the spare UT take."""
import bpy
import math
import random
from mathutils import Vector
import filmlook

# All colours here are linear RGB. The ΔEV controls on lights leave any
# animated wattages and their original curves intact.
EXPOSURE = .462
ICE = (.49, .765, 1.)
PEARL = (.835, .98, 1.)
BLUE = (.34, .535, 1.)
SLATE = (.52, .59, .85)
BRASS = (1., .481, .196)
COPPER = (1., .386, .146)
RIM = (.495, .88, .932)
NEGATIVE = 'AgX - Medium High Contrast'


def _environment(sc):
    # Shared middle-of-totality horizon is photographed through the narrow
    # panes. Diffuse sky at 17 km and the tiny part the roof optics accept.
    w = sc.world = bpy.data.worlds.new('LOOK_Umbra')
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (.042, .060, .103, 1.)
    bg.inputs[1].default_value = 1.1
    for ob in list(bpy.data.objects):
        if ob.type == 'LIGHT' and ob.name.startswith('BASE_LAMP_'):
            bpy.data.objects.remove(ob, do_unlink=True)
    m = bpy.data.materials.get('Air.rim')
    if m and m.use_nodes:
        v = m.node_tree.nodes.get('Gain')
        if v:
            v.outputs[0].default_value = 2.44
    m = bpy.data.materials.get('BASE_EMIT_Zenith')
    if not m or not m.use_nodes:
        return
    nt = m.node_tree
    bs = nt.nodes.get('Principled BSDF')
    if not bs:
        return
    # Gentle falloff across the diffusion over the ports. It must have
    # neither a centre nor a limb, even looking into the steering flat.
    tex = nt.nodes.new('ShaderNodeTexCoord')
    tex.location = (-900, -520)
    proj = nt.nodes.new('ShaderNodeVectorMath')
    proj.operation = 'DOT_PRODUCT'
    proj.inputs[1].default_value = (.42, .58, 0.)
    proj.location = (-700, -520)
    nt.links.new(tex.outputs['Generated'], proj.inputs[0])
    grad = nt.nodes.new('ShaderNodeValToRGB')
    grad.location = (-470, -520)
    g = grad.color_ramp
    g.elements[0].position = .423
    g.elements[0].color = (.046, .081, .141, 1.)
    g.elements[1].position = .651
    g.elements[1].color = (.96, 1., .94, 1.)
    g.elements.new(.543).color = (.215, .427, .597, 1.)
    nt.links.new(proj.outputs['Value'], grad.inputs[0])
    nt.links.new(grad.outputs[0], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 3.3
    m.cycles.emission_sampling = 'NONE'


def _age(name):
    # Stable under any change to the collection order or number of lamps.
    rng = random.Random('376/'+name)
    return rng.uniform(-300, 300), rng.uniform(.68, 1.32)


def _bulb(temp):
    d = temp - 2400
    return (1., .323 + .000204*d, .069 + .000135*d)


def _practicals(sc):
    """Find the current build's practicals and trim the whole envelope in stops."""
    treated = set()
    for ob in sc.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in treated:
            continue
        region, tag = ob.name.upper().split('_LAMP_', 1)
        dk, gain = _age(ob.name)
        # Match the meter glass to its filament. Allow for different
        # amounts of transmission and the two unequal spill patterns.
        if region == 'TAPE' and tag in ('DIAL_1','DIAL_2'):
            dk = _age('TAPE_EMIT_Scale' + ('A' if tag=='DIAL_1' else 'B'))[0]
        elif region == 'PANEL' and tag == 'METER':
            dk = _age('PANEL_EMIT_Dial')[0]
        d = ob.data
        treated.add(d)
        if region == 'LIFE':
            # All three parts of one optical return. Keep the native light
            # temperature, aperture nodes and the shape of every power curve.
            d.exposure += .96 if 'FINGER' in tag else 1.80 if 'GLINT' in tag else .36
            if 'FINGER' in tag:
                # Keep a little more blue here. Warm skin otherwise eats
                # the cool edge before it passes onto the aluminium.
                d.color = (d.color.r*.566, d.color.g*1.06, min(d.color.b*1.276, 1.))
            continue
        # The following values already include filtration and temperature.
        # Leave the colour controls intact on other crews' new light types.
        if region in ('UT', 'TAPE', 'PANEL', 'ALAMOS'):
            d.use_temperature = False
            d.cycles.max_bounces = 1
        if tag.startswith(('RED', 'PIN', 'RECORD', 'PILOT')):
            d.color = (1., .024, .008)
            gain *= .78
        elif region == 'UT' or 'CLOCK' in tag:
            d.color = _bulb(2100+dk*.4)
            gain *= .62
        elif 'RETURN' in tag or 'SKY' in tag or 'OPTIC' in tag:
            d.color = (.535, .733 + dk*.00022, .966)
            gain *= 1.1
        elif region == 'ALAMOS' or 'CRT' in tag:
            d.color = (.52, .908, .674+dk*.00044)
            gain *= .65
        elif region == 'PANEL':
            d.color = _bulb(2400+dk)
            gain *= .68
        elif region == 'TAPE':
            if d.color[2] > d.color[0]*.57:
                gain *= 1.1
                d.color = (.535, .733 + dk*.00022, .966)
            else:
                d.color = _bulb(2400+dk)
                gain *= .86
        else:
            if d.use_temperature:
                d.temperature = max(1000, d.temperature + dk)
            elif max(d.color)-min(d.color) < .10:
                d.color = (.75+dk*.00025, .897, 1.)
            else:
                d.color = (d.color.r, d.color.g*(1.+dk*.00019), d.color.b*(1.+dk*.0005))
            gain *= .8
        d.exposure += math.log2(gain)

    for m in bpy.data.materials:
        if not m.use_nodes or '_EMIT_' not in m.name:
            continue
        region, tag = m.name.upper().split('_EMIT_', 1)
        if region in ('BASE','LIFE'):
            continue
        dk, gain = _age(m.name)
        # Each tiny pilot, filament or segment can glow and reflect without
        # being put in the light tree alongside its matched area light.
        if region in ('UT','TAPE','PANEL','ALAMOS'):
            m.cycles.emission_sampling = 'NONE'
        for node in list(m.node_tree.nodes):
            if node.type == 'EMISSION':
                colour = node.inputs['Color']
            elif node.type == 'BSDF_PRINCIPLED':
                colour = node.inputs['Emission Color']
            else:
                continue
            if region == 'UT':
                # Same bank on both clocks. Scale the colour, never the
                # keyed switching socket. Shared grouping differs on H.
                colour.default_value = (.83, .285, .036, 1.)
                continue
            if region == 'TAPE' and (tag.startswith(('RED','PIN','TX','RECORD','LENS','GARNET','FILAMENT'))
                    or (not colour.is_linked and colour.default_value[1] < .08*colour.default_value[0])):
                mult = (1., .67, .48)
                scale = .94*gain
            elif region in ('TAPE','PANEL'):
                mult = (1., .93 + dk*.00031, .795 + dk*.0006)
                scale = (1.06 if region=='TAPE' else 1.09)*gain
            elif region == 'ALAMOS' and any(t in tag for t in ('FRINGE','CRT','DISPLAY')):
                mult, scale = (.671, 1., .877), 2.87*gain
            else:
                mult, scale = (1., .97+dk*.00015, 1.), .92*gain
            # This works for procedurally mottled and animated emission too.
            tint = tuple(scale*x for x in mult)+(1.,)
            if colour.is_linked:
                tree = m.node_tree
                src = colour.links[0].from_socket
                f = tree.nodes.new('ShaderNodeMixRGB')
                f.name = 'LOOK_Practical'
                f.location = (node.location.x-205, node.location.y-245)
                f.blend_type = 'MULTIPLY'
                f.inputs[0].default_value = 1.
                f.inputs[2].default_value = tint
                tree.links.new(src, f.inputs[1])
                tree.links.new(f.outputs[0], colour)
            else:
                colour.default_value = tuple(a*b for a,b in zip(colour.default_value, tint))


def _lights(sc):
    rig = bpy.data.collections.new('LOOK_Flight376')
    sc.collection.children.link(rig)

    def area(name, pos, at, watts, w, h, rgb, cone=140, *, gloss=True,
             bounces=1, rect=False, roll=0., window=False):
        d = bpy.data.lights.new('LOOK_'+name, 'AREA')
        o = bpy.data.objects.new(d.name, d)
        rig.objects.link(o)
        d.shape = 'RECTANGLE' if rect else 'ELLIPSE'
        d.size, d.size_y = w, h
        d.spread = math.radians(cone)
        o.location = pos
        o.rotation_euler = (Vector(at)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        if roll:
            o.rotation_euler.rotate_axis('Z', math.radians(roll))
        if window:
            dk, gain = _age(name)
            rgb = (rgb[0]+dk*.00018, rgb[1]+dk*.00012, rgb[2])
            watts *= gain
        d.energy, d.color = watts, rgb
        d.cycles.max_bounces = bounces
        o.visible_glossy = gloss
        return o

    # Port side. Longitudinal gaps are intentional, as in the window plugs.
    # The sharpest glints are the thinnest part of the horizon.
    area('Far_panes', (27.7,-1.162,.363), (27.94,.25,.31), 1.52, 2.16,.18, SLATE, 135, window=True)
    area('Drape_edge', (29.39,-1.194,.365), (30.44,-.896,.23), .53, .19,.16, RIM, 89, window=True)
    area('Return_at_Aberdeen', (30.949,-1.17,.33), (30.37,-.63,.22), .154, .17,.23, ICE, 122, window=True)
    area('Cuff', (31.5,-1.19,.333), (32.47,-.658,.085), .663, .17,.19, (.295,.595,1.), 46, window=True)
    area('Panes_inboard', (32.55,-1.192,.35), (33.079,-.325,.4), .404, .165,.20, ICE, 70, window=True, gloss=False)
    area('Pearl_edge', (32.056,-1.207,.374), (32.75,-.298,.492), .637, .23,.063, RIM, 74, window=True, gloss=False)
    area('Aft_window', (34.13,-1.21,.349), (33.179,-.394,.287), .391, .212,.164, (.711,.633,1.), 70, window=True,bounces=3)
    area('Side_bounce', (33.325,-1.087,.624), (33.01,-.398,.032), .41, 1.32,.41, SLATE, 132, gloss=False,bounces=3)
    area('Aisle', (31.193,.96,.344), (32.364,-.779,.238), 2.08, 1.42,.163, (.495,.734,.79), 101, window=True)

    # The first rack. Quartz light caught under the tracking head and
    # returned inside the cloudy guard. Shield the clock from the glass.
    area('Quartz', (32.995,.015,1.228), (32.944,-.189,.764), .36,.135,.118, PEARL, 83,gloss=False)
    area('Cryostat', (32.635,-.292,.593), (32.808,-.139,.352), .126,.028,.174, PEARL, 118)
    area('Carriage', (32.982,-.32,.66), (33.092,-.243,.362), .192,.146,.042, RIM, 82)
    area('Coil_backscatter', (33.249,-.405,.522), (33.161,-.265,.352), .022,.055,.034, BRASS, 124)
    area('Meter_skirt', (33.289,-.432,.506), (33.33,-.375,.377), .062,.097,.042, COPPER, 116,gloss=False)
    # The watch dial sits two refractions behind the front crystal. Allow
    # three bounces on the five windows and returns that can reach it.
    area('Watch', (33.306,-1.191,.356), (32.859,-.569,-.148), .069,.173,.053, (.676,.878,1.), 42, roll=-16, window=True,bounces=3)
    area('Paper_return', (33.137,-.408,.049), (32.925,-.506,-.152), .028,.091,.042, (1.,.668,.399), 79)
    area('Paper', (33.721,-1.025,.287), (33.091,-.433,-.141), .036,.27,.17, RIM, 57,gloss=False,bounces=3)
    # Narrow returns from plated trim under the cabinet, off the axis of
    # the moving blade. Pick up tendons, the milled edge and the moving nib.
    area('Knuckle', (32.701,-.405,.008), (32.907,-.525,-.123), .135,.077,.042, (.242,.69,1.), 54,roll=-31,bounces=3)
    area('Knurl', (33.083,-.403,-.081), (32.991,-.448,-.146), .0049,.034,.012, (1.,.576,.296), 39,roll=43)
    area('Nib', (33.328,-.551,.021), (33.139,-.414,-.158), .0091,.068,.031, (1.,.747,.551), 28,roll=39)
    area('Deck_bounce', (32.822,-.785,-.638), (33.123,-.306,-.315), .098,.76,.25, (.578,.612,.855), 126,gloss=False)

    # The rear return cannot compete with LIFE's travelling reflection.
    # A broad, off-axis glimmer of the same sky on the brushed flanges.
    area('Lip', (32.494,-.429,-.327), (32.93,-.35,-.453), .015,.091,.036, (.57,.82,1.), 27,roll=23)
    area('Slot_return', (33.078,.08,-.284), (32.956,-.197,-.404), .029,.369,.071, (.366,.677,1.), 88,rect=True,roll=-5)
    area('Slot_bounce', (32.727,-.109,-.286), (33.102,-.154,-.398), .086,.195,.084, (.708,.947,.939), 104)
    area('VU_bounce', (33.176,-.314,-.344), (33.033,-.191,-.405), .016,.126,.033, BRASS, 103)
    area('Meter_echo', (33.031,-.331,-.296), (32.872,-.304,-.377), .009,.077,.014, BRASS, 74, roll=10)
    area('Keys', (32.771,-.413,-.28), (32.951,-.336,-.39), .023,.109,.042, (.62,.72,1.), 59, roll=-24)

    # Starboard reverse. The diffused clover is reflected in the flat.
    # No visible softbox should appear there, even at the ends of the move.
    area('Clover', (35.496,0,1.279), (35.533,.039,.77), .74,.24,.255, PEARL, 97,gloss=False)
    area('Pupil_return', (35.341,.12,1.008), (35.51,0,1.365), 1.12,.122,.051, (.522,.846,.995), 54,gloss=False)
    area('Cell', (34.704,1.174,.384), (35.533,-.024,.813), .74,.18,.228, (.545,.752,1.), 73,window=True)
    area('Vessel', (36.78,1.176,.292), (35.592,.118,.39), 1.26,.24,.163, (1.,.522,.311), 64,window=True)
    area('Vessel_rim', (35.458,-.665,.77), (35.605,.1,.481), .79,.095,.069, RIM, 85)
    area('Port_reveal', (34.648,-1.147,.372), (35.624,.162,.824), .79,.218,.139, BLUE, 65,window=True)
    area('Paris_bounce', (34.956,.245,1.02), (35.68,.245,.45), .42,.54,.28, SLATE, 111,gloss=False)
    area('Cell_rim', (35.745,-.366,1.157), (35.619,.108,.84), .208,.124,.045, PEARL, 53,roll=-20)
    area('Petal_edge', (35.603,-.106,1.177), (35.429,.016,1.367), .276,.122,.063, (.95,.854,.711), 65,gloss=False)

    area('Vernier', (35.271,.344,1.053), (35.689,.22,.86), .045,.156,.027, (.742,.881,1.), 29,roll=-22)

    area('Motor_rim', (35.638,.017,1.089), (35.325,-.16,.86), .071,.132,.023, (.682,.806,1.), 31,roll=12)
    # Long camera hung in a crosslight. Warm lower rim from the copper
    # horizon, very cold line on black, weak reflection off the flight racks.
    area('IAP_port', (37.874,-1.203,.372), (38.112,-.072,.225), .593,.187,.207, ICE, 78,window=True)
    area('IAP_forward', (36.823,-1.197,.35), (37.922,.03,.056), .944,.165,.226, SLATE, 60,window=True)
    area('IAP_horizon', (38.682,-1.021,.254), (37.986,-.047,.167), .582,.35,.048, (1.,.554,.28), 71)
    area('IAP_barrel', (38.595,.352,1.034), (37.883,.046,.448), 2.94,.341,.113, RIM, 74,roll=62)
    area('Silica', (37.966,-.167,1.17), (38.04,-.098,.141), .78,.138,.102, ICE, 60,gloss=False)
    area('IAP_gate', (38.249,-.591,.677), (38.016,-.097,.13), .288,.17,.065, RIM, 56,roll=32)
    area('IAP_index', (37.689,-.775,.192), (38.044,-.009,.136), .138,.09,.041, (.681,.935,1.), 16,roll=28)
    area('IAP_reflex', (38.23,-.483,.239), (38.157,-.052,.116), .055,.068,.028, (1.,.682,.391), 24,roll=-25)
    area('IAP_pads', (37.659,-.483,.794), (38.069,.035,1.069), .315,.169,.105, RIM, 65)
    area('IAP_bounce', (37.357,.242,.64), (37.98,-.091,.247), 2.45,.82,.36, BLUE, 110)
    area('IAP_rack', (37.677,-.541,.612), (38.52,.626,.257), .449,.612,.39, (.596,.637,.747), 94,gloss=False)
    area('Seat_return', (38.689,-1.162,.27), (39.323,.686,.378), .727,.147,.179, (.483,.722,.812), 52,window=True)
    area('Latch', (37.671,-.171,.666), (37.932,.007,.356), .061,.125,.037, (.962,.576,.319), 38,roll=40)
    area('IAP_lip', (38.33,.217,.583), (38.031,.071,.354), .386,.178,.046, (1.,.545,.3), 42,roll=-28)
    area('Last_station', (41.475,0,1.199), (41.323,-.212,.704), .831,.129,.123, ICE, 106,gloss=False)
    area('Hood', (40.512,-1.197,.373), (41.348,-.258,.456), .577,.18,.197, (.438,.642,.807), 98,window=True)
    area('Phosphor', (41.08,-.431,.31), (40.725,-.495,.176), .074,.148,.081, (.61,1.,.712), 116)
    # Cut this window off at the operator's shoulder so the cloudy
    # shield beyond stays free to reflect the moving instrument light.
    arm = bpy.data.collections.get('HAND')
    if arm:
        rig.objects['LOOK_Cuff'].light_linking.receiver_collection = arm

    def exclude(label, surfaces, lamps):
        if not surfaces:
            return
        flag = bpy.data.collections.new('LOOK_'+label)
        for ob in surfaces:
            flag.objects.link(ob)
        for item in flag.collection_objects:
            item.light_linking.link_state = 'EXCLUDE'
        for name in lamps:
            rig.objects['LOOK_'+name].light_linking.receiver_collection = flag

    # Flag UT and the meter against port reflections crossing the glass in S1.
    filters = [o for o in sc.objects if o.name.startswith(('UT_H.Filter','UT_F.Filter','PANEL_UTShield','PANEL_MeterCrystal'))]
    exclude('Glass', filters, ('Watch',))
    # The operator panel sits under a lip. Leave one slant of window light.
    panel = [o for o in sc.objects if o.name.startswith('LONDON_Operator_panel')]
    exclude('Filter_flags', filters+panel, ('Panes_inboard','Pearl_edge','Aft_window','Side_bounce','Paper'))


def _finish(sc):
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = NEGATIVE
    sc.view_settings.exposure = EXPOSURE
    filmlook.motion_blur(sc)
    # Use the kit's denoiser and light-tree setup, respecting the sample cap.
    c = sc.cycles
    samples = c.samples
    filmlook.quality(sc, 'medium')
    c.samples = samples
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 4
    c.transmission_bounces = 5
    c.sample_clamp_direct = 35.
    c.sample_clamp_indirect = 5.
    filmlook.grade(sc, saturation=1.032, look=NEGATIVE)
    # Slight light scatter in the glass. No full-frame volume, only the
    # highlights carry a broad veil. A blue-black toe just above print black.
    tree = sc.node_tree
    grade = tree.nodes['FILM_grade_out']
    out = next(n for n in tree.nodes if n.type == 'COMPOSITE')
    # Only the length of the cabin, no fog over nearby faces and no
    # scattering in the 800 km gap between the glass and shared horizon.
    lay = sc.view_layers[0]
    lay.use_pass_mist = True
    sc.world.mist_settings.start = 1.28
    sc.world.mist_settings.depth = 5.0
    sc.world.mist_settings.falloff = 'LINEAR'
    lay.update_render_passes()
    rl = next(n for n in tree.nodes if n.type == 'R_LAYERS')
    x = grade.location.x
    dist = tree.nodes.new('CompositorNodeMath')
    dist.name = dist.label = 'LOOK_Air'
    dist.location = (x+55,186)
    dist.operation = 'MULTIPLY'
    dist.inputs[1].default_value = .052
    tree.links.new(rl.outputs['Mist'],dist.inputs[0])
    veil = tree.nodes.new('CompositorNodeMixRGB')
    veil.name = veil.label = 'LOOK_Distance'
    veil.location = (x+250,108)
    veil.inputs[2].default_value = (.06,.116,.197,1.)
    tree.links.new(dist.outputs[0],veil.inputs[0])
    tree.links.new(grade.outputs[0],veil.inputs[1])
    soft = tree.nodes.new('CompositorNodeGlare')
    soft.name = soft.label = 'LOOK_Scatter'
    soft.glare_type = 'BLOOM'
    soft.quality = 'MEDIUM'
    for key, value in (('Threshold',.31),('Strength',.53),('Size',.791),('Smoothness',.19)):
        soft.inputs[key].default_value = value
    x += 383
    soft.location = (x+75,-96)
    tree.links.new(veil.outputs[0],soft.inputs[0])
    toe = tree.nodes.new('CompositorNodeMixRGB')
    toe.name = toe.label = 'LOOK_Shadow'
    toe.blend_type = 'ADD'
    toe.inputs[0].default_value = 1.
    toe.inputs[2].default_value = (.00516,.00635,.00849,1.)
    toe.location = (x+315,-92)
    out.location.x = x+521
    tree.links.new(soft.outputs[0],toe.inputs[1])
    tree.links.new(toe.outputs[0],out.inputs[0])
    filmlook.lens(sc, grain=.038, grain_size=1.32, chroma=.32, halation=.214,
                  chromatic=.0058, distortion=-.006, vignette=.312)


def apply():
    sc = bpy.context.scene
    _environment(sc)
    _practicals(sc)
    _lights(sc)
    _finish(sc)
