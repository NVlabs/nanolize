"""The white room. Run with the Blender Python interpreter, from any directory.

Continuous sources have handles at both ends. All sound is constructed here,
with separate random streams so that revising one sound leaves the rest intact.
Mix internally at float64. Only the eventual two-channel stem is quantised.
"""
from pathlib import Path
import os
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48_000
LENGTH = 8833 * SR // 1000
HANDLE = 24_000
N = 480_000
PLAY = slice(HANDLE, HANDLE + LENGTH)
T = (np.arange(N) - HANDLE) / SR
F = np.fft.rfftfreq(N, 1 / SR)
LOG_F = np.log2(np.maximum(F, 1.))
TAU = 2 * np.pi
CUTS = (60 / 24, 141 / 24)
BOUNDS = (0, *(round(c * SR) for c in CUTS), LENGTH)
SHOTS = [slice(a, b) for a, b in zip(BOUNDS, BOUNDS[1:])]
XFADE = .048
C = 346.  # m/s, approximate

def db(x):
    return 20 * np.log10(np.maximum(1.e-12, x))

def amp(d):
    return np.power(10., np.multiply(.05, d))

def rms(x):
    return np.sqrt(np.mean(np.square(x)))

def peak(x):
    return np.max(np.abs(x))

def unit(x):
    return x / rms(x)

def crest(x, level):
    return x * (amp(level) / peak(x))

def gaussian(centre, rise, tail=None, t=T):
    """Widths are times from centre to -4.34 dB."""
    d = t - centre
    return np.exp(-.5 * (d / np.where(d < 0, rise, tail or rise)) ** 2)

def smooth(x):
    a = np.clip(x, 0, 1)
    return a * a * (3 - 2 * a)

def turns(t):
    return .5 * np.pi * smooth((T - t) / XFADE + .5)

# Independent fields cross in power. For an unbroken field use the squared
# weights, which sum to unity at every sample throughout the move.
a1, a2 = map(turns, CUTS)
X = np.stack([np.cos(a1), np.sin(a1) * np.cos(a2), np.sin(a2)])
X[X < 1.e-12] = 0
W = X**2

def perspective(*db_levels):
    return amp(np.sum(W * np.array(db_levels)[:, None], axis=0))

def shot(x, i, level=None):
    if level is not None:
        x = x * (amp(level) / rms(x[:, PLAY][:, SHOTS[i]]))
    return x * X[i]

def drift(rng, seconds, t=T):
    """Bounded, unclocked changes of pace and pressure."""
    count = int((t[-1] - t[0]) / seconds * 2) + 6
    knots = t[0] - seconds + np.cumsum(rng.uniform(.53, 1.44, count)) * seconds
    u = np.interp(t, knots, np.arange(count))
    i = u.astype(int)
    v = rng.uniform(-1, 1, count + 1)
    return v[i] + (v[i + 1] - v[i]) * smooth(u - i)

def air(rng, shape, n=N):
    """Nonrepeating Gaussian field. Shape is a dB/octave energy contour
    specified by pairs (frequency in Hz, relative level in dB per octave).
    Draw complex coefficients directly. Attenuate DC and both extremes.
    """
    hz = F if n == N else np.fft.rfftfreq(n, 1 / SR)
    log = LOG_F if n == N else np.log2(np.maximum(1., hz))
    knots, gain = np.array(shape).reshape(-1, 2).T
    vol = np.interp(log, np.log2(knots), gain, left=-90, right=-90)
    envelope = amp(vol) / np.sqrt(np.maximum(hz, 1))
    envelope[hz < 19] = 0
    envelope *= smooth((18300 - hz) / 5500)
    z = rng.standard_normal(len(hz)) + 1j * rng.standard_normal(len(hz))
    return unit(np.fft.irfft(z * envelope, n=n))

def lowpass(x, hz):
    f = F if x.shape[-1] == N else np.fft.rfftfreq(x.shape[-1], 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / hz)**6), n=x.shape[-1])

def delay(x, sec):
    k = round(sec * SR)
    if not k:
        return x
    y = np.zeros_like(x)
    y[..., k:] = x[..., :-k]
    return y

def point(x, p, spacing=.00061 * C):
    """Direct sound at a stereo pair with a small far-side shadow.
    Narrow the pair on the close rail to keep wet attacks intact in mono.
    """
    lag = abs(p) * spacing / C
    shadow = min(1., 1.4 * abs(p))
    far = delay((1 - shadow) * x + shadow * lowpass(x, 6500), lag)
    pair = np.stack([x, far] if p < 0 else [far, x])
    return pair * np.sqrt([[1 - p], [1 + p]])

def balance(x, p):
    return x * np.sqrt(np.array([1 - p, 1 + p])).reshape(2, -1)

def field(rng, shape, common=.4, pan=0):
    """Controllable width without phase inversion."""
    mid = np.sqrt(common) * air(rng, shape)
    sides = np.stack([air(rng, shape), air(rng, shape)]) * np.sqrt(1 - common)
    return balance(mid + sides, pan)

def resonance(rng, hz, width, bend):
    """Pressure in a moving band. Independent quadratures keep the
    amplitude and phase irregular as the air speed changes."""
    def fluctuation():
        return unit(lowpass(rng.standard_normal(N), width))
    phi = phase(hz + bend * (.8 * drift(rng, .21) + .2 * drift(rng, .03)))
    return fluctuation() * np.sin(phi) + fluctuation() * np.cos(phi)

def returns(x, taps, hz):
    """Image sources. Tuples are (extra path in metres, level, pan)."""
    mono = lowpass(np.mean(x, axis=0), hz)
    y = x.copy()
    for extra, g, p in taps:
        y += g * delay(point(mono, p), extra / C)
    return y

def scatter(x, space, amount):
    """Many weaker paths behind the first few specular returns. The three
    sources at the sill share a space. The deck hears the lattice much later.
    The top octave dies first on the longer journeys through the structure.
    """
    seed, start, decay, cutoff = {
        'sill': (109, .007, .033, 7300),
        'steel': (182, .027, .069, 3700),
    }[space]
    rng = np.random.default_rng(seed)
    t = local(decay * 6)
    ir = rng.standard_normal((2, len(t)))
    ir *= rng.random(ir.shape) < (.06 + .75 * smooth(t / (2 * decay)))
    ir *= np.exp(-t/decay) * smooth(t / (.22 * decay))
    ir /= np.sqrt((ir**2).sum(axis=1, keepdims=True))
    # The recording handles exceed the whole response at either end, so
    # circular convolution matches ordinary convolution in the used range.
    direct = np.fft.rfft(x.mean(axis=0))
    early = np.fft.rfft(ir * np.exp(-t/decay), n=N)
    late = np.fft.rfft(ir, n=N) - early
    response = early / np.sqrt(1+(F/cutoff)**4) + late / np.sqrt(1+(F/(.31*cutoff))**4)
    wash = np.fft.irfft(direct * response, n=N)
    return x + amount * delay(wash, start)

def place(dest, x, start):
    k = HANDLE + round(start * SR)
    a, b = max(0, k), min(N, k + x.shape[-1])
    if b > a:
        dest[..., a:b] += x[..., a-k:b-k]

def local(length):
    return np.arange(round(SR * length)) / SR

def phase(hz):
    return TAU / SR * np.cumsum(hz)

def rotor(rng, hz, slip, ratio):
    """Sum slightly detuned orders with common shaft wander."""
    a = phase(hz + slip * (.84 * drift(rng, .73) + .16 * drift(rng, .072)))
    return unit(sum(g * np.sin(order * a + rng.uniform(0, TAU) +
                               .13 * drift(rng, .154)) for order, g in ratio))

def coastal_air():
    r = np.random.default_rng(1907)
    bed = field(r, (19,-75, 37,-18, 90,-2, 230,0, 660,-4, 1900,-9,
                    4200,-15, 9700,-36, 14000,-70), .18)
    bed *= amp(1.35 * drift(r, .77) + .73 * drift(r, .28))
    bed = balance(bed, np.sum(W * np.array([[-.17], [.18], [.04]]), axis=0))
    return bed * perspective(-53.5, -54, -49)

def plant():
    # Low, steady induction machinery beyond the edge of the apron.
    r = np.random.default_rng(581)
    motors = .46 * rotor(r, 59.93, .04, [(1,.34),(2,1),(3,.19),(4,.1)])
    motors += .52 * rotor(r, 29.46, .09, [(2,1),(4,.45),(6,.15),(7,.31)])
    rumble = field(r, (20,-64, 33,-23, 47,-5, 64,0, 89,-3, 110,-1,
                       150,-7, 218,-3, 360,-12, 800,-32, 2600,-65), .65)
    x = rumble + motors
    x *= amp(1.7 * drift(r, 1.32) + .9 * drift(r, .36))
    x *= perspective(-43, -45, -42)
    return balance(x, .32 * W[0] + .17 * W[1] - .28 * W[2])

def room():
    r = np.random.default_rng(962)
    fan = .33 * rotor(r, 29.12, .14, [(2,.32),(4,1),(5,.18),(8,.52),(12,.21)])
    fan += .18 * rotor(r, 29.55, .08, [(4,1),(8,.25),(16,.11)])
    duct = field(r, (23,-65, 65,-16, 110,-5, 170,0, 235,-3, 310,-6,
                     425,-2, 690,-7, 1900,-34, 5800,-65), .79, .09)
    mouth = field(r, (60,-52, 170,-21, 380,-8, 570,-4, 730,-6, 1010,-1,
                      1600,-4, 2390,0, 3500,-2, 5100,-6, 7100,-7,
                      10500,-15, 16000,-44), .51, .23)
    mouth *= amp(1.55 * drift(r, .24) + .82 * drift(r, .044) + .63 * drift(r, .009))
    inside = (duct + fan) * amp(1.2 * drift(r, .51))
    # A sliver of air whistling past the seal becomes less exposed as
    # the view goes down to the step.
    gap = .19 * resonance(r, 928, 67, 82) + .12 * resonance(r, 1920, 96, 117)
    mouth += point(gap * amp(1.6*drift(r,.135)), .33)
    x = inside + .87 * mouth * (1.22 - .48 * smooth((T - .26) / 1.65))
    y = returns(x, [(1.38,.24,-.43),(2.71,.16,.64),(5.9,.12,-.28)], 4900)
    return shot(scatter(y, 'sill', .21), 0, -30.3) + shot(lowpass(inside, 630), 2, -58.5)

def steel_wind():
    r = np.random.default_rng(112)
    buffeting = field(r, (19,-75, 32,-18, 53,-3, 80,-1, 115,-2,
                          153,-6, 300,-14, 500,-33, 950,-60), .46)
    cross = field(r, (25,-75, 70,-22, 119,-9, 173,-1, 208,-3, 270,0,
                      363,-1, 527,-5, 930,-6, 1540,-10, 3850,-13,
                      7400,-24, 14200,-50), .24, -.16 * drift(r, .31))
    slots = field(r, (72,-45, 260,-15, 394,-6, 445,0, 510,-9, 640,-10,
                      841,-5, 957,-12, 1560,-18, 4150,-45), .47, .33)
    cross *= amp(2.7 * drift(r, .44) + 1.3 * drift(r, .056))
    slots *= amp(3.7 * drift(r, .22) + 1.7 * drift(r, .083))
    wind = .67 * buffeting * amp(2.4 * drift(r, .32)) + cross + .25 * slots
    wind *= (.72 + .56 * gaussian(.24,.24,.31) + .36 * gaussian(1.59,.19,.27)
             + .42 * gaussian(6.23,.32,.52) + .72 * gaussian(7.72,.31,.53))
    wire = resonance(r, 214, 14, 31) + .38 * resonance(r, 437, 22, 46)
    wire *= .11 + .27 * gaussian(.37,.22,.32) + .33 * gaussian(1.5,.22,.25)
    close = balance(wind, .16) + point(wire, -.32)
    return shot(close, 0, -33.5) + shot(balance(wind, -.13), 2, -33)

def pipes():
    r = np.random.default_rng(219)
    hull = field(r, (19,-65, 32,-13, 48,0, 56,-4, 68,-2, 83,-5, 97,-1,
                     111,-6, 141,-4, 176,-8, 240,-10, 390,-15, 650,-33, 1700,-65), .82)
    casing = field(r, (35,-65, 108,-17, 161,-7, 216,-5, 251,0, 294,-6,
                       415,-7, 476,-2, 538,-7, 940,-12, 2100,-26, 8000,-60), .49, .27)
    drive = rotor(r, 48.4, .24, [(1,.39),(2,1),(3,.46),(5,.33),(9,.12)])
    x = hull + .37 * drive + .42 * casing * amp(1.55 * drift(r,.122))
    x *= amp(2.7 * drift(r, .57) + 1.45 * drift(r,.27) + 1.14 * drift(r,.056))
    # The same vibration reaches the far bank much later. Separate sample
    # histories at the edit prevent the two perspectives adding in phase.
    distant = delay(lowpass(x, 320), (560-16)/C) * (.45 + .72 * smooth((T - 3.03) / 2.21))
    deck = returns(balance(x, .11), [(6.15,.22,-.61),(11.84,.27,.42),
                                    (19.8,.12,.25),(29.54,.09,-.46)], 1400)
    deck *= (.77 + .19 * gaussian(6.20,.21,.34) + .31 * gaussian(6.97,.31,.35)
             + .43 * gaussian(8.52,.44,.56))
    return shot(distant, 1, -37.2) + shot(deck, 2, -28.9)

def vents():
    # The sound is at the outlets and in turbulent flow along the jet.
    # The mist shows its evolution. The mist makes no independent noise.
    r = np.random.default_rng(771)
    low = field(r, (20,-70, 50,-20, 89,-7, 150,-2, 260,0, 362,-4, 420,-1,
                    550,-6, 850,-12, 2000,-35, 5300,-65), .61)
    jet = field(r, (63,-60, 170,-22, 330,-9, 420,-6, 610,-1, 865,-4,
                    1240,-1, 1700,0, 2550,-3, 3830,-6, 5900,-12, 11200,-33,
                    15800,-58), .38)
    spray = field(r, (140,-62, 660,-28, 1380,-10, 2070,-6, 2930,-2, 4610,0,
                      6260,-2, 9450,-8, 13800,-19, 16700,-40), .23)
    low *= amp(1.89 * drift(r,.26) + 1.3 * drift(r,.037))
    jet *= amp(1.4 * drift(r,.136) + 1.6 * drift(r,.024) + 1.2 * drift(r,.005))
    spray *= amp(1.8 * drift(r,.095) + 1.3 * drift(r,.018) + 1.47 * drift(r,.003))
    # From the tower and from the bank, the same distant outlets are small.
    distant = low + .81 * jet + .27 * spray
    top = balance(delay(lowpass(distant, 3500), (61-41)/C), -.08)
    top *= .76 + .48 * gaussian(.41,.31,.47) + .22 * gaussian(2.05,.16,.34)
    bank = delay(lowpass(distant, 1350), (558-41)/C)
    bank *= .74 + .62 * gaussian(CUTS[0] + 15/24 + 558/C, .29, .46)
    # From the deck, north projects to screen right. At 41 m the 296 mm
    # lens sees about 5 m across. Wind projected across the view is 3.16 m/s.
    # Each turbulent region makes one pass. The outlet stays to the left.
    cover = CUTS[1] + 23/24 + 41/C
    crossing = (41 * 36 / 296) / 3.16
    fold = gaussian(cover-.140, .219, .287)
    core = gaussian(cover, .120, .170)
    clear = gaussian(CUTS[1] + 38/24 + 41/C, .154, .232)
    fray = CUTS[1] + 61/24 + 41/C
    thread = gaussian(fray, .26, .41)
    pan = -.50 + 1.04 * smooth(.5 + (T - cover)/crossing)
    leading = -.44 + .99 * smooth(.5 + (T - cover + .18)/crossing)
    trailing = -.32 + .85 * smooth(.5 + (T - fray + .22)/crossing)
    # High, fast edge first. The lower, hollow sound at the mouth of
    # the pipe swells a little later. Leave an opening behind the sheet.
    edge = gaussian(cover - .39, .142, .17)
    hollow = resonance(r, 373, 68, 74) + .61 * resonance(r, 643, 81, 136)
    hollow *= amp(2.7 * drift(r, .067) + 2.8 * drift(r, .018))
    base = balance(low, -.17) * (.57 + 1.17 * core - .22 * clear + .13 * thread)
    base += point(hollow, -.28) * (.13 + .55 * core)
    # Split the jet so the fast hiss can precede the heavier part of the
    # flow. Keep the leading edge, moving gas and fixed mouth distinct.
    dense = lowpass(jet, 1120)
    rush = jet * (.61 - .28 * clear - .38 * smooth((T-cover-.79)/.61))
    rush += 1.12 * (jet-dense) * fold + dense * (.40 * fold + 1.04 * core)
    rush = balance(rush, pan)
    fine = balance(spray, leading) * (.26 + .36 * edge + .09 * fold - .14 * clear)
    # A separate, thinner stream. The larger eddies die against the tower
    # while a ragged band of high frequencies carries into the water cut.
    wake = field(r, (130,-62, 480,-16, 850,-6, 1410,-2, 2130,-4, 3090,-1,
                     4950,0, 6410,-4, 9600,-13, 15400,-35, 17200,-56), .29)
    coarse = lowpass(wake, 2650)
    wisps = wake - coarse
    coarse *= amp(1.73 * drift(r,.096) + 1.63 * drift(r,.022))
    wisps *= amp(2.42 * drift(r,.044) + 2.14 * drift(r,.011) + 1.85 * drift(r,.002))
    # The fine end tears unevenly off the slower part of the stream.
    coarse *= .28 * smooth((T-fray+.82)/.59) + .92 * gaussian(fray-.095, .21, .34)
    wisps *= (.13 * thread + .67 * gaussian(fray-.07, .15, .08)
              + .98 * gaussian(fray+.21, .11, .28))
    wake = balance(coarse, trailing) + balance(wisps, trailing + .07)
    deck = returns(base + rush + fine + wake, [(4.7,.26,.5),(12.61,.21,-.47),
                                               (22.4,.18,.35),(38.55,.14,.61)], 2600)
    return shot(top, 0, -36.9) + shot(bank, 1, -41.7) + shot(scatter(deck, 'steel', .31), 2, -24.9)

def struck(t, modes, attack):
    """Inharmonic modes of a particular piece of metal, damped at the joint."""
    wavelet = sum(g * np.sin(TAU * f * t) * np.exp(-t / decay) for f,g,decay in modes)
    return wavelet * smooth(t / attack) * smooth((t[-1]-t) / .006)

def binding():
    """Short slips of woven tape across the tube before contact.
    Each pull speeds up, then catches again. A few threads slip together.
    """
    r = np.random.default_rng(2319)
    drag = np.zeros(N)
    t = local(.014)
    for at, span, level in [(.132,.089,1.), (.282,.044,.62), (.568,.035,.32),
                            (1.439,.050,.54), (1.578,.078,.78), (1.738,.069,.58)]:
        u = 0.
        while u < span:
            speed = .28 + .72 * np.sin(np.pi * u / span)**.68
            grain = air(r, (350,-48, 1060,-17, 2180,-5, 3600,0, 5200,-1,
                            7200,-6, 11500,-25, 16300,-58), len(t))
            grain *= smooth(t/.00031) * np.exp(-t/r.uniform(.00066,.0022))
            grain *= smooth((t[-1]-t)/.003)
            gain = level * speed * r.uniform(.56, 1.)
            place(drag, gain * grain, at+u)
            u += r.uniform(.0013,.0041) / speed
    return crest(drag,-18.8)

def keeper():
    r = np.random.default_rng(2318)
    # Slip against the tube. A flutter has an uneven succession of tight
    # creases, each shorter on the return. Two faster groups on the high arm.
    rub = air(r, (90,-55, 250,-21, 410,-9, 720,-4, 1110,-1, 1720,-2, 2610,0,
                  3240,-5, 4860,-4, 6500,-8, 9800,-15, 15000,-41))
    cloth = air(r, (35,-50, 105,-11, 207,0, 356,-2, 710,-8, 1650,-18, 4000,-52))
    folds = np.zeros(N)
    tube = np.zeros(N)
    for start, count, weight in [(.081,7,1.), (.534,3,.39), (1.393,5,.92),
                                  (1.714,3,.71), (6.23,4,.63), (7.61,7,.96), (8.21,3,.59)]:
        time = start
        for j in range(count):
            t = local(.124)
            strength = weight * r.uniform(.65,1.2) * np.sin(np.pi * (j + .6) / (count + .2))**.65
            edge = r.uniform(.003, .011)
            place(folds, strength * gaussian(.034, edge, r.uniform(.009,.022),t), time-.034)
            time += r.uniform(.029,.066)
    cloth = (.72 * cloth + rub * amp(2.3 * drift(r, .002))) * folds
    # The binding settles against the tube. The return presses a softer
    # face into the same metal and damps the first ring.
    contacts = [(.226,1.,0.), (.264,.49,1.), (1.661,.76,.34)]
    for i, (at, g, soft) in enumerate(contacts):
        t = local(.32)
        m = struck(t, [(362,.83,.027),(773,.66-.21*soft,.049),(1738,.31-.22*soft,.064),
                       (2674,.25-.10*soft,.029),(4156,.10,.018)], .00093+.00056*soft)
        m *= np.exp(-soft*t/.040)
        if i == 0:
            damp_at = contacts[1][0] - at - .002
            m *= 1 - .70*smooth((t-damp_at)/.012)
        edge = air(r,(80,-50, 470,-11, 980,0, 2310,-1, 5300,-5, 11000,-26,
                      14500,-57), len(t))
        m += .61 * edge * np.exp(-t/.0051) * smooth(t / .00044)
        place(tube, g * m, at)
    close = point(crest(cloth,-16.7) + binding() + crest(tube,-17), -.28, spacing=.06)
    close = returns(close, [(1.12,.21,.32),(2.69,.18,-.47),(5.2,.12,.57),
                             (9.43,.071,.12),(15.37,.038,-.57)], 5600)
    far = lowpass(cloth, 960)
    distant = returns(point(far, .23), [(13.7,.58,-.49),(21.8,.34,.52)], 710)
    return shot(scatter(close, 'sill', .14), 0) + shot(distant, 2, -57.6)

def ripple(t, f, life, rise, offset=0.):
    """An entrained air pocket. Increase the frequency as the neck closes."""
    b = life * .76
    cycles = f * ((1 + rise) * t + rise * b * np.expm1(-t/b))
    return (np.sin(TAU*cycles + offset) * smooth(t * f * 1.86) *
            np.exp(-t / life) * smooth((t[-1]-t) / .001))

BEADS = [(23,.184,2380,-11.9), (50,.196,3320,-16.4)]

def impact(frame, height):
    return (frame-1)/24 + np.sqrt(2 * height / 9.81) + 1.1 / C

def drops():
    r = np.random.default_rng(9708)
    steel = np.zeros(N)
    for frame, height, f, level in BEADS:
        # The break is silent. Time of flight to the plate, plus path to mic.
        at = impact(frame, height)
        t = local(.304)
        # The same plate driven at two positions along its edge. The second
        # bead hits a wetter patch nearer a node of the 902 Hz mode. A short
        # secondary load spreads the excitation as the rim flattens out.
        small = frame == 50
        coupling = (.44,.20,.41,.17,-.21,.13) if small else (.89,.63,.34,.32,.20,.12)
        modes = zip((421,902,1330,2181,3684,5530), coupling,
                    (.012,.018,.017,.016,.011,.008))
        body = struck(t, modes, .00033 if small else .00045)
        body += (.35 if small else .16) * delay(body, .00058 if small else .00031)
        splash = air(r, (80,-42, 380,-15, 840,-8, 1450,-4, 2760,0, 4250,-4,
                         7520,-5, 11200,-17, 15600,-46), len(t))
        body += splash * smooth(t/.00032) * (.87 * np.exp(-t/.0023) + .24 * np.exp(-t/.009))
        # Wet click, short rising cavity and a few spatter grains.
        if small:
            body += 1.08 * delay(ripple(t, f, .0033, .119), .00131)
            body += .52 * delay(ripple(t, .714*f, .0028, .18), .0059)
        else:
            body += 1.42 * delay(ripple(t, f, .0049, .17), .0022)
        for j in range(6 if small else 10):
            tiny = ripple(t, r.uniform(1800,6700), r.uniform(.0011,.0037), r.uniform(.04,.21))
            start = r.uniform(.002,.022)
            body += r.uniform(.14,.29) * np.exp(-start/.022) * delay(tiny, start)
        place(steel, crest(body,level), at)
    x = point(steel, .19, spacing=.06)
    close = returns(x, [(.92,.26,-.46),(1.76,.21,.28),(2.95,.14,-.2),
                        (4.6,.11,-.63),(8.39,.073,.45),(12.2,.046,.29)], 6150)
    return shot(scatter(close, 'sill', .19), 0)

def channel():
    r = np.random.default_rng(6891)
    # Little pressure changes at the bank, then the papery top of a ripple
    # folding over. Each has its own crest direction, subsidiary lips and tail.
    swell = field(r, (21,-65, 53,-16, 87,-5, 145,0, 260,-2, 445,-4,
                      830,-9, 1450,-21, 3200,-45), .42, -.12)
    lace = field(r, (86,-60, 240,-19, 510,-7, 1030,-1, 1470,-3, 2100,-1,
                     3400,-4, 5400,-6, 7650,-13, 12000,-28, 15000,-50), .19, -.1)
    swell *= amp(1.77 * drift(r, .21) + 1.66 * drift(r, .032))
    lace *= amp(2.27 * drift(r, .19) + 2.16 * drift(r, .023) + 1.97 * drift(r, .003))
    # The bank is long relative to the spacing of the wavelets. Low pressure
    # is broad. Little breaks along the grass line have individual directions,
    # with a quieter lap a few metres further down the same stretch of bank.
    bank = np.random.default_rng(6892)
    wash = field(bank, (43,-58, 183,-17, 354,-9, 560,-4, 1060,0, 1750,-3,
                        2650,-6, 4620,-12, 7200,-27, 12500,-51), .24, .17)
    wash *= amp(2.41 * drift(bank, .048) + 1.62 * drift(bank, .007))
    body = np.full((2, N), .39)
    tops = np.full_like(body, .13)
    recess = np.full_like(body, .15)
    eddies = np.zeros_like(body)
    # time, position, relative size, recession time
    waves = [(2.36,.36,.67,.19), (2.79,-.46,.81,.24), (3.10,-.16,.55,.15),
             (3.48,.38,.78,.23), (3.90,-.67,.47,.14), (4.20,-.38,.48,.21),
             (5.02,.31,.69,.21), (5.34,-.27,.91,.29), (5.79,-.60,.5,.19)]
    for at, side, size, tail in waves:
        body += size * np.sqrt([[1-.38*side], [1+.38*side]]) * gaussian(at-.04, tail*.44, tail)
        lip_side = .57 * side + bank.uniform(-.35,.35)
        tops += .43 * size * np.sqrt([[1-lip_side], [1+lip_side]]) * gaussian(
            at + bank.uniform(.022,.103), tail*.19, tail*.74)
        downstream = .38 * side + bank.uniform(-.53,.53)
        recess += .51 * size * np.sqrt([[1-downstream], [1+downstream]]) * gaussian(
            at + bank.uniform(.073,.196), tail*.36, tail*.91)
        for j in range(r.integers(7,15)):
            fold = at + r.normal(0.,.033) + r.exponential(tail*.46)
            scale = size * r.uniform(.49, .97) * np.exp(-abs(fold-at)/tail)
            p = bank.uniform(-.33,.33) + .88 * side
            tops += .19 * scale * np.sqrt([[1-p], [1+p]]) * gaussian(fold, .006, r.uniform(.014,.058))
            # A small family of collapsing bubbles at each turning lip.
            droplets = np.zeros(round(.24 * SR))
            f0 = np.exp(r.uniform(np.log(340), np.log(2060)))
            for _ in range(r.integers(10,38)):
                f = np.clip(r.lognormal(np.log(f0), .59), 195, 6600)
                life = r.uniform(3.3, 7.4) / (f + 210)
                t = local(.001 + 5 * life)
                grain = ripple(t, f, life, r.uniform(.032,.24), r.uniform(0,TAU))
                start = min(len(droplets), round((.003 + r.exponential(.014)) * SR))
                stop = min(start + len(grain), len(droplets))
                droplets[start:stop] += grain[:stop-start] * scale * r.uniform(.49,.99)
            place(eddies, point(droplets, p), fold-.003)
    # A few bigger pockets as a wavelet withdraws from the grass stems.
    # Use the same small wet attack as the sill drops, an octave or two down.
    pockets = np.zeros_like(eddies)
    for at, side, freq, g in [(3.042,-.43,337,.94), (3.646,.38,458,.78),
                              (3.712,.26,616,.48), (5.13,.4,328,.62), (5.465,-.25,402,.86)]:
        t = local(.138)
        lip = ripple(t, freq, .015, .36)
        for _ in range(9):
            v = ripple(t, freq*r.uniform(1.23,4.62), r.uniform(.004,.009), r.uniform(.08,.26))
            lip += r.uniform(.22,.52) * delay(v, r.uniform(.001,.025))
        place(pockets, point(lip,side) * g, at)
    water = body * swell + recess * wash + tops * lace
    water += .36 * unit_range(eddies, 1) + .165 * unit_range(pockets, 1)
    return shot(returns(water, [(2.31,.11,.23),(6.97,.078,-.45)], 3300), 1, -31.6)

def unit_range(x, i):
    return x / rms(x[:, PLAY][:, SHOTS[i]])

def cordgrass():
    r = np.random.default_rng(167)
    breath = field(r, (23,-61, 60,-17, 110,-5, 172,-2, 274,0, 450,-2, 694,-6,
                       1170,-7, 1760,-13, 3470,-23, 6200,-44), .27, .13)
    blades = field(r, (85,-70, 260,-27, 645,-12, 1180,-9, 1840,-6,
                       2800,-3, 4100,0, 5700,-3, 8500,-4, 11300,-12, 15100,-28), .18, .41)
    bend = .58 + .62 * gaussian(3.07,.18,.37) + .21 * gaussian(4.,.28,.33)
    bend += .79 * gaussian(5.33,.4,.32)
    breath *= amp(1.6 * drift(r,.14) + 1.2 * drift(r,.051))
    blades *= amp(2.6 * drift(r,.04) + 2.9 * drift(r,.009) + 1.9 * drift(r,.0015))
    blades *= .53 + .49 * drift(r,.146)
    # The gust travels from the nearer stand on the right to the left patch.
    sweep = np.stack([delay(bend, .174), bend])
    fray = np.zeros_like(blades)
    for a, b, p in [(2.93,3.42,.68),(3.19,3.60,-.51),(3.86,4.09,.21),
                    (4.98,5.33,.46),(5.24,5.61,-.29)]:
        for _ in range(r.integers(9,19)):
            t = local(.062)
            tick = air(r,(220,-60, 1160,-14, 2260,0, 4150,-1, 6200,-5,
                          9600,-14, 14100,-29),len(t))
            tick *= gaussian(.014, r.uniform(.001,.005), r.uniform(.004,.012),t)
            tick *= smooth(t/.002) * smooth((t[-1]-t)/.004)
            place(fray, point(tick, p) * r.uniform(.42,.81), r.uniform(a,b))
    return shot((breath + .58*blades + .72*fray) * sweep, 1, -34.0)

CALLS = [(29,226,.241,-.24,-25.8), (36,269,.188,-.09,-29.9)]

def flight():
    # Two distant, rough contacts. The first catches high, the shorter
    # answer starts half open and breaks downwards under less pressure.
    r = np.random.default_rng(1776)
    calls = np.zeros((2,N))
    for i, (frame, dist, length, pan, level) in enumerate(CALLS):
        t = local(length)
        u = t / length
        if i == 0:
            pitch = 461 + 167*smooth(u/.26) - 206*smooth((u-.34)/.54)
            pressure = smooth(u/.20) * smooth((1-u)/.54) * (1 - .23*smooth((u-.32)/.32))
            rasp = .19 + .34 * smooth((u-.29)/.35)
        else:
            pitch = (534 + 41*smooth(u/.14) - 59*smooth((u-.14)/.25)
                     - 83*smooth((u-.39)/.09) + 22*smooth((u-.57)/.21))
            pressure = smooth(u/.15) * smooth((1-u)/.48)
            pressure *= 1 - .44*gaussian(.42,.044,.072,u)
            rasp = .47 - .27 * smooth((u-.41)/.34)
        pitch *= 1 + .062*drift(r,.013,t) + .048*drift(r,.002,t)
        phi = phase(pitch)
        # The strongest partial moves from the second towards the third
        # as the pitch drops through the same broad throat resonance.
        high = smooth((pitch - 420.) / 225.)
        reed = .61*np.sin(phi) + (.51+.42*high)*np.sin(2*phi+.18)
        reed += (.96-.35*high)*np.sin(3*phi+.9)
        reed += .38*np.sin(4*phi+.23) + .25*np.sin(5*phi+1.6)
        rough = air(r, (190,-45, 550,-13, 920,-4, 1550,0, 2200,-3,
                        3240,-16, 4900,-47),len(t))
        tremor = .81 + rasp*np.sin(.5*phi + 1.3*drift(r,.009,t)) + .22*drift(r,.004,t)
        voice = tremor * reed * pressure + (.51 - .12*pressure) * rough
        voice *= smooth(u/.10) * smooth((1-u)/.33) * (1 + .24*drift(r,.025,t))
        voice = lowpass(voice, 2380 if i == 0 else 2020)
        at = CUTS[0] + (frame-1)/24 + dist/C
        place(calls, point(crest(voice,level),pan), at)
    return shot(returns(calls, [(1.63,.33,.11),(10.1,.19,-.36),(21.8,.11,.54),
                               (29.72,.09,-.45),(39.1,.052,.42)], 1650), 1)

def build():
    return {
        'Coastal air': coastal_air(),
        'Electric plant': plant(),
        'Webbing': keeper(),
        'Drops on lip': drops(),
        'White room air': room(),
        'Wind in steel': steel_wind(),
        'Channel': channel(),
        'Cordgrass': cordgrass(),
        'Marsh flight': flight(),
        'Service pipes': pipes(),
        'Skirt vents': vents(),
    }

def bands(x):
    # Parseval weighting of the positive-frequency half, incl. both channels.
    f = np.fft.rfftfreq(x.shape[1], 1 / SR)
    energy = np.sum(abs(np.fft.rfft(x))**2, axis=0)
    energy[0] *= .5
    if x.shape[1] % 2 == 0:
        energy[-1] *= .5
    return np.bincount(np.digitize(f, (200, 2000)), weights=energy) * 100 / energy.sum()

def report(audio, stems):
    notes = HERE / 'SOUNDNOTES.md'
    marker = '## Measurements'
    preamble = notes.read_text().split(marker)[0].rstrip() if notes.exists() else '# The white room'
    lines = [preamble, '', marker, '',
        f'Read back from ambience.wav, {LENGTH/SR:.3f} s · {SR:,} Hz · stereo PCM16 · '
        f'{LENGTH:,} sample frames · {audio.size:,} channel samples.',
        'The sound brief specifies 8.833 s exactly. This ends 16 sample frames (0.333 ms) '
        'before 212 picture frames at 24 fps. Both ends run at full level for the editor.',
        '',
        'Levels use a full-scale reference of 32768. Peak takes the larger absolute sample '
        'of the two channels. RMS averages power over both. Correlation is Pearson r.',
        '',
        '| Interval | Peak dBFS | RMS dBFS | L/R r |',
        '|---|---:|---:|---:|']
    selections = [('Whole', slice(None))] + [(f'S{i+1}', s) for i, s in enumerate(SHOTS)]
    for i in range(0, LENGTH, SR):
        j = min(i + SR, LENGTH)
        selections.append((f'{i/SR:g}–{j/SR:g} s', slice(i, j)))
    for name, s in selections:
        u = audio[:, s]
        corr = np.corrcoef(u)[0,1]
        lines.append(f'| {name} | {db(peak(u)):.2f} | {db(rms(u)):.2f} | {corr:.3f} |')
    lines += ['', '### Layer RMS in dBFS', '',
        'Measured after perspective, reflections and crossfades, before 16-bit dither. '
        'The first and last 24 ms at an edit can contain sound from the adjacent shot. '
        'An em dash marks levels below −150 dBFS.', '',
        '| Source | S1 | S2 | S3 |', '|---|---:|---:|---:|']
    levels = {}
    for name, stem in stems.items():
        vals = np.array([db(rms(stem[:,s])) for s in SHOTS])
        levels[name] = vals
        cells = [f'{v:.2f}' if v > -150 else '—' for v in vals]
        lines.append('| ' + name + ' | ' + ' | '.join(cells) + ' |')
    gap = np.max(list(levels.values()), axis=0) - levels['Coastal air']
    lines += ['','The continuous coastal bed sits ' + ', '.join(f'{g:.1f}' for g in gap) +
              ' dB below the strongest layer in S1, S2 and S3 respectively.', '',
              '### Energy by frequency', '',
              'Both channels, summed squared Fourier magnitudes. Boundary frequencies count towards the upper band.',
              '', '| Interval | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz |',
              '|---|---:|---:|---:|']
    for name, s in selections[:4]:
        lines.append(f'| {name} | ' + ' | '.join(f'{v:.2f}%' for v in bands(audio[:,s])) + ' |')
    lines += ['', '### Edits', '', '48 ms smooth equal-power crossfades centred on the cuts. '
              'Unbroken sources interpolate gain and direction without doubling. '
              'The maximum step searches both channels within ±100 ms of each edit. '
              'The last column compares just the pair straddling the cut.', '',
              '| Cut | Largest step | PCM counts | Channel | Step time | At cut |',
              '|---|---:|---:|---:|---:|---:|']
    delta = np.abs(np.diff(audio, axis=1))
    for c in BOUNDS[1:-1]:
        start = c - SR // 10
        d = delta[:, start:c + SR // 10]
        ch, j = np.unravel_index(np.argmax(d), d.shape)
        val = d[ch,j]
        lines.append(f'| {c/SR:.3f} s | {val:.6f} FS | {val*32768:.0f} | {"LR"[ch]} '
                     f'| {(start+j+1)/SR:.6f} s | {delta[:,c-1].max():.6f} FS |')
    width = SR // 20
    power = np.mean(audio**2, axis=0)
    cumulative = np.r_[0., np.cumsum(power)]
    floor = db(np.sqrt(np.min(cumulative[width:] - cumulative[:-width]) / width))
    mono = db(rms(audio.mean(axis=0))) - db(rms(audio))
    lines += ['', f'The quietest sliding 50 ms is {floor:.2f} dBFS RMS. '
              f'The first and last 50 ms measure {db(rms(audio[:,:width])):.2f} and '
              f'{db(rms(audio[:,-width:])):.2f} dBFS. '
              f'The mono fold (L + R)/2 changes overall RMS by {mono:+.2f} dB.', '']
    lines += ['### Sync and distance', '',
              'Timing uses the first sample of picture frame 1 as zero and assumes sound travels at 346 m/s. '
              'The fall distances are estimates. The lip shares short reflections with the doorway and keeper.', '']
    for frame, h, _, _ in BEADS:
        at = impact(frame, h)
        k = round(at * SR)
        touch = stems['Drops on lip'][:,k:k + round(.045*SR)]
        lines.append(f'- The drop leaves the flange on S1 frame {frame} at {(frame-1)/24:.3f} s. '
                     f'It falls {100*h:.1f} cm. The strike arrives at {at:.3f} s '
                     f'and peaks at {db(peak(touch)):.2f} dBFS.')
    lines.append(f'- S2 frame 16 shows the first swell. The vent reaches the bank about '
                 f'{558/C:.2f} s later at {CUTS[0] + 15/24 + 558/C:.3f} s.')
    for frame, dist, *_ in CALLS:
        arrival = CUTS[0] + (frame-1)/24 + dist/C
        lines.append(f'- A bird calls on S2 frame {frame}, {dist} m out. '
                     f'The sound reaches the bank at {arrival:.3f} s.')
    lines += ['', 'The S3 figures use 160 ms windows centred on each cue’s arrival at the deck, '
              '41 m from the vent. The difference between channels follows the northward drift.', '',
              '| S3 cue | Arrival | Vent RMS | Louder side |', '|---|---:|---:|---:|']
    half = round(.08 * SR)
    vents = stems['Skirt vents']
    for frame, label in [(9,'Both windows'),(24,'Covered'),(39,'Open again'),(62,'Last wisp')]:
        at = CUTS[1] + (frame-1)/24 + 41/C
        k = round(at * SR)
        v = vents[:, k-half:k+half]
        side = db(rms(v[0])) - db(rms(v[1]))
        lines.append(f'| {frame} · {label} | {at:.3f} s | {db(rms(v)):.2f} dBFS '
                     f'| {"Left" if side>0 else "Right"} by {abs(side):.1f} dB |')
    energy = np.r_[0., np.cumsum(np.mean(vents[:, SHOTS[2]]**2, axis=0))]
    loudest = np.argmax(energy[2*half:] - energy[:-2*half])
    centre = CUTS[1] + (loudest + half) / SR
    lines += ['', f'The strongest 160 ms of the vent in S3 centres on {centre:.3f} s.', '']
    tmp = notes.with_suffix('.md.tmp')
    tmp.write_text('\n'.join(lines))
    os.replace(tmp, notes)
    print('\n'.join(lines[2:]))

def render():
    stems = {name: x[:, PLAY] for name, x in build().items()}
    mix = sum(stems.values())
    assert mix.shape == (2, LENGTH) and np.isfinite(mix).all()
    assert peak(mix) < amp(-3.05), 'Rebalance the sources before printing.'
    r = np.random.default_rng(19690716)
    dither = r.random(mix.shape) - r.random(mix.shape)
    data = np.rint(mix * 32768 + dither).T.astype('<i2')
    path = HERE / 'ambience.wav'
    temp = path.with_suffix('.wav.tmp')
    with wave.open(str(temp), 'wb') as sound:
        sound.setparams((2, 2, SR, LENGTH, 'NONE', 'not compressed'))
        sound.writeframes(data.tobytes())
    with wave.open(str(temp), 'rb') as sound:
        assert sound.getparams()[:4] == (2, 2, SR, LENGTH)
        result = np.frombuffer(sound.readframes(LENGTH), '<i2').reshape(-1,2).T / 32768.
    assert result.shape == mix.shape and peak(result-mix) < 1.51 / 32768
    assert -.2 < np.corrcoef(result)[0,1] < .9
    os.replace(temp, path)
    report(result, stems)

if __name__ == '__main__':
    render()
