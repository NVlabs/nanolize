"""E | 001 at the edge of totality.

The air changes sides. The brightest diffuse sky is now low and to the east,
even though the last direct light is still coming in almost vertically.
Times throughout are seconds from C2. base.setup_shot bakes all tracks.
"""
from math import log2
import random
import bpy
from mathutils import Vector
import base
import filmlook
import shared

EXPOSURE = .33
SUN_W = 178.
GRAIN = .025


def track(socket, fn):
    base.animate(socket, 'default_value', fn)


def node(tree, kind, name, x, y, *args, op=None):
    n = tree.nodes.new('ShaderNode' + kind)
    n.label = n.name = 'LOOK_' + name
    n.location = x, y
    if op:
        n.operation = op
    for i, v in enumerate(args):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            tree.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n


def span(tree, name, x, y, v, low, high, a=0., b=1.):
    n = node(tree, 'MapRange', name, x, y, v, low, high, a, b)
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    return n.outputs[0]


def _fill(scene):
    # Diffuse and indirect sky. Visible and specular paths hit shared.horizon.
    # Model a dark vertical column over the western side, and a little of
    # the copper light coming back from the dusty country below the nose.
    t = scene.world.node_tree
    bg = t.nodes.get('Background')
    v = node(t, 'TexCoord', 'World ray', -1370, 100).outputs['Generated']
    xyz = node(t, 'SeparateXYZ', 'Bearing', -1170, 100, v)
    east, z = xyz.outputs[0], xyz.outputs[2]
    f = span(t, 'Earth to sky', -942, 180, z, -.26, .04)
    sunward = span(t, 'East to west', -942, -160, east, -.9, .97, .40, 2.05)
    c = node(t, 'MixRGB', 'Sand return and high air', -692, 120, f,
             (.058, .041, .036, 1.), (.035, .054, .092, 1.))
    track(c.inputs[2], lambda s: (.038+.005*base.partial(s), .055, .088-.013*base.partial(s), 1.))
    light = node(t, 'VectorMath', 'Diffuse veil', -443, 120, c.outputs[0], None, None,
                 sunward, op='SCALE')
    t.links.new(light.outputs[0], bg.inputs['Color'])
    track(bg.inputs['Strength'], lambda s: base.lerp((
        (-150, 1.71), (-100, 1.50), (-41, 1.41), (-8, 1.24),
        (-3, .95), (-.15, .72), (1., .685), (6, .672)), s))
    sun = bpy.data.lights[base.SUN]
    sun.energy = SUN_W
    sun.color = (1., .922, .808)
    sun.angle = 0.


def _strips():
    # Low, extended sources stand in for parts of the same luminous horizon
    # which can't be sampled as lamps. Avoid light on land and weather.
    rim = bpy.data.lights[base.BOUNCE]
    bpy.data.objects[base.BOUNCE].visible_diffuse = False
    rim.color = (.44, .81, 1.)
    rim.size_y = .78
    base.animate(rim, 'energy', lambda s: base.lerp((
        (-150, 25300.), (-8, 24100.), (-2, 20700.), (0, 10300.)), s))
    group = bpy.data.collections.new('LOOK_Airframe')
    for obj in base.jet().children_recursive:
        if obj.type in {'MESH', 'CURVE', 'FONT', 'SURFACE'}:
            group.objects.link(obj)

    def strip(label, xyz, aim, size, rgb, values, diffuse=True, glossy=True, hull=False):
        name = 'LOOK_' + label
        d = bpy.data.lights.new(name, 'AREA')
        o = bpy.data.objects.new(name, d)
        bpy.data.collections['E_Sky'].objects.link(o)
        o.parent = base.jet()
        o.light_linking.receiver_collection = (bpy.data.objects[base.BOUNCE].light_linking.receiver_collection
                                               if hull else group)
        o.location = xyz
        o.rotation_euler = (Vector(aim)-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
        o.visible_diffuse = diffuse
        o.visible_glossy = glossy
        d.shape = 'ELLIPSE'
        d.size, d.size_y = size
        d.color = rgb
        o.visible_volume_scatter = False
        base.animate(d, 'energy', lambda s: base.lerp(values, s))
        return d

    # Diffuse component of the same return as E_LAMP_Rim, wider and
    # off-axis, bluer at the back of the tube. The glass sees only the slit.
    strip('Blue shelf', (16., 38., 7.), (18., 0., -1.), (36., 8.),
          (.342, .592, 1.), ((-150, 3380.), (-8, 3200.), (-2, 2490.), (0, 1480.)),
          glossy=False)
    # Long grazing return from the eastern sky. Most light hits the rolled
    # lip and the turned edges of covers. It just skims the level fields.
    east = strip('Pale east', (14., -14., .42), (24., -2., -.2), (15., 1.35),
                 (1., .93, .91), ((-150,1630.), (-103,1750.), (-41,1250.),
                                  (-8,820.), (-2,456.), (0,136.)))
    base.animate(east, 'color', lambda s: (.65+.305*base.partial(s),
                                          .835+.145*base.partial(s),1.))
    # The last broad patch of bright sky ahead of the aeroplane. The
    # separate, very local specular points on NEEDLE outlast this light.
    strip('Eastern shoulder', (-8., 25., 9.), (17., 0., 0.), (24., 5.1),
          (1., .77, .572),
          ((-150,7180.), (-8,6920.), (-5,5920.), (-2.4,3950.), (-.9,1310.), (-.17,0.)))
    # Just the specular response to the low oncoming horizon. It remains
    # after the warm upper patch closes down, leaving the probe isolated.
    strip('Forward rim', (-17., 20., 1.), (7., 0., -.6), (17., 1.8),
          (.58,.815,1.), ((-150,1770.),(-7,1700.),(-2,1320.),(0,750.)),
          diffuse=False, hull=True)
    # A narrow break between far cloud shelves. Set its elevation at the
    # cream peak of shared.horizon, about a degree above the sea horizon.
    p = base.port(5.71,.23)
    v = base.M.transposed() @ shared._bearing(-44.,-3.38)
    strip('Western slit', p + v*100., p, (58., .81), (.905, .982, 1.),
          ((-150, 455.), (-100,490.), (-41,260.), (-7,74.), (0,23.)), diffuse=False)


def _finish(scene):
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = EXPOSURE
    scene.render.compositor_device = 'CPU'
    # Keep the active farm cap. filmlook.quality also contains shot defaults.
    c = scene.cycles
    cap = c.samples
    filmlook.quality(scene, 'wide', threshold=.017)
    c.samples = cap
    c.adaptive_min_samples = 12
    c.max_bounces, c.diffuse_bounces = 5, 2
    c.glossy_bounces, c.transmission_bounces = 3, 4
    c.transparent_max_bounces = max(16, c.transparent_max_bounces)
    c.sample_clamp_direct, c.sample_clamp_indirect = 36., 6.
    filmlook.motion_blur(scene, .5)
    filmlook.grade(scene, saturation=1.026, look='AgX - Medium High Contrast')
    # A little base fog on the negative. Keep the sky just above black
    # through C2, and leave the crushed blacks for the Moon in G.
    nt, out, src = filmlook._tree(scene)
    x, y = out.location
    base_fog = filmlook._mix(nt, 'LOOK_Stock', 'ADD', src,
                             (.0031, .0036, .0032, 1.), x=x, y=y-120)
    nt.links.new(base_fog, out.inputs[0])
    out.location.x += 210
    filmlook.lens(scene, grain=GRAIN, grain_size=1.35, chroma=.24,
                  halation=.201, chromatic=.0022, distortion=-.003, vignette=.24)


def _rim():
    """Photometry of the existing entry atmosphere, including its reflection."""
    t = base.rim().node_tree
    n = t.nodes
    xyz = next(q for q in n if q.type == 'SEPXYZ')
    x, z = xyz.outputs[0], xyz.outputs[2]
    partial = n['Partial'].outputs[0]
    # Longest path toward the axis. The air is brightest, clearer and
    # deeper on the sunward side. The high air dies well before the limb.
    east = span(t, 'Short path', 920, 540, x, -.91, .39)
    day = node(t, 'Math', 'Eastern daylight', 1220, 540,
               east, partial, op='MULTIPLY').outputs[0]
    # Thin upper air responds faster than the light returned by the ground.
    # Hold the last keys close together enough to survive the near-zero toe.
    base.animate(partial, 'default_value', lambda s: base.lerp((
        (-150.,1.),(-110.,.84),(-44.,.485),(-8.,.199),(-4.,.132),
        (-1.,.038),(-.25,.006),(0.,0.)), s), 2)
    track(n['Gain'].outputs[0], lambda s: 1.04 + .39*base.partial(s))
    # Smooth transitions in the two existing photometric ramps. Keep the
    # copper under the white line, a thin jade break above, then deep blue.
    dusk = n['Afterglow'].color_ramp
    twilight = ((.021,.013,.014), (.040,.020,.018), (.114,.042,.027),
                (.38,.078,.047), (.89,.223,.085), (2.01,.97,.399),
                (3.91,3.58,1.37), (1.78,3.54,1.87), (.39,1.87,1.67),
                (.087,.36,1.084), (.042,.097,.527), (.020,.040,.165),
                (.012,.019,.061), (.013,.017,.033), (.011,.015,.028))
    daylit = ((.17,.14,.144), (.66,.46,.33), (2.25,1.62,.87),
              (.74,1.29,1.65), (.159,.483,1.55), (.060,.151,.82), (.019,.039,.198))
    for ramp, colors in ((dusk, twilight), (n['Penumbral sky'].color_ramp, daylit)):
        ramp.interpolation = 'B_SPLINE'
        for point, rgb in zip(ramp.elements, colors):
            point.color = (*(v*.25 for v in rgb), 1.)
    # B-spline colour ramps clamp the output to [0,1]. Keep the extra two
    # stops of the luminous core, including the hue change within the white.
    for i, label in enumerate(('Afterglow', 'Penumbral sky')):
        power = node(t,'VectorMath', label+' radiance', 2650, 790-365*i,
                     n[label].outputs[0], None, None, 4., op='SCALE')
        t.links.new(power.outputs[0], n['Air'].inputs[1+i])
    # The optical path under the line still contains illuminated dust.
    # Fade gently into the warm eastern terrain while leaving the western
    # shadow cool. Wire into the shared streaks so this also works in enamel.
    tint = n['Dust colour']
    tint.inputs[1].default_value = (.019, .014, .017, 1.)
    tint.inputs[2].default_value = (.068, .101, .188, 1.)
    t.links.new(partial, tint.inputs[0])
    dust = node(t,'MixRGB','Eastern haze', 2970,-1400, partial,
                (.043,.024,.021,1.), (.421,.354,.295,1.)).outputs[0]
    amount = span(t, 'Dust path', 2500, -1600, x, -.86,.32, .04,1.)
    air = node(t,'MixRGB','Light in the dust', 3240,-1040, amount,
               tint.outputs[0], dust).outputs[0]
    glow = span(t, 'Warm high dust', 2730, -1900, z, -.139, -.058)
    spill = node(t,'MixRGB','Transmitted light', 3260,-1560, day,
                 (.103,.029,.022,1.), (.65,.472,.267,1.)).outputs[0]
    colour = node(t,'MixRGB','Red under cream', 3520,-990, glow, air, spill)
    colour.blend_type='ADD'
    haze = n['Distant streaks']
    t.links.new(colour.outputs[0], haze.inputs[2])
    # The depth of the clear column decreases towards zenith. Keep more air
    # ahead at the start and press the light into a sliver as the Sun goes.
    # Distant suspended layers change the apparent thickness, slowly
    # enough to live in the same patch of air as the shared drift.
    low, shelf, fine = sorted((q for q in n if q.type=='TEX_NOISE'),
                              key=lambda q:q.inputs['Scale'].default_value)[:3]
    wind = node(t, 'Math', 'Wind', 1220,1080, low.outputs[0], .46,1.10,op='MULTIPLY_ADD')
    width = node(t, 'Math', 'Column', 1500, 820, x, -.41, wind.outputs[0], op='MULTIPLY_ADD')
    broad = node(t, 'Math', 'Breadth', 1760, 900, day, -.245, width.outputs[0],
                 op='MULTIPLY_ADD')
    for label in ('Afterglow', 'Penumbral sky'):
        before = n[label].inputs[0].links[0].from_node
        # shared scales the height in radians by 4 and offsets it from 0.
        if before.type == 'MATH' and before.operation == 'MULTIPLY_ADD':
            orig = before.inputs[0].links[0].from_socket
            height = node(t, 'Math', label+' thickness', 2050, 870 if label=='Afterglow' else 590,
                          orig, broad.outputs[0], op='MULTIPLY')
            end = node(t, 'Math', label+' fade', 2320, 870 if label=='Afterglow' else 590,
                       height.outputs[0], .188, .076, op='SMOOTH_MIN')
            t.links.new(end.outputs[0], before.inputs[0])
            if label == 'Afterglow':
                # At totality the remaining luminous air lies roughly 0.34°
                # higher. Leave the dust, sea horizon and day ramp in place.
                track(before.inputs[2], lambda s: .164 + .036*base.partial(s))
    # Grazing extinction through the high tips of the same suspended dust
    # streaks. They intercept copper before cream, with blue lost first.
    # Use the existing wind vector throughout, including in reflections.
    fleck = node(t,'Math','High dust',2430,2130, fine.outputs[0], .33, shelf.outputs[0],
                 op='MULTIPLY_ADD').outputs[0]
    strata = span(t,'Layers',2680,2120,fleck,.57,.821,.0,.655)
    height = span(t,'Thin path',2420,1690,z,-.065,-.045,1.,0.)
    foot = span(t,'Into low haze',2420,1350,z,-.083,-.062)
    path_length = node(t,'Math','Upper dust',2680,1710,height,foot,op='MULTIPLY')
    loss = node(t,'Math','Absorption',2930,2030,strata,path_length.outputs[0],op='MULTIPLY')
    extinction = node(t,'MixRGB','Dust transmission',3900,1800, loss.outputs[0],
                      haze.outputs[0], (.42,.265,.22,1.))
    extinction.blend_type = 'MULTIPLY'
    emit = next(q for q in n if q.type == 'EMISSION')
    t.links.new(extinction.outputs[0], emit.inputs['Color'])
    # Finite visibility above, away from the high-altitude scattering limb.
    energy = emit.inputs['Strength']
    src = energy.links[0].from_socket
    high = span(t, 'Fall to zenith', 2990, 940, z, .01, .355, 1., .432)
    # Some of the luminous band is obscured when the line of sight runs
    # the length of the shadow. Glossy paths keep the narrow high peaks.
    clearer = span(t, 'Transmission east', 3190,1480,x,-.20,.92,.79,1.19)
    path = node(t,'LightPath','Path', 3230,1970)
    spec = node(t,'Math','Catches',3480,1900,path.outputs['Is Glossy Ray'],.58,
                1.,op='MULTIPLY_ADD')
    aperture = span(t, 'Cloud transmission', 3160,1160,x,-.89,-.29,.51,1.18)
    flux = node(t,'Math','Transmission',3430,1340,aperture,clearer,op='MULTIPLY').outputs[0]
    scale = node(t,'Math','Path strength',3680,1360,flux,spec.outputs[0],op='MULTIPLY')
    layer = node(t,'Math','Deepening blue',3700,1010,high,scale.outputs[0],op='MULTIPLY')
    fac = node(t,'Math','Falloff', 3930, 690, src, layer.outputs[0], op='MULTIPLY')
    t.links.new(fac.outputs[0], energy)


# Ratios for light already modelled by the materials, in linear RGB.
# Scattered light, local glints and navigation lenses don't light the set.
AIRFRAME = {'RIB', 'SKIN', 'EDGE', 'NEEDLE', 'TIP'}
WEATHER = {'LAND', 'LIFE', 'TOWERS', 'DISTANT', 'BANKS', 'RIM'}
LAMP_K = {'AREA': 4200, 'SPOT': 3200, 'POINT': 3000, 'SUN': 5900}
EMISSION_SOCKETS = {
    'ShaderNodeEmission': 'Color',
    'ShaderNodeVolumeCoefficients': 'Emission Coefficients',
    'ShaderNodeVolumePrincipled': 'Emission Color',
    'ShaderNodeBsdfPrincipled': 'Emission Color',
}
BALANCE = {
    'LAND': (1.09, 1.048, 1.045),
    'LIFE': (1.04, .96, .97),
    'TOWERS': (1.32, 1.26, 1.207),
    'DISTANT': (1.175, 1.162, 1.229),
    'BANKS': (1., 1., 1.025),
    'NEEDLE': (1.04, 1.013, .947),
}


def _airlight(t, loc, src):
    # The long slant path below 4 km loses its contrast before it loses
    # luminosity. Integrate a little high dust into the existing receiver,
    # using the same shadow coordinates as both cloud banks.
    x, y = loc
    field = base.field(t)
    field.name = 'LOOK_Depth'
    field.location = (x-1290,y-280)
    f = field.outputs
    far = span(t,'Slant scatter',x-1040,y-210, f['Range'], 48000.,150000.)
    mass = node(t,'Math','Remaining light',x-790,y-115,far,f['Partial'],op='MULTIPLY')
    tint = node(t,'MixRGB','Suspended mineral',x-780,y-445, f['Sky'],
                (.012,.025,.064,1.), (.206,.144,.092,1.))
    veil = node(t,'MixRGB','Transmitted veil',x-490,y-125, mass.outputs[0], src, tint.outputs[0])
    veil.blend_type='ADD'
    # The column nearest the axis loses most of its warm return in the
    # last seconds. Keep the small physical shadows in the diffuse lobe.
    dusk = span(t,'Last skylight',x-950,y-760,f['Partial'],.014,.19,1.,0.)
    west = span(t,'Westward',x-950,y-1110,f['Sky'],.15,1.,1.,.18)
    weight = node(t,'Math','Low light',x-705,y-775,dusk,west,op='MULTIPLY')
    fall = node(t,'MixRGB','Shadow colour',x-441,y-623,weight.outputs[0],
                veil.outputs[0],(.786,.858,1.01,1.))
    fall.blend_type='MULTIPLY'
    return fall.outputs[0]


def _crown(t, loc, src):
    # The topmost water can still see the blue limb after the shaft of
    # cream light narrows. Keep a little separation from the sand below.
    x, y = loc
    geo = node(t, 'NewGeometry', 'Altitude', x-1210, y-205)
    z = node(t, 'SeparateXYZ', 'Vertical', x-990, y-205,
             geo.outputs['Position']).outputs[2]
    high = span(t, 'Above dust', x-790, y-205, z,
                5100.-base.ALT, 9250.-base.ALT)
    scatter = node(t, 'MixRGB', 'Blue scatter', x-500, y-150, high, src)
    scatter.blend_type = 'MULTIPLY'

    def light(s):
        f = base.lerp(((-38, 0.), (-8, .38), (0, 1.)), s)
        return 1.+.213*f, 1.+.321*f, 1.+.473*f, 1.
    track(scatter.inputs[2], light)
    return scatter.outputs[0]


def _sand(s):
    # The mineral colour of the diffuse veil fades with the daylight.
    return tuple(a+(b-a)*base.partial(s) for a,b in
                 zip((.925,.967,1.115), BALANCE['LAND']))


def _lamp_offsets(pkg, tag):
    # A bulb and a mesh carrying the same package and fitting name agree.
    rng = random.Random('376.' + pkg + '.' + tag)
    return rng.uniform(-300., 300.), rng.uniform(.70, 1.30)


def _practicals(scene):
    # The three fixed E_001 lenses are fed by base, including their colours
    # and exact ignition tracks. New lamp objects get a stable offset from
    # their own nominal wattage. Filtered light retains the lens colour.
    seen = set()
    for ob in scene.objects:
        pkg, sep, tag = ob.name.partition('_LAMP_')
        if not sep or ob.name in (base.SUN, base.BOUNCE) or ob.type != 'LIGHT' or ob.data in seen:
            continue
        d = ob.data
        seen.add(d)
        shift, power = _lamp_offsets(pkg, tag)
        nominal = 3200 if pkg in AIRFRAME else LAMP_K.get(d.type, 3200)
        if min(d.color) > .68*max(d.color):
            d.temperature = (d.temperature if d.use_temperature else nominal) + shift
            d.use_temperature = True
        d.exposure += log2(power)
        if d.type in ('POINT','SPOT') and d.energy < 4.:
            d.cycles.max_bounces = 1

    for mat in bpy.data.materials:
        pkg, sep, tag = mat.name.partition('_EMIT_')
        if not sep or not mat.use_nodes:
            continue
        t = mat.node_tree
        if pkg in AIRFRAME or pkg in WEATHER:
            mat.cycles.emission_sampling = 'NONE'
            rgb = BALANCE.get(pkg, (1., 1., 1.))
            if pkg == 'NEEDLE' and 'probe' in tag.lower():
                rgb = (1.35, 1.23, 1.10)
        else:
            # A new practical can light its surroundings. Respect the
            # builder's sampling choice and any colour filter on the mesh.
            rgb = (_lamp_offsets(pkg, tag)[1],) * 3
        if rgb == (1., 1., 1.):
            continue
        for n in list(t.nodes):
            name = EMISSION_SOCKETS.get(n.bl_idname)
            if not name or name not in n.inputs:
                continue
            sock = n.inputs[name]
            if not sock.is_linked:
                # Keep strength sockets and the animation registry intact.
                for i,k in enumerate(rgb):
                    sock.default_value[i] *= k
                continue
            light = sock.links[0].from_socket
            # Put the trims in a clear row above the builder's original
            # graph, even if the node spacing changes on the second pass.
            x = n.location_absolute.x
            gap = 1020 if pkg in ('DISTANT', 'TOWERS') else 1560 if pkg == 'LAND' else 430
            y = max(q.location_absolute.y for q in t.nodes) + gap
            if pkg == 'LAND' and n.type == 'EMISSION':
                light = _airlight(t, (x, y), light)
            elif pkg in ('DISTANT', 'TOWERS'):
                light = _crown(t, (x, y), light)
            adj = node(t,'VectorMath',pkg+' radiance',x-224,y-75, light, rgb, op='MULTIPLY')
            if pkg == 'LAND':
                track(adj.inputs[1], _sand)
            t.links.new(adj.outputs[0], sock)


def apply():
    sc = bpy.context.scene
    _fill(sc)
    _rim()
    _strips()
    _practicals(sc)
    _finish(sc)
