"""Flight 376, 11:30. One distant atmosphere in direct and reflected rays.

The shell stays level in the earth frame. Bearings in degrees clockwise from N.
In PROFILE and FRAGMENTS, height is 1000 times the sine-elevation offset from
the sea horizon (5.3 pixels/unit on the common starboard mount). The graph
itself works in unscaled sine-elevation, with zero at the shared 4.18° dip.
"""
from math import radians
import bpy
import numpy as np
from mathutils import Vector

import base
import shared


# Each row places one variation, specified by centre bearing, extent
# either way in degrees, and peak. The west of this view is screen right.
# Width controls in the first two tables are inverse widths. Keep the
# extents within each table separate so the individual lobes taper to their resting values.
# RIM_COMPRESSION narrows the profile about the cream even where the
# sector adjustments are zero. The dip and the bright axis stay fixed.
RIM_COMPRESSION = 1.175
LOW_WIDTH = ((198.1, 8.3, 7.6, 1.265), (210.2, 4.3, 5.3, 1.082), (224.7, 9., 9., .855))
BLUE_WIDTH = ((199.3, 10., 5., .971), (208.8, 4.3, 9.5, 1.078), (224.4, 5.9, 11., .797))
GAPS = ((199.5, 5.11, 4.12, .736), (223.39, 9.15, 10.76, .827))
OCHRE = ((197.3, 4.1, 2.9, .92), (204.2, 3.7, 2.5, .74),
         (217.7, 6.2, 3.1, .9), (229.1, 4.8, 3.8, .72))
WASHOUT = ((205.6, 4.7, 2.8, .56), (218.5, 7.4, 4.55, .275))
EXTINCTION = ((193.3, 14., 12.6, .912), (209.8, 3.6, 3.65, .261),
              (234.25, 20.15, 19., .940))
WEST = ((228.95, 22., 20., .94),)
GREEN = ((205.3, 9.4, 14.3, .97),)

# Preserve the stops and alpha of base.HIGH_AIR. RGB is scene-linear.
HIGH_BLUE = (.0252, .050, .148, 1.)
HIGH_VIOLET = (.028, .0035, .040, 1.)
# A cold patch above the Sun and two very broad colour gradients. Centres
# in the solar tangent frame (right/up, radians), angular radius, RGB ratio.
HIGH_FIELDS = (
    ('Cold upper air', (.013, .008), .042, (.727, .515, .721)),
    ('Violet falloff', (.075, -.089), .119, (.887, .378, .697)),
    ('Deep blue scatter', (-.023, -.002), .068, (1.05, 2.09, 1.69)),
)

# Stationary dust. The Drift keys in the shared shader carry the observer
# through the field.
# Spatial frequency across the sky, vertical squeeze, octaves, roughness.
SCALES = ((3.4, 1., 3., .49), (9.75, 69., 3.5, .518), (127., 8.6, 3., .582))
# The low dust attenuates the rim over much longer paths than its fine
# streaks. The cell sizes here are about 33 km across and 1.9 km high.
AEROSOL = (14.15, 17.4, 3.74, .54)
# Vertical deflection of the aerosol stratification. The contributions have
# horizontal wavelengths of about 35 km, 7.6 km and 800 m.
TURBULENCE = (
    ('Undulation', 13.24, 2.86, 2.6, .43, .0060),
    ('Shear', 61.5, 2.84, 3.2, .56, .00194),
    ('Small eddies', 578., 1.62, 1.75, .60, .00061),
)


# Control points for the cubic reconstruction of Afterglow. Scene linear.
PROFILE = (
    (-50, (.016, .010, .009)), (-25, (.022, .014, .014)),
    (-18, (.029, .017, .015)), (-12, (.036, .022, .018)),
    (-6, (.048, .027, .022)), (0, (.17, .059, .039)),
    (6, (.59, .175, .068)), (10, (.945, .367, .129)),
    (13, (1.16, .615, .213)), (15.7, (2.32, 1.746, .58)),
    (18, (5., 4.958, 1.571)), (22.5, (.13, 1.54, 1.36)),
    (28.5, (.107, .312, .793)), (35, (.072, .113, .49)),
    (42, (.034, .049, .231)), (48, (.027, .034, .136)),
    (54, (.019, .026, .091)), (60, (.015, .020, .067)),
    (66, (.0125, .016, .055)), (72, (.011, .014, .048)),
    (78, (.0095, .012, .041)), (84, (.008, .010, .034)),
    (96, (.007, .008, .026)), (112, (.0073, .007, .023)),
    (147, (.0077, .0068, .022)), (174, (.008, .009, .028)),
    (200, (.022, .030, .085))
)


def source(node, i=0):
    return node.inputs[i].links[0].from_node


def reset_ramp(n, points, interp):
    r = n.color_ramp
    while len(r.elements) > 2:
        r.elements.remove(r.elements[-1])
    r.interpolation = interp
    # Set the extremes first so insertion never swaps element identities.
    first, last = r.elements
    first.position, first.color = points[0]
    last.position, last.color = points[-1]
    for x, rgba in points[1:-1]:
        r.elements.new(x).color = rgba


class Rim(shared._Graph):
    """Use the shared graph helpers on the existing shell and material."""
    def __init__(self, mat):
        self.mat, self.tree = mat, mat.node_tree
        self.n = self.tree.nodes
        self.heights = {}
        self.direction = source(source(self.n['High air'])).outputs[0]
        self.after = self.n['Afterglow']
        self.normalized = source(self.after)
        self.height = source(self.normalized).outputs[0]
        self.streaks = self.n['Distant streaks']
        self.noises = sorted((n for n in self.n if n.type == 'TEX_NOISE'),
                             key=lambda n: n.inputs['Scale'].default_value)

    def connect(self, socket, node, i):
        self.tree.links.new(socket, node.inputs[i])

    def math(self, op, a, b=0.):
        return super().math(op, a, b, 0)

    def vec(self, op, a, b=None):
        out = super().vec(op, a, b, 0)
        return out.node.outputs['Value'] if op == 'DISTANCE' else out

    def linear(self, x, slope, offset):
        n = self.node('Math', 0)
        n.operation = 'MULTIPLY_ADD'
        return self.bind(n, [(0, x), (1, slope), (2, offset)])

    def smooth(self, x, a, b):
        n = self.node('MapRange', 0)
        n.interpolation_type = 'SMOOTHERSTEP'
        return self.bind(n, [(0, x), (1, a), (2, b)])

    def mix(self, name, fac, a, b, mode='MIX'):
        n = self.node('MixRGB', 0, name)
        n.blend_type = mode
        return self.bind(n, [(0, fac), (1, a), (2, b)])

    def sector(self, name, peaks, rest=0.):
        n = self.node('ValToRGB', 0, name)
        a, b = self.bounds
        stops = [(a, rest)]
        for deg, left, right, amount in peaks:
            stops.extend([(deg-left, rest), (deg, amount), (deg+right, rest)])
        stops.append((b, rest))
        reset_ramp(n, [((d-a)/(b-a), (k, k, k, 1.)) for d, k in sorted(stops)], 'EASE')
        return self.bind(n, [(0, self.azimuth)])

    def layout(self):
        """Put inputs to the left, close to their users in the shader editor."""
        consumers = {n: [] for n in self.n}
        for link in self.tree.links:
            consumers[link.from_node].append(link.to_node)
        depth = {}

        def column(n):
            if n not in depth:
                depth[n] = 1 + max((column(c) for c in consumers[n]), default=-1)
            return depth[n]

        columns = {}
        for node in self.n:
            columns.setdefault(column(node), []).append(node)
        for i, nodes in sorted(columns.items()):
            heights = {'TEX_NOISE': 540, 'VALTORGB': 365, 'MAP_RANGE': 375,
                       'VECTOR_ROTATE': 380, 'TEX_COORD': 345, 'TEX_IMAGE': 410, 'VALUE': 150}
            nodes.sort(key=lambda n: -max((c.location.y for c in consumers[n]), default=0))
            y = sum(heights.get(n.type, 280) for n in nodes) * .5
            for n in nodes:
                n.location = (310 * (len(columns)-i-1), y)
                y -= heights.get(n.type, 280)
                n.select = False


def earth_drift(g):
    """Linear travel through both edit handles. The sky itself stays level."""
    v = g.n['Drift'].outputs[0]
    for frame in (1, base.LAST):
        v.default_value = -base.V_LAND.x * (frame-1) / (base.FPS * base.HORIZON_M)
        v.keyframe_insert('default_value', frame=frame)
    action = g.tree.animation_data.action
    action.name = 'AIR_Distant dust'
    for curve in action.fcurves:
        curve.extrapolation = 'LINEAR'
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'

    shift = v.links[0].to_node
    dy = g.math('MULTIPLY', v, base.V_LAND.y / base.V_LAND.x)
    g.connect(dy, shift, 1)
    # Intersect horizontal sight lines with a stationary ring at tangent
    # range. Keeping only the transverse displacement prevents 3D noise
    # sliding through the ring in depth and changing the shape of a streak.
    cross = shift.outputs[0].links[0].to_node
    readers = [link.to_node for link in cross.outputs[0].links]
    cross.operation = 'CROSS_PRODUCT'
    horizontal = g.vec('MULTIPLY', g.direction, (1., 1., 0.))
    g.connect(g.vec('NORMALIZE', horizontal), cross, 0)
    arc = g.node('SeparateXYZ', 0)
    g.connect(cross.outputs[0], arc, 0)
    theta = g.math('ARCSINE', arc.outputs['Z'])
    g.parallax = theta
    advect = g.node('VectorRotate', 0, 'Translation at tangent range')
    advect.rotation_type = 'Z_AXIS'
    g.field = g.bind(advect, [('Vector', g.direction), ('Angle', theta)])
    for reader in readers:
        g.connect(g.field, reader, 0)

    # atan2 centred on south. All masks return to neutral before the wrap.
    sep = g.node('SeparateXYZ', 0)
    g.connect(g.vec('SCALE', g.field, -1.), sep, 0)
    angle = g.math('ARCTAN2', sep.outputs[0], sep.outputs[1])
    lo, hi = base.S5_BEARINGS
    a, b = g.bounds = lo - 19., hi + 24.
    g.azimuth = g.linear(angle, 1./radians(b-a), (180.-a)/(b-a))


def high_air(g):
    """Large colour changes in fixed sky directions. Leave the feathers clear."""
    high = g.n['High air']
    high.color_ramp.elements[1].color = HIGH_BLUE
    high.color_ramp.elements[-1].color = HIGH_VIOLET
    colour = high.outputs[0]
    for name, (x, y), radius, ratio in HIGH_FIELDS:
        axis = (base.U + base.Q @ Vector((x, y, 0.))).normalized()
        # Extend the blue along the sky, across the flight path. A round
        # concentration here reads as a separate light behind the belly.
        point = g.direction
        if name == 'Deep blue scatter':
            along = base.Q @ Vector((.735, -.678, 0.))
            x_along = g.vec('DOT_PRODUCT', g.vec('SUBTRACT', point, axis), along)
            point = g.vec('ADD', point, g.vec('SCALE', along * -.452, x_along))
        weight = g.smooth(g.vec('DISTANCE', point, axis), radius, 0.)
        colour = g.mix(name, weight, colour, (*ratio, 1.), 'MULTIPLY')
    # Small differences in scattered light on angular scales of a degree
    # or so. Fix the path to the sky, independent of the banks far below.
    clarity = g.bind(g.node('TexNoise', 0, 'High scatter'),
                     [(0, g.direction), ('Scale', 29.), ('Detail', 2.7), ('Roughness', .43)])
    factor = g.linear(clarity, .90, .05)
    haze = g.mix('Path through the blue', factor, (.88, .665, .718, 1.), (1.12, 1.335, 1.282, 1.))
    colour = g.mix('High transmission', 1., colour, haze, 'MULTIPLY')
    # Across the sky the small differences in column thickness are
    # longer along the prevailing shear than across it. There are no
    # discrete cloud silhouettes this high up.
    axis = base.Q @ Vector((.993, -.118, 0.))
    cross = g.vec('DOT_PRODUCT', g.direction, axis)
    shift = g.linear(clarity, .036, -.018)
    stretch = g.vec('SCALE', axis, g.linear(cross, 3.46, shift))
    trace = g.vec('ADD', g.direction, stretch)
    lamina = g.bind(g.node('TexNoise', 0, 'Thin air'),
                    [(0, trace), ('Scale', 36.), ('Detail', 3.6), ('Roughness', .48)])
    light = g.mix('High shear', lamina, (.801, .845, .901, 1.), (1.199, 1.155, 1.099, 1.))
    colour = g.mix('High path', 1., colour, light, 'MULTIPLY')
    g.connect(colour, g.n['Zenith'], 2)


def turbulence(g):
    """Distort only the low, distant striations. Preserve the upper rim."""
    dz = 0.
    for name, scale, z, detail, rough, amp in TURBULENCE:
        p = g.vec('MULTIPLY', g.field, (1., 1., z))
        n = g.node('TexNoise', 0, name)
        noise = g.bind(n, [(0, p), ('Scale', scale), ('Detail', detail), ('Roughness', rough)])
        dz = g.linear(g.math('SUBTRACT', noise, .5), amp, dz)
    shear = g.bind(g.node('CombineXYZ', 0), [(2, dz)])
    return g.vec('ADD', g.field, shear)


def dust_density(g, gaps):
    """Modulate shared shelf and fine opacity. Let clear stretches survive."""
    for n, (size, squeeze, detail, rough) in zip(g.noises, SCALES):
        source(n).inputs[1].default_value = (1., 1., squeeze)
        n.inputs['Scale'].default_value = size
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
    source(g.height.node, 1).inputs[1].default_value = .005
    air = turbulence(g)
    for n in g.noises[1:]:
        g.connect(air, source(n), 0)

    # Keep the height and frequency mixer from shared.horizon. The two
    # nodes for linear clipping give way to a softer roll-off in dust_top.
    limit = source(g.streaks)
    offset = source(limit)
    density = source(offset)
    g.n.remove(limit)
    g.n.remove(offset)
    source(density, 1).inputs[1].default_value = -18.84
    weights = source(density)
    source(weights).inputs[1].default_value = .67
    source(weights, 1).inputs[1].default_value = .33
    clump = g.bind(g.node('TexNoise', 0, 'Streaks in groups'),
                   [(0, g.field), ('Scale', 7.8), ('Detail', 2.2), ('Roughness', .58)])
    clusters = g.linear(g.smooth(clump, .364, .636), .64, .359)
    contrast = g.linear(gaps, .133, clusters)
    grit = g.linear(g.n['Small eddies'].outputs[0], .125, -.5625)
    fine = g.math('ADD', weights.outputs[0], grit)
    optical = g.linear(fine, contrast, .5)
    g.connect(optical, density, 0)
    uplift = g.linear(gaps, .171, .034)
    return optical, g.math('ADD', density.outputs[0], uplift)


def dust_top(g, gaps, density):
    """Thin edges near the top of the same layer, a little higher to the west."""
    shear = g.n['Shear'].outputs[0]
    wave = g.linear(g.n['Undulation'].outputs[0], .01344, -.00672)
    ripple = g.linear(shear, .00337, -.001685)
    mean = g.linear(g.azimuth, -.02301, -.00145)
    offset = g.math('ADD', mean, g.math('ADD', wave, ripple))
    d = g.math('ADD', g.height, offset)
    # A soft underside joins the haze. Shear varies both the width and
    # opacity of the much finer crest, leaving intermittent clear sky.
    tufts = g.smooth(shear, .314, .666)
    width = g.linear(tufts, .00188, .000717)
    crown = g.smooth(d, width, -.00051)
    lower_fade = g.smooth(d, -.00485, -.00055)
    edge = g.math('MULTIPLY', gaps, g.math('MULTIPLY', crown, lower_fade))
    edge = g.math('MULTIPLY', edge, g.linear(tufts, .648, .54))
    veil = g.smooth(g.linear(edge, .171, density), .263, .750)
    g.connect(veil, g.streaks, 0)


def dust_colour(g, optical, west, depth, patches):
    """Ochre near the light, cooler in the shadow of the deeper western dust."""
    h = g.height
    scatter = g.smooth(h, -.0085, .014)
    tint = g.mix('Low scatter', scatter, g.n['Dust colour'].outputs[0], (.249, .127, .067, 1.))
    ochre = g.math('MULTIPLY', scatter, patches)
    tint = g.mix('Ochre', ochre, tint, (1.32, 1.70, 1.18, 1.), 'MULTIPLY')
    # Distant filaments vanish into the unlit air below the horizon.
    variation = g.smooth(h, -.018, .005)
    optical = g.linear(g.math('SUBTRACT', optical, .5), variation, .5)
    tint = g.vec('SCALE', tint, g.linear(optical, -1.05, 1.525))
    foot = g.smooth(g.math('ABSOLUTE', h), .021, 0.)
    wash = g.linear(g.smooth(optical, .76, .24), 1.14, .348)
    wash = g.math('MULTIPLY', wash, g.math('MULTIPLY', west, foot))
    tint = g.mix('Rose light in the dust', wash, tint, (.062, .041, .048, 1.), 'ADD')
    # The same optical depth attenuates both the lit upper surface and
    # the rim behind it. The dim scatter beneath the copper survives.
    path = g.math('MULTIPLY', scatter, depth)
    tint = g.mix('Shielded grains', path, tint, (.255, .173, .21, 1.), 'MULTIPLY')
    # Grazing view through the western dust. Keep the low scattered
    # mauve return, even within long columns of absorbing warm grains.
    far = g.math('MULTIPLY', depth, west)
    # The last cool light falls away below the illuminated grains.
    skirt = g.linear(scatter, .65, .35)
    skirt = g.math('MULTIPLY', foot, skirt)
    tint = g.mix('Distant return', g.math('MULTIPLY', far, skirt),
                 tint, (.054, .064, .068, 1.), 'ADD')
    g.connect(tint, g.streaks, 2)


def spectral_profile(g):
    """Anchor the cream at +17 while the thickness varies above and below."""
    # Blender clamps the result of a cubic ramp. Give it sufficient
    # headroom for interpolation, then restore the scene radiance.
    reset_ramp(g.after, [(.2+.004*h, (*(c*.20 for c in rgb), 1.))
                         for h, rgb in PROFILE], 'B_SPLINE')
    band = g.vec('SCALE', g.after.outputs[0], 5.)
    below = g.sector('Thickness in dust', LOW_WIDTH, 1.)
    above = g.sector('Stratospheric falloff', BLUE_WIDTH, 1.)
    h = g.height
    k = g.mix('Thickness', g.smooth(h, .012, .024), below, above)
    # Let the shoulder swell gently, independent of the finer streaks.
    swell = g.linear(g.n['Undulation'].outputs[0], .237, .8815)
    k = g.math('MULTIPLY', k, g.math('MULTIPLY', swell, RIM_COMPRESSION))
    k = g.mix('Uniform above the scattering layer', g.smooth(h, .066, .132), k, (1.,)*4)
    dh = g.math('SUBTRACT', h, .017)
    g.connect(g.linear(dh, k, .017), g.normalized, 0)
    return band, g.math('ABSOLUTE', dh)


def core_and_shoulder(g, band, distance, west, depth, patches):
    """Clear windows, greener aqua toward 205°, more extinction westwards."""
    taper = g.smooth(distance, .023, 0.)
    win = g.math('MULTIPLY', taper, g.sector('Clear windows', WASHOUT))
    core = g.mix('Ivory', win, band, (1.82, 1.86, 1.91, 1.), 'MULTIPLY')
    d = g.math('ABSOLUTE', g.math('SUBTRACT', g.height, .025))
    aqua = g.math('MULTIPLY', g.smooth(d, .014, 0.), g.sector('South', GREEN))
    core = g.mix('Lagoon', aqua, core, (.46, 1.32, .926, 1.), 'MULTIPLY')
    # Let the cooler light through near the top of the western dust.
    path = g.math('MULTIPLY', g.smooth(distance, .051, .006), west)
    core = g.mix('Pale western sky', path, core, (.95, .965, 1.23, 1.), 'MULTIPLY')
    # The long slant path through the high haze is visible against the
    # blue band. Cooler violet gets through just above the dusty air.
    low = g.smooth(g.height, .016, .030)
    shoulder = g.math('MULTIPLY', low, g.smooth(g.height, .063, .032))
    extinction = g.math('MULTIPLY', shoulder, depth)
    core = g.mix('Fading blue', extinction, core, (1.44, .87, .785, 1.), 'MULTIPLY')
    # The ochre patches also tint transmitted light just above the copper.
    foot = g.math('ABSOLUTE', g.math('SUBTRACT', g.height, .0045))
    ochre = g.math('MULTIPLY', g.smooth(foot, .015, .001), patches)
    core = g.mix('Ochre in transmission', ochre, core, (1.10, 1.282, 1.098, 1.), 'MULTIPLY')
    loss = g.math('MULTIPLY', depth, g.smooth(distance, .069, .012))
    core = g.mix('Selective extinction', loss, core, (.124, .060, .107, 1.), 'MULTIPLY')
    # Some scattered light remains under the copper even at high opacity.
    bounce = g.math('MULTIPLY', loss, g.smooth(g.height, .012, -.004))
    core = g.mix('Low twilight', bounce, core, (.023, .016, .014, 1.), 'ADD')
    column = g.math('MULTIPLY', west, loss)
    column = g.math('MULTIPLY', column, g.smooth(g.height, .016, .009))
    core = g.mix('Deep paths', column, core, (.096, .134, .128, 1.), 'ADD')
    core = strata(g, core)
    core = transmission(g, core)
    core = inversion_edge(g, core)
    g.connect(core, g.n['Zenith'], 1)


def strata(g, sky):
    """In the grazing view, the transition from dust to clear air is layered.
    A shallow warm inversion, then cooler extinction and blue scatter.
    The long undulations are shared. The thinner layers break first.
    """
    swell = g.n['Undulation'].outputs[0]
    shear = g.n['Shear'].outputs[0]
    dz = g.linear(swell, .009, -.0045)
    dz = g.linear(shear, .0026, dz)
    h = g.math('ADD', g.height, dz)
    drift = g.n['Streaks in groups'].outputs[0]
    for name, height, width, tint, patch, a, b in (
        ('Dust inversion', .0126, .0038, (.762, .57, .55, 1.), shear, .34, .60),
        ('Low aerosols', .022, .0042, (1.09, .942, .697, 1.), drift, .361, .633),
        ('Blue fringe', .0295, .0055, (.781, .69, .92, 1.), swell, .649, .396),
    ):
        dist = g.math('ABSOLUTE', g.math('SUBTRACT', h, height))
        amount = g.math('MULTIPLY', g.smooth(dist, width, 0.), g.smooth(patch, a, b))
        sky = g.mix(name, amount, sky, tint, 'MULTIPLY')
    # Slight violet shift at the upper edge of the cobalt. Keep it
    # stationary in the high air, independent of the dust.
    path = g.smooth(g.n['High scatter'].outputs[0], .715, .285)
    low = g.smooth(g.height, .031, .060)
    high = g.smooth(g.height, .147, .064)
    strength = g.math('MULTIPLY', path, g.math('MULTIPLY', low, high))
    return g.mix('Upper fall', strength, sky, (1.26, .951, 1.09, 1.), 'MULTIPLY')


def transmission(g, core):
    """Unequal paths through the low dust, with a finer edge in denser air."""
    h = g.height
    scale, squeeze, detail, rough = AEROSOL
    field = g.vec('MULTIPLY', g.field, (1., 1., squeeze))
    haze = g.bind(g.node('TexNoise', 0, 'Aerosol columns'),
                  [(0, field), ('Scale', scale), ('Detail', detail), ('Roughness', rough)])
    depth = g.smooth(haze, .304, .713)
    tint = g.mix('Long paths', depth, (1.17, 1.24, 1.28, 1.), (.725, .610, .558, 1.))
    low = g.smooth(h, .035, .007)
    core = g.mix('Dust in the light', low, core, tint, 'MULTIPLY')
    # At the top of the denser low dust, long paths leave a narrow shadow.
    front = g.linear(g.n['Undulation'].outputs[0], .0084, .00408)
    front = g.linear(g.n['Shear'].outputs[0], .0031, front)
    front = g.linear(g.n['Small eddies'].outputs[0], .00134, front)
    delta = g.math('SUBTRACT', front, h)
    top = g.smooth(delta, -.00074, .00055)
    bottom = g.smooth(delta, .0065, .00028)
    column = g.linear(g.n['Streaks in groups'].outputs[0], .43, haze)
    strength = g.smooth(column, .537, .96)
    factor = g.math('MULTIPLY', g.math('MULTIPLY', strength, top), bottom)
    return g.mix('Extinction at inversion', factor, core, (.485, .569, .655, 1.), 'MULTIPLY')


# Fine rifts in the copper including the two larger gaps. The dust has
# a sharp top and a diffuse skirt. Each knot controls bearing, apparent height in mrad
# above the sea horizon, thickness in mrad and extra slant optical depth.
# A mrad here subtends about 380 m or just over five pixels on the mount.
FRAGMENTS = (
    ((194., 10.1, .54, 0.), (196.7, 11.8, 1.19, .26), (197.8, 12.4, .87, .80),
     (198.4, 12.6, .76, .54), (199.5, 12.4, .36, .56), (201.2, 12.8, .15, 0.)),
    ((197.1, 14.7, .13, 0.), (198.7, 15.12, .35, .48), (199.6, 15.87, .78, 1.12),
     (199.87, 15.55, .45, .73), (200.2, 15.61, .32, .52), (202.8, 16.3, .13, 0.)),
    ((198.9, 9., .27, 0.), (200.3, 9.2, .92, .5), (201.3, 9.71, .85, .88),
     (203.3, 10.7, .32, .36), (204.8, 10.81, .25, 0.)),
    ((208.3, 12.36, .22, 0.), (210.58, 13.3, .71, .855), (211.15, 12.8, .42, .51),
     (213.5, 11.32, .24, 0.)),
    ((219.5, 11.81, .14, 0.), (220.6, 11.04, .55, .56), (222.2, 12.55, .36, .2),
     (224.9, 12.17, .19, 0.)),
    ((224.6, 14.81, .22, 0.), (227.26, 14.58, .31, .35), (228.7, 14.1, .68, .94),
     (229.5, 13.67, .44, .22), (232.4, 13.36, .21, 0.)),
    ((230.5, 11.81, .23, 0.), (232.9, 13.5, .28, .53), (233.72, 13.48, .69, .58),
     (235.1, 12.05, .47, .27), (237.65, 12.67, .2, 0.)),
)

# Higher, wind-stretched edges. These clouds of dust are thinner and
# spread more nearly horizontally than the low crests.
MASK_TOP_MRAD = 24.2
SHEETS = (
    # The easterly edge is seen nearly end-on. It trails out above the
    # lower dust, narrowing to a sliver where the ivory shows through.
    ((190.7, 17.4, .29, 0.), (192.75, 20.1, 1.5, 1.08), (193.9, 19.53, 1.02, 1.08),
     (194.7, 18.56, .62, .49), (195.36, 18.1, .38, .18), (196.6, 18.13, .43, .78),
     (198.7, 18.45, .1, 0.)),
    # One high, ragged tongue where the two bright openings part.
    ((206.72, 15.31, .2, 0.), (208.57, 15.83, .45, .59), (209.14, 15.76, .72, .86),
     (209.41, 16.56, 1.17, 1.12), (209.9, 16.51, 1.22, 1.34),
     (210.49, 16.11, .73, .86), (211.77, 15.14, .32, .23), (213.63, 15.32, .16, 0.)),
)


def edge_depth():
    """Bake just a strip of optical depth at the distant temperature inversion.
    Integrate in angular coordinates so parallax stays with the shared dust.
    The packed mask needs no extra transparent layers or time samples.
    """
    nx, ny = 5760, 176
    bearing = 190. + (np.arange(nx, dtype='f')+.5) * (48./nx)
    altitude = (np.arange(ny, dtype='f')[:, None]+.5) * (MASK_TOP_MRAD/ny)
    tau = np.zeros((ny, nx), dtype='f')
    glints = np.zeros_like(tau)
    rng = np.random.default_rng(7350)
    fine = np.random.default_rng(181)

    for arc in FRAGMENTS + SHEETS:
        az, h, thick, path = np.array(arc).T
        segment = slice(*np.searchsorted(bearing, [az[0]-.2, az[-1]+.2]))
        angle = bearing[segment]
        x = (angle-angle[0])*radians(1.)*1000.

        def eddy(period):
            # 1D correlated offsets along each front, in mrad.
            u = x/period + rng.uniform()
            i = u.astype(int)
            f = u-i
            a = rng.standard_normal(i[-1]+2)
            return a[i]+(a[i+1]-a[i])*(f*f*(3.-2.*f))

        drift = .10*eddy(5.7) + .046*eddy(1.34)
        level, scale, opacity = (np.interp(angle+drift, az, y) for y in (h, thick, path))
        lift = .26*eddy(9.2) + .125*eddy(2.53) + .077*eddy(.82) + .047*eddy(.32)
        heads = np.clip(.57+.41*eddy(2.47)+.18*eddy(.533), 0., 1.)
        level += lift + scale*heads**2*.483
        scale *= np.clip(.82 + .26*eddy(4.12) + .2*eddy(.86), .27, 1.6)
        opacity *= np.clip(.71+.32*eddy(7.6)+.18*eddy(1.79)+.23*heads, .016, 1.33)
        if arc in SHEETS:
            # Integrate along the wind. Greater spread beneath the top
            # keeps the fine structure from printing down through the layer.
            level = .76*level + .24*np.interp(angle, az, h)
            scale = .28*scale + .72*np.interp(angle, az, thick)
            opacity = .54*opacity + .46*np.interp(angle, az, path)
            d = (altitude-level)/(scale+.07)
            edge = np.exp(-.5*(d/np.where(d>0., .32, .65))**2)
            hem = np.exp(-.5*((d+1.02)/1.19)**2)
            for layer, width, shift, weight in ((edge, 2.7, 0., .93), (hem, 22., -17., .62)):
                # Projected widths and displacement in map samples.
                kernel = np.exp(-.5*((np.arange(-96,97)-shift)/width)**2)
                kernel /= kernel.sum()
                blurred = np.array([np.convolve(row, kernel, 'same')
                                    for row in layer*opacity])
                tau[:, segment] += blurred * weight
            continue
        # Fine turbulent mixing and shear. The coarser grains fall farther
        # down. They leave a long, optically thin tail under the crest.
        d = (altitude-level)/(scale+.05)
        cap = np.exp(-.5*(d/np.where(d>0., .31, .83))**2)
        tail = np.exp(-.5*((d+1.16)/1.43)**2)
        # Wind combs dust away from each high knot. Offset the eddies
        # by elevation to avoid vertically repeated contrast at the edge.
        noise = fine.standard_normal(len(x)+4)
        offset = x + .93*(altitude-level)
        comb = np.interp(offset, np.linspace(x[0]-.25, x[-1]+.25, len(noise)), noise)
        opacity = opacity*np.clip(1. + .239*comb, .31, 1.6)
        tau[:, segment] += opacity*(cap + .28*tail)
        # The uppermost dust just catches the light through the clear
        # air above the inversion. Keep it tied to thicker concentrations.
        tip = np.exp(-.5*((altitude-level-scale*.48)/.164)**2)
        glints[:, segment] += tip*opacity*heads

    image = bpy.data.images.new('AIR_Inversion', nx, ny, alpha=False, is_data=True)
    rgba = np.ones((ny, nx, 4), dtype='f')
    # R is extinction integrated along the sightline. G is the fine
    # scatter from the uppermost illuminated grains.
    rgba[:, :, 0] = 1.-np.exp(-tau)
    rgba[:, :, 1] = np.minimum(1., glints)
    rgba[:, :, 2] = 0.
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image


def inversion_edge(g, sky):
    """Use the same earth-fixed coordinates and small eddies as the dust."""
    a, b = g.bounds
    u = g.linear(g.azimuth, (b-a)/48., (a-190.)/48.)
    # A sight line lifted h above the sea horizon grazes the air at a
    # range shorter by about R_earth * h. Correct only the excess parallax
    # of these tops (roughly 360-410 km). The blue above stays still.
    delta = g.linear(g.height, -base.EARTH_R/base.HORIZON_M, 1.)
    near = g.math('DIVIDE', 1., g.math('MAXIMUM', delta, .69))
    excess = g.math('MULTIPLY', g.parallax, g.math('SUBTRACT', near, 1.))
    u = g.linear(excess, -1./radians(48.), u)
    h = g.linear(g.n['Small eddies'].outputs[0], .001, -.0005)
    h = g.math('ADD', h, g.height)
    v = g.math('MULTIPLY', h, 1000./MASK_TOP_MRAD)
    coords = g.bind(g.node('CombineXYZ', 0), [(0, u), (1, v)])
    tex = g.node('TexImage', 0, 'Distant inversion')
    tex.image = edge_depth()
    tex.extension = 'CLIP'
    split = g.node('SeparateColor', 0)
    g.connect(g.bind(tex, [(0, coords)]), split, 0)
    sky = g.mix('Fine dust extinction', split.outputs[0], sky, (.077, .040, .037, 1.), 'MULTIPLY')
    return g.mix('Cap scatter', split.outputs[1], sky, (1.69, 1.47, 1.33, 1.), 'MULTIPLY')


def build():
    base.make_air()
    g = Rim(base.air_mat())
    earth_drift(g)
    high_air(g)
    gaps = g.sector('Copper breaks', GAPS)
    west = g.sector('Western dust', WEST)
    optical, density = dust_density(g, gaps)
    dust_top(g, gaps, density)
    depth = g.sector('Aerosol depth', EXTINCTION)
    patches = g.sector('Ochre patches', OCHRE)
    dust_colour(g, optical, west, depth, patches)
    band, distance = spectral_profile(g)
    core_and_shoulder(g, band, distance, west, depth, patches)
    g.layout()
