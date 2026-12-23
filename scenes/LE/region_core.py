"""E / S-IC • five streams into a shared wake.

Use the six private gas volumes of shared.thin_plume. The downstream wake
belongs to FAN. All distances are measured from the F-1 exit plane. Keys for
pressure, power and the travel of the recirculation boundary come from base.
"""
import math
import bpy
import numpy as np
import base as b

CENTER = 5
ENGINE_COUNT = len(b.F1_XY)
WARM_SHOULDERS = (1, 3)
AZIMUTH_STEPS = 56
RIM_BASE = 21.9
RIM_SLOPE = .162
FLOW_SEED = 506
# A to D, then the fixed centre. Small departures from a common jet.
REL_PRESSURE = (1.049, .977, 1.019, .946, 1.)
REACH_M = (63., 55., 61., 51., 96.)
# Recovery from the cooler film lining each nozzle extension.
MIX_M = (1.97, 2.23, 2.32, 2.69, 2.18)
JET_GAIN = (1.20, .92, 1.28, .89, 5.76)
HEAT_GAIN = .028
# Reconstructed angles used by shared.set_thin_plume.
EXPANSION = ((120., 22.5), (135., 27.), (150., 32.), (b.OUTER_OFF, 34.))
# Propagation of loss of feed, also used by the long pressure lanes in FAN.
RELEASE_SPEED = 2150.

# Packed pressure samples over a longer transit than either shot.
TRANSIT_M = 1536
SLOPE_SPAN = 3.4


def flow_table():
    """Transport pressure on widening streamlines. Integrate the result in
    three dimensions in Cycles. The field is periodic in both coordinates,
    avoiding seams. A single data block feeds all five volume shaders.

    The three channels represent lateral wander, axial striation and
    short compression ripples. Each band has two independent length scales
    in metres aft and fractions of a jet radius transverse. Filtering here
    saves evaluating several noise octaves at every volume step.
    """
    rng = np.random.default_rng(FLOW_SEED)
    w, h = TRANSIT_M, 320
    kx = math.tau * np.fft.rfftfreq(w, TRANSIT_M/w)
    ky = math.tau * np.fft.fftfreq(h, SLOPE_SPAN/h)[:, None]
    signal = np.ones((h, w, 4), np.float32)

    def channel(index, *bands):
        profile = 0.
        for sx, sy, gain in bands:
            radius = (kx*sx)**2 + (ky*sy)**2
            profile += (gain*math.sqrt(sx*sy)) * np.exp(-.5*radius)
        profile[0, 0] = 0.
        p = np.fft.irfft2(profile*np.fft.rfft2(rng.standard_normal((h, w))))
        signal[:, :, index] = np.clip(.5 + .14*p/p.std(), 0., 1.)

    channel(0, (20., .43, .84), (9., .22, .44), (3.7, .124, .19))
    channel(1, (24., .084, .72), (12., .034, .63), (4.3, .014, .31))
    channel(2, (6., .096, .55), (3.1, .038, .62), (1.6, .018, .34))
    table = bpy.data.images.new('CORE_Convection', width=w, height=h,
                                alpha=False, float_buffer=False, is_data=True)
    table.pixels.foreach_set(signal.ravel())
    table.pack()
    return table


class Field:
    """Small shader vocabulary for the optically thin emitters."""
    def __init__(self, obj, gain):
        mat = obj.data.materials[0]
        self.tree = mat.node_tree
        mat.cycles.emission_sampling = 'NONE'
        self.thrust = self.tree.nodes['Thrust']
        self.balance = self.tree.nodes['Balance']
        self.balance.inputs[1].default_value = gain
        self.emit = next(n for n in self.tree.nodes if n.type == 'EMISSION')
        self.clock = None
        # Keep the existing power controls AND the gas.fan advection clock.
        for n in list(self.tree.nodes):
            if n.type == 'VALUE':
                self.clock = n.outputs[0]
                n.label = 'Travel downstream (m)'
            elif n not in (self.thrust, self.balance, self.emit) and n.type != 'OUTPUT_MATERIAL':
                self.tree.nodes.remove(n)
        p = self.node('TexCoord').outputs['Object']
        self.x, self.y, self.z = self.node('SeparateXYZ', p).outputs

    def wire(self, value, inlet):
        if isinstance(value, (float, int, tuple)):
            inlet.default_value = value
        else:
            self.tree.links.new(value, inlet)

    def node(self, kind, *args):
        n = self.tree.nodes.new('ShaderNode' + kind)
        for value, inlet in zip(args, n.inputs):
            self.wire(value, inlet)
        return n

    def math(self, op, *args):
        n = self.node('Math', *args)
        n.operation = op
        return n.outputs[0]

    def add(self, a, c): return self.math('ADD', a, c)
    def sub(self, a, c): return self.math('SUBTRACT', a, c)
    def mul(self, a, c): return self.math('MULTIPLY', a, c)
    def mul_add(self, a, c, d): return self.math('MULTIPLY_ADD', a, c, d)
    def ratio(self, a, c): return self.math('DIVIDE', a, c)
    def r2(self, x, y): return self.mul_add(x, x, self.mul(y, y))

    def product(self, a, *args):
        for value in args:
            a = self.mul(a, value)
        return a

    def smooth(self, x, lo, hi, a=0., c=1.):
        n = self.node('MapRange', x, lo, hi, a, c)
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        return n.outputs[0]

    def tint(self, amount, a, c):
        return self.node('MixRGB', amount, a, c).outputs[0]

    def noise(self, x, y, z, seed, detail):
        v = self.node('CombineXYZ', self.add(x, 7.13 * seed),
                      self.add(y, -3.27 * seed), z).outputs[0]
        n = self.node('TexNoise', v)
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .53
        return self.sub(n.outputs['Fac'], .5)

    def keys(self, name, pairs):
        n = self.node('Value')
        n.name = n.label = name
        s = n.outputs[0]
        for frame, value in pairs:
            s.default_value = value
            s.keyframe_insert('default_value', frame=frame)
        return s

    def finish(self, power, colour):
        self.wire(power, self.thrust.inputs[0])
        self.wire(colour, self.emit.inputs['Color'])
        self.thrust.label = 'Thrust | factory keys'
        self.balance.label = 'Balance | gain'
        self.layout()

    def layout(self):
        """Keep the top-level controls together at the right of an editable graph."""
        predecessors = {node: [] for node in self.tree.nodes}
        for link in self.tree.links:
            predecessors[link.to_node].append(link.from_node)
        depth = {}
        def upstream(node, column):
            if column > depth.get(node, -1):
                depth[node] = column
                for src in predecessors[node]:
                    upstream(src, column+1)
        output = next(n for n in self.tree.nodes if n.type == 'OUTPUT_MATERIAL')
        upstream(output, 0)
        # Put optical controls above the calculations.
        rows = {}
        for node in (self.balance, self.thrust, *self.tree.nodes):
            if node not in depth:
                continue
            col = depth.pop(node)
            y = rows.get(col, 0.)
            node.location = (730.-236.*col, y)
            node.select = False
            rows[col] = y - (505. if node.type == 'TEX_NOISE' else 305.)
        self.tree.nodes.active = self.balance


def support(obj, sections):
    """Closed volume boundary with clearance around the optical falloff.
    Sections run in order of DECREASING local Z, along the exhaust."""
    verts, faces = [], []
    n = AZIMUTH_STEPS
    for k, (z, r, x, y) in enumerate(sections):
        for j in range(n):
            a = math.tau*j/n
            verts.append((x+r*math.cos(a), y+r*math.sin(a), z))
            if k:
                h = (k-1)*n
                i, l = h+j, h+(j+1)%n
                faces.append((i, i+n, l+n, l))
    faces += [tuple(range(n)), tuple(reversed(range(len(verts)-n, len(verts))))]
    mesh = obj.data
    mesh.clear_geometry()
    mesh.from_pydata(verts, [], faces)
    mesh.update()


def jet_support(obj, number):
    """Concentric skins give Cycles unambiguous entry / exit intersections.
    At 95 km a ray which hits two crossing skins can miss the second
    intersection. Each engine still has its own nozzle coordinates.
    The luminous field fades to zero well inside each of these sections.
    """
    x, y = b.F1_XY[number-1]
    obj.location = x, y, 0.
    if b.SID == 'S1':
        # Open rapidly in the first few diameters. Further aft, keep
        # these layers within the shared wake.
        k = (4, 2, 3, 1, 0)[number-1]
        forms = []
        for z in (0., 12., 21., 25., 42., 60., 87., 96., 99.):
            r = min(7.95+.764*z, RIM_BASE+.4+RIM_SLOPE*z)
            # Offset the side and both end caps.
            az = z + (k*.65 if z>86. else -k*.07 if z==0. else 0.)
            forms.append((-az, r + k*.124, -x, -y))
        support(obj, forms)
        return
    k = (3, 1, 2, 0, 4)[number-1]
    hull = [(0., 7.68), (11., 15.6), (33., 31.), (46., 40.),
            (53., 42.), (58., 39.), (62., 30.), (64., 18.)]
    if number in (1, CENTER):
        hull = hull[:5] + [(76., 36.), (88., 30.), (96., 17.), (98., 6.)]
    sections = []
    for d, r in hull:
        pad = -.16 - k*.27 if not d else (k*1.28 if d > 55 else 0.)
        sections.append((-d-pad, r+.68*k, -x, -y))
    support(obj, sections)


def ripples(g, u, v, d, number, table):
    """Two shearing layers travel aft on the native gas.fan clock. The
    slow pressure perturbation deflects the hot, faster stream within it.
    The streamline axes follow the two diagonals of the engine array.
    """
    def read(axial, lateral, phase):
        s = g.mul_add(axial, 1./TRANSIT_M, phase)
        t = g.mul_add(lateral, 1./SLOPE_SPAN, .5+phase)
        coord = g.node('CombineXYZ', s, t).outputs[0]
        sample = g.node('TexImage', coord)
        sample.image = table
        return g.node('SeparateXYZ', sample.outputs['Color']).outputs

    across = g.mul(g.add(u, v), math.sqrt(.5))
    along = g.mul(g.sub(u, v), math.sqrt(.5))
    slip = g.mul_add(g.clock, -.246, d)
    phase = .2173*number
    p, ribs, wrinkle = read(g.mul_add(along, 6.7, slip),
                           g.mul_add(along, -.115, across), phase)
    band = g.sub(p, .5)
    skew = g.mul_add(along, .186, g.mul_add(band, .32, across))
    fast = g.mul_add(g.clock, -.84, d)
    q, strands, _ = read(g.mul_add(band, 12., fast), skew, phase+.384)
    band = g.sub(g.mul_add(p, .72, g.mul(q, .28)), .5)
    film = g.sub(g.mul_add(strands, .44, g.mul(ribs, .56)), .5)
    # The two shearing fields alone average down over long paths through
    # a sheet. Let its entire thickness respond to the slower pressure
    # changes as well. Curve the compression back at the outer boundary.
    pulse = None
    if number != CENTER and b.SID == 'S1':
        lag = g.mul_add(g.r2(u, v), 3.7, slip)
        swell, wave, _ = read(lag, 0., phase+.125)
        pulse = g.sub(g.mul_add(wave, .6, g.mul(swell, .4)), .5)
    return band, film, g.sub(wrinkle, .5), pulse


def axis_pressure(g, d, q2, band):
    """The shielded fifth stream. The bright part is narrow, especially
    between the two outboards nearly on the line of sight. Loss of supply
    removes the hot shoulders before the last light on the axis.
    """
    # g.clock is native gas.fan distance and evaluates at frame zero to 0 m.
    time = g.mul_add(g.clock, 1./286., b.T(0)-b.CENTRE_OFF)
    elapsed = g.mul_add(d, -1./RELEASE_SPEED, time)
    lost = g.smooth(elapsed, 0., .50)
    lost.node.label = 'Radial cooling after centre cutoff'
    # Free expansion at the mouth, then confinement by the other jets.
    q = g.mul(q2, g.smooth(d, 1., 14., .46, 1.))
    q = g.mul(q, g.mul_add(lost, 1.72, 1.))
    # At the first confluence, the outboards squeeze the centre. Let
    # passing compressions vary that confinement farther down the wake.
    pinch = g.smooth(d, 3., 21.)
    width = g.smooth(band, -.194, .194, 2.28, 1.15)
    q = g.mul(q, g.mul_add(pinch, g.sub(width, 1.), 1.))
    spine = g.smooth(q, .006, .076, 1., 0.)
    mantle = g.smooth(q, .009, .291, 1., 0.)
    hot = g.mul_add(mantle, .127, g.mul(spine, .873))
    power = g.mul(hot, g.mul_add(lost, -.51, 1.))
    return hot, power, lost


def shutdown(g, d, cooler, index, field, colour):
    """Rarefaction reaches the lips first. By the time the last hot gas
    runs down, what remains is a tenuous rim narrowing onto the departing
    wake. Leave the original Thrust gate downstream of both components."""
    hot = g.mul(field, g.sub(1., cooler))
    colour = g.tint(cooler, colour, (.56, .775, 1., 1.))
    # One continuous contracting flow. Use only the outermost of the four
    # outboard hulls for this common component to avoid sampling it 4x.
    if index != 0:
        return hot, colour
    # Same axial trajectory as shared.set_thin_plume's Wake. No dependency
    # on FAN socket names and no writes to another package.
    gap = g.keys('Receding wake (m)', [(f, 107.*b.s._ease((t-b.OUTER_OFF)/.5))
                                       for f, t in b.samples()])
    # These are local mouth coordinates. Use common station coordinates
    # to describe the near-annular remnant of the four expanding streams.
    x, y = b.F1_XY[index]
    a = g.add(g.x, x)
    c = g.add(g.y, y)
    tail = g.sub(d, gap)
    # Blend onto the expanding rim of the shared wake, allowing for
    # its transverse contraction. Follow the last long streaks aft.
    # The last thin sheet keeps diverging while the leading end closes
    # down. Avoid an implausible constant-section tube ahead of the wake.
    neck = g.mul_add(gap, -.031, 6.73)
    flare = g.smooth(d, 2., 64., .083, .164)
    rim = g.mul_add(d, flare, neck)
    rim = g.add(rim, g.product(g.smooth(tail, -7., 15.), g.add(tail, 7.), .109))
    u, v = g.ratio(a, rim), g.ratio(c, rim)
    travel = g.sub(d, g.clock)
    waviness = g.noise(g.mul(u, 2.31), g.mul(v, 2.31),
                       g.mul(travel, .038), FLOW_SEED+17, 2.5)
    streak = g.noise(g.mul(g.add(u, v), 5.58), g.mul(g.sub(u, v), 2.78),
                     g.mul(travel, .037), FLOW_SEED+19, 2.8)
    r = g.math('SQRT', g.r2(a, c))
    warp = g.mul_add(streak, .23, waviness)
    q = g.ratio(r, g.mul(rim, g.mul_add(warp, .74, 1.)))
    roll = g.product(g.smooth(q, .34, .79, .04, 1.), g.smooth(q, .79, 1.31, 1., 0.))
    base_fade = g.smooth(d, 0., 15., 0., 1.)
    recede = g.smooth(tail, -4., 22., 1., 0.)
    cusp = g.smooth(g.math('ABSOLUTE', g.mul_add(waviness, 14., g.add(tail, 3.5))),
                    .5, 23., 1.56, 1.)
    ends = g.smooth(d, 65., 88., 1., 0.)
    cold = g.product(cooler, roll, base_fade, recede, ends, cusp,
                     g.smooth(warp, -.19, .19, .22, 1.80),
                     g.smooth(streak, -.17, .17, .44, 1.56), g.ratio(.226, rim))
    return g.add(hot, cold), colour


def jet(obj, number, table):
    """Reprofile each supplied gas.fan from its actual F-1 mouth."""
    i = number - 1
    fixed = number == CENTER
    jet_support(obj, number)
    x, y = b.F1_XY[i]
    r0 = b.F1_D/2
    radius = math.hypot(x, y) or 1.
    dx, dy = x/radius, y/radius
    reach = REACH_M[i]
    g = Field(obj, JET_GAIN[i] * REL_PRESSURE[i])
    obj.visible_glossy = True
    obj.visible_diffuse = True
    d = g.math('MAXIMUM', 0., g.mul(g.z, -1.))
    opening = g.keys('Expansion slope',
                     [(b.frame_at(t), math.tan(math.radians(a))) for t, a in EXPANSION])
    rise = g.mul(opening, d)
    if b.SID == 'S2' and not fixed:
        cooler = g.keys('Pressure release', [(f, b.s._ease((t-b.OUTER_OFF)/.294))
                                            for f, t in b.samples()])
        rise = g.mul(rise, g.mul_add(cooler, -.81, 1.))
    # The first few diameters open rapidly. Then contact pressure from
    # adjoining jets bends the streamlines, with freer expansion outboard.
    # The fifth stream is shielded on four sides and spreads more slowly.
    if fixed:
        spread = g.smooth(d, 9., 67., .82, .405)
        bend = 0.
    else:
        spread = g.smooth(d, 2., 26., .841, .594)
        thin = g.keys('Thin air', [(b.frame_at(b.CENTRE_OFF+.6), 0.), (b.frame_at(160.), 1.)])
        bend = g.smooth(d, 1., 19., .34, .605)
        bend = g.mul(bend, g.smooth(d, 16., 49., 1., .838))
        # As the central pressure falls the four jets have a little more
        # room to expand inboard. Their outer surfaces still merge into FAN.
        bend = g.mul(bend, g.mul_add(thin, -.42, 1.))
    w = g.mul_add(rise, spread, r0)
    across = g.mul(rise, bend)
    u = g.ratio(g.mul_add(across, -dx, g.x), w)
    v = g.ratio(g.mul_add(across, -dy, g.y), w)
    band, film, fold, pulse = ripples(g, u, v, d, number, table)
    # Bright pressure lanes inside a broader, much thinner sheath.
    shear = g.mul_add(fold, .34, g.mul_add(film, .3, band))
    bounds = (1.19, .77) if fixed else (1.46, .62)
    radius_sq = g.r2(u, v)
    q2 = g.mul(radius_sq, g.smooth(shear, -.225, .225, *bounds))
    body = g.smooth(q2, 0., 1.02, 1., 0.)
    if fixed:
        hot, core, lost = axis_pressure(g, d, q2, band)
        field = g.mul_add(body, g.mul_add(lost, -.028, .038), core)
    else:
        # Each stream is free to expand radially. In the tangential
        # direction two neighbours confine it to a denser sheet.
        side = g.mul_add(u, -dy, g.mul(v, dx))
        # Shear displaces the compressed sheet inside its smooth envelope.
        # Keep that displacement small at the nozzle. Eddies take several
        # metres to develop, and the jet must stay attached to its own lip.
        mix = g.smooth(d, 1.45, 14.)
        # A parcel with excess pressure fans further into the mixing
        # layer. Its denser edge shifts across the stream, then broadens
        # as the next parcel catches it. Keep both layers tied to flow.
        drag = g.mul_add(film, .36, band)
        if pulse is not None:
            drag = g.mul_add(pulse, .79, drag)
        slip = g.mul(mix, g.mul_add(thin, -.44, 1.05))
        side = g.mul_add(slip, drag, side)
        squeeze = g.smooth(d, .5, 10., 0., g.mul_add(thin, -6.2, 10.))
        squeeze = g.mul(squeeze, g.smooth(shear, -.21, .21, 1.74, .54))
        sheet = g.mul_add(squeeze, g.mul(side, side), q2)
        # A narrow pressure maximum with a much softer, feathered skirt.
        # Avoid a constant-width bright stripe where two jets overlap.
        hot = g.add(g.smooth(sheet, .012, .267, .735, 0.),
                    g.smooth(sheet, .018, .774, .265, 0.))
        field = g.mul_add(body, g.mul_add(thin, .111, .134),
                          g.mul(g.mul_add(thin, -.37, 1.46), hot))
        if pulse is not None:
            contrast = g.smooth(pulse, -.196, .196, -.61, .43)
            field = g.mul(field, g.mul_add(contrast, mix, 1.))
    # Warm gas is already visible directly on leaving the exit plane. Fade
    # to a darker perimeter in the thin exhaust film along the nozzle wall.
    # This is especially important when looking through a near jet at #5.
    inlet = g.smooth(radius_sq, .073, .863, 1., 0.)
    inlet = g.product(inlet, g.smooth(d, 0., .115), g.smooth(d, .26, 2.43, 1., 0.))
    inlet = g.mul(inlet, .208 if fixed else .552)
    # The brighter interior develops over a slightly different distance
    # at each lip, but stays on the same axis as the emitting aperture.
    start = g.mul_add(film, .95, g.mul_add(q2, 1.64, .31 if not fixed else .12))
    onset = g.smooth(g.sub(d, start), 0., MIX_M[i])
    onset = g.mul(onset, g.smooth(d, 0., .32))
    fade = g.smooth(d, 0., reach, 1., 0.)
    fade = g.math('POWER', fade, 1.7 if fixed else 2.10)
    undulation = g.smooth(band, -.22, .22, .65, 1.35)
    pressure = g.mul(undulation, g.smooth(film, -.18, .18, .24, 1.76))
    # The outer layers change more than the steady interior.
    fringe = g.mul_add(hot, -.60 if fixed else -.10, 1.)
    ripple = g.product(g.smooth(d, 1., 11. if fixed else 8.), fringe)
    turbulent = g.mul(pressure, g.smooth(fold, -.225, .225, .50, 1.50))
    flow = g.mul_add(ripple, g.sub(turbulent, 1.), 1.)
    # Radiance per metre falls with jet width, leaving the integrated hot
    # strip very bright near the throat and translucent at the shoulders.
    burning = g.mul_add(g.product(field, fade, flow), onset, inlet)
    power = g.ratio(burning, w)
    if b.SID == 'S1' and not fixed:
        r = g.math('SQRT', g.r2(g.add(g.x, x), g.add(g.y, y)))
        # Entrained product outside the expanding bell rapidly loses
        # its heat. Keep the hottest filaments within the moving shoulders.
        outer = g.math('MINIMUM', g.mul_add(d, RIM_SLOPE, RIM_BASE),
                       g.mul_add(rise, .795, 10.67))
        margin = g.sub(outer, r)
        tangle = g.smooth(shear, -.21, .21, 9.8, 6.3)
        power = g.mul(power, g.smooth(margin, .35, tangle))
    shoulder = (1., .30, .16, 1.) if number in WARM_SHOULDERS else (1., .46, .34, 1.)
    cool = (.715, .845, 1., 1.)
    # The thinnest gas loses its colour first at the free edge.
    dilution = g.smooth(q2, .042, .565, 1., .44)
    edge = g.tint(g.smooth(d, 2., g.mul(dilution, reach*.50)), shoulder, cool)
    white = (1., .946, .856, 1.) if fixed else (1., .795, .669, 1.)
    colour = g.tint(g.mul(hot, fade), edge, white)
    colour = g.tint(g.smooth(d, .28, MIX_M[i]+1., .84, 0.),
                    colour, (1., .368, .156, 1.))
    if fixed:
        colour = g.tint(lost, colour, (1., .54, .362, 1.))
    else:
        # At lower ambient pressure the outer mixing layer fades into the
        # large transparent bell. A warmer, denser stream survives briefly
        # on the inboard shoulder of each jet.
        up = g.mul(thin, g.smooth(d, .75, 23.))
        power = g.mul(power, g.mul_add(up, -.875, 1.))
        inner = g.smooth(g.mul_add(u, dx, g.mul(v, dy)), -.27, .48, 1., 0.)
        shoulder = g.product(inner, thin, fade)
        power = g.mul(power, g.mul_add(shoulder, .72, 1.))
        colour = g.tint(up, colour, cool)
        colour = g.tint(shoulder, colour, (1., .396, .265, 1.))
    if b.SID == 'S2':
        if fixed:
            # No centre burn during this entire take.
            obj.visible_glossy = obj.visible_diffuse = obj.visible_camera = False
        else:
            power, colour = shutdown(g, d, cooler, i, power, colour)
    g.finish(power, colour)


def returning_heat(obj):
    """One connected envelope. Keep the shared animated Z origin and scale.
    h = 0 at the engine plane, h = 1 at the measured forward flow boundary.
    The low end straddles the exit while the hot flow turns."""
    support(obj, [(1.05, 1., 0, 0), (-1.42, 1., 0, 0)])
    obj.visible_glossy = True
    obj.visible_diffuse = True
    g = Field(obj, HEAT_GAIN)
    h = g.mul_add(g.z, .62, .38)
    # Recover true transverse metres independently of the keyed reach.
    def length(axis):
        v = g.node('VectorTransform', axis)
        v.vector_type = 'VECTOR'
        v.convert_from, v.convert_to = 'OBJECT', 'WORLD'
        scale = g.node('VectorMath', v.outputs[0])
        scale.operation = 'LENGTH'
        return scale.outputs['Value']
    radius = length((1., 0., 0.))
    height = g.mul(length((0., 0., 1.)), 1./.62)
    x, y, z = g.mul(g.x, radius), g.mul(g.y, radius), g.mul(h, height)
    r = g.math('SQRT', g.r2(x, y))
    # Breathing at the flow boundary, with faster, narrower eddies below.
    clock = g.keys('Return travel', [(f, (t-b.T0)*1.32) for f, t in b.samples()])
    flutter = g.noise(g.mul(x, .182), g.mul(y, .182), g.sub(g.mul(z, .128), clock),
                      FLOW_SEED, 2.75)
    skim = g.noise(g.mul_add(g.add(x, y), .65, g.mul(flutter, 1.53)),
                   g.mul(g.sub(x, y), .407),
                   g.sub(g.mul(z, .249), g.mul(clock, 1.46)), FLOW_SEED+27, 2.5)
    # Three broad undulations of the tenuous forward edge.
    a = g.math('ARCTAN2', y, x)
    rim = g.math('COSINE', g.mul_add(a, 3., g.mul_add(flutter, 2.61, .37)))
    front = g.mul_add(flutter, .64, g.mul_add(rim, .078, h))
    axial = g.product(g.smooth(h, -.49, -.04), g.smooth(front, .062, 1.06, 1., 0.))
    # The brightest band entrains gas along the shrouds. Keep a soft margin
    # just over the fairing, fading to a thin skim over the tank.
    # The actual cowls taper from r7.06 at Z4.1 to r5.04 at Z12.09.
    # Keep the layer on that slope even while the pressure boundary moves.
    turn = g.smooth(z, 1.66, 13.22, 7.12, 5.11)
    skin = g.sub(r, g.mul_add(flutter, 4.1, g.mul_add(skim, 3.17, turn)))
    edge = g.math('POWER', g.smooth(skin, -2.61, 3.76, 1., 0.), 1.68)
    inner = g.smooth(r, 2.91, 5.96, .074, 1.)
    # Gas following the slope of each skirt catches at the base of the
    # fin and sweeps up both sides. Localise this near the metal.
    shroud = g.sub(r, g.mul_add(flutter, 1.69, g.mul_add(skim, .99, turn)))
    layer = g.smooth(g.math('ABSOLUTE', shroud), .22, 2.27, 1., 0.)
    layer = g.product(layer, g.smooth(z, 1., 5.3), g.smooth(h, .74, .94, 1., 0.))
    edge = g.mul_add(layer, .594, edge)
    # Within a bell radius of an engine the return has been displaced.
    # Near the trailing edge of a shroud it turns out around the gimbal
    # seal, leaving more of the metal in silhouette against the stream.
    ax, ay = g.math('ABSOLUTE', x), g.math('ABSOLUTE', y)
    ox, oy = b.F1_XY[0]
    dist2 = g.r2(g.sub(ax, ox), g.sub(ay, oy))
    recess = g.smooth(dist2, 3.58, 19.5, 1., 0.)
    recess = g.product(recess, g.smooth(z, -5., -1.17), g.smooth(z, 3.6, 5.8, .94, 0.))
    # Most gas at the lip is carried aft. The returning flow builds in
    # the lee of the fairings, leaving the thin metal at the exits clear.
    edge = g.product(edge, g.sub(1., recess), g.smooth(z, -1.2, 4.8, .39, 1.))
    # Soft, unequal shadow valleys along the four diagonal fin planes.
    line = g.math('ABSOLUTE', g.sub(ax, ay))
    shadow = g.product(g.smooth(line, .27, 3.28, 1., 0.), g.smooth(r, 4.7, 6.1),
                       g.smooth(z, 6.55, 13., 1., .21),
                       g.mul_add(x, .018, g.mul_add(y, -.023, .66)))
    var = g.smooth(g.mul_add(skim, .94, flutter), -.219, .214, .347, 1.86)
    # A last soft optical fade inside both extremes of the keyed support.
    guard = g.mul(g.smooth(h, .835, 1., 1., 0.), g.smooth(g.r2(g.x, g.y), .74, .98, 1., 0.))
    veil = g.product(axial, inner, edge, g.sub(1., shadow), var, guard)
    # A pair of unequal warm sectors return in the reflective insulation
    # under the A and C fairings. The optically thin leading edge is cooler.
    sector = g.smooth(g.mul(x, y), -4., 13.)
    turn_light = g.mul_add(g.mul(sector, g.mul_add(y, .041, .72)), .52, .65)
    tint = g.product(axial, turn_light, g.mul_add(edge, .55, .39))
    colour = g.tint(tint, (1., .287, .163, 1.), (1., .496, .249, 1.))
    if b.SID == 'S2':
        # With diminishing pressure the gas cools quickly. Hold a tiny
        # emissive margin through the last part of the keyed 0.5 s tail.
        residual = g.keys('Cooling fraction', [(f, 1.-.79*b.s._ease((t-b.OUTER_OFF)/.43))
                                             for f, t in b.samples()])
        veil = g.mul(veil, residual)
    g.finish(veil, colour)


def build():
    p = b.fx('Plume')
    if p is None:
        return
    table = flow_table()
    for number in range(1, ENGINE_COUNT+1):
        jet(p['Source'+str(number)], number, table)
    returning_heat(p['Bloom'])
