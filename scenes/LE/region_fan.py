"""E, S1 and S2. Expanded kerosene exhaust in thin air.

Extend the single gas.fan already built by shared.thin_plume. Its transform
and Thrust still set spread, axial drift, contraction and optical power.
Hollow is the factory release curve. Balance is left for the lighting pass.

Distance d increases aft from the head of the volume. In each cross section
u and v are the two fin diagonals in units of local plume radius. q is the
distance from the axis in the same units. +u is low in both tracking views.

The three packed tables hold coefficients of the 3-D flow as it passes a
station. The first parameter in each is distance advected. The other is
either azimuth about the axis or slope across the inner jets. The shader
integrates the emitting medium all the way through, including the far wall.
"""

import math

import bpy
import numpy as np

import base as b


# Shared gas.fan dimensions before the animated angle correction.
RAD = 6.65
DIVERGENCE = math.tan(math.radians(33.))
LENGTH = b.JET_LENGTH
TRANSPORT = 340.                # m/s on the supplied gas.fan travel socket
RELEASE_SPEED = 2150.           # estimated propagation of loss of feed, m/s
SPREAD_LOSS = .26
REACH = .89 * LENGTH
SIDES, STATIONS = 64, 25
INLET, CROWN = 45., 16.         # reserve at the contracting front, metres

# Variation per 512 m of travel. Four independent stretches make up the
# full signal so it does not repeat in either take.
RIM_SEED, LANE_SEED = 3957, 506
UPPER_LOBES, LOWER_LOBES = 4, 5
OPENINGS, POCKETS = 3, 2
STRETCHES = 4
SIGNAL_SPAN = STRETCHES * 512.
AXIAL_SAMPLES, CIRCUMFERENCE_SAMPLES, TUBE_SAMPLES = 3072, 384, 576
SLOPES = 2.60

# Two broad inner streams and two compressed shoulders give four lanes.
# Entries are signed position, Gaussian sigma and relative emission.
INNER = ((-.212, .114, .122), (.119, .111, .071))
FILAMENTS = ((-.424, .036, .151), (.547, .029, .106))
TROUGH = .389
SWELL, EDGE_GAIN = .058, .286
GAIN = .942


def smooth_field(rng, nx, ny, h=CIRCUMFERENCE_SAMPLES):
    """One band of periodic, smoothly interpolated fluctuations."""
    def gather(values, size):
        t = (np.arange(size, dtype=np.float32) + .5) * (len(values) / size)
        k = t.astype(int)
        t -= k
        t = (t*t*(3. - 2.*t))[:, None]
        return values[k]*(1. - t) + values[(k+1) % len(values)]*t

    grid = rng.standard_normal((nx, ny)).astype(np.float32)
    return gather(gather(grid, AXIAL_SAMPLES).T, h)


def lobes(rng, count):
    """Unequal spacing, skew of a compression followed by rarefaction."""
    k = count * STRETCHES
    span = rng.uniform(.71, 1.35, k)
    span *= SIGNAL_SPAN / span.sum()
    x = (np.arange(AXIAL_SAMPLES) + .5) * SIGNAL_SPAN / AXIAL_SAMPLES
    s = (x + rng.uniform(0, SIGNAL_SPAN)) % SIGNAL_SPAN
    ends = span.cumsum()
    i = np.searchsorted(ends, s)
    u = (s - ends[i] + span[i]) / span[i]
    up = rng.uniform(.58, .894, k)[i]
    a = np.where(u < up, u/up, (1. - u)/(1. - up))
    return ((a*a*(3. - 2.*a))*rng.uniform(.56, 1.21, k)[i] - .42).astype(np.float32)


def boundary_signal():
    """Radial displacement, radiance and thickness of the shear layer."""
    rng = np.random.default_rng(RIM_SEED)
    n = CIRCUMFERENCE_SAMPLES
    theta = (np.arange(n, dtype=np.float32)[:, None] + .5) * (math.tau/n)
    h = (1. - np.cos(theta)) * .5
    pulse = h*lobes(rng, UPPER_LOBES) + (1. - h)*lobes(rng, LOWER_LOBES)

    def band(nx, ny):
        return smooth_field(rng, nx, ny)

    coarse = .64*band(37, 9) + .38*band(89, 21)
    fine = (.42*band(156, 37) + .27*band(324, 70) +
            .14*band(660, 151) + .083*band(1280, 236))
    # The top and bottom seams have different pitches. Part of the gas
    # fans beyond the main ridge, leaving a thinner layer in its lee.
    edge = 1.27*pulse + .265*coarse + .176*fine
    light = .42*pulse + .29*coarse + .46*fine + .22*band(26, 7)
    thickness = -.61*pulse + .25*band(17, 5) + .21*band(44, 24) + .22*fine
    return edge, light, thickness


def tube_signal():
    """Interior pressure lanes, temperature variation and fine compression."""
    rng = np.random.default_rng(LANE_SEED)

    def band(nx, ny=1):
        return smooth_field(rng, nx, ny, h=TUBE_SAMPLES if ny > 1 else 1)

    u = ((np.arange(TUBE_SAMPLES, dtype=np.float32)[:, None] + .5)
         / TUBE_SAMPLES - .5) * SLOPES
    shear = .78*band(12, 8) + .31*band(27, 28) + .19*band(41, 56)
    folds = (.61*band(13, 24) + .38*band(27, 49) +
             .24*band(51, 92) + .16*band(86, 180))
    grain = (.39*band(47, 37) + .33*band(85, 83) + .23*band(139, 174) +
             .18*band(322, 381) + .07*band(714, 520))
    su = u + .048*shear + .025*folds + .011*grain

    def stream(c, w, k):
        centre = c + .035*band(9)
        spread = w*np.clip(1. + .27*band(13) + .175*folds, .48, 1.66)
        flow = np.clip(1. + .255*band(18) + .21*grain, .07, 2.)
        return k*np.exp(-.5*((su-centre)/spread)**2)*flow

    upper, lower = (stream(*p) for p in INNER)
    bright, faint = (stream(*p) for p in FILAMENTS)
    tears = lobes(rng, OPENINGS)
    filling = np.clip(.97 - 2.47*tears + .22*grain + .24*folds, .01, 1.)
    mixing = np.clip(.49 + lobes(rng, POCKETS) + .22*shear, 0., 1.)
    high = np.exp(-.5*((su+.574)/.17)**2)
    low = np.exp(-.5*((su-.497)/.19)**2)
    drifts = (high*(1.-mixing) + low*mixing) * .052
    cavity = .059*np.exp(-.5*((su-TROUGH)/.10)**2)
    lanes = upper*(.38 + .69*filling) + lower + bright*filling + faint + drifts - cavity
    heating = .34*shear + .39*folds + .58*grain
    pressure = .64*folds + .45*grain
    return lanes*3.2 - .38, heating, pressure


def compression_signal():
    """Long folds where pairs of expanding jets meet.

    The fines are swept sideways with the same slip as the broad ribbon.
    Use narrower tongues in hot patches and let the cool return spread.
    Compress on the advancing side of each fold. The other shoulder is
    broader, cooler, and more broken up.
    """
    rng = np.random.default_rng(2206)
    n = 824

    def band(x, y):
        return smooth_field(rng, x, y, h=n)

    slide = (.023*band(21, 19) + .011*band(49, 41) +
             .006*band(96, 64) + .0029*band(218, 175))
    u = np.arange(n, dtype=np.float32)[:, None] + slide*(n/SLOPES)
    a = np.floor(u).astype(np.int32)
    f = u-a.astype(np.float32)
    x = np.arange(AXIAL_SAMPLES)

    def carry(signal):
        return signal[a % n, x]*(1.-f) + signal[(a+1) % n, x]*f

    ribbons = .73*band(18, 96) + .54*band(35, 171) + .31*band(60, 367)
    fringe = .58*band(88, 242) + .33*band(208, 467) + .24*band(498, 727)
    # Fold down the slope, breaking each strand with its own bias. The
    # T-dependent shader lookup transports the whole section downstream.
    heat = .54*band(26, 39) + .31*band(94, 101)
    creases = .83*carry(ribbons + .55*fringe) + .19*heat
    breaks = .54*carry(fringe) + .36*band(67, 81) + .37*band(83, 231)
    # Near the hot ridges the smaller folds survive. Elsewhere they
    # disperse into the surrounding blue and read only as soft patches.
    return creases*np.clip(.79+.41*heat, .26, 1.12), breaks, heat


def integrate_flow(values, flow):
    """Mean over the distance travelled in half an exposure cycle.

    Cycles blurs the moving hull, but material nodes are evaluated at
    frame time. Integrate the rapid variations here along the advected
    dimension only. The wrap is continuous, as in the shader lookup.
    """
    length = max(1., AXIAL_SAMPLES*TRANSPORT*flow/(2.*b.FPS*b.SLOW*SIGNAL_SPAN))
    radius = math.ceil((length-1.)*.5)
    def average(a):
        out = a.copy()
        for i in range(1, radius+1):
            portion = min(1., .5*(1.+length)-i)
            out += portion*(np.roll(a, i, axis=1)+np.roll(a, -i, axis=1))
        return out / length
    return tuple(average(a) for a in values)


def packed(name, values):
    """Signed coefficients mapped to [0,1] and saved inside the blend."""
    h, w = values[0].shape
    im = bpy.data.images.new('FAN_' + name, width=w, height=h, alpha=False,
                             float_buffer=False, is_data=True)
    a = np.empty((h, w, 4), np.float32)
    for i, field in enumerate(values):
        a[:, :, i] = np.clip(.5 + .5*field, 0., 1.)
    a[:, :, 3] = 1.
    im.pixels.foreach_set(a.ravel())
    im.pack()
    return im


class Field:
    """Helpers for the material. Keep factory inputs, output and all keys."""

    def __init__(self, nt):
        self.nt = nt
        self.link = nt.links.new
        self.new = nt.nodes.new
        nodes = nt.nodes
        self.emit = next(n for n in nodes if n.type == 'EMISSION')
        self.gate = nodes['Thrust']
        self.trim = nodes['Balance']
        self.hollow = nodes['Hollow'].outputs[0]
        self.travel = next(n for n in nodes if n.type == 'VALUE' and n.name != 'Hollow').outputs[0]
        self.xyz = next(n for n in nodes if n.type == 'SEPXYZ')
        keep = {self.xyz, self.travel.node, self.hollow.node, self.trim, self.gate,
                self.emit, self.xyz.inputs[0].links[0].from_node,
                next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')}
        for node in list(nodes):
            if node not in keep:
                nodes.remove(node)

    def set(self, sock, value):
        if isinstance(value, (int, float)):
            sock.default_value = value
        else:
            self.link(value, sock)

    def math(self, op, *args):
        n = self.new('ShaderNodeMath')
        n.operation = op
        for i, a in enumerate(args):
            self.set(n.inputs[i], a)
        return n.outputs[0]

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mad(self, a, b, c):
        return self.math('MULTIPLY_ADD', a, b, c)

    def remap(self, t, a, b, y=0., z=1.):
        n = self.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        for i, x in enumerate((t, a, b, y, z)):
            self.set(n.inputs[i], x)
        return n.outputs[0]

    def bulge(self, d, mid, width, peak=1.):
        return self.remap(self.math('ABSOLUTE', self.sub(d, mid)), 0., width, peak, 0.)

    def lookup(self, im, x, y):
        n = self.new('ShaderNodeTexImage')
        n.image = im
        xy = self.new('ShaderNodeCombineXYZ')
        self.link(x, xy.inputs[0])
        self.link(y, xy.inputs[1])
        self.link(xy.outputs[0], n.inputs['Vector'])
        sep = self.new('ShaderNodeSeparateXYZ')
        self.link(n.outputs[0], sep.inputs[0])
        return sep.outputs

    def tint(self, frac, blue, hot):
        n = self.new('ShaderNodeMixRGB')
        self.set(n.inputs[0], frac)
        n.inputs[1].default_value = (*blue, 1.)
        n.inputs[2].default_value = (*hot, 1.)
        return n.outputs[0]


def envelope(ob):
    """Give gas.fan clearance at its free edge and contracting inlet."""
    def radius(d):
        t = (d-28.) / (REACH-28.)
        slope = DIVERGENCE * (1. - SPREAD_LOSS*b.s._ease(t))
        return RAD + max(0., d)*slope

    cutoff = b.SID == 'S2'
    start = -INLET-1. if cutoff else -.35
    vertices, faces = [], []
    for i, z in enumerate(np.linspace(start, LENGTH, STATIONS)):
        reach, pad = z, 0.
        if cutoff:
            reach += INLET*(1. - b.s._ease((z-30.)/290.))
            pad = CROWN*(1. - b.s._ease((reach-30.)/150.))
        # Even the outermost wrinkle must clear the polygon chord.
        reserve = 1./(1. - 1.9*SWELL - .026)
        r = (radius(reach) + pad) * max(1.176, reserve + .005) + 2.
        for j in range(SIDES):
            a = math.tau*j/SIDES
            vertices.append((r*math.cos(a), r*math.sin(a), -z))
            if i:
                p = i*SIDES + j
                q = i*SIDES + (j+1) % SIDES
                faces.append((p-SIDES, p, q, q-SIDES))
    n = len(vertices)
    faces.extend([tuple(range(SIDES)), tuple(reversed(range(n-SIDES, n)))])
    mesh = ob.data
    mesh.clear_geometry()
    mesh.from_pydata(vertices, [], faces)
    mesh.update()


def coordinates(g):
    x, y, z = g.xyz.outputs
    d = g.mul(z, -1.)
    # The last product leaving the fins lags the contracting wake.
    if b.SID == 'S2':
        d = g.mad(g.hollow, g.remap(d, 30., 320., INLET, 0.), d)
    spread = g.remap(d, 28., REACH, DIVERGENCE, (1.-SPREAD_LOSS)*DIVERGENCE)
    r = g.mad(g.math('MAXIMUM', d, 0.), spread, RAD)
    if b.SID == 'S2':
        r = g.mad(g.hollow, g.remap(d, 30., 180., CROWN, 0.), r)
    inv = g.math('DIVIDE', 1., r)
    k = g.mul(inv, math.sqrt(.5))
    u = g.mul(g.add(x, y), k)
    v = g.mul(g.sub(x, y), k)
    q = g.math('SQRT', g.mad(u, u, g.mul(v, v)))
    q.node.label = 'r / expanding radius'
    return d, u, v, q, inv


def front_time(g, seconds):
    """Elapsed launch seconds from the keyed gas.fan flow coordinate."""
    return g.mad(g.travel, b.SLOW/TRANSPORT, b.T(0) - seconds)


def transport(g, d):
    if b.SID != 'S2':
        return d
    # Compensate for compression along Z. The pressure waves must keep
    # travelling aft as the emission envelope shortens. The .38 and 107
    # are the contraction and translation in shared.set_thin_plume.
    age = front_time(g, b.OUTER_OFF)
    fold = g.remap(age, 0., .50)
    axial = g.mul(g.xyz.outputs['Z'], -1.)
    return g.mad(fold, g.mad(axial, -.38, 107.*.74), axial)


def centre_cutoff(g, d, u, q, gas, rim):
    """Relative redistribution of light behind the extinguished fifth jet."""
    if b.SID == 'S1':
        age = front_time(g, b.CENTRE_OFF)
        empty = g.remap(g.mad(d, -1./RELEASE_SPEED, age), 0., .5)
        empty.node.label = 'Centre cutoff'
    else:
        empty = 1.
    # In the first seconds the colour drains from jet 5. By the second
    # view the four streams have been expanding into this gap for 25 s.
    core_loss = -.82 if b.SID == 'S1' else -.43
    hole = g.remap(q, .19, .771, core_loss, .04)
    side = g.remap(g.math('ABSOLUTE', u), .21, .84, -.15, .177)
    return g.mul(gas, g.mad(hole, empty, 1.)), g.mul(rim, g.mad(side, empty, 1.))


def boundary(g, d, u, v, q):
    """Roll two dissimilar shoulders along the outside of the same bell."""
    # Pressure waves travel more slowly than the hot products.
    lag = g.mad(g.travel, -.414, d)
    polar = g.mul(g.math('ARCTAN2', v, u), 1./math.tau)
    data = packed('Shear', integrate_flow(boundary_signal(), .414))
    phase = g.mul(g.mad(v, g.mul(d, -.145), lag), 1./SIGNAL_SPAN)
    edge, light, spread = g.lookup(data, phase, polar)
    wave = g.mad(edge, 2., -1.)
    # Pressure differences become less distinct as the plume merges
    # into blue air. Ease out the sharp skin before the rest of the gas.
    damp = g.remap(d, 86., 381., 1., .475)
    bend = g.mad(g.mul(wave, damp), -SWELL*1.9, 1.)

    # Fine compression and expansion on the moving contact surface.
    slip = g.mad(g.travel, -.093/SIGNAL_SPAN, phase)
    slip = g.mad(wave, 14./SIGNAL_SPAN, slip)
    _, compress, leak = g.lookup(data, g.mul(slip, 4.98), g.mul(polar, 3.))
    t = g.mul(q, g.mad(compress, .052, g.sub(bend, .026)))
    face = g.remap(t, .966, .998, 1., 0.)
    face.node.label = 'Free edge'

    # Each bright wall has a thinner compression just outside it.
    width = g.mad(u, .036, g.mad(spread, .17, .119))
    # Inside the flaring scallop, a denser sheet carries on almost straight.
    # A depression opens between the two ridges as the outer one overshoots.
    crest = g.mad(wave, -.059, .806)
    wall = g.bulge(t, crest, width, EDGE_GAIN)
    skin = g.bulge(t, .946, .048, .578)
    local = g.mul(g.mad(spread, .58, .71), g.mad(leak, 1.56, .22))
    wall = g.add(wall, g.mul(skin, g.mul(g.mad(damp, .55, .45), local)))
    lobe = g.mad(g.math('ABSOLUTE', u), 1.02, .095)
    lit = g.mul(g.mul(wall, lobe), g.mad(light, 1.43, .285))
    lit.node.label = 'Shoulders'
    return face, lit, wave


def lanes(g, d, u, v, q, wave):
    """Advect the inner jets along the bent shear layers."""
    knots = packed('Flux', integrate_flow(tube_signal(), 1.))
    parcel = g.sub(d, g.travel)
    sweep = g.mad(v, .18, g.mad(g.mul(wave, q), .059, u))
    flux = g.mad(sweep, 1./SLOPES, .5)
    axial = g.mad(v, 19., g.mad(q, 37., parcel))
    inner, heat, corr = g.lookup(knots, g.mul(axial, 1./SIGNAL_SPAN), flux)
    ridge = g.mad(inner, .625, -.19375)    # inverse of the table encoding
    back = g.remap(q, .41, .97, .98, .12)
    bed = g.mad(heat, .055, .010)
    pressure = g.mad(corr, 1.29, .355)
    gas = g.mad(g.mul(back, ridge), pressure, bed)
    gas.node.label = 'Interior lanes'
    return gas, heat, pressure


def slipstream(g, d, u, v, q, gas, rim, heat, wave):
    """Finer structure along the plane between opposing outboards.

    The shear layer is a finite fraction of the cross section. The dense
    patches on the centreline of that layer are thin and break up first.
    This flow has less axial speed than the bright streaks running down it.
    """
    knots = packed('Slip', integrate_flow(compression_signal(), .288))
    # The outboard folds roll out with the scallop. The gas behind it
    # streams down a shallower pitch between the four jets.
    offset = g.mad(u, .096, .19)
    slope = g.mad(v, offset, g.mul(u, g.mad(g.mul(q, wave), -.033, 1.)))
    advance = g.mad(g.travel, -.288, d)
    position = g.mad(g.mul(d, -.132), v, advance)
    fold, breaks, pocket = g.lookup(knots, g.mul(position, 1./SIGNAL_SPAN),
                                    g.mad(slope, 1./SLOPES, .5))
    stream = g.mad(breaks, .93, g.mad(fold, 1.38, -1.155))
    layer = g.bulge(v, -.045, .409)
    layer.node.label = 'Contact layer'
    sheath = g.mul(layer, g.math('MAXIMUM', stream, -.703))
    gas = g.mul(gas, g.mad(sheath, 1.19, 1.))
    rim = g.mul(rim, g.mad(sheath, 1.20, 1.))
    heat = g.mad(sheath, .66, g.mad(pocket, .84, g.sub(heat, .42)))
    return gas, rim, heat


def temperature(g, d, rim, heat):
    """Three stages of cooling from almost white to diluted blue."""
    hot = g.remap(d, 13., 68., .35, 0.)
    mid = g.remap(d, 63., 226., .25, 0.)
    cool = g.remap(d, 239., 636., .13, 0.)
    field = g.mad(heat, .29, g.mad(rim, .207, g.add(hot, g.add(mid, cool))))
    g.link(g.tint(field, (.197, .565, 1.), (.975, .978, 1.)), g.emit.inputs[0])


def extinction(g, d, u, q, gas, rim, wave, pressure):
    """Two thinning fronts. The middle goes first, then the broken walls."""
    if b.SID == 'S1':
        return g.mul(g.add(gas, rim), g.remap(d, 0., 29.))
    h = g.hollow
    onset = g.mul(q, .28)
    middle = g.remap(h, onset, g.add(onset, .68), 1., .035)
    # As the middle collapses the outer skin runs ahead of the last
    # pressure ridge. Thin the vacant corners of the mouth continuously.
    shift = g.mad(u, 8., g.mad(wave, 14., 26.))
    lead = g.mul(h, g.mul(q, q))
    inlet = g.remap(d, g.mul(lead, 4.), g.mad(lead, 56., g.mad(h, shift, 26.)))
    head = g.mad(h, shift, 57.)
    roll = g.bulge(d, head, 72., 1.58)
    shoulder = g.mad(h, g.add(roll, 1.05), 1.)

    # One bowed compression still visible across the hollowing centre as
    # supply ceases. See the tracking sequence at FBR 938 s.
    skew = g.mad(u, -5., g.mul(g.mul(q, wave), 12.))
    edge = g.mad(g.mul(q, q), 69., skew)
    crest = g.mad(h, 27., g.add(edge, 17.))
    rolloff = g.bulge(d, crest, 16., 3.14)
    # Traces of cooling gas still stream into the pressure ridge from
    # the engine side. They catch the light just ahead of the bright arc.
    rolloff = g.add(rolloff, g.bulge(d, 24., 49., .865))
    loading = g.mad(pressure, .93, .06)
    fold = g.remap(q, .335, .937, 1., 0.)
    packet = g.mul(g.mul(g.mul(loading, loading), rolloff), g.mul(fold, g.mul(h, h)))
    packet.node.label = 'Last compression'
    skin = g.mad(rim, shoulder, packet)
    return g.mul(inlet, g.mad(gas, middle, skin))


def layout(g):
    """Leave the material legible in Blender. Never rename keyed nodes."""
    nodes = list(g.nt.nodes)
    output = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
    levels = {}
    def visit(node, level):
        if level <= levels.get(node, -1):
            return
        levels[node] = level
        for sock in node.inputs:
            for link in sock.links:
                visit(link.from_node, level + 1)
    visit(output, 0)
    rows = {}
    for node in nodes:
        level = levels.get(node, 0)
        y = rows.get(level, 0)
        node.location = (480 - 220 * level, y)
        if node.type in {'MATH', 'MAP_RANGE', 'COMBXYZ', 'SEPXYZ'}:
            node.hide = node not in {g.gate, g.trim}
        rows[level] = y - (100 if node.hide else 425)
    g.trim.label = 'Balance'
    g.gate.label = 'Thrust'
    g.hollow.node.label = 'Hollow'
    g.travel.node.label = 'Distance advected (m)'
    g.emit.label = 'Optically thin F-1 products'


def build():
    if b.SID not in ('S1', 'S2'):
        return
    ob = b.fx('Plume')['Wake']
    g = Field(ob.data.materials[0].node_tree)
    envelope(ob)
    d, u, v, q, inv = coordinates(g)
    advected = transport(g, d)
    face, rim, wave = boundary(g, advected, u, v, q)
    gas, heat, pressure = lanes(g, advected, u, v, q, wave)
    rim = g.mul(rim, g.mad(pressure, .83, .17))
    gas, rim, heat = slipstream(g, advected, u, v, q, gas, rim, heat, wave)
    gas, rim = centre_cutoff(g, d, u, q, gas, rim)
    radiance = extinction(g, d, u, q, gas, rim, wave, pressure)
    # Allow for the increasing optical path, then fade out within the
    # aft cap. The shared Thrust gate remains downstream of everything.
    fade = g.remap(d, .243*LENGTH, LENGTH, GAIN, 0.)
    fade.node.label = 'Far fade'
    src = g.mul(g.mul(inv, fade), g.mul(face, g.math('MAXIMUM', radiance, 0.)))
    g.link(src, g.gate.inputs[0])
    temperature(g, d, rim, heat)
    layout(g)
