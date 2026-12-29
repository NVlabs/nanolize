"""Night comes up from behind | E, flight 376 | 48 kHz stereo.

Run with python -m film audio --work out
No audio inputs. Each noise field and each rotor runs once, unbroken across
all five views. The cuts change the listening position within those fields.
"""
import json
from pathlib import Path
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 48000
N = 27958 * (RATE // 1000)
CONTRACTS = {'fps': 24, 'shots': [{'frames': 84}, {'frames': 140}, {'frames': 126}, {'frames': 209}, {'frames': 112}]}
FPS = CONTRACTS["fps"]
SPF = RATE // FPS
SHOT_FRAMES = [s["frames"] for s in CONTRACTS["shots"]]
CUT = np.cumsum(SHOT_FRAMES)[:-1] * SPF
SPAN = list(zip([0, *CUT], [*CUT, N]))
C2 = (518 - 1) * SPF
XFADE = 2304                         # 48 ms centred on the picture edit
T = np.arange(N) / RATE
FFT_SIZE = 1382400                   # 28.8 s, discard ends of every field
F = np.fft.rfftfreq(FFT_SIZE, 1 / RATE)
OCT = np.log2(np.maximum(F, 1))
TAU = 2 * np.pi
PEAK_DB = -7.0


def rms(x):
    return np.sqrt(np.mean(np.square(x, dtype=np.float64)))


def amp(level):
    return np.exp(level * (np.log(10) / 20))


def db(x):
    return 20 * np.log10(np.maximum(x, 1.e-12))


def ease(begin, end):
    """Raised cosine over an interval in seconds."""
    return .5 - .5 * np.cos(np.pi * np.clip((T - begin) / (end - begin), 0, 1))


def swell(begin, crest, end):
    return ease(begin, crest) - ease(crest, end)


FADE = ease(0, .4) * (1. - ease((N-1)/RATE - .6, (N-1)/RATE))
BLEND = np.sin(np.linspace(0, np.pi / 2, XFADE))**2


def views(values):
    """Complementary crossfades of coherent feeds, never spliced samples."""
    out = np.empty(N)
    for (a, b), value in zip(SPAN, values, strict=True):
        out[a:b] = value
    for c, left, right in zip(CUT, values[:-1], values[1:], strict=True):
        out[c-XFADE//2:c+XFADE//2] = left + BLEND * (right-left)
    return out


def drift(seed, seconds):
    """A smooth bounded walk with irregularly spaced changes and levels."""
    rng = np.random.default_rng(seed)
    knots = np.cumsum(rng.uniform(.53, 1.59, int(62/seconds) + 20)) * seconds
    knots -= 2 * seconds
    y = rng.uniform(-1, 1, knots.size)
    u = np.interp(T, knots, np.arange(len(knots)))
    i = np.minimum(u.astype(int), len(knots)-2)
    return y[i] + (y[i+1] - y[i]) * (.5 - .5*np.cos(np.pi*(u-i)))


def flutter(seed, center, spread):
    """Irregular excitation or phase variation, generated at control rate."""
    nf = 8192
    freq = np.fft.rfftfreq(nf, 1/256.)
    rng = np.random.default_rng(seed)
    z = rng.standard_normal(freq.size) + 1j*rng.standard_normal(freq.size)
    z *= np.exp(-.5*((freq-center)/spread)**2)
    z[0] = 0
    x = np.fft.irfft(z)
    return np.interp(T, np.arange(nf)/256, np.tanh(.78*x/rms(x)))


def noise(seed, shape, width, *, modes=(), lag=0):
    """Make two coloured pressure signals, specified in dB per octave.

    A common wavefront plus an independent side field. Low frequencies wrap
    around the aeroplane, short waves are spatially much less correlated.
    lag is a small interchannel time of arrival in microseconds, positive
    when the right ear receives the moving air first.
    """
    rng = np.random.default_rng(seed)
    hz, levels = np.asarray(shape).T
    spectrum = amp(np.interp(OCT, np.log2(hz), levels)) / np.sqrt(np.maximum(F, 1))
    if modes:
        # Modal gains in parallel with the diffuse response of the skin.
        power = np.ones_like(F)
        for f0, bandwidth, depth in modes:
            power += (amp(depth)**2-1) / (1 + (2*(F-f0)/bandwidth)**2)
        spectrum *= np.sqrt(power)
    spectrum[0] = 0
    side = width * (.16 + .84 * F / (F+295.))
    spectrum /= np.sqrt(1+side*side)
    def random_spectrum():
        return (rng.standard_normal(F.size) + 1j*rng.standard_normal(F.size))*spectrum
    mid = random_spectrum()
    dif = random_spectrum() * side
    k = (FFT_SIZE-N)//2
    def inverse(z):
        return np.fft.irfft(z, n=FFT_SIZE)[k:k+N]
    left = mid + dif
    if lag:
        left *= np.exp((-1j*TAU*lag*1e-6)*F)
    x = np.stack((inverse(left), inverse(mid-dif)), axis=1)
    return x / rms(x)


# Shared, weak pressure changes convected downstream. The 3 and 5 Hz modes
# colour the force on the panels only. No infrasonic oscillator on the bus.
LOAD = drift(376, 1.26) + .38*drift(1053, .27)
FLEX = .67*flutter(730, 3., .42) + .33*flutter(731, 5., .64)
# Short ripples at the lip also disturb the layer of air a few metres aft.
EDDY = flutter(732, 34, 26) * (1 + .55*flutter(733, 5.2, 4.6))
DOWNSTREAM = np.pad(EDDY[:-378], (378,0), mode='edge')  # 7.875 ms later
# Let the low machinery dwindle during the track. Already steady before C2.
OPEN = ease(14.79, 20.82)
DISTANT = views([0,0,0,1,0])
TRACK = (2*OPEN-1)*DISTANT
SUMMITS = views([0,0,1,0,0])
RETURN = views([0,0,0,0,1])
LINING = ease(24.18, 27.38)
PASS = swell(.94, 1.67, 2.31)
# The view runs along a joint. Keep the panel vibration under the air
# as the camera slips off the lip and back on. The scuff makes no scrape.
RUB = swell(1.03, 1.56, 2.13)
TRAIL = swell(1.33, 1.86, 2.42)
FAR = swell(9.46, 10.82, 12.95)
NEAR = swell(10.64, 12.49, 14.53)
BEND = swell(23.39, 24.31, 25.68)


def band(x, levels, change=0.):
    """View gains are in dB. Interpolate in amplitude at a cut."""
    x *= (views(amp(np.array(levels))) * amp(change))[:, None]
    return x


def place(signal, pan, motion=0., spread=1., *, width, seed, taper=0.):
    """Set the apparent span of each source, then place it in the frame."""
    # At the tracking distance the wing subtends a much smaller angle.
    # Narrow the difference signal before panning to preserve the centre
    # and the small aft-to-forward movement. Taper stops before contact.
    span = views(width) - taper*TRACK
    trim = .5*(1-span)*(signal[:,0]-signal[:,1])
    signal[:,0] -= trim
    signal[:,1] += trim
    p = views(pan) + motion
    # Scatter each return over a patch of skin. The path lengths stay
    # fixed in flight, with different paths from each part of the machine.
    # This avoids imposing one set of comb notches on the entire rush.
    diffuse = views([.039, .113, .135, .162, .072])*spread + .05*LINING
    rng = np.random.default_rng(seed)
    for ear in range(2):
        dry = signal[:, ear].copy()
        for length, scale in zip((104, 190, 309, 471, 693),
                                 (.644, .461, .383, .281, .197)):
            offsets = np.array([.84, 1., 1.16]) + rng.uniform(-.067, .067, 3)
            delays = np.rint(length*offsets).astype(int)
            for delay in delays:
                signal[delay:, ear] += dry[:-delay]*diffuse[delay:]*(scale/np.sqrt(3))
        signal[:, ear] *= np.sqrt((1+(2*ear-1)*p)/(1+.89*diffuse**2))
    return signal


def edge():
    # The silver strip. The top breaks gently into two textures on the rub.
    body = noise(101, [(24,-72),(86,-34),(200,-19),(480,-6),(790,-2),
                       (1050,0),(1430,-2),(1840,-.8),(2620,-6),(4200,-17),
                       (7450,-44),(15500,-86)], .65, lag=12)
    breath = .85*LOAD + .43*FLEX + .70*drift(113, .32)
    x = band(body, [-1.5,-9.9,-14.3,-18.8,-10.8],
             breath + .23*PASS - 1.15*OPEN - 5.8*LINING)
    silk = noise(102, [(110,-83),(435,-42),(820,-21),(1550,-9),(2460,-3),
                       (3150,-2),(4020,-3.8),(5180,-1.4),(6550,-3.5),
                       (8800,-9),(11600,-18),(15500,-39),(21000,-90)], .91)
    # Stagger the loss of fine detail across the stereo field as we move outboard.
    silk[:,0] *= amp(-1.6*RUB)
    silk[:,1] *= amp(-1.6*TRAIL)
    # Back at the wing in S5, let the finest air return with the flex.
    x += band(silk, [-5.7,-16.1,-21.3,-28.4,-14.9], breath + .65*drift(114, .095)
              + 1.08*EDDY - 6.2*PASS - 2.6*OPEN - 12*LINING + .63*BEND
              - 1.55*swell(2.71,3.46,4.12)
              - 5.3*RETURN*(1-ease(23.32,24.52)))
    # Soft resonances in the turbulence at the lip.
    narrow = noise(103, [(300,-80),(880,-43),(1750,-16),(2850,-14),
                         (4000,-26),(5600,-61),(9000,-96)], .43,
                   modes=[(1922,46,16),(2632,76,10),(3220,81,13)])
    x += band(narrow, [-13.8,-22.,-27.,-35.,-25.], 1.9*drift(115,.71)
              + 1.23*flutter(116,7.,5.) - 6.4*RUB - 11*LINING)
    return place(x, [.014,-.30,-.31,.02,.12], .17*ease(.55,3.37)*views([1,0,0,0,0])
                 + .132*TRACK + .025*LOAD, width=[1.,.75,.67,.46,.86], seed=790, taper=.08)


def flow():
    # In the body of the rush, pressure and the finer torn air cross
    # the lens at slightly different rates. The same flow runs through C2.
    cloud = noise(201, [(12,-83),(31,-38),(63,-14),(112,-7),(177,-4),
                        (280,-1),(380,-2),(485,-.6),(730,-3.8),(997,-6),
                        (1420,-11),(2250,-23),(4400,-48),(9000,-90)], .99, lag=84)
    slow = .86*LOAD + .95*drift(211,.56) + .27*flutter(212,6,5)
    x = band(cloud, [-2.9,-5.3,-7.5,-12.8,-7.7],
             slow + 1.1*FAR - .75*NEAR - 2.6*OPEN - 2.3*LINING)
    ribbon = noise(202, [(72,-87),(200,-45),(355,-23),(650,-9),(1000,-5),
                         (1590,-1),(2010,-2.7),(2780,-2),(3650,-4),
                         (5060,-7),(7710,-14),(10800,-26),(17000,-80)], 1.01, lag=33)
    # In S3 the treble drifts left ahead of the lower rush and stays
    # there until the cut. In S4 it moves forward until just before C2.
    travel = .07*FAR - .139*ease(10.51,12.67)*SUMMITS + .135*TRACK
    ribbon[:,0] *= np.sqrt(1-travel)
    ribbon[:,1] *= np.sqrt(1+travel)
    x += band(ribbon, [-6.8,-9.,-11.,-15.45,-11.7],
              .6*LOAD + 1.33*drift(213,.81) + .73*drift(214,.146)
              + .63*DOWNSTREAM - 2.6*TRAIL - .77*FAR + 1.55*NEAR - 1.25*OPEN - 6.55*LINING)
    p = .078*drift(216,1.48) - .214*swell(3.51,7.59,9.63) + .047*FAR
    p -= .204*ease(10.80,13.52)*SUMMITS
    p -= .211*ease(.62,3.13)*views([1,0,0,0,0])
    return place(x, [.17,.266,.202,.117,.02], p, width=[1.,1.,.93,.60,1.], seed=791, taper=.075)


def skin():
    # Air loading, picked up through the thin skin and through the ribs.
    lower = noise(301, [(12,-85),(32,-36),(55,-12),(95,-6),(170,-5),
                        (305,-6),(409,-12),(589,-23),(1130,-52),(5000,-92)], .58,
                  modes=[(72,12,6),(94,9,5),(139,13,8),(187,18,5),
                         (228,13,7),(277,31,4),(345,22,6)])
    stress = (.91 + .94*BEND)*FLEX + .6*LOAD + .84*drift(311,.5)
    x = band(lower, [-6.8,-11.9,-10.2,-19.8,-10.3],
             stress - 2.35*OPEN + .62*BEND - .75*LINING)
    alloy = noise(302, [(78,-73),(210,-35),(347,-12),(498,-6),(784,-8),
                        (990,-13),(1490,-17),(2130,-33),(6480,-90)], .49,
                  modes=[(402,21,8),(563,22,9),(648,28,6),(804,31,7),
                         (1092,42,8),(1355,58,5)])
    x += band(alloy, [-12.4,-18.6,-19.,-30.,-15.],
              stress + .83*drift(312,.22) - .69*PASS - 4.5*LINING)
    return place(x, [-.265,-.139,.124,-.055,-.009], -.12*BEND, .63,
                 width=[1.,1.,1.,.59,.96], seed=792)


def intake():
    # Air under the wing. The mouths are close below the last mount.
    throat = noise(401, [(11,-79),(26,-31),(45,-10),(71,-2),(104,-1),
                         (170,-3),(283,-5),(377,-9),(675,-17),
                         (1010,-31),(4500,-85)], .74,
                   modes=[(107,57,2.3),(309,53,5)])
    wind = .57*drift(411,.235) + 1.06*drift(412,1.3) + .50*LOAD
    # At the tracking distance we pick up both banks. Give the far
    # pair its own turbulent pressure field and slightly different modes.
    far_pair = noise(403, [(11,-79),(26,-30),(45,-10),(71,-1),(104,-1),
                           (170,-4),(283,-5),(377,-9),(675,-17),
                           (1010,-31),(4500,-85)], .74,
                     modes=[(90,42,3.8),(301,48,4)])
    pair = .66*DISTANT
    throat *= np.sqrt(1-pair*pair)[:,None]
    throat += far_pair * (pair*amp(.71*drift(415,.51)))[:,None]
    x = band(throat, [-9.5,-14.5,-15.6,-16.6,-12.4],
             wind - 3.84*OPEN - 1.85*LINING)
    duct = noise(402, [(60,-74),(142,-30),(270,-10),(433,-5),(744,-6),
                       (1240,-7),(2010,-16),(3400,-23),(7350,-72)], .62,
                 modes=[(460,85,5),(732,43,7),(1250,81,6),(2170,142,6)],lag=-53)
    x += band(duct, [-13.1,-21.2,-22.3,-25.2,-10.6], wind + .72*drift(413,.41)
              + .64*flutter(414,10,8) - 4.25*OPEN - 6.3*LINING)
    return place(x, [-.212,-.286,-.246,-.103,.018], .024*LOAD,
                 width=[1.,.85,.88,.49,1.], seed=793)


def cores():
    # Four imperfectly matched sets of revolutions, heard under a broadband
    # vibration. Invented running pitches, no throttle gesture. Integrate
    # instantaneous speed for continuous phase even across the ellipses.
    port = np.zeros((N, 2))
    starboard = np.zeros((N, 2))
    rng = np.random.default_rng(593)
    common = drift(511,2.47)
    for k, rate in enumerate((116.42,116.87,115.84,116.25)):
        w = 521 + 10*k
        a = .19*common + .24*drift(w,1.11) + .11*drift(w+1,.24)
        shaft = (TAU/RATE)*np.cumsum(rate + a + 1.06*flutter(w+2,7,6))
        overtone = (TAU/RATE)*np.cumsum(154.54 + .60*(rate-116)
                                           + a*.82 + 1.71*flutter(w+3,11,10))
        x = np.zeros(N)
        for angle, weight in ((shaft,1.),(2*shaft,.48),(3*shaft,.18),
                              (overtone,.32),(4*overtone,.19),(15*shaft,.082)):
            x += weight*np.sin(angle + rng.uniform(0,TAU))
        x *= amp(1.4*drift(w+4,.81) + .77*drift(w+5,.14))
        pos = (-.37,-.17,.04,.21)[k]
        bank = port if k < 2 else starboard
        bank += x[:,None] * np.sqrt([1-pos,1+pos])
    # Both banks are at similar range in the tracking shot.
    balance = .62 + .28*DISTANT
    rotors = port + starboard*balance[:,None]
    rotors /= rms(port + .62*starboard)
    rotors *= np.sqrt((1+.62**2)/(1+balance**2))[:,None]
    case = noise(501, [(9,-80),(23,-34),(39,-10),(66,-3),(126,-5),
                       (172,-9),(290,-11),(539,-15),(930,-32),(3400,-82)], .61,
                 modes=[(57,11,4),(116,20,3),(158,17,4),(231,18,7),(464,48,7)])
    sustain = .58*common + .42*drift(512,.33) - 4.1*OPEN - .8*LINING
    # Near the last mount, keep the vibration of the casings under the
    # closing hiss. Recede on the narrow shaft tones as the lining takes over.
    x = band(case, [-15.9,-18.,-19.,-20.1,-12.8], sustain)
    x += band(rotors, [-14.7,-17.2,-18.3,-26.2,-17.55],
              sustain + .22*FLEX - 4.1*LINING)
    return place(x, [-.137,-.188,-.192,-.112,-.173], spread=.43,
                 width=[1.,.89,.9,.52,1.], seed=794)


def deck_air():
    bed = noise(601, [(15,-69),(49,-29),(104,-8),(190,-4),(336,-2),(575,-4),
                      (944,-6),(1510,-9),(2720,-14),(4250,-25),(8100,-52),
                      (13300,-88)], 1.04)
    x = band(bed, [-24.4,-26.7,-28.45,-36.35,-31.5],
             .59*drift(612,1.7) + .18*LOAD - 1.9*LINING)
    return place(x, [.08,.235,.249,.154,.169], spread=.8, width=[1.]*5, seed=795)


def perspective(x):
    # Smooth treble loss over distance and a further rolloff behind the
    # lining. Symmetric short kernels keep the feeds in time when blended.
    air = views([0.,.09,.135,.41,.036])
    for radius, mix in ((2.7,air), (5.8,.52*LINING)):
        kernel = np.exp(-.5*(np.arange(-24,25) / radius)**2)
        kernel /= kernel.sum()
        for side in (0, 1):
            wave_in = x[:,side]
            wave_in += (np.convolve(wave_in,kernel,'same') - wave_in) * mix
    # Leave room for the small return of the wing after the tracking shot.
    x *= (amp(RETURN*(-4.85 + 1.95*ease(23.45,24.88))) * FADE)[:,None]


def synthesize():
    mix = np.zeros((N, 2))
    layers = {}
    window_power = {}
    for label, builder in (("Edge",edge), ("Flow",flow), ("Skin",skin),
                           ("Intake",intake), ("Cores",cores), ("Deck air",deck_air)):
        x = builder()
        perspective(x)
        layers[label] = np.array([rms(x[a:b]) for a,b in SPAN])
        # Check the bed through the edits too. Six frames span 250 ms.
        frames = x[:N//SPF*SPF].reshape(-1, SPF, 2)
        power = np.mean(frames*frames, axis=(1, 2))
        window_power[label] = np.convolve(power, np.ones(6)/6, 'valid')
        mix += x
        del x, frames
    bed = window_power.pop("Deck air")
    assert np.all(bed > 0)
    gap = 10*np.log10(np.max(list(window_power.values()), axis=0) / bed)
    assert gap.min() >= 20 and gap.max() <= 30
    gain = amp(PEAK_DB) / np.max(np.abs(mix))
    for label, row in layers.items():
        row *= gain
        print(label, db(row).round(2), 'dBFS RMS')
    # Dither at the quantizer to keep even the tips of the fades smooth.
    rng = np.random.default_rng(19730630)
    pcm = mix * (32768 * gain) + (rng.random(mix.shape)-rng.random(mix.shape))
    pcm[[0,-1]] = 0
    assert np.isfinite(pcm).all() and np.max(np.abs(pcm)) < 32768*amp(-3)
    return np.rint(pcm).astype('<i2'), layers, gap


def write_wav(pcm):
    path = HERE / "ambience.wav"
    temporary = path.with_suffix(".wav.tmp")
    with wave.open(str(temporary), "wb") as out:
        out.setparams((2,2,RATE,N,'NONE','not compressed'))
        out.writeframes(pcm.tobytes())
    with wave.open(str(temporary), "rb") as f:
        assert f.getparams()[:5] == (2,2,RATE,N,'NONE')
        decoded = np.frombuffer(f.readframes(N),dtype='<i2').reshape(N,2)
        assert np.array_equal(pcm,decoded)
    temporary.replace(path)
    return decoded.astype(float) / 32768


def peak(x):
    return np.max(np.abs(x))


def correlation(x):
    return np.corrcoef(x.T)[0,1]


def energy(x):
    """Exact one-sided power shares. Include both band edges in the middle."""
    length = len(x)
    f = np.fft.rfftfreq(length, 1/RATE)
    p = (np.abs(np.fft.rfft(x, axis=0))**2).sum(axis=1)
    p[0] *= .5
    if length % 2 == 0:
        p[-1] *= .5
    assert np.isclose(p.sum() * 2 / length, np.sum(x*x))
    lo, hi = np.searchsorted(f, 200), np.searchsorted(f, 2000, side="right")
    return np.array([p[:lo].sum(),p[lo:hi].sum(),p[hi:].sum()]) * 100 / p.sum()


def oversampled_peak(x):
    """Check the three intermediate phases of a 4x windowed-sinc interpolator."""
    tap = np.arange(-32,33)
    highest = peak(x)
    for phase in (.25,.50,.75):
        fir = np.sinc(tap-phase) * np.blackman(len(tap))
        fir /= fir.sum()
        for channel in x.T:
            highest = max(highest, peak(np.convolve(channel,fir,'same')))
    return highest


def report(x, layers, gap):
    """Refresh the measured section, retaining the original spotting notes."""
    notes = HERE / 'SOUNDNOTES.md'
    mark = '<!-- measurements -->'
    prefix = notes.read_text(encoding='utf8').split(mark)[0] if notes.exists() else ''
    rows = [prefix.rstrip(), '', mark, '## Delivery checks', '']
    def line(value=''):
        rows.append(value)
    def table(names, data):
        line('| ' + ' | '.join(names) + ' |')
        line('|---|' + '---:|' * (len(names)-1))
        for row in data:
            line('| ' + ' | '.join(map(str,row)) + ' |')
        line()

    interpolated = oversampled_peak(x)
    mono = db(rms(x.mean(axis=1))/rms(x))
    assert len(x) == N and not x[[0,-1]].any()
    assert interpolated < amp(-3) and -.2 < correlation(x) < .9
    line(f'**ambience.wav** · {RATE:,} Hz · stereo · signed 16-bit PCM · '
         f'**{N/RATE:.3f} s** · {N:,} stereo sample frames '
         f'({N:,} samples per channel, {2*N:,} values in all).')
    line()
    line('The four edits use the exact 24 fps frame boundaries. The requested WAV length '
         f'ends {sum(SHOT_FRAMES)*SPF-N} samples per channel before the full picture duration. '
         'That difference falls at the end of the fade.')
    line()
    line(f'**Full mix** · peak {db(peak(x)):.2f} dBFS · RMS {db(rms(x)):.2f} dBFS · '
         f'left/right correlation {correlation(x):.4f} · mono change {mono:+.2f} dB. '
         f'The estimated 4× interpolated peak is {db(interpolated):.2f} dBTP.')
    line()
    line('All master readings use the decoded WAV. The peak is the largest absolute sample '
         'in either channel. RMS averages power over both channels. Full scale is 32,768. '
         'Correlation is Pearson correlation at zero lag. Mono is the average of left and right.')
    line()
    line('### Perspective and spectrum')
    line()
    line('Layer RMS in dBFS includes the final gain, perspective changes and end fades, before dither. '
         'The bottom row gives the distance in dB from the loudest layer to the continuous deck air.')
    line()
    beds = db(np.max(list(layers.values()),axis=0) / layers["Deck air"])
    assert np.all((beds >= 20) & (beds <= 30))
    table(['Source','S1','S2','S3','S4','S5'],
          [[label,*[f'{a:.2f}' for a in db(values)]] for label, values in layers.items()] +
          [['Bed below lead',*[f'{b:.2f}' for b in beds]]])
    line(f'In {gap.size} overlapping 250 ms windows starting one picture frame apart, '
         f'the bed stays {gap.min():.2f}–{gap.max():.2f} dB below the loudest layer.')
    line()
    line('Power shares use both channels and a full-length Fourier transform of each interval. '
         'The middle band includes 200 Hz and 2 kHz. Peaks and RMS are in dBFS.')
    line()
    spectra = []
    for i, section in enumerate([x] + [x[a:b] for a,b in SPAN]):
        levels = [db(peak(section)), db(rms(section))]
        spectra.append(['All' if i == 0 else f'S{i}',*[f'{v:.2f}' for v in levels],
                        f'{correlation(section):.4f}',*[f'{v:.2f}%' for v in energy(section)]])
    table(['Mix','Peak','RMS','L/R','Below 200 Hz','200 Hz–2 kHz','Above 2 kHz'],spectra)

    line('### Continuity')
    line()
    line('Each cut has a 48 ms raised-cosine crossfade centred on the edit. '
         'The maximum step is the largest absolute difference between successive samples '
         'in either channel within 100 ms on either side. The last column isolates just the '
         'pair of samples on the picture boundary. Step sizes are fractions of full scale.')
    line()
    transitions = []
    for j,c in enumerate(CUT):
        width = RATE//10
        dif = np.abs(np.diff(x[c-width:c+width+1],axis=0))
        n,ch = np.unravel_index(np.argmax(dif),dif.shape)
        step = dif[n,ch]
        transitions.append([f'S{j+1} → S{j+2}', f'{c/RATE:.6f}', f'{c:,}',
                            f'{step:.6f}', f'{db(step):.2f}',
                            f'{"LR"[ch]} {(n-width+1)*1000/RATE:+.2f} ms',
                            f'{peak(x[c]-x[c-1]):.6f}'])
    table(['Edit','Time (s)','Frame offset in WAV','Max step','Step dBFS','Where','At edit'],
          transitions)
    before, after = (db(rms(sec)) for sec in (x[C2-RATE//4:C2], x[C2:C2+RATE//4]))
    line(f'At E518, the 250 ms before and after contact measure {before:.3f} and '
         f'{after:.3f} dBFS RMS ({after-before:+.3f} dB). No event is triggered at contact.')
    line()
    hi_in = energy(x[round(23.5*RATE):round(24.3*RATE)])[-1]
    hi_out = energy(x[round(26.5*RATE):round(27.3*RATE)])[-1]
    line(f'As the listening position moves inside in S5, the share above 2 kHz falls from '
         f'{hi_in:.2f}% at 23.5–24.3 s to {hi_out:.2f}% at 26.5–27.3 s, before the end fade.')
    line()
    line('### Per-second master readings')
    line()
    line('The last interval contains 0.958 s. The 0.400 s rise and 0.600 s fall are '
         'raised cosines. Both channels start and finish at zero. '
         'Triangular dither is applied at 16-bit conversion.')
    line()
    seconds = []
    for a in range(0,N,RATE):
        b = min(a+RATE,N)
        sec = x[a:b]
        seconds.append([f'{a/RATE:g}–{b/RATE:g}', f'{db(peak(sec)):.2f}',
                        f'{db(rms(sec)):.2f}', f'{db(rms(sec[:,0])):.2f}',
                        f'{db(rms(sec[:,1])):.2f}',f'{correlation(sec):.4f}'])
    table(['Time (s)','Peak dBFS','RMS dBFS','L RMS dBFS','R RMS dBFS','L/R'],seconds)
    line('### Rebuild')
    line()
    line('Run `python -m film audio --work out`. '
         'The script uses fixed seeds, NumPy and the standard library. It checks the PCM '
         'before replacing the WAV and regenerates these measurements. There are no recordings, '
         'loops, voices, score or impact cues.')
    tmp = notes.with_suffix('.md.tmp')
    tmp.write_text('\n'.join(rows)+'\n', encoding='utf8')
    tmp.replace(notes)


if __name__ == "__main__":
    pcm, layers, gap = synthesize()
    final = write_wav(pcm)
    report(final, layers, gap)
    print("Master", N, "frames", db(np.max(np.abs(final))), "peak", db(rms(final)), "rms")
