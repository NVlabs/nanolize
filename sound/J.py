"""The long shadow | Fort-Lamy, 30 June 1973 | 48 kHz stereo ambience.

Run in Blender's bundled Python. No audio inputs, sound libraries or Blender
session needed.
"""

from pathlib import Path
import wave

import numpy as np


HERE = Path(__file__).resolve().parent
RATE = 48000
N = 9333 * RATE // 1000     # deliver 9.333 s, trim 16 samples off the 224-frame tail
CUT = 84 * RATE // 24
HOLD = CUT + 84 * RATE // 24
T = np.arange(N) / RATE
XFADE = .048


def db(level):
    return 10.0 ** (level / 20.0)


def rms(x):
    return np.sqrt(np.mean(x * x))


def ease(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def curve(t, *points):
    """Ease along a list of (time, value) points, holding at either end."""
    times, values = np.array(points).T
    pos = np.interp(t, times, np.arange(len(times)))
    index = np.minimum(pos.astype(int), len(times) - 2)
    return values[index] + (values[index + 1] - values[index]) * ease(pos - index)


def drift(rng, n, interval, depth):
    """Smooth, irregular variation in dB. The interval is in seconds."""
    stride = int(interval * RATE)
    anchors = np.arange(0, n + 2 * stride, stride, dtype=float)
    anchors += rng.uniform(-.36, .36, anchors.size) * stride
    offsets = rng.uniform(-depth, depth, anchors.size)
    return db(curve(np.arange(n), *zip(anchors, offsets)))


def colour(rng, n, shape):
    """Fresh Gaussian field with a log-frequency amplitude contour.

    Draw complex coefficients in the passband, then keep only the middle
    of the result. Even the shortest impacts have independent fine structure.
    """
    m = 1 << (n + min(16384, n // 2) - 1).bit_length()
    f = np.fft.rfftfreq(m, 1 / RATE)
    hz, levels = np.array(shape).T
    amp = db(np.interp(np.log2(f[1:]), np.log2(hz), levels, left=-120, right=-120))
    z = np.zeros(len(f), complex)
    z[1:] = amp * (rng.standard_normal(len(amp)) + 1j * rng.standard_normal(len(amp)))
    start = (m - n) // 2
    s = np.fft.irfft(z)[start:start+n].copy()
    return s / rms(s)


def balance(x, pan):
    """Constant-power balance, pan from -1 to 1, unity at centre."""
    return x * np.sqrt(1 + np.asarray(pan)[..., None] * np.array([-1., 1.]))


def field(rng, shape, correlation, pan, pace, depth):
    """Partly diffuse stereo. Let the edges of the field gust independently."""
    m = colour(rng, N, shape) * np.sqrt(.5 + correlation * .5)
    s = colour(rng, N, shape) * np.sqrt(.5 - correlation * .5)
    x = np.column_stack([m + s, m - s])
    for channel in x.T:
        channel *= drift(rng, N, pace, depth)
    return balance(x, pan)


def eddies(x, speed):
    """Wind-excited textures brighten a little as the flow speeds up.

    Vary the rate continuously, integrating the same velocity for both ears.
    Keep the endpoints fixed. A small rise in pressure follows in the right
    ear about 80 ms later as the disturbance travels 12 cm at 1.5 m/s.
    """
    t = np.cumsum(speed)
    t -= t[0]
    t *= (N - 1) / t[-1]
    idx = np.arange(N)
    for j in (0, 1):
        advected = np.interp(idx - j * .08 * RATE, idx, speed)
        x[:, j] = np.interp(t, idx, x[:, j]) * advected ** 1.35
    return x


# The near-ground and elevated fields are independent. Use equal power here,
# and a complementary gain for the continuous sources heard from both angles.
X = ease((T - CUT / RATE) / XFADE + .5)
NEAR = np.cos(np.pi * .5 * X) * (X < 1)
WIDE = np.sin(np.pi * .5 * X)
FADE = ease(T / .4) * ease((N - 1 - np.arange(N)) / (.6 * RATE))


def horizon():
    """Constant floor across the open land behind the airfield."""
    r = np.random.default_rng(17016)
    low = field(r, [(23,-60), (49,-4), (80,0), (141,-5), (315,-11),
                    (750,-23), (2000,-52), (4800,-86)], .71, -.15, .73, 1.6)
    high = field(r, [(110,-61), (330,-13), (590,0), (1080,-4), (1910,-10),
                     (3300,-21), (6900,-60)], .14, -.36, .36, 1.9)
    return (low * db(-55.2 - 8.7 * X)[:, None] +
            high * db(-59.7 - 12.6 * X)[:, None])


def slab():
    """One breath from 200 degrees at pavement height. Sound bridge from I."""
    r = np.random.default_rng(7301)
    move = curve(T, (0,-.26), (.96,.12), (1.93,-.19), (2.92,.29), (3.57,.16))
    brush = field(r, [(76,-67), (175,-16), (410,-5), (710,0), (940,-2),
                      (1380,-8), (2300,-13), (4900,-20), (8400,-32),
                      (13900,-68)], .45, move, .152, 2.5)
    soft = field(r, [(28,-61), (63,-10), (116,-2), (175,0), (266,-6),
                     (440,-8), (830,-21), (1940,-56)], .80, move * .54, .325, 2.8)
    # No wheel sound in J. The high, fine component of the wind alone
    # connects to it. The top of this spectrum subsides first.
    silk = field(r, [(420,-50), (920,-16), (1550,-3), (2050,0), (2900,-3),
                     (4700,-10), (7850,-19), (13000,-41), (17400,-84)],
                 .23, move, .067, 1.7)
    flow = curve(T, (0,1.18), (.84,.99), (1.56,.90), (2.29,1.10),
                 (2.60,1.01), (3.17,.95), (3.62,1.01))
    brush = eddies(brush, flow * drift(r,N,.13,.59))
    # The fine, fast wash leads. Let the heavier air come through behind
    # it instead of cresting on the same frame as the end of the fade.
    a = curve(T, (0,-32.6), (.40,-34.7), (.88,-36.0), (1.47,-40), (1.84,-41),
              (2.36,-34.7), (2.64,-36.4), (3.38,-39.7))
    b = curve(T, (0,-36.2), (.36,-34.9), (.84,-32.9), (1.57,-37.1), (1.96,-35.8),
              (2.26,-32.3), (2.96,-38.6), (3.5,-37.1))
    c = curve(T, (0,-29.1), (.32,-34.2), (.58,-38.5), (.94,-45.8),
              (1.33,-60), (1.95,-75))
    return (brush * db(a)[:, None] + soft * db(b)[:, None] +
            silk * db(c)[:, None]) * NEAR[:, None]


def open_air():
    """Less surface friction, more space. The last swell begins before 80."""
    r = np.random.default_rng(7302)
    move = curve(T, (3.5,.10), (4.73,.26), (5.84,-.05),
                 (6.39,-.19), (7.9,.31), (9.35,.16))
    body = field(r, [(25,-70), (54,-9), (83,-3), (145,0), (219,-4),
                     (303,-5), (460,-12), (850,-24), (2100,-60)],
                 .74, move * .68, .46, 2.3)
    lift = field(r, [(115,-62), (235,-11), (390,0), (590,-3), (944,-7),
                     (1350,-13), (2300,-15), (4700,-24), (8400,-40), (14100,-73)],
                 .34, move, .21, 2.6)
    # Lighter air passes the high mic. Pressure eases away first.
    # Fine turbulence continues a little farther to the right.
    lift = eddies(lift, drift(r,N,.28,1.02))
    body = eddies(body, drift(r,N,.41,.66))
    a = curve(T, (3.45,-40.1), (3.89,-39.8), (4.91,-41.6), (5.65,-40.2),
              (6.20,-42.6), (6.86,-43.2), (8.24,-47.8), (9.1,-48.0))
    b = curve(T, (3.45,-40.0), (4.25,-41.9), (4.89,-44.2), (5.76,-43.2),
              (6.12,-41.7), (7.64,-43.8), (9.25,-46.1))
    return (body * db(a)[:, None] + lift * db(b)[:, None]) * WIDE[:, None]


def airframe():
    """Wide, low-Q air resonances at the intake mouths and under the wing."""
    r = np.random.default_rng(10376)
    lower = field(r, [(39,-49), (77,-14), (123,-5), (162,0), (185,-3),
                      (234,-9), (295,-3), (388,-10), (480,-23), (1200,-55)],
                  .79, .23, .32, 2.7)
    edge = field(r, [(183,-50), (370,-11), (596,0), (750,-6), (1032,-4),
                     (1580,-12), (2290,-19), (3800,-42), (7200,-76)],
                 .64, -.2, .26, 2.4)
    # The whisper around a lip, narrowly coloured, just behind the main flow.
    lip = field(r, [(159,-49), (286,-26), (398,-9), (463,0), (539,-12),
                    (664,-18), (873,-7), (1037,-14), (1650,-42), (3320,-70)],
                .62, .03, .19, 2.4)
    flow = curve(T, (0,1.09), (1.51,.94), (2.64,1.02), (4.25,1.05),
                 (5.47,.91), (6.89,1.07), (7.83,.99), (9.21,.89))
    lip = eddies(lip, flow * drift(r,N,.33,.42))
    a = curve(T, (.1,-37.5), (.92,-36.2), (1.77,-40.4), (2.58,-37.1),
              (3.38,-38), (4.55,-42.5), (5.86,-40.0), (6.66,-41.2),
              (7.59,-42.3), (9.28,-47.6))
    b = curve(T, (0,-39), (1.15,-43), (2.63,-38.8), (3.34,-41),
              (4.68,-42.2), (5.66,-44), (6.82,-39.7), (8.92,-46.1))
    c = curve(T, (0,-48.8), (1.63,-49.8), (2.63,-43.3), (3.38,-44),
              (4.9,-48.3), (6.27,-45.9), (6.84,-40.8), (7.72,-44.5),
              (9.33,-53.2))
    # The last trace moves from the leading edge toward the intakes.
    lip = balance(lip, curve(T, (5.58,0), (6.44,-.22), (7.78,.30), (9.03,.24)))
    return (lower * db(a - X * 4.7)[:, None] +
            lip * db(c - X * 3.4)[:, None] +
            edge * db(b - X * 8.8)[:, None])


def grove():
    """Air in uneven patches of foliage several hundred metres away."""
    r = np.random.default_rng(29302)
    leaves = field(r, [(165,-54), (445,-10), (830,-3), (1130,0), (1710,-4),
                       (2490,-11), (4400,-24), (8000,-61)],
                   .10, .32, .18, 3.2)
    mass = field(r, [(60,-63), (180,-18), (280,-4), (420,0), (690,-4),
                     (1150,-12), (2600,-45)], .38, -.09, .39, 2.9)
    # The far trees have their own weather. Keep a distant wash under
    # the tick, and let the leaf tips trail the weight of the branches.
    a = curve(T, (3.5,-51.7), (4.08,-47.5), (4.92,-49.8), (5.76,-46.7),
              (6.72,-50.5), (8.7,-51.6), (9.33,-52.6))
    b = curve(T, (3.5,-46.2), (4.41,-47.8), (5.10,-43.3), (6.04,-45.8),
              (6.87,-48.7), (8.73,-51.2), (9.33,-51.8))
    return (leaves * db(a)[:, None] + mass * db(b)[:, None]) * WIDE[:, None]


def blank():
    return np.zeros((N, 2))


def clock(duration):
    return np.arange(round(duration * RATE)) / RATE


def taper(t, rise, fall):
    return ease(t / rise) * ease((t[-1] - t) / fall)


def place(out, at, source, pan, level=0, itd=.00004):
    """Pan a contact or a moving scrape. For the fine, bright close sounds,
    keep the capsules nearly coincident so the top survives a mono fold.
    """
    i = round(at * RATE)
    j = i + len(source)
    pos = np.arange(len(source))
    lag = np.asarray(pan) * itd * RATE
    left = np.interp(pos - np.maximum(lag, 0), pos, source, left=0)
    right = np.interp(pos + np.minimum(lag, 0), pos, source, left=0)
    x = np.column_stack((left, right))
    out[i:j] += db(level) * balance(x, pan)


def modes(t, pole_list):
    """Frequency in Hz, amplitude, amplitude e-folding time, phase in turns."""
    res = np.zeros_like(t)
    for freq, gain, tau, phase in pole_list:
        res += gain * np.sin(2 * np.pi * (t * freq + phase)) * np.exp(-t / tau)
    return res


# Fresh surfaces for short contacts. The rates of the fine fluctuations are
# linked to the sliding speed of the object through the scene.
STRAW = [(345,-69), (875,-24), (1550,-9), (2450,-5), (3300,0),
         (4180,-6), (5760,-1), (8230,-9), (12380,-27), (17400,-73)]
HUSK = [(190,-54), (604,-15), (1180,-6), (1800,0), (2280,-6),
        (3190,-2), (4780,-9), (7200,-16), (11800,-32), (15800,-61)]
GRIT = [(805,-63), (1670,-21), (3110,-4), (4970,0), (7330,-3),
        (9700,-10), (14300,-32), (18300,-74)]


def rub(rng, out, at, duration, level, shape, pan, pace=.008, speed=0.):
    t = clock(duration)
    noise = colour(rng, len(t), shape) * drift(rng, len(t), pace, 5.8)
    env = taper(t, duration * rng.uniform(.14, .39), duration * .58)
    place(out, at, noise * env, pan + speed*t, level)


def grass():
    """One blade dragging across a dry edge. Pressure builds, then lets go."""
    r = np.random.default_rng(57042)
    y = blank()
    vein = [(240,-54), (710,-20), (1260,-7), (1580,-2), (2040,-7),
            (2610,0), (3500,-8), (4750,-6), (6320,-17), (11100,-46)]
    # Starting time, duration, position of maximum flex, gain, contact
    # point and travel. A smaller return catches the underside of the leaf.
    for at, dur, bend, level, pan, travel in [
            (1.092,.172,.66,-54,.20,.03), (1.293,.314,.72,-46.5,.22,.06),
            (1.606,.212,.53,-39.0,.26,.08), (1.843,.101,.24,-46.8,.32,-.03),
            (2.035,.193,.35,-48.0,.29,-.05), (2.960,.307,.48,-50.8,.24,-.06)]:
        t = clock(dur)
        u = t/dur
        # Soft friction gives way to a short, brighter slip along the ribs.
        pressure = ease(u/bend) * ease((1-u)/(1-bend))
        slip = ease((u-bend+.24)/.30) * ease((1-u)/(1-bend))
        body = colour(r,len(t),vein) * drift(r,len(t),.019,3.7)
        edge = colour(r,len(t),STRAW) * drift(r,len(t),.005,5.6)
        brush = pressure * body + (.32 if travel<0 else .69) * slip * edge
        place(y, at, brush, pan + travel * u, level)
        # Speed rises through the bend. The rib spacing is uneven and the
        # little flexural modes shift as the contact moves toward the tip.
        pos = dur * r.uniform(.06,.21)
        while pos < dur*.95:
            j = int(pos * RATE)
            speed = .25 + .75 * slip[j]
            tension = pos/dur if travel>0 else 1-pos/dur
            f = (1650 + 590*tension) * r.uniform(.97,1.05)
            q = clock(r.uniform(.008,.021))
            snap = colour(r,len(q),vein) + modes(q,[
                (f,1.10,.0046,.14), (2.08*f,.68,.0021,.27)])
            snap *= taper(q,.00052,.003) * np.exp(-q/.0038)
            place(y,at+pos,snap*pressure[j],pan+travel*pos/dur,
                  level+r.uniform(1.5,7.5))
            pos += r.uniform(.004,.013)/speed
    return y * NEAR[:, None]


def dust():
    """A short row of contacts under the moving filament, crossing at f57."""
    r = np.random.default_rng(77057)
    y = blank()
    cross = 56 / 24 + .057   # strongest grains arrive ~45 ms ahead of the centre
    for dt, dur, weight in [(-.41,.221,-52), (-.274,.246,-44.5), (-.128,.198,-40),
                            (-.067,.11,-37), (.01,.176,-43.2), (.16,.273,-46.4),
                            (.36,.18,-52.5)]:
        p = r.uniform(-.05,.05) + dt * 1.14
        # Dust stays aloft. Only coarse grains at the bottom of the
        # wisp scrape the slab. Let tiny separate impacts break through.
        rub(r, y, cross + dt, dur, weight - 4.5, GRIT, p, .0061, speed=1.14)
        pos = r.uniform(.0,.02)
        while pos < dur:
            t = clock(r.uniform(.003, .010))
            freq = r.uniform(3695, 6748)
            tap = .72 * colour(r, len(t), GRIT)
            tap += modes(t, [(freq, 1.8, .00096, .05),
                              (freq*.605, 1.15, .00132, .335)])
            tap *= taper(t, .00028, .0015) * np.exp(-t / .00153)
            place(y, cross + dt + pos, tap, (dt+pos)*1.14 + r.uniform(-.063,.063),
                  weight + r.uniform(-.6,5.4))
            pos += r.exponential(.008 + .017 * abs(dt))
    return y * NEAR[:, None]


def seed():
    """Same light shell at both landings. Contact point and damping change."""
    r = np.random.default_rng(1727)
    y = blank()
    rub(r, y, 2.278, .129, -42, HUSK, -.245, speed=.80)
    rub(r, y, 2.352, .078, -42, STRAW, -.154, speed=.70)
    # Flight lengths about 0.20 and 0.14 s, then the ribs turn on the slab.
    for i, (at, level, pan) in enumerate([(2.570,-23.8,.011), (2.711,-26.2,.144),
                                         (2.768,-36.3,.21), (2.801,-39,.24),
                                         (2.86,-42,.294), (2.93,-44.5,.344),
                                         (3.037,-47,.40)]):
        d = .92 if i == 0 else r.uniform(.52, .83)
        t = clock(.071)
        wavelet = modes(t, [(1057, .53, .0078*d, .1),
                            (1823, .75, .012*d, r.random()),
                            (2765, r.uniform(.51,.94), .0067*d, .07),
                            (4820, r.uniform(.26,.44), .0056*d, .29)])
        wavelet += colour(r, len(t), HUSK) * np.exp(-t / (.009*d))
        wavelet += colour(r, len(t), GRIT) * np.exp(-t / (.002*d)) * .67
        wavelet *= taper(t, .00053, .009)
        place(y, at, wavelet, pan, level)
        rub(r, y, at + r.uniform(.004,.009), r.uniform(.020,.044),
            level - 10.3, HUSK, pan + .009, .003, speed=.79)
    rub(r, y, 2.742, .242, -46, STRAW, .185, speed=.73)
    return y * NEAR[:, None]


def distant(rng, out, at, source, pan, level, softness, panel=False):
    """Absorption and sparse returns from the concrete and belly.

    Roll the top out of the spot. Keep the first hard ground return close
    to the panel tick. For a foot on the slab it's part of the direct sound.
    Others scatter over a few tens of milliseconds. No interior reverb tail.
    """
    n = len(source)
    m = 1 << (n + 1023).bit_length()
    freq = np.fft.rfftfreq(m, 1 / RATE)
    s = np.fft.rfft(np.pad(source, (512, m - n - 512)))
    air = np.exp(-(freq / softness) ** 1.82) * (1 - np.exp(-(freq / 55) ** 4))
    direct = np.fft.irfft(s * air)[512:n+512].copy()
    bounce = np.fft.irfft(s * air / (1 + (freq / 1730) ** 2))[512:n+512].copy()
    env = taper(np.arange(n), 8, 89)
    direct *= env
    bounce *= env
    gain = level - 20 * np.log10(rms(direct[:round(RATE * .05)]))
    place(out, at, direct, pan, gain, .00012)
    if panel:
        place(out, at + .00113, direct, pan - .026, gain - 8.7, .00018)
    for j, (delay, delta, skew) in enumerate([(.0086,-16,.085), (.022,-18,.26),
                                             (.038,-22,-.137), (.063,-26,.35),
                                             (.104,-32,-.262)]):
        sign = -1 if j == 2 else 1
        place(out, at + delay * rng.uniform(.88,1.14), sign * bounce,
              pan + skew, gain + delta + rng.uniform(-1.7,1.7), .00018)


SOLE = [(44,-53), (119,-10), (178,0), (257,-3), (311,-9), (439,-5),
        (674,-8), (1240,-16), (2570,-32), (4860,-70)]
LEATHER = [(170,-59), (359,-15), (633,-5), (1040,0), (1350,-5),
           (2175,-2), (3100,-10), (4950,-17), (8200,-32), (14000,-74)]
SCUFF = [(188,-66), (427,-22), (699,-8), (1221,-4), (1539,-6),
         (2485,-1), (3500,0), (4800,-3), (7090,-10), (13300,-53)]


def step(r, light, slip):
    """Heel load, heel edge, then sole, with granular slip on the dust."""
    t = clock(.358)
    n = len(t)
    weight = r.uniform(.87,1.11)
    length = (.015 if light else .029) * weight
    scale = (1.22 if light else 1.) * r.uniform(.96,1.05)
    # Thud and quick return from the heel block.
    y = (.60 * colour(r,n,SOLE) * np.exp(-t / length) +
         modes(t, [(134*scale,.64,length*.67,.02),
                   (203*scale,.55,length*.61,.88),
                   (393*scale,.28,length*.50,.12),
                   (566*scale,.31,length*.43,.39)]))
    # Thin leather gives a sharper edge. The heavier sole rounds over
    # a broad heel before the rest of the shoe takes the load.
    y *= (.69 if light else 1.) * taper(t, (.0029 if light else .0048)*weight, .03)
    clack = colour(r,n,LEATHER) * np.exp(-t / (length*.522))
    clack += modes(t, [(924*scale,.61,.007,.37), (1810*scale,.36,.005,.17)])
    y += (1.06 if light else .64) * clack * taper(t,.0014 if light else .0021,.03)
    # Sole comes down a little later. Vary the space and weight on each side.
    offset = (r.uniform(.043,.065) if light else r.uniform(.059,.087)) * weight
    toe = t - offset
    landing = .68 * colour(r,n,SOLE) + .84 * colour(r,n,LEATHER)
    landing *= ease(toe/.006) * np.exp(-np.maximum(toe,0) / (.017 * weight))
    sole_weight = r.uniform(.22,.38) if light else r.uniform(.44,.67)
    y += landing * sole_weight
    # Abrasion comes in patches. Some steps almost clear the grit.
    duration = r.uniform(.091,.156) if light else r.uniform(.063,.119)
    x = t - (r.uniform(.015,.050) if light else r.uniform(.001,.028))
    mask = ease(x / (duration*.27)) * ease(2 - x / (duration*.5))
    y += slip * colour(r,n,SCUFF) * mask * drift(r,n,.007,5.5)
    for _ in range(r.integers(10,24)):
        start = r.uniform(.003,offset+duration*.71)
        k = round(RATE * start)
        flick = clock(r.uniform(.004,.012))
        p = colour(r,len(flick),GRIT) + .67 * colour(r,len(flick),LEATHER)
        p *= taper(flick,.00057,.002) * np.exp(-flick/.00266)
        y[k:k+len(p)] += p * r.uniform(.32,2.4) * slip
    return y * taper(t,.00083,.056)


def walk(light):
    r = np.random.default_rng(4251 + int(light))
    y = blank()
    # The two gaits drift together briefly, then one set of soles falls
    # below the wind. Times are sound arrivals, levels the first 50 ms RMS.
    # A 125 mm lens at 260 m sees about 75 m across. Allow roughly one
    # metre of sideways travel per second for each departing walker.
    if light:
        gait = [(3.935, -.206, -37.7, .183),
                (4.514, -.188, -39.1, .136),
                (5.049, -.176, -44.4, .121),
                (5.642, -.159, -48.6, .063)]
    else:
        gait = [(3.689, -.338, -34.1, .139),
                (4.316, -.350, -35.1, .204),
                (4.972, -.369, -37.5, .103),
                (5.691, -.382, -39.2, .188),
                (6.347, -.402, -45.8, .075)]
    for i, (at, pan, gain, slip) in enumerate(gait):
        distant(r, y, at, step(r,light,slip), pan, gain, 3280 - 155*i)
    return y * WIDE[:, None]


def shirttail():
    r = np.random.default_rng(1844)
    y = blank()
    weave = [(136,-65), (318,-23), (725,-8), (1080,-2), (1400,-5),
             (2320,0), (3790,-8), (5890,-15), (9700,-35), (16000,-64)]
    # Very soft brush, a fold closing across it and a much fainter return.
    for at, width, side, gain in [(4.067,.257,-.206,-52.2),
                                  (4.237,.168,-.192,-47.6),
                                  (4.421,.209,-.190,-51.8)]:
        t = clock(width)
        fold = colour(r,len(t),weave) * drift(r,len(t),.015,4.5)
        crease = colour(r,len(t),SOLE) * np.exp(-((t - width*.33)/.017)**2)
        fold = (fold + .48*crease) * taper(t, width*.29, width*.68)
        distant(r, y, at, fold, side, gain, 2940)
    return y * WIDE[:, None]


def tick():
    """One joint slipping as the skin cools. Inharmonic, heavily coupled modes."""
    r = np.random.default_rng(7902)
    t = clock(.523)
    y = blank()
    # The skin and its backing take the load together. The high modes
    # damp quickly at the fastenings, leaving a little hollow body.
    shell = modes(t, [(376,.20,.028,.32), (617,.27,.036,.16),
                      (793,.15,.026,.73), (939,.22,.019,.71),
                      (1127,.18,.036,.92), (1317,.15,.025,.20),
                      (1491,.15,.020,.68), (1738,.29,.021,.18),
                      (1784,.17,.027,.47), (2087,.18,.014,.49),
                      (2336,.42,.014,.06), (2389,.23,.017,.79),
                      (2711,.23,.011,.63), (3021,.31,.013,.24),
                      (3654,.25,.010,.68), (4716,.18,.007,.19)])
    stress = colour(r,len(t),LEATHER) * np.exp(-t/.0037) * 1.39
    stress += colour(r,len(t),GRIT) * np.exp(-t/.0016) * 1.55
    back = colour(r,len(t),SOLE) * np.exp(-t/.014) * .34
    signal = (stress + shell + back) * taper(t,.00035,.054)
    distant(r, y, (112+14)/24, signal, .177, -37.0, 3820, panel=True)
    return y * WIDE[:, None]


def verge():
    """Remote stridulation. Unsynchronised short rasps in the rough grass."""
    r = np.random.default_rng(1735)
    y = blank()
    for f, speed, pan, gain in [(3540,51,.37,-55.8), (3922,39,.66,-55),
                                (4452,61,.78,-58.7), (3128,47,.28,-57.8)]:
        # Woven from narrow bands with an uneven ridge between them.
        profile = [(f*.43,-61), (f*.72,-19), (f*.945,-7), (f,0),
                   (f*1.052,-6), (f*1.13,-17), (f*1.69,-24), (f*2.2,-51)]
        at = r.uniform(.02,.55)
        while at < 5.8:
            t = clock(r.uniform(.258,.786))
            carrier = colour(r, len(t), profile)
            pulse = np.cumsum(speed * drift(r,len(t),.089,1.43)) / RATE
            rasp = (.5 - .5 * np.cos(2*np.pi * pulse)) ** 1.52
            rasp *= drift(r,len(t),.014,2.9)
            env = taper(t, r.uniform(.075,.204), r.uniform(.091,.238))
            place(y, at, carrier * (.32 + .98*rasp) * env,
                  pan, gain + r.uniform(-.3,5.1), .000076)
            at += t[-1] + r.uniform(.028,.316)
    return y * (db(-9.6 * X) * ease((6.38 - T) / 1.49))[:, None]


def make_layers():
    sources = {
        "Beyond the field": horizon(),
        "Verge insects": verge(),
        "Slab breeze": slab(),
        "Air at height": open_air(),
        "Air over metal": airframe(),
        "Tree line": grove(),
        "Grass": grass(),
        "Dust grains": dust(),
        "Husk": seed(),
        "Heavier shoes": walk(False),
        "Lighter shoes": walk(True),
        "Shirt hem": shirttail(),
        "Cooling panel": tick(),
    }
    for x in sources.values():
        x *= FADE[:, None]
    return sources


def deliver(audio):
    peak = np.max(np.abs(audio))
    assert audio.shape == (N, 2) and 0 < peak < db(-3.01), peak
    rng = np.random.default_rng(19730630)
    dither = rng.random(audio.shape) - rng.random(audio.shape)
    pcm = np.rint(audio * 32768 + dither).astype('<i2')
    pcm[[0,-1]] = 0
    path = HERE / 'ambience.wav'
    tmp = path.with_suffix('.wav.tmp')
    with wave.open(str(tmp), 'wb') as w:
        w.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp), 'rb') as w:
        assert w.getparams()[:4] == (2, 2, RATE, N)
        data = np.frombuffer(w.readframes(N), '<i2').reshape(-1, 2) / 32768.
        assert data.shape == (N, 2)
    tmp.replace(path)
    return data


def decibels(amp):
    return f"{20*np.log10(amp):.2f}" if amp else "—"


def correlation(x):
    return np.corrcoef(x.T)[0, 1]


def energy(x):
    """Parseval weights for a real FFT. Sum powers across the two ears."""
    p = np.sum(abs(np.fft.rfft(x, axis=0)) ** 2, axis=1)
    p[1:(len(x)+1)//2] *= 2
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    bands = [p[f < 200].sum(), p[(f >= 200) & (f <= 2000)].sum(), p[f > 2000].sum()]
    return np.array(bands) * 100 / p.sum()


def measurements(x, layers):
    """Use decoded PCM for the mix and final floating-point stems for layers."""
    n = len(x)
    report = [
        "## Delivery checks", "",
        f"`ambience.wav` · {RATE:,} Hz · stereo · 16-bit PCM · **{n/RATE:.3f} s** · "
        f"{n:,} stereo sample frames ({2*n:,} individual samples).",
        "",
        "The specified audio length ends 16 sample frames before the end of 224 picture frames. "
        "The fade runs to that audio endpoint. The first 400 ms fade in and the last 600 ms fade out.",
        "",
        "Levels below are in dBFS. Peak is the largest absolute sample on either channel. "
        "RMS averages power over both channels. The mix measurements use the decoded WAV.",
        "",
        "| Interval (s) | Peak | RMS | L/R correlation |",
        "| --- | ---: | ---: | ---: |",
    ]
    segments = [("Full track", x), ("S1", x[:CUT]), ("S2", x[CUT:]),
                ("Bar 80", x[HOLD:])]
    for i in range(0,n,RATE):
        j = min(i+RATE,n)
        segments.append((f"{i/RATE:.3f}–{j/RATE:.3f}",x[i:j]))
    for name, part in segments:
        peak = decibels(np.max(abs(part)))
        report.append(f"| {name} | {peak} | {decibels(rms(part))} | {correlation(part):.3f} |")

    report.extend([
        "", "### RMS by layer", "",
        "Stereo levels include perspective, reflections, crossfade and end fades, before dither. "
        "A dash means the source contributes no samples. The 48 ms overlap at 3.500 s "
        "puts a trace of some sources on both sides of the picture cut.",
        "",
        "| Source | S1 | S2 | Bar 80 only |", "| --- | ---: | ---: | ---: |",
    ])
    for name, y in layers.items():
        levels = [decibels(rms(part)) for part in (y[:CUT],y[CUT:],y[HOLD:])]
        report.append("| " + name + " | " + " | ".join(levels) + " |")
    margins = []
    for interval in (slice(None),slice(None,CUT),slice(CUT,None)):
        loudest = max(rms(y[interval]) for y in layers.values())
        margins.append(decibels(loudest / rms(layers["Beyond the field"][interval])))
    report.extend([
        "", f"The continuous field bed sits {margins[0]} dB below the loudest layer by RMS "
        f"across the track, {margins[1]} dB below in S1 and {margins[2]} dB below in S2.",
        "", "### Share of signal energy", "",
        "| Interval | Below 200 Hz | 200 Hz to 2 kHz | Above 2 kHz |",
        "| --- | ---: | ---: | ---: |",
    ])
    for name, part in segments[:4]:
        report.append("| " + name + " | " + " | ".join(f"{v:.2f}%" for v in energy(part)) + " |")

    radius = RATE//10
    step = np.abs(np.diff(x[CUT-radius:CUT+radius+1],axis=0))
    j, c = np.unravel_index(np.argmax(step),step.shape)
    jump = step[j,c]
    where = (CUT-radius+j+1)/RATE
    seam = np.max(np.abs(x[CUT]-x[CUT-1]))
    mono = x.mean(axis=1)
    non_air = [y for k,y in layers.items() if k not in
               ("Beyond the field","Slab breeze","Air at height","Air over metal","Tree line")]
    last = max(np.flatnonzero(np.any(y != 0,axis=1))[-1] for y in non_air)
    assert last < HOLD
    assert -.2 < correlation(x) < .9
    assert not np.any(x[[0,-1]])
    report.extend([
        "", "### Cut and tail", "",
        f"- The largest adjacent sample change within ±100 ms of 3.500 s was "
        f"**{jump:.6f} of full scale** ({round(jump*32768)} PCM counts, "
        f"{decibels(jump)} dBFS) on the {'left' if c==0 else 'right'} at {where:.6f} s. "
        f"Across the cut itself it was {seam:.6f} ({round(seam*32768)} counts).",
        f"- Averaging left and right gives {decibels(rms(mono))} dBFS RMS in mono, "
        f"a {decibels(rms(x)/rms(mono))} dB drop.",
        f"- The last non-air layer ends by {(last+1)/RATE:.3f} s. "
        "Only the four wind layers continue through bar 80. Both end samples are zero.",
    ])
    return "\n".join(report) + "\n"


def write_notes(report):
    path = HERE / 'SOUNDNOTES.md'
    if path.exists():
        sheet = path.read_text(encoding='utf-8').partition('## Delivery checks')[0].rstrip()
        tmp = path.with_suffix('.md.tmp')
        tmp.write_text(sheet + '\n\n' + report, encoding='utf-8')
        tmp.replace(path)
    print(report)


if __name__ == '__main__':
    layers = make_layers()
    track = deliver(sum(layers.values()))
    write_notes(measurements(track, layers))
