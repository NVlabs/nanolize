"""On the frame. Synthesize two contact pickups using NumPy.

Run with python3 sound.py
The WAV and the measurements in SOUNDNOTES.md are replaced on each run.
"""
from pathlib import Path
from functools import lru_cache
import hashlib
import os
import wave
import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48000
N = 14 * SR
T = np.arange(N) / SR
SPF = SR // 24
CUTS = (84 * SPF, 240 * SPF)
BRAKE, FAR, NEAR = [(fr - 1) / 24 for fr in (265, 286, 294)]
TAU = 2 * np.pi
BED = ('Rail pump', 'Circulator')


# Drive dimensions in metres from the shared elevator model.
DRUM_RADIUS = .2795
DRUM_PITCH = 1.2


def gain(db):
    return 10 ** (db / 20)


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


def unit(x):
    return x / rms(x)


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x * x * (3 - 2 * x)


def gate(start, rise, fall, end, t=T):
    return smooth((t - start) / rise) * smooth((end - t) / (end - fall))


def drift(rate, n=N, source=None):
    """Irregular smooth modulation with new values at approximately rate Hz."""
    count = int(n * rate / SR) + 4
    knots = (rng if source is None else source).uniform(-1, 1, count)
    p = np.arange(n) * (rate / SR)
    i = p.astype(int)
    return knots[i] + smooth(p - i) * (knots[i+1] - knots[i])


def field(modes, n=N, rate=SR):
    """Stationary random strain concentrated around damped metal resonances.
    Each triple is (centre in Hz, half width, relative RMS weight).
    """
    f = np.fft.rfftfreq(n, 1 / rate)
    power = np.zeros_like(f)
    for centre, width, weight in modes:
        power += (weight**2 / width) / (1 + ((f - centre) / width)**2)**2
    z = rng.normal(size=len(f)) + 1j * rng.normal(size=len(f))
    z *= np.sqrt(power) * smooth((f - 19) / 22) / (1 + (f / 6400)**4)
    return unit(np.fft.irfft(z, n))


def pan(x, p):
    return np.column_stack((x * np.sqrt(1 - p), x * np.sqrt(1 + p)))


def friction(bus, at, seconds, level, side, modes, seed):
    """A short run of asperities loading a resonant part. The contact
    ends before the steel stops vibrating. No repeats of a stored sample.
    """
    local = np.random.default_rng(seed)
    a = round(at*SR)
    n = round(seconds*SR)
    # Grain density falls as the two surfaces part.
    u = np.arange(n) / n
    drive = local.standard_normal(n) * (local.random(n) < .23*(1-u))
    drive *= smooth(u/.15)*smooth((1-u)/.7) * (1+.48*drift(9/seconds, n, local))
    t = np.arange(round(SR * 7 * max(m[1] for m in modes))) / SR
    response = np.zeros(len(t))
    for freq, life, weight in modes:
        response += weight * np.sin(TAU*freq*t) * np.exp(-t/life) / np.sqrt(life)
    length = 1 << (len(t) + n - 2).bit_length()
    y = np.fft.irfft(np.fft.rfft(drive, length)*np.fft.rfft(response, length))
    y = y[:n+len(t)-1]
    y *= smooth((len(y)-1-np.arange(len(y))) / (.01*SR))
    bus[a:a+len(y)] += pan(y * (level / rms(y[:n])), side)


def burst(bus, at, level, p, modes, attack, pitch=1., rough=.15, loaded=False):
    """Excite a set of bending modes with a short, slightly rough contact.
    Mode lifetimes are amplitude e-folding times. No pre-echo or room tail.
    """
    start = round(SR * at)
    n = min(N - start, round(8 * max(decay for _, decay, _ in modes) * SR))
    t = np.arange(n) / SR
    hit = np.zeros((n, 2))
    if loaded:
        # The hook closes the small clearance at the pin. Over the first
        # 30 ms the boundary stiffens, then both halves damp as one.
        phase_time = t - .0012 * (1 - np.exp(-t/.032))
        load = smooth((t-.014)/.035)
    else:
        phase_time = t
    for f, decay, weight in modes:
        phase = TAU * f * pitch * rng.uniform(.985, 1.015) * phase_time
        amp = weight * rng.uniform(.86, 1.15)
        shape = np.exp(-t / decay) * smooth(t / min(attack, .23 / f))
        if loaded:
            shape *= 1 - (.09 + .31*f/(f+460))*load
        x = shape * amp * np.sin(phase + rng.uniform(-.65, .65))
        hit += pan(x, np.clip(p + rng.uniform(-.46, .46), -.91, .91))
    # A short scrape as the mating faces slide off their high spots.
    x = field(((276, 134, .52), (718, 410, 1), (1840, 830, .81),
               (2830, 700, .57), (4050, 960, .32)), n)
    x *= smooth(t / attack) * np.exp(-t / (.010 + 2 * attack))
    hit += pan(x * rough, p)
    # Differential travel to the two contact points on opposite cheeks of
    # the supporting member. The paired blows arrive from different sides.
    delay = round((.08 + .52 * abs(p)) * SR / 1000)
    late = 0 if p > 0 else 1
    hit[delay:, late] = hit[:-delay, late].copy()
    hit[:delay, late] = 0
    hit *= smooth((t[-1] - t) / .008)[:, None]
    bus[start:start+n] += hit * (level / np.max(np.abs(hit)))


def empty():
    return np.zeros((N, 2))


@lru_cache(maxsize=1)
def frame_response():
    """Two short, causal steel paths. A tap sends both a direct pulse and
    a flexural wave through a member. The bending wave spreads in time,
    with its high frequencies reaching the mount first.
    """
    f = np.fft.rfftfreq(8192, 1/SR)
    # Group delay for the bending path scales as 1/sqrt(f), rounded
    # below the lowest useful mode. Delay values refer to 120 Hz.
    bend = 2*np.sqrt(120 + 24)*(np.sqrt(f+24)-np.sqrt(24))
    t = np.arange(3360)/SR
    ir = np.zeros((len(t), 2))
    for side, paths in enumerate((((103, .67), (437, -.43), (918, .26)),
                                  ((164, .54), (319, -.45), (799, .31)))):
        for d, strength in paths:
            time = d / SR
            phase = -TAU*time*(.24*f+.76*bend)
            response = np.exp(1j*phase) / (1+1j*f/2800)**2
            branch = np.fft.irfft(response)[:len(t)]
            branch *= smooth((t-.2*time)/.0004) * smooth((.07-t)/.015)
            ir[:, side] += strength*.81*branch
            ir[d, side] += strength*.31
    return ir


def pickup(dry, cutoff, return_level):
    """Band-limited contact pickup and short paths along attached members."""
    # Pad for the full 70 ms path plus the two-pole bass roll-off.
    # This keeps the filter tail from folding onto quiet shot heads.
    n = ((len(dry) + round(.36*SR) + 8191) // 8192) * 8192
    freq = np.fft.rfftfreq(n)
    s = 1j * np.tan(np.pi * freq)
    h = (1 + s / np.tan(np.pi * cutoff / SR)) ** -2
    # Roll the ultra-slow surface contours out of the pickup response.
    h *= (s / (s + np.tan(np.pi * 21 / SR))) ** 2
    returns = np.fft.rfft(frame_response(), n, axis=0)
    spectrum = np.fft.rfft(dry, n, axis=0) * h[:, None] * (1 + return_level*returns)
    return np.fft.irfft(spectrum, n, axis=0)[:len(dry)]


def mix(stems, name, dry, levels, pans, filters=(2280, 1570, 4950), seat_return=.21):
    # Apply the new perspective to the same continuous performance at each cut.
    # Constant-sum, sample-smooth 50 ms crossfades on correlated material.
    half = round(.025 * SR)
    signal = empty()
    for k, (a, b) in enumerate(zip((0,) + CUTS, CUTS + (N,))):
        left = max(0, a-half)
        right = min(N, b+half)
        pre = max(0, left - round(.36*SR))
        if not np.any(dry[pre:right]):
            continue
        y = pickup(dry[pre:right], filters[k], (.51, .68, seat_return)[k])[left-pre:]
        y *= np.sqrt([1 - pans[k], 1 + pans[k]]) * gain(levels[k])
        if k > 0:
            y[:2*half] *= smooth(np.arange(2*half) / (2*half))[:, None]
        if k < 2:
            y[-2*half:] *= (1 - smooth(np.arange(2*half) / (2*half)))[:, None]
        signal[left:right] += y
    # Remove FFT roundoff at inactive heads/tails, below -240 dBFS.
    signal[np.abs(signal) < 1e-12] = 0
    stems[name] = signal


def services(stems):
    for name, fundamental, pans, levels in (
            ('Rail pump', 49.7, (-.57, -.48, -.44), (-57, -65, -59)),
            ('Circulator', 81.3, (.51, .42, .53), (-57, -64, -58))):
        f = fundamental
        x = empty()
        for i in range(2):
            phi = TAU * f * (T + .00088 * drift(.81)) * (1 + i * .0041)
            band = field(((f, 8, 1), (2*f, 13, .7), (4*f, 42, .55), (7*f, 80, .24)))
            q = band + .56*np.sin(phi) + .29*np.sin(2*phi + 1.2*i)
            x += pan(q * (1 + .18 * drift(1.14)), (i - .5) * 1.32)
        mix(stems, name, unit(x), levels, pans, (540, 390, 445))


def drive(stems):
    # Same distance and its derivative as the roller animation in shared.py.
    d = np.where(T < 10, 5.8 - .08*(10-T) - .05*(10-T)**2,
                 5.84 - .04*np.maximum(0, 11-T)**2)
    v = np.where(T < 10, 1.08 - .10*T, .08*np.maximum(0, 11-T))
    angle = d / DRUM_RADIUS
    motor = empty()
    load = np.random.default_rng(72194)
    common = .0024*drift(6.7, source=load)
    for side in (-1, 1):
        # Shaft orders, not fixed notes. Pole ripple is heard through broad
        # resonances of the gearless motor casing and the bearing supports.
        x = np.zeros(N)
        # Slight torsion in the driven shafts. Shared tread loading
        # and independent torque corrections broaden the high orders first.
        strain = common + .0028*drift(8.7, source=load) + .0009*drift(22.8, source=load)
        rotor = angle + strain*v
        for order, amp in ((96, .29), (192, .79), (288, .56), (384, .69), (576, .47), (960, .31)):
            freq = order * v / (TAU * DRUM_RADIUS)
            partial = np.sin(rotor*order + rng.uniform(0, TAU) + .45*drift(4.8))
            coupling = .47 + .46 / (1 + ((freq-109)/31)**2) + .34 / (1 + ((freq-271)/58)**2)
            x += partial * amp * coupling * smooth((freq-24)/45) * (1+.32*drift(2.6))
        x += .39 * field(((93, 12, .44), (147, 14, 1), (346, 31, .63), (622, 59, .39)))
        motor += pan(x * (1 + .10 * np.cos(angle + side)), side*.73)
    motor *= (v**.49 * smooth((11-T)/.18))[:, None]
    mix(stems, 'Motor banks', motor, (-32, -36, -29), (.0, .02, -.22))

    shoe = empty()
    for side in (-1, 1):
        # Read the changing surface in metres. The five axles encounter the
        # same high points 1.2 m apart, increasingly far apart in time.
        hop = DRUM_PITCH
        density = 16000
        count = int((6 + 4*hop) * density)
        # This field is in cycles per metre. A few long scuffs modulate it.
        profile = field(((135, 58, .77), (396, 147, 1), (847, 298, .66),
                         (1560, 533, .49), (3280, 820, .36)), count, density)
        metres = np.arange(count) / density
        for point, width in ((2.31, .091), (4.88, .034), (5.1, .054),
                             (7.667, .017), (8.921, .043), (9.21, .016)):
            profile *= 1 + .67*np.exp(-((metres-point)/width)**2)
        r = np.zeros(N)
        for j in range(5):
            r += np.interp(d + j*hop, metres, profile) * rng.uniform(.51, 1.)
        q = field(((64, 13, .69), (117, 25, 1), (258, 49, .67), (546, 83, .30)))
        x = r / rms(r[:round(10*SR)])
        x = .92*x*v**.74 + .83*q*v**.43
        x *= (1+.27*drift(5.8)+.16*drift(21.3)) * smooth((11-T)/.21)
        x *= 1+.115*np.cos(2*angle+side)+.081*np.cos(5*angle+2*side)
        shoe += pan(x, side*.8)
    # A worn patch on one drum brushes the laminate once per turn.
    # Its contact time stretches with the last metres of the approach.
    bearing = ((87, .048, .52), (191, .036, .79), (423, .021, 1.),
               (746, .019, .9), (1438, .009, .94), (2731, .006, .55))
    for i, mark in enumerate(np.arange(1.618, d[-1], TAU*DRUM_RADIUS)):
        k = np.searchsorted(d, mark)
        friction(shoe, T[k], .039/v[k], 1.17*v[k]**.79, -.49, bearing, 106+i)
    mix(stems, 'Treads', shoe, (-37, -40, -28), (0, -.03, -.27))


def slips(bus, a, b, count, level, side, seed, scale=1.):
    """Tiny stick-slip releases within a loaded movement. Durations and
    spacings vary independently. These ride under the main slide vibration.
    """
    local = np.random.default_rng(seed)
    gaps = local.exponential(1., count + 1)
    # The time occupied by each bit of travel increases near the stop.
    times = a + (b-a)*(1-np.sqrt(1 - np.cumsum(gaps[:-1])/gaps.sum()))
    for at in times:
        n = int(local.uniform(.038, .070)*SR)
        t = np.arange(n)/SR
        life = local.uniform(.006, .013)
        pitch = scale * local.uniform(.95, 1.05)
        elastic = np.sin(TAU*221*t*pitch) + .82*np.sin(TAU*468*t*pitch)
        rasp = np.sin(TAU*997*t*pitch + .48*np.sin(TAU*123*t))
        profile = (elastic + .69*rasp)*smooth(t/.0017)*np.exp(-t/life)
        profile *= smooth((t[-1]-t)/.004)
        start = round(at*SR)
        force = level*local.uniform(.51, 1.)
        bus[start:start+n] += pan(force*profile, side)


def accessories(stems):
    shutter = empty()
    env = gate(1.34, .77, 4.07, 5.15)
    phase = TAU * 171 * np.cumsum(env * (1 + .041*drift(3.1))) / SR
    joint = field(((166, 24, 1), (329, 43, .66), (736, 102, .46)))
    shutter += pan(env * (.48*np.sin(phase) + .27*np.sin(phase*3) + .74*joint)
                   * (1+.23*drift(6.2)), .24)
    hinge = ((108, .081, .82), (194, .052, 1), (425, .033, .8),
             (824, .019, .43), (1153, .025, .32))
    # The last of the hinge travel drags on the stops before the panel
    # settles. Keep its timbre distinct from the two load-bearing catches.
    friction(shutter, 4.971, .157, .82, .24,
             ((334, .022, .55), (733, .018, .86), (1389, .013, 1),
              (2476, .008, .66)), 342)
    burst(shutter, 5.135, 9.4, .2, hinge, .003, rough=.245)
    mix(stems, 'Shutter', shutter, (-41, -45, -54), (.43, .57, .31))

    pivot = empty()
    for a, z in ((.91, 2.69), (3.17, 4.18), (6.14, 7.68), (8.65, 9.18)):
        env = gate(a, .23*(z-a), z-.36*(z-a), z)
        b = field(((225, 10, .8), (274, 12, 1.), (564, 34, .38), (948, 73, .29)))
        pivot += pan(b * env * (1 + .31*drift(13)) * rng.uniform(.71, 1.2), -.16)
    slips(pivot, 1.75, 2.53, 9, 1.32, -.33, 13, 1.49)
    slips(pivot, 6.62, 7.51, 7, 1.47, -.26, 50, 1.49)
    mix(stems, 'Tracker', pivot, (-44, -48, -53), (-.49, -.38, -.22))

    eye = empty()
    ring = ((131, .055, .44), (293, .038, 1.), (663, .027, .87),
            (1103, .024, .67), (2217, .014, .45))
    for at, strength in ((5.742, .023), (5.784, .049), (5.882, .014)):
        burst(eye, at, strength, .35, ring, .0013, rough=.35)
    # The right-hand tether eye already reaches the right pickup first.
    mix(stems, 'Restraint', eye, (4, 1, -8), (.41, .20, .24))

    guides = empty()
    for side, start in ((-1, 6.57), (1, 7.22)):
        q = field(((87, 16, .9), (175, 24, 1), (340, 94, .83),
                   (796, 115, .64), (1815, 397, .36)))
        slide = gate(start, .88 + side*.21, 8.62 + side*.56, 9.87 + side*.33)
        # Read the slide texture by travel. The two carriages accelerate
        # and settle separately. The last few teeth stretch out in time.
        cursor = np.cumsum(.54+.46*slide)
        q = np.interp(cursor, np.arange(N), q)
        guides += pan(q * slide * (.72+.35*drift(6)+.17*drift(24)), .69*side)
    stop = field(((57, 11, .9), (102, 18, 1), (213, 31, .8),
                  (407, 105, .69), (1053, 375, .35)))
    guides += pan(stop * gate(9.68, .69, 10.59, 11.035) * (.87+.28*drift(9)), .30)
    # The opposite shoe flexes against the cross member as the cushion
    # takes load. Last centimetre starts at t=10.5, speed 0.04 m/s.
    pad = ((72, .057, .86), (145, .045, 1), (278, .025, .63),
           (653, .016, .48), (1142, .013, .24))
    friction(guides, 10.087, .29, .44, -.58, pad, 1902)
    friction(guides, 10.509, .383, .59, -.48, pad, 2256)
    slips(guides, 7.29, 7.89, 11, .84, -.54, 204)
    slips(guides, 8.61, 9.82, 10, .69, .46, 532)
    slips(guides, 10.17, 10.93, 12, 1.03, -.29, 98, .86)
    mix(stems, 'Guide shoes', guides, (-38, -36, -31), (0, 0, .09))


def captures(stems):
    brake = empty()
    disc = ((80, .086, .68), (136, .068, .85), (227, .051, .92),
            (524, .039, .71), (863, .019, .46), (1712, .017, .51),
            (2378, .012, .32))
    for i in range(10):
        lag = 0 if not i else rng.uniform(.002, .031)
        burst(brake, BRAKE + lag, rng.uniform(.054, .106),
              (-1)**i * .48, disc, .0026, rng.uniform(.95, 1.09), .44)
    mix(stems, 'Holding brakes', brake, (-6, -8, -3.8), (0, 0, -.45), (1200, 800, 2740))

    # The castings share low modes. The webs and dogs add short, much
    # higher modes at contact. The lighter flag answers from the near side.
    casting = ((53, .126, .64), (82, .094, .92), (124, .087, .92),
               (188, .078, .74), (294, .058, .68), (402, .051, .56),
               (689, .043, .53), (1124, .032, .49), (1981, .021, .30),
               (2593, .018, .35), (3639, .013, .23))
    pawl = ((152, .051, .41), (331, .042, .78), (576, .033, .75),
            (1178, .027, .72), (2361, .019, .55), (3100, .012, .41))
    pilot = FAR + .039
    race = ((127, .038, .44), (274, .033, .79), (571, .019, 1.),
            (832, .017, .68), (1581, .013, .57), (2297, .009, .28))
    for far, name, when in ((True, 'Far hooks', FAR), (False, 'Near hooks', NEAR)):
        hooks = empty()
        # The second ram waits for the pilot. Its shorter throw is close
        # enough to hear the shoe drag as it takes the last clearance.
        a = 11.335 if far else pilot + .016
        travel = gate(a, .112 if far else .057, when-.045, when+.004)
        ram = field(((139, 12, .68), (242, 31, 1), (450, 80, .54), (1325, 310, .34)))
        hooks += pan((.018 if far else .021) * travel * ram * (.77+.32*drift(12)),
                     -.17 if far else .23)
        friction(hooks, when-.159, .152, .011 if far else .016, -.31 if far else -.17,
                 race, 531 if far else 288)
        burst(hooks, when, .62, -.17 if far else -.08, casting,
              .0028 if far else .0017, .954 if far else 1, .60, loaded=True)
        burst(hooks, when + (.009 if far else .0068), .34, .45, casting, .0027,
              1.058, .46, loaded=True)
        if far:
            mix(stems, name, hooks, (-8, -11, -6.25), (-.2, -.2, -.46),
                (1200, 880, 1740), seat_return=.49)
            flag = empty()
            burst(flag, pilot, .115, .28, pawl, .0008, .97, .38)
            mix(stems, 'Pilot flag', flag, (-8, -11, -1.25), (0, 0, .07))
        else:
            burst(hooks, when+.021, .208, .23, pawl, .00081, 1.05, .49)
            mix(stems, name, hooks, (-8, -11, -1.25), (0, 0, .04))


def render():
    global rng
    rng = np.random.default_rng(20039007)
    stems = {}
    for source in (services, drive, accessories, captures):
        source(stems)
    # First half second holds the sea-to-vacuum cut. Only the almost
    # immeasurable hum under the quantization floor is present here.
    fades = smooth(T / .4) * smooth((T[-1] - T) / .6)
    up = smooth((T - .5) / .36)
    for key, data in stems.items():
        floor = gain(-58) if key in BED else 0.
        data *= (fades * (floor + (1 - floor) * up))[:, None]
    # Check the actual contact peaks after filtering and perspective.
    # A long path must never push a blow into the next picture frame.
    for name, frame in (('Holding brakes', 265), ('Far hooks', 286), ('Near hooks', 294)):
        loudest = np.argmax(np.max(np.abs(stems[name]), axis=1))
        assert 1 + loudest // SPF == frame, name
    assert not any(s[:12*SPF].any() for key, s in stems.items() if key not in BED)
    x = sum(stems.values())
    normalization = gain(-4.7) / np.max(np.abs(x))
    for data in stems.values():
        data *= normalization
    # Non-subtractive triangular dither at the last conversion only.
    dither = np.diff(rng.random((N+1, 2)), axis=0)
    dither *= (.59 + .41*fades)[:, None]
    pcm = np.rint(x * (32768 * normalization) + dither)
    pcm[[0,-1]] = 0
    assert np.isfinite(pcm).all() and np.max(np.abs(pcm)) < 32768 * gain(-3)
    return pcm.astype('<i2'), stems


def save_audio(pcm):
    """Verify channel layout and every decoded sample before replacing the take."""
    path = OUT / 'ambience.wav'
    tmp = path.with_suffix('.wav.part')
    assert pcm.shape == (N, 2) and pcm.dtype == np.dtype('<i2')
    with wave.open(str(tmp), 'wb') as w:
        w.setparams((2, 2, SR, 0, 'NONE', 'not compressed'))
        w.writeframes(pcm.tobytes())
    with wave.open(str(tmp), 'rb') as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (2, 2, SR, N)
        data = np.frombuffer(w.readframes(N), dtype='<i2').reshape(N, 2)
        assert np.array_equal(pcm, data)
    assert -0.2 < corr(data) < 0.9
    assert np.max(np.abs(data[:12*SPF].astype(int))) <= 1
    os.replace(tmp, path)
    return data / 32768.


def dbfs(linear):
    if linear == 0:
        return '—'
    return f'{20*np.log10(linear):.2f}'


def corr(audio):
    return np.corrcoef(audio.T)[0, 1]


def bands(y):
    """Both channels, rectangular whole-interval DFT and Parseval weights."""
    f = np.fft.rfftfreq(len(y), 1 / SR)
    p = (np.abs(np.fft.rfft(y, axis=0))**2).sum(axis=1)
    p[1:-1] *= 2     # all measurement windows have an even sample count
    assert np.isclose(p.sum() / len(y), np.sum(y*y))
    return 100 * np.array([p[f < 200].sum(), p[(f >= 200) & (f <= 2000)].sum(),
                           p[f > 2000].sum()]) / p.sum()


def write_notes(y, stems):
    """Meter the decoded WAV. Individual layers use the post-fader floats."""
    def peak(x):
        return np.abs(x).max()

    def row(label, sound):
        lo, mid, hi = bands(sound)
        return (f'| {label} | {dbfs(peak(sound))} | {dbfs(rms(sound))} | {corr(sound):+.4f} '
                f'| {lo:.3f}% | {mid:.3f}% | {hi:.3f}% |')

    parts = np.split(y, CUTS)
    partial = {k: np.split(track, CUTS) for k, track in stems.items()}
    bed = sum(stems[k] for k in BED)
    floors = [rms(x) for x in np.split(bed, CUTS)]
    head = [max(rms(s[k]) for s in partial.values()) for k in range(3)]
    delta = [20*np.log10(h/f) for h, f in zip(head, floors)]
    mono_loss = 20 * np.log10(rms(y.mean(axis=1)) / rms(y))
    sha = hashlib.sha256((OUT / 'ambience.wav').read_bytes()).hexdigest()
    heading = '## Measurements from the render'
    lines = [
        heading, '',
        f'`ambience.wav` · {len(y)/SR:.3f} s · {SR:,} Hz · stereo · 16-bit signed PCM · '
        f'{len(y):,} sample frames ({y.size:,} individual samples).',
        '',
        'These values come from decoding the WAV. Peak is the largest absolute sample in either channel. '
        'RMS averages squared samples across both channels before taking the square root. '
        'The reference for 0 dBFS is 32,768 counts. Energy uses the sum of both power spectra, '
        'with both boundary frequencies in the middle band.', '',
        '| Interval | Peak dBFS | RMS dBFS | L/R correlation | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz |',
        '|---|---:|---:|---:|---:|---:|---:|',
        row('Full scene', y),
        *[row(f'S{i+1}', part) for i, part in enumerate(parts)],
        '',
        f'Folding to mono as (L + R) / 2 changes the full-scene RMS by {mono_loss:+.2f} dB. '
        f'The first 24,000 sample frames measure {dbfs(rms(y[:24000]))} dBFS RMS '
        f'with a maximum absolute sample of {int(peak(y[:24000])*32768)} on the 16-bit scale. '
        'The floor fades up over the first 0.4 s. Audible contact eases in at 0.500 s. '
        'The mix fades out over the last 0.6 s. There is a final triangular dither before rounding.',
        '', '### One-second windows', '',
        '| Seconds | Peak dBFS | RMS dBFS |', '|---|---:|---:|']
    for i, part in enumerate(y.reshape(-1, SR, 2)):
        lines.append(f'| {i}–{i+1} | {dbfs(peak(part))} | {dbfs(rms(part))} |')

    lines.extend(['', '### Layer RMS in dBFS', '',
                  'These samples include perspective, fades and master gain before dither. '
                  'A dash means that the layer is inactive. A brief catch is averaged over the whole shot.',
                  '', '| Layer | S1 | S2 | S3 |', '|---|---:|---:|---:|'])
    for name, tracks in partial.items():
        lines.append('| ' + name + ' | ' + ' | '.join(dbfs(rms(x)) for x in tracks) + ' |')
    lines.extend(['| Combined bed | ' + ' | '.join(dbfs(x) for x in floors) + ' |',
                  '| Bed below strongest layer (dB) | ' + ' | '.join(f'{x:.2f}' for x in delta) + ' |',
                  '', '### Cut checks', '',
                  'The pickups crossfade over 50 ms centred on each cut. Each maximum below covers '
                  'all adjacent pairs within ±100 ms, measured separately in each channel.',
                  '', '| Cut | Max L counts | Max R counts | Largest / full scale | Step across cut L / R (counts) |',
                  '|---|---:|---:|---:|---:|'])
    for i in CUTS:
        steps = np.abs(np.diff(y[i-SR//10:i+SR//10+1], axis=0)) * 32768
        l, r = steps.max(axis=0).astype(int)
        u, v = steps[SR//10 - 1].astype(int)
        lines.append(f'| {i/SR:.3f} s | {l} | {r} | {max(l,r)/32768:.7f} | {u} / {v} |')
    lines.extend(['', '### Seat timing', '',
                  'Levels cover the first 200 ms from the start of each indicated frame, including other active layers. '
                  'Indices start at zero in the WAV.', '',
                  '| Action | Frame | Sample frame | Peak dBFS | RMS dBFS |',
                  '|---|---:|---:|---:|---:|'])
    for label, at in (('Brake', BRAKE), ('Far pair', FAR), ('Near pair', NEAR)):
        i = round(at*SR)
        q = y[i:i+SR//5]
        lines.append(f'| {label} | {1+i//SPF} | {i:,} | {dbfs(peak(q))} | {dbfs(rms(q))} |')
    # Check direction in the complete mix and in mono, including overlaps.
    lines.extend(['', '### Movement and decay', '',
                  'Positive L−R values mean the left channel is stronger. '
                  'The mono column uses (L + R) / 2. These windows include every layer.',
                  '', '| Cue | Seconds | Stereo RMS dBFS | L−R dB | Mono RMS dBFS |',
                  '|---|---|---:|---:|---:|'])
    for label, a, b in (('First slide', 7., 7.5), ('Second slide', 9., 9.5),
                        ('Cushion', 10., 11.), ('Brake', BRAKE, BRAKE+.1),
                        ('Far catch', FAR, FAR+.1),
                        ('Near catch', NEAR, NEAR+.1), ('Seat decay', 12.5, 13.),
                        ('Hold before fade', 13., 13.4)):
        z = y[round(a*SR):round(b*SR)]
        balance = 20*np.log10(rms(z[:,0])/rms(z[:,1]))
        lines.append(f'| {label} | {a:.3f}–{b:.3f} | {dbfs(rms(z))} | '
                     f'{balance:+.2f} | {dbfs(rms(z.mean(axis=1)))} |')
    lines.extend(['', f'WAV SHA-256 `{sha}`', ''])
    target = OUT / 'SOUNDNOTES.md'
    intro = target.read_text().split(heading)[0].rstrip() if target.exists() else '# On the frame'
    tmp = target.with_suffix('.md.part')
    tmp.write_text(intro + '\n\n' + '\n'.join(lines))
    os.replace(tmp, target)


if __name__ == '__main__':
    pcm, stems = render()
    y = save_audio(pcm)
    write_notes(y, stems)
    print('Saved', OUT / 'ambience.wav', 'and', OUT / 'SOUNDNOTES.md')
    print('Peak, RMS, correlation', dbfs(np.max(np.abs(y))), dbfs(rms(y)), round(corr(y), 4))
