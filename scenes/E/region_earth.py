"""The size of home · Earth, seen from the closed side hatch of Columbia.

base.globe supplies each distance, pole, solar vector and shell radius.
Keep the root intact. The weather chart reconstructs a different moment
on each return. All fields use fixed coordinates, with no random draws.
For the tight view, see _outflow, _gulf_cumulus, _ocean and _banks. For the
long hold, see _southern_front and the dust portion of _air.
"""
from math import radians, tau, sin, cos
from mathutils import Quaternion, Vector
import base
import shared

# Three concentric meshes per epoch. 796,608 faces in all.
SEGMENTS = {'E23': 608, 'E8': 328, 'E24': 232}
# Weather reconstruction. Steer the northern westerlies and the South
# Atlantic separately from the tropics between the looks.
WEATHER_EAST_DEG = {'E23': -4.9, 'E8': -2.8, 'E24': -8.4}
NORTHERN_FLOW_DEG = {'E23': -2.4, 'E8': -.8, 'E24': 16.}
SOUTHERN_FLOW_DEG = {'E24': 63.2}
MONSOON_TILT_DEG = 12.5
TRADE_SHEAR_DEG = -2.15
# Local shears, specified on the source chart. Each takes (lat, lon),
# outer and inner radii, angle and fractional expansion of the core.
BRAZIL_OUTFLOW = ((-4.2, -45.2), 7., 2., 31., .40)
CAPE_LOW = ((-40.9, -49.8), 40., 8., -8., .552)
# Trade cloud patch in the local frame of the E23 weather mesh.
GULF_CENTER = (26.8, -82.85)
GULF_SOURCE = (-12., -122.)
GULF_SPACING_FACTOR = 1.92
# Each dry break on the cloud chart uses latitude, longitude,
# outer and inner angular radius, residual optical depth.
DRY_AIR = {
    'E23': ((21.75, -96., 5.6, 2.45, .072),
            (36.1, -76.4, 5.8, .3, .61),
            (41., -115., 5.6, .3, .42)),
    'E8': ((21.75, -96., 5.9, 2.35, .081),
           (42.4, -116., 6.1, .5, .4),
           (22., 175., 15.7, 3.7, .30),
           (7., -125., 11.8, 2.7, .27),
           (-11., -135., 10.3, 2.2, .36)),
    'E24': ((-30., -42., 12., 4., .41),),
}
SIDEREAL_SECONDS = 86164.


class _Field(shared._PlanetShader):
    """Work on the shared material in place. All maps remain shared."""
    def __init__(self, obj):
        # Bind the shared node helpers to the existing material so the
        # factory's maps, relief and animated incidence vectors survive.
        self.mat = obj.data.materials[0]
        self.k = shared._Kit(obj.name)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.link = self.tree.links.new
        self.rows = {}
        self.vector = None
        self.pb = next((n for n in self.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if self.pb is not None:
            # base.globe deduplicates the image IDs as EARTH_earth_<map>_8k.
            self.images = {n.image.name.split('_')[2]: n
                           for n in self.nodes if n.type == 'TEX_ENVIRONMENT'}
            self.vector = self.source(next(iter(self.images.values())), 0)

    @staticmethod
    def source(node, slot):
        return node.inputs[slot].links[0].from_socket

    def smooth(self, x, lo, hi, a=0., b=1.):
        out = self.remap(x, lo, hi, a, b)
        out.node.interpolation_type = 'SMOOTHSTEP'
        return out

    def rotate(self, vector, angle, axis=None, label=''):
        node = self.node('VectorRotate')
        node.label = label
        node.rotation_type = 'Z_AXIS' if axis is None else 'AXIS_ANGLE'
        self.put(node, 'Vector', vector)
        self.put(node, 'Angle', angle)
        if axis is not None:
            self.put(node, 'Axis', axis)
        return node.outputs[0]

    def incidence(self, key):
        geom = self.node('NewGeometry')
        dot = self.v('DOT_PRODUCT', geom.outputs['Normal'], base.SUN[key])
        base._roll_shader(self.tree, key)
        return dot

    def layout(self):
        """Keep the flow legible in the shader editor."""
        cols = {}

        def visit(node, depth):
            if depth <= cols.get(node, -1):
                return
            cols[node] = depth
            for inp in node.inputs:
                for link in inp.links:
                    visit(link.from_node, depth+1)

        visit(next(n for n in self.nodes if n.type == 'OUTPUT_MATERIAL'), 0)
        rows = {}
        for node in list(self.nodes):
            if node not in cols:
                self.nodes.remove(node)
        for node, x in cols.items():
            node.location = (540 - 275*x, rows.get(x, 0))
            if node.label:
                node.width = 222
            rows[x] = node.location.y - (900 if node == self.pb else 409)


def _turn(obj, key, offset=0.):
    """Keep the GEO pose at mid-exposure and turn east at real speed."""
    attitude = obj.rotation_quaternion.copy()
    for frame in sorted({1, 216, *base.SPAN[key], base.MID[key]}):
        sec = (frame-base.MID[key])/base.FPS
        angle = radians(offset) + tau * sec / SIDEREAL_SECONDS
        obj.rotation_quaternion = attitude @ Quaternion((0., 0., 1.), angle)
        obj.keyframe_insert('rotation_quaternion', frame=frame)
    base.interp(obj, ('rotation_quaternion',))


def _ice(s, albedo, ground):
    # The white interior of the July map has minimal texture. Recover
    # the Greenland ice cap's shoulder and the blue ice at its margins
    # from the actual elevation field. Snow remains below thin cloud.
    height = s.images['topo'].outputs[0]
    snow = s.smooth(s.v('DOT_PRODUCT', albedo, (.21, .65, .14)), .66, .93)
    shade = s.smooth(height, .046, .397)
    relief = s.remap(s.noise(67., 3), .325, .69, .90, 1.08)
    shade = s.math('MULTIPLY', shade, relief)
    ice = s.mix(shade, (.175, .339, .481, 1.), (.609, .735, .823, 1.))
    ice.node.label = 'Snowpack above blue ice'
    return s.mix(snow, ground, s.v('MULTIPLY', albedo, ice))


def _ocean(s, albedo, key):
    mask = s.images['water'].outputs[0]
    # Use blue chroma to recover shallow water omitted by the water
    # mask, including channels around the Bahamas.
    shelf = s.v('DOT_PRODUCT', albedo, (-.78, -.22, 1.))
    sea = s.math('MAXIMUM', mask, s.smooth(shelf, .025, .122))
    sea.node.label = 'Ocean, including continental shelves'
    wind = s.noise(35, 5)
    wind.node.label = 'Regional sea state'
    ripples = s.source(s.source(s.pb, 'Normal').node, 'Height')
    chop = s.math('ADD', wind, s.math('MULTIPLY', ripples, .26))
    if key == 'E23':
        # Long streaks of calmer water within a windier patch. Across
        # the Gulf they run roughly east-west with the trades.
        fetch = s.noise(72., 5)
        stretch = s.v('MULTIPLY', s.vector, (.62, 1., 2.48))
        s.put(fetch.node, 'Vector', stretch)
        s.put(fetch.node, 'Distortion', .79)
        stripe = s.remap(fetch, .33, .65, -.127, .127)
        chop = s.math('ADD', chop, stripe)
        rough = s.smooth(chop, .39, .864, .222, .439)
    else:
        rough = s.smooth(chop, .38, .875, .264, .442)
    s.put(s.pb, 'Roughness', s.remap(sea, .11, .85, .90, rough))
    # A low, broad sea return survives under the haze off Senegal.
    specular = {'E23': .274, 'E8': .226, 'E24': .171}[key]
    s.put(s.pb, 'Specular IOR Level', s.remap(sea, .2, .85, .18, specular))
    # Suppress bathymetric contours over deep water. Keep the colour
    # differences over the reefs, shoals and banks.
    shallow = s.v('DOT_PRODUCT', albedo, (-.48, 1., -.115))
    turquoise = s.smooth(shallow, .045, .224)
    # Keep blue-water reflectance quite low. The broad colour of the
    # ocean is mostly scattered sky. Allow richer water at high latitudes
    # and subtle variations across the offshore current boundaries.
    lat = s.math('ABSOLUTE', s.v('DOT_PRODUCT', s.vector, (0., 0., 1.)))
    cold = s.smooth(lat, .35, .86)
    current = s.noise(13., 4)
    s.put(current.node, 'Distortion', 1.6)
    bloom = s.smooth(current, .35, .65, .07, s.remap(cold, 0., 1., .35, .88))
    bloom.node.label = 'Green water beyond the shelf'
    blue = s.mix(bloom, (.0013, .009, .044, 1.), (.0018, .016, .035, 1.))
    blue = s.v('ADD', blue, s.v('MULTIPLY', albedo, (.024, .028, .016)))
    sea_color = s.mix(turquoise, blue, (.007, .189, .210, 1.))
    sea_color.node.label = 'Banks and shoals'
    return sea, sea_color


def _surface(obj, key):
    _turn(obj, key)
    s = _Field(obj)
    albedo = s.images['day'].outputs[0]
    sea, sea_color = _ocean(s, albedo, key)
    # Terrestrial reflectance below the cloud tops. Absorption is
    # strongest in the interior of the desert ochres.
    warm = s.v('DOT_PRODUCT', albedo, (1., -.35, -.65))
    ochre = s.smooth(warm, .13, .33)
    # Isolate exposed rock in the high massifs of the sand sea.
    if key == 'E24':
        high = s.smooth(s.images['topo'].outputs[0], .029, .107)
        rock = s.mix(high, (1.26, .701, .29, 1.), (.465, .243, .199, 1.))
    else:
        high = s.smooth(s.images['topo'].outputs[0], .046, .152)
        rock = s.mix(high, (1.334, .899, .496, 1.), (.764, .607, .528, 1.))
    rock.node.label = 'Sand and bare rock'
    sand = s.mix(ochre, (.752, .721, .733, 1.), rock)
    ground = s.v('MULTIPLY', albedo, sand)
    ground = _ice(s, albedo, ground)
    if key != 'E24':
        # Relief on the high desert falls away through the oblique
        # column of air. Retain the high-frequency normal on the sea.
        normal = s.source(s.pb, 'Normal').node
        terrain = s.source(normal, 'Normal').node
        s.put(terrain, 'Strength', .209)
        ground = s.v('SCALE', ground, s.remap(ochre, 0., 1., .852, .634))
        # Scattering in the humid air below the deck reduces the
        # saturation of the greens before it erases coastal features.
        moisture = s.smooth(s.noise(8.8, 3), .26, .70, .073, .197)
        moisture = s.math('MULTIPLY', moisture, s.smooth(ochre, 0., .64, 1., .34))
        ground = s.mix(moisture, ground, (.039, .072, .102, 1.))
        ground.node.label = 'Boundary layer haze'
    # In humid lowlands the broad albedo changes are muted under
    # scattered light, especially as the ground turns into shade.
    sun = s.incidence(key)
    shade = s.smooth(sun, .06, .94, 1.49, .995)
    if key == 'E24':
        # A long path through the lower atmosphere at dusk. Retain
        # dusk's cool veil over the land as direct light leaves it.
        shade = s.smooth(sun, .055, .845, .52, .993)
        shade.node.label = 'Direct sun fading over eastern Africa'
    land = s.v('SCALE', ground, shade)
    if key == 'E23':
        # The high desert can be seen through a long, dusty column.
        # Subdue the ridges under it. At the far tangent the low air
        # hides the last land/sea contrast beneath the Rayleigh shell.
        axis = s.v('DOT_PRODUCT', s.vector, _chart_vector(37., -112.))
        dust = s.smooth(axis, cos(radians(20.)), cos(radians(5.)), 0., .23)
        land = s.mix(dust, land, (.078, .085, .102, 1.))
        geom = s.source(sun.node, 0).node
        view = s.v('DOT_PRODUCT', geom.outputs['Normal'], geom.outputs['Incoming'])
        land = s.mix(s.smooth(view, .059, .383, .18, 1.), sea_color, land)
        land.node.label = 'Loss of contrast along the tangent'
    s.put(s.pb, 'Base Color', s.mix(sea, land, sea_color))
    s.layout()


def _chart_vector(lat, lon):
    p, t = radians(lat), radians(lon)
    return (cos(p)*cos(t), -cos(p)*sin(t), sin(p))


def _breaks(s, key, coords):
    # Work in chart coordinates. Two round cloud tops in Mexico
    # break up here so they do not read as glints on the glass.
    amount = 1.
    if key == 'E8':
        # Dry air descends in the subtropical highs. Shear the edges
        # in latitude and leave fragments of the denser cloud within.
        winds = s.noise(21., 4)
        s.put(winds.node, 'Distortion', .61)
        perturb = s.remap(winds, .295, .718, -.088, .087)
        coords = s.v('NORMALIZE', s.v('ADD', coords, s.v('SCALE', (.27, .4, 1.), perturb)))
    for lat, lon, outer, inner, low in DRY_AIR[key]:
        dot = s.v('DOT_PRODUCT', coords, _chart_vector(lat, lon))
        dry = s.smooth(dot, cos(radians(outer)), cos(radians(inner)), 1., low)
        amount = s.math('MULTIPLY', amount, dry)
    if key == 'E8':
        preserve = s.smooth(winds, .52, .693, .04, .83)
        amount = s.remap(preserve, 0., 1., amount, 1.)
    amount.node.label = 'Local windows through the overcast'
    return amount


def _shear(s, chart, settings, label):
    # Turn the mapped weather in a local shear, blending out radially.
    location, outer, inner, bend, scale = settings
    center = _chart_vector(*location)
    dot = s.v('DOT_PRODUCT', chart, center)
    w = s.smooth(dot, cos(radians(outer)), cos(radians(inner)))
    stretch = s.v('SUBTRACT', center, chart)
    spread = s.v('ADD', chart, s.v('SCALE', stretch, s.math('MULTIPLY', w, scale)))
    swirl = s.rotate(spread, s.math('MULTIPLY', w, radians(bend)), center, label)
    return s.v('NORMALIZE', swirl)


def _cluster(s, photo, detail, field, centre, sample, k, angle, outer, inner, label):
    # Resample a small patch of weather, in tangent coordinates. Blend
    # by optical depth with the local front as the patch thins out.
    here = Vector(_chart_vector(*centre))
    source = Vector(_chart_vector(*sample))
    turn = here.rotation_difference(source) @ Quaternion(here, radians(angle))
    patch = s.v('SUBTRACT', s.v('SCALE', field, k), (k - 1.) * here)
    axis = s.v('DOT_PRODUCT', s.vector, here)
    weight = s.smooth(axis, cos(radians(outer)), cos(radians(inner)), 0., .98)
    low = s.node('TexEnvironment')
    low.image = photo.image
    s.put(low, 0, s.rotate(patch, turn.angle, turn.axis, label))
    return s.math('MAXIMUM', detail, s.math('MULTIPLY', low.outputs[0], weight))


def _gulf_cumulus(s, photo, detail):
    # Cinch the cell spacing here and taper out over the sun path.
    return _cluster(s, photo, detail, s.vector, GULF_CENTER, GULF_SOURCE,
                    GULF_SPACING_FACTOR, 32., 7.9, 1.6, 'Gulf cumulus')


def _outflow(s, photo, detail):
    # An anvil curls out over northern Brazil. Its lower edge is being
    # lost behind the window seal at the first change of focus. Use
    # a real convective cell, rolling the filaments back in local shear.
    centre = (-.36, -53.4)
    field = _shear(s, s.vector, (centre, 6.4, .45, -46., -.012),
                   'Upper wind across the anvil')
    return _cluster(s, photo, detail, field, centre, (20.85, 123.4),
                    1.825, 26., 8.4, 3.1, 'Anvil at the lower lip')


def _flow(s, key):
    # Coordinates of the shared environment nodes are X, -Y, Z. A
    # positive lookup rotation about +Z thus moves a front east.
    photo = s.images['clouds']
    lat = s.v('DOT_PRODUCT', s.vector, (0, 0, 1))
    pole = s.smooth(lat, .22, .68)
    north = radians(NORTHERN_FLOW_DEG[key] - WEATHER_EAST_DEG[key])
    westerlies = s.math('MULTIPLY', pole, north)
    if key == 'E24':
        # The leading edge of the Atlantic front arcs back towards
        # the Azores, leaving sunlit water in the lee of the band.
        bend = s.v('DOT_PRODUCT', s.vector, _chart_vector(36., -31.))
        curve = s.smooth(bend, cos(radians(23.)), cos(radians(6.)), 0., radians(-9.))
        chart = s.rotate(s.vector, curve, _chart_vector(0., 58.), 'Long wave in the Atlantic')
        return _southern_front(s, key, photo, lat, s.rotate(chart, westerlies))
    if key == 'E23':
        # A curved outflow over Brazil on the satellite chart just
        # slips behind the lower lip. Carry it west in the trades.
        trade = s.smooth(lat, -.047, .137, radians(TRADE_SHEAR_DEG), 0.)
        westerlies = s.math('ADD', westerlies, trade)

    chart = s.rotate(s.vector, westerlies)
    if key == 'E23':
        chart = _shear(s, chart, BRAZIL_OUTFLOW, 'Wind shear over Brazil')
    s.put(photo, 0, chart)
    detail = s.math('MULTIPLY', photo.outputs[0], _breaks(s, key, chart))
    if key == 'E23':
        bow = s.v('DOT_PRODUCT', chart, _chart_vector(*BRAZIL_OUTFLOW[0]))
        anvils = s.smooth(bow, cos(radians(4.2)), cos(radians(1.2)), 1., 2.35)
        anvils.node.label = 'Convective outflow'
        detail = s.math('MULTIPLY', detail, anvils)
        detail = _gulf_cumulus(s, photo, detail)
        detail = _outflow(s, photo, detail)
    return detail


def _southern_front(s, key, photo, lat, chart):
    # In the south use a second air mass from the same chart. Keep
    # coherent eddies intact as they track east below the trade winds.
    southern = s.node('TexEnvironment')
    southern.image = photo.image
    angle = radians(SOUTHERN_FLOW_DEG[key] - WEATHER_EAST_DEG[key])
    track = s.rotate(s.vector, angle)
    drift = s.rotate(track, radians(4.5), _chart_vector(0., -106.))
    cyclone = _shear(s, drift, CAPE_LOW, 'Deep low off the Cape')
    s.put(southern, 0, cyclone)
    shield = s.math('MULTIPLY', southern.outputs[0], _breaks(s, key, cyclone))
    # The low is wrapping a second broken bank toward the coast. A
    # clear tongue of water continues around its western flank.
    subpolar = s.smooth(lat, -.30, -.67, .96, 1.28)
    # The inner spiral thins into cirrus. Keep several filaments
    # visible through the small glass, separating it from the polar band.
    core = s.v('DOT_PRODUCT', s.vector, _chart_vector(-37.2, 21.2))
    optical = s.smooth(core, cos(radians(18.)), cos(radians(3.)), 1., .737)
    subpolar = s.math('MULTIPLY', subpolar, optical)
    shield = s.math('MULTIPLY', shield, subpolar)
    control = s.smooth(lat, -.19, -.463)

    # Over the equator, organised convective clusters are wider than
    # individual cloud cells. Let the humid swaths close and reopen.
    tropics = s.math('ABSOLUTE', lat)
    convergence = s.smooth(tropics, .478, .124)
    tilt = s.math('MULTIPLY', convergence, radians(MONSOON_TILT_DEG))
    band = s.rotate(chart, tilt, _chart_vector(0., 21.), 'Monsoon trough')
    # Bow the wet band towards the Congo Basin.
    axis = s.v('DOT_PRODUCT', s.vector, _chart_vector(3., 23.))
    bow = s.smooth(axis, cos(radians(24.)), cos(radians(5.)), 0., radians(1.8))
    s.put(photo, 0, s.rotate(band, bow, _chart_vector(0., 113.), 'Equatorial convection'))
    moisture = s.noise(19.3, 4)
    s.put(moisture.node, 'Distortion', .33)
    mass = s.smooth(moisture, .352, .635, .251, 1.33)
    # The Atlantic end of the trough is moistest. Toward the inland
    # highlands the anvils let some of the land show through.
    atlantic = s.v('DOT_PRODUCT', s.vector, _chart_vector(4., -4.))
    cover = s.smooth(atlantic, cos(radians(35.)), cos(radians(8.)), .788, 1.345)
    mass = s.math('MULTIPLY', mass, cover)
    mass.node.label = 'Cloud clusters along the convergence zone'
    depth = s.mix(convergence, (1., 1., 1., 1.), mass)
    veil = s.math('MULTIPLY', photo.outputs[0], depth)
    # A break in the northern front and a clear path from the
    # Straits to the Nile. The last fine cloud survives over the coast.
    opening = s.v('DOT_PRODUCT', s.vector, _chart_vector(42., 4.))
    clear = s.smooth(opening, cos(radians(27.)), cos(radians(4.)), 1., .19)
    veil = s.math('MULTIPLY', veil, clear)
    front = s.mix(control, veil, shield)
    front.node.label = 'Southern westerlies'
    # Offshore trade cumulus in the lee of West Africa.
    outer = _cluster(s, photo, front, s.vector, (12., -20.8), (-13., -119.),
                     1.7, 38., 16., 4., 'West African trade cloud')
    # Some of the cumulus has thinned into ragged strips. Keep the
    # end of the convergence zone separate from this lower deck.
    shelf = s.v('DOT_PRODUCT', s.vector, _chart_vector(3., -11.))
    dry = s.smooth(shelf, cos(radians(14.)), cos(radians(4.)), 1., .35)
    return s.math('MULTIPLY', dry, s.mix(.35, front, outer))


def _banks(s, key, mapped):
    # Keep the broad sweep of the mapped fronts. Air drying out between
    # them makes gaps in wisps first. Thick anvils persist above them.
    m = s.math
    humidity = s.noise(10.4, 4)
    humidity.node.label = 'Moisture between fronts'
    weight = s.smooth(humidity, .36, .64, .34, 1.15)
    high = s.smooth(mapped, .08, .53)
    preserve = s.remap(high, 0., 1., weight, 1.)
    if key == 'E8':
        # Trade convergence over the South Pacific. Break the white
        # streak at low solar incidence into groups with space between.
        arc = s.v('DOT_PRODUCT', s.vector, _chart_vector(-19., -149.))
        within = s.smooth(arc, cos(radians(21.)), cos(radians(9.)))
        broken = s.smooth(s.noise(33., 4), .36, .65, .13, 1.36)
        preserve = s.remap(within, 0., 1., preserve, broken)
    return m('MULTIPLY', mapped, preserve)


def _cloud_structure(s, key, density):
    m = s.math
    density.node.inputs[1].default_value = .056
    density.node.inputs[2].default_value = .97
    # Mid-scale convective relief in dense clouds and less fine noise
    # out over the clear sea. Anchor small structure in Earth coordinates.
    flecks = s.source(density.node, 0)
    mapped = _flow(s, key)
    if key != 'E24':
        mapped = _banks(s, key, mapped)
    s.put(flecks.node, 0, mapped)
    noise = s.source(flecks.node, 1)
    amplitude = .156 if key == 'E24' else .11
    noise.node.inputs[3].default_value = -amplitude
    noise.node.inputs[4].default_value = amplitude
    cells = s.noise(249, 4)
    cells.node.label = 'Cellular breaks'
    tufts = m('MULTIPLY', m('SUBTRACT', cells, .50), .42)
    if key != 'E24':
        tufts = m('MULTIPLY', tufts, s.smooth(mapped, 0., .6, .32, 1.53))
    puffs = m('ADD', flecks, tufts)
    if key != 'E24':
        # In frontal sheets, wider towers break through the upper deck.
        # Shape their optical depths as well as their surface normals.
        front = s.smooth(puffs, .27, .73)
        banks = s.noise(43., 5.)
        banks.node.label = 'Patches of deeper cloud'
        relief = 1. if key == 'E23' else .49
        towers = s.smooth(banks, .408, .64, -.257 * relief, .32 * relief)
        puffs = m('ADD', puffs, m('MULTIPLY', front, towers))
    s.put(density.node, 0, puffs)
    bump = s.source(s.pb, 'Normal').node
    s.put(bump, 'Height', puffs)
    s.put(bump, 'Distance', 5500. if key == 'E8' else 7900.)
    s.put(bump, 'Strength', .56)
    return puffs, cells, mapped


def _cloud_shade(s, key, sun, mapped):
    # For billows rising out of the sheet, estimate how much sky is
    # cut off on the side facing the sun. Probe the original satellite
    # field up-sun from the current cell at a separation of one deck
    # height, increasing at low solar elevation. The deck still casts
    # true shadows on the surface. Never project these onto the land.
    lat, lon, north = base.GEO[key]
    _, pose, _ = shared._planet_basis(None, base.DIR[key], base.RANGE[key],
                                     1., lat, lon, north)
    pose = pose @ Quaternion((0., 0., 1.), radians(WEATHER_EAST_DEG[key]))
    ray = pose.inverted() @ Vector(base.SUN[key])
    ray.y *= -1.
    photo = s.images['clouds']
    chart = s.source(photo, 0)
    rise = s.math('DIVIDE', 10400. / base.EARTH_R, s.math('MAXIMUM', .26, sun))
    probe = s.node('TexEnvironment')
    probe.image = photo.image
    s.put(probe, 0, s.v('ADD', chart, s.v('SCALE', ray, rise)))
    blocked = s.math('SUBTRACT', probe.outputs[0], mapped)
    shade = s.smooth(blocked, -.075, .53, 1., .54)
    shade.node.label = 'Directional shelter within cloud banks'
    return shade


def _weather(obj, key):
    _turn(obj, key, WEATHER_EAST_DEG[key])
    s = _Field(obj)
    m = s.math
    sun = s.incidence(key)
    density = s.source(s.pb, 'Alpha')
    puffs, cells, mapped = _cloud_structure(s, key, density)

    # A grazing path through a partial field of clouds crosses more
    # cloud. Cap the slant where a low Sun brings out the last gaps.
    geom = s.source(sun.node, 0).node
    view = s.v('DOT_PRODUCT', geom.outputs['Normal'], geom.outputs['Incoming'])
    if key == 'E24':
        long_path = s.smooth(view, .15, .83, 1.33, .985)
    else:
        long_path = s.smooth(view, .04, .84, 1.78, .955)
    opacity = m('SUBTRACT', 1., m('POWER', m('SUBTRACT', 1., density), long_path))
    fade = s.smooth(sun, -.02, .185, .60, 1.)
    s.put(s.pb, 'Alpha', m('MULTIPLY', opacity, fade))
    # Backscattering cloud tops. A diffuse response alone loses the
    # bright high banks close to the lit limb. Limit at low incidence.
    depth = s.smooth(puffs, .10, .98, .74, 1.045)
    lobe = m('POWER', m('DIVIDE', 2., m('MAXIMUM', .55, m('ADD', view, sun))), .76)
    lobe.node.label = 'Cloud phase response'
    bright = m('MULTIPLY', depth, s.remap(cells, .19, .79, 1.01, 1.61))
    # Low Sun on high banks can leave the tops bright as the
    # desert below begins to turn away.
    sloping = s.smooth(sun, .25, .97, 1.24, 1.)
    bright = m('MULTIPLY', bright, sloping)
    white = s.mix(s.smooth(sun, .018, .27), (.91, .715, .615, 1.), (.9, 1.01, 1.018, 1.))
    if key == 'E24':
        tops = s.smooth(puffs, .12, .86, .944, 1.36)
        # At this distance foreshortened bands are bright enough to
        # merge at the edge. Keep separation between layers of stratus.
        grazing = s.smooth(view, .11, .66, .62, 1.)
        evening = s.smooth(sun, .065, .49, .43, 1.)
        bright = m('MULTIPLY', bright, m('MULTIPLY', grazing, evening))
    else:
        tops = s.smooth(puffs, .33, 1.02, .742, 1.44)
        shelter = _cloud_shade(s, key, sun, mapped)
        bright = m('MULTIPLY', bright, shelter)
        if key == 'E8':
            # The long sunward path dims the last broken banks before
            # night. Let the trade band stand proud of the low cloud.
            dusk = s.smooth(sun, .025, .32, .58, 1.)
            bright = m('MULTIPLY', bright, dusk)
        white = s.mix(s.smooth(puffs, .19, .89), (.592, .818, 1.05, 1.), white)
    bright = m('MULTIPLY', bright, tops)
    s.put(s.pb, 'Base Color', s.v('SCALE', white, m('MULTIPLY', lobe, bright)))
    s.layout()


def _air(obj, key):
    """Retain the shared 60 km Rayleigh shell and optical height model."""
    _turn(obj, key)
    s = _Field(obj)
    m = s.math
    emit = next(n for n in s.nodes if n.type == 'EMISSION')
    tr = next(n for n in s.nodes if n.type == 'BSDF_TRANSPARENT')
    colour = s.source(emit, 'Color')
    tint = s.source(colour.node, 2)
    tint.node.inputs[2].default_value = (.021, .171, .78, 1.)
    # Air column and Sun from the existing shared globe. Radiance drops
    # further at low elevations. Preserve the exponential fall outside.
    optical = s.source(s.source(tr, 'Color').node, 0)
    solar = s.source(s.source(colour.node, 0).node, 0)
    column = s.remap(s.noise(10.5, 4), .207, .782, .755, 1.245)
    column.node.label = 'Uneven maritime haze'
    if key == 'E23':
        # Dense humid summer air over the coast, including the water
        # on both sides of the peninsula. Vary the veil between banks.
        axis = s.v('DOT_PRODUCT', s.coords(), _chart_vector(28., -83.))
        gulf = s.smooth(axis, cos(radians(14.2)), cos(radians(2.4)))
        extra = s.smooth(s.noise(24, 3), .28, .65, .16, .57)
        humid = m('MULTIPLY', gulf, extra)
        s.put(emit, 'Color', s.mix(m('MULTIPLY', humid, .37), colour, (.84, .863, .91, 1.)))
        column = m('MULTIPLY', column, m('ADD', .94, humid))
    if key == 'E24':
        # Soft dust plume across the coast of West Africa. Still the
        # same atmosphere, with the same solar terminator and cutoff.
        axis = s.v('DOT_PRODUCT', s.coords(), _chart_vector(18., -19.))
        dust = s.smooth(axis, cos(radians(22.)), cos(radians(4.8)))
        dust.node.label = 'Saharan aerosol over the Atlantic'
        s.put(emit, 'Color', s.mix(m('MULTIPLY', dust, .18), colour, (.69, .594, .51, 1.)))
        column = m('MULTIPLY', column, m('ADD', 1., m('MULTIPLY', dust, .079)))
        tint.node.inputs[1].default_value = (.26, .612, .962, 1.)
        day = s.smooth(solar, -.05, .69, .617, .898)
        horizon = s.smooth(optical, .087, .48, 1., 1.94)
        thickness = s.smooth(optical, .07, .235, 1.81, 3.12)
    else:
        # Looking across the fainter background, the air progressively
        # conceals ground detail before the last thin, bright tangent.
        tint.node.inputs[1].default_value = (.297, .565, .951, 1.)
        day = s.smooth(solar, -.068, .50, .51, .89)
        horizon = s.smooth(optical, .059, .242, 1., 1.664)
        thickness = s.smooth(optical, .055, .157, 2.13, 4.92)
    slant = m('SUBTRACT', 1., m('POWER', m('SUBTRACT', 1., optical), m('MULTIPLY', column, 1.59)))
    slant.node.label = 'Slant optical path'
    strength = s.source(emit, 'Strength')
    # The shared strength path is (forward scattering * density) * gain.
    forward_scatter = s.source(strength.node, 0).node
    s.put(forward_scatter, 1, slant)
    s.put(strength.node, 1, m('MULTIPLY', day, horizon))
    s.put(tr, 'Color', m('POWER', m('SUBTRACT', 1., optical), m('MULTIPLY', column, thickness)))
    s.layout()


def build():
    """Install all epochs. base.setup_shot selects and light-links them."""
    collection = base.group('EARTH')
    for key, segments in SEGMENTS.items():
        root = base.globe(key, collection, segments=segments)
        parts = {o.name.split('.')[1]: o for o in root.children}
        _surface(parts['Surface'], key)
        _weather(parts['Weather'], key)
        _air(parts['Air'], key)
