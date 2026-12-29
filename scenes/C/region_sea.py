"""The Atlantic below Flight 376. One spherical cap on the shared air rig.

The mesh is in metres. Material lengths are in km in the C323 frame.
Texture coordinates follow the disc. The air column and the reflection
angle are evaluated from the aircraft, including through transparent ice.
The two linear data maps are generated here and packed into the scene.
Only the four phase translations are keyed beyond the shared air motion.
"""
import math

import bpy
import numpy as np

import base


RADIUS_M = 385_000.
AZIMUTHS = 288
RINGS = 136
SEED = 376
TRADE_FROM = 30.  # Gando report at 10 UT, assumed to persist offshore
HAZE_TAPS = (0., .065, .145)  # fractions of the sightline from sea to jet

# Each row is one feature. The sizes of these tables give their counts.
# Longitudinal and transverse scales in km, orientation CCW from east.
SLATE_SCALES = (
    (14., 8.7, 82. - TRADE_FROM),
    (2.81, 1.80, 21. - TRADE_FROM),
    (.559, .338, 67. - TRADE_FROM),
)
# Centre east and north in km, then long and short radii and orientation.
CURRENTS = ((13., -9., 17., 6., 42.), (50., -14., 37., 10., 68.))
BLUE_BREAKS = (
    (9.4, -8.3, 9., 4.8, -26.),      # the probe in S3
    (46., -20., 32., 14., -33.),     # between the banks in S1, S2
    (12.5, 10.4, 11., 6., -9.),     # NE beyond the crown in S4
)
FETCH = ((23., -6., 14., 3.4, 53.), (68., -18., 31., 11., 67.))
COUNTERFLOW = (34., -8.5, 13., .96, -13.)
GLINTS = ((13., 1.4, 12., 3.3, -32.), (35.2, -10.4, 19.6, 9.7, -49.))
RIBS = (
    (11., -4.6, 6.7, .73, -29.), (13., -3.8, 5.6, .52, -26.),
    (32., -12.5, 10.7, .87, -31.), (37., -13.2, 7., 1.1, -24.),
)
# The second coordinate for casters is shelf phase in km. They are
# reconstructed at ice height, before projection away from the Sun.
BANKS = (
    (21.5, 5.98, 14.2, 4.05, -49.),
    (39., -10.65, 20.3, 6.1, -18.),
    (67., 13.77, 27.1, 9.3, -43.),
)
REMNANTS = ((11.25, -2.19, 4.10, 2.18, -15.), (56., -37., 17., 7.8, -8.))

# Scene linear. The body of the water sees actual light. Only the slant
# column has a colour of its own, fading out into the current world.
SLATE = ((.008, .025, .081, 1.), (.030, .083, .146, 1.))
AIR_WEST = (.062, .146, .311, 1.)
AIR_EAST = (.197, .293, .414, 1.)
AIR_RIM = (.47, .592, .719, 1.)
AIR_NEAR = .078
CLEAR_COLUMN = .885
SHEEN = .731
HAZE_VARIATION = .122


def _cap(collection):
    """One continuous fan with finer spacing under the aircraft."""
    lo, hi = base.AIR_BOX['SEA']
    radius = min(RADIUS_M, hi[0], hi[1], -lo[0], -lo[1])
    assert radius > base.HORIZON_M
    assert lo[2] < base.SEA_Z + base.sag(radius, 0) < base.SEA_Z < hi[2]
    angles = (i * math.tau / AZIMUTHS for i in range(AZIMUTHS))
    directions = [(math.cos(t), math.sin(t)) for t in angles]
    verts, faces = [(0., 0., 0.)], []
    for j in range(RINGS):
        r = radius * ((j + 1) / RINGS)**1.43
        start = len(verts)
        for i, (u, v) in enumerate(directions):
            x, y = u * r, v * r
            verts.append((x, y, base.sag(x, y)))
            a, b = start + i, start + (i + 1) % AZIMUTHS
            faces.append((0, a, b) if not j else (a - AZIMUTHS, a, b, b - AZIMUTHS))
    me = bpy.data.meshes.new('SEA_SphericalCap')
    me.from_pydata(verts, [], faces, shade_flat=False)
    me.update()
    ob = bpy.data.objects.new('SEA_Atlantic', me)
    collection.objects.link(ob)
    ob.parent = base.air()
    ob.location.z = base.SEA_Z
    ob['SEA_Earth_radius_m'] = base.EARTH_R
    return ob


class _Graph:
    """The named nodes are controls for the lighting and surface passes."""

    def __init__(self):
        m = bpy.data.materials.new('SEA_EMIT_Atlantic and lower air')
        m.use_nodes = True
        m.diffuse_color = (.021, .065, .13, 1.)
        m.cycles.emission_sampling = 'NONE'
        self.mat, self.t = m, m.node_tree
        self.t.nodes.clear()

    def plug(self, n, i, v):
        if hasattr(v, 'node'):
            self.t.links.new(v, n.inputs[i])
        elif v is not None:
            n.inputs[i].default_value = v

    def node(self, kind, *args, tag='', **attrs):
        n = self.t.nodes.new('ShaderNode' + kind)
        for k, v in attrs.items():
            setattr(n, k, v)
        for i, v in enumerate(args):
            self.plug(n, i, v)
        n.name = 'SEA_' + (tag or n.name)
        n.label = tag
        return n

    def layout(self, output):
        # Longest path to the output sets the column of each shared node.
        cols, todo = {}, [(output, 0)]
        while todo:
            n, depth = todo.pop()
            if cols.get(n, -1) >= depth:
                continue
            cols[n] = depth
            todo.extend((l.from_node, depth + 1) for i in n.inputs for l in i.links)
        heights = {}
        for n, x in cols.items():
            n.location = (-250 * x, -heights.get(x, 0))
            n.width = 196
            n.hide = not n.label and n.type in {'MATH', 'VECT_MATH', 'MAP_RANGE', 'MAPPING'}
            height = 93 if n.hide else 240 + 31 * len(n.inputs)
            heights[x] = heights.get(x, 0) + height

    def math(self, op, *args):
        return self.node('Math', *args, operation=op).outputs[0]

    def add(self, x, y):
        return self.math('ADD', x, y)

    def mul(self, x, y):
        return self.math('MULTIPLY', x, y)

    def mad(self, x, scale, bias):
        return self.math('MULTIPLY_ADD', x, scale, bias)

    def lerp(self, t, a, b):
        return self.mad(t, self.math('SUBTRACT', b, a), a)

    def vec(self, op, *args):
        n = self.node('VectorMath', *args, operation=op)
        return n.outputs[1 if op in ('LENGTH', 'DOT_PRODUCT') else 0]

    def ramp(self, x, a, b, lo=0., hi=1., tag=''):
        return self.node('MapRange', x, a, b, lo, hi, tag=tag,
                         interpolation_type='SMOOTHSTEP', clamp=True).outputs[0]

    def mix(self, x, a, b, tag):
        return self.node('MixRGB', x, a, b, tag=tag).outputs[0]

    def veil(self, x, a, tint, tag):
        return self.node('MixRGB', x, a, (*tint, 1.), blend_type='MULTIPLY',
                         tag=tag).outputs[0]

    def axes(self, xy, span, x=0., y=0.):
        a, b, angle = span
        return self.node('Mapping', xy, (x, y, 0.), (0., 0., math.radians(angle)),
                         (a, b, 1.), vector_type='TEXTURE').outputs[0]

    def noise(self, p, scale, detail, rough, tag, color=False):
        n = self.node('TexNoise', p, tag=tag, noise_dimensions='2D')
        self.plug(n, 'Scale', scale)
        self.plug(n, 'Detail', detail)
        self.plug(n, 'Roughness', rough)
        return n.outputs['Color' if color else 'Fac']

    def warp(self, xy, size, amount, tag, rough=.50):
        n = self.noise(xy, 1 / size, 3., rough, tag, True)
        v = self.vec('SUBTRACT', n, (.5, .5, .5))
        return self.vec('ADD', xy, self.vec('MULTIPLY', v, (*amount, 0.)))

    def patches(self, p, specs, tag, core=.21):
        combined = None
        for i, (x, y, a, b, turn) in enumerate(specs):
            radius = self.vec('LENGTH', self.axes(p, (a, b, turn), x, y))
            v = self.ramp(radius, core, 1.15, 1., 0., '%s %d' % (tag, i + 1))
            combined = v if combined is None else self.math('MAXIMUM', combined, v)
        return combined


def _casters(specs):
    """Recover the northing at a given phase of the common shelf."""
    for x, phase, a, b, angle in specs:
        y = 0.
        for _ in range(5):
            y += phase - base.shelf_phase(x * 1000., y * 1000.) * .001
        yield x, y, a, b, angle


def _packed(name, buf):
    """Keep generated fields with the scene and independent of disk caches."""
    h, w = buf.shape[:2]
    im = bpy.data.images.new('SEA_' + name, width=w, height=h, alpha=False,
                             float_buffer=False, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(buf.ravel())
    im.update()
    im.pack()
    return im


# Project the thin heads and the two outflows visible from the chase.
# East, north, height relative to the aircraft, along and across the bank
# in km, bearing from north, peak optical depth. BANK's broad placements
# only. No dependence on the presence of another builder's objects.
PROJECTIONS = (
    (11.95, .43, -.59, 5.1, .72, 17., .77),
    (11.62, -11.98, -.64, 5.98, .85, 42., 1.00),
    (30.85, -9.37, -1.34, 9.68, 1.08, 26., 1.37),
    (30.7, -33.75, -.92, 12.25, 1.64, 34., .93),
    (45.9, -12.11, -1.61, 13.06, 1.89, 7., 1.01),
)
FIELD_ORIGIN = (-2., -46.)
FIELD_SIZE = (51.2, 64.)

# Wind shelter and exposed water. Arced boundaries form islands of
# smoother sea and a few short-lived convergence lines. Dimensions in km,
# angle counter-clockwise from east, signed bend, strength.
SLICKS = (
    (9.5,-8.4, 5.4,2.51, -27., .25, .82),
    (12.2,10.1, 4.8,1.4, 49., -.44, .56),
    (19.,-3.2, 8.1,1.92, 51., -.17, .87),
    (33.,-6.7, 6.8,2.19, 9., .49, .83),
    (28.,-25.1, 11.5,3.7, 72., .29, .97),
    (15.4,-15.6, 4.54,1.7, -17., .46, .81),
    (7.3,-2.3, 2.72,.58, 22., -.84, .68),
)
# Stronger trades over the fetch. Leave calm lanes between them.
STREETS = (
    (5.7,-5.2, 3.1,.94, 62., .22, .78),
    (11.9,-3.4, 5.,1.7, 58., -.67, .89),
    (11.1,12., 3.4,1.25, 39., .3, .52),
    (14.2,-11.9, 9.9,2.6, 67., -.43, .76),
    (16.1,2.7, 8.4,2.34, 37., .45, .80),
    (23.2,-15.6, 9.8,2.1, 65., -.38, .87),
    (20.7,-21.5, 6.6,1.85, 52., .56, .98),
    (25.8,-3.7, 10.7,3.92, 73., .48, .78),
    (37.,-16.1, 12.3,4.3, 33., -.72, .93),
    (40.,-25., 5.5,1.51, 62., .37, .83),
)


def _streets(mask, specs, step):
    """A few large, curved regions in the trade wind. Fine shear in shader."""
    x0, y0 = FIELD_ORIGIN
    h, w = mask.shape
    mask[:] = 0.
    for x, y, a, b, angle, bow, weight in specs:
        u, v = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        margin = 1.64*a
        x1, x2 = max(0,int((x-x0-margin)/step)), min(w,int((x-x0+margin)/step)+1)
        y1, y2 = max(0,int((y-y0-margin)/step)), min(h,int((y-y0+margin)/step)+1)
        xx = x0 + (np.arange(x1,x2,dtype='f')[None,:]+.5)*step-x
        yy = y0 + (np.arange(y1,y2,dtype='f')[:,None]+.5)*step-y
        t = (xx*u+yy*v)/a
        k = (yy*u-xx*v)/b + t*t*bow + .32*np.sin(3.3*t+angle)
        d = t*t + k*k*(1.+.31*np.sin(9.*t))
        region = mask[y1:y2,x1:x2]
        np.maximum(region, weight*np.clip((1.42-d)*.91,0.,1.)**1.53, out=region)


def _footprints():
    """Integrate piles of overlapping ice over finite solar penumbrae.

    A long torn penumbra, broken cores and a detached trailing fringe.
    The depth is continuous even for the smallest knots. The Sun alone
    gives a blur of about 100 m at this distance from the casting ice.
    """
    rng = np.random.default_rng(7376)
    step = .04
    x0, y0 = FIELD_ORIGIN
    w, h = (round(r/step) for r in FIELD_SIZE)
    depth = np.zeros((h, w), 'f')
    sx, sy, sz = base.SUN_VECTOR
    for east, north, dz, a, b, bearing, tau in PROJECTIONS:
        r = math.radians(bearing)
        dx, dy = math.sin(r), math.cos(r)
        u = east - (.001*base.ICE_TOP+dz)*sx/sz
        v = north - (.001*base.ICE_TOP+dz)*sy/sz
        # Break the parent ridge into unequally spaced, ragged groups.
        for _ in range(round(4+a*.61)):
            along = rng.uniform(-.94, .94)
            across = rng.normal()*.46 + .28*math.sin(6.*along)
            area = rng.uniform(.42, 1.35) * (1.-.52*abs(along))
            for j in range(17):
                torn = j > 2
                t = along*a + b*rng.normal()*(1.1 if torn else .5)
                e = b*(across + rng.normal()*(.67 if torn else .33))
                x, y = u+dx*t+dy*e, v+dy*t-dx*e
                syx = (.11 if torn else .49)*b*area*rng.uniform(.55, 1.56)
                syx = math.hypot(.066, syx)
                sxx = syx*rng.uniform(1.11, 2.49)
                theta = r+rng.normal()*.44
                c, d = math.cos(theta), math.sin(theta)
                amp = rng.uniform(.33,.81)*tau*area
                margin = sxx*3.5
                xmin = max(0, int((x-margin-x0)/step))
                xmax = min(w, int((x+margin-x0)/step)+1)
                ymin = max(0, int((y-margin-y0)/step))
                ymax = min(h, int((y+margin-y0)/step)+1)
                xx = x0 + step*(np.arange(xmin,xmax,dtype='f')[None,:]+.5) - x
                yy = y0 + step*(np.arange(ymin,ymax,dtype='f')[:,None]+.5) - y
                rr = ((xx*d+yy*c)/sxx)**2 + ((xx*c-yy*d)/syx)**2
                depth[ymin:ymax,xmin:xmax] += amp*np.exp(-.5*rr)
    buf = np.ones((h, w, 4), 'f')
    buf[:,:,0] = 1.-np.exp(-depth)
    _streets(buf[:,:,1], SLICKS, step)
    _streets(buf[:,:,2], STREETS, step)
    # Lose the last wisps well inside the edges of the sampled field.
    for side in (buf,buf[::-1],buf.transpose(1,0,2),buf.transpose(1,0,2)[::-1]):
        side[:32,:,:3] *= np.linspace(0.,1.,32,dtype='f')[:,None,None]
    return _packed('Cloud shadows, slicks and gusts', buf)


def _shadow(g, xy, field, offset):
    """Look up the sun ray to the banks, then dissolve the penumbra."""
    sx, sy, sz = base.SUN_VECTOR
    h = base.ICE_TOP * .001
    broad = g.vec('ADD', xy, (h * sx / sz, h * sy / sz, 0.))
    # Broad folds move the banks. Finer billows cut through them in
    # lines of differing lengths along the shelf. The edges soften
    # over hundreds of metres before the camera adds perspective.
    folded = g.warp(broad, 10.8, (15., 12.), 'Sheared shelf', .47)
    q = g.warp(folded, 3.1, (2.82, 3.14), 'Scalloped edges', .48)
    banks = g.patches(q, _casters(BANKS), 'High ice', .19)
    remnants = g.patches(q, _casters(REMNANTS), 'Remnant', .09)
    cover = g.math('MAXIMUM', banks, remnants)
    # Keep the smallest shapes out of the warp, so they cannot pinch
    # into pinstripes or acquire a sharp crease on the ocean.
    # Sunlit lanes run between long wisps, narrower still at the edge
    # of a thick patch. Keep wavelengths above the ~100 m penumbra.
    p = g.axes(broad, (5.7, 1.72, -33.))
    filaments = g.noise(p, 1., 2.85, .59, 'Holes along the shelf')
    p = g.axes(broad, (.75, .43, -3.))
    tufts = g.noise(p, 1., 1.4, .52, 'Broken penumbra')
    p = g.axes(broad, (5.4, 2.26, 7.))
    holes = g.noise(p, 1., 2.4, .53, 'Shafts through the ice')
    p = g.axes(broad, (1.15, .31, -11.))
    feather = g.noise(p, 1., .95, .48, 'Ice streamers')
    # The broken western edge of the ice is much less opaque. It
    # casts a washed-out shadow with little fine structure left.
    x = g.vec('DOT_PRODUCT', xy, (1., 0., 0.))
    edge = g.ramp(x, 12., 29., .12, 1., 'Offshore edge')
    coarse = g.mad(filaments, .49, g.mul(holes, .72))
    fine = g.mad(tufts, .40, g.mul(feather, .27))
    density = g.add(coarse, g.mad(edge, g.add(fine, -.335), .335))
    depth = g.mad(cover, .223, g.mad(remnants, .033, density))
    body = g.ramp(depth, 1.083, 1.295, tag='Dark underside')
    faint = g.ramp(depth, .896, 1.197, tag='Falling veil')
    fringe = g.ramp(cover, .02, .53)
    # The broken northern tip of the shelf thins out toward the
    # northeast opening beyond the cockpit.
    north = g.vec('DOT_PRODUCT', xy, (0., 1., 0.))
    taper = g.ramp(north, 2.7, 6.9, 1., .08, 'Northeast opening')
    strength = g.mul(g.mad(edge, .43, .57), taper)
    soft = g.mul(g.mul(fringe, strength), g.mad(body, .20, g.mul(faint, .31)))
    # The five denser returns retain their shape inside the broad shade.
    target = g.warp(xy, 2.5, (1.21, 1.43), 'Fraying of the shadow', .54)
    uv = g.axes(target, (*FIELD_SIZE, 0.), *FIELD_ORIGIN)
    sample = g.node('TexImage', uv, image=field, extension='CLIP',
                    interpolation='Linear', tag='Projected cloud shade').outputs['Color']
    cast = g.node('SeparateXYZ', sample).outputs[0]
    knots = g.mul(cast, g.ramp(density, .793, 1.174, .44, .83))
    shade = g.mad(knots, g.mad(soft, -.92, 1.), soft)

    # In the trade inversion the shadow column leans towards the Sun.
    # Project three samples of the sightline back down onto the sea,
    # with denser air at the foot. Keep the diffuse shade in the sum.
    du = g.vec('ADD', offset, (h*sx/sz, h*sy/sz, 0.))
    air = g.mul(shade, .44)
    for i, (t, weight) in enumerate(((.022, .22), (.058, .18), (.106, .16))):
        delta = g.vec('MULTIPLY', du, (t/FIELD_SIZE[0], t/FIELD_SIZE[1], 0.))
        point = g.vec('SUBTRACT', uv, delta)
        sample = g.node('TexImage', point, image=field, extension='CLIP',
                        interpolation='Linear', tag='Shadow in air %d' % (i+1))
        mask = g.node('SeparateXYZ', sample.outputs['Color']).outputs[0]
        air = g.mad(mask, weight, air)
    return shade, air


# Peak wavelengths in metres and bearings of origin. The last two are
# wind sea from the trades. North swell and a second longer set cross it.
TRAINS = (
    (184., -6., 'North swell'),
    (94., 24., 'Crossing crests'),
    (43., TRADE_FROM + 5., 'Wind sea'),
    (9.7, TRADE_FROM - 14., 'Chop'),
)
FREQUENCY = 93.62


def _spectrum():
    """Bake slopes and crest curvature of a band of deep-water waves.

    Use a random continuous spread of bearings and a tail of short waves.
    Each triplet is read with independent heading and wavelength below.
    Unlike a bump on the cap, these averaged slopes can fade well before
    their projection falls under a pixel and the solar return aliases.
    """
    size = 1024
    rng = np.random.default_rng(SEED)
    kx = np.fft.rfftfreq(size)[None,:] * (size / FREQUENCY)
    ky = np.fft.fftfreq(size)[:,None] * (size / FREQUENCY)
    k = np.maximum(.03, np.hypot(kx,ky))
    # An asymmetric peak in wave number space. Give the short waves
    # a wider directional spread, as in a locally forced wind sea.
    width = np.where(k<1., .19, .34)
    peak = np.exp(-.5*((k-1.)/width)**2)
    variance = peak + .21*k**-4 * np.exp(-1.4*k**-2)
    spread = np.clip(.22+.16*(k-.84), .19, .52)
    variance *= np.exp(-.5*(ky/(k*spread))**2)
    variance *= np.exp(-(k/2.83)**6)
    phase = np.fft.rfft2(rng.standard_normal((size,size), dtype='f'))
    band = phase*np.sqrt(variance)
    buf = np.ones((size,size,4), 'f')
    for i, weight in enumerate((1j*kx, 1j*ky, k**1.45)):
        a = np.fft.irfft2(band*weight)
        buf[:,:,i] = np.clip(.5 + .13*a/a.std(), 0., 1.)
    return _packed('Swell slopes and crest curvature', buf)


def _wave(g, im, pos, wave):
    """Move texture space by the phase speed on the continuous film clock."""
    length, origin, name = wave
    scale = .001*length*FREQUENCY
    theta = -90.-origin
    uv = g.axes(pos, (scale, scale, theta))
    mapping = uv.node
    mapping.name = 'SEA_' + name + ' phase'
    mapping.label = name + ' phase'
    velocity = .001*math.sqrt(9.81*length/math.tau)
    location = mapping.inputs['Location']
    a = math.radians(theta)
    for frame in (-48, 560):
        step = (frame-base.TOP_FRAME)*velocity/base.FPS
        location.default_value = (step*math.cos(a), step*math.sin(a), 0.)
        location.keyframe_insert('default_value', frame=frame, group='SEA_' + name)
    sample = g.node('TexImage', uv, tag=name, image=im, extension='REPEAT',
                    interpolation='Linear').outputs[0]
    # Unit variance in each channel. Allow for the smaller cross slope.
    u, v, crest = g.node('SeparateXYZ', sample).outputs
    side = g.mad(v, .29, u)
    return g.mad(side, 7.39, -.5*1.29*7.39), g.mad(crest, 1/.13, -.5/.13)


def _swell(g, xy, p, ribs, medium, short, distance, fresh, calm):
    """Resolve crest groups in the gusts, then merge them into the fetch."""
    im = _spectrum()
    # Each set refracts slightly differently across the broad currents.
    # Offsets are in ocean coordinates, with no camera-plane displacement.
    swept = g.warp(xy, 1.93, (.42, .52), 'Refraction by current', .39)
    (long, a), (cross, b), (wind, c), (rip, d) = [
        _wave(g, im, pos, wave) for pos, wave in zip((p, swept, p, swept), TRAINS)
    ]
    base.linear(g.t)
    base.flight_keys(g.t).name = 'SEA_Travelling crests'
    # In grazing views a pixel can cover a whole wavelength.
    near = g.ramp(distance, 14., 23., 1., 0., 'Chop limit')
    mid = g.ramp(distance, 23., 52., 1., 0., 'Wind sea limit')
    far = g.ramp(distance, 37., 79., 1., 0., 'Swell limit')
    gust = g.ramp(g.mad(medium, .39, g.mul(short, .61)), .392, .65,
                  .06, 1., 'Wind streets')
    gust = g.mad(fresh, g.mad(gust, -.43, .43), gust)
    gust = g.mul(gust, g.mad(calm, -.96, 1.))
    # In a wind shadow the longer sets stand out in relief. Gusts
    # pull up the short sea, aligning most of the glints with the trades.
    # Let a second swell dominate locally as it crosses the first.
    cut = g.ramp(medium, .34, .63, tag='Crossing sets')
    long = g.mul(long, g.mad(cut, -.83, 1.45))
    cross = g.mul(cross, g.mad(cut, .81, .53))
    wind = g.mul(wind, g.mad(gust, .96, .44))
    rip = g.mul(rip, g.mad(gust, .63, .66))
    # A narrower cone than the sky return. Chop turns these slivers
    # on and off. Farther away a pixel integrates the shorter lengths.
    bias = g.mad(cross, .38, g.mul(long, .34))
    tilted = g.mad(wind, .50, bias)
    slant = g.ramp(distance, 18., 45., .81, .19, 'Short facet limit')
    flash = g.ramp(g.mad(rip, slant, tilted), .14, 2.65, tag='Slivers on wind sea')
    # Tighten the solar lobe with a second, transverse slope. Only a
    # few of these already well-aimed facets turn the light to camera.
    across = g.mad(cross, -.72, g.mad(rip, .28, long))
    narrow = g.ramp(g.math('ABSOLUTE', across), .04, 1.26, 1., 0.)
    flash = g.mul(flash, g.mad(g.mul(flash, narrow), 2.14, .56))
    rip, wind = g.mul(rip, near), g.mul(wind, mid)
    # Axes overlap, do not add a white ridge at every intersection.
    sea = g.mad(long, .46, g.mul(cross, .57))
    wave = g.mad(wind, .59, g.mad(rip, .35, sea))
    flank = g.ramp(wave, -.28, 2.48, 0., 1., 'Sunward flanks')
    strength = g.mad(gust, .74, g.mad(ribs, .24, .26))
    angle = g.ramp(distance, 14., 26., .64, 1., 'Fresnel falloff')
    flanks = g.mul(flank, g.mul(strength, g.mul(far, angle)))
    # Crossings of unusually steep packets overturn in gusts. Breakers
    # change shape and die away as the four phases run through one another.
    peak = g.mad(a, .22, g.mul(b, .50))
    peak = g.mad(c, .78, peak)
    rarity = g.mad(gust, .77, g.mad(ribs, .23, -.42))
    peak = g.add(peak, rarity)
    # Bright lip just ahead of the crest. Leave a wider, fraying trace
    # in the positive slope behind it. The shortest waves split the lip.
    lip = g.mad(d, .36, g.mad(wind, -.27, peak))
    wake = g.mad(wind, .41, g.mad(d, -.16, peak))
    trail = g.ramp(wake, 1.85, 3.31, tag='Spent foam')
    tip = g.ramp(lip, 2.56, 3.5, tag='Breaking crests')
    foam = g.mad(trail, g.mad(tip, -.19, .19), tip)
    foam = g.mul(foam, g.mul(g.mad(gust, .89, .11), mid))
    foam = g.mul(foam, g.mul(angle, g.mad(calm, -.87, .96)))
    flecks = g.mul(flash, g.mul(strength, far))
    return flanks, foam, gust, flecks


def _fetch(g, xy, flows, distance, field):
    """Let the wind turn differently over each length of fetch."""
    p = g.warp(xy, 3.5, (.86, .67), 'Local wind shear', .42)
    large, medium, short = [
        g.noise(g.axes(p, span, SEED * .11, -SEED * .09), 1., detail, rough, label)
        for span, detail, rough, label in zip(
            SLATE_SCALES, (3., 3.2, 1.7), (.52, .58, .49),
            ('Current shear', 'Wind lanes', 'Catspaws'))
    ]
    gusts = g.patches(flows, FETCH, 'Freshening wind')
    wind = g.mad(large, .78, g.mul(medium, .22))
    wind = g.add(wind, g.mul(.073, gusts))
    ribs = g.patches(flows, RIBS, 'Dying rib')
    # Read the wind distribution at water level, independently of
    # the projection at ice height in the red channel.
    uv = g.axes(p, (*FIELD_SIZE, 0.), *FIELD_ORIGIN)
    sample = g.node('TexImage', uv, image=field, extension='CLIP',
                    interpolation='Linear', tag='Wind on water').outputs['Color']
    _, calm, fresh = g.node('SeparateXYZ', sample).outputs
    # Catspaws tear holes in the smoother water, strongest at the edges.
    rim = g.mul(calm, g.mad(calm, -1., 1.))
    calm = g.mad(rim, g.ramp(short, .33, .655, .24, -.69), calm)
    wind = g.mad(calm, -.078, g.mad(fresh, .051, wind))
    flanks, foam, gust, flecks = _swell(g, xy, p, ribs, medium, short, distance, fresh, calm)
    return wind, p, ribs, flanks, foam, gust, calm, flecks


def _glints(g, p, flows, ribs, east, flanks, flecks, gust, shade, distance):
    """Two partial returns of the single scene key in the rougher water."""
    pools = g.patches(flows, GLINTS, 'Split glint')
    skirt = g.ramp(distance, 17., 37., .09, .36, 'Grazing light')
    glints = g.mul(east, g.lerp(skirt, pools, 1.))
    field = g.axes(p, (4.21, 2.94, 99. - TRADE_FROM))
    groups = g.noise(field, 1., 2.7, .52, 'Patches of broken light')
    breeze = g.noise(g.axes(p, (1.12, .46, 64.)), 1., 2.1, .46, 'Passing gusts')
    bands = g.mad(groups, .64, g.mul(breeze, .36))
    lit = g.ramp(g.mad(ribs, .12, bands), .391, .638, .16, 1.)
    # The only solar reflection comes from the real daylight on water.
    resolved = g.mad(flecks, 1.06, g.mul(flanks, .44))
    facets = g.add(resolved, g.mad(gust, .185, .048))
    response = g.mul(lit, g.mul(facets, g.ramp(distance, 13., 29., .49, 1.21)))
    spec = g.mad(g.mul(glints, response), SHEEN, .069)
    return g.mul(spec, g.mad(shade, -.82, 1.))


def _water(g, xy, shade, east, distance, field):
    flows = g.warp(xy, 9., (8.5, 7.), 'Surface drift')
    wind, p, ribs, flanks, foam, gust, calm, flecks = _fetch(g, xy, flows, distance, field)
    currents = g.patches(flows, CURRENTS, 'Deep water')
    streak = g.patches(flows, (COUNTERFLOW,), 'Opposing current')
    breaks = g.patches(flows, BLUE_BREAKS, 'Blue hole')
    k = g.mad(streak, .116, g.mad(currents, -.105, wind))
    body = g.mix(g.ramp(k, .21, .87), *SLATE, 'Wind slate')
    # Current boundaries stir a little green into the windward blue,
    # without suggesting coast, shallow water or a repeating tile.
    drift = g.axes(flows, (8.3, 4.33, -5.), 12., -3.)
    streaks = g.noise(drift, 1., 2.4, .56, 'Wind against current')
    green = g.ramp(streaks, .445, .668)
    body = g.veil(green, body, (.98, 1.121, .931), 'Grey green water')
    blue = g.veil(breaks, body, (.553, .63, 1.105), 'Cold return')
    # Surface films collect at a convergence and damp the short waves.
    # Just a few fragments of a darker margin survive the gusts.
    rim = g.math('ABSOLUTE', g.add(calm, -.406))
    rim = g.ramp(rim, .014, .123, 1., 0., 'Slick margin')
    fringe = g.mul(rim, g.ramp(streaks, .427, .62, 0., .57))
    blue = g.veil(fringe, blue, (.87, .828, .934), 'Smoothed margin')
    # Sky on tilted facets and a much smaller area of breaking foam.
    blue = g.mix(g.mul(flanks, .205), blue, (.124,.213,.305,1.), 'Broken skylight')
    blue = g.mix(foam, blue, (.268,.34,.39,1.), 'Torn whitecaps')
    blue = g.veil(shade, blue, (.215, .313, .504), 'Filtered light')
    spec = _glints(g, p, flows, ribs, east, flanks, flecks, gust, shade, distance)
    slope = g.mad(wind, .62, g.mul(gust, .38))
    roughness = g.ramp(slope, .24, .79, .31, .51, 'Wind roughness')
    roughness = g.mul(roughness, g.mad(calm, -.15, 1.))
    roughness = g.mul(roughness, g.mad(fringe, -.23, 1.))
    surface = g.node('BsdfPrincipled', blue, tag='Atlantic')
    g.plug(surface, 'IOR', 1.333)
    g.plug(surface, 'Specular IOR Level', spec)
    g.plug(surface, 'Roughness', roughness)
    return surface.outputs[0], breaks


def _marine_column(g, xy, offset, distance, east, breaks):
    """Optical path through patches of marine air below the trade inversion.

    Average along the lowest 1.5 km of the view. Long grazing rays see
    through several lanes, so broad veils survive farther than small ones.
    """
    wind = 90. - TRADE_FROM
    p = g.axes(xy, (47., 17., wind - 78.), 11., -8.)
    front = g.noise(p, 1., 2.35, .47, 'Marine haze')
    # Integrate from the sea towards the eye in air coordinates.
    span = (13., 6.5, wind - 9.)
    q = g.axes(xy, span, -6., 5.)
    ray = g.axes(offset, span)
    total = None
    for i, t in enumerate(HAZE_TAPS):
        cp = g.vec('SUBTRACT', q, g.vec('MULTIPLY', ray, (t, t, 0.))) if t else q
        lane = g.noise(cp, 1., 2.4, .52, 'Trade veil %d' % (i + 1))
        total = lane if total is None else g.add(total, lane)
    mean = g.mul(total, 1. / len(HAZE_TAPS))
    depth = g.mad(front, .62, g.mul(mean, .38))
    variation = g.ramp(depth, .31, .69, -HAZE_VARIATION, HAZE_VARIATION)
    layer = g.mul(g.ramp(distance, 23., 54.), g.ramp(distance, 78., 148., 1., .12))
    visibility = g.mad(variation, layer, 1.)
    bearing = g.ramp(east, .35, 1., .948, 1.044)
    column = g.mul(distance, g.mul(visibility, bearing))
    return g.mul(column, g.ramp(breaks, .21, .94, 1., CLEAR_COLUMN))


def _air(g, water, column, east, shade):
    """Cold marine haze. Leave the suspended warm seam to DUST."""
    horizon = .001 * base.HORIZON_M
    high = base.ALTITUDE * .001
    extinction = g.ramp(column, .154 * horizon, .62 * horizon, tag='Sky extinction')
    scatter = g.ramp(column, high * 1.10, .412 * horizon, AIR_NEAR, .94, 'Low air')
    # A small amount of cool marine air in the steep views, then the
    # slant path below the dust. Blend before the world starts to show.
    low = g.ramp(column, high*1.25, high*2.39, 0., .043, 'Trade inversion')
    scatter = g.add(scatter, low)
    bright = g.mix(east, AIR_WEST, AIR_EAST, 'East scatter')
    bright = g.veil(shade, bright, (.69, .765, .831), 'Penumbra in air')
    shallow = high / math.sin(math.radians(3. * base.DIP_DEG))
    band = g.ramp(column, shallow * .52, horizon * .352, 0., .90)
    col = g.mix(band, bright, AIR_RIM, 'Shallow path')

    # Visible in the background and glossy reflections only. No emission
    # sampling or aerial glow on diffuse paths. The water itself can bounce.
    path = g.node('LightPath')
    eye = g.math('MAXIMUM', path.outputs['Is Camera Ray'], path.outputs['Is Glossy Ray'])
    direct = g.math('LESS_THAN', path.outputs['Diffuse Depth'], .5)
    air = g.node('Emission', col, 1., tag='Aerial perspective')
    seen = g.mul(eye, direct)
    ocean = g.node('MixShader', g.mul(seen, scatter), water, air.outputs[0])
    trans = g.node('BsdfTransparent').outputs[0]
    return g.node('MixShader', extinction, ocean.outputs[0], trans, tag='Dissolve').outputs[0]


def _material():
    g = _Graph()
    co = g.node('TexCoord')
    xy = g.vec('MULTIPLY', co.outputs['Object'], (.001, .001, 0.))
    geo = g.node('NewGeometry')
    sx, sy, _ = base.SUN_VECTOR
    h = math.hypot(sx, sy)
    bearing = g.vec('DOT_PRODUCT', geo.outputs['Incoming'], (-sx / h, -sy / h, 0.))
    east = g.ramp(bearing, .33, 1.01, tag='East sheen')
    # Measure the whole column from the aircraft. The last ray segment
    # alone might have started at a cloud or at the face of the dust.
    distance = g.mul(.001, g.vec('LENGTH', geo.outputs['Position']))
    field = _footprints()
    offset = g.vec('MULTIPLY', geo.outputs['Position'], (.001, .001, 0.))
    shade, air = _shadow(g, xy, field, offset)
    water, breaks = _water(g, xy, shade, east, distance, field)
    column = _marine_column(g, xy, offset, distance, east, breaks)
    result = _air(g, water, column, east, air)
    g.layout(g.node('OutputMaterial', result, tag='Atlantic with haze'))
    return g.mat


def build():
    coll = bpy.data.collections.new('SEA')
    bpy.context.scene.collection.children.link(coll)
    cap = _cap(coll)
    cap.data.materials.append(_material())
