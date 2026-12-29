"""The weight comes back | scene I, Fort-Lamy.  Run with Blender's Python.

This is an offline synthesis and print. All times are local to the scene.
No input audio, plug-ins, or Blender runtime.
"""
from pathlib import Path
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
FS = 48000
SPF = FS // 24
N = FS * 11667 // 1000
T = np.arange(N) / FS
TAU = 2 * np.pi
CUTS = (84 * SPF, 168 * SPF)
BOUNDS = (0, *CUTS, N)
SHOTS = [slice(a, b) for a, b in zip(BOUNDS, BOUNDS[1:])]
REAR, FRONT, LOAD, NOSE = [(f - 1) / 24 for f in (113, 117, 127, 211)]
# Seconds to rolling speed, near pair first. The same wheel histories
# govern the brief skid and the onset of the running harmonics.
SPIN_UP = {REAR: (.186, .194, .221, .189),
           FRONT: (.143, .167, .174, .151), NOSE: (.139, .150)}
SPEED0 = 172 * 1852 / 3600 - 3 * np.cos(np.deg2rad(26))
C = 350.7   # m/s, hot air
R_MAIN, R_NOSE = .5715, .3937
AXLE_GAP = 1.615
CUT_TIME = .050


def rms(x):
    return np.sqrt(np.mean(x*x))


def unit(x):
    return x / max(rms(x), 1e-12)


def gain(db):
    return 10 ** (db / 20)


def ease(x):
    x = np.clip(x, 0, 1)
    return x*x*(3 - 2*x)


def ramp(t, a, b):
    return ease((t-a)/(b-a))


def shape(t, *knots):
    """Monotone interpolation with a horizontal tangent at each control."""
    xx, yy = np.asarray(knots).T
    p = np.interp(t, xx, np.arange(len(xx)))
    k = np.minimum(p.astype(np.int32), len(xx)-2)
    return yy[k] + (yy[k+1]-yy[k])*ease(p-k)


def ride(*knots):
    return gain(shape(T, *knots))


AB, BC = [ramp(T, i/FS - CUT_TIME/2, i/FS + CUT_TIME/2) for i in CUTS]
FADE = np.sin((np.pi/2)*np.clip(T/.4, 0, 1))**2
FADE *= np.sin((np.pi/2)*np.clip((T[-1]-T)/.6, 0, 1))**2


def angle(a, b, c):
    """50 ms complementary crossfades for coherent variations of a stem."""
    return a + (b-a)*AB + (c-b)*BC


def level(a, b, c):
    return angle(gain(a), gain(b), gain(c))


def spread(x, p):
    """Energy-normalized pan, accepting either a mono source or a stereo field."""
    w = np.sqrt(np.array([1-p, 1+p]).T)
    return (x[:, None] if x.ndim == 1 else x)*w


def scale(x, a):
    return x*np.asarray(a)[..., None]


def delay(x, seconds):
    """Fractional delay with zero pre-history, also used for moving reflections."""
    n = len(x)
    i = np.arange(n)
    j = i - seconds*FS
    if x.ndim == 1:
        return np.interp(j, i, x, left=0., right=0.)
    return np.column_stack([np.interp(j, i, v, left=0., right=0.) for v in x.T])


def point(x, p):
    """A compact source, with a small arrival difference at the ears."""
    if p == 0:
        return spread(x, 0.)
    y = delay(x, abs(p)*.00056)
    return spread(np.column_stack((y, x) if p > 0 else (x, y)), p)


def moving(x, pan, spacing):
    """Fractional arrival times for sources moving within a stereo pair."""
    a = pan*spacing/C
    return spread(np.stack([delay(x, np.maximum(a, 0.)),
                            delay(x, np.maximum(-a, 0.))], axis=1), pan)


def add(dst, start, x):
    k = round(start*FS)
    length = min(len(x), len(dst)-k)
    dst[k:k+length] += x[:length]


def noise(rng, lo, hi, n=N, *, slope=0., order=3, grain=0.):
    """One independent, non-looping band, with soft skirts and optional grit.

    Sparse signed excitations through the same filter give the contact surface
    a distribution with heavier tails. Extra buffer isolates the two ends.
    """
    m = ((n + 2399)//1200+1)*1200
    f = np.fft.rfftfreq(m, 1/FS)
    f[0] = 1.
    h = (f/lo)**slope / np.sqrt((1+(lo/f)**(2*order))*(1+(f/hi)**(2*order)))
    h[0] = 0.
    if grain:
        v = np.zeros(m)
        k = rng.integers(0, m, round(m*grain/FS))
        np.add.at(v, k, rng.normal(size=len(k))*gain(rng.uniform(-3, 3, len(k))))
        z = np.fft.rfft(v)
    else:
        z = rng.normal(size=len(f)) + 1j*rng.normal(size=len(f))
    return unit(np.fft.irfft(z*h, m)[600:n+600])


def drift(rng, hz, n=N):
    """Smooth aperiodic motion. Randomly spaced knots with bounded levels."""
    count = max(5, int(n*hz/FS * 1.7) + 5)
    k = np.cumsum(rng.uniform(.58, 1.42, count)) - 2.
    y = rng.uniform(-1., 1., count)
    return np.interp(np.arange(n)*(hz/FS), k, y)


def breathe(rng, *detail, n=N):
    v = 0.
    for hz, db in detail:
        v += drift(rng, hz, n)*db
    return gain(v)


def wash(rng, lo, hi, coherence, **kw):
    """Coherent centre plus two independent edges. Result is mono compatible."""
    s = noise(rng, lo, hi, **kw)*np.sqrt(coherence)
    return np.column_stack([s + np.sqrt(1-coherence)*noise(rng, lo, hi, **kw)
                            for _ in range(2)])


def phase(hz):
    return np.cumsum(hz)*(TAU/FS)


def field_wind():
    rng = np.random.default_rng(2003)
    # An open, steady floor. Let the small bright leaf noises through as the
    # near gear falls away in the long shot.
    base = wash(rng, 65, 420, .40, slope=-.40)
    leaf = wash(rng, 380, 1830, .17, slope=-.60)
    edge = wash(rng, 1450, 4950, .12, slope=-.68, grain=9200)
    air = base + scale(leaf, level(-5, -6, -2)*breathe(rng, (1.2, 3), (4.2, 1.7)))
    air += scale(edge, level(-15, -16, -9)*breathe(rng, (2.5, 3.8), (14., 1.2)))
    p = angle(.22, -.23, -.16) + .13*drift(rng, 1.2)
    g = level(-29, -26.5, -33)*breathe(rng, (.76, 2.1), (3.9, .6))
    g *= ride((0,0.), (7.47,0.), (9.02,.3), (11.45,3.7))
    return scale(spread(air, p), g)


def airframe():
    rng = np.random.default_rng(212)
    # Eddy scales from the leg down to the hose bundle, wide at the edges.
    # The low part swells in pockets. The finer roar occasionally breaks away.
    buffet = wash(rng, 39, 168, .61, slope=-.45)
    wake = wash(rng, 148, 815, .36, slope=-.55)
    shear = wash(rng, 650, 2700, .21, slope=-.50)
    skin = wash(rng, 2230, 7550, .12, slope=-.67, order=4)
    x = scale(buffet, level(-4.9, -3.4, -4.1)*breathe(rng, (2, 3.6), (8.3, 2.4), (29, 1.2)))
    x += scale(wake, level(-4.5, -5.6, -4.2)*breathe(rng, (2.9, 2), (12, 1.3)))
    x += scale(shear, level(-9.4, -7.7, -11)*breathe(rng, (1.5, 2), (5.7, 1.6), (34, .8)))
    x += scale(skin, level(-14.2, -10.8, -19)*breathe(rng, (2, 1.6), (9., 1.2)))
    # Path difference to the strip collapses as the wheels descend. Keep this
    # return darker than the direct path. The distant angle has diffuse spill.
    h = np.maximum(0., (REAR-T)*2.42)
    path = np.hypot(6, 2*h+4) - np.hypot(6, 1.8)
    return_a = delay(.62*buffet + .92*wake + .29*shear, path/C)
    # Second mount is near axle height. The reflected wake off the bottom
    # of the leg almost catches its direct sound just before the tyres meet.
    close_path = np.hypot(2.25, 2*h+1.56) - np.hypot(2.25, .51)
    return_b = delay(.67*buffet + .66*wake + .31*shear, close_path/C)
    return_c = delay(.68*buffet + .60*wake, .038)
    x += scale(return_a, .53*(1-AB)) + scale(return_b, .54*(AB-BC))
    x += scale(return_c[:, ::-1], .38*BC)
    # Let the high edge of the wake, already there under the wheel sound,
    # rise into the final unbroken bar. Thin out the buffeting underneath.
    exhale = ramp(T, NOSE-.45, 11.31)
    x += scale(.42*shear+.13*skin-.23*buffet, exhale)
    # Leave a small breath immediately in front of the contact.
    contour = ride((0,-10.7), (.86,-4.7), (1.6,-5.3), (2.49,-2.4), (3.43,-1.4),
                   (4.4,.2), (REAR-.025,-5.25), (REAR+.22,-9.2),
                   (6.65,-7.8), (8.3,-8.5), (11.36,-4.72))
    p = angle(.075, -.08, .03) - .24*BC*ramp(T, 7, 11.4) + .07*drift(rng, 2.3)
    return scale(spread(x, p), contour*level(0, .9, -7.8))


def engines():
    rng = np.random.default_rng(593)
    y = np.zeros((N, 2))
    # Thread of 103 Hz at the head. Four independent shaft histories and two
    # rows of much faster, more diffuse blade noise, no reheat or thrust cue.
    power = shape(T, (0,1.), (2.13,1.015), (3.28,.98), (4.96,.86),
                  (8.15,.706), (11.667,.66))
    height = np.maximum(0., (REAR-T)*2.42)
    for i, ratio in enumerate([.983, 1., 1.013, 1.022]):
        starboard = i < 2
        # Each spool responds to the throttle with its own small lag.
        run = np.interp(T-(.043,.155,.012,.09)[i], T, power)
        core = np.interp(T-(.18,.24,.13,.20)[i], T, power)
        n = 103*ratio*run*(1 + .004*drift(rng, 2.1) + .0014*drift(rng, 13))
        a = phase(n)
        b = phase((.61+.39*core)*(138+1.35*i+drift(rng, 3.1)))
        offset = rng.uniform(0, TAU, 6)
        shaft = (.445*np.sin(a + offset[0]) + .23*np.sin(b + offset[1])
                 + .119*np.sin(2*a + offset[2]) + .095*np.sin(3*b + offset[3]))
        shaft *= breathe(rng, (1.6, 2.5), (7.3, 1.7))
        # As turbulence crosses each duct the narrow blade tone spills
        # into rough sidebands. The faster row loses coherence first.
        duct = np.random.default_rng(5930+i)
        eddy = .5 + .5*drift(duct, 2.35)
        clear = .5 + .5*drift(duct, 1.48)
        whine = np.sin(18*a + offset[4] + (.65+.92*eddy)*noise(rng, 8, 78))
        whine *= .65 + .32*noise(rng, 2, 96)
        whine *= .76 + .59*clear
        whine += (.17+.35*eddy)*np.sin(23*b + offset[5] +
                                      (1.18+.86*clear)*noise(rng, 13, 152))
        whine += .37*np.sin(7*b + offset[1] + .77*noise(duct, 6, 25))
        whine *= breathe(rng, (1.4, 3.2), (7, 2.))
        low = noise(rng, 36, 155, slope=-.3)
        mid = noise(rng, 149, 720, slope=-.64)
        hiss = noise(rng, 670, 4090, slope=-.68)
        rumble = .70*low + .46*mid + .049*(low**2-1)
        rumble *= breathe(rng, (1.55, 3.4), (7., 1.7), (18, 1.25))
        # The under-wing camera looks into the inlets. In the second angle
        # it is below and behind the lip, in the lee of the truck.
        inlet = level(-5.6 if starboard else -9.2, -13.3, -12.6)
        direct = rumble + shaft + inlet*whine
        direct += level(-10, -11, -16)*hiss*(1+.09*low)
        # Short, descending ground image in the aircraft mounts.
        d = 10.3 + (i%2)*1.6 + (0 if starboard else 3.7)
        dr = np.hypot(d, 6+2*height) - d
        bounce = delay(rumble + shaft + .17*whine, dr/C)
        # From the port bow the runway image almost meets the direct
        # ray. The engines rise slightly as the nose comes down. Keep the
        # short return under the machine and scatter a little low sound
        # much farther out towards the verge.
        h = 2.2 + .64*ramp(T, 6.97, NOSE+.18)
        distance = 163. + (i%2)*1.2 + (9.5 if starboard else 0.)
        gap = np.hypot(distance, h+4.5) - np.hypot(distance, h-4.5)
        gust = drift(duct, 4.45) + .28*drift(duct, 17.)
        image = delay(rumble + .84*shaft + .12*whine, gap/C + .000087*gust)
        spill = delay(rumble + .46*shaft, .054+i*.018 + .0013*gust)
        pan = angle([-.49,-.65,.31,.51][i], [.37,.54,-.4,-.61][i],
                    [.10,.15,.29,.36][i]) - .18*BC*ramp(T, 7, 11.5)
        amp = level(-5.2,-6,-7.4) if starboard else level(-10.1,-11.4,-6.2)
        pair = moving(direct, pan, .105) + spread(bounce, -pan*.31)*(.32*(1-BC))[:, None]
        pair += scale(spread(image, pan), BC*.43)
        pair += scale(spread(spill, -.5*pan), BC*.34)
        y += scale(pair, amp)
    contour = ride((0,-8.1), (1.82,-3.4), (3.25,-2.5), (4.25,-4.9),
                   (REAR+.18,-7.05), (6.55,-7.37), (7.2,-7.68), (8.77,-9.38),
                   (10.4,-14.25), (11.667,-16.8))
    return scale(y, contour*level(0,-.55,-6.35))


def casing(rng, t, size):
    """Damped tyre, axle and hub resonances excited by the first deflection."""
    n = len(t)
    ring = np.zeros(n)
    for f, a, decay in ((48,.88,.089), (76,.70,.068), (128,.61,.057),
                        (183,.41,.047), (291,.39,.033), (461,.27,.029),
                        (798,.19,.013), (1313,.12,.009)):
        f *= size*rng.uniform(.971,1.031)
        tau = decay*rng.uniform(.77,1.22)/size
        p = TAU*f*(t - .0033*np.expm1(-t/.018))
        ring += a*np.sin(p+rng.uniform(-.52,.52))*np.exp(-t/tau)
    # Pressure front, then a much softer shudder through the brace.
    floor = noise(rng, 42, 151, n)*.61*np.exp(-t/.119)
    hide = noise(rng, 165, 747, n, grain=2550)*.62*np.exp(-t/.036)
    snap = noise(rng, 730, 3050, n, grain=9400)*.48*np.exp(-t/.018)
    return ramp(t,0,.0037)*(ring+floor+hide) + snap*ramp(t,0,.0018)


def skid(rng, t, size, length, far, forward):
    """Short stick/slip as the tread is dragged up to running speed.

    The pad bites hard, the resonance runs up, bends, then tears apart as
    the remaining slip falls towards zero. Each tyre has its own trajectory.
    """
    n = len(t)
    x = t/length
    if forward:
        # The truck is already pivoting onto the front axle. Its shorter
        # scrub breaks early and the pressure goes into the main leg.
        f = shape(x,(0,845),(.105,1050),(.35,796),(.53,865),(.92,425))
    else:
        f = shape(x,(0,630),(.176,1275),(.42,1120),(.79,714),(1.1,388))
    f *= size*rng.uniform(.90, 1.11)*(1+.05*drift(rng, 49, n)+.054*noise(rng, 8, 72, n))
    p = phase(f)
    flutter = breathe(rng, (42, 4), (103, 2.9), (372, 2.2), n=n)
    yowl = np.sin(p + .41*noise(rng, 31, 115, n))
    yowl += .38*np.sin(2.04*p + .99*noise(rng, 40, 220, n))
    yowl += .27*np.sin(3.13*p + 1.21*noise(rng, 32, 308, n))
    yowl *= .75 + .32*noise(rng, 20, 120, n)
    yowl *= ramp(x, .014, .129)*(1-ramp(x, .43, .91))
    if forward:
        yowl *= .57*(1-.74*ramp(x,.23,.37)*(1-ramp(x,.45,.6)))
    scrub = .56*noise(rng, 295, 1220, n, slope=.14)
    scrub += .38*noise(rng, 998, 3120 if far else 5120, n, slope=-.46, grain=12000)
    scrub += (.08 if far else .21)*noise(rng, 2900, 7590, n, slope=-.5, grain=4600)
    skid_env = ramp(x,0,.034)*(1-ramp(x,.22,1.31))
    return (scrub*skid_env + 1.09*yowl)*flutter


def axle(when):
    """Near twins plus the weaker, slightly later sound of the port truck."""
    rng = np.random.default_rng(1+round(when*24))
    forward, nose = when == FRONT, when == NOSE
    n = int(.64*FS)
    y = np.zeros((n,2))
    # The 1.615 m wheel pitch puts the rear tyres screen right in S2.
    p = -.34 if forward else .26
    if nose:
        pairs = [(-.27, .0, .87),(-.20,.0033,.75)]
    else:
        pairs = [(p, .0, .93), (p+.13,.0024,.81), (p-.47,.0117,.49), (p-.36,.0144,.42)]
    for i, (pan, start, g) in enumerate(pairs):
        # Relative delays include the longer sound path from the other side.
        if i:
            start += rng.uniform(-.0009, .0012)
        size = (1.28 if nose else (.949 if forward else 1.0))
        length = SPIN_UP[when][i]*rng.uniform(.95,1.05)
        t = np.arange(round(.55*FS))/FS
        body = casing(rng, t, size)
        grip = skid(rng, t, size, length, nose or i>1, forward)
        x = (1.74 if nose else 2.24)*body + (1.19 if nose else 1.56)*grip
        x *= 1-ramp(t,.38,.55)
        add(y, start, point(g*x, pan))
    # Opposite cheek of the nacelle and a short return from the wing.
    y += delay(y[:, ::-1], .0053)*.18 + delay(y[:, ::-1], .0218)*.16
    return y


def main_grab():
    y = np.zeros((N,2))
    add(y, REAR, axle(REAR))
    add(y, FRONT, .64*axle(FRONT))
    return y


def ground_speed():
    # Round into light deceleration. The aircraft is still doing 77 m/s at J.
    sec = np.maximum(T-REAR, 0.)
    brake = sec - 1.06*(1-np.exp(-sec/1.06))
    return SPEED0 - (SPEED0-77)*brake/brake[-1]


def grooves(phi, radius, patch, seed):
    """Air in a longitudinal groove as the footprint spreads.

    Use the approximate open-ended length of the loaded contact patch.
    The resonance is excited by rough air rather than an oscillator.
    """
    rng = np.random.default_rng(seed)
    n = len(phi)
    d = (.026 if radius == R_NOSE else .040)*(.32+.68*patch)
    length = 2*np.sqrt(2*radius*d-d*d)
    centre = C/(2*length)*(1 + .027*np.sin(phi) + .053*drift(rng, 31, n))
    p = phase(centre)
    # Quadrature modulation carries a noise band up and down with the load.
    h = noise(rng, 6, 114, n)*np.cos(p) + noise(rng, 6, 114, n)*np.sin(p)
    return h*breathe(rng, (3.,3.4), (23.,1.7), n=n)


def texture_along_strip(metres, track):
    """Changes in aggregate exposure along a wheel track, in dB.

    Long runs of old rubber alternate with shorter, more open patches.
    One broad change spans the paving. Finer changes are common to the two
    adjacent tyres of a truck. Read both again when the rear axle passes.
    """
    def uneven(seed, short, long, depth):
        rng = np.random.default_rng(seed)
        x = -long
        knots = []
        while x < metres[-1]+long:
            knots.append((x, depth*rng.uniform(-1, 1)))
            x += rng.uniform(short, long)
        return shape(metres, *knots)

    roughness = (uneven(2300, 8., 24., 2.4) + uneven(2301+track, 3.2, 12., 3.)
                 + uneven(2311+track, .6, 2.9, 1.6))
    return 3*np.tanh(roughness/3)


def rolling(nose=False):
    """Read the strip in metres. Tyres in tandem visit the same aggregate
    about 19 ms apart, while the casings and wheel phases are independent.
    """
    rng = np.random.default_rng(7874 if nose else 1143)
    start = (NOSE if nose else REAR)
    first = round(start*FS)
    time = T[first:]
    n = len(time)
    radius = R_NOSE if nose else R_MAIN
    velocity = ground_speed()
    speed = velocity[first:]
    distance = np.cumsum(speed)/FS
    near = 1 - BC[first:]
    far = 1 - near
    exit_pan = .36*ramp(time, 7, 11.54)
    release = ramp(time, NOSE-.37, 11.43)
    line = np.zeros((n,2))
    sub = np.zeros((n,2))
    # Lay out a continuous strip in metres, including the first 1.615 m
    # already under the trucks when the rear pair touches.
    path = np.arange(n)*(SPEED0/FS) - (0. if nose else AXLE_GAP)
    if nose:
        # The nose is 17.05 m ahead of the main pivot, four seconds farther
        # down the same strip. Its wheels run on the centre track.
        offset = 17.05 - AXLE_GAP/2 + velocity[round(REAR*FS):first].sum()/FS
        surfaces = [texture_along_strip(path + offset, 2)]
    else:
        surfaces = [texture_along_strip(path, i) for i in (0, 1)]
    for lane in range(2 if nose else 4):
        # The strips are different on the left and right. Large-scale variations
        # reach both axles, fine detail is partly lost under rubber.
        sprung = noise(rng, 41, 164, n, slope=-.46)
        rough = noise(rng, 175, 684, n, slope=-.39, grain=2300)
        grit = noise(rng, 590, 1890, n, slope=.02, grain=5300)
        grains = noise(rng, 1620, 6830, n, slope=-.61, order=4, grain=9100)
        patches = breathe(rng, (3.35,2.2), (14.1,1.9), (55.,1.), n=n)
        low_track = .51*sprung + .36*rough
        track = .47*grit*patches
        grain_track = grains*patches
        # Slip and angular motion reach equilibrium separately on each wheel.
        for rear in ([False] if nose else [False, True]):
            t0 = NOSE if nose else (REAR if rear else FRONT)
            wait = rng.uniform(.0,.003) + (.011 if lane >= 2 else 0)
            age = time-t0-wait
            spin = ramp(age, 0., SPIN_UP[t0][lane])
            take_up = rng.uniform(.121,.151)
            phi = np.cumsum(spin*speed)/(FS*radius) * rng.uniform(.996,1.004)
            phi += rng.uniform(0, TAU)
            patch = ramp(age,0.,take_up)*(.56+.44*ramp(age,.041,.312))
            # Small differences around the circumference pulse the broadband
            # contact, without imposing a repeating tread sample.
            eccentric = (1+.137*np.cos(phi)+.074*np.sin(3*phi+.3)
                            +.038*np.cos(5*phi-.7))
            u = distance - (AXLE_GAP if rear else 0.)
            texture = np.interp(u, path, surfaces[lane//2])
            # A polished patch softens the fine hiss much more than the
            # shaking of the axle. At a distance the different paths blur it.
            texture *= (1-release*.63)*(.42*far + near)*ramp(time,start+.17,start+.55)
            voiced = np.interp(u, path, low_track)
            tread = np.interp(u, path, track)
            # Perspective follows the cut at the receiver, even for the
            # stones already passed by the first axle at the time of the cut.
            tread += (.264*near+.128*far)*np.interp(u, path, grain_track)
            # Air cavity and structure. A little pitched energy remains trapped
            # among the rolling harmonics, chiefly when the wheels are loaded.
            size = R_MAIN/radius
            body = noise(rng, 108*size, 156*size, n, order=8)
            buzz = noise(rng, 348*size, 915*size, n, slope=-.68)
            grain = noise(rng, 730, 3890, n, grain=4400, slope=-.75)
            air = (.10*np.sin(2*phi) + .093*np.cos(4*phi+1.1)
                   + .061*np.sin(7*phi+.59*drift(rng,33,n))) * spin
            rc = (.29*body + air + voiced*gain(.56*texture))*patch*eccentric
            pore = grooves(phi, radius, patch, 1973+lane*2+rear+8*nose)
            contact = ((.26*near+.112*far)*grain + tread)*gain(texture)
            tc = (.24*buzz + contact + .225*(1-.64*release)*pore)*patch*eccentric
            # Aim along each axle. In the port-bow long lens the truck
            # separation collapses, and the airframe gains to the left.
            if nose:
                pan = -.116 + .063*lane - exit_pan
                amp = .79
            else:
                p = (.31 if rear else -.34) + .1*(lane % 2) - (.40 if lane > 1 else 0.)
                pan = p*near + (.16+.038*lane-exit_pan)*far
                amp = (1.,.75,.39,.34)[lane]*near + (.5 if lane < 2 else .68)*far
            sub += spread(rc*amp, pan)
            line += moving(tc*amp, pan, .125)
    if nose:
        y = .156*(.74*sub + line)
        y += delay(y[:, ::-1],.073)*.4
    else:
        # The fine spray of sound becomes a much wider hiss, while the
        # structure-borne part falls away outside the undercarriage.
        lo = shape(time, (REAR,1.),(LOAD,.94),(5.58,1.01),(6.73,.84),(8.1,.97),(11.67,.52))
        hi = shape(time, (REAR,.59),(LOAD,.71),(6.33,.93),(8.1,.99),(11.67,1.07))
        # At full compression the close view climbs from the footprint
        # to the hose. Keep the weight underneath, soften the flying grit.
        hi *= 1-.25*ramp(time, LOAD-.23, LOAD-.054)*(1-ramp(time, LOAD+.033, LOAD+.32))
        y = scale(sub, lo*(.88*near+.226*far)) + scale(line, hi*(.765*near+.309*far))
        y += scale(delay(y[:, ::-1], .0137), .19*near)
        # Diffuse returns from the shoulders, with slightly wandering paths.
        # The long lens opens onto a wider, wind-like field of fine tyre noise.
        src = scale(.093*sub+.19*line, far).mean(1)
        reflection = np.zeros_like(y)
        for lag, p in ((.026,-.62),(.033,.71),(.052,.93),(.069,-.95),
                       (.087,-.89),(.102,.83),(.126,-.78),(.139,.97)):
            q = delay(src, lag + .0008*drift(rng, 2.7, n))
            reflection += spread(q, p)*(.55 - 1.9*lag)
        y += scale(reflection, .76+.55*release)
        y *= (1-.46*release[:,None])
    y *= (speed[:,None]/SPEED0)**1.5
    result = np.zeros((N,2))
    result[first:] = y
    return result


def nose_twins():
    # Distant, short catch. Smooth the edge and spread it across the paving.
    hit = axle(NOSE)
    h = np.exp(-.5*(np.arange(-18,19)/3.35)**2)
    hit = np.column_stack([np.convolve(x, h/h.sum(), 'same') for x in hit.T])
    hit += .31*delay(hit[:, ::-1], .044) + .17*delay(hit[:, ::-1], .106)
    y = rolling(nose=True)
    add(y, NOSE, .305*hit)
    return y


def shackle(rng, size):
    """Small hard impulses through a brazed union on a compliant hose."""
    t = np.arange(round(FS*.155))/FS
    x = .79*noise(rng, 345, 4870, len(t), grain=9800)*np.exp(-t/.0044)
    for f, g, tau in ((253,.71,.031),(612,.58,.017),(1204,.43,.012),
                      (2167,.46,.021),(3281,.31,.008),(4618,.15,.006)):
        a = g*rng.uniform(.76,1.22)
        hz = f*size*rng.uniform(.984,1.017)
        x += a*np.cos(TAU*hz*t+rng.uniform(0,TAU))*np.exp(-t/tau)
    return x*ramp(t,0,.00068)*(1-ramp(t,.102,.153))


def oleo():
    rng = np.random.default_rng(210)
    # Air across the three lines, interspersed with faint contact against
    # their retainers. Thin from the forward wing, quite dry beside the wheel.
    n = round(FS*7.1)
    t = T[:n]
    x = np.zeros((N,2))
    speed = ground_speed()[:n]+2.7
    tone = phase((.2/.03)*speed*(1+.061*drift(rng, 17, n)))
    strand = .7*np.sin(tone + 1.1*noise(rng, 14, 65, n))
    strand += .62*noise(rng, 481, 734, n, order=7)
    strand += .39*noise(rng, 1020, 1980, n, slope=-.33)
    strand += .23*noise(rng, 2010, 4390, n, grain=2350)
    strand *= breathe(rng, (3.65,4.1), (21,3.4), (47,2.2), n=n)
    tremor = .37+.63*(.5+.5*np.sin(phase((speed/7.8)+1.76*drift(rng, 7, n))))
    # As the lens comes up behind the wheel, hear the much smaller eddies
    # from the pipe clamps breaking up around the unsteady hose tone.
    detail_rng = np.random.default_rng(376210)
    edge = noise(detail_rng, 1870, 5450, n, slope=-.55, grain=6700)
    edge *= breathe(detail_rng, (8,3.1), (46,2.4), (117,1.8), n=n)
    strand += .48*edge*AB[:n]
    strand *= tremor*level(-16,-5.8,-48)[:n]*(1-BC[:n])
    strand *= 1 - .53*ramp(t,REAR,LOAD)
    x[:n] = spread(strand, angle(-.143,.023,.18)[:n])
    t_hit = .37
    while t_hit < REAR - .11:
        close = t_hit >= 3.5
        g = (.162 if close else .051)*gain(rng.uniform(-3., 3.))
        add(x, t_hit, point(g*shackle(rng,1.), .075 if close else -.17))
        t_hit += rng.uniform(.102,.305) if close else rng.uniform(.24,.72)

    # Flow through the metering orifice under compression. A lower creak and
    # interrupted high scrape at the gland share the same piston motion.
    n = round(.93*FS)
    t = np.arange(n)/FS
    end = LOAD-FRONT
    v = shape(t, (0,0.),(.047,.45),(.155,1.),(.25,.84),(end,.18),(end+.106,0.))
    stutter = phase(22+17*v+3.7*drift(rng, 32, n))
    roughness = (.79+.21*np.sin(stutter)) * breathe(rng, (45, 2.), (147, 1.5), n=n)
    scrape = noise(rng, 1010, 3740, n, grain=4900) + .38*noise(rng, 3140, 6090, n)
    hydraulic = noise(rng, 343, 1350, n, slope=-.38)
    gland = np.sin(phase(274 + 97*v + 35*noise(rng, 6, 68, n)))
    squeeze = (.54*scrape + .61*hydraulic + .55*gland)*v*roughness
    squeeze += .36*noise(rng, 66, 208, n)*v
    add(x, FRONT, point(1.18*squeeze, -.077))

    # A single flex through the loaded leg and its attachment under the wing.
    # The metal starts to shake after the forward slap. The low response
    # follows the damper motion and dies out as the oil flow stops.
    flex_rng = np.random.default_rng(21035)
    strain = np.cumsum(v)
    strain /= strain[-1]
    flex = .67*noise(flex_rng, 31, 62, n, order=5)
    flex += .43*noise(flex_rng, 61, 103, n)
    flex += .60*np.sin(phase(39+7*strain+2.8*drift(flex_rng,17,n)))
    flex *= (.71*v + .58*ramp(t,.012,.068)*np.exp(-t/.135))
    add(x, FRONT, spread(flex, -.06))

    # Slack at the three unions moves out of the way of the scissor.
    # The bundle rubs, catches once at the end of the stroke and flops
    # back. Lead into the bright impact with the much duller hose jacket.
    recoil = np.maximum(t-end, 0.)
    swing = ramp(t, .263, end) * np.exp(-recoil/.071)*np.cos(TAU*8.2*recoil)
    pan = .018 + .148*swing
    rub = .51*noise(rng, 430, 1120, n, grain=3050)
    rub += .52*noise(rng, 1280, 3470, n, grain=4200, order=5)
    rub *= breathe(rng, (42,3.2), (133,2.6), n=n)
    motion = shape(t-end, (-.113,0),(-.036,.58),(-.013,.20),(.008,1),
                   (.049,.24),(.071,.39),(.13,0))
    add(x, FRONT, moving(rub*motion, pan, .146))
    # The first two contacts ride the oil rush. A pair of close, unequal
    # knocks at the stop resolves into much weaker, uneven rebounds.
    for lag, amp in ((.016,.65), (.107,.78), (.247,.94), (.273,.54),
                     (end+.006,1.36), (end+.022,.85), (end+.082,.55),
                     (end+.126,.23), (end+.188,.13)):
        s = lag + rng.uniform(-.004,.004)
        strike = shackle(rng, rng.uniform(.88,1.04))
        strike += delay(shackle(rng, 1.08), rng.uniform(.003,.010))*rng.uniform(.22,.48)
        p = pan[round(s*FS)]+rng.uniform(-.035,.035)
        add(x, FRONT+s, point(1.42*amp*strike, p))
    return x


def print_wav(layers):
    raw = sum(layers.values())
    raw *= FADE[:, None]
    fac = gain(-4.1)/np.abs(raw).max()
    sig = raw*fac
    assert sig.shape == (N, 2) and np.isfinite(sig).all()
    rng = np.random.default_rng(376)
    # Taper triangular dither only at the very ends, keeping the low tail of
    # both picture fades resolved below the quantization step.
    edges = ramp(T,0,.0005)*ramp(T[-1]-T,0,.0005)
    tpdf = (rng.random(sig.shape)-rng.random(sig.shape))*edges[:,None]
    q = np.rint(sig*32768 + tpdf)
    assert np.abs(q).max() < 32768*gain(-3.)
    tmp = HERE / '.ambience.tmp'
    with wave.open(str(tmp), 'wb') as stream:
        stream.setparams((2, 2, FS, N, 'NONE', 'not compressed'))
        stream.writeframes(q.astype('<i2').tobytes())
    tmp.replace(HERE / 'ambience.wav')
    return fac


def db(x):
    if x == 0:
        return '—'
    return f'{20*np.log10(x):.2f}'


def stereo(x):
    return np.corrcoef(x.T)[0,1]


def bands(x):
    # Sum squared DFT magnitudes across L and R, with the non-DC,
    # non-Nyquist bins counted twice. No window or zero padding.
    p = (np.abs(np.fft.rfft(x, axis=0))**2).sum(axis=1)
    p[0] *= .5
    if len(x)%2 == 0:
        p[-1] *= .5
    f = np.fft.rfftfreq(len(x), 1/FS)
    lo, hi = np.searchsorted(f, 200), np.searchsorted(f, 2000, side='right')
    return 100*np.array([p[:lo].sum(), p[lo:hi].sum(), p[hi:].sum()])/p.sum()


def true_peak(x):
    # Check intersample headroom by 4x bandlimited interpolation. The fade
    # gives zero endpoints, so treating the buffer as periodic is safe here.
    def peak(channel):
        p = np.fft.rfft(channel)
        p[-1] *= .5
        return np.max(abs(np.fft.irfft(p, 4*len(channel))))*4
    return max(peak(q) for q in x.T)


def measure(layers, fac):
    with wave.open(str(HERE/'ambience.wav'), 'rb') as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (2,2,FS,N)
        pcm = np.frombuffer(w.readframes(N), dtype='<i2').reshape(N,2)
    x = pcm.astype(float)/32768
    pk = true_peak(x)
    assert pk < gain(-3.)
    assert -.2 < stereo(x) < .9
    assert all(-.2 < stereo(x[s]) < .9 for s in SHOTS)
    assert np.all(pcm[[0,-1]] == 0)
    assert np.all(np.any(pcm.reshape(-1,48,2) != 0, axis=(1,2)))
    out = []
    put = out.append
    title = '## Print measurements'
    put(title)
    put('')
    put(f'`ambience.wav` runs **{N/FS:.3f} s** at {FS:,} Hz in stereo, 16-bit signed PCM. '
        f'It contains **{N:,} frames** ({N:,} samples per channel, {2*N:,} samples interleaved). '
        'The first 400 ms and last 600 ms use raised-cosine fades. Both perspective changes use '
        '50 ms crossfades centred on the cuts.')
    put('')
    put('Measurements use the saved PCM, with full scale equal to 32,768. Sample peak is the '
        'largest absolute value on either side. RMS averages power over both channels. '
        'Correlation is Pearson’s r at zero lag. The three frequency columns give the percentage '
        'of summed channel energy in each band, calculated by a full-interval Fourier transform.')
    put('')
    put('| Interval in seconds | Peak dBFS | RMS dBFS | L/R r | <200 Hz | 200–2,000 Hz | >2,000 Hz |')
    put('|---|---:|---:|---:|---:|---:|---:|')

    def row(title, y):
        terms = ' | '.join(f'{v:.2f}%' for v in bands(y))
        put(f'| {title} | {db(abs(y).max())} | {db(rms(y))} | {stereo(y):.3f} | {terms} |')

    row('**Full print**', x)
    for i, shot in enumerate(SHOTS):
        row('S'+str(i+1), x[shot])
    for a in range(0,N,FS):
        b = min(a+FS,N)
        row(f'{a//FS}–{b/FS:g}', x[a:b])
    put('')
    peak_id, ch = np.unravel_index(np.abs(x).argmax(),x.shape)
    mono = rms(x.mean(axis=1))
    put(f'The sample peak is {abs(int(pcm[peak_id,ch])):,} counts at {peak_id/FS:.6f} s '
        f'({"LR"[ch]}). The estimated intersample peak at 4× is {db(pk)} dBTP. '
        f'The mono average (L + R)/2 measures {db(mono)} dBFS RMS, a change of '
        f'{db(mono/rms(x))} dB.')
    put('')
    put('### Picture sync')
    put('')
    put('Each frame spans 2,000 stereo samples. The two RMS columns compare the mix in the '
        'preceding picture frame with the mix in the frame of the action. All levels are dBFS.')
    put('')
    put('| Action | Scene frame | First sample, from zero | Prior RMS | Frame RMS | Frame peak | Peak side |')
    put('|---|---:|---:|---:|---:|---:|---|')
    for event, when in [('Rear tyres', REAR), ('Forward tyres', FRONT),
                        ('Full compression', LOAD), ('Nose twins', NOSE)]:
        start = round(FS*when)
        frame = x[start:start+SPF]
        before = x[start-SPF:start]
        ch = abs(frame).max(axis=0).argmax()
        put(f'| {event} | {1+start//SPF} | {start:,} | {db(rms(before))} | {db(rms(frame))} | '
            f'{db(abs(frame).max())} | {"LR"[ch]} |')
    put('')
    put('### Layer levels')
    put('')
    put('Each entry is RMS in dBFS over the full shot or scene, including rests, perspective, '
        'fades and master gain, measured before 16-bit dither. A dash means the layer is silent.')
    put('')
    put('| Source | S1 | S2 | S3 | Whole |')
    put('|---|---:|---:|---:|---:|')
    values = []
    for name, stem in layers.items():
        printed = scale(stem, FADE*fac)
        values.append([rms(printed[s]) for s in SHOTS] + [rms(printed)])
        scores = ' | '.join(db(a) for a in values[-1][:3])
        put(f'| {name} | {scores} | {db(rms(printed))} |')
    put('')
    rel = 20*np.log10(np.max(values, axis=0)/values[0])
    assert np.all((20 <= rel) & (rel <= 30))
    put(f'The continuous wind bed sits {rel[-1]:.1f} dB below the strongest layer overall '
        f'and {rel[0]:.1f}, {rel[1]:.1f} and {rel[2]:.1f} dB below the strongest layer in S1, S2 '
        'and S3 respectively. The small S3 strut reading comes from the last 25 ms of the crossfade.')
    put('')
    put('### Cut checks')
    put('')
    put('Maximum absolute change between adjacent samples on either channel in the 100 ms '
        'before and after each edit. The last column checks just the pair straddling the edit.')
    put('')
    put('| Cut | Largest step, counts | Fraction of full scale | Step dBFS | Time and side | At edit, counts |')
    put('|---|---:|---:|---:|---|---:|')
    jumps = np.abs(np.diff(pcm.astype(np.int32),axis=0))
    margin = FS//10
    for k in CUTS:
        z = jumps[k-margin:k+margin]
        pos, ch = np.unravel_index(np.argmax(z),z.shape)
        size = int(z[pos,ch])
        when = (k-margin+pos+1)/FS
        put(f'| {k/FS:.3f} s | {size:,} | {size/32768:.6f} | {db(size/32768)} | '
            f'{when:.6f} s {"LR"[ch]} | {jumps[k-1].max():,} |')
    put('')
    p = HERE/'SOUNDNOTES.md'
    old = p.read_text(encoding='utf8').partition(title)[0].rstrip() if p.exists() else ''
    tmp = HERE/'.soundnotes.tmp'
    tmp.write_text(old+'\n\n'+'\n'.join(out),encoding='utf8')
    tmp.replace(p)
    print('\n'.join(out))


def synth():
    return {
        'Wind beyond the strip': field_wind(),
        'Airframe and wake': airframe(),
        'Four engines': engines(),
        'Strut and brake lines': oleo(),
        'Main tyre grab': main_grab(),
        'Main tyres rolling': rolling(),
        'Nose twins': nose_twins(),
    }


if __name__ == '__main__':
    layers = synth()
    fac = print_wav(layers)
    measure(layers, fac)
