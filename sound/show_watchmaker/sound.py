"""The watch left running. Run with Blender's standalone Python and numpy.
All times in seconds except the modal decay and small delay parameters (ms).
No samples, plugins, scene access or audio device needed.
"""
from pathlib import Path
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 48000
SHOT = 5 * RATE
N = SHOT * 3
PAD = RATE // 2
LEN = N + PAD * 2
T = np.arange(-PAD, N + PAD) / RATE
TAU = np.pi * 2
CUT = .048
RNG = np.random.default_rng(3171964)
U = RNG.uniform


def rms(x):
    return np.sqrt(np.mean(x * x))


def db(value):
    return 20 * np.log10(np.maximum(value, 1e-12))


def gain(d):
    return 10 ** (np.asarray(d) / 20)


def unit(x):
    return x / max(1e-10, rms(x))


def rise(x):
    return .5 - .5 * np.cos(np.pi * np.clip(x, 0, 1))


def lobe(centre, width):
    return np.exp(-.5 * ((T - centre) / width) ** 2)


def drift(interval):
    # Cosine interpolation between irregularly spaced control points.
    t = np.cumsum(U(.62, 1.38, int(35 / interval) + 10)) * interval
    t -= t[0] + 1
    x = np.interp(T, t, np.arange(t.size))
    i = np.floor(x).astype(int)
    v = U(-1, 1, t.size + 1)
    return v[i] + (v[i+1] - v[i]) * rise(x-i)


def noise(lo, hi, n=LEN, slope=2):
    """Soft skirt on both sides, two independent quadratures."""
    f = np.fft.rfftfreq(n, 1/RATE)
    mag = 1 / np.sqrt((1 + (f/hi)**(2*slope)) *
                      (1 + (lo/np.maximum(.1, f))**(2*slope)))
    z = RNG.normal(size=f.size) + 1j * RNG.normal(size=f.size)
    z[0] = 0
    return unit(np.fft.irfft(z * mag, n))


def blank(stereo=False):
    return np.zeros((LEN, 2) if stereo else LEN)


def put(out, when, pulse):
    a = PAD + round(when * RATE)
    b = min(a + len(pulse), LEN)
    if b > max(a, 0):
        out[max(a, 0):b] += pulse[max(-a, 0):b-a]


def pan(x, side):
    """Equal energy placement, including arrival time at the two ears."""
    side = np.clip(side, -.94, .94)
    y = blank(True)
    for c, rel in enumerate((-side, side)):
        if np.ndim(rel):
            idx = np.arange(LEN)
            ch = np.interp(idx + 12 * rel, idx, x)
        else:
            ch = np.roll(x, -round(12 * rel))
        y[:, c] = np.sqrt(1 + rel) * ch
    return y


def perspectives(a, b, c):
    return (a + (b-a) * rise((T-5)/CUT + .5)
            + (c-b) * rise((T-10)/CUT + .5))


def space(x):
    """Early wall bounces and a short, progressively darker diffuse return.
    A different pair of paths for each source. One half second of pre-roll.
    """
    n = round(RATE * .45)
    t = np.arange(n) / RATE
    X = np.fft.rfft(x.mean(axis=1))
    y = blank(True)
    early = U(.004, .009) + np.array([0, .0046, .0114, .016, .025, .033])
    early += U(-.0016, .0016, len(early))
    for c in range(2):
        h = (noise(170, 2800, n)*np.exp(-t/.039)
             + .45*noise(90, 900, n)*np.exp(-t/.067))
        h = unit(h * rise((t-.012)/.025)) / np.sqrt(n)
        for dt, k in zip(early, [.81, .65, .52, .40, .27, .2]):
            i = round((dt + U(-.00032, .00032))*RATE)
            h[i] += k * U(.6, 1.25)
        H = np.fft.rfft(h, LEN)
        y[:, c] = np.fft.irfft(X * H, LEN)
    return unit(y)


def lowpass(n, fc):
    # Causal third order Butterworth via bilinear transform.
    s = 1j * np.tan(np.pi * np.fft.rfftfreq(n)) / np.tan(np.pi*fc/RATE)
    return 1 / ((1+s) * (1+s+s*s))


def low_cut(n):
    # Remove the subsonic pressure bias of repeated, asymmetric impacts.
    s = 1j*np.tan(np.pi*np.fft.rfftfreq(n)) / np.tan(np.pi*31/RATE)
    return s*s / (1 + np.sqrt(2)*s + s*s)


tracks = {}


def layer(label, source, levels, cutoff, wet, loc=None, contour=1.0):
    """Calibrate direct and reflected paths together, then ride perspective.
    'None' for a level keeps the previous trim on a naturally vanishing sound.
    """
    if loc is not None:
        source = pan(source, loc)
    source = unit(source)
    ret = space(source)
    out = blank(True)
    margin = RATE // 8
    n = SHOT + 2*margin
    hp = low_cut(n)
    for j, (level, fc, w) in enumerate(zip(levels, cutoff, wet)):
        start = PAD + j*SHOT - margin
        sl = slice(start, start+n)
        dry = source[sl]
        mixed = dry + w * ret[sl]
        s = np.fft.rfft(mixed, axis=0)
        path = np.fft.irfft(s * (hp * lowpass(n, fc))[:, None], axis=0)
        if level is not None:
            trim = gain(level) / rms(path[margin:-margin])
        a = T[sl] - j*5
        weight = rise(a/CUT+.5) * rise((5-a)/CUT+.5)
        out[sl] += path * (trim * weight)[:, None]
    if np.ndim(contour):
        out *= contour[:, None]
    tracks[label] = out[PAD:PAD+N].copy()


def contact(out, when, level, modes, *, tune=1, grit=.4, colour=(900, 5200),
            grain_ms=1.8, attack=.085, stretch=1):
    """A contact excites inharmonic modes and a very short filtered noise burst.
    Each (Hz, decay in ms, strength) varies a little with point of impact.
    """
    n = int(.001*RATE * 6 * max(grain_ms, max(m[1] for m in modes) * stretch))
    t = np.arange(n, dtype=float) / RATE
    x = np.zeros(n)
    for f, decay, amp in modes:
        rate = f * tune * U(.995, 1.005)
        phase = U(-1, 1)
        x += (np.sin(TAU*rate*t + phase) * amp * U(.78, 1.16)
              * np.exp(-t*1000 / (decay * stretch * U(.86, 1.12))))
    if grit:
        m = min(n, round(.006 * grain_ms * RATE))
        x[:m] += (grit * noise(*colour, m) * np.exp(-1000*t[:m]/grain_ms))
    # Finite contact pressure rounds the very first crest.
    x = 1.27*np.tanh(x/1.27) * rise(t*1000/attack)
    x[-35:] *= rise(np.linspace(1, 0, 35))
    put(out, when, x * level)


def beat_times(step, phase, error, jitter):
    # Beat error alternately borrows and returns a fraction of a second.
    # Individual long-term rates are stable, as in a regulated movement.
    for k in range(-5, int(16/step)+1):
        t = phase + step*k + (k%2)*error + U(-jitter, jitter)
        if -.47 < t < 15.45:
            yield t, k % 2, gain(U(-2.2, 1.9))


def wall():
    cases = blank(True)
    # Step, phase, beat error, location, strength, pitch of the return,
    # then the modes of each escapement and of its own clock case.
    for step, phase, err, loc, level, down, metal, wood in [
        (1.0001, .385, .008, -.61, 1,   .87, (598,1245,2193,2987), (139,263,433,958)),
        (.7134, .545, -.006,  .36, .67, .93, (836,1370,3025,4214), (227,352,711,1464)),
        (.4981, .136, .003,  -.23, .41, .98, (1291,2196,3280,5509), (346,523,1013,2377)),
        (.8646, .477, -.009, -.83, .49, .81, (417,819,1713,3675), (176,293,598,1063)),
        (.4035, .241, .006,   .69, .32, .96, (958,1957,3310,4968), (307,627,730,1533)),
        (.9956, .870, -.004,  .05, .42, .89, (709,1642,3240,4428), (202,310,740,1210)),
    ]:
        x = blank()
        pallet = list(zip(metal, (7, 4, 3.1, 1.8), (.42, .56, .38, .15)))
        cabinet = list(zip(wood, (19, 24, 14, 6), (.38, .26, .32, .51)))
        for t, odd, v in beat_times(step, phase, err, .0017):
            a = level * v * (.82 if odd else 1)
            contact(x, t, a, pallet, tune=down if odd else 1, grit=.68, grain_ms=2.4,
                    colour=(metal[0], metal[3]*1.32))
            # A second, lower sound as the case takes up the impulse.
            contact(x, t+.007*step+.003*odd+U(-.001, .001), a*.88, cabinet,
                    grain_ms=4.1, colour=(wood[0], 1.7*wood[3]), attack=.3,
                    stretch=.54+.7*step)
            if odd or U() < .35:
                contact(x, t+U(.026, .041), a*U(.1, .29),
                        [(wood[3], 6, .27), (metal[2], 3, .5)])
        cases += pan(x, loc)
    # The door jamb loses its shadow over the clock wall as we ease in.
    doorway = 1-rise((T-.15)/3.45)
    shadow = np.fft.irfft(np.fft.rfft(cases, axis=0) *
                           lowpass(LEN, 2860)[:, None], axis=0)
    cases += (.32 * doorway)[:, None] * (shadow - cases)
    cases += (.25 * doorway)[:, None] * (cases.mean(axis=1, keepdims=True) - cases)
    layer('Wall clocks', cases, (0, -7, -15), (5500, 3070, 1600), (.69, .96, 1.24),
          contour=gain(-1.4*doorway))


def bench():
    dome = blank()
    for t, odd, a in beat_times(.3989, .076, .0045, .0008):
        contact(dome, t, a, [(897, 6, .41), (1801, 4, .5), (2795, 2.7, .44)],
                tune=.94 if odd else 1.08, grit=.63)
        contact(dome, t+.011+.002*odd, a*.89, [(237, 20, .31), (416, 17, .27), (687, 9, .34),
                (1260, 13, .29), (2144, 16, .16), (3795, 7, .12)],
                colour=(430, 3200), grain_ms=3)
    layer('Under glass', dome, (-16, -2.8, -16), (2200, 3610, 1860), (.74, .32, .83),
          perspectives(-.19, -.48-.065*np.tanh(T-7.5), -.74),
          gain(-1.65*np.tanh(T-8)*lobe(7.5, 2.4)))
    wrist = blank()
    for t, odd, a in beat_times(.19995, .108, .001, .00046):
        contact(wrist, t, a, [(2243, 3.8, .54), (4260, 2.7, .47), (6310, 1.7, .49)],
                tune=1 if odd else 1.11, grit=.72, colour=(1700, 8700))
        contact(wrist, t+U(.0088, .0112), a*.61, [(1493, 6, .32), (3912, 3.8, .71)])
    layer('Wristwatch', wrist, (-25, -9.2, -21), (2800, 5940, 2600), (.88, .35, .87),
          perspectives(.15, .44-.06*np.tanh(T-7.5), .68),
          gain(perspectives(0, -3.1+4.3*lobe(7.04, .96), 0)))


def perrin():
    lever, escape, case = blank(), blank(), blank()
    for t, odd, a in beat_times(.25, 3/24, .0011, .00028):
        # 2 Hz balance, a tooth at each crossing. Lift occupies about 15 ms.
        lift = .0146 + .00125*odd + U(-.00042, .00042)
        p = .941 if odd else 1.04
        contact(lever, t, a, [(1264, 5, .36), (2324, 3, .53), (4278, 3, .47),
                (6825, 1.7, .27)], tune=p, grit=.65, colour=(1430, 8400),
                grain_ms=1.87, stretch=1.28, attack=.14)
        contact(lever, t+.0025, a*.38, [(1815, 4, .54), (3613, 2, .43)],
                tune=p, grit=.68, grain_ms=1.45)
        m = round(lift * RATE)
        sweep = np.sin(np.linspace(0, np.pi, m)) ** 2
        put(escape, t+.001, noise(880, 5410, m) * sweep * a * .263)
        lock = t + lift
        k = a * (.88 if odd else 1.08)
        contact(escape, lock, k, [(1043, 7, .31), (1782, 5, .52), (3190, 3.9, .53),
                (4944, 3, .32), (7430, 1.9, .24)], tune=1.06 if odd else .99,
                grit=.71, colour=(1140, 8380), grain_ms=2.6, stretch=1.28, attack=.15)
        contact(escape, lock+U(.0015, .0025), k*.38,
                [(2870, 2.6, .42), (5313, 1.6, .51)], grain_ms=1.25)
        # Plate and rim ring at the same pitches on both strokes.
        for onset, force in [(t, .52*a), (lock, k)]:
            contact(case, onset+.00035, force, [(383, 21, .26), (730, 16, .44),
                    (1127, 18, .32), (2052, 11, .22), (3410, 14, .13)],
                    colour=(350, 2400), grit=.32, grain_ms=7.4, attack=.25)
        contact(case, lock+.003, k*.66, [(153, 22, .27), (262, 15, .43),
                (526, 15, .38)], grain_ms=10, grit=.36, colour=(180, 920), attack=.72)
    drift_left = -.10+.10*np.tanh((T-7)/1.7)
    focus = gain(1.9*np.tanh(T-7.6) * lobe(7.5, 2.7))
    layer('Perrin · fork', lever, (-32, -7.5, -3.3), (2500, 6420, 10400), (.9, .33, .13),
          perspectives(.04, drift_left-.04, -.062), focus)
    layer('Perrin · train and lock', escape, (-30, -5.6, 0), (2500, 6640, 9800),
          (.91, .37, .15), perspectives(.06, drift_left+.04, .066), focus)
    layer('Perrin · plate and case', case, (-29, -5.8, -.65), (2100, 4100, 6900),
          (.92, .42, .22), perspectives(.05, drift_left, .005), focus)


def run_off():
    """An occasional large bead falls into water collected in the zinc fold.
    A short upward pitch bend, two damped sheet modes and tiny satellites.
    """
    x = blank()
    rand = np.random.default_rng(317).uniform
    t = np.arange(round(.063*RATE))/RATE
    for at in (.906, 1.617, 3.714, 4.562, 6.27, 7.86, 8.934, 11.683, 13.01, 14.03):
        level = gain(rand(-2.9, 2.9))
        for dt, size in [(0,1), (rand(.024,.052),.35), (rand(.073,.165),.19)]:
            f = rand(810, 1320)/size**.42
            tau = rand(.0032, .0061)*size**.36
            phase = TAU*f*(t-.00065*(1-np.exp(-t/.004)))
            small = np.sin(phase)*np.exp(-t/tau)*rise(t/.00049)
            sheet = (.63*np.sin(TAU*413*t+.4)*np.exp(-t/.0087) +
                     .39*np.sin(TAU*1768*t)*np.exp(-t/.004))*rise(t/.00013)
            put(x, at+dt, (small+sheet)*level*size*rise((.063-t)/.012))
    return pan(x, .64)


def zinc():
    # Many small rain impacts and a few heavier ones draining off the frame.
    # Shared modes in the sill, different strike points and amounts of water.
    rain = blank(True)
    for side in [.075, .46, .83]:
        stream = blank()
        for rate, strength in [(30, .19), (5, .51), (1.25, 1)]:
            t = -.44
            while t < 15.4:
                t += RNG.exponential(1/rate)
                on = U(-.12, .12)
                v = strength * gain(U(-3, 2.8))
                contact(stream, t, v,
                        [(448, 9, .20), (863, 5.6, .32), (1523, 3.7, .28),
                         (2487, 4.1, .22), (3833, 2.1, .13)],
                        tune=1 + on, grit=.92, grain_ms=U(.85, 3.1),
                        colour=(620, U(2800, 8700)), stretch=U(.57, 1.27))
                if strength == 1:
                    contact(stream, t+U(.019, .072), v*.32,
                            [(1050, 4, .37), (2200, 4, .21)], grit=.7)
        rain += pan(unit(stream) * (.87 + .21*side), side)
    rain = unit(rain)
    wash = blank(True)
    for loc, k in [(-.39, .49), (.29, .95), (.83, .87)]:
        wash += k*pan(noise(320, 1520)+.54*noise(1110, 5800), loc)
    rain = rain * (1+.17*drift(.63))[:, None] + 1.14*unit(wash) + 8.7*run_off()
    layer('Rain on zinc', rain, (-3.4, -8.5, -16.5), (4260, 3180, 1780),
          (.51, .68, .9), contour=gain(1.75*drift(1.5)))


def street():
    air = blank(True)
    for p, v in [(-.53, .58), (.19, .8), (.81, .9)]:
        air += pan(noise(61, 213)+.51*noise(156, 493), p) * v
    gust = .7 + .4*lobe(1.62, .77) + .31*lobe(4.6, 1.2) + .23*drift(.9)
    layer('Street air', air, (-8.4, -12.8, -17), (880, 660, 480),
          (.54, .75, .9), contour=gust)

    # Two narrow tyres cross the same irregular joints about 1.05 m apart.
    # The ratchet slows as the bicycle coasts by the window.
    pass_at = 2.62
    t = T - pass_at
    tyre = blank()
    a = -.21
    while a < 6.5:
        a += U(.036, .061)
        bump = U(.37, 1)
        for d in [0, .238]:
            contact(tyre, a + d, bump, [(102, 21, .37), (262, 11, .28),
                    (483, 7, .16)], grit=.81, colour=(134, 1250), grain_ms=8,
                    tune=U(.91, 1.09), attack=1.2)
    for edge in [1.91, 3.17]:
        for d in [0, .238]:
            contact(tyre, edge + d, U(1.9, 2.4), [(92, 32, .39), (183, 14, .34),
                    (366, 9, .18)], colour=(95, 730), grain_ms=13, attack=2.2)
    ratchet = blank()
    a = 1.49
    while a < 3.98:
        a += U(.0265, .028) + (a-1.5)*.0011
        contact(ratchet, a, U(.6, 1.02), [(1170, 4.5, .43), (2673, 2.8, .33)],
                colour=(930, 4130), grain_ms=2.1)
    # Two little fans of spray at the same low spot between the stones.
    spray = 1 + 1.29*lobe(2.42, .075) + .94*lobe(2.658, .069)
    water = (.84*noise(260, 1960)+.42*spray*noise(1150, 3930)) * (1+.31*drift(.056))
    tyre = unit(tyre) + unit(ratchet) * .16 + 1.24*water
    # Propagation delay relative to the closest approach at 4.4 m/s.
    distance = np.hypot(6, 4.4*t)
    tyre = np.interp(T-(distance-6)/343, T, tyre)
    tyre *= (1/(1+(t/.91)**2) * rise((6.88-T)/1.95))
    layer('Bicycle on wet stone', tyre, (-7.2, None, None), (2440, 1250, 810),
          (.58, .84, .95), .415+.399*np.tanh(t*1.23),
          perspectives(1, .54, .23)*rise((7.5-T)/.1))


def inside():
    bed = blank(True)
    for j in range(2):
        bed[:, j] = (noise(85, 335) + .56*noise(298, 1100) + .26*noise(750, 3350))
    layer('Room tone', bed, (-24, -24, -24), (4300, 3900, 3200), (.28, .28, .28),
          contour=gain(1.1*drift(1.6)))

    cloth = (.58*noise(250, 970) + noise(840, 3200) + .23*noise(2310, 6000))
    cloth *= (.29+.65*lobe(1.35, .43)+.85*lobe(4.36, .52)
              + .46*lobe(7.6, .57)+.32*lobe(11.31, .63)+.23*lobe(14.2, .54))
    cloth *= gain(2.2*drift(.067)+1.2*drift(.36))
    layer('Lace and draught', cloth, (-13, -19, -27), (4900, 3250, 1600),
          (.46, .77, .92), perspectives(.65, .78, .86))

    mains = TAU * np.cumsum(50 + .048*drift(1.26)) / RATE
    sway = np.sin(TAU*(.49*T+.02*drift(.91)))
    wire = (.19*np.sin(mains) + np.sin(2*mains+.051*sway)
            + .23*np.sin(2*mains+.41*TAU*T+.7) + .15*np.sin(3*mains-.59)
            + .29*np.sin(4*mains+.8) + .1*np.sin(6*mains-.27)
            + .06*np.sin(8*mains+.2) + .084*noise(159, 730))
    layer('Pendant hum', wire, (-19.7, -13.6, -25), (550, 1220, 410), (.72, .29, .79),
          perspectives(.05, -.085, -.28) + .059*sway, gain(.6*sway+.8*drift(.76)))


def trim_impulses(mix):
    """Stereo-linked look-ahead rides, transparent between high peaks.

    Find the few half-millisecond blocks needing attenuation. The maximum
    of overlapping smooth ramps keeps the crest inside the ceiling and
    avoids both clipping and a hard change of gain on a single sample.
    """
    block = RATE // 2000
    peaks = np.max(np.abs(mix.reshape(-1, block*2)), axis=1)
    overs = db(peaks) + 4.25
    reduction = np.zeros(len(mix))
    attack, hold, release = 116, block, 436
    window = np.r_[rise(np.arange(attack)/attack), np.ones(hold),
                   rise(1-np.arange(release)/release)]
    for i in np.flatnonzero(overs > -1.5):
        d = overs[i] if overs[i]>1.5 else (overs[i]+1.5)**2/6
        a = i*block - attack
        first, last = max(0, a), min(len(mix), a+len(window))
        z = reduction[first:last]
        np.maximum(z, window[first-a:last-a]*d, out=z)
    return gain(-reduction)


def make_mix():
    wall()
    bench()
    perrin()
    zinc()
    street()
    inside()
    t = np.arange(N)/RATE
    fade = rise(t/.4)*rise(((N-1)/RATE-t)/.6)
    for part in tracks.values():
        part *= fade[:, None]
    mix = sum(tracks.values())
    scale = gain(-26.5)/rms(mix)
    fader = (scale * trim_impulses(mix*scale))[:, None]
    for part in tracks.values():
        part *= fader
    mix *= fader
    dither = (U(-.5,.5,mix.shape) + U(-.5,.5,mix.shape))*fade[:, None]
    code = np.rint(mix*32768 + dither)
    assert np.max(np.abs(code)) < 32768 * gain(-3)
    return code.astype('<i2')


def write_audio(code):
    target = HERE/'ambience.wav'
    draft = target.with_suffix('.partial')
    with wave.open(str(draft), 'wb') as f:
        f.setparams((2, 2, RATE, N, 'NONE', 'not compressed'))
        f.writeframes(code.tobytes())
    with wave.open(str(draft), 'rb') as f:
        assert f.getparams()[:4] == (2, 2, RATE, N)
        data = np.frombuffer(f.readframes(N), dtype='<i2').reshape(-1,2)
        assert np.array_equal(data, code)
    audio = data.astype('float64')/32768
    assert not np.any(audio[[0, -1]])
    assert abs(audio.mean(axis=0)).max() < 1.e-4
    assert all(-.2 < corr(a) < .9 for a in [audio, *np.split(audio, 3)])
    tp = intersample(audio)
    assert tp < -3
    draft.replace(target)
    return audio, tp


def level(x):
    return f'{db(rms(x)):.2f}' if np.any(x) else '—'


def peak(x):
    return f'{db(np.max(np.abs(x))):.2f}'


def corr(x):
    return np.corrcoef(x.T)[0, 1]


def balance(x):
    """Sum both channels' one-sided DFT energies with Parseval weights."""
    spec = np.abs(np.fft.rfft(x, axis=0))**2
    spec[1:-1] *= 2
    power = np.sum(spec, axis=1)
    f = np.fft.rfftfreq(len(x), 1/RATE)
    bands = [power[f<200], power[(f>=200) & (f<=2000)], power[f>2000]]
    return [100 * np.sum(b)/np.sum(power) for b in bands]


def intersample(x):
    top = 0.0
    for y in x.T:
        s = np.fft.rfft(y)
        s[-1] *= .5
        top = max(top, np.max(np.abs(4*np.fft.irfft(s, 4*len(y)))))
    return db(top)


def report(audio, tp):
    """All delivery statistics except the stem levels come from PCM readback."""
    shots = np.split(audio, 3)
    mixes = [('Whole film', audio)] + [(f'S{i+1}', a) for i,a in enumerate(shots)]
    mark = '## Measurements'
    notes = HERE/'SOUNDNOTES.md'
    head = notes.read_text(encoding='utf-8').split(mark)[0].rstrip() if notes.exists() else ''
    text = [head, '', mark, '',
            f'`ambience.wav` runs **{len(audio)/RATE:.3f} s** at {RATE:,} Hz. '
            f'It contains **{len(audio):,} stereo frames** '
            f'({audio.size:,} individual signed 16-bit PCM samples).',
            '',
            'Peak is the highest absolute sample across either channel. RMS uses both channels '
            'with 1.0 equal to 32,768 counts. The energy shares use both channels of the '
            'one-sided Fourier spectrum. The middle band includes 200 and 2,000 Hz. '
            'Correlation is Pearson’s r between left and right.',
            '',
            '| Interval | Peak dBFS | RMS dBFS | <200 Hz | 200 Hz–2 kHz | >2 kHz | L/R r |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for label, a in mixes:
        lo, mid, hi = balance(a)
        text.append(f'| {label} | {peak(a)} | {level(a)} | {lo:.2f}% | '
                    f'{mid:.2f}% | {hi:.2f}% | {corr(a):.4f} |')
    text += ['', f'The estimated peak after 4× sinc interpolation is **{tp:.2f} dBFS**. '
             f'The mono average (L + R) / 2 measures {level(audio.mean(axis=1))} dBFS RMS. '
             'The first and last frames are zero in both channels.',
             '', '### Levels by second', '',
             '| Seconds | Peak dBFS | RMS dBFS |', '| --- | ---: | ---: |']
    for sec, a in enumerate(np.split(audio, N//RATE)):
        text.append(f'| {sec}–{sec+1} | {peak(a)} | {level(a)} |')
    text += ['', '### Layer RMS in dBFS', '',
             'Each layer includes its reflections, perspective, master gain and fades. '
             'Values precede dither and 16-bit rounding. A dash means the bicycle has passed.',
             '', '| Layer | S1 | S2 | S3 |', '| --- | ---: | ---: | ---: |']
    gaps = []
    # Every 10 ms between the fades must contain room tone.
    bed = tracks['Room tone'][round(.4*RATE):-round(.6*RATE)]
    assert np.all(np.sum(bed.reshape(-1, 2*RATE//100)**2, axis=1)>0)
    for label, part in tracks.items():
        text.append('| ' + label + ' | ' + ' | '.join(level(a) for a in np.split(part, 3)) + ' |')
    for i in range(3):
        sl = slice(i*SHOT, (i+1)*SHOT)
        gap = db(max(rms(a[sl]) for a in tracks.values()) / rms(tracks['Room tone'][sl]))
        assert 20 < gap < 30
        gaps.append(f'{gap:.1f}')
    text += ['', 'The continuous room tone sits ' + ', '.join(gaps[:2]) + ' and ' + gaps[2] +
             ' dB below the strongest individual layer in S1, S2 and S3 respectively.',
             '', '### Edits', '',
             'These are absolute differences between adjacent samples **in the same channel**, '
             'taking the larger of left and right. Each search covers 100 ms on either side. '
             'Offsets refer to the later sample of the largest pair.',
             '', '| Cut | Max change (full scale) | PCM counts | Channel | Offset from cut | '
             'Change right at the edit |', '| --- | ---: | ---: | --- | ---: | ---: |']
    for sec in [5, 10]:
        j, n = sec*RATE, RATE//10
        delta = np.abs(np.diff(audio[j-n:j+n+1], axis=0))
        t, c = np.unravel_index(np.argmax(delta), delta.shape)
        v = delta[t,c]
        offset = 1000*(t+1-n)/RATE
        right_at = np.max(np.abs(audio[j]-audio[j-1]))
        text.append(f'| {sec} s | {v:.7f} | {round(v*32768):,} | {"LR"[c]} | '
                    f'{offset:+.2f} ms | {right_at:.7f} |')
    temp = notes.with_suffix('.partial')
    temp.write_text('\n'.join(text)+'\n', encoding='utf-8')
    temp.replace(notes)
    print(f'Wrote {HERE / "ambience.wav"} and {notes}')
    for name, a in mixes:
        print(f'{name:12} peak {peak(a)} dBFS, RMS {level(a)} dBFS, L/R {corr(a):.4f}')


if __name__ == '__main__':
    report(*write_audio(make_mix()))
