"""Nose to nose, scene D. Run with Blender's standalone Python and NumPy.

The ear is always in Columbia. The edits change the balance of the ventilation,
the lines in the walls and the local structure exciting the pressure vessel.
There is no microphone in space. All times other than contact microstructure
are on the picture clock. Run from any directory.
"""
from pathlib import Path
import wave

import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48000
N = SR * 23417 // 1000
SPF = SR // 24
LENGTHS = (70, 105, 70, 71, 185, 61)
STARTS = np.cumsum([0, *LENGTHS[:-1]]) * SPF
CUTS = STARTS[1:]
SHOTS = tuple(slice(a, b) for a, b in zip(STARTS, [*CUTS, N]))
TAU = np.pi * 2
XF = 2304  # 48 ms, centred on picture cuts


def at(shot, frame):
    """Seconds at the leading edge of a local frame, counting from 1."""
    assert 1 <= frame <= LENGTHS[shot - 1]
    return (STARTS[shot - 1] + (frame - 1) * SPF) / SR


def amp(db):
    return 10. ** (db / 20.)


def rms(x):
    return np.sqrt(np.mean(x * x, dtype=np.float64))


def unit(x):
    return x / rms(x)


def ease(x):
    x = np.clip(x, 0., 1.)
    return x * x * (3. - 2. * x)


def drift(rng, n, spacing):
    """A smooth curve through irregularly spaced random values."""
    knots = [-spacing * rng.random()]
    while knots[-1] < n / SR:
        knots.append(knots[-1] + rng.uniform(.45, 1.65) * spacing)
    y = rng.uniform(-1, 1, size=len(knots))
    i = np.interp(np.arange(n) / SR, knots, np.arange(len(knots)))
    j = i.astype(int)
    return y[j] + (y[j + 1] - y[j]) * ease(i - j)


def colour(rng, n, lo, hi, slope=0., modes=()):
    """New filtered excitation. Each (Hz, half width, gain) is a broad pole."""
    m = 1 << (n - 1).bit_length()
    bins = np.fft.rfftfreq(m, 1 / SR)
    bins[0] = 1.
    # Third order at the bottom, fifth at the top. Tilt in the passband.
    h = (bins / lo) ** slope / np.sqrt((1 + (lo / bins)**6) * (1 + (bins / hi)**10))
    if modes:
        form = np.ones_like(bins)
        for freq, width, gain in modes:
            form += gain / (1. + ((bins - freq) / width)**2)
        h *= form
    h[0] = 0.
    h *= 1. - ease((bins - 13000) / 7000)
    return unit(np.fft.irfft(np.fft.rfft(rng.standard_normal(m)) * h)[:n])


def ride(values):
    """Keep the source continuous and interpolate its perspective in amplitude."""
    track = np.repeat(values, np.diff([*STARTS, N])).astype(float)
    s = .5 - .5 * np.cos(np.linspace(0, np.pi, XF))
    for cut, a, b in zip(CUTS, values, values[1:]):
        track[cut-XF//2:cut+XF//2] = a + (b-a)*s
    return track


def field(rng, lo, hi, tilt, modes, diffuse, mod):
    """Common excitation plus independent, filtered left and right returns."""
    signals = [colour(rng, N, lo, hi, tilt, modes) for _ in range(3)]
    f = np.column_stack(signals[1:]) * np.sqrt(diffuse)
    f += signals[0][:, None] * np.sqrt(1. - diffuse)
    f *= (1 + mod * drift(rng, N, .43) + .08 * drift(rng, N, .074))[:, None]
    return f


def perspective(low, high, level, detail, pan, detail_pan):
    # Different balances below/above the body of each machine. The pump does
    # not stop and restart to make a cut. Only its transmission path changes.
    g = ride(amp(np.array(level)))
    d = ride(amp(np.add(level, detail)))
    p, q = ride(pan), ride(detail_pan)
    x = np.empty((N, 2))
    for k, sign in enumerate((-1, 1)):
        x[:, k] = np.sqrt(1 + sign*p) * low[:, k]*g
        x[:, k] += np.sqrt(1 + sign*q) * high[:, k]*d
    return x


def cabin():
    rng = np.random.default_rng(107)
    # Soft return through the grille, with a little air above the first bend.
    air = field(rng, 137, 785, -.72, [(268, 56, .9), (482, 122, .5)], .72, .11)
    lip = field(rng, 623, 4850, -.82, [(1140, 117, .9), (2460, 370, .5)], .88, .16)
    # The low wash fills the cabin. Put the grille across from the pilot's
    # hand during the approach to give the correction some clear space.
    return perspective(air, lip, [-45.1, -47.5, -48.4, -44.9, -44.8, -46.2],
                       [-10, -14, -15, -8.5, -5.5, -12],
                       [.10, -.09, -.14, -.13, -.09, -.025],
                       [.17, -.23, -.27, -.34, -.25, -.13])


def pump():
    rng = np.random.default_rng(506)
    # Irregular bearing pressure heard through the longerons. A weak wandering
    # shaft line and motor doublet sit inside the broader bearing spectrum.
    body = field(rng, 65, 242, -.48, [(96, 13, 1.3), (167, 23, 1.8)], .42, .22)
    bearing = field(rng, 223, 1280, -.93, [(362, 25, .9), (543, 45, .75)], .58, .20)
    phi = np.cumsum(89.35 + .42*drift(rng, N, 1.3) + .09*drift(rng, N, .144)) * TAU/SR
    pair = .39*np.sin(phi) + .24*np.sin(phi*1.006 + 2.1) + .18*np.sin(2*phi + 1.2)
    body += (pair * (1 + .28*drift(rng, N, .75)))[:, None]
    bearing += (.27*np.sin(4 * phi + .6) + .14*np.sin(4.018*phi))[:, None]
    # The supports carry the low vibration across the cabin. Only the
    # light bearing noise follows the pump all the way to screen right.
    return perspective(body, bearing, [-47.6, -46.6, -46.0, -47.0, -49.1, -45.2],
                       [-12, -13, -10, -11, -8, -13],
                       [-.15, .06, .075, .11, .065, .055],
                       [-.29, .24, .41, .34, .25, .23])


# Short events use separate local clocks. No circular delays in the stereo paths.
def clock(span):
    return np.arange(round(span * SR)) / SR


def put(layer, t0, source, level, reference=None):
    """Add a stereo gesture with specified peak dBFS, or RMS over a reference."""
    start = round(t0 * SR)
    stop = min(start + len(source), N)
    gain = amp(level) / (np.max(np.abs(source)) if reference is None
                         else rms(source[reference]))
    layer[max(start, 0):stop] += gain * source[max(-start, 0):stop-start]


def blank():
    return np.zeros((N, 2))


def arrival(x, lag):
    """All-pass arrival delay in samples, strongest at low frequencies.

    A pure delay on one channel creates deep notches in a mono sum. Give
    both channels a small common delay at low frequencies, adding the
    interaural difference only on the far side. At high frequencies the
    phases converge and level carries the direction.
    """
    delay = 2.1 + lag
    q = (delay-1) / (delay+1)
    # First-order all-pass recurrence y[i] = x[i-1] - q*x[i] + q*y[i-1].
    # Unroll in powers of two for NumPy. By 256 samples the tail is negligible.
    y = -q * x
    y[1:] += x[:-1]
    for k in (1, 2, 4, 8, 16, 32, 64, 128):
        if np.ndim(q):
            y[k:] += q[k:] * y[:-k]
            q[k:] *= q[:-k]
        else:
            y[k:] += q * y[:-k]
            q *= q
    return y


def point(x, pan, walls=.16):
    """Localise one point on the pressure vessel.

    Small interaural delay, then different short, darker returns from the
    lining. Keep the returns low for a part heard against the tunnel.
    """
    y = np.zeros((len(x), 2))
    reflected = np.convolve(x, (1/16, 4/16, 6/16, 4/16, 1/16), mode='same')
    for side, sign in enumerate([-1, 1]):
        direct = x * np.sqrt(1 + sign * pan)
        lag = np.maximum(0., -sign * pan * SR * .00051)
        y[:, side] = arrival(direct, lag)
        for delay, scale in (((141, .95), (279, -.56), (477, .37)) if not side
                             else ((87, .87), (312, .62), (528, -.38))):
            y[delay:, side] += walls * scale * reflected[:-delay]
    return y


def ring(rng, t, bank, attack, spread=.018):
    """Damped inharmonic flexural modes driven by the same force impulse.

    Each row holds centre frequency, decay time in seconds to 1/e and
    relative amplitude. Split pairs give incomplete cancellations as a
    vibration dies. A very small change in tension follows the initial load.
    """
    x = np.zeros_like(t)
    for freq, tau, gain in bank:
        q = t[:round(tau*8*SR)]
        f = freq * rng.uniform(.995, 1.005)
        a = q / tau
        phase = TAU*f*(q + .003*tau*(1-np.exp(-3*a)))
        split = rng.uniform(.4, 1.4)*spread
        phi = rng.uniform(-.7, .7)
        response = (np.sin(phase + phi)
                    + .31*np.sin(phase*(1 + split) - phi)*np.exp(-.36*a))
        x[:len(q)] += gain*amp(rng.uniform(-2., 1.5))*np.exp(-a)*response
    return x * ease(t / attack)


def relax(t, x):
    # Pressure returns to equilibrium as the fitting unloads. Give each
    # short impulse zero net area to avoid piling up a DC offset in a run.
    tau = min(.029, t[-1]/9)
    tail = t*np.exp(-t/tau) * ease((t[-1]-t)/tau)
    return x - tail*(x.sum()/tail.sum())


def impact(rng, bank, lo, hi, tau, attack, grit=.7):
    """A yielding surface, a small hard core, then the metal around it."""
    t = clock(max(row[1] for row in bank)*7.6 + .02)
    shell = ring(rng, t, bank, attack)
    rough = colour(rng, len(t), lo, hi, -.45)
    edge = colour(rng, len(t), hi*.56, min(hi*2.1, 8200), -.29)
    impulse = rough*np.exp(-t/tau) + .32*edge*np.exp(-t/(tau*.24))
    return relax(t, (shell + grit*impulse*ease(t / attack)) * ease((t[-1]-t)/.018))


def driven_metal(rng, forcing, bank):
    """Impulse response of a fitting excited repeatedly under load."""
    t = clock(8 * max(tau for _, tau, _ in bank))
    response = relax(t, ring(rng, t, bank, .00021) * ease((t[-1]-t)/.008))
    n = 1 << (len(forcing) + len(response) - 2).bit_length()
    answer = np.fft.irfft(np.fft.rfft(forcing, n)*np.fft.rfft(response, n), n)
    return unit(answer[:len(forcing)])


def j2():
    rng = np.random.default_rng(25003)
    layer = blank()
    t0 = -.23
    t = clock(2.64)
    n = len(t)
    u = t + t0 - at(1, 36)
    # Very much in progress at the splice. Pressure collapses in less than
    # seven frames. The faster fluctuations go first, the loaded metal last.
    drive = 1 + .19*drift(rng, n, .14) + .13*drift(rng, n, .026)
    body = colour(rng, n, 31, 134, -.52, [(46, 8, .7), (87, 13, .7)])
    mid = colour(rng, n, 94, 365, -.48, [(143, 14, 1.5), (228, 17, 1.)])
    valve = colour(rng, n, 315, 1380, -.78, [(464, 28, 1.4), (879, 34, 1.)])
    drive *= 1 - ease((u-.009)/.21)
    body *= drive * (1 - .14*ease(u/.07))
    mid *= drive * (1 + .22*drift(rng, n, .042)) * (1 - ease(u/.125))
    valve *= drive * (1 + .48*drift(rng, n, .028)) * (1 - ease(u/.089))
    x = point(body, -.04) + .52*point(mid, .28) + .23*point(valve, -.35)
    # Two different thin panels answer the same vibration, mostly in the mids.
    for pan, mode in [(-.56, 326), (.57, 538)]:
        vibration = colour(rng, n, 112, 1820, -.73,
                           [(mode, 19, 1.7), (mode*2.34, 64, 1.2)])
        vibration *= drive * (1 + .4*drift(rng, n, .047))
        x += .32 * point(vibration, pan)
    # Only the biggest excursions bring adjacent pieces of hardware into
    # contact. Use the actual vibration to find contact times and speeds.
    hardware = np.random.default_rng(1617)
    for side in (-1, 1):
        excursion = side*body + .24*mid - 1.22 - .24*drift(hardware, n, .078)
        hits = np.flatnonzero((excursion[:-1] < 0) & (excursion[1:] >= 0))
        taps = np.zeros(n)
        taps[hits] = np.diff(excursion)[hits]*amp(hardware.uniform(-5, 0, len(hits)))
        edge = driven_metal(hardware, taps, [
            (459, .0076, .67), (728+side*48, .009, .74), (1249, .0065, .65),
            (2196+side*153, .0051, .71), (3284, .0034, .48), (4860, .0022, .36)])
        x += .067*point(edge*drive, side*.62, .21)
    put(layer, t0, x, -22, slice(round(-t0*SR), round((1.45-t0)*SR)))
    # Pressure relief through the truss. No plume or exterior tail.
    recoil = impact(rng, [(43, .054, .92), (73, .037, .44), (139, .026, .42),
                          (227, .038, .15)], 47, 343, .032, .008, .48)
    put(layer, at(1, 36)+.089, point(recoil, .05), -17)
    return layer


def capture():
    """A small, stiff nose abruptly loads a very large, compliant structure."""
    rng = np.random.default_rng(1898)
    event = blank()
    zero = at(5, 36)
    # Three claws on the same small head. Keep their first movements
    # together on the right. Store their combined drive before panning.
    claw = [(384, .019, .62), (613, .013, .76), (1117, .024, .48),
            (1793, .009, .57), (2902, .008, .48), (4374, .005, .21)]
    drive = np.zeros(round(.46*SR))
    for delay, pan, peak in [(0, .31, -13), (.0047, .13, -16),
                             (.0122, .05, -17.8)]:
        dog = impact(rng, claw, 610, 4480, .007, .00045, 1.3)
        put(event, zero + delay, point(dog, pan, .076), peak)
        j = round(delay*SR)
        drive[j:j+len(dog)] += dog * amp(peak) / np.max(abs(dog))

    # A dull compact knock felt in the hatch. Two different load paths
    # couple as the head catches, giving weight without a long bass note.
    root = [(74, .073, 1.32), (126, .059, 1.), (204, .044, .74),
            (267, .024, .66), (409, .033, .35), (828, .016, .43)]
    well = [(102, .056, .95), (175, .073, .58), (324, .048, .63),
            (544, .042, .43), (954, .034, .28), (1437, .016, .18)]
    load = impact(rng, root, 75, 744, .03, .002, 1.17)
    answer = impact(rng, well, 126, 1080, .022, .009, 1.22)
    put(event, zero+.0022, point(load, .11, .125), -6)
    put(event, zero+.008, point(answer, -.40, .092), -9.5)

    # Let the receiving cone and ribs respond to the actual three claw
    # contacts, heard back through the head. The hatch takes the bass.
    rim = driven_metal(np.random.default_rng(6441), drive, [
        (359, .047, .57), (508, .049, .74), (721, .039, .77),
        (947, .027, .59), (1189, .016, .46), (1504, .012, .38)])
    rim *= ease(np.arange(len(rim))/(.032*SR))
    put(event, zero+.005, point(rim, -.64, .103), -15.5)

    # The spring force takes a moment to reach the strut feet. The
    # higher-frequency flex is gone well before the motion dies at f48.
    t = clock(.76)
    flex = ring(rng, t, [(52, .096, .91), (97, .068, .33),
                         (168, .084, .33), (303, .051, .32)], .008)
    flex += .51*colour(rng, len(t), 54, 401, -.78)*ease(t/.006)*np.exp(-t/.056)
    put(event, zero+.015, point(relax(t, flex), -.07), -13.4)
    event *= amp(-4.7) / np.max(np.abs(event))
    return event


def sleeve_response(rng, travel, forcing):
    """Shortening shaft under an uneven rubbing force.

    Read a damped tube response on a clock that runs faster as the free
    length decreases. The bending frequencies vary as inverse length squared.
    Keep the modes broad, with no sustained tones.
    """
    tick = np.cumsum((1 - .237*travel)**-2) - 1
    grid = np.arange(int(tick[-1])+2)
    drive = np.interp(grid, tick, forcing)
    response = driven_metal(rng, drive, [
        (191, .0068, .76), (334, .0058, .81), (525, .0037, 1.),
        (793, .0022, .81), (1211, .0019, .56), (1762, .0011, .45)])
    return unit(np.interp(tick, grid, response))


def draw_in():
    """Damp the sway in the guide, then make one pressure stroke."""
    rng = np.random.default_rng(290)
    layer = blank()
    zero = at(5, 36)
    length = at(5, 180) - zero
    t = clock(length)
    n = len(t)
    # Reverse the load in the guide twice. On each pass the head stays
    # engaged. A little friction is audible in the tail of the first knock.
    flex_rng = np.random.default_rng(184)
    for start, span, pan, level in [(.115, .145, -.29, -37.7),
                                    (.313, .173, .19, -42.8)]:
        q = clock(span)
        give = ease(q/(span*.35)) * ease((span-q)/(span*.65))
        give *= .92 + .29*drift(flex_rng, len(q), .017)
        rub = colour(flex_rng, len(q), 118, 710, -.59,
                     [(178, 26, .8), (312, 23, 1.), (541, 43, .66)])
        rub += .25*colour(flex_rng, len(q), 597, 1840, -.51)
        put(layer, zero+start, point(rub*give, pan, .077), level, slice(len(q)))

    # Space the little slips along the 290 mm stroke. As the motion eases
    # they spread out in time.
    stroke = ease((t-.39)/.39) * ease((length-t)/.53)
    speed = stroke * (1. + .26*drift(rng, n, .57) + .14*drift(rng, n, .13))
    travel = np.cumsum(speed)
    travel /= travel[-1]
    mm = travel * 290
    surface = np.random.default_rng(6440)
    ridges = np.cumsum(surface.lognormal(np.log(.068), .68, 6300))
    hits = np.searchsorted(mm, ridges[ridges < 290])
    forces = amp(surface.uniform(-6., 0., len(hits)))
    impulses = np.bincount(hits, weights=forces, minlength=n)
    # The sliding member and the fixed housing share a drive. The housing
    # conducts back into Columbia while the far end now loads the well.
    forcing = np.convolve(impulses, np.hanning(10), mode='same')
    # Each tiny release takes the load off the surrounding material.
    # Reject slow changes in hit density before exciting either resonator.
    support = np.hanning(377)
    forcing -= np.convolve(forcing, support/support.sum(), mode='same')
    moving = sleeve_response(surface, travel, forcing)
    fixed = driven_metal(surface, forcing, [
        (145, .0081, .45), (257, .0074, .82), (416, .0046, .97),
        (608, .0041, .77), (1075, .0032, .54), (1639, .0018, .38)])

    tube = colour(rng, n, 112, 634, -.78, [(193, 36, .98), (362, 48, 1.3)])
    guide = colour(rng, n, 253, 1290, -.57, [(412, 38, 1.4), (619, 55, 1.1)])
    seal = colour(rng, n, 512, 3350, -.56, [(804, 82, 1.), (1936, 270, .71)])
    grain = np.maximum(.04, 1. + .56*drift(rng, n, .105) + .39*drift(rng, n, .019))
    # Long polished run, then stiffer take-up over the last few centimetres.
    # Two short rough spots in the track interrupt the smoother pull.
    load = (.62 + .24*drift(rng, n, .284)
            + .52*(1-ease((mm-8)/51)) + .24*ease((mm-145)/119))
    rough = (.59 + .28*drift(surface, n, .126)
             + .74*np.exp(-((mm-73.2)/6.8)**2)
             + .36*np.exp(-((mm-191.4)/3.7)**2)
             + .14*ease((mm-222)/39))
    body = speed*load*((1-travel)*tube + .61*travel*guide)
    drag = np.sqrt(speed)*load*rough*(1 + .47*drift(surface, n, .023))
    rub = (.57 + .47*travel)*moving*drag
    wipe = seal * speed*load*(.13 + .32*travel)*grain
    # The brief initial pressure rush is heard through the cylinder wall.
    transfer = colour(rng, n, 194, 1460, -.78, [(392, 66, 1.25)])
    transfer *= stroke * (1. - ease((t-.54)/1.04))
    motion = point(body + .76*transfer, .24-.22*travel, .08)
    motion += point(rub + wipe, .43-.21*travel, .072)
    motion += point(fixed*drag*(.62-.14*travel), -.48+.16*travel, .092)
    put(layer, zero, motion, -37.7, slice(SR, SR*5))
    return layer


def hard_dock():
    """The wide rim seats as a unit. The short latch train is a single sound."""
    rng = np.random.default_rng(180)
    event = blank()
    zero = at(5, 180)
    rim = [(108, .037, 1.14), (188, .033, .97), (285, .027, .74),
           (461, .017, .52), (813, .018, .23), (1378, .015, .22)]
    for dt, pan, peak in [(0, -.19, -12), (.00335, .25, -15)]:
        seat = impact(rng, rim, 148, 1610, .018, .00115, 1.17)
        put(event, zero+dt, point(seat, pan, .087), peak)
    latch = [(603, .011, .41), (1008, .014, .56), (1693, .009, .77),
             (2181, .008, .56), (3416, .005, .48)]
    for index in range(12):
        angle = (index + .32)*TAU/12
        pan = .52*np.sin(angle)
        delay = .008 + .014*(1. - np.cos(angle)) + rng.uniform(0, .017)
        pawl = impact(rng, latch, 710, 4260, .0049, .00042, 1.22)
        put(event, zero+delay, point(pawl, pan, .08), rng.uniform(-29., -23.3))
    event *= amp(-11.6)/np.max(np.abs(event))
    # The next view skips nearly an hour. Finish the almost inaudible
    # elastic tail within the outgoing half of the perspective transition.
    end = STARTS[5]
    event[end-XF//2:end] *= ease(np.linspace(1., 0., XF//2))[:, None]
    event[end:] = 0
    return event


def relay():
    rng = np.random.default_rng(317)
    layer = blank()
    close = at(2, 12)
    # The contact and the armature, separated by a few milliseconds.
    bank = [(503, .013, .47), (872, .022, .67), (1426, .012, .95),
            (2386, .0082, .79), (3610, .0069, .57), (5214, .0037, .41)]
    for dt, peak in [(-.006, -22.1), (0, -14.6), (.0091, -23.7)]:
        x = impact(rng, bank, 840, 5600, .0048, .00031, 1.45)
        put(layer, close+dt, point(x, .19, .09), peak)
    return layer


def service_quads():
    rng = np.random.default_rng(445)
    layer = blank()
    # Fore translation, then a much shorter torque couple. No atmospheric
    # jet noise. The impulse comes through the mounts as valves open/shut.
    valves = [(135, .026, .81), (266, .033, .73), (403, .023, .6),
              (644, .018, .46), (1290, .009, .21)]
    for start, end, a, b, level, edge in [
            (at(2, 12), at(2, 66), .06, .31, -34.6, -16.4),
            (at(3, 48), at(3, 48)+.192, .42, .45, -34.0, -19.6)]:
        length = end-start
        t = clock(length + .12)
        n = len(t)
        travel = ease(t/length)
        load = ease(t/.021)*ease((length+.061-t)/.075)
        load *= (1 + .32*drift(rng, n, .162) + .13*drift(rng, n, .023))
        m = colour(rng, n, 78, 416, -.67, [(114, 16, 1.3), (219, 24, .7)])
        h = colour(rng, n, 207, 1090, -.89, [(412, 31, 1.8), (694, 46, 1.3)])
        vib = point(m*load, a + (b-a)*travel, .24)
        vib += .52*point(h*load, a + (b-a)*travel - .23, .22)
        put(layer, start, vib, level, slice(0, round(length*SR)))
        # The valves of a firing pair do not meet their stops in unison.
        for when, pan, peak in [(start, a, edge), (end, b, edge-4.8)]:
            for lag, shift, dim in [(0, -.16, -1.9), (rng.uniform(.006,.014), .16, 0.)]:
                response = impact(rng, valves, 132, 1350, .014, .0017, 1.2)
                put(layer, when+lag+.003, point(response, pan+shift, .215), peak+dim)
    return layer


def boom():
    # Only the boom that stays bolted to Columbia can transmit motion.
    rng = np.random.default_rng(79)
    layer = blank()
    open_at = at(2, 61)
    stop = at(2, 96)
    t = clock(stop-open_at)
    speed = ease(t/.25)*ease((t[-1]-t)/.33)
    swing = np.cumsum(speed)
    swing /= swing[-1]
    load = (.87 + .47*drift(rng, len(t), .139) + .18*drift(rng, len(t), .028))
    bearing = colour(rng, len(t), 192, 839, -.88,
                     [(231, 17, 1.), (329, 27, 1.8), (601, 16, 1.1)])
    # Friction is greatest as the joint breaks free. Small variations
    # along the quarter turn excite the same hinge bed. At the end of
    # travel the load comes back onto the stop.
    hinge = np.random.default_rng(1445)
    grain = colour(hinge, len(t), 427, 2180, -.21)
    grain *= 1. + .57*drift(hinge, len(t), .009)
    grain *= (ease(t/.026) * np.exp(-t/.106) +
              (.21 + .17*ease((swing-.76)/.2))*np.sqrt(speed))
    pin = driven_metal(hinge, grain, [
        (509, .009, .36), (735, .0063, .52), (1159, .0052, .74),
        (1594, .0038, 1.), (2073, .0025, .41)])
    pin *= ease(t/.004)*ease((t[-1]-t)/.02)
    path = point(bearing*load*speed, .23+.13*swing, .24)
    path += .16*point(pin, .32+.10*swing, .22)
    put(layer, open_at, path, -41, slice(0, len(t)))
    stop_bank = [(172, .031, .71), (276, .047, .76), (488, .028, .53),
                 (731, .021, .56), (1412, .011, .25)]
    x = impact(rng, stop_bank, 207, 1290, .013, .0017, .95)
    put(layer, stop, point(x, .28, .22), -24)
    return layer


def webbing():
    """Only the close correction puts the sleeve beside the listener."""
    layer = blank()
    rng = np.random.default_rng(10711)
    # The padding carries the load when the couch rebounds. In the two
    # wide views the back of the seat muffles the higher frequencies.
    bands = {1: (126, 818, 276), 3: (194, 964, 432),
             4: (249, 1210, 518), 6: (175, 793, 349)}
    for shot, start, span, pan, level, top, walls, thread in [
            (1, at(1, 40)+.009, .46, -.40, -46.0, 2310, .17, .17),
            (3, at(3, 36)+.022, .39,  .41, -45.5, 1620, .22, .18),
            (4, at(4, 26)+.024, .46,  .48, -42.1, 4070, .12, .71),
            (6, at(6, 27)+.013, .63,  .22, -47.0, 1920, .19, .24)]:
        t = clock(span)
        n = len(t)
        # Coarse tape, finer threads. Several soft wrinkles pass under
        # load, each with independent timing, duration and force.
        lo, hi, pole = bands[shot]
        coarse = colour(rng, n, lo, hi, -.69, [(pole, 83, 1.2)])
        fine = colour(rng, n, 897, top, -.46, [(1710, 229, .9)])
        contact = np.zeros(n)
        cursor = rng.uniform(.02, .046)
        while cursor < span:
            contact += (amp(rng.uniform(-5.7, 0)) *
                        np.exp(-((t - cursor) / rng.uniform(.017, .059))**2))
            cursor += rng.uniform(.024, .115)
        contact *= ease(t/.056)*ease((span-t)/.093)
        grain = np.maximum(0, 1 + .67*drift(rng, n, .006) + .52*drift(rng, n, .002))
        if shot == 1:
            # The shoulder comes off the cushion while the last vibration
            # is dying. Let the tension out of the strap once, with it.
            contact *= ease((.264-t)/.193)
        elif shot == 3:
            contact *= ease((.334-t)/.208)
        elif shot == 6:
            # A slow shift in the seat on the long coast.
            contact = .45*contact + .55*ease(t/.22)*ease((span-t)/.31)
        rustle = (coarse + thread*grain*fine)*contact
        put(layer, start, point(rustle, pan-.14*t/span, walls), level, slice(n))
    return layer


def controller():
    # The fleck and first entry into the mouth of the recess have no cue.
    layer = blank()
    rng = np.random.default_rng(36)
    release = at(4, 36)
    spring = [(316, .015, .62), (743, .016, .71), (1243, .011, .43),
              (2352, .006, .31)]
    x = impact(rng, spring, 417, 2780, .0074, .00079, 1.1)
    # As the glove eases, a very short drag up to the centre detent.
    t = clock(.052)
    rub = colour(rng, len(t), 510, 2360, -.6, [(1066, 126, 1.6)])
    rub *= ease(t/.039) * ease((t[-1]-t)/.012)
    put(layer, release-.018, point(rub, .46, .12), -35.7)
    put(layer, release+.033, point(x, .42, .12), -26.1)
    # A much softer movement of the contact inside the handle.
    leaf = impact(rng, [(856, .009, .6), (1861, .008, .56), (3570, .004, .29)],
                  1220, 3700, .0031, .00047, .79)
    put(layer, release+.041, point(leaf, .39, .11), -35.4)
    return layer


def render():
    return {'Cabin return': cabin(), 'Pump': pump(), 'J-2': j2(),
            'Suit webbing': webbing(), 'Hand control': controller(),
            'Relay': relay(), 'RCS': service_quads(), 'Dish boom': boom(),
            'Catch': capture(), 'Sleeve': draw_in(), 'Lock': hard_dock()}


def write_wave(mix):
    # Dither once. No fades, edge padding, peak limiting or per-shot normalisation.
    rng = np.random.default_rng(19690716)
    code = np.rint(mix*32768 + rng.random(mix.shape) - rng.random(mix.shape))
    assert np.isfinite(code).all() and abs(code).max() < 32768 * amp(-3)
    path = OUT / 'ambience.wav'
    temp = path.with_suffix('.wav.tmp')
    with wave.open(str(temp), 'wb') as w:
        w.setparams((2, 2, SR, 0, 'NONE', 'not compressed'))
        w.writeframes(code.astype('<i2').tobytes())
    with wave.open(str(temp), 'rb') as w:
        assert w.getparams()[:4] == (2, 2, SR, N)
        pcm = np.frombuffer(w.readframes(N), '<i2').reshape(N, 2) / 32768.
    temp.replace(path)
    return pcm


def db(x):
    return 20*np.log10(x)


def correlation(x):
    return np.corrcoef(x.T)[0, 1]


def peak(x):
    return np.max(np.abs(x))


def spectral_energy(x):
    # One-sided Parseval sum for the whole selection, no taper.
    freq = np.fft.rfftfreq(len(x), 1/SR)
    power = np.sum(abs(np.fft.rfft(x, axis=0))**2, axis=1)
    power[0] *= .5
    if len(x) % 2 == 0:
        power[-1] *= .5
    k, l = np.searchsorted(freq, [200, 2000])
    groups = np.array([power[:k].sum(), power[k:l].sum(), power[l:].sum()])
    return 100 * groups / power.sum()


def intersample(x):
    """Estimate peak including fractional sample offsets at 4x rate."""
    value = peak(x)
    k = np.arange(-24, 25)
    for fraction in (.25, .5, .75):
        weights = np.sinc(k + fraction) * np.kaiser(len(k), 8.6)
        for channel in x.T:
            value = max(value, peak(np.convolve(channel, weights/weights.sum(), 'same')))
    return value


def report(pcm, layers):
    # Mix measurements are made on the re-read PCM, after TPDF dither.
    # Stems are measured in place at their actual summing gains.
    lines = []
    emit = lines.append
    emit('## Measurements')
    emit('')
    emit(f'At {SR:,} Hz the file holds **{N/SR:.3f} seconds**, {N:,} stereo sample frames '
         f'and {N*2:,} signed 16-bit samples. Each picture frame uses {SPF:,} sample '
         f'frames. There are {N - SPF*sum(LENGTHS)} more at the tail to meet the audio duration. '
         'The same cabin sound runs through both ends, with no fade.')
    emit('')
    emit('Levels are dBFS relative to unit amplitude. Peak takes the larger channel, '
         'RMS averages the power of both. The mix numbers come from reading back the '
         'quantised WAV. L/R is the Pearson correlation of the two channels.')
    emit('')
    mono = pcm.mean(axis=1)
    inter = intersample(pcm)
    assert inter < amp(-3)
    peak_frame = np.argmax(abs(pcm)) // 2 // SPF
    assert peak_frame == STARTS[4]//SPF + 35
    # Check every possible 10 ms window, including those spanning a cut.
    # Instantaneous zero crossings are normal in a continuous signal.
    window = SR // 100
    energy = np.cumsum(np.r_[0., (pcm * pcm).mean(axis=1)])
    quiet = np.sqrt((energy[window:] - energy[:-window]).min() / window)
    assert quiet > 0.
    emit(f'The 4× interpolated peak estimate is {db(inter):.2f} dBFS. '
         f'The mono average measures {db(rms(mono)):.2f} dBFS RMS, '
         f'a loss of {db(rms(pcm)/rms(mono)):.2f} dB. '
         f'The quietest sliding 10 ms window is {db(quiet):.2f} dBFS RMS. '
         f'The opening and closing 100 ms measure {db(rms(pcm[:4800])):.2f} '
         f'and {db(rms(pcm[-4800:])):.2f} dBFS RMS.')
    emit('')
    emit('### Mix and energy by frequency')
    emit('')
    emit('Energy is the summed spectral power of both channels in the stated band '
         'divided by the total power of that row. Band edges belong to the higher band.')
    emit('')
    emit('| Span | Peak | RMS | L/R | Below 200 Hz | 200 Hz – 2 kHz | Above 2 kHz |')
    emit('|---|---:|---:|---:|---:|---:|---:|')
    for i, segment in enumerate((slice(N), *SHOTS)):
        name = f'S{i}' if i else '**Whole WAV**'
        x = pcm[segment]
        a, b, c = spectral_energy(x)
        r = correlation(x)
        assert -.2 < r < .9
        emit(f'| {name} | {db(peak(x)):.2f} | {db(rms(x)):.2f} | {r:.3f} | '
             f'{a:.2f}% | {b:.2f}% | {c:.2f}% |')
    emit('')
    emit('### Layer RMS by shot')
    emit('')
    emit('These values include the quiet time around each event. A dash marks a silent '
         'layer. The sources are measured individually before the final 16-bit dither.')
    emit('')
    emit('| Source | S1 | S2 | S3 | S4 | S5 | S6 |')
    emit('|---|---:|---:|---:|---:|---:|---:|')
    for name, x in layers.items():
        levels = [rms(x[s]) for s in SHOTS]
        fields = [f'{db(v):.2f}' if v else '—' for v in levels]
        emit('| ' + name + ' | ' + ' | '.join(fields) + ' |')
    emit('')
    sustained = slice(0, round(at(1, 36)*SR))
    catch = slice(round(at(5, 36)*SR), round((at(5, 36)+.25)*SR))
    lock = slice(round(at(5, 180)*SR), round((at(5, 180)+.25)*SR))
    floor = layers['Cabin return'] + layers['Pump']
    delta1 = db(rms(layers['J-2'][sustained]) / rms(floor[sustained]))
    delta2 = db(rms(layers['Catch'][catch]) / rms(floor[catch]))
    emit(f'Together the cabin return and pump sit {delta1:.1f} dB below the running '
         f'J-2 before cutoff and {delta2:.1f} dB below capture over its first 250 ms, '
         f'comparing RMS in each interval. Capture at {at(5, 36):.3f} s peaks at '
         f'{db(peak(pcm[catch])):.2f} dBFS in the mix. Seating at {at(5, 180):.3f} s '
         f'peaks at {db(peak(pcm[lock])):.2f} dBFS.')
    emit('')
    emit('### Cuts')
    emit('')
    emit(f'Each perspective change uses a {1000*XF/SR:.0f} ms raised cosine across '
         'the cut. The window maximum scans consecutive samples within 100 ms on '
         'either side, taking the larger absolute step in either channel. The last '
         'column isolates the sample pair straddling the edit. Steps are fractions of full scale.')
    emit('')
    emit('| Cut | Time in s | Window maximum | In PCM counts | At edit |')
    emit('|---|---:|---:|---:|---:|')
    for i, cut in enumerate(CUTS, 1):
        radius = SR // 10
        delta = abs(np.diff(pcm[cut-radius:cut+radius+1], axis=0))
        m = delta.max()
        e = delta[radius-1].max()
        emit(f'| S{i} → S{i+1} | {cut/SR:.6f} | {m:.7f} | {m*32768:.0f} | {e:.7f} |')
    emit('')
    emit('### Mix by second')
    emit('')
    emit('| Seconds | Peak | RMS |')
    emit('|---|---:|---:|')
    for a in range(0, N, SR):
        b = min(a+SR, N)
        x = pcm[a:b]
        emit(f'| {a//SR}–{b/SR:g} | {db(peak(x)):.2f} | {db(rms(x)):.2f} |')
    emit('')
    return '\n'.join(lines)


def main():
    layers = render()
    pcm = write_wave(sum(layers.values()))
    measurements = report(pcm, layers)
    notes = OUT / 'SOUNDNOTES.md'
    header = notes.read_text(encoding='utf-8') if notes.exists() else '# Nose to nose'
    temp = notes.with_suffix('.md.tmp')
    temp.write_text(header.partition('## Measurements')[0].rstrip() + '\n\n' +
                    measurements, encoding='utf-8')
    temp.replace(notes)
    print(measurements)


if __name__ == '__main__':
    main()
