"""Flight 376, bars 21–24. Render with Blender's standalone Python and NumPy.

Every sustained source runs on one clock throughout the take. The three
listening positions hear filtered versions of the very same pressure signal.
All times in the foley score are local picture frames, starting at one.
"""

from pathlib import Path
import wave
import numpy as np


HERE = Path(__file__).resolve().parent
RATE = 48_000
N = 9333 * RATE // 1000
SPF = RATE // 24
CUTS = (70 * SPF, 140 * SPF)
SHOTS = (0, *CUTS, N)
T = np.arange(N) / RATE
TWOPI = 2 * np.pi
# Leave padding on either end of stationary FFT noise and room filtering.
BLOCK = 1 << 19
F = np.fft.rfftfreq(BLOCK, 1 / RATE)


def db(x):
    return 20 * np.log10(np.maximum(1e-12, x))


def amp(d):
    return 10.0 ** (d / 20)


def rms(x):
    return np.sqrt(np.mean(x * x))


def unit(x):
    return x / rms(x)


def ease(t, a, b):
    return .5 - .5 * np.cos(np.pi * np.clip((t - a) / (b - a), 0., 1.))


def drift(rng, t, span):
    """Smooth random movement between irregularly spaced control points."""
    knots = np.r_[0., np.cumsum(rng.uniform(.58, 1.42,
                     size=int(np.ptp(t) / (.58 * span)) + 6))] * span + t[0] - span
    values = rng.uniform(-1., 1., size=len(knots))
    p = np.interp(t, knots, np.arange(len(knots)))
    j = p.astype(int)
    return values[j] + (values[j + 1] - values[j]) * ease(p - j, 0, 1)


def colour(f, curve):
    """Spectral amplitude in dB, interpolated on a log-frequency axis."""
    hz, level = np.array(curve).T
    return amp(np.interp(np.log2(f.clip(1)), np.log2(hz), level))


def air_noise(rng, curve):
    h = colour(F, curve)
    h[0] = 0
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(BLOCK)) * h)
    margin = (BLOCK - N) // 2
    return unit(x[margin:margin + N])


def oscillator(rng, pitch, harmonics):
    phase = TWOPI / RATE * np.cumsum(pitch)
    return sum(weight * np.sin(k * phase + rng.uniform(0, TWOPI))
               for k, weight in enumerate(harmonics, 1))


def lowpass(f, corner, poles=2):
    return 1.0 / np.sqrt(1.0 + (f / corner) ** (2 * poles))


# Use the same crossfade for level, azimuth, spectral tilt and reflected field.
def angles():
    a, b = (ease(T, (c - 1200) / RATE, (c + 1200) / RATE) for c in CUTS)
    return (1 - a, a - b, b)


VIEWS = angles()
FADE = ease(T, 0, .400) * ease(T[::-1], 0, .600)

# Excess paths in ms, roughly 34 cm per ms. Cloth behind the seats absorbs
# most of the later energy. The shelf is very near in the second position.
BOUNCES = ((1.29, 2.17, 3.87, 5.31, 6.93, 10.19),
           (.48, 1.81, 2.73, 4.49, 5.55, 8.35),
           (.63, 1.28, 2.11, 3.23, 4.76, 7.46))


def field(mid, side, positions, narrow_below, reflections):
    """Stereo field, narrowed towards bass. Positions specify dBFS RMS,
    balance, HF cutoff and relative side gain. Mono receives the common field.
    """
    mid_fft = np.fft.rfft(unit(mid), BLOCK)
    side_fft = np.fft.rfft(unit(side), BLOCK) * F / np.hypot(narrow_below, F)
    out = np.zeros((N, 2))
    for w, times, (level, pan, top, spread) in zip(VIEWS, BOUNCES, positions):
        window = lowpass(F, top)
        m = np.fft.irfft(mid_fft * window)[:N]
        s = np.fft.irfft(side_fft * window)[:N] * spread
        l = (m + s) * np.sqrt(1 - pan)
        r = (m - s) * np.sqrt(1 + pan)
        # Reflections arrive in alternating ears from the asymmetric sides
        # of the shell. Keep them weak on the transmitted bass.
        bounce = np.fft.irfft(mid_fft * window * lowpass(F, 2300))[:N]
        for i, t in enumerate(times):
            delay = round(t * RATE / 1000)
            out_ear = r if i % 2 else l
            out_ear[delay:] += (reflections * .79**i) * bounce[:-delay]
        stereo = np.column_stack((l, r))
        out += unit(stereo) * (amp(level) * w)[:, None]
    return out


def return_air():
    rng = np.random.default_rng(3601)
    duct = ((12, -68), (54, -16), (106, -5), (170, -7), (254, 0), (316, -6),
            (485, -4), (705, -12), (1430, -16), (3520, -23), (9000, -49),
            (18000, -85))
    def flow():
        return air_noise(rng, duct) * amp(.65 * drift(rng, T, .64))
    return field(flow(), flow(), [(-50., -.02, 2200, .76),
                                  (-49., .13, 2620, .84),
                                  (-51., .02, 1730, .71)], 145, .17)


def engines():
    """The two pairs couple to the floor, well aft. Most of the energy
    arrives as a filtered wash. Keep the individual rotors buried in it."""
    rng = np.random.default_rng(3593)
    hull = ((9, -80), (23, -26), (39, -8), (54, -4), (67, -6), (82, 0),
            (105, -5), (127, -3), (158, -10), (184, -6), (245, -12),
            (330, -14), (505, -19), (710, -26), (1500, -43), (4300, -90))
    low = ((14, -66), (36, -12), (50, 0), (74, -5), (131, -20), (297, -55),
           (520, -90))
    def pressure():
        wash = air_noise(rng, hull) * amp(.77 * drift(rng, T, .59))
        deep = air_noise(rng, low) * amp(1.27 * drift(rng, T, .94))
        return wash + .42 * deep
    mid, side = pressure(), pressure()
    change = ease(T, 5.92, 8.6) * .003
    for i, pitch in enumerate((96.72, 97.24, 96.49, 97.08)):
        rate = pitch * (1 + change) + .16 * drift(rng, T, .77)
        turbine = oscillator(rng, rate, (1, .43, .13, .056))
        shaft = oscillator(rng, rate * 1.493 + .11 * drift(rng, T, .57),
                           (.49, .17, .08))
        tone = (turbine + shaft) * amp(1.6 * drift(rng, T, .8))
        mid += .246 * tone
        side += (.14 if i < 2 else -.14) * tone
    # Still at full cruise. It is the listener who travels towards the dial.
    recede = amp(-2.2 * ease(T, 7.21, 8.72))
    return field(mid * recede, side * recede, [(-24.3, .00, 880, .44),
                                               (-28.45, -.03, 515, .42),
                                               (-31.1, .01, 432, .40)], 112, .063)


def panes():
    """Airflow over skin and seals. Let the broad middle reach the mic
    through the glass, the very fine edge along the frame."""
    rng = np.random.default_rng(16200)
    skin = ((14, -65), (49, -19), (93, -9), (132, -6), (182, -8), (248, -2),
            (326, -4), (417, 0), (550, -2), (750, -7), (942, -6),
            (1380, -10), (1870, -13), (2420, -14), (3800, -19),
            (6500, -26), (10400, -34), (17800, -70))
    seal = ((90, -80), (570, -30), (1000, -14), (1780, -5), (2350, -5),
            (3270, -1), (3820, -3), (4680, 0), (5600, -4), (7050, -6),
            (9300, -13), (13000, -29), (18600, -75))
    def stream():
        core = air_noise(rng, skin) * amp(.56 * drift(rng, T, .61) +
                                           .23 * drift(rng, T, .082))
        thread = air_noise(rng, seal) * amp(.65 * drift(rng, T, .39) +
                                             .21 * drift(rng, T, .113))
        return core, thread
    (body, edge), (body_side, edge_side) = stream(), stream()
    through_glass = field(body, body_side, [(-26.65, -.08, 7590, .75),
                                            (-30.35, .17, 4510, .58),
                                            (-27.65, .11, 8520, .68)], 355, .152)
    # The seat screens the forward glass at the shelf. A nearer seal runs
    # along the starboard window and still carries the same fine rush.
    along_frame = field(edge, edge_side, [(-38.6, -.07, 7940, .75),
                                          (-39.85, .28, 7300, .66),
                                          (-38.9, .13, 8720, .70)], 355, .08)
    return through_glass + along_frame * amp(3.45 * ease(T, 7.24, 8.65))[:, None]


def panel():
    """Cooling blower with a little transmitted motor and converter sound.
    No ping, sweep effect or radio."""
    rng = np.random.default_rng(1973)
    vent = ((17, -78), (93, -27), (180, -8), (243, -11), (327, -4), (366, -1),
            (394, -5), (538, -7), (648, -3), (720, -7), (840, -14),
            (1360, -14), (1680, -10), (1870, -14), (3200, -18), (6700, -29),
            (14500, -70))
    def blower():
        return air_noise(rng, vent) * amp(.5 * drift(rng, T, .44))
    mid, side = blower(), blower()
    for rate in (119.4, 120.8):
        speed = rate + .49 * drift(rng, T, .47)
        mid += .34 * oscillator(rng, speed, (.96, .59, 1, .18, .36, .05, .24))
    line = 399.84 + .085 * drift(rng, T, .69)
    mid += .244 * oscillator(rng, line, (1, .5, .08, .15))
    # Reflection clears the face. Ease the near hum away, hold the air.
    fall = amp(-4. * ease(T, 7.58, 8.71))
    return field(mid * fall, side * fall, [(-31.7, -.14, 4310, .48),
                                          (-36.1, -.26, 2270, .58),
                                          (-30.25, -.20, 6140, .37)], 185, .198)


# Close sound. A pressure curve is a set of (local frame, value) pairs.
def frames(shot):
    return 1. + np.arange(SHOTS[shot] - SHOTS[shot - 1]) / SPF


def shape(f, *points):
    xp, yp = np.array(points).T
    p = np.interp(f, xp, np.arange(len(points)))
    j = np.minimum(p.astype(int), len(points) - 2)
    return yp[j] + (yp[j+1] - yp[j]) * ease(p - j, 0, 1)


def grain(rng, n, curve, density=0):
    """Body-filtered contact. A sparse random drive leaves individual
    asperities audible. Dense friction is the limiting case."""
    size = 1 << (n + 4095).bit_length()
    bins = np.fft.rfftfreq(size, 1 / RATE)
    drive = rng.standard_normal(size)
    if density:
        # Individual contacts can only carry a little of the load.
        drive = np.tanh(.62 * drive) * (rng.random(size) < density / RATE)
    y = np.fft.irfft(np.fft.rfft(drive) * colour(bins, curve))
    return unit(y[2048:n+2048])


def traverse(profile, speed):
    """Read a new stretch of a rough surface at the hand's varying speed."""
    return np.interp(np.cumsum(speed), np.arange(len(profile)), profile)


def highest_rms(y, ms=80):
    window = round(ms * RATE / 1000)
    sq = np.cumsum(np.r_[0, np.mean(y * y, axis=1)])
    return np.sqrt(np.max(sq[window:] - sq[:-window]) / window)


def local(y, shot, pan, level, top, reflected):
    """Direct path plus early returns inside a narrow, padded cockpit.
    Pan includes an interaural delay. Darker first bounces are different
    lengths on the shelf, between the seats and at the front bulkhead.
    `level` is the loudest 80 ms, so silences don't change the gain.
    """
    rng = np.random.default_rng(1000 + shot)
    times = BOUNCES[shot-1]
    n = len(y)
    block = 1 << (n + 6143).bit_length()
    f = np.fft.rfftfreq(block, 1 / RATE)
    spec = np.fft.rfft(y, block) * lowpass(f, top, 3)
    spec *= (f / np.hypot(f, 70)) ** 2
    # Up to 27 samples between ears in the bass. Limit phase separation
    # above 1 kHz and let level and head shadow locate the treble. This
    # avoids moving cancellation bands on the sleeve and paper in mono.
    phase = (TWOPI * 13.5 / RATE) * f / np.hypot(1., f / 1020.)
    shadow = .56 * (1. - lowpass(f, 3100))
    result = np.zeros((N, 2))
    pair = result[SHOTS[shot-1]:SHOTS[shot]]
    # Blend adjacent positions as the hand moves. Eighth steps keep
    # interpolation loss below 0.06 dB even at the top of the band.
    position = 8 * pan
    first = int(np.floor(np.min(position)))
    last = int(np.ceil(np.max(position)))
    for ear, side in enumerate((-1, 1)):
        direct_path = np.zeros(n)
        for i in range(first, last + 1):
            offset = side * i / 8.
            # At wide angles keep each ear within 0.51 radians of centre.
            # This keeps the collar's high rasp intact in the mono sum.
            angle = phase * offset
            angle /= (1 + (angle / .51)**4)**.25
            response = np.exp(1j * angle) * (1 - max(0., -offset) * shadow)
            weight = np.maximum(0., 1. - np.abs(position - i))
            direct_path += weight * np.fft.irfft(spec * response)[:n]
        ir = np.zeros(block)
        for arrival, a in zip(times, (1., .68, -.51, .36, .26, -.19)):
            i = round(RATE * (arrival + rng.uniform(-.20, .20)) / 1000)
            ir[i] += a
        t = np.arange(4300) / RATE
        ir[:len(t)] += (.064 * rng.normal(size=len(t)) * ease(t, .002, .009)
                        * np.exp(-t / .013))
        reflected_path = np.fft.irfft(spec * np.fft.rfft(ir) *
                                      lowpass(f, 3460))[0:n]
        pair[:, ear] = (np.sqrt(1. + side * pan) * direct_path
                        + reflected * reflected_path)
    pair *= (ease(T[:n], 0, .01) * ease(T[:n][::-1], 0, .01))[:, None]
    pair *= amp(level) / highest_rms(pair)
    return result


def pencil():
    """One pass along the column. Some fibres catch under the point. The
    pressure eases as the tip slows and a short, duller sound frees it."""
    rng = np.random.default_rng(4004)
    f = frames(2)
    n = len(f)
    # A single draw, quickest before the middle. Pressure lags speed
    # slightly as the point comes to rest at +4 s.
    speed = shape(f, (4.8, .19), (7.4, .62), (10.5, .71), (13.8, .94),
                  (17.2, .78), (18.8, .82), (22.6, .51), (24.8, .48),
                  (27.9, .15), (28.55, 0))
    speed *= 1 + .12 * drift(rng, f, 1.08) + .055 * drift(rng, f, .24)
    force = shape(f, (5, 0), (6.3, .49), (8.2, .70), (10.4, .59),
                  (13.5, .84), (17.6, .79), (21.6, .56), (24.3, .61),
                  (27.4, .31), (28.6, 0))
    force *= amp(1.95 * drift(rng, f, .72) + 1.6 * drift(rng, f, .125))
    tooth = grain(rng, n, ((185, -68), (870, -29), (1620, -14), (2690, -5),
                          (3290, -9), (4740, 0), (5210, -3), (6630, -3),
                          (8830, -12), (11200, -25), (16100, -66)), 6800)
    lead = grain(rng, n, ((86, -68), (527, -25), (980, -7), (1170, -13),
                         (1450, 0), (1640, -10), (1960, -4), (2210, -11),
                         (2720, -5), (4110, -24), (8700, -74)), 2040)
    wood = grain(rng, n, ((80, -65), (314, -9), (456, -5), (515, -11),
                         (726, 0), (814, -9), (979, -5), (1430, -18),
                         (2740, -42), (8710, -78)), 1190)
    # A few rough patches on the paper. The sliding point releases
    # grains in clusters, each driving both the shaft and the lead.
    # Their rate follows distance travelled. The resonances stay put.
    texture = amp(3.9 * drift(rng, f, .32) + 2.7 * drift(rng, f, .051))
    density = 780 * speed * texture
    hits = rng.random(n) < density / RATE
    drive = hits * np.tanh(1.2 * rng.standard_normal(n))
    t = np.arange(768) / RATE
    response = np.zeros_like(t)
    for hz, level, decay in ((716, .18, .0033), (1435, .45, .0018),
                             (2070, .51, .0011), (3230, .62, .00084),
                             (4770, .49, .00052), (6670, .39, .00039)):
        response += level * np.exp(-t / decay) * np.sin(TWOPI * hz * t)
    size = 1 << (n + len(t)).bit_length()
    catches = np.fft.irfft(np.fft.rfft(drive, size) *
                           np.fft.rfft(response, size))[:n]
    catches /= rms(catches[5*SPF:27*SPF])
    grit = .73 * traverse(tooth, speed) + .61 * lead + .34 * wood
    drag = force * (grit * np.sqrt(speed) + .61 * catches)
    # Leave air around the hesitation. A roll between fingertips, then
    # a short pull of the point off the paper, with no landing tap.
    grip = shape(f, (39.4, 0), (40.9, .19), (41.7, .115), (42.4, .245),
                 (43.7, 0)) * (wood + .59 * lead)
    lift = shape(f, (43, 0), (43.53, .16), (43.75, .093), (44.04, .44),
                 (44.28, .27), (44.77, 0)) * (.7 * lead + tooth)
    pan = -.115 + .176 * ease(f, 5, 28) + .13 * ease(f, 40, 45)
    return local(drag + grip + lift, 2, pan, -25.25, 8590, .12)


def paper():
    """A creased double thickness slips, unbends in small runs of fibres
    and is quiet again. The changing slope opens the top of the sound."""
    rng = np.random.default_rng(1073)
    f = frames(2)
    n = len(f)
    flex = grain(rng, n, ((48, -80), (192, -16), (369, -2), (488, -8), (637, 0),
                         (849, -9), (1130, -5), (1630, -14), (3390, -31),
                         (7200, -70)), 1950)
    edge = grain(rng, n, ((131, -76), (650, -25), (1240, -8), (2530, -6),
                         (3090, -2), (3990, -5), (5260, -1), (6200, -6),
                         (7890, -7), (13200, -31), (17600, -73)), 9200)
    flex_env = shape(f, (6, 0), (12.4, .08), (16, .06), (22, .111), (28, 0),
                     (44.7, 0), (48.8, .32), (50.2, .29), (52.6, .59),
                     (55.8, .31), (58.2, .295), (62.2, 0))
    exposed = .25 + .16 * ease(f, 45, 50) + .36 * ease(f, 50, 57)
    bow = flex_env * (.89 * flex + exposed * edge)
    bow *= amp(2.1 * drift(rng, f, .31))
    # The free part gets longer as the corner lifts. All the little slips
    # along the crease drive the same softening sheet. The higher modes
    # belong to the narrow strip that is unbending, and die much faster.
    released = shape(f, (45, 0), (49.5, .16), (54, .71), (59, .95), (62, 1))
    phase = TWOPI * np.cumsum((1 - .21 * released) / RATE)
    # Separate excitation so the slips cannot double the noise of the edge.
    fibres = grain(np.random.default_rng(2301), n,
                   ((400, -62), (1400, -16), (3100, -5), (4070, 0),
                    (6820, -4), (10200, -17), (15000, -56)))
    t = np.arange(2880) / RATE
    attack = ease(t, 0, .00051)
    fold = np.zeros(n)
    for start, count, spacing, force in ((47.3, 9, .29, .40), (50.6, 22, .205, .94),
                                          (56.5, 12, .24, .65), (60.1, 5, .28, .31)):
        frame = start
        for k in range(count):
            frame += spacing * rng.uniform(.26, 1.42) * (1 + k / count * .44)
            i = round((frame - 1) * SPF)
            path = phase[i:i+len(t)] - phase[i]
            flick = np.zeros_like(t)
            for hz, a, decay in ((796, .44, .007), (1157, .46, .0049),
                                 (1685, .68, .0041), (2516, .63, .0028)):
                flick += (a * np.sin(hz * path * rng.uniform(.958, 1.042) + .35 * hz / 800)
                          * np.exp(-t / decay))
            pitch = rng.uniform(.79, 1.21)
            for hz, a in ((3390, .64), (4680, .51), (6380, .41), (8880, .27)):
                decay = rng.uniform(.0034, .0073) * (1100 / hz)**.6
                ph = TWOPI * hz * pitch * rng.uniform(.84, 1.18)
                flick += a * np.sin(ph * t * (1. - 2.6 * t)) * np.exp(-t / decay)
            flick += .64 * fibres[i:i+len(t)] * np.exp(-t / .0036)
            strength = .47 + .53 * np.sin(np.pi * (k + .5) / count)
            level = force * amp(rng.uniform(-4, 2)) * strength
            fold[i:i+len(t)] += flick * attack * level * rng.choice((-1, 1))
    pan = -.12 - .21 * ease(f, 45, 59)
    return local(bow + 1.02 * fold, 2, pan, -28.7, 9960, .135)


def suit():
    """Same cotton weave on three different movements. A soft rush on
    folds, closer raised threads and the finer rasp where seams pass."""
    rng = np.random.default_rng(2101)
    total = np.zeros((N, 2))
    for shot in range(1, 4):
        f = frames(shot)
        n = len(f)
        cloth = grain(rng, n, ((45, -75), (160, -11), (284, 0), (390, -5),
                              (553, -2), (810, -8), (1130, -9), (1460, -14),
                              (2140, -17), (4030, -30), (8300, -74)))
        ridge = grain(rng, n, ((99, -75), (426, -28), (923, -5), (1180, -3),
                              (1560, -7), (2140, -2), (2730, -7), (3430, -7),
                              (4850, -13), (6730, -18), (12100, -63)), 5700)
        weave = grain(rng, n, ((98, -64), (1850, -27), (3060, -11), (4490, -2),
                              (5900, -5), (7780, -11), (12800, -37),
                              (17800, -72)), 4800)
        if shot == 1:
            pressure = shape(f, (9.2, 0), (14.7, .61), (17.8, .51), (21.1, .93),
                             (26.2, .37), (27.9, .52), (34.2, 0))
            seam = shape(f, (13, 0), (15.2, .20), (17, 0), (18.6, .31),
                         (21.8, .92), (25.6, 0), (26.9, .28), (28.6, 0))
            pan = .54 - .115 * ease(f, 10, 30)
            level, top, refl = -28.1, 5240, .225
        elif shot == 2:
            pressure = shape(f, (7, 0), (16, .14), (27.8, 0), (41, 0),
                             (44, .49), (45, .35), (48.7, .72), (54, 0))
            seam = shape(f, (43, 0), (45.1, .49), (46.7, .18),
                         (48.2, .38), (50, 0))
            pan = .37 + .12 * ease(f, 42, 54)
            level, top, refl = -34.6, 6170, .162
        else:
            pressure = shape(f, (5, 0), (10.3, .43), (13, .31), (17.7, .89),
                             (21.1, .72), (25.8, .83), (31.4, .23), (34, .36),
                             (39.7, .08), (42.4, 0), (44.3, .21), (49.6, 0))
            seam = shape(f, (9, 0), (10.9, .28), (13.1, 0), (16, .4),
                         (17.8, .8), (20, .24), (22, .08), (24.6, .47),
                         (28.2, 0), (32.3, .26), (35.6, 0), (41.3, 0),
                         (43.9, .19), (46.7, 0))
            pan = .46 - .36 * ease(f, 6, 37)
            level, top, refl = -26.1, 8120, .105
        # In the close shot the seam comes through first. A softer fold
        # runs up the sleeve behind it as the wrist slows down.
        release = ease(f, 18, 26) if shot == 3 else 0.
        velocity = .38 + .57 * pressure + .092 * drift(rng, f, .52)
        velocity *= 1 - .18 * release
        folds = cloth * pressure * amp(1.55 * drift(rng, f, .81))
        threads = (ridge + .67 * traverse(weave, velocity)) * (.65 * pressure + .66 * seam)
        threads *= amp(2.4 * drift(rng, f, .28) + 1.77 * drift(rng, f, .091))
        # Diagonal weave going by. Uneven spacing keeps the raised rows
        # from reading as a zip fastener.
        spacing = 1 + .41 * drift(rng, f, .44) + .22 * drift(rng, f, .17)
        ribs = np.sin(TWOPI * np.cumsum(velocity * spacing * 173 / RATE))
        threads *= 1 + .43 * ribs * seam
        folds *= 1 + .17 * release
        threads *= 1 - .25 * release
        total += local(folds + threads, shot, pan, level, top, refl)
    return total


def lead():
    rng = np.random.default_rng(1705)
    f = frames(1)
    # The PVC jacket drags on the collar. Small groups of fibres let go
    # together, exciting the narrower band of the jacket.
    nap = grain(rng, len(f), ((63, -71), (237, -20), (391, -2), (480, -6),
                              (720, 0), (990, -3), (1670, -9), (2340, -7),
                              (3270, -14), (4780, -18), (9600, -68)), 3830)
    pinch = grain(rng, len(f), ((100, -71), (418, -22), (602, -2), (677, -12),
                                (853, 0), (925, -13), (1250, -7), (1380, -18),
                                (1940, -9), (4600, -39), (11700, -73)), 820)
    # Model the drop as a damped pendulum with 46 cm free to swing.
    # Position moves the source. Speed drives the rasp, while pressure
    # varies independently as the jacket crosses the seam of the collar.
    t = np.maximum(0, (f - 17.5) / 24)
    drag = .91
    w = np.sqrt(9.81 / .46 - drag**2)
    swing = -np.exp(-drag*t) * (np.cos(w*t) + (drag/w)*np.sin(w*t))
    speed = np.abs(np.sin(w*t)) * np.exp(-drag*t)
    pan = -.41 + (.103 / .45) * swing
    load = shape(f, (18.7, 0), (22, .55), (23, .39), (25.3, .94), (28, .51),
                 (30.2, .84), (33.5, 0), (38, 0), (41.7, .55), (46.4, 0))
    slip = speed * (1. + .33 * drift(rng, f, .17))
    ridges = np.cos(TWOPI * np.cumsum(slip * 106 / RATE))
    rough = nap + .91 * pinch * (1 + .66 * ridges)
    pressure = load * np.sqrt(speed) * amp(2.7 * drift(rng, f, .29))
    # The weave at the edge of the collar comes clear on the way back.
    seam = grain(rng, len(f), ((250, -61), (1050, -21), (1860, -5),
                 (2450, 0), (3370, -6), (4850, -13), (8640, -67)), 2120)
    rough += (.23 + .52 * ease(f, 33, 38)) * seam
    y = pressure * rough
    return local(y, 1, pan, -28.9, 5630, .17)


def counter():
    rng = np.random.default_rng(205)
    f = frames(3)
    # Very small movement behind glass. Gear mesh is felt as a grain, with
    # no detent and no clocklike ticks.
    motion = shape(f, (22, 0), (30, .29), (36.7, .51), (43.6, .93), (49.7, .69),
                   (54.6, .74), (59.6, .36), (64.3, 0))
    body = grain(rng, len(f), ((99, -68), (460, -27), (623, -13), (760, -8),
                              (882, -18), (1090, -17), (1220, -7), (1293, 0),
                              (1350, -7), (1510, -19), (1870, -6), (2320, -20),
                              (2800, -15), (3200, -26), (7500, -71)), 1830)
    fine = grain(rng, len(f), ((180, -68), (1250, -25), (1730, -1), (2580, -6),
                              (3520, -4), (3920, -14), (5150, -28), (8500, -68)), 2670)
    # A worn bearing has rough and polished stretches. Run over them
    # once, at the speed of the drum. The case resonances stay fixed.
    travel = np.cumsum(motion) / RATE
    load = amp(1.7 * drift(rng, travel, .075) + 1.3 * drift(rng, travel, .019))
    y = (body * load + .34 * fine) * motion
    return local(y, 3, -.16, -34.8, 3680, .14)


def sources():
    return {
        'Cabin return air': return_air(),
        'Engines through structure': engines(),
        'Air on the panes': panes(),
        'Panel equipment': panel(),
        'Suit': suit(),
        'Headset lead': lead(),
        'Pencil': pencil(),
        'Folded sheet': paper(),
        'Mach counter': counter(),
    }


def render():
    layers = sources()
    mix = sum(layers.values()) * FADE[:, None]
    gain = min(amp(-23.) / rms(mix), amp(-4.8) / np.max(np.abs(mix)))
    for layer in layers.values():
        layer *= (gain * FADE)[:, None]
    mix *= gain
    rng = np.random.default_rng(376)
    dither = (rng.random(mix.shape) - rng.random(mix.shape)) * FADE[:, None]
    pcm = np.rint(mix * 32768 + dither)
    assert np.max(np.abs(pcm)) < 32768 * amp(-3)
    target = HERE / 'ambience.wav'
    scratch = target.with_suffix('.wav.tmp')
    with wave.open(str(scratch), 'wb') as out:
        out.setparams((2, 2, RATE, N, 'NONE', 'not compressed'))
        out.writeframes(pcm.astype('<i2').tobytes())
    with wave.open(str(scratch), 'rb') as inp:
        assert inp.getparams()[:4] == (2, 2, RATE, N)
        raw = inp.readframes(N)
        check = np.frombuffer(raw, '<i2').astype(np.float64).reshape(N, 2) / 32768
    assert np.array_equal(check * 32768, pcm)
    assert np.max(np.abs(check[[0, -1]])) == 0.
    for start, end in zip(SHOTS, SHOTS[1:]):
        assert -.2 < np.corrcoef(check[start:end].T)[0, 1] < .9
        levels = [db(rms(x[start:end])) for x in layers.values()]
        assert 20 <= max(levels) - levels[0] <= 30
    assert -.2 < np.corrcoef(check.T)[0, 1] < .9
    scratch.replace(target)
    print(f'{target.name}   {N} frames   gain {db(gain):+.2f} dB')
    print(f'peak {db(np.abs(check).max()):.2f}   RMS {db(rms(check)):.2f} dBFS')
    return layers, check


def band_shares(x):
    """Parseval energy of both channels, counting DC and Nyquist once."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / RATE)
    energy = 2 * (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(axis=1)
    energy[0] *= .5
    if not n % 2:
        energy[-1] *= .5
    assert np.isclose(energy.sum() / n, np.sum(x * x))
    cuts = (np.searchsorted(f, 200), np.searchsorted(f, 2000, side='right'))
    return [100 * v.sum() / energy.sum() for v in np.split(energy, cuts)]


def report(layers, audio):
    """Rebuild only the meter section below the editorial notes."""
    notes = HERE / 'SOUNDNOTES.md'
    marker = '## Measurements'
    prefix = notes.read_text(encoding='utf8') if notes.exists() else '# Four seconds'
    rows = [prefix.partition(marker)[0].rstrip(), '', marker, '',
            f'`ambience.wav` runs **{N/RATE:.3f} s** at {RATE:,} Hz, 16-bit signed stereo PCM. '
            f'There are **{N:,} stereo frames** ({N:,} samples per channel, {N*2:,} sample values). '
            'The requested decimal duration trims 16 samples per channel from the end of '
            '224 picture frames at 24 fps. Both internal cuts are frame exact.', '',
            '### Levels read back from the WAV', '',
            'Peak is the largest absolute sample in either channel. RMS uses both channels equally. '
            'Levels are in dBFS with 32,768 counts as full scale. Times start at zero.', '',
            '| Interval (s) | Frames | Peak | RMS | L RMS | R RMS | L/R correlation |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for start, end in [(0, N)] + [(j, min(j+RATE, N)) for j in range(0, N, RATE)]:
        x = audio[start:end]
        name = 'Whole' if len(x) == N else f'{start/RATE:g}–{end/RATE:g}'
        rows.append(f'| {name} | {len(x):,} | {db(np.max(np.abs(x))):.2f} | '
                    f'{db(rms(x)):.2f} | {db(rms(x[:,0])):.2f} | {db(rms(x[:,1])):.2f} | '
                    f'{np.corrcoef(x.T)[0,1]:.4f} |')

    parts = list(zip(SHOTS, SHOTS[1:]))
    rows += ['', '### Perspective', '',
             'Each layer includes its reflections, stereo placement, cut transitions, overall '
             'gain and fades. These are the floating point stems immediately before summation '
             'and dither. RMS includes rests. The 80 ms columns show the strongest short RMS '
             'within each shot. A dash means the source is absent. All figures are in dBFS.', '',
             '| Source | S1 RMS | S2 RMS | S3 RMS | S1 80 ms | S2 80 ms | S3 80 ms |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for name, layer in layers.items():
        values = [fn(layer[a:b]) for fn in (rms, highest_rms) for a, b in parts]
        rows.append('| ' + name + ' | ' + ' | '.join(
            f'{db(v):.2f}' if v else '—' for v in values) + ' |')
    gaps = [db(max(rms(y[a:b]) for y in layers.values())
               / rms(layers['Cabin return air'][a:b])) for a, b in parts]
    rows += ['', f'The cabin return bed sits {gaps[0]:.1f}, {gaps[1]:.1f} and {gaps[2]:.1f} dB '
             'below the strongest layer by shot RMS in S1, S2 and S3 respectively.', '',
             '### Band energy and stereo', '',
             'Both channels contribute to the unweighted energy shares. Each interval uses '
             'its full discrete Fourier transform. Mono is the average of left and right. '
             'The last column gives its RMS change relative to stereo.', '',
             '| Interval | Peak dBFS | RMS dBFS | <200 Hz | 200–2,000 Hz | >2,000 Hz | L/R correlation | Mono Δ dB |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for i, (a, b) in enumerate([(0, N)] + parts):
        x = audio[a:b]
        name = f'S{i}' if i else 'Whole'
        low, mid, high = band_shares(x)
        corr = np.corrcoef(x.T)[0, 1]
        mono = db(rms(x.mean(axis=1)) / rms(x))
        rows.append(f'| {name} | {db(np.max(np.abs(x))):.2f} | {db(rms(x)):.2f} | '
                    f'{low:.2f}% | {mid:.2f}% | {high:.2f}% | {corr:.4f} | {mono:+.2f} |')

    rows += ['', '### Cut continuity', '',
             'Maximum absolute difference between neighbouring samples on the same channel '
             'within 100 ms either side of each cut. The last column isolates the pair that '
             'straddles the edit, taking the larger channel difference.', '',
             '| Cut | First new sample (0-based) | Largest step (counts) | Fraction of full scale | dBFS | Channel and offset | At cut (counts) |',
             '| --- | ---: | ---: | ---: | ---: | --- | ---: |']
    radius = RATE // 10
    for i, cut in enumerate(CUTS, 1):
        x = audio[cut-radius:cut+radius+1]
        steps = np.abs(np.diff(x, axis=0))
        j, channel = np.unravel_index(np.argmax(steps), steps.shape)
        step = steps[j, channel]
        exact = np.max(steps[radius-1])
        offset_ms = (j+1-radius)*1000/RATE
        rows.append(f'| S{i} → S{i+1} | {cut:,} | {step*32768:,.0f} | {step:.6f} | '
                    f'{db(step):.2f} | {"LR"[channel]} {offset_ms:+.2f} ms | {exact*32768:,.0f} |')
    scratch = notes.with_suffix('.md.tmp')
    scratch.write_text('\n'.join(rows) + '\n', encoding='utf8')
    scratch.replace(notes)
    print(f'Updated {notes.name}')


if __name__ == '__main__':
    report(*render())
