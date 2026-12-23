"""Through the sound barrier, D • Below the S-IC at 17–27 km.

S4  The dense burning lance and the advecting rim belong to CORE/RIM.
    Backlight them with just the emerging pressure lanes.
S5  Five attached jets merge into one optically thin stream. No cutoff.
All distances in body metres. The gas.fan fields are sampled in 3D.
The first controls to try are FAN_GAIN and GLOW_GAIN, then LANES.
The same five physical emitters and angular sectors carry across the cut.
The 755 m wake and Thrust keys remain those of shared.thin_plume.
"""
import math
import random

import base as b
import shared as s


# In the order of the exits in base.F1_XY, with the fixed centre last.
# Radius in fractions of current expansion, azimuth offset in degrees,
# transverse sigma and relative radiance. Look at L35 and L36 together.
CENTRE = 5
LANES = ((.823, -7., .154, 4.08),
         (.766, 12., .130, 2.62),
         (.761, -1., .144, 4.55),
         (.710,  6., .112, 3.79),
         (.000,  0., .118, 3.50))
# Local spreading, gain, relative length. A short fan always stays
# inside the plume. The angular expansion belongs to the long wake.
ROOTS = ((.391, .98, .90), (.41, .92, .81), (.383, .95, .925),
         (.409, 1.03, .87), (.397, .945, .764))
SEED = 19690716
V_SHEAR = 203.0
V_PLUME = 340.0                  # gas.fan velocity, m/s
R_MERGE = 6.65                   # shared.thin_plume emitter radius
SLOPE = math.tan(math.radians(33.0))   # before shared.set_thin_plume
FAN_GAIN = {'S4': 1.405, 'S5': 1.106}
GLOW_GAIN = 1.86
GLOW_TINT = (1., .316, .233, 1.)
GLOW_OFFSET = (-.56, -.38)        # displacement in the transverse plane
# Seeded perturbations have a common time of origin within each shot.
FLOW_SCALES = {'S4': (.016, .033), 'S5': (.0098, .013)}  # inverse metres


def _spread(t):
    return math.tan(math.radians(s._interp(b.FAN_ANGLES, t)))


def _key(socket, f, value):
    socket.default_value = value
    socket.keyframe_insert('default_value', frame=f)


class Field:
    """Small graph helpers. Always insert upstream of shared's Thrust gain."""
    def __init__(self, obj):
        self.mat = obj.data.materials[0]
        self.mat.cycles.emission_sampling = 'NONE'
        self.nt = self.mat.node_tree
        self.nodes = self.nt.nodes
        self.link = self.nt.links.new
        self.out = self.nodes['Thrust'].inputs[0]
        self.base = self.out.links[0].from_socket
        self.color = next(n for n in self.nodes if n.type == 'EMISSION').inputs[0]

    def node(self, typ, label=''):
        n = self.nodes.new('ShaderNode'+typ)
        if label:
            n.name = n.label = label
        return n

    def connect(self, x, to):
        if isinstance(x, (int, float, tuple)):
            to.default_value = x
        else:
            self.link(x, to)

    def math(self, op, *vals):
        n = self.node('Math')
        n.operation = op
        for val, sock in zip(vals, n.inputs):
            self.connect(val, sock)
        return n.outputs[0]

    def mad(self, x, a, c): return self.math('MULTIPLY_ADD', x, a, c)
    def mul(self, x, y): return self.math('MULTIPLY', x, y)
    def add(self, x, y): return self.math('ADD', x, y)
    def div(self, x, y): return self.math('DIVIDE', x, y)
    def sub(self, x, y): return self.math('SUBTRACT', x, y)

    def vector(self, x, y, z):
        n = self.node('CombineXYZ')
        for v, sock in zip((x, y, z), n.inputs):
            self.connect(v, sock)
        return n.outputs[0]

    def noise(self, vec, label, detail, rough=.56):
        n = self.node('TexNoise', label)
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        self.link(vec, n.inputs['Vector'])
        return n.outputs[0]

    def ramp(self, x, a, b, lo, hi, label=''):
        n = self.node('MapRange', label)
        n.interpolation_type = 'SMOOTHSTEP'
        for v, sock in zip((x, a, b, lo, hi), n.inputs):
            self.connect(v, sock)
        return n.outputs[0]

    def value(self, label):
        return self.node('Value', label).outputs[0]

    def multiply(self, gain):
        self.link(self.mul(self.base, gain), self.out)

    def coordinates(self):
        """Read kit gas.fan coordinates. Change its opening angle at source."""
        xyz = next(n for n in self.nodes if n.type == 'SEPXYZ')
        r_over_w = next(n for n in self.nodes
                        if n.type == 'MATH' and n.operation == 'DIVIDE'
                        and n.inputs[0].is_linked
                        and n.inputs[0].links[0].from_node.type == 'MATH'
                        and n.inputs[0].links[0].from_node.operation == 'SQRT')
        width = r_over_w.inputs[1].links[0].from_node
        expand = width.inputs[0].links[0].from_node
        width.label = 'Radius  •  exit + spread'
        return (*xyz.outputs, width, expand, r_over_w.outputs[0])

    def streaks(self, spans, frequency, detail, speed=1.):
        """Rescale gas.fan's transverse and travelling coordinates.
        Call before adding any further texture or Combine XYZ nodes.
        """
        sweep = next(n for n in self.nodes if n.type == 'COMBXYZ')
        grain = next(n for n in self.nodes if n.type == 'TEX_NOISE')
        for axis, span in enumerate(spans):
            # The kit divides x and y by the local width times this span.
            coord = sweep.inputs[axis].links[0].from_node
            scale = coord.inputs[1].links[0].from_node
            scale.inputs[1].default_value = span
        along = sweep.inputs[2].links[0].from_node
        along.inputs[1].default_value = frequency
        if speed != 1.:
            # gas.fan uses (distance - travelled) * frequency.
            travel = along.inputs[0].links[0].from_node.inputs[1]
            self.link(self.mul(travel.links[0].from_socket, speed), travel)
        grain.inputs['Detail'].default_value = detail
        return sweep, grain

    def falloff(self, old, new):
        n = next(n for n in self.nodes if n.type == 'MATH' and
                 n.operation == 'POWER' and abs(n.inputs[1].default_value-old) < 1e-5)
        n.inputs[1].default_value = new


def _boundary(obj, r0, slope, margin=1.04):
    """Pad the analytic field in object space. No surface shader."""
    for v in obj.data.vertices:
        x, y, z = v.co
        k = (r0 - z*slope)*margin / math.hypot(x, y)
        v.co = (x*k, y*k, z)
    obj.data.update()


def _jet_mix(g, i, d, radius, strength):
    """Five fast, attached streams. Keep white near the lips, then let
    brighter and cooler parts of each sleeve pull into the long lanes.
    """
    # The five exit sleeves turn over at slightly different rates.
    speed = (.921, 1.029, .848, 1.074, 1.12)[i-1]
    _, grain = g.streaks((.26, .476), .022 + .002*i, 3., speed)
    patch = g.ramp(grain.outputs[0], .385, .61, .028, 2.52, 'Drawn hot edges')
    mixing = g.ramp(d, 2.85, 22., .12, 1.)
    feather = g.mad(mixing, g.sub(patch, 1.), 1.)
    # A warm, less luminous sheath around each bright centre.
    palette = g.color.links[0].from_node
    palette.inputs['A'].default_value = (1., .422, .238, 1.)
    edge = g.ramp(radius, .46, .992, 1., .54)
    rise = g.ramp(d, .16, 3.26, strength*.106, strength*1.13)
    return g.mul(rise, g.mul(feather, edge))


def _roots(plume, sid):
    """Preserve contact diameter and convergence at all pressures."""
    for i, (spread, strength, reach) in enumerate(ROOTS, 1):
        obj = plume['Source'+str(i)]
        g = Field(obj)
        _, _, z, width, expand, radius = g.coordinates()
        width.inputs[1].default_value = b.LIP_D/2
        # Pad the mesh for maximum expansion at the outgoing shutter.
        _boundary(obj, b.LIP_D/2, spread*_spread(b.time_at(sid, b.N[sid]+1)))
        obj.scale.z = reach
        for f, t in b.samples(sid):
            _key(expand.inputs[1], f, spread*_spread(t)*reach)
        d = g.mul(z, -reach)
        # Only BAND fills the dark sleeve of S4. By S5 the widening
        # outflow and the base light meet right at the exit planes.
        if sid == 'S4':
            strength *= .20
            gate = g.ramp(d, b.DARK-.15, b.DARK+2.8, 0., strength)
        else:
            gate = _jet_mix(g, i, d, radius, strength)
        g.multiply(gate)


def _advection(g, x, y, d, sid):
    """Travel at unequal rates in different sectors of the expanding fan."""
    # Retain the travelling longitudinal texture of gas.fan. Its
    # value keys already run in m/s on the same clock as the vehicle.
    flow = next(n for n in g.nodes if n.type == 'VALUE' and n.name != 'Hollow')
    flow.label = 'Distance travelled'
    travel = flow.outputs[0]
    off = b.T0[sid] * .13
    # Divide out velocity across the plume to transport upstream changes
    # at a different rate in every fan sector without accumulating twist.
    speed = g.mad(x, .245, 1.)
    t1 = g.sub(g.div(d, speed), g.mul(travel, V_SHEAR/V_PLUME))
    t2 = g.sub(g.div(d, g.mad(y, .117, 1.)), g.mul(travel, .86))
    u = g.mad(x, 3.15, 17.35)
    v = g.mad(y, 1.98, -9.23)
    k1, k2 = FLOW_SCALES[sid]
    rolls = g.noise(g.vector(u, v, g.mad(t1, k1, off)), 'Side pressure', 3.)
    detail = g.vector(g.mul(u, 4.8), g.mul(v, 2.27), g.mad(t2, k2, off))
    folds = g.noise(detail, 'Shearing streaks', 3.5, .61)
    return g.sub(rolls, .50), g.sub(folds, .50), travel


def _expansion(g, u, v, d, travel, sid):
    """Pressure swells shared by each side of the fan. Advect the contour
    and the filaments inside it together. Leave far more travel along each
    stream than between them, even on the tighter side of a swell.
    """
    # A short waist at the bell pack opens into one broad pressure crest.
    # Local compressions travel more slowly than the streaks passing through.
    early = sid == 'S4'
    age = g.mad(travel, -V_SHEAR/V_PLUME, d)
    sample = g.vector(g.mad(u, 1.17, 23.13), g.mad(v, .614, 7.7),
                      g.mad(age, 1./(69. if early else 133.), 1.23))
    pulse = g.noise(sample, 'Pressure crest', 2.8, .5)
    sweep = g.ramp(pulse, .288, .707, -.133, .255)
    if early:
        return g.mad(sweep, .83, .974)
    waist = g.ramp(d, 16., 144., .205, -.033, 'Release from the roots')
    shear = g.ramp(u, -.45, .54, .4, .815, 'Crossflow')
    heave = g.mul(shear, g.ramp(d, 31., 161., .31, 1.))
    pinch = g.mad(sweep, heave, waist)
    # At the contact the air pushes back on the new exhaust in short,
    # oblique packets. Their displacement is greatest just after release
    # and washes out in the much slower downstream mixing.
    lag = g.mad(u, 37., g.mad(travel, -.461, d))
    lip = g.noise(g.vector(g.mul(u, 1.8), g.mul(v, 2.1), g.mul(lag, .022)),
                  'Contact pressure', 2.1, .47)
    turn = g.ramp(lip, .278, .687, -.127, .149)
    persistence = g.ramp(d, 98., 274., 1., 0.)
    slope = g.ramp(d, 6., 51., .098, 1.)
    pinch = g.mad(turn, g.mul(persistence, slope), pinch)
    return g.add(1., pinch)


def _axial_return(g, d, travel, radius2, sigma, peak, rolls, folds):
    """Centre jet pinched in the lee of the surrounding four. A soft
    minimum separates the attached part from a longer tapered return.
    """
    # Track a compression passing through the narrow sector. Its front
    # wanders while the fine filaments stream aft much faster.
    coordinate = g.vector(4.87, 23.85, g.mad(g.sub(d, travel), .00327, 7.25))
    pulse = g.noise(coordinate, 'Axial compression', 1.7, .45)
    offset = g.ramp(pulse, .26, .76, -37., 37.)
    # In L35 light feeds the axis, ebbs, then comes up again in a thinner
    # shaft. Drag the change of state on each side of that shaft with the
    # folds in the adjoining gas. Avoid a single knife point in projection.
    station = g.add(d, g.mad(rolls, 102., g.mad(folds, 67., offset)))
    opening = g.ramp(station, 239., 490., .029, .073, 'Release downstream')
    pinch = g.ramp(station, 98., 251., sigma*1.33, 0.)
    pinch = g.mul(pinch, g.ramp(station, 51., 129., .52, 1.))
    beam = g.add(pinch, opening)
    heat = g.ramp(station, 93., 236., peak*1.65, .89)
    light = g.ramp(station, 241., 353., 0., 12.9, 'Bright return')
    light = g.mul(light, g.ramp(station, 350., 510., 1., .61))
    light = g.mul(light, g.ramp(station, 521., 702., 1., 1.41))
    power = g.div(g.mul(radius2, -.5), g.mul(beam, beam))
    return g.mul(g.math('EXPONENT', power), g.add(heat, light))


def _pressure_lanes(g, x, y, d, rolls, folds, sid, travel):
    """Five expanding lobes with two long, irregular intervals of sky."""
    if sid == 'S4':
        shift = g.mad(rolls, .719, g.mul(folds, .213))
    else:
        shift = g.mad(rolls, .476, g.mul(folds, .153))
    p = g.add(x, shift)
    q = g.mad(rolls, -.204, g.mad(folds, .215, y))
    outer = g.vector(p, q, 0.)
    bend = .397 if sid == 'S4' else .265
    inner = g.vector(g.mad(shift, bend, x), g.mad(folds, .136, y), 0.)
    centre = field = 0.
    if sid == 'S5':
        # Each of the four outboard streams is cooling at a different
        # rate. Heat persists at the outer contact on one side and at
        # an inner interface on the other. Changes travel down the fan.
        station = g.mad(rolls, 284., g.mad(folds, 123., d))
        # L36 shows one bright sleeve with a dim stretch of gas just
        # inside it. Initially each outboard stream occupies a narrower
        # angle within the fan. Preserve transverse integrated light as
        # the four broaden and the spaces between them fill in.
        throat = g.ramp(g.mad(rolls, 88., d), 52., 161., 1., 0.)
        concentration = g.mad(throat, .874, 1.)
        inverse_variance = g.mul(concentration, concentration)
        cooling = (
            g.ramp(station, 183., 537., 1.54, .28),
            g.ramp(station, 91., 423., .62, .25),
            g.ramp(station, 222., 561., 1.32, .76),
            g.mul(g.ramp(station, 52., 264., .085, 1.12),
                  g.ramp(station, 332., 672., 1., .57)),
        )
    for i, ((fx, fy), (r, offset, sigma, peak)) in enumerate(zip(b.F1_XY, LANES), 1):
        a = math.atan2(fy, fx) + math.radians(offset)
        dist = g.node('VectorMath', 'F-1 %d  •  pressure lobe'%i)
        dist.operation = 'DISTANCE'
        g.link(inner if i == CENTRE else outer, dist.inputs[0])
        dist.inputs[1].default_value = (r*math.cos(a), r*math.sin(a), 0.)
        radius = dist.outputs['Value']
        k = -.5/(sigma*sigma)
        if sid == 'S4':
            # Still under the constraint of the denser air in S4.
            # The pressure variation rides on a brighter, merged column.
            k *= .65
            peak *= .675
        elif i == CENTRE:
            centre = _axial_return(g, d, travel, g.mul(radius, radius),
                                   sigma, peak, rolls, folds)
            continue
        else:
            peak = g.mul(peak, cooling[i-1])
            k = g.mul(k, inverse_variance)
        power = g.mul(g.mul(radius, radius), k)
        lobe = g.math('EXPONENT', power)
        field = g.mad(lobe, peak, field)
    if sid == 'S4':
        reheat = g.ramp(folds, -.205, .22, .188, 2.04, 'Unequal hot margins')
        mixing = g.ramp(d, 148., 402., .394, .094, 'Interjet mixing')
        field = g.mul(field, g.ramp(rolls, -.182, .199, .41, 1.798))
    else:
        reheat = g.ramp(folds, -.186, .203, .27, 1.954, 'Unequal hot margins')
        mixing = g.ramp(station, 84., 324., .34, .115, 'Interjet mixing')
        mixing = g.mul(mixing, g.ramp(d, 41., 139., .22, 1.))
        # Pressure comes up briefly along the contact edge of each sector.
        pressure = g.ramp(rolls, -.165, .192, .54, 1.63)
        field = g.mul(field, g.mul(pressure, concentration))
        mixing = g.mad(centre, g.mad(reheat, .51, .49), mixing)
    return g.mad(field, reheat, mixing)


def _filaments(g, sid, sweep, grain, spans, rolls, folds, squeeze):
    """Bend the kit streaks with the expanding lobes they run through."""
    early = sid == 'S4'
    bend = (.393, -.165) if early else (.115, -.049)
    for axis, span in enumerate(spans):
        coord = sweep.inputs[axis].links[0].from_node
        socket = coord.inputs[0]
        g.link(g.mul(socket.links[0].from_socket, squeeze), socket)
        phase = g.mad(rolls, bend[axis], g.mul(folds, .073 if early else .019))
        g.link(g.mad(phase, 1./span, coord.outputs[0]), sweep.inputs[axis])
    # Retain high radiance in the narrow streaks and open the intervals
    # a little by increasing contrast in gas.fan's own pressure pattern.
    return g.ramp(grain.outputs[0], .315, .69, .63 if early else .78,
                  1.37 if early else 1.22, 'Ribbon contrast')


def _cooling(g, sid, d, r, rolls, folds):
    """Blend the inner light into the cooler margins of the expanding gas."""
    if sid == 'S4':
        enter = g.ramp(d, 65., 188., 0., FAN_GAIN[sid], 'Inside rim')
        # The mixing layer supplies the last heat to the emerging streams.
        # Tie the cooling distance to the same fall in pressure that opens
        # the burnt gas (RIM). Thrust still takes care of the full blend.
        advance = g.value('Shorter afterburning')
        for frame, t in b.samples(sid):
            _key(advance, frame, 68.*s._ease((t - 87.8)/4.1))
        cold = g.color.links[0].from_socket
        warm = g.node('MixRGB', 'Cooling from the lance')
        g.link(cold, warm.inputs[1])
        warm.inputs[2].default_value = (1., .558, .146, 1.)
        station = g.mad(rolls, 217., g.mad(folds, 98., g.add(d, advance)))
        # Most of the light cools quickly. Retain a little reflected
        # warmth within the lanes among the very last pockets of fire.
        mix = g.ramp(station, 194., 357., .676, 0.)
        mix = g.add(mix, g.ramp(station, 308., 436., .29, 0., 'Last amber light'))
        inner = g.ramp(r, .536, .985, 1., .099)
        hot = g.mul(mix, inner)
        g.link(hot, warm.inputs[0])
        g.link(warm.outputs[0], g.color)
        shoulder = g.ramp(r, .13, .526, 1.87, 3.75, 'Mixing at the contact')
        enter = g.mul(enter, g.mad(hot, shoulder, .947))
    else:
        enter = g.ramp(d, .33, 28., 0., FAN_GAIN[sid], 'Expansion')
        # A narrower luminous rim between the expanding streams and the air.
        rim = g.ramp(r, .65, .90, 0., 1.)
        enter = g.mul(enter, g.mad(rim, .524, 1.))
        # Near the lips the gas trapped between the fins also warms the
        # contact layer. Its colour is swept aft a little farther in the
        # lee of a pressure crest. Keep the much longer wake cold.
        cold = g.color.links[0].from_socket
        afterglow = g.node('MixRGB', 'Haze into the streams')
        g.link(cold, afterglow.inputs[1])
        afterglow.inputs[2].default_value = (1., .533, .368, 1.)
        station = g.mad(rolls, 114., g.mad(folds, 56., d))
        tint = g.ramp(station, 7., 91., .83, 0.)
        g.link(g.mul(tint, g.mad(rim, .538, .456)), afterglow.inputs[0])
        g.link(afterglow.outputs[0], g.color)
    return enter


def _wake(plume, sid):
    """Keep the 755 m shared cone and its energy dilution, taper and flow."""
    obj = plume['Wake']
    g = Field(obj)
    x, y, z, width, _, r = g.coordinates()
    # shared scales XY for the angle. Compensate at the lip for the
    # physical diameter of the five-engine pack. Bound at minimum scale.
    min_scale = _spread(b.time_at(sid, 0)) / SLOPE
    _boundary(obj, R_MERGE/min_scale, SLOPE, 1.123)
    for f, t in b.samples(sid):
        _key(width.inputs[1], f, R_MERGE*SLOPE/_spread(t))
    # Flatten the radial power profile for brighter outer lanes. The
    # axial profile still fades to zero at the full b.FAN_LENGTH.
    g.falloff(1.2, .24)
    g.falloff(1.5, 1.27)
    spans = (.104, .194) if sid == 'S4' else (.062, .141)
    sweep, grain = g.streaks(spans, .027 if sid == 'S4' else .0108, 3.3)
    w = width.outputs[0]
    d = g.mul(z, -1.)
    u, v = g.div(x, w), g.div(y, w)
    rolls, folds, travel = _advection(g, u, v, d, sid)
    squeeze = _expansion(g, u, v, d, travel, sid)
    u, v = g.mul(u, squeeze), g.mul(v, squeeze)
    strands = _filaments(g, sid, sweep, grain, spans, rolls, folds, squeeze)
    # Fainter gas near the contact surface. Lobes of higher pressure
    # curve toward the centre at the trailing end as they entrain air.
    convergence = g.ramp(d, 85., 562., 0., .186, 'Far mixing')
    inward = g.mad(convergence, g.mad(rolls, 2.23, 1.), 1.)
    field = _pressure_lanes(g, g.mul(u, inward), g.mul(v, inward), d, rolls, folds, sid, travel)
    # Let the bright edge follow pressure fluctuations.
    # The volume ends outside even the farthest excursion.
    distortion = g.mad(rolls, .94, g.mul(folds, .45))
    envelope = g.ramp(distortion, -.246, .259, .915, 1.26, 'Shear scallops')
    # Keep even the broadest crest inside the volume boundary.
    envelope = g.math('MAXIMUM', .908, g.mul(envelope, squeeze))
    q = r.node.inputs[0]
    g.link(g.mul(q.links[0].from_socket, envelope), q)
    edge = g.ramp(r, .905, 1., 1., 0., 'Feather')
    enter = _cooling(g, sid, d, r, rolls, folds)
    g.multiply(g.mul(enter, g.mul(g.mul(field, strands), edge)))


def _recirculation(plume, sid):
    """A unified low pink cushion of returning gas brightest at the base."""
    obj = plume['Bloom']
    g = Field(obj)
    g.color.default_value = GLOW_TINT
    if sid != 'S5':
        return  # shared power is zero until +99
    rng = random.Random(SEED)
    value = g.value('Heat return')
    phase = g.value('Circulation')
    coords = g.node('TexCoord').outputs['Object']
    # A single connected envelope. Break the symmetry with changes in
    # *radial* thickness and leave the forward boundary in place.
    eddy = g.noise(coords, 'Pockets between fairings', 2.4)
    eddy.node.noise_dimensions = '4D'
    eddy.node.inputs['Scale'].default_value = 3.21
    g.link(phase, eddy.node.inputs['W'])
    distance = next(n for n in g.nodes if n.type == 'VECT_MATH'
                    and n.operation == 'DISTANCE').outputs['Value']
    # Gas can collect in the interstices but the fairings push the
    # perimeter in at the four diagonals. Warm the low lee of the fins
    # more than the shoulder ahead of them. The forward edge still
    # reaches the shared station and has no rising or detached tongues.
    pos = g.node('SeparateXYZ')
    g.link(coords, pos.inputs[0])
    x, y, z = pos.outputs
    deflection = g.math('ABSOLUTE', g.mul(x, y))
    clearance = g.ramp(deflection, .023, .245, 1., .47, 'Fairing shadow')
    cross = g.ramp(g.mad(z, .36, x), -.75, .61, 1.31, .83, 'Lee of the fins')
    # More backflow on the 3/4 side. Carry the asymmetry through the
    # fairing gaps, fading gently to the opposite line of bells.
    drift = g.mad(z, .24, y)
    side = g.ramp(drift, -.57, .54, 1.39, .645)
    compression = g.ramp(eddy, .32, .69, 1.099, .817, 'Rolling perimeter')
    shoulder = g.ramp(z, -.21, .73, .916, 1.114)
    compression = g.mul(compression, shoulder)
    falloff = next(n for n in g.nodes if n.type == 'MAP_RANGE' and not n.label)
    g.link(g.mul(distance, compression), falloff.inputs[0])
    edge = g.ramp(distance, .331, .496, 1., 0.)
    heat = g.ramp(eddy, .306, .677, .50, 1.68, 'Return flow')
    heat = g.mul(heat, g.mul(clearance, g.mul(cross, side)))
    heat = g.mul(heat, g.ramp(z, -.69, .46, 1.37, .911))
    g.multiply(g.mul(value, g.mul(heat, edge)))
    obj.location.x, obj.location.y = GLOW_OFFSET
    breathing = 0.
    for f, t in b.samples(sid):
        breathing = .91*breathing + .09*rng.uniform(-.66, .66)
        _key(value, f, GLOW_GAIN*(1+breathing))
        _key(phase, f, (t-b.T0[sid])*.972 + .763)


def _arrange(tree):
    """Lay out the inherited and added shader nodes from left to right."""
    upstream = {n: [] for n in tree.nodes}
    for link in tree.links:
        upstream[link.to_node].append(link.from_node)
    columns = {}

    def visit(n, depth):
        if depth > columns.get(n, -1):
            columns[n] = depth
            for src in upstream[n]:
                visit(src, depth+1)

    visit(next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL'), 0)
    rows = {}
    for n, col in columns.items():
        y = rows.get(col, 0)
        n.location = (320 - col*226, y)
        if n.label:
            n.width = 184
        n.hide = n.type == 'MATH' and not n.label
        rows[col] = y - (92 if n.hide else 490 if n.type == 'TEX_NOISE' else 355)


def build():
    for sid in b.views('S4', 'S5'):
        with b.package('FAN', sid):
            plume = s.thin_plume('FAN_EMIT_' + sid, stack=b.body(sid),
                                 T=b.T0[sid], slow=b.SLOW)
            # This keeps the b.BLEND handover, all five gains, pressure
            # angle and recirculation reach, including both shutter handles.
            for f, t in b.samples(sid):
                s.set_thin_plume(plume, t, f)
            _roots(plume, sid)
            _wake(plume, sid)
            _recirculation(plume, sid)
            for jet in plume.children:
                _arrange(jet.data.materials[0].node_tree)
