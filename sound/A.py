"""Four windows in the roof | 001 at Gando | film frames 1–447.

Run with Blender's bundled Python. All oscillators, noise fields, motions,
reflections and contacts are made here. No samples or external DSP libraries.
"""
from functools import cache
from pathlib import Path
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48000
FPS = 24
N = 447 * (SR // FPS)
T = np.arange(N) / SR
LENGTH = N / SR
BOUNDS = np.array([0, 98, 224, 308, 447]) * (SR // FPS)
SHOTS = [slice(a, b) for a, b in zip(BOUNDS[:-1], BOUNDS[1:])]
CUTS = BOUNDS[1:-1]
FADE = .048
TAU = np.pi * 2
SEED = 19730630
rng = np.random.default_rng(SEED)


def film(frame):
    return (frame - 1) / FPS


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


def gain(d):
    return 10.**(np.asarray(d) / 20)


def unit(x):
    return x / max(rms(x), 1e-15)


def ease(x):
    u = np.clip(x, 0, 1)
    return u*u*(3 - 2*u)


def ramp(t, start, end):
    return ease((t - start) / (end - start))


def curve(t, *points):
    """C1 envelope through timed levels, with horizontal tangents."""
    times, levels = np.asarray(points).T
    u = np.interp(t, times, np.arange(len(times)))
    i = np.minimum(u.astype(int), len(times) - 2)
    return levels[i] + ease(u-i)*(levels[i+1]-levels[i])


def bulge(t, centre, rise, fall):
    return np.exp(-.5*((t-centre)/np.where(t < centre, rise, fall))**2)


def wander(seconds, n=N):
    """Smooth bounded deviations at irregular times, mean close to zero."""
    m = int(n / (SR * seconds) * 1.7) + 8
    x = np.cumsum(rng.uniform(.62, 1.38, m)) - 2.6
    y = np.tanh(rng.standard_normal(m) * .91)
    u = np.interp(np.arange(n) / (seconds*SR), x, np.arange(m))
    i = np.minimum(u.astype(int), m - 2)
    return y[i] + ease(u-i)*(y[i+1]-y[i])


def band(lo, hi, n=N, order=3, random=rng):
    """A new stochastic field in a smooth passband, with no DC or Nyquist."""
    # Leave room beyond the ends, especially for tiny transients.
    size = (n + 1535)//1024 * 1024
    f = np.fft.rfftfreq(size, 1/SR)
    z = random.standard_normal((len(f), 2)).view(complex).ravel()
    f[0] = 1.
    z /= np.sqrt((1 + (lo/f)**(2*order)) * (1 + (f/hi)**(2*order)))
    z[0] = z[-1] = 0
    return unit(np.fft.irfft(z)[:n])


def low(x, cutoff, order=3):
    # Zero padding separates the two ends, including the guard at a cut.
    m = ((len(x)+4095)//2048)*2048
    f = np.fft.rfftfreq(m, 1/SR)
    return np.fft.irfft(np.fft.rfft(x, n=m) /
                        np.sqrt(1+(f/cutoff)**(order*2)))[:len(x)]


def delay(x, seconds):
    n = round(seconds * SR)
    if n <= 0:
        return x
    y = np.zeros_like(x)
    y[n:] = x[:-n]
    return y


def phase(hz):
    return np.cumsum(hz)*(TAU/SR)


def resonant_air(hz, halfwidth, seed):
    """Moving noise resonance with independent quadratures, no carrier."""
    field = np.random.default_rng(seed)
    a = phase(hz)
    return (band(1, halfwidth, random=field)*np.cos(a) +
            band(1, halfwidth, random=field)*np.sin(a))


def shot_envelopes():
    edges = [ramp(T, c/SR - FADE/2, c/SR + FADE/2) for c in CUTS]
    return [1-edges[0], edges[0]-edges[1], edges[1]-edges[2], edges[2]]


WEIGHTS = shot_envelopes()
TAILS = ramp(T, 0, .4) * (1-ramp(T, LENGTH-.6, LENGTH))


def change(a, b, c, d):
    """Crossfade coherent versions with complementary gains."""
    return sum(w*v for w, v in zip(WEIGHTS, (a, b, c, d)))


def point(x, pan):
    """Pan preserving stereo mean power. Negative pan is camera left."""
    return np.column_stack((x*np.sqrt(1-pan), x*np.sqrt(1+pan)))


def direct(dry, pan):
    """A moving point for loudspeakers. Steer the top by level alone.

    Let the low frequencies reach the near side slightly earlier, following
    the source even on a moving shot. Share the delay about the original
    emission time. Rolling it out above 1 kHz keeps bright, short contacts
    intact when summed for a centre speaker or a mono print.
    """
    base = low(dry, 1030, order=3)
    idx = np.arange(len(base))
    offset = (.00032*SR/2) * pan
    top = dry - base
    left = top + np.interp(idx-offset, idx, base)
    right = top + np.interp(idx+offset, idx, base)
    return np.column_stack((left*np.sqrt(1-pan), right*np.sqrt(1+pan)))


def spatial(x, pans, cutoffs, wet, drift=0, s1_ground_delay=None):
    """Four views of one continuous point source.

    The same emission timeline runs either side of the edit. Each perspective
    has its own bandwidth, small interaural time difference and early returns
    from concrete, lower wing, body or crown. No room tail in the open air.
    The optional first reflection in S1 follows the moving camera. Supply
    its delay in seconds per sample over the emission timeline.
    """
    y = np.zeros((N, 2))
    # Delay sets in milliseconds, with a sparse far reflection at ground level.
    paths = [(1.4, 5.7, 15.6, 38.1), (.55, 8.2, 27.2, 61.2),
             (3.9, 9.3, 22., 44.), (.38, 1.7, 5.3, 12.)]
    for j, s in enumerate(SHOTS):
        pad = int(.1*SR)
        sl = slice(max(0, s.start-pad), min(N, s.stop+pad))
        if not np.any(x[sl]):
            continue
        p = pans[j]
        dry = low(x[sl], cutoffs[j])
        moving = p + (drift[sl] if np.ndim(drift) else drift)
        view = direct(dry, moving)
        if wet[j]:
            dim = low(dry, min(3100, .64*cutoffs[j]))
            for dt, amount, bearing in zip(paths[j], (.74, .48, -.29, .20),
                                           (.56*p, -.59, .49, -.82*p)):
                if j == 0 and s1_ground_delay is not None and dt == paths[0][0]:
                    idx = np.arange(len(dim))
                    bounce = np.interp(idx - SR*s1_ground_delay[sl], idx, dim, left=0)
                else:
                    bounce = delay(dim, dt/1000)
                view += point(bounce, bearing) * amount * wet[j]
        y[sl] += WEIGHTS[j][sl, None]*view
    return y


def shore():
    """The very low floor belongs to the other side of the runway."""
    roll = (.92 + .19*wander(2.7) + .10*wander(1.1)
            + .21*bulge(T, 3.1, 1.4, 2.7) + .28*bulge(T, 11.2, 1.8, 3.3))
    far = .65*band(65, 275) + .39*band(205, 540)
    field = np.column_stack([far + .64*band(88, 402) + .25*band(350, 725)
                             for _ in range(2)])
    bias = change(.14, -.16, -.14, -.11)
    y = unit(field * roll[:, None] * point(np.ones(N), bias))
    return y*change(*gain([-48, -49, -48.5, -50.3]))[:, None]


def roof_lean(t):
    """The nearer back dips once, then follows the long stroke to port."""
    return curve(t, (9.67, 0.), (10.65, .48), (11.41, .026),
                 (11.78, .14), (12.56, 1.))


def trades():
    """An exposed edge and two displaced, partially coherent turbulent fields."""
    # One wind, with the needle first to catch it. On the crown the person
    # leaning across the glass shades the close position. Leave air at the end.
    weather = curve(T, (0, .77), (.66, .97), (1.16, 1.25), (1.9, .86),
                    (2.50, .74), (3.17, 1.05), (4.33, .79), (5.21, .93),
                    (6.27, 1.27), (7.42, .78), (8.48, .97), (9.2, .86),
                    (9.97, 1.24), (10.87, .87), (11.67, 1.05),
                    (12.5, .90), (13.37, 1.05), (14.48, .79),
                    (15.37, .95), (16.52, 1.08), (17.52, .82), (18.63, .779))
    weather *= 1+.115*wander(.49)+.045*wander(.120)
    # Eddies pass the two sides at different times. High bands develop
    # faster than the pressure wave in a gust.
    shared = (.54*band(45, 142)*(1+.32*wander(.44))
              + .48*band(144, 415)*(1+.19*wander(.29)))
    shear = band(382, 997)
    edge = band(1020, 2540)
    edge_level = change(.21, .127, .22, .183)
    body_level = change(.93, 1.11, .9, .87)
    air = []
    for side in (-1, 1):
        gust = np.interp(T - .065*side, T, weather)
        local = 1 + .15*wander(.25) + .084*wander(.077)
        low_air = .58*band(62, 210) + .49*band(163, 465)
        stream = (.26*shear + .42*band(368, 1080))*(1+.22*wander(.33))
        bright = (.47*edge + .85*band(935, 2190) + .40*band(2220, 4890))
        # The bend shields the wipe. The shelter reaches each side
        # in turn and reduces the high rush more than the low air.
        lee = WEIGHTS[2]*roof_lean(T - .093*side)
        gust *= 1-.20*lee
        bright *= 1-.24*lee
        stream *= 1-.15*lee
        air.append((body_level * (shared+low_air*local)*gust
                    + stream*local*gust**1.47
                    + edge_level*bright*local**1.37*gust**2.1))
    y = np.column_stack(air)
    # Wind curling round metal. An edge colour that only comes up under
    # load, much narrower than the pressure sound. The crown is exposed on
    # either side of the close position even in the lee of the cleaner.
    roll = resonant_air(420+201*weather, 57, 2591)
    lip = resonant_air(791+335*weather, 101, 2593)
    catching = ramp(weather, .66, 1.27)
    catching *= 1-.33*WEIGHTS[2]*roof_lean(T)
    y += point(roll*catching*change(.28, .11, .19, .10),
               change(-.29, .07, -.21, -.25))
    y += point(lip*catching**1.7*change(.21, .08, .18, .12),
               change(.16, -.34, .3, .26))
    wisps = np.column_stack([band(165, 599, random=np.random.default_rng(k))
                             for k in [117, 385]])
    y += wisps*(.38*WEIGHTS[-1] + .24*ramp(T, 16.56, 17.52))[:, None]
    y = unit(y)
    return y*change(*gain([-26.6, -29.0, -25.9, -31.8]))[:, None]


def ground_power():
    """A governed piston unit, its cabinet, cooling fan and alternator."""
    # 25 turns/s. Two firings per turn. Low-order vibration follows the
    # crank while the fan and belt have their own slippage.
    load = (.48 + .18*wander(1.25) + .10*wander(.42)
            + .23*bulge(T, 2.16, .24, .7) + .16*bulge(T, 8.08, .32, .51)
            + .28*bulge(T, 17.77, .65, 1.10))
    # The regulator lags a change in demand. A little hunting is most
    # audible after a load has lifted, before the belt settles.
    hunt = wander(.52)
    speed = (25.06 - .58*(load-.5) + .22*hunt + .105*wander(.085)
             + .083*wander(.016) + .19*bulge(T, 17.98, .73, 1.5)
             - .21*bulge(T, 2.14, .08, .16) + .108*bulge(T, 2.46, .16, .39))
    crank = phase(speed)
    crank += .014*np.sin(crank*2) + .006*np.sin(crank + .6)
    firing = crank*2 + .056*wander(.033) + .035*np.sin(.5*crank)
    cabinet = .64 + .56*load + .17*wander(.207)
    motor = (.14*np.sin(crank-.46) + (.55+.085*hunt)*np.sin(firing)
             + .25*np.sin(crank*3+.28) + .49*np.sin(2*firing+1.1)
             + .16*np.sin(5*crank-.31) + .31*np.sin(3*firing+2.1)
             + .17*np.sin(4*firing+2.4) + .10*np.sin(5*firing+2.9))
    # Unequal combustion, short bursts of pressure, valve chatter.
    uneven = 1+.23*wander(.031)+.14*np.sin(.5*crank+.56)
    fires = np.exp(2.35*(np.cos(firing-1.1)-1))*uneven
    casing = (.46*band(74, 172) + .35*band(184, 351)
              + .31*band(344, 857) + .16*band(890, 1760))
    exhaust = (.39+1.06*fires)*casing
    exhaust += .176*resonant_air(109+12*hunt, 24, 1980)*(.65+1.22*fires)
    valves = band(1290, 3370) * (.04+.25*fires**3)
    fan = phase(speed*7.92 + .78*wander(.68) + .24*wander(.087))
    shroud = (.10*np.sin(fan-.3) + .046*np.sin(2*fan+1.5)
              + .12*band(300, 702) + .062*band(872, 1962))
    electric = phase(399.75 + .58*wander(.94) + .28*wander(.14))
    shroud += (.081*np.sin(electric) + .041*np.sin(2*electric+.64))*(.7+load)
    source = motor*cabinet + exhaust*(.69+.6*load) + valves + shroud
    # Remove infrasonic products from the combustion envelope before the
    # perspective mix. Retain the low crank vibration and firing orders.
    source = unit(source - low(source, 16., order=4))
    # As the cloth clears, the higher mechanical sounds stay behind the
    # airframe. The lower orders are left exposed for the cut to the pipes.
    rise = ramp(T, 16.87, 17.90)
    # From low on the port side the cart housing screens the valve gear.
    # The crank carries through it. As the camera moves aft its height
    # changes the delay between the direct and ground-reflected paths.
    follow = ramp(T, .18, 3.08)
    hood = low(source, 610)
    source += WEIGHTS[0]*(hood-source)*(.37+.18*follow)
    z = 1.49 + .84*follow
    distance = 12.6 - 1.84*follow
    # Reflect the 0.92 m source in the apron. Distances in metres.
    ground = (np.hypot(distance, z+.92)-np.hypot(distance, z-.92))/346.
    view = spatial(source, (.53, -.26, -.48, -.41),
                   (2780, 1070, 1150, 920), (.25, .46, .36, .27),
                   drift=-.10*ramp(T, .4, 2.46)+.10*ramp(T, 3.5, 4.04)+.21*rise,
                   s1_ground_delay=ground)
    return view*gain(change(-26.7, -36.2, -30.55, -31.5)+2.3*rise)[:, None]


def service():
    """Far lane beyond the aircraft, a soft crossing of the headlamp."""
    # The source is already travelling as we cut wide. A little load on
    # the wheels, then a lift of the throttle and a slow recession.
    throttle = curve(T, (0, .24), (4.7, .64), (5.77, .94),
                     (6.54, .48), (7.84, .39), (9.6, .20))
    rev = (29.3 + 4.4*throttle + 1.8*np.tanh((5.8-T)*.54)
           + .43*wander(.69) + .09*wander(.068))
    c = phase(rev)
    intake = (.5*np.sin(2*c+.1) + .24*np.sin(3*c+.76)
              + .38*np.sin(4*c+.86) + .28*np.sin(6*c-1)
              + .18*np.sin(8*c-.9) + .07*np.sin(12*c))
    road = (.40*band(156, 531) + .28*band(442, 998)
            + .18*band(720, 1600)) * (1+.20*wander(.34))
    tyre = .1*band(435, 1093)*(bulge(T, 5.98, .015, .14)
                               + .69*bulge(T, 6.39, .02, .11))
    # The cart is in front of this lane. Keep the travelling motor well
    # behind it, with a trace of road hiss as it crosses the two gaps.
    # The vehicle keeps moving on either side of the shot.
    gaps = (.90*bulge(T, 5.47, .315, .417) + bulge(T, 6.59, .25, .46))
    source = unit(intake*(.30+.79*throttle) + (.65+.28*gaps)*road + tyre)
    travel = ramp(T, 3.54, 10.12)
    far = spatial(source, (.22, -.63, -.46, -.35), (570, 1060, 790, 490),
                  (.30, .48, .4, .30), drift=.604*travel)
    through = curve(T, (2.20, 0), (4.18, .30), (5.54, .85),
                    (6.07, .80), (6.59, .96), (7.78, .68),
                    (9.59, .18), (11.80, 0))
    return far*(through*change(*gain([-46, -39.2, -43.5, -52])))[:, None]


def stamp(track, at, sound, peak):
    """Place an isolated contact. 'peak' is in dB before perspective."""
    start = round(at*SR)
    n = len(sound)
    assert 0 <= start and start+n <= N
    sound = sound.copy()
    k = min(int(.002*SR), n//4)
    sound[:k//3] *= ease(np.linspace(0, 1, k//3))
    sound[-k:] *= ease(np.linspace(1, 0, k))
    track[start:start+n] += gain(peak)*sound / np.max(np.abs(sound))


def flutter(track, at, peak, scale, hard):
    """One buckle of fabric. scale=1 is narrow tape, lower is heavier.

    The rushing edge arrives first, followed by a change of tension, a much
    shorter high crumple and a downward bend in the membrane resonances.
    """
    stretch = scale**(-.78)*rng.uniform(.85, 1.19)
    n = round(.155*SR*stretch)
    t = np.arange(n)/(SR*stretch) - .034
    s = np.maximum(t, 0.)
    body = band(280*scale, 1160*scale, n)
    edge = band(1170*scale, 3510*scale**.7, n)
    tip = band(2730*scale**.8, 7590*scale**.5, n)
    buf = (.62*body+.39*edge)*bulge(t, -.011, .009, .033)
    attack = ramp(t, -.0026, .0012)
    bend = (s+.0048*(1-np.exp(-s/.005)))*TAU*scale*stretch
    flex = (np.sin(bend*rng.uniform(385, 510))
            + .52*np.sin(bend*739) + .32*np.sin(bend*1198))
    wrinkle = (.60*body+.72*edge)*np.exp(-s/.017)
    crack = tip*np.exp(-s/.0065)*(.26+hard)
    buf += attack*((.61+hard)*flex*np.exp(-s/.010)+wrinkle+crack)
    buf += .32*(edge+.42*tip)*bulge(t, rng.uniform(.012, .028), .004, .012)
    stamp(track, at - .034*stretch, buf, peak)


def ripples(track, at, count, dt, peak, scale):
    for j in range(count):
        flutter(track, at, peak+rng.uniform(-3, 2.7),
                scale*rng.uniform(.82, 1.19), rng.uniform(.07, .46))
        at += dt*rng.uniform(.58, 1.44)


def ribbon():
    tape = np.zeros(N)
    ripples(tape, .486, 4, .078, -26, .97)
    # A bow, rapid reversal on the third beat, loose tail after the pull.
    ripples(tape, .968, 3, .056, -20.7, 1.06)
    flutter(tape, film(29), -11.8, 1.1, 1.14)
    flutter(tape, 1.204, -17.4, .92, .8)
    ripples(tape, 1.29, 3, .069, -22, .91)
    ripples(tape, 1.77, 2, .107, -26.5, .76)
    ripples(tape, 2.85, 4, .084, -24.8, .79)
    flutter(tape, 3.142, -19., .93, .64)
    flutter(tape, 3.204, -21.8, 1.09, .49)
    ripples(tape, 4.56, 3, .093, -22.6, .76)
    ripples(tape, 5.68, 5, .061, -20., 1.01)
    flutter(tape, 5.936, -13., .97, 1.09)
    ripples(tape, 8.14, 4, .068, -21.8, .91)
    y = spatial(tape, (-.36, -.62, -.67, -.66),
                (6650, 3360, 1800, 1600), (.16, .44, .3, .22),
                drift=.24*ramp(T, 1.12, 2.64)-.24*ramp(T, 3.39, 4.04))
    return y*change(*gain([0, -10.2, -15, -21]))[:, None]


def dust():
    """One gust low across the joints. No repeated clock of separate ticks."""
    x = np.zeros(N)
    n = int(1.13*SR)
    t = T[:n]
    hiss = (.65*band(1280, 2640, n) + band(2870, 7130, n)
            + .34*band(5830, 10300, n))
    stamp(x, 2.37, hiss*bulge(t, .55, .16, .235)
          * (1+.36*wander(.037, n)), -28.6)
    for at in rng.normal(2.92, .193, 104):
        n = int(rng.uniform(.0028, .0085)*SR)
        f = rng.uniform(2200, 5350)
        pulse = band(f, 1.67*f, n)*np.exp(-T[:n]*4/T[n])
        stamp(x, at, pulse, rng.uniform(-43, -37))
    pan = -.50 + .96*ramp(T, 2.52, 3.38)
    return point(low(x, 8950), pan)


def skirt():
    """The larger, loaded intake cover has a much lower voice than the tag."""
    x = np.zeros(N)
    for at, strength in [(6.245, -14.3), (6.414, -17.9), (8.429, -20.2)]:
        flutter(x, at, strength, .326, .32)
        flutter(x, at+.062, strength-5.3, .41, .45)
        n = int(.47*SR)
        t = T[:n]
        billow = (.79*band(96, 256, n)+.45*band(227, 592, n)
                  + .24*band(480, 1555, n)) * bulge(t, .225, .074, .083)
        stamp(x, at-.24, billow, strength-7.2)
    return spatial(x, (.5, .04, -.19, -.3), (2600, 2130, 3510, 2100),
                   (.31, .45, .31, .26))*gain(-3.35)


def thump(x, at, strength, modes, scale, hard):
    """Padded impact coupling to a thin shell with inharmonic modes."""
    n = int(.29*SR)
    t = T[:n]
    buf = np.zeros(n)
    for freq, amp, decay in modes:
        a = amp*rng.uniform(.69, 1.27)
        phi = TAU*freq*(t+.00043*(1-np.exp(-t/.0052)))
        buf += a*np.sin(phi)*np.exp(-t/decay)
    attack = ramp(t, 0., .0028/hard)
    pulse = (band(195*scale, 816*scale, n)
             + .66*hard*band(830*scale, 2730*scale, n))
    buf = buf*attack + .68*hard*pulse*attack*np.exp(-t/.012)
    stamp(x, at, buf, strength)


def hose():
    # A yielding hose and a brighter, longer-lived metal side panel.
    shell = [(143, .85, .024), (237, .62, .040), (394, .71, .055),
             (621, .59, .042), (1014, .58, .043), (1371, .26, .026)]
    x = np.zeros(N)
    for at, strength, hardness in [(3.59, -24, .47), (3.724, -29., .62),
                                   (4.974, -15., .91), (5.123, -17.8, .72),
                                   (5.207, -22., .55), (5.269, -27., .42),
                                   (7.884, -18.4, .75), (8.01, -21., .65)]:
        thump(x, at, strength, shell, 1., hardness)
    # The ribs are regularly spaced on the hose. Gusts load the hose
    # unevenly. Travel is in rib spacings and includes a small slip
    # back after impact on the long stroke.
    for at, path, level in [
        (3.46, ((0., .08), (.058, 1.4), (.129, 3.18), (.19, 3.46)), -29.),
        (4.781, ((0., 0.), (.043, .68), (.136, 3.13), (.193, 5.37),
                 (.217, 5.08)), -22.),
        (7.758, ((0., .44), (.083, 1.99), (.125, 3.76), (.181, 4.3)), -23.5),
    ]:
        n = int(.218*SR)
        t = T[:n]
        times, spacings = np.asarray(path).T
        # Smooth over the corners of the travel, preserving a short recoil.
        travel = np.interp(t, times, spacings)
        kernel = np.hanning(round(.018*SR)+1)
        travel = np.convolve(np.pad(travel, len(kernel)//2, mode='edge'),
                             kernel/kernel.sum(), mode='valid')
        slip = np.minimum(1, np.sqrt(abs(np.gradient(travel))*SR/25))
        rib = np.exp(2.75*(np.cos(TAU*travel)-1))
        drag = (.47*band(192, 395, n) + band(415, 1337, n)
                + .55*band(1360, 2970, n)) * (.19+rib)*slip
        drag *= ramp(t, .0, .046)*(1-ramp(t, times[-1]-.046, times[-1]))
        stamp(x, at, drag, level)
    y = spatial(x, (.59, -.27, -.54, -.46),
                (4800, 2600, 1600, 1500), (.17, .44, .32, .24))
    return y*change(*gain([0, -2.85, -6, -7]))[:, None]


def crumple(x, at, duration, strength, scale, fray):
    """Crumpling cotton. Unequal folds carry small groups of fibre noises."""
    n = round(duration*SR)
    t = T[:n]
    drape = np.zeros(n)
    for u in rng.uniform(.09, .91, round(8+duration*23)):
        width = rng.uniform(.002, .026)
        drape += rng.uniform(.55, 1.0)*bulge(t, u*duration, width*.52, width)
    drape *= np.sin(np.pi*t/duration)**1.23
    seam = (.78*band(259*scale, 776*scale, n)
            + .66*band(699*scale, 1690*scale, n))
    nap = (.74*band(1550*scale, 3360*scale, n)
           + .43*band(3600*scale, 7620*np.sqrt(scale), n))
    folds = (.61*drape+.57*np.sin(np.pi*t/duration)**2)
    buf = seam*folds + fray*nap*drape*(1+.42*wander(.003, n))
    stamp(x, at, buf, strength)


def second_cleaner():
    shirt = np.zeros(N)
    panel = [(124, 1., .036), (202, .77, .041), (328, .58, .032),
             (513, .3, .024), (738, .14, .021)]
    # Two views of a change in posture. At 60 m it is mostly a silhouette.
    crumple(shirt, 6.82, .44, -20.4, .74, .59)
    thump(shirt, 7.026, -15, panel, .71, .43)
    crumple(shirt, 9.56, .67, -16.7, .79, .88)
    crumple(shirt, 9.88, .40, -18., 1.06, .68)
    ripples(shirt, 9.85, 4, .089, -21.1, .50)
    crumple(shirt, 10.54, .38, -18.1, .71, .49)
    thump(shirt, 10.756, -16.9, panel, .66, .52)
    thump(shirt, 10.852, -23.5, panel, .60, .39)
    crumple(shirt, 11.49, .49, -18.9, .96, .6)
    # The clean rag in the other hand has a quicker, lighter edge.
    flutter(shirt, 11.703, -14.3, .70, .54)
    ripples(shirt, 11.77, 3, .061, -21.1, .83)
    crumple(shirt, 13.11, .36, -24.0, .80, .7)
    crumple(shirt, 15.17, .42, -27.5, .68, .67)
    y = spatial(shirt, (.6, .15, .34, .57), (1200, 1330, 5440, 6770),
                (.42, .56, .22, .15))
    return y*change(*gain([-23., -20., -2.8, -1.4]))[:, None]


def hem():
    x = np.zeros(N)
    for at, length, level in [(10.28, .27, -20.), (12.29, .32, -20.1),
                              (13.43, .25, -23.0), (14.80, .19, -24.7)]:
        crumple(x, at, length, level, 1.14, 1.0)
        ripples(x, at+.05, round(length/.068), .069, level-4.3, .64)
    # The fold rubs with the lifting hand. The loose corner trails
    # behind it and loses tension as the pad lets go of the pane.
    crumple(x, 16.48, .43, -28.9, 1.14, .72)
    edge = np.zeros(N)
    ripples(edge, 16.71, 6, .069, -28.1, .64)
    _, _, _, pressure, _, _ = stroke()
    slack = 1-ramp(pressure, .01, .35)
    x += edge*(1-.55*slack)
    y = spatial(x, (.64, .08, .1, .128), (850, 1170, 4010, 11300),
                (.48, .56, .22, .077), drift=.18*ramp(T, 16.54, 17.18))
    return y*change(*gain([-25, -21, -6.7, -.6]))[:, None]


@cache
def stroke():
    """Trace an oval over four 100 mm panes, each 90 mm from centre.

    The cloth, thumb and trailing edge share the same pressure history.
    Distances in this model are for Foley. They are taken from shared._ports
    without loading bpy. +x aft, +y starboard. Finish S3 heading to port.
    The last short stroke is a translation after the hand checks.
    """
    turn = curve(T, (8.8, .37), (9.55, .61), (10.19, .29),
                 (10.95, .54), (11.49, .29), (12.12, .41),
                 (12.76, .525), (13.23, .55), (13.95, .206),
                 (14.36, .45), (14.81, .54), (15.35, 0.))
    a = phase(turn*(1+.063*wander(.134)))
    a += np.pi - a[round(12.77*SR)]
    last = ramp(T, 15.54, 16.31)
    lift = ramp(T, 16.45, 16.95)
    x = (.106*np.cos(a) + .012*np.cos(.74*a-.2) + .081*last - .033*lift)
    y = (.079*np.sin(a) - .008*np.sin(.38*a+.5) - .067*last + .029*lift)
    v = SR*np.hypot(np.gradient(x), np.gradient(y))
    pressure = curve(T, (8.9, 0.), (9.57, .57), (10.78, .96), (11.45, .55),
                     (12.57, .83), (13.14, .71), (film(337), 1.17),
                     (14.34, .94), (14.79, .754), (15.32, .51), (15.85, .89),
                     (16.3, .72), (16.63, .41), (16.97, 0.))
    shiver = .12*wander(.146)+.057*wander(.042)
    # The thumb steadies the pad as the pressure settles on frame 337.
    pressure *= 1 + shiver*(1-bulge(T, film(337), .17, .18))
    # Retainers catch fibres over the area of contact. A pane damps the
    # high rasp, the metal around it brings that rasp forward briefly.
    rims = np.zeros(N)
    glass = np.zeros(N)
    for dx, dy, radius in ((.09,0,.05), (0,.09,.05), (-.09,0,.05),
                           (0,-.09,.05), (0,0,.016)):
        dr = np.hypot(x-dx, y-dy) - radius
        rims += np.exp(-.5*((dr-.005)/.012)**2)
        glass += 1-ramp(dr, -.017, .016)
    return x, y, v, pressure, rims, glass


def cloth_pan():
    # Projection of the pad onto screen right in the last camera zone.
    x, y = stroke()[:2]
    return (.90*x-.425*y)*1.30


def polish():
    _, _, v, pressure, rims, glass = stroke()
    # Move through random weave by *distance*, slowing the texture at
    # reversals. Separate the noise of the pile from the moving contact.
    q = np.cumsum(v)/.32
    n = int(q[-1])+3
    def along(lo, hi):
        return np.interp(q, np.arange(n), band(lo, hi, n))
    weave = (.68*along(286, 850) + .56*along(965, 2010)
             + .29*along(2060, 3830))
    scatter = 1+.22*wander(.018)+.125*wander(.0051)
    loaded = pressure*glass*(1-ramp(v, .09, .253))
    # The pad flattens against the pane under the thumb. The hand takes
    # some weight off the cloth on the quick turn that follows.
    loading = pressure*np.power(v/.32, .62)*scatter*(1+.17*loaded)
    shade = (1.04+.13*rims-.19*glass)
    rub = (.57*weave + .35*band(260, 693) + .42*band(739, 1860))
    fibres = (.42*band(1470, 3180) + .28*band(2910, 6380)
              + .115*band(6500, 9970))
    bright = (.35+1.20*v+.17*rims-.21*glass)*(1+.17*wander(.024))
    # Below the moving nap a slight grip is heard only under load on glass.
    # Frequency slides with the rate at which the weave clears the contact.
    grip = resonant_air(539 + 893*v + 196*pressure, 86, 912)
    stick = .40*grip*pressure**2*glass*(1+.27*along(18, 32))
    sound = (rub*shade + fibres*bright + stick)*loading
    y = spatial(sound, (.6, .12, .024, 0), (1510, 1650, 4650, 12850),
                (.42, .56, .24, .064), drift=cloth_pan()*change(.1, .1, .37, 1))
    lean = WEIGHTS[2]*roof_lean(T)
    return y*gain(change(-65, -58, -38.4, -29.45)+4.32*lean)[:, None]


def thumb():
    """Compress and release the folded pad. Grit stays inside the contact."""
    x = np.zeros(N)
    crumple(x, 13.756, .46, -19.25, .68, .64)
    crumple(x, 13.917, .213, -22.1, .85, .59)
    crumple(x, 14.21, .20, -25.9, 1.19, .74)
    crumple(x, 15.12, .32, -24.7, .66, .66)
    crumple(x, 15.52, .16, -24., .89, .63)
    crumple(x, 16.36, .37, -23.0, .81, .56)
    crumple(x, 16.63, .24, -23.6, 1.06, .76)
    for centre, width, count, level in [(13.99, .049, 32, -34),
                                        (14.47, .036, 18, -32),
                                        (15.56, .024, 11, -36),
                                        (16.73, .046, 23, -35)]:
        for at in rng.normal(centre, width, count):
            n = int(rng.uniform(.002, .014)*SR)
            t = T[:n]
            f = rng.uniform(1280, 4250)
            bite = (band(f*.64, f*1.56, n) + .66*np.sin(f*TAU*t))
            stamp(x, at, bite*np.exp(-3*t/t[-1]), level+rng.uniform(-3, 3))
    _, _, v, pressure, _, glass = stroke()
    # The thumb is just inside the moving fold. A low, short squeeze over
    # the pane changes the colour of the turn. Let the pile open up again
    # in little bunches as contact rolls off one edge at a time.
    pinch = pressure**2 * glass * (1-ramp(v, .105, .215))
    x *= .82 + .33*pinch
    start, n = round(13.73*SR), round(.544*SR)
    t = T[start:start+n]
    squeeze = (band(174, 526, n) + .48*band(486, 994, n))
    squeeze *= pinch[start:start+n]*bulge(t, 14., .067, .104)
    stamp(x, 13.73, squeeze*(1+.31*wander(.011, n)), -24.)
    # Individually yielding groups of fibres, broad in frequency. As the
    # pad lifts, fewer loose threads still touch and those are brighter.
    for t0, width, count, level in [(16.54, .055, 34, -33.8),
                                    (16.676, .043, 29, -33.4),
                                    (16.79, .024, 16, -34.8),
                                    (16.864, .015, 7, -38.)]:
        for at in rng.normal(t0, width, count):
            n = round(rng.uniform(.009, .029)*SR)
            u = T[:n]/T[n]
            tension = .75 + .6*ramp(at, 16.54, 16.90)
            tuft = band(610*tension, 3290*tension, n)
            stamp(x, at, tuft*ramp(u, 0., .13)*np.exp(-4.6*u),
                  level+rng.uniform(-3., 3.))
    return spatial(x, (.59, .14, .07, -.021), (1450, 1670, 3750, 11700),
                   (.4, .48, .24, .055), drift=cloth_pan())


def encode(mix):
    # One constant trim over the entire scene, leaving space for the score.
    scale = min(gain(-24.) / rms(mix), gain(-4.8) / np.max(np.abs(mix)))
    # Triangular dither of two quantizer steps peak-to-peak.
    dither = (rng.random(mix.shape) - rng.random(mix.shape))
    data = np.rint(mix * (32768*scale) + dither)
    assert data.shape == (N, 2) and np.max(np.abs(data)) < 32768*gain(-3)
    pcm = data.astype('<i2')
    name = HERE / 'ambience.wav'
    tmp = HERE / 'ambience.wav.part'
    with wave.open(str(tmp), 'wb') as w:
        w.setparams((2, 2, SR, N, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp), 'rb') as w:
        assert w.getparams()[:5] == (2, 2, SR, N, 'NONE')
        readback = np.frombuffer(w.readframes(N), dtype='<i2').reshape(-1, 2)
        assert np.array_equal(readback, pcm)
    tmp.replace(name)
    return readback.astype(float)/32768, scale


def bands(x):
    """Parseval energy fractions, summing power across channels."""
    n = len(x)
    powers = np.sum(np.abs(np.fft.rfft(x, axis=0))**2, axis=1)
    powers[1:(-1 if n % 2 == 0 else None)] *= 2
    fn = np.arange(len(powers), dtype=np.int64)*SR
    lo = powers[fn < 200*n].sum()
    hi = powers[fn > 2000*n].sum()
    total = powers.sum()
    assert np.isclose(total/n, np.sum(x*x))
    return 100*np.array([lo, total-lo-hi, hi])/total


def reconstructed_peak(x):
    """4x bandlimited interpolation between samples for a second peak check."""
    result = 0.
    for channel in x.T:
        z = np.fft.rfft(channel)
        z[-1] *= .5
        up = 4*np.fft.irfft(z, 4*len(channel))
        result = max(result, np.max(np.abs(up)))
    return result


def report(x, scale, levels):
    """Refresh only the measurements below the hand-written spotting list."""
    def corr(buf):
        return np.corrcoef(buf.T)[0, 1]

    def line(label, buf):
        pk = np.max(np.abs(buf))
        avg = rms(buf)
        return (f'| {label} | {pk:.6f} | {db(pk):.2f} | {avg:.6f} | '
                f'{db(avg):.2f} | {corr(buf):+.4f} |')

    up_peak = reconstructed_peak(x)
    mono_loss = db(rms(x.mean(axis=1))/rms(x))
    assert db(up_peak) < -3 and -.2 < corr(x) < .9
    assert all(-.2 < corr(x[s]) < .9 for s in SHOTS)
    heading = '## WAV measurements'
    notes = HERE / 'SOUNDNOTES.md'
    intro = notes.read_text(encoding='utf-8').split(heading)[0].rstrip() if notes.exists() else ''
    rows = [
        intro, '', heading, '',
        f'Checked the encoded PCM read back from disk. The file runs **{len(x)/SR:.3f} s** '
        f'at {SR:,} Hz in two channels of signed 16-bit PCM. '
        f'It contains {len(x):,} stereo sample frames ({len(x):,} samples per channel, '
        f'{x.size:,} individual samples) over 447 film frames, exactly 2,000 sample frames each.',
        '',
        f'The outer fades last 0.400 s and 0.600 s. One gain adjustment of {db(scale):+.2f} dB '
        'applies throughout, followed by triangular dither. '
        f'The peak after 4× bandlimited interpolation is {db(up_peak):.2f} dBFS. '
        f'Folding to (L + R) / 2 changes the RMS by {mono_loss:+.2f} dB.',
        '',
        '### Levels and stereo', '',
        'Peak is the largest absolute sample on either channel. RMS pools both channels. '
        'Linear values use 32,768 counts as full scale. L/R is the Pearson correlation. '
        'The last time interval covers the remaining 625 ms.', '',
        '| Interval in seconds | Peak | Peak dBFS | RMS | RMS dBFS | L/R |',
        '|---|---:|---:|---:|---:|---:|',
        line('**Entire file**', x),
    ]
    rows += [line(f'S{i}', x[s]) for i, s in enumerate(SHOTS, 1)]
    for i in range(0, N, SR):
        end = min(N, i+SR)
        rows.append(line(f'{i/SR:g}–{end/SR:g}', x[i:end]))
    rows += ['', '### Layer RMS in dBFS', '',
             'Each value spans the entire shot, including pauses, fades, perspective changes '
             'and the final gain. The measurements precede the shared dither. '
             'A dash marks an inactive source, including filter rounding below −200 dBFS.', '',
             '| Source | S1 | S2 | S3 | S4 |', '|---|---:|---:|---:|---:|']
    for label, values in levels.items():
        cells = [f'{db(scale*v):.2f}' if scale*v >= 1e-10 else '—' for v in values]
        rows.append('| ' + ' | '.join([label]+cells) + ' |')
    floor = db(np.max(list(levels.values()), axis=0) / levels['Atlantic air bed'])
    assert np.all((floor >= 20) & (floor <= 30))
    rows += ['', 'The shore bed sits ' + ', '.join(f'{v:.1f}' for v in floor)
             + ' dB below the strongest layer in S1 through S4 respectively.', '',
             '### Energy by frequency', '',
             'Percent of summed channel power from the one-sided Fourier transform of each interval. '
             'Both boundary frequencies belong to the middle band.', '',
             '| Interval | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz |',
             '|---|---:|---:|---:|']
    for label, segment in [('Entire file', x)] + [(f'S{i}', x[s]) for i, s in enumerate(SHOTS, 1)]:
        a, b, c = bands(segment)
        rows.append(f'| {label} | {a:.2f}% | {b:.2f}% | {c:.2f}% |')
    rows += ['', '### Cut continuity', '',
             'Each perspective change is a 48 ms smooth crossfade centred on the frame boundary. '
             'The table gives the largest absolute difference of adjacent samples on the same '
             'channel within 100 ms either side of the cut. Offset is the time of the later '
             'sample relative to the cut. The last column checks just the pair spanning the cut.', '',
             '| Edit | Time s | Sample frame from zero | Max Δ counts | Max Δ full scale | Channel | Offset ms | At cut Δ full scale |',
             '|---|---:|---:|---:|---:|---|---:|---:|']
    for i, c in enumerate(CUTS, 1):
        radius = SR//10
        delta = np.abs(np.diff(x[c-radius:c+radius+1], axis=0))
        j, ch = np.unravel_index(delta.argmax(), delta.shape)
        peak = delta[j, ch]
        offset = (j+1-radius)*1000/SR
        seam = np.max(np.abs(x[c]-x[c-1]))
        rows.append(f'| S{i} → S{i+1} | {c/SR:.6f} | {c:,} | {round(32768*peak):,} | '
                    f'{peak:.6f} | {"LR"[ch]} | {offset:+.3f} | {seam:.6f} |')
    draft = notes.with_suffix('.md.part')
    draft.write_text('\n'.join(rows)+'\n', encoding='utf-8')
    draft.replace(notes)


def main():
    stroke.cache_clear()
    rng.bit_generator.state = np.random.default_rng(SEED).bit_generator.state
    mix = np.zeros((N, 2))
    levels = {}
    for label, make in (
        ('Atlantic air bed', shore),
        ('Trade wind', trades),
        ('Ground power', ground_power),
        ('Service vehicle', service),
        ('Ribbon and tags', ribbon),
        ('Apron grit', dust),
        ('Intake skirt', skirt),
        ('Hose on panel', hose),
        ('Second cleaner', second_cleaner),
        ('Free hem', hem),
        ('Polishing cloth', polish),
        ('Thumb and fold', thumb),
    ):
        y = make()*TAILS[:, None]
        mix += y
        levels[label] = np.asarray([rms(y[s]) for s in SHOTS])
        print(label, 'pre-trim RMS', db(levels[label]).round(2),
              'peak', round(db(np.max(np.abs(y))), 2), flush=True)
    pcm, scale = encode(mix)
    report(pcm, scale, levels)
    print('Trim', db(scale), 'dB, peak', db(np.max(np.abs(pcm))), 'rms', db(rms(pcm)))
    print('L/R', np.corrcoef(pcm.T)[0, 1])


if __name__ == '__main__':
    main()
