"""Scene D | incandescent heart inside the five simulated F-1 exhaust streams.

Axial distance is measured aft (positive) from the nozzle plane in metres.
The shared rig carries thrust, parentage, mouth coordinates and expansion.
These edits are to the interior of its gas.column volumes only. JET / RIM
supply all resolved turbulence, BAND supplies the dark turbine gas.
"""
import math
import random

import base as b
import shared as s

SHOTS = ('S1', 'S2', 'S3', 'S4')
LIPS = tuple('Lip%d' % i for i in range(1, len(b.F1_XY)+1))
LIP_LENGTH = 11.8
HOT_LENGTH = 365.   # shared.f1_core length before cooling, inside b.LANCE_LENGTH
GAIN = 1.09
SEED = 50631
# Film-cooling asymmetry by engine in F1_XY order. Delay in m, curvature in 1/m,
# azimuth and angular half width of the deepest notch, depth and local gain.
SLEEVES = (
    (.05, .093, -1.24, .31, .64, 1.07),
    (.11, .042, -1.86, .24, .83,  .91),
    (.07, .037, -2.15, .38, 1.24, 1.12),
    (.12, .081, -1.67, .285, 1.06, .96),
    (.21, .082,  0.00, .00, .00,  .89),
)
# Thickness gradients in the cooling layer, local m per m.
GRADIENTS = ((-.152, .048), (.132, -.102), (-.265, -.032),
             (.211, -.023), (-.109, .061))
# More space to diverge on the free side of each outboard. The centre
# plume is constrained on all sides. Displacements start at zero at lip.
SPLAY = (.132, .086, .085, .096, 0.)
# Samples of a very small fluctuation of the hot flow. The fluctuations
# travel downstream. No texture, moving noise or shock diamonds inside.
STATIONS = (0., 4., 9., 15., 22., 30., 39., 49., 59., 70., 82., 94.,
            106., 120., 134., 148., 162., 175., 190., 205., 221., 235.,
            250., 264., 278., 291., 303., 315., 328., 340., 353., 365.)
NEAR_SPACING = 4.8
NEAR_STATIONS = 32
SECTORS = 23
# Absolute flight time indexes these streams, including one shutter handle
# either side. The 13 Hz stream covers 100 s. The others use at most 9 Hz.
HISTORY = 1024
NEAR_HISTORY = 1300
MERGE_SPEED = 107.   # m/s, slower boundary immediately outside the cooling film
FRONT_SPEED = 174.  # m/s, entrainment at edge of hot flow
TAIL_SPEED = 124.   # m/s, matches order of velocity of RIM afterburn
# Radius remaining as the merged jet cools. Distances in the original
# atmospheric lance, before pressure changes shorten the burning region.
RADII = ((0., 1.), (50., 1.), (91., .987), (144., .950), (201., .895),
         (245., .81), (284., .708), (309., .569), (338., .411), (365., .339))
# Chromatic progression of the light at the axis, linear RGB. The factory
# cooling multiplier and AgX shoulder both act after this lookup.
SPECTRUM = ((0., (1., .89, .61)), (63., (1., .84, .43)),
            (95., (1., .84, .06)), (139., (1., .902, .001)),
            (173., (1., .97, .001)), (226., (1., .928, .001)),
            (276., (1., .826, .001)), (337., (1., .522, .001)),
            (365., (1., .29, .001)))


class Column:
    """Access the gas.column profile just upstream of the shared controls."""

    def __init__(self, ob):
        self.ob = ob
        nt = ob.data.materials[0].node_tree
        self.nt = nt
        self.link = nt.links.new
        self.new = nt.nodes.new
        self.thrust = nt.nodes['Thrust']
        self.x, self.y, self.z = next(n for n in nt.nodes if n.type == 'SEPXYZ').outputs
        self.depth = self.math('MULTIPLY', self.z, -1., label='Metres aft')
        self.mix = next(n for n in nt.nodes if n.type == 'MIX')
        # Follow the colour mix back to gas.column's transverse and axial
        # power laws. Keep these, the shared cooling and the Thrust control.
        source = self.mix.inputs['Factor'].links[0].from_node
        self.profile, self.along = (pin.links[0].from_node for pin in source.inputs[:2])
        minus = self.profile.inputs[0].links[0].from_node
        self.q_squared = minus.inputs[1].links[0].from_node
        self.q = self.q_squared.inputs[0].links[0].from_node
        self.gate = next(n for n in nt.nodes if n.type == 'MAP_RANGE'
                         and n.interpolation_type == 'SMOOTHERSTEP')
        self.q.label = 'Radius / local hot radius'
        self.profile.label = 'Radial distribution'
        self.along.label = 'Axial falloff'
        self.thrust.label = 'Shared thrust'

    def wire(self, value, socket):
        if isinstance(value, (float, int, tuple)):
            if socket.is_linked:
                self.nt.links.remove(socket.links[0])
            socket.default_value = value
        else:
            self.link(value, socket)

    def math(self, op, *values, label=''):
        n = self.new('ShaderNodeMath')
        n.operation = op
        n.label = label
        for value, i in zip(values, n.inputs):
            self.wire(value, i)
        return n.outputs[0]

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def add(self, a, b):
        return self.math('ADD', a, b)

    def mad(self, a, b, c, label=''):
        return self.math('MULTIPLY_ADD', a, b, c, label=label)

    def window(self, x, a, b, lo=0., hi=1., label='', smooth=True):
        n = self.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
        n.label = label
        for i, v in enumerate((x, a, b, lo, hi)):
            self.wire(v, n.inputs[i])
        return n.outputs[0]

    def scalar(self, name, value):
        n = self.new('ShaderNodeValue')
        n.name = n.label = name
        n.outputs[0].default_value = value
        return n.outputs[0]

    def ramp(self, x, entries, label, mode='LINEAR'):
        n = self.new('ShaderNodeValToRGB')
        n.label = n.name = label
        n.color_ramp.interpolation = mode
        es = n.color_ramp.elements
        for k, (pos, val) in enumerate(entries):
            e = es[0] if k == 0 else es[-1] if k == len(entries)-1 else es.new(pos)
            e.position = pos
            if isinstance(val, (float, int)):
                val = (val,)*3
            e.color = (*val, 1.)
        self.link(x, n.inputs[0])
        return n

    def multiply_gain(self, factor):
        power = self.thrust.inputs[0]
        self.link(self.mul(power.links[0].from_socket, factor), power)


def _lip(col, i):
    """The cold, fuel-rich annulus gives the first hot gas a scalloped lip."""
    delay, bowl, az, span, notch, gain = SLEEVES[i]
    # The visible emitting radius starts at the true exit, flaring a
    # little as it penetrates the jacket. The enclosing mesh never emits.
    for v in col.ob.data.vertices:
        if v.co.z < -.5*LIP_LENGTH:
            v.co.x *= 1.75
            v.co.y *= 1.75
    r0 = b.LIP_D * .5
    slope = col.scalar('Divergence', .078)
    spread = slope
    if SPLAY[i]:
        a, b_axis = b.F1_XY[i]
        out = col.mad(col.x, a/s.SV_F1_RING, col.mul(col.y, b_axis/s.SV_F1_RING))
        free = col.window(out, -.67, 1.72)
        # The pressure field has already fanned out at altitude.
        extra = col.window(slope, .085, .202, SPLAY[i], .021)
        spread = col.mad(free, extra, slope, 'Unconfined margin')
    cone = col.mad(col.depth, spread, r0)
    col.profile.inputs[1].default_value = 1.09
    # A shallow bowl under the lip. Both the angle and the
    # distribution of fuel along the perimeter vary between jackets.
    distance = col.gate.inputs[0].links[0].from_node
    curvature = distance.inputs[1].links[0].from_node
    curvature.inputs[1].default_value = bowl
    theta = col.math('ARCTAN2', col.y, col.x)
    phase = col.scalar('Curtain drift', 0.)
    # Film is drawn rearward. Evaluate the moving seam at an earlier
    # azimuth downstream, under the smaller bright annulus.
    angle = col.mad(col.depth, (.064, -.032, .042, -.056, .023)[i],
                    col.add(theta, phase))
    u = col.math('FRACT', col.mad(angle, .5/math.pi, .5))
    rng = random.Random(SEED+i)
    levels = [(0., .25)]
    for j in range(1, SECTORS):
        levels.append(((j+rng.uniform(-.38, .38))/SECTORS, rng.random()**1.65))
    levels.append((1., .25))
    film = col.ramp(u, levels, 'Cooling film around lip', 'EASE')
    streak = film.outputs['Alpha']
    # A thicker streak delays incandescence and draws the bright
    # perimeter slightly in. It burns away over a few diameters.
    sheath = col.mul(col.window(col.depth, 0., .72), col.window(col.depth, .65, 9., 1., 0.))
    lost = col.mad(streak, -.32, .026)
    radius = col.mad(lost, sheath, cone)
    col.link(radius, col.q.inputs[1])
    # A small, independent change in richness alters the time to light
    # along one perimeter without modulating engine thrust.
    loading = col.scalar('Film loading', 1.)
    offsets = col.mul(streak, 1.14)
    if notch:
        delta = col.math('ABSOLUTE', col.add(angle, -az))
        bite = col.window(delta, span*.15, span, notch, 0., 'Fuel-rich sector')
        offsets = col.add(bite, offsets)
    offsets = col.mul(offsets, loading)
    r2 = curvature.inputs[0].links[0].from_socket
    boundary = col.window(r2, .021, .644, .0, 1.)
    lift = col.scalar('Curtain length', delay)
    gx, gy = GRADIENTS[i]
    gradient = col.mad(col.x, gx, col.mul(col.y, gy))
    variation = col.mad(offsets, boundary, col.add(gradient, lift))
    onset = col.add(distance.outputs[0], col.math('MAXIMUM', 0., variation))
    col.link(onset, col.gate.inputs[0])
    col.gate.inputs[1].default_value = -1.25
    col.gate.label = 'First light inside cooling layer'
    # Only the first, very thin slice of burning gas stays gold.
    heat = col.window(col.gate.outputs[0], .34, 1., .0, 1.)
    # A yellow fringe survives slightly longer at the thicker streaks.
    rich = col.mul(col.mul(sheath, boundary), col.window(offsets, .04, 1.28))
    heat = col.mul(heat, col.mad(rich, -.73, 1.))
    fac = col.mix.inputs['Factor']
    col.link(col.mul(heat, fac.links[0].from_socket), fac)
    col.mix.inputs['A'].default_value = (1., .277, .004, 1.)
    col.mix.inputs['B'].default_value = (1., .86, .56, 1.)
    col.multiply_gain(gain)
    return slope, phase, lift, loading, film


def _shoulders(col, x, y, radius, open_radius, length):
    """Join diagonally opposed jets first. Four channels between them
    close over different distances as the annuli merge with the centre."""
    depth = col.depth
    # Keep a continuous transition at the upstream face of the volume.
    jaw = col.math('MINIMUM', col.math('ABSOLUTE', x), col.math('ABSOLUTE', y))
    # Each of the four channels is bounded by a different pair of
    # cooling films. Keep the inward edges apart a little longer.
    throat = col.mad(x, -.108, col.mad(y, -.043, 1.81))
    jaw = col.window(jaw, .0, throat, 1., 0., 'Valleys between outboards')
    skew = col.mad(x, .212, col.mul(y, -.144))
    rel = col.mad(radius, -.35, depth)
    rel = col.math('SUBTRACT', rel, col.mad(jaw, 2.47, skew))
    col.link(rel, col.gate.inputs[0])
    col.gate.label = 'Confluence of five hot jets'
    for i, a in enumerate((0., 4.75, 0., 1.), 1):
        col.gate.inputs[i].default_value = a
    # Delay the outer edge. Even in thin air the aperture at the
    # nozzle plane remains the same size as the hardware.
    local = col.mad(jaw, -2.11, col.add(depth, skew))
    grow = col.window(local, 0., length, 1., 0., smooth=False)
    # The unconstrained stream in thinner air diverges almost linearly
    # for the first few diameters before it starts losing heat laterally.
    exponent = col.window(open_radius, .367, .452, 1.36, 2.)
    return col.mad(col.math('POWER', grow, exponent), col.add(open_radius, -1.), 1.,
                   'Spread from fixed exits')


def _thermal_depth(col, u, sid):
    """Finite optical depth of the luminous matter itself. Suppress blue
    transmission in the cooling jet, so the trailing edge burns yellow
    against blue sky. Extinction always falls with local emissivity.
    """
    # At low altitude the outer flow already accounts for the growing
    # optical depth of the soot. The last hot filament within that flow
    # thins, rather than swallowing the orange of the surrounding gas.
    haze = ((.435, .206), (.525, .253), (.69, .32), (.9, .45), (1., .52))
    if sid == 'S2':
        haze = ((.41, .227), (.49, .242), (.58, .117), (.69, .059),
                (.85, .039), (1., .045))
    sigma = col.ramp(u, [(0., .006), (.22, .009), (.32, .047), *haze],
                     'Optical depth per unit emission', 'B_SPLINE')
    absorption = col.new('ShaderNodeVolumeAbsorption')
    absorption.inputs['Color'].default_value = (.38, .39, 0., 1.)
    density = col.mul(sigma.outputs[0], col.thrust.outputs[0])
    # Cycles loses some of the overlapping VDB's light when extinction
    # approaches zero. Ignore the optically insignificant last 0.3% per
    # ten metres. Keep emission continuous all the way out to zero.
    resolved = col.math('GREATER_THAN', density, .0003, label='Finite extinction')
    col.link(col.mul(density, resolved), absorption.inputs['Density'])
    out = next(n for n in col.nt.nodes if n.type == 'OUTPUT_MATERIAL')
    h = col.new('ShaderNodeAddShader')
    col.link(out.inputs['Volume'].links[0].from_socket, h.inputs[0])
    col.link(absorption.outputs[0], h.inputs[1])
    col.link(h.outputs[0], out.inputs['Volume'])


def _near_field(col, stride, x, y):
    """Small departures from an axially symmetric merge. Resolve the
    first few diameters at closer intervals than the long cooling tail.
    """
    count = NEAR_STATIONS - 1
    u = col.mul(col.depth, 1./(NEAR_SPACING*count))
    near = col.ramp(u, [(j/count, (.5, .5, .5)) for j in range(count+1)],
                    'Pressure at confluence', 'B_SPLINE')
    delta = col.new('ShaderNodeVectorMath')
    delta.operation = 'ADD'
    col.link(near.outputs[0], delta.inputs[0])
    delta.inputs[1].default_value = (-.5, -.5, -.5)
    sep = col.new('ShaderNodeSeparateXYZ')
    col.link(delta.outputs[0], sep.inputs[0])
    return near, tuple(col.add(a, c) for a, c in zip((stride, x, y), sep.outputs))


def _shaft(col, sid):
    """Retain the shared 365 m optical path. Shed width and energy inside
    the simulated outer flow as the available oxygen falls with height."""
    # The stock frustum has 25 percent overhead. Trim the empty border so
    # the whole volume fits even at the largest required pressure scale.
    for v in col.ob.data.vertices:
        scale = (9.15 if sid == 'S4' else 10.2)/math.hypot(v.co.x, v.co.y)
        v.co.x *= scale
        v.co.y *= scale
    initial = col.scalar('Radius at union', .55)
    length = col.scalar('Length of opening', 37.)
    cooling = col.scalar('Thermal distance', 1.)
    loss = col.mul(col.depth, cooling)
    u = col.mul(loss, 1./HOT_LENGTH)
    # Subtle moving span and offset, sampled in material coordinates.
    # As the shaft dies, the slower edges lag behind the centre.
    # Offset the velocity maximum slightly from the mechanical axis.
    # This lets the last hot streak taper obliquely through the wake.
    r2 = col.mad(col.x, col.x, col.mul(col.y, col.y))
    delay = col.mad(r2, .68, col.mad(col.x, 2.6, col.mul(col.y, -.81)))
    dist = col.mad(delay, col.window(col.depth, 182., 279.), col.depth,
                   'Arrival time across the cooling edge')
    along = col.mul(dist, 1./HOT_LENGTH)
    state = col.ramp(along, [(d/HOT_LENGTH, (.5, .5, .5)) for d in STATIONS], 'Transport', 'B_SPLINE')
    sep = col.new('ShaderNodeSeparateXYZ')
    col.link(state.outputs[0], sep.inputs[0])
    near, (stride, deflect_x, deflect_y) = _near_field(col, *sep.outputs)
    # Small independent left and right excursions, confined to the hot
    # side of the shear layer. Allow about a metre of runout at the top.
    runout = 4.85 if sid != 'S4' else 3.2
    x = col.mad(deflect_x, -runout, col.add(col.x, .5*runout))
    y = col.mad(deflect_y, -.75*runout, col.add(col.y, .375*runout))
    radius = col.math('SQRT', col.mad(x, x, col.mul(y, y)))
    col.link(radius, col.q.inputs[0])
    flare = _shoulders(col, x, y, radius, initial, length)
    taper = col.ramp(u, [(d/HOT_LENGTH, r) for d, r in RADII],
                     'Width inside shear layer', 'B_SPLINE').outputs[0]
    # In the thinning air the hot boundary becomes diffuse. Spread
    # the last light over more gas while lowering its peak, keeping
    # the length of the saturated centre much shorter than the plume.
    thin = col.window(cooling, 1., 1.38, 0., 1., 'Expansion into the fan')
    width = col.mul(thin, .87)
    taper = col.mad(width, col.math('SUBTRACT', 1., taper), taper)
    swing = .29 if sid == 'S4' else .84
    jitter = col.mad(stride, swing, 1.-.5*swing)
    if sid == 'S4':
        # The last bright annulus reaches the mantle as the axial jet
        # loses opacity. Hold the shoulder width through that transition.
        spread = col.window(cooling, 1.34, 1.79, 0., .089, 'Thinning boundary')
        jitter = col.mad(spread, col.window(u, .234, .445, 1., 0.), jitter)
    scale = col.mul(flare, col.mul(taper, jitter))
    col.link(col.mul(.5*b.LANCE_D, scale), col.q.inputs[1])
    gamma = col.window(u, .28, .82, 1.28, 2.74, 'Diffuse outside the white region')
    soft = col.window(u, .257, .507, -.096, 3.35)
    if sid == 'S2':
        # The hot axis stays luminous even as the outer gas cools.
        gamma = col.add(gamma, col.window(u, .19, .682, 0., 3.42))
    col.link(col.mad(thin, soft, gamma), col.profile.inputs[1])
    # Accelerated cooling in the expanding flow. Keep a softer, hotter
    # line on the axis. Once it cools the simulated gas alone is visible.
    # The heat front has finite travel time. At the end of the white
    # section even a small change in mixing shifts the colour boundary.
    warm = state.outputs['Alpha']
    if sid == 'S2':
        lag = col.mul(col.window(u, .19, .49), col.mad(warm, -.093, .0465))
        u = col.add(u, lag)
    tint = col.ramp(u, [(d/HOT_LENGTH, c) for d, c in SPECTRUM],
                    'White to sulphur yellow to amber', 'B_SPLINE')
    col.link(tint.outputs[0], col.mix.inputs['B'])
    col.mix.inputs['A'].default_value = (1., .624, .001, 1.)
    col.link(col.profile.outputs[0], col.mix.inputs['Factor'])
    fade_at = col.mad(thin, -.529, .777)
    reach = col.window(u, fade_at, .998, 1., 0., 'Last burning gas')
    # In denser air, pockets of hot material remain along the centreline
    # after most of the gas has mixed out. Keep this effect inside RIM.
    persistence = col.window(cooling, 1., 1.37, 1., .0)
    remnant = col.mul(persistence, col.window(u, .522, .749, 0., 1.))
    pulses = col.window(warm, .03, .92, -.67, 8.45)
    sustain = col.mad(remnant, pulses, 1., 'Intermittent centreline')
    reach = col.mul(col.mul(reach, reach), sustain)
    if sid == 'S4':
        # Beyond maximum pressure the interior exhaust mixes with less
        # fresh air than the outboard streams do. Withdraw the hard centre
        # first. The annular gas stays soft across the width of the fins.
        # RIM and FAN alone carry the resolved outer lobes and lanes.
        supply = col.window(col.q_squared.outputs[0], .044, .54, -.87, -.28,
                            'Oxygen deficit on the axis')
        # Slight variation in the mixing length across the outboards.
        side = col.mad(x, .0118, col.mul(y, -.0059))
        front = col.add(u, col.mul(side, col.window(u, .17, .405)))
        split = col.window(front, .179, .535, 0., 1., 'Receding axial burn')
        reach = col.mul(reach, col.mad(supply, col.mul(thin, split), 1.))
    # A wider and softer opening at low pressure. Fade out before the
    # flat side of the bounding volume even on a positive pressure crest.
    inner, outer = (8.4, 9.07) if sid == 'S4' else (9.17, 10.05)
    reach = col.mul(reach, col.window(r2, inner**2, outer**2, 1., 0.))
    col.multiply_gain(col.mul(reach, GAIN))
    _thermal_depth(col, u, sid)
    return initial, length, cooling, state, near


def _sample(rng, count):
    return [rng.uniform(-1., 1.) for i in range(count)]


def _read(signal, index):
    i = int(index)
    return signal[i] + s._ease(index-i)*(signal[i+1]-signal[i])


def _key(socket, f, v):
    socket.default_value = v
    socket.keyframe_insert('default_value', frame=f)


def _transport(t, scale, signals):
    """Track successive parcels of the unresolved hot edge at two rates.
    Near the exits the axis is held fixed. Mixing increases the excursions
    of the last thin filament several metres before it ceases to emit.
    """
    span, port, normal, late = signals
    for d in STATIONS:
        a = (t-d*scale/FRONT_SPEED)*9.
        tail = (t-d*scale/TAIL_SPEED)*6.
        start = s._ease(d/21.)
        downstream = s._ease((d-107.)/195.)
        r = .5+start*((.106+.065*downstream)*_read(span, a)
                      + .31*downstream**2*_read(late, tail))
        dx = .5+start*(.142+.298*downstream)*_read(port, a)
        dy = .5+start*(.147+.282*downstream)*_read(normal, a)
        hot = s._ease(.477+1.31*_read(late, tail))
        yield (r, dx, dy, hot)


def _near_sample(t, scale, streams):
    for j in range(NEAR_STATIONS):
        d = j*NEAR_SPACING
        a = (t-d*scale/MERGE_SPEED)*13.
        amp = s._ease(d/15.)*s._ease((NEAR_SPACING*(NEAR_STATIONS-1)-d)/22.)
        dr, dx, dy = (_read(signal, a) for signal in streams)
        yield (.5+.162*amp*dr, .5+.174*amp*dx, .5+.155*amp*dy, 1.)


def _store(ramp, samples):
    """Bake the entire history once, with a native F-curve per channel.
    Let Blender create the correct action slot and data paths first.
    """
    elements = ramp.color_ramp.elements
    frames = sorted(samples)
    for e in elements:
        e.keyframe_insert('color', frame=frames[0])
    anim = ramp.id_data.animation_data
    strip = anim.action.layers[0].strips[0]
    curves = strip.channelbag(anim.action_slot).fcurves
    by_path = {(c.data_path, c.array_index):c for c in curves}
    for i, e in enumerate(elements):
        path = e.path_from_id('color')
        for j in range(4):
            curve = by_path[(path, j)]
            if all(samples[f][i][j] == samples[frames[0]][i][j] for f in frames):
                e.color[j] = samples[frames[0]][i][j]
                curves.remove(curve)
                continue
            pts = curve.keyframe_points
            pts.add(len(frames)-1)
            pts.foreach_set('co', [v for f in frames for v in (f, samples[f][i][j])])
            curve.update()


def _film_loading(ramp, index, sid):
    """Fluctuating thickness along the five annular boundaries.

    The RGB triplet holds a sector's mean loading. Its alpha carries the
    instantaneous measurement used for onset and penetration. Adjacent
    sectors share some of the same feed, with a short transit delay.
    """
    rng = random.Random(SEED + 610 + index)
    flows = [_sample(rng, HISTORY) for i in range(SECTORS)]
    levels = [e.color[0] for e in ramp.color_ramp.elements]
    samples = {}
    for f, t in b.samples(sid):
        row = []
        for j, base in enumerate(levels):
            at = t*(6.7 + .21*index)
            surplus = .453*_read(flows[j%SECTORS], at) + .161*_read(flows[j-1], at-.37)
            fraction = s._ease(.173+.676*base+surplus)
            row.append((base, base, base, fraction))
        samples[f] = row
    _store(ramp, samples)


def _animate(root, sid, lips, shaft):
    rng = random.Random(SEED+100)
    signals = [_sample(rng, HISTORY) for i in range(4)]
    films = [(_sample(rng, HISTORY), _sample(rng, HISTORY)) for i in LIPS]
    streams = [_sample(rng, NEAR_HISTORY) for i in range(3)]
    initial, length, cooling, state, near = shaft
    motions, detail = {}, {}
    for f, t in b.samples(sid):
        s.set_f1_core(root, t, f)
        ob = root['Lance']
        wide = ob.scale.x
        fraction = s._ease((t-b.BLEND[0])/(b.BLEND[1]-b.BLEND[0]))
        # Continue opening smoothly past the shared 2x width mark at +90.
        if t > b.MAX_Q:
            wide = s._interp(((b.MAX_Q, 1.65, .02), (90., 2., .045),
                              (b.BLEND[1], 2.25, .016)), t, hermite=True)
            # Compensate the extra path length in the shared gain.
            power = ob.data.materials[0].node_tree.nodes['Thrust'].inputs[1]
            _key(power, f, power.default_value*ob.scale.x/wide)
            ob.scale.x = ob.scale.y = wide
            ob.keyframe_insert(data_path='scale', frame=f)
        expansion = s._ease((wide-1.4)/.48)
        radius = 6.17+(-.79+.69*expansion)*(wide-1.)
        _key(initial, f, radius/(.5*b.LANCE_D*wide))
        _key(length, f, 31.+(wide-1.)*(23.-8.68*expansion))
        _key(cooling, f, 1.+1.41*fraction)
        motions[f] = list(_transport(t, ob.scale.z, signals))
        detail[f] = list(_near_sample(t, ob.scale.z, streams))
        spread = .059+(.147-.015*expansion)*(wide-1.)
        for i, (slope, phase, lift, loading, _) in enumerate(lips):
            film, slip = films[i]
            _key(slope, f, spread+.009*_read(film, t*4.))
            _key(phase, f, .118*_read(slip, t*6.9))
            _key(lift, f, max(.016, SLEEVES[i][0]+.124*_read(film, t*6.1)))
            _key(loading, f, .94+.377*_read(slip, t*8.44))
    _store(state, motions)
    _store(near, detail)
    for i, controls in enumerate(lips):
        _film_loading(controls[-1], i, sid)


def _layout(nt):
    """Leave an editable graph, with sources left and emission on the right."""
    inputs = {n: [] for n in nt.nodes}
    for link in nt.links:
        inputs[link.to_node].append(link.from_node)
    depth = {}
    def place(n, level):
        if depth.get(n, -1) >= level:
            return
        depth[n] = level
        for source in inputs[n]:
            place(source, level+1)
    place(next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), 0)
    for n in list(nt.nodes):
        if n not in depth:
            nt.nodes.remove(n)
    for level in range(max(depth.values())+1):
        nodes = [n for n in depth if depth[n] == level]
        for j, n in enumerate(nodes):
            n.location = (-310*level, 400*(.5*(len(nodes)-1)-j))


def build():
    for sid in b.views(*SHOTS):
        with b.package('CORE', sid):
            root = s.f1_core('CORE_'+sid, stack=b.body(sid),
                             T=b.T0[sid], slow=b.SLOW)
            for part in (*LIPS, 'Lance', 'Pad'):
                root[part].data.materials[0].name = 'CORE_EMIT_'+sid+'_'+part
            # Retain the factory rig for set_f1_core. Skip the dormant pad.
            root['Pad'].hide_render = root['Pad'].hide_viewport = True
            lips = [_lip(Column(root[part]), i) for i, part in enumerate(LIPS)]
            shaft = _shaft(Column(root['Lance']), sid)
            _animate(root, sid, lips, shaft)
            for part in (*LIPS, 'Lance'):
                _layout(root[part].data.materials[0].node_tree)
