"""One man in Columbia. Run with python3.11 sound.py.

All timings are local to shots, at 24 fps. The virtual microphones stay
inside. The camera may see both ships, but there is never a sound path
across the gap. Until separation their structures can drive one another.
"""
from pathlib import Path
import os
import wave

import numpy as np


HERE = Path(__file__).resolve().parent
WAV = HERE / "ambience.wav"
NOTES = HERE / "SOUNDNOTES.md"
SR = 48_000
FPS = 24
SPF = SR // FPS
LENGTHS = np.array([88, 70, 88, 105]) * SPF
EDGES = np.cumsum([0, *LENGTHS])
N = EDGES[-1]
HALF = 24 * SR // 1000    # 48 ms centred on each edit
PAD = SR // 8              # already moving on the very first sample
PI = np.pi
SOURCES = ("Docking joint", "Collar flex", "Attitude mounts", "Restraint",
           "Fan housing", "Air outlet", "Remote return", "Eagle fan through joint")


def samples(sec):
    return int(round(SR * sec))


def cue(frame):
    return (frame - 1) / FPS


def gain(db):
    return 10.0 ** (db / 20.0)


def rms(a):
    return np.sqrt(np.mean(a * a))


def norm(a):
    return a / max(1e-15, rms(a))


def peak(a):
    return float(np.max(np.abs(a)))


def to_peak(a, db):
    return a * (gain(db) / peak(a))


def noise(rng, n, *bands):
    """Finite, independent noise take. Each lobe has centre in Hz,
    standard deviation in octaves and relative amplitude spectral density.
    Trim the edges to keep any FFT wrap outside the usable interval.
    """
    m = 1 << (int(n) + 2047).bit_length()
    hz = np.arange(m // 2 + 1) * (SR / m)
    logf = np.log2(np.maximum(hz, 1.0))
    mag = np.zeros_like(hz)
    for f, width, level in bands:
        mag += level * np.exp(-0.5 * ((logf - np.log2(f)) / width) ** 2)
    mag[0] = 0
    z = rng.standard_normal((2, len(hz)))
    x = np.fft.irfft((z[0] + 1j * z[1]) * mag)
    return norm(x[1024:1024 + n])


def wander(rng, n, period):
    """Slow, bounded, aperiodic variation with smoothly joined random targets."""
    k = int(np.ceil(n / (period * SR))) + 3
    knots = rng.uniform(-1, 1, k)
    u = rng.uniform(0, 1) + np.arange(n) / (period * SR)
    j = u.astype(int)
    h = u - j
    h *= h * (3 - 2*h)
    return knots[j] + h * (knots[j + 1] - knots[j])


def point(a, pan, shift=0):
    """Pan by level and a short, distributed lag on the far ear. Leave
    a direct path there too, so high frequencies survive the mono fold.
    """
    far = a
    if shift:
        taps = np.hanning(2*abs(shift)+3)[1:-1]
        scattered = np.convolve(a, taps/taps.sum())[:len(a)]
        far = .38*a + .62*scattered
    return np.column_stack((np.sqrt(1-pan) * (far if shift > 0 else a),
                            np.sqrt(1+pan) * (far if shift < 0 else a)))


def field(rng, n, pan, diffuse, bands):
    """A localised vent or mount and two independent turbulent eddies."""
    direct = point(noise(rng, n, *bands), pan, round(19 * np.mean(pan)))
    wide = np.column_stack([noise(rng, n, *bands) for _ in range(2)])
    return np.sqrt(1-diffuse) * direct + np.sqrt(diffuse) * wide


# RMS targets for the three steady components within each interior.
#                    mount   vent  return    mount pan   vent pan    return pan
PERSPECTIVE = (
    ((-38.7, -38.2, -58.0),   0.35,       -0.22,       -0.43),
    ((-43.2, -45.5, -63.5),  -0.49,       -0.29,        0.44),
    ((-39.3, -39.4, -61.5),  -0.23,       -0.09,       -0.39),
    ((-40.6, -45.0, -62.3),   0.39,        0.10,       -0.37),
)


def motor(rng, n, cm, pan, near, screen=0.):
    speed = 92.8 if cm else 109.7
    w = lambda period: wander(rng, n, period)
    # Motor order, a very slightly displaced bearing line and weak blade pass.
    # Keep the broad vibration stronger than any steady pitch.
    rate = speed * (1 + .0029*w(.63) + .0011*w(.17) + .0007*w(.038))
    phi = 2*PI*np.cumsum(rate)/SR + rng.uniform(-PI, PI)
    whir = (.66*np.sin(phi) + .33*np.sin(.993*phi + 2.3*w(.86))
            + .26*np.sin(2*phi + .4) + .11*np.sin(3.006*phi - 1.2)
            + (.06 + .055*near)*np.sin((5 if cm else 6)*phi + .5*w(.26)))
    mount = field(rng, n, pan, .40-.17*near,
                  [(speed*.79, .39, .59), (speed*1.09, .155, 1),
                   (speed*1.65, .19, .49), (speed*2.14, .22, .36),
                   (speed*3.83, .29, .11+.06*near), (665, .31, .033+.04*near)])
    # A lined panel between the ear and the fan obscures the direct
    # bearing sound more than the diffuse vibration in the cabin shell.
    armature = whir * (1+.16*w(.38)) * gain(-6.5*screen)
    mount += point(armature, pan, round(np.mean(pan)*17))
    mount *= gain(1.5*w(.8) + .85*w(.23) + .36*w(.058) - 1.8*screen)[:, None]
    return mount, phi


def ventilation(shot, n):
    """Two cabins. Re-find the same motor and resonant duct at the last cut."""
    levels, pm, pv, pr = PERSPECTIVE[shot]
    cm = shot in (0, 3)
    duct = 327 if cm else 448
    near = (0.86, 0.13, 1.0, 0.23)[shot]
    rng = np.random.default_rng(19690720 + shot)
    frac = np.clip((np.arange(n) - PAD) / LENGTHS[shot], 0, 1)
    drift = (0.10, 0.055, -0.11, 0.18)[shot] * (frac - 0.5)
    w = lambda period: wander(rng, n, period)
    # In the last shot leave the direct path to the mount as the cabin
    # dwindles. Settle by the hold on the hatch. The fan keeps running.
    screen = 0.
    if shot == 3:
        u = np.clip(((np.arange(n)-PAD)/SR - cue(30))/(cue(70)-cue(30)), 0, 1)
        screen = .5-.5*np.cos(PI*u)
    mount, phi = motor(rng, n, cm, pm+drift, near, screen)

    # Close air is two scales of turbulence. The softer contribution from
    # the hose mouth moves somewhat independently of the duct's low body.
    vent = field(rng, n, pv+drift, .56-.25*near,
                 [(duct*.47, .48, .55), (duct*.86, .19, .88),
                  (duct*1.32, .39, .68), (duct*2.26, .31, .18+.16*near)])
    lips = field(rng, n, pv*1.32+drift, .57-.32*near,
                 [(900+240*near, .39, .74), (1570+140*near, .19, .46),
                  (2440, .32, .12+.28*near), (4070, .28, .05+.05*near)])
    # A little blade modulation belongs to the air as well as the motor.
    vent *= (1 + .062*w(.022) + .10*w(.146) + .044*np.sin(phi+.33))[:, None]
    # Gradual change of angle to the outlet. Hold the new position at the ends.
    turn = (1-np.cos(PI*np.clip((frac-.18)/.52, 0, 1))) * .5
    # At the standing station the grille sits just to the left of the
    # listener, blowing past the ear. Keep the right side for the tether.
    if shot == 2:
        lips *= gain(-4.4)
    colour = (-2.8, -1.5, -1.85, -3.7)[shot] * (turn-.5)
    flutter = gain(1.9*w(.45)+1.35*w(.08)+.9*w(.013)+colour)
    vent += lips * ((.145+.235*near) * flutter)[:, None]
    vent *= gain(1.55*w(.705) + .88*w(.33) + .45*w(.049) + .68*colour)[:, None]

    bed = field(rng, n, pr, .72,
                [(112, .51, .65), (234, .69, 1), (503, .51, .49),
                 (1110, .56, .21), (1710, .38, .09)])
    bed *= gain(.88*w(.77)+.53*w(.217))[:, None]

    return tuple(x * (gain(db) / rms(x[PAD:-PAD]))
                 for x, db in zip((mount, vent, bed), levels))


def transmission(n):
    """Before release, the second mount can excite the common structure.
    Stop driving it at separation. The free response is in the collar layer.
    """
    m = PAD + samples(cue(19))
    vibration, _ = motor(np.random.default_rng(9845), m, False, -.56, 0.)
    out = np.zeros((n,2))
    fir = np.hanning(161)/80
    # The common ring conducts two broad modes particularly well. Before
    # the break they carry Eagle's motor orders into the left side of the
    # tunnel. Leave Columbia's own motor running at a constant setting.
    tau = .019
    t = np.arange(samples(6*tau))/SR
    ring = np.cos(2*PI*111*t) + .68*np.cos(2*PI*217*t)
    ring *= np.exp(-t/tau) * (2/(SR*tau))
    for c in (0, 1):
        body = np.convolve(vibration[:,c], fir, mode='same')
        conducted = body + 2.3*np.convolve(body, ring)[:m]
        out[:m, c] = conducted * gain(1.8*(.5-c))
    out[:m] *= gain(-35.6) / rms(out[PAD:m])
    unload = samples(.009)
    out[m-unload:m] *= np.cos(np.linspace(0, .5*PI, unload))[:,None]**2
    return out


def room(x, seed, amount, cabin=None):
    """Early scattering in a cramped, lined cabin, only applied to contacts.
    Soften each return with a short FIR. No long reverb trail in space.
    """
    rng = np.random.default_rng(seed)
    m = (x[:, 0]+x[:, 1])*.5
    soft = np.convolve(m, np.hanning(15)/7, mode='same')
    dull = np.convolve(soft, np.hanning(35)/17, mode='same')
    if cabin is not None:
        # In the wide shots the ear is behind a panel or couch. Give both
        # ears the same early reflections. A ray reaches the nearer ear
        # first and a little louder. Keep polarity for the first bounces.
        # Low in Eagle, closer, harder surfaces surround the listener.
        path_scale, first_bounces = (.94, 5) if cabin == "LM" else (1., 3)
        for k in range(26):
            dt = path_scale * (.00155 + .00124*k + rng.uniform(-.00056, .00056))
            weight = rng.uniform(.55, 1) * amount * .85 * .55 * np.exp(-dt/.016)
            if k >= first_bounces:
                weight *= rng.choice([-1, 1])
            pan = rng.uniform(-1, 1)
            for ch, sign in enumerate((-1, 1)):
                i = samples(dt - .00029*sign*pan)
                x[i:, ch] += weight * (1+.22*sign*pan) * (soft if k < 6 else dull)[:-i]
    else:
        # Close, with more scatter from the exposed ribs and hardware.
        for ch in range(2):
            for k in range(26):
                dt = .00155 + .00124*k + rng.uniform(-.00056, .00056)
                i = samples(dt)
                weight = rng.choice([-1, 1]) * rng.uniform(.55, 1)
                weight *= amount * .55 * np.exp(-dt/.016)
                x[i:, ch] += weight * (soft if k < 6 else dull)[:-i]
    # Remove DC and subsonic motion from impacts with a causal, second-order
    # Butterworth high pass. Zero padding keeps its tail clear of the onset.
    n_fft = 1 << (len(x) + PAD - 1).bit_length()
    z = np.exp(-2j*PI*np.fft.rfftfreq(n_fft))
    k = np.tan(PI*22/SR)
    response = (1-z)**2 / ((1-z)**2 + np.sqrt(2)*k*(1-z*z) + k*k*(1+z)**2)
    fx = np.fft.rfft(x, n=n_fft, axis=0)
    x[:] = np.fft.irfft(fx * response[:,None], axis=0)[:len(x)]
    x[np.abs(x) < 1e-13] = 0.0  # FFT roundoff outside the gesture
    return x


def deposit(track, start, x):
    i = PAD + samples(start)
    assert 0 <= i and i + len(x) <= len(track)
    track[i:i+len(x)] += x


def knock(dest, rng, at, level, pan, modes, decay, attack, grit, width=.5):
    """Excite split shell modes with a slightly rough, finite impulse.
    modes = (frequency, displacement, relative decay time). Higher modes
    propagate ahead of the low flex. Left and right see different ribs.
    """
    n = samples(7.0 * decay)
    t = np.arange(n) / SR
    x = np.zeros((n, 2))
    for f, a, tail in modes:
        pre = rng.uniform(.05, 1.4) * attack * (modes[0][0] / f)**.47
        u = np.maximum(0, t - pre)
        rise = attack * rng.uniform(.7, 1.18) * (modes[0][0]/f)**.32
        env = -np.expm1(-u/rise) * np.exp(-u/(decay * tail))
        phi = rng.uniform(-.56, .56)
        freq = f*rng.uniform(.992, 1.008)
        v = a * env * (np.sin(2*PI*freq*u + phi) +
                       .38*np.sin(2*PI*freq*rng.uniform(1.009, 1.053)*u + .61))
        direction = np.clip(pan + rng.uniform(-width, width), -.87, .87)
        # Sub-millisecond differences between the two structural paths.
        x += point(v, direction, round(direction*20 + rng.uniform(-19,19)*width))
    lo, hi, amount, dur = grit
    g = noise(rng, n, (lo, .68, 1), (hi, .52, .43), (hi*1.9, .33, .11))
    g *= amount * (-np.expm1(-t/(attack*.68))) * np.exp(-t/dur)
    x += point(g, pan, round(16*pan))
    x[-samples(.005):] *= np.cos(np.linspace(0, PI*.5, samples(.005)))[:, None]**2
    deposit(dest, at, x * level)


def release(n):
    rng = np.random.default_rng(1001200)
    lip, shell = (np.zeros((n, 2)) for _ in range(2))
    t = cue(19)
    catch = [(278, .6, .66), (493, .92, .94), (789, .84, .54),
             (1194, .65, .62), (1912, .55, .46), (2488, .39, .26),
             (3180, .2, .20), (4631, .1, .15)]
    # One action, resolved into a light leading contact and two much
    # closer hard transfers. The last contact is on the Columbia side.
    for dt, volume, pan in [(-.012, .24, -.32), (0, 1, -.12),
                            (.0064, .67, .31), (.0315, .35, .46)]:
        knock(lip, rng, t+dt, volume*rng.uniform(.85, 1.15), pan, catch,
              .034, .00042, (760, 2640, .98, .0065), .59)
    ribs = [(53, .76, .69), (86, 1, .9), (128, .94, .58), (183, .62, .55),
            (231, .44, .49), (329, .36, .28), (574, .2, .24), (982, .12, .19)]
    knock(shell, rng, t+.002, 1, .06, ribs, .144, .0033, (101, 408, .96, .055), .62)
    # Residual strain comes out of different panels at different times.
    knock(shell, rng, t+.039, .58, .28, ribs, .093, .0019, (161, 610, 1, .022))
    flange = [(145, .82, .87), (236, .75, .65), (460, .71, .48),
              (707, .63, .62), (1268, .26, .38), (2018, .21, .19)]
    knock(shell, rng, t+.106, .42, .41, flange, .047, .0012, (316, 1050, .95, .016))
    knock(shell, rng, t+.171, .17, .35, flange, .032, .0014, (255, 890, .92, .009))
    # Centre the initial hit and favour the Columbia side on the rebound.
    room(lip, 63, .47)
    room(shell, 12, .62)
    elapsed = (np.arange(n) - PAD)/SR - t
    lip[:, 0] *= gain(1.45)
    left = 1.92 - 3.4 * (.5-.5*np.cos(PI*np.clip((elapsed-.055)/.097, 0, 1)))
    shell[:, 0] *= gain(left)
    return to_peak(lip, -10.0), to_peak(shell, -6.8)


def checks(n):
    rng = np.random.default_rng(1969)
    x = np.zeros((n, 2))
    foot = [(61, .48, .71), (88, .91, .76), (115, .73, .9), (165, .68, .73),
            (257, .51, .48), (392, .29, .43), (685, .165, .28)]
    valve = [(173, .6, .64), (320, .93, .72), (502, .54, .6),
             (917, .39, .4), (1516, .27, .26)]
    # Same cabin and mounting structure, two loads. The first transfer
    # seats the valve and excites the nearer rib. The short trim is felt
    # farther inboard, with less of that metal contact reaching the floor.
    for f, span, pan, lv, contact, tail in [
            (18, .111, -.62, -12.6, .81, .081),
            (46, .069, -.17, -16.6, .47, .062)]:
        strike = np.zeros_like(x)
        at = cue(f)
        knock(strike, rng, at, contact, pan, valve, .024, .00085,
              (350, 1130, 1.22, .007), .26)
        knock(strike, rng, at+.003, 1, pan, foot, tail, .0028,
              (107, 311, .95, .038), .38)
        knock(strike, rng, at+span, .38, pan+.09, foot, .049, .0016,
              (191, 560, .82, .018), .38)
        knock(strike, rng, at+span+.002, .26, pan+.11, valve, .022,
              .0009, (390, 990, .91, .004), .26)
        x += to_peak(room(strike, 220, .65, cabin="LM"), lv)
    return x


def draw_strap(dest, rng, at, length, pan, brightness, amount, motion="jolt"):
    """Webbing loading a guide. Clumps of fibres go first, then fine slip.
    The irregular movement drives a dull cloth band and a smaller rasp.
    """
    n = samples(length)
    u = np.arange(n)/n
    if motion == "lean":
        # The waist tether snags briefly, pulls free and trails off.
        v = (.54*np.exp(-((u-.20)/.085)**2)
             + .94*np.exp(-((u-.49)/.135)**2)
             + .46*np.exp(-((u-.68)/.18)**2))
    elif motion == "reel":
        # Less fabric. The short take-up accelerates into the padded stop.
        v = (.18 + .82*u**2) * (1 + .19*np.sin(2*PI*(1.7*u+u*u)))
    else:
        v = .015 + (.29*np.exp(-((u-.2)/.12)**2)
                    + np.exp(-((u-.45)/.21)**2)
                    + .66*np.exp(-((u-.768)/.104)**2))
    v *= np.sin(PI*u)**.8
    v *= 1 + .38*wander(rng, n, .025)
    body = noise(rng, n, (254, .58, .59), (528, .42, 1), (820, .28, .31))
    top = noise(rng, n, (1180, .37, .84), (2080, .34, .56), (3410, .35, .35))
    # Scatter individual fibre releases along the length swept. Avoid an
    # oscillator ticking away at the same rate all through the gesture.
    distance = np.cumsum(v)
    grains = np.zeros(n)
    travel = 0
    while travel < distance[-1]:
        i = np.searchsorted(distance, travel)
        count = min(n-i, samples(rng.uniform(.0021, .0095)))
        grains[i:i+count] += rng.uniform(.55, 1.3)*np.hanning(count)**2
        travel += rng.uniform(.0016, .0058)*SR
    cloth = body * (.88 + .21*grains) * v
    rasp = top * (.22 + .68*grains) * v**1.25
    a = cloth + brightness*rasp
    deposit(dest, at, amount * point(a, pan + .07*(u-.5), round(pan*16)))


def restraint(shot, n):
    x = np.zeros((n, 2))
    rng = np.random.default_rng(1156 + shot)
    # Start, duration, angle, cloth brightness, fabric gain, room amount, peak.
    args = [
        (cue(19)+.226, .274, .31, .79, .83, .51, -23.1),
        (cue(18)+.117, .211, -.38, .52, .66, .74, -29.5),
        (cue(22)+.039, .478, .31, .48, .94, .38, -21.6),
        (cue(24), .352, .32, .72, .76, .62, -22.6),
    ]
    at, length, pan, light, scale, wet, lv = args[shot]
    if shot == 2:
        # Shift weight between the first flash and the dish lift. Leave
        # the moving hardware itself silent, including the second flash.
        draw_strap(x, rng, at, length, pan, light, scale, "lean")
    elif shot == 3:
        draw_strap(x, rng, at, .320, pan, light, .95*scale, "reel")
    else:
        draw_strap(x, rng, at, length, pan, light, scale)
    # Different metalwork on the standing restraint and the couch.
    if shot in (0, 3):
        hardware = [(237, .8, .9), (560, .83, .75), (803, .63, .63),
                    (1230, .61, .58), (1934, .53, .28), (2521, .3, .32)]
    else:
        hardware = [(362, .91, .83), (685, .72, .55), (1043, .56, .44),
                    (1482, .62, .56), (2352, .38, .39), (3304, .22, .23)]
    # Short, unequally spaced catches in the guide. A definite stop in
    # the returning Columbia shot, followed by several seconds of air alone.
    touches = [[(.55, .57), (.76, .32)],
               [(.66, .51)],
               [(.246, .41), (.403, .66), (.471, .28), (.68, .19)],
               [(.49, .23), (.759, .49), (.887, 1.51), (.913, .54)]][shot]
    for frac, force in touches:
        knock(x, rng, at+frac*length+rng.uniform(-.004, .004),
              scale*force*rng.uniform(.79, 1.16), pan, hardware, .018,
              .00043, (603, 1308*light, .95, .004), .31)
    if shot == 3:
        # A padded stop on the couch reel, slightly after the pawl seats.
        knock(x, rng, at+.332, 1.23, .34, [(158, .64, .62), (268, .82, .94),
              (438, .55, .7), (932, .39, .42), (1681, .27, .35)],
              .041, .0011, (238, 775, .78, .013), .36)
    return to_peak(room(x, shot+611, wet, cabin=(None, "LM", None, "CM")[shot]), lv)


def assemble():
    """Overlap complete, already running takes with complementary power."""
    layers = {name: np.zeros((N, 2)) for name in SOURCES}
    angle = .5*PI*np.linspace(0., 1., 2*HALF)
    incoming = np.sin(angle)
    outgoing = np.cos(angle)
    for s, count in enumerate(LENGTHS):
        n = int(count) + 2*PAD
        take = dict(zip(SOURCES[4:7], ventilation(s, n)))
        take[SOURCES[3]] = restraint(s, n)
        if s == 0:
            take[SOURCES[0]], take[SOURCES[1]] = release(n)
            take[SOURCES[7]] = transmission(n)
        elif s == 1:
            take[SOURCES[2]] = checks(n)
        left = int(EDGES[s] - (HALF if s else 0))
        right = int(EDGES[s+1] + (HALF if s < 3 else 0))
        a = int(PAD + left - EDGES[s])
        window = np.ones(right - left)
        if s:
            window[:2*HALF] = incoming
        if s < 3:
            window[-2*HALF:] = outgoing
        for name, sound in take.items():
            layers[name][left:right] += sound[a:a+len(window)] * window[:, None]
    return layers


def encode(mix):
    """TPDF at one LSB peak before rounding. No normaliser or limiter."""
    r = np.random.default_rng(24602810)
    x = np.rint(mix*32768 + r.random(mix.shape) - r.random(mix.shape))
    assert np.isfinite(x).all() and peak(x) < 32768*gain(-3)
    return x.astype('<i2')


def write_audio(pcm):
    path = WAV.with_suffix('.wav.tmp')
    with wave.open(str(path), 'wb') as f:
        f.setparams((2, 2, SR, N, 'NONE', 'not compressed'))
        f.writeframes(pcm.tobytes())
    with wave.open(str(path), 'rb') as f:
        assert (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()) == (2, 2, SR, N)
        data = np.frombuffer(f.readframes(N), '<i2').reshape(N, 2)
    assert np.array_equal(data, pcm)
    os.replace(path, WAV)
    return data.astype(np.float64)/32768


def db(amplitude):
    return 20.0 * np.log10(amplitude)


def energy(x):
    """Parseval shares for both channels together, no window or weighting."""
    f = np.fft.rfftfreq(len(x), 1/SR)
    p = np.sum(np.abs(np.fft.rfft(x, axis=0))**2, axis=1)
    p[0] *= .5
    if len(x) % 2 == 0:
        p[-1] *= .5
    parts = [p[f < 200].sum(), p[(f >= 200) & (f <= 2000)].sum(), p[f > 2000].sum()]
    return 100*np.array(parts)/sum(parts)


def interpolated_peak(x):
    """8x check with a 65-tap windowed sinc, for headroom between samples."""
    t = np.arange(-32, 33)
    hi = peak(x)
    for fraction in np.arange(1, 8)/8:
        h = np.sinc(t-fraction) * np.kaiser(len(t), 9)
        for ch in x.T:
            hi = max(hi, peak(np.convolve(ch, h/h.sum(), mode='same')))
    return hi


def report(audio, layers):
    """Measure the decoded WAV except for individual pre-dither stems."""
    title = '## Measurements'
    sections = [('Whole track', slice(None))] + [
        (f'S{i+1}', slice(a,b)) for i, (a,b) in enumerate(zip(EDGES, EDGES[1:]))]
    hi = interpolated_peak(audio)
    assert hi < gain(-3)
    lines = [
        title, '',
        f'`ambience.wav` runs **{len(audio)/SR:.3f} s** at {SR:,} Hz, '
        f'stereo 16-bit PCM. It has {len(audio):,} stereo frames '
        f'({audio.size:,} individual samples), or {N//SPF} film frames at {FPS} fps.',
        '',
        'The mix figures come from reading back the written PCM. Peak is the '
        'largest absolute sample in either channel. RMS averages squared samples '
        'over both channels. Both use 32,768 counts as full scale. The frequency '
        'columns split unweighted energy across both channels. Correlation is '
        'the zero-lag Pearson coefficient. Mono uses the average of left and right.',
        '',
        '| Range | Peak dBFS | RMS dBFS | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz | L/R corr. | Mono RMS dBFS |',
        '|---|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for label, span in sections:
        x = audio[span]
        low, mid, high = energy(x)
        corr = np.corrcoef(x.T)[0,1]
        assert -.2 < corr < .9
        lines.append(f'| {label} | {db(peak(x)):.2f} | {db(rms(x)):.2f} | '
                     f'{low:.2f}% | {mid:.2f}% | {high:.2f}% | {corr:.3f} | '
                     f'{db(rms(x.mean(axis=1))):.2f} |')
    lines.extend(['', f'The estimated peak with 8× interpolation is {db(hi):.2f} dBFS.',
                  '', '### Level by second', '',
                  '| Scene time (s) | Peak dBFS | RMS dBFS |', '|---|---:|---:|'])
    for a in range(0, N, SR):
        b = min(N, a+SR)
        x = audio[a:b]
        lines.append(f'| {a/SR:g}–{b/SR:g} | {db(peak(x)):.2f} | {db(rms(x)):.2f} |')

    lines.extend(['', '### Layer RMS in dBFS', '',
                  'Each row includes the mix gains and cut overlaps, before output dither. '
                  'An em dash marks an inactive source. The final row gives the level '
                  'difference in dB between the strongest layer and the return bed.',
                  '', '| Layer | Whole track | S1 | S2 | S3 | S4 |', '|---|---:|---:|---:|---:|---:|'])
    levels = {}
    for name, layer in layers.items():
        v = np.array([rms(layer[span]) for _, span in sections])
        levels[name] = v
        lines.append('| ' + name + ' | ' + ' | '.join(
            f'{db(value):.2f}' if value > 0 else '—' for value in v) + ' |')
    gap = db(np.max(list(levels.values()), axis=0) / levels['Remote return'])
    assert np.all((20 < gap) & (gap < 30))
    lines.append('| Bed below strongest (dB) | ' + ' | '.join(f'{d:.2f}' for d in gap) + ' |')

    lines.extend(['', '### Cuts and continuity', '',
                  f'Each crossfade spans {2*HALF:,} samples per channel '
                  f'({2000*HALF/SR:.0f} ms), centred on the edit. '
                  'The maximum step is the largest difference between consecutive '
                  'samples in either channel within 100 ms on either side. '
                  'The last column measures the pair directly across the edit.',
                  '', '| Cut | Time (s) | First new sample, zero-based | Max step (counts) | Max step (FS) | At cut (counts) |',
                  '|---|---:|---:|---:|---:|---:|'])
    for i, k in enumerate(EDGES[1:-1], start=1):
        halfwin = samples(.1)
        jump = peak(np.diff(audio[k-halfwin:k+halfwin+1], axis=0))
        join = peak(audio[k] - audio[k-1])
        lines.append(f'| S{i} → S{i+1} | {k/SR:.6f} | {k:,} | {jump*32768:.0f} | '
                     f'{jump:.7f} | {join*32768:.0f} |')
    w = samples(.05)
    bed = layers['Remote return'].reshape(-1, samples(.005), 2)
    quiet = np.min(np.sqrt(np.mean(bed**2, axis=(1,2))))
    assert quiet > 0
    lines.extend(['', f'The first and last 50 ms measure {db(rms(audio[:w])):.2f} '
                  f'and {db(rms(audio[-w:])):.2f} dBFS RMS respectively. '
                  f'The quietest 5 ms block of the return alone is {db(quiet):.2f} dBFS RMS. '
                  'Neither end has a fade.', '',
                  'Rebuild the WAV and refresh these measurements from the workspace with '
                  '`python3.11 sound.py`.', ''])
    previous = NOTES.read_text(encoding='utf-8') if NOTES.exists() else ''
    intro = previous.partition(title)[0].rstrip()
    temp = NOTES.with_suffix('.md.tmp')
    temp.write_text((intro + '\n\n' if intro else '') + '\n'.join(lines), encoding='utf-8')
    os.replace(temp, NOTES)


if __name__ == '__main__':
    layers = assemble()
    audio = write_audio(encode(sum(layers.values())))
    report(audio, layers)
    print(f'Wrote {WAV} and {NOTES}')
    print(f'{len(audio):,} stereo frames, {db(peak(audio)):.2f} dBFS peak, {db(rms(audio)):.2f} dBFS RMS')
