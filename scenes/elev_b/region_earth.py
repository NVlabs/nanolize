"""GEO at local midnight. Fixed ENU geometry and maps, no drift.

Surface, 8 km weather and tangent air are three concentric shells. Additive
radiance and coloured transmission let a city shine through thin weather
without a stochastic transparent/diffuse mixture. The world disc itself, its
parallax, and the optics of the camera are owned by the other departments.

All breakup is stationary 3D noise in geographic coordinates. No random
state or changing seed. DIP is keyed on the scene clock, not local S2 time.
"""
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector
import sky
import base

P = 'EARTH_'
SEGMENTS = 400
RINGS = 200
CLOUD_H = 8000.
D = base.R_EARTH + base.ALTITUDE
AIR_H = D * math.sin(math.asin(base.R_EARTH / D) + math.radians(base.LIMB_DEG)) - base.R_EARTH
# A fixed waning Moon to the east. This direction shapes only the night maps.
MOON = (.799, -.155, .581)
# Global frames. Small light sources lose their contrast in the glare first.
# Preserve the broad moonlit fields at the bottom of the exposure range.
DIP = ((1, 1.), (192, 1.), (200, .769), (207, .358), (219, .048),
       (234, .007), (337, .007))
SEA_FLOOR = .764
WEATHER_FLOOR = .53
SOLAR_KEYS = (1, 85, 169, 253, 337)
MAP_DIR = sky.ASSETS[0] + '/space/'
MAPS = ('night', 'clouds', 'water', 'topo')
SCATTER_REDUCTION = 4                  # 1 texel ≈ 19.6 km at the equator
SCATTER_SIGMA = (.85, 2.9)             # troposphere and urban skyglow
LAMP_TINT = (1., .405, .108)
LIGHT_COLOURS = ((1., .308, .056), (1., .579, .277))
# Optical depths across a column of clear maritime air, effective RGB.
EXTINCTION = (.089, .117, .187)
CITY_STRENGTH = 2.76
MOON_STRENGTH = 1.
RIM_STRENGTH = 1.
# Patchy subsidence over water, (latitude, longitude, inner, outer radius in km).
CLEARINGS = ((-13.2, -94.6, 108., 438.), (-25.4, -103.6, 138., 488.))
SHEAR_KM = (12., 27., 48., 72., 103., 143.)
TRADE = (-.992, -.138, -.24)          # source direction of upper winds
# Two cells in the supplied weather plate with longer, sheared veils.
# Latitude, longitude, degrees north of east, length and half-width in km.
OUTFLOWS = ((10.15, -103.14, 39., 344., 64.),
            (11.47, -117.51, 28., 275., 60.))


class Graph(sky._T):
    """Shortcuts for scalar and colour arithmetic on stock Cycles nodes."""
    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, *args):
        for b in args:
            a = self.math('MULTIPLY', a, b)
        return a

    def gain(self, rgb, f):
        return self.vmath('SCALE', rgb, scale=f)

    def plus(self, a, b):
        return self.vmath('ADD', a, b)

    def field(self, v, scale, detail=3, rough=.55):
        return self.noise(v, scale, detail, rough).outputs[0]

    def env(self, image, v):
        n = self.new('ShaderNodeTexEnvironment', image=image, label=image.name)
        self.link(v, n.inputs[0])
        return n.outputs[0]

    def animated(self, label, keys):
        n = self.new('ShaderNodeValue', label=label)
        v = n.outputs[0]
        for frame, value in keys:
            v.default_value = value
            v.keyframe_insert('default_value', frame=frame)
        return v

    def arrange(self):
        """Make the three native shaders traceable from right to left."""
        upstream, depth = {}, {}
        for link in self.nt.links:
            upstream.setdefault(link.to_node, []).append(link.from_node)
        for node in reversed(list(self.nt.nodes)):
            d = depth.get(node, 0)
            for src in upstream.get(node, ()):
                depth[src] = max(depth.get(src, 0), d+1)
        columns = {}
        for node in self.nt.nodes:
            d = depth.get(node, 0)
            columns.setdefault(d, []).append(node)
        for d, nodes in columns.items():
            y = 0.
            for n in nodes:
                compact = n.type in {'MATH', 'VECT_MATH', 'COMBXYZ', 'SEPXYZ', 'MIX'}
                n.hide = compact
                n.location = (-335*d, y)
                y -= 85 if compact else 405
                n.select = False
            for n in nodes:
                n.location.y -= y*.5

    def output(self, rgb, through=None):
        emission = self.new('ShaderNodeEmission')
        self.link(rgb, emission.inputs[0])
        shader = emission.outputs[0]
        if through is not None:
            transparent = self.new('ShaderNodeBsdfTransparent')
            self.link(through, transparent.inputs[0])
            both = self.new('ShaderNodeAddShader')
            self.link(transparent.outputs[0], both.inputs[0])
            self.link(shader, both.inputs[1])
            shader = both.outputs[0]
        self.link(shader, self.new('ShaderNodeOutputMaterial').inputs[0])
        anim = self.nt.animation_data
        if anim and anim.action:
            anim.action.name = self.prefix + 'Exposure'
        self.arrange()


def _blur(image, sigma):
    # Separable Gaussian on the periodic longitude grid. Both poles are dark.
    for axis in (0, 1):
        total = 1.
        smooth = image.copy()
        for offset in range(1, int(3*sigma)+1):
            weight = math.exp(-.5*(offset/sigma)**2)
            total += 2*weight
            smooth += weight * (np.roll(image, offset, axis) + np.roll(image, -offset, axis))
        image = smooth / total
    return image


def _upscatter(source):
    """Two diffusion lengths from the actual distribution of night lights.
    R is local sky radiance, G the broader haze. Encode sqrt to retain dark
    areas at 8 bits. The resulting image is internal to the saved file.
    """
    w, h = source.size
    rgba = np.empty(w*h*4, dtype=np.float32)
    source.pixels.foreach_get(rgba)
    power = rgba[1::4].copy()
    del rgba
    # Byte images give their encoded values through bpy.Image.pixels.
    # Subtract the (cool) night cartography after sRGB decoding.
    power += .055
    power /= 1.055
    power **= 2.4
    power = np.maximum(power-.024, 0.)
    k = SCATTER_REDUCTION
    w, h = w//k, h//k
    power = power.reshape(h,k,w,k).mean((1,3))
    buf = np.zeros((h,w,4), np.float32)
    for i, sigma in enumerate(SCATTER_SIGMA):
        buf[:,:,i] = np.sqrt(_blur(power, sigma))
    buf[:,:,3] = 1.
    out = bpy.data.images.new(P+'Skyglow', w, h, alpha=False)
    out.colorspace_settings.name = 'Non-Color'
    out.pixels.foreach_set(buf.ravel())
    out.update()
    out.pack()
    return out


def _maps():
    out = {}
    for key in MAPS:
        ext = '.jpg' if key in ('night', 'clouds') else '.png'
        path = MAP_DIR + 'earth_' + key + '_8k' + ext
        # Keep the proxy's datablocks independent until it is unlinked.
        image = bpy.data.images.load(path, check_existing=False)
        image.name = P + key + '_8k'
        image.colorspace_settings.name = 'sRGB' if key == 'night' else 'Non-Color'
        out[key] = image
    out['scatter'] = _upscatter(out['night'])
    return out


def _orientation():
    lat, lon = map(math.radians, base.ANCHOR)
    return Matrix((
        (-math.sin(lon), math.cos(lon), 0),
        (-math.sin(lat)*math.cos(lon), -math.sin(lat)*math.sin(lon), math.cos(lat)),
        (math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat))
    ))


def _map_direction(enu):
    x,y,z = _orientation().transposed() @ Vector(enu)
    return x, -y, z


def _map_uv(t, direction=None):
    # Apply the anchor rotation only to the mapping so even the corners of
    # the three bounding boxes remain within the allocated volume. Object
    # space is ENU with its origin at the planet centre.
    if direction is None:
        direction = t.new('ShaderNodeTexCoord').outputs['Object']
    axes = _orientation().transposed()
    axes[1] = -axes[1]   # Blender reads the environment from the inside.
    projected = t.xyz(*(t.vmath('DOT_PRODUCT', direction, v) for v in axes))
    return t.vmath('NORMALIZE', projected)


def _map_position(lat, lon):
    a, b = math.radians(lat), math.radians(lon)
    return math.cos(a)*math.cos(b), -math.cos(a)*math.sin(b), math.sin(a)


def _shell(col, label, altitude):
    name = P + label
    mesh = sky._sphere(name, base.R_EARTH + altitude, SEGMENTS, RINGS)
    ob = bpy.data.objects.new(name, mesh)
    col.objects.link(ob)
    ob.location = base.EARTH_CENTRE
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_volume_scatter = False
    m = bpy.data.materials.new(P + 'EMIT_' + label)
    mesh.materials.append(m)
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    m.node_tree.nodes.clear()
    t = Graph(m.node_tree, name + '_')
    t.geo = t.new('ShaderNodeNewGeometry').outputs
    if altitude < AIR_H:
        t.mu = t.vmath('DOT_PRODUCT', t.geo['Incoming'], t.geo['Normal'])
    return t


def _skyglow(t, maps, uv):
    haze = t.sep(t.env(maps['scatter'], uv))
    return t.add(t.mul(haze[0], haze[0]), t.mul(1.32, haze[1], haze[1]))


def _slant(t):
    # Approximate air mass including curvature, relative to the coast seen
    # at mu = .43. At very low elevations the surviving light skews amber.
    secant = t.math('DIVIDE', 1., t.math('SQRT', t.add(.0014, t.mul(t.mu, t.mu))))
    column = t.math('MAXIMUM', 0., t.sub(secant, 1./.43))
    return t.xyz(*(t.math('EXPONENT', t.mul(-depth, column)) for depth in EXTINCTION))


def _coast(t, maps, uv, iris):
    night = t.env(maps['night'], uv)
    # The map is itself a developed night photograph. Uncompress the high
    # end to separate bright arterial centres from adjoining urban sprawl.
    urban = t.math('MAXIMUM', 0., t.sub(night, .021))
    power = t.mul(urban, t.add(.445, t.mul(urban, .66)))
    district = t.field(uv, 69, 2, .59)
    blocks = t.field(uv, 534, 1, .62)
    grain = t.field(uv, 1340, 1, .61)
    kelvin = t.add(t.mul(.145, urban), t.add(t.mul(.72, district), t.mul(.28, grain)))
    amber = t.mix(t.ramp(kelvin, .492, .66), *LIGHT_COLOURS)
    spark = t.add(t.ramp(blocks, .425, .69, .058, 1.36),
                  t.mul(t.ramp(grain, .52, .744, 0., 4.2), t.ramp(blocks, .27, .61)))
    # Long slant paths and a bank of haze inland damp the compressed far coast.
    latitude = t.sep(uv)[2]
    temperate = t.ramp(latitude, .375, .60, 1., .42)
    # Humid air over the Gulf breaks up the long, foreshortened Florida
    # strip. Keep the soft scattered component visible between knots.
    humid = t.mul(t.ramp(latitude, .24, .45), t.ramp(t.mu, .166, .29, 1., 0.),
                  t.ramp(t.field(uv, 68., 3, .59), .34, .64, .27, .84))
    path = _slant(t)
    direct = t.gain(amber, t.mul(power, CITY_STRENGTH, spark, t.sub(1., humid)))
    diffuse = t.gain(LAMP_TINT, t.mul(_skyglow(t, maps, uv), .151))
    apparent = t.vmath('MULTIPLY', t.plus(direct, diffuse), path)
    return t.gain(apparent, t.mul(temperate, iris))


def _terrain(t, maps, uv):
    height = t.env(maps['topo'], uv)
    ridge = t.env(maps['topo'], t.plus(uv, t.gain(_map_direction(MOON), .0024)))
    slope = t.ramp(t.sub(height, ridge), -.11, .12, .72, 1.38)
    land = t.mix(t.ramp(height, .04, .46), (.007, .009, .013), (.020, .022, .030))
    return t.gain(land, slope)


def _ocean(t, uv, moon):
    # The faint broad path of the waning moon falls mostly below this framing.
    axis = t.vmath('NORMALIZE', t.plus(t.geo['Incoming'], MOON))
    cosine = t.vmath('DOT_PRODUCT', axis, t.geo['Normal'])
    sea = t.mix(t.ramp(moon, .2, .99), (.002, .0038, .007), (.0046, .010, .020))
    wind = t.ramp(t.field(uv, 11., 5, .57), .33, .71, .57, 1.16)
    glint = t.mul(t.ramp(cosine, .930, 1.), wind)
    return t.plus(sea, t.gain((.0031, .0063, .0095), glint))


def _moonward(t, uv, moon, height):
    # Look from below to the intercept on a higher shell in moonlight.
    length = t.math('DIVIDE', height / base.R_EARTH, t.math('MAXIMUM', .25, moon))
    return t.plus(uv, t.gain(_map_direction(MOON), length))


def _surface(col, maps):
    t = _shell(col, 'NightPacific', 0.)
    uv = _map_uv(t)
    water = t.env(maps['water'], uv)
    moon = t.vmath('DOT_PRODUCT', t.geo['Normal'], MOON)
    terrain = _terrain(t, maps, uv)
    sea = _ocean(t, uv, moon)
    ground = t.mix(water, terrain, sea)
    under = t.env(maps['clouds'], _moonward(t, uv, moon, CLOUD_H))
    shadow = t.gain(ground, t.ramp(under, .042, .74, 1., .53))
    haze = t.mix(t.ramp(t.mu, .025, .49), (.013, .018, .031), shadow)
    iris = t.animated('Coast under flare', DIP)
    moonlight = t.mul(MOON_STRENGTH, t.add(SEA_FLOOR, t.mul(1.-SEA_FLOOR, iris)))
    t.output(t.plus(t.gain(haze, moonlight), _coast(t, maps, uv, iris)))


def _openings(t, uv):
    curl = t.field(uv, 28., 4, .625)
    ragged = t.mul(t.sub(curl, .50), 670.)
    cover = 1.
    for lat, lon, inner, outer in CLEARINGS:
        d = t.vmath('DISTANCE', uv, _map_position(lat, lon))
        distance = t.add(t.mul(d, base.R_EARTH/1000.), ragged)
        cover = t.mul(cover, t.ramp(distance, inner, outer, .11, 1.))
    return cover


def _anvils(t, maps, uv):
    # The brightest convective heads trail cirrus in a sheared upper wind.
    # Sample upwind, increasing the separation and thinning with distance.
    shear = t.mul(.94, t.sub(t.field(uv, 17., 4, .54), .5))
    source = t.plus(TRADE, t.xyz(0., 0., shear))
    feathers = 0.
    for km in SHEAR_KM:
        upwind = t.plus(uv, t.gain(source, km*1000./base.R_EARTH))
        thick = t.ramp(t.env(maps['clouds'], upwind), .53, .948)
        feathers = t.add(feathers, t.mul(thick, .101*math.exp(-km/76.)))
    # Anisotropy along the trades keeps a veil of little high streamers,
    # leaving the low marine deck sharp.
    x, y, z = t.sep(uv)
    cross = t.sub(z, t.mul(.24, x))
    grain = t.field(t.xyz(t.mul(.15, x), t.mul(.19, y), cross), 341., 3, .64)
    return t.mul(feathers, t.ramp(grain, .33, .68, .20, 1.32))


def _outflow(t, uv, lat, lon, heading, length, width):
    """Stretch the high thin cirrus away from a convective tower.
    Work in its tangent plane. The wisps become more diffuse as they fan out.
    """
    root = Vector(_map_position(lat, lon))
    east = Vector(_map_position(0., lon+90.))
    north = east.cross(root).normalized()
    h = math.radians(heading)
    along = math.cos(h)*east + math.sin(h)*north
    across = along.cross(root)
    offset = t.gain(t.vmath('SUBTRACT', uv, root), base.R_EARTH/1000.)
    dist = t.vmath('DOT_PRODUCT', offset, along)
    side = t.vmath('DOT_PRODUCT', offset, across)
    shear = t.mul(t.sub(t.field(uv, 38., 4, .61), .5), 87., t.ramp(dist, 0., 132., .21, 1.))
    curl = t.add(shear, t.mul(dist, dist, .00037))
    side = t.add(side, curl)
    # Taper outward, from a dense crown to narrow veils at several scales.
    spread = t.ramp(dist, 0., length, 1.12, .59)
    edge = t.mul(t.math('ABSOLUTE', side), spread)
    patch = t.mul(t.ramp(dist, -34., 20.), t.ramp(dist, 14., length, 1., 0.),
                  t.ramp(edge, 5., width, 1., 0.), t.ramp(t.vmath('LENGTH', offset), length, length*1.2, 1., 0.))
    filaments = t.field(t.xyz(t.mul(dist, .28), side, lon), .042, 4., .65)
    clumps = t.ramp(t.field(uv, 330., 2., .61), .28, .70, .43, 1.36)
    return t.mul(patch, clumps, t.ramp(filaments, .402, .673, .014, .59))


def _streets(t, maps, uv, moon):
    plate = t.env(maps['clouds'], uv)
    # Approximate self-shadow on a range of cloud heights. Distance across
    # a texel at the equator is 4.9 km, about 1.5 px at the near side of Earth.
    crest = t.env(maps['clouds'], _moonward(t, uv, moon, 11800.))
    edge = t.ramp(t.sub(plate, crest), -.34, .48, .64, 1.43)
    crags = t.ramp(t.field(uv, 602, 3, .61), .30, .71, .60, 1.26)
    cover = _openings(t, uv)
    # Vary the optical thickness across patches of the southeast trade deck.
    local = t.ramp(t.sep(uv)[2], -.025, -.22)
    uneven = t.mul(local, t.ramp(t.field(uv, 43., 4, .58), .35, .64, .46, -.17))
    bank = t.mul(t.ramp(t.field(uv, 17., 4, .62), .33, .68, .68, 1.06), t.sub(1., uneven))
    cloud = t.mul(t.ramp(plate, .041, .96, smooth=False), crags, cover, bank)
    ice = _anvils(t, maps, uv)
    for head in OUTFLOWS:
        ice = t.add(ice, _outflow(t, uv, *head))
    thin = t.mul(ice, t.ramp(cloud, .04, .66, 1., 0.), cover)
    return cloud, edge, thin


def _weather(col, maps):
    t = _shell(col, 'TradeWinds', CLOUD_H)
    uv = _map_uv(t)
    face = t.sub(1., t.geo['Backfacing'])
    moon = t.vmath('DOT_PRODUCT', t.geo['Normal'], MOON)
    cloud, relief, thin = _streets(t, maps, uv, moon)
    light = t.ramp(moon, .25, 1., .35, 1.)
    distance = t.ramp(t.mu, .015, .49, .115, 1.)
    transmission = t.sub(1., t.mul(face, t.ramp(t.add(cloud, thin), .01, .86, 0., .98)))
    frost = t.mix(t.ramp(cloud, .055, .82), (.043, .077, .123), (.187, .22, .262))
    scatter = _skyglow(t, maps, uv)
    ir = t.animated('Cloud backscatter', DIP)
    darken = t.mul(MOON_STRENGTH, t.add(WEATHER_FLOOR, t.mul(1.-WEATHER_FLOOR, ir)))
    bounce = t.gain((1., .523, .236), t.mul(scatter, ir, 1.25))
    deck = t.gain(frost, t.mul(relief, cloud))
    cirrus = t.gain((.161, .185, .221), thin)
    glow = t.plus(t.gain(bounce, cloud), t.gain(t.plus(deck, cirrus), t.mul(light, darken)))
    t.output(t.gain(glow, t.mul(face, distance)), transmission)


def _solar_fraction(g):
    # Circular segment above the geometric horizon, independent of car position.
    h = math.degrees(math.acos(-base.sun_dir(g).z)) - base.RIM_DEG
    x = min(1., max(-1., h / (base.SUN_DIAM * .5)))
    return (math.acos(-x) + x * math.sqrt(1. - x*x)) / math.pi


def _scattering(t, ray):
    sun = t.xyz(*(t.animated('Sun ' + axis, [(g, base.sun_dir(g)[i]) for g in SOLAR_KEYS])
                  for i, axis in enumerate('XYZ')))
    offset = t.vmath('DISTANCE', ray, sun)
    def lobe(half, exponent):
        v = t.math('POWER', t.mul(offset, 1./half), exponent)
        return t.math('DIVIDE', 1., t.add(1., v))
    glow = t.add(.0036, t.add(t.mul(1.15, lobe(.035, 3.65)), t.mul(7.2, lobe(.008, 2.7))))
    sunlit = t.animated('Exposed solar area', [(g, _solar_fraction(g)) for g in SOLAR_KEYS])
    return t.mul(glow, 2.*RIM_STRENGTH, sunlit), offset


# Tangent height in km and scene-linear scattered radiance at that height.
LIMB = (
    (0., (.0015, .0003, .0002)), (4., (.126, .015, .005)),
    (8., (1.42, .189, .043)), (11.8, (3.7, 1.48, .52)),
    (14.3, (3.9, 3.7, 3.24)), (17.1, (2.62, 3.35, 4.41)),
    (20.4, (.66, 1.40, 3.14)), (24., (.165, .57, 1.93)),
    (29., (.045, .171, .71)), (36., (.009, .035, .135)),
    (44., (.0007, .002, .0105)),
    (50., (0., 0., 0.))
)


def _profile(t, z_km):
    profile = t.new('ShaderNodeValToRGB', label='Extinction / scatter by altitude')
    cr = profile.color_ramp
    cr.elements.remove(cr.elements[1])
    for i, (z, colour) in enumerate(LIMB):
        e = cr.elements.new(z/50.) if i else cr.elements[0]
        e.color = (*colour, 1.)
    t.link(t.mul(z_km, .02), profile.inputs[0])
    return profile.outputs[0]


def _extinction(t, h, tangent, maps):
    # Project the closest point of each ray to the weather map. Only the low,
    # warm layers break up strongly with individual thunderheads and cirrus.
    uv = _map_uv(t, tangent)
    deck = t.env(maps['clouds'], uv)
    bank = t.field(tangent, 15., 3, .64)
    gust = t.field(tangent, 205., 2, .6)
    rise = t.add(t.mul(t.sub(bank, .5), 15.), t.mul(t.sub(gust, .5), 13.))
    rise = t.add(rise, t.mul(deck, 4.5))
    z = t.sub(h, t.mul(rise, t.ramp(h, 7., 21., 1., 0.)))
    light = t.ramp(bank, .335, .66, 1.42, .38)
    shadow = t.mul(t.ramp(h, 9., 19., 1., 0.), t.ramp(deck, .06, .83, .07, .94))
    return z, t.mul(light, t.sub(1., shadow))


def _low_gaps(t, tangent, z, angle, amount):
    # Thin gold interruptions in the rust band beside the bead where a
    # grazing path threads gaps in the tropospheric deck.
    notch = t.ramp(t.field(tangent, 131., 3, .63), .49, .625)
    path = t.ramp(t.math('ABSOLUTE', t.sub(z, 5.7)), .26, 1.95, 1., 0.)
    forward = t.ramp(angle, .004, .032, 1., 0.)
    return t.gain((1.68, .715, .224), t.mul(amount, notch, path, forward))


def _air(col, maps):
    t = _shell(col, 'Stratosphere', AIR_H)
    ray = t.gain(t.geo['Incoming'], -1.)
    rel = t.vmath('SUBTRACT', t.geo['Position'], base.EARTH_CENTRE)
    # Distance of the whole viewing ray from the centre. Measuring a mesh
    # normal angle instead can reveal facets on the arc against black.
    impact = t.vmath('CROSS_PRODUCT', rel, ray)
    h = t.mul(.001, t.sub(t.vmath('LENGTH', impact), base.R_EARTH))
    tangent = t.vmath('NORMALIZE', t.vmath('CROSS_PRODUCT', ray, impact))
    z, clear = _extinction(t, h, tangent, maps)
    strength, angle = _scattering(t, ray)
    front = t.sub(1., t.geo['Backfacing'])
    k = t.mul(strength, clear, t.ramp(h, 0., 3.))
    # A cooler sky at the ends of the visible arc; warm aerosol forward
    # scatter is concentrated much closer to the solar direction.
    hue = t.mix(t.ramp(angle, .024, .128), (1., 1., 1.), (.47, .76, 1.48))
    spectral = t.vmath('MULTIPLY', _profile(t, z), hue)
    band = t.plus(t.gain(spectral, k), _low_gaps(t, tangent, z, angle, k))
    # A little forward-scattered light ends on the highest cloud tops.
    fade = t.mul(t.ramp(z, -26., 3.), t.ramp(h, 2., 10., 1., 0.))
    forward = t.gain((.017, .0051, .0037), t.mul(strength, fade, clear))
    join = t.ramp(h, -8., -.8)
    # Keep the haze under the serrations until scattered daylight takes
    # over. A fixed cutoff in geometric height leaves a dark seam at high tops.
    veil = t.gain((.013, .018, .031), t.mul(join, t.ramp(z, 10., 21., 1., 0.)))
    air = t.gain(t.plus(band, t.plus(veil, forward)), front)
    # Rayleigh extinction reddens sunlight passing through low air. A ray
    # which reaches the surface gets the haze term already on that surface.
    trans = t.xyz(t.ramp(z, 8., 28.), t.ramp(z, 12., 34.), t.ramp(z, 16., 44.))
    through = t.mix(t.mul(front, join), (1.,1.,1.), trans)
    t.output(air, through)
    for fc in t.nt.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'


def build():
    col = bpy.data.collections.new('EARTH')
    bpy.context.scene.collection.children.link(col)
    maps = _maps()
    with base.timeline():
        _surface(col, maps)
        _weather(col, maps)
        _air(col, maps)
