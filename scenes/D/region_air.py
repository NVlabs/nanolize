"""Four seconds • 001, 10:50:30 UT. A glimpse of the penumbra.

One shared.horizon surface for both sightlines and reflections. Track and
trim are on its parent. The shader works in east, north, up coordinates.

S1 reveals 65–68° true, then 60–66° at the port gap. Tune BANKS,
LOW_FRINGE, STREAK and HAZE here. HIGH_SCATTER, HIGH_EDGE and HIGH_TRAIL
shape the visor light. LIGHT_KEYS controls the decay. Dust warmth and Edge warmth
give the two distances separate cues without moving the geometric horizon.
Low dust samples a spherical layer at 2550 m, within the same shader.
"""
import math
import random

import bpy

import base
import shared


PREFIX = 'AIR_EMIT_far'
SEED = 376
# (true azimuth, half-width, height above rim, half thickness)
# degrees horizontally, milliradians vertically. 1 mrad is about 3.5 px
# high at the gap beside the headset. The shape tables give the counts.
# Each row holds a body, a lower channel, and a trailing wisp.
BANKS = (
    ((61.28, 4.94, 10.85, 6.10), (62.53, 1.87, 8.92, 2.47), (60.63, 4.02, 15.95, 1.85)),
    ((66.11, 2.25, 16.85, 4.67), (65.61, 1.38, 13.98, 1.82), (64.86, 2.27, 20.82, 1.68)),
)
LOW_FRINGE = (63.72, 2.32, 6.81, 2.08)
# Each gap has its own depth and reach up the veil.
RIFTS = (((61.76, 1.17, 2.9, 7.1), .86),
         ((64.43, .71, 2.0, 5.8), .93),
         ((66.19, .79, 5.1, 8.4), .66))
HAZE = (64.67, 4.73, 33.8, 10.8)
STREAK = (64.04, 2.73, 20.18, 2.38)
# Across the line of sight in the near bank, about 2 km.
FRINGE_OFFSET_M = 2060.
HIGH_SCATTER = (base.SUN_AZ+1., 15.4, 81., 51.)
HIGH_EDGE = (base.SUN_AZ+3.3, 8.46, 94.1, 8.7)
HIGH_TRAIL = (base.TRACK+3.27, 9.28, 80.1, 13.8)
COPPER = tuple(1.14*c+.084 for c in shared._linear(shared.COPPER)[:3]) + (1.,)
SIN_DIP = math.sqrt(1. - (shared.EARTH_RADIUS/(shared.EARTH_RADIUS+base.ALTITUDE))**2)
RANGE_M = 365000.    # m to a far layer, 1.63 km travelled across S1
EDGE_RANGE_M = 174000.   # nearer scatter above the two banks

# Local frame, gain, partial, warmth low down, warmth at the upper edge.
# Low dust loses its colour between beats three and four. The higher
# scatter holds a beat longer, just as the pilot clears the sightline.
LIGHT_KEYS = (
    (-30, .422, 1.00, 1.00, 1.00),
    (1,   .405, .997, .954, .987),
    (15,  .397, .990, .889, .964),
    (29,  .372, .977, .633, .865),
    (43,  .343, .964, .317, .682),
    (57,  .322, .953, .124, .182),
    (70,  .312, .948, .069, .044),
    (102, .299, .938, .045, .026),
    (216, .272, .913, .012, .008),
)


def enclosure():
    col = bpy.data.collections.new('AIR')
    bpy.context.scene.collection.children.link(col)
    root = shared.horizon(position=(0., 0., 0.), rotation=base.SKY_ROT.to_euler(),
                          prefix=PREFIX, phase='entry', altitude=base.ALTITUDE,
                          partial=1., gain=LIGHT_KEYS[1][1])
    for ob in [root, *root.children]:
        for old in list(ob.users_collection):
            old.objects.unlink(ob)
        col.objects.link(ob)
        ob.visible_camera = ob.visible_glossy = True
        ob.visible_shadow = ob.visible_transmission = False
        ob.visible_volume_scatter = ob.visible_diffuse = False
    mat = next(ob.active_material for ob in root.children if ob.type == 'MESH')
    mat.cycles.emission_sampling = 'NONE'
    return mat


def upper_sky(tree):
    # Ease the shared stops at the blue shoulder and continue darkening
    # above the first framing. Glossy rays also see this part of the sky.
    ramp = tree.nodes['Penumbral sky'].color_ramp
    for stop in ramp.elements:
        h = (stop.position-.2)/4
        if abs(h-.033) < .0001:
            stop.color = (.371, .659, .945, 1.)
        elif abs(h-.102) < .0001:
            stop.color = (.055, .126, .385, 1.)
        elif abs(h-.199) < .0001:
            stop.color = (.014, .035, .145, 1.)
    for height, rgb in ((.018, (.447, .747, .889)), (.048, (.334, .576, .898)),
                        (.076, (.164, .296, .675)),
                        (.091, (.084, .188, .514)), (.118, (.035, .084, .287)),
                        (.140, (.020, .056, .224)), (.17, (.018, .048, .188))):
        ramp.elements.new(.2+height*4).color = (*rgb, 1.)
    ramp.interpolation = 'CARDINAL'


class Layer(shared._Graph):
    """Use shared's node helpers inside editable shader groups.

    col only determines horizontal position in the node editor.
    """

    def __init__(self, name, params):
        self.tree = bpy.data.node_groups.new('AIR_'+name, 'ShaderNodeTree')
        self.heights = {}
        for key, kind in params:
            self.tree.interface.new_socket(name=key, in_out='INPUT',
                                           socket_type='NodeSocket'+kind)
        self.inputs = self.tree.nodes.new('NodeGroupInput').outputs

    def finish(self, result, kind, col):
        self.tree.interface.new_socket(name='Result', in_out='OUTPUT',
                                       socket_type='NodeSocket'+kind)
        n = self.tree.nodes.new('NodeGroupOutput')
        # Keep the continuous colour path clear above the masks.
        y = 360 if kind == 'Color' else 0
        if y:
            prev = result.node
            while prev.type == 'MIX_RGB' and prev.inputs[1].is_linked:
                prev.location.y = y
                prev = prev.inputs[1].links[0].from_node
        n.location = (col*260, y)
        self.tree.links.new(result, n.inputs[0])
        return self.tree

    def use(self, group, label, args, col):
        n = self.tree.nodes.new('ShaderNodeGroup')
        n.node_tree = group
        n.label = n.name = label
        n.width = 210
        n.location = (col*260, self.heights.get(col, 0))
        self.heights[col] = n.location.y-320
        return self.bind(n, list(enumerate(args)))

    def blend(self, fac, a, b, col, name, op='MIX'):
        n = self.node('MixRGB', col, name)
        n.blend_type = op
        return self.bind(n, [(0, fac), (1, a), (2, b)])

    def mul(self, a, b, col):
        return self.math('MULTIPLY', a, b, col)

    def mad(self, a, b, c, col):
        """Multiply-add, a*b+c."""
        n = self.node('Math', col)
        n.operation = 'MULTIPLY_ADD'
        return self.bind(n, [(0, a), (1, b), (2, c)])

    def falloff(self, x, width, col):
        a = self.math('DIVIDE', x, width, col)
        q = self.math('SUBTRACT', 1., self.mul(a, a, col+1), col+2)
        q.node.use_clamp = True
        return self.mul(q, q, col+3)

    def patch(self, name, shape, level, col=11, direction=None):
        az, extent, y, thick = shape
        chord = 2.*math.sin(math.radians(extent)*.5)
        bearing = self.azimuth if direction is None else direction
        args = [bearing, level, tuple(shared._bearing(az)), chord, y, thick]
        return self.use(self.profile, name, args, col)

    def mottling(self, name, vector, scale, stretch, seed, col):
        # Fixed offsets give each scale an independent phase. All motion
        # is advection through 3D fields, never evolving random values.
        rng = random.Random(SEED+seed)
        offset = tuple(rng.uniform(-3., 3.) for _ in range(3))
        n = self.node('TexNoise', col+2, name)
        n.noise_dimensions = '3D'
        coord = self.vec('MULTIPLY', vector, (1., 1., stretch), col)
        coord = self.vec('ADD', coord, offset, col+1)
        fac = self.bind(n, [('Vector', coord), ('Scale', scale), ('Detail', 3.4),
                            ('Roughness', .59)])
        return self.math('SUBTRACT', fac, .5, col+3)


def profile():
    """Continuous around north. A soft rolloff along and across the drift."""
    g = Layer('Angular profile', [
        ('View', 'Vector'), ('Height', 'Float'), ('Bearing', 'Vector'),
        ('Width', 'Float'), ('Centre', 'Float'), ('Thickness', 'Float'),
    ])
    p = g.inputs
    d = g.node('VectorMath', 1)
    d.operation = 'DISTANCE'
    g.bind(d, [(0, p['View']), (1, p['Bearing'])])
    length = g.falloff(d.outputs[1], p['Width'], 2)
    offset = g.math('SUBTRACT', p['Height'], p['Centre'], 1)
    cross = g.falloff(offset, p['Thickness'], 2)
    return g.finish(g.mul(length, cross, 6), 'Float', 7)


def layer_ray(g, distance):
    """Sample the same air as we fly through the shot, at this layer's range."""
    delta = g.inputs['Drift']
    if distance != RANGE_M:
        delta = g.mul(delta, RANGE_M/distance, 1)
    path = g.vec('SCALE', tuple(shared._bearing(base.TRACK)), delta, 2)
    ray = g.vec('NORMALIZE', g.vec('ADD', g.view, path, 3), None, 4)
    az = g.vec('NORMALIZE', g.vec('MULTIPLY', ray, (1., 1., 0.), 5), None, 6)
    z = g.vec('DOT_PRODUCT', ray, (0., 0., 1.), 5)
    return ray, az, g.mad(z, 1000., SIN_DIP*1000., 6)


def coordinates(g):
    """Leave the horizon fixed. A bank ahead drops slightly as we approach."""
    g.profile = profile()
    g.warm = g.inputs['Dust warmth']
    g.view = g.inputs['ENU ray']
    v, g.azimuth, apparent = layer_ray(g, RANGE_M)
    z = g.vec('DOT_PRODUCT', g.view, (0., 0., 1.), 1)
    # Sine difference, in thousandths. Within 0.3% of angle near the rim.
    g.level = g.mad(z, 1000., SIN_DIP*1000., 2)
    # The shadow lies west. Let a little more scattered light survive
    # on paths through the still sunlit dust to the east.
    east = g.vec('DOT_PRODUCT', g.azimuth, (1., 0., 0.), 7)
    g.forward = g.mad(east, 5.5, -4.5, 8)
    g.forward.node.use_clamp = True
    # The colour goes out from aft to forward. Stagger the loss of direct
    # light within a beat, keeping both ends of the fade nearly unchanged.
    phase = g.mul(g.warm, g.math('SUBTRACT', 1., g.warm, 2), 3)
    g.low_warm = g.mad(phase, g.mad(g.forward, 1.66, -.87, 9), g.warm, 10)
    g.low_warm.node.use_clamp = True
    g.fine = g.mottling('Wisps', v, 112., 9.4, 86, 4)
    g.rough = g.mottling('Feathered margins', v, 44., 5.6, 0, 4)
    g.shear = g.mottling('Wind shear', v, 11., 7.3, 17, 4)
    g.warp = g.mad(g.rough, 5.8, g.mad(g.shear, 8., apparent, 8), 9)
    g.warp = g.mad(g.fine, 4.1, g.warp, 10)


def ambient(g):
    # The aft hemisphere falls off earlier in both sky and haze.
    dot = g.vec('DOT_PRODUCT', g.view, tuple(shared._bearing(base.TRACK)), 1)
    tint = g.blend(g.mad(dot, .5, .5, 2), (.52, .65, .88, 1.), (1., 1., 1., 1.), 3,
                   'Cooler astern')
    c = g.blend(1., g.inputs['Shared sky'], tint, 4, 'Blue penumbra', 'MULTIPLY')
    # Let the short path to the zenith lose the low, grey scatter.
    path = g.mad(g.level, -.003, 1.47, 3)
    path.node.use_clamp = True
    c = g.blend(g.mul(path, .165, 4), c, (.143, .176, .227, 1.), 5, 'Dry air')
    cool = g.blend(1., c, (.326, .448, .79, 1.), 6, 'Deepening blue', 'MULTIPLY')
    low = g.ramp(g.mad(g.level, .001, .15, 3),
                 [(.115, (.61,)*3), (.164, (.95,)*3), (.195, (.59,)*3),
                  (.235, (.14,)*3), (.31, (0.,)*3)], 4, 'Near the tangent')
    low.node.color_ramp.interpolation = 'CARDINAL'
    shift = g.mul(low, g.math('SUBTRACT', 1., g.warm, 1), 5)
    return g.blend(shift, c, cool, 7, 'Light lost below')


def forward_haze(g, c):
    # The ray is high. Only a thinning blue-white shoulder towards 079°
    # can appear in the two visor slots. No copper or view of the ground.
    light = g.mottling('Long slant path', g.view, 4.1, 4.6, 27, 4)
    height = g.mad(light, 42., g.mad(g.shear, 16., g.level, 8), 9)
    silk = g.patch('Long pale falloff', HIGH_SCATTER, height, 10)
    # A shallower path through the veil at the port edge of the visor.
    # A strand of ice haze grazes level in the direction of the lost light.
    across = g.vec('DOT_PRODUCT', g.azimuth, tuple(shared._bearing(base.TRACK+90.)), 7)
    cut = g.mad(across, -72., g.level, 8)
    ridge = g.mad(g.shear, 21., g.mad(g.rough, 10., cut, 9), 10)
    drift = g.patch('Fine high haze', HIGH_EDGE, ridge, 11)
    weight = g.mad(g.warm, .235, .089, 8)
    texture = g.mad(g.shear, 2.52, g.mad(light, 2.9, 1., 7), 8)
    weight = g.mul(weight, texture, 9)
    edge = g.mad(g.shear, 1.79, g.mad(g.rough, 1.21, .325, 8), 9)
    edge.node.use_clamp = True
    edge = g.mul(edge, g.mad(g.warm, .49, .56, 2), 10)
    wash = g.mul(weight, silk, 11)
    # A strand of the same veil fans out into colder air to starboard.
    # A shallow gradient of optical depth lets its inner edge survive.
    rake = g.mad(across, -121., g.mad(light, 14., g.level, 8), 9)
    fold = g.mad(g.shear, 22.6, g.mad(g.rough, 6.23, rake, 10), 11)
    trail = g.patch('Thin end of the veil', HIGH_TRAIL, fold, 12)
    breath = g.mad(g.shear, .539, g.mad(g.rough, .234, .128, 8), 9)
    breath.node.use_clamp = True
    tone = g.mul(breath, g.mad(g.warm, .61, .473, 8), 10)
    wash = g.mad(trail, tone, wash, 13)
    # Less forward scatter as the view turns away from the solar bearing.
    side = g.mad(across, 2.35, .28, 8)
    side.node.use_clamp = True
    clear = g.math('MAXIMUM', side, g.math('SUBTRACT', 1., g.forward, 9), 10)
    height_mask = g.falloff(g.math('SUBTRACT', g.level, 87., 4), 71., 5)
    c = g.blend(g.mul(height_mask, clear, 11), c, (.56, .685, .88, 1.),
                12, 'Clear upper air', 'MULTIPLY')
    c = g.blend(wash, c, (.425, .582, .709, 1.), 13, 'Forward lift')
    silver = g.blend(g.warm, (.319, .514, .727, 1.), (.591, .691, .798, 1.),
                     11, 'Scattered silver')
    return g.blend(g.mul(drift, edge, 12), c, silver, 14, 'Thinning above the visor')


def dust_return():
    """Distance through warm air before the ray enters the denser low dust.

    Intersection with a spherical haze layer, in km. In the narrow part
    of the port window the range falls from 274 to 140 km in about 2°.
    Sampling the density in km foreshortens the furthest curls and moves
    the nearer ones a little faster. Keep a soft continuation up behind
    the banks, masked off in ground() before the tangent to this layer.
    """
    g = Layer('Low dust', [('ENU ray', 'Vector'), ('Drift', 'Float'),
                           ('Warmth', 'Float'), ('Forward', 'Float'),
                           ('Relief', 'Float')])
    v, drift, warmth, forward = g.inputs[:4]
    eye = .001 * (shared.EARTH_RADIUS + base.ALTITUDE)
    top = .001 * shared.EARTH_RADIUS + 2.55
    down = g.vec('DOT_PRODUCT', v, (0., 0., -1.), 1)
    # Extend smoothly for rays above the rim where we see only sky.
    down = g.math('MAXIMUM', down, SIN_DIP - .0048, 2)
    b = g.mul(down, eye, 3)
    disc = g.mad(b, b, top*top - eye*eye, 4)
    # A few hundred metres' variation in the top of the dust, correlated
    # with the large bank overhead. First order in height / Earth radius.
    relief = g.mad(g.inputs['Relief'], 2.7, .5, 2)
    relief.node.use_clamp = True
    disc = g.mad(g.math('SUBTRACT', relief, .5, 3), 2.*top*.64, disc, 5)
    distance = g.math('SUBTRACT', b, g.math('SQRT', disc, 0., 6), 7)
    move = g.vec('SCALE', tuple(shared._bearing(base.TRACK)), g.mul(drift, .001*RANGE_M, 1), 2)
    pos = g.vec('ADD', move, g.vec('SCALE', v, distance, 8), 9)
    # Long plumes beneath the banks. Compress the noise coordinates
    # along the assumed transport direction, leaving the crosswind scale
    # at about 7 km. The rays skim successively shorter pieces of them.
    axis = tuple(shared._bearing(61.))
    along = g.vec('PROJECT', pos, axis, 10)
    field = g.vec('ADD', pos, g.vec('SCALE', along, -.86, 11), 12)
    plumes = g.mottling('Long low plumes', field, 1./7.2, 1., 77, 13)

    # Return from the long slant path peaks on the far side. A thin
    # bluish veil remains after the last light has left the higher air.
    path = g.mad(distance, 1./185., -95./185., 8)
    path.node.use_clamp = True
    depth = g.mul(path, path, 9)
    lift = g.mad(forward, 2.52, -.58, 9)
    lift.node.use_clamp = True
    thin = g.mad(plumes, 2.7, g.mad(g.inputs['Relief'], 1.14, .72, 14), 17)
    scatter = g.mul(depth, g.mul(thin, g.mad(lift, 1.02, .49, 10), 18), 19)
    shade = g.blend(lift, (.013, .027, .072, 1.), (.043, .075, .157, 1.),
                    13, 'Under the shadow')
    sky = g.blend(warmth, (.071, .119, .208, 1.), (.227, .198, .197, 1.),
                  14, 'Scattered light')
    # Along shorter paths the surface stays lost under dust, but a few
    # higher eddies still return a little of the blue from overhead.
    eddies = g.mad(plumes, 2.19, g.mad(g.inputs['Relief'], .76, .09, 15), 17)
    shade = g.blend(eddies, shade, (.068, .128, .227, 1.), 18, 'Skylight in the lee')
    shade = g.blend(scatter, shade, sky, 20, 'Slant depth')
    return g.finish(shade, 'Color', 21)


def ground(g, c):
    # Almost level sightlines fill with a mixture of rim light and haze.
    # Avoid a hard join against the blue under the copper.
    altitude = g.mad(g.level, .38, g.mul(g.warp, .62, 11), 12)
    low = g.ramp(g.mad(altitude, .01, .5, 13),
                 [(.12, (.83,)*3), (.32, (.984,)*3), (.454, (.998,)*3),
                  (.497, (.884,)*3), (.529, (.174,)*3), (.553, (0.,)*3)],
                 14, 'Into shadow')
    low.node.color_ramp.interpolation = 'B_SPLINE'
    tint = g.use(dust_return(), 'Dust below the horizon',
                 [g.view, g.inputs['Drift'], g.low_warm, g.forward, g.rough], 14)
    return g.blend(low, c, tint, 15, 'Through dust')


def thread(g, c):
    # The copper sits just above the curved horizon at roughly −3.93°.
    # The same dusty streaks that screen the rim interrupt its colour.
    centre = g.mad(g.shear, 2.01, g.mad(g.rough, 2.8, g.level, 7), 8)
    centre = g.mad(g.fine, 1.45, centre, 9)
    rim = g.falloff(g.math('SUBTRACT', centre, 2.65, 9), 1.46, 10)
    gaps = g.mad(g.inputs['Veil'], -.54, 1., 12)
    for i, (shape, shadow_depth) in enumerate(RIFTS):
        gap = g.patch('Break %d'%(i+1), shape, g.warp)
        gaps = g.mul(gaps, g.mad(gap, -shadow_depth, 1., 12), 13+i)
    # Some of the darker wisps in front of the illuminated rim are
    # silhouetted against its lower edge, even in the gaps in the copper.
    fringe = g.falloff(g.math('SUBTRACT', g.warp, 3.38, 11), 7.3, 12)
    shadow = g.mul(fringe, g.mad(gaps, -.96, .96, 15), 16)
    c = g.blend(shadow, c, (.042, .065, .144, 1.), 16, 'Veiled rim')
    direct = g.math('POWER', g.low_warm, 1.12, 11)
    glow = g.mul(gaps, direct, 16)
    rim = g.mul(rim, g.mul(glow, 1.22, 16), 17)
    ember = g.blend(g.inputs['Veil'], COPPER,
                    (.494, .308, .176, 1.), 10, 'Light lost in the dust')
    cream = g.falloff(g.math('SUBTRACT', centre, 5.23, 10), 2.33, 11)
    light = g.blend(g.low_warm, (.268, .424, .561, 1.), (1.56, 1.31, .886, 1.), 15, 'Filtered light')
    opening = g.mad(gaps, .88, .07, 16)
    c = g.blend(g.mul(cream, opening, 16), c, light, 17, 'Thin troposphere')
    return g.blend(rim, c, ember, 18, 'Copper')


def lower_banks(g, c):
    # Lower and higher banks are differently sheared, each revealing
    # a darker glimpse under its tail and a thinner rag of haze to port.
    for i, (body, channel, tail) in enumerate(BANKS):
        j = str(i+1)
        level = g.warp if i == 0 else g.mad(g.rough, -12., g.warp, 11)
        main = g.patch('Bank '+j, body, level, 12)
        valley = g.patch('Undercut '+j, channel, level, 12)
        # Light wind combs a strand away from each bank, in opposite
        # senses across the two levels. The ribbons fade into clear air.
        cross = g.vec('DOT_PRODUCT', g.azimuth, tuple(shared._bearing(tail[0]+90.)), 7)
        rake = g.mad(cross, 44. if i == 0 else -66., level, 12)
        rake = g.mad(g.shear, -14. if i == 0 else 8.5, rake, 13)
        wisp = g.patch('Trailing veil '+j, tail, rake, 14)
        opacity = g.mad(wisp, .75 if i == 0 else .61, main, 15)
        depth = g.mad(g.fine, 1.62, .79 if i == 0 else .649, 8)
        depth = g.mad(g.rough, 2.65 if i == 0 else 3.52, depth, 9)
        depth.node.use_clamp = True
        under = g.mad(g.shear, 1.65, .69 if i == 0 else .74, 8)
        # The lower bank breaks the pale band at the end of its shadow.
        if i == 0:
            underside = g.mad(g.shear, 12.3, g.mad(g.fine, -1.95, g.warp, 11), 12)
            finger = g.patch('Low trailing filaments', LOW_FRINGE, underside, 13)
            fold = g.mad(g.rough, -2.27, .81, 12)
            valley = g.mad(finger, fold, valley, 14)
        ash = (.048, .079, .165, 1.) if i == 0 else (.065, .1, .183, 1.)
        c = g.blend(g.mul(opacity, depth, 16), c, ash,
                    19+i*2, 'Ash grey '+j)
        c = g.blend(g.mul(valley, under, 15), c, (.028, .048, .116, 1.),
                    20+i*2, 'Blue hollow '+j)
    return c


def high_veil(g, c):
    # Diffuse return in the thinning air above the two banks.
    upper = g.mad(g.shear, 22., g.warp, 11)
    high = g.patch('Lifted dust', HAZE, upper, 12)
    tint = g.blend(g.low_warm, (.069, .144, .342, 1.), (.876, .752, .566, 1.), 11, 'Last colour')
    thin = g.mad(g.rough, .91, g.mad(g.shear, 1.59, .248, 7), 8)
    thin.node.use_clamp = True
    opacity = g.mul(high, thin, 13)
    return g.blend(opacity, c, tint, 23, 'High veil')


def lit_margin(g, c):
    """The last warm upper edge seen as the headset clears the slit."""
    ray, az, level = layer_ray(g, EDGE_RANGE_M)
    tangent = shared._bearing(STREAK[0]+90.)
    # Leave dark sky between the bright edge and the port headset hinge.
    sample = g.vec('ADD', ray, tuple(tangent*(-FRINGE_OFFSET_M/EDGE_RANGE_M)), 5)
    wisps = g.mottling('Illuminated fringe', sample, 42., 8.4, 181, 6)
    across = g.vec('DOT_PRODUCT', az, tuple(tangent), 7)
    # Shadows between the higher curls cut through the glancing light.
    curls = g.mottling('Edge erosion', sample, 127., 2.47, 43, 6)
    # The underside of the lit edge rakes down into its shadow on the aft side.
    height = g.mad(across, -106., level, 8)
    edge = g.mad(wisps, 8.5, g.mad(curls, 6.7, height, 10), 11)
    edge = g.mad(g.shear, 13.2, edge, 12)
    # Only the lip catches the low light. Give it a shaded underside
    # which broadens to the east and frays away from the higher bank.
    lee = g.mad(across, 58., g.mad(wisps, -6., edge, 13), 14)
    shade = g.patch('In the lee of the crest', (64.58, 2.99, 16.42, 5.51), lee, 15, az)
    density = g.mad(curls, 1.7, g.mad(wisps, 1.85, .51, 12), 13)
    c = g.blend(g.mul(shade, density, 16), c, (.044, .087, .166, 1.), 24,
                'Return from the underside')
    # Scattered light survives a little longer ahead than towards the west.
    warm = g.inputs['Edge warmth']
    phase = g.mul(warm, g.math('SUBTRACT', 1., warm, 6), 7)
    late = g.mad(across, g.mul(phase, 87., 8), warm, 9)
    # The patch still taking light narrows downward by seven pixels.
    # The physical contour and the dip stay fixed.
    crest = g.mad(warm, -2.04, 2.04, 8)
    light = g.patch('Paler streak', STREAK, g.math('ADD', edge, crest, 13), 14, az)
    edge_height = g.math('SUBTRACT', edge, STREAK[2], 13)
    late = g.mad(edge_height, g.mul(phase, -.48, 8), late, 14)
    late.node.use_clamp = True
    glint = g.blend(late, (.089, .207, .381, 1.), (1.51, 1.085, .629, 1.), 15, 'Haze edge')
    strength = g.mad(wisps, 3.82, .73, 10)
    strength = g.mad(curls, -6.3, strength, 11)
    strength.node.use_clamp = True
    # A break in the lit lip between the two exposed curls.
    hollow = g.patch('Gap across the crest', (64.09, .63, 20., 7.5), level, 12, az)
    exposed = g.mul(strength, g.mad(hollow, -.94, 1., 13), 14)
    return g.blend(g.mul(light, exposed, 15), c, glint, 25, 'Scatter')


def atmosphere():
    g = Layer('Penumbra', [
        ('Shared sky', 'Color'), ('ENU ray', 'Vector'), ('Drift', 'Float'),
        ('Dust warmth', 'Float'), ('Edge warmth', 'Float'), ('Veil', 'Float'),
    ])
    coordinates(g)
    colour = ambient(g)
    colour = forward_haze(g, colour)
    colour = ground(g, colour)
    colour = thread(g, colour)
    colour = lower_banks(g, colour)
    colour = high_veil(g, colour)
    colour = lit_margin(g, colour)
    return g.finish(colour, 'Color', 26)


def install(tree):
    # Leave shared Gain, Partial and Drift accessible to the look pass.
    nodes = tree.nodes
    ray = next(n for n in nodes if n.type == 'VECT_MATH' and
               n.operation == 'NORMALIZE').outputs[0]
    em = next(n for n in nodes if n.type == 'EMISSION')
    layer = nodes.new('ShaderNodeGroup')
    layer.node_tree = atmosphere()
    layer.name = layer.label = 'Light through dust'
    layer.location = (14*260, 0)
    layer.width = 190
    sources = {
        'Shared sky': em.inputs['Color'].links[0].from_socket,
        'ENU ray': ray,
        'Drift': nodes['Drift'].outputs[0],
        'Veil': nodes['Distant streaks'].inputs[0].links[0].from_socket,
    }
    for i, name in enumerate(('Dust warmth', 'Edge warmth')):
        warm = nodes.new('ShaderNodeValue')
        warm.name = warm.label = name
        warm.location = (13*260, -850-i*180)
        sources[name] = warm.outputs[0]
    for key, source in sources.items():
        tree.links.new(source, layer.inputs[key])
    em.location.x += 260
    next(n for n in nodes if n.type == 'OUTPUT_MATERIAL').location.x += 260
    tree.links.new(layer.outputs[0], em.inputs['Color'])


def animate(tree):
    channels = ('Gain', 'Partial', 'Drift', 'Dust warmth', 'Edge warmth')
    sockets = [tree.nodes[name].outputs[0] for name in channels]
    for f, gain, partial, warmth, edge in LIGHT_KEYS:
        offset = base.GROUND_SPEED*(f-1)/(base.FPS*RANGE_M)
        for socket, value in zip(sockets, (gain, partial, offset, warmth, edge)):
            socket.default_value = value
            socket.keyframe_insert('default_value', frame=f)
    act = tree.animation_data.action
    act.name = 'AIR_Last colour over Mauritania'
    for socket in sockets:
        fc = act.fcurves.find(socket.path_from_id('default_value'))
        for k in fc.keyframe_points:
            if socket.node.name == 'Drift':
                k.interpolation = 'LINEAR'
            else:
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        fc.update()
        # Look runs before setup_shot does the first frame_set.
        socket.default_value = fc.evaluate(bpy.context.scene.frame_current_final)


def build():
    tree = enclosure().node_tree
    upper_sky(tree)
    install(tree)
    animate(tree)
