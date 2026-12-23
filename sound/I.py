"""Scene I, A place between rocks. Synthesis and print checks.

Run with Blender's standalone Python. No samples, Blender imports or external
DSP. All cue numbers are local, one-based contract frames. Keep the padded
recording running at both ends, then take the 843 frames out of the middle.
"""
from pathlib import Path
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 48000
FPS = 24
SPF = RATE // FPS
FRAMES = np.array([123, 141, 106, 88, 175, 210])
BOUNDS = np.r_[0, FRAMES.cumsum()] * SPF
N = int(BOUNDS[-1])
PAD = RATE // 3
M = N + 2 * PAD
T = (np.arange(M) - PAD) / RATE
TAU = 2.0 * np.pi
XFADE = .048


def cue(shot, frame):
    return (BOUNDS[shot - 1] + (frame - 1) * SPF) / RATE


def amp(db):
    return 10.0 ** (db * .05)


def rms(x):
    return np.sqrt(np.mean(np.square(x, dtype=float)))


def unit(x):
    return x / max(rms(x), 1.e-15)


def peak(x):
    return np.abs(x).max()


def ease(x):
    return x * x * (3.0 - 2.0 * x)


def curve(*points, t=T):
    """Smooth between (seconds, value) positions with flat extensions."""
    times, values = np.array(points).T
    assert (np.diff(times) > 0).all()
    v = np.empty_like(t)
    ends = t.searchsorted(times)
    v[:ends[0]] = values[0]
    for i, (a, b) in enumerate(zip(ends, ends[1:])):
        f = (t[a:b] - times[i]) / (times[i+1] - times[i])
        v[a:b] = values[i] + (values[i+1] - values[i]) * ease(f)
    v[ends[-1]:] = values[-1]
    return v


def cuts(values):
    """48 ms overlap of two perspectives on the *same* source."""
    x = np.full(M, float(values[0]))
    for n, a, b in zip(BOUNDS[1:-1], values, values[1:]):
        i = PAD + n - round(RATE * XFADE / 2)
        j = i + round(RATE * XFADE)
        f = np.linspace(0., 1., j-i)
        x[i:j] = a + (b-a) * (.5 - .5 * np.cos(np.pi * f))
        x[j:] = b
    return x


def drift(rng, interval, t=T):
    """Bounded unmetered flutter. Knots are not periodically spaced."""
    size = int((t[-1] - t[0]) / interval * 2.2) + 10
    clock = t[0] - 2*interval + np.cumsum(rng.uniform(.56, 1.44, size)*interval)
    return np.interp(t, clock, rng.uniform(-1., 1., size))


def band(rng, low, high, n=M, poles=3):
    """Fresh Gaussian field through smooth high and low frequency skirts."""
    size = 1 << max(10, (int(n) - 1).bit_length())
    f = np.arange(size // 2 + 1, dtype=float) * (RATE / size)
    f[0] = 1.
    power = (1 + (low/f)**(2*poles)) * (1 + (f/high)**(2*poles))
    spectrum = rng.normal(size=len(f)) + 1j * rng.normal(size=len(f))
    spectrum /= np.sqrt(power)
    spectrum[0] = spectrum[-1] = 0.
    return unit(np.fft.irfft(spectrum)[:n])


def motor(rng, hz, partials, wander=.003):
    frequency = hz * (1. + wander * (drift(rng, .76) + .67 * drift(rng, .049)
                                    + .41 * drift(rng, .009)))
    angle = np.cumsum(frequency) * (TAU / RATE)
    x = np.zeros(M)
    for order, gain in partials:
        x += gain * np.sin(order * angle + rng.uniform(0., TAU)) * (
            1 + .17 * drift(rng, .245))
    return unit(x)


def resonances(x, modes):
    """Damped resonances and antiresonances of an individual sound path.
    A parallel bank of bandpasses added to the direct path. Each tuple is
    centre Hz, Q and gain in dB at that centre in isolation.
    """
    n = 1 << (len(x)-1).bit_length()
    f = np.fft.rfftfreq(n, d=1/RATE)
    f[0] = .001
    response = np.ones(len(f), dtype=complex)
    for centre, q, gain in modes:
        response += (amp(gain)-1) / (1 + 1j*q*(f/centre - centre/f))
    y = np.fft.irfft(np.fft.rfft(x,n) * response)[:len(x)]
    return y * (rms(x)/rms(y))


def field(core, sides, contour, levels, pan, top):
    """Shared direct pressure plus independently excited lateral modes.
    Split the bright, directional paths from the duller reflected energy.
    """
    body, edge = core
    tilt = cuts(amp(np.asarray(top)))
    angle = cuts(pan)
    level = cuts(amp(np.asarray(levels))) * contour
    result = np.empty((M, 2), np.float32)
    for c, side in enumerate((-1, 1)):
        wall, sheen = sides()
        result[:, c] = level * (np.sqrt(1 + side * angle) * (body + edge * tilt)
                                + wall + sheen * tilt)
    return result


def air():
    # Remote, diffuse hiss of the cabin return. Present between all events.
    rng = np.random.default_rng(311)
    def side():
        return (.74 * band(rng, 320, 1320) + .33 * band(rng, 127, 293),
                .40 * band(rng, 1340, 4320) + .13 * band(rng, 3860, 8200))
    return field((.37 * band(rng, 194, 645), .16 * band(rng, 890, 3280)),
                 side, 1 + .08 * drift(rng, 1.35) + .04 * drift(rng, .16),
                 [-49, -54, -50.5, -52, -50, -50], [0]*6, [-1,-4,0,-2,0,1])


def fan():
    # ECS unit behind crew. Small speed differences between the mechanical
    # and duct paths break up the motor hum. Most energy is turbulent.
    rng = np.random.default_rng(116)
    rotor = motor(rng, 106.8, [(1,.62), (2,.35), (4,.18), (7,.22)])
    bearing = motor(rng, 107.95, [(1,.48), (2,.19), (3,.31)], .0047)
    low = .32 * rotor + .136 * bearing + .23 * band(rng, 139, 209, poles=6)
    mid = .27 * band(rng, 258, 475) + .21 * band(rng, 552, 805, poles=5)
    duct = [(157,8,4.1), (271,9,-4.2), (321,12,4.7), (497,9,4.2), (610,7,-3.2),
            (709,9,2.1), (914,8,-5.), (1160,7,3.6), (1715,7,-3.1), (2335,13,2.9)]
    breath = 1 + .10 * drift(rng, .17) + .054 * drift(rng, .025)
    hi = (.28 * band(rng, 853, 2060) + .13 * band(rng, 2070, 4380)) * breath
    # As the eye settles at the ruled window the helmet screens the rear
    # air path. Thin the bright part, leaving the motor and floor under it.
    shade = amp(curve((cue(3,1),0), (cue(3,7),-.6), (cue(3,18),-5.2),
                      (cue(3,31),-5.1), (cue(3,54),-2.8), (cue(3,71),0)))
    level = curve((0,1), (cue(1,63),1.02), (cue(1,91),1.09),
                  (cue(2,32),1), (cue(2,63),.89), (cue(2,84),1),
                  (cue(3,8),.97), (cue(3,18),.81), (cue(3,33),.83), (cue(3,71),1),
                  (cue(4,42),1), (cue(4,52),.92), (cue(4,73),1),
                  (cue(5,117),1.04), (cue(5,153),.91), (cue(6,12),1),
                  (cue(6,127),.95), (cue(6,190),1.04))
    level *= 1 + .056 * drift(rng, .46) + .043 * drift(rng, .072)

    # The nearest hard surface returns the actual sound in the duct. The
    # extra distance to the faceplate or pane changes as the eye settles.
    # Crossfade the two reflected paths at an edit, never slew a delay
    # through the cut. The glass in S6 is fixed relative to the microphone.
    occlusion = amp(curve((cue(1,55),0), (cue(1,96),-.9), (cue(2,20),-.5),
                          (cue(2,38),-1.2), (cue(2,66),-2.8), (cue(2,88),-.3),
                          (cue(3,3),0), (cue(3,18),-2.8), (cue(3,33),-2.5),
                          (cue(3,70),0), (cue(4,14),-.3), (cue(4,48),-1.7),
                          (cue(4,74),0), (cue(5,110),0), (cue(5,148),-1.8),
                          (cue(6,1),-1.1)))
    def side():
        return (occlusion * (.46 * band(rng, 180, 535) + .292 * band(rng, 495, 929, poles=4)),
                shade * (.31 * band(rng, 894, 2100) + .14 * band(rng, 2053, 5300)))
    # Turbulence redistributes some energy between the two duct bands.
    eddy = np.random.default_rng(456)
    swirl = .22 * drift(eddy,.39) + .12 * drift(eddy,.057) + .067 * drift(eddy,.011)
    mid *= 1 + swirl
    hi *= shade * (1 - .72*swirl)
    levels = [-29.3,-29.35,-27.15,-31,-28.6,-29.2]
    top = [-1,-4.75,-1.65,-2,.3,-1.9]
    y = field((low + mid*occlusion, hi), side, level, levels,
              [-.28,-.15,.35,.22,.36,-.36], top)
    # Extra sound path in metres at each end of the move. The second
    # channel sees a slightly different angle on the reflecting surface.
    paths = [
        (1, 62,116, .84,1.14, .31, .054),
        (2, 12, 45, .54, .49, .37, .038),
        (3,  2, 18, .74, .58, .59,-.067),
        (4, 20, 54, .93, .72, .21,-.019),
        (5,109,151, .65, .42, .54,-.052),
        (6,  1,210, .69, .69, .52, .071)]
    early = level * cuts(amp(np.array(levels))) * (
        mid*occlusion + hi*cuts(amp(np.array(top))))
    for s, start, end, d0, d1, gain, offset in paths:
        a = max(0, PAD+BOUNDS[s-1]-round(XFADE*RATE))
        b = min(M, PAD+BOUNDS[s]+round(XFADE*RATE))
        t = T[a:b]
        reach = curve((cue(s,start),d0), (cue(s,end),d1), t=t)
        active = (np.arange(1, len(FRAMES)+1) == s).astype(float)
        wet = gain * cuts(active)[a:b]
        for c, sign in enumerate((-1,1)):
            y[a:b,c] += wet * np.interp(t-(reach + sign*offset)/338, T, early)
    for c in range(2):
        y[:,c] = resonances(y[:,c],duct)
    return y


def deck():
    # Engine drives the floor. Common bass, moving bands of chassis chatter
    # and independent higher flexural modes at either window. No outside roar.
    rng = np.random.default_rng(1105)
    force = curve((-.1, 5.4), (cue(1,44),5.8), (cue(1,54),5.35),
                  (cue(1,62),-1.1), (cue(1,79),-1.9), (cue(1,95),-.1),
                  (cue(2,11),-1), (cue(2,38),-1.9), (cue(2,84),-2.2),
                  (cue(2,124),-1.1), (cue(3,8),-1.6), (cue(3,33),.85),
                  (cue(3,82),-.1), (cue(3,105),.48), (cue(4,24),-.6),
                  (cue(4,48),-1.7), (cue(4,55),-1.65), (cue(4,78),.94),
                  (cue(5,9),-.2), (cue(5,39),-.88), (cue(5,69),.1),
                  (cue(5,86),1.95), (cue(5,103),1.25), (cue(5,134),-.87),
                  (cue(5,163),-.55), (cue(6,11),.5), (cue(6,37),-.54),
                  (cue(6,65),1.37), (cue(6,83),-.22), (cue(6,108),-1.35),
                  (cue(6,135),.62), (cue(6,161),2.24), (cue(6,178),.32),
                  (cue(6,202),1.25), (cue(6,224),1.12))
    thrust = amp(force) * (1 + .083*drift(rng,.26) + .046*drift(rng,.034))
    bottom = (.41 * band(rng, 33, 62, poles=5) + .35 * band(rng, 66, 87, poles=7)
              + .30 * band(rng, 79, 181) + .21 * band(rng, 156, 244, poles=6))
    bottom = resonances(bottom, [(45,8,5.5), (61,7,-4.4), (74,11,4.6), (96,6,-4.5),
                                 (136,12,6.1), (187,9,5.3), (213,7,-3.4)])
    # Fine chatter increases under load. Small strains share an envelope
    # across the deck, while the local radiators move independently.
    stress = amp(.64 * force) * (1 + .25 * drift(rng,.092) + .13 * drift(rng,.013))
    stress *= .72 + .57 * np.minimum(abs(bottom), 1.48)
    bright = stress * (.21 * band(rng, 226, 448) + .102 * band(rng, 556, 936))
    def side():
        return (.29 * band(rng, 91, 143, poles=4) + .36 * band(rng, 163, 279),
                stress * (.26 * band(rng, 262, 582) + .116 * band(rng, 726, 1590)))
    # Structural load reaches both stations through the same floor. Moving
    # up to the keyboard obscures the panel rattle much more than the bass.
    # The throttle and braking cues still drive both paths in phase.
    y = field((0., bright), side, thrust, [-26.5,-31.8,-29.2,-30.3,-27.1,-27.1],
              [.01,0.,.09,.04,.09,-.08], [-1.6,-5.2,-2.8,-2.5,-1.2,-1.5])
    floor = thrust * bottom * cuts(amp(np.array([-26.6,-27.8,-27.5,-27.1,-26.7,-26.9])))
    y += floor[:,None]
    return y


def clock(duration):
    return np.arange(round(duration * RATE)) / RATE


def put(track, start, src):
    """Add an event, clipping only at the two edges of the recording."""
    i = round(start * RATE)
    a, b = max(0, i), min(len(track), i + len(src))
    if b > a:
        track[a:b] += src[a-i:b-i]


def finish_tail(x, seconds=.004):
    n = min(len(x), round(seconds * RATE))
    x[-n:] *= .5 + .5 * np.cos(np.linspace(0, np.pi, n))
    return x


def smooth(x, taps):
    kernel = np.hanning(taps)
    return np.convolve(x, kernel / kernel.sum(), mode='same')


def cabin_ir(c):
    """Short scattered returns at the pressure shell, instruments and suits.

    First few path lengths are comparable to the spacing of the liner,
    sloping panels and nose windows. Denser, duller decay after ~8 ms.
    """
    rng = np.random.default_rng(407+c)
    t = clock(.106)
    early = np.zeros(len(t))
    for ms, g in [(1.3,.35), (2.7,.45), (3.45,-.29), (4.88,.27),
                  (5.55,.22), (6.85,-.20), (8.37,.16), (10.6,.1), (12.3,-.07)]:
        i = round((ms + rng.uniform(-.48,.48)) * RATE / 1000.)
        early[i] = g * rng.uniform(.78, 1.21)
    late = rng.normal(size=len(t)) * np.exp(-t/.014) * ease(np.clip((t-.005)/.007,0,1))
    ir = smooth(early,7) + .011 * smooth(late,19)
    # Keep the low end of the wet path from dominating on the deck transients.
    ir -= .81 * smooth(ir, 211)
    return ir


ROOM = [cabin_ir(0), cabin_ir(1)]


def echo(x, channel):
    end = len(x) + len(ROOM[channel]) - 1
    n = 1 << int(end-1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ROOM[channel], n))[:end]


def stereo():
    return np.zeros((M, 2), dtype=np.float32)


def spot(dest, when, x, level, pan, distance):
    """A contact at a specific point. Distance is in metres, level is the
    direct peak at the listener. A nearer source has less filtered spill.
    """
    x = x * (amp(level) / peak(x))
    shade = np.clip(.6 * (distance - .25), .0, .85)
    x = (1-shade) * x + shade * smooth(x, 19)
    # Screen speakers provide the ear-to-ear delay. Use coincident direct
    # arrivals with a darker far side so folding down preserves the attack.
    # Only the returns from the shell take different paths in time.
    shadow = smooth(x, 37)
    pan *= 1.14
    for c, side in enumerate((-1,1)):
        away = max(0., -side*pan)
        direct = np.sqrt(1 + side*pan) * (x + .65 * away * (shadow - x))
        put(dest[:, c], PAD/RATE + when, direct)
        put(dest[:, c], PAD/RATE + when, (.29 + .60 * distance) * echo(x,c))


def knock(rng, modes, grit, *, tune=1., attack=.00034, length=.145):
    """Contact impulse and inharmonic modes excited by it.
    Each mode gives its Hz, weight and exponential decay time in ms.
    Each noise burst gives its lower and upper skirts, weight and decay.
    """
    t = clock(length)
    x = np.zeros(len(t))
    for freq, weight, decay in modes:
        f = tune * freq * rng.uniform(.988, 1.012)
        phase = rng.uniform(-.49, .49)
        x += weight * rng.uniform(.84, 1.15) * np.sin(TAU*f*t + phase) * np.exp(
                -1000 * t / (decay * rng.uniform(.86, 1.13)))
    for lo, hi, weight, decay in grit:
        x += weight * band(rng,lo,hi,len(t)) * np.exp(-1000*t/decay)
    x *= ease(np.minimum(t/attack,1.))
    return finish_tail(x)


# shot, frame, pan, cap tuning, peak, dwell, distance, ms in frame, edge load
# The lateral reaches in the close shot are about 69, 69, 97 and 47 mm.
PRESSES = [
    (1,39, .28,.979,-11.2,.084,.55, 4,.68),  # abbreviated
    (2,41,-.32,.958, -9.2,.091,.29,28,.47),  # VERB
    (2,47, .00,1.05,-12.5,.074,.28,16,.14),  # 5
    (2,53,-.34,.993,-10.6,.061,.29, 1,.58),  # NOUN
    (2,59, .12,1.07,-11.5,.066,.29,29,.92),  # 9
    (2,65, .33,.979, -8.1,.114,.30, 2,.21),  # ENTR
    (2,118,.33,.979, -9.7,.079,.31,10,.52)  # repeated ENTR
]


def keys():
    # Same 2.5 mm travel and common panel modes throughout. On a glancing
    # stroke the skirt brushes a guide and the spring snaps back freely.
    # A square landing seats the frame, and the fingertip damps the return.
    rng = np.random.default_rng(509)
    fit = np.random.default_rng(4159)
    out = stereo()
    for s, frame, pan, tune, level, hold, distance, travel, edge in PRESSES:
        now = cue(s,frame) + .001 * travel + rng.uniform(.0004,.0028)
        cap = knock(rng, [(233,.55,12), (485,.47,9.1), (753,.56,6.4),
                          (1392,.70,3.9), (2544,.32,2.5), (4370,.17,1.7)],
                    [(360,2180,.31,4.4),(2370,6900,.29,2.2)], tune=tune)
        frame_response = knock(rng, [(188,.66,22), (319,.46,16), (541,.2,12)],
                               [(123,530,.24,16)], attack=.0018)
        event = np.zeros(len(clock(.35)))
        pad = knock(rng, [(345,.56,6), (813,.22,3.6)],
                    [(450,2200,.42,6.8), (1730,4790,.14,3.5)],attack=.00135)
        # Rub between the first cushion of contact and the hard stop.
        run = rng.uniform(.018,.027) + edge * .007
        t = clock(run)
        slide = band(fit,730,2920,len(t)) * (.104 + .044*edge)
        slide *= np.sin(t*np.pi/run)**1.5 * (1 + .54*drift(fit,.0018,t))
        put(event, .045-run, (.39-.24*edge)*pad)
        put(event, .045-run, slide)
        if edge > .4:
            tick = knock(fit, [(970,.44,2.8),(1840,.51,2.3),(3270,.35,1.6)],
                         [(1660,4990,.35,2.4)], tune=tune, length=.034)
            put(event, .045 - run*fit.uniform(.18,.50), edge*.49*tick)
        # Pressure on the pad damps the upper cap modes before release.
        tilt = (.80*edge-.37) * (cap-smooth(cap,61))
        tilt[:18] *= ease(np.linspace(0.,1.,18))
        cap += tilt
        put(event, .045, cap)
        put(event, .0463, (.67-.39*edge) * frame_response)
        put(event, .045 + rng.uniform(.0026,.0044), (.06+.11*edge) * cap)
        spring = knock(rng, [(518,.44,6),(1110,.5,4.1),(2103,.59,4.4),
                             (3563,.26,6.6),(4410,.24,1.8)],
                       [(1223,5997,.31,2.8)], tune=tune, attack=.00025)
        put(event, .045+hold, rng.uniform(.89,1.13) * (.21+.25*edge) * spring)
        put(event, .045+hold+fit.uniform(.003,.007), (.027+.04*edge) * spring)
        spot(out, now-.045, event, level, pan, distance)
    return out


def lever():
    # A single stroke of the rate-of-descent switch. The over-centre snap
    # catches the washer and mount. A much lighter stop on the way home.
    rng = np.random.default_rng(423)
    out = stereo()
    now = cue(4,53)
    detent = knock(rng, [(347,.84,10.7), (705,.86,7.4), (1287,.76,4.4),
                         (2179,.58,6.9), (3628,.43,3.1), (5351,.23,1.8)],
                   [(320,2700,.31,6.3), (2570,7680,.47,2.3)], attack=.00026)
    washer = knock(rng, [(634,.57,9.8), (1855,.7,6.3), (3263,.49,10.3),
                         (5166,.36,4.9)], [(3200,7987,.32,2.6)], attack=.0002)
    mount = knock(rng, [(186,.91,21), (291,.64,14), (575,.54,9), (956,.31,4.2)],
                  [(117,702,.34,15)], attack=.001)
    event = np.zeros(len(clock(.41)))
    put(event,.054, .19 * mount)
    put(event,.074, detent)
    put(event,.0756, .91 * mount)
    put(event,.0772, .85 * washer)
    put(event,.0834, .17 * washer)
    put(event,.213, .24 * mount)
    put(event,.2151, .35 * washer)
    spot(out, now-.070, event, -5.9, -.39, .49)
    return out


def jets():
    """Short loads arriving through the side frames during attitude changes.
    Pulse placements and coupling to the structure are inferred from the
    manoeuvres. Each stop unloads the same members that took the impulse.
    """
    rng = np.random.default_rng(4404)
    skin = np.random.default_rng(802)
    out = stereo()
    # Even modes of the deck move together. Torsion changes sign across
    # the cabin. A braking pair loads the floor more than a trim pulse.
    # shot, frame, pan, peak, metres, bending, twist, bracket coupling
    for s, f, pan, strength, distance, bend, twist, flex in [
        (1,94.1, .25,-14.6,1.9,  .90, .71,.55),
        (3,88.7,-.36,-15.9,1.8,  .75,-.68,.60),
        (4,39.8,-.27,-19.5,2.1, -.85,-.47,.33),
        (5,55.4,-.36,-16.5,1.8, -.57, .89,.55),
        (5,77.8, .29,-13.5,1.8, 1.12, .59,.51),
        (5,95.2, .24,-17.8,1.9, -.64,-.78,.33),
        (6,113.2,.21,-18.9,1.7,  .66, .67,.57),
        (6,169.2,.34,-13.5,1.7,  .65,-.94,.88),
        (6,184.1,-.26,-19.3,1.9,-.52, .74,.29)]:
        kick = knock(rng,[(46,.71*bend,48), (78,.56*twist,35), (137,.53*bend,28),
                          (226,.34*twist,19), (472,.14,10), (877,.065,8)],
                     [(64,236,.37,37), (432,1245,.12,9.2)],
                     attack=skin.uniform(.0027,.0068), length=.32,
                     tune=rng.uniform(.989,1.011))
        t = clock(.41)
        stop = rng.uniform(.045,.115)
        carried = (.18 * band(rng,128,357,len(t)) + .062 * band(rng,430,729,len(t)))
        carried *= curve((0,0),(.012,1),(stop,.65),(stop+.059,0),t=t)
        put(carried,0,kick)
        put(carried,stop,-rng.uniform(.21,.42)*kick)

        # A brief vibration of the local surround, mainly audible at the
        # windows. The two sides carry different fittings. A little of
        # that edge returns as the load comes off. No airborne jet noise.
        modes = ([(309,.22,19), (468,.45,12), (747,-.27,9), (1073,.17,8)]
                 if pan < 0 else
                 [(286,.24,15), (542,-.40,16), (827,.33,10), (1210,.16,6)])
        bracket = knock(skin, modes, [(334,1030,.43,13), (825,1560,.15,7)],
                        attack=skin.uniform(.0011,.0034), length=.14)
        travel = skin.uniform(.0015,.007)
        bracket *= flex if pan < 0 else -flex
        put(carried,travel,bracket)
        # Secondary bending response in the frame nearest the camera.
        if (s in (3,5) and pan < 0) or (s == 6 and pan > 0):
            put(carried,travel+.0092,-.54*bracket)
        put(carried,stop+travel,-skin.uniform(.16,.37)*bracket)
        spot(out, cue(s,f), carried, strength, pan, distance)
    return out


def rub(rng, length, material):
    """Moving fabric, hard webbing or flexing moulded rubber.
    A broad friction bed, bunching folds and individual slips have separate
    time scales. Sliding speed changes both slip density and colour.
    """
    # body, edge, normal slip rate, stick time, strongest material resonance
    low, high, count, hold, centre = {
        'cuff': ((550,1800), (1910,6910), 220, .0025, 2230),
        'web':  ((255,1250), (994,4310),  172, .0040, 1340),
        'pad':  ((320,920),  (927,3230),   84, .0059, 750),
        'boot': ((172,454),  (636,1720),   69, .0073, 428),
    }[material]
    t = clock(length)
    p = t/length
    crest = rng.uniform(.36,.58)
    force = curve((0.,0.), (crest*.41,.51), (crest,1.),
                  (crest+.38*(1-crest),.66), (1.,0.), t=p)
    speed = (.8 + .35*drift(rng,.038,t) + .23*drift(rng,.008,t))
    texture = (.56 * band(rng,*low,len(t)) +
               (.13 + .28*speed) * band(rng,*high,len(t)))
    texture *= speed * (1. + .27 * drift(rng,.0014,t))
    # Individual puckers snapping free in the glove or the folded boot.
    grains = np.zeros(len(t))
    grain_t = clock(5.0*hold)
    onset = ease(np.minimum(1., grain_t/.00048))
    stamp = rng.uniform(.002,.011)
    while stamp < length:
        i = min(len(t)-1,round(stamp*RATE))
        ring = centre * (1 + .26*force[i]) * rng.uniform(.66,1.31)
        weight = 1.8 * rng.uniform(.55,1.0)
        x = np.sin(TAU * ring * grain_t) + .42*np.sin(TAU*1.77*ring*grain_t)
        loss = rng.uniform(.52,1.14)*hold
        x *= weight * onset * np.exp(-grain_t/loss)
        put(grains,stamp,finish_tail(x,.001))
        stamp += rng.uniform(.44,1.61) / (count * (.5 + speed[i]*force[i]))
    return force * (texture + grains)


def gloves():
    """Recognisable heavy fabric at the cuff, closer friction at the fingers."""
    rng = np.random.default_rng(112)
    out = stereo()

    def move(s, first, last, material, level, pan, dist):
        start = cue(s, first)
        gesture = rub(rng, cue(s,last)-start, material)
        presence = {1: 1.3, 4: 1.8}.get(s, 0.)
        spot(out,start,gesture,level+presence,pan,dist)

    # The load comes off the red wrist, the cuff catches up with it.
    move(1,45.5,55.4,'pad',-17.7,-.29,.65)
    move(1,52.4,61.5,'cuff',-13.7,-.39,.61)
    move(1,57.2,64.5,'boot',-18.3,-.30,.72)
    move(1,65.0,68.2,'cuff',-21.1,-.37,.65)
    # Aldrin draws a black glove against the lip of the keyboard.
    move(2,37.9,40.9,'cuff',-22.9,-.20,.35)
    for s, frame, pan, _, _, hold, _, travel, _ in PRESSES:
        if s != 2:
            continue
        f = frame + .001*travel*FPS
        move(2, f-rng.uniform(1.55,2.1), f+.32,'pad',rng.uniform(-23.0,-20.3),pan,.26)
        release = f + hold*FPS
        move(2, release-.68, release+rng.uniform(.78,1.93),'cuff',rng.uniform(-28,-24),pan,.32)
    move(2,67.6,73.0,'web',-24.2,.38,.36)
    # The two hands are separated by about 40 cm. Let the ear travel from
    # the right-hand grip to the left thumb, then follow the grip back.
    move(4,8.4,20.1,'cuff',-19.4,.29,.49)
    move(4,15.4,21.6,'pad',-16.5,.24,.44)
    move(4,23.5,36.6,'pad',-13.7,.31,.43)
    move(4,29.2,39.1,'boot',-14.8,.28,.57)
    move(4,32.8,36.9,'web',-16.7,.32,.42)
    move(4,42.5,49.7,'cuff',-21.1,-.43,.57)
    move(4,48.3,53.4,'pad',-17.2,-.38,.47)
    move(4,55.2,59.7,'pad',-22.2,-.41,.48)
    move(4,66.0,75.4,'boot',-18.0,.25,.58)
    move(4,69.5,79.6,'cuff',-18.5,.32,.44)
    # Wider angles, smaller further inputs.
    move(5,3.6,10.7,'pad',-22.6,.17,.74)
    move(5,46,53.6,'pad',-19.8,.24,.64)
    move(5,68,76.9,'cuff',-19.2,.17,.65)
    move(5,101.1,108.7,'boot',-22.8,.26,.78)
    move(6,163.7,171.9,'cuff',-18.9,-.54,1.03)
    move(6,166.5,172.7,'pad',-19.6,-.52,1.08)
    return out


def restraint():
    # Short lengths of moving strap, a few muted teeth, then still under
    # tension. At West all movement in the belt has ended by local 18.
    rng = np.random.default_rng(282)
    out = stereo()
    for s, start, length, pan, db in [
        (3,4.7,.495,-.31,-17.0), (5,73.52,.412,-.32,-18.4),
        (5,98.28,.306,-.29,-21.7)]:
        x = np.zeros(len(clock(length + .22)))
        put(x,0,rub(rng,length,'web'))
        for frac in (.35,.49,.65,.84):
            contact = knock(rng, [(412,.73,8.3), (999,.58,3.2),(1740,.42,4.5)],
                            [(618,3000,.29,3.7)], attack=.00069,
                            tune=rng.uniform(.94,1.07))
            put(x, length*frac + rng.uniform(-.007,.007), rng.uniform(.66,1.19)*contact)
        stop = knock(rng, [(165,.48,18), (345,.69,13), (937,.48,6.6)],
                     [(335,900,.38,8)], attack=.0027)
        put(x,length-.023,1.22 * stop)
        spot(out,cue(s,start),x,db,pan,.77)
    return out


def machine(x, levels, pans, clarity, approach=0., pan_move=0.):
    """Mounted mechanisms run continuously across the cuts. Ride only
    their perspective. Behind a panel edge little of the direct treble
    makes it through. Reflections then carry more of the sound.
    """
    x = unit(x)
    gain = cuts(amp(np.array(levels))) * amp(approach)
    front = np.clip(cuts(clarity) + .056*approach, .04, 1.)
    pan = cuts(pans) + pan_move
    lo = smooth(x,31)
    edge = (x-lo) * front
    direct = lo + edge
    out = stereo()
    for channel, side in enumerate((-1,1)):
        away = np.maximum(0., -side*pan)
        local = direct - .66 * away * edge
        shell = echo(x,channel)[:M]
        room = smooth(shell,19) * (1-.58*front) + .22*shell
        out[:,channel] = gain * (np.sqrt(1 + side*pan) * local + room)
    return out


def film_camera():
    """Running 16 mm data acquisition camera, inboard of the right pane.
    Hold the mean feed at six frames per second. Every pull has a freshly
    made pair of impacts and a different length of slipping film.
    """
    rng = np.random.default_rng(1606)
    # A single continuous shaft drives the whir and the claw. Briefly
    # load the gear train on each pull. The take-up reel tension varies
    # much more slowly. Neither phase nor pitch resets at a picture cut.
    tension = 1 + .17*drift(rng,.63) + .083*drift(rng,.107)
    speed = 6 * (1 + .0038*drift(rng,.38) + .0052*drift(rng,.033)
                 - .011*(tension-1))
    turns = np.cumsum(speed)/RATE - .168
    pull = TAU * turns
    theta = 30*pull - .21*np.sin(pull-.44) + .19*drift(rng,.007)
    rotor = np.sin(theta) + .53*np.sin(2*theta+.31) + .32*np.sin(3*theta-1.4)
    drive = (.105*unit(rotor) + .079*band(rng,378,814)
             + .057*band(rng,764,1802) + .032*band(rng,1573,3340))
    drive *= 1 + .14 * drift(rng,.39) + .09 * drift(rng,.032)
    strokes = np.searchsorted(turns, np.arange(0,turns[-1]))
    for index in strokes:
        phase = index/RATE
        amount = rng.uniform(.66,1.12) * tension[index]
        tune = rng.uniform(.971,1.032)
        latch = knock(rng, [(431,.37,10), (854,.41,5.8), (1317,.30,4.6),
                            (2782,.29,2.7)], [(865,3900,.32,3.4)],
                      tune=tune, attack=.00055, length=.069)
        release = knock(rng, [(329,.31,11), (711,.52,4.2), (1698,.33,4.4)],
                        [(730,3500,.22,4.6),(2715,5020,.09,3.3)],
                        tune=tune, attack=.00067, length=.065)
        run = rng.uniform(.023,.032)
        t = clock(run+.024)
        drag = (.21 * band(rng,675,1580,len(t)) + .135 * band(rng,1382,3740,len(t)))
        drag *= curve((0,0),(.006,1.),(run-.007,.64),(run,.86),(run+.023,0),t=t)
        put(drive, phase, 1.56 * amount * latch)
        put(drive, phase+.001, amount * drag)
        put(drive, phase+run, amount * rng.uniform(.61,.93) * release)
    # The mount conducts the pull into the window surround. Keep its
    # little double sound distinct from the roll of the altitude tape.
    drive = resonances(drive, [(438,8,2.1), (765,6,-2.2), (1327,10,2.7),
                               (2670,6,2.0), (3590,5,-1.5)])
    # Ease the transport back under the height reading. Leave it running
    # at the same level across the last few seconds into scene J.
    focus = curve((cue(6,3),0), (cue(6,22),-1.8), (cue(6,69),-1.5),
                  (cue(6,100),-1.7), (cue(6,128),.25), (cue(6,158),0))
    return machine(drive, [-48,-51,-53,-51,-53,-34.6],
                   [.49,.55,.69,.56,.68,-.43], [.21,.16,.09,.13,.08,.88], focus)


def tapes():
    """Two small electric tape drives. Follow changes of rate and the
    camera's late move away from the ruled glass and down to panel one.
    """
    rng = np.random.default_rng(616)
    # The altitude drum keeps turning. The rate drum makes shorter moves.
    shaft = (246.7 + 14*drift(rng,.31) + 4.3*drift(rng,.025)
             + curve((0,21),(cue(2,1),9),(cue(3,82),0),(cue(4,80),-13),
                     (cue(5,22),-22),(cue(5,124),-17),(cue(5,140),3),
                     (cue(5,154),-7),(cue(5,171),-25),(cue(6,74),-30)))
    phase = np.cumsum(shaft) * TAU/RATE
    transport = (.17*np.sin(phase) + .11*np.sin(2.003*phase) +
                 .049*np.sin(phase*4.96) + .43*band(rng,282,499,poles=5) +
                 .47*band(rng,588,1150) + .29*band(rng,1417,2845))
    transport *= (1+.27*drift(rng,.064)+.12*drift(rng,.009))
    lateral = (.46 * band(rng,382,825) + .40 * band(rng,958,2188) +
               .19 * band(rng,1856,3910))
    # The rate tape rubs unevenly on the idler. A broad brushing sound
    # between contacts, a much narrower vibration when it takes up slack.
    roller = (.5+.5*np.sin(phase/8. + 2.3*drift(rng,.041)))**4
    pressed = resonances(lateral, [(508,5,5.), (862,9,6.), (1160,9,-3.5),
                                   (1560,8,3.6), (2130,10,5.5), (2980,5,-4.1)])
    lateral = .55*lateral + 1.59*roller*pressed
    shuttle = np.zeros(M)
    position = -.38
    while position < N/RATE + .1:
        dur = rng.uniform(.106,.396)
        t = clock(dur)
        turn = curve((0,0),(.034,1.),(dur*.69,.73),(dur,0),t=t)
        put(shuttle,PAD/RATE+position,turn*rng.uniform(.82,1.52))
        position += dur+rng.uniform(.04,.51)
    # A slight tension noise as the carriage reverses, before the lamp.
    for f, g in [(137.6,1.16), (151.1,1.57), (164.7,1.48)]:
        t = clock(.181)
        put(shuttle,PAD/RATE+cue(5,f),g * curve((0,0),(.046,1),(.109,.75),(.181,0),t=t))
    # A reversal and a speed correction share the same small motor.
    shuttle = 2.1*np.tanh(shuttle/2.1)
    level = curve((cue(5,104),0), (cue(5,131),3.5), (cue(5,145),11.2),
                  (cue(5,152),12.8), (cue(5,158),8.4), (cue(5,175),8.9))
    # Taper this offset at the same cut rate as the change of position.
    focus = cuts([0,0,0,0,1,0])
    return machine(transport + lateral * shuttle,
                   [-44,-48,-43,-49,-43,-51], [-.18,-.36,.50,.38,.51,-.61],
                   [.41,.24,.41,.23,.34,.14], level * focus, -.041*level*focus)


def render():
    yield 'Return air', air()
    yield 'Cabin fan', fan()
    yield 'Deck', deck()
    yield '16 mm transport', film_camera()
    yield 'Tape drives', tapes()
    yield 'Gloves and boot', gloves()
    yield 'Restraint', restraint()
    yield 'Key bank', keys()
    yield 'Rate toggle', lever()
    yield 'Attitude loads', jets()


def print_wav(mix):
    rng = np.random.default_rng(19690720)
    pcm = mix * 32768 + rng.random(mix.shape) - rng.random(mix.shape)
    assert np.abs(pcm).max() < 32767
    temp = HERE / 'ambience.wav.part'
    with wave.open(str(temp), 'wb') as w:
        w.setparams((2, 2, RATE, N, 'NONE', 'not compressed'))
        w.writeframes(np.rint(pcm).astype('<i2').tobytes())
    return temp


def db(value):
    return float(20 * np.log10(value))


def corr(x):
    return np.corrcoef(x.T)[0,1]


def energy(x):
    # Parseval weighting, summed over both channels. The full interval is
    # transformed once, without a window that would attenuate the ends.
    power = np.sum(abs(np.fft.rfft(x,axis=0))**2, axis=1)
    power[0] *= .5
    if len(x)%2 == 0:
        power[-1] *= .5
    f = np.fft.rfftfreq(len(x), 1/RATE)
    a = f.searchsorted(200.)
    b = f.searchsorted(2000., side='right')
    return np.array([power[:a].sum(), power[a:b].sum(), power[b:].sum()]) * 100/power.sum()


def oversampled_peak(x):
    # Evaluate three intermediate samples with a windowed sinc.
    hi = peak(x)
    i = np.arange(-24,25)
    for phase in (.25,.5,.75):
        h = np.sinc(i+phase) * np.blackman(len(i))
        h /= h.sum()
        for ch in x.T:
            hi = max(hi, peak(np.convolve(ch,h,mode='same')))
    return hi


def stats(wav, levels, trim, arrivals):
    """Measure the actual print, including dither and 16-bit quantisation."""
    with wave.open(str(wav),'rb') as w:
        assert w.getparams()[:4] == (2,2,RATE,N)
        raw = w.readframes(N)
    x = np.frombuffer(raw,dtype='<i2').reshape(-1,2) / 32768.
    assert x.shape == (1686000,2)
    hi = oversampled_peak(x)
    assert hi < amp(-3) and -.2 < corr(x) < .9
    assert np.all(np.any(x.reshape(-1,SPF,2) != 0,axis=(1,2)))
    mono = x.mean(axis=1)
    a, b = x[:RATE//10], x[-RATE//10:]
    out = [
        f"Measured from `ambience.wav` after quantisation. Stereo signed 16-bit PCM at {RATE:,} Hz, "
        f"{N:,} sample frames ({2*N:,} individual samples), {N//SPF} film frames at {FPS} fps, "
        f"**{N/RATE:.3f} seconds**. All levels are in dBFS. Peak takes the larger absolute sample "
        "in either channel. RMS includes both channels with 1.0 as the reference.",
        "",
        f"Sample peak **{db(peak(x)):.2f}**, estimated 4× intersample peak **{db(hi):.2f}**, "
        f"RMS **{db(rms(x)):.2f}**. Left/right correlation **{corr(x):+.3f}**. "
        f"Mono at (L + R) / 2 measures {db(rms(mono)):.2f} RMS. "
        f"First and last 100 ms measure {db(rms(a)):.2f} and {db(rms(b)):.2f} RMS. "
        "Every film frame contains signal.",
        "",
        "### Shot levels and spectral energy",
        "",
        "The three percentages use the summed power in the two channels over the entire interval. "
        "The middle band includes both boundaries.",
        "",
        "| Interval | Peak | RMS | L/R correlation | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"
    ]
    spans = list(zip(BOUNDS,BOUNDS[1:]))
    for s, (start,end) in enumerate([(0,N)]+spans):
        y = x[start:end]
        bands = ' | '.join(f'{z:.2f}%' for z in energy(y))
        name = f'S{s}' if s else '**All**'
        out.append(f'| {name} | {db(peak(y)):.2f} | {db(rms(y)):.2f} | {corr(y):+.3f} | {bands} |')
    out.extend([
        "", "### Layer RMS by shot", "",
        f"Each source includes its early reflections and the common {db(trim):+.2f} dB print gain. "
        "The measurement includes gaps between actions, before dither. A dash means inactive. "
        "The air bed runs continuously. The camera averages six pulls per second with small speed "
        "variations and individually generated contacts.",
        "",
        "| Source | S1 | S2 | S3 | S4 | S5 | S6 | All |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    ])
    for name, values in levels.items():
        row = ' | '.join(f'{db(r*trim):.2f}' if r else '—' for r in values)
        out.append(f'| {name} | {row} |')
    bed = levels['Return air']
    delta = 20*np.log10(np.max(list(levels.values()),axis=0)/bed)
    out.extend([
        "",
        f"The return is {delta[-1]:.1f} dB below the strongest layer overall. "
        f"The shot-by-shot difference ranges from {delta[:-1].min():.1f} to {delta[:-1].max():.1f} dB.",
        "",
        "### Cuts", "",
        f"All five changes of listening position use a {XFADE*1000:.0f} ms raised cosine crossfade centred on the cut. "
        "The maximum is the largest absolute difference between adjacent samples on either channel "
        "within 100 ms on each side of the cut. The last column isolates the pair straddling the edit. "
        "Full scale equals 32,768 counts.",
        "",
        "| Edit | Time (s) | Maximum (counts) | Maximum / full scale | Offset (ms) | At cut (counts) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"
    ])
    radius = RATE//10
    for s,k in enumerate(BOUNDS[1:-1],1):
        steps = np.abs(np.diff(x[k-radius:k+radius+1],axis=0))
        i = steps.argmax()//2
        offset = (i + 1 - radius)*1000/RATE
        out.append(f'| S{s} → S{s+1} | {k/RATE:.6f} | {steps.max()*32768:.0f} | '
                   f'{steps.max():.6f} | {offset:+.3f} | {steps[radius-1].max()*32768:.0f} |')
    out.extend([
        "", "### Mechanical sync", "",
        "Peak offsets of the key and lever layers from the start of the specified local frame, in milliseconds. "
        "One frame lasts 41.67 ms.",
        "",
        " · ".join(arrivals), "",
        "### One-second intervals", "",
        "Times are seconds from the head. The last row is the remaining 6,000 sample frames.",
        "",
        "| Interval (s) | Peak | RMS | L/R correlation |",
        "| --- | ---: | ---: | ---: |"
    ])
    for start in range(0,N,RATE):
        end = min(N, start+RATE)
        y = x[start:end]
        out.append(f'| {start/RATE:g}–{end/RATE:g} | {db(peak(y)):.2f} | {db(rms(y)):.2f} | {corr(y):+.3f} |')
    return '\n'.join(out) + '\n'


def main():
    mix = np.zeros((N,2))
    levels = {}
    arrivals = []
    sync = {'Key bank': [(s, f) for s, f, *_ in PRESSES],
            'Rate toggle': [(4,53)]}
    for name, layer in render():
        x = layer[PAD:PAD+N]
        levels[name] = [rms(x[a:b]) for a,b in zip(BOUNDS,BOUNDS[1:])] + [rms(x)]
        for s,f in sync.get(name, []):
            i = round(cue(s,f)*RATE)
            # Include the neighbouring frames so an early or late attack
            # fails the check instead of measuring its quieter tail.
            j = np.abs(x[i-SPF:i+2*SPF]).argmax()//2 - SPF
            assert 0 <= j < SPF, f'{name} missed S{s} f{f}'
            arrivals.append(f'S{s} f{f} +{j*1000/RATE:.1f}')
        mix += x
        print(f'{name:<16} RMS {db(rms(x)):6.2f}  peak {db(peak(x)):6.2f} dBFS before print gain')
    # One gain for all six shots. Do not ride individual peaks or fade ends.
    trim = amp(-4.75)/peak(mix)
    staged = print_wav(mix * trim)
    report = stats(staged,levels,trim,arrivals)
    notes = HERE / 'SOUNDNOTES.md'
    divider = '## Print checks'
    plan = notes.read_text(encoding='utf-8').partition(divider)[0].rstrip() if notes.exists() else ''
    temp = notes.with_suffix('.md.part')
    temp.write_text(plan + '\n\n' + divider + '\n\n' + report, encoding='utf-8')
    staged.replace(HERE / 'ambience.wav')
    temp.replace(notes)
    print(report.split('###')[0])


if __name__ == '__main__':
    main()
