"""One valley on the Moon | H, frames 1-615.  Run with Blender's Python.

All seven stems run for the full reel. Perspective rides on the gains of
their individual frequency bands, so pressure, random eddies and shaft
angles run through the edits. No input audio, plugins or scene dependency.
"""
from pathlib import Path
import os
import wave
import numpy as np


HERE = Path(__file__).resolve().parent
SR, FPS = 48000, 24
SPF = SR // FPS
EDITS = np.array([0, 98, 224, 420, 532, 615]) * SPF
N = int(EDITS[-1])
SHOTS = [slice(a, b) for a, b in zip(EDITS, EDITS[1:])]
CONTACT = 280 * SPF
FADE_IN, FADE_OUT = int(0.4*SR), int(0.6*SR)
CROSS = int(.048*SR)
TAU = 2*np.pi
# Work on a longer, FFT-friendly interval and discard both ends.
SIZE = 27*SR
START = (SIZE-N)//2
LOGF = np.log2(np.maximum(1, np.fft.rfftfreq(SIZE, 1/SR)))


def lin(db):
    return 10.0**(db/20.0)


def rms(x):
    return np.sqrt(np.mean(x*x))


def db(x):
    return 20*np.log10(max(x, 1e-15))


def unit(x):
    return x / rms(x)


def ramp(n):
    return .5 - .5*np.cos(np.linspace(0, np.pi, n))


def perspective(values):
    """Five positions or linear gains joined by 48 ms complementary cosines."""
    out = np.repeat(np.asarray(values, dtype=float), np.diff(EDITS))
    cross = ramp(CROSS)
    for sample, a, b in zip(EDITS[1:-1], values, values[1:]):
        out[sample-CROSS//2:sample+CROSS//2] = a + (b-a)*cross
    return out


def levels(*values):
    return perspective(lin(np.array(values)))


def ride(*keys):
    """Slow automation, in dB unless used to move a source. H frames, one based."""
    out = np.empty(N)
    a, v = 0, keys[0][1]
    for frame, val in keys:
        b = (frame-1)*SPF
        out[a:b] = v + (val-v)*ramp(b-a+1)[:-1]
        a, v = b, val
    out[a:] = v
    return out


def behind(a, samples):
    """Short propagation delay, without a wrap across the ends."""
    if samples == 0:
        return a
    y = np.empty_like(a)
    y[:samples], y[samples:] = a[0], a[:-samples]
    return y


def separation():
    """S4. The tracking lens opens a gap between the span and the Sun."""
    return perspective([0,0,0,1,0]) * ride((421,.2),(518,1))


def phase(frequency, angle):
    return angle + (TAU/SR)*np.cumsum(frequency)


class Source:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.lr = np.zeros((N, 2))

    def wander(self, scale):
        """Smooth random modulation on the scale of 'scale' seconds."""
        # A finer grid than the motion itself, then interpolate up to audio.
        rate = 1200
        length = 32*rate
        f = np.fft.rfftfreq(length, 1/rate)
        z = (self.rng.normal(size=len(f)) + 1j*self.rng.normal(size=len(f)))
        z *= np.exp(-.5*(f*scale*2.45)**2)
        z[0] = 0.
        u = np.fft.irfft(z, n=length)
        u = unit(u-u.mean())
        # Soften the tails, especially for load/speed fluctuations.
        u = 2.5*np.tanh(.44*u)
        return np.interp(np.arange(N), (np.arange(length)-rate*3)*(SR//rate), u)

    def eddies(self, interval, duration):
        """Individual, asymmetrical fluctuations in an already continuous flow."""
        env = np.zeros(N)
        x = -2*duration
        while x < N/SR + 2*duration:
            # More abrupt pressure front, longer relaxation.
            width = duration * self.rng.uniform(.47, 1.56)
            where = int(x*SR)
            left = int(width * SR * self.rng.uniform(.21, .47))
            right = int(width * SR * self.rng.uniform(.65, 1.23))
            lo, hi = max(0, where-left), min(N, where+right)
            if hi > lo:
                d = np.arange(lo-where, hi-where)
                window = .5+.5*np.cos(np.pi*d / np.where(d<0, left, right))
                env[lo:hi] += window*lin(self.rng.uniform(-3,3))
            x += interval * self.rng.uniform(.36, 1.72)
        return env - env.mean()

    def band(self, shape, shared, pan, gain, *, spread=0, ripple=0., echo=()):
        """Turbulent pressure with a specified spectral envelope in Hz and dB.

        Each band has a common pressure signal and two incoherent fields.
        'shared' is the direct fraction of the power. A five-tuple gives one
        value per shot. In a wide shot we hear more of the diffuse field and
        less of the dry surface sound. Pan the latter with equal power.
        'spread' is half the offset in samples between the two ears at full pan
        (a single number, or a tuple giving the offsets in the five shots).
        'echo' gives weak, short, same-surface returns on the local signal.
        """
        if isinstance(shared, tuple):
            shared = perspective(shared)
        f, d = np.array([(1, -125), *shape, (21000, -102), (24000, -130)]).T
        response = np.interp(LOGF, np.log2(f), d)
        # Weak, irregular resonances in an otherwise smooth spectral shape.
        if ripple:
            grid = np.arange(0, 15.1, .055)
            response += np.interp(LOGF, grid, self.rng.normal(0., ripple, len(grid)))
        response = lin(response)
        response[0] = 0.

        def noise():
            z = (self.rng.normal(size=len(response)) + 1j*self.rng.normal(size=len(response)))
            y = np.fft.irfft(z*response, n=SIZE)[START:START+N].copy()
            return unit(y)

        direct = noise()
        # If required, move the common wavefront by a few samples with the pan.
        if spread:
            idx = np.arange(N, dtype=float)
            delay = (perspective(spread) if isinstance(spread, tuple) else spread)*pan
        for ear, sign in enumerate((-1, 1)):
            dry = np.interp(idx + sign*delay, idx, direct) if spread else direct
            if echo:
                dry = dry.copy()
                for samples, amount in echo:
                    dry += amount*behind(direct, samples + ear*7)
            pressure = np.sqrt(shared*(1+sign*pan))*dry
            pressure += np.sqrt(1-shared) * noise()
            self.lr[:,ear] += gain*pressure

    def local(self, mono, pan, gain, width=0):
        """A compact radiator. A small ITD for shaft lines, no phase inversion."""
        idx = np.arange(N, dtype=float)
        for ear, sign in enumerate((-1, 1)):
            dry = np.interp(idx+sign*width*pan, idx, mono) if width else mono
            self.lr[:, ear] += gain*dry*np.sqrt(1+sign*pan)


def air_bed():
    # Diffuse air at the edges of the field. No gates, even during C3.
    s = Source(19730630)
    pressure = ride((1,0), (163,-1), (240,.7), (281,-14.7), (307,-14.1),
                    (361,-3.6), (410,-1), (435,-1), (528,3.4), (550,2.7), (611,4.8))
    g = levels(-53,-62.5,-66,-63,-57.8)*lin(pressure + .53*s.wander(2.3)
            + ride((117,0),(195,-3.0),(225,-3.0),(238,0)))
    s.band([(20,-40),(50,-10),(110,-1),(217,-5),(400,-9),(800,-17),
            (1350,-23),(3100,-35),(7100,-52),(12600,-77)], .53, 0, g, ripple=.5)
    s.band([(100,-49),(300,-23),(600,-10),(1550,-1),(2700,-6),(4900,-13),
            (8700,-27),(14600,-60)], .12, 0, .37*g*lin(.56*s.wander(.82)))
    return s.lr


def flow():
    # Local relative wind. Broad pressure fluctuations are shared across the
    # ears. Smaller, faster eddies become independent as frequency increases.
    s = Source(170601)
    air = ride((1,-1.1),(85,.2),(116,0),(191,-1.4),(224,-1.0),
               (245,-3.9),(271,-13.3),(308,-13),(391,1.0),(420,1.8),
               (435,1.85),(486,5.0),(529,7.55),(544,7.6),(607,9.6),(616,9.8))
    # The thin outer air disappears before the last vibration of the roof.
    # Start letting the upper air back through as the next valleys open.
    opening = ride((1,-1),(91,.7),(169,-1),(225,-1.6),(265,-14.8),
                   (300,-14.8),(354,-.8),(412,0),(436,-.6),(519,3.1),(609,4.8))
    eddy = s.eddies(.32,.29)
    small = s.eddies(.061,.044)
    airy = lin(air + .65*s.wander(1.1) + .39*s.wander(.26))
    gap = separation()
    pan = perspective([-.07,-.03,.01,-.06,-.22]) + .036*s.wander(.57)
    pan += ride((1,0),(533,0),(599,.15)) - .135*gap
    s.band([(19,-44),(38,-14),(77,-4),(138,-.8),(220,-4),(358,-12),
            (580,-27),(1000,-58)], .83, .53*pan,
           levels(-43,-46,-54,-50,-45)*airy*lin(.88*s.wander(.09)), ripple=.9)
    s.band([(60,-49),(135,-19),(244,-8),(405,-2),(735,-3),(920,-5),
            (1280,-5.6),(1900,-10),(3000,-20),(6000,-46),(10300,-78)],
           .49-.23*gap, pan, levels(-37,-40.5,-48,-42.5,-42.5)*airy*
           lin(.32*opening + 1.03*eddy + .56*s.wander(.032)), ripple=.7)
    s.band([(290,-54),(800,-23),(1390,-10),(2260,-4),(3500,-5.5),
            (4700,-9),(6600,-14),(9700,-24),(13900,-42),(17500,-69)],
           .225-.092*gap, 1.28*pan, levels(-37,-48,-49,-49,-48)*airy*
           lin(opening + .92*behind(eddy,540) + 1.28*small + .63*s.wander(.014)),
           ripple=.77)
    return s.lr


def wing():
    s = Source(2556)
    # The starboard sheet slides past the wing mount, left to right.
    wake = s.eddies(.47,.39)
    ruffle = s.eddies(.096,.055)
    amp = ride((1,-1.0),(62,.5),(98,-.5),(119,-.4),(212,-3.2),
               (237,-4),(269,-12),(331,-12),(428,0),(610,2.5))
    g = lin(amp + .77*s.wander(1.35) + .39*s.wander(.22))
    pan = perspective([.15,.05,0,.27,.39])
    s.band([(27,-41),(57,-14),(113,-4),(174,-2),(245,-7),(344,-6),
            (571,-14),(1010,-26),(1650,-53),(4000,-76)],
           (.79,.55,.48,.39,.51), pan-.065, levels(-33,-44,-53,-55,-40)*g*
           lin(.85*wake+.83*s.wander(.056)), spread=9, ripple=1.2)
    # The same packets pass two stations on the wing a few ms apart.
    edge = [(175,-50),(410,-18),(730,-7),(1050,-5),(1550,-6.2),(2100,-9),
            (3170,-11),(5390,-17),(8200,-28),(11200,-43),(16500,-74)]
    brightness = ride((1,-1.4),(39,-.2),(79,1.1),(120,-.8),(289,-5),(420,0))
    silk = levels(-35.4,-54,-63,-70,-52)*g*lin(brightness)
    # Shift only the fine, local part of the wash aft with the reflection.
    # Trade power between two fixed positions, leaving the deep roar in place.
    near = perspective([1,0,0,0,0])
    aft = near * (ride((1,-.52),(24,-.56),(54,.06),(88,.82),(99,.8))
                  + .11*np.tanh(2*wake))
    s.band(edge, (.58,.31,.3,.19,.38), pan-.44, silk*np.sqrt(1-aft)*
           lin(1.33*wake+2.4*ruffle+.76*s.wander(.012)),
           spread=1.25, ripple=1.15, echo=((131,.086),))
    # The aft station sees a thinner edge. Most of its energy arrives
    # above the body of the wing noise, a little behind each front.
    trailing = [(175,-50),(410,-21),(730,-9),(1050,-6),(1550,-8),(2100,-9),
                (3170,-8),(5390,-15),(8200,-27),(11200,-43),(16500,-74)]
    s.band(trailing, (.64,.33,.3,.21,.4), pan+.44+.17*near, silk*np.sqrt(1+aft)*
           lin(1.94*behind(wake,960)+1.94*behind(ruffle,735)+.8*s.wander(.022)),
           spread=1.25, ripple=1.13, echo=((176,-.083),))
    return s.lr


def crown():
    # Softly damped resonances of the roof and optical well. No impacts.
    s = Source(380136)
    pan = perspective([.39,.12,.015,.32,.37])+.05*s.wander(.9)
    small = s.eddies(.22,.18)
    # Hear a smaller area of skin as the frame goes very quiet. The narrow
    # line of the port remains steady while the wider pressure field ebbs.
    body = ride((1,0),(193,-1),(227,-1.4),(247,-1.7),(281,-15.3),
                (305,-15.3),(370,-6),(415,-4),(451,-1),(611,.4))
    glass = ride((1,0),(225,0),(261,-14.5),(295,-16),(352,-2.5),(388,-1),(450,0))
    direct = perspective([.68,.37,.53,.30,.50])
    direct += ride((225,0),(243,.16),(279,.365),(303,.36),(402,0))
    g = lin(body + .39*s.wander(.88) + .55*s.wander(.092))
    s.band([(41,-44),(94,-18),(159,-8),(208,-6),(238,-12),(294,-3),
            (366,-11),(490,-17),(640,-27),(1100,-52),(2300,-72)],
           direct, pan,
           levels(-40,-61,-41,-73,-56)*g, spread=8, ripple=1.7,
           echo=((109,-.125),(225,.096)))
    s.band([(142,-58),(363,-23),(582,-7),(712,-13),(883,-6),(947,-7),
            (1250,-13),(1780,-10),(2460,-14),(3910,-27),(6300,-42),(11000,-73)],
           (.31,.13,.42,.12,.24), pan, levels(-44,-73,-43,-82,-65)*g*
           lin(glass + 1.57*small + .73*s.wander(.028)), ripple=1.28,
           echo=((56,.13),(172,-.08)))
    return s.lr


def sill():
    s = Source(615042)
    # No chime on the glint. Fine turbulence at the skin has a tighter
    # image than the soft noise washing over the whole shield.
    broad = ride((1,-1),(95,0),(222,-2),(283,-10),(306,-10),(416,-1.8),
                 (531,-1.7),(556,.15),(599,3.1),(616,3.6))
    pan = perspective([-.5,-.42,.38,.47,-.32])
    pan += ride((1,0),(533,0),(552,-.048),(603,.148),(616,.160))
    fronts = s.eddies(.35,.28)
    grain = s.eddies(.064,.041)
    g = lin(broad+.58*s.wander(.8)+.43*s.wander(.13))
    s.band([(73,-48),(160,-22),(308,-8),(428,-2),(617,-4.6),(870,-4),
            (1090,-8),(1340,-8),(2060,-15),(3600,-30),(6300,-61)],
           (.39,.34,.43,.22,.63), .85*pan, levels(-53,-54,-60,-64,-32.7)*g*
           lin(1.13*fronts+.73*s.wander(.04)), spread=9, ripple=1.1)
    fine = ride((1,0),(538,0),(574,.65),(612,1.95))
    s.band([(412,-53),(852,-23),(1610,-8),(2200,-4),(3010,-6),(3960,-5),
            (5230,-10),(7600,-15),(9800,-25),(13700,-41),(17800,-72)],
           (.23,.17,.2,.10,.4), pan, levels(-61,-67,-70,-80,-37.2)*g*
           lin(fine+1.17*behind(fronts,487)+1.59*grain+.54*s.wander(.012)),
           ripple=.9, echo=((83,-.098),))
    # Pressure over two successive lengths of the joint. The first, softer
    # resonance gives way to the fine lip as the sill moves across the lens.
    seam = [(500,-48),(914,-21),(1190,-4),(1320,-7),(1560,-20),
            (1910,-26),(2510,-9),(2690,-12),(3360,-28),(6100,-67)]
    line = levels(-69,-76,-76,-86,-35.6)*g
    detail = 1.62*behind(grain,192)+1.22*s.wander(.18)+1.2*s.wander(.027)
    s.band(seam, (.41,.27,.38,.22,.74), pan+.025, line*lin(detail+ride((541,-.2),(560,1.1),(598,-5))),
           ripple=1.8, echo=((48,.125),(118,-.075)))
    lip = [(1600,-65),(2240,-25),(2880,-8),(3030,-5),(3410,-18),
           (3960,-24),(4480,-9),(5010,-13),(5850,-23),(8400,-34),(13000,-65)]
    # Keep the pressure pattern travelling out onto the lip through the fade.
    s.band(lip, (.36,.24,.34,.18,.77), pan, line*lin(ride((531,-10),(562,-7.5),(601,1.25),(616,1.8))
           +.69*behind(detail,314)+.8*s.wander(.013)+.67*s.wander(.105)),
           ripple=1.65, echo=((72,-.09),))
    return s.lr


def jets():
    s = Source(593001)
    weight = ride((1,0),(117,.55),(167,-1.65),(221,-2.1),
                  (273,-11.6),(333,-11.3),(411,-1),(517,.53),(616,1.7))
    # S2. Keep the air at the lens. Let the brighter inlet noise fall
    # behind first, then lose the body of the engines under the clock.
    distance = ride((100,0),(138,-.6),(180,-3.65),(222,-5.1),(225,-5.1),(273,0))
    inlets = ride((100,0),(145,-3.2),(182,-4.4),(225,-4.4),(273,0))
    g = lin(weight+distance+.43*s.wander(1.44)+.35*s.wander(.31))
    # Below the aircraft, keep the distant rumble compact to the right.
    # The wide rush at the lens rises into the gap as the span draws away.
    pan = perspective([.33,.25,-.03,.395,.39]) + .275*separation()
    # Cruise without reheat. Unresolved low jet noise, then the higher pressure
    # of the inlets. Leave the upper octaves behind at the distant lenses.
    s.band([(14,-42),(26,-20),(42,-7),(74,-1),(112,-4),(155,-6),(213,-11),
            (319,-17),(460,-28),(870,-53),(1530,-72)], (.84,.62,.58,.72,.7), .76*pan,
           levels(-33,-36.8,-53,-45,-38)*g*lin(.55*s.wander(.094)),
           spread=(0,0,0,12,0), ripple=1.)
    s.band([(52,-56),(133,-18),(241,-7),(315,-5),(542,-9),(744,-11),
            (1170,-15),(1700,-19),(2400,-30),(4020,-53),(7400,-72)],
           (.5,.33,.28,.42,.4), pan, levels(-40,-48,-59,-56,-47)*g*
           lin(inlets+.67*s.wander(.128)+.63*s.wander(.023)),
           spread=(0,0,0,8,0), ripple=1.)
    # Four unsynchronised rotors, heard through structure. These are sound
    # design frequencies, not a measured rpm. No throttle or fly-by sweep.
    common = .047*s.wander(1.3)
    for j, detune in enumerate([-.37,.13,-.14,.51]):
        lo = phase(94.4+detune+common+.135*s.wander(.93)+.045*s.wander(.064), 1.55*j)
        hi = phase(138.2+.85*detune+common+.153*s.wander(1.2)+.06*s.wander(.08), 3.33*j)
        spin = np.sin(lo) + .81*np.sin(hi)+.27*np.sin(hi*2+.73)+.14*np.sin(lo*3)
        bearing = .58*np.sin(lo*6+.12)+.36*np.sin(hi*7+.54)+.24*np.sin(hi*12)
        side = 1 if j<2 else -1
        place = pan+side*perspective([.18,.11,.51,.1,.14])
        load = g*lin(.92*s.wander(.83)+.55*s.wander(.146))
        s.local(spin, place, levels(-56,-59,-75,-66,-61)*load, 11)
        s.local(bearing, place, levels(-57,-71,-79,-81,-72)*load, 6)
    return s.lr


def motor():
    s = Source(103033)
    # Match G's motor pitch. A small change in torque each
    # long mirror traverse (about 11 s here) colours the casing harmonics.
    cam = phase(1/(10.78+.19*s.wander(2.5)), .28)
    load = .72*np.sin(cam)-.21*np.sin(2*cam+.8)+.14*s.wander(.31)
    turn = phase(103 - .066*load + .062*s.wander(.96) + .055*s.wander(.081)
                 + .084*s.wander(.013), .26)
    armature = phase(103.54+.097*s.wander(1.23), .94)
    pan = perspective([-.38,.08,.22,.32,.37])
    level = ride((1,0),(109,-.62),(171,.48),(216,.36),(238,0),
                 (274,-12.3),(309,-12.3),(382,-3.7),(421,-3.7),(610,-2.0))
    g = lin(level + .5*load + .34*s.wander(.74))
    drive = np.sin(turn)+.106*np.sin(armature)+.046*np.sin(turn+cam*3)
    # Keep the scan audible through the optional clock insert. Above
    # the third port, let the exposed pitched lines fall away a little
    # ahead of the pressure wash. The rack is still turning underneath.
    tone = g*lin(ride((115,0),(170,-1.55),(215,-3.1),(239,-3.55),(268,-4.5),
                      (339,-4.7),(389,-3.0),(431,0)))
    s.local(unit(drive), pan, levels(-41,-43.7,-45.5,-61,-59.5)*tone, 12)
    brush = (.88-.11*load)*np.sin(2*turn+.46)+.39*np.sin(3*turn-.84)
    brush += .145*np.sin(5*turn+.3) + .075*np.sin(7*turn+.63)
    s.local(unit(brush), pan, levels(-50.8,-57,-55.8,-78,-75)*tone, 9)
    # The noise of the bearing changes with shaft angle and cam load.
    bearing = (1+.16*np.sin(turn+.73)+.064*np.sin(2*turn-.2))*lin(1.1*load)
    s.band([(79,-49),(156,-22),(214,-8),(335,-11),(453,-5),(540,-10),
            (769,-9),(940,-19),(1420,-21),(2690,-37),(5700,-73)],
           (.6,.27,.6,.18,.46), pan,
           levels(-55,-62,-51.5,-82,-75)*g*bearing*
           lin(.93*s.wander(.16)+.62*s.wander(.041)), ripple=1.67,
           echo=((163,.15),(233,-.11)))
    return s.lr


STEMS = [('Air bed', air_bed), ('Flow', flow), ('Wing', wing), ('Crown', crown),
         ('Sill', sill), ('Jet cores', jets), ('Scan motor', motor)]


def synthesize():
    fade = np.ones(N)
    fade[:FADE_IN] = ramp(FADE_IN)
    fade[-FADE_OUT:] = ramp(FADE_OUT)[::-1]
    bus = np.zeros((N, 2))
    meter = {}
    for name, make in STEMS:
        part = make()
        part *= fade[:,None]
        bus += part
        meter[name] = [rms(part[shot]) for shot in SHOTS]
        del part
    # One linear trim, no clipping, gates, or peak compression.
    trim = lin(-1.25)
    bus *= trim
    q = np.random.default_rng(376)
    # Dither all the way down the fades. Pin the edit endpoints to zero.
    tpdf = q.random(bus.shape)-q.random(bus.shape)
    tpdf[[0,-1]] = 0.
    pcm = np.rint(bus*32768 + tpdf)
    assert np.isfinite(pcm).all() and abs(pcm).max()<32768*lin(-3)
    return pcm.astype('<i2'), {k: np.array(v)*trim for k,v in meter.items()}


def save_and_read(pcm):
    path = HERE/'ambience.wav'
    tmp = HERE/f'.mix-{os.getpid()}.wav'
    try:
        with wave.open(str(tmp), 'wb') as f:
            f.setparams((2,2,SR,N,'NONE','not compressed'))
            f.writeframes(pcm.tobytes())
        with wave.open(str(tmp), 'rb') as f:
            assert f.getparams()[:5] == (2,2,SR,N,'NONE')
            raw = np.frombuffer(f.readframes(N), '<i2').reshape(N,2)
            assert np.array_equal(raw, pcm)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return raw.astype(float)/32768


def stats(x):
    """dBFS relative to a sample of 32768, and Pearson L/R correlation."""
    return db(np.abs(x).max()), db(rms(x)), np.corrcoef(x.T)[0,1]


def shares(x):
    # Sum both channels in power, with the correct weights for an rFFT.
    power = np.sum(np.abs(np.fft.rfft(x, axis=0))**2, axis=1)
    power[1:-1] *= 2  # all programme and shot lengths are even
    hz = np.fft.rfftfreq(len(x), 1/SR)
    bands = np.array([power[hz < 200].sum(),
                      power[(hz >= 200) & (hz <= 2000)].sum(),
                      power[hz > 2000].sum()])
    assert np.isclose(bands.sum(), len(x)*np.sum(x*x))
    return 100*bands/bands.sum()


def intersample(x):
    # 4x spectral interpolation of the faded file, one channel at a time.
    peak = 0.
    for channel in x.T:
        z = np.fft.rfft(channel)
        z[-1] *= .5
        peak = max(peak, 4*np.abs(np.fft.irfft(z, n=4*len(x))).max())
    return db(peak)


def report(audio, meter):
    """Refresh only the measured part of SOUNDNOTES, after reading back PCM."""
    peak, avg, corr = stats(audio)
    mono = db(rms(audio.mean(axis=1)))
    oversampled = intersample(audio)
    assert peak < -3 and oversampled < -3 and -.2 < corr < .9
    assert not audio[[0,-1]].any()
    assert np.all(np.max(np.abs(audio.reshape(-1, SPF, 2)), axis=(1,2)) > 0.)
    assert all(-.2 < stats(audio[shot])[2] < .9 for shot in SHOTS)
    gap = 20*np.log10(np.max(list(meter.values()), axis=0) / meter['Air bed'])
    assert np.all((20 < gap) & (gap < 30))
    # A 1-second Hann window gives bins 1 Hz apart, including 103 exactly.
    peaks = []
    for t in (FADE_IN, 168*SPF, CONTACT-SR//2):
        spectrum = abs(np.fft.rfft(audio[t:t+SR].mean(axis=1)*np.hanning(SR)))
        peaks.append(90+np.argmax(spectrum[90:117]))
    rows = [
        '## Measurements from `ambience.wav`',
        '',
        f'**{N/SR:.3f} s** · {N:,} stereo frames ({N:,} samples per channel, '
        f'{audio.size:,} values) · {SR:,} Hz · signed 16-bit PCM · {N//SPF} picture frames at {FPS} fps.',
        '',
        f'**Peak {peak:.2f} dBFS · RMS {avg:.2f} dBFS · L/R correlation {corr:+.4f}.** '
        f'The 4× interpolated peak is {oversampled:.2f} dBFS. Averaging L and R to mono '
        f'gives {mono:.2f} dBFS RMS, a loss of {avg-mono:.2f} dB.',
        '',
        f'The first {FADE_IN:,} samples per channel fade in over 0.400 s. '
        f'The last {FADE_OUT:,} fade out over 0.600 s. Both use a half cosine. '
        'The endpoints are zero and every picture frame contains signal. '
        'Peak is the largest absolute sample in either channel. RMS combines both channels in power. '
        'The reference amplitude is 32,768. All mix readings use the saved PCM.',
        '',
        '### Perspective',
        '',
        'RMS in dBFS, including the fades and common gain. Each layer is measured before '
        'addition and 16-bit dither. Only the mix includes the interactions between layers.',
        '',
        '| Layer | S1 | S2 | S3 | S4 | S5 |',
        '|---|---:|---:|---:|---:|---:|'
    ]
    def numbers(label, values):
        rows.append('| '+label+' | '+' | '.join(f'{v:.2f}' for v in values)+' |')
    for name, vals in meter.items():
        numbers(name, map(db, vals))
    numbers('**Mix**', [db(rms(audio[shot])) for shot in SHOTS])
    numbers('Bed below strongest layer, dB', gap)
    rows.extend([
        '', '### Spectral balance and stereo', '',
        'Energy shares use the sum of the two channel power spectra. The middle band includes both boundary frequencies.',
        '',
        '| Span | Peak dBFS | RMS dBFS | Below 200 Hz | 200 Hz–2 kHz | Above 2 kHz | L/R |',
        '|---|---:|---:|---:|---:|---:|---:|'
    ])
    for j, sl in enumerate([slice(None)] + SHOTS):
        x = audio[sl]
        pk, mean, rho = stats(x)
        low, mid, high = shares(x)
        label = f'S{j}' if j else '**All**'
        rows.append(f'| {label} | {pk:.2f} | {mean:.2f} | {low:.2f}% | {mid:.2f}% | {high:.2f}% | {rho:+.4f} |')
    rows.extend([
        '', '### Listening positions at the edits', '',
        f'Each crossfade lasts {CROSS*1000/SR:.0f} ms ({CROSS:,} stereo frames), centred on the cut. '
        'The signals run continuously while complementary cosine ramps move their band gains and positions. '
        'The maximum jump checks adjacent samples within ±100 ms, separately in L and R. '
        'The offset locates the larger jump relative to the cut. The last column checks just the pair straddling the cut. '
        'Jumps are absolute fractions of full scale.',
        '',
        '| Cut | Time, s | Sample frame, zero-based | Max L | Max R | Larger jump, ms | At cut, max L or R |',
        '|---|---:|---:|---:|---:|---:|---:|'
    ])
    radius = SR//10
    for j, t in enumerate(EDITS[1:-1], 1):
        adj = np.abs(np.diff(audio[t-radius:t+radius+1], axis=0))
        offset, ear = np.unravel_index(adj.argmax(), adj.shape)
        left, right = adj.max(axis=0)
        exact = adj[radius-1].max()
        dt = 1000*(offset+1-radius)/SR
        rows.append(f'| S{j} → S{j+1} | {t/SR:.6f} | {t:,} | {left:.6f} | {right:.6f} | '
                    f'{"LR"[ear]} {dt:+.3f} | {exact:.6f} |')
    rows.extend([
        '', '### The return of light', '',
        'The strongest frequency between 90 and 116 Hz in the mono mix was '
        f'**{peaks[0]} Hz** at the wing (0.4–1.4 s), **{peaks[1]} Hz** at the clock option '
        f'(7–8 s) and **{peaks[2]} Hz** in the second centred on the bead. '
        'Each check uses a one-second Hann window.',
        '',
        f'The first white point is H281, S3 frame 57, at {CONTACT/SR:.6f} s (sample frame {CONTACT:,}). '
        'These half-second readings follow the drop around contact and the air rising before the final fade.',
        '',
        '| Cue | Time, s | RMS dBFS |', '|---|---:|---:|'
    ])
    for title, start in [('Wing mount', SR), ('Clock option', 168*SPF), ('Rose edge', 230*SPF),
                         ('First bead, centred', CONTACT-SR//4), ('Neighbouring beads', 354*SPF),
                         ('Below the jet', 428*SPF), ('Opening gap', 516*SPF),
                         ('Visor', 540*SPF), ('Sill before fade', N-FADE_OUT-SR//2)]:
        end = start+SR//2
        rows.append(f'| {title} | {start/SR:.3f}–{end/SR:.3f} | {db(rms(audio[start:end])):.2f} |')
    rows.extend(['', '### One-second readings', '',
                 '| Time, s | Stereo frames | Peak dBFS | RMS dBFS | L/R |',
                 '|---|---:|---:|---:|---:|'])
    for t in range(0, N, SR):
        end = min(N, t+SR)
        pk, mean, rho = stats(audio[t:end])
        rows.append(f'| {t//SR}–{end/SR:g} | {end-t:,} | {pk:.2f} | {mean:.2f} | {rho:+.4f} |')
    notes = HERE/'SOUNDNOTES.md'
    marker = '<!-- measurements -->'
    prefix = notes.read_text(encoding='utf-8').partition(marker)[0] if notes.exists() else '# H · Sound'
    tmp = HERE/f'.notes-{os.getpid()}.tmp'
    try:
        tmp.write_text(prefix.rstrip()+'\n\n'+marker+'\n\n'+'\n'.join(rows)+'\n', encoding='utf-8')
        os.replace(tmp, notes)
    finally:
        tmp.unlink(missing_ok=True)
    print(rows[2], rows[4], sep='\n')


if __name__ == '__main__':
    pcm, meter = synthesize()
    audio = save_and_read(pcm)
    report(audio, meter)
