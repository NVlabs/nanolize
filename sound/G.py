"""The Sun stands still | scene G | 615 frames, stereo at 48 kHz.

Run with Blender's standalone Python. All audio is made here. Negative
levels are in dB re full scale, measured as RMS across both channels.
The five figures in a row refer to shots S1 through S5 respectively.
"""
from pathlib import Path
import wave

import numpy as np

OUT = Path(__file__).resolve().parent
SR = 48_000
SPF = SR // 24
EDITS = np.cumsum([0, 196, 140, 84, 84, 111]) * SPF
N = int(EDITS[-1])
SHOTS = [slice(a, b) for a, b in zip(EDITS, EDITS[1:])]
T = np.arange(N, dtype=float) / SR
TAU = 2 * np.pi
CONVECTION = 395.  # estimated speed of eddies along the skin, m/s
HALF = round(0.024 * SR)
TWEEN = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 2 * HALF))
FADE_IN, FADE_OUT = round(.400*SR), round(.600*SR)
FADE = np.ones(N)
# Open a little earlier on the decaying sound from F. The first and
# last slopes of both fades approach zero.
ramp = np.sin(np.linspace(0, np.pi/2, FADE_IN))
onset = 1 - np.exp(-T[:FADE_IN] / .015)
FADE[:FADE_IN] = .20*onset**2 + .40*ramp*onset + .40*ramp**2
FADE[-FADE_OUT:] = np.sin(np.linspace(np.pi/2, 0, FADE_OUT)) ** 2
PADDED = 1_280_000
FREQ = np.fft.rfftfreq(PADDED, 1 / SR)


def amp(level):
    return np.power(10., np.asarray(level) / 20.)


def rms(x):
    return np.sqrt(np.mean(x * x))


def db(value):
    return f'{20*np.log10(value):.2f}' if value > 0 else '—'


def unit(x):
    return x / rms(x)


def cuts(values):
    """Crossfade weights over 48 ms. Adjacent shots share the same sound."""
    a = np.asarray(values, dtype=float)
    v = np.empty(N)
    for s, value in zip(SHOTS, a):
        v[s] = value
    for k, i in enumerate(EDITS[1:-1]):
        v[i-HALF:i+HALF] = a[k] + (a[k+1] - a[k]) * TWEEN
    return v


def arc(*knots):
    """Smooth passage through (time, value) pairs, held past each end."""
    x, y = np.array(knots).T
    u = np.interp(T, x, np.arange(len(x)))
    i = np.minimum(u.astype(int), len(x)-2)
    w = .5 - .5 * np.cos(np.pi * (u-i))
    return y[i] + w * (y[i+1] - y[i])


def wander(rng, seconds):
    """Bounded motion with irregular spacing. No repeated modulation cycles."""
    n = int(3 * (T[-1] / seconds + 2))
    ts = np.cumsum(rng.uniform(.43, 1.57, n) * seconds) - 2 * seconds
    val = rng.uniform(-1., 1., n)
    return arc(*zip(ts, val))


def pressure(rng, lo, hi, tilt=0., modes=(), n=N):
    """Aperiodic noise with soft skirts, tilt in dB/octave and optional
    mechanical modes (Hz, half width in Hz, relative amplitude).
    Extend the transform past the requested length and discard both ends.
    """
    length = PADDED if n == N else 2*n
    grid = FREQ if n == N else np.fft.rfftfreq(length, 1/SR)
    f = grid[1:]
    shape = 1 / np.sqrt((1 + (lo/f)**8) * (1 + (f/hi)**8))
    if tilt:
        shape *= (f/lo) ** (tilt/6.0206)
    if modes:
        response = np.zeros_like(f)
        for hz, width, strength in modes:
            response += strength / np.sqrt(1 + ((f-hz)/width)**2)
        shape *= response
    z = np.zeros(len(grid), dtype=complex)
    z[1:] = shape * (rng.standard_normal(len(f)) + 1j*rng.standard_normal(len(f)))
    start = (length-n)//2
    return unit(np.fft.irfft(z)[start:start+n].copy())


def field(rng, band, coherence, modes=(), n=N):
    """Direct pressure and two independent diffuse paths at the same spectrum."""
    direct = pressure(rng, *band, modes=modes, n=n)
    diff = np.stack([pressure(rng, *band, modes=modes, n=n) for _ in range(2)])
    c = cuts(coherence)[:n] if np.ndim(coherence) else coherence
    return np.sqrt(c)*direct + np.sqrt(1.-c)*diff


def place(x, levels, pan, spacing=0.):
    """Pan from -1 (left) to +1 (right). Optional narrow spaced pair,
    with the arrival offset in samples per unit of pan. The airframe
    conducts very low frequencies equally to both sides.
    """
    gain = cuts(amp(levels))
    p = cuts(pan) if isinstance(pan, tuple) else pan
    if spacing:
        t = T * SR
        dt = .5 * spacing * p
        x = np.stack([np.interp(t-dt, t, x[0]), np.interp(t+dt, t, x[1])])
    return x * gain * np.sqrt(np.stack([1-p, 1+p]))


def glazing():
    # Distant air at the cockpit. The long tube takes off the top.
    rng = np.random.default_rng(37601)
    body = field(rng, (64, 960, -3.1), .35, [(141, 82, .85), (437, 158, .5)])
    breath = field(rng, (530, 2350, -2.3), .08)
    tone = body + breath * (.28 + .06 * wander(rng, 1.44))
    return place(tone * amp(1.2 * wander(rng, 2.8)),
                 (-63.5, -62, -58.5, -59, -62.45), (.15, .25, -.18, -.25, -.16))


def drive():
    # The cam on the London interferometer alternately loads and releases
    # the motor. One shaft phase survives every perspective change.
    rng = np.random.default_rng(37602)
    load = arc((0, -.35), (3.7, 1), (7.92, -.8), (10.62, -.5),
               (14.52, .9), (18.67, -.93), (21.68, -.41), (25.1, 0))
    drift = -.115 * load + .085 * wander(rng, 1.05) + .043 * wander(rng, .09)
    free = arc((0, 0), (1, 1), (23.8, 1), (25, 0))
    drift -= np.average(drift, weights=free)
    phase = TAU * (103 * T + np.cumsum(drift * free) / SR)
    phase += free * (.023 * np.sin(.25*phase) + .027 * wander(rng, .024))
    # Four impulses per shaft revolution give the 103 Hz component.
    # Loading the bearings roughens the case and moves the phase of
    # the return through the feet of the instrument rack.
    shaft = .25*phase
    motor = np.sqrt(2) * np.sin(phase)
    rack = cuts((.23, .19, .26, .16, .22))
    motor += rack * np.sin(phase + 1.18 + .75*load + .29*wander(rng, .68))
    motor *= 1 + .064*np.cos(shaft + .29) + .024*np.cos(2*shaft - .47)
    # A little brush chatter travels through the nearer metalwork. Lose
    # the higher orders as the last view steadies on the starboard mount.
    settle = arc((21.15, 0), (22.74, .22), (24.96, 1))
    buzz = np.zeros(N)
    for h, level in [(2, .27), (3, .162), (4, .084), (6, .052), (12, .018)]:
        strength = level * (1 + .27*wander(rng, .64) + .13*wander(rng, .049))
        strength *= 1 + .22*load - (.24 if h < 4 else .53)*settle
        buzz += strength * np.sin(h*phase + rng.uniform(0., TAU) + .28*load)
    motor += cuts((.87, .74, 1.21, .85, 1.28)) * buzz
    case = field(rng, (88, 515, -1), .44,
                 [(108, 6.5, .76), (195, 13, 1), (284, 17, .65), (362, 14, .45)])
    brush = field(rng, (261, 1320, -1.5), .2,
                  [(386, 36, .75), (681, 63, .38), (1217, 31, .24)])
    case *= amp(1.6*load + 1.7*wander(rng, .2) - 3.2*settle)
    brush *= amp(2.4*load + 2.*wander(rng, .074) - 4.*settle)
    brush *= 1 + .30*np.sin(phase) + .17*np.cos(shaft + .31)
    motor = motor + cuts((.44, .38, .4, .33, .38))*case
    motor += cuts((.15, .12, .235, .125, .22))*brush
    motor *= amp(.51*load + .42*wander(rng, .98))
    # Start to uncover the instrument through the end of the trim.
    # As the mount changes, it is the brighter case and brush detail
    # that arrives. The shaft continues at nearly the same level.
    motor *= amp(arc((0, 1.9), (1.6, .27), (4.6, -1.3), (7.8, -.1),
                     (11.5, .66), (14.4, .05), (17.1, -.75), (19.31, -.38),
                     (20.96, 1.33), (21.82, 1.56), (23.54, 2.46), (25, 1.86)))
    bias = cuts((-.022, -.099, -.19, -.23, -.095))
    bias *= arc((22.15, 1), (24.92, 0))
    return place(motor, (-43.45, -44.35, -43.45, -43.6, -44.05), bias)


def afterring():
    # F supplies the impulse. Only free vibration of the camera mount and
    # pressure returning off the two cabin walls are left at the splice.
    rng = np.random.default_rng(37603)
    n = SR
    t = T[:n]
    tail = np.zeros((2, N))
    local = tail[:, :n]
    # Little groups of inharmonic modes. The stiff latch loses its top
    # end in a frame. The mass of the cradle takes several frames longer.
    for hz, decay, level in [(171, .146, .24), (291, .115, .22), (524, .094, .32),
                             (758, .081, .23), (1179, .066, .22), (1688, .052, .19),
                             (2353, .037, .19), (3297, .028, .16)]:
        for _ in range(3):
            freq = hz * rng.uniform(.943, 1.067)
            phase = TAU * freq * t + rng.uniform(0., TAU)
            lag = rng.uniform(-.00016, .00016)
            env = level * rng.uniform(.64, 1.) * np.exp(-t / (decay*rng.uniform(.86, 1.12)))
            local[0] += env * np.sin(phase)
            local[1] += env * np.sin(phase + TAU*freq*lag)
    # Diffuse return, with more absorption at the short wavelengths.
    for band, coherence, level, decay in [
            ((128, 695, -1), .39, .57, .120),
            ((537, 2120, -2), .21, .62, .083),
            ((1550, 4730, -3), .1, .54, .043)]:
        noise = field(rng, band, coherence, n=n)
        local += noise * (level * np.exp(-t / decay))
    local *= amp(-21.8) * np.minimum(1., (1.-t)*8)**2
    return tail


def edge():
    rng = np.random.default_rng(37604)
    # A broad shear layer with fine, independent flutter in its high band.
    lower = field(rng, (219, 1760, -3.4), (.2, .29, .31, .22, .22))
    fine = field(rng, (1250, 6630, -4.2), .145)
    motion = 1.0*wander(rng, .89) + .58*wander(rng, .255) + .32*wander(rng, .047)
    # S1 to S2 changes the focal length at the same range. Keep
    # the high frequencies close across that edit. S5 clears for H.
    roll = arc((0, -.2), (4.67, 1.5), (6.95, -.63), (7.91, .55), (8.38, .25),
               (9.41, 1.15), (11.67, -1.45),
               (13.76, -.22), (17.26, .43), (17.78, .30), (19.39, .95), (20.9, -.15),
               (21.37, .15), (23.48, -5.8), (25.13, -13.6))
    # The first view over the letters still carries some shelter
    # from the fin. The outer wing comes clear as the elevon loads.
    roll -= cuts((0, 0, 0, 1, 0)) * arc((17.48, 1.78), (18.83, 0))
    fine *= amp(cuts((-9.15, -8.98, -3.3, -5, -7)) + .6*roll +
                1.35*wander(rng, .41) + .83*wander(rng, .083))
    # Where the flow breaks at a joint the spectrum has a shallow hump.
    # Change the amount of this texture under the roll, never its pitch.
    seam = field(rng, (480, 3700, -1), (.09, .36, .26, .21, .18),
                 [(753, 132, .65), (1583, 162, .73), (2711, 428, .51)])
    seam *= amp(cuts((-12.47, -10.48, -9., -10., -13.)) + 1.1*roll +
                1.9*wander(rng, .65) + 1.3*wander(rng, .09))
    pan = cuts((-.12, -.31, -.27, -.05, -.22))
    pan += arc((0, 0), (7.9, -.037), (11.67, .087), (14, 0),
               (17.4, -.05), (20.92, .2), (21.26, 0), (25.2, .16))
    # The long lens picks out an outer joint, while most of the
    # pressure reaches us through the central wing box. The two
    # paths share the roll without sweeping the whole field sideways.
    distant = cuts((1, 1, 0, 0, 0))
    inboard = arc((0, .13), (2.16, .10), (5.97, -.06), (9.18, -.085),
                  (11.8, .015), (13.92, -.075))
    release = arc((0, -1.75), (1.98, -4.7), (4.87, 1.22), (7.14, -1.26),
                  (9.33, -.72), (11.74, -1.67), (13.94, -.6))
    pressure_pan = pan + distant*(inboard - pan)
    tip_pan = pan + distant*arc((0, .03), (5.78, -.081), (8.19, -.071),
                                (9.55, -.097), (11.75, -.012), (13.76, -.068))
    gain = (-41.95, -40.35, -43.6, -37.15, -40.25)
    # Packets of turbulent air pass from the forward joints to the
    # intake shoulders. Let the short, bright fluctuations arrive
    # first and the softened response follow over about eight metres.
    gust = .84*wander(rng, .16) + .92*wander(rng, .027) + .64*wander(rng, .006)
    lee = np.interp(T-8/CONVECTION, T, gust)
    # The upper skin shelters the listening point in the close view.
    # Return a little of the broad flow as we leave the bevel.
    cover = cuts((0, 0, 1, 0, 0))
    shade = cover*arc((14, -2.5), (15.38, -1.8), (16.53, -.9), (17.5, .55))
    lower *= amp(motion + roll + distant*(release - .35*roll) + .58*lee + shade)
    joints = (seam + fine)*amp(motion + roll + gust)
    return (place(lower, gain, pressure_pan, 10) +
            place(joints, gain, tip_pan, 10))


def flexure(excitation, modes):
    """Velocity of a damped plate under fluctuating pressure. Superpose
    the complex responses before returning to time, retaining phase.
    Each mode specifies frequency, half width and relative velocity.
    """
    f = FREQ
    response = np.zeros_like(f, dtype=complex)
    for hz, width, strength in modes:
        loss = 2j*width*f
        response += strength * loss / (hz**2 - f*f + loss)
    spectrum = np.fft.rfft(excitation, n=PADDED)
    return unit(np.fft.irfft(spectrum*response)[:, :N])


def skin():
    rng = np.random.default_rng(37605)
    shell = field(rng, (80, 750, -1.2), (.28, .31, .56, .3, .41),
                  [(155, 37, .58), (257, 31, 1), (413, 42, .55), (601, 62, .18)])
    # The x37.85, y5.07 cover in shared.py has its screws at r=.124 m.
    # Estimate 14 mm of supported seat inside the screws, leaving a
    # clamped disc of radius .110 m. Assume 395 m/s eddy convection.
    radius, thickness = .124 - .014, .00225
    speed = np.sqrt(72e9 / (12 * 2790 * (1 - .33**2)))
    base = 10.216 * speed * thickness / (TAU * radius**2)
    lag = 2*radius/CONVECTION
    eddies = amp(1.6*wander(rng, .105) + 1.1*wander(rng, .018) + .68*wander(rng, .0047))
    front = field(rng, (186, 4370, -1.1), (.62, .62, .82, .62, .62)) * eddies
    aft = field(rng, (186, 4470, -1.3), (.52, .52, .73, .52, .52)) * np.interp(T-lag, T, eddies)
    aft += .41 * np.stack([np.interp(T-lag, T, ch) for ch in front])
    centre = flexure(front + aft, [(base, 22, 1.)])
    bevel = flexure(front, [(2.05*base, 31, .88), (3.36*base, 42, .55),
                             (3.90*base, 34, .39), (5.98*base, 114, .22)])
    lip = flexure(aft, [(2.12*base, 28, .83), (3.46*base, 47, .61),
                         (3.91*base, 37, -.42), (8.2*base, 230, .21)])
    # In the close view the centre gives way to the two sides of the
    # bevel. Their balance changes without pitching the metal up or down.
    follow = arc((13.93, 0), (14.96, .73), (15.83, 1), (17.52, 0))
    seat = arc((13.94, -2.6), (14.88, 1.75), (15.86, -3.5), (17.34, -6.3), (18.38, 0))
    centre *= amp(cuts((-18, -13.5, .3, -13, -7.8)) + seat + .95*wander(rng, .56))
    motion = arc((13.87, -.55), (14.68, -.88), (15.64, .03), (16.44, .91), (17.64, 0))
    # Two short paths through the seat. Hear the forward bevel a
    # little left of the aft lip, even as the whole cover moves left.
    spread = np.array([[1.], [-1.]]) * .24 * follow
    rim = (np.sqrt((.5 - .46*motion)*(1 + spread))*bevel +
           np.sqrt((.5 + .46*motion)*(1 - spread))*lip)
    rim *= amp(cuts((-23.5, -17.2, -2.05, -19, -11.6)) + 1.08*wander(rng, .27) +
               arc((13.91, -1.2), (15.17, .22), (15.83, 3.25), (16.29, 1.35), (17.55, -1.8),
                   (18.15, 0)))
    # Over the plate, separate the direct vibration of its seat from
    # the quieter, more diffuse pressure in the rest of the wing.
    shell *= amp(1.4*wander(rng, .4) + .66*wander(rng, .066) +
                 cuts((0, 0, -3.7, 0, 0)))
    x = (shell + centre + rim) * amp(arc((0, -.75), (3, 1.8), (7.45, -1.2), (9.85, .5),
                                         (13, .28), (15.6, .6), (17.5, -.28), (19.55, .8),
                                         (21.05, .2), (21.71, -.22), (23.28, -4.8), (24.94, -8.6)))
    pan = cuts((-.02, -.25, .195, 0., -.29)) - .084*follow
    pan += arc((0, .09), (7.9, -.08), (13.9, 0), (16.94, -.12), (17.66, -.04),
               (20.85, .12), (21.1, 0), (24.78, .10))
    return place(x, (-49, -45.8, -41.25, -43.2, -41.6), pan, 16)


def engines():
    # Residual pressure of both starboard ducts heard through the spars.
    # Two slightly asynchronous rotors give a little beat inside the air.
    rng = np.random.default_rng(37606)
    bass = field(rng, (34, 136, -1.), .74, [(57, 25, 1), (83, 16, .50)])
    duct = field(rng, (89, 720, -3.), (.28, .21, .54, .31, .4),
                 [(128, 42, 1), (181, 33, .63), (397, 85, .45), (556, 51, .25)])
    flow = field(rng, (405, 2550, -4.5), .19)
    rotors = np.zeros(N)
    for rpm, theta in [(4281, 1.73), (4309, 4.72)]:
        hz = rpm/60 + .39*wander(rng, 2.68) + .081*wander(rng, .135)
        phi = theta + TAU*np.cumsum(hz)/SR
        rotors += (.15*np.sin(phi) + .083*np.sin(2*phi+.2) + .035*np.sin(3*phi+1.9)
                   ) * amp(1.4*wander(rng, .78))
    bass *= amp(1.3*wander(rng, .47) + .74*wander(rng, .14))
    duct *= amp(cuts((-5, -7, -1.8, -4.2, -3.7)) + 1.5*wander(rng, .54))
    flow *= amp(cuts((-20, -22, -11, -15, -13)) + .91*wander(rng, .16))
    carry = arc((0, .42), (2.83, -.88), (5.88, 1.23), (8.2, -1.1),
                (11.6, .07), (14.2, -.82), (16.25, .07), (17.6, .76), (18.3, .35),
                (20.8, -.6), (22.43, -2.35), (24.95, -9.15))
    x = (bass + rotors + duct + flow) * amp(carry + .56*wander(rng, 1.64))
    return place(x, (-44.8, -47.8, -45.85, -41.8, -41.4), (-.13, -.31, .26, -.18, .04), 9)


def trim():
    # A very short stroke. Pressure at the seal shoulders some load, then
    # relaxes more slowly than the oil movement. The peak is near bar 58.2.
    rng = np.random.default_rng(37607)
    seal = field(rng, (100, 605, -1.9), .56, [(183, 19, .62), (281, 20, .88), (447, 63, .4)])
    oil = field(rng, (395, 1910, -1.8), .37, [(663, 40, .44), (876, 87, .7), (1435, 122, .25)])
    seal *= arc((17.92, 0), (18.59, .26), (19.23, 1), (19.87, .74), (20.83, 0))
    oil *= arc((18.39, 0), (18.78, .23), (19.15, .54), (19.65, .11), (20.26, 0))
    x = (seal + oil) * amp(1.65*wander(rng, .11) + .88*wander(rng, .022))
    return place(x, (-41.2,)*5, (.49,)*5, 14)


SOURCES = {'Shutter tail': afterring, 'Starboard flow': edge, 'Skin and cover': skin,
           'Engine pair': engines, 'Elevon load': trim, 'London drive': drive,
           'Forward glazing': glazing}


def bed_margin(stems):
    return np.max(list(stems.values()), axis=0) / np.array(stems['Forward glazing'])


def quietest_10ms(data):
    """Smallest stereo RMS over all 480-frame windows between the fades."""
    energy = np.mean(data[:, FADE_IN:-FADE_OUT]**2, axis=0)
    integral = np.cumsum(np.r_[0., energy])
    span = SR // 100
    return np.sqrt(np.min(integral[span:] - integral[:-span]) / span)


def mix():
    total = np.zeros((2, N))
    stems = {}
    for name, synth in SOURCES.items():
        part = synth() * FADE
        if name == 'Forward glazing':
            bed_floor = quietest_10ms(part)
        stems[name] = [rms(part[:, s]) for s in SHOTS]
        print(name, *(db(level) for level in stems[name]), flush=True)
        total += part
        del part
    margin = bed_margin(stems)
    assert np.all((amp(20) <= margin) & (margin <= amp(30)))
    return total, stems, bed_floor


def handoff_hz(data):
    # A full second just before the delivery fade, giving 1 Hz FFT bins.
    lead = data[:, -SR-FADE_OUT:-FADE_OUT].mean(axis=0)
    return np.argmax(abs(np.fft.rfft(lead*np.hanning(SR))))


def write(x):
    assert x.shape == (2, N) and np.isfinite(x).all()
    assert np.max(np.abs(x)) < amp(-3) - 2/32768
    rng = np.random.default_rng(37673)
    dither = rng.random(x.shape) - rng.random(x.shape)
    y = np.rint(x * 32768 + dither).astype('<i2')
    y[:, [0, -1]] = 0
    path = OUT / 'ambience.wav'
    tmp = path.with_suffix('.tmp')
    with wave.open(str(tmp), 'wb') as wav:
        wav.setparams((2, 2, SR, N, 'NONE', 'not compressed'))
        wav.writeframes(y.T.tobytes())
    with wave.open(str(tmp), 'rb') as wav:
        assert wav.getparams()[:4] == (2, 2, SR, 1_230_000)
        data = np.frombuffer(wav.readframes(N), '<i2').reshape(N, 2).T / 32768.
    np.testing.assert_array_equal(data, y / 32768.)
    assert -.2 < np.corrcoef(data)[0, 1] < .9
    assert handoff_hz(data) == 103
    tmp.replace(path)
    return data


def power_bands(x):
    """Exact energy of the full interval, summed over both channels."""
    power = np.sum(abs(np.fft.rfft(x))**2, axis=0)
    power[0] *= .5
    if x.shape[1] % 2 == 0:
        power[-1] *= .5
    # Include both boundary frequencies in the middle band.
    n = x.shape[1]
    bins = ((200*n + SR-1)//SR, 2000*n//SR + 1)
    return np.array([100 * chunk.sum() / power.sum() for chunk in np.split(power, bins)])


def measurements(data, stems, bed_floor):
    marker = '## Measurements'
    peak = np.max(np.abs(data))
    mono = np.mean(data, axis=0)
    corr = np.corrcoef(data)[0, 1]
    dominant = handoff_hz(data)
    print(f'{N} stereo frames, {N/SR} s, peak {db(peak)}, RMS {db(rms(data))}, '
          f'L/R {corr:.4f}, last steady second {dominant} Hz')
    rows = [
        marker, '',
        f'**ambience.wav** · 48,000 Hz stereo, 16-bit PCM. {N:,} sample frames '
        f'({N:,} samples per channel, {2*N:,} values), exactly **{N/SR:.3f} s**. '
        f'This spans {N//SPF} picture frames at 24 fps, 2,000 samples per frame per channel.',
        '',
        f'The full file peaks at **{db(peak)} dBFS** and measures **{db(rms(data))} dBFS RMS**. '
        f'Left/right correlation is **{corr:+.4f}**. The mono average changes RMS by '
        f'{db(rms(mono)/rms(data))} dB. The strongest frequency in the last second '
        f'before the fade is **{dominant} Hz** (Hann window, mono).',
        '',
        'Read back from the delivered PCM. Peaks use the largest absolute sample on either '
        'channel. RMS averages both channels in power, with 32,768 counts as full scale. '
        'Energy percentages use the sum of both channel spectra over each complete interval.',
        '',
        '| Interval | Peak dBFS | RMS dBFS | L/R correlation | Below 200 Hz | 200–2,000 Hz | Above 2,000 Hz |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    for i, s in enumerate([slice(None)] + SHOTS):
        x = data[:, s]
        name = f'S{i}' if i else 'Whole'
        bands = ' | '.join(f'{p:.2f}%' for p in power_bands(x))
        rows.append(f'| {name} | {db(abs(x).max())} | {db(rms(x))} | '
                    f'{np.corrcoef(x)[0,1]:+.4f} | {bands} |')
    rows.extend([
        '', '### Layer RMS in dBFS', '',
        'These levels include pan, cut transitions and the 0.400 s opening and 0.600 s closing '
        'fades, measured separately before summing and 16-bit triangular dither. '
        'A dash means the source is absent.',
        '', '| Source | S1 | S2 | S3 | S4 | S5 |', '|---|---:|---:|---:|---:|---:|',
    ])
    for name, levels in stems.items():
        rows.append(f'| {name} | ' + ' | '.join(map(db, levels)) + ' |')
    margin = bed_margin(stems)
    rows.append('| Bed below loudest layer, dB | ' + ' | '.join(map(db, margin)) + ' |')
    rows.extend([
        '',
        f'Between the fades, the quietest 10 ms of the glazing bed measures {db(bed_floor)} '
        f'dBFS RMS. The quietest 10 ms of the delivered mix measures {db(quietest_10ms(data))} '
        'dBFS RMS. Both checks slide by one sample frame at a time.',
        '', '### Picture cuts', '',
        'A 48 ms raised cosine crossfade spans 24 ms either side of each edit. '
        'The window column gives the largest absolute change between adjacent samples '
        'on either channel within ±100 ms. Offset marks the second sample of that pair. '
        'The last column measures just the pair straddling the edit.',
        '',
        '| Cut | Time (s) | Frame index in WAV (zero based) | Window max Δ / full scale | '
        'Max Δ in counts | Side and offset (ms) | At cut Δ / full scale |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ])
    d = np.abs(np.diff(data, axis=1))
    radius = SR//10
    for i, at in enumerate(EDITS[1:-1], 1):
        local = d[:, at-radius:at+radius]
        ch, j = np.unravel_index(np.argmax(local), local.shape)
        jump = local[ch, j]
        offset = (j+1-radius) * 1000 / SR
        rows.append(f'| S{i} → S{i+1} | {at/SR:.6f} | {at:,} | {jump:.7f} | '
                    f'{round(jump*32768)} | {"LR"[ch]} {offset:+.3f} | {d[:,at-1].max():.7f} |')
    rows.extend(['', '### Levels by second', '',
                 '| Seconds | Peak dBFS | RMS dBFS |', '|---|---:|---:|'])
    for a in range(0, N, SR):
        b = min(N, a+SR)
        x = data[:, a:b]
        rows.append(f'| {a/SR:g}–{b/SR:g} | {db(abs(x).max())} | {db(rms(x))} |')
    path = OUT / 'SOUNDNOTES.md'
    intro = path.read_text(encoding='utf-8').partition(marker)[0] if path.exists() else ''
    tmp = path.with_suffix('.tmp')
    tmp.write_text(intro.rstrip() + '\n\n' + '\n'.join(rows) + '\n', encoding='utf-8')
    tmp.replace(path)


if __name__ == '__main__':
    audio, stems, bed_floor = mix()
    measurements(write(audio), stems, bed_floor)
