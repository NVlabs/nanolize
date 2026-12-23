"""Scene A, The last connections. Run with Blender's standalone Python.
All synthesis and metering are local. No sound files, running DAW or Blender API.
"""
from pathlib import Path
import wave
import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48_000
FPS = 24
LENGTH = 8_833 * SR // 1000     # literal delivery length in the sound brief
CUT = 109 * SR // FPS          # A110
XFADE = 50 * SR // 1000
C = 343.0
START = -13.192                # range time at S2.1
TAU = 2 * np.pi
SIZE = 2**18                   # independent handles on either side of each shot
LEAD = 21_000
T = (np.arange(SIZE) - LEAD) / SR
F = np.fft.rfftfreq(SIZE, 1/SR)
LOGF = np.log2(np.maximum(F, 1.))
SN = np.arange(SIZE)
SHOT_SIZES = (CUT, LENGTH - CUT)


def gain(db):
    return 10.**(db / 20.)


def rms(x):
    return np.sqrt(np.mean(x*x))


def norm(x):
    return x / max(1e-14, rms(x))


def smooth(u):
    u = np.clip(u, 0., 1.)
    return u*u*(3.-2.*u)


def lobe(t, centre, rise, fall=None):
    """Asymmetrical gust or patch of strain, widths in seconds."""
    dt = t - centre
    if fall is None:
        fall = rise
    return np.exp(-.5*(dt / np.where(dt < 0, rise, fall))**2)


def delay(x, seconds):
    """A fractional delay, also for a moving source. Handles are discarded."""
    return np.interp(SN - SR*seconds, SN, x, left=0., right=0.)


def dull(x, n):
    # Repeated short moving averages have soft shoulders and no phase offset.
    b = np.ones(n) / n
    return np.convolve(x, np.convolve(b, b), mode='same')


def direct_path(x, distance):
    """Map emission time to reception time for a moving point on the arm."""
    if not np.ndim(distance):
        return delay(x, distance/C)
    # Four-point interpolation keeps the top octave of the hiss steady
    # as the changing flight time sweeps through fractional samples.
    arrivals = SN + distance*(SR/C)
    t = np.interp(SN, arrivals, SN)
    i = np.clip(t.astype(int), 1, len(x)-3)
    f = t-i
    y = (x[i-1]*(-f*(1-f)*(2-f)/6) + x[i]*((1+f)*(1-f)*(2-f)/2)
         + x[i+1]*((1+f)*f*(2-f)/2) - x[i+2]*((1+f)*f*(1-f)/6))
    y[:int(np.ceil(arrivals[0]))] = 0.
    return y


def localise(x, side, distance=None):
    """Stereo image with short timing cues below the presence band."""
    if distance is not None:
        x = direct_path(x, distance)
    side = np.clip(side, -.94, .94)
    # A full ear spacing sweeps deep notches through the jet as it pans
    # on speakers. Keep its bright direct sound coincident and use level
    # and shadow for direction. The reflected paths keep their own clocks.
    low = dull(x, 17)
    top = x - low
    bright = x - dull(x, 8)
    ears = []
    for pan in (-side, side):
        shade = .56*np.maximum(-pan, 0.)
        ear = delay(low, -.00026*pan) + top - shade*bright
        ears.append(ear*np.sqrt(1.+pan))
    return np.column_stack(ears)


class Field:
    """Each source gets its own noise, amplitude motion and random stream."""
    def __init__(self, seed):
        self.rand = np.random.default_rng(390506 + seed)
        self.u = self.rand.uniform

    def noise(self, shape):
        # Random quadratures in the desired pass band. No repeated audio tiles.
        spec = self.rand.standard_normal((len(shape), 2))
        z = (spec[:, 0] + 1j*spec[:, 1])*shape
        z[0] = z[-1] = 0
        return norm(np.fft.irfft(z))

    def band(self, lo, hi, order=3):
        a = (lo / np.maximum(F, 1.))**(2*order)
        b = (F / hi)**(2*order)
        return self.noise(1. / np.sqrt((1.+a)*(1.+b)))

    def colour(self, *profile):
        """Pairs of frequency in Hz and relative dB per spectral bin."""
        hz, db = np.asarray(profile).T
        return self.noise(gain(np.interp(LOGF, np.log2(hz), db)))

    def drift(self, rate, t=T):
        # Interpolate knots with zero slope at each extremum.
        n = int(np.ceil((t[-1]-t[0])*rate*2.2))+8
        knots = t[0] + (self.u(.52, 1.58, n).cumsum() - 2.)/rate
        i = np.interp(t, knots, np.arange(n))
        j = np.minimum(i.astype(int), n-2)
        vals = self.u(-1., 1., n)
        return vals[j]+(vals[j+1]-vals[j])*smooth(i-j)

    def move(self, *layers, t=T):
        return gain(sum(depth*self.drift(speed, t) for speed, depth in layers))

    def diffuse(self, lo, hi, width, bias=0.):
        # Mid / side with stronger coherence close to the low end.
        mid, side = self.band(lo, hi), self.band(lo, hi)
        return np.column_stack(((mid+width*side)*np.sqrt(1.-bias),
                                (mid-width*side)*np.sqrt(1.+bias))) / np.sqrt(1.+width**2)

    def texture(self, lo, hi, width, rates, pan=0.):
        x = self.diffuse(lo, hi, width, pan)
        x *= self.move(*rates)[:, None]
        for ch in range(2):
            x[:, ch] *= self.move((2.1, 1.75), (12., 1.45))
        return x


def breeze(close):
    """Soft continuous exterior air, more midrange among open truss members."""
    f = Field(2 if close else 1)
    air = f.texture(42, 149 if close else 116, .34, [(.77, 2.8), (2.7, 1.9)])
    air += f.texture(123, 518 if close else 343, .7, [(1.1, 2.6), (6., 2.1)]) * .75
    air += f.texture(320, 1910 if close else 1360, .84, [(1.4, 2.), (9., 2.4)]) * .29
    air *= (1. + .34*lobe(T, 1.67 if close else 3.1, .41, .63))[:, None]
    return air


def ocean(close):
    """Offscreen Atlantic, low diffraction around the barrier island."""
    f = Field(4 if close else 3)
    p = -.26 if close else .39
    x = f.texture(49, 170, .42, [(.49, 2.4), (1.3, 1.7)], p)
    breaker = (.56 + .6*lobe(T, .18 if close else 1.15, .62, 1.43)
               + .4*lobe(T, 3.74 if close else 4.7, .65, 1.15))
    x += f.texture(120, 307 if close else 471, .7, [(.65, 2.), (3.3, 1.8)], p)*breaker[:, None]*.76
    x += f.texture(430, 785 if close else 1250, .74, [(2., 2.2)], p)*breaker[:, None]**2*.235
    return x


def relief(close):
    """Upper belt, partly screened in the second view."""
    f = Field(6 if close else 5)
    rise = f.move((.92, 3.), (4.2, 2.5), (28., 1.7))
    x = f.band(480, 1660 if close else 975)
    x += f.band(975, 4280 if close else 1590)*(.6 if close else .34)
    gas = localise(x*rise, .31 if close else .08)
    return gas + f.diffuse(416, 1670 if close else 1175, .85, .1)*rise[:, None]*.57


def distant_vent():
    f = Field(7)
    total = np.zeros((SIZE, 2))
    for i, d in enumerate((997., 1007.)):
        # A variation early in shot 1 arrives around the second bar.
        t = T - d/C
        flow = (.57 + .27*lobe(t, -1.84+i*.23, .24, .49)
                + .71*lobe(t, .227+i*.125, .211, .46))
        y = f.colour((20,-65), (60,-21), (125,-3), (235,0), (419,-4),
                     (581,-3), (1000,-9), (1640,-21), (3100,-49), (6100,-92))
        y *= f.move((.89, 2.65), (3.37, 2.15), (12., 1.4), (39., .86))
        y += f.band(523, 1370)*f.move((1.3, 2.), (9.1, 2.6))*.32*flow
        y *= flow
        # The low ray just grazes the near lip of the pool. A little reaches
        # the mic by way of the water. Use the image of the source below it.
        bank = Field(70+i)
        port_height, mic_height = 39.62 - (-26.12), 4.2
        excess = np.sqrt(d*d + 4.*port_height*mic_height) - d
        ripple = .028*bank.drift(1.78) + .012*bank.drift(5.3)
        reflected = delay(dull(y, 27), (excess+ripple)/C)
        total += localise(y + reflected*.18, .026+.024*i)

        # A field of weak paths from the gantry and apron. The sound at
        # the bank comes from several metres of turbulent gas. Only part
        # of the reflected sound is coherent with the direct jet.
        scatter = dull(y, 24)
        for side, near, far, level in ((.24, 9., 29., .21), (-.19, 26., 49., .14)):
            taps = np.zeros(SIZE)
            for path in np.linspace(near, far, 6):
                travel = path + 4.*i + bank.u(-1.4, 1.4) + .38*bank.drift(1.32)
                taps += delay(scatter, travel/C)*bank.u(.72, 1.21)
            total += localise(taps, side)*(level/np.sqrt(6.))
        wash = bank.texture(131., 635., .69, [(1.2, 2.4), (7.8, 1.9)], .13)
        total += wash*(.34*delay(flow, .067+.022*i))[:, None]
    return total


def ring(dst, when, amp, hz, attack, decay, phase, sweep=0.):
    """A damped mode with finite contact time. Sweep is fractional per decay."""
    end = min(len(dst), int((when + 8.*decay)*SR) + LEAD)
    start = max(0, int(np.ceil(when*SR)) + LEAD)
    if start >= end:
        return
    t = np.maximum(0., T[start:end]-when)
    a = np.exp(-t/decay) * (-np.expm1(-t/attack))
    a *= smooth((8. - t/decay)*.5)
    angle = TAU*hz*t*(1.+.5*sweep*t/decay)+phase
    dst[start:end] += amp*a*np.sin(angle)


def puff(dst, signal, when, amp, attack, tail):
    """Place a small nonstationary burst at its own time in a field of sound."""
    lo = max(0, int((when-4.5*attack)*SR)+LEAD)
    hi = min(len(dst), int((when+4.5*tail)*SR)+LEAD)
    if hi > lo:
        dst[lo:hi] += amp*signal[lo:hi]*lobe(T[lo:hi], when, attack, tail)


def lagoon():
    """Small laps at the edge of the tidal pool and reflected wind chop."""
    f = Field(10)
    x = .21*f.texture(138, 497, .77, [(.9, 2.8), (5., 1.7)], -.1)
    x += .17*f.texture(368, 1230, .82, [(1.5, 3.), (10., 2.4)])
    # Time of arrival at the microphone, with a little advance to the left
    # where the breeze crosses first. The larger set follows the gust.
    for pos, amp, arrivals in (
            (-.65, .90, (-.258, .534, 1.692, 2.412, 3.587, 4.483)),
            (-.32, 1.1, (-.126, .694, 1.914, 2.542, 3.751, 4.742)),
            ( .11, .63, (.103, 1.074, 2.104, 3.524, 4.106)),
            ( .56, .50, (.407, 1.407, 2.202, 3.284, 4.303))):
        # A low, soft fold arrives first. Tiny pockets of air resonate higher
        # as they part from the edge, then drain back in a scattered trail.
        low = f.colour((55,-63), (126,-14), (221,-7), (374,0),
                       (533,-3), (719,-10), (1040,-27), (1910,-68))
        lip = f.colour((154,-50), (464,-11), (734,-6), (987,0), (1264,-5),
                       (1820,-6), (2240,-8), (3690,-21), (5240,-42), (8250,-81))
        fine = f.band(1410, 3450)
        laps = np.zeros(SIZE)
        foam = np.zeros(SIZE)
        for when in arrivals:
            w = f.u(.75, 1.24)
            size = amp*f.u(.66, 1.21)
            when += f.u(-.055,.055)
            puff(laps, low, when, .52*size, .106*w, .164*w)
            crest = when + f.u(.027, .098)*w
            puff(laps, low, crest, .27*size, .011*w, .046*w)
            puff(foam, lip, crest, .40*size, .019*w, .153*w)
            puff(foam, lip, crest+.19*w, .17*size, .095*w, .194*w)
            # Each breaking crest gives a little family of related sizes.
            # The return is quieter and finer than the initial pocket.
            for dt, spread, pitch, amount in (
                    (0., .018, f.u(480,860), 1.),
                    (f.u(.05,.16), .036, f.u(740,1420), .84),
                    (f.u(.19,.34), .061, f.u(1120,2360), .45)):
                start = crest + dt*w
                for _ in range(f.rand.integers(11, 30)):
                    onset = start + f.rand.normal(0, spread*w)
                    freq = pitch*2.**f.u(-.52,.76)
                    tail = f.u(3.2, 8.)/freq
                    strength = f.u(.66,1.2)*size*amount
                    ring(foam, onset, strength, freq, .00063, tail,
                         f.u(0., TAU), f.u(.018,.105))
                    puff(foam, fine, onset+.001, strength*.127,
                         f.u(.0007,.002), f.u(.003,.012))
        laps *= f.move((4.5, 1.7), (13., 1.65))
        foam *= f.move((7., 1.95), (24., 1.75), (81., 1.6))
        x += localise(laps, pos*.75)
        x += localise(foam, pos+.08*f.drift(.92))
    return x


def scrub():
    """Sea oats at the camera bank. Broad sweeps, then fine dry contacts."""
    f = Field(11)
    x = .33*f.texture(267, 1100, .88, [(1.4, 2.), (7., 1.6)])
    x += .20*f.texture(980, 2780, .93, [(3., 2.), (21., 2.8)])
    for i, side in enumerate((-.72, -.39, .27, .75)):
        # South is to the left of the water camera. Clumps respond in turn.
        t = T - .139*i
        breeze = (.25 + .47*lobe(t, .10, .34, .39) + .64*lobe(t, 1.44, .20, .53)
                  + 1.10*lobe(t, 2.962, .31, .44) + .37*lobe(t, 4.11, .18, .49))
        rustle = f.colour((120,-65), (250,-23), (548,-4), (863,0), (1318,-7),
                          (2070,-6), (2970,-12), (4220,-15), (7120,-22),
                          (10100,-29), (16500,-67))
        y = rustle*f.move((2.7, 2.95), (12., 2.8), (43., 2.), (137., 1.4))
        straw = f.band(1560, 4910)
        rasp = f.band(710, 1820)
        when = T[0]
        while when < T[-1]:
            when += f.u(.081,.41)
            stroke = f.u(.61,1.17)
            for _ in range(f.rand.integers(3, 11)):
                centre = when+f.u(-.03, .082)
                puff(y, straw, centre, stroke*f.u(.47,1.27), f.u(.001,.011), f.u(.006,.023))
                puff(y, rasp, centre-.007, stroke*f.u(.26,.57), .006, f.u(.008,.04))
        x += localise(y*breeze*f.u(.68,1.14), side)
    return x


# Sound positions within the two contracted camera zones are estimates.
BRACKET = (-10.50, 16.30, 42.15)
VIEW = np.arctan2(14.10-BRACKET[1], -7.78-BRACKET[0])


def pickup(x, y, z):
    """Distance in metres and signed position relative to the fixed S2 eye."""
    dx, dy, dz = x-BRACKET[0], y-BRACKET[1], z-BRACKET[2]
    d = np.sqrt(dx*dx + dy*dy + dz*dz)
    return d, (np.sin(VIEW)*dx - np.cos(VIEW)*dy)/np.hypot(dx, dy)


class Carrier:
    """Arm 2 from shared.set_tower. The plate has withdrawn before S2."""
    def __init__(self):
        x, y, r = 2.76, 16.04, 5.168
        length = np.hypot(x, y-r)
        a = -np.arctan2(x, y-r)
        u = smooth((T+START+16.2-.08)/6.92)
        turn = u+.36*u*(1.-u)
        parked = -np.deg2rad(87.5)
        ang = a*(1.-turn) + parked*turn
        self.speed = np.abs(np.gradient(ang)*SR*length)
        self.remaining = length*(ang-parked)
        self.cs = np.cos(ang-a)
        self.sn = np.sin(ang-a)
        self.x = x + length*np.sin(ang) - .49*self.sn
        self.y = y - length*np.cos(ang) + .49*self.cs
        self.seat = pickup(0., r, 41.1)
        self.pivot = pickup(x, y, 41.1)
        d, _ = self.point()
        # The outward normal is local -Y. It points away at first.
        self.facing = ((BRACKET[0]-self.x)*self.sn -
                       (BRACKET[1]-self.y)*self.cs)/d

    def xyz(self, across=0., back=0., up=0.):
        return (self.x + self.cs*across - self.sn*back,
                self.y + self.sn*across + self.cs*back, 41.1+up)

    def point(self, across=0., back=0., up=0.):
        return pickup(*self.xyz(across, back, up))


def directivity(cosine):
    """How much bright jet noise clears the edge of the carrier plate."""
    return .31 + .69*smooth((cosine+.14)/.81)


def carrier_return(arm, offset, signal, jet=None):
    """Scattering points on parked arm 3, west post, skirt and galleries.

    The direct signal already includes the changing distance gain. Replace
    it for each reflected ray. Evaluate both legs of the journey at emission
    time. A hull return travels farther as the carrier leaves the vehicle.
    The short path overhead gets shorter, but loses ground to the direct jet.
    """
    x, y, z = arm.xyz(*offset)
    d, _ = pickup(x, y, z)
    out = np.zeros((SIZE, 2))
    # Scatter positions in set metres, estimated reflection coefficients
    # and filter lengths. The deck of parked arm 3 is just under Z45.
    fields = {n: dull(signal, n) for n in (4, 6, 10, 15)}
    if jet is not None:
        bright = {n: dull(jet, n) for n in fields}
    for u, v, w, level, n in (
            (-7.12, 15.01, 44.91, .264, 4), (-6.34, 15.77, 44.96, .183, 6),
            (-5.89, 16.47, 44.88, .108, 6), (-5.91, 18.06, 42.05, .202, 4),
            (-6.26, 18.12, 40.33, .157, 6), (-5.23, 18.29, 39.26, .114, 10),
            (-2.74, 4.21, 41.37, .458, 6), (-2.22, 4.52, 40.51, .306, 6),
            (-3.26, 3.83, 42.46, .226, 10), (-3.59, 19.07, 45.02, .157, 10),
            (-2.17, 24.08, 41.24, .176, 10), (2.63, 16.29, 39.74, .149, 10),
            (-1.31, 15.32, 23.38, .125, 15), (-4.89, 18.71, 57.26, .103, 15)):
        last, side = pickup(u, v, w)
        side *= np.hypot(u-BRACKET[0], v-BRACKET[1])/last
        first = np.sqrt((x-u)**2 + (y-v)**2 + (z-w)**2)
        path = first + last
        sound = fields[n]
        if jet is not None:
            # While the plate shields the lens, it still faces the hull.
            cosine = ((u-x)*arm.sn - (v-y)*arm.cs)/first
            sound = sound + bright[n]*directivity(cosine)
        ray = sound * (level*(d/path)**.78)
        arrives = SN + path*(SR/C)
        # Keep reflected paths within 0.24 ms of each other at the two
        # channels to limit cancellation when the editor folds to mono.
        for j, pan in enumerate((-side, side)):
            at = SN + (.00012*SR)*pan
            out[:, j] += np.sqrt(1.+pan)*np.interp(at, arrives, ray, left=0., right=0.)
    return out


def tower_return(signal):
    """Fixed responses to vibration at the fixed pivot and camera bracket."""
    short = dull(signal, 4)
    far = dull(signal, 11)
    out = np.zeros((len(signal), 2))
    for ms, weight, side in ((3.7, .21, -.77), (8.3, .19, .51), (12.7, -.12, -.29),
                             (19.9, .12, .79), (24.4, .085, -.92), (32.8, .10, .493),
                             (45.1, .081, .21), (57.8, -.068, -.72), (74.1, .06, .59),
                             (95.0, .045, -.51), (123.1, .031, .43), (167.9, .022, -.71)):
        for j, p in enumerate((-side, side)):
            n = round(SR*(ms*.001+.0003-.00061*p))
            out[n:, j] += (short if ms < 22. else far)[:-n] * (weight*np.sqrt(1+p))
    return out


def escape(arm):
    """Residual pressure. Let the carrier screen the direct jet as it turns."""
    f = Field(13)
    d, p = arm.point()
    d2, p2 = arm.point(.31)
    # A little trapped air escapes the flexing bundle. The last pressure
    # variations outlive the motion. No new disconnect in this view.
    pressure = (.073 + 1.09*np.exp(-T/1.19) + .055*lobe(T, .94, .056, .143)
                + .145*lobe(T, 2.374, .124, .259) + .046*lobe(T, 3.83, .076, .24))
    aim = directivity(arm.facing)
    breath = pressure * (7.7/d)**.78
    breath *= f.move((1.7, 1.65), (6.5, 1.25), (17., 1.25), (74., 1.2))
    throat = f.colour((71,-63), (224,-32), (382,-12), (645,-2), (1020,0),
                      (1580,-4), (2180,-3), (3240,-16), (7640,-44), (16480,-76))
    core = f.colour((360,-68), (1140,-32), (2320,-6), (3480,0), (4780,-3),
                    (5730,-6), (7190,-6), (9530,-16), (13440,-29), (17700,-52), (21200,-90))
    core *= f.move((2.6, 1.7), (21., 1.7), (105., 1.35), (245., 1.3))
    edge = f.band(4120, 9980, order=6) * f.move((6., 2.7), (32., 2.3), (144., 2.1))
    low = throat*.84*breath
    jet = (core*.96 + .26*edge*pressure**.37)*breath
    breath_a = low + aim*jet
    # Quieter air caught to one side of the plate. It breaks up first.
    breath_b = (.63*f.band(832, 2500)+.44*f.band(1770, 5660)) * breath
    breath_b *= f.move((1.3, 2.4), (12., 1.9), (63., 1.35))
    breath_b *= .63-.48*smooth((T-1.21)/2.46)
    both = localise(breath_a, p, d) + localise(breath_b, p2, d2)
    both += 1.22*(carrier_return(arm, (), low, jet)
                  + carrier_return(arm, (.31,), breath_b))
    # Quieter answer across the gap. Air at the fixed sockets dies first.
    sockets = f.band(519, 2210)*(.165*np.exp(-T/1.01))
    dist, side = arm.seat
    return both + localise(sockets, side, dist)


def modal(field, when, strength, modes, target, bend=.0):
    """One soft impact excites the same inharmonic modes in different amounts."""
    for freq, level, life in modes:
        a = field.u(.77, 1.23)*strength*level
        dt = field.u(.0,.0017)
        decay = life*field.u(.8,1.12)
        ring(target, when+dt, a, freq*field.u(.997, 1.003),
             min(.31/freq+.00052, life*.145), decay, field.u(-.26,.26), bend)
        ring(target, when+dt+.0018, a*.42, freq*field.u(.982, 1.023),
             min(.55/freq+.00074, life*.24), decay*.85, field.u(-1.,1.), bend)


def arm_steel(arm):
    """Travel, load transfer, end cushion and the short response of the mount."""
    f = Field(14)
    v = arm.speed/3.20
    # The camera is bolted to the structure. Separate broad transmitted strain
    # from the airborne, higher scraping sound at the kingpin 13 m away.
    beam = f.colour((18,-64), (37,-22), (55,-7), (67,-9), (83,-.5), (91,-8),
                    (124,-4), (139,-9), (173,-3), (215,-6), (264,-13),
                    (306,-8), (395,-16), (487,-12), (750,-28), (2100,-73))
    beam *= f.move((1.31, 1.9), (4.1, 1.68), (19., 1.36))
    scrape = f.colour((53,-65), (105,-17), (213,-5), (297,0), (332,-3),
                      (375,-12), (471,-4), (529,-9), (693,-6), (970,-14),
                      (1310,-15), (1640,-21), (2300,-19), (3430,-33), (9340,-72))
    scrape *= f.move((1.79, 1.8), (6., 2.4), (32., 1.75), (82., 1.14))
    strain = (1.+.49*lobe(T, 1.33, .24, .36)+.41*lobe(T, 2.91, .21, .36))
    # Local stick-slip changes the strength and frequency of a few bending
    # modes together, with a fine wavering independent for each member.
    rub = np.zeros(SIZE)
    load = .015*f.drift(4.79) + .009*f.drift(11.13)
    for freq, level in ((116.8,.26), (171.3,.19), (263.8,.16), (346.6,.10),
                        (511.1,.076), (807.45,.041)):
        fr = freq*(1.+load+.009*f.drift(15.)+.0031*f.drift(46.)+.019*v)
        phase = TAU/SR*np.cumsum(fr) + f.u(0., TAU)
        rub += level*np.sin(phase)*f.move((3.5,2.9), (17.,1.95))
    rub *= (.16 + lobe(T, .28, .07, .134) + 1.34*lobe(T, 1.42, .12, .29)
            + .89*lobe(T, 2.90, .14, .135) + .63*lobe(T, 3.33, .04, .158))
    # Loosely coupled members click briefly under changing loads.
    pin = np.zeros(SIZE)
    modes = [(91., .61, .084), (144., .45, .109), (261., .54, .14),
             (394., .43, .078), (621., .40, .047), (839., .33, .074),
             (1330., .26, .047), (2186., .19, .034), (3017., .125, .017)]
    knock = f.band(224, 1377)
    for ts, force in ((-.19, .51), (.51, .86), (1.29, 1.13), (2.13, .65),
                      (2.71, .45), (3.29, .66)):
        when = ts+f.u(-.087, .087)
        modal(f, when, force*.96, modes, pin)
        puff(pin, knock, when+.003, .41*force, .0027, .016)
        modal(f, when+f.u(.02,.083), force*.41, modes[2:], pin)
    # The cushion takes load over the last few millimetres of travel.
    # The hard parts meet at -9.2. Ring out into the next picture.
    park = -9.2-START
    check = np.zeros(SIZE)
    stop_modes = [(60.7, .66, .106), (86.3, .78, .119), (120.8, .77, .148),
                  (163.2, .64, .144), (216.8, .48, .171), (295.7, .40, .13),
                  (422., .29, .083), (599.3, .26, .106), (911., .15, .064),
                  (1489.4, .125, .059), (1910., .073, .062)]
    modal(f, park+.003, 1.51, stop_modes, check, -.002)
    modal(f, park+.033, .94, modes, check)
    modal(f, park+.088, .44, modes[1:], check)
    puff(check, f.band(67,338), park+.016, 1.18, .014, .036)
    puff(check, knock, park+.04, .57, .0041, .016)
    puff(check, f.band(797, 2893), park+.044, .23, .0029, .012)
    cushion = lobe(T, park-.121, .169, .086)
    contact = smooth(1. - arm.remaining/.0068)*(1.-smooth((T-park)/.079))
    shoe = Field(140)
    load_noise = shoe.colour((20,-50), (62,-7), (87,-1), (123,-8),
                            (170,0), (227,-6), (349,-9), (560,-20), (1710,-51))
    strength = contact*(.54*load_noise+.13*beam)
    body = (beam*.66 + rub*1.24)*np.sqrt(v)*strain + .87*pin
    body += (beam*.54 + scrape*.34)*cushion + check + strength
    pivot = .49*scrape*v**.57*strain + .68*pin + .32*check + .24*strength
    # Vibration travels through the bracket first. Each airborne return
    # travels at least as far as the direct sound from its own source.
    mount = delay(body, .0038)
    x = localise(mount, -.056)
    dist, side = arm.pivot
    air = delay(pivot, dist/C)
    x += localise(air, side)
    x += tower_return(air*1.16 + mount*.54)
    x += .24*f.diffuse(92., 564., .81) * (v**.56*strain)[:, None]
    return x


def hoses(arm):
    """Compliant bundle and ferrules. A dull flex, small slips and late recoil."""
    f = Field(15)
    v = delay(arm.speed/3.2, .11)
    # A jacket sounds lower than an exposed line. A broad rubbing contact
    # breaks into shorter slips as the bundle bends over its set of supports.
    jacket = f.colour((76,-62), (149,-19), (262,-3), (344,0), (422,-6),
                      (550,-2), (780,-13), (980,-6), (1690,-15), (2900,-23),
                      (5930,-52), (11150,-86))
    jacket *= f.move((3.71, 2.1), (15., 1.86), (44., 2.65), (131., 1.75))
    cord = f.band(432, 1832)
    rasp = f.band(1308, 4248)
    tip = f.band(940, 6100)
    y = np.zeros(SIZE)
    collars = np.zeros(SIZE)
    modes = [(184., .58, .052), (316., .46, .082), (539., .55, .05),
             (707., .49, .035), (1106., .51, .066), (1553., .45, .041),
             (2447., .34, .056), (3527., .22, .021)]
    park = -9.2-START
    # Loose coatings release in groups. Most strain is during the bow at A142.
    for when, size, span in [(-.04, .67, .17), (.66,.60,.14), (1.304,1.16,.162),
                             (1.73,.79,.112), (2.64,.54,.075), (3.40,.42,.095),
                             (park+.118,.43,.103)]:
        centre = when+f.u(-.024,.024)
        puff(y, jacket, centre, .66*size, .56*span, span)
        grain = centre - span
        while grain < centre+1.32*span:
            grain += f.u(.005, .041)
            stress = size*f.u(.62,1.17)
            puff(y, cord, grain, stress*.45, f.u(.0009,.008), f.u(.002,.019))
            puff(y, rasp, grain+.002, stress*.32, .0012, f.u(.002,.012))
            ring(y, grain, stress*.38, f.u(264, 718), .0016,
                 f.u(.004,.017), f.u(0.,TAU), -.036)
    # When the arm gets home, the travelling mass stops before the loops do.
    for when, level in ((.705,.76), (1.467, 1.12), (1.544, .53), (2.623,.71),
                        (3.526,.53), (park+.106,.73), (park+.171,.49)):
        when += f.u(-.012,.012)
        modal(f, when, level*1.24, modes, collars)
        puff(collars, tip, when+.0024, level*.41, .00083, .0056)
        puff(collars, cord, when+.0061, level*.46, .0017, .0119)
    y += .143*jacket*v**.62
    # The loops rub above and behind the face. The harder contacts
    # transmit at the silver ferrules on the lower edge, nearer the lens.
    loop = (0., .78, .41)
    ferrule = (-.31, .33, .07)
    d, p = arm.point(*loop)
    dc, pc = arm.point(*ferrule)
    y *= (5.3/d)**.75
    collars *= .81*(5.3/dc)**.75
    direct = localise(y, p, d) + localise(collars, pc, dc)
    return (direct + carrier_return(arm, loop, y)
            + carrier_return(arm, ferrule, collars))


def beads(arm):
    """A few entrained drops catch the lower rail. No rain on the deck."""
    f = Field(16)
    high = f.band(1980, 7430)
    tap = f.band(813, 3899)
    out = np.zeros((SIZE, 2))
    rail = [(670., .43, .016), (1138., .53, .022), (2016., .36, .028),
            (3614., .22, .017), (4840., .16, .009)]
    # Drop flight from the lower edges of the loops to a nearby flange.
    for ts, height, count, scale in [(1.377, .54, 3, .70), (2.128,.81,2,.87),
                                     (2.86,.38,4,.57), (3.98,.06,2,.54)]:
        y = np.zeros(SIZE)
        t = ts+np.sqrt(2.*height/9.81)
        for _ in range(count):
            t += f.u(.009, .087)
            strength = scale*f.u(.65, 1.22)
            freq = f.u(1390., 3590.)
            ring(y, t, strength, freq, .00032, f.u(.0025,.0052), .1, f.u(.052,.17))
            puff(y, high, t+.0011, .43*strength, .00051, .0027)
            puff(y, tap, t+.0024, .46*strength, .00081, .0046)
            modal(f, t+.0004, strength*.91, rail, y)
        offset = (f.u(-.4,.4), .42, -.22)
        d, p = arm.point(*offset)
        out += localise(y, p, d) + .55*carrier_return(arm, offset, y)
    return out


def trench():
    """Deflector heads start at -10. No pre-ignition deck water."""
    f = Field(8)
    out = np.zeros((SIZE, 2))
    for i, dist in enumerate((54.7, 59.)):
        t = T + START + 10. - dist/C
        valve = smooth((t-i*.031)/.29)
        foam = f.texture(135., 550., .64, [(2., 1.5), (9., 1.)], .05+.17*i)
        body = f.diffuse(68, 203, .41)
        splash = f.diffuse(475., 1355., .86)
        stream = body*.68 + foam + splash*.26
        out += stream*valve[:, None]
    return out


def stems():
    """Two independent clocks. Levels are stereo RMS design values in dBFS."""
    yield 'South breeze', (breeze(False), -56.), (breeze(True), -49.)
    yield 'Atlantic', (ocean(False), -41.5), (ocean(True), -60.)
    yield 'S-IVB relief', (relief(False), -50.), (relief(True), -45.)
    yield 'Lagoon', (lagoon(), -35.0), None
    yield 'Sea oats', (scrub(), -41.0), None
    yield 'S-IC vent', (distant_vent(), -34.5), None
    arm = Carrier()
    yield 'Arm 2 steel', None, (arm_steel(arm), -27.65)
    yield 'Fitting air', None, (escape(arm), -32.)
    yield 'Hoses and collars', None, (hoses(arm), -33.75)
    yield 'Condensate', None, (beads(arm), -49.)
    yield 'Trench spray', None, (trench(), -43.)


def mix():
    # Uncorrelated locations. Equal power with a smooth start and finish.
    pos = smooth((np.arange(LENGTH)-CUT+XFADE/2)/XFADE)
    fades = np.cos(pos*np.pi/2), np.sin(pos*np.pi/2)
    levels = {}
    total = np.zeros((LENGTH, 2))
    for name, a, b in stems():
        layer = np.zeros_like(total)
        for shot, part in enumerate((a, b)):
            if part is None:
                continue
            sound, level = part
            trim = gain(level)/rms(sound[LEAD:LEAD+SHOT_SIZES[shot]])
            offset = (0 if not shot else CUT) - LEAD
            start, end = max(0, offset), min(LENGTH, offset+SIZE)
            layer[start:end] += sound[start-offset:end-offset]*(trim*fades[shot][start:end, None])
        levels[name] = np.array([rms(layer[:CUT]), rms(layer[CUT:])])
        total += layer
    # One master gain, no compression or automated mastering at either end.
    scale = min(1., gain(-5.) / np.abs(total).max())
    return total*scale, {name: v*scale for name, v in levels.items()}


def export(audio):
    rng = np.random.default_rng(39011)
    dither = rng.random(audio.shape) - rng.random(audio.shape)
    ints = np.rint(audio * 32768. + dither)
    assert np.all(np.isfinite(ints)) and np.max(np.abs(ints)) < gain(-3.)*32768.
    path = OUT/'ambience.wav'
    tmp = path.with_suffix('.wav.tmp')
    with wave.open(str(tmp), 'wb') as w:
        w.setparams((2, 2, SR, LENGTH, 'NONE', 'not compressed'))
        w.writeframes(ints.astype('<i2').tobytes())
    with wave.open(str(tmp), 'rb') as w:
        assert w.getparams()[:5] == (2, 2, SR, LENGTH, 'NONE')
        data = np.frombuffer(w.readframes(LENGTH), '<i2').reshape(-1, 2)/32768.
        assert data.shape == (LENGTH, 2)
    tmp.replace(path)
    return data


def dbfs(value):
    return 20.*np.log10(value) if value else -np.inf


def spectrum(x):
    """Parseval energy at both ears with conjugate symmetry counted once."""
    power = np.sum(np.abs(np.fft.rfft(x, axis=0))**2, axis=1)
    power[1:(-1 if len(x)%2 == 0 else None)] *= 2.
    hz = np.fft.rfftfreq(len(x), 1/SR)
    bins = np.split(power, np.searchsorted(hz, (200., 2000.)))
    assert np.isclose(power.sum()/len(x), (x**2).sum())
    return 100.*np.array([b.sum() for b in bins])/power.sum()


def jumps(x):
    """Largest adjacent step at either ear within ±100 ms of A110."""
    start = CUT - SR//10
    delta = np.diff(x[start:CUT+SR//10+1], axis=0)
    idx, channel = np.unravel_index(np.abs(delta).argmax(), delta.shape)
    return abs(delta[idx, channel]), start+idx+1, ('left', 'right')[channel]


def peak4(x):
    """Estimate reconstructed peak also between samples by sinc interpolation."""
    t = np.arange(-32, 33)
    peaks = [np.max(np.abs(x))]
    for phase in (.25, .5, .75):
        h = np.sinc(t-phase) * np.kaiser(len(t), 9.)
        for ch in x.T:
            # Avoid treating the open ends of an edit as transitions to silence.
            y = np.convolve(np.pad(ch, 32, mode='reflect'), h/h.sum(), 'valid')
            peaks.append(np.max(np.abs(y)))
    return max(peaks)


def report(x, levels):
    """Read back PCM stats and replace just the metering section on each run."""
    whole = [('Full stem', x), ('S1', x[:CUT]), ('S2', x[CUT:])]
    second = [(f'{s/SR:.0f}–{min(s+SR,len(x))/SR:g} s', x[s:s+SR])
              for s in range(0, len(x), SR)]
    corr = np.corrcoef(x.T)[0, 1]
    peak = peak4(x)
    # Slide a 10 ms window by one sample, including windows at the ends.
    e = np.r_[0., np.cumsum(np.mean(x*x, axis=1))]
    block = SR//100
    quiet = np.sqrt(np.min(e[block:]-e[:-block])/block)
    assert -.2 < corr < .9 and peak < gain(-3.) and quiet > 0.
    notes = OUT/'SOUNDNOTES.md'
    header = '## Delivery and checks'
    intro = notes.read_text(encoding='utf-8').split(header)[0].rstrip() if notes.exists() else ''
    lines = [
        header, '',
        f'`ambience.wav` is {len(x)/SR:.3f} s of stereo 16-bit PCM at {SR:,} Hz. '
        f'{len(x):,} sample frames, {len(x):,} samples per channel, {x.size:,} samples in total. '
        'The sound brief specifies exactly 8.833 s. This leaves 16 samples per channel '
        'between the WAV endpoint and the theoretical end of 212 frames at 24 fps.', '',
        'Rebuild with `python3.11 sound.py`. '
        'Fixed seeds, NumPy and the standard library only. Both ends are open for the film edit. '
        'The master has a single gain and triangular dither before quantisation.', '',
        '### Levels in the saved WAV', '',
        'Peak is the largest absolute sample in either channel. RMS uses the mean square '
        'of all interleaved samples. Full scale is 32,768 PCM units. '
        'The final row spans the remaining fraction of a second.', '',
        '| Interval | Peak dBFS | RMS dBFS | L/R correlation |',
        '|---|---:|---:|---:|'
    ]
    for label, y in whole+second:
        lines.append(f'| {label} | {dbfs(np.max(np.abs(y))):.2f} | '
                     f'{dbfs(rms(y)):.2f} | {np.corrcoef(y.T)[0,1]:+.3f} |')
    lines += ['', f'The estimated 4× interpolated peak is {dbfs(peak):.2f} dBFS. '
              f'Folding to mono as (L + R)/2 changes RMS by {dbfs(rms(x.mean(axis=1))/rms(x)):+.2f} dB. '
              f'The quietest 10 ms window is {dbfs(quiet):.2f} dBFS RMS. '
              f'First and last 100 ms measure {dbfs(rms(x[:4800])):.2f} and '
              f'{dbfs(rms(x[-4800:])):.2f} dBFS RMS.', '',
              '### Layer RMS in dBFS', '',
              'Measured after spatial placement, crossfade and master gain, before dither. '
              'The crossfade puts 25 ms of the neighbouring location on each side of the edit. '
              'A very low reading in the adjoining shot includes this overlap. A dash means no signal.', '',
              '| Layer | S1 | S2 |', '|---|---:|---:|']
    for key, pair in levels.items():
        values = [f'{dbfs(v):.2f}' if v > 1e-10 else '—' for v in pair]
        lines.append(f'| {key} | {values[0]} | {values[1]} |')
    gap = 20.*np.log10(np.max(list(levels.values()), axis=0) / levels['South breeze'])
    assert np.all((gap >= 20.) & (gap <= 30.))
    lines += ['', f'The continuous south breeze sits {gap[0]:.1f} dB below the leading layer in S1 '
              f'and {gap[1]:.1f} dB below it in S2.', '',
              '### Energy by band', '',
              'Squared FFT magnitudes summed across both channels of the saved PCM, '
              'with each boundary included in its higher band.', '',
              '| Interval | Below 200 Hz | 200 Hz to 2 kHz | 2 kHz and up |',
              '|---|---:|---:|---:|']
    for label, y in whole:
        lo, mid, hi = spectrum(y)
        lines.append(f'| {label} | {lo:.2f}% | {mid:.2f}% | {hi:.2f}% |')
    jump, k, ear = jumps(x)
    step = np.abs(x[CUT]-x[CUT-1])
    lines += ['', '### Edit at A110', '',
              f'The only transition is a {1000*XFADE/SR:.0f} ms equal-power crossfade '
              f'centred at {CUT/SR:.6f} s, sample frame {CUT:,} counting from zero. '
              f'The largest change between neighbouring samples within ±100 ms is '
              f'{jump:.6f} of full scale ({round(jump*32768):,} PCM units, {dbfs(jump):.2f} dBFS) '
              f'in the {ear} channel at {k/SR:.6f} s, {(k-CUT)*1000/SR:+.2f} ms from the cut. '
              f'At the cut itself the absolute steps are {step[0]:.6f} left and {step[1]:.6f} right.', '',
              'Checks are numerical. The mix has not been auditioned.', '']
    tmp = notes.with_suffix('.md.tmp')
    tmp.write_text(intro+'\n\n'+'\n'.join(lines), encoding='utf-8')
    tmp.replace(notes)
    print(f'{len(x):,} frames, {len(x)/SR:.3f} s, peak {dbfs(np.abs(x).max()):.2f} dBFS, '
          f'RMS {dbfs(rms(x)):.2f} dBFS, L/R {corr:+.3f}, cut window step {jump:.6f}')


if __name__ == '__main__':
    signal, levels = mix()
    report(export(signal), levels)
